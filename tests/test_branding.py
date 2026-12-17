#!/usr/bin/env python3
"""Tests for club branding: name, colors, background mode and logos."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


class BrandingStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data.json"
        self.store = app.Store(self.path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_defaults(self) -> None:
        view = self.store.branding()
        for key, value in app.BRAND_DEFAULTS.items():
            self.assertEqual(view[key], value)
        self.assertFalse(view["custom"])
        self.assertEqual((view["logo_version"], view["icon_version"]), ("", ""))

    def test_update_validates_and_persists(self) -> None:
        view = self.store.update_branding(
            {"club_name": "  Riverside   Rockets ", "primary": "#3B82F6", "secondary": "#93c5fd", "accent": "#f6c552", "mode": "light"},
            by="Tom Harrop",
        )
        self.assertEqual(view["club_name"], "Riverside Rockets")
        self.assertEqual((view["primary"], view["mode"], view["updated_by"]), ("#3b82f6", "light", "Tom Harrop"))
        self.assertTrue(view["custom"])
        reloaded = app.Store(self.path).branding()
        self.assertEqual(reloaded["club_name"], "Riverside Rockets")
        for bad in ({"primary": "blue"}, {"accent": "#12345"}, {"mode": "neon"}, {"club_name": " "}, {"club_name": "x" * 61}):
            with self.assertRaises(ValueError):
                self.store.update_branding(bad)
        self.assertEqual(self.store.branding()["primary"], "#3b82f6")

    def test_partial_update_keeps_other_fields(self) -> None:
        self.store.update_branding({"club_name": "Rockets", "accent": "#ff0000"})
        view = self.store.update_branding({"primary": "#000000"})
        self.assertEqual((view["club_name"], view["accent"], view["secondary"]), ("Rockets", "#ff0000", app.BRAND_DEFAULTS["secondary"]))

    def test_corrupt_stored_values_fall_back(self) -> None:
        self.store.data["branding"] = {"primary": "red", "mode": "x", "club_name": 5, "logo": "nope"}
        view = self.store.branding()
        self.assertEqual((view["primary"], view["mode"], view["club_name"]), (app.BRAND_DEFAULTS["primary"], "dark", "5"))
        self.assertEqual(view["logo_version"], "")

    def test_logo_upload_replace_remove_and_reset(self) -> None:
        view = self.store.set_brand_image("logo", PNG, by="Coach")
        self.assertTrue(view["logo_version"])
        first = self.store.data["branding"]["logo"]["stored"]
        self.assertTrue((self.store.brand_dir / first).is_file())
        self.store.set_brand_image("logo", PNG)
        self.assertFalse((self.store.brand_dir / first).exists())
        path, kind, _v = self.store.brand_image("logo")
        self.assertEqual((path.read_bytes(), kind), (PNG, "image/png"))
        self.store.set_brand_image("icon", PNG)
        self.assertEqual(self.store.remove_brand_image("icon")["icon_version"], "")
        with self.assertRaises(KeyError):
            self.store.brand_image("icon")
        self.store.update_branding({"club_name": "Rockets"})
        logo_file = path
        view = self.store.reset_branding()
        self.assertFalse(view["custom"])
        self.assertEqual(view["club_name"], "Alpha")
        self.assertFalse(logo_file.exists())

    def test_light_background_logo_is_its_own_upload(self) -> None:
        view = self.store.set_brand_image("logo_light", PNG, by="Coach")
        self.assertTrue(view["logo_light_version"])
        self.assertEqual(view["logo_version"], "")
        self.assertTrue(view["custom"])
        path, kind, _v = self.store.brand_image("logo_light")
        self.assertEqual((path.read_bytes(), kind), (PNG, "image/png"))
        self.assertEqual(self.store.remove_brand_image("logo_light")["logo_light_version"], "")
        self.assertFalse(path.exists())
        self.store.set_brand_image("logo_light", PNG)
        light_file, _k, _v = self.store.brand_image("logo_light")
        self.store.reset_branding()
        self.assertFalse(light_file.exists())

    def test_logo_path_for_each_background_falls_back(self) -> None:
        self.assertEqual(app.brand_logo_path(self.store.branding(), "light"), "/static/logo.png")
        dark = self.store.set_brand_image("logo", PNG)["logo_version"]
        view = self.store.branding()
        self.assertEqual(app.brand_logo_path(view, "light"), f"/api/branding/logo?v={dark}")
        light = self.store.set_brand_image("logo_light", PNG)["logo_light_version"]
        view = self.store.branding()
        self.assertEqual(app.brand_logo_path(view, "light"), f"/api/branding/logo_light?v={light}")
        self.assertEqual(app.brand_logo_path(view, "dark"), f"/api/branding/logo?v={dark}")
        self.store.remove_brand_image("logo")
        self.assertEqual(app.brand_logo_path(self.store.branding(), "dark"), f"/api/branding/logo_light?v={light}")

    def test_logo_rejects_bad_files(self) -> None:
        with self.assertRaises(ValueError):
            self.store.set_brand_image("logo", b"")
        with self.assertRaises(ValueError):
            self.store.set_brand_image("logo", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>")
        with self.assertRaises(ValueError):
            self.store.set_brand_image("logo", PNG + b"\x00" * app.MAX_BRAND_IMAGE_BYTES)
        with self.assertRaises(KeyError):
            self.store.set_brand_image("banner", PNG)


class BrandedEmailTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_login_style_defaults_and_validation(self) -> None:
        view = self.store.branding()
        self.assertEqual(view["login"], app.LOGIN_DEFAULTS)
        self.assertFalse(view["custom"])
        view = self.store.update_branding(
            {"login": {"bg": "#0A1B2C", "embers": "lively", "corners": "rounded", "title": "  Hello   Hawks ", "sub": ""}},
            by="Tom",
        )
        login = view["login"]
        self.assertEqual((login["bg"], login["embers"], login["corners"], login["title"]), ("#0a1b2c", "lively", "rounded", "Hello Hawks"))
        self.assertEqual(login["sub"], app.LOGIN_DEFAULTS["sub"])
        self.assertTrue(view["custom"])
        self.assertEqual(
            self.store.data["branding"]["login"],
            {"bg": "#0a1b2c", "embers": "lively", "corners": "rounded", "title": "Hello Hawks"},
        )
        for bad in (
            {"login": {"bg": "navy"}},
            {"login": {"embers": "wild"}},
            {"login": {"font": "comic"}},
            {"login": {"title": "x" * 61}},
            {"login": {"sub": "x" * 121}},
            {"login": "dark"},
        ):
            with self.assertRaises(ValueError, msg=bad):
                self.store.update_branding(bad)
        self.assertEqual(self.store.branding()["login"]["bg"], "#0a1b2c")

    def test_login_style_merges_and_returns_to_defaults(self) -> None:
        self.store.update_branding({"login": {"glow": "strong", "trace": "off"}})
        view = self.store.update_branding({"login": {"glow": "normal", "flash": "off", "unknown": "x"}})
        self.assertEqual((view["login"]["glow"], view["login"]["trace"], view["login"]["flash"]), ("normal", "off", "off"))
        self.assertEqual(self.store.data["branding"]["login"], {"trace": "off", "flash": "off"})
        view = self.store.update_branding({"login": {"trace": "on", "flash": "on"}})
        self.assertEqual(view["login"], app.LOGIN_DEFAULTS)
        self.assertFalse(view["custom"])
        self.store.update_branding({"club_name": "Rockets"})
        self.assertEqual(self.store.branding()["login"], app.LOGIN_DEFAULTS)

    def test_login_style_does_not_touch_other_branding_and_reset_clears_it(self) -> None:
        self.store.update_branding({"club_name": "Rockets", "login": {"panel": "#ffffff"}})
        self.store.update_branding({"accent": "#ff0000"})
        view = self.store.branding()
        self.assertEqual((view["club_name"], view["login"]["panel"]), ("Rockets", "#ffffff"))
        view = self.store.reset_branding("Coach")
        self.assertEqual(view["login"], app.LOGIN_DEFAULTS)

    def test_corrupt_stored_login_style_falls_back(self) -> None:
        self.store.data["branding"] = {"login": {"bg": "red", "embers": 5, "title": ["x"], "font": "serif", "sub": "y" * 500}}
        login = self.store.branding()["login"]
        self.assertEqual((login["bg"], login["embers"], login["title"], login["sub"]), (
            app.LOGIN_DEFAULTS["bg"], "normal", app.LOGIN_DEFAULTS["title"], app.LOGIN_DEFAULTS["sub"]))
        self.assertEqual(login["font"], "serif")
        self.store.data["branding"] = {"login": "nope"}
        self.assertEqual(self.store.branding()["login"], app.LOGIN_DEFAULTS)

    def test_script_defaults_match_server_defaults(self) -> None:
        """static/login-style.js keeps its own copy of the defaults."""
        script = (ROOT / "static" / "login-style.js").read_text(encoding="utf-8")
        block = script[script.index("const DEFAULTS = {") : script.index("};", script.index("const DEFAULTS = {"))]
        found = dict(re.findall(r'(\w+): "([^"]*)"', block))
        self.assertEqual(found, app.LOGIN_DEFAULTS)
        for key, options in app.LOGIN_CHOICES.items():
            self.assertIn(app.LOGIN_DEFAULTS[key], options)

    def test_html_uses_club_name_color_and_escapes_text(self) -> None:
        self.store.update_branding({"club_name": "River <Hawks>", "accent": "#123abc"}, "coach")
        html_body, images = self.store._branded_email("Hi <b>all</b>\nline two\n\nSecond paragraph")
        self.assertIn("border-top:5px solid #123abc", html_body)
        self.assertIn("Sent by River &lt;Hawks&gt;", html_body)
        self.assertIn("Hi &lt;b&gt;all&lt;/b&gt;<br>line two</p>", html_body)
        self.assertEqual(html_body.count("<p "), 2)
        self.assertIn('src="cid:club-logo"', html_body)
        self.assertEqual(images[0][1:], ("png", "club-logo"))
        self.assertEqual(images[0][0], (app.STATIC_DIR / "logo.png").read_bytes())

    def test_uploaded_logo_is_the_inline_image(self) -> None:
        self.store.set_brand_image("logo", PNG, "coach")
        _html, images = self.store._branded_email("Hello")
        self.assertEqual(images, ((PNG, "png", "club-logo"),))

    def test_light_background_logo_wins_in_emails(self) -> None:
        self.store.set_brand_image("logo", PNG, "coach")
        light = PNG + b"light"
        self.store.set_brand_image("logo_light", light, "coach")
        _html, images = self.store._branded_email("Hello")
        self.assertEqual(images, ((light, "png", "club-logo"),))

    def test_email_message_has_text_html_and_logo(self) -> None:
        sent = []

        class FakeSMTP:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def starttls(self, **kwargs):
                pass

            def send_message(self, msg):
                sent.append(msg)

        notifier = app.Notifier({})
        notifier.smtp_host, notifier.smtp_port, notifier.smtp_from = "smtp.test", 587, "club@test"
        original = app.smtplib.SMTP
        app.smtplib.SMTP = FakeSMTP
        try:
            html_body, images = self.store._branded_email("Practice moved to 6pm.")
            notifier.send_email("mom@test", "Subject", "Practice moved to 6pm.", html_body, images, reply_to="coach@test")
        finally:
            app.smtplib.SMTP = original
        msg = sent[0]
        self.assertEqual((msg["From"], msg["Reply-To"]), ("club@test", "coach@test"))
        self.assertEqual(msg.get_content_type(), "multipart/alternative")
        self.assertEqual(msg.get_body(("plain",)).get_content().strip(), "Practice moved to 6pm.")
        self.assertIn("Practice moved to 6pm.", msg.get_body(("html",)).get_content())
        logo = [part for part in msg.walk() if part.get_content_type() == "image/png"]
        self.assertEqual(logo[0]["Content-ID"], "<club-logo>")

    def test_test_messages_use_club_name(self) -> None:
        sent = []

        class Recorder:
            email_ready = text_ready = True

            def send_email(self, to, subject, body, html_body="", images=(), message_id="", reply_to=""):
                sent.append((subject, "River Hawks" in html_body, len(images)))

            def send_text(self, to, body):
                sent.append((body,))

        self.store.update_branding({"club_name": "River Hawks"}, "coach")
        self.store.notifier = Recorder()
        self.store.test_delivery({"channel": "email", "to": "me@example.com"})
        self.store.test_delivery({"channel": "text", "to": "555-123-9999"})
        self.assertEqual(sent, [
            ("Test email from River Hawks", True, 1),
            ("Test text from River Hawks: texting is set up.",),
        ])


class BrandingHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    give_player_login = test_app.HttpTests.give_player_login
    sign_out = test_app.HttpTests.sign_out

    def test_admin_edits_and_anyone_reads(self) -> None:
        status, view = self.call("PUT", "/api/branding", {"club_name": "Rockets", "primary": "#3b82f6"})
        self.assertEqual((status, view.get("club_name")), (200, "Rockets"), view)
        status, view = self.call("PUT", "/api/branding", {"primary": "nope"})
        self.assertEqual(status, 400)
        status, view = self.call("POST", "/api/branding/logo", raw=PNG)
        self.assertEqual(status, 200, view)
        self.assertTrue(view["logo_version"])

        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()

        status, view = self.call("GET", "/api/branding")
        self.assertEqual((status, view["club_name"], view["primary"]), (200, "Rockets", "#3b82f6"))
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", "/api/branding/logo")
        response = conn.getresponse()
        self.assertEqual((response.status, response.getheader("Content-Type"), response.read()), (200, "image/png", PNG))
        conn.close()
        status, _ = self.call("GET", "/api/branding/icon")
        self.assertEqual(status, 404)
        status, _ = self.call("PUT", "/api/branding", {"club_name": "Hacked"})
        self.assertIn(status, (401, 403))

        self.login_player("ava7", "player-pass")
        for method, path, body, raw in (
            ("PUT", "/api/branding", {"club_name": "Hacked"}, None),
            ("POST", "/api/branding/logo", None, PNG),
            ("DELETE", "/api/branding/logo", None, None),
            ("DELETE", "/api/branding", None, None),
        ):
            status, _ = self.call(method, path, body, raw)
            self.assertEqual(status, 403, (method, path))
        self.sign_out()
        self.login_coach()
        status, view = self.call("DELETE", "/api/branding")
        self.assertEqual((status, view["club_name"], view["logo_version"]), (200, "Alpha", ""))

    def test_login_style_over_http(self) -> None:
        status, view = self.call("PUT", "/api/branding", {"login": {"mid": "#22c55e", "embers": "off", "title": "Go Hawks"}})
        self.assertEqual(status, 200, view)
        status, view = self.call("PUT", "/api/branding", {"login": {"mid": "green"}})
        self.assertEqual(status, 400)
        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()
        status, view = self.call("GET", "/api/branding")
        self.assertEqual((status, view["login"]["mid"], view["login"]["embers"], view["login"]["title"]), (200, "#22c55e", "off", "Go Hawks"))
        status, _ = self.call("PUT", "/api/branding", {"login": {"embers": "lively"}})
        self.assertIn(status, (401, 403))
        self.login_player("ava7", "player-pass")
        status, _ = self.call("PUT", "/api/branding", {"login": {"embers": "lively"}})
        self.assertEqual(status, 403)
        self.sign_out()
        self.login_coach()
        _s, view = self.call("GET", "/api/branding")
        self.assertEqual(view["login"]["embers"], "off")

    def test_only_the_preview_page_may_be_framed_by_the_app(self) -> None:
        for path, ancestors in (
            ("/static/login-preview.html", "frame-ancestors 'self'"),
            ("/", "frame-ancestors 'none'"),
            ("/static/privacy.html", "frame-ancestors 'none'"),
        ):
            conn = HTTPConnection(self.host, self.port, timeout=5)
            conn.request("GET", path)
            response = conn.getresponse()
            response.read()
            self.assertEqual(response.status, 200, path)
            self.assertIn(ancestors, response.getheader("Content-Security-Policy"), path)
            conn.close()
        for path in ("/static/login-style.js", "/static/login-preview.js"):
            conn = HTTPConnection(self.host, self.port, timeout=5)
            conn.request("GET", path)
            response = conn.getresponse()
            response.read()
            self.assertEqual((response.status, response.getheader("Content-Type").split(";")[0]), (200, "application/javascript"), path)
            conn.close()

    def test_light_background_logo_routes(self) -> None:
        status, view = self.call("POST", "/api/branding/logo_light", raw=PNG)
        self.assertEqual(status, 200, view)
        self.assertTrue(view["logo_light_version"])
        self.sign_out()
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", "/api/branding/logo_light")
        response = conn.getresponse()
        self.assertEqual((response.status, response.read()), (200, PNG))
        conn.close()
        status, _ = self.call("DELETE", "/api/branding/logo_light")
        self.assertIn(status, (401, 403))
        self.login_coach()
        status, view = self.call("DELETE", "/api/branding/logo_light")
        self.assertEqual((status, view["logo_light_version"]), (200, ""))
        self.assertEqual(app.support_action("POST", "/api/branding/logo_light"), "Uploaded the club logo for light backgrounds")
        self.assertEqual(app.support_action("DELETE", "/api/branding/logo"), "Removed the club logo")

    def test_branding_kept_in_data_file(self) -> None:
        self.call("PUT", "/api/branding", {"accent": "#ff8800"})
        data = json.loads(self.store.path.read_text(encoding="utf-8"))
        self.assertEqual(data["branding"]["accent"], "#ff8800")


if __name__ == "__main__":
    unittest.main()
