// Tests for ops/maintenance-worker.js. Run with: node --test tests/maintenance_worker.test.mjs
import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import worker from "../ops/maintenance-worker.js";

const TOKEN = "s3cret-bypass-token-123";
let origin;
let calls;

beforeEach(() => {
  calls = [];
  origin = () => new Response("app page", { status: 200, headers: { "Content-Type": "text/html" } });
  globalThis.fetch = async (request) => {
    calls.push(request);
    return origin(request);
  };
});

function req(path, init = {}) {
  return new Request(`https://alpha.cutnine.app${path}`, init);
}

test("off: passes everything through untouched", async () => {
  const res = await worker.fetch(req("/"), {});
  assert.equal(res.status, 200);
  assert.equal(await res.text(), "app page");
  assert.equal(calls.length, 1);
  origin = () => new Response('{"error":"nope"}', { status: 503 });
  assert.equal((await worker.fetch(req("/api/x"), {})).status, 503, "the app's own errors aren't replaced");
  assert.equal(await (await worker.fetch(req("/api/x"), {})).text(), '{"error":"nope"}');
});

test("planned: HTML page in place, never a redirect", async () => {
  const env = { MAINTENANCE: "on", MAINT_ETA: "about an hour", ORG_NAMES: "alpha=Alpha Softball" };
  const res = await worker.fetch(req("/roster?x=1", { headers: { Accept: "text/html,*/*;q=0.8" } }), env);
  assert.equal(res.status, 503);
  assert.equal(res.headers.get("Location"), null);
  assert.equal(res.headers.get("Cache-Control"), "no-store");
  assert.equal(res.headers.get("Retry-After"), "900");
  assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
  const html = await res.text();
  assert.ok(html.length > 1024);
  for (const piece of ["<style>", "<svg", "<script>", "Scheduled Maintenance", "about an hour", "Alpha Softball", "location.reload()", "prefers-color-scheme: dark", "are safe"]) {
    assert.ok(html.includes(piece), piece);
  }
  assert.doesNotMatch(html, /\b(?:src|href)=|url\((?!#)|@import|https?:\/\/(?!www\.w3\.org\/2000\/svg)/, "nothing loads from anywhere else");
  assert.equal(calls.length, 0, "the Mac mini isn't asked");
});

test("planned: JSON for /api and for JSON-preferring Accept", async () => {
  const env = { MAINTENANCE: "ON", RETRY_AFTER_SECONDS: "600" };
  for (const r of [req("/api/players"), req("/api"), req("/roster", { headers: { Accept: "application/json" } }), req("/x", { headers: { Accept: "application/json, text/html;q=0.5" } })]) {
    const res = await worker.fetch(r, env);
    assert.equal(res.status, 503);
    assert.equal(res.headers.get("Content-Type"), "application/json; charset=utf-8");
    assert.equal(res.headers.get("Retry-After"), "600");
    const body = await res.json();
    assert.equal(body.maintenance, true);
    assert.equal(body.retryAfterSeconds, 600);
    assert.match(body.message, /Alpha is down for scheduled maintenance/);
    assert.equal(body.error, body.message, "the app shows error");
  }
  const browser = await worker.fetch(req("/apiary", { headers: { Accept: "text/html, application/json;q=0.9" } }), env);
  assert.equal(browser.headers.get("Content-Type"), "text/html; charset=utf-8");
});

test("HEAD gets the headers and an empty body", async () => {
  const res = await worker.fetch(req("/", { method: "HEAD" }), { MAINTENANCE: "on" });
  assert.equal(res.status, 503);
  assert.equal(res.headers.get("Content-Type"), "text/html; charset=utf-8");
  assert.equal(await res.text(), "");
});

test("bad settings fall back to the defaults", async () => {
  const res = await worker.fetch(req("/"), { MAINTENANCE: "on", RETRY_AFTER_SECONDS: "soon", MAINT_ETA: "   " });
  assert.equal(res.headers.get("Retry-After"), "900");
  assert.match(await res.text(), /about 15 minutes/);
  const html = await (await worker.fetch(req("/"), { MAINTENANCE: "on", MAINT_ETA: "<b>2 hours</b>", ORG_NAMES: "alpha=<i>A</i>" })).text();
  assert.ok(!html.includes("<b>2 hours") && html.includes("&lt;b&gt;2 hours"), "text from settings is escaped");
  assert.ok(html.includes("&lt;i&gt;A"));
});

test("automatic when the Mac mini doesn't answer", async () => {
  for (const status of [502, 504, 530, 522]) {
    origin = () => new Response("cloudflare error", { status });
    const res = await worker.fetch(req("/"), {});
    assert.equal(res.status, 503, String(status));
    assert.equal(res.headers.get("Retry-After"), "60");
    const html = await res.text();
    assert.ok(html.includes("Back shortly") && !html.includes("Scheduled Maintenance"));
  }
  origin = () => {
    throw new TypeError("network down");
  };
  const res = await worker.fetch(req("/api/messages"), { AUTO_RETRY_AFTER_SECONDS: "30" });
  assert.equal(res.status, 503);
  assert.equal(res.headers.get("Retry-After"), "30");
  assert.match((await res.json()).message, /short break/);
  origin = () => new Response("not found", { status: 404 });
  assert.equal((await worker.fetch(req("/nope"), {})).status, 404);
});

test("bypass by header or cookie while it's on", async () => {
  const env = { MAINTENANCE: "on", BYPASS_TOKEN: TOKEN };
  assert.equal((await worker.fetch(req("/", { headers: { "X-Maintenance-Bypass": TOKEN } }), env)).status, 200);
  assert.equal((await worker.fetch(req("/", { headers: { Cookie: `a=1; maint_bypass=${TOKEN}` } }), env)).status, 200);
  assert.equal((await worker.fetch(req("/", { headers: { "X-Maintenance-Bypass": TOKEN + "x" } }), env)).status, 503);
  assert.equal((await worker.fetch(req("/", { headers: { Cookie: "maint_bypass=wrong" } }), env)).status, 503);
  const weak = { MAINTENANCE: "on", BYPASS_TOKEN: "short" };
  assert.equal((await worker.fetch(req("/", { headers: { "X-Maintenance-Bypass": "short" } }), weak)).status, 503, "a short token is ignored");
  origin = () => new Response("down", { status: 530 });
  assert.equal((await worker.fetch(req("/", { headers: { "X-Maintenance-Bypass": TOKEN } }), env)).status, 530, "bypass shows the real answer");
});

test("bypass link sets the cookie and drops the token from the address", async () => {
  const env = { MAINTENANCE: "on", BYPASS_TOKEN: TOKEN };
  const res = await worker.fetch(req(`/roster?maint_bypass=${TOKEN}&tab=2`), env);
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("Location"), null);
  const cookie = res.headers.get("Set-Cookie");
  assert.match(cookie, new RegExp(`^maint_bypass=${TOKEN};`));
  for (const flag of ["Secure", "HttpOnly", "SameSite=Lax", "Max-Age=43200"]) assert.ok(cookie.includes(flag), flag);
  const html = await res.text();
  assert.ok(html.includes('location.replace("/roster?tab=2")'));
  assert.ok(!html.includes(TOKEN));
  const bad = await worker.fetch(req("/?maint_bypass=guess"), env);
  assert.equal(bad.status, 403);
  assert.equal(bad.headers.get("Set-Cookie"), null);
  const noToken = await worker.fetch(req("/?maint_bypass=guess"), { MAINTENANCE: "on" });
  assert.equal(noToken.status, 503, "without a token set, the link does nothing");
});

test("names the organization from its address", async () => {
  const on = { MAINTENANCE: "on" };
  const names = async (host) => (await (await worker.fetch(new Request(`https://${host}/api/x`), on)).json()).message;
  assert.match(await names("bay-rays.cutnine.app"), /^Bay Rays is down/);
  assert.match(await names("cutnine.app"), /^This site is down/);
  assert.match(await names("admin.cutnine.app"), /^This site is down/);
  assert.match(await names("127.0.0.1:8788"), /^This site is down/);
  assert.match(await names("[::1]:8788"), /^This site is down/);
});

function withConsole(answer) {
  const statusCalls = [];
  const appFetch = globalThis.fetch;
  globalThis.fetch = async (input, init) => {
    if (typeof input === "string") {
      statusCalls.push(input);
      return answer(input, init);
    }
    return appFetch(input, init);
  };
  return statusCalls;
}

function statusJson(sites) {
  return () => new Response(JSON.stringify({ version: 1, sites }), { headers: { "Content-Type": "application/json" } });
}

test("Host Console: a paused address shows the planned page with its message", async () => {
  const env = { STATUS_URL: "https://admin.cutnine.app/maintenance.json?t=paused" };
  const statusCalls = withConsole(statusJson({ "alpha.cutnine.app": { message: "Back by 9 pm <tonight>." } }));
  const res = await worker.fetch(req("/", { headers: { Accept: "text/html" } }), env);
  assert.equal(res.status, 503);
  const html = await res.text();
  assert.ok(html.includes("Scheduled Maintenance"));
  assert.ok(html.includes("Back by 9 pm &lt;tonight&gt;."), "the console's message is shown, escaped");
  assert.ok(!html.includes("about 15 minutes"));
  assert.equal(calls.length, 0, "the app isn't asked");
  const api = await (await worker.fetch(req("/api/x"), env)).json();
  assert.equal(api.message, "Alpha is down for scheduled maintenance. Back by 9 pm <tonight>.");
  assert.equal(statusCalls.length, 1, "the status is read once, then reused");
  assert.equal(statusCalls[0], env.STATUS_URL);
});

test("Host Console: other addresses, no message, and a console that can't be reached", async () => {
  const env = { STATUS_URL: "https://admin.cutnine.app/maintenance.json?t=other" };
  withConsole(statusJson({ "rays.cutnine.app": { message: "" } }));
  assert.equal((await worker.fetch(req("/"), env)).status, 200, "only the paused address is affected");
  const rays = await worker.fetch(new Request("https://rays.cutnine.app/", { headers: { Accept: "text/html" } }), env);
  assert.equal(rays.status, 503);
  assert.ok((await rays.text()).includes("about 15 minutes"), "without a message the ETA shows");

  const downEnv = { STATUS_URL: "https://admin.cutnine.app/maintenance.json?t=down" };
  withConsole(() => { throw new TypeError("connection refused"); });
  assert.equal((await worker.fetch(req("/"), downEnv)).status, 200, "an unreachable console doesn't block the site");

  const badEnv = { STATUS_URL: "https://admin.cutnine.app/maintenance.json?t=bad" };
  withConsole(() => new Response("<html>sign in</html>", { status: 200 }));
  assert.equal((await worker.fetch(req("/"), badEnv)).status, 200, "an answer that isn't the status is ignored");
});

test("Host Console: the bypass still gets through", async () => {
  const env = { BYPASS_TOKEN: TOKEN, STATUS_URL: "https://admin.cutnine.app/maintenance.json?t=bypass" };
  const statusCalls = withConsole(statusJson({ "alpha.cutnine.app": { message: "" } }));
  const res = await worker.fetch(req("/", { headers: { "X-Maintenance-Bypass": TOKEN } }), env);
  assert.equal(res.status, 200);
  assert.equal(statusCalls.length, 0);
});
