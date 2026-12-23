"""The Host Console: validation, sign-in, the HTTP checks, and running real organizations."""
from __future__ import annotations

import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import host_console  # noqa: E402
import host_ops  # noqa: E402


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_job(console: host_ops.Console, job_id: str, timeout: float = 90) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = console.job_view(job_id)
        if job["status"] != "running":
            return job
        time.sleep(0.2)
    raise AssertionError("The job didn't finish")


class TempHost(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="host-console-"))
        self.website = self.tmp / "website"
        self.website.mkdir()
        (self.website / "organizations.json").write_text(json.dumps({"domain": "cutnine.app", "organizations": []}))
        self.console = host_ops.Console(home=self.tmp / "home", website=self.website, start_threads=False)

    def tearDown(self) -> None:
        for org in list(self.console.config["orgs"]):
            self.console._stop(org)
        self.console.shutdown()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def add_record(self, code: str, port: int, **extra) -> dict:
        org = {"code": code, "name": code.title(), "instance": code.title(), "port": port, "setup": {}, **extra}
        self.console.config["orgs"].append(org)
        return org


class ValidationTests(TempHost):
    def test_port_problems(self) -> None:
        self.add_record("alpha", 8801)
        self.add_record("summit", 8802, archived={"when": "2026-11-12T19:30:00"})
        c = self.console
        self.assertEqual(c.port_problem("abc"), "Use a number for the port.")
        self.assertIn("1024 to 65535", c.port_problem("80"))
        self.assertEqual(c.port_problem("8801"), "Already used by Alpha.")
        self.assertIn("archived", c.port_problem("8802"))
        self.assertIn("Host Console", c.port_problem(str(host_ops.console_port())))
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            self.assertIn("Another program", c.port_problem(str(busy.getsockname()[1])))
        self.assertEqual(c.port_problem(str(free_port())), "")
        self.assertEqual(c.port_problem("8801", c.org("alpha")), "")

    def test_next_port_skips_used(self) -> None:
        self.add_record("alpha", 8766)
        self.assertGreater(self.console.next_port(), 8766)

    def test_code_problems(self) -> None:
        self.add_record("alpha", 8801)
        c = self.console
        self.assertIn("already used by Alpha", c.code_problem("alpha"))
        self.assertIn("reserved", c.code_problem("admin"))
        self.assertTrue(c.code_problem("Bad Code"))
        self.assertTrue(c.code_problem("-dash"))
        (c.home / "taken").mkdir()
        self.assertIn("folder named taken", c.code_problem("taken"))
        self.assertEqual(c.code_problem("westfield"), "")

    def test_state_hides_secrets(self) -> None:
        c = self.console
        c.save_alert_settings({"email": "admin@example.org", "smtp": {"host": "smtp.example.org", "password": "s3cret"},
                               "twilio": {"sid": "AC1", "token": "tok"}}, "admin")
        text = json.dumps(c.state())
        self.assertNotIn("s3cret", text)
        self.assertNotIn('"tok"', text)
        self.assertTrue(c.state()["alert_settings"]["smtp"]["password_set"])
        c.save_alert_settings({"smtp": {"host": "smtp2.example.org", "password": ""}}, "admin")
        self.assertEqual(c.config["alert_settings"]["smtp"]["password"], "s3cret")
        with self.assertRaises(host_ops.OpError):
            c.save_alert_settings({"email": "not an email"}, "admin")

    def test_config_is_private(self) -> None:
        self.console.save()
        if os.name != "nt":
            self.assertEqual(self.console.config_path.stat().st_mode & 0o777, 0o600)


class RenameTests(TempHost):
    def test_data_dir_follows_the_renamed_folder(self) -> None:
        old = self.tmp / "Documents" / "idev data - Foothill"
        org = {"code": "foothill", "data_dir": str(old)}
        old.mkdir(parents=True)
        self.assertEqual(self.console.data_dir(org), old)
        old.rename(old.with_name("CutNine data - Foothill"))
        self.assertEqual(self.console.data_dir(org), old.with_name("CutNine data - Foothill"))

    def test_copy_program_retires_old_launchers(self) -> None:
        source, target = self.tmp / "src", self.tmp / "dst"
        source.mkdir()
        (source / "Start CutNine.command").write_text("new")
        target.mkdir()
        (target / "Start idev.command").write_text("old")
        host_ops.copy_program(source, target)
        self.assertTrue((target / "Start CutNine.command").exists())
        self.assertFalse((target / "Start idev.command").exists())


class AuthTests(TempHost):
    def test_password_hash(self) -> None:
        record = host_console.hash_password("correct horse battery")
        self.assertTrue(host_console.verify_password("correct horse battery", record))
        self.assertFalse(host_console.verify_password("wrong", record))
        self.assertFalse(host_console.verify_password("x", {"salt": "bad"}))

    def test_setup_then_login_and_lockout(self) -> None:
        auth = host_console.Auth(self.console)
        self.assertTrue(auth.setup_code)
        with self.assertRaises(host_ops.OpError):
            auth.setup("nope", "admin", "correct horse battery")
        with self.assertRaises(host_ops.OpError):
            auth.setup(auth.setup_code, "admin", "short")
        token = auth.setup(auth.setup_code, "admin", "correct horse battery")
        self.assertEqual(auth.user(token), "admin")
        self.assertNotIn("correct horse", self.console.config_path.read_text())
        with self.assertRaises(host_ops.OpError):
            auth.setup("", "admin2", "correct horse battery")
        # A restarted console still knows the account and asks for no setup code.
        self.assertEqual(host_console.Auth(self.console).setup_code, "")

        self.assertTrue(auth.user(auth.login("1.2.3.4", "ADMIN", "correct horse battery")))
        for _ in range(host_console.LOGIN_MAX_FAILURES):
            with self.assertRaises(host_ops.OpError):
                auth.login("1.2.3.4", "admin", "wrong")
        with self.assertRaisesRegex(host_ops.OpError, "Too many"):
            auth.login("1.2.3.4", "admin", "correct horse battery")
        self.assertTrue(auth.login("5.6.7.8", "admin", "correct horse battery"))

    def test_session_idle_timeout_and_logout(self) -> None:
        auth = host_console.Auth(self.console)
        token = auth.setup(auth.setup_code, "admin", "correct horse battery")
        auth.sessions[token]["seen"] -= host_console.SESSION_IDLE + 1
        self.assertIsNone(auth.user(token))
        token = auth.login("1.1.1.1", "admin", "correct horse battery")
        auth.logout(token)
        self.assertIsNone(auth.user(token))

    def test_change_password_signs_out_other_sessions(self) -> None:
        auth = host_console.Auth(self.console)
        first = auth.setup(auth.setup_code, "admin", "correct horse battery")
        with self.assertRaises(host_ops.OpError):
            auth.change_password("admin", "wrong", "another good password")
        auth.change_password("admin", "correct horse battery", "another good password")
        self.assertIsNone(auth.user(first))
        self.assertTrue(auth.login("1.1.1.1", "admin", "another good password"))


class HttpTests(TempHost):
    def setUp(self) -> None:
        super().setUp()
        self.server = host_console.Server(("127.0.0.1", 0), self.console)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.cookie = ""

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def call(self, method: str, path: str, body: dict | None = None, headers: dict | None = None) -> tuple[int, dict, dict]:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header("X-Console", "1")
        if self.cookie:
            request.add_header("Cookie", self.cookie)
        for name, value in (headers or {}).items():
            request.add_header(name, value)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                raw, status, got = response.read(), response.status, response.headers
        except urllib.error.HTTPError as exc:
            raw, status, got = exc.read(), exc.code, exc.headers
        cookie = got.get("Set-Cookie")
        if cookie:
            self.cookie = cookie.split(";")[0]
        try:
            return status, json.loads(raw), got
        except ValueError:
            return status, {"raw": raw}, got

    def test_pages_and_checks(self) -> None:
        status, body, headers = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Host Console", body["raw"])
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertEqual(self.call("GET", "/../host_ops.py")[0], 404)
        self.assertEqual(self.call("GET", "/api/state")[0], 401)
        self.assertTrue(self.call("GET", "/api/session")[1]["setup_needed"])

        # No custom header, or a foreign Origin, is refused before anything else.
        request = urllib.request.Request(self.base + "/api/login", data=b"{}", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=10)
        self.assertEqual(caught.exception.code, 403)
        self.assertEqual(self.call("POST", "/api/logout", {}, {"Origin": "https://evil.example"})[0], 403)

        code = self.server.auth.setup_code
        status, _, headers = self.call("POST", "/api/setup", {"code": code, "username": "admin", "password": "correct horse battery"})
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertNotIn("Secure", cookie)
        status, state, _ = self.call("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(state["orgs"], [])
        status, check, _ = self.call("GET", "/api/check?code=admin&port=80")
        self.assertIn("reserved", check["code"])
        self.assertIn("1024", check["port"])
        self.assertEqual(self.call("POST", "/api/orgs", {"name": "X", "code": "admin", "port": "9999"})[0], 400)

        self.call("POST", "/api/logout", {})
        self.assertEqual(self.call("GET", "/api/state")[0], 401)
        status, _, headers = self.call("POST", "/api/login", {"username": "admin", "password": "correct horse battery"},
                                       {"X-Forwarded-Proto": "https"})
        self.assertEqual(status, 200)
        self.assertIn("Secure", headers["Set-Cookie"])

    def test_maintenance_status_is_public(self) -> None:
        self.console.config["orgs"] = [
            {"code": "alpha", "name": "Alpha", "public_url": "https://Alpha.cutnine.app", "paused": {"how": "maintenance", "message": "Back at 9"}},
            {"code": "rays", "name": "Rays", "public_url": "https://rays.cutnine.app", "paused": {"how": "stop", "message": ""}},
            {"code": "foot", "name": "Foot", "public_url": "https://foot.cutnine.app", "paused": {"how": "message", "message": "Closed"}},
            {"code": "old", "name": "Old", "public_url": "https://old.cutnine.app", "paused": {"how": "stop"}, "archived": {"when": "x"}},
            {"code": "west", "name": "West", "public_url": "https://west.cutnine.app"},
        ]
        status, body, headers = self.call("GET", "/maintenance.json")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(body, {"version": 1, "sites": {"alpha.cutnine.app": {"message": "Back at 9"}, "rays.cutnine.app": {"message": ""}}})

    def test_large_body_refused(self) -> None:
        status, body, _ = self.call("POST", "/api/login", {"username": "x" * (host_console.MAX_BODY + 10), "password": ""})
        self.assertEqual(status, 400)
        self.assertIn("too large", body["error"])


class LifecycleTests(TempHost):
    """Runs the real program, so it is slower than the rest."""

    def test_organization_life(self) -> None:
        c = self.console
        port = free_port()
        job = wait_job(c, c.onboard({"name": "Westfield Youth Softball", "code": "westfield", "port": port,
                                     "contact": {"name": "Jo Coach", "email": "jo@example.org"}}, "admin"))
        self.assertEqual(job["status"], "done", job["error"])
        org = c.org("westfield")
        app = c.app_dir(org)
        settings = json.loads((app / "instance.json").read_text())
        self.assertEqual(settings["port"], port)
        self.assertEqual(Path(settings["data_folder"]), c.data_dir(org))
        self.assertFalse((app / "tests").exists())
        self.assertTrue(c.is_running(org))
        self.assertEqual(org["one_time"]["username"], "coach")
        first_password = org["one_time"]["password"]
        self.assertEqual(c.status(org)[0], "setup")
        listed = json.loads((self.website / "organizations.json").read_text())["organizations"]
        self.assertEqual(listed[0]["url"], "https://westfield.cutnine.app")
        self.assertTrue((self.website / "login" / "westfield" / "index.html").is_file())

        # Setup steps; the route step needs the public address to answer.
        with self.assertRaises(host_ops.OpError):
            c.action("westfield", "setup", {"step": "route"}, "admin")
        with mock.patch.object(c, "check_address", return_value=True):
            c.action("westfield", "setup", {"step": "route"}, "admin")
        c.action("westfield", "setup", {"step": "publish"}, "admin")
        c.action("westfield", "setup", {"step": "coach"}, "admin")
        self.assertEqual(c.status(org)[0], "running")

        # A crash is noticed and the program is started again.
        host_ops.stop_pid(org["pid"])
        time.sleep(0.3)
        c.supervise()
        self.assertTrue(c.is_running(org))
        self.assertTrue(any("Stopped unexpectedly" in e["text"] for e in org["events"]))

        # Reset makes a new one-time coach password.
        c.action("westfield", "reset-password", {}, "admin")
        self.assertNotEqual(org["one_time"]["password"], first_password)

        # Back up, change something, restore.
        c.action("westfield", "backup", {}, "admin")
        backup_name = c.backups(org)[0]["name"]
        data_file = c.data_dir(org) / "data.json"
        before = json.loads(data_file.read_text())
        c.action("westfield", "stop", {}, "admin")
        changed = dict(before, restore_marker=True)
        data_file.write_text(json.dumps(changed))
        job = wait_job(c, c.restore("westfield", backup_name, "westfield", "admin"))
        self.assertEqual(job["status"], "done", job["error"])
        self.assertNotIn("restore_marker", json.loads(data_file.read_text()))
        self.assertTrue(any(b["label"] == "Before restore" for b in c.backups(org)))

        # A new port is written to instance.json and needs a route fix.
        c.action("westfield", "start", {}, "admin")
        new_port = free_port()
        c.action("westfield", "port", {"port": new_port}, "admin")
        self.assertEqual(json.loads((app / "instance.json").read_text())["port"], new_port)
        self.assertEqual(org["route_fix"], port)
        self.assertTrue(c.answers(org, fresh=True))

        # Pause with a message shows on the Log In list.
        c.action("westfield", "pause", {"how": "message", "message": "Back in March"}, "admin")
        listed = json.loads((self.website / "organizations.json").read_text())["organizations"][0]
        self.assertEqual((listed["status"], listed["message"]), ("paused", "Back in March"))
        self.assertTrue(c.is_running(org))
        self.assertEqual(c.maintenance_status()["sites"], {})
        c.action("westfield", "resume", {}, "admin")
        self.assertEqual(json.loads((self.website / "organizations.json").read_text())["organizations"][0]["status"], "active")

        # Pause with the maintenance page keeps it running and lists its address for the Worker.
        c.action("westfield", "pause", {"how": "maintenance", "message": "Back by 9 pm"}, "admin")
        self.assertTrue(c.is_running(org))
        self.assertEqual(c.status(org)[2], "Maintenance page")
        host = urllib.parse.urlparse(org["public_url"]).hostname
        self.assertEqual(c.maintenance_status()["sites"], {host: {"message": "Back by 9 pm"}})
        with mock.patch.object(c, "check_address") as check:
            c.check_addresses()
        check.assert_not_called()
        c.action("westfield", "resume", {}, "admin")
        self.assertEqual(c.maintenance_status()["sites"], {})

        # An update installs, keeps instance.json and data, and can be rolled back.
        sha = "f" * 40
        fake = self.tmp / "update.zip"
        with zipfile.ZipFile(fake, "w") as archive:
            for path in app.rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts and path.name not in ("instance.json", ".idev_version"):
                    archive.write(path, "idev-main/" + path.relative_to(app).as_posix())
            archive.writestr("idev-main/NEW_FILE.txt", "new")
        c.config["latest"] = {"sha": sha}
        with mock.patch.object(c, "_download", return_value=fake):
            job = wait_job(c, c.update(["westfield"], "admin"))
        self.assertEqual(job["status"], "done", job["error"])
        self.assertTrue((app / "NEW_FILE.txt").is_file())
        self.assertEqual(host_ops.program_sha(app), sha)
        self.assertEqual(json.loads((app / "instance.json").read_text())["port"], new_port)
        self.assertTrue(c.is_running(org))
        self.assertTrue(org["previous_version"])
        c.rollback("westfield", "admin")
        self.assertFalse((app / "NEW_FILE.txt").exists())
        self.assertTrue(c.is_running(org))

        # Delete archives everything; restoring puts it back; remove deletes it.
        job = wait_job(c, c.archive("westfield", "westfield", "admin"))
        self.assertEqual(job["status"], "done", job["error"])
        self.assertFalse(c.is_running(org))
        self.assertEqual(c.status(org)[0], "archived")
        self.assertFalse((c.home / "westfield").exists())
        self.assertTrue(Path(org["archived"]["folder"]).is_dir())
        self.assertEqual(json.loads((self.website / "organizations.json").read_text())["organizations"], [])
        with self.assertRaises(host_ops.OpError):
            c.action("westfield", "start", {}, "admin")
        with zipfile.ZipFile(c.archive_zip(org)) as archive:
            self.assertIn("data/data.json", archive.namelist())
        c.action("westfield", "unarchive", {}, "admin")
        self.assertTrue((c.home / "westfield" / "data" / "data.json").is_file())
        job = wait_job(c, c.archive("westfield", "westfield", "admin"))
        folder = Path(org["archived"]["folder"])
        with self.assertRaises(host_ops.OpError):
            c.action("westfield", "remove", {"confirm": "nope"}, "admin")
        c.action("westfield", "remove", {"confirm": "westfield"}, "admin")
        self.assertFalse(folder.exists())
        self.assertEqual(c.config["orgs"], [])
        texts = [a["text"] for a in c.activity]
        self.assertIn("Onboarded Westfield Youth Softball on port " + str(port), texts)
        self.assertIn("Removed Westfield Youth Softball permanently", texts)

    def test_failed_onboarding_leaves_nothing(self) -> None:
        c = self.console
        with mock.patch.object(c, "_start", side_effect=host_ops.OpError("It didn't start")):
            job = wait_job(c, c.onboard({"name": "Broken", "code": "broken", "port": free_port()}, "admin"))
        self.assertEqual(job["status"], "failed")
        self.assertEqual(c.config["orgs"], [])
        self.assertFalse((c.home / "broken").exists())

    def test_gives_up_after_repeated_crashes(self) -> None:
        c = self.console
        org = self.add_record("crashy", free_port(), want_running=True,
                              restarts=[time.time()] * host_ops.MAX_RESTARTS)
        c.supervise()
        self.assertFalse(org["want_running"])
        self.assertEqual(c.status(org)[0], "problem")
        self.assertTrue(any(a["rule"] == "stop" for a in c.config["alerts"]))


class ResetPasswordOptionTests(unittest.TestCase):
    def test_reset_marks_one_time(self) -> None:
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            data.mkdir()
            env = {k: v for k, v in os.environ.items() if not k.startswith("IDEV_")}
            env["IDEV_DATA"] = str(data / "data.json")
            result = subprocess.run([sys.executable, str(ROOT / "app.py"), "--reset-coach-password"], env=env,
                                    capture_output=True, text=True, timeout=60)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("no data yet", result.stdout + result.stderr)
            (data / "data.json").write_text(json.dumps({"auth": {"admin_setup": False, "admin_one_time": False}}))
            result = subprocess.run([sys.executable, str(ROOT / "app.py"), "--reset-coach-password"], env=env,
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            auth = json.loads((data / "data.json").read_text())["auth"]
            self.assertTrue(auth["admin_setup"])
            self.assertTrue(auth["admin_one_time"])


if __name__ == "__main__":
    unittest.main()
