#!/usr/bin/bash
# Desktop proof, after projectbluefin/utah's E2E harness: on the installed
# system (booted, auto-logged-in to Tuna by desktop-proof-prepare.sh), open a
# terminal on the desktop running fastfetch, screendump it through the QEMU
# monitor, and require tesseract to read fastfetch back
# (scripts/fastfetch-ocr-match.sh).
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

echo "Waiting for SSH on the installed system..."
for _ in $(seq 1 60); do
    "${SSH[@]}" true 2>/dev/null && break
    sleep 5
done
"${SSH[@]}" true

sshpass -p "$PASSWORD" scp "${OPTS[@]}" -P "$PORT" "$HERE/vte_term.py" "${USER_NAME}@127.0.0.1:/var/tmp/vte_term.py"

# The terminal joins the auto-logged-in session through the user manager,
# with the session's Wayland socket.
"${SSH[@]}" 'set -e
    export XDG_RUNTIME_DIR=/run/user/$(id -u)
    # The session exports its socket to the user manager; Tuna names it
    # tuna-nested-<pid> or wayland-<n> depending on how it was started.
    socket=$(systemctl --user show-environment | sed -n "s/^WAYLAND_DISPLAY=//p")
    [ -n "$socket" ] || socket=$(cd "$XDG_RUNTIME_DIR" && ls -t wayland-[0-9] tuna-nested-[0-9]* 2>/dev/null | grep -v "\.lock$" | head -1)
    [ -n "$socket" ] || { echo "no Wayland socket for $(id -un): is the session logged in?" >&2; ls -la "$XDG_RUNTIME_DIR" >&2; exit 1; }
    systemd-run --user --collect --unit=ohio-e2e-fastfetch \
        -E WAYLAND_DISPLAY="$socket" -E XDG_RUNTIME_DIR="$XDG_RUNTIME_DIR" \
        python3 /var/tmp/vte_term.py fastfetch "fastfetch && echo OHIO-E2E-FASTFETCH"'

sleep 15
for attempt in $(seq 1 24); do
    rm -f "${WORK}/shot.ppm"
    monitor "screendump ${WORK}/shot.ppm"
    sleep 2
    # In CI QEMU runs under sudo, so the dump belongs to root.
    [ -r "${WORK}/shot.ppm" ] || sudo chown "$(id -u):$(id -g)" "${WORK}/shot.ppm"
    convert "${WORK}/shot.ppm" "$OUT"
    # tesseract reads identical pixels differently between runs: re-read first.
    for _ in 1 2 3; do
        tesseract "$OUT" stdout 2>/dev/null > "${WORK}/ocr.txt" || true
        if bash "$HERE/fastfetch-ocr-match.sh" "${WORK}/ocr.txt"; then
            echo "fastfetch read back from the desktop (attempt ${attempt})"
            "${SSH[@]}" 'systemctl --user stop ohio-e2e-fastfetch' >/dev/null 2>&1 || true
            exit 0
        fi
    done
    sleep 5
done
echo "fastfetch output was not visible in $OUT; last OCR transcript:" >&2
cat "${WORK}/ocr.txt" >&2
exit 1
