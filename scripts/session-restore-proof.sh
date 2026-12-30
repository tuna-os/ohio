#!/usr/bin/bash
# Session restore proof on the installed system that plain-test-qemu left
# running with DESKTOP_PROOF=1: an app and its state come back at the next
# login, across a logout and a reboot.
#
# It turns Tuna's "reopen apps" switch on and reboots, so the session manager
# reads it; starts scripts/session-restore-app.py (GtkRestorable through the
# patched system GTK); logs out, reboots, and requires the app to have been
# relaunched with its text and the reason "restore", registered through the
# SaveRestore portal. GDM logs in automatically once per boot, hence the
# reboots. The switch is turned off again at the end.
#
#   session-restore-proof.sh <ssh_port> <user> <password> <log>
#
# OHIO_SESSION_RESTORE_PROOF=optional skips it, with a warning, when the
# installed payload predates the portal backend (a pull request installs
# :testing). Needs sshpass on the host; the user has passwordless sudo
# (desktop-proof-prepare.sh).
set -euo pipefail

PORT=${1:?}; USER_NAME=${2:?}; PASSWORD=${3:?}; LOG=${4:?}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password
      -o ServerAliveInterval=5 -o ServerAliveCountMax=6)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
mkdir -p "$(dirname "$LOG")"
: >"$LOG"

fail() {
    echo "  FAIL: $*" | tee -a "$LOG"
    "${SSH[@]}" 'journalctl --user -b --no-pager | grep -iE "session manager|SaveRestore|SessionRestoreProof" | tail -n 40' >>"$LOG" 2>&1 || true
    echo "OHIO_SESSION_RESTORE_PROOF_FAIL" >&2
    exit 1
}
reachable() {
    for _ in $(seq 1 60); do
        "${SSH[@]}" true 2>/dev/null && return 0
        sleep 5
    done
    return 1
}
# In the user's session: its bus and runtime directory.
session() {
    "${SSH[@]}" "export XDG_RUNTIME_DIR=/run/user/\$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=\$XDG_RUNTIME_DIR/bus; $1"
}
wait_for() { # description command
    for _ in $(seq 1 60); do
        session "$2" >/dev/null 2>&1 && { echo "  ok: PASS $1" | tee -a "$LOG"; return 0; }
        sleep 3
    done
    fail "$1"
}
reboot_to_desktop() {
    local before
    before=$("${SSH[@]}" cat /proc/sys/kernel/random/boot_id) || fail "read the boot id"
    "${SSH[@]}" sudo -n systemctl reboot || true
    for _ in $(seq 1 90); do
        sleep 5
        now=$("${SSH[@]}" cat /proc/sys/kernel/random/boot_id 2>/dev/null) || continue
        [ "$now" != "$before" ] && break
    done
    [ -n "${now:-}" ] && [ "$now" != "$before" ] || fail "the VM did not come back from a reboot"
    wait_for "the desktop is up" 'gdbus call --session --dest org.gnome.SessionManager --object-path /org/gnome/SessionManager --method org.freedesktop.DBus.Peer.Ping'
}

reachable || fail "the installed system is unreachable over SSH"
if ! "${SSH[@]}" test -e /usr/share/xdg-desktop-portal/portals/tuna-session.portal; then
    if [ "${OHIO_SESSION_RESTORE_PROOF:-required}" = optional ]; then
        echo "::warning::the installed payload predates session restore; proof skipped" | tee "$LOG"
        exit 0
    fi
    fail "the payload has no SaveRestore portal backend"
fi

DIR='.local/share/session-restore-proof'
DESKTOP='.local/share/applications/org.tunaos.SessionRestoreProof.desktop'
"${SSH[@]}" "mkdir -p $DIR .local/share/applications && cat > $DIR/app.py" <"$HERE/session-restore-app.py"
"${SSH[@]}" "printf '[Desktop Entry]\nType=Application\nName=Session Restore Proof\nExec=/usr/bin/python3 %s/$DIR/app.py %s/$DIR/report proof-text\n' \"\$HOME\" \"\$HOME\" > $DESKTOP; rm -f $DIR/report"
trap 'session "gsettings reset org.tuna.desktop.session app-restore; rm -rf $DIR $DESKTOP" >/dev/null 2>&1 || true' EXIT

session 'gsettings set org.tuna.desktop.session app-restore true' || fail "set the switch"
reboot_to_desktop
wait_for "the session manager restores apps" \
    'gdbus call --session --dest org.gnome.SessionManager --object-path /org/gnome/SessionManager --method org.freedesktop.DBus.Properties.Get org.gnome.SessionManager RestoreSupported | grep -q true'
session "systemd-run --user --collect -q gio launch \$HOME/$DESKTOP" || fail "launch the app"
wait_for "the app is up with its text" "grep -qx 'new proof-text' $DIR/report"
wait_for "it registered through the SaveRestore portal" 'journalctl --user -b --no-pager | grep -q "org.tunaos.SessionRestoreProof registered with the portal"'
session 'gdbus call --session --dest org.gnome.SessionManager --object-path /org/gnome/SessionManager --method org.gnome.SessionManager.Logout 2' || fail "log out"
for _ in $(seq 1 30); do
    "${SSH[@]}" "pgrep -u \$(id -u) -f '[s]ession-restore-proof/app.py'" >/dev/null 2>&1 || break
    sleep 2
done
"${SSH[@]}" "rm -f $DIR/report"
reboot_to_desktop
wait_for "relaunched at login with its text, to restore" "grep -qx 'restore proof-text' $DIR/report"
echo "OHIO_SESSION_RESTORE_PROOF_PASS" | tee -a "$LOG"
