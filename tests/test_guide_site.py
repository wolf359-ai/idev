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
        pages = sorted(GUIDE.glob("*.html"))
        self.assertGreaterEqual(len(pages), 30)
        for page in pages:
            text = page.read_text(encoding="utf-8")
            self.assertRegex(text, r"<title>[^<]+</title>", page.name)
            self.assertNotIn("{{", text, page.name)
            self.assertNotIn("}}", text.replace("}}}", ""), page.name)

    def test_links_images_and_videos_resolve(self):
        pages = sorted(GUIDE.glob("*.html")) + [SITE / "index.html"]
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
        metas = sorted((ROOT / "guide_src" / "videos").glob("*.json"))
        self.assertTrue(metas)
        for meta_path in metas:
            meta = json.loads(meta_path.read_text())
            slug = meta["slug"]
            self.assertTrue((SITE / "assets" / "video" / f"{slug}.mp4").exists(), slug)
            self.assertTrue((SITE / "assets" / "video" / f"{slug}.jpg").exists(), slug)
            self.assertRegex(meta["length"], r"^\d+:\d\d$")
            self.assertTrue(meta["steps"], slug)

    def test_landing_page_links_to_the_guide(self):
        landing = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="guide/index.html"', landing)
        self.assertIn('id="guide"', landing)
        self.assertRegex(landing, r'location\.hash === "#login"')
        for page in GUIDE.glob("*.html"):
            self.assertIn("../index.html", page.read_text(encoding="utf-8"), page.name)

    def test_search_index_covers_every_article(self):
        index = (SITE / "assets" / "search-index.js").read_text(encoding="utf-8")
        slugs = {p.stem for p in (ROOT / "guide_src" / "articles").glob("*.html")}
        for slug in slugs:
            self.assertRegex(index, re.escape(f'"{slug}.html"') + "|" + re.escape(f'"{slug}"'), slug)


if __name__ == "__main__":
    unittest.main()
