#!/usr/bin/bash
# Record a first login (#679) on the installed VM that auto-logs in with Tuna
# Setup (tuna-setup-proof-prepare.sh): skip every page, close the welcome with
# Escape, reboot. A screenshot of each screen goes to <out_dir>. Fails unless
# Online Accounts and AI Assistant each show once, the welcome offers only the
# tour and stays closed, and no agent or account was set.
#
#   first-login-proof.sh <ssh_port> <monitor_socket> <user> <password> <out_dir>
set -euo pipefail

PORT=${1:?}; MONITOR=${2:?}; USER_NAME=${3:?}; PASSWORD=${4:?}; OUT=${5:?}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SSH=(sshpass -p "$PASSWORD" ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null
     -o LogLevel=ERROR -o ConnectTimeout=5 -p "$PORT" "${USER_NAME}@127.0.0.1")
mkdir -p "$OUT"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
n=0

monitor() {
    local prefix=""
    test -w "$MONITOR" || prefix=sudo
    echo "$1" | timeout 20 $prefix socat - "UNIX-CONNECT:${MONITOR}" >/dev/null
}

# shellcheck source=scripts/keyring-prompt.sh
. "$HERE/keyring-prompt.sh"

# Screendump and read it: sets TEXT and SCREEN, the name of what is up, empty
# when no title is read. A keyring prompt covers whatever is under it, so it is
# cleared first; PROMPTS counts them.
PROMPTS=0
look() {
    local tries=0 entry
    while :; do
        rm -f "$WORK/shot.ppm"
        monitor "screendump $WORK/shot.ppm"
        sleep 2
        [ -r "$WORK/shot.ppm" ] || sudo chown "$(id -u):$(id -g)" "$WORK/shot.ppm"
        keyring_prompt_up "$WORK/shot.ppm" || break
        [ "$tries" -lt 9 ] || die "the keyring prompt stays up"
        # One action per screendump: a key sent after the prompt has closed
        # reaches what is under it, and Escape closes the welcome.
        if [ "$KEYRING_TYPED" = 1 ] && (( tries % 2 == 0 )); then
            click_cancel
        else
            dismiss_keyring_prompt "$WORK/shot.ppm"
        fi
        tries=$((tries + 1))
        PROMPTS=$((PROMPTS + 1))
        sleep 5
    done
    # keyring.txt is the thresholded copy's text: tesseract reads nothing from a
    # dark shell dialog, such as the welcome, without it.
    TEXT=$(convert "$WORK/shot.ppm" -colorspace Gray -resize 200% png:- | tesseract - - --psm 11 2>/dev/null || true)
    TEXT+=$'\n'$(cat "$WORK/keyring.txt")
    SCREEN=""
    for entry in "take tour:welcome" "ai assistant:ai-assistant" \
        "online accounts:online-accounts" "your phone:phone" "tailscale:tailscale" \
        "setup complete:setup-complete" "privacy:privacy"; do
        if grep -qi "${entry%:*}" <<< "$TEXT"; then
            SCREEN=${entry#*:}
            return 0
        fi
    done
}

save() {
    n=$((n + 1))
    convert "$WORK/shot.ppm" "$OUT/$(printf '%02d' "$n")-$1.png"
    echo "recorded: $1"
}

die() {
    echo "FAIL: $*" >&2
    [ ! -s "$WORK/shot.ppm" ] || save failure
    exit 1
}

# press <key>: send it and wait for another titled screen. A frame with no title
# (a page slide, the bare desktop before the welcome) is not one yet.
press() {
    local before=$SCREEN prompts=$PROMPTS
    monitor "sendkey $1"
    for _ in $(seq 1 30); do
        look
        [ -n "$SCREEN" ] || continue
        [ "$SCREEN" = "$before" ] || return 0
        # A keyring prompt that came up just now may have taken the key.
        [ "$PROMPTS" = "$prompts" ] || { prompts=$PROMPTS; monitor "sendkey $1"; }
    done
    SCREEN=$before # the page not left, also when the last frame had no title
    return 1
}

# Escape the welcome. It is closed after three looks in a row with no title:
# one missed read is not a closed window.
close_welcome() {
    local clear=0 prompts=$PROMPTS
    monitor "sendkey esc"
    for _ in $(seq 1 30); do
        look
        if [ -z "$SCREEN" ]; then
            clear=$((clear + 1))
            [ "$clear" -lt 3 ] || return 0
            continue
        fi
        clear=0
        if [ "$SCREEN" = welcome ] && [ "$PROMPTS" != "$prompts" ]; then
            prompts=$PROMPTS
            monitor "sendkey esc"
        fi
    done
    return 1
}

for _ in $(seq 1 90); do
    look
    [ -z "$SCREEN" ] || break
done
seen=" "
while [ "$SCREEN" != welcome ]; do
    case "$SCREEN" in
        "") die "no Initial Setup page and no welcome on screen" ;;
        *)
            [[ "$seen" != *" $SCREEN "* ]] || die "$SCREEN was offered twice"
            seen+="$SCREEN "
            save "$SCREEN"
            key=alt-s
            [ "$SCREEN" != privacy ] || key=alt-n
            # "Start Using" may only take Enter.
            press "$key" || { [ "$SCREEN" = setup-complete ] && press ret; } ||
                die "$key did not leave $SCREEN" ;;
    esac
done
for page in online-accounts ai-assistant; do
    [[ "$seen" == *" $page "* ]] || die "$page was never offered"
done

save welcome
! grep -qiE 'online accounts|ai assistant|agent|sign in' <<< "$TEXT" || die "the welcome asks about accounts or agents"
close_welcome || die "Escape did not close the welcome"
save welcome-closed

agent=$("${SSH[@]}" gsettings get org.tuna.shell default-agent)
[ "$agent" = "''" ] || die "default-agent is $agent after skipping"
accounts=$("${SSH[@]}" "cat .config/goa-1.0/accounts.conf 2>/dev/null | grep -c '^\[Account' || true")
[ "$accounts" = 0 ] || die "$accounts online account(s) after skipping"

boot=$("${SSH[@]}" cat /proc/sys/kernel/random/boot_id)
"${SSH[@]}" sudo -n systemctl reboot --check-inhibitors=no || true
for _ in $(seq 1 90); do
    sleep 5
    new=$("${SSH[@]}" cat /proc/sys/kernel/random/boot_id 2>/dev/null) || continue
    [ "$new" = "$boot" ] || break
done
[ "${new:-$boot}" != "$boot" ] || die "the VM did not come back from the reboot"
for _ in $(seq 1 60); do
    ! "${SSH[@]}" pgrep -x runa-tuna >/dev/null || break
    sleep 5
done
"${SSH[@]}" pgrep -x runa-tuna >/dev/null || die "no desktop at the next login"
sleep 60 # time for a welcome or setup window that should not come
KEYRING_TYPED=0 # the new boot's keyring is locked again
for _ in 1 2 3; do
    look
    [ -z "$SCREEN" ] || die "$SCREEN is back at the next login"
    sleep 5
done
save next-login
