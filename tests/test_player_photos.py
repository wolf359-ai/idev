#!/usr/bin/env python3
"""Tests for player photos."""

from __future__ import annotations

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

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
GIF = b"GIF89a" + b"\x00" * 64


class PlayerPhotoStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")
        self.player = self.store.add_player({"name": "Ava Martinez", "position": "Pitcher"})

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def files(self) -> list[str]:
        folder = self.store.player_photo_dir
        return sorted(p.name for p in folder.iterdir()) if folder.exists() else []

    def test_set_replace_remove(self) -> None:
        pid = self.player["id"]
        self.assertEqual(self.store.get_player(pid)["photo_version"], "")
        first = self.store.set_player_photo(pid, JPEG, "Coach")
        self.assertTrue(first["photo_version"])
        self.assertEqual(len(self.files()), 1)
        path, photo = self.store.player_photo(pid)
        self.assertEqual((path.read_bytes(), photo["type"], photo["by"]), (JPEG, "image/jpeg", "Coach"))
        second = self.store.set_player_photo(pid, PNG)
        self.assertNotEqual(first["photo_version"], second["photo_version"])
        self.assertEqual(len(self.files()), 1)
        self.assertTrue(self.files()[0].endswith(".png"))
        self.assertEqual(self.store.list_players()[0]["photo_version"], second["photo_version"])
        self.assertEqual(self.store.player_report(pid, 30)["player"]["photo_version"], second["photo_version"])
        self.assertNotIn("photo", self.store.get_player(pid))
        self.assertEqual(self.store.remove_player_photo(pid)["photo_version"], "")
        self.assertEqual(self.files(), [])
        with self.assertRaises(KeyError):
            self.store.player_photo(pid)

    def test_rejects_bad_files(self) -> None:
        pid = self.player["id"]
        for data in (b"", GIF, b"<svg onload=alert(1)>", b"x" * 100):
            with self.assertRaises(ValueError):
                self.store.set_player_photo(pid, data)
        with self.assertRaises(ValueError):
            self.store.set_player_photo(pid, JPEG + b"\x00" * app.MAX_PLAYER_PHOTO_BYTES)
        with self.assertRaises(KeyError):
            self.store.set_player_photo("player_missing00", JPEG)
        self.assertEqual(self.files(), [])

    def test_deleting_player_removes_photo(self) -> None:
        self.store.set_player_photo(self.player["id"], JPEG)
        self.store.delete_player(self.player["id"])
        self.assertEqual(self.files(), [])


class PlayerPhotoHttpTests(unittest.TestCase):
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_player = test_app.HttpTests.login_player
    login_staff = test_app.HttpTests.login_staff
    give_player_login = test_app.HttpTests.give_player_login
    make_staff = test_app.HttpTests.make_staff
    sign_out = test_app.HttpTests.sign_out

    def upload(self, pid: str, data: bytes) -> tuple[int, object]:
        return self.call("POST", f"/api/players/{pid}/photo", raw=data)

    def get_photo(self, pid: str, etag: str = "") -> tuple[int, bytes, dict]:
        conn = HTTPConnection(self.host, self.port, timeout=5)
        headers = {"Cookie": self.cookie or ""}
        if etag:
            headers["If-None-Match"] = etag
        conn.request("GET", f"/api/players/{pid}/photo", headers=headers)
        resp = conn.getresponse()
        body = resp.read()
        out = (resp.status, body, {k.lower(): v for k, v in resp.getheaders()})
        conn.close()
        return out

    def setUp(self) -> None:
        test_app.HttpTests.setUp(self)
        self.ava = self.store.add_player({"name": "Ava Martinez", "position": "Pitcher"})
        self.bea = self.store.add_player({"name": "Bea Lopez", "position": "Catcher"})

    def test_coach_uploads_and_serves(self) -> None:
        status, view = self.upload(self.ava["id"], JPEG)
        self.assertEqual(status, 200, view)
        self.assertTrue(view["photo_version"])
        status, body, headers = self.get_photo(self.ava["id"])
        self.assertEqual((status, body, headers["content-type"]), (200, JPEG, "image/jpeg"))
        self.assertEqual(headers["x-content-type-options"], "nosniff")
        status, _, _ = self.get_photo(self.ava["id"], headers["etag"])
        self.assertEqual(status, 304)
        status, out = self.upload(self.ava["id"], GIF)
        self.assertEqual(status, 400)
        self.assertIn("JPEG, PNG or WebP", out["error"])
        status, _ = self.call("DELETE", f"/api/players/{self.ava['id']}/photo")
        self.assertEqual(status, 200)
        status, _, _ = self.get_photo(self.ava["id"])
        self.assertEqual(status, 404)

    def test_player_sets_only_her_own(self) -> None:
        self.upload(self.bea["id"], PNG)
        user, password = self.give_player_login(self.ava["id"], "ava", "ava-pass-123")
        self.sign_out()
        self.assertEqual(self.login_player(user, password)[0], 200)
        status, view = self.upload(self.ava["id"], JPEG)
        self.assertEqual(status, 200, view)
        self.assertEqual(self.store.player_photo(self.ava["id"])[1]["by"], "Family")
        self.assertEqual(self.get_photo(self.ava["id"])[0], 200)
        self.assertEqual(self.upload(self.bea["id"], JPEG)[0], 403)
        self.assertEqual(self.get_photo(self.bea["id"])[0], 403)
        self.assertEqual(self.call("DELETE", f"/api/players/{self.bea['id']}/photo")[0], 403)
        self.assertEqual(self.call("DELETE", f"/api/players/{self.ava['id']}/photo")[0], 200)

    def test_read_only_staff_view_but_cannot_change(self) -> None:
        self.upload(self.ava["id"], JPEG)
        self.make_staff("Pat Viewer", "Read-only", "view-pass")
        self.sign_out()
        self.assertEqual(self.login_staff("Pat Viewer", "view-pass")[0], 200)
        self.assertEqual(self.get_photo(self.ava["id"])[0], 200)
        self.assertEqual(self.upload(self.ava["id"], PNG)[0], 403)
        self.assertEqual(self.call("DELETE", f"/api/players/{self.ava['id']}/photo")[0], 403)

    def test_signed_out_cannot_see(self) -> None:
        self.upload(self.ava["id"], JPEG)
        self.sign_out()
        self.assertEqual(self.get_photo(self.ava["id"])[0], 401)

