#!/usr/bin/env python3
"""Update CutNine to the latest version on GitHub, then start it.

Double-click "Start CutNine.command" (Mac) or "Start CutNine.bat" (Windows), or run:

    python3 start.py

Your data (data.json and data_backups/) is never replaced by an update.
If the computer is offline, CutNine starts with the version you already have.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import zipfile
from pathlib import Path

import instance_config
from app_identity import APP_NAME, setting

REPO = "wolf359-ai/idev"
BRANCH = "main"
REFS_URL = f"https://github.com/{REPO}.git/info/refs?service=git-upload-pack"
COMMIT_URL = f"https://api.github.com/repos/{REPO}/commits/{BRANCH}"
ZIP_URL = f"https://github.com/{REPO}/archive/refs/heads/{BRANCH}.zip"

ROOT = Path(__file__).resolve().parent
VERSION_FILE = ROOT / ".idev_version"
OLD_LAUNCHERS = {"Start idev.command": "Start CutNine.command", "Start idev.bat": "Start CutNine.bat"}
DATA_FILE = ROOT / "data.json"
BACKUP_DIR = ROOT / "data_backups"
# Never overwritten by an update: the coach's data and local-only files.
KEEP = {
    "data.json",
    "data.json.tmp",
    "data_backups",
    "support_log.json",
    ".idev_version",
    instance_config.FILE_NAME,
    ".git",
    "__pycache__",
    ".venv",
    "venv",
}
try:
    INSTANCE = instance_config.load(ROOT)
    instance_config.apply(INSTANCE)
    INSTANCE_ERROR = ""
except instance_config.InstanceError as exc:
    INSTANCE, INSTANCE_ERROR = {}, str(exc)
INSTANCE_NAME = setting("INSTANCE", "").strip()
PORT = int(setting("PORT", "8765"))
URL = f"http://127.0.0.1:{PORT}"


def fetch(url: str, timeout: float = 20) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "idev-updater"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.URLError as exc:
        # Python from python.org on a Mac often has no certificates installed
        # until "Install Certificates.command" is run; curl uses the system ones.
        if not isinstance(exc.reason, ssl.SSLError) or not shutil.which("curl"):
            raise
    return subprocess.run(
        ["curl", "-fsSL", "--max-time", str(int(timeout)), "-A", "idev-updater", url],
        check=True,
        capture_output=True,
    ).stdout


def parse_ref(advertisement: bytes, ref: str) -> str:
    """The commit a branch points at, from Git's ref list: pkt-lines of
    "<sha> <ref>", each behind a 4-digit length (sometimes after a "0000"
    flush on the same line)."""
    text = advertisement.decode("utf-8", "replace")
    for sha, name in re.findall(r"([0-9a-f]{40}) ([^\s\0]+)", text):
        if name == ref:
            return sha
    raise ValueError(f"{ref} not found")


def latest_commit() -> str:
    # GitHub's REST API allows only 60 unauthenticated requests an hour per
    # internet connection, so restarting idev often hits "rate limit exceeded".
    # Git's own ref list has no such limit; the API is only a fallback.
    try:
        return parse_ref(fetch(REFS_URL, timeout=10), f"refs/heads/{BRANCH}")
    except Exception:  # noqa: BLE001 - try the API before giving up
        return json.loads(fetch(COMMIT_URL, timeout=10))["sha"]


def backup_data() -> None:
    if not DATA_FILE.exists():
        return
    BACKUP_DIR.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%S")
    shutil.copy2(DATA_FILE, BACKUP_DIR / f"data-before-update-{stamp}.json")


def install_zip(payload: bytes) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            archive.extractall(tmp)
        (source,) = [p for p in Path(tmp).iterdir() if p.is_dir()]
        for item in source.iterdir():
            if item.name in KEEP:
                continue
            target = ROOT / item.name
            if item.is_dir():
                shutil.copytree(item, target, dirs_exist_ok=True)
            else:
                shutil.copy2(item, target)


def prepare_launchers() -> None:
    """Make the Mac launchers runnable, and remove the ones from before the
    program was called CutNine once the new ones are in place. Removing the
    one that is running is fine: Mac keeps the open file, and Windows just
    skips its closing pause once."""
    for name in ("Start CutNine.command", "Start Host Console.command"):
        launcher = ROOT / name
        if launcher.exists():
            try:
                launcher.chmod(0o755)
            except OSError:
                pass
    for old, new in OLD_LAUNCHERS.items():
        if (ROOT / new).exists() and (ROOT / old).exists():
            try:
                (ROOT / old).unlink()
            except OSError:
                pass
            else:
                print(f'"{old}" is now "{new}". Double-click that one from now on.')


def update_with_git() -> None:
    if not shutil.which("git"):
        print("This folder is a Git checkout but Git is not installed; skipping update.")
        return
    result = subprocess.run(
        ["git", "pull", "--ff-only", "origin", BRANCH],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode == 0:
        print(f"{APP_NAME} is up to date.")
    else:
        print("Could not update with Git; starting the version you have.")
        print(result.stderr.strip())


def update() -> None:
    print("Checking for updates...", flush=True)
    if (ROOT / ".git").exists():
        update_with_git()
        return
    try:
        sha = latest_commit()
        current = VERSION_FILE.read_text().strip() if VERSION_FILE.exists() else ""
        if sha == current:
            print(f"{APP_NAME} is up to date.")
            return
        print("Downloading the latest version...", flush=True)
        payload = fetch(ZIP_URL, timeout=60)
        backup_data()
        install_zip(payload)
        VERSION_FILE.write_text(sha + "\n")
        print("Updated to the latest version.")
    except Exception as exc:  # noqa: BLE001 - any failure falls back to the current copy
        print(f"Could not check for updates ({exc}). Starting the version you have.")


def already_running() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", PORT)) == 0


def running_instance() -> str | None:
    """Which organization's copy answers on PORT ("" for a single copy), or
    None if something else is using the port."""
    try:
        with urllib.request.urlopen(f"{URL}/api/health", timeout=3) as response:
            health = json.loads(response.read())
    except (OSError, ValueError):
        return None
    if not isinstance(health, dict) or health.get("app") != "idev":
        return None
    return str(health.get("instance") or "")


def main() -> int:
    if INSTANCE_ERROR:
        print(INSTANCE_ERROR)
        print("Fix instance.json, then start again.")
        return 1
    if INSTANCE_NAME:
        print(f"Starting {INSTANCE_NAME} on port {PORT}.", flush=True)
    if already_running():
        other = running_instance()
        if other != INSTANCE_NAME:
            if other is None:
                who = "another program"
            else:
                who = f"the {other} copy of {APP_NAME}" if other else f"another copy of {APP_NAME}"
            print(f"Port {PORT} is already used by {who}.")
            print('Give each organization its own "port" in instance.json, then start again.')
            return 1
        print(f"{APP_NAME} is already running in another window. Opening it in your browser.")
        print(f"To get updates, close that window first, then start {APP_NAME} again.")
        webbrowser.open(URL)
        return 0
    update()
    prepare_launchers()
    threading.Timer(1.5, webbrowser.open, args=(URL,)).start()
    try:
        return subprocess.call([sys.executable, str(ROOT / "app.py")], cwd=ROOT)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
