// Static mockup shell: rebuilds the real app frame (sidebar, header, page top)
// for a staff or family viewer, then drops in the <template> whose data-view
// matches ?view=. Nothing here talks to the server.
(function () {
  const ICONS = {
    home: '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
    calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    trend: '<path d="m22 7-8.5 8.5-5-5L2 17"/><path d="M16 7h6v6"/>',
    chart: '<path d="M18 20V10M12 20V4M6 20v-6"/>',
    clipboard: '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M9 12h6M9 16h4"/>',
    book: '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    bag: '<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>',
    dollar: '<circle cx="12" cy="12" r="10"/><path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8"/><path d="M12 18V6"/>',
    receipt: '<path d="M4 2v20l3-2 3 2 2-2 2 2 3-2 3 2V2l-3 2-3-2-2 2-2-2-3 2Z"/><path d="M8 8h8M8 12h8M8 16h5"/>',
    megaphone: '<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    star: '<path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01z"/>',
    contact: '<path d="M16 2v2"/><path d="M7 22v-2a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v2"/><path d="M8 2v2"/><circle cx="12" cy="11" r="3"/><rect x="3" y="4" width="18" height="18" rx="2"/>',
    mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 6-10 7L2 6"/>',
    bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    settings: '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
    help: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3M12 17h.01"/>',
    chevL: '<path d="m15 18-6-6 6-6"/>',
    chevD: '<path d="m6 9 6 6 6-6"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    paperclip: '<path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/>',
    camera: '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/>',
    search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    // Menu icons (MENU_ICONS in app.js)
    send: '<path d="M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z"/><path d="m21.854 2.147-10.94 10.939"/>',
    delete: '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/>',
    ban: '<circle cx="12" cy="12" r="9"/><path d="m5.7 5.7 12.6 12.6"/>',
    pin: '<path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>',
    copy: '<rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    more: '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>',
    flag: '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" x2="4" y1="22" y2="15"/>',
    reply: '<path d="M9 17 4 12l5-5"/><path d="M20 18v-2a4 4 0 0 0-4-4H4"/>',
    image: '<rect width="18" height="18" x="3" y="3" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.09-3.09a2 2 0 0 0-2.82 0L6 21"/>',
  };
  const MENU = new Set(["send", "delete", "ban", "pin", "copy", "more", "flag", "reply", "image"]);

  function svg(name, cls) {
    const c = cls || (MENU.has(name) ? "menu-icon" : "ico");
    return `<svg viewBox="0 0 24 24" aria-hidden="true" class="${c}">${ICONS[name] || ""}</svg>`;
  }

  const STAFF_NAV = [
    [["home", "Home", "home"], ["schedule", "Schedule", "calendar"], ["dev", "Player Development", "trend"], ["reports", "Reports", "chart"], ["drills", "Drills &amp; Plans", "clipboard"], ["resources", "Resources", "book"], ["store", "Team store", "bag"], ["fundraising", "Fundraising", "dollar"], ["fees", "Fees", "receipt"], ["social", "Social", "megaphone"]],
    [["teams", "Team &amp; Staff", "shield"], ["roster", "Roster &amp; Logins", "users"], ["tryouts", "Tryouts", "star"], ["contacts", "Contacts", "contact"], ["messages", "Messages", "mail"], ["alarms", "Reminders", "bell"], ["site-admin", "Site Admin", "settings"], ["help", "Help", "help"]],
  ];
  const FAMILY_NAV = [
    [["home", "Home", "home"], ["schedule", "Schedule", "calendar"], ["dev", "My Development", "trend"], ["reports", "My report", "chart"], ["drills", "Drills &amp; Plans", "clipboard"], ["resources", "Resources", "book"], ["store", "Team store", "bag"], ["fundraising", "Fundraising", "dollar"], ["fees", "Fees", "receipt"], ["family", "My family", "contact"]],
    [["messages", "Messages", "mail"], ["alarms", "Reminders", "bell"], ["help", "Help", "help"]],
  ];

  function nav(groups, badge) {
    return groups
      .map(
        (items) =>
          `<ul class="nav-list">${items
            .map(([id, label, icon]) => {
              const on = id === "messages";
              const b = on && badge ? `<span class="nav-badge">${badge}</span>` : "";
              return `<li><button type="button" class="nav-item${on ? " active" : ""}"${on ? ' aria-current="page"' : ""} aria-label="${label}" data-tip="${label}">${svg(icon)}<span class="nav-label">${label}</span>${b}</button></li>`;
            })
            .join("")}</ul>`,
      )
      .join('<div class="nav-sep" role="separator"></div>');
  }

  const params = new URLSearchParams(location.search);
  const views = [...document.querySelectorAll("template[data-view]")].map((t) => t.dataset.view);
  const view = views.includes(params.get("view")) ? params.get("view") : views[0];
  const tpl = document.querySelector(`template[data-view="${view}"]`);
  const fam = tpl.dataset.role === "family";
  const source = tpl.dataset.base ? document.querySelector(`template[data-view="${tpl.dataset.base}"]`) : tpl;

  // The app applies branding through the CSSOM too (the CSP blocks inline style attributes).
  const brand = { "--brand-primary": "#f7931e", "--brand-secondary": "#34d399", "--brand-accent": "#fdcb0e", "--cyan": "#f7931e", "--green": "#34d399", "--orange": "#fdcb0e", "--on-primary": "#04121a", "--on-accent": "#2a1405" };
  for (const [k, v] of Object.entries(brand)) document.documentElement.style.setProperty(k, v);

  const who = fam ? { name: "Jen Carter", initials: "JC", label: "Signed in: Jen Carter" } : { name: "Coach Harrop", initials: "CH", label: "Signed in as Coach" };
  const action = fam
    ? `<button type="button" class="btn btn-primary">${svg("chat", "ico ico-sm")}Write to a coach</button>`
    : `<button type="button" class="btn btn-primary">${svg("plus", "ico ico-sm")}New message</button>`;

  document.body.innerHTML = `
  <div id="app-view" class="app${fam ? " role-player" : ""}">
    <aside class="side" id="side" aria-label="Main menu">
      <div class="side-head">
        <img class="side-logo" src="/static/logo.png" alt="Alpha logo" width="185" height="60">
        <img class="side-icon" id="side-icon" src="/static/logo.png" alt="Alpha" width="40" height="40">
        <button type="button" class="collapse-btn" aria-label="Minimize menu">${svg("chevL")}</button>
      </div>
      <nav class="side-nav" aria-label="Pages">${nav(fam ? FAMILY_NAV : STAFF_NAV, tpl.dataset.badge)}</nav>
      <div class="side-foot">
        <div class="me"><span class="me-avatar" aria-hidden="true">${who.initials}</span><span class="me-text"><span class="me-hi">Good evening</span><span class="me-name">${who.name}</span></span></div>
      </div>
    </aside>
    <div class="maker-badge">
      <img class="logo-on-dark" src="/static/cutnine-logo-dark.png" alt="Cutnine" width="150" height="33">
      <img class="logo-on-light" src="/static/cutnine-logo-light.png" alt="Cutnine" width="150" height="35">
    </div>
    <div class="app-body">
      <img class="watermark" src="/static/alpha-mark.png" alt="">
      <header class="top">
        <div class="brand">
          <button type="button" class="hamburger" aria-label="Open menu"><span></span><span></span><span></span></button>
          <div>
            <p class="brand-team">Thunder 12U · <span class="brand-accent">Softball</span></p>
            ${fam ? "" : '<p class="brand-meta">Team Roster: 12 · Head Coach: Coach Harrop</p>'}
          </div>
        </div>
        <div class="session-controls">
          <button type="button" class="icon-btn" aria-label="Reminders">${svg("bell")}</button>
          <button type="button" class="icon-btn" aria-label="Messages">${svg("mail")}<span class="icon-badge">${tpl.dataset.badge || ""}</span></button>
          <span class="session-label">${who.label}</span>
          <button type="button" class="btn">Sign out</button>
        </div>
      </header>
      <section id="page-view" class="view">
        <div class="page-top"><div class="page-titles"><p class="eyebrow">Thursday, December 10, 2026</p><h1>Messages</h1></div><div class="page-actions">${action}</div></div>
      </section>
    </div>
  </div>`;

  const page = document.getElementById("page-view");
  page.append(source.content.cloneNode(true));
  const state = tpl.dataset.state || "normal";
  page.querySelectorAll("[data-only]").forEach((n) => {
    if (!n.dataset.only.split(" ").includes(state)) n.remove();
  });
  page.querySelectorAll("i[data-ico]").forEach((i) => {
    i.outerHTML = svg(i.dataset.ico, i.className || undefined);
  });
  if (params.get("pane") === "list") page.querySelectorAll(".inbox").forEach((n) => n.classList.remove("has-detail"));
  if (params.get("menu") === "off") {
    page.querySelectorAll(".mock-menu").forEach((n) => n.remove());
    page.querySelectorAll(".chan-hovering").forEach((n) => n.classList.remove("chan-hovering"));
  }
  document.documentElement.dataset.mockView = view;
})();
