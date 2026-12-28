#!/usr/bin/bash
# scripts/plain-install-qemu.sh
# Run fisherman with a plain (unencrypted) recipe via SSH into the live QEMU
# VM. Mirrors scripts/luks-install-qemu.sh minus everything LUKS-specific —
# this is the install path most users actually run. Shared orchestration
# lives in scripts/lib-install-qemu.sh.

set -euo pipefail

if [[ $# -lt 3 ]]; then
	echo "Usage: $0 <target> <ssh_port> <monitor_live_socket>" >&2
	exit 1
fi

TARGET="$1"
SSH_PORT="$2"
MONITOR_LIVE="$3"

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=scripts/lib-install-qemu.sh
source "${SCRIPT_DIR}/lib-install-qemu.sh"

install_qemu_init

RECIPE_TMP=$(mktemp /tmp/plain-recipe-XXXXXX.json)
trap 'rm -f "${RECIPE_TMP}"' EXIT

# The default path creates a first user so GDM shows the Tuna greeter the boot
# check, the desktop proof and the other proofs expect. INITIAL_SETUP_PROOF=1
# omits the user so GDM starts GNOME Initial Setup instead.
COMPOSEFS_JSON=$(jq -n \
	--arg disk "${DISK}" --arg fs "${FILESYSTEM}" --arg target "${PAYLOAD_IMAGE}" --arg image "${INSTALL_IMAGE}" \
	--arg bootloader "${BOOTLOADER}" --arg hostname "ohio-plain-test" \
	--arg nouser "${INITIAL_SETUP_PROOF:-0}" \
	'{disk: $disk, filesystem: $fs, image: $image, targetImgref: $target,
	  composeFsBackend: true, bootloader: $bootloader, hostname: $hostname,
	  encryption: {type: "none"}, flatpaks: []}
	  + (if $nouser == "1" then {} else
	    {user: {username: "ohiotest", fullname: "Ohio Test", password: "ohiotest", groups: []}} end)')

install_qemu_run_fisherman "${RECIPE_TMP}" "plain-recipe.json" "${COMPOSEFS_JSON}"

echo "Patching BLS entries to enable dual serial+VT console..."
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
            sed -i \"s|^options .*|& console=tty0 console=ttyS0|\" \"\$entry\"
            COUNT=\$((COUNT+1))
            echo \"  patched: \$(basename \$entry)\"
        fi
    done
    echo \"BLS patch: \$COUNT entries updated\"
"'

if [[ "${DESKTOP_PROOF:-0}" == 1 ]]; then
	echo "Desktop proof: autologin and sshd on the installed system..."
	$SCP "${SCRIPT_DIR}/desktop-proof-prepare.sh" liveuser@127.0.0.1:/tmp/desktop-proof-prepare.sh
	# shellcheck disable=SC2016
	$SSH 'ROOT_PART=/dev/vda2; [ -b /dev/vda3 ] && ROOT_PART=/dev/vda3; sudo bash /tmp/desktop-proof-prepare.sh "$ROOT_PART" ohiotest'
fi

if [[ "${INITIAL_SETUP_PROOF:-0}" == 1 ]]; then
	echo "Initial Setup proof: serial marker unit on the installed system..."
	$SCP "${SCRIPT_DIR}/initial-setup-proof-prepare.sh" liveuser@127.0.0.1:/tmp/initial-setup-proof-prepare.sh
	# shellcheck disable=SC2016
	$SSH 'ROOT_PART=/dev/vda2; [ -b /dev/vda3 ] && ROOT_PART=/dev/vda3; sudo bash /tmp/initial-setup-proof-prepare.sh "$ROOT_PART"'
fi

if [[ "${TUNA_SETUP_PROOF:-0}" == 1 ]]; then
	echo "Tuna Setup proof: first login runs tuna-setup on the installed system..."
	$SCP "${SCRIPT_DIR}/tuna-setup-proof-prepare.sh" liveuser@127.0.0.1:/tmp/tuna-setup-proof-prepare.sh
	# shellcheck disable=SC2016
	$SSH 'ROOT_PART=/dev/vda2; [ -b /dev/vda3 ] && ROOT_PART=/dev/vda3; sudo bash /tmp/tuna-setup-proof-prepare.sh "$ROOT_PART"'
fi

install_qemu_shutdown
