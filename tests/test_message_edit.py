#!/usr/bin/env python3
"""Tests for editing a sent message."""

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
from test_parents import FakeNotifier


class MessageEditStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]
        self.staff = self.store.add_staff({"name": "Sam Lee", "role": "Assistant Coach", "access_level": "Manager", "team_ids": [self.gold]})["id"]
        self.key = f"staff:{self.staff}"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def edit(self, message_id: str, body: str, scope=None, by: str = "Coach", viewer: str = "coach") -> dict:
        return self.store.edit_message(message_id, {"body": body}, scope, by, viewer)

    def test_edit_shows_the_new_text_with_an_edited_mark(self) -> None:
        sent = self.store.add_message({"audience": "team", "team_id": self.gold, "body": "Practice at 5"}, None, "Coach")
        self.assertNotIn("edited_at", self.store.messages_for_player(self.ava)[0])
        edited = self.edit(sent["id"], "Practice at 6")
        self.assertEqual(edited["body"], "Practice at 6")
        self.assertTrue(edited["edited_at"])
        mine = self.store.messages_for_player(self.ava)[0]
        self.assertEqual((mine["body"], bool(mine["edited_at"])), ("Practice at 6", True))
        self.assertNotIn("edited_by", mine)
        listed = self.store.list_messages(None, "coach")[0]
        self.assertEqual((listed["body"], listed["edited_by"], listed["can_edit"]), ("Practice at 6", "Coach", True))

    def test_same_text_is_not_marked_edited(self) -> None:
        sent = self.store.add_message({"audience": "team", "body": "Hello"}, None, "Coach")
        self.assertNotIn("edited_at", self.edit(sent["id"], "Hello"))

    def test_edit_does_not_resend_or_reset_reads(self) -> None:
        self.store.add_contact({"name": "Dana", "relationship": "Mom", "email": "dana@example.com", "notify_email": True, "player_ids": [self.ava]})
        sent = self.store.add_message({"audience": "player", "recipient_id": self.ava, "body": "Bring water", "notify_family": True}, None, "Coach")
        before = len(self.store.notifier.sent)
        self.store.mark_message_read(sent["id"], self.ava)
        self.edit(sent["id"], "Bring water and a snack")
        self.assertEqual(len(self.store.notifier.sent), before)
        self.assertEqual(self.store.list_messages()[0]["read_count"], 1)

    def test_validation(self) -> None:
        sent = self.store.add_message({"audience": "team", "body": "Hello"}, None, "Coach")
        for bad in ("", "   ", "x" * (app.MAX_MESSAGE_LEN + 1)):
            with self.assertRaises(ValueError, msg=repr(bad[:5])):
                self.edit(sent["id"], bad)
        with self.assertRaises(ValueError):
            self.store.edit_message(sent["id"], "not a dict", None, "Coach", "coach")
        with self.assertRaises(KeyError):
            self.edit("msg-missing", "x")

    def test_staff_edit_their_own_messages_in_their_own_scope(self) -> None:
        mine = self.store.add_message({"audience": "team", "team_id": self.gold, "body": "From Sam"}, {self.gold}, "Sam Lee", by_key=self.key)
        coach = self.store.add_message({"audience": "team", "team_id": self.gold, "body": "From the coach"}, None, "Coach")
        self.edit(mine["id"], "From Sam, edited", {self.gold}, "Sam Lee", self.key)
        with self.assertRaises(PermissionError):
            self.edit(coach["id"], "Hijacked", {self.gold}, "Sam Lee", self.key)
        # The coach can fix any message, including a staff member's.
        self.assertEqual(self.edit(mine["id"], "Coach fixed it")["body"], "Coach fixed it")
        by_id = {m["id"]: m for m in self.store.list_messages({self.gold}, self.key)}
        self.assertEqual((by_id[mine["id"]]["can_edit"], by_id[coach["id"]]["can_edit"]), (True, False))
        # A message on a team outside the staff member's scope is not even visible.
        blue = self.store.add_message({"audience": "team", "team_id": self.blue, "body": "Blue"}, None, "Coach")
        with self.assertRaises(KeyError):
            self.edit(blue["id"], "Nope", {self.gold}, "Sam Lee", self.key)

    def test_staff_board_posts_and_report_messages(self) -> None:
        board = self.store.add_message({"audience": "staff", "body": "Staff meeting Friday"}, None, "Sam Lee", by_key=self.key)
        self.assertEqual(self.edit(board["id"], "Staff meeting Saturday", None, "Sam Lee", self.key)["body"], "Staff meeting Saturday")
        report = self.store.add_message({"audience": "player", "recipient_id": self.ava, "body": "Report", "kind": "report", "report_days": 30}, None, "Coach")
        with self.assertRaisesRegex(ValueError, "can't be edited"):
            self.edit(report["id"], "Changed")
        self.assertFalse(next(m for m in self.store.list_messages(None, "coach") if m["id"] == report["id"])["can_edit"])


class MessageEditHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def test_coach_edits_and_players_cannot(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        self.call("PUT", f"/api/players/{ava['id']}/login", {"username": "ava", "password": "player-pass"})
        _s, sent = self.call("POST", "/api/messages", {"audience": "team", "body": "Practice at 5"})
        status, edited = self.call("PUT", f"/api/messages/{sent['id']}", {"body": "Practice at 6"})
        self.assertEqual(status, 200, edited)
        self.assertEqual(edited["body"], "Practice at 6")
        self.assertEqual(self.call("PUT", f"/api/messages/{sent['id']}", {"body": ""})[0], 400)
        self.assertEqual(self.call("PUT", "/api/messages/msg-missing00", {"body": "x"})[0], 404)
        _s, listed = self.call("GET", "/api/messages")
        self.assertTrue(listed["messages"][0]["can_edit"])
        self.sign_out()
        self.login_player("ava", "player-pass")
        self.assertEqual(self.call("PUT", f"/api/messages/{sent['id']}", {"body": "Hijacked"})[0], 403)
        _s, inbox = self.call("GET", "/api/messages")
        self.assertEqual(inbox["messages"][0]["body"], "Practice at 6")
        self.assertTrue(inbox["messages"][0]["edited_at"])


if __name__ == "__main__":
    unittest.main()
