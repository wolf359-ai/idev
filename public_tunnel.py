"""A Cloudflare quick tunnel: a temporary public https address for the copy
of idev running on this computer, so phones off this Wi-Fi (and families
tapping Accept in an email) can reach it while testing.

Uses Cloudflare's free `cloudflared` program. If it isn't installed, it can be
downloaded from Cloudflare's GitHub releases into the idev data folder. A
quick tunnel needs no Cloudflare account; its address changes each time it
starts and it stops when idev stops.
"""

from __future__ import annotations

import io
import os
import platform
import re
import shutil
import stat
import subprocess
import tarfile
import threading
import time
import urllib.request
from pathlib import Path

RELEASES = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
START_TIMEOUT = 45
MAX_LOG_LINES = 40


def download_asset() -> tuple[str, bool]:
    """The release file for this computer and whether it's a .tgz."""
    system = platform.system()
    machine = platform.machine().lower()
    arm = machine in ("arm64", "aarch64")
    if system == "Darwin":
        return (f"cloudflared-darwin-{'arm64' if arm else 'amd64'}.tgz", True)
    if system == "Windows":
        return ("cloudflared-windows-amd64.exe", False)
    if system == "Linux":
        return (f"cloudflared-linux-{'arm64' if arm else 'amd64'}", False)
    raise OSError(f"There's no cloudflared download for {system}")


class Tunnel:
    def __init__(self, tools_dir: Path, port: int) -> None:
        self.tools_dir = tools_dir
        self.port = port
        self.lock = threading.Lock()
        self.proc: subprocess.Popen | None = None
        self.url = ""
        self.status = "off"  # off, installing, starting, on, error
        self.error = ""
        self.log: list[str] = []
        self.started_at = 0.0

    def _local_binary(self) -> Path:
        return self.tools_dir / ("cloudflared.exe" if platform.system() == "Windows" else "cloudflared")

    def binary(self) -> str:
        found = shutil.which("cloudflared")
        if found:
            return found
        local = self._local_binary()
        return str(local) if local.is_file() else ""

    def view(self) -> dict:
        with self.lock:
            if self.proc is not None and self.proc.poll() is not None and self.status in ("starting", "on"):
                detail = next((line for line in reversed(self.log) if " ERR " in line or "error" in line.lower()), "")
                self.status = "error"
                self.error = self.error or ("cloudflared stopped. Turn the public link on again." + (f" ({detail[-200:]})" if detail else ""))
                self.url = ""
            return {
                "status": self.status,
                "url": self.url if self.status == "on" else "",
                "error": self.error,
                "installed": bool(self.binary()),
                "started_at": self.started_at,
            }

    def public_url(self) -> str:
        with self.lock:
            alive = self.proc is not None and self.proc.poll() is None
            return self.url if alive and self.status == "on" else ""

    def install(self) -> None:
        asset, packed = download_asset()
        request = urllib.request.Request(RELEASES + asset, headers={"User-Agent": "idev"})
        with urllib.request.urlopen(request, timeout=120) as response:
            data = response.read()
        if packed:
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
                member = next((m for m in archive.getmembers() if m.isfile() and Path(m.name).name == "cloudflared"), None)
                if member is None:
                    raise OSError("The cloudflared download didn't contain the program")
                data = archive.extractfile(member).read()
        self.tools_dir.mkdir(parents=True, exist_ok=True)
        target = self._local_binary()
        partial = target.with_suffix(".download")
        partial.write_bytes(data)
        partial.chmod(partial.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        os.replace(partial, target)

    def start(self) -> None:
        """Start in the background; view() reports progress."""
        with self.lock:
            if self.status in ("installing", "starting", "on") and (self.proc is None or self.proc.poll() is None):
                return
            self.status, self.error, self.url, self.log = "starting", "", "", []
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        try:
            if not self.binary():
                with self.lock:
                    self.status = "installing"
                self.install()
                with self.lock:
                    self.status = "starting"
            proc = subprocess.Popen(
                [self.binary(), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{self.port}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                text=True,
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception as exc:  # shown on Site Admin instead of crashing the server
            with self.lock:
                self.status, self.error = "error", f"Couldn't start cloudflared: {exc}"
            return
        with self.lock:
            self.proc = proc
            self.started_at = time.time()
        threading.Thread(target=self._watch_timeout, args=(proc,), daemon=True).start()
        for line in proc.stderr:
            with self.lock:
                if self.proc is not proc:
                    break
                self.log = (self.log + [line.rstrip()])[-MAX_LOG_LINES:]
                match = URL_RE.search(line)
                if match and not self.url:
                    self.url, self.status = match.group(0), "on"

    def _watch_timeout(self, proc: subprocess.Popen) -> None:
        deadline = time.time() + START_TIMEOUT
        while time.time() < deadline:
            time.sleep(0.5)
            with self.lock:
                if self.proc is not proc or self.status != "starting":
                    return
        with self.lock:
            if self.proc is proc and self.status == "starting":
                detail = next((line for line in reversed(self.log) if " ERR " in line), "")
                self.status = "error"
                self.error = "Cloudflare didn't give an address in time. Check the internet connection and try again." + (f" ({detail[-160:]})" if detail else "")
        self.stop(keep_error=True)

    def stop(self, keep_error: bool = False) -> None:
        with self.lock:
            proc, self.proc = self.proc, None
            self.url = ""
            if not keep_error:
                self.status, self.error = "off", ""
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
