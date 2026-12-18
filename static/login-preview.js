/* The sign-in page as a live preview inside Theme Studio. Theme Studio
   sends the settings being edited; this page shows them with the same
   stylesheet and animations the real sign-in page uses. The fields and the
   Sign in button respond, so the focus and success effects can be tried. */
(function () {
  "use strict";

  const lp = document.getElementById("lp");
  const flashEl = document.getElementById("lp-flash");
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  let current = { login: {}, mode: "dark", club: "", logos: {}, custom: false, cover: "" };
  let emberKey = "";
  const engine = LoginStyle.createEmbers(document.getElementById("lp-embers"), () => current.login, () => current.mode);

  // Where each sign-in color shows, for Theme Studio's hover outline.
  const USES = {
    bg: () => [lp.dataset.layout ? lp : lp.querySelector(".lp-hero")],
    panel: () => [lp.dataset.layout === "centered" ? lp.querySelector(".lp-card") : lp.querySelector(".lp-sheet")],
    text: () => [...lp.querySelectorAll(".lp-title, .lp label")],
    start: () => [lp.querySelector(".lp-btn"), lp.querySelector(".lp-field")],
    mid: () => [...lp.querySelectorAll(".lp-link"), lp.querySelector(".lp-logo")],
    end: () => [lp.querySelector(".lp-btn"), lp.querySelector(".lp-edge")],
  };

  function tone(hex) {
    return LoginStyle.luminance(hex) > 0.5 ? "light" : "dark";
  }

  function setLogo(img, bg) {
    const src = current.logos[bg] || current.logos.dark || "";
    if (src && img.getAttribute("src") !== src) img.src = src;
    img.alt = current.club || "";
    img.classList.toggle("brand-custom", Boolean(current.custom));
  }

  function render() {
    const login = current.login || {};
    const view = LoginStyle.apply(lp, login, current.mode);
    LoginStyle.apply(flashEl, login, current.mode);
    const page = document.documentElement;
    const pageColor = view.layout === "minimal" ? view.panel : view.bg;
    if (pageColor !== LoginStyle.DEFAULTS.bg) page.style.setProperty("--lp-page", pageColor);
    else page.style.removeProperty("--lp-page");
    document.getElementById("pv-title").textContent = view.title;
    document.getElementById("pv-sub").textContent = view.sub;
    document.getElementById("pv-request").textContent = view.link;
    document.getElementById("pv-new").textContent = `New to ${current.club || "the club"}?`;
    if (current.cover && view.layout !== "minimal") {
      lp.dataset.cover = "";
      lp.style.setProperty("--lp-cover", `url("${current.cover}")`);
    } else {
      delete lp.dataset.cover;
      lp.style.removeProperty("--lp-cover");
    }
    setLogo(document.getElementById("lp-logo"), tone(view.bg));
    setLogo(document.getElementById("lp-form-logo"), tone(view.layout === "split" ? view.bg : view.panel));
    const key = JSON.stringify([view.embers, view.start, view.mid, view.end]);
    if (key !== emberKey) {
      emberKey = key;
      engine.set(true);
    }
  }

  function highlight(key) {
    document.querySelectorAll(".lp-hl").forEach((n) => n.classList.remove("lp-hl"));
    if (!key || !USES[key]) return;
    const view = LoginStyle.resolve(current.login, current.mode);
    const ink = tone(key === "panel" || key === "text" ? view.panel : view.bg) === "light" ? "#101828" : "#ffffff";
    USES[key]().filter(Boolean).forEach((n) => {
      n.style.setProperty("--lp-hl", ink);
      n.classList.add("lp-hl");
    });
  }

  window.addEventListener("message", (event) => {
    if (event.origin !== window.location.origin || event.source !== window.parent) return;
    const data = event.data;
    if (!data) return;
    if (data.type === "login-highlight") {
      highlight(String(data.key || ""));
      return;
    }
    if (data.type !== "login-style") return;
    current = {
      login: data.login || {},
      mode: data.mode === "light" ? "light" : "dark",
      club: String(data.club || ""),
      logos: { dark: String((data.logos && data.logos.dark) || ""), light: String((data.logos && data.logos.light) || "") },
      custom: Boolean(data.custom),
      cover: String(data.cover || ""),
    };
    render();
  });

  document.getElementById("pv-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const btn = document.getElementById("pv-submit");
    btn.classList.remove("loading");
    void btn.offsetWidth;
    btn.classList.add("loading");
    window.setTimeout(() => {
      btn.classList.remove("loading");
      const login = current.login || {};
      if (still.matches || login.flash === "off") return;
      flashEl.classList.remove("go");
      void flashEl.offsetWidth;
      flashEl.classList.add("go");
    }, 1100);
  });

  window.parent.postMessage({ type: "login-preview-ready" }, window.location.origin);
})();
