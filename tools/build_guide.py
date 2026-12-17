#!/usr/bin/env python3
"""Build the CutNine Help Center (website/guide) from the fragments in guide_src.

    python3 tools/build_guide.py            write website/guide and the search index
    python3 tools/build_guide.py --check    exit 1 if the committed output is out of date

Each article is guide_src/articles/<slug>.html: a small front matter block
(title, category, order, level, minutes, summary, keywords, related) followed by
the article body. In a body, these tokens are replaced:

    {{shot:name|Alt text|Caption}}   a screenshot from website/assets/shots/name.webp
    {{video:slug}}                   a walkthrough from guide_src/videos/slug.json
    {{a:slug}} / {{a:slug|text}}     a link to another article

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
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "guide_src"
WEBSITE = ROOT / "website"
ASSETS = WEBSITE / "assets"
SHOTS = ASSETS / "shots"
VIDEOS = ASSETS / "video"

BRAND_DEFS = """<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id="cutnineGrad" x1="18%" y1="88%" x2="88%" y2="22%">
        <stop offset="0%" stop-color="#FC3D44"/>
        <stop offset="52%" stop-color="#FB8B22"/>
        <stop offset="100%" stop-color="#FFD321"/>
      </linearGradient>
    </defs>
  </svg>"""

EMBLEM = """<svg width="{size}" height="{size}" viewBox="0 0 100 100" fill="none" aria-hidden="true">
          <path d="M53 16 L47 10 Q43 6 39 10 L10 39 Q6 43 10 47 L39 76 Q43 80 47 76 L51 72" stroke="{ink}" stroke-width="11.5" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M62 39 L47 54 Q43 58 39 54 L33 48 Q29 44 33 40 L48 25 Q52 21 56 25 L82 51 Q86 55 82 59 L47 94" stroke="url(#cutnineGrad)" stroke-width="11.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>"""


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
    def __init__(self) -> None:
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


def shot_html(name: str, alt: str, caption: str, prefix: str) -> str:
    path = SHOTS / f"{name}.webp"
    if not path.exists():
        raise BuildError(f"missing screenshot website/assets/shots/{name}.webp")
    w, h = image_size(path)
    src = f"{prefix}assets/shots/{name}.webp"
    cap = f"<figcaption>{e(caption)}</figcaption>" if caption else ""
    return (
        f'<figure class="shot"><a href="{src}" aria-label="Open the full-size screenshot: {e(alt)}">'
        f'<img src="{src}" width="{w}" height="{h}" loading="lazy" alt="{e(alt)}"></a>{cap}</figure>'
    )


def video_html(site: Site, slug: str, prefix: str, with_title: bool = True) -> str:
    v = site.need_video(slug, "video")
    mp4, poster = VIDEOS / f"{slug}.mp4", VIDEOS / f"{slug}.jpg"
    if not mp4.exists() or not poster.exists():
        raise BuildError(f"missing video files for '{slug}' in website/assets/video")
    steps = "".join(
        f'<li><span class="time">{e(s["t"])}</span>{e(s["text"])}</li>' for s in v["steps"]
    )
    title = f'<span class="vid-title">{e(v["title"])} <span class="chip">{e(v["length"])}</span></span>' if with_title else ""
    return (
        f'<figure class="vid">{title}'
        f'<video controls preload="metadata" playsinline poster="{prefix}assets/video/{slug}.jpg" '
        f'width="1280" height="720" aria-label="{e(v["title"])}">'
        f'<source src="{prefix}assets/video/{slug}.mp4" type="video/mp4">'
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
        return shot_html(name, alt, cap, prefix)

    def vid(m: re.Match) -> str:
        return video_html(site, m.group(1).strip(), prefix)

    def link(m: re.Match) -> str:
        parts = [p.strip() for p in m.group(1).split("|")]
        target = site.need(parts[0], f"{art['slug']} link")
        text = parts[1] if len(parts) > 1 else target["title"]
        return f'<a href="{parts[0]}.html">{text}</a>'

    body = re.sub(r"\{\{shot:([^}]*)\}\}", shot, body)
    body = re.sub(r"\{\{video:([^}]*)\}\}", vid, body)
    body = re.sub(r"\{\{a:([^}]*)\}\}", link, body)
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


def header_html() -> str:
    links = "\n        ".join(f'<a href="{href}">{text}</a>' for text, href in NAV_LINKS)
    return f"""<header class="navbar">
    <div class="nav-inner">
      <a href="../index.html" class="brand-lockup" aria-label="CutNine home">
        {EMBLEM.format(size=42, ink="#11182A")}
        <div class="brand-text-wrap">
          <span class="brand-name">CUTNINE</span>
          <span class="brand-sub">TEAM MANAGEMENT &amp; PLAYER ANALYTICS</span>
        </div>
      </a>
      <nav class="nav-links" aria-label="Site">
        {links}
        <a href="index.html" aria-current="page">Help Center</a>
      </nav>
      <div class="nav-actions">
        <a class="btn-ghost" href="../index.html#login">Log In</a>
        <a class="btn-primary" href="../index.html#signup">Start Free</a>
      </div>
    </div>
  </header>"""


def footer_html(site: Site) -> str:
    return f"""<footer class="footer">
    <div class="footer-inner">
      <a href="../index.html" class="brand-lockup" aria-label="CutNine home">
        {EMBLEM.format(size=32, ink="#FFFFFF")}
        <span style="color:#FFFFFF;font-weight:900;letter-spacing:0.05em;">CUTNINE</span>
      </a>
      <div class="footer-links">
        <a href="index.html">Help Center</a>
        <a href="install.html">Install</a>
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


def head_html(title: str, description: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<meta name="theme-color" content="#11182A">
<link rel="stylesheet" href="../assets/guide.css">
</head>"""


def scripts_html() -> str:
    return (
        '<script src="../assets/search-index.js"></script>\n'
        '<script src="../assets/guide.js"></script>'
    )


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
    body, toc = render_body(site, art, "../")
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
        '<p class="g-foot-help"><strong>Something here doesn\'t match your screen?</strong> '
        'CutNine updates itself each time it starts, so a button may have moved. Check the version under '
        'Site Admin &rarr; Support, then see <a href="troubleshooting.html">Troubleshooting</a>.</p>'
    )

    return f"""{head_html(art["title"] + " | CutNine Help Center", art["summary"])}
<body>
  {BRAND_DEFS}
  <a class="skip" href="#main">Skip to the guide</a>
  {header_html()}
  <div class="g-band"><div class="g-band-inner">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Help Center</a><span class="sep" aria-hidden="true">/</span><span>{e(cat["title"])}</span></nav>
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
  {scripts_html()}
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
        f'<li><a href="videos.html#{v["slug"]}"><img src="../assets/video/{v["slug"]}.jpg" alt="" width="224" height="126" loading="lazy">'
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
    return f"""{head_html("CutNine Help Center: guides and video walkthroughs", cfg["home_description"])}
<body>
  {BRAND_DEFS}
  <a class="skip" href="#main">Skip to the guide</a>
  {header_html()}
  <main id="main">
    <section class="gh-hero">
      <div class="gh-hero-inner">
        <h1>CutNine Help Center</h1>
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
        <div class="gh-head"><h2 id="watch-h">Watch it done</h2><p>Short screen recordings of the jobs people ask about most. Each one is captioned, so you can watch with the sound off.</p></div>
        <div class="vid-feature">
          <div>{video_html(site, feat["slug"], "../")}</div>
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
          <h2 id="stuck-h">Can&rsquo;t find it?</h2>
          <p>Search above first. If a guide doesn&rsquo;t match what you see, the version number and the health checks in Site Admin &rarr; Support usually explain why.</p>
        </div>
        <ul>
          <li><a href="troubleshooting.html">Troubleshooting and common questions</a><span>Sign-in, email, phone and install problems, with the fix for each.</span></li>
          <li><a href="updates-support.html">Get help from the person who supports your install</a><span>How to download the support bundle. It leaves out player names, notes, ratings and contact details.</span></li>
          <li><a href="setup-checklist.html">Work through the first-week checklist</a><span>Ticks are saved in your browser, so you can come back to it.</span></li>
        </ul>
      </div>
    </section>
  </main>
  {footer_html(site)}
  {scripts_html()}
</body>
</html>
"""


def videos_page(site: Site) -> str:
    cards = []
    for v in site.video_order:
        art = site.articles.get(v.get("article", ""))
        more = f'<p style="margin-top:.4rem"><a href="{art["slug"]}.html">Read the full guide: {e(art["title"])}</a></p>' if art else ""
        cards.append(f'<div id="{v["slug"]}">{video_html(site, v["slug"], "../")}{more}</div>')
    return f"""{head_html("Video walkthroughs | CutNine Help Center", "Short captioned screen recordings of the most common CutNine jobs.")}
<body>
  {BRAND_DEFS}
  <a class="skip" href="#main">Skip to the guide</a>
  {header_html()}
  <div class="g-band"><div class="g-band-inner">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Help Center</a><span class="sep" aria-hidden="true">/</span><span>Video walkthroughs</span></nav>
    {search_form()}
  </div></div>
  <div class="g-shell" style="grid-template-columns:260px minmax(0,1fr)">
    {sidebar_html(site, None)}
    <main id="main" class="g-main" style="max-width:none">
      <h1>Video walkthroughs</h1>
      <p class="g-lede">Short screen recordings of the jobs people ask about most. They use made-up players and a made-up club, and each step is captioned on screen.</p>
      <div class="vid-grid" style="margin-top:2rem;grid-template-columns:repeat(auto-fill,minmax(340px,1fr))">{"".join(cards)}</div>
    </main>
  </div>
  {footer_html(site)}
  {scripts_html()}
</body>
</html>
"""


def search_page(site: Site) -> str:
    return f"""{head_html("Search | CutNine Help Center", "Search every CutNine guide.")}
<body>
  {BRAND_DEFS}
  <a class="skip" href="#main">Skip to the results</a>
  {header_html()}
  <div class="g-band"><div class="g-band-inner">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Help Center</a><span class="sep" aria-hidden="true">/</span><span>Search</span></nav>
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
  {scripts_html()}
</body>
</html>
"""


def search_index(site: Site) -> str:
    docs = []
    for art in site.ordered:
        body, toc = render_body(site, art, "../")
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


def build(out: Path) -> list[str]:
    """Write the guide into `out` (a website folder). Returns the files written."""
    site = Site()
    guide = out / "guide"
    shutil.rmtree(guide, ignore_errors=True)
    guide.mkdir(parents=True)
    (out / "assets").mkdir(parents=True, exist_ok=True)
    pages = {"index.html": home_page(site), "videos.html": videos_page(site), "search.html": search_page(site)}
    for art in site.ordered:
        pages[f"{art['slug']}.html"] = article_page(site, art)
    for name, content in pages.items():
        (guide / name).write_text(content, encoding="utf-8")
    (out / "assets" / "search-index.js").write_text(search_index(site), encoding="utf-8")
    return sorted([f"guide/{n}" for n in pages] + ["assets/search-index.js"])


def check() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_out = Path(tmp)
        files = build(tmp_out)
        stale = []
        for rel in files:
            built, current = tmp_out / rel, WEBSITE / rel
            if not current.exists() or current.read_bytes() != built.read_bytes():
                stale.append(rel)
        live = {p.relative_to(WEBSITE).as_posix() for p in (WEBSITE / "guide").glob("*.html")}
        stale += sorted(live - set(files))
    if stale:
        print("The Help Center is out of date. Run: python3 tools/build_guide.py")
        for rel in stale:
            print("  ", rel)
        return 1
    print(f"Help Center is up to date ({len(files)} files).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail if website/guide is out of date")
    args = parser.parse_args()
    try:
        if args.check:
            return check()
        files = build(WEBSITE)
    except BuildError as err:
        print(f"Build failed: {err}", file=sys.stderr)
        return 2
    print(f"Wrote {len(files)} files under website/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
