# SPDX-License-Identifier: GPL-3.0-or-later
"""Live ISO: image configuration, build script safeguards, QEMU test helpers."""

import importlib.util
import os
import re
import struct
import unittest
import zlib
from pathlib import Path

from aurion_testlib import ROOT, run_script

ISO_DIR = ROOT / "installer" / "iso"
BUILD = ROOT / "scripts" / "build-iso.sh"

_spec = importlib.util.spec_from_file_location("test_iso_tool", ROOT / "scripts" / "test-iso.py")
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)


def package_names() -> list[str]:
    return [line.split("#", 1)[0].strip() for line in (ISO_DIR / "packages.list").read_text().splitlines()
            if line.split("#", 1)[0].strip()]


class TestImageConfiguration(unittest.TestCase):
    def test_package_list(self) -> None:
        names = package_names()
        self.assertEqual(len(names), len(set(names)), "duplicate packages")
        for required in ("linux-generic", "casper", "aurion-desktop"):
            self.assertIn(required, names)
        for name in names:
            with self.subTest(package=name):
                self.assertRegex(name, r"^[a-z0-9][a-z0-9.+-]+$")
        # Kubuntu branding must not come back through the live image.
        self.assertFalse({"kubuntu-desktop", "kubuntu-settings-desktop"} & set(names))

    def test_grub_menu(self) -> None:
        cfg = (ISO_DIR / "grub.cfg.in").read_text()
        entries = re.findall(r'menuentry "([^"]+)"', cfg)
        self.assertEqual(entries[0], "Try @AURION_NAME@ @AURION_VERSION@")
        linux_lines = re.findall(r"^\s*linux (.+)$", cfg, re.M)
        self.assertGreaterEqual(len(linux_lines), 2)
        for line in linux_lines:
            with self.subTest(line=line):
                self.assertTrue(line.startswith("/casper/vmlinuz boot=casper"))
                self.assertTrue(line.endswith("---"))
        self.assertIn("initrd /casper/initrd", cfg)
        self.assertIn("nomodeset", cfg, "a safe-graphics entry is expected")
        # The QEMU test edits the first entry, moving from GRUB's "setparams"
        # line over an empty line and the first body line to the linux line.
        first = cfg.split("menuentry", 2)[1]
        body = [l.strip() for l in first.split("{", 1)[1].split("}", 1)[0].splitlines() if l.strip()]
        self.assertTrue(body[tool.LINUX_LINE_OFFSET - 2].startswith("linux "), body)

    def test_casper_conf(self) -> None:
        conf = (ISO_DIR / "casper.conf").read_text()
        for key in ("USERNAME", "HOST", "FLAVOUR"):
            self.assertRegex(conf, re.compile(rf'^export {key}="[^"]+"$', re.M))


class TestBuildScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = BUILD.read_text()

    def test_requires_root(self) -> None:
        # As root with packages in out/debs this would start a real build
        # (found when the suite ran as root in a 26.04 chroot).
        if os.geteuid() == 0:
            self.skipTest("running as root: build-iso.sh would really build")
        result = run_script("build-iso.sh")
        self.assertNotEqual(result.returncode, 0)
        if "Must run as root" not in result.stdout:
            self.assertRegex(result.stdout, r"not found|does not know|No aurion-\* packages")

    def test_rejects_unknown_option(self) -> None:
        self.assertEqual(run_script("build-iso.sh", "--frobnicate").returncode, 2)

    def test_work_directory_safeguards(self) -> None:
        # Never delete a directory the script did not create; never cross mounts.
        self.assertIn('[[ -f "${MARKER}" ]] || die', self.text)
        self.assertEqual(self.text.count("rm -rf --one-file-system"), 2)
        # The local repository must not be bind-mounted under /tmp, which is emptied.
        self.assertNotRegex(self.text, r"--bind \"\$\{REPO\}\" /tmp")

    def test_uses_signed_unmodified_boot_files(self) -> None:
        self.assertIn("shimx64.efi.signed.latest", self.text)
        self.assertIn("gcdx64.efi.signed", self.text)
        self.assertNotRegex(self.text, r"sbsign|grub-mkstandalone -O x86_64-efi")

    def test_md5sum_for_casper_md5check(self) -> None:
        # casper-md5check.service fails without md5sum.txt (found in QEMU).
        self.assertIn("md5sum.txt", self.text)
        self.assertIn("! -path ./boot/grub/i386-pc/eltorito.img", self.text)

    def test_initramfs_is_checked_for_casper(self) -> None:
        self.assertIn("lsinitramfs", self.text)
        self.assertIn("scripts/casper", self.text)
        # The boot splash must be complete in the initramfs (links to
        # ../spinner/ made Plymouth fall back to text at boot).
        self.assertIn("usr/share/plymouth/themes/aurion/lock.png$", self.text)
        self.assertIn("contains links in the initramfs", self.text)

    def test_services_do_not_start_in_chroot(self) -> None:
        self.assertIn("policy-rc.d", self.text)
        self.assertIn("exit 101", self.text)


class TestQemuHelpers(unittest.TestCase):
    def test_sendkey_names(self) -> None:
        self.assertEqual(tool.sendkey_names(" console=ttyS0,115200"),
                         ["spc", "c", "o", "n", "s", "o", "l", "e", "equal", "t", "t", "y", "shift-s", "0",
                          "comma", "1", "1", "5", "2", "0", "0"])
        with self.assertRaises(ValueError):
            tool.sendkey_names("é")

    def test_ppm_to_png(self) -> None:
        ppm = b"P6\n2 1\n255\n" + bytes([255, 0, 0, 0, 0, 255])
        png = tool.ppm_to_png(ppm)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        width, height = struct.unpack(">II", png[16:24])
        self.assertEqual((width, height), (2, 1))
        idat = png[png.index(b"IDAT") + 4:png.index(b"IEND") - 8]
        self.assertEqual(zlib.decompress(idat), b"\x00" + bytes([255, 0, 0, 0, 0, 255]))

    def test_serial_markers(self) -> None:
        # Real systemd/agetty output: OSC 3008 and DCS sequences around the banner.
        raw = ("\x1b]3008;start=1;user=root\x1b\\AURION OS 0.1.0 aurion ttyS0\x1bP+q6E616D65\x1b\\"
               "\r\n\r\naurion login: ")
        text = tool.strip_ansi(raw)
        self.assertIn("AURION OS 0.1.0 aurion ttyS0", text)
        self.assertTrue(tool.LOGIN_PROMPT.search(text))
        coloured = "[\x1b[0;32m  OK  \x1b[0m] Reached target \x1b[0;1;39mgetty.target\x1b[0m - Login Prompts."
        self.assertEqual(tool.strip_ansi(coloured), "[  OK  ] Reached target getty.target - Login Prompts.")

    def test_parse_guest_check(self) -> None:
        output = ("$ echo AURION-CHECK graphical=$(...) END\r\n"
                  "AURION-CHECK graphical=active dm=active failed= kwin=1 shell=1 locker=0 os=aurion "
                  "types=3:aurion:wayland,c1:tty END\r\n")
        check = tool.parse_check(output)
        self.assertEqual(check["graphical"], "active")
        self.assertEqual(check["os"], "aurion")
        self.assertEqual(check["types"], "3:aurion:wayland,c1:tty")
        self.assertIsNone(tool.parse_check("no check line here"))
        self.assertIn("graphical.target", tool.GUEST_CHECK)
        self.assertIn("kwin_wayland", tool.GUEST_CHECK)
        self.assertIn("SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c", tool.GUEST_CHECK)
        # A crashed and restarted plasmashell must still fail the test.
        self.assertIn("coredumpctl list", tool.GUEST_CHECK)
        self.assertIn("systemctl --failed", tool.GUEST_CHECK)

    def test_qemu_command(self) -> None:
        import argparse
        args = argparse.Namespace(iso=Path("a.iso"), mode="bios", memory=4096, cpus=2, tcg_cpu=tool.TCG_CPU)
        command = tool.qemu_command(args, Path("/nonexistent"), Path("q.sock"), Path("s.sock"))
        cpu = command[command.index("-cpu") + 1]
        self.assertIn(cpu, ("host", tool.TCG_CPU))
        self.assertNotEqual(tool.TCG_CPU, "max")
        self.assertIn("virtio-vga", command)
        self.assertNotIn("pflash", " ".join(command))

    def test_secure_boot_firmware_has_microsoft_keys(self) -> None:
        code, variables = tool.FIRMWARE["secureboot"]
        self.assertIn("secboot", code)
        self.assertIn(".ms.", variables)


if __name__ == "__main__":
    unittest.main()
