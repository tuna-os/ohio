#!/usr/bin/bash
# Desktop proof, after projectbluefin/utah's E2E harness: on the installed
# system (booted, auto-logged-in to Tuna by desktop-proof-prepare.sh), run
# the branding proof (scripts/branding-proof.sh: wallpaper, accent,
# fastfetch and default terminal, plus a screenshot of the bare desktop),
# then open the default terminal, Blueshell, through xdg-terminal-exec running
# fastfetch, screendump it through the QEMU monitor, and require tesseract to
# read fastfetch back (scripts/fastfetch-ocr-match.sh) and Blueshell's Flatpak
# to be running. Blueshell is installed on first boot
# (flatpak-preinstall.service), so the proof waits for it; when it never
# arrives, scripts/vte_term.py still gives the screenshot and the proof fails.
# A payload that does not declare Blueshell falls back without failing.
# Automatic login leaves the login keyring locked: when its prompt covers the
# terminal, the proof types <password> into it. A failure leaves the session's
# state in desktop-session-state.log beside <out.png>.
#
#   desktop-fastfetch-proof.sh <ssh_port> <monitor_socket> <user> <password> \
#       <out.png> <boot_screenshot>
#
# <boot_screenshot> is the frame plain-wait-boot took of the booted desktop:
# the proof checks the dock's Show Apps icon in it, and only warns. It also
# saves the hovered icon and the system's details beside <out.png>
# (scripts/show-apps-evidence.sh). A payload with the opt-in Runa session
# (runa.desktop) is logged in to that session for them after the proof, and
# rebooted back into its own.
#
# Needs sshpass, socat, imagemagick and tesseract on the host.
# finish and what it calls run from the EXIT trap.
# shellcheck disable=SC2329
set -euo pipefail

PORT=${1:?}; MONITOR=${2:?}; USER_NAME=${3:?}; PASSWORD=${4:?}; OUT=${5:?}; BOOT_SHOT=${6:?}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
WORK=$(mktemp -d)
RUNA_SESSION=0
# Also reached by every failure; the proof's status stays what it was.
finish() {
    local status=$?
    set +e
    [ "$RUNA_SESSION" = 0 ] || runa_evidence
    rm -rf "${WORK:?}"
    exit "$status"
}
trap finish EXIT

monitor() {
    local prefix=""
    test -w "$MONITOR" || prefix=sudo
    echo "$1" | timeout 20 $prefix socat - "UNIX-CONNECT:${MONITOR}" >/dev/null
}

# A key press keeps the idle session from turning its display off: QEMU then
# screendumps only "Display output is not active."
wake() { monitor "sendkey ctrl"; }

# The prompt for the locked login keyring is modal and covers every window
# (run 51659164810). Type the password into it as the autologin user would;
# cancel it if it is still there after that.
# tesseract reads nothing from that dark dialog as it is (run 51659164810), so
# look for it on a thresholded, inverted copy. That text is only for finding the
# prompt: fastfetch is never matched against it.
keyring_prompt_up() {
    timeout 60 convert "$1" -colorspace gray -threshold 50% -negate "${WORK}/keyring.png"
    timeout 60 tesseract "${WORK}/keyring.png" stdout 2>/dev/null > "${WORK}/keyring.txt" || true
    grep -qi 'keyring' "${WORK}/keyring.txt" &&
        grep -qiE 'is locked|Authentication required' "${WORK}/keyring.txt"
}

KEYRING_TYPED=0
dismiss_keyring_prompt() {
    keyring_prompt_up "${1:-$OUT}" || return 0
    if [ "$KEYRING_TYPED" = 0 ]; then
        echo "the locked login keyring's prompt covers the desktop: typing the password"
        local i
        for (( i = 0; i < ${#PASSWORD}; i++ )); do monitor "sendkey ${PASSWORD:i:1}"; done
        monitor "sendkey ret"
        KEYRING_TYPED=1
    else
        echo "::warning::the keyring prompt is still there after the password: cancelling it"
        monitor "sendkey esc"
    fi
}

# click_cancel: the prompt can stay through any number of Escapes (run
# 52770073595), so also press its button, found in the copy keyring_prompt_up
# just read, with the VM's tablet over the QMP socket.
click_cancel() {
    local at socket="${MONITOR}.qmp" prefix="" button
    at=$(timeout 60 tesseract "${WORK}/keyring.png" stdout tsv 2>/dev/null | awk -F'\t' '
        $1 == 1 { w = $9; h = $10 }
        $12 == "Cancel" && w > 1 && h > 1 {
            printf "%d %d", ($7 + $9 / 2) * 32767 / (w - 1) + 0.5, ($8 + $10 / 2) * 32767 / (h - 1) + 0.5
            exit
        }') || return 0
    [ -n "$at" ] || return 0
    test -w "$socket" || prefix=sudo
    for button in true false; do
        printf '%s\n' '{"execute": "qmp_capabilities"}' \
            "{\"execute\": \"input-send-event\", \"arguments\": {\"events\": [{\"type\": \"abs\", \"data\": {\"axis\": \"x\", \"value\": ${at% *}}}, {\"type\": \"abs\", \"data\": {\"axis\": \"y\", \"value\": ${at#* }}}]}}" \
            "{\"execute\": \"input-send-event\", \"arguments\": {\"events\": [{\"type\": \"btn\", \"data\": {\"button\": \"left\", \"down\": ${button}}}]}}" |
            timeout 20 $prefix socat -t2 - "UNIX-CONNECT:${socket}" >/dev/null || return 0
    done
}

# screen <name>: a screendump of the woken display, at ${WORK}/<name>.
screen() {
    local shot="${WORK:?}/${1:?}"
    rm -f "$shot"
    wake && monitor "screendump $shot" || return 1
    sleep 2
    [ -r "$shot" ] || timeout 10 sudo chown "$(id -u):$(id -g)" "$shot"
}

# The keyring prompt, if it is up, would dim and cover the dock. Several can be
# queued, one for each client that asked, so dismiss until two looks in a row
# see none. KEYRING_DISMISSED counts the dismissals.
KEYRING_DISMISSED=0
clear_keyring_prompt() {
    local clear=0
    KEYRING_DISMISSED=0
    while [ "$clear" -lt 2 ]; do
        screen dock.ppm || return 1
        if keyring_prompt_up "${WORK}/dock.ppm"; then
            clear=0
            if [ "$KEYRING_DISMISSED" = 9 ]; then
                echo "::warning::Show Apps evidence: the keyring prompt is still up after ${KEYRING_DISMISSED} attempts to dismiss it"
                return 0
            fi
            [ "$KEYRING_TYPED" = 0 ] || click_cancel
            dismiss_keyring_prompt "${WORK}/dock.ppm"
            KEYRING_DISMISSED=$(( KEYRING_DISMISSED + 1 ))
        else
            clear=$(( clear + 1 ))
        fi
        # Unlocking takes a moment, and so does the next prompt.
        sleep 5
    done
}

# show_apps_evidence <screenshot>: the hovered icon and what drew it, the button
# found in <screenshot>. Only evidence: nothing here changes the proof's result.
show_apps_evidence() {
    local out log hover covered
    out=$(dirname "$OUT"); log="$out/show-apps-evidence.log"; hover="$out/show-apps-hover.png"
    clear_keyring_prompt || echo "::warning::Show Apps evidence: could not look for a keyring prompt"
    timeout 420 bash "${OHIO_SHOW_APPS_EVIDENCE:-$HERE/show-apps-evidence.sh}" \
        "$PORT" "$MONITOR" "$USER_NAME" "$PASSWORD" "$out" "$1" ||
        echo "::warning::Show Apps evidence: the collection failed or timed out"
    echo "keyring prompts dismissed before the Show Apps frames: ${KEYRING_DISMISSED}" | tee -a "$log"
    # It may also come up late, or stay: judge the frame that was taken.
    if [ -e "$hover" ] && keyring_prompt_up "$hover"; then
        covered="the keyring prompt covers the hovered frame: it does not show the dock"
        echo "::warning::Show Apps evidence: $covered"
        echo "warning: $covered" >>"$log" || true
    fi
}

boot_id() { timeout 30 "${SSH[@]}" cat /proc/sys/kernel/random/boot_id 2>/dev/null; }

# login_to <session>: make it the test user's session in AccountsService and
# reboot, which is when GDM logs in automatically. LOGIN_ERROR says why not.
LOGIN_ERROR=""
# shellcheck disable=SC2016 # expanded by the guest shell
ACCOUNT='org.freedesktop.Accounts /org/freedesktop/Accounts/User$(id -u) org.freedesktop.Accounts.User'
login_to() {
    local before now said
    LOGIN_ERROR="could not set the session in AccountsService"
    timeout 60 "${SSH[@]}" "sudo -n busctl call $ACCOUNT SetSession s '$1'" || return 1
    LOGIN_ERROR="no boot ID over SSH"
    before=$(boot_id) || return 1
    # The connection may drop before the command returns. A shutdown inhibitor
    # the running session holds must not stop the reboot.
    said=$(timeout 30 "${SSH[@]}" sudo -n systemctl reboot --check-inhibitors=no 2>&1) || true
    LOGIN_ERROR="no new boot within 5 minutes${said:+; the reboot said: ${said//$'\n'/ }}"
    for _ in $(seq 1 60); do
        sleep 5
        wake
        now=$(boot_id) && [ "$now" != "$before" ] && return 0
    done
    return 1
}

# SSH answers before GDM has logged the user in, and the proofs that follow
# need the session's Wayland socket (spiel-tts-proof.sh does not wait for it).
# shellcheck disable=SC2016 # expanded by the guest shell
wait_for_session() {
    local env
    for _ in $(seq 1 36); do
        env=$(timeout 30 "${SSH[@]}" 'XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user show-environment' 2>/dev/null)
        grep -q '^WAYLAND_DISPLAY=.' <<<"$env" && return 0
        sleep 5
        wake
    done
    return 1
}

# Before Runa was the default, it was the opt-in session runa.desktop, and the
# default one draws the GTK shell's dock.
runa_evidence() {
    local previous log result failed=""
    log="$(dirname "$OUT")/show-apps-evidence.log"
    echo "the payload has the opt-in Runa session: logging ${USER_NAME} in to it for the Show Apps evidence"
    previous=$(timeout 60 "${SSH[@]}" "sudo -n busctl get-property $ACCOUNT Session" | sed -n 's/^s "\([A-Za-z0-9._-]*\)"$/\1/p')
    if login_to runa; then
        for _ in $(seq 1 24); do
            timeout 30 "${SSH[@]}" pgrep -x runa-tuna >/dev/null 2>&1 && break
            sleep 5
        done
        # Time for the first frame, and for a keyring prompt to come up.
        sleep 45
    else
        failed="could not log in to the Runa session: $LOGIN_ERROR"
        echo "::warning::Show Apps evidence: $failed"
    fi
    # A new boot, with its keyring locked again.
    KEYRING_TYPED=0
    clear_keyring_prompt || true
    screen runa.ppm || echo "::warning::Show Apps evidence: no screendump of the Runa session"
    result=$(timeout 60 python3 "$HERE/check_show_apps_icon.py" "${WORK}/runa.ppm" 2>&1)
    result=${result##*$'\n'}
    show_apps_evidence "${WORK}/runa.ppm"
    echo "Runa session frame: $result" | tee -a "$log"
    # The collection starts the log anew, so this goes in after it.
    [ -z "$failed" ] || echo "warning: $failed" >>"$log"
    # The proofs that follow run on this VM, in its own default session.
    if ! login_to "$previous"; then
        failed="could not log in to the default session: $LOGIN_ERROR"
        echo "::warning::Show Apps evidence: $failed"
        echo "warning: $failed" >>"$log"
        return
    fi
    if ! wait_for_session; then
        failed="the default session did not come up after the reboot"
        echo "::warning::Show Apps evidence: $failed"
        echo "warning: $failed" >>"$log"
    fi
    # As above: time to settle, then the prompt of the new boot's locked keyring.
    sleep 45
    KEYRING_TYPED=0
    clear_keyring_prompt || true
}

# After a failed read-back: is the session locked, crashed or only blank?
session_state() {
    # shellcheck disable=SC2016 # expanded by the guest shell
    timeout 60 "${SSH[@]}" '
        for s in $(loginctl list-sessions --no-legend | awk "{print \$1}"); do
            loginctl show-session "$s" -p Id -p Name -p Type -p Class -p State -p IdleHint -p LockedHint
        done
        grep -H . /sys/class/drm/card*-*/enabled /sys/class/drm/card*-*/dpms
        systemctl --user --no-pager status ohio-e2e-fastfetch
        sudo -n coredumpctl --no-pager list
        ls -l ~/.local/share/keyrings
        echo "Secret Service in the journal:"
        sudo -n journalctl -b --no-pager -o short-monotonic | grep -iE "oo7|keyring|secret|prompter|identityd" | tail -n 60
        sudo -n journalctl -b --no-pager -o short-monotonic -n 150' 2>&1 | sed 's/^/    | /' || true
}

echo "Waiting for SSH on the installed system..."
for _ in $(seq 1 60); do
    wake
    "${SSH[@]}" true 2>/dev/null && break
    sleep 5
done
"${SSH[@]}" true

# Wallpaper, accent, fastfetch and default terminal, before any window opens.
# Give the session time to draw its first frame for the desktop screenshot.
sleep 20
# A branding failure still lets the terminal proof run and take its
# screenshot; the script fails at the end.
BRANDING=0
bash "$HERE/branding-proof.sh" "$PORT" "$MONITOR" "$USER_NAME" "$PASSWORD" "$(dirname "$OUT")" || BRANDING=$?
# Show Apps in the dock is a 3x3 dot grid (tuna-os/tuna-desktop#3727). Read it
# from the boot screenshot, taken before this proof: the frames taken here may be
# dimmed by the keyring prompt. Only a warning, so that it cannot hold back a
# promotion.
# In CI QEMU runs under sudo, so the dump may belong to root.
[ ! -e "$BOOT_SHOT" ] || [ -r "$BOOT_SHOT" ] || sudo chown "$(id -u):$(id -g)" "$BOOT_SHOT"
SHOW_APPS=$(python3 "$HERE/check_show_apps_icon.py" "$BOOT_SHOT" 2>&1) ||
    echo "::warning::Show Apps icon: ${SHOW_APPS##*$'\n'}"
echo "$SHOW_APPS"
# Before any window covers the dock. A payload with the opt-in Runa session is
# photographed in that session instead, after the proof (finish).
if timeout 60 "${SSH[@]}" test -e /usr/share/wayland-sessions/runa.desktop; then
    RUNA_SESSION=1
else
    show_apps_evidence "$BOOT_SHOT"
fi

APP=org.tunaos.blueshell
BLUESHELL=0
PREINSTALL=0
if "${SSH[@]}" test -e "/usr/share/flatpak/preinstall.d/${APP}.preinstall"; then
    # The first-boot preinstall needs the network; give it up to 10 minutes.
    echo "Waiting for the first-boot preinstall of ${APP}..."
    for _ in $(seq 1 60); do
        "${SSH[@]}" flatpak info --system "$APP" >/dev/null 2>&1 && { BLUESHELL=1; break; }
        wake
        sleep 10
    done
    [ "$BLUESHELL" = 1 ] || {
        PREINSTALL=1
        echo "::error::the first-boot preinstall did not install ${APP} within 10 minutes: the installed system has no terminal; opening fastfetch in vte_term.py"
        "${SSH[@]}" sudo journalctl -b --no-pager -n 30 -u flatpak-preinstall.service || true
    }
else
    echo "::warning::the installed payload has no Blueshell; opening fastfetch in vte_term.py"
fi
[ "$BLUESHELL" = 1 ] || {
    sshpass -p "$PASSWORD" scp "${OPTS[@]}" -P "$PORT" "$HERE/vte_term.py" "${USER_NAME}@127.0.0.1:/var/tmp/vte_term.py"
}

# The terminal joins the auto-logged-in session through the user manager,
# with the session's Wayland socket and desktop names. Blueshell opens the
# way the keybinding and Run a Command open it, through xdg-terminal-exec,
# which finds its desktop entry in the Flatpak exports.
# The shell after fastfetch skips the rc files, whose login banner would
# scroll fastfetch out of the window.
# shellcheck disable=SC2016 # expanded by the guest shell
"${SSH[@]}" "BLUESHELL=$BLUESHELL"' bash -s' <<'GUEST'
set -e
export XDG_RUNTIME_DIR=/run/user/$(id -u)
env=$(systemctl --user show-environment)
# The session exports its socket to the user manager; Tuna names it
# tuna-nested-<pid> or wayland-<n> depending on how it was started.
socket=$(printf '%s\n' "$env" | sed -n "s/^WAYLAND_DISPLAY=//p")
[ -n "$socket" ] || socket=$(cd "$XDG_RUNTIME_DIR" && ls -t wayland-[0-9] tuna-nested-[0-9]* 2>/dev/null | grep -v "\.lock$" | head -1)
[ -n "$socket" ] || { echo "no Wayland socket for $(id -un): is the session logged in?" >&2; ls -la "$XDG_RUNTIME_DIR" >&2; exit 1; }
desktop=$(printf '%s\n' "$env" | sed -n "s/^XDG_CURRENT_DESKTOP=//p")
command="fastfetch; echo OHIO-E2E-FASTFETCH"
if [ "$BLUESHELL" = 1 ]; then
    set -- xdg-terminal-exec bash -c "$command; exec bash --norc --noprofile"
else
    set -- python3 /var/tmp/vte_term.py fastfetch "$command"
fi
systemd-run --user --collect --unit=ohio-e2e-fastfetch \
    -E WAYLAND_DISPLAY="$socket" -E XDG_RUNTIME_DIR="$XDG_RUNTIME_DIR" \
    -E XDG_CURRENT_DESKTOP="${desktop:-Tuna:GNOME}" \
    -E XDG_DATA_DIRS=/var/lib/flatpak/exports/share:/usr/local/share:/usr/share "$@"
GUEST

sleep 15
for attempt in $(seq 1 24); do
    rm -f "${WORK}/shot.ppm"
    # These attempts outlast the session's idle delay.
    wake
    sleep 2
    monitor "screendump ${WORK}/shot.ppm"
    sleep 2
    # In CI QEMU runs under sudo, so the dump belongs to root.
    [ -r "${WORK}/shot.ppm" ] || sudo chown "$(id -u):$(id -g)" "${WORK}/shot.ppm"
    convert "${WORK}/shot.ppm" "$OUT"
    # Blueshell follows the light style: small grey text on white that
    # tesseract misses at screen size (it never read the sentinel in run
    # 47462331202). Read a greyscale copy at 3x as well; the dark VTE window
    # reads either way.
    convert "$OUT" -colorspace gray -resize 300% -sharpen 0x1 "${WORK}/ocr.png"
    # tesseract reads identical pixels differently between runs: re-read first.
    for _ in 1 2 3; do
        { tesseract "$OUT" stdout; tesseract "${WORK}/ocr.png" stdout; } 2>/dev/null > "${WORK}/ocr.txt" || true
        if bash "$HERE/fastfetch-ocr-match.sh" "${WORK}/ocr.txt"; then
            echo "fastfetch read back from the desktop (attempt ${attempt})"
            if [ "$BLUESHELL" = 1 ]; then
                # The terminal is Blueshell's Flatpak, by its app id.
                "${SSH[@]}" flatpak ps --columns=application | tee "${WORK}/terminal.txt"
                grep -qxF "$APP" "${WORK}/terminal.txt" ||
                    { echo "xdg-terminal-exec did not open Blueshell" >&2; exit 1; }
                echo "OHIO_TERMINAL_OK terminal=${APP}.desktop via=xdg-terminal-exec"
                # flatpak run moves the app to a scope of its own, which
                # stopping the unit does not reach.
                "${SSH[@]}" flatpak kill "$APP" >/dev/null 2>&1 || true
            fi
            "${SSH[@]}" 'systemctl --user stop ohio-e2e-fastfetch' >/dev/null 2>&1 || true
            [ "$BRANDING" = 0 ] || {
                echo "the branding proof failed; see $(dirname "$OUT")/branding-proof.log" >&2
                grep FAIL "$(dirname "$OUT")/branding-proof.log" >&2 || true
            }
            [ "$PREINSTALL" = 0 ] || echo "Blueshell was not installed on first boot" >&2
            exit $(( BRANDING || PREINSTALL ))
        fi
    done
    dismiss_keyring_prompt
    sleep 5
done
# Also kept as an artifact: the job log is cut off and expires.
{
    echo "Session state on the installed system:"
    session_state
    echo "Screenshot $OUT:"
    identify -verbose "$OUT" 2>&1 | grep -E "Geometry|Colors:|mean:" || true
    echo "fastfetch output was not visible in $OUT; last OCR transcript:"
    cat "${WORK}/ocr.txt"
    echo "Transcript of the thresholded copy:"
    cat "${WORK}/keyring.txt"
} 2>&1 | tee "$(dirname "$OUT")/desktop-session-state.log" >&2
exit 1
