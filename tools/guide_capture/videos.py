"""Record the short, captioned walkthrough videos for the Help Center.

    python3 tools/guide_capture/videos.py              # all videos
    python3 tools/guide_capture/videos.py first-day    # one or more by slug

Each video is a scripted browser session on a throwaway server (never your real
data), with a caption bar and a visible cursor drawn on top of the page. The
result is website/assets/video/<slug>.mp4 plus a .jpg poster, and the matching
guide_src/videos/<slug>.json that the guide builder reads (title, length and the
timestamped step list shown under the player).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import first_run  # noqa: E402
import harness  # noqa: E402
import seed  # noqa: E402

META_DIR = harness.REPO / "guide_src" / "videos"
ADMIN_META_DIR = harness.REPO / "guide_src" / "admin" / "videos"
TMP = Path("/tmp/guide-capture/video")
LEAD = 0.3
LOGO = Path("/tmp/guide-capture/logo.png")

OVERLAY_JS = """() => {
  if (document.getElementById('vcap')) return;
  const cap = document.createElement('div');
  cap.id = 'vcap';
  const c = cap.style;
  c.position = 'fixed'; c.left = '50%'; c.bottom = '22px'; c.transform = 'translateX(-50%)';
  c.maxWidth = '860px'; c.padding = '12px 22px'; c.borderRadius = '12px';
  c.background = 'rgba(11,17,32,.94)'; c.color = '#fff'; c.font = '600 20px/1.35 system-ui, sans-serif';
  c.textAlign = 'center'; c.zIndex = '2147483647'; c.pointerEvents = 'none';
  c.boxShadow = '0 8px 30px rgba(0,0,0,.35)'; c.transition = 'opacity .25s'; c.opacity = '0';
  document.documentElement.appendChild(cap);
  const cur = document.createElement('div');
  cur.id = 'vcur';
  const u = cur.style;
  u.position = 'fixed'; u.left = '640px'; u.top = '360px'; u.width = '22px'; u.height = '22px';
  u.marginLeft = '-11px'; u.marginTop = '-11px'; u.borderRadius = '50%'; u.zIndex = '2147483647';
  u.background = 'rgba(252,61,68,.35)'; u.border = '3px solid #FC3D44'; u.pointerEvents = 'none';
  u.transition = 'left .7s ease, top .7s ease, transform .15s'; u.boxSizing = 'border-box';
  document.documentElement.appendChild(cur);
  document.querySelectorAll('.maker-badge').forEach(e => { e.style.display = 'none'; });
}"""


def fmt(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 60}:{s % 60:02d}"


class Rec:
    def __init__(self, page):
        self.page = page
        self.born = time.time()
        self.t0 = self.born
        self.steps: list[dict] = []

    def ensure(self):
        self.page.evaluate(OVERLAY_JS)

    def caption(self, text: str, hold: float = 2.4, log: bool = True):
        self.ensure()
        self.page.evaluate("() => document.querySelectorAll('.maker-badge').forEach(e => { e.style.display = 'none'; })")
        if log:
            self.steps.append({"t": fmt(time.time() - self.t0 + LEAD), "text": text})
        self.page.evaluate("""t => { const c = document.getElementById('vcap'); c.textContent = t; c.style.opacity = '1'; }""", text)
        self.page.wait_for_timeout(int(hold * 1000))

    def hide_caption(self):
        self.page.evaluate("() => { const c = document.getElementById('vcap'); if (c) c.style.opacity = '0'; }")

    def move(self, loc):
        loc = loc.locator("visible=true").first if hasattr(loc, "locator") else loc
        loc.scroll_into_view_if_needed()
        box = loc.bounding_box()
        self.ensure()
        self.page.evaluate("([x, y]) => { const c = document.getElementById('vcur'); c.style.left = x + 'px'; c.style.top = y + 'px'; }",
                           [box["x"] + min(box["width"] / 2, 60), box["y"] + box["height"] / 2])
        self.page.wait_for_timeout(800)
        return loc

    def click(self, loc, pause: float = 0.7):
        loc = self.move(loc)
        self.page.evaluate("() => { document.getElementById('vcur').style.transform = 'scale(.7)'; }")
        self.page.wait_for_timeout(120)
        loc.click()
        self.page.evaluate("() => { const c = document.getElementById('vcur'); if (c) c.style.transform = ''; }")
        self.page.wait_for_timeout(int(pause * 1000))

    def type(self, loc, text: str, pause: float = 0.6):
        loc = self.move(loc)
        loc.click()
        loc.press_sequentially(text, delay=55)
        self.page.wait_for_timeout(int(pause * 1000))

    def select(self, loc, label: str, pause: float = 0.7):
        loc = self.move(loc)
        options = loc.locator("option").all_inner_texts()
        match = next((o for o in options if o == label), None) or next((o for o in options if o.startswith(label)), None)
        if match is None:
            raise RuntimeError(f"no option {label!r} in {options}")
        loc.select_option(label=match)
        self.page.wait_for_timeout(int(pause * 1000))


def encode(webm: Path, slug: str, trim: float, folder: Path) -> float:
    folder.mkdir(parents=True, exist_ok=True)
    mp4 = folder / f"{slug}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{max(trim, 0):.2f}", "-i", str(webm), "-vf", "scale=1280:-2,fps=24",
                    "-c:v", "libx264", "-crf", "29", "-preset", "slow", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-an", str(mp4)], check=True)
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                         capture_output=True, text=True, check=True)
    seconds = float(out.stdout.strip())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "3.5", "-i", str(mp4), "-frames:v", "1", "-q:v", "4",
                    str(folder / f"{slug}.jpg")], check=True)
    print(f"  {slug}: {seconds:.1f}s, {mp4.stat().st_size // 1024} KB")
    return seconds


def finish(context, page, rec: Rec, meta: dict, admin: bool = False):
    video = page.video
    context.close()
    path = Path(video.path())
    seconds = encode(path, meta["slug"], rec.t0 - rec.born - LEAD, harness.ADMIN_VIDEOS if admin else harness.PUBLIC_VIDEOS)
    meta = dict(meta, length=fmt(seconds), steps=rec.steps)
    meta_dir = ADMIN_META_DIR if admin else META_DIR
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / f"{meta['slug']}.json").write_text(json.dumps(meta, indent=2) + "\n")


def new_recording(browser, state=None):
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True, exist_ok=True)
    kw = dict(viewport={"width": 1280, "height": 720}, record_video_dir=str(TMP), record_video_size={"width": 1280, "height": 720})
    if state:
        kw["storage_state"] = state
    context = browser.new_context(**kw)
    page = context.new_page()
    return context, page, Rec(page)


def nav(rec: Rec, key: str):
    page = rec.page
    page.keyboard.press("Escape")
    rec.click(page.locator(f"#side-nav [data-nav='{key}']"))
    page.wait_for_timeout(900)


# ---------------------------------------------------------------- first-day

def video_first_day(pw, one_time, log_path, admin: bool):
    """admin=True records the Administrator Guide's version, which starts at the launcher
    window. The public version starts at the sign-in page, because organizations are given
    an address and a one-time password rather than running the launcher themselves."""
    browser = pw.chromium.launch(executable_path=harness.CHROME)
    context, page, rec = new_recording(browser)
    if admin:
        printed = [
            ln.rstrip().replace(f":{harness.PORT}", ":8765").replace("/tmp/guide-capture/video-data/data.json", "/Users/you/Documents/CutNine data/data.json")
            for ln in Path(log_path).read_text().splitlines() if not ln.startswith("127.0.0.1")
        ]
        page.set_content(first_run.terminal_html(["Checking for updates...", "CutNine is up to date.", ""] + printed))
        rec.t0 = time.time()
        rec.caption("Start CutNine from its launcher. A window opens and prints the address and a one-time password.", 4.5)
        rec.caption("Keep that window open while the organization uses the app.", 2.5, log=False)
        page.goto(harness.BASE + "/")
        page.wait_for_selector("#login-username")
        rec.caption("Open the address in a browser. Sign in as coach with the one-time password.", 2.2)
    else:
        page.goto(harness.BASE + "/")
        page.wait_for_selector("#login-username")
        page.wait_for_timeout(1200)
        rec.t0 = time.time()
        rec.caption("Open your site's address. Sign in as coach with the one-time password you were given.", 3.2)
    rec.type(page.locator("#login-username"), "coach")
    rec.type(page.locator("#login-password"), one_time)
    rec.click(page.locator("#login-submit"), 1.2)

    page.wait_for_selector("#setup-form:not(.hidden)")
    rec.caption("The first sign-in asks you to choose your own password.", 2.4)
    rec.type(page.locator("#setup-password"), harness.COACH_PASSWORD)
    rec.type(page.locator("#setup-confirm"), harness.COACH_PASSWORD)
    rec.click(page.locator("#setup-submit"), 1.6)

    page.wait_for_selector("#app-view:not(.hidden)")
    page.wait_for_timeout(1000)
    rec.caption("You are in. Next, put your club's name and logo on it. Open Theme Studio.", 2.6)
    nav(rec, "theme-studio")
    page.wait_for_selector(".ts-grid")
    rec.caption("Under Brand identity, type your club name.", 1.8)
    page.locator("#ts-club-name").fill("")
    rec.type(page.locator("#ts-club-name"), "Riverbend Fastpitch")
    page.locator("#ts-club-name").press("Tab")
    rec.caption("Upload your logo. Light mode and dark mode logos and the small icon each have their own slot.", 2.4)
    page.locator(".ts-drop input[type=file]").nth(1).set_input_files(str(LOGO))
    page.wait_for_timeout(1500)
    rec.caption("On the App tab, pick a color preset. The whole app, and every email it sends, takes on your colors.", 2.6)
    rec.click(page.locator(".ts .seg-btn[data-target=app]"), 0.8)
    rec.click(page.locator(".ts-group-head", has_text="Colors"), 0.8)
    rec.click(page.locator(".ts-preset").nth(1), 1.2)
    rec.caption("Publish the theme so everyone sees it.", 1.8)
    rec.click(page.get_by_role("button", name="Publish theme"), 0.8)
    rec.click(page.locator("#ts-publish-go"), 2.2)
    if admin:
        rec.caption("That is the first-day setup: installed, signed in, and wearing the organization's name.", 3.2)
        meta = {
            "slug": "new-instance", "title": "Start a new instance: launcher, first sign-in and branding",
            "summary": "From the launcher window to a branded home page: the one-time password, choosing the coach password, and adding the organization's name and logo.",
            "order": 1, "article": "first-sign-in",
        }
    else:
        rec.caption("That is the first-day setup: signed in, and wearing your club's name.", 3.2)
        meta = {
            "slug": "first-day", "title": "Your first day: sign in and set up your club",
            "summary": "From the sign-in page to a branded home page: the one-time password, choosing your own, and adding your club's name and logo.",
            "order": 1, "article": "first-sign-in",
        }
    finish(context, page, rec, meta, admin=admin)
    browser.close()


def dlg(rec, name, **kw):
    return rec.page.locator("dialog[open]").get_by_role("button", name=name, **kw)


def video_add_players(rec):
    page = rec.page
    nav(rec, "teams")
    rec.caption("Start with your teams. Open Team & Staff, then choose Add team.", 2.6)
    rec.click(page.get_by_role("button", name="Add team").first)
    rec.caption("Name the team, then set its sport, season and year.", 2.2)
    rec.type(page.locator("#team-name"), "Riverbend 10U")
    rec.select(page.locator("#team-season"), "Spring")
    rec.click(dlg(rec, "Save"), 1.4)
    rec.caption("Your team is on the list. Now add its players on Roster & Logins.", 2.6)
    nav(rec, "roster")
    rec.click(page.get_by_role("button", name="Add player").first)
    rec.caption("Enter a name, pick the team and position, and give her a jersey number.", 2.4)
    rec.type(page.locator("#player-name"), "Jada Whitfield")
    rec.select(page.locator("#player-team"), "Riverbend 10U")
    rec.select(page.locator("#player-position"), "Shortstop")
    rec.type(page.locator("#player-number"), "14")
    rec.caption("Add a username and password here if you want her family to have a login. You can also do that later.", 3.2)
    rec.click(dlg(rec, "Save player"), 1.6)
    rec.caption("She now appears on the roster, ready for ratings, goals and messages.", 3.0)


def video_schedule_event(rec):
    page = rec.page
    nav(rec, "schedule")
    rec.caption("Open Schedule. Everything for the season lives on one calendar.", 2.6)
    rec.click(page.get_by_role("button", name="Add event").first)
    rec.caption("Choose the team and the kind of event, then give it a title.", 2.2)
    rec.select(page.locator("#event-team"), "Riverbend 12U")
    rec.select(page.locator("#event-type"), "Game")
    rec.type(page.locator("#event-title"), "vs. Harbor Hawks")
    rec.caption("Set the date, the start and end times, and where to be.", 2.2)
    rec.move(page.locator("#event-date"))
    page.fill("#event-date", seed.day(6))
    page.fill("#event-start", "10:00")
    page.fill("#event-end", "12:00")
    page.wait_for_timeout(900)
    rec.type(page.locator("#event-location"), "Home field 2")
    rec.type(page.locator("#event-notes"), "Arrive 30 minutes early. Bring both uniforms.")
    rec.click(dlg(rec, "Save event"), 1.6)
    rec.caption("Players and families see it on their calendars. Click any event for the details.", 2.8)
    rec.click(page.locator("button.cal-ev", has_text="Harbor Hawks").first, 1.5)
    rec.caption("The pop-up shows who is going, who can't make it and who hasn't answered. Edit or delete it from here.", 3.0)


def video_rate_and_report(rec):
    page = rec.page
    nav(rec, "dev")
    rec.caption("Open Player Development and choose a player.", 2.4)
    rec.click(page.locator("button.player-btn", has_text="Ella Brooks").first, 1.2)
    rec.caption("Each skill is rated from 1 to 5. Click a circle to set the score. Click the left half for a half point.", 3.2)
    row = page.locator("[role=group][aria-label='Rate 1 to 5']").nth(8)
    rec.click(row.locator("[aria-label='Rate up to 4 out of 5']"), 1.4)
    rec.caption("Every rating is saved with its date, so the progress chart builds itself.", 3.0)
    nav(rec, "reports")
    rec.caption("When the season has some history, open Reports.", 2.2)
    rec.click(page.locator("#page-view button", has_text="Player progress reports").first, 1.4)
    rec.caption("Preview a player's report to see what her family will receive.", 2.4)
    rec.click(page.locator("tr", has_text="Maya Torres").get_by_role("button", name="Preview"), 2.0)
    rec.caption("Ratings, measurements and goals, ready to print or send to the family.", 3.4)


def video_send_message(rec):
    page = rec.page
    nav(rec, "messages")
    rec.caption("Open Messages and choose New message.", 2.2)
    rec.click(page.get_by_role("button", name="New message").first)
    rec.caption("Choose who gets it: every team, one team, hand-picked players, or staff.", 2.6)
    audience = page.locator("#page-view select[aria-label='Send to']")
    audience.scroll_into_view_if_needed()
    one = [o for o in audience.locator("option").all_inner_texts() if o.startswith("One team")][0]
    rec.select(audience, one)
    extra = page.locator("#page-view select").nth(1)
    if extra.count() and extra.is_visible():
        extra.select_option(index=1)
        page.wait_for_timeout(800)
    rec.caption("Write your message.", 1.6)
    rec.type(page.locator("#page-view textarea[aria-label='Message']"), "Practice is moved to 6:00 at Rec Park on Thursday. Bring both gloves and water.")
    rec.caption("Attach a photo or PDF, or add something from Resources, if it helps.", 2.6)
    rec.click(page.get_by_role("button", name="Send message").first, 1.8)
    rec.caption("Players and families see it in their inbox, and replies come back to you here.", 3.2)


def video_run_tryouts(rec):
    page = rec.page
    nav(rec, "tryouts")
    rec.caption("Tryouts has its own home. Open a tryout to see everyone who signed up.", 2.8)
    rec.click(page.get_by_text("Spring 12U tryouts").first, 1.5)
    rec.caption("Check players in as they arrive. Share the sign-up link or QR code so families can register.", 3.2)
    rec.click(page.get_by_role("tab", name="Score").first, 1.4)
    rec.caption("Score each player against your rubric, 1 to 5 per item. Every coach's scores are averaged.", 3.2)
    rec.click(page.get_by_role("tab", name="Results board").first, 1.6)
    rec.caption("The Results board ranks everyone by their scores, so selection is a conversation about data.", 3.4)
    rec.caption("To send results, tick players, or the top box for everyone, and click Send.", 2.6)
    rec.click(page.locator("#page-view thead input[type=checkbox]").first, 0.8)
    rec.click(page.get_by_role("button", name="Send", exact=True).first, 1.2)
    rec.caption("Choose a made-the-team letter, a not-selected letter, or a plain message.", 2.6)
    rec.click(page.get_by_text("Made-the-team letter").first, 2.0)
    rec.caption("Pick a template and adjust the wording for this send. The offer email carries Accept and Decline buttons.", 4.0)
    page.keyboard.press("Escape")
    page.wait_for_timeout(600)


SEEDED = [
    ("add-players", video_add_players, {
        "title": "Add your teams and players", "article": "teams-and-players", "order": 2,
        "summary": "Create a team, then add a player to it with a position, a jersey number and an optional family login."}),
    ("schedule-event", video_schedule_event, {
        "title": "Put a game on the schedule", "article": "schedule", "order": 3,
        "summary": "Add a game with its time, place and notes, and see it appear on the calendar."}),
    ("rate-and-report", video_rate_and_report, {
        "title": "Rate a player and preview her report", "article": "rate-players", "order": 4,
        "summary": "Set a skill rating in a click, then open a progress report the way a family would see it."}),
    ("send-message", video_send_message, {
        "title": "Send a message to a team", "article": "messages", "order": 5,
        "summary": "Write one message to a whole team from Messages."}),
    ("run-tryouts", video_run_tryouts, {
        "title": "Run a tryout from sign-up to results", "article": "tryouts", "order": 6,
        "summary": "Open a tryout, check players in and read the Results board."}),
]


def run_seeded(pw, wanted):
    todo = [x for x in SEEDED if not wanted or x[0] in wanted]
    if not todo:
        return
    with harness.server("/tmp/guide-capture/video-seeded") as (one_time, _log):
        browser = pw.chromium.launch(executable_path=harness.CHROME)
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        page = ctx.new_page()
        harness.sign_in_first_time(page, one_time)
        harness.attach_api(page)
        seed.seed_all(page, harness.BASE)
        state = ctx.storage_state()
        ctx.close()
        for slug, fn, meta in todo:
            print(slug)
            context, vpage, rec = new_recording(browser, state)
            vpage.goto(harness.BASE + "/")
            vpage.wait_for_selector("#app-view:not(.hidden)")
            vpage.wait_for_timeout(1500)
            rec.t0 = time.time()
            rec.ensure()
            fn(rec)
            finish(context, vpage, rec, dict(meta, slug=slug))
        browser.close()


def main(argv: list[str]) -> int:
    wanted = set(argv)
    with sync_playwright() as pw:
        for slug, admin in (("first-day", False), ("new-instance", True)):
            if wanted and slug not in wanted:
                continue
            print(slug)
            with harness.server("/tmp/guide-capture/video-data", first_run.placeholder(pw)) as (one_time, log_path):
                LOGO.parent.mkdir(parents=True, exist_ok=True)
                b = pw.chromium.launch(executable_path=harness.CHROME)
                pg = b.new_page()
                LOGO.write_bytes(seed.logo_png(pg))
                b.close()
                video_first_day(pw, one_time, log_path, admin)
        run_seeded(pw, wanted)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
