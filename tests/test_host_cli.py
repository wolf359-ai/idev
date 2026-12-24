"""host_cli.py: managing the Host Console's organizations from Terminal."""
from __future__ import annotations

import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import host_cli  # noqa: E402
import host_console  # noqa: E402
import host_ops  # noqa: E402
import instance_config  # noqa: E402


def write_config(home: Path, orgs: list[dict]) -> None:
    home.mkdir(parents=True, exist_ok=True)
    (home / "console.json").write_text(json.dumps({"orgs": orgs}))


def org_record(code: str, port: int) -> dict:
    return {"code": code, "name": code.title(), "instance": code.title(), "port": port, "setup": {},
            "public_url": f"https://{code}.cutnine.app"}


class CliBase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="host-cli-"))
        self.home = self.tmp / "home"
        self.website = self.tmp / "website"
        self.website.mkdir()
        (self.website / "organizations.json").write_text(json.dumps({"domain": "cutnine.app", "organizations": []}))
        write_config(self.home, [org_record("alpha", 18731), org_record("rays", 18732)])
        data = self.home / "alpha" / "data"
        data.mkdir(parents=True)
        (data / "data.json").write_text(json.dumps({"players": []}))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "stderr", err):
            code = host_cli.main(list(argv), out=out, home=self.home, website=self.website)
        return code, out.getvalue(), err.getvalue()

    def config(self) -> dict:
        return json.loads((self.home / "console.json").read_text())


class LocalTests(CliBase):
    """The Host Console isn't running: the command does the work itself."""

    def test_status_pause_resume_and_backups(self) -> None:
        code, out, _ = self.run_cli("status")
        self.assertEqual(code, 0)
        self.assertIn("isn't running", out)
        self.assertIn("alpha", out)
        self.assertIn("https://rays.cutnine.app", out)

        code, out, _ = self.run_cli("pause", "rays", "--maintenance", "--message", "Back by 9 pm.")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.config()["orgs"][1]["paused"]["how"], "maintenance")
        activity = json.loads((self.home / "activity.json").read_text())
        self.assertEqual(activity[0]["who"], "Terminal")
        listed = json.loads((self.website / "organizations.json").read_text())["organizations"]
        self.assertEqual(listed[0]["status"], "paused")
        code, out, _ = self.run_cli("status", "rays")
        self.assertIn("Maintenance page: Back by 9 pm.", out)

        code, out, _ = self.run_cli("backup", "alpha")
        self.assertEqual(code, 0)
        self.assertIn("backup-", out)
        code, out, _ = self.run_cli("backups", "alpha")
        self.assertIn("Made by hand", out)

    def test_errors_are_plain(self) -> None:
        code, _, err = self.run_cli("start", "nope")
        self.assertEqual(code, 1)
        self.assertIn("no organization with that code", err)
        code, _, err = self.run_cli("backup", "rays")
        self.assertEqual(code, 1)
        self.assertIn("no data to back up", err)

    def test_console_login(self) -> None:
        with mock.patch("getpass.getpass", side_effect=["a much longer pass", "a much longer pass"]):
            code, out, err = self.run_cli("console-login", "--username", "ops")
        self.assertEqual(code, 0, err)
        account = self.config()["admin"]
        self.assertEqual(account["username"], "ops")
        self.assertTrue(host_console.verify_password("a much longer pass", account["password"]))
        with mock.patch("getpass.getpass", side_effect=["short", "short"]):
            self.assertEqual(self.run_cli("console-login", "--username", "ops")[0], 1)
        with mock.patch("getpass.getpass", side_effect=["a much longer pass", "different one!!"]):
            self.assertIn("don't match", self.run_cli("console-login", "--username", "ops")[2])

    def test_busy_while_another_holds_the_folder(self) -> None:
        claim = instance_config.lock_data_folder(self.home)
        try:
            code, _, err = self.run_cli("status")
        finally:
            claim.close()
        self.assertEqual(code, 1)
        self.assertIn("starting, or another host_cli.py is busy", err)


class RemoteTests(CliBase):
    """The Host Console is running: the command asks it to do the work."""

    def setUp(self) -> None:
        super().setUp()
        self.claim = instance_config.lock_data_folder(self.home)
        self.console = host_ops.Console(home=self.home, website=self.website, start_threads=False)
        self.server = host_console.Server(("127.0.0.1", 0), self.console)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.console.shutdown()
        self.claim.close()
        super().tearDown()

    def get_state(self, headers: dict) -> int:
        request = urllib.request.Request(self.base + "/api/state", headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status
        except urllib.error.HTTPError as exc:
            return exc.code

    def test_token_file_is_private_and_removed(self) -> None:
        path = self.home / host_console.TERMINAL_TOKEN_FILE
        saved = json.loads(path.read_text())
        self.assertEqual(saved["port"], self.server.server_address[1])
        if os.name != "nt":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        token = saved["token"]
        self.assertEqual(self.get_state({host_console.TERMINAL_HEADER: token}), 200)
        self.assertEqual(self.get_state({host_console.TERMINAL_HEADER: "wrong"}), 401)
        self.assertEqual(self.get_state({host_console.TERMINAL_HEADER: token, "CF-Connecting-IP": "203.0.113.9"}), 401,
                         "a request through the tunnel can't use the Terminal key")
        self.server.shutdown()
        self.server.server_close()
        self.assertFalse(path.exists())
        self.server = host_console.Server(("127.0.0.1", 0), self.console)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def test_commands_go_through_the_console(self) -> None:
        code, out, err = self.run_cli("status")
        self.assertEqual(code, 0, err)
        self.assertIn("running Host Console", out)

        code, out, err = self.run_cli("pause", "alpha", "--message", "Closed until March")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.console.org("alpha")["paused"], {**self.console.org("alpha")["paused"], "how": "message", "message": "Closed until March"})
        self.assertEqual(self.console.activity[0]["who"], "Terminal")

        code, out, err = self.run_cli("backup", "alpha")
        self.assertEqual(code, 0, err)
        name = self.console.backups(self.console.org("alpha"))[0]["name"]
        self.assertIn(name, out)
        (self.home / "alpha" / "data" / "data.json").write_text(json.dumps({"players": ["changed"]}))
        code, out, err = self.run_cli("restore", "alpha", name, "--yes")
        self.assertEqual(code, 0, err)
        self.assertIn("Put the backup's data in place...", out)
        self.assertEqual(json.loads((self.home / "alpha" / "data" / "data.json").read_text()), {"players": []})
        with mock.patch("builtins.input", return_value="nope"):
            code, _, err = self.run_cli("restore", "alpha", name)
        self.assertEqual(code, 1)
        self.assertIn("Type alpha to confirm", err)

        code, _, err = self.run_cli("rollback", "alpha")
        self.assertEqual(code, 1)
        self.assertIn("no previous version", err)

    def test_console_login_signs_everyone_out(self) -> None:
        session = self.server.auth._new_session("old")
        with mock.patch("getpass.getpass", side_effect=["a much longer pass", "a much longer pass"]):
            code, _, err = self.run_cli("console-login", "--username", "ops")
        self.assertEqual(code, 0, err)
        self.assertIsNone(self.server.auth.user(session))
        self.assertTrue(self.server.auth.login("127.0.0.1", "ops", "a much longer pass"))

    def test_page_sessions_cant_use_terminal_only_requests(self) -> None:
        self.server.auth.set_account("admin", "correct horse battery", "test")
        token = self.server.auth.login("127.0.0.1", "admin", "correct horse battery")
        request = urllib.request.Request(self.base + "/api/terminal/console-login", method="POST",
                                         data=json.dumps({"username": "x", "password": "y" * 12}).encode(),
                                         headers={"X-Console": "1", "Cookie": f"{host_console.SESSION_COOKIE}={token}"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=10)
        self.assertEqual(caught.exception.code, 400)
        self.assertEqual(self.console.config["admin"]["username"], "admin")


if __name__ == "__main__":
    unittest.main()
