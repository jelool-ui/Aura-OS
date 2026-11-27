# SPDX-License-Identifier: GPL-3.0-or-later
"""system/aurion-desktop/kubuntu-seeds.py and the committed seeds."""

import importlib.util
import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from aurion_testlib import ROOT

TOOL = ROOT / "system" / "aurion-desktop" / "kubuntu-seeds.py"
_spec = importlib.util.spec_from_file_location("kubuntu_seeds", TOOL)
seeds = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(seeds)

CONTROL = """Package: kubuntu-desktop
Version: 1.496
Depends: plasma-desktop, kubuntu-settings-desktop, sddm (>= 0.21) | lightdm,
 kwin-wayland
Recommends: dolphin, kubuntu-wallpapers, konsole

Package: kubuntu-desktop
Version: 1.450
Depends: old-package
"""
BRANDING = {"kubuntu-settings-desktop", "kubuntu-wallpapers", "fonts-ubuntu",
            "plymouth-theme-kubuntu-logo", "plymouth-theme-kubuntu-text"}


class TestParsing(unittest.TestCase):
    def test_package_name(self) -> None:
        self.assertEqual(seeds.package_name("sddm (>= 0.21) | lightdm"), "sddm")
        self.assertEqual(seeds.package_name("python3:any"), "python3")

    def test_newest_stanza_and_folded_lines(self) -> None:
        control = seeds.parse_control(CONTROL)
        self.assertEqual(control["Depends"],
                         ["plasma-desktop", "kubuntu-settings-desktop", "sddm (>= 0.21) | lightdm", "kwin-wayland"])
        self.assertEqual(control["Recommends"], ["dolphin", "kubuntu-wallpapers", "konsole"])


class TestWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "control").write_text(CONTROL, encoding="utf-8")
        (self.tmp / "excluded.list").write_text(
            "kubuntu-settings-desktop  # branding\nkubuntu-wallpapers  # branding\n", encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp)

    def run_tool(self, *args: str) -> tuple[int, str]:
        out = io.StringIO()
        with redirect_stdout(out):
            code = seeds.main([*args, "--control", str(self.tmp / "control"), "--seeds", str(self.tmp)])
        return code, out.getvalue()

    def test_write_then_check(self) -> None:
        self.assertEqual(self.run_tool("--write")[0], 0)
        self.assertEqual(seeds.read_list(self.tmp / "depends.list"),
                         ["plasma-desktop", "sddm (>= 0.21) | lightdm", "kwin-wayland"])
        self.assertEqual(seeds.read_list(self.tmp / "recommends.list"), ["dolphin", "konsole"])
        self.assertEqual(self.run_tool("--check"), (0, "Seeds match kubuntu-desktop.\n"))

    def test_drift_is_reported(self) -> None:
        self.run_tool("--write")
        (self.tmp / "control").write_text(CONTROL.replace("kwin-wayland", "kwin-wayland, new-thing"),
                                          encoding="utf-8")
        code, output = self.run_tool("--check")
        self.assertEqual(code, 1)
        self.assertIn("Depends: new in kubuntu-desktop: new-thing", output)

    def test_obsolete_exclusion_is_reported(self) -> None:
        self.run_tool("--write")
        with (self.tmp / "excluded.list").open("a", encoding="utf-8") as f:
            f.write("gone-package  # was branding\n")
        code, output = self.run_tool("--check")
        self.assertEqual(code, 1)
        self.assertIn("gone-package is no longer used", output)


class TestCommittedSeeds(unittest.TestCase):
    def test_no_branding_in_seeds(self) -> None:
        for name in ("depends.list", "recommends.list"):
            entries = {seeds.package_name(r) for r in seeds.read_list(seeds.SEEDS / name)}
            with self.subTest(seed=name):
                self.assertEqual(entries & BRANDING, set())
                self.assertGreater(len(entries), 50)

    def test_every_branding_package_is_excluded_with_a_reason(self) -> None:
        lines = [l for l in (seeds.SEEDS / "excluded.list").read_text(encoding="utf-8").splitlines()
                 if l and not l.startswith("#")]
        self.assertEqual({l.split()[0] for l in lines}, BRANDING)
        for line in lines:
            with self.subTest(line=line):
                self.assertRegex(line, r"#\s*\S")


if __name__ == "__main__":
    unittest.main()
