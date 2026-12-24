#!/usr/bin/env python3
"""The CutNine Host Console: one web page for every organization on this computer.

    python3 host_console.py

It listens on http://127.0.0.1:8760 (CUTNINE_CONSOLE_PORT changes the port)
and keeps organizations under ~/CutNine (CUTNINE_HOST_HOME changes that). To
reach it from elsewhere, publish it through the host's Cloudflare tunnel as
admin.cutnine.app behind Cloudflare Access; never open the port to the
internet directly.

The first time it starts it prints a setup code. Open the page, type the code,
and choose the administrator username and password.

Organizations keep running when the console stops, and the console picks them
up again when it starts.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import host_ops
import instance_config

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static" / "host-console"
STATIC_FILES = {
    "/": (STATIC / "index.html", "text/html; charset=utf-8"),
    "/console.js": (STATIC / "console.js", "text/javascript; charset=utf-8"),
    "/console.css": (STATIC / "console.css", "text/css; charset=utf-8"),
    "/logo.svg": (ROOT / "static" / "cutnine-logo-light.svg", "image/svg+xml"),
}
SESSION_COOKIE = "cutnine_console"
SESSION_IDLE = 30 * 60
SESSION_MAX = 12 * 60 * 60
LOGIN_MAX_FAILURES = 10
LOGIN_WINDOW = 5 * 60
LOGIN_BLOCK = 5 * 60
MIN_PASSWORD = 10
PBKDF2_ITERATIONS = 600_000
MAX_BODY = 64 * 1024
CSRF_HEADER = "X-Console"
# host_cli.py signs in by reading this file, which only the console's own user
# can read. A new token is written each time the console starts.
TERMINAL_TOKEN_FILE = "terminal.token"
TERMINAL_HEADER = "X-Console-Terminal"
TERMINAL_USER = "Terminal"
SECURITY_HEADERS = [
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("X-Frame-Options", "DENY"),
    ("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
]


def hash_password(password: str) -> dict:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return {"algo": "pbkdf2_sha256", "iterations": PBKDF2_ITERATIONS,
            "salt": base64.b64encode(salt).decode(), "hash": base64.b64encode(digest).decode()}


def verify_password(password: str, record: object) -> bool:
    if not isinstance(record, dict) or not isinstance(password, str):
        return False
    try:
        salt = base64.b64decode(record["salt"])
        expected = base64.b64decode(record["hash"])
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(record["iterations"]))
    except (KeyError, ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, expected)


class Auth:
    """The administrator account, sessions and the sign-in lockout."""

    def __init__(self, console: host_ops.Console):
        self.console = console
        self.lock = threading.Lock()
        self.sessions: dict[str, dict] = {}
        self.failures: dict[str, list[float]] = {}
        self.blocked: dict[str, float] = {}
        self.setup_code = "" if self.account() else "-".join(secrets.token_hex(2) for _ in range(3))

    def account(self) -> dict | None:
        admin = self.console.config.get("admin")
        return admin if isinstance(admin, dict) and admin.get("username") else None

    def setup(self, code: str, username: str, password: str) -> str:
        with self.lock:
            if self.account():
                raise host_ops.OpError("The administrator account is already set up. Sign in instead.")
            if not self.setup_code or not hmac.compare_digest(str(code).strip().lower(), self.setup_code):
                raise host_ops.OpError("That setup code isn't right. It's printed where the console was started.")
            username = str(username or "").strip()
            if not 3 <= len(username) <= 40 or not username.replace(".", "").replace("_", "").replace("-", "").isalnum():
                raise host_ops.OpError("Use 3 to 40 letters, numbers, dots, dashes or underscores for the username.")
            self._check_password(password, username)
            self.console.config["admin"] = {"username": username, "password": hash_password(password)}
            self.console.save()
            self.setup_code = ""
        self.console.log("Set up the administrator account", who=username)
        return self._new_session(username)

    @staticmethod
    def _check_password(password: str, username: str) -> None:
        if not isinstance(password, str) or len(password) < MIN_PASSWORD:
            raise host_ops.OpError(f"Use at least {MIN_PASSWORD} characters for the password.")
        if len(password) > 128:
            raise host_ops.OpError("Use 128 characters or fewer for the password.")
        if password.strip().lower() in (username.lower(), "password", "cutnine", "1234567890"):
            raise host_ops.OpError("Choose a password that's harder to guess.")

    def login(self, client: str, username: str, password: str) -> str:
        now = time.time()
        with self.lock:
            if self.blocked.get(client, 0) > now:
                raise host_ops.OpError("Too many wrong tries. Wait five minutes, then try again.")
        account = self.account()
        ok = bool(account) and hmac.compare_digest(str(username or "").strip().lower(), account["username"].lower()) \
            and verify_password(password, account.get("password"))
        if not ok:
            with self.lock:
                tries = [t for t in self.failures.get(client, []) if now - t < LOGIN_WINDOW] + [now]
                self.failures[client] = tries
                if len(tries) >= LOGIN_MAX_FAILURES:
                    self.blocked[client] = now + LOGIN_BLOCK
                    self.failures.pop(client, None)
            raise host_ops.OpError("That username and password don't match.")
        with self.lock:
            self.failures.pop(client, None)
        return self._new_session(account["username"])

    def change_password(self, username: str, current: str, new: str) -> None:
        account = self.account()
        if not account or not verify_password(current, account.get("password")):
            raise host_ops.OpError("Your current password isn't right.")
        self._check_password(new, username)
        account["password"] = hash_password(new)
        self.console.save()
        with self.lock:
            self.sessions = {k: v for k, v in self.sessions.items() if v["user"] != username}
        self.console.log("Changed the administrator password", who=username)

    def set_account(self, username: str, password: str, who: str) -> None:
        """Replace the administrator sign-in (from Terminal, when it's forgotten)."""
        username = str(username or "").strip()
        if not 3 <= len(username) <= 40 or not username.replace(".", "").replace("_", "").replace("-", "").isalnum():
            raise host_ops.OpError("Use 3 to 40 letters, numbers, dots, dashes or underscores for the username.")
        self._check_password(password, username)
        with self.lock:
            self.console.config["admin"] = {"username": username, "password": hash_password(password)}
            self.console.save()
            self.sessions.clear()
            self.setup_code = ""
        self.console.log(f"Set the administrator sign-in to {username}", who=who)

    def _new_session(self, username: str) -> str:
        token = secrets.token_urlsafe(32)
        with self.lock:
            self.sessions[token] = {"user": username, "created": time.time(), "seen": time.time()}
        return token

    def user(self, token: str | None) -> str | None:
        if not token:
            return None
        now = time.time()
        with self.lock:
            session = self.sessions.get(token)
            if not session:
                return None
            if now - session["seen"] > SESSION_IDLE or now - session["created"] > SESSION_MAX:
                self.sessions.pop(token, None)
                return None
            session["seen"] = now
            return session["user"]

    def logout(self, token: str | None) -> None:
        with self.lock:
            self.sessions.pop(token or "", None)


class Handler(BaseHTTPRequestHandler):
    server_version = "CutNineHostConsole"
    protocol_version = "HTTP/1.1"

    @property
    def console(self) -> host_ops.Console:
        return self.server.console  # type: ignore[attr-defined]

    @property
    def auth(self) -> Auth:
        return self.server.auth  # type: ignore[attr-defined]

    def log_message(self, fmt: str, *args) -> None:  # quieter than the default
        if os.environ.get("CUTNINE_CONSOLE_DEBUG"):
            super().log_message(fmt, *args)

    # -- helpers ----------------------------------------------------------------
    def client(self) -> str:
        address = self.client_address[0]
        if address in ("127.0.0.1", "::1"):
            forwarded = self.headers.get("CF-Connecting-IP") or (self.headers.get("X-Forwarded-For") or "").split(",")[0]
            return forwarded.strip() or address
        return address

    def token(self) -> str | None:
        for part in (self.headers.get("Cookie") or "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == SESSION_COOKIE:
                return value
        return None

    def current_user(self) -> str | None:
        """The signed-in administrator, or Terminal for host_cli.py on this computer."""
        given = self.headers.get(TERMINAL_HEADER)
        if given is not None:
            local = self.client_address[0] in ("127.0.0.1", "::1") and not self.headers.get("CF-Connecting-IP")
            token = self.server.terminal_token  # type: ignore[attr-defined]
            return TERMINAL_USER if local and token and hmac.compare_digest(given, token) else None
        return self.auth.user(self.token())

    def secure(self) -> bool:
        return self.headers.get("X-Forwarded-Proto", "").lower() == "https" or os.environ.get("CUTNINE_CONSOLE_HTTPS") == "1"

    def cookie(self, value: str, max_age: int) -> str:
        parts = [f"{SESSION_COOKIE}={value}", "Path=/", "HttpOnly", "SameSite=Strict", f"Max-Age={max_age}"]
        if self.secure():
            parts.append("Secure")
        return "; ".join(parts)

    def send(self, status: int, body: bytes, content_type: str, headers: list[tuple[str, str]] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in SECURITY_HEADERS + (headers or []):
            self.send_header(name, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, status: int, payload: object, headers: list[tuple[str, str]] | None = None) -> None:
        self.send(status, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8", headers)

    def error(self, status: int, message: str) -> None:
        self.json(status, {"error": message})

    def body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            self.close_connection = True
            raise host_ops.OpError("That request is too large.")
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise host_ops.OpError("That request wasn't understood.") from exc
        if not isinstance(data, dict):
            raise host_ops.OpError("That request wasn't understood.")
        return data

    def same_origin(self) -> bool:
        if self.headers.get(CSRF_HEADER) != "1":
            return False
        origin = self.headers.get("Origin")
        if not origin:
            return True
        return urlparse(origin).netloc == (self.headers.get("Host") or "")

    # -- GET ------------------------------------------------------------------------
    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in STATIC_FILES:
            file, kind = STATIC_FILES[path]
            try:
                self.send(200, file.read_bytes(), kind)
            except OSError:
                self.error(404, "Not found")
            return
        if path == "/maintenance.json":
            self.json(200, self.console.maintenance_status())
            return
        if path == "/api/session":
            user = self.auth.user(self.token())
            self.json(200, {"signed_in": bool(user), "username": user or "", "setup_needed": not self.auth.account()})
            return
        user = self.current_user()
        if not path.startswith("/api/"):
            self.error(404, "Not found")
            return
        if not user:
            self.error(401, "Sign in first.")
            return
        try:
            self.get_api(path, parse_qs(urlparse(self.path).query))
        except host_ops.OpError as exc:
            self.error(400, str(exc))

    def get_api(self, path: str, query: dict) -> None:
        parts = [unquote(p) for p in path.strip("/").split("/")]
        if path == "/api/state":
            self.json(200, self.console.state())
        elif path == "/api/check":
            code = (query.get("code") or [""])[0]
            port = (query.get("port") or [""])[0]
            org = self.console.org(query["org"][0]) if query.get("org") else None
            self.json(200, {"code": self.console.code_problem(code) if code else "",
                            "port": self.console.port_problem(port, org) if port else ""})
        elif len(parts) == 3 and parts[1] == "jobs":
            self.json(200, self.console.job_view(parts[2]))
        elif len(parts) == 3 and parts[1] == "orgs":
            self.json(200, self.console.org_details(parts[2]))
        elif len(parts) == 4 and parts[1] == "orgs" and parts[3] == "log":
            org = self.console.org(parts[2])
            path = self.console.log_path(org)
            body = path.read_bytes() if path.is_file() else b"Nothing logged yet.\n"
            self.send(200, body, "text/plain; charset=utf-8",
                      [("Content-Disposition", f'attachment; filename="{org["code"]}-log.txt"')])
        elif len(parts) == 4 and parts[1] == "orgs" and parts[3] == "archive.zip":
            org = self.console.org(parts[2])
            if not org.get("archived"):
                raise host_ops.OpError("Only archived organizations can be downloaded this way.")
            out = self.console.archive_zip(org)
            body = out.read_bytes()
            out.unlink(missing_ok=True)
            self.send(200, body, "application/zip", [("Content-Disposition", f'attachment; filename="{org["code"]}-archive.zip"')])
        else:
            self.error(404, "Not found")

    # -- POST ------------------------------------------------------------------------
    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if not self.same_origin():
            self.close_connection = True
            self.error(403, "This request didn't come from the console page.")
            return
        try:
            data = self.body()
            if path == "/api/login":
                token = self.auth.login(self.client(), data.get("username"), data.get("password"))
                self.json(200, {"ok": True}, [("Set-Cookie", self.cookie(token, host_console_max_age()))])
                return
            if path == "/api/setup":
                token = self.auth.setup(data.get("code"), data.get("username"), data.get("password"))
                self.json(200, {"ok": True}, [("Set-Cookie", self.cookie(token, host_console_max_age()))])
                return
            if path == "/api/logout":
                self.auth.logout(self.token())
                self.json(200, {"ok": True}, [("Set-Cookie", self.cookie("", 0))])
                return
            user = self.current_user()
            if not user:
                self.error(401, "Sign in first.")
                return
            self.json(200, self.post_api(path, data, user) or {"ok": True})
        except host_ops.OpError as exc:
            self.error(400, str(exc))
        except Exception as exc:  # noqa: BLE001 - tell the page, keep serving
            self.error(500, f"Something went wrong: {exc}")

    def post_api(self, path: str, data: dict, user: str) -> dict | None:
        c = self.console
        parts = [unquote(p) for p in path.strip("/").split("/")]
        if path == "/api/orgs":
            return {"job": c.onboard(data, user)}
        if path == "/api/orgs/existing":
            return c.add_existing(data, user)
        if path == "/api/updates/check":
            return c.check_updates()
        if path == "/api/updates/run":
            codes = data.get("codes")
            if not isinstance(codes, list):
                raise host_ops.OpError("Choose which organizations to update.")
            return {"job": c.update([str(x) for x in codes], user)}
        if path == "/api/backup-all":
            return {"count": c.backup_all(user)}
        if path == "/api/alerts/settings":
            c.save_alert_settings(data, user)
            return None
        if path == "/api/alerts/test":
            sent = c.deliver("CutNine Host Console: test alert", "This is a test alert from the CutNine Host Console.")
            if not sent:
                raise host_ops.OpError("Nothing was sent. Fill in the email server or text settings, and an address or number, then save.")
            return {"sent": sent}
        if path == "/api/password":
            self.auth.change_password(user, data.get("current"), data.get("new"))
            return None
        if path == "/api/terminal/console-login":
            if user != TERMINAL_USER:
                raise host_ops.OpError("Only host_cli.py on this computer can do that.")
            self.auth.set_account(data.get("username"), data.get("password"), user)
            return None
        if len(parts) == 4 and parts[1] == "alerts" and parts[3] == "handled":
            c.handle_alert(parts[2], user)
            return None
        if len(parts) == 4 and parts[1] == "orgs":
            code, action = parts[2], parts[3]
            if action == "archive":
                return {"job": c.archive(code, data.get("confirm"), user)}
            if action == "restore":
                return {"job": c.restore(code, str(data.get("backup") or ""), data.get("confirm"), user)}
            if action == "rollback":
                c.rollback(code, user)
                return None
            return c.action(code, action, data, user)
        raise host_ops.OpError("Unknown request")


def host_console_max_age() -> int:
    return SESSION_MAX


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, console: host_ops.Console):
        super().__init__(address, Handler)
        self.console = console
        self.auth = Auth(console)
        self.terminal_token = secrets.token_urlsafe(32)
        self.terminal_path = console.home / TERMINAL_TOKEN_FILE
        write_private(self.terminal_path, json.dumps({"port": self.server_address[1], "token": self.terminal_token}))

    def server_close(self) -> None:
        super().server_close()
        try:
            if json.loads(self.terminal_path.read_text()).get("token") == self.terminal_token:
                self.terminal_path.unlink()
        except (OSError, ValueError):
            pass


def write_private(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(tmp, path)


def main() -> int:
    host = os.environ.get("CUTNINE_CONSOLE_HOST", "127.0.0.1")
    port = host_ops.console_port()
    claim = instance_config.lock_data_folder(host_ops.host_home().expanduser())
    if claim is None:
        print("The Host Console is already running, or host_cli.py is busy with an organization. Try again in a moment.")
        return 1
    try:
        console = host_ops.Console()
    except host_ops.OpError as exc:
        print(exc)
        return 1
    try:
        server = Server((host, port), console)
    except OSError as exc:
        print(f"Couldn't listen on port {port}: {exc}. Is the Host Console already running?")
        return 1
    print(f"CutNine Host Console is running at http://127.0.0.1:{port}", flush=True)
    print(f"Organizations are kept in {console.home}", flush=True)
    if server.auth.setup_code:
        print("", flush=True)
        print("First-time setup. Open the page and type this setup code:", flush=True)
        print(f"    {server.auth.setup_code}", flush=True)
        print("", flush=True)
    print("Organizations keep running when the console stops. Press Ctrl+C to stop the console.", flush=True)

    def stop(*_args) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping the Host Console. Organizations keep running.", flush=True)
    finally:
        console.shutdown()
        server.server_close()
        claim.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
