#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AURION OS — build the signed APT archive from the built packages.
#
#   <out>/pool/main/<letter>/<source>/*.deb
#   <out>/dists/<suite>/main/binary-amd64/Packages{,.gz,.xz}
#   <out>/dists/<suite>/{Release,InRelease,Release.gpg}
#   <out>/aurion-archive-keyring.asc   (public key, for manual setups)
#
# The signing key is read from a GnuPG home (--gnupghome) or imported from
# an armored secret key file (--key-file, e.g. the AURION_SIGNING_KEY secret
# written to a temporary file by CI). The archive is checked with gpgv
# against --public-key before the script succeeds: the key that signs must
# be the one aurion-archive-keyring ships.
#
# Exit codes: 0 = archive written and verified, 1 = failure, 2 = usage error.

set -Eeuo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

debs_dir="${AURION_ROOT}/out/debs"
out_dir="${AURION_ROOT}/out/repo"
public_key="${AURION_ROOT}/system/aurion-archive-keyring/keys/aurion-archive-keyring.asc"
gnupghome=""
key_file=""
passphrase_file=""

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Build the signed AURION OS APT archive.

Options:
  --debs DIR             Packages to publish (default: out/debs).
  --out DIR              Archive directory to create (default: out/repo); replaced.
  --public-key FILE      Public key the signature must verify against
                         (default: system/aurion-archive-keyring/keys/aurion-archive-keyring.asc).
  --gnupghome DIR        GnuPG home holding the secret signing key.
  --key-file FILE        Armored secret (sub)key to import into a temporary home.
  --passphrase-file FILE Passphrase of the secret key (optional).
  -h, --help             Show this help and exit.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --debs) debs_dir="${2:?}"; shift 2 ;;
        --out) out_dir="${2:?}"; shift 2 ;;
        --public-key) public_key="${2:?}"; shift 2 ;;
        --gnupghome) gnupghome="${2:?}"; shift 2 ;;
        --key-file) key_file="${2:?}"; shift 2 ;;
        --passphrase-file) passphrase_file="${2:?}"; shift 2 ;;
        -h | --help) usage; exit 0 ;;
        *) log_error "Unknown option: $1"; usage >&2; exit 2 ;;
    esac
done

aurion_load_config
for tool in gpg gpgv apt-ftparchive xz dpkg-deb; do
    have_command "${tool}" || die "${tool} not found: run scripts/check-deps.sh --profile repo --install"
done
[[ -s "${public_key}" ]] || die "no public key ${public_key}: see scripts/make-signing-key.sh"
if [[ -n "${gnupghome}" && -n "${key_file}" ]] || [[ -z "${gnupghome}" && -z "${key_file}" ]]; then
    log_error "give exactly one of --gnupghome and --key-file"; exit 2
fi
shopt -s nullglob
debs=("${debs_dir}"/*.deb)
[[ ${#debs[@]} -gt 0 ]] || die "no .deb in ${debs_dir}"
for deb in "${debs[@]}"; do
    [[ "$(dpkg-deb -f "${deb}" Package)" == "${AURION_PKG_PREFIX}"-* ]] \
        || die "$(basename "${deb}"): only ${AURION_PKG_PREFIX}-* packages belong in the AURION archive"
done

work="$(mktemp -d)"
trap 'rm -rf -- "${work:?}"' EXIT
if [[ -n "${key_file}" ]]; then
    gnupghome="${work}/gnupg"
    mkdir -m 0700 "${gnupghome}"
    gpg --homedir "${gnupghome}" --batch --quiet --import "${key_file}"
fi
gpg_sign=(gpg --homedir "${gnupghome}" --batch --quiet --yes --digest-algo SHA512)
[[ -n "${passphrase_file}" ]] && gpg_sign+=(--pinentry-mode loopback --passphrase-file "${passphrase_file}")

# The signing key: a secret subkey (or primary key) usable for signing whose
# primary key is the one in the public key file.
public_fpr="$(gpg --batch --with-colons --show-keys "${public_key}" | awk -F: '$1 == "fpr" {print $10; exit}')"
signer="$(gpg --homedir "${gnupghome}" --batch --with-colons --list-secret-keys "${public_fpr}" 2>/dev/null \
    | awk -F: '($1 == "sec" || $1 == "ssb") && $12 ~ /s/ && $15 != "#" {want = 1; next}
               want && $1 == "fpr" {print $10; exit} {want = 0}' || true)"
[[ -n "${signer}" ]] || die "no secret signing key of ${public_fpr} in the GnuPG home"

suite="${AURION_BASE_CODENAME}"
rm -rf -- "${out_dir:?}"
mkdir -p "${out_dir}/dists/${suite}/main/binary-amd64"
for deb in "${debs[@]}"; do
    source_name="$(dpkg-deb -f "${deb}" Source | awk '{print $1}')"
    [[ -n "${source_name}" ]] || source_name="$(dpkg-deb -f "${deb}" Package)"
    dest="${out_dir}/pool/main/${source_name:0:1}/${source_name}"
    mkdir -p "${dest}"
    cp "${deb}" "${dest}/"
done

(
    cd "${out_dir}"
    index="dists/${suite}/main/binary-amd64/Packages"
    apt-ftparchive --arch amd64 packages pool/main >"${index}"
    gzip -9nk "${index}"
    xz -9k "${index}"
    apt-ftparchive \
        -o "APT::FTPArchive::Release::Origin=${AURION_NAME}" \
        -o "APT::FTPArchive::Release::Label=${AURION_NAME}" \
        -o "APT::FTPArchive::Release::Suite=${suite}" \
        -o "APT::FTPArchive::Release::Codename=${suite}" \
        -o "APT::FTPArchive::Release::Architectures=amd64" \
        -o "APT::FTPArchive::Release::Components=main" \
        -o "APT::FTPArchive::Release::Description=${AURION_NAME} packages for Ubuntu ${AURION_BASE_VERSION}" \
        release "dists/${suite}" >"${work}/Release"
    mv "${work}/Release" "dists/${suite}/Release"
)
release="${out_dir}/dists/${suite}/Release"
"${gpg_sign[@]}" --local-user "${signer}!" --clearsign --output "${out_dir}/dists/${suite}/InRelease" "${release}"
"${gpg_sign[@]}" --local-user "${signer}!" --armor --detach-sign --output "${release}.gpg" "${release}"
cp "${public_key}" "${out_dir}/aurion-archive-keyring.asc"

# Verify as APT would, with the public key only.
gpg --batch --quiet --dearmor --output "${work}/keyring.gpg" "${public_key}"
gpgv --quiet --keyring "${work}/keyring.gpg" "${out_dir}/dists/${suite}/InRelease" 2>/dev/null \
    || die "InRelease does not verify with ${public_key}"
gpgv --quiet --keyring "${work}/keyring.gpg" "${release}.gpg" "${release}" 2>/dev/null \
    || die "Release.gpg does not verify with ${public_key}"

log_ok "${#debs[@]} package(s) published in ${out_dir} (suite ${suite}, signed by ${signer})"
