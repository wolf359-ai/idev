#!/usr/bin/env python3
"""Tests for the Team store page: shop links and team fundraisers."""

from __future__ import annotations

import ipaddress
import json
import struct
import sys
import tempfile
import threading
import zlib
from datetime import date, datetime, timedelta, timezone
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app


def tiny_png() -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00")) + chunk(b"IEND", b""))


PNG = tiny_png()
SVG = b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


def fake_get(pages: dict):
    """A stand-in for logo_http_get that serves canned responses."""
    seen = []

    def get(url, limit, deadline):
        seen.append(url)
        if url not in pages:
            raise ValueError("The site answered 404")
        body = pages[url]
        if len(body) > limit:
            raise ValueError("That file is too large")
        return url, "", body

    get.seen = seen
    return get


def fake_fetcher(data: bytes = PNG, site: str = "Cookie Co"):
    calls = []

    def fetch(url):
        calls.append(url)
        return {"data": data, "type": "image/png", "source": url + "/logo.png", "site_name": site}

    fetch.calls = calls
    return fetch


class LogoLookupTests(unittest.TestCase):
    def test_parses_and_orders_icon_candidates(self) -> None:
        html = """<html><head>
          <base href="https://cdn.example.org/assets/">
          <meta property="og:image" content="/share.jpg">
          <meta property="og:site_name" content="  Cookie   Dough Co ">
          <link rel="icon" href="fav-16.png" sizes="16x16">
          <link rel="icon" type="image/svg+xml" href="logo.svg">
          <link rel="mask-icon" href="mask.svg">
          <link rel="shortcut icon" href="/favicon-32.png" sizes="32x32">
          <link rel="apple-touch-icon" href="touch.png">
          <link rel="stylesheet" href="site.css">
        </head></html>"""
        urls, name = app.logo_candidates(html, "https://example.org/fund")
        self.assertEqual(urls, [
            "https://cdn.example.org/assets/touch.png",
            "https://cdn.example.org/favicon-32.png",
            "https://cdn.example.org/assets/fav-16.png",
            "https://cdn.example.org/favicon.ico",
            "https://cdn.example.org/share.jpg",
        ])
        self.assertEqual(name, "Cookie Dough Co")

    def test_prefers_the_largest_icon(self) -> None:
        html = """<link rel="icon" href="/a.png" sizes="16x16">
                  <link rel="icon" href="/b.png" sizes="32x32 192x192">
                  <link rel="icon" href="/c.png" sizes="64x64">
                  <link rel="apple-touch-icon" href="/t120.png" sizes="120x120">
                  <link rel="apple-touch-icon" href="/t180.png" sizes="180x180">"""
        urls, _name = app.logo_candidates(html, "https://fund.example.com/")
        self.assertEqual([u.rsplit("/", 1)[1] for u in urls],
                         ["t180.png", "t120.png", "b.png", "c.png", "a.png", "favicon.ico"])

    def test_falls_back_to_favicon_then_og_image(self) -> None:
        page = b'<meta property="og:image" content="https://img.example.com/og.png"><title>x</title>'
        get = fake_get({"https://www.example.com/": page, "https://www.example.com/favicon.ico": PNG})
        found = app.fetch_site_logo("https://www.example.com/", get=get)
        self.assertEqual((found["source"], found["type"], found["site_name"]),
                         ("https://www.example.com/favicon.ico", "image/png", "example.com"))

        get = fake_get({"https://www.example.com/": page, "https://img.example.com/og.png": PNG})
        found = app.fetch_site_logo("https://www.example.com/", get=get)
        self.assertEqual(found["source"], "https://img.example.com/og.png")
        self.assertEqual(get.seen[1], "https://www.example.com/favicon.ico")

        get = fake_get({"https://shop.example.com/favicon.ico": PNG})
        found = app.fetch_site_logo("https://shop.example.com/donate", get=get)
        self.assertEqual(found["source"], "https://shop.example.com/favicon.ico")

        self.assertIsNone(app.fetch_site_logo("https://shop.example.com/", get=fake_get({})))

    def test_rejects_svg_and_non_images(self) -> None:
        self.assertEqual(app.logo_image_type(PNG), "image/png")
        self.assertEqual(app.logo_image_type(b"\xff\xd8\xff\xe0" + b"0" * 20), "image/jpeg")
        self.assertEqual(app.logo_image_type(b"GIF89a" + b"0" * 20), "image/gif")
        self.assertEqual(app.logo_image_type(b"RIFF\x00\x00\x00\x00WEBPVP8 "), "image/webp")
        self.assertEqual(app.logo_image_type(b"\x00\x00\x01\x00" + b"0" * 30), "image/x-icon")
        for data in (SVG, b"<html><body>Not found</body></html>", b"%PDF-1.7", b""):
            self.assertEqual(app.logo_image_type(data), "", data)
        page = b'<link rel="icon" href="/logo.svg"><link rel="apple-touch-icon" href="/touch.png">'
        get = fake_get({"https://example.com/": page, "https://example.com/touch.png": SVG,
                        "https://example.com/favicon.ico": b"<html>404</html>"})
        self.assertIsNone(app.fetch_site_logo("https://example.com/", get=get))
        self.assertNotIn("https://example.com/logo.svg", get.seen)

    def test_refuses_private_and_loopback_addresses(self) -> None:
        with mock.patch.object(app, "LOGO_ALLOW_PRIVATE", False):
            for url in ("http://127.0.0.1/", "http://localhost:8792/", "http://10.1.2.3/", "http://192.168.1.1/",
                        "http://172.16.0.5/", "http://169.254.169.254/latest/", "http://0.0.0.0/",
                        "http://224.0.0.1/", "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://[fe80::1]/",
                        "http://[fc00::1]/", "http://100.64.0.1/"):
                with self.assertRaisesRegex(ValueError, "private network", msg=url):
                    app.logo_http_get(url, 1000, app.time.monotonic() + 2)
            for url in ("ftp://example.com/", "file:///etc/passwd", "javascript:alert(1)"):
                with self.assertRaisesRegex(ValueError, "http and https", msg=url):
                    app.logo_http_get(url, 1000, app.time.monotonic() + 2)
        self.assertTrue(app.logo_ip_allowed(ipaddress.ip_address("8.8.8.8")))
        self.assertTrue(app.logo_ip_allowed(ipaddress.ip_address("2606:4700::1111")))

    def test_redirects_are_rechecked_and_limited(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                target = {"/private": "http://10.0.0.1/logo.png", "/loop": "/loop", "/ok": "/logo.png"}.get(self.path)
                if target:
                    self.send_response(302)
                    self.send_header("Location", target)
                    self.end_headers()
                    return
                body = PNG if self.path == "/logo.png" else b"x" * 5000
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        original = app.logo_ip_allowed
        try:
            with mock.patch.object(app, "LOGO_ALLOW_PRIVATE", False), \
                    mock.patch.object(app, "logo_ip_allowed", lambda ip: ip.is_loopback or original(ip)):
                final, _type, body = app.logo_http_get(base + "/ok", 1000, app.time.monotonic() + 5)
                self.assertEqual((final, body), (base + "/logo.png", PNG))
                with self.assertRaisesRegex(ValueError, "private network"):
                    app.logo_http_get(base + "/private", 1000, app.time.monotonic() + 5)
                with self.assertRaisesRegex(ValueError, "too many"):
                    app.logo_http_get(base + "/loop", 1000, app.time.monotonic() + 5)
                with self.assertRaisesRegex(ValueError, "too large"):
                    app.logo_http_get(base + "/big", 1000, app.time.monotonic() + 5)
        finally:
            server.shutdown()
            server.server_close()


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

    def test_one_fundraiser_for_several_teams(self) -> None:
        fund = self.store.add_store_entry(
            {"kind": "fundraiser", "title": "Superbowl squares", "team_ids": [self.gold, self.blue, self.gold], "goal": "1000"},
            None,
            "Coach",
        )
        self.assertEqual(fund["team_ids"], [self.gold, self.blue])
        self.assertEqual((fund["team_id"], fund["audience_count"]), (self.gold, 2))
        self.assertEqual(self.titles(self.ava), {"Superbowl squares"})
        self.assertEqual(self.titles(self.zoe), {"Superbowl squares"})
        self.assertEqual(self.titles(self.max), set())
        with self.assertRaisesRegex(ValueError, "at least one team"):
            self.store.add_store_entry({"kind": "fundraiser", "title": "x", "team_ids": []}, None, "C")
        with self.assertRaises(KeyError):
            self.store.add_store_entry({"kind": "fundraiser", "title": "x", "team_ids": [self.gold, "team-nope"]}, None, "C")

    def test_every_team_label_and_notice_reach_all_chosen_teams(self) -> None:
        everyone = [t["id"] for t in self.store.list_teams() if not t.get("archived")]
        fund = self.store.add_store_entry(
            {"kind": "fundraiser", "title": "Car wash", "team_ids": everyone, "notify": True}, None, "Coach"
        )
        self.assertEqual(fund["audience"], "Every team")
        self.assertEqual(fund["notified"], 3)
        for pid in (self.ava, self.zoe, self.max):
            self.assertIn("Car wash", self.titles(pid))
        two = self.store.add_store_entry({"kind": "fundraiser", "title": "Raffle", "team_ids": [self.gold, self.blue]}, None, "C")
        self.assertEqual(two["audience"], f"{self.store._team_unlocked(self.gold)['name']}, {self.store._team_unlocked(self.blue)['name']}")

    def test_single_team_entries_saved_before_still_work(self) -> None:
        fund = self.store.add_store_entry({"kind": "fundraiser", "title": "Old one", "team_id": self.blue}, None, "C")
        with self.store.lock:
            entry = next(e for e in self.store.data["store"] if e["id"] == fund["id"])
            entry.pop("team_ids")
        self.assertEqual(self.titles(self.zoe), {"Old one"})
        self.assertEqual(self.titles(self.ava), set())
        view = next(e for e in self.store.list_store({"role": "coach"}) if e["id"] == fund["id"])
        self.assertEqual(view["team_ids"], [self.blue])
        edited = self.store.update_store_entry(fund["id"], {"title": "Old one", "team_ids": [self.blue, self.gold]}, None)
        self.assertEqual(edited["team_ids"], [self.blue, self.gold])
        self.assertEqual(self.titles(self.ava), {"Old one"})

    def test_staff_scope_for_shared_fundraisers(self) -> None:
        fund = self.store.add_store_entry({"kind": "fundraiser", "title": "Shared", "team_ids": [self.gold, self.blue]}, None, "Coach")
        with self.store.lock:
            entry = next(e for e in self.store.data["store"] if e["id"] == fund["id"])
            self.assertTrue(self.store._store_visible_to_staff(entry, {self.gold}))
            self.assertTrue(self.store._store_visible_to_staff(entry, {self.blue}))
            self.assertFalse(self.store._store_visible_to_staff(entry, {self.bats}))
        with self.assertRaises(PermissionError):
            self.store.update_store_entry(fund["id"], {"title": "Shared", "team_ids": [self.gold]}, {self.gold})
        with self.assertRaises(PermissionError):
            self.store.duplicate_store_entry(fund["id"], {self.gold}, "Staff")
        with self.assertRaises(PermissionError):
            self.store.add_store_entry({"kind": "fundraiser", "title": "x", "team_ids": [self.gold, self.blue]}, {self.gold}, "S")
        both = self.store.update_store_entry(fund["id"], {"title": "Shared", "team_ids": [self.gold]}, None)
        self.assertEqual(both["team_ids"], [self.gold])
        copy = self.store.duplicate_store_entry(fund["id"], {self.gold}, "Staff")
        self.assertEqual(copy["team_ids"], [self.gold])

    def test_validation(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least one team"):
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

    def test_notify_one_player_who_joined_later(self) -> None:
        entry = self.item(title="Team jersey", sport="Softball", notify=True)
        late = self.store.add_player({"name": "Lia", "position": "Center Field", "team_id": self.gold})["id"]
        listed = next(e for e in self.store.list_store({"role": "coach"}) if e["id"] == entry["id"])
        self.assertEqual([p["name"] for p in listed["audience_players"]], ["Ava", "Lia", "Zoe"])
        self.assertFalse(next(p for p in listed["audience_players"] if p["id"] == late)["seen"])

        sent = self.store.notify_store_entry(entry["id"], {"player_ids": [late], "message": "Welcome!"}, None, "Robin")
        self.assertEqual(sent["notified"], 1)
        message = self.store.data["messages"][-1]
        self.assertEqual((message["recipient_ids"], message["recipient_name"]), ([late], "Lia"))
        self.assertTrue(message["body"].endswith("Welcome!"))
        self.assertEqual(sent["notified_count"], 2)
        self.assertEqual(self.titles(late), {"Team jersey"})

        with self.assertRaisesRegex(ValueError, "can't see this item"):
            self.store.notify_store_entry(entry["id"], {"player_ids": [self.max]}, None, "Robin")
        with self.assertRaisesRegex(ValueError, "Choose a player"):
            self.store.notify_store_entry(entry["id"], {"player_ids": []}, None, "Robin")
        with self.assertRaisesRegex(ValueError, "right away"):
            self.store.notify_store_entry(entry["id"], {"player_ids": [late], "at": self.soon(days=1)}, None, "Robin")
        draft = self.item(title="Later", status="draft")
        with self.assertRaisesRegex(ValueError, "Post it first"):
            self.store.notify_store_entry(draft["id"], {"player_ids": [self.ava]}, None, "Robin")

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

    def test_duplicate_makes_a_draft_copy_with_its_own_photo(self) -> None:
        entry = self.item(title="Youth jersey", category="uniforms", team_id=self.gold, price="$40",
                          deadline="2026-12-05", notes="Sizes YS-YL", notify=True)
        self.store.set_store_image(entry["id"], "jersey.png", PNG, None)
        self.store.mark_store_seen(entry["id"], self.ava)
        other = self.item(title="Last")

        copy = self.store.duplicate_store_entry(entry["id"], None, "Robin")
        self.assertEqual(copy["title"], "Youth jersey (copy)")
        self.assertEqual((copy["status"], copy["created_by"], copy["seen_count"]), ("draft", "Robin", 0))
        for key in ("kind", "category", "team_id", "sport", "price", "deadline", "notes", "url"):
            self.assertEqual(copy.get(key), entry.get(key), key)
        self.assertNotIn("notified_at", copy)
        self.assertTrue(copy["has_image"])
        self.assertEqual([e["id"] for e in self.store.data["store"]], [entry["id"], copy["id"], other["id"]])
        self.assertEqual(len(self.stored_files()), 2)
        self.assertNotIn("Youth jersey (copy)", self.titles(self.ava))

        self.store.delete_store_entry(entry["id"], None)
        self.assertEqual(len(self.stored_files()), 1)
        path, _info = self.store.store_image(copy["id"], {"role": "coach"})
        self.assertEqual(path.read_bytes(), PNG)

        fund = self.store.add_store_entry(
            {"kind": "fundraiser", "title": "Cookie dough", "team_id": self.blue, "goal": 1000, "raised": 300}, None, "C"
        )
        self.assertEqual(self.store.duplicate_store_entry(fund["id"], None, "C")["raised"], 0)
        everyone = self.item(title="Spirit hoodie")
        with self.assertRaises(PermissionError):
            self.store.duplicate_store_entry(everyone["id"], {self.gold}, "Staff")
        self.assertEqual(self.store.duplicate_store_entry(copy["id"], {self.gold}, "Staff")["team_id"], self.gold)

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


JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01" + b"\0" * 20 + b"\xff\xd9"


class FundraiserLogoTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.logo_async = False
        self.store.logo_fetcher = fake_fetcher()
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def fund(self, **fields) -> dict:
        payload = {"kind": "fundraiser", "title": "Cookie dough", "team_id": self.gold, "url": "cookies.example.com", **fields}
        return self.store.add_store_entry(payload, None, "Coach")

    def stored(self, entry_id: str) -> dict:
        return next(e for e in self.store.data["store"] if e["id"] == entry_id)

    def listed(self, entry_id: str, session: dict | None = None) -> dict:
        return next(e for e in self.store.list_store(session or {"role": "coach"}) if e["id"] == entry_id)

    def logo_files(self) -> list:
        return sorted(p.name for p in self.store.logo_dir.glob("*")) if self.store.logo_dir.exists() else []

    def test_saving_a_link_saves_the_logo(self) -> None:
        fund = self.fund()
        self.assertEqual(self.store.logo_fetcher.calls, ["https://cookies.example.com"])
        logo = self.stored(fund["id"])["logo"]
        self.assertEqual((logo["type"], logo["site_name"]), ("image/png", "Cookie Co"))
        self.assertTrue(logo["fetched_at"])
        self.assertEqual(self.logo_files(), [logo["stored"]])
        self.assertTrue(logo["stored"].endswith(".png"))
        self.assertEqual((self.store.logo_dir / logo["stored"]).read_bytes(), PNG)
        for view in (self.listed(fund["id"]), self.listed(fund["id"], {"role": "player", "player_id": self.ava})):
            self.assertTrue(view["has_logo"])
            self.assertEqual(view["logo_site"], "Cookie Co")
            self.assertNotIn("logo", view)
            self.assertNotIn(logo["stored"], repr(view))
            self.assertNotIn("logo_pending", view)
        path, kind = self.store.store_logo(fund["id"], {"role": "player", "player_id": self.ava})
        self.assertEqual((path.read_bytes(), kind), (PNG, "image/png"))

    def test_no_link_and_items_skip_the_lookup(self) -> None:
        fund = self.fund(url="")
        self.store.add_store_entry({"kind": "item", "title": "Bag", "category": "equipment", "url": "x.org"}, None, "C")
        self.assertEqual(self.store.logo_fetcher.calls, [])
        self.assertNotIn("has_logo", self.listed(fund["id"]))
        with self.assertRaises(ValueError):
            self.store.refresh_store_logo(fund["id"], None)

    def test_failed_lookup_still_saves(self) -> None:
        def broken(url):
            raise OSError("network down")

        for fetcher in (broken, lambda url: None, fake_fetcher(SVG), fake_fetcher(b"x" * (app.MAX_LOGO_BYTES + 1))):
            self.store.logo_fetcher = fetcher
            fund = self.fund(title="Car wash")
            self.assertEqual(self.listed(fund["id"])["title"], "Car wash")
            self.assertNotIn("logo", self.stored(fund["id"]))
            self.assertNotIn("has_logo", self.listed(fund["id"]))
            self.assertEqual(self.logo_files(), [])
            with self.assertRaises(KeyError):
                self.store.store_logo(fund["id"], {"role": "coach"})

    def test_cleanup_when_link_changes_or_fundraiser_is_deleted(self) -> None:
        fund = self.fund()
        first = self.stored(fund["id"])["logo"]["stored"]
        edit = {"title": "Cookie dough", "team_id": self.gold, "url": "cookies.example.com", "raised": 50}
        self.store.update_store_entry(fund["id"], edit, None)
        self.assertEqual(self.stored(fund["id"])["logo"]["stored"], first)
        self.assertEqual(len(self.store.logo_fetcher.calls), 1)

        self.store.update_store_entry(fund["id"], {**edit, "url": "https://bakery.example.net/fund"}, None)
        second = self.stored(fund["id"])["logo"]["stored"]
        self.assertNotEqual(second, first)
        self.assertEqual(self.logo_files(), [second])
        self.assertNotEqual(self.listed(fund["id"])["logo_version"], "")

        self.store.update_store_entry(fund["id"], {**edit, "url": ""}, None)
        self.assertNotIn("logo", self.stored(fund["id"]))
        self.assertEqual(self.logo_files(), [])

        self.store.update_store_entry(fund["id"], edit, None)
        self.assertEqual(len(self.logo_files()), 1)
        self.store.delete_store_entry(fund["id"], None)
        self.assertEqual(self.logo_files(), [])

    def test_failed_refresh_keeps_the_old_logo(self) -> None:
        fund = self.fund()
        first = self.stored(fund["id"])["logo"]["stored"]
        self.store.logo_fetcher = lambda url: None
        self.store.refresh_store_logo(fund["id"], None)
        self.assertEqual(self.logo_files(), [first])
        self.store.logo_fetcher = fake_fetcher(site="Bakery")
        self.store.refresh_store_logo(fund["id"], None)
        self.assertEqual(self.listed(fund["id"])["logo_site"], "Bakery")
        self.assertEqual(len(self.logo_files()), 1)
        self.assertNotIn(first, self.logo_files())

    def test_lookup_runs_after_the_save_returns(self) -> None:
        started, release = threading.Event(), threading.Event()

        def slow(url):
            started.set()
            release.wait(5)
            return {"data": PNG, "type": "image/png", "source": url, "site_name": "Slow"}

        self.store.logo_async = True
        self.store.logo_fetcher = slow
        fund = self.fund()
        self.assertTrue(fund["logo_pending"])
        self.assertTrue(started.wait(5))
        self.assertTrue(self.listed(fund["id"])["logo_pending"])
        self.assertNotIn("logo_pending", self.listed(fund["id"], {"role": "player", "player_id": self.ava}))
        self.store.update_store_entry(fund["id"], {"title": "x", "team_id": self.gold, "url": ""}, None)
        release.set()
        for _ in range(100):
            if "logo_pending" not in self.listed(fund["id"]):
                break
            app.time.sleep(0.02)
        app.time.sleep(0.1)
        self.assertNotIn("logo", self.stored(fund["id"]))
        self.assertEqual(self.logo_files(), [])

    def test_logo_access_rules(self) -> None:
        posted = self.fund()["id"]
        draft = self.fund(title="Draft", status="draft")["id"]
        other = self.fund(title="Blue raffle", team_id=self.blue)["id"]
        ava = {"role": "player", "player_id": self.ava}
        self.store.store_logo(posted, ava)
        for entry_id in (draft, other):
            with self.assertRaises(KeyError):
                self.store.store_logo(entry_id, ava)
        for entry_id in (posted, draft, other):
            self.store.store_logo(entry_id, {"role": "coach"})
        staff = self.store.add_staff({"name": "Jo", "role": "Coach", "access_level": "Manager", "team_ids": [self.blue]})
        jo = {"role": "staff", "staff_id": staff["id"], "access_level": "Manager"}
        self.store.store_logo(other, jo)
        with self.assertRaises(KeyError):
            self.store.store_logo(posted, jo)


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

    def raw_get(self, path: str):
        conn = test_app.HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", path, headers={"Cookie": self.cookie} if self.cookie else {})
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response, body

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

    def test_logo_route(self) -> None:
        self.store.logo_async = False
        self.store.logo_fetcher = fake_fetcher()
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, blue = self.call("POST", "/api/teams", {"name": "14U Blue", "sport": "Softball"})
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        ids = {}
        for title, team, status in (("Posted", gold, "posted"), ("Draft", gold, "draft"), ("Blue", blue["id"], "posted")):
            code, fund = self.call("POST", "/api/store", {"kind": "fundraiser", "title": title, "team_id": team,
                                                         "url": "cookies.example.com", "status": status})
            self.assertEqual(code, 201, fund)
            ids[title] = fund["id"]
        _s, listing = self.call("GET", "/api/store")
        posted = next(e for e in listing["store"] if e["id"] == ids["Posted"])
        self.assertTrue(posted["has_logo"])
        response, body = self.raw_get(f"/api/store/{ids['Posted']}/logo?v={posted['logo_version']}")
        self.assertEqual((response.status, body), (200, PNG))
        self.assertEqual(response.getheader("Content-Type"), "image/png")
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
        self.assertIn("max-age", response.getheader("Cache-Control"))
        status, refreshed = self.call("POST", f"/api/store/{ids['Posted']}/logo", {})
        self.assertEqual(status, 200, refreshed)
        self.assertEqual(len(self.store.logo_fetcher.calls), 4)

        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()
        response, _ = self.raw_get(f"/api/store/{ids['Posted']}/logo")
        self.assertEqual(response.status, 401)
        self.login_player("ava7", "player-pass")
        self.assertEqual(self.raw_get(f"/api/store/{ids['Posted']}/logo")[0].status, 200)
        self.assertEqual(self.raw_get(f"/api/store/{ids['Draft']}/logo")[0].status, 404)
        self.assertEqual(self.raw_get(f"/api/store/{ids['Blue']}/logo")[0].status, 404)
        status, _ = self.call("POST", f"/api/store/{ids['Posted']}/logo", {})
        self.assertEqual(status, 403)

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
        frames = next(d for d in page["Content-Security-Policy"].split(";") if d.strip().startswith("frame-src")).split()
        self.assertEqual(frames[1:], ["'self'", "https://www.youtube-nocookie.com", "https://player.vimeo.com"])
        self.assertIn("frame-ancestors 'none'", page["Content-Security-Policy"])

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
