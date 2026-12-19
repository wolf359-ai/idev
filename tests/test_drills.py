#!/usr/bin/env python3
"""Tests for Drills & Plans: the drill library, premade files and programs."""

from __future__ import annotations

import io
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import drill_library
import test_app

PDF = b"%PDF-1.4\n% drill sheet\n"
COACH = {"role": "coach"}


class DrillLibraryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.team = self.store.list_teams()[0]["id"]
        self.other = self.store.add_team({"name": "Other 14U"})["id"]
        self.ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": self.team})["id"]
        self.bea = self.store.add_player({"name": "Bea", "position": "Catcher", "team_id": self.team})["id"]
        self.zoe = self.store.add_player({"name": "Zoe", "position": "Shortstop", "team_id": self.other})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def drill(self, name: str = "Soft toss.pdf", **meta) -> dict:
        meta = {"category": "hitting", "library": "drills", "team_id": self.team, "file_name": name, **meta}
        return self.store.add_resource_file(meta, io.BytesIO(PDF), len(PDF), None, "Coach")

    def player(self, pid: str) -> dict:
        return {"role": "player", "player_id": pid}

    def test_drill_for_every_team_of_one_sport(self) -> None:
        self.store.update_team(self.other, {"name": "Other 14U", "sport": "Baseball"})
        item = self.drill(team_id="", sport="baseball")
        self.assertEqual((item["team_id"], item["sport"]), ("", "Baseball"))
        shared = self.store.share_resource(item["id"], {"audience": "team", "notify": False}, None, "Coach")
        self.assertEqual(shared["audience_count"], 1)
        self.assertEqual([r["id"] for r in self.store.list_resources(self.player(self.zoe), "drills")], [item["id"]])
        self.assertEqual(self.store.list_resources(self.player(self.ava), "drills"), [])
        with self.assertRaises(ValueError):
            self.store.share_resource(item["id"], {"audience": "players", "player_ids": [self.ava], "notify": False}, None, "Coach")

        moved = self.store.update_resource(item["id"], {"title": item["title"], "category": "hitting", "team_id": "", "sport": "Softball"}, None)
        self.assertEqual((moved["sport"], moved["audience_count"]), ("Softball", 2))
        picked = self.store.update_resource(item["id"], {"title": item["title"], "category": "hitting", "team_id": self.other, "sport": "Softball"}, None)
        self.assertEqual((picked["team_id"], picked["sport"]), (self.other, ""))
        with self.assertRaisesRegex(ValueError, "softball, baseball"):
            self.drill(team_id="", sport="Cricket")

    def test_staff_see_sport_drills_only_for_their_sport(self) -> None:
        self.store.update_team(self.other, {"name": "Other 14U", "sport": "Baseball"})
        baseball = self.drill("Baseball.pdf", team_id="", sport="Baseball")["id"]
        everyone = self.drill("Everyone.pdf", team_id="")["id"]
        staff = {"role": "staff"}
        with mock.patch.object(self.store, "team_scope", return_value={self.team}):
            self.assertEqual({r["id"] for r in self.store.list_resources(staff, "drills")}, {everyone})
        with mock.patch.object(self.store, "team_scope", return_value={self.other}):
            self.assertEqual({r["id"] for r in self.store.list_resources(staff, "drills")}, {everyone, baseball})

    def test_seeding_adds_pdfs_and_programs_once(self) -> None:
        added = self.store.seed_drill_library()
        docs = drill_library.seed_documents()
        self.assertEqual(added, len(docs))
        self.assertEqual(self.store.seed_drill_library(), 0)
        drills = self.store.list_resources(COACH, "drills")
        self.assertEqual(len(drills), len(docs))
        self.assertEqual(self.store.list_resources(COACH), [])
        path, info = self.store.resource_file(drills[0]["id"], None)
        data = path.read_bytes()
        self.assertTrue(data.startswith(b"%PDF-1.4"))
        self.assertTrue(data.rstrip().endswith(b"%%EOF"))
        self.assertEqual(info["file_ext"], "pdf")
        programs = {p["title"]: p for p in self.store.list_programs(COACH)}
        self.assertIn("10-Week Hitting Plan", programs)
        self.assertIn("Pitching Program", programs)
        hitting = programs["10-Week Hitting Plan"]
        self.assertEqual(len(hitting["items"]), 11)
        self.assertEqual(hitting["items"][1]["label"], "Week 1: Stance & Load")
        categories = {r["category"] for r in drills}
        self.assertTrue({"hitting", "pitching", "practice", "workout", "program"} <= categories)

    def test_libraries_are_separate(self) -> None:
        drill = self.drill()
        self.store.add_resource_link({"title": "Rules", "category": "rulebook", "url": "https://x.org"}, None, "Coach")
        self.assertEqual([r["id"] for r in self.store.list_resources(COACH, "drills")], [drill["id"]])
        self.assertEqual([r["title"] for r in self.store.list_resources(COACH)], ["Rules"])
        with self.assertRaises(ValueError):
            self.store.add_resource_link({"title": "x", "category": "rulebook", "library": "drills", "url": "https://x.org"}, None, "C")
        with self.assertRaises(ValueError):
            self.store.add_resource_link({"title": "x", "category": "hitting", "url": "https://x.org"}, None, "C")
        with self.assertRaises(ValueError):
            self.store.add_resource_link({"title": "x", "category": "hitting", "library": "nope", "url": "https://x.org"}, None, "C")
        edited = self.store.update_resource(drill["id"], {"title": "Front toss", "category": "pitching", "team_id": self.team}, None)
        self.assertEqual((edited["library"], edited["category"]), ("drills", "pitching"))
        self.store.delete_resource(drill["id"], None)
        self.assertEqual([r["id"] for r in self.store.list_deleted_resources(COACH, "drills")], [drill["id"]])
        self.assertEqual(self.store.list_deleted_resources(COACH), [])
        self.assertEqual(self.store.empty_deleted_resources(None), 0)
        self.assertEqual(self.store.empty_deleted_resources(None, "drills"), 1)

    def test_share_drill_message_points_to_drills_page(self) -> None:
        drill = self.drill()
        self.store.share_resource(drill["id"], {"audience": "team"}, None, "Coach")
        body = self.store.data["messages"][-1]["body"]
        self.assertIn("Drills & Plans page", body)
        self.assertIn("hitting drill", body)
        self.assertEqual([r["id"] for r in self.store.list_resources(self.player(self.ava), "drills")], [drill["id"]])
        self.assertEqual(self.store.list_resources(self.player(self.ava)), [])

    def test_shared_drill_message_links_to_the_drill(self) -> None:
        drill = self.drill()
        self.store.share_resource(drill["id"], {"audience": "players", "player_ids": [self.ava]}, None, "Coach")
        msg = next(m for m in self.store.messages_for_player(self.ava) if m.get("resource_id") == drill["id"])
        self.assertEqual([link["id"] for link in msg["resource_links"]], [drill["id"]])
        self.assertEqual([m["resource_links"][0]["id"] for m in self.store.list_messages() if m.get("resource_id")], [drill["id"]])
        self.store.delete_resource(drill["id"], None)
        msg = next(m for m in self.store.messages_for_player(self.ava) if m.get("resource_id") == drill["id"])
        self.assertNotIn("resource_links", msg)

    def test_shared_program_message_links_to_its_files(self) -> None:
        one, two = self.drill("One.pdf"), self.drill("Two.pdf")
        prog = self.store.add_program(
            {"title": "Plan", "team_id": self.team, "items": [{"resource_id": one["id"], "label": "Day 1"}, {"resource_id": two["id"]}]}, None, "Coach",
        )
        self.store.share_program(prog["id"], {"audience": "players", "player_ids": [self.ava]}, None, "Coach")
        msg = next(m for m in self.store.messages_for_player(self.ava) if m.get("program_id") == prog["id"])
        self.assertEqual([link["id"] for link in msg["resource_links"]], [one["id"], two["id"]])
        self.assertEqual([link.get("label") for link in msg["resource_links"]], ["Day 1", None])

    def test_program_validation(self) -> None:
        drill = self.drill()
        rules = self.store.add_resource_link({"title": "Rules", "category": "rulebook", "url": "https://x.org"}, None, "C")
        other = self.drill("Other.pdf", team_id=self.other)
        with self.assertRaises(ValueError):
            self.store.add_program({"title": "Empty", "items": []}, None, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_program({"title": "Mixed", "team_id": self.team, "items": [{"resource_id": rules["id"]}]}, None, "Coach")
        with self.assertRaises(ValueError):
            self.store.add_program({"title": "Wrong team", "team_id": self.team, "items": [{"resource_id": other["id"]}]}, None, "Coach")
        with self.assertRaises(PermissionError):
            self.store.add_program({"title": "Scoped", "team_id": "", "items": [{"resource_id": drill["id"]}]}, {self.team}, "Staff")
        prog = self.store.add_program(
            {"title": "Hitting week", "team_id": self.team,
             "items": [{"resource_id": drill["id"], "label": "Day 1"}, {"resource_id": drill["id"]}]},
            None, "Coach",
        )
        self.assertEqual([(i["resource_id"], i["label"]) for i in prog["items"]], [(drill["id"], "Day 1")])

    def test_share_program_with_team_and_stop(self) -> None:
        one, two = self.drill("One.pdf"), self.drill("Two.pdf", team_id="")
        prog = self.store.add_program(
            {"title": "Two-day plan", "team_id": self.team, "items": [{"resource_id": one["id"]}, {"resource_id": two["id"]}]},
            None, "Coach",
        )
        self.assertEqual(self.store.list_programs(self.player(self.ava)), [])
        shared = self.store.share_program(prog["id"], {"audience": "team", "message": "Start Monday"}, None, "Coach")
        self.assertEqual((shared["notified"], shared["shared"]), (2, "team"))
        msg = self.store.data["messages"][-1]
        self.assertEqual(msg["program_id"], prog["id"])
        self.assertIn('"Two-day plan" (2 files)', msg["body"])
        self.assertIn("Start Monday", msg["body"])
        mine = self.store.list_programs(self.player(self.ava))
        self.assertEqual([len(p["items"]) for p in mine], [2])
        self.assertEqual(len(self.store.list_resources(self.player(self.ava), "drills")), 2)
        # The all-teams file reaches only this team's players, not everyone.
        self.assertEqual(self.store.list_resources(self.player(self.zoe), "drills"), [])
        self.assertEqual(self.store.list_programs(self.player(self.zoe)), [])
        self.store.share_program(prog["id"], {"audience": "none"}, None, "Coach")
        self.assertEqual(self.store.list_programs(self.player(self.ava)), [])
        self.assertEqual(self.store.list_resources(self.player(self.ava), "drills"), [])

    def test_share_program_with_some_players(self) -> None:
        one = self.drill("One.pdf")
        prog = self.store.add_program({"title": "Bullpen", "team_id": self.team, "items": [{"resource_id": one["id"]}]}, None, "C")
        with self.assertRaises(ValueError):
            self.store.share_program(prog["id"], {"audience": "players", "player_ids": [self.zoe]}, None, "C")
        out = self.store.share_program(prog["id"], {"audience": "players", "player_ids": [self.ava], "notify": False}, None, "C")
        self.assertEqual((out["notified"], out["audience_count"]), (0, 1))
        self.assertEqual(len(self.store.list_programs(self.player(self.ava))), 1)
        self.assertEqual(self.store.list_programs(self.player(self.bea)), [])

    def test_duplicate_delete_and_deleted_files(self) -> None:
        one, two = self.drill("One.pdf"), self.drill("Two.pdf")
        prog = self.store.add_program(
            {"title": "Plan", "team_id": self.team, "items": [{"resource_id": one["id"]}, {"resource_id": two["id"]}]}, None, "C"
        )
        copy = self.store.duplicate_program(prog["id"], None, "Coach")
        self.assertEqual((copy["title"], copy["shared"], len(copy["items"])), ("Copy of Plan", "none", 2))
        self.store.delete_resource(one["id"], None)
        self.assertEqual([i["resource_id"] for i in self.store.list_programs(COACH)[0]["items"]], [two["id"]])
        self.store.delete_program(prog["id"], None)
        self.assertEqual([p["id"] for p in self.store.list_programs(COACH)], [copy["id"]])
        self.assertEqual(len(self.store.list_resources(COACH, "drills")), 1)
        edited = self.store.update_program(copy["id"], {"title": "Mine", "team_id": self.team, "items": [{"resource_id": two["id"], "label": "Go"}]}, None)
        self.assertEqual((edited["title"], edited["items"][0]["label"]), ("Mine", "Go"))

    def test_rendered_pdf_wraps_and_paginates(self) -> None:
        spec = {"title": "Long plan", "kicker": "Test", "subtitle": "x", "blocks": [("li", "word " * 60)] * 60}
        data = drill_library.render(spec)
        self.assertGreaterEqual(data.count(b"/Type /Page "), 2)
        self.assertIn(b"Page 1 of", data)


class DrillHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    give_player_login = test_app.HttpTests.give_player_login
    sign_out = test_app.HttpTests.sign_out

    def test_drill_library_and_programs_over_http(self) -> None:
        _s, teams = self.call("GET", "/api/teams")
        team = teams["teams"][0]["id"]
        _s, ava = self.call("POST", "/api/players", {"name": "Ava", "position": "Pitcher", "team_id": team})
        status, doc = self.call(
            "POST", f"/api/resources/upload?library=drills&category=pitching&team_id={team}&file_name=Snaps.pdf", raw=PDF
        )
        self.assertEqual((status, doc.get("library")), (201, "drills"), doc)
        status, listing = self.call("GET", "/api/resources?library=drills")
        self.assertEqual([r["id"] for r in listing["resources"]], [doc["id"]])
        status, listing = self.call("GET", "/api/resources")
        self.assertEqual(listing["resources"], [])
        status, _ = self.call("GET", "/api/resources?library=bogus")
        self.assertEqual(status, 400)
        status, prog = self.call("POST", "/api/programs", {"title": "Pitching", "team_id": team, "items": [{"resource_id": doc["id"]}]})
        self.assertEqual(status, 201, prog)
        status, copy = self.call("POST", f"/api/programs/{prog['id']}/duplicate", {})
        self.assertEqual(status, 201)
        status, _ = self.call("PUT", f"/api/programs/{copy['id']}", {"title": "Mine", "team_id": team, "items": [{"resource_id": doc["id"]}]})
        self.assertEqual(status, 200)
        status, _ = self.call("DELETE", f"/api/programs/{copy['id']}")
        self.assertEqual(status, 200)
        status, shared = self.call("POST", f"/api/programs/{prog['id']}/share", {"audience": "team"})
        self.assertEqual((status, shared["notified"]), (200, 1))

        self.give_player_login(ava["id"], "ava7", "player-pass")
        self.sign_out()
        self.login_player("ava7", "player-pass")
        status, mine = self.call("GET", "/api/programs")
        self.assertEqual((status, [p["id"] for p in mine["programs"]]), (200, [prog["id"]]))
        status, _ = self.call("GET", f"/api/resources/{doc['id']}/file")
        self.assertEqual(status, 200)
        status, _ = self.call("POST", "/api/programs", {"title": "x", "items": [{"resource_id": doc["id"]}]})
        self.assertEqual(status, 403)
        status, _ = self.call("POST", f"/api/programs/{prog['id']}/share", {"audience": "none"})
        self.assertEqual(status, 403)
        status, _ = self.call("DELETE", f"/api/programs/{prog['id']}")
        self.assertEqual(status, 403)

    def test_page_has_program_dialog(self) -> None:
        status, html = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn('id="program-modal"', html)


if __name__ == "__main__":
    unittest.main()
