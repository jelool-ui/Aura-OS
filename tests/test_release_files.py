# SPDX-License-Identifier: GPL-3.0-or-later
"""system/aurion-base-files/generate-release-files.py."""

import importlib.util
import io
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from aurion_testlib import ROOT, load_conf

SCRIPT = ROOT / "system" / "aurion-base-files" / "generate-release-files.py"
_spec = importlib.util.spec_from_file_location("generate_release_files", SCRIPT)
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)

# os-release(5): KEY=value, value optionally double-quoted, no unescaped specials.
OS_RELEASE_LINE = re.compile(r'^[A-Z][A-Z0-9_]*=("[^"$`\\]*"|[A-Za-z0-9._:+-]+)$')


def parse_os_release(text: str) -> dict[str, str]:
    values = {}
    for line in text.splitlines():
        key, _, value = line.partition("=")
        values[key] = value.strip('"')
    return values


class TestReleaseFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conf = load_conf()
        cls.files = gen.render(gen.load_conf(ROOT / "aurion.conf"))
        cls.os_release = parse_os_release(cls.files["os-release"])

    def test_outputs(self) -> None:
        self.assertEqual(set(self.files), {"os-release", "lsb-release", "issue", "issue.net"})

    def test_os_release_syntax(self) -> None:
        for line in self.files["os-release"].splitlines():
            with self.subTest(line=line):
                self.assertRegex(line, OS_RELEASE_LINE)

    def test_identity(self) -> None:
        self.assertEqual(self.os_release["ID"], self.conf["AURION_ID"])
        self.assertEqual(self.os_release["NAME"], self.conf["AURION_NAME"])
        self.assertEqual(self.os_release["VERSION_ID"], self.conf["AURION_VERSION"])
        self.assertEqual(self.os_release["PRETTY_NAME"], f'{self.conf["AURION_NAME"]} {self.conf["AURION_VERSION"]}')
        self.assertIn(self.conf["AURION_CODENAME"].capitalize(), self.os_release["VERSION"])
        self.assertEqual(self.os_release["HOME_URL"], self.conf["AURION_HOME_URL"])
        self.assertEqual(self.os_release["BUG_REPORT_URL"], self.conf["AURION_BUG_URL"])

    def test_ubuntu_compatibility(self) -> None:
        # lsb_release -cs prints VERSION_CODENAME; third-party repositories rely on it.
        self.assertEqual(self.os_release["VERSION_CODENAME"], self.conf["AURION_BASE_CODENAME"])
        self.assertEqual(self.os_release["UBUNTU_CODENAME"], self.conf["AURION_BASE_CODENAME"])
        self.assertEqual(self.os_release["ID_LIKE"].split(), ["ubuntu", "debian"])

    def test_logo_names_the_icon_shipped_by_aurion_branding(self) -> None:
        self.assertEqual(self.os_release["LOGO"], "aurion-logo")
        rules = (ROOT / "branding" / "aurion-branding" / "debian" / "rules").read_text(encoding="utf-8")
        self.assertIn("icons/hicolor/scalable/apps/aurion-logo.svg", rules)

    def test_lsb_release(self) -> None:
        lsb = parse_os_release(self.files["lsb-release"])
        self.assertEqual(lsb["DISTRIB_CODENAME"], self.conf["AURION_BASE_CODENAME"])
        self.assertEqual(lsb["DISTRIB_RELEASE"], self.conf["AURION_VERSION"])

    def test_issue_files(self) -> None:
        pretty = self.os_release["PRETTY_NAME"]
        self.assertEqual(self.files["issue"], f"{pretty} \\n \\l\n\n")
        self.assertEqual(self.files["issue.net"], f"{pretty}\n")

    def test_cli_writes_files(self) -> None:
        out = Path(tempfile.mkdtemp())
        try:
            self.assertEqual(gen.main(["--conf", str(ROOT / "aurion.conf"), "--out", str(out)]), 0)
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["issue", "issue.net", "lsb-release", "os-release"])
        finally:
            shutil.rmtree(out)

    def test_rejects_invalid_config(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        try:
            bad = tmp / "bad.conf"
            bad.write_text('AURION_NAME="$(id)"\n', encoding="utf-8")
            errors = io.StringIO()
            with redirect_stderr(errors):
                self.assertEqual(gen.main(["--conf", str(bad), "--out", str(tmp / "o")]), 1)
            self.assertIn("invalid line", errors.getvalue())
            incomplete = tmp / "incomplete.conf"
            incomplete.write_text('AURION_NAME="X"\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                gen.load_conf(incomplete)
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
