#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the AURION OS identification files from aurion.conf.

Outputs (in --out): os-release, lsb-release, issue, issue.net.

Compatibility rules (see system/README.md):
- ID=aurion with ID_LIKE="ubuntu debian" so tools fall back to Ubuntu logic.
- VERSION_CODENAME and UBUNTU_CODENAME stay the Ubuntu codename: on Ubuntu,
  `lsb_release -cs` prints VERSION_CODENAME and many third-party installers
  build APT URLs from it. The AURION codename only appears in VERSION.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_LINE = re.compile(r'^(AURION_[A-Z0-9_]+)="([^"$`\\]*)"$')
REQUIRED = ("AURION_NAME", "AURION_ID", "AURION_VERSION", "AURION_CODENAME", "AURION_HOME_URL",
            "AURION_BUG_URL", "AURION_BASE_CODENAME")


def load_conf(path: Path) -> dict[str, str]:
    """Parse aurion.conf with the same strict rules as scripts/lib/common.sh."""
    values: dict[str, str] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        match = _LINE.match(raw)
        if match is None:
            raise ValueError(f"{path}:{lineno}: invalid line: {raw!r}")
        values[match.group(1)] = match.group(2)
    missing = [key for key in REQUIRED if key not in values]
    if missing:
        raise ValueError(f"{path}: missing keys: {', '.join(missing)}")
    return values


def render(conf: dict[str, str]) -> dict[str, str]:
    name = conf["AURION_NAME"]
    version = conf["AURION_VERSION"]
    pretty = f"{name} {version}"
    ubuntu_codename = conf["AURION_BASE_CODENAME"]

    os_release = "\n".join([
        f'PRETTY_NAME="{pretty}"',
        f'NAME="{name}"',
        f'VERSION_ID="{version}"',
        f'VERSION="{version} ({conf["AURION_CODENAME"].capitalize()})"',
        f"VERSION_CODENAME={ubuntu_codename}",
        f"ID={conf['AURION_ID']}",
        'ID_LIKE="ubuntu debian"',
        f'HOME_URL="{conf["AURION_HOME_URL"]}"',
        f'BUG_REPORT_URL="{conf["AURION_BUG_URL"]}"',
        f"UBUNTU_CODENAME={ubuntu_codename}",
        # Icon name, installed in the hicolor theme by aurion-branding.
        "LOGO=aurion-logo",
    ]) + "\n"

    lsb_release = "\n".join([
        f"DISTRIB_ID={conf['AURION_ID'].capitalize()}",
        f"DISTRIB_RELEASE={version}",
        f"DISTRIB_CODENAME={ubuntu_codename}",
        f'DISTRIB_DESCRIPTION="{pretty}"',
    ]) + "\n"

    return {
        "os-release": os_release,
        "lsb-release": lsb_release,
        # Same layout as Ubuntu's: getty expands \n (hostname) and \l (tty).
        "issue": f"{pretty} \\n \\l\n\n",
        "issue.net": f"{pretty}\n",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--conf", type=Path, required=True, help="path to aurion.conf")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    args = parser.parse_args(argv)

    try:
        files = render(load_conf(args.conf))
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (args.out / name).write_text(content, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
