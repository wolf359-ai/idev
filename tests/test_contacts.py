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
