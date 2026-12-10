#!/usr/bin/env python3
"""Tests for families starting a conversation with a coach."""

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


def player_session(pid: str, parent: str = "") -> dict:
    session = {"role": "player", "player_id": pid}
    if parent:
        session.update(parent_contact_id="contact-1", parent_name=parent)
    return session


class FamilyMessageStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]
        self.head = self.staff("Casey Morgan", "Head Coach", [self.gold])
        self.helper = self.staff("Sam Lee", "Assistant Coach", [self.gold])
        self.blue_helper = self.staff("Pat Kim", "Assistant Coach", [self.blue])

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def staff(self, name: str, role: str, teams: list[str], login: bool = True) -> str:
        member = self.store.add_staff({"name": name, "role": role, "access_level": "Manager", "team_ids": teams})
        if login:
            self.store.set_staff_password(member["id"], "staffpass1")
        return member["id"]

    def staff_session(self, staff_id: str) -> dict:
        return {"role": "staff", "staff_id": staff_id, "access_level": "Manager"}

    def start(self, pid: str, body: str = "Can Ava miss Friday?", to: str = "head", parent: str = "Dana") -> dict:
        return self.store.add_family_message(player_session(pid, parent), {"body": body, "to": to})

    def test_head_coach_is_the_default_and_staff_can_be_opened_up(self) -> None:
        keys = lambda pid: [c["key"] for c in self.store.family_message_contacts(pid)]
        self.assertEqual(keys(self.ava), ["head"])
        self.assertEqual(self.store.family_message_contacts(self.ava)[0]["detail"], "Casey Morgan")
        self.store.update_staff(self.helper, {"family_contact": True})
        self.store.update_staff(self.blue_helper, {"family_contact": True})
        self.assertEqual(keys(self.ava), ["head", f"staff:{self.helper}"])
        self.assertEqual(keys(self.zoe), ["head", f"staff:{self.blue_helper}"])
        # A person without a login can't answer, so families can't pick them.
        quiet = self.staff("Lou Ray", "Assistant Coach", [self.gold], login=False)
        self.store.update_staff(quiet, {"family_contact": True})
        self.assertNotIn(f"staff:{quiet}", keys(self.ava))
        # A head coach is already reached through "Head coach", so isn't listed twice.
        self.store.update_staff(self.head, {"family_contact": True})
        self.assertEqual(keys(self.ava), ["head", f"staff:{self.helper}"])
        self.assertTrue(self.store.update_staff(self.helper, {"family_contact": True})["family_contact"])
        self.assertFalse(self.store.update_staff(self.helper, {"family_contact": False})["family_contact"])

    def test_a_family_starts_a_conversation_and_the_coach_answers(self) -> None:
        sent = self.start(self.ava)
        self.assertEqual((sent["body"], sent["to_name"], sent["from_family"]), ("Can Ava miss Friday?", "Head coach", True))
        self.assertNotIn("created_by", sent)
        self.assertEqual([m["id"] for m in self.store.messages_for_player(self.ava)], [sent["id"]])
        self.assertEqual(self.store.messages_for_player(self.zoe), [])
        mine = self.store.list_messages(None, "coach")[0]
        self.assertEqual((mine["created_by"], mine["to_name"], mine["family_role"], mine["can_edit"]), ("Dana", "Head coach", "parent", False))
        reply = self.store.add_message_reply(sent["id"], {"body": "That's fine", "player_id": self.ava}, {"role": "coach"}, "Coach")
        self.assertEqual(reply["by_role"], "staff")
        self.store.add_message_reply(sent["id"], {"body": "Thanks!"}, player_session(self.ava, "Dana"), "Dana")
        self.assertEqual([r["body"] for r in self.store.messages_for_player(self.ava)[0]["replies"]], ["That's fine", "Thanks!"])

    def test_only_the_person_it_was_sent_to_sees_it(self) -> None:
        self.store.update_staff(self.helper, {"family_contact": True})
        to_head = self.start(self.ava, "Question for the head coach")
        to_sam = self.start(self.ava, "Question for Sam", f"staff:{self.helper}")
        seen = lambda staff_id: sorted(m["body"] for m in self.store.list_messages(None, f"staff:{staff_id}") if m.get("from_family"))
        self.assertEqual(seen(self.head), ["Question for the head coach"])
        self.assertEqual(seen(self.helper), ["Question for Sam"])
        self.assertEqual(seen(self.blue_helper), [])
        self.assertEqual(len([m for m in self.store.list_messages(None, "coach") if m.get("from_family")]), 2)
        # Staff who can't see a conversation can't answer it.
        with self.assertRaises(KeyError):
            self.store.add_message_reply(to_sam["id"], {"body": "Hi", "player_id": self.ava}, self.staff_session(self.head), "Casey Morgan")
        answer = self.store.add_message_reply(to_head["id"], {"body": "Sure", "player_id": self.ava}, self.staff_session(self.head), "Casey Morgan")
        self.assertEqual(answer["by_name"], "Casey Morgan")
        # The main coach can always answer.
        self.store.add_message_reply(to_sam["id"], {"body": "Coach here", "player_id": self.ava}, {"role": "coach"}, "Coach")

    def test_checks(self) -> None:
        for bad in ("", "   ", "x" * (app.MAX_REPLY_LEN + 1)):
            with self.assertRaises(ValueError, msg=repr(bad[:4])):
                self.start(self.ava, bad)
        with self.assertRaisesRegex(ValueError, "Choose who"):
            self.start(self.ava, "Hi", "staff:nobody")
        with self.assertRaisesRegex(ValueError, "Choose who"):
            self.start(self.ava, "Hi", f"staff:{self.helper}")
        with self.assertRaises(PermissionError):
            self.store.add_family_message({"role": "coach"}, {"body": "Hi"})
        with self.assertRaises(PermissionError):
            self.store.add_family_message(None, {"body": "Hi"})
        with self.assertRaises(ValueError):
            self.store.add_family_message(player_session(self.ava), "nope")

    def test_daily_limit(self) -> None:
        for i in range(app.MAX_FAMILY_STARTS_PER_DAY):
            self.start(self.ava, f"Question {i}")
        with self.assertRaisesRegex(ValueError, "several conversations today"):
            self.start(self.ava, "One more")
        self.start(self.zoe, "Different family")

    def test_a_player_can_write_as_herself(self) -> None:
        sent = self.store.add_family_message(player_session(self.ava), {"body": "Coach, can I pitch Saturday?"})
        self.assertEqual(self.store.list_messages(None, "coach")[0]["created_by"], "Ava")
        self.assertEqual(sent["family_role"], "player")

    def test_staff_cannot_edit_them_and_report_flow_unchanged(self) -> None:
        sent = self.start(self.ava)
        with self.assertRaises(PermissionError):
            self.store.edit_message(sent["id"], {"body": "x"}, None, "Coach", "coach")


class FamilyMessageHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def test_family_writes_and_coach_answers_over_http(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        self.call("PUT", f"/api/players/{ava['id']}/login", {"username": "ava", "password": "player-pass"})
        _s, staff = self.call("POST", "/api/staff", {"name": "Sam Lee", "role": "Assistant Coach", "access_level": "Manager", "family_contact": True})
        self.assertTrue(staff["family_contact"])
        self.assertEqual(self.call("POST", "/api/messages/family", {"body": "Hi"})[0], 403)
        self.sign_out()
        self.login_player("ava", "player-pass")
        status, inbox = self.call("GET", "/api/messages")
        self.assertEqual([c["key"] for c in inbox["contacts"]], ["head"])
        status, sent = self.call("POST", "/api/messages/family", {"body": "Can Ava miss Friday?", "to": "head"})
        self.assertEqual(status, 201, sent)
        self.assertEqual(self.call("POST", "/api/messages/family", {"body": "x", "to": "nobody"})[0], 400)
        self.sign_out()
        self.login_coach()
        _s, listed = self.call("GET", "/api/messages")
        mine = next(m for m in listed["messages"] if m["id"] == sent["id"])
        self.assertEqual((mine["from_family"], mine["created_by"]), (True, "Ava"))
        status, reply = self.call("POST", f"/api/messages/{sent['id']}/replies", {"body": "Fine by me", "player_id": ava["id"]})
        self.assertEqual(status, 201, reply)
        self.sign_out()
        self.login_player("ava", "player-pass")
        _s, inbox = self.call("GET", "/api/messages")
        self.assertEqual([r["body"] for r in inbox["messages"][0]["replies"]], ["Fine by me"])


if __name__ == "__main__":
    unittest.main()
