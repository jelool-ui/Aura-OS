# SPDX-License-Identifier: GPL-3.0-or-later
"""desktop/: look-and-feel, Plasma themes, SDDM theme, and the settings that select them."""

import configparser
import importlib.util
import json
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from aurion_testlib import ROOT

DESKTOP = ROOT / "desktop"
LNF = DESKTOP / "aurion-look-and-feel" / "lookandfeel"
THEMES = DESKTOP / "aurion-plasma-theme" / "desktoptheme"
SDDM = DESKTOP / "aurion-sddm-theme" / "theme"
SETTINGS = ROOT / "system" / "aurion-settings" / "files"
LNF_IDS = ("org.aurion.desktop", "org.aurion.light.desktop")


def ini(path: Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read(path, encoding="utf-8")
    return parser


def lnf_defaults(lnf_id: str) -> dict[str, str]:
    """LnF 'defaults' use [file][group] headers: return {'file/group/key': value}."""
    values, section = {}, None
    for line in (LNF / lnf_id / "contents" / "defaults").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            section = "/".join(re.findall(r"\[([^\]]+)\]", line))
            continue
        key, _, value = line.partition("=")
        values[f"{section}/{key}"] = value
    return values


class TestLookAndFeel(unittest.TestCase):
    def test_metadata(self) -> None:
        for lnf_id in LNF_IDS:
            meta = json.loads((LNF / lnf_id / "metadata.json").read_text(encoding="utf-8"))
            with self.subTest(lnf=lnf_id):
                self.assertEqual(meta["KPackageStructure"], "Plasma/LookAndFeel")
                self.assertEqual(meta["KPlugin"]["Id"], lnf_id)
                self.assertTrue(meta["KPlugin"]["Name"].startswith("AURION"))

    def test_defaults_reference_shipped_components(self) -> None:
        schemes = {"AurionDark", "AurionLight"}
        plasma_themes = {p.name for p in THEMES.iterdir() if p.is_dir()}
        for lnf_id, scheme, theme in (("org.aurion.desktop", "AurionDark", "aurion"),
                                      ("org.aurion.light.desktop", "AurionLight", "aurion-light")):
            defaults = lnf_defaults(lnf_id)
            with self.subTest(lnf=lnf_id):
                self.assertEqual(defaults["kdeglobals/General/ColorScheme"], scheme)
                self.assertIn(scheme, schemes)
                self.assertEqual(defaults["plasmarc/Theme/name"], theme)
                self.assertIn(theme, plasma_themes)
                self.assertEqual(defaults["Wallpaper/Image"], "Aurion")
                self.assertEqual(defaults["ksplashrc/KSplash/Theme"], "org.aurion.desktop")
                self.assertEqual(defaults["kwinrc/org.kde.kdecoration2/library"], "org.kde.breeze")

    def test_layout_script(self) -> None:
        script = (LNF / "layout.js").read_text(encoding="utf-8")
        for expected in ('panel.location = "bottom"', "panel.floating = true",
                         '"org.kde.plasma.kickoff"', '"org.kde.plasma.icontasks"',
                         '"org.kde.plasma.systemtray"', '"org.kde.plasma.digitalclock"',
                         'writeConfig("icon", "aurion-logo")',
                         '"file:///usr/share/wallpapers/Aurion/"'):
            with self.subTest(expected=expected):
                self.assertIn(expected, script)
        # Launcher and tasks sit between two flexible spacers (centred group).
        widgets = re.findall(r'addWidget\("([^"]+)"\)', script)
        first, second = [i for i, w in enumerate(widgets) if w == "org.kde.plasma.panelspacer"]
        self.assertEqual(widgets[first + 1:second], ["org.kde.plasma.kickoff", "org.kde.plasma.icontasks"])
        self.assertEqual(script.count("{"), script.count("}"))
        self.assertEqual(script.count("("), script.count(")"))

    def test_splash(self) -> None:
        qml = (LNF / "splash" / "Splash.qml").read_text(encoding="utf-8")
        self.assertIn("property int stage", qml)
        self.assertIn("images/aurion-logo-on-dark.svg", qml)
        rules = (DESKTOP / "aurion-look-and-feel" / "debian" / "rules").read_text(encoding="utf-8")
        self.assertIn("contents/splash/images/aurion-logo-on-dark.svg", rules)

    def test_preview_generator(self) -> None:
        spec = importlib.util.spec_from_file_location("make_preview", DESKTOP / "aurion-look-and-feel" / "make-preview.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        out = Path(tempfile.mkdtemp())
        try:
            target = out / "preview.svg"
            code = module.main(["--wallpaper", str(ROOT / "branding" / "logo" / "aurion-symbol.svg"),
                                "--logo", str(ROOT / "branding" / "logo" / "aurion-symbol.svg"),
                                "--variant", "dark", "--out", str(target)])
            self.assertEqual(code, 0)
            root = ET.fromstring(target.read_text(encoding="utf-8").split("?>", 1)[-1])
            self.assertEqual(root.get("viewBox"), "0 0 1920 1080")
        finally:
            shutil.rmtree(out)


class TestPlasmaThemes(unittest.TestCase):
    def test_themes(self) -> None:
        for theme in ("aurion", "aurion-light"):
            meta = json.loads((THEMES / theme / "metadata.json").read_text(encoding="utf-8"))
            plasmarc = ini(THEMES / theme / "plasmarc")
            with self.subTest(theme=theme):
                self.assertEqual(meta["KPlugin"]["Id"], theme)
                self.assertEqual(plasmarc["Wallpaper"]["defaultWallpaperTheme"], "Aurion")
        rules = (DESKTOP / "aurion-plasma-theme" / "debian" / "rules").read_text(encoding="utf-8")
        self.assertIn("build/AurionDark.colors $(THEMES)/aurion/colors", rules)
        self.assertIn("build/AurionLight.colors $(THEMES)/aurion-light/colors", rules)


class TestSddmTheme(unittest.TestCase):
    def test_metadata_and_config(self) -> None:
        meta = ini(SDDM / "metadata.desktop")["SddmGreeterTheme"]
        self.assertEqual(meta["Theme-Id"], "aurion")
        self.assertEqual(meta["QtVersion"], "6")
        self.assertTrue((SDDM / meta["MainScript"]).is_file())
        self.assertTrue((SDDM / meta["ConfigFile"]).is_file())
        conf = ini(SDDM / "theme.conf")["General"]
        self.assertEqual(conf["type"], "image")
        self.assertTrue(conf["background"].startswith("/usr/share/wallpapers/Aurion/contents/images_dark/"))
        self.assertEqual(conf["logo"], "/usr/share/aurion/branding/logo/aurion-logo-on-dark.svg")

    def test_reuses_breeze_greeter(self) -> None:
        qml = (SDDM / "Main.qml").read_text(encoding="utf-8")
        self.assertIn('source: "file:///usr/share/sddm/themes/breeze/Main.qml"', qml)
        control = (DESKTOP / "aurion-sddm-theme" / "debian" / "control").read_text(encoding="utf-8")
        self.assertIn("sddm-theme-breeze", control)


class TestSettingsSelectDesktop(unittest.TestCase):
    def test_settings_select_aurion(self) -> None:
        self.assertEqual(ini(SETTINGS / "xdg" / "plasmarc")["Theme"]["name"], "aurion")
        self.assertEqual(ini(SETTINGS / "xdg" / "ksplashrc")["KSplash"]["Theme"], "org.aurion.desktop")
        self.assertEqual(ini(SETTINGS / "sddm.conf.d" / "20-aurion.conf")["Theme"]["Current"], "aurion")
        breeze = ini(SETTINGS / "xdg" / "breezerc")
        self.assertEqual(breeze["Windeco"]["RoundedCorners"], "true")
        kwin = ini(SETTINGS / "xdg" / "kwinrc")["org.kde.kdecoration2"]
        self.assertEqual(kwin["library"], "org.kde.breeze")

    def test_kdeglobals_selects_aurion_global_theme(self) -> None:
        spec = importlib.util.spec_from_file_location("generate_themes", ROOT / "branding" / "tools" / "generate-themes.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        palette = json.loads((ROOT / "branding" / "palette" / "aurion-colors.json").read_text(encoding="utf-8"))
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read_string(module.build(palette)["kdeglobals"])
        self.assertEqual(parser["KDE"]["LookAndFeelPackage"], "org.aurion.desktop")
        self.assertEqual(parser["KDE"]["DefaultDarkLookAndFeel"], "org.aurion.desktop")
        self.assertEqual(parser["KDE"]["DefaultLightLookAndFeel"], "org.aurion.light.desktop")
        for lnf_id in LNF_IDS:
            self.assertTrue((LNF / lnf_id).is_dir())


if __name__ == "__main__":
    unittest.main()
