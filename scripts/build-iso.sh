#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
#
# AURION OS — build the live ISO (amd64, BIOS + UEFI + Secure Boot).
#
# Requirements: Ubuntu 26.04 build host (debootstrap must know "resolute"),
# root, the "iso" dependency profile, and the packages built in out/debs/
# (scripts/build-packages.sh). Everything is created under build/iso/ and the
# result goes to out/.
#
# Steps
#   1. local APT repository from out/debs (apt-ftparchive)
#   2. debootstrap resolute, then installer/iso/packages.list in a chroot
#      (services are not started: policy-rc.d); grub-efi-amd64 kept on the
#      ISO in /pool for offline UEFI installations
#   3. live configuration: casper.conf, empty machine-id, apt cleanup,
#      initramfs regenerated with casper
#   4. casper/filesystem.squashfs (+ .size, .manifest), kernel and initrd
#   5. boot: BIOS = GRUB El Torito image (grub-mkimage) + modules;
#      UEFI = Microsoft-signed shim + Canonical-signed GRUB for CD (gcdx64),
#      unmodified, on the ISO and in an appended EFI system partition
#   6. md5sum.txt (checked by casper-md5check at boot), hybrid ISO with
#      xorriso (MBR + GPT), SHA-256 checksum
#
# Exit codes: 0 = ISO built, 1 = failure, 2 = usage error.

set -Eeuo pipefail

# shellcheck source=scripts/lib/common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib/common.sh"

MIRROR="${AURION_MIRROR:-http://archive.ubuntu.com/ubuntu}"
# Optional CA bundle for APT's HTTPS sources during the build only (networks
# that intercept HTTPS with their own CA); removed before the image is made.
BUILD_CA_BUNDLE="${AURION_BUILD_CA_BUNDLE:-}"
BUILD_CA_PATH=/etc/apt/aurion-build-ca.pem
BUILD_CA_CONF=/etc/apt/apt.conf.d/99aurion-build-ca
CONFIG_DIR="${AURION_ROOT}/installer/iso"
DEBS_DIR="${AURION_ROOT}/out/debs"
OUT_DIR="${AURION_ROOT}/out"
WORK="${AURION_ROOT}/build/iso"
CHROOT="${WORK}/chroot"
IMAGE="${WORK}/image"
REPO="${WORK}/repo"
MARKER="${WORK}/.aurion-iso-workdir"
SHIM_DIR=/usr/lib/shim
GRUB_EFI_SIGNED=/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed
GRUB_BIOS_DIR=/usr/lib/grub/i386-pc
keep=0

usage() {
    cat <<EOF
Usage: $(basename "$0") [--keep] [-h|--help]

Build the AURION OS live ISO into ${OUT_DIR#"${AURION_ROOT}/"}/ (root, Ubuntu 26.04 host).

  --keep     Keep build/iso/ (chroot and image tree) after a successful build.

Environment: AURION_MIRROR (default ${MIRROR});
AURION_BUILD_CA_BUNDLE: CA bundle for APT's HTTPS sources during the build
(proxy that intercepts HTTPS), never left in the image;
AURION_RELEASE=1: release build (archive keyring required, ISO < 2 GiB).
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --keep) keep=1; shift ;;
        -h | --help) usage; exit 0 ;;
        *) log_error "Unknown option: $1"; usage >&2; exit 2 ;;
    esac
done

aurion_load_config

# --- Checks -------------------------------------------------------------------
[[ ${EUID} -eq 0 ]] || die "Must run as root (debootstrap, chroot, mounts)."
for tool in debootstrap mksquashfs xorriso grub-mkimage mkfs.vfat mmd mcopy apt-ftparchive; do
    command -v "${tool}" >/dev/null 2>&1 || die "${tool} not found: run scripts/check-deps.sh --profile iso --install"
done
for file in "${SHIM_DIR}/shimx64.efi.signed.latest" "${SHIM_DIR}/mmx64.efi" "${GRUB_EFI_SIGNED}" \
    "${GRUB_BIOS_DIR}/boot_hybrid.img"; do
    [[ -f "${file}" ]] || die "${file} not found (packages shim-signed, grub-efi-amd64-signed, grub-pc-bin)."
done
[[ -f /usr/share/debootstrap/scripts/${AURION_BASE_CODENAME} ]] \
    || die "debootstrap does not know '${AURION_BASE_CODENAME}': build on Ubuntu ${AURION_BASE_VERSION}."
compgen -G "${DEBS_DIR}/aurion-desktop_*_all.deb" >/dev/null \
    || die "No aurion-* packages in ${DEBS_DIR}: run scripts/build-packages.sh first."

# --- Mounts and cleanup -------------------------------------------------------
mounted=()
mount_in_chroot() { # <type|--bind> <source> <target-in-chroot>
    mkdir -p "${CHROOT}$3"
    if [[ "$1" == "--bind" ]]; then
        mount --bind "$2" "${CHROOT}$3"
    else
        mount -t "$1" "$2" "${CHROOT}$3"
    fi
    mounted+=("${CHROOT}$3")
}
unmount_all() {
    local i
    for ((i = ${#mounted[@]} - 1; i >= 0; i--)); do
        [[ -n "${mounted[i]}" ]] || continue
        umount -l "${mounted[i]}" 2>/dev/null || true
    done
    mounted=()
}
cleanup() {
    local code=$?
    unmount_all
    if [[ ${code} -ne 0 ]]; then
        log_error "ISO build failed (work directory kept: ${WORK#"${AURION_ROOT}/"})."
    fi
}
trap cleanup EXIT

in_chroot() {
    chroot "${CHROOT}" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin HOME=/root LANG=C.UTF-8 \
        DEBIAN_FRONTEND=noninteractive "$@"
}

# Remove the previous work directory only if this script created it.
reset_workdir() {
    if [[ -e "${WORK}" ]]; then
        [[ -f "${MARKER}" ]] || die "${WORK} exists but was not created by this script; remove it yourself."
        log_info "Removing previous work directory"
        rm -rf --one-file-system -- "${WORK:?}"
    fi
    mkdir -p "${WORK}" "${IMAGE}" "${REPO}"
    touch "${MARKER}"
}

# --- 1. Local repository --------------------------------------------------------
make_repo() {
    log_info "1/6 Local APT repository from ${DEBS_DIR#"${AURION_ROOT}/"}"
    cp "${DEBS_DIR}"/aurion-*_all.deb "${REPO}/"
    (cd "${REPO}" && apt-ftparchive packages . >Packages)
    log_ok "$(grep -c '^Package:' "${REPO}/Packages") packages indexed"
}

# --- 2. Root filesystem ---------------------------------------------------------
bootstrap() {
    log_info "2/6 debootstrap ${AURION_BASE_CODENAME} (${MIRROR})"
    debootstrap --arch="${AURION_ARCH}" --components=main,restricted,universe,multiverse \
        "${AURION_BASE_CODENAME}" "${CHROOT}" "${MIRROR}" >"${WORK}/debootstrap.log" 2>&1 \
        || { tail -n 20 "${WORK}/debootstrap.log" >&2; die "debootstrap failed"; }

    mount_in_chroot proc proc /proc
    mount_in_chroot sysfs sysfs /sys
    mount_in_chroot --bind /dev /dev
    mount_in_chroot devpts devpts /dev/pts
    mount_in_chroot tmpfs tmpfs /run
    # Outside /tmp on purpose: /tmp is emptied later, and deleting through a
    # bind mount would delete the repository files themselves.
    mount_in_chroot --bind "${REPO}" /aurion-repo
    # Ubuntu 26.04's /etc/resolv.conf is a symlink to systemd-resolved, which
    # does not run in the chroot: use the host's resolver during the build
    # (the symlink is restored by configure()).
    rm -f "${CHROOT}/etc/resolv.conf"
    cp -L /etc/resolv.conf "${CHROOT}/etc/resolv.conf"

    cat >"${CHROOT}/etc/apt/sources.list.d/ubuntu.sources" <<EOF
Types: deb
URIs: ${MIRROR}
Suites: ${AURION_BASE_CODENAME} ${AURION_BASE_CODENAME}-updates ${AURION_BASE_CODENAME}-security
Components: main restricted universe multiverse
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
EOF
    : >"${CHROOT}/etc/apt/sources.list"
    echo "deb [trusted=yes] file:/aurion-repo ./" >"${CHROOT}/etc/apt/sources.list.d/aurion-build.list"
    if [[ -n "${BUILD_CA_BUNDLE}" ]]; then
        [[ -s "${BUILD_CA_BUNDLE}" ]] || die "AURION_BUILD_CA_BUNDLE: ${BUILD_CA_BUNDLE} not found"
        install -m 0644 "${BUILD_CA_BUNDLE}" "${CHROOT}${BUILD_CA_PATH}"
        echo "Acquire::https::CaInfo \"${BUILD_CA_PATH}\";" >"${CHROOT}${BUILD_CA_CONF}"
        log_warn "APT uses ${BUILD_CA_BUNDLE} for HTTPS during the build (removed from the image)"
    fi
    # Do not start services inside the chroot.
    printf '#!/bin/sh\nexit 101\n' >"${CHROOT}/usr/sbin/policy-rc.d"
    chmod +x "${CHROOT}/usr/sbin/policy-rc.d"

    mapfile -t packages < <(sed -e 's/#.*//' -e '/^[[:space:]]*$/d' "${CONFIG_DIR}/packages.list")
    # The AURION archive (key + APT source) when its public key exists;
    # required for a release (AURION_RELEASE=1).
    if compgen -G "${REPO}/aurion-apt-source_*_all.deb" >/dev/null; then
        packages+=(aurion-apt-source)
    elif [[ "${AURION_RELEASE:-0}" == 1 ]]; then
        die "aurion-apt-source not built (no archive key): see scripts/make-signing-key.sh"
    else
        log_warn "aurion-apt-source not built (no archive key yet): the image has no AURION APT source"
    fi
    # Packages that only add APT sources go first, so that the packages of
    # those sources (Firefox from Mozilla) can be installed.
    local sources=() package
    for package in "${packages[@]}"; do
        [[ "${package}" == *-apt-source && "${package}" != aurion-apt-source ]] && sources+=("${package}")
    done
    log_info "Installing ${#packages[@]} packages and their dependencies"
    {
        in_chroot apt-get update
        in_chroot apt-get -y full-upgrade
        if [[ ${#sources[@]} -gt 0 ]]; then
            in_chroot apt-get install -y --no-install-recommends "${sources[@]}"
            in_chroot apt-get update
        fi
        in_chroot apt-get install -y --no-install-recommends "${packages[@]}"
    } >"${WORK}/apt.log" 2>&1 || { tail -n 30 "${WORK}/apt.log" >&2; die "package installation failed"; }
    # Firefox must be Mozilla's build, never Ubuntu's snap wrapper.
    # shellcheck disable=SC2016  # dpkg-query fields
    in_chroot dpkg-query -W -f='${Version}\n' firefox | grep -qv snap \
        || die "firefox is not Mozilla's .deb (check aurion-mozilla-apt-source)"
    # shellcheck disable=SC2016  # dpkg-query fields
    ! in_chroot dpkg-query -W -f='${db:Status-Abbrev}\n' snapd 2>/dev/null | grep -q '^ii' \
        || die "snapd was pulled into the image"
    log_ok "$(in_chroot dpkg-query -W -f='.\n' | wc -l) packages installed"
}

# The installer works offline. The live system carries grub-pc (BIOS) and
# the UEFI binaries with the signed shim and GRUB; a UEFI installation
# replaces grub-pc with grub-efi-amd64, which conflicts with it and so is
# kept on the ISO (/pool) instead, at exactly the version of the installed
# grub-efi-amd64-bin it depends on (both come from Ubuntu's grub2-unsigned
# source, whose version differs from grub-pc's)
# (aurion-calamares-settings: bootloader_packages_context.conf).
fetch_pool() {
    local version pool deb
    # shellcheck disable=SC2016  # ${Version} is a dpkg-query field
    version="$(in_chroot dpkg-query -W -f='${Version}' grub-efi-amd64-bin)"
    pool="${IMAGE}/pool/main/g/grub2"
    mkdir -p "${pool}" "${CHROOT}/var/tmp/aurion-pool"
    in_chroot sh -c "cd /var/tmp/aurion-pool && apt-get download -q 'grub-efi-amd64=${version}'" \
        >>"${WORK}/apt.log" 2>&1 || { tail -n 10 "${WORK}/apt.log" >&2; die "grub-efi-amd64 download failed"; }
    mv "${CHROOT}"/var/tmp/aurion-pool/grub-efi-amd64_*_amd64.deb "${pool}/"
    rmdir "${CHROOT}/var/tmp/aurion-pool"
    deb="$(find "${pool}" -name 'grub-efi-amd64_*_amd64.deb')"
    [[ "$(dpkg-deb -f "${deb}" Version)" == "${version}" ]] \
        || die "grub-efi-amd64 on the ISO does not match grub-efi-amd64-bin ${version}"
    log_ok "pool: $(basename "${deb}")"
}

# --- 3. Live configuration ------------------------------------------------------
configure() {
    log_info "3/6 Live configuration"
    install -m 0644 "${CONFIG_DIR}/casper.conf" "${CHROOT}/etc/casper.conf"
    rm -f "${CHROOT}/etc/apt/sources.list.d/aurion-build.list" "${CHROOT}/usr/sbin/policy-rc.d" \
        "${CHROOT}${BUILD_CA_PATH}" "${CHROOT}${BUILD_CA_CONF}"
    [[ ! -e "${CHROOT}${BUILD_CA_PATH}" && ! -e "${CHROOT}${BUILD_CA_CONF}" ]] || die "build CA bundle left in the image"
    umount "${CHROOT}/aurion-repo"
    mounted=("${mounted[@]/"${CHROOT}/aurion-repo"}")
    rmdir "${CHROOT}/aurion-repo"
    in_chroot apt-get clean
    rm -rf "${CHROOT}/var/lib/apt/lists/"* "${CHROOT}/tmp/"* "${CHROOT}/var/tmp/"*
    : >"${CHROOT}/etc/machine-id"
    rm -f "${CHROOT}/var/lib/dbus/machine-id" "${CHROOT}/etc/resolv.conf"
    ln -s ../run/systemd/resolve/stub-resolv.conf "${CHROOT}/etc/resolv.conf"
    # casper's initramfs hook embeds /etc/casper.conf.
    in_chroot update-initramfs -u -k all >"${WORK}/initramfs.log" 2>&1 \
        || { tail -n 20 "${WORK}/initramfs.log" >&2; die "update-initramfs failed"; }
    local initrd
    initrd="$(cd "${CHROOT}" && find boot -maxdepth 1 -name 'initrd.img-*' | sort -V | tail -n1)"
    local listing
    listing="$(in_chroot lsinitramfs -l "/${initrd}")"
    grep -q ' scripts/casper$' <<<"${listing}" \
        || die "the initramfs does not contain casper (live boot would fail)"
    grep -q 'casper.conf$' <<<"${listing}" \
        || die "the initramfs does not contain casper.conf"
    # Plymouth starts in the initramfs: its theme must be complete there (a
    # link out of the theme directory is not followed and the splash falls
    # back to text).
    grep -q ' usr/share/plymouth/themes/aurion/lock.png$' <<<"${listing}" \
        || die "the initramfs does not contain the AURION boot splash"
    if grep -E '^l.* usr/share/plymouth/themes/aurion/' <<<"${listing}" >&2; then
        die "the boot splash theme contains links in the initramfs"
    fi
    log_ok "initramfs with casper, casper.conf and the AURION boot splash"
}

# --- 4. Live filesystem ----------------------------------------------------------
make_live() {
    log_info "4/6 Live filesystem (squashfs)"
    mkdir -p "${IMAGE}/casper" "${IMAGE}/.disk"
    # shellcheck disable=SC2016  # dpkg-query format fields, not shell expansions
    in_chroot dpkg-query -W --showformat='${Package} ${Version}\n' >"${IMAGE}/casper/filesystem.manifest"
    unmount_all
    local kernel initrd
    kernel="$(find "${CHROOT}/boot" -maxdepth 1 -name 'vmlinuz-*' | sort -V | tail -n1)"
    initrd="$(find "${CHROOT}/boot" -maxdepth 1 -name 'initrd.img-*' | sort -V | tail -n1)"
    [[ -n "${kernel}" && -n "${initrd}" ]] || die "kernel or initrd missing in the chroot"
    cp "${kernel}" "${IMAGE}/casper/vmlinuz"
    cp "${initrd}" "${IMAGE}/casper/initrd"
    du -sx --block-size=1 "${CHROOT}" | cut -f1 >"${IMAGE}/casper/filesystem.size"
    # zstd 19 with 1 MiB blocks: the image must stay under GitHub's 2 GiB
    # limit for a release file (make_iso), decompression stays fast.
    mksquashfs "${CHROOT}" "${IMAGE}/casper/filesystem.squashfs" -noappend -comp zstd \
        -Xcompression-level 19 -b 1M -quiet >"${WORK}/squashfs.log" 2>&1 \
        || { tail -n 20 "${WORK}/squashfs.log" >&2; die "mksquashfs failed"; }
    log_ok "filesystem.squashfs: $(du -h "${IMAGE}/casper/filesystem.squashfs" | cut -f1)"

    printf '%s %s "%s" - Release %s (%s)\n' "${AURION_NAME}" "${AURION_VERSION}" \
        "${AURION_CODENAME^}" "${AURION_ARCH}" "$(date -u -d "@${SOURCE_DATE_EPOCH}" +%Y%m%d)" >"${IMAGE}/.disk/info"
    echo "${AURION_HOME_URL}" >"${IMAGE}/.disk/release_notes_url"
}

# --- 5. Boot loaders ---------------------------------------------------------------
make_boot() {
    log_info "5/6 Boot loaders (BIOS, UEFI, Secure Boot)"
    mkdir -p "${IMAGE}/boot/grub/i386-pc" "${IMAGE}/EFI/boot"
    sed -e "s|@AURION_NAME@|${AURION_NAME}|g" -e "s|@AURION_VERSION@|${AURION_VERSION}|g" \
        "${CONFIG_DIR}/grub.cfg.in" >"${IMAGE}/boot/grub/grub.cfg"
    ! grep -q '@AURION_' "${IMAGE}/boot/grub/grub.cfg" || die "unexpanded placeholder in grub.cfg"

    # BIOS: El Torito image with the modules needed to read the ISO and the
    # configuration; the rest of GRUB is loaded from /boot/grub/i386-pc.
    cp "${GRUB_BIOS_DIR}"/*.mod "${GRUB_BIOS_DIR}"/*.lst "${IMAGE}/boot/grub/i386-pc/"
    grub-mkimage -O i386-pc-eltorito -p /boot/grub -o "${IMAGE}/boot/grub/i386-pc/eltorito.img" \
        biosdisk iso9660 part_msdos part_gpt normal configfile search search_fs_file linux echo test

    # UEFI: signed binaries, unmodified (Secure Boot).
    cp "${SHIM_DIR}/shimx64.efi.signed.latest" "${IMAGE}/EFI/boot/bootx64.efi"
    cp "${SHIM_DIR}/mmx64.efi" "${IMAGE}/EFI/boot/mmx64.efi"
    cp "${GRUB_EFI_SIGNED}" "${IMAGE}/EFI/boot/grubx64.efi"

    # EFI system partition image appended to the ISO (USB boot).
    local efi="${WORK}/efi.img"
    mkfs.vfat -C -n AURION_EFI "${efi}" 10240 >/dev/null
    mmd -i "${efi}" ::/EFI ::/EFI/boot
    mcopy -i "${efi}" "${IMAGE}/EFI/boot/bootx64.efi" "${IMAGE}/EFI/boot/mmx64.efi" \
        "${IMAGE}/EFI/boot/grubx64.efi" ::/EFI/boot/
}

# Checksums of the image files, verified by casper-md5check.service at boot.
# eltorito.img is excluded: xorriso writes the boot information table into it.
make_md5sums() {
    (cd "${IMAGE}" && find . -type f ! -name md5sum.txt ! -path ./boot/grub/i386-pc/eltorito.img -print0 \
        | LC_ALL=C sort -z | xargs -0 md5sum) >"${WORK}/md5sum.txt"
    mv "${WORK}/md5sum.txt" "${IMAGE}/md5sum.txt"
    log_ok "md5sum.txt: $(wc -l <"${IMAGE}/md5sum.txt") files"
}

# --- 6. ISO --------------------------------------------------------------------------
make_iso() {
    local iso="${OUT_DIR}/${AURION_ID}-${AURION_VERSION}-${AURION_ARCH}.iso"
    local label="AURION OS ${AURION_VERSION} ${AURION_ARCH}"
    log_info "6/6 Hybrid ISO ${iso#"${AURION_ROOT}/"}"
    mkdir -p "${OUT_DIR}"
    xorriso -as mkisofs -r -V "${label:0:32}" -o "${iso}" -J -joliet-long -l -iso-level 3 \
        --grub2-mbr "${GRUB_BIOS_DIR}/boot_hybrid.img" -partition_offset 16 --mbr-force-bootable \
        -append_partition 2 0xef "${WORK}/efi.img" -appended_part_as_gpt \
        -c /boot.catalog \
        -b /boot/grub/i386-pc/eltorito.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
        -eltorito-alt-boot -e '--interval:appended_partition_2:::' -no-emul-boot \
        "${IMAGE}" >"${WORK}/xorriso.log" 2>&1 \
        || { tail -n 20 "${WORK}/xorriso.log" >&2; die "xorriso failed"; }
    # GitHub refuses release files of 2 GiB or more.
    local size limit=$((2 * 1024 * 1024 * 1024))
    size="$(stat -c %s "${iso}")"
    if [[ ${size} -ge ${limit} ]]; then
        [[ "${AURION_RELEASE:-0}" == 1 ]] && die "ISO is ${size} bytes: GitHub release files must be under 2 GiB"
        log_warn "ISO is ${size} bytes: too large for a GitHub release file (2 GiB)"
    fi
    (cd "${OUT_DIR}" && sha256sum "$(basename "${iso}")" >"$(basename "${iso}").sha256")
    log_ok "$(basename "${iso}"): $(du -h "${iso}" | cut -f1)"
    log_ok "SHA-256: $(cut -d' ' -f1 "${iso}.sha256")"
}

export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git -C "${AURION_ROOT}" log -1 --format=%ct 2>/dev/null || date +%s)}"
started=$(date +%s)
reset_workdir
make_repo
bootstrap
fetch_pool
configure
make_live
make_boot
make_md5sums
make_iso
if [[ ${keep} -eq 0 ]]; then
    rm -rf --one-file-system -- "${WORK:?}"
fi
log_ok "ISO built in $(( ($(date +%s) - started) / 60 )) min."
