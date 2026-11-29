#!/usr/bin/env python3
"""Tests for the Team store page: shop links and team fundraisers."""

from __future__ import annotations

import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
