# SPDX-License-Identifier: GPL-3.0-or-later
"""Firefox from Mozilla (aurion-mozilla-apt-source) and the Welcome Center pages."""

import configparser
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from aurion_testlib import ROOT

MOZILLA = ROOT / "system" / "aurion-mozilla-apt-source"
WELCOME = ROOT / "applications" / "aurion-welcome-pages"
PACKAGES_LIST = ROOT / "installer" / "iso" / "packages.list"
MOZILLA_FPR = "35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3"


def iso_packages() -> list[str]:
    lines = (re.sub(r"#.*", "", line).strip() for line in PACKAGES_LIST.read_text().splitlines())
    return [line for line in lines if line]


class TestMozillaSource(unittest.TestCase):
    def test_source(self) -> None:
        text = (MOZILLA / "files" / "mozilla.sources").read_text()
        self.assertIn("URIs: https://packages.mozilla.org/apt\n", text)
        self.assertIn("Suites: mozilla\n", text)
        self.assertIn("Signed-By: /usr/share/keyrings/packages.mozilla.org.asc\n", text)

    def test_pin(self) -> None:
        stanzas = [dict(line.split(": ", 1) for line in block.splitlines() if not line.startswith("#"))
                   for block in (MOZILLA / "files" / "mozilla.pref").read_text().strip().split("\n\n")]
        self.assertIn({"Package": "firefox*", "Pin": "origin packages.mozilla.org", "Pin-Priority": "1000"},
                      stanzas)
        self.assertIn({"Package": "firefox*", "Pin": "release o=Ubuntu", "Pin-Priority": "-1"}, stanzas)

    def test_rules_check_the_fingerprint(self) -> None:
        self.assertIn(f"MOZILLA_FPR := {MOZILLA_FPR}", (MOZILLA / "debian" / "rules").read_text())

    @unittest.skipIf(shutil.which("gpg") is None, "gpg not installed")
    def test_key_is_mozilla_public_key(self) -> None:
        key = MOZILLA / "files" / "packages.mozilla.org.asc"
        self.assertIn("BEGIN PGP PUBLIC KEY BLOCK", key.read_text())
        with tempfile.TemporaryDirectory() as home:
            out = subprocess.run(["gpg", "--homedir", home, "--batch", "--with-colons", "--show-keys", str(key)],
                                 check=True, capture_output=True, text=True).stdout
        self.assertEqual([line.split(":")[9] for line in out.splitlines() if line.startswith("fpr:")][0],
                         MOZILLA_FPR)

    def test_iso_installs_firefox_from_mozilla(self) -> None:
        packages = iso_packages()
        for name in ("aurion-mozilla-apt-source", "firefox", "firefox-l10n-fr"):
            self.assertIn(name, packages)
        self.assertNotIn("snapd", packages)
        build = (ROOT / "scripts" / "build-iso.sh").read_text()
        self.assertIn("firefox is not Mozilla's .deb", build)
        self.assertIn("snapd was pulled into the image", build)


class TestWelcomePages(unittest.TestCase):
    def test_intro_customization(self) -> None:
        intro = configparser.ConfigParser(interpolation=None)
        intro.optionxform = str
        intro.read(WELCOME / "files" / "intro-customization.desktop.in", encoding="utf-8")
        entry = intro["Desktop Entry"]
        self.assertEqual(entry["Type"], "Application")
        self.assertEqual(entry["Icon"], "aurion-logo")
        self.assertEqual(entry["URL"], "@AURION_HOME_URL@")
        for key in ("Name", "Comment"):
            self.assertIn("@AURION_NAME@", entry[key])
            self.assertIn(f"{key}[fr]", entry)

    def test_pages_follow_plasma_welcome_naming(self) -> None:
        pages = sorted(p.name for p in (WELCOME / "files" / "extra-pages").glob("*.qml"))
        self.assertEqual(pages, ["01-AurionAppearance.qml", "02-AurionUpdates.qml"])
        for name in pages:
            text = (WELCOME / "files" / "extra-pages" / name).read_text()
            with self.subTest(page=name):
                self.assertIn("import org.kde.plasma.welcome as Welcome", text)
                self.assertRegex(text, r"\nWelcome\.Page \{")
                self.assertIn("heading:", text)
                self.assertIn("description:", text)

    def test_appearance_page_uses_the_installed_global_themes(self) -> None:
        text = (WELCOME / "files" / "extra-pages" / "01-AurionAppearance.qml").read_text()
        self.assertIn("plasma-apply-lookandfeel --apply ", text)
        lnf = ROOT / "desktop" / "aurion-look-and-feel" / "lookandfeel"
        for theme in re.findall(r'theme: "([^"]+)"', text):
            with self.subTest(theme=theme):
                self.assertTrue((lnf / theme / "metadata.json").is_file(), theme)

    def test_live_session_starts_the_live_wizard(self) -> None:
        script = (ROOT / "installer" / "aurion-calamares-settings" / "files" / "casper" / "38aurion_installer")
        text = script.read_text()
        self.assertIn("LiveEnvironment=true", text)
        self.assertIn("LiveInstaller=aurion-installer", text)
        self.assertTrue((ROOT / "installer" / "aurion-calamares-settings" / "files"
                         / "aurion-installer.desktop.in").is_file())

    def test_iso_installs_the_welcome_center(self) -> None:
        packages = iso_packages()
        self.assertIn("plasma-welcome", packages)
        self.assertIn("aurion-welcome-pages", packages)


if __name__ == "__main__":
    unittest.main()
