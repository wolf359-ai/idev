#!/usr/bin/env python3
"""Tests for the Use on your phone tab: QR codes, the address list and quiet
handling of connections phones drop."""

from __future__ import annotations

import io
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for path in (ROOT, HERE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import app
import qr_code
import test_app

try:
    import cv2
    import numpy
except ImportError:  # the decoder is only used when it happens to be installed
    cv2 = None


def format_info(grid: list[list[bool]]) -> tuple[int, int]:
    bits = 0
    cells = [(8, i) for i in range(6)] + [(8, 7), (8, 8), (7, 8)] + [(14 - i, 8) for i in range(9, 15)]
    for i, (x, y) in enumerate(cells):
        bits |= grid[y][x] << i
    value = (bits ^ 0x5412) >> 10
    return value >> 3, value & 7


class QrCodeTests(unittest.TestCase):
    def test_sizes_finders_and_format(self) -> None:
        for text, version in (("http://10.0.0.5:8765", 2), ("http://192.168.100.200:8765", 3), ("x" * 100, 6), ("y" * 150, 8), ("y" * 160, 9)):
            grid = qr_code.qr_matrix(text)
            self.assertEqual(len(grid), version * 4 + 17, text)
            size = len(grid)
            for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
                self.assertTrue(grid[cy][cx] and grid[cy - 3][cx - 3])
                self.assertFalse(grid[cy - 2][cx])
            level, mask = format_info(grid)
            self.assertEqual(level, 0)
            self.assertIn(mask, range(8))
            self.assertTrue(grid[size - 8][8], "dark module")
        self.assertEqual(format_info(qr_code.qr_matrix("http://a", mask=5)), (0, 5))
        with self.assertRaises(ValueError):
            qr_code.qr_matrix("z" * 300)

    def test_reed_solomon_matches_known_example(self) -> None:
        data = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]
        self.assertEqual(qr_code._ec_codewords(data, 10), [196, 35, 39, 119, 235, 215, 231, 226, 93, 23])

    @unittest.skipIf(cv2 is None, "OpenCV isn't installed")
    def test_codes_decode(self) -> None:
        detectors = [cv2.QRCodeDetector(), cv2.QRCodeDetectorAruco()]
        for text in ("http://10.0.0.2:8765", "http://192.168.1.23:8765", "https://172.16.254.100:8765", "http://" + "a1" * 60):
            for mask in range(8):
                grid = qr_code.qr_matrix(text, mask)
                n = len(grid) + 8
                img = numpy.full((n * 8, n * 8), 255, numpy.uint8)
                for y, row in enumerate(grid):
                    for x, dark in enumerate(row):
                        if dark:
                            img[(y + 4) * 8:(y + 5) * 8, (x + 4) * 8:(x + 5) * 8] = 0
                self.assertIn(text, [d.detectAndDecode(img)[0] for d in detectors], (text, mask))


class PhoneViewTests(unittest.TestCase):
    def test_addresses_skip_loopback_and_duplicates(self) -> None:
        probe = mock.MagicMock()
        probe.__enter__.return_value.getsockname.return_value = ("192.168.1.23", 5000)
        infos = [(None, None, None, None, (ip, 0)) for ip in ("127.0.0.1", "192.168.1.23", "169.254.1.2", "10.0.0.7")]
        with mock.patch.object(app.socket, "socket", return_value=probe), mock.patch.object(app.socket, "getaddrinfo", return_value=infos):
            self.assertEqual(app.lan_addresses(), ["192.168.1.23", "10.0.0.7"])

    def test_view_has_a_code_per_address(self) -> None:
        with mock.patch.object(app, "lan_addresses", return_value=["192.168.1.23"]):
            view = app.phone_view(8765, True)
        self.assertEqual(view["addresses"][0]["url"], "http://192.168.1.23:8765")
        self.assertEqual(len(view["addresses"][0]["qr"]), 25)
        self.assertTrue(view["default_password"])
        with mock.patch.object(app, "HOST", "127.0.0.1"):
            view = app.phone_view(8765, False)
        self.assertEqual((view["local_only"], view["addresses"]), (True, []))

    def test_dropped_connections_are_not_printed(self) -> None:
        server = app.IdevServer.__new__(app.IdevServer)
        for exc, printed in ((ConnectionResetError(54, "reset"), False), (BrokenPipeError(), False), (RuntimeError("boom"), True)):
            err = io.StringIO()
            with redirect_stderr(err):
                try:
                    raise exc
                except Exception:
                    server.handle_error(None, ("10.0.0.2", 53511))
            self.assertEqual("Traceback" in err.getvalue(), printed, exc)


class PhoneHttpTests(unittest.TestCase):
    setUp = test_app.HttpTests.setUp
    tearDown = test_app.HttpTests.tearDown
    call = test_app.HttpTests.call
    _login = test_app.HttpTests._login
    login_coach = test_app.HttpTests.login_coach
    login_staff = test_app.HttpTests.login_staff
    make_staff = test_app.HttpTests.make_staff
    sign_out = test_app.HttpTests.sign_out

    def test_only_admins_see_the_addresses(self) -> None:
        with mock.patch.object(app, "lan_addresses", return_value=["192.168.1.23"]):
            status, view = self.call("GET", "/api/phone")
        self.assertEqual(status, 200, view)
        self.assertEqual(view["addresses"][0]["url"], f"http://192.168.1.23:{self.port}")
        self.make_staff("Rae", "Manager", "rae-pass-123")
        self.sign_out()
        self.login_staff("Rae", "rae-pass-123")
        status, _ = self.call("GET", "/api/phone")
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
