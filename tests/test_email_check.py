#!/usr/bin/env python3
"""Tests for catching bad email addresses and recording refused ones."""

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
import email_check
import test_app
import test_parents


class RefusingNotifier(test_parents.FakeNotifier):
    """Accepts the message but refuses the addresses in `refuse`, the way an
    SMTP server reports some bad recipients without failing the whole send."""

    def __init__(self) -> None:
        super().__init__()
        self.refuse: set[str] = set()

    def send_email(self, to, subject, body, html_body="", images=(), cc=(), bcc=(), message_id="", reply_to=""):
        super().send_email(to, subject, body, html_body, images, cc, bcc, message_id, reply_to)
        return [a for a in (to, *cc, *bcc) if a in self.refuse]


class SuggestionTests(unittest.TestCase):
    def test_common_misspellings_get_a_suggestion(self) -> None:
        for typed, meant in (
            ("gmial.com", "gmail.com"), ("gmail.con", "gmail.com"), ("yahooo.com", "yahoo.com"),
            ("hotmial.com", "hotmail.com"), ("outlook.co", "outlook.com"), ("iclod.com", "icloud.com"),
            ("comcast.nte", "comcast.net"), ("Gmail.Com", ""),
        ):
            self.assertEqual(email_check.suggest_domain(typed), meant, typed)

    def test_real_domains_are_left_alone(self) -> None:
        for domain in ("gmail.com", "me.com", "mac.com", "wolf359.ai", "harrop.org", "mi.com", "email.com", "love.com"):
            self.assertEqual(email_check.suggest_domain(domain), "", domain)

    def test_check_address_reasons(self) -> None:
        with mock.patch.object(email_check, "mail_domain_status", side_effect=lambda d: {"nomail.test": "none"}.get(d, "ok")):
            self.assertEqual(email_check.check_address("ana@gmail.com")["ok"], True)
            typo = email_check.check_address("ana@gmial.com")
            self.assertEqual((typo["ok"], typo["suggestion"]), (False, "ana@gmail.com"))
            dead = email_check.check_address("ana@nomail.test")
            self.assertEqual((dead["ok"], dead["reason"]), (False, "nomail.test can't receive email"))
            self.assertFalse(email_check.check_address("ana@")["ok"])
            results = email_check.check_addresses(["a@gmail.com", "A@gmail.com", "", "b@gmial.com"])
            self.assertEqual([r["email"] for r in results], ["a@gmail.com", "b@gmial.com"])

    def test_unknown_dns_never_flags(self) -> None:
        with mock.patch.object(email_check, "_lookup", return_value="unknown"):
            email_check._cache.clear()
            self.assertTrue(email_check.check_address("ana@club-domain.test")["ok"])

    def test_payload_limits(self) -> None:
        with self.assertRaises(ValueError):
            app.check_email_payload({"emails": "a@b.com"})
        with self.assertRaises(ValueError):
            app.check_email_payload({"emails": ["a@b.com"] * (app.MAX_EMAIL_CHECKS + 1)})


class CheckEndpointTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    sign_out = test_app.HttpTests.sign_out

    def test_signed_in_users_can_check(self) -> None:
        with mock.patch.object(email_check, "mail_domain_status", return_value="ok"):
            status, out = self.call("POST", "/api/email/check", {"emails": ["dad@gmial.com", "mom@gmail.com"]})
        self.assertEqual(status, 200, out)
        self.assertEqual([(r["email"], r["ok"]) for r in out["results"]], [("dad@gmial.com", False), ("mom@gmail.com", True)])
        self.sign_out()
        status, _ = self.call("POST", "/api/email/check", {"emails": ["dad@gmial.com"]})
        self.assertIn(status, (401, 403))


class RefusedAddressTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    sign_out = test_app.HttpTests.sign_out

    def test_refused_copy_and_family_address_are_recorded(self) -> None:
        fake = RefusingNotifier()
        fake.refuse = {"bad-copy@example.com"}
        self.store.notifier = fake
        self.store.notify_async = False
        _s, tryout = self.call("POST", "/api/tryouts", {"name": "Fall tryouts"})
        tid = tryout["id"]
        self.call("POST", f"/api/tryouts/{tid}/entries", {"name": "Rae Lopez", "email": "ana@example.com"})
        entry = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]
        status, _ = self.call("POST", f"/api/tryouts/{tid}/offers", {
            "kind": "message", "entry_ids": [entry["id"]], "message": "Hi {player}", "channels": ["email"],
            "cc": ["coach@example.com"], "bcc": ["bad-copy@example.com"],
        })
        self.assertEqual(status, 200)
        entry = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]
        rows = entry["history"][-1]["deliveries"]
        self.assertEqual([(r["to"], r["status"], r.get("copy")) for r in rows], [
            ("ana@example.com", "sent", None), ("bad-copy@example.com", "failed", "bcc"),
        ])
        self.assertEqual((entry["delivery"]["sent"], entry["delivery"]["failed"]), (1, 1))

        fake.refuse = {"ana@example.com"}
        self.call("POST", f"/api/tryouts/{tid}/offers", {"kind": "message", "entry_ids": [entry["id"]], "message": "Again", "channels": ["email"]})
        entry = self.call("GET", f"/api/tryouts/{tid}")[1]["entries"][0]
        row = entry["history"][-1]["deliveries"][0]
        self.assertEqual((row["status"], row["error"]), ("failed", app.REFUSED_TEXT))


class MessageProblemTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = RefusingNotifier()
        self.store.notify_async = False
        self.gold = self.store.list_teams()[0]["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_failed_addresses_are_listed_on_the_message(self) -> None:
        self.store.add_contact({"name": "Dana", "email": "dana@example.com", "notify_email": True, "player_ids": [self.ava]})
        self.store.add_contact({"name": "Chris", "email": "bounce@example.com", "notify_email": True, "player_ids": [self.ava]})
        self.store.add_contact({"name": "Kim", "email": "refused@example.com", "notify_email": True, "player_ids": [self.ava]})
        self.store.notifier.fail_for.add("bounce@example.com")
        self.store.notifier.refuse = {"refused@example.com"}
        msg = self.store.add_message({"audience": "team", "body": "Game at 9", "notify_family": True}, None, "Coach")
        stored = next(m for m in self.store.list_messages() if m["id"] == msg["id"])
        delivery = stored["delivery"]
        self.assertEqual((delivery["sent"], delivery["failed"]), (1, 2))
        self.assertEqual(sorted(p["to"] for p in delivery["problems"]), ["bounce@example.com", "refused@example.com"])
        self.assertNotIn("delivery", self.store.messages_for_player(self.ava)[0])


if __name__ == "__main__":
    unittest.main()
