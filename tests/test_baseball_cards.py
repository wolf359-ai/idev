#!/usr/bin/env python3
"""Tests for the Baseball cards report: settings, uploaded designs and Canva."""

from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
GIF = b"GIF89a" + b"\x00" * 64


def real_jpeg(width: int = 750, height: int = 1050) -> bytes:
    """Enough of a JPEG (header plus frame size) for the PDF builder."""
    app0 = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = b"\xff\xc0\x00\x11\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x03\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    return b"\xff\xd8" + app0 + sof + b"\x00" * 32 + b"\xff\xd9"


class FakeCanva:
    """Stands in for CanvaClient so no request leaves the machine."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.expired = False
        self.fields = {"NAME": "text", "AVG": "text", "PHOTO": "image", "LOGO": "image"}

    def authorize_url(self, client_id, redirect_uri, state, challenge):
        self.calls.append(("authorize", client_id, redirect_uri, challenge))
        return f"https://www.canva.com/api/oauth/authorize?client_id={client_id}&state={state}"

    def exchange(self, client_id, secret, code, verifier, redirect_uri):
        self.calls.append(("exchange", client_id, secret, code, verifier, redirect_uri))
        return {"access_token": "tok-1", "refresh_token": "ref-1", "expires_in": 3600}

    def refresh(self, client_id, secret, refresh_token):
        self.calls.append(("refresh", refresh_token))
        if self.expired:
            raise ValueError("invalid_grant")
        return {"access_token": "tok-2", "expires_in": 3600}

    def profile_name(self, token):
        return "Coach Kim"

    def brand_templates(self, token):
        self.calls.append(("templates", token))
        return [{"id": "BT1", "title": "Card", "thumbnail": "https://document-export.canva.com/t.png", "view_url": ""}]

    def dataset(self, token, template_id):
        self.calls.append(("dataset", token, template_id))
        return dict(self.fields)

    def upload_asset(self, token, data, name):
        self.calls.append(("upload", token, data, name))
        return "asset-9"

    def autofill(self, token, template_id, title, data):
        self.calls.append(("autofill", token, template_id, title, data))
        return {"edit_url": "https://www.canva.com/design/D1/edit", "view_url": "", "thumbnail": "", "title": title}


class CardSettingsStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.ava = self.store.add_player({"name": "Ava Martinez", "position": "Pitcher", "number": 12})

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_defaults_and_updates(self) -> None:
        s = self.store.card_settings()
        self.assertEqual((s["template"], s["stats"], s["taglines"], s["custom"]), ("lightning", ["hr", "avg", "rbi", "sb"], {}, []))
        self.assertFalse(s["canva"]["connected"])
        s = self.store.update_card_settings({
            "template": "classic",
            "accent": "#1D4E89",
            "stats": ["avg", "ops", "avg"],
            "season": "  Spring 2027 ",
            "tagline": {"player_id": self.ava["id"], "text": "Base Bandit"},
        })
        self.assertEqual((s["template"], s["accent"], s["stats"], s["season"]), ("classic", "#1d4e89", ["avg", "ops"], "Spring 2027"))
        self.assertEqual(s["taglines"], {self.ava["id"]: "Base Bandit"})
        s = self.store.update_card_settings({"tagline": {"player_id": self.ava["id"], "text": ""}})
        self.assertEqual(s["taglines"], {})
        reloaded = app.Store(self.store.path).card_settings()
        self.assertEqual((reloaded["template"], reloaded["stats"]), ("classic", ["avg", "ops"]))

    def test_rejects_bad_settings(self) -> None:
        for bad in (
            {"template": "holo"},
            {"template": "custom:card-nope"},
            {"accent": "red"},
            {"stats": []},
            {"stats": ["hr", "avg", "rbi", "sb", "r"]},
            {"stats": ["era"]},
            {"tagline": "x"},
            {"canva_template": "BT1"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.store.update_card_settings(bad)
        with self.assertRaises(KeyError):
            self.store.update_card_settings({"tagline": {"player_id": "player-nope", "text": "x"}})

    def test_tagline_dropped_with_player(self) -> None:
        self.store.update_card_settings({"tagline": {"player_id": self.ava["id"], "text": "Ace"}})
        self.store.delete_player(self.ava["id"])
        self.assertEqual(self.store.card_settings()["taglines"], {})

    def test_team_line_override_and_hide(self) -> None:
        self.assertEqual(self.store.card_settings()["team_lines"], {})
        pid = self.ava["id"]
        s = self.store.update_card_settings({"team_line": {"player_id": pid, "text": "  Alpha   14U ", "hide": False}})
        self.assertEqual(s["team_lines"], {pid: {"text": "Alpha 14U", "hide": False}})
        s = self.store.update_card_settings({"team_line": {"player_id": pid, "text": "x" * 60, "hide": "yes"}})
        self.assertEqual(s["team_lines"][pid], {"text": "x" * 40, "hide": False})
        s = self.store.update_card_settings({"team_line": {"player_id": pid, "text": "", "hide": True}})
        self.assertEqual(s["team_lines"], {pid: {"text": "", "hide": True}})
        self.assertEqual(app.Store(self.store.path).card_settings()["team_lines"], {pid: {"text": "", "hide": True}})
        s = self.store.update_card_settings({"team_line": {"player_id": pid, "text": "", "hide": False}})
        self.assertEqual(s["team_lines"], {})
        for bad in ({"team_line": "Alpha"}, {"team_line": ["x"]}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.store.update_card_settings(bad)
        with self.assertRaises(KeyError):
            self.store.update_card_settings({"team_line": {"player_id": "player-nope", "text": "x"}})
        self.store.update_card_settings({"team_line": {"player_id": pid, "text": "Alpha"}})
        self.store.delete_player(pid)
        self.assertEqual(self.store.card_settings()["team_lines"], {})

    def test_uploaded_designs(self) -> None:
        s = self.store.add_card_template(" Team frame ", "window", PNG)
        design = s["custom"][0]
        self.assertEqual((design["name"], design["layout"]), ("Team frame", "window"))
        self.assertEqual(s["template"], f"custom:{design['id']}")
        path, entry = self.store.card_template_image(design["id"])
        self.assertEqual((path.read_bytes(), entry["type"]), (PNG, "image/png"))
        self.store.add_card_template("", "frame", JPEG)
        for data, layout in ((GIF, "frame"), (b"", "frame"), (b"<svg/>", "frame"), (PNG, "sideways")):
            with self.subTest(layout=layout), self.assertRaises(ValueError):
                self.store.add_card_template("x", layout, data)
        s = self.store.update_card_settings({"template": f"custom:{design['id']}"})
        s = self.store.remove_card_template(design["id"])
        self.assertEqual(s["template"], "lightning")
        self.assertEqual([t["name"] for t in s["custom"]], ["My design"])
        self.assertFalse(path.exists())
        with self.assertRaises(KeyError):
            self.store.remove_card_template(design["id"])

    def test_design_limit(self) -> None:
        for _ in range(app.MAX_CARD_TEMPLATES):
            self.store.add_card_template("d", "frame", PNG)
        with self.assertRaises(ValueError):
            self.store.add_card_template("d", "frame", PNG)

    def test_canva_template_choice(self) -> None:
        s = self.store.update_card_settings({"canva_template": {
            "id": "BT1", "title": "Card", "thumbnail": "javascript:alert(1)",
            "field_map": {"NAME": "name", "AVG": "avg", "PHOTO": "photo", "X": "password"},
        }})
        self.assertEqual(s["canva"]["template_thumbnail"], "")
        self.assertEqual(s["canva"]["field_map"], {"NAME": "name", "AVG": "avg", "PHOTO": "photo"})


class CanvaStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.canva = self.fake = FakeCanva()
        self.ava = self.store.add_player({"name": "Ava Martinez", "position": "Pitcher", "number": 12})

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def connect(self) -> str:
        self.store.save_canva_app({"client_id": "OC-AbC123", "client_secret": "shh"})
        url = self.store.canva_start("http://127.0.0.1:8000/api/cards/canva/callback")
        state = parse_qs(urlparse(url).query)["state"][0]
        return self.store.canva_finish(state, "code-1")

    def test_app_keys_never_leave_the_server(self) -> None:
        with self.assertRaises(ValueError):
            self.store.canva_start("http://x")
        for bad in ({"client_id": "a b"}, {"client_id": "OC-AbC123"}):
            with self.assertRaises(ValueError):
                self.store.save_canva_app(bad)
        view = self.store.save_canva_app({"client_id": "OC-AbC123", "client_secret": "shh"})
        self.assertEqual((view["client_id"], view["has_secret"]), ("OC-AbC123", True))
        self.assertEqual(self.connect(), "Coach Kim")
        dump = json.dumps(self.store.card_settings())
        for secret in ("shh", "tok-1", "ref-1"):
            self.assertNotIn(secret, dump)
        self.assertTrue(self.store.card_settings()["canva"]["connected"])
        view = self.store.save_canva_app({"client_id": "OC-Other1"})
        self.assertEqual((view["has_secret"], view["connected"]), (True, False))
        self.assertFalse(self.store.save_canva_app({"clear": True})["has_secret"])

    def test_sign_in_uses_pkce_and_one_time_state(self) -> None:
        self.store.save_canva_app({"client_id": "OC-AbC123", "client_secret": "shh"})
        url = self.store.canva_start("http://127.0.0.1:8000/cb")
        state = parse_qs(urlparse(url).query)["state"][0]
        with self.assertRaises(ValueError):
            self.store.canva_finish("wrong", "code-1")
        with self.assertRaises(ValueError):
            self.store.canva_finish(state, "code-1")
        url = self.store.canva_start("http://127.0.0.1:8000/cb")
        state = parse_qs(urlparse(url).query)["state"][0]
        self.store._canva_pending["at"] -= 700
        with self.assertRaises(ValueError):
            self.store.canva_finish(state, "code-1")
        url = self.store.canva_start("http://127.0.0.1:8000/cb")
        self.store.canva_finish(parse_qs(urlparse(url).query)["state"][0], "code-1")
        authorize = [c for c in self.fake.calls if c[0] == "authorize"][-1]
        exchange = [c for c in self.fake.calls if c[0] == "exchange"][-1]
        import base64
        import hashlib
        expected = base64.urlsafe_b64encode(hashlib.sha256(exchange[4].encode()).digest()).decode().rstrip("=")
        self.assertEqual(authorize[3], expected)
        self.assertEqual((exchange[3], exchange[5]), ("code-1", "http://127.0.0.1:8000/cb"))

    def test_refresh_and_expiry(self) -> None:
        self.connect()
        self.store.canva_templates()
        self.assertEqual(self.fake.calls[-1], ("templates", "tok-1"))
        self.store.data["cards"]["canva"]["expires_at"] = time.time() - 5
        self.store.canva_templates()
        self.assertEqual(self.fake.calls[-1], ("templates", "tok-2"))
        self.assertEqual(self.store.data["cards"]["canva"]["refresh_token"], "ref-1")
        self.store.data["cards"]["canva"]["expires_at"] = time.time() - 5
        self.fake.expired = True
        with self.assertRaises(ValueError):
            self.store.canva_templates()
        self.assertFalse(self.store.card_settings()["canva"]["connected"])

    def test_signed_out_by_canva(self) -> None:
        self.connect()

        def revoked(token):
            raise app.CanvaAuthError("revoked")

        self.fake.brand_templates = revoked
        with self.assertRaises(ValueError):
            self.store.canva_templates()
        self.assertFalse(self.store.card_settings()["canva"]["connected"])

    def test_autofill_sends_text_and_original_photo(self) -> None:
        self.connect()
        with self.assertRaises(ValueError):
            self.store.canva_autofill({"player_id": self.ava["id"], "values": {"NAME": "Ava"}})
        self.store.update_card_settings({"canva_template": {
            "id": "BT1", "title": "Lightning card", "field_map": {"NAME": "name", "AVG": "avg", "PHOTO": "photo", "LOGO": "name"},
        }})
        self.store.set_player_photo(self.ava["id"], JPEG, thumb=PNG)
        result = self.store.canva_autofill({"player_id": self.ava["id"], "values": {"NAME": "Ava Martinez", "AVG": ".389", "EXTRA": "x"}})
        self.assertEqual(result["edit_url"], "https://www.canva.com/design/D1/edit")
        upload = next(c for c in self.fake.calls if c[0] == "upload")
        self.assertEqual((upload[2], upload[3]), (JPEG, "Ava Martinez photo"))
        _, _, template_id, title, data = self.fake.calls[-1]
        self.assertEqual((template_id, title), ("BT1", "Ava Martinez Lightning card"))
        self.assertEqual(data, {
            "NAME": {"type": "text", "text": "Ava Martinez"},
            "AVG": {"type": "text", "text": ".389"},
            "PHOTO": {"type": "image", "asset_id": "asset-9"},
        })
        with self.assertRaises(KeyError):
            self.store.canva_autofill({"player_id": "player-nope", "values": {}})

    def test_autofill_without_matches(self) -> None:
        self.connect()
        self.store.update_card_settings({"canva_template": {"id": "BT1", "title": "Card", "field_map": {}}})
        with self.assertRaises(ValueError):
            self.store.canva_autofill({"player_id": self.ava["id"], "values": {}})


class SavedCardStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.ava = self.store.add_player({"name": "Ava Martinez", "number": 12, "position": "Pitcher"})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def files(self) -> list[str]:
        folder = self.store.saved_card_dir
        return sorted(p.name for p in folder.iterdir()) if folder.exists() else []

    def test_save_replace_and_remove(self) -> None:
        front, back = PNG + b"front", PNG + b"back"
        saved = self.store.save_player_card(self.ava, front, back, "lightning", "Lightning", "2026", "Coach")
        self.assertEqual(
            {k: saved[k] for k in ("player_id", "template", "template_name", "season", "by", "size")},
            {"player_id": self.ava, "template": "lightning", "template_name": "Lightning", "season": "2026", "by": "Coach", "size": len(front) + len(back)},
        )
        self.assertEqual(len(self.files()), 2)
        path, entry = self.store.saved_card_image(self.ava, "back")
        self.assertEqual((path.read_bytes(), entry["player_name"]), (back, "Ava Martinez"))
        again = self.store.save_player_card(self.ava, PNG + b"f2", PNG + b"b2", "classic", "Classic")
        self.assertNotEqual(again["version"], saved["version"])
        self.assertEqual(len(self.files()), 2)
        self.assertEqual(self.store.saved_card_image(self.ava, "front")[0].read_bytes(), PNG + b"f2")
        self.assertEqual(list(app.Store(self.store.path).saved_cards()), [self.ava])
        self.assertNotIn("front", json.dumps(self.store.saved_cards()[self.ava]))
        self.store.remove_saved_card(self.ava)
        self.assertEqual((self.store.saved_cards(), self.files()), ({}, []))
        with self.assertRaises(KeyError):
            self.store.remove_saved_card(self.ava)
        with self.assertRaises(KeyError):
            self.store.saved_card_image(self.ava, "front")

    def test_rejects_bad_cards(self) -> None:
        for front, back in ((b"", PNG), (PNG, b""), (JPEG, PNG), (PNG, b"<svg/>"), (PNG + b"\x00" * app.MAX_SAVED_CARD_BYTES, PNG)):
            with self.assertRaises(ValueError):
                self.store.save_player_card(self.ava, front, back)
        with self.assertRaises(KeyError):
            self.store.save_player_card("player-nope", PNG, PNG)
        with self.assertRaises(KeyError):
            self.store.saved_card_image(self.ava, "side")
        self.assertEqual(self.files(), [])

    def test_deleting_player_removes_card(self) -> None:
        self.store.save_player_card(self.ava, PNG, PNG)
        self.store.delete_player(self.ava)
        self.assertEqual((self.store.saved_cards(), self.files()), ({}, []))


class CardPdfTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        team = self.store.list_teams()[0]["id"]
        self.ava = self.store.add_player({"name": "Ava (Ace) Martinez", "position": "Pitcher", "team_id": team})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Catcher", "team_id": team})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_pdf_embeds_both_sides_at_card_size(self) -> None:
        front, back = real_jpeg(), real_jpeg(1500, 2100)
        self.assertEqual(app.jpeg_size(back), (1500, 2100, 3))
        pdf = app.player_card_pdf("Ava (Ace) Martinez", front, back)
        self.assertTrue(pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF"))
        self.assertIn(front, pdf)
        self.assertIn(back, pdf)
        self.assertIn(b"/Width 1500 /Height 2100", pdf)
        self.assertIn(b"q 180 0 0 252 ", pdf)
        self.assertIn(b"(Ava \\(Ace\\) Martinez)", pdf)
        xref = int(pdf.rsplit(b"startxref\n", 1)[1].split(b"\n")[0])
        self.assertTrue(pdf[xref:].startswith(b"xref"))
        with self.assertRaises(ValueError):
            app.player_card_pdf("x", PNG, back)

    def test_send_card_messages_family_with_pdf(self) -> None:
        sent = self.store.send_player_card(self.ava, real_jpeg(), real_jpeg(), "  Great   season ", False, None, "Coach")
        self.assertEqual(sent["attachment"]["name"], "Ava-Ace-Martinez-player-card.pdf")
        self.assertNotIn("file", sent["attachment"])
        self.assertTrue(sent["body"].endswith("Great season"))
        inbox = self.store.messages_for_player(self.ava)
        self.assertEqual((inbox[0]["attachment"]["type"], "file" in inbox[0]["attachment"]), ("application/pdf", False))
        self.assertEqual(self.store.messages_for_player(self.zoe), [])
        family = {"role": "player", "player_id": self.ava}
        path, entry = self.store.message_attachment(sent["id"], family, None)
        self.assertTrue(path.read_bytes().startswith(b"%PDF"))
        with self.assertRaises(KeyError):
            self.store.message_attachment(sent["id"], {"role": "player", "player_id": self.zoe}, None)
        with self.assertRaises(KeyError):
            self.store.message_attachment(sent["id"], {"role": "staff"}, {"team-other"})
        self.assertNotIn("file", json.dumps(self.store.list_messages()))
        self.store.delete_message(sent["id"])
        self.assertFalse(path.exists())
        for front, back in ((b"", real_jpeg()), (PNG, real_jpeg()), (real_jpeg(), b"\xff\xd8junk")):
            with self.assertRaises(ValueError):
                self.store.send_player_card(self.ava, front, back, "", False, None, "Coach")
        self.assertEqual(list(self.store.message_file_dir.iterdir()), [])
        with self.assertRaises(PermissionError):
            self.store.send_player_card(self.ava, real_jpeg(), real_jpeg(), "", False, {"team-other"}, "Coach")


class CardHttpTests(unittest.TestCase):
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_staff = test_app.HttpTests.login_staff
    make_staff = test_app.HttpTests.make_staff
    sign_out = test_app.HttpTests.sign_out

    def setUp(self) -> None:
        test_app.HttpTests.setUp(self)
        self.store.canva = self.fake = FakeCanva()
        self.ava = self.store.add_player({"name": "Ava Martinez", "position": "Pitcher"})

    def raw(self, method: str, path: str, body: bytes = b"", headers: dict | None = None) -> tuple[int, bytes, dict]:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        send = {"Cookie": self.cookie or "", "X-CSRF-Token": self.csrf or ""}
        send.update(headers or {})
        conn.request(method, path, body=body or None, headers=send)
        resp = conn.getresponse()
        data = resp.read()
        out = (resp.status, data, {k.lower(): v for k, v in resp.getheaders()})
        conn.close()
        return out

    def test_settings_and_designs(self) -> None:
        status, s = self.call("GET", "/api/cards")
        self.assertEqual((status, s["template"]), (200, "lightning"))
        status, s = self.call("PUT", "/api/cards", {"template": "clean", "stats": ["hr"]})
        self.assertEqual((status, s["template"], s["stats"]), (200, "clean", ["hr"]))
        self.assertEqual(self.call("PUT", "/api/cards", {"template": "holo"})[0], 400)
        status, body, _ = self.raw("POST", "/api/cards/templates", PNG, {"X-Template-Name": "Team%20frame", "X-Template-Layout": "window"})
        s = json.loads(body)
        self.assertEqual((status, s["custom"][0]["name"]), (201, "Team frame"))
        tid = s["custom"][0]["id"]
        status, body, headers = self.raw("GET", f"/api/cards/templates/{tid}/image")
        self.assertEqual((status, body, headers["content-type"]), (200, PNG, "image/png"))
        self.assertEqual(self.raw("POST", "/api/cards/templates", GIF)[0], 400)
        self.assertEqual(self.call("DELETE", f"/api/cards/templates/{tid}")[0], 200)
        self.assertEqual(self.raw("GET", f"/api/cards/templates/{tid}/image")[0], 404)

    def test_permissions(self) -> None:
        self.make_staff("Morgan", "Manager", "manager-pass")
        self.make_staff("Rita", "Read-only", "reader-pass")
        self.sign_out()
        self.assertEqual(self.call("GET", "/api/cards")[0], 401)
        self.login_staff("Rita", "reader-pass")
        self.assertEqual(self.call("GET", "/api/cards")[0], 403)
        self.assertEqual(self.call("PUT", "/api/cards", {"template": "clean"})[0], 403)
        self.login_staff("Morgan", "manager-pass")
        self.assertEqual(self.call("GET", "/api/cards")[0], 200)
        self.assertEqual(self.call("PUT", "/api/cards", {"template": "clean"})[0], 200)
        self.assertEqual(self.raw("POST", "/api/cards/templates", PNG)[0], 201)
        self.assertEqual(self.call("PUT", "/api/cards/canva", {"client_id": "OC-AbC123", "client_secret": "s"})[0], 403)
        self.assertEqual(self.call("POST", "/api/cards/canva/connect", {})[0], 403)
        self.assertEqual(self.call("DELETE", "/api/cards/canva")[0], 403)

    def test_connect_through_public_callback(self) -> None:
        self.assertEqual(self.call("PUT", "/api/cards/canva", {"client_id": "OC-AbC123", "client_secret": "shh"})[0], 200)
        status, out = self.call("POST", "/api/cards/canva/connect", {})
        self.assertEqual(status, 200)
        self.assertEqual(out["redirect_uri"], f"http://127.0.0.1:{self.port}/api/cards/canva/callback")
        state = parse_qs(urlparse(out["url"]).query)["state"][0]
        signed_in = (self.cookie, self.csrf)
        self.sign_out()
        status, body, headers = self.raw("GET", "/api/cards/canva/callback?state=forged&code=c")
        self.assertEqual(status, 200)
        self.assertIn(b"sign-in link expired", body)
        self.assertIn("default-src 'none'", headers["content-security-policy"])
        status, out = self.call("POST", "/api/cards/canva/connect", {})
        self.assertEqual(status, 401)
        self.cookie, self.csrf = signed_in
        _, out = self.call("POST", "/api/cards/canva/connect", {})
        state = parse_qs(urlparse(out["url"]).query)["state"][0]
        self.sign_out()
        status, body, _ = self.raw("GET", f"/api/cards/canva/callback?state={state}&code=c%3C1")
        self.assertIn(b"connected to Canva as Coach Kim", body)
        status, body, _ = self.raw("GET", "/api/cards/canva/callback?error=access_denied&error_description=%3Cb%3Eno%3C/b%3E")
        self.assertIn(b"&lt;b&gt;no&lt;/b&gt;", body)
        self.cookie, self.csrf = signed_in
        status, s = self.call("GET", "/api/cards")
        self.assertEqual((s["canva"]["connected"], s["canva"]["account"]), (True, "Coach Kim"))
        self.assertNotIn("shh", json.dumps(s))
        status, out = self.call("GET", "/api/cards/canva/templates")
        self.assertEqual((status, out["templates"][0]["id"]), (200, "BT1"))
        status, out = self.call("GET", "/api/cards/canva/templates/BT1")
        self.assertEqual((status, out["fields"]["PHOTO"]), (200, "image"))
        self.call("PUT", "/api/cards", {"canva_template": {"id": "BT1", "title": "Card", "field_map": {"NAME": "name"}}})
        status, made = self.call("POST", "/api/cards/canva/autofill", {"player_id": self.ava["id"], "values": {"NAME": "Ava"}})
        self.assertEqual((status, made["edit_url"]), (200, "https://www.canva.com/design/D1/edit"))
        status, s = self.call("DELETE", "/api/cards/canva")
        self.assertEqual((status, s["connected"]), (200, False))


    def test_saved_cards(self) -> None:
        body = PNG + b"front" + PNG + b"back"
        headers = {"X-Front-Length": str(len(PNG) + 5), "X-Card-Template": "lightning", "X-Card-Template-Name": "Lightning", "X-Card-Season": "2026"}
        status, data, _ = self.raw("POST", f"/api/cards/saved/{self.ava['id']}", body, headers)
        saved = json.loads(data)
        self.assertEqual((status, saved["template_name"], saved["by"]), (200, "Lightning", "Coach"))
        status, out = self.call("GET", "/api/cards/saved")
        self.assertEqual((status, list(out["saved"])), (200, [self.ava["id"]]))
        status, data, headers = self.raw("GET", f"/api/cards/saved/{self.ava['id']}/back?download=1")
        self.assertEqual((status, data, headers["content-type"]), (200, PNG + b"back", "image/png"))
        self.assertIn('filename="Ava-Martinez-card-back.png"', headers["content-disposition"])
        status, _, headers = self.raw("GET", f"/api/cards/saved/{self.ava['id']}/front")
        self.assertEqual(self.raw("GET", f"/api/cards/saved/{self.ava['id']}/front", headers={"If-None-Match": headers["etag"]})[0], 304)
        self.assertEqual(self.raw("POST", f"/api/cards/saved/{self.ava['id']}", body, {"X-Front-Length": "0"})[0], 400)
        self.assertEqual(self.raw("POST", "/api/cards/saved/player-nope", body, {"X-Front-Length": str(len(PNG) + 5)})[0], 404)
        self.make_staff("Rita", "Read-only", "reader-pass")
        coach = (self.cookie, self.csrf)
        self.login_staff("Rita", "reader-pass")
        self.assertEqual(self.call("GET", "/api/cards/saved")[0], 403)
        self.assertEqual(self.raw("GET", f"/api/cards/saved/{self.ava['id']}/front")[0], 403)
        self.assertEqual(self.call("DELETE", f"/api/cards/saved/{self.ava['id']}")[0], 403)
        self.cookie, self.csrf = coach
        self.assertEqual(self.call("DELETE", f"/api/cards/saved/{self.ava['id']}")[0], 200)
        self.assertEqual(self.raw("GET", f"/api/cards/saved/{self.ava['id']}/front")[0], 404)

    def test_send_card_to_family_and_download(self) -> None:
        front, back = real_jpeg(), real_jpeg()
        headers = {"X-Front-Length": str(len(front)), "X-Card-Note": "Nice%20work"}
        status, data, _ = self.raw("POST", f"/api/cards/send/{self.ava['id']}", front + back, headers)
        sent = json.loads(data)
        self.assertEqual((status, sent["attachment"]["name"]), (201, "Ava-Martinez-player-card.pdf"), sent)
        status, data, out = self.raw("GET", f"/api/messages/{sent['id']}/attachment?download=1")
        self.assertEqual((status, out["content-type"], data[:5]), (200, "application/pdf", b"%PDF-"))
        self.assertIn('attachment; filename="Ava-Martinez-player-card.pdf"', out["content-disposition"])
        self.assertTrue(self.raw("GET", f"/api/messages/{sent['id']}/attachment")[2]["content-disposition"].startswith("inline"))
        self.store.set_player_login(self.ava["id"], "avam", "player-pass")
        self.sign_out()
        self._login({"username": "avam", "password": "player-pass"})
        self.assertEqual(self.raw("GET", f"/api/messages/{sent['id']}/attachment")[0], 200)
        self.assertEqual(self.raw("POST", f"/api/cards/send/{self.ava['id']}", front + back, headers)[0], 403)

    def test_saved_cards_follow_team_scope(self) -> None:
        other = self.store.add_team({"name": "Alpha-2032", "sport": "Softball"})["id"]
        mine = self.store.list_teams()[0]["id"]
        bea = self.store.add_player({"name": "Bea Lopez", "position": "Catcher", "team_id": other})["id"]
        self.store.update_player(self.ava["id"], {"team_id": mine})
        for pid in (self.ava["id"], bea):
            self.store.save_player_card(pid, PNG, PNG)
        sid = self.make_staff("Morgan", "Manager", "manager-pass")
        self.store.update_staff(sid, {"team_ids": [mine]})
        self.login_staff("Morgan", "manager-pass")
        self.assertEqual(list(self.call("GET", "/api/cards/saved")[1]["saved"]), [self.ava["id"]])
        self.assertEqual(self.raw("GET", f"/api/cards/saved/{bea}/front")[0], 404)
        self.assertEqual(self.call("DELETE", f"/api/cards/saved/{bea}")[0], 404)
        self.assertEqual(self.raw("POST", f"/api/cards/saved/{bea}", PNG + PNG, {"X-Front-Length": str(len(PNG))})[0], 404)


if __name__ == "__main__":
    unittest.main()
