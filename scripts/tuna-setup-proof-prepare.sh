#!/usr/bin/bash
# Test-only: prepare a freshly installed Ohio disk for the Tuna Setup proof.
# Runs as root inside the live VM after desktop-proof-prepare.sh, before the reboot:
#
#   tuna-setup-proof-prepare.sh <root-partition>
#
# The autologin user's first login must run tuna-setup in place of
# gnome-initial-setup. In each deployment's /etc this selects tuna-setup, lifts
# desktop-proof-prepare.sh's mask on the first-login unit, and installs a oneshot
# unit that prints OHIO_TUNA_SETUP_OK to /dev/ttyS0 once a tuna-setup process
# runs, or OHIO_TUNA_SETUP_FAIL with a short process list on timeout. It also
# lets first-login-proof.sh list the windows when it fails.
# Only the E2E harness calls this; an installed system never gets it.
set -euo pipefail

PART=${1:?usage: tuna-setup-proof-prepare.sh ROOT_PARTITION}
ROOT=$(mktemp -d)
trap 'umount "$ROOT" 2>/dev/null || true; rmdir "$ROOT"' EXIT
mount "$PART" "$ROOT"

shopt -s nullglob
# The installer GUI puts a btrfs root in the @ subvolume.
etcs=("$ROOT"/state/deploy/*/etc "$ROOT"/@/state/deploy/*/etc)
(( ${#etcs[@]} )) || { echo "no composefs deployment /etc under $PART" >&2; ls -la "$ROOT" "$ROOT/state" >&2 || true; exit 1; }

for etc in "${etcs[@]}"; do
    mkdir -p "$etc/tuna" "$etc/systemd/system/multi-user.target.wants" "$etc/ohio-e2e"
    echo app=tuna-setup > "$etc/tuna/initial-setup.conf"
    # first-login-proof.sh records the welcome that desktop-proof-prepare.sh marks as shown.
    if [[ -f "$etc/dconf/db/distro.d/99-ohio-e2e" ]]; then
        sed -i '/^welcome-dialog-last-shown-version=/d' "$etc/dconf/db/distro.d/99-ohio-e2e"
        dconf update "$etc/dconf/db"
    fi
    rm -f "$etc/systemd/user/gnome-initial-setup-first-login.service"
    # The compositor lists its windows only to the desktop portal without this.
    # GDM starts the session with the user manager's environment.
    mkdir -p "$etc/environment.d"
    echo TUNA_INTROSPECT_UNRESTRICTED=1 > "$etc/environment.d/90-ohio-e2e.conf"
    cat > "$etc/ohio-e2e/tuna-setup-proof.sh" <<'PROOF'
#!/usr/bin/bash
for _ in $(seq 1 300); do
    if pgrep -x tuna-setup >/dev/null; then
        echo OHIO_TUNA_SETUP_OK > /dev/ttyS0
        exit 0
    fi
    sleep 1
done
{
    echo OHIO_TUNA_SETUP_FAIL
    ps -eo pid,user,args --sort=pid | grep -E 'gdm|initial-setup|tuna' | grep -v grep | head -n 20
} > /dev/ttyS0
exit 1
PROOF
    chmod 0755 "$etc/ohio-e2e/tuna-setup-proof.sh"
    cat > "$etc/systemd/system/ohio-tuna-setup-proof.service" <<'UNIT'
[Unit]
Description=Ohio E2E: wait for Tuna Setup at first login
After=gdm.service

[Service]
Type=oneshot
ExecStart=/etc/ohio-e2e/tuna-setup-proof.sh
TimeoutStartSec=400

[Install]
WantedBy=multi-user.target
UNIT
    ln -sf /etc/systemd/system/ohio-tuna-setup-proof.service \
        "$etc/systemd/system/multi-user.target.wants/ohio-tuna-setup-proof.service"
    echo "tuna-setup proof: unit installed in ${etc#"$ROOT"}"
done
