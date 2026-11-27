# SPDX-License-Identifier: GPL-3.0-or-later
"""Static checks of the Debian source packages (no build needed)."""

import os
import re
import subprocess
import unittest

from aurion_testlib import ROOT, load_conf, run_script

MODULES = ["system", "desktop", "branding", "installer", "applications"]
EXPECTED = {"aurion-base-files", "aurion-branding", "aurion-desktop", "aurion-look-and-feel", "aurion-plasma-theme",
            "aurion-sddm-theme", "aurion-settings"}
STANDARDS_VERSION = "4.7.4"  # debian-policy in resolute


def source_packages() -> dict:
    found = {}
    for module in MODULES:
        for control in (ROOT / module).glob("*/debian/control"):
            found[control.parent.parent.name] = control.parent
    return found


def field(text: str, name: str) -> str:
    match = re.search(rf"^{name}:[ \t]*(.*(?:\n[ \t]+.*)*)", text, re.M)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else ""


class TestSourcePackages(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conf = load_conf()
        cls.packages = source_packages()

    def test_expected_packages_exist(self) -> None:
        self.assertEqual(EXPECTED - set(self.packages), set())

    def test_control_fields(self) -> None:
        for name, debian in self.packages.items():
            text = (debian / "control").read_text(encoding="utf-8")
            with self.subTest(package=name):
                self.assertEqual(field(text, "Source"), name)
                self.assertTrue(name.startswith(self.conf["AURION_PKG_PREFIX"] + "-"))
                self.assertEqual(field(text, "Maintainer"), self.conf["AURION_MAINTAINER"])
                self.assertEqual(field(text, "Standards-Version"), STANDARDS_VERSION)
                self.assertEqual(field(text, "Rules-Requires-Root"), "no")
                self.assertIn("debhelper-compat (= 13)", field(text, "Build-Depends"))
                self.assertEqual(field(text, "Architecture"), "all")
                self.assertEqual(field(text, "Homepage"), self.conf["AURION_HOME_URL"])

    def test_changelog_matches_project_version_and_base(self) -> None:
        for name, debian in self.packages.items():
            first = (debian / "changelog").read_text(encoding="utf-8").splitlines()[0]
            with self.subTest(package=name):
                self.assertEqual(first, f'{name} ({self.conf["AURION_VERSION"]}) '
                                        f'{self.conf["AURION_BASE_CODENAME"]}; urgency=medium')

    def test_native_format_and_executable_rules(self) -> None:
        for name, debian in self.packages.items():
            with self.subTest(package=name):
                self.assertEqual((debian / "source" / "format").read_text().strip(), "3.0 (native)")
                self.assertTrue(os.access(debian / "rules", os.X_OK))
                self.assertIn("Files: *", (debian / "copyright").read_text(encoding="utf-8"))

    def test_maintainer_scripts(self) -> None:
        for name, debian in self.packages.items():
            for script in ("preinst", "postinst", "prerm", "postrm"):
                path = debian / script
                if not path.exists():
                    continue
                text = path.read_text(encoding="utf-8")
                with self.subTest(package=name, script=script):
                    self.assertTrue(text.startswith("#!/bin/sh\n"))
                    self.assertIn("\nset -e\n", text)
                    self.assertIn("#DEBHELPER#", text)
                    subprocess.run(["sh", "-n", str(path)], check=True)

    def test_base_files_never_ships_etc_files(self) -> None:
        # Files under /etc would become conffiles of aurion-base-files and dpkg
        # would delete Ubuntu's restored copies on purge (found in testing).
        rules = (self.packages["aurion-base-files"] / "rules").read_text(encoding="utf-8")
        self.assertNotRegex(rules, r"\$\(PKG\)/etc/")

    def test_base_files_diverts_without_rename(self) -> None:
        preinst = (self.packages["aurion-base-files"] / "preinst").read_text(encoding="utf-8")
        self.assertIn("--no-rename --add", preinst)
        self.assertNotIn("--rename --add", preinst.replace("--no-rename --add", ""))

    def test_branding_plymouth_priority_beats_ubuntu_default(self) -> None:
        # Ubuntu's default splash (bgrt) is registered with priority 110.
        postinst = (self.packages["aurion-branding"] / "postinst").read_text(encoding="utf-8")
        self.assertRegex(postinst, r"aurion\.plymouth 1[2-9]\d")
        prerm = (self.packages["aurion-branding"] / "prerm").read_text(encoding="utf-8")
        self.assertIn("--remove default.plymouth", prerm)

    def test_generated_artwork_is_not_committed(self) -> None:
        # PNG files are rendered at build time from the SVG sources.
        committed = subprocess.run(["git", "ls-files", "*.png"], cwd=ROOT, capture_output=True, text=True,
                                   check=True).stdout.split()
        self.assertEqual([f for f in committed if f.startswith(("branding/", "desktop/"))], [])

    def test_settings_conflicts_with_kubuntu_settings(self) -> None:
        text = (self.packages["aurion-settings"] / "control").read_text(encoding="utf-8")
        self.assertIn("kubuntu-settings-desktop", field(text, "Conflicts"))


class TestBuildScripts(unittest.TestCase):
    def test_build_packages_lists_sources(self) -> None:
        result = run_script("build-packages.sh", "--list")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(set(result.stdout.split()), set(source_packages()))

    def test_build_packages_rejects_unknown_option(self) -> None:
        self.assertEqual(run_script("build-packages.sh", "--frobnicate").returncode, 2)

    def test_test_packages_refuses_without_confirmation(self) -> None:
        result = run_script("test-packages.sh")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("without --yes", result.stdout)


if __name__ == "__main__":
    unittest.main()
