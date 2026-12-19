import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app  # noqa: E402
import instance_config  # noqa: E402
import start  # noqa: E402


class InstanceConfigTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, settings):
        (self.root / instance_config.FILE_NAME).write_text(
            settings if isinstance(settings, str) else json.dumps(settings), encoding="utf-8"
        )

    def test_no_file_means_single_copy(self):
        self.assertEqual(instance_config.load(self.root), {})
        env = {}
        instance_config.apply({}, env)
        self.assertEqual(env, {})

    def test_full_settings(self):
        self.write({"name": " Foothill ", "port": 8766, "data_folder": "~/Foothill data",
                    "public_url": "https://foothill.cutnine.app/"})
        settings = instance_config.load(self.root)
        self.assertEqual(settings["name"], "Foothill")
        self.assertEqual(settings["port"], 8766)
        self.assertEqual(settings["data_folder"], Path("~/Foothill data").expanduser())
        self.assertEqual(settings["public_url"], "https://foothill.cutnine.app")
        env = {}
        instance_config.apply(settings, env)
        self.assertEqual(env, {
            "CUTNINE_INSTANCE": "Foothill",
            "CUTNINE_PORT": "8766",
            "CUTNINE_DATA": str(Path("~/Foothill data").expanduser() / "data.json"),
            "CUTNINE_PUBLIC_URL": "https://foothill.cutnine.app",
        })

    def test_settings_set_by_hand_win(self):
        self.write({"name": "Foothill", "port": 8766})
        env = {"CUTNINE_PORT": "9000"}
        instance_config.apply(instance_config.load(self.root), env)
        self.assertEqual(env["CUTNINE_PORT"], "9000")
        self.assertEqual(env["CUTNINE_INSTANCE"], "Foothill")
        self.assertNotIn("CUTNINE_DATA", env)

    def test_old_settings_set_by_hand_still_win(self):
        self.write({"name": "Foothill", "port": 8766})
        env = {"IDEV_PORT": "9000"}
        instance_config.apply(instance_config.load(self.root), env)
        self.assertEqual(env, {"IDEV_PORT": "9000", "CUTNINE_INSTANCE": "Foothill"})

    def test_relative_data_folder_is_inside_program_folder(self):
        self.write({"name": "Alpha", "data_folder": "data here"})
        self.assertEqual(instance_config.load(self.root)["data_folder"], self.root / "data here")

    def test_mistakes_are_explained(self):
        cases = [
            ("{not json", "isn't valid JSON"),
            ("[1, 2]", "one {...} block"),
            ({"name": "Foothill", "prot": 8766}, "doesn't know: prot"),
            ({"port": 8766}, '"name"'),
            ({"name": "../Foothill"}, '"name"'),
            ({"name": "Foothill", "port": 80}, '"port"'),
            ({"name": "Foothill", "port": "8766"}, '"port"'),
            ({"name": "Foothill", "port": True}, '"port"'),
            ({"name": "Foothill", "data_folder": " "}, '"data_folder"'),
            ({"name": "Foothill", "public_url": "foothill.cutnine.app"}, '"public_url"'),
        ]
        for settings, message in cases:
            with self.subTest(settings=settings):
                self.write(settings)
                with self.assertRaises(instance_config.InstanceError) as caught:
                    instance_config.load(self.root)
                self.assertIn(message, str(caught.exception))

    def test_data_folder_can_only_be_used_by_one_copy(self):
        folder = self.root / "data"
        first = instance_config.lock_data_folder(folder)
        self.assertIsNotNone(first)
        self.assertIsNone(instance_config.lock_data_folder(folder))
        first.close()
        again = instance_config.lock_data_folder(folder)
        self.assertIsNotNone(again)
        again.close()

    def test_each_organization_gets_its_own_default_folder(self):
        (self.root / "Documents").mkdir()
        self.assertEqual(app.default_data_path(self.root),
                         self.root / "Documents" / "CutNine data" / "data.json")
        self.assertEqual(app.default_data_path(self.root, instance="Foothill"),
                         self.root / "Documents" / "CutNine data - Foothill" / "data.json")

    def test_updates_never_replace_the_settings_file(self):
        self.assertIn(instance_config.FILE_NAME, start.KEEP)


if __name__ == "__main__":
    unittest.main()
