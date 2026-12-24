#!/usr/bin/bash
# Password login proof (#152) on the installed system that plain-test-qemu
# left running with DESKTOP_PROOF=1. Every other proof uses GDM's automatic
# login; this one covers the normal path. It turns automatic login off,
# reboots, signs in at the Tuna greeter by typing through the QEMU monitor,
# and then requires the boot transaction to have finished:
#
#   - no systemd job left, plymouth-quit-wait among them, and no plymouthd;
#   - multi-user.target and graphical.target active, the system not "starting";
#   - Power Profiles answers on D-Bus and its activation never timed out.
#
# Last it logs out as Tuna's power menu does (#381), and requires the greeter
# back, no graphical session left for the user, and neither of GDM's two
# session registration errors (#170) in the boot's journal.
#
# A login that never happened (a harness problem: look at greeter.png) fails
# with its own message, before any of these checks run.
#
#   password-login-proof.sh <ssh_port> <monitor_socket> <user> <password> <out_dir>
#
# It reboots the VM and leaves automatic login off, so run it after every
# other proof. Needs sshpass, socat and imagemagick on the host; the user has
# passwordless sudo (desktop-proof-prepare.sh).
set -euo pipefail

PORT=${1:?}; MONITOR=${2:?}; USER_NAME=${3:?}; PASSWORD=${4:?}; OUT=${5:?}
case "$PASSWORD" in
    *[!a-z0-9]*)
        echo "the password has characters outside a-z0-9, which this script cannot type through sendkey" >&2
        exit 2 ;;
esac
# The guest reboots under these connections: ServerAlive ends a dead one.
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password
      -o ServerAliveInterval=5 -o ServerAliveCountMax=6)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
LOG="$OUT/password-login-proof.log"
mkdir -p "$OUT"
: > "$LOG"
WORK=$(mktemp -d)

say() { echo "$*" | tee -a "$LOG"; }
die() { say "FAIL: $*"; exit 1; }

# On every way out: diagnostics after a failure, the log, and the verdict,
# which is also a one-line GitHub annotation naming the failed checks.
finish() {
    local status=$? fails
    trap - EXIT
    set +e
    if [ "$status" != 0 ]; then
        # shellcheck disable=SC2016 # expanded by the guest shell
        timeout 60 "${SSH[@]}" 'echo "Sessions"; loginctl list-sessions --no-pager
            echo "Journal: plymouth-quit-wait, gdm, power-profiles-daemon"
            sudo -n journalctl -b --no-pager -o short-monotonic -u plymouth-quit-wait -u gdm -u power-profiles-daemon
            echo "Journal: Tuna logout"
            sudo -n journalctl -b --no-pager -o short-monotonic | grep -E "session manager: |end-session dialog"' \
            2>&1 | sed 's/^/    | /' >> "$LOG"
    fi
    rm -rf "$WORK"
    echo "── $LOG"
    cat "$LOG"
    if [ "$status" != 0 ]; then
        # The diagnostics in the log are prefixed with "|", so they never match.
        fails=$(awk 'sub(/^ *FAIL:/, "FAIL:") { sub(/\r$/, ""); out = out sep $0; sep = "; " } END { print out }' "$LOG")
        fails=${fails:0:600}
        fails=${fails:-no FAIL line, see the log}
        # GitHub decodes %XX in annotations.
        echo "::error::password login proof failed: ${fails//%/%25}"
        echo "OHIO_PASSWORD_LOGIN_PROOF_FAIL" >&2
        exit 1
    fi
    echo "::notice::password login proof passed: Plymouth released, boot targets reached, Power Profiles answered, logout returned to the greeter"
    echo "OHIO_PASSWORD_LOGIN_PROOF_PASS"
}
trap finish EXIT

monitor() {
    local prefix=""
    test -w "$MONITOR" || prefix=sudo
    echo "$1" | $prefix socat - "UNIX-CONNECT:${MONITOR}" >/dev/null
}

# A missing screenshot must not decide the proof.
screenshot() {  # screenshot <name.png>
    rm -f "$WORK/shot.ppm"
    monitor "screendump $WORK/shot.ppm" || true
    sleep 2
    # In CI QEMU runs under sudo, so the dump belongs to root.
    [ -r "$WORK/shot.ppm" ] || sudo chown "$(id -u):$(id -g)" "$WORK/shot.ppm" || true
    convert "$WORK/shot.ppm" "$OUT/$1" || say "no screenshot $1"
}

# The greeter focuses the first user row, and Return activates it.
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

# One line per logind session: " Name=... Type=... Class=... State=... ".
sessions() {
    # shellcheck disable=SC2016 # expanded by the guest shell
    timeout 20 "${SSH[@]}" 'for s in $(loginctl list-sessions --no-legend | awk "{print \$1}"); do
        echo " $(loginctl show-session "$s" -p Name -p Service -p Type -p Class -p State | tr "\n" " ") "
    done' 2>/dev/null || true
}

# has_session <sessions> <Property=value>...: one session has all of them.
has_session() {
    local lines=$1 want
    shift
    for want in "$@"; do
        lines=$(grep -F -- " $want " <<< "$lines") || return 1
    done
}

# Any state counts, "closing" included.
has_graphical_session() {  # has_graphical_session <sessions>
    has_session "$1" "Name=$USER_NAME" Type=wayland || has_session "$1" "Name=$USER_NAME" Type=x11
}

greeter_active() {  # greeter_active <sessions>
    has_session "$1" Class=greeter State=active &&
        timeout 20 "${SSH[@]}" pgrep -x tuna-greeter >/dev/null 2>&1
}

wait_login() {
    for _ in $(seq 1 40); do
        has_session "$(sessions)" "Name=$USER_NAME" Class=user Type=wayland State=active Service=gdm-password && return 0
        sleep 3
    done
    return 1
}

boot_id() { timeout 20 "${SSH[@]}" cat /proc/sys/kernel/random/boot_id 2>/dev/null || true; }

say "Turn automatic login off and reboot"
old_boot=""
for _ in $(seq 1 12); do
    old_boot=$(boot_id)
    [ -n "$old_boot" ] && break
    sleep 5
done
[ -n "$old_boot" ] || die "the installed system does not answer on SSH"
timeout 60 "${SSH[@]}" 'sudo -n sed -i -E "/^[[:space:]]*AutomaticLogin(Enable)?[[:space:]]*=/d" /etc/gdm/custom.conf &&
    sudo -n cat /etc/gdm/custom.conf' > "$WORK/custom.conf" || die "could not edit /etc/gdm/custom.conf"
if grep -E 'AutomaticLogin(Enable)?[[:space:]]*=' "$WORK/custom.conf"; then
    die "/etc/gdm/custom.conf still turns automatic login on"
fi
# The reboot cuts this connection. A shutdown inhibitor the running session
# holds must not stop it.
timeout 60 "${SSH[@]}" sudo -n systemctl reboot --check-inhibitors=no >> "$LOG" 2>&1 || true

new_boot=""
for _ in $(seq 1 40); do
    sleep 5
    new_boot=$(boot_id)
    [ -n "$new_boot" ] && [ "$new_boot" != "$old_boot" ] && break
    new_boot=""
done
[ -n "$new_boot" ] || { screenshot greeter.png; die "the installed system did not come back from the reboot"; }
say "  ok: rebooted (boot $new_boot)"

say "Wait for the greeter"
greeter=""
for _ in $(seq 1 40); do
    now=$(sessions)
    if has_session "$now" "Name=$USER_NAME" Type=wayland; then
        screenshot greeter.png
        die "$USER_NAME already has a graphical session: automatic login is still on"
    fi
    if greeter_active "$now"; then
        greeter=1
        break
    fi
    sleep 3
done
[ -n "$greeter" ] || { screenshot greeter.png; die "GDM did not start tuna-greeter, so the login itself did not happen"; }
sleep 15
screenshot greeter.png
say "  ok: tuna-greeter is running in an active greeter session"

say "Sign in as $USER_NAME"
sign_in
if ! wait_login; then
    say "  no session yet; typing the password once more"
    screenshot login-retry.png
    monitor "sendkey esc"
    sleep 2
    sign_in
    if ! wait_login; then
        screenshot login-failed.png
        die "the login itself did not happen: no active gdm-password Wayland session for $USER_NAME. This says nothing about Plymouth; check greeter.png and the typing"
    fi
fi
say "  ok: $USER_NAME has an active gdm-password Wayland session"
sleep 10
screenshot session.png

timeout 420 "${SSH[@]}" bash -s >> "$LOG" 2>&1 <<'GUEST' || exit 1
set -uo pipefail
fails=0
ok() { echo "  ok: $*"; }
fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }

echo "System targets after a password login"
settled=""
for _ in $(seq 1 24); do
    if jobs=$(systemctl list-jobs --no-legend 2>/dev/null) && [ -z "$jobs" ]; then settled=1; break; fi
    sleep 5
done
if [ -n "$settled" ]; then
    ok "no systemd jobs left after login"
else
    fail "systemd jobs still queued 2 minutes after login:"
    systemctl list-jobs --after --no-pager 2>&1 | sed 's/^/    | /'
fi
state=$(systemctl is-active plymouth-quit-wait.service 2>/dev/null || true)
if [ "$state" = activating ]; then fail "plymouth-quit-wait.service is activating"; else ok "plymouth-quit-wait.service is $state"; fi
if pgrep -x plymouthd >/dev/null; then fail "plymouthd is still running"; else ok "no plymouthd process remains"; fi
for target in multi-user.target graphical.target; do
    state=$(systemctl is-active "$target" 2>/dev/null || true)
    if [ "$state" = active ]; then ok "$target is active"; else fail "$target is $state"; fi
done
state=$(systemctl is-system-running 2>/dev/null || true)
case "$state" in
    running|degraded) ok "systemctl is-system-running = $state" ;;
    *) fail "systemctl is-system-running = $state" ;;
esac

echo "Power Profiles"
start=$(date +%s)
if timeout 30 gdbus call --system --dest org.freedesktop.UPower.PowerProfiles \
        --object-path /org/freedesktop/UPower/PowerProfiles \
        --method org.freedesktop.DBus.Peer.Ping >/dev/null; then
    ok "Power Profiles answered in $(( $(date +%s) - start )) s"
else
    fail "org.freedesktop.UPower.PowerProfiles did not answer within 30 s"
fi
journal=$(sudo -n journalctl -b --no-pager -o cat 2>/dev/null || true)
if [ -z "$journal" ]; then
    fail "could not read this boot's journal"
elif timeouts=$(grep -F "Failed to activate service 'org.freedesktop.UPower.PowerProfiles': timed out" <<< "$journal"); then
    fail "Power Profiles' D-Bus activation timed out this boot:"
    printf '%s\n' "$timeouts" | sed 's/^/    | /'
else
    ok "no Power Profiles activation timeout in this boot's journal"
fi

echo "${fails} failure(s)"
[ "$fails" = 0 ]
GUEST

say "Log out"
# The request of Tuna's own Log Out: the power menu calls the compositor's
# org.gnome.SessionManager.Logout(0) (tuna-desktop crates/shell-gtk/src/power.rs,
# crates/compositor/src/session_manager.rs). It opens the end-session dialog,
# whose 60 s countdown confirms the logout, and then the compositor, the session
# leader, exits. logind's TerminateSession takes another path through GDM.
# shellcheck disable=SC2016 # expanded by the guest shell
timeout 60 "${SSH[@]}" 'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus \
    gdbus call --session --dest org.gnome.SessionManager --object-path /org/gnome/SessionManager \
    --method org.gnome.SessionManager.Logout 0' >> "$LOG" 2>&1 ||
    die "the session manager did not accept the logout"
sleep 5
screenshot logout-dialog.png

# The countdown, then as long again for GDM to bring its greeter back.
greeter=""
remains=1
now=""
for _ in $(seq 1 40); do
    now=$(sessions)
    greeter=""
    remains=""
    if greeter_active "$now"; then greeter=1; fi
    if has_graphical_session "$now"; then remains=1; fi
    [ -n "$greeter" ] && [ -z "$remains" ] && break
    sleep 3
done
# Time for the greeter to paint, and for GDM to log a session that failed.
sleep 15
screenshot logout-greeter.png

fails=0
fail() { say "  FAIL: $*"; fails=$((fails + 1)); }
if [ -n "$greeter" ]; then
    say "  ok: tuna-greeter is back in an active greeter session"
else
    fail "no active greeter session with tuna-greeter came back 2 minutes after the logout"
fi
if [ -z "$now" ]; then
    fail "could not read the login sessions after the logout"
elif [ -n "$remains" ]; then
    fail "$USER_NAME still has a graphical session 2 minutes after the logout"
else
    say "  ok: $USER_NAME has no graphical session left"
fi
if ! timeout 60 "${SSH[@]}" sudo -n journalctl -b --no-pager -o cat > "$WORK/journal" 2>/dev/null ||
   [ ! -s "$WORK/journal" ]; then
    fail "could not read this boot's journal after the logout"
else
    for message in "Can only be called before user is logged in" "Session never registered, failing"; do
        if grep -aF -- "$message" "$WORK/journal" > "$WORK/matches"; then
            fail "this boot's journal has '$message':"
            sed 's/^/    | /' "$WORK/matches" >> "$LOG"
        else
            say "  ok: no '$message' in this boot's journal"
        fi
    done
fi
[ "$fails" = 0 ]
