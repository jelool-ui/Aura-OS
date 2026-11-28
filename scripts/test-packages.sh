#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AURION OS — installation lifecycle tests of the built packages.
#
# DESTRUCTIVE: installs, upgrades, removes and purges packages on the running
# system. Run it only as root in a disposable Ubuntu 26.04 environment (CI
# container, chroot, VM), after scripts/build-packages.sh. It refuses to run
# without --yes.
#
# Scenarios:
#   1. aurion-base-files: install, reinstall base-files, reinstall itself,
#      remove (Ubuntu files restored byte for byte), install + purge;
#      python-apt (add-apt-repository, PPAs) must keep working
#   2. aurion-branding + aurion-plasma-theme: default boot splash, icon,
#      wallpaper, colour schemes; alternative handed back on removal
#   3. aurion-settings + aurion-look-and-feel + aurion-sddm-theme: session,
#      visual defaults, global themes, login screen; install and purge
#   4. aurion-desktop: dependency resolution (apt simulation, or a real
#      installation with --full), without any Kubuntu branding package
#   5. aurion-calamares-settings: Calamares configuration, modules present
#      in Calamares, branding, launcher, casper script; install and purge
#   6. aurion-mozilla-apt-source: Mozilla source and key, APT selects
#      Mozilla's Firefox and never Ubuntu's snap wrapper (network needed);
#      purge disables the source
#   7. aurion-welcome-pages: plasma-welcome intro and pages; purge
#   (aurion-archive-keyring and aurion-apt-source: scripts/test-repo.sh)
#
# Exit codes: 0 = all scenarios passed, 1 = a check failed, 2 = usage error.

# The predicates below are called indirectly through check().
# shellcheck disable=SC2317,SC2329

set -Eeuo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

DEBS="${AURION_ROOT}/out/debs"
DIVERTED=(/usr/lib/os-release /etc/lsb-release /etc/issue /etc/issue.net)
BRANDING_RE='^(kubuntu-settings-desktop|kubuntu-wallpapers|plymouth-theme-kubuntu-[a-z]+|fonts-ubuntu)$'
confirmed=0
full=0
failures=0

usage() {
    cat <<EOF
Usage: $(basename "$0") --yes [--full]

Run the package lifecycle tests. DESTRUCTIVE: modifies the installed system.

  --yes    Confirm that this is a disposable test system.
  --full   Really install aurion-desktop (large download) instead of an
           apt simulation.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --yes) confirmed=1; shift ;;
        --full) full=1; shift ;;
        -h | --help) usage; exit 0 ;;
        *) log_error "Unknown option: $1"; usage >&2; exit 2 ;;
    esac
done

[[ ${confirmed} -eq 1 ]] || { usage >&2; die "Refusing to modify this system without --yes."; }
[[ ${EUID} -eq 0 ]] || die "Must run as root (in a disposable environment)."

aurion_load_config
export DEBIAN_FRONTEND=noninteractive

deb() {
    local matches=("${DEBS}/$1"_*_all.deb)
    [[ -f "${matches[0]}" ]] || die "Missing ${DEBS}/$1_*_all.deb: run scripts/build-packages.sh first."
    printf '%s\n' "${matches[0]}"
}

apt_quiet() {
    local log
    log="$(mktemp)"
    if ! apt-get "$@" >"${log}" 2>&1; then
        cat "${log}" >&2
        rm -f "${log}"
        return 1
    fi
    rm -f "${log}"
}

check() {
    local description="$1"
    shift
    if "$@"; then
        log_ok "${description}"
    else
        log_error "${description}"
        failures=$((failures + 1))
    fi
}

# ${Status} is a dpkg-query format field, not a shell expansion.
# shellcheck disable=SC2016
installed() { [[ "$(dpkg-query -W -f='${Status}' "$1" 2>/dev/null)" == "install ok installed" ]]; }
sddm_assets_exist() {
    local key
    for key in background logo; do
        test -s "$(sed -n "s/^${key}=//p" /usr/share/sddm/themes/aurion/theme.conf)" || return 1
    done
}
# Every module of /etc/calamares/settings.conf (instances by their module
# name) exists in the installed Calamares.
# The firefox candidate is pinned at 1000 and comes from packages.mozilla.org.
firefox_from_mozilla() {
    local policy candidate
    policy="$(apt-cache policy firefox)"
    candidate="$(sed -n 's/^  Candidate: //p' <<<"${policy}")"
    [[ -n "${candidate}" && "${candidate}" != "(none)" && "${candidate}" != *snap* ]] \
        && grep -A1 -F " ${candidate} 1000" <<<"${policy}" | grep -q 'packages.mozilla.org'
}

calamares_modules_exist() {
    local module dir=/usr/lib/x86_64-linux-gnu/calamares/modules
    while read -r module; do
        module="${module%%@*}"
        test -e "${dir}/${module}/module.desc" || { echo "missing Calamares module: ${module}" >&2; return 1; }
    done < <(sed -n -E 's/^  - ([a-z]+(@[a-z_-]+)?)$/\1/p' /etc/calamares/settings.conf)
}
os_field() { sed -n -E "s/^$1=\"?([^\"]*)\"?$/\\1/p" /etc/os-release; }
diversions() { dpkg-divert --list "$1" | wc -l; }
first_line_is() { [[ "$(head -n1 "$1" 2>/dev/null)" == "$2"* ]]; }
no_leftovers() {
    local f
    for f in "${DIVERTED[@]}"; do
        [[ ! -e "${f}.ubuntu" && ! -e "${f}.aurion-new" ]] || return 1
    done
}
same_as_snapshot() {
    local f
    for f in "${DIVERTED[@]}"; do
        cmp -s "${f}" "${snapshot}/$(basename "${f}")" || return 1
    done
}

assert_aurion() {
    check "os-release ID=${AURION_ID}" test "$(os_field ID)" = "${AURION_ID}"
    check "os-release NAME=${AURION_NAME}" test "$(os_field NAME)" = "${AURION_NAME}"
    check "os-release keeps VERSION_CODENAME=${AURION_BASE_CODENAME}" \
        test "$(os_field VERSION_CODENAME)" = "${AURION_BASE_CODENAME}"
    check "os-release keeps UBUNTU_CODENAME=${AURION_BASE_CODENAME}" \
        test "$(os_field UBUNTU_CODENAME)" = "${AURION_BASE_CODENAME}"
    if command -v lsb_release >/dev/null; then
        check "lsb_release -cs prints ${AURION_BASE_CODENAME}" test "$(lsb_release -cs)" = "${AURION_BASE_CODENAME}"
    fi
    check "/etc/issue shows ${AURION_NAME}" first_line_is /etc/issue "${AURION_NAME} "
    check "/etc/issue.net shows ${AURION_NAME}" first_line_is /etc/issue.net "${AURION_NAME} "
    check "/etc/lsb-release is AURION's" grep -qx "DISTRIB_DESCRIPTION=\"${AURION_NAME} ${AURION_VERSION}\"" /etc/lsb-release
    check "4 diversions owned by aurion-base-files" test "$(diversions aurion-base-files)" -eq 4
    check "Ubuntu's os-release kept as .ubuntu" grep -qx 'ID=ubuntu' /usr/lib/os-release.ubuntu
    check "Ubuntu's issue kept as .ubuntu" first_line_is /etc/issue.ubuntu "Ubuntu "
    check "python-apt resolves the Ubuntu templates for ${AURION_ID} (add-apt-repository, PPAs)" \
        python3 -c 'from aptsources.distro import get_distro
from aptsources.sourceslist import SourcesList
d = get_distro()
d.get_sources(SourcesList())
assert d.codename == "'"${AURION_BASE_CODENAME}"'" and d.source_template.components'
}

assert_ubuntu_restored() {
    check "os-release ID=ubuntu again" test "$(os_field ID)" = "ubuntu"
    check "identification files identical to the original Ubuntu files" same_as_snapshot
    check "no diversion left" test "$(diversions aurion-base-files)" -eq 0
    check "no .ubuntu/.aurion-new file left" no_leftovers
}

[[ "$(os_field ID)" == "ubuntu" ]] || die "This system is not a plain Ubuntu (os-release ID=$(os_field ID))."
apt_quiet update
# Bring base-files to its candidate version first, so that "reinstall
# base-files" below does not change Ubuntu's files and the comparison holds.
apt_quiet install -y --no-install-recommends base-files lsb-release python3-apt

# Ubuntu's files, to compare with after removal.
snapshot="$(mktemp -d)"
trap 'rm -rf "${snapshot}"' EXIT
for f in "${DIVERTED[@]}"; do
    [[ -f "${f}" ]] || die "${f} is missing: this system's base-files is damaged."
    cp -a "${f}" "${snapshot}/"
done

log_info "Scenario 1 — aurion-base-files"
apt_quiet install -y "$(deb aurion-base-files)"
assert_aurion

log_info "  reinstall base-files (a base-files update must not undo AURION)"
apt_quiet install -y --reinstall base-files
assert_aurion

log_info "  reinstall aurion-base-files (upgrade path)"
apt_quiet install -y --reinstall "$(deb aurion-base-files)"
assert_aurion

log_info "  remove"
apt_quiet remove -y aurion-base-files
assert_ubuntu_restored

log_info "  install again, then purge"
apt_quiet install -y "$(deb aurion-base-files)"
apt_quiet purge -y aurion-base-files
assert_ubuntu_restored
check "aurion-base-files fully purged" test -z "$(dpkg-query -W -f='${Status}' aurion-base-files 2>/dev/null)"

log_info "Scenario 2 — aurion-branding and aurion-plasma-theme"
plymouth_theme=/usr/share/plymouth/themes/aurion/aurion.plymouth
apt_quiet install -y --no-install-recommends "$(deb aurion-branding)" "$(deb aurion-plasma-theme)"
check "AURION boot splash is the default Plymouth theme" \
    test "$(update-alternatives --query default.plymouth | sed -n 's/^Value: //p')" = "${plymouth_theme}"
check "boot splash images present (watermark + 60 spinner frames)" \
    test -s /usr/share/plymouth/themes/aurion/watermark.png -a "$(find /usr/share/plymouth/themes/aurion -name 'throbber-*.png' | wc -l)" -eq 60
check "password dialog images resolve (encrypted disks)" \
    test -e /usr/share/plymouth/themes/aurion/entry.png -a -e /usr/share/plymouth/themes/aurion/lock.png
check "aurion-logo icon (os-release LOGO) installed" test -s /usr/share/icons/hicolor/scalable/apps/aurion-logo.svg
check "wallpaper package has light and dark images" \
    test -s /usr/share/wallpapers/Aurion/contents/images/3840x2160.png -a -s /usr/share/wallpapers/Aurion/contents/images_dark/3840x2160.png
check "wallpaper metadata is valid JSON" python3 -c 'import json, sys; json.load(open(sys.argv[1]))' /usr/share/wallpapers/Aurion/metadata.json
check "colour schemes installed" test -s /usr/share/color-schemes/AurionDark.colors -a -s /usr/share/color-schemes/AurionLight.colors
apt_quiet purge -y aurion-branding aurion-plasma-theme
check "boot splash alternative handed back on removal" \
    sh -c "! update-alternatives --query default.plymouth 2>/dev/null | grep -q '${plymouth_theme}'"
check "branding files removed" test ! -e /usr/share/wallpapers/Aurion -a ! -e /usr/share/color-schemes/AurionDark.colors

log_info "Scenario 3 — aurion-settings, aurion-look-and-feel, aurion-sddm-theme"
settings_debs=("$(deb aurion-settings)" "$(deb aurion-branding)" "$(deb aurion-plasma-theme)"
               "$(deb aurion-look-and-feel)" "$(deb aurion-sddm-theme)")
apt_quiet install -y --no-install-recommends "${settings_debs[@]}"
check "SDDM greeter on Wayland" grep -qx 'DisplayServer=wayland' /etc/sddm.conf.d/10-aurion-wayland.conf
check "kwin_wayland available for the greeter" test -x /usr/bin/kwin_wayland
check "About-this-System name" grep -qx "Name=${AURION_NAME}" /etc/xdg/kcm-about-distrorc
check "About-this-System logo exists" test -s "$(sed -n 's/^LogoPath=//p' /etc/xdg/kcm-about-distrorc)"
check "ksshaskpass environment is valid shell" sh -n /etc/xdg/plasma-workspace/env/aurion-ksshaskpass.sh
check "kdeglobals selects AURION Dark" grep -qx 'ColorScheme=AurionDark' /etc/xdg/kdeglobals
check "kdeglobals colour scheme is installed" test -s /usr/share/color-schemes/AurionDark.colors
check "default UI font (Inter) installed" test -n "$(find /usr/share/fonts -iname 'Inter*' -print -quit)"
check "default monospace font (JetBrains Mono) installed" test -n "$(find /usr/share/fonts -iname 'JetBrainsMono*' -print -quit)"
lnf=/usr/share/plasma/look-and-feel
check "kdeglobals selects the AURION global theme" grep -qx 'LookAndFeelPackage=org.aurion.desktop' /etc/xdg/kdeglobals
for id in org.aurion.desktop org.aurion.light.desktop; do
    check "global theme ${id}: metadata, defaults, layout, preview" \
        test -s "${lnf}/${id}/metadata.json" -a -s "${lnf}/${id}/contents/defaults" \
        -a -s "${lnf}/${id}/contents/layouts/org.kde.plasma.desktop-layout.js" -a -s "${lnf}/${id}/contents/previews/preview.png"
done
check "session splash and its logo installed" \
    test -s "${lnf}/org.aurion.desktop/contents/splash/Splash.qml" -a -s "${lnf}/org.aurion.desktop/contents/splash/images/aurion-logo-on-dark.svg"
check "Plasma themes aurion and aurion-light (with colours)" \
    test -s /usr/share/plasma/desktoptheme/aurion/colors -a -s /usr/share/plasma/desktoptheme/aurion-light/colors
check "plasmarc selects the aurion Plasma theme" grep -qx 'name=aurion' /etc/xdg/plasmarc
check "rounded window corners enabled" grep -qx 'RoundedCorners=true' /etc/xdg/breezerc
check "SDDM uses the aurion theme" grep -qx 'Current=aurion' /etc/sddm.conf.d/20-aurion.conf
check "aurion SDDM theme and the Breeze greeter it loads are installed" \
    test -s /usr/share/sddm/themes/aurion/Main.qml -a -s /usr/share/sddm/themes/breeze/Main.qml
check "SDDM background and logo files exist" sddm_assets_exist
apt_quiet purge -y aurion-settings aurion-branding aurion-plasma-theme aurion-look-and-feel aurion-sddm-theme
check "settings removed by purge" \
    test ! -e /etc/sddm.conf.d/10-aurion-wayland.conf -a ! -e /etc/xdg/kcm-about-distrorc -a ! -e /etc/xdg/kdeglobals \
    -a ! -e /etc/xdg/breezerc -a ! -e /etc/xdg/plasmarc
check "global themes and SDDM theme removed" test ! -e "${lnf}/org.aurion.desktop" -a ! -e /usr/share/sddm/themes/aurion

log_info "Scenario 4 — aurion-desktop"
desktop_debs=("$(deb aurion-desktop)" "$(deb aurion-base-files)" "${settings_debs[@]}")
plan="$(mktemp)"
if apt-get install -s -y "${desktop_debs[@]}" >"${plan}" 2>&1; then
    log_ok "aurion-desktop dependencies resolve on ${AURION_BASE_ID} ${AURION_BASE_VERSION} ($(grep -c '^Inst ' "${plan}") packages)"
else
    tail -n 20 "${plan}" >&2
    log_error "aurion-desktop dependencies do not resolve"
    failures=$((failures + 1))
fi
branding="$(awk '/^Inst / {print $2}' "${plan}" | grep -E "${BRANDING_RE}" || true)"
check "no Kubuntu branding package pulled in${branding:+ (found: ${branding//$'\n'/ })}" test -z "${branding}"
rm -f "${plan}"

if [[ ${full} -eq 1 ]]; then
    log_info "  full installation"
    apt_quiet install -y "${desktop_debs[@]}"
    assert_aurion
    check "plasma-desktop installed" installed plasma-desktop
    check "no Kubuntu branding installed" sh -c "! dpkg-query -W -f='\${Package} \${Status}\n' 2>/dev/null | awk '/ installed\$/ {print \$1}' | grep -Eq '${BRANDING_RE}'"
fi

log_info "Scenario 5 — aurion-calamares-settings"
apt_quiet install -y --no-install-recommends "$(deb aurion-calamares-settings)"
cal=/etc/calamares
check "Calamares settings and modules installed" \
    test -s "${cal}/settings.conf" -a -s "${cal}/modules/partition.conf" -a -s "${cal}/modules/bootloader_packages_context.conf"
check "settings select the aurion branding" grep -qx 'branding: aurion' "${cal}/settings.conf"
check "every module listed in the sequence is provided by Calamares" calamares_modules_exist
check "branding: description, slideshow, images, French translation" \
    test -s "${cal}/branding/aurion/branding.desc" -a -s "${cal}/branding/aurion/show.qml" \
    -a -s "${cal}/branding/aurion/logo.png" -a -s "${cal}/branding/aurion/welcome.png" \
    -a -s "${cal}/branding/aurion/lang/calamares-aurion_fr.qm"
check "branding names the product" grep -q "productName: *\"${AURION_NAME}\"" "${cal}/branding/aurion/branding.desc"
check "launcher, log helper and menu entry installed" \
    test -x /usr/bin/aurion-installer -a -x /usr/libexec/aurion-installer-logs -a -s /usr/share/applications/aurion-installer.desktop
check "launcher scripts are valid shell" sh -n /usr/bin/aurion-installer
check "casper script for the live desktop launcher installed" \
    test -x /usr/share/initramfs-tools/scripts/casper-bottom/38aurion_installer
apt_quiet purge -y aurion-calamares-settings
check "installer configuration removed by purge" \
    test ! -e "${cal}/settings.conf" -a ! -e "${cal}/branding/aurion" -a ! -e /usr/bin/aurion-installer

log_info "Scenario 6 — aurion-mozilla-apt-source"
apt_quiet install -y --no-install-recommends "$(deb aurion-mozilla-apt-source)"
check "Mozilla source restricted to Mozilla's key" \
    grep -qx 'Signed-By: /usr/share/keyrings/packages.mozilla.org.asc' /etc/apt/sources.list.d/mozilla.sources
check "Mozilla key is the documented one" sh -c "gpg --batch --with-colons --show-keys \
    /usr/share/keyrings/packages.mozilla.org.asc 2>/dev/null | grep -qx 'fpr:::::::::35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3:'"
apt_quiet update
check "Firefox candidate comes from Mozilla (priority 1000)" firefox_from_mozilla
check "Ubuntu's snap wrapper is never selected" sh -c "! apt-cache policy firefox | grep -q 'Candidate: 1:.*snap'"
apt_quiet purge -y aurion-mozilla-apt-source
check "Mozilla source, key and preferences removed by purge" test ! -e /etc/apt/sources.list.d/mozilla.sources \
    -a ! -e /etc/apt/preferences.d/mozilla.pref -a ! -e /usr/share/keyrings/packages.mozilla.org.asc
apt_quiet update

log_info "Scenario 7 — aurion-welcome-pages"
apt_quiet install -y --no-install-recommends "$(deb aurion-branding)" "$(deb aurion-plasma-theme)" \
    "$(deb aurion-look-and-feel)" "$(deb aurion-welcome-pages)"
welcome=/usr/share/plasma/plasma-welcome
check "intro customisation names the product (English and French)" \
    sh -c "grep -q '^Name=.*${AURION_NAME}' ${welcome}/intro-customization.desktop && grep -q '^Name\[fr\]=' ${welcome}/intro-customization.desktop"
check "intro icon is the AURION logo" grep -qx 'Icon=aurion-logo' "${welcome}/intro-customization.desktop"
check "extra pages installed" test -s "${welcome}/extra-pages/01-AurionAppearance.qml" \
    -a -s "${welcome}/extra-pages/02-AurionUpdates.qml"
check "theme previews used by the Appearance page exist" \
    test -s /usr/share/plasma/look-and-feel/org.aurion.desktop/contents/previews/preview.png \
    -a -s /usr/share/plasma/look-and-feel/org.aurion.light.desktop/contents/previews/preview.png
check "plasma-apply-lookandfeel available" test -x /usr/bin/plasma-apply-lookandfeel
apt_quiet purge -y aurion-welcome-pages
check "welcome pages removed by purge" test ! -e "${welcome}/intro-customization.desktop" \
    -a ! -e "${welcome}/extra-pages/01-AurionAppearance.qml"
apt_quiet purge -y aurion-look-and-feel aurion-plasma-theme aurion-branding

echo
if [[ ${failures} -eq 0 ]]; then
    log_ok "All package lifecycle checks passed."
    exit 0
fi
log_error "${failures} check(s) failed."
exit 1
