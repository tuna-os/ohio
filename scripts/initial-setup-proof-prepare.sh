#!/usr/bin/bash
# Test-only: prepare a freshly installed Ohio disk for the Initial Setup proof.
# Runs as root inside the live VM after fisherman, before the reboot:
#
#   initial-setup-proof-prepare.sh <root-partition>
#
# The install has no first user, so GDM starts gnome-initial-setup on Tuna
# instead of the greeter. In each deployment's /etc this installs a simple
# graphical.target unit that waits for Initial Setup (Tuna Setup or GNOME's) and
# prints OHIO_INITIAL_SETUP_OK to /dev/ttyS0, or OHIO_INITIAL_SETUP_FAIL with a
# short process list on timeout.
# Before OK it prints OHIO_INITIAL_SETUP_TEXT_SCALE, the text-scaling-factor
# that process reads. A second unit turns on Large Text (1.25) before GDM, only
# on a boot whose SMBIOS serial is ohio-large-text. A third unit dumps bounded
# session, DRM and journal diagnostics to /dev/ttyS0 between
# OHIO_INITIAL_SETUP_DIAG_BEGIN and _END, so that a proof that ends on a black
# screen says why. For that dump it also logs GNOME Initial Setup's Wayland
# protocol and lets the dump ask Tuna Desktop for its window list.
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
    mkdir -p "$etc/systemd/system/graphical.target.wants" \
        "$etc/systemd/system/multi-user.target.wants" "$etc/ohio-e2e"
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
Type=simple
ExecStart=/etc/ohio-e2e/initial-setup-proof.sh
TimeoutStartSec=240

[Install]
WantedBy=graphical.target
UNIT
    ln -sf /etc/systemd/system/ohio-initial-setup-proof.service \
        "$etc/systemd/system/graphical.target.wants/ohio-initial-setup-proof.service"
    cat > "$etc/ohio-e2e/initial-setup-diagnostics.sh" <<'DIAG'
#!/usr/bin/bash
# Long enough for Initial Setup to have drawn its window, or given up trying.
sleep 75
jc() { journalctl -b --no-pager -o short-monotonic "$@" 2>&1; }
# A WAYLAND_DEBUG line. There are thousands, so the journal sections drop them.
wl='\[ *[0-9]+\.[0-9]+\] .*[a-z0-9_]+[#@][0-9]+\.[a-z_]+'
{
    echo OHIO_INITIAL_SETUP_DIAG_BEGIN
    echo "== failed units"
    systemctl --failed --no-legend --no-pager 2>&1 | head -n 20
    echo "== coredumps"
    coredumpctl list --no-pager 2>&1 | tail -n 20
    echo "== processes"
    # shellcheck disable=SC2009 # pgrep has no user or state column
    ps -eo pid,ppid,user,stat,args --sort=pid | grep -E 'gdm|gnome|tuna|plymouth|wayland' | grep -v grep | head -n 40
    echo "== logind sessions"
    loginctl list-sessions --no-pager 2>&1
    while read -r sid _; do
        [ -n "$sid" ] || continue
        echo "session $sid:"
        loginctl show-session "$sid" -p Id -p Name -p Type -p Class -p State -p Active -p TTY 2>&1
    done < <(loginctl list-sessions --no-legend --no-pager 2>/dev/null)
    echo "== unit states"
    for u in gdm plymouth-quit-wait graphical.target; do
        printf '%s: %s\n' "$u" "$(systemctl is-active "$u" 2>&1)"
    done
    echo "== drm"
    for p in /sys/class/drm/card*-*/enabled /sys/class/drm/card*-*/status; do
        [ -e "$p" ] || continue
        printf '%s: %s\n' "$p" "$(cat "$p" 2>&1)"
    done
    # The compositor and session units get a section of their own: Mesa/Vulkan
    # probe noise from gnome-initial-setup pushes them out of the tails below.
    echo "== tuna journal"
    jc | grep -E 'tuna-compositor|tuna-greeter|tuna-initial-setup|gnome-session|gnome-initial-setup\.service' | grep -Ev "$wl" | tail -n 60
    echo "== gdm.service"
    jc -u gdm.service | grep -Ev "$wl" | tail -n 100
    # GDM may run Initial Setup as a dynamic user: take its uid from the process.
    if pid=$(pgrep -o -f '/gnome-initial-setup( |$)'); then
        uid=$(ps -o uid= -p "$pid" | tr -d ' ')
        echo "== session of uid $uid"
        jc "_UID=$uid" | grep -Ev "$wl" | tail -n 250
        # No window, a window with no buffer, or a drawn one that is not shown?
        echo "== initial setup threads"
        ps -L -p "$pid" -o tid=,stat=,wchan:32=,comm= | head -n 30
        jc "_PID=$pid" | grep -E "$wl" > /run/ohio-e2e-wayland.log
        echo "== initial setup window, as it asked for it"
        grep -E 'get_toplevel|set_title|set_app_id|set_maximized|set_fullscreen|configure\(|create_buffer|create_immed|surface[#@][0-9]+\.enter|display[#@]1\.error' \
            /run/ohio-e2e-wayland.log | head -n 60
        echo "attaches: $(grep -c '\.attach(' /run/ohio-e2e-wayland.log)"
        echo "commits: $(grep -c '\.commit(' /run/ohio-e2e-wayland.log)"
        echo "== last wayland messages"
        tail -n 30 /run/ohio-e2e-wayland.log
        echo "== windows, as the compositor lists them"
        mapfile -d '' -t penv < "/proc/$pid/environ"
        setpriv --reuid="$uid" --regid="$(ps -o gid= -p "$pid" | tr -d ' ')" --clear-groups \
            env -i "${penv[@]}" gdbus call --session --timeout 10 \
            --dest org.gnome.Shell.Introspect --object-path /org/gnome/Shell/Introspect \
            --method org.gnome.Shell.Introspect.GetWindows 2>&1 | fold -w 300 | head -n 20
    fi
    # Also finds a session whose processes are already gone.
    echo "== session, by name"
    jc | grep -Ei 'gdm|gnome-initial|gnome-session|tuna|coredump|segfault' | grep -Ev "$wl" | tail -n 250
    echo OHIO_INITIAL_SETUP_DIAG_END
} | cut -c1-300 > /dev/ttyS0
DIAG
    chmod 0755 "$etc/ohio-e2e/initial-setup-diagnostics.sh"
    cat > "$etc/systemd/system/ohio-initial-setup-diagnostics.service" <<'UNIT'
[Unit]
Description=Ohio E2E: journal dump for the Initial Setup proof
After=gdm.service

[Service]
Type=simple
ExecStart=/etc/ohio-e2e/initial-setup-diagnostics.sh

[Install]
WantedBy=multi-user.target
UNIT
    ln -sf /etc/systemd/system/ohio-initial-setup-diagnostics.service \
        "$etc/systemd/system/multi-user.target.wants/ohio-initial-setup-diagnostics.service"
    mkdir -p "$etc/systemd/user/gnome-initial-setup.service.d" \
        "$etc/systemd/user/tuna-initial-setup.service.d"
    printf '[Service]\nEnvironment=WAYLAND_DEBUG=1\nLogRateLimitIntervalSec=0\n' \
        > "$etc/systemd/user/gnome-initial-setup.service.d/ohio-e2e.conf"
    # Introspect answers only the desktop portal without this.
    printf '[Service]\nEnvironment=TUNA_INTROSPECT_UNRESTRICTED=1\n' \
        > "$etc/systemd/user/tuna-initial-setup.service.d/ohio-e2e.conf"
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
