#!/usr/bin/env python3
"""Tests for shared family contacts."""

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


class ContactStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.gold = self.store.list_teams()[0]["id"]
        self.blue = self.store.add_team({"name": "14U Blue", "sport": "Softball"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.gold})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.blue})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def mom(self, **fields) -> dict:
        payload = {
            "name": "Dana  Lee",
            "relationship": "Mom",
            "phone": "(555) 123-4567",
            "email": "dana@example.com",
            "preferred": "text",
            "primary": True,
            "emergency": True,
            "player_ids": [self.ava, self.zoe],
            **fields,
        }
        return self.store.add_contact(payload, "Coach")

    def test_shared_contact_links_siblings_and_respects_scope(self) -> None:
        mom = self.mom()
        self.assertEqual((mom["name"], mom["player_ids"]), ("Dana Lee", [self.ava, self.zoe]))
        self.assertEqual([c["player_ids"] for c in self.store.list_contacts(None)], [[self.ava, self.zoe]])
        self.assertEqual([c["player_ids"] for c in self.store.list_contacts({self.blue})], [[self.zoe]])
        self.store.add_contact({"name": "Sam", "player_ids": [self.ava]})
        self.assertEqual([c["name"] for c in self.store.list_contacts({self.blue})], ["Dana Lee"])

    def test_update_relinks_and_validates(self) -> None:
        mom = self.mom()
        updated = self.store.update_contact(mom["id"], {"name": "Dana Lee", "player_ids": [self.zoe], "pickup": True}, "Pat")
        self.assertEqual((updated["player_ids"], updated["pickup"], updated["primary"], updated["updated_by"]),
                         ([self.zoe], True, False, "Pat"))
        for fields in ({"name": ""}, {"email": "nope"}, {"phone": "call me"}, {"phone": "12"},
                       {"preferred": "pigeon"}, {"player_ids": []}, {"player_ids": ["player-missing"]},
                       {"notes": "x" * 501}):
            with self.assertRaises(ValueError, msg=fields):
                self.mom(**fields)
        self.assertEqual(self.mom(phone="555.123.4567 ext 2", email="")["phone"], "555.123.4567 ext 2")

    def test_contact_limit_per_player(self) -> None:
        for i in range(app.MAX_CONTACTS_PER_PLAYER):
            self.store.add_contact({"name": f"C{i}", "player_ids": [self.ava]})
        with self.assertRaises(ValueError):
            self.store.add_contact({"name": "One more", "player_ids": [self.ava]})
        first = self.store.list_contacts(None)[0]
        self.store.update_contact(first["id"], {"name": "Renamed", "player_ids": [self.ava]})

    def test_family_edits_own_contacts_only(self) -> None:
        mom = self.mom()
        dad = self.store.add_family_contact(self.zoe, {"name": "Chris", "relationship": "Dad", "phone": "555 222 3333"})
        self.assertNotIn("player_ids", dad)
        self.assertTrue(dad["family_updated_at"])
        family = self.store.family_for_player(self.zoe)
        self.assertEqual([(c["name"], c["shared"]) for c in family], [("Dana Lee", True), ("Chris", False)])
        self.assertEqual([c["name"] for c in self.store.family_for_player(self.ava)], ["Dana Lee"])
        with self.assertRaises(KeyError):
            self.store.update_family_contact(self.ava, dad["id"], {"name": "Hacked"})
        self.store.update_family_contact(self.zoe, mom["id"], {"name": "Dana Lee", "phone": "555-999-0000"})
        self.assertEqual(self.store.family_for_player(self.ava)[0]["phone"], "555-999-0000")
        self.store.remove_family_contact(self.zoe, mom["id"])
        self.assertEqual([c["player_ids"] for c in self.store.list_contacts(None) if c["id"] == mom["id"]], [[self.ava]])
        self.store.remove_family_contact(self.zoe, dad["id"])
        self.assertEqual([c["name"] for c in self.store.list_contacts(None)], ["Dana Lee"])

    def outside(self, **fields) -> dict:
        payload = {"kind": "outside", "name": "Pat Umpire", "category": "Umpire", "organization": "County ASA",
                   "phone": "555-444-1212", **fields}
        return self.store.add_contact(payload, "Coach")

    def test_outside_contacts_by_team(self) -> None:
        ump = self.outside()
        field = self.outside(name="Rec Park", category="Field / venue", team_ids=[self.blue])
        self.assertEqual((ump["kind"], ump["team_ids"]), ("outside", []))
        self.assertNotIn("player_ids", ump)
        self.assertEqual({c["name"] for c in self.store.list_contacts({self.gold}, False)}, {"Pat Umpire"})
        self.assertEqual({c["name"] for c in self.store.list_contacts({self.blue}, False)}, {"Pat Umpire", "Rec Park"})
        for fields in ({"category": "Mascot"}, {"team_ids": ["team-nope"]}, {"organization": "x" * 81}, {"kind": "alien"}):
            with self.assertRaises(ValueError, msg=fields):
                self.outside(**fields)
        with self.assertRaises(PermissionError):
            self.store.update_contact(ump["id"], {"name": "x"}, "Manny", True, {self.blue})
        self.store.update_contact(field["id"], {"name": "Rec Park #2", "category": "Field / venue", "team_ids": [self.blue]}, "Manny", False, {self.blue})
        with self.assertRaises(PermissionError):
            self.store.add_contact({"name": "Mom", "player_ids": [self.ava]}, "Manny", False, None)
        self.store.delete_player(self.ava)
        self.store.delete_player(self.zoe)
        self.assertEqual(len(self.store.list_contacts(None)), 2)

    def test_first_and_last_names(self) -> None:
        mom = self.mom(first_name=" Dana ", last_name="Lee")
        self.assertEqual((mom["name"], mom["first_name"], mom["last_name"]), ("Dana Lee", "Dana", "Lee"))
        couple = self.store.add_contact({"first_name": "Brendan & Teressa", "last_name": "Werner", "player_ids": [self.ava]})
        self.assertEqual(couple["name"], "Brendan & Teressa Werner")
        solo = self.store.add_contact({"first_name": "Cher", "player_ids": [self.ava]})
        self.assertEqual((solo["name"], solo["last_name"]), ("Cher", ""))
        with self.assertRaisesRegex(ValueError, "first name"):
            self.store.add_contact({"first_name": " ", "last_name": "Lee", "player_ids": [self.ava]})
        old = self.store.add_contact({"name": "John Smith Jr.", "player_ids": [self.ava]})
        self.assertEqual((old["first_name"], old["last_name"]), ("John", "Smith Jr."))
        with self.store.lock:
            for c in self.store.data["contacts"]:
                if c["id"] == old["id"]:
                    del c["first_name"], c["last_name"]
        listed = next(c for c in self.store.list_contacts(None) if c["id"] == old["id"])
        self.assertEqual((listed["first_name"], listed["last_name"]), ("John", "Smith Jr."))

    def test_import_reads_google_yahoo_vcard_and_spreadsheets(self) -> None:
        self.store.update_player(self.ava, {"name": "Ava Harrop", "position": "Pitcher", "team_id": self.gold})
        self.mom(email="dana@example.com")
        google = (b"First Name,Middle Name,Last Name,E-mail 1 - Type,E-mail 1 - Value,Phone 1 - Type,Phone 1 - Value,Phone 2 - Type,Phone 2 - Value\n"
                  b"Cindy,,Harrop,* Home,cindy@yahoo.com ::: old@x.com,Home,916-555-0000,Mobile,+1 (916) 502-6989\n"
                  b"Dana,,Lee,,dana@example.com,,,,\n"
                  b"Random,,Person,,random@x.com,,,,\n")
        read = self.store.read_contact_import("contacts.csv", google, None)
        self.assertEqual(read["kind"], "Google Contacts")
        cindy, dana, rando = read["rows"]
        self.assertEqual((cindy["first_name"], cindy["last_name"], cindy["email"], cindy["phone"]), ("Cindy", "Harrop", "cindy@yahoo.com", "+1 (916) 502-6989"))
        self.assertEqual((cindy["player_ids"], cindy["matched"]), ([self.ava], "last name"))
        self.assertEqual(dana["existing"], "Dana Lee")
        self.assertEqual(rando["player_ids"], [])
        self.assertEqual(self.store.read_contact_import("c.csv", google, {self.blue})["rows"][0]["player_ids"], [])

        yahoo = b'"First","Middle","Last","Email","Home","Mobile"\n"Tom","","Harrop","tom@yahoo.com","","916-871-9536"\n'
        self.assertEqual(self.store.read_contact_import("y.csv", yahoo, None)["rows"][0]["phone"], "916-871-9536")
        vcard = (b"BEGIN:VCARD\r\nVERSION:3.0\r\nN:Werner;Brendan & Teressa;;;\r\nFN:Brendan & Teressa Werner\r\n"
                 b"TEL;type=HOME:111-222-3333\r\nTEL;type=CELL:916-704-0116\r\nEMAIL;type=pref:t@hotmail.com\r\nEND:VCARD\r\n")
        [werner] = self.store.read_contact_import("c.vcf", vcard, None)["rows"]
        self.assertEqual((werner["first_name"], werner["last_name"], werner["phone"]), ("Brendan & Teressa", "Werner", "916-704-0116"))
        club = b"Player,Parent Name,Relationship,Email,Cell Phone\nava harrop,\"Harrop, Cindy\",Mom,c@x.com,call me\nNobody Here,Pat Q,Dad,p@x.com,\n"
        cindy2, pat = self.store.read_contact_import("club.csv", club, None)["rows"]
        self.assertEqual((cindy2["first_name"], cindy2["last_name"], cindy2["relationship"], cindy2["player_ids"], cindy2["matched"]),
                         ("Cindy", "Harrop", "Mom", [self.ava], "player"))
        self.assertIn("Phone call me left out", cindy2["issues"])
        self.assertIn("No player named Nobody Here", pat["issues"])
        for data, msg in ((b"", "empty"), (b"PK\x03\x04", "CSV"), (b"just,some\n1,2\n", "column names")):
            with self.assertRaisesRegex(ValueError, msg):
                self.store.read_contact_import("f.csv", data, None)

    def test_import_saves_picked_rows_and_reports_problems(self) -> None:
        rows = [
            {"kind": "family", "first_name": "Cindy", "last_name": "Harrop", "email": "cindy@yahoo.com", "phone": "", "relationship": "Mom", "player_ids": [self.ava]},
            {"kind": "outside", "first_name": "Pat", "last_name": "Ump", "phone": "555-444-1212", "organization": "County"},
            {"kind": "family", "first_name": "Nope", "email": "n@x.com", "player_ids": []},
            {"kind": "family", "first_name": "Quiet", "player_ids": [self.ava]},
        ]
        result = self.store.import_contacts({"rows": rows, "notify_email": True}, "Coach")
        self.assertEqual(result["added"], 2)
        self.assertEqual([(p["name"], p["error"]) for p in result["problems"]],
                         [("Nope", "Pick at least one player"), ("Quiet", "Add a phone number or an email")])
        by_name = {c["name"]: c for c in self.store.list_contacts(None)}
        self.assertTrue(by_name["Cindy Harrop"]["notify_email"])
        self.assertEqual((by_name["Pat Ump"]["kind"], by_name["Pat Ump"]["category"], by_name["Pat Ump"]["organization"]), ("outside", "Other", "County"))
        manny = self.store.import_contacts({"rows": rows[:1]}, "Manny", False, {self.gold})
        self.assertEqual(manny["problems"][0]["error"], "Only the coach and Full staff can change family contacts")

    def test_deleting_player_unlinks_and_drops_orphans(self) -> None:
        mom = self.mom()
        self.store.add_contact({"name": "Solo", "player_ids": [self.ava]})
        self.store.delete_player(self.ava)
        contacts = self.store.list_contacts(None)
        self.assertEqual([(c["id"], c["player_ids"]) for c in contacts], [(mom["id"], [self.zoe])])


class ContactHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    login_staff = test_app.HttpTests.login_staff
    give_player_login = test_app.HttpTests.give_player_login
    make_staff = test_app.HttpTests.make_staff
    sign_out = test_app.HttpTests.sign_out

    def test_permissions_by_role(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        team = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": team})
        status, mom = self.call("POST", "/api/contacts", {"name": "Dana", "phone": "555-123-4567", "player_ids": [ava["id"]]})
        self.assertEqual(status, 201, mom)
        status, session = self.call("GET", "/api/session")
        self.assertTrue(session["can"]["family_view"] and session["can"]["family_edit"])
        self.make_staff("Ally Assistant", "Assistant", "assistant-pass")
        self.make_staff("Rita Readonly", "Read-only", "readonly-pass")
        self.give_player_login(ava["id"], "ava7", "player-pass")
        status, _ = self.call("GET", "/api/family")
        self.assertEqual(status, 403)
        self.sign_out()

        self.login_staff("Ally Assistant", "assistant-pass")
        status, listed = self.call("GET", "/api/contacts")
        self.assertEqual((status, [c["name"] for c in listed["contacts"]]), (200, ["Dana"]))
        status, _ = self.call("PUT", f"/api/contacts/{mom['id']}", {"name": "X", "player_ids": [ava["id"]]})
        self.assertEqual(status, 403)
        self.sign_out()

        self.login_staff("Rita Readonly", "readonly-pass")
        status, listed = self.call("GET", "/api/contacts")
        self.assertEqual((status, listed["contacts"]), (200, []))
        status, session = self.call("GET", "/api/session")
        self.assertFalse(session["can"]["family_view"])
        self.sign_out()

        self.login_player("ava7", "player-pass")
        status, _ = self.call("GET", "/api/contacts")
        self.assertEqual(status, 403)
        status, fam = self.call("GET", "/api/family")
        self.assertEqual((status, [c["name"] for c in fam["contacts"]]), (200, ["Dana"]))
        status, dad = self.call("POST", "/api/family", {"name": "Chris", "relationship": "Dad", "email": "chris@example.com"})
        self.assertEqual(status, 201, dad)
        status, edited = self.call("PUT", f"/api/family/{dad['id']}", {"name": "Chris Lee", "email": "chris@example.com"})
        self.assertEqual((status, edited["name"]), (200, "Chris Lee"))
        status, _ = self.call("DELETE", f"/api/family/{dad['id']}")
        self.assertEqual(status, 200)
        status, _ = self.call("DELETE", f"/api/contacts/{mom['id']}")
        self.assertEqual(status, 403)

    def test_import_over_http(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        _s, ava = self.call("POST", "/api/players", {"name": "Ava Lee", "position": "Pitcher", "team_id": teams["teams"][0]["id"]})
        status, read = self.call("POST", "/api/contacts/import-file?name=c.csv", raw=b"First Name,Last Name,Email\nDana,Lee,dana@example.com\n")
        self.assertEqual((status, read["rows"][0]["player_ids"]), (200, [ava["id"]]), read)
        status, done = self.call("POST", "/api/contacts/import", {"rows": [{**read["rows"][0], "kind": "family"}], "notify_email": True})
        self.assertEqual((status, done["added"]), (200, 1), done)
        _s, listed = self.call("GET", "/api/contacts")
        self.assertEqual([(c["first_name"], c["last_name"]) for c in listed["contacts"]], [("Dana", "Lee")])

    def test_manager_edits_outside_but_not_family(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        team = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": team})
        _s, mom = self.call("POST", "/api/contacts", {"name": "Dana", "phone": "555-123-4567", "player_ids": [ava["id"]]})
        self.make_staff("Manny Manager", "Manager", "manager-pass")
        self.sign_out()
        self.login_staff("Manny Manager", "manager-pass")
        status, ump = self.call("POST", "/api/contacts", {"kind": "outside", "name": "Ump", "category": "Umpire", "email": "u@example.com"})
        self.assertEqual(status, 201, ump)
        status, _ = self.call("PUT", f"/api/contacts/{mom['id']}", {"name": "X", "player_ids": [ava["id"]]})
        self.assertEqual(status, 403)
        status, listed = self.call("GET", "/api/contacts")
        self.assertEqual(sorted(c["kind"] for c in listed["contacts"]), ["family", "outside"])
        status, _ = self.call("DELETE", f"/api/contacts/{ump['id']}")
        self.assertEqual(status, 200)


if __name__ == "__main__":
    unittest.main()
