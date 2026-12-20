#!/usr/bin/env python3
"""Two-step sign-in: authenticator codes, recovery codes, emailed codes,
remembered devices, who must use it, and the sign-in flow over HTTP."""

from __future__ import annotations

import base64
import json
import re
import sys
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import two_step
from test_parents import FakeNotifier

PASSWORD = "Coach-Pass-1"


def now_step() -> int:
    return int(time.time() // two_step.STEP_SECONDS)


def code_for(secret: str, ahead: int = 0) -> str:
    return two_step.code_at(secret, now_step() + ahead)


class CodeTests(unittest.TestCase):
    def test_rfc_6238_value_and_drift(self) -> None:
        secret = base64.b32encode(b"12345678901234567890").decode()
        self.assertEqual(two_step.code_at(secret, 1), "287082")
        self.assertEqual(two_step.check_code(secret, "287 082", now=59), 1)
        self.assertEqual(two_step.check_code(secret, "287082", now=59 + 30), 1, "one step late is fine")
        self.assertEqual(two_step.check_code(secret, "287082", now=59 + 90), 0, "three steps late is not")
        self.assertEqual(two_step.check_code(secret, "287082", last_step=1, now=59), 0, "a used code can't be used again")
        self.assertEqual(two_step.check_code(secret, "28708", now=59), 0)
        self.assertEqual(two_step.check_code(secret, None, now=59), 0)

    def test_secret_link_and_recovery_codes(self) -> None:
        secret = two_step.new_secret()
        self.assertRegex(secret, r"^[A-Z2-7]{32}$")
        self.assertEqual(two_step.spaced(secret).replace(" ", ""), secret)
        uri = two_step.otpauth_uri(secret, "coach", "Alpha & Co")
        self.assertTrue(uri.startswith("otpauth://totp/Alpha%20%26%20Co%3Acoach?secret="))
        self.assertIn("issuer=Alpha%20%26%20Co", uri)
        codes = two_step.new_recovery_codes()
        self.assertEqual(len(codes), 10)
        self.assertEqual(len(set(codes)), 10)
        for code in codes:
            self.assertRegex(code, r"^[a-z2-9]{5}-[a-z2-9]{5}$")
            self.assertTrue(two_step.looks_like_recovery(code.upper()))
        self.assertEqual(two_step.recovery_digest("ABCDE-fghjk"), two_step.recovery_digest("abcde fghjk"))

    def test_device_token(self) -> None:
        key = b"k" * 32
        token = two_step.device_token(key, "coach", "m1", int(time.time()) + 60)
        self.assertTrue(two_step.device_ok(key, "coach", "m1", token))
        self.assertFalse(two_step.device_ok(key, "coach", "m2", token), "a changed marker ends it")
        self.assertFalse(two_step.device_ok(key, "staff:x", "m1", token))
        self.assertFalse(two_step.device_ok(b"j" * 32, "coach", "m1", token))
        self.assertFalse(two_step.device_ok(key, "coach", "m1", two_step.device_token(key, "coach", "m1", int(time.time()) - 1)))
        self.assertFalse(two_step.device_ok(key, "coach", "m1", "junk"))


class TwoStepStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data.json"
        self.store = app.Store(self.path)
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.store.ensure_admin_password(PASSWORD)
        self.staff = self.store.add_staff({"name": "Kim Lee", "role": "Coach", "access_level": "Full", "contact": "kim@example.com"})["id"]
        self.store.set_staff_password(self.staff, "staff-pass")
        self.admin = self.store.add_staff({"name": "Pat Admin", "role": "Director", "access_level": "Full", "site_admin": True}, by_site_admin=True)["id"]
        self.store.set_staff_password(self.admin, "admin-pass")
        team = self.store.list_teams()[0]["id"]
        self.ava = self.store.add_player({"name": "Ava Lopez", "position": "Pitcher", "team_id": team})["id"]
        self.store.set_player_login(self.ava, "ava1", "ava-pass")
        self.mom = self.store.add_contact({"kind": "family", "name": "Dana Lopez", "email": "dana@example.com", "player_ids": [self.ava]})["id"]
        self.store.set_contact_login(self.mom, "dana", "mom-pass")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def turn_on(self, account: str) -> tuple[str, list[str]]:
        secret = two_step.new_secret()
        return secret, self.store.enable_two_step(account, secret, code_for(secret))

    def test_policy_defaults_to_none_and_decides_who_must(self) -> None:
        self.assertEqual(self.store.two_step_policy(), "none")
        staff, admin = f"staff:{self.staff}", f"staff:{self.admin}"
        for account in ("coach", staff, admin, f"player:{self.ava}", f"parent:{self.mom}"):
            self.assertEqual(self.store.two_step_needed(account), "")
        self.store.set_two_step_policy("admins")
        self.assertEqual([self.store.two_step_needed(a) for a in ("coach", staff, admin, f"parent:{self.mom}")], ["setup", "", "setup", ""])
        self.store.set_two_step_policy("staff")
        self.assertEqual([self.store.two_step_needed(a) for a in ("coach", staff, admin, f"player:{self.ava}")], ["setup", "setup", "setup", ""])
        with self.assertRaises(ValueError):
            self.store.set_two_step_policy("everyone")
        self.assertEqual(app.Store(self.path).two_step_policy(), "staff", "the setting is saved")

    def test_turn_on_then_codes_recovery_and_replay(self) -> None:
        account = f"staff:{self.staff}"
        secret = two_step.new_secret()
        with self.assertRaises(app.TwoStepCodeError):
            self.store.enable_two_step(account, secret, "000000" if code_for(secret) != "000000" else "111111")
        codes = self.store.enable_two_step(account, secret, code_for(secret))
        self.assertEqual(self.store.two_step_needed(account), "code")
        self.assertEqual(self.store.verify_two_step(account, code_for(secret)), "", "the code used to turn it on is spent")
        self.assertEqual(self.store.verify_two_step(account, code_for(secret, 1)), "app")
        self.assertEqual(self.store.verify_two_step(account, code_for(secret, 1)), "", "and so is each one after")
        self.assertEqual(self.store.verify_two_step(account, codes[0].upper()), "recovery")
        self.assertEqual(self.store.verify_two_step(account, codes[0]), "", "a recovery code works once")
        self.assertEqual(self.store.two_step_status(account)["recovery_left"], 9)
        saved = json.loads(self.path.read_text())
        record = saved["auth"]["two_step"][account]
        self.assertNotIn(codes[1], json.dumps(saved), "recovery codes are only stored hashed")
        self.assertEqual(record["secret"], secret)
        self.assertNotIn("two_step", json.dumps([m for m in saved["staff"]]))
        listed = json.dumps([self.store.list_staff(), self.store.list_contacts(None), self.store.list_players()])
        self.assertNotIn(secret, listed)

    def test_new_recovery_codes_and_turning_off(self) -> None:
        account = f"parent:{self.mom}"
        secret, old = self.turn_on(account)
        with self.assertRaises(app.TwoStepCodeError):
            self.store.new_two_step_recovery(account, "123")
        new = self.store.new_two_step_recovery(account, code_for(secret, 1))
        self.assertEqual(self.store.verify_two_step(account, old[1]), "")
        self.assertEqual(self.store.verify_two_step(account, new[1]), "recovery")
        self.store.turn_off_two_step(account, new[2])
        self.assertEqual(self.store.two_step_needed(account), "")

    def test_required_logins_cant_turn_it_off(self) -> None:
        account = f"staff:{self.admin}"
        secret, _codes = self.turn_on(account)
        self.store.set_two_step_policy("admins")
        with self.assertRaises(PermissionError):
            self.store.turn_off_two_step(account, code_for(secret, 1))

    def test_remembered_devices_end_on_password_change_and_forget(self) -> None:
        account = f"staff:{self.staff}"
        self.turn_on(account)
        name, token, seconds = self.store.remember_device(account)
        self.assertEqual(seconds, 30 * 24 * 3600)
        self.assertEqual(name, two_step.device_cookie_name(account))
        self.assertTrue(self.store.device_remembered(account, token))
        self.assertTrue(app.Store(self.path).device_remembered(account, token), "survives a restart")
        self.assertFalse(self.store.device_remembered(f"staff:{self.admin}", token))
        self.store.set_staff_password(self.staff, "changed-pass")
        self.assertFalse(self.store.device_remembered(account, token))
        token = self.store.remember_device(account)[1]
        self.store.forget_two_step_devices(account)
        self.assertFalse(self.store.device_remembered(account, token))

    def test_email_codes_go_to_the_login_s_own_address(self) -> None:
        account = f"staff:{self.staff}"
        self.turn_on(account)
        self.assertEqual(self.store.send_two_step_email(account), ["k•••@example.com"])
        to, body, _reply = self.store.notifier.bodies[-1]
        self.assertEqual(to, "kim@example.com")
        code = re.search(r"\b(\d{6})\b", body).group(1)
        self.assertTrue(self.store.two_step_codes.check(account, code))
        with self.assertRaises(ValueError):
            self.store.send_two_step_email(account)
        self.assertEqual(self.store._two_step_emails_unlocked(f"player:{self.ava}"), ["dana@example.com"])
        self.assertEqual(self.store._two_step_emails_unlocked("coach"), [])
        self.store.notifier.email_ready = False
        self.assertFalse(self.store.two_step_status(account)["email_backup"])

    def test_admin_reset_overview_and_removed_logins(self) -> None:
        for account in (f"staff:{self.staff}", f"parent:{self.mom}", f"player:{self.ava}", "coach"):
            self.turn_on(account)
        overview = self.store.two_step_overview()
        self.assertEqual(overview["policy"], "none")
        self.assertEqual(overview["turned_on"], 4)
        rows = {row["account"]: row for row in overview["people"]}
        self.assertEqual(set(rows), {"coach", f"staff:{self.staff}", f"staff:{self.admin}", f"parent:{self.mom}", f"player:{self.ava}"})
        self.assertTrue(rows["coach"]["on"])
        self.assertFalse(rows[f"staff:{self.admin}"]["on"])
        self.assertNotIn("secret", json.dumps(overview))
        with self.assertRaises(PermissionError):
            self.store.reset_two_step("coach")
        with self.assertRaises(ValueError):
            self.store.reset_two_step("nobody")
        self.store.reset_two_step(f"staff:{self.staff}", "Coach", "coach")
        self.assertEqual(self.store.two_step_needed(f"staff:{self.staff}"), "")
        with self.assertRaises(KeyError):
            self.store.reset_two_step(f"staff:{self.staff}")
        self.assertEqual(self.store.support.recent("activity")[0]["action"], "Reset two-step sign-in")
        self.store.clear_contact_login(self.mom)
        self.store.clear_player_login(self.ava)
        self.assertEqual(self.store.two_step_needed(f"parent:{self.mom}"), "")
        self.assertEqual(self.store.two_step_needed(f"player:{self.ava}"), "")
        self.store.require_new_admin_password()
        self.assertEqual(self.store.two_step_needed("coach"), "", "the host's Reset coach password turns it off too")


class Client:
    """A browser stand-in that keeps cookies."""

    def __init__(self, host: str, port: int, agent: str = "test-browser") -> None:
        self.host, self.port, self.agent = host, port, agent
        self.cookies: dict[str, str] = {}
        self.csrf = ""

    def call(self, method: str, path: str, body: object = None, form: dict | None = None, origin: str = "") -> tuple[int, dict | str, list[str]]:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        headers = {"User-Agent": self.agent}
        if self.cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        data = None
        if form is not None:
            data = urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if origin:
            headers["Origin"] = origin
        if self.csrf and method != "GET":
            headers["X-CSRF-Token"] = self.csrf
        conn.request(method, path, body=data, headers=headers)
        response = conn.getresponse()
        raw = response.read().decode("utf-8", errors="replace")
        set_cookies = response.msg.get_all("Set-Cookie") or []
        conn.close()
        for line in set_cookies:
            name, _, rest = line.partition("=")
            value = rest.split(";", 1)[0]
            if "Max-Age=0" in line or not value:
                self.cookies.pop(name, None)
            else:
                self.cookies[name] = value
        try:
            payload: dict | str = json.loads(raw)
        except ValueError:
            payload = raw
        if isinstance(payload, dict) and payload.get("csrf"):
            self.csrf = payload["csrf"]
        return response.status, payload, set_cookies


class TwoStepHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notifier = FakeNotifier()
        self.store.notify_async = False
        self.store.ensure_admin_password(PASSWORD)
        self.staff = self.store.add_staff({"name": "Kim Lee", "username": "kim", "password": "staff-pass", "role": "Coach", "access_level": "Full", "contact": "kim@example.com"})["id"]
        self.limiter = app.LoginRateLimiter()
        self.server = app.make_server(self.store, "127.0.0.1", 0, app.SessionManager(), self.limiter)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.host, self.port = self.server.server_address[:2]

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def client(self, agent: str = "test-browser") -> Client:
        return Client(self.host, self.port, agent)

    def secret(self, account: str) -> str:
        return self.store.data["auth"]["two_step"][account]["secret"]

    def test_no_second_step_when_not_used(self) -> None:
        browser = self.client()
        status, payload, _ = browser.call("POST", "/api/login", {"username": "coach", "password": PASSWORD})
        self.assertEqual(status, 200)
        self.assertTrue(payload["authenticated"])

    def test_required_setup_during_sign_in(self) -> None:
        self.store.set_two_step_policy("staff")
        browser = self.client()
        status, payload, _ = browser.call("POST", "/api/login", {"username": "kim", "password": "staff-pass"})
        self.assertEqual(status, 200)
        self.assertFalse(payload["authenticated"])
        step = payload["two_step"]
        self.assertEqual(step["mode"], "setup")
        self.assertEqual(step["login"], "kim")
        self.assertTrue(step["qr"])
        self.assertIn(app.TWO_STEP_COOKIE, browser.cookies)
        self.assertNotIn(app.SESSION_COOKIE, browser.cookies)
        status, _payload, _ = browser.call("GET", "/api/players")
        self.assertEqual(status, 401, "nothing opens before the second step")
        status, payload, _ = browser.call("GET", "/api/session")
        self.assertEqual(payload["two_step"]["key"], step["key"], "a reload shows the same key")
        secret = step["key"].replace(" ", "")
        status, payload, _ = browser.call("POST", "/api/login/two-step", {"code": "12"})
        self.assertEqual(status, 400)
        status, payload, _ = browser.call("POST", "/api/login/two-step", {"code": code_for(secret)})
        self.assertEqual(status, 200)
        self.assertTrue(payload["authenticated"])
        self.assertEqual(len(payload["recovery_codes"]), 10)
        self.assertNotIn(app.TWO_STEP_COOKIE, browser.cookies)
        status, _payload, _ = browser.call("GET", "/api/players")
        self.assertEqual(status, 200)
        self.assertEqual(self.store.two_step_needed(f"staff:{self.staff}"), "code")

    def test_code_step_wrong_codes_email_and_remember(self) -> None:
        account = f"staff:{self.staff}"
        secret = two_step.new_secret()
        recovery = self.store.enable_two_step(account, secret, code_for(secret))
        browser = self.client()
        _s, payload, _ = browser.call("POST", "/api/login", {"username": "kim", "password": "staff-pass"})
        self.assertEqual(payload["two_step"], {"mode": "code", "remember_days": 30, "email": True})
        for _ in range(app.TWO_STEP_MAX_TRIES - 1):
            status, payload, _ = browser.call("POST", "/api/login/two-step", {"code": "000000"})
            self.assertEqual((status, payload.get("restart")), (400, None))
        status, payload, _ = browser.call("POST", "/api/login/two-step", {"code": "000000"})
        self.assertTrue(payload["restart"], "too many wrong codes starts sign-in over")
        status, payload, _ = browser.call("POST", "/api/login/two-step", {"code": code_for(secret, 1)})
        self.assertEqual(status, 400)
        self.assertTrue(payload["restart"])

        browser.call("POST", "/api/login", {"username": "kim", "password": "staff-pass"})
        status, payload, _ = browser.call("POST", "/api/login/two-step/email", {})
        self.assertEqual(payload["sent_to"], ["k•••@example.com"])
        emailed = re.search(r"\b(\d{6})\b", self.store.notifier.bodies[-1][1]).group(1)
        status, payload, cookies = browser.call("POST", "/api/login/two-step", {"code": emailed, "remember": True})
        self.assertEqual(status, 200)
        self.assertTrue(payload["authenticated"])
        device = two_step.device_cookie_name(account)
        self.assertIn(device, browser.cookies)
        self.assertTrue(any(c.startswith(device) and "Max-Age=2592000" in c and "HttpOnly" in c for c in cookies))

        browser.call("POST", "/api/logout")
        status, payload, _ = browser.call("POST", "/api/login", {"username": "kim", "password": "staff-pass"})
        self.assertTrue(payload["authenticated"], "a remembered device skips the code")

        other = self.client("other-browser")
        _s, payload, _ = other.call("POST", "/api/login", {"username": "kim", "password": "staff-pass"})
        self.assertFalse(payload["authenticated"])
        status, payload, _ = other.call("POST", "/api/login/two-step", {"code": recovery[0]})
        self.assertTrue(payload["authenticated"])
        self.assertEqual(payload["recovery_left"], 9)

    def test_sign_in_cookie_belongs_to_one_browser(self) -> None:
        account = f"staff:{self.staff}"
        secret = two_step.new_secret()
        self.store.enable_two_step(account, secret, code_for(secret))
        browser = self.client()
        browser.call("POST", "/api/login", {"username": "kim", "password": "staff-pass"})
        thief = self.client("someone-else")
        thief.cookies = dict(browser.cookies)
        status, payload, _ = thief.call("POST", "/api/login/two-step", {"code": code_for(secret, 1)})
        self.assertEqual(status, 400)
        self.assertTrue(payload["restart"])

    def test_one_time_coach_password_skips_the_second_step(self) -> None:
        self.store.set_two_step_policy("staff")
        self.store.require_new_admin_password()
        one_time = self.store.ensure_admin_password(None)
        browser = self.client()
        _s, payload, _ = browser.call("POST", "/api/login", {"username": "coach", "password": one_time})
        self.assertTrue(payload["authenticated"])
        self.assertTrue(payload["password_setup"])
        self.assertNotIn("two_step_due", payload)
        _s, payload, _ = browser.call("POST", "/api/password/setup", {"password": "Brand-New-Pass-9"})
        self.assertTrue(payload["two_step_due"], "the app then asks the coach to set it up")

    def test_signed_in_before_it_was_required(self) -> None:
        browser = self.client()
        browser.call("POST", "/api/login", {"username": "kim", "password": "staff-pass"})
        _s, payload, _ = browser.call("GET", "/api/session")
        self.assertNotIn("two_step_due", payload)
        self.store.set_two_step_policy("staff")
        _s, payload, _ = browser.call("GET", "/api/session")
        self.assertTrue(payload["authenticated"], "sessions carry on")
        self.assertTrue(payload["two_step_due"])

    def test_website_login_lands_on_the_code_step(self) -> None:
        account = "coach"
        secret = two_step.new_secret()
        self.store.enable_two_step(account, secret, code_for(secret))
        browser = self.client()
        status, page, _ = browser.call("POST", app.WEBSITE_LOGIN_PATH, form={"username": "coach", "password": PASSWORD}, origin="https://cutnine.app")
        self.assertEqual(status, 200)
        self.assertIn("Signing you in", page)
        self.assertIn(app.TWO_STEP_COOKIE, browser.cookies)
        self.assertNotIn(app.SESSION_COOKIE, browser.cookies)
        _s, payload, _ = browser.call("GET", "/api/session")
        self.assertFalse(payload["authenticated"])
        self.assertEqual(payload["two_step"]["mode"], "code")
        _s, payload, _ = browser.call("POST", "/api/login/two-step", {"code": code_for(secret, 1), "remember": True})
        self.assertTrue(payload["authenticated"])
        browser.call("POST", "/api/logout")
        browser.call("POST", app.WEBSITE_LOGIN_PATH, form={"username": "coach", "password": PASSWORD}, origin="https://cutnine.app")
        _s, payload, _ = browser.call("GET", "/api/session")
        self.assertTrue(payload["authenticated"], "back on this address, the remembered device finishes signing in")

    def test_account_turn_on_and_off(self) -> None:
        browser = self.client()
        browser.call("POST", "/api/login", {"username": "kim", "password": "staff-pass"})
        _s, status_view, _ = browser.call("GET", "/api/account/two-step")
        self.assertEqual((status_view["on"], status_view["required"], status_view["email_backup"]), (False, False, True))
        status, payload, _ = browser.call("POST", "/api/account/two-step/confirm", {"code": "123456"})
        self.assertEqual(status, 400, "confirm needs start first")
        _s, start, _ = browser.call("POST", "/api/account/two-step/start", {})
        secret = start["key"].replace(" ", "")
        status, payload, _ = browser.call("POST", "/api/account/two-step/confirm", {"code": "000000" if code_for(secret) != "000000" else "111111"})
        self.assertEqual(status, 400)
        status, payload, _ = browser.call("POST", "/api/account/two-step/confirm", {"code": code_for(secret)})
        self.assertEqual(status, 200)
        self.assertTrue(payload["on"])
        self.assertEqual(len(payload["recovery_codes"]), 10)
        status, _payload, _ = browser.call("POST", "/api/account/two-step/start", {})
        self.assertEqual(status, 400, "already on")
        _s, payload, _ = browser.call("POST", "/api/account/two-step/recovery", {"code": code_for(secret, 1)})
        recovery = payload["recovery_codes"]
        self.assertEqual(len(recovery), 10)
        _s, payload, _ = browser.call("POST", "/api/account/two-step/forget", {})
        self.assertTrue(payload["on"])
        status, payload, _ = browser.call("POST", "/api/account/two-step/off", {"code": "bad"})
        self.assertEqual(status, 400)
        _s, payload, _ = browser.call("POST", "/api/account/two-step/off", {"code": recovery[0]})
        self.assertFalse(payload["on"])
        actions = [entry["action"] for entry in self.store.support.recent("activity")]
        self.assertIn("Turned on two-step sign-in", actions)
        self.assertIn("Turned off two-step sign-in", actions)
        self.assertFalse(any("account two" in action for action in actions))

    def test_security_settings_are_for_site_admins(self) -> None:
        staff = self.client()
        staff.call("POST", "/api/login", {"username": "kim", "password": "staff-pass"})
        status, _p, _ = staff.call("GET", "/api/security")
        self.assertEqual(status, 403)
        status, _p, _ = staff.call("PUT", "/api/security", {"two_step_required": "none"})
        self.assertEqual(status, 403)
        coach = self.client("coach-browser")
        coach.call("POST", "/api/login", {"username": "coach", "password": PASSWORD})
        status, payload, _ = coach.call("PUT", "/api/security", {"two_step_required": "admins"})
        self.assertEqual((status, payload["policy"]), (200, "admins"))
        status, payload, _ = coach.call("PUT", "/api/security", {"two_step_required": "all"})
        self.assertEqual(status, 400)
        account = f"staff:{self.staff}"
        secret = two_step.new_secret()
        self.store.enable_two_step(account, secret, code_for(secret))
        status, payload, _ = coach.call("POST", "/api/security/two-step/reset", {"account": account})
        self.assertEqual(status, 200)
        self.assertFalse(next(r for r in payload["people"] if r["account"] == account)["on"])
        status, _p, _ = staff.call("GET", "/api/players")
        self.assertEqual(status, 401, "a reset signs that login out everywhere")
        status, _p, _ = coach.call("POST", "/api/security/two-step/reset", {"account": "coach"})
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
