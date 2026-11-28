#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AURION OS — create the OpenPGP key of the APT archive. Run by the project
# maintainer on their own computer, never in CI (decision D11).
#
# Creates, in a dedicated GnuPG home (default ~/aurion-archive-key):
#   - a primary key, certification only (Ed25519, 10 years), which stays
#     offline: back up this directory, then keep it off the computer;
#   - a signing subkey (Ed25519, 3 years by default), used by CI;
# and exports:
#   - aurion-archive-keyring.asc: public key, to commit as
#     system/aurion-archive-keyring/keys/aurion-archive-keyring.asc;
#   - aurion-signing-subkey.asc: the secret signing subkey only (mode 0600),
#     the content of the GitHub secret AURION_SIGNING_KEY. Never commit it.
# GnuPG also writes a revocation certificate in openpgp-revocs.d/.
#
# Exit codes: 0 = key created, 1 = failure, 2 = usage error.

set -Eeuo pipefail

home="${HOME}/aurion-archive-key"
uid="AURION OS Archive Signing Key <noreply@users.noreply.github.com>"
expire="3y"
passphrase=1

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Create the AURION OS archive key (offline primary key + signing subkey).

Options:
  --home DIR        GnuPG home to create (default: ${home}); must not exist.
  --uid "NAME <MAIL>"  User ID (default: ${uid}).
  --expire TIME     Signing subkey validity (default: ${expire}).
  --no-passphrase   No passphrase (throwaway test keys only).
  -h, --help        Show this help and exit.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --home) home="${2:?--home needs a directory}"; shift 2 ;;
        --uid) uid="${2:?--uid needs a value}"; shift 2 ;;
        --expire) expire="${2:?--expire needs a value}"; shift 2 ;;
        --no-passphrase) passphrase=0; shift ;;
        -h | --help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
done

command -v gpg >/dev/null || { echo "gpg not found (apt install gpg)" >&2; exit 1; }
if [[ -e "${home}" ]]; then
    echo "${home} already exists: choose another --home (an existing key is never overwritten)" >&2
    exit 2
fi
mkdir -p "$(dirname "${home}")"
mkdir -m 0700 "${home}"
export GNUPGHOME="${home}"

gpg_cmd=(gpg --batch --quiet)
if [[ ${passphrase} -eq 0 ]]; then
    gpg_cmd+=(--pinentry-mode loopback --passphrase "")
fi

# Interactive passphrase prompt (pinentry) unless --no-passphrase.
"${gpg_cmd[@]}" --quick-generate-key "${uid}" ed25519 cert 10y
fpr="$(gpg --batch --with-colons --list-secret-keys | awk -F: '$1 == "fpr" {print $10; exit}')"
"${gpg_cmd[@]}" --quick-add-key "${fpr}" ed25519 sign "${expire}"
sub="$(gpg --batch --with-colons --list-secret-keys "${fpr}" \
    | awk -F: '$1 == "ssb" {s = 1; next} s && $1 == "fpr" {print $10; exit}')"
[[ -n "${sub}" ]] || { echo "signing subkey not created" >&2; exit 1; }

gpg --batch --armor --export "${fpr}" >"${home}/aurion-archive-keyring.asc"
(
    umask 077
    # "!" exports exactly this subkey; the primary secret key is left out
    # (GnuPG writes a stub in its place).
    "${gpg_cmd[@]}" --armor --export-secret-subkeys "${sub}!" >"${home}/aurion-signing-subkey.asc"
)

cat <<EOF

Key created in ${home}
  primary key (certification, offline): ${fpr}
  signing subkey (CI):                  ${sub}

Next steps:
  1. Back up ${home} (offline media), then remove it from this computer
     once the steps below are done; it holds the primary secret key and
     its revocation certificate (openpgp-revocs.d/).
  2. GitHub > repository Settings > Secrets and variables > Actions:
       AURION_SIGNING_KEY         = content of ${home}/aurion-signing-subkey.asc
       AURION_SIGNING_PASSPHRASE  = the passphrase (if you set one)
  3. Commit the public key:
       cp ${home}/aurion-archive-keyring.asc system/aurion-archive-keyring/keys/
EOF
