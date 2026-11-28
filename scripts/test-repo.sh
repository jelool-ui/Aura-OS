#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AURION OS — end-to-end test of the signed APT archive.
#
# DESTRUCTIVE: installs and purges aurion-archive-keyring and
# aurion-apt-source on the running system. Run it only as root in a
# disposable Ubuntu 26.04 environment (CI container, chroot, VM). It refuses
# to run without --yes. Nothing is published: the archive is served on
# 127.0.0.1 and signed with a throwaway key created for the test.
#
# Scenario:
#   1. throwaway key (scripts/make-signing-key.sh --no-passphrase), keyring
#      packages built with it (scripts/build-packages.sh)
#   2. archive published with scripts/publish-repo.sh (only the subkey, as
#      in CI), served over HTTP; packages installed; the installed APT
#      source (URI pointed at the local server) gives a verified update
#   3. a newer version of the packages is published: APT upgrades to it
#   4. a modified Packages index, then an archive signed by another key,
#      are refused by APT
#   5. the packages are purged: no APT source or key left
#
# Exit codes: 0 = all checks passed, 1 = a check failed, 2 = usage error.

set -Eeuo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

confirmed=0
keep=0
port=8765
failures=0

usage() {
    cat <<EOF
Usage: $(basename "$0") --yes [--port PORT]

Test the signed APT archive end to end. DESTRUCTIVE: modifies the system.

  --yes          Confirm that this is a disposable test system.
  --port PORT    Local HTTP port (default: ${port}).
  --keep         Keep the work directory (archive, logs) for inspection.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --yes) confirmed=1; shift ;;
        --port) port="${2:?}"; shift 2 ;;
        --keep) keep=1; shift ;;
        -h | --help) usage; exit 0 ;;
        *) log_error "Unknown option: $1"; usage >&2; exit 2 ;;
    esac
done
[[ ${confirmed} -eq 1 ]] || { usage >&2; exit 2; }
[[ ${EUID} -eq 0 ]] || die "run as root (disposable system only)"
aurion_load_config
for tool in gpg gpgv apt-ftparchive dpkg-buildpackage python3; do
    have_command "${tool}" || die "${tool} not found: run scripts/check-deps.sh --profile repo --profile packaging --install"
done

work="$(mktemp -d)"
chmod 0755 "${work}"
server_pid=""
cleanup() {
    [[ -n "${server_pid}" ]] && kill "${server_pid}" 2>/dev/null
    # Test-key packages out of out/debs, previous packages back.
    rm -f "${AURION_ROOT}"/out/debs/aurion-archive-keyring_*_all.deb "${AURION_ROOT}"/out/debs/aurion-apt-source_*_all.deb
    if [[ -d "${work}/saved" ]]; then
        find "${work}/saved" -maxdepth 1 -name '*.deb' -exec mv -t "${AURION_ROOT}/out/debs" {} +
    fi
    if [[ ${keep} -eq 1 ]]; then
        log_info "work directory kept: ${work}"
    else
        rm -rf -- "${work:?}"
    fi
}
trap cleanup EXIT

check() {
    local description="$1"; shift
    if "$@" >>"${work}/check.log" 2>&1; then
        log_ok "${description}"
    else
        log_error "${description}"
        tail -n 15 "${work}/check.log" >&2
        failures=$((failures + 1))
    fi
}

# APT restricted to the AURION source: a copy of the installed file, with
# the URI of the local server (the test changes nothing else). Own download
# cache: a package of the same name and size left in /var/cache/apt by an
# earlier run (another throwaway key) must not be reused.
apt_local() {
    local tool=apt-get
    [[ "$1" == policy ]] && tool=apt-cache
    "${tool}" -o Dir::Etc::SourceList=/dev/null -o Dir::Etc::SourceParts="${work}/sources" \
        -o Dir::State::Lists="${work}/lists" -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache= \
        -o Dir::Cache::Archives="${work}/archives" -o APT::Get::List-Cleanup=false "$@"
}
reset_lists() {  # downloads run as _apt
    rm -rf "${work}/lists"
    mkdir -p "${work}/lists/partial" "${work}/archives/partial"
    chown _apt:root "${work}/lists/partial" "${work}/archives/partial"
}
point_source_at_server() {
    mkdir -p "${work}/sources"
    reset_lists
    sed "s|^URIs: .*|URIs: http://127.0.0.1:${port}/|" /etc/apt/sources.list.d/aurion.sources \
        >"${work}/sources/aurion.sources"
}

# Copy of a .deb with another version (and the same version in its
# dependency on aurion-archive-keyring): the "update" published in step 3.
bump_deb() {
    local deb="$1" version="$2" out="$3" tree
    tree="${work}/tree-$(basename "${deb}")"
    dpkg-deb -R "${deb}" "${tree}"
    sed -i -e "s/^Version: .*/Version: ${version}/" \
        -e "s/aurion-archive-keyring (= [^)]*)/aurion-archive-keyring (= ${version})/" "${tree}/DEBIAN/control"
    dpkg-deb --root-owner-group -Zxz -b "${tree}" "${out}/" >/dev/null
}

installed_version() { dpkg-query -W -f='${Version}' "$1" 2>/dev/null; }

log_info "1. Throwaway key and keyring packages"
"${AURION_ROOT}/scripts/make-signing-key.sh" --home "${work}/key" --no-passphrase \
    --uid "AURION test key <test@invalid>" >/dev/null 2>&1
"${AURION_ROOT}/scripts/make-signing-key.sh" --home "${work}/otherkey" --no-passphrase \
    --uid "Unrelated test key <other@invalid>" >/dev/null 2>&1
# Keep keyring packages already built (with the real key) out of the way:
# the test builds its own and puts the previous ones back at the end.
mkdir -p "${work}/saved"
find "${AURION_ROOT}/out/debs" -maxdepth 1 \( -name 'aurion-archive-keyring_*' -o -name 'aurion-apt-source_*' \) \
    -exec mv -t "${work}/saved" {} + 2>/dev/null || true
AURION_ARCHIVE_KEY="${work}/key/aurion-archive-keyring.asc" \
    "${AURION_ROOT}/scripts/build-packages.sh" --no-lintian aurion-archive-keyring >"${work}/build.log" 2>&1 \
    || { tail -n 20 "${work}/build.log" >&2; die "keyring build failed"; }
mkdir -p "${work}/v1" "${work}/v2"
cp "${AURION_ROOT}"/out/debs/aurion-archive-keyring_*_all.deb "${AURION_ROOT}"/out/debs/aurion-apt-source_*_all.deb "${work}/v1/"
v1="$(dpkg-deb -f "${work}"/v1/aurion-apt-source_*_all.deb Version)"
v2="${v1}+repotest1"
for deb in "${work}"/v1/*.deb; do bump_deb "${deb}" "${v2}" "${work}/v2"; done

publish() {  # publish <debs dir> <key home> [public key]
    "${AURION_ROOT}/scripts/publish-repo.sh" --debs "$1" --out "${work}/repo" \
        --key-file "$2/aurion-signing-subkey.asc" --public-key "${3:-$2/aurion-archive-keyring.asc}"
}

log_info "2. Signed archive, installation, update"
check "archive v${v1} published and verified (signing subkey only)" publish "${work}/v1" "${work}/key"
check "InRelease and Release.gpg present" test -s "${work}/repo/dists/${AURION_BASE_CODENAME}/InRelease" -a \
    -s "${work}/repo/dists/${AURION_BASE_CODENAME}/Release.gpg"
check "publish-repo refuses a key that is not the archive key" \
    bash -c "! '${AURION_ROOT}/scripts/publish-repo.sh' --debs '${work}/v1' --out '${work}/wrong' \
        --key-file '${work}/otherkey/aurion-signing-subkey.asc' --public-key '${work}/key/aurion-archive-keyring.asc'"
python3 -m http.server --bind 127.0.0.1 --directory "${work}/repo" "${port}" >"${work}/http.log" 2>&1 &
server_pid=$!
for _ in $(seq 50); do python3 -c "import socket; socket.create_connection(('127.0.0.1', ${port}), 1)" 2>/dev/null && break; sleep 0.2; done

check "keyring and APT source installed" apt-get install -y -q "${work}"/v1/*.deb
check "APT source uses the AURION key (Signed-By)" \
    grep -qx 'Signed-By: /usr/share/keyrings/aurion-archive-keyring.gpg' /etc/apt/sources.list.d/aurion.sources
check "APT source points at ${AURION_REPO_URL}" grep -qx "URIs: ${AURION_REPO_URL}" /etc/apt/sources.list.d/aurion.sources
point_source_at_server
# apt update; its output goes to the test log and to ${work}/update.out.
local_update() {
    apt_local update >"${work}/update.out" 2>&1
    local status=$?
    cat "${work}/update.out"
    return "${status}"
}
update_verified() {
    local_update && grep -q 'InRelease' "${work}/update.out" && ! grep -qE '^(W|E):' "${work}/update.out"
}
candidate_is() {  # the policy output goes to the test log
    apt_local policy "$1" >"${work}/policy.out" 2>&1
    cat "${work}/policy.out"
    grep -qx "  Candidate: $2" "${work}/policy.out"
}
update_refused() {  # update_refused <extended regex of the APT error>
    local_update
    grep -qE "$1" "${work}/update.out"
}

check "apt update verifies the archive signature" update_verified
check "aurion-apt-source ${v1} available from the archive" candidate_is aurion-apt-source "${v1}"

log_info "3. Upgrade from the archive"
# The test server's Last-Modified has a one-second resolution: a new
# InRelease written in the same second as the previous one would be
# answered "304 Not Modified" to APT's conditional request.
sleep 2
check "archive v${v2} published" publish "${work}/v2" "${work}/key"
check "apt update sees v${v2}" update_verified
check "candidate is ${v2}" candidate_is aurion-apt-source "${v2}"
check "apt upgrades the packages from the archive" \
    apt_local install -y -q --only-upgrade aurion-archive-keyring aurion-apt-source
check "aurion-apt-source ${v2} installed" test "$(installed_version aurion-apt-source)" = "${v2}"
check "aurion-archive-keyring ${v2} installed" test "$(installed_version aurion-archive-keyring)" = "${v2}"

log_info "4. Refused archives"
echo "Package: aurion-injected" >>"${work}/repo/dists/${AURION_BASE_CODENAME}/main/binary-amd64/Packages"
rm -f "${work}/repo/dists/${AURION_BASE_CODENAME}/main/binary-amd64/Packages."{gz,xz}
reset_lists
check "modified Packages index refused (hash mismatch)" update_refused 'Hash Sum mismatch|unexpected size'
check "no package taken from the modified index" bash -c "! apt-cache -o Dir::Etc::SourceList=/dev/null \
    -o Dir::Etc::SourceParts='${work}/sources' -o Dir::State::Lists='${work}/lists' -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache= \
    show aurion-injected"
check "archive signed by another key published" publish "${work}/v2" "${work}/otherkey"
reset_lists
check "archive signed by another key refused" update_refused 'NO_PUBKEY|Missing key|is not signed'
check "nothing available from the refused archive" bash -c "! apt-cache -o Dir::Etc::SourceList=/dev/null \
    -o Dir::Etc::SourceParts='${work}/sources' -o Dir::State::Lists='${work}/lists' -o Dir::Cache::pkgcache= -o Dir::Cache::srcpkgcache= \
    policy aurion-apt-source \
    | grep -q 'http://127.0.0.1'"

log_info "5. Purge"
check "packages purged" apt-get purge -y -q aurion-apt-source aurion-archive-keyring
check "no AURION APT source or key left" test ! -e /etc/apt/sources.list.d/aurion.sources -a \
    ! -e /usr/share/keyrings/aurion-archive-keyring.gpg

echo
if [[ ${failures} -eq 0 ]]; then
    log_ok "Signed APT archive: all checks passed."
else
    log_error "${failures} check(s) failed."
    exit 1
fi
