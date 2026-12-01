#!/usr/bin/env python3
"""Tests for resetting a forgotten password with an emailed or texted code."""

from __future__ import annotations

import re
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
from test_parents import FakeNotifier


def last_code(notifier: FakeNotifier) -> str:
    for channel, _to, body in reversed(notifier.sent):
        if channel == "text":
            return re.search(r"\b(\d{6})\b", body).group(1)
    raise AssertionError("no code was texted")


class ResetCodeTests(unittest.TestCase):
    def test_code_works_once_and_expires_after_wrong_tries(self) -> None:
        resets = app.PasswordResets(resend=0)
        code = resets.issue("player:1")
        self.assertRegex(code, r"^\d{6}$")
        self.assertFalse(resets.check("player:2", code))
        self.assertTrue(resets.check("player:1", f" {code[:3]} {code[3:]} "))
        self.assertFalse(resets.check("player:1", code))
        code = resets.issue("player:1")
        for _ in range(app.RESET_MAX_ATTEMPTS):
            self.assertFalse(resets.check("player:1", "000000" if code != "000000" else "111111"))
        self.assertFalse(resets.check("player:1", code))

    def test_expired_code_and_throttles(self) -> None:
        resets = app.PasswordResets(ttl=-1, per_account=2, per_client=2)
        code = resets.issue("staff:1")
        self.assertFalse(resets.check("staff:1", code))
        self.assertIsNone(resets.issue("staff:1"), "a second code within a minute is refused")
        self.assertTrue(resets.client_allowed("1.2.3.4"))
        self.assertTrue(resets.client_allowed("1.2.3.4"))
        self.assertFalse(resets.client_allowed("1.2.3.4"))
        self.assertTrue(resets.client_allowed("5.6.7.8"))


class ForgotPasswordStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.store.resets = app.PasswordResets(resend=0)
        gold = self.store.list_teams()[0]["id"]
        self.ava = self.store.add_player({"name": "Ava Lopez", "position": "Pitcher", "team_id": gold})["id"]
        self.store.set_player_login(self.ava, "ava1", "old-pass")
        self.mom = self.store.add_contact(
            {"kind": "family", "name": "Dana Lopez", "email": "dana@example.com", "phone": "555-123-4567", "player_ids": [self.ava]}
        )["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_player_code_goes_to_family_and_resets(self) -> None:
        self.store.request_password_reset("AVA1")
        sent = {(c, to) for c, to, _ in self.store.notifier.sent}
        self.assertEqual(sent, {("email", "dana@example.com"), ("text", "+15551234567")})
        code = last_code(self.store.notifier)
        with self.assertRaises(ValueError):
            self.store.reset_password("ava1", code, "abc")
        with self.assertRaises(app.ResetCodeError):
            self.store.reset_password("ava1", "000000" if code != "000000" else "111111", "new-pass")
        out = self.store.reset_password("ava1", code, "new-pass")
        self.assertEqual((out["kind"], out["id"]), ("player", self.ava))
        self.assertEqual(self.store.find_player_by_login("ava1", "new-pass"), self.ava)
        self.assertIsNone(self.store.find_player_by_login("ava1", "old-pass"))
        with self.assertRaises(app.ResetCodeError):
            self.store.reset_password("ava1", code, "again-pass")

    def test_parent_and_staff_get_their_own_code(self) -> None:
        self.store.set_contact_login(self.mom, "dana", "mom-pass")
        self.store.notifier.sent.clear()
        self.store.request_password_reset("dana")
        self.assertEqual({to for _c, to, _ in self.store.notifier.sent}, {"dana@example.com", "+15551234567"})
        self.store.reset_password("dana", last_code(self.store.notifier), "mom-new")
        self.assertEqual(self.store.find_parent_by_login("dana", "mom-new")["id"], self.mom)

        staff = self.store.add_staff({"name": "Kim Lee", "role": "Coach", "access_level": "Full", "contact": "kim@example.com"})
        self.store.set_staff_password(staff["id"], "staff-pass")
        bodies = []
        with mock.patch.object(self.store, "send_branded_email", side_effect=lambda to, subject, body: bodies.append((to, body))):
            self.store.request_password_reset("Kim Lee")
        self.assertEqual(bodies[0][0], "kim@example.com")
        code = re.search(r"\b(\d{6})\b", bodies[0][1]).group(1)
        self.store.reset_password("kim lee", code, "staff-new")
        self.assertTrue(self.store.find_staff_by_credentials("Kim Lee", "staff-new"))

    def test_unknown_coach_and_unreachable_accounts_send_nothing(self) -> None:
        for name in ("nobody", app.ADMIN_USERNAME, ""):
            self.store.request_password_reset(name)
        self.assertEqual(self.store.notifier.sent, [])
        bo = self.store.add_player({"name": "Bo", "position": "Catcher"})["id"]
        self.store.set_player_login(bo, "bo1", "bo-pass")
        self.store.request_password_reset("bo1")
        self.assertEqual(self.store.notifier.sent, [])
        self.assertIn("no email or phone", self.store.support.recent("activity")[0]["action"])
        with self.assertRaises(app.ResetCodeError):
            self.store.reset_password("nobody", "123456", "whatever")

    def test_nothing_sent_without_email_or_texting(self) -> None:
        self.store.notifier.email_ready = False
        self.store.notifier.text_ready = False
        self.assertFalse(self.store.password_reset_available())
        self.store.request_password_reset("ava1")
        self.assertEqual(self.store.notifier.sent, [])


class ForgotPasswordHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    sign_out = test_app.HttpTests.sign_out

    def test_reset_over_http_signs_old_sessions_out(self) -> None:
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        self.call("PUT", f"/api/players/{ava['id']}/login", {"username": "ava1", "password": "old-pass"})
        self.call("POST", "/api/contacts", {"kind": "family", "name": "Dana", "phone": "555-123-4567", "player_ids": [ava["id"]]})
        self.sign_out()
        status, session = self.call("GET", "/api/session")
        self.assertEqual((status, session["password_reset"]), (200, True))

        self.login_player("ava1", "old-pass")
        old_cookie, old_csrf = self.cookie, self.csrf
        self.cookie = self.csrf = None
        for name in ("ava1", "nobody"):
            status, out = self.call("POST", "/api/password/forgot", {"username": name})
            self.assertEqual((status, out), (200, {"ok": True}))
        status, error = self.call("POST", "/api/password/reset", {"username": "ava1", "code": "12", "password": "new-pass"})
        self.assertEqual(status, 400)
        status, out = self.call(
            "POST", "/api/password/reset", {"username": "ava1", "code": last_code(self.store.notifier), "password": "new-pass"}
        )
        self.assertEqual((status, out["username"]), (200, "ava1"), out)
        self.cookie, self.csrf = old_cookie, old_csrf
        status, session = self.call("GET", "/api/session")
        self.assertFalse(session["authenticated"])
        self.cookie = self.csrf = None
        status, _ = self.login_player("ava1", "new-pass")
        self.assertEqual(status, 200)

    def test_requests_are_throttled(self) -> None:
        self.sign_out()
        self.store.resets = app.PasswordResets(per_client=2)
        for expected in (200, 200, 429):
            status, _ = self.call("POST", "/api/password/forgot", {"username": "x"})
            self.assertEqual(status, expected)
        for _ in range(app.LOGIN_MAX_FAILURES):
            self.call("POST", "/api/password/reset", {"username": "x", "code": "123456", "password": "new-pass"})
        status, _ = self.call("POST", "/api/password/reset", {"username": "x", "code": "123456", "password": "new-pass"})
        self.assertEqual(status, 429)


if __name__ == "__main__":
    unittest.main()
