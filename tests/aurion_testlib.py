# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared helpers for the AURION OS test suite (standard library only)."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"

_CONF_LINE = re.compile(r'^(AURION_[A-Z0-9_]+)="([^"$`\\]*)"$')


def load_conf(path: Path = ROOT / "aurion.conf") -> dict[str, str]:
    """Parse aurion.conf with the same rules as scripts/lib/common.sh."""
    values: dict[str, str] = {}
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _CONF_LINE.match(raw)
        if match is None:
            raise ValueError(f"{path}:{lineno}: invalid line: {raw!r}")
        values[match.group(1)] = match.group(2)
    return values


def run_script(name: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    """Run a project script and capture its combined output."""
    full_env = {**os.environ, "NO_COLOR": "1", **(env or {})}
    return subprocess.run(
        [str(SCRIPTS / name), *args],
        cwd=ROOT,
        env=full_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=120,
        check=False,
    )
