#!/usr/bin/env python3
"""Tests for the Team store page: shop links and team fundraisers."""

from __future__ import annotations

import sys
import tempfile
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
