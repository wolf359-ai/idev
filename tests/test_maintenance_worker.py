#!/usr/bin/env python3
"""Runs the Node tests for the Cloudflare maintenance Worker (ops/maintenance-worker.js)."""

from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("node"), "Node isn't installed")
class MaintenanceWorkerTests(unittest.TestCase):
    def test_worker(self) -> None:
        result = subprocess.run(
            ["node", "--test", "tests/maintenance_worker.test.mjs"],
            cwd=ROOT, capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
