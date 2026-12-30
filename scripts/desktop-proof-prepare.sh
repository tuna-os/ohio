#!/usr/bin/bash
# Test-only: prepare a freshly installed Ohio disk for the desktop proof.
# Runs as root inside the live VM after fisherman, before the reboot:
#
#   desktop-proof-prepare.sh <root-partition> <user>
#
# In each deployment's /etc it turns on GDM automatic login for <user>, so the
# first boot lands on the Tuna desktop, enables sshd with password logins,
# so scripts/desktop-fastfetch-proof.sh can open a terminal in that session,
# and gives <user> passwordless sudo for scripts/system-proof.sh. It also keeps
# that desktop bare and lit: no welcome dialog, no Initial Setup window and no
# idle blanking, each of which hides the terminal from the proof's OCR.
# Only the E2E harness calls this; an installed system never gets it.
set -euo pipefail

PART=${1:?usage: desktop-proof-prepare.sh ROOT_PARTITION USER}
USER_NAME=${2:?usage: desktop-proof-prepare.sh ROOT_PARTITION USER}
ROOT=$(mktemp -d)
trap 'umount "$ROOT" 2>/dev/null || true; rmdir "$ROOT"' EXIT
mount "$PART" "$ROOT"

shopt -s nullglob
# The installer GUI puts a btrfs root in the @ subvolume.
etcs=("$ROOT"/state/deploy/*/etc "$ROOT"/@/state/deploy/*/etc)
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
    # The last matching rule wins, and the installer GUI's user is in wheel, so
    # this file has to sort after the image's wheel rule.
    mkdir -p "$etc/sudoers.d"
    printf '%s ALL=(ALL) NOPASSWD: ALL\n' "$USER_NAME" > "$etc/sudoers.d/zz-ohio-e2e"
    chmod 0440 "$etc/sudoers.d/zz-ohio-e2e"
    # The image's dconf profile reads the distro database
    # (elements/bluefin/common.bst). Mark Tuna's welcome dialog as shown.
    mkdir -p "$etc/dconf/db/distro.d"
    cat > "$etc/dconf/db/distro.d/99-ohio-e2e" <<'DCONF'
[org/gnome/shell]
welcome-dialog-last-shown-version='99.0'

[org/gnome/desktop/session]
idle-delay=uint32 0
DCONF
    dconf update "$etc/dconf/db"
    # Initial Setup's Online Accounts and AI Assistant pages open over the desktop at first login
    # (patches/gnome-initial-setup/).
    mkdir -p "$etc/systemd/user"
    ln -sf /dev/null "$etc/systemd/user/gnome-initial-setup-first-login.service"
    echo "desktop proof: autologin ${USER_NAME} and sshd in ${etc#"$ROOT"}"
done
