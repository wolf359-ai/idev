#!/usr/bin/env python3
"""Tests for files and Resources links attached to messages."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app
from test_parents import FakeNotifier
from test_store import PNG

PDF = b"%PDF-1.4\n% lineup card\n"


class MessageAttachmentStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def upload(self, name: str, data: bytes) -> dict:
        return self.store.save_message_upload(name, io.BytesIO(data), len(data))

    def rule_book(self, **fields) -> dict:
        return self.store.add_resource_link({"title": "Rule book", "category": "rulebook", "url": "https://example.com/rules", **fields}, None, "Coach")

    def test_upload_checks_type_and_size(self) -> None:
        held = self.upload("Lineup card.pdf", PDF)
        self.assertEqual((held["name"], held["type"], held["size"]), ("Lineup card.pdf", "application/pdf", len(PDF)))
        self.assertRegex(held["token"], app.MESSAGE_UPLOAD_TOKEN_RE)
        self.assertEqual(self.upload("Dugout.PNG", PNG)["type"], "image/png")
        for name, data in (("macros.docx", PDF), ("page.html", b"<script>x</script>"), ("fake.pdf", b"not a pdf"), ("fake.png", PDF), ("empty.pdf", b"")):
            with self.assertRaises(ValueError, msg=name):
                self.upload(name, data)
        with self.assertRaisesRegex(ValueError, "at most 10 MB"):
            self.store.save_message_upload("big.pdf", io.BytesIO(b""), app.MAX_MESSAGE_FILE_BYTES + 1)

    def test_message_carries_a_file_to_its_families(self) -> None:
        held = self.upload("Lineup card.pdf", PDF)
        sent = self.store.add_message({"audience": "team", "team_id": self.gold, "body": "Lineup attached", "attachment_token": held["token"], "attachment_name": "Lineup card.pdf"})
        self.assertEqual((sent["attachment"]["name"], sent["attachment"]["type"], sent["attachment"]["kind"]), ("Lineup card.pdf", "application/pdf", "file"))
        self.assertNotIn("file", sent["attachment"])
        self.assertFalse((self.store.message_upload_dir / held["token"]).exists())
        path, entry = self.store.message_attachment(sent["id"], {"role": "player", "player_id": self.ava}, None)
        self.assertEqual(path.read_bytes(), PDF)
        with self.assertRaises(KeyError):
            self.store.message_attachment(sent["id"], {"role": "player", "player_id": self.zoe}, None)
        mine = self.store.messages_for_player(self.ava)[0]
        self.assertEqual(mine["attachment"]["name"], "Lineup card.pdf")
        self.assertNotIn("file", mine["attachment"])
        # A held file can only be used once, and only if it is really one of ours.
        with self.assertRaisesRegex(ValueError, "attach it again"):
            self.store.add_message({"audience": "team", "body": "Again", "attachment_token": held["token"]})
        for bad in ("../data.json", "x" * 32 + ".pdf", 5):
            with self.assertRaisesRegex(ValueError, "attach it again"):
                self.store.add_message({"audience": "team", "body": "Bad", "attachment_token": bad})

    def test_deleting_the_message_removes_the_file(self) -> None:
        held = self.upload("Photo.png", PNG)
        sent = self.store.add_message({"audience": "team", "body": "Photo", "attachment_token": held["token"]})
        stored = self.store.message_file_dir / next(m for m in self.store.data["messages"] if m["id"] == sent["id"])["attachment"]["file"]
        self.assertTrue(stored.is_file())
        self.store.delete_message(sent["id"])
        self.assertFalse(stored.exists())

    def test_delete_many_messages_at_once(self) -> None:
        held = self.upload("Photo.png", PNG)
        photo = self.store.add_message({"audience": "team", "body": "Photo", "attachment_token": held["token"]})
        notes = [self.store.add_message({"audience": "team", "body": f"Note {i}"}) for i in range(3)]
        stored = self.store.message_file_dir / next(m for m in self.store.data["messages"] if m["id"] == photo["id"])["attachment"]["file"]
        self.assertEqual(self.store.delete_messages([photo["id"], notes[0]["id"], notes[1]["id"], "msg-already-gone"]), 3)
        self.assertEqual([m["id"] for m in self.store.list_messages()], [notes[2]["id"]])
        self.assertFalse(stored.exists())
        self.assertEqual([m["id"] for m in app.Store(self.store.path).list_messages()], [notes[2]["id"]])
        self.assertEqual(self.store.delete_messages(["msg-already-gone"]), 0)
        for bad in ([], "msg-1", [5], None, ["m"] * (app.MAX_BROADCASTS + 1)):
            with self.assertRaises(ValueError, msg=repr(bad)[:40]):
                self.store.delete_messages(bad)

    def test_old_held_files_are_cleared_on_the_next_upload(self) -> None:
        old = self.upload("Old.pdf", PDF)
        stale = time.time() - (app.MESSAGE_UPLOAD_KEEP_HOURS + 1) * 3600
        os.utime(self.store.message_upload_dir / old["token"], (stale, stale))
        self.upload("New.pdf", PDF)
        self.assertFalse((self.store.message_upload_dir / old["token"]).exists())

    def test_resource_links_show_only_what_each_family_can_open(self) -> None:
        shared = self.rule_book(title="Shared rules")
        self.store.share_resource(shared["id"], {"audience": "team", "notify": False}, None, "Coach")
        private = self.rule_book(title="Coaches only")
        sent = self.store.add_message({"audience": "team", "body": "Read these", "resource_ids": [shared["id"], private["id"]]})
        self.assertEqual([r["title"] for r in sent["resource_links"]], ["Shared rules", "Coaches only"])
        self.assertNotIn("resource_ids", sent)
        listed = next(m for m in self.store.list_messages() if m["id"] == sent["id"])
        self.assertEqual([(r["title"], r["shared"]) for r in listed["resource_links"]], [("Shared rules", "team"), ("Coaches only", "none")])
        mine = self.store.messages_for_player(self.ava)[0]
        self.assertEqual([r["title"] for r in mine["resource_links"]], ["Shared rules"])
        self.assertNotIn("resource_ids", mine)

    def test_resource_links_are_checked(self) -> None:
        blue_only = self.rule_book(title="Blue rules", team_id=self.blue)
        with self.assertRaisesRegex(ValueError, "gone"):
            self.store.add_message({"audience": "team", "body": "x", "resource_ids": ["res-missing"]})
        with self.assertRaisesRegex(ValueError, "at most 5"):
            self.store.add_message({"audience": "team", "body": "x", "resource_ids": [f"r{i}" for i in range(6)]})
        with self.assertRaises(ValueError):
            self.store.add_message({"audience": "team", "body": "x", "resource_ids": blue_only["id"]})
        with self.assertRaises(ValueError):
            self.store.add_message({"audience": "team", "team_id": self.gold, "body": "x", "resource_ids": [blue_only["id"]]}, {self.gold})

    def test_family_email_and_text_point_to_the_app(self) -> None:
        self.store.add_contact({"name": "Dana", "relationship": "Mom", "email": "dana@example.com", "phone": "555-123-4567",
                                "notify_email": True, "notify_text": True, "player_ids": [self.ava]})
        shared = self.rule_book(title="Rule book")
        self.store.share_resource(shared["id"], {"audience": "team", "notify": False}, None, "Coach")
        held = self.upload("Lineup card.pdf", PDF)
        jobs = {}
        original = self.store._run_deliveries
        self.store._run_deliveries = lambda message_id, found, collection="messages", attachment=None, email=None: jobs.update(
            {j[0]: j for j in found}, attachment=attachment)
        try:
            self.store.add_message({"audience": "player", "recipient_id": self.ava, "body": "See attached", "notify_family": True,
                                    "attachment_token": held["token"], "attachment_name": "Lineup card.pdf", "resource_ids": [shared["id"]]})
        finally:
            self.store._run_deliveries = original
        email_body = jobs["email"][3]
        self.assertIn("Attached: Lineup card.pdf", email_body)
        self.assertIn("Resources: Rule book", email_body)
        self.assertIn("Sign in to the team app to open them.", email_body)
        self.assertIn("file and resources in the app", jobs["text"][3])
        self.assertNotIn("%PDF", email_body)
        self.assertEqual(jobs["attachment"]["name"], "Lineup card.pdf")
        self.assertEqual(self.store._email_files(jobs["attachment"])[0][1:], ("Lineup card.pdf", "application/pdf"))


class MessageAttachmentHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def raw(self, method: str, path: str, data: bytes | None = None, headers: dict | None = None):
        conn = test_app.HTTPConnection(self.host, self.port, timeout=5)
        sent = dict(headers or {})
        if self.cookie:
            sent["Cookie"] = self.cookie
        if self.csrf and method != "GET":
            sent.setdefault("X-CSRF-Token", self.csrf)
        try:
            conn.request(method, path, body=data, headers=sent)
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def upload(self, name: str, data: bytes) -> tuple[int, dict]:
        status, _h, body = self.raw("POST", "/api/messages/upload", data, {"X-File-Name": quote(name), "Content-Type": "application/octet-stream"})
        return status, json.loads(body or b"{}")

    def test_photo_goes_from_coach_to_player(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        self.call("PUT", f"/api/players/{ava['id']}/login", {"username": "ava", "password": "player-pass"})
        status, held = self.upload("Dugout.png", PNG)
        self.assertEqual(status, 201, held)
        status, sent = self.call("POST", "/api/messages", {"audience": "team", "body": "Pic", "attachment_token": held["token"], "attachment_name": "Dugout.png"})
        self.assertEqual(status, 201, sent)
        status, headers, body = self.raw("GET", f"/api/messages/{sent['id']}/attachment")
        self.assertEqual((status, headers["Content-Type"], body), (200, "image/png", PNG))
        self.assertIn("inline", headers["Content-Disposition"])
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        status, headers, _b = self.raw("GET", f"/api/messages/{sent['id']}/attachment?download=1")
        self.assertIn("attachment", headers["Content-Disposition"])
        # Types we don't accept never reach disk.
        self.assertEqual(self.upload("note.html", b"<script>1</script>")[0], 400)
        self.assertEqual(self.upload("fake.pdf", PNG)[0], 400)
        self.sign_out()
        status, headers, body = self.raw("POST", "/api/messages/upload", PNG, {"X-File-Name": "x.png"})
        self.assertIn(status, (401, 403))
        self.login_player("ava", "player-pass")
        status, headers, body = self.raw("POST", "/api/messages/upload", PNG, {"X-File-Name": "x.png"})
        self.assertEqual(status, 403)
        status, headers, body = self.raw("GET", f"/api/messages/{sent['id']}/attachment")
        self.assertEqual((status, body), (200, PNG))

    def test_bulk_delete_needs_content_access(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        gold = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": gold})
        self.call("PUT", f"/api/players/{ava['id']}/login", {"username": "ava", "password": "player-pass"})
        ids = [self.call("POST", "/api/messages", {"audience": "team", "body": f"Hi {i}"})[1]["id"] for i in range(2)]
        self.sign_out()
        self.login_player("ava", "player-pass")
        self.assertEqual(self.call("POST", "/api/messages/delete", {"ids": ids})[0], 403)
        self.sign_out()
        self.login_coach()
        self.assertEqual(self.call("POST", "/api/messages/delete", {"ids": ids}), (200, {"deleted": 2}))
        self.assertEqual(self.call("POST", "/api/messages/delete", {"ids": "nope"})[0], 400)
        self.assertEqual(self.call("GET", "/api/messages")[1]["messages"], [])


if __name__ == "__main__":
    unittest.main()
