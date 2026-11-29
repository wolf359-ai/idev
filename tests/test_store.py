#!/usr/bin/env python3
"""Tests for the Team store page: shop links and team fundraisers."""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPConnection
import unittest
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app


class TeamStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.bats = self.store.add_team({"name": "12U Bats", "sport": "Baseball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]
        self.max = self.store.add_player({"name": "Max", "position": "Catcher", "team_id": self.bats})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def titles(self, pid: str) -> set:
        return {e["title"] for e in self.store.list_store({"role": "player", "player_id": pid})}

    def item(self, **fields) -> dict:
        payload = {"kind": "item", "title": "Bat bag", "category": "equipment", "url": "example.com/bag", **fields}
        return self.store.add_store_entry(payload, None, "Coach")

    def test_audience_by_sport_team_and_everyone(self) -> None:
        self.item(title="Softball gloves", sport="softball")
        self.item(title="Spirit hoodie", category="uniforms")
        self.item(title="Gold jersey", category="uniforms", team_id=self.gold, sport="Baseball")
        fund = self.store.add_store_entry(
            {"kind": "fundraiser", "title": "Cookie dough", "team_id": self.blue, "goal": "$2,500", "raised": "640.5"},
            None,
            "Coach",
        )
        self.assertEqual((fund["goal"], fund["raised"], fund["sport"]), (2500.0, 640.5, "Softball"))
        self.assertEqual(self.titles(self.ava), {"Softball gloves", "Spirit hoodie", "Gold jersey"})
        self.assertEqual(self.titles(self.zoe), {"Softball gloves", "Spirit hoodie", "Cookie dough"})
        self.assertEqual(self.titles(self.max), {"Spirit hoodie"})
        listed = {e["title"]: e for e in self.store.list_store({"role": "coach"})}
        self.assertEqual(listed["Softball gloves"]["audience"], "Softball players")
        self.assertEqual(listed["Softball gloves"]["audience_count"], 2)
        self.assertEqual(listed["Gold jersey"]["sport"], "Softball")
        self.assertEqual(listed["Spirit hoodie"]["audience"], "Everyone")

    def test_validation(self) -> None:
        with self.assertRaisesRegex(ValueError, "team this fundraiser"):
            self.store.add_store_entry({"kind": "fundraiser", "title": "Car wash"}, None, "Coach")
        with self.assertRaisesRegex(ValueError, "category"):
            self.item(category="snacks")
        with self.assertRaisesRegex(ValueError, "Goal"):
            self.store.add_store_entry({"kind": "fundraiser", "title": "x", "team_id": self.gold, "goal": "lots"}, None, "C")
        with self.assertRaisesRegex(ValueError, "end date"):
            self.store.add_store_entry(
                {"kind": "fundraiser", "title": "x", "team_id": self.gold, "starts": "2026-12-10", "ends": "2026-12-01"},
                None,
                "C",
            )
        with self.assertRaisesRegex(ValueError, "store item or a fundraiser"):
            self.store.add_store_entry({"kind": "coupon", "title": "x"}, None, "C")
        with self.assertRaises(PermissionError):
            self.store.add_store_entry(
                {"kind": "item", "title": "x", "category": "other", "url": "x.org"}, {self.gold}, "Staff"
            )
        with self.assertRaises(PermissionError):
            self.store.add_store_entry(
                {"kind": "item", "title": "x", "category": "other", "url": "x.org", "team_id": self.blue}, {self.gold}, "S"
            )

    def test_notify_edit_seen_and_delete(self) -> None:
        entry = self.item(title="Practice tees", sport="Softball", price="$18", deadline="2026-12-05", notify=True)
        self.assertEqual(entry["notified"], 2)
        message = self.store.data["messages"][-1]
        self.assertEqual(sorted(message["recipient_ids"]), sorted([self.ava, self.zoe]))
        self.assertIn('"Practice tees" ($18). Order by Sat Dec 5', message["body"])
        self.assertEqual(message["recipient_name"], "Softball players")
        quiet = self.item(title="Quiet")
        self.assertEqual(quiet["notified"], 0)

        edited = self.store.update_store_entry(
            entry["id"], {"title": "Practice tees", "category": "workout", "url": "x.org", "team_id": self.gold}, None
        )
        self.assertEqual((edited["category"], edited["audience"], edited["price"]), ("workout", "My team", ""))
        self.assertEqual(self.titles(self.zoe), {"Quiet"})
        again = self.store.notify_store_entry(entry["id"], {"message": "Bring cash"}, None, "Robin")
        self.assertEqual(again["notified"], 1)
        self.assertTrue(self.store.data["messages"][-1]["body"].endswith("Bring cash"))

        self.store.mark_store_seen(entry["id"], self.ava)
        mine = self.store.list_store({"role": "player", "player_id": self.ava})
        self.assertTrue(next(e for e in mine if e["id"] == entry["id"])["seen"])
        self.assertNotIn("created_by", mine[0])
        with self.assertRaises(KeyError):
            self.store.mark_store_seen(entry["id"], self.zoe)

        with self.assertRaises(PermissionError):
            self.store.delete_store_entry(quiet["id"], {self.gold})
        self.store.delete_store_entry(entry["id"], {self.gold})
        with self.assertRaises(KeyError):
            self.store.delete_store_entry(entry["id"], None)

    def soon(self, **delta) -> str:
        return (datetime.now(timezone.utc) + timedelta(**delta)).isoformat()

    def fund(self, **fields) -> dict:
        payload = {"kind": "fundraiser", "title": "Cookie dough", "team_id": self.gold, "goal": 1000, **fields}
        return self.store.add_store_entry(payload, None, "Coach")

    def test_draft_publish_and_notify_on_post(self) -> None:
        draft = self.fund(status="draft", notify=True)
        self.assertEqual((draft["status"], draft["notified"], draft["notify_on_post"]), ("draft", 0, True))
        self.assertEqual(self.titles(self.ava), set())
        with self.assertRaises(KeyError):
            self.store.mark_store_seen(draft["id"], self.ava)
        with self.assertRaisesRegex(ValueError, "Post it first"):
            self.store.notify_store_entry(draft["id"], {}, None, "Coach")
        edited = self.store.update_store_entry(draft["id"], {"title": "Cookie dough 2", "team_id": self.gold}, None)
        self.assertEqual(edited["status"], "draft")
        posted = self.store.publish_store_entry(draft["id"], {}, None, "Coach")
        self.assertEqual((posted["status"], posted["notified"]), ("posted", 1))
        self.assertNotIn("notify_on_post", posted)
        self.assertEqual(self.titles(self.ava), {"Cookie dough 2"})
        with self.assertRaisesRegex(ValueError, "already posted"):
            self.store.publish_store_entry(draft["id"], {}, None, "Coach")
        quiet = self.fund(title="Quiet", status="draft")
        posted = self.store.update_store_entry(quiet["id"], {"title": "Quiet", "team_id": self.gold, "status": "posted"}, None)
        self.assertEqual(posted["notified"], 0)
        self.assertNotIn("status", self.store.list_store({"role": "player", "player_id": self.ava})[0])

    def test_notify_later_posts_and_sends_when_due(self) -> None:
        later = self.soon(hours=2)
        draft = self.fund(status="draft", notify_at=later, notify_note="Order forms due Friday")
        before = len(self.store.data["messages"])
        self.assertEqual(self.store.deliver_due_store_notices(), 0)
        self.assertEqual(self.titles(self.ava), set())
        self.assertEqual(self.store.deliver_due_store_notices(datetime.now(timezone.utc) + timedelta(hours=3)), 1)
        self.assertEqual(self.titles(self.ava), {"Cookie dough"})
        self.assertEqual(len(self.store.data["messages"]), before + 1)
        self.assertTrue(self.store.data["messages"][-1]["body"].endswith("Order forms due Friday"))
        entry = next(e for e in self.store.list_store({"role": "coach"}) if e["id"] == draft["id"])
        self.assertEqual((entry["status"], entry["notify_at"]), ("posted", ""))

        posted = self.fund(title="Raffle")
        scheduled = self.store.notify_store_entry(posted["id"], {"at": self.soon(days=1), "message": "hi"}, None, "C")
        self.assertTrue(scheduled["notify_at"])
        self.assertEqual(self.store.cancel_store_notice(posted["id"], None)["notify_at"], "")
        with self.assertRaisesRegex(ValueError, "future"):
            self.fund(notify_at=self.soon(hours=-2))
        with self.assertRaisesRegex(ValueError, "date and time"):
            self.fund(notify_at="tomorrow")

    def test_reminders_go_to_reminders_inbox(self) -> None:
        ends = (date.today() + timedelta(days=10)).isoformat()
        entry = self.fund(ends=ends, raised=250, reminders=[self.soon(days=2), self.soon(days=5)], reminder_note="Bring order forms.")
        self.assertEqual([bool(r["sent_at"]) for r in entry["reminders"]], [False, False])
        self.assertEqual(self.store.deliver_due_store_notices(datetime.now(timezone.utc) + timedelta(days=3)), 1)
        alarms = self.store.alarms_for_player(self.ava)
        self.assertEqual(len(alarms), 1)
        self.assertIn('Reminder: the "Cookie dough" fundraiser ends', alarms[0]["text"])
        self.assertIn("$250 raised of $1,000 so far", alarms[0]["text"])
        self.assertTrue(alarms[0]["text"].endswith("Bring order forms."))
        self.assertEqual(self.store.alarms_for_player(self.zoe), [])
        # Editing keeps sent reminders and replaces the pending ones.
        edited = self.store.update_store_entry(
            entry["id"], {"title": "Cookie dough", "team_id": self.gold, "ends": ends, "reminders": [self.soon(days=8)]}, None
        )
        self.assertEqual([bool(r["sent_at"]) for r in edited["reminders"]], [True, False])
        # A reminder after the fundraiser has ended is skipped.
        self.assertEqual(self.store.deliver_due_store_notices(datetime.now(timezone.utc) + timedelta(days=20)), 0)
        self.assertTrue(self.store.list_store({"role": "coach"})[0]["reminders"][-1]["skipped"])
        with self.assertRaisesRegex(ValueError, "at most"):
            self.fund(reminders=[self.soon(days=1, minutes=i) for i in range(11)])
        draft = self.fund(title="Draft", status="draft", reminders=[self.soon(hours=1)])
        self.assertEqual(self.store.deliver_due_store_notices(datetime.now(timezone.utc) + timedelta(hours=2)), 0)
        self.assertFalse(next(e for e in self.store.data["store"] if e["id"] == draft["id"])["reminders"][0]["sent_at"])

    def test_survives_reload(self) -> None:
        self.item(title="Sliding shorts", category="workout")
        reopened = app.Store(self.store.path)
        self.assertEqual([e["title"] for e in reopened.list_store({"role": "coach"})], ["Sliding shorts"])

    def stored_files(self) -> list[str]:
        folder = self.store.store_image_dir
        return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []

    def test_image_upload_validation(self) -> None:
        entry = self.item()
        for name, data, message in (
            ("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><script/></svg>", "JPEG, PNG"),
            ("fake.png", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "isn't a JPEG"),
            ("doc.pdf", b"%PDF-1.4", "JPEG, PNG"),
            ("empty.png", b"", "empty"),
            ("huge.png", PNG + b"\0" * app.MAX_STORE_IMAGE_BYTES, "at most 8 MB"),
        ):
            with self.assertRaisesRegex(ValueError, message, msg=name):
                self.store.set_store_image(entry["id"], name, data, None)
        self.assertEqual(self.stored_files(), [])
        for name, data, kind in (
            ("bag.jpeg", JPEG, "image/jpeg"),
            ("bag.webp", b"RIFF\x10\0\0\0WEBPVP8 " + b"\0" * 8, "image/webp"),
            ("bag.gif", b"GIF89a" + b"\0" * 10, "image/gif"),
            ("BAG.PNG", PNG, "image/png"),
        ):
            view = self.store.set_store_image(entry["id"], name, data, None)
            self.assertTrue(view["has_image"])
            self.assertEqual(self.store.data["store"][0]["image"]["type"], kind)
        self.assertEqual(len(self.stored_files()), 1)
        with self.assertRaises(KeyError):
            self.store.set_store_image("shop_missing00", "a.png", PNG, None)

    def test_image_views_hide_the_stored_name(self) -> None:
        entry = self.item(team_id=self.gold)
        first = self.store.set_store_image(entry["id"], "bag.png", PNG, None)
        self.assertNotIn("image", first)
        self.assertEqual((first["has_image"], first["image_name"]), (True, "bag.png"))
        mine = self.store.list_store({"role": "player", "player_id": self.ava})[0]
        self.assertEqual((mine["has_image"], mine["image_version"]), (True, first["image_version"]))
        self.assertNotIn("image", mine)
        self.assertNotIn("image_name", mine)
        self.assertNotIn(self.stored_files()[0], repr(mine) + repr(first))
        second = self.store.set_store_image(entry["id"], "bag2.png", PNG, None)
        self.assertNotEqual(second["image_version"], first["image_version"])
        edited = self.store.update_store_entry(entry["id"], {"title": "New bag", "category": "equipment", "url": "x.org", "team_id": self.gold}, None)
        self.assertTrue(edited["has_image"])
        plain = self.item(title="No photo")
        self.assertEqual((plain["has_image"], plain["image_version"]), (False, ""))

    def test_image_access_rules(self) -> None:
        coach = {"role": "coach"}
        gold_item = self.item(team_id=self.gold)
        draft = self.item(title="Draft", team_id=self.gold, status="draft")
        shared = self.item(title="Everyone")
        for e in (gold_item, draft, shared):
            self.store.set_store_image(e["id"], "x.png", PNG, None)
        ava = {"role": "player", "player_id": self.ava}
        zoe = {"role": "player", "player_id": self.zoe}
        path, image = self.store.store_image(gold_item["id"], ava)
        self.assertEqual((path.read_bytes(), image["type"]), (PNG, "image/png"))
        for session, entry_id in ((zoe, gold_item["id"]), (ava, draft["id"])):
            with self.assertRaises(KeyError):
                self.store.store_image(entry_id, session)
        self.store.store_image(draft["id"], coach)
        self.store.store_image(shared["id"], zoe)
        sam = self.store.add_staff({"name": "Sam", "role": "Assistant", "access_level": "Manager", "team_ids": [self.blue]})
        staff_blue = {"role": "staff", "staff_id": sam["id"], "access_level": "Manager"}
        with self.assertRaises(KeyError):
            self.store.store_image(gold_item["id"], staff_blue)
        self.store.store_image(shared["id"], staff_blue)
        with self.assertRaises(PermissionError):
            self.store.set_store_image(shared["id"], "x.png", PNG, {self.gold})
        with self.assertRaises(KeyError):
            self.store.remove_store_image(gold_item["id"], {self.blue})

    def test_replace_remove_and_delete_clean_up_files(self) -> None:
        entry = self.item()
        self.store.set_store_image(entry["id"], "a.png", PNG, None)
        first = self.stored_files()
        self.store.set_store_image(entry["id"], "b.jpg", JPEG, None)
        second = self.stored_files()
        self.assertEqual(len(second), 1)
        self.assertNotEqual(first, second)
        self.assertTrue(second[0].endswith(".jpg"))
        removed = self.store.remove_store_image(entry["id"], None)
        self.assertFalse(removed["has_image"])
        self.assertEqual(self.stored_files(), [])
        with self.assertRaisesRegex(KeyError, "no photo"):
            self.store.store_image(entry["id"], {"role": "coach"})
        self.store.set_store_image(entry["id"], "c.png", PNG, None)
        self.assertEqual(len(self.stored_files()), 1)
        self.store.delete_store_entry(entry["id"], None)
        self.assertEqual(self.stored_files(), [])


PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\rIDATx\x9cc\xf8\xcf\xc0\xf0\x1f\x00\x05\x00\x01\xff\x89\x99=\x1d\x00\x00\x00\x00IEND\xaeB`\x82"
)
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01" + b"\0" * 20 + b"\xff\xd9"


class TeamStoreHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    give_player_login = test_app.HttpTests.give_player_login
    sign_out = test_app.HttpTests.sign_out

    def test_routes_and_permissions(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        team = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": team})
        status, item = self.call(
            "POST", "/api/store", {"kind": "item", "title": "Visor", "category": "uniforms", "url": "x.org", "notify": True}
        )
        self.assertEqual((status, item["notified"]), (201, 1), item)
        status, fund = self.call("POST", "/api/store", {"kind": "fundraiser", "title": "Raffle", "team_id": team, "goal": 1000})
        self.assertEqual(status, 201, fund)
        status, edited = self.call("PUT", f"/api/store/{fund['id']}", {"title": "Raffle", "team_id": team, "raised": 250})
        self.assertEqual((status, edited["raised"]), (200, 250.0))
        status, sent = self.call("POST", f"/api/store/{fund['id']}/notify", {})
        self.assertEqual((status, sent["notified"]), (200, 1))
        status, draft = self.call("POST", "/api/store", {"kind": "fundraiser", "title": "Draft", "team_id": team, "status": "draft"})
        self.assertEqual((status, draft["status"]), (201, "draft"))
        status, posted = self.call("POST", f"/api/store/{draft['id']}/publish", {"notify": False})
        self.assertEqual((status, posted["status"], posted["notified"]), (200, "posted", 0))
        later = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        status, scheduled = self.call("POST", f"/api/store/{draft['id']}/notify", {"at": later})
        self.assertEqual(status, 200)
        self.assertTrue(scheduled["notify_at"])
        status, cancelled = self.call("DELETE", f"/api/store/{draft['id']}/notify")
        self.assertEqual((status, cancelled["notify_at"]), (200, ""))
        self.call("DELETE", f"/api/store/{draft['id']}")

        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()
        self.login_player("ava7", "player-pass")
        status, listing = self.call("GET", "/api/store")
        self.assertEqual((status, {e["title"] for e in listing["store"]}), (200, {"Visor", "Raffle"}))
        status, _ = self.call("POST", f"/api/store/{item['id']}/seen", {})
        self.assertEqual(status, 200)
        for method, path, body in (
            ("POST", "/api/store", {"kind": "item"}),
            ("PUT", f"/api/store/{item['id']}", {}),
            ("DELETE", f"/api/store/{item['id']}", None),
            ("POST", f"/api/store/{item['id']}/notify", {}),
            ("POST", f"/api/store/{item['id']}/publish", {}),
            ("DELETE", f"/api/store/{item['id']}/notify", None),
        ):
            status, _ = self.call(method, path, body)
            self.assertEqual(status, 403, (method, path))

        self.sign_out()
        self.login_coach()
        status, _ = self.call("DELETE", f"/api/store/{item['id']}")
        self.assertEqual(status, 200)
        status, _ = self.call("DELETE", f"/api/store/{item['id']}")
        self.assertEqual(status, 404)

    def raw(self, method: str, path: str, data: bytes | None = None, headers: dict | None = None):
        conn = HTTPConnection(self.host, self.port, timeout=5)
        sent = dict(headers or {})
        if self.cookie:
            sent["Cookie"] = self.cookie
        if self.csrf and method != "GET":
            sent.setdefault("X-CSRF-Token", self.csrf)
        try:
            conn.request(method, path, body=data, headers=sent)
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def upload(self, entry_id: str, name: str, data: bytes, **headers):
        status, _h, body = self.raw(
            "POST", f"/api/store/{entry_id}/image", data,
            {"X-File-Name": quote(name), "Content-Type": "application/octet-stream", **headers},
        )
        return status, json.loads(body or b"{}")

    def test_image_upload_and_serving(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, blue = self.call("POST", "/api/teams", {"name": "14U Blue", "sport": "Softball"})
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        _s, zoe = self.call("POST", "/api/players", {"name": "Zoe", "position": "Catcher", "team_id": blue["id"]})
        _s, item = self.call("POST", "/api/store", {"kind": "item", "title": "Visor", "category": "uniforms", "url": "x.org", "team_id": gold})
        _s, draft = self.call("POST", "/api/store", {"kind": "fundraiser", "title": "Draft", "team_id": gold, "status": "draft"})

        status, view = self.upload(item["id"], "visor.png", PNG)
        self.assertEqual((status, view["has_image"], view["image_name"]), (200, True, "visor.png"), view)
        self.assertNotIn("image", view)
        status, bad = self.upload(item["id"], "x.svg", b"<svg/>")
        self.assertEqual((status, bad["error"]), (400, "Use a JPEG, PNG, WebP or GIF photo"))
        status, bad = self.upload(item["id"], "x.png", b"<html><script>")
        self.assertEqual(status, 400, bad)
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.putrequest("POST", f"/api/store/{item['id']}/image")
        for name, value in (("Cookie", self.cookie), ("X-CSRF-Token", self.csrf), ("X-File-Name", "big.png"),
                            ("Content-Length", str(app.MAX_STORE_IMAGE_BYTES + 1))):
            conn.putheader(name, value)
        conn.endheaders(PNG)
        response = conn.getresponse()
        bad = json.loads(response.read())
        conn.close()
        self.assertEqual(response.status, 400, bad)
        self.assertIn("8 MB", bad["error"])
        status, _ = self.upload(item["id"], "x.png", PNG, **{"X-CSRF-Token": "wrong"})
        self.assertEqual(status, 403)
        self.assertEqual(self.upload(draft["id"], "d.jpg", JPEG)[0], 200)

        status, headers, body = self.raw("GET", f"/api/store/{item['id']}/image?v={view['image_version']}")
        self.assertEqual((status, body, headers["Content-Type"]), (200, PNG, "image/png"))
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("private", headers["Cache-Control"])
        status, _h, _b = self.raw("GET", f"/api/store/{item['id']}/image", headers={"If-None-Match": headers["ETag"]})
        self.assertEqual(status, 304)
        status, page = self.raw("GET", "/")[:2]
        self.assertIn("img-src 'self'", page["Content-Security-Policy"])

        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.give_player_login(zoe["id"], "zoe7", "player-pass")
        self.sign_out()
        self.login_player("ava7", "player-pass")
        _s, listing = self.call("GET", "/api/store")
        self.assertEqual([(e["title"], e["has_image"]) for e in listing["store"]], [("Visor", True)])
        self.assertNotIn("image", listing["store"][0])
        self.assertEqual(self.raw("GET", f"/api/store/{item['id']}/image")[0], 200)
        self.assertEqual(self.raw("GET", f"/api/store/{draft['id']}/image")[0], 404)
        self.assertEqual(self.upload(item["id"], "x.png", PNG)[0], 403)
        self.assertEqual(self.raw("DELETE", f"/api/store/{item['id']}/image")[0], 403)
        self.sign_out()
        self.login_player("zoe7", "player-pass")
        self.assertEqual(self.raw("GET", f"/api/store/{item['id']}/image")[0], 404)
        self.sign_out()
        self.assertEqual(self.raw("GET", f"/api/store/{item['id']}/image")[0], 401)

        self.login_coach()
        folder = self.store.store_image_dir
        self.assertEqual(len(list(folder.iterdir())), 2)
        status, replaced = self.upload(item["id"], "visor2.jpg", JPEG)
        self.assertNotEqual(replaced["image_version"], view["image_version"])
        self.assertEqual(len(list(folder.iterdir())), 2)
        status, headers, body = self.raw("GET", f"/api/store/{item['id']}/image")
        self.assertEqual((body, headers["Content-Type"]), (JPEG, "image/jpeg"))
        status, removed = self.call("DELETE", f"/api/store/{item['id']}/image")
        self.assertEqual((status, removed["has_image"]), (200, False))
        self.assertEqual(self.raw("GET", f"/api/store/{item['id']}/image")[0], 404)
        self.call("DELETE", f"/api/store/{draft['id']}")
        self.assertEqual(list(folder.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
