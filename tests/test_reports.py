#!/usr/bin/env python3
"""Tests for the Reports page data and family progress reports."""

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

NOW = datetime(2026, 11, 29, 18, 0, tzinfo=timezone.utc)


def ago(days: int) -> str:
    return (NOW - timedelta(days=days)).isoformat()


class ReportStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]
        for name in ("Hitting", "Fielding", "Throwing", "Bunting", "Base running"):
            self.store.add_skill(name)
        skills = self.store.list_skills()
        self.hit, self.field = skills[0]["id"], skills[1]["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def rate(self, pid: str, skill: str, score: float, days: int) -> None:
        self.store.data["ratings"].append(
            {"id": app.new_id("rating"), "player_id": pid, "skill_id": skill, "score": score, "created_at": ago(days)}
        )

    def player(self, report: dict, name: str) -> dict:
        return next(p for p in report["players"] if p["name"] == name)

    def test_change_compares_now_with_start_of_period(self) -> None:
        self.rate(self.ava, self.hit, 2, 60)
        self.rate(self.ava, self.field, 3, 60)
        self.rate(self.ava, self.hit, 4, 5)
        report = self.store.reports(None, 30, now=NOW)
        ava = self.player(report, "Ava")
        self.assertEqual((ava["avg"], ava["avg_then"], ava["change"]), (3.5, 2.5, 1.0))
        self.assertEqual(ava["rated_in_period"], 1)
        self.assertEqual(ava["skills"][self.hit], [4.0, 2.0])
        week = self.player(self.store.reports(None, 7, now=NOW), "Ava")
        self.assertEqual(week["change"], 1.0)
        never = self.player(report, "Zoe")
        self.assertIsNone(never["avg"])
        self.assertEqual(never["last_rated"], "")

    def test_scope_hides_other_teams_and_family_counts_need_permission(self) -> None:
        self.store.add_contact({"kind": "family", "name": "Dana", "phone": "555-123-4567", "emergency": True, "player_ids": [self.ava]})
        scoped = self.store.reports({self.blue}, 30, now=NOW)
        self.assertIn("Zoe", {p["name"] for p in scoped["players"]})
        self.assertTrue(all(p["team_id"] == self.blue for p in scoped["players"]))
        self.assertEqual([t["id"] for t in scoped["teams"]], [self.blue])
        self.assertNotIn("contacts", self.player(self.store.reports(None, 30, now=NOW), "Ava"))
        ava = self.player(self.store.reports(None, 30, True, now=NOW), "Ava")
        self.assertEqual((ava["contacts"]["count"], ava["contacts"]["emergency"]), (1, 1))

    def test_attendance_counts_rsvps_for_past_events(self) -> None:
        today = NOW.date()
        for offset, answer in ((-3, "yes"), (-10, "no"), (-20, None), (-45, "yes"), (5, "yes")):
            event = self.store.add_event(
                {"type": "practice", "title": "Practice", "date": (today + timedelta(days=offset)).isoformat(), "all_day": True, "team_id": self.gold},
                None,
            )
            if answer:
                self.store.data["events"][-1]["rsvps"] = {self.ava: answer}
        report = self.store.reports(None, 30, now=NOW)
        self.assertEqual(self.player(report, "Ava")["attendance"], {"events": 3, "yes": 1, "no": 1, "none": 1})
        gold = next(t for t in report["teams"] if t["id"] == self.gold)
        self.assertEqual((gold["events_past"], gold["events_upcoming"]), (3, 1))

    def test_paperwork_and_replies_waiting(self) -> None:
        item = self.store.add_resource_link(
            {"title": "Medical release", "category": "waiver", "url": "https://example.com/form"}, None, "Coach"
        )
        self.store.share_resource(item["id"], {"audience": "team"}, None, "Coach")
        self.store.mark_resource_seen(item["id"], self.ava)
        msg = self.store.add_message({"audience": "player", "recipient_id": self.zoe, "body": "Hi"})
        self.store.add_message_reply(msg["id"], {"body": "Thanks coach"}, {"role": "player", "player_id": self.zoe}, "Zoe")
        report = self.store.reports(None, 30, now=datetime.now(timezone.utc))
        form = next(p for p in report["paperwork"] if p["title"] == "Medical release")
        self.assertIn(self.ava, form["seen"])
        self.assertIn(self.zoe, form["reached"])
        self.assertNotIn(self.zoe, form["seen"])
        self.assertEqual([w["player_id"] for w in report["messages"]["waiting"]], [self.zoe])

    def test_player_report_strengths_focus_and_text(self) -> None:
        skills = self.store.list_skills()
        for i, skill in enumerate(skills[:5]):
            self.rate(self.ava, skill["id"], 1 + i, 2)
        self.rate(self.ava, skills[4]["id"], 3, 40)
        self.store.update_stats(self.ava, {"pa": 10, "ab": 8, "h": 4, "bb": 2, "rbi": 3, "r": 2, "sb": 1})
        report = self.store.player_report(self.ava, 30, now=NOW)
        self.assertEqual(report["strengths"], [skills[4]["name"], skills[3]["name"], skills[2]["name"]])
        self.assertEqual(report["focus"], [skills[0]["name"], skills[1]["name"]])
        top = next(s for s in report["skills"] if s["id"] == skills[4]["id"])
        self.assertEqual((top["now"], top["then"], top["change"]), (5.0, 3.0, 2.0))
        text = app.report_text(report, "Great month!")
        self.assertIn("Progress report for Ava (last 30 days)", text)
        self.assertIn("AVG .500", text)
        self.assertIn("From the coach: Great month!", text)

    def test_summary_paragraph_covers_rating_strengths_bats_and_events(self) -> None:
        skills = self.store.list_skills()
        for i, skill in enumerate(skills[:5]):
            self.rate(self.ava, skill["id"], 1 + i, 2)
            self.rate(self.ava, skill["id"], 1 + i, 40)
        self.rate(self.ava, skills[4]["id"], 3, 40)
        self.store.update_stats(self.ava, {"pa": 10, "ab": 8, "h": 4, "bb": 2, "rbi": 1, "r": 2})
        for offset in (3, 10):
            self.store.add_event(
                {"type": "practice", "title": "Practice", "date": (NOW.date() - timedelta(days=offset)).isoformat(), "all_day": True, "team_id": self.gold},
                None,
            )
            self.store.data["events"][-1]["rsvps"] = {self.ava: "yes"}
        report = self.store.player_report(self.ava, 30, now=NOW)
        summary = report["summary"]
        self.assertTrue(summary.startswith("Ava has had a strong stretch over the last 30 days, raising her overall rating by 0.4 to 3.0 out of 5."))
        self.assertIn(f"She stands out in {skills[4]['name']} and {skills[3]['name']}.", summary)
        self.assertIn("At the plate she's hitting .500 with 4 hits and 1 RBI.", summary)
        self.assertIn("She's said yes to 2 of 2 team events, which shows great commitment.", summary)
        self.assertIn(f"Next, she's focusing on {skills[0]['name']} and {skills[1]['name']}.", summary)
        text = app.report_text(report, "Great month!", summary=True)
        self.assertIn(summary, text)
        self.assertNotIn("Overall rating:", text)
        self.assertIn("From the coach: Great month!", text)

    def test_summary_for_unrated_player(self) -> None:
        summary = self.store.player_report(self.zoe, 365, now=NOW)["summary"]
        self.assertEqual(summary, "Zoe hasn't had her skills rated yet, so this update looks at her games and time with the team.")

    def test_send_reports_with_summary(self) -> None:
        self.rate(self.ava, self.hit, 4, 5)
        self.store.send_progress_reports({"player_ids": [self.ava], "days": 30, "summary": True}, None, "Coach")
        message = self.store.messages_for_player(self.ava)[0]
        self.assertTrue(message["report_summary"])
        self.assertIn("Ava is rated 4.0 out of 5 overall.", message["body"])
        self.assertNotIn("Overall rating:", message["body"])

    def test_player_report_names_head_coach_for_her_team(self) -> None:
        self.store.add_staff({"name": "Kim Lee", "role": "Head Coach", "access_level": "Manager", "team_ids": [self.gold]})
        self.store.add_staff({"name": "Pat Ray", "role": "Head Coach", "access_level": "Manager", "team_ids": [self.blue]})
        self.store.add_staff({"name": "Sam Fox", "role": "Assistant Coach", "access_level": "Manager", "team_ids": [self.gold]})
        self.assertEqual(self.store.player_report(self.ava, 30, now=NOW)["coach"], "Kim Lee")
        self.assertEqual(self.store.player_report(self.zoe, 30, now=NOW)["coach"], "Pat Ray")
        self.store.add_staff({"name": "Al Zane", "role": "Head Coach", "access_level": "Manager", "team_ids": [self.gold]})
        self.store.add_staff({"name": "Zed Adams", "role": "head coach", "access_level": "Manager"})
        self.assertEqual(self.store.player_report(self.ava, 30, now=NOW)["coach"], "Zed Adams, Kim Lee, Al Zane")
        self.store.add_staff({"name": "Bo Cruz", "role": "Co-Head Coach", "access_level": "Manager", "team_ids": [self.blue]})
        self.assertEqual(self.store.player_report(self.zoe, 30, now=NOW)["coach"], "Zed Adams, Bo Cruz, Pat Ray")

    def test_send_reports_keeps_design(self) -> None:
        self.store.send_progress_reports({"player_ids": [self.ava], "days": 30, "design": "matchday"}, None, "Coach")
        self.assertEqual(self.store.messages_for_player(self.ava)[0]["report_design"], "matchday")
        self.store.send_progress_reports({"player_ids": [self.zoe], "days": 30, "design": "neon<script>"}, None, "Coach")
        self.assertNotIn("report_design", self.store.messages_for_player(self.zoe)[0])

    def test_send_reports_messages_each_family(self) -> None:
        self.store.add_contact({"kind": "family", "name": "Dana", "email": "dana@example.com", "notify_email": True, "player_ids": [self.ava]})
        result = self.store.send_progress_reports(
            {"player_ids": [self.ava, self.zoe], "days": 30, "note": "Nice work", "notify_family": True}, None, "Coach"
        )
        self.assertEqual((result["sent"], result["email"]), (2, 1))
        inbox = self.store.messages_for_player(self.ava)
        self.assertEqual((inbox[0]["kind"], inbox[0]["report_days"]), ("report", 30))
        self.assertTrue(inbox[0]["body"].startswith("Progress report for Ava"))
        self.assertEqual(self.store.notifier.sent[0][:2], ("email", "dana@example.com"))
        with self.assertRaises(PermissionError):
            self.store.send_progress_reports({"player_ids": [self.ava], "days": 30}, {self.blue}, "Coach")
        with self.assertRaises(ValueError):
            self.store.send_progress_reports({"player_ids": [self.ava], "days": 12}, None, "Coach")


class ReportHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def test_staff_reports_and_family_report_access(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        _s, zoe = self.call("POST", "/api/players", {"name": "Zoe", "position": "Catcher", "team_id": gold})
        self.call("PUT", f"/api/players/{ava['id']}/login", {"username": "ava1", "password": "player-pass"})
        status, data = self.call("GET", "/api/reports?days=90")
        self.assertEqual((status, data["days"]), (200, 90), data)
        self.assertTrue(data["family_view"])
        status, _ = self.call("GET", "/api/reports?days=13")
        self.assertEqual(status, 400)
        status, sent = self.call("POST", "/api/reports/send", {"player_ids": [ava["id"]], "days": 30})
        self.assertEqual((status, sent["sent"]), (200, 1), sent)
        self.sign_out()

        self.login_player("ava1", "player-pass")
        status, mine = self.call("GET", f"/api/players/{ava['id']}/report?days=30")
        self.assertEqual((status, mine["player"]["name"]), (200, "Ava"), mine)
        status, _ = self.call("GET", f"/api/players/{zoe['id']}/report")
        self.assertEqual(status, 403)
        status, _ = self.call("GET", "/api/reports")
        self.assertEqual(status, 403)
        status, _ = self.call("POST", "/api/reports/send", {"player_ids": [ava["id"]]})
        self.assertEqual(status, 403)
        _s, inbox = self.call("GET", "/api/messages")
        self.assertEqual(inbox["messages"][0]["kind"], "report")


if __name__ == "__main__":
    unittest.main()
