#!/usr/bin/env python3
"""Signing in from the Log In form on the CutNine website (POST /login/website)."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app

PASSWORD = "Coach-Pass-1"
WEBSITE = "https://cutnine.app"


class WebsiteOriginsTests(unittest.TestCase):
    def test_parsing(self) -> None:
        self.assertEqual(app.website_origins(None), {"https://cutnine.app", "https://www.cutnine.app"})
        self.assertEqual(app.website_origins("off"), frozenset())
        self.assertEqual(app.website_origins(""), frozenset())
        self.assertEqual(
            app.website_origins("https://Example.org, http://127.0.0.1:8000  https://bad.example/path ftp://x"),
            {"https://example.org", "http://127.0.0.1:8000"},
        )


class WebsiteLoginTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.ensure_admin_password(PASSWORD)
        self.limiter = app.LoginRateLimiter()
        self.server = app.make_server(self.store, "127.0.0.1", 0, app.SessionManager(), self.limiter)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.host, self.port = self.server.server_address[:2]

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def post(self, form: dict | None = None, origin: str | None = WEBSITE, body: bytes | None = None,
             kind: str = "application/x-www-form-urlencoded"):
        conn = HTTPConnection(self.host, self.port, timeout=5)
        payload = body if body is not None else urlencode(form or {}).encode()
        headers = {"Content-Type": kind}
        if origin is not None:
            headers["Origin"] = origin
        conn.request("POST", app.WEBSITE_LOGIN_PATH, body=payload, headers=headers)
        response = conn.getresponse()
        data = response.read().decode("utf-8", errors="replace")
        result = (response.status, response.getheader("Location"), response.getheader("Set-Cookie"), data)
        conn.close()
        return result

    def session(self, cookie: str) -> dict:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", "/api/session", headers={"Cookie": cookie.split(";", 1)[0]})
        data = json.loads(conn.getresponse().read())
        conn.close()
        return data

    def test_right_password_signs_in_and_moves_on(self) -> None:
        status, location, cookie, page = self.post({"username": app.ADMIN_USERNAME, "password": PASSWORD})
        self.assertEqual(status, 200)
        self.assertIsNone(location)
        self.assertIn("SameSite=Strict", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn('http-equiv="refresh" content="0;url=/"', page)
        self.assertNotIn(PASSWORD, page)
        session = self.session(cookie)
        self.assertTrue(session["authenticated"])
        self.assertEqual(session["role"], "coach")

    def test_player_and_staff_logins_work_too(self) -> None:
        team = self.store.list_teams()[0]["id"]
        ava = self.store.add_player({"name": "Ava Lopez", "position": "Pitcher", "team_id": team})["id"]
        self.store.set_player_login(ava, "ava1", "ava-pass-1")
        staff = self.store.add_staff({"name": "Kim Lee", "role": "Coach", "access_level": "Full", "contact": "kim@example.com"})
        self.store.set_staff_password(staff["id"], "staff-pass-1")
        for username, password, role in (("ava1", "ava-pass-1", "player"), ("Kim Lee", "staff-pass-1", "staff")):
            with self.subTest(username=username):
                status, _loc, cookie, _page = self.post({"username": username, "password": password})
                self.assertEqual(status, 200)
                self.assertEqual(self.session(cookie)["role"], role)

    def test_wrong_password_goes_to_the_organizations_page(self) -> None:
        status, location, cookie, _page = self.post({"username": app.ADMIN_USERNAME, "password": "nope"})
        self.assertEqual((status, location, cookie), (303, "/?website_signin=failed", None))

    def test_only_the_website_may_post(self) -> None:
        for origin in (None, "https://evil.example", "https://foothill.cutnine.app", "null", "http://cutnine.app"):
            with self.subTest(origin=origin):
                status, location, cookie, _page = self.post({"username": app.ADMIN_USERNAME, "password": PASSWORD}, origin=origin)
                self.assertEqual((status, location, cookie), (303, "/?website_signin=unavailable", None))
        status, _loc, _cookie, _page = self.post({"username": app.ADMIN_USERNAME, "password": PASSWORD}, origin="https://www.cutnine.app")
        self.assertEqual(status, 200)

    def test_turned_off(self) -> None:
        with mock.patch.object(app, "WEBSITE_ORIGINS", frozenset()):
            status, location, cookie, _page = self.post({"username": app.ADMIN_USERNAME, "password": PASSWORD})
        self.assertEqual((status, location, cookie), (303, "/?website_signin=unavailable", None))

    def test_bad_requests_are_refused(self) -> None:
        cases = [
            dict(body=json.dumps({"username": "coach", "password": PASSWORD}).encode(), kind="application/json"),
            dict(body=b"x" * 5000),
            dict(body=b""),
            dict(body=b"username=%ff%fe&password=x"),
        ]
        for case in cases:
            with self.subTest(case=case.get("kind", "") + str(len(case["body"]))):
                status, location, cookie, _page = self.post(**case)
                self.assertEqual(status, 303)
                self.assertIsNone(cookie)
                self.assertTrue(location.startswith("/?website_signin="))

    def test_shares_the_sign_in_lockout(self) -> None:
        for _ in range(30):
            status, location, *_ = self.post({"username": app.ADMIN_USERNAME, "password": "nope"})
            if location == "/?website_signin=blocked":
                break
        self.assertEqual(location, "/?website_signin=blocked")
        status, location, cookie, _page = self.post({"username": app.ADMIN_USERNAME, "password": PASSWORD})
        self.assertEqual((status, location, cookie), (303, "/?website_signin=blocked", None))

    def test_refused_form_never_leaks_into_the_next_request(self) -> None:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request("POST", app.WEBSITE_LOGIN_PATH, body=urlencode({"username": "coach", "password": "Secret-99"}),
                     headers={"Content-Type": "application/x-www-form-urlencoded", "Origin": "https://evil.example"})
        response = conn.getresponse()
        response.read()
        self.assertEqual(response.status, 303)
        self.assertEqual(response.getheader("Connection"), "close")
        conn.request("GET", "/?website_signin=unavailable")
        follow = conn.getresponse()
        page = follow.read().decode("utf-8", errors="replace")
        conn.close()
        self.assertEqual(follow.status, 200)
        self.assertNotIn("Secret-99", page)

    def test_needs_no_security_token_but_reaches_nothing_else(self) -> None:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request("POST", "/login/other", body=b"", headers={"Origin": WEBSITE})
        self.assertNotEqual(conn.getresponse().status, 200)
        conn.close()


class OrganizationPageMessageTests(unittest.TestCase):
    def test_sign_in_page_explains_each_reason(self) -> None:
        script = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        for reason in ("failed", "blocked", "unavailable"):
            self.assertRegex(script, rf"\b{reason}: \"")
        self.assertIn('params.get("website_signin")', script)


if __name__ == "__main__":
    unittest.main()
