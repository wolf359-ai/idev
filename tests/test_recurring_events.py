#!/usr/bin/env python3
"""Repeating schedule events: one event per occurrence, linked by a series."""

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

TUE, THU, SAT = 1, 3, 5


def weekly(team_id: str, until: str = "2027-01-31", every: int = 1, days=None, **extra) -> dict:
    # 2027-01-05 is a Tuesday.
    return {
        "team_id": team_id, "type": "practice", "title": "Practice", "date": "2027-01-05",
        "start_time": "18:00", "end_time": "20:00",
        "repeat": {
            "every": every,
            "until": until,
            "days": days if days is not None else [
                {"day": TUE, "start_time": "18:00", "end_time": "20:00"},
                {"day": THU, "start_time": "17:30", "end_time": "19:00"},
            ],
        },
        **extra,
    }


class RecurringEventStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.team = self.store.data["teams"][0]["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def series(self, sid: str) -> list[dict]:
        return sorted((e for e in self.store.data["events"] if e.get("series_id") == sid), key=lambda e: e["date"])

    def test_creates_each_day_with_its_own_time(self) -> None:
        first = self.store.add_event(weekly(self.team), None)
        self.assertEqual(first["series_count"], 8)
        events = self.series(first["series_id"])
        self.assertEqual(
            [(e["date"], e["start_time"], e["end_time"]) for e in events[:4]],
            [("2027-01-05", "18:00", "20:00"), ("2027-01-07", "17:30", "19:00"),
             ("2027-01-12", "18:00", "20:00"), ("2027-01-14", "17:30", "19:00")],
        )
        self.assertEqual(events[-1]["date"], "2027-01-28")
        self.assertEqual(len({e["id"] for e in events}), 8)
        self.assertTrue(all(e["end_date"] == e["date"] for e in events))

    def test_every_two_weeks_and_start_day_not_picked(self) -> None:
        first = self.store.add_event(weekly(self.team, every=2, days=[{"day": SAT, "start_time": "09:00", "end_time": ""}]), None)
        self.assertEqual([e["date"] for e in self.series(first["series_id"])], ["2027-01-09", "2027-01-23"])

    def test_all_day_series_ignores_times(self) -> None:
        payload = weekly(self.team, all_day=True)
        first = self.store.add_event(payload, None)
        self.assertTrue(all(e["all_day"] and not e["start_time"] for e in self.series(first["series_id"])))

    def test_rejects_bad_repeats(self) -> None:
        bad = [
            (weekly(self.team, days=[]), "at least one day"),
            (weekly(self.team, days=[{"day": 7, "start_time": "18:00"}]), "Monday"),
            (weekly(self.team, days=[{"day": TUE, "start_time": "18:00"}, {"day": TUE, "start_time": "19:00"}]), "once"),
            (weekly(self.team, days=[{"day": TUE, "start_time": ""}]), "Tue needs a start time"),
            (weekly(self.team, days=[{"day": THU, "start_time": "18:00", "end_time": "17:00"}]), "Thu end time"),
            (weekly(self.team, until="2027-01-01"), "before the start"),
            (weekly(self.team, until="2028-06-01"), "at most a year"),
            (weekly(self.team, every=3), "every two weeks"),
            (weekly(self.team, end_date="2027-01-06"), "same day"),
            (weekly(self.team, until="2027-01-06", days=[{"day": SAT, "start_time": "09:00"}]), "None of the picked days"),
            (weekly(self.team, until="2027-12-31", days=[{"day": d, "start_time": "09:00"} for d in range(7)]), "at most 200"),
        ]
        for payload, message in bad:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    self.store.add_event(payload, None)
        self.assertEqual(self.store.data["events"], [])

    def test_one_new_location_shared_by_the_series(self) -> None:
        first = self.store.add_event(weekly(self.team, location="Lincoln Park", save_location=True), None)
        ids = {e.get("location_id") for e in self.series(first["series_id"])}
        self.assertEqual(len(ids), 1)
        self.assertEqual(len(self.store.data["locations"]), 1)

    def test_edit_this_and_later(self) -> None:
        first = self.store.add_event(weekly(self.team), None)
        events = self.series(first["series_id"])
        third = events[2]  # Tue Jan 12
        changed = self.store.update_event(third["id"], {
            "team_id": self.team, "type": "practice", "title": "Hitting", "date": third["date"],
            "start_time": "16:00", "end_time": "17:00", "notes": "Bring bats", "apply": "following",
        }, None)
        self.assertEqual(changed["series_changed"], 5)
        events = self.series(first["series_id"])
        self.assertEqual([e["title"] for e in events], ["Practice", "Practice"] + ["Hitting"] * 6)
        self.assertEqual(
            [(e["date"], e["start_time"]) for e in events[2:5]],
            [("2027-01-12", "16:00"), ("2027-01-14", "17:30"), ("2027-01-19", "16:00")],
        )
        self.assertTrue(all(e["notes"] == "Bring bats" for e in events[2:]))

    def test_edit_one_leaves_the_rest(self) -> None:
        first = self.store.add_event(weekly(self.team), None)
        self.store.update_event(first["id"], {
            "team_id": self.team, "type": "game", "title": "Scrimmage", "date": "2027-01-05", "start_time": "18:00",
        }, None)
        titles = [e["title"] for e in self.series(first["series_id"])]
        self.assertEqual(titles, ["Scrimmage"] + ["Practice"] * 7)

    def test_delete_this_and_later(self) -> None:
        first = self.store.add_event(weekly(self.team), None)
        events = self.series(first["series_id"])
        self.assertEqual(self.store.delete_event(events[5]["id"], None, following=True), 3)
        self.assertEqual(len(self.series(first["series_id"])), 5)
        self.assertEqual(self.store.delete_event(events[0]["id"], None), 1)
        self.assertEqual(len(self.series(first["series_id"])), 4)


class RecurringEventHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach

    def test_create_and_delete_following_over_http(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        team_id = teams["teams"][0]["id"]
        status, first = self.call("POST", "/api/events", weekly(team_id))
        self.assertEqual((status, first["series_count"]), (201, 8), first)
        status, listed = self.call("GET", "/api/events?from=2027-01-01&to=2027-01-31")
        series = [e for e in listed["events"] if e.get("series_id") == first["series_id"]]
        self.assertEqual(len(series), 8)
        self.assertEqual(series[0]["repeat"]["until"], "2027-01-31")
        status, done = self.call("DELETE", f"/api/events/{series[4]['id']}?series=following")
        self.assertEqual((status, done["deleted"]), (200, 4), done)
        _s, listed = self.call("GET", "/api/events?from=2027-01-01&to=2027-01-31")
        self.assertEqual(len(listed["events"]), 4)


if __name__ == "__main__":
    unittest.main()
