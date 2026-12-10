#!/usr/bin/env python3
"""Tests for staff new-reply badges on Messages."""

from __future__ import annotations

import json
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
from test_parents import FakeNotifier

LONG_AGO = "2000-01-01T00:00:00+00:00"


class ReplyBadgeStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]
        member = self.store.add_staff({"name": "Sam Lee", "role": "Assistant Coach", "access_level": "Manager", "team_ids": [self.gold]})
        self.sam = f"staff:{member['id']}"
        self.sam_session = {"role": "staff", "staff_id": member["id"], "access_level": "Manager"}
        self.store.data["reply_badges_since"] = LONG_AGO

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def new(self, viewer: str, message_id: str) -> int:
        return next(m for m in self.store.list_messages(None, viewer) if m["id"] == message_id).get("new_replies", 0)

    def family_reply(self, message_id: str, pid: str, body: str = "Thanks", at: str | None = None) -> None:
        reply = self.store.add_message_reply(message_id, {"body": body}, {"role": "player", "player_id": pid}, "Dana")
        if at:
            for m in self.store.data["messages"]:
                for r in m["replies"]:
                    if r["id"] == reply["id"]:
                        r["created_at"] = at

    def test_new_family_replies_count_until_the_viewer_looks(self) -> None:
        sent = self.store.add_message({"audience": "team", "body": "Practice at 5"}, None, "Coach")
        self.assertEqual(self.new("coach", sent["id"]), 0)
        self.family_reply(sent["id"], self.ava)
        self.family_reply(sent["id"], self.zoe)
        self.assertEqual((self.new("coach", sent["id"]), self.new(self.sam, sent["id"])), (2, 2))
        self.assertEqual(self.store.mark_replies_seen("coach", [sent["id"]], None), 1)
        self.assertEqual((self.new("coach", sent["id"]), self.new(self.sam, sent["id"])), (0, 2))
        self.assertNotIn("staff_reply_seen", self.store.list_messages(None, "coach")[0])
        for m in self.store.data["messages"]:
            m["staff_reply_seen"]["coach"] = LONG_AGO
        self.assertEqual(self.new("coach", sent["id"]), 2)

    def test_a_reply_after_looking_is_new_again_and_staff_replies_never_count(self) -> None:
        sent = self.store.add_message({"audience": "team", "body": "Practice at 5"}, None, "Coach")
        self.family_reply(sent["id"], self.ava, at="2020-01-01T00:00:00+00:00")
        self.store.data["reply_badges_since"] = "2019-01-01T00:00:00+00:00"
        self.assertEqual(self.new("coach", sent["id"]), 1)
        self.store.mark_replies_seen("coach", [sent["id"]], None)
        self.assertEqual(self.new("coach", sent["id"]), 0)
        self.family_reply(sent["id"], self.ava, at="2999-01-01T00:00:00+00:00")
        self.assertEqual(self.new("coach", sent["id"]), 1)
        self.store.add_message_reply(sent["id"], {"body": "Got it", "player_id": self.ava}, {"role": "coach"}, "Coach")
        self.assertEqual(self.new("coach", sent["id"]), 1)  # the staff reply itself isn't counted
        self.assertEqual(self.new(self.sam, sent["id"]), 2)

    def test_threads_are_counted_and_cleared_one_family_at_a_time(self) -> None:
        sent = self.store.add_message({"audience": "team", "body": "Practice at 5"}, None, "Coach")
        self.family_reply(sent["id"], self.ava)
        self.family_reply(sent["id"], self.ava)
        self.family_reply(sent["id"], self.zoe)
        listed = next(m for m in self.store.list_messages(None, "coach") if m["id"] == sent["id"])
        self.assertEqual((listed["new_replies"], listed["new_by_thread"]), (3, {self.ava: 2, self.zoe: 1}))
        self.assertNotIn("staff_thread_seen", listed)
        self.assertEqual(self.store.mark_replies_seen("coach", None, None, [{"id": sent["id"], "player_id": self.ava}]), 1)
        listed = next(m for m in self.store.list_messages(None, "coach") if m["id"] == sent["id"])
        self.assertEqual((listed["new_replies"], listed["new_by_thread"]), (1, {self.zoe: 1}))
        self.assertEqual(self.new(self.sam, sent["id"]), 3)
        self.store.add_message_reply(sent["id"], {"body": "See you", "player_id": self.zoe}, {"role": "coach"}, "Coach")
        self.assertEqual(self.new("coach", sent["id"]), 0)
        with self.assertRaises(ValueError):
            self.store.mark_replies_seen("coach", None, None, [{"id": sent["id"]}])

    def test_replies_from_before_the_feature_never_count(self) -> None:
        sent = self.store.add_message({"audience": "team", "body": "Old news"}, None, "Coach")
        self.family_reply(sent["id"], self.ava)
        self.store.data["reply_badges_since"] = "2999-01-01T00:00:00+00:00"
        self.assertEqual(self.new("coach", sent["id"]), 0)

    def test_a_family_started_message_is_new_to_the_people_who_can_see_it(self) -> None:
        started = self.store.add_family_message({"role": "player", "player_id": self.ava}, {"body": "Can Ava miss Friday?"})
        self.assertEqual(self.new("coach", started["id"]), 1)
        self.store.add_message_reply(started["id"], {"body": "Fine", "player_id": self.ava}, {"role": "coach"}, "Coach")
        self.assertEqual(self.new("coach", started["id"]), 0)

    def test_marking_respects_scope_and_who_can_see_the_message(self) -> None:
        blue = self.store.add_message({"audience": "team", "team_id": self.blue, "body": "Blue only"}, None, "Coach")
        self.family_reply(blue["id"], self.zoe)
        self.assertEqual(self.store.mark_replies_seen(self.sam, [blue["id"]], {self.gold}), 0)
        private = self.store.add_family_message({"role": "player", "player_id": self.ava}, {"body": "For the head coach"})
        self.assertEqual(self.store.mark_replies_seen(self.sam, [private["id"]], {self.gold}), 0)
        self.assertEqual(self.store.mark_replies_seen("coach", [blue["id"], private["id"]], None), 2)
        with self.assertRaises(ValueError):
            self.store.mark_replies_seen("coach", "not a list", None)
        with self.assertRaises(PermissionError):
            self.store.mark_replies_seen("", [blue["id"]], None)

    def test_baseline_is_set_once_and_kept(self) -> None:
        path = Path(self.tmp.name) / "fresh.json"
        first = app.Store(path)
        since = first.data["reply_badges_since"]
        self.assertTrue(since)
        first.add_player({"name": "Ava", "position": "Pitcher", "team_id": first.list_teams()[0]["id"]})
        again = app.Store(path)
        self.assertEqual(again.data["reply_badges_since"], since)
        self.assertEqual(json.loads(path.read_text())["reply_badges_since"], since)


class ReplyBadgeHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def test_badges_and_seen_over_http(self) -> None:
        self.store.data["reply_badges_since"] = LONG_AGO
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        self.call("PUT", f"/api/players/{ava['id']}/login", {"username": "ava", "password": "player-pass"})
        _s, sent = self.call("POST", "/api/messages", {"audience": "team", "body": "Practice at 5"})
        self.sign_out()
        self.login_player("ava", "player-pass")
        self.assertEqual(self.call("POST", f"/api/messages/{sent['id']}/replies", {"body": "See you there"})[0], 201)
        self.assertEqual(self.call("POST", "/api/messages/seen", {"ids": [sent["id"]]})[0], 403)
        self.sign_out()
        self.login_coach()
        _s, listed = self.call("GET", "/api/messages")
        self.assertEqual(listed["messages"][0]["new_replies"], 1)
        status, result = self.call("POST", "/api/messages/seen", {"ids": [sent["id"]]})
        self.assertEqual((status, result["marked"]), (200, 1))
        _s, listed = self.call("GET", "/api/messages")
        self.assertNotIn("new_replies", listed["messages"][0])
        self.assertEqual(self.call("POST", "/api/messages/seen", {"ids": "nope"})[0], 400)
        self.sign_out()
        self.login_player("ava", "player-pass")
        self.call("POST", f"/api/messages/{sent['id']}/replies", {"body": "One more thing"})
        self.sign_out()
        self.login_coach()
        thread = {"threads": [{"id": sent["id"], "player_id": ava["id"]}]}
        self.assertEqual(self.call("POST", "/api/messages/seen", thread)[1]["marked"], 1)
        _s, listed = self.call("GET", "/api/messages")
        self.assertNotIn("new_by_thread", listed["messages"][0])


if __name__ == "__main__":
    unittest.main()
