#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AURION OS — build-host environment audit.
#
# Verifies that the machine matches the reference build host (Ubuntu 24.04,
# amd64), has enough resources, and that the Git repository is usable.
# Hard requirements fail the run; recommendations only warn.
#
# Exit codes: 0 = OK (warnings allowed), 1 = a hard requirement failed,
#             2 = usage error.

set -Eeuo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

# Thresholds (GiB). The ISO build (later phases) needs far more than the
# repository work done today, hence two levels.
MIN_DISK_GIB=5
ISO_DISK_GIB=30
MIN_RAM_GIB=4

OS_RELEASE="${AURION_OS_RELEASE:-/etc/os-release}"
strict=0
failures=0
warnings=0

usage() {
    cat <<EOF
Usage: $(basename "$0") [--strict] [-h|--help]

Audit the build host for AURION OS development.

  --strict   Treat recommendations (warnings) as failures.
  -h,--help  Show this help and exit.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --strict) strict=1; shift ;;
        -h | --help) usage; exit 0 ;;
        *) log_error "Unknown option: $1"; usage >&2; exit 2 ;;
    esac
done

fail() { log_error "$*"; failures=$((failures + 1)); }
warn() { log_warn "$*"; warnings=$((warnings + 1)); }

# Read one field of os-release without executing the file.
os_release_field() {
    local value
    value="$(sed -n -E "s/^$1=\"?([^\"]*)\"?$/\1/p" "${OS_RELEASE}" | head -n1)"
    echo "${value:-unknown}"
}

aurion_load_config

# --- Operating system --------------------------------------------------------
if [[ -r "${OS_RELEASE}" ]]; then
    os_id="$(os_release_field ID)"
    os_version="$(os_release_field VERSION_ID)"
    if [[ "${os_id}" == "${AURION_BASE_ID}" && "${os_version}" == "${AURION_BASE_VERSION}" ]]; then
        log_ok "OS: ${os_id} ${os_version} (reference build host)"
    else
        warn "OS: ${os_id} ${os_version} — reference host is ${AURION_BASE_ID} ${AURION_BASE_VERSION}; package builds may differ."
    fi
else
    warn "Cannot read ${OS_RELEASE}; OS not identified."
fi

# --- Architecture ------------------------------------------------------------
if command -v dpkg >/dev/null 2>&1; then
    arch="$(dpkg --print-architecture)"
else
    arch="$(uname -m)"
fi
case "${arch}" in
    "${AURION_ARCH}" | x86_64) log_ok "Architecture: ${arch}" ;;
    *) fail "Architecture: ${arch} — only ${AURION_ARCH} is supported." ;;
esac

# --- Resources ---------------------------------------------------------------
disk_kib="$(df -Pk "${AURION_ROOT}" | awk 'NR==2 {print $4}')"
disk_gib=$((disk_kib / 1024 / 1024))
if ((disk_gib < MIN_DISK_GIB)); then
    fail "Free disk: ${disk_gib} GiB — at least ${MIN_DISK_GIB} GiB required."
elif ((disk_gib < ISO_DISK_GIB)); then
    warn "Free disk: ${disk_gib} GiB — ${ISO_DISK_GIB} GiB recommended for ISO builds."
else
    log_ok "Free disk: ${disk_gib} GiB"
fi

if [[ -r /proc/meminfo ]]; then
    ram_gib=$(($(awk '/^MemTotal:/ {print $2}' /proc/meminfo) / 1024 / 1024))
    if ((ram_gib < MIN_RAM_GIB)); then
        warn "RAM: ${ram_gib} GiB — ${MIN_RAM_GIB} GiB recommended."
    else
        log_ok "RAM: ${ram_gib} GiB"
    fi
fi
log_ok "CPU threads: $(nproc 2>/dev/null || echo '?')"

# --- Git ---------------------------------------------------------------------
if ! command -v git >/dev/null 2>&1; then
    fail "git is not installed."
elif ! git -C "${AURION_ROOT}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    fail "${AURION_ROOT} is not a Git working tree."
else
    log_ok "Git: $(git --version | awk '{print $3}'), branch '$(git -C "${AURION_ROOT}" rev-parse --abbrev-ref HEAD)'"
    if git -C "${AURION_ROOT}" remote get-url origin >/dev/null 2>&1; then
        log_ok "Remote origin: $(git -C "${AURION_ROOT}" remote get-url origin | sed -E 's#://[^@/]+@#://#')"
    else
        warn "No 'origin' remote configured."
    fi
    for key in user.name user.email; do
        git -C "${AURION_ROOT}" config "${key}" >/dev/null || warn "git ${key} is not set (needed to commit)."
    done
fi

# --- Summary -----------------------------------------------------------------
echo
if ((failures > 0)); then
    log_error "${failures} failure(s), ${warnings} warning(s)."
    exit 1
fi
if ((strict == 1 && warnings > 0)); then
    log_error "${warnings} warning(s) treated as failures (--strict)."
    exit 1
fi
log_ok "Environment OK (${warnings} warning(s))."
