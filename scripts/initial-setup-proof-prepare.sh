#!/usr/bin/bash
# Test-only: prepare a freshly installed Ohio disk for the Initial Setup proof.
# Runs as root inside the live VM after fisherman, before the reboot:
#
#   initial-setup-proof-prepare.sh <root-partition>
#
# The install has no first user, so GDM starts gnome-initial-setup on Tuna
# instead of the greeter. In each deployment's /etc this installs a oneshot
# unit that waits for gnome-initial-setup and prints OHIO_INITIAL_SETUP_OK to
# /dev/ttyS0, or OHIO_INITIAL_SETUP_FAIL with a short process list on timeout.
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
for _ in $(seq 1 300); do
    if pgrep -f '/gnome-initial-setup( |$)' >/dev/null; then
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
TimeoutStartSec=400

[Install]
WantedBy=multi-user.target
UNIT
    ln -sf /etc/systemd/system/ohio-initial-setup-proof.service \
        "$etc/systemd/system/multi-user.target.wants/ohio-initial-setup-proof.service"
    echo "initial setup proof: unit installed in ${etc#"$ROOT"}"
done
