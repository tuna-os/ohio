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
#   - the accent is TunaOS blue;
#   - plain `fastfetch`, in an interactive login shell, is not an alias and
#     prints Ohio's lettermark and "Ohio · part of TunaOS";
#   - xdg-terminal-exec picks Blueshell.
# It also screendumps the desktop, before any window opens, to
# <out_dir>/desktop-wallpaper.png, and writes its log to
# <out_dir>/branding-proof.log.
#
# OHIO_BRANDING_PROOF=optional skips the assertions, with a warning, when the
# installed payload predates Ohio's branding (a pull request installs
# :testing). Needs sshpass, socat and imagemagick on the host.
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

if ! "${SSH[@]}" test -r /usr/share/tunaos/identity.env; then
    if [ "${OHIO_BRANDING_PROOF:-required}" = optional ]; then
        echo "::warning::the installed payload has no TunaOS branding yet; branding proof skipped" | tee "$LOG"
        exit 0
    fi
    echo "OHIO_BRANDING_FAIL reason=no-identity-env (/usr/share/tunaos/identity.env)" | tee "$LOG" >&2
    exit 1
fi

# The checks run on the guest, as the session's user, so they read the same
# dconf databases and PATH the session does.
# shellcheck disable=SC2016 # expanded by the guest shell
"${SSH[@]}" 'bash -s' >"$LOG" 2>&1 <<'GUEST' && status=0 || status=$?
set -uo pipefail
export XDG_RUNTIME_DIR=/run/user/$(id -u)
fails=0
ok() { echo "  ok: $*"; }
fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }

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
if [ "$accent" = "'blue'" ]; then ok "accent-color = $accent"; else fail "accent-color = $accent"; fi

# Plain fastfetch, the way a user types it: an interactive login shell.
kind=$(bash -lic 'type -t fastfetch' 2>/dev/null </dev/null | tail -1)
if [ "$kind" = file ]; then ok "fastfetch is the binary, not an alias"; else fail "fastfetch is a(n) ${kind:-missing}"; fi
# Between markers: the shell's own login banner is not fastfetch's output.
out=$(bash -lic 'echo OHIO_FF_BEGIN; fastfetch --pipe; echo OHIO_FF_END' 2>/dev/null </dev/null |
    sed -n '/^OHIO_FF_BEGIN$/,/^OHIO_FF_END$/p')
printf '%s\n' "$out" | sed 's/^/    | /'
logo=$(sed -n 1p /usr/share/tunaos/fastfetch/ohio.txt | sed 's/\$[0-9]//g')
if printf '%s\n' "$out" | grep -qF -- "$logo"; then ok "fastfetch draws Ohio's lettermark"; else fail "fastfetch drew no Ohio lettermark"; fi
if printf '%s\n' "$out" | grep -q 'Ohio  ·  part of TunaOS'; then ok "fastfetch names Ohio, part of TunaOS"; else fail "fastfetch did not print 'Ohio  ·  part of TunaOS'"; fi
if printf '%s\n' "$out" | grep -qiwE 'bluefin|aurora|bazzite|ublue'; then fail "fastfetch names an upstream project"; fi

for desktop in Tuna:GNOME GNOME ""; do
    id=$(XDG_CURRENT_DESKTOP="$desktop" xdg-terminal-exec --print-id 2>&1)
    if [ "$id" = org.tunaos.blueshell.desktop ]; then ok "xdg-terminal-exec (XDG_CURRENT_DESKTOP='$desktop') picks $id"
    else fail "xdg-terminal-exec (XDG_CURRENT_DESKTOP='$desktop') picks $id"; fi
done

. /usr/lib/os-release
for field in "PRETTY_NAME=$PRETTY_NAME" "LOGO=$LOGO" "ANSI_COLOR=$ANSI_COLOR" "DOCUMENTATION_URL=$DOCUMENTATION_URL"; do
    echo "  os-release: $field"
done
[ "$LOGO" = tunaos ] && [ -e "/usr/share/pixmaps/$LOGO.svg" ] || fail "os-release LOGO=$LOGO has no /usr/share/pixmaps/$LOGO.svg"
if grep -qi 'projectbluefin' /usr/lib/os-release; then fail "os-release names projectbluefin"; fi

if [ "$fails" -eq 0 ]; then echo "OHIO_BRANDING_OK wallpaper=$WALLPAPER accent=blue terminal=org.tunaos.blueshell.desktop"
else echo "OHIO_BRANDING_FAIL failures=$fails"; exit 1; fi
GUEST
cat "$LOG"
exit "$status"
