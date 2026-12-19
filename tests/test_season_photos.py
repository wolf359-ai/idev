#!/usr/bin/env python3
"""Player photos by season: each team a player was on keeps its own photo."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import test_app
from test_player_photos import JPEG, PNG, THUMB, PlayerPhotoHttpTests


class SeasonPhotoStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data.json"
        self.store = app.Store(self.path)
        self.fall = self.store.data["teams"][0]["id"]
        self.ava = self.store.add_player({"name": "Ava Martinez", "position": "Pitcher", "team_id": self.fall})["id"]
        self.bea = self.store.add_player({"name": "Bea Lopez", "position": "Catcher", "team_id": self.fall})["id"]

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def files(self) -> int:
        folder = self.store.player_photo_dir
        return len(list(folder.iterdir())) if folder.exists() else 0

    def promote(self, keep=None) -> str:
        payload = {"name": "Spring 2027", "sport": "Softball"}
        if keep is not None:
            payload["player_ids"] = keep
        return self.store.promote_team(self.fall, payload)["id"]

    def test_new_season_starts_without_a_photo(self) -> None:
        old = self.store.set_player_photo(self.ava, JPEG, thumb=THUMB)["photo_version"]
        self.store.set_player_photo(self.bea, PNG)
        spring = self.promote(keep=[self.ava])
        ava = self.store.get_player(self.ava)
        self.assertEqual(ava["photo_version"], "")
        self.assertEqual(ava["season_photos"], {self.fall: old})
        self.assertEqual(self.store.player_photo(self.ava, team_id=self.fall)[0].read_bytes(), THUMB)
        with self.assertRaises(KeyError):
            self.store.player_photo(self.ava)
        # Bea stayed on the old team, so her photo is still her current one.
        self.assertTrue(self.store.get_player(self.bea)["photo_version"])
        new = self.store.set_player_photo(self.ava, PNG, team_id=spring)
        self.assertTrue(new["photo_version"])
        self.assertEqual(new["season_photos"], {self.fall: old})

    def test_past_season_upload_replace_remove(self) -> None:
        self.promote()
        view = self.store.set_player_photo(self.ava, JPEG, team_id=self.fall)
        self.assertEqual(view["photo_version"], "")
        first = view["season_photos"][self.fall]
        again = self.store.set_player_photo(self.ava, PNG, team_id=self.fall)["season_photos"][self.fall]
        self.assertNotEqual(first, again)
        self.assertEqual(self.files(), 1)
        gone = self.store.remove_player_photo(self.ava, team_id=self.fall)
        self.assertNotIn("season_photos", gone)
        self.assertEqual(self.files(), 0)

    def test_only_teams_the_player_was_on(self) -> None:
        other = self.store.add_team({"name": "Blue 10U", "sport": "Baseball"})["id"]
        with self.assertRaisesRegex(KeyError, "wasn't on that team"):
            self.store.set_player_photo(self.ava, JPEG, team_id=other)
        self.assertEqual(self.files(), 0)

    def test_copy_between_seasons(self) -> None:
        self.store.set_player_photo(self.ava, JPEG, thumb=THUMB)
        self.promote()
        view = self.store.copy_player_photo(self.ava, self.fall, "")
        self.assertTrue(view["photo_version"])
        self.assertNotEqual(view["photo_version"], view["season_photos"][self.fall])
        self.assertEqual(self.files(), 4)
        self.store.remove_player_photo(self.ava)
        self.assertEqual(self.store.player_photo(self.ava, full=True, team_id=self.fall)[0].read_bytes(), JPEG)
        with self.assertRaisesRegex(ValueError, "no photo"):
            self.store.copy_player_photo(self.bea, self.fall, "")

    def test_undo_new_season_puts_the_photo_back(self) -> None:
        old = self.store.set_player_photo(self.ava, JPEG)["photo_version"]
        spring = self.promote()
        self.store.set_player_photo(self.ava, PNG, team_id=spring)
        self.store.undo_promote_team(self.fall)
        ava = self.store.get_player(self.ava)
        self.assertEqual(ava["photo_version"], old)
        self.assertNotIn("season_photos", ava)
        self.assertEqual(self.files(), 1)

    def test_deleting_a_past_team_or_player_removes_its_photos(self) -> None:
        self.store.set_player_photo(self.ava, JPEG)
        spring = self.promote()
        self.store.set_player_photo(self.ava, PNG, team_id=spring)
        self.store.delete_team(self.fall)
        self.assertNotIn("season_photos", self.store.get_player(self.ava))
        self.assertEqual(self.files(), 1)
        self.store.set_player_photo(self.bea, JPEG)
        self.store.delete_player(self.ava)
        self.assertEqual(self.files(), 1)

    def test_existing_photos_move_to_the_latest_past_season(self) -> None:
        self.store.set_player_photo(self.ava, JPEG)
        self.promote(keep=[self.ava])
        ava = next(p for p in self.store.data["players"] if p["id"] == self.ava)
        ava["photo"] = ava.pop("season_photos")[self.fall]
        self.store.data.pop("season_photos_ready")
        self.store.set_player_photo(self.bea, PNG)
        self.store._save()

        reloaded = app.Store(self.path)
        self.assertEqual(reloaded.get_player(self.ava)["photo_version"], "")
        self.assertIn(self.fall, reloaded.get_player(self.ava)["season_photos"])
        # Bea never moved up, so there's no past season to file hers under.
        self.assertTrue(reloaded.get_player(self.bea)["photo_version"])
        self.assertTrue(reloaded.data["season_photos_ready"])


class SeasonPhotoHttpTests(unittest.TestCase):
    setUp = PlayerPhotoHttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    give_player_login = test_app.HttpTests.give_player_login
    sign_out = test_app.HttpTests.sign_out
    get_photo = PlayerPhotoHttpTests.get_photo

    def send(self, method: str, path: str, data: bytes = b"") -> tuple[int, dict]:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        headers = {"Cookie": self.cookie or "", "X-CSRF-Token": self.csrf or "", "X-Thumb-Length": "0"}
        conn.request(method, path, body=data, headers=headers)
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        return resp.status, json.loads(body or b"{}")

    def test_staff_manage_past_season_photos_families_cannot(self) -> None:
        fall = self.ava["team_id"]
        status, _ = self.send("POST", f"/api/players/{self.ava['id']}/photo", JPEG)
        self.assertEqual(status, 200)
        status, spring = self.call("POST", f"/api/teams/{fall}/promote", {"name": "Spring 2027", "sport": "Softball"})
        self.assertIn(status, (200, 201), spring)
        status, body, _ = self.get_photo(self.ava["id"], f"?team={fall}&full=1")
        self.assertEqual((status, body), (200, JPEG))
        status, view = self.send("POST", f"/api/players/{self.ava['id']}/photo?team={fall}", PNG)
        self.assertEqual(status, 200, view)
        status, copied = self.call("POST", f"/api/players/{self.ava['id']}/photo/copy", {"from_team": fall, "to_team": ""})
        self.assertEqual(status, 200, copied)
        self.assertTrue(copied["photo_version"])
        status, _ = self.send("DELETE", f"/api/players/{self.ava['id']}/photo?team={fall}")
        self.assertEqual(status, 200)

        self.give_player_login(self.ava["id"], "ava", "player-pass")
        self.sign_out()
        self.login_player("ava", "player-pass")
        self.assertEqual(self.get_photo(self.ava["id"])[0], 200)
        self.assertEqual(self.get_photo(self.ava["id"], f"?team={fall}")[0], 403)
        self.assertEqual(self.send("POST", f"/api/players/{self.ava['id']}/photo?team={fall}", PNG)[0], 403)
        self.assertEqual(self.call("POST", f"/api/players/{self.ava['id']}/photo/copy", {"from_team": fall})[0], 403)


if __name__ == "__main__":
    unittest.main()
