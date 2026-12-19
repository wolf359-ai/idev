(() => {
  "use strict";

  const card = document.getElementById("signup-card");
  const token = new URLSearchParams(location.search).get("t") || "";

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([key, value]) => {
      if (key === "className") node.className = value;
      else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2).toLowerCase(), value);
      else if (value !== undefined && value !== null && value !== false) node.setAttribute(key, String(value));
    });
    children.flat().forEach((child) => {
      if (child === null || child === undefined || child === false) return;
      node.append(child.nodeType ? child : document.createTextNode(String(child)));
    });
    return node;
  }

  function show(...nodes) {
    card.replaceChildren(...nodes);
  }

  function prettyDate(day) {
    if (!day) return "";
    const [y, m, d] = day.split("-").map(Number);
    return new Date(y, m - 1, d).toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric", year: "numeric" });
  }

  function mapsUrl(place) {
    const apple = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
    const q = encodeURIComponent(place);
    return apple ? `https://maps.apple.com/?q=${q}` : `https://www.google.com/maps/search/?api=1&query=${q}`;
  }

  function field(label, input, hint) {
    return el("label", {}, label, hint ? el("span", { className: "meta" }, ` ${hint}`) : null, input);
  }

  async function load() {
    fetch("/api/branding")
      .then((r) => (r.ok ? r.json() : null))
      .then((brand) => {
        if (!brand) return;
        const root = document.documentElement;
        const lum = (hex) => {
          const n = parseInt(String(hex || "").replace("#", ""), 16);
          if (Number.isNaN(n)) return 0;
          return (0.2126 * ((n >> 16) & 255) + 0.7152 * ((n >> 8) & 255) + 0.0722 * (n & 255)) / 255;
        };
        if (brand.primary) {
          root.style.setProperty("--cyan", brand.primary);
          root.style.setProperty("--on-primary", lum(brand.primary) > 0.5 ? "#04121a" : "#ffffff");
        }
        if (brand.accent) root.style.setProperty("--orange", brand.accent);
        root.dataset.mode = brand.mode === "light" ? "light" : "dark";
        const logo = document.getElementById("signup-logo");
        logo.alt = brand.club_name || "";
        if (brand.logo_version) {
          logo.addEventListener("error", () => { logo.src = "/static/logo.png"; }, { once: true });
          logo.src = `/api/branding/logo?v=${encodeURIComponent(brand.logo_version)}`;
        }
      })
      .catch(() => {});
    let info;
    try {
      const res = await fetch(`/api/public/tryout?t=${encodeURIComponent(token)}`);
      info = await res.json();
      if (!res.ok) throw new Error(info.error || "This sign-up link isn't valid anymore.");
    } catch (error) {
      show(el("h1", {}, "Tryout sign-up"), el("p", {}, error.message || "This sign-up link isn't valid anymore."), el("p", { className: "meta" }, "Ask the club for a new link."));
      return;
    }
    document.title = `${info.name} · ${info.club}`;
    const head = [
      el("p", { className: "eyebrow" }, info.club),
      el("h1", {}, info.name),
      el("p", { className: "meta" }, [prettyDate(info.date), info.location].filter(Boolean).join(" · ")),
      info.address
        ? el("p", { className: "meta" }, el("a", { href: mapsUrl(info.address), target: "_blank", rel: "noopener" }, info.address))
        : null,
      info.notes ? el("p", { className: "signup-notes" }, info.notes) : null,
    ];
    if (!info.open) {
      show(...head, el("p", {}, "Sign-ups for this tryout are closed. Contact the club if you still want to come."));
      return;
    }
    const name = el("input", { type: "text", maxlength: "80", required: true, autocomplete: "off" });
    const year = el("input", { type: "number", min: "1990", max: String(new Date().getFullYear()), placeholder: "e.g. 2014", inputmode: "numeric" });
    const positions = el("input", { type: "text", maxlength: "80", placeholder: "e.g. Shortstop, Pitcher" });
    const parent = el("input", { type: "text", maxlength: "80", required: true, autocomplete: "name" });
    const email = el("input", { type: "email", maxlength: "160", autocomplete: "email" });
    const phone = el("input", { type: "tel", maxlength: "30", autocomplete: "tel" });
    const trap = el("input", { type: "text", name: "website", tabindex: "-1", autocomplete: "off", "aria-hidden": "true", className: "signup-trap" });
    const error = el("p", { className: "form-error hidden", role: "alert" });
    const submit = el("button", { type: "submit", className: "btn btn-primary" }, "Sign up");
    const form = el(
      "form",
      { className: "form", autocomplete: "on" },
      field("Player's name", name),
      field("Birth year", year, "(optional)"),
      field("Positions they play", positions, "(optional)"),
      field("Parent or guardian name", parent),
      field("Email", email),
      field("Mobile phone", phone, "(for texts about results)"),
      trap,
      el("p", { className: "meta" }, "Add an email, a phone or both. The club uses them only for this tryout and its results."),
      error,
      submit,
    );
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      error.classList.add("hidden");
      submit.disabled = true;
      try {
        const res = await fetch(`/api/public/tryout?t=${encodeURIComponent(token)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name: name.value, birth_year: year.value, positions: positions.value, parent_name: parent.value, email: email.value, phone: phone.value, website: trap.value }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.error || "Couldn't sign up. Try again.");
        show(...head, el("h2", {}, "You're signed up"), el("p", {}, `${name.value.trim()} is on the list. At the field, check in with a coach to get a tryout number.`),
          el("button", { type: "button", className: "btn", onClick: () => load() }, "Sign up another player"));
      } catch (err) {
        error.textContent = err.message;
        error.classList.remove("hidden");
      } finally {
        submit.disabled = false;
      }
    });
    show(...head, form);
    name.focus();
  }

  load();
})();
