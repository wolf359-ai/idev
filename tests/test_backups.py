#!/usr/bin/env python3
"""Tests for Site Admin → Backups: full backups, encryption, schedules and restore."""

from __future__ import annotations

import json
import time
import sys
import tempfile
import unittest
from unittest import mock
import zipfile
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import site_backup
import test_app

PASSWORD = "dugout-secret"


class EncryptionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_round_trip_and_wrong_password(self) -> None:
        plain = self.dir / "plain.bin"
        payload = bytes(range(256)) * 9000  # spans several chunks
        plain.write_bytes(payload)
        record = site_backup.new_key_record(PASSWORD)
        locked = self.dir / "locked.idevbackup"
        site_backup.encrypt_file(plain, locked, record)
        self.assertTrue(site_backup.is_encrypted(locked))
        self.assertFalse(site_backup.is_encrypted(plain))
        self.assertNotIn(payload[:4096], locked.read_bytes())
        out = self.dir / "out.bin"
        site_backup.decrypt_file(locked, out, PASSWORD)
        self.assertEqual(out.read_bytes(), payload)
        with self.assertRaises(site_backup.BackupPasswordError):
            site_backup.decrypt_file(locked, self.dir / "nope.bin", "not the password")

    def test_tampered_file_is_rejected(self) -> None:
        plain = self.dir / "plain.bin"
        plain.write_bytes(b"roster" * 1000)
        locked = self.dir / "locked.idevbackup"
        site_backup.encrypt_file(plain, locked, site_backup.new_key_record(PASSWORD))
        data = bytearray(locked.read_bytes())
        data[site_backup.HEADER_BYTES + 10] ^= 1
        locked.write_bytes(bytes(data))
        with self.assertRaises(site_backup.BackupPasswordError):
            site_backup.decrypt_file(locked, self.dir / "out.bin", PASSWORD)

    def test_each_file_uses_a_new_nonce(self) -> None:
        plain = self.dir / "plain.bin"
        plain.write_bytes(b"same" * 100)
        record = site_backup.new_key_record(PASSWORD)
        a, b = self.dir / "a", self.dir / "b"
        site_backup.encrypt_file(plain, a, record)
        site_backup.encrypt_file(plain, b, record)
        self.assertNotEqual(a.read_bytes(), b.read_bytes())


class ScheduleTests(unittest.TestCase):
    def test_next_run(self) -> None:
        now = datetime(2026, 11, 30, 17, 25)  # a Monday
        nxt = site_backup.next_run
        self.assertIsNone(nxt({"frequency": "off"}, now))
        self.assertEqual(nxt({"frequency": "daily", "time": "02:00"}, now), datetime(2026, 12, 1, 2, 0))
        self.assertEqual(nxt({"frequency": "daily", "time": "18:00"}, now), datetime(2026, 11, 30, 18, 0))
        self.assertEqual(nxt({"frequency": "weekly", "time": "02:00", "weekday": 6}, now), datetime(2026, 12, 6, 2, 0))
        self.assertEqual(nxt({"frequency": "weekly", "time": "18:00", "weekday": 0}, now), datetime(2026, 11, 30, 18, 0))
        self.assertEqual(nxt({"frequency": "weekly", "time": "09:00", "weekday": 0}, now), datetime(2026, 12, 7, 9, 0))
        self.assertEqual(nxt({"frequency": "monthly", "time": "02:00", "day": 1}, now), datetime(2026, 12, 1, 2, 0))
        self.assertEqual(nxt({"frequency": "monthly", "time": "02:00", "day": 1}, datetime(2026, 12, 15)), datetime(2027, 1, 1, 2, 0))


class CloudFolderTests(unittest.TestCase):
    def test_finds_sync_folders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            self.assertEqual(site_backup.cloud_folders(home, {}), {"onedrive": None, "google": None})
            (home / "OneDrive - Club").mkdir()
            (home / "Library" / "CloudStorage" / "GoogleDrive-coach@example.com" / "My Drive").mkdir(parents=True)
            found = site_backup.cloud_folders(home, {})
            self.assertEqual(found["onedrive"], home / "OneDrive - Club")
            self.assertEqual(found["google"].name, "My Drive")
            env_dir = home / "Elsewhere"
            env_dir.mkdir()
            self.assertEqual(site_backup.cloud_folders(home, {"OneDrive": str(env_dir)})["onedrive"], env_dir)


class BackupStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.data_dir = self.root / "CutNine data"
        self.store = app.Store(self.data_dir / "data.json")
        self.store.seed_demo_if_empty()
        self.onedrive = self.root / "OneDrive"
        self.onedrive.mkdir()
        self.store.cloud_finder = lambda: {"onedrive": self.onedrive, "google": None}
        photos = self.data_dir / "player_photos"
        photos.mkdir()
        (photos / "alex.jpg").write_bytes(b"\xff\xd8photo")
        (self.data_dir / "message_files").mkdir()
        (self.data_dir / "message_files" / "lineup.pdf").write_bytes(b"%PDF-1.4 lineup")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def settings(self, **changes) -> dict:
        body = {"frequency": "off", "time": "02:00", "weekday": 6, "day": 1, "keep": 10, "protect": False}
        return self.store.update_backup_settings({**body, **changes})

    def onedrive_only(self) -> None:
        local = self.store.backup_view()["locations"][0]["id"]
        self.store.add_backup_location({"kind": "onedrive"})
        self.store.remove_backup_location(local)

    def test_each_organization_gets_its_own_backup_folders(self) -> None:
        with mock.patch.object(app, "BACKUP_FOLDER_NAME", "CutNine backups - Foothill"):
            self.store.add_backup_location({"kind": "onedrive"})
            paths = [l["path"] for l in self.store.backup_view()["locations"]]
        self.assertEqual(paths, [str(self.root / "CutNine backups - Foothill"), str(self.onedrive / "CutNine backups - Foothill")])

    def test_view_and_locations(self) -> None:
        view = self.store.backup_view()
        self.assertEqual([(l["kind"], l["path"]) for l in view["locations"]], [("local", str(self.root / "CutNine backups"))])
        self.assertTrue(view["choices"]["local"]["added"])
        self.assertTrue(view["choices"]["onedrive"]["found"])
        self.assertFalse(view["choices"]["google"]["found"])
        self.assertFalse(view["protected"])
        self.assertEqual(view["files"], [])

    def test_several_locations(self) -> None:
        usb = self.root / "USB" / "idev"
        self.store.add_backup_location({"kind": "onedrive"})
        view = self.store.add_backup_location({"kind": "folder", "folder": str(usb)})
        self.assertEqual([l["label"] for l in view["locations"]], ["This computer", "OneDrive", str(usb)])
        with self.assertRaisesRegex(ValueError, "already go to OneDrive"):
            self.store.add_backup_location({"kind": "onedrive"})
        with self.assertRaisesRegex(ValueError, "already go to"):
            self.store.add_backup_location({"kind": "folder", "folder": str(self.onedrive / "CutNine backups")})
        with self.assertRaisesRegex(ValueError, "Google Drive isn't set up"):
            self.store.add_backup_location({"kind": "google"})
        entry = self.store.run_backup()
        self.assertTrue(entry["ok"], entry)
        self.assertEqual(len(entry["copies"]), 3)
        for folder in (self.root / "CutNine backups", self.onedrive / "CutNine backups", usb):
            self.assertTrue((folder / entry["name"]).is_file(), folder)
        files = self.store.backup_view()["files"]
        self.assertEqual(sorted(f["location_label"] for f in files), sorted(["This computer", "OneDrive", str(usb)]))
        onedrive_id = view["locations"][1]["id"]
        self.assertEqual(self.store.backup_file(entry["name"], onedrive_id), self.onedrive / "CutNine backups" / entry["name"])

        # A copy that can't be written doesn't stop the others.
        self.store.cloud_finder = lambda: {"onedrive": None, "google": None}
        partial = self.store.run_backup()
        self.assertTrue(partial["ok"])
        self.assertEqual([f["label"] for f in partial["failed"]], ["OneDrive"])
        check = next(c for c in self.store._support_checks() if c["id"] == "site_backup")
        self.assertEqual(check["status"], "warn")

        # Removing a location keeps its backups but stops using it.
        view = self.store.remove_backup_location(onedrive_id)
        self.assertEqual(len(view["locations"]), 2)
        self.assertTrue((self.onedrive / "CutNine backups" / entry["name"]).is_file())
        with self.assertRaises(KeyError):
            self.store.remove_backup_location(onedrive_id)
        self.store.remove_backup_location(view["locations"][1]["id"])
        with self.assertRaisesRegex(ValueError, "Add another location"):
            self.store.remove_backup_location(view["locations"][0]["id"])

    def test_old_single_destination_is_kept(self) -> None:
        usb = self.root / "Old USB"
        usb.mkdir()
        self.store.data["backup"] = {"destination": "folder", "folder": str(usb), "keep": 5}
        view = self.store.backup_view()
        self.assertEqual([(l["kind"], l["path"]) for l in view["locations"]], [("folder", str(usb))])
        self.assertEqual(self.store.run_backup()["where"], str(usb))

    def test_backup_contains_data_and_files(self) -> None:
        entry = self.store.run_backup("manual", "Coach")
        self.assertTrue(entry["ok"], entry)
        self.assertTrue(entry["name"].endswith(".zip"))
        path = self.root / "CutNine backups" / entry["name"]
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            data = json.loads(archive.read("data.json"))
            manifest = json.loads(archive.read("idev-backup.json"))
        self.assertIn("files/player_photos/alex.jpg", names)
        self.assertIn("files/message_files/lineup.pdf", names)
        self.assertFalse(any("data_backups" in n or "support_log" in n for n in names))
        self.assertEqual(len(data["players"]), len(self.store.data["players"]))
        self.assertEqual(manifest["counts"]["players"], len(self.store.data["players"]))
        self.assertEqual(manifest["files"], 2)
        self.assertEqual(self.store.backup_view()["files"][0]["name"], entry["name"])

    def test_password_protected_backup_hides_key(self) -> None:
        self.onedrive_only()
        view = self.settings(protect=True, password=PASSWORD)
        self.assertTrue(view["protected"])
        self.assertNotIn("encrypt", json.dumps(view))
        entry = self.store.run_backup()
        self.assertTrue(entry["protected"])
        path = self.onedrive / "CutNine backups" / entry["name"]
        self.assertTrue(path.name.endswith(".cutninebackup"))
        self.assertTrue(site_backup.is_encrypted(path))
        out = self.root / "open.zip"
        site_backup.decrypt_file(path, out, PASSWORD)
        _manifest, data = site_backup.read_archive(out)
        self.assertNotIn("encrypt", data.get("backup", {}))
        self.assertIn("encrypt", self.store.data["backup"])

    def test_settings_validation(self) -> None:
        with self.assertRaisesRegex(ValueError, "full path"):
            self.store.add_backup_location({"kind": "folder", "folder": "relative/path"})
        with self.assertRaisesRegex(ValueError, "Enter a password"):
            self.settings(protect=True)
        with self.assertRaisesRegex(ValueError, "at least 8"):
            self.settings(protect=True, password="short")
        with self.assertRaisesRegex(ValueError, "time"):
            self.settings(frequency="daily", time="25:00")
        with self.assertRaisesRegex(ValueError, "other than the CutNine data folder"):
            self.store.add_backup_location({"kind": "folder", "folder": str(self.data_dir)})
        usb = self.root / "USB" / "idev"
        view = self.store.add_backup_location({"kind": "folder", "folder": str(usb)})
        self.assertTrue(usb.is_dir())
        self.assertEqual(view["locations"][-1]["path"], str(usb))
        self.assertEqual(self.settings(keep=5)["keep"], 5)
        # Keeping the password while changing other settings.
        self.settings(protect=True, password=PASSWORD)
        view = self.settings(protect=True, frequency="daily")
        self.assertTrue(view["protected"])
        self.assertFalse(self.settings()["protected"])

    def test_keeps_newest(self) -> None:
        self.settings(keep=5)
        folder = self.root / "CutNine backups"
        folder.mkdir()
        for day in range(1, 9):
            (folder / f"cutnine-backup-2026-01-0{day}-020000.zip").write_bytes(b"old")
        (folder / "notes.txt").write_text("not a backup")
        self.assertTrue(self.store.run_backup()["ok"])
        names = sorted(p.name for p in folder.iterdir())
        self.assertEqual(len([n for n in names if n.startswith("cutnine-backup-")]), 5)
        self.assertIn("notes.txt", names)
        self.assertNotIn("cutnine-backup-2026-01-01-020000.zip", names)

    def test_old_backup_folder_and_names_are_kept_in_order(self) -> None:
        self.settings(keep=5)
        old = self.root / "idev backups"
        old.mkdir()
        for day in range(1, 6):
            (old / f"idev-backup-2026-01-0{day}-020000.zip").write_bytes(b"old")
        (old / "idev-backup-2026-01-06-020000.idevbackup").write_bytes(b"old")
        self.assertTrue(self.store.run_backup()["ok"])
        folder = self.root / "CutNine backups"
        self.assertFalse(old.exists())
        names = [p.name for p in site_backup.list_backups(folder)]
        self.assertEqual(len(names), 5)
        self.assertTrue(names[0].startswith("cutnine-backup-"))
        self.assertEqual(names[1], "idev-backup-2026-01-06-020000.idevbackup")
        self.assertEqual(names[-1], "idev-backup-2026-01-03-020000.zip")
        listed = {b["name"]: b for b in self.store.backup_view()["files"]}
        self.assertTrue(listed["idev-backup-2026-01-06-020000.idevbackup"]["protected"])

    def test_schedule_runs_when_due_and_retries_failures(self) -> None:
        view = self.settings(frequency="daily", time="03:00")
        self.assertTrue(view["next_run"])
        self.assertIsNone(self.store.run_due_backup())
        self.store.data["backup"]["next_run"] = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        entry = self.store.run_due_backup()
        self.assertTrue(entry["ok"])
        self.assertEqual(entry["kind"], "scheduled")
        upcoming = datetime.fromisoformat(self.store.data["backup"]["next_run"])
        self.assertGreater(upcoming, datetime.now(timezone.utc))
        self.assertEqual(upcoming.astimezone().strftime("%H:%M"), "03:00")

        self.onedrive_only()
        self.settings(frequency="daily", time="03:00")
        self.store.cloud_finder = lambda: {"onedrive": None, "google": None}
        self.store.data["backup"]["next_run"] = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        failed = self.store.run_due_backup()
        self.assertFalse(failed["ok"])
        retry = datetime.fromisoformat(self.store.data["backup"]["next_run"])
        self.assertLessEqual(retry, datetime.now(timezone.utc) + app.BACKUP_RETRY + timedelta(seconds=5))
        check = next(c for c in self.store._support_checks() if c["id"] == "site_backup")
        self.assertEqual(check["status"], "bad")
        self.assertEqual(self.store.support.recent("errors")[0]["area"], "Backups")

    def test_restore_replaces_data_and_files(self) -> None:
        self.settings(protect=True, password=PASSWORD, frequency="weekly")
        entry = self.store.run_backup()
        players = len(self.store.data["players"])
        with self.store.lock:
            self.store.data["players"] = []
            self.store._save()
        (self.data_dir / "player_photos" / "alex.jpg").unlink()
        (self.data_dir / "social_files").mkdir()
        (self.data_dir / "social_files" / "new.png").write_bytes(b"png")
        self.store.update_backup_settings({"frequency": "daily", "time": "05:00", "keep": 20,
                                           "protect": True})
        source = self.store.backup_file(entry["name"])
        with self.assertRaisesRegex(ValueError, "password protected"):
            self.store.restore_backup(source, "")
        with self.assertRaises(site_backup.BackupPasswordError):
            self.store.restore_backup(source, "wrong password")
        self.assertEqual(self.store.data["players"], [])
        result = self.store.restore_backup(source, PASSWORD, "Coach")
        self.assertEqual(len(self.store.data["players"]), players)
        self.assertTrue((self.data_dir / "player_photos" / "alex.jpg").is_file())
        self.assertFalse((self.data_dir / "social_files").exists())
        on_disk = json.loads((self.data_dir / "data.json").read_text())
        self.assertEqual(len(on_disk["players"]), players)
        # Backup settings are today's, not the backup's.
        self.assertEqual(self.store.data["backup"]["schedule"]["time"], "05:00")
        self.assertIn("encrypt", self.store.data["backup"])
        safety = self.data_dir / "data_backups" / result["safety_copy"]
        with zipfile.ZipFile(safety) as archive:
            self.assertIn("files/social_files/new.png", archive.namelist())
        self.assertEqual(self.store.data["backup"]["history"][0]["kind"], "restore")
        self.assertEqual(sorted(p.name for p in self.data_dir.iterdir() if p.name.startswith(".")), [])

    def test_restore_rejects_bad_archives(self) -> None:
        junk = self.root / "junk.zip"
        junk.write_bytes(b"not a zip")
        with self.assertRaisesRegex(ValueError, "isn't a CutNine backup"):
            self.store.restore_backup(junk)
        evil = self.root / "evil.zip"
        with zipfile.ZipFile(evil, "w") as archive:
            archive.writestr("idev-backup.json", json.dumps({"format": 1}))
            archive.writestr("data.json", json.dumps({"players": []}))
            archive.writestr("files/../../escape.txt", "x")
        with self.assertRaisesRegex(ValueError, "outside the data folder"):
            self.store.restore_backup(evil)
        self.assertFalse((self.root / "escape.txt").exists())
        self.assertTrue(self.store.data["players"])

    def test_backup_file_only_serves_backups(self) -> None:
        with self.assertRaises(KeyError):
            self.store.backup_file("../data.json")
        with self.assertRaises(KeyError):
            self.store.backup_file("idev-backup-2026-01-01-020000.zip")


class BackupHttpTests(unittest.TestCase):
    for _name in ("tearDown", "call", "_login", "login_coach", "login_player", "give_player_login"):
        locals()[_name] = getattr(test_app.HttpTests, _name)

    def setUp(self) -> None:
        test_app.HttpTests.setUp(self)
        self.backup_root = Path(self.tmp.name) / "backups"
        self.store.cloud_finder = lambda: {"onedrive": None, "google": None}
        status, view = self.call("POST", "/api/backups/locations", {"kind": "folder", "folder": str(self.backup_root)})
        self.assertEqual(status, 201, view)
        status, view = self.call("DELETE", f"/api/backups/locations/{view['locations'][0]['id']}")
        self.assertEqual((status, len(view["locations"])), (200, 1))
        self.location = view["locations"][0]["id"]
        status, _ = self.call("PUT", "/api/backups", {"frequency": "off", "keep": 10, "protect": True, "password": PASSWORD})
        self.assertEqual(status, 200)

    def raw(self, method: str, path: str, body: bytes = b"", headers: dict | None = None) -> tuple[int, bytes, dict]:
        conn = HTTPConnection(self.host, self.port, timeout=10)
        all_headers = {"Cookie": self.cookie or "", "X-CSRF-Token": self.csrf or "", **(headers or {})}
        conn.request(method, path, body=body, headers=all_headers)
        response = conn.getresponse()
        data = response.read()
        result = (response.status, data, dict(response.getheaders()))
        conn.close()
        return result

    def test_run_download_and_restore_upload(self) -> None:
        status, view = self.call("POST", "/api/backups/run", {})
        self.assertEqual(status, 200, view)
        name = view["made"]["name"]
        self.assertEqual(view["files"][0]["name"], name)
        self.assertEqual(view["files"][0]["location"], self.location)
        status, body, headers = self.raw("GET", f"/api/backups/files/{name}?location={self.location}")
        self.assertEqual(status, 200)
        self.assertTrue(body.startswith(site_backup.MAGIC))
        self.assertIn(name, headers["Content-Disposition"])
        status, fresh, headers = self.raw("GET", "/api/backups/download")
        self.assertEqual(status, 200)
        self.assertTrue(fresh.startswith(site_backup.MAGIC))
        # The server removes its work folder just after the body is sent.
        deadline = time.monotonic() + 3
        while any(p.name.startswith(".download-") for p in Path(self.tmp.name).iterdir()):
            self.assertLess(time.monotonic(), deadline, "download work folder was not cleaned up")
            time.sleep(0.02)

        status, _ = self.call("POST", "/api/backups/restore-upload", raw=fresh)
        self.assertEqual(status, 400)
        status, body, _ = self.raw("POST", "/api/backups/restore-upload", fresh, {"X-Backup-Password": "wrong%20one"})
        self.assertEqual(status, 400)
        self.assertIn("doesn't open", json.loads(body)["error"])
        status, body, _ = self.raw("POST", "/api/backups/restore-upload", fresh, {"X-Backup-Password": PASSWORD})
        self.assertEqual(status, 200, body)
        self.assertTrue(json.loads(body)["restored"])
        status, result = self.call("POST", "/api/backups/restore", {"name": name, "location": self.location, "password": PASSWORD})
        self.assertEqual(status, 200, result)
        status, support = self.call("GET", "/api/support")
        actions = [a["action"] for a in support["activity"]]
        self.assertIn("Restored a backup", actions)
        self.assertIn("Made a backup", actions)
        self.assertIn("Added a backup location", actions)
        self.assertIn("Removed a backup location", actions)

    def test_admin_only(self) -> None:
        status, player = self.call("POST", "/api/players", {"name": "Ava Lane", "position": "Catcher"})
        self.assertEqual(status, 201, player)
        pid = player["id"]
        username, password = self.give_player_login(pid)
        self.login_player(username, password)
        for method, path in (("GET", "/api/backups"), ("GET", "/api/backups/download"), ("POST", "/api/backups/run"),
                             ("POST", "/api/backups/locations")):
            status, _ = self.call(method, path, {} if method == "POST" else None)
            self.assertEqual(status, 403, path)


if __name__ == "__main__":
    unittest.main()
