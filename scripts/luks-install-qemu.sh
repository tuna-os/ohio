#!/usr/bin/bash
# scripts/luks-install-qemu.sh
# Run fisherman LUKS install via SSH into the live QEMU VM.
# Reuses the same SSH logic as plain-install; install disk is /dev/vda in
# QEMU. Shared orchestration lives in scripts/lib-install-qemu.sh.

set -euo pipefail

if [[ $# -lt 4 ]]; then
	echo "Usage: $0 <target> <luks_passphrase> <ssh_port> <monitor_live_socket>" >&2
	exit 1
fi

TARGET="$1"
PASSPHRASE="$2"
SSH_PORT="$3"
MONITOR_LIVE="$4"

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=scripts/lib-install-qemu.sh
source "${SCRIPT_DIR}/lib-install-qemu.sh"

install_qemu_init

RECIPE_TMP=$(mktemp /tmp/luks-recipe-XXXXXX.json)
trap 'rm -f "${RECIPE_TMP}"' EXIT

# A first user, because Ohio's installed system cannot yet run GNOME Initial
# Setup on Tuna (tuna-desktop#1431): without one, GDM would start initial
# setup instead of the Tuna greeter the boot check expects.
COMPOSEFS_JSON=$(jq -n \
	--arg disk "${DISK}" --arg fs "${FILESYSTEM}" --arg target "${PAYLOAD_IMAGE}" --arg image "${INSTALL_IMAGE}" \
	--arg bootloader "${BOOTLOADER}" --arg hostname "ohio-luks-test" --arg passphrase "${PASSPHRASE}" \
	'{disk: $disk, filesystem: $fs, image: $image, targetImgref: $target,
	  composeFsBackend: true, bootloader: $bootloader, hostname: $hostname,
	  encryption: {type: "luks-passphrase", passphrase: $passphrase}, flatpaks: [],
	  user: {username: "ohiotest", fullname: "Ohio Test", password: "ohiotest", groups: []}}')

install_qemu_run_fisherman "${RECIPE_TMP}" "luks-recipe.json" "${COMPOSEFS_JSON}"

echo "Patching BLS entries to enable dual serial+VT console..."
# plymouth.ignore-serial-consoles: with a serial console Plymouth otherwise
# falls back to text mode, and this test proves the graphical splash and its
# passphrase prompt. Boot messages still reach the serial log.
# Expanded by the guest shell, not here.
# shellcheck disable=SC2016
$SSH 'sudo bash -c "
    set -euo pipefail
    BOOT_PART=\"/dev/vda1\"
    if ls /dev/vda3 >/dev/null 2>&1; then
        echo \"Detected 3 partitions layout (separate boot partition for GRUB)\"
        BOOT_PART=\"/dev/vda2\"
    fi
    TMP=\$(mktemp -d)
    trap \"umount \$TMP 2>/dev/null || true; rmdir \$TMP\" EXIT
    mount \"\$BOOT_PART\" \$TMP
    COUNT=0
    for entry in \$TMP/loader/entries/*.conf \$TMP/EFI/loader/entries/*.conf; do
        [[ -f \"\$entry\" ]] || continue
        if grep -q \"^options \" \"\$entry\" && ! grep -q \"console=tty0\" \"\$entry\"; then
            sed -i \"s|^options .*|& console=tty0 console=ttyS0 plymouth.ignore-serial-consoles|\" \"\$entry\"
            COUNT=\$((COUNT+1))
            echo \"  patched: \$(basename \$entry)\"
        fi
    done
    echo \"BLS patch: \$COUNT entries updated\"
"'

install_qemu_shutdown
