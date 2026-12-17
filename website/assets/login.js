/* CutNine organization login: turns a typed code or address into the organization's own sign-in page.
   The list lives in organizations.json (managed with tools/organizations.py). */
(function (root) {
  "use strict";

  var DEFAULT_DOMAIN = "cutnine.app";

  function parse(raw) {
    var text = String(raw == null ? "" : raw).trim().toLowerCase();
    text = text.replace(/^[a-z][a-z0-9+.-]*:\/\//, "").replace(/^[^\/?#@]*@/, "");
    var cut = text.search(/[\/?#]/);
    var host = cut < 0 ? text : text.slice(0, cut);
    var path = cut < 0 ? "" : text.slice(cut).replace(/[?#].*$/, "");
    host = host.replace(/:\d+$/, "").replace(/\.$/, "");
    return { host: host, path: path };
  }

  function hostOf(url) {
    try { return new URL(url).hostname.toLowerCase(); } catch (e) { return ""; }
  }

  function find(registry, raw) {
    var typed = parse(raw);
    if (!typed.host) return null;
    var domain = String((registry && registry.domain) || DEFAULT_DOMAIN).toLowerCase();
    var orgs = (registry && registry.organizations) || [];
    var code = typed.host;
    var suffix = "." + domain;
    if (typed.host === domain || typed.host === "www" + suffix) {
      var m = /^\/login\/([a-z0-9-]+)/.exec(typed.path);
      code = m ? m[1] : "";
    } else if (typed.host.length > suffix.length && typed.host.slice(-suffix.length) === suffix) {
      var label = typed.host.slice(0, -suffix.length);
      if (label.indexOf(".") < 0) code = label;
    }
    for (var i = 0; i < orgs.length; i++) {
      if (orgs[i].code === code || hostOf(orgs[i].url) === typed.host) return orgs[i];
    }
    return null;
  }

  function safeUrl(url) {
    try {
      var u = new URL(url);
      var local = u.hostname === "localhost" || u.hostname === "127.0.0.1";
      if (u.protocol === "https:" || (u.protocol === "http:" && local)) return u.href;
    } catch (e) { /* fall through */ }
    return "";
  }

  function loginAction(url) {
    var safe = safeUrl(url);
    return safe ? new URL("/login/website", safe).href : "";
  }

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { parse: parse, find: find, safeUrl: safeUrl, loginAction: loginAction };
    return;
  }

  var card = document.getElementById("login-card");
  if (!card) return;
  var body = document.body;
  var registryUrl = body.getAttribute("data-registry") || "organizations.json";
  var linkedCode = body.getAttribute("data-org") || "";
  var registry = null;
  var REMEMBER_KEY = "cutnine.organization";

  function remembered() {
    try { return window.localStorage.getItem(REMEMBER_KEY) || ""; } catch (e) { return ""; }
  }

  function remember(code) {
    try {
      if (code) window.localStorage.setItem(REMEMBER_KEY, code);
      else window.localStorage.removeItem(REMEMBER_KEY);
    } catch (e) { /* private browsing */ }
  }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") node.textContent = attrs[k];
      else node.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) { node.appendChild(c); });
    return node;
  }

  function show(nodes) {
    card.textContent = "";
    nodes.forEach(function (n) { card.appendChild(n); });
    card.removeAttribute("aria-busy");
  }

  function heading(text) {
    return el("h1", { id: "login-title", text: text });
  }

  function finder(message, typed) {
    var input = el("input", {
      id: "org-input", name: "organization", type: "text", autocomplete: "off", autocapitalize: "none",
      autocorrect: "off", spellcheck: "false", value: typed || "", placeholder: "foothill or foothill.cutnine.app", "aria-describedby": "org-help org-error"
    });
    var error = el("p", { id: "org-error", class: "login-error", role: "alert", text: message || "" });
    if (!message) error.hidden = true;
    else input.setAttribute("aria-invalid", "true");
    var form = el("form", { class: "login-form", novalidate: "" }, [
      el("label", { for: "org-input", text: "Organization code or address" }),
      input,
      el("p", { id: "org-help", class: "login-help", text: "Your coach or club director gave you the code. An address from your invite email works too." }),
      error,
      el("button", { type: "submit", class: "btn-primary login-go", text: "Continue" })
    ]);
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!input.value.trim()) { finder("Enter your organization code or address.", input.value); return; }
      var org = find(registry, input.value);
      if (!org) { finder("We couldn't find that organization. Check the code with your coach or club director.", input.value); return; }
      if (org.status === "paused") paused(org); else signin(org);
    });
    show([heading("Log in to your organization"), form]);
    var field = document.getElementById("org-input");
    if (message) field.focus();
    return field;
  }

  function field(id, label, attrs) {
    var input = el("input", Object.assign({ id: id, required: "" }, attrs));
    return [el("label", { for: id, text: label }), input];
  }

  function signin(org, message) {
    var action = loginAction(org.url);
    if (!action) { finder("That organization's address isn't set up correctly. Please contact your club director."); return; }
    var error = el("p", { id: "signin-error", class: "login-error", role: "alert", text: message || "" });
    if (!message) error.hidden = true;
    var submit = el("button", { type: "submit", class: "btn-primary login-go", text: "Sign in" });
    var change = el("button", { type: "button", class: "login-change", text: "Change" });
    change.addEventListener("click", function () { remember(""); finder(); });
    var form = el("form", { class: "login-form", method: "post", action: action, novalidate: "" }, [
      el("p", { class: "login-org" }, [el("span", { text: org.name }), change]),
      el("div", { class: "login-field" }, field("signin-username", "Username", {
        name: "username", type: "text", autocomplete: "username", autocapitalize: "none", autocorrect: "off", spellcheck: "false"
      })),
      el("div", { class: "login-field" }, field("signin-password", "Password", {
        name: "password", type: "password", autocomplete: "current-password"
      })),
      error,
      submit
    ]);
    form.addEventListener("submit", function (e) {
      var user = form.elements.username.value.trim();
      if (!user || !form.elements.password.value) {
        e.preventDefault();
        error.textContent = "Enter your username and password.";
        error.hidden = false;
        (user ? form.elements.password : form.elements.username).focus();
        return;
      }
      remember(org.code);
      submit.disabled = true;
      submit.textContent = "Signing in…";
    });
    var own = safeUrl(org.url);
    show([
      heading("Log in"),
      form,
      el("p", { class: "login-links" }, [
        el("a", { href: own, text: "Forgot password?" }),
        el("a", { href: own, text: "Use " + org.name + "\u2019s own sign-in page" })
      ])
    ]);
    document.getElementById("signin-username").focus();
  }

  function paused(org) {
    var again = el("button", { type: "button", class: "btn-outline", text: "Try a different organization" });
    again.addEventListener("click", function () { remember(""); finder(); });
    show([
      heading(org.name + " is paused"),
      el("p", { class: "login-note", text: org.message || "Sign-in isn't available right now. Please contact your coach or club director." }),
      again
    ]);
  }

  function going(org) {
    var url = safeUrl(org.url);
    if (!url) { finder("That organization's address isn't set up correctly. Please contact your club director."); return; }
    show([
      heading("Taking you to " + org.name),
      el("p", { class: "login-note", text: "If nothing happens, use the link below." }),
      el("a", { class: "btn-primary login-go", href: url, text: "Open " + org.name })
    ]);
    card.setAttribute("aria-busy", "true");
    window.location.replace(url);
  }

  function route(org) {
    if (org.status === "paused") paused(org); else going(org);
  }

  function unavailable() {
    var retry = el("button", { type: "button", class: "btn-primary login-go", text: "Try again" });
    retry.addEventListener("click", load);
    show([
      heading("We can't load the organization list"),
      el("p", { class: "login-note", text: "Check your connection and try again. You can also open the address from your invite email directly." }),
      retry
    ]);
  }

  function notFound() {
    var link = el("a", { class: "btn-outline", href: body.getAttribute("data-finder") || "./", text: "Find your organization" });
    show([
      heading("We couldn't find that organization"),
      el("p", { class: "login-note", text: "The link may be old or mistyped. Ask your coach or club director for the right code." }),
      link
    ]);
  }

  function load() {
    card.setAttribute("aria-busy", "true");
    fetch(registryUrl, { cache: "no-cache" })
      .then(function (r) { if (!r.ok) throw new Error("registry " + r.status); return r.json(); })
      .then(function (data) {
        registry = data;
        if (linkedCode) {
          var linked = find(registry, linkedCode);
          if (linked) route(linked); else notFound();
          return;
        }
        var known = remembered() && find(registry, remembered());
        if (!known) finder();
        else if (known.status === "paused") paused(known);
        else signin(known);
      })
      .catch(unavailable);
  }

  window.addEventListener("pageshow", function (e) {
    if (e.persisted && registry && !linkedCode) load();
  });

  load();
})(this);
