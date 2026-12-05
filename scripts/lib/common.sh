# SPDX-License-Identifier: GPL-3.0-or-later
# shellcheck shell=bash
#
# AURION OS — shared helpers for project scripts.
# Source this file; do not execute it.

if [[ -n "${AURION_COMMON_LOADED:-}" ]]; then
    return 0
fi
AURION_COMMON_LOADED=1

# Repository root, resolved from this file's location (scripts/lib/).
AURION_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
readonly AURION_ROOT
export AURION_ROOT

# Colours only when writing to a terminal and NO_COLOR is unset.
if [[ -t 1 && -z "${NO_COLOR:-}" ]]; then
    _C_RED=$'\e[31m' _C_GREEN=$'\e[32m' _C_YELLOW=$'\e[33m' _C_BLUE=$'\e[34m' _C_RESET=$'\e[0m'
else
    _C_RED="" _C_GREEN="" _C_YELLOW="" _C_BLUE="" _C_RESET=""
fi

log_info() { printf '%s[INFO]%s %s\n' "${_C_BLUE}" "${_C_RESET}" "$*"; }
log_ok() { printf '%s[ OK ]%s %s\n' "${_C_GREEN}" "${_C_RESET}" "$*"; }
log_warn() { printf '%s[WARN]%s %s\n' "${_C_YELLOW}" "${_C_RESET}" "$*" >&2; }
log_error() { printf '%s[FAIL]%s %s\n' "${_C_RED}" "${_C_RESET}" "$*" >&2; }

die() {
    log_error "$*"
    exit 1
}

# Load aurion.conf (or $AURION_CONF) into the current shell. The file is
# validated first so that only plain KEY="value" assignments are evaluated.
aurion_load_config() {
    local conf="${AURION_CONF:-${AURION_ROOT}/aurion.conf}"
    [[ -r "${conf}" ]] || die "Configuration file not found: ${conf}"

    local line lineno=0
    while IFS= read -r line || [[ -n "${line}" ]]; do
        lineno=$((lineno + 1))
        [[ -z "${line}" || "${line}" =~ ^[[:space:]]*# ]] && continue
        if [[ ! "${line}" =~ ^AURION_[A-Z0-9_]+=\"[^\"\$\`\\]*\"$ ]]; then
            die "${conf}:${lineno}: invalid line (expected AURION_KEY=\"value\"): ${line}"
        fi
    done <"${conf}"

    # shellcheck source=aurion.conf
    source "${conf}"
}

# Return 0 if the given command is available. Also searches the Qt tool
# directories, which Ubuntu does not put on PATH (qmllint, qmltestrunner…).
have_command() {
    command -v "$1" >/dev/null 2>&1 || [[ -x "/usr/lib/qt6/bin/$1" || -x "/usr/lib/qt5/bin/$1" ]]
}

# Return 0 if the given Debian package is installed.
have_package() {
    dpkg-query -W -f='${db:Status-Status}' "$1" 2>/dev/null | grep -qx 'installed'
}
