#!/usr/bin/env python3
"""Build the CutNine guides from the fragments in guide_src.

Two separate sites come from one builder:

    public   guide_src/            ->  website/guide/        the public Help Center for
                                       organizations that use CutNine
    admin    guide_src/admin/      ->  docs/admin-guide/     the Administrator Guide for the
                                       people who host and manage CutNine (not published)

    python3 tools/build_guide.py                 write both
    python3 tools/build_guide.py --only admin    write one of them
    python3 tools/build_guide.py --check         exit 1 if committed output is out of date

Each article is guide_src/articles/<slug>.html: a small front matter block
(title, category, order, level, minutes, summary, keywords, related) followed by
the article body. In a body, these tokens are replaced:

    {{shot:name|Alt text|Caption}}   a screenshot from website/assets/shots/name.webp
    {{video:slug}}                   a walkthrough from guide_src/videos/slug.json
    {{a:slug}} / {{a:slug|text}}     a link to another article
    {{pub:slug}}                     (admin guide only) a link to a public Help Center article

The builder fails on a missing image, video, article or category, so a broken
reference never ships. Only the standard library and (for image sizes) Pillow are used.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEBSITE = ROOT / "website"
ADMIN_ROOT = ROOT / "docs" / "admin-guide"


@dataclass(frozen=True)
class Profile:
    key: str
    src: Path
    root: Path  # the folder the build writes into (and --check compares against)
    pages: str  # folder under root that holds the pages ("" means root itself)
    assets: str  # prefix from a page to the assets folder
    asset_root: Path  # where this guide's screenshots and videos live
    label: str  # "Help Center" or "Administrator Guide"
    copies_shared_assets: bool = False
    public_articles: tuple = field(default=(), compare=False)


PUBLIC = Profile("public", ROOT / "guide_src", WEBSITE, "guide", "../assets/", WEBSITE / "assets", "Help Center")
ADMIN = Profile("admin", ROOT / "guide_src" / "admin", ADMIN_ROOT, "", "assets/", ADMIN_ROOT / "assets", "Administrator Guide", True)
PROFILES = {"public": PUBLIC, "admin": ADMIN}

LOGO_RATIO = 562.48 / 132.73


def logo_img(prefix: str, tone: str, height: int, tagline: bool = False) -> str:
    """The CutNine logo as SVG; tone is "light" on light backgrounds, "dark" on dark ones."""
    name = f"cutnine-logo-tagline-{tone}" if tagline else f"cutnine-logo-{tone}"
    return (
        f'<img class="brand-logo" src="{prefix}brand/{name}.svg" '
        f'width="{round(height * LOGO_RATIO)}" height="{height}" alt="CutNine">'
    )


def logo_picture(prefix: str, tone: str, height: int) -> str:
    """Header logo: the plain logo on narrow screens, the one with the slogan once there is room."""
    wide = f"{prefix}brand/cutnine-logo-tagline-{tone}.svg"
    return f'<picture><source media="(min-width: 1100px)" srcset="{wide}">{logo_img(prefix, tone, height)}</picture>'


class BuildError(Exception):
    pass


# ----------------------------------------------------------------- parsing


def parse_fragment(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)\Z", text, re.S)
    if not m:
        raise BuildError(f"{path.name}: missing front matter")
    meta: dict = {}
    for line in m.group(1).splitlines():
        if not line.strip():
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    meta.setdefault("slug", path.stem)
    return meta, m.group(2).strip()


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "svg"):
            self.skip += 1
        if tag in ("p", "li", "h2", "h3", "tr", "br", "figcaption"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "svg") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def plain_text(fragment: str) -> str:
    p = _Text()
    p.feed(fragment)
    return re.sub(r"\s+", " ", "".join(p.parts)).strip()


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


# ------------------------------------------------------------------- model


class Site:
    def __init__(self, profile: Profile = PUBLIC) -> None:
        self.profile = profile
        SRC = profile.src
        self.public_slugs: set[str] = set()
        if profile.key == "admin":
            self.public_titles = {p.stem: parse_fragment(p)[0]["title"] for p in (PUBLIC.src / "articles").glob("*.html")}
            self.public_slugs = set(self.public_titles)
        self.cfg = json.loads((SRC / "site.json").read_text(encoding="utf-8"))
        self.categories = {c["id"]: c for c in self.cfg["categories"]}
        self.articles: dict[str, dict] = {}
        for path in sorted((SRC / "articles").glob("*.html")):
            meta, body = parse_fragment(path)
            slug = meta["slug"]
            for required in ("title", "category", "summary", "level", "minutes"):
                if not meta.get(required):
                    raise BuildError(f"{path.name}: front matter needs '{required}'")
            if meta["category"] not in self.categories:
                raise BuildError(f"{path.name}: unknown category '{meta['category']}'")
            if meta["level"] not in ("Beginner", "Intermediate", "Advanced"):
                raise BuildError(f"{path.name}: level must be Beginner, Intermediate or Advanced")
            meta["order"] = int(meta.get("order", 100))
            meta["body_src"] = body
            self.articles[slug] = meta
        self.videos: dict[str, dict] = {}
        for path in sorted((SRC / "videos").glob("*.json")):
            v = json.loads(path.read_text(encoding="utf-8"))
            self.videos[v["slug"]] = v
        self.video_order = sorted(self.videos.values(), key=lambda v: v.get("order", 100))
        self.ordered = sorted(
            self.articles.values(),
            key=lambda a: (list(self.categories).index(a["category"]), a["order"], a["title"]),
        )
        self._validate()

    def _validate(self) -> None:
        for stage in self.cfg["stages"]:
            for slug in stage["articles"]:
                self.need(slug, f"stage {stage['id']}")
        for slug in self.cfg.get("popular", []):
            self.need(slug[0] if isinstance(slug, list) else slug, "popular")
        for slug in self.articles:
            for rel in filter(None, (r.strip() for r in self.articles[slug].get("related", "").split(","))):
                self.need(rel, f"{slug} related")
        self.need_video(self.cfg["featured_video"], "featured_video")
        for slug, _title, _blurb in self.cfg["stuck"]["links"]:
            self.need(slug, "stuck links")

    def need(self, slug: str, where: str) -> dict:
        if slug not in self.articles:
            raise BuildError(f"{where}: unknown article '{slug}'")
        return self.articles[slug]

    def need_video(self, slug: str, where: str) -> dict:
        if slug not in self.videos:
            raise BuildError(f"{where}: unknown video '{slug}'")
        return self.videos[slug]


# ------------------------------------------------------------- components


def e(text: str) -> str:
    return html.escape(text, quote=True)


def image_size(path: Path) -> tuple[int, int]:
    try:
        from PIL import Image
    except ImportError as err:  # pragma: no cover
        raise BuildError("Pillow is needed to read screenshot sizes: pip install Pillow") from err
    with Image.open(path) as img:
        return img.size


def shot_html(site: Site, name: str, alt: str, caption: str, prefix: str) -> str:
    path = site.profile.asset_root / "shots" / f"{name}.webp"
    if not path.exists():
        raise BuildError(f"missing screenshot {path.relative_to(ROOT)}")
    w, h = image_size(path)
    src = f"{prefix}shots/{name}.webp"
    cap = f"<figcaption>{e(caption)}</figcaption>" if caption else ""
    return (
        f'<figure class="shot"><a href="{src}" aria-label="Open the full-size screenshot: {e(alt)}">'
        f'<img src="{src}" width="{w}" height="{h}" loading="lazy" alt="{e(alt)}"></a>{cap}</figure>'
    )


def video_html(site: Site, slug: str, prefix: str, with_title: bool = True) -> str:
    v = site.need_video(slug, "video")
    folder = site.profile.asset_root / "video"
    mp4, poster = folder / f"{slug}.mp4", folder / f"{slug}.jpg"
    if not mp4.exists() or not poster.exists():
        raise BuildError(f"missing video files for '{slug}' in {folder.relative_to(ROOT)}")
    steps = "".join(
        f'<li><span class="time">{e(s["t"])}</span>{e(s["text"])}</li>' for s in v["steps"]
    )
    title = f'<span class="vid-title">{e(v["title"])} <span class="chip">{e(v["length"])}</span></span>' if with_title else ""
    return (
        f'<figure class="vid">{title}'
        f'<video controls preload="metadata" playsinline poster="{prefix}video/{slug}.jpg" '
        f'width="1280" height="720" aria-label="{e(v["title"])}">'
        f'<source src="{prefix}video/{slug}.mp4" type="video/mp4">'
        f'Your browser can\'t play this video. The steps are listed below.</video>'
        f'<figcaption>{e(v["summary"])} Each step is captioned on screen, so sound is optional.</figcaption>'
        f'<details><summary>Read the steps</summary><ol>{steps}</ol></details></figure>'
    )


def render_body(site: Site, art: dict, prefix: str) -> tuple[str, list[tuple[str, str]]]:
    body = art["body_src"]

    def shot(m: re.Match) -> str:
        parts = [p.strip() for p in m.group(1).split("|")]
        name = parts[0]
        alt = parts[1] if len(parts) > 1 else name
        cap = parts[2] if len(parts) > 2 else ""
        return shot_html(site, name, alt, cap, prefix)

    def vid(m: re.Match) -> str:
        return video_html(site, m.group(1).strip(), prefix)

    def link(m: re.Match) -> str:
        parts = [p.strip() for p in m.group(1).split("|")]
        target = site.need(parts[0], f"{art['slug']} link")
        text = parts[1] if len(parts) > 1 else target["title"]
        return f'<a href="{parts[0]}.html">{text}</a>'

    body = re.sub(r"\{\{shot:([^}]*)\}\}", shot, body)
    body = re.sub(r"\{\{video:([^}]*)\}\}", vid, body)
    def pub(m: re.Match) -> str:
        parts = [p.strip() for p in m.group(1).split("|")]
        if parts[0] not in site.public_slugs:
            raise BuildError(f"{art['slug']}: unknown public article '{parts[0]}'")
        text = parts[1] if len(parts) > 1 else site.public_titles[parts[0]]
        return f'<a href="{site.cfg["public_guide_url"]}{parts[0]}.html">{text}</a>'

    body = re.sub(r"\{\{a:([^}]*)\}\}", link, body)
    body = re.sub(r"\{\{pub:([^}]*)\}\}", pub, body)
    if "{{" in body:
        raise BuildError(f"{art['slug']}: unresolved token near {body[body.index('{{'):][:40]!r}")

    toc: list[tuple[str, str]] = []
    used: set[str] = set()

    def heading(m: re.Match) -> str:
        level, attrs, inner = m.group(1), m.group(2), m.group(3)
        idm = re.search(r'id="([^"]+)"', attrs)
        label = plain_text(inner)
        hid = idm.group(1) if idm else slugify(label)
        base, n = hid, 2
        while hid in used:
            hid, n = f"{base}-{n}", n + 1
        used.add(hid)
        if level == "2":
            toc.append((hid, label))
        if idm:
            return m.group(0)
        return f'<h{level} id="{hid}"{attrs}>{inner}</h{level}>'

    body = re.sub(r"<h([23])([^>]*)>(.*?)</h\1>", heading, body, flags=re.S)
    return body, toc


NAV_LINKS = [
    ("Features", "../index.html#features"),
    ("Player Analytics", "../index.html#features"),
    ("Clubs &amp; Leagues", "../index.html#features"),
    ("Pricing", "../index.html#pricing"),
]


def header_html(site: Site) -> str:
    if site.profile.key == "admin":
        return f"""<header class="navbar">
    <div class="nav-inner">
      <a href="index.html" class="brand-lockup" aria-label="CutNine Administrator Guide home">
        {logo_img(site.profile.assets, "light", 40)}
        <span class="brand-label">Administrator Guide</span>
      </a>
      <nav class="nav-links" aria-label="Guide">
        <a href="index.html">Overview</a>
        <a href="videos.html">Videos</a>
        <a href="{e(site.cfg["public_guide_url"])}index.html">Public Help Center</a>
      </nav>
      <div class="nav-actions"><span class="chip advanced">Internal</span></div>
    </div>
  </header>"""
    links = "\n        ".join(f'<a href="{href}">{text}</a>' for text, href in NAV_LINKS)
    return f"""<header class="navbar">
    <div class="nav-inner">
      <a href="../index.html" class="brand-lockup" aria-label="CutNine home">
        {logo_picture(site.profile.assets, "light", 40)}
      </a>
      <nav class="nav-links" aria-label="Site">
        {links}
        <a href="index.html" aria-current="page">Help Center</a>
      </nav>
      <div class="nav-actions">
        <a class="btn-ghost" href="../login/index.html">Log In</a>
        <a class="btn-primary" href="../index.html#signup">Start Free</a>
      </div>
    </div>
  </header>"""


def footer_html(site: Site) -> str:
    if site.profile.key == "admin":
        return f"""<footer class="footer">
    <div class="footer-inner">
      <a href="index.html" class="brand-lockup" aria-label="CutNine Administrator Guide home">
        {logo_img(site.profile.assets, "dark", 36)}
      </a>
      <div class="footer-links">
        <a href="index.html">Administrator Guide</a>
        <a href="install.html">Install</a>
        <a href="backups.html">Backups</a>
        <a href="troubleshooting.html">Troubleshooting</a>
      </div>
      <div>For the people who host and manage CutNine. Not for public use.</div>
    </div>
  </footer>"""
    return f"""<footer class="footer">
    <div class="footer-inner">
      <a href="../index.html" class="brand-lockup" aria-label="CutNine home">
        {logo_img(site.profile.assets, "dark", 48, tagline=True)}
      </a>
      <div class="footer-links">
        <a href="index.html">Help Center</a>
        <a href="first-sign-in.html">Sign in</a>
        <a href="setup-checklist.html">Setup checklist</a>
        <a href="videos.html">Videos</a>
        <a href="troubleshooting.html">Troubleshooting</a>
      </div>
      <div>&copy; 2026 CutNine Sports Inc.</div>
    </div>
  </footer>"""


def search_form(extra: str = "", form_id: str = "") -> str:
    ident = f' id="{form_id}"' if form_id else ""
    return (
        f'<form class="g-search" role="search" action="search.html" method="get"{ident}>'
        f'<input type="search" name="q" placeholder="Search the guide" '
        f'aria-label="Search the guide" autocomplete="off"{extra}>'
        f'<button type="submit">Search</button><div class="g-suggest" hidden></div></form>'
    )


def head_html(site: Site, title: str, description: str) -> str:
    robots = '\n<meta name="robots" content="noindex, nofollow">' if site.profile.key == "admin" else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<meta name="theme-color" content="#11182A">{robots}
<link rel="icon" type="image/svg+xml" href="{site.profile.assets}brand/cutnine-mark-light.svg">
<link rel="icon" type="image/svg+xml" href="{site.profile.assets}brand/cutnine-mark-dark.svg" media="(prefers-color-scheme: dark)">
<link rel="icon" type="image/png" href="{site.profile.assets}brand/cutnine-mark-light-512.png">
<link rel="stylesheet" href="{site.profile.assets}guide.css">
</head>"""


def scripts_html(site: Site) -> str:
    a = site.profile.assets
    return f'<script src="{a}search-index.js"></script>\n<script src="{a}guide.js"></script>'


def sidebar_html(site: Site, current: str | None) -> str:
    out = ['<nav class="g-side" aria-label="Guide sections">',
           '<button type="button" class="g-side-toggle" aria-expanded="false" aria-controls="g-side-list">Browse the guide</button>',
           '<div class="g-side-list" id="g-side-list">']
    for cat in site.cfg["categories"]:
        arts = [a for a in site.ordered if a["category"] == cat["id"]]
        if not arts:
            continue
        out.append(f"<h2>{e(cat['title'])}</h2><ul>")
        for a in arts:
            cur = ' aria-current="page"' if a["slug"] == current else ""
            out.append(f'<li><a href="{a["slug"]}.html"{cur}>{e(a["title"])}</a></li>')
        out.append("</ul>")
    out.append('</div></nav>')
    return "\n".join(out)


def level_chip(level: str) -> str:
    return f'<span class="chip {level.lower()}">{level}</span>'


# ----------------------------------------------------------------- pages


def article_page(site: Site, art: dict) -> str:
    body, toc = render_body(site, art, site.profile.assets)
    cat = site.categories[art["category"]]
    idx = site.ordered.index(art)
    prev_a = site.ordered[idx - 1] if idx > 0 else None
    next_a = site.ordered[idx + 1] if idx + 1 < len(site.ordered) else None
    related = [r.strip() for r in art.get("related", "").split(",") if r.strip()]

    toc_html = ""
    if len(toc) >= 2:
        items = "".join(f'<li><a href="#{i}">{e(t)}</a></li>' for i, t in toc)
        toc_html = f'<aside class="g-toc" aria-label="On this page"><h2>On this page</h2><ul>{items}</ul></aside>'
    else:
        toc_html = '<aside class="g-toc" aria-hidden="true"></aside>'

    pager = ""
    if prev_a or next_a:
        pager = '<nav class="pager" aria-label="More guides">'
        if prev_a:
            pager += f'<a class="prev" href="{prev_a["slug"]}.html"><span class="dir">Previous</span><span class="ttl">{e(prev_a["title"])}</span></a>'
        if next_a:
            pager += f'<a class="next" href="{next_a["slug"]}.html"><span class="dir">Next</span><span class="ttl">{e(next_a["title"])}</span></a>'
        pager += "</nav>"

    rel = ""
    if related:
        items = "".join(f'<li><a href="{r}.html">{e(site.articles[r]["title"])}</a></li>' for r in related)
        rel = f'<section class="related" aria-labelledby="rel-h"><h2 id="rel-h">Related guides</h2><ul>{items}</ul></section>'

    help_box = (
        f'<p class="g-foot-help"><strong>Something here doesn\'t match your screen?</strong> '
        f'{site.cfg["foot_help"]} <a href="troubleshooting.html">Troubleshooting</a>.</p>'
    )

    return f"""{head_html(site, art["title"] + " | CutNine " + site.profile.label, art["summary"])}
<body>
  <a class="skip" href="#main">Skip to the guide</a>
  {header_html(site)}
  <div class="g-band"><div class="g-band-inner">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">{site.profile.label}</a><span class="sep" aria-hidden="true">/</span><span>{e(cat["title"])}</span></nav>
    {search_form()}
  </div></div>
  <div class="g-shell">
    {sidebar_html(site, art["slug"])}
    <main id="main" class="g-main">
      <article>
        <h1>{e(art["title"])}</h1>
        <p class="g-lede">{e(art["summary"])}</p>
        <div class="g-meta">{level_chip(art["level"])}<span>{e(art["minutes"])} min read</span><span aria-hidden="true">&middot;</span><span>Reviewed {e(site.cfg["reviewed"])}</span></div>
        <div class="prose">
{body}
        </div>
      </article>
      {rel}
      {pager}
      {help_box}
    </main>
    {toc_html}
  </div>
  {footer_html(site)}
  {scripts_html(site)}
</body>
</html>
"""


def home_page(site: Site) -> str:
    cfg = site.cfg
    pop = "".join(
        f'<a href="{s}.html">{e(site.articles[s]["title"] if not label else label)}</a>'
        for s, label in ((p[0], p[1]) if isinstance(p, list) else (p, "") for p in cfg["popular"])
    )
    stages = []
    for st in cfg["stages"]:
        links = "".join(
            f'<li><a href="{s}.html">{e(site.articles[s]["title"])}</a>'
            f'<span class="lv">{e(site.articles[s]["level"])} &middot; {e(site.articles[s]["minutes"])} min</span></li>'
            for s in st["articles"]
        )
        stages.append(
            f'<li><div><h3>{e(st["title"])}</h3><p class="blurb">{e(st["blurb"])}</p>'
            f'<a class="go" href="{st["articles"][0]}.html">{e(st["cta"])} &rarr;</a></div><ul>{links}</ul></li>'
        )
    feat = site.need_video(cfg["featured_video"], "featured")
    others = [v for v in site.video_order if v["slug"] != feat["slug"]][:5]
    vlist = "".join(
        f'<li><a href="videos.html#{v["slug"]}"><img src="{site.profile.assets}video/{v["slug"]}.jpg" alt="" width="224" height="126" loading="lazy">'
        f'<span><span class="t">{e(v["title"])}</span><br><span class="d">{e(v["length"])}</span></span></a></li>'
        for v in others
    )
    cols = []
    for cat in cfg["categories"]:
        arts = [a for a in site.ordered if a["category"] == cat["id"]]
        if arts:
            items = "".join(f'<li><a href="{a["slug"]}.html">{e(a["title"])}</a></li>' for a in arts)
            cols.append(f'<section><h3>{e(cat["title"])}</h3><ul>{items}</ul></section>')
    total = len(site.articles)
    stuck_links = "".join(
        f'<li><a href="{slug}.html">{e(title)}</a><span>{e(blurb)}</span></li>' for slug, title, blurb in cfg["stuck"]["links"]
    )
    return f"""{head_html(site, "CutNine " + site.profile.label + ": guides and video walkthroughs", cfg["home_description"])}
<body>
  <a class="skip" href="#main">Skip to the guide</a>
  {header_html(site)}
  <main id="main">
    <section class="gh-hero">
      <div class="gh-hero-inner">
        <h1>CutNine {site.profile.label}</h1>
        <p class="lede">{e(cfg["hero_lede"])}</p>
        {search_form()}
        <p class="gh-popular"><span>Popular:</span>{pop}</p>
      </div>
    </section>

    <section class="gh-section" aria-labelledby="journey-h">
      <div class="gh-wrap">
        <div class="gh-head"><h2 id="journey-h">Start where you are</h2><p>{e(cfg["journey_lede"])}</p></div>
        <ol class="journey">{"".join(stages)}</ol>
      </div>
    </section>

    <section class="gh-section alt" aria-labelledby="watch-h">
      <div class="gh-wrap">
        <div class="gh-head"><h2 id="watch-h">Watch it done</h2><p>{e(cfg["watch_lede"])}</p></div>
        <div class="vid-feature">
          <div>{video_html(site, feat["slug"], site.profile.assets)}</div>
          <div><ul class="vid-list">{vlist}</ul><p style="margin-top:1rem"><a class="btn-outline" href="videos.html">All video walkthroughs</a></p></div>
        </div>
      </div>
    </section>

    <section class="gh-section" aria-labelledby="all-h">
      <div class="gh-wrap">
        <div class="gh-head"><h2 id="all-h">All {total} guides</h2><p>Every guide, grouped by what you are trying to do.</p></div>
        <div class="all-cols">{"".join(cols)}</div>
      </div>
    </section>

    <section class="stuck" aria-labelledby="stuck-h">
      <div class="gh-wrap">
        <div>
          <h2 id="stuck-h">{e(cfg["stuck"]["title"])}</h2>
          <p>{e(cfg["stuck"]["text"])}</p>
        </div>
        <ul>{stuck_links}</ul>
      </div>
    </section>
  </main>
  {footer_html(site)}
  {scripts_html(site)}
</body>
</html>
"""


def videos_page(site: Site) -> str:
    cards = []
    for v in site.video_order:
        art = site.articles.get(v.get("article", ""))
        more = f'<p style="margin-top:.4rem"><a href="{art["slug"]}.html">Read the full guide: {e(art["title"])}</a></p>' if art else ""
        cards.append(f'<div id="{v["slug"]}">{video_html(site, v["slug"], site.profile.assets)}{more}</div>')
    return f"""{head_html(site, "Video walkthroughs | CutNine " + site.profile.label, "Short captioned screen recordings of the most common CutNine jobs.")}
<body>
  <a class="skip" href="#main">Skip to the guide</a>
  {header_html(site)}
  <div class="g-band"><div class="g-band-inner">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">{site.profile.label}</a><span class="sep" aria-hidden="true">/</span><span>Video walkthroughs</span></nav>
    {search_form()}
  </div></div>
  <div class="g-shell" style="grid-template-columns:260px minmax(0,1fr)">
    {sidebar_html(site, None)}
    <main id="main" class="g-main" style="max-width:none">
      <h1>Video walkthroughs</h1>
      <p class="g-lede">{e(site.cfg["watch_lede"])} They use made-up players and a made-up club.</p>
      <div class="vid-grid" style="margin-top:2rem;grid-template-columns:repeat(auto-fill,minmax(340px,1fr))">{"".join(cards)}</div>
    </main>
  </div>
  {footer_html(site)}
  {scripts_html(site)}
</body>
</html>
"""


def search_page(site: Site) -> str:
    return f"""{head_html(site, "Search | CutNine " + site.profile.label, "Search every CutNine guide.")}
<body>
  <a class="skip" href="#main">Skip to the results</a>
  {header_html(site)}
  <div class="g-band"><div class="g-band-inner">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">{site.profile.label}</a><span class="sep" aria-hidden="true">/</span><span>Search</span></nav>
    {search_form(form_id="sr-form")}
  </div></div>
  <div class="g-shell" style="grid-template-columns:260px minmax(0,1fr)">
    {sidebar_html(site, None)}
    <main id="main" class="g-main">
      <h1>Search results</h1>
      <p class="g-lede" id="sr-count" aria-live="polite">Searching&hellip;</p>
      <ul class="sr-list" id="sr"></ul>
      <noscript><p>Search needs JavaScript. You can <a href="index.html">browse every guide</a> from the Help Center home page instead.</p></noscript>
    </main>
  </div>
  {footer_html(site)}
  {scripts_html(site)}
</body>
</html>
"""


def search_index(site: Site) -> str:
    docs = []
    for art in site.ordered:
        body, toc = render_body(site, art, site.profile.assets)
        docs.append(
            {
                "url": f"{art['slug']}.html",
                "title": art["title"],
                "category": site.categories[art["category"]]["title"],
                "summary": art["summary"],
                "keywords": art.get("keywords", ""),
                "headings": [t for _, t in toc],
                "text": plain_text(body)[:7000],
            }
        )
    payload = json.dumps(docs, ensure_ascii=False, separators=(",", ":"))
    return f"window.GUIDE_INDEX={payload};\n"


# ------------------------------------------------------------------ build


def build(out: Path, profile: Profile = PUBLIC) -> list[str]:
    """Write one guide into `out` (a copy of the profile's root folder). Returns the files written."""
    site = Site(profile)
    pages_dir = out / profile.pages if profile.pages else out
    if profile.pages:
        shutil.rmtree(pages_dir, ignore_errors=True)
    else:
        for old in pages_dir.glob("*.html"):
            old.unlink()
    pages_dir.mkdir(parents=True, exist_ok=True)
    (out / "assets").mkdir(parents=True, exist_ok=True)
    pages = {"index.html": home_page(site), "videos.html": videos_page(site), "search.html": search_page(site)}
    for art in site.ordered:
        pages[f"{art['slug']}.html"] = article_page(site, art)
    prefix = f"{profile.pages}/" if profile.pages else ""
    for name, content in pages.items():
        (pages_dir / name).write_text(content, encoding="utf-8")
    (out / "assets" / "search-index.js").write_text(search_index(site), encoding="utf-8")
    files = [f"{prefix}{n}" for n in pages] + ["assets/search-index.js"]
    if profile.copies_shared_assets:
        for name in ("guide.css", "guide.js"):
            shutil.copyfile(WEBSITE / "assets" / name, out / "assets" / name)
            files.append(f"assets/{name}")
        for logo in sorted(p for p in (WEBSITE / "assets" / "brand").iterdir() if p.suffix in (".png", ".svg")):
            (out / "assets" / "brand").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(logo, out / "assets" / "brand" / logo.name)
            files.append(f"assets/brand/{logo.name}")
    return sorted(files)


def check(profile: Profile) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_out = Path(tmp)
        files = build(tmp_out, profile)
        stale = []
        for rel in files:
            built, current = tmp_out / rel, profile.root / rel
            if not current.exists() or current.read_bytes() != built.read_bytes():
                stale.append(rel)
        folder = profile.root / profile.pages if profile.pages else profile.root
        prefix = f"{profile.pages}/" if profile.pages else ""
        live = {f"{prefix}{p.name}" for p in folder.glob("*.html")}
        stale += sorted(live - set(files))
    if stale:
        print(f"The {profile.label} is out of date. Run: python3 tools/build_guide.py")
        for rel in stale:
            print("  ", rel)
        return 1
    print(f"{profile.label} is up to date ({len(files)} files).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail if the committed output is out of date")
    parser.add_argument("--only", choices=sorted(PROFILES), help="build just one of the guides")
    args = parser.parse_args()
    chosen = [PROFILES[args.only]] if args.only else list(PROFILES.values())
    status = 0
    try:
        for profile in chosen:
            if args.check:
                status |= check(profile)
            else:
                files = build(profile.root, profile)
                print(f"Wrote {len(files)} files for the {profile.label} under {profile.root.relative_to(ROOT)}/")
    except BuildError as err:
        print(f"Build failed: {err}", file=sys.stderr)
        return 2
    return status


if __name__ == "__main__":
    sys.exit(main())
