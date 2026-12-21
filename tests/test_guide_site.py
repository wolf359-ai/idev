#!/usr/bin/env python3
"""Checks for the public Help Center under website/ (the cutnine.app guide)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "website"
GUIDE = SITE / "guide"
ADMIN = ROOT / "docs" / "admin-guide"

# Hosting the program is the administrators' job, so none of this may appear on the public site.
HOSTING_TERMS = (
    "instance.json", "Start CutNine", "Start idev", "launcher", "trycloudflare", "cloudflared", "Documents/CutNine", "Documents/idev",
    "IDEV_", "CUTNINE_", "support bundle", "127.0.0.1", "python3 app.py", "Cloudflare Tunnel",
)


class LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        for key in ("href", "src", "poster"):
            if attrs.get(key):
                self.refs.append((tag, attrs[key]))


def parse(path: Path) -> LinkCollector:
    collector = LinkCollector()
    collector.feed(path.read_text(encoding="utf-8"))
    return collector


class GuideSiteTests(unittest.TestCase):
    def test_generated_files_are_current(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_guide.py"), "--check"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_every_page_has_title_and_no_leftover_tokens(self):
        pages = sorted(GUIDE.glob("*.html")) + sorted(ADMIN.glob("*.html"))
        self.assertGreaterEqual(len(pages), 40)
        for page in pages:
            text = page.read_text(encoding="utf-8")
            self.assertRegex(text, r"<title>[^<]+</title>", page.name)
            self.assertNotIn("{{", text, page.name)
            self.assertNotIn("}}", text.replace("}}}", ""), page.name)

    def test_links_images_and_videos_resolve(self):
        pages = sorted(GUIDE.glob("*.html")) + sorted(ADMIN.glob("*.html")) + [SITE / "index.html"]
        ids = {p: parse(p).ids for p in pages}
        for page in pages:
            for tag, ref in parse(page).refs:
                parsed = urlparse(ref)
                if parsed.scheme in ("http", "https", "mailto", "tel") or ref.startswith(("#", "data:", "javascript:")):
                    if ref.startswith("#") and len(ref) > 1:
                        self.assertIn(ref[1:], ids[page], f"{page.name}: {ref}")
                    continue
                target = (page.parent / unquote(parsed.path)).resolve()
                self.assertTrue(target.exists(), f"{page.name}: {tag} {ref} is missing")
                if parsed.fragment and parsed.fragment not in ("login", "signup") and target.suffix == ".html" and target in ids:
                    self.assertIn(parsed.fragment, ids[target], f"{page.name}: {ref}")

    def test_every_video_has_a_file_poster_and_steps(self):
        for meta_dir, media in (
            (ROOT / "guide_src" / "videos", SITE / "assets" / "video"),
            (ROOT / "guide_src" / "admin" / "videos", ADMIN / "assets" / "video"),
        ):
            self.check_videos(meta_dir, media)

    def check_videos(self, meta_dir, media):
        metas = sorted(meta_dir.glob("*.json"))
        self.assertTrue(metas)
        for meta_path in metas:
            meta = json.loads(meta_path.read_text())
            slug = meta["slug"]
            self.assertTrue((media / f"{slug}.mp4").exists(), slug)
            self.assertTrue((media / f"{slug}.jpg").exists(), slug)
            self.assertRegex(meta["length"], r"^\d+:\d\d$")
            self.assertTrue(meta["steps"], slug)

    def test_public_site_has_no_hosting_instructions(self):
        for page in list(GUIDE.glob("*.html")) + [SITE / "index.html"] + [SITE / "assets" / "search-index.js"]:
            text = page.read_text(encoding="utf-8")
            for term in HOSTING_TERMS:
                self.assertNotIn(term, text, f"{page.name} mentions {term!r}; that belongs in the Administrator Guide")
        for name in ("install", "backups", "cloudflare-address", "multiple-organizations", "updates-support", "phone-and-public-link", "privacy-terms"):
            self.assertFalse((GUIDE / f"{name}.html").exists(), name)
        for shot in ("terminal-start", "admin-backups", "admin-support", "admin-phone", "help"):
            self.assertFalse((SITE / "assets" / "shots" / f"{shot}.webp").exists(), shot)
        self.assertFalse((SITE / "assets" / "video" / "new-instance.mp4").exists())

    def test_administrator_guide_is_separate_and_not_indexed(self):
        for name in ("index", "install", "backups", "cloudflare-address", "multiple-organizations", "updates-support", "troubleshooting"):
            page = ADMIN / f"{name}.html"
            self.assertTrue(page.exists(), name)
            self.assertIn('name="robots" content="noindex, nofollow"', page.read_text(encoding="utf-8"), name)
        landing = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("admin-guide", landing)

    def test_landing_page_links_to_the_guide(self):
        landing = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="guide/index.html"', landing)
        self.assertIn('id="guide"', landing)
        self.assertRegex(landing, r'location\.hash === "#login"')
        for page in GUIDE.glob("*.html"):
            self.assertIn("../index.html", page.read_text(encoding="utf-8"), page.name)

    def test_logos_are_vector_and_outlined(self):
        brand = SITE / "assets" / "brand"
        for name in ("logo-light", "logo-dark", "logo-tagline-light", "logo-tagline-dark", "mark-light", "mark-dark"):
            svg = (brand / f"cutnine-{name}.svg").read_text(encoding="utf-8")
            self.assertTrue(svg.startswith("<svg"), name)
            self.assertNotIn("<text", svg, f"{name} must not depend on an installed font")
            self.assertNotIn("<image", svg, f"{name} must be real vector art")
        self.assertEqual(sorted(p.name for p in brand.glob("*.png")), ["cutnine-mark-light-512.png"])
        for page in [SITE / "index.html", *GUIDE.glob("*.html"), *ADMIN.glob("*.html")]:
            self.assertNotRegex(page.read_text(encoding="utf-8"), r"cutnine-logo-[a-z-]+\.png", page.name)

    def test_search_index_covers_every_article(self):
        index = (SITE / "assets" / "search-index.js").read_text(encoding="utf-8")
        slugs = {p.stem for p in (ROOT / "guide_src" / "articles").glob("*.html")}
        for slug in slugs:
            self.assertRegex(index, re.escape(f'"{slug}.html"') + "|" + re.escape(f'"{slug}"'), slug)


if __name__ == "__main__":
    unittest.main()
