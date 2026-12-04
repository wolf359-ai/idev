(() => {
  const loginView = document.getElementById("login-view");
  const appView = document.getElementById("app-view");
  const loginForm = document.getElementById("login-form");
  const loginUsername = document.getElementById("login-username");
  const loginPassword = document.getElementById("login-password");
  const loginError = document.getElementById("login-error");
  const logoutBtn = document.getElementById("logout-btn");
  const sessionLabel = document.getElementById("session-label");

  const playerList = document.getElementById("player-list");
  const rosterCount = document.getElementById("roster-count");
  const main = document.getElementById("main");
  const emptyState = document.getElementById("empty-state");
  const addForm = document.getElementById("add-player-form");
  const addPlayerModal = document.getElementById("add-player-modal");
  const openAddPlayerBtn = document.getElementById("open-add-player");
  const cancelAdd = document.getElementById("cancel-add-player");
  const importForm = document.getElementById("import-roster-form");
  const statsModal = document.getElementById("stats-modal");
  const statsModalTitle = document.getElementById("stats-modal-title");
  const statsModalBody = document.getElementById("stats-modal-body");
  const closeStatsBtn = document.getElementById("close-stats");
  const kpiModal = document.getElementById("kpi-modal");
  const kpiModalTitle = document.getElementById("kpi-modal-title");
  const kpiModalBody = document.getElementById("kpi-modal-body");
  const rosterView = document.getElementById("roster-view");
  const rosterTabs = Array.from(rosterView.querySelectorAll(".admin-tab"));
  const teamsView = document.getElementById("teams-view");
  const teamsTabs = Array.from(teamsView.querySelectorAll(".admin-tab"));
  const playerLoginList = document.getElementById("player-login-list");
  const managePlayerList = document.getElementById("manage-player-list");
  const manageFilters = document.getElementById("manage-filters");
  const manageFilter = { sport: "", team: "" };
  const managePlayerCount = document.getElementById("manage-player-count");
  const cancelImport = document.getElementById("cancel-import-roster");
  const rosterFile = document.getElementById("roster-file");
  const rosterText = document.getElementById("roster-text");
  const rosterPreview = document.getElementById("roster-preview");
  const previewRosterButton = document.getElementById("preview-roster");
  const statsImportForm = document.getElementById("import-stats-form");
  const cancelStatsImport = document.getElementById("cancel-import-stats");
  const statsFile = document.getElementById("stats-file");
  const statsText = document.getElementById("stats-text");
  const statsPreview = document.getElementById("stats-preview");
  const previewStatsButton = document.getElementById("preview-stats");
  const staffForm = document.getElementById("add-staff-form");
  const staffList = document.getElementById("staff-list");
  const staffModal = document.getElementById("staff-modal");
  const openStaffBtn = document.getElementById("open-add-staff");
  const cancelStaff = document.getElementById("cancel-add-staff");
  const teamSummary = document.getElementById("team-summary");
  const teamModal = document.getElementById("team-modal");
  const teamForm = document.getElementById("team-form");
  const openTeamBtn = document.getElementById("open-team-info");
  const cancelTeam = document.getElementById("cancel-team-info");
  const drillModal = document.getElementById("drill-modal");
  const drillForm = document.getElementById("drill-form");
  const cancelDrill = document.getElementById("cancel-drill");
  const editPlayerModal = document.getElementById("edit-player-modal");
  const editPlayerForm = document.getElementById("edit-player-form");
  const cancelEditPlayer = document.getElementById("cancel-edit-player");
  const playerLoginModal = document.getElementById("player-login-modal");
  const playerLoginForm = document.getElementById("player-login-form");
  const playerLoginUsername = document.getElementById("player-login-username");
  const playerLoginPassword = document.getElementById("player-login-password");
  const cancelPlayerLogin = document.getElementById("cancel-player-login");
  const noteModal = document.getElementById("note-modal");
  const noteForm = document.getElementById("note-form");
  const noteInput = document.getElementById("note-input");
  const cancelNote = document.getElementById("cancel-note");
  const noteViewModal = document.getElementById("note-view-modal");
  const noteViewWhen = document.getElementById("note-view-when");
  const noteViewText = document.getElementById("note-view-text");
  const closeNoteView = document.getElementById("close-note-view");
  const brandTeam = document.getElementById("brand-team");
  const brandMeta = document.getElementById("brand-meta");
  const alarmBtn = document.getElementById("alarm-btn");
  const alarmBadge = document.getElementById("alarm-badge");
  const messageBtn = document.getElementById("message-btn");
  const messageBadge = document.getElementById("message-badge");
  const messageModal = document.getElementById("message-modal");
  const messageForm = document.getElementById("message-form");
  const messageAudience = document.getElementById("message-audience");
  const messageRecipientLabel = document.getElementById("message-recipient-label");
  const messageRecipient = document.getElementById("message-recipient");
  const messageBody = document.getElementById("message-body");
  const messageList = document.getElementById("message-list");
  const closeMessage = document.getElementById("close-message");
  let drillTargetId = null;
  let loginTargetId = null;
  let editTargetId = null;
  let noteTargetCategory = "focus";

  const state = {
    players: [],
    staff: [],
    team: {},
    alarms: [],
    messages: [],
    selectedId: null,
    detail: null,
    importReady: false,
    statsImportReady: false,
    role: null,
    player: null,
    csrf: null,
    accessLevel: "",
    can: { admin: false, content: false, view_all: false, family_view: false, family_edit: false },
  };

  // Full site access: coach or "Full" staff.
  function canAdmin() {
    return Boolean(state.can && state.can.admin);
  }

  // Ratings, notes, drills, alarms, and messages: admin or "Manager" staff.
  function canContent() {
    return Boolean(state.can && state.can.content);
  }

  // Family contacts: coaches and staff above Read-only see them; coach and
  // "Full" staff edit them.
  function canFamilyView() {
    return Boolean(state.can && state.can.family_view);
  }

  function canFamilyEdit() {
    return Boolean(state.can && state.can.family_edit);
  }

  // Anyone who cannot edit content (players and view-only staff) is read-only.
  function isReadOnly() {
    return !canContent();
  }

  function showError(message) {
    window.alert(message);
  }

  async function request(url, options) {
    const opts = options || {};
    const method = (opts.method || "GET").toUpperCase();
    const headers = {
      "Content-Type": "application/json",
      Accept: "application/json",
      ...(opts.headers || {}),
    };
    if (state.csrf && method !== "GET" && method !== "HEAD") {
      headers["X-CSRF-Token"] = state.csrf;
    }
    const response = await fetch(url, { credentials: "same-origin", ...opts, headers });
    let payload = {};
    try {
      payload = await response.json();
    } catch (_error) {
      payload = {};
    }
    if (response.status === 401) {
      handleSignedOut();
      throw new Error(payload.error || "Please sign in");
    }
    if (!response.ok) {
      throw new Error(payload.error || "Something went wrong");
    }
    return payload;
  }

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    const safeAttrs = attrs && typeof attrs === "object" ? attrs : {};
    Object.keys(safeAttrs).forEach((key) => {
      const value = safeAttrs[key];
      if (key === "className") {
        node.className = value;
      } else if (key === "style") {
        // CSP blocks style attributes; CSSOM assignment is allowed.
        node.style.cssText = value;
      } else if (key === "dataset") {
        Object.keys(value || {}).forEach((dataKey) => {
          node.dataset[dataKey] = value[dataKey];
        });
      } else if (key.slice(0, 2) === "on" && typeof value === "function") {
        node.addEventListener(key.slice(2).toLowerCase(), value);
      } else if (value !== undefined && value !== null && value !== false) {
        node.setAttribute(key, String(value));
      }
    });
    children.flat().forEach((child) => {
      if (child === null || child === undefined || child === false) {
        return;
      }
      node.append(child.nodeType ? child : document.createTextNode(String(child)));
    });
    return node;
  }

  const SVG_NS = "http://www.w3.org/2000/svg";

  function svgEl(tag, attrs, ...children) {
    const node = document.createElementNS(SVG_NS, tag);
    const safeAttrs = attrs && typeof attrs === "object" ? attrs : {};
    Object.keys(safeAttrs).forEach((key) => {
      const value = safeAttrs[key];
      if (key === "style") {
        node.style.cssText = value;
      } else if (value !== undefined && value !== null && value !== false) {
        node.setAttribute(key, String(value));
      }
    });
    children.flat().forEach((child) => {
      if (child === null || child === undefined || child === false) {
        return;
      }
      node.append(child.nodeType ? child : document.createTextNode(String(child)));
    });
    return node;
  }

  function jersey(player) {
    return player.number === null || player.number === undefined ? "" : `#${player.number}`;
  }

  function formatWhen(value) {
    if (!value) {
      return "";
    }
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) {
      return value;
    }
    return date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  }

  // Map a 1-5 score to a hue from red (0) to green (120).
  function scoreColor(score) {
    const clamped = Math.max(1, Math.min(5, Number(score) || 0));
    const hue = ((clamped - 1) / 4) * 120;
    return `hsl(${Math.round(hue)}, 70%, 45%)`;
  }

  function resetImportPreview() {
    state.importReady = false;
    rosterPreview.classList.add("hidden");
    rosterPreview.replaceChildren();
    previewRosterButton.textContent = "Preview roster";
  }

  function renderImportPreview(result) {
    const players = result.players || [];
    const skipped = result.skipped || [];
    rosterPreview.replaceChildren(...[
      el("strong", {}, `${players.length} player${players.length === 1 ? "" : "s"} ready`),
      players.length
        ? el(
            "ul",
            { className: "import-list" },
            players.map((player) =>
              el(
                "li",
                {},
                [player.number === null ? "" : `#${player.number}`, player.name, player.position]
                  .filter(Boolean)
                  .join(" · "),
              ),
            ),
          )
        : el("p", { className: "empty" }, "No new players found."),
      skipped.length
        ? el(
            "p",
            { className: "meta" },
            `${skipped.length} row${skipped.length === 1 ? "" : "s"} skipped: ${skipped
              .slice(0, 3)
              .map((item) => item.reason)
              .join("; ")}${skipped.length > 3 ? "…" : ""}`,
          )
        : null,
    ].filter(Boolean));
    rosterPreview.classList.remove("hidden");
    state.importReady = players.length > 0;
    previewRosterButton.textContent = state.importReady
      ? `Import ${players.length} player${players.length === 1 ? "" : "s"}`
      : "Preview roster";
  }

  function plural(count, word) {
    return `${count} ${word}${count === 1 ? "" : "s"}`;
  }

  function peopleCount(count) {
    return count === 1 ? "1 person" : `${count} people`;
  }

  function resetStatsImportPreview() {
    state.statsImportReady = false;
    statsPreview.classList.add("hidden");
    statsPreview.replaceChildren();
    previewStatsButton.textContent = "Preview stats";
  }

  function statsSummary(stats) {
    const parts = [];
    if ("gp" in stats) parts.push(`${stats.gp} GP`);
    if ("ab" in stats && "h" in stats) {
      const avg = stats.ab ? (stats.h / stats.ab).toFixed(3).replace(/^0/, "") : "—";
      parts.push(`${stats.h}-for-${stats.ab} (${avg})`);
    }
    if ("hr" in stats) parts.push(`${stats.hr} HR`);
    if ("rbi" in stats) parts.push(`${stats.rbi} RBI`);
    if ("e" in stats) parts.push(`${stats.e} E`);
    return parts.join(" · ");
  }

  function renderStatsImportPreview(result) {
    const matches = result.matches || [];
    const unmatched = result.unmatched || [];
    const notOnRoster = unmatched.filter((row) => row.reason === "Not on the roster");
    const mismatched = unmatched.filter((row) => row.reason !== "Not on the roster");
    const skipped = result.skipped || [];
    const columns = result.columns || [];
    statsPreview.replaceChildren(...[
      el("strong", {}, `${plural(matches.length, "player")} matched`),
      columns.length ? el("p", { className: "meta" }, `Columns: ${columns.join(", ")}`) : null,
      matches.length
        ? el(
            "ul",
            { className: "import-list" },
            matches.map((match) =>
              el(
                "li",
                {},
                el("span", {}, [jersey(match), match.player_name].filter(Boolean).join(" ")),
                match.rows > 1
                  ? el("span", { className: "meta" }, ` (${match.rows} rows combined)`)
                  : null,
                el("div", { className: "meta" }, statsSummary(match.stats)),
              ),
            ),
          )
        : el("p", { className: "empty" }, "No rows match players on the roster."),
      notOnRoster.length
        ? el(
            "p",
            { className: "meta" },
            `Not on roster (import them with Import roster first): ${notOnRoster
              .slice(0, 5)
              .map((row) => row.name)
              .join(", ")}${notOnRoster.length > 5 ? "…" : ""}`,
          )
        : null,
      mismatched.length
        ? el(
            "div",
            { className: "import-warning" },
            el("strong", {}, `${plural(mismatched.length, "row")} not matched — check the jersey number`),
            el(
              "ul",
              { className: "import-list" },
              mismatched.map((row) =>
                el(
                  "li",
                  {},
                  [jersey(row), row.name].filter(Boolean).join(" "),
                  el("div", { className: "meta" }, row.reason),
                ),
              ),
            ),
          )
        : null,
      skipped.length
        ? el(
            "p",
            { className: "meta" },
            `${plural(skipped.length, "row")} skipped: ${skipped
              .slice(0, 3)
              .map((item) => item.reason)
              .join("; ")}${skipped.length > 3 ? "…" : ""}`,
          )
        : null,
    ].filter(Boolean));
    statsPreview.classList.remove("hidden");
    state.statsImportReady = matches.length > 0;
    previewStatsButton.textContent = state.statsImportReady
      ? `Update ${plural(matches.length, "player")}`
      : "Preview stats";
  }

  // Rating colors shared with the skill dots: red (weak) to green (strong).
  const SCORE_COLORS = {
    1: "hsl(352, 85%, 60%)",
    2: "hsl(28, 90%, 58%)",
    3: "hsl(50, 92%, 56%)",
    4: "hsl(96, 62%, 52%)",
    5: "hsl(150, 72%, 50%)",
  };

  function scoreColor(value) {
    if (!value) return "#3a4757";
    const level = Math.max(1, Math.min(5, Math.round(value)));
    return SCORE_COLORS[level];
  }

  // "Shortstop · Second Base" when a secondary position is set, else just primary.
  function positionLabel(player) {
    const primary = player.position || "";
    const secondary = player.secondary_position || "";
    if (primary && secondary) return `${primary} · ${secondary}`;
    return primary || secondary;
  }

  // Week-over-week change in a player's average rating, as shown in the roster.
  function weekChangeView(change) {
    if (change === null || change === undefined) {
      return { cls: "flat", text: "", label: "No rating from a week ago" };
    }
    const value = Number(change) || 0;
    if (Math.abs(value) < 0.05) {
      return { cls: "flat", text: "", label: "No change since last week" };
    }
    const amount = Math.abs(value).toFixed(1);
    return value > 0
      ? { cls: "up", text: `\u25B2 ${amount}`, label: `Up ${amount} since last week` }
      : { cls: "down", text: `\u25BC ${amount}`, label: `Down ${amount} since last week` };
  }

  function renderRoster() {
    const roster = teamPlayers();
    rosterCount.textContent = roster.length ? ` \u00b7 ${roster.length}` : "";
    playerList.replaceChildren();
    if (!roster.length) {
      return;
    }
    let activeButton = null;
    roster.forEach((player) => {
      const badge = player.number === null || player.number === undefined ? "\u2014" : `#${player.number}`;
      const change = weekChangeView(player.week_change);
      const active = player.id === state.selectedId;
      const button = el(
        "button",
        {
          type: "button",
          className: "player-btn" + (active ? " active" : ""),
          "aria-current": active ? "true" : undefined,
          title: `${player.name}${player.position ? ` \u00b7 ${player.position}` : ""} \u2014 ${change.label}`,
          onClick: () => selectPlayer(player.id),
        },
        el("span", { className: "player-num" }, badge),
        el("span", { className: "player-name" }, player.name),
        el(
          "span",
          { className: `player-delta ${change.cls}` },
          el("span", { "aria-hidden": "true" }, change.text),
          el("span", { className: "sr-only" }, change.label),
        ),
      );
      if (active) {
        activeButton = button;
      }
      playerList.append(el("li", {}, button));
    });
    if (activeButton && playerList.scrollWidth > playerList.clientWidth) {
      activeButton.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }

  async function loadStaff() {
    // Coaches and staff can browse the roster; players cannot.
    if (state.role === "player" || !state.role) {
      return;
    }
    const data = await request("/api/staff");
    state.staff = data.staff || [];
    renderStaff();
    renderBrandMeta();
  }

  function staffLoginText(member) {
    if (member.username) return member.username;
    return member.has_password ? "Their name" : "No login";
  }

  function staffTable(members) {
    const head = el(
      "tr",
      {},
      ["Name", "Role", "Contact", "Login", "Access"].map((label) => el("th", { scope: "col" }, label)),
      el("th", { scope: "col" }, el("span", { className: "sr-only" }, "Actions")),
    );
    const rows = members.map((member) => {
      const row = el(
        "tr",
        {
          className: "staff-row",
          tabIndex: 0,
          title: "Right-click for actions",
          onContextmenu: (e) => {
            e.preventDefault();
            staffMenu(member, row, e.clientX, e.clientY);
          },
          onDblclick: () => openStaffModal(member),
          onKeydown: (e) => {
            if (e.target !== row) return;
            if (e.key === "Enter") openStaffModal(member);
            if (e.key === "ContextMenu" || (e.shiftKey && e.key === "F10")) {
              e.preventDefault();
              const box = row.getBoundingClientRect();
              staffMenu(member, row, box.left + 24, box.bottom);
            }
          },
        },
        el("td", { className: "staff-name" }, el("strong", {}, member.name)),
        el("td", {}, member.role || "—"),
        el("td", { className: "staff-contact" }, member.contact || "—"),
        el("td", { className: member.username || member.has_password ? "" : "meta" }, staffLoginText(member)),
        el("td", {}, member.access_level ? el("span", { className: "staff-access" }, member.access_level) : "—"),
        el(
          "td",
          {},
          el(
            "button",
            {
              type: "button",
              className: "icon-btn staff-more",
              "aria-label": `Actions for ${member.name}`,
              "aria-haspopup": "menu",
              title: "More actions",
              onClick: (e) => {
                const box = e.currentTarget.getBoundingClientRect();
                staffMenu(member, row, box.right - 220, box.bottom + 4);
              },
            },
            menuIcon("more"),
          ),
        ),
      );
      return row;
    });
    return el("div", { className: "table-wrap" }, el("table", { className: "data-table staff-table" }, el("thead", {}, head), el("tbody", {}, rows)));
  }

  const STAFF_LEVELS = ["Full", "Manager", "Assistant", "Read-only"];

  function staffMenu(member, row, x, y) {
    const login = Boolean(member.has_password);
    const groups = [
      {
        label: "Details",
        items: [
          { label: "Edit details", icon: "edit", action: () => openStaffModal(member) },
          member.contact ? { label: "Copy email or phone", icon: "copy", action: () => copyText(member.contact) } : null,
        ].filter(Boolean),
      },
      {
        label: "Access level",
        items: STAFF_LEVELS.map((level) => ({
          label: level === member.access_level ? `${level} (current)` : level,
          icon: level === member.access_level ? "check" : "key",
          action: () => updateStaffAccess(member, level),
        })),
      },
      {
        label: "Sign-in",
        items: login
          ? [
              { label: "Change password", icon: "key", action: () => openStaffModal(member, "staff-password") },
              { label: "Revoke sign-in access", icon: "resetLogin", danger: true, action: () => clearStaffPassword(member) },
            ]
          : [{ label: "Give sign-in access", icon: "key", action: () => openStaffModal(member, member.username ? "staff-password" : "staff-username") }],
      },
      { label: "Remove", items: [{ label: "Remove from staff", icon: "delete", danger: true, action: () => removeStaff(member) }] },
    ];
    const sub = [member.role, member.username ? `Login: ${member.username}` : login ? "Login: their name" : "No login"].filter(Boolean).join(" · ");
    showContextMenu({ title: member.name, sub, groups, row, x, y });
  }

  function staffGroup(title, tag, members, emptyText) {
    return el(
      "section",
      { className: "staff-group" },
      el(
        "div",
        { className: "staff-group-head" },
        el("h5", {}, title),
        tag ? el("span", { className: "sport-tag" }, tag) : null,
        el("span", { className: "meta" }, plural(members.length, "staff member")),
      ),
      members.length ? staffTable(members) : el("p", { className: "meta staff-empty" }, emptyText),
    );
  }

  // One table per team. Staff limited to some teams appear under each of them;
  // staff with no team limit can see every team, so they get their own table.
  function renderStaff() {
    if (!staffList) {
      return;
    }
    if (!state.staff.length) {
      staffList.replaceChildren(el("p", { className: "staff-empty meta" }, "No staff added yet."));
      return;
    }
    const byName = (a, b) => String(a.name).localeCompare(String(b.name));
    const teamIds = (member) => (Array.isArray(member.team_ids) ? member.team_ids : []).filter((id) => teamById(id));
    if (shell.teams.length < 2) {
      const team = shell.teams[0];
      staffList.replaceChildren(staffGroup(team ? team.name : "Staff", team ? team.sport : "", [...state.staff].sort(byName), ""));
      return;
    }
    const groups = shell.teams.map((team) =>
      staffGroup(
        team.name,
        team.sport,
        state.staff.filter((member) => teamIds(member).includes(team.id)).sort(byName),
        "No staff assigned to this team yet.",
      ),
    );
    const everyTeam = state.staff.filter((member) => !teamIds(member).length).sort(byName);
    if (everyTeam.length) groups.push(staffGroup("All teams", "", everyTeam, ""));
    staffList.replaceChildren(...groups);
  }

  async function removeStaff(member) {
    if (!window.confirm(`Remove ${member.name} from staff?`)) {
      return;
    }
    try {
      await request(`/api/staff/${encodeURIComponent(member.id)}`, { method: "DELETE" });
      await loadStaff();
    } catch (error) {
      showError(error.message);
    }
  }

  async function updateStaffAccess(member, level) {
    if (level === member.access_level) {
      return;
    }
    try {
      await request(`/api/staff/${encodeURIComponent(member.id)}`, {
        method: "PUT",
        body: JSON.stringify({ access_level: level }),
      });
      await loadStaff();
    } catch (error) {
      showError(error.message);
    }
  }

  async function clearStaffPassword(member) {
    if (!window.confirm(`Revoke ${member.name}'s sign-in? They're signed out now and can't sign in until you set a new password.`)) {
      return;
    }
    try {
      await request(`/api/staff/${encodeURIComponent(member.id)}/password`, {
        method: "DELETE",
      });
      await loadStaff();
    } catch (error) {
      showError(error.message);
    }
  }

  // ---------- Coach alarms + messages (header bell / envelope) ----------
  function showDialog(modal) {
    if (!modal) return;
    if (typeof modal.showModal === "function") {
      modal.showModal();
    } else {
      modal.setAttribute("open", "");
    }
  }

  function hideDialog(modal) {
    if (!modal) return;
    if (modal.open) {
      modal.close();
    } else {
      modal.removeAttribute("open");
    }
  }

  function unreadCount(items) {
    return (items || []).filter((item) => item && item.read === false).length;
  }

  function setBadge(badge, count) {
    if (!badge) return;
    if (count > 0) {
      badge.textContent = count > 99 ? "99+" : String(count);
      badge.classList.remove("hidden");
    } else {
      badge.classList.add("hidden");
    }
  }

  function newAckCount() {
    return (state.alarms || []).reduce((sum, alarm) => sum + (alarm.acks || []).filter((ack) => ack.new).length, 0);
  }

  // Players have an unread inbox; coaches see new reminder acknowledgements on the bell.
  function renderCommBadges() {
    if (state.role === "player") {
      setBadge(alarmBadge, unreadCount(state.alarms));
      setBadge(messageBadge, unreadCount(state.messages));
    } else {
      setBadge(alarmBadge, newAckCount());
      setBadge(messageBadge, 0);
    }
    if (state.role) {
      renderSide();
    }
  }

  function showCommIcons() {
    if (!alarmBtn || !messageBtn) return;
    const show = Boolean(state.role);
    alarmBtn.classList.toggle("hidden", !show);
    messageBtn.classList.toggle("hidden", !show);
  }

  let alarmPoll = 0;

  async function loadAlarms() {
    if (!state.role) return;
    try {
      const data = await request("/api/alarms");
      state.alarms = data.alarms || [];
    } catch (_error) {
      state.alarms = [];
    }
    renderCommBadges();
    if (shell.view === "alarms" && !pageView.contains(document.activeElement)) renderAlarmsPage();
  }

  async function loadMessages() {
    if (!state.role) return;
    try {
      const data = await request("/api/messages");
      state.messages = data.messages || [];
      state.delivery = data.delivery || { email: false, text: false };
    } catch (_error) {
      state.messages = [];
    }
    renderCommBadges();
    if (shell.view === "messages") renderMessagesPage();
    else if (shell.view === "home" && !isPlayerView() && !board.posting && !(document.activeElement && document.activeElement.classList.contains("board-input"))) renderHome();
  }

  const ALARM_TEMPLATES = [
    ["Practice reminder", "Reminder: practice tomorrow. Please arrive 15 minutes early with your glove, cleats and water."],
    ["Game day", "Game day! Arrive 45 minutes before first pitch in full uniform."],
    ["Forms due", "Please turn in any missing forms (medical release, waiver) before the next practice."],
    ["Payment due", "A friendly reminder that team fees are due. Reach out if you have any questions."],
    ["Bring gear", "Don't forget to bring your uniform, helmet and water bottle."],
    ["Volunteer ask", "We still need volunteers for the snack stand and scorekeeping. Reply to the coaches if you can help."],
    ["Staff meeting", "Staff meeting before the next practice. Please be there 30 minutes early."],
  ];
  const ALARM_LEADS = [
    ["120", "2 hours before"],
    ["1440", "1 day before"],
    ["2880", "2 days before"],
    ["10080", "1 week before"],
  ];
  const ALARM_FOLLOW_UPS = [["0", "Don't follow up"], ["1", "After 1 day"], ["2", "After 2 days"], ["3", "After 3 days"], ["7", "After 1 week"]];
  const alarmUi = {
    audience: "all", teamId: "", picked: new Set(), pickSearch: "", pickedStaff: new Set(), staffSearch: "", pickedContacts: new Set(), contactSearch: "",
    text: "", eventId: "", when: "now", at: "", lead: "1440", repeat: "", until: "", ack: true, followUp: "2", notify: false,
    filter: "all", status: "", error: "", busy: false,
  };

  function alarmAudienceOptions() {
    return [
      ["all", "Every team: players and families"],
      ["team", "One team: players and families"],
      ["players", "Hand-picked players and families"],
      ["staff", "All coaches and staff"],
      ["staff_members", "Hand-picked coaches and staff"],
      ["contacts", "Other contacts (email or text only)"],
    ];
  }

  function alarmEventStart(ev) {
    return new Date(`${ev.date}T${ev.all_day || !ev.start_time ? "08:00" : ev.start_time}`);
  }

  function alarmUpcomingEvents() {
    const now = Date.now();
    const horizon = now + 60 * 86400000;
    return (shell.events || [])
      .filter((ev) => !ev.cancelled && alarmEventStart(ev).getTime() > now && alarmEventStart(ev).getTime() < horizon)
      .sort((a, b) => alarmEventStart(a) - alarmEventStart(b))
      .slice(0, 40);
  }

  function alarmEventLine(ev) {
    const day = parseYmd(ev.date).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
    return [ev.title, `${day} ${eventTimeLabel(ev)}`, ev.location].filter(Boolean).join(" · ");
  }

  function alarmSendAt() {
    if (alarmUi.when === "later") return alarmUi.at ? new Date(alarmUi.at) : null;
    if (alarmUi.when === "before") {
      const ev = shell.events.find((e) => e.id === alarmUi.eventId);
      return ev ? new Date(alarmEventStart(ev).getTime() - Number(alarmUi.lead) * 60000) : null;
    }
    return null;
  }

  function localInputValue(d) {
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function alarmRerender() {
    if (shell.view === "alarms") renderAlarmsPage();
  }

  function alarmComposer() {
    const delivery = state.delivery || { email: false, text: false };
    const anyChannel = delivery.email || delivery.text;
    const contactsOnly = alarmUi.audience === "contacts";
    const staffAudience = alarmUi.audience === "staff" || alarmUi.audience === "staff_members";
    if (contactsOnly && !fam.loaded) loadFamily().then(alarmRerender);
    const audience = el(
      "select",
      { "aria-label": "Remind", onChange: (e) => { alarmUi.audience = e.target.value; alarmRerender(); } },
      alarmAudienceOptions().map(([v, label]) => el("option", { value: v, selected: alarmUi.audience === v }, label)),
    );
    let picker = null;
    if (alarmUi.audience === "team") {
      if (!alarmUi.teamId && shell.teams.length) alarmUi.teamId = shell.teams[0].id;
      picker = el("label", {}, "Team", el("select", { onChange: (e) => (alarmUi.teamId = e.target.value) }, shell.teams.map((t) => el("option", { value: t.id, selected: t.id === alarmUi.teamId }, `${t.name} (${t.sport})`))));
    } else if (alarmUi.audience === "players") {
      picker = recipientPicker({ label: "Players", items: state.players || [], picked: alarmUi.picked, searchKey: "pickSearch", sub: (p) => (teamById(p.team_id) || {}).name || "", ui: alarmUi, rerender: alarmRerender });
    } else if (alarmUi.audience === "staff_members") {
      picker = recipientPicker({ label: "Staff", items: state.staff || [], picked: alarmUi.pickedStaff, searchKey: "staffSearch", sub: (m) => [m.role, m.contact ? "" : "no email or phone on file"].filter(Boolean).join(" · "), empty: "No staff yet. Add them on Team & Staff.", ui: alarmUi, rerender: alarmRerender });
    } else if (contactsOnly) {
      const reachable = (fam.contacts || []).filter((c) => c.email || c.phone);
      picker = recipientPicker({
        label: "Contacts",
        items: reachable,
        picked: alarmUi.pickedContacts,
        searchKey: "contactSearch",
        sub: (c) => [c.kind === "outside" ? c.category || "Outside contact" : "Family", c.email || c.phone].filter(Boolean).join(" · "),
        empty: fam.loaded ? "No contacts with an email or phone yet. Add them on Contacts." : "Loading contacts…",
        ui: alarmUi,
        rerender: alarmRerender,
      });
    }
    const templates = el(
      "div",
      { className: "alarm-templates", role: "group", "aria-label": "Start from a template" },
      el("span", { className: "meta" }, "Start from:"),
      ALARM_TEMPLATES.map(([label, text]) => el("button", { type: "button", className: "chip", onClick: () => { alarmUi.text = text; if (label === "Staff meeting") alarmUi.audience = "staff"; alarmRerender(); } }, label)),
    );
    const events = alarmUpcomingEvents();
    if (alarmUi.eventId && !events.some((e) => e.id === alarmUi.eventId)) alarmUi.eventId = "";
    if (!alarmUi.eventId && alarmUi.when === "before") alarmUi.when = "now";
    const eventSelect = el(
      "select",
      {
        "aria-label": "About an event",
        onChange: (e) => {
          alarmUi.eventId = e.target.value;
          const ev = events.find((x) => x.id === alarmUi.eventId);
          if (ev && !alarmUi.text.trim()) alarmUi.text = `Reminder: ${alarmEventLine(ev)}.`;
          if (ev && alarmUi.when === "now") alarmUi.when = "before";
          alarmRerender();
        },
      },
      el("option", { value: "" }, events.length ? "Not about a specific event" : "No upcoming events on the schedule"),
      events.map((ev) => el("option", { value: ev.id, selected: ev.id === alarmUi.eventId }, `${alarmEventLine(ev)}${shell.teams.length > 1 ? ` (${teamShort(ev.team_id)})` : ""}`)),
    );
    const text = el("textarea", {
      rows: "3",
      maxlength: "500",
      placeholder: "e.g. Picture day is Saturday. Wear your home jersey.",
      "aria-label": "Reminder",
      onInput: (e) => {
        alarmUi.text = e.target.value;
        const count = pageView.querySelector(".alarm-count");
        if (count) count.textContent = `${e.target.value.length} / 500`;
      },
    });
    text.value = alarmUi.text;
    const whenSelect = el(
      "select",
      { "aria-label": "When", onChange: (e) => { alarmUi.when = e.target.value; if (alarmUi.when === "later" && !alarmUi.at) alarmUi.at = localInputValue(new Date(Date.now() + 86400000)); alarmRerender(); } },
      [["now", "Send now"], ["later", "Pick a date and time"], ...(alarmUi.eventId ? [["before", "Before the event"]] : [])].map(([v, label]) => el("option", { value: v, selected: alarmUi.when === v }, label)),
    );
    let whenExtra = null;
    if (alarmUi.when === "later") {
      whenExtra = el("input", { type: "datetime-local", "aria-label": "Send at", value: alarmUi.at, min: localInputValue(new Date()), onChange: (e) => { alarmUi.at = e.target.value; alarmRerender(); } });
    } else if (alarmUi.when === "before") {
      whenExtra = el("select", { "aria-label": "How long before", onChange: (e) => { alarmUi.lead = e.target.value; alarmRerender(); } }, ALARM_LEADS.map(([v, label]) => el("option", { value: v, selected: alarmUi.lead === v }, label)));
    }
    const sendAt = alarmSendAt();
    const whenNote = sendAt
      ? sendAt.getTime() <= Date.now()
        ? "That time has already passed, so it goes out right away."
        : `Goes out ${sendAt.toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}.`
      : "";
    const repeatSelect = el(
      "select",
      { "aria-label": "Repeat", onChange: (e) => { alarmUi.repeat = e.target.value; if (alarmUi.repeat && !alarmUi.until) { const d = new Date(Date.now() + 28 * 86400000); alarmUi.until = localInputValue(d).slice(0, 10); } alarmRerender(); } },
      [["", "Just once"], ["day", "Every day"], ["week", "Every week"]].map(([v, label]) => el("option", { value: v, selected: alarmUi.repeat === v }, label)),
    );
    const untilInput = alarmUi.repeat
      ? el("label", {}, "Until", el("input", { type: "date", value: alarmUi.until, min: localInputValue(new Date()).slice(0, 10), onChange: (e) => (alarmUi.until = e.target.value) }))
      : null;
    const ack = el("input", { type: "checkbox", checked: alarmUi.ack && !contactsOnly, disabled: contactsOnly, onChange: (e) => { alarmUi.ack = e.target.checked; alarmRerender(); } });
    const followUp = alarmUi.ack && !contactsOnly
      ? el("label", {}, "If they haven't acknowledged", el("select", { onChange: (e) => (alarmUi.followUp = e.target.value) }, ALARM_FOLLOW_UPS.map(([v, label]) => el("option", { value: v, selected: alarmUi.followUp === v }, label))))
      : null;
    const notify = el("input", { type: "checkbox", checked: contactsOnly ? anyChannel : alarmUi.notify && anyChannel, disabled: !anyChannel || contactsOnly, onChange: (e) => (alarmUi.notify = e.target.checked) });
    const reach = staffAudience
      ? "Goes to the email or phone on each staff member's record."
      : contactsOnly
        ? "Contacts don't sign in, so this reminder only goes by email or text."
        : "Goes to family contacts who opted in to email or texts.";
    const channelNote = anyChannel
      ? `${reach}${!delivery.email ? " Email isn't set up yet." : ""}${!delivery.text ? " Texting isn't set up yet." : ""}`
      : "Email and texting aren't set up yet.";
    const statusEl = alarmUi.status ? el("p", { className: "meta store-note", role: "status" }, alarmUi.status) : null;
    const errorEl = alarmUi.error ? el("p", { className: "form-error", role: "alert" }, alarmUi.error) : null;
    alarmUi.status = "";
    alarmUi.error = "";
    const scheduled = Boolean(sendAt && sendAt.getTime() > Date.now());
    return el(
      "section",
      { className: "card store-section alarm-compose" },
      el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "New reminder"), el("p", { className: "meta" }, "Remind players, families, coaches, staff or anyone in Contacts. Schedule it, repeat it, and follow up with whoever hasn't answered."))),
      statusEl,
      templates,
      el(
        "div",
        { className: "form alarm-form" },
        el("div", { className: "alarm-col" },
          el("label", {}, "Remind", audience),
          picker,
          el("label", {}, el("span", { className: "msg-label-row" }, "Reminder", el("span", { className: "meta alarm-count" }, `${alarmUi.text.length} / 500`)), text),
          el("label", {}, "About an event", eventSelect),
        ),
        el("div", { className: "alarm-col alarm-options" },
          el("div", { className: "alarm-when" }, el("label", {}, "When", whenSelect), whenExtra),
          whenNote ? el("p", { className: "meta alarm-when-note" }, whenNote) : null,
          el("div", { className: "alarm-when" }, el("label", {}, "Repeat", repeatSelect), untilInput),
          el("label", { className: "check-row" + (contactsOnly ? " disabled" : "") }, ack, el("span", {}, "Ask them to acknowledge it", el("span", { className: "meta msg-notify-note" }, contactsOnly ? "Contacts can't acknowledge because they don't sign in." : "You'll see who acknowledged and who hasn't."))),
          followUp,
          el("label", { className: "check-row msg-notify" + (anyChannel && !contactsOnly ? "" : " disabled") }, notify, el("span", {}, "Also email or text it", el("span", { className: "meta msg-notify-note" }, channelNote, anyChannel ? null : deliverySetupLink()))),
        ),
      ),
      errorEl,
      el("div", { className: "row modal-actions" }, el("button", { type: "button", className: "btn btn-primary", disabled: alarmUi.busy, onClick: submitAlarm }, shellIcon(scheduled ? "clock" : "bell", "ico"), scheduled ? "Schedule reminder" : "Send reminder")),
    );
  }

  async function submitAlarm() {
    const text = alarmUi.text.trim();
    const fail = (message) => {
      alarmUi.error = message;
      alarmRerender();
    };
    if (!text) return fail("Write the reminder first.");
    const payload = { text, target: alarmUi.audience };
    if (alarmUi.audience === "team") payload.team_id = alarmUi.teamId;
    const picks = { players: alarmUi.picked, staff_members: alarmUi.pickedStaff, contacts: alarmUi.pickedContacts }[alarmUi.audience];
    if (picks) {
      if (!picks.size) return fail("Pick at least one person to remind.");
      payload.target_ids = [...picks];
    }
    if (alarmUi.when !== "now") {
      const at = alarmSendAt();
      if (!at || Number.isNaN(at.getTime())) return fail("Choose when to send it.");
      payload.send_at = at.toISOString();
    }
    if (alarmUi.eventId) payload.event_id = alarmUi.eventId;
    if (alarmUi.repeat) {
      if (!alarmUi.until) return fail("Choose when it stops repeating.");
      payload.repeat = { every: alarmUi.repeat, until: alarmUi.until };
    }
    const contactsOnly = alarmUi.audience === "contacts";
    if (alarmUi.ack && !contactsOnly) {
      payload.require_ack = true;
      payload.follow_up_days = Number(alarmUi.followUp) || 0;
    }
    const delivery = state.delivery || {};
    if (contactsOnly || (alarmUi.notify && (delivery.email || delivery.text))) payload.notify = true;
    alarmUi.busy = true;
    try {
      const made = await request("/api/alarms", { method: "POST", body: JSON.stringify(payload) });
      Object.assign(alarmUi, { text: "", eventId: "", when: "now", at: "", repeat: "", until: "", picked: new Set(), pickedStaff: new Set(), pickedContacts: new Set() });
      const d = made.delivery;
      const sentTo = d && (d.email || d.text) ? ` Emailing ${d.email} and texting ${d.text}.` : "";
      alarmUi.status = made.status === "scheduled"
        ? `Scheduled for ${new Date(made.send_at).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}.`
        : `Sent to ${made.target_name}.${sentTo}`;
      await loadAlarms();
      if (d && !d.done) setTimeout(loadAlarms, 4000);
    } catch (error) {
      alarmUi.error = error.message;
    } finally {
      alarmUi.busy = false;
      alarmRerender();
    }
  }

  async function alarmAction(alarm, action) {
    if (action === "delete" && !window.confirm(alarm.status === "scheduled" ? "Cancel this scheduled reminder?" : "Delete this reminder? It disappears for everyone it went to.")) return;
    try {
      if (action === "delete") {
        await request(`/api/alarms/${encodeURIComponent(alarm.id)}`, { method: "DELETE" });
        alarmUi.status = alarm.status === "scheduled" ? "Scheduled reminder canceled." : "Reminder deleted.";
      } else if (action === "nudge") {
        const res = await request(`/api/alarms/${encodeURIComponent(alarm.id)}/nudge`, { method: "POST" });
        const extra = res.email || res.text ? ` Emailing ${res.email} and texting ${res.text}.` : "";
        alarmUi.status = res.reminded ? `Reminded ${peopleCount(res.reminded)} again.${extra}` : "Everyone already answered.";
      } else {
        await request(`/api/alarms/${encodeURIComponent(alarm.id)}/send`, { method: "POST" });
        alarmUi.status = "Sent.";
      }
      await loadAlarms();
    } catch (error) {
      showError(error.message);
    }
    alarmRerender();
  }

  function alarmAckControl(alarm) {
    if (alarm.acknowledged_at) {
      return el("p", { className: "comm-ack done" }, shellIcon("check", "ico ico-sm"), `Acknowledged ${formatWhen(alarm.acknowledged_at)}`);
    }
    return el("div", { className: "comm-ack" }, el("button", { type: "button", className: "btn btn-primary btn-sm", onClick: async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      try {
        await request(`/api/alarms/${encodeURIComponent(alarm.id)}/ack`, { method: "POST" });
        await loadAlarms();
        alarmRerender();
      } catch (error) {
        button.disabled = false;
        showError(error.message);
      }
    } }, shellIcon("check", "ico ico-sm"), "Acknowledge"));
  }

  function alarmAckList(alarm) {
    const acks = alarm.acks || [];
    if (!acks.length) return null;
    return el("ul", { className: "comm-acks" }, acks.map((ack) => el(
      "li",
      { className: ack.new ? "new" : "" },
      shellIcon("check", "ico ico-sm"),
      el("span", {}, el("strong", {}, ack.by_name || ack.player_name), ack.by_role === "parent" && ack.player_name ? ` (${ack.player_name}'s family)` : "", ` acknowledged · ${formatWhen(ack.at)}`),
      ack.new ? el("span", { className: "contact-tag emergency" }, "New") : null,
    )));
  }

  function alarmWaiting(a) {
    return a.status !== "scheduled" && (a.pending || []).length > 0 && a.require_ack;
  }

  function alarmTags(a) {
    const tags = [];
    if (a.status === "scheduled") tags.push(el("span", { className: "contact-tag primary" }, shellIcon("clock", "ico ico-sm"), "Scheduled"));
    if (a.repeat) tags.push(el("span", { className: "contact-tag" }, a.repeat.every === "day" ? "Repeats daily" : "Repeats weekly"));
    if (a.require_ack) tags.push(el("span", { className: "contact-tag" }, "Asks to acknowledge"));
    if (a.follow_up_days && a.status !== "scheduled") {
      tags.push(el("span", { className: "contact-tag" }, a.follow_up_sent_at ? "Followed up" : `Follows up after ${plural(a.follow_up_days, "day")}`));
    }
    if (a.target === "contacts") tags.push(el("span", { className: "contact-tag" }, "Email / text only"));
    return tags;
  }

  function alarmDeliveryLine(a) {
    const d = a.delivery;
    if (!d) return "";
    if (!d.done) return "Sending emails and texts…";
    const parts = [];
    if (d.email) parts.push(`emailed ${d.email}`);
    if (d.text) parts.push(`texted ${d.text}`);
    if (d.failed) parts.push(`${d.failed} failed`);
    return parts.length ? parts.join(", ").replace(/^./, (c) => c.toUpperCase()) : "No one had email or text set up";
  }

  function alarmCard(a, content) {
    const scheduled = a.status === "scheduled";
    const when = scheduled ? `Goes out ${msgWhen(a.send_at)}` : msgWhen(a.sent_at || a.created_at);
    const total = a.recipient_count || 0;
    const done = a.require_ack ? a.ack_count || 0 : a.read_count || 0;
    const pending = a.pending || [];
    const progress = !scheduled && total
      ? el(
          "div",
          { className: "alarm-progress" },
          el("div", { className: "alarm-bar", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": String(total), "aria-valuenow": String(done), "aria-label": a.require_ack ? "Acknowledged" : "Read" }, el("span", { className: `alarm-bar-fill w${Math.round((done / total) * 20) * 5}` })),
          el("span", { className: "meta" }, `${a.require_ack ? "Acknowledged" : "Read"} by ${done} of ${total}`),
        )
      : null;
    const waiting = !scheduled && pending.length && a.target !== "contacts"
      ? el(
          "details",
          { className: "alarm-pending" },
          el("summary", {}, `Waiting on ${peopleCount(pending.length)}`),
          el("p", { className: "meta" }, pending.map((p) => p.name + (p.kind === "staff" ? " (staff)" : "")).join(", ")),
        )
      : null;
    const nudges = (a.nudges || []).length
      ? el("p", { className: "meta" }, `Reminded again ${a.nudges.map((n) => `${msgWhen(n.at)} (${n.count})`).join(", ")}`)
      : null;
    const stats = [alarmDeliveryLine(a)].filter(Boolean).join(" · ");
    const actions = el(
      "div",
      { className: "msg-tools" },
      content && scheduled ? el("button", { type: "button", className: "btn btn-sm", onClick: () => alarmAction(a, "send") }, menuIcon("send"), "Send now") : null,
      content && !scheduled && pending.length && a.target !== "contacts"
        ? el("button", { type: "button", className: "btn btn-sm" + (a.require_ack ? " btn-primary" : ""), onClick: () => alarmAction(a, "nudge") }, shellIcon("bell", "ico ico-sm"), `Remind the ${pending.length} who haven't`)
        : null,
      content ? el("button", { type: "button", className: "btn btn-sm btn-danger", "aria-label": scheduled ? "Cancel reminder" : "Delete reminder", title: scheduled ? "Cancel" : "Delete", onClick: () => alarmAction(a, "delete") }, menuIcon("delete")) : null,
    );
    return el(
      "article",
      { className: "msg-card alarm-card" + (scheduled ? " scheduled" : "") + (alarmWaiting(a) ? " waiting" : "") },
      el("div", { className: "msg-head" }, alarmTags(a), el("span", { className: "meta" }, [when, a.created_by ? `from ${a.created_by}` : "", `To: ${a.target_name || "All players"}`].filter(Boolean).join(" · ")), actions),
      el("p", { className: "msg-body" }, a.text),
      a.event_title ? el("p", { className: "meta alarm-event" }, shellIcon("calendar", "ico ico-sm"), a.event_title) : null,
      progress,
      waiting,
      stats ? el("p", { className: "meta msg-stats" }, stats) : null,
      nudges,
      a.for_me ? alarmAckControl(a) : null,
      alarmAckList(a),
    );
  }

  function renderAlarmsPage() {
    if (shell.view !== "alarms") return;
    renderSide();
    if (isPlayerView()) {
      renderAlarmInbox();
      return;
    }
    const content = canContent();
    const all = state.alarms || [];
    const mine = all.filter((a) => a.for_me && !a.acknowledged_at);
    const counts = {
      all: all.length,
      waiting: all.filter(alarmWaiting).length,
      scheduled: all.filter((a) => a.status === "scheduled").length,
      sent: all.filter((a) => a.status !== "scheduled").length,
    };
    const items = all.filter((a) => (alarmUi.filter === "waiting" ? alarmWaiting(a) : alarmUi.filter === "scheduled" ? a.status === "scheduled" : alarmUi.filter === "sent" ? a.status !== "scheduled" : true));
    const sorted = alarmUi.filter === "scheduled" ? [...items].sort((x, y) => String(x.send_at).localeCompare(String(y.send_at))) : items;
    const chips = el(
      "div",
      { className: "chips", role: "group", "aria-label": "Filter reminders" },
      [["all", "All"], ["waiting", "Waiting on answers"], ["scheduled", "Scheduled"], ["sent", "Sent"]].map(([id, label]) =>
        el("button", { type: "button", className: "chip" + (alarmUi.filter === id ? " on" : ""), "aria-pressed": String(alarmUi.filter === id), onClick: () => { alarmUi.filter = id; renderAlarmsPage(); } }, label, el("span", { className: "chip-count" }, String(counts[id]))),
      ),
    );
    const statusEl = !content && alarmUi.status ? el("p", { className: "meta store-note", role: "status" }, alarmUi.status) : null;
    fill(
      pageView,
      pageTop("Reminders", []),
      mine.length
        ? el(
            "section",
            { className: "card store-section alarm-mine" },
            el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "For you"), el("p", { className: "meta" }, "Reminders sent to you as staff."))),
            el("div", { className: "msg-list" }, mine.map((a) => el("article", { className: "msg-card alarm-card waiting" }, el("div", { className: "msg-head" }, alarmTags(a), el("span", { className: "meta" }, [msgWhen(a.sent_at || a.created_at), a.created_by ? `from ${a.created_by}` : ""].filter(Boolean).join(" · "))), el("p", { className: "msg-body" }, a.text), alarmAckControl(a)))),
          )
        : null,
      content ? alarmComposer() : null,
      statusEl,
      el(
        "section",
        { className: "card store-section" },
        el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "Reminders"), el("p", { className: "meta" }, "Track who has seen each reminder, follow up with anyone who hasn't, and manage what's scheduled."))),
        el("div", { className: "filters" }, chips),
        sorted.length
          ? el("div", { className: "msg-list" }, sorted.map((a) => alarmCard(a, content)))
          : el("p", { className: "empty" }, alarmUi.filter === "waiting" ? "Everyone has answered." : alarmUi.filter === "scheduled" ? "Nothing scheduled." : "No reminders yet."),
      ),
    );
  }

  function renderAlarmInbox() {
    const items = state.alarms || [];
    const open = items.filter((a) => !a.acknowledged_at);
    fill(
      pageView,
      pageTop("Reminders", []),
      el(
        "section",
        { className: "card store-section" },
        el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "From your coaches"), el("p", { className: "meta" }, open.length ? `${plural(open.length, "reminder")} to acknowledge. Acknowledging lets your coaches know you saw it.` : "You're all caught up."))),
        items.length
          ? el(
              "div",
              { className: "msg-list" },
              items.map((a) =>
                el(
                  "article",
                  { className: "msg-card alarm-card" + (a.read === false ? " unread" : "") + (!a.acknowledged_at && a.require_ack ? " waiting" : "") },
                  el(
                    "div",
                    { className: "msg-head" },
                    a.read === false ? el("span", { className: "contact-tag primary" }, "New") : null,
                    !a.acknowledged_at && a.require_ack ? el("span", { className: "contact-tag emergency" }, "Please acknowledge") : null,
                    el("span", { className: "meta" }, [msgWhen(a.sent_at || a.created_at), a.created_by ? `from ${a.created_by}` : ""].filter(Boolean).join(" · ")),
                  ),
                  el("p", { className: "msg-body" }, a.text),
                  a.event_title ? el("p", { className: "meta alarm-event" }, shellIcon("calendar", "ico ico-sm"), a.event_title) : null,
                  alarmAckControl(a),
                ),
              ),
            )
          : el("p", { className: "empty" }, "No reminders yet."),
      ),
    );
  }

  // Opening the page clears the bell: reminders count as read and new
  // acknowledgements as seen, after they've been drawn once as new.
  function markAlarmsSeen() {
    const unread = unreadCount(state.alarms) || (state.alarms || []).some((a) => a.for_me && a.read === false);
    const calls = [];
    if (unread) calls.push(request("/api/alarms/read", { method: "POST" }));
    if (!isPlayerView() && newAckCount()) calls.push(request("/api/alarms/acks/seen", { method: "POST" }));
    if (!calls.length) return;
    Promise.all(calls)
      .then(async () => {
        const data = await request("/api/alarms");
        state.alarms = data.alarms || [];
        renderCommBadges();
      })
      .catch(() => {});
  }

  function updateMessageRecipient() {
    if (!messageAudience || !messageRecipient || !messageRecipientLabel) return;
    const audience = messageAudience.value;
    const showRecipient = audience === "player" || audience === "staff_member";
    messageRecipientLabel.classList.toggle("hidden", !showRecipient);
    if (!showRecipient) return;
    const source = audience === "player" ? state.players : state.staff;
    messageRecipient.replaceChildren();
    if (!source.length) {
      messageRecipient.append(
        el(
          "option",
          { value: "" },
          audience === "player" ? "No players yet" : "No staff yet",
        ),
      );
      return;
    }
    source.forEach((item) => {
      messageRecipient.append(el("option", { value: item.id }, item.name));
    });
  }

  function messageAudienceLabel(message) {
    switch (message.audience) {
      case "team":
        return message.recipient_name || "Entire team";
      case "staff":
        return "All staff";
      default:
        return message.recipient_name || "";
    }
  }

  function renderMessageList() {
    if (!messageList) return;
    messageList.replaceChildren();
    const items = state.messages || [];
    if (!items.length) {
      messageList.append(
        el(
          "li",
          { className: "comm-empty meta" },
          canContent()
            ? "No messages yet. Send one above."
            : "No messages yet.",
        ),
      );
      return;
    }
    items.forEach((message) => {
      let tag;
      if (state.role !== "player") {
        const to = messageAudienceLabel(message);
        tag = to ? `To: ${to}` : null;
      } else {
        tag = message.audience === "player" ? "Direct message" : "Team message";
      }
      const meta = [formatWhen(message.created_at), tag].filter(Boolean).join(" \u00b7 ");
      const del =
        canContent()
          ? el(
              "button",
              {
                type: "button",
                className: "comm-remove",
                title: "Delete message",
                "aria-label": "Delete message",
                onClick: () => removeMessage(message.id),
              },
              "\u00d7",
            )
          : null;
      messageList.append(
        el(
          "li",
          { className: `comm-item${message.read === false ? " unread" : ""}` },
          el(
            "div",
            { className: "comm-item-body" },
            el("div", { className: "comm-meta meta" }, meta),
            el("p", { className: "comm-text" }, message.body || ""),
          ),
          del,
        ),
      );
    });
  }

  function openMessageModal() {
    go("messages");
  }

  function openMessageModalLegacy() {
    if (!messageModal) return;
    const canSend = canContent();
    if (messageForm) messageForm.classList.toggle("hidden", !canSend);
    if (canSend) updateMessageRecipient();
    renderMessageList();
    showDialog(messageModal);
    if (state.role === "player") {
      request("/api/messages/read", { method: "POST" })
        .then(() => loadMessages())
        .catch(() => {});
    }
  }

  async function submitMessage(event) {
    event.preventDefault();
    const body = (messageBody.value || "").trim();
    if (!body) return;
    const audience = messageAudience.value;
    const payload = { body, audience };
    if (audience === "player" || audience === "staff_member") {
      payload.recipient_id = messageRecipient.value;
      if (!payload.recipient_id) {
        showError("Choose a recipient");
        return;
      }
    }
    try {
      await request("/api/messages", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      messageForm.reset();
      updateMessageRecipient();
      await loadMessages();
      renderMessageList();
    } catch (error) {
      showError(error.message);
    }
  }

  async function removeMessage(id) {
    if (!window.confirm("Delete this message?")) return;
    try {
      await request(`/api/messages/${encodeURIComponent(id)}`, { method: "DELETE" });
      await loadMessages();
    } catch (error) {
      showError(error.message);
    }
  }

  async function loadTeam() {
    if (!state.role) {
      return;
    }
    const data = await request("/api/team");
    state.team = data.team || {};
    renderTeamSummary();
    renderBrandTeam();
  }

  // Show the current team + season under the header title (all signed-in users).
  function renderBrandTeam() {
    if (!brandTeam) {
      return;
    }
    const picked = shell.teams.filter((t) => shell.teamSel.has(t.id));
    let team = state.team || {};
    if (picked.length === 1) {
      team = picked[0];
    } else if (shell.teams.length > 1) {
      team = { name: picked.length ? `${picked.length} teams` : `All teams (${shell.teams.length})` };
    } else if (shell.teams.length === 1) {
      team = shell.teams[0];
    }
    const when = [team.season, team.year].filter(Boolean).join(" ");
    const accents = [team.sport, when].filter(Boolean);
    if (team.name || accents.length) {
      const parts = accents.map((text) => el("span", { className: "brand-accent" }, text));
      if (team.name) parts.unshift(team.name);
      fill(brandTeam, parts.flatMap((part, i) => (i ? [" \u00b7 ", part] : [part])));
      brandTeam.classList.remove("hidden");
    } else {
      brandTeam.textContent = "";
      brandTeam.classList.add("hidden");
    }
    renderBrandMeta();
  }

  // Head coaches, sorted alphabetically by last name.
  function headCoachNames() {
    const lastName = (name) => {
      const parts = String(name || "").trim().split(/\s+/);
      return (parts[parts.length - 1] || "").toLowerCase();
    };
    return (state.staff || [])
      .filter(
        (m) => typeof m.role === "string" && m.role.trim().toLowerCase() === "head coach",
      )
      .filter((m) => {
        const ids = Array.isArray(m.team_ids) ? m.team_ids : [];
        return !ids.length || !shell.teamSel.size || ids.some((id) => shell.teamSel.has(id));
      })
      .sort((a, b) => {
        const la = lastName(a.name);
        const lb = lastName(b.name);
        if (la !== lb) {
          return la < lb ? -1 : 1;
        }
        return String(a.name).localeCompare(String(b.name));
      })
      .map((m) => m.name);
  }

  // Roster size + head coach(es) below the team/season line (coach view only).
  function renderBrandMeta() {
    if (!brandMeta) {
      return;
    }
    // Players don't load the full roster or staff list; coaches and staff do.
    if (state.role === "player" || !state.role) {
      brandMeta.textContent = "";
      brandMeta.classList.add("hidden");
      return;
    }
    const coaches = headCoachNames();
    const coachText = coaches.length ? coaches.join(", ") : "Not set";
    brandMeta.textContent = `Team Roster: ${teamPlayers().length} \u00b7 Head Coach: ${coachText}`;
    brandMeta.classList.remove("hidden");
  }

  function renderTeamSummary() {
    if (!teamSummary) {
      return;
    }
    if (!shell.teams.length) {
      fill(teamSummary, el("div", { className: "team-empty meta" }, "No teams yet."));
      return;
    }
    const ordered = [...shell.teams.filter((t) => !t.archived), ...shell.teams.filter((t) => t.archived)];
    fill(
      teamSummary,
      ordered.map((team) => {
        const details = [
          [team.season, team.year].filter(Boolean).join(" "),
          team.age_bracket,
          team.play_year ? `Years of play: ${team.play_year}` : "",
          plural(team.player_count || 0, "player"),
        ].filter(Boolean);
        const next = team.promoted_to ? teamById(team.promoted_to) : null;
        const snapshot = Array.isArray(team.roster_snapshot) ? team.roster_snapshot : [];
        return el(
          "div",
          { className: "team-row" + (team.archived ? " past" : "") },
          el(
            "div",
            {},
            el(
              "div",
              {},
              el("span", { className: "team-row-name" }, team.name),
              el("span", { className: "sport-tag" }, team.sport),
              team.archived ? el("span", { className: "past-tag" }, "Past season") : null,
            ),
            el("div", { className: "meta" }, details.join(" \u00b7 ")),
            team.gc_calendar_url && !team.archived
              ? el(
                  "div",
                  { className: "meta" + (team.gc_sync_error ? " gc-error" : "") },
                  team.gc_sync_error
                    ? "GameChanger schedule: last sync failed"
                    : `${team.gc_calendar_count > 1 ? `${team.gc_calendar_count} GameChanger calendars linked` : "GameChanger schedule linked"}${team.gc_synced_at ? ` · synced ${formatSyncTime(team.gc_synced_at)}` : ""}`,
                )
              : null,
            team.archived
              ? el(
                  "div",
                  { className: "meta" },
                  next ? `Moved up to ${next.name}` : "Moved up to a new season",
                  team.promoted_at ? ` on ${formatDay(team.promoted_at)}` : "",
                )
              : null,
            snapshot.length
              ? el(
                  "details",
                  { className: "roster-snapshot" },
                  el("summary", {}, `Season roster (${snapshot.length})`),
                  el(
                    "ul",
                    {},
                    snapshot.map((p) =>
                      el(
                        "li",
                        {},
                        p.number !== null && p.number !== undefined && p.number !== "" ? `#${p.number} ` : "",
                        p.name,
                        p.position ? el("span", { className: "meta" }, ` · ${p.position}`) : null,
                      ),
                    ),
                  ),
                )
              : null,
          ),
          el(
            "div",
            { className: "team-row-actions" },
            !team.archived
              ? el("button", { type: "button", className: "btn btn-sm", onClick: () => openGcScheduleModal(team) }, "Schedule")
              : null,
            !team.archived && team.player_count
              ? el("button", { type: "button", className: "btn btn-sm", onClick: () => openPromoteModal(team) }, "New season")
              : null,
            el("button", { type: "button", className: "btn btn-sm", onClick: () => openTeamModal(team) }, "Edit"),
            shell.teams.length > 1
              ? el("button", { type: "button", className: "btn btn-sm btn-danger", onClick: () => removeTeam(team) }, "Delete")
              : null,
          ),
        );
      }),
    );
  }

  function formatDay(iso) {
    const date = new Date(iso);
    return Number.isNaN(date.getTime())
      ? ""
      : date.toLocaleDateString([], { month: "short", day: "numeric", year: "numeric" });
  }

  // Fall 2026 -> Spring 2027, Spring -> Summer -> Fall within the same year.
  function nextSeason(season, year) {
    const order = { Spring: ["Summer", 0], Summer: ["Fall", 0], Fall: ["Spring", 1], Winter: ["Spring", 1] };
    const [nextName, bump] = order[season] || [season || "", 0];
    const text = String(year || "").trim();
    let nextYear = text;
    if (bump && /^\d{4}$/.test(text)) {
      nextYear = String(Number(text) + 1);
    } else if (bump && /^\d{4}-\d{2}$/.test(text)) {
      const start = Number(text.slice(0, 4)) + 1;
      nextYear = `${start}-${String((start + 1) % 100).padStart(2, "0")}`;
    }
    return { season: nextName, year: nextYear };
  }

  function nextSeasonName(team, season, year) {
    const name = team.name || "";
    let out = name;
    if (team.season && season && new RegExp(`\\b${team.season}\\b`, "i").test(out)) {
      out = out.replace(new RegExp(`\\b${team.season}\\b`, "i"), season);
    }
    if (team.year && year && out.includes(team.year)) {
      out = out.replace(team.year, year);
    }
    if (out === name) {
      out = `${name} ${[season, year].filter(Boolean).join(" ")}`.trim();
    }
    return out;
  }

  const promoteModal = document.getElementById("promote-modal");
  const promoteForm = document.getElementById("promote-form");
  const promotePlayersBox = document.getElementById("promote-players");
  let promoteSource = null;

  function openPromoteModal(team) {
    promoteSource = team;
    const next = nextSeason(team.season, team.year);
    const from = [team.season, team.year].filter(Boolean).join(" ");
    document.getElementById("promote-modal-title").textContent = `Start a new season from ${team.name}`;
    document.getElementById("promote-intro").textContent =
      "Creates a new team for the next season and moves the players you pick onto it.";
    document.getElementById("promote-name").value = nextSeasonName(team, next.season, next.year);
    document.getElementById("promote-season").value = next.season;
    document.getElementById("promote-year").value = next.year;
    document.getElementById("promote-age-bracket").value = team.age_bracket || "";
    document.getElementById("promote-play-year").value = team.play_year || "";
    document.getElementById("promote-reset-stats").checked = true;
    document.getElementById("promote-copy-staff").checked = true;
    document.getElementById("promote-reset-label").textContent = from
      ? `Start fresh GameChanger stats (${from} stats are saved with the old season)`
      : "Start fresh GameChanger stats (current stats are saved with the old season)";
    const roster = state.players
      .filter((p) => p.team_id === team.id)
      .sort((a, b) => String(a.name).localeCompare(String(b.name)));
    fill(
      promotePlayersBox,
      roster.map((p) =>
        el(
          "label",
          {},
          el("input", { type: "checkbox", name: "player_ids", value: p.id, checked: true }),
          p.number !== null && p.number !== undefined && p.number !== "" ? `#${p.number} ${p.name}` : p.name,
        ),
      ),
    );
    updatePromoteCount();
    showDialog(promoteModal);
    document.getElementById("promote-name").focus();
  }

  function updatePromoteCount() {
    const boxes = [...promotePlayersBox.querySelectorAll("input[type=checkbox]")];
    const picked = boxes.filter((b) => b.checked).length;
    document.getElementById("promote-players-legend").textContent = `Players moving up (${picked} of ${boxes.length})`;
  }

  promotePlayersBox.addEventListener("change", updatePromoteCount);
  document.getElementById("promote-all").addEventListener("click", () => {
    promotePlayersBox.querySelectorAll("input[type=checkbox]").forEach((b) => {
      b.checked = true;
    });
    updatePromoteCount();
  });
  document.getElementById("promote-none").addEventListener("click", () => {
    promotePlayersBox.querySelectorAll("input[type=checkbox]").forEach((b) => {
      b.checked = false;
    });
    updatePromoteCount();
  });
  document.getElementById("cancel-promote").addEventListener("click", () => hideDialog(promoteModal));
  promoteForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!promoteSource) return;
    const form = new FormData(promoteForm);
    const body = {
      name: form.get("name"),
      sport: promoteSource.sport,
      season: form.get("season"),
      year: form.get("year"),
      age_bracket: form.get("age_bracket"),
      play_year: form.get("play_year"),
      player_ids: form.getAll("player_ids"),
      reset_stats: document.getElementById("promote-reset-stats").checked,
      copy_staff: document.getElementById("promote-copy-staff").checked,
    };
    const submit = document.getElementById("promote-submit");
    submit.disabled = true;
    try {
      const team = await request(`/api/teams/${encodeURIComponent(promoteSource.id)}/promote`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      hideDialog(promoteModal);
      await loadTeams();
      await loadTeam();
      setTeamSel([team.id]);
      window.alert(`${team.name} is ready with ${plural(team.player_count || 0, "player")}.`);
    } catch (error) {
      showError(error.message);
    } finally {
      submit.disabled = false;
    }
  });

  const gcModal = document.getElementById("gc-schedule-modal");
  const gcForm = document.getElementById("gc-schedule-form");
  const gcUrl = document.getElementById("gc-schedule-url");
  const gcStatus = document.getElementById("gc-schedule-status");
  const gcFile = document.getElementById("gc-schedule-file");
  let gcTeam = null;

  function formatSyncTime(iso) {
    const date = new Date(iso);
    return Number.isNaN(date.getTime())
      ? ""
      : date.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }

  function syncSummary(result) {
    const parts = [];
    if (result.added) parts.push(`${plural(result.added, "new event")}`);
    if (result.updated) parts.push(`${result.updated} updated`);
    if (result.cancelled) parts.push(`${result.cancelled} cancelled`);
    return parts.length ? parts.join(", ") : "No changes";
  }

  function renderGcStatus(message, isError) {
    const team = gcTeam || {};
    let text = message || "";
    let error = Boolean(isError);
    if (!text) {
      if (team.gc_sync_error) {
        text = `Last sync failed: ${team.gc_sync_error}`;
        error = true;
      } else if (team.gc_calendar_url) {
        text = team.gc_synced_at ? `Last synced ${formatSyncTime(team.gc_synced_at)}.` : "Not synced yet.";
      } else {
        text = "No link yet.";
      }
    }
    gcStatus.textContent = text;
    gcStatus.classList.toggle("is-error", error);
    const linked = Boolean(team.gc_calendar_url);
    const count = team.gc_calendar_count || 0;
    const more = document.getElementById("gc-schedule-more");
    more.firstChild.textContent =
      count > 1
        ? `${team.name} has ${count} GameChanger calendars. The link above is the first one; Remove link removes all of them. `
        : "Need more than one calendar for this team, like league games and tournaments? ";
    document.getElementById("gc-schedule-sync").classList.toggle("hidden", !linked);
    document.getElementById("gc-schedule-unlink").classList.toggle("hidden", !linked);
  }

  function openGcScheduleModal(team) {
    gcTeam = team;
    document.getElementById("gc-schedule-title").textContent = `GameChanger schedule for ${team.name}`;
    gcUrl.value = team.gc_calendar_url || "";
    gcFile.value = "";
    renderGcStatus();
    showDialog(gcModal);
    gcUrl.focus();
  }

  async function gcAfterChange(team) {
    if (team) gcTeam = team;
    await loadTeams();
    const fresh = teamById(gcTeam.id);
    if (fresh) gcTeam = fresh;
    await loadEvents();
  }

  async function gcBusy(button, work) {
    const buttons = [...gcForm.querySelectorAll("button")];
    buttons.forEach((b) => {
      b.disabled = true;
    });
    const label = button.textContent;
    button.textContent = "Working…";
    try {
      await work();
    } finally {
      button.textContent = label;
      buttons.forEach((b) => {
        b.disabled = false;
      });
    }
  }

  async function gcSync() {
    try {
      const result = await request(`/api/teams/${encodeURIComponent(gcTeam.id)}/calendar/sync`, { method: "POST", body: "{}" });
      await gcAfterChange(result.team);
      renderGcStatus(`Synced ${plural(result.total, "event")} from GameChanger. ${syncSummary(result)}.`);
    } catch (error) {
      await gcAfterChange().catch(() => {});
      renderGcStatus(error.message, true);
    }
  }

  gcForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!gcTeam) return;
    const url = gcUrl.value.trim();
    if (!url) {
      renderGcStatus("Paste the calendar link from GameChanger first.", true);
      gcUrl.focus();
      return;
    }
    await gcBusy(document.getElementById("gc-schedule-save"), async () => {
      try {
        const team = await request(`/api/teams/${encodeURIComponent(gcTeam.id)}/calendar`, {
          method: "PUT",
          body: JSON.stringify({ url }),
        });
        gcTeam = team;
        gcUrl.value = team.gc_calendar_url;
      } catch (error) {
        renderGcStatus(error.message, true);
        return;
      }
      await gcSync();
    });
  });
  document.getElementById("gc-schedule-sync").addEventListener("click", (e) => gcBusy(e.currentTarget, gcSync));
  document.getElementById("gc-schedule-unlink").addEventListener("click", async (e) => {
    if (!gcTeam) return;
    if (!window.confirm("Stop syncing from GameChanger? Games already brought in stay on the Schedule and become editable here.")) return;
    await gcBusy(e.currentTarget, async () => {
      try {
        const team = await request(`/api/teams/${encodeURIComponent(gcTeam.id)}/calendar`, {
          method: "PUT",
          body: JSON.stringify({ url: "" }),
        });
        gcUrl.value = "";
        await gcAfterChange(team);
        renderGcStatus("Link removed. Existing games were kept.");
      } catch (error) {
        renderGcStatus(error.message, true);
      }
    });
  });
  document.getElementById("gc-schedule-import").addEventListener("click", async (e) => {
    if (!gcTeam) return;
    const file = gcFile.files && gcFile.files[0];
    if (!file) {
      renderGcStatus("Choose a calendar file (.ics) first.", true);
      return;
    }
    if (file.size > 250 * 1024) {
      renderGcStatus("That file is too large. Use the calendar link instead.", true);
      return;
    }
    await gcBusy(e.currentTarget, async () => {
      try {
        const ics = await file.text();
        const result = await request(`/api/teams/${encodeURIComponent(gcTeam.id)}/calendar/import`, {
          method: "POST",
          body: JSON.stringify({ ics }),
        });
        gcFile.value = "";
        await gcAfterChange(result.team);
        renderGcStatus(`Imported ${plural(result.total, "event")} from ${file.name}. ${syncSummary(result)}.`);
      } catch (error) {
        renderGcStatus(error.message, true);
      }
    });
  });
  document.getElementById("close-gc-schedule").addEventListener("click", () => hideDialog(gcModal));
  document.getElementById("gc-schedule-manage").addEventListener("click", () => {
    hideDialog(gcModal);
    openCalendarSync();
  });

  function openTeamModal(team) {
    const current = team || {};
    shell.editingTeamId = team ? team.id : null;
    document.getElementById("team-modal-title").textContent = team ? `Edit ${team.name}` : "Add team";
    document.getElementById("team-name").value = current.name || "";
    document.getElementById("team-sport").value = current.sport || "Softball";
    document.getElementById("team-year-input").value = current.year || "";
    document.getElementById("team-season").value = current.season || "";
    document.getElementById("team-age-bracket").value = current.age_bracket || "";
    document.getElementById("team-play-year").value = current.play_year || "";
    if (typeof teamModal.showModal === "function") {
      teamModal.showModal();
    } else {
      teamModal.setAttribute("open", "");
    }
    document.getElementById("team-name").focus();
  }

  function closeTeamModal() {
    if (teamModal.open) {
      teamModal.close();
    }
  }

  function scoreDots(skillId, current, readOnly) {
    const row = el("div", { className: "dots", role: "group", "aria-label": "Rate 1 to 5" });
    const value = current ? Math.max(0, Math.min(5, Number(current))) : 0;
    const level = value ? Math.max(1, Math.min(5, Math.round(value))) : 0;
    for (let dot = 1; dot <= 5; dot += 1) {
      let cls = "dot";
      if (value >= dot) {
        cls += ` on full score-${level}`;
      } else if (value >= dot - 0.5) {
        cls += ` on half score-${level}`;
      }
      const attrs = {
        type: "button",
        className: cls,
        title: `Rate ${dot} (click left half for ${dot - 0.5})`,
        "aria-label": `Rate up to ${dot} out of 5`,
      };
      if (readOnly) {
        attrs.disabled = true;
        attrs.className += " static";
      } else {
        attrs.onClick = (event) => {
          const target = event.currentTarget;
          const rect = target.getBoundingClientRect();
          const leftHalf = event.clientX - rect.left < rect.width / 2;
          saveRating(skillId, leftHalf ? dot - 0.5 : dot);
        };
      }
      row.append(el("button", attrs));
    }
    return row;
  }

  // Radar (spider) chart of all skills vs the player's current ratings.
  function renderRadar(progress) {
    const items = (progress || []).map((item) => ({
      label: item.skill_name || "Skill",
      value: Number(item.current) || 0,
    }));
    if (items.length < 3) {
      return el(
        "p",
        { className: "empty" },
        "Rate at least three skills to see the strengths and weaknesses radar.",
      );
    }
    // Square drawing area for the rings, with extra horizontal padding baked
    // into the viewBox so the long side labels always fit inside the SVG (and
    // never spill past the card / viewport when the chart is enlarged).
    const size = 320;
    const padX = 70;
    const viewW = size + padX * 2;
    const cx = viewW / 2;
    const cy = size / 2;
    const radius = cy - 34;
    const maxScore = 5;
    const rings = 5;
    const angleFor = (index) => (Math.PI * 2 * index) / items.length - Math.PI / 2;
    const point = (index, ratio) => {
      const angle = angleFor(index);
      return [cx + radius * ratio * Math.cos(angle), cy + radius * ratio * Math.sin(angle)];
    };

    const gridRings = [];
    for (let ring = 1; ring <= rings; ring += 1) {
      const ratio = ring / rings;
      const pts = items
        .map((_item, index) => point(index, ratio).map((n) => n.toFixed(1)).join(","))
        .join(" ");
      gridRings.push(
        svgEl("polygon", {
          points: pts,
          class: ring === rings ? "radar-ring-outer" : "radar-ring",
          "stroke-width": ring === rings ? 1.5 : 1,
        }),
      );
    }

    const spokes = items.map((_item, index) => {
      const [x, y] = point(index, 1);
      return svgEl("line", {
        x1: cx,
        y1: cy,
        x2: x.toFixed(1),
        y2: y.toFixed(1),
        class: "radar-spoke",
        "stroke-width": 1,
      });
    });

    // Value vertices, each carrying its own score color.
    const verts = items.map((item, index) => {
      const [x, y] = point(index, (item.value || 0) / maxScore);
      return { x, y, color: scoreColor(item.value) };
    });

    // Unique id prefix so multiple gradients never collide.
    const uid = "rg" + Math.random().toString(36).slice(2, 8);

    // Per-edge linear gradients that blend each vertex color into the next,
    // making the shape multi-colored to match the skill ratings.
    const gradientDefs = [];
    const fillSectors = [];
    const edges = [];
    for (let i = 0; i < verts.length; i += 1) {
      const a = verts[i];
      const b = verts[(i + 1) % verts.length];
      const gid = `${uid}-${i}`;
      gradientDefs.push(
        svgEl(
          "linearGradient",
          {
            id: gid,
            gradientUnits: "userSpaceOnUse",
            x1: a.x.toFixed(1),
            y1: a.y.toFixed(1),
            x2: b.x.toFixed(1),
            y2: b.y.toFixed(1),
          },
          svgEl("stop", { offset: "0", "stop-color": a.color }),
          svgEl("stop", { offset: "1", "stop-color": b.color }),
        ),
      );
      // Triangle from center to this edge tiles the (star-shaped) value area.
      fillSectors.push(
        svgEl("polygon", {
          points: `${cx},${cy} ${a.x.toFixed(1)},${a.y.toFixed(1)} ${b.x.toFixed(1)},${b.y.toFixed(1)}`,
          fill: `url(#${gid})`,
          "fill-opacity": "0.26",
          stroke: "none",
        }),
      );
      edges.push(
        svgEl("line", {
          x1: a.x.toFixed(1),
          y1: a.y.toFixed(1),
          x2: b.x.toFixed(1),
          y2: b.y.toFixed(1),
          stroke: `url(#${gid})`,
          "stroke-width": 2.5,
          "stroke-linecap": "round",
        }),
      );
    }

    const dots = verts.map((v) =>
      svgEl("circle", {
        cx: v.x.toFixed(1),
        cy: v.y.toFixed(1),
        r: 3.8,
        fill: v.color,
        stroke: "#0b1019",
        "stroke-width": 1,
      }),
    );

    const labels = items.map((item, index) => {
      const [x, y] = point(index, 1.14);
      const anchor = Math.abs(x - cx) < 8 ? "middle" : x > cx ? "start" : "end";
      return svgEl(
        "text",
        {
          x: x.toFixed(1),
          y: y.toFixed(1),
          "text-anchor": anchor,
          "dominant-baseline": "middle",
          "font-size": "13",
          fill: "#9fb0c0",
        },
        `${item.label} (${item.value || 0})`,
      );
    });

    const svg = svgEl(
      "svg",
      {
        viewBox: `0 0 ${viewW} ${size}`,
        width: "100%",
        role: "img",
        "aria-label": "Skill strengths and weaknesses radar",
        class: "radar",
      },
      svgEl("defs", {}, ...gradientDefs),
      ...gridRings,
      ...spokes,
      ...fillSectors,
      ...edges,
      ...dots,
      ...labels,
    );
    return svg;
  }

  // A drawing error must not leave Player Development blank beside the roster.
  function renderDetail() {
    try {
      drawDetail();
    } catch (error) {
      console.error(error);
      const name = (state.detail && state.detail.name) || "this player";
      main.replaceChildren(
        el(
          "div",
          { className: "card detail-error", role: "alert" },
          el("h2", {}, `Couldn't show ${name}`),
          el("p", { className: "muted" }, "Something in this player's data stopped the page from drawing. Pick another player, or send this message to support:"),
          el("pre", {}, String((error && error.message) || error)),
        ),
      );
    }
  }

  function drawDetail() {
    if (!state.detail) {
      main.replaceChildren(emptyState);
      emptyState.classList.remove("hidden");
      return;
    }

    const player = state.detail;
    const readOnly = isReadOnly();
    // Editing metrics and stats is an admin action (coach or "Full" staff).
    // Managers still rate, add notes/drills.
    const canEditProfile = canAdmin();
    emptyState.classList.add("hidden");

    const rated = (player.progress || []).filter((item) => item.current);

    const metrics = computeMetrics(player);
    const hero = renderHero(player, metrics);

    const skillTile = (item) =>
      el(
        "article",
        { className: "skill", "data-skill-id": item.skill_id },
        el(
          "div",
          { className: "skill-main" },
          el("h3", {}, item.skill_name || "Skill"),
          scoreDots(item.skill_id, item.current, readOnly),
          el("div", { className: "meta" }, item.current ? `${item.current} / 5` : "Not rated yet"),
        ),
        skillMetric(player, item.skill_name || "", !canEditProfile),
      );

    const progress = renderProgressCard(player, rated, readOnly);

    // Coach notes now live in the Focus Area tile (with modal entry), so the
    // standalone Notes card is gone to avoid duplicating the same record.
    const dash = el(
      "div",
      { className: "dash" },
      renderProfileCard(player, skillTile, readOnly),
      progress,
    );

    main.replaceChildren(hero, dash, renderTrendsCard(player));
  }

  function expandIcon() {
    return svgEl(
      "svg",
      { viewBox: "0 0 24 24", width: "16", height: "16", "aria-hidden": "true", fill: "none", stroke: "currentColor", "stroke-width": "2", "stroke-linecap": "round", "stroke-linejoin": "round" },
      svgEl("path", { d: "M15 3h6v6" }),
      svgEl("path", { d: "M9 21H3v-6" }),
      svgEl("path", { d: "M21 3l-7 7" }),
      svgEl("path", { d: "M3 21l7-7" }),
    );
  }

  function openRadarModal(player) {
    const modal = document.getElementById("radar-modal");
    document.getElementById("radar-modal-title").textContent = `Performance Profile — ${player.name}`;
    fill(document.getElementById("radar-modal-body"), renderRadar(player.progress || []));
    showDialog(modal);
  }

  // Performance Profile radar with the skill ratings beside it as a legend list.
  function renderProfileCard(player, skillTile, readOnly) {
    const items = player.progress || [];
    return el(
      "section",
      { className: "card skills-card profile-card" },
      el(
        "div",
        { className: "profile-head" },
        el("h2", {}, "Performance Profile"),
        el(
          "button",
          {
            type: "button",
            className: "icon-btn profile-menu-btn",
            title: "Panel options (or right-click a skill)",
            "aria-label": "Performance Profile options",
            "aria-haspopup": "menu",
            onClick: (event) => {
              const box = event.currentTarget.getBoundingClientRect();
              openProfileMenu(player, null, event.currentTarget, box.left, box.bottom + 4);
            },
          },
          menuIcon("more"),
        ),
      ),
      el(
        "p",
        { className: "meta" },
        readOnly
          ? "Strengths and weaknesses across every skill, with your latest rating (1–5) for each."
          : "Strengths and weaknesses at a glance. Click a circle to rate (1–5); click its left half for a half point. Click a measurement to edit it, or right-click a skill for more.",
      ),
      el(
        "div",
        { className: "profile-body" },
        (() => {
          const list = el("div", { className: "skills", title: "Right-click a skill for options" }, items.map(skillTile));
          wireProfileMenu(list, player);
          return list;
        })(),
        el(
          "div",
          {
            className: "radar-wrap radar-zoomable",
            title: "Click to enlarge",
            onClick: () => openRadarModal(player),
          },
          renderRadar(items),
          el(
            "button",
            {
              type: "button",
              className: "icon-btn radar-expand",
              "aria-label": "Enlarge performance profile",
              title: "Enlarge",
              onClick: (event) => {
                event.stopPropagation();
                openRadarModal(player);
              },
            },
            expandIcon(),
          ),
        ),
        el(
          "div",
          { className: "profile-notes" },
          notesBlock({ items: notesForCategory(player, "profile"), canEdit: !isReadOnly(), category: "profile" }),
        ),
      ),
    );
  }

  const PROGRESS_STATUS = {
    up: { label: "Improved", rank: 0 },
    down: { label: "Dropped", rank: 1 },
    steady: { label: "Steady", rank: 2 },
    new: { label: "New", rank: 3 },
  };

  const PROGRESS_COLUMNS = [
    { key: "skill", label: "Skill", value: (r) => r.name.toLowerCase() },
    { key: "last", label: "Last rated", value: (r) => r.lastAt },
    { key: "current", label: "Current", numeric: true, value: (r) => r.current },
    { key: "previous", label: "Previous", numeric: true, value: (r) => (r.previous === null ? -1 : r.previous) },
    { key: "change", label: "Change", numeric: true, value: (r) => (r.change === null ? -99 : r.change) },
    { key: "since", label: "Since first", numeric: true, value: (r) => (r.since === null ? -99 : r.since) },
    { key: "count", label: "Ratings", numeric: true, value: (r) => r.count },
    { key: "status", label: "Status", value: (r) => PROGRESS_STATUS[r.status].rank },
  ];

  // Sort, search, filter and expanded rows survive re-renders and player
  // switches so a coach can scan the whole roster the same way.
  const progressView = { key: "status", dir: 1, query: "", filter: null, open: new Set() };

  function roundHalf(value) {
    return Math.round(value * 10) / 10;
  }

  function formatStamp(value) {
    const date = new Date(value);
    if (!value || Number.isNaN(date.getTime())) {
      return "—";
    }
    const pad = (n) => String(n).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
  }

  function progressRows(rated) {
    return rated.map((item) => {
      const history = (item.history || []).filter((entry) => typeof entry.score === "number");
      const last = history[history.length - 1];
      const prev = history[history.length - 2];
      const change = prev ? roundHalf(last.score - prev.score) : null;
      const since = history.length > 1 ? roundHalf(last.score - history[0].score) : null;
      let status = "new";
      if (change !== null) {
        status = change > 0 ? "up" : change < 0 ? "down" : "steady";
      }
      return {
        id: item.skill_id,
        name: item.skill_name || "Skill",
        current: Number(item.current) || 0,
        previous: prev ? prev.score : null,
        change,
        since,
        count: history.length,
        lastAt: last ? last.created_at || "" : "",
        status,
        history,
      };
    });
  }

  function changeCell(value) {
    if (value === null) {
      return el("span", { className: "empty-cell" }, "—");
    }
    if (value === 0) {
      return el("span", { className: "chg flat" }, "0");
    }
    return el("span", { className: value > 0 ? "chg up" : "chg down" }, `${value > 0 ? "+" : ""}${value}`);
  }

  function progressPill(status) {
    return el("span", { className: `prog-pill ${status}` }, PROGRESS_STATUS[status].label);
  }

  function renderProgressCard(player, rated, readOnly) {
    const rows = progressRows(rated);
    const tableHost = el("div", { className: "prog-body" });
    const filterHost = el("div", { className: "prog-filter" });
    const search = el("input", {
      type: "search",
      className: "prog-search",
      placeholder: "Search",
      "aria-label": "Search progress",
      value: progressView.query,
      onInput: (event) => {
        progressView.query = event.target.value;
        draw();
      },
    });
    const improved = rows.filter((r) => r.status === "up").length;
    const dropped = rows.filter((r) => r.status === "down").length;

    function rateSkill(row) {
      const target = main.querySelector(`.skill[data-skill-id="${CSS.escape(row.id)}"]`);
      if (!target) return;
      target.scrollIntoView({ behavior: "smooth", block: "center" });
      target.classList.add("flash");
      setTimeout(() => target.classList.remove("flash"), 1400);
      const dot = target.querySelector("button.dot");
      if (dot) dot.focus({ preventScroll: true });
    }

    function openMenu(row, tr, x, y) {
      const isOpen = progressView.open.has(row.id);
      const groups = [
        {
          label: "Drill down",
          items: [
            {
              label: isOpen ? "Hide rating history" : `Show rating history (${row.count})`,
              icon: "history",
              action: () => {
                if (isOpen) progressView.open.delete(row.id);
                else progressView.open.add(row.id);
                draw();
              },
            },
            {
              label: `Show only “${PROGRESS_STATUS[row.status].label}”`,
              icon: "filter",
              action: () => {
                progressView.filter = row.status;
                draw();
              },
            },
          ],
        },
      ];
      if (progressView.filter || progressView.query) {
        groups[0].items.push({
          label: "Clear filter and search",
          icon: "clear",
          action: () => {
            progressView.filter = null;
            progressView.query = "";
            search.value = "";
            draw();
          },
        });
      }
      if (!readOnly) {
        groups.push({
          label: "Rate",
          items: [{ label: "Rate this skill", icon: "rate", action: () => rateSkill(row) }],
        });
      }
      const sub = [`Current ${row.current} / 5`, row.since !== null ? `${row.since > 0 ? "+" : ""}${row.since} since first` : ""]
        .filter(Boolean)
        .join(" · ");
      showContextMenu({ title: row.name, sub, groups, row: tr, x, y });
    }

    function draw() {
      closePlayerMenu();
      const query = progressView.query.trim().toLowerCase();
      const column = PROGRESS_COLUMNS.find((c) => c.key === progressView.key) || PROGRESS_COLUMNS[0];
      const visible = rows
        .filter((r) => !progressView.filter || r.status === progressView.filter)
        .filter(
          (r) =>
            !query ||
            r.name.toLowerCase().includes(query) ||
            PROGRESS_STATUS[r.status].label.toLowerCase().includes(query),
        )
        .sort((a, b) => {
          const av = column.value(a);
          const bv = column.value(b);
          if (av < bv) return -progressView.dir;
          if (av > bv) return progressView.dir;
          return a.name.localeCompare(b.name);
        });

      filterHost.replaceChildren(
        ...(progressView.filter
          ? [el(
              "button",
              {
                type: "button",
                className: "prog-chip",
                onClick: () => {
                  progressView.filter = null;
                  draw();
                },
              },
              `Showing: ${PROGRESS_STATUS[progressView.filter].label}`,
              el("span", { "aria-hidden": "true" }, " ✕"),
              el("span", { className: "sr-only" }, " (clear)"),
            )]
          : []),
      );

      const head = el(
        "tr",
        {},
        PROGRESS_COLUMNS.map((c) => {
          const active = progressView.key === c.key;
          return el(
            "th",
            {
              scope: "col",
              className: `pc-${c.key}${c.numeric ? " num" : ""}`,
              "aria-sort": active ? (progressView.dir > 0 ? "ascending" : "descending") : "none",
            },
            el(
              "button",
              {
                type: "button",
                className: "th-sort",
                onClick: () => {
                  progressView.dir = active ? -progressView.dir : c.numeric ? -1 : 1;
                  progressView.key = c.key;
                  draw();
                },
              },
              c.label,
              el("span", { className: "sort-mark", "aria-hidden": "true" }, active ? (progressView.dir > 0 ? "▲" : "▼") : ""),
            ),
          );
        }),
        el("th", { scope: "col", className: "pc-menu" }, el("span", { className: "sr-only" }, "Actions")),
      );

      const body = visible.flatMap((r) => {
        const isOpen = progressView.open.has(r.id);
        const tr = el(
          "tr",
          {
            tabindex: "0",
            className: isOpen ? "expanded" : "",
            "aria-haspopup": "menu",
            "aria-expanded": isOpen ? "true" : "false",
            "data-skill-id": r.id,
            onContextmenu: (event) => {
              event.preventDefault();
              openMenu(r, tr, event.clientX, event.clientY);
            },
            // Touch screens have no right-click, so a tap opens the menu.
            onClick: (event) => {
              if (window.matchMedia("(hover: none)").matches) {
                openMenu(r, tr, event.clientX, event.clientY);
              }
            },
            onDblclick: () => {
              if (isOpen) progressView.open.delete(r.id);
              else progressView.open.add(r.id);
              draw();
            },
            onKeydown: (event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                const box = tr.getBoundingClientRect();
                openMenu(r, tr, box.left + 24, box.bottom);
              }
            },
          },
          el(
            "td",
            { className: "pc-skill" },
            el("span", { className: "twisty", "aria-hidden": "true" }, isOpen ? "▾" : "▸"),
            el("strong", {}, r.name),
          ),
          el("td", { className: "pc-last mono" }, formatStamp(r.lastAt)),
          el("td", { className: "pc-current num mono" }, el("span", { className: "score-chip", "data-score": String(Math.round(r.current)) }, String(r.current))),
          el("td", { className: "pc-previous num mono" }, r.previous === null ? el("span", { className: "empty-cell" }, "—") : String(r.previous)),
          el("td", { className: "pc-change num mono" }, changeCell(r.change)),
          el("td", { className: "pc-since num mono" }, changeCell(r.since)),
          el("td", { className: "pc-count num mono" }, String(r.count)),
          el("td", { className: "pc-status" }, progressPill(r.status)),
          el(
            "td",
            { className: "pc-menu" },
            el(
              "button",
              {
                type: "button",
                className: "row-menu-btn",
                "aria-label": `Drill down into ${r.name}`,
                "aria-haspopup": "menu",
                tabindex: "-1",
                onClick: (event) => {
                  event.stopPropagation();
                  const box = event.currentTarget.getBoundingClientRect();
                  openMenu(r, tr, box.right, box.bottom);
                },
              },
              "⋯",
            ),
          ),
        );
        if (!isOpen) {
          return [tr];
        }
        const subs = r.history
          .map((entry, index) => {
            const before = index ? r.history[index - 1].score : null;
            return { entry, index, change: before === null ? null : roundHalf(entry.score - before) };
          })
          .reverse()
          .map(({ entry, index, change }) =>
            el(
              "tr",
              { className: "sub-row" },
              el("td", { className: "pc-skill" }, el("span", { className: "sub-label" }, `Rating ${index + 1} of ${r.count}`)),
              el("td", { className: "pc-last mono" }, formatStamp(entry.created_at)),
              el("td", { className: "pc-current num mono" }, String(entry.score)),
              el(
                "td",
                { className: "pc-previous num mono" },
                index ? String(r.history[index - 1].score) : el("span", { className: "empty-cell" }, "—"),
              ),
              el("td", { className: "pc-change num mono" }, changeCell(change)),
              el("td", { className: "pc-since num mono" }, changeCell(index ? roundHalf(entry.score - r.history[0].score) : null)),
              el("td", { className: "pc-count num mono" }, ""),
              el("td", { className: "pc-status" }, ""),
              el("td", { className: "pc-menu" }, ""),
            ),
          );
        return [tr, ...subs];
      });

      const activity = (player.activity || []).filter(
        (entry) => !query || (entry.text || "").toLowerCase().includes(query),
      );

      tableHost.replaceChildren(
        rows.length
          ? el(
              "p",
              { className: "prog-hint" },
              el("span", { className: "hint-mouse" }, "Right-click a skill (or use ⋯) to drill into its rating history."),
              el("span", { className: "hint-touch" }, "Tap a skill to drill into its rating history."),
              " Click a column to sort.",
            )
          : "",
        rows.length
          ? el(
              "div",
              { className: "table-wrap prog-wrap" },
              el(
                "table",
                { className: "data-table prog-table" },
                el("thead", {}, head),
                el(
                  "tbody",
                  {},
                  body.length
                    ? body
                    : el("tr", {}, el("td", { className: "prog-none", colspan: String(PROGRESS_COLUMNS.length + 1) }, "No skills match.")),
                ),
              ),
            )
          : el("p", { className: "empty" }, "Rate a skill to start a progress history."),
        (player.activity || []).length
          ? el(
              "div",
              { className: "activity" },
              el("h3", { className: "activity-title" }, "Drill activity"),
              el(
                "div",
                { className: "table-wrap prog-wrap log-wrap" },
                el(
                  "table",
                  { className: "data-table prog-table log-table" },
                  el(
                    "thead",
                    {},
                    el("tr", {}, el("th", { scope: "col", className: "pc-last" }, "Timestamp"), el("th", { scope: "col" }, "Activity")),
                  ),
                  el(
                    "tbody",
                    {},
                    activity.length
                      ? activity.map((entry) =>
                          el(
                            "tr",
                            {},
                            el("td", { className: "pc-last mono" }, formatStamp(entry.created_at)),
                            el("td", { className: "activity-text" }, entry.text || ""),
                          ),
                        )
                      : el("tr", {}, el("td", { className: "prog-none", colspan: "2" }, "No activity matches.")),
                  ),
                ),
              ),
            )
          : "",
      );
    }

    draw();

    const summary = rows.length
      ? `${rows.length} rated · ${improved} improved · ${dropped} dropped since previous rating`
      : "";
    return el(
      "section",
      { className: "card progress-card" },
      el(
        "div",
        { className: "prog-head" },
        el("div", { className: "prog-titles" }, el("h2", {}, "Progress"), summary ? el("p", { className: "meta" }, summary) : null),
        el("div", { className: "prog-tools" }, filterHost, rows.length ? search : null),
      ),
      tableHost,
    );
  }

  // GameChanger stats live in a modal opened from the player card. Admins get
  // the editable form; everyone else sees the totals read-only.
  function renderStatsModal(statusText) {
    const player = state.detail;
    if (!player || !statsModalBody) {
      return;
    }
    const number = jersey(player);
    statsModalTitle.textContent = `GameChanger stats — ${number ? `${number} ` : ""}${player.name}`;
    const stats = player.stats || { offense: [], defense: [] };
    if (!canAdmin()) {
      statsModalBody.replaceChildren(
        statsReadOnly("Offense", stats.offense || []),
        statsReadOnly("Defense", stats.defense || []),
      );
      return;
    }
    const status = el("span", { className: "stats-saved meta", role: "status" }, statusText || "");
    statsModalBody.replaceChildren(
      el(
        "p",
        { className: "meta" },
        "Most common offense and defense totals from GameChanger. AVG, OBP, SLG, OPS, and FLD% update when you save.",
      ),
      el(
        "form",
        { className: "form", onSubmit: saveStats },
        statsGroup("Offense", stats.offense || []),
        statsGroup("Defense", stats.defense || []),
        el(
          "div",
          { className: "stats-actions" },
          el("button", { type: "submit", className: "btn btn-primary" }, "Save stats"),
          status,
        ),
      ),
    );
  }

  function openStatsModal() {
    renderStatsModal();
    showDialog(statsModal);
  }

  function closeStatsModal() {
    hideDialog(statsModal);
  }

  // Map a 1-5 value to a tile accent color name.
  function accentForScore(value) {
    const v = Math.round(Number(value) || 0);
    return { 1: "red", 2: "orange", 3: "yellow", 4: "lime", 5: "green" }[v] || "cyan";
  }

  function computeMetrics(player) {
    const items = player.progress || [];
    const rated = items.filter((item) => item.current);
    const values = rated.map((item) => Number(item.current) || 0);
    const avg = values.length ? values.reduce((a, b) => a + b, 0) / values.length : 0;
    const overall = Math.round((avg / 5) * 100);
    let top = null;
    let low = null;
    rated.forEach((item) => {
      const v = Number(item.current) || 0;
      const name = item.skill_name || "Skill";
      if (!top || v > top.value) {
        top = { name, value: v };
      }
      // Track every skill tied at the lowest score so the Focus Area card can
      // list them all (e.g. "Power, Pitching" when both are 2.5).
      if (!low || v < low.value) {
        low = { name, value: v, names: [name] };
      } else if (v === low.value) {
        low.names.push(name);
      }
    });
    const spark = items.map((item) => Number(item.current) || 0);
    const stats = player.stats || {};
    const findStat = (abbr) => {
      const groups = [stats.offense || [], stats.defense || []];
      for (const group of groups) {
        const found = group.find((s) => (s.abbr || "").toUpperCase() === abbr);
        if (found && found.display !== undefined && found.display !== null && found.display !== "") {
          return found.display;
        }
      }
      return null;
    };
    const avgTrend = computeAvgTrend(weeklyAvgSeries(player), player);
    return { rated: rated.length, total: items.length, avg, overall, top, low, spark, avgTrend, findStat };
  }

  // Reconstruct the player's average rating at the end of each week from the raw
  // rating history (latest score per skill as of that moment, averaged).
  function weeklyAvgSeries(player) {
    const ratings = (player.ratings || [])
      .map((r) => ({ skill: r.skill_id, score: Number(r.score) || 0, t: Date.parse(r.created_at) }))
      .filter((r) => r.skill && !Number.isNaN(r.t))
      .sort((a, b) => a.t - b.t);
    if (ratings.length < 2) {
      return [];
    }
    const WEEK = 7 * 24 * 3600 * 1000;
    const tMin = ratings[0].t;
    const tMax = Math.max(ratings[ratings.length - 1].t, Date.now());
    const bounds = [tMin];
    for (let t = tMin + WEEK; t < tMax; t += WEEK) {
      bounds.push(t);
    }
    bounds.push(tMax);
    const avgAsOf = (t) => {
      const latest = new Map();
      for (const r of ratings) {
        if (r.t <= t) {
          latest.set(r.skill, r.score);
        } else {
          break;
        }
      }
      const vals = [...latest.values()];
      return vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : null;
    };
    const series = bounds.map(avgAsOf).filter((v) => v !== null);
    // Keep at most the last 10 weekly points for a compact sparkline.
    return series.slice(-10);
  }

  // Direction + percent for the Avg Rating tile. Uses the server's 7-day
  // comparison (the same number as the roster) when available, else the two
  // most recent weekly averages.
  function computeAvgTrend(series, player) {
    if (!series || series.length < 2) {
      return { series: series || [], direction: "flat", pct: 0 };
    }
    if (player && player.week_change !== null && player.week_change !== undefined) {
      const change = Number(player.week_change) || 0;
      const prior = Number(player.week_prior_avg) || 0;
      const direction = change >= 0.05 ? "up" : change <= -0.05 ? "down" : "flat";
      const pct = direction === "flat" || prior <= 0 ? 0 : Math.round((change / prior) * 100);
      return { series, direction, pct };
    }
    const last = series[series.length - 1];
    const prev = series[series.length - 2];
    const delta = last - prev;
    const eps = 0.049; // ratings move in 0.5 steps; ignore floating-point noise
    const direction = delta > eps ? "up" : delta < -eps ? "down" : "flat";
    const pct = prev > 0 ? Math.round((delta / prev) * 100) : last > 0 ? 100 : 0;
    return { series, direction, pct };
  }

  // A warning triangle with an exclamation point. The stroke/mark inherit the
  // tile's accent color (via currentColor), so it matches the metric number.
  function warningIcon() {
    return svgEl(
      "svg",
      {
        class: "tile-alarm",
        viewBox: "0 0 24 24",
        width: "22",
        height: "22",
        role: "img",
        "aria-label": "Needs attention",
      },
      svgEl("title", {}, "Needs attention"),
      // Rounded triangle outline.
      svgEl("path", {
        d: "M12 3.2 L21.4 19.4 A1.4 1.4 0 0 1 20.2 21.4 H3.8 A1.4 1.4 0 0 1 2.6 19.4 Z",
        fill: "none",
        stroke: "currentColor",
        "stroke-width": "1.8",
        "stroke-linejoin": "round",
      }),
      // Exclamation stem.
      svgEl("line", {
        x1: "12",
        y1: "9.5",
        x2: "12",
        y2: "14.5",
        stroke: "currentColor",
        "stroke-width": "1.9",
        "stroke-linecap": "round",
      }),
      // Exclamation dot.
      svgEl("circle", { cx: "12", cy: "17.4", r: "1.15", fill: "currentColor" }),
    );
  }

  // A gold trophy, pinned to the upper-right corner (used on the Top Skill tile).
  function trophyIcon() {
    return svgEl(
      "svg",
      {
        class: "tile-trophy",
        viewBox: "0 0 24 24",
        width: "22",
        height: "22",
        role: "img",
        "aria-label": "Top skill",
      },
      svgEl("title", {}, "Top skill"),
      // Cup bowl.
      svgEl("path", {
        d: "M6 4 H18 V6 C18 9.3 15.3 12 12 12 C8.7 12 6 9.3 6 6 Z",
        fill: "currentColor",
      }),
      // Left and right handles.
      svgEl("path", {
        d: "M6 5.2 C3.4 5.2 3.4 9 6.3 9.3",
        fill: "none",
        stroke: "currentColor",
        "stroke-width": "1.4",
        "stroke-linecap": "round",
      }),
      svgEl("path", {
        d: "M18 5.2 C20.6 5.2 20.6 9 17.7 9.3",
        fill: "none",
        stroke: "currentColor",
        "stroke-width": "1.4",
        "stroke-linecap": "round",
      }),
      // Stem, base trapezoid, and foot bar.
      svgEl("line", {
        x1: "12",
        y1: "12",
        x2: "12",
        y2: "16",
        stroke: "currentColor",
        "stroke-width": "2",
      }),
      svgEl("path", { d: "M10 16 H14 L15 19 H9 Z", fill: "currentColor" }),
      svgEl("rect", { x: "8", y: "19", width: "8", height: "2", rx: "0.6", fill: "currentColor" }),
    );
  }

  // A three-bar chart, pinned to the upper-right corner (Overall tile). The
  // bars share a vertical gradient built from currentColor, so the fill stays
  // coordinated with the tile accent — the same cyan as the Overall % value.
  function barsIcon() {
    const gradId = "tile-bars-grad";
    return svgEl(
      "svg",
      {
        class: "tile-bars",
        viewBox: "0 0 24 24",
        width: "22",
        height: "22",
        role: "img",
        "aria-label": "Overall progress",
      },
      svgEl("title", {}, "Overall progress"),
      svgEl(
        "defs",
        {},
        svgEl(
          "linearGradient",
          { id: gradId, x1: "0", y1: "0", x2: "0", y2: "1" },
          // Lighter at the top, fuller at the base (matching a bar-chart glyph).
          svgEl("stop", { offset: "0", "stop-color": "currentColor", "stop-opacity": "0.5" }),
          svgEl("stop", { offset: "1", "stop-color": "currentColor", "stop-opacity": "1" }),
        ),
      ),
      // Three rising bars: short, medium, tall.
      svgEl("rect", { x: "3", y: "14", width: "4.6", height: "8", rx: "1.3", fill: `url(#${gradId})` }),
      svgEl("rect", { x: "9.7", y: "9", width: "4.6", height: "13", rx: "1.3", fill: `url(#${gradId})` }),
      svgEl("rect", { x: "16.4", y: "4", width: "4.6", height: "18", rx: "1.3", fill: `url(#${gradId})` }),
    );
  }

  // An up/down trend arrow pinned to the upper-right corner: green when the
  // metric increased week over week, red when it decreased. Returns null for a
  // flat/absent trend so no icon is drawn.
  function trendIcon(trend) {
    const dir = trend && trend.direction;
    if (dir !== "up" && dir !== "down") return null;
    const up = dir === "up";
    return svgEl(
      "svg",
      {
        class: `tile-trend ${dir}`,
        viewBox: "0 0 24 24",
        width: "22",
        height: "22",
        role: "img",
        "aria-label": up ? "Trending up" : "Trending down",
      },
      svgEl("title", {}, up ? "Trending up" : "Trending down"),
      svgEl("path", {
        d: up ? "M12 19 V7 M6.5 12.5 L12 7 L17.5 12.5" : "M12 5 V17 M6.5 11.5 L12 17 L17.5 11.5",
        fill: "none",
        stroke: "currentColor",
        "stroke-width": "2.2",
        "stroke-linecap": "round",
        "stroke-linejoin": "round",
      }),
    );
  }

  function metricTile(opts) {
    const children = [
      el("span", { className: "ribbon" }),
      opts.alarm ? warningIcon() : null,
      opts.trophy ? trophyIcon() : null,
      opts.bars ? barsIcon() : null,
      opts.trend ? trendIcon(opts.trend) : null,
      el("div", { className: "tile-label" }, opts.label),
      el(
        "div",
        {},
        el("span", { className: "tile-value" }, opts.value),
        opts.unit ? el("span", { className: "tile-unit" }, opts.unit) : null,
      ),
    ];
    if (opts.spark && opts.spark.length) {
      children.push(
        el(
          "div",
          { className: "spark" },
          opts.spark.map((v) =>
            el("i", { style: `height:${Math.max(10, Math.round(((Number(v) || 0) / 5) * 100))}%` }),
          ),
        ),
      );
    }
    if (opts.trend && opts.trend.series && opts.trend.series.length >= 2) {
      children.push(trendTag(opts.trend), trendSpark(opts.trend));
    }
    if (opts.records && opts.records.length) {
      const prs = prList(opts.records);
      if (prs) {
        children.push(prs);
      }
    }
    // When a tile shows notes, keep the skill-name foot above the notes block
    // so the bottom-aligned "Add note" button lands at the card's bottom edge
    // (matching the "Add drill" tile).
    if (opts.foot) {
      const footClass = opts.notes ? "tile-foot tile-foot-inline" : "tile-foot";
      children.push(el("div", { className: footClass }, opts.foot));
    }
    if (opts.notes) {
      children.push(notesBlock(opts.notes));
    }
    return el("div", { className: `tile ${opts.accent || "cyan"}` }, ...children);
  }

  // Notes for a given card. Legacy notes without a category belong to "focus".
  function notesForCategory(player, category) {
    const all = Array.isArray(player.notes) ? player.notes : [];
    return all.filter((note) => (note.category || "focus") === category);
  }

  // A running record of coach notes shown inside a tile: history + an
  // "Add note" button (coaches only) that opens the note modal. Notes are
  // grouped by category so each tile keeps its own record.
  function notesBlock(cfg) {
    const items = Array.isArray(cfg.items) ? cfg.items : [];
    const category = cfg.category || "focus";
    const children = [
      el("div", { className: "note-block-head" }, "Coach notes"),
    ];
    if (!items.length) {
      children.push(el("div", { className: "note-empty meta" }, "No notes yet."));
    } else {
      const list = el("ul", { className: "note-list" });
      items.forEach((note) => {
        const del = cfg.canEdit
          ? el(
              "button",
              {
                type: "button",
                className: "note-remove",
                title: "Delete note",
                "aria-label": "Delete note",
                onClick: () => removeNote(note.id),
              },
              "\u00d7",
            )
          : null;
        // Each note shows its date and up to two lines of text; hovering shows
        // the whole note and clicking opens it in a read-only modal.
        const preview = (note.text || "").replace(/\s+/g, " ").trim() || "Untitled note";
        const openBtn = el(
          "button",
          {
            type: "button",
            className: "note-open",
            title: preview,
            onClick: () => openNoteView(note),
          },
          el("span", { className: "note-when meta" }, formatWhen(note.created_at)),
          el("span", { className: "note-preview" }, preview),
        );
        list.append(
          el("li", { className: "note-item" }, openBtn, del),
        );
      });
      children.push(list);
    }
    if (cfg.canEdit) {
      children.push(
        el(
          "div",
          { className: "note-actions" },
          el(
            "button",
            { type: "button", className: "btn note-add", onClick: () => openNoteModal(category) },
            "Add note",
          ),
        ),
      );
    }
    return el("div", { className: "note-block" }, ...children);
  }

  // Render personal-record (PR) notes inside a metric tile, newest first.
  function prList(records) {
    const fmt = (n) => {
      const num = Number(n);
      return Number.isInteger(num) ? String(num) : num.toFixed(2);
    };
    const items = records
      // A record without a delta is a legacy first-entry baseline, not a real PR.
      .filter((rec) => rec.delta !== null && rec.delta !== undefined)
      .slice(0, 6)
      .map((rec) => {
      const unit = rec.unit ? ` ${rec.unit}` : "";
      const num = Number(rec.delta);
      const sign = num > 0 ? "+" : num < 0 ? "\u2212" : "";
      // The achieved value (e.g. "48 MPH") plus the change (e.g. "(+2)").
      const value = `${fmt(rec.value)}${unit}`;
      const change = `(${sign}${fmt(Math.abs(num))})`;
      return el(
        "li",
        { className: "pr-item" },
        el("span", { className: "pr-arrow" }, "\u25B2"),
        el(
          "span",
          { className: "pr-text" },
          el("span", { className: "pr-title" }, "New PR"),
          " \u2014 ",
          el("span", { className: "pr-name" }, rec.label),
          " ",
          el("span", { className: "pr-value" }, value),
          " ",
          el("span", { className: "pr-delta" }, change),
        ),
      );
    });
    if (!items.length) {
      return null;
    }
    return el(
      "ul",
      { className: "pr-list" },
      ...items,
    );
  }

  // A small "week over week" indicator: arrow + percent change.
  function trendTag(trend) {
    const glyph = trend.direction === "up" ? "\u25B2" : trend.direction === "down" ? "\u25BC" : "\u2014";
    const pct = `${trend.pct > 0 ? "+" : ""}${trend.pct}%`;
    return el(
      "div",
      { className: `trend-tag ${trend.direction}` },
      el("span", { className: "trend-arrow" }, glyph),
      el("span", { className: "trend-pct" }, pct),
      el("span", { className: "trend-note" }, "week over week"),
    );
  }

  // A line sparkline of the weekly average rating that fills the tile body.
  function trendSpark(trend) {
    const s = trend.series;
    const n = s.length;
    let lo = Math.min(...s);
    let hi = Math.max(...s);
    if (hi - lo < 1) {
      const mid = (hi + lo) / 2;
      lo = mid - 0.5;
      hi = mid + 0.5;
    }
    const W = 100;
    const H = 100;
    const pad = 8;
    const xAt = (i) => (n === 1 ? W / 2 : (i / (n - 1)) * W);
    const yAt = (v) => H - pad - ((v - lo) / (hi - lo)) * (H - pad * 2);
    const pts = s.map((v, i) => [xAt(i), yAt(v)]);
    const lineD = smoothPathD(pts);
    const areaD = `${lineD} L ${W},${H} L 0,${H} Z`;
    // A vertical gradient fades the fill from the tile accent (top) to
    // transparent (bottom). currentColor resolves to each tile's accent.
    const gradId = `trend-grad-${Math.random().toString(36).slice(2, 9)}`;
    const gradient = svgEl(
      "linearGradient",
      { id: gradId, x1: "0", y1: "0", x2: "0", y2: "1" },
      svgEl("stop", { offset: "0", "stop-color": "currentColor", "stop-opacity": "0.5" }),
      svgEl("stop", { offset: "1", "stop-color": "currentColor", "stop-opacity": "0" }),
    );
    const defs = svgEl("defs", {}, gradient);
    const area = svgEl("path", {
      d: areaD,
      class: "trend-area",
      style: `fill: url(#${gradId}); opacity: 1;`,
    });
    const line = svgEl("path", {
      d: lineD,
      class: "trend-line",
      fill: "none",
      "stroke-width": "2",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
      "vector-effect": "non-scaling-stroke",
    });
    return svgEl(
      "svg",
      {
        viewBox: `0 0 ${W} ${H}`,
        class: "trend-spark",
        preserveAspectRatio: "none",
        "aria-hidden": "true",
      },
      defs,
      area,
      line,
    );
  }

  // Build a smoothed (Catmull-Rom -> cubic Bezier) SVG path through the points
  // so the trendline curves gently instead of forming sharp peaks and valleys.
  function smoothPathD(pts) {
    if (!pts.length) {
      return "";
    }
    if (pts.length < 3) {
      return "M " + pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" L ");
    }
    const t = 1 / 6; // tension; lower = tighter to the points
    const d = [`M ${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`];
    for (let i = 0; i < pts.length - 1; i += 1) {
      const p0 = pts[i - 1] || pts[i];
      const p1 = pts[i];
      const p2 = pts[i + 1];
      const p3 = pts[i + 2] || p2;
      const c1x = p1[0] + (p2[0] - p0[0]) * t;
      const c1y = p1[1] + (p2[1] - p0[1]) * t;
      const c2x = p2[0] - (p3[0] - p1[0]) * t;
      const c2y = p2[1] - (p3[1] - p1[1]) * t;
      d.push(
        `C ${c1x.toFixed(1)},${c1y.toFixed(1)} ${c2x.toFixed(1)},${c2y.toFixed(1)} ` +
          `${p2[0].toFixed(1)},${p2[1].toFixed(1)}`,
      );
    }
    return d.join(" ");
  }

  function playerPhotoUrl(player) {
    return player && player.photo_version
      ? `/api/players/${encodeURIComponent(player.id)}/photo?v=${encodeURIComponent(player.photo_version)}`
      : "";
  }

  // The original is uploaded untouched for websites and social posts; this
  // small copy (longest side 480px) is what the app itself shows.
  const PLAYER_THUMB_SIZE = 480;
  const PLAYER_PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];
  const PLAYER_PHOTO_MAX_MB = 25;

  function makePlayerThumb(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => {
        URL.revokeObjectURL(url);
        const w = img.naturalWidth;
        const h = img.naturalHeight;
        if (!w || !h) {
          reject(new Error("That photo couldn't be read. Try a JPEG or PNG."));
          return;
        }
        const scale = Math.min(1, PLAYER_THUMB_SIZE / Math.max(w, h));
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(w * scale));
        canvas.height = Math.max(1, Math.round(h * scale));
        canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
        canvas.toBlob(
          (blob) => (blob ? resolve({ blob, width: w, height: h }) : reject(new Error("That photo couldn't be read. Try a JPEG or PNG."))),
          "image/jpeg",
          0.85,
        );
      };
      img.onerror = () => {
        URL.revokeObjectURL(url);
        reject(new Error("That photo couldn't be read. Try a JPEG or PNG."));
      };
      img.src = url;
    });
  }

  function uploadPlayerPhoto(playerId, file, thumb, onProgress) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `/api/players/${encodeURIComponent(playerId)}/photo`);
      xhr.setRequestHeader("X-CSRF-Token", state.csrf || "");
      xhr.setRequestHeader("X-File-Name", encodeURIComponent(file.name || "photo"));
      xhr.setRequestHeader("X-Thumb-Length", String(thumb.blob.size));
      xhr.setRequestHeader("X-Photo-Width", String(thumb.width));
      xhr.setRequestHeader("X-Photo-Height", String(thumb.height));
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.upload.addEventListener("progress", (e) => {
        if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100));
      });
      xhr.addEventListener("load", () => {
        let payload = {};
        try {
          payload = JSON.parse(xhr.responseText || "{}");
        } catch (_error) {
          payload = {};
        }
        if (xhr.status >= 200 && xhr.status < 300) resolve(payload);
        else reject(new Error(payload.error || "The photo didn't upload. Try again."));
      });
      xhr.addEventListener("error", () => reject(new Error("The photo upload was interrupted. Check the connection and try again.")));
      xhr.send(new Blob([thumb.blob, file]));
    });
  }

  function applyPlayerPhoto(playerId, view) {
    const version = (view && view.photo_version) || "";
    const photo = (view && view.photo) || null;
    [state.players.find((p) => p.id === playerId), state.detail && state.detail.id === playerId ? state.detail : null, state.player && state.player.id === playerId ? state.player : null]
      .filter(Boolean)
      .forEach((p) => {
        p.photo_version = version;
        if (photo) p.photo = photo;
        else delete p.photo;
      });
    rep.cache = {};
    [rep.preview && rep.preview.report, rep.mine && rep.mine.report]
      .filter((report) => report && report.player && report.player.id === playerId)
      .forEach((report) => {
        report.player.photo_version = version;
      });
    renderShell();
    if (shell.view === "reports") renderReports();
  }

  function photoSizeText(bytes) {
    if (!bytes) return "";
    return bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }

  function renderEditPlayerPhoto(player) {
    const preview = document.getElementById("edit-player-photo-preview");
    const meta = document.getElementById("edit-player-photo-meta");
    const upload = document.getElementById("edit-player-photo-upload");
    const download = document.getElementById("edit-player-photo-download");
    const remove = document.getElementById("edit-player-photo-remove");
    const error = document.getElementById("edit-player-photo-error");
    if (!preview) return;
    error.classList.add("hidden");
    const url = playerPhotoUrl(player);
    fill(preview, url ? el("img", { src: url, alt: `${player.name}'s photo` }) : el("span", { className: "edit-photo-empty" }, shellIcon("camera", "ico"), "No photo"));
    preview.classList.toggle("has-photo", Boolean(url));
    upload.textContent = url ? "Replace photo" : "Upload photo";
    download.classList.toggle("hidden", !url);
    remove.classList.toggle("hidden", !url);
    if (url) {
      download.href = `/api/players/${encodeURIComponent(player.id)}/photo?download=1&v=${encodeURIComponent(player.photo_version)}`;
      const p = player.photo || {};
      const parts = [
        p.width && p.height ? `${p.width} × ${p.height}` : "",
        photoSizeText(p.size),
        (p.type || "").replace("image/", "").toUpperCase(),
      ].filter(Boolean);
      const added = p.at ? `Added ${new Date(p.at).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })}${p.by ? ` by ${p.by}` : ""}.` : "";
      fill(meta, el("span", {}, parts.join(" · ")), added ? el("span", {}, added) : null);
    } else {
      fill(meta, el("span", {}, `Upload the full-size photo (JPEG, PNG or WebP, up to ${PLAYER_PHOTO_MAX_MB} MB). It's kept at full quality for websites and social posts, and saves as soon as it uploads.`));
    }
  }

  function editPhotoPlayer() {
    return state.players.find((p) => p.id === editTargetId) || null;
  }

  async function handleEditPlayerPhoto(file) {
    const player = editPhotoPlayer();
    const error = document.getElementById("edit-player-photo-error");
    const meta = document.getElementById("edit-player-photo-meta");
    const upload = document.getElementById("edit-player-photo-upload");
    if (!player || !file) return;
    const fail = (message) => {
      error.textContent = message;
      error.classList.remove("hidden");
    };
    error.classList.add("hidden");
    if (file.type && !PLAYER_PHOTO_TYPES.includes(file.type)) {
      fail("Use a JPEG, PNG or WebP photo. Ask the photographer for JPEG if you have HEIC, TIFF or RAW files.");
      return;
    }
    if (file.size > PLAYER_PHOTO_MAX_MB * 1024 * 1024) {
      fail(`That photo is ${photoSizeText(file.size)}; the limit is ${PLAYER_PHOTO_MAX_MB} MB. Ask for a web or high-quality JPEG export.`);
      return;
    }
    upload.disabled = true;
    try {
      fill(meta, el("span", {}, "Preparing…"));
      const thumb = await makePlayerThumb(file);
      const view = await uploadPlayerPhoto(player.id, file, thumb, (pct) => fill(meta, el("span", {}, `Uploading… ${pct}%`)));
      applyPlayerPhoto(player.id, view);
      renderEditPlayerPhoto(editPhotoPlayer() || view);
    } catch (err) {
      renderEditPlayerPhoto(player);
      fail(err.message);
    } finally {
      upload.disabled = false;
    }
  }

  async function removeEditPlayerPhoto() {
    const player = editPhotoPlayer();
    if (!player || !window.confirm(`Remove ${String(player.name || "this player").split(/\s+/)[0]}'s photo? Download it first if you don't have a copy.`)) return;
    try {
      const view = await request(`/api/players/${encodeURIComponent(player.id)}/photo`, { method: "DELETE" });
      applyPlayerPhoto(player.id, view);
      renderEditPlayerPhoto(editPhotoPlayer() || view);
    } catch (err) {
      const error = document.getElementById("edit-player-photo-error");
      error.textContent = err.message;
      error.classList.remove("hidden");
    }
  }

  if (document.getElementById("edit-player-photo-file")) {
    const photoInput = document.getElementById("edit-player-photo-file");
    document.getElementById("edit-player-photo-upload").addEventListener("click", () => photoInput.click());
    photoInput.addEventListener("change", () => {
      const file = photoInput.files && photoInput.files[0];
      photoInput.value = "";
      handleEditPlayerPhoto(file);
    });
    document.getElementById("edit-player-photo-remove").addEventListener("click", removeEditPlayerPhoto);
  }

  function renderHero(player, m) {
    const tags = [el("span", { className: "tag on" }, `Overall ${m.overall}%`)];
    if (player.team_year) {
      tags.push(el("span", { className: "tag" }, `${player.team_year} team year`));
    }
    if (player.grad_year) {
      tags.push(el("span", { className: "tag" }, `Class of ${player.grad_year}`));
    }
    if (player.has_login) {
      tags.push(el("span", { className: "tag on" }, "Login set"));
    } else {
      tags.push(el("span", { className: "tag" }, "No login"));
    }
    const idPanel = el(
      "section",
      { className: "card hero-id" },
      el("div", { className: "hero-num" }, jersey(player) || "—"),
      el("div", { className: "hero-name" }, player.name),
      el("div", { className: "hero-sub" }, positionLabel(player) || "Athlete"),
      el("div", { className: "tags" }, tags),
      !isPlayerView() && canFamilyView()
        ? el(
            "button",
            { type: "button", className: "btn btn-sm hero-family", onClick: () => openFamilyModal(player.id) },
            shellIcon("phone", "ico ico-sm"),
            "Family contacts",
          )
        : null,
    );

    const tiles = el(
      "div",
      { className: "tiles" },
      metricTile({
        label: "Overall",
        value: m.overall,
        unit: "%",
        accent: "cyan",
        // A 3-bar chart glyph, gradient-tinted to match the cyan Overall %.
        bars: true,
        spark: m.spark.length ? m.spark : null,
        records: Array.isArray(player.records) ? player.records : null,
        foot: `${m.rated}/${m.total} skills rated`,
      }),
      metricTile({
        label: "Avg Rating",
        value: m.avg ? m.avg.toFixed(1) : "0.0",
        unit: "/5",
        accent: accentForScore(m.avg),
        trend: m.avgTrend,
        foot: "Across rated skills",
      }),
      metricTile({
        label: "Top Skill",
        value: m.top ? m.top.value : "—",
        unit: m.top ? "/5" : "",
        accent: "green",
        // A gold trophy marks the player's strongest skill.
        trophy: Boolean(m.top),
        foot: m.top ? m.top.name : "Rate a skill",
        notes: { items: notesForCategory(player, "top"), canEdit: !isReadOnly(), category: "top" },
      }),
      metricTile({
        label: "Focus Area",
        value: m.low ? m.low.value : "—",
        unit: m.low ? "/5" : "",
        accent: m.low ? accentForScore(m.low.value) : "orange",
        // A focus score of 2.5 or lower flags the card as needing attention.
        alarm: m.low && Number(m.low.value) <= 2.5,
        // List every skill tied at the lowest score, not just one.
        foot: m.low ? (m.low.names || [m.low.name]).join(", ") : "Rate a skill",
        notes: { items: notesForCategory(player, "focus"), canEdit: !isReadOnly(), category: "focus" },
      }),
      drillsTile(player),
    );

    return el("div", { className: "hero" }, idPanel, tiles, gameStatTiles(player, m));
  }

  const statNum = (v) => Number(v) || 0;

  function formatRate(value) {
    if (value === null || value === undefined || !Number.isFinite(value)) return "—";
    const text = value.toFixed(3);
    return text.startsWith("0") ? text.slice(1) : text;
  }

  function totalBases(c) {
    const singles = Math.max(statNum(c.h) - statNum(c.doubles) - statNum(c.triples) - statNum(c.hr), 0);
    return singles + 2 * statNum(c.doubles) + 3 * statNum(c.triples) + 4 * statNum(c.hr);
  }

  // How each GameChanger KPI is built from the raw counts, for the drill-down.
  const GAME_KPIS = [
    {
      abbr: "AVG",
      label: "Batting Avg",
      accent: "yellow",
      formula: "Hits ÷ At bats",
      compute: (c) => (statNum(c.ab) ? statNum(c.h) / statNum(c.ab) : null),
      math: (c) => `${statNum(c.h)} ÷ ${statNum(c.ab)}`,
      inputs: [["H", "Hits", "h"], ["AB", "At bats", "ab"]],
    },
    {
      abbr: "OBP",
      label: "On-Base %",
      accent: "cyan",
      formula: "(Hits + Walks + Hit by pitch) ÷ (At bats + Walks + Hit by pitch + Sacrifice flies)",
      compute: (c) => {
        const chances = statNum(c.ab) + statNum(c.bb) + statNum(c.hbp) + statNum(c.sf);
        return chances ? (statNum(c.h) + statNum(c.bb) + statNum(c.hbp)) / chances : null;
      },
      math: (c) =>
        `(${statNum(c.h)} + ${statNum(c.bb)} + ${statNum(c.hbp)}) ÷ (${statNum(c.ab)} + ${statNum(c.bb)} + ${statNum(c.hbp)} + ${statNum(c.sf)})`,
      inputs: [["H", "Hits", "h"], ["BB", "Walks", "bb"], ["HBP", "Hit by pitch", "hbp"], ["AB", "At bats", "ab"], ["SF", "Sacrifice flies", "sf"]],
    },
    {
      abbr: "SLG",
      label: "Slugging",
      accent: "orange",
      formula: "Total bases ÷ At bats (single = 1, double = 2, triple = 3, home run = 4)",
      compute: (c) => (statNum(c.ab) ? totalBases(c) / statNum(c.ab) : null),
      math: (c) => `${totalBases(c)} total bases ÷ ${statNum(c.ab)}`,
      inputs: [["H", "Hits", "h"], ["2B", "Doubles", "doubles"], ["3B", "Triples", "triples"], ["HR", "Home runs", "hr"], ["AB", "At bats", "ab"]],
    },
    {
      abbr: "OPS",
      label: "OPS",
      accent: "lime",
      formula: "On-base % + Slugging",
      compute: (c) => {
        const obp = GAME_KPIS[1].compute(c);
        const slg = GAME_KPIS[2].compute(c);
        return obp === null || slg === null ? null : obp + slg;
      },
      math: (c) => `${formatRate(GAME_KPIS[1].compute(c))} + ${formatRate(GAME_KPIS[2].compute(c))}`,
      inputs: [["H", "Hits", "h"], ["BB", "Walks", "bb"], ["HBP", "Hit by pitch", "hbp"], ["AB", "At bats", "ab"], ["SF", "Sacrifice flies", "sf"]],
    },
    {
      abbr: "FLD%",
      label: "Fielding %",
      accent: "green",
      formula: "(Putouts + Assists) ÷ (Putouts + Assists + Errors)",
      compute: (c) => {
        const chances = statNum(c.po) + statNum(c.a) + statNum(c.e);
        return chances ? (statNum(c.po) + statNum(c.a)) / chances : null;
      },
      math: (c) => `(${statNum(c.po)} + ${statNum(c.a)}) ÷ (${statNum(c.po)} + ${statNum(c.a)} + ${statNum(c.e)})`,
      inputs: [["PO", "Putouts", "po"], ["A", "Assists", "a"], ["E", "Errors", "e"]],
    },
  ];

  function gameStatTiles(player, m) {
    return el(
      "div",
      { className: "game-kpis", "aria-label": "GameChanger stats" },
      GAME_KPIS.map((kpi) => {
        const tile = metricTile({ label: kpi.label, value: m.findStat(kpi.abbr) ?? "—", accent: kpi.accent, foot: "GameChanger" });
        tile.classList.add("kpi-drill");
        tile.tabIndex = 0;
        tile.title = "Right-click (or tap) for details";
        tile.setAttribute("aria-haspopup", "menu");
        const open = (x, y) => openKpiMenu(player, kpi, tile, x, y);
        tile.addEventListener("contextmenu", (event) => {
          event.preventDefault();
          open(event.clientX, event.clientY);
        });
        tile.addEventListener("click", (event) => open(event.clientX, event.clientY));
        tile.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " " || event.key === "ContextMenu" || (event.shiftKey && event.key === "F10")) {
            event.preventDefault();
            const box = tile.getBoundingClientRect();
            open(box.left + 12, box.bottom - 8);
          }
        });
        return tile;
      }),
    );
  }

  function openKpiMenu(player, kpi, tile, x, y) {
    const counts = (player.stats && player.stats.counts) || {};
    const value = formatRate(kpi.compute(counts));
    const items = [
      { label: "How it's calculated", icon: "formula", action: () => openKpiDetail(player, kpi, "calc") },
    ];
    if (state.can.view_all) {
      items.push({ label: "Team ranking", icon: "ranking", action: () => openKpiDetail(player, kpi, "rank") });
    }
    showContextMenu({
      title: kpi.label,
      sub: `${player.name} · ${value}`,
      groups: [
        { label: "Drill down", items },
        { label: "GameChanger", items: [{ label: "All game stats", icon: "view", action: openStatsModal }] },
      ],
      row: tile,
      x,
      y,
    });
  }

  function kpiRanking(player, kpi) {
    const pool = state.players.filter((p) => !player.team_id || p.team_id === player.team_id);
    const rows = pool.map((p) => {
      const raw = p.id === player.id && player.stats && player.stats.counts ? player.stats.counts : p.stats || {};
      return { player: p, value: kpi.compute(raw) };
    });
    const ranked = rows.filter((r) => r.value !== null).sort((a, b) => b.value - a.value);
    const noData = rows.filter((r) => r.value === null);
    const avg = ranked.length ? ranked.reduce((sum, r) => sum + r.value, 0) / ranked.length : null;
    return { ranked, noData, avg };
  }

  function ordinal(n) {
    const s = ["th", "st", "nd", "rd"];
    const v = n % 100;
    return n + (s[(v - 20) % 10] || s[v] || s[0]);
  }

  function openKpiDetail(player, kpi, focus) {
    const counts = (player.stats && player.stats.counts) || {};
    const value = kpi.compute(counts);
    kpiModalTitle.textContent = `${kpi.label} — ${player.name}`;

    const calc = el(
      "section",
      { className: "kpi-section", id: "kpi-calc" },
      el("h4", {}, "How it's calculated"),
      el("p", { className: "kpi-formula" }, kpi.formula),
      el(
        "p",
        { className: "kpi-math" },
        value === null ? "Not enough game data yet." : `${kpi.math(counts)} = `,
        value === null ? null : el("strong", { className: `kpi-result ${kpi.accent}` }, formatRate(value)),
      ),
      el(
        "table",
        { className: "kpi-inputs" },
        el("thead", {}, el("tr", {}, el("th", {}, "Stat"), el("th", {}, ""), el("th", {}, "Total"))),
        el(
          "tbody",
          {},
          kpi.inputs.map(([abbr, name, key]) =>
            el("tr", {}, el("td", { className: "mono" }, abbr), el("td", {}, name), el("td", { className: "num" }, String(statNum(counts[key])))),
          ),
        ),
      ),
    );

    const sections = [calc];
    if (state.can.view_all) {
      const { ranked, noData, avg } = kpiRanking(player, kpi);
      const place = ranked.findIndex((r) => r.player.id === player.id);
      const team = teamById(player.team_id);
      const best = ranked.length ? ranked[0].value : 0;
      sections.push(
        el(
          "section",
          { className: "kpi-section", id: "kpi-rank" },
          el("h4", {}, "Team ranking"),
          el(
            "p",
            { className: "meta" },
            place >= 0 ? `${ordinal(place + 1)} of ${ranked.length}` : "Not ranked yet",
            team ? ` on ${team.name}` : "",
            avg !== null ? ` · Team average ${formatRate(avg)}` : "",
          ),
          el(
            "ol",
            { className: "kpi-rank-list" },
            ranked.map((r, i) =>
              el(
                "li",
                { className: "kpi-rank-row" + (r.player.id === player.id ? " me" : "") },
                el("span", { className: "kpi-rank-pos" }, String(i + 1)),
                el("span", { className: "kpi-rank-name" }, r.player.name),
                el(
                  "span",
                  { className: "kpi-rank-bar" },
                  el("i", { className: kpi.accent, style: `width:${best ? Math.max(4, Math.round((r.value / best) * 100)) : 0}%` }),
                ),
                el("span", { className: "kpi-rank-val" }, formatRate(r.value)),
              ),
            ),
          ),
          noData.length
            ? el("p", { className: "meta" }, `No data yet: ${noData.map((r) => r.player.name).join(", ")}`)
            : null,
        ),
      );
    }
    kpiModalBody.replaceChildren(...sections);
    showDialog(kpiModal);
    const target = kpiModalBody.querySelector(focus === "rank" ? "#kpi-rank" : "#kpi-calc");
    if (target) target.scrollIntoView({ block: "start" });
  }

  // Only http(s) links may become clickable anchors (blocks javascript:/data:).
  function safeLink(url) {
    return typeof url === "string" && /^https?:\/\//i.test(url.trim());
  }

  // "Skills Assigned" tile: a bulleted list of up to 10 development drills.
  // Compact the free-text drill cadence for display, e.g.
  // "3x per week" -> "3x-pw", "Daily warmup" -> "Daily", "Weekly" -> "pw".
  function abbreviateFreq(text) {
    if (!text) {
      return "";
    }
    let s = String(text).trim();
    if (/\bdaily\b/i.test(s)) {
      return "Daily";
    }
    s = s
      .replace(/\btimes\b/gi, "x")
      .replace(/\bper\s*week\b/gi, "pw")
      .replace(/\bper\s*day\b/gi, "pd")
      .replace(/\bper\s*month\b/gi, "pm")
      .replace(/\bweekly\b/gi, "pw")
      .replace(/\bmonthly\b/gi, "pm")
      .replace(/\/\s*week\b/gi, "-pw")
      .replace(/\/\s*day\b/gi, "-pd")
      .replace(/\/\s*month\b/gi, "-pm");
    // Join a count like "3x pw" into "3x-pw".
    s = s.replace(/(\d+)\s*x\s*[-\s]*\s*(pw|pd|pm)\b/gi, "$1x-$2");
    return s.replace(/\s+/g, " ").trim();
  }

  function drillsTile(player) {
    const readOnly = isReadOnly();
    const drills = Array.isArray(player.drills) ? player.drills : [];
    const children = [
      el("span", { className: "ribbon" }),
      el("div", { className: "tile-label" }, "Skills Assigned"),
    ];
    if (!drills.length) {
      children.push(el("div", { className: "drill-empty meta" }, "No drills assigned yet."));
    } else {
      children.push(
        el(
          "div",
          { className: "drill-head" },
          el("span", { className: "drill-head-name" }, "Skill Name"),
          el("span", { className: "drill-head-dur" }, "Duration"),
        ),
      );
      const list = el("ul", { className: "drill-list" });
      drills.slice(0, 10).forEach((drill) => {
        const label = safeLink(drill.link)
          ? el(
              "a",
              {
                className: "drill-link",
                href: drill.link,
                target: "_blank",
                rel: "noopener noreferrer",
                onClick: () => logDrillOpen(player.id, drill.name),
              },
              drill.name,
            )
          : el("span", { className: "drill-name" }, drill.name);
        const freq = el(
          "span",
          { className: "drill-freq meta", title: drill.frequency || "" },
          abbreviateFreq(drill.frequency) || "\u2014",
        );
        const remove = readOnly
          ? null
          : el(
              "button",
              {
                type: "button",
                className: "drill-remove",
                title: `Remove ${drill.name}`,
                "aria-label": `Remove ${drill.name}`,
                onClick: () => removeDrill(player.id, drill),
              },
              "\u00d7",
            );
        list.append(
          el(
            "li",
            { className: "drill-item" },
            el("span", { className: "drill-name-cell" }, label),
            el("span", { className: "drill-dur-cell" }, freq, remove),
          ),
        );
      });
      children.push(list);
    }
    if (!readOnly) {
      const full = drills.length >= 10;
      children.push(
        el(
          "div",
          { className: "drill-actions" },
          el(
            "button",
            {
              type: "button",
              className: "btn drill-add",
              disabled: full || undefined,
              onClick: () => openDrillModal(player.id),
            },
            full ? "Max 10 drills" : "Add drill",
          ),
        ),
      );
    }
    return el("div", { className: "tile blue drill-tile" }, ...children);
  }

  async function removeDrill(playerId, drill) {
    if (!window.confirm(`Remove drill "${drill.name}"?`)) {
      return;
    }
    try {
      await request(
        `/api/players/${encodeURIComponent(playerId)}/drills/${encodeURIComponent(drill.id)}`,
        { method: "DELETE" },
      );
      await loadDetail(state.selectedId);
    } catch (error) {
      showError(error.message);
    }
  }

  function openDrillModal(playerId) {
    drillTargetId = playerId;
    drillForm.reset();
    if (typeof drillModal.showModal === "function") {
      drillModal.showModal();
    } else {
      drillModal.setAttribute("open", "");
    }
    document.getElementById("drill-name").focus();
  }

  function closeDrillModal() {
    if (drillModal.open) {
      drillModal.close();
    }
    drillForm.reset();
    drillTargetId = null;
  }

  function statsGroup(title, items) {
    const counts = items.filter((item) => item.kind === "count");
    const computed = items.filter((item) => item.kind === "computed");
    return el(
      "div",
      { className: "stat-group" },
      el("h3", {}, title),
      el("div", { className: "stat-grid" }, counts.map(statInput)),
      el("div", { className: "stat-rates" }, computed.map(statChip)),
    );
  }

  function statsReadOnly(title, items) {
    return el(
      "div",
      { className: "stat-group" },
      el("h3", {}, title),
      el(
        "div",
        { className: "stat-rates" },
        items.map((item) =>
          el(
            "div",
            { className: "stat-chip", title: item.label || item.abbr },
            el("span", { className: "stat-abbr" }, item.abbr || item.key),
            el("strong", {}, item.display !== undefined && item.display !== null ? item.display : String(item.value)),
          ),
        ),
      ),
    );
  }

  function statInput(item) {
    return el(
      "label",
      { className: "stat-field" },
      el("span", { className: "stat-abbr", title: item.label || item.abbr }, item.abbr || item.key),
      el("input", {
        name: item.key,
        type: "number",
        min: "0",
        max: "9999",
        step: item.key === "inn" ? "0.1" : "1",
        value: item.value === undefined || item.value === null ? 0 : item.value,
        "aria-label": item.label || item.abbr || item.key,
      }),
    );
  }

  function statChip(item) {
    return el(
      "div",
      { className: "stat-chip", title: item.label || item.abbr },
      el("span", { className: "stat-abbr" }, item.abbr || item.key),
      el("strong", {}, item.display || "—"),
    );
  }

  async function loadPlayers(preferredId) {
    const data = await request("/api/players");
    state.players = data.players || [];
    const nextId = preferredId || state.selectedId;
    const pool = teamPlayers().length ? teamPlayers() : state.players;
    const exists = state.players.some((player) => player.id === nextId);
    state.selectedId = exists ? nextId : (pool[0] && pool[0].id) || null;
    renderRoster();
    renderBrandMeta();
    renderPlayerLogins();
    renderManagePlayers();
    renderShell();
    if (state.selectedId) {
      await loadDetail(state.selectedId);
    } else {
      state.detail = null;
      renderDetail();
    }
  }

  async function loadDetail(playerId) {
    state.detail = await request(`/api/players/${encodeURIComponent(playerId)}`);
    state.selectedId = playerId;
    const listed = state.players.find((player) => player.id === playerId);
    if (listed) {
      listed.week_change = state.detail.week_change;
    }
    // Players have no roster list; coaches and staff keep the active row in sync.
    if (state.role !== "player") {
      renderRoster();
    }
    renderDetail();
    if (shell.view === "home") {
      renderShell();
    }
  }

  async function selectPlayer(playerId) {
    try {
      await loadDetail(playerId);
    } catch (error) {
      showError(error.message);
    }
  }

  // Per-skill editable metric shown on the far right of a skill box.
  const SKILL_METRICS = {
    Hitting: {
      key: "exit_velo",
      heading: "Exit Velo",
      unit: "MPH",
      min: 0,
      max: 200,
      step: 0.01,
      aria: "Exit velocity in MPH",
    },
    Power: {
      key: "distance",
      heading: "Distance",
      unit: "Feet",
      min: 0,
      max: 1000,
      step: 0.01,
      aria: "Hitting distance in feet",
    },
    "Base running": {
      key: "base_time",
      heading: "Home to first",
      unit: "(s)",
      min: 0,
      max: 60,
      step: 0.01,
      aria: "Base-running time in seconds",
    },
    Pitching: {
      key: "pitch_velo",
      heading: "Velocity",
      unit: "MPH",
      min: 0,
      max: 200,
      step: 0.01,
      aria: "Pitching velocity in MPH",
    },
    Throwing: {
      key: "throw_speed",
      heading: "IF Velo",
      unit: "MPH",
      min: 0,
      max: 200,
      step: 0.01,
      aria: "Infield throwing velocity in MPH",
    },
  };

  // ---- Measurement trends --------------------------------------------------
  const MEASURES = Object.values(SKILL_METRICS).map((spec) => ({
    key: spec.key,
    label: spec.heading,
    unit: spec.unit.replace(/[()]/g, ""),
    higher: spec.key !== "base_time",
    spec,
  }));
  const BUILTIN_MEASURES = MEASURES.length;
  const trendCache = { id: "", data: null };
  const MEASURE_RANGES = [["season", "This season"], ["year", "Last 12 months"], ["all", "All time"]];
  let measureRange = readStored("idev.measureRange", "season");

  function setMeasureTypes(types) {
    if (!Array.isArray(types)) return;
    const custom = types.filter((t) => t.custom).map((t) => ({
      key: t.key,
      label: t.label,
      unit: t.unit || "",
      higher: t.higher_better,
      custom: true,
      spec: { min: 0, max: 100000, step: 0.01, aria: t.unit ? `${t.label} in ${t.unit}` : t.label },
    }));
    MEASURES.splice(BUILTIN_MEASURES, MEASURES.length - BUILTIN_MEASURES, ...custom);
  }

  function rangeStart(seasonStart) {
    if (measureRange === "season") return seasonStart || "";
    if (measureRange === "year") {
      const d = new Date();
      d.setFullYear(d.getFullYear() - 1);
      return ymd(d);
    }
    return "";
  }

  function inRange(points, seasonStart) {
    const start = rangeStart(seasonStart);
    return start ? points.filter((p) => p[0] >= start) : points;
  }

  function rangeLabel() {
    return (MEASURE_RANGES.find(([k]) => k === measureRange) || MEASURE_RANGES[0])[1].toLowerCase();
  }

  function rangeChips(onChange) {
    return el(
      "div",
      { className: "chips trend-range", role: "group", "aria-label": "Date range" },
      MEASURE_RANGES.map(([key, label]) =>
        el("button", {
          type: "button",
          className: "chip" + (measureRange === key ? " on" : ""),
          "aria-pressed": String(measureRange === key),
          onClick: () => {
            measureRange = key;
            writeStored("idev.measureRange", key);
            onChange();
          },
        }, label),
      ),
    );
  }

  function measureMeta(key) {
    return MEASURES.find((m) => m.key === key) || MEASURES[0];
  }

  function measureDate(day, withYear) {
    const d = parseYmd(day);
    const opts = { month: "short", day: "numeric" };
    if (withYear || d.getFullYear() !== new Date().getFullYear()) opts.year = "numeric";
    return d.toLocaleDateString(undefined, opts);
  }

  function measureValue(value, meta) {
    return `${Math.round(value * 10) / 10} ${meta.unit}`.trim();
  }

  // Positive when the change is an improvement (times improve as they drop).
  function measureChange(first, last, meta) {
    if (first === null || first === undefined || last === null || last === undefined) return null;
    const diff = Math.round((last - first) * 100) / 100;
    return { diff, better: diff === 0 ? 0 : (diff > 0) === meta.higher ? 1 : -1 };
  }

  function changeTag(change, meta, since) {
    if (!change) return null;
    const sign = change.diff > 0 ? "+" : "";
    return el(
      "span",
      { className: "trend-change" + (change.better > 0 ? " up" : change.better < 0 ? " down" : "") },
      `${sign}${change.diff} ${meta.unit}`.trim(),
      since ? el("span", { className: "meta" }, ` since ${since}`) : null,
    );
  }

  // A line chart of dated values. `lines` are [{points: [[date, value]], cls, label}].
  function trendChart(lines, opts = {}) {
    const W = opts.width || 320;
    const H = opts.height || 90;
    const axes = Boolean(opts.axes);
    const pad = axes ? { l: 40, r: 12, t: 12, b: 24 } : { l: 4, r: 4, t: 6, b: 6 };
    const all = lines.flatMap((l) => l.points);
    if (!all.length) return null;
    const time = (d) => parseYmd(d).getTime();
    let x0 = Math.min(...all.map((p) => time(p[0])));
    let x1 = Math.max(...all.map((p) => time(p[0])));
    if (x0 === x1) {
      x0 -= 86400000;
      x1 += 86400000;
    }
    let y0 = Math.min(...all.map((p) => p[1]));
    let y1 = Math.max(...all.map((p) => p[1]));
    const span = y1 - y0 || Math.max(1, Math.abs(y1) * 0.1);
    y0 -= span * 0.15;
    y1 += span * 0.15;
    const sx = (d) => pad.l + ((time(d) - x0) / (x1 - x0)) * (W - pad.l - pad.r);
    const sy = (v) => H - pad.b - ((v - y0) / (y1 - y0)) * (H - pad.t - pad.b);
    const parts = [];
    if (axes) {
      for (let i = 0; i <= 3; i += 1) {
        const v = y0 + ((y1 - y0) * i) / 3;
        const y = sy(v);
        parts.push(svgEl("line", { x1: pad.l, x2: W - pad.r, y1: y, y2: y, class: "trend-grid" }));
        parts.push(svgEl("text", { x: pad.l - 6, y: y + 3, class: "trend-axis", "text-anchor": "end" }, String(Math.round(v * 10) / 10)));
      }
      const first = all.reduce((a, p) => (p[0] < a ? p[0] : a), all[0][0]);
      const last = all.reduce((a, p) => (p[0] > a ? p[0] : a), all[0][0]);
      parts.push(svgEl("text", { x: pad.l, y: H - 6, class: "trend-axis" }, measureDate(first)));
      if (last !== first) parts.push(svgEl("text", { x: W - pad.r, y: H - 6, class: "trend-axis", "text-anchor": "end" }, measureDate(last)));
    }
    lines.forEach((line) => {
      const pts = [...line.points].sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
      if (!pts.length) return;
      const d = pts.map((p, i) => `${i ? "L" : "M"}${sx(p[0]).toFixed(1)} ${sy(p[1]).toFixed(1)}`).join(" ");
      const group = svgEl("g", { class: `trend-series ${line.cls || ""}`, "data-id": line.id || "" });
      if (line.label) group.append(svgEl("title", {}, line.label));
      group.append(svgEl("path", { d, class: "trend-line" }));
      if (line.dots !== false) {
        pts.forEach((p) =>
          group.append(svgEl("circle", { cx: sx(p[0]).toFixed(1), cy: sy(p[1]).toFixed(1), r: axes ? 3.5 : 2.4, class: "trend-dot" }, svgEl("title", {}, `${line.label ? `${line.label} · ` : ""}${measureDate(p[0], true)}: ${p[1]}${opts.unit ? ` ${opts.unit}` : ""}`))),
        );
      }
      parts.push(group);
    });
    return svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: `trend-chart${axes ? " big" : ""}`, role: "img", "aria-label": opts.aria || "Trend chart" }, parts);
  }

  function metricSpark(m) {
    if (!m.trend || m.trend.length < 2) return null;
    return trendChart([{ points: m.trend, cls: "me", dots: false }], { width: 64, height: 18, aria: `${m.label} trend` });
  }

  function seriesFor(history, key) {
    return (history || []).filter((h) => h.metric === key).map((h) => [h.date, h.value]);
  }

  function renderTrendsCard(player) {
    const body = el("div", { className: "trend-tiles" }, el("p", { className: "meta" }, "Loading measurements…"));
    const card = el(
      "section",
      { className: "card trends-card" },
      el(
        "div",
        { className: "profile-head" },
        el("h2", {}, "Measurement trends"),
        el("span", { className: "trend-head-range" }),
        canAdmin() && !isPlayerView()
          ? el("button", { type: "button", className: "btn btn-sm", onClick: () => openTrendModal(player, (trendCache.data && firstMeasured(trendCache.data.history)) || MEASURES[0].key, true) }, shellIcon("plus", "ico ico-sm"), "Add measurement")
          : null,
      ),
      body,
    );
    const draw = () => {
      fill(card.querySelector(".trend-head-range"), rangeChips(draw));
      drawTrendTiles(body, player, trendCache.data);
    };
    if (trendCache.id === player.id && trendCache.data) draw();
    request(`/api/players/${encodeURIComponent(player.id)}/measurements`)
      .then((data) => {
        if (!card.isConnected) return;
        trendCache.id = player.id;
        trendCache.data = data;
        setMeasureTypes(data.types);
        draw();
      })
      .catch((error) => fill(body, el("p", { className: "meta" }, error.message)));
    return card;
  }

  function firstMeasured(history) {
    const hit = MEASURES.find((m) => (history || []).some((h) => h.metric === m.key));
    return hit ? hit.key : "";
  }

  function drawTrendTiles(body, player, data) {
    if (!data) return;
    const admin = canAdmin() && !isPlayerView();
    const tiles = MEASURES.map((meta) => {
      const ever = seriesFor(data.history, meta.key);
      if (!ever.length && (!admin || meta.custom)) return null;
      const pts = inRange(ever, data.season_start);
      const avg = data.team_avg ? inRange((data.team_avg[meta.key] || []).map((p) => [p[0], p[1]]), data.season_start) : [];
      const last = pts.length ? pts[pts.length - 1] : null;
      const change = pts.length > 1 ? measureChange(pts[0][1], last[1], meta) : null;
      return el(
        "button",
        { type: "button", className: "trend-tile" + (pts.length ? "" : " empty"), onClick: () => openTrendModal(player, meta.key, !pts.length) },
        el("span", { className: "trend-tile-head" }, el("span", { className: "trend-tile-label" }, meta.label), last ? el("span", { className: "meta" }, measureDate(last[0])) : null),
        last
          ? el("span", { className: "trend-tile-value" }, String(last[1]), el("small", {}, ` ${meta.unit}`))
          : el("span", { className: "trend-tile-value none" }, "—"),
        pts.length
          ? trendChart([...(avg.length > 1 ? [{ points: avg, cls: "avg", dots: false, label: "Team average" }] : []), { points: pts, cls: "me", label: player.name }], { width: 200, height: 54, unit: meta.unit, aria: `${meta.label} over time` })
          : el("span", { className: "meta trend-tile-empty" }, ever.length ? `None ${rangeLabel() === "all time" ? "yet" : rangeLabel()}` : "No measurements yet"),
        change ? changeTag(change, meta, measureDate(pts[0][0])) : pts.length === 1 ? el("span", { className: "meta" }, "One measurement so far") : null,
      );
    }).filter(Boolean);
    if (!tiles.length) {
      fill(body, el("p", { className: "meta" }, "No measurements yet. Your coach adds them after testing."));
      return;
    }
    fill(
      body,
      tiles,
      data.team_avg && Object.values(data.team_avg).some((p) => p.length > 1)
        ? el("p", { className: "trend-legend" }, el("span", { className: "trend-key me" }), player.name, el("span", { className: "trend-key avg" }), `${data.team_name || "Team"} average`)
        : null,
    );
  }

  const trendModal = document.getElementById("trend-modal");
  const trendModalUi = { player: null, metric: "", adding: false, editing: "" };

  function openTrendModal(player, metric, adding) {
    if (!trendModal) return;
    trendModalUi.player = player;
    trendModalUi.metric = metric || MEASURES[0].key;
    trendModalUi.adding = Boolean(adding) && canAdmin() && !isPlayerView();
    trendModalUi.editing = "";
    drawTrendModal();
    if (!trendModal.open) showDialog(trendModal);
  }

  async function afterMeasureChange(result) {
    if (trendCache.data && result && result.history) trendCache.data.history = result.history;
    try {
      const fresh = await request(`/api/players/${encodeURIComponent(trendModalUi.player.id)}/measurements`);
      setMeasureTypes(fresh.types);
      trendCache.id = trendModalUi.player.id;
      trendCache.data = fresh;
    } catch (_error) {
      // The dialog still shows the saved history from the write.
    }
    drawTrendModal();
    if (state.selectedId === trendModalUi.player.id) loadDetail(state.selectedId).catch(() => {});
  }

  function drawTrendModal() {
    const player = trendModalUi.player;
    const data = trendCache.id === player.id ? trendCache.data : null;
    const meta = measureMeta(trendModalUi.metric);
    const admin = canAdmin() && !isPlayerView();
    const start = rangeStart(data && data.season_start);
    const allEntries = data ? (data.history || []).filter((h) => h.metric === meta.key) : [];
    const entries = start ? allEntries.filter((h) => h.date >= start) : allEntries;
    const pts = entries.map((h) => [h.date, h.value]);
    const avg = data && data.team_avg ? inRange((data.team_avg[meta.key] || []).map((p) => [p[0], p[1]]), data.season_start) : [];
    document.getElementById("trend-title").textContent = `${meta.label} — ${player.name}`;
    const best = pts.length ? (meta.higher ? Math.max : Math.min)(...pts.map((p) => p[1])) : null;
    const change = pts.length > 1 ? measureChange(pts[0][1], pts[pts.length - 1][1], meta) : null;
    const lastAvg = avg.length ? avg[avg.length - 1][1] : null;
    const today = ymd(new Date());

    const addForm = () => {
      const date = el("input", { type: "date", name: "date", value: today, max: today, required: true, "aria-label": "Date measured" });
      const value = el("input", { type: "number", name: "value", min: String(meta.spec.min), max: String(meta.spec.max), step: String(meta.spec.step), inputmode: "decimal", required: true, placeholder: meta.unit, "aria-label": meta.spec.aria });
      const form = el(
        "form",
        { className: "trend-add", autocomplete: "off" },
        el("label", {}, el("span", { className: "meta" }, "Date"), date),
        el("label", {}, el("span", { className: "meta" }, `${meta.label} (${meta.unit})`), value),
        el("button", { type: "submit", className: "btn btn-primary" }, shellIcon("plus", "ico ico-sm"), "Add"),
      );
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        try {
          const result = await request(`/api/players/${encodeURIComponent(player.id)}/measurements`, { method: "POST", body: JSON.stringify({ date: date.value, values: { [meta.key]: value.value } }) });
          trendModalUi.adding = false;
          await afterMeasureChange(result);
        } catch (error) {
          showError(error.message);
        }
      });
      window.setTimeout(() => value.focus(), 0);
      return form;
    };

    const row = (h) => {
      if (trendModalUi.editing === h.id) {
        const date = el("input", { type: "date", value: h.date, max: today, "aria-label": "Date measured" });
        const value = el("input", { type: "number", value: String(h.value), min: String(meta.spec.min), max: String(meta.spec.max), step: String(meta.spec.step), inputmode: "decimal", "aria-label": meta.spec.aria });
        const save = async () => {
          try {
            const result = await request(`/api/players/${encodeURIComponent(player.id)}/measurements/${encodeURIComponent(h.id)}`, { method: "PUT", body: JSON.stringify({ date: date.value, value: value.value }) });
            trendModalUi.editing = "";
            await afterMeasureChange(result);
          } catch (error) {
            showError(error.message);
          }
        };
        value.addEventListener("keydown", (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            save();
          }
        });
        return el(
          "tr",
          { className: "editing" },
          el("td", {}, date),
          el("td", {}, value),
          el("td", {}, ""),
          el("td", { className: "trend-row-tools" },
            el("button", { type: "button", className: "btn btn-sm btn-primary", onClick: save }, "Save"),
            el("button", { type: "button", className: "btn btn-sm", onClick: () => { trendModalUi.editing = ""; drawTrendModal(); } }, "Cancel")),
        );
      }
      return el(
        "tr",
        {},
        el("td", {}, measureDate(h.date, true)),
        el("td", {}, el("strong", {}, String(h.value)), ` ${meta.unit}`, h.value === best && pts.length > 1 ? el("span", { className: "contact-tag primary trend-best" }, "Best") : null),
        el("td", { className: "meta" }, h.baseline ? "Earlier value" : h.by || ""),
        admin
          ? el("td", { className: "trend-row-tools" },
              el("button", { type: "button", className: "icon-btn", title: "Edit", "aria-label": `Edit ${measureDate(h.date, true)}`, onClick: () => { trendModalUi.editing = h.id; drawTrendModal(); } }, menuIcon("edit")),
              el("button", {
                type: "button",
                className: "icon-btn danger",
                title: "Delete",
                "aria-label": `Delete ${measureDate(h.date, true)}`,
                onClick: async () => {
                  if (!window.confirm(`Delete the ${meta.label} of ${h.value} ${meta.unit} from ${measureDate(h.date, true)}?`)) return;
                  try {
                    await afterMeasureChange(await request(`/api/players/${encodeURIComponent(player.id)}/measurements/${encodeURIComponent(h.id)}`, { method: "DELETE" }));
                  } catch (error) {
                    showError(error.message);
                  }
                },
              }, menuIcon("delete")))
          : el("td", {}, ""),
      );
    };

    fill(
      document.getElementById("trend-body"),
      rangeChips(drawTrendModal),
      el(
        "div",
        { className: "chips trend-metric-chips", role: "tablist" },
        MEASURES.filter((m) => !m.custom || m.key === meta.key || admin || (data && (data.history || []).some((h) => h.metric === m.key))).map((m) =>
          el("button", {
            type: "button",
            role: "tab",
            className: "chip" + (m.key === meta.key ? " on" : ""),
            "aria-selected": String(m.key === meta.key),
            onClick: () => {
              trendModalUi.metric = m.key;
              trendModalUi.editing = "";
              drawTrendModal();
            },
          }, m.label),
        ),
      ),
      el(
        "div",
        { className: "trend-stats" },
        el("div", {}, el("span", { className: "meta" }, "Latest"), el("strong", {}, pts.length ? measureValue(pts[pts.length - 1][1], meta) : "—")),
        el("div", {}, el("span", { className: "meta" }, "Best"), el("strong", {}, best !== null ? measureValue(best, meta) : "—")),
        el("div", {}, el("span", { className: "meta" }, pts.length > 1 ? `Since ${measureDate(pts[0][0])}` : "Change"), change ? changeTag(change, meta) : el("strong", {}, "—")),
        lastAvg !== null ? el("div", {}, el("span", { className: "meta" }, "Team average"), el("strong", {}, measureValue(lastAvg, meta))) : null,
      ),
      pts.length
        ? el("div", { className: "trend-chart-wrap" }, trendChart([...(avg.length ? [{ points: avg, cls: "avg", label: "Team average" }] : []), { points: pts, cls: "me", label: player.name }], { width: 640, height: 240, axes: true, unit: meta.unit, aria: `${meta.label} over time for ${player.name}` }))
        : el("p", { className: "empty" }, allEntries.length ? `No ${meta.label} measurements ${rangeLabel() === "all time" ? "yet" : rangeLabel()}.` : `No ${meta.label} measurements yet.`),
      avg.length ? el("p", { className: "trend-legend" }, el("span", { className: "trend-key me" }), player.name, el("span", { className: "trend-key avg" }), `${(data && data.team_name) || "Team"} average`) : null,
      admin
        ? trendModalUi.adding
          ? addForm()
          : el("div", { className: "row" }, el("button", { type: "button", className: "btn", onClick: () => { trendModalUi.adding = true; drawTrendModal(); } }, shellIcon("plus", "ico ico-sm"), `Add ${meta.label}`), el("span", { className: "meta" }, "You can date it in the past to fill in history."))
        : null,
      entries.length
        ? el(
            "div",
            { className: "trend-table-wrap" },
            el("table", { className: "trend-table" },
              el("thead", {}, el("tr", {}, el("th", {}, "Date"), el("th", {}, meta.label), el("th", {}, "Entered by"), el("th", {}, ""))),
              el("tbody", {}, [...entries].reverse().map(row))),
          )
        : null,
    );
  }

  if (trendModal) document.getElementById("close-trend").addEventListener("click", () => hideDialog(trendModal));

  // ---- Measurements page (team trends and testing day) -----------------------
  const measureUi = {
    team: readStored("idev.measureTeam", ""),
    metric: readStored("idev.measureMetric", MEASURES[0].key),
    data: null,
    loadedFor: "",
    loading: false,
    error: "",
    mode: "trends",
    focus: "",
    sort: "latest",
    status: "",
    testing: null,
  };

  function measureTeams() {
    const picked = shell.teams.filter((t) => teamSelected(t.id));
    return picked.length ? picked : shell.teams;
  }

  function measureTeamId() {
    const teams = measureTeams();
    const hit = teams.find((t) => t.id === measureUi.team);
    return hit ? hit.id : teams[0] ? teams[0].id : "";
  }

  async function loadTeamMeasures() {
    const id = measureTeamId();
    if (!id) return;
    measureUi.loadedFor = id;
    measureUi.loading = true;
    measureUi.error = "";
    try {
      const data = await request(`/api/teams/${encodeURIComponent(id)}/measurements`);
      if (measureUi.loadedFor !== id) return;
      setMeasureTypes(data.types);
      measureUi.data = data;
    } catch (error) {
      measureUi.data = null;
      measureUi.error = error.message;
    }
    measureUi.loading = false;
    if (shell.view === "measure") renderMeasurePage();
  }

  function openPlayerDev(id) {
    go("dev");
    selectPlayer(id);
  }

  function renderMeasurePage() {
    if (shell.view !== "measure") return;
    renderSide();
    const teamId = measureTeamId();
    const admin = canAdmin();
    const teams = measureTeams();
    const actions = [];
    if (admin && measureUi.mode === "trends") {
      actions.push(el("button", { type: "button", className: "btn", onClick: () => { measureUi.mode = "types"; renderMeasurePage(); } }, menuIcon("formula"), "Custom measurements"));
      actions.push(el("button", { type: "button", className: "btn btn-primary", onClick: () => { measureUi.mode = "testing"; measureUi.testing = null; renderMeasurePage(); } }, shellIcon("clipboard", "ico"), "Testing day"));
    }
    const teamPick = teams.length > 1
      ? el("label", { className: "measure-team" }, el("span", { className: "meta" }, "Team"),
          (() => {
            const sel = el("select", { "aria-label": "Team" }, teams.map((t) => el("option", { value: t.id }, t.name)));
            sel.value = teamId;
            sel.addEventListener("change", () => {
              measureUi.team = sel.value;
              writeStored("idev.measureTeam", sel.value);
              measureUi.loadedFor = "";
              measureUi.focus = "";
              renderMeasurePage();
            });
            return sel;
          })())
      : null;
    const statusText = measureUi.status;
    const statusEl = statusText ? el("p", { className: "meta store-note", role: "status" }, statusText) : null;
    measureUi.status = "";
    if (!teamId) {
      fill(pageView, pageTop("Measurements", actions), el("section", { className: "card" }, el("p", { className: "empty" }, "Add a team first.")));
      return;
    }
    if (measureUi.loadedFor !== teamId) {
      measureUi.data = null;
      loadTeamMeasures();
    }
    if (!measureUi.data) {
      measureUi.status = statusText;
      fill(pageView, pageTop("Measurements", actions), teamPick ? el("div", { className: "row measure-controls" }, teamPick) : null, el("section", { className: "card" }, el("p", { className: measureUi.error ? "empty" : "meta" }, measureUi.error || "Loading measurements…")));
      return;
    }
    if (measureUi.mode === "types" && admin) {
      fill(pageView, pageTop("Custom measurements", [el("button", { type: "button", className: "btn", onClick: () => { measureUi.mode = "trends"; renderMeasurePage(); } }, shellIcon("chevL", "ico"), "Back to trends")]), statusEl, measureTypesCard());
      return;
    }
    if (measureUi.mode === "testing" && admin) {
      fill(pageView, pageTop("Testing day", [el("button", { type: "button", className: "btn", onClick: () => { measureUi.mode = "trends"; renderMeasurePage(); } }, shellIcon("chevL", "ico"), "Back to trends")]), statusEl, teamPick ? el("div", { className: "row measure-controls" }, teamPick) : null, testingDayCard(measureUi.data));
      return;
    }
    fill(pageView, pageTop("Measurements", actions), statusEl, measureTrendsView(measureUi.data, teamPick));
  }

  function measureTrendsView(data, teamPick) {
    const meta = measureMeta(measureUi.metric);
    const admin = canAdmin();
    const avg = inRange((data.team_avg[meta.key] || []).map((p) => [p[0], p[1]]), data.season_start);
    const rows = data.players.map((p) => {
      const pts = inRange(seriesFor(p.history, meta.key), data.season_start);
      const last = pts.length ? pts[pts.length - 1] : null;
      const best = pts.length ? (meta.higher ? Math.max : Math.min)(...pts.map((x) => x[1])) : null;
      return { p, pts, last, best, change: pts.length > 1 ? measureChange(pts[0][1], last[1], meta) : null };
    });
    const measured = rows.filter((r) => r.pts.length);
    const order = {
      latest: (a, b) => (b.last ? (meta.higher ? b.last[1] : -b.last[1]) : -Infinity) - (a.last ? (meta.higher ? a.last[1] : -a.last[1]) : -Infinity),
      change: (a, b) => (b.change ? b.change.diff * (meta.higher ? 1 : -1) : -Infinity) - (a.change ? a.change.diff * (meta.higher ? 1 : -1) : -Infinity),
      name: (a, b) => a.p.name.localeCompare(b.p.name),
    };
    rows.sort(order[measureUi.sort] || order.latest);
    const chartLines = [
      ...measured.map((r) => ({ id: r.p.id, points: r.pts, cls: "player" + (measureUi.focus === r.p.id ? " focus" : measureUi.focus ? " dim" : ""), label: r.p.name })),
      ...(avg.length ? [{ points: avg, cls: "avg", label: "Team average" }] : []),
    ];
    const focusRow = (id) => {
      measureUi.focus = measureUi.focus === id ? "" : id;
      renderMeasurePage();
    };
    const sortBtn = (key, label) =>
      el("button", { type: "button", className: "link-btn" + (measureUi.sort === key ? " on" : ""), onClick: () => { measureUi.sort = key; renderMeasurePage(); } }, label);
    const chart = chartLines.length ? trendChart(chartLines, { width: 760, height: 280, axes: true, unit: meta.unit, aria: `${meta.label} for ${data.team_name}` }) : null;
    if (chart) {
      chart.addEventListener("click", (e) => {
        const g = e.target.closest(".trend-series.player");
        if (g) focusRow(g.getAttribute("data-id"));
      });
    }
    const latestAvg = avg.length ? avg[avg.length - 1][1] : null;
    return [
      el(
        "div",
        { className: "row measure-controls" },
        teamPick,
        el("div", { className: "chips", role: "tablist", "aria-label": "Measurement" },
          MEASURES.map((m) =>
            el("button", { type: "button", role: "tab", className: "chip" + (m.key === meta.key ? " on" : ""), "aria-selected": String(m.key === meta.key), onClick: () => { measureUi.metric = m.key; writeStored("idev.measureMetric", m.key); renderMeasurePage(); } }, m.label))),
        rangeChips(renderMeasurePage),
      ),
      el(
        "section",
        { className: "card measure-chart-card" },
        el("div", { className: "measure-chart-head" },
          el("h2", {}, `${meta.label} · ${data.team_name}`),
          el("span", { className: "meta" }, measured.length ? `${measured.length} of ${data.players.length} players measured${latestAvg !== null ? ` · team average ${measureValue(latestAvg, meta)}` : ""}` : "")),
        chart
          ? el("div", { className: "trend-chart-wrap" }, chart)
          : el("p", { className: "empty" }, `No ${meta.label} ${rangeLabel() === "all time" ? "yet" : rangeLabel()}.${admin ? " Use Testing day to enter the whole team at once." : ""}`),
        chart ? el("p", { className: "trend-legend" }, el("span", { className: "trend-key avg" }), "Team average", el("span", { className: "trend-key player" }), "Players", el("span", { className: "meta" }, "· Click a line or a row to highlight a player")) : null,
        admin
          ? el("label", { className: "measure-share" },
              el("input", {
                type: "checkbox",
                checked: data.show_metric_avg,
                onChange: async (e) => {
                  const on = e.target.checked;
                  try {
                    await request(`/api/teams/${encodeURIComponent(data.team_id)}/measurement-settings`, { method: "PUT", body: JSON.stringify({ show_metric_avg: on }) });
                    data.show_metric_avg = on;
                    const team = teamById(data.team_id);
                    if (team) team.show_metric_avg = on;
                  } catch (error) {
                    e.target.checked = !on;
                    showError(error.message);
                  }
                },
              }),
              el("span", {}, "Players and families see the team average on their charts", el("span", { className: "meta" }, " — they always see their own trends, never other players'.")))
          : null,
      ),
      el(
        "section",
        { className: "card measure-table-card" },
        el("div", { className: "measure-chart-head" }, el("h2", {}, "Players"), el("span", { className: "meta measure-sort" }, "Sort: ", sortBtn("latest", "Latest"), " · ", sortBtn("change", "Most improved"), " · ", sortBtn("name", "Name"))),
        el(
          "div",
          { className: "trend-table-wrap" },
          el(
            "table",
            { className: "trend-table measure-table" },
            el("thead", {}, el("tr", {}, ["Player", "Latest", "Measured", "Change", "Best", "Trend", ""].map((h) => el("th", {}, h)))),
            el(
              "tbody",
              {},
              rows.map((r) =>
                el(
                  "tr",
                  { className: measureUi.focus === r.p.id ? "focus" : "", onClick: (e) => { if (!e.target.closest("button")) focusRow(r.p.id); } },
                  el("td", {}, r.p.number !== null && r.p.number !== undefined && r.p.number !== "" ? el("span", { className: "measure-num" }, `#${r.p.number}`) : null, r.p.name),
                  el("td", {}, r.last ? el("strong", {}, String(r.last[1])) : el("span", { className: "meta" }, "—"), r.last ? ` ${meta.unit}` : null),
                  el("td", { className: "meta" }, r.last ? measureDate(r.last[0]) : ""),
                  el("td", {}, r.change ? changeTag(r.change, meta) : el("span", { className: "meta" }, "—")),
                  el("td", {}, r.best !== null ? measureValue(r.best, meta) : ""),
                  el("td", { className: "measure-spark" }, r.pts.length > 1 ? trendChart([{ points: r.pts, cls: "me", dots: false }], { width: 80, height: 22, aria: `${r.p.name} trend` }) : null),
                  el("td", {}, el("button", { type: "button", className: "link-btn", onClick: () => openPlayerDev(r.p.id) }, "Profile", shellIcon("chevR", "ico ico-sm"))),
                ),
              ),
            ),
          ),
        ),
      ),
    ];
  }

  function measureTypesCard() {
    const custom = MEASURES.filter((m) => m.custom);
    const saveTypes = (result, note) => {
      setMeasureTypes(result.types);
      measureUi.status = note;
      measureUi.editingType = "";
      measureUi.loadedFor = "";
      trendCache.id = "";
      renderMeasurePage();
    };
    const fields = (m) => {
      const label = el("input", { type: "text", maxlength: "40", required: true, placeholder: "e.g. Pop time", value: m ? m.label : "", "aria-label": "Name" });
      const unit = el("input", { type: "text", maxlength: "12", placeholder: "e.g. s, MPH, in", value: m ? m.unit : "", "aria-label": "Unit" });
      const better = el("select", { "aria-label": "Better when" }, el("option", { value: "higher" }, "Higher is better"), el("option", { value: "lower" }, "Lower is better"));
      better.value = m && !m.higher ? "lower" : "higher";
      return { label, unit, better, body: () => ({ label: label.value, unit: unit.value, higher_better: better.value === "higher" }) };
    };
    const row = (m) => {
      if (measureUi.editingType === m.key) {
        const f = fields(m);
        const save = async () => {
          try {
            saveTypes(await request(`/api/measurement-types/${encodeURIComponent(m.key)}`, { method: "PUT", body: JSON.stringify(f.body()) }), `Saved ${f.label.value.trim()}.`);
          } catch (error) {
            showError(error.message);
          }
        };
        return el("tr", { className: "editing" }, el("td", {}, f.label), el("td", {}, f.unit), el("td", {}, f.better),
          el("td", { className: "trend-row-tools" },
            el("button", { type: "button", className: "btn btn-sm btn-primary", onClick: save }, "Save"),
            el("button", { type: "button", className: "btn btn-sm", onClick: () => { measureUi.editingType = ""; renderMeasurePage(); } }, "Cancel")));
      }
      return el("tr", {}, el("td", {}, el("strong", {}, m.label)), el("td", {}, m.unit || el("span", { className: "meta" }, "—")), el("td", {}, m.higher ? "Higher is better" : "Lower is better"),
        el("td", { className: "trend-row-tools" },
          el("button", { type: "button", className: "icon-btn", title: "Edit", "aria-label": `Edit ${m.label}`, onClick: () => { measureUi.editingType = m.key; renderMeasurePage(); } }, menuIcon("edit")),
          el("button", {
            type: "button",
            className: "icon-btn danger",
            title: "Delete",
            "aria-label": `Delete ${m.label}`,
            onClick: async () => {
              if (!window.confirm(`Delete ${m.label}? Every player's ${m.label} history is deleted too.`)) return;
              try {
                saveTypes(await request(`/api/measurement-types/${encodeURIComponent(m.key)}`, { method: "DELETE" }), `Deleted ${m.label}.`);
              } catch (error) {
                showError(error.message);
              }
            },
          }, menuIcon("delete"))));
    };
    const f = fields(null);
    const form = el(
      "form",
      { className: "trend-add measure-type-add", autocomplete: "off" },
      el("label", {}, el("span", { className: "meta" }, "Name"), f.label),
      el("label", {}, el("span", { className: "meta" }, "Unit"), f.unit),
      el("label", {}, el("span", { className: "meta" }, "Better when"), f.better),
      el("button", { type: "submit", className: "btn btn-primary" }, shellIcon("plus", "ico ico-sm"), "Add measurement"),
    );
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const result = await request("/api/measurement-types", { method: "POST", body: JSON.stringify(f.body()) });
        measureUi.metric = result.key;
        writeStored("idev.measureMetric", result.key);
        saveTypes(result, `Added ${f.label.value.trim()}. It's now on Testing day, the history dialog and report cards.`);
      } catch (error) {
        showError(error.message);
      }
    });
    return el(
      "section",
      { className: "card measure-types-card" },
      el("p", { className: "meta" }, `The five built-in measurements (${MEASURES.filter((m) => !m.custom).map((m) => m.label).join(", ")}) are always available. Add your own here, such as pop time, a 60-yard dash, or height and weight. They're shared across all teams.`),
      custom.length
        ? el("div", { className: "trend-table-wrap" }, el("table", { className: "trend-table" },
            el("thead", {}, el("tr", {}, ["Name", "Unit", "Better when", ""].map((h) => el("th", {}, h)))),
            el("tbody", {}, custom.map(row))))
        : el("p", { className: "empty" }, "No custom measurements yet."),
      el("h2", { className: "measure-types-add-title" }, "Add a measurement"),
      form,
    );
  }

  function testingDayCard(data) {
    const t = (measureUi.testing = measureUi.testing || {
      date: ymd(new Date()),
      metrics: new Set(MEASURES.map((m) => m.key)),
      values: {},
    });
    const today = ymd(new Date());
    const cols = MEASURES.filter((m) => t.metrics.has(m.key));
    const latest = (p, key) => {
      const pts = seriesFor(p.history, key);
      return pts.length ? pts[pts.length - 1][1] : null;
    };
    const count = () => Object.values(t.values).reduce((n, row) => n + Object.entries(row).filter(([k, v]) => t.metrics.has(k) && String(v).trim() !== "").length, 0);
    const saveBtn = el("button", { type: "button", className: "btn btn-primary" }, shellIcon("check", "ico"), "Save");
    const updateSave = () => {
      const n = count();
      saveBtn.disabled = !n;
      fill(saveBtn, shellIcon("check", "ico"), n ? `Save ${n} measurement${n === 1 ? "" : "s"}` : "Save");
    };
    const grid = el(
      "table",
      { className: "trend-table testing-grid" },
      el("thead", {}, el("tr", {}, el("th", {}, "Player"), cols.map((m) => el("th", {}, m.label, el("span", { className: "meta" }, ` ${m.unit}`))))),
      el(
        "tbody",
        {},
        data.players.map((p, rowIndex) =>
          el(
            "tr",
            {},
            el("th", { scope: "row" }, p.number !== null && p.number !== undefined && p.number !== "" ? el("span", { className: "measure-num" }, `#${p.number}`) : null, p.name),
            cols.map((m, colIndex) => {
              const prev = latest(p, m.key);
              const input = el("input", {
                type: "number",
                min: String(m.spec.min),
                max: String(m.spec.max),
                step: String(m.spec.step),
                inputmode: "decimal",
                placeholder: prev !== null ? String(prev) : "—",
                title: prev !== null ? `Last: ${prev} ${m.unit}` : "",
                "aria-label": `${m.label} for ${p.name}`,
                "data-row": String(rowIndex),
                "data-col": String(colIndex),
                value: (t.values[p.id] || {})[m.key] || "",
              });
              input.addEventListener("input", () => {
                t.values[p.id] = t.values[p.id] || {};
                t.values[p.id][m.key] = input.value;
                updateSave();
              });
              input.addEventListener("keydown", (e) => {
                if (e.key !== "Enter") return;
                e.preventDefault();
                const next = grid.querySelector(`input[data-row="${rowIndex + (e.shiftKey ? -1 : 1)}"][data-col="${colIndex}"]`);
                if (next) next.focus();
              });
              return el("td", {}, input);
            }),
          ),
        ),
      ),
    );
    saveBtn.addEventListener("click", async () => {
      const rows = Object.entries(t.values)
        .map(([pid, vals]) => ({ player_id: pid, values: Object.fromEntries(Object.entries(vals).filter(([k, v]) => t.metrics.has(k) && String(v).trim() !== "")) }))
        .filter((r) => Object.keys(r.values).length);
      saveBtn.disabled = true;
      try {
        const res = await request(`/api/teams/${encodeURIComponent(data.team_id)}/testing-day`, { method: "POST", body: JSON.stringify({ date: t.date, rows }) });
        measureUi.testing = null;
        measureUi.mode = "trends";
        measureUi.status = `Saved ${res.saved} measurement${res.saved === 1 ? "" : "s"} for ${res.players} player${res.players === 1 ? "" : "s"} on ${measureDate(res.date, true)}.`;
        measureUi.loadedFor = "";
        trendCache.id = "";
        renderMeasurePage();
      } catch (error) {
        saveBtn.disabled = false;
        showError(error.message);
      }
    });
    updateSave();
    const date = el("input", { type: "date", value: t.date, max: today, "aria-label": "Testing date" });
    date.addEventListener("change", () => (t.date = date.value || today));
    return el(
      "section",
      { className: "card testing-card" },
      el(
        "div",
        { className: "testing-head" },
        el("label", {}, el("span", { className: "meta" }, "Date"), date),
        el(
          "div",
          { className: "testing-cols" },
          el("span", { className: "meta" }, "Measuring"),
          el("div", { className: "chips" },
            MEASURES.map((m) =>
              el("button", {
                type: "button",
                className: "chip" + (t.metrics.has(m.key) ? " on" : ""),
                "aria-pressed": String(t.metrics.has(m.key)),
                onClick: () => {
                  if (t.metrics.has(m.key) && t.metrics.size > 1) t.metrics.delete(m.key);
                  else t.metrics.add(m.key);
                  renderMeasurePage();
                },
              }, m.label))),
        ),
      ),
      el("p", { className: "meta" }, "Leave a box empty to skip it. The grey number is each player's last measurement. Press Enter to move down a column."),
      el("div", { className: "trend-table-wrap" }, grid),
      el("div", { className: "row modal-actions" }, el("button", { type: "button", className: "btn", onClick: () => { measureUi.mode = "trends"; measureUi.testing = null; renderMeasurePage(); } }, "Cancel"), saveBtn),
    );
  }

  function metricDisplay(value) {
    return value === "" || value === null || value === undefined ? "—" : String(value);
  }

  function skillMetric(player, skillName, readOnly) {
    const spec = SKILL_METRICS[skillName];
    if (!spec) {
      return null;
    }
    return el(
      "div",
      { className: "skill-metric" },
      el("h3", {}, spec.heading),
      metricField(player, readOnly, spec),
      el("div", { className: "skill-metric-unit" }, spec.unit),
    );
  }

  function metricField(player, readOnly, spec) {
    const value = player[spec.key];
    if (readOnly) {
      return el("div", { className: "skill-metric-value" }, metricDisplay(value));
    }
    const input = el("input", {
      type: "number",
      className: "skill-metric-input",
      min: String(spec.min),
      max: String(spec.max),
      step: String(spec.step),
      placeholder: "—",
      "aria-label": spec.aria,
      title: `Click to edit ${spec.heading}. Press Enter to save.`,
      "data-metric": spec.key,
      value: value === "" || value === null || value === undefined ? "" : String(value),
    });
    input.addEventListener("change", () => saveMetric(spec.key, input));
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        input.blur();
      }
    });
    return input;
  }

  // Save a single metric without re-rendering the whole detail, so the value the
  // coach entered stays put (and is replaced by the server's normalized value).
  async function saveMetric(key, input) {
    if (!state.selectedId) {
      return;
    }
    try {
      const updated = await request(
        `/api/players/${encodeURIComponent(state.selectedId)}`,
        {
          method: "PUT",
          body: JSON.stringify({ [key]: input.value.trim() }),
        },
      );
      const saved = updated && key in updated ? updated[key] : input.value.trim();
      if (state.detail) {
        state.detail[key] = saved;
      }
      input.value = saved === "" || saved === null || saved === undefined ? "" : String(saved);
      // Refresh so any new personal-record note shows in the Overall tile.
      await loadDetail(state.selectedId);
    } catch (error) {
      showError(error.message);
    }
  }

  // Right-click menu for the Performance Profile list: rate, update the
  // measurements beside each skill, and the panel's other tools.
  function openProfileMenu(player, item, row, x, y) {
    const readOnly = isReadOnly();
    const canEdit = canAdmin();
    const groups = [];
    const spec = item ? SKILL_METRICS[item.skill_name || ""] : null;
    if (item && !readOnly) {
      const current = Number(item.current) || 0;
      const rate = [];
      if (current < 5) rate.push({ label: current ? `Raise to ${Math.min(5, current + 0.5)}` : "Rate 1", icon: "rate", action: () => saveRating(item.skill_id, current ? Math.min(5, current + 0.5) : 1) });
      if (current > 1) rate.push({ label: `Lower to ${Math.max(1, current - 0.5)}`, icon: "rate", action: () => saveRating(item.skill_id, Math.max(1, current - 0.5)) });
      if (rate.length) groups.push({ label: "Rating", items: rate });
    }
    if (canEdit) {
      const measure = [];
      if (spec) {
        measure.push({ label: `Edit ${spec.heading} here`, icon: "edit", action: () => focusMetric(spec.key) });
      }
      measure.push({ label: spec ? "Update all measurements…" : "Update measurements…", icon: "formula", action: () => openMetricsModal(player, spec ? spec.key : "") });
      measure.push({ label: spec ? `${spec.heading} history…` : "Measurement history…", icon: "history", action: () => openTrendModal(player, spec ? spec.key : firstMeasured(trendCache.data && trendCache.data.history) || MEASURES[0].key) });
      if (spec && player[spec.key] !== "" && player[spec.key] !== null && player[spec.key] !== undefined) {
        measure.push({ label: `Clear ${spec.heading}`, icon: "clear", danger: true, action: () => saveMetrics({ [spec.key]: "" }) });
      }
      groups.push({ label: "Measurements", items: measure });
    }
    const panel = [];
    if (!readOnly) panel.push({ label: "Add profile note", icon: "edit", action: () => openNoteModal("profile") });
    if (canEdit) panel.push({ label: "Choose skills…", icon: "filter", action: () => openPlayerSkills(player) });
    panel.push({ label: "Enlarge chart", icon: "view", action: () => openRadarModal(player) });
    if (state.can.view_all || canEdit) panel.push({ label: "All game stats", icon: "view", action: openStatsModal });
    groups.push({ label: "Panel", items: panel });
    const value = spec ? player[spec.key] : "";
    showContextMenu({
      title: item ? item.skill_name || "Skill" : "Performance Profile",
      sub: item
        ? [player.name, item.current ? `${item.current} / 5` : "Not rated", spec && value !== "" && value !== null && value !== undefined ? `${spec.heading} ${value} ${spec.unit}` : ""].filter(Boolean).join(" · ")
        : player.name,
      groups,
      row,
      x,
      y,
    });
  }

  function focusMetric(key) {
    const input = main.querySelector(`.profile-card .skill-metric-input[data-metric="${key}"]`);
    if (!input) return;
    input.focus();
    input.select();
  }

  async function saveMetrics(body) {
    if (!state.selectedId) return;
    try {
      await request(`/api/players/${encodeURIComponent(state.selectedId)}`, { method: "PUT", body: JSON.stringify(body) });
      await loadDetail(state.selectedId);
    } catch (error) {
      showError(error.message);
    }
  }

  const metricsModal = document.getElementById("metrics-modal");
  const metricsForm = document.getElementById("metrics-form");

  function openMetricsModal(player, focusKey) {
    if (!metricsModal) return;
    const shown = new Set((player.progress || []).map((item) => item.skill_name));
    const entries = Object.entries(SKILL_METRICS).sort(([a], [b]) => Number(shown.has(b)) - Number(shown.has(a)));
    document.getElementById("metrics-sub").textContent = `${player.name}. Changed values are added to the trend history on this date.`;
    const day = document.getElementById("metrics-date");
    day.value = ymd(new Date());
    day.max = day.value;
    fill(
      document.getElementById("metrics-fields"),
      entries.map(([skill, spec]) => {
        const value = player[spec.key];
        return el(
          "label",
          { className: "metrics-field" },
          el("span", {}, spec.heading, el("span", { className: "meta" }, ` · ${skill}${shown.has(skill) ? "" : " (not on the profile)"}`)),
          el(
            "span",
            { className: "metrics-input" },
            el("input", {
              type: "number",
              name: spec.key,
              min: String(spec.min),
              max: String(spec.max),
              step: String(spec.step),
              inputmode: "decimal",
              placeholder: "—",
              "aria-label": spec.aria,
              value: value === "" || value === null || value === undefined ? "" : String(value),
            }),
            el("span", { className: "meta" }, spec.unit),
          ),
        );
      }),
    );
    showDialog(metricsModal);
    const target = metricsForm.querySelector(`input[name="${focusKey}"]`) || metricsForm.querySelector("input");
    if (target) {
      target.focus();
      target.select();
    }
  }

  if (metricsForm) {
    metricsForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const body = {};
      const player = state.detail || {};
      const day = document.getElementById("metrics-date").value;
      const backdated = day && day !== ymd(new Date());
      metricsForm.querySelectorAll("#metrics-fields input[name]").forEach((input) => {
        const now = player[input.name];
        const before = now === null || now === undefined ? "" : String(now);
        const value = input.value.trim();
        if (value !== before || (backdated && value !== "")) body[input.name] = value;
      });
      if (!Object.keys(body).length) {
        hideDialog(metricsModal);
        return;
      }
      if (day) body.measured_on = day;
      const submit = metricsForm.querySelector('button[type="submit"]');
      submit.disabled = true;
      try {
        await request(`/api/players/${encodeURIComponent(state.selectedId)}`, { method: "PUT", body: JSON.stringify(body) });
        hideDialog(metricsModal);
        trendCache.id = "";
        await loadDetail(state.selectedId);
      } catch (error) {
        showError(error.message);
      } finally {
        submit.disabled = false;
      }
    });
    document.getElementById("cancel-metrics").addEventListener("click", () => hideDialog(metricsModal));
  }

  function wireProfileMenu(list, player) {
    const itemFor = (target) => {
      const row = target.closest(".skill");
      return row ? [row, (player.progress || []).find((item) => item.skill_id === row.dataset.skillId)] : [list, null];
    };
    list.addEventListener("contextmenu", (event) => {
      if (event.target.closest("input")) return;
      event.preventDefault();
      const [row, item] = itemFor(event.target);
      openProfileMenu(player, item, row, event.clientX, event.clientY);
    });
    list.addEventListener("keydown", (event) => {
      if (event.key !== "ContextMenu" && !(event.shiftKey && event.key === "F10")) return;
      event.preventDefault();
      const [row, item] = itemFor(event.target);
      const box = row.getBoundingClientRect();
      openProfileMenu(player, item, row, box.left + 24, box.bottom - 4);
    });
  }

  async function saveRating(skillId, score) {
    if (!state.selectedId) {
      return;
    }
    try {
      await request(`/api/players/${encodeURIComponent(state.selectedId)}/ratings`, {
        method: "POST",
        body: JSON.stringify({ skill_id: skillId, score }),
      });
      await loadDetail(state.selectedId);
    } catch (error) {
      showError(error.message);
    }
  }

  async function saveStats(event) {
    event.preventDefault();
    if (!state.selectedId) {
      return;
    }
    const form = event.currentTarget;
    const body = {};
    new FormData(form).forEach((value, key) => {
      body[key] = value;
    });
    const submit = form.querySelector('button[type="submit"]');
    if (submit) {
      submit.disabled = true;
      submit.textContent = "Saving…";
    }
    try {
      await request(`/api/players/${encodeURIComponent(state.selectedId)}/stats`, {
        method: "PUT",
        body: JSON.stringify(body),
      });
      await loadDetail(state.selectedId);
      renderStatsModal(`Saved ${new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`);
    } catch (error) {
      if (submit) {
        submit.disabled = false;
        submit.textContent = "Save stats";
      }
      showError(error.message);
    }
  }

  function openNoteModal(category) {
    if (!state.selectedId || !noteModal) {
      return;
    }
    const titles = { top: "Add top skill note", focus: "Add focus area note", profile: "Add performance profile note" };
    noteTargetCategory = titles[category] ? category : "focus";
    const title = document.getElementById("note-title");
    if (title) {
      title.textContent = titles[noteTargetCategory];
    }
    noteForm.reset();
    if (typeof noteModal.showModal === "function") {
      noteModal.showModal();
    } else {
      noteModal.setAttribute("open", "");
    }
    if (noteInput) {
      noteInput.focus();
    }
  }

  function closeNoteModal() {
    if (noteModal.open) {
      noteModal.close();
    } else {
      noteModal.removeAttribute("open");
    }
  }

  // Show a single note's full text in a read-only modal.
  function openNoteView(note) {
    if (!noteViewModal) {
      return;
    }
    if (noteViewWhen) {
      noteViewWhen.textContent = formatWhen(note.created_at);
    }
    if (noteViewText) {
      noteViewText.textContent = note.text || "";
    }
    if (typeof noteViewModal.showModal === "function") {
      noteViewModal.showModal();
    } else {
      noteViewModal.setAttribute("open", "");
    }
  }

  function closeNoteViewModal() {
    if (!noteViewModal) {
      return;
    }
    if (noteViewModal.open) {
      noteViewModal.close();
    } else {
      noteViewModal.removeAttribute("open");
    }
  }

  async function saveNote(event) {
    event.preventDefault();
    if (!state.selectedId) {
      return;
    }
    const text = new FormData(noteForm).get("text");
    try {
      await request(`/api/players/${encodeURIComponent(state.selectedId)}/notes`, {
        method: "POST",
        body: JSON.stringify({ text, category: noteTargetCategory }),
      });
      closeNoteModal();
      await loadDetail(state.selectedId);
    } catch (error) {
      showError(error.message);
    }
  }

  async function removeNote(noteId) {
    try {
      await request(`/api/notes/${encodeURIComponent(noteId)}`, { method: "DELETE" });
      await loadDetail(state.selectedId);
    } catch (error) {
      showError(error.message);
    }
  }

  // Log an entry in the Progress section whenever a drill link is opened. The
  // link still opens in a new tab; logging is best-effort and never blocks it.
  async function logDrillOpen(playerId, name) {
    try {
      await request(`/api/players/${encodeURIComponent(playerId)}/activity`, {
        method: "POST",
        body: JSON.stringify({ text: `Reviewed drill: ${name}` }),
      });
      if (state.selectedId === playerId) {
        await loadDetail(playerId);
      }
    } catch (error) {
      showError(error.message);
    }
  }

  async function removePlayer(player) {
    if (!player) {
      return;
    }
    const name = player.name || "this player";
    if (!window.confirm(`Delete ${name} and their ratings and notes?`)) {
      return;
    }
    try {
      await request(`/api/players/${encodeURIComponent(player.id)}`, { method: "DELETE" });
      if (state.selectedId === player.id) {
        state.selectedId = null;
        state.detail = null;
      }
      await loadPlayers();
    } catch (error) {
      showError(error.message);
    }
  }

  function editPlayer(player) {
    if (!player || !editPlayerModal) {
      return;
    }
    const p = player;
    editTargetId = player.id;
    const title = document.getElementById("edit-player-title");
    if (title) {
      title.textContent = `Edit ${player.name || "player"}`;
    }
    editPlayerForm.reset();
    editPlayerForm.elements.name.value = p.name || "";
    editPlayerForm.elements.position.value = p.position || "";
    editPlayerForm.elements.secondary_position.value = p.secondary_position || "";
    editPlayerForm.elements.number.value =
      p.number === null || p.number === undefined ? "" : p.number;
    editPlayerForm.elements.grad_year.value = p.grad_year || "";
    editPlayerForm.elements.team_id.value = p.team_id || (shell.teams[0] && shell.teams[0].id) || "";
    renderEditPlayerPhoto(p);
    if (typeof editPlayerModal.showModal === "function") {
      editPlayerModal.showModal();
    } else {
      editPlayerModal.setAttribute("open", "");
    }
    editPlayerForm.elements.name.focus();
  }

  function closeEditPlayer() {
    if (editPlayerModal && editPlayerModal.open) {
      editPlayerModal.close();
    }
    editPlayerForm.reset();
    editTargetId = null;
  }

  const MANAGE_COLUMNS = [
    { key: "number", label: "#", value: (p) => (p.number === null || p.number === undefined ? -1 : Number(p.number)) },
    { key: "name", label: "Name", value: (p) => (p.name || "").toLowerCase() },
    { key: "team", label: "Team", value: (p) => ((teamById(p.team_id) || {}).name || "").toLowerCase() },
    { key: "position", label: "Position", value: (p) => (p.position || "").toLowerCase() },
    { key: "secondary_position", label: "2nd position", value: (p) => (p.secondary_position || "").toLowerCase() },
    { key: "grad_year", label: "Class", value: (p) => String(p.grad_year || "") },
    { key: "login", label: "Login", value: (p) => (p.has_login ? 0 : 1) },
  ];
  const manageSort = { key: "name", dir: 1 };

  const POSITION_ABBR = {
    Pitcher: "P",
    Catcher: "C",
    "First Base": "1B",
    "Second Base": "2B",
    "Third Base": "3B",
    Shortstop: "SS",
    "Left Field": "LF",
    "Center Field": "CF",
    "Right Field": "RF",
    Utility: "UT",
    "DP/Flex": "DP",
  };

  // Lucide icon outlines (24x24, stroked); static markup only.
  const MENU_ICONS = {
    edit: '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"/><path d="m15 5 4 4"/>',
    view: '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',
    key: '<path d="m15.5 7.5 2.3 2.3a1 1 0 0 0 1.4 0l2.1-2.1a1 1 0 0 0 0-1.4L19 4"/><path d="m21 2-9.6 9.6"/><circle cx="7.5" cy="15.5" r="5.5"/>',
    resetLogin: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
    history: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
    filter: '<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>',
    clear: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
    formula: '<path d="M4 7h16"/><path d="M4 17h16"/><path d="m9 10 6 4"/><path d="m15 10-6 4"/>',
    ranking: '<path d="M6 20v-6"/><path d="M12 20V8"/><path d="M18 20v-10"/>',
    rate: '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    delete: '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
    upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5"/><path d="M12 3v12"/>',
    copy: '<rect width="14" height="14" x="8" y="8" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    send: '<path d="M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z"/><path d="m21.854 2.147-10.94 10.939"/>',
    unshare: '<path d="M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.747 10.747 0 0 1-1.444 2.49"/><path d="M14.084 14.158a3 3 0 0 1-4.242-4.242"/><path d="M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143"/><path d="m2 2 20 20"/>',
    pin: '<path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    flag: '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" x2="4" y1="22" y2="15"/>',
    link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    more: '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>',
  };

  function menuIcon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", "menu-icon");
    svg.innerHTML = MENU_ICONS[name];
    return svg;
  }

  function numberBadge(player) {
    const hasNumber = player.number !== null && player.number !== undefined && player.number !== "";
    return hasNumber
      ? el("span", { className: "num-badge" }, String(player.number))
      : el("span", { className: "empty-cell" }, "—");
  }

  function teamCell(player) {
    const team = teamById(player.team_id);
    if (!team) {
      return el("span", { className: "empty-cell" }, "—");
    }
    return el(
      "span",
      { className: "team-cell" },
      el("span", { className: "team-cell-name" }, team.name),
      el("span", { className: "sport-tag" }, team.sport),
    );
  }

  function positionChip(position) {
    if (!position) {
      return el("span", { className: "empty-cell" }, "—");
    }
    const abbr = POSITION_ABBR[position];
    return el(
      "span",
      { className: "pos-chip" },
      abbr ? el("span", { className: "pos-abbr" }, abbr) : null,
      el("span", { className: "pos-name" }, position),
    );
  }

  function loginPill(player) {
    return el(
      "span",
      { className: player.has_login ? "status-pill on" : "status-pill" },
      el("span", { className: "status-dot", "aria-hidden": "true" }),
      player.has_login ? "Login set" : "No login",
    );
  }

  function sortedManagePlayers() {
    const column = MANAGE_COLUMNS.find((c) => c.key === manageSort.key) || MANAGE_COLUMNS[1];
    return [...state.players].sort((a, b) => {
      const av = column.value(a);
      const bv = column.value(b);
      if (av < bv) return -manageSort.dir;
      if (av > bv) return manageSort.dir;
      return (a.name || "").localeCompare(b.name || "");
    });
  }

  function playerSport(player) {
    return (teamById(player.team_id) || {}).sport || "";
  }

  function filterChip(label, on, onClick, count) {
    return el(
      "button",
      { type: "button", className: "chip" + (on ? " on" : ""), "aria-pressed": String(on), onClick },
      label,
      count === undefined ? null : el("span", { className: "chip-count" }, String(count)),
    );
  }

  function renderManageFilters() {
    if (!manageFilters) return;
    const sports = [...new Set(shell.teams.map((t) => t.sport).filter(Boolean))].sort();
    if (!sports.includes(manageFilter.sport)) manageFilter.sport = "";
    const teams = shell.teams.filter((t) => !manageFilter.sport || t.sport === manageFilter.sport);
    if (!teams.some((t) => t.id === manageFilter.team)) manageFilter.team = "";
    const pick = (key, value) => () => {
      manageFilter[key] = manageFilter[key] === value ? "" : value;
      renderManagePlayers();
    };
    const sportCount = (sport) => state.players.filter((p) => playerSport(p) === sport).length;
    const teamCount = (id) => state.players.filter((p) => p.team_id === id).length;
    const rows = [];
    if (sports.length > 1) {
      rows.push(
        el(
          "div",
          { className: "chips", role: "group", "aria-label": "Filter by sport" },
          el("span", { className: "filter-label" }, "Sport"),
          filterChip("All sports", !manageFilter.sport, pick("sport", ""), undefined),
          sports.map((sport) => filterChip(sport, manageFilter.sport === sport, pick("sport", sport), sportCount(sport))),
        ),
      );
    }
    if (teams.length > 1) {
      rows.push(
        el(
          "div",
          { className: "chips", role: "group", "aria-label": "Filter by team" },
          el("span", { className: "filter-label" }, "Team"),
          filterChip("All teams", !manageFilter.team, pick("team", ""), undefined),
          teams.map((team) => filterChip(team.name, manageFilter.team === team.id, pick("team", team.id), teamCount(team.id))),
        ),
      );
    }
    manageFilters.replaceChildren(...rows);
    manageFilters.hidden = !rows.length || !state.players.length;
  }

  function filteredManagePlayers() {
    return state.players.filter(
      (p) => (!manageFilter.sport || playerSport(p) === manageFilter.sport) && (!manageFilter.team || p.team_id === manageFilter.team),
    );
  }

  function renderManagePlayers() {
    if (!managePlayerList) {
      return;
    }
    closePlayerMenu();
    renderManageFilters();
    const shownPlayers = filteredManagePlayers();
    if (managePlayerCount) {
      const count = state.players.length;
      const word = count === 1 ? "player" : "players";
      managePlayerCount.textContent = shownPlayers.length === count ? `${count} ${word}` : `${shownPlayers.length} of ${count} ${word}`;
      managePlayerCount.closest(".manage-toolbar").hidden = !count;
    }
    if (!state.players.length) {
      managePlayerList.replaceChildren(el("p", { className: "meta manage-empty" }, "No players yet."));
      return;
    }
    if (!shownPlayers.length) {
      managePlayerList.replaceChildren(el("p", { className: "meta manage-empty" }, "No players match these filters."));
      return;
    }
    const head = el(
      "tr",
      {},
      MANAGE_COLUMNS.map((column) => {
        const active = manageSort.key === column.key;
        return el(
          "th",
          {
            scope: "col",
            className: `col-${column.key}`,
            "aria-sort": active ? (manageSort.dir > 0 ? "ascending" : "descending") : "none",
          },
          el(
            "button",
            {
              type: "button",
              className: "th-sort",
              onClick: () => {
                manageSort.dir = active ? -manageSort.dir : 1;
                manageSort.key = column.key;
                renderManagePlayers();
              },
            },
            column.label,
            el("span", { className: "sort-mark", "aria-hidden": "true" }, active ? (manageSort.dir > 0 ? "▲" : "▼") : ""),
          ),
        );
      }),
      el("th", { scope: "col", className: "col-menu" }, el("span", { className: "sr-only" }, "Actions")),
    );
    const shownIds = new Set(shownPlayers.map((p) => p.id));
    const rows = sortedManagePlayers().filter((p) => shownIds.has(p.id)).map((player) => {
      const row = el(
        "tr",
        {
          tabindex: "0",
          "aria-haspopup": "menu",
          onContextmenu: (event) => {
            event.preventDefault();
            openPlayerMenu(player, row, event.clientX, event.clientY);
          },
          onDblclick: () => editPlayer(player),
          onKeydown: (event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              const box = row.getBoundingClientRect();
              openPlayerMenu(player, row, box.left + 24, box.bottom);
            }
          },
        },
        el("td", { className: "col-number" }, numberBadge(player)),
        el(
          "td",
          { className: "col-name" },
          el("strong", {}, player.name),
          el("span", { className: "name-team" }, (teamById(player.team_id) || {}).name || ""),
        ),
        el("td", { className: "col-team" }, teamCell(player)),
        el("td", { className: "col-position" }, positionChip(player.position)),
        el("td", { className: "col-secondary_position" }, positionChip(player.secondary_position)),
        el(
          "td",
          { className: "col-grad_year" },
          player.grad_year || el("span", { className: "empty-cell" }, "—"),
        ),
        el("td", { className: "col-login" }, loginPill(player)),
        el(
          "td",
          { className: "col-menu" },
          el(
            "button",
            {
              type: "button",
              className: "row-menu-btn",
              "aria-label": `Manage ${player.name}`,
              "aria-haspopup": "menu",
              tabindex: "-1",
              onClick: (event) => {
                event.stopPropagation();
                const box = event.currentTarget.getBoundingClientRect();
                openPlayerMenu(player, row, box.right, box.bottom);
              },
            },
            "⋯",
          ),
        ),
      );
      return row;
    });
    managePlayerList.replaceChildren(
      el("table", { className: "data-table manage-table" }, el("thead", {}, head), el("tbody", {}, rows)),
    );
  }

  let playerMenu = null;

  function closePlayerMenu() {
    if (!playerMenu) {
      return;
    }
    const { node, row } = playerMenu;
    playerMenu = null;
    node.remove();
    if (row && row.isConnected) {
      row.classList.remove("menu-open");
    }
  }

  function openPlayerMenu(player, row, x, y) {
    const loginItems = player.has_login
      ? [
          { label: "Reset login", icon: "resetLogin", action: () => managePlayerLogin(player) },
          { label: "Remove login", icon: "key", action: () => clearPlayerLogin(player) },
        ]
      : [{ label: "Set login", icon: "key", action: () => managePlayerLogin(player) }];
    const groups = [
      {
        label: "Profile",
        items: [
          { label: "Edit player", icon: "edit", action: () => editPlayer(player) },
          { label: "Skills", icon: "rate", action: () => openPlayerSkills(player) },
          {
            label: "Open in Player Development",
            icon: "view",
            action: () => {
              go("dev");
              selectPlayer(player.id);
            },
          },
        ],
      },
      { label: "Login", items: loginItems },
      {
        label: "Danger",
        items: [{ label: "Delete player", icon: "delete", danger: true, action: () => removePlayer(player) }],
      },
    ];
    const details = [player.position, player.grad_year ? `Class of ${player.grad_year}` : ""]
      .filter(Boolean)
      .join(" · ");
    showContextMenu({
      title: player.name,
      sub: details,
      badge:
        player.number !== null && player.number !== undefined && player.number !== ""
          ? el("span", { className: "num-badge small" }, String(player.number))
          : null,
      groups,
      row,
      x,
      y,
      // Inside an open dialog the menu must share its top layer.
      host: row && row.closest("dialog[open]") ? row.closest("dialog[open]") : undefined,
    });
  }

  const playerSkillsModal = document.getElementById("player-skills-modal");
  const playerSkillsForm = document.getElementById("player-skills-form");
  const playerSkillsList = document.getElementById("player-skills-list");
  let playerSkillsTarget = null;

  async function openPlayerSkills(player) {
    let skills;
    try {
      skills = (await request("/api/skills")).skills || [];
    } catch (error) {
      showError(error.message);
      return;
    }
    playerSkillsTarget = player;
    const hidden = new Set(player.hidden_skill_ids || []);
    document.getElementById("player-skills-title").textContent = `Skills for ${player.name}`;
    fill(
      playerSkillsList,
      skills.map((skill) =>
        el(
          "label",
          {},
          el("input", { type: "checkbox", name: "skill_ids", value: skill.id, checked: !hidden.has(skill.id) }),
          skill.name,
        ),
      ),
    );
    document.getElementById("player-skills-new").value = "";
    document.getElementById("player-skills-new-all").checked = false;
    showDialog(playerSkillsModal);
  }

  const setAllPlayerSkills = (on) => {
    playerSkillsList.querySelectorAll("input[type=checkbox]").forEach((box) => {
      box.checked = on;
    });
  };
  document.getElementById("player-skills-all").addEventListener("click", () => setAllPlayerSkills(true));
  document.getElementById("player-skills-none").addEventListener("click", () => setAllPlayerSkills(false));
  document.getElementById("cancel-player-skills").addEventListener("click", () => hideDialog(playerSkillsModal));
  playerSkillsForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!playerSkillsTarget) return;
    const player = playerSkillsTarget;
    const body = {
      skill_ids: new FormData(playerSkillsForm).getAll("skill_ids"),
      new_skill: document.getElementById("player-skills-new").value,
      new_skill_for_all: document.getElementById("player-skills-new-all").checked,
    };
    const save = document.getElementById("player-skills-save");
    save.disabled = true;
    try {
      await request(`/api/players/${encodeURIComponent(player.id)}/skills`, {
        method: "PUT",
        body: JSON.stringify(body),
      });
      hideDialog(playerSkillsModal);
      await loadPlayers();
    } catch (error) {
      showError(error.message);
    } finally {
      save.disabled = false;
    }
  });

  function showContextMenu({ title, sub, badge, groups, row, x, y, host }) {
    closePlayerMenu();
    const run = (action) => () => {
      closePlayerMenu();
      action();
    };
    const node = el(
      "div",
      { className: "context-menu", role: "menu", "aria-label": title },
      el(
        "div",
        { className: "context-menu-head" },
        badge || null,
        el(
          "div",
          { className: "context-menu-who" },
          el("div", { className: "context-menu-name" }, title),
          sub ? el("div", { className: "context-menu-sub" }, sub) : null,
        ),
      ),
      groups.flatMap((group, index) => [
        index ? el("div", { className: "menu-sep", role: "separator" }) : null,
        el("div", { className: "menu-group-label", "aria-hidden": "true" }, group.label),
        ...group.items.map((item) =>
          el(
            "button",
            {
              type: "button",
              role: "menuitem",
              className: item.danger ? "menu-item danger" : "menu-item",
              onClick: run(item.action),
            },
            menuIcon(item.icon),
            item.label,
          ),
        ),
      ]),
    );
    (host || document.body).append(node);
    const box = node.getBoundingClientRect();
    node.style.left = `${Math.max(8, Math.min(x, window.innerWidth - box.width - 8))}px`;
    node.style.top = `${Math.max(8, Math.min(y, window.innerHeight - box.height - 8))}px`;
    row.classList.add("menu-open");
    playerMenu = { node, row };
    node.querySelector(".menu-item").focus();
  }

  // Pressing the button that opened the menu closes it; without swallowing
  // the click that follows, that same click would open the menu again.
  let swallowMenuClick = null;
  document.addEventListener(
    "pointerdown",
    (event) => {
      swallowMenuClick = null;
      if (playerMenu && !playerMenu.node.contains(event.target)) {
        const opener = event.target.closest?.('[aria-haspopup="menu"]');
        if (opener && playerMenu.row && playerMenu.row.contains(opener)) swallowMenuClick = opener;
        closePlayerMenu();
      }
    },
    true,
  );
  document.addEventListener(
    "click",
    (event) => {
      if (swallowMenuClick && swallowMenuClick.contains(event.target)) {
        event.preventDefault();
        event.stopPropagation();
      }
      swallowMenuClick = null;
    },
    true,
  );
  document.addEventListener(
    "keydown",
    (event) => {
      if (!playerMenu) {
        return;
      }
      if (event.key === "Escape") {
        // Close only the menu, not the Admin window behind it.
        event.preventDefault();
        event.stopPropagation();
        const { row } = playerMenu;
        closePlayerMenu();
        if (row && row.isConnected) row.focus();
      } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const buttons = [...playerMenu.node.querySelectorAll(".menu-item")];
        const index = buttons.indexOf(document.activeElement);
        const step = event.key === "ArrowDown" ? 1 : -1;
        buttons[(index + step + buttons.length) % buttons.length].focus();
      } else if (event.key === "Tab") {
        closePlayerMenu();
      }
    },
    true,
  );
  window.addEventListener("resize", closePlayerMenu);
  // Not "scroll": opening the menu on a half-visible row scrolls it into view,
  // and that scroll event would shut the menu straight away.
  ["wheel", "touchmove"].forEach((type) =>
    document.addEventListener(
      type,
      (event) => {
        if (playerMenu && !playerMenu.node.contains(event.target)) {
          closePlayerMenu();
        }
      },
      { capture: true, passive: true },
    ),
  );

  function renderPlayerLogins() {
    if (!playerLoginList) {
      return;
    }
    if (!state.players.length) {
      playerLoginList.replaceChildren(el("li", { className: "meta" }, "Add players to give them a login."));
      return;
    }
    playerLoginList.replaceChildren(
      ...state.players.map((player) => {
        const buttons = [
          el(
            "button",
            { type: "button", className: "btn", onClick: () => managePlayerLogin(player) },
            player.has_login ? "Reset login" : "Set login",
          ),
        ];
        if (player.has_login) {
          buttons.push(
            el(
              "button",
              { type: "button", className: "btn btn-danger", onClick: () => clearPlayerLogin(player) },
              "Remove",
            ),
          );
        }
        return el(
          "li",
          { className: "login-item" },
          el(
            "div",
            { className: "login-info" },
            el("strong", {}, [jersey(player), player.name].filter(Boolean).join(" ")),
            player.has_login
              ? el("span", { className: "meta" }, `Username: ${player.username || "—"}`)
              : null,
          ),
          el("span", { className: player.has_login ? "tag on" : "tag" }, player.has_login ? "Login set" : "No login"),
          el("div", { className: "login-actions" }, buttons),
        );
      }),
    );
  }

  function managePlayerLogin(player) {
    if (!player || !playerLoginModal) {
      return;
    }
    loginTargetId = player.id;
    const has = player.has_login;
    const title = document.getElementById("player-login-title");
    const help = document.getElementById("player-login-help");
    if (title) {
      title.textContent = `${has ? "Reset" : "Set"} login for ${player.name}`;
    }
    if (help) {
      help.textContent = has
        ? "Enter a new username and password for this player. The current login will stop working."
        : "Give this player a username and password so they can sign in and view their own development.";
    }
    playerLoginForm.reset();
    if (playerLoginUsername) {
      playerLoginUsername.value = player.username || "";
    }
    if (typeof playerLoginModal.showModal === "function") {
      playerLoginModal.showModal();
    } else {
      playerLoginModal.setAttribute("open", "");
    }
    if (playerLoginUsername) {
      playerLoginUsername.focus();
    }
  }

  function closePlayerLoginModal() {
    if (playerLoginModal.open) {
      playerLoginModal.close();
    } else {
      playerLoginModal.removeAttribute("open");
    }
  }

  async function clearPlayerLogin(player) {
    if (!player) {
      return;
    }
    if (!window.confirm(`Remove ${player.name}'s login? They will no longer be able to sign in.`)) {
      return;
    }
    try {
      await request(`/api/players/${encodeURIComponent(player.id)}/login`, {
        method: "DELETE",
      });
      await loadPlayers();
    } catch (error) {
      showError(error.message);
    }
  }

  // -- authentication ----------------------------------------------------
  function showLogin() {
    state.role = null;
    state.csrf = null;
    state.player = null;
    state.accessLevel = "";
    state.can = { admin: false, content: false, view_all: false };
    state.players = [];
    rep.design = reportDesign(readStored("idev.reportDesign", ""));
    rep.summary = readStored("idev.reportSummary", "") === "1";
    rep.openedMsg = null;
    rep.backTo = "";
    rep.open = "";
    rep.preview = null;
    clearViewHash();
    state.staff = [];
    state.selectedId = null;
    state.detail = null;
    state.team = {};
    state.alarms = [];
    state.messages = [];
    state.staffName = "";
    stopShell();
    renderBrandTeam();
    showCommIcons();
    renderCommBadges();
    document.querySelectorAll("dialog[open]").forEach((dialog) => dialog.close());
    appView.classList.add("hidden");
    appView.classList.remove("role-player", "no-admin", "collapsed", "menu-open");
    forgot.form.classList.add("hidden");
    loginForm.classList.remove("hidden");
    loginView.classList.remove("hidden");
    loginFx.reset();
    loginFx.embers(true);
    const remembered = readStored("idev.loginUser", "");
    loginRemember.checked = Boolean(remembered);
    if (remembered) loginUsername.value = remembered;
    if (window.matchMedia("(min-width: 901px)").matches) (remembered ? loginPassword : loginUsername).focus();
  }

  function handleSignedOut() {
    const wasSignedIn = state.role !== null;
    showLogin();
    if (wasSignedIn) {
      loginFx.alert("Your session ended. Please sign in again.");
    }
  }

  function applySession(session) {
    state.role = session.role;
    state.csrf = session.csrf || null;
    state.player = session.player || null;
    state.parent = session.parent || null;
    state.accessLevel = session.access_level || "";
    state.can = session.can || { admin: false, content: false, view_all: false };
    state.staffName = session.staff_name || "";
    loginError.textContent = "";
    loginView.classList.add("hidden");
    loginFx.embers(false);
    appView.classList.remove("hidden");
    // Only "Full" staff and coaches see the roster admin tools.
    appView.classList.toggle("no-admin", !canAdmin());
    if (state.role === "player") {
      appView.classList.add("role-player");
      sessionLabel.textContent = state.parent
        ? `Signed in: ${state.parent.name}`
        : state.player
          ? `Signed in: ${state.player.name}`
          : "Signed in";
      renderParentSwitch();
      state.selectedId = state.player ? state.player.id : null;
      if (state.selectedId) {
        loadDetail(state.selectedId).catch((error) => showError(error.message));
      }
    } else {
      appView.classList.remove("role-player");
      if (state.role === "staff") {
        const lvl = state.accessLevel ? ` (${state.accessLevel})` : "";
        sessionLabel.textContent = `${session.staff_name || "Staff"}${lvl}`;
      } else {
        sessionLabel.textContent = "Signed in as Coach";
      }
      loadPlayers().catch((error) => showError(error.message));
      loadStaff().catch((error) => showError(error.message));
    }
    // Team + season appears in the header for both roles.
    loadTeam().catch((error) => showError(error.message));
    // Alarms + messages are available to both roles (compose vs inbox).
    showCommIcons();
    loadAlarms().catch(() => {});
    loadMessages().catch(() => {});
    if (state.role !== "player" && !alarmPoll) {
      alarmPoll = window.setInterval(() => {
        if (state.role && state.role !== "player" && !document.hidden) loadAlarms().catch(() => {});
      }, 60000);
    }
    startShell();
  }

  async function doLogin(body) {
    loginError.textContent = "";
    forgotStatus("");
    loginFx.busy(loginSubmit, "Signing in…");
    try {
      const response = await fetch("/api/login", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(body),
      });
      const payload = await response.json().catch(() => ({}));
      loginFx.idle(loginSubmit, "Sign in");
      if (!response.ok) {
        loginFx.alert(response.status === 401 ? "Username or password is incorrect. Check them and try again." : payload.error || "Could not sign in.");
        loginFx.shake(loginForm);
        loginPassword.select();
        return;
      }
      if (loginRemember.checked) writeStored("idev.loginUser", String(body.username || "").trim());
      else removeStored("idev.loginUser");
      // A fresh sign-in starts on Home, not wherever the last session left off.
      clearViewHash();
      if (loginForm) loginForm.reset();
      loginFx.flash();
      loginFx.toast("Signed in");
      applySession(payload);
    } catch (_error) {
      loginFx.idle(loginSubmit, "Sign in");
      loginFx.alert("Could not reach the server. Check your connection and try again.");
    }
  }

  async function bootstrap() {
    try {
      const session = await request("/api/session");
      if (session && session.authenticated) {
        applySession(session);
      } else {
        showLogin();
      }
    } catch (_error) {
      showLogin();
    }
  }

  // Look and feel of the sign-in screen: field errors, the "charging"
  // button, the lightning flash on success, toasts and drifting embers.
  const loginSubmit = document.getElementById("login-submit");
  const loginRemember = document.getElementById("login-remember");
  const loginFx = (() => {
    const alertEl = document.getElementById("login-alert");
    const capsEl = document.getElementById("login-caps");
    const flashEl = document.getElementById("lp-flash");
    const toastEl = document.getElementById("lp-toast");
    const canvas = document.getElementById("lp-embers");
    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    let toastTimer = 0;
    let raf = 0;
    let running = false;
    let sparks = [];
    let W = 0;
    let H = 0;
    let wide = false;
    let last = 0;
    const colors = ["253,203,14", "247,147,30", "239,77,60"];

    function fieldError(input, message) {
      const box = loginView.querySelector(`.lp-field[data-field="${input.id}"]`);
      const note = document.getElementById(`${input.id}-err`);
      if (box) box.classList.toggle("bad", Boolean(message));
      if (note) note.textContent = message || "";
      input.setAttribute("aria-invalid", message ? "true" : "false");
    }

    function busy(btn, label) {
      btn.disabled = true;
      btn.classList.add("loading");
      btn.querySelector("span").textContent = label;
    }

    function idle(btn, label) {
      btn.disabled = false;
      btn.classList.remove("loading");
      btn.querySelector("span").textContent = label;
    }

    function flash() {
      if (still.matches) return;
      flashEl.classList.remove("go");
      void flashEl.offsetWidth;
      flashEl.classList.add("go");
    }

    function toast(message) {
      toastEl.textContent = message;
      toastEl.classList.add("on");
      window.clearTimeout(toastTimer);
      toastTimer = window.setTimeout(() => toastEl.classList.remove("on"), 2400);
    }

    function spawn(anywhere) {
      return {
        x: Math.random() * W,
        y: anywhere ? Math.random() * H : H + 10,
        r: Math.random() * 1.8 + 0.6,
        v: Math.random() * 0.5 + 0.25,
        sw: Math.random() * Math.PI * 2,
        sa: Math.random() * 0.5 + 0.2,
        a: Math.random() * 0.6 + 0.25,
        col: colors[(Math.random() * 3) | 0],
      };
    }

    // Desktop sparks are paced against the panel height (0.85-2.55% of it per second,
    // mostly 1.7%), fade in where they're born and are gone by the top fifth.
    function spawnWide(anywhere) {
      const rate = 0.0085 + 0.017 * ((Math.random() + Math.random()) / 2);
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
        ? Array.from({ length: Math.max(30, Math.min(100, Math.round((W * H) / 9000))) }, () => spawnWide(true))
        : Array.from({ length: Math.max(24, Math.min(70, Math.round((W * H) / 16000))) }, () => spawn(true));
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

    function embers(on) {
      running = on && !still.matches;
      window.cancelAnimationFrame(raf);
      if (!running) return;
      size();
      last = 0;
      tick();
    }

    window.addEventListener("resize", () => {
      if (running) size();
    });
    document.addEventListener("visibilitychange", () => {
      window.cancelAnimationFrame(raf);
      last = 0;
      if (running && !document.hidden) tick();
    });

    function alert(message) {
      alertEl.textContent = message || "";
      alertEl.classList.toggle("hidden", !message);
    }

    function shake(form) {
      form.classList.remove("shake");
      void form.offsetWidth;
      form.classList.add("shake");
    }

    function enter(form) {
      form.classList.remove("enter");
      void form.offsetWidth;
      form.classList.add("enter");
    }

    function capsCheck(e) {
      if (e.getModifierState) capsEl.classList.toggle("hidden", !e.getModifierState("CapsLock"));
    }
    loginPassword.addEventListener("keydown", capsCheck);
    loginPassword.addEventListener("keyup", capsCheck);
    loginPassword.addEventListener("blur", () => capsEl.classList.add("hidden"));

    function reset() {
      alert("");
      capsEl.classList.add("hidden");
      document.getElementById("lp-request-note").classList.add("hidden");
      loginView.querySelectorAll("input:not([type=checkbox])").forEach((input) => fieldError(input, ""));
      loginView.querySelectorAll(".lp-eye").forEach((btn) => showPassword(btn, false));
      idle(loginSubmit, "Sign in");
    }

    function showPassword(btn, show) {
      const input = btn.parentElement.querySelector("input");
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-pressed", String(show));
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
    }

    loginView.querySelectorAll(".lp-eye").forEach((btn) => {
      btn.addEventListener("click", () => showPassword(btn, btn.getAttribute("aria-pressed") !== "true"));
    });
    loginView.querySelectorAll("input:not([type=checkbox])").forEach((input) => {
      input.addEventListener("input", () => {
        fieldError(input, "");
        alert("");
      });
    });

    return { fieldError, busy, idle, flash, toast, embers, reset, alert, shake, enter };
  })();

  if (loginForm) {
    loginForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const noUser = !loginUsername.value.trim();
      const noPass = !loginPassword.value;
      loginFx.fieldError(loginUsername, noUser ? "Enter your username." : "");
      loginFx.fieldError(loginPassword, noPass ? "Enter your password." : "");
      if (noUser) return loginUsername.focus();
      if (noPass) return loginPassword.focus();
      doLogin({ username: loginUsername.value, password: loginPassword.value });
    });
    document.getElementById("lp-help").addEventListener("click", () => {
      loginFx.toast("Trouble signing in? Ask your coach to check your username or reset your password.");
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !loginView.classList.contains("hidden") && !forgot.form.classList.contains("hidden")) showForgot(false);
    });
    document.getElementById("lp-request").addEventListener("click", () => {
      document.getElementById("lp-request-note").classList.remove("hidden");
    });
  }

  const forgot = {
    form: document.getElementById("forgot-form"),
    user: document.getElementById("forgot-username"),
    code: document.getElementById("forgot-code"),
    pass: document.getElementById("forgot-password"),
    confirm: document.getElementById("forgot-confirm"),
    step: document.getElementById("forgot-step-code"),
    submit: document.getElementById("forgot-submit"),
    resend: document.getElementById("forgot-resend"),
    status: document.getElementById("forgot-status"),
    sent: false,
  };

  function forgotStatus(text) {
    forgot.status.textContent = text;
    forgot.status.classList.toggle("hidden", !text);
  }

  function showForgot(on) {
    loginError.textContent = "";
    forgotStatus("");
    loginForm.classList.toggle("hidden", on);
    forgot.form.classList.toggle("hidden", !on);
    loginFx.enter(on ? forgot.form : loginForm);
    if (!on) {
      loginUsername.focus();
      return;
    }
    forgot.sent = false;
    forgot.step.classList.add("hidden");
    forgot.resend.classList.add("hidden");
    forgot.submit.querySelector("span").textContent = "Send code";
    forgot.submit.disabled = false;
    forgot.user.readOnly = false;
    forgot.user.value = loginUsername.value.trim();
    forgot.code.value = "";
    forgot.pass.value = "";
    forgot.confirm.value = "";
    forgot.user.focus();
    fetch("/api/session", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then((res) => res.json())
      .then((info) => {
        if (info && info.authenticated === false && info.password_reset === false) {
          forgot.submit.disabled = true;
          loginError.textContent = "Resetting by email or text isn't set up for this team yet. Ask your coach to reset your password.";
        }
      })
      .catch(() => {});
  }

  async function forgotPost(url, body) {
    const res = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(payload.error || "Something went wrong. Please try again.");
    return payload;
  }

  async function sendResetCode() {
    const username = forgot.user.value.trim();
    if (!username) {
      loginError.textContent = "Enter your username.";
      return;
    }
    loginError.textContent = "";
    forgot.submit.disabled = true;
    try {
      await forgotPost("/api/password/forgot", { username });
      forgot.sent = true;
      forgot.user.readOnly = true;
      forgot.step.classList.remove("hidden");
      forgot.resend.classList.remove("hidden");
      forgot.submit.querySelector("span").textContent = "Set new password";
      forgotStatus(`If ${username} has an email or phone number on file, a code is on its way. It works for 15 minutes.`);
      forgot.code.focus();
    } catch (error) {
      loginError.textContent = error.message;
    }
    forgot.submit.disabled = false;
  }

  async function finishReset() {
    const code = forgot.code.value.replace(/\s/g, "");
    const password = forgot.pass.value;
    let problem = "";
    if (!/^\d{6}$/.test(code)) problem = "Enter the 6-digit code from the email or text.";
    else if (password.length < 4) problem = "Use at least 4 characters for the new password.";
    else if (password !== forgot.confirm.value) problem = "The two passwords don't match.";
    if (problem) {
      loginError.textContent = problem;
      return;
    }
    loginError.textContent = "";
    forgot.submit.disabled = true;
    try {
      const out = await forgotPost("/api/password/reset", { username: forgot.user.value.trim(), code, password });
      showForgot(false);
      loginUsername.value = out.username || forgot.user.value.trim();
      loginPassword.value = "";
      loginPassword.focus();
      forgotStatus("Your password is changed. Sign in with the new one.");
    } catch (error) {
      loginError.textContent = error.message;
    }
    forgot.submit.disabled = false;
  }

  if (forgot.form) {
    document.getElementById("forgot-open").addEventListener("click", () => showForgot(true));
    document.getElementById("forgot-back").addEventListener("click", () => showForgot(false));
    forgot.resend.addEventListener("click", () => {
      forgot.code.value = "";
      sendResetCode();
    });
    forgot.form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (forgot.sent) finishReset();
      else sendResetCode();
    });
  }

  logoutBtn.addEventListener("click", async () => {
    try {
      await request("/api/logout", { method: "POST" });
    } catch (_error) {
      /* ignore */
    }
    showLogin();
  });

  // The Roster & Logins and Team & Staff pages share the Admin window's tab markup.
  function selectTab(tabs, name) {
    tabs.forEach((tab) => {
      const selected = tab.dataset.tab === name;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
      document.getElementById(tab.getAttribute("aria-controls")).classList.toggle("hidden", !selected);
    });
  }

  function openRoster(tabName) {
    if (tabName) selectTab(rosterTabs, tabName);
    go("roster");
  }

  function openTeams(tabName) {
    if (tabName) selectTab(teamsTabs, tabName);
    go("teams");
  }

  closeStatsBtn.addEventListener("click", closeStatsModal);
  document.getElementById("close-kpi").addEventListener("click", () => hideDialog(kpiModal));
  const radarModal = document.getElementById("radar-modal");
  document.getElementById("close-radar").addEventListener("click", () => hideDialog(radarModal));
  if (metricsModal) {
    metricsModal.addEventListener("click", (event) => {
      if (event.target === metricsModal) hideDialog(metricsModal);
    });
  }
  radarModal.addEventListener("click", (event) => {
    if (event.target === radarModal) hideDialog(radarModal);
  });
  kpiModal.addEventListener("click", (event) => {
    if (event.target === kpiModal) hideDialog(kpiModal);
  });
  statsModal.addEventListener("click", (event) => {
    if (event.target === statsModal) {
      closeStatsModal();
    }
  });

  // The old Game stats toggle remembered its state here; it no longer exists.
  try {
    window.localStorage.removeItem("idev.gameStatsOpen");
  } catch (error) {
    // Storage can be blocked in private browsing; nothing to clean up then.
  }

  [rosterTabs, teamsTabs].forEach((tabs) =>
    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => selectTab(tabs, tab.dataset.tab));
      tab.addEventListener("keydown", (event) => {
        if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
        event.preventDefault();
        const step = event.key === "ArrowRight" ? 1 : -1;
        const next = tabs[(index + step + tabs.length) % tabs.length];
        selectTab(tabs, next.dataset.tab);
        next.focus();
      });
    }),
  );

  // Add-player modal open/close.
  function openAddPlayerModal() {
    addForm.reset();
    const picked = shell.teams.filter((t) => shell.teamSel.has(t.id));
    if (picked.length === 1) addForm.elements.team_id.value = picked[0].id;
    if (typeof addPlayerModal.showModal === "function") {
      addPlayerModal.showModal();
    } else {
      addPlayerModal.setAttribute("open", "");
    }
    const nameField = document.getElementById("player-name");
    if (nameField) {
      nameField.focus();
    }
  }

  function closeAddPlayerModal() {
    if (addPlayerModal.open) {
      addPlayerModal.close();
    } else {
      addPlayerModal.removeAttribute("open");
    }
  }

  if (openAddPlayerBtn) {
    openAddPlayerBtn.addEventListener("click", openAddPlayerModal);
  }

  addPlayerModal.addEventListener("click", (event) => {
    if (event.target === addPlayerModal) {
      closeAddPlayerModal();
    }
  });

  let staffEditing = null;
  const staffRolePick = document.getElementById("staff-role-pick");
  const staffRoleInput = document.getElementById("staff-role");

  // A role that isn't one of the listed ones is kept as typed, under Other.
  function setStaffRole(role) {
    const text = String(role || "").trim();
    const match = [...staffRolePick.options].find((o) => o.value && o.value !== "other" && o.value.toLowerCase() === text.toLowerCase());
    staffRolePick.value = match ? match.value : text ? "other" : "";
    staffRoleInput.value = match ? "" : text;
    syncStaffRole();
  }

  function syncStaffRole() {
    const other = staffRolePick.value === "other";
    document.getElementById("staff-role-other").classList.toggle("hidden", !other);
    staffRoleInput.required = other;
  }

  staffRolePick.addEventListener("change", () => {
    syncStaffRole();
    if (staffRolePick.value === "other") staffRoleInput.focus();
  });

  function staffRoleValue() {
    return staffRolePick.value === "other" ? staffRoleInput.value.trim() : staffRolePick.value;
  }

  function openStaffModal(member, focusId) {
    staffForm.reset();
    staffEditing = member && member.id ? member : null;
    const editing = Boolean(staffEditing);
    document.getElementById("staff-modal-title").textContent = editing ? "Edit staff member" : "Add staff member";
    document.getElementById("staff-modal-note").textContent = editing
      ? "Update their details, teams and login."
      : "Grant a coach or team helper access to the app.";
    document.getElementById("staff-save").textContent = editing ? "Save changes" : "Save staff";
    document.getElementById("staff-password").placeholder = editing
      ? member.has_password ? "Leave blank to keep the current password" : "At least 4 characters"
      : "At least 4 characters";
    if (editing) {
      document.getElementById("staff-name").value = member.name || "";
      document.getElementById("staff-contact").value = member.contact || "";
      document.getElementById("staff-access").value = member.access_level || "";
      document.getElementById("staff-username").value = member.username || "";
    }
    setStaffRole(editing ? member.role : "");
    renderStaffTeamChecks(staffTeamsBox, editing && Array.isArray(member.team_ids) ? member.team_ids : []);
    if (typeof staffModal.showModal === "function") {
      staffModal.showModal();
    } else {
      staffModal.setAttribute("open", "");
    }
    document.getElementById(focusId || "staff-name").focus();
  }

  function closeStaffModal() {
    if (staffModal.open) {
      staffModal.close();
    }
    staffForm.reset();
    staffEditing = null;
  }

  openStaffBtn.addEventListener("click", () => openStaffModal());

  // Click on the backdrop (outside the form) closes the modal.
  staffModal.addEventListener("click", (event) => {
    if (event.target === staffModal) {
      closeStaffModal();
    }
  });

  if (openTeamBtn) {
    openTeamBtn.addEventListener("click", () => openTeamModal(null));
  }
  if (cancelTeam) {
    cancelTeam.addEventListener("click", closeTeamModal);
  }
  if (teamModal) {
    teamModal.addEventListener("click", (event) => {
      if (event.target === teamModal) {
        closeTeamModal();
      }
    });
  }
  if (teamForm) {
    teamForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = new FormData(teamForm);
      const body = {
        name: form.get("name"),
        sport: form.get("sport"),
        year: form.get("year"),
        season: form.get("season"),
        age_bracket: form.get("age_bracket"),
        play_year: form.get("play_year"),
      };
      try {
        if (shell.editingTeamId) {
          await request(`/api/teams/${encodeURIComponent(shell.editingTeamId)}`, {
            method: "PUT",
            body: JSON.stringify(body),
          });
        } else {
          await request("/api/teams", { method: "POST", body: JSON.stringify(body) });
        }
        closeTeamModal();
        await loadTeams();
        await loadTeam();
      } catch (error) {
        showError(error.message);
      }
    });
  }

  if (cancelDrill) {
    cancelDrill.addEventListener("click", closeDrillModal);
  }
  if (drillModal) {
    drillModal.addEventListener("click", (event) => {
      if (event.target === drillModal) {
        closeDrillModal();
      }
    });
  }
  if (drillForm) {
    drillForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!drillTargetId) {
        return;
      }
      const form = new FormData(drillForm);
      try {
        await request(`/api/players/${encodeURIComponent(drillTargetId)}/drills`, {
          method: "POST",
          body: JSON.stringify({
            name: form.get("name"),
            frequency: form.get("frequency"),
            link: form.get("link"),
          }),
        });
        closeDrillModal();
        await loadDetail(state.selectedId);
      } catch (error) {
        showError(error.message);
      }
    });
  }

  if (cancelEditPlayer) {
    cancelEditPlayer.addEventListener("click", closeEditPlayer);
  }
  if (editPlayerModal) {
    editPlayerModal.addEventListener("click", (event) => {
      if (event.target === editPlayerModal) {
        closeEditPlayer();
      }
    });
  }
  if (editPlayerForm) {
    editPlayerForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!editTargetId) {
        return;
      }
      const form = new FormData(editPlayerForm);
      try {
        await request(`/api/players/${encodeURIComponent(editTargetId)}`, {
          method: "PUT",
          body: JSON.stringify({
            name: form.get("name"),
            position: form.get("position"),
            secondary_position: form.get("secondary_position"),
            grad_year: form.get("grad_year"),
            number: form.get("number"),
            team_id: form.get("team_id") || undefined,
          }),
        });
        closeEditPlayer();
        loadTeams().catch(() => {});
        await loadPlayers();
      } catch (error) {
        showError(error.message);
      }
    });
  }

  if (cancelPlayerLogin) {
    cancelPlayerLogin.addEventListener("click", closePlayerLoginModal);
  }
  if (playerLoginModal) {
    playerLoginModal.addEventListener("click", (event) => {
      if (event.target === playerLoginModal) {
        closePlayerLoginModal();
      }
    });
  }
  if (playerLoginForm) {
    playerLoginForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!loginTargetId) {
        return;
      }
      const username = playerLoginUsername.value.trim();
      const password = playerLoginPassword.value;
      try {
        await request(`/api/players/${encodeURIComponent(loginTargetId)}/login`, {
          method: "PUT",
          body: JSON.stringify({ username, password }),
        });
        closePlayerLoginModal();
        await loadPlayers();
      } catch (error) {
        showError(error.message);
      }
    });
  }

  if (cancelNote) {
    cancelNote.addEventListener("click", closeNoteModal);
  }
  if (noteModal) {
    noteModal.addEventListener("click", (event) => {
      if (event.target === noteModal) {
        closeNoteModal();
      }
    });
  }
  if (noteForm) {
    noteForm.addEventListener("submit", saveNote);
  }
  if (closeNoteView) {
    closeNoteView.addEventListener("click", closeNoteViewModal);
  }
  if (noteViewModal) {
    noteViewModal.addEventListener("click", (event) => {
      if (event.target === noteViewModal) {
        closeNoteViewModal();
      }
    });
  }

  if (alarmBtn) {
    alarmBtn.addEventListener("click", () => go("alarms"));
  }
  if (messageBtn) {
    messageBtn.addEventListener("click", openMessageModal);
  }
  if (closeMessage) {
    closeMessage.addEventListener("click", () => hideDialog(messageModal));
  }
  if (messageForm) {
    messageForm.addEventListener("submit", submitMessage);
  }
  if (messageAudience) {
    messageAudience.addEventListener("change", updateMessageRecipient);
  }
  if (messageModal) {
    messageModal.addEventListener("click", (event) => {
      if (event.target === messageModal) {
        hideDialog(messageModal);
      }
    });
  }

  cancelAdd.addEventListener("click", () => {
    addForm.reset();
    closeAddPlayerModal();
  });

  cancelStaff.addEventListener("click", closeStaffModal);

  staffForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(staffForm);
    const body = {
      name: form.get("name"),
      role: staffRoleValue(),
      contact: form.get("contact"),
      access_level: form.get("access_level"),
      team_ids: form.getAll("team_ids"),
    };
    const username = (form.get("username") || "").trim();
    const password = (form.get("password") || "").trim();
    if (staffEditing) {
      const id = encodeURIComponent(staffEditing.id);
      try {
        await request(`/api/staff/${id}`, { method: "PUT", body: JSON.stringify({ ...body, username }) });
        if (password) await request(`/api/staff/${id}/password`, { method: "PUT", body: JSON.stringify({ password }) });
        closeStaffModal();
        await loadStaff();
      } catch (error) {
        showError(error.message);
      }
      return;
    }
    if (username || password) {
      body.username = username;
      body.password = password;
    }
    try {
      await request("/api/staff", {
        method: "POST",
        body: JSON.stringify(body),
      });
      closeStaffModal();
      await loadStaff();
    } catch (error) {
      showError(error.message);
    }
  });

  cancelImport.addEventListener("click", () => {
    importForm.reset();
    resetImportPreview();
  });

  rosterText.addEventListener("input", resetImportPreview);

  rosterFile.addEventListener("change", async () => {
    resetImportPreview();
    const file = rosterFile.files && rosterFile.files[0];
    if (!file) {
      return;
    }
    if (!file.name.toLowerCase().endsWith(".csv")) {
      rosterFile.value = "";
      showError("Choose a .csv file");
      return;
    }
    if (file.size > 200 * 1024) {
      rosterFile.value = "";
      showError("Roster file must be 200 KB or smaller");
      return;
    }
    try {
      rosterText.value = await file.text();
    } catch (_error) {
      rosterFile.value = "";
      showError("Could not read that file");
    }
  });

  importForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = rosterText.value;
    try {
      if (!state.importReady) {
        const result = await request("/api/players/import", {
          method: "POST",
          body: JSON.stringify({ text, preview: true, team_id: importForm.elements.team_id.value || undefined }),
        });
        renderImportPreview(result);
        return;
      }
      const result = await request("/api/players/import", {
        method: "POST",
        body: JSON.stringify({ text, preview: false, team_id: importForm.elements.team_id.value || undefined }),
      });
      const imported = result.imported || [];
      importForm.reset();
      resetImportPreview();
      await loadPlayers(imported.length ? imported[0].id : undefined);
      loadTeams().catch(() => {});
    } catch (error) {
      resetImportPreview();
      showError(error.message);
    }
  });

  cancelStatsImport.addEventListener("click", () => {
    statsImportForm.reset();
    resetStatsImportPreview();
  });

  statsText.addEventListener("input", resetStatsImportPreview);

  statsFile.addEventListener("change", async () => {
    resetStatsImportPreview();
    const file = statsFile.files && statsFile.files[0];
    if (!file) {
      return;
    }
    if (!file.name.toLowerCase().endsWith(".csv")) {
      statsFile.value = "";
      showError("Choose a .csv file");
      return;
    }
    if (file.size > 200 * 1024) {
      statsFile.value = "";
      showError("Stats file must be 200 KB or smaller");
      return;
    }
    try {
      statsText.value = await file.text();
    } catch (_error) {
      statsFile.value = "";
      showError("Could not read that file");
    }
  });

  statsImportForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = statsText.value;
    try {
      if (!state.statsImportReady) {
        const result = await request("/api/stats/import", {
          method: "POST",
          body: JSON.stringify({ text, preview: true }),
        });
        renderStatsImportPreview(result);
        return;
      }
      const result = await request("/api/stats/import", {
        method: "POST",
        body: JSON.stringify({ text, preview: false }),
      });
      const updated = result.updated || [];
      statsImportForm.reset();
      resetStatsImportPreview();
      statsPreview.textContent = `Updated GameChanger stats for ${updated.length} player${updated.length === 1 ? "" : "s"}.`;
      statsPreview.classList.remove("hidden");
      await loadPlayers(updated.includes(state.selectedId) ? state.selectedId : updated[0]);
    } catch (error) {
      resetStatsImportPreview();
      showError(error.message);
    }
  });

  addForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(addForm);
    const body = {
      name: form.get("name"),
      position: form.get("position"),
      secondary_position: form.get("secondary_position"),
      team_year: form.get("team_year"),
      grad_year: form.get("grad_year"),
      team_type: form.get("team_type"),
      number: form.get("number"),
      team_id: form.get("team_id") || undefined,
    };
    const username = (form.get("username") || "").trim();
    const password = (form.get("password") || "").trim();
    if (username || password) {
      body.username = username;
      body.password = password;
    }
    try {
      const created = await request("/api/players", {
        method: "POST",
        body: JSON.stringify(body),
      });
      addForm.reset();
      closeAddPlayerModal();
      await loadPlayers(created.id);
      loadTeams().catch(() => {});
    } catch (error) {
      showError(error.message);
    }
  });

  // ---------- Team shell: sidebar, Home, Schedule ----------
  const sideNav = document.getElementById("side-nav");
  const teamSwitchBtn = document.getElementById("team-switch");
  const teamSwitchName = document.getElementById("team-switch-name");
  const teamSwitchSub = document.getElementById("team-switch-sub");
  const collapseBtn = document.getElementById("collapse-btn");
  const nextCard = document.getElementById("next-card");
  const meBox = document.getElementById("me");
  const meAvatar = document.getElementById("me-avatar");
  const meName = document.getElementById("me-name");
  const sideScrim = document.getElementById("side-scrim");
  const hamburgerBtn = document.getElementById("hamburger");
  const pageHeading = document.getElementById("page-heading");
  const homeView = document.getElementById("home-view");
  const scheduleView = document.getElementById("schedule-view");
  const pageView = document.getElementById("page-view");
  const devView = document.getElementById("dev-view");
  const eventPop = document.getElementById("event-pop");
  const eventModal = document.getElementById("event-modal");
  const eventForm = document.getElementById("event-form");
  const eventTeamSelect = document.getElementById("event-team");
  const eventAllDay = document.getElementById("event-all-day");
  const eventTimes = document.getElementById("event-times");
  const deleteEventBtn = document.getElementById("delete-event");
  const staffTeamsBox = document.getElementById("staff-teams");

  const EVENT_TYPES = [
    { id: "practice", label: "Practice" },
    { id: "game", label: "Game" },
    { id: "tournament", label: "Tournament" },
    { id: "training", label: "Training" },
    { id: "scrimmage", label: "Scrimmage" },
  ];

  const SHELL_ICONS = {
    home: '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
    calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    trend: '<path d="m22 7-8.5 8.5-5-5L2 17"/><path d="M16 7h6v6"/>',
    chart: '<path d="M18 20V10M12 20V4M6 20v-6"/>',
    gauge: '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
    clipboard: '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M9 12h6M9 16h4"/>',
    book: '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 6-10 7L2 6"/>',
    contact: '<path d="M16 2v2"/><path d="M7 22v-2a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v2"/><path d="M8 2v2"/><circle cx="12" cy="11" r="3"/><rect x="3" y="4" width="18" height="18" rx="2"/>',
    phone: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>',
    chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
    printer: '<path d="M6 9V2h12v7"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
    copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    help: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3M12 17h.01"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    star: '<path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01z"/>',
    chevL: '<path d="m15 18-6-6 6-6"/>',
    chevR: '<path d="m9 18 6-6-6-6"/>',
    expandAll: '<path d="m7 15 5 5 5-5"/><path d="m7 9 5-5 5 5"/>',
    collapseAll: '<path d="m7 20 5-5 5 5"/><path d="m7 4 5 5 5-5"/>',
    pin: '<path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/>',
    clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
    grid: '<rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    bag: '<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>',
    receipt: '<path d="M4 2v20l3-2 3 2 2-2 2 2 3-2 3 2V2l-3 2-3-2-2 2-2-2-3 2Z"/><path d="M8 8h8M8 12h8M8 16h5"/>',
    dollar: '<circle cx="12" cy="12" r="10"/><path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8"/><path d="M12 18V6"/>',
    camera: '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/>',
    megaphone: '<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',
    chevD: '<path d="m6 9 6 6 6-6"/>',
    chevU: '<path d="m18 15-6-6-6 6"/>',
    archive: '<rect x="2" y="3" width="20" height="5" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8"/><path d="M10 12h4"/>',
    inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    trash: '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    settings: '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>',
  };

  function shellIcon(name, cls) {
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("class", cls || "ico");
    svg.innerHTML = SHELL_ICONS[name];
    return svg;
  }

  // replaceChildren would print null/false as text, so drop them first.
  function fill(node, ...kids) {
    node.replaceChildren(...kids.flat(Infinity).filter((k) => k !== null && k !== undefined && k !== false));
  }

  function readStored(key, fallback) {
    try {
      const value = window.localStorage.getItem(key);
      return value === null ? fallback : value;
    } catch (_error) {
      return fallback;
    }
  }

  function writeStored(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch (_error) {
      // Private browsing can block storage; the setting still applies for this visit.
    }
  }

  function removeStored(key) {
    try {
      window.localStorage.removeItem(key);
    } catch (_error) {
      /* storage unavailable */
    }
  }

  const VIEWS = ["home", "schedule", "dev", "reports", "drills", "resources", "store", "fundraising", "fees", "social", "family", "contacts", "messages", "alarms", "measure", "plan", "roster", "teams", "site-admin", "help"];
  const ADMIN_VIEWS = ["roster", "teams", "site-admin"];

  function viewAllowed(name) {
    if (!VIEWS.includes(name)) return false;
    if (ADMIN_VIEWS.includes(name)) return canAdmin();
    if (name === "social") return !isPlayerView();
    if (name === "family") return isPlayerView();
    if (name === "fees") return feeAccess() !== "none";
    if (name === "contacts") return !isPlayerView();
    if (name === "measure") return !isPlayerView();
    return true;
  }

  const shell = {
    view: "home",
    teams: [],
    // Selected team ids; empty means every team the viewer can see.
    teamSel: new Set(),
    events: [],
    types: new Set(EVENT_TYPES.map((t) => t.id)),
    month: null,
    calMode: readStored("idev.calMode", "month") === "list" ? "list" : "month",
    collapsed: readStored("idev.sideCollapsed", "0") === "1",
    editingEventId: null,
    editingTeamId: null,
    eventsLoaded: false,
  };

  // ----- dates (events use local YYYY-MM-DD strings) -----
  function ymd(date) {
    const m = String(date.getMonth() + 1).padStart(2, "0");
    const d = String(date.getDate()).padStart(2, "0");
    return `${date.getFullYear()}-${m}-${d}`;
  }

  function parseYmd(text) {
    const [y, m, d] = String(text).split("-").map(Number);
    return new Date(y, (m || 1) - 1, d || 1);
  }

  function addDays(date, n) {
    const next = new Date(date.getFullYear(), date.getMonth(), date.getDate());
    next.setDate(next.getDate() + n);
    return next;
  }

  function todayDate() {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), now.getDate());
  }

  function fmtDay(date) {
    return date.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
  }

  function fmtTime(hhmm) {
    if (!hhmm) return "";
    const [h, m] = hhmm.split(":").map(Number);
    const suffix = h >= 12 ? "PM" : "AM";
    const hour = h % 12 || 12;
    return `${hour}:${String(m).padStart(2, "0")} ${suffix}`;
  }

  function fmtTimeShort(hhmm) {
    if (!hhmm) return "";
    const [h, m] = hhmm.split(":").map(Number);
    const hour = h % 12 || 12;
    return `${hour}${m ? `:${String(m).padStart(2, "0")}` : ""}${h >= 12 ? "p" : "a"}`;
  }

  function eventTimeLabel(ev) {
    if (ev.all_day) return "All day";
    return ev.end_time ? `${fmtTime(ev.start_time)} – ${fmtTime(ev.end_time)}` : fmtTime(ev.start_time);
  }

  function eventSpanDays(ev) {
    return Math.round((parseYmd(ev.end_date || ev.date) - parseYmd(ev.date)) / 86400000) + 1;
  }

  function isPlayerView() {
    return state.role === "player";
  }

  function teamById(id) {
    return shell.teams.find((t) => t.id === id) || null;
  }

  function teamShort(id) {
    const team = teamById(id);
    return team ? team.name : "Team";
  }

  function typeLabel(id) {
    const type = EVENT_TYPES.find((t) => t.id === id);
    return type ? type.label : id;
  }

  function teamSelected(teamId) {
    return !shell.teamSel.size || shell.teamSel.has(teamId);
  }

  // Roster rail, Home numbers and the calendar all follow the team switcher.
  function teamPlayers() {
    if (shell.teams.length < 2 || !shell.teamSel.size) return state.players;
    return state.players.filter((p) => shell.teamSel.has(p.team_id));
  }

  function saveTeamSel() {
    writeStored("idev.teams", JSON.stringify([...shell.teamSel]));
  }

  function setTeamSel(ids) {
    shell.teamSel = new Set(ids);
    saveTeamSel();
    teamSelectionChanged();
  }

  function teamSelectionChanged() {
    renderTeamSwitch();
    renderBrandTeam();
    renderRoster();
    renderBrandMeta();
    const pool = teamPlayers();
    if (!isPlayerView() && pool.length && !pool.some((p) => p.id === state.selectedId)) {
      selectPlayer(pool[0].id);
    }
    renderShell();
  }

  // ----- loading -----
  async function loadTeams() {
    if (!state.role) return;
    const data = await request("/api/teams");
    shell.teams = data.teams || [];
    let stored = [];
    try {
      stored = JSON.parse(readStored("idev.teams", "[]"));
    } catch (_error) {
      stored = [];
    }
    const valid = (Array.isArray(stored) ? stored : []).filter((id) => teamById(id));
    shell.teamSel = new Set(isPlayerView() ? [] : valid);
    fillTeamSelects();
    renderTeamSummary();
    renderTeamSwitch();
    renderBrandTeam();
    renderRoster();
    renderBrandMeta();
    renderManagePlayers();
    if (state.staff) renderStaff();
    renderShell();
  }

  function eventsWindow() {
    const today = todayDate();
    const month = shell.month || new Date(today.getFullYear(), today.getMonth(), 1);
    const gridStart = addDays(month, -month.getDay());
    const gridEnd = addDays(gridStart, 41);
    const from = gridStart < today ? gridStart : addDays(today, -1);
    const horizon = addDays(today, 45);
    const to = gridEnd > horizon ? gridEnd : horizon;
    return { from: ymd(from), to: ymd(to) };
  }

  async function loadEvents() {
    if (!state.role) return;
    const range = eventsWindow();
    const data = await request(`/api/events?from=${range.from}&to=${range.to}`);
    shell.events = data.events || [];
    shell.eventsLoaded = true;
    renderShell();
  }

  function visibleEvents() {
    return shell.events.filter((ev) => teamSelected(ev.team_id) && shell.types.has(ev.type));
  }

  function eventsOn(day) {
    const key = ymd(day);
    return visibleEvents().filter((ev) => ev.date <= key && key <= (ev.end_date || ev.date));
  }

  function upcoming(days) {
    const out = [];
    const today = todayDate();
    for (let i = 0; i < days; i += 1) {
      const day = addDays(today, i);
      const list = eventsOn(day);
      if (list.length) out.push({ day, list });
    }
    return out;
  }

  function nextEvent() {
    const now = new Date();
    const nowTime = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    const today = todayDate();
    for (let i = 0; i < 45; i += 1) {
      const day = addDays(today, i);
      const list = eventsOn(day).filter(
        (ev) => !ev.cancelled && (i > 0 || ev.all_day || (ev.end_time || ev.start_time) >= nowTime),
      );
      if (list.length) return { day, ev: list[0] };
    }
    return null;
  }

  // ----- sidebar -----
  function navGroups() {
    const messagesBadge = isPlayerView() ? unreadCount(state.messages) : 0;
    const alarmsBadge = isPlayerView() ? unreadCount(state.alarms) : newAckCount();
    if (isPlayerView()) {
      return [
        [
          { id: "home", label: "Home", icon: "home" },
          { id: "schedule", label: "Schedule", icon: "calendar" },
          { id: "dev", label: "My Development", icon: "trend" },
          { id: "reports", label: "My report", icon: "chart" },
          { id: "drills", label: "Drills & Plans", icon: "clipboard", badge: unseenResources("drills") },
          { id: "resources", label: "Resources", icon: "book", badge: unseenResources() },
          { id: "store", label: "Team store", icon: "bag", badge: unseenStore("item") },
          { id: "fundraising", label: "Fundraising", icon: "dollar", badge: unseenStore("fundraiser") },
          { id: "fees", label: "Fees", icon: "receipt", badge: feesBadge() },
          { id: "family", label: "My family", icon: "contact" },
        ],
        [
          { id: "messages", label: "Messages", icon: "mail", badge: messagesBadge },
          { id: "alarms", label: "Reminders", icon: "bell", badge: alarmsBadge },
          { id: "help", label: "Help", icon: "help" },
        ],
      ];
    }
    const manage = [];
    if (canAdmin()) {
      manage.push(
        { id: "roster", label: "Roster & Logins", icon: "users" },
        { id: "teams", label: "Team & Staff", icon: "shield" },
      );
    }
    manage.push({ id: "contacts", label: "Contacts", icon: "contact" });
    manage.push(
      { id: "messages", label: "Messages", icon: "mail" },
      { id: "alarms", label: "Reminders", icon: "bell", badge: alarmsBadge },
    );
    if (canAdmin()) manage.push({ id: "site-admin", label: "Site Admin", icon: "settings" });
    manage.push({ id: "help", label: "Help", icon: "help" });
    return [
      [
        { id: "home", label: "Home", icon: "home" },
        { id: "schedule", label: "Schedule", icon: "calendar" },
        { id: "dev", label: "Player Development", icon: "trend" },
        { id: "measure", label: "Measurements", icon: "gauge" },
        { id: "reports", label: "Reports", icon: "chart" },
        { id: "drills", label: "Drills & Plans", icon: "clipboard" },
        { id: "resources", label: "Resources", icon: "book" },
        { id: "store", label: "Team store", icon: "bag" },
        { id: "fundraising", label: "Fundraising", icon: "dollar" },
        feeAccess() !== "none" ? { id: "fees", label: "Fees", icon: "receipt", badge: feesBadge() } : null,
        { id: "social", label: "Social", icon: "megaphone" },
      ].filter(Boolean),
      manage,
    ];
  }

  function renderSide() {
    if (!sideNav) return;
    appView.classList.toggle("collapsed", shell.collapsed);
    fill(collapseBtn, shellIcon("chevL"));
    const label = shell.collapsed ? "Expand menu" : "Minimize menu";
    collapseBtn.setAttribute("aria-label", label);
    collapseBtn.title = label;
    collapseBtn.setAttribute("aria-expanded", String(!shell.collapsed));

    fill(
      sideNav,
      navGroups().map((items, i) => [
        i ? el("div", { className: "nav-sep", role: "separator" }) : null,
        el(
          "ul",
          { className: "nav-list" },
          items.map((item) => {
            const active = !item.action && shell.view === item.id;
            return el(
              "li",
              {},
              el(
                "button",
                {
                  type: "button",
                  className: "nav-item" + (active ? " active" : ""),
                  "aria-current": active ? "page" : undefined,
                  "aria-label": item.label,
                  "data-tip": item.badge ? `${item.label} (${item.badge})` : item.label,
                  dataset: { nav: item.id },
                  onClick: () => {
                    closeDrawer();
                    if (item.action) item.action();
                    else go(item.id);
                  },
                },
                shellIcon(item.icon),
                el("span", { className: "nav-label" }, item.label),
                item.badge ? el("span", { className: "nav-badge" }, item.badge > 99 ? "99+" : String(item.badge)) : null,
              ),
            );
          }),
        ),
      ]),
    );

    const who = state.parent ? state.parent.name : whoAmI();
    const mePhoto = !state.parent && isPlayerView() ? playerPhotoUrl(state.player) : "";
    if (mePhoto) fill(meAvatar, el("img", { src: mePhoto, alt: "" }));
    else meAvatar.textContent = initialsOf(who);
    meName.textContent = who;
    greetedAs = timeOfDay();
    meBox.setAttribute("data-tip", who);
    renderNextCard();
  }

  function whoAmI() {
    if (isPlayerView()) return (state.player && state.player.name) || "Player";
    if (state.role === "staff") return state.staffName || "Staff";
    return "Coach";
  }

  function initialsOf(name) {
    const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
    if (!parts.length) return "?";
    return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
  }

  function renderTeamSwitch() {
    if (!teamSwitchBtn) return;
    const sports = new Set(shell.teams.map((t) => t.sport));
    if (isPlayerView() || shell.teams.length < 2) {
      const team = shell.teams[0];
      teamSwitchName.textContent = team ? team.name : "My team";
      teamSwitchSub.textContent = team ? [team.sport, team.season, team.year].filter(Boolean).join(" · ") : "";
      teamSwitchBtn.disabled = true;
      teamSwitchBtn.classList.add("hidden");
      return;
    }
    teamSwitchBtn.disabled = false;
    teamSwitchBtn.classList.remove("hidden");
    if (!shell.teamSel.size) {
      teamSwitchName.textContent = "All teams";
      teamSwitchSub.textContent = `${plural(shell.teams.length, "team")} · ${plural(sports.size, "sport")}`;
    } else {
      const picked = shell.teams.filter((t) => shell.teamSel.has(t.id));
      teamSwitchName.textContent = picked.length === 1 ? picked[0].name : `${picked.length} teams`;
      teamSwitchSub.textContent =
        picked.length === 1 ? picked[0].sport : picked.map((t) => t.name).join(" · ");
    }
  }

  let teamMenu = null;

  function closeTeamMenu() {
    if (teamMenu) {
      teamMenu.remove();
      teamMenu = null;
    }
  }

  function openTeamMenu() {
    if (teamMenu) {
      closeTeamMenu();
      return;
    }
    const option = (label, sub, checked, pick) =>
      el(
        "button",
        {
          type: "button",
          role: "menuitemradio",
          "aria-checked": String(checked),
          onClick: () => {
            closeTeamMenu();
            pick();
          },
        },
        label,
        sub ? el("span", { className: "team-menu-sub" }, sub) : null,
      );
    teamMenu = el(
      "div",
      { className: "team-menu", role: "menu", "aria-label": "Choose team" },
      option("All teams", plural(shell.teams.length, "team"), !shell.teamSel.size, () => setTeamSel([])),
      shell.teams
        .filter((team) => !team.archived)
        .map((team) =>
          option(
            team.name,
            [team.sport, plural(team.player_count || 0, "player")].join(" · "),
            shell.teamSel.size === 1 && shell.teamSel.has(team.id),
            () => setTeamSel([team.id]),
          ),
        ),
      shell.teams.some((team) => team.archived)
        ? el("div", { className: "team-menu-label", "aria-hidden": "true" }, "Past seasons")
        : null,
      shell.teams
        .filter((team) => team.archived)
        .map((team) =>
          option(
            team.name,
            [team.sport, [team.season, team.year].filter(Boolean).join(" ") || "Past season"].join(" · "),
            shell.teamSel.size === 1 && shell.teamSel.has(team.id),
            () => setTeamSel([team.id]),
          ),
        ),
    );
    document.body.append(teamMenu);
    const box = teamSwitchBtn.getBoundingClientRect();
    teamMenu.style.left = `${Math.max(8, box.left)}px`;
    teamMenu.style.top = `${box.bottom + 6}px`;
    const first = teamMenu.querySelector("button");
    if (first) first.focus();
  }

  function renderNextCard() {
    const next = shell.eventsLoaded ? nextEvent() : null;
    if (!next) {
      nextCard.classList.add("hidden");
      nextCard.replaceChildren();
      return;
    }
    const today = todayDate();
    const when = next.day.getTime() === today.getTime() ? "Today" : fmtDay(next.day);
    const time = next.ev.all_day ? "All day" : fmtTime(next.ev.start_time);
    fill(
      nextCard,
      el("p", { className: "next-eyebrow" }, "Next up"),
      el("span", { className: `type-dot t-${next.ev.type}` }),
      el("p", { className: "next-title" }, next.ev.title),
      el("p", { className: "next-meta" }, `${when} · ${time}`),
      el(
        "p",
        { className: "next-meta" },
        [shell.teams.length > 1 ? teamShort(next.ev.team_id) : "", next.ev.location].filter(Boolean).join(" · "),
      ),
      el(
        "button",
        {
          type: "button",
          className: "btn btn-primary btn-block btn-sm",
          onClick: (e) => openEventPop(next.ev, e.currentTarget),
        },
        "View details",
      ),
    );
    nextCard.classList.remove("hidden");
  }

  function closeDrawer() {
    appView.classList.remove("menu-open");
  }

  // ----- routing -----
  function clearViewHash() {
    if (window.location.hash) history.replaceState(null, "", window.location.pathname + window.location.search);
  }

  function viewFromHash() {
    const name = (window.location.hash || "").replace(/^#/, "").split("?")[0];
    return viewAllowed(name) ? name : "home";
  }

  function go(view) {
    const target = viewAllowed(view) ? view : "home";
    if (window.location.hash !== `#${target}`) {
      window.location.hash = target;
      return;
    }
    showView(target);
  }

  function showView(view) {
    if (view === "site-admin" && shell.view !== "site-admin") {
      siteAdmin.tab = siteAdmin.nextTab || "support";
      siteAdmin.nextTab = "";
      siteAdmin.loadDelivery = siteAdmin.tab === "delivery";
    }
    shell.view = view;
    if (view === "messages") markBoardSeen();
    if (view === "fees" && fees.data) loadFees();
    closeEventPop();
    closeDrawer();
    homeView.classList.toggle("hidden", view !== "home");
    scheduleView.classList.toggle("hidden", view !== "schedule");
    devView.classList.toggle("hidden", view !== "dev");
    rosterView.classList.toggle("hidden", view !== "roster");
    teamsView.classList.toggle("hidden", view !== "teams");
    pageView.classList.toggle("hidden", !["reports", "drills", "resources", "store", "fundraising", "fees", "social", "family", "contacts", "messages", "alarms", "measure", "plan", "site-admin", "help"].includes(view));
    const headings = {
      home: "Home",
      schedule: "Schedule",
      dev: isPlayerView() ? "My development" : "Player development",
      reports: isPlayerView() ? "My report" : "Reports",
      drills: "Drills & plans",
      resources: "Resources",
      store: "Team store",
      fundraising: "Fundraising",
      fees: "Fees",
      social: "Social",
      family: "My family",
      contacts: "Contacts",
      messages: "Messages",
      alarms: "Reminders",
      plan: "Practice plan",
      measure: "Measurements",
      roster: "Roster & Logins",
      teams: "Team & Staff",
      "site-admin": "Site Admin",
      help: "Help",
    };
    pageHeading.textContent = headings[view];
    // Home, Schedule and the info pages carry their own large title.
    pageHeading.classList.toggle("hidden", view !== "dev");
    renderShell();
    if (view === "alarms") markAlarmsSeen();
    if (view === "plan" && !planUi.plan && !planUi.newFor && planUi.id) openPlan(planUi.id, planUi.mode);
    window.scrollTo(0, 0);
  }

  window.addEventListener("hashchange", () => {
    if (state.role) showView(viewFromHash());
  });

  function renderShell() {
    if (!state.role) return;
    renderSide();
    if (shell.view === "home") renderHome();
    else if (shell.view === "schedule") renderSchedule();
    else if (shell.view === "resources" || shell.view === "drills") {
      res = libraries[shell.view];
      renderResources();
    }
    else if (shell.view === "store" || shell.view === "fundraising") renderStore();
    else if (shell.view === "fees") renderFeesPage();
    else if (shell.view === "social") renderSocial();
    else if (shell.view === "family" || shell.view === "contacts") renderFamily();
    else if (shell.view === "messages") renderMessagesPage();
    else if (shell.view === "alarms") renderAlarmsPage();
    else if (shell.view === "plan") renderPlanPage();
    else if (shell.view === "measure") renderMeasurePage();
    else if (shell.view === "roster") renderRosterPage();
    else if (shell.view === "teams") renderTeamsPage();
    else if (shell.view === "reports") renderReports();
    else if (shell.view === "site-admin") {
      if (!brandEdit.suggestions.length) refreshLogoSuggestions();
      if (siteAdmin.tab === "support") loadSupport();
      if (siteAdmin.tab === "backups") loadBackups();
      if (siteAdmin.tab === "calendars") loadCalendars();
      if (siteAdmin.tab === "delivery" && siteAdmin.loadDelivery) {
        siteAdmin.loadDelivery = false;
        loadDeliveryForm();
      }
      renderBranding();
    }
    else if (shell.view === "help") renderPage(shell.view);
  }

  // ----- shared pieces -----
  function typeChips(onChange, range) {
    const allTypes = shell.types.size === EVENT_TYPES.length;
    const counts = {};
    shell.events.forEach((ev) => {
      if (!teamSelected(ev.team_id)) return;
      if (range && ((ev.end_date || ev.date) < range.from || ev.date > range.to)) return;
      counts[ev.type] = (counts[ev.type] || 0) + 1;
    });
    const chips = el(
      "div",
      { className: "chips", role: "group", "aria-label": "Event types" },
      el(
        "button",
        {
          type: "button",
          className: "chip chip-all" + (allTypes ? " on" : ""),
          "aria-pressed": String(allTypes),
          onClick: () => {
            shell.types = new Set(EVENT_TYPES.map((t) => t.id));
            onChange();
          },
        },
        "All events",
      ),
      EVENT_TYPES.map((t) =>
        el(
          "button",
          {
            type: "button",
            className: `chip t-${t.id}` + (shell.types.has(t.id) && !allTypes ? " on" : ""),
            "aria-pressed": String(shell.types.has(t.id) && !allTypes),
            onClick: () => {
              // First click from "All" narrows to that type; later clicks add or remove.
              if (allTypes) shell.types = new Set([t.id]);
              else if (shell.types.has(t.id)) shell.types.delete(t.id);
              else shell.types.add(t.id);
              if (!shell.types.size) shell.types = new Set(EVENT_TYPES.map((x) => x.id));
              onChange();
            },
          },
          el("span", { className: `type-dot t-${t.id}` }),
          t.label,
          el("span", { className: "chip-count" }, String(counts[t.id] || 0)),
        ),
      ),
    );
    const picked = EVENT_TYPES.filter((t) => shell.types.has(t.id));
    const menu = pickMenu({
      key: "events",
      title: "Events",
      summary: allTypes ? "All events" : picked.length === 1 ? picked[0].label : `${picked.length} types`,
      active: !allTypes,
      label: "Show event types",
      allOption: {
        key: "all",
        label: "All events",
        checked: allTypes,
        onPick: () => {
          shell.types = new Set(EVENT_TYPES.map((t) => t.id));
          onChange();
        },
      },
      options: EVENT_TYPES.map((t) => ({
        key: t.id,
        label: t.label,
        checked: !allTypes && shell.types.has(t.id),
        lead: el("span", { className: `type-dot t-${t.id}` }),
        sub: String(counts[t.id] || 0),
        onPick: () => {
          if (allTypes) shell.types = new Set([t.id]);
          else if (shell.types.has(t.id)) {
            if (shell.types.size === 1) return onChange();
            shell.types.delete(t.id);
          } else shell.types.add(t.id);
          if (shell.types.size === EVENT_TYPES.length) shell.types = new Set(EVENT_TYPES.map((x) => x.id));
          onChange();
        },
      })),
    });
    // CSS shows the chips on wide screens and the pop-up menu on phones.
    return el("div", { className: "type-filter" }, chips, menu);
  }

  function toggleTeamSel(teamId, onChange) {
    const ids = shell.teamSel.size ? new Set(shell.teamSel) : new Set(shell.teams.map((t) => t.id));
    if (ids.has(teamId)) {
      if (ids.size === 1) return;
      ids.delete(teamId);
    } else {
      ids.add(teamId);
    }
    shell.teamSel = ids.size === shell.teams.length ? new Set() : ids;
    saveTeamSel();
    teamSelectionChanged();
    onChange();
  }

  function selectAllTeams(onChange) {
    if (!shell.teamSel.size) return;
    shell.teamSel = new Set();
    saveTeamSel();
    teamSelectionChanged();
    onChange();
  }

  function mixedSports() {
    return new Set(shell.teams.map((t) => (t.sport || "").toLowerCase())).size > 1;
  }

  function teamChips(onChange) {
    if (isPlayerView() || shell.teams.length < 2) return null;
    // CSS shows the chip row on wide screens and the pop-up menu on phones.
    return el("div", { className: "team-filter" }, teamRow(onChange), teamPickMenu(onChange));
  }

  function teamRow(onChange) {
    const all = !shell.teamSel.size;
    const showSport = mixedSports();
    return el(
      "div",
      { className: "chips team-strip", role: "group", "aria-label": "Teams" },
      el(
        "button",
        { type: "button", className: "chip chip-team chip-all-teams" + (all ? " on" : ""), "aria-pressed": String(all), onClick: () => selectAllTeams(onChange) },
        "All teams",
      ),
      shell.teams.map((team) => {
        const on = !all && teamSelected(team.id);
        return el(
          "button",
          {
            type: "button",
            className: "chip chip-team" + (on ? " on" : ""),
            "aria-pressed": String(on),
            title: team.sport ? `${team.name} · ${team.sport}` : team.name,
            onClick: () => (all ? pickOnlyTeam(team.id, onChange) : toggleTeamSel(team.id, onChange)),
          },
          el("span", { className: "chip-check" }, on ? shellIcon("check") : null),
          team.name,
          showSport ? el("span", { className: "chip-sport" }, team.sport) : null,
        );
      }),
    );
  }

  function pickOnlyTeam(teamId, onChange) {
    shell.teamSel = new Set([teamId]);
    saveTeamSel();
    teamSelectionChanged();
    onChange();
  }

  let pickMenuOpen = "";

  function closePickMenus() {
    pickMenuOpen = "";
    document.querySelectorAll(".pick-menu.open").forEach((n) => {
      n.classList.remove("open");
      const btn = n.querySelector(".pick-menu-btn");
      if (btn) btn.setAttribute("aria-expanded", "false");
    });
  }

  document.addEventListener("pointerdown", (e) => {
    if (pickMenuOpen && !e.target.closest(".pick-menu")) closePickMenus();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !pickMenuOpen) return;
    const btn = document.querySelector(".pick-menu.open .pick-menu-btn");
    closePickMenus();
    if (btn) btn.focus();
  });

  // Phone-sized checklist pop-up. Options stay open while picking; the page
  // re-renders on each pick, so focus is restored to the same option.
  function pickMenu({ key, icon, title, summary, active, label, allOption, options }) {
    const open = pickMenuOpen === key;
    const refocus = (optKey) => {
      const target = document.querySelector(`.pick-menu.open [data-pick="${optKey}"]`);
      if (target) target.focus();
    };
    const option = (o) =>
      el(
        "label",
        { className: "pick-menu-opt" + (o.checked ? " on" : "") },
        el("input", {
          type: "checkbox",
          checked: o.checked,
          "data-pick": o.key,
          onChange: () => {
            o.onPick();
            refocus(o.key);
          },
        }),
        el("span", { className: "chip-check", "aria-hidden": "true" }, o.checked ? shellIcon("check") : null),
        o.lead || null,
        el("span", { className: "pick-menu-name" }, o.label),
        o.sub != null ? el("span", { className: "pick-menu-sub" }, o.sub) : null,
      );
    return el(
      "div",
      { className: "pick-menu" + (open ? " open" : "") },
      el(
        "button",
        {
          type: "button",
          className: "chip pick-menu-btn" + (active ? " on" : ""),
          "aria-haspopup": "true",
          "aria-expanded": String(open),
          onClick: (e) => {
            const wrap = e.currentTarget.parentElement;
            const opening = !wrap.classList.contains("open");
            closePickMenus();
            if (opening) {
              pickMenuOpen = key;
              wrap.classList.add("open");
              e.currentTarget.setAttribute("aria-expanded", "true");
            }
          },
        },
        icon ? shellIcon(icon, "ico ico-sm") : null,
        el("span", { className: "pick-menu-label" }, el("span", { className: "meta" }, `${title}: `), summary),
        shellIcon("chevD", "ico ico-sm pick-menu-caret"),
      ),
      el(
        "div",
        { className: "pick-menu-pop", role: "group", "aria-label": label },
        option(allOption),
        el("div", { className: "pick-menu-sep" }),
        options.map(option),
        el("button", { type: "button", className: "btn btn-sm pick-menu-done", onClick: closePickMenus }, "Done"),
      ),
    );
  }

  function teamPickMenu(onChange) {
    const all = !shell.teamSel.size;
    const picked = shell.teams.filter((t) => teamSelected(t.id));
    const showSport = mixedSports();
    return pickMenu({
      key: "teams",
      icon: "users",
      title: "Teams",
      summary: all ? "All teams" : picked.length === 1 ? picked[0].name : `${picked.length} of ${shell.teams.length} teams`,
      active: !all,
      label: "Show teams",
      allOption: { key: "all", label: "All teams", checked: all, onPick: () => selectAllTeams(onChange) },
      options: shell.teams.map((team) => ({
        key: team.id,
        label: team.name,
        checked: !all && teamSelected(team.id),
        sub: showSport ? team.sport : null,
        onPick: () => (all ? pickOnlyTeam(team.id, onChange) : toggleTeamSel(team.id, onChange)),
      })),
    });
  }

  function eventRow(ev, day) {
    const span = eventSpanDays(ev);
    const dayIndex = Math.round((day - parseYmd(ev.date)) / 86400000) + 1;
    return el(
      "button",
      {
        type: "button",
        className: `ev-row t-${ev.type}` + (ev.cancelled ? " cancelled" : ""),
        onClick: (e) => openEventPop(ev, e.currentTarget),
      },
      el("span", { className: "ev-time mono" }, ev.all_day ? "All day" : fmtTime(ev.start_time)),
      el(
        "span",
        { className: "ev-main" },
        el(
          "span",
          { className: "ev-title" },
          ev.title,
          span > 1 ? el("span", { className: "ev-days" }, ` · day ${dayIndex} of ${span}`) : null,
        ),
        ev.location ? el("span", { className: "ev-sub" }, shellIcon("pin", "ico ico-sm"), ev.location) : null,
      ),
      !isPlayerView() && shell.teams.length > 1 ? el("span", { className: "ev-team" }, teamShort(ev.team_id)) : el("span", {}),
      ev.cancelled
        ? el("span", { className: "type-pill cancelled-pill" }, "Cancelled")
        : el("span", { className: `type-pill t-${ev.type}` }, typeLabel(ev.type)),
    );
  }

  function agendaList(days, full) {
    const today = todayDate();
    return el(
      "div",
      { className: "agenda" + (full ? " agenda-full" : "") },
      days.map(({ day, list }) => {
        const isToday = day.getTime() === today.getTime();
        return el(
          "div",
          { className: "agenda-day" },
          el("p", { className: "agenda-date" + (isToday ? " today" : "") }, isToday ? (full ? `Today · ${fmtDay(day)}` : "Today") : fmtDay(day)),
          list.map((ev) => eventRow(ev, day)),
        );
      }),
    );
  }

  function kpiCard(k) {
    return el(
      "article",
      { className: `kpi a-${k.accent}` },
      el("p", { className: "kpi-label" }, k.label),
      el("p", { className: "kpi-value" }, k.value, k.unit ? el("span", { className: "kpi-unit" }, ` ${k.unit}`) : null),
      k.foot ? el("p", { className: "kpi-foot" + (k.footCls ? ` ${k.footCls}` : "") }, k.foot) : null,
    );
  }

  // Uses the device's clock, so it matches wherever the person is signing in.
  function timeOfDay(now = new Date()) {
    const hour = now.getHours();
    if (hour >= 5 && hour < 12) return "Good morning";
    if (hour >= 12 && hour < 17) return "Good afternoon";
    return "Good evening";
  }

  function greeting() {
    const firstName = (name) => (name || "").trim().split(/\s+/)[0];
    let first = "";
    if (state.parent) first = firstName(state.parent.name);
    else if (isPlayerView()) first = firstName(state.player && state.player.name);
    else first = state.role === "staff" ? firstName(state.staffName) || "Coach" : "Coach";
    return first ? `${timeOfDay()}, ${first}` : timeOfDay();
  }

  let greetedAs = "";
  window.setInterval(() => {
    if (!greetedAs || timeOfDay() === greetedAs) return;
    greetedAs = timeOfDay();
    const title = homeView.querySelector(".page-titles h1");
    if (title) title.textContent = greeting();
  }, 60000);

  function pageTop(title, actions, beside) {
    return el(
      "div",
      { className: `page-top${beside ? " has-beside" : ""}` },
      el(
        "div",
        { className: "page-titles" },
        el(
          "p",
          { className: "eyebrow" },
          new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric", year: "numeric" }),
        ),
        beside ? el("div", { className: "page-title-row" }, el("h1", {}, title), beside) : el("h1", {}, title),
      ),
      actions && actions.length ? el("div", { className: "page-actions" }, actions) : null,
    );
  }

  function renderRosterPage() {
    fill(document.getElementById("roster-top"), pageTop("Roster & Logins", []));
  }

  function renderTeamsPage() {
    fill(document.getElementById("teams-top"), pageTop("Team & Staff", []));
  }

  // ----- Home -----
  // Home's week shows every event type; the type filter belongs to the Schedule page.
  function homeWeek() {
    const today = todayDate();
    return Array.from({ length: 7 }, (_, i) => {
      const day = addDays(today, i);
      const key = ymd(day);
      const list = shell.events.filter((ev) => teamSelected(ev.team_id) && ev.date <= key && key <= (ev.end_date || ev.date));
      return { day, list };
    });
  }

  const WEEK_TILE_MAX = 2;
  const WEEK_NOTES_MAX = 4;

  function weekTimeRange(ev) {
    if (ev.all_day || !ev.start_time) return "All day";
    return ev.end_time ? `${fmtTime(ev.start_time)} – ${fmtTime(ev.end_time)}` : fmtTime(ev.start_time);
  }

  // Each event once, in day order, even when it spans several days.
  function weekEvents(week) {
    const seen = new Set();
    const out = [];
    week.forEach(({ day, list }) =>
      list.forEach((ev) => {
        if (seen.has(ev.id)) return;
        seen.add(ev.id);
        out.push({ ev, day });
      }),
    );
    return out;
  }

  function weekNextUp(events) {
    const now = new Date();
    const nowTime = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    const today = ymd(todayDate());
    return events.find(({ ev, day }) => !ev.cancelled && (ymd(day) !== today || ev.all_day || (ev.end_time || ev.start_time || "") >= nowTime));
  }

  function weekLegend(events, canAdd) {
    const counts = {};
    events.forEach(({ ev }) => (counts[ev.type] = (counts[ev.type] || 0) + 1));
    const label = !events.length ? (canAdd ? "No events this week. Add one:" : "No events this week.") : canAdd ? "Add:" : "This week:";
    return el(
      "div",
      { className: "week-empty week-legend" },
      el("span", {}, label),
      EVENT_TYPES.map((t) => {
        const n = counts[t.id] || 0;
        const inner = [el("span", { className: "type-dot", "aria-hidden": "true" }), t.label, n ? el("span", { className: "week-type-count" }, String(n)) : null];
        return canAdd
          ? el("button", { type: "button", className: `btn week-type t-${t.id}`, title: `Add a ${t.label.toLowerCase()}`, onClick: () => openEventModal(null, ymd(todayDate()), t.id) }, inner)
          : el("span", { className: `week-type static t-${t.id}` }, inner);
      }),
    );
  }

  function weekInfo(events) {
    const next = weekNextUp(events);
    const flagged = events.filter(({ ev }) => ev.cancelled || (ev.notes || "").trim());
    const dayLabel = (day) => (ymd(day) === ymd(todayDate()) ? "Today" : day.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" }));
    const nextBlock = el(
      "div",
      { className: "week-info-block" },
      el("p", { className: "week-info-title" }, "Next up"),
      next
        ? el(
            "button",
            { type: "button", className: `week-next t-${next.ev.type}`, onClick: (e) => openEventPop(next.ev, e.currentTarget) },
            el("span", { className: "week-next-head" }, el("strong", {}, next.ev.title), el("span", { className: `type-pill t-${next.ev.type}` }, typeLabel(next.ev.type))),
            el("span", { className: "week-next-meta" }, shellIcon("clock", "ico ico-sm"), `${dayLabel(next.day)} · ${weekTimeRange(next.ev)}`),
            next.ev.location ? el("span", { className: "week-next-meta" }, shellIcon("pin", "ico ico-sm"), next.ev.location) : null,
            !isPlayerView() && shell.teams.length > 1 ? el("span", { className: "week-next-meta" }, shellIcon("users", "ico ico-sm"), teamShort(next.ev.team_id)) : null,
          )
        : el("p", { className: "meta" }, events.length ? "Nothing else on the schedule this week." : "Nothing on the schedule this week."),
    );
    const notesBlock = el(
      "div",
      { className: "week-info-block" },
      el("p", { className: "week-info-title" }, "Notes & changes"),
      flagged.length
        ? el(
            "ul",
            { className: "week-notes" },
            flagged.slice(0, WEEK_NOTES_MAX).map(({ ev, day }) =>
              el(
                "li",
                {},
                el(
                  "button",
                  { type: "button", className: `week-note t-${ev.type}` + (ev.cancelled ? " cancelled" : ""), onClick: (e) => openEventPop(ev, e.currentTarget) },
                  el("span", { className: "week-note-head" }, el("span", { className: "type-dot", "aria-hidden": "true" }), el("strong", {}, ev.title), el("span", { className: "meta" }, ` · ${dayLabel(day)}`)),
                  ev.cancelled ? el("span", { className: "week-note-flag" }, "Cancelled") : null,
                  (ev.notes || "").trim() ? el("span", { className: "week-note-text" }, ev.notes.trim()) : null,
                ),
              ),
            ),
            flagged.length > WEEK_NOTES_MAX ? el("li", {}, el("button", { type: "button", className: "week-more", onClick: () => go("schedule") }, `+${flagged.length - WEEK_NOTES_MAX} more in the calendar`)) : null,
          )
        : el("p", { className: "meta" }, events.length ? "No notes or cancellations this week." : "Notes and cancellations for this week's events show here."),
    );
    return el("div", { className: "week-info" }, nextBlock, notesBlock);
  }

  function weekStrip(week, compact) {
    const canAdd = canContent();
    const perTile = compact ? 1 : WEEK_TILE_MAX;
    const events = weekEvents(week);
    const tiles = week.map(({ day, list }, i) => {
      const isToday = i === 0;
      const shown = list.slice(0, perTile);
      const more = list.length - shown.length;
      return el(
        "div",
        { className: "week-day" + (isToday ? " today" : "") + (list.length ? " has-events" : "") },
        el("p", { className: "week-dow" }, day.toLocaleDateString(undefined, { weekday: "short" })),
        el(
          "p",
          { className: "week-num" },
          String(day.getDate()),
          more ? el("button", { type: "button", className: "week-more", title: `${more} more on ${fmtDay(day)}`, onClick: () => go("schedule") }, `+${more}`) : null,
        ),
        list.length
          ? el(
              "div",
              { className: "week-events" },
              shown.map((ev) =>
                el(
                  "button",
                  {
                    type: "button",
                    className: `week-ev t-${ev.type}` + (ev.cancelled ? " cancelled" : ""),
                    title: `${ev.all_day ? "All day" : fmtTime(ev.start_time)} · ${ev.title} · ${typeLabel(ev.type)}${ev.cancelled ? " (cancelled)" : ""}`,
                    onClick: (e) => openEventPop(ev, e.currentTarget),
                  },
                  el("span", { className: "type-dot", "aria-hidden": "true" }),
                  el("span", { className: "week-ev-title" }, ev.title),
                ),
              ),
            )
          : null,
        el(
          "div",
          { className: "week-foot" },
          isToday && !list.length ? el("span", { className: "week-today" }, "Today") : null,
          canAdd
            ? el("button", { type: "button", className: "week-add", "aria-label": `Add an event on ${fmtDay(day)}`, title: "Add event", onClick: () => openEventModal(null, ymd(day)) }, "+")
            : null,
        ),
      );
    });
    return el("div", { className: "week-wrap" }, el("div", { className: "week-strip" }, tiles), weekLegend(events, canAdd), weekInfo(events));
  }

  // ----- Home: message board (staff-wide messages) -----
  const BOARD_MAX = 4;
  const BOARD_SEEN_KEY = "idev.boardSeen";
  const board = { draft: "", error: "", posting: false };

  function boardAuthorMe() {
    return state.role === "staff" ? state.staffName || "" : "Coach";
  }

  function boardPosts() {
    return (state.messages || [])
      .filter((m) => m.audience === "staff")
      .slice()
      .sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")))
      .slice(0, BOARD_MAX);
  }

  function boardTeamTag(author) {
    const member = (state.staff || []).find((s) => s.name === author);
    if (!member) return author === "Coach" ? "Head coach" : "";
    const ids = (member.team_ids || []).filter((id) => teamById(id));
    if (ids.length === 1) return teamShort(ids[0]);
    return shell.teams.length > 1 ? "All teams" : "";
  }

  function boardWhen(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    const today = todayDate();
    if (d >= today) return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    if (d >= addDays(today, -1)) return "Yesterday";
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }

  function markBoardSeen() {
    writeStored(BOARD_SEEN_KEY, new Date().toISOString());
  }

  async function postToBoard() {
    const text = board.draft.trim();
    if (!text || board.posting) return;
    board.posting = true;
    board.error = "";
    try {
      await request("/api/messages", { method: "POST", body: JSON.stringify({ audience: "staff", body: text }) });
      board.draft = "";
      await loadMessages();
    } catch (error) {
      board.error = error.message;
    }
    board.posting = false;
    if (shell.view === "home") renderHome();
  }

  function messageBoard() {
    const seen = readStored(BOARD_SEEN_KEY, "");
    const me = boardAuthorMe();
    const posts = boardPosts();
    const list = posts.length
      ? el(
          "ul",
          { className: "board-list" },
          posts.map((m) => {
            const author = m.created_by || "Coach";
            const tag = boardTeamTag(author);
            const unread = author !== me && (!seen || String(m.created_at || "") > seen);
            return el(
              "li",
              {},
              el(
                "button",
                {
                  type: "button",
                  className: "board-post" + (unread ? " unread" : ""),
                  onClick: () => {
                    markBoardSeen();
                    go("messages");
                  },
                },
                el("span", { className: "board-ico", "aria-hidden": "true" }, shellIcon("users")),
                el(
                  "span",
                  { className: "board-main" },
                  el(
                    "span",
                    { className: "board-line" },
                    el("strong", { className: "board-author" }, author === me ? `${author} (you)` : author),
                    tag ? el("span", { className: "board-tag" }, tag) : null,
                    el("span", { className: "board-time" }, boardWhen(m.created_at)),
                    unread ? el("span", { className: "board-dot", title: "New" }, el("span", { className: "sr-only" }, "New")) : null,
                  ),
                  el("span", { className: "board-text" }, m.body || ""),
                ),
              ),
            );
          }),
        )
      : el("p", { className: "empty board-empty" }, canContent() ? "No posts yet. Start the conversation below." : "No posts from the coaches yet.");

    let compose = null;
    if (canContent()) {
      const input = el("input", {
        type: "text",
        className: "board-input",
        maxlength: "2000",
        placeholder: "Post to the board",
        "aria-label": "Post to the board",
        value: board.draft,
        onInput: (e) => (board.draft = e.target.value),
        onKeydown: (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            postToBoard();
          }
        },
      });
      compose = el(
        "div",
        { className: "board-compose" },
        input,
        el("button", { type: "button", className: "btn btn-primary btn-brand board-send", disabled: board.posting, onClick: postToBoard }, board.posting ? "Posting…" : "Post"),
      );
    }

    return el(
      "section",
      { className: "card board-card" },
      el(
        "div",
        { className: "card-head" },
        el("div", {}, el("h2", {}, "Message board"), el("p", { className: "meta" }, "Latest from the coaches")),
        el("button", { type: "button", className: "link-btn", onClick: () => { markBoardSeen(); go("messages"); } }, "Open messages", shellIcon("chevR", "ico ico-sm")),
      ),
      list,
      board.error ? el("p", { className: "form-error", role: "alert" }, board.error) : null,
      compose,
    );
  }

  function renderHome() {
    const week = homeWeek();
    const weekCount = week.reduce((sum, d) => sum + d.list.length, 0);
    const next = shell.eventsLoaded ? nextEvent() : null;
    const player = isPlayerView();
    const players = teamPlayers();

    const actions = [];
    if (!player) {
      actions.push(
        el("button", { type: "button", className: "btn", onClick: () => go("dev") }, shellIcon("star"), "Rate a player"),
      );
      if (canContent()) {
        actions.push(
          el("button", { type: "button", className: "btn btn-primary btn-brand", onClick: () => openEventModal(null) }, shellIcon("plus"), "Add event"),
        );
      }
    }

    let kpis;
    if (player) {
      const metrics = state.detail ? computeMetrics(state.detail) : null;
      const change = state.detail ? Number(state.detail.week_change) : NaN;
      const changeView = Number.isFinite(change) ? weekChangeView(change) : null;
      kpis = [
        {
          label: "My overall",
          value: metrics && metrics.rated ? String(metrics.overall) : "—",
          unit: metrics && metrics.rated ? "%" : "",
          accent: "cyan",
          foot: changeView && changeView.text ? `${changeView.text} since last week` : "No change since last week",
          footCls: changeView ? changeView.cls : "",
        },
        {
          label: "My top skill",
          value: metrics && metrics.top ? metrics.top.name : "—",
          accent: "green",
          foot: metrics && metrics.top ? `${roundHalf(metrics.top.value)} / 5` : "Not rated yet",
        },
        { label: "This week", value: String(weekCount), unit: weekCount === 1 ? "event" : "events", accent: "orange", foot: next ? `Next: ${next.ev.title}` : "Nothing scheduled" },
        { label: "Messages", value: String(unreadCount(state.messages)), unit: "unread", accent: "purple", foot: `${plural(unreadCount(state.alarms), "reminder")} unread` },
      ];
    } else {
      const changes = players.map((p) => Number(p.week_change)).filter((v) => Number.isFinite(v));
      const ups = changes.filter((v) => v >= 0.05);
      const downs = changes.filter((v) => v <= -0.05);
      const avg = (list) => (list.reduce((a, b) => a + b, 0) / list.length).toFixed(1);
      const sports = new Set(shell.teams.filter((t) => teamSelected(t.id)).map((t) => t.sport));
      const teamCount = shell.teams.filter((t) => teamSelected(t.id)).length;
      const noLogin = players.filter((p) => !p.has_login).length;
      kpis = [
        { label: "Players", value: String(players.length), accent: "cyan", foot: `${plural(teamCount, "team")} · ${plural(sports.size, "sport")}` },
        { label: "Improved this week", value: String(ups.length), accent: "green", foot: ups.length ? `\u25B2 avg +${avg(ups)}` : "No rating gains yet", footCls: ups.length ? "up" : "" },
        { label: "Dropped this week", value: String(downs.length), accent: "red", foot: downs.length ? `\u25BC avg ${avg(downs)}` : "No drops", footCls: downs.length ? "down" : "" },
        { label: "This week", value: String(weekCount), unit: weekCount === 1 ? "event" : "events", accent: "orange", foot: next ? `Next: ${next.ev.title}` : "Nothing scheduled" },
        canAdmin()
          ? { label: "No login yet", value: String(noLogin), unit: noLogin === 1 ? "player" : "players", accent: "purple", foot: noLogin ? "Set up in Roster & Logins" : "Everyone can sign in" }
          : { label: "Staff", value: String((state.staff || []).length), accent: "purple", foot: "Coaches and helpers" },
      ];
    }

    const agenda = el(
      "section",
      { className: "card agenda-card" },
      el(
        "div",
        { className: "card-head" },
        el(
          "div",
          {},
          el("h2", {}, "Coming up"),
          el("p", { className: "meta" }, player ? "Your team's next 7 days" : shell.teamSel.size ? "Selected teams · next 7 days" : "All teams · next 7 days"),
        ),
        el("button", { type: "button", className: "link-btn", onClick: () => go("schedule") }, "Open calendar", shellIcon("chevR", "ico ico-sm")),
      ),
      shell.eventsLoaded ? weekStrip(week, !player) : el("p", { className: "empty" }, "Loading schedule…"),
    );

    const progress = player ? myProgressCard() : null;

    const modules = player ? playerModules(weekCount) : coachModules(weekCount, players);
    const grid = el(
      "section",
      { className: "modules-wrap" },
      el("h2", { className: "section-title" }, player ? "My tools" : "Manage"),
      el(
        "div",
        { className: "modules" },
        modules.map((m) =>
          el(
            "button",
            { type: "button", className: "module", onClick: m.action },
            el("span", { className: "module-ico" }, shellIcon(m.icon)),
            el(
              "span",
              { className: "module-text" },
              el("span", { className: "module-title" }, m.title),
              el("span", { className: "module-desc" }, m.desc),
              m.live ? el("span", { className: "module-live" }, m.live) : null,
            ),
          ),
        ),
      ),
    );

    fill(homeView, pageTop(greeting(), actions), el("div", { className: "kpis" }, kpis.map(kpiCard)), el("div", { className: "home-row" + (player ? "" : " has-board") }, agenda, player ? progress : messageBoard()), grid);
  }

  // Every rated skill as a tile: rating bar, recent trend and the change since
  // the previous rating. Skills that moved come first, biggest moves leading.
  function myProgressCard() {
    const rated = state.detail ? (state.detail.progress || []).filter((item) => item.current) : [];
    const rows = progressRows(rated).sort((a, b) => Math.abs(b.change || 0) - Math.abs(a.change || 0) || b.current - a.current);
    const ups = rows.filter((row) => row.status === "up").length;
    const downs = rows.filter((row) => row.status === "down").length;
    const tally = [ups ? `\u25B2 ${ups} up` : "", downs ? `\u25BC ${downs} down` : ""].filter(Boolean).join(" · ");
    return el(
      "section",
      { className: "card movers-card" },
      el(
        "div",
        { className: "card-head" },
        el("div", {}, el("h2", {}, "My progress"), el("p", { className: "meta" }, rows.length ? `${plural(rows.length, "rated skill")} · change since the previous rating` : "Change since the previous rating")),
        el("button", { type: "button", className: "link-btn", onClick: () => go("dev") }, "Open My Development", shellIcon("chevR", "ico ico-sm")),
      ),
      tally ? el("p", { className: "mover-tally" }, tally) : null,
      rows.length ? el("ul", { className: "movers" }, rows.map(moverTile)) : el("p", { className: "empty" }, "No ratings yet. Your coach's ratings will show here."),
    );
  }

  function moverTile(row) {
    const chg =
      row.status === "up" || row.status === "down"
        ? el("span", { className: `mover-chg ${row.status}` }, `${row.status === "up" ? "\u25B2" : "\u25BC"} ${Math.abs(row.change)}`)
        : el("span", { className: "mover-chg flat" }, row.status === "new" ? "New" : "Steady");
    const pct = Math.max(0, Math.min(100, (row.current / 5) * 100));
    return el(
      "li",
      { className: "mover" },
      el("span", { className: "mover-top" }, el("span", { className: "mover-name" }, row.name), chg),
      el(
        "span",
        { className: "mover-mid" },
        el("span", { className: "mover-val" }, `${row.current}`, el("small", {}, " / 5")),
        moverSpark(row.history),
      ),
      svgEl(
        "svg",
        { class: "mover-bar", viewBox: "0 0 100 4", preserveAspectRatio: "none", "aria-hidden": "true" },
        svgEl("rect", { class: "mover-bar-bg", x: 0, y: 0, width: 100, height: 4, rx: 2 }),
        svgEl("rect", { class: `mover-bar-fill ${row.status}`, x: 0, y: 0, width: pct, height: 4, rx: 2 }),
      ),
    );
  }

  function moverSpark(history) {
    const points = (history || []).slice(-8).map((entry) => entry.score);
    if (points.length < 2) return null;
    const step = 60 / (points.length - 1);
    const coords = points.map((score, i) => `${(i * step).toFixed(1)},${(18 - (score / 5) * 16).toFixed(1)}`).join(" ");
    return svgEl("svg", { class: "mover-spark", viewBox: "0 0 60 20", "aria-hidden": "true" }, svgEl("polyline", { points: coords }));
  }

  function coachModules(weekCount, players) {
    const improved = players.filter((p) => Number(p.week_change) >= 0.05).length;
    const noLogin = players.filter((p) => !p.has_login).length;
    const list = [
      { icon: "calendar", title: "Schedule", desc: "Practices, games, tournaments, training and scrimmages across every team.", live: `${plural(weekCount, "event")} this week`, action: () => go("schedule") },
      { icon: "trend", title: "Player Development", desc: "Skill ratings, performance profiles and progress tables.", live: improved ? `${improved} improved this week` : "", action: () => go("dev") },
      { icon: "chart", title: "Reports", desc: "Program overview, attendance, skills, stats leaders, forms and fundraising, plus progress reports for families.", live: `${REPORTS.length} reports`, action: () => go("reports") },
      { icon: "clipboard", title: "Drills & Practice Plans", desc: "A team drill library, practice plans, workouts and multi-week programs to send to players.", live: progs.items.length ? plural(progs.items.length, "program") : "", action: () => go("drills") },
      { icon: "book", title: "Resources", desc: "Rule books, league documents, waivers, training videos and links to send to players.", live: libraries.resources.items.some((r) => r.flagged) ? `${libraries.resources.items.filter((r) => r.flagged).length} flagged for review` : "", action: () => go("resources") },
    ];
    if (canAdmin()) {
      list.push(
        { icon: "users", title: "Roster & Logins", desc: "Add, import and edit players; manage player logins.", live: noLogin ? `${plural(noLogin, "player")} without a login` : "", action: () => openRoster("players") },
        { icon: "shield", title: "Team & Staff", desc: "Teams and sports, seasons, coaches and staff access levels.", live: `${plural(shell.teams.length, "team")} · ${plural((state.staff || []).length, "staff member")}`, action: () => openTeams("team") },
      );
    }
    list.push(
      { icon: "mail", title: "Messages & Alarms", desc: "Message the team, staff or one player; send reminders.", live: "", action: openMessageModal },
      { icon: "help", title: "Help", desc: "How the pages fit together, and where your data is saved.", live: "", action: () => go("help") },
    );
    return list;
  }

  function playerModules(weekCount) {
    const metrics = state.detail ? computeMetrics(state.detail) : null;
    return [
      { icon: "calendar", title: "Schedule", desc: "Practices, games, tournaments, training and scrimmages for your team.", live: `${plural(weekCount, "event")} this week`, action: () => go("schedule") },
      { icon: "trend", title: "My Development", desc: "Skill ratings, performance profile, progress history and coach notes.", live: metrics && metrics.rated ? `Overall ${metrics.overall}%` : "", action: () => go("dev") },
      { icon: "clipboard", title: "Drills & Plans", desc: "Drills, workouts and programs from your coaches.", live: unseenResources("drills") ? `${unseenResources("drills")} new` : "", action: () => go("drills") },
      { icon: "book", title: "Resources", desc: "Rule books, forms and training videos from your coaches.", live: unseenResources() ? `${unseenResources()} new` : "", action: () => go("resources") },
      { icon: "mail", title: "Messages", desc: "Messages from your coaches.", live: unreadCount(state.messages) ? `${unreadCount(state.messages)} unread` : "", action: openMessageModal },
      { icon: "help", title: "Help", desc: "How to read your ratings and use the app.", live: "", action: () => go("help") },
    ];
  }

  // ----- Schedule -----
  function renderSchedule() {
    const today = todayDate();
    if (!shell.month) shell.month = new Date(today.getFullYear(), today.getMonth(), 1);
    const first = shell.month;
    const last = new Date(first.getFullYear(), first.getMonth() + 1, 0);
    const shift = (n) => {
      shell.month = new Date(first.getFullYear(), first.getMonth() + n, 1);
      renderSchedule();
      loadEvents().catch((error) => showError(error.message));
    };
    const actions = canContent()
      ? [el("button", { type: "button", className: "btn btn-primary btn-brand", onClick: () => openEventModal(null) }, shellIcon("plus"), "Add event")]
      : [];
    const linkedTeams = canAdmin() ? shell.teams.filter((t) => t.gc_calendar_url && !t.archived && teamSelected(t.id)) : [];
    if (linkedTeams.length) {
      actions.unshift(
        el(
          "button",
          {
            type: "button",
            className: "btn",
            title: "Pull the latest games from GameChanger",
            onClick: async (e) => {
              const button = e.currentTarget;
              button.disabled = true;
              button.textContent = "Syncing…";
              const problems = [];
              let changes = 0;
              for (const team of linkedTeams) {
                try {
                  const r = await request(`/api/teams/${encodeURIComponent(team.id)}/calendar/sync`, { method: "POST", body: "{}" });
                  changes += r.added + r.updated + r.cancelled;
                } catch (error) {
                  problems.push(`${team.name}: ${error.message}`);
                }
              }
              shell.gcSyncNote = problems.length
                ? ""
                : changes
                  ? `Synced with GameChanger: ${plural(changes, "change")}.`
                  : "Up to date with GameChanger.";
              await loadTeams();
              await loadEvents();
              if (problems.length) showError(problems.join(" "));
            },
          },
          "Sync GameChanger",
        ),
      );
    }

    const toolbar = el(
      "div",
      { className: "cal-toolbar" },
      el(
        "div",
        { className: "cal-nav" },
        el("button", { type: "button", className: "icon-btn", "aria-label": "Previous month", onClick: () => shift(-1) }, shellIcon("chevL")),
        el("h2", { className: "cal-month" }, first.toLocaleDateString(undefined, { month: "long", year: "numeric" })),
        el("button", { type: "button", className: "icon-btn", "aria-label": "Next month", onClick: () => shift(1) }, shellIcon("chevR")),
        el(
          "button",
          {
            type: "button",
            className: "btn btn-sm",
            onClick: () => {
              const now = todayDate();
              shift((now.getFullYear() - first.getFullYear()) * 12 + now.getMonth() - first.getMonth());
            },
          },
          "Today",
        ),
      ),
      el(
        "div",
        { className: "seg", role: "group", "aria-label": "Calendar view" },
        ["month", "list"].map((mode) =>
          el(
            "button",
            {
              type: "button",
              className: "seg-btn" + (shell.calMode === mode ? " on" : ""),
              "aria-pressed": String(shell.calMode === mode),
              onClick: () => {
                shell.calMode = mode;
                writeStored("idev.calMode", mode);
                renderSchedule();
              },
            },
            shellIcon(mode === "month" ? "grid" : "list", "ico ico-sm"),
            mode === "month" ? "Month" : "List",
          ),
        ),
      ),
    );

    const range = { from: ymd(first), to: ymd(last) };
    const monthEvents = visibleEvents().filter((ev) => (ev.end_date || ev.date) >= range.from && ev.date <= range.to);
    const shownTeams = shell.teams.filter((t) => teamSelected(t.id));
    const summary = el(
      "p",
      { className: "meta cal-summary" },
      `Showing ${plural(monthEvents.length, "event")}` +
        (isPlayerView() || shell.teams.length < 2
          ? shell.teams[0] ? ` for ${shell.teams[0].name}` : ""
          : ` across ${shownTeams.length} of ${plural(shell.teams.length, "team")}`),
      linkedTeams.length && shell.gcSyncNote ? el("span", { className: "gc-sync-note" }, ` · ${shell.gcSyncNote}`) : null,
    );

    let body;
    if (shell.calMode === "month") {
      const startGrid = addDays(first, -first.getDay());
      const cells = [];
      for (let i = 0; i < 42; i += 1) {
        const day = addDays(startGrid, i);
        if (i >= 35 && day.getMonth() !== first.getMonth()) break;
        const list = eventsOn(day);
        const shown = list.slice(0, 3);
        const canAdd = canContent();
        cells.push(
          el(
            "div",
            {
              className:
                "cal-cell" +
                (day.getMonth() !== first.getMonth() ? " out" : "") +
                (day.getTime() === today.getTime() ? " today" : "") +
                (canAdd ? " can-add" : ""),
              title: canAdd ? `Add an event on ${fmtDay(day)}` : undefined,
              onClick: canAdd
                ? (e) => {
                    if (e.target.closest(".cal-ev")) return;
                    openEventModal(null, ymd(day));
                  }
                : undefined,
            },
            el("span", { className: "cal-date" }, String(day.getDate())),
            shown.map((ev) =>
              el(
                "button",
                {
                  type: "button",
                  className: `cal-ev t-${ev.type}` + (ev.cancelled ? " cancelled" : ""),
                  title: `${ev.cancelled ? "Cancelled: " : ""}${ev.title} · ${teamShort(ev.team_id)}`,
                  onClick: (e) => openEventPop(ev, e.currentTarget),
                },
                el("span", { className: "cal-ev-time" }, ev.all_day ? "All day" : fmtTimeShort(ev.start_time)),
                el("span", { className: "cal-ev-title" }, ev.title),
              ),
            ),
            list.length > shown.length
              ? el(
                  "button",
                  {
                    type: "button",
                    className: "cal-more link-btn",
                    onClick: () => {
                      shell.calMode = "list";
                      renderSchedule();
                    },
                  },
                  `+${list.length - shown.length} more`,
                )
              : null,
          ),
        );
      }
      body = el(
        "div",
        { className: "cal" },
        el("div", { className: "cal-head" }, ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => el("span", {}, d))),
        el("div", { className: "cal-grid" }, cells),
      );
    } else {
      const days = [];
      for (let d = new Date(first); d <= last; d = addDays(d, 1)) {
        const list = eventsOn(d);
        if (list.length) days.push({ day: d, list });
      }
      body = days.length ? agendaList(days, true) : el("p", { className: "empty" }, "No events match these filters this month.");
    }

    fill(
      scheduleView,
      pageTop("Schedule", actions),
      el(
        "section",
        { className: "card cal-card" },
        toolbar,
        el("div", { className: "filters" }, el("div", { className: "filter-row" }, typeChips(renderSchedule, range), teamChips(renderSchedule))),
        summary,
        body,
        isPlayerView() ? el("p", { className: "privacy-note" }, "You only see events for your own team.") : null,
      ),
    );
  }

  // ----- Event popover -----
  let popEvent = null;

  function closeEventPop() {
    popEvent = null;
    if (eventPop) eventPop.classList.add("hidden");
  }

  function openEventPop(ev, anchor) {
    popEvent = ev;
    const team = teamById(ev.team_id);
    const span = eventSpanDays(ev);
    const start = parseYmd(ev.date);
    const dateLine = span > 1 ? `${fmtDay(start)} – ${fmtDay(parseYmd(ev.end_date))}` : fmtDay(start);
    const actions = [];
    const planBtn = ev.plan_id
      ? el("button", { type: "button", className: "btn" + (isPlayerView() ? "" : " btn-primary"), onClick: () => { closeEventPop(); openPlan(ev.plan_id); } }, shellIcon("clipboard", "ico ico-sm"), "Practice plan")
      : canContent() && ["practice", "training"].includes(ev.type) && !ev.cancelled
        ? el("button", { type: "button", className: "btn btn-primary", onClick: () => startPlanFor(ev) }, shellIcon("clipboard", "ico ico-sm"), "Plan this practice")
        : null;
    if (planBtn && !isPlayerView()) actions.push(planBtn);
    if (isPlayerView()) {
      if (planBtn) actions.push(planBtn);
      const answer = (status) =>
        el(
          "button",
          {
            type: "button",
            className: "btn rsvp-btn" + (status === "yes" ? " btn-primary" : " no") + (ev.my_rsvp === status ? " on" : ""),
            "aria-pressed": String(ev.my_rsvp === status),
            onClick: () => sendRsvp(ev, ev.my_rsvp === status ? "" : status, anchor),
          },
          status === "yes" ? "I'll be there" : "Can't make it",
        );
      actions.push(answer("yes"), answer("no"));
    } else if (canContent()) {
      const synced = ev.source === "gamechanger";
      if (!synced) {
        actions.push(el("button", { type: "button", className: "btn" + (planBtn ? "" : " btn-primary"), onClick: () => openEventModal(ev) }, "Edit"));
      }
      if (!synced || ev.cancelled) {
        actions.push(el("button", { type: "button", className: "btn btn-danger", onClick: () => removeEvent(ev) }, "Delete"));
      }
    }
    fill(
      eventPop,
      el(
        "div",
        { className: "pop-head" },
        el(
          "span",
          { className: "pop-pills" },
          el("span", { className: `type-pill t-${ev.type}` }, typeLabel(ev.type)),
          ev.cancelled ? el("span", { className: "type-pill cancelled-pill" }, "Cancelled") : null,
        ),
        el("button", { type: "button", className: "icon-btn", "aria-label": "Close", onClick: closeEventPop }, shellIcon("x")),
      ),
      el("h3", { id: "event-pop-title", className: "pop-title" + (ev.cancelled ? " cancelled" : "") }, ev.title),
      el("p", { className: "pop-line" }, shellIcon("calendar", "ico ico-sm"), dateLine),
      el("p", { className: "pop-line" }, shellIcon("clock", "ico ico-sm"), eventTimeLabel(ev)),
      ev.location ? el("p", { className: "pop-line" }, shellIcon("pin", "ico ico-sm"), ev.location) : null,
      team ? el("p", { className: "pop-line" }, shellIcon("users", "ico ico-sm"), `${team.name} · ${team.sport}`) : null,
      ev.notes ? el("p", { className: "pop-note" }, ev.notes) : null,
      ev.source === "gamechanger" && !isPlayerView()
        ? el(
            "p",
            { className: "meta pop-source" },
            ev.cancelled
              ? "Removed or cancelled in GameChanger."
              : "From GameChanger. Change it there and it updates here.",
          )
        : null,
      ev.rsvp
        ? el(
            "p",
            { className: "pop-att" },
            `${ev.rsvp.yes} going · ${ev.rsvp.no} can't make it · ${ev.rsvp.roster - ev.rsvp.yes - ev.rsvp.no} no answer`,
          )
        : null,
      isPlayerView() && ev.my_rsvp ? el("p", { className: "meta" }, ev.my_rsvp === "yes" ? "You said you'll be there." : "You said you can't make it.") : null,
      actions.length ? el("div", { className: "pop-actions" }, actions) : null,
    );
    eventPop.classList.remove("hidden");
    const box = anchor.getBoundingClientRect();
    const pw = eventPop.offsetWidth;
    const ph = eventPop.offsetHeight;
    let left = box.left;
    let top = box.bottom + 6;
    if (left + pw > window.innerWidth - 8) left = window.innerWidth - pw - 8;
    if (top + ph > window.innerHeight - 8) top = Math.max(8, box.top - ph - 6);
    eventPop.style.left = `${Math.max(8, left)}px`;
    eventPop.style.top = `${top}px`;
    const focusTarget = eventPop.querySelector(".pop-actions .btn") || eventPop.querySelector(".icon-btn");
    if (focusTarget) focusTarget.focus();
  }

  async function sendRsvp(ev, status, anchor) {
    try {
      await request(`/api/events/${encodeURIComponent(ev.id)}/rsvp`, {
        method: "POST",
        body: JSON.stringify({ status }),
      });
      await loadEvents();
      const fresh = shell.events.find((item) => item.id === ev.id);
      if (fresh && anchor && anchor.isConnected) openEventPop(fresh, anchor);
      else closeEventPop();
    } catch (error) {
      showError(error.message);
    }
  }

  async function removeEvent(ev) {
    if (!window.confirm(`Delete "${ev.title}" from the schedule?`)) return;
    try {
      await request(`/api/events/${encodeURIComponent(ev.id)}`, { method: "DELETE" });
      closeEventPop();
      hideDialog(eventModal);
      await loadEvents();
    } catch (error) {
      showError(error.message);
    }
  }

  document.addEventListener("pointerdown", (e) => {
    if (eventPop && !eventPop.classList.contains("hidden") && !eventPop.contains(e.target) && !e.target.closest(".cal-ev, .ev-row, .next-card .btn")) {
      closeEventPop();
    }
    if (teamMenu && !teamMenu.contains(e.target) && !teamSwitchBtn.contains(e.target)) {
      closeTeamMenu();
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeEventPop();
      closeTeamMenu();
      closeDrawer();
    }
  });
  window.addEventListener("resize", closeEventPop);

  // ----- Event dialog -----
  function syncAllDay() {
    eventTimes.classList.toggle("hidden", eventAllDay.checked);
    eventForm.elements.start_time.required = !eventAllDay.checked;
  }

  function editableTeams() {
    return shell.teams;
  }

  function openEventModal(ev, date, type) {
    closeEventPop();
    eventForm.reset();
    shell.editingEventId = ev ? ev.id : null;
    document.getElementById("event-modal-title").textContent = ev ? "Edit event" : "Add event";
    fill(eventTeamSelect, editableTeams().map((t) => el("option", { value: t.id }, `${t.name} (${t.sport})`)));
    eventTeamSelect.closest("label").classList.toggle("hidden", editableTeams().length < 2);
    const f = eventForm.elements;
    if (ev) {
      f.team_id.value = ev.team_id;
      f.type.value = ev.type;
      f.title.value = ev.title;
      f.date.value = ev.date;
      f.end_date.value = ev.end_date && ev.end_date !== ev.date ? ev.end_date : "";
      f.all_day.checked = Boolean(ev.all_day);
      f.start_time.value = ev.start_time || "";
      f.end_time.value = ev.end_time || "";
      f.location.value = ev.location || "";
      f.notes.value = ev.notes || "";
    } else {
      const picked = shell.teams.filter((t) => shell.teamSel.has(t.id));
      if (picked.length === 1) f.team_id.value = picked[0].id;
      const onlyType = shell.types.size === 1 ? [...shell.types][0] : "practice";
      f.type.value = type || onlyType;
      f.date.value = date || ymd(todayDate());
      f.start_time.value = "18:00";
      f.end_time.value = "20:00";
    }
    deleteEventBtn.classList.toggle("hidden", !ev);
    syncAllDay();
    showDialog(eventModal);
    f.title.focus();
  }

  if (eventAllDay) eventAllDay.addEventListener("change", syncAllDay);
  document.getElementById("cancel-event").addEventListener("click", () => hideDialog(eventModal));
  eventModal.addEventListener("click", (event) => {
    if (event.target === eventModal) hideDialog(eventModal);
  });
  deleteEventBtn.addEventListener("click", () => {
    const ev = shell.events.find((item) => item.id === shell.editingEventId);
    if (ev) removeEvent(ev);
  });
  eventForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const f = eventForm.elements;
    const body = {
      team_id: f.team_id.value,
      type: f.type.value,
      title: f.title.value,
      date: f.date.value,
      end_date: f.end_date.value || f.date.value,
      all_day: f.all_day.checked,
      start_time: f.all_day.checked ? "" : f.start_time.value,
      end_time: f.all_day.checked ? "" : f.end_time.value,
      location: f.location.value,
      notes: f.notes.value,
    };
    try {
      if (shell.editingEventId) {
        await request(`/api/events/${encodeURIComponent(shell.editingEventId)}`, { method: "PUT", body: JSON.stringify(body) });
      } else {
        await request("/api/events", { method: "POST", body: JSON.stringify(body) });
      }
      hideDialog(eventModal);
      const day = parseYmd(body.date);
      if (shell.view === "schedule") shell.month = new Date(day.getFullYear(), day.getMonth(), 1);
      await loadEvents();
    } catch (error) {
      showError(error.message);
    }
  });

  // ----- Reports / Drills / Help -----
  // ----- club branding -----
  const BRAND_DEFAULT = {
    club_name: "Alpha",
    primary: "#f7931e",
    secondary: "#34d399",
    accent: "#fdcb0e",
    mode: "dark",
    logo_version: "",
    icon_version: "",
  };
  const BRAND_COLOR_FIELDS = [
    ["primary", "Primary", "Buttons, links, the selected menu item and charts."],
    ["secondary", "Secondary", "Second chart color, progress and success highlights."],
    ["accent", "Accent", "Sport and season in the header, menu marker and badges."],
  ];
  const BRAND_PRESETS = [
    { name: "Alpha (default)", primary: "#f7931e", secondary: "#34d399", accent: "#fdcb0e" },
    { name: "Classic cyan", primary: "#22d3ee", secondary: "#34d399", accent: "#fb923c" },
    { name: "Navy & Gold", primary: "#3b82f6", secondary: "#93c5fd", accent: "#f6c552" },
    { name: "Crimson", primary: "#f5566c", secondary: "#94a3b8", accent: "#f6c552" },
    { name: "Forest", primary: "#10b981", secondary: "#b7f24a", accent: "#f6c552" },
    { name: "Royal", primary: "#a78bfa", secondary: "#22d3ee", accent: "#fb923c" },
    { name: "Sunset", primary: "#fb923c", secondary: "#f5566c", accent: "#f6c552" },
  ];
  const BRAND_SURFACE = { dark: "#070709", light: "#f4f6f9" };
  let brand = { ...BRAND_DEFAULT };
  const brandEdit = { draft: null, suggestions: [], picked: "", busy: "", note: "", error: "" };

  function brandLogoUrl() {
    return brand.logo_version ? `/api/branding/logo?v=${encodeURIComponent(brand.logo_version)}` : "/static/logo.png";
  }

  function brandIconUrl() {
    return brand.icon_version ? `/api/branding/icon?v=${encodeURIComponent(brand.icon_version)}` : "";
  }

  function applyBranding(view) {
    if (view) brand = { ...BRAND_DEFAULT, ...view };
    const root = document.documentElement;
    const mode = brand.mode === "light" ? "light" : "dark";
    // Colors also color text and icons, so a shade that would be unreadable
    // on this background is nudged until it reads.
    const shown = (hex) => (contrastRatio(hex, BRAND_SURFACE[mode]) < 3 ? readableShade(hex, mode) : hex);
    const primary = shown(brand.primary);
    const secondary = shown(brand.secondary);
    const accent = shown(brand.accent);
    root.style.setProperty("--brand-primary", primary);
    root.style.setProperty("--brand-secondary", secondary);
    root.style.setProperty("--brand-accent", accent);
    root.style.setProperty("--cyan", primary);
    root.style.setProperty("--green", secondary);
    root.style.setProperty("--orange", accent);
    root.style.setProperty("--on-primary", luminance(primary) > 0.4 ? "#04121a" : "#ffffff");
    root.style.setProperty("--on-accent", luminance(accent) > 0.4 ? "#2a1405" : "#ffffff");
    root.dataset.mode = mode;
    // Printed reports are on white paper. Until a club picks its own colors
    // the report designs keep their original Alpha palette.
    const paper = {
      "--paper-dark": mixHex(brand.primary, "#0b1220", 0.72),
      "--paper-primary": readableShade(brand.primary, "light"),
      "--paper-accent": brand.accent,
      "--paper-accent-ink": readableShade(brand.accent, "light"),
      "--paper-accent-soft": mixHex(brand.accent, "#ffffff", 0.9),
      "--paper-accent-line": mixHex(brand.accent, "#ffffff", 0.65),
      "--paper-third": brand.secondary,
      "--paper-on-third": luminance(brand.secondary) > 0.4 ? "#111111" : "#ffffff",
    };
    Object.entries(paper).forEach(([name, value]) => {
      if (brandColorsCustom()) root.style.setProperty(name, value);
      else root.style.removeProperty(name);
    });
    document.title = `${brand.club_name} · player development`;
    const custom = Boolean(brand.logo_version);
    document.querySelectorAll("img.logo, img.side-logo").forEach((img) => {
      if (img.getAttribute("src") !== brandLogoUrl()) img.src = brandLogoUrl();
      img.alt = `${brand.club_name} logo`;
      img.classList.toggle("brand-custom", custom);
    });
    // The sign-in screen has its own glow-ready Alpha logo; a club logo replaces it.
    const lpLogo = document.getElementById("lp-logo");
    if (lpLogo) {
      const src = custom ? brandLogoUrl() : "/static/login-logo.png";
      if (lpLogo.getAttribute("src") !== src) lpLogo.src = src;
      lpLogo.alt = brand.club_name;
      lpLogo.classList.toggle("brand-custom", custom);
    }
    const lpNew = document.getElementById("lp-new");
    if (lpNew) lpNew.textContent = `New to ${brand.club_name}?`;
    const lpCopy = document.getElementById("lp-copy");
    if (lpCopy) lpCopy.textContent = `\u00A9 ${new Date().getFullYear()} ${brand.club_name}`;
    // The watermark is the Alpha bolt; a club with its own logo doesn't get it.
    const watermark = document.getElementById("watermark");
    if (watermark) watermark.classList.toggle("hidden", custom);
    const icon = document.getElementById("side-icon");
    if (icon) {
      icon.src = brandIconUrl() || brandLogoUrl();
      icon.alt = brand.club_name;
      icon.closest(".side-head").classList.toggle("has-icon", Boolean(brand.icon_version));
    }
    const favicon = document.querySelector('link[rel="icon"]');
    if (favicon) favicon.href = brandIconUrl() || brandLogoUrl();
  }

  async function loadBranding() {
    try {
      applyBranding(await request("/api/branding"));
    } catch (_error) {
      applyBranding();
    }
  }

  function brandColorsCustom() {
    return ["primary", "secondary", "accent"].some((key) => brand[key] !== BRAND_DEFAULT[key]);
  }

  function mixHex(a, b, t) {
    const x = hexRgb(a);
    const y = hexRgb(b);
    if (!x || !y) return a;
    return rgbHex(x.map((c, i) => c + (y[i] - c) * t));
  }

  function hexRgb(hex) {
    const v = /^#([0-9a-f]{6})$/i.exec(hex || "");
    if (!v) return null;
    const n = parseInt(v[1], 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  function rgbHex(rgb) {
    return `#${rgb.map((c) => Math.max(0, Math.min(255, Math.round(c))).toString(16).padStart(2, "0")).join("")}`;
  }

  function luminance(hex) {
    const rgb = hexRgb(hex) || [0, 0, 0];
    const [r, g, b] = rgb.map((c) => {
      const v = c / 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }

  function contrastRatio(a, b) {
    const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
    return (hi + 0.05) / (lo + 0.05);
  }

  // Step toward black (light background) or white (dark background) until the
  // color reads at 3:1, the minimum for buttons, icons and large text.
  function readableShade(hex, mode) {
    const rgb = hexRgb(hex);
    if (!rgb) return hex;
    const target = mode === "light" ? [0, 0, 0] : [255, 255, 255];
    for (let t = 0.05; t <= 1; t += 0.05) {
      const next = rgbHex(rgb.map((c, i) => c + (target[i] - c) * t));
      if (contrastRatio(next, BRAND_SURFACE[mode]) >= 3) return next;
    }
    return rgbHex(target);
  }

  // The most common distinct, colorful pixels of the uploaded logo.
  function logoColors(src) {
    return new Promise((resolve) => {
      const img = new Image();
      img.addEventListener("load", () => {
        const size = 64;
        const scale = Math.min(1, size / Math.max(img.naturalWidth, img.naturalHeight));
        const w = Math.max(1, Math.round(img.naturalWidth * scale));
        const h = Math.max(1, Math.round(img.naturalHeight * scale));
        const canvas = document.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(img, 0, 0, w, h);
        let pixels;
        try {
          pixels = ctx.getImageData(0, 0, w, h).data;
        } catch (_error) {
          resolve([]);
          return;
        }
        const buckets = new Map();
        for (let i = 0; i < pixels.length; i += 4) {
          if (pixels[i + 3] < 200) continue;
          const [r, g, b] = [pixels[i], pixels[i + 1], pixels[i + 2]];
          const max = Math.max(r, g, b);
          const min = Math.min(r, g, b);
          if (max < 40 || max - min < 40) continue;
          const key = ((r >> 4) << 8) | ((g >> 4) << 4) | (b >> 4);
          const entry = buckets.get(key) || { n: 0, r: 0, g: 0, b: 0 };
          entry.n += 1;
          entry.r += r;
          entry.g += g;
          entry.b += b;
          buckets.set(key, entry);
        }
        const counted = [...buckets.values()].reduce((sum, e) => sum + e.n, 0);
        // Edge pixels blend neighboring colors; a real logo color covers more area.
        const ranked = [...buckets.values()]
          .filter((e) => e.n >= counted * 0.015)
          .sort((a, b) => b.n - a.n)
          .map((e) => [e.r / e.n, e.g / e.n, e.b / e.n]);
        const picked = [];
        ranked.forEach((rgb) => {
          if (picked.length >= 5) return;
          if (picked.every((p) => Math.hypot(p[0] - rgb[0], p[1] - rgb[1], p[2] - rgb[2]) > 70)) picked.push(rgb);
        });
        resolve(picked.map(rgbHex));
      });
      img.addEventListener("error", () => resolve([]));
      img.src = src;
    });
  }

  function brandDraft() {
    if (!brandEdit.draft) {
      brandEdit.draft = {
        club_name: brand.club_name,
        primary: brand.primary,
        secondary: brand.secondary,
        accent: brand.accent,
        mode: brand.mode,
      };
    }
    return brandEdit.draft;
  }

  function brandDirty() {
    const d = brandDraft();
    return ["club_name", "primary", "secondary", "accent", "mode"].some((k) => d[k] !== brand[k]);
  }

  async function refreshLogoSuggestions() {
    brandEdit.suggestions = brand.logo_version ? await logoColors(brandLogoUrl()) : await logoColors("/static/logo.png");
    if (shell.view === "site-admin") renderBranding();
  }

  async function saveBranding() {
    const d = brandDraft();
    brandEdit.busy = "save";
    brandEdit.error = "";
    renderBranding();
    try {
      applyBranding(await request("/api/branding", { method: "PUT", body: JSON.stringify(d) }));
      brandEdit.draft = null;
      brandEdit.note = "Branding saved. Everyone sees it the next time a page loads.";
      renderBrandTeam();
    } catch (error) {
      brandEdit.error = error.message;
    }
    brandEdit.busy = "";
    renderBranding();
  }

  async function uploadBrandImage(kind, file) {
    if (!file) return;
    brandEdit.busy = kind;
    brandEdit.error = "";
    renderBranding();
    try {
      applyBranding(await uploadImageFile(`/api/branding/${kind}`, file));
      brandEdit.note = kind === "logo" ? "Logo updated." : "Icon updated.";
      if (kind === "logo") refreshLogoSuggestions();
    } catch (error) {
      brandEdit.error = error.message;
    }
    brandEdit.busy = "";
    renderBranding();
  }

  async function removeBrandImage(kind) {
    brandEdit.busy = kind;
    try {
      applyBranding(await request(`/api/branding/${kind}`, { method: "DELETE" }));
      brandEdit.note = kind === "logo" ? "Back to the default logo." : "Icon removed. The menu uses the logo again.";
      if (kind === "logo") refreshLogoSuggestions();
    } catch (error) {
      brandEdit.error = error.message;
    }
    brandEdit.busy = "";
    renderBranding();
  }

  async function resetBranding() {
    if (!window.confirm("Put the club name, colors and logos back to the Alpha defaults?")) return;
    brandEdit.busy = "reset";
    try {
      applyBranding(await request("/api/branding", { method: "DELETE" }));
      brandEdit.draft = null;
      brandEdit.note = "Branding reset to the defaults.";
      refreshLogoSuggestions();
      renderBrandTeam();
    } catch (error) {
      brandEdit.error = error.message;
    }
    brandEdit.busy = "";
    renderBranding();
  }

  function brandPreview(d) {
    const name = d.club_name || "Club";
    const logo = (cls) => el("img", { className: cls, src: brandLogoUrl(), alt: "" });
    const root = el(
      "div",
      { className: `bp ${d.mode === "light" ? "bp-light" : ""}` },
      el(
        "div",
        { className: "bp-app" },
        el(
          "div",
          { className: "bp-side" },
          el("div", { className: "bp-side-head" }, logo("bp-logo")),
          ["Home", "Schedule", "Player Development", "Reports", "Messages"].map((n, i) =>
            el("div", { className: `bp-nav${i === 0 ? " on" : ""}` }, n),
          ),
        ),
        el(
          "div",
          { className: "bp-main" },
          el(
            "div",
            { className: "bp-top" },
            el("div", { className: "bp-team" }, `${name.toUpperCase()} · `, el("span", { className: "bp-accent" }, "SOFTBALL")),
            el("div", { className: "bp-sub" }, "Team Roster: 14 · Head Coach: Tom Harrop"),
          ),
          el(
            "div",
            { className: "bp-body" },
            el("div", { className: "bp-eyebrow" }, "MONDAY, NOVEMBER 30"),
            el("div", { className: "bp-h1" }, `Hey ${(state.staffName || "Coach").split(/\s+/)[0]}`),
            el(
              "div",
              { className: "bp-kpis" },
              [
                ["Players", "14", "p"],
                ["Improved", "+6", "s"],
                ["Next game", "Sat", "a"],
              ].map(([l, v, c]) => el("div", { className: `bp-kpi bp-k-${c}` }, el("span", {}, l), el("b", {}, v))),
            ),
            el(
              "div",
              { className: "bp-bars" },
              [
                ["Hitting", 78],
                ["Fielding", 64],
                ["Speed", 52],
              ].map(([l, v]) =>
                el(
                  "div",
                  { className: "bp-bar" },
                  el("span", {}, l),
                  el("i", {}, el("u", { style: `width:${v}%` }), el("s", { style: `width:${Math.max(0, v - 12)}%` })),
                ),
              ),
            ),
            el(
              "div",
              { className: "bp-actions" },
              el("span", { className: "bp-btn" }, "Add player"),
              el("span", { className: "bp-btn-2" }, "Export"),
              el("span", { className: "bp-link" }, "View schedule"),
            ),
          ),
        ),
      ),
      el(
        "div",
        { className: "bp-row" },
        el(
          "div",
          { className: "bp-card bp-report" },
          el("div", { className: "bp-cap" }, "Progress report"),
          el("div", { className: "bp-report-head" }, logo("bp-mini-logo"), el("span", {}, "PROGRESS REPORT")),
          el("div", { className: "bp-report-body" }, el("b", {}, "Avery Lopez · #12"), el("i", {}, el("u", { style: "width:72%" }))),
        ),
        el(
          "div",
          { className: "bp-card bp-email" },
          el("div", { className: "bp-cap" }, "Email to families"),
          el("div", { className: "bp-email-head" }, logo("bp-mini-logo")),
          el("div", { className: "bp-email-body" }, el("b", {}, "Avery's progress report is ready"), el("span", { className: "bp-email-btn" }, "View report")),
          el("div", { className: "bp-email-foot" }, `Sent by ${name}`),
        ),
        el(
          "div",
          { className: "bp-card bp-login" },
          el("div", { className: "bp-cap" }, "Login page"),
          el("div", { className: "bp-login-card" }, logo("bp-mini-logo"), el("i", {}), el("i", {}), el("span", { className: "bp-btn" }, "Sign in")),
        ),
      ),
    );
    root.style.setProperty("--bp-p", d.primary);
    root.style.setProperty("--bp-s", d.secondary);
    root.style.setProperty("--bp-a", d.accent);
    root.style.setProperty("--bp-on-p", luminance(d.primary) > 0.4 ? "#081018" : "#ffffff");
    return root;
  }

  function brandColorField(d, key, label, help) {
    const text = el("input", { type: "text", value: d[key], maxlength: "7", spellcheck: "false", "aria-label": `${label} color code` });
    const picker = el("input", { type: "color", value: d[key], "aria-label": `${label} color` });
    const set = (value) => {
      d[key] = value.toLowerCase();
      brandEdit.note = "";
      renderBranding();
    };
    picker.addEventListener("change", () => set(picker.value));
    picker.addEventListener("input", () => {
      text.value = picker.value;
    });
    text.addEventListener("change", () => {
      const v = text.value.trim().replace(/^([0-9a-f]{6})$/i, "#$1");
      if (hexRgb(v)) set(v);
      else text.value = d[key];
    });
    const ratio = contrastRatio(d[key], BRAND_SURFACE[d.mode]);
    const warn = ratio < 3;
    return el(
      "div",
      { className: "brand-color" },
      el("div", { className: "brand-color-head" }, el("b", {}, label), el("span", { className: "meta" }, help)),
      el("div", { className: "brand-color-inputs" }, picker, text),
      warn
        ? el(
            "p",
            { className: "brand-warn" },
            `Hard to read on a ${d.mode} background (${ratio.toFixed(1)}:1, needs 3:1). `,
            el("button", { type: "button", className: "btn btn-sm", onclick: () => set(readableShade(d[key], d.mode)) }, "Use a readable shade"),
          )
        : null,
    );
  }

  // ----- Site Admin: Support -----
  const SUPPORT_STATUS = { ok: "OK", warn: "Check", bad: "Problem", off: "Not set up" };
  const siteAdmin = {
    tab: "support",
    nextTab: "",
    loadDelivery: false,
    support: null,
    busy: false,
    error: "",
    note: "",
    allActivity: false,
    activitySort: { key: "at", dir: -1 },
    backups: null,
    backupDraft: null,
    backupBusy: "",
    backupError: "",
    backupNote: "",
    restore: null,
    cals: null,
    calBusy: "",
    calError: "",
    calNote: "",
    calForm: null,
    calRemove: "",
    addLocation: null,
    backupLogOpen: false,
    phone: null,
    phoneError: "",
    phoneCopied: "",
  };

  function siteAdminTabs() {
    return el(
      "div",
      { className: "contact-tabs site-admin-tabs", role: "tablist", "aria-label": "Site Admin sections" },
      [["support", "Support"], ["delivery", "Email & texting"], ["calendars", "Calendar sync"], ["backups", "Backups"], ["phone", "Use on your phone"], ["branding", "Branding"]].map(([id, label]) =>
        el(
          "button",
          {
            type: "button",
            role: "tab",
            className: "contact-tab" + (siteAdmin.tab === id ? " on" : ""),
            "aria-selected": String(siteAdmin.tab === id),
            onClick: () => {
              if (siteAdmin.tab === id) return;
              siteAdmin.tab = id;
              if (id === "support") loadSupport();
              if (id === "delivery") loadDeliveryForm();
              if (id === "backups") loadBackups();
              if (id === "calendars") loadCalendars();
              if (id === "phone") loadPhone();
              renderBranding();
            },
          },
          label,
        ),
      ),
    );
  }

  async function loadSupport() {
    siteAdmin.busy = true;
    siteAdmin.note = "";
    renderBranding();
    try {
      siteAdmin.support = await request("/api/support");
      siteAdmin.error = "";
    } catch (err) {
      siteAdmin.error = err.message;
    }
    siteAdmin.busy = false;
    renderBranding();
  }

  function supportWhen(iso) {
    return iso ? new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "";
  }

  function supportDay(iso) {
    return iso ? new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : "—";
  }

  function versionText(s) {
    const app = s.app;
    return [
      `idev ${app.version || "unknown version"}${app.commit ? ` (build ${app.commit})` : ""}`,
      app.updated_at ? `updated ${supportWhen(app.updated_at)}` : "",
      `running since ${supportWhen(app.started_at)}`,
      `Python ${app.python}`,
      `${s.errors_7d} error${s.errors_7d === 1 ? "" : "s"} in the last 7 days`,
    ].filter(Boolean).join(" · ");
  }

  async function copyVersionInfo() {
    try {
      await navigator.clipboard.writeText(versionText(siteAdmin.support));
      siteAdmin.note = "Version info copied.";
    } catch (_err) {
      siteAdmin.note = versionText(siteAdmin.support);
    }
    renderBranding();
  }

  function supportStat(label, value, tone) {
    return el("div", { className: `sup-stat${tone ? ` ${tone}` : ""}` }, el("span", {}, label), el("strong", {}, value));
  }

  function supportTable(headers, rows, empty, cls) {
    if (!rows.length) return el("p", { className: "meta sup-empty" }, empty);
    return el(
      "table",
      { className: "dir-table sup-table" + (cls ? ` ${cls}` : "") },
      el("thead", {}, el("tr", {}, headers.map((h) => el("th", {}, h)))),
      el("tbody", {}, rows),
    );
  }

  const ACTIVITY_RECENT = 20;
  const ACTIVITY_COLUMNS = [
    { key: "at", label: "When" },
    { key: "who", label: "Who" },
    { key: "action", label: "Action" },
  ];

  function activitySortValue(a, key) {
    if (key === "at") return a.at || "";
    if (key === "who") return `${a.who || ""} ${a.role || ""}`.toLowerCase();
    return `${a.action || ""} ${a.subject || ""}`.toLowerCase();
  }

  function renderActivityLog(entries) {
    if (!entries.length) return el("p", { className: "meta sup-empty" }, "Nothing yet. Sign-ins and changes by coaches, staff and families show up here.");
    const sort = siteAdmin.activitySort;
    const shown = (siteAdmin.allActivity ? entries : entries.slice(0, ACTIVITY_RECENT)).slice();
    shown.sort((x, y) => {
      const a = activitySortValue(x, sort.key);
      const b = activitySortValue(y, sort.key);
      if (a !== b) return (a < b ? -1 : 1) * sort.dir;
      return (x.at < y.at ? 1 : x.at > y.at ? -1 : 0);
    });
    const head = el(
      "tr",
      {},
      ACTIVITY_COLUMNS.map((c) => {
        const active = sort.key === c.key;
        return el(
          "th",
          { scope: "col", "aria-sort": active ? (sort.dir > 0 ? "ascending" : "descending") : "none" },
          el(
            "button",
            {
              type: "button",
              className: "th-sort",
              onClick: () => {
                siteAdmin.activitySort = { key: c.key, dir: active ? -sort.dir : c.key === "at" ? -1 : 1 };
                renderBranding();
              },
            },
            c.label,
            el("span", { className: "sort-mark", "aria-hidden": "true" }, active ? (sort.dir > 0 ? "▲" : "▼") : ""),
          ),
        );
      }),
    );
    return el(
      "div",
      { className: "sup-scroll", tabIndex: 0, "aria-label": "Activity log" },
      el(
        "table",
        { className: "dir-table sup-table sup-activity" },
        el("thead", {}, head),
        el(
          "tbody",
          {},
          shown.map((a) =>
            el(
              "tr",
              { className: a.action === "Sign-in failed" ? "sup-failed" : "" },
              el("td", { className: "sup-when" }, supportWhen(a.at)),
              el("td", {}, a.who, a.role && a.role !== "coach" && a.role !== "staff" ? el("span", { className: "meta" }, ` (${a.role})`) : null),
              el("td", { className: "sup-detail" }, a.action, a.subject ? el("span", { className: "meta" }, ` · ${a.subject}`) : null),
            ),
          ),
        ),
      ),
    );
  }

  function renderDeliveryTab() {
    fill(
      pageView,
      pageTop("Site Admin", []),
      el(
        "div",
        { className: "site-admin-head" },
        siteAdminTabs(),
        el("p", { className: "meta" }, "How team messages and progress reports reach families by email and text."),
      ),
      el("section", { className: "card delivery-card" }, deliveryForm),
    );
  }

  function renderSupport() {
    const s = siteAdmin.support;
    const head = el(
      "div",
      { className: "site-admin-head" },
      siteAdminTabs(),
      el("p", { className: "meta" }, "Version, health checks and logs for troubleshooting. Times are shown in this computer's time zone."),
    );
    if (!s) {
      fill(
        pageView,
        pageTop("Site Admin", []),
        head,
        siteAdmin.error
          ? el("p", { className: "error", role: "alert" }, siteAdmin.error)
          : el("p", { className: "meta" }, "Loading…"),
      );
      return;
    }
    const actions = el(
      "div",
      { className: "row sup-actions" },
      el("button", { type: "button", className: "btn", onclick: loadSupport, disabled: siteAdmin.busy }, siteAdmin.busy ? "Refreshing…" : "Refresh"),
      el("button", { type: "button", className: "btn", onclick: copyVersionInfo }, "Copy version info"),
      el("a", { className: "btn btn-primary", href: "/api/support/bundle", download: "" }, "Download support bundle"),
    );
    const checks = supportTable(
      ["Check", "Status", "Detail"],
      s.checks.map((c) =>
        el(
          "tr",
          {},
          el("td", {}, el("b", {}, c.label)),
          el("td", {}, el("span", { className: `sup-pill ${c.status}` }, SUPPORT_STATUS[c.status] || c.status)),
          el("td", { className: "sup-detail" }, c.detail, c.at ? el("span", { className: "meta" }, ` · ${c.at_label} ${supportWhen(c.at)}`) : null),
        ),
      ),
      "No checks.",
      "sup-checks",
    );
    const activityTable = renderActivityLog(s.activity);
    fill(
      pageView,
      pageTop("Site Admin", []),
      head,
      el(
        "div",
        { className: "sup-page" },
        actions,
        siteAdmin.error ? el("p", { className: "error", role: "alert" }, siteAdmin.error) : null,
        siteAdmin.note ? el("p", { className: "brand-note", role: "status" }, siteAdmin.note) : null,
        el(
          "div",
          { className: "sup-stats" },
          supportStat("App version", s.app.version || "Unknown"),
          supportStat("Last updated", supportDay(s.app.updated_at)),
          supportStat("Errors in last 7 days", String(s.errors_7d), s.errors_7d ? "warn" : "good"),
          supportStat("Last backup", s.last_backup ? supportWhen(s.last_backup) : "None yet", s.last_backup ? "good" : "warn"),
        ),
        el("section", { className: "card sup-card" }, el("h3", {}, "Health checks"), checks),
        el(
          "section",
          { className: "card sup-card" },
          el(
            "div",
            { className: "sup-card-head" },
            el("h3", {}, "Activity log"),
            s.activity.length
              ? el(
                  "span",
                  { className: "meta" },
                  siteAdmin.allActivity || s.activity.length <= ACTIVITY_RECENT
                    ? `${s.activity.length} ${s.activity.length === 1 ? "entry" : "entries"}`
                    : `Latest ${ACTIVITY_RECENT} of ${s.activity.length}`,
                )
              : null,
          ),
          activityTable,
          s.activity.length > ACTIVITY_RECENT
            ? el(
                "button",
                { type: "button", className: "link-btn", onclick: () => { siteAdmin.allActivity = !siteAdmin.allActivity; renderBranding(); } },
                siteAdmin.allActivity ? `Show latest ${ACTIVITY_RECENT}` : `Show all ${s.activity.length}`,
              )
            : null,
        ),
        el(
          "p",
          { className: "sup-note" },
          el("b", {}, "What the support bundle contains: "),
          "the version, health checks, settings with passwords and keys removed, how many teams and players there are, and the last 30 days of errors and activity. It has no player names, notes, ratings, photos or contact details, so it's safe to email for help.",
        ),
      ),
    );
  }

  // ----- Site Admin: Backups -----
  const BACKUP_HINTS = {
    onedrive: "Install the OneDrive app on this computer and sign in to use it.",
    google: "Install Google Drive for desktop on this computer and sign in to use it.",
  };
  const BACKUP_FREQ = [["off", "Off"], ["daily", "Daily"], ["weekly", "Weekly"], ["monthly", "Monthly"]];
  // Monday first, matching Python's weekday() on the server.
  const BACKUP_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  const BACKUP_KIND = { manual: "Backed up", scheduled: "Scheduled backup", download: "Downloaded", restore: "Restored" };
  const BACKUP_FIELDS = ["frequency", "time", "weekday", "day", "keep", "protect"];

  function backupDraftFrom(v) {
    return {
      frequency: v.schedule.frequency,
      time: v.schedule.time,
      weekday: v.schedule.weekday,
      day: v.schedule.day,
      keep: v.keep,
      protect: v.protected,
      password: "",
      confirm: "",
    };
  }

  function backupDirty() {
    const v = siteAdmin.backups;
    const d = siteAdmin.backupDraft;
    if (!v || !d) return false;
    const saved = backupDraftFrom(v);
    return BACKUP_FIELDS.some((k) => String(saved[k]) !== String(d[k])) || Boolean(d.password);
  }

  function refreshBackupSave() {
    const btn = document.getElementById("bk-save");
    if (btn) btn.disabled = Boolean(siteAdmin.backupBusy) || !backupDirty();
    const bar = document.getElementById("bk-save-bar");
    if (bar) bar.classList.toggle("hidden", !backupDirty() && siteAdmin.backupBusy !== "save");
  }

  async function loadBackups() {
    try {
      const view = await request("/api/backups");
      siteAdmin.backups = view;
      if (!siteAdmin.backupDraft || !backupDirty()) siteAdmin.backupDraft = backupDraftFrom(view);
      siteAdmin.backupError = "";
    } catch (err) {
      siteAdmin.backupError = err.message;
    }
    renderBranding();
  }

  async function saveBackups() {
    const d = siteAdmin.backupDraft;
    const v = siteAdmin.backups;
    siteAdmin.backupNote = "";
    if (d.protect && d.password !== d.confirm) {
      siteAdmin.backupError = "The two passwords don't match.";
      renderBranding();
      return false;
    }
    if (d.protect && !v.protected && !d.password) {
      siteAdmin.backupError = "Enter a password to protect the backups, or turn protection off.";
      renderBranding();
      return false;
    }
    siteAdmin.backupBusy = "save";
    renderBranding();
    try {
      const body = { ...d };
      delete body.confirm;
      const view = await request("/api/backups", { method: "PUT", body: JSON.stringify(body) });
      siteAdmin.backups = view;
      siteAdmin.backupDraft = backupDraftFrom(view);
      siteAdmin.backupError = "";
      siteAdmin.backupNote = "Backup settings saved.";
      return true;
    } catch (err) {
      siteAdmin.backupError = err.message;
      return false;
    } finally {
      siteAdmin.backupBusy = "";
      renderBranding();
    }
  }

  async function backupNow() {
    if (backupDirty() && !(await saveBackups())) return;
    siteAdmin.backupBusy = "run";
    siteAdmin.backupNote = "";
    siteAdmin.backupError = "";
    renderBranding();
    try {
      const view = await request("/api/backups/run", { method: "POST", body: "{}" });
      siteAdmin.backups = view;
      const made = view.made;
      siteAdmin.backupNote = `Backed up to ${made.where}: ${made.name} (${made.size_label}).`;
      if (made.failed) siteAdmin.backupError = `It couldn't be saved to ${made.error}`;
    } catch (err) {
      siteAdmin.backupError = err.message;
      loadBackups();
    }
    siteAdmin.backupBusy = "";
    renderBranding();
  }

  async function pickRestoreFile(file) {
    if (!file) return;
    const head = await file.slice(0, 8).text().catch(() => "");
    siteAdmin.restore = { file, label: file.name, protected: head === "IDEVBAK1", password: "" };
    siteAdmin.backupError = "";
    siteAdmin.backupNote = "";
    renderBranding();
  }

  function uploadRestore(file, password) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/backups/restore-upload");
      xhr.setRequestHeader("X-CSRF-Token", state.csrf || "");
      xhr.setRequestHeader("X-Backup-Password", encodeURIComponent(password || ""));
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.addEventListener("load", () => {
        let payload = {};
        try {
          payload = JSON.parse(xhr.responseText || "{}");
        } catch (_error) {
          payload = {};
        }
        if (xhr.status >= 200 && xhr.status < 300) resolve(payload);
        else reject(new Error(payload.error || "The backup didn't restore. Try again."));
      });
      xhr.addEventListener("error", () => reject(new Error("The upload was interrupted. Check the connection and try again.")));
      xhr.send(file);
    });
  }

  async function runRestore() {
    const r = siteAdmin.restore;
    if (!r) return;
    if (r.protected && !r.password) {
      siteAdmin.backupError = "Enter the password this backup was protected with.";
      renderBranding();
      return;
    }
    siteAdmin.backupBusy = "restore";
    siteAdmin.backupError = "";
    siteAdmin.backupNote = "";
    renderBranding();
    try {
      const result = r.file
        ? await uploadRestore(r.file, r.password)
        : await request("/api/backups/restore", { method: "POST", body: JSON.stringify({ name: r.name, location: r.location, password: r.password }) });
      siteAdmin.restore = null;
      siteAdmin.backupNote = `Restored the backup from ${supportWhen(result.made_at)}. The data from before is saved as ${result.safety_copy}. Reloading…`;
      renderBranding();
      setTimeout(() => window.location.reload(), 2500);
    } catch (err) {
      siteAdmin.backupError = err.message;
    }
    siteAdmin.backupBusy = "";
    renderBranding();
  }

  async function addBackupLocation() {
    const a = siteAdmin.addLocation;
    if (!a || !a.kind) return;
    siteAdmin.backupBusy = "location";
    siteAdmin.backupError = "";
    siteAdmin.backupNote = "";
    renderBranding();
    try {
      siteAdmin.backups = await request("/api/backups/locations", { method: "POST", body: JSON.stringify({ kind: a.kind, folder: a.folder }) });
      const added = siteAdmin.backups.locations[siteAdmin.backups.locations.length - 1];
      siteAdmin.backupNote = `Backups now also go to ${added.label}. The next backup is saved there too.`;
      siteAdmin.addLocation = null;
    } catch (err) {
      siteAdmin.backupError = err.message;
    }
    siteAdmin.backupBusy = "";
    renderBranding();
  }

  async function removeBackupLocation(loc) {
    const kept = loc.backups ? ` The ${loc.backups} backup${loc.backups === 1 ? "" : "s"} already there stay where they are.` : "";
    if (!window.confirm(`Stop saving backups to ${loc.label}?${kept}`)) return;
    siteAdmin.backupBusy = "location";
    siteAdmin.backupError = "";
    siteAdmin.backupNote = "";
    renderBranding();
    try {
      siteAdmin.backups = await request(`/api/backups/locations/${encodeURIComponent(loc.id)}`, { method: "DELETE" });
      siteAdmin.backupNote = `Backups no longer go to ${loc.label}.`;
    } catch (err) {
      siteAdmin.backupError = err.message;
    }
    siteAdmin.backupBusy = "";
    renderBranding();
  }

  function backupLocationsSection(v, busy) {
    const single = v.locations.length === 1;
    const rows = el(
      "ul",
      { className: "bk-locs" },
      v.locations.map((loc) =>
        el(
          "li",
          { className: `bk-loc${loc.problem ? " off" : ""}` },
          el(
            "span",
            { className: "bk-option-text" },
            el("b", {}, loc.kind === "folder" ? "Folder" : loc.label),
            el("span", { className: "meta" }, loc.path || loc.label),
            loc.problem ? el("span", { className: "bk-loc-problem" }, loc.problem) : null,
          ),
          el(
            "button",
            {
              type: "button",
              className: "btn btn-sm",
              disabled: Boolean(busy) || single,
              title: single ? "Add another location before removing this one" : `Stop saving backups to ${loc.label}`,
              onclick: () => removeBackupLocation(loc),
            },
            "Remove",
          ),
        ),
      ),
    );
    const a = siteAdmin.addLocation;
    let adder;
    if (!a) {
      adder =
        v.locations.length < v.max_locations
          ? el(
              "button",
              { type: "button", className: "btn btn-sm bk-add-loc", disabled: Boolean(busy), onclick: () => { siteAdmin.addLocation = { kind: "", folder: "" }; renderBranding(); } },
              "+ Add a location",
            )
          : null;
    } else {
      const choice = (kind, label, detail, unavailable) =>
        el(
          "label",
          { className: `bk-option${a.kind === kind ? " on" : ""}${unavailable ? " off" : ""}` },
          el("input", { type: "radio", name: "bk-new-loc", value: kind, checked: a.kind === kind, disabled: unavailable, onchange: () => { a.kind = kind; renderBranding(); } }),
          el("span", { className: "bk-option-text" }, el("b", {}, label), el("span", { className: "meta" }, detail)),
        );
      const options = ["local", "onedrive", "google"]
        .filter((kind) => !v.choices[kind].added)
        .map((kind) => {
          const c = v.choices[kind];
          return choice(kind, c.label, c.found ? c.path : BACKUP_HINTS[kind], !c.found);
        });
      options.push(choice("folder", "Another folder", "A USB drive, network drive or any folder you choose.", false));
      adder = el(
        "div",
        { className: "bk-adder", role: "radiogroup", "aria-label": "Add a backup location" },
        el("b", {}, "Add a location"),
        options,
        a.kind === "folder"
          ? el("input", {
              type: "text",
              "aria-label": "Folder path",
              placeholder: "e.g. E:\\idev backups",
              value: a.folder,
              oninput: (e) => { a.folder = e.target.value; },
            })
          : null,
        el(
          "div",
          { className: "row" },
          el("button", { type: "button", className: "btn btn-sm btn-primary", disabled: Boolean(busy) || !a.kind, onclick: addBackupLocation }, busy === "location" ? "Adding…" : "Add"),
          el("button", { type: "button", className: "btn btn-sm", disabled: Boolean(busy), onclick: () => { siteAdmin.addLocation = null; renderBranding(); } }, "Cancel"),
        ),
      );
    }
    return [
      el("p", { className: "meta" }, single ? "Each backup is saved here." : v.locations.length === 2 ? "Each backup is saved to both places." : `Each backup is saved to all ${v.locations.length} places.`),
      rows,
      adder,
    ];
  }

  function renderBackupsTab() {
    const head = el(
      "div",
      { className: "site-admin-head" },
      siteAdminTabs(),
      el("p", { className: "meta" }, "Full copies of the site that you can make now, on a schedule, and restore from."),
    );
    const v = siteAdmin.backups;
    const d = siteAdmin.backupDraft;
    if (!v || !d) {
      fill(
        pageView,
        pageTop("Site Admin", []),
        head,
        siteAdmin.backupError ? el("p", { className: "error", role: "alert" }, siteAdmin.backupError) : el("p", { className: "meta" }, "Loading…"),
      );
      return;
    }
    const busy = siteAdmin.backupBusy;
    const made = (v.history || []).find((h) => h.ok && h.kind !== "restore" && h.kind !== "download");
    const whereLabel = v.locations.length === 1 ? (v.locations[0].kind === "folder" ? "Folder" : v.locations[0].label) : `${v.locations.length} places`;

    const actions = el(
      "div",
      { className: "row sup-actions" },
      el("a", { className: "btn", href: "/api/backups/download", download: "", title: "Saves a full backup to this browser's downloads", onclick: () => setTimeout(loadBackups, 3000) }, "Download a backup"),
      el("button", { type: "button", className: "btn btn-primary", onclick: backupNow, disabled: Boolean(busy) || v.running }, busy === "run" ? "Backing up…" : "Back up now"),
    );

    const scheduleSection = [
      el(
        "div",
        { className: "seg", role: "group", "aria-label": "How often" },
        BACKUP_FREQ.map(([id, label]) =>
          el(
            "button",
            {
              type: "button",
              className: `seg-btn${d.frequency === id ? " on" : ""}`,
              "aria-pressed": String(d.frequency === id),
              onclick: () => {
                d.frequency = id;
                renderBranding();
              },
            },
            label,
          ),
        ),
      ),
      d.frequency === "off"
        ? el("p", { className: "meta" }, "Backups are only made when you click Back up now or Download a backup.")
        : el(
            "div",
            { className: "bk-when" },
            d.frequency === "weekly"
              ? el(
                  "label",
                  {},
                  "On",
                  el(
                    "select",
                    { onchange: (e) => { d.weekday = Number(e.target.value); refreshBackupSave(); } },
                    BACKUP_DAYS.map((name, i) => el("option", { value: String(i), selected: Number(d.weekday) === i }, name)),
                  ),
                )
              : null,
            d.frequency === "monthly"
              ? el(
                  "label",
                  {},
                  "On day",
                  el(
                    "select",
                    { onchange: (e) => { d.day = Number(e.target.value); refreshBackupSave(); } },
                    Array.from({ length: 28 }, (_, i) => el("option", { value: String(i + 1), selected: Number(d.day) === i + 1 }, String(i + 1))),
                  ),
                )
              : null,
            el(
              "label",
              {},
              "At",
              el("input", { type: "time", value: d.time, oninput: (e) => { d.time = e.target.value; refreshBackupSave(); } }),
            ),
          ),
      d.frequency !== "off"
        ? el("p", { className: "meta" }, "Backups run while idev is running on this computer. If it's off at that time, the backup runs the next time idev starts.")
        : null,
      el(
        "label",
        { className: "bk-inline" },
        "Keep the newest",
        el(
          "select",
          { onchange: (e) => { d.keep = Number(e.target.value); refreshBackupSave(); } },
          [5, 10, 20, 30, 0].map((n) => el("option", { value: String(n), selected: Number(d.keep) === n }, n ? String(n) : "All")),
        ),
        "backups in each place",
      ),
    ];

    const pwInput = (key, label) =>
      el(
        "label",
        {},
        label,
        el("input", {
          type: "password",
          autocomplete: "new-password",
          value: d[key],
          placeholder: key === "password" ? (v.protected ? "Leave blank to keep the current password" : "At least 8 characters") : "",
          oninput: (e) => {
            d[key] = e.target.value;
            refreshBackupSave();
          },
        }),
      );
    const passwordSection = [
      el(
        "label",
        { className: "check-row bk-check" },
        el("input", { type: "checkbox", checked: d.protect, onchange: (e) => { d.protect = e.target.checked; renderBranding(); } }),
        "Password protect backups",
      ),
      d.protect
        ? el(
            "div",
            { className: "bk-fields" },
            v.protected ? el("p", { className: "meta" }, `A password is set${v.password_set_at ? ` (since ${supportDay(v.password_set_at)})` : ""}. Backups are encrypted with it.`) : null,
            pwInput("password", v.protected ? "New password" : "Password"),
            pwInput("confirm", "Type it again"),
            el("p", { className: "bk-warn" }, "Keep this password somewhere safe. Without it, protected backups can't be opened by anyone, including idev. A new password only applies to new backups."),
          )
        : el("p", { className: "bk-warn" }, "Anyone who gets an unprotected backup can read everything in it, including the saved email and texting passwords."),
    ];

    const saveBar = el(
      "div",
      { className: `row bk-save${backupDirty() || busy === "save" ? "" : " hidden"}`, id: "bk-save-bar" },
      el("span", { className: "meta" }, "You have unsaved changes to the schedule or password."),
      el("button", { type: "button", className: "btn", onclick: () => { siteAdmin.backupDraft = backupDraftFrom(v); siteAdmin.backupError = ""; renderBranding(); } }, "Discard"),
      el("button", { type: "button", id: "bk-save", className: "btn btn-primary", onclick: saveBackups, disabled: Boolean(busy) || !backupDirty() }, busy === "save" ? "Saving…" : "Save backup settings"),
    );

    const settingsPanel = el(
      "section",
      { className: "card sup-card bk-card bk-panel", "aria-label": "Backup settings" },
      el("h3", {}, "Backup settings"),
      el(
        "div",
        { className: "bk-panel-cols" },
        el("div", { className: "bk-panel-col" }, el("h4", {}, "Where backups go"), backupLocationsSection(v, busy)),
        el("div", { className: "bk-panel-col" }, el("h4", {}, "Schedule"), scheduleSection),
        el("div", { className: "bk-panel-col" }, el("h4", {}, "Password"), passwordSection),
      ),
      v.data_synced_by
        ? el("p", { className: "bk-warn" }, `Your idev data folder is inside ${v.data_synced_by}, so ${v.data_synced_by} also holds the live data without a password.`)
        : null,
      saveBar,
    );

    const fileInput = el("input", { type: "file", accept: ".idevbackup,.zip", className: "hidden" });
    fileInput.addEventListener("change", () => pickRestoreFile(fileInput.files[0]));
    const r = siteAdmin.restore;
    const restorePanel = r
      ? el(
          "div",
          { className: "bk-restore", role: "group", "aria-label": "Restore a backup" },
          el("b", {}, `Restore ${r.label}?`),
          el("p", {}, "Everything in idev is replaced with this backup: players, notes and ratings, schedules, messages, files, photos, contacts, logins and settings. Your backup settings stay as they are. The current data is saved to data_backups first, so it can be put back."),
          r.protected
            ? el(
                "label",
                {},
                "Backup password",
                el("input", { type: "password", autocomplete: "off", value: r.password, oninput: (e) => { r.password = e.target.value; } }),
              )
            : null,
          el(
            "div",
            { className: "row" },
            el("button", { type: "button", className: "btn btn-danger", onclick: runRestore, disabled: Boolean(busy) }, busy === "restore" ? "Restoring…" : "Replace everything with this backup"),
            el("button", { type: "button", className: "btn", onclick: () => { siteAdmin.restore = null; renderBranding(); }, disabled: busy === "restore" }, "Cancel"),
          ),
        )
      : null;

    const files = supportTable(
      ["Date and time", "Location", "Size", "Password", "File", ""],
      v.files.map((f) =>
        el(
          "tr",
          {},
          el("td", { className: "bk-nowrap" }, el("b", {}, supportWhen(f.at))),
          el("td", {}, f.location_kind === "folder" ? el("span", { title: f.location_label }, f.location_label) : f.location_label),
          el("td", { className: "bk-nowrap" }, f.size_label),
          el("td", {}, f.protected ? el("span", { className: "sup-pill ok" }, "Protected") : el("span", { className: "sup-pill off" }, "None")),
          el("td", { className: "meta bk-file" }, f.name),
          el(
            "td",
            { className: "bk-row-actions" },
            el("a", { className: "btn btn-sm", href: `/api/backups/files/${encodeURIComponent(f.name)}?location=${encodeURIComponent(f.location)}`, download: "" }, "Download"),
            el(
              "button",
              {
                type: "button",
                className: "btn btn-sm",
                disabled: Boolean(busy),
                onclick: () => {
                  siteAdmin.restore = { name: f.name, location: f.location, label: `the backup from ${supportWhen(f.at)} (${f.location_label})`, protected: f.protected, password: "" };
                  siteAdmin.backupError = "";
                  siteAdmin.backupNote = "";
                  renderBranding();
                },
              },
              "Restore",
            ),
          ),
        ),
      ),
      "No backups yet. Click Back up now to make the first one.",
    );

    const history = (v.history || []).length
      ? supportTable(
          ["When", "What", "Who", "Result"],
          v.history.map((h) =>
            el(
              "tr",
              { className: h.ok && !h.failed ? "" : "sup-failed" },
              el("td", { className: "sup-when" }, supportWhen(h.at)),
              el("td", {}, BACKUP_KIND[h.kind] || h.kind),
              el("td", {}, h.kind === "scheduled" ? "Schedule" : h.by || ""),
              el(
                "td",
                { className: "sup-detail" },
                !h.ok
                  ? `Failed: ${h.error || "unknown error"}`
                  : h.kind === "restore"
                    ? `From ${h.from ? supportWhen(h.from) : h.name}`
                    : `${h.where}, ${h.size_label}${h.protected ? ", protected" : ""}${h.failed ? `. Not saved to ${h.error}` : ""}`,
              ),
            ),
          ),
          "",
        )
      : el("p", { className: "meta sup-empty" }, "Nothing yet.");
    const lastProblem = v.last && v.last.kind !== "restore" && (!v.last.ok || v.last.failed) ? v.last : null;

    fill(
      pageView,
      pageTop("Site Admin", []),
      head,
      el(
        "div",
        { className: "sup-page" },
        actions,
        siteAdmin.backupError ? el("p", { className: "error", role: "alert" }, siteAdmin.backupError) : null,
        siteAdmin.backupNote ? el("p", { className: "brand-note", role: "status" }, siteAdmin.backupNote) : null,
        el(
          "div",
          { className: "sup-stats" },
          supportStat("Last backup", made ? supportWhen(made.at) : "None yet", made && !lastProblem ? "good" : "warn"),
          supportStat("Next backup", v.schedule.frequency !== "off" && v.next_run ? supportWhen(v.next_run) : "Not scheduled", v.schedule.frequency !== "off" ? "good" : "warn"),
          supportStat("Saved to", whereLabel),
          supportStat("Password", v.protected ? "Protected" : "Off", v.protected ? "good" : "warn"),
        ),
        lastProblem
          ? el("p", { className: "bk-warn" }, `The last backup (${supportWhen(lastProblem.at)}) ${lastProblem.ok ? "didn't reach" : "failed:"} ${lastProblem.error || ""}`)
          : null,
        el(
          "p",
          { className: "sup-note" },
          el("b", {}, "What a backup contains: "),
          "everything in idev: teams, players, ratings and notes, schedules and RSVPs, messages and attachments, links and resources, drills and plans, cards, photos, store and fundraising, social posts, contacts, logins and settings.",
        ),
        settingsPanel,
        el(
          "section",
          { className: "card sup-card" },
          el(
            "div",
            { className: "bk-card-head" },
            el("h3", {}, "Saved backups"),
            el("button", { type: "button", className: "btn btn-sm", onclick: () => fileInput.click(), disabled: Boolean(busy) }, "Restore from a file…"),
          ),
          restorePanel,
          files,
          fileInput,
        ),
        el(
          "details",
          { className: "card sup-card bk-log", open: siteAdmin.backupLogOpen, ontoggle: (e) => { siteAdmin.backupLogOpen = e.currentTarget.open; } },
          el(
            "summary",
            {},
            el("h3", {}, "Activity log"),
            el("span", { className: "meta" }, "Every backup, download and restore, including any that failed"),
          ),
          history,
        ),
      ),
    );
  }

  const CAL_HOURS = { 0: "Off", 1: "Every hour", 3: "Every 3 hours", 6: "Every 6 hours", 12: "Twice a day", 24: "Once a day" };

  async function loadCalendars() {
    try {
      siteAdmin.cals = await request("/api/calendars");
      siteAdmin.calError = "";
    } catch (err) {
      siteAdmin.calError = err.message;
    }
    renderBranding();
  }

  function calResultText(r) {
    if (!r) return "";
    const parts = [];
    if (r.added) parts.push(`${r.added} added`);
    if (r.updated) parts.push(`${r.updated} updated`);
    if (r.cancelled) parts.push(`${r.cancelled} cancelled`);
    if (r.shared) parts.push(`${r.shared} already on another calendar`);
    return parts.length ? parts.join(", ") : "No changes";
  }

  async function calAction(busy, run, note) {
    siteAdmin.calBusy = busy;
    siteAdmin.calError = "";
    siteAdmin.calNote = "";
    renderBranding();
    try {
      const result = await run();
      siteAdmin.calNote = typeof note === "function" ? note(result) : note || "";
      siteAdmin.cals = await request("/api/calendars");
      refreshSchedules();
      return true;
    } catch (err) {
      siteAdmin.calError = err.message;
      siteAdmin.cals = await request("/api/calendars").catch(() => siteAdmin.cals);
      return false;
    } finally {
      siteAdmin.calBusy = "";
      renderBranding();
    }
  }

  async function refreshSchedules() {
    try {
      const range = eventsWindow();
      const [teams, events] = await Promise.all([request("/api/teams"), request(`/api/events?from=${range.from}&to=${range.to}`)]);
      shell.teams = teams.teams || shell.teams;
      shell.events = events.events || [];
    } catch (_error) {
      // The next page load picks the changes up.
    }
  }

  function syncAllCalendars() {
    return calAction("all", () => request("/api/calendars/sync", { method: "POST", body: "{}" }), (r) => {
      const text = `Synced ${r.synced} of ${r.calendars} calendar${r.calendars === 1 ? "" : "s"}: ${calResultText({ ...r, shared: 0 }).toLowerCase()}.`;
      return r.failed.length ? `${text} ${r.failed.length} didn't sync; see below.` : text;
    });
  }

  function syncOneCalendar(feed) {
    return calAction(`sync:${feed.id}`, () => request(`/api/calendars/${feed.id}/sync`, { method: "POST", body: "{}" }), (r) => `${feed.name}: ${calResultText(r).toLowerCase()}.`);
  }

  function setCalendarHours(hours) {
    return calAction("hours", () => request("/api/calendar-sync", { method: "PUT", body: JSON.stringify({ hours }) }), hours ? `Calendars now sync ${CAL_HOURS[hours].toLowerCase()}.` : "Automatic sync is off.");
  }

  function toggleCalendar(feed) {
    return calAction(`edit:${feed.id}`, () => request(`/api/calendars/${feed.id}`, { method: "PUT", body: JSON.stringify({ enabled: !feed.enabled }) }), feed.enabled ? `Paused ${feed.name}.` : `Resumed ${feed.name}.`);
  }

  function removeCalendar(feed, deleteGames) {
    siteAdmin.calRemove = "";
    return calAction(
      `remove:${feed.id}`,
      () => request(`/api/calendars/${feed.id}${deleteGames ? "?games=delete" : ""}`, { method: "DELETE" }),
      (r) =>
        !r.games
          ? `Removed ${feed.name}.`
          : deleteGames
            ? `Removed ${feed.name} and its ${r.games} game${r.games === 1 ? "" : "s"}.`
            : `Removed ${feed.name}. Its ${r.games} game${r.games === 1 ? "" : "s"} stay on the schedule as regular events.`,
    );
  }

  async function saveCalendarForm() {
    const f = siteAdmin.calForm;
    if (!f) return;
    const body = { name: f.name.trim(), url: f.url.trim(), team_id: f.team_id };
    const ok = await calAction(
      "form",
      async () => {
        const feed = f.id
          ? await request(`/api/calendars/${f.id}`, { method: "PUT", body: JSON.stringify(body) })
          : await request("/api/calendars", { method: "POST", body: JSON.stringify(body) });
        if (f.id || !f.sync) return { feed };
        try {
          return { feed, sync: await request(`/api/calendars/${feed.id}/sync`, { method: "POST", body: "{}" }) };
        } catch (err) {
          return { feed, syncError: err.message };
        }
      },
      (r) => {
        if (f.id) return `Saved ${r.feed.name}.`;
        if (r.syncError) return `Added ${r.feed.name}, but the first sync failed: ${r.syncError}`;
        return r.sync ? `Added ${r.feed.name}: ${calResultText(r.sync).toLowerCase()}.` : `Added ${r.feed.name}.`;
      },
    );
    if (ok) siteAdmin.calForm = null;
    renderBranding();
  }

  function calendarForm(v) {
    const f = siteAdmin.calForm;
    const busy = siteAdmin.calBusy === "form";
    const teams = v.teams.filter((t) => !t.archived || t.id === f.team_id);
    return el(
      "section",
      { className: "card sup-card cal-form", "aria-label": f.id ? "Edit calendar" : "Add a calendar" },
      el("h3", {}, f.id ? "Edit calendar" : "Add a GameChanger calendar"),
      el(
        "ol",
        { className: "cal-steps meta" },
        el("li", {}, "In the GameChanger app, open the team's ", el("b", {}, "Schedule"), "."),
        el("li", {}, "Choose the option to sync or subscribe to your calendar, and copy the link it gives you."),
        el("li", {}, "Paste it below and pick which team or age group it belongs to."),
      ),
      el(
        "div",
        { className: "cal-fields" },
        el(
          "label",
          {},
          "Team or age group",
          el(
            "select",
            { onchange: (e) => { f.team_id = e.target.value; } },
            el("option", { value: "", selected: !f.team_id, disabled: true }, "Choose a team…"),
            teams.map((t) => el("option", { value: t.id, selected: t.id === f.team_id }, t.archived ? `${t.label} (past season)` : t.label)),
          ),
        ),
        el(
          "label",
          {},
          "Name",
          el("input", { type: "text", maxLength: 80, placeholder: "e.g. 12U league games", value: f.name, oninput: (e) => { f.name = e.target.value; } }),
        ),
        el(
          "label",
          { className: "cal-url" },
          "GameChanger calendar link",
          el("input", { type: "url", placeholder: "webcal://api.team-manager.gc.com/…", value: f.url, oninput: (e) => { f.url = e.target.value; } }),
        ),
      ),
      f.id
        ? null
        : el("label", { className: "check-row" }, el("input", { type: "checkbox", checked: f.sync, onchange: (e) => { f.sync = e.target.checked; } }), "Sync it right away"),
      el(
        "div",
        { className: "row" },
        el("button", { type: "button", className: "btn btn-primary", onclick: saveCalendarForm, disabled: busy }, busy ? "Saving…" : f.id ? "Save" : "Add calendar"),
        el("button", { type: "button", className: "btn", onclick: () => { siteAdmin.calForm = null; siteAdmin.calError = ""; renderBranding(); }, disabled: busy }, "Cancel"),
      ),
    );
  }

  function calendarRow(feed) {
    const busy = siteAdmin.calBusy;
    const mine = busy.endsWith(`:${feed.id}`);
    let status;
    if (!feed.enabled) status = el("span", { className: "sup-pill off" }, "Paused");
    else if (feed.team_archived) status = el("span", { className: "sup-pill warn" }, "Past season");
    else if (feed.sync_error) status = el("span", { className: "sup-pill bad" }, "Failing");
    else if (feed.synced_at) status = el("span", { className: "sup-pill ok" }, "Syncing");
    else status = el("span", { className: "sup-pill warn" }, "Not synced yet");
    const removing = siteAdmin.calRemove === feed.id;
    return el(
      "li",
      { className: `cal-row${feed.enabled ? "" : " paused"}` },
      el(
        "div",
        { className: "cal-row-main" },
        el("div", { className: "cal-row-title" }, el("b", {}, feed.name), status),
        el(
          "div",
          { className: "meta" },
          feed.synced_at ? `Last synced ${supportWhen(feed.synced_at)}` : "Never synced",
          feed.last_result ? ` · ${calResultText(feed.last_result)}` : "",
          ` · ${feed.upcoming} upcoming of ${feed.events} game${feed.events === 1 ? "" : "s"}`,
        ),
        feed.sync_error ? el("p", { className: "bk-warn" }, `Last try ${supportWhen(feed.failed_at)}: ${feed.sync_error}`) : null,
        feed.team_archived && feed.enabled
          ? el("p", { className: "bk-warn" }, "This team is from a past season, so this calendar isn't synced. Edit it to move it to the current team, or remove it.")
          : null,
        el("div", { className: "meta cal-link", title: feed.url }, feed.url),
      ),
      removing
        ? el(
            "div",
            { className: "cal-remove", role: "group", "aria-label": `Remove ${feed.name}` },
            el("span", {}, feed.events ? `Remove ${feed.name}? What should happen to its ${feed.events} game${feed.events === 1 ? "" : "s"}?` : `Remove ${feed.name}?`),
            el(
              "div",
              { className: "row" },
              feed.events
                ? [
                    el("button", { type: "button", className: "btn btn-sm", onclick: () => removeCalendar(feed, false) }, "Keep them as regular events"),
                    el("button", { type: "button", className: "btn btn-sm btn-danger", onclick: () => removeCalendar(feed, true) }, "Delete them"),
                  ]
                : el("button", { type: "button", className: "btn btn-sm btn-danger", onclick: () => removeCalendar(feed, false) }, "Remove"),
              el("button", { type: "button", className: "btn btn-sm", onclick: () => { siteAdmin.calRemove = ""; renderBranding(); } }, "Cancel"),
            ),
          )
        : el(
            "div",
            { className: "cal-row-actions" },
            el("button", { type: "button", className: "btn btn-sm", onclick: () => syncOneCalendar(feed), disabled: Boolean(busy) || !feed.enabled || feed.team_archived }, busy === `sync:${feed.id}` ? "Syncing…" : "Sync"),
            el("button", { type: "button", className: "btn btn-sm", onclick: () => toggleCalendar(feed), disabled: Boolean(busy) }, feed.enabled ? "Pause" : "Resume"),
            el(
              "button",
              {
                type: "button",
                className: "btn btn-sm",
                disabled: Boolean(busy),
                onclick: () => {
                  siteAdmin.calForm = { id: feed.id, name: feed.name, url: feed.url, team_id: feed.team_id, sync: false };
                  siteAdmin.calError = "";
                  renderBranding();
                },
              },
              "Edit",
            ),
            el("button", { type: "button", className: "btn btn-sm", disabled: Boolean(busy) || mine, onclick: () => { siteAdmin.calRemove = feed.id; renderBranding(); } }, "Remove"),
          ),
    );
  }

  async function loadPhone() {
    try {
      siteAdmin.phone = await request("/api/phone");
      siteAdmin.phoneError = "";
    } catch (err) {
      siteAdmin.phoneError = err.message;
    }
    if (siteAdmin.tab === "phone") renderBranding();
  }

  function qrSvg(rows, label) {
    const n = rows.length;
    const quiet = 4;
    let d = "";
    rows.forEach((row, y) => {
      for (let x = 0; x < n; x += 1) if (row[x] === "1") d += `M${x + quiet} ${y + quiet}h1v1h-1z`;
    });
    return svgEl(
      "svg",
      { viewBox: `0 0 ${n + quiet * 2} ${n + quiet * 2}`, class: "phone-qr", role: "img", "aria-label": label, "shape-rendering": "crispEdges" },
      svgEl("rect", { width: n + quiet * 2, height: n + quiet * 2, fill: "#fff" }),
      svgEl("path", { d, fill: "#000" }),
    );
  }

  function renderPhoneTab() {
    const head = el(
      "div",
      { className: "site-admin-head" },
      siteAdminTabs(),
      el("p", { className: "meta" }, "Open idev on an iPhone, Android phone or tablet that's on the same Wi-Fi as this computer."),
    );
    const v = siteAdmin.phone;
    if (!v) {
      if (!siteAdmin.phoneError) loadPhone();
      fill(pageView, pageTop("Site Admin", []), head, siteAdmin.phoneError ? el("p", { className: "error", role: "alert" }, siteAdmin.phoneError) : el("p", { className: "meta" }, "Loading…"));
      return;
    }
    const refresh = el("button", { type: "button", className: "btn btn-sm", onClick: () => { siteAdmin.phone = null; renderBranding(); } }, "Refresh");
    const warnings = [
      v.default_password ? el("p", { className: "phone-warn", role: "alert" }, el("strong", {}, "Change the coach password first. "), "It's still the default 123, so anyone on this Wi-Fi who opens the address could sign in as coach. Set IDEV_ADMIN_PASSWORD when you start idev (see Coach login in the setup guide).") : null,
      v.local_only ? el("p", { className: "phone-warn", role: "alert" }, el("strong", {}, "Phones can't reach idev right now. "), "It's only listening on this computer because IDEV_HOST is set to 127.0.0.1. Remove IDEV_HOST, or set it to 0.0.0.0, and start idev again.") : null,
    ];
    const many = v.addresses.length > 1;
    const cards = v.addresses.map((a, i) =>
      el(
        "section",
        { className: "card phone-card" },
        qrSvg(a.qr, `QR code for ${a.url}`),
        el(
          "div",
          { className: "phone-steps" },
          el("h2", {}, many ? `Address ${i + 1}${i === 0 ? " (try this one first)" : ""}` : "Scan to open idev"),
          el(
            "ol",
            {},
            el("li", {}, "Connect the phone to the same Wi-Fi as this computer."),
            el("li", {}, "Open the Camera and point it at the code, then tap the link that pops up."),
            el("li", {}, "Sign in. On an iPhone, tap Share → Add to Home Screen so idev opens like an app."),
          ),
          el(
            "div",
            { className: "phone-url" },
            el("code", {}, a.url),
            el("button", { type: "button", className: "btn btn-sm", onClick: async () => {
              siteAdmin.phoneCopied = (await copyText(a.url)) ? a.url : "";
              renderBranding();
            } }, menuIcon("copy"), siteAdmin.phoneCopied === a.url ? "Copied" : "Copy"),
          ),
          el("p", { className: "meta" }, "Or type the address into Safari or Chrome on the phone."),
        ),
      ),
    );
    fill(
      pageView,
      pageTop("Site Admin", [refresh]),
      head,
      warnings,
      v.local_only
        ? null
        : cards.length
          ? el("div", { className: "phone-cards" }, cards)
          : el("section", { className: "card" }, el("p", { className: "empty" }, "This computer doesn't seem to be on a network right now. Connect it to Wi-Fi, then press Refresh.")),
      el(
        "details",
        { className: "card phone-help" },
        el("summary", {}, "Page won't open on the phone?"),
        el(
          "ul",
          {},
          el("li", {}, "Check the phone is on the same Wi-Fi, not cellular data or a guest network."),
          el("li", {}, "Mac: if macOS asks whether Python can accept incoming connections, click Allow. You can change it later in System Settings → Network → Firewall → Options."),
          el("li", {}, "Windows: allow Python on Private networks when Windows asks, or in Windows Security → Firewall & network protection → Allow an app through firewall."),
          el("li", {}, "The address can change when the router restarts. Come back here and scan again."),
          el("li", {}, "This only works on this Wi-Fi. At the field the phone can't reach this computer."),
        ),
      ),
    );
    siteAdmin.phoneCopied = "";
  }

  function renderCalendarsTab() {
    const head = el(
      "div",
      { className: "site-admin-head" },
      siteAdminTabs(),
      el("p", { className: "meta" }, "Bring each team's GameChanger schedule into idev and keep it up to date."),
    );
    const v = siteAdmin.cals;
    if (!v) {
      fill(
        pageView,
        pageTop("Site Admin", []),
        head,
        siteAdmin.calError ? el("p", { className: "error", role: "alert" }, siteAdmin.calError) : el("p", { className: "meta" }, "Loading…"),
      );
      return;
    }
    const busy = siteAdmin.calBusy;
    const live = v.calendars.filter((c) => c.enabled && !c.team_archived);
    const failing = live.filter((c) => c.sync_error);
    const teamsCovered = new Set(live.map((c) => c.team_id)).size;
    const activeTeams = v.teams.filter((t) => !t.archived);
    const uncovered = activeTeams.filter((t) => !v.calendars.some((c) => c.team_id === t.id));

    const groups = new Map();
    v.calendars.forEach((c) => {
      if (!groups.has(c.team_id)) groups.set(c.team_id, { label: c.team_label || c.team_name || "Unknown team", archived: c.team_archived, feeds: [] });
      groups.get(c.team_id).feeds.push(c);
    });

    const addButton = el(
      "button",
      {
        type: "button",
        className: "btn",
        disabled: Boolean(busy) || Boolean(siteAdmin.calForm),
        onclick: () => {
          siteAdmin.calForm = { id: "", name: "", url: "", team_id: uncovered[0]?.id || activeTeams[0]?.id || "", sync: true };
          siteAdmin.calError = "";
          siteAdmin.calNote = "";
          renderBranding();
        },
      },
      "Add a calendar",
    );

    const list = v.calendars.length
      ? el(
          "div",
          { className: "cal-groups" },
          [...groups.values()].map((g) =>
            el(
              "section",
              { className: `card sup-card cal-group${g.archived ? " past" : ""}` },
              el(
                "div",
                { className: "bk-card-head" },
                el("h3", {}, g.label),
                el("span", { className: "meta" }, `${g.feeds.length} calendar${g.feeds.length === 1 ? "" : "s"}${g.archived ? " · past season" : ""}`),
              ),
              el("ul", { className: "cal-list" }, g.feeds.map(calendarRow)),
            ),
          ),
        )
      : el(
          "section",
          { className: "card sup-card cal-empty" },
          el("h3", {}, "No GameChanger calendars yet"),
          el("p", { className: "meta" }, "Add one calendar for each team or age group in GameChanger. A team can have more than one, for example league games and tournaments. Games that show up on two calendars for the same team are only added once."),
        );

    fill(
      pageView,
      pageTop("Site Admin", []),
      head,
      el(
        "div",
        { className: "sup-page" },
        el(
          "div",
          { className: "row sup-actions" },
          addButton,
          el(
            "button",
            { type: "button", className: "btn btn-primary", onclick: syncAllCalendars, disabled: Boolean(busy) || v.running || !live.length },
            busy === "all" || v.running ? "Syncing…" : "Sync all now",
          ),
        ),
        siteAdmin.calError ? el("p", { className: "error", role: "alert" }, siteAdmin.calError) : null,
        siteAdmin.calNote ? el("p", { className: "brand-note", role: "status" }, siteAdmin.calNote) : null,
        el(
          "div",
          { className: "sup-stats" },
          supportStat("Calendars", live.length ? `${live.length} active` : "None", live.length ? "good" : "warn"),
          supportStat("Teams covered", `${teamsCovered} of ${activeTeams.length}`, uncovered.length ? "warn" : "good"),
          supportStat("Last sync", v.last_run ? supportWhen(v.last_run) : "Never"),
          supportStat("Problems", failing.length ? `${failing.length} failing` : "None", failing.length ? "bad" : "good"),
        ),
        el(
          "section",
          { className: "card sup-card cal-auto" },
          el("h3", {}, "Automatic sync"),
          el(
            "div",
            { className: "seg", role: "group", "aria-label": "How often calendars sync" },
            v.hour_choices.map((h) =>
              el(
                "button",
                {
                  type: "button",
                  className: `seg-btn${Number(v.hours) === h ? " on" : ""}`,
                  "aria-pressed": String(Number(v.hours) === h),
                  disabled: Boolean(busy),
                  onclick: () => Number(v.hours) !== h && setCalendarHours(h),
                },
                CAL_HOURS[h] || `Every ${h} hours`,
              ),
            ),
          ),
          el(
            "p",
            { className: "meta" },
            Number(v.hours)
              ? `${v.next_run ? `Next sync ${supportWhen(v.next_run)}. ` : ""}Every active calendar is checked while idev is running. New games are added, changed times are updated, and games removed in GameChanger are marked cancelled.`
              : "Calendars only sync when you click Sync all now or Sync on a calendar.",
          ),
        ),
        uncovered.length && v.calendars.length
          ? el("p", { className: "sup-note" }, el("b", {}, "No calendar yet: "), uncovered.map((t) => t.label).join(", "))
          : null,
        siteAdmin.calForm ? calendarForm(v) : null,
        list,
      ),
    );
  }

  function renderBranding() {
    if (shell.view !== "site-admin") return;
    if (siteAdmin.tab === "support") {
      renderSupport();
      return;
    }
    if (siteAdmin.tab === "delivery") {
      renderDeliveryTab();
      return;
    }
    if (siteAdmin.tab === "backups") {
      renderBackupsTab();
      return;
    }
    if (siteAdmin.tab === "calendars") {
      renderCalendarsTab();
      return;
    }
    if (siteAdmin.tab === "phone") {
      renderPhoneTab();
      return;
    }
    const d = brandDraft();
    const presetOn = (p) => p.primary === d.primary && p.secondary === d.secondary && p.accent === d.accent;
    const fileInput = (kind) => {
      const input = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", className: "hidden" });
      input.addEventListener("change", () => uploadBrandImage(kind, input.files[0]));
      return input;
    };
    const logoInput = fileInput("logo");
    const iconInput = fileInput("icon");
    const nameInput = el("input", { type: "text", value: d.club_name, maxlength: "60", id: "brand-club-name" });
    nameInput.addEventListener("input", () => {
      d.club_name = nameInput.value;
      brandEdit.note = "";
      const preview = document.getElementById("brand-preview");
      if (preview) fill(preview, brandPreview(d));
      saveBtn.disabled = !brandDirty() || !d.club_name.trim();
    });
    const saveBtn = el(
      "button",
      { type: "button", className: "btn btn-primary", onclick: saveBranding },
      brandEdit.busy === "save" ? "Saving…" : "Save branding",
    );
    saveBtn.disabled = Boolean(brandEdit.busy) || !brandDirty() || !d.club_name.trim();
    const settings = el(
      "section",
      { className: "card brand-settings" },
      el(
        "div",
        { className: "brand-cols" },
        el(
          "div",
          { className: "brand-col" },
          el(
            "div",
            { className: "brand-block" },
            el("label", { htmlFor: "brand-club-name" }, el("b", {}, "Club name")),
            nameInput,
            el("p", { className: "meta" }, "Shown in the browser tab, on reports and in emails to families."),
          ),
          el(
            "div",
            { className: "brand-block" },
            el("b", {}, "Logos"),
            el(
              "div",
              { className: "brand-logos" },
              el(
                "div",
                { className: "brand-logo-slot" },
                el("img", { src: brandLogoUrl(), alt: "Current logo", className: "brand-logo-full" }),
                el("span", { className: "meta" }, brand.logo_version ? "Your logo" : "Default logo"),
                el(
                  "div",
                  { className: "row" },
                  el("button", { type: "button", className: "btn btn-sm", onclick: () => logoInput.click(), disabled: Boolean(brandEdit.busy) }, brandEdit.busy === "logo" ? "Uploading…" : brand.logo_version ? "Replace" : "Upload"),
                  brand.logo_version ? el("button", { type: "button", className: "btn btn-sm", onclick: () => removeBrandImage("logo") }, "Remove") : null,
                ),
                logoInput,
              ),
              el(
                "div",
                { className: "brand-logo-slot brand-icon-slot" },
                brand.icon_version
                  ? el("img", { src: brandIconUrl(), alt: "Current icon", className: "brand-logo-icon" })
                  : el("span", { className: "brand-icon-empty" }, "None"),
                el("span", { className: "meta" }, "Square icon"),
                el(
                  "div",
                  { className: "row" },
                  el("button", { type: "button", className: "btn btn-sm", onclick: () => iconInput.click(), disabled: Boolean(brandEdit.busy) }, brandEdit.busy === "icon" ? "Uploading…" : brand.icon_version ? "Replace" : "Upload"),
                  brand.icon_version ? el("button", { type: "button", className: "btn btn-sm", onclick: () => removeBrandImage("icon") }, "Remove") : null,
                ),
                iconInput,
              ),
            ),
            el("p", { className: "meta" }, "PNG, JPEG or WebP, up to 2 MB. A wide logo with a transparent background works best. The icon is used for the minimized menu and the browser tab."),
          ),
          el(
            "div",
            { className: "brand-block" },
            el("b", {}, "Background"),
            el(
              "div",
              { className: "seg brand-mode", role: "group", "aria-label": "Background" },
              ["dark", "light"].map((m) =>
                el(
                  "button",
                  {
                    type: "button",
                    className: `seg-btn${d.mode === m ? " on" : ""}`,
                    "aria-pressed": String(d.mode === m),
                    onclick: () => {
                      d.mode = m;
                      brandEdit.note = "";
                      renderBranding();
                    },
                  },
                  m === "dark" ? "Dark" : "Light",
                ),
              ),
            ),
          ),
        ),
        el(
          "div",
          { className: "brand-col" },
          el(
            "div",
            { className: "brand-block" },
            el("b", {}, "Palettes"),
            el(
              "div",
              { className: "brand-presets" },
              BRAND_PRESETS.map((p) =>
                el(
                  "button",
                  {
                    type: "button",
                    className: `brand-preset${presetOn(p) ? " on" : ""}`,
                    "aria-pressed": String(presetOn(p)),
                    onclick: () => {
                      Object.assign(d, { primary: p.primary, secondary: p.secondary, accent: p.accent });
                      brandEdit.note = "";
                      renderBranding();
                    },
                  },
                  el("span", { className: "brand-dots" }, [p.primary, p.secondary, p.accent].map((c) => el("i", { style: `background:${c}` }))),
                  p.name,
                ),
              ),
            ),
          ),
          brandEdit.suggestions.length
            ? el(
                "div",
                { className: "brand-block" },
                el("b", {}, "From your logo"),
                el(
                  "div",
                  { className: "brand-suggest" },
                  brandEdit.suggestions.map((c) =>
                    el(
                      "button",
                      {
                        type: "button",
                        className: `brand-swatch${brandEdit.picked === c ? " on" : ""}`,
                        title: c,
                        "aria-pressed": String(brandEdit.picked === c),
                        style: `background:${c}`,
                        onclick: () => {
                          brandEdit.picked = brandEdit.picked === c ? "" : c;
                          renderBranding();
                        },
                      },
                      el("span", { className: "sr-only" }, c),
                    ),
                  ),
                ),
                brandEdit.picked
                  ? el(
                      "div",
                      { className: "row brand-use" },
                      el("span", { className: "meta" }, `Use ${brandEdit.picked} as`),
                      BRAND_COLOR_FIELDS.map(([key, label]) =>
                        el(
                          "button",
                          {
                            type: "button",
                            className: "btn btn-sm",
                            onclick: () => {
                              d[key] = brandEdit.picked;
                              brandEdit.picked = "";
                              brandEdit.note = "";
                              renderBranding();
                            },
                          },
                          label,
                        ),
                      ),
                    )
                  : el("p", { className: "meta" }, "Click a color, then choose where to use it."),
              )
            : null,
        ),
        el(
          "div",
          { className: "brand-col brand-col-colors" },
          el(
            "div",
            { className: "brand-block" },
            el("b", {}, "Colors"),
            BRAND_COLOR_FIELDS.map(([key, label, help]) => brandColorField(d, key, label, help)),
          ),
        ),
      ),
      el(
        "div",
        { className: "brand-foot" },
        brandEdit.error ? el("p", { className: "error", role: "alert" }, brandEdit.error) : null,
        brandEdit.note ? el("p", { className: "brand-note", role: "status" }, brandEdit.note) : null,
        el(
          "div",
          { className: "row brand-save" },
          saveBtn,
          brandDirty() ? el("button", { type: "button", className: "btn", onclick: () => { brandEdit.draft = null; renderBranding(); } }, "Discard changes") : null,
          el("button", { type: "button", className: "btn", onclick: resetBranding, disabled: !brand.custom && !brandDirty() }, "Reset to default"),
        ),
        brand.updated_at
          ? el("p", { className: "meta" }, `Last changed ${new Date(brand.updated_at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}${brand.updated_by ? ` by ${brand.updated_by}` : ""}.`)
          : null,
      ),
    );
    fill(
      pageView,
      pageTop("Site Admin", []),
      el(
        "div",
        { className: "site-admin-head" },
        siteAdminTabs(),
        el("p", { className: "meta" }, "The club name, logos, colors and background everyone sees, including on reports, emails and the login page."),
      ),
      el(
        "div",
        { className: "brand-page" },
        settings,
        el(
          "section",
          { className: "brand-preview-wrap" },
          el("h2", { className: "brand-preview-title" }, "Live preview"),
          el("div", { id: "brand-preview" }, brandPreview(d)),
          el("p", { className: "meta" }, "Changes show here first. Save to use them across the app for everyone."),
        ),
      ),
    );
  }

  function renderPage(view) {
    if (view === "help") {
      const player = isPlayerView();
      const topics = player
        ? [
            ["Home", "Your next events, your overall rating, and what changed since your coach last rated you."],
            ["Schedule", "Every practice, game, tournament, training session and scrimmage for your team. Tap an event to say whether you'll be there."],
            ["My Development", "Your skill ratings, performance profile, progress table and notes from your coaches."],
            ["My report", "A one-page progress report: your overall rating, strengths, what you're working on, stats, records and attendance. Pick a period and print it."],
            ["Messages and reminders", "Messages and reminders from your coaches show a number in the menu until you open them."],
            ["Resources", "Rule books, forms, waivers and training videos your coaches shared with you. New ones are marked until you open them."],
          ]
        : [
            ["Home", "Your starting page: this week's numbers, what's coming up, who moved the most, and shortcuts to everything else."],
            ["Team switcher", "The box under the logo picks which team you're looking at. The roster, Home numbers and schedule follow it. Choose All teams to see everything."],
            ["Schedule", "Add practices, games, tournaments, training and scrimmages for a team. Click a day to add an event there. Players only see their own team's events and can answer whether they'll be there."],
            ["Player Development", "The roster and player pages you already know: ratings, performance profile, progress table, notes and drills."],
            ["Reports", "Ready-made reports for management, coaching and staff, each with team and period filters, printing and CSV download. Player progress reports can be previewed, printed or sent to families."],
            ["Resources", "Upload rule books, league documents and waivers, or add links to training videos. Send them to the whole team or chosen players, flag anything that needs checking, and see who has opened each one. Right-click a row for every action."],
            ["Site Admin", "Admins can set the club name, logo, square icon, three colors and a dark or light background in Site Admin → Branding. A live preview shows the app, reports, emails and login page before you save. On a light background, a color that would be hard to read is shown a little darker."],
            ["Email & texting", "Site Admin → Email & texting connects a mail account and a Twilio number so team messages and progress reports reach families who opt in. Send a test before you rely on it."],
            ["Calendar sync", "Site Admin → Calendar sync brings GameChanger schedules into idev. Add a calendar link for each team or age group (a team can have several, like league games and tournaments), choose how often they sync, and sync, pause, edit or remove each one. Games on two of a team's calendars are only added once."],
            ["Backups", "Site Admin → Backups makes full backups of everything in idev, including photos and files. Back up now, download one, or set a daily, weekly or monthly schedule. Save each backup to one or more places (this computer, OneDrive or Google Drive through their apps on this computer, or other folders) and protect them with a password. Restore replaces everything with a backup, after saving a copy of the current data."],
            ["Support", "Site Admin → Support shows the app version, health checks for email, texting, backups and disk space, recent errors, and who signed in or changed what. Download the support bundle to send for help; it leaves out player information and passwords."],
            ["Teams and staff", "Admin → Team holds your teams (softball or baseball). Each player belongs to one team. Staff can be limited to certain teams, or left with access to all of them."],
            ["Minimize the menu", "Use the small arrow on the menu's edge to shrink it to icons. Your choice is remembered on this computer."],
            ["Your data", "Everything is saved in the idev data folder in your Documents, with automatic backups."],
          ];
      fill(
        pageView,
        pageTop("Help", []),
        el(
          "section",
          { className: "card help-list" },
          topics.map(([title, text]) => el("div", {}, el("h3", {}, title), el("p", {}, text))),
        ),
      );
      return;
    }
  }

  // ----- Reports -----
  const REPORT_PERIODS = [
    [7, "7 days"],
    [30, "30 days"],
    [60, "60 days"],
    [90, "90 days"],
    [180, "6 months"],
    [365, "Year"],
  ];
  const REPORT_GROUPS = [
    ["Management", "How each team is doing, attendance, paperwork and money."],
    ["Coaching", "Skills, improvement, stats and who needs a closer look."],
    ["Staff", "Who's been rated and noted, and families waiting on a reply."],
    ["Families", "Progress reports to print or send home, and player cards for each player."],
  ];
  const REPORTS = [
    { id: "overview", group: "Management", icon: "chart", title: "Program overview", desc: "Each team at a glance: players, average rating, who's been rated, sign-ins and attendance." },
    { id: "attendance", group: "Management", icon: "calendar", title: "Attendance", desc: "Who said yes, no, or never answered for past practices, games and events." },
    { id: "paperwork", group: "Management", icon: "book", title: "Forms & waivers", desc: "Shared waivers and league documents, and which players haven't opened them." },
    { id: "fundraising", group: "Management", icon: "dollar", title: "Fundraising", desc: "Goal, raised so far and what's left for every fundraiser." },
    { id: "season", group: "Management", icon: "archive", title: "Season summary", desc: "This season next to last season for every team that started a new season: players, ratings, attendance, stats and money raised.", noPeriod: true },
    { id: "coverage", group: "Management", icon: "contact", title: "Family contacts & logins", desc: "Players missing a family contact, an emergency contact, a phone number or a login.", family: true },
    { id: "skills", group: "Coaching", icon: "star", title: "Team skill averages", desc: "Average rating for every skill by team, and how it moved this period." },
    { id: "trends", group: "Coaching", icon: "chart", title: "Team trends", desc: "Charts of each team's average rating, attendance and coaching activity over time." },
    { id: "improved", group: "Coaching", icon: "trend", title: "Most improved", desc: "Players whose ratings climbed the most this period, and anyone who slipped." },
    { id: "attention", group: "Coaching", icon: "bell", title: "Needs attention", desc: "Not rated lately, low or falling ratings, or missing a lot of events." },
    { id: "stats", group: "Coaching", icon: "list", title: "Stats leaders", desc: "Hitting and fielding numbers from GameChanger, sortable by any column." },
    { id: "measurables", group: "Coaching", icon: "clock", title: "Measurables & records", desc: "Exit velo, pitching and throwing velocity, distance and running speed, plus new personal records." },
    { id: "depth", group: "Coaching", icon: "users", title: "Depth chart", desc: "Players at each position, starters and backups, ranked by rating." },
    { id: "activity", group: "Staff", icon: "clipboard", title: "Coaching activity", desc: "Ratings and notes logged for each player this period, and who's been missed." },
    { id: "messages", group: "Staff", icon: "mail", title: "Messages & replies", desc: "Messages sent, how many were read, and family replies still waiting for an answer." },
    { id: "progress", group: "Families", icon: "printer", title: "Player progress reports", desc: "A one-page report card for each player: ratings, strengths, stats and attendance. Preview, print or send home." },
    { id: "cards", group: "Families", icon: "star", title: "Player Cards", desc: "Make a trading card for each player with their photo and stats. Pick a template or bring your own from Canva, then download, print or make it in Canva.", content: true },
  ];
  const REPORT_DESIGNS = [
    ["classic", "Classic", "Black and white, easy on ink"],
    ["team", "Team", "Your club colors: a deep primary header with accent highlights"],
    ["matchday", "Matchday", "Bold black with slashes in your club colors"],
    ["scoreboard", "Scoreboard", "Full-page evaluation: black scoreboard header, season line and skill bars"],
    ["playercard", "Player card", "Full-page evaluation: photo sidebar, rating ring and skill blocks"],
    ["diamond", "Diamond", "Full-page evaluation: skills on a ball diamond with offense, defense and mound"],
  ];
  const reportDesign = (id) => (REPORT_DESIGNS.some(([d]) => d === id) ? id : "classic");
  const rep = { days: 30, data: null, loading: null, error: "", open: "", sort: {}, picked: new Set(), note: "", notify: false, status: "", preview: null, mine: null, cache: {}, saving: null, savedId: "", summary: readStored("idev.reportSummary", "") === "1", design: reportDesign(readStored("idev.reportDesign", "")) };

  async function loadReports() {
    const days = rep.days;
    if (rep.loading && rep.loading.days === days) return rep.loading.promise;
    const promise = request(`/api/reports?days=${days}`)
      .then((data) => {
        if (rep.days !== days) return;
        rep.data = data;
        rep.error = "";
      })
      .catch((error) => {
        rep.error = error.message;
      })
      .finally(() => {
        if (rep.loading && rep.loading.days === days) rep.loading = null;
        if (shell.view === "reports") renderReports();
      });
    rep.loading = { days, promise };
    return promise;
  }

  function fmtScore(v) {
    return v === null || v === undefined ? "—" : Number(v).toFixed(1);
  }

  function fmtChange(v) {
    if (v === null || v === undefined) return el("span", { className: "meta" }, "—");
    if (Math.abs(v) < 0.05) return el("span", { className: "rep-flat" }, "0.0");
    return el("span", { className: v > 0 ? "rep-up" : "rep-down" }, `${v > 0 ? "\u25B2 +" : "\u25BC "}${Number(v).toFixed(1)}`);
  }

  function fmtRate(v) {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    return v >= 1 ? v.toFixed(3) : v.toFixed(3).replace(/^0/, "");
  }

  function pct(part, whole) {
    return whole ? `${Math.round((100 * part) / whole)}%` : "—";
  }

  function reportMoney(v) {
    return v === null || v === undefined || v === "" ? "—" : `$${Number(v).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
  }

  function isoDay(iso) {
    if (!iso) return "Never";
    return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  }

  function daysSince(iso) {
    return iso ? Math.floor((Date.now() - new Date(iso).getTime()) / 86400000) : Infinity;
  }

  function mean(list) {
    const nums = list.filter((v) => v !== null && v !== undefined && !Number.isNaN(v));
    return nums.length ? nums.reduce((a, b) => a + b, 0) / nums.length : null;
  }

  function periodLabel(days) {
    return days === 365 ? "the last year" : days === 180 ? "the last 6 months" : `the last ${days} days`;
  }

  function reportPlayers() {
    return rep.data ? rep.data.players.filter((p) => teamSelected(p.team_id)) : [];
  }

  function reportTeams() {
    return rep.data ? rep.data.teams.filter((t) => teamSelected(t.id)) : [];
  }

  const playerCol = { key: "name", label: "Player", value: (r) => r.name, fmt: (v, r) => el("span", { className: "rep-name" }, el("strong", {}, r.name), r.number !== null && r.number !== undefined ? el("span", { className: "meta" }, ` #${r.number}`) : null) };
  const teamCol = { key: "team", label: "Team", value: (r) => teamShort(r.team_id) };

  function attendanceRate(a) {
    return a && a.events ? a.yes / a.events : null;
  }

  function buildReport(id) {
    const d = rep.data;
    const players = reportPlayers();
    const teams = reportTeams();
    const period = periodLabel(d.days);
    if (id === "trends") return buildTrendsReport(d);
    if (id === "season") return buildSeasonReport(d);
    if (id === "overview") {
      const rows = teams.map((t) => {
        const list = players.filter((p) => p.team_id === t.id);
        const events = list.reduce((s, p) => s + p.attendance.events, 0);
        const yes = list.reduce((s, p) => s + p.attendance.yes, 0);
        return {
          ...t,
          players: list.length,
          avg: mean(list.map((p) => p.avg)),
          change: mean(list.map((p) => p.change)),
          rated: list.filter((p) => p.rated_in_period).length,
          logins: list.filter((p) => p.login).length,
          contacts: list.filter((p) => p.contacts && p.contacts.count).length,
          attendance: events ? yes / events : null,
        };
      });
      const all = players;
      const events = all.reduce((s, p) => s + p.attendance.events, 0);
      const yes = all.reduce((s, p) => s + p.attendance.yes, 0);
      const columns = [
        { key: "name", label: "Team", fmt: (v, r) => el("span", {}, el("strong", {}, r.name), el("span", { className: "meta" }, ` ${r.sport}`)) },
        { key: "players", label: "Players", num: true },
        { key: "avg", label: "Avg rating", num: true, fmt: fmtScore },
        { key: "change", label: "Change", num: true, fmt: fmtChange },
        { key: "rated", label: "Rated this period", num: true, value: (r) => (r.players ? r.rated / r.players : 0), fmt: (v, r) => `${r.rated} of ${r.players}` },
        { key: "logins", label: "Can sign in", num: true, value: (r) => (r.players ? r.logins / r.players : 0), fmt: (v, r) => pct(r.logins, r.players) },
      ];
      if (d.family_view) columns.push({ key: "contacts", label: "Family contact", num: true, value: (r) => (r.players ? r.contacts / r.players : 0), fmt: (v, r) => pct(r.contacts, r.players) });
      columns.push(
        { key: "events_past", label: "Events held", num: true },
        { key: "attendance", label: "Said yes", num: true, fmt: (v) => (v === null ? "—" : `${Math.round(v * 100)}%`) },
        { key: "events_upcoming", label: "Next 14 days", num: true },
      );
      return {
        tiles: [
          { label: "Players", value: String(all.length), accent: "cyan", foot: plural(teams.length, "team") },
          { label: "Avg rating", value: fmtScore(mean(all.map((p) => p.avg))), unit: "/ 5", accent: "green", foot: `${all.filter((p) => p.change > 0.04).length} improved in ${period}` },
          { label: "Rated this period", value: pct(all.filter((p) => p.rated_in_period).length, all.length), accent: "orange", foot: `${all.filter((p) => !p.rated_in_period).length} not rated` },
          { label: "Said yes", value: events ? pct(yes, events) : "—", accent: "purple", foot: `${teams.reduce((s, t) => s + t.events_past, 0)} events held` },
        ],
        sections: [{ key: "overview", title: "Teams", columns, rows, empty: "No teams selected." }],
      };
    }
    if (id === "attendance") {
      const rows = players.map((p) => ({ ...p, ...p.attendance, rate: attendanceRate(p.attendance) }));
      const tracked = rows.filter((r) => r.events);
      return {
        tiles: [
          { label: "Said yes", value: pct(tracked.reduce((s, r) => s + r.yes, 0), tracked.reduce((s, r) => s + r.events, 0)), accent: "green", foot: `Past events in ${period}` },
          { label: "Under 75%", value: String(tracked.filter((r) => r.rate < 0.75).length), unit: "players", accent: "orange", foot: "Said yes to fewer than 3 in 4" },
          { label: "No answer", value: String(rows.reduce((s, r) => s + r.none, 0)), accent: "red", foot: "Times nobody replied" },
        ],
        sections: [
          {
            key: "attendance",
            title: "By player",
            note: "Based on each player's yes or no answer on the Schedule. Cancelled events don't count.",
            columns: [playerCol, teamCol, { key: "events", label: "Events", num: true }, { key: "yes", label: "Yes", num: true }, { key: "no", label: "No", num: true }, { key: "none", label: "No answer", num: true }, { key: "rate", label: "Said yes", num: true, fmt: (v) => (v === null ? "—" : `${Math.round(v * 100)}%`) }],
            rows,
            sort: { key: "rate", dir: 1 },
            empty: "No events in this period.",
          },
        ],
      };
    }
    if (id === "paperwork") {
      const byId = new Map(d.players.map((p) => [p.id, p]));
      const forms = d.paperwork.filter((f) => !f.team_id || teamSelected(f.team_id));
      const visible = (ids) => ids.filter((pid) => byId.has(pid) && teamSelected(byId.get(pid).team_id));
      const rows = forms.map((f) => {
        const reached = visible(f.reached);
        const seen = new Set(visible(f.seen));
        const missing = reached.filter((pid) => !seen.has(pid));
        return { ...f, sent: reached.length, opened: seen.size, missing: missing.map((pid) => byId.get(pid).name).sort(), team: f.team_id ? teamShort(f.team_id) : "All teams" };
      });
      const missingBy = new Map();
      rows.forEach((f) =>
        visible(f.reached)
          .filter((pid) => !visible(f.seen).includes(pid))
          .forEach((pid) => {
            if (!missingBy.has(pid)) missingBy.set(pid, []);
            missingBy.get(pid).push(f.title);
          }),
      );
      const playerRows = [...missingBy].map(([pid, list]) => ({ ...byId.get(pid), forms: list.length, list: list.join(", ") }));
      return {
        tiles: [
          { label: "Forms shared", value: String(rows.length), accent: "cyan", foot: "Waivers and league documents" },
          { label: "Everyone opened", value: String(rows.filter((r) => r.sent && !r.missing.length).length), accent: "green", foot: `of ${plural(rows.length, "form")}` },
          { label: "Players missing one", value: String(playerRows.length), accent: "red", foot: "Haven't opened a shared form" },
        ],
        sections: [
          {
            key: "forms",
            title: "Forms",
            note: "Opened means the player (or family, on the player's login) opened it in the app. Share forms on the Resources page.",
            columns: [
              { key: "title", label: "Form", fmt: (v) => el("strong", {}, v) },
              { key: "category", label: "Type", fmt: (v) => (v === "waiver" ? "Waiver or form" : "League document") },
              { key: "team", label: "Team" },
              { key: "opened", label: "Opened", num: true, value: (r) => (r.sent ? r.opened / r.sent : 0), fmt: (v, r) => `${r.opened} of ${r.sent}` },
              { key: "missing", label: "Not opened yet", value: (r) => r.missing.join(", "), fmt: (v, r) => (r.missing.length ? r.missing.join(", ") : el("span", { className: "rep-up" }, "Everyone")) },
            ],
            rows,
            empty: "No waivers or league documents have been shared yet.",
          },
          { key: "forms-players", title: "Players to follow up with", columns: [playerCol, teamCol, { key: "forms", label: "Missing", num: true }, { key: "list", label: "Forms" }], rows: playerRows, sort: { key: "forms", dir: -1 }, empty: "Everyone has opened every form." },
        ],
      };
    }
    if (id === "fundraising") {
      const rows = d.fundraisers
        .filter((f) => !f.team_id || teamSelected(f.team_id))
        .map((f) => ({ ...f, team: f.team_id ? teamShort(f.team_id) : f.sport ? `All ${f.sport.toLowerCase()}` : "Everyone", progress: f.goal ? (f.raised || 0) / f.goal : null, left: f.goal ? Math.max(0, f.goal - (f.raised || 0)) : null }));
      const goal = rows.reduce((s, r) => s + (r.goal || 0), 0);
      const raised = rows.reduce((s, r) => s + (r.raised || 0), 0);
      const today = new Date().toISOString().slice(0, 10);
      return {
        tiles: [
          { label: "Raised", value: reportMoney(raised), accent: "green", foot: goal ? `${pct(raised, goal)} of ${reportMoney(goal)}` : "No goals set" },
          { label: "Still to raise", value: reportMoney(Math.max(0, goal - raised)), accent: "orange", foot: "Across fundraisers with a goal" },
          { label: "Running now", value: String(rows.filter((r) => r.status !== "draft" && (!r.starts || r.starts <= today) && (!r.ends || r.ends >= today)).length), accent: "cyan", foot: plural(rows.length, "fundraiser") },
        ],
        sections: [
          {
            key: "fundraisers",
            title: "Fundraisers",
            note: "Update the amount raised on the Fundraising page.",
            columns: [
              { key: "title", label: "Fundraiser", fmt: (v) => el("strong", {}, v) },
              { key: "team", label: "For" },
              { key: "starts", label: "Dates", value: (r) => r.starts || r.ends || "", fmt: (v, r) => [r.starts, r.ends].filter(Boolean).map((x) => shortDate(x)).join(" – ") || "—" },
              { key: "goal", label: "Goal", num: true, fmt: reportMoney },
              { key: "raised", label: "Raised", num: true, fmt: reportMoney },
              { key: "progress", label: "Of goal", num: true, fmt: (v) => (v === null ? "—" : `${Math.round(v * 100)}%`) },
              { key: "left", label: "Left", num: true, fmt: reportMoney },
              { key: "status", label: "Status", fmt: (v) => (v === "draft" ? "Draft" : "Posted") },
            ],
            rows,
            empty: "No fundraisers yet. Add them on the Fundraising page.",
          },
        ],
      };
    }
    if (id === "coverage") {
      const rows = players.map((p) => {
        const c = p.contacts || { count: 0, emergency: 0, phone: 0, notify: 0 };
        const issues = [!c.count && "No family contact", c.count && !c.emergency && "No emergency contact", c.count && !c.phone && "No phone", !p.login && "Can't sign in"].filter(Boolean);
        return { ...p, ...c, issues: issues.length, issueText: issues.join(", "), loginText: p.login === "parent" ? "Parent" : p.login === "player" ? "Player" : "None" };
      });
      return {
        tiles: [
          { label: "No family contact", value: String(rows.filter((r) => !r.count).length), accent: "red", foot: "Add on Contacts" },
          { label: "No emergency contact", value: String(rows.filter((r) => r.count && !r.emergency).length), accent: "orange", foot: "Mark one as Emergency" },
          { label: "Can't sign in", value: String(rows.filter((r) => !r.login).length), accent: "purple", foot: "No player or parent login" },
        ],
        sections: [
          {
            key: "coverage",
            title: "By player",
            columns: [
              playerCol,
              teamCol,
              { key: "count", label: "Contacts", num: true },
              { key: "emergency", label: "Emergency", num: true },
              { key: "notify", label: "Get email or texts", num: true },
              { key: "loginText", label: "Login" },
              { key: "issueText", label: "To fix", value: (r) => r.issues, fmt: (v, r) => (r.issues ? el("span", { className: "rep-down" }, r.issueText) : el("span", { className: "rep-up" }, "All set")) },
            ],
            rows,
            sort: { key: "issueText", dir: -1 },
            empty: "No players.",
          },
        ],
      };
    }
    if (id === "skills") {
      const skillRows = d.skills
        .map((s) => {
          const row = { name: s.name, id: s.id };
          const calc = (list) => {
            const now = list.map((p) => (p.skills[s.id] ? p.skills[s.id][0] : null));
            const diffs = list.map((p) => (p.skills[s.id] && p.skills[s.id][1] !== null ? p.skills[s.id][0] - p.skills[s.id][1] : null));
            return { avg: mean(now), change: mean(diffs), rated: now.filter((v) => v !== null).length };
          };
          teams.forEach((t) => (row[t.id] = calc(players.filter((p) => p.team_id === t.id))));
          row.all = calc(players);
          return row;
        })
        .filter((r) => r.all.rated);
      const cell = (key) => ({ key, label: key === "all" ? (teams.length > 1 ? "All selected" : "Average") : teamShort(key), num: true, value: (r) => (r[key] ? r[key].avg : null), csv: (r) => (r[key] && r[key].avg !== null ? r[key].avg.toFixed(2) : ""), fmt: (v, r) => (r[key] && r[key].avg !== null ? el("span", { className: "rep-cell" }, el("span", { className: "rep-dot", "data-score": String(Math.round(r[key].avg)) }), fmtScore(r[key].avg), " ", fmtChange(r[key].change)) : "—") });
      const sorted = [...skillRows].sort((a, b) => b.all.avg - a.all.avg);
      return {
        tiles: [
          { label: "Strongest skill", value: sorted[0] ? sorted[0].name : "—", accent: "green", foot: sorted[0] ? `${fmtScore(sorted[0].all.avg)} / 5` : "Nothing rated" },
          { label: "Weakest skill", value: sorted.length ? sorted[sorted.length - 1].name : "—", accent: "red", foot: sorted.length ? `${fmtScore(sorted[sorted.length - 1].all.avg)} / 5` : "Nothing rated" },
          { label: "Overall", value: fmtScore(mean(players.map((p) => p.avg))), unit: "/ 5", accent: "cyan", foot: `Change shown since the start of ${period}` },
        ],
        sections: [
          {
            key: "skills",
            title: "Skills by team",
            note: "Each player's latest rating per skill, averaged. Arrows compare with where the same players stood at the start of the period.",
            columns: [{ key: "name", label: "Skill", fmt: (v) => el("strong", {}, v) }, ...(teams.length > 1 ? teams.map((t) => cell(t.id)) : []), cell("all"), { key: "rated", label: "Players rated", num: true, value: (r) => r.all.rated }],
            rows: skillRows,
            sort: { key: "all", dir: -1 },
            empty: "No ratings yet.",
          },
        ],
      };
    }
    if (id === "improved") {
      const skillName = new Map(d.skills.map((s) => [s.id, s.name]));
      const rows = players
        .filter((p) => p.change !== null)
        .map((p) => {
          let best = null;
          Object.entries(p.skills).forEach(([sid, [now, then]]) => {
            if (then === null) return;
            const delta = now - then;
            if (!best || delta > best.delta) best = { name: skillName.get(sid) || "Skill", delta };
          });
          return { ...p, best: best && best.delta > 0 ? `${best.name} (+${best.delta.toFixed(1)})` : "—" };
        });
      const up = rows.filter((r) => r.change > 0.04);
      const down = rows.filter((r) => r.change < -0.04);
      const cols = [playerCol, teamCol, { key: "avg_then", label: "Start", num: true, fmt: fmtScore }, { key: "avg", label: "Now", num: true, fmt: fmtScore }, { key: "change", label: "Change", num: true, fmt: fmtChange }, { key: "best", label: "Biggest gain" }];
      return {
        tiles: [
          { label: "Improved", value: String(up.length), unit: "players", accent: "green", foot: up.length ? `Top: ${[...up].sort((a, b) => b.change - a.change)[0].name}` : "No gains yet" },
          { label: "Slipped", value: String(down.length), unit: "players", accent: "red", foot: down.length ? "Worth a conversation" : "Nobody dropped" },
          { label: "Not comparable", value: String(players.length - rows.length), accent: "purple", foot: "Not rated before this period" },
        ],
        sections: [
          { key: "improved", title: "Climbing", columns: cols, rows: up, sort: { key: "change", dir: -1 }, empty: `No rating gains in ${period}.` },
          { key: "dropped", title: "Slipping", columns: cols.slice(0, 5), rows: down, sort: { key: "change", dir: 1 }, empty: "Nobody's average dropped." },
        ],
      };
    }
    if (id === "attention") {
      const rows = players
        .map((p) => {
          const rate = attendanceRate(p.attendance);
          const reasons = [
            daysSince(p.last_rated) > d.stale_days && (p.last_rated ? `Not rated in ${daysSince(p.last_rated)} days` : "Never rated"),
            p.avg !== null && p.avg < 2.5 && `Low average (${fmtScore(p.avg)})`,
            p.change !== null && p.change <= -0.25 && `Dropped ${Math.abs(p.change).toFixed(1)}`,
            p.attendance.events >= 3 && rate < 0.6 && `Said yes to ${Math.round(rate * 100)}% of events`,
          ].filter(Boolean);
          return { ...p, reasons: reasons.length, reasonText: reasons.join(" · ") };
        })
        .filter((r) => r.reasons);
      return {
        tiles: [
          { label: "Need a look", value: String(rows.length), unit: "players", accent: "orange", foot: `of ${players.length}` },
          { label: "Not rated lately", value: String(players.filter((p) => daysSince(p.last_rated) > d.stale_days).length), accent: "red", foot: `Nothing in ${d.stale_days}+ days` },
          { label: "Falling", value: String(players.filter((p) => p.change !== null && p.change <= -0.25).length), accent: "purple", foot: "Average down 0.25 or more" },
        ],
        sections: [
          {
            key: "attention",
            title: "Players",
            columns: [playerCol, teamCol, { key: "avg", label: "Avg", num: true, fmt: fmtScore }, { key: "last_rated", label: "Last rated", value: (r) => r.last_rated || "", fmt: (v) => isoDay(v) }, { key: "reasonText", label: "Why", value: (r) => r.reasons }],
            rows,
            sort: { key: "reasonText", dir: -1 },
            empty: "Nobody needs attention right now.",
          },
        ],
      };
    }
    if (id === "stats") {
      const hitters = players.filter((p) => p.stats.pa > 0).map((p) => ({ ...p, ...p.stats }));
      const fielders = players.filter((p) => p.stats.po + p.stats.a + p.stats.e > 0).map((p) => ({ ...p, ...p.stats }));
      const qualified = hitters.filter((h) => h.pa >= 10);
      const pool = qualified.length ? qualified : hitters;
      const leader = (list, key, fmt) => {
        const top = [...list].filter((r) => r[key] !== null).sort((a, b) => b[key] - a[key])[0];
        return top ? { value: fmt(top[key]), foot: top.name } : { value: "—", foot: "No stats yet" };
      };
      const avgL = leader(pool, "avg", fmtRate);
      const opsL = leader(pool, "ops", fmtRate);
      const rbiL = leader(hitters, "rbi", String);
      const sbL = leader(hitters, "sb", String);
      const r3 = (key, label) => ({ key, label, num: true, fmt: fmtRate });
      const n = (key, label) => ({ key, label, num: true });
      return {
        tiles: [
          { label: "AVG leader", value: avgL.value, accent: "cyan", foot: avgL.foot },
          { label: "OPS leader", value: opsL.value, accent: "green", foot: opsL.foot },
          { label: "RBI leader", value: rbiL.value, accent: "orange", foot: rbiL.foot },
          { label: "Stolen bases", value: sbL.value, accent: "purple", foot: sbL.foot },
        ],
        sections: [
          { key: "hitting", title: "Hitting", note: qualified.length && qualified.length < hitters.length ? "Leader tiles count players with 10 or more plate appearances." : "Season totals from the GameChanger import or the player's stats.", columns: [playerCol, teamCol, n("gp", "GP"), n("pa", "PA"), r3("avg", "AVG"), r3("obp", "OBP"), r3("slg", "SLG"), r3("ops", "OPS"), n("h", "H"), n("doubles", "2B"), n("hr", "HR"), n("rbi", "RBI"), n("r", "R"), n("sb", "SB"), n("bb", "BB"), n("so", "SO")], rows: hitters, sort: { key: "ops", dir: -1 }, empty: "No hitting stats yet. Import them in Roster & Logins → GameChanger stats." },
          { key: "fielding", title: "Fielding", columns: [playerCol, teamCol, n("po", "PO"), n("a", "A"), n("e", "E"), r3("fpct", "FLD%")], rows: fielders, sort: { key: "fpct", dir: -1 }, empty: "No fielding stats yet." },
        ],
      };
    }
    if (id === "measurables") {
      const M = [
        ["exit_velo", "Exit velo", "MPH", -1],
        ["pitch_velo", "Pitch velo", "MPH", -1],
        ["throw_speed", "IF velo", "MPH", -1],
        ["distance", "Distance", "ft", -1],
        ["base_time", "Home to first", "s", 1],
      ];
      const rows = players.filter((p) => M.some(([k]) => typeof p.metrics[k] === "number")).map((p) => ({ ...p, ...p.metrics }));
      const prs = [];
      players.forEach((p) => p.prs.forEach((r) => prs.push({ ...r, name: p.name, number: p.number, team_id: p.team_id })));
      const best = (key, dir) => {
        const list = rows.filter((r) => typeof r[key] === "number").sort((a, b) => (a[key] - b[key]) * dir);
        return list[0];
      };
      const ev = best("exit_velo", -1);
      const fast = best("base_time", 1);
      return {
        tiles: [
          { label: "Top exit velo", value: ev ? `${ev.exit_velo}` : "—", unit: ev ? "MPH" : "", accent: "orange", foot: ev ? ev.name : "Not measured" },
          { label: "Fastest runner", value: fast ? `${fast.base_time}` : "—", unit: fast ? "s" : "", accent: "cyan", foot: fast ? fast.name : "Not measured" },
          { label: "New records", value: String(prs.length), accent: "green", foot: `Personal records in ${period}` },
        ],
        sections: [
          { key: "measurables", title: "Latest numbers", columns: [playerCol, teamCol, ...M.map(([k, label, unit]) => ({ key: k, label: `${label} (${unit})`, num: true, fmt: (v) => (typeof v === "number" ? String(v) : "—") }))], rows, sort: { key: "exit_velo", dir: -1 }, empty: "No measurables yet. Enter them on a player's page." },
          { key: "prs", title: "New personal records", columns: [playerCol, teamCol, { key: "label", label: "Measure" }, { key: "value", label: "New best", num: true, fmt: (v, r) => `${v} ${r.unit}` }, { key: "delta", label: "Better by", num: true, value: (r) => Math.abs(r.delta), fmt: (v, r) => `${Math.abs(r.delta)} ${r.unit}` }, { key: "created_at", label: "Date", fmt: (v) => isoDay(v) }], rows: prs, sort: { key: "created_at", dir: -1 }, empty: `No new records in ${period}.` },
        ],
      };
    }
    if (id === "depth") {
      const positions = new Map();
      const add = (pos, p, kind) => {
        if (!pos) return;
        if (!positions.has(pos)) positions.set(pos, { name: pos, starters: [], backups: [] });
        positions.get(pos)[kind].push(p);
      };
      players.forEach((p) => {
        add(p.position, p, "starters");
        add(p.secondary_position, p, "backups");
      });
      const label = (list) => list.sort((a, b) => (b.avg ?? -1) - (a.avg ?? -1)).map((p) => `${p.name}${p.avg !== null ? ` (${fmtScore(p.avg)})` : ""}`).join(", ");
      const rows = [...positions.values()].map((r) => ({ ...r, count: r.starters.length, backupCount: r.backups.length, starterText: label(r.starters), backupText: label(r.backups) || "—" }));
      const thin = rows.filter((r) => r.count + r.backupCount < 2);
      return {
        tiles: [
          { label: "Positions", value: String(rows.length), accent: "cyan", foot: `${players.length} players` },
          { label: "Thin spots", value: String(thin.length), accent: "red", foot: thin.length ? thin.map((r) => r.name).slice(0, 3).join(", ") : "Every position has a backup" },
        ],
        sections: [{ key: "depth", title: "By position", note: "Primary position first, then players who list it as their second position. Ratings in brackets.", columns: [{ key: "name", label: "Position", fmt: (v) => el("strong", {}, v) }, { key: "count", label: "Primary", num: true }, { key: "starterText", label: "Players" }, { key: "backupCount", label: "Backup", num: true }, { key: "backupText", label: "Can also play" }], rows, sort: { key: "count", dir: -1 }, empty: "No players." }],
      };
    }
    if (id === "activity") {
      const rows = players.map((p) => ({ ...p }));
      return {
        tiles: [
          { label: "Ratings logged", value: String(rows.reduce((s, r) => s + r.rated_in_period, 0)), accent: "cyan", foot: `In ${period}` },
          { label: "Notes written", value: String(rows.reduce((s, r) => s + r.notes_in_period, 0)), accent: "green", foot: `In ${period}` },
          { label: "Not rated", value: String(rows.filter((r) => !r.rated_in_period).length), unit: "players", accent: "orange", foot: "No rating this period" },
          { label: "No notes", value: String(rows.filter((r) => !r.notes_in_period).length), unit: "players", accent: "purple", foot: "No note this period" },
        ],
        sections: [{ key: "activity", title: "By player", columns: [playerCol, teamCol, { key: "rated_in_period", label: "Ratings", num: true }, { key: "notes_in_period", label: "Notes", num: true }, { key: "last_rated", label: "Last rated", value: (r) => r.last_rated || "", fmt: (v) => isoDay(v) }], rows, sort: { key: "rated_in_period", dir: 1 }, empty: "No players." }],
      };
    }
    if (id === "messages") {
      const m = d.messages;
      const byId = new Map(d.players.map((p) => [p.id, p]));
      const rows = m.waiting.filter((w) => byId.has(w.player_id) && teamSelected(byId.get(w.player_id).team_id)).map((w) => ({ ...w, name: byId.get(w.player_id).name, number: byId.get(w.player_id).number, team_id: byId.get(w.player_id).team_id }));
      return {
        tiles: [
          { label: "Messages sent", value: String(m.sent), accent: "cyan", foot: `To players and families in ${period}` },
          { label: "Read", value: pct(m.reads, m.recipients), accent: "green", foot: `${m.reads} of ${m.recipients} recipients` },
          { label: "Waiting on you", value: String(rows.length), unit: "replies", accent: "orange", foot: rows.length ? "Answer on the Messages page" : "All caught up" },
        ],
        sections: [{ key: "waiting", title: "Family replies waiting for an answer", note: "The latest word in these threads is from the family. Answer them on the Messages page.", columns: [playerCol, teamCol, { key: "by_name", label: "From" }, { key: "body", label: "Reply" }, { key: "created_at", label: "When", fmt: (v) => isoDay(v) }], rows, sort: { key: "created_at", dir: 1 }, empty: "No replies waiting." }],
        actions: [el("button", { type: "button", className: "btn", onClick: () => go("messages") }, shellIcon("mail", "ico"), "Open Messages")],
      };
    }
    return { tiles: [], sections: [] };
  }

  function cellText(col, row) {
    if (col.csv) return col.csv(row);
    const raw = row[col.key] !== undefined ? row[col.key] : col.value ? col.value(row) : "";
    if (col.fmt) {
      const out = col.fmt(row[col.key], row);
      if (typeof out === "string") return out;
      if (out && out.textContent !== undefined) return out.textContent;
    }
    return raw === null || raw === undefined ? "" : String(raw);
  }

  function sortRows(section) {
    const s = rep.sort[section.key] || section.sort;
    if (!s) return section.rows;
    const col = section.columns.find((c) => c.key === s.key);
    if (!col) return section.rows;
    const val = (r) => {
      const v = col.value ? col.value(r) : r[col.key];
      return v === "" || v === undefined ? null : v;
    };
    return [...section.rows].sort((a, b) => {
      const x = val(a);
      const y = val(b);
      if (x === null && y === null) return 0;
      if (x === null) return 1;
      if (y === null) return -1;
      const cmp = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
      return cmp * s.dir || String(a.name || "").localeCompare(String(b.name || ""));
    });
  }

  function downloadCsv(name, section) {
    const esc = (v) => {
      const text = String(v ?? "");
      return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
    };
    const lines = [section.columns.map((c) => esc(c.label)).join(",")].concat(sortRows(section).map((r) => section.columns.map((c) => esc(cellText(c, r))).join(",")));
    const url = URL.createObjectURL(new Blob([lines.join("\r\n") + "\r\n"], { type: "text/csv" }));
    const a = el("a", { href: url, download: `${name}.csv` });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const TREND_COLORS = ["#0ea5e9", "#f97316", "#22c55e", "#a855f7", "#ef4444", "#eab308", "#14b8a6", "#ec4899"];
  const REPORT_SORT_KEY = /^[a-z0-9_]{1,40}$/;

  function trendDay(iso) {
    return new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }

  function niceStep(span) {
    if (span <= 0) return 1;
    const mag = 10 ** Math.floor(Math.log10(span / 4));
    return [1, 2, 2.5, 5, 10].map((m) => m * mag).find((n) => n * 4 >= span);
  }

  function lineChart(chart) {
    const W = 640;
    const H = 220;
    const L = 40;
    const R = 24;
    const T = 12;
    const B = 26;
    const xs = (chart.series[0] || { points: [] }).points.map((p) => p.x);
    const values = chart.series.flatMap((s) => s.points.map((p) => p.y)).filter((v) => v !== null && v !== undefined);
    const top = values.length ? Math.max(...values) : 1;
    let lo = chart.min !== undefined ? chart.min : values.length ? Math.min(...values) : 0;
    if (chart.floor && values.length) lo = Math.max(0, Math.floor(Math.min(...values) - 0.5));
    let hi = chart.max !== undefined ? chart.max : Math.max(top, lo + 1);
    const tick = niceStep(hi - lo);
    if (chart.max === undefined) hi = lo + Math.ceil((hi - lo) / tick) * tick;
    const x = (i) => L + (xs.length < 2 ? (W - L - R) / 2 : (i * (W - L - R)) / (xs.length - 1));
    const y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
    const every = Math.max(1, Math.ceil(xs.length / 6));
    const ticks = [];
    for (let v = lo; v <= hi + 1e-9; v += tick) ticks.push(v);
    return svgEl(
      "svg",
      { viewBox: `0 0 ${W} ${H}`, class: "rep-chart-svg", role: "img", "aria-label": chart.title },
      ticks.map((v) =>
        svgEl("g", { class: "rep-chart-grid" }, svgEl("line", { x1: L, x2: W - R, y1: y(v), y2: y(v) }), svgEl("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end" }, chart.fmt(v))),
      ),
      xs.map((d, i) => ((xs.length - 1 - i) % every === 0 ? svgEl("text", { class: "rep-chart-x", x: x(i), y: H - 6, "text-anchor": "middle" }, trendDay(d)) : null)),
      chart.series.map((s) => {
        let path = "";
        let pen = false;
        s.points.forEach((p, i) => {
          if (p.y === null || p.y === undefined) {
            pen = false;
            return;
          }
          path += `${pen ? "L" : "M"}${x(i).toFixed(1)} ${y(p.y).toFixed(1)} `;
          pen = true;
        });
        return svgEl(
          "g",
          { class: "rep-chart-line" },
          svgEl("path", { d: path.trim(), stroke: s.color }),
          s.points.map((p, i) =>
            p.y === null || p.y === undefined ? null : svgEl("circle", { cx: x(i), cy: y(p.y), r: 3, fill: s.color }, svgEl("title", {}, `${s.label}, ${trendDay(p.x)}: ${chart.fmt(p.y)}`)),
          ),
        );
      }),
    );
  }

  function chartBody(chart) {
    const shown = chart.series.filter((s) => s.points.some((p) => p.y !== null && p.y !== undefined));
    if (!shown.length) return el("p", { className: "empty" }, chart.empty || "Nothing to chart yet.");
    return [
      lineChart({ ...chart, series: shown }),
      el("ul", { className: "rep-legend" }, shown.map((s) => el("li", {}, el("span", { className: "rep-swatch", style: `background:${s.color}` }), s.label))),
    ];
  }

  function chartCard(chart) {
    return el(
      "section",
      { className: "card rep-section rep-chart" },
      el("div", { className: "card-head" }, el("div", {}, el("h2", {}, chart.title), chart.note ? el("p", { className: "meta" }, chart.note) : null)),
      chartBody(chart),
    );
  }

  function buildTrendsReport(d) {
    const teams = ((d.trends && d.trends.teams) || []).filter((t) => teamSelected(t.team_id));
    const step = (d.trends && d.trends.step) || 7;
    const every = step === 1 ? "day" : step === 7 ? "week" : "30 days";
    const series = (pick) => teams.map((t, i) => ({ label: teamShort(t.team_id), color: TREND_COLORS[i % TREND_COLORS.length], points: t.points.map((p) => ({ x: p.end, y: pick(p) })) }));
    const points = teams.flatMap((t) => t.points);
    const first = (t) => t.points.find((p) => p.avg !== null);
    const last = (t) => [...t.points].reverse().find((p) => p.avg !== null);
    const now = mean(teams.map((t) => (last(t) || {}).avg ?? null));
    const then = mean(teams.map((t) => (first(t) || {}).avg ?? null));
    const start = teams.length && teams[0].points.length ? teams[0].points[0].end : "";
    const events = points.reduce((n, p) => n + p.events, 0);
    const rates = points.filter((p) => p.attendance !== null);
    const yes = rates.length ? rates.reduce((n, p) => n + p.attendance * p.events, 0) / Math.max(1, rates.reduce((n, p) => n + p.events, 0)) : null;
    const change = now !== null && then !== null ? now - then : null;
    const rows = teams.flatMap((t) => t.points.map((p) => ({ ...p, team_id: t.team_id, name: teamShort(t.team_id) })));
    const fmtYes = (v) => (v === null || v === undefined ? "—" : `${Math.round(v)}%`);
    return {
      tiles: [
        { label: "Avg rating now", value: fmtScore(now), unit: "/ 5", accent: "green", foot: change === null ? "No ratings yet" : `${change > 0.04 ? "Up" : change < -0.04 ? "Down" : "Steady"} ${Math.abs(change).toFixed(1)} since ${trendDay(start)}` },
        { label: "Said yes", value: yes === null ? "—" : `${Math.round(yes * 100)}%`, accent: "purple", foot: `${plural(events, "event")} held` },
        { label: "Ratings logged", value: String(points.reduce((n, p) => n + p.ratings, 0)), accent: "orange", foot: `${plural(points.reduce((n, p) => n + p.notes, 0), "note")}` },
        { label: "Teams", value: String(teams.length), accent: "cyan", foot: `One point per ${every}` },
      ],
      charts: [
        { key: "avg", title: "Average rating", note: `Each team's average skill rating at the end of each ${every}.`, series: series((p) => p.avg), floor: true, max: 5, fmt: (v) => Number(v).toFixed(1), empty: "No ratings in this period yet." },
        { key: "attendance", title: "Said yes", note: `Share of players who said yes to the practices, games and events held each ${every}.`, series: series((p) => (p.attendance === null ? null : p.attendance * 100)), min: 0, max: 100, fmt: fmtYes, empty: "No events held in this period." },
        { key: "activity", title: "Ratings & notes logged", note: `Ratings and notes coaches logged each ${every}.`, series: series((p) => p.ratings + p.notes), min: 0, fmt: (v) => String(Math.round(v)) },
      ],
      sections: [
        {
          key: "trends",
          title: `By ${every}`,
          note: "The numbers behind the charts.",
          columns: [
            { key: "name", label: "Team" },
            { key: "end", label: step === 1 ? "Day" : "Ending", fmt: (v) => trendDay(v) },
            { key: "avg", label: "Avg rating", num: true, fmt: fmtScore },
            { key: "attendance", label: "Said yes", num: true, fmt: (v) => (v === null ? "—" : `${Math.round(v * 100)}%`) },
            { key: "events", label: "Events", num: true },
            { key: "ratings", label: "Ratings", num: true },
            { key: "rated", label: "Players rated", num: true },
            { key: "notes", label: "Notes", num: true },
          ],
          rows,
          empty: "No teams selected.",
        },
      ],
    };
  }

  function seasonDelta(v, show) {
    if (v === null || v === undefined || Number.isNaN(v)) return el("span", { className: "meta" }, "—");
    if (Math.abs(v) < 1e-9) return el("span", { className: "rep-flat" }, "Same");
    return el("span", { className: v > 0 ? "rep-up" : "rep-down" }, `${v > 0 ? "+" : "\u2212"}${show(Math.abs(v))}`);
  }

  function buildSeasonReport(d) {
    const list = (d.seasons || []).filter((s) => teamSelected(s.team_id));
    const count = (v) => String(v);
    const share = (v) => (v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`);
    const metrics = [
      ["Players", (m) => m.players, count, count],
      ["Avg rating", (m) => m.avg, fmtScore, (v) => v.toFixed(1)],
      ["Ratings logged", (m) => m.ratings, count, count],
      ["Notes logged", (m) => m.notes, count, count],
      ["Events held", (m) => m.events, count, count],
      ["Said yes", (m) => m.attendance, share, (v) => `${Math.round(v * 100)} pts`],
      ["Money raised", (m) => m.raised, reportMoney, reportMoney],
    ];
    const stats = [
      ["Games played", "gp", count, count],
      ["Batting average", "avg", fmtRate, fmtRate],
      ["On-base %", "obp", fmtRate, fmtRate],
      ["OPS", "ops", fmtRate, fmtRate],
      ["Hits", "h", count, count],
      ["Home runs", "hr", count, count],
      ["RBI", "rbi", count, count],
      ["Stolen bases", "sb", count, count],
      ["Fielding %", "fpct", fmtRate, fmtRate],
    ];
    const sections = list.map((s, i) => {
      const rows = metrics.map(([metric, pick, show, diff]) => ({ metric, then: pick(s.previous), now: pick(s.current), show, diff }));
      if ((s.previous.stats.gp || 0) + (s.current.stats.gp || 0)) {
        stats.forEach(([metric, key, show, diff]) => rows.push({ metric, then: s.previous.stats[key], now: s.current.stats[key], show, diff }));
      }
      rows.forEach((r) => (r.change = typeof r.then === "number" && typeof r.now === "number" ? r.now - r.then : null));
      const gone = s.departed.length;
      return {
        key: `season${i}`,
        title: `${s.team_label} vs ${s.prev_label}`,
        note: `New season started ${isoDay(s.switched_at)}. ${plural(s.returning.length, "player")} came back, ${s.new} new${gone ? `, ${gone} didn't return (${s.departed.join(", ")})` : ""}.`,
        columns: [
          { key: "metric", label: "" },
          { key: "then", label: "Last season", num: true, fmt: (v, r) => r.show(v) },
          { key: "now", label: "This season", num: true, fmt: (v, r) => r.show(v) },
          { key: "change", label: "Change", num: true, fmt: (v, r) => seasonDelta(v, r.diff) },
        ],
        rows,
      };
    });
    if (!list.length) {
      return {
        tiles: [],
        sections: [{ key: "season", title: "Seasons", columns: [], rows: [], empty: "No past seasons yet. When a team starts a new season (Teams → New season), this report compares it with the season before." }],
      };
    }
    const returning = list.flatMap((s) => s.returning.map((p) => ({ ...p, team_id: s.team_id })));
    const before = list.reduce((n, s) => n + s.previous.players, 0);
    const avgMove = mean(list.map((s) => (s.current.avg !== null && s.previous.avg !== null ? s.current.avg - s.previous.avg : null)));
    const yesNow = mean(list.map((s) => s.current.attendance));
    const yesThen = mean(list.map((s) => s.previous.attendance));
    sections.push({
      key: "returning",
      title: "Returning players",
      note: "Each player's average rating at the end of last season and now.",
      columns: [
        playerCol,
        teamCol,
        { key: "then", label: "Last season", num: true, fmt: fmtScore },
        { key: "now", label: "Now", num: true, fmt: fmtScore },
        { key: "change", label: "Change", num: true, fmt: fmtChange },
      ],
      rows: returning,
      sort: { key: "change", dir: -1 },
      empty: "No players came back from last season.",
    });
    return {
      tiles: [
        { label: "Teams compared", value: String(list.length), accent: "cyan", foot: list.map((s) => s.team_label).join(", ") },
        { label: "Came back", value: pct(returning.length, before), accent: "green", foot: `${returning.length} of ${plural(before, "player")}` },
        { label: "Avg rating change", value: avgMove === null ? "—" : `${avgMove > 0 ? "+" : ""}${avgMove.toFixed(1)}`, accent: "orange", foot: "This season vs last" },
        { label: "Said yes", value: share(yesNow), accent: "purple", foot: `Last season ${share(yesThen)}` },
      ],
      sections,
    };
  }

  function currentReportView(def, built) {
    const sort = {};
    ((built && built.sections) || []).forEach((sec) => {
      const pick = rep.sort[sec.key];
      if (pick && REPORT_SORT_KEY.test(pick.key)) sort[sec.key] = pick;
    });
    return { report: def.id, days: rep.days, team_ids: [...shell.teamSel], sort };
  }

  function appliedSaved(def) {
    return ((rep.data && rep.data.saved) || []).find((v) => v.id === rep.savedId && v.report === def.id) || null;
  }

  function saveViewButton(def) {
    if (!canContent()) return null;
    return el(
      "button",
      {
        type: "button",
        className: "btn",
        "aria-expanded": String(Boolean(rep.saving)),
        onClick: () => {
          rep.saving = rep.saving ? null : { name: (appliedSaved(def) || {}).name || "", error: "", busy: false };
          renderReports();
          if (rep.saving) requestAnimationFrame(() => document.querySelector(".rep-save-bar input")?.focus());
        },
      },
      menuIcon("pin"),
      "Save view",
    );
  }

  function savedTeamsText(ids) {
    return ids && ids.length ? ids.map((t) => teamShort(t)).join(", ") : "All teams";
  }

  function saveViewBar(def, built) {
    const form = rep.saving;
    if (!form) return null;
    const current = appliedSaved(def);
    const submit = async (asNew) => {
      const name = form.name.trim();
      if (!name) {
        form.error = "Give this view a name.";
        renderReports();
        return;
      }
      form.busy = true;
      form.error = "";
      renderReports();
      try {
        const body = JSON.stringify({ name, ...currentReportView(def, built) });
        const saved = current && !asNew
          ? await request(`/api/reports/saved/${encodeURIComponent(current.id)}`, { method: "PUT", body })
          : await request("/api/reports/saved", { method: "POST", body });
        rep.data.saved = [...(rep.data.saved || []).filter((v) => v.id !== saved.id), saved].sort((a, b) => a.name.localeCompare(b.name));
        rep.savedId = saved.id;
        rep.saving = null;
        rep.status = `Saved \u201c${saved.name}\u201d. It's under Saved reports on the Reports page.`;
      } catch (error) {
        form.busy = false;
        form.error = error.message;
      }
      renderReports();
    };
    return el(
      "form",
      { className: "card rep-save-bar", onSubmit: (e) => { e.preventDefault(); submit(!current); } },
      el(
        "div",
        { className: "rep-save-row" },
        el("label", {}, "Name", el("input", { type: "text", maxlength: "80", required: true, value: form.name, placeholder: "e.g. 12U attendance, last 90 days", onInput: (e) => (form.name = e.target.value) })),
        el(
          "div",
          { className: "row" },
          el("button", { type: "submit", className: "btn btn-primary", disabled: form.busy }, current ? "Update" : "Save"),
          current ? el("button", { type: "button", className: "btn", disabled: form.busy, onClick: () => submit(true) }, "Save as new") : null,
          el("button", { type: "button", className: "btn", onClick: () => { rep.saving = null; renderReports(); } }, "Cancel"),
        ),
      ),
      el("p", { className: "meta" }, `Saves ${def.title} with ${def.noPeriod ? "" : `${periodLabel(rep.days)}, `}${savedTeamsText([...shell.teamSel])} and the column sort. Everyone on staff can open it.`),
      form.error ? el("p", { className: "form-error", role: "alert" }, form.error) : null,
    );
  }

  function applySavedReport(view) {
    const known = new Set(shell.teams.map((t) => t.id));
    const ids = (view.team_ids || []).filter((t) => known.has(t));
    rep.open = view.report;
    rep.savedId = view.id;
    rep.saving = null;
    rep.status = "";
    Object.assign(rep.sort, view.sort || {});
    if (view.days && view.days !== rep.days) {
      rep.days = view.days;
      rep.cache = {};
      if (rep.preview) rep.preview.report = null;
      loadReports();
    }
    setTeamSel(ids.length === shell.teams.length ? [] : ids);
    if (shell.view === "reports") renderReports();
    window.scrollTo(0, 0);
  }

  async function deleteSavedReport(view) {
    if (!window.confirm(`Delete the saved report \u201c${view.name}\u201d?`)) return;
    try {
      await request(`/api/reports/saved/${encodeURIComponent(view.id)}`, { method: "DELETE" });
      rep.data.saved = (rep.data.saved || []).filter((v) => v.id !== view.id);
      if (rep.savedId === view.id) rep.savedId = "";
      renderReports();
    } catch (error) {
      showError(error.message);
    }
  }

  function savedReportsSection(visible) {
    const list = ((rep.data && rep.data.saved) || []).filter((v) => visible.some((r) => r.id === v.report));
    if (!list.length) return null;
    return el(
      "section",
      { className: "rep-group" },
      el("div", { className: "rep-group-head" }, el("h2", {}, "Saved reports"), el("p", { className: "meta" }, "Reports your staff saved with their period, teams and sort.")),
      el(
        "div",
        { className: "card rep-saved-list" },
        list.map((v) => {
          const def = REPORTS.find((r) => r.id === v.report);
          const bits = [def.title, def.noPeriod ? null : (REPORT_PERIODS.find(([n]) => n === v.days) || [0, `${v.days} days`])[1], savedTeamsText(v.team_ids)].filter(Boolean);
          return el(
            "div",
            { className: "rep-saved-row" },
            el(
              "button",
              { type: "button", className: "rep-saved-open", onClick: () => applySavedReport(v) },
              el("span", { className: "rep-tile-icon" }, shellIcon(def.icon, "ico")),
              el("span", { className: "rep-tile-text" }, el("strong", {}, v.name), el("span", { className: "meta" }, bits.join(" · "))),
            ),
            canContent() ? el("button", { type: "button", className: "btn btn-sm btn-ghost", title: "Delete", "aria-label": `Delete ${v.name}`, onClick: () => deleteSavedReport(v) }, menuIcon("delete")) : null,
          );
        }),
      ),
    );
  }

  function reportStatus() {
    const status = rep.status ? el("p", { className: "meta store-note", role: "status" }, rep.status) : null;
    rep.status = "";
    return status;
  }

  function savedTag(def) {
    const current = appliedSaved(def);
    return current ? el("p", { className: "meta rep-saved-tag" }, menuIcon("pin"), "Saved report: ", el("strong", {}, current.name)) : null;
  }

  function reportTable(section, slug) {
    const current = rep.sort[section.key] || section.sort || {};
    const rows = sortRows(section);
    return el(
      "section",
      { className: "card rep-section" },
      el(
        "div",
        { className: "card-head" },
        el("div", {}, el("h2", {}, section.title), section.note ? el("p", { className: "meta" }, section.note) : null),
        rows.length ? el("button", { type: "button", className: "btn btn-sm rep-csv", onClick: () => downloadCsv(`${slug}-${section.key}`, section) }, shellIcon("download", "ico ico-sm"), "CSV") : null,
      ),
      rows.length
        ? el(
            "div",
            { className: "rep-scroll" },
            el(
              "table",
              { className: "dir-table rep-table" },
              el(
                "thead",
                {},
                el(
                  "tr",
                  {},
                  section.columns.map((c) =>
                    el(
                      "th",
                      { className: c.num ? "num" : "", "aria-sort": current.key === c.key ? (current.dir > 0 ? "ascending" : "descending") : "none" },
                      el(
                        "button",
                        {
                          type: "button",
                          className: "rep-sort",
                          onClick: () => {
                            const same = current.key === c.key;
                            rep.sort[section.key] = { key: c.key, dir: same ? -current.dir : c.num ? -1 : 1 };
                            renderReports();
                          },
                        },
                        c.label,
                        current.key === c.key ? (current.dir > 0 ? " \u25B4" : " \u25BE") : "",
                      ),
                    ),
                  ),
                ),
              ),
              el(
                "tbody",
                {},
                rows.map((r) =>
                  el(
                    "tr",
                    {},
                    section.columns.map((c) => {
                      const out = c.fmt ? c.fmt(r[c.key], r) : r[c.key] !== undefined ? r[c.key] : c.value ? c.value(r) : "";
                      return el("td", { className: c.num ? "num" : "" }, out === null || out === undefined || out === "" ? "—" : typeof out === "number" ? String(out) : out);
                    }),
                  ),
                ),
              ),
            ),
          )
        : el("p", { className: "empty" }, section.empty || "Nothing to show."),
    );
  }

  function periodChips(current, onPick) {
    return el(
      "div",
      { className: "chips", role: "group", "aria-label": "Report period" },
      REPORT_PERIODS.map(([days, label]) =>
        el("button", { type: "button", className: "chip" + (current === days ? " on" : ""), "aria-pressed": String(current === days), onClick: () => onPick(days) }, label),
      ),
    );
  }

  function pickReportDays(days) {
    if (rep.days === days) return;
    rep.days = days;
    rep.cache = {};
    if (rep.preview) rep.preview.report = null;
    loadReports();
    renderReports();
  }

  function renderReports() {
    if (isPlayerView()) {
      renderMyReport();
      return;
    }
    if (!rep.data && !rep.loading && !rep.error) loadReports();
    const def = REPORTS.find((r) => r.id === rep.open);
    if (def && def.family && rep.data && !rep.data.family_view) rep.open = "";
    if (!rep.data) {
      fill(pageView, pageTop("Reports", []), el("section", { className: "card" }, el("p", { className: rep.error ? "form-error" : "empty" }, rep.error || "Loading reports…")));
      return;
    }
    if (!def || rep.open === "") {
      renderReportCatalog();
      return;
    }
    if (def.id === "progress") {
      renderProgressReports(def);
      return;
    }
    if (def.id === "cards") {
      if (!canContent()) {
        openReport("");
        return;
      }
      renderCardsPage();
      return;
    }
    const built = buildReport(def.id);
    const slug = def.id;
    fill(
      pageView,
      pageTop(def.title, [
        el("button", { type: "button", className: "btn", onClick: () => openReport("") }, "All reports"),
        el("button", { type: "button", className: "btn", onClick: () => printReport(def, built) }, shellIcon("printer", "ico"), "Print"),
        saveViewButton(def),
        ...(built.actions || []),
      ]),
      el("p", { className: "meta rep-desc" }, def.desc),
      savedTag(def),
      reportFilters(def),
      saveViewBar(def, built),
      reportStatus(),
      built.tiles.length ? el("div", { className: "kpis rep-kpis" }, built.tiles.map(kpiCard)) : null,
      built.charts ? el("div", { className: "rep-charts" }, built.charts.map(chartCard)) : null,
      built.sections.map((s) => reportTable(s, slug)),
    );
  }

  function reportFilters(def) {
    return el("div", { className: "filters rep-filters" }, def && def.noPeriod ? null : periodChips(rep.days, pickReportDays), teamChips(renderReports), rep.loading ? el("span", { className: "meta" }, "Updating…") : null);
  }

  function openReport(id) {
    rep.open = id;
    rep.status = "";
    rep.saving = null;
    rep.savedId = "";
    if (id === "progress") sched.list = null;
    renderReports();
    window.scrollTo(0, 0);
  }

  function renderReportCatalog() {
    const famView = rep.data && rep.data.family_view;
    const visible = REPORTS.filter((r) => (!r.family || famView) && (!r.content || canContent()));
    fill(
      pageView,
      pageTop("Reports", []),
      el("p", { className: "meta rep-desc" }, "Pick a report. Each one follows the team switcher, can cover the last week up to a year, and prints or downloads as a spreadsheet (CSV)."),
      savedReportsSection(visible),
      REPORT_GROUPS.map(([group, blurb]) => {
        const list = visible.filter((r) => r.group === group);
        if (!list.length) return null;
        return el(
          "section",
          { className: "rep-group" },
          el("div", { className: "rep-group-head" }, el("h2", {}, group), el("p", { className: "meta" }, blurb)),
          el(
            "div",
            { className: "rep-catalog" },
            list.map((r) =>
              el(
                "button",
                { type: "button", className: "rep-tile", title: `${r.title}: ${r.desc}`, onClick: () => openReport(r.id) },
                el("span", { className: "rep-tile-icon" }, shellIcon(r.icon, "ico")),
                el("span", { className: "rep-tile-text" }, el("strong", {}, r.title), el("span", { className: "meta" }, r.desc)),
              ),
            ),
          ),
        );
      }),
    );
  }

  function printReport(def, built) {
    const root = document.getElementById("print-root");
    const teams = reportTeams();
    fill(
      root,
      el(
        "section",
        { className: "sheet-team rep-print" },
        el("h1", {}, def.title),
        el("p", { className: "sheet-meta" }, `${teams.map((t) => t.name).join(", ") || "All teams"} · ${def.noPeriod ? "This season vs last" : periodLabel(rep.days)} · Printed ${new Date().toLocaleDateString(undefined, { month: "long", day: "numeric", year: "numeric" })}`),
        built.tiles.length ? el("p", { className: "rep-print-tiles" }, built.tiles.map((t) => `${t.label}: ${t.value}${t.unit ? ` ${t.unit}` : ""}`).join("   ·   ")) : null,
        (built.charts || []).map((c) => el("div", { className: "rep-print-chart" }, el("h2", {}, c.title), chartBody(c))),
        built.sections.map((s) =>
          el(
            "div",
            {},
            el("h2", {}, s.title),
            s.rows.length
              ? el(
                  "table",
                  {},
                  el("thead", {}, el("tr", {}, s.columns.map((c) => el("th", {}, c.label)))),
                  el("tbody", {}, sortRows(s).map((r) => el("tr", {}, s.columns.map((c) => el("td", {}, cellText(c, r)))))),
                )
              : el("p", {}, s.empty || "Nothing to show."),
          ),
        ),
      ),
    );
    runPrint();
  }

  function runPrint() {
    document.body.classList.add("printing-sheet");
    const done = () => {
      document.body.classList.remove("printing-sheet");
      fill(document.getElementById("print-root"));
      window.removeEventListener("afterprint", done);
    };
    window.addEventListener("afterprint", done);
    const pending = [...document.querySelectorAll("#print-root img")].filter((img) => !img.complete);
    const needsFont = Boolean(document.querySelector("#print-root .rep-eval")) && document.fonts && !document.fonts.check("700 16px Oswald");
    if (!pending.length && !needsFont) {
      window.print();
      return;
    }
    const loaded = pending.map((img) => new Promise((resolve) => {
      img.addEventListener("load", resolve, { once: true });
      img.addEventListener("error", resolve, { once: true });
    }));
    if (needsFont) loaded.push(document.fonts.load("700 16px Oswald").catch(() => {}));
    Promise.race([Promise.all(loaded), new Promise((resolve) => setTimeout(resolve, 4000))]).then(() => window.print());
  }

  async function fetchPlayerReport(pid, days) {
    const key = `${pid}:${days}`;
    if (!rep.cache[key]) rep.cache[key] = request(`/api/players/${encodeURIComponent(pid)}/report?days=${days}`);
    try {
      return await rep.cache[key];
    } catch (error) {
      delete rep.cache[key];
      throw error;
    }
  }

  function renderProgressReports(def) {
    const players = reportPlayers();
    const ids = new Set(players.map((p) => p.id));
    rep.picked = new Set([...rep.picked].filter((id) => ids.has(id)));
    const allOn = players.length && players.every((p) => rep.picked.has(p.id));
    const content = canContent();
    const delivery = state.delivery || { email: false, text: false };
    const anyChannel = delivery.email || delivery.text;
    const count = rep.picked.size;
    const status = rep.status ? el("p", { className: "meta store-note", role: "status" }, rep.status) : null;
    rep.status = "";
    const list = el(
      "div",
      { className: "rep-scroll" },
      el(
        "table",
        { className: "dir-table rep-table rep-pick-table" },
        el(
          "thead",
          {},
          el(
            "tr",
            {},
            el("th", {}, el("input", { type: "checkbox", "aria-label": "Select every player", checked: Boolean(allOn), onChange: (e) => {
              rep.picked = e.target.checked ? new Set(players.map((p) => p.id)) : new Set();
              renderReports();
            } })),
            el("th", {}, "Player"),
            el("th", {}, "Team"),
            el("th", { className: "num" }, "Avg"),
            el("th", { className: "num" }, "Change"),
            el("th", {}, "Last rated"),
            el("th", {}, ""),
          ),
        ),
        el(
          "tbody",
          {},
          players.map((p) =>
            el(
              "tr",
              { className: rep.preview && rep.preview.id === p.id ? "on" : "" },
              el("td", {}, el("input", { type: "checkbox", "aria-label": `Select ${p.name}`, checked: rep.picked.has(p.id), onChange: (e) => {
                if (e.target.checked) rep.picked.add(p.id);
                else rep.picked.delete(p.id);
                renderReports();
              } })),
              el("td", {}, playerCol.fmt(null, p)),
              el("td", {}, teamShort(p.team_id)),
              el("td", { className: "num" }, fmtScore(p.avg)),
              el("td", { className: "num" }, fmtChange(p.change)),
              el("td", { className: "rep-nowrap" }, p.last_rated ? new Date(p.last_rated).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "Never"),
              el("td", { className: "dir-actions" }, el("button", { type: "button", className: "btn btn-sm", onClick: () => previewReport(p.id) }, menuIcon("view"), "Preview")),
            ),
          ),
        ),
      ),
    );
    const sendBox = content
      ? el(
          "section",
          { className: "card rep-send" },
          el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "Send to families"), el("p", { className: "meta" }, "Each family gets their own player's report in Messages (players and parents see it when they sign in). Only coaches and staff see other players' reports."))),
          el(
            "div",
            { className: "form" },
            el("label", {}, "Note from the coach (optional)", el("textarea", { rows: "2", maxlength: "600", placeholder: "e.g. Great first month. Keep working on the drills at home!", value: rep.note, onInput: (e) => (rep.note = e.target.value) })),
            el(
              "label",
              { className: "check-row msg-notify" + (anyChannel ? "" : " disabled") },
              el("input", { type: "checkbox", checked: rep.notify && anyChannel, disabled: !anyChannel, onChange: (e) => (rep.notify = e.target.checked) }),
              el("span", {}, "Also email or text it to families", el("span", { className: "meta msg-notify-note" }, anyChannel ? "Goes to family contacts who opted in." : "Email and texting aren't set up yet.", anyChannel ? null : deliverySetupLink())),
            ),
            el("div", { className: "row modal-actions" }, el("button", { type: "button", className: "btn btn-primary", disabled: !count || rep.sending, onClick: sendReports }, menuIcon("send"), rep.sending ? "Sending…" : count ? `Send ${plural(count, "report")}` : "Pick players to send")),
            rep.sent ? el("p", { className: "rep-send-result" + (rep.sent.ok ? " ok" : " bad"), role: rep.sent.ok ? "status" : "alert" }, rep.sent.text) : null,
          ),
        )
      : null;
    fill(
      pageView,
      pageTop(def.title, [
        el("button", { type: "button", className: "btn", onClick: () => openReport("") }, "All reports"),
        el("button", { type: "button", className: "btn", disabled: !count, onClick: printPicked }, shellIcon("printer", "ico"), count ? `Print ${plural(count, "report")}` : "Print"),
        saveViewButton(def),
      ]),
      el("p", { className: "meta rep-desc" }, def.desc),
      savedTag(def),
      reportFilters(def),
      saveViewBar(def, null),
      status,
      el(
        "div",
        { className: "rep-progress" + (rep.preview ? " has-preview" : "") },
        el("div", { className: "rep-progress-list" }, el("section", { className: "card rep-section" }, el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "Players"), el("p", { className: "meta" }, `${count} of ${players.length} picked`)), el("div", { className: "rep-head-tools" }, reportDesignPicker(renderReports), reportStyleToggle(renderReports), aiBulkButton(count))), aiState.bulk ? el("p", { className: "meta rep-ai-note", role: "status" }, aiState.bulk) : null, players.length ? list : el("p", { className: "empty" }, "No players.")), sendBox, content ? scheduleCard(anyChannel) : null),
        rep.preview ? el("div", { className: "rep-preview" }, rep.preview.report ? reportCard(rep.preview.report, { editable: content, onClose: () => { rep.preview = null; aiState.editing = ""; aiState.pasting = ""; renderReports(); } }) : el("section", { className: "card" }, el("p", { className: "empty" }, rep.preview.error || "Loading report…"))) : null,
      ),
    );
  }

  const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  const sched = { list: null, loading: false, error: "", form: null, busy: "", note: "" };

  async function loadSchedules() {
    sched.loading = true;
    try {
      sched.list = (await request("/api/reports/schedules")).schedules || [];
      sched.error = "";
    } catch (error) {
      sched.list = sched.list || [];
      sched.error = error.message;
    }
    sched.loading = false;
    if (shell.view === "reports" && rep.open === "progress") renderReports();
  }

  function ordinal(n) {
    const tail = n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th";
    return `${n}${tail}`;
  }

  function clockLabel(hhmm) {
    const [h, m] = String(hhmm || "17:00").split(":").map(Number);
    return new Date(2000, 0, 1, h, m).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  }

  function scheduleWhen(item) {
    const at = clockLabel(item.time);
    return item.frequency === "weekly" ? `Every ${WEEKDAYS[item.weekday] || "week"} at ${at}` : `Monthly on the ${ordinal(item.day)} at ${at}`;
  }

  function scheduleStamp(iso) {
    return new Date(iso).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }

  function scheduleForm(item) {
    return {
      id: item ? item.id : "",
      name: item ? item.name : "Monthly progress reports",
      team_ids: new Set(item ? item.team_ids : [...shell.teamSel]),
      frequency: item ? item.frequency : "monthly",
      weekday: item ? item.weekday : 6,
      day: item ? item.day : 1,
      time: item ? item.time : "17:00",
      days: item ? item.days : 30,
      note: item ? item.note : "",
      summary: item ? item.summary : rep.summary,
      design: item ? item.design : rep.design,
      notify_family: item ? item.notify_family : false,
    };
  }

  async function scheduleAction(label, run) {
    sched.busy = label;
    sched.error = "";
    renderReports();
    try {
      await run();
    } catch (error) {
      sched.error = error.message;
    }
    sched.busy = "";
    renderReports();
  }

  function putSchedule(saved) {
    const list = sched.list || [];
    const i = list.findIndex((x) => x.id === saved.id);
    sched.list = i < 0 ? [...list, saved] : list.map((x) => (x.id === saved.id ? saved : x));
  }

  function saveSchedule(anyChannel) {
    const f = sched.form;
    scheduleAction("save", async () => {
      const body = JSON.stringify({
        name: f.name, team_ids: [...f.team_ids], frequency: f.frequency, weekday: Number(f.weekday), day: Number(f.day), time: f.time,
        days: Number(f.days), note: f.note, summary: f.summary, design: f.design, notify_family: Boolean(f.notify_family && anyChannel),
      });
      const saved = f.id
        ? await request(`/api/reports/schedules/${encodeURIComponent(f.id)}`, { method: "PUT", body })
        : await request("/api/reports/schedules", { method: "POST", body });
      putSchedule(saved);
      sched.form = null;
      sched.note = saved.next_run ? `Saved. The next send is ${scheduleStamp(saved.next_run)}.` : "Saved.";
    });
  }

  function runSchedule(item) {
    if (!window.confirm(`Send \u201c${item.name}\u201d now to ${item.players} ${item.players === 1 ? "family" : "families"}?`)) return;
    scheduleAction(`run:${item.id}`, async () => {
      const out = await request(`/api/reports/schedules/${encodeURIComponent(item.id)}/run`, { method: "POST" });
      if (out.schedule) putSchedule(out.schedule);
      if (!out.ok) throw new Error(out.error || "The reports didn't send.");
      sched.note = `Sent ${plural(out.sent, "progress report")}.${out.email || out.text ? ` Also emailing ${plural(out.email, "contact")} and texting ${plural(out.text, "contact")}.` : ""}`;
    });
  }

  function toggleSchedule(item) {
    scheduleAction(`toggle:${item.id}`, async () => {
      putSchedule(await request(`/api/reports/schedules/${encodeURIComponent(item.id)}`, { method: "PUT", body: JSON.stringify({ enabled: !item.enabled }) }));
      sched.note = item.enabled ? `Paused \u201c${item.name}\u201d.` : `\u201c${item.name}\u201d is back on.`;
    });
  }

  function deleteSchedule(item) {
    if (!window.confirm(`Delete the automatic send \u201c${item.name}\u201d?`)) return;
    scheduleAction(`delete:${item.id}`, async () => {
      await request(`/api/reports/schedules/${encodeURIComponent(item.id)}`, { method: "DELETE" });
      sched.list = (sched.list || []).filter((x) => x.id !== item.id);
      if (sched.form && sched.form.id === item.id) sched.form = null;
    });
  }

  function scheduleRow(item) {
    const last = (item.runs || [])[0];
    const busy = Boolean(sched.busy);
    const lastText = !last
      ? "Hasn't sent yet."
      : last.ok
        ? `Last sent ${scheduleStamp(last.at)}: ${plural(last.sent, "report")}${last.kind === "manual" ? " (sent by hand)" : ""}.`
        : `Last try ${scheduleStamp(last.at)} didn't send: ${last.error}`;
    return el(
      "li",
      { className: "rep-sched-row" + (item.enabled ? "" : " off") },
      el(
        "div",
        { className: "rep-sched-text" },
        el("strong", {}, item.name, item.enabled ? null : el("span", { className: "chip-mini" }, "Paused")),
        el("span", { className: "meta" }, [scheduleWhen(item), (REPORT_PERIODS.find(([n]) => n === item.days) || [0, `${item.days} days`])[1], item.team_names.length ? item.team_names.join(", ") : "Every team", plural(item.players, "player")].join(" · ") + (item.notify_family ? " · also emailed or texted" : "")),
        el("span", { className: "meta" }, item.enabled && item.next_run ? `Next: ${scheduleStamp(item.next_run)}` : "Won't send while paused"),
        el("span", { className: "meta" + (last && !last.ok ? " rep-sched-bad" : "") }, lastText),
      ),
      el(
        "div",
        { className: "row rep-sched-actions" },
        el("button", { type: "button", className: "btn btn-sm", disabled: busy || !item.players, onClick: () => runSchedule(item) }, menuIcon("send"), sched.busy === `run:${item.id}` ? "Sending…" : "Send now"),
        el("button", { type: "button", className: "btn btn-sm", disabled: busy, onClick: () => toggleSchedule(item) }, item.enabled ? "Pause" : "Resume"),
        el("button", { type: "button", className: "btn btn-sm", disabled: busy, onClick: () => { sched.form = scheduleForm(item); renderReports(); } }, menuIcon("edit"), "Edit"),
        el("button", { type: "button", className: "btn btn-sm btn-ghost", title: "Delete", "aria-label": `Delete ${item.name}`, disabled: busy, onClick: () => deleteSchedule(item) }, menuIcon("delete")),
      ),
    );
  }

  function scheduleEditor(anyChannel) {
    const f = sched.form;
    const field = (key) => (e) => (f[key] = e.target.value);
    return el(
      "form",
      { className: "form rep-sched-form", onSubmit: (e) => { e.preventDefault(); saveSchedule(anyChannel); } },
      el("label", {}, "Name", el("input", { type: "text", maxlength: "80", value: f.name, onInput: field("name") })),
      shell.teams.length > 1
        ? el(
            "fieldset",
            { className: "rep-sched-teams" },
            el("legend", {}, "Teams ", el("span", { className: "meta" }, "(pick none for every team)")),
            shell.teams.map((t) =>
              el("label", { className: "check-row" }, el("input", { type: "checkbox", checked: f.team_ids.has(t.id), onChange: (e) => (e.target.checked ? f.team_ids.add(t.id) : f.team_ids.delete(t.id)) }), el("span", {}, teamShort(t.id))),
            ),
          )
        : null,
      el(
        "div",
        { className: "rep-sched-grid" },
        el("label", {}, "Repeats", el("select", { onChange: (e) => { f.frequency = e.target.value; renderReports(); } }, [["monthly", "Monthly"], ["weekly", "Weekly"]].map(([v, t]) => el("option", { value: v, selected: f.frequency === v }, t)))),
        f.frequency === "weekly"
          ? el("label", {}, "On", el("select", { onChange: field("weekday") }, WEEKDAYS.map((d, i) => el("option", { value: String(i), selected: Number(f.weekday) === i }, d))))
          : el("label", {}, "On the", el("select", { onChange: field("day") }, Array.from({ length: 28 }, (_, i) => el("option", { value: String(i + 1), selected: Number(f.day) === i + 1 }, ordinal(i + 1))))),
        el("label", {}, "At", el("input", { type: "time", value: f.time, required: true, onInput: field("time") })),
        el("label", {}, "Covers", el("select", { onChange: field("days") }, REPORT_PERIODS.map(([n, t]) => el("option", { value: String(n), selected: Number(f.days) === n }, t)))),
        el("label", {}, "Design", el("select", { onChange: field("design") }, REPORT_DESIGNS.map(([v, t]) => el("option", { value: v, selected: f.design === v }, t)))),
      ),
      el("label", {}, "Note from the coach (optional)", el("textarea", { rows: "2", maxlength: "600", value: f.note, onInput: field("note") })),
      el("label", { className: "check-row" }, el("input", { type: "checkbox", checked: f.summary, onChange: (e) => (f.summary = e.target.checked) }), el("span", {}, "Short written update instead of the stat boxes")),
      el(
        "label",
        { className: "check-row" + (anyChannel ? "" : " disabled") },
        el("input", { type: "checkbox", checked: f.notify_family && anyChannel, disabled: !anyChannel, onChange: (e) => (f.notify_family = e.target.checked) }),
        el("span", {}, "Also email or text it to families", el("span", { className: "meta msg-notify-note" }, anyChannel ? "Goes to family contacts who opted in." : "Email and texting aren't set up yet.", anyChannel ? null : deliverySetupLink())),
      ),
      el(
        "div",
        { className: "row modal-actions" },
        el("button", { type: "button", className: "btn", onClick: () => { sched.form = null; renderReports(); } }, "Cancel"),
        el("button", { type: "submit", className: "btn btn-primary", disabled: Boolean(sched.busy) }, sched.busy === "save" ? "Saving…" : f.id ? "Save changes" : "Start sending"),
      ),
    );
  }

  function scheduleCard(anyChannel) {
    if (sched.list === null && !sched.loading) loadSchedules();
    const note = sched.note;
    sched.note = "";
    const list = sched.list || [];
    return el(
      "section",
      { className: "card rep-send rep-sched" },
      el(
        "div",
        { className: "card-head" },
        el("div", {}, el("h2", {}, "Automatic sends"), el("p", { className: "meta" }, "Send every player's progress report to their family on a schedule, like the 1st of each month. idev has to be running at that time; a send it misses goes out the next time it starts.")),
        sched.form ? null : el("button", { type: "button", className: "btn btn-sm", onClick: () => { sched.form = scheduleForm(null); renderReports(); } }, shellIcon("plus", "ico ico-sm"), "New schedule"),
      ),
      sched.form ? scheduleEditor(anyChannel) : null,
      sched.list === null ? el("p", { className: "meta" }, "Loading…") : list.length ? el("ul", { className: "rep-sched-list" }, list.map(scheduleRow)) : sched.form ? null : el("p", { className: "empty" }, "Nothing scheduled yet."),
      note ? el("p", { className: "rep-send-result ok", role: "status" }, note) : null,
      sched.error ? el("p", { className: "rep-send-result bad", role: "alert" }, sched.error) : null,
    );
  }

  async function previewReport(pid) {
    rep.preview = { id: pid, report: null, error: "" };
    Object.assign(aiState, { editing: "", pasting: "", error: "" });
    renderReports();
    try {
      const report = await fetchPlayerReport(pid, rep.days);
      if (rep.preview && rep.preview.id === pid) rep.preview.report = report;
    } catch (error) {
      if (rep.preview && rep.preview.id === pid) rep.preview.error = error.message;
    }
    if (shell.view === "reports") renderReports();
  }

  async function printPicked() {
    const ids = reportPlayers().filter((p) => rep.picked.has(p.id)).map((p) => p.id);
    if (!ids.length) return;
    try {
      const reports = await Promise.all(ids.map((id) => fetchPlayerReport(id, rep.days)));
      printReportCards(reports);
    } catch (error) {
      showError(error.message);
    }
  }

  function printReportCards(reports) {
    fill(document.getElementById("print-root"), reports.map((r) => el("section", { className: "sheet-team rep-card-print" + (EVAL_DESIGNS.has(rep.design) ? " rep-eval-sheet" : "") }, reportCard(r, { print: true }))));
    runPrint();
  }

  const AI_KEY_HELP = {
    gemini: "Free: sign in at aistudio.google.com/apikey with a Google account and create a key. No card needed. Turn on billing there for paid use, higher limits, and Google not using what you send.",
    groq: "Free: sign up at console.groq.com/keys and create a key.",
    openai: "Create a key at platform.openai.com/api-keys and add a few dollars of credit. A report costs well under a cent.",
    anthropic: "Create a key at console.anthropic.com and add credit. A report costs well under a cent.",
    xai: "Create a key at console.x.ai and add credit.",
    mistral: "Create a key at console.mistral.ai and add credit.",
    deepseek: "Create a key at platform.deepseek.com and add credit.",
  };
  const aiState = { settings: null, loading: null, provider: readStored("idev.aiProvider", ""), busy: "", editing: "", pasting: "", draft: "", prompt: "", note: "", error: "", bulk: "" };
  const aiSettingsModal = document.getElementById("ai-settings-modal");

  function loadAiSettings(force) {
    if (!canContent()) return Promise.resolve(null);
    if (aiState.settings && !force) return Promise.resolve(aiState.settings);
    if (!aiState.loading || force) {
      aiState.loading = request("/api/ai")
        .then((data) => (aiState.settings = data))
        .catch(() => (aiState.settings = { providers: [], default: "" }))
        .finally(() => (aiState.loading = null));
    }
    return aiState.loading;
  }

  function aiProviders() {
    return ((aiState.settings && aiState.settings.providers) || []).filter((p) => p.ready);
  }

  function aiProvider() {
    const all = (aiState.settings && aiState.settings.providers) || [];
    const ready = aiProviders();
    return all.find((p) => p.id === aiState.provider) || ready.find((p) => p.id === (aiState.settings && aiState.settings.default)) || ready[0] || null;
  }

  function aiProviderSelect(provider, busy) {
    const all = (aiState.settings && aiState.settings.providers) || [];
    if (!all.length) return null;
    const option = (p) => el("option", { value: p.id, selected: provider && p.id === provider.id }, p.ready ? p.label : `${p.label} · needs setup`);
    return el(
      "select",
      { "aria-label": "AI to use", disabled: busy, onChange: (e) => { aiState.provider = e.target.value; writeStored("idev.aiProvider", e.target.value); aiState.error = ""; renderReports(); } },
      el("optgroup", { label: "Free" }, all.filter((p) => p.group !== "paid").map(option)),
      el("optgroup", { label: "Paid (API key)" }, all.filter((p) => p.group === "paid").map(option)),
    );
  }

  function aiName(p) {
    return p ? p.label.split(" (")[0] : "AI";
  }

  function rememberAiSummary(pid, days, ai) {
    const apply = (r) => {
      if (r) {
        if (ai) r.ai_summary = ai;
        else delete r.ai_summary;
      }
      return r;
    };
    const key = `${pid}:${days}`;
    if (rep.cache[key]) rep.cache[key] = rep.cache[key].then(apply);
    if (rep.preview && rep.preview.id === pid) apply(rep.preview.report);
  }

  function aiSummaryUrl(pid, action) {
    return `/api/players/${encodeURIComponent(pid)}/report-summary${action ? `/${action}` : ""}`;
  }

  function reportSummaryPanel(r) {
    const pid = r.player.id;
    const ai = r.ai_summary;
    if (!aiState.settings) loadAiSettings().then(() => shell.view === "reports" && renderReports());
    const provider = aiProvider();
    const error = aiState.error ? el("p", { className: "form-error", role: "alert" }, aiState.error) : null;
    if (aiState.editing === pid || aiState.pasting === pid) {
      const pasting = aiState.pasting === pid;
      const box = el("textarea", { rows: "6", maxlength: "1500", placeholder: pasting ? `Paste ${aiName(provider)}'s reply here` : "", value: aiState.draft, onInput: (e) => (aiState.draft = e.target.value) });
      setTimeout(() => box.focus(), 0);
      return el(
        "div",
        { className: "rep-ai-panel form" },
        pasting ? el("p", { className: "meta rep-ai-note" }, aiState.note) : null,
        pasting && aiState.prompt
          ? el("details", { className: "rep-ai-prompt" }, el("summary", {}, "What was sent"), el("pre", {}, aiState.prompt), el("button", { type: "button", className: "btn btn-sm", onClick: async () => { if (await copyText(aiState.prompt)) { aiState.note = "Copied. Paste it into the AI, then paste its reply below."; renderReports(); } } }, menuIcon("copy"), "Copy request"))
          : null,
        el("label", {}, pasting ? "The AI's reply" : "Summary", box),
        error,
        el(
          "div",
          { className: "row rep-ai-actions" },
          el("button", { type: "button", className: "btn btn-primary btn-sm", onClick: () => saveAiSummary(pid, aiState.draft, pasting ? provider && provider.id : "") }, "Save"),
          el("button", { type: "button", className: "btn btn-sm", onClick: () => { aiState.editing = ""; aiState.pasting = ""; aiState.error = ""; renderReports(); } }, "Cancel"),
        ),
      );
    }
    const busy = aiState.busy === pid;
    const needsSetup = provider && !provider.ready;
    return el(
      "div",
      { className: "rep-ai-panel" },
      el("p", { className: "rep-card-summary" + (busy ? " busy" : "") }, busy ? `${aiName(provider)} is writing…` : ai ? ai.text : r.summary),
      el(
        "div",
        { className: "rep-ai-bar" },
        el("span", { className: "meta" }, ai ? (ai.provider_label ? `Written by ${ai.provider_label}${ai.edited ? ", edited by a coach" : ""}` : "Written by a coach") : "Auto-written from the report's numbers"),
        el(
          "div",
          { className: "rep-ai-actions" },
          aiProviderSelect(provider, busy),
          needsSetup
            ? canAdmin()
              ? el("button", { type: "button", className: "btn btn-primary btn-sm", onClick: () => openAiSettings(provider.id) }, `Set up ${aiName(provider)}`)
              : null
            : el("button", { type: "button", className: "btn btn-primary btn-sm", disabled: busy || !provider, onClick: () => writeWithAi(r) }, menuIcon("edit"), ai ? "Rewrite with AI" : "Write with AI"),
          el("button", { type: "button", className: "btn btn-sm", disabled: busy, onClick: () => { aiState.editing = pid; aiState.pasting = ""; aiState.draft = ai ? ai.text : r.summary; aiState.error = ""; renderReports(); } }, "Edit"),
          ai ? el("button", { type: "button", className: "btn btn-sm", disabled: busy, title: "Go back to the paragraph written from the numbers", onClick: () => saveAiSummary(pid, "", "") }, "Use auto summary") : null,
          canAdmin() ? el("button", { type: "button", className: "btn btn-sm", onClick: openAiSettings }, "AI settings") : null,
        ),
      ),
      needsSetup && !canAdmin() ? el("p", { className: "meta rep-ai-note" }, `${aiName(provider)} needs a key. Ask an admin to add it under AI settings.`) : null,
      error,
    );
  }

  async function writeWithAi(r) {
    const p = aiProvider();
    if (!p) return;
    const pid = r.player.id;
    aiState.error = "";
    if (p.kind === "chat") {
      const tab = window.open("about:blank", "_blank");
      try {
        const { prompt } = await request(aiSummaryUrl(pid, "prompt"), { method: "POST", body: JSON.stringify({ days: rep.days }) });
        const copied = await copyText(prompt);
        const prefill = p.url.includes("{q}");
        if (tab) {
          tab.opener = null;
          tab.location.href = prefill ? p.url.replace("{q}", encodeURIComponent(prompt)) : p.url;
        }
        Object.assign(aiState, { pasting: pid, editing: "", draft: "", prompt });
        aiState.note = prefill
          ? `${aiName(p)} opened in a new tab with the request filled in. Send it there if it doesn't go by itself, then paste the reply below.`
          : copied
            ? `The request is copied. Paste it into ${aiName(p)} in the new tab, send it, then paste the reply below.`
            : `Copy the request below into ${aiName(p)} in the new tab, send it, then paste the reply here.`;
      } catch (error) {
        if (tab) tab.close();
        aiState.error = error.message;
      }
      renderReports();
      return;
    }
    aiState.busy = pid;
    renderReports();
    try {
      const out = await request(aiSummaryUrl(pid, "generate"), { method: "POST", body: JSON.stringify({ days: rep.days, provider: p.id }) });
      rememberAiSummary(pid, rep.days, out.ai_summary);
    } catch (error) {
      aiState.error = error.message;
    }
    aiState.busy = "";
    if (shell.view === "reports") renderReports();
  }

  async function saveAiSummary(pid, text, provider) {
    try {
      const out = await request(aiSummaryUrl(pid), { method: "PUT", body: JSON.stringify({ days: rep.days, text, provider: provider || "" }) });
      rememberAiSummary(pid, rep.days, out.ai_summary);
      Object.assign(aiState, { editing: "", pasting: "", draft: "", prompt: "", error: "" });
    } catch (error) {
      aiState.error = error.message;
    }
    renderReports();
  }

  function aiBulkButton(count) {
    const p = rep.summary && canContent() ? aiProvider() : null;
    if (!p || p.kind !== "api" || !p.ready) return null;
    return el("button", { type: "button", className: "btn btn-sm", disabled: !count || Boolean(aiState.bulk), title: `Write a summary for each picked player with ${aiName(p)}`, onClick: writeAllWithAi }, menuIcon("edit"), count ? `Write ${count} with AI` : "Write with AI");
  }

  async function writeAllWithAi() {
    const p = aiProvider();
    const ids = reportPlayers().filter((x) => rep.picked.has(x.id)).map((x) => x.id);
    if (!p || !ids.length) return;
    let done = 0;
    let failed = 0;
    let reason = "";
    for (const id of ids) {
      aiState.bulk = `Writing ${done + failed + 1} of ${ids.length} with ${aiName(p)}…`;
      if (shell.view === "reports") renderReports();
      try {
        const out = await request(aiSummaryUrl(id, "generate"), { method: "POST", body: JSON.stringify({ days: rep.days, provider: p.id }) });
        rememberAiSummary(id, rep.days, out.ai_summary);
        done += 1;
      } catch (error) {
        failed += 1;
        reason = error.message;
      }
    }
    aiState.bulk = "";
    rep.status = `Wrote ${plural(done, "summary")} with ${aiName(p)}.${failed ? ` ${failed} didn't work: ${reason}` : ""}`;
    if (shell.view === "reports") renderReports();
  }

  async function openAiSettings(focus) {
    const s = await loadAiSettings(true);
    if (!s || !s.providers.length) return;
    const select = document.getElementById("ai-default");
    fill(select, s.providers.map((p) => el("option", { value: p.id }, p.label)));
    select.value = s.default;
    const keyed = s.providers.filter((p) => p.needs_key);
    fill(
      document.getElementById("ai-provider-fields"),
      keyed.map((p, i) => [
        p.group !== (keyed[i - 1] || {}).group ? el("h4", { className: "ai-group-head" }, p.group === "paid" ? "Paid AI (API key)" : "Free API keys") : null,
          el(
            "fieldset",
            { className: "store-fieldset", "data-provider": p.id },
            el("legend", {}, p.label, p.has_key ? el("span", { className: "meta" }, " · key saved") : null),
            el("p", { className: "meta" }, AI_KEY_HELP[p.id] || ""),
            el(
              "div",
              { className: "store-grid" },
              el("label", {}, "API key", el("input", { type: "password", "data-field": "key", autocomplete: "off", spellcheck: "false", maxlength: "500", placeholder: p.has_key ? "Saved. Leave blank to keep it" : "" })),
              el("label", {}, "Model ", el("span", { className: "meta" }, "(optional)"), el("input", { "data-field": "model", spellcheck: "false", maxlength: "100", value: p.model, placeholder: p.default_model })),
            ),
            p.has_key ? el("label", { className: "check-row" }, el("input", { type: "checkbox", "data-field": "clear_key" }), el("span", {}, "Remove the saved key")) : null,
          ),
      ]),
    );
    const ollama = s.providers.find((p) => p.id === "ollama") || {};
    document.getElementById("ai-ollama-enabled").checked = s.ollama_enabled;
    document.getElementById("ai-ollama-url").value = s.ollama_url;
    document.getElementById("ai-ollama-model").value = ollama.model || "";
    document.getElementById("ai-settings-error").classList.add("hidden");
    showDialog(aiSettingsModal);
    const target = typeof focus === "string" ? (focus === "ollama" ? document.getElementById("ai-ollama-enabled") : aiSettingsModal.querySelector(`[data-provider="${focus}"] input[data-field="key"]`)) : null;
    if (target) {
      target.scrollIntoView({ block: "center" });
      target.focus();
    }
  }

  if (aiSettingsModal) {
    document.getElementById("cancel-ai-settings").addEventListener("click", () => hideDialog(aiSettingsModal));
    document.getElementById("ai-settings-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const providers = { ollama: { model: document.getElementById("ai-ollama-model").value.trim() } };
      document.querySelectorAll("#ai-provider-fields [data-provider]").forEach((box) => {
        const item = {};
        box.querySelectorAll("[data-field]").forEach((input) => (item[input.dataset.field] = input.type === "checkbox" ? input.checked : input.value.trim()));
        providers[box.dataset.provider] = item;
      });
      const errorBox = document.getElementById("ai-settings-error");
      try {
        aiState.settings = await request("/api/ai", {
          method: "PUT",
          body: JSON.stringify({
            default: document.getElementById("ai-default").value,
            providers,
            ollama_url: document.getElementById("ai-ollama-url").value.trim(),
            ollama_enabled: document.getElementById("ai-ollama-enabled").checked,
          }),
        });
        hideDialog(aiSettingsModal);
        if (shell.view === "reports") renderReports();
      } catch (error) {
        errorBox.textContent = error.message;
        errorBox.classList.remove("hidden");
      }
    });
  }

  // ----- Player cards -----
  // Cards are drawn as SVG at 750×1050 (2.5×3.5 in at 300 dpi), so the same
  // markup shows on screen, prints at card size and exports to PNG.
  const CARD_W = 750;
  const CARD_H = 1050;
  const CARD_STATS = {
    avg: ["AVG", "Batting avg"], obp: ["OBP", "On-base %"], slg: ["SLG", "Slugging"], ops: ["OPS", "OPS"],
    gp: ["GP", "Games"], ab: ["AB", "At bats"], h: ["H", "Hits"], r: ["R", "Runs"], rbi: ["RBI", "RBI"],
    hr: ["HR", "Home runs"], doubles: ["2B", "Doubles"], triples: ["3B", "Triples"], bb: ["BB", "Walks"],
    so: ["SO", "Strikeouts"], sb: ["SB", "Stolen bases"], fpct: ["FLD%", "Fielding %"],
  };
  const CARD_RATE_KEYS = new Set(["avg", "obp", "slg", "ops", "fpct"]);
  const CARD_BACK_ROWS = [
    ["gp", "ab", "r", "h", "doubles", "triples", "hr", "rbi"],
    ["bb", "so", "sb", "avg", "obp", "slg", "ops", "fpct"],
  ];
  const CARD_TEMPLATES = [
    { id: "lightning", name: "Lightning", accent: "#fb7a35", blurb: "Dark with an orange glow, gold name and a stat bar." },
    { id: "classic", name: "Classic", accent: "#1d4e89", blurb: "Vintage card stock with a team-color border and banner." },
    { id: "clean", name: "Clean", accent: "#0ea5e9", blurb: "Modern and bright, with a bold color band." },
  ];
  const CARD_SOURCES = [
    ["name", "Full name"], ["first_name", "First name"], ["last_name", "Last name"], ["number", "Jersey number"],
    ["position", "Position"], ["team", "Team"], ["sport", "Sport"], ["season", "Season"], ["tagline", "Tagline"],
    ["grad_year", "Class of"], ["photo", "Player photo"],
    ...Object.entries(CARD_STATS).map(([k, [abbr, label]]) => [k, `${label} (${abbr})`]),
  ];
  const cards = { settings: null, loading: null, error: "", selected: "", picked: new Set(), search: "", side: "both", busy: "", note: "", canvaTemplates: null, canvaFields: null, canvaResults: {}, tab: "", saved: {}, sending: false, sendNote: "", sendNotify: false };

  function xmlText(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function cardStatText(key, stats) {
    const v = stats ? stats[key] : null;
    if (v === null || v === undefined || v === "") return "—";
    if (CARD_RATE_KEYS.has(key)) return Number(v) >= 1 ? Number(v).toFixed(3) : Number(v).toFixed(3).replace(/^0/, "");
    return String(Math.round(Number(v)));
  }

  function cardData(p) {
    const s = cards.settings || {};
    const team = teamById(p.team_id) || {};
    const parts = String(p.name || "").trim().split(/\s+/);
    const last = parts.length > 1 ? parts.pop() : "";
    return {
      id: p.id,
      name: p.name || "",
      first: parts.join(" "),
      last,
      number: p.number === null || p.number === undefined || p.number === "" ? "" : String(p.number),
      position: p.position || "",
      position2: p.secondary_position || "",
      team: team.name || "",
      sport: team.sport || "Softball",
      season: s.season || team.year || String(new Date().getFullYear()),
      tagline: (s.taglines || {})[p.id] || "",
      grad: p.grad_year || "",
      stats: p.stats || {},
      photo: p.photo_version ? `/api/players/${encodeURIComponent(p.id)}/photo?full=1&v=${encodeURIComponent(p.photo_version)}` : "",
    };
  }

  function cardSourceValue(d, key) {
    if (key === "name") return d.name;
    if (key === "first_name") return d.first || d.name;
    if (key === "last_name") return d.last;
    if (key === "number") return d.number;
    if (key === "position") return d.position;
    if (key === "team") return d.team;
    if (key === "sport") return d.sport;
    if (key === "season") return d.season;
    if (key === "tagline") return d.tagline;
    if (key === "grad_year") return d.grad;
    if (CARD_STATS[key]) return cardStatText(key, d.stats);
    return "";
  }

  let cardMeasureCtx = null;

  // Measured with the fonts this browser will actually draw the SVG in, since
  // the condensed card font falls back differently on every OS.
  function cardTextWidth(text, size, font) {
    if (!cardMeasureCtx) cardMeasureCtx = document.createElement("canvas").getContext("2d");
    const f = font || {};
    cardMeasureCtx.font = `${f.style || "normal"} ${f.weight || 400} ${size}px ${f.family || SANS}`;
    const str = String(text);
    return cardMeasureCtx.measureText(str).width + (f.spacing || 0) * str.length;
  }

  function fitSize(text, base, width, font) {
    if (!text) return base;
    const w = cardTextWidth(text, base, font);
    if (w <= width) return base;
    const spacing = ((font && font.spacing) || 0) * String(text).length;
    return Math.max(14, Math.floor((base * (width - spacing)) / (w - spacing)));
  }

  function cardTemplateInfo(id) {
    if (id && id.startsWith("custom:")) {
      const custom = ((cards.settings && cards.settings.custom) || []).find((t) => `custom:${t.id}` === id);
      return custom ? { id, name: custom.name, custom } : CARD_TEMPLATES[0];
    }
    return CARD_TEMPLATES.find((t) => t.id === id) || CARD_TEMPLATES[0];
  }

  function cardAccent(info) {
    return (cards.settings && cards.settings.accent) || (brandColorsCustom() ? brand.accent : info.accent) || "#fb7a35";
  }

  function cardTeamColor() {
    return brandColorsCustom() ? mixHex(readableShade(brand.primary, "dark"), "#ffffff", 0.45) : "#38c8f0";
  }

  const CONDENSED = "Impact, 'Haettenschweiler', 'Arial Narrow Bold', 'Oswald', 'Bebas Neue', sans-serif-condensed, sans-serif";
  const SANS = "'Avenir Next', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif";
  const SERIF = "Georgia, 'Times New Roman', serif";

  function photoLayer(d, src, x, y, w, h, clipId, rx) {
    if (!src) {
      return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx || 0}" fill="rgba(255,255,255,0.06)"/>`
        + `<text x="${x + w / 2}" y="${y + h / 2}" text-anchor="middle" font-family="${SANS}" font-size="30" fill="rgba(255,255,255,0.45)">No photo yet</text>`;
    }
    return `<clipPath id="${clipId}"><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx || 0}"/></clipPath>`
      + `<image href="${xmlText(src)}" x="${x}" y="${y}" width="${w}" height="${h}" preserveAspectRatio="xMidYMin slice" clip-path="url(#${clipId})"/>`;
  }

  function logoMark(x, y, size, src) {
    return `<svg x="${x}" y="${y}" width="${size}" height="${size * (98 / 92)}" viewBox="0 0 92 98"><image href="${xmlText(src)}" width="300" height="98"/></svg>`;
  }

  function statBar(d, keys, x, y, w, opts) {
    const n = keys.length;
    const col = w / n;
    let out = "";
    keys.forEach((k, i) => {
      const cx = x + col * i + col / 2;
      const label = CARD_STATS[k][1].toUpperCase();
      const value = cardStatText(k, d.stats);
      out += `<text x="${cx}" y="${y}" text-anchor="middle" font-family="${SANS}" font-weight="700" font-size="${fitSize(label, 21, col - 14, { family: SANS, weight: 700, spacing: 1.5 })}" letter-spacing="1.5" fill="${opts.label}">${xmlText(label)}</text>`;
      out += `<text x="${cx}" y="${y + 58}" text-anchor="middle" font-family="${CONDENSED}" font-size="${fitSize(value, 58, col - 14, { family: CONDENSED })}" fill="${opts.value}">${xmlText(value)}</text>`;
      if (i && opts.divider) out += `<line x1="${x + col * i}" y1="${y - 22}" x2="${x + col * i}" y2="${y + 66}" stroke="${opts.divider}" stroke-width="2"/>`;
    });
    return out;
  }

  function lightningFront(d, a, img) {
    const keys = (cards.settings && cards.settings.stats) || ["hr", "avg", "rbi", "sb"];
    const lastSize = fitSize((d.last || d.first).toUpperCase(), 170, d.number ? 400 : 540, { family: CONDENSED });
    const firstSize = fitSize(d.last ? d.first.toUpperCase() : "", 74, 420, { family: SANS, weight: 900, style: "italic" });
    const top = 560;
    const lastY = top + Math.round(lastSize * 0.9);
    let streaks = "";
    for (let i = 0; i < 26; i++) {
      const x1 = (i * 97) % 760;
      const y1 = 120 + ((i * 53) % 640);
      streaks += `<line x1="${x1}" y1="${y1}" x2="${x1 + 140 + (i % 5) * 30}" y2="${y1 - 60 - (i % 4) * 20}" stroke="${i % 3 ? "#ffb35c" : "#ff4b2b"}" stroke-opacity="${0.18 + (i % 4) * 0.08}" stroke-width="${1 + (i % 3)}"/>`;
    }
    return `<defs>
      <radialGradient id="lg-glow" cx="0.55" cy="0.42" r="0.75"><stop offset="0" stop-color="${a}" stop-opacity="0.85"/><stop offset="0.45" stop-color="#7a1d0c" stop-opacity="0.55"/><stop offset="1" stop-color="#050505"/></radialGradient>
      <linearGradient id="lg-gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff1c4"/><stop offset="0.45" stop-color="#f5b94a"/><stop offset="1" stop-color="#a8641b"/></linearGradient>
      <linearGradient id="lg-silver" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#9aa3b2"/></linearGradient>
      <linearGradient id="lg-fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0.45" stop-color="#000" stop-opacity="0"/><stop offset="0.8" stop-color="#000" stop-opacity="0.75"/><stop offset="1" stop-color="#000" stop-opacity="0.95"/></linearGradient>
      <linearGradient id="lg-frame" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffd27a"/><stop offset="0.5" stop-color="${a}"/><stop offset="1" stop-color="#ffd27a"/></linearGradient>
      <filter id="lg-shadow" x="-10%" y="-10%" width="120%" height="130%"><feDropShadow dx="0" dy="6" stdDeviation="6" flood-color="#000" flood-opacity="0.8"/></filter>
    </defs>
    <rect width="750" height="1050" fill="url(#lg-glow)"/>
    ${streaks}
    ${photoLayer(d, img.photo, 34, 34, 682, 982, "lg-photo", 22)}
    <rect x="34" y="34" width="682" height="982" rx="22" fill="url(#lg-fade)"/>
    <path d="M18 70 L70 18 H680 L732 70 V980 L680 1032 H70 L18 980 Z" fill="none" stroke="url(#lg-frame)" stroke-width="10"/>
    <path d="M34 82 L82 34 H668 L716 82 V968 L668 1016 H82 L34 968 Z" fill="none" stroke="${a}" stroke-opacity="0.7" stroke-width="3"/>
    ${img.logo ? logoMark(58, 58, 92, img.logo) : ""}
    <text x="690" y="88" text-anchor="end" font-family="${SANS}" font-weight="800" font-size="24" letter-spacing="4" fill="#ffd27a">SEASON</text>
    <text x="690" y="132" text-anchor="end" font-family="${CONDENSED}" font-size="48" fill="#ffffff">${xmlText(d.season)}</text>
    <g filter="url(#lg-shadow)" transform="skewX(-8)">
      ${d.last ? `<text x="${150}" y="${top}" font-family="${SANS}" font-weight="900" font-style="italic" font-size="${firstSize}" fill="url(#lg-silver)" stroke="#111" stroke-width="2">${xmlText(d.first.toUpperCase())}</text>` : ""}
      <text x="${140}" y="${lastY}" font-family="${CONDENSED}" font-size="${lastSize}" fill="url(#lg-gold)" stroke="#1a0b02" stroke-width="${Math.max(3, lastSize / 14).toFixed(1)}" stroke-linejoin="round" paint-order="stroke">${xmlText((d.last || d.first).toUpperCase())}</text>
    </g>
    <text x="70" y="${lastY + 42}" font-family="${SANS}" font-weight="800" font-size="30" letter-spacing="2" fill="${cardTeamColor()}">${xmlText(d.team.toUpperCase())}</text>
    ${d.position ? `<rect x="64" y="${lastY + 58}" width="${Math.max(170, d.position.length * 19 + 50)}" height="46" rx="10" fill="#000" fill-opacity="0.55" stroke="#ffd27a" stroke-opacity="0.6"/><text x="${89}" y="${lastY + 90}" font-family="${SANS}" font-weight="800" font-size="26" letter-spacing="2" fill="#fff">${xmlText(d.position.toUpperCase())}</text>` : ""}
    ${d.number ? `<g transform="translate(628 ${lastY - 10})"><path d="M0 -70 L61 -35 V35 L0 70 L-61 35 V-35 Z" fill="#0b0b0b" stroke="url(#lg-frame)" stroke-width="7"/><text y="20" text-anchor="middle" font-family="${CONDENSED}" font-size="${d.number.length > 2 ? 46 : 58}" fill="#fff">#${xmlText(d.number)}</text></g>` : ""}
    <path d="M70 858 H680 L700 878 V950 L680 970 H70 L50 950 V878 Z" fill="#000" fill-opacity="0.72" stroke="url(#lg-frame)" stroke-width="4"/>
    <text x="375" y="850" text-anchor="middle" font-family="${SANS}" font-weight="800" font-size="19" letter-spacing="5" fill="#ffd27a">${xmlText(`${d.season} SEASON STATS`)}</text>
    ${statBar(d, keys, 60, 892, 630, { label: "#cfd6e2", value: "#ffffff", divider: "rgba(255,210,122,0.35)" })}
    ${d.tagline ? `<text x="375" y="1004" text-anchor="middle" font-family="${SANS}" font-weight="900" font-style="italic" font-size="24" letter-spacing="5" fill="#ffd27a">${xmlText(d.tagline.toUpperCase())}</text>` : ""}`;
  }

  function backTable(d, x, y, w, colors) {
    let out = "";
    CARD_BACK_ROWS.forEach((row, r) => {
      const ty = y + r * 150;
      const col = w / row.length;
      const family = colors.font || CONDENSED;
      const fits = row.map((k) => fitSize(cardStatText(k, d.stats), 44, col - 10, { family }));
      const rateSize = Math.min(44, ...row.map((k, i) => (CARD_RATE_KEYS.has(k) ? fits[i] : 44)));
      out += `<rect x="${x}" y="${ty}" width="${w}" height="52" rx="8" fill="${colors.head}"/>`;
      row.forEach((k, i) => {
        const cx = x + col * i + col / 2;
        out += `<text x="${cx}" y="${ty + 35}" text-anchor="middle" font-family="${SANS}" font-weight="800" font-size="22" fill="${colors.headText}">${CARD_STATS[k][0]}</text>`;
        out += `<text x="${cx}" y="${ty + 108}" text-anchor="middle" font-family="${family}" font-size="${CARD_RATE_KEYS.has(k) ? rateSize : fits[i]}" fill="${colors.value}">${xmlText(cardStatText(k, d.stats))}</text>`;
      });
      out += `<line x1="${x}" y1="${ty + 132}" x2="${x + w}" y2="${ty + 132}" stroke="${colors.rule}" stroke-width="2"/>`;
    });
    return out;
  }

  function bioLines(d) {
    return [
      ["Position", [d.position, d.position2].filter(Boolean).join(" / ") || "—"],
      ["Team", d.team || "—"],
      ["Number", d.number ? `#${d.number}` : "—"],
      ["Class of", d.grad || "—"],
    ];
  }

  function lightningBack(d, a, img) {
    const lastSize = fitSize(d.name.toUpperCase(), 92, 620, { family: CONDENSED });
    return `<defs>
      <radialGradient id="lb-glow" cx="0.5" cy="0.25" r="0.9"><stop offset="0" stop-color="${a}" stop-opacity="0.75"/><stop offset="0.5" stop-color="#4a1208" stop-opacity="0.7"/><stop offset="1" stop-color="#050505"/></radialGradient>
      <linearGradient id="lb-frame" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ffd27a"/><stop offset="0.5" stop-color="${a}"/><stop offset="1" stop-color="#ffd27a"/></linearGradient>
      <linearGradient id="lb-gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff1c4"/><stop offset="0.5" stop-color="#f5b94a"/><stop offset="1" stop-color="#a8641b"/></linearGradient>
    </defs>
    <rect width="750" height="1050" fill="url(#lb-glow)"/>
    <path d="M18 70 L70 18 H680 L732 70 V980 L680 1032 H70 L18 980 Z" fill="none" stroke="url(#lb-frame)" stroke-width="10"/>
    ${img.logo ? logoMark(58, 58, 80, img.logo) : ""}
    <text x="690" y="88" text-anchor="end" font-family="${SANS}" font-weight="800" font-size="24" letter-spacing="4" fill="#ffd27a">SEASON</text>
    <text x="690" y="132" text-anchor="end" font-family="${CONDENSED}" font-size="48" fill="#fff">${xmlText(d.season)}</text>
    <text x="375" y="${200 + lastSize * 0.4}" text-anchor="middle" font-family="${CONDENSED}" font-size="${lastSize}" fill="url(#lb-gold)" stroke="#3b1a05" stroke-width="${Math.max(0.6, lastSize / 46).toFixed(1)}">${xmlText(d.name.toUpperCase())}</text>
    <text x="375" y="${250 + lastSize * 0.4}" text-anchor="middle" font-family="${SANS}" font-weight="800" font-size="26" letter-spacing="3" fill="${cardTeamColor()}">${xmlText([d.team, d.number ? `#${d.number}` : ""].filter(Boolean).join("  ·  ").toUpperCase())}</text>
    <rect x="62" y="330" width="626" height="370" rx="18" fill="#000" fill-opacity="0.62" stroke="url(#lb-frame)" stroke-width="3"/>
    <text x="375" y="380" text-anchor="middle" font-family="${SANS}" font-weight="900" font-size="28" letter-spacing="6" fill="#ffd27a">PLAYER STATS</text>
    ${backTable(d, 86, 404, 578, { head: "rgba(251,122,53,0.25)", headText: "#ffd27a", value: "#fff", rule: "rgba(255,210,122,0.25)" })}
    <rect x="62" y="730" width="626" height="230" rx="18" fill="#000" fill-opacity="0.55" stroke="${a}" stroke-opacity="0.5" stroke-width="2"/>
    ${bioLines(d).map(([k, v], i) => `<text x="96" y="${788 + i * 48}" font-family="${SANS}" font-weight="800" font-size="24" letter-spacing="2" fill="#ffd27a">${xmlText(k.toUpperCase())}</text><text x="654" y="${788 + i * 48}" text-anchor="end" font-family="${SANS}" font-weight="700" font-size="28" fill="#fff">${xmlText(v)}</text>`).join("")}
    ${d.tagline ? `<text x="375" y="1004" text-anchor="middle" font-family="${SANS}" font-weight="900" font-style="italic" font-size="24" letter-spacing="5" fill="#ffd27a">${xmlText(d.tagline.toUpperCase())}</text>` : ""}`;
  }

  function classicFront(d, a, img) {
    const nameSize = fitSize(d.name.toUpperCase(), 64, 580, { family: SERIF, weight: 700, spacing: 2 });
    const keys = (cards.settings && cards.settings.stats) || ["hr", "avg", "rbi", "sb"];
    return `<defs>
      <linearGradient id="cl-paper" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f7efda"/><stop offset="1" stop-color="#e8dcbd"/></linearGradient>
      <filter id="cl-shadow"><feDropShadow dx="0" dy="4" stdDeviation="4" flood-opacity="0.35"/></filter>
    </defs>
    <rect width="750" height="1050" fill="url(#cl-paper)"/>
    <rect x="26" y="26" width="698" height="998" rx="18" fill="${a}"/>
    <rect x="46" y="46" width="658" height="958" rx="10" fill="#f7efda"/>
    <rect x="70" y="70" width="610" height="700" fill="#fff" filter="url(#cl-shadow)"/>
    ${photoLayer(d, img.photo, 84, 84, 582, 672, "cl-photo", 0)}
    <text x="375" y="140" text-anchor="middle" font-family="${SERIF}" font-style="italic" font-weight="700" font-size="54" fill="#fff" stroke="${a}" stroke-width="2" paint-order="stroke">${xmlText(d.team)}</text>
    <path d="M40 770 H710 L690 812 L710 854 H40 L60 812 Z" fill="${a}" filter="url(#cl-shadow)"/>
    <text x="375" y="${812 + nameSize * 0.35}" text-anchor="middle" font-family="${SERIF}" font-weight="700" font-size="${nameSize}" letter-spacing="2" fill="#fff">${xmlText(d.name.toUpperCase())}</text>
    <circle cx="640" cy="700" r="62" fill="#c8102e" stroke="#fff" stroke-width="6" filter="url(#cl-shadow)"/>
    <text x="640" y="692" text-anchor="middle" font-family="${SANS}" font-weight="800" font-size="20" fill="#fff">${xmlText(positionAbbr(d.position) || "")}</text>
    <text x="640" y="728" text-anchor="middle" font-family="${SERIF}" font-weight="700" font-size="36" fill="#fff">${d.number ? `#${xmlText(d.number)}` : ""}</text>
    ${statBar(d, keys, 70, 900, 610, { label: "#5b4a2e", value: a, divider: "rgba(91,74,46,0.25)" })}
    <text x="375" y="992" text-anchor="middle" font-family="${SERIF}" font-style="italic" font-size="24" fill="#5b4a2e">${xmlText([d.tagline, `${d.season} ${d.sport}`].filter(Boolean).join("  ·  "))}</text>`;
  }

  function classicBack(d, a) {
    return `<rect width="750" height="1050" fill="#d9c7a0"/>
    <rect x="26" y="26" width="698" height="998" rx="18" fill="none" stroke="${a}" stroke-width="12"/>
    <rect x="60" y="60" width="630" height="120" rx="8" fill="${a}"/>
    <text x="375" y="${118 + 4}" text-anchor="middle" font-family="${SERIF}" font-weight="700" font-size="${fitSize(d.name.toUpperCase(), 52, 600, { family: SERIF, weight: 700 })}" fill="#fff">${xmlText(d.name.toUpperCase())}</text>
    <text x="375" y="160" text-anchor="middle" font-family="${SERIF}" font-style="italic" font-size="26" fill="#f7efda">${xmlText([d.position, d.team].filter(Boolean).join(" · "))}</text>
    ${bioLines(d).map(([k, v], i) => `<text x="80" y="${240 + i * 44}" font-family="'Courier New', Courier, monospace" font-weight="700" font-size="26" fill="#3b2f1c">${xmlText(k.toUpperCase())}:</text><text x="670" y="${240 + i * 44}" text-anchor="end" font-family="'Courier New', Courier, monospace" font-size="28" fill="#1f180c">${xmlText(v)}</text>`).join("")}
    <text x="375" y="460" text-anchor="middle" font-family="${SERIF}" font-weight="700" font-size="30" letter-spacing="4" fill="${a}">${xmlText(`${d.season} SEASON`)}</text>
    ${backTable(d, 70, 490, 610, { head: a, headText: "#fff", value: "#1f180c", rule: "rgba(59,47,28,0.3)", font: "'Courier New', Courier, monospace" })}
    ${d.tagline ? `<text x="375" y="900" text-anchor="middle" font-family="${SERIF}" font-style="italic" font-size="34" fill="#3b2f1c">“${xmlText(d.tagline)}”</text>` : ""}
    <text x="375" y="985" text-anchor="middle" font-family="'Courier New', Courier, monospace" font-size="20" fill="#5b4a2e">${xmlText(`${d.sport.toUpperCase()} · ${d.season}`)}</text>`;
  }

  function cleanFront(d, a, img) {
    const lastSize = fitSize((d.last || d.first).toUpperCase(), 110, 630, { family: CONDENSED });
    const keys = (cards.settings && cards.settings.stats) || ["hr", "avg", "rbi", "sb"];
    return `<rect width="750" height="1050" fill="#f8fafc"/>
    ${photoLayer(d, img.photo, 0, 0, 750, 760, "cn-photo", 0)}
    <path d="M0 690 L750 610 V820 H0 Z" fill="${a}"/>
    <path d="M0 760 L750 690 V1050 H0 Z" fill="#0f172a"/>
    ${d.number ? `<text x="700" y="1010" text-anchor="end" font-family="${CONDENSED}" font-size="300" fill="#fff" fill-opacity="0.07">${xmlText(d.number)}</text>` : ""}
    ${d.last ? `<text x="60" y="790" font-family="${SANS}" font-weight="600" font-size="38" letter-spacing="3" fill="#cbd5e1">${xmlText(d.first.toUpperCase())}</text>` : ""}
    <text x="56" y="${800 + lastSize * 0.85}" font-family="${CONDENSED}" font-size="${lastSize}" fill="#fff">${xmlText((d.last || d.first).toUpperCase())}</text>
    <text x="60" y="${845 + lastSize * 0.85}" font-family="${SANS}" font-weight="700" font-size="26" letter-spacing="2" fill="${a}">${xmlText([d.position, d.team].filter(Boolean).join("  ·  ").toUpperCase())}</text>
    ${d.number ? `<rect x="590" y="40" width="120" height="84" rx="16" fill="#0f172a" fill-opacity="0.8"/><text x="650" y="100" text-anchor="middle" font-family="${CONDENSED}" font-size="54" fill="#fff">#${xmlText(d.number)}</text>` : ""}
    <rect x="40" y="40" width="${Math.max(150, d.season.length * 22 + 40)}" height="52" rx="26" fill="#fff" fill-opacity="0.9"/>
    <text x="${40 + Math.max(150, d.season.length * 22 + 40) / 2}" y="75" text-anchor="middle" font-family="${SANS}" font-weight="800" font-size="24" fill="#0f172a">${xmlText(d.season)}</text>
    ${statBar(d, keys, 40, 958, 670, { label: "#94a3b8", value: "#fff", divider: "rgba(148,163,184,0.25)" })}
    ${d.tagline ? `<text x="690" y="${845 + lastSize * 0.85}" text-anchor="end" font-family="${SANS}" font-style="italic" font-weight="700" font-size="24" fill="#e2e8f0">${xmlText(d.tagline)}</text>` : ""}`;
  }

  function cleanBack(d, a) {
    const numW = d.number ? cardTextWidth(d.number, 140, { family: CONDENSED }) + 30 : 0;
    return `<rect width="750" height="1050" fill="#f8fafc"/>
    <rect width="750" height="230" fill="${a}"/>
    <text x="60" y="120" font-family="${CONDENSED}" font-size="${fitSize(d.name.toUpperCase(), 80, 640 - numW, { family: CONDENSED })}" fill="#fff">${xmlText(d.name.toUpperCase())}</text>
    <text x="60" y="180" font-family="${SANS}" font-weight="700" font-size="28" letter-spacing="2" fill="#e0f2fe">${xmlText([d.position, d.team].filter(Boolean).join(" · ").toUpperCase())}</text>
    ${d.number ? `<text x="700" y="170" text-anchor="end" font-family="${CONDENSED}" font-size="140" fill="#fff" fill-opacity="0.9">${xmlText(d.number)}</text>` : ""}
    <text x="60" y="300" font-family="${SANS}" font-weight="800" font-size="26" letter-spacing="4" fill="#0f172a">${xmlText(`${d.season} SEASON STATS`)}</text>
    ${backTable(d, 60, 330, 630, { head: "#0f172a", headText: "#fff", value: "#0f172a", rule: "#e2e8f0" })}
    ${bioLines(d).map(([k, v], i) => `<text x="60" y="${690 + i * 54}" font-family="${SANS}" font-weight="700" font-size="24" letter-spacing="2" fill="#64748b">${xmlText(k.toUpperCase())}</text><text x="690" y="${690 + i * 54}" text-anchor="end" font-family="${SANS}" font-weight="700" font-size="30" fill="#0f172a">${xmlText(v)}</text>`).join("")}
    ${d.tagline ? `<text x="375" y="960" text-anchor="middle" font-family="${SANS}" font-style="italic" font-weight="700" font-size="32" fill="${a}">${xmlText(d.tagline)}</text>` : ""}`;
  }

  function customFront(d, a, img, custom) {
    const keys = (cards.settings && cards.settings.stats) || ["hr", "avg", "rbi", "sb"];
    const design = img.design ? `<image href="${xmlText(img.design)}" width="750" height="1050" preserveAspectRatio="none"/>` : "";
    const lastSize = fitSize((d.last || d.first).toUpperCase(), 120, 610 - (d.number ? cardTextWidth(`#${d.number}`, 84, { family: CONDENSED }) + 30 : 0), { family: CONDENSED });
    const text = `<rect x="0" y="720" width="750" height="330" fill="url(#cu-fade)"/>
      ${d.last ? `<text x="60" y="790" font-family="${SANS}" font-weight="900" font-style="italic" font-size="44" fill="#fff" stroke="#000" stroke-width="1.5">${xmlText(d.first.toUpperCase())}</text>` : ""}
      <text x="56" y="${800 + lastSize * 0.82}" font-family="${CONDENSED}" font-size="${lastSize}" fill="#fff" stroke="#000" stroke-width="2">${xmlText((d.last || d.first).toUpperCase())}</text>
      ${d.number ? `<text x="694" y="${800 + lastSize * 0.82}" text-anchor="end" font-family="${CONDENSED}" font-size="84" fill="${a}" stroke="#000" stroke-width="2">#${xmlText(d.number)}</text>` : ""}
      <text x="60" y="${842 + lastSize * 0.82}" font-family="${SANS}" font-weight="800" font-size="24" letter-spacing="2" fill="#fff">${xmlText([d.position, d.team].filter(Boolean).join("  ·  ").toUpperCase())}</text>
      ${statBar(d, keys, 50, 950, 650, { label: "#e5e7eb", value: "#fff", divider: "rgba(255,255,255,0.25)" })}`;
    const defs = `<defs><linearGradient id="cu-fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity="0"/><stop offset="0.5" stop-color="#000" stop-opacity="0.55"/><stop offset="1" stop-color="#000" stop-opacity="0.8"/></linearGradient></defs>`;
    if (custom.layout === "window") {
      return `${defs}${design}${photoLayer(d, img.photo, 75, 90, 600, 640, "cu-photo", 18)}${text}`;
    }
    return `${defs}<rect width="750" height="1050" fill="#111"/>${photoLayer(d, img.photo, 0, 0, 750, 1050, "cu-photo", 0)}${design}${text}`;
  }

  function positionAbbr(position) {
    return POSITION_ABBR[position] || (position ? position.slice(0, 2).toUpperCase() : "");
  }

  function cardSvgMarkup(d, side, img) {
    const tpl = (cards.settings && cards.settings.template) || "lightning";
    const info = cardTemplateInfo(tpl === "canva" ? "lightning" : tpl);
    const a = cardAccent(info.custom ? { accent: "#fb7a35" } : info);
    let body;
    if (info.custom) body = side === "back" ? lightningBack(d, a, img) : customFront(d, a, img, info.custom);
    else if (info.id === "classic") body = side === "back" ? classicBack(d, a, img) : classicFront(d, a, img);
    else if (info.id === "clean") body = side === "back" ? cleanBack(d, a, img) : cleanFront(d, a, img);
    else body = side === "back" ? lightningBack(d, a, img) : lightningFront(d, a, img);
    return `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 ${CARD_W} ${CARD_H}" width="${CARD_W}" height="${CARD_H}">${body}</svg>`;
  }

  function cardImages(d) {
    const tpl = (cards.settings && cards.settings.template) || "";
    const info = cardTemplateInfo(tpl);
    return {
      photo: d.photo,
      logo: brandLogoUrl(),
      design: info.custom ? `/api/cards/templates/${encodeURIComponent(info.custom.id)}/image?v=${encodeURIComponent(info.custom.version)}` : "",
    };
  }

  let cardUid = 0;

  function cardNode(d, side, cls) {
    const wrap = el("div", { className: "bb-card" + (cls ? ` ${cls}` : ""), role: "img", "aria-label": `${d.name} card, ${side}` });
    // Gradient and clip ids are document-wide, so each copy needs its own or a
    // print copy would point at the hidden on-screen card's defs.
    const uid = `c${++cardUid}`;
    wrap.innerHTML = cardSvgMarkup(d, side, cardImages(d))
      .replace(/\bid="([\w-]+)"/g, `id="$1-${uid}"`)
      .replace(/url\(#([\w-]+)\)/g, `url(#$1-${uid})`);
    return wrap;
  }

  async function urlToDataUrl(url) {
    const res = await fetch(url, { credentials: "same-origin" });
    if (!res.ok) throw new Error("A card image couldn't be loaded.");
    const blob = await res.blob();
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(new Error("A card image couldn't be read."));
      reader.readAsDataURL(blob);
    });
  }

  let cardFontFace = null;

  // An SVG drawn as an image can't see the page's web fonts, so the export
  // carries Oswald inline for machines without Impact.
  function cardFontCss() {
    if (!cardFontFace) {
      cardFontFace = urlToDataUrl("/static/fonts/oswald-latin.woff2")
        .then((data) => `<style>@font-face{font-family:'Oswald';src:url(${data}) format('woff2');font-weight:200 700;}</style>`)
        .catch(() => {
          cardFontFace = null;
          return "";
        });
    }
    return cardFontFace;
  }

  async function cardPngBlob(d, side, scale, type = "image/png") {
    const src = cardImages(d);
    const img = {};
    await Promise.all(Object.entries(src).map(async ([k, url]) => {
      img[k] = url ? await urlToDataUrl(url) : "";
    }));
    const fontCss = await cardFontCss();
    const svg = cardSvgMarkup(d, side, img).replace(/<svg\b[^>]*>/, (open) => open + fontCss);
    const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
    try {
      const image = await new Promise((resolve, reject) => {
        const i = new Image();
        i.onload = () => resolve(i);
        i.onerror = () => reject(new Error("The card couldn't be drawn."));
        i.src = url;
      });
      const canvas = document.createElement("canvas");
      canvas.width = CARD_W * scale;
      canvas.height = CARD_H * scale;
      const ctx = canvas.getContext("2d");
      if (type === "image/jpeg") {
        ctx.fillStyle = "#fff";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
      }
      ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
      return await new Promise((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("The card couldn't be saved."))), type, 0.92));
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  function saveBlob(blob, name) {
    const url = URL.createObjectURL(blob);
    const a = el("a", { href: url, download: name, className: "hidden" });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  function cardFileBase(d) {
    return (d.name || "player").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, "") || "player";
  }

  async function downloadCard(side) {
    const p = cardPlayer();
    if (!p) return;
    const d = cardData(p);
    cards.busy = "download";
    renderCardsPage();
    try {
      const sides = side === "both" ? ["front", "back"] : [side];
      for (const s of sides) saveBlob(await cardPngBlob(d, s, 2), `${cardFileBase(d)}-card-${s}.png`);
      cards.note = `Downloaded ${sides.length === 2 ? "front and back" : `the ${side}`} as PNG (1500 × 2100, 2.5 × 3.5 in at 600 dpi).`;
    } catch (error) {
      cards.note = error.message;
    }
    cards.busy = "";
    renderCardsPage();
  }

  async function sendCardToFamily(p) {
    const d = cardData(p);
    cards.busy = "send";
    renderCardsPage();
    try {
      const front = await cardPngBlob(d, "front", 2, "image/jpeg");
      const back = await cardPngBlob(d, "back", 2, "image/jpeg");
      const res = await fetch(`/api/cards/send/${encodeURIComponent(p.id)}`, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "X-CSRF-Token": state.csrf || "",
          "Content-Type": "application/octet-stream",
          "X-Front-Length": String(front.size),
          "X-Card-Note": encodeURIComponent(cards.sendNote || ""),
          "X-Notify-Family": cards.sendNotify ? "1" : "0",
        },
        body: new Blob([front, back]),
      });
      const out = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(out.error || "The card wasn't sent.");
      const how = out.delivery && (out.delivery.email || out.delivery.text) ? " and emailed or texted to families who opted in" : "";
      cards.note = `Sent ${d.name}'s card to the family in Messages as a PDF${how}.`;
      cards.sending = false;
      cards.sendNote = "";
      loadMessages().catch(() => {});
    } catch (error) {
      cards.note = `Not sent: ${error.message}`;
    }
    cards.busy = "";
    renderCardsPage();
  }

  function cardSendPanel(p) {
    if (!cards.sending || !p) return null;
    const note = el("textarea", { rows: "2", maxlength: "500", placeholder: "e.g. Great season! Print it at 100% for a real-size card.", "aria-label": "Note to the family" });
    note.value = cards.sendNote || "";
    note.addEventListener("input", () => { cards.sendNote = note.value; });
    const channels = state.delivery || {};
    const anyChannel = channels.email || channels.text;
    const notify = el("input", { type: "checkbox", disabled: !anyChannel });
    notify.checked = Boolean(anyChannel && cards.sendNotify);
    notify.addEventListener("change", () => { cards.sendNotify = notify.checked; });
    return el(
      "section",
      { className: "card bb-send" },
      el("div", { className: "card-head" }, el("div", {}, el("h2", {}, `Send ${p.name}'s card to the family`), el("p", { className: "meta" }, "They get it in Messages as a PDF (front and back at real card size) to download or print."))),
      el("label", { className: "form" }, el("span", { className: "meta" }, "Note from the coach (optional)"), note),
      el("label", { className: "check-row" + (anyChannel ? "" : " disabled") }, notify, el("span", {}, "Also email or text families", anyChannel ? null : el("span", { className: "meta" }, " (email and texting aren't set up yet)"))),
      el("div", { className: "row" },
        el("button", { type: "button", className: "btn btn-primary", disabled: Boolean(cards.busy), onClick: () => sendCardToFamily(p) }, menuIcon("send"), cards.busy === "send" ? "Sending…" : "Send card"),
        el("button", { type: "button", className: "btn", onClick: () => { cards.sending = false; renderCardsPage(); } }, "Cancel"),
      ),
    );
  }

  function messageAttachment(m) {
    const a = m.attachment;
    if (!a) return null;
    const url = `/api/messages/${encodeURIComponent(m.id)}/attachment`;
    const size = a.size ? ` · ${Math.max(1, Math.round(a.size / 1024))} KB` : "";
    return el(
      "div",
      { className: "msg-attachment" },
      el("span", { className: "msg-file" }, shellIcon("clipboard", "ico ico-sm"), el("span", {}, a.name || "Attachment", el("span", { className: "meta" }, ` PDF${size}`))),
      el("button", { type: "button", className: "btn btn-sm", onClick: () => previewAttachment(m) }, shellIcon("eye", "ico ico-sm"), "Preview"),
      el("a", { className: "btn btn-sm", href: `${url}?download=1`, download: a.name || "" }, shellIcon("download", "ico ico-sm"), "Download PDF"),
      el("a", { className: "btn btn-sm", href: url, target: "_blank", rel: "noopener" }, shellIcon("printer", "ico ico-sm"), "Open to print"),
    );
  }

  function savedCardUrl(pid, side, download) {
    const saved = cards.saved[pid];
    return `/api/cards/saved/${encodeURIComponent(pid)}/${side}?${download ? "download=1" : `v=${encodeURIComponent((saved && saved.version) || "")}`}`;
  }

  function savedCardDate(saved) {
    return saved && saved.at ? new Date(saved.at).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : "";
  }

  async function uploadSavedCard(p) {
    const d = cardData(p);
    const info = cardTemplateInfo(cards.settings.template);
    const front = await cardPngBlob(d, "front", 2);
    const back = await cardPngBlob(d, "back", 2);
    const res = await fetch(`/api/cards/saved/${encodeURIComponent(p.id)}`, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "X-CSRF-Token": state.csrf || "",
        "Content-Type": "application/octet-stream",
        "X-Front-Length": String(front.size),
        "X-Card-Template": encodeURIComponent(info.id),
        "X-Card-Template-Name": encodeURIComponent(info.name),
        "X-Card-Season": encodeURIComponent(d.season),
      },
      body: new Blob([front, back]),
    });
    const out = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(out.error || "The card didn't save.");
    cards.saved[p.id] = out;
  }

  async function saveCards(list) {
    if (!list.length) return;
    const replacing = list.filter((p) => cards.saved[p.id]);
    if (replacing.length) {
      const msg = list.length === 1
        ? `Replace ${list[0].name}'s card saved ${savedCardDate(cards.saved[list[0].id])}?`
        : `${plural(replacing.length, "player")} already ${replacing.length === 1 ? "has" : "have"} a saved card. Replace ${replacing.length === 1 ? "it" : "them"}?`;
      if (!window.confirm(msg)) return;
    }
    cards.busy = "save";
    let done = 0;
    try {
      for (const p of list) {
        cards.note = list.length > 1 ? `Saving ${done + 1} of ${list.length}…` : "";
        renderCardsPage();
        await uploadSavedCard(p);
        done += 1;
      }
      cards.note = list.length === 1 ? `Saved ${list[0].name}'s card.` : `Saved ${plural(done, "card")}.`;
    } catch (error) {
      cards.note = `${done ? `Saved ${plural(done, "card")}, then: ` : ""}${error.message}`;
    }
    cards.busy = "";
    renderCardsPage();
  }

  async function removeSavedCard(p) {
    if (!window.confirm(`Remove ${p.name}'s saved card? The card above stays as it is.`)) return;
    try {
      await request(`/api/cards/saved/${encodeURIComponent(p.id)}`, { method: "DELETE" });
      delete cards.saved[p.id];
      cards.note = `Removed ${p.name}'s saved card.`;
    } catch (error) {
      cards.note = error.message;
    }
    renderCardsPage();
  }

  function savedCardPanel(p) {
    const saved = p && cards.saved[p.id];
    if (!saved) return null;
    return el(
      "div",
      { className: "bb-saved" },
      el("img", { className: "bb-saved-thumb", src: savedCardUrl(p.id, "front"), alt: `${p.name}'s saved card` }),
      el(
        "div",
        { className: "bb-saved-info" },
        el("strong", {}, "Saved card"),
        el("span", { className: "meta" }, [saved.template_name, saved.season].filter(Boolean).join(" · ")),
        el("span", { className: "meta" }, `Saved ${savedCardDate(saved)}${saved.by ? ` by ${saved.by}` : ""}`),
      ),
      el(
        "div",
        { className: "bb-saved-actions" },
        el("a", { className: "btn btn-sm", href: savedCardUrl(p.id, "front", true) }, shellIcon("download", "ico ico-sm"), "Front"),
        el("a", { className: "btn btn-sm", href: savedCardUrl(p.id, "back", true) }, shellIcon("download", "ico ico-sm"), "Back"),
        el("button", { type: "button", className: "btn btn-sm", onClick: () => removeSavedCard(p) }, "Remove"),
      ),
    );
  }

  function preloadImages(urls) {
    return Promise.all(
      [...new Set(urls.filter(Boolean))].map((u) => new Promise((resolve) => {
        const i = new Image();
        i.onload = resolve;
        i.onerror = resolve;
        i.src = u;
      })),
    );
  }

  async function printCards(list, sheet) {
    if (!list.length) return;
    const data = list.map(cardData);
    await preloadImages(data.flatMap((d) => Object.values(cardImages(d))));
    const root = document.getElementById("print-root");
    if (sheet) {
      // Nine to a letter page, fronts then backs. Backs are mirrored left to
      // right so they line up when the sheet is printed double-sided.
      const pages = [];
      for (let i = 0; i < data.length; i += 9) {
        const chunk = data.slice(i, i + 9);
        pages.push(el("div", { className: "bb-sheet" }, chunk.map((d) => cardNode(d, "front", "bb-print-card"))));
        const rows = [];
        for (let r = 0; r < chunk.length; r += 3) rows.push(chunk.slice(r, r + 3));
        pages.push(el("div", { className: "bb-sheet bb-sheet-back" }, rows.flatMap((row) => {
          const cells = row.map((d) => cardNode(d, "back", "bb-print-card"));
          while (cells.length < 3) cells.push(el("div", { className: "bb-print-card bb-blank" }));
          return cells.reverse();
        })));
      }
      fill(root, pages);
    } else {
      fill(root, el("div", { className: "bb-sheet bb-sheet-single" }, data.flatMap((d) => [cardNode(d, "front", "bb-print-card"), cardNode(d, "back", "bb-print-card")])));
    }
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    runPrint();
  }

  function cardPlayers() {
    const list = reportPlayers();
    const q = cards.search.trim().toLowerCase();
    return q ? list.filter((p) => `${p.name} ${p.number ?? ""} ${p.position}`.toLowerCase().includes(q)) : list;
  }

  function cardPlayer() {
    const all = reportPlayers();
    return all.find((p) => p.id === cards.selected) || all[0] || null;
  }

  async function loadCardSettings() {
    if (cards.loading) return cards.loading;
    cards.loading = Promise.all([request("/api/cards"), request("/api/cards/saved")])
      .then(([s, saved]) => {
        cards.settings = s;
        cards.saved = saved.saved || {};
        cards.error = "";
      })
      .catch((e) => {
        cards.error = e.message;
      })
      .finally(() => {
        cards.loading = null;
        if (shell.view === "reports" && rep.open === "cards") renderReports();
      });
    return cards.loading;
  }

  async function saveCardSettings(patch, quiet) {
    try {
      cards.settings = await request("/api/cards", { method: "PUT", body: JSON.stringify(patch) });
      if (!quiet) cards.note = "";
    } catch (error) {
      cards.note = error.message;
    }
    renderCardsPage();
  }

  function canvaAutoMap(field, kind) {
    const key = field.toLowerCase().replace(/[^a-z0-9]/g, "");
    if (kind === "image") return /photo|image|picture|headshot|portrait|player/.test(key) ? "photo" : "";
    const table = [
      [/^(first|firstname|fname|given)/, "first_name"], [/^(last|lastname|lname|surname|family)/, "last_name"],
      [/(fullname|playername|^name$|^player$)/, "name"], [/(jersey|number|^no$|^num)/, "number"],
      [/(position|^pos)/, "position"], [/(team|club|school)/, "team"], [/(season|year)$/, "season"],
      [/(tagline|nickname|motto|title)/, "tagline"], [/(class|grad)/, "grad_year"], [/sport/, "sport"],
      [/(homeruns?|^hr$)/, "hr"], [/(battingavg|average|^avg$|^ba$)/, "avg"], [/^rbis?$/, "rbi"],
      [/(stolenbases?|steals|^sb$)/, "sb"], [/^(hits|h)$/, "h"], [/^(runs|r)$/, "r"], [/^obp$/, "obp"], [/^slg$/, "slg"],
      [/^ops$/, "ops"], [/^(games|gp)$/, "gp"], [/^(atbats|ab)$/, "ab"], [/^(walks|bb)$/, "bb"], [/^(strikeouts|so|k)$/, "so"],
      [/^(doubles|2b)$/, "doubles"], [/^(triples|3b)$/, "triples"], [/(fielding|fpct)/, "fpct"],
    ];
    const hit = table.find(([re]) => re.test(key));
    return hit ? hit[1] : "";
  }

  async function loadCanvaTemplates() {
    cards.busy = "canva-list";
    renderCardsPage();
    try {
      cards.canvaTemplates = (await request("/api/cards/canva/templates")).templates;
      cards.note = cards.canvaTemplates.length ? "" : "No brand templates with fields yet. In Canva, publish a design as a Brand Template and add data fields (text and image) to it.";
    } catch (error) {
      cards.note = error.message;
      await loadCardSettings();
    }
    cards.busy = "";
    renderCardsPage();
  }

  async function pickCanvaTemplate(t) {
    cards.busy = "canva-fields";
    renderCardsPage();
    try {
      const fields = (await request(`/api/cards/canva/templates/${encodeURIComponent(t.id)}`)).fields;
      const keep = cards.settings.canva.template_id === t.id ? cards.settings.canva.field_map : {};
      const map = {};
      Object.entries(fields).forEach(([f, kind]) => {
        map[f] = keep[f] !== undefined ? keep[f] : canvaAutoMap(f, kind);
      });
      cards.canvaFields = fields;
      await saveCardSettings({ template: "canva", canva_template: { id: t.id, title: t.title, thumbnail: t.thumbnail, field_map: map } }, true);
      cards.canvaTemplates = null;
    } catch (error) {
      cards.note = error.message;
    }
    cards.busy = "";
    renderCardsPage();
  }

  async function ensureCanvaFields() {
    const c = cards.settings && cards.settings.canva;
    if (!c || !c.connected || !c.template_id || cards.canvaFields || cards.busy) return;
    cards.busy = "canva-fields";
    try {
      cards.canvaFields = (await request(`/api/cards/canva/templates/${encodeURIComponent(c.template_id)}`)).fields;
    } catch (error) {
      cards.note = error.message;
      cards.canvaFields = {};
    }
    cards.busy = "";
    renderCardsPage();
  }

  async function createInCanva(list) {
    const c = cards.settings.canva;
    const fields = cards.canvaFields || {};
    cards.busy = "canva-make";
    let made = 0;
    for (const p of list) {
      const d = cardData(p);
      cards.note = list.length > 1 ? `Making ${made + 1} of ${list.length} in Canva…` : "Making the card in Canva…";
      renderCardsPage();
      const values = {};
      Object.entries(fields).forEach(([f, kind]) => {
        const src = c.field_map[f];
        if (kind === "text" && src) values[f] = cardSourceValue(d, src);
      });
      try {
        cards.canvaResults[p.id] = await request("/api/cards/canva/autofill", { method: "POST", body: JSON.stringify({ player_id: p.id, values }) });
        made += 1;
      } catch (error) {
        cards.note = `${p.name}: ${error.message}`;
        cards.busy = "";
        renderCardsPage();
        return;
      }
    }
    cards.note = `Made ${plural(made, "card")} in Canva. Open ${made === 1 ? "it" : "each one"} to download or print from Canva.`;
    cards.busy = "";
    renderCardsPage();
  }

  async function connectCanva() {
    try {
      const out = await request("/api/cards/canva/connect", { method: "POST", body: "{}" });
      window.open(out.url, "_blank", "noopener");
      cards.note = "Finish signing in to Canva in the new tab, then come back here.";
      const onFocus = () => {
        window.removeEventListener("focus", onFocus);
        loadCardSettings().then(() => {
          if (cards.settings && cards.settings.canva.connected) cards.note = `Connected to Canva${cards.settings.canva.account ? ` as ${cards.settings.canva.account}` : ""}.`;
          renderCardsPage();
        });
      };
      window.addEventListener("focus", onFocus);
    } catch (error) {
      cards.note = error.message;
    }
    renderCardsPage();
  }

  function canvaRedirectUrl() {
    return `http://127.0.0.1:${window.location.port || "80"}/api/cards/canva/callback`;
  }

  function canvaSetupPanel() {
    const c = cards.settings.canva;
    const admin = canAdmin();
    if (c.connected) {
      return el(
        "div",
        { className: "bb-canva" },
        el("p", { className: "meta" }, el("span", { className: "delivery-state on" }, "Connected"), ` ${c.account ? `as ${c.account}` : "to Canva"}.`),
        el(
          "div",
          { className: "row bb-row" },
          el("button", { type: "button", className: "btn btn-sm", disabled: Boolean(cards.busy), onClick: loadCanvaTemplates }, cards.busy === "canva-list" ? "Loading…" : c.template_id ? "Change brand template" : "Choose a brand template"),
          admin ? el("button", { type: "button", className: "btn btn-sm", onClick: async () => {
            if (!window.confirm("Disconnect Canva? Cards you already made stay in Canva.")) return;
            try {
              cards.settings.canva = await request("/api/cards/canva", { method: "DELETE" });
              if (cards.settings.template === "canva") await saveCardSettings({ template: "lightning" }, true);
            } catch (error) {
              cards.note = error.message;
            }
            renderCardsPage();
          } }, "Disconnect") : null,
        ),
        cards.canvaTemplates
          ? el("div", { className: "bb-canva-list" }, cards.canvaTemplates.map((t) => el(
            "button",
            { type: "button", className: "bb-tpl" + (t.id === c.template_id ? " on" : ""), onClick: () => pickCanvaTemplate(t) },
            t.thumbnail ? el("img", { src: t.thumbnail, alt: "", referrerpolicy: "no-referrer" }) : el("span", { className: "bb-tpl-swatch" }),
            el("span", {}, t.title),
          )))
          : null,
      );
    }
    if (!admin) return el("p", { className: "meta" }, "Ask an admin to connect Canva in this panel.");
    const idInput = el("input", { id: "bb-canva-id", value: c.client_id, spellcheck: "false", maxlength: "100", placeholder: "OC-…" });
    const secretInput = el("input", { id: "bb-canva-secret", type: "password", autocomplete: "new-password", maxlength: "500", placeholder: c.has_secret ? "Saved. Leave blank to keep it" : "" });
    const redirect = canvaRedirectUrl();
    return el(
      "div",
      { className: "bb-canva" },
      el(
        "ol",
        { className: "meta bb-steps" },
        el("li", {}, "Create an integration at ", el("a", { href: "https://www.canva.com/developers/integrations", target: "_blank", rel: "noopener" }, "canva.com/developers"), ". Turn on the scopes for assets, designs, brand templates and profile."),
        el("li", {}, "Add this redirect URL to it: ", el("code", {}, redirect), " ", el("button", { type: "button", className: "link-btn delivery-link", onClick: () => copyText(redirect) }, "Copy")),
        el("li", {}, "Paste its Client ID and secret here, save, then connect."),
      ),
      el("label", {}, "Client ID", idInput),
      el("label", {}, "Client secret", secretInput),
      el(
        "div",
        { className: "row bb-row" },
        el("button", { type: "button", className: "btn btn-sm", onClick: async () => {
          try {
            cards.settings.canva = await request("/api/cards/canva", { method: "PUT", body: JSON.stringify({ client_id: idInput.value.trim(), client_secret: secretInput.value.trim() }) });
            cards.note = "Saved. Now click Connect Canva.";
          } catch (error) {
            cards.note = error.message;
          }
          renderCardsPage();
        } }, "Save"),
        el("button", { type: "button", className: "btn btn-sm btn-primary", disabled: !(c.client_id && c.has_secret), onClick: connectCanva }, "Connect Canva"),
      ),
      el("p", { className: "meta" }, "Filling templates automatically uses Canva's Brand Templates and Autofill, which need a Canva Enterprise team. Without it, use the Your own design tab."),
    );
  }

  function designUploadPanel() {
    const name = el("input", { maxlength: "60", placeholder: "Team frame 2026", "aria-label": "Design name" });
    const layout = el(
      "select",
      { "aria-label": "How the photo sits in the design" },
      el("option", { value: "frame" }, "Frame: PNG with a see-through window over the photo"),
      el("option", { value: "window" }, "Background: the photo goes in a window on top"),
    );
    const file = el("input", { type: "file", accept: "image/png,image/jpeg,image/webp", className: "hidden" });
    file.addEventListener("change", async () => {
      const f = file.files && file.files[0];
      file.value = "";
      if (!f) return;
      cards.busy = "upload";
      renderCardsPage();
      try {
        const res = await fetch("/api/cards/templates", {
          method: "POST",
          credentials: "same-origin",
          headers: { "X-CSRF-Token": state.csrf || "", "X-Template-Name": encodeURIComponent(name.value.trim() || f.name.replace(/\.[^.]+$/, "")), "X-Template-Layout": layout.value, "Content-Type": "application/octet-stream" },
          body: f,
        });
        const out = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(out.error || "The design didn't upload.");
        cards.settings = out;
        cards.note = "Design added and selected.";
      } catch (error) {
        cards.note = error.message;
      }
      cards.busy = "";
      renderCardsPage();
    });
    return el(
      "div",
      { className: "bb-upload" },
      el("p", { className: "meta" }, "Design a card in ", el("a", { href: "https://www.canva.com/search/templates?q=baseball%20card", target: "_blank", rel: "noopener" }, "Canva"), ", ", el("a", { href: "https://new.express.adobe.com/search/templates?q=sports%20card", target: "_blank", rel: "noopener" }, "Adobe Express"), " or any design app at 750 × 1050 px (2.5 × 3.5 in). Leave the photo area see-through, keep the bottom quarter clear and export a PNG. idev adds the photo behind it and the name and stats along the bottom."),
      el("label", {}, "Name", name),
      el("label", {}, "Photo placement", layout),
      el("button", { type: "button", className: "btn btn-sm", disabled: cards.busy === "upload", onClick: () => file.click() }, cards.busy === "upload" ? "Uploading…" : "Upload design"),
      file,
    );
  }

  function templatePicker() {
    const s = cards.settings;
    const tile = (id, label, sub, onRemove) => el(
      "div",
      { className: "bb-tpl-wrap" },
      el(
        "button",
        { type: "button", className: "bb-tpl" + (s.template === id ? " on" : ""), "aria-pressed": String(s.template === id), onClick: () => saveCardSettings({ template: id }, true) },
        el("span", { className: `bb-tpl-swatch bb-sw-${id.startsWith("custom:") ? "custom" : id}` }),
        el("span", {}, el("strong", {}, label), sub ? el("span", { className: "meta" }, sub) : null),
      ),
      onRemove ? el("button", { type: "button", className: "icon-btn bb-tpl-x", "aria-label": `Remove ${label}`, onClick: onRemove }, shellIcon("x", "ico")) : null,
    );
    return el(
      "div",
      { className: "bb-tpls" },
      CARD_TEMPLATES.map((t) => tile(t.id, t.name, t.blurb)),
      s.custom.map((t) => tile(`custom:${t.id}`, t.name, t.layout === "window" ? "Your design · photo in a window" : "Your design · frame over the photo", async () => {
        if (!window.confirm(`Remove the design "${t.name}"?`)) return;
        try {
          cards.settings = await request(`/api/cards/templates/${encodeURIComponent(t.id)}`, { method: "DELETE" });
        } catch (error) {
          cards.note = error.message;
        }
        renderCardsPage();
      })),
      s.canva.connected && s.canva.template_id ? tile("canva", s.canva.template_title || "Canva template", "Canva brand template") : null,
    );
  }

  function cardOptions() {
    const s = cards.settings;
    const info = cardTemplateInfo(s.template);
    const accent = el("input", { type: "color", value: cardAccent(info), "aria-label": "Card color" });
    accent.addEventListener("change", () => saveCardSettings({ accent: accent.value }, true));
    const season = el("input", { value: s.season, maxlength: "20", placeholder: String(new Date().getFullYear()), "aria-label": "Season" });
    season.addEventListener("change", () => saveCardSettings({ season: season.value }, true));
    const statSelects = [0, 1, 2, 3].map((i) => {
      const sel = el("select", { "aria-label": `Front stat ${i + 1}` }, Object.entries(CARD_STATS).map(([k, [abbr, label]]) => el("option", { value: k, selected: s.stats[i] === k }, `${label} (${abbr})`)));
      sel.addEventListener("change", () => {
        const next = [...s.stats];
        next[i] = sel.value;
        saveCardSettings({ stats: [...new Set(next)] }, true);
      });
      return sel;
    });
    return el(
      "div",
      { className: "bb-opts" },
      el("label", { className: "bb-inline" }, "Card color", accent, s.accent ? el("button", { type: "button", className: "link-btn delivery-link", onClick: () => saveCardSettings({ accent: "" }, true) }, "Reset") : null),
      el("label", {}, "Season", season),
      el("div", { className: "bb-stat-picks" }, el("span", { className: "bb-label" }, "Stats on the front"), statSelects),
    );
  }

  function canvaStage(p) {
    const c = cards.settings.canva;
    ensureCanvaFields();
    const d = p ? cardData(p) : null;
    const fields = cards.canvaFields || {};
    const result = p && cards.canvaResults[p.id];
    const mapRow = (field, kind) => {
      const sel = el(
        "select",
        { "aria-label": `Fill ${field} with` },
        el("option", { value: "" }, "Leave as designed"),
        CARD_SOURCES.filter(([k]) => (kind === "image" ? k === "photo" : k !== "photo")).map(([k, label]) => el("option", { value: k, selected: c.field_map[field] === k }, label)),
      );
      sel.addEventListener("change", () => saveCardSettings({ canva_template: { id: c.template_id, title: c.template_title, thumbnail: c.template_thumbnail, field_map: { ...c.field_map, [field]: sel.value } } }, true));
      const src = c.field_map[field];
      const value = !d || !src ? el("span", { className: "meta" }, "—")
        : src === "photo" ? (d.photo ? el("img", { className: "bb-canva-photo", src: d.photo.replace("full=1&", ""), alt: "" }) : el("span", { className: "meta" }, "No photo"))
          : el("strong", {}, cardSourceValue(d, src) || "—");
      return el("tr", {}, el("td", {}, el("code", {}, field), el("span", { className: "meta" }, ` ${kind}`)), el("td", {}, sel), el("td", {}, value));
    };
    return el(
      "div",
      { className: "bb-canva-stage" },
      el(
        "div",
        { className: "bb-canva-thumb" },
        result && result.thumbnail ? el("img", { src: result.thumbnail, alt: `${d.name} card in Canva`, referrerpolicy: "no-referrer" })
          : c.template_thumbnail ? el("img", { src: c.template_thumbnail, alt: "Canva template", referrerpolicy: "no-referrer" }) : el("span", { className: "meta" }, "Canva template"),
      ),
      el(
        "div",
        { className: "bb-canva-fields" },
        el("h3", {}, c.template_title || "Canva template"),
        el("p", { className: "meta" }, d ? `What goes into each field for ${d.name}:` : "Pick a player below."),
        el("table", { className: "dir-table bb-map" }, el("tbody", {}, Object.keys(fields).length ? Object.entries(fields).map(([f, k]) => mapRow(f, k)) : el("tr", {}, el("td", { className: "meta" }, cards.busy === "canva-fields" ? "Reading the template's fields…" : "This template has no data fields.")))),
        el(
          "div",
          { className: "row bb-row" },
          el("button", { type: "button", className: "btn btn-primary", disabled: !p || Boolean(cards.busy), onClick: () => createInCanva([p]) }, cards.busy === "canva-make" ? "Working…" : `Make ${d ? d.first || d.name : "card"}'s card in Canva`),
          cards.picked.size ? el("button", { type: "button", className: "btn", disabled: Boolean(cards.busy), onClick: () => createInCanva(reportPlayers().filter((x) => cards.picked.has(x.id))) }, `Make ${plural(cards.picked.size, "card")}`) : null,
          result ? el("a", { className: "btn", href: result.edit_url, target: "_blank", rel: "noopener" }, "Open in Canva") : null,
        ),
      ),
    );
  }

  function cardsPlayerTable(players, selectedId) {
    const allOn = players.length && players.every((p) => cards.picked.has(p.id));
    const keys = cards.settings.stats;
    const search = el("input", { type: "search", value: cards.search, placeholder: "Search players", "aria-label": "Search players", className: "bb-search" });
    search.addEventListener("input", () => {
      cards.search = search.value;
      const pos = search.selectionStart;
      renderCardsPage();
      const again = document.querySelector(".bb-search");
      if (again) {
        again.focus();
        again.setSelectionRange(pos, pos);
      }
    });
    return el(
      "section",
      { className: "card bb-players" },
      el("div", { className: "bb-players-head" }, el("h2", {}, "Players"), el("p", { className: "meta" }, "Click a player to put them on the card. Tick players to print a sheet or make several cards at once."), search),
      el("div", { className: "filters rep-filters" }, teamChips(renderReports)),
      el(
        "div",
        { className: "rep-scroll" },
        el(
          "table",
          { className: "dir-table rep-table rep-pick-table bb-table" },
          el("thead", {}, el(
            "tr",
            {},
            el("th", {}, el("input", { type: "checkbox", checked: Boolean(allOn), "aria-label": "Tick all players", onChange: (e) => {
              players.forEach((p) => (e.target.checked ? cards.picked.add(p.id) : cards.picked.delete(p.id)));
              renderCardsPage();
            } })),
            el("th", {}, "#"),
            el("th", {}, "Player"),
            el("th", {}, "Position"),
            el("th", {}, "Team"),
            el("th", {}, "Photo"),
            el("th", {}, "Saved card"),
            keys.map((k) => el("th", { className: "num" }, CARD_STATS[k][0])),
          )),
          el("tbody", {}, players.length ? players.map((p) => el(
            "tr",
            {
              className: "bb-row-pick" + (p.id === selectedId ? " on" : ""),
              tabindex: "0",
              "aria-selected": String(p.id === selectedId),
              onClick: (e) => {
                if (e.target.closest("input")) return;
                cards.selected = p.id;
                renderCardsPage();
              },
              onKeydown: (e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  cards.selected = p.id;
                  renderCardsPage();
                }
              },
            },
            el("td", {}, el("input", { type: "checkbox", checked: cards.picked.has(p.id), "aria-label": `Tick ${p.name}`, onChange: (e) => {
              if (e.target.checked) cards.picked.add(p.id);
              else cards.picked.delete(p.id);
              renderCardsPage();
            } })),
            el("td", { className: "mono" }, p.number ?? "—"),
            el("td", {}, el("strong", {}, p.name)),
            el("td", {}, p.position || "—"),
            el("td", {}, teamShort(p.team_id)),
            el("td", {}, p.photo_version ? el("span", { className: "rep-up" }, "Yes") : el("span", { className: "meta" }, "None")),
            el("td", {}, cards.saved[p.id] ? el("span", { className: "rep-up" }, savedCardDate(cards.saved[p.id])) : el("span", { className: "meta" }, "—")),
            keys.map((k) => el("td", { className: "num" }, cardStatText(k, p.stats))),
          )) : el("tr", {}, el("td", { colspan: String(7 + keys.length), className: "meta" }, "No players match."))),
        ),
      ),
    );
  }

  function cardsSourceTabs(canva) {
    if (!cards.tab) cards.tab = canva || cards.canvaTemplates ? "canva" : "design";
    const tabs = [["design", "Your own design", designUploadPanel], ["canva", "Canva", canvaSetupPanel]];
    const current = tabs.find(([id]) => id === cards.tab) || tabs[0];
    return el(
      "div",
      { className: "bb-source" },
      el(
        "div",
        { className: "bb-tabs", role: "tablist", "aria-label": "Card design source" },
        tabs.map(([id, label]) => el(
          "button",
          {
            type: "button",
            role: "tab",
            id: `bb-tab-${id}`,
            className: "bb-tab" + (id === current[0] ? " on" : ""),
            "aria-selected": String(id === current[0]),
            "aria-controls": "bb-tab-panel",
            onClick: () => {
              cards.tab = id;
              renderCardsPage();
            },
          },
          label,
        )),
      ),
      el("div", { id: "bb-tab-panel", role: "tabpanel", "aria-labelledby": `bb-tab-${current[0]}` }, current[2]()),
    );
  }

  function renderCardsPage() {
    if (shell.view !== "reports" || rep.open !== "cards") return;
    const def = REPORTS.find((r) => r.id === "cards");
    if (!cards.settings) {
      if (!cards.loading) loadCardSettings();
      fill(pageView, pageTop(def.title, [el("button", { type: "button", className: "btn", onClick: () => openReport("") }, "All reports")]), el("section", { className: "card" }, el("p", { className: cards.error ? "form-error" : "empty" }, cards.error || "Loading…")));
      return;
    }
    const players = cardPlayers();
    const p = cardPlayer();
    if (p) cards.selected = p.id;
    const d = p ? cardData(p) : null;
    const canva = cards.settings.template === "canva" && cards.settings.canva.connected && cards.settings.canva.template_id;
    if (cards.settings.template === "canva" && !canva) cards.settings.template = "lightning";
    const picked = reportPlayers().filter((x) => cards.picked.has(x.id));
    const tagline = d ? el("input", { value: d.tagline, maxlength: "40", placeholder: "Base Bandit", "aria-label": `Tagline for ${d.name}` }) : null;
    if (tagline) tagline.addEventListener("change", () => saveCardSettings({ tagline: { player_id: p.id, text: tagline.value } }, true));
    const sideChip = (id, label) => el("button", { type: "button", className: "chip" + (cards.side === id ? " on" : ""), "aria-pressed": String(cards.side === id), onClick: () => {
      cards.side = id;
      renderCardsPage();
    } }, label);
    const note = cards.note ? el("p", { className: "meta store-note bb-note", role: "status" }, cards.note) : null;
    fill(
      pageView,
      pageTop(def.title, [
        el("button", { type: "button", className: "btn", onClick: () => openReport("") }, "All reports"),
        canva ? null : el("button", { type: "button", className: "btn btn-primary", disabled: !p || Boolean(cards.busy), title: "Keep this finished card (front and back) with the player", onClick: () => saveCards([p]) }, shellIcon("check", "ico"), cards.busy === "save" ? "Saving…" : p && cards.saved[p.id] ? "Save again" : "Save card"),
        canva || picked.length < 2 ? null : el("button", { type: "button", className: "btn", disabled: Boolean(cards.busy), onClick: () => saveCards(picked) }, `Save ${picked.length} cards`),
        canva ? null : el("button", { type: "button", className: "btn", disabled: !p || Boolean(cards.busy), onClick: () => downloadCard(cards.side === "back" ? "back" : cards.side === "front" ? "front" : "both") }, shellIcon("download", "ico"), cards.busy === "download" ? "Saving…" : "Download PNG"),
        canva ? null : el("button", { type: "button", className: "btn", disabled: !p, onClick: () => printCards([p], false) }, shellIcon("printer", "ico"), "Print card"),
        canva || !canContent() ? null : el("button", { type: "button", className: "btn", disabled: !p || Boolean(cards.busy), title: "Message the family this card as a PDF they can download or print", onClick: () => { cards.sending = !cards.sending; renderCardsPage(); } }, shellIcon("mail", "ico"), "Send to family"),
        canva ? null : el("button", { type: "button", className: "btn", disabled: !picked.length, title: "Nine cards to a letter page, fronts then backs for double-sided printing", onClick: () => printCards(picked, true) }, shellIcon("grid", "ico"), picked.length ? `Print sheet (${picked.length})` : "Print sheet"),
      ]),
      el("p", { className: "meta rep-desc" }, def.desc),
      note,
      canva ? null : cardSendPanel(p),
      el(
        "section",
        { className: "card bb-stage" },
        el(
          "div",
          { className: "bb-preview" },
          cardsSourceTabs(canva),
          canva ? canvaStage(p) : d
            ? [
              el("div", { className: "bb-cards bb-side-" + cards.side }, cards.side !== "back" ? cardNode(d, "front") : null, cards.side !== "front" ? cardNode(d, "back") : null),
              el(
                "div",
                { className: "bb-preview-foot" },
                el("div", { className: "chips", role: "group", "aria-label": "Card side" }, sideChip("both", "Front & back"), sideChip("front", "Front"), sideChip("back", "Back")),
                el("label", { className: "bb-inline" }, "Tagline", tagline),
                d.photo ? null : el("span", { className: "meta" }, `${d.first || d.name} has no photo yet. Add one in Roster & Logins → Edit player.`),
              ),
              savedCardPanel(p),
            ]
            : el("p", { className: "empty" }, "Add players to the roster to make cards."),
        ),
        el(
          "aside",
          { className: "bb-side" },
          el("h3", {}, "Template"),
          templatePicker(),
          canva ? null : cardOptions(),
        ),
      ),
      cardsPlayerTable(players, p && p.id),
    );
  }

  const DELIVERY_PRESETS = {
    gmail: { host: "smtp.gmail.com", port: 587, hint: "(app password)", help: "Gmail needs an app password: turn on 2-Step Verification in your Google Account, then create one at myaccount.google.com/apppasswords and paste the 16-letter code below. Gmail sends up to about 500 emails a day." },
    outlook: { host: "smtp-mail.outlook.com", port: 587, hint: "", help: "Use your Outlook.com password, or an app password if you use two-step verification. If Microsoft refuses the sign-in, use a Gmail account instead." },
    office365: { host: "smtp.office365.com", port: 587, hint: "", help: "Use your work or school email and password. Your IT admin may need to turn on Authenticated SMTP for the mailbox." },
    yahoo: { host: "smtp.mail.yahoo.com", port: 465, hint: "(app password)", help: "Yahoo needs an app password: Account Info > Account Security > Generate app password." },
    icloud: { host: "smtp.mail.me.com", port: 587, hint: "(app-specific password)", help: "iCloud needs an app-specific password from account.apple.com > Sign-In and Security. Use your @icloud.com address." },
    other: { host: "", port: 587, hint: "", help: "Enter your mail provider's SMTP server and port under Server settings." },
  };
  const deliveryForm = document.getElementById("delivery-form");
  let deliverySettings = null;

  function deliverySetupLink() {
    if (!canAdmin()) return el("span", {}, " Ask an admin to set them up.");
    return el("button", { type: "button", className: "link-btn delivery-link", onClick: (e) => { e.preventDefault(); openDelivery(); } }, "Set up email & texting");
  }

  function deliveryField(id) {
    return document.getElementById(id);
  }

  function applyDeliveryPreset(key, keepServer) {
    const preset = DELIVERY_PRESETS[key] || DELIVERY_PRESETS.other;
    deliveryField("delivery-email-help").textContent = preset.help;
    deliveryField("delivery-password-hint").textContent = preset.hint;
    if (!keepServer && key !== "other") {
      deliveryField("delivery-host").value = preset.host;
      deliveryField("delivery-port").value = String(preset.port);
    }
    deliveryField("delivery-advanced").open = key === "other";
  }

  function renderDeliveryState(s) {
    deliverySettings = s;
    const state = (channel, ready, source) => {
      const node = deliveryField(`delivery-${channel}-state`);
      node.textContent = ready ? (source === "env" ? "· on (from computer settings)" : "· on") : "· off";
      node.className = "delivery-state" + (ready ? " on" : "");
    };
    state("email", s.email.ready, s.email.source);
    state("text", s.text.ready, s.text.source);
    deliveryField("delivery-email-clear").classList.toggle("hidden", !s.email.saved);
    deliveryField("delivery-text-clear").classList.toggle("hidden", !s.text.saved);
    deliveryField("delivery-password").placeholder = s.email.has_password ? "Saved. Leave blank to keep it" : "";
    deliveryField("delivery-token").placeholder = s.text.has_token ? "Saved. Leave blank to keep it" : "";
  }

  function openCalendarSync() {
    siteAdmin.nextTab = "calendars";
    if (shell.view === "site-admin") {
      siteAdmin.tab = "calendars";
      siteAdmin.nextTab = "";
      loadCalendars();
      renderBranding();
    } else {
      go("site-admin");
    }
  }

  function openDelivery() {
    siteAdmin.nextTab = "delivery";
    if (shell.view === "site-admin") {
      siteAdmin.tab = "delivery";
      siteAdmin.nextTab = "";
      loadDeliveryForm();
      renderBranding();
    } else {
      go("site-admin");
    }
  }

  async function loadDeliveryForm() {
    let s;
    try {
      s = await request("/api/delivery");
    } catch (error) {
      deliveryField("delivery-error").textContent = error.message;
      deliveryField("delivery-error").classList.remove("hidden");
      return;
    }
    const preset = Object.keys(DELIVERY_PRESETS).find((k) => k !== "other" && DELIVERY_PRESETS[k].host === s.email.host) || (s.email.host ? "other" : "gmail");
    deliveryField("delivery-preset").value = preset;
    deliveryField("delivery-user").value = s.email.user;
    deliveryField("delivery-password").value = "";
    deliveryField("delivery-host").value = s.email.host || DELIVERY_PRESETS[preset].host;
    deliveryField("delivery-port").value = String(s.email.host ? s.email.port : DELIVERY_PRESETS[preset].port);
    deliveryField("delivery-from").value = s.email.from && s.email.from !== s.email.user ? s.email.from : "";
    deliveryField("delivery-sid").value = s.text.sid;
    deliveryField("delivery-token").value = "";
    deliveryField("delivery-sms-from").value = s.text.from;
    ["delivery-email-result", "delivery-text-result"].forEach((id) => (deliveryField(id).textContent = ""));
    deliveryField("delivery-error").classList.add("hidden");
    deliveryField("delivery-saved").textContent = "";
    applyDeliveryPreset(preset, Boolean(s.email.host));
    renderDeliveryState(s);
  }

  function deliveryPayload() {
    const payload = {};
    const user = deliveryField("delivery-user").value.trim();
    const host = deliveryField("delivery-host").value.trim();
    const emailTouched = user || deliveryField("delivery-password").value || deliveryField("delivery-from").value.trim();
    if (emailTouched && (deliverySettings.email.saved || user || deliveryField("delivery-password").value)) {
      payload.email = { host, port: deliveryField("delivery-port").value.trim(), user, password: deliveryField("delivery-password").value, from: deliveryField("delivery-from").value.trim() };
    }
    const sid = deliveryField("delivery-sid").value.trim();
    if (sid || deliveryField("delivery-token").value) {
      payload.text = { sid, token: deliveryField("delivery-token").value.trim(), from: deliveryField("delivery-sms-from").value.trim() };
    }
    return payload;
  }

  async function saveDelivery(payload) {
    const errorBox = deliveryField("delivery-error");
    errorBox.classList.add("hidden");
    try {
      const s = await request("/api/delivery", { method: "PUT", body: JSON.stringify(payload) });
      deliveryField("delivery-password").value = "";
      deliveryField("delivery-token").value = "";
      renderDeliveryState(s);
      loadMessages();
      if (shell.view === "reports") renderReports();
      return s;
    } catch (error) {
      errorBox.textContent = error.message;
      errorBox.classList.remove("hidden");
      return null;
    }
  }

  async function testDelivery(channel) {
    const result = deliveryField(`delivery-${channel}-result`);
    const to = deliveryField(`delivery-${channel}-test`).value.trim();
    const payload = deliveryPayload();
    if (payload[channel] && !(await saveDelivery({ [channel]: payload[channel] }))) return;
    result.className = "meta delivery-result";
    result.textContent = "Sending…";
    try {
      const out = await request("/api/delivery/test", { method: "POST", body: JSON.stringify({ channel, to }) });
      result.className = "meta delivery-result ok";
      result.textContent = `Sent a test ${channel === "email" ? "email" : "text"} to ${out.to}. Check that it arrived${channel === "email" ? " (and the spam folder)" : ""}.`;
    } catch (error) {
      result.className = "meta delivery-result bad";
      result.textContent = error.message;
    }
  }

  if (deliveryForm) {
    deliveryField("delivery-preset").addEventListener("change", (e) => applyDeliveryPreset(e.target.value, false));
    deliveryField("delivery-email-test-btn").addEventListener("click", () => testDelivery("email"));
    deliveryField("delivery-text-test-btn").addEventListener("click", () => testDelivery("text"));
    deliveryField("delivery-email-clear").addEventListener("click", async () => {
      if (window.confirm("Turn off email? Families won't get emails until it's set up again.")) await saveDelivery({ email: { clear: true } });
    });
    deliveryField("delivery-text-clear").addEventListener("click", async () => {
      if (window.confirm("Turn off texting? Families won't get texts until it's set up again.")) await saveDelivery({ text: { clear: true } });
    });
    deliveryField("delivery-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const payload = deliveryPayload();
      const saved = deliveryField("delivery-saved");
      if (!payload.email && !payload.text) {
        saved.textContent = "Nothing to save yet.";
        return;
      }
      saved.textContent = "Saving…";
      saved.textContent = (await saveDelivery(payload)) ? "Saved." : "";
    });
  }

  function reportDesignPicker(rerender) {
    return el(
      "div",
      { className: "rep-design-picker", role: "group", "aria-label": "Report design" },
      el("span", { className: "rep-design-label" }, "Design"),
      REPORT_DESIGNS.map(([id, label, hint]) =>
        el(
          "button",
          { type: "button", className: `rep-design-chip${rep.design === id ? " active" : ""}`, title: hint, "aria-pressed": String(rep.design === id), onClick: () => {
            rep.design = id;
            writeStored("idev.reportDesign", id);
            rerender();
          } },
          el("span", { className: `rep-design-swatch swatch-${id}`, "aria-hidden": "true" }),
          label,
        ),
      ),
    );
  }

  function reportStyleToggle(rerender) {
    return el(
      "label",
      { className: "check-row rep-style-toggle", title: "Replace the rating, events, batting and records boxes with a short written update" },
      el("input", { type: "checkbox", checked: rep.summary, onChange: (e) => {
        rep.summary = e.target.checked;
        writeStored("idev.reportSummary", rep.summary ? "1" : "");
        rerender();
      } }),
      el("span", {}, "Written summary"),
    );
  }

  async function sendReports() {
    const ids = reportPlayers().filter((p) => rep.picked.has(p.id)).map((p) => p.id);
    if (!ids.length) return;
    if (!window.confirm(`Send ${plural(ids.length, "progress report")} to ${ids.length === 1 ? "this family" : "these families"}?`)) return;
    const names = reportPlayers().filter((p) => rep.picked.has(p.id)).map((p) => p.name);
    const delivery = state.delivery || { email: false, text: false };
    rep.sending = true;
    rep.sent = null;
    renderReports();
    try {
      const notify = rep.notify && (delivery.email || delivery.text);
      const out = await request("/api/reports/send", { method: "POST", body: JSON.stringify({ player_ids: ids, days: rep.days, note: rep.note, notify_family: notify, summary: rep.summary, design: rep.design }) });
      const who = names.length <= 3 ? names.map((n) => `${n}'s`).join(", ").replace(/, ([^,]*)$/, " and $1") + (names.length === 1 ? " family" : " families") : `${out.sent} families`;
      let how = "";
      if (out.email || out.text) how = ` Also emailing ${plural(out.email, "contact")} and texting ${plural(out.text, "contact")}.`;
      else if (notify) how = " None of their family contacts are set to get email or texts, so it's only in Messages.";
      else if (!delivery.email && !delivery.text) how = " Email and texting aren't set up, so families see it when they sign in.";
      rep.sent = { ok: true, text: `Sent to ${who} in Messages.${how}` };
      rep.note = "";
      rep.picked = new Set();
      loadMessages();
    } catch (error) {
      rep.sent = { ok: false, text: `Not sent: ${error.message}` };
    }
    rep.sending = false;
    renderReports();
    const result = document.querySelector(".rep-send-result");
    if (result) result.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  const EVAL_DESIGNS = new Set(["scoreboard", "playercard", "diamond"]);
  const EVAL_PAGE_WIDTH = 816;

  function evalFit(page) {
    const fit = el("div", { className: "ev-fit" }, page);
    const observer = new ResizeObserver(() => {
      if (!fit.isConnected) {
        observer.disconnect();
        return;
      }
      const width = fit.clientWidth;
      if (width) page.style.zoom = String(Math.min(1, width / EVAL_PAGE_WIDTH));
    });
    observer.observe(fit);
    return fit;
  }

  function evalReport(r, opts = {}) {
    const kind = rep.design;
    const p = r.player;
    const o = r.overall;
    const c = r.stats.counts;
    const rates = r.stats.rates;
    const rated = r.skills.filter((s) => s.now !== null);
    const number = p.number !== null && p.number !== undefined && p.number !== "" ? `#${p.number}` : "";
    const sub = [positionLabel(p), p.team_name].filter(Boolean).join(" · ");
    const change = o.change !== null && o.change !== undefined
      ? `/ 5 · ${o.change < 0 ? "−" : "+"}${Math.abs(o.change).toFixed(1)} this period`
      : o.last_rated ? `/ 5 · last rated ${isoDay(o.last_rated)}` : "Not rated yet";
    const date = new Date(r.generated_at).toLocaleDateString(undefined, { month: "2-digit", day: "2-digit", year: "2-digit" });
    const season = r.season || String(new Date(r.generated_at).getFullYear());
    const useSummary = rep.summary && Boolean(r.summary || r.ai_summary);
    const hitLine = [["PA", c.pa], ["AVG", fmtRate(rates.avg)], ["OBP", fmtRate(rates.obp)], ["SLG", fmtRate(rates.slg)], ["H", c.h], ["R", c.r], ["RBI", c.rbi], ["SB", c.sb]];
    const fieldLine = [["PO", c.po], ["A", c.a], ["E", c.e], ["FLD %", fmtRate(rates.fpct)]];
    const heading = (text, cls = "") => el("div", { className: `ev-h${cls ? ` ${cls}` : ""}` }, text);
    const names = (list) => (list.length ? list.join(" · ") : "Nothing flagged yet");
    const segments = (s, dots) => el("span", { className: dots ? "ev-dots" : "ev-blocks", "aria-label": `${fmtScore(s.now)} of 5` }, [1, 2, 3, 4, 5].map((n) => el("i", { className: Math.round(s.now) >= n ? "on" : "" })));
    const logo = (cls = "") => el("img", { className: `ev-logo${cls ? ` ${cls}` : ""}`, src: brandLogoUrl(), alt: brand.club_name });
    const coachLine = r.coach ? `${headCoachLabel(r)}: ${r.coach}` : p.team_name;
    const notesBox = (title) =>
      el(
        "div",
        { className: "ev-notes" },
        heading(title),
        el(
          "div",
          { className: "ev-lines" + (useSummary ? " tight" : "") },
          useSummary ? el("p", {}, (r.ai_summary && r.ai_summary.text) || r.summary) : null,
          r.notes.slice(0, 3).map((n) => el("p", {}, n.text, el("span", { className: "ev-when" }, ` · ${isoDay(n.created_at)}`))),
          r.drills.length ? el("p", {}, el("b", {}, "Drills: "), r.drills.map((d) => d.name + (d.frequency ? ` (${d.frequency})` : "")).join(" · ")) : null,
        ),
      );
    const traits = (strongTitle, workTitle) =>
      el(
        "div",
        { className: "ev-traits" },
        el("div", { className: "ev-trait good" }, heading(strongTitle), el("p", {}, names(r.strengths))),
        el("div", { className: "ev-trait work" }, heading(workTitle), el("p", {}, names(r.focus))),
      );
    const noSkills = el("p", { className: "ev-empty" }, "No skills rated yet.");
    const noMetrics = el("p", { className: "ev-empty" }, "No measurables yet.");
    let page;
    if (kind === "playercard") {
      const ring = 2 * Math.PI * 46;
      page = el(
        "div",
        { className: "ev-page ev-playercard" },
        el(
          "aside",
          { className: "ev-side" },
          el("div", { className: "ev-photo-band" }, el("div", { className: "ev-photo" }, p.photo_version ? el("img", { src: playerPhotoUrl(p), alt: "" }) : svgEl("svg", { viewBox: "0 0 120 130", width: "120", height: "130", "aria-hidden": "true" }, svgEl("circle", { cx: "60", cy: "46", r: "26", fill: "#8a8a8a" }), svgEl("path", { d: "M8 130c0-34 22-48 52-48s52 14 52 48z", fill: "#8a8a8a" })))),
          el(
            "div",
            { className: "ev-side-body" },
            number ? el("div", { className: "ev-outline-num" }, number) : null,
            el("div", { className: "ev-side-name" }, p.name),
            el("div", { className: "ev-side-sub" }, sub),
            el("div", { className: "ev-side-metrics" }, r.metrics.length ? r.metrics.slice(0, 6).map((m) => el("div", { className: "ev-side-metric" + (m.pr_delta !== null && m.pr_delta !== undefined ? " pr" : "") }, el("span", {}, m.label), metricSpark(m), el("strong", {}, `${m.value} ${m.unit}`))) : noMetrics),
            logo("ev-side-logo"),
            el("div", { className: "ev-season" }, `Season ${season}`),
          ),
        ),
        el(
          "main",
          { className: "ev-main" },
          el(
            "div",
            { className: "ev-main-head" },
            el("div", {}, el("div", { className: "ev-title" }, "Evaluation report"), el("div", { className: "ev-rule" }), el("div", { className: "ev-meta" }, [r.period_label, r.coach ? `${headCoachLabel(r)} ${r.coach}` : ""].filter(Boolean).join(" · "))),
            svgEl(
              "svg",
              { width: "112", height: "112", viewBox: "0 0 112 112", role: "img", "aria-label": `Overall rating ${fmtScore(o.now)} of 5` },
              svgEl("circle", { cx: "56", cy: "56", r: "46", fill: "none", stroke: "#d3d3d0", "stroke-width": "12" }),
              o.now !== null ? svgEl("circle", { cx: "56", cy: "56", r: "46", fill: "none", style: "stroke: var(--ev-orange)", "stroke-width": "12", "stroke-dasharray": `${((o.now / 5) * ring).toFixed(1)} ${ring.toFixed(1)}`, transform: "rotate(-90 56 56)" }) : null,
              svgEl("text", { x: "56", y: "62", "text-anchor": "middle", class: "ev-ring-num" }, fmtScore(o.now)),
              svgEl("text", { x: "56", y: "80", "text-anchor": "middle", class: "ev-ring-label" }, "OVERALL / 5"),
            ),
          ),
          el("div", {}, heading("Skill ratings"), rated.length ? el("div", { className: "ev-skill-grid" + (rated.length > 12 ? " many" : "") }, rated.map((s) => el("div", { className: "ev-skill-row" }, el("span", {}, s.name), segments(s, false)))) : noSkills),
          el("div", {}, heading("Season hitting"), el("div", { className: "ev-table cols-8" }, hitLine.map(([k]) => el("span", { className: "k" }, k)), hitLine.map(([, v]) => el("strong", {}, String(v))))),
          el("div", {}, heading("Fielding"), el("div", { className: "ev-table cols-4" }, fieldLine.map(([k]) => el("span", { className: "k" }, k)), fieldLine.map(([, v]) => el("strong", {}, String(v))))),
          traits("Strongest", "Developing"),
          notesBox("Coach notes & drills"),
        ),
      );
    } else if (kind === "diamond") {
      const find = (re) => rated.find((s) => re.test(s.name));
      const node = (re) => {
        const s = find(re);
        return s ? fmtScore(s.now) : "—";
      };
      const groups = [["Offense", /hit|power|bunt|run|bat|slap|speed/i], ["Defense", /throw|field|foot|catch|glove|arm/i]];
      const placed = new Set();
      const columns = groups.map(([title, re]) => {
        const list = rated.filter((s) => re.test(s.name) && !placed.has(s.id));
        list.forEach((s) => placed.add(s.id));
        return [title, list];
      });
      columns.push(["Mind & mound", rated.filter((s) => !placed.has(s.id))]);
      const base = (cx, cy, label, value) => [svgEl("circle", { cx, cy, r: "26", style: "fill: var(--ev-orange)" }), svgEl("text", { x: cx, y: String(cy - 3), class: "ev-node-label" }, label), svgEl("text", { x: cx, y: String(cy + 14), class: "ev-node-num" }, value)];
      page = el(
        "div",
        { className: "ev-page ev-diamond" },
        el(
          "header",
          { className: "ev-dhead" },
          el("div", { className: "ev-dhead-name" }, el("div", { className: "ev-eyebrow" }, `Player evaluation · ${r.period_label}`), el("div", { className: "ev-name" }, p.name), el("div", { className: "ev-red-rule" }), el("div", { className: "ev-sub" }, [number, sub].filter(Boolean).join(" · "))),
          el("div", { className: "ev-dhead-overall" }, el("div", { className: "ev-overall-label" }, "Overall"), el("div", { className: "ev-overall-num" }, fmtScore(o.now)), el("div", { className: "ev-overall-foot" }, change)),
        ),
        el(
          "div",
          { className: "ev-body" },
          el(
            "div",
            { className: "ev-dtop" },
            svgEl(
              "svg",
              { width: "330", height: "262", viewBox: "0 0 330 262", role: "img", "aria-label": "Skill ratings on a diamond" },
              svgEl("path", { d: "M165 24 L296 134 L165 244 L34 134Z", fill: "#fff", stroke: "#141414", "stroke-width": "4" }),
              svgEl("circle", { cx: "165", cy: "134", r: "34", fill: "#141414" }),
              svgEl("text", { x: "165", y: "130", class: "ev-node-label light" }, "PITCHING"),
              svgEl("text", { x: "165", y: "150", class: "ev-node-num orange" }, node(/pitch/i)),
              base("296", 134, "HITTING", node(/hit|bat/i)),
              base("165", 24, "FIELDING", node(/field/i)),
              base("34", 134, "RUNNING", node(/run|speed/i)),
              svgEl("path", { d: "M135 224 h60 v14 l-30 20 l-30 -20z", style: "fill: var(--ev-red)" }),
              svgEl("text", { x: "165", y: "238", class: "ev-node-label white" }, `GAME IQ ${node(/iq|game|mental/i)}`),
            ),
            el("div", {}, heading("Measurables"), r.metrics.length ? r.metrics.slice(0, 6).map((m) => el("div", { className: "ev-dmetric" + (m.pr_delta !== null && m.pr_delta !== undefined ? " pr" : "") }, el("span", { className: "ev-dmetric-label" }, m.label), el("strong", {}, String(m.value), el("small", {}, ` ${m.unit}`)), metricSpark(m))) : noMetrics),
          ),
          rated.length ? el("div", { className: "ev-groups" }, columns.filter(([, list]) => list.length).map(([title, list]) => el("div", {}, heading(title, "ruled"), list.map((s) => el("div", { className: "ev-skill-row" }, el("span", {}, s.name), segments(s, true)))))) : noSkills,
          el("div", { className: "ev-statbar" }, el("div", { className: "ev-statbar-title" }, "Season", el("br"), "stats"), [...hitLine, ...fieldLine].map(([k, v]) => el("div", { className: "ev-stat" }, el("strong", {}, String(v)), el("span", {}, k)))),
          traits("Strongest skills", "Skills in development"),
          notesBox("Coach notes & assigned drills"),
        ),
        el("footer", { className: "ev-foot orange" }, el("span", { className: "ev-foot-left" }, logo("ev-logo-chip"), coachLine), el("span", { className: "ev-slogan" }, "Play hard · Learn fast · Love the game"), el("span", {}, date)),
      );
    } else {
      page = el(
        "div",
        { className: "ev-page ev-scoreboard" },
        el(
          "header",
          { className: "ev-shead" },
          el("div", {}, el("div", { className: "ev-eyebrow" }, `Player evaluation · ${r.period_label}`), el("div", { className: "ev-name" }, p.name), el("div", { className: "ev-sub" }, [number, sub].filter(Boolean).join(" · "))),
          el("div", { className: "ev-overall" }, el("div", { className: "ev-overall-label" }, "Overall"), el("div", { className: "ev-overall-num" }, fmtScore(o.now)), el("div", { className: "ev-overall-foot" }, change)),
        ),
        el("div", { className: "ev-red-band" }),
        el(
          "div",
          { className: "ev-body" },
          el("div", {}, heading("Season line"), el("div", { className: "ev-line" }, hitLine.map(([k, v]) => el("div", {}, el("strong", {}, String(v)), el("span", {}, k))))),
          el(
            "div",
            { className: "ev-split" },
            el("div", {}, heading("Skill ratings · 1–5"), rated.length ? el("div", { className: "ev-bars" + (rated.length > 11 ? " many" : "") }, rated.map((s) => el("div", { className: "ev-bar-row" }, el("span", {}, s.name), el("span", { className: "ev-bar" }, el("i", { style: `width: ${Math.max(0, Math.min(100, (s.now / 5) * 100))}%` })), el("strong", {}, fmtScore(s.now))))) : noSkills),
            el(
              "div",
              {},
              el("div", { className: "ev-measure" }, heading("Measurables", "orange"), r.metrics.length ? r.metrics.slice(0, 6).map((m) => el("div", { className: "ev-measure-row" + (m.pr_delta !== null && m.pr_delta !== undefined ? " pr" : "") }, el("span", {}, m.label), metricSpark(m), el("strong", {}, `${m.value} ${m.unit}`))) : noMetrics),
              el("div", { className: "ev-fielding" }, heading("Fielding"), el("div", { className: "ev-field-grid" }, fieldLine.map(([k, v]) => el("div", {}, el("strong", {}, String(v)), el("span", {}, k))))),
            ),
          ),
          traits("Strongest skills", "Still developing"),
          notesBox("Coach notes & assigned drills"),
        ),
        el("footer", { className: "ev-foot" }, el("span", { className: "ev-foot-left" }, logo(), coachLine), el("span", { className: "ev-slogan" }, "Keep working. Keep growing."), el("span", {}, `Date: ${date}`)),
      );
    }
    const tools = !opts.print && (opts.onClose || (opts.editable && useSummary))
      ? el(
          "div",
          { className: "ev-tools" },
          opts.editable && useSummary ? reportSummaryPanel(r) : el("span"),
          opts.onClose ? el("button", { type: "button", className: "icon-btn", "aria-label": opts.closeLabel || "Close preview", onClick: opts.onClose }, shellIcon("x", "ico")) : null,
        )
      : null;
    return el("article", { className: `rep-eval design-${kind}` + (opts.print ? " ev-print" : "") }, tools, opts.print ? page : evalFit(page));
  }

  function headCoachLabel(r) {
    return String(r.coach || "").includes(",") ? "Head coaches" : "Head coach";
  }

  function reportCard(r, opts = {}) {
    if (EVAL_DESIGNS.has(rep.design)) return evalReport(r, opts);
    const p = r.player;
    const o = r.overall;
    const att = r.attendance;
    const stats = r.stats;
    const hitting = stats.counts.pa > 0;
    const fielding = stats.counts.po + stats.counts.a + stats.counts.e > 0;
    const records = r.metrics.filter((m) => m.pr_delta !== null && m.pr_delta !== undefined);
    const generated = new Date(r.generated_at).toLocaleDateString(undefined, { month: "long", day: "numeric", year: "numeric" });
    const tile = (label, value, foot, cls) => el("div", { className: "rep-card-tile" + (cls ? ` ${cls}` : "") }, el("span", { className: "rep-card-label" }, label), el("strong", {}, value), foot ? el("span", { className: "meta" }, foot) : null);
    const rated = r.skills.filter((s) => s.now !== null);
    const useSummary = rep.summary && Boolean(r.summary || r.ai_summary);
    return el(
      "article",
      { className: `card rep-card design-${rep.design}` + (opts.print ? " print" : "") },
      el(
        "header",
        { className: "rep-card-head" },
        p.photo_version ? el("img", { className: "rep-card-photo", src: playerPhotoUrl(p), alt: "" }) : null,
        el(
          "div",
          { className: "rep-card-title" },
          el("p", { className: "eyebrow" }, `Progress report · ${r.period_label}`),
          el("h2", {}, p.name, p.number !== null && p.number !== undefined ? el("span", { className: "rep-card-num" }, ` #${p.number}`) : null),
          el("p", { className: "meta" }, [positionLabel(p), p.team_name, p.sport].filter(Boolean).join(" · "), ` · ${generated}`),
          r.coach ? el("p", { className: "meta rep-card-coach" }, `${headCoachLabel(r)}: ${r.coach}`) : null,
        ),
        el("img", { className: "rep-card-logo", src: brandLogoUrl(), alt: brand.club_name }),
        opts.onClose ? el("button", { type: "button", className: "icon-btn", "aria-label": opts.closeLabel || "Close preview", onClick: opts.onClose }, shellIcon("x", "ico")) : null,
      ),
      useSummary
        ? opts.editable
          ? reportSummaryPanel(r)
          : el("p", { className: "rep-card-summary" }, (r.ai_summary && r.ai_summary.text) || r.summary)
        : el(
            "div",
            { className: "rep-card-tiles" },
            tile("Overall rating", o.now !== null ? `${fmtScore(o.now)} / 5` : "Not rated", o.change !== null ? (Math.abs(o.change) < 0.05 ? "No change this period" : `${o.change > 0 ? "Up" : "Down"} ${Math.abs(o.change).toFixed(1)} this period`) : o.last_rated ? `Last rated ${isoDay(o.last_rated)}` : "", o.change > 0.04 ? "up" : o.change < -0.04 ? "down" : ""),
            tile("Events", att.events ? `${att.yes} of ${att.events}` : "—", att.events ? "Said yes" : "No events this period"),
            hitting ? tile("Batting", `${fmtRate(stats.rates.avg)} AVG`, `${fmtRate(stats.rates.ops)} OPS`) : null,
            tile("New records", String(records.length), records.length ? records.map((m) => m.label).join(", ") : "Keep pushing!"),
          ),
      rated.length
        ? el(
            "div",
            { className: "rep-card-cols" },
            el("div", { className: "rep-card-box good" }, el("h3", {}, "Strengths"), r.strengths.length ? el("ul", {}, r.strengths.map((s) => el("li", {}, s))) : el("p", { className: "meta" }, "Still building. Every skill is growing.")),
            el("div", { className: "rep-card-box work" }, el("h3", {}, "Working on"), r.focus.length ? el("ul", {}, r.focus.map((s) => el("li", {}, s))) : el("p", { className: "meta" }, "Nothing flagged.")),
          )
        : null,
      el(
        "div",
        { className: "rep-card-section" },
        el("h3", {}, "Skills"),
        rated.length
          ? el(
              "table",
              { className: "dir-table rep-card-skills" },
              el("thead", {}, el("tr", {}, el("th", {}, "Skill"), el("th", { className: "num" }, "Start"), el("th", { className: "num" }, "Now"), el("th", {}, ""), el("th", { className: "num" }, "Change"))),
              el(
                "tbody",
                {},
                rated.map((s) =>
                  el(
                    "tr",
                    {},
                    el("td", {}, s.name),
                    el("td", { className: "num" }, fmtScore(s.then)),
                    el("td", { className: "num" }, el("strong", {}, fmtScore(s.now))),
                    el("td", { className: "rep-meter-cell" }, el("span", { className: "rep-meter", "data-score": String(Math.round(s.now)), "data-fill": String(Math.round(s.now * 2)) }, el("span", {}))),
                    el("td", { className: "num" }, fmtChange(s.change)),
                  ),
                ),
              ),
            )
          : el("p", { className: "meta" }, "No skills rated yet."),
      ),
      hitting || fielding
        ? el(
            "div",
            { className: "rep-card-section" },
            el("h3", {}, "Season stats"),
            el(
              "div",
              { className: "rep-card-stats" },
              hitting
                ? [
                    ["AVG", fmtRate(stats.rates.avg)],
                    ["OBP", fmtRate(stats.rates.obp)],
                    ["SLG", fmtRate(stats.rates.slg)],
                    ["OPS", fmtRate(stats.rates.ops)],
                    ["H", stats.counts.h],
                    ["R", stats.counts.r],
                    ["RBI", stats.counts.rbi],
                    ["SB", stats.counts.sb],
                  ].map(([k, v]) => el("span", {}, el("small", {}, k), el("strong", {}, String(v))))
                : null,
              fielding ? [["PO", stats.counts.po], ["A", stats.counts.a], ["E", stats.counts.e], ["FLD%", fmtRate(stats.rates.fpct)]].map(([k, v]) => el("span", {}, el("small", {}, k), el("strong", {}, String(v)))) : null,
            ),
          )
        : null,
      r.metrics.length
        ? el(
            "div",
            { className: "rep-card-section" },
            el("h3", {}, "Measurables"),
            el("div", { className: "rep-card-stats" }, r.metrics.map((m) => el("span", { className: m.pr_delta !== null && m.pr_delta !== undefined ? "pr" : "" }, el("small", {}, m.label), el("strong", {}, `${m.value} ${m.unit}`), metricSpark(m), m.pr_delta !== null && m.pr_delta !== undefined ? el("em", {}, "New best") : null))),
          )
        : null,
      r.drills.length ? el("div", { className: "rep-card-section" }, el("h3", {}, "Drills to practice"), el("ul", { className: "rep-card-list" }, r.drills.map((dr) => el("li", {}, dr.name, dr.frequency ? el("span", { className: "meta" }, ` · ${dr.frequency}`) : null)))) : null,
      r.notes.length ? el("div", { className: "rep-card-section" }, el("h3", {}, "From the coach"), el("ul", { className: "rep-card-list notes" }, r.notes.map((n) => el("li", {}, n.text, el("span", { className: "meta" }, ` · ${isoDay(n.created_at)}`))))) : null,
      r.upcoming.length && !opts.print ? el("div", { className: "rep-card-section" }, el("h3", {}, "Coming up"), el("ul", { className: "rep-card-list" }, r.upcoming.map((e) => el("li", {}, el("strong", {}, e.title), ` · ${shortDate(e.date)}${e.all_day || !e.start_time ? "" : ` ${fmtTime(e.start_time)}`}${e.location ? ` · ${e.location}` : ""}`)))) : null,
    );
  }

  function renderMyReport() {
    const me = state.player || {};
    const days = rep.days;
    const key = `${me.id}:${days}`;
    if (me.id && (!rep.mine || rep.mine.key !== key)) {
      rep.mine = { key, report: null, error: "" };
      fetchPlayerReport(me.id, days)
        .then((report) => {
          if (rep.mine && rep.mine.key === key) rep.mine.report = report;
        })
        .catch((error) => {
          if (rep.mine && rep.mine.key === key) rep.mine.error = error.message;
        })
        .finally(() => {
          if (shell.view === "reports") renderMyReport();
        });
    }
    const report = rep.mine && rep.mine.report;
    // Families see a report the way the coach sent it; they can't change its design.
    const sent = rep.openedMsg || [...(state.messages || [])].filter((m) => m.kind === "report").sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")))[0];
    rep.design = reportDesign(sent && sent.report_design);
    rep.summary = Boolean(sent && sent.report_summary);
    const close = () => {
      const back = rep.backTo || "home";
      rep.openedMsg = null;
      rep.backTo = "";
      go(back);
    };
    fill(
      pageView,
      pageTop("My report", [
        report ? el("button", { type: "button", className: "btn", onClick: () => printReportCards([report]) }, shellIcon("printer", "ico"), "Print") : null,
        el("button", { type: "button", className: "btn", onClick: close }, shellIcon("x", "ico"), "Close"),
      ].filter(Boolean)),
      el("div", { className: "filters rep-filters" }, periodChips(days, (d) => {
        rep.days = d;
        renderMyReport();
      })),
      report ? reportCard(report, { onClose: close, closeLabel: "Close report" }) : el("section", { className: "card" }, el("p", { className: rep.mine && rep.mine.error ? "form-error" : "empty" }, (rep.mine && rep.mine.error) || "Loading your report…")),
      el("p", { className: "privacy-note" }, "Your report is private to you, your family and your coaches."),
    );
  }

  // ----- Resources -----
  const RESOURCE_CATEGORIES = [
    { id: "rulebook", label: "Rule books", one: "Rule book" },
    { id: "league", label: "League documents", one: "League document" },
    { id: "waiver", label: "Waivers & forms", one: "Waiver or form" },
    { id: "equipment", label: "Uniforms & equipment", one: "Uniforms & equipment" },
    { id: "training", label: "Training videos", one: "Training video" },
    { id: "link", label: "Links", one: "Link" },
    { id: "other", label: "Other", one: "Other" },
  ];
  const RESOURCE_STATUS = [
    { id: "review", label: "Needs review" },
    { id: "shared", label: "Shared with players" },
    { id: "unshared", label: "Not shared" },
  ];
  const VIDEO_EXTS = ["mp4", "m4v", "mov", "webm"];
  const DRILL_CATEGORIES = [
    { id: "hitting", label: "Hitting", one: "Hitting drill" },
    { id: "pitching", label: "Pitching", one: "Pitching drill" },
    { id: "fielding", label: "Fielding", one: "Fielding drill" },
    { id: "throwing", label: "Throwing", one: "Throwing drill" },
    { id: "baserunning", label: "Baserunning", one: "Baserunning drill" },
    { id: "catching", label: "Catching", one: "Catching drill" },
    { id: "conditioning", label: "Conditioning", one: "Conditioning drill" },
    { id: "practice", label: "Practice plans", one: "Practice plan" },
    { id: "workout", label: "Workout plans", one: "Workout plan" },
    { id: "program", label: "Program sessions", one: "Program session" },
    { id: "other", label: "Other", one: "Other" },
  ];
  // Resources and Drills & Plans share this page code; each has its own state.
  const LIBRARIES = {
    resources: { id: "resources", title: "Resources", cats: RESOURCE_CATEGORIES, noun: "resource", fallback: "rulebook" },
    drills: { id: "drills", title: "Drills & Plans", cats: DRILL_CATEGORIES, noun: "file", fallback: "hitting" },
  };
  const BASE_CATS = { resources: RESOURCE_CATEGORIES, drills: DRILL_CATEGORIES };
  const NEW_CATEGORY = "__new";

  // Coach-added categories sit before "Other", which stays last.
  function setCustomCats(library, list) {
    const base = BASE_CATS[library];
    const custom = (list || []).map((c) => ({ id: c.id, label: c.label, one: c.label, custom: true }));
    LIBRARIES[library].cats = [...base.filter((c) => c.id !== "other"), ...custom, ...base.filter((c) => c.id === "other")];
  }

  function newLibraryState(library) {
    return { library, items: [], loaded: false, cats: new Set(), status: "", query: "", editing: null, kind: "file", sharing: null, flagging: null, deleted: [], retention: 30, bin: false, undo: null, note: "" };
  }
  const libraries = { resources: newLibraryState("resources"), drills: newLibraryState("drills") };
  let res = libraries.resources;
  function lib() {
    return LIBRARIES[res.library];
  }
  const resourceModal = document.getElementById("resource-modal");
  const resourceForm = document.getElementById("resource-form");
  const resourceFile = document.getElementById("resource-file");
  const resourceShareModal = document.getElementById("resource-share-modal");
  const resourceShareForm = document.getElementById("resource-share-form");
  const resourceSharePlayers = document.getElementById("resource-share-players");
  const resourceFlagModal = document.getElementById("resource-flag-modal");

  function resourceCategory(id, library) {
    const cats = LIBRARIES[library || res.library].cats;
    return cats.find((c) => c.id === id) || cats[cats.length - 1];
  }

  function fmtBytes(n) {
    const size = Number(n) || 0;
    if (size < 1024) return `${size} B`;
    if (size < 1024 * 1024) return `${Math.round(size / 1024)} KB`;
    return `${(size / (1024 * 1024)).toFixed(size < 10 * 1024 * 1024 ? 1 : 0)} MB`;
  }

  function resourceHost(url) {
    try {
      return new URL(url).hostname.replace(/^www\./, "");
    } catch (_error) {
      return url;
    }
  }

  function resourceFileUrl(item, download) {
    return `/api/resources/${encodeURIComponent(item.id)}/file${download ? "?download=1" : ""}`;
  }

  function unseenResources(library = "resources") {
    return isPlayerView() ? libraries[library].items.filter((r) => !r.seen).length : 0;
  }

  async function loadResources(library = "resources") {
    if (!state.role) return;
    const st = libraries[library];
    try {
      const data = await request(`/api/resources?library=${library}`);
      st.items = data.resources || [];
      setCustomCats(library, data.categories);
    } catch (_error) {
      st.items = [];
    }
    await loadDeletedResources(st);
    st.loaded = true;
    if (shell.view === library) {
      res = st;
      renderResources();
    } else renderSide();
  }

  async function loadDeletedResources(st = res) {
    if (!canContent()) {
      st.deleted = [];
      return;
    }
    try {
      const data = await request(`/api/resources/deleted?library=${st.library}`);
      st.deleted = data.resources || [];
      st.retention = data.retention_days || 30;
    } catch (_error) {
      st.deleted = [];
    }
  }

  function replaceResource(item) {
    const index = res.items.findIndex((r) => r.id === item.id);
    if (index >= 0) res.items[index] = item;
    else res.items.push(item);
    res.items.sort((a, b) => Number(Boolean(b.pinned)) - Number(Boolean(a.pinned)) || String(a.title).localeCompare(String(b.title)));
    renderResources();
  }

  function resourceInScope(item) {
    return !item.team_id || isPlayerView() || teamSelected(item.team_id);
  }

  function resourceMatches(item) {
    if (res.cats.size && !res.cats.has(item.category)) return false;
    if (res.status === "review" && !item.flagged) return false;
    if (res.status === "shared" && (!item.shared || item.shared === "none")) return false;
    if (res.status === "unshared" && item.shared && item.shared !== "none") return false;
    const q = res.query.trim().toLowerCase();
    if (q) {
      const hay = [item.title, item.notes, item.file_name, item.url, item.flag_note].join(" ").toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  }

  function resourceBadge(item) {
    const ext = item.kind === "link" ? "" : String(item.file_ext || "").toLowerCase();
    let label = ext ? ext.toUpperCase().slice(0, 4) : "LINK";
    if (VIDEO_EXTS.includes(ext)) label = "VIDEO";
    if (item.kind === "link" && /youtube\.com|youtu\.be|vimeo\.com|hudl\.com/i.test(item.url || "")) label = "VIDEO";
    if (item.kind === "link" && /\.pdf(?:[?#]|$)/i.test(item.url || "")) label = "PDF";
    return el("span", { className: `res-badge c-${item.category}`, "aria-hidden": "true" }, label);
  }

  function markResourceSeen(item) {
    if (isPlayerView() && !item.seen) {
      item.seen = true;
      request(`/api/resources/${encodeURIComponent(item.id)}/seen`, { method: "POST", body: "{}" }).catch(() => {});
      renderResources();
    }
  }

  function openResource(item) {
    const url = item.kind === "link" ? item.url : resourceFileUrl(item, false);
    window.open(url, "_blank", "noopener,noreferrer");
    markResourceSeen(item);
  }

  const resourcePreviewModal = document.getElementById("resource-preview-modal");
  const resourcePreviewBody = document.getElementById("resource-preview-body");
  let previewing = null;
  // Set instead of `previewing` when the dialog shows a message attachment.
  let previewingFile = null;

  // Only these hosts are allowed in frames by the page's Content-Security-Policy.
  function videoEmbedUrl(url) {
    let parsed;
    try {
      parsed = new URL(url);
    } catch (_error) {
      return "";
    }
    const host = parsed.hostname.replace(/^www\.|^m\./, "");
    let id = "";
    if (host === "youtu.be") id = parsed.pathname.slice(1);
    else if (host === "youtube.com" || host === "youtube-nocookie.com") {
      id = parsed.searchParams.get("v") || (parsed.pathname.match(/^\/(?:embed|shorts|live)\/([^/]+)/) || [])[1] || "";
    }
    if (/^[\w-]{6,20}$/.test(id)) return `https://www.youtube-nocookie.com/embed/${id}`;
    if (host === "vimeo.com" || host === "player.vimeo.com") {
      const vid = (parsed.pathname.match(/(\d{5,})/) || [])[1];
      if (vid) return `https://player.vimeo.com/video/${vid}`;
    }
    return "";
  }

  function previewContent(item) {
    const title = `Preview of ${item.title}`;
    if (item.kind === "link") {
      const embed = videoEmbedUrl(item.url);
      if (embed) {
        return el("iframe", {
          className: "preview-frame preview-video-frame",
          src: embed,
          title,
          allow: "autoplay; encrypted-media; fullscreen; picture-in-picture",
          allowfullscreen: true,
          referrerpolicy: "strict-origin-when-cross-origin",
        });
      }
      return el(
        "div",
        { className: "preview-none" },
        el("strong", {}, "Websites can't be previewed here"),
        el("span", { className: "meta" }, `${resourceHost(item.url)} only opens in its own window. Use Open in new window to view it.`),
      );
    }
    const ext = String(item.file_ext || "").toLowerCase();
    const src = resourceFileUrl(item, false);
    if (ext === "pdf" || ext === "txt") return el("iframe", { className: "preview-frame preview-doc", src, title });
    if (["jpg", "jpeg", "png", "gif", "webp"].includes(ext)) return el("img", { className: "preview-image", src, alt: item.title });
    if (["mp4", "m4v", "mov", "webm"].includes(ext)) return el("video", { className: "preview-media", src, controls: true, preload: "metadata" });
    if (["mp3", "m4a"].includes(ext)) return el("audio", { className: "preview-audio", src, controls: true, preload: "metadata" });
    return el(
      "div",
      { className: "preview-none" },
      el("strong", {}, `${ext ? ext.toUpperCase() : "This"} files can't be previewed here`),
      el("span", { className: "meta" }, "Download it to open it in its own app, or use Open in new window."),
    );
  }

  function previewResource(item) {
    previewing = item;
    previewingFile = null;
    fill(document.getElementById("resource-preview-badge"), resourceBadge(item));
    document.getElementById("resource-preview-title").textContent = item.title;
    const team = item.team_id ? teamById(item.team_id) : null;
    document.getElementById("resource-preview-meta").textContent = [
      resourceCategory(item.category).one,
      item.kind === "link" ? resourceHost(item.url) : [String(item.file_ext || "").toUpperCase(), fmtBytes(item.file_size)].filter(Boolean).join(" · "),
      !isPlayerView() && shell.teams.length > 1 ? (team ? team.name : "All teams") : "",
    ].filter(Boolean).join(" · ");
    const notes = document.getElementById("resource-preview-notes");
    notes.textContent = item.notes || "";
    notes.classList.toggle("hidden", !item.notes);
    document.getElementById("resource-preview-open").textContent = item.kind === "link" ? "Open link in new window" : "Open in new window";
    document.getElementById("resource-preview-download").classList.toggle("hidden", item.kind !== "file");
    fill(resourcePreviewBody, previewContent(item));
    showDialog(resourcePreviewModal);
    document.getElementById("resource-preview-close").focus();
    markResourceSeen(item);
  }

  function previewAttachment(m) {
    const a = m.attachment;
    if (!a) return;
    const url = `/api/messages/${encodeURIComponent(m.id)}/attachment`;
    previewing = null;
    previewingFile = { url, download: `${url}?download=1` };
    const name = a.name || "Attachment";
    fill(document.getElementById("resource-preview-badge"), resourceBadge({ kind: "file", file_ext: "pdf", category: "league" }));
    document.getElementById("resource-preview-title").textContent = name;
    document.getElementById("resource-preview-meta").textContent = [
      "PDF",
      a.size ? `${Math.max(1, Math.round(a.size / 1024))} KB` : "",
      m.created_by ? `From ${m.created_by}` : "",
    ].filter(Boolean).join(" · ");
    document.getElementById("resource-preview-notes").classList.add("hidden");
    document.getElementById("resource-preview-open").textContent = "Open to print";
    document.getElementById("resource-preview-download").classList.remove("hidden");
    fill(resourcePreviewBody, el("iframe", { className: "preview-frame preview-doc", src: url, title: `Preview of ${name}` }));
    showDialog(resourcePreviewModal);
    document.getElementById("resource-preview-close").focus();
  }

  document.getElementById("resource-preview-open").addEventListener("click", () => {
    if (previewing) openResource(previewing);
    else if (previewingFile) window.open(previewingFile.url, "_blank", "noopener");
  });
  document.getElementById("resource-preview-download").addEventListener("click", () => {
    if (previewing) window.location.href = resourceFileUrl(previewing, true);
    else if (previewingFile) window.location.href = previewingFile.download;
  });
  document.getElementById("resource-preview-close").addEventListener("click", () => hideDialog(resourcePreviewModal));
  resourcePreviewModal.addEventListener("click", (event) => {
    if (event.target === resourcePreviewModal) hideDialog(resourcePreviewModal);
  });
  // Emptying the body stops a playing video and drops the embedded document.
  resourcePreviewModal.addEventListener("close", () => {
    fill(resourcePreviewBody);
    previewing = null;
    previewingFile = null;
  });

  async function copyResourceLink(item) {
    const url = item.kind === "link" ? item.url : new URL(resourceFileUrl(item, false), window.location.href).href;
    try {
      await navigator.clipboard.writeText(url);
      res.note = `Copied the link to "${item.title}".`;
    } catch (_error) {
      window.prompt("Copy this link:", url);
    }
    renderResources();
  }

  function resourceMenu(item, row, x, y) {
    const shared = item.shared && item.shared !== "none";
    const groups = [
      {
        label: "Open",
        items: [
          { label: "Preview", icon: "search", action: () => previewResource(item) },
          { label: item.kind === "link" ? "Open link in new window" : "Open in new window", icon: "view", action: () => openResource(item) },
          item.kind === "file"
            ? { label: "Download", icon: "download", action: () => { window.location.href = resourceFileUrl(item, true); } }
            : null,
          { label: "Copy link", icon: "copy", action: () => copyResourceLink(item) },
        ].filter(Boolean),
      },
    ];
    if (canContent()) {
      groups.push(
        {
          label: "Players",
          items: [
            { label: shared ? "Send to more players" : "Send to players", icon: "send", action: () => openShareModal(item) },
            shared ? { label: "Stop sharing", icon: "unshare", action: () => stopSharing(item) } : null,
          ].filter(Boolean),
        },
        {
          label: "Organize",
          items: [
            { label: "Edit details", icon: "edit", action: () => openResourceModal(item) },
            { label: item.pinned ? "Unpin" : "Pin to top", icon: "pin", action: () => pinResource(item, !item.pinned) },
            item.flagged
              ? { label: "Mark as reviewed", icon: "check", action: () => flagResource(item, false, "") }
              : { label: "Flag for review", icon: "flag", action: () => openFlagModal(item) },
          ],
        },
        { label: "Remove", items: [{ label: "Delete", icon: "delete", danger: true, action: () => deleteResource(item) }] },
      );
    }
    showContextMenu({
      title: item.title,
      sub: resourceCategory(item.category).one,
      badge: resourceBadge(item),
      groups,
      row,
      x,
      y,
    });
  }

  function shareStatus(item, noSeen) {
    if (!item.shared || item.shared === "none") return el("span", { className: "res-share off" }, "Not shared");
    const who = item.shared === "team" ? "Team" : plural(item.audience_count || 0, "player");
    const opened = item.audience_count && !noSeen ? `${item.seen_count || 0} of ${item.audience_count} opened` : "";
    return el(
      "span",
      { className: "res-share on", title: noSeen ? "" : item.seen_names && item.seen_names.length ? `Opened by ${item.seen_names.join(", ")}` : "No one has opened it yet" },
      el("span", { className: "res-share-who" }, shellIcon("users", "ico ico-sm"), `Shared · ${who}`),
      opened ? el("span", { className: "res-share-seen" }, opened) : null,
    );
  }

  function resourceRow(item) {
    const player = isPlayerView();
    const team = item.team_id ? teamById(item.team_id) : null;
    const facts = [
      item.kind === "link" ? resourceHost(item.url) : [String(item.file_ext || "").toUpperCase(), fmtBytes(item.file_size)].filter(Boolean).join(" · "),
      !player && shell.teams.length > 1 ? (team ? team.name : "All teams") : "",
      `Added ${formatDay(item.created_at)}${!player && item.created_by ? ` by ${item.created_by}` : ""}`,
    ].filter(Boolean);
    const row = el(
      "li",
      {
        className: "res-row" + (item.flagged && !player ? " flagged" : "") + (player && !item.seen ? " unseen" : ""),
        tabIndex: 0,
        onContextmenu: (e) => {
          e.preventDefault();
          resourceMenu(item, row, e.clientX, e.clientY);
        },
        onKeydown: (e) => {
          if (e.target !== row) return;
          if (e.key === "Enter") openResource(item);
          if (e.key === " ") {
            e.preventDefault();
            previewResource(item);
          }
          if (e.key === "ContextMenu" || (e.shiftKey && e.key === "F10")) {
            e.preventDefault();
            const box = row.getBoundingClientRect();
            resourceMenu(item, row, box.left + 24, box.bottom);
          }
        },
      },
      resourceBadge(item),
      el(
        "div",
        { className: "res-main" },
        el(
          "button",
          { type: "button", className: "res-title", title: "Preview", onClick: () => previewResource(item) },
          item.pinned ? el("span", { className: "res-pin", title: "Pinned" }, menuIcon("pin")) : null,
          item.title,
          player && !item.seen ? el("span", { className: "res-new" }, "New") : null,
        ),
        el("p", { className: "res-meta" }, facts.join(" · ")),
        item.notes ? el("p", { className: "res-notes", title: item.notes }, item.notes) : null,
        item.flagged && !player
          ? el(
              "p",
              { className: "res-flag" },
              menuIcon("flag"),
              el("span", {}, el("strong", {}, "Needs review"), item.flag_note ? `: ${item.flag_note}` : "", item.flagged_by ? ` (${item.flagged_by})` : ""),
            )
          : null,
      ),
      player ? null : shareStatus(item),
      el(
        "div",
        { className: "res-actions" },
        el("button", { type: "button", className: "btn btn-sm", onClick: () => previewResource(item) }, "Preview"),
        el("button", { type: "button", className: "btn btn-sm", onClick: () => openResource(item) }, item.kind === "link" ? "Open link" : "Open"),
        canContent()
          ? el("button", { type: "button", className: "btn btn-sm", onClick: () => openShareModal(item) }, menuIcon("send"), "Send")
          : null,
        el(
          "button",
          {
            type: "button",
            className: "icon-btn res-more",
            "aria-label": `More actions for ${item.title}`,
            "aria-haspopup": "menu",
            title: "More actions",
            onClick: (e) => {
              const box = e.currentTarget.getBoundingClientRect();
              resourceMenu(item, row, box.right - 220, box.bottom + 4);
            },
          },
          menuIcon("more"),
        ),
      ),
    );
    return row;
  }

  function renderResources() {
    if (shell.view !== res.library) return;
    renderSide();
    const player = isPlayerView();
    const content = canContent();
    if (res.bin && content) {
      renderResourceBin();
      return;
    }
    const scoped = res.items.filter(resourceInScope);
    const counts = { all: scoped.length };
    const cats = lib().cats;
    cats.forEach((c) => {
      counts[c.id] = scoped.filter((r) => r.category === c.id).length;
    });
    const statusCounts = {
      review: scoped.filter((r) => r.flagged).length,
      shared: scoped.filter((r) => r.shared && r.shared !== "none").length,
      unshared: scoped.filter((r) => !r.shared || r.shared === "none").length,
    };
    const shown = scoped.filter(resourceMatches);

    const actions = content
      ? [
          el("button", { type: "button", className: "btn", onClick: () => openResourceModal(null, "link") }, menuIcon("link"), "Add link"),
          el("button", { type: "button", className: "btn btn-primary", onClick: () => openResourceModal(null, "file") }, menuIcon("upload"), "Upload document"),
        ]
      : [];
    if (content && res.library === "drills") {
      actions.unshift(el("button", { type: "button", className: "btn", onClick: () => openProgramModal(null) }, menuIcon("copy"), "New program"));
    }

    const search = el("input", {
      type: "search",
      className: "res-search-input",
      placeholder: "Search titles, notes and links",
      "aria-label": "Search resources",
      value: res.query,
    });
    search.addEventListener("input", () => {
      res.query = search.value;
      const matching = scoped.filter(resourceMatches);
      fill(listHost, resourceList(matching, content, player));
      fill(groupTools, resourceGroupTools(matching));
      updateSummary();
    });

    const shownCats = cats.filter((c) => res.library !== "drills" || counts[c.id] || res.cats.has(c.id));
    const pickedCats = shownCats.filter((c) => res.cats.has(c.id));
    const catMenu = el(
      "div",
      { className: "cat-filter" },
      pickMenu({
        key: "res-cats",
        icon: "grid",
        title: "Categories",
        summary: !res.cats.size ? `Everything (${counts.all})` : pickedCats.length === 1 ? pickedCats[0].label : `${pickedCats.length} categories`,
        active: res.cats.size > 0,
        label: "Show categories",
        allOption: {
          key: "all",
          label: "Everything",
          sub: counts.all,
          checked: !res.cats.size,
          onPick: () => {
            res.cats.clear();
            renderResources();
          },
        },
        options: shownCats.map((c) => ({
          key: c.id,
          label: c.label,
          sub: counts[c.id],
          lead: el("span", { className: `type-dot c-${c.id}` }),
          checked: res.cats.has(c.id),
          onPick: () => {
            if (res.cats.has(c.id)) res.cats.delete(c.id);
            else res.cats.add(c.id);
            renderResources();
          },
        })),
      }),
    );

    const statusChips = player
      ? null
      : el(
          "div",
          { className: "chips", role: "group", "aria-label": "Status" },
          RESOURCE_STATUS.map((s) =>
            el(
              "button",
              {
                type: "button",
                className: `chip s-chip s-${s.id}` + (res.status === s.id ? " on" : ""),
                "aria-pressed": String(res.status === s.id),
                onClick: () => {
                  res.status = res.status === s.id ? "" : s.id;
                  renderResources();
                },
              },
              menuIcon({ review: "flag", shared: "send", unshared: "unshare" }[s.id]),
              s.label,
              el("span", { className: "chip-count" }, String(statusCounts[s.id])),
            ),
          ),
          content
            ? el(
                "button",
                {
                  type: "button",
                  className: "chip s-chip s-deleted res-bin-chip",
                  title: `Deleted items are kept for ${res.retention} days`,
                  onClick: () => {
                    res.bin = true;
                    renderResources();
                  },
                },
                menuIcon("delete"),
                "Recently deleted",
                el("span", { className: "chip-count" }, String(res.deleted.filter(resourceInScope).length)),
              )
            : null,
        );

    const summary = el("p", { className: "meta res-summary", role: "status" });
    const listHost = el("div", { className: "res-groups" }, resourceList(shown, content, player));
    function updateSummary() {
      const n = scoped.filter(resourceMatches).length;
      const parts = [`Showing ${plural(n, lib().noun)}${n !== scoped.length ? ` of ${scoped.length}` : ""}`];
      if (!player && statusCounts.review) parts.push(`${statusCounts.review} flagged for review`);
      if (player && unseenResources(res.library)) parts.push(`${unseenResources(res.library)} new`);
      fill(summary, parts.join(" · "), resourceNote());
    }
    updateSummary();
    res.note = "";
    res.undo = null;

    const groupTools = el("div", { className: "res-group-tools-host" }, resourceGroupTools(shown));
    fill(
      pageView,
      pageTop(lib().title, actions, statusChips),
      res.library === "drills" ? practicePlansSection(content, player) : null,
      res.library === "drills" ? programsSection(content, player) : null,
      el(
        "section",
        { className: "card res-card" },
        res.library === "drills" ? el("div", { className: "res-card-head" }, el("h2", { className: "res-card-title" }, "Library"), groupTools) : null,
        el(
          "div",
          { className: "res-toolbar" },
          el("label", { className: "res-search" }, menuIcon("search"), search),
        ),
        el("div", { className: "filters res-filter-row" }, catMenu, teamChips(renderResources)),
        res.library === "drills" ? summary : el("div", { className: "res-summary-row" }, summary, groupTools),
        listHost,
        player ? el("p", { className: "privacy-note" }, `You see the ${res.library === "drills" ? "drills and plans" : "resources"} your coaches have shared with you.`) : null,
      ),
    );
  }

  function resourceList(items, content, player) {
    const drills = res.library === "drills";
    if (!res.loaded) return el("p", { className: "empty" }, drills ? "Loading drills and plans…" : "Loading resources…");
    if (!res.items.length) {
      if (player) {
        return el(
          "p",
          { className: "empty res-empty" },
          drills
            ? "No drills or plans have been shared with you yet. Workouts and drills from your coaches will show up here."
            : "Nothing has been shared with you yet. Rule books, forms and videos from your coaches will show up here.",
        );
      }
      return el(
        "div",
        { className: "res-empty" },
        el("h2", {}, drills ? "Build the team's drill library" : "Keep the team's paperwork in one place"),
        el(
          "p",
          { className: "meta" },
          drills
            ? "Upload drill sheets, practice plans and workouts, or add links to drill videos. Then send them to players and see who has opened them."
            : "Upload rule books, league documents and waivers, or add links to training videos and league sites. Then send them to players and see who has opened them.",
        ),
        content
          ? el(
              "div",
              { className: "row" },
              el("button", { type: "button", className: "btn btn-primary", onClick: () => openResourceModal(null, "file") }, menuIcon("upload"), "Upload document"),
              el("button", { type: "button", className: "btn", onClick: () => openResourceModal(null, "link") }, menuIcon("link"), "Add link"),
            )
          : null,
      );
    }
    if (!items.length) {
      return el(
        "p",
        { className: "empty res-empty" },
        "Nothing matches these filters. ",
        el(
          "button",
          {
            type: "button",
            className: "link-btn",
            onClick: () => {
              res.cats.clear();
              res.status = "";
              res.query = "";
              renderResources();
            },
          },
          "Show everything",
        ),
      );
    }
    const groups = [];
    const pinned = items.filter((r) => r.pinned);
    if (pinned.length) groups.push({ label: "Pinned", items: pinned });
    lib().cats.forEach((c) => {
      const list = items.filter((r) => !r.pinned && r.category === c.id);
      if (list.length) groups.push({ label: c.label, cat: c.id, items: list });
    });
    const collapsed = collapsedGroups();
    const searching = Boolean(res.query.trim());
    return groups.map((g) => {
      const key = g.cat || "pinned";
      const open = searching || !collapsed.has(key);
      const listId = `res-group-${res.library}-${key}`;
      return el(
        "section",
        { className: "res-group" + (open ? "" : " collapsed") },
        el(
          "h2",
          { className: "res-group-title" },
          el(
            "button",
            {
              type: "button",
              className: "res-group-toggle",
              "aria-expanded": String(open),
              "aria-controls": listId,
              title: open ? `Collapse ${g.label}` : `Expand ${g.label}`,
              onClick: () => toggleGroup(key),
            },
            shellIcon(open ? "chevD" : "chevR", "ico ico-sm res-group-chev"),
            g.cat ? el("span", { className: `type-dot c-${g.cat}` }) : menuIcon("pin"),
            g.label,
            el("span", { className: "chip-count" }, String(g.items.length)),
          ),
        ),
        open ? el("ul", { className: "res-list", id: listId }, g.items.map(resourceRow)) : null,
      );
    });
  }

  function resourceGroupKeys(items) {
    const keys = items.some((r) => r.pinned) ? ["pinned"] : [];
    lib().cats.forEach((c) => {
      if (items.some((r) => !r.pinned && r.category === c.id)) keys.push(c.id);
    });
    return keys;
  }

  function resourceGroupTools(items) {
    const keys = resourceGroupKeys(items);
    if (keys.length < 2) return null;
    const collapsed = collapsedGroups();
    const searching = Boolean(res.query.trim());
    const allOpen = searching || keys.every((k) => !collapsed.has(k));
    const allClosed = searching || keys.every((k) => collapsed.has(k));
    const tool = (icon, label, disabled, collapse) =>
      el(
        "button",
        {
          type: "button",
          className: "icon-btn res-group-tool",
          title: searching ? "Groups stay open while searching" : label,
          "aria-label": label,
          disabled,
          onClick: () => setAllGroups(keys, collapse),
        },
        shellIcon(icon, "ico ico-sm"),
      );
    return el(
      "div",
      { className: "res-group-tools", role: "group", "aria-label": "Groups" },
      tool("expandAll", "Expand all", allOpen, false),
      tool("collapseAll", "Collapse all", allClosed, true),
    );
  }

  function setAllGroups(keys, collapse) {
    const collapsed = collapsedGroups();
    keys.forEach((k) => (collapse ? collapsed.add(k) : collapsed.delete(k)));
    writeStored(`idev.resGroups.${res.library}`, [...collapsed].join(","));
    renderResources();
  }

  function collapsedGroups() {
    return new Set(readStored(`idev.resGroups.${res.library}`, "").split(",").filter(Boolean));
  }

  function toggleGroup(key) {
    const collapsed = collapsedGroups();
    if (collapsed.has(key)) collapsed.delete(key);
    else collapsed.add(key);
    writeStored(`idev.resGroups.${res.library}`, [...collapsed].join(","));
    renderResources();
  }

  // Add / edit dialog
  function setResourceKind(kind) {
    res.kind = kind;
    resourceForm.querySelectorAll(".resource-kind .seg-btn").forEach((b) => {
      const on = b.getAttribute("data-kind") === kind;
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", String(on));
    });
    document.getElementById("resource-drop").classList.toggle("hidden", kind !== "file" || Boolean(res.editing));
    document.getElementById("resource-url-label").classList.toggle("hidden", kind !== "link");
    document.getElementById("resource-url").required = kind === "link";
  }

  function resourceError(message) {
    const box = document.getElementById("resource-error");
    box.textContent = message || "";
    box.classList.toggle("hidden", !message);
  }

  function openResourceModal(item, kind) {
    closePlayerMenu();
    res.editing = item;
    resourceForm.reset();
    resourceError("");
    const teamSelect = document.getElementById("resource-team");
    const limited = state.role === "staff" && !canAdmin();
    fill(
      teamSelect,
      limited ? null : el("option", { value: "" }, "All teams"),
      shell.teams.filter((t) => !t.archived || (item && item.team_id === t.id)).map((t) => el("option", { value: t.id }, t.name)),
    );
    document.getElementById("resource-team-label").classList.toggle("hidden", shell.teams.length < 2 && !limited);
    fillCategorySelect();
    showNewCategory(false);
    const drills = res.library === "drills";
    document.getElementById("resource-title").placeholder = drills ? "e.g. Soft toss drill" : "e.g. 2027 USA Softball rule book";
    resourceForm.querySelector(".resource-kind").classList.toggle("hidden", Boolean(item));
    document.getElementById("resource-modal-title").textContent = item
      ? drills ? "Edit drill or plan" : "Edit resource"
      : drills ? "Add a drill or plan" : "Add a resource";
    document.getElementById("resource-save").textContent = item ? "Save changes" : drills ? "Add to library" : "Add resource";
    document.getElementById("resource-drop-title").textContent = "Choose a file or drop it here";
    if (item) {
      document.getElementById("resource-title").value = item.title;
      document.getElementById("resource-category").value = item.category;
      teamSelect.value = item.team_id || "";
      document.getElementById("resource-notes").value = item.notes || "";
      document.getElementById("resource-url").value = item.url || "";
      setResourceKind(item.kind);
    } else {
      const picked = shell.teams.filter((t) => shell.teamSel.has(t.id));
      teamSelect.value = picked.length === 1 ? picked[0].id : teamSelect.options[0] ? teamSelect.options[0].value : "";
      document.getElementById("resource-category").value =
        res.cats.size === 1 ? [...res.cats][0] : kind === "link" && !drills ? "link" : lib().fallback;
      setResourceKind(kind || "file");
    }
    showDialog(resourceModal);
    (item || kind === "link" ? document.getElementById(item ? "resource-title" : "resource-url") : resourceFile).focus();
  }

  function fillCategorySelect() {
    fill(
      document.getElementById("resource-category"),
      lib().cats.map((c) => el("option", { value: c.id }, c.one)),
      el("option", { value: NEW_CATEGORY }, "+ New category…"),
    );
  }

  let categoryBeforeNew = "";
  function showNewCategory(on) {
    const row = document.getElementById("resource-newcat");
    row.classList.toggle("hidden", !on);
    const name = document.getElementById("resource-newcat-name");
    if (on) {
      name.value = "";
      name.focus();
    }
  }

  async function addNewCategory() {
    const name = document.getElementById("resource-newcat-name");
    const select = document.getElementById("resource-category");
    const error = document.getElementById("resource-error");
    const label = name.value.trim();
    if (!label) {
      name.focus();
      return;
    }
    try {
      const out = await request("/api/resources/categories", { method: "POST", body: JSON.stringify({ library: res.library, label }) });
      setCustomCats(res.library, out.categories);
      fillCategorySelect();
      select.value = out.category.id;
      error.classList.add("hidden");
      showNewCategory(false);
      select.focus();
      if (shell.view === res.library) renderResources();
    } catch (err) {
      error.textContent = err.message;
      error.classList.remove("hidden");
      name.focus();
    }
  }

  document.getElementById("resource-category").addEventListener("focus", (e) => {
    if (e.target.value !== NEW_CATEGORY) categoryBeforeNew = e.target.value;
  });
  document.getElementById("resource-category").addEventListener("change", (e) => {
    if (e.target.value !== NEW_CATEGORY) {
      categoryBeforeNew = e.target.value;
      return;
    }
    e.target.value = categoryBeforeNew || lib().fallback;
    showNewCategory(true);
  });
  document.getElementById("resource-newcat-add").addEventListener("click", addNewCategory);
  document.getElementById("resource-newcat-cancel").addEventListener("click", () => {
    showNewCategory(false);
    document.getElementById("resource-category").focus();
  });
  document.getElementById("resource-newcat-name").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      addNewCategory();
    } else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      showNewCategory(false);
      document.getElementById("resource-category").focus();
    }
  });

  function guessCategory(name) {
    const lower = name.toLowerCase();
    if (res.library === "drills") {
      if (/practice|pre-?game|warm-?up plan/.test(lower)) return "practice";
      if (/workout|strength|lift|conditioning plan|arm care/.test(lower)) return "workout";
      if (/pitch|changeup|drop ?ball|rise ?ball|windmill/.test(lower)) return "pitching";
      if (/catch(er|ing)|block/.test(lower)) return "catching";
      if (/hit|swing|tee|toss|bunt|batting/.test(lower)) return "hitting";
      if (/field|ground ?ball|fly ?ball|infield|outfield/.test(lower)) return "fielding";
      if (/throw|long toss/.test(lower)) return "throwing";
      if (/base ?run|steal|slide|sprint/.test(lower)) return "baserunning";
      if (/agility|speed|conditioning|stretch|warm/.test(lower)) return "conditioning";
      return "";
    }
    if (/\.(mp4|m4v|mov|webm)$/.test(lower) || /youtube\.com|youtu\.be|vimeo\.com|hudl\.com/.test(lower)) return "training";
    if (/uniform|jersey|equipment|helmet|cleat|glove|mitt|\bbats?\b|gear|sizing/.test(lower)) return "equipment";
    if (/waiver|release|consent|medical|form|registration/.test(lower)) return "waiver";
    if (/rule|bylaw|handbook/.test(lower)) return "rulebook";
    if (/league|schedule|standings|tournament/.test(lower)) return "league";
    return "";
  }

  function pickedFile(file) {
    if (!file) return;
    document.getElementById("resource-drop-title").textContent = `${file.name} · ${fmtBytes(file.size)}`;
    const title = document.getElementById("resource-title");
    if (!title.value.trim()) title.value = file.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
    const guess = guessCategory(file.name);
    if (guess) document.getElementById("resource-category").value = guess;
  }

  resourceForm.querySelectorAll(".resource-kind .seg-btn").forEach((b) =>
    b.addEventListener("click", () => {
      setResourceKind(b.getAttribute("data-kind"));
      const category = document.getElementById("resource-category");
      if (res.kind === "link" && category.value === "rulebook") category.value = "link";
    }),
  );
  resourceFile.addEventListener("change", () => pickedFile(resourceFile.files[0]));
  const resourceDrop = document.getElementById("resource-drop");
  ["dragenter", "dragover"].forEach((type) =>
    resourceDrop.addEventListener(type, (e) => {
      e.preventDefault();
      resourceDrop.classList.add("dragging");
    }),
  );
  ["dragleave", "drop"].forEach((type) => resourceDrop.addEventListener(type, () => resourceDrop.classList.remove("dragging")));
  resourceDrop.addEventListener("drop", (e) => {
    e.preventDefault();
    const file = e.dataTransfer && e.dataTransfer.files[0];
    if (!file) return;
    const transfer = new DataTransfer();
    transfer.items.add(file);
    resourceFile.files = transfer.files;
    pickedFile(file);
  });
  document.getElementById("resource-url").addEventListener("change", (e) => {
    const guess = guessCategory(e.target.value);
    if (guess === "training" && res.library === "resources") document.getElementById("resource-category").value = "training";
  });
  document.getElementById("cancel-resource").addEventListener("click", () => hideDialog(resourceModal));

  function uploadResource(file, meta, onProgress) {
    return new Promise((resolve, reject) => {
      const params = new URLSearchParams(meta);
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `/api/resources/upload?${params}`);
      xhr.setRequestHeader("X-CSRF-Token", state.csrf || "");
      xhr.setRequestHeader("X-File-Name", encodeURIComponent(file.name));
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.upload.addEventListener("progress", (e) => {
        if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
      });
      xhr.addEventListener("load", () => {
        let payload = {};
        try {
          payload = JSON.parse(xhr.responseText || "{}");
        } catch (_error) {
          payload = {};
        }
        if (xhr.status >= 200 && xhr.status < 300) resolve(payload);
        else reject(new Error(payload.error || "The upload didn't finish. Try again."));
      });
      xhr.addEventListener("error", () => reject(new Error("The upload was interrupted. Check the connection and try again.")));
      xhr.send(file);
    });
  }

  const MAX_UPLOAD = 100 * 1024 * 1024;
  resourceForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    resourceError("");
    const save = document.getElementById("resource-save");
    const label = save.textContent;
    const body = {
      title: document.getElementById("resource-title").value.trim(),
      category: document.getElementById("resource-category").value,
      team_id: document.getElementById("resource-team").value,
      notes: document.getElementById("resource-notes").value,
      library: res.library,
    };
    save.disabled = true;
    try {
      let item;
      if (res.editing) {
        if (res.editing.kind === "link") body.url = document.getElementById("resource-url").value.trim();
        item = await request(`/api/resources/${encodeURIComponent(res.editing.id)}`, { method: "PUT", body: JSON.stringify(body) });
      } else if (res.kind === "link") {
        body.url = document.getElementById("resource-url").value.trim();
        item = await request("/api/resources", { method: "POST", body: JSON.stringify(body) });
      } else {
        const file = resourceFile.files && resourceFile.files[0];
        if (!file) throw new Error("Choose a file to upload.");
        if (file.size > MAX_UPLOAD) throw new Error("That file is over 100 MB. Upload long videos to YouTube or Hudl and add them as a link.");
        item = await uploadResource(file, body, (pct) => {
          save.textContent = `Uploading ${pct}%`;
        });
      }
      hideDialog(resourceModal);
      res.note = res.editing ? `Saved "${item.title}".` : `Added "${item.title}".`;
      replaceResource(item);
    } catch (error) {
      resourceError(error.message);
    } finally {
      save.disabled = false;
      save.textContent = label;
    }
  });

  // Send to players
  function openShareModal(item, program) {
    closePlayerMenu();
    res.sharing = item;
    res.sharingProgram = Boolean(program);
    resourceShareForm.reset();
    const roster = state.players
      .filter((p) => (item.team_id ? p.team_id === item.team_id : teamSelected(p.team_id)))
      .sort((a, b) => String(a.name).localeCompare(String(b.name)));
    const team = item.team_id ? teamById(item.team_id) : null;
    document.getElementById("resource-share-title").textContent = `Send "${item.title}"`;
    document.getElementById("resource-share-intro").textContent =
      item.shared && item.shared !== "none"
        ? `Already shared with ${item.shared === "team" ? "the whole team" : plural(item.audience_count || 0, "player")}${program ? "" : `; ${item.seen_count || 0} opened it`}. Sending again reminds them.`
        : program
          ? `Players get all ${plural((item.items || []).length, "file")} in this program on their Drills & Plans page, with one message about it.`
          : `Players see it on their ${lib().title} page. Only shared items are visible to players.`;
    document.getElementById("resource-share-team-label").textContent = `The whole team${team ? ` (${team.name})` : ""} · ${plural(roster.length, "player")}`;
    const already = new Set(item.shared === "players" ? item.shared_player_ids || [] : []);
    fill(
      resourceSharePlayers,
      roster.length
        ? roster.map((p) =>
            el(
              "label",
              {},
              el("input", { type: "checkbox", name: "share-player", value: p.id, checked: already.has(p.id) }),
              p.number !== null && p.number !== undefined && p.number !== "" ? `#${p.number} ${p.name}` : p.name,
            ),
          )
        : el("p", { className: "meta" }, "No players on this team yet."),
    );
    if (item.shared === "players") resourceShareForm.querySelector('input[value="players"]').checked = true;
    syncShareChoice();
    showDialog(resourceShareModal);
  }

  function syncShareChoice() {
    const picking = resourceShareForm.querySelector('input[name="share-audience"]:checked').value === "players";
    resourceSharePlayers.classList.toggle("hidden", !picking);
  }

  resourceShareForm.addEventListener("change", (e) => {
    if (e.target.name === "share-audience") syncShareChoice();
  });
  document.getElementById("cancel-resource-share").addEventListener("click", () => hideDialog(resourceShareModal));
  resourceShareForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const item = res.sharing;
    if (!item) return;
    const audience = resourceShareForm.querySelector('input[name="share-audience"]:checked').value;
    const ids = [...resourceSharePlayers.querySelectorAll("input:checked")].map((b) => b.value);
    if (audience === "players" && !ids.length) {
      showError("Pick at least one player, or choose the whole team.");
      return;
    }
    const send = document.getElementById("resource-share-send");
    send.disabled = true;
    try {
      const base = res.sharingProgram ? "programs" : "resources";
      const result = await request(`/api/${base}/${encodeURIComponent(item.id)}/share`, {
        method: "POST",
        body: JSON.stringify({
          audience,
          player_ids: ids,
          message: document.getElementById("resource-share-message").value,
          notify: document.getElementById("resource-share-notify").checked,
        }),
      });
      hideDialog(resourceShareModal);
      if (res.sharingProgram) await loadResources("drills");
      res.note = result.notified ? `Sent "${item.title}" to ${plural(result.notified, "player")}.` : `Shared "${item.title}".`;
      if (res.sharingProgram) replaceProgram(result);
      else replaceResource(result);
      loadMessages();
    } catch (error) {
      showError(error.message);
    } finally {
      send.disabled = false;
    }
  });

  async function stopSharing(item) {
    if (!window.confirm(`Stop sharing "${item.title}"? Players won't see it on their ${lib().title} page anymore.`)) return;
    try {
      const result = await request(`/api/resources/${encodeURIComponent(item.id)}/share`, { method: "POST", body: JSON.stringify({ audience: "none" }) });
      res.note = `"${item.title}" is no longer shared.`;
      replaceResource(result);
    } catch (error) {
      showError(error.message);
    }
  }

  // Flag, pin, delete
  function openFlagModal(item) {
    res.flagging = item;
    document.getElementById("resource-flag-form").reset();
    document.getElementById("resource-flag-title").textContent = `Flag "${item.title}" for review`;
    showDialog(resourceFlagModal);
    document.getElementById("resource-flag-note").focus();
  }

  document.getElementById("cancel-resource-flag").addEventListener("click", () => hideDialog(resourceFlagModal));
  document.getElementById("resource-flag-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!res.flagging) return;
    await flagResource(res.flagging, true, document.getElementById("resource-flag-note").value);
    hideDialog(resourceFlagModal);
  });

  async function flagResource(item, flagged, note) {
    try {
      const result = await request(`/api/resources/${encodeURIComponent(item.id)}/flag`, { method: "POST", body: JSON.stringify({ flagged, note }) });
      res.note = flagged ? `Flagged "${item.title}" for review.` : `Marked "${item.title}" as reviewed.`;
      replaceResource(result);
    } catch (error) {
      showError(error.message);
    }
  }

  async function pinResource(item, pinned) {
    try {
      replaceResource(await request(`/api/resources/${encodeURIComponent(item.id)}/pin`, { method: "POST", body: JSON.stringify({ pinned }) }));
    } catch (error) {
      showError(error.message);
    }
  }

  function resourceNote() {
    if (!res.note) return null;
    const undo = res.undo;
    return el(
      "span",
      { className: "res-note" },
      ` · ${res.note}`,
      undo
        ? el("button", { type: "button", className: "link-btn res-undo", onClick: () => restoreResource(undo) }, "Undo")
        : null,
    );
  }

  async function deleteResource(item) {
    try {
      const deleted = await request(`/api/resources/${encodeURIComponent(item.id)}`, { method: "DELETE" });
      res.items = res.items.filter((r) => r.id !== item.id);
      res.deleted = [deleted, ...res.deleted.filter((r) => r.id !== item.id)];
      res.note = `Moved "${item.title}" to Recently deleted.`;
      res.undo = deleted;
      renderResources();
    } catch (error) {
      showError(error.message);
    }
  }

  async function restoreResource(item) {
    try {
      const restored = await request(`/api/resources/${encodeURIComponent(item.id)}/restore`, { method: "POST", body: "{}" });
      res.deleted = res.deleted.filter((r) => r.id !== item.id);
      res.note = `Restored "${restored.title}".`;
      replaceResource(restored);
    } catch (error) {
      showError(error.message);
    }
  }

  async function purgeResource(item) {
    const what = item.kind === "file" ? `the file ${item.file_name || ""}`.trim() : "the link";
    if (!window.confirm(`Delete "${item.title}" forever? This removes ${what} from the app and can't be undone.`)) return;
    try {
      await request(`/api/resources/${encodeURIComponent(item.id)}/permanent`, { method: "DELETE" });
      res.deleted = res.deleted.filter((r) => r.id !== item.id);
      res.note = `Deleted "${item.title}" forever.`;
      renderResources();
    } catch (error) {
      showError(error.message);
    }
  }

  async function emptyResourceBin() {
    const count = res.deleted.filter(resourceInScope).length;
    if (!count) return;
    if (!window.confirm(`Delete all ${plural(count, "item")} in Recently deleted forever? This can't be undone.`)) return;
    try {
      await request(`/api/resources/deleted?library=${res.library}`, { method: "DELETE" });
      await loadDeletedResources();
      res.note = `Emptied Recently deleted.`;
      renderResources();
    } catch (error) {
      showError(error.message);
    }
  }

  function daysLeft(iso) {
    const ms = new Date(iso).getTime() - Date.now();
    return Math.max(0, Math.ceil(ms / 86400000));
  }

  function renderResourceBin() {
    const items = res.deleted.filter(resourceInScope);
    const back = el(
      "button",
      {
        type: "button",
        className: "btn",
        onClick: () => {
          res.bin = false;
          renderResources();
        },
      },
      shellIcon("chevL", "ico"),
      `Back to ${lib().title}`,
    );
    const rows = items.map((item) => {
      const left = item.purge_at ? daysLeft(item.purge_at) : res.retention;
      const facts = [
        item.kind === "link" ? resourceHost(item.url) : [String(item.file_ext || "").toUpperCase(), fmtBytes(item.file_size)].filter(Boolean).join(" · "),
        resourceCategory(item.category).one,
        `Deleted ${formatDay(item.deleted_at)}${item.deleted_by ? ` by ${item.deleted_by}` : ""}`,
      ].filter(Boolean);
      return el(
        "li",
        { className: "res-row res-row-deleted" },
        resourceBadge(item),
        el(
          "div",
          { className: "res-main" },
          el("p", { className: "res-title res-title-static" }, item.title),
          el("p", { className: "res-meta" }, facts.join(" · ")),
        ),
        el(
          "span",
          { className: "res-expiry" + (left <= 3 ? " soon" : "") },
          left ? `Removed for good in ${plural(left, "day")}` : "Removed for good today",
        ),
        el(
          "div",
          { className: "res-actions" },
          el("button", { type: "button", className: "btn btn-sm btn-primary", onClick: () => restoreResource(item) }, menuIcon("resetLogin"), "Restore"),
          el("button", { type: "button", className: "btn btn-sm btn-danger", onClick: () => purgeResource(item) }, menuIcon("delete"), "Delete forever"),
        ),
      );
    });
    const summary = el(
      "p",
      { className: "meta res-summary", role: "status" },
      items.length ? plural(items.length, "deleted item") : "Nothing here",
      resourceNote(),
    );
    res.note = "";
    res.undo = null;
    fill(
      pageView,
      pageTop("Recently deleted", [back]),
      el(
        "section",
        { className: "card res-card" },
        el(
          "div",
          { className: "res-bin-head" },
          el(
            "p",
            { className: "res-bin-intro" },
            `Deleted ${res.library === "drills" ? "drills and plans" : "resources"} stay here for ${res.retention} days so you can restore them, then they and their files are removed for good. Players can't see anything in here.`,
          ),
          items.length
            ? el("button", { type: "button", className: "btn btn-sm btn-danger", onClick: emptyResourceBin }, "Empty Recently deleted")
            : null,
        ),
        summary,
        items.length
          ? el("ul", { className: "res-list" }, rows)
          : el("p", { className: "empty res-empty" }, `Nothing has been deleted in the last ${res.retention} days.`),
      ),
    );
  }

  // ----- Drills & Plans: programs (ordered bundles of library files) -----
  const progs = { items: [], loaded: false, open: new Set(), editing: null, chosen: [], query: "" };
  const programModal = document.getElementById("program-modal");
  const programForm = document.getElementById("program-form");

  async function loadPrograms() {
    if (!state.role) return;
    try {
      const data = await request("/api/programs");
      progs.items = data.programs || [];
    } catch (_error) {
      progs.items = [];
    }
    progs.loaded = true;
    if (shell.view === "drills") renderResources();
    else if (shell.view === "home") renderHome();
  }

  function replaceProgram(item) {
    const index = progs.items.findIndex((p) => p.id === item.id);
    if (index >= 0) progs.items[index] = item;
    else progs.items.push(item);
    progs.items.sort((a, b) => Number(Boolean(b.seed)) - Number(Boolean(a.seed)) || String(a.title).localeCompare(String(b.title)));
    renderResources();
  }

  function programInScope(p) {
    return !p.team_id || isPlayerView() || teamSelected(p.team_id);
  }

  // ---------- Practice plans ----------
  const planUi = { plans: [], starters: [], loaded: false, id: readStored("idev.planId", ""), plan: null, mode: "view", draft: null, newFor: null, skills: [], status: "", error: "", busy: false };
  const PLAN_NOTE_CATEGORIES = [["focus", "Focus area"], ["top", "Top skill"], ["profile", "Performance profile"]];

  async function loadPracticePlans() {
    if (!state.role) return;
    try {
      const data = await request("/api/practice-plans");
      planUi.plans = data.plans || [];
      planUi.starters = data.starters || [];
    } catch (_error) {
      planUi.plans = [];
    }
    planUi.loaded = true;
    if (shell.view === "drills") renderResources();
  }

  async function openPlan(id, mode = "view") {
    planUi.id = id;
    planUi.newFor = null;
    planUi.mode = mode;
    planUi.plan = null;
    planUi.draft = null;
    writeStored("idev.planId", id);
    if (shell.view === "plan") renderPlanPage();
    else go("plan");
    try {
      planUi.plan = await request(`/api/practice-plans/${encodeURIComponent(id)}`);
      if (mode === "edit") planUi.draft = planDraft(planUi.plan);
    } catch (error) {
      planUi.error = error.message;
    }
    renderPlanPage();
  }

  function startPlanFor(ev) {
    closeEventPop();
    planUi.newFor = ev;
    planUi.plan = null;
    planUi.id = "";
    if (shell.view === "plan") renderPlanPage();
    else go("plan");
  }

  async function createPlan(body) {
    if (planUi.busy) return;
    planUi.busy = true;
    try {
      const made = await request("/api/practice-plans", { method: "POST", body: JSON.stringify(body) });
      await loadPracticePlans();
      if (made.event_id) {
        const ev = shell.events.find((e) => e.id === made.event_id);
        if (ev) ev.plan_id = made.id;
      }
      planUi.busy = false;
      openPlan(made.id, "edit");
    } catch (error) {
      planUi.busy = false;
      showError(error.message);
    }
  }

  function planEventStart(plan) {
    const ev = plan && plan.event;
    if (!ev || ev.all_day || !ev.start_time) return null;
    return new Date(`${ev.date}T${ev.start_time}`);
  }

  function planLength(plan) {
    const ev = plan && plan.event;
    if (!ev || ev.all_day || !ev.start_time || !ev.end_time) return 0;
    return Math.round((new Date(`${ev.date}T${ev.end_time}`) - new Date(`${ev.date}T${ev.start_time}`)) / 60000);
  }

  function blockMinutes(block) {
    const minutes = Number(block.minutes) || 0;
    return block.kind === "stations" ? minutes * Math.max(1, (block.stations || []).length) : minutes;
  }

  function planTotal(blocks) {
    return (blocks || []).reduce((sum, b) => sum + blockMinutes(b), 0);
  }

  function planClock(base, offset) {
    if (!base) return `${offset}′`;
    return new Date(base.getTime() + offset * 60000).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  }

  function planDateLine(plan) {
    const ev = plan.event;
    if (!ev) return plan.template ? (plan.starter ? "Starter template" : "Template") : "";
    const day = parseYmd(ev.date).toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" });
    return [day, eventTimeLabel(ev), ev.location].filter(Boolean).join(" · ");
  }

  function planLengthNote(plan, blocks) {
    const total = planTotal(blocks);
    const length = planLength(plan);
    if (!length) return { text: `${total} min planned`, over: false };
    const diff = length - total;
    return {
      text: `${total} of ${length} min planned${diff > 0 ? ` · ${diff} min open` : diff < 0 ? ` · ${-diff} min over` : ""}`,
      over: diff < 0,
    };
  }

  function planDrill(entry) {
    if (!entry.resource_id) return null;
    const item = (libraries.drills.items || []).find((r) => r.id === entry.resource_id);
    const label = entry.drill_title || (item && item.title) || "Drill";
    return item
      ? el("button", { type: "button", className: "link-btn plan-drill", onClick: () => previewResource(item) }, menuIcon("view"), label)
      : el("span", { className: "meta plan-drill" }, label);
  }

  function planFacts(entry) {
    return [
      entry.skill ? el("span", { className: "contact-tag" }, entry.skill) : null,
      entry.coach ? el("span", { className: "meta" }, shellIcon("users", "ico ico-sm"), entry.coach) : null,
      planDrill(entry),
    ].filter(Boolean);
  }

  // Group g is at station (g + r) % stations in rotation r.
  function rotationTable(block, groups, base, offset, now) {
    const stations = block.stations || [];
    const n = stations.length;
    const minutes = Number(block.minutes) || 0;
    const rows = [];
    for (let r = 0; r < n; r += 1) {
      const start = offset + r * minutes;
      const live = now !== null && now >= start && now < start + minutes;
      rows.push(
        el(
          "tr",
          { className: live ? "now" : "" },
          el("th", { scope: "row" }, planClock(base, start), live ? el("span", { className: "contact-tag primary" }, "Now") : null),
          stations.map((_s, sIndex) => {
            const here = groups.filter((_g, gIndex) => (gIndex + r) % n === sIndex);
            return el("td", {}, here.length ? here.map((g) => el("span", { className: `plan-group-chip g${groups.indexOf(g) % 6}` }, g.name)) : el("span", { className: "meta" }, "—"));
          }),
        ),
      );
    }
    return el(
      "div",
      { className: "plan-rotation" },
      el(
        "table",
        {},
        el("thead", {}, el("tr", {}, el("th", { scope: "col" }, "Rotation"), stations.map((s) => el("th", { scope: "col" }, s.title)))),
        el("tbody", {}, rows),
      ),
    );
  }

  function readStoredJson(key) {
    try {
      const value = JSON.parse(readStored(key, "{}"));
      return value && typeof value === "object" ? value : {};
    } catch (_error) {
      return {};
    }
  }

  function stationChoice(block) {
    const saved = readStoredJson("idev.planStation");
    const stations = block.stations || [];
    const pick = saved && typeof saved === "object" ? Number(saved[block.id]) : NaN;
    if (Number.isInteger(pick) && pick >= 0 && pick < stations.length) return pick;
    const me = ((state.staffName || "").trim().split(/\s+/)[0] || "").toLowerCase();
    const mine = me ? stations.findIndex((st) => (st.coach || "").toLowerCase().includes(me)) : -1;
    return Math.max(0, mine);
  }

  function saveStationChoice(block, index) {
    const saved = readStoredJson("idev.planStation");
    saved[block.id] = index;
    writeStored("idev.planStation", JSON.stringify(saved));
  }

  function stationArrivals(block, groups, index) {
    const n = (block.stations || []).length;
    return Array.from({ length: n }, (_x, r) => groups.filter((_g, gi) => (gi + r) % n === index));
  }

  // The phone view of a stations block: one coach's station and who arrives when.
  function myStation(block, groups, base, offset, now) {
    const stations = block.stations || [];
    const minutes = Number(block.minutes) || 0;
    const list = el("ol", { className: "plan-mystation-list" });
    const select = el("select", { "aria-label": "Your station" }, stations.map((st, i) => el("option", { value: String(i) }, `${i + 1}. ${st.title}`)));
    const draw = (index) => {
      fill(
        list,
        stationArrivals(block, groups, index).map((here, r) => {
          const start = offset + r * minutes;
          const live = now !== null && now >= start && now < start + minutes;
          return el(
            "li",
            { className: live ? "now" : "" },
            el("span", { className: "plan-time" }, planClock(base, start)),
            here.length ? here.map((g) => el("span", { className: `plan-group-chip g${groups.indexOf(g) % 6}` }, g.name)) : el("span", { className: "meta" }, "Open"),
            live ? el("span", { className: "contact-tag primary" }, "Now") : null,
          );
        }),
      );
    };
    const start = stationChoice(block);
    select.value = String(start);
    select.addEventListener("change", () => {
      const index = Number(select.value);
      saveStationChoice(block, index);
      draw(index);
    });
    draw(start);
    return el("div", { className: "plan-mystation" }, el("label", {}, el("span", { className: "meta" }, "My station"), select), list);
  }

  function planSheet(plan, review) {
    const base = planEventStart(plan);
    const groups = plan.groups || [];
    const nowMin = base && plan.event && plan.event.date === ymd(new Date()) ? (Date.now() - base.getTime()) / 60000 : null;
    let offset = 0;
    const blocks = (plan.blocks || []).map((block) => {
      const start = offset;
      const total = blockMinutes(block);
      offset += total;
      const live = nowMin !== null && nowMin >= start && nowMin < start + total;
      const r = review && review.blocks ? review.blocks[block.id] : null;
      const head = el(
        "div",
        { className: "plan-block-head" },
        el("span", { className: "plan-time" }, planClock(base, start)),
        el("h3", {}, block.title),
        el("span", { className: "meta" }, block.kind === "stations" ? `${total} min · ${(block.stations || []).length} stations × ${block.minutes} min` : `${total} min`),
        live ? el("span", { className: "contact-tag primary" }, "Now") : null,
        r && r.status ? el("span", { className: "contact-tag" + (r.status === "done" ? " ok" : "") }, r.status === "done" ? "Done" : "Skipped") : null,
      );
      if (block.kind !== "stations") {
        return el(
          "article",
          { className: "plan-block" + (live ? " now" : "") },
          head,
          el("div", { className: "plan-facts" }, planFacts(block)),
          block.notes ? el("p", { className: "plan-notes" }, block.notes) : null,
          r && r.note ? el("p", { className: "meta plan-review-note" }, `After practice: ${r.note}`) : null,
        );
      }
      return el(
        "article",
        { className: "plan-block stations" + (live ? " now" : "") },
        head,
        block.notes ? el("p", { className: "plan-notes" }, block.notes) : null,
        groups.length ? rotationTable(block, groups, base, start, nowMin) : el("p", { className: "meta" }, "Add groups to see which group is at each station."),
        groups.length ? myStation(block, groups, base, start, nowMin) : null,
        el(
          "div",
          { className: "plan-stations" },
          (block.stations || []).map((s, i) =>
            el(
              "div",
              { className: "plan-station" },
              el("div", { className: "plan-station-title" }, el("span", { className: "plan-station-num" }, String(i + 1)), s.title),
              el("div", { className: "plan-facts" }, planFacts(s)),
              s.notes ? el("p", { className: "plan-notes" }, s.notes) : null,
            ),
          ),
        ),
        r && r.note ? el("p", { className: "meta plan-review-note" }, `After practice: ${r.note}`) : null,
      );
    });
    return el("div", { className: "plan-sheet" }, blocks);
  }

  function planGroupsCard(plan) {
    const groups = plan.groups || [];
    if (!groups.length) return null;
    return el(
      "section",
      { className: "card plan-groups" },
      el("h2", {}, "Groups"),
      el(
        "div",
        { className: "plan-group-list" },
        groups.map((g, i) =>
          el(
            "div",
            { className: "plan-group" },
            el("span", { className: `plan-group-chip g${i % 6}` }, g.name),
            el("p", {}, (g.players || []).map((p) => p.name).join(", ") || el("span", { className: "meta" }, "No players yet")),
          ),
        ),
      ),
    );
  }

  function planMenu(plan, anchor) {
    const box = anchor.getBoundingClientRect();
    const items = [];
    if (!plan.starter) items.push({ label: plan.template ? "Edit template" : "Edit plan", icon: "edit", action: () => openPlan(plan.id, "edit") });
    if (!plan.template) items.push({ label: "Review practice", icon: "check", action: () => { planUi.mode = "review"; renderPlanPage(); } });
    items.push({ label: "Print", icon: "download", action: printPlan });
    const more = [];
    if (!plan.starter) more.push({ label: "Save as template…", icon: "copy", action: () => savePlanTemplate(plan) });
    if (!plan.template) more.push({ label: plan.shared ? "Hide from players and families" : "Share with players and families", icon: plan.shared ? "unshare" : "send", action: () => setPlanShared(plan, !plan.shared) });
    const danger = plan.starter ? [] : [{ label: plan.template ? "Delete template" : "Delete plan", icon: "delete", danger: true, action: () => deletePlan(plan) }];
    showContextMenu({
      title: plan.title,
      sub: planDateLine(plan),
      groups: [{ label: "Plan", items }, ...(more.length ? [{ label: "Share and reuse", items: more }] : []), ...(danger.length ? [{ label: "Danger", items: danger }] : [])],
      row: anchor,
      x: box.left,
      y: box.bottom + 4,
    });
  }

  function planPayload(plan) {
    return {
      title: plan.title,
      notes: plan.notes || "",
      shared: Boolean(plan.shared),
      groups: (plan.groups || []).map((g) => ({ id: g.id, name: g.name, player_ids: g.player_ids || [] })),
      blocks: (plan.blocks || []).map((b) => {
        const base = { id: b.id, kind: b.kind, minutes: Number(b.minutes) || 0, title: b.title || "", notes: b.notes || "" };
        const act = (s) => ({ id: s.id, title: s.title || "", resource_id: s.resource_id || "", skill: s.skill || "", coach: s.coach || "", notes: s.notes || "" });
        return b.kind === "stations" ? { ...base, stations: (b.stations || []).map(act) } : { ...base, ...act(b) };
      }),
    };
  }

  async function setPlanShared(plan, shared) {
    try {
      planUi.plan = await request(`/api/practice-plans/${encodeURIComponent(plan.id)}`, { method: "PUT", body: JSON.stringify({ ...planPayload(plan), shared }) });
      planUi.status = shared ? "Players and families on this team can now see the plan." : "Only coaches and staff can see the plan now.";
      loadPracticePlans();
    } catch (error) {
      showError(error.message);
    }
    renderPlanPage();
  }

  async function savePlanTemplate(plan) {
    const title = window.prompt("Name the template", plan.template ? `Copy of ${plan.title}` : `${plan.title} template`);
    if (title === null) return;
    try {
      const made = await request(`/api/practice-plans/${encodeURIComponent(plan.id)}/template`, { method: "POST", body: JSON.stringify({ title }) });
      planUi.status = `Saved "${made.title}" as a template. Start future practices from it.`;
      loadPracticePlans();
    } catch (error) {
      showError(error.message);
    }
    renderPlanPage();
  }

  async function deletePlan(plan) {
    if (!window.confirm(plan.template ? `Delete the template "${plan.title}"?` : "Delete this practice plan? The practice stays on the Schedule.")) return;
    try {
      await request(`/api/practice-plans/${encodeURIComponent(plan.id)}`, { method: "DELETE" });
      const ev = shell.events.find((e) => e.plan_id === plan.id);
      if (ev) delete ev.plan_id;
      await loadPracticePlans();
      go("drills");
    } catch (error) {
      showError(error.message);
    }
  }

  function printPlan() {
    const plan = planUi.plan;
    if (!plan) return;
    const base = planEventStart(plan);
    const groups = plan.groups || [];
    let offset = 0;
    const rows = [];
    (plan.blocks || []).forEach((b) => {
      const start = offset;
      offset += blockMinutes(b);
      const who = (e) => [e.coach, e.skill].filter(Boolean).join(" · ");
      const notes = (e) => [e.drill_title ? `Drill: ${e.drill_title}` : "", e.notes].filter(Boolean).join(" — ");
      if (b.kind !== "stations") {
        rows.push(el("tr", {}, el("td", { className: "ps-check" }, "☐"), el("td", {}, planClock(base, start)), el("td", {}, el("strong", {}, b.title)), el("td", {}, String(blockMinutes(b))), el("td", {}, who(b)), el("td", {}, notes(b))));
        return;
      }
      const n = b.stations.length;
      rows.push(el("tr", { className: "ps-stations" }, el("td", { className: "ps-check" }, "☐"), el("td", {}, planClock(base, start)), el("td", {}, el("strong", {}, b.title), ` (${n} × ${b.minutes} min)`), el("td", {}, String(blockMinutes(b))), el("td", {}, ""), el("td", {}, b.notes || "")));
      b.stations.forEach((st, i) => {
        const order = groups.length
          ? Array.from({ length: n }, (_x, r) => groups.filter((_g, gi) => (gi + r) % n === i).map((g) => g.name).join("+") || "—").join(" → ")
          : "";
        rows.push(el("tr", { className: "ps-station" }, el("td", {}, ""), el("td", {}, ""), el("td", {}, `${i + 1}. ${st.title}`), el("td", {}, ""), el("td", {}, who(st)), el("td", {}, [order ? `Groups: ${order}` : "", notes(st)].filter(Boolean).join(" — "))));
      });
    });
    fill(
      document.getElementById("print-root"),
      el(
        "section",
        { className: "sheet-team plan-print" },
        el("h1", {}, plan.title),
        el("p", { className: "sheet-meta" }, [planDateLine(plan), plan.team_id && teamById(plan.team_id) ? teamById(plan.team_id).name : "", planLengthNote(plan, plan.blocks).text].filter(Boolean).join(" · ")),
        plan.notes ? el("p", { className: "ps-notes" }, plan.notes) : null,
        groups.length ? el("p", { className: "ps-groups" }, groups.map((g) => el("span", {}, el("strong", {}, `${g.name}: `), (g.players || []).map((x) => x.name).join(", ") || "—"))) : null,
        el("table", { className: "ps-table" },
          el("thead", {}, el("tr", {}, ["", "Time", "Block", "Min", "Coach · skill", "Notes"].map((h) => el("th", {}, h)))),
          el("tbody", {}, rows)),
        el("p", { className: "ps-foot" }, "Notes after practice:"),
      ),
    );
    runPrint();
  }

  // Live mode runs off a start time the coach can reset or nudge, since
  // practices rarely start on the minute. It is kept per plan on this device.
  let planLiveTimer = 0;

  function planLiveStart(plan) {
    const saved = readStoredJson("idev.planLive");
    const at = saved.id === plan.id ? Number(saved.at) : NaN;
    if (Number.isFinite(at)) return at;
    const base = planEventStart(plan);
    return base && plan.event.date === ymd(new Date()) ? base.getTime() : null;
  }

  function setPlanLiveStart(plan, at) {
    writeStored("idev.planLive", JSON.stringify(at === null ? {} : { id: plan.id, at }));
  }

  function planCountdown(ms) {
    const total = Math.max(0, Math.ceil(ms / 1000));
    const h = Math.floor(total / 3600);
    const m = Math.floor((total % 3600) / 60);
    const sec = String(total % 60).padStart(2, "0");
    return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
  }

  // Where practice is at `elapsed` minutes: the block, the rotation inside a
  // stations block, when that segment ends and what comes next.
  function planPosition(plan, elapsed) {
    let offset = 0;
    const blocks = plan.blocks || [];
    for (let i = 0; i < blocks.length; i += 1) {
      const block = blocks[i];
      const total = blockMinutes(block);
      if (elapsed < offset + total) {
        if (block.kind !== "stations") return { index: i, block, rotation: -1, start: offset, end: offset + total, blockEnd: offset + total };
        const minutes = Number(block.minutes) || 0;
        const rotation = Math.floor((elapsed - offset) / minutes);
        return { index: i, block, rotation, start: offset + rotation * minutes, end: offset + (rotation + 1) * minutes, blockEnd: offset + total };
      }
      offset += total;
    }
    return null;
  }

  function stopPlanLive() {
    if (planLiveTimer) window.clearInterval(planLiveTimer);
    planLiveTimer = 0;
  }

  function renderPlanLive(plan) {
    const groups = plan.groups || [];
    const body = el("div", { className: "plan-live-body", "aria-live": "polite" });
    let lastKey = "";
    const exit = () => {
      stopPlanLive();
      planUi.mode = "view";
      renderPlanPage();
    };
    const restart = () => {
      setPlanLiveStart(plan, Date.now());
      lastKey = "";
      tick();
    };
    const nudge = (minutes) => {
      const at = planLiveStart(plan);
      if (at === null) return;
      setPlanLiveStart(plan, at + minutes * 60000);
      tick();
    };
    const tick = () => {
      if (shell.view !== "plan" || planUi.mode !== "live" || planUi.plan !== plan) {
        stopPlanLive();
        return;
      }
      const at = planLiveStart(plan);
      if (at === null) {
        fill(
          body,
          el("p", { className: "plan-live-label" }, "Ready when you are"),
          el("p", { className: "plan-live-title" }, (plan.blocks[0] || {}).title || plan.title),
          el("button", { type: "button", className: "btn btn-primary plan-live-go", onClick: restart }, shellIcon("clock", "ico"), "Start practice now"),
        );
        return;
      }
      const elapsedMs = Date.now() - at;
      const elapsed = elapsedMs / 60000;
      const clockAt = (min) => new Date(at + min * 60000).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
      if (elapsed < 0) {
        const first = plan.blocks[0];
        fill(
          body,
          el("p", { className: "plan-live-label" }, "Practice starts in"),
          el("p", { className: "plan-live-count" }, planCountdown(-elapsedMs)),
          first ? el("p", { className: "plan-live-next" }, el("span", { className: "meta" }, "First up"), ` ${first.title}`) : null,
          el("button", { type: "button", className: "btn plan-live-go", onClick: restart }, "Start now instead"),
        );
        return;
      }
      const pos = planPosition(plan, elapsed);
      if (!pos) {
        stopPlanLive();
        fill(
          body,
          el("p", { className: "plan-live-label" }, "Practice complete"),
          el("p", { className: "plan-live-title" }, plan.title),
          canContent() && !plan.template ? el("button", { type: "button", className: "btn btn-primary plan-live-go", onClick: () => { planUi.mode = "review"; renderPlanPage(); } }, shellIcon("check", "ico"), "Review practice") : null,
        );
        return;
      }
      const key = `${pos.index}:${pos.rotation}`;
      if (lastKey && key !== lastKey && navigator.vibrate) navigator.vibrate([200, 100, 200]);
      lastKey = key;
      const block = pos.block;
      const stations = block.stations || [];
      const nextBlock = plan.blocks[pos.index + 1];
      const lastRotation = block.kind === "stations" && pos.rotation >= stations.length - 1;
      let current = null;
      let nextLine = null;
      if (block.kind === "stations") {
        const mine = stationChoice(block);
        const select = el("select", { "aria-label": "Your station" }, stations.map((st, i) => el("option", { value: String(i) }, `${i + 1}. ${st.title}`)));
        select.value = String(mine);
        select.addEventListener("change", () => {
          saveStationChoice(block, Number(select.value));
          tick();
        });
        const arrivals = stationArrivals(block, groups, mine);
        const chips = (list) => (list && list.length ? list.map((g) => el("span", { className: `plan-group-chip g${groups.indexOf(g) % 6}` }, g.name)) : el("span", { className: "meta" }, groups.length ? "Open" : "Everyone"));
        current = el(
          "div",
          { className: "plan-live-station" },
          el("label", {}, el("span", { className: "meta" }, "My station"), select),
          el("p", { className: "plan-live-here" }, el("span", { className: "meta" }, "Here now"), chips(arrivals[pos.rotation])),
          stations[mine] ? el("div", { className: "plan-facts" }, planFacts(stations[mine])) : null,
          stations[mine] && stations[mine].notes ? el("p", { className: "plan-notes" }, stations[mine].notes) : null,
        );
        nextLine = lastRotation
          ? null
          : el("p", { className: "plan-live-next" }, el("span", { className: "meta" }, `Next at ${clockAt(pos.end)}`), chips(arrivals[pos.rotation + 1]));
      } else {
        current = el(
          "div",
          { className: "plan-live-station" },
          el("div", { className: "plan-facts" }, planFacts(block)),
          block.notes ? el("p", { className: "plan-notes" }, block.notes) : null,
        );
      }
      if (!nextLine) {
        nextLine = nextBlock
          ? el("p", { className: "plan-live-next" }, el("span", { className: "meta" }, `Next at ${clockAt(pos.blockEnd)}`), ` ${nextBlock.title}`)
          : el("p", { className: "plan-live-next" }, el("span", { className: "meta" }, `Wrap-up at ${clockAt(pos.blockEnd)}`));
      }
      fill(
        body,
        el("p", { className: "plan-live-label" }, block.kind === "stations" ? `${block.title} · rotation ${pos.rotation + 1} of ${stations.length}` : `Block ${pos.index + 1} of ${plan.blocks.length}`),
        el("p", { className: "plan-live-title" }, block.kind === "stations" ? (stations[stationChoice(block)] || {}).title || block.title : block.title),
        el("p", { className: "plan-live-count" + (pos.end - elapsed < 1 ? " soon" : "") }, planCountdown((pos.end - elapsed) * 60000)),
        el("p", { className: "meta plan-live-sub" }, block.kind === "stations" && !lastRotation ? "until groups rotate" : "left in this block"),
        current,
        nextLine,
      );
    };
    fill(
      pageView,
      pageTop(plan.title, [
        el("button", { type: "button", className: "btn", onClick: exit }, shellIcon("x", "ico"), "Exit live"),
      ]),
      el(
        "section",
        { className: "card plan-live" },
        body,
        el(
          "div",
          { className: "row plan-live-tools" },
          el("button", { type: "button", className: "btn", onClick: () => nudge(1), title: "Push the rest of practice back a minute" }, "+1 min"),
          el("button", { type: "button", className: "btn", onClick: () => nudge(-1), title: "Pull the rest of practice forward a minute" }, "−1 min"),
          el("button", { type: "button", className: "btn", onClick: restart }, "Restart from now"),
        ),
      ),
    );
    stopPlanLive();
    tick();
    planLiveTimer = window.setInterval(tick, 1000);
  }

  function renderPlanPage() {
    if (shell.view !== "plan") return;
    if (planUi.mode !== "live") stopPlanLive();
    renderSide();
    if (planUi.newFor) {
      renderPlanChooser(planUi.newFor);
      return;
    }
    const plan = planUi.plan;
    if (!plan) {
      fill(
        pageView,
        pageTop("Practice plan", [el("button", { type: "button", className: "btn", onClick: () => go("drills") }, shellIcon("chevL", "ico"), "Drills & Plans")]),
        el("section", { className: "card" }, el("p", { className: "empty" }, planUi.error || (planUi.id ? "Loading the plan…" : "Pick a practice on the Schedule and choose Plan this practice."))),
      );
      planUi.error = "";
      return;
    }
    const content = canContent() && !plan.starter;
    if (planUi.mode === "edit" && content) {
      renderPlanEditor(plan);
      return;
    }
    if (planUi.mode === "live" && !isPlayerView() && !plan.template) {
      renderPlanLive(plan);
      return;
    }
    const length = planLengthNote(plan, plan.blocks);
    const statusEl = planUi.status ? el("p", { className: "meta store-note", role: "status" }, planUi.status) : null;
    planUi.status = "";
    const team = plan.team_id ? teamById(plan.team_id) : null;
    const actions = [el("button", { type: "button", className: "btn", onClick: () => (plan.event ? go("schedule") : go("drills")) }, shellIcon("chevL", "ico"), plan.event ? "Schedule" : "Drills & Plans")];
    if (content) {
      actions.push(el("button", { type: "button", className: "btn btn-primary", onClick: () => openPlan(plan.id, "edit") }, menuIcon("edit"), plan.template ? "Edit template" : "Edit plan"));
      if (!plan.template) actions.push(el("button", { type: "button", className: "btn", onClick: () => { planUi.mode = planUi.mode === "review" ? "view" : "review"; renderPlanPage(); } }, shellIcon("check", "ico"), planUi.mode === "review" ? "Done reviewing" : "Review practice"));
    } else if (plan.starter && canContent()) {
      actions.push(el("button", { type: "button", className: "btn btn-primary", onClick: () => createPlan({ template: true, team_id: "", copy_from: plan.id, title: plan.title }) }, menuIcon("copy"), "Make my own copy"));
    }
    if (!isPlayerView() && !plan.template) actions.splice(1, 0, el("button", { type: "button", className: "btn plan-live-btn", onClick: () => { planUi.mode = "live"; renderPlanPage(); } }, shellIcon("clock", "ico"), "Live"));
    actions.push(el("button", { type: "button", className: "btn", onClick: printPlan }, shellIcon("printer", "ico"), "Print"));
    if (canContent()) actions.push(el("button", { type: "button", className: "icon-btn plan-more", "aria-label": "More plan options", "aria-haspopup": "menu", onClick: (e) => planMenu(plan, e.currentTarget) }, menuIcon("more")));
    fill(
      pageView,
      pageTop(plan.title, actions),
      statusEl,
      el(
        "section",
        { className: "card plan-summary" },
        el("div", { className: "plan-summary-line" },
          el("span", {}, shellIcon("calendar", "ico ico-sm"), planDateLine(plan)),
          team ? el("span", {}, shellIcon("users", "ico ico-sm"), team.name) : null,
          el("span", { className: length.over ? "plan-over" : "" }, shellIcon("clock", "ico ico-sm"), length.text),
          !plan.template && canContent() ? el("span", { className: "contact-tag" + (plan.shared ? " primary" : "") }, plan.shared ? "Shared with players and families" : "Coaches and staff only") : null,
        ),
        plan.notes ? el("p", { className: "plan-notes" }, plan.notes) : null,
      ),
      el("div", { className: "plan-layout" },
        el("div", { className: "plan-main" }, planUi.mode === "review" && content ? planReview(plan) : planSheet(plan, plan.review)),
        el("div", { className: "plan-aside" },
          planGroupsCard(plan),
          content && !plan.template && planUi.mode !== "review" ? planReviewSummary(plan) : null,
        ),
      ),
    );
  }

  function planReviewSummary(plan) {
    const review = plan.review || {};
    const notes = plan.player_notes || [];
    const blocks = Object.values(review.blocks || {});
    if (!review.at && !notes.length) {
      return el("section", { className: "card plan-review-card" }, el("h2", {}, "After practice"), el("p", { className: "meta" }, "Mark blocks done or skipped, add notes, and send notes to players' development pages."), el("button", { type: "button", className: "btn btn-sm", onClick: () => { planUi.mode = "review"; renderPlanPage(); } }, shellIcon("check", "ico ico-sm"), "Review practice"));
    }
    return el(
      "section",
      { className: "card plan-review-card" },
      el("h2", {}, "After practice"),
      review.at ? el("p", { className: "meta" }, `${blocks.filter((b) => b.status === "done").length} done · ${blocks.filter((b) => b.status === "skipped").length} skipped · reviewed by ${review.by || "Coach"}`) : null,
      review.note ? el("p", { className: "plan-notes" }, review.note) : null,
      notes.length ? el("ul", { className: "plan-player-notes" }, notes.map((n) => el("li", {}, el("strong", {}, n.player_name || "Player"), ` ${n.text}`))) : null,
    );
  }

  function planReview(plan) {
    const review = plan.review || {};
    const state2 = { blocks: JSON.parse(JSON.stringify(review.blocks || {})), note: review.note || "" };
    const entry = (id) => (state2.blocks[id] = state2.blocks[id] || { status: "", note: "" });
    const rows = (plan.blocks || []).map((block) => {
      const current = (review.blocks || {})[block.id] || {};
      const btn = (status, label) =>
        el("button", {
          type: "button",
          className: "chip" + (current.status === status ? " on" : ""),
          "aria-pressed": String(current.status === status),
          onClick: (e) => {
            const item = entry(block.id);
            item.status = item.status === status ? "" : status;
            current.status = item.status;
            e.currentTarget.parentElement.querySelectorAll(".chip").forEach((c) => {
              const on = c === e.currentTarget && item.status === status;
              c.classList.toggle("on", on);
              c.setAttribute("aria-pressed", String(on));
            });
          },
        }, label);
      return el(
        "article",
        { className: "plan-block review" },
        el("div", { className: "plan-block-head" }, el("h3", {}, block.title), el("span", { className: "meta" }, `${blockMinutes(block)} min`), el("span", { className: "chips plan-review-chips" }, btn("done", "Done"), btn("skipped", "Skipped"))),
        el("input", { type: "text", maxlength: "1000", placeholder: "Note on this block (optional)", "aria-label": `Note on ${block.title}`, value: current.note || "", onInput: (e) => (entry(block.id).note = e.target.value) }),
      );
    });
    const overall = el("textarea", { rows: "3", maxlength: "1000", placeholder: "How did practice go? What should next practice cover?", "aria-label": "Practice note", onInput: (e) => (state2.note = e.target.value) });
    overall.value = state2.note;
    const save = async (e) => {
      e.currentTarget.disabled = true;
      try {
        planUi.plan = await request(`/api/practice-plans/${encodeURIComponent(plan.id)}/review`, { method: "PUT", body: JSON.stringify(state2) });
        planUi.status = "Saved the practice review.";
        planUi.mode = "view";
      } catch (error) {
        showError(error.message);
      }
      renderPlanPage();
    };
    return el(
      "div",
      { className: "plan-review" },
      el("section", { className: "card" }, el("h2", {}, "How did each block go?"), el("div", { className: "plan-sheet" }, rows),
        el("label", { className: "plan-overall" }, "Practice notes", overall),
        el("div", { className: "row modal-actions" }, el("button", { type: "button", className: "btn btn-primary", onClick: save }, shellIcon("check", "ico"), "Save review"))),
      planPlayerNotes(plan),
    );
  }

  function planPlayerNotes(plan) {
    const roster = (state.players || []).filter((p) => !plan.team_id || p.team_id === plan.team_id).sort((a, b) => a.name.localeCompare(b.name));
    const player = el("select", { "aria-label": "Player" }, el("option", { value: "" }, "Choose a player"), roster.map((p) => el("option", { value: p.id }, p.name)));
    const block = el("select", { "aria-label": "Block" }, el("option", { value: "" }, "Whole practice"), (plan.blocks || []).map((b) => el("option", { value: b.id }, b.title)));
    const category = el("select", { "aria-label": "Where it goes" }, PLAN_NOTE_CATEGORIES.map(([v, label]) => el("option", { value: v }, label)));
    const text = el("textarea", { rows: "2", maxlength: "900", placeholder: "e.g. Kept her hands inside the ball on every rep at soft toss.", "aria-label": "Note" });
    const send = async (e) => {
      if (!player.value || !text.value.trim()) {
        showError("Choose a player and write the note.");
        return;
      }
      const button = e.currentTarget;
      button.disabled = true;
      try {
        planUi.plan = await request(`/api/practice-plans/${encodeURIComponent(plan.id)}/player-notes`, { method: "POST", body: JSON.stringify({ player_id: player.value, block_id: block.value, category: category.value, text: text.value.trim() }) });
        planUi.status = `Added the note to ${(roster.find((p) => p.id === player.value) || {}).name || "the player"}'s development page.`;
      } catch (error) {
        showError(error.message);
      }
      renderPlanPage();
    };
    const sent = plan.player_notes || [];
    return el(
      "section",
      { className: "card plan-player-card" },
      el("h2", {}, "Notes for players"),
      el("p", { className: "meta" }, "Each note is added to the player's page in Player Development, labeled with this practice."),
      el("div", { className: "form plan-player-form" },
        el("div", { className: "plan-player-row" }, el("label", {}, "Player", player), el("label", {}, "During", block), el("label", {}, "Add to", category)),
        el("label", {}, "Note", text),
        el("div", { className: "row modal-actions" }, el("button", { type: "button", className: "btn btn-primary", onClick: send }, menuIcon("send"), "Add to player's page")),
      ),
      sent.length ? el("ul", { className: "plan-player-notes" }, sent.map((n) => el("li", {}, el("strong", {}, n.player_name || "Player"), ` ${n.text}`, el("span", { className: "meta" }, ` · ${msgWhen(n.at)}`)))) : null,
    );
  }

  function renderPlanChooser(ev) {
    const earlier = planUi.plans
      .filter((p) => p.event && !p.template && p.team_id === ev.team_id && `${p.event.date} ${p.event.start_time || ""}` < `${ev.date} ${ev.start_time || ""}`)
      .sort((a, b) => (a.event.date < b.event.date ? 1 : -1));
    const templates = planUi.plans.filter((p) => p.template && (!p.team_id || p.team_id === ev.team_id));
    const option = (title, desc, onClick, extra) =>
      el("button", { type: "button", className: "plan-option", disabled: planUi.busy, onClick }, el("strong", {}, title), el("span", { className: "meta" }, desc), extra || null);
    const blank = { event_id: ev.id, blocks: [{ kind: "team", minutes: 10, title: "Warm-up" }] };
    fill(
      pageView,
      pageTop(`Plan: ${ev.title}`, [el("button", { type: "button", className: "btn", onClick: () => go("schedule") }, shellIcon("chevL", "ico"), "Schedule")]),
      el(
        "section",
        { className: "card plan-chooser" },
        el("p", { className: "plan-summary-line" }, el("span", {}, shellIcon("calendar", "ico ico-sm"), planDateLine({ event: ev })), teamById(ev.team_id) ? el("span", {}, shellIcon("users", "ico ico-sm"), teamById(ev.team_id).name) : null),
        el("h2", {}, "How do you want to start?"),
        el("div", { className: "plan-options" },
          option("Blank plan", "Start with a warm-up and build from there.", () => createPlan(blank)),
          earlier.length
            ? option("Copy last practice", `${earlier[0].title} · ${parseYmd(earlier[0].event.date).toLocaleDateString(undefined, { month: "short", day: "numeric" })} · ${earlier[0].total_minutes} min`, () => createPlan({ event_id: ev.id, copy_from: "last" }))
            : option("Copy last practice", "No earlier plan for this team yet.", () => {}, null),
        ),
        templates.length ? el("h3", { className: "plan-chooser-label" }, "Your templates") : null,
        templates.length ? el("div", { className: "plan-options" }, templates.map((t) => option(t.title, `${t.total_minutes} min · ${(t.blocks || []).length} blocks`, () => createPlan({ event_id: ev.id, copy_from: t.id })))) : null,
        el("h3", { className: "plan-chooser-label" }, "Starter templates"),
        el("div", { className: "plan-options" }, planUi.starters.map((t) => option(t.title, `${t.total_minutes} min · ${t.notes}`, () => createPlan({ event_id: ev.id, copy_from: t.id })))),
      ),
    );
    const disabled = pageView.querySelectorAll(".plan-option");
    if (!earlier.length && disabled[1]) disabled[1].disabled = true;
  }

  function planDraft(plan) {
    return JSON.parse(JSON.stringify(planPayload(plan)));
  }

  async function ensurePlanEditorData() {
    if (!planUi.skills.length) {
      try {
        planUi.skills = ((await request("/api/skills")).skills || []).map((s) => s.name);
      } catch (_error) {
        planUi.skills = [];
      }
    }
    if (!libraries.drills.loaded) await loadResources("drills");
  }

  function renderPlanEditor(plan) {
    if (!planUi.draft) planUi.draft = planDraft(plan);
    if (!planUi.skills.length && !planUi.loadingSkills) {
      planUi.loadingSkills = true;
      ensurePlanEditorData().then(() => renderPlanPage());
    }
    const d = planUi.draft;
    const rerender = () => renderPlanPage();
    const drills = (libraries.drills.items || []).filter((r) => !r.deleted_at && (!r.team_id || !plan.team_id || r.team_id === plan.team_id)).sort((a, b) => a.title.localeCompare(b.title));
    const coaches = [...new Set((state.staff || []).map((s) => s.name).filter(Boolean))];
    const textInput = (obj, key, attrs) => el("input", { type: "text", value: obj[key] || "", onInput: (e) => (obj[key] = e.target.value), ...attrs });
    const drillSelect = (obj) =>
      el(
        "select",
        {
          "aria-label": "Drill",
          onChange: (e) => {
            obj.resource_id = e.target.value;
            const item = drills.find((r) => r.id === obj.resource_id);
            if (item && !(obj.title || "").trim()) obj.title = item.title;
            rerender();
          },
        },
        el("option", { value: "" }, "No drill from the library"),
        drills.map((r) => el("option", { value: r.id, selected: r.id === obj.resource_id }, r.title)),
      );
    const skillSelect = (obj) =>
      el("select", { "aria-label": "Skill", onChange: (e) => (obj.skill = e.target.value) }, el("option", { value: "" }, "No skill"), [...new Set([...planUi.skills, ...(obj.skill ? [obj.skill] : [])])].map((s) => el("option", { value: s, selected: s === obj.skill }, s)));
    const coachInput = (obj) => textInput(obj, "coach", { list: "plan-coaches", placeholder: "Coach", "aria-label": "Coach", maxlength: "120" });
    const move = (i, step) => {
      const j = i + step;
      if (j < 0 || j >= d.blocks.length) return;
      [d.blocks[i], d.blocks[j]] = [d.blocks[j], d.blocks[i]];
      rerender();
    };
    const tool = (icon, label, onClick, danger) => el("button", { type: "button", className: "icon-btn msg-tool" + (danger ? " danger" : ""), title: label, "aria-label": label, onClick }, icon);
    const blocks = d.blocks.map((b, i) => {
      const kind = el(
        "select",
        {
          "aria-label": "Block type",
          onChange: (e) => {
            b.kind = e.target.value;
            if (b.kind === "stations" && !(b.stations || []).length) {
              b.stations = [{ title: b.title || "Station 1", resource_id: b.resource_id || "", skill: b.skill || "", coach: b.coach || "", notes: "" }, { title: "Station 2", resource_id: "", skill: "", coach: "", notes: "" }];
              b.title = "Stations";
            }
            rerender();
          },
        },
        el("option", { value: "team", selected: b.kind !== "stations" }, "Whole team"),
        el("option", { value: "stations", selected: b.kind === "stations" }, "Stations"),
      );
      const minutes = el("input", { type: "number", min: "1", max: "180", value: String(b.minutes || ""), "aria-label": b.kind === "stations" ? "Minutes per rotation" : "Minutes", onChange: (e) => { b.minutes = Number(e.target.value) || 0; rerender(); } });
      const head = el(
        "div",
        { className: "plan-edit-head" },
        el("span", { className: "plan-edit-num" }, String(i + 1)),
        el("label", {}, "Type", kind),
        el("label", { className: "plan-edit-min" }, b.kind === "stations" ? "Min per rotation" : "Minutes", minutes),
        b.kind === "stations" ? el("span", { className: "meta" }, `= ${blockMinutes(b)} min`) : null,
        el("span", { className: "plan-edit-tools" },
          tool(shellIcon("chevU", "ico ico-sm"), "Move up", () => move(i, -1)),
          tool(shellIcon("chevD", "ico ico-sm"), "Move down", () => move(i, 1)),
          tool(menuIcon("copy"), "Duplicate block", () => { d.blocks.splice(i + 1, 0, JSON.parse(JSON.stringify({ ...b, id: undefined, stations: (b.stations || []).map((s) => ({ ...s, id: undefined })) }))); rerender(); }),
          tool(menuIcon("delete"), "Remove block", () => { if (d.blocks.length === 1) { showError("A plan needs at least one block."); return; } d.blocks.splice(i, 1); rerender(); }, true),
        ),
      );
      if (b.kind !== "stations") {
        return el(
          "article",
          { className: "plan-edit-block" },
          head,
          el("div", { className: "plan-edit-grid" },
            el("label", { className: "wide" }, "Activity", textInput(b, "title", { maxlength: "120", placeholder: "e.g. Partner throwing" })),
            el("label", {}, "Drill", drillSelect(b)),
            el("label", {}, "Skill", skillSelect(b)),
            el("label", {}, "Coach", coachInput(b)),
            el("label", { className: "wide" }, "Notes", textInput(b, "notes", { maxlength: "1000", placeholder: "Setup, reps, coaching points" })),
          ),
        );
      }
      return el(
        "article",
        { className: "plan-edit-block stations" },
        head,
        el("div", { className: "plan-edit-grid" },
          el("label", { className: "wide" }, "Block name", textInput(b, "title", { maxlength: "120", placeholder: "e.g. Hitting stations" })),
          el("label", { className: "wide" }, "Notes", textInput(b, "notes", { maxlength: "1000", placeholder: "e.g. Rotate on the whistle" })),
        ),
        el("div", { className: "plan-edit-stations" },
          b.stations.map((s, j) =>
            el(
              "div",
              { className: "plan-edit-station" },
              el("span", { className: "plan-station-num" }, String(j + 1)),
              el("div", { className: "plan-edit-grid" },
                el("label", { className: "wide" }, "Station", textInput(s, "title", { maxlength: "120", placeholder: "e.g. Tee work" })),
                el("label", {}, "Drill", drillSelect(s)),
                el("label", {}, "Skill", skillSelect(s)),
                el("label", {}, "Coach", coachInput(s)),
                el("label", { className: "wide" }, "Notes", textInput(s, "notes", { maxlength: "1000" })),
              ),
              tool(menuIcon("delete"), "Remove station", () => { if (b.stations.length <= 2) { showError("A stations block needs at least two stations."); return; } b.stations.splice(j, 1); rerender(); }, true),
            ),
          ),
          b.stations.length < 8 ? el("button", { type: "button", className: "btn btn-sm", onClick: () => { b.stations.push({ title: `Station ${b.stations.length + 1}`, resource_id: "", skill: "", coach: "", notes: "" }); rerender(); } }, shellIcon("plus", "ico ico-sm"), "Add station") : null,
        ),
      );
    });
    const length = planLengthNote(plan, d.blocks);
    const save = async () => {
      try {
        planUi.plan = await request(`/api/practice-plans/${encodeURIComponent(plan.id)}`, { method: "PUT", body: JSON.stringify(d) });
        planUi.draft = null;
        planUi.mode = "view";
        planUi.status = "Saved the plan.";
        loadPracticePlans();
      } catch (error) {
        showError(error.message);
        return;
      }
      renderPlanPage();
    };
    const cancel = () => {
      planUi.draft = null;
      planUi.mode = "view";
      renderPlanPage();
    };
    const notes = el("textarea", { rows: "2", maxlength: "1000", placeholder: "Focus for the day, equipment, field setup", "aria-label": "Plan notes", onInput: (e) => (d.notes = e.target.value) });
    notes.value = d.notes || "";
    fill(
      pageView,
      pageTop(plan.template ? "Edit template" : "Edit practice plan", [
        el("button", { type: "button", className: "btn", onClick: cancel }, "Cancel"),
        el("button", { type: "button", className: "btn btn-primary", onClick: save }, shellIcon("check", "ico"), "Save plan"),
      ]),
      el("datalist", { id: "plan-coaches" }, coaches.map((c) => el("option", { value: c }))),
      el(
        "section",
        { className: "card plan-edit-top" },
        el("p", { className: "plan-summary-line" }, el("span", {}, shellIcon("calendar", "ico ico-sm"), planDateLine(plan)), el("span", { className: length.over ? "plan-over" : "" }, shellIcon("clock", "ico ico-sm"), length.text)),
        el("div", { className: "form plan-edit-meta" },
          el("label", {}, "Plan name", textInput(d, "title", { maxlength: "120" })),
          el("label", {}, "Notes for coaches", notes),
          plan.template ? null : el("label", { className: "check-row" }, el("input", { type: "checkbox", checked: Boolean(d.shared), onChange: (e) => (d.shared = e.target.checked) }), el("span", {}, "Players and families can see this plan", el("span", { className: "meta msg-notify-note" }, "They see the blocks, times, stations and groups, never your after-practice notes."))),
        ),
      ),
      planGroupsEditor(plan, d, rerender),
      el("section", { className: "card" }, el("h2", {}, "Blocks"), el("div", { className: "plan-edit-list" }, blocks),
        el("div", { className: "row plan-add-row" },
          el("button", { type: "button", className: "btn", onClick: () => { d.blocks.push({ kind: "team", minutes: 10, title: "", resource_id: "", skill: "", coach: "", notes: "" }); rerender(); } }, shellIcon("plus", "ico"), "Whole-team block"),
          el("button", { type: "button", className: "btn", onClick: () => { d.blocks.push({ kind: "stations", minutes: 10, title: "Stations", notes: "", stations: [1, 2, 3].map((n) => ({ title: `Station ${n}`, resource_id: "", skill: "", coach: "", notes: "" })) }); rerender(); } }, shellIcon("plus", "ico"), "Stations block"),
        ),
        el("div", { className: "row modal-actions" }, el("button", { type: "button", className: "btn", onClick: cancel }, "Cancel"), el("button", { type: "button", className: "btn btn-primary", onClick: save }, shellIcon("check", "ico"), "Save plan")),
      ),
    );
  }

  function planGroupsEditor(plan, d, rerender) {
    const roster = (state.players || []).filter((p) => !plan.team_id || p.team_id === plan.team_id).sort((a, b) => a.name.localeCompare(b.name));
    const count = el(
      "select",
      {
        "aria-label": "Number of groups",
        onChange: (e) => {
          const n = Number(e.target.value);
          while (d.groups.length < n) d.groups.push({ name: `Group ${String.fromCharCode(65 + d.groups.length)}`, player_ids: [] });
          d.groups.length = n;
          rerender();
        },
      },
      [0, 2, 3, 4, 5, 6].map((n) => el("option", { value: String(n), selected: d.groups.length === n }, n ? `${n} groups` : "No groups")),
    );
    const split = () => {
      if (!d.groups.length) return;
      d.groups.forEach((g) => (g.player_ids = []));
      roster.forEach((p, i) => d.groups[i % d.groups.length].player_ids.push(p.id));
      rerender();
    };
    const groupOf = (pid) => d.groups.findIndex((g) => (g.player_ids || []).includes(pid));
    const assign = (pid, index) => {
      d.groups.forEach((g) => (g.player_ids = (g.player_ids || []).filter((x) => x !== pid)));
      if (index >= 0) d.groups[index].player_ids.push(pid);
    };
    return el(
      "section",
      { className: "card plan-groups-edit" },
      el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "Groups"), el("p", { className: "meta" }, "Groups rotate through every stations block together."))),
      el("div", { className: "row plan-groups-tools" }, count, roster.length && d.groups.length ? el("button", { type: "button", className: "btn btn-sm", onClick: split }, "Split the roster evenly") : null),
      d.groups.length
        ? el("div", { className: "plan-group-names" }, d.groups.map((g, i) => el("label", {}, el("span", { className: `plan-group-chip g${i % 6}` }, `Group ${i + 1}`), el("input", { type: "text", maxlength: "40", value: g.name, "aria-label": `Group ${i + 1} name`, onInput: (e) => (g.name = e.target.value), onChange: rerender }))))
        : null,
      d.groups.length && roster.length
        ? el(
            "div",
            { className: "plan-assign" },
            roster.map((p) =>
              el(
                "label",
                { className: "plan-assign-row" },
                el("span", {}, p.name),
                el("select", { "aria-label": `Group for ${p.name}`, onChange: (e) => assign(p.id, Number(e.target.value)) }, el("option", { value: "-1" }, "Not in a group"), d.groups.map((g, i) => el("option", { value: String(i), selected: groupOf(p.id) === i }, g.name))),
              ),
            ),
          )
        : null,
    );
  }

  function practicePlansSection(content, player) {
    if (!planUi.loaded) return null;
    const today = ymd(new Date());
    const plans = planUi.plans.filter((p) => !p.template && p.event && (!p.team_id || teamSelected(p.team_id)));
    const upcoming = plans.filter((p) => p.event.date >= today).sort((a, b) => (a.event.date > b.event.date ? 1 : -1));
    const past = plans.filter((p) => p.event.date < today).slice(0, 5);
    if (player && !upcoming.length) return null;
    const row = (p) =>
      el(
        "button",
        { type: "button", className: "plan-row", onClick: () => openPlan(p.id) },
        el("span", { className: "plan-row-date" }, el("b", {}, parseYmd(p.event.date).toLocaleDateString(undefined, { month: "short", day: "numeric" })), parseYmd(p.event.date).toLocaleDateString(undefined, { weekday: "short" })),
        el("span", { className: "plan-row-main" }, el("strong", {}, p.title), el("span", { className: "meta" }, [p.event.start_time ? fmtTime(p.event.start_time) : "", `${p.total_minutes} min`, (p.blocks || []).length + " blocks", shell.teams.length > 1 && p.team_id ? teamShort(p.team_id) : ""].filter(Boolean).join(" · "))),
        !player && p.shared ? el("span", { className: "contact-tag primary" }, "Shared") : null,
        !player && p.review && p.review.at ? el("span", { className: "contact-tag ok" }, "Reviewed") : null,
      );
    const unplanned = content
      ? (shell.events || []).filter((ev) => ["practice", "training"].includes(ev.type) && !ev.cancelled && !ev.plan_id && ev.date >= today && ev.date <= ymd(new Date(Date.now() + 14 * 86400000)) && teamSelected(ev.team_id)).slice(0, 6)
      : [];
    const templates = planUi.plans.filter((p) => p.template);
    return el(
      "section",
      { className: "card plan-list-card" },
      el("div", { className: "prog-head" }, el("h2", {}, "Practice plans"), el("p", { className: "meta" }, player ? "What your coaches have planned for upcoming practices." : "Timed plans for practices on the Schedule, with stations and groups. Open a practice on the Schedule and choose Plan this practice.")),
      upcoming.length ? el("div", { className: "plan-rows" }, upcoming.map(row)) : el("p", { className: "empty" }, "No upcoming practices are planned yet."),
      unplanned.length
        ? el("div", { className: "plan-unplanned" }, el("span", { className: "meta" }, "Not planned yet:"), unplanned.map((ev) => el("button", { type: "button", className: "chip", onClick: () => startPlanFor(ev) }, shellIcon("plus", "ico ico-sm"), `${parseYmd(ev.date).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })} ${ev.title}`)))
        : null,
      !player && past.length ? el("details", { className: "plan-past" }, el("summary", {}, `Recent practices (${past.length})`), el("div", { className: "plan-rows" }, past.map(row))) : null,
      content
        ? el(
            "div",
            { className: "plan-templates" },
            el("span", { className: "meta" }, "Templates:"),
            templates.map((t) => el("button", { type: "button", className: "chip", onClick: () => openPlan(t.id) }, t.title)),
            planUi.starters.map((t) => el("button", { type: "button", className: "chip", title: "Starter template", onClick: () => openPlan(t.id) }, `${t.title} (starter)`)),
          )
        : null,
    );
  }

  function programsSection(content, player) {
    const items = progs.items.filter(programInScope);
    if (player && !items.length) return null;
    let body;
    if (!progs.loaded) body = el("p", { className: "empty" }, "Loading programs…");
    else if (!items.length) {
      body = el(
        "p",
        { className: "empty" },
        "No programs yet. ",
        content ? el("button", { type: "button", className: "link-btn", onClick: () => openProgramModal(null) }, "Create one") : null,
      );
    } else body = el("div", { className: "prog-grid" }, items.map((p) => programTile(p, content, player)));
    return el(
      "section",
      { className: "card prog-card", "aria-labelledby": "prog-heading" },
      el(
        "div",
        { className: "prog-head" },
        el("h2", { id: "prog-heading" }, "Programs"),
        el(
          "p",
          { className: "meta" },
          player
            ? "Multi-week plans from your coaches. Work through the files in order."
            : "Premade bundles of drills and plans, like a 10-week hitting plan. Send a whole program to players at once, or make a copy and adapt it.",
        ),
      ),
      body,
    );
  }

  function programTile(p, content, player) {
    const open = progs.open.has(p.id);
    const files = p.items || [];
    const team = p.team_id ? teamById(p.team_id) : null;
    const fresh = player ? files.filter((f) => !f.resource.seen).length : 0;
    const facts = [
      !player && shell.teams.length > 1 ? (team ? team.name : "All teams") : "",
      player ? (p.shared_at ? `Sent ${formatDay(p.shared_at)}` : "") : p.seed ? "Premade" : p.created_by ? `Made by ${p.created_by}` : "",
    ].filter(Boolean);
    const toggle = () => {
      if (progs.open.has(p.id)) progs.open.delete(p.id);
      else progs.open.add(p.id);
      renderResources();
    };
    const tile = el(
      "article",
      {
        className: "prog" + (open ? " open" : ""),
        onContextmenu: (e) => {
          if (!content) return;
          e.preventDefault();
          programMenu(p, tile, e.clientX, e.clientY);
        },
      },
      el(
        "div",
        { className: "prog-top" },
        el("span", { className: "prog-count", "aria-hidden": "true" }, el("b", {}, String(files.length)), files.length === 1 ? "file" : "files"),
        el(
          "div",
          { className: "prog-main" },
          el("h3", { className: "prog-title" }, p.title, fresh ? el("span", { className: "res-new" }, `${fresh} new`) : null),
          facts.length ? el("p", { className: "res-meta" }, facts.join(" · ")) : null,
          p.description ? el("p", { className: "prog-desc", title: p.description }, p.description) : null,
        ),
      ),
      el(
        "div",
        { className: "prog-actions" },
        player ? null : shareStatus(p, true),
        el(
          "button",
          { type: "button", className: "btn btn-sm", "aria-expanded": String(open), onClick: toggle },
          shellIcon(open ? "chevU" : "chevD", "ico ico-sm"),
          open ? "Hide files" : `View ${plural(files.length, "file")}`,
        ),
        content ? el("button", { type: "button", className: "btn btn-sm", onClick: () => openShareModal(p, true) }, menuIcon("send"), "Send") : null,
        content
          ? el(
              "button",
              {
                type: "button",
                className: "icon-btn res-more",
                "aria-label": `More actions for ${p.title}`,
                "aria-haspopup": "menu",
                title: "More actions",
                onClick: (e) => {
                  const box = e.currentTarget.getBoundingClientRect();
                  programMenu(p, tile, box.right - 220, box.bottom + 4);
                },
              },
              menuIcon("more"),
            )
          : null,
      ),
      open
        ? el(
            "ol",
            { className: "prog-files" },
            files.map((f, i) => {
              const r = f.resource;
              const unseen = player && !r.seen;
              return el(
                "li",
                { className: "prog-file" + (unseen ? " unseen" : "") },
                el("span", { className: "prog-step", "aria-hidden": "true" }, String(i + 1)),
                resourceBadge(r),
                el(
                  "button",
                  { type: "button", className: "res-title", onClick: () => openProgramFile(r) },
                  f.label,
                  unseen ? el("span", { className: "res-new" }, "New") : null,
                ),
                el("span", { className: "res-meta prog-file-cat" }, resourceCategory(r.category, "drills").one),
                el("button", { type: "button", className: "btn btn-sm", onClick: () => openProgramFile(r) }, "Open"),
              );
            }),
          )
        : null,
    );
    return tile;
  }

  function openProgramFile(r) {
    if (isPlayerView() && !r.seen) {
      const copy = libraries.drills.items.find((x) => x.id === r.id);
      if (copy) copy.seen = true;
    }
    openResource(r);
  }

  function programMenu(p, row, x, y) {
    const shared = p.shared && p.shared !== "none";
    const open = progs.open.has(p.id);
    showContextMenu({
      title: p.title,
      sub: `Program · ${plural((p.items || []).length, "file")}`,
      badge: el("span", { className: "res-badge c-program", "aria-hidden": "true" }, "PLAN"),
      groups: [
        {
          label: "Open",
          items: [
            {
              label: open ? "Hide files" : "View files",
              icon: "view",
              action: () => {
                if (open) progs.open.delete(p.id);
                else progs.open.add(p.id);
                renderResources();
              },
            },
          ],
        },
        {
          label: "Players",
          items: [
            { label: shared ? "Send to more players" : "Send to players", icon: "send", action: () => openShareModal(p, true) },
            shared ? { label: "Stop sharing", icon: "unshare", action: () => stopSharingProgram(p) } : null,
          ].filter(Boolean),
        },
        {
          label: "Organize",
          items: [
            { label: "Edit program", icon: "edit", action: () => openProgramModal(p) },
            { label: "Make a copy", icon: "copy", action: () => duplicateProgram(p) },
          ],
        },
        { label: "Remove", items: [{ label: "Delete program", icon: "delete", danger: true, action: () => deleteProgram(p) }] },
      ],
      row,
      x,
      y,
    });
  }

  async function stopSharingProgram(p) {
    if (!window.confirm(`Stop sharing "${p.title}"? Players won't see the program or its files on their Drills & Plans page anymore.`)) return;
    try {
      const result = await request(`/api/programs/${encodeURIComponent(p.id)}/share`, { method: "POST", body: JSON.stringify({ audience: "none" }) });
      await loadResources("drills");
      res.note = `"${p.title}" is no longer shared.`;
      replaceProgram(result);
    } catch (error) {
      showError(error.message);
    }
  }

  async function duplicateProgram(p) {
    try {
      const copy = await request(`/api/programs/${encodeURIComponent(p.id)}/duplicate`, { method: "POST", body: "{}" });
      res.note = `Made a copy of "${p.title}".`;
      progs.open.add(copy.id);
      replaceProgram(copy);
      openProgramModal(copy);
    } catch (error) {
      showError(error.message);
    }
  }

  async function deleteProgram(p) {
    if (!window.confirm(`Delete the program "${p.title}"? Its drills and plans stay in the library.`)) return;
    try {
      await request(`/api/programs/${encodeURIComponent(p.id)}`, { method: "DELETE" });
      progs.items = progs.items.filter((x) => x.id !== p.id);
      res.note = `Deleted the program "${p.title}".`;
      renderResources();
    } catch (error) {
      showError(error.message);
    }
  }

  // Program editor: pick library files on the left, order and label them on the right.
  function programError(message) {
    const box = document.getElementById("program-error");
    box.textContent = message || "";
    box.classList.toggle("hidden", !message);
  }

  function openProgramModal(p) {
    closePlayerMenu();
    progs.editing = p;
    programForm.reset();
    programError("");
    progs.query = "";
    const teamSelect = document.getElementById("program-team");
    const limited = state.role === "staff" && !canAdmin();
    fill(
      teamSelect,
      limited ? null : el("option", { value: "" }, "All teams"),
      shell.teams.filter((t) => !t.archived || (p && p.team_id === t.id)).map((t) => el("option", { value: t.id }, t.name)),
    );
    document.getElementById("program-team-label").classList.toggle("hidden", shell.teams.length < 2 && !limited);
    document.getElementById("program-modal-title").textContent = p ? "Edit program" : "New program";
    document.getElementById("program-save").textContent = p ? "Save changes" : "Create program";
    if (p) {
      document.getElementById("program-title").value = p.title;
      document.getElementById("program-description").value = p.description || "";
      teamSelect.value = p.team_id || "";
      progs.chosen = (p.items || []).map((f) => ({ id: f.resource_id, label: f.label === f.resource.title ? "" : f.label }));
    } else {
      const picked = shell.teams.filter((t) => shell.teamSel.has(t.id));
      teamSelect.value = picked.length === 1 ? picked[0].id : teamSelect.options[0] ? teamSelect.options[0].value : "";
      progs.chosen = [];
    }
    renderProgramBuilder();
    showDialog(programModal);
    document.getElementById("program-title").focus();
  }

  function programFits(item) {
    const team = document.getElementById("program-team").value;
    return !item.team_id || item.team_id === team;
  }

  function renderProgramBuilder() {
    const byId = new Map(libraries.drills.items.map((r) => [r.id, r]));
    progs.chosen = progs.chosen.filter((c) => byId.has(c.id) && programFits(byId.get(c.id)));
    const chosenIds = new Set(progs.chosen.map((c) => c.id));
    const q = progs.query.trim().toLowerCase();
    const available = libraries.drills.items.filter(
      (r) => !chosenIds.has(r.id) && programFits(r) && (!q || [r.title, r.notes, r.file_name].join(" ").toLowerCase().includes(q)),
    );
    const groups = LIBRARIES.drills.cats.map((c) => ({ c, items: available.filter((r) => r.category === c.id) })).filter((g) => g.items.length);
    fill(
      document.getElementById("program-library"),
      groups.length
        ? groups.map((g) =>
            el(
              "div",
              { className: "prog-lib-group" },
              el("h5", {}, el("span", { className: `type-dot c-${g.c.id}` }), g.c.label),
              g.items.map((r) =>
                el(
                  "button",
                  {
                    type: "button",
                    className: "prog-lib-item",
                    title: `Add "${r.title}"`,
                    onClick: () => {
                      progs.chosen.push({ id: r.id, label: "" });
                      renderProgramBuilder();
                    },
                  },
                  el("span", { className: "prog-lib-title" }, r.title),
                  el("span", { className: "prog-lib-add", "aria-hidden": "true" }, "+ Add"),
                ),
              ),
            ),
          )
        : el("p", { className: "meta" }, libraries.drills.items.length ? "Everything that fits is already in the program." : "Add drills and plans to the library first."),
    );
    document.getElementById("program-count").textContent = String(progs.chosen.length);
    const move = (i, d) => {
      const [entry] = progs.chosen.splice(i, 1);
      progs.chosen.splice(i + d, 0, entry);
      renderProgramBuilder();
    };
    fill(
      document.getElementById("program-items"),
      progs.chosen.length
        ? progs.chosen.map((c, i) => {
            const r = byId.get(c.id);
            return el(
              "li",
              { className: "prog-order-row" },
              el("span", { className: "prog-step", "aria-hidden": "true" }, String(i + 1)),
              el(
                "div",
                { className: "prog-order-main" },
                el("input", {
                  type: "text",
                  maxLength: 120,
                  value: c.label,
                  placeholder: r.title,
                  "aria-label": `Label for ${r.title}`,
                  onInput: (e) => {
                    c.label = e.target.value;
                  },
                }),
                c.label ? el("span", { className: "meta" }, r.title) : el("span", { className: "meta" }, resourceCategory(r.category, "drills").one),
              ),
              el("button", { type: "button", className: "icon-btn", "aria-label": `Move ${r.title} up`, disabled: i === 0, onClick: () => move(i, -1) }, shellIcon("chevU", "ico ico-sm")),
              el("button", { type: "button", className: "icon-btn", "aria-label": `Move ${r.title} down`, disabled: i === progs.chosen.length - 1, onClick: () => move(i, 1) }, shellIcon("chevD", "ico ico-sm")),
              el(
                "button",
                {
                  type: "button",
                  className: "icon-btn",
                  "aria-label": `Remove ${r.title}`,
                  onClick: () => {
                    progs.chosen.splice(i, 1);
                    renderProgramBuilder();
                  },
                },
                shellIcon("x", "ico ico-sm"),
              ),
            );
          })
        : el("li", { className: "prog-order-empty meta" }, "Add drills and plans from the list. Put them in the order players should do them."),
    );
  }

  document.getElementById("program-search").addEventListener("input", (e) => {
    progs.query = e.target.value;
    renderProgramBuilder();
  });
  document.getElementById("program-team").addEventListener("change", renderProgramBuilder);
  document.getElementById("cancel-program").addEventListener("click", () => hideDialog(programModal));
  programForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    programError("");
    if (!progs.chosen.length) {
      programError("Add at least one drill or plan to the program.");
      return;
    }
    const save = document.getElementById("program-save");
    const body = {
      title: document.getElementById("program-title").value.trim(),
      description: document.getElementById("program-description").value,
      team_id: document.getElementById("program-team").value,
      items: progs.chosen.map((c) => ({ resource_id: c.id, label: c.label.trim() })),
    };
    save.disabled = true;
    try {
      const editing = progs.editing;
      const item = editing
        ? await request(`/api/programs/${encodeURIComponent(editing.id)}`, { method: "PUT", body: JSON.stringify(body) })
        : await request("/api/programs", { method: "POST", body: JSON.stringify(body) });
      hideDialog(programModal);
      res.note = editing ? `Saved "${item.title}".` : `Created the program "${item.title}".`;
      progs.open.add(item.id);
      replaceProgram(item);
    } catch (error) {
      programError(error.message);
    } finally {
      save.disabled = false;
    }
  });

  // ----- team store & fundraising -----
  const STORE_CATEGORIES = [
    { id: "uniforms", label: "Uniforms & spirit wear" },
    { id: "equipment", label: "Equipment" },
    { id: "workout", label: "Workout & training gear" },
    { id: "other", label: "Other" },
  ];
  const shop = { items: [], loaded: false, cat: "all", editing: null, kind: "item", notifying: null, note: "", reminders: [], photo: { file: null, remove: false, url: "" } };
  const storeModal = document.getElementById("store-modal");
  const storeForm = document.getElementById("store-form");
  const storeNotifyModal = document.getElementById("store-notify-modal");
  const storeNotifyForm = document.getElementById("store-notify-form");

  function storeCategoryLabel(id) {
    const cat = STORE_CATEGORIES.find((c) => c.id === id);
    return cat ? cat.label : "Other";
  }

  function unseenStore(kind) {
    return isPlayerView() ? shop.items.filter((e) => e.kind === kind && !e.seen).length : 0;
  }

  async function loadStore() {
    if (!state.role) return;
    try {
      const data = await request("/api/store");
      shop.items = data.store || [];
    } catch (_error) {
      shop.items = [];
    }
    shop.loaded = true;
    if (shell.view === "store" || shell.view === "fundraising") renderStore();
    else renderSide();
  }

  function replaceStoreEntry(entry) {
    const index = shop.items.findIndex((e) => e.id === entry.id);
    if (index >= 0) shop.items[index] = entry;
    else shop.items.unshift(entry);
    renderStore();
  }

  // The copy is a draft next to the original, opened for editing straight away.
  async function duplicateStoreEntry(entry) {
    try {
      const copy = await request(`/api/store/${encodeURIComponent(entry.id)}/duplicate`, { method: "POST", body: "{}" });
      const index = shop.items.findIndex((e) => e.id === entry.id);
      shop.items.splice(index >= 0 ? index + 1 : 0, 0, copy);
      shop.note = `Made a draft copy of "${entry.title}". Change what's different, then post it.`;
      renderStore();
      openStoreModal(copy);
    } catch (error) {
      showError(error.message);
    }
  }

  function storeInScope(entry) {
    return isPlayerView() || !entry.team_id || teamSelected(entry.team_id);
  }

  function money(n) {
    const value = Number(n) || 0;
    return "$" + value.toLocaleString(undefined, { minimumFractionDigits: value % 1 ? 2 : 0, maximumFractionDigits: 2 });
  }

  function daysFromToday(day) {
    return Math.round((parseYmd(day) - parseYmd(ymd(new Date()))) / 86400000);
  }

  function shortDate(day) {
    return parseYmd(day).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
  }

  function openStoreEntry(entry) {
    if (!entry.url) return;
    window.open(entry.url, "_blank", "noopener,noreferrer");
    if (isPlayerView() && !entry.seen) {
      entry.seen = true;
      request(`/api/store/${encodeURIComponent(entry.id)}/seen`, { method: "POST", body: "{}" }).catch(() => {});
      renderStore();
    }
  }

  async function copyStoreLink(entry) {
    try {
      await navigator.clipboard.writeText(entry.url);
      shop.note = "Link copied.";
    } catch (_error) {
      shop.note = entry.url;
    }
    renderStore();
  }

  function storeMenu(entry, node, x, y) {
    const groups = [];
    if (entry.url) {
      groups.push({
        label: "Open",
        items: [
          { label: "Open link", icon: "view", action: () => openStoreEntry(entry) },
          { label: "Copy link", icon: "copy", action: () => copyStoreLink(entry) },
        ],
      });
    }
    if (canContent()) {
      const draft = entry.status === "draft";
      groups.push(
        {
          label: "Players",
          items: [
            draft
              ? { label: "Post now", icon: "upload", action: () => publishStoreEntry(entry) }
              : { label: "Notify players", icon: "send", action: () => openStoreNotify(entry) },
            draft || !entry.audience_count ? null : { label: "Notify one player", icon: "send", action: () => openStoreNotify(entry, true) },
            entry.notify_at ? { label: "Cancel scheduled notice", icon: "clear", action: () => cancelStoreNotice(entry) } : null,
          ].filter(Boolean),
        },
        {
          label: "Organize",
          items: [
            { label: "Edit details", icon: "edit", action: () => openStoreModal(entry) },
            { label: "Duplicate", icon: "copy", action: () => duplicateStoreEntry(entry) },
            entry.kind === "fundraiser" && entry.url ? { label: "Refresh logo", icon: "resetLogin", action: () => refreshStoreLogo(entry) } : null,
          ].filter(Boolean),
        },
        { label: "Remove", items: [{ label: "Delete", icon: "delete", danger: true, action: () => deleteStoreEntry(entry) }] },
      );
    }
    if (!groups.length) return;
    const sub = entry.kind === "fundraiser" ? `Fundraiser · ${entry.audience}` : `${storeCategoryLabel(entry.category)} · ${entry.audience}`;
    showContextMenu({ title: entry.title, sub, groups, row: node, x, y });
  }

  function storeCardShell(entry, cls, player, children) {
    const node = el(
      "article",
      {
        className: `store-card ${cls}` + (player && !entry.seen ? " unseen" : ""),
        tabIndex: 0,
        onContextmenu: (e) => {
          e.preventDefault();
          storeMenu(entry, node, e.clientX, e.clientY);
        },
        onKeydown: (e) => {
          if (e.target !== node) return;
          if (e.key === "Enter") openStoreEntry(entry);
          if (e.key === "ContextMenu" || (e.shiftKey && e.key === "F10")) {
            e.preventDefault();
            const box = node.getBoundingClientRect();
            storeMenu(entry, node, box.left + 24, box.top + 40);
          }
        },
      },
      children,
    );
    return node;
  }

  function storeImageUrl(entry) {
    return `/api/store/${encodeURIComponent(entry.id)}/image?v=${encodeURIComponent(entry.image_version || "")}`;
  }

  function storeBanner(entry) {
    if (!entry.has_image) return null;
    const img = el("img", { src: storeImageUrl(entry), alt: entry.title, loading: "lazy", decoding: "async" });
    if (!entry.url) return el("div", { className: "store-banner" }, img);
    return el("button", { type: "button", className: "store-banner", tabIndex: -1, onClick: () => openStoreEntry(entry) }, img);
  }

  function storeMoreBtn(entry, getNode) {
    if (!canContent() && !entry.url) return null;
    return el(
      "button",
      {
        type: "button",
        className: "icon-btn res-more",
        "aria-label": `More actions for ${entry.title}`,
        "aria-haspopup": "menu",
        title: "More actions",
        onClick: (e) => {
          const box = e.currentTarget.getBoundingClientRect();
          storeMenu(entry, getNode(), box.right - 220, box.bottom + 4);
        },
      },
      menuIcon("more"),
    );
  }

  function fmtWhen(iso) {
    return new Date(iso).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  }

  function storeSchedule(entry, content) {
    if (!content) return null;
    const lines = [];
    if (entry.notify_at) {
      lines.push(
        el(
          "p",
          { className: "store-sched" },
          menuIcon("send"),
          el("span", {}, `${entry.status === "draft" ? "Posts and notifies" : "Notice scheduled"} ${fmtWhen(entry.notify_at)}`),
          el("button", { type: "button", className: "link-btn", onClick: () => cancelStoreNotice(entry) }, "Cancel"),
        ),
      );
    }
    const reminders = entry.reminders || [];
    const pending = reminders.filter((r) => !r.sent_at);
    const sent = reminders.length - pending.length;
    if (reminders.length) {
      const parts = [];
      if (pending.length) parts.push(`${plural(pending.length, "reminder")} · next ${fmtWhen(pending[0].at)}`);
      if (sent) parts.push(`${sent} sent`);
      lines.push(el("p", { className: "store-sched" }, shellIcon("bell", "ico ico-sm"), el("span", {}, parts.join(" · "))));
    }
    return lines.length ? el("div", { className: "store-scheds" }, lines) : null;
  }

  function storeFoot(entry, content, primaryLabel) {
    if (content && entry.status === "draft") {
      return el(
        "div",
        { className: "store-foot" },
        el("button", { type: "button", className: "btn btn-sm btn-primary", onClick: () => publishStoreEntry(entry) }, menuIcon("upload"), "Post now"),
        el("button", { type: "button", className: "btn btn-sm", onClick: () => openStoreModal(entry) }, menuIcon("edit"), "Edit"),
        el("span", { className: "store-seen" }, "Players can't see drafts"),
      );
    }
    return el(
      "div",
      { className: "store-foot" },
      entry.url
        ? el("button", { type: "button", className: "btn btn-sm btn-primary", onClick: () => openStoreEntry(entry) }, menuIcon("link"), primaryLabel)
        : null,
      content ? el("button", { type: "button", className: "btn btn-sm", onClick: () => openStoreNotify(entry) }, menuIcon("send"), "Notify") : null,
      content
        ? el(
            "span",
            { className: "store-seen", title: entry.notified_at ? `Last notified ${formatDay(entry.notified_at)}` : "Not notified yet" },
            `${entry.seen_count || 0} of ${plural(entry.audience_count || 0, "player")} opened`,
          )
        : null,
    );
  }

  function fundraiserState(entry) {
    if (entry.ends && daysFromToday(entry.ends) < 0) return { text: `Ended ${shortDate(entry.ends)}`, cls: "ended", rank: 2 };
    if (entry.starts && daysFromToday(entry.starts) > 0) return { text: `Starts ${shortDate(entry.starts)}`, cls: "", rank: 1 };
    if (entry.ends) {
      const left = daysFromToday(entry.ends);
      if (left === 0) return { text: "Ends today", cls: "soon", rank: 0 };
      return { text: `Ends ${shortDate(entry.ends)} · ${plural(left, "day")} left`, cls: left <= 7 ? "soon" : "", rank: 0 };
    }
    return { text: "Running now", cls: "", rank: 0 };
  }

  function fundLogo(entry) {
    const name = entry.logo_site || (entry.url ? resourceHost(entry.url) : "") || entry.title || "";
    const initial = (name.match(/[a-z]/i) || String(entry.title || "").match(/[a-z0-9]/i) || ["$"])[0].toUpperCase();
    const placeholder = () =>
      el("span", { className: "fund-logo fund-logo-empty" + (entry.logo_pending ? " pending" : ""), title: name, "aria-hidden": "true" }, initial);
    if (!entry.has_logo) return placeholder();
    const img = el("img", {
      className: "fund-logo",
      src: `/api/store/${encodeURIComponent(entry.id)}/logo?v=${encodeURIComponent(entry.logo_version || "")}`,
      alt: `${name} logo`,
      title: name,
      width: 32,
      height: 32,
      decoding: "async",
    });
    img.addEventListener("error", () => img.replaceWith(placeholder()));
    return img;
  }

  let storeLogoPoll = null;
  function watchStoreLogos(tries = 6) {
    clearTimeout(storeLogoPoll);
    if (!tries || !shop.items.some((e) => e.logo_pending)) return;
    storeLogoPoll = setTimeout(async () => {
      await loadStore();
      watchStoreLogos(tries - 1);
    }, 1500);
  }

  async function refreshStoreLogo(entry) {
    closePlayerMenu();
    try {
      replaceStoreEntry(await request(`/api/store/${encodeURIComponent(entry.id)}/logo`, { method: "POST", body: "{}" }));
      watchStoreLogos();
    } catch (error) {
      showError(error.message);
    }
  }

  function fundraiserCard(entry, content, player) {
    const goal = Number(entry.goal) || 0;
    const raised = Number(entry.raised) || 0;
    const pct = goal ? Math.min(100, Math.round((raised / goal) * 100)) : 0;
    const when = fundraiserState(entry);
    let node = null;
    const bar = el("span", { className: "fund-fill" });
    bar.style.width = `${pct}%`;
    node = storeCardShell(entry, "fund-card" + (when.cls === "ended" ? " ended" : "") + (entry.status === "draft" ? " draft" : ""), player, [
      el(
        "div",
        { className: "store-top" },
        fundLogo(entry),
        el("span", { className: "store-aud" }, shellIcon("users", "ico ico-sm"), entry.audience),
        entry.status === "draft" ? el("span", { className: "store-draft" }, "Draft") : null,
        player && !entry.seen ? el("span", { className: "res-new" }, "New") : null,
        storeMoreBtn(entry, () => node),
      ),
      el("h3", { className: "store-title" }, entry.title),
      storeBanner(entry),
      el("p", { className: "store-when " + when.cls }, shellIcon("clock", "ico ico-sm"), when.text),
      goal
        ? el(
            "div",
            { className: "fund-progress" },
            el(
              "div",
              { className: "fund-bar", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(pct), "aria-label": "Raised toward the goal" },
              bar,
            ),
            el("p", { className: "fund-amounts" }, el("strong", {}, money(raised)), ` raised of ${money(goal)}`, el("span", { className: "fund-pct" }, `${pct}%`)),
          )
        : raised
          ? el("p", { className: "fund-amounts" }, el("strong", {}, money(raised)), " raised so far")
          : null,
      entry.notes ? el("p", { className: "store-notes" }, entry.notes) : null,
      storeSchedule(entry, content),
      storeFoot(entry, content, "Support the team"),
    ]);
    return node;
  }

  function storeItemCard(entry, content, player) {
    const left = entry.deadline ? daysFromToday(entry.deadline) : null;
    let deadline = null;
    if (entry.deadline) {
      const text =
        left < 0 ? `Ordering closed ${shortDate(entry.deadline)}` : left === 0 ? "Order by today" : `Order by ${shortDate(entry.deadline)}` + (left <= 7 ? ` · ${plural(left, "day")} left` : "");
      deadline = el("p", { className: "store-when" + (left < 0 ? " ended" : left <= 7 ? " soon" : "") }, shellIcon("clock", "ico ico-sm"), text);
    }
    let node = null;
    node = storeCardShell(entry, "item-card" + (left !== null && left < 0 ? " ended" : "") + (entry.status === "draft" ? " draft" : ""), player, [
      el(
        "div",
        { className: "store-top" },
        el("span", { className: `store-cat c-${entry.category}` }, el("span", { className: `type-dot c-${entry.category}` }), storeCategoryLabel(entry.category)),
        entry.status === "draft" ? el("span", { className: "store-draft" }, "Draft") : null,
        player && !entry.seen ? el("span", { className: "res-new" }, "New") : null,
        storeMoreBtn(entry, () => node),
      ),
      el("h3", { className: "store-title" }, entry.title),
      storeBanner(entry),
      el("p", { className: "store-meta" }, [entry.price, resourceHost(entry.url), player ? "" : entry.audience].filter(Boolean).join(" · ")),
      deadline,
      entry.notes ? el("p", { className: "store-notes" }, entry.notes) : null,
      storeSchedule(entry, content),
      storeFoot(entry, content, "Open store"),
    ]);
    return node;
  }

  function renderStore() {
    if (shell.view !== "store" && shell.view !== "fundraising") return;
    const fundPage = shell.view === "fundraising";
    renderSide();
    const player = isPlayerView();
    const content = canContent();
    const scoped = shop.items.filter(storeInScope);
    const funds = scoped
      .filter((e) => e.kind === "fundraiser")
      .sort((a, b) => fundraiserState(a).rank - fundraiserState(b).rank || String(a.ends || "9").localeCompare(String(b.ends || "9")));
    const items = scoped.filter((e) => e.kind === "item");
    const counts = { all: items.length };
    STORE_CATEGORIES.forEach((c) => {
      counts[c.id] = items.filter((e) => e.category === c.id).length;
    });
    const shown = items
      .filter((e) => shop.cat === "all" || e.category === shop.cat)
      .sort((a, b) => {
        const open = (e) => (e.deadline && daysFromToday(e.deadline) < 0 ? 1 : 0);
        return open(a) - open(b) || String(a.deadline || "9").localeCompare(String(b.deadline || "9")) || a.title.localeCompare(b.title);
      });

    const actions = !content
      ? []
      : fundPage
        ? [el("button", { type: "button", className: "btn btn-primary", onClick: () => openStoreModal(null, "fundraiser") }, shellIcon("plus", "ico"), "Start a fundraiser")]
        : [el("button", { type: "button", className: "btn btn-primary", onClick: () => openStoreModal(null, "item") }, menuIcon("link"), "Add store link")];

    const catChips = el(
      "div",
      { className: "chips", role: "group", "aria-label": "Store categories" },
      el(
        "button",
        {
          type: "button",
          className: "chip chip-all" + (shop.cat === "all" ? " on" : ""),
          "aria-pressed": String(shop.cat === "all"),
          onClick: () => {
            shop.cat = "all";
            renderStore();
          },
        },
        "Everything",
        el("span", { className: "chip-count" }, String(counts.all)),
      ),
      STORE_CATEGORIES.map((c) =>
        el(
          "button",
          {
            type: "button",
            className: `chip c-${c.id}` + (shop.cat === c.id ? " on" : ""),
            "aria-pressed": String(shop.cat === c.id),
            onClick: () => {
              shop.cat = shop.cat === c.id ? "all" : c.id;
              renderStore();
            },
          },
          el("span", { className: `type-dot c-${c.id}` }),
          c.label,
          el("span", { className: "chip-count" }, String(counts[c.id])),
        ),
      ),
    );

    const fundEmpty = player
      ? "No fundraisers for your team right now."
      : content
        ? "No fundraisers yet. Use Start a fundraiser to post one for a team, with a goal and a link to donate or order."
        : "No fundraisers yet.";
    let shopEmpty = player ? "Nothing in the store for you yet." : "Nothing in the store yet.";
    if (items.length && !shown.length) shopEmpty = "Nothing in this category.";
    else if (content && !items.length) shopEmpty = "Nothing in the store yet. Use Add store link for jerseys, spirit wear, bats, cleats, workout gear or anything players need to order.";

    const note = shop.note ? el("p", { className: "meta store-note", role: "status" }, shop.note) : null;
    shop.note = "";

    if (fundPage) {
      fill(
        pageView,
        pageTop("Fundraising", actions),
        note,
        el(
          "section",
          { className: "card store-section" },
          el(
            "div",
            { className: "card-head" },
            el("div", {}, el("h2", {}, "Fundraisers"), el("p", { className: "meta" }, player ? "Fundraisers for your team." : "Each fundraiser is shown only to the players on its team.")),
          ),
          player ? null : el("div", { className: "filters" }, teamChips(renderStore)),
          funds.length ? el("div", { className: "store-cards fund-cards" }, funds.map((e) => fundraiserCard(e, content, player))) : el("p", { className: "empty" }, fundEmpty),
        ),
        el(
          "p",
          { className: "privacy-note" },
          player
            ? "You see the fundraisers for your team."
            : "Players only see fundraisers for their own team. Notify sends a note to each player's Messages inbox, so families who use the player's login see it too.",
        ),
      );
      return;
    }

    fill(
      pageView,
      pageTop("Team store", actions),
      note,
      el(
        "section",
        { className: "card store-section" },
        el(
          "div",
          { className: "card-head" },
          el(
            "div",
            {},
            el("h2", {}, "Shop"),
            el("p", { className: "meta" }, player ? "Uniforms, equipment and gear your coaches picked for you." : "Links for uniforms, equipment and workout gear. Each one can go to everyone, one sport, or one team."),
          ),
        ),
        el("div", { className: "filters" }, catChips, teamChips(renderStore)),
        shown.length ? el("div", { className: "store-cards" }, shown.map((e) => storeItemCard(e, content, player))) : el("p", { className: "empty" }, shopEmpty),
      ),
      el(
        "p",
        { className: "privacy-note" },
        player
          ? "You see store items for your sport and your team."
          : "Players only see items for their own sport and team. Notify sends a note to each player's Messages inbox, so families who use the player's login see it too.",
      ),
    );
  }

  // ----- Social posts & newsletters -----
  const SOCIAL_CHANNELS = [
    { id: "app", label: "In the app", hint: "Messages inbox" },
    { id: "facebook", label: "Facebook" },
    { id: "instagram", label: "Instagram" },
    { id: "tiktok", label: "TikTok" },
    { id: "x", label: "X" },
    { id: "linkedin", label: "LinkedIn" },
  ];
  const X_LIMIT = 280;
  const social = { posts: [], accounts: [], picked: new Set(), loaded: false, loading: false, filter: "all", editing: null, editingAccount: null, photo: { file: null, remove: false, url: "" }, note: "" };
  const SOCIAL_KEYS = {
    facebook: {
      fields: [
        ["page_id", "Page ID", false],
        ["token", "Page access token", true],
      ],
      help: "Create a free app at developers.facebook.com, add this Page, and make a long-lived Page access token with the pages_manage_posts permission. Posts go out as the Page, with the image if there is one.",
    },
    x: {
      fields: [
        ["api_key", "API key", false],
        ["api_secret", "API key secret", true],
        ["access_token", "Access token", false],
        ["access_secret", "Access token secret", true],
      ],
      help: "In the X developer portal (the free plan allows posting), make an app with Read and write permission, then generate its API key and an access token while signed in as this account. Sends the text and link (up to 280 characters); add images by hand.",
    },
    linkedin: {
      fields: [
        ["author", "Author", false],
        ["token", "Access token", true],
      ],
      help: "Use a LinkedIn developer app with Share on LinkedIn (or Community Management for a company page). Author is urn:li:organization:12345 for a page or urn:li:person:… for a person. Tokens last about 60 days; paste a new one when posting stops working.",
    },
  };
  const socialAccountModal = document.getElementById("social-account-modal");
  const socialAccountForm = document.getElementById("social-account-form");
  const socialModal = document.getElementById("social-modal");
  const socialForm = document.getElementById("social-form");
  const socialShareModal = document.getElementById("social-share-modal");

  function peopleCount(n) {
    return `${n} ${n === 1 ? "person" : "people"}`;
  }

  function socialChannelLabel(id) {
    return (SOCIAL_CHANNELS.find((c) => c.id === id) || { label: id }).label;
  }

  function socialImageUrl(post, download) {
    return `/api/social/${encodeURIComponent(post.id)}/image?v=${encodeURIComponent(post.image_version || "")}${download ? "&download=1" : ""}`;
  }

  function socialCaption(post) {
    return [post.body, post.link, post.hashtags].filter(Boolean).join("\n\n");
  }

  async function loadSocial() {
    if (!state.role || isPlayerView() || social.loading) return;
    social.loading = true;
    try {
      const [data, accounts] = await Promise.all([request("/api/social"), request("/api/social/accounts")]);
      social.posts = data.posts || [];
      social.accounts = accounts.accounts || [];
    } catch (_error) {
      social.posts = [];
    }
    social.loading = false;
    social.loaded = true;
    if (shell.view === "social") renderSocial();
  }

  function replaceSocialPost(post) {
    const index = social.posts.findIndex((p) => p.id === post.id);
    if (index >= 0) social.posts[index] = post;
    else social.posts.unshift(post);
  }

  function socialAccountsFor(platform) {
    return social.accounts.filter((a) => a.platform === platform);
  }

  function socialAccount(id) {
    return social.accounts.find((a) => a.id === id) || null;
  }

  function postAccounts(post, platform) {
    return (post.accounts || []).map(socialAccount).filter((a) => a && (!platform || a.platform === platform));
  }

  function shortDay(iso) {
    return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
  }

  function socialAccountsCard() {
    const admin = canAdmin();
    const rows = social.accounts.filter((a) => !a.team_id || teamSelected(a.team_id));
    return el(
      "section",
      { className: "card store-section social-accounts" },
      el(
        "div",
        { className: "card-head" },
        el("div", {}, el("h2", {}, "Accounts"), el("p", { className: "meta" }, "The team's pages and profiles. Pick which ones a post goes out from. Connected accounts post straight from here; the rest open the site for you to post.")),
        admin ? el("button", { type: "button", className: "btn btn-sm", onClick: () => openSocialAccountModal(null) }, shellIcon("plus", "ico ico-sm"), "Add account") : null,
      ),
      rows.length
        ? el(
            "div",
            { className: "social-account-list" },
            rows.map((a) =>
              el(
                "div",
                { className: "social-account-row" },
                el("span", { className: `social-site-tag site-${a.platform}` }, socialChannelLabel(a.platform)),
                el(
                  "span",
                  { className: "social-account-name" },
                  el("strong", {}, a.name),
                  a.handle ? el("span", { className: "meta" }, ` ${a.handle}`) : null,
                  el("span", { className: "meta" }, ` · ${a.team_name || "Whole club"}`),
                ),
                el(
                  "span",
                  { className: "social-account-status" + (a.last_error ? " bad" : a.connected ? " good" : "") },
                  a.last_error ? `Last post failed: ${a.last_error}` : a.connected ? (a.last_post_at ? `Posts directly · last ${shortDay(a.last_post_at)}` : "Posts directly") : a.can_connect ? "Share by hand · not connected" : "Share by hand",
                ),
                el(
                  "span",
                  { className: "social-account-actions" },
                  a.url ? el("a", { className: "btn btn-sm", href: a.url, target: "_blank", rel: "noopener noreferrer" }, menuIcon("link"), "Open") : null,
                  admin ? el("button", { type: "button", className: "btn btn-sm", onClick: () => openSocialAccountModal(a) }, menuIcon("edit"), a.can_connect && !a.connected ? "Connect" : "Edit") : null,
                  admin ? el("button", { type: "button", className: "btn btn-sm btn-danger", "aria-label": `Remove ${a.name}`, onClick: () => deleteSocialAccount(a) }, menuIcon("delete")) : null,
                ),
              ),
            ),
          )
        : el("p", { className: "empty" }, admin ? "No accounts yet. Add the team's Facebook Page, Instagram, X, TikTok or LinkedIn so posts can go out from the right one." : "No accounts yet. The head coach can add the team's pages here."),
    );
  }

  function socialAccountKeys() {
    const platform = document.getElementById("social-account-platform").value;
    const spec = SOCIAL_KEYS[platform];
    const acct = social.editingAccount;
    const connected = Boolean(acct && acct.connected && acct.platform === platform);
    document.getElementById("social-account-help").textContent = spec
      ? spec.help
      : "Instagram and TikTok don't let an app like this post for you. Save the account so you can pick it on posts; the app copies the caption and reminds you which account to be signed in to.";
    fill(
      document.getElementById("social-account-keys"),
      spec
        ? spec.fields.map(([key, label, secret]) =>
            el(
              "label",
              {},
              label,
              el("input", { "data-key": key, type: secret ? "password" : "text", autocomplete: "off", spellcheck: "false", maxlength: "2000", placeholder: connected ? (secret ? "Saved. Leave blank to keep it" : acct.connected_as || "Saved. Leave blank to keep it") : "" }),
            ),
          )
        : null,
    );
    document.getElementById("social-account-disconnect-row").classList.toggle("hidden", !connected);
    document.getElementById("social-account-disconnect").checked = false;
  }

  function openSocialAccountModal(acct) {
    social.editingAccount = acct;
    socialAccountForm.reset();
    document.getElementById("social-account-title").textContent = acct ? `Edit ${acct.name}` : "Add account";
    const team = document.getElementById("social-account-team");
    fill(team, el("option", { value: "" }, "Whole club"), shell.teams.map((t) => el("option", { value: t.id }, t.name)));
    document.getElementById("social-account-platform").value = acct ? acct.platform : "facebook";
    team.value = acct ? acct.team_id || "" : "";
    document.getElementById("social-account-name").value = acct ? acct.name : "";
    document.getElementById("social-account-handle").value = acct ? acct.handle || "" : "";
    document.getElementById("social-account-url").value = acct ? acct.url || "" : "";
    const err = document.getElementById("social-account-error");
    err.classList.add("hidden");
    socialAccountKeys();
    showDialog(socialAccountModal);
    document.getElementById("social-account-name").focus();
  }

  document.getElementById("social-account-platform").addEventListener("change", socialAccountKeys);
  document.getElementById("cancel-social-account").addEventListener("click", () => hideDialog(socialAccountModal));
  socialAccountForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const creds = {};
    document.querySelectorAll("#social-account-keys input").forEach((i) => (creds[i.dataset.key] = i.value));
    const payload = {
      platform: document.getElementById("social-account-platform").value,
      team_id: document.getElementById("social-account-team").value,
      name: document.getElementById("social-account-name").value,
      handle: document.getElementById("social-account-handle").value,
      url: document.getElementById("social-account-url").value,
      creds,
      disconnect: document.getElementById("social-account-disconnect").checked,
    };
    const acct = social.editingAccount;
    try {
      const saved = acct
        ? await request(`/api/social/accounts/${encodeURIComponent(acct.id)}`, { method: "PUT", body: JSON.stringify(payload) })
        : await request("/api/social/accounts", { method: "POST", body: JSON.stringify(payload) });
      const index = social.accounts.findIndex((a) => a.id === saved.id);
      if (index >= 0) social.accounts[index] = saved;
      else social.accounts.push(saved);
      hideDialog(socialAccountModal);
      social.note = saved.connected ? `${saved.name} is connected. Posts can go straight to ${socialChannelLabel(saved.platform)}.` : `Saved ${saved.name}.`;
      renderSocial();
    } catch (error) {
      const err = document.getElementById("social-account-error");
      err.textContent = error.message;
      err.classList.remove("hidden");
    }
  });

  async function deleteSocialAccount(acct) {
    if (!window.confirm(`Remove ${acct.name}? Posts already shared stay on ${socialChannelLabel(acct.platform)}.`)) return;
    try {
      await request(`/api/social/accounts/${encodeURIComponent(acct.id)}`, { method: "DELETE" });
      social.accounts = social.accounts.filter((a) => a.id !== acct.id);
      social.posts.forEach((p) => (p.accounts = (p.accounts || []).filter((id) => id !== acct.id)));
      social.note = `Removed ${acct.name}.`;
      renderSocial();
    } catch (error) {
      showError(error.message);
    }
  }

  async function publishSocial(post, acct) {
    if (!window.confirm(`Post "${post.title}" to ${socialChannelLabel(acct.platform)} as ${acct.name} now?`)) return;
    try {
      const updated = await request(`/api/social/${encodeURIComponent(post.id)}/publish`, { method: "POST", body: JSON.stringify({ account_id: acct.id }) });
      replaceSocialPost(updated);
      acct.last_post_at = new Date().toISOString();
      acct.last_error = "";
      openSocialShare(updated, `Posted to ${socialChannelLabel(acct.platform)} as ${acct.name}.`);
    } catch (error) {
      acct.last_error = error.message;
      openSocialShare(post, error.message);
    }
    renderSocial();
  }

  function renderPostAs() {
    const box = document.getElementById("social-post-as");
    const external = socialChannelsPicked().filter((c) => c !== "app");
    if (!external.length) {
      fill(box);
      return;
    }
    fill(
      box,
      el("p", { className: "social-post-as-title" }, "Post as"),
      external.map((platform) => {
        const list = socialAccountsFor(platform);
        return el(
          "div",
          { className: "social-post-as-row" },
          el("span", { className: "social-post-as-site" }, socialChannelLabel(platform)),
          list.length
            ? el(
                "span",
                { className: "chips" },
                list.map((a) =>
                  el(
                    "button",
                    {
                      type: "button",
                      className: "chip" + (social.picked.has(a.id) ? " on" : ""),
                      "aria-pressed": String(social.picked.has(a.id)),
                      title: a.connected ? "Posts directly" : "Opens the site for you to post",
                      onClick: () => {
                        if (social.picked.has(a.id)) social.picked.delete(a.id);
                        else social.picked.add(a.id);
                        renderPostAs();
                      },
                    },
                    a.name,
                    el("span", { className: "chip-count" }, a.connected ? "Direct" : "By hand"),
                  ),
                ),
              )
            : el("span", { className: "meta" }, canAdmin() ? "No account saved. You'll share from whichever account you're signed in to. Add one under Accounts." : "No account saved. You'll share from whichever account you're signed in to."),
        );
      }),
    );
  }

  function defaultPostAccounts(teamId) {
    const picked = new Set();
    SOCIAL_CHANNELS.forEach((c) => {
      const list = socialAccountsFor(c.id);
      const team = list.filter((a) => teamId && a.team_id === teamId);
      const club = list.filter((a) => !a.team_id);
      (team.length ? team : club.length === 1 ? club : list.length === 1 ? list : []).forEach((a) => picked.add(a.id));
    });
    return picked;
  }

  function socialWhen(post) {
    const iso = post.sent_at || post.updated_at || post.created_at;
    if (!iso) return "";
    const day = new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
    return post.status === "sent" ? `Sent ${day}` : `Saved ${day}`;
  }

  function socialCard(post, content) {
    const external = post.channels.filter((c) => c !== "app");
    const inApp = post.channels.includes("app");
    const actions = [];
    if (content && inApp && post.status !== "sent") {
      actions.push(el("button", { type: "button", className: "btn btn-sm btn-primary", onClick: () => sendSocial(post) }, menuIcon("send"), "Send in app"));
    }
    if (external.length) {
      actions.push(el("button", { type: "button", className: "btn btn-sm" + (inApp && post.status !== "sent" ? "" : " btn-primary"), onClick: () => openSocialShare(post) }, shellIcon("megaphone", "ico ico-sm"), "Share"));
    }
    if (content) {
      actions.push(el("button", { type: "button", className: "btn btn-sm", onClick: () => openSocialModal(post) }, menuIcon("edit"), "Edit"));
      actions.push(el("button", { type: "button", className: "btn btn-sm btn-danger", "aria-label": `Delete ${post.title}`, onClick: () => deleteSocial(post) }, menuIcon("delete")));
    }
    return el(
      "article",
      { className: "social-card" + (post.status === "sent" ? " sent" : " draft") },
      post.has_image ? el("div", { className: "social-thumb" }, el("img", { src: socialImageUrl(post), alt: post.title, loading: "lazy" })) : null,
      el(
        "div",
        { className: "social-top" },
        el("span", { className: "social-kind-tag " + post.kind }, post.kind === "newsletter" ? "Newsletter" : "Post"),
        el("span", { className: "social-status" }, post.status === "sent" ? "Sent" : "Draft"),
        el("span", { className: "meta social-when" }, socialWhen(post)),
      ),
      el("h3", { className: "social-title" }, post.title),
      el("p", { className: "social-body" }, post.body),
      el(
        "div",
        { className: "social-chips" },
        post.channels.flatMap((c) => {
          const accts = c === "app" ? [] : postAccounts(post, c);
          if (accts.length) {
            return accts.map((a) => el("span", { className: "social-chip" + ((post.account_shares || {})[a.id] ? " done" : "") }, `${socialChannelLabel(c)} · ${a.name}`));
          }
          return [el("span", { className: "social-chip" + ((post.shares || {})[c] || (c === "app" && post.status === "sent") ? " done" : "") }, socialChannelLabel(c))];
        }),
      ),
      el(
        "p",
        { className: "meta social-meta" },
        inApp ? (post.status === "sent" && post.sent_count ? `${post.audience_label} · ${peopleCount(post.sent_count)}` : post.audience_label) : "Social sites only",
      ),
      actions.length ? el("div", { className: "social-actions" }, actions) : null,
    );
  }

  function renderSocial() {
    if (shell.view !== "social") return;
    renderSide();
    if (!social.loaded) {
      fill(pageView, pageTop("Social", []), el("p", { className: "empty" }, "Loading…"));
      loadSocial();
      return;
    }
    const content = canContent();
    const actions = content
      ? [
          el("button", { type: "button", className: "btn", onClick: () => openSocialModal(null, "newsletter") }, menuIcon("send"), "New newsletter"),
          el("button", { type: "button", className: "btn btn-primary", onClick: () => openSocialModal(null, "post") }, shellIcon("plus", "ico"), "New post"),
        ]
      : [];
    const scoped = social.posts.filter((p) => !p.team_id || teamSelected(p.team_id));
    const counts = {
      all: scoped.length,
      draft: scoped.filter((p) => p.status !== "sent").length,
      sent: scoped.filter((p) => p.status === "sent").length,
      newsletter: scoped.filter((p) => p.kind === "newsletter").length,
    };
    const shown = scoped.filter(
      (p) => social.filter === "all" || (social.filter === "newsletter" ? p.kind === "newsletter" : social.filter === "sent" ? p.status === "sent" : p.status !== "sent"),
    );
    const chips = el(
      "div",
      { className: "chips", role: "group", "aria-label": "Filter posts" },
      [
        ["all", "Everything"],
        ["draft", "Drafts"],
        ["sent", "Sent"],
        ["newsletter", "Newsletters"],
      ].map(([id, label]) =>
        el(
          "button",
          {
            type: "button",
            className: "chip" + (social.filter === id ? " on" : ""),
            "aria-pressed": String(social.filter === id),
            onClick: () => {
              social.filter = social.filter === id ? "all" : id;
              renderSocial();
            },
          },
          label,
          el("span", { className: "chip-count" }, String(counts[id])),
        ),
      ),
    );
    const note = social.note ? el("p", { className: "meta store-note", role: "status" }, social.note) : null;
    social.note = "";
    const empty = !scoped.length
      ? content
        ? "Nothing here yet. Use New post for Facebook, Instagram, TikTok and other sites, or New newsletter to send an update to players, families and staff in the app."
        : "No posts yet."
      : "Nothing matches this filter.";
    fill(
      pageView,
      pageTop("Social", actions),
      note,
      socialAccountsCard(),
      el(
        "section",
        { className: "card store-section" },
        el(
          "div",
          { className: "card-head" },
          el("div", {}, el("h2", {}, "Posts and newsletters"), el("p", { className: "meta" }, "Write once, then send it in the app and share it to your team's social accounts.")),
        ),
        el("div", { className: "filters" }, chips, teamChips(renderSocial)),
        shown.length ? el("div", { className: "social-cards" }, shown.map((p) => socialCard(p, content))) : el("p", { className: "empty" }, empty),
      ),
      el(
        "p",
        { className: "privacy-note" },
        "In-app posts land in players' Messages inbox (families who use the player's login see them too) and in staff inboxes. Connected accounts post directly; the others open in a new tab with your text ready to paste.",
      ),
    );
  }

  function socialTemplates() {
    const next = typeof nextEvent === "function" ? nextEvent() : null;
    const teamName = (shell.teams.find((t) => teamSelected(t.id)) || shell.teams[0] || {}).name || "our team";
    const eventText = next
      ? `${next.ev.title} is coming up on ${next.day.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}${next.ev.start_time ? ` at ${next.ev.start_time}` : ""}${next.ev.location ? `, ${next.ev.location}` : ""}.`
      : "Our next event is on ___ at ___.";
    return [
      { id: "recap", label: "Game recap", kind: "post", title: `Game recap: ${teamName} vs. ___`, body: `What a game! Final score: ___ to ___.\n\nStandouts: ___\n\nThanks to every family who came out to cheer. Next up: ___`, tags: "#GameDay" },
      { id: "shout", label: "Player shout-out", kind: "post", title: "Player shout-out", body: "Big shout-out to ___ for ___. Hard work pays off. Keep it up!", tags: "#ShoutOut" },
      { id: "event", label: "Upcoming event", kind: "post", title: next ? next.ev.title : "Coming up", body: `${eventText}\n\nCome out and support ${teamName}!`, tags: "" },
      { id: "fund", label: "Fundraiser", kind: "post", title: `Support ${teamName}`, body: "We're raising money for ___. Every bit helps: donate or order at the link below. Thank you!", tags: "#Fundraiser" },
      { id: "ad", label: "Tryouts / ad", kind: "post", title: "Tryouts are open", body: `${teamName} is holding tryouts for ___ on ___ at ___. All skill levels welcome. Sign up at the link below.`, tags: "#Tryouts" },
      { id: "news", label: "Monthly newsletter", kind: "newsletter", title: `${new Date().toLocaleDateString(undefined, { month: "long" })} newsletter`, body: "Highlights\n- ___\n\nComing up\n- ___\n\nReminders\n- ___\n\nThank you for all you do for the team!", tags: "" },
    ];
  }

  function socialError(message) {
    const box = document.getElementById("social-error");
    box.textContent = message || "";
    box.classList.toggle("hidden", !message);
  }

  function socialKind() {
    const picked = socialForm.querySelector('input[name="social-kind"]:checked');
    return picked ? picked.value : "post";
  }

  function socialChannelsPicked() {
    return Array.from(document.querySelectorAll("#social-channels input:checked")).map((i) => i.value);
  }

  function syncSocialForm() {
    const kind = socialKind();
    const channels = socialChannelsPicked();
    const inApp = channels.includes("app");
    document.getElementById("social-audience").classList.toggle("hidden", !inApp);
    const target = document.getElementById("social-target").value;
    document.getElementById("social-team-label").classList.toggle("hidden", target === "staff");
    const sendBtn = document.getElementById("social-save-send");
    sendBtn.textContent = inApp ? (channels.length > 1 ? "Save, send and share" : "Save and send") : "Save and share";
    sendBtn.classList.toggle("hidden", !channels.length);
    document.getElementById("social-modal-title").textContent = social.editing ? (kind === "newsletter" ? "Edit newsletter" : "Edit post") : kind === "newsletter" ? "New newsletter" : "New post";
    const caption = [document.getElementById("social-body").value, document.getElementById("social-link").value.trim(), document.getElementById("social-tags").value.trim()].filter(Boolean).join("\n\n");
    const count = document.getElementById("social-count");
    const over = channels.includes("x") && caption.length > X_LIMIT;
    count.textContent = `${caption.length} characters` + (channels.includes("x") ? ` · X allows ${X_LIMIT}` : "");
    count.classList.toggle("over", over);
    renderPostAs();
  }

  function setSocialPhoto(file, remove) {
    if (social.photo.url) URL.revokeObjectURL(social.photo.url);
    social.photo = { file, remove, url: file ? URL.createObjectURL(file) : "" };
    const post = social.editing;
    const src = file ? social.photo.url : post && post.has_image && !remove ? socialImageUrl(post) : "";
    const preview = document.getElementById("social-photo-preview");
    if (src) preview.src = src;
    else preview.removeAttribute("src");
    preview.classList.toggle("hidden", !src);
    document.getElementById("social-photo-remove").classList.toggle("hidden", !src);
    document.getElementById("social-photo-pick").textContent = src ? "Replace image" : "Choose image";
    document.getElementById("social-photo-input").value = "";
  }

  function openSocialModal(post, kind) {
    social.editing = post || null;
    socialError("");
    socialForm.reset();
    const k = post ? post.kind : kind || "post";
    socialForm.querySelector(`input[name="social-kind"][value="${k}"]`).checked = true;
    document.getElementById("social-title").value = post ? post.title : "";
    document.getElementById("social-body").value = post ? post.body : "";
    document.getElementById("social-link").value = post ? post.link || "" : "";
    document.getElementById("social-tags").value = post ? post.hashtags || "" : "";
    const channels = post ? post.channels : k === "newsletter" ? ["app"] : ["app", "facebook", "instagram"];
    fill(
      document.getElementById("social-channels"),
      SOCIAL_CHANNELS.map((c) =>
        el(
          "label",
          { className: "check-row social-channel" },
          el("input", { type: "checkbox", value: c.id, checked: channels.includes(c.id), onChange: syncSocialForm }),
          el("span", {}, c.label, c.hint ? el("span", { className: "meta" }, ` (${c.hint})`) : null),
        ),
      ),
    );
    const teamSelect = document.getElementById("social-team");
    fill(
      teamSelect,
      el("option", { value: "" }, "All teams"),
      shell.teams.map((t) => el("option", { value: t.id }, `${t.name} (${t.sport})`)),
    );
    const picked = shell.teams.filter((t) => shell.teamSel.has(t.id));
    teamSelect.value = post ? post.team_id || "" : picked.length === 1 ? picked[0].id : "";
    social.picked = post ? new Set(post.accounts || []) : defaultPostAccounts(teamSelect.value);
    document.getElementById("social-target").value = post && post.target !== "public" ? post.target : k === "newsletter" ? "everyone" : "players";
    fill(
      document.getElementById("social-templates"),
      post ? null : el("span", { className: "meta" }, "Start from:"),
      post
        ? null
        : socialTemplates().map((t) =>
            el("button", { type: "button", className: "btn btn-sm", onClick: () => applySocialTemplate(t) }, t.label),
          ),
    );
    setSocialPhoto(null, false);
    syncSocialForm();
    showDialog(socialModal);
    document.getElementById("social-title").focus();
  }

  function applySocialTemplate(t) {
    const body = document.getElementById("social-body");
    if (body.value.trim() && !window.confirm("Replace what you've written with this template?")) return;
    socialForm.querySelector(`input[name="social-kind"][value="${t.kind}"]`).checked = true;
    document.getElementById("social-title").value = t.title;
    body.value = t.body;
    document.getElementById("social-tags").value = t.tags;
    if (t.kind === "newsletter") {
      document.querySelectorAll("#social-channels input").forEach((i) => {
        i.checked = i.value === "app";
      });
      document.getElementById("social-target").value = "everyone";
    }
    syncSocialForm();
    body.focus();
  }

  ["social-body", "social-link", "social-tags"].forEach((id) => document.getElementById(id).addEventListener("input", syncSocialForm));
  document.getElementById("social-target").addEventListener("change", syncSocialForm);
  socialForm.querySelectorAll('input[name="social-kind"]').forEach((r) => r.addEventListener("change", syncSocialForm));
  document.getElementById("cancel-social").addEventListener("click", () => hideDialog(socialModal));
  document.getElementById("social-photo-pick").addEventListener("click", () => document.getElementById("social-photo-input").click());
  document.getElementById("social-photo-remove").addEventListener("click", () => setSocialPhoto(null, Boolean(social.editing && social.editing.has_image)));
  document.getElementById("social-photo-input").addEventListener("change", (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    socialError("");
    if (!STORE_PHOTO_TYPES.includes(file.type) && !(file.type === "" && /\.(jpe?g|png|webp|gif)$/i.test(file.name))) {
      e.target.value = "";
      socialError("Use a JPEG, PNG, WebP or GIF image.");
      return;
    }
    if (file.size > MAX_STORE_PHOTO) {
      e.target.value = "";
      socialError("Images can be at most 8 MB.");
      return;
    }
    setSocialPhoto(file, false);
  });

  socialForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submitter = event.submitter || document.getElementById("social-save");
    const go = Boolean(submitter.dataset.send);
    const channels = socialChannelsPicked();
    if (!channels.length) {
      socialError("Choose at least one place for it to go.");
      return;
    }
    const inApp = channels.includes("app");
    const payload = {
      kind: socialKind(),
      title: document.getElementById("social-title").value,
      body: document.getElementById("social-body").value,
      link: document.getElementById("social-link").value,
      hashtags: document.getElementById("social-tags").value,
      channels,
      target: inApp ? document.getElementById("social-target").value : "public",
      team_id: document.getElementById("social-team").value || null,
      accounts: [...social.picked].filter((id) => {
        const a = socialAccount(id);
        return a && channels.includes(a.platform);
      }),
      send: go && inApp && !(social.editing && social.editing.status === "sent"),
    };
    socialError("");
    try {
      let saved = social.editing
        ? await request(`/api/social/${encodeURIComponent(social.editing.id)}`, { method: "PUT", body: JSON.stringify(payload) })
        : await request("/api/social", { method: "POST", body: JSON.stringify(payload) });
      replaceSocialPost(saved);
      social.editing = saved;
      if (social.photo.file) saved = await uploadImageFile(`/api/social/${encodeURIComponent(saved.id)}/image`, social.photo.file);
      else if (social.photo.remove) saved = await request(`/api/social/${encodeURIComponent(saved.id)}/image`, { method: "DELETE" });
      replaceSocialPost(saved);
      hideDialog(socialModal);
      social.note = payload.send ? `Sent "${saved.title}" to ${peopleCount(saved.sent_count || 0)}.` : `Saved "${saved.title}".`;
      renderSocial();
      if (go && channels.some((c) => c !== "app")) openSocialShare(saved);
    } catch (error) {
      socialError(error.message);
    }
  });

  async function sendSocial(post) {
    if (!window.confirm(`Send "${post.title}" to ${post.audience_label}?`)) return;
    try {
      const sent = await request(`/api/social/${encodeURIComponent(post.id)}/send`, { method: "POST", body: "{}" });
      replaceSocialPost(sent);
      social.note = `Sent "${sent.title}" to ${peopleCount(sent.sent_count || 0)}.`;
      renderSocial();
    } catch (error) {
      showError(error.message);
    }
  }

  async function deleteSocial(post) {
    if (!window.confirm(`Delete "${post.title}"? Messages already sent stay in people's inboxes.`)) return;
    try {
      await request(`/api/social/${encodeURIComponent(post.id)}`, { method: "DELETE" });
      social.posts = social.posts.filter((p) => p.id !== post.id);
      social.note = `Deleted "${post.title}".`;
      renderSocial();
    } catch (error) {
      showError(error.message);
    }
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (_error) {
      return false;
    }
  }

  function socialShareTarget(channel, post) {
    const caption = socialCaption(post);
    const link = post.link || "";
    if (channel === "facebook") return { url: link ? `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(link)}` : "https://www.facebook.com/", copy: true };
    if (channel === "x") {
      const text = [post.body, post.hashtags].filter(Boolean).join("\n\n");
      const room = X_LIMIT - (link ? 24 : 0);
      const short = text.length > room ? text.slice(0, room - 1).trimEnd() + "…" : text;
      return { url: `https://twitter.com/intent/tweet?text=${encodeURIComponent(short)}${link ? `&url=${encodeURIComponent(link)}` : ""}`, copy: false };
    }
    if (channel === "linkedin") return { url: link ? `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(link)}` : "https://www.linkedin.com/feed/", copy: true };
    if (channel === "instagram") return { url: "https://www.instagram.com/", copy: true };
    if (channel === "tiktok") return { url: "https://www.tiktok.com/upload", copy: true };
    return { url: "", copy: true, caption };
  }

  async function shareSocial(post, channel, acct) {
    const target = socialShareTarget(channel, post);
    if (target.url) window.open(target.url, "_blank", "noopener,noreferrer");
    const copied = target.copy ? await copyText(socialCaption(post)) : false;
    try {
      const updated = await request(`/api/social/${encodeURIComponent(post.id)}/shared`, { method: "POST", body: JSON.stringify({ channel, account_id: acct ? acct.id : undefined }) });
      replaceSocialPost(updated);
      const who = acct ? ` Make sure you're signed in as ${acct.handle || acct.name}.` : "";
      openSocialShare(updated, (copied ? `Caption copied. Paste it into your ${socialChannelLabel(channel)} post${post.has_image && channel !== "x" ? " and add the image you downloaded" : ""}.` : "") + who);
      renderSocial();
    } catch (error) {
      showError(error.message);
    }
  }

  function openSocialShare(post, status) {
    const caption = socialCaption(post);
    const external = post.channels.filter((c) => c !== "app");
    const shares = post.shares || {};
    const xOver = external.includes("x") && caption.length > X_LIMIT;
    const statusEl = el("p", { className: "meta social-share-status", role: "status" }, status || "");
    fill(
      document.getElementById("social-share-body"),
      el(
        "div",
        { className: "social-preview" },
        post.has_image ? el("img", { src: socialImageUrl(post), alt: post.title }) : null,
        el("strong", {}, post.title),
        el("pre", { className: "social-caption" }, caption),
      ),
      el(
        "div",
        { className: "row social-share-tools" },
        el(
          "button",
          {
            type: "button",
            className: "btn btn-sm",
            onClick: async () => {
              statusEl.textContent = (await copyText(caption)) ? "Caption copied." : "Couldn't copy. Select the text above and copy it.";
            },
          },
          menuIcon("copy"),
          "Copy caption",
        ),
        post.has_image ? el("a", { className: "btn btn-sm", href: socialImageUrl(post, true), download: post.image_name || "image" }, menuIcon("download"), "Download image") : null,
      ),
      xOver ? el("p", { className: "meta over" }, `This is ${caption.length} characters. X allows ${X_LIMIT}, so the X post will be shortened.`) : null,
      statusEl,
      external.length
        ? el(
            "div",
            { className: "social-share-list" },
            external.flatMap((c) => {
              const accts = postAccounts(post, c);
              if (!accts.length) {
                return [
                  el(
                    "div",
                    { className: "social-share-row" },
                    el("span", { className: "social-share-name" }, socialChannelLabel(c)),
                    el("span", { className: "meta" }, shares[c] ? `Shared ${shortDay(shares[c])}` : c === "instagram" || c === "tiktok" ? "Copies the caption; upload the image in the app" : "Shares from whichever account you're signed in to"),
                    el("button", { type: "button", className: "btn btn-sm" + (shares[c] ? "" : " btn-primary"), onClick: () => shareSocial(post, c) }, shares[c] ? "Share again" : `Open ${socialChannelLabel(c)}`),
                  ),
                ];
              }
              return accts.map((a) => {
                const done = (post.account_shares || {})[a.id];
                const stateText = done
                  ? `${done.mode === "direct" ? "Posted" : "Shared"} ${shortDay(done.at)}`
                  : a.connected
                    ? a.last_error
                      ? `Last try failed: ${a.last_error}`
                      : c === "facebook" && post.has_image
                        ? "Posts directly with the image"
                        : c === "facebook"
                          ? "Posts directly"
                          : "Posts the text and link directly"
                    : `Sign in as ${a.handle || a.name}, then paste`;
                return el(
                  "div",
                  { className: "social-share-row" },
                  el("span", { className: "social-share-name" }, socialChannelLabel(c), el("span", { className: "meta" }, ` · ${a.name}`)),
                  el("span", { className: "meta" + (a.last_error && !done ? " over" : "") }, stateText),
                  el(
                    "span",
                    { className: "social-share-buttons" },
                    done && done.url ? el("a", { className: "btn btn-sm", href: done.url, target: "_blank", rel: "noopener noreferrer" }, "View post") : null,
                    a.connected
                      ? el("button", { type: "button", className: "btn btn-sm" + (done ? "" : " btn-primary"), onClick: () => publishSocial(post, a) }, menuIcon("send"), done ? "Post again" : "Post now")
                      : el("button", { type: "button", className: "btn btn-sm" + (done ? "" : " btn-primary"), onClick: () => shareSocial(post, c, a) }, done ? "Share again" : `Open ${socialChannelLabel(c)}`),
                  ),
                );
              });
            }),
          )
        : el("p", { className: "meta" }, "This one only goes out in the app."),
      el("p", { className: "meta" }, social.accounts.some((a) => a.connected) ? "Connected accounts post straight from here. The others open in a new tab with your text ready to paste." : "Each site opens in a new tab with your text ready to paste. The head coach can connect a Facebook Page, X or LinkedIn account under Accounts to post straight from here."),
    );
    document.getElementById("social-share-title").textContent = post.kind === "newsletter" ? "Share this newsletter" : "Share this post";
    if (!socialShareModal.open) showDialog(socialShareModal);
  }

  document.getElementById("close-social-share").addEventListener("click", () => hideDialog(socialShareModal));
  // ----- Family contacts -----
  const OUTSIDE_CATEGORIES = ["League official", "Umpire", "Field / venue", "Opposing coach", "Tournament director", "Trainer / medical", "Vendor / sponsor", "Other"];
  const CONTACT_RELATIONSHIPS = ["Mom", "Dad", "Stepmom", "Stepdad", "Guardian", "Grandparent", "Aunt", "Uncle", "Sibling", "Other"];
  const PREFERRED_LABELS = { call: "Prefers a call", text: "Prefers a text", email: "Prefers email" };
  const fam = { contacts: [], mine: [], loaded: false, loading: null, search: "", missing: false, note: "", tab: "all", category: "", editing: null, mode: "staff", playerId: null, familyFor: null };
  const contactModal = document.getElementById("contact-modal");
  const contactForm = document.getElementById("contact-form");
  const familyModal = document.getElementById("family-modal");
  fill(
    document.getElementById("contact-relationships"),
    CONTACT_RELATIONSHIPS.map((r) => el("option", { value: r })),
  );
  fill(
    document.getElementById("contact-category"),
    OUTSIDE_CATEGORIES.map((c) => el("option", { value: c }, c)),
  );

  function loadFamily(force) {
    if (!state.role) return Promise.resolve();
    if (fam.loaded && !force) return Promise.resolve();
    if (fam.loading) return fam.loading;
    const url = isPlayerView() ? "/api/family" : "/api/contacts";
    if (!url) return Promise.resolve();
    fam.loading = request(url)
      .then((data) => {
        if (isPlayerView()) fam.mine = data.contacts || [];
        else fam.contacts = data.contacts || [];
      })
      .catch(() => {})
      .finally(() => {
        fam.loading = null;
        fam.loaded = true;
      });
    return fam.loading;
  }

  function phoneDigits(phone) {
    return String(phone || "").split(/\s*(?:ext\.?|x)\s*/i)[0].replace(/[^\d+]/g, "");
  }

  function playerById(id) {
    return (state.players || []).find((p) => p.id === id) || null;
  }

  function contactsForPlayer(pid) {
    return fam.contacts
      .filter((c) => c.kind !== "outside" && (c.player_ids || []).includes(pid))
      .sort((a, b) => Number(b.primary) - Number(a.primary) || Number(b.emergency) - Number(a.emergency) || a.name.localeCompare(b.name));
  }

  function contactCard(c, opts) {
    const tags = [];
    if (c.primary) tags.push(el("span", { className: "contact-tag primary" }, "Primary"));
    if (c.emergency) tags.push(el("span", { className: "contact-tag emergency" }, "Emergency"));
    if (c.pickup) tags.push(el("span", { className: "contact-tag" }, "Pickup OK"));
    if (c.has_login && !isPlayerView()) tags.push(el("span", { className: "contact-tag" }, "Has login"));
    if (c.notify_email || c.notify_text) tags.push(el("span", { className: "contact-tag" }, `Gets ${[c.notify_email ? "email" : "", c.notify_text ? "texts" : ""].filter(Boolean).join(" + ")}`));
    const digits = phoneDigits(c.phone);
    const actions = [];
    if (digits) {
      actions.push(el("a", { className: "contact-link", href: `tel:${digits}`, "aria-label": `Call ${c.name}` }, shellIcon("phone", "ico ico-sm"), c.phone));
      actions.push(el("a", { className: "contact-link", href: `sms:${digits}`, "aria-label": `Text ${c.name}` }, shellIcon("chat", "ico ico-sm"), "Text"));
    }
    if (c.email) actions.push(el("a", { className: "contact-link", href: `mailto:${c.email}`, "aria-label": `Email ${c.name}` }, shellIcon("mail", "ico ico-sm"), c.email));
    const others = opts.showPlayers
      ? (c.player_ids || []).filter((id) => id !== opts.playerId).map((id) => (playerById(id) || {}).name).filter(Boolean)
      : [];
    return el(
      "div",
      { className: "contact-card" },
      el(
        "div",
        { className: "contact-head" },
        el("strong", { className: "contact-name" }, c.name),
        c.relationship ? el("span", { className: "meta" }, c.relationship) : null,
        tags,
        opts.onEdit
          ? el("button", { type: "button", className: "btn btn-sm contact-edit", "aria-label": `Edit ${c.name}`, onClick: () => opts.onEdit(c) }, menuIcon("edit"), "Edit")
          : null,
      ),
      actions.length ? el("div", { className: "contact-actions" }, actions) : el("p", { className: "meta" }, "No phone or email yet."),
      c.preferred || others.length || c.notes
        ? el(
            "p",
            { className: "meta contact-extra" },
            [PREFERRED_LABELS[c.preferred], others.length ? `Also for ${others.join(", ")}` : "", c.notes].filter(Boolean).join(" · "),
          )
        : null,
      opts.showFamilyEdit && c.family_updated_at
        ? el("p", { className: "meta contact-family-edit" }, `Updated by the family ${new Date(c.family_updated_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}`)
        : null,
    );
  }

  function familyPlayersInView() {
    const q = fam.search.trim().toLowerCase();
    return (state.players || [])
      .filter((p) => teamSelected(p.team_id))
      .filter((p) => {
        const contacts = contactsForPlayer(p.id);
        if (fam.missing && contacts.length) return false;
        if (!q) return true;
        const hay = [p.name, p.number, ...contacts.flatMap((c) => [c.name, c.phone, c.email, c.relationship])].join(" ").toLowerCase();
        return hay.includes(q);
      })
      .sort((a, b) => a.name.localeCompare(b.name));
  }

  function renderFamily() {
    if (shell.view !== "family" && shell.view !== "contacts") return;
    renderSide();
    const title = isPlayerView() ? "My family" : "Contacts";
    if (!fam.loaded) {
      fill(pageView, pageTop(title, []), el("p", { className: "empty" }, "Loading…"));
      loadFamily().then(renderFamily);
      return;
    }
    if (isPlayerView()) {
      renderMyFamily();
      return;
    }
    if (fam.tab === "families" && !canFamilyView()) fam.tab = "all";
    const tabs = [
      ["all", "Everyone"],
      canFamilyView() ? ["families", "Families"] : null,
      ["staff", "Coaches & staff"],
      ["outside", "Outside contacts"],
    ].filter(Boolean);
    const tabBar = el(
      "div",
      { className: "contact-tabs", role: "tablist", "aria-label": "Contact groups" },
      tabs.map(([id, label]) =>
        el(
          "button",
          {
            type: "button",
            role: "tab",
            className: "contact-tab" + (fam.tab === id ? " on" : ""),
            "aria-selected": String(fam.tab === id),
            onClick: () => {
              fam.tab = id;
              renderFamily();
            },
          },
          label,
        ),
      ),
    );
    const search = el("input", {
      type: "search",
      className: "family-search",
      placeholder: fam.tab === "families" ? "Search players, names, phones or emails" : "Search names, roles, phones or emails",
      "aria-label": "Search contacts",
      value: fam.search,
      onInput: (e) => {
        fam.search = e.target.value;
        const pos = e.target.selectionStart;
        renderFamily();
        const next = pageView.querySelector(".family-search");
        if (next) {
          next.focus();
          next.setSelectionRange(pos, pos);
        }
      },
    });
    const note = fam.note ? el("p", { className: "meta store-note", role: "status" }, fam.note) : null;
    fam.note = "";
    const body = fam.tab === "families" ? familiesTab(search) : directoryTab(search);
    fill(
      pageView,
      pageTop(title, body.actions),
      note,
      tabBar,
      el("section", { className: "card store-section contact-panel" }, body.nodes),
      el(
        "p",
        { className: "privacy-note" },
        canFamilyView()
          ? "Family contacts are visible only to coaches and staff above Read-only. Families can add and fix their own from My family on the player's login."
          : "Family contacts aren't shown at your access level.",
      ),
    );
  }

  function addContactButtons() {
    const out = [];
    if (canFamilyEdit()) out.push(el("button", { type: "button", className: "btn btn-primary", onClick: () => openContactModal(null, { mode: "staff" }) }, shellIcon("plus", "ico"), "Family contact"));
    if (canContent()) out.push(el("button", { type: "button", className: canFamilyEdit() ? "btn" : "btn btn-primary", onClick: () => openContactModal(null, { mode: "outside" }) }, shellIcon("plus", "ico"), "Outside contact"));
    return out;
  }

  function familiesTab(search) {
    const edit = canFamilyEdit();
    const players = familyPlayersInView();
    const scoped = (state.players || []).filter((p) => teamSelected(p.team_id));
    const covered = scoped.filter((p) => contactsForPlayer(p.id).length).length;
    const actions = [
      el("button", { type: "button", className: "btn", onClick: () => copyEmails(familyEmails(players)) }, shellIcon("copy", "ico"), "Copy emails"),
      el("button", { type: "button", className: "btn", onClick: () => printEmergencySheet(players) }, shellIcon("printer", "ico"), "Emergency sheet"),
      ...addContactButtons(),
    ];
    const missingChip = el(
      "button",
      {
        type: "button",
        className: "chip" + (fam.missing ? " on" : ""),
        "aria-pressed": String(fam.missing),
        onClick: () => {
          fam.missing = !fam.missing;
          renderFamily();
        },
      },
      "Missing contacts",
      el("span", { className: "chip-count" }, String(scoped.length - covered)),
    );
    const byTeam = new Map();
    players.forEach((p) => {
      if (!byTeam.has(p.team_id)) byTeam.set(p.team_id, []);
      byTeam.get(p.team_id).push(p);
    });
    const sections = shell.teams
      .filter((t) => byTeam.has(t.id))
      .map((t) =>
        el(
          "section",
          { className: "family-team" },
          el("h3", { className: "family-team-name" }, t.name, el("span", { className: "meta" }, ` ${t.sport} · ${plural(byTeam.get(t.id).length, "player")}`)),
          familyTeamTable(byTeam.get(t.id), edit),
        ),
      );
    return {
      actions,
      nodes: [
        el(
          "div",
          { className: "card-head" },
          el(
            "div",
            {},
            el("h2", {}, "Parents and guardians"),
            el("p", { className: "meta" }, `${covered} of ${plural(scoped.length, "player")} have a family contact. Tap a number to call or text.`),
          ),
        ),
        el("div", { className: "filters" }, el("div", { className: "chips" }, missingChip), teamChips(renderFamily), search),
        sections.length ? el("div", {}, sections) : el("p", { className: "empty" }, scoped.length ? "No players match." : "No players yet."),
      ],
    };
  }

  function staffReach(member) {
    const text = String(member.contact || "");
    const email = (text.match(/[^\s@,;]+@[^\s@,;]+\.[^\s@,;]+/) || [""])[0];
    const rest = email ? text.replace(email, "") : text;
    const phone = rest.replace(/\D/g, "").length >= 7 ? rest.replace(/[,;]/g, " ").trim() : "";
    return { phone, email };
  }

  function teamNames(ids) {
    if (!ids || !ids.length) return "All teams";
    return ids.map((id) => (teamById(id) || {}).name).filter(Boolean).join(", ") || "All teams";
  }

  function directoryEntries() {
    const out = [];
    if (canFamilyView()) {
      fam.contacts
        .filter((c) => c.kind !== "outside")
        .forEach((c) => {
          const kids = (c.player_ids || []).map(playerById).filter(Boolean);
          out.push({
            key: c.id,
            group: "families",
            type: "Family",
            name: c.name,
            role: `${c.relationship || "Contact"} of ${kids.map((k) => k.name).join(", ")}`,
            org: "",
            teamIds: [...new Set(kids.map((k) => k.team_id))],
            phone: c.phone,
            email: c.email,
            notes: c.notes,
            contact: c,
            edit: canFamilyEdit() ? () => openContactModal(c, { mode: "staff" }) : null,
          });
        });
    }
    (state.staff || []).forEach((m) => {
      const reach = staffReach(m);
      out.push({
        key: m.id,
        group: "staff",
        type: "Staff",
        name: m.name,
        role: m.role || "Staff",
        org: "",
        teamIds: Array.isArray(m.team_ids) ? m.team_ids : [],
        phone: reach.phone,
        email: reach.email,
        notes: "",
        edit: null,
      });
    });
    fam.contacts
      .filter((c) => c.kind === "outside")
      .forEach((c) => {
        out.push({
          key: c.id,
          group: "outside",
          type: c.category || "Other",
          name: c.name,
          role: c.category || "Other",
          org: c.organization || "",
          teamIds: c.team_ids || [],
          phone: c.phone,
          email: c.email,
          notes: c.notes,
          contact: c,
          edit: canContent() ? () => openContactModal(c, { mode: "outside" }) : null,
        });
      });
    const q = fam.search.trim().toLowerCase();
    return out
      .filter((e) => fam.tab === "all" || e.group === fam.tab)
      .filter((e) => !e.teamIds.length || e.teamIds.some((id) => teamSelected(id)))
      .filter((e) => (fam.category ? e.group === "outside" && e.type === fam.category : true))
      .filter((e) => !q || [e.name, e.role, e.org, e.phone, e.email, e.notes].join(" ").toLowerCase().includes(q))
      .sort((a, b) => a.name.localeCompare(b.name));
  }

  function directoryTab(search) {
    const entries = directoryEntries();
    const actions = [
      el("button", { type: "button", className: "btn", onClick: () => copyEmails(entries.map((e) => e.email).filter(Boolean)) }, shellIcon("copy", "ico"), "Copy emails"),
      el("button", { type: "button", className: "btn", onClick: () => exportVcards(entries) }, shellIcon("download", "ico"), "Save to phone"),
      ...addContactButtons(),
    ];
    const categories = fam.tab === "outside" ? [...new Set(fam.contacts.filter((c) => c.kind === "outside").map((c) => c.category || "Other"))].sort() : [];
    if (fam.category && !categories.includes(fam.category)) fam.category = "";
    const catChips = categories.length > 1
      ? el(
          "div",
          { className: "chips", role: "group", "aria-label": "Categories" },
          categories.map((c) =>
            el(
              "button",
              {
                type: "button",
                className: "chip" + (fam.category === c ? " on" : ""),
                "aria-pressed": String(fam.category === c),
                onClick: () => {
                  fam.category = fam.category === c ? "" : c;
                  renderFamily();
                },
              },
              c,
            ),
          ),
        )
      : null;
    const headings = {
      all: ["Everyone", "Families, coaches and staff, and outside contacts in one list."],
      staff: ["Coaches & staff", "From Team & Staff. Change these there."],
      outside: ["Outside contacts", "League officials, umpires, fields, opposing coaches and anyone else the team deals with."],
    };
    const [h, sub] = headings[fam.tab] || headings.all;
    const typeClass = (e) => "contact-type " + e.group;
    const rows = entries.map((e) => {
      const digits = phoneDigits(e.phone);
      return el(
        "tr",
        {},
        el(
          "td",
          { className: "dir-name" },
          el("strong", {}, e.name),
          el("span", { className: typeClass(e) }, e.group === "outside" ? "Outside" : e.type),
        ),
        el("td", {}, e.role, e.org ? el("div", { className: "meta" }, e.org) : null),
        el("td", { className: "meta" }, teamNames(e.teamIds)),
        el(
          "td",
          {},
          digits
            ? el(
                "div",
                { className: "contact-actions" },
                el("a", { className: "contact-link", href: `tel:${digits}`, "aria-label": `Call ${e.name}` }, shellIcon("phone", "ico ico-sm"), e.phone),
                el("a", { className: "contact-link", href: `sms:${digits}`, "aria-label": `Text ${e.name}` }, shellIcon("chat", "ico ico-sm"), "Text"),
              )
            : el("span", { className: "meta" }, "—"),
        ),
        el("td", {}, e.email ? el("a", { className: "contact-link", href: `mailto:${e.email}` }, shellIcon("mail", "ico ico-sm"), e.email) : el("span", { className: "meta" }, "—")),
        el("td", { className: "dir-actions" }, e.edit ? el("button", { type: "button", className: "btn btn-sm", "aria-label": `Edit ${e.name}`, onClick: e.edit }, menuIcon("edit"), "Edit") : null),
      );
    });
    return {
      actions,
      nodes: [
        el("div", { className: "card-head" }, el("div", {}, el("h2", {}, h), el("p", { className: "meta" }, `${sub} ${plural(entries.length, "contact")} shown.`))),
        el("div", { className: "filters" }, catChips, teamChips(renderFamily), search),
        entries.length
          ? el(
              "div",
              { className: "table-wrap" },
              el(
                "table",
                { className: "dir-table" },
                el("thead", {}, el("tr", {}, el("th", {}, "Name"), el("th", {}, "Role"), el("th", {}, "Teams"), el("th", {}, "Phone"), el("th", {}, "Email"), el("th", {}, el("span", { className: "sr-only" }, "Actions")))),
                el("tbody", {}, rows),
              ),
            )
          : el("p", { className: "empty" }, fam.search || fam.category ? "No contacts match." : fam.tab === "outside" ? "No outside contacts yet. Add league officials, umpires, fields and other people the team works with." : "No contacts yet."),
      ],
    };
  }

  function vcardEscape(text) {
    return String(text || "").replace(/\\/g, "\\\\").replace(/\n/g, "\\n").replace(/([,;])/g, "\\$1");
  }

  function exportVcards(entries) {
    const cards = entries
      .filter((e) => e.phone || e.email)
      .map((e) =>
        [
          "BEGIN:VCARD",
          "VERSION:3.0",
          `FN:${vcardEscape(e.name)}`,
          `N:${vcardEscape(e.name.split(" ").slice(1).join(" "))};${vcardEscape(e.name.split(" ")[0])};;;`,
          e.org ? `ORG:${vcardEscape(e.org)}` : "",
          e.role ? `TITLE:${vcardEscape(e.role)}` : "",
          e.phone ? `TEL;TYPE=CELL:${vcardEscape(e.phone)}` : "",
          e.email ? `EMAIL;TYPE=INTERNET:${vcardEscape(e.email)}` : "",
          e.notes ? `NOTE:${vcardEscape(e.notes)}` : "",
          "END:VCARD",
        ]
          .filter(Boolean)
          .join("\r\n"),
      );
    if (!cards.length) {
      fam.note = "None of these contacts has a phone or email to save.";
      renderFamily();
      return;
    }
    const url = URL.createObjectURL(new Blob([cards.join("\r\n") + "\r\n"], { type: "text/vcard" }));
    const a = el("a", { href: url, download: "team-contacts.vcf" });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    fam.note = `Saved ${plural(cards.length, "contact")} to team-contacts.vcf. Open it on your phone to add them to your contacts.`;
    renderFamily();
  }

  function familyEmails(players) {
    const ids = new Set(players.map((p) => p.id));
    return fam.contacts.filter((c) => c.email && (c.player_ids || []).some((id) => ids.has(id))).map((c) => c.email);
  }

  function familyContactTags(c) {
    const tags = [];
    if (c.primary) tags.push(el("span", { className: "contact-tag primary" }, "Primary"));
    if (c.emergency) tags.push(el("span", { className: "contact-tag emergency" }, "Emergency"));
    if (c.pickup) tags.push(el("span", { className: "contact-tag" }, "Pickup OK"));
    if (c.has_login) tags.push(el("span", { className: "contact-tag" }, "Has login"));
    if (c.notify_email || c.notify_text) tags.push(el("span", { className: "contact-tag" }, `Gets ${[c.notify_email ? "email" : "", c.notify_text ? "texts" : ""].filter(Boolean).join(" + ")}`));
    return tags;
  }

  // One row per contact; the player's number and name show on their first row only.
  function familyTeamTable(players, edit) {
    const none = el("span", { className: "meta" }, "—");
    const rows = players.flatMap((p) => {
      const contacts = contactsForPlayer(p.id);
      const playerCells = (first) => [
        el("td", { className: "family-num-cell" }, first ? el("span", { className: "family-num" }, jersey(p) || "—") : null),
        el(
          "td",
          { className: "family-player-cell" },
          first ? el("button", { type: "button", className: "link-btn family-player", onClick: () => openFamilyModal(p.id) }, p.name) : null,
        ),
      ];
      const addBtn = edit
        ? el("button", { type: "button", className: "btn btn-sm", "aria-label": `Add a contact for ${p.name}`, title: "Add contact", onClick: () => openContactModal(null, { mode: "staff", playerIds: [p.id] }) }, shellIcon("plus", "ico ico-sm"), "Add")
        : null;
      if (!contacts.length) {
        return [el(
          "tr",
          { className: "family-row missing" },
          ...playerCells(true),
          el("td", { colSpan: 4, className: "family-none" }, "No family contact yet."),
          el("td", { className: "dir-actions" }, addBtn),
        )];
      }
      return contacts.map((c, i) => {
        const digits = phoneDigits(c.phone);
        const others = (c.player_ids || []).filter((id) => id !== p.id).map((id) => (playerById(id) || {}).name).filter(Boolean);
        const extra = [PREFERRED_LABELS[c.preferred], others.length ? `Also for ${others.join(", ")}` : "", c.notes].filter(Boolean).join(" · ");
        const updated = c.family_updated_at ? `Updated by the family ${new Date(c.family_updated_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}` : "";
        return el(
          "tr",
          { className: "family-row" + (i ? " family-more" : "") },
          ...playerCells(i === 0),
          el(
            "td",
            { className: "family-contact" },
            el("div", { className: "family-contact-name" }, el("strong", {}, c.name), c.relationship ? el("span", { className: "meta" }, c.relationship) : null),
            el("div", { className: "family-tags" }, familyContactTags(c)),
          ),
          el(
            "td",
            {},
            digits
              ? el(
                  "div",
                  { className: "contact-actions" },
                  el("a", { className: "contact-link", href: `tel:${digits}`, "aria-label": `Call ${c.name}` }, shellIcon("phone", "ico ico-sm"), c.phone),
                  el("a", { className: "contact-link", href: `sms:${digits}`, "aria-label": `Text ${c.name}` }, shellIcon("chat", "ico ico-sm"), "Text"),
                )
              : none.cloneNode(true),
          ),
          el("td", {}, c.email ? el("a", { className: "contact-link", href: `mailto:${c.email}`, "aria-label": `Email ${c.name}` }, shellIcon("mail", "ico ico-sm"), c.email) : none.cloneNode(true)),
          el("td", { className: "meta family-notes" }, extra || updated ? [extra, updated ? el("div", { className: "contact-family-edit" }, updated) : null] : "—"),
          el(
            "td",
            { className: "dir-actions" },
            edit ? el("button", { type: "button", className: "btn btn-sm", "aria-label": `Edit ${c.name}`, onClick: () => openContactModal(c, { mode: "staff" }) }, menuIcon("edit"), "Edit") : null,
            i === 0 ? addBtn : null,
          ),
        );
      });
    });
    return el(
      "div",
      { className: "table-wrap" },
      el(
        "table",
        { className: "dir-table family-table" },
        el(
          "thead",
          {},
          el(
            "tr",
            {},
            el("th", {}, "#"),
            el("th", {}, "Player"),
            el("th", {}, "Contact"),
            el("th", {}, "Phone"),
            el("th", {}, "Email"),
            el("th", {}, "Notes"),
            el("th", {}, el("span", { className: "sr-only" }, "Actions")),
          ),
        ),
        el("tbody", {}, rows),
      ),
    );
  }

  async function copyEmails(list) {
    const emails = [...new Set(list)];
    if (!emails.length) {
      fam.note = "No email addresses here yet.";
      renderFamily();
      return;
    }
    let copied = false;
    try {
      await navigator.clipboard.writeText(emails.join(", "));
      copied = true;
    } catch (_error) {
      copied = false;
    }
    fam.note = copied
      ? `Copied ${plural(emails.length, "email")}. Paste them into the Bcc line so people don't see each other's addresses.`
      : `Couldn't copy. Here they are: ${emails.join(", ")}`;
    renderFamily();
  }

  function printEmergencySheet(players) {
    const root = document.getElementById("print-root");
    const byTeam = new Map();
    players.forEach((p) => {
      if (!byTeam.has(p.team_id)) byTeam.set(p.team_id, []);
      byTeam.get(p.team_id).push(p);
    });
    const contactLine = (c) =>
      el(
        "div",
        { className: "sheet-contact" },
        el("strong", {}, c.name),
        c.relationship ? ` (${c.relationship})` : "",
        c.phone ? ` · ${c.phone}` : "",
        [c.emergency ? "Emergency" : "", c.primary ? "Primary" : "", c.pickup ? "Pickup OK" : ""].filter(Boolean).length
          ? el("span", { className: "sheet-flags" }, ` ${[c.emergency ? "Emergency" : "", c.primary ? "Primary" : "", c.pickup ? "Pickup OK" : ""].filter(Boolean).join(", ")}`)
          : "",
      );
    fill(
      root,
      shell.teams
        .filter((t) => byTeam.has(t.id))
        .map((t) =>
          el(
            "section",
            { className: "sheet-team" },
            el("h1", {}, `${t.name} · Emergency contacts`),
            el("p", { className: "sheet-meta" }, `${t.sport} · Printed ${new Date().toLocaleDateString(undefined, { month: "long", day: "numeric", year: "numeric" })} · Private family information. Keep it with the team and shred it after the event.`),
            el(
              "table",
              {},
              el("thead", {}, el("tr", {}, el("th", {}, "#"), el("th", {}, "Player"), el("th", {}, "Contacts"))),
              el(
                "tbody",
                {},
                byTeam.get(t.id).map((p) => {
                  const contacts = contactsForPlayer(p.id);
                  return el(
                    "tr",
                    {},
                    el("td", {}, jersey(p) || ""),
                    el("td", {}, p.name),
                    el("td", {}, contacts.length ? contacts.map(contactLine) : el("em", {}, "No contact on file")),
                  );
                }),
              ),
            ),
          ),
        ),
    );
    if (!root.childNodes.length) {
      fam.note = "No players to print.";
      renderFamily();
      return;
    }
    document.body.classList.add("printing-sheet");
    const done = () => {
      document.body.classList.remove("printing-sheet");
      fill(root);
      window.removeEventListener("afterprint", done);
    };
    window.addEventListener("afterprint", done);
    window.print();
  }

  function renderMyFamily() {
    const me = state.player || {};
    const mine = fam.mine;
    const note = fam.note ? el("p", { className: "meta store-note", role: "status" }, fam.note) : null;
    fam.note = "";
    fill(
      pageView,
      pageTop("My family", [
        el("button", { type: "button", className: "btn btn-primary", onClick: () => openContactModal(null, { mode: "family" }) }, shellIcon("plus", "ico"), "Add a contact"),
      ]),
      note,
      el(
        "section",
        { className: "card store-section" },
        el(
          "div",
          { className: "card-head" },
          el(
            "div",
            {},
            el("h2", {}, `Who coaches should contact about ${me.name || "your player"}`),
            el("p", { className: "meta" }, "Add parents, guardians and anyone else who can be reached in an emergency or pick up after practice."),
          ),
        ),
        mine.length
          ? el("div", { className: "family-mine" }, mine.map((c) => contactCard(c, { onEdit: (x) => openContactModal(x, { mode: "family" }) })))
          : el("p", { className: "empty" }, "No contacts yet. Add at least one parent or guardian with a phone number."),
      ),
      el("p", { className: "privacy-note" }, "Your coaches and team staff can see these contacts. Other families and players can't."),
    );
  }

  function openFamilyModal(pid) {
    fam.familyFor = pid;
    const draw = () => {
      if (!familyModal.open || fam.familyFor !== pid) return;
      const p = playerById(pid) || (state.detail && state.detail.id === pid ? state.detail : { id: pid, name: "Player" });
      const edit = canFamilyEdit();
      const contacts = contactsForPlayer(pid);
      document.getElementById("family-modal-title").textContent = `${p.name}'s family`;
      const others = fam.contacts.filter((c) => c.kind !== "outside" && !(c.player_ids || []).includes(pid));
      const linkSelect = el(
        "select",
        { "aria-label": "Existing contact" },
        el("option", { value: "" }, "Link someone already listed…"),
        others.map((c) =>
          el("option", { value: c.id }, `${c.name}${c.relationship ? ` (${c.relationship})` : ""}, ${(c.player_ids || []).map((id) => (playerById(id) || {}).name).filter(Boolean).join(", ")}`),
        ),
      );
      fill(
        document.getElementById("family-modal-body"),
        fam.loaded
          ? contacts.length
            ? el("div", { className: "family-mine" }, contacts.map((c) => contactCard(c, { showPlayers: true, playerId: pid, showFamilyEdit: true, onEdit: edit ? (x) => openContactModal(x, { mode: "staff", after: draw }) : null })))
            : el("p", { className: "empty" }, "No family contacts yet.")
          : el("p", { className: "empty" }, "Loading…"),
        edit
          ? el(
              "div",
              { className: "row family-modal-actions" },
              el("button", { type: "button", className: "btn btn-primary", onClick: () => openContactModal(null, { mode: "staff", playerIds: [pid], after: draw }) }, shellIcon("plus", "ico"), "Add contact"),
              others.length ? linkSelect : null,
              others.length
                ? el(
                    "button",
                    {
                      type: "button",
                      className: "btn",
                      onClick: async () => {
                        const c = fam.contacts.find((x) => x.id === linkSelect.value);
                        if (!c) return;
                        try {
                          const saved = await request(`/api/contacts/${encodeURIComponent(c.id)}`, {
                            method: "PUT",
                            body: JSON.stringify({ ...c, player_ids: [...(c.player_ids || []), pid] }),
                          });
                          replaceContact(saved);
                          draw();
                          if (shell.view === "contacts") renderFamily();
                        } catch (error) {
                          showError(error.message);
                        }
                      },
                    },
                    "Link",
                  )
                : null,
            )
          : null,
      );
    };
    showDialog(familyModal);
    draw();
    loadFamily().then(draw);
  }

  document.getElementById("close-family").addEventListener("click", () => hideDialog(familyModal));

  function replaceContact(c) {
    const i = fam.contacts.findIndex((x) => x.id === c.id);
    if (i >= 0) fam.contacts[i] = c;
    else fam.contacts.push(c);
  }

  function contactError(message) {
    const box = document.getElementById("contact-error");
    box.textContent = message || "";
    box.classList.toggle("hidden", !message);
  }

  function drawContactPlayers() {
    const box = document.getElementById("contact-players");
    const q = document.getElementById("contact-player-search").value.trim().toLowerCase();
    const picked = fam.pickedPlayers;
    const list = (state.players || [])
      .filter((p) => picked.has(p.id) || !q || `${p.name} ${p.number ?? ""}`.toLowerCase().includes(q))
      .sort((a, b) => Number(picked.has(b.id)) - Number(picked.has(a.id)) || a.name.localeCompare(b.name));
    fill(
      box,
      list.map((p) =>
        el(
          "label",
          { className: "check-row" },
          el("input", {
            type: "checkbox",
            checked: picked.has(p.id),
            onChange: (e) => {
              if (e.target.checked) picked.add(p.id);
              else picked.delete(p.id);
            },
          }),
          el("span", {}, `${jersey(p) ? `${jersey(p)} ` : ""}${p.name}`, el("span", { className: "meta" }, ` ${(teamById(p.team_id) || {}).name || ""}`)),
        ),
      ),
      list.length ? null : el("p", { className: "meta" }, "No players match."),
    );
  }

  document.getElementById("contact-player-search").addEventListener("input", drawContactPlayers);

  function openContactModal(contact, opts) {
    fam.editing = contact || null;
    fam.mode = opts.mode;
    fam.after = opts.after || null;
    contactForm.reset();
    contactError("");
    const family = opts.mode === "family";
    const outside = opts.mode === "outside";
    contactForm.classList.toggle("is-outside", outside);
    document.getElementById("contact-modal-title").textContent = outside
      ? contact ? "Edit outside contact" : "Add outside contact"
      : contact ? "Edit contact" : family ? "Add contact" : "Add family contact";
    document.getElementById("contact-organization").value = contact ? contact.organization || "" : "";
    document.getElementById("contact-category").value = contact && contact.category ? contact.category : "League official";
    const teamPick = new Set(contact ? contact.team_ids || [] : []);
    fill(
      document.getElementById("contact-teams"),
      shell.teams.map((t) =>
        el("label", { className: "check-row" }, el("input", { type: "checkbox", value: t.id, checked: teamPick.has(t.id) }), el("span", {}, t.name, el("span", { className: "meta" }, ` ${t.sport}`))),
      ),
    );
    document.getElementById("contact-name").value = contact ? contact.name : "";
    document.getElementById("contact-relationship").value = contact ? contact.relationship || "" : "";
    document.getElementById("contact-phone").value = contact ? contact.phone || "" : "";
    document.getElementById("contact-email").value = contact ? contact.email || "" : "";
    document.getElementById("contact-preferred").value = contact ? contact.preferred || "" : "";
    document.getElementById("contact-primary").checked = Boolean(contact && contact.primary);
    document.getElementById("contact-emergency").checked = Boolean(contact && contact.emergency);
    document.getElementById("contact-pickup").checked = Boolean(contact && contact.pickup);
    document.getElementById("contact-notes").value = contact ? contact.notes || "" : "";
    document.getElementById("contact-notify-email").checked = Boolean(contact && contact.notify_email);
    document.getElementById("contact-notify-text").checked = Boolean(contact && contact.notify_text);
    document.getElementById("contact-notify-who").textContent = family ? "Send me team messages" : "Send them team messages";
    drawContactLogin(!family && !outside && canFamilyEdit() ? contact : undefined);
    document.getElementById("contact-shared-note").classList.toggle("hidden", !(family && contact && contact.shared));
    document.getElementById("contact-players-field").classList.toggle("hidden", family || outside);
    const del = document.getElementById("contact-delete");
    del.classList.toggle("hidden", !contact);
    del.textContent = family ? "Remove" : "Delete";
    fam.pickedPlayers = new Set(contact ? contact.player_ids || [] : opts.playerIds || []);
    if (!family && !outside) {
      document.getElementById("contact-player-search").value = "";
      drawContactPlayers();
    }
    showDialog(contactModal);
    document.getElementById("contact-name").focus();
  }

  document.getElementById("cancel-contact").addEventListener("click", () => hideDialog(contactModal));

  function drawContactLogin(contact) {
    const field = document.getElementById("contact-login-field");
    field.classList.toggle("hidden", contact === undefined);
    if (contact === undefined) return;
    const box = document.getElementById("contact-login-body");
    if (!contact) {
      fill(box, el("p", { className: "meta" }, "Save this contact first, then give them a login."));
      return;
    }
    const user = el("input", { maxlength: "254", placeholder: "Username or email", "aria-label": "Parent username or email", value: contact.username || "", autocomplete: "off", spellcheck: "false" });
    const pass = el("input", { type: "password", maxlength: "128", placeholder: contact.has_login ? "New password" : "Password", "aria-label": "Parent password", autocomplete: "new-password" });
    const save = async () => {
      try {
        const saved = await request(`/api/contacts/${encodeURIComponent(contact.id)}/login`, { method: "PUT", body: JSON.stringify({ username: user.value, password: pass.value }) });
        replaceContact(saved);
        fam.editing = saved;
        contactError("");
        drawContactLogin(saved);
        if (shell.view === "contacts") renderFamily();
      } catch (error) {
        contactError(error.message);
      }
    };
    const remove = async () => {
      if (!window.confirm(`Remove ${contact.name}'s login? They'll be signed out.`)) return;
      try {
        const saved = await request(`/api/contacts/${encodeURIComponent(contact.id)}/login`, { method: "DELETE" });
        replaceContact(saved);
        fam.editing = saved;
        drawContactLogin(saved);
      } catch (error) {
        contactError(error.message);
      }
    };
    fill(
      box,
      el("p", { className: "meta" }, contact.has_login ? `Username: ${contact.username}. They see the same pages as their players' logins, for every child linked here.` : "Give this parent their own sign-in to see their players' schedule, messages and family info."),
      el("div", { className: "row contact-login-row" }, user, pass, el("button", { type: "button", className: "btn btn-sm", onClick: save }, contact.has_login ? "Change" : "Set login"), contact.has_login ? el("button", { type: "button", className: "btn btn-sm btn-danger", onClick: remove }, "Remove") : null),
    );
  }

  function contactSaved(message) {
    hideDialog(contactModal);
    fam.note = message;
    if (fam.after) fam.after();
    if (shell.view === "family" || shell.view === "contacts") renderFamily();
  }

  contactForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const family = fam.mode === "family";
    const payload = {
      name: document.getElementById("contact-name").value,
      relationship: document.getElementById("contact-relationship").value,
      phone: document.getElementById("contact-phone").value,
      email: document.getElementById("contact-email").value,
      preferred: document.getElementById("contact-preferred").value,
      primary: document.getElementById("contact-primary").checked,
      emergency: document.getElementById("contact-emergency").checked,
      pickup: document.getElementById("contact-pickup").checked,
      notes: document.getElementById("contact-notes").value,
      notify_email: document.getElementById("contact-notify-email").checked,
      notify_text: document.getElementById("contact-notify-text").checked,
    };
    if (payload.notify_text && !payload.phone.trim()) {
      contactError("Add a mobile number to get texts.");
      return;
    }
    if (payload.notify_email && !payload.email.trim()) {
      contactError("Add an email address to get emails.");
      return;
    }
    if (!payload.phone.trim() && !payload.email.trim()) {
      contactError("Add a phone number or an email so they can be reached.");
      return;
    }
    const outside = fam.mode === "outside";
    if (outside) {
      payload.kind = "outside";
      payload.organization = document.getElementById("contact-organization").value;
      payload.category = document.getElementById("contact-category").value;
      payload.team_ids = Array.from(document.querySelectorAll("#contact-teams input:checked")).map((i) => i.value);
    } else if (!family) {
      payload.player_ids = (state.players || []).filter((p) => fam.pickedPlayers.has(p.id)).map((p) => p.id);
      const hidden = fam.editing ? (fam.editing.player_ids || []).filter((id) => !playerById(id)) : [];
      payload.player_ids.push(...hidden);
      if (!payload.player_ids.length) {
        contactError("Pick at least one player.");
        return;
      }
    }
    const base = family ? "/api/family" : "/api/contacts";
    try {
      const saved = fam.editing
        ? await request(`${base}/${encodeURIComponent(fam.editing.id)}`, { method: "PUT", body: JSON.stringify(payload) })
        : await request(base, { method: "POST", body: JSON.stringify(payload) });
      if (family) {
        const i = fam.mine.findIndex((c) => c.id === saved.id);
        if (i >= 0) fam.mine[i] = saved;
        else fam.mine.push(saved);
      } else {
        replaceContact(saved);
      }
      contactSaved(`Saved ${saved.name}.`);
    } catch (error) {
      contactError(error.message);
    }
  });

  document.getElementById("contact-delete").addEventListener("click", async () => {
    const c = fam.editing;
    if (!c) return;
    const family = fam.mode === "family";
    const question = family
      ? `Remove ${c.name} from your family contacts?`
      : c.kind === "outside"
        ? `Delete ${c.name}?`
        : (c.player_ids || []).length > 1
        ? `Delete ${c.name}? They'll be removed from every player they're listed for.`
        : `Delete ${c.name}?`;
    if (!window.confirm(question)) return;
    try {
      await request(`${family ? "/api/family" : "/api/contacts"}/${encodeURIComponent(c.id)}`, { method: "DELETE" });
      if (family) fam.mine = fam.mine.filter((x) => x.id !== c.id);
      else fam.contacts = fam.contacts.filter((x) => x.id !== c.id);
      contactSaved(`Removed ${c.name}.`);
    } catch (error) {
      contactError(error.message);
    }
  });

  // ----- Messages page -----
  const msgUi = { search: "", filter: "all", audience: "team", teamId: "", picked: new Set(), pickSearch: "", pickedStaff: new Set(), staffSearch: "", draft: "", notify: false, status: "", error: "" };

  // Which sent messages are minimized and which family threads are open,
  // remembered per person on this browser.
  function msgViewKey() {
    return `idev.msgView.${state.role || ""}.${state.staffName || ""}`;
  }

  function msgView() {
    try {
      const saved = JSON.parse(readStored(msgViewKey(), "{}"));
      return {
        min: new Set(Array.isArray(saved.min) ? saved.min : []),
        threads: saved.threads && typeof saved.threads === "object" ? saved.threads : {},
      };
    } catch (_error) {
      return { min: new Set(), threads: {} };
    }
  }

  function saveMsgView(view) {
    const threads = Object.entries(view.threads).slice(-1000);
    writeStored(msgViewKey(), JSON.stringify({ min: [...view.min].slice(-1000), threads: Object.fromEntries(threads) }));
  }

  function messageThreads(m) {
    const ids = [...new Set((m.replies || []).map((r) => r.player_id))];
    return ids.map((pid) => {
      const replies = (m.replies || []).filter((r) => r.player_id === pid);
      const last = replies[replies.length - 1] || {};
      return { pid, count: replies.length, last, needsReply: last.by_role !== "staff" };
    });
  }

  function messageNeedsReply(m) {
    return messageThreads(m).some((t) => t.needsReply);
  }

  function renderParentSwitch() {
    const old = document.getElementById("parent-switch");
    if (old) old.remove();
    const kids = state.parent ? state.parent.players || [] : [];
    if (kids.length < 2 || !state.player) return;
    const select = el(
      "select",
      {
        id: "parent-switch",
        className: "parent-switch",
        "aria-label": "Which player",
        title: "Switch player",
        onChange: async (e) => {
          try {
            await request("/api/session/player", { method: "POST", body: JSON.stringify({ player_id: e.target.value }) });
            window.location.reload();
          } catch (error) {
            showError(error.message);
          }
        },
      },
      kids.map((k) => el("option", { value: k.id, selected: k.id === state.player.id }, `Viewing ${k.name}`)),
    );
    sessionLabel.after(select);
  }

  function msgWhen(iso) {
    return iso ? new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "";
  }

  function replyThread(message, playerId, canReply) {
    const replies = (message.replies || []).filter((r) => r.player_id === playerId);
    const input = el("textarea", { rows: "2", maxlength: "1000", placeholder: isPlayerView() ? "Reply privately to your coaches" : "Reply to this family", "aria-label": "Reply" });
    const send = async () => {
      const body = input.value.trim();
      if (!body) return;
      try {
        await request(`/api/messages/${encodeURIComponent(message.id)}/replies`, {
          method: "POST",
          body: JSON.stringify(isPlayerView() ? { body } : { body, player_id: playerId }),
        });
        await loadMessages();
      } catch (error) {
        showError(error.message);
      }
    };
    return el(
      "div",
      { className: "msg-thread" },
      replies.map((r) =>
        el(
          "div",
          { className: "msg-reply " + (r.by_role === "staff" ? "from-staff" : "from-family") },
          el("div", { className: "msg-reply-meta meta" }, `${r.by_name || (r.by_role === "staff" ? "Coach" : "Family")} · ${msgWhen(r.created_at)}`),
          el("p", { className: "msg-body" }, r.body),
        ),
      ),
      canReply
        ? el(
            "div",
            { className: "msg-reply-box" },
            input,
            el("button", { type: "button", className: "btn btn-sm btn-primary", onClick: send }, menuIcon("send"), "Reply"),
          )
        : null,
    );
  }

  function renderMessagesPage() {
    if (shell.view !== "messages") return;
    renderSide();
    if (isPlayerView()) {
      renderInboxPage();
      return;
    }
    const content = canContent();
    const all = state.messages || [];
    const active = all.filter((m) => !m.staff_archived);
    const counts = {
      all: active.length,
      needs: active.filter(messageNeedsReply).length,
      replies: active.filter((m) => (m.replies || []).length).length,
      pinned: active.filter((m) => m.pinned).length,
      archived: all.length - active.length,
    };
    if (msgUi.filter === "archived" && !counts.archived) msgUi.filter = "all";
    const items = (msgUi.filter === "archived" ? all.filter((m) => m.staff_archived) : active).filter((m) => {
      const q = msgUi.search.trim().toLowerCase();
      if (msgUi.filter === "pinned" && !m.pinned) return false;
      if (msgUi.filter === "replies" && !(m.replies || []).length) return false;
      if (msgUi.filter === "needs" && !messageNeedsReply(m)) return false;
      return !q || [m.body, m.recipient_name, m.created_by, ...(m.replies || []).map((r) => `${r.body} ${r.by_name}`)].join(" ").toLowerCase().includes(q);
    });
    const view = msgView();
    const search = el("input", {
      type: "search",
      className: "family-search",
      placeholder: "Search messages and replies",
      "aria-label": "Search messages",
      value: msgUi.search,
      onInput: (e) => {
        msgUi.search = e.target.value;
        const pos = e.target.selectionStart;
        renderMessagesPage();
        const next = pageView.querySelector(".family-search");
        if (next) {
          next.focus();
          next.setSelectionRange(pos, pos);
        }
      },
    });
    const chips = el(
      "div",
      { className: "chips", role: "group", "aria-label": "Filter messages" },
      [["all", "All"], ["needs", "Needs reply"], ["replies", "With replies"], ["pinned", "Pinned"], ["archived", "Archived"]]
        .filter(([id]) => id !== "archived" || counts.archived)
        .map(([id, label]) =>
        el(
          "button",
          {
            type: "button",
            className: "chip" + (msgUi.filter === id ? " on" : ""),
            "aria-pressed": String(msgUi.filter === id),
            onClick: () => {
              msgUi.filter = msgUi.filter === id && id !== "all" ? "all" : id;
              renderMessagesPage();
            },
          },
          label,
          el("span", { className: "chip-count" }, String(counts[id])),
        ),
      ),
    );
    fill(
      pageView,
      pageTop("Messages", []),
      content ? messageComposer() : null,
      el(
        "section",
        { className: "card store-section" },
        el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "Sent messages"), el("p", { className: "meta" }, "Families reply privately; only coaches and staff see the replies."))),
        el("div", { className: "filters" }, chips, search),
        items.length
          ? el(
              "div",
              { className: "row msg-bulk" },
              el("span", { className: "meta" }, `${items.length} ${items.length === 1 ? "message" : "messages"}`),
              el("button", { type: "button", className: "btn btn-sm", onClick: () => setAllMessagesMinimized(items, true) }, shellIcon("chevU", "ico ico-sm"), "Minimize all"),
              el("button", { type: "button", className: "btn btn-sm", onClick: () => setAllMessagesMinimized(items, false) }, shellIcon("chevD", "ico ico-sm"), "Expand all"),
            )
          : null,
        items.length
          ? el("div", { className: "msg-list" }, items.map((m) => staffMessageCard(m, content, view)))
          : el("p", { className: "empty" }, msgUi.filter === "needs" ? "No families are waiting on a reply." : counts.all || counts.archived ? "No messages match." : "No messages yet."),
      ),
    );
  }

  function replySummary(pid, n) {
    return `${(playerById(pid) || {}).name || "A player"}'s family · ${n === 1 ? "1 reply" : `${n} replies`}`;
  }

  function setAllMessagesMinimized(items, minimized) {
    const view = msgView();
    items.forEach((m) => {
      if (minimized) view.min.add(m.id);
      else {
        view.min.delete(m.id);
        messageThreads(m).forEach((t) => (view.threads[`${m.id}:${t.pid}`] = true));
      }
    });
    saveMsgView(view);
    renderMessagesPage();
  }

  function toggleStaffMessage(id) {
    const view = msgView();
    if (view.min.has(id)) view.min.delete(id);
    else view.min.add(id);
    saveMsgView(view);
    renderMessagesPage();
  }

  async function messageFlag(m, kind, value) {
    try {
      await request(`/api/messages/${encodeURIComponent(m.id)}/${kind}`, { method: "PUT", body: JSON.stringify({ [kind === "pin" ? "pinned" : "archived"]: value }) });
      await loadMessages();
    } catch (error) {
      showError(error.message);
    }
  }

  function staffMessageTools(m, content, minimized) {
    const tool = (icon, label, onClick, extra = {}) => el("button", { type: "button", className: "icon-btn msg-tool", title: label, "aria-label": label, onClick, ...extra }, shellIcon(icon, "ico ico-sm"));
    return el(
      "div",
      { className: "msg-tools" },
      content && !minimized && !m.staff_archived
        ? el("button", { type: "button", className: "btn btn-sm", onClick: () => messageFlag(m, "pin", !m.pinned) }, m.pinned ? "Unpin" : "Pin")
        : null,
      content
        ? m.staff_archived
          ? tool("inbox", "Move back to sent messages", () => messageFlag(m, "archive", false))
          : tool("archive", "Archive", () => messageFlag(m, "archive", true))
        : null,
      content && !minimized ? el("button", { type: "button", className: "btn btn-sm btn-danger", "aria-label": "Delete message", onClick: () => removeMessage(m.id) }, menuIcon("delete")) : null,
      tool(minimized ? "chevD" : "chevU", minimized ? "Expand message" : "Minimize message", () => toggleStaffMessage(m.id), { "aria-expanded": String(!minimized) }),
    );
  }

  function staffMessageCard(m, content, view) {
    const threadInfo = messageThreads(m);
    const waiting = threadInfo.filter((t) => t.needsReply).length;
    const replyCount = (m.replies || []).length;
    const badges = [
      m.pinned ? el("span", { className: "contact-tag primary" }, "Pinned") : null,
      m.staff_archived ? el("span", { className: "contact-tag" }, "Archived") : null,
      waiting ? el("span", { className: "contact-tag emergency" }, waiting === 1 ? "Needs reply" : `${waiting} need replies`) : null,
    ];
    if (view.min.has(m.id)) {
      return el(
        "article",
        { className: "msg-card collapsed" + (m.pinned ? " pinned" : "") },
        el(
          "div",
          { className: "msg-head" },
          badges,
          el("span", { className: "meta" }, [msgWhen(m.created_at), `To: ${messageAudienceLabel(m)}`].join(" · ")),
          el("button", { type: "button", className: "msg-preview", title: "Expand message", onClick: () => toggleStaffMessage(m.id) }, m.body),
          replyCount ? el("span", { className: "meta msg-reply-count" }, replyCount === 1 ? "1 reply" : `${replyCount} replies`) : null,
          staffMessageTools(m, content, true),
        ),
      );
    }
    const stats = [];
    if (typeof m.recipient_count === "number") stats.push(`Read by ${m.read_count || 0} of ${m.recipient_count}`);
    if (m.delivery) {
      const d = m.delivery;
      if (!d.done) stats.push("Sending emails and texts…");
      else {
        const parts = [];
        if (d.email) parts.push(`emailed ${d.email}`);
        if (d.text) parts.push(`texted ${d.text}`);
        if (d.failed) parts.push(`${d.failed} failed`);
        stats.push(parts.length ? parts.join(", ").replace(/^./, (c) => c.toUpperCase()) : "No families opted in to email or text");
      }
    }
    const threadKey = (pid) => `${m.id}:${pid}`;
    const threadOpen = (t) => {
      const saved = view.threads[threadKey(t.pid)];
      return typeof saved === "boolean" ? saved : t.needsReply || threadInfo.length <= 2;
    };
    const setThreads = (open) => {
      const next = msgView();
      threadInfo.forEach((t) => (next.threads[threadKey(t.pid)] = open));
      saveMsgView(next);
      renderMessagesPage();
    };
    const anyOpen = threadInfo.some(threadOpen);
    return el(
      "article",
      { className: "msg-card" + (m.pinned ? " pinned" : "") },
      el(
        "div",
        { className: "msg-head" },
        badges,
        el("span", { className: "meta" }, [msgWhen(m.created_at), m.created_by ? `from ${m.created_by}` : "", `To: ${messageAudienceLabel(m)}`].filter(Boolean).join(" · ")),
        staffMessageTools(m, content, false),
      ),
      el("p", { className: "msg-body" }, m.body),
      messageAttachment(m),
      stats.length ? el("p", { className: "meta msg-stats" }, stats.join(" · ")) : null,
      threadInfo.length
        ? el(
            "div",
            { className: "msg-threads" },
            threadInfo.length > 1
              ? el(
                  "div",
                  { className: "msg-threads-head" },
                  el("span", { className: "meta" }, `${threadInfo.length} family threads${waiting ? ` · ${waiting} waiting on a reply` : ""}`),
                  el("button", { type: "button", className: "link-btn", onClick: () => setThreads(!anyOpen) }, anyOpen ? "Collapse all threads" : "Expand all threads"),
                )
              : null,
            threadInfo.map((t) => {
              const details = el(
                "details",
                { className: "msg-thread-wrap" + (t.needsReply ? " waiting" : ""), open: threadOpen(t) },
                el(
                  "summary",
                  {},
                  el("span", { className: "msg-thread-title" }, replySummary(t.pid, t.count)),
                  t.needsReply ? el("span", { className: "contact-tag emergency" }, "Needs reply") : null,
                  el("span", { className: "meta msg-thread-last" }, `Last ${msgWhen(t.last.created_at)}`),
                ),
                replyThread(m, t.pid, content),
              );
              details.addEventListener("toggle", () => {
                const next = msgView();
                next.threads[threadKey(t.pid)] = details.open;
                saveMsgView(next);
              });
              return details;
            }),
          )
        : null,
    );
  }

  function recipientPicker({ label, items, picked, searchKey, sub, empty, ui = msgUi, rerender = renderMessagesPage }) {
    const q = ui[searchKey].trim().toLowerCase();
    const list = items
      .filter((p) => picked.has(p.id) || !q || p.name.toLowerCase().includes(q))
      .sort((a, b) => Number(picked.has(b.id)) - Number(picked.has(a.id)) || a.name.localeCompare(b.name));
    const counter = el("span", { className: "meta msg-picked-count" }, `${picked.size} picked`);
    const boxes = [];
    const sync = () => {
      counter.textContent = `${picked.size} picked`;
      allBtn.textContent = list.length && list.every((p) => picked.has(p.id)) ? "Clear" : "Select all";
    };
    const allBtn = el("button", {
      type: "button",
      className: "link-btn",
      onClick: () => {
        const every = list.every((p) => picked.has(p.id));
        list.forEach((p) => (every ? picked.delete(p.id) : picked.add(p.id)));
        boxes.forEach(([p, box]) => (box.checked = picked.has(p.id)));
        sync();
      },
    });
    const rows = list.map((p) => {
      const box = el("input", {
        type: "checkbox",
        checked: picked.has(p.id),
        onChange: (e) => {
          if (e.target.checked) picked.add(p.id);
          else picked.delete(p.id);
          sync();
        },
      });
      boxes.push([p, box]);
      const detail = sub(p);
      return el("label", { className: "check-row" }, box, el("span", {}, p.name, detail ? el("span", { className: "meta" }, ` ${detail}`) : null));
    });
    sync();
    return el(
      "div",
      { className: "msg-picker" },
      el("div", { className: "msg-label-row" }, el("span", {}, label), el("span", { className: "msg-pick-tools" }, counter, list.length ? allBtn : null)),
      el("input", {
        type: "search",
        placeholder: `Search ${label.toLowerCase()}`,
        "aria-label": `Search ${label.toLowerCase()}`,
        value: ui[searchKey],
        onInput: (e) => {
          ui[searchKey] = e.target.value;
          const pos = e.target.selectionStart;
          rerender();
          const next = pageView.querySelector(".msg-picker input[type=search]");
          if (next) {
            next.focus();
            next.setSelectionRange(pos, pos);
          }
        },
      }),
      rows.length ? el("div", { className: "contact-players" }, rows) : el("p", { className: "meta" }, empty || "No matches."),
    );
  }

  function messageComposer() {
    const delivery = state.delivery || { email: false, text: false };
    const playerAudience = ["team", "one-team", "players"].includes(msgUi.audience);
    const audienceSelect = el(
      "select",
      {
        "aria-label": "Send to",
        onChange: (e) => {
          msgUi.audience = e.target.value;
          renderMessagesPage();
        },
      },
      [
        ["team", "Every team: players and families"],
        ["one-team", "One team: players and families"],
        ["players", "Hand-picked players and families"],
        ["staff", "All staff"],
        ["staff_members", "Hand-picked staff"],
      ].map(([v, label]) => el("option", { value: v, selected: msgUi.audience === v }, label)),
    );
    let extra = null;
    if (msgUi.audience === "one-team") {
      if (!msgUi.teamId && shell.teams.length) msgUi.teamId = shell.teams[0].id;
      extra = el(
        "label",
        {},
        "Team",
        el("select", { onChange: (e) => (msgUi.teamId = e.target.value) }, shell.teams.map((t) => el("option", { value: t.id, selected: t.id === msgUi.teamId }, `${t.name} (${t.sport})`))),
      );
    } else if (msgUi.audience === "players") {
      extra = recipientPicker({
        label: "Players",
        items: state.players || [],
        picked: msgUi.picked,
        searchKey: "pickSearch",
        sub: (p) => (teamById(p.team_id) || {}).name || "",
      });
    } else if (msgUi.audience === "staff_members") {
      extra = recipientPicker({
        label: "Staff",
        items: state.staff || [],
        picked: msgUi.pickedStaff,
        searchKey: "staffSearch",
        sub: (m) => m.role || "",
        empty: "No staff yet. Add them on Team & Staff.",
      });
    }
    const body = el("textarea", {
      rows: "4",
      maxlength: "2000",
      required: true,
      placeholder: "e.g. Practice is moved to 6:00 at Rec Park field 2.",
      "aria-label": "Message",
      onInput: (e) => {
        msgUi.draft = e.target.value;
        const count = pageView.querySelector(".msg-count");
        if (count) count.textContent = `${e.target.value.length} / 2000`;
      },
    });
    body.value = msgUi.draft;
    const anyChannel = delivery.email || delivery.text;
    const notify = el("input", { type: "checkbox", checked: msgUi.notify && anyChannel, disabled: !anyChannel, onChange: (e) => (msgUi.notify = e.target.checked) });
    const channelNote = anyChannel
      ? `Goes to family contacts who opted in to ${[delivery.email ? "email" : "", delivery.text ? "texts" : ""].filter(Boolean).join(" and ")}.${!delivery.email ? " Email isn't set up yet." : ""}${!delivery.text ? " Texting isn't set up yet." : ""}`
      : "Email and texting aren't set up yet.";
    const statusEl = msgUi.status ? el("p", { className: "meta store-note", role: "status" }, msgUi.status) : null;
    const errorEl = msgUi.error ? el("p", { className: "form-error", role: "alert" }, msgUi.error) : null;
    msgUi.status = "";
    msgUi.error = "";
    const submit = async () => {
      const text = body.value.trim();
      if (!text) {
        msgUi.error = "Write a message first.";
        renderMessagesPage();
        return;
      }
      const payload = { body: text };
      if (msgUi.audience === "team") payload.audience = "team";
      else if (msgUi.audience === "one-team") Object.assign(payload, { audience: "team", team_id: msgUi.teamId });
      else if (msgUi.audience === "players") {
        if (!msgUi.picked.size) {
          msgUi.error = "Pick at least one player.";
          renderMessagesPage();
          return;
        }
        Object.assign(payload, { audience: "players", recipient_ids: [...msgUi.picked] });
      } else if (msgUi.audience === "staff") payload.audience = "staff";
      else {
        if (!msgUi.pickedStaff.size) {
          msgUi.error = "Pick at least one staff member.";
          renderMessagesPage();
          return;
        }
        Object.assign(payload, { audience: "staff_members", recipient_ids: [...msgUi.pickedStaff] });
      }
      if (playerAudience && notify.checked) payload.notify_family = true;
      try {
        const sent = await request("/api/messages", { method: "POST", body: JSON.stringify(payload) });
        msgUi.draft = "";
        msgUi.picked = new Set();
        msgUi.pickedStaff = new Set();
        const d = sent.delivery;
        msgUi.status = d && (d.email || d.text) ? `Sent. Emailing ${d.email} and texting ${d.text} family contacts.` : "Sent.";
        await loadMessages();
        if (d && !d.done) setTimeout(loadMessages, 4000);
      } catch (error) {
        msgUi.error = error.message;
        renderMessagesPage();
      }
    };
    return el(
      "section",
      { className: "card store-section msg-compose" },
      el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "New message"))),
      statusEl,
      el("div", { className: "form msg-form" },
        el("label", {}, "Send to", audienceSelect),
        extra,
        el("label", {}, el("span", { className: "msg-label-row" }, "Message", el("span", { className: "meta msg-count" }, `${msgUi.draft.length} / 2000`)), body),
        playerAudience
          ? el("label", { className: "check-row msg-notify" + (anyChannel ? "" : " disabled") }, notify, el("span", {}, "Also email or text families", el("span", { className: "meta msg-notify-note" }, channelNote, anyChannel ? null : deliverySetupLink())))
          : null,
        errorEl,
        el("div", { className: "row modal-actions" }, el("button", { type: "button", className: "btn btn-primary", onClick: submit }, menuIcon("send"), "Send message")),
      ),
    );
  }

  const inboxUi = { tab: "inbox" };

  function collapsedKey() {
    return `idev.msgCollapsed.${state.player ? state.player.id : ""}`;
  }

  function collapsedMessages() {
    try {
      const ids = JSON.parse(readStored(collapsedKey(), "[]"));
      return new Set(Array.isArray(ids) ? ids : []);
    } catch (_error) {
      return new Set();
    }
  }

  function toggleMessageCollapsed(id) {
    const ids = collapsedMessages();
    if (ids.has(id)) ids.delete(id);
    else ids.add(id);
    writeStored(collapsedKey(), JSON.stringify([...ids].slice(-500)));
    renderInboxPage();
  }

  async function familyMessageAction(message, action) {
    if (action === "delete" && !window.confirm("Delete this message from your inbox? Your coaches keep their copy.")) return;
    try {
      await request(`/api/messages/${encodeURIComponent(message.id)}/family`, { method: "POST", body: JSON.stringify({ action }) });
      await loadMessages();
    } catch (error) {
      showError(error.message);
    }
  }

  function inboxTools(m, collapsed) {
    const tool = (icon, label, onClick, extra = {}) => el("button", { type: "button", className: "icon-btn msg-tool", title: label, "aria-label": label, onClick, ...extra }, shellIcon(icon, "ico ico-sm"));
    return el(
      "div",
      { className: "msg-tools" },
      m.archived
        ? tool("inbox", "Move to inbox", () => familyMessageAction(m, "unarchive"))
        : tool("archive", "Archive", () => familyMessageAction(m, "archive")),
      tool("trash", "Delete", () => familyMessageAction(m, "delete")),
      tool(collapsed ? "chevD" : "chevU", collapsed ? "Expand message" : "Minimize message", () => toggleMessageCollapsed(m.id), { "aria-expanded": String(!collapsed) }),
    );
  }

  function renderInboxPage() {
    const all = state.messages || [];
    const archivedCount = all.filter((m) => m.archived).length;
    if (inboxUi.tab === "archived" && !archivedCount) inboxUi.tab = "inbox";
    const items = all.filter((m) => Boolean(m.archived) === (inboxUi.tab === "archived"));
    const collapsed = collapsedMessages();
    const tabs = el(
      "div",
      { className: "chips", role: "group", "aria-label": "Show messages" },
      [["inbox", "Inbox", all.length - archivedCount], ["archived", "Archived", archivedCount]].map(([id, label, count]) =>
        el("button", { type: "button", className: "chip" + (inboxUi.tab === id ? " on" : ""), "aria-pressed": String(inboxUi.tab === id), onClick: () => {
          inboxUi.tab = id;
          renderInboxPage();
        } }, label, el("span", { className: "chip-count" }, String(count))),
      ),
    );
    fill(
      pageView,
      pageTop("Messages", []),
      el(
        "section",
        { className: "card store-section" },
        el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "From your coaches"), el("p", { className: "meta" }, "Replies go only to your coaches and team staff. Archiving or deleting only changes your inbox."))),
        el("div", { className: "filters" }, tabs),
        items.length
          ? el(
              "div",
              { className: "msg-list" },
              items.map((m) =>
                collapsed.has(m.id) ? el(
                  "article",
                  { className: "msg-card collapsed" + (m.read === false ? " unread" : "") + (m.pinned ? " pinned" : "") },
                  el(
                    "div",
                    { className: "msg-head" },
                    m.pinned ? el("span", { className: "contact-tag primary" }, "Pinned") : null,
                    el("span", { className: "meta" }, msgWhen(m.created_at)),
                    el("button", { type: "button", className: "msg-preview", title: "Expand message", onClick: () => toggleMessageCollapsed(m.id) }, m.body),
                    inboxTools(m, true),
                  ),
                ) : el(
                  "article",
                  { className: "msg-card" + (m.read === false ? " unread" : "") + (m.pinned ? " pinned" : "") },
                  el(
                    "div",
                    { className: "msg-head" },
                    m.pinned ? el("span", { className: "contact-tag primary" }, "Pinned") : null,
                    m.read === false ? el("span", { className: "contact-tag emergency" }, "New") : null,
                    el("span", { className: "meta" }, [msgWhen(m.created_at), m.audience === "player" ? "Just for you" : "Team message"].join(" · ")),
                    inboxTools(m, false),
                  ),
                  el("p", { className: "msg-body" }, m.body),
                  messageAttachment(m),
                  m.kind === "report"
                    ? el("div", { className: "row" }, el("button", { type: "button", className: "btn btn-sm", onClick: () => {
                        rep.days = m.report_days || 30;
                        rep.openedMsg = m;
                        rep.backTo = "messages";
                        go("reports");
                      } }, shellIcon("chart", "ico ico-sm"), "Open full report"))
                    : null,
                  replyThread(m, state.player ? state.player.id : "", true),
                ),
              ),
            )
          : el("p", { className: "empty" }, inboxUi.tab === "archived" ? "No archived messages." : archivedCount ? "Your inbox is empty. Archived messages are in the Archived tab." : "No messages yet."),
      ),
    );
    if (unreadCount(state.messages)) {
      request("/api/messages/read", { method: "POST" })
        .then(() => {
          state.messages = (state.messages || []).map((m) => ({ ...m, read: true }));
          renderCommBadges();
        })
        .catch(() => {});
    }
  }

  function storeError(message) {
    const box = document.getElementById("store-error");
    box.textContent = message || "";
    box.classList.toggle("hidden", !message);
  }

  const STORE_PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp", "image/gif"];
  const MAX_STORE_PHOTO = 8 * 1024 * 1024;

  function setStorePhoto(file, remove) {
    if (shop.photo.url) URL.revokeObjectURL(shop.photo.url);
    shop.photo = { file, remove, url: file ? URL.createObjectURL(file) : "" };
    const entry = shop.editing;
    const src = file ? shop.photo.url : entry && entry.has_image && !remove ? storeImageUrl(entry) : "";
    const preview = document.getElementById("store-photo-preview");
    if (src) preview.src = src;
    else preview.removeAttribute("src");
    preview.classList.toggle("hidden", !src);
    document.getElementById("store-photo-remove").classList.toggle("hidden", !src);
    document.getElementById("store-photo-pick").textContent = src ? "Replace photo" : "Choose photo";
    document.getElementById("store-photo-input").value = "";
  }

  document.getElementById("store-photo-pick").addEventListener("click", () => document.getElementById("store-photo-input").click());
  document.getElementById("store-photo-input").addEventListener("change", (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    storeError("");
    if (!STORE_PHOTO_TYPES.includes(file.type) && !(file.type === "" && /\.(jpe?g|png|webp|gif)$/i.test(file.name))) {
      e.target.value = "";
      storeError("Use a JPEG, PNG, WebP or GIF photo.");
      return;
    }
    if (file.size > MAX_STORE_PHOTO) {
      e.target.value = "";
      storeError("Photos can be at most 8 MB.");
      return;
    }
    setStorePhoto(file, false);
  });
  document.getElementById("store-photo-remove").addEventListener("click", () => {
    setStorePhoto(null, Boolean(shop.editing && shop.editing.has_image));
  });

  function uploadStoreImage(entryId, file) {
    return uploadImageFile(`/api/store/${encodeURIComponent(entryId)}/image`, file);
  }

  function uploadImageFile(url, file) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", url);
      xhr.setRequestHeader("X-CSRF-Token", state.csrf || "");
      xhr.setRequestHeader("X-File-Name", encodeURIComponent(file.name));
      xhr.setRequestHeader("Content-Type", "application/octet-stream");
      xhr.addEventListener("load", () => {
        let payload = {};
        try {
          payload = JSON.parse(xhr.responseText || "{}");
        } catch (_error) {
          payload = {};
        }
        if (xhr.status >= 200 && xhr.status < 300) resolve(payload);
        else reject(new Error(payload.error || "The photo didn't upload. Try again."));
      });
      xhr.addEventListener("error", () => reject(new Error("The photo upload was interrupted. Check the connection and try again.")));
      xhr.send(file);
    });
  }

  function storePhotoFailed(entry, error) {
    // The details are saved; keep the dialog open as an edit of that entry so
    // trying again doesn't add a second copy or message players twice.
    shop.editing = entry;
    replaceStoreEntry(entry);
    if (storeTell() === "now") storeForm.querySelector('input[name="store-tell"][value="none"]').checked = true;
    updateStoreTellHint();
    const draft = entry.status === "draft";
    document.getElementById("store-modal-title").textContent = entry.kind === "fundraiser" ? "Edit fundraiser" : "Edit store link";
    document.getElementById("store-save").textContent = draft ? "Post now" : "Save changes";
    document.getElementById("store-save-draft").classList.toggle("hidden", !draft);
    storeError(`Saved "${entry.title}", but the photo didn't upload: ${error.message}`);
  }

  async function saveStorePhoto(entry) {
    if (shop.photo.file) return uploadStoreImage(entry.id, shop.photo.file);
    if (shop.photo.remove && entry.has_image) return request(`/api/store/${encodeURIComponent(entry.id)}/image`, { method: "DELETE" });
    return entry;
  }

  function storeAudienceValue(entry) {
    if (entry.team_id) return `team:${entry.team_id}`;
    return entry.sport ? `sport:${entry.sport}` : "";
  }

  function storeAudienceCount(value) {
    const sports = Object.fromEntries(shell.teams.map((t) => [t.id, t.sport]));
    return state.players.filter((p) => {
      if (value.startsWith("team:")) return p.team_id === value.slice(5);
      if (value.startsWith("sport:")) return sports[p.team_id] === value.slice(6);
      return true;
    }).length;
  }

  function updateStoreAudienceHint() {
    const value = document.getElementById("store-audience").value;
    document.getElementById("store-audience-hint").textContent = `${plural(storeAudienceCount(value), "player")} will see this.`;
  }

  function openStoreModal(entry, kind) {
    closePlayerMenu();
    shop.editing = entry;
    shop.kind = entry ? entry.kind : kind;
    const fund = shop.kind === "fundraiser";
    storeForm.reset();
    storeError("");
    setStorePhoto(null, false);
    storeForm.querySelectorAll(".store-item-only").forEach((n) => n.classList.toggle("hidden", fund));
    storeForm.querySelectorAll(".store-fund-only").forEach((n) => n.classList.toggle("hidden", !fund));
    document.getElementById("store-modal-title").textContent = entry ? (fund ? "Edit fundraiser" : "Edit store link") : fund ? "Start a fundraiser" : "Add a store link";
    document.getElementById("store-url-text").textContent = fund ? "Donation or order page (optional)" : "Store link";
    const url = document.getElementById("store-url");
    url.required = !fund;
    document.getElementById("store-title").placeholder = fund ? "e.g. Cookie dough sale for spring travel" : "e.g. 2027 team jersey";
    const draftEdit = !entry || entry.status === "draft";
    const saveBtn = document.getElementById("store-save");
    saveBtn.textContent = !entry ? (fund ? "Post fundraiser" : "Post to store") : draftEdit ? "Post now" : "Save changes";
    document.getElementById("store-save-draft").classList.toggle("hidden", !draftEdit);
    document.getElementById("store-tell-now").textContent = entry && !draftEdit ? "Send a message now" : "Right away, when it's posted";
    const tell = entry ? (entry.notify_at ? "later" : draftEdit && entry.notify_on_post ? "now" : "none") : "now";
    storeForm.querySelector(`input[name="store-tell"][value="${tell}"]`).checked = true;
    document.getElementById("store-notify-at").value = entry && entry.notify_at ? toLocalInput(entry.notify_at) : "";
    shop.reminders = entry ? (entry.reminders || []).filter((r) => !r.sent_at).map((r) => r.at) : [];
    document.getElementById("store-reminder-note").value = (entry && entry.reminder_note) || "";
    const endWord = fund ? "it ends" : "the order date";
    storeForm.querySelector('[data-before="3"]').textContent = `3 days before ${endWord}`;
    storeForm.querySelector('[data-before="1"]').textContent = `1 day before ${endWord}`;
    renderStoreReminders();
    updateStoreTellHint();

    const limited = state.role === "staff" && !canAdmin();
    const teams = shell.teams.filter((t) => !t.archived || (entry && entry.team_id === t.id));
    const sports = [...new Set(shell.teams.map((t) => t.sport).filter(Boolean))];
    const audience = document.getElementById("store-audience");
    fill(
      audience,
      !fund && !limited ? el("option", { value: "" }, "Everyone in the organization") : null,
      !fund && !limited ? sports.map((sport) => el("option", { value: `sport:${sport}` }, `All ${sport.toLowerCase()} players`)) : null,
      teams.length ? el("optgroup", { label: "One team" }, teams.map((t) => el("option", { value: `team:${t.id}` }, `${t.name} (${t.sport})`))) : null,
    );
    if (entry) {
      document.getElementById("store-title").value = entry.title;
      url.value = entry.url || "";
      audience.value = storeAudienceValue(entry);
      document.getElementById("store-notes").value = entry.notes || "";
      if (fund) {
        document.getElementById("store-goal").value = entry.goal ?? "";
        document.getElementById("store-raised").value = entry.raised || "";
        document.getElementById("store-starts").value = entry.starts || "";
        document.getElementById("store-ends").value = entry.ends || "";
      } else {
        document.getElementById("store-category").value = entry.category;
        document.getElementById("store-price").value = entry.price || "";
        document.getElementById("store-deadline").value = entry.deadline || "";
      }
    } else {
      const picked = shell.teams.filter((t) => shell.teamSel.has(t.id));
      if (picked.length === 1) audience.value = `team:${picked[0].id}`;
      else if (!fund && !limited && sports.length === 1) audience.value = `sport:${sports[0]}`;
      if (!audience.value && audience.options[0]) audience.value = audience.options[0].value;
      if (!fund && shop.cat !== "all") document.getElementById("store-category").value = shop.cat;
    }
    updateStoreAudienceHint();
    showDialog(storeModal);
    document.getElementById("store-title").focus();
  }

  function toLocalInput(iso) {
    const d = new Date(iso);
    const pad = (n) => String(n).padStart(2, "0");
    return `${ymd(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function fromLocalInput(value) {
    const d = new Date(value);
    return Number.isNaN(d.getTime()) ? "" : d.toISOString();
  }

  function renderStoreReminders() {
    const list = document.getElementById("store-reminder-list");
    shop.reminders.sort();
    fill(
      list,
      shop.reminders.length
        ? shop.reminders.map((at) =>
            el(
              "span",
              { className: "store-reminder" },
              shellIcon("bell", "ico ico-sm"),
              fmtWhen(at),
              el(
                "button",
                {
                  type: "button",
                  className: "store-reminder-x",
                  "aria-label": `Remove the reminder for ${fmtWhen(at)}`,
                  onClick: () => {
                    shop.reminders = shop.reminders.filter((r) => r !== at);
                    renderStoreReminders();
                  },
                },
                shellIcon("x", "ico ico-sm"),
              ),
            ),
          )
        : el("span", { className: "meta" }, "No reminders set."),
    );
  }

  function addStoreReminder(iso) {
    storeError("");
    if (!iso) return storeError("Pick a date and time for the reminder.");
    if (new Date(iso) <= new Date()) return storeError("That reminder time has already passed.");
    if (shop.reminders.length >= 10) return storeError("You can set up to 10 reminders.");
    if (!shop.reminders.includes(iso)) shop.reminders.push(iso);
    renderStoreReminders();
  }

  storeForm.querySelectorAll("[data-before]").forEach((button) =>
    button.addEventListener("click", () => {
      const end = document.getElementById(shop.kind === "fundraiser" ? "store-ends" : "store-deadline").value;
      if (!end) {
        storeError(shop.kind === "fundraiser" ? "Set an end date first." : "Set an order-by date first.");
        return;
      }
      const day = addDays(parseYmd(end), -Number(button.dataset.before));
      day.setHours(9, 0, 0, 0);
      addStoreReminder(day.toISOString());
    }),
  );
  document.getElementById("store-reminder-add").addEventListener("click", () => {
    const input = document.getElementById("store-reminder-at");
    addStoreReminder(fromLocalInput(input.value));
    if (!document.getElementById("store-error").textContent) input.value = "";
  });

  function storeTell() {
    const picked = storeForm.querySelector('input[name="store-tell"]:checked');
    return picked ? picked.value : "none";
  }

  function updateStoreTellHint() {
    const hints = {
      now: shop.editing && shop.editing.status !== "draft"
        ? "Sends a message to their Messages inbox when you save."
        : "Players get a message when it's posted. Saving a draft holds the message until you post it.",
      later: "At that time it's posted (if it's still a draft) and players get a message.",
      none: "Players still see it on the Team store page with a New badge.",
    };
    document.getElementById("store-tell-hint").textContent = hints[storeTell()];
  }

  storeForm.querySelectorAll('input[name="store-tell"]').forEach((r) => r.addEventListener("change", updateStoreTellHint));
  document.getElementById("store-notify-at").addEventListener("focus", () => {
    storeForm.querySelector('input[name="store-tell"][value="later"]').checked = true;
    updateStoreTellHint();
  });

  async function publishStoreEntry(entry) {
    closePlayerMenu();
    const notify = Boolean(entry.notify_on_post);
    const count = plural(entry.audience_count || 0, "player");
    if (!window.confirm(`Post "${entry.title}" now? ${count} will see it${notify ? " and get a message" : ""}.`)) return;
    try {
      const posted = await request(`/api/store/${encodeURIComponent(entry.id)}/publish`, { method: "POST", body: JSON.stringify({ notify }) });
      shop.note = `Posted "${posted.title}".` + (posted.notified ? ` Notified ${plural(posted.notified, "player")}.` : "");
      replaceStoreEntry(posted);
    } catch (error) {
      showError(error.message);
    }
  }

  async function cancelStoreNotice(entry) {
    closePlayerMenu();
    try {
      const updated = await request(`/api/store/${encodeURIComponent(entry.id)}/notify`, { method: "DELETE" });
      shop.note = `Cancelled the scheduled notice for "${updated.title}".`;
      replaceStoreEntry(updated);
    } catch (error) {
      showError(error.message);
    }
  }

  document.getElementById("store-audience").addEventListener("change", updateStoreAudienceHint);
  document.getElementById("cancel-store").addEventListener("click", () => hideDialog(storeModal));

  storeForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    storeError("");
    const value = document.getElementById("store-audience").value;
    const body = {
      kind: shop.kind,
      title: document.getElementById("store-title").value.trim(),
      url: document.getElementById("store-url").value.trim(),
      notes: document.getElementById("store-notes").value,
      team_id: value.startsWith("team:") ? value.slice(5) : "",
      sport: value.startsWith("sport:") ? value.slice(6) : "",
    };
    if (shop.kind === "fundraiser") {
      Object.assign(body, {
        goal: document.getElementById("store-goal").value.trim(),
        raised: document.getElementById("store-raised").value.trim(),
        starts: document.getElementById("store-starts").value,
        ends: document.getElementById("store-ends").value,
      });
    } else {
      Object.assign(body, {
        category: document.getElementById("store-category").value,
        price: document.getElementById("store-price").value.trim(),
        deadline: document.getElementById("store-deadline").value,
      });
    }
    const status = (event.submitter && event.submitter.dataset.status) || "posted";
    const tell = storeTell();
    if (!shop.editing || shop.editing.status === "draft") body.status = status;
    body.notify = tell === "now";
    body.notify_at = "";
    if (tell === "later") {
      body.notify_at = fromLocalInput(document.getElementById("store-notify-at").value);
      if (!body.notify_at) {
        storeError("Pick a date and time to notify players.");
        return;
      }
    }
    body.reminders = shop.reminders;
    body.reminder_note = document.getElementById("store-reminder-note").value.trim();
    const save = event.submitter || document.getElementById("store-save");
    save.disabled = true;
    try {
      let entry = shop.editing
        ? await request(`/api/store/${encodeURIComponent(shop.editing.id)}`, { method: "PUT", body: JSON.stringify(body) })
        : await request("/api/store", { method: "POST", body: JSON.stringify(body) });
      try {
        entry = { ...entry, ...(await saveStorePhoto(entry)) };
      } catch (error) {
        storePhotoFailed(entry, error);
        return;
      }
      hideDialog(storeModal);
      const wasDraft = !shop.editing || shop.editing.status === "draft";
      shop.note =
        entry.status === "draft" ? `Saved "${entry.title}" as a draft.` : wasDraft ? `Posted "${entry.title}".` : `Saved "${entry.title}".`;
      if (entry.notified) shop.note += ` Notified ${plural(entry.notified, "player")}.`;
      if (entry.notify_at) shop.note += ` Message scheduled for ${fmtWhen(entry.notify_at)}.`;
      replaceStoreEntry(entry);
      watchStoreLogos();
    } catch (error) {
      storeError(error.message);
    } finally {
      save.disabled = false;
    }
  });

  function storeNotifyWho() {
    const one = storeNotifyForm.querySelector('input[name="store-notify-who"]:checked').value === "one";
    document.getElementById("store-notify-player").classList.toggle("hidden", !one);
    document.getElementById("store-notify-when-row").classList.toggle("hidden", one);
    if (one) storeNotifyForm.querySelector('input[name="store-notify-when"][value="now"]').checked = true;
    const entry = shop.notifying;
    document.getElementById("store-notify-intro").textContent = one
      ? `This sends "${entry.title}" to one player's Messages inbox right away.`
      : `This sends "${entry.title}" to the Messages inbox of ${plural(entry.audience_count || 0, "player")} (${entry.audience}).`;
    return one;
  }

  function openStoreNotify(entry, onePlayer) {
    closePlayerMenu();
    shop.notifying = entry;
    storeNotifyForm.reset();
    const count = entry.audience_count || 0;
    const errorBox = document.getElementById("store-notify-error");
    errorBox.classList.toggle("hidden", Boolean(count));
    errorBox.textContent = count ? "" : "No players can see this yet. Add players to the team first.";
    document.getElementById("store-notify-send").disabled = !count;
    document.getElementById("store-notify-all").textContent = `Everyone who can see it (${plural(count, "player")})`;
    const players = entry.audience_players || [];
    fill(
      document.getElementById("store-notify-player"),
      players.map((p) =>
        el("option", { value: p.id }, `${p.name}${p.number ? ` #${p.number}` : ""}${p.seen ? " (has opened it)" : ""}`),
      ),
    );
    const firstNew = players.find((p) => !p.seen);
    if (firstNew) document.getElementById("store-notify-player").value = firstNew.id;
    storeNotifyForm.querySelector(`input[name="store-notify-who"][value="${onePlayer ? "one" : "all"}"]`).checked = true;
    storeNotifyForm.querySelector('input[name="store-notify-when"][value="now"]').checked = true;
    storeNotifyWho();
    showDialog(storeNotifyModal);
    (onePlayer ? document.getElementById("store-notify-player") : document.getElementById("store-notify-message")).focus();
  }

  storeNotifyForm.querySelectorAll('input[name="store-notify-who"]').forEach((radio) => radio.addEventListener("change", storeNotifyWho));

  document.getElementById("cancel-store-notify").addEventListener("click", () => hideDialog(storeNotifyModal));
  document.getElementById("store-notify-when-at").addEventListener("focus", () => {
    storeNotifyForm.querySelector('input[name="store-notify-when"][value="later"]').checked = true;
  });
  storeNotifyForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const entry = shop.notifying;
    if (!entry) return;
    const send = document.getElementById("store-notify-send");
    send.disabled = true;
    try {
      const one = storeNotifyForm.querySelector('input[name="store-notify-who"]:checked').value === "one";
      const later = !one && storeNotifyForm.querySelector('input[name="store-notify-when"]:checked').value === "later";
      const body = { message: document.getElementById("store-notify-message").value };
      const player = one ? (entry.audience_players || []).find((p) => p.id === document.getElementById("store-notify-player").value) : null;
      if (one) {
        if (!player) throw new Error("Choose a player to notify.");
        body.player_ids = [player.id];
      }
      if (later) {
        body.at = fromLocalInput(document.getElementById("store-notify-when-at").value);
        if (!body.at) throw new Error("Pick a date and time to send it.");
      }
      const updated = await request(`/api/store/${encodeURIComponent(entry.id)}/notify`, { method: "POST", body: JSON.stringify(body) });
      hideDialog(storeNotifyModal);
      shop.note = later
        ? `Message about "${updated.title}" scheduled for ${fmtWhen(updated.notify_at)}.`
        : player
          ? `Notified ${player.name} about "${updated.title}".`
          : `Notified ${plural(updated.notified, "player")} about "${updated.title}".`;
      replaceStoreEntry(updated);
    } catch (error) {
      const errorBox = document.getElementById("store-notify-error");
      errorBox.textContent = error.message;
      errorBox.classList.remove("hidden");
    } finally {
      send.disabled = false;
    }
  });

  async function deleteStoreEntry(entry) {
    const what = entry.kind === "fundraiser" ? "fundraiser" : "store link";
    if (!window.confirm(`Delete the ${what} "${entry.title}"? Players will no longer see it.`)) return;
    try {
      await request(`/api/store/${encodeURIComponent(entry.id)}`, { method: "DELETE" });
      shop.items = shop.items.filter((e) => e.id !== entry.id);
      shop.note = `Deleted "${entry.title}".`;
      renderStore();
    } catch (error) {
      showError(error.message);
    }
  }

  // ----- team pickers in the admin forms -----
  function fillTeamSelects() {
    document.querySelectorAll(".team-select").forEach((select) => {
      const current = select.value;
      const ordered = [...shell.teams.filter((t) => !t.archived), ...shell.teams.filter((t) => t.archived)];
      fill(
        select,
        ordered.map((t) => el("option", { value: t.id }, `${t.name} (${t.sport}${t.archived ? ", past season" : ""})`)),
      );
      if (current && teamById(current)) select.value = current;
      const label = select.closest("label");
      if (label) label.classList.toggle("hidden", shell.teams.length < 2);
    });
    renderStaffTeamChecks(staffTeamsBox, []);
  }

  function renderStaffTeamChecks(container, selected) {
    if (!container) return;
    const fieldset = container.closest("fieldset");
    if (fieldset) fieldset.classList.toggle("hidden", shell.teams.length < 2);
    fill(
      container,
      shell.teams.map((t) =>
        el(
          "label",
          {},
          el("input", { type: "checkbox", name: "team_ids", value: t.id, checked: selected.includes(t.id) }),
          t.name,
        ),
      ),
    );
  }

  function staffTeamsText(member) {
    if (shell.teams.length < 2) return "";
    const ids = Array.isArray(member.team_ids) ? member.team_ids : [];
    if (!ids.length) return "All teams";
    return ids.map((id) => (teamById(id) || {}).name).filter(Boolean).join(", ");
  }

  async function removeTeam(team) {
    if (!window.confirm(`Delete ${team.name}? Its schedule events are deleted too.`)) return;
    try {
      await request(`/api/teams/${encodeURIComponent(team.id)}`, { method: "DELETE" });
      await loadTeams();
      await loadTeam();
      await loadEvents();
    } catch (error) {
      showError(error.message);
    }
  }

  // ----- shell controls -----
  collapseBtn.addEventListener("click", () => {
    shell.collapsed = !shell.collapsed;
    writeStored("idev.sideCollapsed", shell.collapsed ? "1" : "0");
    renderSide();
  });
  hamburgerBtn.addEventListener("click", () => appView.classList.add("menu-open"));
  sideScrim.addEventListener("click", closeDrawer);
  teamSwitchBtn.addEventListener("click", () => {
    if (!isPlayerView() && shell.teams.length > 1) openTeamMenu();
  });

  // ----- fees and payments -----
  // The organization account sets fees and records payments; families see
  // only their own players' balances and pay through apps or card.
  const FEE_APPS = [
    { id: "venmo", label: "Venmo", hint: "@team-handle" },
    { id: "zelle", label: "Zelle", hint: "Email or phone" },
    { id: "paypal", label: "PayPal", hint: "paypal.me name" },
    { id: "cashapp", label: "Cash App", hint: "$cashtag" },
  ];
  const FEE_METHOD_LABELS = { cash: "Cash", check: "Check", venmo: "Venmo", zelle: "Zelle", paypal: "PayPal", cashapp: "Cash App", card: "Card", online: "Online", other: "Other" };
  const FEE_STATUS_LABELS = { paid: "Paid", partial: "Part paid", due: "Due", overdue: "Overdue", waived: "Waived" };
  const fees = { data: null, loading: null, error: "", open: "", archived: false, allPayments: false, status: "", cardChecked: "" };
  const feeModal = document.getElementById("fee-modal");
  const feeForm = document.getElementById("fee-form");

  // manage (the organization and anyone it trusts with money), view
  // (read-only staff), family, or none.
  function feeAccess() {
    if (isPlayerView()) return "family";
    return (state.can && state.can.fees) || "none";
  }

  function canManageFees() {
    return feeAccess() === "manage";
  }

  function cents(n) {
    const value = (Number(n) || 0) / 100;
    return "$" + value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function dollarsText(n) {
    return ((Number(n) || 0) / 100).toFixed(2);
  }

  function feeDay(day) {
    return day ? parseYmd(day).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : "";
  }

  function ordinal(n) {
    const v = n % 100;
    return n + (v >= 11 && v <= 13 ? "th" : { 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th");
  }

  function feeMethodLabel(pay) {
    return pay.provider || FEE_METHOD_LABELS[pay.method] || pay.method;
  }

  function feeChip(status) {
    return el("span", { className: `fee-chip fee-${status}` }, FEE_STATUS_LABELS[status] || status);
  }

  function loadFees() {
    if (fees.loading) return fees.loading;
    fees.error = "";
    fees.loading = request("/api/fees")
      .then((data) => {
        fees.data = data;
      })
      .catch((error) => {
        fees.error = error.message;
      })
      .finally(() => {
        fees.loading = null;
        renderSide();
        if (shell.view === "fees") renderFeesPage();
      });
    return fees.loading;
  }

  function feeCardReturn() {
    const match = /[?&]card=([^&]+)/.exec(window.location.hash || "");
    if (!match || fees.cardChecked === match[1]) return;
    fees.cardChecked = match[1];
    window.history.replaceState(null, "", "#fees");
    fees.status = "Checking your card payment…";
    request("/api/fees/card/confirm", { method: "POST", body: JSON.stringify({ session_id: decodeURIComponent(match[1]) }) })
      .then((pay) => {
        fees.status = pay.status === "confirmed" ? `Thanks — your card payment of ${cents(pay.amount)} went through.` : pay.status === "rejected" ? "That card payment didn't go through. You can try again." : "Your card payment is still processing. Check back in a few minutes.";
      })
      .catch((error) => {
        fees.status = error.message;
      })
      .finally(() => {
        fees.data = null;
        loadFees();
      });
  }

  function feeBusy(fn) {
    return (event) => {
      const btn = event && event.currentTarget;
      if (btn) btn.disabled = true;
      Promise.resolve()
        .then(fn)
        .catch((error) => showError(error.message))
        .finally(() => {
          if (btn) btn.disabled = false;
        });
    };
  }

  function feeAction(url, method, body, status) {
    return request(url, { method, body: body ? JSON.stringify(body) : undefined }).then((result) => {
      fees.status = typeof status === "function" ? status(result) : status || "";
      return loadFees().then(() => result);
    });
  }

  function openFeeDialog(title, fields, submitLabel, onSubmit) {
    const error = el("p", { className: "form-error hidden", role: "alert" });
    const submit = el("button", { type: "submit", className: "btn btn-primary" }, submitLabel);
    fill(
      feeForm,
      el("h3", { className: "modal-title", id: "fee-modal-title" }, title),
      fields,
      error,
      el("div", { className: "row modal-actions" }, submit, el("button", { type: "button", className: "btn", onClick: () => hideDialog(feeModal) }, "Cancel")),
    );
    feeForm.onsubmit = (event) => {
      event.preventDefault();
      error.classList.add("hidden");
      submit.disabled = true;
      Promise.resolve()
        .then(() => onSubmit())
        .then(() => hideDialog(feeModal))
        .catch((err) => {
          error.textContent = err.message;
          error.classList.remove("hidden");
        })
        .finally(() => {
          submit.disabled = false;
        });
    };
    showDialog(feeModal);
    const first = feeForm.querySelector("input, select, textarea");
    if (first) first.focus();
  }

  function feeLabel(text, control, hint) {
    return el("label", {}, text, hint ? el("span", { className: "meta" }, ` ${hint}`) : null, control);
  }

  // ----- organization: create and edit a fee -----
  function openFeeEditor(fee) {
    const editing = Boolean(fee);
    const players = (state.players || []).slice().sort((a, b) => String(a.name).localeCompare(String(b.name)));
    const teams = shell.teams || [];
    const title = el("input", { type: "text", maxlength: "120", required: true, placeholder: "e.g. Spring dues", value: fee ? fee.title : "" });
    const kind = fee ? fee.kind : "dues";
    const kindDues = el("input", { type: "radio", name: "fee-kind", value: "dues", checked: kind === "dues" });
    const kindOne = el("input", { type: "radio", name: "fee-kind", value: "one_off", checked: kind === "one_off" });
    const target = fee ? fee.target : "team";
    const targetTeam = el("input", { type: "radio", name: "fee-target", value: "team", checked: target === "team" });
    const targetPlayers = el("input", { type: "radio", name: "fee-target", value: "players", checked: target === "players" });
    const defaultTeam = fee ? fee.team_id : teamSelected() || (teams[0] && teams[0].id) || "";
    const teamSel = el("select", { "aria-label": "Team" }, teams.map((t) => el("option", { value: t.id, selected: t.id === defaultTeam }, t.name)));
    const picked = new Set(fee ? fee.player_ids || [] : []);
    const playerBox = el(
      "div",
      { className: "fee-player-pick" },
      players.map((p) =>
        el("label", { className: "check-row" }, el("input", { type: "checkbox", value: p.id, checked: picked.has(p.id), onChange: (e) => (e.target.checked ? picked.add(p.id) : picked.delete(p.id)) }), el("span", {}, p.name), el("span", { className: "meta" }, teamById(p.team_id)?.name || "")),
      ),
    );
    const amount = el("input", { type: "text", inputmode: "decimal", required: true, placeholder: "300.00", value: fee ? dollarsText(fee.amount) : "" });
    const rows = (fee ? fee.installments : [{ due: ymd(addDays(new Date(), 14)), amount: 0 }]).map((i) => ({ due: i.due, amount: i.amount ? dollarsText(i.amount) : "" }));
    const instBox = el("div", { className: "fee-installments" });
    const family = el("input", { type: "checkbox", checked: fee ? fee.family_discount : true });
    const notes = el("textarea", { rows: "2", maxlength: "1500", placeholder: "Anything families should know" }, fee ? fee.notes || "" : "");
    const orgSibling = (fees.data && fees.data.settings && fees.data.settings.sibling) || { kind: "percent", value: 10 };
    const custom = el("input", { type: "checkbox", checked: Boolean(fee && fee.sibling) });
    const customFields = siblingFields((fee && fee.sibling) || orgSibling, false);
    const customBox = el("div", { className: "fee-sibling-custom" }, customFields.nodes);
    const drawSibling = () => {
      custom.closest("label")?.classList.toggle("hidden", !family.checked);
      customBox.classList.toggle("hidden", !family.checked || !custom.checked);
    };
    family.addEventListener("change", drawSibling);
    custom.addEventListener("change", drawSibling);

    function isOneOff() {
      return kindOne.checked;
    }

    function drawInstallments() {
      if (isOneOff() && rows.length > 1) rows.splice(1);
      const total = Math.round((parseFloat(amount.value.replace(/[$,]/g, "")) || 0) * 100);
      const sum = rows.reduce((n, r) => n + Math.round((parseFloat(String(r.amount).replace(/[$,]/g, "")) || 0) * 100), 0);
      fill(
        instBox,
        el("div", { className: "fee-inst-head" }, el("span", {}, isOneOff() ? "Due date" : "Installments"), !isOneOff() && rows.length > 1 && total ? el("span", { className: sum === total ? "meta" : "meta fee-warn" }, `${cents(sum)} of ${cents(total)}`) : null),
        rows.map((row, index) =>
          el(
            "div",
            { className: "fee-inst-row" },
            el("input", { type: "date", required: true, "aria-label": `Due date ${index + 1}`, value: row.due, onChange: (e) => (row.due = e.target.value) }),
            !isOneOff() && rows.length > 1 ? el("input", { type: "text", inputmode: "decimal", "aria-label": `Amount ${index + 1}`, placeholder: "Amount", value: row.amount, onInput: (e) => { row.amount = e.target.value; drawInstallments(); e.target.focus(); } }) : null,
            !isOneOff() && rows.length > 1 ? el("button", { type: "button", className: "btn btn-sm", "aria-label": `Remove installment ${index + 1}`, onClick: () => { rows.splice(index, 1); drawInstallments(); } }, "Remove") : null,
          ),
        ),
        isOneOff()
          ? null
          : el(
              "div",
              { className: "row fee-inst-actions" },
              rows.length < 12 ? el("button", { type: "button", className: "btn btn-sm", onClick: () => { const last = rows[rows.length - 1]; rows.push({ due: last && last.due ? ymd(addDays(parseYmd(last.due), 30)) : ymd(new Date()), amount: "" }); splitEvenly(); } }, "Add installment") : null,
              rows.length > 1 ? el("button", { type: "button", className: "btn btn-sm", onClick: splitEvenly }, "Split evenly") : null,
            ),
      );
    }

    function splitEvenly() {
      const total = Math.round((parseFloat(amount.value.replace(/[$,]/g, "")) || 0) * 100);
      if (total && rows.length > 1) {
        const each = Math.floor(total / rows.length);
        rows.forEach((row, i) => (row.amount = dollarsText(i === rows.length - 1 ? total - each * (rows.length - 1) : each)));
      }
      drawInstallments();
    }

    function drawTarget() {
      teamSel.classList.toggle("hidden", !targetTeam.checked);
      playerBox.classList.toggle("hidden", !targetPlayers.checked);
    }

    [kindDues, kindOne].forEach((r) => r.addEventListener("change", drawInstallments));
    [targetTeam, targetPlayers].forEach((r) => r.addEventListener("change", drawTarget));
    amount.addEventListener("change", () => (rows.length > 1 ? splitEvenly() : drawInstallments()));
    drawInstallments();
    drawTarget();
    setTimeout(drawSibling);

    openFeeDialog(
      editing ? "Edit fee" : "New fee",
      [
        feeLabel("Name", title),
        el("fieldset", { className: "fee-radio" }, el("legend", {}, "Type"), el("label", { className: "check-row" }, kindDues, el("span", {}, "Dues"), el("span", { className: "meta" }, "one or more installments")), el("label", { className: "check-row" }, kindOne, el("span", {}, "One-off"), el("span", { className: "meta" }, "tournament, uniform, trip"))),
        el("fieldset", { className: "fee-radio" }, el("legend", {}, "Charge"), el("label", { className: "check-row" }, targetTeam, el("span", {}, "A whole team")), teamSel, el("label", { className: "check-row" }, targetPlayers, el("span", {}, "Chosen players")), playerBox),
        feeLabel("Amount per player", amount),
        instBox,
        el("label", { className: "check-row" }, family, el("span", {}, `Sibling discount (${siblingText(orgSibling)})`)),
        el("label", { className: "check-row fee-indent" }, custom, el("span", {}, "Use a different discount for this fee")),
        customBox,
        feeLabel("Notes", notes, "(optional)"),
      ],
      editing ? "Save" : "Add fee",
      () => {
        const body = {
          title: title.value,
          kind: isOneOff() ? "one_off" : "dues",
          target: targetTeam.checked ? "team" : "players",
          team_id: teamSel.value,
          player_ids: [...picked],
          amount: amount.value,
          family_discount: family.checked,
          sibling: family.checked && custom.checked ? customFields.read() : null,
          notes: notes.value,
          installments: rows.length === 1 ? [{ due: rows[0].due, amount: amount.value }] : rows.map((r) => ({ due: r.due, amount: r.amount })),
        };
        return editing ? feeAction(`/api/fees/${fee.id}`, "PUT", body, "Fee saved.") : feeAction("/api/fees", "POST", body, (f) => { fees.open = f.id; return `Added ${f.title}.`; });
      },
    );
  }

  function feeMethodOptions(family, selected) {
    const s = (fees.data && fees.data.settings) || {};
    const links = (s.links || []).map((l) => [`online:${l.label}`, l.label]);
    const list = family
      ? [...FEE_APPS.filter((a) => (s.methods || {})[a.id]).map((a) => [a.id, a.label]), ...links, ["cash", "Cash"], ["check", "Check"], ["other", "Other"]]
      : [["cash", "Cash"], ["check", "Check"], ...FEE_APPS.map((a) => [a.id, a.label]), ["card", "Card"], ...links, ["online", "Other online"], ["other", "Other"]];
    return list.map(([id, label]) => el("option", { value: id, selected: id === selected }, label));
  }

  function feeMethodBody(value) {
    if (value.startsWith("online")) return { method: "online", provider: value.slice(7) || "Online" };
    return { method: value };
  }

  function openRecordPayment(fee, line) {
    const amount = el("input", { type: "text", inputmode: "decimal", required: true, value: dollarsText(line.balance) });
    const method = el("select", { "aria-label": "How they paid" }, feeMethodOptions(false, "cash"));
    const date = el("input", { type: "date", required: true, max: ymd(new Date()), value: ymd(new Date()) });
    const note = el("input", { type: "text", maxlength: "200", placeholder: "Check number, who handed it in…" });
    openFeeDialog(
      `Record payment · ${line.player_name}`,
      [el("p", { className: "meta" }, `${fee.title}: ${cents(line.balance)} left of ${cents(line.due_total)}.`), feeLabel("Amount", amount), feeLabel("Paid with", method), feeLabel("Date", date), feeLabel("Note", note, "(optional)")],
      "Record",
      () => feeAction("/api/fees/payments", "POST", { fee_id: fee.id, player_id: line.player_id, amount: amount.value, ...feeMethodBody(method.value), date: date.value, note: note.value }, (p) => `Recorded ${cents(p.amount)} from ${line.player_name}.`),
    );
  }

  function openDiscount(fee, line) {
    const amount = el("input", { type: "text", inputmode: "decimal", value: line.discount ? dollarsText(line.discount) : "" , placeholder: "0.00" });
    const note = el("input", { type: "text", maxlength: "200", placeholder: "e.g. Volunteer credit", value: line.discount_note || "" });
    openFeeDialog(
      `Discount · ${line.player_name}`,
      [el("p", { className: "meta" }, `Takes this much off ${fee.title} for ${line.player_name}${line.sibling_discount ? `, on top of the ${cents(line.sibling_discount)} sibling discount` : ""}.`), feeLabel("Discount", amount), feeLabel("Reason", note, "(optional)")],
      "Save",
      () => feeAction(`/api/fees/${fee.id}/players/${line.player_id}`, "PUT", { discount: amount.value || "0", note: note.value }, "Discount saved."),
    );
  }

  function feeLineMenu(fee, line, event) {
    const row = event.currentTarget.closest("tr");
    const rect = event.currentTarget.getBoundingClientRect();
    const items = [];
    if (line.balance > 0) items.push({ label: "Record payment", icon: "check", action: () => openRecordPayment(fee, line) });
    items.push({ label: line.discount ? "Change discount" : "Give a discount", icon: "edit", action: () => openDiscount(fee, line) });
    items.push({
      label: line.waived ? "Charge again" : "Waive this fee",
      icon: line.waived ? "history" : "clear",
      action: () => feeAction(`/api/fees/${fee.id}/players/${line.player_id}`, "PUT", { waived: !line.waived }, line.waived ? `${line.player_name} is charged again.` : `Waived for ${line.player_name}.`).catch((e) => showError(e.message)),
    });
    if (line.balance > 0 && !line.waived) {
      items.push({ label: "Send a reminder", icon: "send", action: () => feeAction(`/api/fees/${fee.id}/remind`, "POST", { player_ids: [line.player_id] }, `Reminder sent to ${line.player_name}'s family.`).catch((e) => showError(e.message)) });
    }
    showContextMenu({ title: line.player_name, sub: `${fee.title} · ${cents(line.balance)} left`, groups: [{ label: "Player", items }], row, x: rect.left, y: rect.bottom + 4 });
  }

  function feeMenu(fee, event) {
    const row = event.currentTarget.closest(".fee-card");
    const rect = event.currentTarget.getBoundingClientRect();
    const unpaid = fee.lines.filter((l) => l.balance > 0 && !l.waived).length;
    const items = [{ label: "Edit fee", icon: "edit", action: () => openFeeEditor(fee) }];
    if (unpaid && !fee.archived) {
      items.push({ label: `Remind ${unpaid} unpaid`, icon: "send", action: () => feeAction(`/api/fees/${fee.id}/remind`, "POST", {}, (r) => `Sent ${r.sent} reminder${r.sent === 1 ? "" : "s"}.`).catch((e) => showError(e.message)) });
    }
    items.push({ label: fee.archived ? "Restore" : "Archive", icon: "download", action: () => feeAction(`/api/fees/${fee.id}`, "PUT", { archived: !fee.archived }, fee.archived ? "Fee restored." : "Fee archived. Families no longer see it.").catch((e) => showError(e.message)) });
    items.push({
      label: "Delete",
      icon: "delete",
      danger: true,
      action: () => {
        if (!window.confirm(`Delete ${fee.title}? This can't be undone.`)) return;
        feeAction(`/api/fees/${fee.id}`, "DELETE", null, "Fee deleted.").catch((e) => showError(e.message));
      },
    });
    showContextMenu({ title: fee.title, sub: fee.team_name || `${fee.lines.length} players`, groups: [{ label: "Fee", items }], row, x: rect.left, y: rect.bottom + 4 });
  }

  function siblingText(sib) {
    if (!sib) return "";
    const one = (v) => (sib.kind === "amount" ? `${cents(v)} off` : `${v}% off`);
    return sib.value3 !== undefined && sib.value3 !== null && sib.value3 !== sib.value ? `${one(sib.value)} the 2nd child, ${one(sib.value3)} each after` : `${one(sib.value)} each brother or sister after the first`;
  }

  function siblingFields(sib, withOrder) {
    const kind = el("select", { "aria-label": "Discount type" }, el("option", { value: "percent", selected: sib.kind !== "amount" }, "Percent"), el("option", { value: "amount", selected: sib.kind === "amount" }, "Dollars"));
    const shown = (v) => (v === undefined || v === null ? "" : sib.kind === "amount" ? dollarsText(v) : String(v));
    const second = el("input", { type: "text", inputmode: "decimal", value: shown(sib.value) });
    const third = el("input", { type: "text", inputmode: "decimal", placeholder: "Same as 2nd", value: shown(sib.value3) });
    const order = el(
      "select",
      { "aria-label": "Who pays full price" },
      [["oldest", "The oldest (earliest grad year)"], ["youngest", "The youngest (latest grad year)"], ["alpha", "First by name (A–Z)"]].map(([id, label]) => el("option", { value: id, selected: (sib.order || "oldest") === id }, label)),
    );
    const nodes = [el("div", { className: "fee-settings-grid" }, feeLabel("Type", kind), feeLabel("2nd child", second), feeLabel("3rd child and after", third, "(optional)")), withOrder ? feeLabel("Who pays full price", order) : null];
    const read = () => {
      const num = (input) => (kind.value === "percent" ? parseFloat(input.value) || 0 : input.value || "0");
      const out = { kind: kind.value, value: num(second) };
      if (third.value.trim()) out.value3 = num(third);
      if (withOrder) out.order = order.value;
      return out;
    };
    return { nodes, read };
  }

  function openFeeSettings() {
    const s = (fees.data && fees.data.settings) || {};
    const handles = {};
    const appFields = FEE_APPS.map((app) => {
      handles[app.id] = el("input", { type: "text", maxlength: "120", placeholder: app.hint, value: (s.methods || {})[app.id] || "" });
      return feeLabel(app.label, handles[app.id]);
    });
    const links = (s.links || []).map((l) => ({ ...l }));
    const linkBox = el("div", { className: "fee-links-edit" });
    const drawLinks = () =>
      fill(
        linkBox,
        links.map((link, i) =>
          el(
            "div",
            { className: "fee-link-row" },
            el("input", { type: "text", maxlength: "40", placeholder: "Name, e.g. Zeffy", "aria-label": `Payment link ${i + 1} name`, value: link.label || "", onInput: (e) => (link.label = e.target.value) }),
            el("input", { type: "url", maxlength: "500", placeholder: "https://…", "aria-label": `Payment link ${i + 1} address`, value: link.url || "", onInput: (e) => (link.url = e.target.value) }),
            el("button", { type: "button", className: "btn btn-sm", onClick: () => { links.splice(i, 1); drawLinks(); } }, "Remove"),
          ),
        ),
        links.length < 6 ? el("button", { type: "button", className: "btn btn-sm", onClick: () => { links.push({ label: "", url: "" }); drawLinks(); linkBox.querySelector(".fee-link-row:last-of-type input").focus(); } }, "Add a payment link") : null,
      );
    drawLinks();
    const instructions = el("textarea", { rows: "2", maxlength: "1500", placeholder: "e.g. Put your player's name in the note. Checks payable to Gold Baseball." }, s.instructions || "");
    const stripe = el("input", { type: "password", autocomplete: "off", "aria-label": "Stripe secret key", placeholder: s.stripe_key_hint ? `Saved (${s.stripe_key_hint}) — paste a new key to replace` : "sk_live_…" });
    const removeStripe = s.card_ready ? el("label", { className: "check-row" }, el("input", { type: "checkbox" }), el("span", {}, "Turn off card payments")) : null;
    const card = s.card_fee || { mode: "absorb", percent: 2.9, fixed: 30 };
    const absorb = el("input", { type: "radio", name: "fee-card-mode", value: "absorb", checked: card.mode !== "add" });
    const add = el("input", { type: "radio", name: "fee-card-mode", value: "add", checked: card.mode === "add" });
    const pct = el("input", { type: "text", inputmode: "decimal", value: String(card.percent ?? 2.9) });
    const fixed = el("input", { type: "text", inputmode: "decimal", value: dollarsText(card.fixed ?? 30) });
    const before = el("input", { type: "number", min: "0", max: "60", value: String(s.remind_before_days ?? 3) });
    const every = el("input", { type: "number", min: "0", max: "60", value: String(s.overdue_every_days ?? 7) });
    const receipts = el("input", { type: "checkbox", checked: s.receipts !== false });
    const sib = siblingFields(s.sibling || { kind: "percent", value: 10, order: "oldest" }, true);
    openFeeDialog(
      "Payment settings",
      [
        el("fieldset", { className: "fee-settings-group" }, el("legend", {}, "Payment apps"), el("p", { className: "meta" }, "Families see these on their Fees page with a button that opens the app. Leave blank to hide."), el("div", { className: "fee-settings-grid" }, appFields), feeLabel("Payment instructions", instructions, "(optional)")),
        el("fieldset", { className: "fee-settings-group" }, el("legend", {}, "Other payment links"), el("p", { className: "meta" }, "Any other way to pay online, such as a Zeffy, Square or school payment page. Families get a button that opens it, then tell you they've paid."), linkBox),
        el(
          "fieldset",
          { className: "fee-settings-group" },
          el("legend", {}, "Card payments (Stripe)"),
          el("p", { className: "meta" }, "Paste your Stripe secret key to let families pay by card. Money goes straight to your Stripe account."),
          stripe,
          removeStripe,
          el("label", { className: "check-row" }, absorb, el("span", {}, "The organization pays the card fee")),
          el("label", { className: "check-row" }, add, el("span", {}, "Add the card fee to what the family pays")),
          el("div", { className: "fee-settings-grid" }, feeLabel("Card fee percent", pct), feeLabel("Plus per payment ($)", fixed)),
        ),
        el("fieldset", { className: "fee-settings-group" }, el("legend", {}, "Reminders and receipts"), el("div", { className: "fee-settings-grid" }, feeLabel("Remind this many days before a due date", before), feeLabel("Then, while overdue, every (days)", every)), el("p", { className: "meta" }, "Use 0 to turn either one off."), el("label", { className: "check-row" }, receipts, el("span", {}, "Email or text the family a receipt when a payment is confirmed"))),
        el("fieldset", { className: "fee-settings-group" }, el("legend", {}, "Sibling discount"), el("p", { className: "meta" }, "The default for fees with the sibling discount on. Families are the players who share a family contact. You can set a different discount on any fee."), sib.nodes),
      ],
      "Save",
      () => {
        const body = {
          methods: Object.fromEntries(FEE_APPS.map((app) => [app.id, handles[app.id].value])),
          links: links.filter((l) => (l.label || "").trim() || (l.url || "").trim()),
          instructions: instructions.value,
          card_fee: { mode: add.checked ? "add" : "absorb", percent: parseFloat(pct.value) || 0, fixed: fixed.value || "0" },
          remind_before_days: parseInt(before.value, 10) || 0,
          overdue_every_days: parseInt(every.value, 10) || 0,
          receipts: receipts.checked,
          sibling: sib.read(),
        };
        if (stripe.value.trim()) body.stripe_key = stripe.value.trim();
        else if (removeStripe && removeStripe.querySelector("input").checked) body.stripe_key = "";
        return feeAction("/api/fees/settings", "PUT", body, "Payment settings saved.");
      },
    );
  }

  function openFeeAccess() {
    const staff = (fees.data && fees.data.staff) || [];
    const picks = new Map();
    const levels = [["manage", "Manage fees"], ["view", "View only"], ["none", "No access"]];
    const currentView = ((fees.data && fees.data.settings) || {}).staff_view || "status";
    const viewSel = el(
      "select",
      { "aria-label": "What view-only staff see" },
      [["status", "Paid, due or overdue for each player (no amounts)"], ["amounts", "Every amount for each player"], ["totals", "Team totals only"]].map(([id, label]) => el("option", { value: id, selected: currentView === id }, label)),
    );
    openFeeDialog(
      "Who can see fees",
      [
        feeLabel("View-only staff see", viewSel),
        el("p", { className: "meta" }, "You always manage fees. Give a finance person or team owner Manage to add fees, record payments and change settings. View-only staff see their own teams' fees, in the detail you choose here."),
        staff.length
          ? el(
              "div",
              { className: "fee-access-list" },
              staff.map((m) => {
                const select = el("select", { "aria-label": `Fee access for ${m.name}`, onChange: (e) => picks.set(m.id, e.target.value) }, levels.map(([id, label]) => el("option", { value: id, selected: m.fees_access === id }, label)));
                return el("div", { className: "fee-access-row" }, el("div", {}, el("strong", {}, m.name), el("span", { className: "meta" }, m.role || "")), select);
              }),
            )
          : el("p", { className: "meta" }, "No staff yet. Add them under Team & Staff."),
      ],
      "Save",
      () => {
        const changed = [...picks.entries()].filter(([id, level]) => staff.find((m) => m.id === id)?.fees_access !== level);
        const first = viewSel.value !== currentView ? request("/api/fees/settings", { method: "PUT", body: JSON.stringify({ staff_view: viewSel.value }) }).then(() => changed.push(["", ""])) : Promise.resolve();
        return changed.filter(([id]) => id).reduce((chain, [id, level]) => chain.then(() => request(`/api/fees/access/${id}`, { method: "PUT", body: JSON.stringify({ fees_access: level }) })), first).then(() => {
          fees.status = changed.length ? "Fee access saved." : "";
          return loadFees();
        });
      },
    );
  }

  function feeStat(label, value, tone) {
    return el("div", { className: `fee-stat${tone ? ` fee-stat-${tone}` : ""}` }, el("span", { className: "fee-stat-label" }, label), el("strong", {}, value));
  }

  function feeProgress(collected, expected) {
    const pct = expected ? Math.min(100, Math.round((collected / expected) * 100)) : 0;
    const bar = el("span", { className: "fee-bar-fill" });
    bar.style.width = `${pct}%`;
    return el("div", { className: "fee-bar", role: "img", "aria-label": `${pct}% collected` }, bar);
  }

  function feeDetail() {
    return (fees.data && fees.data.detail) || "amounts";
  }

  function feeStatusTable(fee) {
    return el(
      "div",
      { className: "fee-table-wrap" },
      el(
        "table",
        { className: "fee-table" },
        el("thead", {}, el("tr", {}, el("th", {}, "Player"), el("th", {}, "Next due"), el("th", {}, "Status"))),
        el("tbody", {}, fee.lines.map((line) => el("tr", { className: line.status === "overdue" ? "is-overdue" : "" }, el("td", {}, el("span", { className: "fee-player" }, line.player_name)), el("td", {}, line.next_due ? feeDay(line.next_due) : "—"), el("td", {}, feeChip(line.status))))),
      ),
    );
  }

  function feeLinesTable(fee) {
    if (feeDetail() === "status") return feeStatusTable(fee);
    if (!fee.lines.length && feeDetail() === "totals") return null;
    const many = fee.installments.length > 1;
    return el(
      "div",
      { className: "fee-table-wrap" },
      el(
        "table",
        { className: "fee-table" },
        el("thead", {}, el("tr", {}, el("th", {}, "Player"), el("th", {}, "Owes"), el("th", {}, "Paid"), el("th", {}, "Left"), el("th", {}, many ? "Next due" : "Due"), el("th", {}, "Status"), el("th", { "aria-label": "Actions" }))),
        el(
          "tbody",
          {},
          fee.lines.length
            ? fee.lines.map((line) =>
                el(
                  "tr",
                  { className: line.status === "overdue" ? "is-overdue" : "" },
                  el("td", {}, el("span", { className: "fee-player" }, line.player_name), line.sibling_discount || line.discount ? el("span", { className: "meta fee-sub" }, [line.sibling_discount ? `${ordinal(line.sibling_place)} child −${cents(line.sibling_discount)}` : "", line.discount ? `${line.discount_note || "Discount"} −${cents(line.discount)}` : ""].filter(Boolean).join(" · ")) : null),
                  el("td", {}, cents(line.due_total)),
                  el("td", {}, cents(line.paid), line.awaiting ? el("span", { className: "meta fee-sub" }, `${cents(line.awaiting)} to confirm`) : null),
                  el("td", { className: "fee-left" }, line.balance ? cents(line.balance) : "—"),
                  el("td", {}, line.next_due ? feeDay(line.next_due) : "—", line.next_due && many ? el("span", { className: "meta fee-sub" }, cents(line.next_amount)) : null),
                  el("td", {}, feeChip(line.status)),
                  el("td", { className: "fee-act" }, !canManageFees() ? null : el("button", { type: "button", className: "btn icon-btn fee-more", "aria-haspopup": "menu", "aria-label": `Actions for ${line.player_name}`, onClick: (e) => feeLineMenu(fee, line, e) }, menuIcon("more"))),
                ),
              )
            : el("tr", {}, el("td", { colspan: "7", className: "meta" }, "No players on this fee yet.")),
        ),
      ),
    );
  }

  function feeCard(fee) {
    const open = fees.open === fee.id;
    const c = fee.counts || {};
    const due = fee.installments.map((i) => feeDay(i.due));
    const money = feeDetail() !== "status";
    const summary = [fee.kind === "one_off" ? "One-off" : fee.installments.length > 1 ? `${fee.installments.length} installments` : "Dues", fee.team_name || `${fee.lines.length} players`, money ? `${cents(fee.amount)} each` : "", due.length > 1 ? `${due[0]} – ${due[due.length - 1]}` : `due ${due[0]}`, fee.family_discount ? "sibling discount" : ""].filter(Boolean).join(" · ");
    return el(
      "article",
      { className: `card fee-card${open ? " open" : ""}${fee.archived ? " archived" : ""}` },
      el(
        "div",
        { className: "fee-card-head" },
        el(
          "button",
          { type: "button", className: "fee-card-toggle", "aria-expanded": String(open), onClick: () => { fees.open = open ? "" : fee.id; renderFeesPage(); } },
          el("span", { className: "fee-card-title" }, el("h3", {}, fee.title), fee.archived ? el("span", { className: "fee-chip fee-waived" }, "Archived") : null),
          el("span", { className: "meta" }, summary),
        ),
        canManageFees() ? el("button", { type: "button", className: "btn icon-btn fee-more", "aria-haspopup": "menu", "aria-label": `Actions for ${fee.title}`, onClick: (e) => feeMenu(fee, e) }, menuIcon("more")) : null,
      ),
      el(
        "div",
        { className: "fee-card-numbers" },
        money ? el("div", { className: "fee-card-money" }, el("strong", {}, cents(fee.collected)), el("span", { className: "meta" }, ` of ${cents(fee.expected)} collected`)) : el("span", {}),
        money ? feeProgress(fee.collected, fee.expected) : el("span", {}),
        el(
          "div",
          { className: "fee-counts" },
          ["paid", "partial", "due", "overdue", "waived"].filter((s) => c[s]).map((s) => el("span", { className: `fee-count fee-${s}` }, `${c[s]} ${FEE_STATUS_LABELS[s].toLowerCase()}`)),
        ),
      ),
      fee.notes && open ? el("p", { className: "meta fee-notes" }, fee.notes) : null,
      open ? feeLinesTable(fee) : null,
    );
  }

  function paymentRow(pay, actions) {
    return el(
      "li",
      { className: `fee-pay fee-pay-${pay.status}` },
      el(
        "div",
        { className: "fee-pay-main" },
        el("strong", {}, cents(pay.amount)),
        el("span", {}, `${pay.player_name} · ${pay.fee_title}`),
        el("span", { className: "meta" }, [feeMethodLabel(pay), feeDay(pay.date), pay.status === "reported" ? (isPlayerView() ? "waiting for the team to confirm" : `reported by ${pay.reported_by || "family"}`) : pay.status === "rejected" ? "not received" : pay.status === "card_pending" ? "card checkout started" : pay.by ? `by ${pay.by}` : "", pay.note].filter(Boolean).join(" · ")),
      ),
      actions ? el("div", { className: "row fee-pay-actions" }, actions) : null,
    );
  }

  function renderOrgFees() {
    const data = fees.data;
    const t = data.totals;
    const active = data.fees.filter((f) => !f.archived);
    const archived = data.fees.filter((f) => f.archived);
    const shown = fees.archived ? archived : active;
    const payments = data.payments.filter((p) => p.status !== "card_pending" && p.status !== "reported");
    const s = data.settings || {};
    const ways = [...FEE_APPS.filter((a) => (s.methods || {})[a.id]).map((a) => a.label), ...(s.links || []).map((l) => l.label), s.card_ready ? "Card" : ""].filter(Boolean);
    const manage = canManageFees();
    const exportLink = (kind, label) => el("a", { className: "btn btn-sm", href: `/api/fees/export?kind=${kind}`, download: "" }, label);
    fill(
      pageView,
      pageTop(
        "Fees",
        manage
          ? [
              el("button", { type: "button", className: "btn", onClick: openFeeAccess }, "Fee access"),
              el("button", { type: "button", className: "btn", onClick: openFeeSettings }, "Payment settings"),
              el("button", { type: "button", className: "btn btn-primary", onClick: () => openFeeEditor(null) }, "New fee"),
            ]
          : [],
      ),
      manage ? null : el("p", { className: "meta fee-view-note" }, { status: "View only: who's paid, due or overdue on your teams. The organization manages fees and payments.", totals: "View only: totals for your teams. The organization manages fees and payments.", amounts: "View only. The organization manages fees and payments; ask them if you need to record a payment." }[feeDetail()]),
      fees.status ? el("p", { className: "meta store-note", role: "status" }, fees.status) : null,
      feeDetail() === "status"
        ? el("div", { className: "fee-stats" }, feeStat("Players overdue", String(t.overdue_players || 0), t.overdue_players ? "bad" : ""), feeStat("Fees", String(active.length)))
        : el(
        "div",
        { className: "fee-stats" },
        feeStat("Expected", cents(t.expected)),
        feeStat("Collected", cents(t.collected), "good"),
        feeStat("Outstanding", cents(t.outstanding)),
        feeStat("Overdue", t.overdue ? `${cents(t.overdue)} · ${t.overdue_players} player${t.overdue_players === 1 ? "" : "s"}` : "None", t.overdue ? "bad" : ""),
      ),
      ways.length || !manage ? null : el("p", { className: "meta fee-setup-note" }, "Families can't pay online yet. ", el("button", { type: "button", className: "link-btn", onClick: openFeeSettings }, "Add Venmo, Zelle, PayPal, Cash App, Zeffy or card payments"), "."),
      data.to_confirm.length
        ? el(
            "section",
            { className: "card fee-confirm" },
            el("div", { className: "card-head" }, el("div", {}, el("h2", {}, "To confirm"), el("p", { className: "meta" }, "Families say they've paid through an app. Confirm once the money shows up."))),
            el(
              "ul",
              { className: "fee-pay-list" },
              data.to_confirm.map((pay) =>
                paymentRow(pay, !manage ? null : [
                  el("button", { type: "button", className: "btn btn-sm btn-primary", onClick: feeBusy(() => feeAction(`/api/fees/payments/${pay.id}`, "PUT", { action: "confirm" }, `Confirmed ${cents(pay.amount)} from ${pay.player_name}.`)) }, "Received"),
                  el("button", { type: "button", className: "btn btn-sm", onClick: feeBusy(() => feeAction(`/api/fees/payments/${pay.id}`, "PUT", { action: "reject" }, "Marked as not received.")) }, "Not received"),
                ]),
              ),
            ),
          )
        : null,
      el(
        "section",
        { className: "fee-list-section" },
        el(
          "div",
          { className: "fee-list-head" },
          el("h2", {}, fees.archived ? "Archived fees" : "Fees"),
          archived.length || fees.archived ? el("button", { type: "button", className: "chip" + (fees.archived ? " on" : ""), "aria-pressed": String(fees.archived), onClick: () => { fees.archived = !fees.archived; renderFeesPage(); } }, "Archived", el("span", { className: "chip-count" }, String(archived.length))) : null,
        ),
        shown.length
          ? el("div", { className: "fee-list" }, shown.map(feeCard))
          : el("div", { className: "card fee-empty" }, el("p", {}, fees.archived ? "No archived fees." : "No fees yet."), fees.archived || !manage ? null : el("p", { className: "meta" }, "Add season dues with installments, or a one-off fee for a tournament or uniform. Families see their balance and can pay from their Fees page.")),
      ),
      feeDetail() === "status" && active.length
        ? el("div", { className: "row fee-export-row" }, exportLink("balances", "Download status (CSV)"))
        : null,
      feeDetail() === "amounts" && (payments.length || active.length)
        ? el(
            "section",
            { className: "card fee-history" },
            el("div", { className: "card-head fee-history-head" }, el("h2", {}, "Payments"), el("div", { className: "row" }, exportLink("balances", "Download balances (CSV)"), exportLink("payments", "Download payments (CSV)"))),
            payments.length ? null : el("p", { className: "meta" }, "No payments yet."),
            el(
              "ul",
              { className: "fee-pay-list" },
              (fees.allPayments ? payments : payments.slice(0, 10)).map((pay) =>
                paymentRow(pay, manage && (pay.status === "confirmed" || pay.status === "rejected")
                  ? [el("button", { type: "button", className: "btn btn-sm", "aria-label": `Remove ${cents(pay.amount)} payment from ${pay.player_name}`, onClick: () => { if (window.confirm(`Remove this ${cents(pay.amount)} payment from ${pay.player_name}?`)) feeAction(`/api/fees/payments/${pay.id}`, "DELETE", null, "Payment removed.").catch((e) => showError(e.message)); } }, "Remove")]
                  : null),
              ),
            ),
            payments.length > 10 ? el("button", { type: "button", className: "btn btn-sm", onClick: () => { fees.allPayments = !fees.allPayments; renderFeesPage(); } }, fees.allPayments ? "Show fewer" : `Show all ${payments.length}`) : null,
          )
        : null,
    );
  }

  // ----- family: balances and paying -----
  function appPayLink(app, handle, amount, note) {
    const dollars = dollarsText(amount);
    const name = String(handle).trim();
    if (app === "venmo") return `https://venmo.com/${encodeURIComponent(name.replace(/^@/, ""))}?txn=pay&amount=${dollars}&note=${encodeURIComponent(note)}`;
    if (app === "paypal") return `https://paypal.me/${encodeURIComponent(name.replace(/^https?:\/\//, "").replace(/^(www\.)?paypal\.me\//i, ""))}/${dollars}USD`;
    if (app === "cashapp") return `https://cash.app/$${encodeURIComponent(name.replace(/^\$/, ""))}/${dollars}`;
    return "";
  }

  function openReportPayment(item, appId) {
    const amount = el("input", { type: "text", inputmode: "decimal", required: true, value: dollarsText(item.balance - item.awaiting) });
    const method = el("select", { "aria-label": "How you paid" }, feeMethodOptions(true, appId));
    const note = el("input", { type: "text", maxlength: "200", placeholder: "Anything the team should know" });
    openFeeDialog(
      "Tell the team you've paid",
      [el("p", { className: "meta" }, `${item.title} for ${item.player_name}. The team confirms it once the money arrives.`), feeLabel("Amount", amount), feeLabel("Paid with", method), feeLabel("Note", note, "(optional)")],
      "Send",
      () => feeAction("/api/fees/report", "POST", { fee_id: item.fee_id, player_id: item.player_id, amount: amount.value, ...feeMethodBody(method.value), note: note.value }, "Thanks — the team will confirm your payment."),
    );
  }

  function cardLabel(amount, cardFee) {
    if (!cardFee || cardFee.mode !== "add") return `Pay ${cents(amount)} by card`;
    const rate = (Number(cardFee.percent) || 0) / 100;
    const extra = rate < 1 ? Math.max(0, Math.ceil((amount + (Number(cardFee.fixed) || 0)) / (1 - rate)) - amount) : 0;
    return extra ? `Pay ${cents(amount + extra)} by card (incl. ${cents(extra)} card fee)` : `Pay ${cents(amount)} by card`;
  }

  function payByCard(item, btn) {
    btn.disabled = true;
    request("/api/fees/card", { method: "POST", body: JSON.stringify({ fee_id: item.fee_id, player_id: item.player_id }) })
      .then((result) => {
        window.location.assign(result.url);
      })
      .catch((error) => {
        btn.disabled = false;
        showError(error.message);
      });
  }

  function copyText(text, btn) {
    const done = () => {
      const was = btn.textContent;
      btn.textContent = "Copied";
      setTimeout(() => (btn.textContent = was), 1500);
    };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, () => showError("Couldn't copy"));
  }

  function familyFeeItem(item, settings) {
    const left = item.balance - item.awaiting;
    const methods = settings.methods || {};
    const note = `${item.title} - ${item.player_name}`;
    const payWays = left > 0
      ? el(
          "div",
          { className: "fee-pay-ways" },
          settings.card_ready ? el("button", { type: "button", className: "btn btn-primary", onClick: (e) => payByCard(item, e.currentTarget) }, cardLabel(left, settings.card_fee)) : null,
          FEE_APPS.filter((a) => methods[a.id]).map((a) =>
            a.id === "zelle"
              ? el("div", { className: "fee-zelle" }, el("span", {}, "Zelle to ", el("strong", {}, methods.zelle)), el("button", { type: "button", className: "btn btn-sm", onClick: (e) => copyText(methods.zelle, e.currentTarget) }, "Copy"))
              : el("a", { className: "btn", href: appPayLink(a.id, methods[a.id], left, note), target: "_blank", rel: "noopener noreferrer" }, `Pay with ${a.label}`),
          ),
          (settings.links || []).map((link) => el("a", { className: "btn", href: link.url, target: "_blank", rel: "noopener noreferrer", onClick: () => (fees.lastLink = link.label) }, `Pay with ${link.label}`)),
          el("button", { type: "button", className: "btn btn-sm fee-paid-btn", onClick: () => openReportPayment(item, fees.lastLink ? `online:${fees.lastLink}` : FEE_APPS.find((a) => methods[a.id])?.id || ((settings.links || [])[0] ? `online:${settings.links[0].label}` : "cash")) }, "I've already paid"),
        )
      : null;
    return el(
      "article",
      { className: `card fee-family-item fee-status-${item.status}` },
      el(
        "div",
        { className: "fee-family-head" },
        el("div", {}, el("h3", {}, item.title), el("p", { className: "meta" }, item.player_name)),
        el("div", { className: "fee-family-balance" }, item.balance ? el("strong", {}, cents(item.balance)) : null, feeChip(item.status)),
      ),
      item.awaiting ? el("p", { className: "meta fee-awaiting" }, `${cents(item.awaiting)} waiting for the team to confirm.`) : null,
      el(
        "ul",
        { className: "fee-inst-list" },
        item.installments.map((inst) =>
          el("li", { className: `fee-inst fee-${inst.status}` }, el("span", {}, feeDay(inst.due)), el("span", {}, cents(inst.amount)), el("span", { className: "meta" }, inst.status === "paid" ? "Paid" : inst.paid ? `${cents(inst.remaining)} left` : inst.status === "overdue" ? "Overdue" : "Due")),
        ),
      ),
      item.sibling_discount || item.discount || item.waived
        ? el("p", { className: "meta" }, [item.waived ? "Waived" : "", item.sibling_discount ? `${ordinal(item.sibling_place)} child discount ${cents(item.sibling_discount)}` : "", item.discount ? `${item.discount_note || "Discount"} ${cents(item.discount)}` : ""].filter(Boolean).join(" · "))
        : null,
      item.notes ? el("p", { className: "meta fee-notes" }, item.notes) : null,
      payWays,
    );
  }

  function renderFamilyFees() {
    const data = fees.data;
    const settings = data.settings || {};
    const open = data.items.filter((i) => i.balance > 0);
    const done = data.items.filter((i) => i.balance <= 0);
    fill(
      pageView,
      pageTop("Fees", []),
      fees.status ? el("p", { className: "meta store-note", role: "status" }, fees.status) : null,
      data.items.length
        ? el("div", { className: "fee-stats" }, feeStat("Balance", cents(data.balance), data.balance ? "" : "good"), feeStat("Overdue", data.overdue ? cents(data.overdue) : "None", data.overdue ? "bad" : ""))
        : el("div", { className: "card fee-empty" }, el("p", {}, "Nothing to pay right now."), el("p", { className: "meta" }, "When the team adds dues or a fee, it shows up here with the due dates.")),
      settings.instructions && open.length ? el("p", { className: "card fee-instructions" }, settings.instructions) : null,
      open.length ? el("div", { className: "fee-list" }, open.map((i) => familyFeeItem(i, settings))) : null,
      done.length ? el("section", { className: "fee-list-section" }, el("h2", {}, "Paid up"), el("div", { className: "fee-list" }, done.map((i) => familyFeeItem(i, settings)))) : null,
      data.payments.length
        ? el("section", { className: "card fee-history" }, el("div", { className: "card-head" }, el("h2", {}, "Payment history")), el("ul", { className: "fee-pay-list" }, data.payments.filter((p) => p.status !== "card_pending").map((p) => paymentRow({ ...p, by: "" }, null))))
        : null,
    );
  }

  function renderFeesPage() {
    if (shell.view !== "fees") return;
    renderSide();
    feeCardReturn();
    if (!fees.data) {
      if (!fees.loading && !fees.error) loadFees();
      fill(pageView, pageTop("Fees", []), fees.error ? el("div", { className: "card fee-empty" }, el("p", {}, fees.error), el("button", { type: "button", className: "btn", onClick: () => { fees.error = ""; loadFees(); renderFeesPage(); } }, "Try again")) : el("p", { className: "meta" }, "Loading fees…"));
      return;
    }
    if (!isPlayerView()) renderOrgFees();
    else renderFamilyFees();
  }

  function feesBadge() {
    if (!fees.data) return 0;
    if (!isPlayerView()) return canManageFees() ? fees.data.to_confirm.length : 0;
    return fees.data.items.filter((i) => i.status === "overdue").length;
  }

  function startShell() {
    fam.loaded = false;
    Object.assign(fees, { data: null, loading: null, error: "", open: "", archived: false, allPayments: false, status: "" });
    if (feeAccess() !== "none") loadFees();
    fam.contacts = [];
    fam.mine = [];
    shell.view = viewFromHash();
    shell.month = null;
    shell.events = [];
    shell.eventsLoaded = false;
    measureUi.loadedFor = "";
    measureUi.data = null;
    trendCache.id = "";
    showView(shell.view);
    loadTeams().catch((error) => showError(error.message));
    loadEvents().catch((error) => showError(error.message));
    libraries.resources = newLibraryState("resources");
    libraries.drills = newLibraryState("drills");
    res = libraries[shell.view === "drills" ? "drills" : "resources"];
    progs.items = [];
    progs.loaded = false;
    planUi.loaded = false;
    planUi.plans = [];
    planUi.plan = null;
    loadPracticePlans();
    loadResources();
    loadResources("drills");
    loadPrograms();
    shop.loaded = false;
    shop.items = [];
    loadStore();
    social.loaded = false;
    social.posts = [];
  }

  function stopShell() {
    state.parent = null;
    renderParentSwitch();
    Object.assign(msgUi, { search: "", filter: "all", draft: "", picked: new Set(), status: "", error: "" });
    Object.assign(rep, { data: null, loading: null, error: "", open: "", sort: {}, picked: new Set(), note: "", notify: false, status: "", preview: null, mine: null, cache: {} });
    Object.assign(fam, { contacts: [], mine: [], loaded: false, tab: "all", search: "", category: "", missing: false });
    fill(pageView);
    closeEventPop();
    closeTeamMenu();
    closeDrawer();
    shell.teams = [];
    shell.events = [];
    shell.eventsLoaded = false;
    social.loaded = false;
    social.posts = [];
    fill(pageView);
  }

  loadBranding();
  bootstrap();
})();
