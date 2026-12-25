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
#
#   desktop-fastfetch-proof.sh <ssh_port> <monitor_socket> <user> <password> <out.png>
#
# Needs sshpass, socat, imagemagick and tesseract on the host.
set -euo pipefail

PORT=${1:?}; MONITOR=${2:?}; USER_NAME=${3:?}; PASSWORD=${4:?}; OUT=${5:?}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

monitor() {
    local prefix=""
    test -w "$MONITOR" || prefix=sudo
    echo "$1" | $prefix socat - "UNIX-CONNECT:${MONITOR}" >/dev/null
}

# A key press keeps the idle session from turning its display off: QEMU then
# screendumps only "Display output is not active."
wake() { monitor "sendkey ctrl"; }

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
    # Autologin passes no password, so the Login keyring stays locked and the
    # first client that asks for it gets a system-modal prompt over the
    # terminal, which Escape cancels. Send it after any failed read-back:
    # tesseract reads nothing from that dimmed screen, so the prompt cannot be
    # detected. On a bare terminal Escape does no harm.
    monitor "sendkey esc"
    sleep 5
done
STATE="$(dirname "$OUT")/desktop-proof-failure.log"
session_state >"$STATE"
echo "Session state on the installed system:" >&2
cat "$STATE" >&2
echo "fastfetch output was not visible in $OUT; last OCR transcript:" >&2
cat "${WORK}/ocr.txt" >&2
# A CI log is read from its end: repeat what tells a locked, blank or dead
# screen apart.
echo "screenshot mean brightness (0 is black): $(convert "$OUT" -format '%[fx:mean]' info:)" >&2
grep -E 'LockedHint=|/(enabled|dpms):|SIG[A-Z]+|Active:' "$STATE" >&2 || true
exit 1
