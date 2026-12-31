#!/usr/bin/bash
# scripts/plain-install-qemu.sh
# Install unencrypted via SSH into the live QEMU VM, with the recipe the
# installer GUI builds (scripts/gui-recipe.py) and the fisherman it runs. This
# is the install path most users actually run. Shared orchestration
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

sendkey_live() {
	local key="$1"
	if [[ ! "${key}" =~ ^[a-z0-9_-]+$ ]]; then
		echo "[gui-install-host] Ignoring invalid sendkey request: ${key}" >&2
		return 0
	fi
	local socat_prefix=""
	if ! test -w "${MONITOR_LIVE}" 2>/dev/null; then socat_prefix="sudo"; fi
	echo "[gui-install-host] Sending QEMU monitor key: ${key}"
	echo "sendkey ${key}" | $socat_prefix socat - "UNIX-CONNECT:${MONITOR_LIVE}" >/dev/null || true
}

# What the live VM's display shows, for a GUI proof that stops advancing.
screendump_live() {
	local out socat_prefix=""
	out=$(realpath -m "${GUI_SCREEN_OUT:-output/gui-installer-screen.png}")
	mkdir -p "$(dirname "${out}")"
	if ! test -w "${MONITOR_LIVE}" 2>/dev/null; then socat_prefix="sudo"; fi
	echo "[gui-install-host] Saving a screendump to ${out}"
	echo "screendump ${out} -f png" | $socat_prefix socat - "UNIX-CONNECT:${MONITOR_LIVE}" >/dev/null || true
}

if [[ "${GUI_INSTALL:-0}" == 1 ]]; then
	echo "GUI install mode: driving autostarted org.bootcinstaller.Installer..."
	$SCP "${SCRIPT_DIR}/gui-install-guest.py" liveuser@127.0.0.1:/tmp/gui-install-guest.py
	GUI_RC=0
	$SSH "python3 -u /tmp/gui-install-guest.py \
		--fullname 'Ohio Test' --username ohiotest --password ohiotest \
		--expected-image '${PAYLOAD_IMAGE}' --timeout 1800 --stall-timeout 300 \
		--atspi-log /tmp/gui-installer-atspi.log" </dev/null | while IFS= read -r line || [[ -n "$line" ]]; do
		printf '%s\n' "$line"
		if [[ "$line" == "[gui-install] Requesting host sendkey: "* ]]; then
			sendkey_live "${line#"[gui-install] Requesting host sendkey: "}"
		elif [[ "$line" == "[gui-install] Requesting host screendump" ]]; then
			screendump_live
		fi
	done || GUI_RC=${PIPESTATUS[0]}

	# The accessible-tree dumps (every stage change, stall and timeout).
	GUI_ATSPI_OUT="${GUI_ATSPI_LOG:-output/gui-installer-atspi.log}"
	mkdir -p "$(dirname "${GUI_ATSPI_OUT}")"
	$SCP "liveuser@127.0.0.1:/tmp/gui-installer-atspi.log" "${GUI_ATSPI_OUT}" 2>/dev/null || true

	GUI_LOG_OUT="${GUI_INSTALLER_LOG:-output/gui-installer-debug.log}"
	mkdir -p "$(dirname "${GUI_LOG_OUT}")"
	$SCP "liveuser@127.0.0.1:.var/app/org.bootcinstaller.Installer/cache/bootc-installer/installer-debug.log" \
		"${GUI_LOG_OUT}" 2>/dev/null || true

	if [[ "${GUI_RC}" -ne 0 ]]; then
		echo "ERROR: GUI installer failed (exit ${GUI_RC})" >&2
		tail -n 60 "${GUI_LOG_OUT}" 2>/dev/null || true
		exit "${GUI_RC}"
	fi

	grep -qF "Live media: using bootc image ${PAYLOAD_IMAGE}" "${GUI_LOG_OUT}" || {
		echo "ERROR: installer-debug.log did not record expected live-media image ${PAYLOAD_IMAGE}" >&2
		tail -n 60 "${GUI_LOG_OUT}" || true
		exit 1
	}
	grep -qF "Generated fisherman recipe: disk=${DISK}, image=${PAYLOAD_IMAGE}, encryption=none" "${GUI_LOG_OUT}" || {
		echo "ERROR: installer-debug.log did not generate expected fisherman recipe" >&2
		tail -n 60 "${GUI_LOG_OUT}" || true
		exit 1
	}
	grep -qF "Installation complete!" "${GUI_LOG_OUT}" || {
		echo "ERROR: installer-debug.log did not record Installation complete!" >&2
		tail -n 60 "${GUI_LOG_OUT}" || true
		exit 1
	}
	$SSH 'sudo bash -c "
		set -euo pipefail
		ROOT_PART=/dev/vda2
		[ -b /dev/vda3 ] && ROOT_PART=/dev/vda3
		FSTYPE=\$(blkid -o value -s TYPE \"\$ROOT_PART\")
		echo \"Installed root partition \$ROOT_PART filesystem: \$FSTYPE\"
		[[ \"\$FSTYPE\" == \"btrfs\" ]]
	"'
else
	# The recipe comes from the installer GUI's own code on the booted ISO, not
	# from this script: a hand-written one passed while the GUI erased the disk and
	# then failed (#471). The default path creates a first user so GDM shows the
	# Tuna greeter the boot check, the desktop proof and the other proofs expect.
	# INITIAL_SETUP_PROOF=1 omits the user so GDM starts GNOME Initial Setup
	# instead.
	USER_ARG=""
	[[ "${INITIAL_SETUP_PROOF:-0}" != 1 ]] || USER_ARG="--no-user"
	APP_ID=$(tr -d '[:space:]' <"${TARGET}/src/installer-app-id")
	$SCP "${SCRIPT_DIR}/gui-recipe.py" liveuser@127.0.0.1:/tmp/gui-recipe.py
	echo "Building the recipe with the installer GUI's code..."
	$SSH "XDG_RUNTIME_DIR=/run/user/\$(id -u) DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/\$(id -u)/bus \
		flatpak run --command=python3 ${APP_ID} - ${DISK} ${USER_ARG} </tmp/gui-recipe.py >/tmp/plain-recipe.json"

	# The GUI runs the fisherman bundled in its Flatpak, staged in the app cache,
	# not the one in /usr/local/bin.
	echo "Running the installer's fisherman (takes several minutes)..."
	$SSH "sudo \$HOME/.var/app/${APP_ID}/cache/bootc-installer/fisherman - </tmp/plain-recipe.json"
fi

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
    if [[ \"'${GUI_INSTALL:-0}'\" == 1 && \$COUNT -eq 0 ]]; then
        echo \"ERROR: no systemd-boot/BLS entries found on \$BOOT_PART\" >&2
        exit 1
    fi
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
