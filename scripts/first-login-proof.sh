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
SSH=(sshpass -p "$PASSWORD" ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null
     -o LogLevel=ERROR -o ConnectTimeout=5 -p "$PORT" "${USER_NAME}@127.0.0.1")
mkdir -p "$OUT"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
n=0

monitor() {
    local prefix=""
    test -w "$MONITOR" || prefix=sudo
    echo "$1" | $prefix socat - "UNIX-CONNECT:${MONITOR}" >/dev/null
}

# Screendump and read it: sets TEXT and SCREEN, the name of what is up.
look() {
    rm -f "$WORK/shot.ppm"
    monitor "screendump $WORK/shot.ppm"
    sleep 2
    [ -r "$WORK/shot.ppm" ] || sudo chown "$(id -u):$(id -g)" "$WORK/shot.ppm"
    TEXT=$(convert "$WORK/shot.ppm" -colorspace Gray -resize 200% png:- | tesseract - - --psm 11 2>/dev/null || true)
    local entry
    SCREEN=""
    for entry in "take tour:welcome" "keyring:keyring" "ai assistant:ai-assistant" \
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

# press <key>: send it and wait for another screen.
press() {
    local before=$SCREEN
    monitor "sendkey $1"
    for _ in $(seq 1 15); do
        look
        [ "$SCREEN" = "$before" ] || return 0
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
        keyring) press esc || die "the keyring prompt stays up" ;;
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
press esc || die "Escape did not close the welcome"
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
    ! "${SSH[@]}" pgrep -f tuna-shell >/dev/null || break
    sleep 5
done
"${SSH[@]}" pgrep -f tuna-shell >/dev/null || die "no desktop at the next login"
sleep 60 # time for a welcome or setup window that should not come
look
[ -z "$SCREEN" ] || die "$SCREEN is back at the next login"
save next-login
