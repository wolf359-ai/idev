"""Capture the first-run screens: the sign-in page, the choose-your-password
page, and the text the launcher window prints.

    python3 tools/guide_capture/first_run.py

The launcher window itself can't be photographed from here, so its text, taken
from a real server start, is drawn in a plain terminal-style page."""
from __future__ import annotations

import html
import io
import re
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness  # noqa: E402
import seed  # noqa: E402

OUT = harness.REPO / "website" / "assets" / "shots"
DATA = "/tmp/guide-capture/first-run"


def save(png: bytes, name: str, width: int | None = None) -> None:
    img = Image.open(io.BytesIO(png)).convert("RGB")
    if width and img.width > width:
        img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    for folder in harness.shot_dirs(name):
        folder.mkdir(parents=True, exist_ok=True)
        img.save(folder / f"{name}.webp", "WEBP", quality=84, method=6)
    print(f"  saved {name} {img.size}")


def terminal_html(lines: list[str]) -> str:
    body = "\n".join(html.escape(line) for line in lines)
    return f"""<body style="margin:0;background:#0b1120;display:grid;place-items:center;height:100vh">
<div style="width:900px;border-radius:12px;overflow:hidden;box-shadow:0 20px 60px rgba(0,0,0,.5);font-family:ui-monospace,Menlo,Consolas,monospace">
<div style="background:#263456;color:#cbd5e1;padding:10px 16px;font-size:13px">Start CutNine</div>
<pre style="margin:0;background:#0f172a;color:#e2e8f0;padding:22px 24px;font-size:16px;line-height:1.55;white-space:pre-wrap">{body}</pre></div></body>"""


def placeholder(pw):
    """prepare() for harness.server: a new site wearing the made-up "Your Team" branding."""
    browser = pw.chromium.launch(executable_path=harness.CHROME)
    logo, icon = seed.placeholder_images(browser.new_page())
    browser.close()
    return lambda store: seed.placeholder_brand(store, logo, icon)


def main() -> int:
    with sync_playwright() as pw, harness.server(DATA, placeholder(pw)) as (one_time, log_path):
        printed = [
            re.sub(r"\s+$", "", ln)
            for ln in Path(log_path).read_text().splitlines()
            if not ln.startswith("127.0.0.1")
        ]
        printed = [
            ln.replace(f":{harness.PORT}", ":8765").replace(f"{DATA}/data.json", "/Users/you/Documents/CutNine data/data.json")
            for ln in printed
        ]
        lines = ["Checking for updates...", "CutNine is up to date.", ""] + printed
        browser, context = harness.launch(pw, 1280, 800)
        page = context.new_page()
        page.set_content(terminal_html(lines))
        page.wait_for_timeout(300)
        save(page.locator("body > div").screenshot(), "terminal-start")
        page.goto(harness.BASE + "/")
        page.wait_for_selector("#login-username")
        page.wait_for_timeout(1800)
        save(page.screenshot(), "login")
        page.fill("#login-username", "coach")
        page.fill("#login-password", one_time)
        page.click("#login-submit")
        page.wait_for_selector("#setup-form:not(.hidden)")
        page.wait_for_timeout(900)
        save(page.screenshot(), "choose-password")
        context.close()
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
