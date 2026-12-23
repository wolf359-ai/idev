// CutNine maintenance page: a standalone Cloudflare Worker that sits in front
// of the organization sites (alpha.cutnine.app and the like). It never touches
// the CutNine app. Normally it passes every request through. It answers in
// place with a 503 maintenance page for planned work (MAINTENANCE is "on", or
// the organization is paused in the Host Console with the maintenance page),
// or automatically when the Mac mini can't be reached (a restart, a power cut
// or the tunnel dropping). Setup: docs/cloudflare-setup.html, "Maintenance page".
//
// Variables (Settings -> Variables and Secrets):
//   MAINTENANCE                "on" to show the page on every address; anything else is off
//   STATUS_URL                 optional, https://admin.cutnine.app/maintenance.json, so
//                              pausing in the Host Console turns the page on per address
//   BYPASS_TOKEN               secret, at least 16 characters; lets you through while it's on
//   RETRY_AFTER_SECONDS        planned work, default "900"
//   AUTO_RETRY_AFTER_SECONDS   when the Mac mini doesn't answer, default "60"
//   MAINT_ETA                  default "about 15 minutes"
//   ORG_NAMES                  optional, like "alpha=Alpha Softball, rays=Bay Rays"

const BYPASS_HEADER = "X-Maintenance-Bypass";
const BYPASS_COOKIE = "maint_bypass";
const BYPASS_PARAM = "maint_bypass";
const BYPASS_SECONDS = 12 * 60 * 60;
const MIN_TOKEN_LENGTH = 16;
// The Host Console status is read at most every 15 seconds per Worker copy.
// If the console can't be reached, the last answer is kept for 5 minutes.
const STATUS_SECONDS = 15;
const STATUS_KEEP_SECONDS = 300;
const STATUS_TIMEOUT_MS = 2000;
let statusCache = { url: "", checked: 0, good: 0, sites: {} };
// Statuses that mean Cloudflare couldn't get an answer from the Mac mini:
// 502/504 (the app isn't running or is too slow) and Cloudflare's 52x and
// 530 (tunnel down, error 1033). The app's own errors pass through untouched.
const UNREACHABLE = new Set([502, 504, 520, 521, 522, 523, 524, 525, 526, 530]);

const LOGO = `<svg class="logo" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 562.48 132.73" role="img" aria-label="CutNine"><defs><linearGradient id="cn-mark" x1="53.61" y1="80.07" x2="132.73" y2="80.07" gradientTransform="translate(0 0)" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#ef4444"/><stop offset=".5" stop-color="#f97316"/><stop offset="1" stop-color="#facc15"/></linearGradient></defs><g><path fill="url(#cn-mark)" d="M127.58,53.58c-3.91-3.95-8.28-8.36-12.2-12.31-9.28-9.87-20.06-21.5-31.67-7.09-5.85,5.91-12.17,12.28-18.01,18.18-6.98,5.59-10.35,15.25-3.4,22.35,3.8,3.83,7.9,7.97,11.7,11.81.98.98,2.92,2.96,3.9,3.94,1.99,1.55,3.84-1.76,5.21-2.84,1.49-1.5,3.28-3.28,4.77-4.78.59-.6,1.79-1.79,2.39-2.39,1.06-.81.46-1.03-.28-1.76-2.07-2.04-4.41-4.44-6.53-6.57-8.11-6.83-3.17-8.74,2.31-14.57,1.44-1.45,3.41-3.44,4.85-4.89,1.73-1.45,3.36-4.37,5.85-4.41,1.72-.2,3.08,1.55,4.16,2.63,1.42,1.44,3.36,3.39,4.78,4.83,5.57,6.23,12.29,8.6,3.41,16.19-14.17,14.28-28.72,29.09-42.94,43.5-2.74,3-6.38,5.73-10.26,7.14-3.04,1.45-1.99,3.92-.86,5.46,2.36,2.67,7.49,4.25,8.53,4.41,5.87,1.2,12.12-.95,16.15-5.43,8.14-8.21,17.35-17.52,25.5-25.74,5.02-5.07,11.89-12,16.91-17.07,9.83-8.31,15.69-19.54,5.76-30.58Z"/><path class="ink" d="M58.58,107.8h0s0,.02,0,.02h0s0,.02,0,.02c-2.44-2.49-5.58-5.66-9.06-9.17-3.48-3.51-4.5-4.56-8.32-8.41s-7.64-7.69-11.1-11.18-6.57-6.63-8.98-9.08c-.16-.16-.3-.34-.41-.53s-.2-.39-.27-.61-.11-.43-.13-.66-.02-.46,0-.7c-.32-.35.77-1.84,2.59-3.89s4.39-4.68,7.01-7.29c2.62-2.62,5.31-5.23,7.39-7.27s3.55-3.49,3.73-3.8c.34-.16,2.07-1.93,4.49-4.47s5.54-5.85,8.67-9.08,6.02-6.33,8.3-8.47c.73-.67,1.7-1.53,2.58-2.12.68-.45,1.46-.89,2.23-.37,2.1,1.3,3.95,2.94,5.76,4.61.99.93,1.96,1.89,2.93,2.85s1.92,1.91,2.85,2.81c1.25-1.21,2.58-2.48,3.92-3.61s2.69-2.13,3.97-2.82,2.63-1.19,4.11-1.48c1.48-.28,3.08-.34,4.88-.13-1.14-1.18-2.63-2.69-4.3-4.37s-3.5-3.52-5.34-5.37-3.68-3.7-5.35-5.38c-1.67-1.69-3.18-3.21-4.34-4.4-.67-.67-1.4-1.25-2.19-1.72s-1.63-.85-2.5-1.13-1.79-.46-2.73-.55-1.9-.08-2.88.02c-.97.1-1.96.29-2.93.58s-1.95.66-2.9,1.13-1.89,1.03-2.79,1.68-1.77,1.39-2.58,2.21c-3.06,3.1-6.9,6.97-11.13,11.24-4.23,4.27-8.84,8.92-13.46,13.58-4.62,4.66-9.23,9.31-13.46,13.58s-8.07,8.14-11.13,11.24c-1.48,1.48-2.72,3.19-3.66,5.03s-1.58,3.79-1.85,5.76c-.27,1.96-.17,3.94.36,5.8s1.49,3.62,2.95,5.16c0,0,1,1,2.49,2.51s3.48,3.52,5.48,5.53,3.98,4.02,5.48,5.53,2.49,2.51,2.49,2.51l5.95,6.01,5.95,6.01,3.15,3.2,5.95,6.01c.4.41.85.76,1.33,1.04s.99.52,1.52.69,1.09.28,1.66.34,1.15.05,1.74-.01c1.12,0,2.24-.35,3.33-.92s2.16-1.38,3.19-2.27,2.01-1.88,2.92-2.83c.91-.95,1.76-1.85,2.52-2.59h0s0,0,0,0h0s0,0,0,0Z"/><path class="ink" d="M186.8,99.8c-5.96,0-11.3-1.36-16.01-4.09-4.72-2.72-8.43-6.65-11.14-11.77-2.71-5.12-4.07-11.29-4.07-18.51s1.36-13.44,4.09-18.58c2.72-5.14,6.45-9.07,11.19-11.79,4.73-2.72,10.05-4.09,15.95-4.09,3.83,0,7.4.54,10.71,1.62,3.31,1.08,6.24,2.65,8.78,4.72,2.54,2.07,4.63,4.58,6.27,7.55,1.63,2.96,2.7,6.33,3.21,10.11h-13.88c-.33-1.86-.93-3.52-1.8-4.99-.87-1.47-1.95-2.71-3.23-3.73-1.29-1.02-2.76-1.79-4.4-2.31-1.65-.52-3.44-.79-5.39-.79-3.53,0-6.63.88-9.28,2.65-2.65,1.77-4.69,4.31-6.13,7.61-1.44,3.31-2.16,7.32-2.16,12.02s.73,8.8,2.18,12.11c1.45,3.31,3.5,5.82,6.13,7.52,2.63,1.71,5.72,2.56,9.25,2.56,1.92,0,3.7-.27,5.35-.81,1.65-.54,3.12-1.31,4.42-2.31,1.3-1,2.39-2.24,3.26-3.71.87-1.47,1.48-3.13,1.84-4.99h13.88c-.42,3.26-1.39,6.33-2.9,9.21-1.51,2.88-3.52,5.43-6.02,7.66-2.5,2.23-5.44,3.98-8.8,5.23s-7.14,1.89-11.3,1.89Z"/><path class="ink" d="M252.83,99.8c-5.54,0-10.38-1.02-14.51-3.05-4.13-2.04-7.34-4.89-9.64-8.56-2.29-3.67-3.44-7.93-3.44-12.78V31.92h13.66v42.36c0,2.61.58,4.92,1.73,6.94,1.15,2.02,2.78,3.61,4.87,4.76,2.1,1.15,4.54,1.73,7.32,1.73s5.26-.58,7.34-1.73c2.08-1.15,3.7-2.74,4.85-4.76,1.15-2.02,1.73-4.33,1.73-6.94V31.92h13.7v43.48c0,4.85-1.15,9.11-3.44,12.78-2.29,3.67-5.51,6.52-9.66,8.56-4.15,2.04-8.99,3.05-14.53,3.05Z"/><path class="ink" d="M289.26,43.42v-11.5h54.62v11.5h-20.39v55.43h-13.75v-55.43h-20.48Z"/><path class="ink" d="M352.78,98.86V31.92h15.14l21.25,33.96c.96,1.59,1.98,3.36,3.08,5.32,1.09,1.96,2.22,4.14,3.37,6.54,1.15,2.4,2.3,5,3.44,7.82l-1.48.81c-.18-2.4-.34-4.98-.49-7.75-.15-2.77-.27-5.43-.36-7.97-.09-2.54-.13-4.67-.13-6.38V31.92h13.97v66.93h-15.18l-19.27-30.77c-1.29-2.1-2.54-4.21-3.75-6.36-1.21-2.14-2.49-4.53-3.82-7.17-1.33-2.63-2.88-5.71-4.65-9.21l1.89-.36c.18,3.26.35,6.37.52,9.32.16,2.95.29,5.61.38,7.97.09,2.37.13,4.28.13,5.75v30.82h-14.02Z"/><path class="ink" d="M435.89,31.92v66.93h-13.75V31.92h13.75Z"/><path class="ink" d="M447.52,98.86V31.92h15.14l21.25,33.96c.96,1.59,1.98,3.36,3.08,5.32,1.09,1.96,2.22,4.14,3.37,6.54,1.15,2.4,2.3,5,3.44,7.82l-1.48.81c-.18-2.4-.34-4.98-.49-7.75-.15-2.77-.27-5.43-.36-7.97-.09-2.54-.13-4.67-.13-6.38V31.92h13.97v66.93h-15.18l-19.27-30.77c-1.29-2.1-2.54-4.21-3.75-6.36-1.21-2.14-2.49-4.53-3.82-7.17-1.33-2.63-2.88-5.71-4.65-9.21l1.89-.36c.18,3.26.35,6.37.52,9.32.16,2.95.29,5.61.38,7.97.09,2.37.13,4.28.13,5.75v30.82h-14.02Z"/><path class="ink" d="M516.88,98.86V31.92h45.55v11.5h-31.8v15.99h29.38v11.28h-29.38v16.67h31.85v11.5h-45.6Z"/></g></svg>`;

export default {
  async fetch(request, env) {
    const settings = readSettings(env);
    const url = new URL(request.url);

    if (settings.token && url.searchParams.has(BYPASS_PARAM)) {
      return bypassLink(url, settings.token);
    }
    if (isBypassed(request, settings.token)) {
      return fetch(request);
    }
    if (settings.on) {
      return maintenance(request, url, settings, "planned");
    }
    const paused = await consolePause(settings.statusUrl, url.hostname);
    if (paused) {
      return maintenance(request, url, settings, "planned", paused.message);
    }
    let response;
    try {
      response = await fetch(request);
    } catch (_error) {
      return maintenance(request, url, settings, "unreachable");
    }
    if (UNREACHABLE.has(response.status)) {
      return maintenance(request, url, settings, "unreachable");
    }
    return response;
  },
};

function readSettings(env) {
  const e = env || {};
  const token = typeof e.BYPASS_TOKEN === "string" && e.BYPASS_TOKEN.length >= MIN_TOKEN_LENGTH ? e.BYPASS_TOKEN : "";
  return {
    on: String(e.MAINTENANCE || "").trim().toLowerCase() === "on",
    token,
    retryPlanned: seconds(e.RETRY_AFTER_SECONDS, 900),
    retryAuto: seconds(e.AUTO_RETRY_AFTER_SECONDS, 60),
    eta: String(e.MAINT_ETA || "").trim().slice(0, 80) || "about 15 minutes",
    orgNames: parseOrgNames(e.ORG_NAMES),
    statusUrl: String(e.STATUS_URL || "").trim(),
  };
}

async function consolePause(statusUrl, hostname) {
  if (!statusUrl) return null;
  const now = Date.now();
  if (statusCache.url !== statusUrl) statusCache = { url: statusUrl, checked: 0, good: 0, sites: {} };
  if (now - statusCache.checked >= STATUS_SECONDS * 1000) {
    statusCache.checked = now;
    try {
      const response = await fetch(statusUrl, {
        headers: { Accept: "application/json" },
        signal: AbortSignal.timeout(STATUS_TIMEOUT_MS),
        cf: { cacheTtl: STATUS_SECONDS, cacheEverything: true },
      });
      const data = response.ok ? await response.json() : null;
      if (!data || typeof data.sites !== "object" || !data.sites) throw new Error("bad status");
      statusCache.sites = data.sites;
      statusCache.good = now;
    } catch (_error) {
      if (now - statusCache.good > STATUS_KEEP_SECONDS * 1000) statusCache.sites = {};
    }
  }
  const entry = Object.prototype.hasOwnProperty.call(statusCache.sites, hostname.toLowerCase())
    ? statusCache.sites[hostname.toLowerCase()] : null;
  if (!entry || typeof entry !== "object") return null;
  return { message: String(entry.message || "").trim().slice(0, 200) };
}

function seconds(value, fallback) {
  const text = String(value === undefined || value === null ? "" : value).trim();
  if (!/^\d{1,6}$/.test(text)) return fallback;
  const n = Number(text);
  return n > 0 ? n : fallback;
}

function parseOrgNames(value) {
  const names = {};
  String(value || "")
    .split(/[,\n]/)
    .forEach((pair) => {
      const at = pair.indexOf("=");
      if (at < 1) return;
      const code = pair.slice(0, at).trim().toLowerCase();
      const name = pair.slice(at + 1).trim().slice(0, 60);
      if (/^[a-z0-9-]+$/.test(code) && name) names[code] = name;
    });
  return names;
}

// Compares every character so the time taken doesn't hint at how much of a
// guess was right.
function sameToken(given, token) {
  if (!token || typeof given !== "string" || given.length !== token.length) return false;
  let diff = 0;
  for (let i = 0; i < token.length; i += 1) diff |= given.charCodeAt(i) ^ token.charCodeAt(i);
  return diff === 0;
}

function cookieValue(request, name) {
  const header = request.headers.get("Cookie") || "";
  for (const part of header.split(";")) {
    const at = part.indexOf("=");
    if (at > 0 && part.slice(0, at).trim() === name) return part.slice(at + 1).trim();
  }
  return "";
}

function isBypassed(request, token) {
  if (!token) return false;
  return sameToken(request.headers.get(BYPASS_HEADER) || "", token) || sameToken(cookieValue(request, BYPASS_COOKIE), token);
}

// Opening ?maint_bypass=<token> once lets this browser through for 12 hours.
// The page then reloads without the token in the address bar (in the browser,
// not with a redirect).
function bypassLink(url, token) {
  const ok = sameToken(url.searchParams.get(BYPASS_PARAM) || "", token);
  url.searchParams.delete(BYPASS_PARAM);
  const target = url.pathname + url.search + url.hash;
  const headers = new Headers({
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex",
    "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'",
  });
  if (ok) {
    headers.append("Set-Cookie", `${BYPASS_COOKIE}=${token}; Path=/; Max-Age=${BYPASS_SECONDS}; Secure; HttpOnly; SameSite=Lax`);
  }
  const note = ok ? "Maintenance bypass is on for this browser for 12 hours." : "That bypass link isn't right.";
  const body = `<!doctype html><meta charset="utf-8"><title>${note}</title><p>${note}</p><script>location.replace(${JSON.stringify(target)})</script>`;
  return new Response(body, { status: ok ? 200 : 403, headers });
}

function orgName(url, names) {
  const labels = url.hostname.toLowerCase().split(".");
  if (labels.length < 3 || /^\d+$/.test(labels[labels.length - 1]) || url.hostname.startsWith("[")) return "";
  const code = labels[0];
  if (code === "www" || code === "admin") return "";
  if (names[code]) return names[code];
  return code.split("-").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
}

function wantsJson(request, url) {
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) return true;
  const accept = (request.headers.get("Accept") || "").toLowerCase();
  let json = -1;
  let html = -1;
  for (const part of accept.split(",")) {
    const [type, ...params] = part.trim().split(";");
    const qParam = params.map((p) => p.trim()).find((p) => p.startsWith("q="));
    const q = qParam ? Number(qParam.slice(2)) || 0 : 1;
    if (type === "application/json" || type.endsWith("+json")) json = Math.max(json, q);
    if (type === "text/html") html = Math.max(html, q);
  }
  return json > 0 && json >= html;
}

function messageFor(kind, org, eta, note) {
  const site = org || "This site";
  if (kind === "planned" && note) return `${site} is down for scheduled maintenance. ${note}`;
  return kind === "planned"
    ? `${site} is down for scheduled maintenance. It should be back in ${eta}.`
    : `${site} is taking a short break and should be back shortly.`;
}

function maintenance(request, url, settings, kind, note = "") {
  const retry = kind === "planned" ? settings.retryPlanned : settings.retryAuto;
  const org = orgName(url, settings.orgNames);
  const message = messageFor(kind, org, settings.eta, note);
  const headers = new Headers({
    "Cache-Control": "no-store",
    "Retry-After": String(retry),
    "X-Robots-Tag": "noindex",
    "Referrer-Policy": "no-referrer",
  });
  let body;
  if (wantsJson(request, url)) {
    headers.set("Content-Type", "application/json; charset=utf-8");
    // "error" is what the CutNine app shows when a request fails.
    body = JSON.stringify({ maintenance: true, message, error: message, retryAfterSeconds: retry });
  } else {
    headers.set("Content-Type", "text/html; charset=utf-8");
    headers.set("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'");
    body = page({ kind, org, eta: settings.eta, retry, note });
  }
  return new Response(request.method === "HEAD" ? null : body, { status: 503, headers });
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

function page({ kind, org, eta, retry, note }) {
  const planned = kind === "planned";
  const name = escapeHtml(org || "CutNine");
  const title = planned ? `${name} is down for maintenance` : `${name} will be right back`;
  const badge = planned ? "Scheduled Maintenance" : "Back shortly";
  const lead = planned && note
    ? `We're making some improvements. ${escapeHtml(note)}`
    : planned
    ? `We're making some improvements. ${name} should be back in <strong>${escapeHtml(eta)}</strong>.`
    : `${name} can't be reached for a moment, usually because it's restarting. It should be back in a minute or two.`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<meta name="color-scheme" content="light dark">
<title>${title}</title>
<style>
  :root {
    --bg: #f8fafc;
    --card: #ffffff;
    --text: #0f172a;
    --muted: #475569;
    --line: #e2e8f0;
    --ink: #0f172a;
    --accent: #f97316;
    --accent-2: #ef4444;
    --accent-3: #facc15;
    --on-accent: #1a0f0c;
    --badge: #c2410c;
    --ok: #15803d;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #0b1220;
      --card: #111a2e;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --line: #1f2a44;
      --ink: #ffffff;
      --badge: #fb923c;
      --ok: #34d399;
    }
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; }
  body {
    margin: 0;
    display: grid;
    place-items: center;
    padding: 24px 16px;
    background:
      radial-gradient(60rem 30rem at 50% -10%, color-mix(in srgb, var(--accent) 14%, transparent), transparent 70%),
      var(--bg);
    color: var(--text);
    font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  }
  main {
    width: min(480px, 100%);
    padding: 32px 28px 28px;
    border: 1px solid var(--line);
    border-top: 3px solid transparent;
    border-image: linear-gradient(90deg, var(--accent-2), var(--accent), var(--accent-3)) 1;
    background: var(--card);
    box-shadow: 0 20px 50px -24px rgba(15, 23, 42, 0.35);
  }
  .logo { display: block; width: 150px; height: auto; margin-bottom: 24px; }
  .logo .ink { fill: var(--ink); }
  .badge {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 4px 12px;
    border-radius: 999px;
    background: color-mix(in srgb, var(--accent) 16%, transparent);
    color: var(--badge);
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 0.02em;
  }
  .badge::before {
    content: "";
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: currentColor;
    animation: pulse 1.6s ease-in-out infinite;
  }
  h1 { margin: 14px 0 8px; font-size: clamp(24px, 6vw, 30px); line-height: 1.2; }
  p { margin: 0 0 14px; color: var(--muted); }
  p strong { color: var(--text); }
  .safe {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    margin: 18px 0 22px;
    padding: 12px 14px;
    border-left: 3px solid var(--ok);
    background: color-mix(in srgb, var(--ok) 10%, transparent);
    color: var(--text);
    font-size: 15px;
  }
  .safe svg { flex: none; width: 20px; height: 20px; margin-top: 2px; color: var(--ok); }
  button {
    width: 100%;
    height: 50px;
    border: 0;
    background: linear-gradient(90deg, var(--accent-3), var(--accent));
    color: var(--on-accent);
    font: 700 17px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    cursor: pointer;
  }
  button:focus-visible { outline: 3px solid var(--text); outline-offset: 3px; }
  .auto { margin: 12px 0 0; font-size: 13px; text-align: center; }
  footer { margin-top: 22px; padding-top: 14px; border-top: 1px solid var(--line); font-size: 13px; color: var(--muted); }
  @keyframes pulse { 50% { opacity: 0.35; } }
  @media (prefers-reduced-motion: reduce) { .badge::before { animation: none; } }
</style>
</head>
<body>
<main>
  ${LOGO}
  <span class="badge">${badge}</span>
  <h1>${title}</h1>
  <p>${lead}</p>
  <div class="safe" role="note">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6l8-3z"/><path d="M8.5 12l2.5 2.5 4.5-5"/></svg>
    <span>Your account, players and team information are safe. Nothing is lost while we're away.</span>
  </div>
  <button type="button" id="retry">Try again</button>
  <p class="auto" id="auto" aria-live="polite"></p>
  <footer>Questions? Contact your coach or club.</footer>
</main>
<script>
  (function () {
    var wait = ${Math.min(retry, 900)};
    var auto = document.getElementById("auto");
    document.getElementById("retry").addEventListener("click", function () { location.reload(); });
    function tick() {
      if (wait <= 0) { location.reload(); return; }
      var m = Math.floor(wait / 60), s = wait % 60;
      auto.textContent = "Trying again automatically in " + (m ? m + " min " : "") + s + " s.";
      wait -= 1;
      setTimeout(tick, 1000);
    }
    tick();
  })();
</script>
</body>
</html>`;
}
