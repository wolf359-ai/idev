import re
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
import site_backup  # noqa: E402
import start  # noqa: E402
import app_identity  # noqa: E402
from app_identity import APP_NAME  # noqa: E402


class AppNameTests(unittest.TestCase):
    def test_modules_share_one_name(self):
        self.assertEqual(app.APP_NAME, APP_NAME)
        self.assertEqual(site_backup.APP_NAME, APP_NAME)
        self.assertEqual(start.APP_NAME, APP_NAME)

    def test_page_script_matches(self):
        script = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        found = re.search(r'const APP_NAME = "([^"]*)";', script)
        self.assertIsNotNone(found)
        self.assertEqual(found.group(1), APP_NAME)

    def test_internal_names_unchanged(self):
        self.assertEqual(site_backup.MAGIC, b"IDEVBAK1")
        self.assertEqual(site_backup.MANIFEST_NAME, "idev-backup.json")
        self.assertEqual(start.VERSION_FILE.name, ".idev_version")

    def test_new_settings_win_over_old_ones(self):
        env = {"IDEV_PORT": "9000", "CUTNINE_PORT": "9100", "IDEV_HOST": "127.0.0.1"}
        self.assertEqual(app_identity.setting("PORT", environ=env), "9100")
        self.assertEqual(app_identity.setting("HOST", environ=env), "127.0.0.1")
        self.assertEqual(app_identity.setting("DATA", "x", environ=env), "x")
        self.assertTrue(app_identity.has_setting("HOST", environ=env))
        self.assertFalse(app_identity.has_setting("DATA", environ=env))

    def test_notifier_reads_old_and_new_settings(self):
        old = app.Notifier({"IDEV_SMTP_HOST": "smtp.old.test", "IDEV_SMTP_PORT": "465"})
        self.assertEqual((old._env["smtp_host"], old._env["smtp_port"]), ("smtp.old.test", 465))
        both = app.Notifier({"IDEV_SMTP_HOST": "smtp.old.test", "CUTNINE_SMTP_HOST": "smtp.new.test"})
        self.assertEqual(both._env["smtp_host"], "smtp.new.test")

    def test_old_launchers_retire_once_the_new_ones_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Start idev.command").write_text("old")
            (root / "Start idev.bat").write_text("old")
            (root / "Start CutNine.command").write_text("new")
            with mock.patch.object(start, "ROOT", root), mock.patch("builtins.print"):
                start.prepare_launchers()
            self.assertFalse((root / "Start idev.command").exists())
            self.assertTrue((root / "Start idev.bat").exists())
            self.assertTrue((root / "Start CutNine.command").stat().st_mode & 0o100)

    def test_repo_ships_the_new_launchers(self):
        for name in ("Start CutNine.command", "Start CutNine.bat"):
            self.assertTrue((ROOT / name).is_file(), name)
        self.assertFalse((ROOT / "Start idev.command").exists())


if __name__ == "__main__":
    unittest.main()
