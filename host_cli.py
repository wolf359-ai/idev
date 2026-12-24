#!/usr/bin/env python3
"""Manage the Host Console's organizations from Terminal, for when its web page
isn't available (or you'd rather type).

    python3 host_cli.py status
    python3 host_cli.py restart alpha
    python3 host_cli.py pause alpha --maintenance --message "Back by 9 pm."
    python3 host_cli.py backup alpha
    python3 host_cli.py restore alpha backup-20261223-030000-nightly.zip

Run it on the host computer (over SSH is fine), as the same user that runs the
Host Console. If the console is running, the command asks it to do the work,
so the page and the command never disagree. If it isn't running, the command
does the work itself and the console picks everything up when it starts.
`python3 host_cli.py --help` lists every command.
"""

from __future__ import annotations

import argparse
import getpass
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import host_console
import host_ops
import instance_config

WHO = host_console.TERMINAL_USER
JOB_POLL_SECONDS = 0.5


class CliError(Exception):
    pass


class Remote:
    """Talks to the running Host Console on this computer."""

    mode = "the running Host Console"

    def __init__(self, port: int, token: str):
        self.base = f"http://127.0.0.1:{port}"
        self.token = token

    def request(self, method: str, path: str, body: dict | None = None, raw: bool = False):
        data = json.dumps(body or {}).encode() if method == "POST" else None
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header(host_console.TERMINAL_HEADER, self.token)
        request.add_header(host_console.CSRF_HEADER, "1")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                payload = response.read()
        except urllib.error.HTTPError as exc:
            try:
                message = json.loads(exc.read()).get("error")
            except ValueError:
                message = ""
            if exc.code == 401:
                message = "The Host Console didn't accept this computer's Terminal key. Restart the console and try again."
            raise CliError(message or f"The Host Console answered {exc.code}.") from exc
        except OSError as exc:
            raise CliError(f"Couldn't reach the Host Console at {self.base}: {exc}") from exc
        return payload.decode("utf-8", "replace") if raw else json.loads(payload)

    def state(self) -> dict:
        return self.request("GET", "/api/state")

    def details(self, code: str) -> dict:
        return self.request("GET", f"/api/orgs/{code}")

    def action(self, code: str, name: str, raw: dict | None = None) -> dict:
        return self.request("POST", f"/api/orgs/{code}/{name}", raw or {})

    def restore(self, code: str, backup: str, confirm: str) -> str:
        return self.request("POST", f"/api/orgs/{code}/restore", {"backup": backup, "confirm": confirm})["job"]

    def rollback(self, code: str) -> None:
        self.request("POST", f"/api/orgs/{code}/rollback")

    def backup_all(self) -> int:
        return self.request("POST", "/api/backup-all")["count"]

    def check_updates(self) -> dict:
        return self.request("POST", "/api/updates/check")

    def update(self, codes: list[str]) -> str:
        return self.request("POST", "/api/updates/run", {"codes": codes})["job"]

    def job(self, job_id: str) -> dict:
        return self.request("GET", f"/api/jobs/{job_id}")

    def log(self, code: str) -> str:
        return self.request("GET", f"/api/orgs/{code}/log", raw=True)

    def console_login(self, username: str, password: str) -> None:
        self.request("POST", "/api/terminal/console-login", {"username": username, "password": password})


class Local:
    """Does the work itself while the Host Console isn't running."""

    mode = "Terminal (the Host Console isn't running)"

    def __init__(self, home: Path, claim, website: Path | None = None):
        self.claim = claim
        self.console = host_ops.Console(home=home, website=website, start_threads=False)

    def call(self, work):
        try:
            return work()
        except host_ops.OpError as exc:
            raise CliError(str(exc)) from exc

    def state(self) -> dict:
        return self.call(self.console.state)

    def details(self, code: str) -> dict:
        return self.call(lambda: self.console.org_details(code))

    def action(self, code: str, name: str, raw: dict | None = None) -> dict:
        return self.call(lambda: self.console.action(code, name, raw or {}, WHO))

    def restore(self, code: str, backup: str, confirm: str) -> str:
        return self.call(lambda: self.console.restore(code, backup, confirm, WHO))

    def rollback(self, code: str) -> None:
        self.call(lambda: self.console.rollback(code, WHO))

    def backup_all(self) -> int:
        return self.call(lambda: self.console.backup_all(WHO))

    def check_updates(self) -> dict:
        return self.call(self.console.check_updates)

    def update(self, codes: list[str]) -> str:
        return self.call(lambda: self.console.update(codes, WHO))

    def job(self, job_id: str) -> dict:
        return self.call(lambda: self.console.job_view(job_id))

    def log(self, code: str) -> str:
        path = self.call(lambda: self.console.log_path(self.console.org(code)))
        return path.read_text("utf-8", "replace") if path.is_file() else "Nothing logged yet.\n"

    def console_login(self, username: str, password: str) -> None:
        self.call(lambda: host_console.Auth(self.console).set_account(username, password, WHO))

    def close(self) -> None:
        self.console.shutdown()
        self.claim.close()


def connect(home: Path | None = None, website: Path | None = None):
    home = (home or host_ops.host_home()).expanduser()
    token_path = home / host_console.TERMINAL_TOKEN_FILE
    claim = instance_config.lock_data_folder(home)
    if claim is not None:
        token_path.unlink(missing_ok=True)
        return Local(home, claim, website)
    try:
        saved = json.loads(token_path.read_text())
        return Remote(int(saved["port"]), str(saved["token"]))
    except FileNotFoundError:
        raise CliError("The Host Console is starting, or another host_cli.py is busy. Try again in a moment.") from None
    except PermissionError:
        raise CliError(f"Run this as the user that runs the Host Console (it can't read {token_path}).") from None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise CliError(f"{token_path} isn't readable: {exc}. Restart the Host Console.") from exc


# -- output ---------------------------------------------------------------------
def table(rows: list[list[str]], out) -> None:
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]))]
    for row in rows:
        print("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)).rstrip(), file=out)


def wait(backend, job_id: str, out) -> dict:
    shown = 0
    while True:
        job = backend.job(job_id)
        reached = len(job["steps"]) if job["status"] == "done" else min(job["done"] + 1, len(job["steps"]))
        for step in job["steps"][shown:reached]:
            print(f"  {step}...", file=out, flush=True)
        shown = max(shown, reached)
        if job["status"] == "done":
            return job
        if job["status"] == "failed":
            raise CliError(job["error"] or f"{job['title']} didn't finish.")
        time.sleep(JOB_POLL_SECONDS)


def pick_codes(backend, codes: list[str], every: bool) -> list[str]:
    if every:
        return [o["code"] for o in backend.state()["orgs"] if o["status"] != "archived"]
    if not codes:
        raise CliError("Name at least one organization code, or use --all.")
    return codes


# -- commands -----------------------------------------------------------------
def cmd_status(backend, args, out) -> None:
    if args.code:
        org = backend.details(args.code)
        print(f"{org['name']} ({org['code']}): {org['status_label']}" + (f" - {org['status_detail']}" if org["status_detail"] else ""), file=out)
        print(f"  Address   {org['public_url'] or org['address']}", file=out)
        print(f"  Port      {org['port']}", file=out)
        print(f"  Version   {org['version'] or 'unknown'}" + ("  (update waiting)" if org["update_waiting"] else ""), file=out)
        print(f"  Backup    {org['last_backup'] or 'none yet'}", file=out)
        if org.get("paused"):
            print(f"  Paused    {host_ops.PAUSE_HOW.get(org['paused'].get('how'), '')}"
                  + (f": {org['paused']['message']}" if org["paused"].get("message") else ""), file=out)
        print(f"  Program   {org['app_dir']}", file=out)
        print(f"  Data      {org['data_dir']}", file=out)
        if org.get("log_tail"):
            print("  Last log lines:", file=out)
            for line in org["log_tail"][-8:]:
                print(f"    {line}", file=out)
        return
    state = backend.state()
    orgs = state["orgs"]
    print(f"Host: {state['host']['name']}. Using {backend.mode}.", file=out)
    if not orgs:
        print("No organizations yet.", file=out)
        return
    rows = [["CODE", "NAME", "STATUS", "ADDRESS"]]
    for o in orgs:
        label = o["status_label"] + (f" ({o['status_detail']})" if o["status_detail"] else "")
        rows.append([o["code"], o["name"], label, o["public_url"] or o["address"]])
    table(rows, out)


def simple(name: str, done: str):
    def run(backend, args, out) -> None:
        backend.action(args.code, name)
        print(done.format(code=args.code), file=out)
    return run


def cmd_pause(backend, args, out) -> None:
    how = "maintenance" if args.maintenance else "stop" if args.stop else "message"
    backend.action(args.code, "pause", {"how": how, "message": args.message or ""})
    print(f"Paused {args.code} ({host_ops.PAUSE_HOW[how]}).", file=out)
    if how == "message":
        print("Publish the website folder so the Log In page shows it.", file=out)
    else:
        print("The maintenance page shows within about a minute if the maintenance Worker is set up.", file=out)


def cmd_backup(backend, args, out) -> None:
    if args.all:
        print(f"Backed up {backend.backup_all()} organizations.", file=out)
        return
    if not args.code:
        raise CliError("Name an organization code, or use --all.")
    backend.action(args.code, "backup")
    newest = backend.details(args.code)["backups"]
    print(f"Backed up {args.code}" + (f": {newest[0]['name']}" if newest else "."), file=out)


def cmd_backups(backend, args, out) -> None:
    backups = backend.details(args.code)["backups"]
    if not backups:
        print(f"{args.code} has no backups yet.", file=out)
        return
    rows = [["NAME", "KIND", "SIZE"]]
    for b in backups:
        rows.append([b["name"], b["label"], f"{max(1, round(b['bytes'] / 1024))} KB"])
    table(rows, out)


def cmd_restore(backend, args, out) -> None:
    print(f"This replaces {args.code}'s data with {args.backup}. A backup of how it is now is made first.", file=out)
    confirm = args.code if args.yes else input(f"Type {args.code} to continue: ").strip()
    wait(backend, backend.restore(args.code, args.backup, confirm), out)
    print(f"Restored {args.code} from {args.backup}.", file=out)


def cmd_check_updates(backend, args, out) -> None:
    latest = backend.check_updates()
    waiting = [o["code"] for o in backend.state()["orgs"] if o["update_waiting"]]
    print(f"Latest version: {latest.get('sha', '')[:7] or 'unknown'}.", file=out)
    print(("Waiting for an update: " + ", ".join(waiting)) if waiting else "Every organization is up to date.", file=out)


def cmd_update(backend, args, out) -> None:
    codes = pick_codes(backend, args.codes, args.all)
    wait(backend, backend.update(codes), out)
    print("Updated " + ", ".join(codes) + ".", file=out)


def cmd_rollback(backend, args, out) -> None:
    backend.rollback(args.code)
    print(f"Rolled {args.code} back to its previous version.", file=out)


def cmd_reset_coach(backend, args, out) -> None:
    backend.action(args.code, "reset-password")
    one_time = backend.details(args.code).get("one_time") or {}
    print(f"Reset the coach password for {args.code}. Sign in once with:", file=out)
    print(f"    username: {one_time.get('username', '')}", file=out)
    print(f"    password: {one_time.get('password', '')}", file=out)
    print("They choose their own password right after.", file=out)


def cmd_log(backend, args, out) -> None:
    lines = backend.log(args.code).splitlines()
    for line in lines[-args.lines:]:
        print(line, file=out)


def cmd_console_login(backend, args, out) -> None:
    username = args.username or input("Console username: ").strip()
    password = getpass.getpass("New console password (at least 10 characters): ")
    if getpass.getpass("Type it again: ") != password:
        raise CliError("The two passwords don't match.")
    backend.console_login(username, password)
    print(f"The Host Console sign-in is now {username}. Anyone signed in to the page has to sign in again.", file=out)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="host_cli.py", description="Manage the Host Console's organizations from Terminal.")
    sub = p.add_subparsers(dest="command", required=True, metavar="command")

    s = sub.add_parser("status", help="list every organization, or show one in detail")
    s.add_argument("code", nargs="?")
    s.set_defaults(run=cmd_status)
    for name, text, done in (("start", "start an organization", "Started {code}."),
                             ("stop", "stop an organization (it stays stopped)", "Stopped {code}."),
                             ("restart", "stop and start an organization", "Restarted {code}."),
                             ("resume", "undo a pause and start it", "Resumed {code}.")):
        c = sub.add_parser(name, help=text)
        c.add_argument("code")
        c.set_defaults(run=simple(name, done))

    pa = sub.add_parser("pause", help="pause an organization (Log In message by default)")
    pa.add_argument("code")
    how = pa.add_mutually_exclusive_group()
    how.add_argument("--maintenance", action="store_true", help="show the maintenance page; the app keeps running")
    how.add_argument("--stop", action="store_true", help="also stop its app")
    pa.add_argument("--message", help=f"what visitors see, up to {host_ops.MESSAGE_MAX} characters")
    pa.set_defaults(run=cmd_pause)

    b = sub.add_parser("backup", help="back up an organization now")
    b.add_argument("code", nargs="?")
    b.add_argument("--all", action="store_true", help="back up every organization")
    b.set_defaults(run=cmd_backup)
    bl = sub.add_parser("backups", help="list an organization's backups, newest first")
    bl.add_argument("code")
    bl.set_defaults(run=cmd_backups)
    r = sub.add_parser("restore", help="put an organization's data back from a backup")
    r.add_argument("code")
    r.add_argument("backup", help="a name from the backups command")
    r.add_argument("--yes", action="store_true", help="don't ask to confirm")
    r.set_defaults(run=cmd_restore)

    cu = sub.add_parser("check-updates", help="look for a new version")
    cu.set_defaults(run=cmd_check_updates)
    u = sub.add_parser("update", help="install the new version (backs up first)")
    u.add_argument("codes", nargs="*")
    u.add_argument("--all", action="store_true", help="update every organization")
    u.set_defaults(run=cmd_update)
    rb = sub.add_parser("rollback", help="go back to the version before the last update")
    rb.add_argument("code")
    rb.set_defaults(run=cmd_rollback)

    rc = sub.add_parser("reset-coach-password", help="give the coach a new one-time password")
    rc.add_argument("code")
    rc.set_defaults(run=cmd_reset_coach)
    lg = sub.add_parser("log", help="show the end of an organization's log")
    lg.add_argument("code")
    lg.add_argument("-n", "--lines", type=int, default=40)
    lg.set_defaults(run=cmd_log)
    cl = sub.add_parser("console-login", help="set a new Host Console username and password")
    cl.add_argument("--username")
    cl.set_defaults(run=cmd_console_login)
    return p


def main(argv: list[str] | None = None, out=None, home: Path | None = None, website: Path | None = None) -> int:
    out = out or sys.stdout
    args = parser().parse_args(argv)
    try:
        backend = connect(home, website)
    except CliError as exc:
        print(exc, file=sys.stderr)
        return 1
    try:
        args.run(backend, args, out)
        return 0
    except CliError as exc:
        print(exc, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130
    finally:
        if isinstance(backend, Local):
            backend.close()


if __name__ == "__main__":
    sys.exit(main())
