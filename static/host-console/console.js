(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var icon = function (name) { return '<svg class="i" aria-hidden="true"><use href="#i-' + name + '"/></svg>'; };
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var plural = function (n, one, many) { return n + " " + (n === 1 ? one : (many || one + "s")); };

  var S = null;              // last /api/state
  var tab = "orgs", filter = "active";
  var drawer = { mode: null, code: null, details: null, editPort: false, editContact: false, job: null };
  var pollTimer = null;

  /* ---------------------------------------------------------------- server */
  function api(method, path, body) {
    var opts = { method: method, credentials: "same-origin", headers: { "X-Console": "1" } };
    if (body !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(body); }
    return fetch(path, opts).then(function (r) {
      $("#offline").classList.add("hidden");
      return r.json().catch(function () { return {}; }).then(function (data) {
        if (r.status === 401 && path !== "/api/login") { showSignin(); throw new Error(data.error || "Sign in first."); }
        if (!r.ok) throw new Error(data.error || "Something went wrong.");
        return data;
      });
    }, function (err) { $("#offline").classList.remove("hidden"); throw err; });
  }
  function post(path, body) { return api("POST", path, body || {}); }

  function toast(text, bad) {
    var t = $("#toast");
    $("span", t).textContent = text;
    $("use", t).setAttribute("href", bad ? "#i-alert" : "#i-check");
    t.classList.toggle("bad", !!bad);
    t.classList.add("on");
    clearTimeout(toast.timer);
    toast.timer = setTimeout(function () { t.classList.remove("on"); }, bad ? 6000 : 3000);
  }
  function busy(btn, on) { if (btn) { btn.classList.toggle("busy", on); btn.disabled = on; } }

  /* ---------------------------------------------------------------- dates */
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function clock(d) {
    var h = d.getHours(), m = d.getMinutes();
    return ((h % 12) || 12) + ":" + (m < 10 ? "0" : "") + m + (h < 12 ? " AM" : " PM");
  }
  function when(iso, dayOnly) {
    if (!iso) return "";
    var d = new Date(iso);
    if (isNaN(d)) return iso;
    var today = new Date(); today.setHours(0, 0, 0, 0);
    var day = new Date(d); day.setHours(0, 0, 0, 0);
    var diff = Math.round((today - day) / 86400000);
    var label = diff === 0 ? "Today" : diff === 1 ? "Yesterday"
      : MONTHS[d.getMonth()] + " " + d.getDate() + (d.getFullYear() !== today.getFullYear() ? ", " + d.getFullYear() : "") + (dayOnly ? "" : ",");
    return dayOnly ? label : label + " " + clock(d);
  }
  function bytes(n) {
    if (n == null) return "";
    var units = ["bytes", "KB", "MB", "GB", "TB"], i = 0;
    while (n >= 1000 && i < units.length - 1) { n /= 1000; i++; }
    return (i ? n.toFixed(n < 10 ? 1 : 0) : n) + " " + units[i];
  }
  function since(iso) {
    if (!iso) return "";
    var days = Math.floor((Date.now() - new Date(iso)) / 86400000);
    return days < 1 ? "less than a day" : plural(days, "day");
  }

  /* ---------------------------------------------------------------- sign-in */
  function show(id) {
    ["signin", "setup", "app"].forEach(function (x) { $("#" + x).classList.toggle("hidden", x !== id); });
  }
  function showSignin() {
    stopPolling();
    hideDrawer(true);
    api("GET", "/api/session").then(function (s) {
      if (s.signed_in) return enter();
      show(s.setup_needed ? "setup" : "signin");
      setTimeout(function () { (s.setup_needed ? $("#su-code") : $("#si-user")).focus(); }, 30);
    }).catch(function () {});
  }
  function enter() {
    show("app");
    refresh().then(startPolling);
  }
  function formError(id, text) { var p = $(id); p.textContent = text || ""; p.classList.toggle("hidden", !text); }

  $("#signin-form").addEventListener("submit", function (e) {
    e.preventDefault();
    var btn = $("#si-go"); busy(btn, true); formError("#si-err");
    post("/api/login", { username: $("#si-user").value, password: $("#si-pass").value })
      .then(function () { $("#si-pass").value = ""; enter(); })
      .catch(function (err) { formError("#si-err", err.message); })
      .then(function () { busy(btn, false); });
  });
  $("#setup-form").addEventListener("submit", function (e) {
    e.preventDefault();
    if ($("#su-pass").value !== $("#su-pass2").value) return formError("#su-err", "The two passwords don't match.");
    var btn = $("#su-go"); busy(btn, true); formError("#su-err");
    post("/api/setup", { code: $("#su-code").value, username: $("#su-user").value, password: $("#su-pass").value })
      .then(function () { $("#su-pass").value = $("#su-pass2").value = ""; enter(); toast("You're set up. Onboard your first team when you're ready."); })
      .catch(function (err) { formError("#su-err", err.message); })
      .then(function () { busy(btn, false); });
  });
  $("#signout").onclick = function () { post("/api/logout").then(showSignin, showSignin); };

  /* ---------------------------------------------------------------- polling */
  function refresh() {
    return api("GET", "/api/state").then(function (state) { S = state; render(); return state; });
  }
  function startPolling() {
    stopPolling();
    pollTimer = setInterval(function () {
      if (document.hidden) return;
      refresh().then(function () {
        if (drawer.mode === "org" && !drawer.editPort && !drawer.editContact && !drawerHasFocusField()) loadDetails(drawer.code, true);
      }).catch(function () {});
    }, 5000);
  }
  function stopPolling() { clearInterval(pollTimer); pollTimer = null; }
  function drawerHasFocusField() { var a = document.activeElement; return a && $("#drawer").contains(a) && /INPUT|TEXTAREA|SELECT/.test(a.tagName); }

  /* ---------------------------------------------------------------- page */
  function orgs() { return S ? S.orgs : []; }
  function find(code) { return orgs().filter(function (o) { return o.code === code; })[0]; }
  function live() { return orgs().filter(function (o) { return o.status !== "archived"; }); }
  function waiting() { return live().filter(function (o) { return o.update_waiting; }); }
  function short(sha) { return sha ? sha.slice(0, 7) : ""; }
  function needsYou(o) { return o.status === "problem" || o.status === "setup" || !!o.route_fix; }

  function statusChip(o) {
    return '<span class="status s-' + o.status + '">' + esc(o.status_label) + "</span>" + (o.status_detail ? '<span class="sub">' + esc(o.status_detail) + "</span>" : "") +
      (o.status === "archived" && o.archived ? '<span class="sub">Since ' + esc(when(o.archived.when, true)) + "</span>" : "");
  }

  function render() {
    if (!S) return;
    var h = S.host;
    $("#host-line").innerHTML = "Host <b>" + esc(h.name) + "</b>" + (h.started ? " &middot; up " + esc(since(h.started)) : "") + " &middot; disk " + h.disk.percent + "% used";
    renderSummary(); renderFilters(); renderRows();
    var open = S.alerts.filter(function (a) { return a.open; }).length;
    var tabs = [["orgs", "Organizations"], ["host", "Host health"], ["activity", "Activity"], ["alerts", "Alerts"]];
    $("#tabs").innerHTML = tabs.map(function (x) {
      return '<button role="tab" data-tab="' + x[0] + '" aria-selected="' + (tab === x[0]) + '">' + x[1] +
        (x[0] === "alerts" && open ? '<span class="badge" aria-label="' + open + ' open">' + open + "</span>" : "") + "</button>";
    }).join("");
    ["orgs", "host", "activity", "alerts"].forEach(function (x) { $("#tab-" + x).hidden = tab !== x; });
    $("#page-title").textContent = tabs.filter(function (x) { return x[0] === tab; })[0][1];
    $("#summary").classList.toggle("hidden", tab !== "orgs");
    if (tab === "host" && !$("#tab-host").contains(document.activeElement)) renderHost();
    if (tab === "activity") renderActivity();
    if (tab === "alerts" && !$("#tab-alerts").contains(document.activeElement)) renderAlerts();
  }

  function renderSummary() {
    var l = live(), count = function (s) { return l.filter(function (o) { return o.status === s; }).length; };
    var behind = waiting().length, latest = S.latest || {};
    var up = l.filter(function (o) { return o.running; }).length;
    var parts = ["<span>" + plural(l.length, "organization") + ": " + up + " running, " + count("paused") + " paused</span>"];
    if (behind) parts.push("<span>Version " + short(latest.sha) + " is available for " + plural(behind, "organization") + "</span>",
      '<button class="btn btn-ghost" id="update-all">' + icon("refresh") + "Update\u2026</button>");
    else if (latest.sha && l.length) parts.push("<span>All organizations are up to date</span>");
    parts.push('<button class="btn btn-ghost" id="check-updates" title="' + (latest.checked ? "Last checked " + esc(when(latest.checked)) : "Not checked yet") + '">' + icon("refresh") + "Check for updates</button>");
    if (l.length) parts.push('<button class="btn btn-ghost" id="backup-all">' + icon("backup") + "Back up all now</button>");
    $("#summary").innerHTML = parts.join("");
    if (behind) $("#update-all").onclick = openUpdate;
    $("#check-updates").onclick = function () {
      var b = this; busy(b, true);
      post("/api/updates/check").then(refresh).then(function () {
        toast(waiting().length ? "An update is available for " + plural(waiting().length, "organization") + "." : "Everything is up to date.");
      }).catch(function (e) { toast(e.message, true); }).then(function () { busy(b, false); });
    };
    if (l.length) $("#backup-all").onclick = function () {
      var b = this; busy(b, true);
      post("/api/backup-all").then(function (r) { toast("Backed up " + plural(r.count, "organization") + "."); return refresh(); })
        .catch(function (e) { toast(e.message, true); }).then(function () { busy(b, false); });
    };
    var need = l.filter(needsYou), box = $("#attention");
    if (!need.length) { box.classList.add("hidden"); return; }
    box.classList.remove("hidden");
    box.innerHTML = icon("alert") + "<p><b>" + (need.length === 1 ? "1 organization needs" : need.length + " organizations need") + " you.</b> " +
      need.map(function (o) {
        return esc(o.name) + ": " + esc(o.route_fix ? "update its Cloudflare route to port " + o.port : o.status === "setup" ? "finish setting up" : (o.status_detail || "needs attention").toLowerCase());
      }).join(". ") + ".</p>" +
      '<div class="actions">' + need.map(function (o) { return '<button class="btn btn-outline btn-sm" data-open="' + esc(o.code) + '">Open ' + esc(o.name.split(" ")[0]) + "</button>"; }).join("") + "</div>";
  }

  function match(f) {
    return orgs().filter(function (o) {
      if (f === "archived") return o.status === "archived";
      if (o.status === "archived") return false;
      if (f === "running") return o.status === "running";
      if (f === "paused") return o.status === "paused" || o.status === "stopped";
      if (f === "attention") return needsYou(o);
      return true;
    });
  }
  function renderFilters() {
    var groups = [["active", "Active"], ["running", "Running"], ["paused", "Paused or stopped"], ["attention", "Needs you"], ["archived", "Archived"]];
    $("#filters").innerHTML = groups.map(function (g) {
      return '<button aria-pressed="' + (filter === g[0]) + '" data-filter="' + g[0] + '">' + g[1] + '<span class="n">' + match(g[0]).length + "</span></button>";
    }).join("");
  }
  function renderRows() {
    var q = $("#q").value.trim().toLowerCase();
    var list = match(filter).filter(function (o) { return !q || (o.name + " " + o.code + " " + o.address).toLowerCase().indexOf(q) >= 0; });
    var openMenuCode = $(".menu") ? $(".menu").dataset.code : null;
    $("#rows").innerHTML = list.map(function (o) {
      return '<tr data-code="' + esc(o.code) + '" tabindex="0"' + (drawer.code === o.code ? ' class="selected"' : "") + ">" +
        '<td class="c-org"><span class="org-name">' + esc(o.name) + '</span><br><span class="org-code">' + esc(o.code) + "</span></td>" +
        '<td class="c-status">' + statusChip(o) + "</td>" +
        '<td class="c-addr addr">' + esc(o.address) + "</td>" +
        '<td class="c-port muted">' + o.port + "</td>" +
        '<td class="c-version">' + esc(o.version) + (o.update_waiting ? '<span class="sub">Update waiting</span>' : "") + "</td>" +
        '<td class="c-backup muted">' + esc(o.last_backup ? when(o.last_backup) : "Not yet") + "</td>" +
        '<td class="c-actions row-actions"><button class="icon-btn" data-menu="' + esc(o.code) + '" aria-haspopup="menu" aria-label="Actions for ' + esc(o.name) + '">' + icon("more") + "</button></td></tr>";
    }).join("");
    var empty = $("#empty");
    empty.classList.toggle("hidden", list.length > 0);
    empty.innerHTML = orgs().length ? "<b>No organizations here</b>Try another filter or search."
      : "<b>No organizations yet</b>Press Onboard a team to create the first one.";
    if (openMenuCode) { var btn = $('[data-menu="' + openMenuCode + '"]'); if (btn) openMenu(btn, find(openMenuCode)); }
  }

  /* ---------------------------------------------------------------- host tab */
  function renderHost() {
    var h = S.host;
    var meter = function (label, pct, value) {
      var color = pct >= 85 ? "var(--bad)" : pct >= 70 ? "var(--orange)" : "var(--ok)";
      return '<div class="meter-row"><span>' + label + '</span><div class="meter" role="img" aria-label="' + pct + '%"><i style="width:' + Math.min(100, pct) + "%;background:" + color + '"></i></div><b>' + value + "</b></div>";
    };
    var row = function (name, chip, label, detail) { return '<div><span class="grow"><b>' + name + '</b><span class="sub">' + esc(detail) + '</span></span><span class="status s-' + chip + '">' + esc(label) + "</span></div>"; };
    var l = live(), up = l.filter(function (o) { return o.running; }).length, want = l.filter(function (o) { return o.want_running; }).length;
    var load = h.load == null ? null : Math.round(h.load * 100 / h.cpus);
    var tunnel = h.tunnel === true ? row("Cloudflare tunnel", "running", "Running", "cloudflared is running on this computer")
      : h.tunnel === false ? row("Cloudflare tunnel", "problem", "Not found", "cloudflared isn't running, so no address answers from outside")
      : row("Cloudflare tunnel", "stopped", "Unknown", "Couldn't check on this system");
    var alertsOn = S.alert_settings.email || S.alert_settings.phone;
    $("#tab-host").innerHTML = '<div class="grid2">' +
      '<div class="panel"><h2>Resources</h2><p>The computer every organization runs on. You get an alert before the disk fills.</p>' +
        meter("Disk", h.disk.percent, bytes(h.disk.used) + " of " + bytes(h.disk.total)) +
        (h.memory ? meter("Memory", h.memory.percent, bytes(h.memory.used) + " of " + bytes(h.memory.total)) : "") +
        (load != null ? meter("Processor", load, load + "% busy") : "") +
        meter("Backups", h.disk.total ? Math.max(1, Math.round(h.backups_bytes * 100 / h.disk.total)) : 0, bytes(h.backups_bytes)) + "</div>" +
      '<div class="panel"><h2>Services</h2><p>As of a few seconds ago.</p><div class="list-rows">' +
        tunnel +
        row("Organizations", up >= want ? "running" : "problem", up + " of " + l.length + " running", want > up ? plural(want - up, "organization") + " should be running and isn't" : "Restarted automatically if one stops") +
        row("Nightly backups", h.last_nightly ? "running" : "stopped", h.last_nightly ? "Ran" : "Not yet", h.last_nightly ? "Last run " + when(h.last_nightly + "T12:00:00", true).toLowerCase() + ", next at " + h.nightly_hour + ":00 AM" : "First run at " + h.nightly_hour + ":00 AM") +
        row("Alert email and texts", alertsOn ? "running" : "stopped", alertsOn ? "Set up" : "Not set up", alertsOn ? [S.alert_settings.email, S.alert_settings.phone].filter(Boolean).join(" and ") : "Add an address on the Alerts tab") +
      '</div></div><div class="panel"><h2>Computer</h2><p>For troubleshooting.</p><dl class="facts">' +
        "<dt>Name</dt><dd>" + esc(h.name) + "</dd>" +
        (h.started ? "<dt>Up since</dt><dd>" + esc(when(h.started)) + " (" + esc(since(h.started)) + ")</dd>" : "") +
        "<dt>System</dt><dd>" + esc(h.system) + "</dd>" +
        "<dt>Organizations folder</dt><dd>" + esc(h.home) + "</dd>" +
        "<dt>Console version</dt><dd>" + esc(h.console_version) + "</dd>" +
        "<dt>Console running since</dt><dd>" + esc(when(h.console_started)) + "</dd>" +
        "<dt>Console port</dt><dd>" + h.console_port + "</dd></dl></div>" +
      '<div class="panel"><h2>Administrator password</h2><p>Changing it signs you out everywhere else.</p><form id="pw-form" novalidate>' +
        '<label class="field"><span>Current password</span><input id="pw-cur" type="password" autocomplete="current-password"></label>' +
        '<label class="field"><span>New password</span><input id="pw-new" type="password" autocomplete="new-password"><small>At least 10 characters.</small></label>' +
        '<p class="err hidden" id="pw-err" role="alert"></p>' +
        '<button class="btn btn-outline btn-sm" id="pw-go">' + icon("key") + "Change password</button></form></div></div>";
    $("#pw-form").onsubmit = function (e) {
      e.preventDefault();
      var b = $("#pw-go"); busy(b, true); formError("#pw-err");
      post("/api/password", { current: $("#pw-cur").value, "new": $("#pw-new").value })
        .then(function () { $("#pw-cur").value = $("#pw-new").value = ""; toast("Password changed."); })
        .catch(function (err) { formError("#pw-err", err.message); })
        .then(function () { busy(b, false); });
    };
  }

  /* ---------------------------------------------------------------- activity tab */
  function renderActivity() {
    var sel = $("#act-filter"), pick = sel ? sel.value : "";
    var list = S.activity.filter(function (a) { return !pick || a.codes.indexOf(pick) >= 0; });
    $("#tab-activity").innerHTML = '<div class="panel"><div style="display:flex;gap:1rem;align-items:flex-end;flex-wrap:wrap;margin-bottom:0.5rem"><div style="flex:1 1 260px"><h2>Console activity</h2><p style="margin:0;color:var(--slate-600);font-size:0.93rem">Every change made here, and everything the console did on its own, newest first.</p></div>' +
      '<label style="flex:0 1 260px"><span class="sr-only">Organization</span><select class="select" id="act-filter"><option value="">All organizations</option>' +
      orgs().map(function (o) { return '<option value="' + esc(o.code) + '"' + (pick === o.code ? " selected" : "") + ">" + esc(o.name) + "</option>"; }).join("") + "</select></label></div>" +
      '<div class="list-rows">' + (list.length ? list.slice(0, 200).map(function (a) {
        return "<div><time>" + esc(when(a.when)) + '</time><span class="grow">' + esc(a.text) + '</span><span class="who">' + (a.who === "Console" ? "Automatic" : "By " + esc(a.who)) + "</span></div>";
      }).join("") : '<div class="muted">Nothing yet.</div>') + "</div></div>";
    $("#act-filter").onchange = renderActivity;
  }

  /* ---------------------------------------------------------------- alerts tab */
  function renderAlerts() {
    var s = S.alert_settings, smtp = s.smtp || {}, tw = s.twilio || {};
    var field = function (id, label, value, type, extra) {
      return '<label class="field"><span>' + label + '</span><input id="' + id + '" type="' + (type || "text") + '" value="' + esc(value || "") + '" autocomplete="off"' + (extra || "") + "></label>";
    };
    $("#tab-alerts").innerHTML = '<div class="grid2">' +
      '<div class="panel"><h2>Recent alerts</h2><p>What the console noticed, newest first.</p><div class="list-rows">' +
      (S.alerts.length ? S.alerts.map(function (a) {
        return "<div><time>" + esc(when(a.when)) + '</time><span class="grow">' + esc(a.text) +
          '<span class="sub">' + (a.sent && a.sent.length ? "Sent by " + esc(a.sent.join(" and ")) : "Shown here only") + "</span></span>" +
          (a.open ? '<button class="btn btn-outline btn-sm" data-handle="' + esc(a.id) + '">' + icon("check") + "Mark handled</button>" : '<span class="status s-archived">Handled</span>') + "</div>";
      }).join("") : '<div class="muted">No alerts.</div>') + "</div></div>" +
      '<div class="panel"><h2>Send alerts to</h2><p>Both get every alert you turn on below.</p><form id="al-form" novalidate>' +
        field("al-email", "Email", s.email, "email") + field("al-phone", "Mobile number for texts", s.phone, "tel") +
        '<details><summary>Email server</summary><div class="fields2">' +
          field("sm-host", "Server", smtp.host, "text", ' placeholder="smtp.gmail.com"') + field("sm-port", "Port", smtp.port, "text", ' inputmode="numeric" placeholder="587"') +
          field("sm-user", "Username", smtp.user) + field("sm-pass", "Password", "", "password", ' placeholder="' + (smtp.password_set ? "Saved. Type to replace" : "") + '"') +
          field("sm-from", "From address", smtp.from, "email") + "</div></details>" +
        '<details><summary>Text messages (Twilio)</summary><div class="fields2">' +
          field("tw-sid", "Account SID", tw.sid) + field("tw-token", "Auth token", "", "password", ' placeholder="' + (tw.token_set ? "Saved. Type to replace" : "") + '"') +
          field("tw-from", "From number", tw.from, "tel") + "</div></details>" +
        '<p class="err hidden" id="al-err" role="alert"></p>' +
        '<div class="quick" style="margin-top:1rem"><button class="btn btn-outline btn-sm" id="al-save">' + icon("check") + 'Save</button><button type="button" class="btn btn-outline btn-sm" id="al-test">Send a test alert</button></div></form>' +
        '<h2 class="next">Alert me when</h2><div>' +
        Object.keys(s.rule_labels).map(function (k) {
          return '<div class="toggle-row"><div class="txt"><b id="rule-' + k + '">' + esc(s.rule_labels[k]) + '</b></div><label class="switch"><input type="checkbox" data-rule="' + k + '" aria-labelledby="rule-' + k + '"' + (s.rules[k] ? " checked" : "") + "><i></i></label></div>";
        }).join("") + "</div></div></div>";
    $("#al-form").onsubmit = function (e) {
      e.preventDefault();
      var b = $("#al-save"); busy(b, true); formError("#al-err");
      post("/api/alerts/settings", {
        email: $("#al-email").value, phone: $("#al-phone").value,
        smtp: { host: $("#sm-host").value, port: $("#sm-port").value, user: $("#sm-user").value, password: $("#sm-pass").value, from: $("#sm-from").value },
        twilio: { sid: $("#tw-sid").value, token: $("#tw-token").value, from: $("#tw-from").value }
      }).then(function () { toast("Alert settings saved."); document.activeElement.blur(); return refresh(); })
        .then(renderAlerts)
        .catch(function (err) { formError("#al-err", err.message); })
        .then(function () { busy(b, false); });
    };
    $("#al-test").onclick = function () {
      var b = this; busy(b, true);
      post("/api/alerts/test").then(function (r) { toast("Test alert sent by " + r.sent.join(" and ") + "."); })
        .catch(function (e) { toast(e.message, true); }).then(function () { busy(b, false); });
    };
    $$("[data-rule]").forEach(function (box) {
      box.onchange = function () {
        var rules = {}; rules[box.dataset.rule] = box.checked;
        post("/api/alerts/settings", { rules: rules }).then(function () { toast(box.checked ? "Alert turned on." : "Alert turned off."); return refresh(); })
          .catch(function (e) { box.checked = !box.checked; toast(e.message, true); });
      };
    });
  }

  /* ---------------------------------------------------------------- row menu */
  function closeMenu() { var m = $(".menu"); if (m) m.remove(); }
  function openMenu(btn, o) {
    closeMenu();
    if (!o) return;
    var items = o.status === "archived"
      ? [["undo", "Restore", "unarchive"], ["file", "Download archive", "download"], null, ["trash", "Remove permanently\u2026", "remove", "danger"]]
      : [["external", "Open its site", "site"],
         o.running ? ["restart", "Restart", "restart"] : (o.paused ? null : ["play", "Start", "start"]),
         o.running && !o.paused ? ["stop", "Stop", "stop"] : null,
         o.paused ? ["play", "Resume", "resume"] : ["pause", "Pause\u2026", "pause"],
         ["backup", "Back up now", "backup"], ["undo", "Restore from a backup\u2026", "backups"], ["key", "Reset coach password", "reset-password"]]
        .filter(Boolean)
        .concat(o.update_waiting ? [["refresh", "Update to " + short(S.latest.sha), "update1"]] : [])
        .concat(o.previous_version ? [["restart", "Roll back to " + o.previous_version, "rollback"]] : [])
        .concat([null, ["archive", "Delete\u2026", "archive", "danger"]]);
    var menu = document.createElement("div");
    menu.className = "menu"; menu.setAttribute("role", "menu"); menu.dataset.code = o.code;
    menu.innerHTML = items.map(function (it) {
      return it ? '<button role="menuitem" class="' + (it[3] || "") + '" data-act="' + it[2] + '" data-code="' + esc(o.code) + '">' + icon(it[0]) + esc(it[1]) + "</button>" : "<hr>";
    }).join("");
    btn.parentNode.appendChild(menu);
    if (document.activeElement === btn || !document.activeElement || document.activeElement === document.body) $("button", menu).focus();
  }

  /* ---------------------------------------------------------------- actions */
  var DONE = {
    start: "{name} is running.", stop: "{name} is stopped.", restart: "{name} restarted.",
    resume: "{name} resumed and is back on the Log In list.", backup: "Backed up {name}.",
    "reset-password": "New one-time coach password made. It's on the details page.",
    unarchive: "{name} restored from the archive. Start it when you're ready."
  };
  function doAction(o, name, body, btn) {
    busy(btn, true);
    if (name === "restart" || name === "start" || name === "resume" || name === "reset-password") toast("Working on " + o.name + "\u2026");
    return post("/api/orgs/" + encodeURIComponent(o.code) + "/" + name, body || {})
      .then(function (r) {
        if (DONE[name]) toast(DONE[name].replace("{name}", o.name));
        return refresh().then(function () { return r; });
      })
      .then(function (r) {
        if (name === "reset-password" || name === "unarchive") { filter = name === "unarchive" ? "active" : filter; openOrg(o.code); }
        else if (drawer.mode === "org" && drawer.code === o.code) loadDetails(o.code);
        return r;
      })
      .catch(function (e) { toast(e.message, true); refresh().catch(function () {}); if (drawer.code === o.code) loadDetails(o.code); throw e; })
      .then(function (r) { busy(btn, false); return r; }, function (e) { busy(btn, false); throw e; });
  }

  function act(name, o, el) {
    closeMenu();
    if (!o) return;
    switch (name) {
      case "site": window.open(o.public_url || "http://127.0.0.1:" + o.port, "_blank", "noopener"); return;
      case "backups": openOrg(o.code, "bk-section"); return;
      case "restorebk": openRestore(o, el.dataset.bk, el.dataset.when); return;
      case "update1": runUpdate([o.code], true); return;
      case "pause": openPause(o); return;
      case "archive": openArchive(o, false); return;
      case "remove": openArchive(o, true); return;
      case "download": location.href = "/api/orgs/" + encodeURIComponent(o.code) + "/archive.zip"; return;
      case "downloadlog": location.href = "/api/orgs/" + encodeURIComponent(o.code) + "/log"; return;
      case "rollback":
        busy(el, true); toast("Rolling back " + o.name + "\u2026");
        post("/api/orgs/" + encodeURIComponent(o.code) + "/rollback").then(refresh).then(function () {
          var n = find(o.code); toast(o.name + " is back on " + (n ? n.version : "the previous version") + "."); if (drawer.code === o.code) loadDetails(o.code);
        }).catch(function (e) { toast(e.message, true); }).then(function () { busy(el, false); });
        return;
      case "editport": drawer.editPort = true; drawDetails(); var f = $("#pt-port"); if (f) { f.focus(); f.select(); } return;
      case "cancelport": drawer.editPort = false; drawDetails(); return;
      case "saveport":
        var port = $("#pt-port").value.trim();
        doAction(o, "port", { port: port }, el).then(function () {
          drawer.editPort = false; loadDetails(o.code);
          var n = find(o.code); toast(n && n.route_fix ? o.name + " is on port " + port + ". Now update its Cloudflare route." : o.name + " is on port " + port + ".");
        }, function () {});
        return;
      case "routefixed": doAction(o, "setup", { step: "route" }, el).then(function () { toast(o.public_url + " answered. The route works."); }, function () {}); return;
      case "editcontact": drawer.editContact = true; drawDetails(); $("#ct-name").focus(); return;
      case "canceledit": drawer.editContact = false; drawDetails(); return;
      case "savecontact":
        doAction(o, "contact", { name: $("#ct-name").value, role: $("#ct-role").value, email: $("#ct-email").value, phone: $("#ct-phone").value }, el)
          .then(function () { drawer.editContact = false; toast("Contact saved."); loadDetails(o.code); }, function () {});
        return;
      default: doAction(o, name, {}, el).catch(function () {});
    }
  }

  /* ---------------------------------------------------------------- drawer */
  var lastFocus = null;
  function showDrawer() {
    var d = $("#drawer"), s = $("#scrim");
    if (!d.hidden && d.classList.contains("on")) return;
    lastFocus = document.activeElement;
    d.hidden = false; s.classList.remove("hidden");
    requestAnimationFrame(function () { d.classList.add("on"); s.classList.add("on"); });
    setTimeout(function () { if (!d.contains(document.activeElement)) $("#drawer-close").focus(); }, 60);
  }
  function hideDrawer(quiet) {
    if (drawer.mode === "job" && drawer.job && drawer.job.status === "running" && !quiet) {
      toast("It keeps going in the background. Its result shows in Activity.");
    }
    var d = $("#drawer"), s = $("#scrim");
    d.classList.remove("on"); s.classList.remove("on");
    setTimeout(function () { if (!d.classList.contains("on")) { d.hidden = true; s.classList.add("hidden"); } }, 300);
    drawer = { mode: null, code: null, details: null, editPort: false, editContact: false, job: null };
    $$("tr.selected").forEach(function (r) { r.classList.remove("selected"); });
    if (lastFocus && document.body.contains(lastFocus) && !quiet) lastFocus.focus();
  }
  function openOrg(code, scrollTo) {
    drawer = { mode: "org", code: code, details: null, editPort: false, editContact: false, job: null };
    $$("#rows tr").forEach(function (r) { r.classList.toggle("selected", r.dataset.code === code); });
    var o = find(code);
    $("#drawer-title").textContent = o ? o.name : code;
    $("#drawer-sub").textContent = "";
    $("#drawer-body").innerHTML = '<p class="muted">Loading\u2026</p>';
    $("#drawer-foot").classList.add("hidden");
    showDrawer();
    loadDetails(code).then(function () {
      if (scrollTo) setTimeout(function () { var s = $("#" + scrollTo); if (s) s.scrollIntoView({ behavior: "smooth", block: "start" }); }, 350);
    });
  }
  function loadDetails(code, quiet) {
    return api("GET", "/api/orgs/" + encodeURIComponent(code)).then(function (d) {
      if (drawer.mode !== "org" || drawer.code !== code) return;
      drawer.details = d; drawDetails();
    }).catch(function (e) {
      if (drawer.mode === "org" && drawer.code === code && !quiet) {
        if (!find(code)) return hideDrawer(true);
        $("#drawer-body").innerHTML = '<p class="err">' + esc(e.message) + "</p>";
      }
    });
  }

  function copyBtn(value, label) { return '<button class="btn btn-ghost btn-sm" data-copy="' + esc(value) + '">' + icon("copy") + (label || "Copy") + "</button>"; }
  function copyline(label, value) { return '<div class="copyline"><span>' + label + "</span><code>" + esc(value) + "</code>" + copyBtn(value) + "</div>"; }
  function btn(act, code, ic, label, extra) { return '<button class="btn btn-outline btn-sm"' + (extra || "") + ' data-act="' + act + '" data-code="' + esc(code) + '">' + icon(ic) + label + "</button>"; }

  function drawDetails() {
    var o = drawer.details;
    if (!o) return;
    var scroll = $("#drawer-body").scrollTop;
    var c = esc(o.code), archived = o.status === "archived";
    $("#drawer-title").textContent = o.name;
    $("#drawer-sub").innerHTML = '<span class="status s-' + o.status + '">' + esc(o.status_label) + "</span>" + (o.status_detail ? ' <span class="muted">' + esc(o.status_detail) + "</span>" : "");
    var b = "";
    if (o.status === "problem") {
      b += '<div class="attention" style="margin-bottom:1.2rem">' + icon("alert") + "<p><b>" + esc(o.status_detail || "It needs attention") + ".</b> " +
        (o.want_running && !o.running ? "Press Start to try again, and check the log below for why it stopped." : "See Recent events and the log below.") + "</p></div>";
    }
    if (o.route_fix) {
      b += '<div class="attention" style="margin-bottom:1.2rem;flex-wrap:wrap">' + icon("alert") + '<p style="flex:1 1 260px"><b>Update the Cloudflare route.</b> ' + esc(o.address) + " still points to port " + o.route_fix + ", so visitors can't reach it until you change the route's service.</p>" +
        '<div style="flex-basis:100%;display:grid;gap:0.5rem">' + copyline("Service", "http://127.0.0.1:" + o.port) +
        "<div>" + btn("routefixed", o.code, "refresh", "Check the address") + "</div></div></div>";
    }
    if (o.one_time) {
      b += '<div class="section"><h3>One-time coach password</h3><div class="secret"><code>' + esc(o.one_time.password) + '</code><button class="btn btn-sm" data-copy="' + esc(o.one_time.password) + '">' + icon("copy") + "Copy</button></div>" +
        '<small class="muted">Username <b>' + esc(o.one_time.username) + "</b>. It works once; the coach chooses their own password right after.</small></div>";
    }
    if (o.status === "setup" || (!o.added_existing && !archived && ["route", "publish", "coach"].some(function (k) { return !o.setup[k]; }))) {
      b += '<div class="section"><h3>Finish setting up</h3>' + checklist(o) + "</div>";
    }
    b += '<div class="section"><h3>Quick actions</h3><div class="quick">' +
      (archived ? btn("unarchive", o.code, "undo", "Restore") + btn("download", o.code, "file", "Download archive")
        : btn("site", o.code, "external", "Open its site") +
          (o.paused ? btn("resume", o.code, "play", "Resume") : (o.running ? btn("restart", o.code, "restart", "Restart") + btn("pause", o.code, "pause", "Pause") : btn("start", o.code, "play", "Start"))) +
          (o.running && !o.paused ? btn("stop", o.code, "stop", "Stop") : "") +
          btn("backup", o.code, "backup", "Back up now") + btn("reset-password", o.code, "key", "Reset coach password")) +
      "</div></div>";
    b += '<div class="section"><h3>Details</h3><dl class="facts">' +
      "<dt>Code</dt><dd>" + c + "</dd>" +
      "<dt>Address</dt><dd>" + (o.public_url ? '<a href="' + esc(o.public_url) + '" target="_blank" rel="noopener">' + esc(o.public_url) + "</a>" : "Not set") + "</dd>" +
      "<dt>Short link</dt><dd>" + esc(o.short_link.replace(/^https:\/\//, "")) + "</dd>" +
      "<dt>Port</dt><dd>" + (drawer.editPort
        ? '<div style="display:flex;gap:0.5rem;flex-wrap:wrap;align-items:center"><input id="pt-port" class="inline-port" inputmode="numeric" value="' + o.port + '" aria-label="New port">' +
          '<button class="btn btn-primary btn-sm" data-act="saveport" data-code="' + c + '">Save</button><button class="btn btn-outline btn-sm" data-act="cancelport" data-code="' + c + '">Cancel</button></div>' +
          '<small id="pt-help" class="muted" style="display:block;font-weight:500;margin-top:0.3rem">It restarts on the new port. Then point its Cloudflare route there.</small>'
        : o.port + (archived ? "" : ' <button class="btn btn-ghost btn-sm" data-act="editport" data-code="' + c + '">Change</button>')) + "</dd>" +
      "<dt>Version</dt><dd>" + esc(o.version || "Unknown") + (o.update_waiting ? " (" + esc(short(S.latest.sha)) + " available)" : "") +
        (o.previous_version ? '<span class="sub">Was ' + esc(o.previous_version) + " before its last update</span>" : "") + "</dd>" +
      "<dt>Last backup</dt><dd>" + esc(o.last_backup ? when(o.last_backup) : "Not yet") + "</dd>" +
      "<dt>Program folder</dt><dd>" + esc(o.app_dir) + "</dd>" +
      "<dt>Data folder</dt><dd>" + esc(o.data_dir) + "</dd>" +
      (o.added ? "<dt>Added</dt><dd>" + esc(when(o.added, true)) + "</dd>" : "") +
      (o.paused ? "<dt>Visitor message</dt><dd>" + esc(o.paused.message || "Standard message") + "</dd>" : "") +
      "</dl>" + (!archived && (o.update_waiting || o.previous_version) ? '<div class="quick" style="margin-top:0.75rem">' +
        (o.update_waiting ? btn("update1", o.code, "refresh", "Update to " + esc(short(S.latest.sha))) : "") +
        (o.previous_version ? btn("rollback", o.code, "restart", "Roll back to " + esc(o.previous_version)) : "") + "</div>" : "") + "</div>";
    var ct = o.contact || {};
    b += '<div class="section"><h3>Contact</h3>' + (drawer.editContact
      ? '<div class="contact-form">' +
        '<label class="field"><span>Name</span><input id="ct-name" value="' + esc(ct.name) + '"></label>' +
        '<label class="field"><span>Role</span><input id="ct-role" value="' + esc(ct.role) + '" placeholder="Head coach, club president"></label>' +
        '<label class="field"><span>Email</span><input id="ct-email" type="email" value="' + esc(ct.email) + '"></label>' +
        '<label class="field"><span>Phone</span><input id="ct-phone" type="tel" value="' + esc(ct.phone) + '"></label>' +
        '<div class="quick"><button class="btn btn-primary btn-sm" data-act="savecontact" data-code="' + c + '">Save contact</button><button class="btn btn-outline btn-sm" data-act="canceledit" data-code="' + c + '">Cancel</button></div></div>'
      : (ct.name || ct.email || ct.phone
        ? '<dl class="facts"><dt>Name</dt><dd>' + esc(ct.name || "-") + (ct.role ? ' <span class="muted" style="font-weight:500">(' + esc(ct.role) + ")</span>" : "") + "</dd>" +
          (ct.email ? '<dt>Email</dt><dd><a href="mailto:' + esc(ct.email) + '">' + esc(ct.email) + "</a></dd>" : "") +
          (ct.phone ? '<dt>Phone</dt><dd><a href="tel:' + esc(ct.phone.replace(/[^0-9+]/g, "")) + '">' + esc(ct.phone) + "</a></dd>" : "") + "</dl>"
        : '<p class="muted">No contact yet. Add who to tell before you pause, update or restore.</p>') +
        '<div class="quick" style="margin-top:0.75rem"><button class="btn btn-outline btn-sm" data-act="editcontact" data-code="' + c + '">' + (ct.name ? "Edit contact" : "Add a contact") + "</button>" +
        (ct.email ? '<button class="btn btn-outline btn-sm" data-copy="' + esc(ct.email) + '">' + icon("copy") + "Copy email</button>" : "") + "</div>") + "</div>";
    b += '<div class="section"><h3>Recent events</h3><div class="log">' +
      (o.events.length ? o.events.map(function (e) { return "<div><time>" + esc(when(e.when)) + "</time><span>" + esc(e.text) + "</span></div>"; }).join("")
        : '<div><span class="none">Nothing unusual.</span></div>') + "</div>" +
      (o.log_tail.length ? '<details style="margin-top:0.6rem"><summary class="muted" style="cursor:pointer;font-weight:600">Last lines of its log</summary><pre class="log-tail">' + esc(o.log_tail.join("\n")) + "</pre></details>" : "") +
      '<div class="quick" style="margin-top:0.6rem">' + btn("downloadlog", o.code, "file", "Download the full log") + "</div></div>";
    b += '<div class="section" id="bk-section"><h3>Backups</h3><div class="log rows">' +
      (o.backups.length ? o.backups.slice(0, 10).map(function (k) {
        return "<div><time>" + esc(when(k.when)) + "</time><span>" + esc(k.label) + ' <span class="muted">' + esc(bytes(k.bytes)) + "</span></span>" +
          (archived ? "<span></span>" : '<button class="btn btn-ghost btn-sm" data-act="restorebk" data-bk="' + esc(k.name) + '" data-when="' + esc(k.when) + '" data-code="' + c + '">' + icon("undo") + "Restore\u2026</button>") + "</div>";
      }).join("") : '<div><span class="none">No backups yet. The first nightly backup runs at ' + S.host.nightly_hour + ":00 AM.</span></div>") +
      '</div><small class="muted" style="display:block;margin-top:0.5rem">Nightly backups are kept for 30 days. Backups made before an update, restore or delete are kept too.</small></div>';
    b += '<div class="section"><h3>Recent activity</h3><div class="log">' +
      (o.activity.length ? o.activity.slice(0, 8).map(function (a) { return "<div><time>" + esc(when(a.when)) + "</time><span>" + esc(a.text) + "</span></div>"; }).join("")
        : '<div><span class="none">Nothing yet.</span></div>') + "</div></div>";
    if (!archived) {
      b += '<div class="section"><h3>Delete</h3><div class="danger-zone"><p>Back up, stop and archive this organization. Its data is kept until you remove it.</p><button class="btn btn-outline btn-sm" style="color:var(--bad);border-color:#F2C4C7" data-act="archive" data-code="' + c + '">' + icon("archive") + "Delete\u2026</button></div></div>";
    } else {
      b += '<div class="section"><h3>Archive</h3><div class="danger-zone"><p>Archived ' + esc(when(o.archived.when, true).toLowerCase()) + ". " +
        (o.archived.folder ? "Kept in " + esc(o.archived.folder) + " until you remove it." : "Its own folders were left where they were.") +
        '</p><button class="btn btn-outline btn-sm" style="color:var(--bad);border-color:#F2C4C7" data-act="remove" data-code="' + c + '">' + icon("trash") + "Remove permanently\u2026</button></div></div>";
    }
    $("#drawer-body").innerHTML = b;
    $("#drawer-body").scrollTop = scroll;
    $("#drawer-foot").classList.add("hidden");
  }

  function checklist(o) {
    var item = function (key, title, desc, body) {
      var done = !!o.setup[key];
      return '<div class="check' + (done ? " done" : "") + '"><div class="check-head"><span class="box">' + (done ? icon("check") : "") +
        '</span><div><div class="check-title">' + title + "</div><p>" + desc + '</p></div></div><div class="check-body">' + body + "</div></div>";
    };
    var host = (o.public_url || "").replace(/^https?:\/\//, "").replace(/\/.*$/, ""), sub = host.split(".")[0], domain = host.split(".").slice(1).join(".");
    var note = "Your CutNine site is ready: " + o.short_link + " Username: " + (o.one_time ? o.one_time.username + ", one-time password: " + o.one_time.password : "coach") + ". You'll choose your own password when you first sign in.";
    return item("route", "Add the Cloudflare route", "In Cloudflare, open the host's tunnel, then Routes, then Add route, then Published application.",
        copyline("Subdomain", sub) + copyline("Domain", domain) + copyline("Service", "http://127.0.0.1:" + o.port) +
        '<div class="row">' + '<button class="btn btn-outline btn-sm" data-step="route">' + icon("refresh") + "Check the address</button></div>") +
      item("publish", "Publish the Log In list", esc(o.name) + " was added to the list in the website folder. Publish that folder so families can find it.",
        copyline("Short link", o.short_link.replace(/^https:\/\//, "")) +
        '<div class="row"><button class="btn btn-outline btn-sm" data-step="publish">' + icon("check") + "I published it</button></div>") +
      item("coach", "Send the coach their sign-in", "Copy a ready-to-send note with the short link and one-time password.",
        '<div class="row">' + copyBtn(note, "Copy the note").replace("btn-ghost", "btn-outline") + '<button class="btn btn-outline btn-sm" data-step="coach">' + icon("check") + "I sent it</button></div>");
  }

  /* ---------------------------------------------------------------- jobs */
  function runJob(jobId, title, sub, after) {
    drawer = { mode: "job", code: null, details: null, editPort: false, editContact: false, job: { id: jobId, status: "running" } };
    $("#drawer-title").textContent = title;
    $("#drawer-sub").textContent = sub || "";
    $("#drawer-foot").classList.add("hidden");
    $("#drawer-body").innerHTML = '<ol class="steps" id="job-steps"></ol><div id="job-result"></div>';
    showDrawer();
    var mine = drawer.job;
    (function tick() {
      api("GET", "/api/jobs/" + jobId).then(function (j) {
        if (drawer.job !== mine) return;
        mine.status = j.status;
        $("#job-steps").innerHTML = j.steps.map(function (s, i) {
          var cls = i < j.done ? "done" : i === j.done ? (j.status === "failed" ? "failed" : j.status === "running" ? "doing" : "done") : "";
          var mark = cls === "done" ? icon("check") : cls === "failed" ? icon("x") : "";
          return '<li class="' + cls + '"><span class="dot">' + mark + "</span>" + esc(s) + "</li>";
        }).join("");
        if (j.status === "running") return setTimeout(tick, 700);
        refresh().catch(function () {});
        if (j.status === "failed") {
          $("#job-result").innerHTML = '<div class="fail"><p><b>That didn\u2019t work.</b> ' + esc(j.error) + '</p><div class="quick"><button class="btn btn-outline btn-sm" id="job-close">Close</button></div></div>';
          $("#job-close").onclick = function () { hideDrawer(); };
          return;
        }
        if (after) after(j.result || {});
      }).catch(function (e) {
        if (drawer.job !== mine) return;
        $("#job-result").innerHTML = '<div class="fail"><p>' + esc(e.message) + "</p></div>";
      });
    })();
  }

  /* ---------------------------------------------------------------- onboarding */
  function slug(name) {
    var words = name.toLowerCase().replace(/[^a-z0-9 ]+/g, " ").split(/\s+/).filter(Boolean);
    var skip = ["the", "youth", "softball", "baseball", "club", "league", "little", "fastpitch", "select", "and", "of"];
    var keep = words.filter(function (w) { return skip.indexOf(w) < 0; });
    return (keep[0] || words[0] || "").slice(0, 40);
  }
  function checkFields(code, port, done) {
    var q = [];
    if (code != null) q.push("code=" + encodeURIComponent(code));
    if (port != null) q.push("port=" + encodeURIComponent(port));
    api("GET", "/api/check?" + q.join("&")).then(done).catch(function () {});
  }
  function openOnboard() {
    drawer = { mode: "onboard", code: null, details: null, editPort: false, editContact: false, job: null };
    var next = S.next_port, domain = S.domain;
    $("#drawer-title").textContent = "Onboard a team";
    $("#drawer-sub").textContent = "Creates the organization on this computer and starts it from the new organization template.";
    $("#drawer-body").innerHTML =
      '<form id="ob-form" novalidate>' +
      '<label class="field"><span>Organization name</span><input id="ob-name" placeholder="Westfield Youth Softball" autocomplete="off" maxlength="60"></label>' +
      '<label class="field"><span>Code</span><input id="ob-code" placeholder="westfield" autocomplete="off" spellcheck="false" maxlength="40"><small id="ob-code-help">Lowercase letters, numbers and hyphens. It becomes the address and the short link.</small></label>' +
      '<label class="field"><span>Port</span><input id="ob-port" inputmode="numeric" value="' + next + '" autocomplete="off" style="max-width:10rem"><small id="ob-port-help">' + next + " is the next free port. Type another to choose it yourself.</small></label>" +
      '<dl class="facts" style="margin:0.25rem 0 1.25rem"><dt>Address</dt><dd id="ob-addr">-</dd><dt>Short link</dt><dd id="ob-link">-</dd><dt>Folder</dt><dd id="ob-folder">-</dd></dl>' +
      '<label class="field"><span>Main contact (optional)</span><input id="ob-contact" placeholder="Head coach or club administrator" autocomplete="off"></label>' +
      '<label class="field"><span>Contact email (optional)</span><input id="ob-email" type="email" placeholder="coach@example.org" autocomplete="off"></label>' +
      '<label class="field"><span>Contact phone (optional)</span><input id="ob-phone" type="tel" placeholder="(555) 555-0100" autocomplete="off"><small>Shown on the details page so you know who to tell about pauses and updates.</small></label>' +
      '<p class="err hidden" id="ob-err" role="alert"></p>' +
      '<p class="muted" style="font-size:0.9rem">Already running an organization on this computer from its own folder? <button type="button" class="link-btn" id="ob-existing">Add it instead</button></p>' +
      "</form>";
    var foot = $("#drawer-foot");
    foot.classList.remove("hidden");
    foot.innerHTML = '<button class="btn btn-outline" id="ob-cancel">Cancel</button><button class="btn btn-primary" id="ob-go" disabled>' + icon("plus") + "Create organization</button>";
    var name = $("#ob-name"), code = $("#ob-code"), port = $("#ob-port"), touched = false, problems = { code: "x", port: "" }, timer = null;
    function update() {
      var c = code.value.trim();
      $("#ob-addr").textContent = c && !problems.code ? "https://" + c + "." + domain : "-";
      $("#ob-link").textContent = c && !problems.code ? domain + "/login/" + c + "/" : "-";
      $("#ob-folder").textContent = c && !problems.code ? S.home + "/" + c : "-";
      $("#ob-code-help").innerHTML = problems.code && c ? '<span class="err">' + esc(problems.code) + "</span>" : "Lowercase letters, numbers and hyphens. It becomes the address and the short link.";
      code.setAttribute("aria-invalid", problems.code && c ? "true" : "false");
      var pv = port.value.trim();
      $("#ob-port-help").innerHTML = problems.port ? '<span class="err">' + esc(problems.port) + "</span>" : (+pv === next ? pv + " is the next free port. Type another to choose it yourself." : "Port " + esc(pv) + " is free.");
      port.setAttribute("aria-invalid", problems.port ? "true" : "false");
      $("#ob-go").disabled = !(name.value.trim() && c && !problems.code && pv && !problems.port);
    }
    function check() {
      $("#ob-go").disabled = true;
      clearTimeout(timer);
      timer = setTimeout(function () {
        var c = code.value.trim(), p = port.value.trim();
        checkFields(c || null, p || null, function (r) { problems.code = c ? r.code : "x"; problems.port = p ? r.port : "Type a port."; update(); });
      }, 250);
    }
    port.addEventListener("input", check);
    name.addEventListener("input", function () { if (!touched) code.value = slug(name.value); check(); });
    code.addEventListener("input", function () { touched = true; check(); });
    $("#ob-cancel").onclick = function () { hideDrawer(); };
    $("#ob-existing").onclick = openExisting;
    $("#ob-go").onclick = function () {
      var b = this; busy(b, true); formError("#ob-err");
      var body = { name: name.value.trim(), code: code.value.trim(), port: port.value.trim(),
        contact: { name: $("#ob-contact").value.trim(), role: $("#ob-contact").value.trim() ? "Main contact" : "", email: $("#ob-email").value.trim(), phone: $("#ob-phone").value.trim() } };
      post("/api/orgs", body).then(function (r) {
        runJob(r.job, "Creating " + body.name, "This takes a few seconds.", function () {
          filter = "active";
          refresh().then(function () { openOrg(body.code); toast(body.name + " is running. Finish the three setup steps."); });
        });
      }).catch(function (err) { formError("#ob-err", err.message); busy(b, false); });
    };
    showDrawer();
    setTimeout(function () { name.focus(); }, 80);
  }

  function openExisting() {
    drawer = { mode: "existing", code: null, details: null, editPort: false, editContact: false, job: null };
    $("#drawer-title").textContent = "Add an organization that's already set up";
    $("#drawer-sub").textContent = "For one that runs from its own program folder with an instance.json. It stays in that folder; the console looks after it from now on.";
    $("#drawer-body").innerHTML = '<form id="ex-form" novalidate>' +
      '<label class="field"><span>Program folder</span><input id="ex-folder" placeholder="/home/you/cutnine-alpha" autocomplete="off" spellcheck="false"><small>The full path of the folder with app.py and instance.json in it.</small></label>' +
      '<label class="field"><span>Code</span><input id="ex-code" placeholder="alpha" autocomplete="off" spellcheck="false" maxlength="40"><small id="ex-code-help">Lowercase letters, numbers and hyphens. Use the code it already has on the Log In list, if it has one.</small></label>' +
      '<label class="field"><span>Main contact (optional)</span><input id="ex-contact" autocomplete="off"></label>' +
      '<label class="field"><span>Contact email (optional)</span><input id="ex-email" type="email" autocomplete="off"></label>' +
      '<p class="err hidden" id="ex-err" role="alert"></p></form>';
    var foot = $("#drawer-foot");
    foot.classList.remove("hidden");
    foot.innerHTML = '<button class="btn btn-outline" id="ex-back">Back</button><button class="btn btn-primary" id="ex-go">' + icon("plus") + "Add it</button>";
    $("#ex-back").onclick = openOnboard;
    $("#ex-go").onclick = function () {
      var b = this; busy(b, true); formError("#ex-err");
      var code = $("#ex-code").value.trim();
      post("/api/orgs/existing", { folder: $("#ex-folder").value.trim(), code: code,
        contact: { name: $("#ex-contact").value.trim(), email: $("#ex-email").value.trim() } })
        .then(function (r) { return refresh().then(function () { openOrg(r.code); toast(r.note || "Added. The console looks after it now.", !!r.note); }); })
        .catch(function (err) { formError("#ex-err", err.message); busy(b, false); });
    };
    setTimeout(function () { $("#ex-folder").focus(); }, 60);
  }

  /* ---------------------------------------------------------------- dialogs */
  var pauseOrg = null;
  function openPause(o) {
    pauseOrg = o;
    $("#pause-title").textContent = "Pause " + o.name;
    $("#pause-msg").value = ""; $("#pause-count").textContent = "0";
    $("#pause-form").how.value = "message";
    $("#pause-dlg").showModal();
  }
  $("#pause-msg").addEventListener("input", function () { $("#pause-count").textContent = this.value.length; });
  $("#pause-dlg").addEventListener("close", function () {
    if (this.returnValue !== "ok" || !pauseOrg) return;
    var o = pauseOrg, how = $("#pause-form").how.value;
    doAction(o, "pause", { how: how, message: $("#pause-msg").value.trim() }).then(function () {
      toast(how === "stop" ? o.name + " is paused and its app is stopped."
        : how === "maintenance" ? o.name + " is paused. Its maintenance page shows within a minute."
        : o.name + " is paused. Publish the website folder so the Log In page shows it.");
    }, function () {});
  });

  var archiveOrg = null, removing = false;
  function openArchive(o, remove) {
    archiveOrg = o; removing = !!remove;
    $("#archive-title").textContent = (remove ? "Remove " : "Delete ") + o.name;
    $("#archive-desc").textContent = remove
      ? (o.archived && o.archived.folder ? "This permanently removes its archived folder, data and backups. It can't be undone. Download the archive first if you might need it."
        : "This takes it off the console. Its own program and data folders are left where they are.")
      : "This takes the organization offline. Its data is kept, not destroyed.";
    $("#archive-list").classList.toggle("hidden", removing);
    $("#archive-label").textContent = "Type " + o.code + " to confirm";
    $("#archive-code").value = "";
    $("#archive-ok").disabled = true;
    $("#archive-ok").innerHTML = remove ? icon("trash") + "Remove permanently" : icon("archive") + "Back up and delete";
    $("#archive-dlg").showModal();
  }
  $("#archive-code").addEventListener("input", function () { $("#archive-ok").disabled = this.value.trim().toLowerCase() !== archiveOrg.code; });
  $("#archive-dlg").addEventListener("close", function () {
    if (this.returnValue !== "ok" || !archiveOrg) return;
    var o = archiveOrg, confirm = $("#archive-code").value.trim();
    if (removing) {
      return doAction(o, "remove", { confirm: confirm }).then(function () { hideDrawer(true); toast(o.name + " was removed permanently."); return refresh(); }, function () {});
    }
    post("/api/orgs/" + encodeURIComponent(o.code) + "/archive", { confirm: confirm }).then(function (r) {
      runJob(r.job, "Deleting " + o.name, "Its data is kept in the archive.", function () {
        refresh().then(function () { openOrg(o.code); toast(o.name + " was backed up and archived. Restore it from Archived."); });
      });
    }).catch(function (e) { toast(e.message, true); });
  });

  var restoreOrg = null, restoreName = "";
  function openRestore(o, name, whenIso) {
    restoreOrg = o; restoreName = name;
    $("#restore-title").textContent = "Restore " + o.name;
    $("#restore-desc").textContent = "Puts " + o.name + " back to how it was at " + when(whenIso).replace(/^(Today|Yesterday)/, function (m) { return m.toLowerCase(); }) + ".";
    $("#restore-label").textContent = "Type " + o.code + " to confirm";
    $("#restore-code").value = ""; $("#restore-ok").disabled = true;
    $("#restore-dlg").showModal();
  }
  $("#restore-code").addEventListener("input", function () { $("#restore-ok").disabled = this.value.trim().toLowerCase() !== restoreOrg.code; });
  $("#restore-dlg").addEventListener("close", function () {
    if (this.returnValue !== "ok" || !restoreOrg) return;
    var o = restoreOrg;
    post("/api/orgs/" + encodeURIComponent(o.code) + "/restore", { backup: restoreName, confirm: $("#restore-code").value.trim() }).then(function (r) {
      runJob(r.job, "Restoring " + o.name, "How it is now is backed up first.", function () {
        refresh().then(function () { openOrg(o.code); toast(o.name + " was restored. How it was just before is saved as a backup."); });
      });
    }).catch(function (e) { toast(e.message, true); });
  });

  function openUpdate() {
    var list = waiting();
    if (!list.length) return;
    $("#update-title").textContent = "Update to " + short(S.latest.sha);
    $("#update-desc").textContent = "Each organization is backed up right before it updates, and any of them can be rolled back afterward. " + plural(list.length, "organization") + " can update.";
    var healthy = list.filter(function (o) { return o.status === "running"; });
    var pick = (healthy.length ? healthy : list)[0];
    $("#update-test").innerHTML = list.map(function (o) { return '<option value="' + esc(o.code) + '"' + (o === pick ? " selected" : "") + ">" + esc(o.name) + "</option>"; }).join("");
    $("#update-form").how.value = list.length > 1 ? "test" : "all";
    $("#update-test-wrap").hidden = list.length < 2;
    $("#update-test").disabled = list.length < 2;
    $("#update-dlg").showModal();
  }
  $("#update-form").addEventListener("change", function () { $("#update-test").disabled = this.how.value !== "test"; });
  $("#update-dlg").addEventListener("close", function () {
    if (this.returnValue !== "ok") return;
    var list = waiting();
    if ($("#update-form").how.value === "test" && list.length > 1) runUpdate([$("#update-test").value], true);
    else runUpdate(list.map(function (o) { return o.code; }), false);
  });
  function runUpdate(codes, isTest) {
    post("/api/updates/run", { codes: codes }).then(function (r) {
      var first = find(codes[0]), version = short(S.latest.sha);
      var title = codes.length === 1 ? (isTest ? "Trying " + version + " on " : "Updating ") + first.name : "Updating " + plural(codes.length, "organization");
      runJob(r.job, title, "Each one is backed up first.", function () {
        refresh().then(function () {
          var rest = waiting(), o = find(codes[0]);
          $("#job-result").innerHTML = '<div class="result"><p><b>' + (codes.length === 1 ? esc(o.name) + " is on " + esc(o.version) + " and answering." : "All " + codes.length + " are on " + esc(version) + ".") + "</b> " +
            (isTest && rest.length ? "Open its site and look around. When you're happy, update the rest." : "Any of them can be rolled back from its menu.") + '</p><div class="quick">' +
            (codes.length === 1 ? btn("site", o.code, "external", "Open its site") : "") +
            (isTest && rest.length ? '<button class="btn btn-primary btn-sm" id="update-rest">' + icon("refresh") + "Update the other " + rest.length + "</button>" : "") +
            (codes.length === 1 && o.previous_version ? btn("rollback", o.code, "restart", "Roll back to " + esc(o.previous_version)) : "") + "</div></div>";
          var more = $("#update-rest");
          if (more) more.onclick = function () { runUpdate(waiting().map(function (x) { return x.code; }), false); };
        });
      });
    }).catch(function (e) { toast(e.message, true); });
  }

  /* ---------------------------------------------------------------- events */
  document.addEventListener("click", function (e) {
    var t = e.target.closest("button, tr");
    if (!t || t.disabled) { if (!e.target.closest(".menu")) closeMenu(); return; }
    var d = t.dataset;
    if (d.menu) { e.stopPropagation(); var m = $(".menu"); if (m && m.parentNode === t.parentNode) return closeMenu(); return openMenu(t, find(d.menu)); }
    if (d.act) { e.stopPropagation(); return act(d.act, drawer.details && drawer.details.code === d.code ? drawer.details : find(d.code), t); }
    if (d.tab) { tab = d.tab; closeMenu(); render(); window.scrollTo(0, 0); return; }
    if (d.handle) { busy(t, true); return post("/api/alerts/" + encodeURIComponent(d.handle) + "/handled").then(refresh).then(renderAlerts).then(function () { toast("Marked handled."); }).catch(function (err) { busy(t, false); toast(err.message, true); }); }
    if (d.filter) { filter = d.filter; return render(); }
    if (d.open) return openOrg(d.open);
    if (d.copy) {
      var done = function () { toast("Copied."); };
      if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(d.copy).then(done, function () { toast("Couldn't copy. Select the text instead.", true); });
      else { var ta = document.createElement("textarea"); ta.value = d.copy; document.body.appendChild(ta); ta.select(); try { document.execCommand("copy"); done(); } catch (x) { toast("Couldn't copy.", true); } ta.remove(); }
      return;
    }
    if (d.step && drawer.details) {
      var o = drawer.details;
      if (d.step === "route") { t.innerHTML = icon("refresh") + "Checking\u2026"; }
      return doAction(o, "setup", { step: d.step }, t).then(function () {
        var n = find(o.code), left = n ? ["route", "publish", "coach"].filter(function (k) { return !n.setup[k]; }).length : 0;
        toast(d.step === "route" ? o.public_url + " answered. The route works." : left ? "Step done. " + left + " to go." : o.name + " is fully set up.");
      }, function () {});
    }
    if (t.tagName === "TR" && d.code) { closeMenu(); return openOrg(d.code); }
    if (!t.closest(".menu")) closeMenu();
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { if ($("dialog[open]")) return; if ($(".menu")) return closeMenu(); if (!$("#drawer").hidden) return hideDrawer(); }
    if (e.key === "Enter" && e.target.tagName === "TR") openOrg(e.target.dataset.code);
  });
  $("#q").addEventListener("input", renderRows);
  $("#scrim").onclick = function () { hideDrawer(); };
  $("#drawer-close").onclick = function () { hideDrawer(); };
  $("#onboard-open").onclick = openOnboard;
  document.addEventListener("visibilitychange", function () { if (!document.hidden && pollTimer) refresh().catch(function () {}); });

  showSignin();
})();
