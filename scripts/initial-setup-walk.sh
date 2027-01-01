#!/usr/bin/bash
# Screenshot every new-user Initial Setup page (Tuna Setup or GNOME's) on the VM
# that plain-test-qemu left running (#489), then the new account's first login
# (#533), driving it only through the QEMU monitor:
#
#   initial-setup-walk.sh <monitor_socket> <out_dir> <prefix>
#
# Writes <prefix>-NN-<page>.png for each page up to Setup Complete and each page
# of the first login, until the welcome is closed or the desktop is bare. A page
# is known by its title (OCR), since which pages show depends on the machine.
# Fails, with <prefix>-failure.png, if the screen is not 1280x800, a title is
# unknown, a keypress does not change the screen, Setup Complete shows a second
# time, or Online Accounts or AI Assistant never shows at first login. Start
# Using is activated once: a second summary that takes the first one's place
# unseen looks like a button that did nothing, and fails as that.
#
# Keys, from gnome-initial-setup 51.1: _Next, _Skip and _Previous are header bar
# mnemonics (gis-assistant.c). About You focuses Full Name and fills Username
# from it. Password focuses the first entry; Alt+C is _Confirm Password, and
# Alt+P must stay unused because _Password and _Previous share it. Tuna Setup
# has the same mnemonics. "Start Using" has none and is not focused: Tab, Enter.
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
# shellcheck source=scripts/keyring-prompt.sh
. "$(dirname "${BASH_SOURCE[0]}")/keyring-prompt.sh"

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

# Read the whole screen at first login, where a window need not be maximized:
# sets TEXT and SCREEN, empty when nothing known is read. A keyring prompt is cleared
# first. Specific titles go first: the offline notice above every page also
# says "Online accounts".
look() {
    local tries=0 entry
    while shot; keyring_prompt_up "$SHOT"; do
        [ "$tries" -lt 9 ] || die "the keyring prompt stays up"
        if [ "$KEYRING_TYPED" = 1 ] && (( tries % 2 == 0 )); then
            click_cancel
        else
            dismiss_keyring_prompt "$SHOT"
        fi
        tries=$((tries + 1))
        closed=0 # the prompt may have taken the Escapes meant for the overview
        sleep 5
    done
    # tesseract reads the dark welcome dialog only on the thresholded copy.
    TEXT=$(convert "$SHOT" -colorspace Gray -resize '200%' png:- | tesseract - - --psm 11 2>/dev/null || true)
    TEXT+=$'\n'$(cat "$WORK/keyring.txt")
    SCREEN=""
    # tesseract can read the capital I of "AI" as l (run 53146817781).
    for entry in "setup complete:setup-complete" "not listed:login-screen" "take tour:welcome-tour" \
        "a[il] assistant:ai-assistant" "your phone:phone" "tailscale:tailscale" \
        "online accounts:online-accounts" "privacy:privacy"; do
        if grep -qi "${entry%:*}" <<< "$TEXT"; then
            SCREEN=${entry#*:}
            return 0
        fi
    done
}

record() {
    n=$((n + 1))
    save "$(printf '%02d' "$n")-$1"
}

# Leave new-account Setup Complete, then walk the first login. It ends after ten
# looks in a row with no title, so that a late summary page is not missed.
first_login() {
    local i key left=0 closed=0 clear=0 same=0 signed_in=0 last="" seen=" " page c summary why
    # The button is insensitive until the account is saved.
    sleep 30
    monitor "sendkey tab"
    sleep 0.2
    shot
    summary=$(body)
    monitor "sendkey ret"
    for i in $(seq 1 60); do
        sleep 1
        look
        # A title missed on an unchanged screen is not leaving the summary.
        if [ "$SCREEN" = setup-complete ]; then
            summary=$(body)
        elif [ -n "$SCREEN" ] || [ "$(body)" != "$summary" ]; then
            left=1
            break
        fi
    done
    (( left )) || die "Start Using did not leave Setup Complete"

    for i in $(seq 1 200); do
        look
        if [ -z "$SCREEN" ]; then
            clear=$((clear + 1))
            if [ "$seen" != " " ]; then
                (( clear < 10 )) || break
            elif (( clear % 5 == 0 )); then
                # Every login starts in the overview, where a window may be too
                # small to read (scripts/first-login-proof.sh).
                monitor "sendkey esc"
            fi
            sleep 3
            continue
        fi
        clear=0
        case "$SCREEN" in
            setup-complete) die "Setup Complete is shown a second time" ;;
            login-screen)
                # The greeter focuses the first user row, and Return picks it.
                if (( signed_in % 10 == 0 )); then
                    (( signed_in < 20 )) || die "could not sign in at the login screen"
                    if (( signed_in )); then monitor "sendkey esc"; else record "$SCREEN"; fi
                    monitor "sendkey ret"
                    sleep 5
                    for (( c = 0; c < ${#PASSWORD}; c++ )); do
                        monitor "sendkey ${PASSWORD:c:1}"
                        sleep 0.1
                    done
                    monitor "sendkey ret"
                fi
                signed_in=$((signed_in + 1))
                sleep 3
                continue ;;
        esac
        if [ "$SCREEN" = "$last" ]; then
            same=$((same + 1))
            if (( same >= 30 )); then
                # As in first-login-proof.sh: rebuild such an image.
                why=""
                if grep -qw Next <<< "$TEXT" && grep -qw Skip <<< "$TEXT"; then
                    why=": the page offers both Next and Skip, so this image's Tuna Setup predates its keyboard shortcuts"
                fi
                die "a keypress did not leave $SCREEN$why"
            fi
            sleep 1
            (( same % 5 == 0 )) || continue
        else
            [[ "$seen" != *" $SCREEN "* ]] || die "$SCREEN was offered twice"
            # The overview has the keyboard. Escape would also close the
            # welcome, so not over that. Twice: a prompt may take the first.
            # Then look again, for a screenshot without the overview.
            if [ "$seen" = " " ] && [ "$SCREEN" != welcome-tour ] && (( !closed )); then
                monitor "sendkey esc"
                sleep 1
                monitor "sendkey esc"
                sleep 1
                closed=1
                continue
            fi
            record "$SCREEN"
            seen+="$SCREEN "
            last=$SCREEN
            same=0
        fi
        case "$SCREEN" in
            welcome-tour) key=esc ;;
            privacy) key=alt-n ;;
            *) key=alt-s ;;
        esac
        monitor "sendkey $key"
    done
    for page in online-accounts ai-assistant; do
        [[ "$seen" == *" $page "* ]] || die "$page never appeared at first login"
    done
    (( clear >= 10 )) || die "the first login did not end on the desktop"
    record first-login-done
}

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
            n=$((10#$n))
            first_login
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
