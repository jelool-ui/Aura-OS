# SPDX-License-Identifier: GPL-3.0-or-later
"""Repository layout and file-convention checks."""

import os
import unittest

from aurion_testlib import ROOT, SCRIPTS

MODULE_DIRS = ["system", "desktop", "branding", "installer", "applications", "scripts", "tests", "docs"]
ROOT_FILES = ["README.md", "CHANGELOG.md", "LICENSE", "ARCHITECTURE.md", "aurion.conf", ".editorconfig", ".gitignore"]
DOCS = ["CODING_CONVENTIONS.md", "DEPENDENCIES.md", "BUILD.md", "TECHNICAL_PLAN.md"]


class TestLayout(unittest.TestCase):
    def test_module_directories_are_documented(self) -> None:
        for name in MODULE_DIRS:
            with self.subTest(module=name):
                self.assertTrue((ROOT / name).is_dir(), f"missing directory {name}/")
                readme = ROOT / name / "README.md"
                self.assertTrue(readme.is_file(), f"missing {name}/README.md")
                self.assertGreater(len(readme.read_text(encoding="utf-8").strip()), 200,
                                   f"{name}/README.md is too short to document the module")

    def test_root_files_exist(self) -> None:
        for name in ROOT_FILES:
            with self.subTest(file=name):
                self.assertTrue((ROOT / name).is_file(), f"missing {name}")

    def test_docs_exist(self) -> None:
        for name in DOCS:
            with self.subTest(doc=name):
                self.assertTrue((ROOT / "docs" / name).is_file(), f"missing docs/{name}")

    def test_validation_workflow_exists(self) -> None:
        self.assertTrue((ROOT / ".github" / "workflows" / "validate.yml").is_file())

    def test_license_is_gpl3(self) -> None:
        text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("GNU GENERAL PUBLIC LICENSE", text)
        self.assertIn("Version 3, 29 June 2007", text)


class TestScriptConventions(unittest.TestCase):
    def executable_scripts(self) -> list:
        return sorted(p for p in SCRIPTS.glob("*.sh"))

    def test_scripts_found(self) -> None:
        self.assertGreaterEqual(len(self.executable_scripts()), 3)

    def test_scripts_are_executable_and_strict(self) -> None:
        for path in self.executable_scripts():
            with self.subTest(script=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertTrue(os.access(path, os.X_OK), "not executable")
                self.assertTrue(text.startswith("#!/usr/bin/env bash\n"), "wrong shebang")
                self.assertIn("SPDX-License-Identifier: GPL-3.0-or-later", text)
                self.assertIn("set -Eeuo pipefail", text)

    def test_library_is_not_executable(self) -> None:
        lib = SCRIPTS / "lib" / "common.sh"
        self.assertFalse(os.access(lib, os.X_OK), "scripts/lib/common.sh must be sourced, not executed")

    def test_no_crlf_line_endings(self) -> None:
        for path in list(SCRIPTS.rglob("*.sh")) + list(SCRIPTS.rglob("*.list")):
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertNotIn(b"\r\n", path.read_bytes())


if __name__ == "__main__":
    unittest.main()
