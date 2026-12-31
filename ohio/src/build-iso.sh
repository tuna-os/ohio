#!/usr/bin/bash
# build-iso.sh <boot-files-tar> <squashfs-img> <output-iso>
#
# Creates a UEFI-bootable systemd-boot live ISO from pre-built components:
#   <boot-files-tar>  — tar containing only kernel + EFI files from the rootfs
#   <squashfs-img>    — squashfs of the full live rootfs (built with correct UIDs
#                       via mksquashfs inside podman unshare)
#
# Boot architecture (no GRUB2, no shim):
#   El Torito EFI entry → EFI/efi.img (FAT ESP image containing):
#     EFI/BOOT/BOOTX64.EFI or BOOTAA64.EFI  systemd-boot EFI binary (arch-detected)
#     loader/loader.conf        systemd-boot configuration
#     loader/entries/ohio-live.conf   boot entry (kernel + initrd + cmdline)
#     images/pxeboot/vmlinuz    Ohio kernel
#     images/pxeboot/initrd.img dmsquash-live initramfs
#   ISO9660 root:
#     EFI/BOOT/BOOTX64.EFI      EFI fallback path (same binary) for Proxmox OVMF / Ventoy
#     EFI/efi.img               (also referenced by El Torito)
#     LiveOS/squashfs.img       squashfs of the full Ohio live rootfs
#
# Live boot flow:
#   UEFI firmware → El Torito → FAT ESP → systemd-boot → kernel+initramfs
#   dmsquash-live: scans for CDLABEL=OHIO_LIVE → mounts ISO → squashfs → overlayfs
#
# Validation: serial console output on ttyS0 should show gdm.service starting and OHIO_LIVE_READY.
set -euo pipefail
BOOT_TAR="${1:?Usage: build-iso.sh <boot-files-tar> <squashfs-img> <output-iso>}"
SQUASHFS_SRC="${2:?Usage: build-iso.sh <boot-files-tar> <squashfs-img> <output-iso>}"
OUTPUT_ISO="${3:?Usage: build-iso.sh <boot-files-tar> <squashfs-img> <output-iso>}"
# The boot entry names the image as tunaos.toml does, "<PRETTY_NAME> (live)"
# (scripts/render-branding.sh). The volume label stays OHIO_LIVE: the Ventoy
# dracut module (dracut/95ohio-isofile) looks for it in the initramfs.
BRANDING_ENV="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)/files/branding/generated/branding.env"
# shellcheck source=../../files/branding/generated/branding.env
. "${BRANDING_ENV}"
LABEL="OHIO_LIVE"
WORK=$(mktemp -d "${TMPDIR:-/tmp}/iso-build.XXXXXX")
# Expand WORK now: it is fixed for the life of the script.
# shellcheck disable=SC2064
trap "chmod -R u+rwX '${WORK}' 2>/dev/null; rm -rf '${WORK}'" EXIT
BOOT_DIR="${WORK}/boot-files"
ISO_ROOT="${WORK}/iso-root"
ESP_STAGING="${WORK}/esp-staging"
mkdir -p "${BOOT_DIR}" "${ISO_ROOT}/EFI" "${ISO_ROOT}/LiveOS"
# ── Extract boot files (kernel, initramfs, systemd-boot EFI) ─────────────────
echo ">>> Extracting boot files..."
tar -xf "${BOOT_TAR}" -C "${BOOT_DIR}" --no-same-owner
# ── Locate kernel ────────────────────────────────────────────────────────────
kernel=$(find "${BOOT_DIR}/usr/lib/modules" -mindepth 1 -maxdepth 1 -printf '%f\n' | sort -V | tail -1)
echo ">>> Kernel: ${kernel}"
VMLINUZ="${BOOT_DIR}/usr/lib/modules/${kernel}/vmlinuz"
INITRD="${BOOT_DIR}/usr/lib/modules/${kernel}/initramfs.img"
# Detect EFI binary: arm64 ships systemd-bootaa64.efi → BOOTAA64.EFI
#                   amd64 ships systemd-bootx64.efi  → BOOTX64.EFI
BOOT_EFI_SRC=""
BOOT_EFI_DEST=""
for _candidate in \
    "systemd-bootaa64.efi:EFI/BOOT/BOOTAA64.EFI" \
    "systemd-bootx64.efi:EFI/BOOT/BOOTX64.EFI"; do
    _src="${BOOT_DIR}/usr/lib/systemd/boot/efi/${_candidate%%:*}"
    _dest="${_candidate##*:}"
    if [[ -f "${_src}" ]]; then
        BOOT_EFI_SRC="${_src}"
        BOOT_EFI_DEST="${_dest}"
        break
    fi
done
[[ -n "${BOOT_EFI_SRC}" ]] || { echo "ERROR: no systemd-boot EFI binary found in boot-files tar"; exit 1; }
for f in "${VMLINUZ}" "${INITRD}" "${BOOT_EFI_SRC}"; do
    [[ -f "${f}" ]] || { echo "ERROR: missing ${f}"; exit 1; }
done
echo ">>> Kernel:   $(du -sh "${VMLINUZ}"  | cut -f1)"
echo ">>> Initramfs: $(du -sh "${INITRD}"   | cut -f1)"
echo ">>> EFI:      ${BOOT_EFI_SRC} → ${BOOT_EFI_DEST}"
# ── Assemble the ESP staging directory ──────────────────────────────────────
# systemd-boot reads loader entries and kernel/initramfs exclusively from the
# FAT volume it was loaded from.  Everything it needs must be in the ESP image.
mkdir -p \
    "${ESP_STAGING}/EFI/BOOT" \
    "${ESP_STAGING}/loader/entries" \
    "${ESP_STAGING}/images/pxeboot"
cp "${BOOT_EFI_SRC}" "${ESP_STAGING}/${BOOT_EFI_DEST}"
cp "${VMLINUZ}" "${ESP_STAGING}/images/pxeboot/vmlinuz"
cp "${INITRD}"  "${ESP_STAGING}/images/pxeboot/initrd.img"
cat > "${ESP_STAGING}/loader/loader.conf" << 'EOF'
timeout 5
default ohio-live.conf
EOF
# Kernel cmdline for dmsquash-live live boot:
#   root=live:CDLABEL=...       dmsquash-live: find the ISO by volume label
#   rd.live.image               enable dmsquash-live mode
#   rd.live.overlay.overlayfs=1 use overlayfs (not device mapper) for the rw layer
#   enforcing=0                 disable SELinux enforcement (GNOME OS ships it)
#   splash                      plymouth graphical splash (Ohio's own theme, built
#                                into the live initramfs — see ohio/Containerfile)
#   (no quiet)                  CI's serial-log assertions need the boot text
#   console=ttyS0,115200n8      serial output on amd64 (16550/QEMU q35) — validation target
#   console=ttyAMA0,115200n8    serial output on arm64 (PL011/QEMU virt) — validation target; listed
#                                last so it wins /dev/console on hardware where both UARTs exist
#   Both consoles listed: Linux silently ignores the one that doesn't exist on the running arch.
# ThinkPad X13s: the arguments it needs to boot, and no audio DSP driver in the
# live session, because loading it resets USB under the running system.
# systemd.tpm2_wait=0: Linux sees no TPM on the X13s, so do not hold the boot
# for one (dev-tpm0, dev-tpmrm0). A TPM that does appear still works.
# systemd.mask: that unit waits for a partition labelled "persist", which the
# X13s does not have. scripts/x13s-image.sh sets both on the installed system.
ARCH_KARGS=""
if [[ "${BOOT_EFI_DEST}" == *AA64* ]]; then
    ARCH_KARGS=" arm64.nopauth clk_ignore_unused pd_ignore_unused modprobe.blacklist=qcom_q6v5_pas rd.driver.blacklist=qcom_q6v5_pas systemd.tpm2_wait=0 systemd.mask=tqftpserv-populate-readwrite.service"
fi
cat > "${ESP_STAGING}/loader/entries/ohio-live.conf" << EOF
title   ${SIBLING_NAME} (live)
linux   /images/pxeboot/vmlinuz
initrd  /images/pxeboot/initrd.img
options root=live:CDLABEL=${LABEL} rd.live.image rd.live.overlay.overlayfs=1 enforcing=0 splash console=ttyS0,115200n8 console=ttyAMA0,115200n8${ARCH_KARGS}
EOF
# ── Create the FAT ESP image ──────────────────────────────────────────────────
# Size = kernel + initramfs + EFI binary + loader files + 32 MiB headroom
INITRD_MB=$(du -m "${INITRD}"  | cut -f1)
VMLINUZ_MB=$(du -m "${VMLINUZ}" | cut -f1)
ESP_MB=$(( INITRD_MB + VMLINUZ_MB + 4 + 32 ))
ESP_IMG="${ISO_ROOT}/EFI/efi.img"
echo ">>> Creating ${ESP_MB} MiB FAT ESP image..."
truncate -s "${ESP_MB}M" "${ESP_IMG}"
mkfs.fat -F 32 -n "ESP" "${ESP_IMG}"
# Populate the FAT image using mtools — no loop mount required, works
# in unprivileged/restricted containers.
# MTOOLS_SKIP_CHECK=1 suppresses geometry-mismatch warnings on raw images.
export MTOOLS_SKIP_CHECK=1
mmd -i "${ESP_IMG}" \
    ::/EFI \
    ::/EFI/BOOT \
    ::/loader \
    ::/loader/entries \
    ::/images \
    ::/images/pxeboot
mcopy -i "${ESP_IMG}" "${ESP_STAGING}/${BOOT_EFI_DEST}"            ::/"${BOOT_EFI_DEST}"
mcopy -i "${ESP_IMG}" "${ESP_STAGING}/loader/loader.conf"               ::/loader/loader.conf
mcopy -i "${ESP_IMG}" "${ESP_STAGING}/loader/entries/ohio-live.conf"  ::/loader/entries/ohio-live.conf
mcopy -i "${ESP_IMG}" "${ESP_STAGING}/images/pxeboot/vmlinuz"           ::/images/pxeboot/vmlinuz
mcopy -i "${ESP_IMG}" "${ESP_STAGING}/images/pxeboot/initrd.img"        ::/images/pxeboot/initrd.img
# ── EFI fallback path on the ISO9660 root ────────────────────────────────────
# UEFI firmware that does not use El Torito (e.g. Proxmox OVMF, some bare-metal
# boards, Ventoy UEFI chainloading) scans the ISO9660 root for the removable
# media fallback: EFI/BOOT/BOOTX64.EFI (amd64) or EFI/BOOT/BOOTAA64.EFI (arm64).
# Placing the systemd-boot binary here makes the ISO bootable on those platforms
# without touching the El Torito path used by libvirt/QEMU and standard OVMF.
mkdir -p "${ISO_ROOT}/EFI/BOOT"
cp "${BOOT_EFI_SRC}" "${ISO_ROOT}/${BOOT_EFI_DEST}"
echo ">>> EFI fallback: ${BOOT_EFI_DEST} added to ISO root"
# ── Place the pre-built squashfs ─────────────────────────────────────────────
echo ">>> Copying squashfs..."
cp "${SQUASHFS_SRC}" "${ISO_ROOT}/LiveOS/squashfs.img"
echo ">>> Squashfs: $(du -sh "${ISO_ROOT}/LiveOS/squashfs.img" | cut -f1)"
# ── Assemble the ISO with xorriso ────────────────────────────────────────────
echo ">>> Assembling ISO..."
# Native xorriso mode (-dev) with a pre-created file avoids both the DVD-R
# ~1.7 GiB media cap (which affects -outdev on blank files) and the El Torito
# catalog structure issues from -as mkisofs -eltorito-alt-boot (which creates
# an alternate section without a primary entry, confusing some UEFI firmware).
# platform_id=0xef must be set before efi_path= so xorriso records the correct
# platform in the El Torito validation entry (0xef = EFI, not 0x00 = BIOS).
# A USB stick on an arm64 laptop needs a partition table: add the ESP as a GPT
# partition and point El Torito at it. x86_64 media stays as it was.
EFI_BOOT_PATH="EFI/efi.img"
HYBRID=()
if [[ "${BOOT_EFI_DEST}" == *AA64* ]]; then
    HYBRID=(-boot_image any partition_offset=16
        -append_partition 2 0xef "${ESP_IMG}"
        -boot_image any appended_part_as=gpt)
    EFI_BOOT_PATH="--interval:appended_partition_2:all::"
fi
rm -f "${OUTPUT_ISO}"
touch "${OUTPUT_ISO}"
xorriso \
    -dev "stdio:${OUTPUT_ISO}" \
    -volid "${LABEL}" \
    -rockridge on \
    -joliet on \
    -map "${ISO_ROOT}" / \
    -boot_image any platform_id=0xef \
    "${HYBRID[@]}" \
    -boot_image any efi_path="${EFI_BOOT_PATH}" \
    -commit
implantisomd5 "${OUTPUT_ISO}" 2>/dev/null || true
echo ">>> Done: ${OUTPUT_ISO} ($(du -sh "${OUTPUT_ISO}" | cut -f1))"
