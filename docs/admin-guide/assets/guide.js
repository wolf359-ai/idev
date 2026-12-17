(function () {
  "use strict";
  document.documentElement.classList.add("js");

  var INDEX = window.GUIDE_INDEX || [];

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function tokens(q) {
    return q.toLowerCase().split(/[^a-z0-9']+/).filter(function (t) { return t.length > 1; });
  }

  function count(hay, tok) {
    var n = 0;
    var i = hay.indexOf(tok);
    while (i !== -1 && n < 5) { n++; i = hay.indexOf(tok, i + tok.length); }
    return n;
  }

  function search(q) {
    var toks = tokens(q);
    if (!toks.length) return [];
    var out = [];
    INDEX.forEach(function (doc) {
      var title = doc.title.toLowerCase();
      var heads = doc.headings.join(" ").toLowerCase();
      var sum = doc.summary.toLowerCase();
      var body = doc.text.toLowerCase();
      var keys = (doc.keywords || "").toLowerCase();
      var score = 0;
      for (var i = 0; i < toks.length; i++) {
        var t = toks[i];
        var s = 0;
        if (title.indexOf(t) !== -1) s += 12 + (title.indexOf(t) === 0 ? 3 : 0);
        if (keys.indexOf(t) !== -1) s += 8;
        if (heads.indexOf(t) !== -1) s += 6;
        if (sum.indexOf(t) !== -1) s += 4;
        s += count(body, t);
        if (!s) return;
        score += s;
      }
      out.push({ doc: doc, score: score });
    });
    out.sort(function (a, b) { return b.score - a.score; });
    return out.map(function (r) { return r.doc; });
  }

  function snippet(doc, toks) {
    var text = doc.text;
    var low = text.toLowerCase();
    var at = -1;
    for (var i = 0; i < toks.length && at < 0; i++) at = low.indexOf(toks[i]);
    if (at < 0) return esc(doc.summary);
    var from = Math.max(0, at - 70);
    var piece = text.slice(from, from + 200);
    var html = esc((from ? "\u2026" : "") + piece + "\u2026");
    toks.forEach(function (t) {
      html = html.replace(new RegExp("(" + t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig"), "<mark>$1</mark>");
    });
    return html;
  }

  function wireSearch(form) {
    var input = form.querySelector('input[type="search"]');
    var box = form.querySelector(".g-suggest");
    if (!input || !box) return;
    var active = -1;

    function render() {
      var q = input.value.trim();
      if (q.length < 2) { box.hidden = true; return; }
      var hits = search(q).slice(0, 6);
      active = -1;
      if (!hits.length) {
        box.innerHTML = '<div class="none">No guides match \u201c' + esc(q) + '\u201d. Try fewer words.</div>';
      } else {
        box.innerHTML = hits.map(function (d) {
          return '<a href="' + d.url + '"><span class="t">' + esc(d.title) + '</span><span class="c">' + esc(d.category) + "</span></a>";
        }).join("");
      }
      box.hidden = false;
    }

    input.addEventListener("input", render);
    input.addEventListener("focus", render);
    input.addEventListener("keydown", function (e) {
      var links = box.querySelectorAll("a");
      if (e.key === "Escape") { box.hidden = true; return; }
      if (!links.length || box.hidden) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        active = (active + (e.key === "ArrowDown" ? 1 : -1) + links.length) % links.length;
        links.forEach(function (l, i) { l.classList.toggle("on", i === active); });
      } else if (e.key === "Enter" && active >= 0) {
        e.preventDefault();
        window.location.href = links[active].href;
      }
    });
    document.addEventListener("click", function (e) { if (!form.contains(e.target)) box.hidden = true; });
  }

  document.querySelectorAll("form.g-search").forEach(wireSearch);

  var results = document.getElementById("sr");
  if (results) {
    var q = new URLSearchParams(window.location.search).get("q") || "";
    var field = document.querySelector("#sr-form input[type=search]");
    if (field) field.value = q;
    var toks = tokens(q);
    var hits = search(q);
    var head = document.getElementById("sr-count");
    if (!q.trim()) {
      head.textContent = "Type a few words above to search every guide.";
    } else if (!hits.length) {
      head.textContent = "No guides match \u201c" + q + "\u201d. Try fewer or different words, or browse the full list on the Help Center home page.";
    } else {
      head.textContent = hits.length + (hits.length === 1 ? " guide matches \u201c" : " guides match \u201c") + q + "\u201d";
      results.innerHTML = hits.map(function (d) {
        return '<li><a class="t" href="' + d.url + '">' + esc(d.title) + '</a><div class="c">' + esc(d.category) + "</div><p>" + snippet(d, toks) + "</p></li>";
      }).join("");
    }
  }

  var side = document.querySelector(".g-side");
  var toggle = side && side.querySelector(".g-side-toggle");
  if (toggle) {
    toggle.addEventListener("click", function () {
      var open = side.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    });
  }

  var toc = document.querySelectorAll(".g-toc a");
  if (toc.length && "IntersectionObserver" in window) {
    var map = {};
    toc.forEach(function (a) { map[a.getAttribute("href").slice(1)] = a; });
    var heads = Array.prototype.slice.call(document.querySelectorAll(".prose h2[id]"));
    var seen = {};
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { seen[en.target.id] = en.isIntersecting; });
      var current = null;
      heads.forEach(function (h) { if (seen[h.id] && !current) current = h.id; });
      if (!current) {
        heads.forEach(function (h) { if (h.getBoundingClientRect().top < 120) current = h.id; });
      }
      toc.forEach(function (a) { a.classList.remove("on"); });
      if (current && map[current]) map[current].classList.add("on");
    }, { rootMargin: "-80px 0px -65% 0px" });
    heads.forEach(function (h) { io.observe(h); });
  }

  var list = document.getElementById("setup-checklist");
  if (list) {
    var key = "cutnine-guide-checklist";
    var saved = {};
    try { saved = JSON.parse(localStorage.getItem(key) || "{}"); } catch (e) { saved = {}; }
    var boxes = list.querySelectorAll("input[type=checkbox]");
    var label = document.getElementById("ck-progress");
    var update = function () {
      var done = 0;
      boxes.forEach(function (b) { if (b.checked) done++; });
      if (label) label.textContent = done + " of " + boxes.length + " done";
    };
    boxes.forEach(function (b) {
      b.checked = !!saved[b.id];
      b.addEventListener("change", function () {
        saved[b.id] = b.checked;
        try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) { /* private mode */ }
        update();
      });
    });
    update();
  }
})();
