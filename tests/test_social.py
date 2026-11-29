#!/usr/bin/env python3
"""Tests for the Social page: posts and newsletters."""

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
from test_store import PNG, SVG


class SocialTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def post(self, scope=None, **fields) -> dict:
        payload = {"kind": "newsletter", "title": "November news", "body": "Great season so far.", **fields}
        return self.store.add_social_post(payload, scope, "Coach")

    def inbox(self, pid: str) -> list[str]:
        return [m["body"] for m in self.store.messages_for_player(pid)]

    def test_draft_then_send_to_one_team(self) -> None:
        post = self.post(team_id=self.blue, target="players", link="example.com/news")
        self.assertEqual((post["status"], post["audience_label"], post["audience_count"]),
                         ("draft", "14U Blue players and families", 1))
        self.assertEqual(self.inbox(self.zoe), [])
        sent = self.store.send_social_post(post["id"], None)
        self.assertEqual((sent["status"], sent["sent_count"]), ("sent", 1))
        self.assertEqual(self.inbox(self.zoe), ["November news\n\nGreat season so far.\n\nhttps://example.com/news"])
        self.assertEqual(self.inbox(self.ava), [])

    def test_everyone_reaches_players_and_staff(self) -> None:
        post = self.post(send=True)
        self.assertEqual(post["status"], "sent")
        self.assertEqual(len(self.inbox(self.ava)), 1)
        self.assertEqual(len(self.inbox(self.zoe)), 1)
        staff_msgs = [m for m in self.store.list_messages() if m.get("audience") == "staff"]
        self.assertEqual(len(staff_msgs), 1)
        self.assertTrue(post["audience_label"].endswith("+ staff"))

    def test_public_only_post_and_shares(self) -> None:
        post = self.post(kind="post", channels=["facebook", "instagram"], target="players", hashtags="#GoAlpha   #softball")
        self.assertEqual((post["target"], post["hashtags"]), ("public", "#GoAlpha #softball"))
        with self.assertRaises(ValueError):
            self.store.send_social_post(post["id"], None)
        shared = self.store.mark_social_shared(post["id"], {"channel": "facebook"}, None)
        self.assertIn("facebook", shared["shares"])
        self.assertEqual(shared["status"], "sent")
        with self.assertRaises(ValueError):
            self.store.mark_social_shared(post["id"], {"channel": "myspace"}, None)

    def test_validation(self) -> None:
        for fields in ({"title": ""}, {"body": ""}, {"kind": "flyer"}, {"channels": []}, {"target": "nobody"},
                       {"link": "javascript:alert(1)"}, {"team_id": "team-nope"}):
            with self.assertRaises(ValueError, msg=fields):
                self.post(**fields)

    def test_team_limited_staff(self) -> None:
        with self.assertRaises(PermissionError):
            self.post(scope={self.blue}, target="players")
        mine = self.post(scope={self.blue}, target="players", team_id=self.blue)
        other = self.post(team_id=self.gold, target="players")
        titles = {p["id"] for p in self.store.list_social({self.blue})}
        self.assertEqual(titles, {mine["id"]})
        with self.assertRaises(KeyError):
            self.store.update_social_post(other["id"], {"title": "x"}, {self.blue})

    def test_image_upload_and_cleanup(self) -> None:
        post = self.post()
        with self.assertRaises(ValueError):
            self.store.set_social_image(post["id"], "x.svg", SVG, None)
        with self.assertRaises(ValueError):
            self.store.set_social_image(post["id"], "x.png", b"<html>", None)
        view = self.store.set_social_image(post["id"], "team.png", PNG, None)
        self.assertTrue(view["has_image"])
        self.assertNotIn("image", view)
        path, image = self.store.social_image(post["id"], None)
        self.assertEqual((path.read_bytes(), image["type"]), (PNG, "image/png"))
        self.store.set_social_image(post["id"], "team2.png", PNG, None)
        self.assertEqual(len(list(self.store.social_image_dir.iterdir())), 1)
        self.store.delete_social_post(post["id"], None)
        self.assertEqual(list(self.store.social_image_dir.iterdir()), [])


class SocialHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    give_player_login = test_app.HttpTests.give_player_login
    sign_out = test_app.HttpTests.sign_out

    def test_routes_and_permissions(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        team = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": team})
        status, post = self.call("POST", "/api/social", {"kind": "newsletter", "title": "News", "body": "Hello families"})
        self.assertEqual((status, post["status"]), (201, "draft"), post)
        status, edited = self.call("PUT", f"/api/social/{post['id']}", {"body": "Hello again"})
        self.assertEqual((status, edited["body"]), (200, "Hello again"))
        status, sent = self.call("POST", f"/api/social/{post['id']}/send", {})
        self.assertEqual((status, sent["status"]), (200, "sent"))
        status, shared = self.call("POST", f"/api/social/{post['id']}/shared", {"channel": "x"})
        self.assertEqual(status, 200)
        self.assertIn("x", shared["shares"])
        status, listing = self.call("GET", "/api/social")
        self.assertEqual((status, [p["id"] for p in listing["posts"]]), (200, [post["id"]]))

        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()
        self.login_player("ava7", "player-pass")
        status, inbox = self.call("GET", "/api/messages")
        self.assertEqual(status, 200)
        self.assertIn("News\n\nHello again", [m["body"] for m in inbox["messages"]])
        for method, path, body in (
            ("GET", "/api/social", None),
            ("POST", "/api/social", {"title": "x", "body": "y"}),
            ("PUT", f"/api/social/{post['id']}", {}),
            ("POST", f"/api/social/{post['id']}/send", {}),
            ("DELETE", f"/api/social/{post['id']}", None),
        ):
            status, _ = self.call(method, path, body)
            self.assertEqual(status, 403, (method, path))

        self.sign_out()
        self.login_coach()
        status, _ = self.call("DELETE", f"/api/social/{post['id']}")
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
