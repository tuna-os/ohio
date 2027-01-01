#!/usr/bin/bash
# Session restore proof on the installed system that plain-test-qemu left
# running with DESKTOP_PROOF=1: with the settings as installed, an app and its
# state come back at the next login after a logout, a restart and a plain
# `systemctl reboot`.
#
# It requires both of Tuna's switches (app-restore, and restore-windows for
# apps that save nothing) to be on by default and starts
# scripts/session-restore-app.py (GtkRestorable through the patched system
# GTK). Then it logs out and signs in again at the greeter through the QEMU
# monitor, restarts through the session manager, as the power menu does, and
# last reboots with systemctl. Each time the app has to have been relaunched
# once, with its text and the reason "restore", and an ordinary app that saves
# nothing has to have been opened again once.
#
#   session-restore-proof.sh <ssh_port> <monitor_socket> <user> <password> <log>
#
# OHIO_SESSION_RESTORE_PROOF=optional skips it, with a warning, when the
# installed payload predates the portal backend (a pull request installs
# :testing). Needs sshpass and socat on the host; the user has passwordless
# sudo and automatic login (desktop-proof-prepare.sh).
set -euo pipefail

PORT=${1:?}; MONITOR=${2:?}; USER_NAME=${3:?}; PASSWORD=${4:?}; LOG=${5:?}
case "$PASSWORD" in
    *[!a-z0-9]*)
        echo "the password has characters outside a-z0-9, which this script cannot type through sendkey" >&2
        exit 2 ;;
esac
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password
      -o ServerAliveInterval=5 -o ServerAliveCountMax=6)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
DIR='.local/share/session-restore-proof'
DESKTOP='.local/share/applications/org.tunaos.SessionRestoreProof.desktop'
PLAIN='.local/share/applications/org.tunaos.SessionRestoreProofPlain.desktop'
mkdir -p "$(dirname "$LOG")"
: >"$LOG"

say() { echo "$*" | tee -a "$LOG"; }
fail() {
    say "  FAIL: $*"
    echo "::error::session restore proof failed: $*"
    {
        echo "Report:"; timeout 20 "${SSH[@]}" "cat $DIR/report $DIR/plain"
        echo "App processes:"; timeout 20 "${SSH[@]}" 'pgrep -af "[s]ession-restore-proof/app.py"'
        echo "Session save and restore on the bus:"
        timeout 60 "${SSH[@]}" "cat $DIR/bus.json" 2>/dev/null | python3 -I "$HERE/session-restore-bus.py"
        echo "Before the last restart:"
        timeout 60 "${SSH[@]}" 'sudo -n journalctl -b -1 --no-pager -o short-monotonic | grep -iE "session manager: |app sessions: |systemd-logind|windows: " | tail -n 30'
        echo "Sessions:"; sessions
        echo "Journal:"
        timeout 60 "${SSH[@]}" 'sudo -n journalctl -b --no-pager -o short-monotonic | grep -iE "session manager|SaveRestore|SessionRestoreProof|session-restore|xdg-desktop-portal| (gio|python3)\\[" | grep -vE "MESA|radv" | tail -n 80'
    } 2>&1 | sed 's/^/    | /' | tee -a "$LOG" || true
    echo "OHIO_SESSION_RESTORE_PROOF_FAIL" >&2
    exit 1
}

# In the user's session: its bus and runtime directory.
session() {
    timeout 60 "${SSH[@]}" "export XDG_RUNTIME_DIR=/run/user/\$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=\$XDG_RUNTIME_DIR/bus; $1"
}
manager() {  # manager <method> [argument...]
    session "gdbus call --session --timeout 50 --dest org.gnome.SessionManager --object-path /org/gnome/SessionManager --method $*"
}
wait_for() {  # wait_for <description> <guest command>
    for _ in $(seq 1 60); do
        session "$2" >/dev/null 2>&1 && { say "  ok: $1"; return 0; }
        sleep 3
    done
    fail "$1"
}

boot_id() { timeout 20 "${SSH[@]}" cat /proc/sys/kernel/random/boot_id 2>/dev/null || true; }
wait_reboot() {  # wait_reboot <old boot id>
    local now
    for _ in $(seq 1 90); do
        sleep 5
        now=$(boot_id)
        [ -n "$now" ] && [ "$now" != "$1" ] && return 0
    done
    fail "the VM did not come back from a reboot"
}

# One line per logind session: " Name=... Class=... State=... ".
sessions() {
    # shellcheck disable=SC2016 # expanded by the guest shell
    timeout 20 "${SSH[@]}" 'for s in $(loginctl list-sessions --no-legend | awk "{print \$1}"); do
        echo " $(loginctl show-session "$s" -p Name -p Service -p Type -p Class -p State | tr "\n" " ") "
    done' 2>/dev/null || true
}
desktop_up() { grep -F " Name=$USER_NAME " | grep -F " Type=wayland " | grep -qF " State=active "; }
greeter_up() { grep -F " Class=greeter " | grep -qF " State=active "; }
wait_desktop() {
    for _ in $(seq 1 "${1:-60}"); do
        sessions | desktop_up && return 0
        sleep 3
    done
    return 1
}
wait_manager() {
    wait_for "the session manager restores apps" \
        'gdbus call --session --dest org.gnome.SessionManager --object-path /org/gnome/SessionManager --method org.freedesktop.DBus.Properties.Get org.gnome.SessionManager RestoreSupported | grep -q true'
}
relaunched() {  # relaunched <after what>
    wait_for "after $1, relaunched with its text to restore" "grep -qx 'restore proof-text' $DIR/report"
    wait_for "after $1, an app that saves nothing was opened again" "grep -qx plain $DIR/plain"
    # A second window or a second launch adds a line.
    sleep 10
    [ "$("${SSH[@]}" "wc -l < $DIR/report")" = 1 ] || fail "after $1, the app came back more than once"
    [ "$("${SSH[@]}" "wc -l < $DIR/plain")" = 1 ] || fail "after $1, the app that saves nothing was opened more than once"
    "${SSH[@]}" rm -f "$DIR/report" "$DIR/plain"
}
app_gone() {
    for _ in $(seq 1 30); do
        # shellcheck disable=SC2016 # expanded by the guest shell
        timeout 20 "${SSH[@]}" '! pgrep -u "$(id -u)" -f "[s]ession-restore-proof/app.py"' >/dev/null 2>&1 && return 0
        sleep 2
    done
    return 1
}

monitor() {
    local prefix=""
    test -w "$MONITOR" || prefix=sudo
    echo "$1" | $prefix socat - "UNIX-CONNECT:${MONITOR}" >/dev/null
}
# The greeter focuses the first user row, and Return activates it
# (scripts/password-login-proof.sh signs in the same way).
sign_in() {
    local i
    monitor "sendkey ret"
    sleep 5
    for (( i = 0; i < ${#PASSWORD}; i++ )); do
        monitor "sendkey ${PASSWORD:i:1}"
        sleep 0.1
    done
    monitor "sendkey ret"
}

old=""
for _ in $(seq 1 60); do
    old=$(boot_id)
    [ -n "$old" ] && break
    sleep 5
done
[ -n "$old" ] || fail "the installed system is unreachable over SSH"
if ! "${SSH[@]}" test -e /usr/share/xdg-desktop-portal/portals/tuna-session.portal; then
    if [ "${OHIO_SESSION_RESTORE_PROOF:-required}" = optional ]; then
        say "::warning::the installed payload predates session restore; proof skipped"
        exit 0
    fi
    fail "the payload has no SaveRestore portal backend"
fi
for key in app-restore restore-windows; do
    switch=$(session "gsettings get org.tuna.desktop.session $key") || fail "read $key"
    [ "$switch" = true ] || fail "$key is $switch on a fresh install; it has to be on by default"
    say "  ok: $key is on by default"
done

"${SSH[@]}" "mkdir -p $DIR .local/share/applications && cat > $DIR/app.py" <"$HERE/session-restore-app.py"
"${SSH[@]}" "printf '[Desktop Entry]\nType=Application\nName=Session Restore Proof\nExec=/usr/bin/python3 %s/$DIR/app.py %s/$DIR/report proof-text\n' \"\$HOME\" \"\$HOME\" > $DESKTOP"
"${SSH[@]}" "printf '[Desktop Entry]\nType=Application\nName=Plain Restore Proof\nExec=/usr/bin/python3 %s/$DIR/app.py --plain %s/$DIR/plain\n' \"\$HOME\" \"\$HOME\" > $PLAIN; rm -f $DIR/report $DIR/plain"
trap 'session "pkill -f session-restore-proof/app.py; rm -rf $DIR $DESKTOP $PLAIN" >/dev/null 2>&1 || true' EXIT

say "Start the app"
wait_manager
# For the failure output below.
BUS=session-restore-proof-bus
session "systemd-run --user --collect -q --unit=$BUS sh -c 'exec busctl --user --json=short monitor >\$HOME/$DIR/bus.json'" || fail "watch the session bus"
sleep 2
# gio exits once it has launched the app, and by default systemd then kills
# everything left in the unit, which is the app. KillMode=process leaves it.
# The unit is named as the shell names an app's: the portal reads the app id
# from it, since PyGObject opens the display before GTK can tell the portal.
launch() {  # launch <app id> <desktop file>
    session "systemd-run --user --collect -q -p KillMode=process --unit=app-$1@1.service gio launch \$HOME/$2"
}
launch org.tunaos.SessionRestoreProof "$DESKTOP" || fail "launch the app"
launch org.tunaos.SessionRestoreProofPlain "$PLAIN" || fail "launch the plain app"
wait_for "the app that saves nothing is up" "grep -qx plain $DIR/plain"
wait_for "the app is up with its text" "grep -qx 'new proof-text' $DIR/report"
# Read as root: the user's own journal may not hold the compositor's lines, as
# GDM starts it. In a subshell, so that the cases below still run without it.
late=""
(wait_for "it registered through the SaveRestore portal" \
    'sudo -n journalctl -b --no-pager | grep -q "org.tunaos.SessionRestoreProof registered with the portal"') || late=1
session "systemctl --user stop $BUS; rm -f $DIR/bus.json" || true

say "Log out and sign in again"
manager org.gnome.SessionManager.Logout 2 >>"$LOG" 2>&1 || true
app_gone || fail "the app outlived the logout"
"${SSH[@]}" rm -f "$DIR/report" "$DIR/plain"
greeter=""
for _ in $(seq 1 40); do
    now=$(sessions)
    if greeter_up <<<"$now" && ! desktop_up <<<"$now"; then greeter=1; break; fi
    sleep 3
done
[ -n "$greeter" ] || fail "the greeter did not come back after the logout"
sleep 15
sign_in
if ! wait_desktop 40; then
    say "  no session yet; typing the password once more"
    monitor "sendkey esc"
    sleep 2
    sign_in
    wait_desktop 40 || fail "could not sign in at the greeter, which says nothing about session restore"
fi
wait_manager
relaunched "a logout"

say "Restart from the power menu's request"
old=$(boot_id)
[ -n "$old" ] || fail "read the boot id"
# It opens the end-session dialog, whose 60 s countdown confirms the restart.
# The call answers only then, so its own timeout says nothing.
manager org.gnome.SessionManager.Reboot >>"$LOG" 2>&1 || true
wait_reboot "$old"
wait_desktop || fail "no desktop after the restart"
relaunched "a restart"

say "Reboot with systemctl"
old=$(boot_id)
[ -n "$old" ] || fail "read the boot id"
# The compositor's delay inhibitor is what lets apps save first.
timeout 20 "${SSH[@]}" systemd-inhibit --list --no-pager --no-legend 2>&1 | sed 's/^/    | /' | tee -a "$LOG" || true
"${SSH[@]}" sudo -n systemctl reboot || true
wait_reboot "$old"
wait_desktop || fail "no desktop after systemctl reboot"
relaunched "systemctl reboot"
[ -z "$late" ] || fail "it never registered through the SaveRestore portal"
say "OHIO_SESSION_RESTORE_PROOF_PASS"
