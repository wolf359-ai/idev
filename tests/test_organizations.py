"""The organization Log In page: the registry tool, the generated pages and the browser lookup."""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import organizations as orgs  # noqa: E402

SITE = ROOT / "website"
NODE = shutil.which("node")

REGISTRY = {
    "domain": "cutnine.app",
    "organizations": [
        {"code": "foothill", "name": "Foothill Youth Baseball", "url": "https://foothill.cutnine.app", "status": "active"},
        {"code": "rivercity", "name": "River City Softball", "url": "https://login.rivercity.org", "status": "paused",
         "message": "Registration is closed until March 1."},
    ],
}

# What visitors might type, and the code they should reach (None means not found).
TYPED = [
    ("foothill", "foothill"),
    ("  FootHill  ", "foothill"),
    ("foothill.cutnine.app", "foothill"),
    ("https://foothill.cutnine.app", "foothill"),
    ("HTTPS://Foothill.CutNine.app/some/page?x=1#top", "foothill"),
    ("foothill.cutnine.app:443", "foothill"),
    ("foothill.cutnine.app.", "foothill"),
    ("cutnine.app/login/foothill", "foothill"),
    ("https://www.cutnine.app/login/foothill/", "foothill"),
    ("login.rivercity.org", "rivercity"),
    ("rivercity", "rivercity"),
    ("", None),
    ("   ", None),
    ("nobody", None),
    ("cutnine.app", None),
    ("cutnine.app/login/", None),
    ("evil.com/login/foothill", None),
    ("foothill.evil.com", None),
    ("a.foothill.cutnine.app", None),
    ("foothill.cutnine.app@evil.com", None),
]


def run(*argv: str, site: Path) -> tuple[int, str]:
    out = io.StringIO()
    err = io.StringIO()
    old = sys.stderr
    sys.stderr = err
    try:
        code = orgs.main(["--site", str(site), *argv], out=out)
    finally:
        sys.stderr = old
    return code, out.getvalue() + err.getvalue()


class RegistryToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.site = Path(self.tmp.name)

    def add_foothill(self):
        return run("add", "foothill", "--name", "Foothill Youth Baseball", "--url", "https://foothill.cutnine.app", site=self.site)

    def test_add_writes_registry_and_short_link_page(self):
        code, text = self.add_foothill()
        self.assertEqual(code, 0, text)
        self.assertIn("https://cutnine.app/login/foothill/", text)
        data = json.loads((self.site / "organizations.json").read_text())
        self.assertEqual(data["organizations"][0]["code"], "foothill")
        page = (self.site / "login" / "foothill" / "index.html").read_text()
        self.assertIn('data-org="foothill"', page)
        self.assertIn('src="../../assets/login.js"', page)
        self.assertIn('noindex', page)
        self.assertTrue((self.site / "login" / "index.html").exists())
        self.assertEqual(run("check", site=self.site)[0], 0)

    def test_rejects_bad_codes_names_and_addresses(self):
        cases = [
            ("login", "Fine Name", "https://a.example.com", "reserved"),
            ("Has Space", "Fine Name", "https://a.example.com", "not allowed"),
            ("lead-", "Fine Name", "https://a.example.com", "not allowed"),
            ("x" * 41, "Fine Name", "https://a.example.com", "not allowed"),
            ("good", "<script>", "https://a.example.com", "Name must"),
            ("good", "Fine Name", "http://a.example.com", "https://"),
            ("good", "Fine Name", "https://a.example.com/path", "just the address"),
            ("good", "Fine Name", "https://user:pw@a.example.com", "just the address"),
            ("good", "Fine Name", "javascript:alert(1)", "https://"),
        ]
        for code, name, url, expect in cases:
            with self.subTest(code=code, name=name, url=url):
                status, text = run("add", code, "--name", name, "--url", url, site=self.site)
                self.assertEqual(status, 2, text)
                self.assertIn(expect, text)
        self.assertFalse((self.site / "organizations.json").exists())

    def test_localhost_may_use_http(self):
        self.assertEqual(run("add", "local", "--name", "Local", "--url", "http://localhost:8765", site=self.site)[0], 0)

    def test_duplicate_code_and_address_are_refused(self):
        self.add_foothill()
        self.assertEqual(run("add", "foothill", "--name", "Other", "--url", "https://other.cutnine.app", site=self.site)[0], 2)
        status, text = run("add", "other", "--name", "Other", "--url", "https://FOOTHILL.cutnine.app/", site=self.site)
        self.assertEqual(status, 2)
        self.assertIn("already used", text)

    def test_pause_message_and_resume(self):
        self.add_foothill()
        run("pause", "foothill", "--message", "Back in March.", site=self.site)
        org = json.loads((self.site / "organizations.json").read_text())["organizations"][0]
        self.assertEqual((org["status"], org["message"]), ("paused", "Back in March."))
        status, text = run("resolve", "foothill", site=self.site)
        self.assertIn("paused", text)
        self.assertIn("Back in March.", text)
        run("resume", "foothill", site=self.site)
        org = json.loads((self.site / "organizations.json").read_text())["organizations"][0]
        self.assertEqual(org["status"], "active")
        self.assertNotIn("message", org)
        self.assertEqual(run("pause", "foothill", "--message", "x" * 201, site=self.site)[0], 2)

    def test_update_and_remove(self):
        self.add_foothill()
        run("update", "foothill", "--name", "Foothill Baseball Club", site=self.site)
        self.assertEqual(json.loads((self.site / "organizations.json").read_text())["organizations"][0]["name"], "Foothill Baseball Club")
        status, text = run("remove", "foothill", site=self.site)
        self.assertEqual(status, 0, text)
        self.assertFalse((self.site / "login" / "foothill").exists())
        self.assertEqual(run("remove", "foothill", site=self.site)[0], 2)

    def test_build_never_deletes_files_it_did_not_generate(self):
        self.add_foothill()
        mine = self.site / "login" / "custom"
        mine.mkdir()
        (mine / "index.html").write_text("<p>hand made</p>")
        run("build", site=self.site)
        self.assertTrue((mine / "index.html").exists())

    def test_check_notices_drift(self):
        self.add_foothill()
        (self.site / "login" / "foothill" / "index.html").write_text("changed")
        status, text = run("check", site=self.site)
        self.assertEqual(status, 1)
        self.assertIn("out of date", text)
        (self.site / "login" / "foothill" / "index.html").unlink()
        self.assertIn("missing", run("check", site=self.site)[1])

    def test_check_flags_a_hand_edited_registry(self):
        self.add_foothill()
        path = self.site / "organizations.json"
        data = json.loads(path.read_text())
        data["organizations"].append({"code": "Foothill", "name": "Dup", "url": "http://insecure.example.com"})
        path.write_text(json.dumps(data))
        status, text = run("check", site=self.site)
        self.assertEqual(status, 1)
        self.assertIn("lowercase", text)

    def test_python_lookup(self):
        for typed, expected in TYPED:
            with self.subTest(typed=typed):
                found = orgs.resolve(REGISTRY, typed)
                self.assertEqual(found["code"] if found else None, expected)


@unittest.skipUnless(NODE, "node is not installed")
class BrowserLookupTests(unittest.TestCase):
    def test_browser_lookup_matches_the_tool(self):
        script = (
            "const l=require(process.argv[1]);const reg=JSON.parse(process.argv[2]);"
            "const typed=JSON.parse(process.argv[3]);"
            "console.log(JSON.stringify(typed.map(t=>{const o=l.find(reg,t);return o?o.code:null;})));"
        )
        result = subprocess.run(
            [NODE, "-e", script, str(SITE / "assets" / "login.js"), json.dumps(REGISTRY), json.dumps([t for t, _ in TYPED])],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [expected for _, expected in TYPED])

    def test_only_safe_addresses_are_followed(self):
        script = (
            "const l=require(process.argv[1]);"
            "console.log(JSON.stringify(['https://a.cutnine.app','http://localhost:8765','http://a.example.com',"
            "'javascript:alert(1)','data:text/html,x','//evil.com'].map(u=>l.safeUrl(u)!=='')));"
        )
        result = subprocess.run([NODE, "-e", script, str(SITE / "assets" / "login.js")], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(result.stdout), [True, True, False, False, False, False])

    def test_sign_in_form_posts_to_the_organizations_server(self):
        script = (
            "const l=require(process.argv[1]);"
            "console.log(JSON.stringify(['https://foothill.cutnine.app','https://club.example.org/app/',"
            "'http://localhost:8765','javascript:alert(1)'].map(u=>l.loginAction(u))));"
        )
        result = subprocess.run([NODE, "-e", script, str(SITE / "assets" / "login.js")], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [
            "https://foothill.cutnine.app/login/website",
            "https://club.example.org/login/website",
            "http://localhost:8765/login/website",
            "",
        ])


class WebsiteWiringTests(unittest.TestCase):
    def test_committed_registry_and_pages_are_in_step(self):
        out = io.StringIO()
        self.assertEqual(orgs.check(orgs.load(SITE / "organizations.json"), SITE, out), 0, out.getvalue())

    def test_log_in_goes_to_the_finder_everywhere(self):
        landing = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="login/index.html"', landing)
        self.assertNotIn("Log In to CutNine", landing)
        for page in (SITE / "guide").glob("*.html"):
            text = page.read_text(encoding="utf-8")
            self.assertIn('href="../login/index.html">Log In', text, page.name)
            self.assertNotIn("index.html#login", text, page.name)

    def test_finder_page_loads_its_assets_and_registry(self):
        page = (SITE / "login" / "index.html").read_text(encoding="utf-8")
        for needle in ('href="../assets/login.css"', 'src="../assets/login.js"', 'data-registry="../organizations.json"'):
            self.assertIn(needle, page)
        for asset in ("login.css", "login.js"):
            self.assertTrue((SITE / "assets" / asset).exists())


if __name__ == "__main__":
    unittest.main()
