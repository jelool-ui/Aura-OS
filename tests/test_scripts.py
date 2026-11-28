# SPDX-License-Identifier: GPL-3.0-or-later
"""Functional tests of the scripts in scripts/ (run them for real)."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from aurion_testlib import ROOT, load_conf, run_script

CONF = load_conf()
BASE = f'{CONF["AURION_BASE_ID"]} {CONF["AURION_BASE_VERSION"]}'
REF_OS_RELEASE = f'ID={CONF["AURION_BASE_ID"]}\nVERSION_ID="{CONF["AURION_BASE_VERSION"]}"\n'


class TempDirTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="aurion-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name: str, content: str) -> Path:
        path = self.tmp / name
        path.write_text(content, encoding="utf-8")
        return path


class TestCheckDeps(TempDirTestCase):
    def deps(self, *args: str):
        return run_script("check-deps.sh", *args, env={"AURION_DEPS_DIR": str(self.tmp)})

    def test_real_manifests_are_well_formed(self) -> None:
        for manifest in sorted((ROOT / "scripts" / "deps").glob("*.list")):
            for lineno, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
                if not line or line.startswith("#"):
                    continue
                with self.subTest(manifest=manifest.name, line=lineno):
                    fields = line.split("|")
                    self.assertEqual(len(fields), 3, line)
                    self.assertTrue(all(f.strip() for f in fields), line)
                    self.assertRegex(fields[1], r"^[a-z0-9][a-z0-9.+-]+$", "invalid Debian package name")

    def test_all_present_exits_zero(self) -> None:
        self.write("ok.list", "# comment\nbash|bash|shell\nsh|dash|posix shell\n")
        result = self.deps("--profile", "ok")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("All 2 dependencies present", result.stdout)

    def test_missing_command_exits_one_and_suggests_install(self) -> None:
        self.write("bad.list", "bash|bash|shell\naurion-no-such-tool|aurion-fake-pkg|fake\n")
        result = self.deps("--profile", "bad")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("aurion-no-such-tool missing (package: aurion-fake-pkg)", result.stdout)
        self.assertIn("apt-get install -y --no-install-recommends aurion-fake-pkg", result.stdout)

    def test_missing_package_only_entry(self) -> None:
        if shutil.which("dpkg-query") is None:
            self.skipTest("dpkg-query not available")
        self.write("pkg.list", "-|aurion-fake-pkg-only|fake package\n")
        result = self.deps("--profile", "pkg")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("aurion-fake-pkg-only missing", result.stdout)

    def test_profiles_can_be_comma_separated_and_deduplicated(self) -> None:
        self.write("a.list", "x-missing-1|aurion-dup|a\n")
        self.write("b.list", "x-missing-2|aurion-dup|b\n")
        result = self.deps("--profile", "a,b")
        self.assertEqual(result.returncode, 1)
        self.assertIn("2 of 2 dependencies missing", result.stdout)
        self.assertIn("--no-install-recommends aurion-dup\n", result.stdout)

    def test_available_mode(self) -> None:
        if shutil.which("apt-cache") is None:
            self.skipTest("apt-cache not available")
        self.write("avail.list", "bash|bash|shell\n-|aurion-not-in-any-archive|fake\n")
        result = self.deps("--profile", "avail", "--available")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("aurion-not-in-any-archive not available", result.stdout)
        self.assertIn("1 of 2 packages unavailable", result.stdout)

        self.write("good.list", "bash|bash|shell\n")
        result = self.deps("--profile", "good", "--available")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("All 1 packages available", result.stdout)

    def test_unknown_profile_is_usage_error(self) -> None:
        result = self.deps("--profile", "nope")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown profile 'nope'", result.stdout)

    def test_malformed_entry_is_usage_error(self) -> None:
        self.write("broken.list", "justacommand\n")
        self.assertEqual(self.deps("--profile", "broken").returncode, 2)

    def test_unknown_option_is_usage_error(self) -> None:
        self.assertEqual(self.deps("--frobnicate").returncode, 2)

    def test_list_profiles(self) -> None:
        result = run_script("check-deps.sh", "--list")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.split(), ["core", "desktop", "iso", "lint", "packaging", "repo", "vm"])

    def test_help(self) -> None:
        result = run_script("check-deps.sh", "--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stdout)


class TestCheckEnv(TempDirTestCase):
    def env_check(self, os_release: str, *args: str):
        path = self.write("os-release", os_release)
        return run_script("check-env.sh", *args, env={"AURION_OS_RELEASE": str(path)})

    def test_reference_host_detected(self) -> None:
        result = self.env_check(REF_OS_RELEASE)
        self.assertIn(f"OS: {BASE} (reference build host)", result.stdout)

    def test_other_os_warns_but_passes(self) -> None:
        result = self.env_check('ID=fedora\nVERSION_ID="41"\n')
        self.assertIn(f"reference host is {BASE}", result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_strict_turns_warnings_into_failure(self) -> None:
        result = self.env_check('ID=fedora\nVERSION_ID="41"\n', "--strict")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("treated as failures (--strict)", result.stdout)

    def test_os_release_is_not_executed(self) -> None:
        marker = self.tmp / "pwned"
        result = self.env_check(f"{REF_OS_RELEASE}touch {marker}\n")
        self.assertFalse(marker.exists(), "os-release content was executed")
        self.assertIn("reference build host", result.stdout)

    def test_unknown_option_is_usage_error(self) -> None:
        self.assertEqual(run_script("check-env.sh", "--nope").returncode, 2)


class TestConfigLoader(TempDirTestCase):
    """scripts/lib/common.sh must refuse anything but plain assignments."""

    def load(self, content: str):
        conf = self.write("test.conf", content)
        driver = self.write("driver.sh", (
            "set -Eeuo pipefail\n"
            f"source '{ROOT}/scripts/lib/common.sh'\n"
            "aurion_load_config\n"
            'echo "NAME=${AURION_NAME:-unset}"\n'
        ))
        return subprocess.run(["bash", str(driver)], env={"AURION_CONF": str(conf), "PATH": "/usr/bin:/bin",
                                                         "NO_COLOR": "1"},
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)

    def test_valid_config_loads(self) -> None:
        result = self.load('# c\n\nAURION_NAME="Test OS"\n')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("NAME=Test OS", result.stdout)

    def test_project_config_loads(self) -> None:
        conf = (ROOT / "aurion.conf").read_text(encoding="utf-8")
        result = self.load(conf)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("NAME=AURION OS", result.stdout)

    def test_command_substitution_rejected(self) -> None:
        marker = self.tmp / "pwned"
        result = self.load(f'AURION_NAME="$(touch {marker})"\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(marker.exists())
        self.assertIn("invalid line", result.stdout)

    def test_foreign_variable_rejected(self) -> None:
        result = self.load('PATH="/tmp"\n')
        self.assertNotEqual(result.returncode, 0)


class TestLint(unittest.TestCase):
    def test_repository_passes_lint(self) -> None:
        for tool in ("shellcheck", "yamllint"):
            if shutil.which(tool) is None:
                self.skipTest(f"{tool} not installed")
        result = run_script("lint.sh")
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
