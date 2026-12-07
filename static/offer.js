(() => {
  "use strict";

  const card = document.getElementById("signup-card");
  const params = new URLSearchParams(location.search);
  const token = params.get("t") || "";
  const wanted = params.get("a") || "";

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
    card.replaceChildren(...nodes.filter(Boolean));
  }

  function brand() {
    fetch("/api/branding")
      .then((r) => (r.ok ? r.json() : null))
      .then((b) => {
        if (!b) return;
        const root = document.documentElement;
        if (b.primary) root.style.setProperty("--cyan", b.primary);
        if (b.accent) root.style.setProperty("--orange", b.accent);
        root.dataset.mode = b.mode === "light" ? "light" : "dark";
        const logo = document.getElementById("signup-logo");
        logo.alt = b.club_name || "";
        if (b.logo_version) {
          logo.addEventListener("error", () => { logo.src = "/static/logo.png"; }, { once: true });
          logo.src = `/api/branding/logo?v=${encodeURIComponent(b.logo_version)}`;
        }
      })
      .catch(() => {});
  }

  function render(info, note) {
    document.title = `${info.team || "Team"} offer · ${info.club}`;
    const head = [
      el("p", { className: "eyebrow" }, info.club),
      el("h1", {}, info.team ? `${info.player}'s spot on ${info.team}` : `${info.player}'s team offer`),
    ];
    if (info.status !== "offered" && info.status !== "accepted" && info.status !== "declined") {
      show(...head, el("p", {}, "This offer is closed. Contact the club if you have questions."));
      return;
    }
    const answered = info.status === "accepted" ? `You accepted. We're thrilled to have ${info.player} on the team!` : info.status === "declined" ? `You declined the spot for ${info.player}. Thank you for letting us know.` : "";
    const error = el("p", { className: "form-error hidden", role: "alert" });
    const reply = (answer, button) => {
      error.classList.add("hidden");
      card.querySelectorAll("button").forEach((b) => { b.disabled = true; });
      fetch(`/api/public/offer?t=${encodeURIComponent(token)}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ answer }) })
        .then((res) => res.json().then((data) => ({ res, data })))
        .then(({ res, data }) => {
          if (!res.ok) throw new Error(data.error || "Couldn't save your answer. Try again.");
          render(data, "Thanks, your answer is saved and the coaches can see it.");
        })
        .catch((err) => {
          error.textContent = err.message;
          error.classList.remove("hidden");
          card.querySelectorAll("button").forEach((b) => { b.disabled = false; });
          button.focus();
        });
    };
    const accept = el("button", { type: "button", className: "btn btn-primary" }, info.status === "accepted" ? "Accepted" : "Accept the spot");
    const decline = el("button", { type: "button", className: "btn" }, info.status === "declined" ? "Declined" : "Decline");
    accept.addEventListener("click", () => reply("accept", accept));
    decline.addEventListener("click", () => {
      if (window.confirm(`Decline ${info.player}'s spot on ${info.team || "the team"}?`)) reply("decline", decline);
    });
    if (info.status === "accepted") accept.disabled = true;
    if (info.status === "declined") decline.disabled = true;
    const ask = answered
      ? el("p", { className: "offer-answer" }, answered, info.responded_at ? el("span", { className: "meta" }, ` (${new Date(info.responded_at).toLocaleString()})`) : null)
      : el("p", {}, wanted === "decline" ? `Tap Decline to let the coaches know ${info.player} won't be joining.` : `Tap Accept to save ${info.player}'s spot.`);
    show(
      ...head,
      note ? el("p", { className: "store-note", role: "status" }, note) : null,
      ask,
      el("div", { className: "row offer-buttons" }, wanted === "decline" && !answered ? [decline, accept] : [accept, decline]),
      answered ? el("p", { className: "meta" }, "Changed your mind? Choose the other answer, or contact the club.") : null,
      error,
    );
  }

  async function load() {
    brand();
    try {
      const res = await fetch(`/api/public/offer?t=${encodeURIComponent(token)}`);
      const info = await res.json();
      if (!res.ok) throw new Error(info.error || "This link isn't valid anymore.");
      render(info, "");
    } catch (error) {
      show(el("h1", {}, "Team offer"), el("p", {}, error.message || "This link isn't valid anymore."), el("p", { className: "meta" }, "Contact the club for help."));
    }
  }

  load();
})();
