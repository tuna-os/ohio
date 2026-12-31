# shellcheck shell=bash
# The locked login keyring's prompt, which automatic login leaves behind: sourced
# by desktop-fastfetch-proof.sh and first-login-proof.sh. The caller sets WORK,
# MONITOR and PASSWORD and defines monitor() to write to the QEMU monitor.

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
    keyring_prompt_up "${1:?}" || return 0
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
