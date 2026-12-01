#!/usr/bin/env python3
"""Tests for saved reports, scheduled progress reports, team trends and the
season summary."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app
from test_parents import FakeNotifier


class FollowupStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]
        self.store.add_skill("Hitting")
        self.hit = self.store.list_skills()[0]["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def rate(self, pid: str, score: float, when: datetime) -> None:
        self.store.data["ratings"].append(
            {"id": app.new_id("rating"), "player_id": pid, "skill_id": self.hit, "score": score, "created_at": when.isoformat()}
        )

    # -- saved reports -------------------------------------------------------
    def test_saved_report_round_trip(self) -> None:
        saved = self.store.add_saved_report(
            {"name": "  Gold   attendance ", "report": "attendance", "days": 90, "team_ids": [self.gold],
             "sort": {"attendance": {"key": "rate", "dir": -1}}},
            None, "Coach",
        )
        self.assertEqual((saved["name"], saved["days"], saved["team_ids"]), ("Gold attendance", 90, [self.gold]))
        self.assertTrue(saved["id"].startswith("srep-"))
        with self.assertRaises(ValueError):
            self.store.add_saved_report({"name": "gold ATTENDANCE", "report": "overview", "days": 30}, None, "Coach")
        for bad in (
            {"name": "", "report": "overview"},
            {"name": "x", "report": "nope"},
            {"name": "x", "report": "overview", "days": 12},
            {"name": "x", "report": "overview", "sort": {"s": {"key": "Bad Key", "dir": 1}}},
            {"name": "x", "report": "overview", "sort": {"s": {"key": "avg", "dir": 0}}},
        ):
            with self.assertRaises(ValueError, msg=bad):
                self.store.add_saved_report(bad, None, "Coach")
        updated = self.store.update_saved_report(saved["id"], {"days": 30, "name": "Gold monthly"}, None)
        self.assertEqual((updated["days"], updated["name"], updated["report"]), (30, "Gold monthly", "attendance"))
        self.assertEqual([r["name"] for r in self.store.saved_reports(None)], ["Gold monthly"])
        self.assertEqual(self.store.saved_reports({self.blue}), [])
        with self.assertRaises(KeyError):
            self.store.delete_saved_report(saved["id"], {self.blue})
        self.store.delete_saved_report(saved["id"], None)
        self.assertEqual(self.store.saved_reports(None), [])

    # -- schedules -----------------------------------------------------------
    def test_schedule_validation_and_next_run(self) -> None:
        item = self.store.add_report_schedule(
            {"frequency": "monthly", "day": 1, "time": "07:30", "days": 30, "design": "team"}, None, "Coach"
        )
        self.assertEqual((item["name"], item["players"], item["design"]), ("Progress reports", 2, "team"))
        upcoming = datetime.fromisoformat(item["next_run"])
        self.assertEqual((upcoming.day, upcoming.hour, upcoming.minute), (1, 7, 30))
        for bad in (
            {"frequency": "daily"},
            {"frequency": "weekly", "weekday": 7},
            {"frequency": "monthly", "day": 31},
            {"frequency": "weekly", "time": "25:00"},
        ):
            with self.assertRaises(ValueError, msg=bad):
                self.store.add_report_schedule(bad, None, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_report_schedule({"frequency": "weekly"}, {self.gold}, "Kim")
        paused = self.store.update_report_schedule(item["id"], {"enabled": False}, None)
        self.assertEqual((paused["enabled"], paused["next_run"]), (False, ""))
        mine = self.store.add_report_schedule({"frequency": "weekly", "team_ids": [self.gold]}, {self.gold}, "Kim")
        self.assertEqual([s["id"] for s in self.store.report_schedules({self.gold})], [mine["id"]])
        with self.assertRaises(KeyError):
            self.store.delete_report_schedule(item["id"], {self.gold})

    def test_due_schedule_sends_reports_and_moves_on(self) -> None:
        self.store.add_contact({"kind": "family", "name": "Dana", "email": "dana@example.com", "notify_email": True, "player_ids": [self.ava]})
        item = self.store.add_report_schedule(
            {"frequency": "weekly", "weekday": 0, "team_ids": [self.gold], "note": "Keep it up", "notify_family": True}, None, "Coach"
        )
        off = self.store.add_report_schedule({"frequency": "weekly", "enabled": False}, None, "Coach")
        with self.store.lock:
            for live in self.store.data["report_schedules"]:
                live["next_run"] = "2020-01-06T17:00:00+00:00"
        results = self.store.run_due_report_schedules()
        self.assertEqual(len(results), 1)
        self.assertEqual((results[0]["ok"], results[0]["sent"], results[0]["email"]), (True, 1, 1), results[0])
        inbox = self.store.messages_for_player(self.ava)
        self.assertEqual(inbox[0]["kind"], "report")
        self.assertEqual(self.store.messages_for_player(self.zoe), [])
        views = {s["id"]: s for s in self.store.report_schedules(None)}
        self.assertGreater(datetime.fromisoformat(views[item["id"]]["next_run"]), datetime.now(timezone.utc))
        self.assertEqual(views[item["id"]]["runs"][0]["kind"], "scheduled")
        self.assertEqual(views[off["id"]]["runs"], [])
        self.assertEqual(self.store.run_due_report_schedules(), [])

    def test_busy_scheduler_skips_and_failures_are_logged(self) -> None:
        empty = self.store.add_team({"name": "Empty", "sport": "Softball"})["id"]
        item = self.store.add_report_schedule({"frequency": "weekly", "team_ids": [empty]}, None, "Coach")
        with self.store.lock:
            self.store.data["report_schedules"][0]["next_run"] = "2020-01-06T17:00:00+00:00"
        self.store.report_lock.acquire()
        try:
            self.assertEqual(self.store.run_due_report_schedules(), [])
        finally:
            self.store.report_lock.release()
        result = self.store.run_report_schedule(item["id"])
        self.assertFalse(result["ok"])
        self.assertIn("no players", result["error"])
        self.assertEqual(self.store.support.recent("errors")[0]["area"], "Reports")

    # -- trends and seasons --------------------------------------------------
    def test_trends_have_one_point_per_week(self) -> None:
        now = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)
        self.rate(self.ava, 2, now - timedelta(days=20))
        self.rate(self.ava, 4, now - timedelta(days=3))
        self.store.data["notes"].append({"id": app.new_id("note"), "player_id": self.ava, "text": "x", "created_at": (now - timedelta(days=2)).isoformat()})
        self.store.data["events"].append({
            "id": app.new_id("event"), "team_id": self.gold, "type": "practice", "title": "P", "date": (now - timedelta(days=4)).date().isoformat(),
            "cancelled": False, "rsvps": {self.ava: "yes"},
        })
        trends = self.store.reports(None, 30, now=now)["trends"]
        self.assertEqual(trends["step"], 7)
        gold = next(t for t in trends["teams"] if t["team_id"] == self.gold)
        self.assertEqual(len(gold["points"]), 5)
        self.assertEqual(gold["points"][-1]["end"], "2026-11-29")
        last, before = gold["points"][-1], gold["points"][-2]
        self.assertEqual((last["avg"], last["ratings"], last["notes"], last["events"], last["attendance"]), (4.0, 1, 1, 1, 1.0))
        self.assertEqual((before["avg"], before["ratings"]), (2.0, 0))
        self.assertIsNone(gold["points"][0]["avg"])
        self.assertEqual(self.store.reports(None, 365, now=now)["trends"]["step"], 30)

    def test_season_summary_compares_with_last_season(self) -> None:
        now = datetime.now(timezone.utc)
        kim = self.store.add_player({"name": "Kim", "position": "Catcher", "team_id": self.gold})["id"]
        self.rate(self.ava, 3, now - timedelta(days=40))
        self.rate(kim, 2, now - timedelta(days=40))
        self.assertEqual(self.store.reports(None, 30)["seasons"], [])
        new = self.store.promote_team(self.gold, {"name": "15U Gold", "sport": "Softball", "player_ids": [self.ava]})
        new_id = new["team"]["id"] if "team" in new else new["id"]
        self.rate(self.ava, 5, now + timedelta(seconds=5))
        seasons = self.store.reports(None, 30)["seasons"]
        self.assertEqual(len(seasons), 1)
        season = seasons[0]
        self.assertEqual((season["team_id"], season["prev_team_id"]), (new_id, self.gold))
        self.assertEqual((season["previous"]["players"], season["current"]["players"]), (2, 1))
        self.assertEqual(season["previous"]["avg"], 2.5)
        self.assertEqual(season["departed"], ["Kim"])
        self.assertEqual(season["new"], 0)
        self.assertEqual([(r["name"], r["then"], r["now"]) for r in season["returning"]], [("Ava", 3.0, 5.0)])
        self.assertEqual(self.store.reports({self.blue}, 30)["seasons"], [])


class FollowupHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_staff = test_app.HttpTests.login_staff
    make_staff = test_app.HttpTests.make_staff
    sign_out = test_app.HttpTests.sign_out

    def test_saved_and_scheduled_routes(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        status, saved = self.call("POST", "/api/reports/saved", {"name": "Gold", "report": "trends", "days": 90, "team_ids": [gold]})
        self.assertEqual(status, 201, saved)
        status, data = self.call("GET", "/api/reports?days=30")
        self.assertEqual([s["id"] for s in data["saved"]], [saved["id"]])
        self.assertIn("trends", data)
        self.assertIn("seasons", data)
        status, _ = self.call("PUT", f"/api/reports/saved/{saved['id']}", {"name": "Gold 90"})
        self.assertEqual(status, 200)

        status, item = self.call("POST", "/api/reports/schedules", {"frequency": "monthly", "day": 15, "team_ids": [gold]})
        self.assertEqual(status, 201, item)
        status, listing = self.call("GET", "/api/reports/schedules")
        self.assertEqual([s["id"] for s in listing["schedules"]], [item["id"]])
        status, run = self.call("POST", f"/api/reports/schedules/{item['id']}/run", {})
        self.assertEqual((status, run["ok"], run["sent"]), (200, True, 1), run)
        self.assertEqual(run["schedule"]["runs"][0]["kind"], "manual")
        status, _ = self.call("PUT", f"/api/reports/schedules/{item['id']}", {"frequency": "yearly"})
        self.assertEqual(status, 400)

        self.make_staff("Rae", "Read-only", "rae-pass-123")
        self.sign_out()
        self.login_staff("Rae", "rae-pass-123")
        status, data = self.call("GET", "/api/reports")
        self.assertEqual((status, len(data["saved"])), (200, 1))
        for method, path, body in (
            ("POST", "/api/reports/saved", {"name": "x", "report": "overview"}),
            ("DELETE", f"/api/reports/saved/{saved['id']}", None),
            ("GET", "/api/reports/schedules", None),
            ("POST", "/api/reports/schedules", {"frequency": "weekly"}),
            ("POST", f"/api/reports/schedules/{item['id']}/run", {}),
            ("DELETE", f"/api/reports/schedules/{item['id']}", None),
        ):
            status, _ = self.call(method, path, body)
            self.assertEqual(status, 403, (method, path))
        self.sign_out()
        self.login_coach()
        status, _ = self.call("DELETE", f"/api/reports/schedules/{item['id']}")
        self.assertEqual(status, 200)
        status, _ = self.call("DELETE", f"/api/reports/saved/{saved['id']}")
        self.assertEqual(status, 200)
        status, _ = self.call("DELETE", f"/api/reports/saved/{saved['id']}")
        self.assertEqual(status, 404)
        self.assertTrue(ava["id"])


if __name__ == "__main__":
    unittest.main()
