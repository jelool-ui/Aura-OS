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
  --no-passphrase   No passphrase (throwaway test keys only). Otherwise the
                    passphrase is asked in the terminal (twice).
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
# Remove the half-created GnuPG home if anything fails before the export,
# so that the script can simply be run again.
done_ok=0
cleanup() { [[ ${done_ok} -eq 1 ]] || rm -rf "${home}"; }
trap cleanup EXIT

mkdir -p "$(dirname "${home}")"
mkdir -m 0700 "${home}"
export GNUPGHOME="${home}"

# The passphrase is read in the terminal and handed to GnuPG on a file
# descriptor (loopback mode), never on the command line: no graphical
# pinentry is needed, which also makes the script work in Termux (Android)
# or over SSH.
pass=""
if [[ ${passphrase} -eq 1 ]]; then
    [[ -t 0 ]] || { echo "the passphrase is read from a terminal (or use --no-passphrase for a test key)" >&2; exit 2; }
    while :; do
        read -rsp "Passphrase for the archive key: " pass; echo
        read -rsp "Same passphrase again: " pass2; echo
        if [[ -z "${pass}" ]]; then
            echo "empty passphrase: type one (or use --no-passphrase for a test key)" >&2
        elif [[ "${pass}" != "${pass2}" ]]; then
            echo "the two passphrases differ, try again" >&2
        else
            break
        fi
    done
    unset pass2
fi

gpg_cmd=(gpg --batch --quiet --pinentry-mode loopback --passphrase-fd 3)
gpgp() { "${gpg_cmd[@]}" "$@" 3< <(printf '%s\n' "${pass}"); }

gpgp --quick-generate-key "${uid}" ed25519 cert 10y
fpr="$(gpg --batch --with-colons --list-secret-keys | awk -F: '$1 == "fpr" {print $10; exit}')"
gpgp --quick-add-key "${fpr}" ed25519 sign "${expire}"
sub="$(gpg --batch --with-colons --list-secret-keys "${fpr}" \
    | awk -F: '$1 == "ssb" {s = 1; next} s && $1 == "fpr" {print $10; exit}')"
[[ -n "${sub}" ]] || { echo "signing subkey not created" >&2; exit 1; }

gpg --batch --armor --export "${fpr}" >"${home}/aurion-archive-keyring.asc"
(
    umask 077
    # "!" exports exactly this subkey; the primary secret key is left out
    # (GnuPG writes a stub in its place).
    gpgp --armor --export-secret-subkeys "${sub}!" >"${home}/aurion-signing-subkey.asc"
)
unset pass
done_ok=1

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
