#!/usr/bin/env python3
"""The CutNine badge and Help logos must show only the version for the current color mode."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "static" / "style.css").read_text(encoding="utf-8")


def rule_body(selector: str) -> str:
    match = re.search(r"(?m)^" + re.escape(selector) + r"\s*\{([^}]*)\}", CSS)
    return match.group(1) if match else ""


class LogoModeTests(unittest.TestCase):
    def test_light_logo_is_hidden_unless_light_mode(self):
        self.assertIn("display: none", rule_body(".logo-on-light"))

    def test_light_mode_swaps_the_logos(self):
        self.assertIn("display: none", rule_body(':root[data-mode="light"] .logo-on-dark'))
        self.assertIn("display: block", rule_body(':root[data-mode="light"] .logo-on-light'))


if __name__ == "__main__":
    unittest.main()
