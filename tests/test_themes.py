# SPDX-License-Identifier: GPL-3.0-or-later
"""branding/tools generators: colour schemes, kdeglobals, logo, wallpapers, Plymouth."""

import configparser
import importlib.util
import io
import json
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path

from aurion_testlib import ROOT
from test_branding import contrast

TOOLS = ROOT / "branding" / "tools"
PALETTE = json.loads((ROOT / "branding" / "palette" / "aurion-colors.json").read_text(encoding="utf-8"))
SVG_NS = "{http://www.w3.org/2000/svg}"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


themes = load("generate-themes")
logo = load("make-logo")
wallpapers = load("make-wallpapers")
plymouth = load("make-plymouth")


def parse_kde(text: str) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str  # KDE keys are case-sensitive
    parser.read_string(text)
    return parser


def to_hex(kde_rgb: str) -> str:
    parts = [int(p) for p in kde_rgb.split(",")]
    assert len(parts) == 3 and all(0 <= p <= 255 for p in parts), kde_rgb
    return "#" + "".join(f"{p:02X}" for p in parts)


class TestColourSchemes(unittest.TestCase):
    GROUPS = ["Colors:Button", "Colors:Complementary", "Colors:Header", "Colors:Header][Inactive",
              "Colors:Selection", "Colors:Tooltip", "Colors:View", "Colors:Window", "WM", "General", "KDE"]

    @classmethod
    def setUpClass(cls) -> None:
        cls.files = themes.build(PALETTE)

    def test_outputs(self) -> None:
        self.assertEqual(set(self.files), {"AurionDark.colors", "AurionLight.colors", "kdeglobals"})

    def test_deterministic(self) -> None:
        self.assertEqual(themes.build(PALETTE), self.files)

    def test_scheme_structure(self) -> None:
        for name in ("AurionDark", "AurionLight"):
            scheme = parse_kde(self.files[f"{name}.colors"])
            with self.subTest(scheme=name):
                for group in self.GROUPS:
                    self.assertIn(group, scheme.sections())
                self.assertEqual(scheme["General"]["ColorScheme"], name)
                self.assertTrue(scheme["General"]["Name"].startswith("AURION"))

    def test_colour_values_are_valid(self) -> None:
        for filename, text in self.files.items():
            scheme = parse_kde(text)
            for section in scheme.sections():
                if not section.startswith(("Colors:", "WM")):
                    continue
                for key, value in scheme[section].items():
                    if key.endswith("Font"):
                        continue
                    with self.subTest(file=filename, key=f"{section}/{key}"):
                        to_hex(value)

    def test_generated_text_meets_wcag_aa(self) -> None:
        # Check the files KDE will read, not only the palette.
        for name in ("AurionDark", "AurionLight"):
            scheme = parse_kde(self.files[f"{name}.colors"])
            for group in ("Colors:Window", "Colors:View", "Colors:Button", "Colors:Selection",
                          "Colors:Tooltip", "Colors:Header", "Colors:Complementary"):
                fg = to_hex(scheme[group]["ForegroundNormal"])
                bg = to_hex(scheme[group]["BackgroundNormal"])
                with self.subTest(scheme=name, group=group):
                    self.assertGreaterEqual(contrast(fg, bg), 4.5)
            for key in ("ForegroundLink", "ForegroundNegative", "ForegroundPositive", "ForegroundNeutral"):
                with self.subTest(scheme=name, key=f"View/{key}"):
                    self.assertGreaterEqual(contrast(to_hex(scheme["Colors:View"][key]),
                                                     to_hex(scheme["Colors:View"]["BackgroundNormal"])), 4.5)
            title_fg, title_bg = to_hex(scheme["WM"]["activeForeground"]), to_hex(scheme["WM"]["activeBackground"])
            self.assertGreaterEqual(contrast(title_fg, title_bg), 4.5)

    def test_links_readable_inside_selection(self) -> None:
        for name in ("AurionDark", "AurionLight"):
            selection = parse_kde(self.files[f"{name}.colors"])["Colors:Selection"]
            with self.subTest(scheme=name):
                self.assertGreaterEqual(contrast(to_hex(selection["ForegroundLink"]),
                                                 to_hex(selection["BackgroundNormal"])), 4.5)

    def test_kdeglobals_defaults(self) -> None:
        text = self.files["kdeglobals"]
        defaults = parse_kde(text)
        self.assertEqual(defaults["General"]["ColorScheme"], "AurionDark")
        self.assertTrue(defaults["General"]["font"].startswith("Inter,10,"))
        self.assertTrue(defaults["General"]["fixed"].startswith("JetBrains Mono,10,"))
        self.assertTrue(defaults["WM"]["activeFont"].startswith("Inter,"))
        self.assertEqual(defaults["Icons"]["Theme"], "breeze-dark")
        # Same colours as the AurionDark scheme.
        dark = parse_kde(self.files["AurionDark.colors"])
        self.assertEqual(dict(defaults["Colors:Window"]), dict(dark["Colors:Window"]))

    def test_kdeglobals_has_no_accent_override(self) -> None:
        # Regression: AccentColor made Plasma replace the contrast-checked
        # selection colours (white on light blue in AURION Light).
        self.assertNotIn("AccentColor", parse_kde(self.files["kdeglobals"])["General"])

    def test_rejects_unknown_palette_version(self) -> None:
        with self.assertRaises(ValueError):
            themes.build({**PALETTE, "version": 99})


class TestLogo(unittest.TestCase):
    LOGO_DIR = ROOT / "branding" / "logo"

    def test_committed_lockups_are_up_to_date(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            code = logo.main(["--check"])
        self.assertEqual(code, 0, f"run branding/tools/make-logo.py: {out.getvalue()}")

    def test_svgs_are_self_contained(self) -> None:
        files = sorted(self.LOGO_DIR.glob("*.svg"))
        self.assertGreaterEqual(len(files), 6)
        for path in files:
            text = path.read_text(encoding="utf-8")
            with self.subTest(svg=path.name):
                root = ET.fromstring(text.split("?>", 1)[-1])
                self.assertEqual(root.tag, f"{SVG_NS}svg")
                self.assertIsNone(root.find(f".//{SVG_NS}text"), "text needs a font: draw letters as paths")
                self.assertNotRegex(text, r'href="(https?:|file:|/)', "no external resources")
                self.assertIn("SPDX-License-Identifier: CC-BY-SA-4.0", text)

    def test_wordmark_letters(self) -> None:
        for char in "AURIONS":
            width, path = logo.letter(char)
            with self.subTest(letter=char):
                self.assertGreater(width, 0)
                self.assertTrue(path.startswith("M"))


class TestWallpapers(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.files = wallpapers.build(PALETTE)

    def test_sizes_and_variants(self) -> None:
        expected = {f"{v}/{w}x{h}.svg" for v in ("light", "dark") for w, h in wallpapers.SIZES}
        self.assertEqual(set(self.files), expected)

    def test_each_size_is_composed_for_its_aspect_ratio(self) -> None:
        for name, text in self.files.items():
            width, height = map(int, re.search(r"(\d+)x(\d+)", name).groups())
            root = ET.fromstring(text.split("?>", 1)[-1])
            with self.subTest(wallpaper=name):
                self.assertEqual(root.get("viewBox"), f"0 0 {width} {height}")

    def test_light_and_dark_differ(self) -> None:
        self.assertNotEqual(self.files["light/1920x1080.svg"], self.files["dark/1920x1080.svg"])

    def test_package_metadata(self) -> None:
        metadata = json.loads((ROOT / "branding" / "aurion-branding" / "wallpaper" / "metadata.json").read_text())
        self.assertEqual(metadata["KPlugin"]["Id"], "Aurion")
        self.assertEqual(metadata["KPlugin"]["License"], "CC-BY-SA-4.0")


class TestPlymouth(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.files = plymouth.build(PALETTE, ROOT / "branding" / "logo")
        cls.theme = parse_kde(cls.files["aurion.plymouth"])

    def test_theme_definition(self) -> None:
        self.assertEqual(self.theme["Plymouth Theme"]["ModuleName"], "two-step")
        self.assertEqual(self.theme["two-step"]["ImageDir"], "/usr/share/plymouth/themes/aurion")
        background = "0x" + PALETTE["base"]["night-900"].lstrip("#").upper()
        self.assertEqual(self.theme["two-step"]["BackgroundStartColor"], background)
        for section in ("boot-up", "shutdown", "reboot", "updates", "system-upgrade"):
            self.assertIn(section, self.theme.sections())

    def test_spinner_frames(self) -> None:
        frames = sorted(n for n in self.files if n.startswith("throbber-"))
        self.assertEqual(len(frames), plymouth.FRAMES)
        self.assertEqual(frames[0], "throbber-0001.svg")
        for name in frames:
            ET.fromstring(self.files[name].split("?>", 1)[-1])
        self.assertNotEqual(self.files[frames[0]], self.files[frames[1]], "frames must animate")

    def test_theme_is_self_contained(self) -> None:
        # The initramfs hook copies only the theme directory: a link to
        # ../spinner/ was broken at boot and Plymouth fell back to text
        # (found by booting the ISO). The images must be real files.
        debian = ROOT / "branding" / "aurion-branding" / "debian"
        links = [line for line in (debian / "aurion-branding.links").read_text().splitlines()
                 if line.strip() and not line.startswith("#")]
        self.assertFalse([line for line in links if "plymouth" in line], links)
        rules = (debian / "rules").read_text()
        for image in ("bullet", "capslock", "entry", "keyboard", "keymap-render", "lock"):
            self.assertRegex(rules, rf"SPINNER_IMAGES :=.*\b{image}\b")
        self.assertIn("readlink -f", rules)
        source, binary = (debian / "control").read_text().split("Package:")
        self.assertIn("plymouth-theme-spinner", source)
        # plymouth-theme-spinner also ships the two-step plugin itself: without
        # it the initramfs hook skips the theme ("plymouth module missing").
        depends = re.search(r"^Depends:(.*)$", binary, re.M).group(1)
        self.assertIn("plymouth-theme-spinner", depends)

    def test_cli_writes_files(self) -> None:
        out = Path(tempfile.mkdtemp())
        try:
            self.assertEqual(plymouth.main(["--out", str(out)]), 0)
            self.assertTrue((out / "aurion.plymouth").is_file())
            self.assertTrue((out / "watermark.svg").is_file())
        finally:
            shutil.rmtree(out)


if __name__ == "__main__":
    unittest.main()
