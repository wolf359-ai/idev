import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app  # noqa: E402
import site_backup  # noqa: E402
import start  # noqa: E402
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

    def test_stored_names_unchanged(self):
        self.assertEqual(app.DATA_DIR_NAME, "idev data")
        self.assertEqual(site_backup.MAGIC, b"IDEVBAK1")
        self.assertEqual(site_backup.ENCRYPTED_SUFFIX, ".idevbackup")
        self.assertEqual(start.VERSION_FILE.name, ".idev_version")


if __name__ == "__main__":
    unittest.main()
