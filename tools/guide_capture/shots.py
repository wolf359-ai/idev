"""Capture the Help Center screenshots from a seeded fictional club.

    python3 tools/guide_capture/shots.py            capture every screenshot
    python3 tools/guide_capture/shots.py home fees  capture only these

Writes website/assets/shots/<name>.webp. Re-run it when screens change, then
rebuild the guide with python3 tools/build_guide.py.
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness  # noqa: E402
from seed import seed_all  # noqa: E402

OUT = harness.REPO / "website" / "assets" / "shots"
HIDE_JS = "() => document.querySelectorAll('.maker-badge').forEach(e => { e.style.display = 'none'; })"

SHOTS: dict = {}


def shot(name):
    def wrap(fn):
        SHOTS[name] = fn
        return fn
    return wrap


class Ctx:
    def __init__(self, page, out):
        self.p = page
        self.out = out
        self.names = []

    def go(self, nav, wait=1100):
        self.p.keyboard.press("Escape")
        self.p.click(f"#side-nav [data-nav='{nav}']")
        self.p.wait_for_timeout(wait)
        for back in ("All reports", "All tryouts"):
            button = self.p.locator("#page-view button", has_text=back)
            if button.count() and button.first.is_visible():
                button.first.click()
                self.p.wait_for_timeout(700)

    def tab(self, label, wait=900):
        self.p.get_by_role("tab", name=label).first.click()
        self.p.wait_for_timeout(wait)

    def click(self, text, wait=900, exact=False):
        self.p.get_by_role("button", name=text, exact=exact).first.click()
        self.p.wait_for_timeout(wait)

    def close_modal(self):
        self.p.keyboard.press("Escape")
        self.p.wait_for_timeout(400)

    def save(self, name, clip=None, width=None, full=False):
        self.p.evaluate(HIDE_JS)
        self.p.wait_for_timeout(300)
        png = self.p.screenshot(full_page=full, clip=clip)
        img = Image.open(io.BytesIO(png)).convert("RGB")
        if width and img.width > width:
            img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
        for folder in harness.shot_dirs(name):
            folder.mkdir(parents=True, exist_ok=True)
            img.save(folder / f"{name}.webp", "WEBP", quality=84, method=6)
        print(f"  saved {name} {img.size}")


def site_admin(c, tab):
    c.go("site-admin")
    c.tab(tab)


@shot("home")
def _home(c):
    c.go("home")
    c.save("home")


@shot("schedule-month")
def _schedule(c):
    c.go("schedule")
    c.save("schedule-month")


@shot("event-add")
def _event_add(c):
    c.go("schedule")
    c.click("Add event")
    c.save("event-add")
    c.close_modal()


@shot("event-popup")
def _event_popup(c):
    c.go("schedule")
    c.p.locator("button.cal-ev", has_text="Lakeside").first.click()
    c.p.wait_for_timeout(700)
    c.save("event-popup")
    c.close_modal()


@shot("dev-players")
def _dev(c):
    c.go("dev")
    c.p.locator("button.player-btn", has_text="Maya Torres").first.click()
    c.p.wait_for_timeout(900)
    c.save("dev-players")


@shot("dev-profile")
def _dev_profile(c):
    c.go("dev")
    c.p.locator("button.player-btn", has_text="Maya Torres").first.click()
    c.p.wait_for_timeout(900)
    c.p.locator("text=Performance Profile").locator("visible=true").first.scroll_into_view_if_needed()
    c.p.wait_for_timeout(700)
    c.save("dev-profile")


@shot("dev-measure")
def _dev_measure(c):
    c.go("dev")
    c.tab("Measurements")
    c.p.get_by_role("button", name="All time").first.click()
    c.p.wait_for_timeout(1200)
    c.save("dev-measure")


@shot("dev-goals")
def _dev_goals(c):
    c.go("dev")
    c.tab("Goals & Check-ins")
    c.save("dev-goals")


@shot("dev-stats")
def _dev_stats(c):
    c.go("dev")
    c.tab("Game stats")
    c.save("dev-stats")


@shot("drills")
def _drills(c):
    c.go("drills")
    c.save("drills")


@shot("resources")
def _resources(c):
    c.go("resources")
    c.save("resources")


@shot("reports")
def _reports(c):
    c.go("reports")
    c.save("reports")


@shot("store")
def _store(c):
    c.go("store")
    c.save("store")


@shot("fundraising")
def _fundraising(c):
    c.go("fundraising")
    c.save("fundraising")


@shot("fees")
def _fees(c):
    c.go("fees")
    c.save("fees")


@shot("fee-new")
def _fee_new(c):
    c.go("fees")
    c.click("New fee")
    c.save("fee-new")
    c.close_modal()


@shot("fee-settings")
def _fee_settings(c):
    c.go("fees")
    c.click("Payment settings")
    c.save("fee-settings")
    c.close_modal()


@shot("social")
def _social(c):
    c.go("social")
    c.save("social")


@shot("teams")
def _teams(c):
    c.go("teams")
    c.save("teams")


@shot("team-add")
def _team_add(c):
    c.go("teams")
    c.click("Add team")
    c.save("team-add")
    c.close_modal()


@shot("staff")
def _staff(c):
    c.go("teams")
    c.tab("Staff")
    c.save("staff")


@shot("staff-add")
def _staff_add(c):
    c.go("teams")
    c.tab("Staff")
    c.click("Add staff")
    c.save("staff-add")
    c.close_modal()


@shot("roster")
def _roster(c):
    c.go("roster")
    c.save("roster")


@shot("contacts")
def _contacts(c):
    c.go("contacts")
    c.save("contacts")


@shot("tryouts-list")
def _tryouts(c):
    c.go("tryouts")
    c.save("tryouts-list")


@shot("messages")
def _messages(c):
    c.go("messages")
    c.save("messages")


@shot("message-new")
def _message_new(c):
    c.go("messages")
    c.click("New message")
    c.save("message-new")


@shot("reminders")
def _reminders(c):
    c.go("alarms")
    c.save("reminders")


def open_tryout(c):
    c.go("tryouts")
    c.p.get_by_text("Spring 12U tryouts").first.click()
    c.p.wait_for_timeout(1200)


@shot("tryout-checkin")
def _tryout_checkin(c):
    open_tryout(c)
    c.save("tryout-checkin")


@shot("tryout-board")
def _tryout_board(c):
    open_tryout(c)
    c.tab("Results board", wait=1300)
    c.save("tryout-board")


@shot("tryout-templates")
def _tryout_templates(c):
    c.go("tryouts")
    c.p.locator("#page-view button", has_text="Email templates").first.click()
    c.p.wait_for_timeout(1500)
    c.save("tryout-templates")


@shot("tryout-signup")
def _tryout_signup(c):
    data = c.p.api("GET", "/api/tryouts")
    items = data if isinstance(data, list) else data.get("tryouts", [])
    token = items[0].get("token") or items[0].get("signup_token")
    page = c.p.context.new_page()
    page.set_viewport_size({"width": 520, "height": 900})
    page.goto(f"{harness.BASE}/static/tryout.html?t={token}")
    page.wait_for_timeout(1400)
    png = page.screenshot()
    page.close()
    img = Image.open(io.BytesIO(png)).convert("RGB")
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / "tryout-signup.webp", "WEBP", quality=84, method=6)
    print("  saved tryout-signup", img.size)


@shot("new-season")
def _new_season(c):
    c.go("teams")
    c.p.get_by_role("button", name="New season").first.click()
    c.p.wait_for_timeout(900)
    c.save("new-season")
    c.close_modal()


@shot("report-progress")
def _report_progress(c):
    c.go("reports")
    c.p.locator("#page-view button", has_text="Player progress reports").first.click()
    c.p.wait_for_timeout(1500)
    c.p.locator("tr", has_text="Maya Torres").get_by_role("button", name="Preview").click()
    c.p.wait_for_timeout(1800)
    c.save("report-progress")
    c.close_modal()


@shot("player-cards")
def _player_cards(c):
    c.go("reports")
    c.p.locator("text=Make a trading card").locator("visible=true").first.click()
    c.p.wait_for_timeout(1500)
    c.save("player-cards")


@shot("help")
def _help(c):
    c.go("help")
    c.save("help")


@shot("admin-support")
def _admin_support(c):
    site_admin(c, "Support")
    c.save("admin-support")


@shot("admin-email")
def _admin_email(c):
    site_admin(c, "Email & texting")
    c.save("admin-email")


@shot("admin-payments")
def _admin_payments(c):
    site_admin(c, "Payments & fees")
    c.save("admin-payments")


@shot("admin-calendar")
def _admin_calendar(c):
    site_admin(c, "Calendar sync")
    c.save("admin-calendar")


@shot("admin-backups")
def _admin_backups(c):
    site_admin(c, "Backups")
    c.save("admin-backups")


@shot("admin-phone")
def _admin_phone(c):
    site_admin(c, "Use on your phone")
    c.save("admin-phone")


@shot("branding")
def _branding(c):
    c.go("theme-studio")
    c.p.wait_for_selector(".ts-grid")
    c.p.click(".ts .seg-btn[data-target=app]")
    c.p.click(".ts-group-head:has-text('Colors')")
    c.p.mouse.move(5, 5)
    c.p.evaluate("document.querySelector('.ts-editor').scrollTop = 0")
    c.p.wait_for_timeout(1200)
    c.save("branding")


def main(argv):
    wanted = argv or list(SHOTS)
    unknown = [n for n in wanted if n not in SHOTS]
    if unknown:
        print("Unknown shots:", ", ".join(unknown), "\nKnown:", ", ".join(SHOTS))
        return 2
    failures = []
    with harness.coach_page(1280, 800) as (page, base):
        seed_all(page, base)
        page.reload()
        page.wait_for_timeout(1500)
        c = Ctx(page, OUT)
        for name in wanted:
            try:
                SHOTS[name](c)
            except Exception as err:  # keep going; report at the end
                failures.append((name, str(err).splitlines()[0][:140]))
                page.keyboard.press("Escape")
    for name, why in failures:
        print("FAILED", name, "-", why)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
