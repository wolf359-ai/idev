#!/usr/bin/env python3
"""Tests for dated measurement history, testing days and trend data."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app


class MeasurementStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.blue = self.store.add_team({"name": "Blue", "sport": "Softball"})["id"]
        self.gold = self.store.add_team({"name": "Gold", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.blue})["id"]
        self.bea = self.store.add_player({"name": "Bea", "position": "Catcher", "team_id": self.blue})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Catcher", "team_id": self.gold})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def history(self, pid: str, metric: str = "exit_velo") -> list[tuple[str, float]]:
        data = self.store.player_measurements(pid, None, True)
        return [(h["date"], h["value"]) for h in data["history"] if h["metric"] == metric]

    def test_existing_value_becomes_baseline_and_edits_are_recorded(self) -> None:
        with self.store.lock:
            self.store._player_unlocked(self.ava)["exit_velo"] = 50.0
        first = self.store.player_measurements(self.ava, None, True)["history"]
        self.assertEqual(len(first), 1)
        self.assertTrue(first[0]["baseline"])
        self.store.update_player(self.ava, {"exit_velo": "53"}, "Kay")
        self.store.update_player(self.ava, {"exit_velo": "53"}, "Kay")
        values = [v for _d, v in self.history(self.ava)]
        self.assertEqual(values, [50.0, 53.0])
        self.assertEqual(self.store.player_measurements(self.ava, None, True)["history"][-1]["by"], "Kay")

    def test_backdated_entry_keeps_latest_as_current(self) -> None:
        today = date.today()
        self.store.add_measurements(self.ava, {"date": today.isoformat(), "values": {"exit_velo": "55"}}, None, "Coach")
        old = (today - timedelta(days=60)).isoformat()
        result = self.store.add_measurements(self.ava, {"date": old, "values": {"exit_velo": "48", "base_time": "3.4"}}, None, "Coach")
        self.assertEqual(result["player"]["exit_velo"], 55.0)
        self.assertEqual(result["player"]["base_time"], 3.4)
        self.assertEqual(self.history(self.ava), [(old, 48.0), (today.isoformat(), 55.0)])
        records = [r for r in self.store._player_unlocked(self.ava).get("records") or [] if r.get("metric") == "exit_velo"]
        self.assertEqual(records, [])

    def test_future_dates_and_bad_values_are_rejected(self) -> None:
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        with self.assertRaises(ValueError):
            self.store.add_measurements(self.ava, {"date": tomorrow, "values": {"exit_velo": "50"}}, None, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_measurements(self.ava, {"values": {"exit_velo": "fast"}}, None, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_measurements(self.ava, {"values": {"height": "5"}}, None, "Coach")
        with self.assertRaises(KeyError):
            self.store.add_measurements(self.zoe, {"values": {"exit_velo": "50"}}, {self.blue}, "Coach")

    def test_delete_and_edit_recompute_current_and_best(self) -> None:
        today = date.today()
        early = (today - timedelta(days=30)).isoformat()
        self.store.add_measurements(self.ava, {"date": early, "values": {"exit_velo": "50"}}, None, "Coach")
        typo = self.store.add_measurements(self.ava, {"values": {"exit_velo": "95"}}, None, "Coach")["history"][-1]
        result = self.store.delete_measurement(self.ava, typo["id"], None)
        self.assertEqual(result["player"]["exit_velo"], 50.0)
        self.assertEqual(self.store._player_unlocked(self.ava)["metric_best"]["exit_velo"], 50.0)
        entry = result["history"][0]
        result = self.store.update_measurement(self.ava, entry["id"], {"value": "51.5", "date": today.isoformat()}, None)
        self.assertEqual(result["player"]["exit_velo"], 51.5)
        last = self.store.delete_measurement(self.ava, entry["id"], None)
        self.assertEqual(last["player"]["exit_velo"], "")

    def test_testing_day_and_team_average_as_of_each_date(self) -> None:
        today = date.today()
        d1 = (today - timedelta(days=14)).isoformat()
        d2 = today.isoformat()
        self.store.record_testing_day(self.blue, {"date": d1, "rows": [
            {"player_id": self.ava, "values": {"exit_velo": "50", "distance": ""}},
            {"player_id": self.bea, "values": {"exit_velo": "40"}},
        ]}, None, "Coach")
        saved = self.store.record_testing_day(self.blue, {"date": d2, "rows": [{"player_id": self.ava, "values": {"exit_velo": "56"}}]}, None, "Coach")
        self.assertEqual(saved["saved"], 1)
        team = self.store.team_measurements(self.blue, None)
        self.assertEqual(team["team_avg"]["exit_velo"], [[d1, 45.0, 2], [d2, 48.0, 2]])
        self.assertEqual([p["name"] for p in team["players"]], ["Ava", "Bea"])
        with self.assertRaises(ValueError):
            self.store.record_testing_day(self.blue, {"rows": [{"player_id": self.zoe, "values": {"exit_velo": "50"}}]}, None, "Coach")
        with self.assertRaises(KeyError):
            self.store.team_measurements(self.gold, {self.blue})

    def test_report_includes_trend_for_the_period(self) -> None:
        today = date.today()
        self.store.add_measurements(self.ava, {"date": (today - timedelta(days=200)).isoformat(), "values": {"exit_velo": "44"}}, None, "Coach")
        self.store.add_measurements(self.ava, {"date": (today - timedelta(days=20)).isoformat(), "values": {"exit_velo": "48"}}, None, "Coach")
        self.store.add_measurements(self.ava, {"values": {"exit_velo": "51"}}, None, "Coach")
        report = self.store.player_report(self.ava, 90)
        metric = next(m for m in report["metrics"] if m["key"] == "exit_velo")
        self.assertEqual([v for _d, v in metric["trend"]], [44.0, 48.0, 51.0])
        self.assertEqual(metric["change"], 7.0)


class CustomMeasurementTests(unittest.TestCase):
    setUp = MeasurementStoreTests.setUp
    tearDown = MeasurementStoreTests.tearDown

    def test_custom_measurement_lifecycle(self) -> None:
        made = self.store.add_metric_type({"label": "Pop time", "unit": "s", "higher_better": False}, "Coach")
        key = made["key"]
        self.assertEqual(made["types"][-1]["label"], "Pop time")
        with self.assertRaises(ValueError):
            self.store.add_metric_type({"label": "pop TIME", "unit": "s", "higher_better": False}, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_metric_type({"label": "Exit Velo", "unit": "MPH"}, "Coach")
        today = date.today()
        old = (today - timedelta(days=20)).isoformat()
        self.store.record_testing_day(self.blue, {"date": old, "rows": [{"player_id": self.ava, "values": {key: "2.3"}}]}, None, "Coach")
        self.store.add_measurements(self.ava, {"values": {key: "2.1"}}, None, "Coach")
        player = self.store._player_unlocked(self.ava)
        self.assertEqual(player["custom_values"][key], 2.1)
        self.assertEqual(player["metric_best"][key], 2.1)
        self.assertTrue(any(r.get("metric") == key for r in player.get("records") or []))
        with self.assertRaises(ValueError):
            self.store.add_measurements(self.ava, {"values": {key: "-1"}}, None, "Coach")
        team = self.store.team_measurements(self.blue, None)
        self.assertEqual(team["team_avg"][key][-1][1], 2.1)
        report = self.store.player_report(self.ava, 30)
        self.assertIn("Pop time", [m["label"] for m in report["metrics"]])
        self.store.update_metric_type(key, {"label": "Catcher pop time"})
        self.assertEqual(self.store.metric_types()[-1]["label"], "Catcher pop time")
        self.store.delete_metric_type(key)
        self.assertEqual(self.history(self.ava, key), [])
        self.assertNotIn(key, player.get("custom_values") or {})
        with self.assertRaises(ValueError):
            self.store.add_measurements(self.ava, {"values": {key: "2"}}, None, "Coach")

    history = MeasurementStoreTests.history


class MeasurementHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    give_player_login = test_app.HttpTests.give_player_login
    sign_out = test_app.HttpTests.sign_out

    def test_players_see_own_history_and_team_average_only_when_shared(self) -> None:
        self.login_coach()
        team = self.store.add_team({"name": "Blue", "sport": "Softball"})["id"]
        ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": team})["id"]
        bea = self.store.add_player({"name": "Bea", "position": "Catcher", "team_id": team})["id"]
        status, _ = self.call("POST", f"/api/teams/{team}/testing-day", {"rows": [
            {"player_id": ava, "values": {"exit_velo": "50"}}, {"player_id": bea, "values": {"exit_velo": "40"}},
        ]})
        self.assertEqual(status, 201)
        status, data = self.call("GET", f"/api/teams/{team}/measurements")
        self.assertEqual(status, 200)
        self.assertEqual(len(data["players"]), 2)
        username, password = self.give_player_login(ava, "ava1", "ava-pass-1")
        self.sign_out()
        self.login_player(username, password)
        status, data = self.call("GET", f"/api/players/{ava}/measurements")
        self.assertEqual(status, 200)
        self.assertEqual([h["value"] for h in data["history"]], [50.0])
        self.assertIsNone(data["team_avg"])
        self.assertEqual(self.call("GET", f"/api/players/{bea}/measurements")[0], 403)
        self.assertEqual(self.call("GET", f"/api/teams/{team}/measurements")[0], 403)
        self.assertEqual(self.call("POST", f"/api/players/{ava}/measurements", {"values": {"exit_velo": "70"}})[0], 403)
        self.sign_out()
        self.login_coach()
        status, _ = self.call("PUT", f"/api/teams/{team}/measurement-settings", {"show_metric_avg": True})
        self.assertEqual(status, 200)
        self.sign_out()
        self.login_player(username, password)
        status, data = self.call("GET", f"/api/players/{ava}/measurements")
        self.assertEqual(data["team_avg"]["exit_velo"][0][1], 45.0)


if __name__ == "__main__":
    unittest.main()
