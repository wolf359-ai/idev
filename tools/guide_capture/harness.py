"""Start a throwaway CutNine server and a signed-in browser for the Help Center captures.

Needs Playwright (pip install playwright; playwright install chromium) and Pillow.
Set CHROME_PATH to use an installed Chrome. Nothing here touches your real data:
the server runs on its own port with a temporary data folder.
"""
from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PORT = int(os.environ.get("GUIDE_CAPTURE_PORT", "8791"))
BASE = f"http://127.0.0.1:{PORT}"
CHROME = os.environ.get("CHROME_PATH") or ("/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)
COACH_PASSWORD = "Riverbend-2027"

PUBLIC_SHOTS = REPO / "website" / "assets" / "shots"
ADMIN_SHOTS = REPO / "docs" / "admin-guide" / "assets" / "shots"
PUBLIC_VIDEOS = REPO / "website" / "assets" / "video"
ADMIN_VIDEOS = REPO / "docs" / "admin-guide" / "assets" / "video"
# The public Help Center is for the organizations that use CutNine. Screens about
# hosting it (install window, backups, Support tab, phone and public link) belong
# to the Administrator Guide, which is never published.
ADMIN_ONLY_SHOTS = {"terminal-start", "admin-backups", "admin-support", "admin-phone", "help"}
BOTH_SHOTS = {"login", "choose-password"}


def shot_dirs(name: str) -> list[Path]:
    if name in ADMIN_ONLY_SHOTS:
        return [ADMIN_SHOTS]
    if name in BOTH_SHOTS:
        return [PUBLIC_SHOTS, ADMIN_SHOTS]
    return [PUBLIC_SHOTS]


@contextlib.contextmanager
def server(data: str, prepare=None):
    """prepare(store), if given, edits the new data file before the server
    first starts, which still prints a one-time password."""
    shutil.rmtree(data, ignore_errors=True)
    os.makedirs(data)
    if prepare:
        import sys
        if str(REPO) not in sys.path:
            sys.path.insert(0, str(REPO))
        import app
        prepare(app.Store(Path(data) / "data.json"))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("IDEV_", "CUTNINE_"))}
    env.update(CUTNINE_DATA=f"{data}/data.json", CUTNINE_PORT=str(PORT))
    log_path = f"{data}/server.log"
    log = open(log_path, "w")
    proc = subprocess.Popen(["python3", "app.py"], cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        one_time = None
        for _ in range(80):
            time.sleep(0.25)
            m = re.search(r"^    password: (\S+)", open(log_path).read(), re.M)
            if m:
                one_time = m.group(1)
                try:
                    urllib.request.urlopen(BASE + "/api/health", timeout=1)
                    break
                except OSError:
                    pass
        yield one_time, log_path
    finally:
        proc.terminate()
        proc.wait()


def launch(pw, width: int, height: int, **ctx):
    kw = {"executable_path": CHROME} if CHROME else {}
    browser = pw.chromium.launch(**kw)
    context = browser.new_context(viewport={"width": width, "height": height}, **ctx)
    return browser, context


def sign_in_first_time(page, one_time: str) -> None:
    page.goto(BASE + "/")
    page.fill("#login-username", "coach")
    page.fill("#login-password", one_time)
    page.click("#login-submit")
    page.wait_for_selector("#setup-form:not(.hidden)")
    page.fill("#setup-password", COACH_PASSWORD)
    page.fill("#setup-confirm", COACH_PASSWORD)
    page.click("#setup-submit")
    page.wait_for_selector("#app-view:not(.hidden)")
    page.wait_for_timeout(1200)


def attach_api(page) -> None:
    csrf = page.request.get(BASE + "/api/session").json().get("csrf", "")

    def api(method, path, body=None):
        r = page.request.fetch(BASE + path, method=method, data=body, headers={"X-CSRF-Token": csrf})
        return r.json() if r.ok else {"error": r.status, "text": r.text()[:200]}

    page.api = api
    page.csrf = csrf


@contextlib.contextmanager
def coach_page(width=1280, height=800, data="/tmp/guide-capture/data", **ctx):
    """A signed-in coach page on a fresh server. Yields (page, base)."""
    with server(data) as (one_time, _log):
        with sync_playwright() as pw:
            browser, context = launch(pw, width, height, **ctx)
            page = context.new_page()
            page.errors = []
            page.on("pageerror", lambda e: page.errors.append(str(e)))
            sign_in_first_time(page, one_time)
            attach_api(page)
            yield page, BASE
            context.close()
            browser.close()
