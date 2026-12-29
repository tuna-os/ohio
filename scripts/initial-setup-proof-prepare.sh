#!/usr/bin/bash
# Test-only: prepare a freshly installed Ohio disk for the Initial Setup proof.
# Runs as root inside the live VM after fisherman, before the reboot:
#
#   initial-setup-proof-prepare.sh <root-partition>
#
# The install has no first user, so GDM starts gnome-initial-setup on Tuna
# instead of the greeter. In each deployment's /etc this installs a oneshot
# unit that waits for Initial Setup (Tuna Setup or GNOME's) and prints OHIO_INITIAL_SETUP_OK to
# /dev/ttyS0, or OHIO_INITIAL_SETUP_FAIL with a short process list on timeout.
# Before OK it prints OHIO_INITIAL_SETUP_TEXT_SCALE, the text-scaling-factor
# that process reads. A second unit turns on Large Text (1.25) before GDM, only
# on a boot whose SMBIOS serial is ohio-large-text.
# Only the E2E harness calls this; an installed system never gets it.
set -euo pipefail

PART=${1:?usage: initial-setup-proof-prepare.sh ROOT_PARTITION}
ROOT=$(mktemp -d)
trap 'umount "$ROOT" 2>/dev/null || true; rmdir "$ROOT"' EXIT
mount "$PART" "$ROOT"

shopt -s nullglob
# The installer GUI puts a btrfs root in the @ subvolume.
etcs=("$ROOT"/state/deploy/*/etc "$ROOT"/@/state/deploy/*/etc)
(( ${#etcs[@]} )) || { echo "no composefs deployment /etc under $PART" >&2; ls -la "$ROOT" "$ROOT/state" >&2 || true; exit 1; }

for etc in "${etcs[@]}"; do
    mkdir -p "$etc/systemd/system/multi-user.target.wants" "$etc/ohio-e2e"
    cat > "$etc/ohio-e2e/initial-setup-proof.sh" <<'PROOF'
#!/usr/bin/bash
# Give up well before the host does (BOOT_DEADLINE in luks-unlock.py, counted
# from QEMU's start), so the FAIL marker and process list reach its log.
for _ in $(seq 1 150); do
    if pid=$(pgrep -o -f '(^|/)(gnome-initial-setup|tuna-setup)( |$)'); then
        ps -o args= -p "$pid" > /dev/ttyS0
        # Ask with that process's own user and environment (dconf profile).
        mapfile -d '' -t penv < "/proc/$pid/environ"
        scale=$(setpriv --reuid="$(ps -o uid= -p "$pid" | tr -d ' ')" \
            --regid="$(ps -o gid= -p "$pid" | tr -d ' ')" --clear-groups \
            env -i "${penv[@]}" gsettings get org.gnome.desktop.interface text-scaling-factor)
        echo "OHIO_INITIAL_SETUP_TEXT_SCALE=$scale" > /dev/ttyS0
        echo OHIO_INITIAL_SETUP_OK > /dev/ttyS0
        exit 0
    fi
    sleep 1
done
{
    echo OHIO_INITIAL_SETUP_FAIL
    ps -eo pid,user,args --sort=pid | grep -E 'gdm|gnome|tuna' | grep -v grep | head -n 20
} > /dev/ttyS0
exit 1
PROOF
    chmod 0755 "$etc/ohio-e2e/initial-setup-proof.sh"
    cat > "$etc/systemd/system/ohio-initial-setup-proof.service" <<'UNIT'
[Unit]
Description=Ohio E2E: wait for GNOME Initial Setup
After=gdm.service

[Service]
Type=oneshot
ExecStart=/etc/ohio-e2e/initial-setup-proof.sh
TimeoutStartSec=240

[Install]
WantedBy=multi-user.target
UNIT
    ln -sf /etc/systemd/system/ohio-initial-setup-proof.service \
        "$etc/systemd/system/multi-user.target.wants/ohio-initial-setup-proof.service"
    cat > "$etc/ohio-e2e/large-text.sh" <<'LARGE'
#!/usr/bin/bash
set -euo pipefail
[[ "$(cat /sys/class/dmi/id/product_serial 2>/dev/null)" == ohio-large-text ]] || exit 0
# distro is the default profile's database; the gnome-initial-setup profile
# replaces the one in /usr/share and keeps its defaults.
mkdir -p /etc/dconf/db/distro.d /etc/dconf/db/ohio-e2e.d /etc/dconf/profile
for db in distro ohio-e2e; do
    printf '[org/gnome/desktop/interface]\ntext-scaling-factor=1.25\n' \
        > "/etc/dconf/db/$db.d/99-ohio-e2e-large-text"
done
printf 'user-db:user\nsystem-db:ohio-e2e\nfile-db:/usr/share/gnome-initial-setup/initial-setup-dconf-defaults\n' \
    > /etc/dconf/profile/gnome-initial-setup
dconf update
LARGE
    chmod 0755 "$etc/ohio-e2e/large-text.sh"
    cat > "$etc/systemd/system/ohio-initial-setup-large-text.service" <<'UNIT'
[Unit]
Description=Ohio E2E: Large Text for GNOME Initial Setup
Before=gdm.service

[Service]
Type=oneshot
ExecStart=/etc/ohio-e2e/large-text.sh

[Install]
WantedBy=multi-user.target
UNIT
    ln -sf /etc/systemd/system/ohio-initial-setup-large-text.service \
        "$etc/systemd/system/multi-user.target.wants/ohio-initial-setup-large-text.service"
    echo "initial setup proof: unit installed in ${etc#"$ROOT"}"
done
