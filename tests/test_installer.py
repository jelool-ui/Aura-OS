# SPDX-License-Identifier: GPL-3.0-or-later
"""Installer: Calamares configuration, branding generator, live integration."""

import importlib.util
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from aurion_testlib import ROOT

try:
    import yaml
except ImportError:  # python3-yaml comes with yamllint (lint profile)
    yaml = None

PKG = ROOT / "installer" / "aurion-calamares-settings"
CALAMARES = PKG / "calamares"
MODULES = CALAMARES / "modules"
SCHEMAS = Path("/usr/lib/x86_64-linux-gnu/calamares/modules")

_spec = importlib.util.spec_from_file_location("make_branding", PKG / "make-branding.py")
branding = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(branding)


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@unittest.skipIf(yaml is None, "python3-yaml not installed")
class TestSettings(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.settings = load_yaml(CALAMARES / "settings.conf")
        cls.show = [m for step in cls.settings["sequence"] for m in step.get("show", [])]
        cls.exec = [m for step in cls.settings["sequence"] for m in step.get("exec", [])]

    def test_branding_and_pages(self) -> None:
        self.assertEqual(self.settings["branding"], "aurion")
        self.assertEqual(self.show, ["welcome", "locale", "keyboard", "partition", "users", "summary",
                                     "finished"])
        self.assertTrue(self.settings["prompt-install"])
        self.assertFalse(self.settings["oem-setup"])

    def test_instances_have_configs(self) -> None:
        ids = set()
        for instance in self.settings["instances"]:
            ids.add(f"{instance['module']}@{instance['id']}")
            self.assertTrue((MODULES / instance["config"]).is_file(), instance["config"])
        for module in self.exec:
            if "@" in module:
                self.assertIn(module, ids)

    def test_every_config_file_is_used(self) -> None:
        used = {i["config"] for i in self.settings["instances"]}
        used |= {f"{m}.conf" for m in self.show + self.exec if "@" not in m}
        for conf in MODULES.glob("*.conf"):
            self.assertIn(conf.name, used, f"{conf.name} is not referenced by settings.conf")

    def test_exec_order(self) -> None:
        order = {m: i for i, m in enumerate(self.exec)}
        # The target exists before it is configured; live packages are gone
        # before the initramfs is generated; bootloader packages are right
        # before the bootloader; the target is unmounted last.
        self.assertLess(order["partition"], order["mount"])
        self.assertLess(order["mount"], order["unpackfs"])
        self.assertLess(order["unpackfs"], order["users"])
        self.assertLess(order["packages"], order["initramfs"])
        # grub-pc -> grub-efi-amd64 must not undo grubcfg (found in QEMU).
        self.assertLess(order["contextualprocess@bootloader_packages"], order["grubcfg"])
        self.assertLess(order["grubcfg"], order["bootloader"])
        self.assertEqual(self.exec[-1], "umount")

    def test_live_packages_removed_not_boot_packages(self) -> None:
        packages = load_yaml(MODULES / "packages.conf")
        self.assertEqual(packages["backend"], "apt")
        self.assertFalse(packages["update_db"], "the installation must work offline")
        removed = packages["operations"][0]["remove"]
        for name in ("casper", "aurion-calamares-settings", "calamares"):
            self.assertIn(name, removed)
        self.assertFalse([p for p in removed if p.startswith(("grub", "shim", "linux", "cryptsetup"))])
        self.assertEqual(len(packages["operations"]), 1, "nothing may be installed from the network")

    def test_bootloader(self) -> None:
        conf = load_yaml(MODULES / "bootloader.conf")
        self.assertEqual(conf["efiBootLoader"], "grub")
        # The Canonical-signed GRUB looks for its configuration in EFI/ubuntu.
        self.assertEqual(conf["efiBootloaderId"], "ubuntu")
        context = load_yaml(MODULES / "bootloader_packages_context.conf")
        efi = context["firmwareType"]["efi"][0]["command"]
        self.assertIn("/cdrom/pool/main/g/grub2/grub-efi-amd64_", efi)
        # apt 3.1 fails on a local .deb with --no-download (found in QEMU).
        self.assertNotIn("--no-download", efi)
        # Purging grub-pc deletes /etc/default/grub (found in QEMU).
        self.assertNotIn("--purge", efi)
        # BIOS keeps the signed GRUB and shim (protected packages in Ubuntu).
        self.assertEqual(context["firmwareType"]["bios"], "-/bin/true")
        self.assertIn("pool/main/g/grub2", (ROOT / "scripts" / "build-iso.sh").read_text())
        mounts = [m["mountPoint"] for m in load_yaml(MODULES / "mount.conf")["extraMounts"]]
        self.assertIn("/cdrom", mounts)

    def test_partitioning_and_users(self) -> None:
        partition = load_yaml(MODULES / "partition.conf")
        self.assertEqual(partition["efiSystemPartition"], "/boot/efi")
        self.assertTrue(partition["enableLuksAutomatedPartitioning"])
        self.assertEqual(partition["luksGeneration"], "luks2")
        users = load_yaml(MODULES / "users.conf")
        self.assertFalse(users["setRootPassword"])
        self.assertFalse(users["doAutologin"])
        self.assertEqual(users["sudoersGroup"], "sudo")
        self.assertIn("sudo", users["defaultGroups"])
        self.assertGreaterEqual(users["passwordRequirements"]["minLength"], 8)
        unpack = load_yaml(MODULES / "unpackfs.conf")["unpack"][0]
        self.assertEqual(unpack["source"], "/cdrom/casper/filesystem.squashfs")

    def test_valid_against_calamares_schemas(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("python3-jsonschema not installed")
        if not SCHEMAS.is_dir():
            self.skipTest("calamares not installed")
        checked = 0
        instances = {i["config"]: i["module"] for i in load_yaml(CALAMARES / "settings.conf")["instances"]}
        for conf in MODULES.glob("*.conf"):
            module = instances.get(conf.name, conf.stem)
            schema = SCHEMAS / module / f"{module}.schema.yaml"
            if schema.is_file():
                jsonschema.validate(load_yaml(conf), load_yaml(schema))
                checked += 1
        self.assertGreater(checked, 5)


class TestBranding(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.conf = branding.load_conf(ROOT / "aurion.conf")
        cls.colors = branding.palette_colors(ROOT / "branding" / "palette" / "aurion-colors.json")
        cls.outputs = branding.render(cls.conf, cls.colors)

    def test_no_placeholder_left(self) -> None:
        for name, content in self.outputs.items():
            self.assertNotRegex(content, r"@[A-Z][A-Z0-9_]*@", name)

    def test_branding_desc(self) -> None:
        desc = self.outputs["branding/branding.desc"]
        self.assertIn('componentName: aurion', desc)
        self.assertIn(f'bootloaderEntryName: "{self.conf["AURION_NAME"]}"', desc)
        self.assertIn(f'version:             "{self.conf["AURION_VERSION"]}"', desc)
        palette = json.loads((ROOT / "branding" / "palette" / "aurion-colors.json").read_text())
        accent = palette["base"][palette["themes"]["dark"]["accent"]]
        self.assertIn(f'SidebarBackgroundCurrent: "{accent}"', desc)
        for image in ("logo.png", "icon.png", "welcome.png"):
            self.assertIn(image, desc)
        self.assertIn("slideshowAPI:            2", desc)
        if yaml is not None:
            self.assertEqual(yaml.safe_load(desc)["strings"]["productName"], self.conf["AURION_NAME"])

    def test_slideshow_translations_match(self) -> None:
        sources = set(re.findall(r'qsTr\("([^"]+)"\)', self.outputs["branding/show.qml"]))
        self.assertGreaterEqual(len(sources), 8)
        ts = self.outputs["branding/lang/calamares-aurion_fr.ts"]
        translated = set(re.findall(r"<source>(.*?)</source>", ts))
        self.assertEqual(sources, translated)
        self.assertNotIn("<translation></translation>", ts)
        self.assertNotIn('type="unfinished"', ts)

    def test_desktop_entry(self) -> None:
        entry = self.outputs["aurion-installer.desktop"]
        self.assertIn(f"Name=Install {self.conf['AURION_NAME']}", entry)
        self.assertIn("Exec=/usr/bin/aurion-installer", entry)
        self.assertIn("Icon=aurion-logo", entry)

    def test_unknown_placeholder_is_an_error(self) -> None:
        with self.assertRaises(ValueError):
            branding.substitute("x @AURION_NOPE@", {}, "test")

    def test_cli(self) -> None:
        out = Path(tempfile.mkdtemp())
        try:
            self.assertEqual(branding.main(["--conf", str(ROOT / "aurion.conf"), "--palette",
                                            str(ROOT / "branding" / "palette" / "aurion-colors.json"),
                                            "--out", str(out)]), 0)
            self.assertTrue((out / "branding" / "show.qml").is_file())
            bad = out / "bad.conf"
            bad.write_text('AURION_NAME="x"\n')
            self.assertEqual(branding.main(["--conf", str(bad), "--palette",
                                            str(ROOT / "branding" / "palette" / "aurion-colors.json"),
                                            "--out", str(out)]), 1)
        finally:
            shutil.rmtree(out)


class TestLiveIntegration(unittest.TestCase):
    def test_packaging(self) -> None:
        rules = (PKG / "debian" / "rules").read_text()
        self.assertIn("/etc/calamares/branding/aurion", rules.replace("$(PKG)", ""))
        self.assertIn("lrelease", rules)
        self.assertIn("scripts/casper-bottom/38aurion_installer", rules)
        self.assertIn("update-initramfs", (PKG / "debian" / "aurion-calamares-settings.triggers").read_text())
        control = (PKG / "debian" / "control").read_text()
        # cracklib-runtime: libpwquality's dictionary check (without it every
        # password was refused with "error loading dictionary").
        for dep in ("calamares", "rsync", "squashfs-tools", "cracklib-runtime"):
            self.assertRegex(control, rf"\n\s+{dep}\b|Depends: {dep}\b")

    def test_launcher(self) -> None:
        launcher = (PKG / "files" / "aurion-installer").read_text()
        self.assertIn("exec sudo", launcher)
        self.assertIn("WAYLAND_DISPLAY", launcher)
        self.assertIn("exec calamares", launcher)
        casper = (PKG / "files" / "casper" / "38aurion_installer").read_text()
        self.assertIn("/home/${USERNAME}/Desktop", casper)
        self.assertIn("0755", casper)

    def test_iso_package_list(self) -> None:
        names = [line.split("#", 1)[0].strip()
                 for line in (ROOT / "installer" / "iso" / "packages.list").read_text().splitlines()]
        for name in ("aurion-calamares-settings", "grub-pc", "grub-efi-amd64-bin", "grub-efi-amd64-signed",
                     "shim-signed", "efibootmgr", "cryptsetup", "cryptsetup-initramfs",
                     # mkfs for the EFI partition and each filesystem offered
                     # (without dosfstools the installation failed in QEMU)
                     "dosfstools", "e2fsprogs", "btrfs-progs", "xfsprogs"):
            self.assertIn(name, names)
        # grub-efi-amd64 conflicts with grub-pc: it is on the ISO pool instead.
        self.assertNotIn("grub-efi-amd64", names)


class TestInstallTestTool(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        spec = importlib.util.spec_from_file_location("test_install_tool", ROOT / "scripts" / "test-install.py")
        cls.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.tool)

    def test_typing_keys(self) -> None:
        self.assertEqual(self.tool.typing_keys("Ab-1!"), ["shift-a", "b", "minus", "1", "shift-1"])
        with self.assertRaises(ValueError):
            self.tool.typing_keys("é")

    def test_points_inside_the_installer_window(self) -> None:
        for name in ("NEXT", "ERASE_DISK", "FULL_NAME", "LOGIN", "HOSTNAME", "PASSWORD",
                     "PASSWORD_AGAIN", "INSTALL_NOW"):
            x, y = getattr(self.tool, name)
            # 1100x750 window centred on 1280x800 (branding.desc windowSize).
            self.assertTrue(90 <= x <= 1190 and 25 <= y <= 775, name)
        desc = (PKG / "branding" / "branding.desc.in").read_text()
        self.assertIn("windowSize: 1100px,720px", desc)

    def test_password_meets_installer_rules(self) -> None:
        password = self.tool.USER_PASSWORD
        self.assertGreaterEqual(len(password), 8)
        self.assertNotIn(self.tool.USER_LOGIN, password.lower())
        self.assertIsNone(re.search(r"(.)\1\1\1", password), "maxrepeat=3")

    def test_guest_checks_are_valid_shell(self) -> None:
        bash = shutil.which("bash")
        if bash is None:
            self.skipTest("bash not available")
        import subprocess
        for script in (self.tool.INSTALLED_CHECK, self.tool.SESSION_CHECK):
            result = subprocess.run([bash, "-n", "-c", script], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        output = "AURION-CHECK os=aurion live= bootpkgs=grub-pc END\n"
        self.assertEqual(self.tool.iso_test.parse_check(output)["os"], "aurion")

    def test_documents_test_setup(self) -> None:
        doc = self.tool.__doc__
        for setup in ("console=ttyS0", "key repeat", "getty"):
            self.assertIn(setup, doc)


if __name__ == "__main__":
    unittest.main()
