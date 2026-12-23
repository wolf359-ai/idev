"""The work behind the Host Console: every organization on this computer.

Each organization the console creates lives in its own folder under the host
folder (~/CutNine unless CUTNINE_HOST_HOME says otherwise):

    ~/CutNine/<code>/app/       its copy of the program, with instance.json
    ~/CutNine/<code>/data/      its data (never touched by updates)
    ~/CutNine/<code>/backups/   backups the console makes
    ~/CutNine/<code>/logs/      what the program printed

The console starts each organization's program, restarts it if it stops on
its own, backs it up every night, installs updates with a way back, keeps the
website's Log In list (website/organizations.json) in step, and alerts the
administrator when something goes wrong. Organizations set up before the
console can be added as they are; their folders stay where they were.
"""

from __future__ import annotations

import json
import os
import platform
import re
import secrets
import shutil
import signal
import smtplib
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from typing import Callable

import instance_config
import site_backup
from app_identity import APP_NAME, DATA_DIR_NAME, LEGACY_DATA_DIR_NAME

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import organizations as registry  # noqa: E402

REPO = "wolf359-ai/idev"
BRANCH = "main"
REFS_URL = f"https://github.com/{REPO}.git/info/refs?service=git-upload-pack"
COMMIT_URL = f"https://api.github.com/repos/{REPO}/commits/{BRANCH}"
ZIP_URL = f"https://github.com/{REPO}/archive/refs/heads/{BRANCH}.zip"

CONSOLE_PORT_DEFAULT = 8760
DOMAIN = registry.DOMAIN
# Never copied into an organization's program folder, and never replaced by
# an update: data, local settings and things only the console's own copy needs.
PROGRAM_SKIP = {
    ".git", ".cursor", "__pycache__", ".venv", "venv", ".pytest_cache",
    "data.json", "data.json.tmp", "data.json.moved", "data_backups", "support_log.json",
    instance_config.FILE_NAME, ".idev_version",
    "docs", "tests", "website", "guide_src",
}
VERSION_MARK = ".idev_version"
PREVIOUS = "app-previous"

SUPERVISE_SECONDS = 3
ADDRESS_CHECK_SECONDS = 5 * 60
UPDATE_CHECK_SECONDS = 6 * 60 * 60
START_WAIT_SECONDS = 40
STOP_WAIT_SECONDS = 10
# Restarted this many times within RESTART_WINDOW, the console stops trying.
MAX_RESTARTS = 5
RESTART_WINDOW = 10 * 60
NIGHTLY_HOUR = 3
SUMMARY_HOUR = 7
KEEP_BACKUP_DAYS = 30
KEEP_BACKUPS_MIN = 3
DISK_ALERT_PERCENT = 85
ALERT_REPEAT_SECONDS = 60 * 60
MAX_EVENTS = 50
MAX_ALERTS = 200
MAX_ACTIVITY = 2000
LOG_ROTATE_BYTES = 5 * 1024 * 1024
MESSAGE_MAX = registry.MESSAGE_MAX
PAUSE_HOW = {"message": "Log In message only", "maintenance": "Maintenance page", "stop": "App stopped"}
CONTACT_MAX = 120
BACKUP_RE = re.compile(r"^backup-(\d{8}-\d{6})(?:-([a-z-]+))?\.zip$")
BACKUP_LABELS = {
    "nightly": "Nightly",
    "manual": "Made by hand",
    "before-update": "Before update",
    "before-rollback": "Before roll back",
    "before-restore": "Before restore",
    "before-delete": "Before delete",
    "before-port": "Before port change",
}
ALERT_RULES = {
    "stop": "An organization stops unexpectedly",
    "address": "An address stops answering",
    "backup": "A nightly backup fails",
    "disk": f"Disk space passes {DISK_ALERT_PERCENT}%",
    "update": "An update fails or is rolled back",
    "daily": "Send a daily summary even when all is well",
}
ALERT_DEFAULTS = {"stop": True, "address": True, "backup": True, "disk": True, "update": True, "daily": False}


class OpError(ValueError):
    """A request the console refuses, with a message for the administrator."""


def now() -> datetime:
    return datetime.now().astimezone()


def stamp(when: datetime | None = None) -> str:
    return (when or now()).isoformat(timespec="seconds")


def friendly_time(when: datetime) -> str:
    return f"{when:%b} {when.day}, {when.hour % 12 or 12}:{when:%M} {'AM' if when.hour < 12 else 'PM'}"


def host_home() -> Path:
    return Path(os.environ.get("CUTNINE_HOST_HOME", "~/CutNine")).expanduser()


def console_port() -> int:
    try:
        return int(os.environ.get("CUTNINE_CONSOLE_PORT", CONSOLE_PORT_DEFAULT))
    except ValueError:
        return CONSOLE_PORT_DEFAULT


# --------------------------------------------------------------------- files

def write_json(path: Path, data: object, private: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if private and os.name != "nt":
        os.chmod(tmp, 0o600)
    tmp.replace(path)


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (OSError, ValueError) as exc:
        raise OpError(f"Couldn't read {path}: {exc}") from exc


def folder_bytes(folder: Path) -> int:
    total = 0
    if folder.is_dir():
        for path in folder.rglob("*"):
            try:
                if path.is_file():
                    total += path.stat().st_size
            except OSError:
                pass
    return total


def copy_program(source: Path, target: Path) -> None:
    """Copy a program folder, leaving out data and console-only things."""
    def ignore(_dir: str, names: list[str]) -> set[str]:
        return {n for n in names if n in PROGRAM_SKIP or n.endswith((".pyc", ".docx"))}

    shutil.copytree(source, target, ignore=ignore, dirs_exist_ok=True)
    for name in ("Start CutNine.command", "Start Host Console.command"):
        launcher = target / name
        if launcher.exists():
            launcher.chmod(0o755)
    for old in ("Start idev.command", "Start idev.bat"):
        if (target / old).exists():
            (target / old).unlink()


def program_sha(folder: Path) -> str:
    mark = folder / VERSION_MARK
    if mark.is_file():
        return mark.read_text(encoding="utf-8").strip()
    if (folder / ".git").exists() and shutil.which("git"):
        result = subprocess.run(["git", "rev-parse", "HEAD"], cwd=folder, capture_output=True, text=True)
        if result.returncode == 0:
            return result.stdout.strip()
    return ""


def program_version(folder: Path) -> str:
    try:
        number = (folder / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        number = ""
    sha = program_sha(folder)
    if number and sha:
        return f"{number} ({sha[:7]})"
    return number or (sha[:7] if sha else "Unknown")


# ----------------------------------------------------------------- downloads

def fetch(url: str, timeout: float = 20) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "cutnine-host-console"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.URLError as exc:
        if not isinstance(exc.reason, ssl.SSLError) or not shutil.which("curl"):
            raise
    return subprocess.run(
        ["curl", "-fsSL", "--max-time", str(int(timeout)), "-A", "cutnine-host-console", url],
        check=True, capture_output=True,
    ).stdout


def latest_commit() -> str:
    try:
        text = fetch(REFS_URL, timeout=10).decode("utf-8", "replace")
        for sha, name in re.findall(r"([0-9a-f]{40}) ([^\s\0]+)", text):
            if name == f"refs/heads/{BRANCH}":
                return sha
    except Exception:  # noqa: BLE001 - fall back to the API
        pass
    return json.loads(fetch(COMMIT_URL, timeout=10))["sha"]


def install_zip(zip_path: Path, target: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path) as archive:
            archive.extractall(tmp)
        dirs = [p for p in Path(tmp).iterdir() if p.is_dir()]
        if len(dirs) != 1:
            raise OpError("The downloaded update didn't look right, so it wasn't installed")
        copy_program(dirs[0], target)


# ------------------------------------------------------------------- network

def port_in_use(port: int) -> bool:
    for host in ("0.0.0.0", "127.0.0.1"):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            if os.name != "nt":
                # Like the app's own server, so a port a program just let go of (TIME_WAIT) counts as free.
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, port))
            except OSError:
                return True
    return False


def health(url: str, timeout: float = 3) -> dict | None:
    try:
        request = urllib.request.Request(url.rstrip("/") + "/api/health", headers={"User-Agent": "cutnine-host-console"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("app") == "idev" else None


# ----------------------------------------------------------------- processes

def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(handle)
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop_pid(pid: int, wait: float = STOP_WAIT_SECONDS) -> None:
    if not pid_alive(pid):
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        return
    os.kill(pid, signal.SIGTERM)
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if not pid_alive(pid):
            return
        time.sleep(0.2)
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


class Running:
    """One organization's program process, started now or found from before."""

    def __init__(self, pid: int, popen: subprocess.Popen | None = None, log_offset: int = 0):
        self.pid = pid
        self.popen = popen
        self.log_offset = log_offset
        self.started = time.time()
        self.stopping = False

    def alive(self) -> bool:
        if self.popen is not None:
            return self.popen.poll() is None
        return pid_alive(self.pid)

    def exit_code(self) -> int | None:
        return self.popen.poll() if self.popen is not None else None

    def stop(self) -> None:
        self.stopping = True
        if self.popen is not None:
            if self.popen.poll() is None:
                self.popen.terminate()
                try:
                    self.popen.wait(STOP_WAIT_SECONDS)
                except subprocess.TimeoutExpired:
                    self.popen.kill()
                    self.popen.wait(5)
            return
        stop_pid(self.pid)


# --------------------------------------------------------------- host health

def memory_info() -> tuple[int, int] | None:
    """(used, total) bytes, or None when this computer doesn't say."""
    try:
        if sys.platform.startswith("linux"):
            values = {}
            for line in Path("/proc/meminfo").read_text().splitlines():
                key, _, rest = line.partition(":")
                values[key] = int(rest.split()[0]) * 1024
            total = values["MemTotal"]
            return total - values.get("MemAvailable", values.get("MemFree", 0)), total
        if sys.platform == "darwin":
            total = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout)
            out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
            page = int(re.search(r"page size of (\d+)", out).group(1))
            pages = {k: int(v) for k, v in re.findall(r"Pages ([a-z ]+):\s+(\d+)", out)}
            free = (pages.get("free", 0) + pages.get("inactive", 0) + pages.get("speculative", 0)) * page
            return total - free, total
        if os.name == "nt":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("avail", ctypes.c_ulonglong), ("pt", ctypes.c_ulonglong), ("pa", ctypes.c_ulonglong),
                            ("vt", ctypes.c_ulonglong), ("va", ctypes.c_ulonglong), ("ve", ctypes.c_ulonglong)]

            status = Status()
            status.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return status.total - status.avail, status.total
    except Exception:  # noqa: BLE001 - best effort
        return None
    return None


def host_started() -> float | None:
    try:
        if sys.platform.startswith("linux"):
            return time.time() - float(Path("/proc/uptime").read_text().split()[0])
        if sys.platform == "darwin":
            out = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True).stdout
            return float(re.search(r"sec = (\d+)", out).group(1))
        if os.name == "nt":
            import ctypes

            return time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000
    except Exception:  # noqa: BLE001 - best effort
        return None
    return None


def tunnel_running() -> bool | None:
    try:
        if os.name == "nt":
            out = subprocess.run(["tasklist"], capture_output=True, text=True).stdout
        else:
            out = subprocess.run(["ps", "-A", "-o", "comm="], capture_output=True, text=True).stdout
    except OSError:
        return None
    return "cloudflared" in out.lower()


# ------------------------------------------------------------------- console

class Console:
    """Everything the Host Console knows and does. Thread-safe."""

    def __init__(self, home: Path | None = None, program: Path = ROOT, website: Path | None = None,
                 python: str = sys.executable, start_threads: bool = True):
        self.home = (home or host_home()).expanduser()
        self.program = program
        self.website = website or (program / "website")
        self.python = python
        self.lock = threading.RLock()
        self.org_locks: dict[str, threading.Lock] = {}
        self.running: dict[str, Running] = {}
        self.health_cache: dict[str, tuple[float, bool]] = {}
        self.jobs: dict[str, dict] = {}
        self.stop_event = threading.Event()
        self.home.mkdir(parents=True, exist_ok=True)
        self.config_path = self.home / "console.json"
        self.activity_path = self.home / "activity.json"
        self.config = self._load_config()
        self.activity = read_json(self.activity_path, [])
        self.started = time.time()
        self._adopt_running()
        if start_threads:
            for target in (self._supervise_loop, self._schedule_loop):
                threading.Thread(target=target, daemon=True).start()

    # -- config -------------------------------------------------------------
    def _load_config(self) -> dict:
        config = read_json(self.config_path, {})
        if not isinstance(config, dict):
            raise OpError(f"{self.config_path} isn't valid")
        config.setdefault("orgs", [])
        config.setdefault("alerts", [])
        settings = config.setdefault("alert_settings", {})
        settings.setdefault("email", "")
        settings.setdefault("phone", "")
        rules = settings.setdefault("rules", {})
        for key, value in ALERT_DEFAULTS.items():
            rules.setdefault(key, value)
        settings.setdefault("smtp", {})
        settings.setdefault("twilio", {})
        config.setdefault("schedule", {})
        config.setdefault("latest", {})
        return config

    def save(self) -> None:
        with self.lock:
            write_json(self.config_path, self.config, private=True)

    def log(self, text: str, orgs: list[dict] | None = None, who: str = "Console") -> None:
        with self.lock:
            self.activity.insert(0, {"when": stamp(), "text": text, "codes": [o["code"] for o in orgs or []], "who": who})
            del self.activity[MAX_ACTIVITY:]
            write_json(self.activity_path, self.activity)

    def org(self, code: str) -> dict:
        code = str(code or "").strip().lower()
        with self.lock:
            for org in self.config["orgs"]:
                if org["code"] == code:
                    return org
        raise OpError("There's no organization with that code")

    def org_lock(self, code: str) -> threading.Lock:
        with self.lock:
            return self.org_locks.setdefault(code, threading.Lock())

    # -- folders -------------------------------------------------------------
    def folder(self, org: dict) -> Path:
        return self.home / org["code"]

    def app_dir(self, org: dict) -> Path:
        return Path(org["app_dir"]) if org.get("app_dir") else self.folder(org) / "app"

    def data_dir(self, org: dict) -> Path:
        if not org.get("data_dir"):
            return self.folder(org) / "data"
        folder = Path(org["data_dir"])
        if folder.name.startswith(LEGACY_DATA_DIR_NAME) and not folder.exists():
            renamed = folder.with_name(DATA_DIR_NAME + folder.name[len(LEGACY_DATA_DIR_NAME):])
            if renamed.is_dir():
                return renamed
        return folder

    def backup_dir(self, org: dict) -> Path:
        return self.folder(org) / "backups"

    def log_path(self, org: dict) -> Path:
        return self.folder(org) / "logs" / "app.log"

    def previous_dir(self, org: dict) -> Path:
        return self.folder(org) / PREVIOUS

    # -- validation ------------------------------------------------------------
    def port_problem(self, port: object, org: dict | None = None) -> str:
        try:
            number = int(str(port).strip())
        except ValueError:
            return "Use a number for the port."
        if not 1024 <= number <= 65535:
            return "Pick a port from 1024 to 65535."
        with self.lock:
            for other in self.config["orgs"]:
                if other is not org and other["port"] == number:
                    if other.get("archived"):
                        return f"Kept for {other['name']} (archived) so it can be restored. Pick another."
                    return f"Already used by {other['name']}."
        if number == console_port():
            return "Used by the Host Console itself."
        if (org is None or org["port"] != number) and port_in_use(number):
            return "Another program on this computer is using it."
        return ""

    def next_port(self) -> int:
        with self.lock:
            used = {o["port"] for o in self.config["orgs"]}
        port = max(used | {8765}) + 1
        while port in used or port == console_port() or port_in_use(port):
            port += 1
        return port

    def code_problem(self, code: str) -> str:
        try:
            code = registry.clean_code(code)
        except registry.RegistryError as exc:
            return str(exc)
        with self.lock:
            for other in self.config["orgs"]:
                if other["code"] == code:
                    return f"That code is already used by {other['name']}."
        if (self.home / code).exists():
            return f"A folder named {code} is already in {self.home}. Pick another code."
        return ""

    @staticmethod
    def clean_name(name: str) -> str:
        name = str(name or "").strip()
        if not instance_config.NAME_RE.fullmatch(name):
            raise OpError("Use up to 60 letters, numbers, spaces or . & ' _ - for the name, starting with a letter or number.")
        return name

    @staticmethod
    def clean_contact(raw: object) -> dict:
        raw = raw if isinstance(raw, dict) else {}
        contact = {key: str(raw.get(key) or "").strip()[:CONTACT_MAX] for key in ("name", "role", "email", "phone")}
        if contact["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", contact["email"]):
            raise OpError("That email address doesn't look right.")
        return contact

    # -- website Log In list ---------------------------------------------------
    def _registry(self, change: Callable[[dict], None]) -> None:
        path = self.website / "organizations.json"
        with self.lock:
            data = registry.load(path)
            change(data)
            registry.save(path, data)
            registry.build(data, self.website)

    def _registry_add(self, org: dict) -> None:
        def change(data: dict) -> None:
            data["organizations"] = [o for o in data["organizations"] if o["code"] != org["code"]]
            entry = {"code": org["code"], "name": org["name"], "url": org["public_url"], "status": "active"}
            if org.get("paused"):
                entry["status"] = "paused"
                if org["paused"].get("message"):
                    entry["message"] = org["paused"]["message"]
            data["organizations"].append(entry)
        self._registry(change)

    def _registry_remove(self, org: dict) -> None:
        self._registry(lambda data: data.update(organizations=[o for o in data["organizations"] if o["code"] != org["code"]]))

    # -- processes ---------------------------------------------------------------
    def _adopt_running(self) -> None:
        """Pick up organizations still running from before the console restarted."""
        for org in self.config["orgs"]:
            pid = int(org.get("pid") or 0)
            if org.get("archived") or not pid or not pid_alive(pid):
                continue
            answer = health(f"http://127.0.0.1:{org['port']}", timeout=2)
            if answer and answer.get("instance") == org["instance"]:
                self.running[org["code"]] = Running(pid)

    def is_running(self, org: dict) -> bool:
        proc = self.running.get(org["code"])
        return bool(proc and proc.alive())

    def answers(self, org: dict, fresh: bool = False) -> bool:
        cached = self.health_cache.get(org["code"])
        if cached and not fresh and time.time() - cached[0] < SUPERVISE_SECONDS:
            return cached[1]
        answer = health(f"http://127.0.0.1:{org['port']}", timeout=2)
        ok = bool(answer and answer.get("instance") == org["instance"])
        self.health_cache[org["code"]] = (time.time(), ok)
        return ok

    def _start(self, org: dict) -> None:
        """Start the program and wait until it answers. Raises OpError."""
        code = org["code"]
        if self.is_running(org):
            return
        answer = health(f"http://127.0.0.1:{org['port']}", timeout=2)
        if answer:
            who = f"another copy of {answer.get('instance')}" if answer.get("instance") != org["instance"] else "a copy started outside the console"
            raise OpError(f"Port {org['port']} is already answered by {who}. Close it, then start again.")
        if port_in_use(org["port"]):
            raise OpError(f"Another program on this computer is using port {org['port']}.")
        app = self.app_dir(org)
        if not (app / "app.py").is_file():
            raise OpError(f"The program folder {app} is missing app.py.")
        log = self.log_path(org)
        log.parent.mkdir(parents=True, exist_ok=True)
        if log.exists() and log.stat().st_size > LOG_ROTATE_BYTES:
            log.replace(log.with_name("app.log.1"))
        env = {k: v for k, v in os.environ.items() if not k.startswith(("IDEV_", "CUTNINE_"))}
        env["PYTHONUNBUFFERED"] = "1"
        handle = open(log, "ab")
        offset = handle.tell()
        handle.write(f"\n--- Started by the Host Console {stamp()} ---\n".encode())
        handle.flush()
        kwargs: dict = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            kwargs["start_new_session"] = True
        popen = subprocess.Popen([self.python, "app.py"], cwd=app, env=env, stdin=subprocess.DEVNULL,
                                 stdout=handle, stderr=subprocess.STDOUT, **kwargs)
        handle.close()
        proc = Running(popen.pid, popen, offset)
        self.running[code] = proc
        with self.lock:
            org["pid"] = popen.pid
        deadline = time.monotonic() + START_WAIT_SECONDS
        while time.monotonic() < deadline:
            if not proc.alive():
                break
            if self.answers(org, fresh=True):
                self._read_start_output(org, proc)
                self.save()
                return
            time.sleep(0.4)
        tail = self.log_tail(org, 6)
        proc.stop()
        self.running.pop(code, None)
        raise OpError(f"{org['name']} didn't start. Its last words: " + (" / ".join(tail) or "nothing"))

    def _read_start_output(self, org: dict, proc: Running) -> None:
        """Note the one-time coach password the program prints while it has one."""
        try:
            with open(self.log_path(org), "rb") as handle:
                handle.seek(proc.log_offset)
                text = handle.read().decode("utf-8", "replace")
        except OSError:
            return
        match = re.search(r"one-time password:\s*\n\s*username: (\S+)\s*\n\s*password: (\S+)", text)
        with self.lock:
            if match:
                org["one_time"] = {"username": match.group(1), "password": match.group(2)}
            else:
                org.pop("one_time", None)

    def _stop(self, org: dict) -> None:
        proc = self.running.pop(org["code"], None)
        if proc:
            proc.stop()
        with self.lock:
            org.pop("pid", None)
        self.health_cache.pop(org["code"], None)

    def log_tail(self, org: dict, lines: int = 40) -> list[str]:
        path = self.log_path(org)
        try:
            with open(path, "rb") as handle:
                handle.seek(0, os.SEEK_END)
                size = handle.tell()
                handle.seek(max(0, size - 16000))
                text = handle.read().decode("utf-8", "replace")
        except OSError:
            return []
        return [line for line in text.splitlines() if line.strip()][-lines:]

    def event(self, org: dict, text: str) -> None:
        with self.lock:
            events = org.setdefault("events", [])
            events.insert(0, {"when": stamp(), "text": text})
            del events[MAX_EVENTS:]

    # -- supervision ---------------------------------------------------------------
    def _supervise_loop(self) -> None:
        last_address = 0.0
        while not self.stop_event.wait(SUPERVISE_SECONDS):
            try:
                self.supervise()
                if time.time() - last_address > ADDRESS_CHECK_SECONDS:
                    last_address = time.time()
                    self.check_addresses()
            except Exception as exc:  # noqa: BLE001 - keep watching whatever happens
                print(f"Host Console: supervision problem: {exc}", flush=True)

    def supervise(self) -> None:
        with self.lock:
            orgs = [o for o in self.config["orgs"] if not o.get("archived")]
        for org in orgs:
            lock = self.org_lock(org["code"])
            if not lock.acquire(blocking=False):
                continue
            try:
                self._supervise_one(org)
            finally:
                lock.release()

    def _supervise_one(self, org: dict) -> None:
        proc = self.running.get(org["code"])
        if not org.get("want_running"):
            return
        if proc and proc.alive():
            return
        if proc and proc.stopping:
            return
        code = proc.exit_code() if proc else None
        self.running.pop(org["code"], None)
        tail = self.log_tail(org, 1)
        now_ts = time.time()
        with self.lock:
            restarts = [t for t in org.get("restarts", []) if now_ts - t < RESTART_WINDOW]
            org["restarts"] = restarts
        reason = f"Stopped unexpectedly (exit code {code})" if code is not None else "Stopped unexpectedly"
        if tail:
            reason += f". Last line: {tail[-1][:300]}"
        if len(restarts) >= MAX_RESTARTS:
            with self.lock:
                org["want_running"] = False
                org["problem"] = {"when": stamp(), "text": "Kept stopping, so the console stopped restarting it"}
            self.event(org, f"Stopped {MAX_RESTARTS} times in 10 minutes. The console stopped restarting it.")
            self.log(f"Gave up restarting {org['name']} after it stopped {MAX_RESTARTS} times", [org])
            self.alert("stop", f"{org['name']} keeps stopping. The console stopped restarting it.", "problem", key=f"giveup-{org['code']}")
            self.save()
            return
        self.event(org, reason)
        with self.lock:
            org["restarts"].append(now_ts)
            today = now().date().isoformat()
            crashes = org.setdefault("crashes", {})
            crashes[today] = crashes.get(today, 0) + 1
            for day in [d for d in crashes if d != today]:
                crashes.pop(day)
            org["problem"] = {"when": stamp(), "text": f"Stopped unexpectedly {self._times(crashes[today])} today"}
        try:
            self._start(org)
            self.log(f"Restarted {org['name']} after it stopped", [org])
            self.alert("stop", f"{org['name']} stopped unexpectedly. The console restarted it.", "problem")
        except OpError as exc:
            self.event(org, str(exc))
            self.alert("stop", f"{org['name']} stopped unexpectedly and didn't restart: {exc}", "problem", key=f"down-{org['code']}")
        self.save()

    @staticmethod
    def _times(n: int) -> str:
        return {1: "once", 2: "twice"}.get(n, f"{n} times")

    def check_addresses(self) -> None:
        with self.lock:
            orgs = [o for o in self.config["orgs"]
                    if not o.get("archived") and o.get("want_running") and o.get("public_url")
                    and (o.get("setup", {}).get("route") or o.get("added_existing")) and not o.get("route_fix")
                    and (o.get("paused") or {}).get("how") != "maintenance"]
        for org in orgs:
            ok = self.check_address(org)
            with self.lock:
                was = org.get("address_down")
                if ok and was:
                    org.pop("address_down", None)
                    self.event(org, "Its address is answering again")
                elif not ok and not was and self.is_running(org):
                    org["address_down"] = stamp()
                    self.event(org, f"{org['public_url']} isn't answering, though the program is running")
                    self.alert("address", f"{org['public_url']} isn't answering. Check the Cloudflare tunnel and route.", "problem",
                               key=f"address-{org['code']}")
        self.save()

    def check_address(self, org: dict) -> bool:
        answer = health(org["public_url"], timeout=8)
        return bool(answer and answer.get("instance") == org["instance"])

    # -- scheduled work --------------------------------------------------------------
    def _schedule_loop(self) -> None:
        while not self.stop_event.wait(30):
            try:
                self.run_schedule(now())
            except Exception as exc:  # noqa: BLE001
                print(f"Host Console: scheduled work problem: {exc}", flush=True)

    def run_schedule(self, when: datetime) -> None:
        sched = self.config["schedule"]
        today = when.date().isoformat()
        if when.hour >= NIGHTLY_HOUR and sched.get("nightly") != today:
            sched["nightly"] = today
            self.save()
            self.nightly_backups()
        if when.hour >= SUMMARY_HOUR and sched.get("summary") != today:
            sched["summary"] = today
            self.save()
            if self.config["alert_settings"]["rules"].get("daily"):
                self.send_summary()
        disk = shutil.disk_usage(self.home)
        if disk.used * 100 / disk.total >= DISK_ALERT_PERCENT and sched.get("disk") != today:
            sched["disk"] = today
            self.save()
            self.alert("disk", f"The host's disk is {disk.used * 100 // disk.total}% full. Backups stop when it is full.", "problem")
        checked = self.config["latest"].get("checked_ts", 0)
        if time.time() - checked > UPDATE_CHECK_SECONDS:
            try:
                self.check_updates()
            except Exception:  # noqa: BLE001 - offline is fine
                with self.lock:
                    self.config["latest"]["checked_ts"] = time.time()

    def nightly_backups(self) -> None:
        with self.lock:
            orgs = [o for o in self.config["orgs"] if not o.get("archived")]
        made, failed = [], []
        for org in orgs:
            try:
                with self.org_lock(org["code"]):
                    self.backup(org, "nightly")
                    self.prune_backups(org)
                made.append(org)
            except Exception as exc:  # noqa: BLE001
                failed.append(org)
                self.event(org, f"Nightly backup failed: {exc}")
                self.alert("backup", f"The nightly backup for {org['name']} failed: {exc}", "problem")
        if made:
            self.log(f"Nightly backups finished for {len(made)} organization{'s' if len(made) != 1 else ''}", made)
        self.save()

    # -- alerts ----------------------------------------------------------------------
    def alert(self, rule: str, text: str, level: str = "problem", key: str | None = None) -> None:
        settings = self.config["alert_settings"]
        key = key or text
        with self.lock:
            recent = [a for a in self.config["alerts"] if a.get("key") == key and a.get("open")
                      and time.time() - a.get("ts", 0) < ALERT_REPEAT_SECONDS]
            if recent:
                return
            record = {"id": secrets.token_hex(6), "when": stamp(), "ts": time.time(), "text": text, "level": level,
                      "open": True, "key": key, "rule": rule, "sent": []}
            self.config["alerts"].insert(0, record)
            del self.config["alerts"][MAX_ALERTS:]
        if settings["rules"].get(rule, True):
            record["sent"] = self.deliver(f"CutNine Host Console: {text}", text)
        self.save()

    def deliver(self, subject: str, text: str) -> list[str]:
        settings = self.config["alert_settings"]
        sent = []
        if settings.get("email") and settings["smtp"].get("host"):
            try:
                self.send_email(settings["email"], subject, text)
                sent.append("email")
            except Exception as exc:  # noqa: BLE001
                print(f"Host Console: couldn't email the alert: {exc}", flush=True)
        if settings.get("phone") and settings["twilio"].get("sid"):
            try:
                self.send_text(settings["phone"], text)
                sent.append("text")
            except Exception as exc:  # noqa: BLE001
                print(f"Host Console: couldn't text the alert: {exc}", flush=True)
        return sent

    def send_email(self, to: str, subject: str, body: str) -> None:
        smtp = self.config["alert_settings"]["smtp"]
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = smtp.get("from") or smtp.get("user") or to
        message["To"] = to
        message.set_content(body + "\n\nSent by the CutNine Host Console.")
        port = int(smtp.get("port") or 587)
        context = ssl.create_default_context()
        if port == 465:
            server = smtplib.SMTP_SSL(smtp["host"], port, context=context, timeout=20)
        else:
            server = smtplib.SMTP(smtp["host"], port, timeout=20)
            server.starttls(context=context)
        with server:
            if smtp.get("user"):
                server.login(smtp["user"], smtp.get("password", ""))
            server.send_message(message)

    def send_text(self, to: str, body: str) -> None:
        tw = self.config["alert_settings"]["twilio"]
        url = f"https://api.twilio.com/2010-04-01/Accounts/{urllib.parse.quote(tw['sid'])}/Messages.json"
        data = urllib.parse.urlencode({"To": to, "From": tw.get("from", ""), "Body": body[:1500]}).encode()
        request = urllib.request.Request(url, data=data, method="POST")
        import base64

        token = base64.b64encode(f"{tw['sid']}:{tw.get('token', '')}".encode()).decode()
        request.add_header("Authorization", f"Basic {token}")
        with urllib.request.urlopen(request, timeout=20) as response:
            response.read()

    def send_summary(self) -> None:
        state = self.state()
        lines = [f"{o['name']}: {o['status_label']}" + (f" ({o['status_detail']})" if o["status_detail"] else "")
                 for o in state["orgs"] if o["status"] != "archived"]
        disk = state["host"]["disk"]
        lines.append(f"Disk: {disk['percent']}% used")
        self.deliver("CutNine Host Console: daily summary", "\n".join(lines) or "No organizations yet.")

    def handle_alert(self, alert_id: str, who: str) -> None:
        with self.lock:
            for alert in self.config["alerts"]:
                if alert["id"] == alert_id:
                    alert["open"] = False
                    self.log(f"Marked an alert as handled: {alert['text']}", who=who)
                    self.save()
                    return
        raise OpError("That alert isn't there any more")

    def save_alert_settings(self, raw: dict, who: str) -> None:
        settings = self.config["alert_settings"]
        email = str(raw.get("email", settings["email"]) or "").strip()
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise OpError("That email address doesn't look right.")
        phone = str(raw.get("phone", settings["phone"]) or "").strip()[:40]
        with self.lock:
            settings["email"], settings["phone"] = email, phone
            rules = raw.get("rules")
            if isinstance(rules, dict):
                for key in ALERT_RULES:
                    if key in rules:
                        settings["rules"][key] = bool(rules[key])
            for group, fields in (("smtp", ("host", "port", "user", "password", "from")), ("twilio", ("sid", "token", "from"))):
                incoming = raw.get(group)
                if not isinstance(incoming, dict):
                    continue
                for field in fields:
                    if field not in incoming:
                        continue
                    value = str(incoming[field] or "").strip()[:200]
                    if field in ("password", "token") and not value:
                        continue
                    settings[group][field] = value
            self.save()
        self.log("Changed the alert settings", who=who)

    # -- backups ---------------------------------------------------------------------
    def backup(self, org: dict, label: str = "manual") -> Path:
        data_file = self.data_dir(org) / "data.json"
        if not data_file.is_file():
            raise OpError(f"{org['name']} has no data to back up yet.")
        folder = self.backup_dir(org)
        folder.mkdir(parents=True, exist_ok=True)
        when = now()
        out = folder / f"backup-{when.strftime('%Y%m%d-%H%M%S')}-{label}.zip"
        n = 0
        while out.exists():
            n += 1
            out = folder / f"backup-{(when + timedelta(seconds=n)).strftime('%Y%m%d-%H%M%S')}-{label}.zip"
        tmp = out.with_name(out.name + ".tmp")
        manifest = {"app": APP_NAME, "instance": org["instance"], "created": stamp(when), "label": BACKUP_LABELS.get(label, label),
                    "made_by": "Host Console"}
        site_backup.build_archive(data_file.read_text(encoding="utf-8"), self.data_dir(org), tmp, manifest)
        tmp.replace(out)
        with self.lock:
            org["last_backup"] = stamp(when)
        return out

    def backups(self, org: dict) -> list[dict]:
        folder = self.backup_dir(org)
        items = []
        if folder.is_dir():
            for path in folder.iterdir():
                match = BACKUP_RE.match(path.name)
                if not match:
                    continue
                when = datetime.strptime(match.group(1), "%Y%m%d-%H%M%S")
                items.append({"name": path.name, "when": when.isoformat(), "label": BACKUP_LABELS.get(match.group(2) or "", "Backup"),
                              "bytes": path.stat().st_size})
        return sorted(items, key=lambda b: b["when"], reverse=True)

    def prune_backups(self, org: dict) -> int:
        items = self.backups(org)
        cutoff = datetime.now() - timedelta(days=KEEP_BACKUP_DAYS)
        removed = 0
        for item in items[KEEP_BACKUPS_MIN:]:
            if datetime.fromisoformat(item["when"]) < cutoff:
                (self.backup_dir(org) / item["name"]).unlink(missing_ok=True)
                removed += 1
        return removed

    def _restore_from(self, org: dict, zip_path: Path) -> None:
        site_backup.read_archive(zip_path)
        data_dir = self.data_dir(org)
        staging = data_dir / ".restore-staging"
        if staging.exists():
            shutil.rmtree(staging)
        site_backup.extract_files(zip_path, staging)
        with zipfile.ZipFile(zip_path) as archive:
            data_bytes = archive.read(site_backup.DATA_NAME)
        site_backup.swap_in_files(data_dir, staging)
        shutil.rmtree(staging, ignore_errors=True)
        tmp = data_dir / "data.json.tmp"
        tmp.write_bytes(data_bytes)
        tmp.replace(data_dir / "data.json")

    # -- jobs --------------------------------------------------------------------------
    def job(self, title: str, steps: list[str], work: Callable[[Callable[[int], None]], object]) -> str:
        job_id = secrets.token_hex(8)
        record = {"id": job_id, "title": title, "steps": steps, "done": 0, "status": "running", "error": "", "result": None}
        with self.lock:
            self.jobs[job_id] = record
            for old in [k for k, v in self.jobs.items() if v["status"] != "running"][:-20]:
                self.jobs.pop(old, None)

        def step(n: int) -> None:
            record["done"] = n

        def run() -> None:
            try:
                record["result"] = work(step)
                record["done"] = len(steps)
                record["status"] = "done"
            except OpError as exc:
                record["status"], record["error"] = "failed", str(exc)
            except Exception as exc:  # noqa: BLE001 - report anything to the page
                record["status"], record["error"] = "failed", f"Something went wrong: {exc}"
            finally:
                self.save()

        threading.Thread(target=run, daemon=True).start()
        return job_id

    def job_view(self, job_id: str) -> dict:
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                raise OpError("That task isn't known. The console may have restarted.")
            return dict(job)

    # -- onboarding ----------------------------------------------------------------------
    def onboard(self, raw: dict, who: str) -> str:
        name = self.clean_name(raw.get("name"))
        code = str(raw.get("code") or "").strip().lower()
        problem = self.code_problem(code)
        if problem:
            raise OpError(problem)
        problem = self.port_problem(raw.get("port"))
        if problem:
            raise OpError(problem)
        port = int(str(raw.get("port")).strip())
        contact = self.clean_contact(raw.get("contact"))
        with self.lock:
            if any(o["instance"] == name for o in self.config["orgs"]):
                raise OpError(f"Another organization is already named {name}. Pick another name.")
        org = {"code": code, "name": name, "instance": name, "port": port, "public_url": f"https://{code}.{DOMAIN}",
               "contact": contact, "setup": {"route": False, "publish": False, "coach": False},
               "added": stamp(), "want_running": False}
        steps = [f"Create the folder {self.home / code}", f"Write instance.json (port {port})", f"Start {name}",
                 "Apply the new organization template", "Note the one-time coach password", "Add it to the Log In list"]

        def work(step: Callable[[int], None]) -> dict:
            with self.org_lock(code):
                with self.lock:
                    self.config["orgs"].append(org)
                try:
                    app = self.app_dir(org)
                    copy_program(self.program, app)
                    sha = program_sha(self.program)
                    if sha:
                        (app / VERSION_MARK).write_text(sha + "\n", encoding="utf-8")
                    self.data_dir(org).mkdir(parents=True, exist_ok=True)
                    step(1)
                    write_json(app / instance_config.FILE_NAME, {"name": name, "port": port,
                                                                  "data_folder": str(self.data_dir(org)),
                                                                  "public_url": org["public_url"]})
                    step(2)
                    org["want_running"] = True
                    self._start(org)
                    step(4)
                    step(5)
                    self._registry_add(org)
                except Exception:
                    with self.lock:
                        org["want_running"] = False
                    self._stop(org)
                    with self.lock:
                        if org in self.config["orgs"]:
                            self.config["orgs"].remove(org)
                    shutil.rmtree(self.folder(org), ignore_errors=True)
                    raise
            self.log(f"Onboarded {name} on port {port}", [org], who)
            return {"code": code}

        return self.job(f"Creating {name}", steps, work)

    def add_existing(self, raw: dict, who: str) -> dict:
        """Manage an organization that already has its own program folder."""
        folder = Path(str(raw.get("folder") or "").strip()).expanduser()
        if not folder.is_absolute() or not (folder / "app.py").is_file():
            raise OpError("Type the full path of the program folder: the one with app.py and instance.json in it.")
        try:
            settings = instance_config.load(folder)
        except instance_config.InstanceError as exc:
            raise OpError(str(exc)) from exc
        if not settings:
            raise OpError("That folder has no instance.json. Give it one with a name and port first.")
        if "port" not in settings:
            raise OpError("Its instance.json needs a port.")
        name = settings["name"]
        code = str(raw.get("code") or "").strip().lower()
        problem = self.code_problem(code)
        if problem:
            raise OpError(problem)
        port = settings["port"]
        with self.lock:
            for other in self.config["orgs"]:
                if other["port"] == port:
                    raise OpError(f"Its port {port} is already used by {other['name']}. Change its instance.json first.")
                if Path(other.get("app_dir") or "") == folder:
                    raise OpError(f"That folder is already managed as {other['name']}.")
        if "data_folder" in settings:
            data_file = Path(settings["data_folder"]) / "data.json"
        else:
            home = Path.home()
            parent = home
            for documents in (home / "Documents", home / "OneDrive" / "Documents"):
                if documents.is_dir():
                    parent = documents
                    break
            data_file = parent / f"{DATA_DIR_NAME} - {name}" / "data.json"
            old_file = parent / f"{LEGACY_DATA_DIR_NAME} - {name}" / "data.json"
            if not data_file.parent.exists() and old_file.parent.is_dir():
                data_file = old_file
        org = {"code": code, "name": name, "instance": name, "port": port,
               "public_url": settings.get("public_url") or f"https://{code}.{DOMAIN}",
               "app_dir": str(folder), "data_dir": str(data_file.parent), "contact": self.clean_contact(raw.get("contact")),
               "setup": {"route": True, "publish": True, "coach": True}, "added": stamp(), "added_existing": True,
               "want_running": True}
        with self.lock:
            self.config["orgs"].append(org)
        answer = health(f"http://127.0.0.1:{port}", timeout=2)
        note = ""
        if answer and answer.get("instance") == name:
            org["want_running"] = False
            note = "It is running in its own window now. Close that window, then press Start here so the console looks after it."
        else:
            try:
                self._start(org)
            except OpError as exc:
                org["want_running"] = False
                note = str(exc)
        self.save()
        self.log(f"Added {name}, which was already set up, from {folder}", [org], who)
        return {"code": code, "note": note}

    def mark_setup(self, org: dict, step: str, who: str) -> None:
        if step not in ("route", "publish", "coach"):
            raise OpError("Unknown setup step")
        if step == "route" and not self.check_address(org):
            raise OpError(f"{org['public_url']} isn't answering yet. Check the route's subdomain and service, then try again.")
        with self.lock:
            org.setdefault("setup", {})[step] = True
            if step == "route":
                org.pop("route_fix", None)
                org.pop("address_down", None)
        texts = {"route": f"Confirmed the Cloudflare route for {org['name']}",
                 "publish": f"Published the Log In list for {org['name']}",
                 "coach": f"Sent the coach their sign-in for {org['name']}"}
        self.log(texts[step], [org], who)
        self.save()

    # -- everyday actions ------------------------------------------------------------------
    def action(self, code: str, name: str, raw: dict, who: str) -> dict:
        org = self.org(code)
        with self.org_lock(org["code"]):
            return self._action(org, name, raw, who)

    def _action(self, org: dict, name: str, raw: dict, who: str) -> dict:
        archived = bool(org.get("archived"))
        if archived and name not in ("unarchive", "remove"):
            raise OpError(f"{org['name']} is archived. Restore it first.")
        if name == "start":
            org["want_running"] = True
            org.pop("problem", None)
            org["restarts"] = []
            self._start(org)
            self.log(f"Started {org['name']}", [org], who)
        elif name == "stop":
            org["want_running"] = False
            org.pop("problem", None)
            self._stop(org)
            self.log(f"Stopped {org['name']}", [org], who)
        elif name == "restart":
            self._stop(org)
            org["want_running"] = True
            org.pop("problem", None)
            org["restarts"] = []
            self._start(org)
            self.log(f"Restarted {org['name']}", [org], who)
        elif name == "pause":
            how = raw.get("how")
            if how not in PAUSE_HOW:
                raise OpError("Choose how far the pause goes.")
            message = str(raw.get("message") or "").strip()
            if len(message) > MESSAGE_MAX:
                raise OpError(f"Keep the message to {MESSAGE_MAX} characters.")
            org["paused"] = {"how": how, "message": message, "when": stamp()}
            self._registry_add(org)
            if how == "stop":
                org["want_running"] = False
                self._stop(org)
            self.log(f"Paused {org['name']} ({PAUSE_HOW[how]})", [org], who)
        elif name == "resume":
            org.pop("paused", None)
            self._registry_add(org)
            org["want_running"] = True
            org.pop("problem", None)
            self._start(org)
            self.log(f"Resumed {org['name']}", [org], who)
        elif name == "backup":
            self.backup(org, "manual")
            self.log(f"Backed up {org['name']}", [org], who)
        elif name == "reset-password":
            self.reset_coach_password(org)
            self.log(f"Reset the coach password for {org['name']}", [org], who)
        elif name == "contact":
            org["contact"] = self.clean_contact(raw)
            self.log(f"Changed the contact for {org['name']}" + (f" to {org['contact']['name']}" if org["contact"]["name"] else ""), [org], who)
        elif name == "setup":
            self.mark_setup(org, str(raw.get("step")), who)
        elif name == "port":
            self.change_port(org, raw.get("port"), who)
        elif name == "unarchive":
            self.unarchive(org, who)
        elif name == "remove":
            if str(raw.get("confirm") or "").strip().lower() != org["code"]:
                raise OpError(f"Type {org['code']} to confirm.")
            self.remove(org, who)
            return {"removed": True}
        else:
            raise OpError("Unknown action")
        self.save()
        return {}

    def reset_coach_password(self, org: dict) -> None:
        was_running = self.is_running(org)
        self._stop(org)
        result = subprocess.run([self.python, "app.py", "--reset-coach-password"], cwd=self.app_dir(org),
                                env={k: v for k, v in os.environ.items() if not k.startswith(("IDEV_", "CUTNINE_"))},
                                capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            if was_running:
                self._start(org)
            detail = (result.stdout + result.stderr).strip().splitlines()
            raise OpError("The password couldn't be reset: " + (detail[-1] if detail else "no reason given"))
        org["want_running"] = True
        self._start(org)
        if not org.get("one_time"):
            raise OpError("It restarted, but didn't show a new one-time password. Check its log.")

    def change_port(self, org: dict, port: object, who: str) -> None:
        problem = self.port_problem(port, org)
        if problem:
            raise OpError(problem)
        new = int(str(port).strip())
        if new == org["port"]:
            return
        app = self.app_dir(org)
        try:
            settings = json.loads((app / instance_config.FILE_NAME).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise OpError(f"Couldn't read its instance.json: {exc}") from exc
        was_running = self.is_running(org)
        self._stop(org)
        old = org["port"]
        settings["port"] = new
        write_json(app / instance_config.FILE_NAME, settings)
        org["port"] = new
        if org.get("setup", {}).get("route") or org.get("added_existing"):
            org["route_fix"] = old
        if was_running or org.get("want_running"):
            org["want_running"] = True
            self._start(org)
        self.log(f"Moved {org['name']} from port {old} to {new}", [org], who)

    # -- delete, restore from archive, remove ------------------------------------------------
    def archive(self, code: str, confirm: str, who: str) -> str:
        org = self.org(code)
        if org.get("archived"):
            raise OpError(f"{org['name']} is already archived.")
        if str(confirm or "").strip().lower() != org["code"]:
            raise OpError(f"Type {org['code']} to confirm.")
        steps = ["Make a full backup", "Stop the app", "Take it off the Log In list", "Move it to the archive"]

        def work(step: Callable[[int], None]) -> dict:
            with self.org_lock(org["code"]):
                if (self.data_dir(org) / "data.json").is_file():
                    self.backup(org, "before-delete")
                step(1)
                org["want_running"] = False
                self._stop(org)
                step(2)
                self._registry_remove(org)
                step(3)
                when = now()
                record = {"when": stamp(when)}
                if not org.get("added_existing"):
                    target = self.home / "archive" / f"{org['code']}-{when.strftime('%Y%m%d-%H%M%S')}"
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(self.folder(org)), str(target))
                    record["folder"] = str(target)
                org["archived"] = record
                for key in ("problem", "route_fix", "address_down", "pid", "one_time"):
                    org.pop(key, None)
            self.log(f"Backed up and deleted {org['name']}", [org], who)
            return {"code": org["code"]}

        return self.job(f"Deleting {org['name']}", steps, work)

    def unarchive(self, org: dict, who: str) -> None:
        record = org.get("archived") or {}
        folder = record.get("folder")
        if folder:
            if self.folder(org).exists():
                raise OpError(f"{self.folder(org)} already exists, so it can't be put back there.")
            shutil.move(folder, str(self.folder(org)))
        org.pop("archived", None)
        org["want_running"] = False
        self._registry_add(org)
        self.log(f"Restored {org['name']} from the archive", [org], who)

    def remove(self, org: dict, who: str) -> None:
        if not org.get("archived"):
            raise OpError("Delete it first. Only archived organizations can be removed permanently.")
        folder = org["archived"].get("folder")
        if folder:
            target = Path(folder)
            if self.home / "archive" in target.parents:
                shutil.rmtree(target, ignore_errors=True)
        else:
            shutil.rmtree(self.folder(org), ignore_errors=True)
        with self.lock:
            self.config["orgs"].remove(org)
        self.log(f"Removed {org['name']} permanently" + ("" if folder else " (its own folders were left where they are)"), [org], who)

    def archive_zip(self, org: dict) -> Path:
        """A zip of an archived organization's data and backups, for download."""
        record = org.get("archived") or {}
        sources = []
        if record.get("folder"):
            base = Path(record["folder"])
            sources = [(base / "data", "data"), (base / "backups", "backups")]
        else:
            sources = [(self.data_dir(org), "data"), (self.backup_dir(org), "backups")]
        out = self.home / "downloads" / f"{org['code']}-archive.zip"
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for folder, prefix in sources:
                if not folder.is_dir():
                    continue
                for path in sorted(folder.rglob("*")):
                    if path.is_file() and path.name != instance_config.LOCK_NAME:
                        archive.write(path, f"{prefix}/{path.relative_to(folder).as_posix()}")
        return out

    # -- restore from a backup ---------------------------------------------------------------
    def restore(self, code: str, backup_name: str, confirm: str, who: str) -> str:
        org = self.org(code)
        if str(confirm or "").strip().lower() != org["code"]:
            raise OpError(f"Type {org['code']} to confirm.")
        names = {b["name"]: b for b in self.backups(org)}
        if backup_name not in names:
            raise OpError("That backup isn't there any more.")
        chosen = names[backup_name]
        steps = ["Back up how it is now", "Stop it", "Put the backup's data in place", "Start it"]

        def work(step: Callable[[int], None]) -> dict:
            with self.org_lock(org["code"]):
                self.backup(org, "before-restore")
                step(1)
                was = org.get("want_running")
                self._stop(org)
                step(2)
                self._restore_from(org, self.backup_dir(org) / backup_name)
                step(3)
                if was:
                    self._start(org)
            self.log(f"Restored {org['name']} to the backup from {friendly_time(datetime.fromisoformat(chosen['when']))}", [org], who)
            return {"code": org["code"]}

        return self.job(f"Restoring {org['name']}", steps, work)

    # -- updates -------------------------------------------------------------------------------
    def check_updates(self) -> dict:
        sha = latest_commit()
        with self.lock:
            self.config["latest"] = {"sha": sha, "checked": stamp(), "checked_ts": time.time()}
            self.save()
        return self.config["latest"]

    def _download(self, sha: str) -> Path:
        out = self.home / "downloads" / f"{sha}.zip"
        if not out.is_file():
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_name(out.name + ".tmp")
            tmp.write_bytes(fetch(ZIP_URL, timeout=120))
            with zipfile.ZipFile(tmp) as archive:
                if archive.testzip() is not None:
                    raise OpError("The update download was damaged. Try again.")
            tmp.replace(out)
            for old in out.parent.glob("*.zip"):
                if old != out and re.fullmatch(r"[0-9a-f]{40}\.zip", old.name):
                    old.unlink(missing_ok=True)
        return out

    def update(self, codes: list[str], who: str) -> str:
        sha = self.config["latest"].get("sha")
        if not sha:
            raise OpError("Check for updates first.")
        orgs = [self.org(c) for c in codes]
        orgs = [o for o in orgs if not o.get("archived")]
        if not orgs:
            raise OpError("Choose at least one organization to update.")
        if len(orgs) == 1:
            org = orgs[0]
            steps = ["Download the update", f"Back up {org['name']}", "Install it", f"Restart {org['name']}", "Check that it answers"]
        else:
            steps = ["Download the update"] + [f"Back up and update {o['name']}" for o in orgs]

        def work(step: Callable[[int], None]) -> dict:
            zip_path = self._download(sha)
            step(1)
            done, failed = [], []
            for i, org in enumerate(orgs):
                try:
                    with self.org_lock(org["code"]):
                        self._update_one(org, zip_path, sha, step if len(orgs) == 1 else None)
                    done.append(org)
                except OpError as exc:
                    failed.append((org, str(exc)))
                    self.event(org, f"Update failed: {exc}")
                    self.alert("update", f"The update for {org['name']} failed: {exc}", "problem")
                if len(orgs) > 1:
                    step(i + 2)
            if done:
                self.log(f"Updated {', '.join(o['name'] for o in done)} to {sha[:7]}", done, who)
            if failed:
                raise OpError("; ".join(f"{o['name']}: {e}" for o, e in failed))
            return {"codes": [o["code"] for o in done]}

        title = f"Updating {orgs[0]['name']}" if len(orgs) == 1 else f"Updating {len(orgs)} organizations"
        return self.job(title, steps, work)

    def _update_one(self, org: dict, zip_path: Path, sha: str, step: Callable[[int], None] | None) -> None:
        if (self.data_dir(org) / "data.json").is_file():
            self.backup(org, "before-update")
        if step:
            step(2)
        app, previous = self.app_dir(org), self.previous_dir(org)
        was = org.get("want_running") or self.is_running(org)
        self._stop(org)
        if previous.exists():
            shutil.rmtree(previous)
        shutil.copytree(app, previous, ignore=shutil.ignore_patterns("__pycache__"))
        old_version = program_version(app)
        try:
            install_zip(zip_path, app)
            (app / VERSION_MARK).write_text(sha + "\n", encoding="utf-8")
        except Exception as exc:
            self._swap_back(org)
            raise OpError(f"Couldn't install it ({exc}). It was put back as it was.") from exc
        if step:
            step(3)
        org["previous_version"] = old_version
        if was:
            org["want_running"] = True
            try:
                self._start(org)
            except OpError as exc:
                self._swap_back(org)
                org.pop("previous_version", None)
                try:
                    self._start(org)
                except OpError:
                    pass
                raise OpError(f"It didn't start on the new version, so it was rolled back. {exc}") from exc
        if step:
            step(4)

    def _swap_back(self, org: dict) -> None:
        app, previous = self.app_dir(org), self.previous_dir(org)
        if not previous.is_dir():
            raise OpError("There's no previous version to go back to.")
        failed = app.with_name(app.name + "-failed")
        if failed.exists():
            shutil.rmtree(failed)
        app.rename(failed)
        try:
            previous.rename(app)
        except OSError:
            failed.rename(app)
            raise
        failed.rename(previous)

    def rollback(self, code: str, who: str) -> None:
        org = self.org(code)
        with self.org_lock(org["code"]):
            if not org.get("previous_version") or not self.previous_dir(org).is_dir():
                raise OpError("There's no previous version to go back to.")
            if (self.data_dir(org) / "data.json").is_file():
                self.backup(org, "before-rollback")
            was = org.get("want_running") or self.is_running(org)
            self._stop(org)
            current = program_version(self.app_dir(org))
            self._swap_back(org)
            org["previous_version"] = current
            if was:
                org["want_running"] = True
                org.pop("problem", None)
                self._start(org)
            self.save()
        self.log(f"Rolled back {org['name']} from {current} to {program_version(self.app_dir(org))}", [org], who)
        self.alert("update", f"{org['name']} was rolled back to {program_version(self.app_dir(org))}.", "info")

    def backup_all(self, who: str) -> int:
        with self.lock:
            orgs = [o for o in self.config["orgs"] if not o.get("archived")]
        made = []
        for org in orgs:
            with self.org_lock(org["code"]):
                if (self.data_dir(org) / "data.json").is_file():
                    self.backup(org, "manual")
                    made.append(org)
        self.log(f"Backed up all {len(made)} organizations", made, who)
        self.save()
        return len(made)

    # -- what the page shows --------------------------------------------------------------------
    def status(self, org: dict) -> tuple[str, str, str]:
        if org.get("archived"):
            return "archived", "Archived", ""
        running = self.is_running(org)
        problem = org.get("problem")
        if (org.get("want_running") or problem) and not running:
            return "problem", "Needs attention", (problem or {}).get("text", "Not running")
        if org.get("address_down") and running:
            return "problem", "Needs attention", "Its address isn't answering"
        if problem and running and problem.get("when", "")[:10] == now().date().isoformat():
            return "problem", "Needs attention", problem["text"]
        if org.get("paused"):
            return "paused", "Paused", PAUSE_HOW.get(org["paused"].get("how"), "")
        if not running:
            return "stopped", "Stopped", ""
        setup = org.get("setup", {})
        left = [k for k in ("route", "publish", "coach") if not setup.get(k)]
        if left and not org.get("added_existing"):
            return "setup", "Finishing setup", f"{len(left)} setup step{'s' if len(left) != 1 else ''} left"
        return "running", "Running", ""

    def org_view(self, org: dict) -> dict:
        status, label, detail = self.status(org)
        app = self.app_dir(org)
        sha = program_sha(app) if app.is_dir() else ""
        latest = self.config["latest"].get("sha", "")
        view = {
            "code": org["code"], "name": org["name"], "port": org["port"], "public_url": org.get("public_url", ""),
            "address": urllib.parse.urlparse(org.get("public_url", "")).netloc or f"127.0.0.1:{org['port']}",
            "status": status, "status_label": label, "status_detail": detail, "running": self.is_running(org),
            "version": program_version(app) if app.is_dir() else "", "sha": sha,
            "update_waiting": bool(latest and sha and sha != latest and status != "archived"),
            "previous_version": org.get("previous_version", "") if self.previous_dir(org).is_dir() else "",
            "last_backup": org.get("last_backup", ""), "contact": org.get("contact", {}),
            "setup": org.get("setup", {}), "added_existing": bool(org.get("added_existing")),
            "one_time": org.get("one_time"), "paused": org.get("paused"), "archived": org.get("archived"),
            "route_fix": org.get("route_fix"), "events": org.get("events", [])[:10], "added": org.get("added", ""),
            "app_dir": str(app), "data_dir": str(self.data_dir(org)), "want_running": bool(org.get("want_running")),
            "short_link": f"https://{DOMAIN}/login/{org['code']}/",
        }
        return view

    def host_view(self) -> dict:
        disk = shutil.disk_usage(self.home)
        memory = memory_info()
        load = os.getloadavg()[0] if hasattr(os, "getloadavg") else None
        backups = sum(folder_bytes(self.home / o["code"] / "backups") for o in self.config["orgs"])
        started = host_started()
        sched = self.config["schedule"]
        return {
            "name": socket.gethostname(),
            "disk": {"used": disk.used, "total": disk.total, "percent": round(disk.used * 100 / disk.total)},
            "memory": {"used": memory[0], "total": memory[1], "percent": round(memory[0] * 100 / memory[1])} if memory else None,
            "load": round(load, 2) if load is not None else None, "cpus": os.cpu_count() or 1,
            "backups_bytes": backups, "started": datetime.fromtimestamp(started).astimezone().isoformat(timespec="seconds") if started else None,
            "console_started": datetime.fromtimestamp(self.started).astimezone().isoformat(timespec="seconds"),
            "tunnel": tunnel_running(), "system": f"{platform.system()} {platform.release()}, Python {platform.python_version()}",
            "home": str(self.home), "console_version": program_version(self.program), "console_port": console_port(),
            "last_nightly": sched.get("nightly", ""), "nightly_hour": NIGHTLY_HOUR,
        }

    def state(self) -> dict:
        with self.lock:
            orgs = [self.org_view(o) for o in self.config["orgs"]]
            settings = self.config["alert_settings"]
            return {
                "orgs": sorted(orgs, key=lambda o: o["name"].lower()),
                "host": self.host_view(),
                "latest": {k: v for k, v in self.config["latest"].items() if k != "checked_ts"},
                "next_port": self.next_port(),
                "alerts": [{k: v for k, v in a.items() if k not in ("key", "ts")} for a in self.config["alerts"][:50]],
                "alert_settings": {
                    "email": settings["email"], "phone": settings["phone"], "rules": settings["rules"],
                    "rule_labels": ALERT_RULES,
                    "smtp": {k: v for k, v in settings["smtp"].items() if k != "password"} | {"password_set": bool(settings["smtp"].get("password"))},
                    "twilio": {k: v for k, v in settings["twilio"].items() if k != "token"} | {"token_set": bool(settings["twilio"].get("token"))},
                },
                "activity": self.activity[:400],
                "domain": DOMAIN, "home": str(self.home),
            }

    def maintenance_status(self) -> dict:
        """What the Cloudflare maintenance Worker reads (ops/maintenance-worker.js, STATUS_URL).

        Public, so it lists only the addresses paused with the maintenance page
        or with the app stopped, and their visitor messages."""
        sites = {}
        with self.lock:
            for org in self.config["orgs"]:
                paused = org.get("paused") or {}
                host = (urllib.parse.urlparse(org.get("public_url") or "").hostname or "").lower()
                if host and not org.get("archived") and paused.get("how") in ("maintenance", "stop"):
                    sites[host] = {"message": paused.get("message", "")}
        return {"version": 1, "sites": sites}

    def org_details(self, code: str) -> dict:
        org = self.org(code)
        view = self.org_view(org)
        view["backups"] = self.backups(org)[:30]
        view["log_tail"] = self.log_tail(org, 30)
        view["activity"] = [a for a in self.activity if org["code"] in a.get("codes", [])][:20]
        return view

    def shutdown(self) -> None:
        self.stop_event.set()
        self.save()
