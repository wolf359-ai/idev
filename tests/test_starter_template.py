#!/usr/bin/env python3
"""The new organization template: how a brand-new site starts, and what Reset to default goes back to."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app

TEMPLATE = ROOT / "templates" / "new-organization"
TEMPLATE_IMAGES = ("logo", "logo_light", "icon")


class TemplateFolderTests(unittest.TestCase):
    def test_template_is_complete_and_generic(self) -> None:
        raw = json.loads((TEMPLATE / "template.json").read_text(encoding="utf-8"))
        self.assertEqual(raw["club_name"], "Your Team")
        self.assertNotIn("alpha", json.dumps(raw).lower())
        self.assertEqual([kind for kind in app.BRAND_IMAGES if raw.get(kind)], list(TEMPLATE_IMAGES))
        for kind in TEMPLATE_IMAGES:
            data = (TEMPLATE / raw[kind]).read_bytes()
            self.assertEqual(app.sniff_image_type(data[:16]), "image/png", kind)
            self.assertLessEqual(len(data), app.MAX_BRAND_IMAGE_BYTES)
        self.assertEqual(app.clean_login_changes(raw["login"]), raw["login"])


class StarterTemplateStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.store = app.Store(Path(self.tmp.name) / "data.json")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_template_sets_the_look_and_reset_comes_back_to_it(self) -> None:
        view = self.store.apply_starter_template()
        self.assertEqual(view["club_name"], "Your Team")
        self.assertTrue(all(view[f"{kind}_version"] for kind in TEMPLATE_IMAGES))
        self.assertEqual(view["login"]["bg"], "#050b1a")
        self.assertTrue(view["starter"])
        self.assertEqual(view["starter_login"], view["login"])

        self.store.update_branding({"club_name": "Foothill Youth Baseball", "login": {"bg": "#000000"}}, "coach")
        self.store.remove_brand_image("logo", "coach")
        view = self.store.reset_branding("coach")
        self.assertEqual(view["club_name"], "Your Team")
        self.assertEqual(view["login"]["bg"], "#050b1a")
        self.assertTrue(view["logo_version"])
        self.assertEqual(len(list(self.store.brand_dir.iterdir())), len(TEMPLATE_IMAGES))

    def test_sites_without_the_template_keep_the_built_in_look(self) -> None:
        view = self.store.branding()
        self.assertEqual(view["club_name"], app.BRAND_DEFAULTS["club_name"])
        self.assertFalse(view["starter"])
        self.assertEqual(view["starter_login"], app.LOGIN_DEFAULTS)
        self.store.update_branding({"club_name": "Somewhere"}, "coach")
        self.assertEqual(self.store.reset_branding("coach")["club_name"], app.BRAND_DEFAULTS["club_name"])

    def test_a_broken_template_changes_nothing(self) -> None:
        bad = Path(self.tmp.name) / "bad"
        bad.mkdir()
        (bad / "template.json").write_text('{"club_name": "X", "logo": "missing.png"}')
        with self.assertRaises(OSError):
            self.store.apply_starter_template(bad)
        (bad / "template.json").write_text("{not json")
        with self.assertRaises(ValueError):
            self.store.apply_starter_template(bad)
        self.assertEqual(self.store.branding()["club_name"], app.BRAND_DEFAULTS["club_name"])
        self.assertFalse(self.store.branding()["starter"])


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class StartupTests(unittest.TestCase):
    def start(self, folder: Path) -> str:
        port = free_port()
        env = {k: v for k, v in os.environ.items() if not k.startswith("IDEV_")}
        env.update(IDEV_DATA=str(folder / "data.json"), IDEV_PORT=str(port), IDEV_HOST="127.0.0.1")
        log = folder / "server.log"
        with open(log, "w") as out:
            proc = subprocess.Popen([sys.executable, "app.py"], cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT)
        try:
            for _ in range(120):
                time.sleep(0.25)
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/branding", timeout=1) as resp:
                        club = json.loads(resp.read())["club_name"]
                    break
                except OSError:
                    continue
            else:
                self.fail(log.read_text())
        finally:
            proc.terminate()
            proc.wait(timeout=10)
        return club

    def test_only_a_brand_new_site_starts_from_the_template(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fresh = Path(tmp) / "fresh"
            fresh.mkdir()
            self.assertEqual(self.start(fresh), "Your Team")
            self.assertIn("new organization template", (fresh / "server.log").read_text())
            self.assertEqual(self.start(fresh), "Your Team")

            existing = Path(tmp) / "existing"
            existing.mkdir()
            store = app.Store(existing / "data.json")
            with store.lock:
                store._save()
            self.assertTrue((existing / "data.json").exists())
            self.assertEqual(self.start(existing), app.BRAND_DEFAULTS["club_name"])
            self.assertNotIn("new organization template", (existing / "server.log").read_text())


if __name__ == "__main__":
    unittest.main()
