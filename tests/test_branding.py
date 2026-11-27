# SPDX-License-Identifier: GPL-3.0-or-later
"""Colour-token checks: every token resolves and text stays readable (WCAG AA)."""

import json
import re
import unittest

from aurion_testlib import ROOT

PALETTE = ROOT / "branding" / "palette" / "aurion-colors.json"
WCAG_AA = 4.5


def relative_luminance(hex_colour: str) -> float:
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


class TestPalette(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = json.loads(PALETTE.read_text(encoding="utf-8"))

    def test_contrast_helper(self) -> None:
        self.assertAlmostEqual(contrast("#000000", "#FFFFFF"), 21.0, places=2)
        self.assertAlmostEqual(contrast("#777777", "#777777"), 1.0, places=2)

    def test_base_colours_are_hex(self) -> None:
        for name, value in self.data["base"].items():
            with self.subTest(token=name):
                self.assertRegex(value, r"^#[0-9A-F]{6}$")

    def test_dark_and_light_themes_exist_with_same_roles(self) -> None:
        themes = self.data["themes"]
        self.assertEqual(set(themes), {"dark", "light"})
        self.assertEqual(set(themes["dark"]), set(themes["light"]))

    def test_theme_roles_resolve(self) -> None:
        for theme, roles in self.data["themes"].items():
            for role, token in roles.items():
                with self.subTest(theme=theme, role=role):
                    self.assertIn(token, self.data["base"])

    def test_contrast_pairs_meet_wcag_aa(self) -> None:
        base = self.data["base"]
        for theme, roles in self.data["themes"].items():
            for fg, bg in self.data["contrast-pairs"]:
                with self.subTest(theme=theme, pair=f"{fg}/{bg}"):
                    ratio = contrast(base[roles[fg]], base[roles[bg]])
                    self.assertGreaterEqual(ratio, WCAG_AA, f"{ratio:.2f}:1 < {WCAG_AA}:1")

    def test_no_third_party_brand_names(self) -> None:
        text = PALETTE.read_text(encoding="utf-8").lower()
        for word in ("microsoft", "windows", "fluent", "segoe"):
            self.assertNotRegex(text, re.escape(word))


if __name__ == "__main__":
    unittest.main()
