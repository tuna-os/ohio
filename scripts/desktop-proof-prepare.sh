#!/usr/bin/bash
# Test-only: prepare a freshly installed Ohio disk for the desktop proof.
# Runs as root inside the live VM after fisherman, before the reboot:
#
#   desktop-proof-prepare.sh <root-partition> <user>
#
# In each deployment's /etc it turns on GDM automatic login for <user>, so the
# first boot lands on the Tuna desktop, enables sshd with password logins,
# so scripts/desktop-fastfetch-proof.sh can open a terminal in that session,
# and gives <user> passwordless sudo for scripts/system-proof.sh.
# It also marks Tuna's welcome dialog as already shown in the distro dconf
# database, which the image's user profile reads (elements/bluefin/common.bst)
# and its build compiles with the same `dconf update`
# (elements/oci/bluefin-base.bst).
# Only the E2E harness calls this; an installed system never gets it.
set -euo pipefail

PART=${1:?usage: desktop-proof-prepare.sh ROOT_PARTITION USER}
USER_NAME=${2:?usage: desktop-proof-prepare.sh ROOT_PARTITION USER}
ROOT=$(mktemp -d)
trap 'umount "$ROOT" 2>/dev/null || true; rmdir "$ROOT"' EXIT
mount "$PART" "$ROOT"

shopt -s nullglob
etcs=("$ROOT"/state/deploy/*/etc)
(( ${#etcs[@]} )) || { echo "no composefs deployment /etc under $PART" >&2; ls -la "$ROOT" "$ROOT/state" >&2 || true; exit 1; }

for etc in "${etcs[@]}"; do
    conf="$etc/gdm/custom.conf"
    mkdir -p "$etc/gdm"
    touch "$conf"
    if grep -q '^\[daemon\]' "$conf"; then
        sed -i "/^\[daemon\]/a AutomaticLoginEnable=True\nAutomaticLogin=${USER_NAME}" "$conf"
    else
        printf '[daemon]\nAutomaticLoginEnable=True\nAutomaticLogin=%s\n' "$USER_NAME" >> "$conf"
    fi
    mkdir -p "$etc/systemd/system/multi-user.target.wants" "$etc/ssh/sshd_config.d"
    ln -sf /usr/lib/systemd/system/sshd.service "$etc/systemd/system/multi-user.target.wants/sshd.service"
    printf 'PasswordAuthentication yes\n' > "$etc/ssh/sshd_config.d/90-ohio-e2e.conf"
    # scripts/system-proof.sh reads the system journal and runs PAM as root.
    mkdir -p "$etc/sudoers.d"
    printf '%s ALL=(ALL) NOPASSWD: ALL\n' "$USER_NAME" > "$etc/sudoers.d/90-ohio-e2e"
    chmod 0440 "$etc/sudoers.d/90-ohio-e2e"
    # Tuna opens its first-login "Welcome to Ohio" dialog over the desktop and
    # hides the terminal from OCR. Mark it as already shown, as the live ISO
    # does (files/live-iso/installer/data/dconf-live.ini).
    mkdir -p "$etc/dconf/db/distro.d"
    printf "[org/gnome/shell]\nwelcome-dialog-last-shown-version='99.0'\n" > "$etc/dconf/db/distro.d/99-ohio-e2e"
    dconf update "$etc/dconf/db" ||
        echo "warning: could not update dconf in ${etc#"$ROOT"}; the welcome dialog may cover the desktop" >&2
    echo "desktop proof: autologin ${USER_NAME} and sshd in ${etc#"$ROOT"}"
done
