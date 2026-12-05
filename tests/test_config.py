# SPDX-License-Identifier: GPL-3.0-or-later
"""aurion.conf content checks."""

import re
import unittest

from aurion_testlib import ROOT, load_conf

REQUIRED_KEYS = {
    "AURION_NAME", "AURION_ID", "AURION_SLOGAN", "AURION_VERSION", "AURION_CODENAME",
    "AURION_HOME_URL", "AURION_BUG_URL", "AURION_BASE_ID", "AURION_BASE_VERSION",
    "AURION_BASE_CODENAME", "AURION_ARCH", "AURION_DESKTOP", "AURION_PLASMA_MAJOR",
    "AURION_QT_MAJOR", "AURION_PKG_PREFIX", "AURION_MAINTAINER",
}

# Ubuntu LTS releases the project may target, with their desktop stack.
KNOWN_BASES = {
    ("24.04", "noble"): {"plasma": "5", "qt": "5"},
    ("26.04", "resolute"): {"plasma": "6", "qt": "6"},
}


class TestConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conf = load_conf()

    def test_required_keys(self) -> None:
        self.assertEqual(REQUIRED_KEYS - self.conf.keys(), set())

    def test_identity(self) -> None:
        self.assertEqual(self.conf["AURION_NAME"], "AURION OS")
        self.assertEqual(self.conf["AURION_SLOGAN"], "A new generation of computing.")

    def test_version_is_semver(self) -> None:
        self.assertRegex(self.conf["AURION_VERSION"], r"^\d+\.\d+\.\d+$")

    def test_ids_are_debian_safe(self) -> None:
        # os-release ID and Debian package names: lowercase, digits, -, ., +
        for key in ("AURION_ID", "AURION_PKG_PREFIX", "AURION_CODENAME"):
            with self.subTest(key=key):
                self.assertRegex(self.conf[key], r"^[a-z0-9][a-z0-9.+-]*$")

    def test_base_matches_desktop_stack(self) -> None:
        base = (self.conf["AURION_BASE_VERSION"], self.conf["AURION_BASE_CODENAME"])
        self.assertIn(base, KNOWN_BASES, "unknown base release/codename pair")
        self.assertEqual(self.conf["AURION_BASE_ID"], "ubuntu")
        self.assertEqual(self.conf["AURION_PLASMA_MAJOR"], KNOWN_BASES[base]["plasma"])
        self.assertEqual(self.conf["AURION_QT_MAJOR"], KNOWN_BASES[base]["qt"])

    def test_urls_are_https(self) -> None:
        for key in ("AURION_HOME_URL", "AURION_BUG_URL"):
            self.assertTrue(self.conf[key].startswith("https://"), key)

    def test_parser_rejects_shell_code(self) -> None:
        bad = ROOT / "tests" / "_bad.conf"
        try:
            for payload in ('AURION_X="$(id)"', 'AURION_X="`id`"', "AURION_X=unquoted", 'export AURION_X="a"'):
                with self.subTest(payload=payload):
                    bad.write_text(payload + "\n", encoding="utf-8")
                    with self.assertRaises(ValueError):
                        load_conf(bad)
        finally:
            bad.unlink(missing_ok=True)

    def test_no_secrets_in_config(self) -> None:
        text = (ROOT / "aurion.conf").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"(?i)(password|secret|token|api[_-]?key)\s*=", text))


if __name__ == "__main__":
    unittest.main()
