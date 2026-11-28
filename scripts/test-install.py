#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install AURION OS from the ISO onto a virtual disk in QEMU, then boot it.

The real installer is driven like a user would, with the mouse (USB tablet,
absolute coordinates) and the keyboard (QMP), on the live desktop:
  1. boot the live image (as scripts/test-iso.py does) with an empty disk;
  2. start the installer as a user would: the "Install AURION OS" button of
     the Welcome Center, which opens in its live mode, or else the icon of
     the live desktop (double-click);
  3. Calamares: Welcome, Location, Keyboard (defaults), Partitions ("Erase
     disk", automatic layout), Users (name, login, host name, password),
     Summary, "Install now"; wait for the result in the installer log;
  4. power off, then boot the installed system from the disk alone (UEFI:
     with the firmware's boot entries written by the installation);
  5. in the installed system: identity, user and groups, no live-only
     package left (casper, installer), bootloader packages for the firmware
     type, Secure Boot still enforced (--mode secureboot), boot menu named
     AURION OS, no casper in the initramfs, graphical.target and SDDM, no
     failed unit or crash, installer log kept, Firefox from Mozilla (no
     snap), AURION and Mozilla APT sources; then log in on the AURION login
     screen and check the Plasma Wayland session and the Welcome Center
     with the AURION pages;
  6. with --repo DIR: a signed AURION archive (scripts/publish-repo.sh,
     signed with the key of the image's aurion-archive-keyring) is served
     from the host; the installed system updates from it through its own
     APT source (URI pointed at the host) and upgrades its packages.

Test setup that is not part of the product, kept to a minimum:
  - "console=ttyS0" is appended to the live kernel command line (GRUB editor)
    to log in on the serial console, as in test-iso.py;
  - key repeat is turned off in the live session before typing: under
    emulation, delayed key releases otherwise repeat letters;
  - after the installation, a getty is enabled on ttyS0 of the installed
    system (one symlink), so that it can be inspected over the serial port.

The screen coordinates are those of the 1280x800 virtio-vga screen with the
Calamares window size of branding.desc (1100x750, centred).

Exit codes: 0 = installation and checks passed, 1 = a step or check failed,
2 = usage or environment error.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_spec = importlib.util.spec_from_file_location("test_iso", Path(__file__).with_name("test-iso.py"))
iso_test = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(iso_test)

SCREEN = (1280, 800)
# Calamares (1100x750 window centred on 1280x800).
NEXT = (1040, 730)
ERASE_DISK = (296, 103)
FULL_NAME, LOGIN, HOSTNAME = (385, 81), (385, 145), (385, 209)
PASSWORD, PASSWORD_AGAIN = (385, 273), (590, 273)
INSTALL_NOW = (747, 427)
# Status icon right of the password fields: green tick or red cross.
PASSWORD_STATUS = (709, 266)
# Live desktop: first icon (top left).
DESKTOP_LAUNCHER = (57, 40)
# "Install AURION OS" button of the Welcome Center's live page (window
# centred at its default size).
WELCOME_INSTALL = (640, 430)
# Installer sidebar: the current page is drawn with the AURION accent colour
# (SidebarBackgroundCurrent in branding.desc); this is how the test knows
# which page is shown before it acts on it.
PAGES = ["welcome", "location", "keyboard", "partitions", "users", "summary", "install", "finish"]
SIDEBAR_X = 100
SIDEBAR_Y = [131, 170, 209, 248, 287, 326, 365, 404]
_PALETTE = json.loads((Path(__file__).resolve().parent.parent / "branding" / "palette"
                       / "aurion-colors.json").read_text(encoding="utf-8"))
ACCENT = _PALETTE["base"][_PALETTE["themes"]["dark"]["accent"]]

USER_FULL = "Test User"
USER_LOGIN = "tester"
USER_HOST = "aurion-test"
# Throw-away password of the test VM, accepted by the installer's rules.
USER_PASSWORD = "Kx7-Lumen-92"

SESSION_LOG = "/root/.cache/calamares/session.log"
KEYS = {"!": "shift-1", "@": "shift-2", ":": "shift-semicolon"}
SHELL_PROMPT = re.compile(r"\S+@\S+:.*\$\s*$", re.M)
DONE = re.compile(r"^DONE-(\d+)\s*$", re.M)

INSTALLED_CHECK = (
    "echo AURION-CHECK"
    " os=$(. /etc/os-release; echo $ID)"
    " host=$(hostname)"
    " groups=$(id -nG | tr ' ' ,)"
    " liveuser=$(getent passwd aurion >/dev/null && echo yes || echo no)"
    " live=$(dpkg-query -W -f='${Package}:${db:Status-Abbrev}\\n' casper calamares aurion-calamares-settings"
    " 2>/dev/null | awk -F: '$2 ~ /^ii/ {print $1}' | paste -sd, -)"
    " bootpkgs=$(dpkg-query -W -f='${Package}:${db:Status-Abbrev}\\n' grub-pc grub-efi-amd64 shim-signed"
    " grub-efi-amd64-signed 2>/dev/null | awk -F: '$2 ~ /^ii/ {print $1}' | paste -sd, -)"
    " efi=$(test -d /sys/firmware/efi && echo 1 || echo 0)"
    " sb=$(od -An -tu1 /sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c 2>/dev/null"
    " | awk '{print $NF}')"
    " distributor=$(sed -n \"s/^GRUB_DISTRIBUTOR=['\\\"]*\\([^'\\\"]*\\).*/\\1/p\" /etc/default/grub | tr ' ' _)"
    " menu=$(echo \"$PW\" | sudo -S grep -c \"menuentry 'AURION OS\" /boot/grub/grub.cfg 2>/dev/null)"
    " initrdfiles=$(echo \"$PW\" | sudo -S lsinitramfs /boot/initrd.img 2>/dev/null | wc -l)"
    # casper's boot script; scripts/casper-bottom/ only holds AURION's inert
    # live-session script (aurion-settings), run by casper alone.
    " casperinitrd=$(echo \"$PW\" | sudo -S lsinitramfs /boot/initrd.img 2>/dev/null"
    " | grep -cxE 'scripts/casper|.*/casper.conf')"
    " rootfs=$(findmnt -no FSTYPE /)"
    " graphical=$(systemctl is-active graphical.target)"
    " dm=$(systemctl is-active display-manager)"
    " failed=$(systemctl --failed --no-legend --plain | awk '{print $1}' | paste -sd, -)"
    # fwupd-refresh downloads firmware metadata (LVFS) hourly; behind a
    # network that intercepts HTTPS with its own CA (some CI sandboxes) it
    # fails on the certificate. Offline it succeeds. Count that cause.
    " fwupdtls=$(systemctl is-failed -q fwupd-refresh.service && echo \"$PW\" | sudo -S -u fwupd-refresh"
    " fwupdmgr refresh 2>&1 | grep -c 'certificate signer not trusted')"
    " crashes=$(echo \"$PW\" | sudo -S coredumpctl list --no-legend --no-pager -q 2>/dev/null"
    " | awk '{n=split($10,p,\"/\"); print p[n]}' | paste -sd, -)"
    " installlog=$(echo \"$PW\" | sudo -S test -s /var/log/installer/calamares.log && echo yes || echo no)"
    " splash=$(basename \"$(readlink -f /usr/share/plymouth/themes/default.plymouth)\")"
    " firefox=$(dpkg-query -W -f='${Version}' firefox 2>/dev/null)"
    " snapd=$(dpkg-query -W -f='${db:Status-Abbrev}' snapd 2>/dev/null | cut -c1-2)"
    " mozsrc=$(test -s /etc/apt/sources.list.d/mozilla.sources -a -s /etc/apt/preferences.d/mozilla.pref"
    " && echo yes || echo no)"
    " keyring=$(dpkg-query -W -f='${db:Status-Abbrev}' aurion-apt-source 2>/dev/null | cut -c1-2)"
    " aursrc=$(grep -c '^Signed-By: /usr/share/keyrings/aurion-archive-keyring.gpg$'"
    " /etc/apt/sources.list.d/aurion.sources 2>/dev/null)"
    " welcomepages=$(ls /usr/share/plasma/plasma-welcome/extra-pages/ 2>/dev/null | paste -sd, -)"
    " END"
)
SESSION_CHECK = (
    "echo AURION-CHECK"
    f" kwin=$(pgrep -u {USER_LOGIN} -c -x kwin_wayland)"
    f" shell=$(pgrep -u {USER_LOGIN} -c -x plasmashell)"
    " types=$(for s in $(loginctl list-sessions --no-legend | awk '{print $1}');"
    " do loginctl show-session $s -p Name -p Type --value | paste -sd: ; done | paste -sd, -)"
    f" welcome=$(pgrep -u {USER_LOGIN} -c -x plasma-welcome)"
    " END"
)
# The whole environment of the user's Plasma shell (session bus, Wayland
# display, platform theme, XDG directories), for an application started from
# the serial console as if from the desktop.
IN_SESSION = (
    "while IFS= read -r -d '' kv; do export \"$kv\"; done"
    f" </proc/$(pgrep -u {USER_LOGIN} -x plasmashell | head -n 1)/environ"
)
QML_ERROR = re.compile(r"(qml|QML).*(Error|error|is not a type|ReferenceError|TypeError|not installed)")


class Desktop:
    """Mouse and keyboard of the VM through QMP (USB tablet: absolute)."""

    def __init__(self, qmp: iso_test.Qmp, shots: Path) -> None:
        self.qmp = qmp
        self.shots = shots
        self.count = 0

    def click(self, point: tuple[int, int], double: bool = False) -> None:
        x, y = point
        position = [{"type": "abs", "data": {"axis": "x", "value": x * 32767 // (SCREEN[0] - 1)}},
                    {"type": "abs", "data": {"axis": "y", "value": y * 32767 // (SCREEN[1] - 1)}}]
        self.qmp.command("input-send-event", events=position)
        time.sleep(0.3)
        for _ in range(2 if double else 1):
            for down in (True, False):
                self.qmp.command("input-send-event",
                                 events=[{"type": "btn", "data": {"down": down, "button": "left"}}])
                time.sleep(0.08)

    def screen(self) -> tuple[int, bytes]:
        """Raw screen: (width, RGB bytes) from a QMP screendump."""
        with tempfile.NamedTemporaryFile(suffix=".ppm", delete=False) as tmp:
            ppm = Path(tmp.name)
        try:
            self.qmp.command("screendump", filename=str(ppm))
            data = ppm.read_bytes()
        finally:
            ppm.unlink(missing_ok=True)
        return parse_ppm(data)

    def page(self) -> str | None:
        """Installer page highlighted in the sidebar, or None."""
        width, pixels = self.screen()
        for name, y in zip(PAGES, SIDEBAR_Y):
            offset = (y * width + SIDEBAR_X) * 3
            if is_color(pixels[offset:offset + 3], ACCENT):
                return name
        return None

    def wait_page(self, name: str, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.page() == name:
                return True
            time.sleep(3)
        return False

    def advance(self, point: tuple[int, int], target: str, timeout: float, attempts: int = 4) -> bool:
        """Click (Next, Install...) until the sidebar shows the target page.

        Under emulation a button can still be disabled when clicked (the
        page is still computing): the click is repeated."""
        for _ in range(attempts):
            self.click(point)
            if self.wait_page(target, timeout / attempts):
                return True
        return False

    def color_at(self, point: tuple[int, int]) -> bytes:
        width, pixels = self.screen()
        offset = (point[1] * width + point[0]) * 3
        return pixels[offset:offset + 3]

    def type(self, text: str) -> None:
        for name in typing_keys(text):
            self.qmp.key(name)
            time.sleep(0.05)

    def shot(self, name: str) -> None:
        self.count += 1
        self.qmp.screenshot(self.shots / f"{self.count:02d}-{name}.png")


def parse_ppm(data: bytes) -> tuple[int, bytes]:
    """(width, RGB bytes) of a binary PPM (P6, maxval 255)."""
    match = re.match(rb"P6\s+(?:#.*\s+)*(\d+)\s+(\d+)\s+(\d+)\s", data)
    if match is None or match.group(3) != b"255":
        raise ValueError("not a P6 PPM image with maxval 255")
    return int(match.group(1)), data[match.end():]


def is_color(rgb: bytes, hex_color: str, tolerance: int = 24) -> bool:
    want = bytes.fromhex(hex_color.lstrip("#"))
    return len(rgb) == 3 and all(abs(a - b) <= tolerance for a, b in zip(rgb, want))


def typing_keys(text: str) -> list[str]:
    """QMP key names for text typed in the installer (extends test-iso's)."""
    names = []
    for char in text:
        names.append(KEYS[char] if char in KEYS else iso_test.sendkey_names(char)[0])
    return names


class Shell:
    """Commands on the serial console, one at a time."""

    def __init__(self, serial: iso_test.SerialConsole) -> None:
        self.serial = serial
        self.n = 0

    def run(self, command: str, timeout: float = 120) -> str | None:
        self.n += 1
        mark = self.serial.mark()
        self.serial.send(f"{command}; echo DONE-{self.n}")
        if not self.serial.wait_for(re.compile(rf"^DONE-{self.n}\s*$", re.M), timeout, mark):
            return None
        return iso_test.strip_ansi(self.serial.text()[mark:])

    def login(self, user: str, password: str | None, timeout: float = 120) -> bool:
        mark = self.serial.mark()
        self.serial.send("")
        if not self.serial.wait_for(iso_test.LOGIN_PROMPT, 60, mark):
            return False
        self.serial.send(user)
        if self.serial.wait_for(re.compile(r"Password:\s*$", re.M), 15, mark):
            self.serial.send(password or "")
        return self.serial.wait_for(SHELL_PROMPT, timeout, mark)


def start_vm(command: list[str], out: Path, name: str):
    out.mkdir(parents=True, exist_ok=True)
    (out / f"qemu-{name}.txt").write_text(" ".join(command) + "\n")
    return subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=open(out / f"qemu-{name}.log", "wb"))


def stop_vm(vm: subprocess.Popen, qmp: iso_test.Qmp | None) -> None:
    """Quit QEMU through the open QMP connection (QMP takes one client), or kill it."""
    if vm.poll() is None and qmp is not None:
        try:
            qmp.command("quit")
        except (ConnectionError, RuntimeError, OSError):
            pass
    try:
        vm.wait(timeout=20)
    except subprocess.TimeoutExpired:
        vm.kill()
        vm.wait()


def step_failed(desktop: Desktop, results: dict[str, bool], check: str) -> bool:
    results[check] = False
    desktop.shot("failed-step")
    return False


def wait_log(shell: Shell, pattern: str, timeout: float, interval: float = 20) -> str | None:
    """Wait until the installer log has a line matching pattern; return it."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        output = shell.run(f"sudo grep -E '{pattern}' {SESSION_LOG} | tail -n 1 | sed 's/^/LOG-'MATCH': /'", 60) or ""
        match = re.search(r"^LOG-MATCH: (.+)$", output, re.M)
        if match:
            return match.group(1)
        time.sleep(interval)
    return None


def install(args: argparse.Namespace, work: Path, out: Path, disk: Path, results: dict[str, bool]) -> bool:
    qmp_path, serial_path = work / "qmp.sock", work / "serial.sock"
    command = iso_test.qemu_command(args, work, qmp_path, serial_path)
    command += ["-drive", f"file={disk},if=virtio,format=qcow2", "-device", "qemu-xhci", "-device", "usb-tablet"]
    vm = start_vm(command, out, "live")
    qmp = None
    try:
        qmp = iso_test.Qmp(qmp_path)
        serial = iso_test.SerialConsole(serial_path, out / "serial-live.log")
        desktop, shell = Desktop(qmp, out), Shell(serial)
        start = time.monotonic()
        while time.monotonic() - start < args.grub_wait:
            qmp.key("up")
            time.sleep(1.5)
        qmp.key("e")
        time.sleep(1)
        for _ in range(iso_test.LINUX_LINE_OFFSET):
            qmp.key("down")
        qmp.key("end")
        for name in iso_test.sendkey_names(iso_test.KERNEL_ARGS):
            qmp.key(name)
        qmp.key("ctrl-x")
        print(f"[{args.mode}] live system booting", flush=True)
        if not serial.wait_for(iso_test.LOGIN_PROMPT, args.timeout):
            results["live system reached the login prompt"] = False
            return False
        if not shell.login(iso_test.LIVE_USER, None):
            results["logged in to the live system (serial)"] = False
            return False
        # The live Plasma session: wait for the shell, then for the desktop.
        deadline = time.monotonic() + args.timeout
        while time.monotonic() < deadline:
            output = shell.run(f"pgrep -u {iso_test.LIVE_USER} -x plasmashell >/dev/null && echo SHELL-UP") or ""
            if re.search(r"^SHELL-UP", output, re.M):
                break
            time.sleep(15)
        time.sleep(args.settle)
        launcher = shell.run("test -x ~/Desktop/aurion-installer.desktop && echo LAUNCHER-OK") or ""
        results["installer launcher on the live desktop"] = bool(re.search(r"^LAUNCHER-OK", launcher, re.M))
        # Test setup: no key repeat (see the module docstring).
        shell.run("kwriteconfig6 --notify --file kcminputrc --group Keyboard --key KeyRepeat nothing")
        time.sleep(5)
        desktop.shot("live-desktop")

        welcome = shell.run(f"pgrep -u {iso_test.LIVE_USER} -c -x plasma-welcome") or ""
        if re.search(r"^[1-9]\d*\s*$", welcome, re.M):
            # The live Welcome Center has the focus: use its installer button.
            desktop.click(WELCOME_INSTALL)
            print(f"[{args.mode}] installer started from the Welcome Center (live page)", flush=True)
            opened = desktop.wait_page("welcome", args.timeout)
            results["Welcome Center live page starts the installer"] = opened
        else:
            desktop.click(DESKTOP_LAUNCHER, double=True)
            print(f"[{args.mode}] installer started from the desktop launcher", flush=True)
            opened = desktop.wait_page("welcome", args.timeout)
        results["installer window opened (Welcome page)"] = opened
        if not opened:
            desktop.shot("no-installer")
            return False
        # The Welcome page checks the requirements first (Next is disabled
        # meanwhile); advance() repeats the click until the page changes.
        for target in ("location", "keyboard", "partitions"):
            if not desktop.advance(NEXT, target, args.page_timeout):
                return step_failed(desktop, results, f"installer reached the {target} page")
            time.sleep(args.step_wait)
            desktop.shot(target)
        for _ in range(3):
            desktop.click(ERASE_DISK)
            time.sleep(args.step_wait)
            desktop.shot("erase-disk")
            if desktop.advance(NEXT, "users", args.page_timeout / 3, attempts=2):
                break
        else:
            return step_failed(desktop, results, "installer reached the users page (Erase disk chosen)")
        time.sleep(args.step_wait)
        for point, text in ((FULL_NAME, USER_FULL), (LOGIN, USER_LOGIN), (HOSTNAME, USER_HOST)):
            desktop.click(point)
            time.sleep(1)
            qmp.key("ctrl-a")
            desktop.type(text)
            time.sleep(1)
        # Both password fields, retyped while the installer reports that they
        # differ (a key event lost or repeated by the emulated machine).
        for _ in range(4):
            for point in (PASSWORD, PASSWORD_AGAIN):
                desktop.click(point)
                time.sleep(1)
                qmp.key("ctrl-a")
                qmp.key("backspace")
                desktop.type(USER_PASSWORD)
                time.sleep(1)
            time.sleep(3)
            if is_color(desktop.color_at(PASSWORD_STATUS), "#27AE60", tolerance=40):
                break
        time.sleep(args.step_wait / 2)
        desktop.shot("users")
        if not desktop.advance(NEXT, "summary", args.page_timeout):
            return step_failed(desktop, results, "installer reached the summary page (user accepted)")
        time.sleep(args.step_wait)
        desktop.shot("summary")
        # "Install" sits where "Next" was; it asks for confirmation.
        for _ in range(3):
            desktop.click(NEXT)
            time.sleep(args.step_wait * 2)
            desktop.shot("confirm")
            if desktop.advance(INSTALL_NOW, "install", args.page_timeout / 3, attempts=2):
                break
        else:
            return step_failed(desktop, results, "installation started (Install page)")
        print(f"[{args.mode}] installing", flush=True)
        time.sleep(args.step_wait * 2)
        desktop.shot("installing")
        verdict = wait_log(shell, "completion: |Installation failed", args.install_timeout, 30)
        desktop.shot("finished")
        succeeded = verdict is not None and "succeeded" in verdict
        results["installation finished successfully (installer log)"] = succeeded
        if not succeeded:
            if verdict is None:
                # Timed out: where the installer stands and what it runs.
                detail = shell.run(f"sudo tail -n 40 {SESSION_LOG}; "
                                   "ps -eo pid,ppid,etime,stat,wchan:20,args --forest | grep -v ' \\[' "
                                   "| sed -n '/calamares/,$p' | head -n 40; free -m", 120) or ""
            else:
                detail = shell.run(f"sudo grep -A12 'Installation failed' {SESSION_LOG} | head -n 30") or ""
            print(f"[{args.mode}] installer: {verdict}\n{detail}", file=sys.stderr, flush=True)
            return False
        # Test setup: a getty on ttyS0 of the installed system.
        # The root filesystem is the only ext4 one (GPT labels do not exist on
        # an MBR disk, which a BIOS installation may use).
        root = shell.run("lsblk -nrpo NAME,FSTYPE /dev/vda | awk '$2 == \"ext4\" {print $1}'") or ""
        device = next((line.strip() for line in root.splitlines() if line.startswith("/dev/")), "")
        enabled = shell.run(
            f"sudo mount {device} /mnt && sudo ln -sf /usr/lib/systemd/system/serial-getty@.service"
            " /mnt/etc/systemd/system/getty.target.wants/serial-getty@ttyS0.service"
            " && sudo umount /mnt && echo GETTY-OK") if device else ""
        results["serial console enabled on the installed system (test setup)"] = bool(
            enabled and re.search(r"^GETTY-OK", enabled, re.M))
        # Power off. casper asks for the medium to be removed first (as on
        # Ubuntu): answer on the console.
        mark = serial.mark()
        shell.run("sudo systemctl poweroff", 30)
        if serial.wait_for(re.compile(r"remove the installation medium", re.I), 900, mark):
            serial.send("")
        try:
            vm.wait(timeout=1200)
        except subprocess.TimeoutExpired:
            results["live system powered off after the installation"] = False
            return False
        return results["serial console enabled on the installed system (test setup)"]
    finally:
        stop_vm(vm, qmp)


def first_boot(args: argparse.Namespace, work: Path, out: Path, disk: Path, results: dict[str, bool]) -> bool:
    """Boot the installed disk and check it; True if QEMU crashed before the system booted."""
    qmp_path, serial_path = work / "qmp2.sock", work / "serial2.sock"
    command = iso_test.qemu_command(args, work, qmp_path, serial_path)
    # The installed system alone: no CD-ROM; UEFI keeps the variables file of
    # the installation (boot entry written by grub-install).
    drop = command.index("-drive")
    del command[drop:drop + 4]
    if args.mode in iso_test.FIRMWARE:
        fresh = [i for i, arg in enumerate(command) if "OVMF_VARS" in arg]
        for index in fresh:
            command[index] = re.sub(r"file=\S+", f"file={work / 'installed-vars.fd'}", command[index])
    command += ["-drive", f"file={disk},if=virtio,format=qcow2", "-device", "qemu-xhci", "-device", "usb-tablet"]
    vm = start_vm(command, out, "installed")
    qmp = None
    try:
        qmp = iso_test.Qmp(qmp_path)
        serial = iso_test.SerialConsole(serial_path, out / "serial-installed.log")
        desktop, shell = Desktop(qmp, out), Shell(serial)
        print(f"[{args.mode}] installed system booting", flush=True)
        reached = serial.wait_for(iso_test.LOGIN_PROMPT, args.timeout)
        if not reached and vm.poll() is not None and vm.returncode < 0:
            # QEMU itself was killed by a signal (TCG emulator crash, seen
            # once at the shim -> GRUB hand-over): not a result of the system
            # under test; the caller boots the disk again.
            print(f"[{args.mode}] QEMU crashed (signal {-vm.returncode}), see {out / 'qemu-installed.log'}",
                  flush=True)
            return True
        results["installed system booted to the login prompt"] = reached
        if not reached:
            desktop.shot("installed-no-login")
            return False
        time.sleep(args.settle)
        desktop.shot("login-screen")
        if not shell.login(USER_LOGIN, USER_PASSWORD):
            results[f"user {USER_LOGIN} can log in with the password chosen in the installer"] = False
            return False
        results[f"user {USER_LOGIN} can log in with the password chosen in the installer"] = True
        shell.run(f"PW='{USER_PASSWORD}'")
        output = shell.run(INSTALLED_CHECK, 180) or ""
        check = iso_test.parse_check(output) or {}
        print(f"[{args.mode}] installed system: {check}", flush=True)
        results["installed system is AURION OS (os-release ID=aurion)"] = check.get("os") == "aurion"
        results[f"host name {USER_HOST}"] = check.get("host") == USER_HOST
        results["user is an administrator (sudo group)"] = "sudo" in check.get("groups", "").split(",")
        results["no live user on the installed system"] = check.get("liveuser") == "no"
        results["live-only packages removed (casper, Calamares, installer settings)"] = check.get("live") == ""
        boot = set(filter(None, check.get("bootpkgs", "").split(",")))
        if args.mode == "bios":
            results["BIOS: grub-pc, signed GRUB and shim kept (no grub-efi-amd64)"] = boot == {
                "grub-pc", "shim-signed", "grub-efi-amd64-signed"}
            results["booted in legacy BIOS mode"] = check.get("efi") == "0"
        else:
            results["UEFI: grub-efi-amd64 with signed GRUB and shim, no grub-pc"] = boot == {
                "grub-efi-amd64", "shim-signed", "grub-efi-amd64-signed"}
            results["booted in UEFI mode"] = check.get("efi") == "1"
        if args.mode == "secureboot":
            results["Secure Boot enforced on the installed system"] = check.get("sb") == "1"
        results["boot menu named AURION OS (GRUB_DISTRIBUTOR, grub.cfg)"] = (
            check.get("distributor") == "AURION_OS" and check.get("menu", "0") not in ("", "0"))
        results["no casper boot script in the installed initramfs"] = (
            int(check.get("initrdfiles", "0") or 0) > 100 and check.get("casperinitrd") == "0")
        results["root filesystem is ext4"] = check.get("rootfs") == "ext4"
        results["graphical.target active"] = check.get("graphical") == "active"
        results["display manager (SDDM) active"] = check.get("dm") == "active"
        failed = [unit for unit in check.get("failed", "").split(",") if unit]
        if "fwupd-refresh.service" in failed and check.get("fwupdtls", "0") not in ("", "0"):
            # Not a defect of the system under test: the test network
            # replaces the LVFS server's certificate (see INSTALLED_CHECK).
            print(f"[{args.mode}] note: fwupd-refresh.service failed only because the network intercepts"
                  " HTTPS (untrusted certificate for the LVFS server); ignored", flush=True)
            failed.remove("fwupd-refresh.service")
        results["no failed systemd unit"] = not failed
        results["no crashed process (coredumpctl)"] = not check.get("crashes")
        results["installer log kept in /var/log/installer"] = check.get("installlog") == "yes"
        results["AURION boot splash is the default"] = check.get("splash") == "aurion.plymouth"
        firefox = check.get("firefox", "")
        results["Firefox is Mozilla's .deb (no snap, snapd not installed)"] = (
            bool(firefox) and "snap" not in firefox and check.get("snapd", "") != "ii")
        results["Mozilla APT source and pin for Firefox updates"] = check.get("mozsrc") == "yes"
        if check.get("keyring") == "ii":
            results["AURION APT source restricted to the AURION key"] = check.get("aursrc") == "1"
        else:
            print(f"[{args.mode}] note: this image has no AURION APT source (built without the archive key)",
                  flush=True)
        results["AURION Welcome Center pages installed"] = check.get("welcomepages") == (
            "01-AurionAppearance.qml,02-AurionUpdates.qml")
        if args.repo:
            apt_update_from_archive(args, shell, results)
        # Log in on the AURION login screen (the user is preselected).
        desktop.click((SCREEN[0] // 2, SCREEN[1] // 2))
        time.sleep(2)
        desktop.type(USER_PASSWORD)
        qmp.key("ret")
        time.sleep(args.settle * 2)
        session = iso_test.parse_check(shell.run(SESSION_CHECK, 120) or "") or {}
        print(f"[{args.mode}] graphical session: {session}", flush=True)
        results["KWin Wayland and Plasma shell running for the user"] = (
            session.get("kwin", "0") not in ("", "0") and session.get("shell", "0") not in ("", "0"))
        results["user's graphical session is wayland"] = any(
            "wayland" in part.split(":") and USER_LOGIN in part.split(":")
            for part in session.get("types", "").split(","))
        results["Welcome Center opened at the first login"] = session.get("welcome", "0") not in ("", "0")
        desktop.shot("welcome-center")
        # The AURION pages, each shown on its own (plasma-welcome --pages),
        # with the QML messages of the run.
        for page in ("01-AurionAppearance", "02-AurionUpdates"):
            shell.run(f"pkill -x plasma-welcome; sleep 3; {IN_SESSION};"
                      f" (setsid plasma-welcome --pages {page} >/tmp/{page}.log 2>&1 &)")
            time.sleep(args.settle // 2)
            desktop.shot(f"welcome-{page}")
            log = shell.run(f"pgrep -c -x plasma-welcome; cat /tmp/{page}.log") or ""
            running = re.search(r"^[1-9]\d*\s*$", log, re.M) is not None
            errors = [line for line in log.splitlines() if QML_ERROR.search(line)]
            if errors:
                print(f"[{args.mode}] {page}: " + " | ".join(errors[:5]), flush=True)
            results[f"Welcome Center page {page} opens without QML errors"] = running and not errors
        shell.run("pkill -x plasma-welcome")
        time.sleep(5)
        desktop.shot("installed-desktop")
        return False
    finally:
        stop_vm(vm, qmp)


def apt_update_from_archive(args: argparse.Namespace, shell: Shell, results: dict[str, bool]) -> None:
    """apt update + upgrade of the installed system from a signed archive served by the host."""
    packages = (args.repo / "dists").glob("*/main/binary-amd64/Packages")
    index = next(packages, None)
    if index is None:
        results["AURION archive for --repo has a Packages index"] = False
        return
    match = re.search(r"^Package: aurion-apt-source\n(?:.+\n)*?Version: (\S+)", index.read_text(), re.M)
    expected = match.group(1) if match else ""
    server = subprocess.Popen([sys.executable, "-m", "http.server", "--bind", "127.0.0.1", "--directory",
                               str(args.repo), str(args.repo_port)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(2)
        # The installed APT source, URI pointed at the host (QEMU user network:
        # 10.0.2.2); own lists and cache, the other sources are not involved.
        apt = ("-o Dir::Etc::SourceList=/dev/null -o Dir::Etc::SourceParts=/tmp/aptt/src"
               " -o Dir::State::Lists=/tmp/aptt/lists -o Dir::Cache::Archives=/tmp/aptt/arch"
               " -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache=")
        shell.run("mkdir -p /tmp/aptt/src && echo \"$PW\" | sudo -S sh -c 'mkdir -p /tmp/aptt/lists/partial"
                  " /tmp/aptt/arch/partial && chown _apt /tmp/aptt/lists/partial /tmp/aptt/arch/partial'"
                  f" && sed 's|^URIs: .*|URIs: http://10.0.2.2:{args.repo_port}/|'"
                  " /etc/apt/sources.list.d/aurion.sources >/tmp/aptt/src/aurion.sources")
        update = shell.run(f"echo \"$PW\" | sudo -S apt-get {apt} update 2>&1 | sed 's/^/APT: /'", 300) or ""
        verified = re.search(r"^APT: (Get|Hit):\d+ http://10\.0\.2\.2\S* \S+ InRelease", update, re.M)
        warnings = re.findall(r"^APT: [WE]: .*", update, re.M)
        if warnings:
            print(f"[{args.mode}] apt update: " + " | ".join(warnings[:3]), flush=True)
        results["apt update from the AURION archive: signature verified"] = bool(verified) and not warnings
        upgrade = shell.run(f"echo \"$PW\" | sudo -S apt-get {apt} install -y -q --only-upgrade"
                            " aurion-archive-keyring aurion-apt-source >/dev/null 2>&1;"
                            " dpkg-query -W -f='VERSION=${Version}\\n' aurion-apt-source", 600) or ""
        version = re.search(r"^VERSION=(\S+)", upgrade, re.M)
        installed = version.group(1) if version else ""
        print(f"[{args.mode}] AURION archive: aurion-apt-source {installed} (archive: {expected})", flush=True)
        results[f"upgrade from the AURION archive (aurion-apt-source {expected})"] = (
            bool(expected) and installed == expected)
    finally:
        server.terminate()
        server.wait(timeout=10)


def boot_installed(args: argparse.Namespace, work: Path, out: Path, disk: Path, results: dict[str, bool]) -> None:
    """First boot, done once more if the emulator itself crashed."""
    if first_boot(args, work, out, disk, results):
        print(f"[{args.mode}] booting the installed system again", flush=True)
        if first_boot(args, work, out, disk, results):
            results["QEMU kept running during the first boot"] = False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--iso", type=Path, required=True)
    parser.add_argument("--mode", choices=["bios", "uefi", "secureboot"], default="uefi")
    parser.add_argument("--out", type=Path, default=Path("out/install-test"))
    parser.add_argument("--disk-size", default="25G")
    parser.add_argument("--memory", type=int, default=4096)
    parser.add_argument("--cpus", type=int, default=4)
    parser.add_argument("--tcg-cpu", default=iso_test.TCG_CPU)
    parser.add_argument("--grub-wait", type=int, default=90)
    parser.add_argument("--timeout", type=int, default=1500, help="seconds for each boot")
    parser.add_argument("--install-timeout", type=int, default=9000,
                        help="seconds for the installation (about 90 minutes with TCG on 4 CPUs)")
    parser.add_argument("--settle", type=int, default=90, help="seconds for a desktop to settle")
    parser.add_argument("--step-wait", type=int, default=10, help="seconds after each installer action")
    parser.add_argument("--page-timeout", type=int, default=240, help="seconds for an installer page to appear")
    parser.add_argument("--keep", action="store_true",
                        help="keep the work directory (installed disk, UEFI variables) and print its path")
    parser.add_argument("--repo", type=Path, metavar="DIR",
                        help="signed AURION archive to update the installed system from (served on the host)")
    parser.add_argument("--repo-port", type=int, default=8766)
    parser.add_argument("--first-boot-only", type=Path, metavar="WORKDIR",
                        help="skip the installation: boot and check the disk kept by an earlier --keep run")
    args = parser.parse_args(argv)

    if not args.iso.is_file():
        print(f"ISO not found: {args.iso}", file=sys.stderr)
        return 2
    missing = [tool for tool in ("qemu-system-x86_64", "qemu-img") if shutil.which(tool) is None]
    if missing:
        print(f"missing: {', '.join(missing)} (dependency profile vm)", file=sys.stderr)
        return 2
    out = args.out / args.mode
    out.mkdir(parents=True, exist_ok=True)
    results: dict[str, bool] = {}
    if args.first_boot_only:
        work = args.first_boot_only
        disk = work / "disk.qcow2"
        if not disk.is_file():
            print(f"no installed disk in {work}", file=sys.stderr)
            return 2
        boot_installed(args, work, out, disk, results)
    else:
        work = Path(tempfile.mkdtemp(prefix="aurion-install-test-"))
        disk = work / "disk.qcow2"
        try:
            subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(disk), args.disk_size], check=True)
            print(f"[{args.mode}] QEMU ({'KVM' if Path('/dev/kvm').exists() else 'TCG emulation'}), "
                  f"empty {args.disk_size} disk", flush=True)
            if install(args, work, out, disk, results):
                if args.mode in iso_test.FIRMWARE:
                    shutil.copyfile(work / "OVMF_VARS.fd", work / "installed-vars.fd")
                boot_installed(args, work, out, disk, results)
        finally:
            if args.keep:
                print(f"[{args.mode}] work directory kept: {work}")
            else:
                shutil.rmtree(work, ignore_errors=True)
    for check, ok in results.items():
        print(f"[{args.mode}] {'OK  ' if ok else 'FAIL'} {check}")
    print(f"[{args.mode}] screenshots and serial logs: {out}")
    return 0 if results and all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
