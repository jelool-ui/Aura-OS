#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AURION OS — build the aurion-* Debian packages.
#
# Every directory <module>/<package>/ that contains debian/control is a
# source package. Each one is copied to build/pkg/<package>/ together with
# the project's shared sources of truth (SHARED_INPUTS: aurion.conf at the
# top, and a shared/ tree with the palette, the generators and the logo),
# built as a binary package without root (dpkg-buildpackage -b,
# Rules-Requires-Root: no) and checked with lintian. Resulting .deb files
# are collected in out/debs/.
#
# aurion-archive-keyring is built only when the archive public key exists
# (or AURION_ARCHIVE_KEY names one); in a release build (AURION_RELEASE=1)
# a missing key is an error.
#
# Exit codes: 0 = all built and lintian-clean, 1 = build or lintian failure,
#             2 = usage error.

set -Eeuo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

MODULES=(system desktop branding installer applications)
# Copied into every staged package under shared/ (paths relative to the root).
SHARED_INPUTS=(aurion.conf branding/palette branding/tools branding/logo)
BUILD_DIR="${AURION_ROOT}/build/pkg"
OUT_DIR="${AURION_ROOT}/out/debs"
run_lintian=1
selected=()

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS] [PACKAGE...]

Build the AURION OS source packages (all of them, or only those named).

Options:
  -l, --list         List source packages and exit.
      --no-lintian   Skip the lintian check.
  -h, --help         Show this help and exit.

Output: ${OUT_DIR}
EOF
}

# Print "<name> <path>" for every source package, sorted by name.
find_packages() {
    local module control dir
    for module in "${MODULES[@]}"; do
        [[ -d "${AURION_ROOT}/${module}" ]] || continue
        while IFS= read -r control; do
            dir="$(dirname "$(dirname "${control}")")"
            printf '%s %s\n' "$(basename "${dir}")" "${dir}"
        done < <(find "${AURION_ROOT}/${module}" -mindepth 3 -maxdepth 3 -path '*/debian/control')
    done | sort
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -l | --list)
            find_packages | awk '{print $1}'
            exit 0
            ;;
        --no-lintian) run_lintian=0; shift ;;
        -h | --help) usage; exit 0 ;;
        -*) log_error "Unknown option: $1"; usage >&2; exit 2 ;;
        *) selected+=("$1"); shift ;;
    esac
done

for tool in dpkg-buildpackage dh python3; do
    have_command "${tool}" || die "${tool} not found: run scripts/check-deps.sh --profile packaging --install"
done
if [[ ${run_lintian} -eq 1 ]]; then
    have_command lintian || die "lintian not found: run scripts/check-deps.sh --profile packaging --install"
fi

mapfile -t packages < <(find_packages)
[[ ${#packages[@]} -gt 0 ]] || die "No source package found."

if [[ ${#selected[@]} -gt 0 ]]; then
    filtered=()
    for name in "${selected[@]}"; do
        match="$(printf '%s\n' "${packages[@]}" | awk -v n="${name}" '$1 == n')"
        [[ -n "${match}" ]] || { log_error "Unknown package: ${name}"; exit 2; }
        filtered+=("${match}")
    done
    packages=("${filtered[@]}")
fi

mkdir -p "${BUILD_DIR}" "${OUT_DIR}"
# Reproducible builds: each package gets as build date (SOURCE_DATE_EPOCH)
# the date of the last commit that changed its sources (its directory and
# SHARED_INPUTS), unless SOURCE_DATE_EPOCH is given, and all
# its staged files get that date. The same sources then give the same .deb,
# byte for byte, whatever the checkout date of the files or later commits
# elsewhere in the repository.
fixed_epoch="${SOURCE_DATE_EPOCH:-}"
# A shallow clone (CI checkout with fetch-depth 1) only knows its last commit:
# every package would get that date. Refused for a release build, warned
# otherwise.
if [[ -z "${fixed_epoch}" && "$(git -C "${AURION_ROOT}" rev-parse --is-shallow-repository 2>/dev/null)" == true ]]; then
    if [[ "${AURION_RELEASE:-0}" == 1 ]]; then
        log_error "shallow git clone: packages would not be reproducible (fetch the full history: actions/checkout fetch-depth: 0)"
        exit 1
    fi
    log_warn "shallow git clone: package dates come from the last commit only (not reproducible)"
fi
package_epoch() {
    local src="$1" epoch
    if [[ -n "${fixed_epoch}" ]]; then
        echo "${fixed_epoch}"
    elif epoch="$(git -C "${AURION_ROOT}" log -1 --format=%ct -- "${src#"${AURION_ROOT}/"}" "${SHARED_INPUTS[@]}" 2>/dev/null)" \
        && [[ -n "${epoch}" ]]; then
        echo "${epoch}"
    else
        date +%s
    fi
}
status=0

for entry in "${packages[@]}"; do
    name="${entry%% *}"
    src="${entry#* }"
    stage="${BUILD_DIR:?}/${name:?}"
    log_info "Building ${name} (${src#"${AURION_ROOT}/"})"

    # The archive keyring needs the maintainer's public key (see
    # system/aurion-archive-keyring/keys/README.md); AURION_ARCHIVE_KEY
    # stages another public key file instead (tests). Without a key the
    # package is skipped, unless AURION_RELEASE=1 (release).
    key_file="${src}/keys/aurion-archive-keyring.asc"
    [[ -n "${AURION_ARCHIVE_KEY:-}" ]] && key_file="${AURION_ARCHIVE_KEY}"
    if [[ "${name}" == aurion-archive-keyring && ! -s "${key_file}" ]]; then
        if [[ "${AURION_RELEASE:-0}" == 1 ]]; then
            log_error "${name}: no public key (${key_file#"${AURION_ROOT}/"}), see scripts/make-signing-key.sh"
            status=1
        else
            log_warn "${name}: skipped, no public key yet (see scripts/make-signing-key.sh)"
        fi
        continue
    fi

    rm -rf -- "${stage}"
    cp -a "${src}" "${stage}"
    if [[ "${name}" == aurion-archive-keyring ]]; then
        cp "${key_file}" "${stage}/keys/aurion-archive-keyring.asc"
    fi
    cp "${AURION_ROOT}/aurion.conf" "${stage}/aurion.conf"
    for input in "${SHARED_INPUTS[@]}"; do
        mkdir -p "${stage}/shared/$(dirname "${input}")"
        cp -a "${AURION_ROOT}/${input}" "${stage}/shared/${input}"
    done
    SOURCE_DATE_EPOCH="$(package_epoch "${src}")"
    export SOURCE_DATE_EPOCH
    find "${stage}" -exec touch -h -d "@${SOURCE_DATE_EPOCH}" {} +
    find "${BUILD_DIR}" -maxdepth 1 -type f -name "${name}_*" -delete

    log_file="${BUILD_DIR}/${name}.build.log"
    if ! (cd "${stage}" && dpkg-buildpackage -b --no-sign) >"${log_file}" 2>&1; then
        log_error "${name}: build failed (log: ${log_file#"${AURION_ROOT}/"})"
        tail -n 20 "${log_file}" >&2
        status=1
        continue
    fi

    changes=("${BUILD_DIR}/${name}"_*.changes)
    # The .changes "Files:" section lists exactly what this build produced.
    mapfile -t debs < <(awk '/^Files:/ {f = 1; next} /^[^ ]/ {f = 0} f && $NF ~ /\.deb$/ {print $NF}' "${changes[0]}")
    if [[ ${run_lintian} -eq 1 ]]; then
        # Errors and warnings fail the build; overrides must be justified in
        # debian/<package>.lintian-overrides.
        if lintian --fail-on error,warning --info "${changes[0]}"; then
            log_ok "${name}: lintian clean"
        else
            log_error "${name}: lintian reported errors or warnings"
            status=1
        fi
    fi
    for deb in "${debs[@]}"; do
        cp "${BUILD_DIR}/${deb}" "${OUT_DIR}/"
        log_ok "  ${deb}"
    done
done

echo
if [[ ${status} -eq 0 ]]; then
    log_ok "${#packages[@]} source package(s) built in ${OUT_DIR#"${AURION_ROOT}/"}."
else
    log_error "Package build failed."
fi
exit "${status}"
