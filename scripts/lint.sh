#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AURION OS — static checks. Run locally before pushing; CI runs the same.
#
#   1. Bash syntax (bash -n) and ShellCheck on every shell script
#   2. yamllint on every YAML file
#   3. JSON validity on every JSON file
#   4. aurion.conf format
#
# Exit codes: 0 = clean, 1 = at least one check failed.

set -Eeuo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

cd "${AURION_ROOT}"
status=0

# Tracked + untracked-but-not-ignored files, so new files are linted too.
list_files() {
    local f
    while IFS= read -r -d '' f; do
        [[ -f "${f}" ]] && printf '%s\n' "${f}"
    done < <(git ls-files -z --cached --others --exclude-standard -- "$@")
}

mapfile -t shell_files < <(
    {
        list_files '*.sh'
        # Extension-less executables with a bash shebang.
        list_files | while read -r f; do
            [[ "${f}" == *.* ]] && continue
            head -n1 "${f}" 2>/dev/null | grep -qE '^#!.*\bbash\b' && echo "${f}"
        done
    } | sort -u
)
mapfile -t yaml_files < <(list_files '*.yml' '*.yaml' '.yamllint')
mapfile -t json_files < <(list_files '*.json')

# --- Shell -------------------------------------------------------------------
log_info "Shell scripts: ${#shell_files[@]}"
for f in "${shell_files[@]}"; do
    bash -n "${f}" || { log_error "bash -n: ${f}"; status=1; }
done
if [[ ${#shell_files[@]} -gt 0 ]]; then
    if have_command shellcheck; then
        if shellcheck --external-sources "${shell_files[@]}"; then
            log_ok "shellcheck"
        else
            status=1
        fi
    else
        log_error "shellcheck not installed (run scripts/check-deps.sh --profile lint)."
        status=1
    fi
fi

# --- YAML --------------------------------------------------------------------
log_info "YAML files: ${#yaml_files[@]}"
if [[ ${#yaml_files[@]} -gt 0 ]]; then
    if have_command yamllint; then
        if yamllint --strict "${yaml_files[@]}"; then
            log_ok "yamllint"
        else
            status=1
        fi
    else
        log_error "yamllint not installed (run scripts/check-deps.sh --profile lint)."
        status=1
    fi
fi

# --- JSON --------------------------------------------------------------------
log_info "JSON files: ${#json_files[@]}"
for f in "${json_files[@]}"; do
    python3 -m json.tool "${f}" >/dev/null || { log_error "invalid JSON: ${f}"; status=1; }
done
[[ ${#json_files[@]} -eq 0 ]] || log_ok "JSON"

# --- Project configuration ---------------------------------------------------
if (aurion_load_config) >/dev/null; then
    log_ok "aurion.conf"
else
    status=1
fi

echo
if [[ ${status} -eq 0 ]]; then
    log_ok "All static checks passed."
else
    log_error "Static checks failed."
fi
exit "${status}"
