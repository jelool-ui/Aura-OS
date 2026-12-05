#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Boot the AURION OS ISO in QEMU and check that the live desktop starts.

The real boot path is exercised: firmware (SeaBIOS, OVMF, or OVMF with
Secure Boot enforced and Microsoft keys enrolled) -> GRUB from the ISO ->
kernel -> casper -> systemd -> SDDM -> Plasma (live user, autologin).

To get logs without changing the image, the test drives the GRUB menu like a
user would: it presses Up (harmless before GRUB, and it stops GRUB's countdown
on the first entry), then edits that entry to append "console=ttyS0" to the
kernel command line, and boots it with Ctrl+X. Then:
  - the serial log must show the AURION OS login banner;
  - the test logs in as the live user on the serial console and checks, in
    the running system: the firmware mode (EFI or legacy BIOS); with
    --mode secureboot, that the firmware's SecureBoot EFI variable is 1 (the
    firmware enforced signatures on shim, GRUB and the kernel: an unsigned
    one would not have started); a casper live system (boot=casper, overlay
    root); graphical.target and SDDM active; no failed unit and no core
    dump; KWin (Wayland) and the Plasma shell running for the live user;
    a "wayland" session; os-release ID=aurion.
Screenshots are taken along the way (QMP screendump) for visual review.

Exit codes: 0 = all checks passed, 1 = a check failed or timed out,
2 = usage or environment error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

OVMF = Path("/usr/share/OVMF")
FIRMWARE = {
    "uefi": ("OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd"),
    "secureboot": ("OVMF_CODE_4M.secboot.fd", "OVMF_VARS_4M.ms.fd"),
}
# CSI sequences, OSC/DCS strings (terminated by BEL or ESC \), other ESC x.
ANSI = re.compile(r"\x1b(\[[0-9;?=]*[A-Za-z]|\][^\x07\x1b]*(\x07|\x1b\\)|P[^\x1b]*\x1b\\|.)")
LIVE_USER = "aurion"
# Without KVM, "-cpu max" exposes AVX/AVX2 emulated by TCG; Mesa llvmpipe JIT
# code built for it crashed plasmashell (SIGSEGV in libgallium). A fixed
# x86-64-v2 model keeps software rendering on well-emulated instructions.
TCG_CPU = "Nehalem-v2"
# Run in the live system over the serial console after logging in as the live
# user; prints one line that check_line() parses.
GUEST_CHECK = (
    "echo AURION-CHECK"
    " graphical=$(systemctl is-active graphical.target)"
    " dm=$(systemctl is-active display-manager)"
    " failed=$(systemctl --failed --no-legend --plain | awk '{print $1}' | paste -sd, -)"
    " kernel=$(uname -r)"
    " efi=$(test -d /sys/firmware/efi && echo 1 || echo 0)"
    " casper=$(grep -c boot=casper /proc/cmdline)"
    " rootfs=$(findmnt -no FSTYPE /)"
    " sb=$(od -An -tu1 /sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c 2>/dev/null"
    " | awk '{print $NF}')"
    " dpms=$(cat /sys/class/drm/card*-*/dpms 2>/dev/null | paste -sd, -)"
    " kwin=$(pgrep -u aurion -c -x kwin_wayland)"
    " shell=$(pgrep -u aurion -c -x plasmashell)"
    " locker=$(pgrep -u aurion -c kscreenlocker)"
    " crashes=$(coredumpctl list --no-legend --no-pager -q 2>/dev/null"
    " | awk '{n=split($10,p,\"/\"); print p[n]}' | paste -sd, -)"
    " os=$(. /etc/os-release; echo $ID)"
    " types=$(for s in $(loginctl list-sessions --no-legend | awk '{print $1}');"
    " do loginctl show-session $s -p Name -p Type --value | paste -sd: ; done | paste -sd, -)"
    " END"
)
CHECK_LINE = re.compile(r"^AURION-CHECK (.*) END\s*$", re.M)
LOGIN_PROMPT = re.compile(r"^\S+ login:\s*$", re.M)
KERNEL_ARGS = " console=ttyS0,115200"
# Lines between "setparams" (cursor start) and "linux" in GRUB's editor.
LINUX_LINE_OFFSET = 3

# QEMU "sendkey" names for the characters typed into the GRUB editor.
KEYS = {" ": "spc", "=": "equal", ",": "comma", ".": "dot", "-": "minus", "/": "slash", "_": "shift-minus"}


def strip_ansi(text: str) -> str:
    """Remove terminal escape sequences (systemd colours its status lines)."""
    return ANSI.sub("", text).replace("\r", "")


def parse_check(text: str) -> dict[str, str] | None:
    """Parse the AURION-CHECK line printed by GUEST_CHECK."""
    match = CHECK_LINE.search(strip_ansi(text))
    if match is None:
        return None
    return dict(item.split("=", 1) for item in match.group(1).split() if "=" in item)


class SerialConsole:
    """QEMU serial port over a UNIX socket: logged to a file, readable, writable."""

    def __init__(self, path: Path, log: Path, timeout: float = 30) -> None:
        deadline = time.monotonic() + timeout
        while True:
            try:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect(str(path))
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.2)
        self.log = log.open("ab")
        self.buffer = bytearray()
        self.lock = threading.Lock()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self) -> None:
        while True:
            try:
                data = self.sock.recv(65536)
            except OSError:
                return
            if not data:
                return
            with self.lock:
                self.buffer += data
            self.log.write(data)
            self.log.flush()

    def text(self) -> str:
        with self.lock:
            return strip_ansi(self.buffer.decode("utf-8", errors="replace"))

    def mark(self) -> int:
        return len(self.text())

    def send(self, line: str) -> None:
        self.sock.sendall(line.encode() + b"\r")

    def wait_for(self, pattern: re.Pattern, timeout: float, since: int = 0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if pattern.search(self.text()[since:]):
                return True
            time.sleep(1)
        return False


def sendkey_names(text: str) -> list[str]:
    """Translate text into QEMU sendkey key names."""
    names = []
    for char in text:
        if char in KEYS:
            names.append(KEYS[char])
        elif char.isdigit() or ("a" <= char <= "z"):
            names.append(char)
        elif "A" <= char <= "Z":
            names.append(f"shift-{char.lower()}")
        else:
            raise ValueError(f"cannot type {char!r}")
    return names


def ppm_to_png(ppm: bytes) -> bytes:
    """Convert a binary PPM (P6, maxval 255) screendump to PNG."""
    match = re.match(rb"P6\s+(?:#.*\s+)*(\d+)\s+(\d+)\s+(\d+)\s", ppm)
    if match is None:
        raise ValueError("not a P6 PPM image")
    width, height, maxval = (int(v) for v in match.groups())
    if maxval != 255:
        raise ValueError("unsupported PPM maxval")
    pixels = ppm[match.end():]
    rows = b"".join(b"\x00" + pixels[y * width * 3:(y + 1) * width * 3] for y in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


class Qmp:
    """Minimal QMP client (QEMU Machine Protocol) over a UNIX socket."""

    def __init__(self, path: Path, timeout: float = 30) -> None:
        deadline = time.monotonic() + timeout
        while True:
            try:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect(str(path))
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.2)
        self.file = self.sock.makefile("rwb")
        self._read()  # greeting
        self.command("qmp_capabilities")

    def _read(self) -> dict:
        while True:
            line = self.file.readline()
            if not line:
                raise ConnectionError("QMP connection closed")
            message = json.loads(line)
            if "event" not in message:
                return message

    def command(self, name: str, **arguments) -> dict:
        payload = {"execute": name}
        if arguments:
            payload["arguments"] = arguments
        self.file.write(json.dumps(payload).encode() + b"\n")
        self.file.flush()
        reply = self._read()
        if "error" in reply:
            raise RuntimeError(f"QMP {name}: {reply['error']}")
        return reply.get("return", {})

    def key(self, name: str) -> None:
        self.command("human-monitor-command", **{"command-line": f"sendkey {name}"})
        time.sleep(0.15)

    def screenshot(self, target: Path) -> None:
        with tempfile.NamedTemporaryFile(suffix=".ppm", delete=False) as tmp:
            ppm = Path(tmp.name)
        try:
            self.command("screendump", filename=str(ppm))
            target.write_bytes(ppm_to_png(ppm.read_bytes()))
        finally:
            ppm.unlink(missing_ok=True)


def qemu_command(args: argparse.Namespace, work: Path, qmp: Path, serial_socket: Path) -> list[str]:
    accel = "kvm" if os.access("/dev/kvm", os.R_OK | os.W_OK) else "tcg"
    machine = "q35" if args.mode != "bios" else "pc"
    if args.mode == "secureboot":
        machine += ",smm=on"
    command = [
        "qemu-system-x86_64", "-machine", f"{machine},accel={accel}", "-m", str(args.memory),
        "-smp", str(args.cpus), "-cpu", "host" if accel == "kvm" else args.tcg_cpu,
        "-drive", f"file={args.iso},media=cdrom,readonly=on,if=none,id=cd",
        "-device", "ide-cd,drive=cd,bootindex=0" if args.mode == "bios" else "ide-cd,drive=cd,bootindex=0,bus=ide.0",
        "-vga", "none", "-device", "virtio-vga", "-display", "none",
        "-serial", f"unix:{serial_socket},server=on,wait=off", "-qmp", f"unix:{qmp},server=on,wait=off",
        "-nic", "user,model=virtio-net-pci",
    ]
    if args.mode in FIRMWARE:
        code, variables = (OVMF / name for name in FIRMWARE[args.mode])
        vars_copy = work / "OVMF_VARS.fd"
        shutil.copyfile(variables, vars_copy)
        command += ["-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={code}",
                    "-drive", f"if=pflash,format=raw,unit=1,file={vars_copy}"]
        if args.mode == "secureboot":
            command += ["-global", "driver=cfi.pflash01,property=secure,value=on",
                        "-global", "ICH9-LPC.disable_s3=1"]
    return command


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--iso", type=Path, required=True)
    parser.add_argument("--mode", choices=["bios", "uefi", "secureboot"], default="uefi")
    parser.add_argument("--out", type=Path, default=Path("out/iso-test"))
    parser.add_argument("--grub-wait", type=int, default=90, help="seconds pressing Up before editing GRUB")
    parser.add_argument("--timeout", type=int, default=1500, help="seconds to reach the graphical target")
    parser.add_argument("--desktop-wait", type=int, default=180, help="seconds after graphical.target before the final screenshot")
    parser.add_argument("--memory", type=int, default=4096)
    parser.add_argument("--cpus", type=int, default=4)
    parser.add_argument("--tcg-cpu", default=TCG_CPU,
                        help="CPU model when KVM is unavailable (default: %(default)s)")
    args = parser.parse_args(argv)

    if not args.iso.is_file():
        print(f"error: {args.iso} not found", file=sys.stderr)
        return 2
    if shutil.which("qemu-system-x86_64") is None:
        print("error: qemu-system-x86_64 not found (profile vm)", file=sys.stderr)
        return 2
    if args.mode in FIRMWARE and not all((OVMF / f).is_file() for f in FIRMWARE[args.mode]):
        print("error: OVMF firmware not found (package ovmf)", file=sys.stderr)
        return 2

    out = args.out / args.mode
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="aurion-iso-test-"))
    qmp_path, serial_path, serial_log = work / "qmp.sock", work / "serial.sock", out / "serial.log"
    serial_log.unlink(missing_ok=True)
    command = qemu_command(args, work, qmp_path, serial_path)
    (out / "qemu-command.txt").write_text(" ".join(command) + "\n")
    print(f"[{args.mode}] starting QEMU ({'KVM' if 'accel=kvm' in command[2] else 'TCG emulation'})", flush=True)
    vm = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=open(out / "qemu.log", "wb"))
    results: dict[str, bool] = {}
    try:
        qmp = Qmp(qmp_path)
        serial = SerialConsole(serial_path, serial_log)
        # 1. Stop GRUB's countdown on the first entry (Up is harmless before GRUB).
        start = time.monotonic()
        shot = 0
        while time.monotonic() - start < args.grub_wait:
            qmp.key("up")
            time.sleep(1.5)
            if int(time.monotonic() - start) // 30 > shot:
                shot += 1
                qmp.screenshot(out / f"00-early-{shot}.png")
        qmp.screenshot(out / "01-grub-menu.png")
        # 2. Edit the first entry. GRUB's editor shows "setparams '<title>'",
        #    an empty line, then the entry body ("set gfxpayload=keep",
        #    "linux ..."): the linux line is 3 lines down. Append the console.
        qmp.key("e")
        time.sleep(1)
        for _ in range(LINUX_LINE_OFFSET):
            qmp.key("down")
        qmp.key("end")
        for name in sendkey_names(KERNEL_ARGS):
            qmp.key(name)
        qmp.screenshot(out / "02-grub-edit.png")
        qmp.key("ctrl-x")
        print(f"[{args.mode}] GRUB entry booted with{KERNEL_ARGS}", flush=True)
        # 3. Wait for the login prompt on the serial console: the boot reached
        #    the point where getty runs. (systemd stops printing its status
        #    lines on a console once a getty takes it over, so "Reached target
        #    graphical.target" cannot be awaited there; it is checked in step 5.)
        boot = time.monotonic()
        reached = False
        minute = 0
        while time.monotonic() - boot < args.timeout:
            if vm.poll() is not None:
                print(f"[{args.mode}] QEMU exited unexpectedly (status {vm.returncode}, see qemu.log)", file=sys.stderr)
                break
            if LOGIN_PROMPT.search(serial.text()):
                reached = True
                break
            elapsed = int((time.monotonic() - boot) // 60)
            if elapsed > minute:
                minute = elapsed
                qmp.screenshot(out / f"10-boot-{minute:02d}min.png")
            time.sleep(5)
        results["boot reached the login prompt (serial console)"] = reached
        text = serial.text()
        results["AURION OS console banner (/etc/issue)"] = "AURION OS" in text
        if reached:
            print(f"[{args.mode}] login prompt after {int(time.monotonic() - boot)} s", flush=True)
            # 4. Let the live session start, then look at the screen.
            time.sleep(args.desktop_wait)
            qmp.screenshot(out / "20-desktop.png")
            # 5. Log in on the serial console as the live user (no password)
            #    and ask the system what is running.
            mark = serial.mark()
            serial.send("")
            if serial.wait_for(LOGIN_PROMPT, 60, mark):
                serial.send(LIVE_USER)
                if serial.wait_for(re.compile(r"Password:\s*$", re.M), 10, mark):
                    serial.send("")
                serial.wait_for(re.compile(rf"{LIVE_USER}@\S+:.*\$\s*$", re.M), 60, mark)
            mark = serial.mark()
            serial.send(GUEST_CHECK)
            serial.wait_for(CHECK_LINE, 60, mark)
            check = parse_check(serial.text()[mark:]) or {}
            print(f"[{args.mode}] live system: {check}", flush=True)
            sessions = check.get("types", "")
            results["Linux kernel running"] = bool(check.get("kernel"))
            # casper mounts the squashfs under a writable overlay as "/".
            results["casper live system (boot=casper, overlay root)"] = (
                check.get("casper") == "1" and check.get("rootfs") == "overlay")
            if args.mode == "secureboot":
                results["booted in UEFI mode"] = check.get("efi") == "1"
                # EFI variable SecureBoot = 1: the firmware enforced signatures
                # on shim, GRUB and the kernel during this boot.
                results["Secure Boot enabled (EFI SecureBoot variable = 1)"] = check.get("sb") == "1"
            elif args.mode == "uefi":
                # OVMF without Secure Boot support may not define the variable.
                results["booted in UEFI mode, Secure Boot off"] = (
                    check.get("efi") == "1" and check.get("sb") in ("", "0"))
            else:
                results["booted in legacy BIOS mode (no EFI runtime)"] = check.get("efi") == "0"
            results["graphical.target active"] = check.get("graphical") == "active"
            results["display manager (SDDM) active"] = check.get("dm") == "active"
            results["no failed systemd unit"] = not check.get("failed")
            # A crashed plasmashell is restarted by systemd, so "running" alone
            # would hide it: the journal must hold no core dump.
            results["no crashed process (coredumpctl)"] = not check.get("crashes")
            results["live system is AURION OS (os-release ID=aurion)"] = check.get("os") == "aurion"
            results["KWin Wayland compositor running for the live user"] = check.get("kwin", "0") not in ("", "0")
            results["Plasma shell running for the live user"] = check.get("shell", "0") not in ("", "0")
            # loginctl prints the requested properties in its own order.
            results["live user's graphical session type is wayland"] = any(
                "wayland" in part.split(":") and LIVE_USER in part.split(":") for part in sessions.split(","))
            # Wake the screen (Shift) and take the final screenshot.
            qmp.key("shift")
            time.sleep(5)
            qmp.screenshot(out / "30-final.png")
        try:
            qmp.command("quit")
        except (ConnectionError, RuntimeError, OSError):
            pass
    finally:
        try:
            vm.wait(timeout=20)
        except subprocess.TimeoutExpired:
            vm.kill()
        shutil.rmtree(work, ignore_errors=True)

    for check, ok in results.items():
        print(f"[{args.mode}] {'OK  ' if ok else 'FAIL'} {check}")
    print(f"[{args.mode}] screenshots and serial log: {out}")
    return 0 if results and all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
