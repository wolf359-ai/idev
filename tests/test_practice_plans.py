#!/usr/bin/env python3
"""Tests for practice plans: blocks and stations, templates, reviews and player notes."""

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


def practice(date: str, title: str = "Practice") -> dict:
    return {"type": "practice", "title": title, "date": date, "start_time": "17:30", "end_time": "19:00"}


BLOCKS = [
    {"kind": "team", "minutes": 10, "title": "Warm-up"},
    {"kind": "stations", "minutes": 12, "title": "Hitting", "stations": [{"title": "Tee"}, {"title": "Soft toss"}, {"title": "Live BP"}]},
    {"kind": "team", "minutes": 5, "title": "Team talk"},
]


class PracticePlanStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.blue = self.store.add_team({"name": "Blue", "sport": "Softball"})["id"]
        self.gold = self.store.add_team({"name": "Gold", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.blue})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Catcher", "team_id": self.gold})["id"]
        self.first = self.store.add_event({**practice("2026-12-08"), "team_id": self.blue}, None)
        self.second = self.store.add_event({**practice("2026-12-10"), "team_id": self.blue}, None)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def make(self, event: dict, **extra) -> dict:
        return self.store.add_practice_plan({"event_id": event["id"], "blocks": BLOCKS, **extra}, None, "Coach")

    def test_plan_totals_groups_and_event_link(self) -> None:
        plan = self.make(self.first, groups=[{"name": "A", "player_ids": [self.ava, self.zoe]}, {"name": "B", "player_ids": [self.ava]}])
        self.assertEqual(plan["total_minutes"], 10 + 12 * 3 + 5)
        self.assertEqual(plan["title"], "Practice")
        self.assertEqual(plan["groups"][0]["player_ids"], [self.ava])
        self.assertEqual(plan["groups"][1]["player_ids"], [])
        self.assertEqual(self.store.list_events(None)[0]["plan_id"], plan["id"])
        with self.assertRaises(ValueError):
            self.make(self.first)
        with self.assertRaises(ValueError):
            self.store.add_practice_plan({"event_id": self.second["id"], "blocks": [{"kind": "stations", "minutes": 5, "stations": [{"title": "Only one"}]}]}, None, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_practice_plan({"blocks": BLOCKS}, None, "Coach")

    def test_players_see_only_shared_plans_and_no_review(self) -> None:
        hidden = self.make(self.first)
        shared = self.make(self.second, shared=True)
        self.store.review_practice_plan(shared["id"], {"note": "Good energy"}, None, "Coach")
        mine = self.store.list_practice_plans(None, self.ava)
        self.assertEqual([p["id"] for p in mine], [shared["id"]])
        self.assertNotIn("review", mine[0])
        self.assertEqual(self.store.list_practice_plans(None, self.zoe), [])
        with self.assertRaises(KeyError):
            self.store.practice_plan(hidden["id"], None, self.ava)
        events = {e["id"]: e for e in self.store.list_events(None, viewer_player_id=self.ava)}
        self.assertNotIn("plan_id", events[self.first["id"]])
        self.assertEqual(events[self.second["id"]]["plan_id"], shared["id"])

    def test_copy_last_starter_and_template(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_practice_plan({"event_id": self.first["id"], "copy_from": "last"}, None, "Coach")
        first = self.make(self.first, groups=[{"name": "A", "player_ids": [self.ava]}])
        copied = self.store.add_practice_plan({"event_id": self.second["id"], "copy_from": "last"}, None, "Coach")
        self.assertEqual([b["title"] for b in copied["blocks"]], ["Warm-up", "Hitting", "Team talk"])
        self.assertEqual(copied["groups"][0]["player_ids"], [self.ava])
        self.assertNotEqual(copied["blocks"][0]["id"], first["blocks"][0]["id"])

        template = self.store.save_plan_as_template(first["id"], {"title": "Tuesday hitting"}, None, "Coach")
        self.assertTrue(template["template"])
        self.assertEqual(template["title"], "Tuesday hitting")
        self.assertFalse(template["shared"])

        third = self.store.add_event({**practice("2026-12-12"), "team_id": self.blue}, None)
        starter = self.store.add_practice_plan({"event_id": third["id"], "copy_from": "starter-defense"}, None, "Coach")
        self.assertEqual(starter["blocks"][1]["kind"], "stations")
        self.assertEqual(starter["title"], "Defense day")
        self.assertEqual(len(self.store.starter_plans()), 3)

    def test_plans_from_drills_and_plans(self) -> None:
        self.store.seed_drill_library()
        files = {r["seed"]: r for r in self.store.data["resources"] if r.get("seed")}
        third = self.store.add_event({**practice("2026-12-12"), "team_id": self.blue}, None)
        fourth = self.store.add_event({**practice("2026-12-14"), "team_id": self.blue}, None)

        plan = self.store.add_practice_plan({"event_id": self.first["id"], "copy_from": f"resource:{files['plan-90-minute']['id']}"}, None, "Coach")
        self.assertEqual(plan["title"], "90-Minute Practice Plan")
        self.assertEqual(plan["total_minutes"], 89)
        warmup, throwing, hitting = plan["blocks"][:3]
        self.assertEqual((warmup["title"], warmup["minutes"], warmup["resource_id"]), ("Dynamic warm-up", 10, files["drill-dynamic-warmup"]["id"]))
        self.assertEqual(hitting["kind"], "stations")
        self.assertEqual(hitting["minutes"], 8)
        self.assertEqual([s["title"] for s in hitting["stations"]], ["Tee Work Progression", "Front Toss", "Kneeling Hitting"])
        self.assertEqual([s["resource_id"] for s in hitting["stations"]], [files[k]["id"] for k in ("drill-tee-progression", "drill-front-toss", "drill-kneeling-hitting")])
        self.assertIn("Before practice", plan["notes"])

        pregame = self.store.add_practice_plan({"event_id": self.second["id"], "copy_from": f"resource:{files['plan-pregame']['id']}"}, None, "Coach")
        self.assertEqual([b["minutes"] for b in pregame["blocks"]], [5, 10, 10, 10, 5, 5])

        drill = self.store.add_practice_plan({"event_id": third["id"], "copy_from": f"resource:{files['drill-front-toss']['id']}"}, None, "Coach")
        self.assertEqual([b["title"] for b in drill["blocks"]], ["Warm-up", "Front Toss"])
        self.assertEqual(drill["blocks"][1]["resource_id"], files["drill-front-toss"]["id"])

        program = next(p for p in self.store.data["programs"] if p.get("seed") == "program-practice-starter")
        bundle = self.store.add_practice_plan({"event_id": fourth["id"], "copy_from": f"program:{program['id']}"}, None, "Coach")
        self.assertEqual(len(bundle["blocks"]), 7)
        self.assertEqual(bundle["blocks"][0]["title"], "90-minute practice")

        own = self.store.add_resource_link({"library": "drills", "title": "Coach K's Tuesday plan", "category": "practice", "url": "https://example.com/plan"}, None, "Coach")
        fifth = self.store.add_event({**practice("2026-12-16"), "team_id": self.blue}, None)
        mine = self.store.add_practice_plan({"event_id": fifth["id"], "copy_from": f"resource:{own['id']}"}, None, "Coach")
        self.assertEqual([(b["title"], b["minutes"], b["resource_id"]) for b in mine["blocks"]], [("Coach K's Tuesday plan", 90, own["id"])])
        sixth = self.store.add_event({**practice("2026-12-18"), "team_id": self.blue}, None)
        with self.assertRaises(KeyError):
            self.store.add_practice_plan({"event_id": sixth["id"], "copy_from": "resource:nope"}, None, "Coach")

    def test_review_and_player_notes(self) -> None:
        plan = self.make(self.first)
        hitting = plan["blocks"][1]["id"]
        reviewed = self.store.review_practice_plan(plan["id"], {"blocks": {hitting: {"status": "done", "note": "Ran long"}, "blk-nope0000": {"status": "done"}}, "note": "Short on catchers"}, None, "Coach")
        self.assertEqual(reviewed["review"]["blocks"], {hitting: {"status": "done", "note": "Ran long"}})
        with self.assertRaises(ValueError):
            self.store.review_practice_plan(plan["id"], {"blocks": {hitting: {"status": "maybe"}}}, None, "Coach")
        noted = self.store.add_plan_player_note(plan["id"], {"player_id": self.ava, "block_id": hitting, "text": "Hands stayed inside the ball"}, None, "Coach")
        self.assertEqual(noted["player_notes"][0]["player_name"], "Ava")
        notes = [n for n in self.store.data["notes"] if n["player_id"] == self.ava]
        self.assertTrue(any("Hands stayed inside the ball" in n["text"] and "Hitting" in n["text"] for n in notes))
        with self.assertRaises(ValueError):
            self.store.add_plan_player_note(plan["id"], {"player_id": self.zoe, "text": "Wrong team"}, None, "Coach")

    def test_update_keeps_ids_and_event_delete_removes_plan(self) -> None:
        plan = self.make(self.first)
        blocks = [dict(b) for b in plan["blocks"]]
        blocks[0]["minutes"] = 15
        updated = self.store.update_practice_plan(plan["id"], {"title": "Tuesday", "blocks": blocks[:2]}, None)
        self.assertEqual(updated["total_minutes"], 15 + 36)
        self.assertEqual(updated["blocks"][0]["id"], plan["blocks"][0]["id"])
        self.store.delete_event(self.first["id"], None)
        self.assertEqual(self.store.list_practice_plans(None), [])

    def test_team_limited_staff(self) -> None:
        gold_event = self.store.add_event({**practice("2026-12-09"), "team_id": self.gold}, None)
        with self.assertRaises(KeyError):
            self.store.add_practice_plan({"event_id": gold_event["id"], "blocks": BLOCKS}, {self.blue}, "Kay")
        self.make(gold_event)
        self.assertEqual(self.store.list_practice_plans({self.blue}), [])


class PracticePlanHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    give_player_login = test_app.HttpTests.give_player_login
    sign_out = test_app.HttpTests.sign_out

    def test_coach_plans_and_player_reads_shared(self) -> None:
        status, team = self.call("POST", "/api/teams", {"name": "Blue", "sport": "Softball"})
        self.assertEqual(status, 201, team)
        status, player = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": team["id"]})
        self.assertEqual(status, 201, player)
        status, event = self.call("POST", "/api/events", {**practice("2026-12-08"), "team_id": team["id"]})
        self.assertEqual(status, 201, event)
        status, plan = self.call("POST", "/api/practice-plans", {"event_id": event["id"], "copy_from": "starter-hitting", "shared": True})
        self.assertEqual(status, 201, plan)
        status, data = self.call("GET", "/api/practice-plans")
        self.assertEqual((status, len(data["plans"]), len(data["starters"])), (200, 1, 3))
        status, reviewed = self.call("PUT", f"/api/practice-plans/{plan['id']}/review", {"note": "Great"})
        self.assertEqual((status, reviewed["review"]["note"]), (200, "Great"))
        username, password = self.give_player_login(player["id"])
        self.sign_out()
        self.login_player(username, password)
        status, mine = self.call("GET", f"/api/practice-plans/{plan['id']}")
        self.assertEqual(status, 200, mine)
        self.assertNotIn("review", mine)
        status, _ = self.call("PUT", f"/api/practice-plans/{plan['id']}", {"blocks": BLOCKS})
        self.assertEqual(status, 403)
        status, _ = self.call("GET", "/api/practice-plans/starter-hitting")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
