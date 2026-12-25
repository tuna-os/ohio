#!/usr/bin/bash
# Branding proof on the installed system, in the session that
# desktop-proof-prepare.sh logged in automatically (docs/branding.md):
#
#   branding-proof.sh <ssh_port> <monitor_socket> <user> <password> <out_dir>
#
# It asserts what a user gets, not which files exist:
#   - the wallpaper keys the session reads (picture-uri, picture-uri-dark and
#     the lock screen's) resolve to /usr/share/backgrounds/tunaos/
#     tunaos-default.jpg, and that file is TunaOS's albacore art;
#   - the accent is tunaos.toml's (gnome_accent);
#   - plain `fastfetch`, in an interactive login shell, is not an alias and
#     draws the image's art and prints "<name> · part of <project>";
#   - verify-sibling-branding (the boot-time contract) passes;
#   - xdg-terminal-exec picks Blueshell: the image preinstalls the
#     org.tunaos.blueshell Flatpak and names it first in every
#     xdg-terminals.list, and xdg-terminal-exec resolves to it.
# It also screendumps the desktop, before any window opens, to
# <out_dir>/desktop-wallpaper.png, and writes its log to
# <out_dir>/branding-proof.log. A failure also names the failed checks in a
# GitHub annotation.
#
# OHIO_BRANDING_PROOF=optional skips the assertions, with a warning, when the
# installed payload predates Ohio's branding (a pull request installs
# :testing). Because of that, when the installed verify-sibling-branding fails
# there, this checkout's copy of it judges the same system, so a pull request
# can fix the check itself. Needs sshpass, socat and imagemagick on the host,
# and passwordless sudo for the user (desktop-proof-prepare.sh).
set -euo pipefail

PORT=${1:?}; MONITOR=${2:?}; USER_NAME=${3:?}; PASSWORD=${4:?}; OUT_DIR=${5:?}
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
mkdir -p "$OUT_DIR"
LOG="$OUT_DIR/branding-proof.log"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

monitor() {
    local prefix=""
    test -w "$MONITOR" || prefix=sudo
    echo "$1" | $prefix socat - "UNIX-CONNECT:${MONITOR}" >/dev/null
}

# The desktop as the session first shows it, before the terminal opens.
monitor "screendump ${WORK}/desktop.ppm"
sleep 2
[ -r "${WORK}/desktop.ppm" ] || sudo chown "$(id -u):$(id -g)" "${WORK}/desktop.ppm"
convert "${WORK}/desktop.ppm" "$OUT_DIR/desktop-wallpaper.png"

if ! "${SSH[@]}" test -r /usr/share/tunaos/sibling-branding.env; then
    if [ "${OHIO_BRANDING_PROOF:-required}" = optional ]; then
        echo "::warning::the installed payload has no TunaOS branding yet; branding proof skipped" | tee "$LOG"
        exit 0
    fi
    echo "OHIO_BRANDING_FAIL reason=no-sibling-branding (/usr/share/tunaos/sibling-branding.env)" | tee "$LOG" >&2
    echo "::error::branding proof failed: no-sibling-branding"
    exit 1
fi

PR_CHECKER=
if [ "${OHIO_BRANDING_PROOF:-required}" = optional ]; then
    PR_CHECKER=/tmp/ohio-pr-verify-sibling-branding
    if ! "${SSH[@]}" "cat >$PR_CHECKER" \
        <"$(dirname "$0")/../files/branding/generated/rootfs/usr/libexec/tunaos/verify-sibling-branding"; then
        echo "::warning::could not copy this checkout's verify-sibling-branding; only the installed one counts"
        PR_CHECKER=
    fi
fi

# The checks run on the guest, as the session's user, so they read the same
# dconf databases and PATH the session does. Only verify-sibling-branding runs
# as root.
# shellcheck disable=SC2016 # expanded by the guest shell
"${SSH[@]}" "PR_CHECKER=$PR_CHECKER bash -s" >"$LOG" 2>&1 <<'GUEST' && status=0 || status=$?
set -uo pipefail
export XDG_RUNTIME_DIR=/run/user/$(id -u)
fails=0
ok() { echo "  ok: $*"; }
fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }
# tunaos.toml's values, as the image carries them (tuna/branding.bst).
. /usr/share/tunaos/sibling-branding.env

WALLPAPER=/usr/share/backgrounds/tunaos/tunaos-default.jpg
ALBACORE_SHA256=01f96d5dfba7c2570937eadc71de12388ca11ddf927031786fdbfb0d7b48ea2c
for key in "org.gnome.desktop.background picture-uri" \
           "org.gnome.desktop.background picture-uri-dark" \
           "org.gnome.desktop.screensaver picture-uri"; do
    # shellcheck disable=SC2086 # schema and key
    value=$(gsettings get $key)
    if [ "$value" = "'file://${WALLPAPER}'" ]; then ok "$key = $value"; else fail "$key = $value"; fi
done
sum=$(sha256sum "$WALLPAPER" 2>/dev/null | cut -d' ' -f1)
if [ "$sum" = "$ALBACORE_SHA256" ]; then ok "$WALLPAPER is TunaOS's albacore art"; else fail "$WALLPAPER sha256 ${sum:-missing}"; fi
accent=$(gsettings get org.gnome.desktop.interface accent-color)
if [ "$accent" = "'${SIBLING_GNOME_ACCENT}'" ]; then ok "accent-color = $accent"; else fail "accent-color = $accent"; fi

# Plain fastfetch, the way a user types it: an interactive login shell.
kind=$(bash -lic 'type -t fastfetch' 2>/dev/null </dev/null | tail -1)
if [ "$kind" = file ]; then ok "fastfetch is the binary, not an alias"; else fail "fastfetch is a(n) ${kind:-missing}"; fi
# Between markers: the shell's own login banner is not fastfetch's output.
out=$(bash -lic 'echo OHIO_FF_BEGIN; fastfetch --pipe; echo OHIO_FF_END' 2>/dev/null </dev/null |
    sed -n '/^OHIO_FF_BEGIN$/,/^OHIO_FF_END$/p')
printf '%s\n' "$out" | sed 's/^/    | /'
logo=$(sed -n 1p "/usr/share/tunaos/fastfetch/${SIBLING_ID}.txt" | sed 's/\$[0-9]//g')
if printf '%s\n' "$out" | grep -qF -- "$logo"; then ok "fastfetch draws the ${SIBLING_NAME} art"; else fail "fastfetch drew no ${SIBLING_NAME} art"; fi
attribution="${SIBLING_NAME}  ·  part of ${TUNAOS_PROJECT_NAME}"
if printf '%s\n' "$out" | grep -qF -- "$attribution"; then ok "fastfetch prints '$attribution'"; else fail "fastfetch did not print '$attribution'"; fi
if printf '%s\n' "$out" | grep -qiwE 'bluefin|aurora|bazzite|ublue'; then fail "fastfetch names an upstream project"; fi

# Blueshell is a Flatpak that flatpak-preinstall.service installs on first
# boot (tuna/blueshell.bst), not part of the image, and the installer copies
# no Flatpaks: the installed VM may not have it yet. Its desktop entry is then
# stood in for by a minimal TerminalEmulator entry, so the image's own
# xdg-terminal-exec and lists still have to choose it; the session finds the
# real one in the Flatpak exports, which this ssh shell's default
# XDG_DATA_DIRS leaves out. Because xdg-terminal-exec falls back to any
# TerminalEmulator entry, the lists must also name Blueshell first.
PREINSTALL=/usr/share/flatpak/preinstall.d/org.tunaos.blueshell.preinstall
if grep -qxF '[Flatpak Preinstall org.tunaos.blueshell]' "$PREINSTALL" 2>/dev/null; then ok "$PREINSTALL preinstalls org.tunaos.blueshell"
else fail "$PREINSTALL does not preinstall org.tunaos.blueshell"; fi
for list in /usr/share/xdg-terminal-exec/tuna-xdg-terminals.list \
            /usr/share/xdg-terminal-exec/gnome-xdg-terminals.list /etc/xdg/xdg-terminals.list; do
    first=$(grep -v -e '^#' -e '^[[:space:]]*$' "$list" 2>/dev/null | head -1)
    if [ "$first" = org.tunaos.blueshell.desktop ]; then ok "$list names $first first"
    else fail "$list names '${first:-nothing}' first"; fi
done
TERMINAL_DATA=/var/lib/flatpak/exports/share
if ! flatpak info --system org.tunaos.blueshell >/dev/null 2>&1; then
    TERMINAL_DATA=$(mktemp -d)
    mkdir -p "$TERMINAL_DATA/applications"
    printf '%s\n' '[Desktop Entry]' Type=Application Name=Blueshell Exec=/usr/bin/true \
        'Categories=System;TerminalEmulator;' >"$TERMINAL_DATA/applications/org.tunaos.blueshell.desktop"
    echo "  note: org.tunaos.blueshell is not installed yet; a stand-in desktop entry takes its place"
fi
for desktop in Tuna:GNOME GNOME ""; do
    id=$(XDG_DATA_DIRS="$TERMINAL_DATA:/usr/local/share:/usr/share" XDG_CURRENT_DESKTOP="$desktop" \
         xdg-terminal-exec --print-id 2>&1)
    if [ "$id" = org.tunaos.blueshell.desktop ]; then ok "xdg-terminal-exec (XDG_CURRENT_DESKTOP='$desktop') picks $id"
    else fail "xdg-terminal-exec (XDG_CURRENT_DESKTOP='$desktop') picks $id"; fi
done
[ "$TERMINAL_DATA" = /var/lib/flatpak/exports/share ] || rm -rf "$TERMINAL_DATA"

. /usr/lib/os-release
for field in "PRETTY_NAME=$PRETTY_NAME" "LOGO=$LOGO" "ANSI_COLOR=$ANSI_COLOR" "DOCUMENTATION_URL=$DOCUMENTATION_URL"; do
    echo "  os-release: $field"
done
[ "$LOGO" = tunaos ] && [ -e "/usr/share/pixmaps/$LOGO.svg" ] || fail "os-release LOGO=$LOGO has no /usr/share/pixmaps/$LOGO.svg"
if grep -qi 'projectbluefin' /usr/lib/os-release; then fail "os-release names projectbluefin"; fi

# The image's own branding contract against tunaos.toml (verify-sibling-branding,
# which tunaos-sibling-branding.service also runs at boot). As root, like that
# service: systemd mounts the ESP for root only, so the session's user cannot
# read the boot loader entries, and the check fails when the ESP is mounted and
# no entry is readable. </dev/null keeps sudo from reading the rest of this
# script.
if verdict=$(sudo -n /usr/libexec/tunaos/verify-sibling-branding </dev/null 2>&1); then ok "$(printf '%s\n' "$verdict" | tail -1)"
elif [ -n "${PR_CHECKER:-}" ] && checkout_verdict=$(sudo -n bash "$PR_CHECKER" </dev/null 2>&1); then
    printf '%s\n' "$verdict" | sed 's/^/    | /'
    echo "  note: the installed check fails; this checkout's copy passes on the same system"
    ok "$(printf '%s\n' "$checkout_verdict" | tail -1)"
else printf '%s\n' "$verdict" | sed 's/^/    | /'; fail "$(printf '%s\n' "$verdict" | tail -1)"; fi

if [ "$fails" -eq 0 ]; then echo "OHIO_BRANDING_OK wallpaper=$WALLPAPER accent=${SIBLING_GNOME_ACCENT} terminal=org.tunaos.blueshell.desktop"
else echo "OHIO_BRANDING_FAIL failures=$fails"; exit 1; fi
GUEST
cat "$LOG"
if [ "$status" != 0 ]; then
    # Quoted command output is prefixed with "|", so it never matches.
    fails=$(awk 'sub(/^ *FAIL:/, "FAIL:") { sub(/\r$/, ""); out = out sep $0; sep = "; " } END { print out }' "$LOG")
    fails=${fails:0:600}
    fails=${fails:-no FAIL line, see branding-proof.log}
    # GitHub decodes %XX in annotations.
    echo "::error::branding proof failed: ${fails//%/%25}"
fi
exit "$status"
