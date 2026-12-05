#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fill in the AURION OS installer templates from aurion.conf and the palette.

Inputs: branding/*.in, branding/lang/*.ts and files/aurion-installer.desktop.in
of this package. Outputs (in --out): branding/branding.desc, branding/show.qml,
branding/lang/*.ts (to be compiled with lrelease) and aurion-installer.desktop.

Placeholders: @AURION_<KEY>@ (aurion.conf) and @COLOR_<TOKEN>@ (dark theme
of the palette: the installer runs in the dark AURION session). A template
that still holds a placeholder after substitution is an error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_LINE = re.compile(r'^(AURION_[A-Z0-9_]+)="([^"$`\\]*)"$')
_PLACEHOLDER = re.compile(r"@[A-Z][A-Z0-9_]*@")
REQUIRED = ("AURION_NAME", "AURION_VERSION", "AURION_HOME_URL", "AURION_BUG_URL")
# Calamares colours: palette tokens of the dark theme.
COLORS = {
    "SIDEBAR": "window",
    "VIEW": "view",
    "TEXT": "text",
    "TEXT_MUTED": "text-muted",
    "ACCENT": "accent",
    "ON_ACCENT": "on-accent",
}
HERE = Path(__file__).resolve().parent
TEMPLATES = {
    "branding/branding.desc.in": "branding/branding.desc",
    "branding/show.qml.in": "branding/show.qml",
    "files/aurion-installer.desktop.in": "aurion-installer.desktop",
}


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


def palette_colors(path: Path) -> dict[str, str]:
    """Resolve the COLORS tokens of the dark theme to #RRGGBB values."""
    palette = json.loads(path.read_text(encoding="utf-8"))
    base, dark = palette["base"], palette["themes"]["dark"]
    return {f"COLOR_{name}": base[dark[token]] for name, token in COLORS.items()}


def substitute(text: str, values: dict[str, str], source: str) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(0)[1:-1]
        if key not in values:
            raise ValueError(f"{source}: unknown placeholder {match.group(0)}")
        return values[key]

    result = _PLACEHOLDER.sub(replace, text)
    leftover = _PLACEHOLDER.search(result)
    if leftover is not None:
        raise ValueError(f"{source}: placeholder left: {leftover.group(0)}")
    return result


def render(conf: dict[str, str], colors: dict[str, str], src: Path = HERE) -> dict[str, str]:
    """Return {output path: content} for every template."""
    values = {**conf, **colors}
    outputs = {out: substitute((src / tmpl).read_text(encoding="utf-8"), values, tmpl)
               for tmpl, out in TEMPLATES.items()}
    for ts in sorted((src / "branding" / "lang").glob("*.ts")):
        rel = f"branding/lang/{ts.name}"
        outputs[rel] = substitute(ts.read_text(encoding="utf-8"), values, rel)
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--conf", type=Path, required=True, help="aurion.conf")
    parser.add_argument("--palette", type=Path, required=True, help="aurion-colors.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        outputs = render(load_conf(args.conf), palette_colors(args.palette))
    except (OSError, ValueError, KeyError) as exc:
        print(f"make-branding: {exc}", file=sys.stderr)
        return 1
    for rel, content in outputs.items():
        path = args.out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
