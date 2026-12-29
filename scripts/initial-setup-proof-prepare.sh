#!/usr/bin/bash
# Test-only: prepare a freshly installed Ohio disk for the Initial Setup proof.
# Runs as root inside the live VM after fisherman, before the reboot:
#
#   initial-setup-proof-prepare.sh <root-partition>
#
# The install has no first user, so GDM starts gnome-initial-setup on Tuna
# instead of the greeter. In each deployment's /etc this installs a simple
# graphical.target unit that waits for gnome-initial-setup and prints
# OHIO_INITIAL_SETUP_OK to /dev/ttyS0 (then sleeps 60s and emits bounded
# session/DRM/journal diagnostics), or OHIO_INITIAL_SETUP_FAIL with
# diagnostics on timeout.
# Only the E2E harness calls this; an installed system never gets it.
set -euo pipefail

PART=${1:?usage: initial-setup-proof-prepare.sh ROOT_PARTITION}
ROOT=$(mktemp -d)
trap 'umount "$ROOT" 2>/dev/null || true; rmdir "$ROOT"' EXIT
mount "$PART" "$ROOT"

shopt -s nullglob
etcs=("$ROOT"/state/deploy/*/etc)
(( ${#etcs[@]} )) || { echo "no composefs deployment /etc under $PART" >&2; ls -la "$ROOT" "$ROOT/state" >&2 || true; exit 1; }

for etc in "${etcs[@]}"; do
    mkdir -p "$etc/systemd/system/graphical.target.wants" "$etc/ohio-e2e"
    cat > "$etc/ohio-e2e/initial-setup-proof.sh" <<'PROOF'
#!/usr/bin/bash
dump_diag() {
    {
        echo OHIO_INITIAL_SETUP_DIAG_BEGIN
        echo "--- ps ---"
        ps -eo pid,ppid,user,stat,args --sort=pid | grep -E 'gdm|gnome|tuna|plymouth|wayland' | grep -v grep | head -n 40 || true
        echo "--- loginctl ---"
        loginctl list-sessions --no-pager 2>&1 || true
        while read -r sid _; do
            [ -n "$sid" ] || continue
            echo "session $sid:"
            loginctl show-session "$sid" -p Id -p Name -p Type -p Class -p State -p Active -p TTY 2>&1 || true
        done < <(loginctl list-sessions --no-legend --no-pager 2>/dev/null || true)
        echo "--- systemctl ---"
        for u in gdm plymouth-quit-wait graphical.target; do
            printf '%s: %s\n' "$u" "$(systemctl is-active "$u" 2>&1 || true)"
        done
        echo "--- drm ---"
        for p in /sys/class/drm/card*-*/enabled /sys/class/drm/card*-*/status; do
            [ -e "$p" ] || continue
            printf '%s: %s\n' "$p" "$(cat "$p" 2>&1 || true)"
        done
        echo "--- coredumpctl ---"
        coredumpctl list --no-pager 2>&1 | tail -n 20 || true
        # The compositor and session units get a section of their own: in the
        # general tail below, Mesa/Vulkan probe noise from gnome-initial-setup
        # (a dozen lines per probe) pushes them out.
        echo "--- tuna journal ---"
        journalctl -b --no-pager 2>&1 | grep -E 'tuna-compositor|tuna-greeter|tuna-initial-setup|gnome-session|gnome-initial-setup\.service' | tail -n 60 || true
        echo "--- journalctl ---"
        journalctl -b --no-pager 2>&1 | grep -iE 'gdm|tuna|initial-setup|plymouth|wayland|drm|egl|gtk|segfault|aborted' | grep -viE 'MESA|Vulkan|radv' | tail -n 60 || true
        echo OHIO_INITIAL_SETUP_DIAG_END
    } >> /dev/ttyS0
}

for _ in $(seq 1 300); do
    if pgrep -f '/gnome-initial-setup( |$)' >/dev/null; then
        echo OHIO_INITIAL_SETUP_OK >> /dev/ttyS0
        sleep 60
        dump_diag
        exit 0
    fi
    sleep 1
done
echo OHIO_INITIAL_SETUP_FAIL >> /dev/ttyS0
dump_diag
exit 1
PROOF
    chmod 0755 "$etc/ohio-e2e/initial-setup-proof.sh"
    cat > "$etc/systemd/system/ohio-initial-setup-proof.service" <<'UNIT'
[Unit]
Description=Ohio E2E: wait for GNOME Initial Setup
After=gdm.service

[Service]
Type=simple
ExecStart=/etc/ohio-e2e/initial-setup-proof.sh
TimeoutStartSec=400

[Install]
WantedBy=graphical.target
UNIT
    ln -sf /etc/systemd/system/ohio-initial-setup-proof.service \
        "$etc/systemd/system/graphical.target.wants/ohio-initial-setup-proof.service"
    echo "initial setup proof: unit installed in ${etc#"$ROOT"}"
done
