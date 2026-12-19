#!/usr/bin/env python3
"""Tests for Site Admin → Support: version, health checks, logs and the bundle."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app


class SupportLogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "support_log.json"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_entries_persist_newest_first(self) -> None:
        log = app.SupportLog(self.path)
        log.error("Email", "Couldn't send\nto x", "trace")
        log.activity("Coach", "coach", "Signed in")
        log.activity("Kyle", "staff", "Changed player", "Ava")
        log.mark("email_sent")
        again = app.SupportLog(self.path)
        self.assertEqual([a["action"] for a in again.recent("activity")], ["Changed player", "Signed in"])
        self.assertEqual(again.recent("activity")[0]["subject"], "Ava")
        self.assertEqual(again.recent("errors")[0]["message"], "Couldn't send to x")
        self.assertTrue(again.last("email_sent"))
        self.assertEqual(len(again.recent("activity", limit=1)), 1)

    def test_old_entries_pruned_and_capped(self) -> None:
        old = (datetime.now(timezone.utc) - timedelta(days=app.SUPPORT_KEEP_DAYS + 1)).isoformat()
        self.path.write_text(json.dumps({"errors": [{"at": old, "area": "x", "message": "old"}], "activity": "bad"}))
        log = app.SupportLog(self.path)
        self.assertEqual(len(log.recent("errors")), 1)
        log.error("Server", "new")
        self.assertEqual([e["message"] for e in log.recent("errors")], ["new"])
        for i in range(app.MAX_SUPPORT_ACTIVITY + 5):
            log.data["activity"].append({"at": app.utc_now(), "who": "c", "role": "coach", "action": str(i)})
        log.activity("Coach", "coach", "last")
        self.assertEqual(len(log.recent("activity")), app.MAX_SUPPORT_ACTIVITY)
        self.assertEqual(log.recent("activity")[0]["action"], "last")

    def test_corrupt_file_starts_empty(self) -> None:
        self.path.write_text("{nope")
        log = app.SupportLog(self.path)
        self.assertEqual((log.recent("errors"), log.recent("activity")), ([], []))


class SupportHelperTests(unittest.TestCase):
    def test_actions(self) -> None:
        pid = "player-" + "a" * 12
        cases = {
            ("PUT", "/api/branding"): "Changed branding",
            ("DELETE", "/api/branding"): "Reset branding to the default",
            ("POST", "/api/branding/logo"): "Uploaded the club logo",
            ("POST", "/api/reports/send"): "Sent progress reports",
            ("POST", "/api/messages"): "Sent a message",
            ("PUT", f"/api/players/{pid}/login"): "Changed a player login",
            ("POST", f"/api/players/{pid}/notes"): "Added player notes",
            ("DELETE", f"/api/events/{pid}"): "Deleted event",
            ("PUT", f"/api/players/{pid}/skills"): "Changed player skills",
            ("POST", "/api/messages/read"): "",
            ("POST", "/api/ai"): "",
            ("POST", f"/api/resources/{pid}/seen"): "",
        }
        for (method, path), label in cases.items():
            self.assertEqual(app.support_action(method, path), label, (method, path))

    def test_redaction(self) -> None:
        text = "Couldn't send to dana.lopez+team@example.co.uk or +1 (555) 123-4567; season 2026 row 18"
        self.assertEqual(
            app.redact_contact_details(text),
            "Couldn't send to [email] or [phone]; season 2026 row 18",
        )

    def test_version_info_shape(self) -> None:
        info = app.app_version_info()
        self.assertEqual(set(info), {"version", "commit", "source", "updated_at"})
        self.assertIn(info["source"], ("git", "launcher", "unknown"))
        self.assertEqual(info["version"], (app.ROOT / "VERSION").read_text(encoding="utf-8").strip())
        self.assertRegex(info["version"], r"^\d+\.\d+\.\d+$")

    def test_human_size(self) -> None:
        self.assertEqual(app.human_size(512), "512 bytes")
        self.assertEqual(app.human_size(2.5 * 1024**2), "2.5 MB")


class FailingNotifier:
    email_ready = True
    text_ready = False

    def __init__(self) -> None:
        self.fail = True

    def send_email(self, to, subject, body, html_body="", images=(), message_id="", reply_to=""):
        if self.fail:
            raise OSError("mailbox full")

    def send_text(self, to, body):
        raise AssertionError("texting is off")


class SupportStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.notify_async = False
        self.store.notifier = FailingNotifier()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def checks(self) -> dict:
        return {c["id"]: c for c in self.store.support_overview()["checks"]}

    def test_overview_checks(self) -> None:
        self.store.seed_demo_if_empty()
        view = self.store.support_overview()
        self.assertEqual(set(view), {"app", "errors_7d", "last_backup", "checks", "errors", "activity"})
        checks = self.checks()
        for key in ("data", "backups", "files", "disk", "email", "text", "gamechanger", "canva", "updates"):
            self.assertIn(checks[key]["status"], ("ok", "warn", "bad", "off"), key)
        self.assertEqual(checks["data"]["status"], "ok")
        self.assertEqual(checks["backups"]["status"], "ok")
        self.assertTrue(view["last_backup"])
        self.assertEqual(checks["text"]["status"], "off")
        self.assertEqual(checks["email"]["detail"], "Set up, nothing sent yet")

    def test_failed_and_working_sends(self) -> None:
        self.store._run_deliveries("msg-1", [("email", "mom@example.com", "Hi", "Body")])
        view = self.store.support_overview()
        self.assertEqual(view["errors_7d"], 1)
        self.assertEqual(view["errors"][0]["area"], "Email")
        self.assertIn("mom@example.com", view["errors"][0]["message"])
        self.assertNotIn("detail", view["errors"][0])
        self.assertEqual(self.checks()["email"]["status"], "warn")
        self.store.notifier.fail = False
        self.store.test_delivery({"channel": "email", "to": "me@example.com"})
        email = self.checks()["email"]
        self.assertEqual((email["status"], email["detail"], email["at_label"]), ("ok", "Set up", "Last sent"))

    def test_calendar_failures_logged(self) -> None:
        team_id = self.store.list_teams()[0]["id"]
        self.store.add_calendar({"url": "https://example.invalid/cal.ics", "team_id": team_id})
        self.store.sync_all_calendars(fetcher=lambda _url: (_ for _ in ()).throw(ValueError("Calendar not found")))
        self.assertEqual(self.store.support.recent("errors")[0]["area"], "GameChanger")
        self.assertEqual(self.checks()["gamechanger"]["status"], "warn")

    def test_bundle_has_no_player_or_contact_details(self) -> None:
        self.store.seed_demo_if_empty()
        names = [p["name"] for p in self.store.data["players"]]
        self.store.support.activity("Maria Lopez", "parent", "Signed in")
        self.store.support.activity("Kyle Wallace", "staff", "Changed player login", names[0])
        self.store._run_deliveries("msg-1", [("email", "mom@example.com", "Hi", "Body")])
        bundle = self.store.support_bundle()
        text = json.dumps(bundle)
        for name in names + ["Maria Lopez", "mom@example.com"]:
            self.assertNotIn(name, text)
        self.assertIn("Kyle Wallace", text)
        self.assertEqual(bundle["activity"][1]["who"], "Parent")
        self.assertEqual(bundle["counts"]["players"], len(names))
        self.assertNotIn("password", json.dumps(bundle["settings"]).lower())
        self.assertEqual(set(bundle), {"generated_at", "app", "checks", "settings", "counts", "errors", "activity"})


class SupportHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    give_player_login = test_app.HttpTests.give_player_login
    sign_out = test_app.HttpTests.sign_out

    def actions(self) -> list[tuple[str, str, str]]:
        return [(a["who"], a["action"], a.get("subject", "")) for a in self.store.support.recent("activity")]

    def test_activity_is_logged(self) -> None:
        self.call("PUT", "/api/branding", {"club_name": "Rockets"})
        self.call("PUT", "/api/branding", {"primary": "nope"})
        self.call("GET", "/api/branding")
        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava Stone", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.call("POST", "/api/logout")
        self.sign_out()
        self._login({"username": "ava7", "password": "wrong"})
        self.assertEqual(self.actions(), [
            ("ava7", "Sign-in failed", ""),
            ("Coach", "Signed out", ""),
            ("Coach", "Changed a player login", "Ava Stone"),
            ("Coach", "Added player", ""),
            ("Coach", "Changed branding", ""),
            ("Coach", "Signed in", ""),
        ])
        self.login_player("ava7", "player-pass")
        self.assertEqual(self.actions()[:2], [("Ava Stone", "Agreed to the Privacy Policy and Terms", ""), ("Ava Stone", "Signed in", "")])

    def test_admin_only_and_bundle_download(self) -> None:
        status, view = self.call("GET", "/api/support")
        self.assertEqual(status, 200)
        self.assertEqual(view["activity"][0]["action"], "Signed in")
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", "/api/support/bundle", headers={"Cookie": self.cookie})
        response = conn.getresponse()
        body = json.loads(response.read())
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertRegex(response.getheader("Content-Disposition"), r'attachment; filename="cutnine-support-\d{8}-\d{4}\.json"')
        self.assertIn("checks", body)

        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()
        for path in ("/api/support", "/api/support/bundle"):
            status, _ = self.call("GET", path)
            self.assertEqual(status, 401, path)
        self.login_player("ava7", "player-pass")
        for path in ("/api/support", "/api/support/bundle"):
            status, _ = self.call("GET", path)
            self.assertEqual(status, 403, path)

    def test_unhandled_error_is_recorded_and_answered(self) -> None:
        def broken() -> dict:
            raise RuntimeError("disk on fire")

        self.store.branding = broken
        status, body = self.call("GET", "/api/branding")
        self.assertEqual(status, 500)
        self.assertIn("Site Admin", body["error"])
        error = self.store.support.recent("errors")[0]
        self.assertEqual((error["area"], error["message"]), ("Server", "GET /api/branding: RuntimeError: disk on fire"))
        self.assertIn("Traceback", error["detail"])
        del self.store.branding
        status, _ = self.call("GET", "/api/branding")
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
