import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app  # noqa: E402
import test_app  # noqa: E402

CAL_URL = "https://api.team-manager.gc.com/ics-calendar-documents/user/abcdef0123456789secret.ics"
TWILIO_SID = "AC" + "0123456789abcdef" * 2
FAKE = "staff-00000000"

# Every change behind Site Admin's tabs. The guard turns these away before
# the handler reads the body, so the payloads only need to be well formed.
SITE_ADMIN_WRITES = [
    ("PUT", "/api/branding", {"club_name": "Hijacked"}),
    ("DELETE", "/api/branding", None),
    ("POST", "/api/branding/logo", None),
    ("DELETE", "/api/branding/logo", None),
    ("POST", "/api/branding/icon", None),
    ("DELETE", "/api/branding/icon", None),
    ("PUT", "/api/backups", {"frequency": "daily"}),
    ("POST", "/api/backups/run", {}),
    ("POST", "/api/backups/restore", {"name": "x.json.gz"}),
    ("POST", "/api/backups/restore-upload", None),
    ("POST", "/api/backups/locations", {"kind": "folder", "folder": "/tmp"}),
    ("DELETE", "/api/backups/locations/bkloc-00000000", None),
    ("POST", "/api/calendars", {"url": CAL_URL}),
    ("POST", "/api/calendars/sync", {}),
    ("POST", "/api/calendars/cal-00000000/sync", {}),
    ("PUT", "/api/calendars/cal-00000000", {"enabled": False}),
    ("DELETE", "/api/calendars/cal-00000000", None),
    ("PUT", "/api/calendar-sync", {"hours": 0}),
    ("PUT", "/api/delivery", {"email": {"clear": True}}),
    ("POST", "/api/delivery/test", {"channel": "email", "to": "a@example.com"}),
    ("POST", "/api/delivery/bounces/check", {}),
    ("POST", "/api/delivery/bounces/allow", {"address": "a@example.com"}),
    ("POST", "/api/phone/tunnel", {"action": "start"}),
    ("PUT", "/api/fees/settings", {"family_visible": False}),
    ("PUT", "/api/fees/settings", {"receipts": False}),
    ("PUT", "/api/fees/settings", {"methods": {"venmo": "@x"}}),
    ("PUT", "/api/fees/settings", {"stripe_key": "sk_test_abcdefgh1234"}),
    ("GET", "/api/backups/download", None),
    ("GET", "/api/backups/files/idev-backup.json.gz", None),
]

SITE_ADMIN_READS = ["/api/support", "/api/support/bundle", "/api/delivery", "/api/calendars", "/api/phone", "/api/backups", "/api/fees"]


class SiteAdminRoleTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_staff = test_app.HttpTests.login_staff
    make_staff = test_app.HttpTests.make_staff
    sign_out = test_app.HttpTests.sign_out

    def as_staff(self, name: str, password: str) -> dict:
        self.sign_out()
        status, session = self.login_staff(name, password)
        self.assertEqual(status, 200, session)
        return session

    def as_coach(self) -> None:
        self.sign_out()
        self.login_coach()

    def seed_secrets(self) -> dict:
        status, team = self.call("POST", "/api/teams", {"name": "12U Gold"})
        self.assertEqual(status, 201, team)
        status, body = self.call("PUT", "/api/delivery", {
            "email": {"host": "smtp.gmail.com", "port": 587, "user": "club@example.com", "password": "smtp-app-pass-9999"},
            "text": {"sid": TWILIO_SID, "token": "twilio-token-7777", "from": "+15551234567"},
        })
        self.assertEqual(status, 200, body)
        status, cal = self.call("POST", "/api/calendars", {"url": CAL_URL, "team_id": team["id"], "name": "Gold"})
        self.assertEqual(status, 201, cal)
        status, body = self.call("PUT", "/api/fees/settings", {"stripe_key": "sk_test_abcdefgh1234"})
        self.assertEqual(status, 200, body)
        return team

    def test_coach_is_always_a_site_admin(self) -> None:
        status, session = self.call("GET", "/api/session")
        self.assertEqual(status, 200)
        self.assertTrue(session["can"]["site_admin"])
        self.assertTrue(session["can"]["admin"])
        self.assertNotIn("site_admins", session)
        status, body = self.call("PUT", "/api/branding", {"club_name": "Wolves"})
        self.assertEqual(status, 200, body)
        status, body = self.call("PUT", "/api/calendar-sync", {"hours": 0})
        self.assertEqual(status, 200, body)

    def test_existing_full_staff_are_not_site_admins(self) -> None:
        self.store.data["staff"].append({"id": "staff-legacy01", "name": "Old Full", "role": "Coach", "access_level": "Full"})
        member = next(m for m in self.store.list_staff() if m["id"] == "staff-legacy01")
        self.assertFalse(member["site_admin"])
        self.assertFalse(self.store.staff_site_admin("staff-legacy01"))

    def test_full_staff_without_the_role_are_read_only(self) -> None:
        self.seed_secrets()
        self.make_staff("Tom", "Full", "tom-pass-1")
        session = self.as_staff("Tom", "tom-pass-1")
        self.assertTrue(session["can"]["admin"])
        self.assertFalse(session["can"]["site_admin"])
        self.assertEqual(session["site_admins"], ["the main coach login"])
        club = self.store.branding()["club_name"]
        for method, path, body in SITE_ADMIN_WRITES:
            with self.subTest(method=method, path=path, body=body):
                status, data = self.call(method, path, body)
                self.assertEqual(status, 403, data)
        self.assertEqual(self.store.branding()["club_name"], club)
        self.assertTrue(self.store.data["fee_settings"]["family_visible"])
        self.assertTrue(self.store.data["delivery"]["email"]["host"])

        for path in SITE_ADMIN_READS:
            with self.subTest(read=path):
                status, data = self.call("GET", path)
                self.assertEqual(status, 200, data)
                text = json.dumps(data)
                for secret in ("smtp-app-pass-9999", "twilio-token-7777", "sk_test_abcdefgh1234", "abcdef0123456789secret", TWILIO_SID, "password_hash"):
                    self.assertNotIn(secret, text, f"{path} leaked {secret}")
        status, delivery = self.call("GET", "/api/delivery")
        self.assertEqual(delivery["text"]["sid"], "…cdef")
        self.assertTrue(delivery["email"]["has_password"])
        status, cals = self.call("GET", "/api/calendars")
        self.assertEqual(cals["calendars"][0]["url"], "https://api.team-manager.gc.com/….ics")

    def test_full_staff_keep_their_other_abilities(self) -> None:
        self.make_staff("Tom", "Full", "tom-pass-1")
        self.as_staff("Tom", "tom-pass-1")
        status, team = self.call("POST", "/api/teams", {"name": "14U"})
        self.assertEqual(status, 201, team)
        status, member = self.call("POST", "/api/staff", {"name": "Ann", "role": "Coach", "access_level": "Manager"})
        self.assertEqual(status, 201, member)
        status, member = self.call("PUT", f"/api/staff/{member['id']}", {"access_level": "Assistant"})
        self.assertEqual(status, 200, member)
        status, player = self.call("POST", "/api/players", {"name": "Zoe", "team_id": team["id"], "position": "Pitcher"})
        self.assertEqual(status, 201, player)

    def test_site_admin_staff_can_change_settings_and_see_secrets(self) -> None:
        self.seed_secrets()
        tom = self.make_staff("Tom", "Full", "tom-pass-1")
        status, member = self.call("PUT", f"/api/staff/{tom}", {"site_admin": True})
        self.assertEqual(status, 200, member)
        self.assertTrue(member["site_admin"])
        session = self.as_staff("Tom", "tom-pass-1")
        self.assertTrue(session["can"]["site_admin"])
        self.assertEqual(self.call("PUT", "/api/branding", {"club_name": "Tom's Club"})[0], 200)
        self.assertEqual(self.call("PUT", "/api/calendar-sync", {"hours": 0})[0], 200)
        self.assertEqual(self.call("PUT", "/api/backups", {"frequency": "off", "keep": 5})[0], 200)
        # Not a bounced address, so the handler answers 404: past the access check.
        self.assertEqual(self.call("POST", "/api/delivery/bounces/allow", {"address": "a@example.com"})[0], 404)
        self.assertEqual(self.call("PUT", "/api/fees/settings", {"family_visible": False})[0], 200)
        # No public link in tests: the request reaches the handler and fails there, not on access.
        self.assertEqual(self.call("POST", "/api/phone/tunnel", {"action": "start"})[0], 400)
        status, delivery = self.call("GET", "/api/delivery")
        self.assertEqual(delivery["text"]["sid"], TWILIO_SID)
        status, cals = self.call("GET", "/api/calendars")
        self.assertEqual(cals["calendars"][0]["url"], CAL_URL)

    def test_unassigned_site_admin_reaches_every_team(self) -> None:
        a = self.call("POST", "/api/teams", {"name": "10U"})[1]
        b = self.call("POST", "/api/teams", {"name": "16U"})[1]
        self.store.add_player({"name": "Ava", "team_id": a["id"], "position": "Pitcher"})
        self.store.add_player({"name": "Bea", "team_id": b["id"], "position": "Catcher"})
        status, member = self.call("POST", "/api/staff", {"name": "Sam", "role": "Site admin", "access_level": "Full", "site_admin": True, "username": "sam", "password": "sam-pass-1"})
        self.assertEqual(status, 201, member)
        self.assertEqual(member["team_ids"], [])
        self.as_staff("sam", "sam-pass-1")
        status, players = self.call("GET", "/api/players")
        self.assertEqual({p["name"] for p in players["players"]}, {"Ava", "Bea"})
        status, teams = self.call("GET", "/api/teams")
        self.assertEqual({t["name"] for t in teams["teams"]} >= {"10U", "16U"}, True)

    def test_manager_cannot_read_site_admin(self) -> None:
        self.make_staff("Dee", "Manager", "dee-pass-1")
        session = self.as_staff("Dee", "dee-pass-1")
        self.assertFalse(session["can"]["site_admin"])
        self.assertNotIn("site_admins", session)
        for path in ("/api/support", "/api/delivery", "/api/calendars", "/api/phone", "/api/backups"):
            with self.subTest(path=path):
                self.assertEqual(self.call("GET", path)[0], 403)

    def test_only_site_admins_grant_or_remove_the_role(self) -> None:
        tom = self.make_staff("Tom", "Full", "tom-pass-1")
        kay = self.make_staff("Kay", "Full", "kay-pass-1")
        self.as_staff("Tom", "tom-pass-1")
        status, body = self.call("PUT", f"/api/staff/{tom}", {"site_admin": True})
        self.assertEqual((status, body["error"]), (403, app.SITE_ADMIN_GRANT_ONLY))
        status, body = self.call("PUT", f"/api/staff/{kay}", {"site_admin": True})
        self.assertEqual(status, 403)
        status, body = self.call("POST", "/api/staff", {"name": "Max", "role": "Coach", "access_level": "Full", "site_admin": True})
        self.assertEqual(status, 403)
        # Sending the unchanged value (as the edit form does) is fine.
        self.assertEqual(self.call("PUT", f"/api/staff/{kay}", {"name": "Kay B", "site_admin": False})[0], 200)

        self.as_coach()
        self.assertEqual(self.call("PUT", f"/api/staff/{kay}", {"site_admin": True})[0], 200)
        self.as_staff("Tom", "tom-pass-1")
        # Full staff can't take over a Site admin's login or remove them.
        self.assertEqual(self.call("PUT", f"/api/staff/{kay}", {"site_admin": False})[0], 403)
        self.assertEqual(self.call("PUT", f"/api/staff/{kay}", {"name": "Not Kay"})[0], 403)
        self.assertEqual(self.call("PUT", f"/api/staff/{kay}/password", {"password": "taken-over"})[0], 403)
        self.assertEqual(self.call("DELETE", f"/api/staff/{kay}/password")[0], 403)
        self.assertEqual(self.call("DELETE", f"/api/staff/{kay}")[0], 403)
        self.assertTrue(self.store.staff_site_admin(kay))

        # A staff Site admin can grant it, and remove it, including their own.
        self.as_staff("Kay B", "kay-pass-1")
        self.assertEqual(self.call("PUT", f"/api/staff/{tom}", {"site_admin": True})[0], 200)
        self.assertEqual(self.call("PUT", f"/api/staff/{tom}", {"site_admin": False})[0], 200)
        status, member = self.call("PUT", f"/api/staff/{kay}", {"site_admin": False})
        self.assertEqual(status, 200, member)
        self.assertFalse(member["site_admin"])
        status, session = self.call("GET", "/api/session")
        self.assertFalse(session["can"]["site_admin"])
        self.assertEqual(self.call("PUT", "/api/calendar-sync", {"hours": 0})[0], 403)

    def test_role_needs_full_access(self) -> None:
        tom = self.make_staff("Tom", "Manager", "tom-pass-1")
        status, body = self.call("PUT", f"/api/staff/{tom}", {"site_admin": True})
        self.assertEqual((status, body["error"]), (400, app.SITE_ADMIN_NEEDS_FULL))
        status, body = self.call("PUT", f"/api/staff/{tom}", {"site_admin": True, "access_level": "Full"})
        self.assertEqual(status, 200, body)
        self.assertTrue(body["site_admin"])
        status, body = self.call("PUT", f"/api/staff/{tom}", {"access_level": "Manager", "site_admin": True})
        self.assertEqual(status, 400)
        # Lowering the level on its own drops the role, also for open sessions.
        self.as_staff("Tom", "tom-pass-1")
        self.as_coach()
        status, body = self.call("PUT", f"/api/staff/{tom}", {"access_level": "Manager"})
        self.assertEqual(status, 200, body)
        self.assertFalse(body["site_admin"])
        self.assertNotIn("site_admin", self.store._staff_unlocked(tom))
        status, body = self.call("PUT", f"/api/staff/{tom}", {"access_level": "Full"})
        self.assertFalse(body["site_admin"])

    def test_open_sessions_pick_up_the_role(self) -> None:
        tom = self.make_staff("Tom", "Full", "tom-pass-1")
        self.as_staff("Tom", "tom-pass-1")
        tom_cookie, tom_csrf = self.cookie, self.csrf
        self.as_coach()
        self.assertEqual(self.call("PUT", f"/api/staff/{tom}", {"site_admin": True})[0], 200)
        self.cookie, self.csrf = tom_cookie, tom_csrf
        self.assertEqual(self.call("PUT", "/api/calendar-sync", {"hours": 0})[0], 200)

    def test_grants_and_removals_are_logged(self) -> None:
        tom = self.make_staff("Tom", "Full", "tom-pass-1")
        self.call("PUT", f"/api/staff/{tom}", {"site_admin": True})
        self.call("PUT", f"/api/staff/{tom}", {"site_admin": False})
        self.call("POST", "/api/staff", {"name": "Sam", "role": "Admin", "access_level": "Full", "site_admin": True})
        status, overview = self.call("GET", "/api/support")
        entries = [(a["action"], a.get("subject", "")) for a in overview["activity"]]
        self.assertIn(("Gave the Site admin role", "Tom"), entries)
        self.assertIn(("Removed the Site admin role", "Tom"), entries)
        self.assertIn(("Gave the Site admin role", "Sam"), entries)

    def test_site_admins_are_named_for_read_only_viewers(self) -> None:
        kay = self.make_staff("Kay", "Full", "kay-pass-1")
        self.call("PUT", f"/api/staff/{kay}", {"site_admin": True})
        self.make_staff("Tom", "Full", "tom-pass-1")
        session = self.as_staff("Tom", "tom-pass-1")
        self.assertEqual(session["site_admins"], ["the main coach login", "Kay"])

    def test_mask_helpers(self) -> None:
        self.assertEqual(app.mask_secret(""), "")
        self.assertEqual(app.mask_secret("abc"), "…")
        self.assertEqual(app.mask_secret("abcdefgh"), "…efgh")
        self.assertEqual(app.mask_secret_url("https://example.com/private/token1234"), "https://example.com/…1234")


if __name__ == "__main__":
    unittest.main()
