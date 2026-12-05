# SPDX-License-Identifier: GPL-3.0-or-later
"""APT archive: keyring packages, signing key script, signed archive."""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from aurion_testlib import ROOT, load_conf

PKG = ROOT / "system" / "aurion-archive-keyring"
SCRIPTS = ROOT / "scripts"
HAVE_GPG = all(shutil.which(tool) for tool in ("gpg", "gpgv", "apt-ftparchive", "dpkg-deb", "xz"))


def paragraphs(text: str) -> list[dict[str, str]]:
    result = []
    for block in re.split(r"\n\s*\n", text.strip()):
        fields: dict[str, str] = {}
        key = None
        for line in block.splitlines():
            if line.startswith((" ", "\t")) and key:
                fields[key] += "\n" + line.strip()
            elif ":" in line and not line.startswith("#"):
                key, _, value = line.partition(":")
                fields[key] = value.strip()
        result.append(fields)
    return result


def make_key(home: Path) -> None:
    subprocess.run([str(SCRIPTS / "make-signing-key.sh"), "--home", str(home), "--no-passphrase",
                    "--uid", "AURION unit test <test@invalid>"], check=True, capture_output=True)


def make_deb(directory: Path, name: str, version: str = "1.0") -> Path:
    tree = directory / f"{name}-tree"
    (tree / "DEBIAN").mkdir(parents=True)
    (tree / "DEBIAN" / "control").write_text(
        f"Package: {name}\nVersion: {version}\nArchitecture: all\n"
        "Maintainer: test <test@invalid>\nDescription: test package\n")
    deb = directory / f"{name}_{version}_all.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(tree), str(deb)], check=True, capture_output=True)
    return deb


class TestKeyringPackage(unittest.TestCase):
    def setUp(self) -> None:
        self.conf = load_conf()
        self.control = paragraphs((PKG / "debian" / "control").read_text())

    def test_binary_packages(self) -> None:
        names = [p["Package"] for p in self.control[1:]]
        self.assertEqual(names, ["aurion-archive-keyring", "aurion-apt-source"])
        source = self.control[2]
        # Debian policy (lintian package-installs-apt-sources): only packages
        # named *-apt-source may install files in sources.list.d.
        self.assertTrue(source["Package"].endswith("-apt-source"))
        self.assertIn("aurion-archive-keyring (= ${source:Version})", source["Depends"])

    def test_sources_template(self) -> None:
        text = (PKG / "files" / "aurion.sources.in").read_text()
        fields = paragraphs("\n".join(line for line in text.splitlines() if not line.startswith("#")))[0]
        self.assertEqual(fields["Types"], "deb")
        self.assertEqual(fields["URIs"], "@AURION_REPO_URL@")
        self.assertEqual(fields["Suites"], "@AURION_SUITE@")
        self.assertEqual(fields["Components"], "main")
        self.assertEqual(fields["Signed-By"], "/usr/share/keyrings/aurion-archive-keyring.gpg")
        rules = (PKG / "debian" / "rules").read_text()
        self.assertIn("$(PKG)/usr/share/keyrings/aurion-archive-keyring.gpg", rules)
        self.assertIn("$(SRC_PKG)/etc/apt/sources.list.d/aurion.sources", rules)

    def test_repo_url(self) -> None:
        url = self.conf["AURION_REPO_URL"]
        self.assertTrue(url.startswith("https://"), url)
        self.assertTrue(url.endswith("/"), url)

    def test_committed_key_is_public(self) -> None:
        key = PKG / "keys" / "aurion-archive-keyring.asc"
        if key.exists():
            text = key.read_text()
            self.assertIn("BEGIN PGP PUBLIC KEY BLOCK", text)
            self.assertNotIn("PRIVATE KEY BLOCK", text)

    def test_no_secret_key_in_repository(self) -> None:
        armor = b"-----BEGIN PGP " + b"PRIVATE KEY BLOCK-----"  # split: not found in this file
        files = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others",
                                "--exclude-standard"], check=True, capture_output=True).stdout.split(b"\0")
        for name in filter(None, files):
            path = ROOT / name.decode()
            if path.is_file() and path.stat().st_size < 5_000_000:
                with self.subTest(path=name.decode()):
                    self.assertNotIn(armor, path.read_bytes())


@unittest.skipUnless(HAVE_GPG, "gpg, gpgv, apt-utils or xz-utils not installed (profile repo)")
class TestSigningAndPublishing(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp())
        cls.key = cls.tmp / "key"
        make_key(cls.key)

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def gpg_colons(self, *args: str, home: Path | None = None) -> list[list[str]]:
        env = dict(os.environ, GNUPGHOME=str(home or self.key))
        out = subprocess.run(["gpg", "--batch", "--with-colons", *args], check=True, capture_output=True,
                             text=True, env=env).stdout
        return [line.split(":") for line in out.splitlines()]

    def test_key_layout(self) -> None:
        rows = self.gpg_colons("--list-secret-keys")
        sec = next(r for r in rows if r[0] == "sec")
        ssb = [r for r in rows if r[0] == "ssb"]
        # Lower case: the key's own capabilities (upper case: whole key).
        self.assertEqual("".join(c for c in sec[11] if c.islower()), "c", "primary key: certification only")
        self.assertEqual(len(ssb), 1)
        self.assertIn("s", ssb[0][11])
        self.assertEqual(sec[3], "22", "Ed25519")
        self.assertNotEqual(ssb[0][6], "", "signing subkey expires")

    def test_exported_subkey_has_no_primary_secret(self) -> None:
        home = self.tmp / "import"
        home.mkdir(mode=0o700)
        subprocess.run(["gpg", "--homedir", str(home), "--batch", "--quiet", "--import",
                        str(self.key / "aurion-signing-subkey.asc")], check=True, capture_output=True)
        rows = self.gpg_colons("--list-secret-keys", home=home)
        sec = next(r for r in rows if r[0] == "sec")
        ssb = next(r for r in rows if r[0] == "ssb")
        self.assertEqual(sec[14], "#", "primary secret key must not be exported")
        self.assertNotEqual(ssb[14], "#")
        self.assertEqual(oct((self.key / "aurion-signing-subkey.asc").stat().st_mode & 0o777), "0o600")

    def test_public_export(self) -> None:
        text = (self.key / "aurion-archive-keyring.asc").read_text()
        self.assertIn("BEGIN PGP PUBLIC KEY BLOCK", text)

    def test_existing_home_is_refused(self) -> None:
        result = subprocess.run([str(SCRIPTS / "make-signing-key.sh"), "--home", str(self.key), "--no-passphrase"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("never overwritten", result.stderr)

    def test_passphrase_needs_a_terminal(self) -> None:
        # The passphrase is typed in the terminal (no graphical pinentry, so it
        # also works in Termux); without one the script stops and leaves nothing.
        home = self.tmp / "no-tty"
        result = subprocess.run([str(SCRIPTS / "make-signing-key.sh"), "--home", str(home)],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("terminal", result.stderr)
        self.assertFalse(home.exists())

    def publish(self, debs: Path, out: Path, key_home: Path | None = None) -> subprocess.CompletedProcess:
        home = key_home or self.key
        return subprocess.run([str(SCRIPTS / "publish-repo.sh"), "--debs", str(debs), "--out", str(out),
                               "--key-file", str(home / "aurion-signing-subkey.asc"),
                               "--public-key", str(self.key / "aurion-archive-keyring.asc")],
                              capture_output=True, text=True)

    def test_publish_signed_archive(self) -> None:
        debs = self.tmp / "debs-ok"
        debs.mkdir()
        make_deb(debs, "aurion-unittest")
        out = self.tmp / "repo"
        result = self.publish(debs, out)
        self.assertEqual(result.returncode, 0, result.stderr)
        suite = load_conf()["AURION_BASE_CODENAME"]
        dist = out / "dists" / suite
        release = (dist / "Release").read_text()
        self.assertIn("Origin: AURION OS", release)
        self.assertIn(f"Suite: {suite}", release)
        self.assertIn("Components: main", release)
        self.assertIn("main/binary-amd64/Packages.xz", release)
        self.assertTrue((out / "pool/main/a/aurion-unittest/aurion-unittest_1.0_all.deb").is_file())
        self.assertIn("Package: aurion-unittest", (dist / "main/binary-amd64/Packages").read_text())
        keyring = self.tmp / "keyring.gpg"
        subprocess.run(["gpg", "--batch", "--yes", "--dearmor", "--output", str(keyring),
                        str(self.key / "aurion-archive-keyring.asc")], check=True)
        for args in (["InRelease"], ["Release.gpg", "Release"]):
            check = subprocess.run(["gpgv", "--keyring", str(keyring), *[str(dist / a) for a in args]],
                                   capture_output=True)
            self.assertEqual(check.returncode, 0, args)
        self.assertEqual((out / "aurion-archive-keyring.asc").read_text(),
                         (self.key / "aurion-archive-keyring.asc").read_text())
        self.check_index(out / "index.html", suite)

    def check_index(self, index: Path, suite: str) -> None:
        """The home page: well-formed, self-contained, with the real fingerprint and setup."""
        from html.parser import HTMLParser

        conf = load_conf()
        text = index.read_text()
        shown = subprocess.run(["gpg", "--batch", "--with-colons", "--show-keys",
                                str(self.key / "aurion-archive-keyring.asc")],
                               capture_output=True, text=True, check=True).stdout
        fpr = next(line.split(":")[9] for line in shown.splitlines() if line.startswith("fpr:"))
        groups = [fpr[i:i + 4] for i in range(0, 40, 4)]
        self.assertIn(" ".join(groups[:5]) + "  " + " ".join(groups[5:]), text)
        self.assertIn(f"URIs: {conf['AURION_REPO_URL']}", text)
        self.assertIn(f"Suites: {suite}", text)
        self.assertIn('href="aurion-archive-keyring.asc"', text)
        self.assertIn(f'href="dists/{suite}/InRelease"', text)
        self.assertIn(f'href="{conf["AURION_HOME_URL"]}/releases"', text)
        self.assertNotRegex(text, r'(src|href)="(https?:)?//(?!github\.com/)', "no external resources")

        class Checker(HTMLParser):
            VOID = {"meta", "br", "img", "link", "hr", "input"}

            def __init__(self) -> None:
                super().__init__()
                self.stack: list[str] = []

            def handle_starttag(self, tag: str, attrs: list) -> None:
                if tag not in self.VOID:
                    self.stack.append(tag)

            def handle_endtag(self, tag: str) -> None:
                assert self.stack and self.stack[-1] == tag, f"unbalanced </{tag}> in {self.stack}"
                self.stack.pop()

        checker = Checker()
        checker.feed(text)
        checker.close()
        self.assertEqual(checker.stack, [], "unclosed tags")

    def test_publish_refuses_foreign_packages(self) -> None:
        debs = self.tmp / "debs-foreign"
        debs.mkdir()
        make_deb(debs, "firefox")
        result = self.publish(debs, self.tmp / "repo-foreign")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("only aurion-* packages", result.stderr)

    def test_publish_refuses_other_key(self) -> None:
        other = self.tmp / "other"
        make_key(other)
        debs = self.tmp / "debs-other"
        debs.mkdir()
        make_deb(debs, "aurion-unittest")
        result = self.publish(debs, self.tmp / "repo-other", key_home=other)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no secret signing key", result.stderr)


if __name__ == "__main__":
    unittest.main()
