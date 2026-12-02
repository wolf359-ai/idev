#!/usr/bin/env python3
"""Tests for the Reminders page: audiences, scheduling, repeats, follow-ups and email/text."""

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


def iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


class ReminderStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.blue = self.store.add_team({"name": "Blue", "sport": "Softball"})["id"]
        self.gold = self.store.add_team({"name": "Gold", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.blue})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Catcher", "team_id": self.gold})["id"]
        self.kay = self.store.add_staff({"name": "Kay", "role": "Assistant", "access_level": "Full", "contact": "kay@example.com"})["id"]
        self.lou = self.store.add_staff({"name": "Lou", "role": "Assistant", "access_level": "Full", "contact": "555-222-3333"})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def texts(self, pid: str) -> set[str]:
        return {a["text"] for a in self.store.alarms_for_player(pid)}

    def test_team_and_staff_audiences(self) -> None:
        self.store.add_alarm({"text": "Blue only", "target": "team", "team_id": self.blue})
        self.store.add_alarm({"text": "Staff only", "target": "staff"})
        self.store.add_alarm({"text": "Kay only", "target": "staff_members", "target_ids": [self.kay]})
        self.assertEqual(self.texts(self.ava), {"Blue only"})
        self.assertEqual(self.texts(self.zoe), set())
        kay = {a["text"] for a in self.store.list_alarms(f"staff:{self.kay}") if a.get("for_me")}
        lou = {a["text"] for a in self.store.list_alarms(f"staff:{self.lou}") if a.get("for_me")}
        self.assertEqual(kay, {"Staff only", "Kay only"})
        self.assertEqual(lou, {"Staff only"})

    def test_team_limited_staff_cannot_remind_every_team(self) -> None:
        with self.assertRaises(PermissionError):
            self.store.add_alarm({"text": "All", "target": "all"}, {self.blue})
        with self.assertRaises(PermissionError):
            self.store.add_alarm({"text": "Gold", "target": "team", "team_id": self.gold}, {self.blue})
        self.store.add_alarm({"text": "Blue", "target": "team", "team_id": self.blue}, {self.blue})
        self.store.add_alarm({"text": "Gold", "target": "players", "target_ids": [self.zoe]})
        self.assertEqual({a["text"] for a in self.store.list_alarms("coach", {self.blue})}, {"Blue"})

    def test_progress_and_staff_acknowledgement(self) -> None:
        alarm = self.store.add_alarm({"text": "Sign the waiver", "target": "all", "require_ack": True})
        item = self.store.list_alarms()[0]
        self.assertEqual((item["recipient_count"], item["ack_count"]), (2, 0))
        self.store.acknowledge_alarm(alarm["id"], self.ava, "Dana", "parent")
        item = self.store.list_alarms()[0]
        self.assertEqual(item["ack_count"], 1)
        self.assertEqual([p["name"] for p in item["pending"]], ["Zoe"])

        staff_alarm = self.store.add_alarm({"text": "Meeting", "target": "staff", "require_ack": True})
        self.store.acknowledge_alarm_staff(staff_alarm["id"], self.kay)
        mine = next(a for a in self.store.list_alarms(f"staff:{self.kay}") if a["id"] == staff_alarm["id"])
        self.assertTrue(mine["acknowledged_at"])
        self.assertEqual([p["name"] for p in mine["pending"]], ["Lou"])
        with self.assertRaises(KeyError):
            self.store.acknowledge_alarm_staff(alarm["id"], self.kay)

    def test_scheduled_reminder_waits_then_sends(self) -> None:
        later = datetime.now(timezone.utc) + timedelta(hours=3)
        alarm = self.store.add_alarm({"text": "Bring water", "target": "all", "send_at": iso(later)})
        self.assertEqual(alarm["status"], "scheduled")
        self.assertEqual(self.texts(self.ava), set())
        self.assertEqual(self.store.deliver_due_alarms(), 0)
        self.assertEqual(self.store.deliver_due_alarms(later + timedelta(minutes=1)), 1)
        self.assertEqual(self.texts(self.ava), {"Bring water"})

    def test_send_now_and_cancel(self) -> None:
        later = datetime.now(timezone.utc) + timedelta(days=1)
        one = self.store.add_alarm({"text": "One", "target": "all", "send_at": iso(later)})
        two = self.store.add_alarm({"text": "Two", "target": "all", "send_at": iso(later)})
        self.store.send_alarm_now(one["id"], None)
        self.store.delete_alarm(two["id"])
        self.assertEqual(self.texts(self.ava), {"One"})
        with self.assertRaises(ValueError):
            self.store.send_alarm_now(one["id"], None)

    def test_weekly_repeat_queues_the_next_one_until_the_end_date(self) -> None:
        now = datetime.now(timezone.utc)
        until = (now + timedelta(days=15)).date().isoformat()
        self.store.add_alarm({"text": "Weekly", "target": "all", "repeat": {"every": "week", "until": until}})
        scheduled = [a for a in self.store.list_alarms() if a["status"] == "scheduled"]
        self.assertEqual(len(scheduled), 1)
        self.store.deliver_due_alarms(now + timedelta(days=7, minutes=1))
        self.store.deliver_due_alarms(now + timedelta(days=14, minutes=2))
        statuses = sorted(a["status"] for a in self.store.list_alarms())
        self.assertEqual(statuses, ["sent", "sent", "sent"])
        with self.assertRaises(ValueError):
            self.store.add_alarm({"text": "Bad", "target": "all", "repeat": {"every": "month", "until": until}})

    def test_follow_up_reminds_only_people_who_have_not_acknowledged(self) -> None:
        self.store.add_contact({"name": "Dana", "email": "dana@example.com", "notify_email": True, "player_ids": [self.ava]})
        self.store.add_contact({"name": "Sam", "email": "sam@example.com", "notify_email": True, "player_ids": [self.zoe]})
        alarm = self.store.add_alarm({"text": "Forms due", "target": "all", "require_ack": True, "follow_up_days": 2, "notify": True})
        self.assertEqual(len(self.store.notifier.sent), 2)
        self.store.acknowledge_alarm(alarm["id"], self.ava, "Dana", "parent")
        self.store.mark_alarm_read(alarm["id"], self.zoe)
        self.store.notifier.sent.clear()
        now = datetime.now(timezone.utc)
        self.assertEqual(self.store.deliver_due_alarms(now + timedelta(days=1)), 0)
        self.assertEqual(self.store.deliver_due_alarms(now + timedelta(days=2, minutes=1)), 1)
        self.assertEqual([s[1] for s in self.store.notifier.sent], ["sam@example.com"])
        zoe = self.store.alarms_for_player(self.zoe)[0]
        self.assertFalse(zoe["read"])
        self.store.notifier.sent.clear()
        self.store.deliver_due_alarms(now + timedelta(days=5))
        self.assertEqual(self.store.notifier.sent, [])
        with self.assertRaises(ValueError):
            self.store.add_alarm({"text": "x", "target": "all", "follow_up_days": 2})

    def test_nudge_and_staff_and_contact_delivery(self) -> None:
        alarm = self.store.add_alarm({"text": "Meeting", "target": "staff", "require_ack": True, "notify": True})
        self.assertEqual(sorted(s[0] for s in self.store.notifier.sent), ["email", "text"])
        self.store.acknowledge_alarm_staff(alarm["id"], self.kay)
        self.store.notifier.sent.clear()
        result = self.store.nudge_alarm(alarm["id"], None, "Coach")
        self.assertEqual(result["reminded"], 1)
        self.assertEqual([s[1] for s in self.store.notifier.sent], ["+15552223333"])

        umpire = self.store.add_contact({"name": "Ump", "kind": "outside", "category": "Umpire", "email": "ump@example.com"})
        self.store.notifier.sent.clear()
        made = self.store.add_alarm({"text": "Game moved to 10", "target": "contacts", "target_ids": [umpire["id"]]})
        self.assertTrue(made["notify"])
        self.assertEqual([s[1] for s in self.store.notifier.sent], ["ump@example.com"])
        with self.assertRaises(ValueError):
            self.store.nudge_alarm(made["id"], None, "Coach")
        self.store.notifier.email_ready = False
        self.store.notifier.text_ready = False
        with self.assertRaises(ValueError):
            self.store.add_alarm({"text": "x", "target": "contacts", "target_ids": [umpire["id"]]})


class ReminderHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_staff = test_app.HttpTests.login_staff
    make_staff = test_app.HttpTests.make_staff
    sign_out = test_app.HttpTests.sign_out

    def test_staff_get_and_acknowledge_reminders(self) -> None:
        staff_id = self.make_staff("Robin", "Manager", "robin-pass")
        status, made = self.call("POST", "/api/alarms", {"text": "Staff meeting", "target": "staff", "require_ack": True})
        self.assertEqual(status, 201, made)
        self.assertEqual(made["created_by"], "Coach")
        later = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        status, scheduled = self.call("POST", "/api/alarms", {"text": "Later", "target": "all", "send_at": later})
        self.assertEqual((status, scheduled["status"]), (201, "scheduled"))
        self.sign_out()
        self.login_staff("Robin", "robin-pass")
        status, data = self.call("GET", "/api/alarms")
        mine = next(a for a in data["alarms"] if a["id"] == made["id"])
        self.assertTrue(mine["for_me"])
        self.assertFalse(mine["read"])
        self.call("POST", "/api/alarms/read")
        status, ack = self.call("POST", f"/api/alarms/{made['id']}/ack")
        self.assertEqual(status, 200, ack)
        status, nudged = self.call("POST", f"/api/alarms/{made['id']}/nudge")
        self.assertEqual((status, nudged["reminded"]), (200, 0))
        status, sent = self.call("POST", f"/api/alarms/{scheduled['id']}/send")
        self.assertEqual((status, sent["status"]), (200, "sent"))
        status, data = self.call("GET", "/api/alarms")
        mine = next(a for a in data["alarms"] if a["id"] == made["id"])
        self.assertTrue(mine["read"] and mine["acknowledged_at"])
        self.assertIn(staff_id, {a.get("staff_id") for a in mine["acks"]})


if __name__ == "__main__":
    unittest.main()
