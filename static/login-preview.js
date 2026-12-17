/* The sign-in page as a live preview inside Site Admin > Branding. Site Admin
   sends the settings being edited; this page shows them with the same
   stylesheet and animations the real sign-in page uses. The fields and the
   Sign in button respond, so the focus and success effects can be tried. */
(function () {
  "use strict";

  const lp = document.getElementById("lp");
  const flashEl = document.getElementById("lp-flash");
  const logo = document.getElementById("lp-logo");
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  let current = { login: {}, club: "", logo: "", custom: false };
  let emberKey = "";
  const engine = LoginStyle.createEmbers(document.getElementById("lp-embers"), () => current.login);

  function render() {
    const login = current.login || {};
    const view = LoginStyle.apply(lp, login);
    LoginStyle.apply(flashEl, login);
    const page = document.documentElement;
    if (view.bg !== LoginStyle.DEFAULTS.bg) page.style.setProperty("--lp-page", view.bg);
    else page.style.removeProperty("--lp-page");
    document.getElementById("pv-title").textContent = view.title;
    document.getElementById("pv-sub").textContent = view.sub;
    document.getElementById("pv-new").textContent = `New to ${current.club || "the club"}?`;
    if (current.logo && logo.getAttribute("src") !== current.logo) logo.src = current.logo;
    logo.alt = current.club || "";
    logo.classList.toggle("brand-custom", Boolean(current.custom));
    const key = JSON.stringify([view.embers, view.start, view.mid, view.end]);
    if (key !== emberKey) {
      emberKey = key;
      engine.set(true);
    }
  }

  window.addEventListener("message", (event) => {
    if (event.origin !== window.location.origin || event.source !== window.parent) return;
    const data = event.data;
    if (!data || data.type !== "login-style") return;
    current = { login: data.login || {}, club: String(data.club || ""), logo: String(data.logo || ""), custom: Boolean(data.custom) };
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
