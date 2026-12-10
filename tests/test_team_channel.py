#!/usr/bin/env python3
"""Tests for the Team channel: one group chat per team in Messages."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def family(pid: str, parent: str = "", contact: str = "contact-1") -> dict:
    session = {"role": "player", "player_id": pid}
    if parent:
        session.update(parent_contact_id=contact, parent_name=parent)
    return session


COACH = {"role": "coach"}


class TeamChannelStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava Diaz", "position": "Pitcher", "number": 21, "team_id": self.gold})["id"]
        self.mia = self.store.add_player({"name": "Mia Brooks", "position": "Catcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe Kim", "position": "Shortstop", "team_id": self.blue})["id"]
        self.manager = self.staff("Lisa Moreno", "Team Manager", "Manager", [self.gold])
        self.helper = self.staff("Sam Lee", "Assistant Coach", "Assistant", [self.gold])
        self.reader = self.staff("Ray Reed", "Scorekeeper", "Read-only", [self.gold])
        self.blue_coach = self.staff("Pat Kim", "Head Coach", "Manager", [self.blue])

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def staff(self, name: str, role: str, level: str, teams: list[str]) -> dict:
        member = self.store.add_staff({"name": name, "role": role, "access_level": level, "team_ids": teams})
        return {"role": "staff", "staff_id": member["id"], "access_level": level}

    def post(self, session: dict, body: str = "Hello team", team: str | None = None) -> dict:
        payload = {"body": body}
        if team:
            payload["team_id"] = team
        return self.store.add_channel_post(session, payload)

    def test_every_role_on_the_team_can_post_and_sees_role_tags(self) -> None:
        self.post(COACH, "Great practice", self.gold)
        self.post(self.manager, "Snacks are in Resources", self.gold)
        self.post(self.helper, "Bring both jerseys", self.gold)
        self.post(family(self.ava, "Kara Diaz"), "Photos are up!")
        self.post(family(self.ava), "thanks coach")
        view = self.store.channel_view(family(self.mia, "Tom Brooks", "contact-2"))
        self.assertEqual(view["team"]["id"], self.gold)
        got = [(p["by_name"], p["role_label"], p["role_kind"]) for p in view["posts"]]
        self.assertEqual(got, [
            ("Coach", "Coach", "coach"),
            ("Lisa Moreno", "Staff · Manager", "staff"),
            ("Sam Lee", "Coach", "coach"),
            ("Kara Diaz", "Parent of Ava #21", ""),
            ("Ava Diaz", "Player", "player"),
        ])
        self.assertTrue(view["can"]["post"])
        self.assertFalse(view["can"]["moderate"])
        # Families don't get other families' player ids or the moderation lists.
        self.assertTrue(all("player_id" not in p for p in view["posts"]))
        self.assertNotIn("mutes", view)
        self.assertNotIn("notes", view)
        mine = self.store.channel_view(family(self.ava, "Kara Diaz"))["posts"]
        self.assertEqual([p["mine"] for p in mine], [False, False, False, True, False])
        staff_view = self.store.channel_view(self.manager, self.gold)
        self.assertEqual(staff_view["posts"][3]["player_id"], self.ava)

    def test_people_off_the_team_are_turned_away(self) -> None:
        self.post(COACH, "Gold only", self.gold)
        with self.assertRaises(PermissionError):
            self.post(family(self.zoe), "Hi gold", self.gold)
        with self.assertRaises(PermissionError):
            self.post(self.blue_coach, "Hi gold", self.gold)
        with self.assertRaises(PermissionError):
            self.store.channel_view(self.blue_coach, self.gold)
        self.assertEqual(self.store.channel_view(family(self.zoe))["posts"], [])
        gold_post = self.store.channel_view(COACH, self.gold)["posts"][0]["id"]
        with self.assertRaises(KeyError):
            self.store.delete_channel_post(self.blue_coach, gold_post)
        with self.assertRaises(PermissionError):
            self.store.channel_view(None)
        # Staff covering several teams pick one; the coach sees every team.
        self.assertEqual([t["id"] for t in self.store.channel_view(COACH)["teams"]], [self.gold, self.blue])
        self.assertEqual([t["id"] for t in self.store.channel_view(self.manager)["teams"]], [self.gold])
        with self.assertRaises(PermissionError):
            self.post(COACH, "Which team?")

    def test_read_only_staff_read_but_cannot_post_or_moderate(self) -> None:
        sent = self.post(family(self.ava, "Kara Diaz"), "Is the game on?")
        view = self.store.channel_view(self.reader)
        self.assertEqual(len(view["posts"]), 1)
        self.assertEqual(view["can"], {"post": False, "moderate": False})
        with self.assertRaisesRegex(PermissionError, "Read-only"):
            self.post(self.reader, "Hi", self.gold)
        with self.assertRaises(PermissionError):
            self.store.delete_channel_post(self.reader, sent["id"])
        with self.assertRaises(PermissionError):
            self.store.set_channel_mute(self.reader, {"team_id": self.gold, "player_id": self.ava}, True)
        with self.assertRaises(PermissionError):
            self.store.set_channel_pin(self.reader, {"post_id": sent["id"]}, True)
        with self.assertRaises(PermissionError):
            self.store.channel_can_upload(self.reader)
        # Assistants post but don't moderate.
        self.assertEqual(self.store.channel_view(self.helper)["can"], {"post": True, "moderate": False})
        with self.assertRaises(PermissionError):
            self.store.delete_channel_post(self.helper, sent["id"])

    def test_mute_is_enforced_and_staff_see_who_is_muted(self) -> None:
        self.store.set_channel_mute(self.manager, {"team_id": self.gold, "player_id": self.mia}, True)
        for session in (family(self.mia, "Tom Brooks", "contact-2"), family(self.mia)):
            with self.assertRaisesRegex(PermissionError, "turned off"):
                self.post(session, "Let me post")
            with self.assertRaises(PermissionError):
                self.store.channel_can_upload(session)
            view = self.store.channel_view(session)
            self.assertTrue(view["muted"])
            self.assertFalse(view["can"]["post"])
        # Other families still post, and the muted family still reads.
        self.post(family(self.ava, "Kara Diaz"), "Still here")
        self.assertEqual(len(self.store.channel_view(family(self.mia))["posts"]), 1)
        staff = self.store.channel_view(COACH, self.gold)
        self.assertEqual([(m["player_id"], m["family"]) for m in staff["mutes"]], [(self.mia, "Brooks family")])
        self.assertEqual([(n["kind"], n["subject"], n["active"], n["mine"]) for n in staff["notes"]], [("muted", "Brooks family", True, False)])
        self.assertEqual(self.store.channel_view(self.manager)["notes"][0]["mine"], True)
        with self.assertRaises(ValueError):
            self.store.set_channel_mute(COACH, {"team_id": self.gold, "player_id": self.zoe}, True)
        self.store.set_channel_mute(COACH, {"team_id": self.gold, "player_id": self.mia}, False)
        staff = self.store.channel_view(COACH, self.gold)
        self.assertEqual(staff["mutes"], [])
        self.assertEqual([(n["kind"], n["active"]) for n in staff["notes"]], [("muted", False), ("unmuted", False)])
        self.post(family(self.mia), "Thanks coach")

    def test_delete_permissions(self) -> None:
        kara = family(self.ava, "Kara Diaz")
        own = self.post(kara, "Oops typo")
        other = self.post(family(self.mia, "Tom Brooks", "contact-2"), "Rude post")
        coach_post = self.post(COACH, "Coach post", self.gold)
        with self.assertRaises(PermissionError):
            self.store.delete_channel_post(kara, other["id"])
        with self.assertRaises(PermissionError):
            self.store.delete_channel_post(kara, coach_post["id"])
        self.store.delete_channel_post(kara, own["id"])
        self.store.delete_channel_post(self.manager, other["id"])
        with self.assertRaises(KeyError):
            self.store.delete_channel_post(COACH, other["id"])
        staff = self.store.channel_view(COACH, self.gold)
        self.assertEqual([p["id"] for p in staff["posts"]], [coach_post["id"]])
        # Only a moderator's removal of someone else's post leaves a staff note.
        self.assertEqual([(n["kind"], n["subject"], n["by"]) for n in staff["notes"]], [("deleted", "Tom Brooks", "Lisa Moreno")])
        flags = self.store.channel_view(kara)["posts"][0]
        self.assertEqual((flags["can_delete"], flags["can_edit"]), (False, False))
        self.assertTrue(self.store.channel_view(self.manager)["posts"][0]["can_delete"])

    def test_edit_own_post_only(self) -> None:
        kara = family(self.ava, "Kara Diaz")
        sent = self.post(kara, "Game at 9")
        edited = self.store.edit_channel_post(kara, sent["id"], {"body": "Game at 10"})
        self.assertEqual(edited["body"], "Game at 10")
        self.assertIn("edited_at", edited)
        with self.assertRaises(PermissionError):
            self.store.edit_channel_post(COACH, sent["id"], {"body": "Coach changed it"})
        with self.assertRaises(PermissionError):
            self.store.edit_channel_post(family(self.ava), sent["id"], {"body": "Player changed it"})
        self.store.set_channel_mute(COACH, {"team_id": self.gold, "player_id": self.ava}, True)
        with self.assertRaises(PermissionError):
            self.store.edit_channel_post(kara, sent["id"], {"body": "Muted edit"})

    def test_unread_counts_follow_each_viewer(self) -> None:
        kara = family(self.ava, "Kara Diaz")
        tom = family(self.mia, "Tom Brooks", "contact-2")
        self.post(COACH, "One", self.gold)
        self.post(self.manager, "Two", self.gold)
        self.post(kara, "Three")
        self.assertEqual(self.store.channel_summary(tom)["unread"], 3)
        # Posting counts as having read everything up to your own post.
        self.assertEqual(self.store.channel_summary(kara)["unread"], 0)
        self.assertEqual(self.store.channel_summary(COACH)["teams"], [
            {"id": self.gold, "name": self.store.list_teams()[0]["name"], "unread": 2},
            {"id": self.blue, "name": "14U Blue", "unread": 0},
        ])
        posts = self.store.channel_view(tom)["posts"]
        self.store.mark_channel_seen(tom, {"team_id": self.gold, "at": posts[1]["created_at"]})
        view = self.store.channel_view(tom)
        self.assertEqual(view["last_seen"], posts[1]["created_at"])
        self.assertEqual(self.store.channel_summary(tom)["unread"], 1)
        # Seen never moves backwards, and the player login keeps its own count.
        self.store.mark_channel_seen(tom, {"team_id": self.gold, "at": posts[0]["created_at"]})
        self.assertEqual(self.store.channel_summary(tom)["unread"], 1)
        self.assertEqual(self.store.channel_summary(family(self.mia))["unread"], 3)
        self.assertEqual(self.store.mark_channel_seen(tom, {"team_id": self.gold})["unread"], 0)
        self.post(tom, "Four")
        self.assertEqual(self.store.channel_summary(tom)["unread"], 0)
        with self.assertRaises(ValueError):
            self.store.mark_channel_seen(tom, {"team_id": self.gold, "at": "yesterday"})
        with self.assertRaises(PermissionError):
            self.store.mark_channel_seen(tom, {"team_id": self.blue})
        # The staff mail badge isn't touched: family-reply counts are separate.
        self.assertEqual(sum(m.get("new_replies", 0) for m in self.store.list_messages(None, "coach")), 0)

    def test_pin_one_post(self) -> None:
        first = self.post(COACH, "Uniform pickup Thursday 6pm", self.gold)
        second = self.post(family(self.ava), "ok")
        self.store.set_channel_pin(self.manager, {"post_id": first["id"]}, True)
        view = self.store.channel_view(family(self.ava))
        self.assertEqual(view["pinned"]["id"], first["id"])
        self.assertEqual([p["pinned"] for p in view["posts"]], [True, False])
        self.store.set_channel_pin(COACH, {"post_id": second["id"]}, True)
        self.assertEqual(self.store.channel_view(COACH, self.gold)["pinned"]["id"], second["id"])
        with self.assertRaises(PermissionError):
            self.store.set_channel_pin(family(self.ava), {"post_id": first["id"]}, True)
        self.store.set_channel_pin(COACH, {"team_id": self.gold}, False)
        self.assertIsNone(self.store.channel_view(COACH, self.gold)["pinned"])
        self.store.set_channel_pin(COACH, {"post_id": first["id"]}, True)
        self.store.delete_channel_post(COACH, first["id"])
        self.assertIsNone(self.store.channel_view(COACH, self.gold)["pinned"])

    def test_length_and_rate_limits(self) -> None:
        kara = family(self.ava, "Kara Diaz")
        for bad in ("", "   ", "x" * (app.MAX_MESSAGE_LEN + 1), None, 5):
            with self.assertRaises(ValueError, msg=repr(bad)):
                self.post(kara, bad)
        self.post(kara, "x" * app.MAX_MESSAGE_LEN)
        with mock.patch.object(app, "CHANNEL_RATE_POSTS", 3):
            self.post(kara, "two")
            self.post(kara, "three")
            with self.assertRaisesRegex(ValueError, "posting a lot"):
                self.post(kara, "four")
            # It's per person: the player login and the coach still post.
            self.post(family(self.ava), "me too")
            self.post(COACH, "Slow down folks", self.gold)

    def test_posts_cap_per_team(self) -> None:
        with mock.patch.object(app, "MAX_CHANNEL_POSTS", 3), mock.patch.object(app, "CHANNEL_RATE_POSTS", 100):
            for i in range(5):
                self.post(COACH, f"post {i}", self.gold)
            self.post(COACH, "blue", self.blue)
            self.assertEqual([p["body"] for p in self.store.channel_view(COACH, self.gold)["posts"]], ["post 2", "post 3", "post 4"])
            self.assertEqual(len(self.store.channel_view(COACH, self.blue)["posts"]), 1)

    def test_attachment_from_a_family(self) -> None:
        kara = family(self.ava, "Kara Diaz")
        held = self.store.save_message_upload("game.png", __import__("io").BytesIO(PNG), len(PNG))
        sent = self.store.add_channel_post(kara, {"body": "", "attachment_token": held["token"], "attachment_name": "game.png"})
        self.assertEqual((sent["body"], sent["attachment"]["type"]), ("", "image/png"))
        self.assertNotIn("file", sent["attachment"])
        path, entry = self.store.channel_attachment(family(self.mia), sent["id"])
        self.assertEqual(path.read_bytes(), PNG)
        with self.assertRaises(KeyError):
            self.store.channel_attachment(family(self.zoe), sent["id"])
        self.store.delete_channel_post(COACH, sent["id"])
        self.assertFalse(path.exists())

    def test_a_season_is_a_team(self) -> None:
        self.post(COACH, "Old season", self.gold)
        new = self.store.promote_team(self.gold, {"name": "Gold 2027", "sport": "Softball"})["id"]
        # The new season starts with an empty channel; the old one is read-only.
        self.assertEqual(self.store.channel_view(family(self.ava))["team"]["id"], new)
        self.assertEqual(self.store.channel_view(family(self.ava))["posts"], [])
        self.assertNotIn(self.gold, [t["id"] for t in self.store.channel_view(COACH)["teams"]])
        self.post(family(self.ava), "New season!")
        self.store.undo_promote_team(self.gold)
        bodies = [p["body"] for p in self.store.channel_view(COACH, self.gold)["posts"]]
        self.assertEqual(bodies, ["Old season", "New season!"])

    def test_channel_survives_a_reload(self) -> None:
        self.post(COACH, "Saved", self.gold)
        self.store.set_channel_mute(COACH, {"team_id": self.gold, "player_id": self.mia}, True)
        again = app.Store(self.store.path)
        self.assertEqual(again.channel_view(COACH, self.gold)["posts"][0]["body"], "Saved")
        self.assertTrue(again.channel_view(family(self.mia))["muted"])


class TeamChannelHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    login_staff = test_app.HttpTests.login_staff
    sign_out = test_app.HttpTests.sign_out

    def test_channel_over_http(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava Diaz", "position": "Pitcher", "number": 21, "team_id": gold})
        _s, mom = self.call("POST", "/api/contacts", {"name": "Kara Diaz", "relationship": "Mom", "player_ids": [ava["id"]]})
        self.call("PUT", f"/api/contacts/{mom['id']}/login", {"username": "kara", "password": "family-pass"})
        _s, reader = self.call("POST", "/api/staff", {"name": "Ray Reed", "role": "Scorekeeper", "access_level": "Read-only"})
        self.call("PUT", f"/api/staff/{reader['id']}/password", {"password": "staff-pass-1"})
        status, pin_me = self.call("POST", "/api/channel/posts", {"team_id": gold, "body": "Uniform pickup Thursday"})
        self.assertEqual(status, 201, pin_me)
        self.assertEqual(self.call("POST", "/api/channel/pin", {"post_id": pin_me["id"]})[0], 200)
        self.sign_out()

        self.login_player("kara", "family-pass")
        status, inbox = self.call("GET", "/api/messages")
        self.assertEqual(inbox["channel"]["unread"], 1)
        status, view = self.call("GET", "/api/channel")
        self.assertEqual((status, view["pinned"]["body"], view["can"]["post"]), (200, "Uniform pickup Thursday", True))
        status, sent = self.call("POST", "/api/channel/posts", {"body": "<b>Thanks</b>"})
        self.assertEqual(status, 201, sent)
        self.assertEqual(sent["body"], "<b>Thanks</b>")
        self.assertEqual(self.call("POST", "/api/channel/pin", {"post_id": sent["id"]})[0], 403)
        self.assertEqual(self.call("POST", "/api/channel/seen", {"team_id": gold})[0], 200)
        self.assertEqual(self.call("GET", "/api/messages")[1]["channel"]["unread"], 0)
        self.assertEqual(self.call("POST", "/api/channel/upload", raw=PNG)[0], 400)
        self.sign_out()

        self.login_staff("Ray Reed", "staff-pass-1")
        self.assertEqual(len(self.call("GET", "/api/channel")[1]["posts"]), 2)
        self.assertEqual(self.call("POST", "/api/channel/posts", {"team_id": gold, "body": "Hi"})[0], 403)
        self.assertEqual(self.call("DELETE", f"/api/channel/posts/{sent['id']}")[0], 403)
        self.assertEqual(self.call("POST", "/api/channel/upload", raw=PNG)[0], 403)
        self.sign_out()

        self.login_coach()
        status, body = self.call("POST", "/api/channel/mute", {"team_id": gold, "player_id": ava["id"]})
        self.assertEqual((status, body["family"]), (200, "Diaz family"))
        self.assertEqual(self.call("DELETE", f"/api/channel/posts/{sent['id']}")[0], 200)
        self.sign_out()

        self.login_player("kara", "family-pass")
        status, body = self.call("POST", "/api/channel/posts", {"body": "Let me post"})
        self.assertEqual(status, 403, body)
        self.assertTrue(self.call("GET", "/api/channel")[1]["muted"])
        self.assertEqual(self.call("POST", "/api/channel/posts", {"body": "x", "team_id": "team-nope0000"})[0], 403)
        self.sign_out()
        self.assertEqual(self.call("GET", "/api/channel")[0], 401)
        logged = [(e.get("action"), e.get("subject", "")) for e in self.store.support.recent("activity")]
        self.assertIn(("Turned off team channel posting for a family", "Diaz family"), logged)
        self.assertIn(("Deleted a team channel post", "Kara Diaz"), logged)
        self.assertIn(("Pinned a team channel post", ""), logged)
        self.assertIn(("Posted in the team channel", ""), logged)
        self.assertFalse(any("seen" in (a or "").lower() for a, _ in logged))


if __name__ == "__main__":
    unittest.main()
