/* The sign-in page's look, shared by the app and by the live preview in
   Theme Studio. It turns the saved settings into CSS variables and
   data attributes on the sign-in element, and runs the drifting embers.
   The defaults here match LOGIN_DEFAULTS in app.py and the rules in style.css. */
(function (root) {
  "use strict";

  const DEFAULTS = {
    bg: "#080504",
    panel: "#120b09",
    text: "#fff4ea",
    start: "#fdcb0e",
    mid: "#f7931e",
    end: "#ef4d3c",
    embers: "normal",
    logo_anim: "ignite",
    panel_anim: "rise",
    trace: "on",
    flash: "on",
    glow: "normal",
    pattern: "on",
    edge: "on",
    corners: "cut",
    font: "chakra",
    logo_size: "normal",
    title: "Welcome back",
    sub: "Sign in to continue.",
    layout: "split",
    link: "Request access",
    light_bg: "",
    light_panel: "",
    light_text: "",
    light_start: "",
    light_mid: "",
    light_end: "",
  };
  const COLORS = ["bg", "panel", "text", "start", "mid", "end"];
  const ATTRS = {
    scheme: "scheme",
    layout: "layout",
    embers: "embers",
    logo_anim: "logo",
    panel_anim: "panel",
    trace: "trace",
    edge: "edge",
    corners: "corners",
    font: "font",
  };
  const VARS = [
    "--lp-bg", "--lp-panel", "--lp-field", "--lp-field-focus", "--lp-line", "--lp-text", "--lp-muted",
    "--lp-placeholder", "--lp-err", "--lp-scheme", "--lp-yellow", "--lp-amber", "--lp-red", "--lp-brand",
    "--lp-edge", "--lp-edge-v", "--lp-trace", "--lp-glow", "--lp-glow2", "--lp-hot", "--lp-shade",
    "--lp-lines", "--lp-ink", "--lp-made", "--lp-flash-core", "--lp-glowk", "--lp-patk", "--lp-logo-k",
  ];
  const GLOW_K = { off: "0", strong: "1.7" };
  const LOGO_K = { small: "0.75", large: "1.3" };
  const EMBER_K = { calm: 0.5, normal: 1, lively: 1.8 };
  const DEFAULT_EMBER_COLORS = ["253,203,14", "247,147,30", "239,77,60"];

  function hexRgb(hex) {
    const m = /^#([0-9a-f]{6})$/i.exec(String(hex || ""));
    if (!m) return null;
    const n = parseInt(m[1], 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  function rgbHex(rgb) {
    return `#${rgb.map((c) => Math.max(0, Math.min(255, Math.round(c))).toString(16).padStart(2, "0")).join("")}`;
  }

  function mix(a, b, t) {
    const x = hexRgb(a);
    const y = hexRgb(b);
    if (!x || !y) return a;
    return rgbHex(x.map((c, i) => c + (y[i] - c) * t));
  }

  function luminance(hex) {
    const rgb = hexRgb(hex);
    if (!rgb) return 0;
    const [r, g, b] = rgb.map((c) => {
      const v = c / 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  function contrast(a, b) {
    const la = luminance(a);
    const lb = luminance(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  }

  function triple(hex) {
    return (hexRgb(hex) || [0, 0, 0]).join(",");
  }

  // In light mode each color is the light one when it's set, else the dark one.
  function resolve(login, mode) {
    const view = { ...DEFAULTS };
    Object.keys(DEFAULTS).forEach((key) => {
      if (login && login[key] !== undefined && login[key] !== null && login[key] !== "") view[key] = login[key];
    });
    if (mode === "light") COLORS.forEach((key) => { if (view[`light_${key}`]) view[key] = view[`light_${key}`]; });
    return view;
  }

  function hasLight(login) {
    return COLORS.some((key) => Boolean(login && login[`light_${key}`]));
  }

  function isCustomColor(view, key) {
    return view[key].toLowerCase() !== DEFAULTS[key];
  }

  // Only what differs from the defaults is set, so an untouched page keeps
  // the exact look the stylesheet gives it.
  function tokens(login, mode) {
    const view = resolve(login, mode);
    const vars = {};
    const attrs = {};
    Object.entries(ATTRS).forEach(([key, attr]) => {
      if (view[key] !== DEFAULTS[key]) attrs[attr] = view[key];
    });

    if (isCustomColor(view, "bg")) vars["--lp-bg"] = view.bg;

    if (isCustomColor(view, "panel") || isCustomColor(view, "text")) {
      const panel = view.panel;
      const text = view.text;
      const darkPanel = luminance(panel) < 0.4;
      const field = darkPanel ? mix(panel, "#000000", 0.4) : mix(panel, "#000000", 0.05);
      vars["--lp-panel"] = panel;
      vars["--lp-text"] = text;
      vars["--lp-field"] = field;
      vars["--lp-field-focus"] = darkPanel ? mix(field, "#ffffff", 0.05) : mix(panel, "#ffffff", 0.6);
      vars["--lp-line"] = mix(panel, text, 0.22);
      vars["--lp-muted"] = mix(text, panel, 0.12);
      vars["--lp-placeholder"] = mix(text, panel, 0.42);
      vars["--lp-err"] = darkPanel ? "#ff8a6b" : "#c2351f";
      vars["--lp-scheme"] = darkPanel ? "dark" : "light";
      vars["--lp-made"] = text;
      if (!darkPanel) attrs.scheme = "light";
    }

    if (["start", "mid", "end"].some((key) => isCustomColor(view, key))) {
      const { start, mid, end } = view;
      const deep = mix(end, "#000000", 0.25);
      const average = (luminance(start) + luminance(mid) + luminance(end)) / 3;
      vars["--lp-yellow"] = start;
      vars["--lp-amber"] = mid;
      vars["--lp-red"] = end;
      vars["--lp-brand"] = `linear-gradient(100deg, ${start} 0%, ${mid} 45%, ${end} 100%)`;
      vars["--lp-edge"] = `linear-gradient(90deg, ${start}, ${mid} 38%, ${end} 75%, ${deep})`;
      vars["--lp-edge-v"] = `linear-gradient(180deg, ${start}, ${mid} 40%, ${end} 80%, ${deep})`;
      vars["--lp-trace"] = `linear-gradient(90deg, ${start}, ${mid}, ${end}, ${start})`;
      vars["--lp-glow"] = triple(mid);
      vars["--lp-glow2"] = triple(mix(end, "#000000", 0.12));
      vars["--lp-hot"] = triple(start);
      vars["--lp-shade"] = triple(mid);
      vars["--lp-lines"] = triple(mix(mid, "#ffffff", 0.15));
      vars["--lp-ink"] = average > 0.35 ? "#1a0f0c" : "#ffffff";
      vars["--lp-flash-core"] = mix(start, "#ffffff", 0.7);
    }

    if (GLOW_K[view.glow]) vars["--lp-glowk"] = GLOW_K[view.glow];
    if (view.pattern === "off") vars["--lp-patk"] = "0";
    if (LOGO_K[view.logo_size]) vars["--lp-logo-k"] = LOGO_K[view.logo_size];

    return { vars, attrs, view };
  }

  // Sets the look on one element (the sign-in view, or the toast and flash
  // that sit outside it) and clears whatever an earlier look left behind.
  function apply(el, login, mode) {
    if (!el) return null;
    const { vars, attrs, view } = tokens(login, mode);
    VARS.forEach((name) => el.style.removeProperty(name));
    Object.entries(vars).forEach(([name, value]) => el.style.setProperty(name, value));
    Object.values(ATTRS).forEach((attr) => el.removeAttribute(`data-${attr}`));
    Object.entries(attrs).forEach(([attr, value]) => el.setAttribute(`data-${attr}`, value));
    return view;
  }

  function emberColors(login, mode) {
    const view = resolve(login, mode);
    if (["start", "mid", "end"].every((key) => !isCustomColor(view, key))) return DEFAULT_EMBER_COLORS;
    return [triple(view.start), triple(view.mid), triple(view.end)];
  }

  // Drifting sparks on a canvas. On phones they rise across the whole page;
  // on a wide screen they stay on the logo side and thin out near the top.
  function createEmbers(canvas, getLogin, getMode = () => "dark") {
    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    let raf = 0;
    let running = false;
    let wantOn = false;
    let sparks = [];
    let W = 0;
    let H = 0;
    let wide = false;
    let last = 0;
    let colors = DEFAULT_EMBER_COLORS;
    let k = 1;

    function settings() {
      const login = getLogin() || {};
      colors = emberColors(login, getMode());
      k = EMBER_K[login.embers] || 1;
      return (login.embers || "normal") !== "off";
    }

    function spawn(anywhere) {
      return {
        x: Math.random() * W,
        y: anywhere ? Math.random() * H : H + 10,
        r: Math.random() * 1.8 + 0.6,
        v: (Math.random() * 0.5 + 0.25) * (0.6 + 0.4 * k),
        sw: Math.random() * Math.PI * 2,
        sa: Math.random() * 0.5 + 0.2,
        a: Math.random() * 0.6 + 0.25,
        col: colors[(Math.random() * 3) | 0],
      };
    }

    // Desktop sparks are paced against the panel height (0.85-2.55% of it per
    // second, mostly 1.7%), fade in where they're born and are gone by the top fifth.
    function spawnWide(anywhere) {
      const rate = (0.0085 + 0.017 * ((Math.random() + Math.random()) / 2)) * (0.6 + 0.4 * k);
      return {
        x: Math.random() * W,
        y: anywhere ? H * (0.25 + Math.random() * 0.75) : H * (0.45 + Math.random() * 0.55),
        r: Math.random() * 1.1 + 0.6,
        v: H * rate,
        drift: (Math.random() - 0.5) * W * 0.0025,
        sw: Math.random() * Math.PI * 2,
        swRate: (Math.PI * 2) / (14 + Math.random() * 19),
        sa: W * (0.008 + Math.random() * 0.012),
        a: Math.random() * 0.4 + 0.6,
        tw: Math.random() * Math.PI * 2,
        twRate: 2 + Math.random() * 3,
        age: anywhere ? 1 : 0,
        col: colors[(Math.random() * 3) | 0],
      };
    }

    function size() {
      const box = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = box.width;
      H = box.height;
      canvas.width = W * dpr;
      canvas.height = H * dpr;
      canvas.getContext("2d").setTransform(dpr, 0, 0, dpr, 0, 0);
      wide = window.matchMedia("(min-width: 901px)").matches;
      sparks = wide
        ? Array.from({ length: Math.round(Math.max(30, Math.min(100, Math.round((W * H) / 9000))) * k) }, () => spawnWide(true))
        : Array.from({ length: Math.round(Math.max(24, Math.min(70, Math.round((W * H) / 16000))) * k) }, () => spawn(true));
    }

    function draw(ctx, e, alpha) {
      ctx.beginPath();
      ctx.fillStyle = `rgba(${e.col},${alpha.toFixed(3)})`;
      ctx.shadowColor = `rgba(${e.col},.8)`;
      ctx.shadowBlur = 6;
      ctx.arc(e.x, e.y, e.r, 0, 6.283);
      ctx.fill();
    }

    function tick(now) {
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, W, H);
      if (wide) {
        const dt = last && now ? Math.min(0.05, (now - last) / 1000) : 1 / 60;
        last = now || 0;
        sparks.forEach((e, i) => {
          e.age += dt;
          e.y -= e.v * dt;
          e.sw += e.swRate * dt;
          e.tw += e.twRate * dt;
          e.x += e.drift * dt + Math.cos(e.sw) * e.swRate * e.sa * dt;
          const rise = Math.min(1, Math.max(0, (e.y - H * 0.2) / (H * 0.15)));
          const born = Math.min(1, e.age / 0.8);
          draw(ctx, e, e.a * rise * born * (0.7 + 0.3 * Math.sin(e.tw)));
          if (e.y < H * 0.2) sparks[i] = spawnWide(false);
        });
      } else {
        sparks.forEach((e, i) => {
          e.y -= e.v;
          e.sw += 0.02;
          e.x += Math.sin(e.sw) * e.sa;
          draw(ctx, e, e.a * Math.min(1, Math.max(0, e.y / H)));
          if (e.y < -10) sparks[i] = spawn(false);
        });
      }
      raf = window.requestAnimationFrame(tick);
    }

    function stop() {
      running = false;
      window.cancelAnimationFrame(raf);
      canvas.getContext("2d").clearRect(0, 0, canvas.width, canvas.height);
    }

    function start() {
      window.cancelAnimationFrame(raf);
      running = settings() && !still.matches;
      if (!running) {
        stop();
        return;
      }
      size();
      last = 0;
      tick();
    }

    // on=true while the sign-in screen is showing; refresh() picks up changed settings.
    function set(on) {
      wantOn = on;
      if (on) start();
      else stop();
    }

    window.addEventListener("resize", () => {
      if (running) size();
    });
    document.addEventListener("visibilitychange", () => {
      window.cancelAnimationFrame(raf);
      last = 0;
      if (running && !document.hidden) tick();
    });

    return { set, refresh: () => wantOn && start() };
  }

  root.LoginStyle = { DEFAULTS, COLORS, resolve, hasLight, tokens, apply, createEmbers, mix, luminance, contrast };
})(window);
