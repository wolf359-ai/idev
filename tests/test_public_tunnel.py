#!/usr/bin/env python3
"""Tests for the public link on Use on your phone: the Cloudflare quick
tunnel, links in letters and who the login limiter counts."""

from __future__ import annotations

import io
import sys
import tarfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app  # noqa: E402
import public_tunnel  # noqa: E402
import test_app  # noqa: E402
import test_parents  # noqa: E402

PUBLIC = "https://quiet-river-test.trycloudflare.com"


class FakeTunnel:
    def __init__(self) -> None:
        self.url = ""
        self.actions: list[str] = []

    def public_url(self) -> str:
        return self.url

    def view(self) -> dict:
        return {"status": "on" if self.url else "off", "url": self.url, "error": "", "installed": True, "started_at": 0}

    def start(self) -> None:
        self.actions.append("start")
        self.url = PUBLIC

    def stop(self) -> None:
        self.actions.append("stop")
        self.url = ""


class TunnelHttpTests(unittest.TestCase):
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    sign_out = test_app.HttpTests.sign_out

    def setUp(self) -> None:
        test_app.HttpTests.setUp(self)
        self.tunnel = FakeTunnel()
        app.IdevHandler.tunnel = self.tunnel

    def tearDown(self) -> None:
        app.IdevHandler.tunnel = None
        test_app.HttpTests.tearDown(self)

    def test_turn_on_and_off_and_letters_use_the_public_address(self) -> None:
        fake = test_parents.FakeNotifier()
        self.store.notifier = fake
        self.store.notify_async = False
        status, view = self.call("POST", "/api/phone/tunnel", {"action": "start"})
        self.assertEqual((status, view["public"]["status"], view["public"]["url"]), (200, "on", PUBLIC), view)
        self.assertTrue(view["public"]["qr"])

        _s, tryout = self.call("POST", "/api/tryouts", {"name": "Spring tryouts"})
        _s, team = self.call("POST", "/api/teams", {"name": "Alpha"})
        self.call("POST", f"/api/tryouts/{tryout['id']}/entries", {"name": "Mya Saenz", "phone": "555-123-4567"})
        entry = self.call("GET", f"/api/tryouts/{tryout['id']}")[1]["entries"][0]
        status, result = self.call("POST", f"/api/tryouts/{tryout['id']}/offers", {"kind": "offer", "template_id": "tpl-made-the-team", "team_id": team["id"], "entry_ids": [entry["id"]], "channels": ["text"]})
        self.assertEqual(status, 200, result)
        self.assertIn(f"{PUBLIC}/static/offer.html?t=", fake.sent[-1][2])

        status, view = self.call("POST", "/api/phone/tunnel", {"action": "stop"})
        self.assertEqual((status, view["public"]["status"], self.tunnel.actions), (200, "off", ["start", "stop"]))
        status, _ = self.call("POST", "/api/phone/tunnel", {"action": "explode"})
        self.assertEqual(status, 400)

    def test_a_fixed_public_address_wins(self) -> None:
        with mock.patch.object(app, "PUBLIC_URL_ENV", "https://idev.example.org"):
            self.tunnel.url = PUBLIC
            self.assertEqual(app.public_link_origin(self.tunnel), "https://idev.example.org")
            status, view = self.call("GET", "/api/phone")
        self.assertEqual(view["public"]["fixed_url"], "https://idev.example.org")
        self.assertEqual(app.public_link_origin(None), "")

    def test_wont_start_while_the_coach_password_is_the_default(self) -> None:
        with mock.patch.object(self.store, "admin_password_weak", return_value=True):
            status, body = self.call("POST", "/api/phone/tunnel", {"action": "start"})
        self.assertEqual(status, 400, body)
        self.assertIn("Choose your own coach password", body["error"])
        self.assertEqual(self.tunnel.actions, [])

    def test_login_limits_count_each_visitor_through_the_tunnel(self) -> None:
        def key(headers: dict) -> str:
            handler = app.IdevHandler.__new__(app.IdevHandler)
            handler.client_address = ("127.0.0.1", 5000)
            handler.headers = headers
            return handler._client_key()

        self.assertEqual(key({"CF-Connecting-IP": "203.0.113.9"}), "127.0.0.1")
        self.tunnel.url = PUBLIC
        self.assertEqual(key({"CF-Connecting-IP": "203.0.113.9"}), "203.0.113.9")
        self.assertEqual(key({"CF-Connecting-IP": "not-an-ip"}), "127.0.0.1")
        self.assertEqual(key({}), "127.0.0.1")

    def test_login_limits_count_each_visitor_through_a_permanent_tunnel(self) -> None:
        def key(headers: dict, address: str = "127.0.0.1") -> str:
            handler = app.IdevHandler.__new__(app.IdevHandler)
            handler.client_address = (address, 5000)
            handler.headers = headers
            return handler._client_key()

        self.assertEqual(self.tunnel.url, "")
        self.assertEqual(key({"CF-Connecting-IP": "203.0.113.9"}), "127.0.0.1")
        with mock.patch.object(app, "PUBLIC_URL_ENV", "https://foothill.cutnine.app"):
            self.assertEqual(key({"CF-Connecting-IP": "203.0.113.9"}), "203.0.113.9")
            self.assertEqual(key({"CF-Connecting-IP": "203.0.113.9"}, "192.168.1.20"), "192.168.1.20")
            with mock.patch.object(app.IdevHandler, "tunnel", None):
                self.assertEqual(key({"CF-Connecting-IP": "198.51.100.4"}), "198.51.100.4")

    def test_only_the_coach_can_turn_it_on(self) -> None:
        self.sign_out()
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request("POST", "/api/phone/tunnel", body=b'{"action": "start"}', headers={"Content-Type": "application/json"})
        self.assertIn(conn.getresponse().status, (401, 403))
        conn.close()
        self.assertEqual(self.tunnel.actions, [])


class TunnelModuleTests(unittest.TestCase):
    def test_download_names(self) -> None:
        cases = [("Darwin", "arm64", "cloudflared-darwin-arm64.tgz"), ("Darwin", "x86_64", "cloudflared-darwin-amd64.tgz"), ("Windows", "AMD64", "cloudflared-windows-amd64.exe"), ("Linux", "aarch64", "cloudflared-linux-arm64")]
        for system, machine, name in cases:
            with mock.patch.object(public_tunnel.platform, "system", return_value=system), mock.patch.object(public_tunnel.platform, "machine", return_value=machine):
                self.assertEqual(public_tunnel.download_asset()[0], name)

    def test_install_unpacks_only_the_program(self) -> None:
        packed = io.BytesIO()
        with tarfile.open(fileobj=packed, mode="w:gz") as archive:
            for name, data in (("../evil", b"no"), ("cloudflared", b"#!/bin/sh\n")):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = packed.getvalue()
        with test_app.tempfile.TemporaryDirectory() as tmp, mock.patch.object(public_tunnel.platform, "system", return_value="Darwin"), mock.patch.object(public_tunnel.urllib.request, "urlopen", return_value=response):
            tunnel = public_tunnel.Tunnel(Path(tmp) / "tools", 8765)
            tunnel.install()
            self.assertEqual(sorted(p.name for p in (Path(tmp) / "tools").iterdir()), ["cloudflared"])
            self.assertEqual((Path(tmp) / "tools" / "cloudflared").read_bytes(), b"#!/bin/sh\n")
            self.assertFalse((Path(tmp) / "evil").exists())

    def test_reads_the_address_and_reports_a_stop(self) -> None:
        tunnel = public_tunnel.Tunnel(Path("/nonexistent"), 8765)
        proc = mock.MagicMock()
        proc.stderr = iter(["INF Requesting new quick Tunnel\n", f"INF |  {PUBLIC}  |\n"])
        proc.poll.return_value = None
        with mock.patch.object(tunnel, "binary", return_value="/bin/cloudflared"), mock.patch.object(public_tunnel.subprocess, "Popen", return_value=proc), mock.patch.object(public_tunnel.threading, "Thread"):
            tunnel.status = "starting"
            tunnel._run()
        self.assertEqual((tunnel.view()["status"], tunnel.public_url()), ("on", PUBLIC))
        tunnel.log.append("2026 ERR failed to connect")
        proc.poll.return_value = 1
        view = tunnel.view()
        self.assertEqual((view["status"], tunnel.public_url()), ("error", ""))
        self.assertIn("failed to connect", view["error"])


if __name__ == "__main__":
    unittest.main()
