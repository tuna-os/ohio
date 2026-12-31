#!/usr/bin/bash
# Record a first login (#679) on the installed VM that auto-logs in with Tuna
# Setup (tuna-setup-proof-prepare.sh): close the startup overview, skip every
# page, close the welcome with Escape, reboot. A screenshot of each screen goes
# to <out_dir>. Fails unless Online Accounts and AI Assistant each show once,
# the welcome offers only the tour and stays closed, and no agent or account
# was set.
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

# What the guest says about its windows (has-focus), processes and image, for
# the job output. Best effort: the VM may be what failed. The compositor lists
# its windows here only because tuna-setup-proof-prepare.sh allows it, on one
# long line, so that is folded rather than cut.
guest_report() {
    echo "== guest at the failure"
    timeout 60 "${SSH[@]}" 'gdbus call --session --timeout 10 --dest org.gnome.Shell.Introspect \
            --object-path /org/gnome/Shell/Introspect \
            --method org.gnome.Shell.Introspect.GetWindows 2>&1 | fold -w 300 | head -n 40
        ps -eo pid,user,stat,args | grep -E "tuna|runa|initial-setup|keyring|gcr" | grep -v grep |
            cut -c1-300 | head -n 30
        sudo -n bootc status 2>&1 | head -n 30' 2>&1 || true
}

die() {
    echo "FAIL: $*" >&2
    [ ! -s "$WORK/shot.ppm" ] || save failure
    guest_report >&2
    exit 1
}

# send <key>...: the keys of one action. A keyring prompt between two of them
# took the first, so look for one there and start over: the Enter after a Tab
# could close it unseen.
send() {
    local key prompts
    for _ in 1 2 3; do
        prompts=$PROMPTS
        for key in "$@"; do
            [ "$key" = "$1" ] || { look; [ "$PROMPTS" = "$prompts" ] || continue 2; }
            monitor "sendkey $key"
        done
        return 0
    done
}

# press <key>...: send them and wait for another titled screen. A frame with no
# title (a page slide, the bare desktop before the welcome) is not one yet.
press() {
    local before=$SCREEN prompts=$PROMPTS
    send "$@"
    for _ in $(seq 1 30); do
        look
        [ -n "$SCREEN" ] || continue
        [ "$SCREEN" = "$before" ] || return 0
        # A keyring prompt that came up just now may have taken the keys.
        [ "$PROMPTS" = "$prompts" ] || { prompts=$PROMPTS; send "$@"; }
    done
    SCREEN=$before # the page not left, also when the last frame had no title
    return 1
}

# Every login starts in the overview (files/dconf/09-tuna-dock), which has the
# keyboard, so a setup window behind it gets no key and may be too small to
# read. Escape closes it; it would also close the welcome, so not over that.
# tuna-desktop closes the overview only for org.gnome.InitialSetup
# (welcome_rules.rs), not for Tuna Setup (org.tunaos.Setup): remove this once it
# does so for Tuna Setup too.
close_overview() {
    # Twice: a keyring prompt that came up just now takes the first Escape, and
    # may close on it unseen. Tuna Setup ignores the other one.
    for _ in 1 2; do
        [ "$SCREEN" != welcome ] || return 0
        monitor "sendkey esc"
        look
    done
}

# wait_for_desktop <which login>
wait_for_desktop() {
    for _ in $(seq 1 60); do
        ! "${SSH[@]}" pgrep -x runa-tuna >/dev/null || break
        sleep 5
    done
    "${SSH[@]}" pgrep -x runa-tuna >/dev/null || die "no desktop at the $1 login"
    sleep 60 # time for the overview, and for a welcome or setup window
}

# Escape the welcome. It is closed after three looks in a row with no title:
# one missed read is not a closed window.
close_welcome() {
    local clear=0 prompts=$PROMPTS i
    monitor "sendkey esc"
    for i in $(seq 1 30); do
        look
        if [ -z "$SCREEN" ]; then
            clear=$((clear + 1))
            [ "$clear" -lt 3 ] || return 0
            continue
        fi
        clear=0
        # Once more after a while: a prompt may have closed on the Escape unseen.
        if [ "$SCREEN" = welcome ] && { [ "$PROMPTS" != "$prompts" ] || [ "$i" = 10 ]; }; then
            prompts=$PROMPTS
            monitor "sendkey esc"
        fi
    done
    return 1
}

wait_for_desktop first
look
save login
close_overview
for _ in $(seq 1 90); do
    [ -z "$SCREEN" ] || break
    look
done
seen=" "
while [ "$SCREEN" != welcome ]; do
    case "$SCREEN" in
        "") die "no Initial Setup page and no welcome on screen" ;;
        *)
            [[ "$seen" != *" $SCREEN "* ]] || die "$SCREEN was offered twice"
            seen+="$SCREEN "
            save "$SCREEN"
            case "$SCREEN" in
                privacy) keys=(alt-n) ;;
                # "Start Using" has no shortcut and is not focused: Tab to it.
                setup-complete) keys=(tab ret) ;;
                *) keys=(alt-s) ;;
            esac
            if ! press "${keys[@]}"; then
                # Tuna Setup before rune-adwaita #19 drew both and had no Alt+N
                # or Alt+S: that image has to be rebuilt, not clicked through.
                why=""
                if grep -qw Next <<< "$TEXT" && grep -qw Skip <<< "$TEXT"; then
                    why=": the page offers both Next and Skip, so this image's Tuna Setup predates its keyboard shortcuts"
                fi
                die "${keys[*]} did not leave $SCREEN$why"
            fi ;;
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
wait_for_desktop next
KEYRING_TYPED=0 # the new boot's keyring is locked again
look
[ -z "$SCREEN" ] || die "$SCREEN is back at the next login"
close_overview # a setup window that came back is behind it
for _ in 1 2 3; do
    [ -z "$SCREEN" ] || die "$SCREEN is back at the next login"
    sleep 5
    look
done
[ -z "$SCREEN" ] || die "$SCREEN is back at the next login"
save next-login
