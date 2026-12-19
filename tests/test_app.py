#!/usr/bin/env python3
"""Tests for the local idev softball tracker."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app


class DataLocationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.program = Path(self.tmp.name) / "idev-main"
        self.home.mkdir()
        self.program.mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_default_path_prefers_documents(self) -> None:
        self.assertEqual(app.default_data_path(self.home), self.home / "CutNine data" / "data.json")
        (self.home / "OneDrive" / "Documents").mkdir(parents=True)
        self.assertEqual(
            app.default_data_path(self.home),
            self.home / "OneDrive" / "Documents" / "CutNine data" / "data.json",
        )
        (self.home / "Documents").mkdir()
        self.assertEqual(
            app.default_data_path(self.home), self.home / "Documents" / "CutNine data" / "data.json"
        )

    def test_migrates_program_folder_data_once(self) -> None:
        legacy = self.program / "data.json"
        legacy.write_text('{"players": [{"id": "p1", "name": "Allison"}]}')
        (self.program / "data_backups").mkdir()
        (self.program / "data_backups" / "data-1.json").write_text("{}")
        target = self.home / "CutNine data" / "data.json"

        self.assertTrue(app.migrate_legacy_data(target, legacy))
        self.assertIn("Allison", target.read_text())
        self.assertTrue((target.parent / "data_backups" / "data-1.json").exists())
        self.assertFalse(legacy.exists())
        self.assertTrue((self.program / "data.json.moved").exists())

        legacy.write_text('{"players": []}')
        self.assertFalse(app.migrate_legacy_data(target, legacy))
        self.assertIn("Allison", target.read_text())

    def test_renames_old_data_folder_once(self) -> None:
        old = self.home / "idev data - Foothill"
        old.mkdir()
        (old / "data.json").write_text('{"players": []}')
        target = self.home / "CutNine data - Foothill" / "data.json"
        self.assertEqual(app.rename_old_data_folder(target), target)
        self.assertTrue(target.is_file())
        self.assertFalse(old.exists())
        old.mkdir()
        self.assertEqual(app.rename_old_data_folder(target), target)
        self.assertTrue(old.exists())

    def test_keeps_old_data_folder_while_another_copy_uses_it(self) -> None:
        old = self.home / "idev data"
        old.mkdir()
        claim = app.instance_config.lock_data_folder(old)
        try:
            target = self.home / "CutNine data" / "data.json"
            self.assertEqual(app.rename_old_data_folder(target), old / "data.json")
            self.assertFalse(target.parent.exists())
        finally:
            claim.close()

    def test_no_migration_without_legacy_file(self) -> None:
        target = self.home / "CutNine data" / "data.json"
        self.assertFalse(app.migrate_legacy_data(target, self.program / "data.json"))
        self.assertFalse(target.exists())


class StoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_add_player_and_list(self) -> None:
        created = self.store.add_player(
            {"name": "  Sam Lee  ", "position": "Catcher", "number": 9}
        )
        self.assertTrue(created["id"].startswith("player-"))
        self.assertEqual(created["name"], "Sam Lee")
        listed = self.store.list_players()
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["name"], "Sam Lee")

    def test_rejects_empty_name(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player({"name": "   ", "position": "Pitcher"})

    def test_rejects_unknown_position(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player({"name": "Pat", "position": "Quarterback"})

    def test_secondary_position(self) -> None:
        created = self.store.add_player(
            {"name": "Sky", "position": "Shortstop", "secondary_position": "Second Base"}
        )
        self.assertEqual(created["secondary_position"], "Second Base")
        # Omitted or blank secondary position stays empty, not an error.
        plain = self.store.add_player({"name": "Rowan", "position": "Catcher"})
        self.assertEqual(plain["secondary_position"], "")
        blank = self.store.add_player(
            {"name": "Quinn", "position": "Pitcher", "secondary_position": "  "}
        )
        self.assertEqual(blank["secondary_position"], "")
        # Updating just the secondary position leaves the primary intact.
        updated = self.store.update_player(
            created["id"], {"secondary_position": "Third Base"}
        )
        self.assertEqual(updated["position"], "Shortstop")
        self.assertEqual(updated["secondary_position"], "Third Base")

    def test_rejects_unknown_secondary_position(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Pat", "position": "Utility", "secondary_position": "Quarterback"}
            )

    def test_team_year(self) -> None:
        created = self.store.add_player(
            {"name": "Sky", "position": "Shortstop", "team_year": "2025"}
        )
        self.assertEqual(created["team_year"], "2025")
        # Omitted or blank team year stays empty, not an error.
        plain = self.store.add_player({"name": "Rowan", "position": "Catcher"})
        self.assertEqual(plain["team_year"], "")
        blank = self.store.add_player(
            {"name": "Quinn", "position": "Pitcher", "team_year": "  "}
        )
        self.assertEqual(blank["team_year"], "")
        # Numeric input is accepted and stored as a string.
        numeric = self.store.add_player(
            {"name": "Alexis", "position": "Utility", "team_year": 2026}
        )
        self.assertEqual(numeric["team_year"], "2026")
        updated = self.store.update_player(created["id"], {"team_year": "2024-25"})
        self.assertEqual(updated["team_year"], "2024-25")

    def test_rejects_overlong_team_year(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Pat", "position": "Utility", "team_year": "x" * 21}
            )

    def test_grad_year(self) -> None:
        created = self.store.add_player(
            {"name": "Sky", "position": "Shortstop", "grad_year": "2028"}
        )
        self.assertEqual(created["grad_year"], "2028")
        # Omitted or blank graduation year stays empty, not an error.
        plain = self.store.add_player({"name": "Rowan", "position": "Catcher"})
        self.assertEqual(plain["grad_year"], "")
        blank = self.store.add_player(
            {"name": "Quinn", "position": "Pitcher", "grad_year": "  "}
        )
        self.assertEqual(blank["grad_year"], "")
        numeric = self.store.add_player(
            {"name": "Alexis", "position": "Utility", "grad_year": 2029}
        )
        self.assertEqual(numeric["grad_year"], "2029")
        updated = self.store.update_player(created["id"], {"grad_year": "2030"})
        self.assertEqual(updated["grad_year"], "2030")

    def test_rejects_overlong_grad_year(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Pat", "position": "Utility", "grad_year": "2" * 10}
            )

    def test_team_type(self) -> None:
        created = self.store.add_player(
            {"name": "Sky", "position": "Shortstop", "team_type": "12u-1y"}
        )
        self.assertEqual(created["team_type"], "12u-1y")
        # Omitted or blank team type stays empty, not an error.
        plain = self.store.add_player({"name": "Rowan", "position": "Catcher"})
        self.assertEqual(plain["team_type"], "")
        blank = self.store.add_player(
            {"name": "Quinn", "position": "Pitcher", "team_type": "  "}
        )
        self.assertEqual(blank["team_type"], "")
        updated = self.store.update_player(created["id"], {"team_type": "14u-2y"})
        self.assertEqual(updated["team_type"], "14u-2y")

    def test_rejects_unknown_team_type(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Pat", "position": "Utility", "team_type": "16u-3"}
            )

    def test_exit_velo(self) -> None:
        created = self.store.add_player(
            {"name": "Sky", "position": "Shortstop", "exit_velo": "72.5"}
        )
        self.assertEqual(created["exit_velo"], 72.5)
        # Omitted or blank exit velo stays empty, not an error.
        plain = self.store.add_player({"name": "Rowan", "position": "Catcher"})
        self.assertEqual(plain["exit_velo"], "")
        blank = self.store.add_player(
            {"name": "Quinn", "position": "Pitcher", "exit_velo": "  "}
        )
        self.assertEqual(blank["exit_velo"], "")
        # Updating just the exit velo leaves other fields intact.
        updated = self.store.update_player(created["id"], {"exit_velo": 80})
        self.assertEqual(updated["position"], "Shortstop")
        self.assertEqual(updated["exit_velo"], 80.0)
        # Clearing it back to blank works.
        cleared = self.store.update_player(created["id"], {"exit_velo": ""})
        self.assertEqual(cleared["exit_velo"], "")

    def test_rejects_invalid_exit_velo(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Pat", "position": "Utility", "exit_velo": "fast"}
            )
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Lee", "position": "Utility", "exit_velo": 250}
            )

    def test_distance(self) -> None:
        created = self.store.add_player(
            {"name": "Sky", "position": "Shortstop", "distance": "220.5"}
        )
        self.assertEqual(created["distance"], 220.5)
        # Omitted or blank distance stays empty, not an error.
        plain = self.store.add_player({"name": "Rowan", "position": "Catcher"})
        self.assertEqual(plain["distance"], "")
        blank = self.store.add_player(
            {"name": "Quinn", "position": "Pitcher", "distance": "  "}
        )
        self.assertEqual(blank["distance"], "")
        updated = self.store.update_player(created["id"], {"distance": 240})
        self.assertEqual(updated["distance"], 240.0)
        cleared = self.store.update_player(created["id"], {"distance": ""})
        self.assertEqual(cleared["distance"], "")

    def test_rejects_invalid_distance(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Pat", "position": "Utility", "distance": "far"}
            )
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Lee", "position": "Utility", "distance": 1200}
            )

    def test_personal_record_distance_higher_is_better(self) -> None:
        created = self.store.add_player({"name": "Sky", "position": "Shortstop"})
        pid = created["id"]
        # First value is a baseline, not a PR.
        self.store.update_player(pid, {"distance": "200"})
        self.assertEqual(len(self.store.get_player(pid)["records"]), 0)
        # A longer hit is a PR with a positive delta.
        self.store.update_player(pid, {"distance": "230.5"})
        detail = self.store.get_player(pid)
        self.assertEqual(len(detail["records"]), 1)
        self.assertEqual(detail["records"][0]["metric"], "distance")
        self.assertEqual(detail["records"][0]["label"], "Distance")
        self.assertEqual(detail["records"][0]["unit"], "Feet")
        self.assertEqual(detail["records"][0]["delta"], 30.5)

    def test_base_time(self) -> None:
        created = self.store.add_player(
            {"name": "Sky", "position": "Shortstop", "base_time": "3.45"}
        )
        self.assertEqual(created["base_time"], 3.45)
        # Omitted or blank base time stays empty, not an error.
        plain = self.store.add_player({"name": "Rowan", "position": "Catcher"})
        self.assertEqual(plain["base_time"], "")
        blank = self.store.add_player(
            {"name": "Quinn", "position": "Pitcher", "base_time": "  "}
        )
        self.assertEqual(blank["base_time"], "")
        updated = self.store.update_player(created["id"], {"base_time": 4})
        self.assertEqual(updated["position"], "Shortstop")
        self.assertEqual(updated["base_time"], 4.0)
        cleared = self.store.update_player(created["id"], {"base_time": ""})
        self.assertEqual(cleared["base_time"], "")

    def test_rejects_invalid_base_time(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Pat", "position": "Utility", "base_time": "slow"}
            )
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Lee", "position": "Utility", "base_time": 120}
            )

    def test_pitch_velo(self) -> None:
        created = self.store.add_player(
            {"name": "Sky", "position": "Pitcher", "pitch_velo": "58.25"}
        )
        self.assertEqual(created["pitch_velo"], 58.25)
        plain = self.store.add_player({"name": "Rowan", "position": "Catcher"})
        self.assertEqual(plain["pitch_velo"], "")
        updated = self.store.update_player(created["id"], {"pitch_velo": 61})
        self.assertEqual(updated["pitch_velo"], 61.0)
        cleared = self.store.update_player(created["id"], {"pitch_velo": ""})
        self.assertEqual(cleared["pitch_velo"], "")

    def test_rejects_invalid_pitch_velo(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Pat", "position": "Utility", "pitch_velo": "fast"}
            )
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Lee", "position": "Utility", "pitch_velo": 250}
            )

    def test_throw_speed(self) -> None:
        created = self.store.add_player(
            {"name": "Sky", "position": "Shortstop", "throw_speed": "62.4"}
        )
        self.assertEqual(created["throw_speed"], 62.4)
        plain = self.store.add_player({"name": "Rowan", "position": "Catcher"})
        self.assertEqual(plain["throw_speed"], "")
        updated = self.store.update_player(created["id"], {"throw_speed": 70})
        self.assertEqual(updated["throw_speed"], 70.0)
        cleared = self.store.update_player(created["id"], {"throw_speed": ""})
        self.assertEqual(cleared["throw_speed"], "")

    def test_rejects_invalid_throw_speed(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Pat", "position": "Utility", "throw_speed": "hard"}
            )
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Lee", "position": "Utility", "throw_speed": 250}
            )

    def test_personal_record_higher_is_better(self) -> None:
        created = self.store.add_player({"name": "Sky", "position": "Shortstop"})
        pid = created["id"]
        # First value only establishes a baseline; it is not a PR.
        self.store.update_player(pid, {"exit_velo": "60"})
        detail = self.store.get_player(pid)
        self.assertEqual(len(detail["records"]), 0)
        # A higher value is the first real PR, with a positive delta.
        self.store.update_player(pid, {"exit_velo": "65.5"})
        detail = self.store.get_player(pid)
        self.assertEqual(len(detail["records"]), 1)
        self.assertEqual(detail["records"][0]["metric"], "exit_velo")
        self.assertEqual(detail["records"][0]["delta"], 5.5)
        # A lower value is not a PR (no new note).
        self.store.update_player(pid, {"exit_velo": "62"})
        detail = self.store.get_player(pid)
        self.assertEqual(len(detail["records"]), 1)

    def test_personal_record_lower_time_is_better(self) -> None:
        created = self.store.add_player({"name": "Sky", "position": "Shortstop"})
        pid = created["id"]
        # First time is only a baseline, not a PR.
        self.store.update_player(pid, {"base_time": "4.0"})
        detail = self.store.get_player(pid)
        self.assertEqual(len(detail["records"]), 0)
        # A faster (lower) time is a new PR; delta is negative (the time drop).
        self.store.update_player(pid, {"base_time": "3.6"})
        detail = self.store.get_player(pid)
        self.assertEqual(len(detail["records"]), 1)
        self.assertEqual(detail["records"][0]["metric"], "base_time")
        self.assertEqual(detail["records"][0]["label"], "Home to first")
        self.assertEqual(detail["records"][0]["delta"], -0.4)
        self.assertFalse(detail["records"][0]["higher_better"])
        # A slower (higher) time is not a PR.
        self.store.update_player(pid, {"base_time": "3.9"})
        detail = self.store.get_player(pid)
        self.assertEqual(len(detail["records"]), 1)

    def test_player_skills_show_hide_and_add(self) -> None:
        ava = self.store.add_player({"name": "Ava", "position": "Pitcher"})
        bea = self.store.add_player({"name": "Bea", "position": "Catcher"})
        for name in ("Hitting", "Power", "Bunting"):
            self.store.add_skill(name)
        skills = self.store.list_skills()
        hitting, power = skills[0], skills[1]
        self.store.add_rating(ava["id"], {"skill_id": power["id"], "score": 4})

        keep = [s["id"] for s in skills if s["id"] != power["id"]]
        result = self.store.set_player_skills(ava["id"], {"skill_ids": keep})
        self.assertEqual(result["hidden_skill_ids"], [power["id"]])
        names = [p["skill_name"] for p in self.store.get_player(ava["id"])["progress"]]
        self.assertNotIn(power["name"], names)
        self.assertIn(hitting["name"], names)
        # Other players are unaffected.
        self.assertEqual(len(self.store.get_player(bea["id"])["progress"]), len(skills))

        # Showing the skill again brings its rating history back.
        self.store.set_player_skills(ava["id"], {"skill_ids": [s["id"] for s in skills]})
        restored = {p["skill_name"]: p for p in self.store.get_player(ava["id"])["progress"]}
        self.assertEqual(restored[power["name"]]["current"], 4)

        # A new skill just for this player.
        result = self.store.set_player_skills(
            ava["id"], {"skill_ids": [s["id"] for s in skills], "new_skill": "Slap hitting"}
        )
        self.assertEqual(result["created"]["name"], "Slap hitting")
        ava_names = [p["skill_name"] for p in self.store.get_player(ava["id"])["progress"]]
        bea_names = [p["skill_name"] for p in self.store.get_player(bea["id"])["progress"]]
        self.assertIn("Slap hitting", ava_names)
        self.assertNotIn("Slap hitting", bea_names)

        # A new skill for everyone.
        self.store.set_player_skills(
            ava["id"],
            {"skill_ids": [s["id"] for s in skills], "new_skill": "Sliding", "new_skill_for_all": True},
        )
        bea_names = [p["skill_name"] for p in self.store.get_player(bea["id"])["progress"]]
        self.assertIn("Sliding", bea_names)

    def test_player_skills_validation(self) -> None:
        ava = self.store.add_player({"name": "Ava", "position": "Pitcher"})
        for name in ("Hitting", "Power"):
            self.store.add_skill(name)
        skills = self.store.list_skills()
        with self.assertRaises(ValueError):
            self.store.set_player_skills(ava["id"], {"skill_ids": []})
        with self.assertRaises(ValueError):
            self.store.set_player_skills(ava["id"], {"skill_ids": ["skill-nope"]})
        with self.assertRaises(ValueError):
            self.store.set_player_skills(
                ava["id"], {"skill_ids": [skills[0]["id"]], "new_skill": skills[1]["name"]}
            )
        with self.assertRaises(KeyError):
            self.store.set_player_skills("player-nope", {"skill_ids": [skills[0]["id"]]})

    def test_promote_team_to_new_season(self) -> None:
        fall = self.store.add_team(
            {"name": "Caps Fall 2026", "season": "Fall", "year": "2026", "age_bracket": "12u"}
        )
        other = self.store.add_team({"name": "Other Team"})
        ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": fall["id"]})
        bea = self.store.add_player({"name": "Bea", "position": "Catcher", "team_id": fall["id"]})
        cleo = self.store.add_player({"name": "Cleo", "position": "Utility", "team_id": other["id"]})
        self.store.update_stats(ava["id"], {"ab": 10, "h": 4})
        self.store.add_note(ava["id"], {"text": "Strong arm.", "category": "top"})
        coach = self.store.add_staff(
            {"name": "Jo", "role": "Assistant Coach", "access_level": "Manager", "team_ids": [fall["id"]]}
        )
        everyone = self.store.add_staff(
            {"name": "Max", "role": "Trainer", "access_level": "Full", "team_ids": []}
        )

        spring = self.store.promote_team(
            fall["id"],
            {"name": "Caps Spring 2027", "season": "Spring", "year": "2027", "age_bracket": "12u"},
        )
        self.assertEqual(spring["season"], "Spring")
        self.assertEqual(spring["year"], "2027")
        self.assertEqual(spring["promoted_from"], fall["id"])
        self.assertEqual(spring["player_count"], 2)

        moved = self.store.get_player(ava["id"])
        self.assertEqual(moved["team_id"], spring["id"])
        self.assertEqual(moved["stats"]["counts"]["ab"], 0)
        self.assertEqual(len(moved["notes"]), 1)
        self.assertEqual(moved["stats_history"][0]["team_name"], "Caps Fall 2026")
        self.assertEqual(moved["stats_history"][0]["stats"]["h"], 4)
        # A player with no game stats gets no empty history entry.
        self.assertNotIn("stats_history", self.store.get_player(bea["id"]))
        self.assertEqual(self.store.get_player(cleo["id"])["team_id"], other["id"])

        teams = {t["id"]: t for t in self.store.list_teams()}
        old = teams[fall["id"]]
        self.assertTrue(old["archived"])
        self.assertEqual(old["promoted_to"], spring["id"])
        self.assertEqual(old["player_count"], 0)
        self.assertEqual(sorted(p["name"] for p in old["roster_snapshot"]), ["Ava", "Bea"])

        staff = {m["id"]: m for m in self.store.list_staff()}
        self.assertEqual(staff[coach["id"]]["team_ids"], [fall["id"], spring["id"]])
        self.assertEqual(staff[everyone["id"]]["team_ids"], [])

    def test_undo_promote_puts_the_season_back(self) -> None:
        fall = self.store.add_team({"name": "Caps Fall 2026", "season": "Fall", "year": "2026"})
        ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": fall["id"]})
        bea = self.store.add_player({"name": "Bea", "position": "Catcher", "team_id": fall["id"]})
        self.store.update_stats(ava["id"], {"ab": 10, "h": 4})
        jo = self.store.add_staff({"name": "Jo", "role": "Head Coach", "access_level": "Manager", "team_ids": [fall["id"]]})
        with self.assertRaises(ValueError):
            self.store.undo_promote_team(fall["id"])

        spring = self.store.promote_team(fall["id"], {"name": "Caps Spring 2027", "season": "Spring", "year": "2027"})
        summer = self.store.promote_team(spring["id"], {"name": "Caps Summer 2027", "season": "Summer", "year": "2027"})
        with self.assertRaises(ValueError):
            self.store.undo_promote_team(fall["id"])
        self.store.undo_promote_team(spring["id"])
        self.assertNotIn(summer["id"], {t["id"] for t in self.store.list_teams()})

        back = self.store.undo_promote_team(fall["id"])
        self.assertEqual(back["player_count"], 2)
        teams = {t["id"]: t for t in self.store.list_teams()}
        self.assertNotIn(spring["id"], teams)
        self.assertFalse(teams[fall["id"]].get("archived"))
        self.assertNotIn("roster_snapshot", teams[fall["id"]])
        restored = self.store.get_player(ava["id"])
        self.assertEqual((restored["team_id"], restored["stats"]["counts"]["h"]), (fall["id"], 4))
        self.assertNotIn("stats_history", restored)
        self.assertEqual(self.store.get_player(bea["id"])["team_id"], fall["id"])
        self.assertEqual({m["id"]: m for m in self.store.list_staff()}[jo["id"]]["team_ids"], [fall["id"]])

        again = self.store.promote_team(fall["id"], {"name": "Caps Spring 2027", "season": "Spring", "year": "2027"})
        self.assertEqual(again["player_count"], 2)

    def test_past_season_player_snapshot(self) -> None:
        fall = self.store.add_team({"name": "Caps Fall 2026"})
        ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "number": 4, "team_id": fall["id"]})
        bea = self.store.add_player({"name": "Bea", "position": "Catcher", "team_id": fall["id"]})
        self.store.add_skill("Hitting")
        skill = self.store.list_skills()[0]["id"]
        early = self.store.add_rating(ava["id"], {"skill_id": skill, "score": 2})
        self.store.add_note(ava["id"], {"text": "Fall note", "category": "top"})
        self.store.update_stats(ava["id"], {"ab": 10, "h": 4})
        self.store.add_measurements(ava["id"], {"date": "2020-10-01", "values": {"exit_velo": 50}}, None, "Coach")
        spring = self.store.promote_team(fall["id"], {"name": "Caps Spring 2027", "player_ids": [ava["id"]]})
        with self.store.lock:
            self.store._team_unlocked(fall["id"])["promoted_at"] = "2020-11-01T00:00:00+00:00"
            for item in self.store.data["ratings"] + self.store.data["notes"]:
                item["created_at"] = "2020-10-15T00:00:00+00:00"
        late = self.store.add_rating(ava["id"], {"skill_id": skill, "score": 5})
        self.store.add_note(ava["id"], {"text": "Spring note", "category": "top"})
        self.store.add_measurements(ava["id"], {"date": "2021-03-01", "values": {"exit_velo": 58}}, None, "Coach")
        self.store.update_stats(ava["id"], {"ab": 3, "h": 1})
        self.store.update_player(ava["id"], {"number": 9})

        now = self.store.get_player(ava["id"])
        self.assertEqual(len(now["ratings"]), 2)
        self.assertNotIn("snapshot", now)
        past = self.store.get_player(ava["id"], fall["id"])
        self.assertEqual([r["id"] for r in past["ratings"]], [early["id"]])
        self.assertEqual([n["text"] for n in past["notes"]], ["Fall note"])
        self.assertEqual(past["stats"]["counts"]["ab"], 10)
        self.assertEqual((past["exit_velo"], past["number"]), (50, 4))
        self.assertEqual(past["progress"][0]["current"], 2)
        self.assertEqual(
            past["snapshot"],
            {"team_id": fall["id"], "team_name": "Caps Fall 2026", "as_of": "2020-11-01T00:00:00+00:00", "now_team_name": "Caps Spring 2027"},
        )
        self.assertNotEqual(late["id"], early["id"])
        stayed = self.store.get_player(bea["id"], fall["id"])
        self.assertEqual(stayed["snapshot"]["now_team_name"], "")
        with self.assertRaises(ValueError):
            self.store.get_player(ava["id"], spring["id"])
        with self.assertRaises(KeyError):
            self.store.get_player(ava["id"], "team-missing00")

    def test_promote_team_options_and_validation(self) -> None:
        fall = self.store.add_team({"name": "Fall Team"})
        ava = self.store.add_player({"name": "Ava", "position": "Pitcher", "team_id": fall["id"]})
        bea = self.store.add_player({"name": "Bea", "position": "Catcher", "team_id": fall["id"]})
        self.store.update_stats(ava["id"], {"ab": 10, "h": 4})
        outsider = self.store.add_player({"name": "Zed", "position": "Utility"})

        with self.assertRaises(ValueError):
            self.store.promote_team(fall["id"], {"name": "Fall Team"})
        with self.assertRaises(ValueError):
            self.store.promote_team(fall["id"], {"name": ""})
        with self.assertRaises(ValueError):
            self.store.promote_team(fall["id"], {"name": "Spring", "player_ids": [outsider["id"]]})
        with self.assertRaises(KeyError):
            self.store.promote_team("team-does-not-exist", {"name": "Spring"})

        spring = self.store.promote_team(
            fall["id"], {"name": "Spring Team", "player_ids": [ava["id"]], "reset_stats": False}
        )
        self.assertEqual(spring["player_count"], 1)
        kept = self.store.get_player(ava["id"])
        self.assertEqual(kept["team_id"], spring["id"])
        self.assertEqual(kept["stats"]["counts"]["h"], 4)
        self.assertEqual(self.store.get_player(bea["id"])["team_id"], fall["id"])
        with self.assertRaises(ValueError):
            self.store.promote_team(fall["id"], {"name": "Another Spring"})

    def test_staff_add_list_delete(self) -> None:
        created = self.store.add_staff(
            {
                "name": "  Jamie Fox  ",
                "role": "Assistant Coach",
                "contact": "jamie@example.com",
                "access_level": "Manager",
            }
        )
        self.assertTrue(created["id"].startswith("staff-"))
        self.assertEqual(created["name"], "Jamie Fox")
        self.assertEqual(created["role"], "Assistant Coach")
        self.assertEqual(created["contact"], "jamie@example.com")
        self.assertEqual(created["access_level"], "Manager")
        # Contact is optional.
        plain = self.store.add_staff(
            {"name": "Sam", "role": "Trainer", "access_level": "Read-only"}
        )
        self.assertEqual(plain["contact"], "")
        self.assertEqual(len(self.store.list_staff()), 2)
        self.store.delete_staff(created["id"])
        remaining = self.store.list_staff()
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["name"], "Sam")
        with self.assertRaises(KeyError):
            self.store.delete_staff("staff-does-not-exist")

    def test_staff_validation(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_staff({"name": "  ", "role": "Coach", "access_level": "Full"})
        with self.assertRaises(ValueError):
            self.store.add_staff({"name": "Pat", "role": "", "access_level": "Full"})
        with self.assertRaises(ValueError):
            self.store.add_staff({"name": "Pat", "role": "Coach", "access_level": "Emperor"})

    def test_team_information_set_and_get(self) -> None:
        # There is always a first team, named "My team" until the coach sets it.
        self.assertEqual(self.store.get_team()["name"], "My team")
        self.assertEqual(self.store.get_team()["sport"], "Softball")

        saved = self.store.set_team(
            {
                "name": "  Boston Caps  ",
                "year": "2025",
                "season": "Summer",
                "age_bracket": "12u",
                "play_year": "First year",
            }
        )
        self.assertEqual(saved["name"], "Boston Caps")
        self.assertEqual(saved["year"], "2025")
        self.assertEqual(saved["season"], "Summer")
        self.assertEqual(saved["age_bracket"], "12u")
        self.assertEqual(saved["play_year"], "First year")
        self.assertEqual(self.store.get_team(), saved)

        # Other fields may be cleared; a team always keeps a name.
        cleared = self.store.set_team({})
        self.assertEqual(
            cleared,
            {
                "name": "Boston Caps",
                "year": "",
                "season": "",
                "age_bracket": "",
                "play_year": "",
                "sport": "Softball",
            },
        )

    def test_team_information_validation(self) -> None:
        with self.assertRaises(ValueError):
            self.store.set_team({"season": "Monsoon"})
        with self.assertRaises(ValueError):
            self.store.set_team({"play_year": "Third year"})
        with self.assertRaises(ValueError):
            self.store.set_team({"year": "x" * 21})
        with self.assertRaises(ValueError):
            self.store.set_team({"age_bracket": "9u"})

    def test_drills_add_list_delete(self) -> None:
        player = self.store.add_player({"name": "Sky", "position": "Shortstop"})
        drill = self.store.add_drill(
            player["id"],
            {
                "name": "  Tee work  ",
                "frequency": "3x per week",
                "link": "https://example.com/tee",
            },
        )
        self.assertTrue(drill["id"].startswith("drill-"))
        self.assertEqual(drill["name"], "Tee work")
        self.assertEqual(drill["frequency"], "3x per week")
        self.assertEqual(drill["link"], "https://example.com/tee")

        # Frequency and link are optional.
        plain = self.store.add_drill(player["id"], {"name": "Soft toss"})
        self.assertEqual(plain["frequency"], "")
        self.assertEqual(plain["link"], "")

        detail = self.store.get_player(player["id"])
        self.assertEqual(len(detail["drills"]), 2)

        self.store.delete_drill(player["id"], drill["id"])
        detail = self.store.get_player(player["id"])
        self.assertEqual(len(detail["drills"]), 1)
        self.assertEqual(detail["drills"][0]["name"], "Soft toss")
        with self.assertRaises(KeyError):
            self.store.delete_drill(player["id"], "drill-missing")

    def test_drill_and_note_edits(self) -> None:
        player = self.store.add_player({"name": "Sky", "position": "Shortstop"})
        drill = self.store.add_drill(player["id"], {"name": "Tee work", "frequency": "2x"})
        edited = self.store.update_drill(player["id"], drill["id"], {"name": " Soft toss ", "frequency": "Daily", "link": "https://example.com/s"})
        self.assertEqual((edited["id"], edited["name"], edited["frequency"], edited["link"]), (drill["id"], "Soft toss", "Daily", "https://example.com/s"))
        self.assertEqual(edited["created_at"], drill["created_at"])
        self.assertTrue(edited["updated_at"])
        with self.assertRaises(ValueError):
            self.store.update_drill(player["id"], drill["id"], {"name": ""})
        with self.assertRaises(KeyError):
            self.store.update_drill(player["id"], "drill-missing", {"name": "X"})

        note = self.store.add_note(player["id"], {"text": "Stay low", "category": "top"})
        changed = self.store.update_note(note["id"], {"text": "Stay low through the ball", "category": "focus"})
        self.assertEqual((changed["text"], changed["category"]), ("Stay low through the ball", "top"))
        with self.assertRaises(ValueError):
            self.store.update_note(note["id"], {"text": "  "})
        with self.assertRaises(KeyError):
            self.store.update_note("note-missing", {"text": "X"})

    def test_drill_link_must_be_http(self) -> None:
        player = self.store.add_player({"name": "Pat", "position": "Catcher"})
        for bad in ("javascript:alert(1)", "data:text/html,x", "ftp://host/f", "notaurl"):
            with self.assertRaises(ValueError):
                self.store.add_drill(player["id"], {"name": "X", "link": bad})
        # http and https are both accepted.
        ok = self.store.add_drill(
            player["id"], {"name": "Y", "link": "http://example.com"}
        )
        self.assertEqual(ok["link"], "http://example.com")

    def test_drill_name_required_and_max_ten(self) -> None:
        player = self.store.add_player({"name": "Max", "position": "Utility"})
        with self.assertRaises(ValueError):
            self.store.add_drill(player["id"], {"name": "   "})
        for i in range(10):
            self.store.add_drill(player["id"], {"name": f"Drill {i}"})
        with self.assertRaises(ValueError):
            self.store.add_drill(player["id"], {"name": "Overflow"})

    def test_activity_add_list_and_cap(self) -> None:
        player = self.store.add_player({"name": "Riley", "position": "Pitcher"})
        entry = self.store.add_activity(
            player["id"], {"text": "  Reviewed drill: Tee work  "}
        )
        self.assertTrue(entry["id"].startswith("act-"))
        self.assertEqual(entry["text"], "Reviewed drill: Tee work")
        detail = self.store.get_player(player["id"])
        self.assertEqual(len(detail["activity"]), 1)
        self.assertEqual(detail["activity"][0]["text"], "Reviewed drill: Tee work")

        # Text is required.
        with self.assertRaises(ValueError):
            self.store.add_activity(player["id"], {"text": "   "})

        # The log is capped at MAX_ACTIVITY most-recent entries per player.
        for i in range(app.MAX_ACTIVITY + 5):
            self.store.add_activity(player["id"], {"text": f"open {i}"})
        detail = self.store.get_player(player["id"])
        self.assertEqual(len(detail["activity"]), app.MAX_ACTIVITY)

    def test_activity_removed_with_player(self) -> None:
        player = self.store.add_player({"name": "Sam", "position": "Catcher"})
        self.store.add_activity(player["id"], {"text": "open a"})
        self.store.delete_player(player["id"])
        self.assertEqual(self.store.data["activity"], [])

    def test_save_writes_timestamped_backups(self) -> None:
        self.store.add_player({"name": "Backup One", "position": "Catcher"})
        self.store.add_player({"name": "Backup Two", "position": "Pitcher"})
        backups = list((Path(self.tmp.name) / "data_backups").glob("data-*.json"))
        # Each save creates a snapshot; two players means at least two snapshots.
        self.assertGreaterEqual(len(backups), 2)

    def test_recovers_roster_when_data_file_deleted(self) -> None:
        self.store.add_player({"name": "Allison Harrop", "position": "Shortstop"})
        self.store.add_player({"name": "Whitney Wallace", "position": "Center Field"})
        # Simulate an accidental deletion of the main data file.
        (Path(self.tmp.name) / "data.json").unlink()

        # A fresh store must recover the roster from the newest backup instead
        # of coming up empty.
        recovered = app.Store(Path(self.tmp.name) / "data.json")
        names = {p["name"] for p in recovered.list_players()}
        self.assertIn("Allison Harrop", names)
        self.assertIn("Whitney Wallace", names)
        # Recovery also re-materializes the main data file.
        self.assertTrue((Path(self.tmp.name) / "data.json").exists())

    def test_recovers_from_corrupt_data_file(self) -> None:
        self.store.add_player({"name": "Robin Vale", "position": "Utility"})
        (Path(self.tmp.name) / "data.json").write_text("{ not valid json", encoding="utf-8")
        recovered = app.Store(Path(self.tmp.name) / "data.json")
        names = {p["name"] for p in recovered.list_players()}
        self.assertIn("Robin Vale", names)

    def test_staff_password_set_and_clear(self) -> None:
        member = self.store.add_staff(
            {"name": "Pat", "role": "Coach", "access_level": "Full"}
        )
        # New staff have no password, and the hash never appears in the view.
        self.assertFalse(member["has_password"])
        self.assertNotIn("password_hash", member)

        updated = self.store.set_staff_password(member["id"], "secret1")
        self.assertTrue(updated["has_password"])
        self.assertNotIn("password_hash", updated)

        listed = self.store.list_staff()[0]
        self.assertTrue(listed["has_password"])
        self.assertNotIn("password_hash", listed)

        cleared = self.store.clear_staff_password(member["id"])
        self.assertFalse(cleared["has_password"])

        # Too-short passwords are rejected and unknown ids raise KeyError.
        with self.assertRaises(ValueError):
            self.store.set_staff_password(member["id"], "no")
        with self.assertRaises(KeyError):
            self.store.set_staff_password("staff-missing", "secret1")

    def test_rejects_bad_jersey(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_player({"name": "Pat", "position": "Utility", "number": 100})

    def test_rating_note_progress_and_delete(self) -> None:
        skill = self.store.add_skill("Slapping")
        player = self.store.add_player({"name": "Riley", "position": "Utility"})
        first = self.store.add_rating(
            player["id"], {"skill_id": skill["id"], "score": 2}
        )
        self.assertEqual(first["score"], 2)
        self.store.add_rating(player["id"], {"skill_id": skill["id"], "score": 4})
        note = self.store.add_note(player["id"], {"text": "Stay short to the ball."})
        detail = self.store.get_player(player["id"])
        slap = next(item for item in detail["progress"] if item["skill_id"] == skill["id"])
        self.assertEqual(slap["first"], 2)
        self.assertEqual(slap["current"], 4)
        self.assertEqual(slap["delta"], 2)
        self.assertEqual(len(detail["notes"]), 1)
        self.assertEqual(detail["notes"][0]["text"], "Stay short to the ball.")
        # Notes default to the "focus" category when none is given.
        self.assertEqual(detail["notes"][0]["category"], "focus")
        self.store.delete_note(note["id"])
        self.store.delete_player(player["id"])
        with self.assertRaises(KeyError):
            self.store.get_player(player["id"])

    def test_note_categories(self) -> None:
        player = self.store.add_player({"name": "Sky", "position": "Utility"})
        top = self.store.add_note(
            player["id"], {"text": "Great glove work.", "category": "top"}
        )
        focus = self.store.add_note(
            player["id"], {"text": "Work on plate discipline.", "category": "focus"}
        )
        profile = self.store.add_note(
            player["id"], {"text": "Bat speed is up.", "category": "profile"}
        )
        self.assertEqual(top["category"], "top")
        self.assertEqual(focus["category"], "focus")
        self.assertEqual(profile["category"], "profile")
        detail = self.store.get_player(player["id"])
        cats = {note["text"]: note["category"] for note in detail["notes"]}
        self.assertEqual(cats["Great glove work."], "top")
        self.assertEqual(cats["Work on plate discipline."], "focus")
        self.assertEqual(cats["Bat speed is up."], "profile")

    def test_rejects_unknown_note_category(self) -> None:
        player = self.store.add_player({"name": "Robin", "position": "Utility"})
        with self.assertRaises(ValueError):
            self.store.add_note(player["id"], {"text": "Hi", "category": "bogus"})

    def test_alarm_targets_all_or_specific_player(self) -> None:
        one = self.store.add_player({"name": "Ann", "position": "Pitcher"})
        two = self.store.add_player({"name": "Bea", "position": "Catcher"})
        broadcast = self.store.add_alarm({"text": "Practice at 5", "target": "all"})
        direct = self.store.add_alarm({"text": "See me", "target": one["id"]})
        self.assertEqual(broadcast["target"], "all")
        self.assertEqual(direct["target_name"], "Ann")

        # Everyone sees the broadcast; only Ann sees the direct alarm.
        ann = self.store.alarms_for_player(one["id"])
        bea = self.store.alarms_for_player(two["id"])
        self.assertEqual({a["text"] for a in ann}, {"Practice at 5", "See me"})
        self.assertEqual({a["text"] for a in bea}, {"Practice at 5"})
        self.assertTrue(all(a["read"] is False for a in ann))

        # Marking read is per player and does not leak into stored payloads.
        self.store.mark_alarm_read(broadcast["id"], one["id"])
        ann = self.store.alarms_for_player(one["id"])
        by_text = {a["text"]: a for a in ann}
        self.assertTrue(by_text["Practice at 5"]["read"])
        self.assertFalse(by_text["See me"]["read"])
        # Bea's copy of the broadcast is still unread.
        self.assertFalse(self.store.alarms_for_player(two["id"])[0]["read"])
        for a in self.store.list_alarms():
            self.assertNotIn("read", a)

    def test_alarm_rejects_unknown_target(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_alarm({"text": "Hi", "target": "player-does-not-exist"})

    def test_mark_all_alarms_read(self) -> None:
        player = self.store.add_player({"name": "Cy", "position": "Utility"})
        self.store.add_alarm({"text": "A", "target": "all"})
        self.store.add_alarm({"text": "B", "target": player["id"]})
        self.store.mark_all_alarms_read(player["id"])
        self.assertTrue(all(a["read"] for a in self.store.alarms_for_player(player["id"])))

    def test_message_audiences(self) -> None:
        player = self.store.add_player({"name": "Dee", "position": "Shortstop"})
        other = self.store.add_player({"name": "Eve", "position": "Catcher"})
        staff = self.store.add_staff(
            {"name": "Coach Kay", "role": "Assistant", "access_level": "Full"}
        )
        self.store.add_message({"body": "Go team", "audience": "team"})
        self.store.add_message({"body": "Staff sync", "audience": "staff"})
        self.store.add_message(
            {"body": "For Dee", "audience": "player", "recipient_id": player["id"]}
        )
        self.store.add_message(
            {"body": "Hi Kay", "audience": "staff_member", "recipient_id": staff["id"]}
        )
        # Dee sees the team message and her direct message; not staff or Eve's.
        dee = {m["body"] for m in self.store.messages_for_player(player["id"])}
        self.assertEqual(dee, {"Go team", "For Dee"})
        eve = {m["body"] for m in self.store.messages_for_player(other["id"])}
        self.assertEqual(eve, {"Go team"})
        # Coach outbox has all four.
        self.assertEqual(len(self.store.list_messages()), 4)

    def test_message_rejects_invalid(self) -> None:
        with self.assertRaises(ValueError):
            self.store.add_message({"body": "x", "audience": "nobody"})
        with self.assertRaises(ValueError):
            self.store.add_message(
                {"body": "x", "audience": "player", "recipient_id": "player-missing0"}
            )

    def test_deleting_player_removes_their_alarms_and_messages(self) -> None:
        player = self.store.add_player({"name": "Fin", "position": "Utility"})
        keep = self.store.add_player({"name": "Gus", "position": "Pitcher"})
        broadcast = self.store.add_alarm({"text": "All", "target": "all"})
        self.store.add_alarm({"text": "Direct", "target": player["id"]})
        self.store.mark_alarm_read(broadcast["id"], player["id"])
        self.store.add_message(
            {"body": "For Fin", "audience": "player", "recipient_id": player["id"]}
        )
        self.store.add_message({"body": "Team", "audience": "team"})
        self.store.delete_player(player["id"])
        # The direct alarm/message are gone; broadcasts remain for others.
        alarms = self.store.list_alarms()
        self.assertEqual({a["text"] for a in alarms}, {"All"})
        self.assertNotIn(player["id"], alarms[0].get("reads", []))
        messages = self.store.list_messages()
        self.assertEqual({m["body"] for m in messages}, {"Team"})
        self.assertEqual(self.store.messages_for_player(keep["id"]), self.store.messages_for_player(keep["id"]))

    def test_deleting_staff_removes_their_messages(self) -> None:
        staff = self.store.add_staff(
            {"name": "Hal", "role": "Assistant", "access_level": "Full"}
        )
        self.store.add_message(
            {"body": "Hi Hal", "audience": "staff_member", "recipient_id": staff["id"]}
        )
        self.store.add_message({"body": "All staff", "audience": "staff"})
        self.store.delete_staff(staff["id"])
        self.assertEqual({m["body"] for m in self.store.list_messages()}, {"All staff"})

    def test_message_to_several_staff(self) -> None:
        kay = self.store.add_staff({"name": "Kay", "role": "Assistant", "access_level": "Full"})
        lou = self.store.add_staff({"name": "Lou", "role": "Pitching", "access_level": "Full"})
        both = self.store.add_message({"body": "Lineup?", "audience": "staff_members", "recipient_ids": [kay["id"], lou["id"], kay["id"]]})
        self.assertEqual((both["audience"], both["recipient_ids"], both["recipient_name"]), ("staff_members", [kay["id"], lou["id"]], "Kay, Lou"))
        one = self.store.add_message({"body": "Just Kay", "audience": "staff_members", "recipient_ids": [kay["id"]]})
        self.assertEqual((one["audience"], one["recipient_id"]), ("staff_member", kay["id"]))
        for bad in ([], ["staff-missing0"], "nope"):
            with self.assertRaises(ValueError):
                self.store.add_message({"body": "x", "audience": "staff_members", "recipient_ids": bad})
        player = self.store.add_player({"name": "Dee", "position": "Shortstop"})
        self.assertEqual(self.store.messages_for_player(player["id"]), [])
        self.store.delete_staff(kay["id"])
        bodies = {m["body"]: m for m in self.store.list_messages()}
        self.assertEqual(set(bodies), {"Lineup?"})
        self.assertEqual(bodies["Lineup?"]["recipient_ids"], [lou["id"]])
        self.store.delete_staff(lou["id"])
        self.assertEqual(self.store.list_messages(), [])

    def test_staff_board_read_receipts(self) -> None:
        kay = self.store.add_staff({"name": "Kay", "role": "Assistant", "access_level": "Full"})
        lou = self.store.add_staff({"name": "Lou", "role": "Pitching", "access_level": "Full"})
        kay_key, lou_key = f"staff:{kay['id']}", f"staff:{lou['id']}"
        post = self.store.add_message({"body": "Practice plan #3", "audience": "staff"}, by="Kay", by_key=kay_key)
        legacy = self.store.add_message({"body": "Old post", "audience": "staff"}, by="Coach")

        def view(viewer: str, msg_id: str) -> dict:
            return next(m for m in self.store.list_messages(viewer=viewer) if m["id"] == msg_id)

        mine = view(kay_key, post["id"])
        self.assertEqual((mine["read_count"], mine["recipient_count"], mine["read_names"]), (0, 2, []))
        self.assertTrue(mine["mine"] and mine["viewer_read"])
        self.assertNotIn("staff_reads", mine)
        self.assertNotIn("created_by_key", mine)
        self.assertFalse(view(lou_key, post["id"])["viewer_read"])

        self.store.mark_staff_messages_read(lou_key, post["id"])
        self.assertTrue(view(lou_key, post["id"])["viewer_read"])
        self.assertFalse(view(lou_key, legacy["id"])["viewer_read"])
        self.assertEqual(view(kay_key, post["id"])["read_names"], ["Lou"])

        # Marking every post read; the coach wrote the older one, so it goes to the two staff.
        self.store.mark_staff_messages_read("coach")
        self.store.mark_staff_messages_read(kay_key)
        self.assertEqual(view(kay_key, post["id"])["read_names"], ["Coach", "Lou"])
        old = view("coach", legacy["id"])
        self.assertTrue(old["mine"])
        self.assertEqual((old["read_count"], old["recipient_count"]), (1, 2))
        # Unknown viewers are ignored.
        self.store.mark_staff_messages_read("staff:nobody")
        self.assertEqual(view(kay_key, post["id"])["read_count"], 2)

    def test_archiving_sent_messages(self) -> None:
        player = self.store.add_player({"name": "Dee", "position": "Shortstop"})
        message = self.store.add_message({"body": "Go team", "audience": "team"})
        self.store.set_message_pinned(message["id"], True)
        archived = self.store.set_message_archived(message["id"], True)
        self.assertTrue(archived["staff_archived"])
        self.assertFalse(archived["pinned"])
        self.assertTrue(self.store.list_messages()[0]["staff_archived"])
        family = self.store.messages_for_player(player["id"])[0]
        self.assertNotIn("staff_archived", family)
        self.assertFalse(family["archived"])
        self.assertNotIn("staff_archived", self.store.set_message_archived(message["id"], False))
        with self.assertRaises(ValueError):
            self.store.set_message_archived(message["id"], "yes")
        with self.assertRaises(KeyError):
            self.store.set_message_archived("msg-missing000", True)

    def test_rejects_invalid_score(self) -> None:
        skill = self.store.add_skill("Pop time")
        player = self.store.add_player({"name": "Casey", "position": "Catcher"})
        with self.assertRaises(ValueError):
            self.store.add_rating(player["id"], {"skill_id": skill["id"], "score": 6})

    def test_accepts_half_step_scores(self) -> None:
        skill = self.store.add_skill("Slap")
        player = self.store.add_player({"name": "Dana", "position": "Utility"})
        first = self.store.add_rating(player["id"], {"skill_id": skill["id"], "score": 2})
        self.assertEqual(first["score"], 2)
        half = self.store.add_rating(player["id"], {"skill_id": skill["id"], "score": 3.5})
        self.assertEqual(half["score"], 3.5)
        detail = self.store.get_player(player["id"])
        entry = next(item for item in detail["progress"] if item["skill_id"] == skill["id"])
        self.assertEqual(entry["current"], 3.5)
        self.assertEqual(entry["delta"], 1.5)
        # Whole numbers stay ints, not floats.
        whole = self.store.add_rating(player["id"], {"skill_id": skill["id"], "score": 4})
        self.assertIsInstance(whole["score"], int)

    def test_rejects_non_half_step_scores(self) -> None:
        skill = self.store.add_skill("Bunt")
        player = self.store.add_player({"name": "Pat", "position": "Utility"})
        for bad in (3.3, 0.5, 5.5, 0):
            with self.assertRaises(ValueError):
                self.store.add_rating(player["id"], {"skill_id": skill["id"], "score": bad})

    def test_seed_demo_only_once(self) -> None:
        self.store.seed_demo_if_empty()
        self.store.seed_demo_if_empty()
        self.assertEqual(len(self.store.list_players()), 2)
        self.assertEqual(len(self.store.list_skills()), len(app.DEFAULT_SKILLS))
        alex = next(
            player for player in self.store.list_players() if player["name"] == "Alex Rivera"
        )
        fielding = next(
            item
            for item in self.store.get_player(alex["id"])["progress"]
            if item["skill_name"] == "Fielding"
        )
        self.assertEqual(fielding["first"], 3)
        self.assertEqual(fielding["current"], 4)
        self.assertEqual(fielding["delta"], 1)
        alex_stats = self.store.get_player(alex["id"])["stats"]
        self.assertEqual(alex_stats["computed"]["avg"], 0.375)
        self.assertEqual(alex_stats["computed"]["obp"], 0.444)
        self.assertEqual(alex_stats["computed"]["slg"], 0.625)
        self.assertEqual(alex_stats["computed"]["ops"], 1.069)
        self.assertEqual(alex_stats["computed"]["fpct"], 0.952)

    def test_gamechanger_stats_compute_and_validate(self) -> None:
        player = self.store.add_player({"name": "Riley", "position": "Utility"})
        empty = self.store.get_player(player["id"])["stats"]
        self.assertEqual(empty["computed"]["avg"], None)
        self.assertEqual(empty["computed"]["tc"], 0)
        self.assertEqual(
            next(item["display"] for item in empty["offense"] if item["key"] == "avg"),
            "—",
        )
        updated = self.store.update_stats(
            player["id"],
            {
                "ab": 32,
                "h": 12,
                "doubles": 3,
                "triples": 1,
                "hr": 1,
                "bb": 3,
                "hbp": 1,
                "sf": 0,
                "po": 18,
                "a": 22,
                "e": 2,
                "secret": "ignore-me",
            },
        )
        self.assertEqual(updated["counts"]["ab"], 32)
        self.assertNotIn("secret", updated["counts"])
        self.assertEqual(updated["computed"]["avg"], 0.375)
        self.assertEqual(updated["computed"]["tb"], 20)
        self.assertEqual(updated["computed"]["xbh"], 5)
        self.assertEqual(updated["computed"]["tc"], 42)
        self.assertEqual(
            next(item["display"] for item in updated["offense"] if item["key"] == "avg"),
            ".375",
        )
        with self.assertRaises(ValueError):
            self.store.update_stats(player["id"], {"ab": -1})
        with self.assertRaises(ValueError):
            self.store.update_stats(player["id"], {"h": 10000})

    def test_pitches_seen_and_per_pa(self) -> None:
        player = self.store.add_player({"name": "Blake", "position": "Utility"})
        # Pitches seen is an editable offense count; P/PA is derived from PA.
        updated = self.store.update_stats(
            player["id"], {"pa": 8, "pitches": 30}
        )
        self.assertEqual(updated["counts"]["pitches"], 30)
        self.assertEqual(updated["computed"]["p_pa"], 3.75)
        self.assertEqual(
            next(i["display"] for i in updated["offense"] if i["key"] == "pitches"),
            "30",
        )
        self.assertEqual(
            next(i["display"] for i in updated["offense"] if i["key"] == "p_pa"),
            "3.75",
        )
        # With no plate appearances, P/PA is undefined and shows a dash.
        zeroed = self.store.update_stats(player["id"], {"pa": 0, "pitches": 5})
        self.assertIsNone(zeroed["computed"]["p_pa"])
        self.assertEqual(
            next(i["display"] for i in zeroed["offense"] if i["key"] == "p_pa"),
            "—",
        )

    def test_preview_and_import_gamechanger_roster(self) -> None:
        csv_text = (
            "#,Roster,GP,PA,AB,H\n"
            '7,"Rivera, Alex",10,36,32,12\n'
            "21,Jordan Blake,10,28,24,6\n"
            ",Team,10,64,56,18\n"
        )
        preview = self.store.import_roster({"text": csv_text, "preview": True})
        self.assertEqual(len(preview["players"]), 2)
        self.assertEqual(preview["players"][0]["name"], "Rivera, Alex")
        self.assertEqual(preview["players"][0]["number"], 7)
        self.assertEqual(preview["players"][0]["position"], "Utility")
        self.assertEqual(self.store.list_players(), [])

        result = self.store.import_roster({"text": csv_text, "preview": False})
        self.assertEqual(len(result["imported"]), 2)
        self.assertEqual(len(self.store.list_players()), 2)
        duplicate = self.store.import_roster({"text": csv_text, "preview": True})
        self.assertEqual(duplicate["players"], [])
        self.assertEqual(len(duplicate["skipped"]), 2)
        self.assertTrue(all("already on the roster" in row["reason"] for row in duplicate["skipped"]))

    def test_import_pasted_roster_with_positions(self) -> None:
        result = self.store.import_roster(
            {
                "text": "7,Alex Rivera,SS\n21,Jordan Blake,P\nTaylor Brooks",
                "preview": False,
            }
        )
        self.assertEqual(len(result["imported"]), 3)
        players = {player["name"]: player for player in self.store.list_players()}
        self.assertEqual(players["Alex Rivera"]["position"], "Shortstop")
        self.assertEqual(players["Jordan Blake"]["position"], "Pitcher")
        self.assertEqual(players["Taylor Brooks"]["position"], "Utility")

    GC_STATS_CSV = (
        ",,,Batting,,,,,,,,,,,,,,,,,,,Pitching,,,,,Fielding,,,,,\n"
        "Number,Last,First,GP,PA,AB,AVG,H,2B,3B,HR,RBI,R,BB,SO,HBP,SAC,SF,SB,CS,PS,PS/PA,"
        "GP,IP,H,BB,SO,TC,A,PO,FPCT,E,DP\n"
        "7,Rivera,Alex,12,40,35,.400,14,3,0,1,9,10,4,5,1,0,0,5,1,150,3.75,"
        "2,3.1,4,2,3,30,10,18,.933,2,1\n"
        "21,Blake,Jordan,12,30,26,.231,6,1,0,0,2,3,3,8,1,0,0,1,0,110,3.67,"
        "10,40.2,35,12,44,15,5,9,.933,1,0\n"
        "99,Nobody,Pat,1,1,1,.000,0,0,0,0,0,0,0,1,0,0,0,0,0,4,4,-,-,-,-,-,-,-,-,-,-,-\n"
        "Team,,,12,70,61,.328,20,4,0,1,11,13,7,13,2,0,0,6,1,260,3.7,"
        "12,44,39,14,47,45,15,27,.933,3,1\n"
        "\n"
        "Glossary,,,\n"
    )

    def test_stats_import_reads_batting_and_fielding_groups(self) -> None:
        alex = self.store.add_player({"name": "Alex Rivera", "position": "Shortstop", "number": 7})
        jordan = self.store.add_player({"name": "Jordan Blake", "position": "Pitcher", "number": 21})
        self.store.update_stats(alex["id"], {"inn": 48, "gp": 3})

        preview = self.store.import_stats({"text": self.GC_STATS_CSV, "preview": True})
        self.assertNotIn("INN", preview["columns"])
        self.assertEqual([m["player_name"] for m in preview["matches"]], ["Alex Rivera", "Jordan Blake"])
        self.assertEqual([row["name"] for row in preview["unmatched"]], ["Pat Nobody"])
        self.assertEqual(preview["updated"], [])
        self.assertEqual(self.store.get_player(alex["id"])["stats"]["counts"]["gp"], 3)

        result = self.store.import_stats({"text": self.GC_STATS_CSV, "preview": False})
        self.assertEqual(result["updated"], [alex["id"], jordan["id"]])
        counts = self.store.get_player(alex["id"])["stats"]["counts"]
        # Batting H/SO, not the pitching columns with the same names.
        self.assertEqual((counts["h"], counts["so"], counts["pitches"]), (14, 5, 150))
        self.assertEqual((counts["po"], counts["a"], counts["e"], counts["dp"]), (18, 10, 2, 1))
        # Innings played is not in the export, so the saved value is kept.
        self.assertEqual(counts["inn"], 48)
        self.assertEqual(self.store.get_player(jordan["id"])["stats"]["counts"]["so"], 8)

    def test_stats_import_matches_on_name_and_jersey_number(self) -> None:
        alex = self.store.add_player({"name": "Alex Rivera", "position": "Shortstop", "number": 7})
        allison = self.store.add_player({"name": "Allison Harrop", "position": "Pitcher", "number": 7})
        jordan = self.store.add_player({"name": "Jordan Blake", "position": "Pitcher", "number": 21})
        casey = self.store.add_player({"name": "Casey Lee", "position": "Catcher"})
        text = (
            "#,Player,AB,H\n"
            '7,"Rivera, Alex",10,4\n'
            "7,Allison Harrop,12,5\n"
            "7,Pat Nobody,3,1\n"
            "12,Jordan Blake,9,3\n"
            "4,Casey Lee,6,2\n"
        )
        result = self.store.import_stats({"text": text, "preview": False})
        self.assertEqual(
            sorted(m["player_id"] for m in result["matches"]),
            sorted([alex["id"], allison["id"], casey["id"]]),
        )
        counts = lambda p: self.store.get_player(p["id"])["stats"]["counts"]
        # Teammates sharing #7 each get their own row.
        self.assertEqual((counts(alex)["ab"], counts(allison)["ab"]), (10, 12))
        # A shared number alone never matches a different name.
        unmatched = {row["name"]: row["reason"] for row in result["unmatched"]}
        self.assertEqual(unmatched["Pat Nobody"], "Not on the roster")
        # Same name with a different number is reported, not imported.
        self.assertIn("#12 in the file, #21 on the roster", unmatched["Jordan Blake"])
        self.assertEqual(counts(jordan)["ab"], 0)
        # A roster player without a number matches on name alone.
        self.assertEqual(counts(casey)["h"], 2)

    def test_stats_import_same_name_players_need_numbers(self) -> None:
        first = self.store.add_player({"name": "Sam Lee", "position": "Catcher", "number": 4})
        second = self.store.add_player({"name": "Sam Lee", "position": "Pitcher", "number": 9})
        result = self.store.import_stats(
            {"text": "#,Player,AB\n9,Sam Lee,5\n4,Sam Lee,8\n", "preview": False}
        )
        by_id = {m["player_id"]: m["stats"]["ab"] for m in result["matches"]}
        self.assertEqual(by_id, {first["id"]: 8, second["id"]: 5})

        self.store.add_player({"name": "Robin Diaz", "position": "Catcher"})
        self.store.add_player({"name": "Robin Diaz", "position": "Pitcher"})
        result = self.store.import_stats({"text": "#,Player,AB\n3,Robin Diaz,5\n", "preview": True})
        self.assertEqual(result["matches"], [])
        self.assertIn("More than one roster player", result["unmatched"][0]["reason"])

        self.store.add_player({"name": "Kai Park", "position": "Catcher"})
        result = self.store.import_stats(
            {"text": "#,Player,AB\n3,Kai Park,5\n8,Kai Park,6\n", "preview": True}
        )
        self.assertEqual(result["matches"][0]["stats"]["ab"], 5)
        self.assertIn("two jersey numbers", result["skipped"][0]["reason"])

    def test_gamechanger_export_with_catching_innings_and_duplicate_profiles(self) -> None:
        # Mirrors a real GameChanger export: UTF-8 BOM, First/Last columns, a
        # Fielding group whose INN is innings caught and whose Total is innings
        # played, one player listed twice, then Totals and Glossary rows.
        text = (
            '\ufeff"","","","Batting","","","","Fielding","","","","","",""\n'
            '"Number","Last","First","GP","AB","H","SO","PO","E","INN","2B","SB","Total"\n'
            '"4","Shaw","Sam","6","8","2","4","1","4","0.0","3.1","0","16.2"\n'
            '"4","Shaw","Sam","18","24","7","5","2","5","2.0","10.0","1","48.1"\n'
            '"11","Wall","Whit","28","38","13","13","69","2","81.2","0.0","3","84.2"\n'
            '"Totals","","","28","70","22","22","72","11","83.2","13.1","4","149.2"\n'
            '"","","","","","","","","","","","",""\n'
            '"Glossary","","","","","","","","","","","",""\n'
            '"Batting","","","","","","","","","","","",""\n'
        )
        roster = self.store.import_roster({"text": text, "preview": False})
        self.assertEqual(
            [(p["number"], p["name"]) for p in roster["imported"]],
            [(4, "Sam Shaw"), (11, "Whit Wall")],
        )
        self.assertIn("listed more than once", roster["skipped"][0]["reason"])

        result = self.store.import_stats({"text": text, "preview": False})
        self.assertEqual(result["unmatched"], [])
        self.assertEqual(result["skipped"], [])
        shaw, wall = result["matches"]
        self.assertEqual(shaw["rows"], 2)
        # 16⅔ + 48⅓ innings = 65; batting 2B is not the fielding "2B" innings.
        self.assertEqual(
            {k: shaw["stats"][k] for k in ("gp", "ab", "h", "so", "po", "e", "inn")},
            {"gp": 24, "ab": 32, "h": 9, "so": 9, "po": 3, "e": 9, "inn": 65},
        )
        self.assertNotIn("doubles", shaw["stats"])
        self.assertNotIn("sb", shaw["stats"])
        self.assertEqual(wall["stats"]["inn"], 84.2)
        counts = self.store.get_player(wall["player_id"])["stats"]["counts"]
        self.assertEqual((counts["h"], counts["inn"]), (13, 84.2))

    def test_stats_import_rejects_bad_files_and_values(self) -> None:
        self.store.add_player({"name": "Alex Rivera", "position": "Shortstop", "number": 7})
        with self.assertRaises(ValueError):
            self.store.import_stats({"text": "", "preview": True})
        with self.assertRaises(ValueError):
            self.store.import_stats({"text": "Name,Favorite color\nAlex Rivera,Blue\n"})
        with self.assertRaises(ValueError):
            self.store.import_stats({"text": "GP,AB\n1,2\n"})
        result = self.store.import_stats({"text": "Name,AB,H\nAlex Rivera,4,1.5\n"})
        self.assertEqual(result["matches"], [])
        self.assertIn("whole number", result["skipped"][0]["reason"])

    def test_stats_import_team_scope_add_players_history_and_undo(self) -> None:
        home = self.store.add_team({"name": "Home 14U", "sport": "Softball"})
        other = self.store.add_team({"name": "Other 16U", "sport": "Softball"})
        alex = self.store.add_player({"name": "Alex Rivera", "position": "Shortstop", "number": 7, "team_id": home["id"]})
        twin = self.store.add_player({"name": "Alex Rivera", "position": "Pitcher", "number": 7, "team_id": other["id"]})
        self.store.update_stats(alex["id"], {"ab": 10, "h": 3})
        text = "#,Player,AB,H\n7,Alex Rivera,20,8\n9,New Kid,5,2\n"

        preview = self.store.import_stats({"text": text, "preview": True, "team_id": home["id"]})
        self.assertEqual([m["player_id"] for m in preview["matches"]], [alex["id"]])
        self.assertEqual((preview["matches"][0]["before"]["ab"], preview["matches"][0]["stats"]["ab"]), (10, 20))
        self.assertEqual(preview["unmatched"][0]["name"], "New Kid")
        self.assertTrue(preview["unmatched"][0]["can_add"])
        self.assertNotIn("stats", preview["unmatched"][0])
        self.assertIsNone(preview["import"])
        with self.assertRaises(ValueError):
            self.store.import_stats({"text": text, "preview": True, "team_id": home["id"], "add": [99]})

        result = self.store.import_stats(
            {"text": text, "preview": False, "team_id": home["id"], "add": [3], "file_name": "export.csv"},
            "Morgan",
        )
        self.assertEqual(result["updated"], [alex["id"]])
        self.assertEqual(len(result["added"]), 1)
        kid = self.store.get_player(result["added"][0])
        self.assertEqual((kid["name"], kid["number"], kid["team_id"]), ("New Kid", 9, home["id"]))
        self.assertEqual(kid["stats"]["counts"]["h"], 2)
        self.assertEqual(self.store.get_player(twin["id"])["stats"]["counts"]["ab"], 0)
        log = self.store.stats_imports()
        self.assertEqual(
            {k: log[0][k] for k in ("by", "team_name", "file_name", "updated", "added", "can_undo")},
            {"by": "Morgan", "team_name": "Home 14U", "file_name": "export.csv", "updated": 1, "added": 1, "can_undo": True},
        )

        second = self.store.import_stats({"text": "#,Player,AB\n7,Alex Rivera,25\n", "preview": False, "team_id": home["id"]})
        with self.assertRaises(ValueError):
            self.store.undo_stats_import(log[0]["id"])
        self.assertEqual(self.store.undo_stats_import(second["import"]["id"])["restored"], 1)
        self.assertEqual(self.store.get_player(alex["id"])["stats"]["counts"]["ab"], 20)

        undone = self.store.undo_stats_import(log[0]["id"])
        self.assertEqual((undone["restored"], undone["removed"]), (1, 1))
        self.assertEqual(self.store.get_player(alex["id"])["stats"]["counts"]["ab"], 10)
        with self.assertRaises(KeyError):
            self.store.get_player(kid["id"])
        self.assertFalse(any(e["can_undo"] for e in self.store.stats_imports()))
        with self.assertRaises(ValueError):
            self.store.undo_stats_import(log[0]["id"])

        third = self.store.import_stats({"text": "#,Player,AB\n7,Alex Rivera,30\n", "preview": False, "team_id": home["id"]})
        self.store.update_stats(alex["id"], {"ab": 31})
        with self.assertRaisesRegex(ValueError, "Alex Rivera"):
            self.store.undo_stats_import(third["import"]["id"])

    def test_stats_import_points_to_team_the_players_are_on(self) -> None:
        fall = self.store.add_team({"name": "Alpha-2033-Harrop-Fall", "sport": "Softball"})
        spring = self.store.add_team({"name": "Alpha-2033 Harrop", "sport": "Softball"})
        for number, name in ((7, "Allison Harrop"), (27, "Audrey Krystofiak")):
            self.store.add_player({"name": name, "position": "Shortstop", "number": number, "team_id": spring["id"]})
        text = "Number,Last,First,GP,AB,H\n7,Harrop,Allison,29,39,12\n27,Krystofiak,Audrey,28,36,10\n99,Walls,Libby,27,42,11\n"
        result = self.store.import_stats({"text": text, "preview": True, "team_id": fall["id"]})
        self.assertEqual(result["matches"], [])
        self.assertEqual(result["suggested_team"], {"id": spring["id"], "name": "Alpha-2033 Harrop", "players": 2})
        self.assertEqual([u.get("elsewhere") for u in result["unmatched"]], ["Alpha-2033 Harrop", "Alpha-2033 Harrop", None])
        right = self.store.import_stats({"text": text, "preview": True, "team_id": spring["id"]})
        self.assertEqual((len(right["matches"]), right["suggested_team"]), (2, None))

    def test_stats_import_into_past_season_updates_saved_stats(self) -> None:
        spring = self.store.add_team({"name": "Alpha-2033 Harrop", "sport": "Softball"})
        alex = self.store.add_player({"name": "Alex Rivera", "position": "Shortstop", "number": 7, "team_id": spring["id"]})
        sam = self.store.add_player({"name": "Sam Lee", "position": "Catcher", "number": 9, "team_id": spring["id"]})
        self.store.update_stats(alex["id"], {"gp": 5, "ab": 10, "h": 3})
        fall = self.store.promote_team(spring["id"], {"name": "Alpha-2033 Harrop Fall", "sport": "Softball"})
        self.store.update_stats(alex["id"], {"gp": 2, "ab": 4, "h": 1})
        self.store.update_player(alex["id"], {"number": 12})

        text = "Number,Last,First,GP,AB,H\n7,Rivera,Alex,20,60,21\n9,Lee,Sam,18,50,12\n4,Shaw,Sawyer,10,20,5\n"
        preview = self.store.import_stats({"text": text, "preview": True, "team_id": spring["id"]})
        self.assertTrue(preview["past_season"])
        self.assertEqual([m["player_name"] for m in preview["matches"]], ["Alex Rivera", "Sam Lee"])
        self.assertEqual(preview["matches"][0]["before"]["ab"], 10)
        self.assertEqual([(u["name"], u["can_add"]) for u in preview["unmatched"]], [("Sawyer Shaw", False)])
        with self.assertRaises(ValueError):
            self.store.import_stats({"text": text, "preview": False, "team_id": spring["id"], "add": [4]})

        self.store.import_stats({"text": text, "preview": False, "team_id": spring["id"]})
        self.assertEqual(self.store.get_player(alex["id"])["stats"]["counts"]["ab"], 4)
        self.assertEqual(self.store.get_player(alex["id"], spring["id"])["stats"]["counts"]["ab"], 60)
        self.assertEqual(self.store.get_player(sam["id"], spring["id"])["stats"]["counts"]["ab"], 50)
        self.assertEqual(len(self.store.get_player(sam["id"])["stats_history"]), 1)

        latest = self.store.stats_imports()[0]
        self.store.undo_stats_import(latest["id"])
        self.assertEqual(self.store.get_player(alex["id"], spring["id"])["stats"]["counts"]["ab"], 10)
        self.assertEqual(self.store.get_player(sam["id"], spring["id"])["stats"]["counts"]["ab"], 0)
        self.assertEqual(self.store.get_player(alex["id"])["stats"]["counts"]["ab"], 4)
        self.store.restore_stats_import(latest["id"])
        self.assertEqual(self.store.get_player(alex["id"], spring["id"])["stats"]["counts"]["ab"], 60)

        self.store.undo_promote_team(spring["id"])
        self.assertEqual(self.store.get_player(alex["id"])["stats"]["counts"]["ab"], 64)
        self.assertEqual(self.store.get_player(sam["id"])["stats"]["counts"]["ab"], 50)
        self.assertNotEqual(fall["id"], spring["id"])

    def test_reports_carry_past_season_stats_for_cards(self) -> None:
        spring = self.store.add_team({"name": "Alpha-2033 Harrop", "sport": "Softball"})
        alex = self.store.add_player({"name": "Alex Rivera", "position": "Shortstop", "number": 7, "team_id": spring["id"]})
        self.store.update_stats(alex["id"], {"gp": 5, "ab": 10, "h": 3})
        self.store.promote_team(spring["id"], {"name": "Alpha-2033 Harrop Fall", "sport": "Softball"})
        self.store.update_stats(alex["id"], {"gp": 2, "ab": 4, "h": 1})
        row = next(p for p in self.store.reports(None, 30)["players"] if p["id"] == alex["id"])
        self.assertEqual((row["stats"]["h"], row["stats"]["avg"]), (1, 0.25))
        past = row["season_stats"][spring["id"]]
        self.assertEqual((past["h"], past["ab"], past["avg"]), (3, 10, 0.3))

    def test_stats_import_restore_earlier_file_and_download(self) -> None:
        team = self.store.add_team({"name": "Home 14U", "sport": "Softball"})
        alex = self.store.add_player({"name": "Alex Rivera", "position": "Shortstop", "number": 7, "team_id": team["id"]})
        first_text = "#,Player,AB,H\n7,Alex Rivera,20,8\n"
        first = self.store.import_stats({"text": first_text, "preview": False, "team_id": team["id"], "file_name": "week1.csv"})
        self.store.import_stats({"text": "#,Player,AB,H\n7,Alex Rivera,30,9\n", "preview": False, "team_id": team["id"], "file_name": "week2.csv"})
        log = self.store.stats_imports()
        self.assertEqual([e["file_name"] for e in log], ["week2.csv", "week1.csv"])
        self.assertEqual([e["can_restore"] for e in log], [False, True])
        self.assertTrue(log[1]["has_file"])
        self.assertNotIn("text", log[1])
        self.assertEqual(self.store.stats_import_file(first["import"]["id"]), ("week1.csv", first_text))

        result = self.store.restore_stats_import(first["import"]["id"], "Morgan")
        self.assertEqual((result["restored"], result["missing"]), (1, 0))
        self.assertEqual(self.store.get_player(alex["id"])["stats"]["counts"]["ab"], 20)
        latest = self.store.stats_imports()[0]
        self.assertEqual((latest["kind"], latest["by"], latest["file_name"], latest["can_undo"]), ("restore", "Morgan", "week1.csv", True))
        self.assertEqual(latest["restored_from_at"], first["import"]["at"])
        self.store.undo_stats_import(latest["id"])
        self.assertEqual(self.store.get_player(alex["id"])["stats"]["counts"]["ab"], 30)
        with self.assertRaises(KeyError):
            self.store.restore_stats_import("statsimport-missing")
        self.store.delete_player(alex["id"])
        with self.assertRaises(ValueError):
            self.store.restore_stats_import(first["import"]["id"])

    def test_import_rejects_empty_and_invalid_rosters(self) -> None:
        with self.assertRaises(ValueError):
            self.store.import_roster({"text": "", "preview": True})
        with self.assertRaises(ValueError):
            self.store.import_roster({"text": "#,Roster\n100,Bad Jersey", "preview": True})
        with self.assertRaises(ValueError):
            self.store.import_roster({"text": "x" * (app.MAX_ROSTER_TEXT_BYTES + 1)})

    def test_admin_password_is_hashed_not_stored_plaintext(self) -> None:
        self.assertIsNone(self.store.ensure_admin_password("s3cret-pass"))
        self.assertTrue(self.store.verify_admin_password("s3cret-pass"))
        self.assertFalse(self.store.verify_admin_password("wrong"))
        record = self.store.data["auth"]["admin"]
        self.assertEqual(record["algo"], "pbkdf2_sha256")
        self.assertGreaterEqual(record["iterations"], 600_000)
        self.assertNotIn("s3cret-pass", json.dumps(record))

    def test_first_start_makes_a_one_time_password(self) -> None:
        generated = self.store.ensure_admin_password(None)
        self.assertRegex(generated, r"^[a-z2-9]{4}-[a-z2-9]{4}-[a-z2-9]{4}$")
        self.assertNotEqual(generated, app.DEFAULT_ADMIN_PASSWORD)
        self.assertTrue(self.store.verify_admin_password(generated))
        self.assertTrue(self.store.admin_setup_needed())
        self.assertNotIn(generated, json.dumps(self.store.data["auth"]))
        # Until the coach chooses one, each start prints a fresh one-time password.
        again = self.store.ensure_admin_password(None)
        self.assertNotEqual(again, generated)
        self.assertFalse(self.store.verify_admin_password(generated))
        self.store.finish_admin_setup("my-own-pass")
        self.assertFalse(self.store.admin_setup_needed())
        self.assertIsNone(self.store.ensure_admin_password(None))
        self.assertTrue(self.store.verify_admin_password("my-own-pass"))

    def test_old_default_password_must_be_replaced(self) -> None:
        self.store.data["auth"] = {"admin": app.hash_password("123")}
        self.assertIsNone(self.store.ensure_admin_password(None))
        self.assertTrue(self.store.admin_setup_needed())
        self.assertTrue(self.store.verify_admin_password("123"))
        for bad in ("123", "short", app.ADMIN_USERNAME):
            with self.assertRaises(ValueError):
                self.store.finish_admin_setup(bad)
        self.store.finish_admin_setup("brand-new-pass")
        self.assertFalse(self.store.verify_admin_password("123"))
        with self.assertRaises(PermissionError):
            self.store.finish_admin_setup("another-pass")

    def test_env_password_skips_setup(self) -> None:
        self.store.ensure_admin_password(None)
        self.assertIsNone(self.store.ensure_admin_password("my-own-pass"))
        self.assertFalse(self.store.admin_setup_needed())
        self.assertTrue(self.store.verify_admin_password("my-own-pass"))
        self.assertIsNone(self.store.ensure_admin_password(None))

    def test_player_login_roundtrip_and_not_leaked(self) -> None:
        player = self.store.add_player({"name": "Sam Lee", "position": "Catcher"})
        self.assertNotIn("password_hash", player)
        self.assertFalse(player["has_login"])
        self.store.set_player_login(player["id"], "samlee", "secret-pass")
        self.assertEqual(
            self.store.find_player_by_login("samlee", "secret-pass"), player["id"]
        )
        # Username match is case-insensitive; wrong password does not match.
        self.assertEqual(
            self.store.find_player_by_login("SamLee", "secret-pass"), player["id"]
        )
        self.assertIsNone(self.store.find_player_by_login("samlee", "nope"))
        self.assertIsNone(self.store.find_player_by_login("nobody", "secret-pass"))
        detail = self.store.get_player(player["id"])
        self.assertTrue(detail["has_login"])
        self.assertEqual(detail["username"], "samlee")
        self.assertNotIn("password_hash", detail)
        # Stored value is a salted PBKDF2 hash, never the plaintext password.
        stored = self.store.data["players"][0]["password_hash"]
        self.assertIsInstance(stored, dict)
        self.assertNotIn("secret-pass", json.dumps(stored))
        self.store.clear_player_login(player["id"])
        self.assertIsNone(self.store.find_player_by_login("samlee", "secret-pass"))

    def test_player_login_validation_and_uniqueness(self) -> None:
        one = self.store.add_player({"name": "Sam Lee", "position": "Catcher"})
        two = self.store.add_player({"name": "Pat Roe", "position": "Utility"})
        self.store.set_player_login(one["id"], "rivera7", "good-pass")
        # Duplicate username (case-insensitive) is rejected.
        with self.assertRaises(ValueError):
            self.store.set_player_login(two["id"], "RIVERA7", "other-pass")
        # Invalid username characters / length are rejected.
        with self.assertRaises(ValueError):
            self.store.set_player_login(two["id"], "ab", "good-pass")
        with self.assertRaises(ValueError):
            self.store.set_player_login(two["id"], "has spaces", "good-pass")
        # Too-short password is rejected.
        with self.assertRaises(ValueError):
            self.store.set_player_login(two["id"], "patroe", "no")
        # The admin username is reserved.
        with self.assertRaises(ValueError):
            self.store.set_player_login(two["id"], app.ADMIN_USERNAME, "good-pass")

    def test_public_player_hides_password_hash(self) -> None:
        player = self.store.add_player({"name": "Pat", "position": "Utility"})
        self.store.set_player_login(player["id"], "patutil", "secret-pass")
        listed = self.store.list_players()
        self.assertTrue(all("password_hash" not in item for item in listed))

    def test_add_player_with_login_credentials(self) -> None:
        player = self.store.add_player(
            {
                "name": "New Kid",
                "position": "Pitcher",
                "username": "newkid",
                "password": "kid-pass",
            }
        )
        self.assertTrue(player["has_login"])
        self.assertEqual(player["username"], "newkid")
        self.assertEqual(
            self.store.find_player_by_login("newkid", "kid-pass"), player["id"]
        )
        # A username with no password (or vice versa) is rejected.
        with self.assertRaises(ValueError):
            self.store.add_player(
                {"name": "Half", "position": "Catcher", "username": "halfonly"}
            )
        # Duplicate usernames are rejected at creation time.
        with self.assertRaises(ValueError):
            self.store.add_player(
                {
                    "name": "Clash",
                    "position": "Catcher",
                    "username": "NEWKID",
                    "password": "other-pass",
                }
            )

    def test_add_staff_with_password(self) -> None:
        member = self.store.add_staff(
            {
                "name": "Coach Kim",
                "role": "Head Coach",
                "access_level": "Full",
                "password": "kim-pass",
            }
        )
        self.assertTrue(member["has_password"])
        self.assertNotIn("password_hash", member)
        found = self.store.find_staff_by_credentials("Coach Kim", "kim-pass")
        self.assertIsNotNone(found)
        self.assertEqual(found["id"], member["id"])

    def test_add_staff_with_username_login(self) -> None:
        member = self.store.add_staff(
            {
                "name": "Kyle Wallace",
                "role": "Assistant Coach",
                "access_level": "Manager",
                "username": "kwallace",
                "password": "manager-pass",
            }
        )
        self.assertEqual(member["username"], "kwallace")
        self.assertTrue(member["has_password"])
        self.assertNotIn("password_hash", member)
        # Sign-in is by username, not the display name.
        by_username = self.store.find_staff_by_credentials("kwallace", "manager-pass")
        self.assertIsNotNone(by_username)
        self.assertEqual(by_username["id"], member["id"])
        self.assertIsNone(
            self.store.find_staff_by_credentials("Kyle Wallace", "manager-pass")
        )

    def test_add_staff_username_must_be_unique(self) -> None:
        self.store.add_player(
            {
                "name": "Rowan",
                "position": "Center Field",
                "username": "shared1",
                "password": "pw12",
            }
        )
        with self.assertRaises(ValueError):
            self.store.add_staff(
                {
                    "name": "Sam",
                    "role": "Coach",
                    "access_level": "Full",
                    "username": "shared1",
                    "password": "staff-pass",
                }
            )
        with self.assertRaises(ValueError):
            self.store.add_staff(
                {
                    "name": "Reserved",
                    "role": "Coach",
                    "access_level": "Full",
                    "username": app.ADMIN_USERNAME,
                    "password": "staff-pass",
                }
            )

    def test_update_staff_access(self) -> None:
        member = self.store.add_staff(
            {"name": "Dana", "role": "Coach", "access_level": "Assistant"}
        )
        updated = self.store.update_staff_access(member["id"], "Manager")
        self.assertEqual(updated["access_level"], "Manager")
        # The change persists on the stored record.
        self.assertEqual(
            self.store._staff_unlocked(member["id"])["access_level"], "Manager"
        )
        with self.assertRaises(ValueError):
            self.store.update_staff_access(member["id"], "Emperor")
        with self.assertRaises(KeyError):
            self.store.update_staff_access("staff-does-not-exist", "Full")

    def test_staff_email_and_phone_fields(self) -> None:
        member = self.store.add_staff({"name": "Kim", "role": "Coach", "access_level": "Full", "email": "kim@example.com", "phone": "916-555-1234"})
        self.assertEqual((member["email"], member["phone"], member["contact"]), ("kim@example.com", "916-555-1234", "kim@example.com · 916-555-1234"))
        updated = self.store.update_staff(member["id"], {"email": "", "phone": "916-555-9999"})
        self.assertEqual((updated["email"], updated["phone"]), ("", "916-555-9999"))
        with self.assertRaises(ValueError):
            self.store.update_staff(member["id"], {"email": "not-an-email", "phone": ""})
        with self.assertRaises(ValueError):
            self.store.update_staff(member["id"], {"email": "", "phone": "call me"})

    def test_older_staff_contact_splits_into_email_and_phone(self) -> None:
        self.assertEqual(app.staff_reach({"contact": "lee@example.com, 555-222-3333"}), ("lee@example.com", "555-222-3333"))
        self.assertEqual(app.staff_reach({"contact": "555-222-3333"}), ("", "555-222-3333"))
        self.assertEqual(app.public_staff({"id": "s1", "name": "Lee", "contact": "lee@example.com"})["email"], "lee@example.com")

    def test_update_staff_contact_and_username(self) -> None:
        member = self.store.add_staff(
            {
                "name": "Morgan",
                "role": "Coach",
                "access_level": "Manager",
                "username": "morgan",
                "password": "pw1234",
            }
        )
        # Email (contact), username, and access level can all be edited in place.
        updated = self.store.update_staff(
            member["id"],
            {
                "contact": "morgan@example.com",
                "username": "mriley",
                "access_level": "Full",
            },
        )
        self.assertEqual(updated["contact"], "morgan@example.com")
        self.assertEqual(updated["username"], "mriley")
        self.assertEqual(updated["access_level"], "Full")
        # The member can now sign in with the new username.
        self.assertIsNotNone(
            self.store.find_staff_by_credentials("mriley", "pw1234")
        )
        self.assertIsNone(self.store.find_staff_by_credentials("morgan", "pw1234"))
        # Only supplied keys change: omit username and it is left untouched.
        again = self.store.update_staff(member["id"], {"contact": "new@example.com"})
        self.assertEqual(again["username"], "mriley")
        self.assertEqual(again["contact"], "new@example.com")
        # Clearing the username falls back to name-based login.
        cleared = self.store.update_staff(member["id"], {"username": ""})
        self.assertNotIn("username", cleared)
        renamed = self.store.update_staff(member["id"], {"name": "Morgan Riley", "role": "Pitching Coach"})
        self.assertEqual((renamed["name"], renamed["role"]), ("Morgan Riley", "Pitching Coach"))
        with self.assertRaises(ValueError):
            self.store.update_staff(member["id"], {"name": "  "})
        with self.assertRaises(ValueError):
            self.store.update_staff(member["id"], {"role": ""})

    def test_update_staff_username_must_be_unique(self) -> None:
        self.store.add_player(
            {
                "name": "Rowan",
                "position": "Center Field",
                "username": "takenname",
                "password": "pw12",
            }
        )
        member = self.store.add_staff(
            {"name": "Sky", "role": "Coach", "access_level": "Full"}
        )
        with self.assertRaises(ValueError):
            self.store.update_staff(member["id"], {"username": "takenname"})
        with self.assertRaises(ValueError):
            self.store.update_staff(member["id"], {"username": app.ADMIN_USERNAME})


class WeekRatingChangeTests(unittest.TestCase):
    NOW = app.datetime(2026, 11, 20, 12, tzinfo=app.timezone.utc)

    def rating(self, skill: str, score: float, days_ago: float) -> dict:
        stamp = self.NOW - app.timedelta(days=days_ago)
        return {"skill_id": skill, "score": score, "created_at": stamp.isoformat()}

    def test_averages_latest_vs_week_ago_across_shared_skills(self) -> None:
        ratings = [
            self.rating("hit", 3, 14),
            self.rating("hit", 3.5, 9),
            self.rating("hit", 4.5, 1),
            self.rating("run", 2, 10),
            self.rating("run", 2, 2),
            # Rated only this week: no prior score, so it does not count.
            self.rating("bunt", 5, 1),
        ]
        change, prior = app.week_rating_change(ratings, now=self.NOW)
        self.assertEqual(change, 0.5)
        self.assertEqual(prior, 2.75)

    def test_drop_and_unchanged(self) -> None:
        down = [self.rating("hit", 4, 8), self.rating("hit", 3.5, 1)]
        self.assertEqual(app.week_rating_change(down, now=self.NOW)[0], -0.5)
        flat = [self.rating("hit", 4, 20)]
        self.assertEqual(app.week_rating_change(flat, now=self.NOW)[0], 0.0)

    def test_no_prior_data(self) -> None:
        self.assertEqual(app.week_rating_change([], now=self.NOW), (None, None))
        recent = [self.rating("hit", 4, 1), {"skill_id": "x", "score": 3, "created_at": "bad"}]
        self.assertEqual(app.week_rating_change(recent, now=self.NOW), (None, None))

    def test_list_and_detail_include_week_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = app.Store(Path(tmp) / "data.json")
            skill = store.add_skill("Hitting")
            rated = store.add_player({"name": "Ava", "position": "Catcher"})
            fresh = store.add_player({"name": "Bea", "position": "Pitcher"})
            old = (app.datetime.now(app.timezone.utc) - app.timedelta(days=10)).isoformat()
            store.data["ratings"].append(
                {"id": "rating-old00001", "player_id": rated["id"], "skill_id": skill["id"],
                 "score": 3, "created_at": old}
            )
            store.add_rating(rated["id"], {"skill_id": skill["id"], "score": 4})
            listed = {p["name"]: p for p in store.list_players()}
            self.assertEqual(listed["Ava"]["week_change"], 1.0)
            self.assertIsNone(listed["Bea"]["week_change"])
            detail = store.get_player(rated["id"])
            self.assertEqual(detail["week_change"], 1.0)
            self.assertEqual(detail["week_prior_avg"], 3.0)
            self.assertNotIn("password_hash", listed["Ava"])


COACH_PASSWORD = "coach-secret-pass"


class HttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.store.ensure_admin_password(COACH_PASSWORD)
        self.server = app.make_server(
            self.store, "127.0.0.1", 0, app.SessionManager(), app.LoginRateLimiter()
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.host, self.port = self.server.server_address[:2]
        self.cookie: str | None = None
        self.csrf: str | None = None
        # Most tests exercise the full app, so start signed in as the coach.
        self.login_coach()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def call(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        raw: bytes | None = None,
    ) -> tuple[int, object | str]:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        headers = {}
        payload = raw
        if body is not None:
            payload = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self.cookie:
            headers["Cookie"] = self.cookie
        if self.csrf and method not in ("GET", "HEAD"):
            headers["X-CSRF-Token"] = self.csrf
        conn.request(method, path, body=payload, headers=headers)
        response = conn.getresponse()
        data = response.read()
        conn.close()
        try:
            return response.status, json.loads(data.decode("utf-8"))
        except json.JSONDecodeError:
            return response.status, data.decode("utf-8", errors="replace")

    def _login(self, body: dict, agree_terms: bool = True) -> tuple[int, object]:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        payload = json.dumps(body).encode("utf-8")
        conn.request("POST", "/api/login", body=payload, headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        data = response.read()
        set_cookie = response.getheader("Set-Cookie")
        conn.close()
        parsed = json.loads(data.decode("utf-8") or "{}")
        if response.status == 200 and set_cookie:
            self.cookie = set_cookie.split(";", 1)[0]
            self.csrf = parsed.get("csrf")
            # Most tests aren't about the first-sign-in agreement step.
            if agree_terms and parsed.get("terms_needed"):
                status, parsed = self.call("POST", "/api/terms/accept", {})
                assert status == 200, parsed
        return response.status, parsed

    def login_coach(self, password: str = COACH_PASSWORD) -> tuple[int, object]:
        return self._login({"username": app.ADMIN_USERNAME, "password": password})

    def login_player(self, username: str, password: str) -> tuple[int, object]:
        return self._login({"username": username, "password": password})

    def login_staff(self, name: str, password: str) -> tuple[int, object]:
        return self._login({"username": name, "password": password})

    def test_one_time_password_only_opens_setup(self) -> None:
        self.call("POST", "/api/logout")
        self.cookie = self.csrf = None
        self.store.data["auth"] = {}
        one_time = self.store.ensure_admin_password(None)
        status, session = self.login_coach(one_time)
        self.assertEqual(status, 200, session)
        self.assertTrue(session["password_setup"])
        status, body = self.call("GET", "/api/players")
        self.assertEqual(status, 403)
        self.assertTrue(body["password_setup"])
        status, again = self.call("GET", "/api/session")
        self.assertTrue(again["password_setup"])
        status, body = self.call("POST", "/api/password/setup", {"password": "123"})
        self.assertEqual(status, 400, body)
        status, body = self.call("POST", "/api/password/setup", {"password": "a-real-password"})
        self.assertEqual(status, 200, body)
        self.assertNotIn("password_setup", body)
        self.assertEqual(self.call("GET", "/api/players")[0], 200)
        self.assertEqual(self.call("POST", "/api/password/setup", {"password": "yet-another-one"})[0], 403)
        self.call("POST", "/api/logout")
        self.assertEqual(self.login_coach(one_time)[0], 401)
        self.assertEqual(self.login_coach("a-real-password")[0], 200)

    def give_player_login(
        self, pid: str, username: str = "player1", password: str = "player-pass"
    ) -> tuple[str, str]:
        """Set a player's sign-in username/password (as the signed-in coach)."""
        status, member = self.call(
            "PUT",
            f"/api/players/{pid}/login",
            {"username": username, "password": password},
        )
        self.assertEqual(status, 200, member)
        return username, password

    def make_staff(self, name: str, access_level: str, password: str) -> str:
        """Create a staff member with a login password (as the signed-in coach)."""
        status, member = self.call(
            "POST",
            "/api/staff",
            {"name": name, "role": "Coach", "access_level": access_level},
        )
        self.assertEqual(status, 201, member)
        status, _ = self.call(
            "PUT", f"/api/staff/{member['id']}/password", {"password": password}
        )
        self.assertEqual(status, 200)
        return member["id"]

    def sign_out(self) -> None:
        self.cookie = None
        self.csrf = None

    def test_staff_access_changes_apply_to_open_sessions(self) -> None:
        self.login_coach()
        staff_id = self.make_staff("Robin", "Read-only", "robin-pass")
        coach = (self.cookie, self.csrf)
        self.sign_out()
        self.login_staff("Robin", "robin-pass")
        robin = (self.cookie, self.csrf)
        status, _ = self.call("POST", "/api/staff", {"name": "X", "role": "Coach", "access_level": "Assistant"})
        self.assertEqual(status, 403)

        self.cookie, self.csrf = coach
        status, _ = self.call("PUT", f"/api/staff/{staff_id}", {"access_level": "Full"})
        self.assertEqual(status, 200)
        self.cookie, self.csrf = robin
        status, added = self.call("POST", "/api/staff", {"name": "X", "role": "Coach", "access_level": "Assistant"})
        self.assertEqual(status, 201, added)

        self.cookie, self.csrf = coach
        status, _ = self.call("DELETE", f"/api/staff/{staff_id}/password")
        self.assertEqual(status, 200)
        self.cookie, self.csrf = robin
        status, _ = self.call("GET", "/api/staff")
        self.assertEqual(status, 401)

        self.cookie, self.csrf = coach
        self.call("PUT", f"/api/staff/{added['id']}/password", {"password": "x-pass"})
        self.sign_out()
        self.login_staff("X", "x-pass")
        x_session = (self.cookie, self.csrf)
        self.cookie, self.csrf = coach
        status, _ = self.call("DELETE", f"/api/staff/{added['id']}")
        self.assertEqual(status, 200)
        self.cookie, self.csrf = x_session
        status, _ = self.call("GET", "/api/staff")
        self.assertEqual(status, 401)

    def test_health_and_home_page(self) -> None:
        status, payload = self.call("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["app"], "idev")
        status, html = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("CutNine", html)
        self.assertIn("Player development", html)
        self.assertIn('id="side-nav"', html)
        self.assertIn('id="home-view"', html)
        self.assertIn('id="schedule-view"', html)
        self.assertIn('id="event-modal"', html)
        self.assertIn('id="team-sport"', html)
        self.assertIn("Import roster", html)
        self.assertIn("Export Stats", html)
        self.assertNotIn('id="admin-btn"', html)
        self.assertNotIn('id="admin-modal"', html)
        self.assertNotIn('id="roster-tab-stats"', html)
        self.assertIn('id="delivery-form"', html)
        self.assertNotIn('id="player-login-list"', html)
        self.assertNotIn('id="roster-tab-logins"', html)
        self.assertNotIn('id="admin-tools"', html)
        self.assertIn('id="stats-modal"', html)
        self.assertIn('id="kpi-modal"', html)
        self.assertIn('id="radar-modal"', html)
        self.assertIn('id="player-skills-modal"', html)
        self.assertIn('id="promote-modal"', html)
        status, script = self.call("GET", "/static/app.js")
        self.assertEqual(status, 200)
        self.assertIn("GameChanger stats", script)
        self.assertIn("openStatsModal", script)
        self.assertNotIn("game-stats-toggle", script)
        self.assertIn("renderProgressCard", script)
        self.assertIn("Show rating history", script)
        self.assertNotIn("progress-item", script)
        self.assertIn("Offense", script)
        self.assertIn("Defense", script)
        self.assertIn("/api/players/import", script)

    def test_player_rating_note_flow(self) -> None:
        status, skill = self.call("POST", "/api/skills", {"name": "Infield"})
        self.assertEqual(status, 201)
        status, player = self.call(
            "POST",
            "/api/players",
            {"name": "Morgan", "position": "Second Base", "number": 4},
        )
        self.assertEqual(status, 201)
        status, _rating = self.call(
            "POST",
            f"/api/players/{player['id']}/ratings",
            {"skill_id": skill["id"], "score": 3},
        )
        self.assertEqual(status, 201)
        status, _note = self.call(
            "POST",
            f"/api/players/{player['id']}/notes",
            {"text": "Good feeds to second."},
        )
        self.assertEqual(status, 201)
        status, detail = self.call("GET", f"/api/players/{player['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(detail["name"], "Morgan")
        self.assertEqual(len(detail["ratings"]), 1)
        self.assertEqual(detail["notes"][0]["text"], "Good feeds to second.")
        infield = next(item for item in detail["progress"] if item["skill_name"] == "Infield")
        self.assertEqual(infield["current"], 3)
        self.assertIn("stats", detail)
        self.assertEqual(detail["stats"]["computed"]["avg"], None)
        status, stats = self.call(
            "PUT",
            f"/api/players/{player['id']}/stats",
            {"ab": 4, "h": 2, "po": 3, "a": 1, "e": 0},
        )
        self.assertEqual(status, 200)
        self.assertEqual(stats["computed"]["avg"], 0.5)
        self.assertEqual(stats["computed"]["fpct"], 1.0)
        status, detail = self.call("GET", f"/api/players/{player['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(detail["stats"]["computed"]["avg"], 0.5)
        status, payload = self.call(
            "PUT",
            f"/api/players/{player['id']}/stats",
            {"ab": -3},
        )
        self.assertEqual(status, 400)
        self.assertIn("0 to 9999", payload["error"])

    def test_validation_and_missing_player(self) -> None:
        status, payload = self.call("POST", "/api/players", {"name": "", "position": "Pitcher"})
        self.assertEqual(status, 400)
        self.assertIn("required", payload["error"].lower())
        status, payload = self.call("GET", "/api/players/player-missing1")
        self.assertEqual(status, 404)

    def test_roster_import_preview_commit_and_duplicate_skip(self) -> None:
        roster = "#,Roster,Position,GP\n7,Alex Rivera,SS,10\n21,Jordan Blake,P,10\n"
        status, preview = self.call(
            "POST",
            "/api/players/import",
            {"text": roster, "preview": True},
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(preview["players"]), 2)
        status, listed = self.call("GET", "/api/players")
        self.assertEqual(listed["players"], [])

        status, imported = self.call(
            "POST",
            "/api/players/import",
            {"text": roster, "preview": False},
        )
        self.assertEqual(status, 201)
        self.assertEqual(len(imported["imported"]), 2)
        self.assertEqual(imported["imported"][0]["position"], "Shortstop")

        status, duplicate = self.call(
            "POST",
            "/api/players/import",
            {"text": roster, "preview": True},
        )
        self.assertEqual(status, 200)
        self.assertEqual(duplicate["players"], [])
        self.assertEqual(len(duplicate["skipped"]), 2)

    def test_stats_import_endpoint_and_permissions(self) -> None:
        status, player = self.call(
            "POST", "/api/players", {"name": "Alex Rivera", "position": "Shortstop", "number": 7}
        )
        self.assertEqual(status, 201)
        text = "Number,Last,First,GP,AB,H\n7,Rivera,Alex,12,35,14\n"
        status, preview = self.call("POST", "/api/stats/import", {"text": text, "preview": True})
        self.assertEqual(status, 200)
        self.assertEqual(preview["matches"][0]["player_id"], player["id"])
        status, result = self.call("POST", "/api/stats/import", {"text": text, "preview": False})
        self.assertEqual(status, 200)
        self.assertEqual(result["updated"], [player["id"]])
        status, detail = self.call("GET", f"/api/players/{player['id']}")
        self.assertEqual(detail["stats"]["computed"]["avg"], 0.4)
        status, payload = self.call("POST", "/api/stats/import", {"text": "", "preview": True})
        self.assertEqual(status, 400)
        status, listing = self.call("GET", "/api/stats/imports")
        self.assertEqual(status, 200)
        import_id = listing["imports"][0]["id"]
        self.assertEqual(listing["imports"][0]["updated"], 1)
        self.assertNotIn("changes", listing["imports"][0])
        self.assertTrue(listing["imports"][0]["has_file"])
        status, csv_text = self.call("GET", f"/api/stats/imports/{import_id}/file")
        self.assertEqual(status, 200)
        self.assertEqual(csv_text, text)

        self.make_staff("Morgan", "Manager", "manager-pass")
        self.sign_out()
        self.login_staff("Morgan", "manager-pass")
        status, _ = self.call("POST", "/api/stats/import", {"text": text, "preview": True})
        self.assertEqual(status, 403)
        status, _ = self.call("POST", f"/api/stats/imports/{import_id}/undo", {})
        self.assertEqual(status, 403)
        status, _ = self.call("POST", f"/api/stats/imports/{import_id}/restore", {})
        self.assertEqual(status, 403)

    def test_xss_is_stored_as_text(self) -> None:
        status, player = self.call(
            "POST",
            "/api/players",
            {"name": "<script>alert(1)</script>", "position": "Left Field"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(player["name"], "<script>alert(1)</script>")
        status, listed = self.call("GET", "/api/players")
        self.assertEqual(status, 200)
        self.assertEqual(listed["players"][0]["name"], "<script>alert(1)</script>")

    def test_path_traversal_is_rejected(self) -> None:
        status, payload = self.call("GET", "/static/../app.py")
        self.assertEqual(status, 404)
        self.assertIsInstance(payload, dict)
        self.assertEqual(payload["error"], "Not found")

    def test_login_page_and_health_are_public(self) -> None:
        self.sign_out()
        status, _html = self.call("GET", "/")
        self.assertEqual(status, 200)
        status, payload = self.call("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["app"], "idev")
        status, session = self.call("GET", "/api/session")
        self.assertEqual(status, 200)
        self.assertFalse(session["authenticated"])

    def test_unauthenticated_requests_are_blocked(self) -> None:
        self.sign_out()
        status, payload = self.call("GET", "/api/players")
        self.assertEqual(status, 401)
        self.assertIn("sign in", payload["error"].lower())
        status, _payload = self.call(
            "POST", "/api/players", {"name": "Sneaky", "position": "Utility"}
        )
        self.assertEqual(status, 401)

    def test_invalid_login_is_rejected(self) -> None:
        self.sign_out()
        status, payload = self.login_coach(password="wrong-password")
        self.assertEqual(status, 401)
        self.assertIsNone(self.cookie)
        status, _payload = self.login_player("nobody", "not-a-real-code")
        self.assertEqual(status, 401)

    def test_coach_session_and_logout(self) -> None:
        status, session = self.call("GET", "/api/session")
        self.assertEqual(status, 200)
        self.assertTrue(session["authenticated"])
        self.assertEqual(session["role"], "coach")
        status, _payload = self.call("GET", "/api/players")
        self.assertEqual(status, 200)
        status, _payload = self.call("POST", "/api/logout")
        self.assertEqual(status, 200)
        # The server-side session is gone even though we still send the cookie.
        status, _payload = self.call("GET", "/api/players")
        self.assertEqual(status, 401)

    def test_staff_management_is_coach_only(self) -> None:
        status, created = self.call(
            "POST",
            "/api/staff",
            {
                "name": "Robin Vale",
                "role": "Team Manager",
                "contact": "555-0100",
                "access_level": "Assistant",
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["access_level"], "Assistant")
        status, listing = self.call("GET", "/api/staff")
        self.assertEqual(status, 200)
        self.assertTrue(any(m["id"] == created["id"] for m in listing["staff"]))

        # A signed-in player cannot see or modify staff.
        status, player = self.call(
            "POST", "/api/players", {"name": "Pat Lane", "position": "Utility"}
        )
        self.assertEqual(status, 201)
        self.give_player_login(player["id"], "patlane", "player-pass")
        self.sign_out()
        self.login_player("patlane", "player-pass")
        status, _payload = self.call("GET", "/api/staff")
        self.assertEqual(status, 403)
        status, _payload = self.call(
            "POST",
            "/api/staff",
            {"name": "Sneaky", "role": "x", "access_level": "Full"},
        )
        self.assertEqual(status, 403)

        # A player cannot manage staff passwords either.
        status, _payload = self.call(
            "PUT", f"/api/staff/{created['id']}/password", {"password": "secret1"}
        )
        self.assertEqual(status, 403)

        # Back as coach, deletion works.
        self.sign_out()
        self.login_coach()
        status, _payload = self.call("DELETE", f"/api/staff/{created['id']}")
        self.assertEqual(status, 200)
        status, listing = self.call("GET", "/api/staff")
        self.assertFalse(any(m["id"] == created["id"] for m in listing["staff"]))

    def test_staff_password_endpoints(self) -> None:
        status, created = self.call(
            "POST",
            "/api/staff",
            {"name": "Dana Kim", "role": "Coach", "access_level": "Full"},
        )
        self.assertEqual(status, 201)
        self.assertFalse(created["has_password"])

        status, updated = self.call(
            "PUT", f"/api/staff/{created['id']}/password", {"password": "secret1"}
        )
        self.assertEqual(status, 200)
        self.assertTrue(updated["has_password"])
        self.assertNotIn("password_hash", updated)

        # Too-short passwords are rejected.
        status, _payload = self.call(
            "PUT", f"/api/staff/{created['id']}/password", {"password": "no"}
        )
        self.assertEqual(status, 400)

        status, cleared = self.call(
            "DELETE", f"/api/staff/{created['id']}/password"
        )
        self.assertEqual(status, 200)
        self.assertFalse(cleared["has_password"])

    def test_player_skills_is_coach_only(self) -> None:
        status, player = self.call("POST", "/api/players", {"name": "Pat Lane", "position": "Utility"})
        self.assertEqual(status, 201)
        self.give_player_login(player["id"], "patlane", "player-pass")
        for name in ("Hitting", "Power"):
            self.call("POST", "/api/skills", {"name": name})
        status, listing = self.call("GET", "/api/skills")
        self.assertEqual(status, 200)
        first = listing["skills"][0]["id"]
        status, result = self.call("PUT", f"/api/players/{player['id']}/skills", {"skill_ids": [first]})
        self.assertEqual(status, 200)
        self.assertEqual(len(result["hidden_skill_ids"]), len(listing["skills"]) - 1)
        self.sign_out()
        self.login_player("patlane", "player-pass")
        status, _payload = self.call("PUT", f"/api/players/{player['id']}/skills", {"skill_ids": [first]})
        self.assertEqual(status, 403)

    def test_promote_team_is_coach_only(self) -> None:
        status, team = self.call("POST", "/api/teams", {"name": "Fall Caps", "season": "Fall"})
        self.assertEqual(status, 201)
        status, player = self.call(
            "POST", "/api/players", {"name": "Pat Lane", "position": "Utility", "team_id": team["id"]}
        )
        self.assertEqual(status, 201)
        self.give_player_login(player["id"], "patlane", "player-pass")

        status, spring = self.call(
            "POST", f"/api/teams/{team['id']}/promote", {"name": "Spring Caps", "season": "Spring"}
        )
        self.assertEqual(status, 201)
        self.assertEqual(spring["player_count"], 1)
        status, _payload = self.call("POST", f"/api/teams/{team['id']}/promote", {"name": "Spring Caps"})
        self.assertEqual(status, 400)

        self.sign_out()
        self.login_player("patlane", "player-pass")
        status, _payload = self.call(
            "POST", f"/api/teams/{spring['id']}/promote", {"name": "Summer Caps"}
        )
        self.assertEqual(status, 403)
        status, _payload = self.call("POST", f"/api/teams/{team['id']}/undo-promote", {})
        self.assertEqual(status, 403)

    def test_team_information_is_coach_only(self) -> None:
        status, payload = self.call(
            "PUT",
            "/api/team",
            {
                "name": "Boston Caps",
                "year": "2025",
                "season": "Fall",
                "play_year": "Second year",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["team"]["season"], "Fall")

        status, listing = self.call("GET", "/api/team")
        self.assertEqual(status, 200)
        self.assertEqual(listing["team"]["name"], "Boston Caps")

        # Invalid values are rejected.
        status, _payload = self.call("PUT", "/api/team", {"season": "Monsoon"})
        self.assertEqual(status, 400)

        # A signed-in player cannot read or edit team information.
        status, player = self.call(
            "POST", "/api/players", {"name": "Pat Lane", "position": "Utility"}
        )
        self.assertEqual(status, 201)
        self.give_player_login(player["id"], "patlane", "player-pass")
        self.sign_out()
        self.login_player("patlane", "player-pass")
        # A player may read team info (it appears in the header) ...
        status, listing = self.call("GET", "/api/team")
        self.assertEqual(status, 200)
        self.assertEqual(listing["team"]["name"], "Boston Caps")
        # ... but cannot edit it.
        status, _payload = self.call("PUT", "/api/team", {"name": "Hijack"})
        self.assertEqual(status, 403)

    def test_drills_coach_only_player_can_view(self) -> None:
        status, player = self.call(
            "POST", "/api/players", {"name": "Drew Kim", "position": "Pitcher"}
        )
        self.assertEqual(status, 201)
        pid = player["id"]

        status, drill = self.call(
            "POST",
            f"/api/players/{pid}/drills",
            {"name": "Long toss", "frequency": "Daily", "link": "https://ex.com/d"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(drill["name"], "Long toss")

        # A javascript: link is rejected.
        status, _payload = self.call(
            "POST",
            f"/api/players/{pid}/drills",
            {"name": "Bad", "link": "javascript:alert(1)"},
        )
        self.assertEqual(status, 400)

        # Give the player a login and sign in as them.
        self.give_player_login(pid, "drewkim", "player-pass")
        self.sign_out()
        self.login_player("drewkim", "player-pass")

        # The player can see their own drills...
        status, detail = self.call("GET", f"/api/players/{pid}")
        self.assertEqual(status, 200)
        self.assertTrue(any(d["id"] == drill["id"] for d in detail["drills"]))

        # ...but cannot add, edit or remove them.
        status, _payload = self.call(
            "POST", f"/api/players/{pid}/drills", {"name": "Sneaky"}
        )
        self.assertEqual(status, 403)
        status, _payload = self.call("PUT", f"/api/players/{pid}/drills/{drill['id']}", {"name": "Sneaky"})
        self.assertEqual(status, 403)
        status, _payload = self.call(
            "DELETE", f"/api/players/{pid}/drills/{drill['id']}"
        )
        self.assertEqual(status, 403)

        # Back as coach, editing and deletion work.
        self.sign_out()
        self.login_coach()
        status, edited = self.call("PUT", f"/api/players/{pid}/drills/{drill['id']}", {"name": "Long toss", "frequency": "3x per week"})
        self.assertEqual((status, edited.get("frequency")), (200, "3x per week"), edited)
        status, note = self.call("POST", f"/api/players/{pid}/notes", {"text": "Hands back"})
        self.assertEqual(status, 201, note)
        status, changed = self.call("PUT", f"/api/notes/{note['id']}", {"text": "Hands back and loose"})
        self.assertEqual((status, changed.get("text")), (200, "Hands back and loose"), changed)
        status, _payload = self.call("PUT", "/api/notes/note-missing00", {"text": "X"})
        self.assertEqual(status, 404)
        status, _payload = self.call("DELETE", f"/api/players/{pid}/drills/{drill['id']}")
        self.assertEqual(status, 200)
        status, detail = self.call("GET", f"/api/players/{pid}")
        self.assertFalse(any(d["id"] == drill["id"] for d in detail["drills"]))

    def test_activity_logged_by_coach_and_owning_player(self) -> None:
        status, player = self.call(
            "POST", "/api/players", {"name": "Jamie Fox", "position": "Center Field"}
        )
        self.assertEqual(status, 201)
        pid = player["id"]

        # A coach can log activity for a player.
        status, entry = self.call(
            "POST",
            f"/api/players/{pid}/activity",
            {"text": "Reviewed drill: Long toss"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(entry["text"], "Reviewed drill: Long toss")

        # Give the player a login and sign in as them.
        self.give_player_login(pid, "jamiefox", "player-pass")
        self.sign_out()
        self.login_player("jamiefox", "player-pass")

        # The owning player can log their own activity and see it in Progress.
        status, _entry = self.call(
            "POST",
            f"/api/players/{pid}/activity",
            {"text": "Reviewed drill: Soft toss"},
        )
        self.assertEqual(status, 201)
        status, detail = self.call("GET", f"/api/players/{pid}")
        self.assertEqual(status, 200)
        texts = [a["text"] for a in detail["activity"]]
        self.assertIn("Reviewed drill: Soft toss", texts)
        self.assertIn("Reviewed drill: Long toss", texts)

    def test_player_cannot_log_activity_for_another_player(self) -> None:
        _status, mine = self.call(
            "POST", "/api/players", {"name": "Owner", "position": "Shortstop"}
        )
        _status, other = self.call(
            "POST", "/api/players", {"name": "Stranger", "position": "Catcher"}
        )
        self.give_player_login(mine["id"], "owner1", "player-pass")
        self.sign_out()
        self.login_player("owner1", "player-pass")
        # Logging to a different player's profile is forbidden.
        status, _payload = self.call(
            "POST",
            f"/api/players/{other['id']}/activity",
            {"text": "Reviewed drill: X"},
        )
        self.assertEqual(status, 403)

    def test_csrf_token_required_for_mutations(self) -> None:
        saved = self.csrf
        self.csrf = None  # drop the CSRF header while keeping the session cookie
        status, payload = self.call("POST", "/api/skills", {"name": "Slapping"})
        self.assertEqual(status, 403)
        self.assertIn("token", payload["error"].lower())
        self.csrf = saved
        status, _payload = self.call("POST", "/api/skills", {"name": "Slapping"})
        self.assertEqual(status, 201)

    def test_player_access_is_scoped_to_one_player(self) -> None:
        _status, mine = self.call(
            "POST", "/api/players", {"name": "Mine", "position": "Shortstop"}
        )
        _status, other = self.call(
            "POST", "/api/players", {"name": "Other", "position": "Catcher"}
        )
        self.give_player_login(mine["id"], "mineuser", "player-pass")

        self.sign_out()
        status, session = self.login_player("mineuser", "player-pass")
        self.assertEqual(status, 200)
        self.assertEqual(session["role"], "player")
        self.assertEqual(session["player"]["id"], mine["id"])

        # Can read only their own player.
        status, detail = self.call("GET", f"/api/players/{mine['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(detail["name"], "Mine")
        self.assertNotIn("password_hash", detail)

        # Cannot list the roster, read another player, or make changes.
        status, _payload = self.call("GET", "/api/players")
        self.assertEqual(status, 403)
        status, _payload = self.call("GET", f"/api/players/{other['id']}")
        self.assertEqual(status, 403)
        status, _payload = self.call(
            "POST", f"/api/players/{mine['id']}/notes", {"text": "no writes"}
        )
        self.assertEqual(status, 403)

    def test_alarms_coach_creates_player_reads(self) -> None:
        status, player = self.call(
            "POST", "/api/players", {"name": "Nova", "position": "Pitcher"}
        )
        self.assertEqual(status, 201)
        pid = player["id"]
        status, _alarm = self.call(
            "POST", "/api/alarms", {"text": "Bring cleats", "target": "all"}
        )
        self.assertEqual(status, 201)
        self.give_player_login(pid, "novauser", "player-pass")

        self.sign_out()
        self.login_player("novauser", "player-pass")
        # The player sees the alarm as unread and cannot create alarms.
        status, listing = self.call("GET", "/api/alarms")
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["alarms"]), 1)
        self.assertFalse(listing["alarms"][0]["read"])
        status, _payload = self.call(
            "POST", "/api/alarms", {"text": "Sneaky", "target": "all"}
        )
        self.assertEqual(status, 403)
        # Marking all read clears the unread flag.
        status, _payload = self.call("POST", "/api/alarms/read")
        self.assertEqual(status, 200)
        status, listing = self.call("GET", "/api/alarms")
        self.assertTrue(listing["alarms"][0]["read"])

        # Coach can delete the alarm.
        self.sign_out()
        self.login_coach()
        alarm_id = self.store.list_alarms()[0]["id"]
        status, _payload = self.call("DELETE", f"/api/alarms/{alarm_id}")
        self.assertEqual(status, 200)
        status, listing = self.call("GET", "/api/alarms")
        self.assertEqual(len(listing["alarms"]), 0)

    def test_messages_coach_sends_player_inbox(self) -> None:
        status, player = self.call(
            "POST", "/api/players", {"name": "Oak", "position": "Catcher"}
        )
        self.assertEqual(status, 201)
        pid = player["id"]
        status, _team_msg = self.call(
            "POST", "/api/messages", {"body": "Great game", "audience": "team"}
        )
        self.assertEqual(status, 201)
        status, _direct = self.call(
            "POST",
            "/api/messages",
            {"body": "See coach", "audience": "player", "recipient_id": pid},
        )
        self.assertEqual(status, 201)
        self.give_player_login(pid, "oakuser", "player-pass")

        self.sign_out()
        self.login_player("oakuser", "player-pass")
        status, listing = self.call("GET", "/api/messages")
        self.assertEqual(status, 200)
        self.assertEqual({m["body"] for m in listing["messages"]}, {"Great game", "See coach"})
        # A player cannot send messages.
        status, _payload = self.call(
            "POST", "/api/messages", {"body": "Nope", "audience": "team"}
        )
        self.assertEqual(status, 403)

    def test_player_login_and_revocation(self) -> None:
        _status, player = self.call(
            "POST", "/api/players", {"name": "Rae", "position": "Pitcher"}
        )
        self.give_player_login(player["id"], "raeuser", "player-pass")
        # The login works before it is cleared.
        self.sign_out()
        status, session = self.login_player("raeuser", "player-pass")
        self.assertEqual(status, 200)
        self.assertEqual(session["role"], "player")
        # Clear the login as coach.
        self.login_coach()
        status, cleared = self.call("DELETE", f"/api/players/{player['id']}/login")
        self.assertEqual(status, 200)
        self.assertFalse(cleared["has_login"])
        # The old credentials no longer work.
        self.sign_out()
        status, _payload = self.login_player("raeuser", "player-pass")
        self.assertEqual(status, 401)

    # -- staff login + role-based permissions ------------------------------
    def test_staff_login_reports_role_and_level(self) -> None:
        self.make_staff("Kyle Wallace", "Manager", "manager-pass")
        self.sign_out()
        status, payload = self.login_staff("Kyle Wallace", "manager-pass")
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["role"], "staff")
        self.assertEqual(payload["access_level"], "Manager")
        self.assertEqual(payload["staff_name"], "Kyle Wallace")
        self.assertTrue(payload["can"]["content"])
        self.assertFalse(payload["can"]["admin"])
        self.assertTrue(payload["can"]["view_all"])

    def test_staff_login_rejects_wrong_password(self) -> None:
        self.make_staff("Dana Lee", "Full", "right-pass")
        self.sign_out()
        status, _payload = self.login_staff("Dana Lee", "wrong-pass")
        self.assertEqual(status, 401)

    def test_staff_login_rejects_member_without_password(self) -> None:
        status, member = self.call(
            "POST",
            "/api/staff",
            {"name": "No Pass", "role": "Assistant Coach", "access_level": "Read-only"},
        )
        self.assertEqual(status, 201, member)
        self.sign_out()
        status, _payload = self.login_staff("No Pass", "anything")
        self.assertEqual(status, 401)

    def test_full_staff_has_admin_access(self) -> None:
        self.make_staff("Tom Harrop", "Full", "full-pass")
        self.sign_out()
        status, payload = self.login_staff("Tom Harrop", "full-pass")
        self.assertEqual(status, 200)
        self.assertTrue(payload["can"]["admin"])
        # Full staff can add players (an admin action).
        status, _player = self.call(
            "POST", "/api/players", {"name": "New Kid", "position": "Pitcher"}
        )
        self.assertEqual(status, 201)

    def test_manager_can_edit_content_but_not_admin(self) -> None:
        status, skill = self.call("POST", "/api/skills", {"name": "Speed"})
        self.assertEqual(status, 201)
        status, player = self.call(
            "POST", "/api/players", {"name": "Sam", "position": "Pitcher"}
        )
        self.assertEqual(status, 201)
        pid = player["id"]
        self.make_staff("Kyle Wallace", "Manager", "manager-pass")
        self.sign_out()
        self.login_staff("Kyle Wallace", "manager-pass")
        # Content actions allowed.
        status, _ = self.call(
            "POST", f"/api/players/{pid}/ratings", {"skill_id": skill["id"], "score": 4}
        )
        self.assertEqual(status, 201)
        status, _ = self.call("POST", f"/api/players/{pid}/notes", {"text": "Nice work"})
        self.assertEqual(status, 201)
        status, _ = self.call(
            "POST", "/api/alarms", {"text": "Practice at 5", "target": "all"}
        )
        self.assertEqual(status, 201)
        # Admin actions denied.
        status, _ = self.call(
            "POST", "/api/players", {"name": "Blocked", "position": "Pitcher"}
        )
        self.assertEqual(status, 403)
        status, _ = self.call("PUT", f"/api/players/{pid}", {"name": "Renamed"})
        self.assertEqual(status, 403)
        status, _ = self.call(
            "PUT",
            f"/api/players/{pid}/login",
            {"username": "blocked", "password": "player-pass"},
        )
        self.assertEqual(status, 403)

    def test_full_access_can_change_staff_access_level(self) -> None:
        # Coach (full access) can change another staff member's access level.
        target = self.make_staff("Jamie Reed", "Assistant", "reed-pass")
        status, updated = self.call(
            "PUT", f"/api/staff/{target}", {"access_level": "Manager"}
        )
        self.assertEqual(status, 200, updated)
        self.assertEqual(updated["access_level"], "Manager")
        # A rejected level returns 400 and leaves the record unchanged.
        status, _ = self.call("PUT", f"/api/staff/{target}", {"access_level": "Boss"})
        self.assertEqual(status, 400)
        status, listing = self.call("GET", "/api/staff")
        self.assertEqual(status, 200)
        member = next(m for m in listing["staff"] if m["id"] == target)
        self.assertEqual(member["access_level"], "Manager")

    def test_full_access_can_edit_staff_contact_and_username(self) -> None:
        target = self.make_staff("Jamie Reed", "Assistant", "reed-pass")
        status, updated = self.call(
            "PUT",
            f"/api/staff/{target}",
            {"contact": "jamie@example.com", "username": "jreed"},
        )
        self.assertEqual(status, 200, updated)
        self.assertEqual(updated["contact"], "jamie@example.com")
        self.assertEqual(updated["username"], "jreed")
        # The edited username is what the member now signs in with.
        self.sign_out()
        self.login_staff("jreed", "reed-pass")
        status, me = self.call("GET", "/api/session")
        self.assertEqual(status, 200, me)

    def test_manager_cannot_change_staff_access_level(self) -> None:
        target = self.make_staff("Alex Stone", "Assistant", "stone-pass")
        self.make_staff("Kyle Wallace", "Manager", "manager-pass")
        self.sign_out()
        self.login_staff("Kyle Wallace", "manager-pass")
        # Changing access level is an admin-only action.
        status, _ = self.call(
            "PUT", f"/api/staff/{target}", {"access_level": "Full"}
        )
        self.assertEqual(status, 403)

    def test_view_only_staff_is_read_only(self) -> None:
        status, skill = self.call("POST", "/api/skills", {"name": "Speed"})
        self.assertEqual(status, 201)
        status, player = self.call(
            "POST", "/api/players", {"name": "Riley", "position": "Pitcher"}
        )
        self.assertEqual(status, 201)
        pid = player["id"]
        self.make_staff("Pat Viewer", "Read-only", "view-pass")
        self.sign_out()
        self.login_staff("Pat Viewer", "view-pass")
        # Can browse all players and their details.
        status, players = self.call("GET", "/api/players")
        self.assertEqual(status, 200)
        self.assertTrue(any(p["id"] == pid for p in players["players"]))
        status, _detail = self.call("GET", f"/api/players/{pid}")
        self.assertEqual(status, 200)
        # Cannot make any changes.
        status, _ = self.call(
            "POST", f"/api/players/{pid}/ratings", {"skill_id": skill["id"], "score": 4}
        )
        self.assertEqual(status, 403)
        status, _ = self.call("POST", f"/api/players/{pid}/notes", {"text": "nope"})
        self.assertEqual(status, 403)
        status, _ = self.call("POST", "/api/skills", {"name": "Blocked"})
        self.assertEqual(status, 403)
        status, _ = self.call(
            "POST", "/api/alarms", {"text": "nope", "target": "all"}
        )
        self.assertEqual(status, 403)

    def test_assistant_staff_is_read_only(self) -> None:
        status, player = self.call(
            "POST", "/api/players", {"name": "Jo", "position": "Pitcher"}
        )
        self.assertEqual(status, 201)
        pid = player["id"]
        self.make_staff("Trevor Robbins", "Assistant", "asst-pass")
        self.sign_out()
        status, payload = self.login_staff("Trevor Robbins", "asst-pass")
        self.assertEqual(status, 200)
        self.assertFalse(payload["can"]["content"])
        self.assertTrue(payload["can"]["view_all"])
        status, _ = self.call("POST", f"/api/players/{pid}/notes", {"text": "nope"})
        self.assertEqual(status, 403)

    def test_find_staff_by_credentials(self) -> None:
        sid = self.make_staff("Casey Match", "Manager", "secret-pass")
        member = self.store.find_staff_by_credentials("casey match", "secret-pass")
        self.assertIsNotNone(member)
        self.assertEqual(member["id"], sid)
        self.assertEqual(member["access_level"], "Manager")
        self.assertNotIn("password_hash", member)
        self.assertIsNone(
            self.store.find_staff_by_credentials("Casey Match", "nope")
        )


if __name__ == "__main__":
    unittest.main()
