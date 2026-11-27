#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AURION OS — build-host dependency checker.
#
# Reads the manifests in scripts/deps/<profile>.list and reports which tools
# and packages are missing on this machine.
#
# Exit codes: 0 = everything present, 1 = something missing, 2 = usage error.

set -Eeuo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

DEPS_DIR="${AURION_DEPS_DIR:-${AURION_ROOT}/scripts/deps}"

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Check that the tools needed to work on AURION OS are installed.

Options:
  -p, --profile NAME   Profile to check (repeatable). Default: core,lint.
                       Use "all" for every profile.
  -l, --list           List available profiles and exit.
  -i, --install        Install missing packages with apt-get (uses sudo
                       when not root). Without it, the command is printed.
  -h, --help           Show this help and exit.

Profiles are defined in: ${DEPS_DIR}
EOF
}

list_profiles() {
    local f
    for f in "${DEPS_DIR}"/*.list; do
        [[ -e "${f}" ]] || continue
        basename "${f}" .list
    done
}

profiles=()
do_install=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        -p | --profile)
            [[ $# -ge 2 ]] || { usage >&2; exit 2; }
            IFS=',' read -r -a _p <<<"$2"
            profiles+=("${_p[@]}")
            shift 2
            ;;
        -l | --list)
            list_profiles
            exit 0
            ;;
        -i | --install)
            do_install=1
            shift
            ;;
        -h | --help)
            usage
            exit 0
            ;;
        *)
            log_error "Unknown option: $1"
            usage >&2
            exit 2
            ;;
    esac
done

[[ ${#profiles[@]} -gt 0 ]] || profiles=(core lint)
if [[ " ${profiles[*]} " == *" all "* ]]; then
    mapfile -t profiles < <(list_profiles)
fi

has_dpkg=1
if ! command -v dpkg-query >/dev/null 2>&1; then
    has_dpkg=0
    log_warn "dpkg-query not found: package-only entries cannot be verified (non-Debian host?)."
fi

missing_pkgs=()
missing_count=0
checked_count=0

for profile in "${profiles[@]}"; do
    manifest="${DEPS_DIR}/${profile}.list"
    if [[ ! -r "${manifest}" ]]; then
        log_error "Unknown profile '${profile}' (no ${manifest})."
        exit 2
    fi

    log_info "Profile: ${profile}"
    while IFS='|' read -r cmd pkg desc || [[ -n "${cmd}" ]]; do
        [[ -z "${cmd}" || "${cmd}" == \#* ]] && continue
        if [[ -z "${pkg}" ]]; then
            log_error "${manifest}: malformed entry '${cmd}'."
            exit 2
        fi
        checked_count=$((checked_count + 1))

        if [[ "${cmd}" == "-" ]]; then
            if [[ ${has_dpkg} -eq 0 ]]; then
                log_warn "  ? ${pkg} — ${desc} (not verifiable)"
                continue
            fi
            if have_package "${pkg}"; then
                log_ok "  ${pkg} — ${desc}"
                continue
            fi
        elif have_command "${cmd}"; then
            log_ok "  ${cmd} — ${desc}"
            continue
        fi

        label="${cmd}"
        [[ "${cmd}" != "-" ]] || label="${pkg}"
        log_error "  ${label} missing (package: ${pkg}) — ${desc}"
        missing_count=$((missing_count + 1))
        [[ " ${missing_pkgs[*]-} " == *" ${pkg} "* ]] || missing_pkgs+=("${pkg}")
    done <"${manifest}"
done

echo
if [[ ${missing_count} -eq 0 ]]; then
    log_ok "All ${checked_count} dependencies present (profiles: ${profiles[*]})."
    exit 0
fi

log_error "${missing_count} of ${checked_count} dependencies missing."
install_cmd=(apt-get install -y --no-install-recommends "${missing_pkgs[@]}")

if [[ ${do_install} -eq 1 ]]; then
    [[ ${EUID} -eq 0 ]] || install_cmd=(sudo "${install_cmd[@]}")
    log_info "Running: ${install_cmd[*]}"
    "${install_cmd[@]}"
    log_info "Re-checking…"
    recheck=()
    for profile in "${profiles[@]}"; do recheck+=(--profile "${profile}"); done
    exec "$0" "${recheck[@]}"
fi

log_info "To install them: sudo ${install_cmd[*]}"
exit 1
