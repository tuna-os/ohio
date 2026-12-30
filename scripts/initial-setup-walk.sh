#!/usr/bin/bash
# Screenshot every new-user GNOME Initial Setup page on the VM that
# plain-test-qemu left running (#489), driving it only through the QEMU monitor:
#
#   initial-setup-walk.sh <monitor_socket> <out_dir> <prefix>
#
# Writes <prefix>-NN-<page>.png for each page up to Setup Complete. A page is
# known by the title in its header bar (OCR), since which pages show depends on
# the machine. Fails, with <prefix>-failure.png, if the screen is not 1280x800,
# a title is unknown, or a keypress does not change the screen.
#
# Keys, from gnome-initial-setup 51.1: _Next, _Skip and _Previous are header bar
# mnemonics (gis-assistant.c). About You focuses Full Name and fills Username
# from it. Password focuses the first entry; Alt+C is _Confirm Password, and
# Alt+P must stay unused because _Password and _Previous share it.
#
# Needs socat, imagemagick and tesseract on the host.
set -euo pipefail

MONITOR=${1:?}; OUT=${2:?}; PREFIX=${3:?}
# Typed through sendkey, so a-z0-9 only.
NAME=ohio
PASSWORD=ohio7proof9test
mkdir -p "$OUT"
WORK=$(mktemp -d)
SHOT="$WORK/shot.ppm"

die() {
    echo "FAIL: $PREFIX: $*" >&2
    [ -s "$SHOT" ] && convert "$SHOT" "$OUT/$PREFIX-failure.png"
    exit 1
}
trap 'rm -rf "$WORK"' EXIT

monitor() {
    local prefix=""
    test -w "$MONITOR" || prefix=sudo
    echo "$1" | $prefix socat - "UNIX-CONNECT:${MONITOR}" >/dev/null
}

shot() {
    rm -f "$SHOT"
    monitor "screendump $SHOT"
    sleep 1
    # In CI QEMU runs under sudo, so the dump belongs to root.
    [ -r "$SHOT" ] || sudo chown "$(id -u):$(id -g)" "$SHOT"
    [ "$(head -n 2 "$SHOT" | tail -n 1)" = "1280 800" ] || die "the screen is not 1280x800"
}

# The screen below the top bar, whose clock changes on its own.
body() { convert "$SHOT" -crop 1280x752+0+48 +repage rgb:- | sha256sum; }

# The page named in the header bar, or nothing.
page() {
    local text entry
    text=$(convert "$SHOT" -crop 1280x140+0+0 +repage -colorspace Gray -resize '300%' png:- |
        tesseract - - --psm 11 2>/dev/null) || return 0
    for entry in "setup complete:setup-complete" "about you:about-you" "password:password" \
        "third.party:software" "time zone:time-zone" "privacy:privacy" "network:network" \
        "typing:typing" "welcome:welcome"; do
        if grep -qi "${entry%:*}" <<< "$text"; then
            echo "${entry#*:}"
            return 0
        fi
    done
}

# Wait for the window to stop moving; a blinking cursor only delays this.
settle() {
    local last="" now
    for _ in $(seq 1 8); do
        shot
        now=$(body)
        [ "$now" = "$last" ] && return 0
        last=$now
    done
}

# expect_change <what> <key>...: the keys must change the screen.
expect_change() {
    local what=$1 before key
    shift
    shot
    before=$(body)
    for key in "$@"; do
        monitor "sendkey $key"
        sleep 0.2
    done
    for _ in $(seq 1 10); do
        shot
        [ "$(body)" != "$before" ] && return 0
    done
    die "$what did not change the screen"
}

type_text() {
    local i keys=()
    for (( i = 0; i < ${#1}; i++ )); do keys+=("${1:i:1}"); done
    expect_change "typing on the $current page" "${keys[@]}"
}

save() { convert "$SHOT" "$OUT/$PREFIX-$1.png"; echo "$PREFIX: $1"; }

current=""
for _ in $(seq 1 60); do
    shot
    current=$(page)
    [ -n "$current" ] && break
    sleep 2
done
[ -n "$current" ] || die "no known page title in the header bar"

for n in $(seq -f '%02g' 1 12); do
    settle
    save "$n-$current"
    case "$current" in
        setup-complete)
            # Temporary: does the account get made, and does Start Using sign in?
            if [ "$PREFIX" = default ]; then
                sleep 10; shot; save 08-done-later
                monitor "sendkey tab"; sleep 1; shot; save 09-start-focused
                monitor "sendkey ret"; sleep 45; shot; save 10-after-start
                sleep 30; shot; save 11-later
            fi
            exit 0 ;;
        about-you)
            type_text "$NAME"
            sleep 2 # username validation is delayed
            settle
            save "$n-$current-filled" ;;
        password)
            type_text "$PASSWORD"
            expect_change alt-c alt-c
            type_text "$PASSWORD"
            sleep 2
            settle
            save "$n-$current-filled" ;;
    esac
    # The network page shows only while offline, and then offers Skip.
    key=alt-n
    [ "$current" = network ] && key=alt-s
    expect_change "$key on the $current page" "$key"
    next=""
    for _ in $(seq 1 30); do
        next=$(page)
        [ -n "$next" ] && [ "$next" != "$current" ] && break
        next=""
        sleep 1
        shot
    done
    [ -n "$next" ] || die "$key did not leave the $current page"
    current=$next
done
die "no Setup Complete page after 12 pages"
