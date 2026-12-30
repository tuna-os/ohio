#!/usr/bin/bash
# Evidence for the dock's Show Apps icon on the installed system
# (tuna-os/tuna-desktop#3727), written to <out_dir>:
#
#   show-apps-evidence.sh <ssh_port> <monitor_socket> <user> <password> \
#       <out_dir> <boot_screenshot>
#
#   show-apps-hover.png     the screen with the pointer over Show Apps
#   show-apps-evidence.log  image, renderer, Mesa, icon theme and Runa's log
#
# The pointer moves through absolute events to the VM's USB tablet, over the
# QMP socket at <monitor_socket>.qmp (plain-test-qemu in iso.justfile).
# Best effort: every step is bounded, and a failed one only warns.
set -uo pipefail

PORT=${1:?}; MONITOR=${2:?}; USER_NAME=${3:?}; PASSWORD=${4:?}; OUT_DIR=${5:?}; BOOT_SHOT=${6:?}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
LOG="$OUT_DIR/show-apps-evidence.log"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$OUT_DIR"
: >"$LOG"

log() { echo "$*" | tee -a "$LOG"; }
warn() { echo "::warning::Show Apps evidence: $*"; echo "warning: $*" >>"$LOG"; }

# In CI QEMU runs under sudo, so its sockets and dumps belong to root.
to_socket() {
    local socket=$1 prefix=""
    shift
    test -w "$socket" || prefix=sudo
    timeout 20 $prefix socat "$@" - "UNIX-CONNECT:${socket}"
}

screendump() {
    echo "sendkey ctrl" | to_socket "$MONITOR" >/dev/null || return 1
    echo "screendump $1" | to_socket "$MONITOR" >/dev/null || return 1
    sleep 2
    [ -r "$1" ] || timeout 10 sudo chown "$(id -u):$(id -g)" "$1"
    [ -s "$1" ]
}

# move <x> <y>: the pointer to that pixel of the WIDTH x HEIGHT screen.
move() {
    local reply
    reply=$(printf '%s\n' '{"execute": "qmp_capabilities"}' \
        "{\"execute\": \"input-send-event\", \"arguments\": {\"events\": [{\"type\": \"abs\", \"data\": {\"axis\": \"x\", \"value\": $(($1 * 32767 / (WIDTH - 1)))}}, {\"type\": \"abs\", \"data\": {\"axis\": \"y\", \"value\": $(($2 * 32767 / (HEIGHT - 1)))}}]}}" |
        to_socket "${MONITOR}.qmp" -t2) || return 1
    [[ "$reply" == *'"return"'* && "$reply" != *'"error"'* ]]
}

hover() {
    local x y how target_x target_y changed
    read -r WIDTH HEIGHT x y how < <(timeout 60 python3 "$HERE/check_show_apps_icon.py" --locate "$BOOT_SHOT")
    [ -n "${how:-}" ] || { warn "could not read the boot screenshot: no hovered frame"; return; }
    log "Show Apps button at ${x},${y} of ${WIDTH}x${HEIGHT}: ${how}"
    # Beside the dots, so that the cursor does not cover them.
    target_x=$((x + 18)); target_y=$((y + 18))
    # The frame to compare with, with the pointer away from the dock.
    move $((WIDTH - 2)) $((HEIGHT / 2)) || warn "could not move the pointer (no QMP socket or tablet?)"
    sleep 2
    screendump "${WORK}/rest.ppm" || warn "no screendump at rest"
    # Two moves, so that the button sees the pointer arrive.
    { move $((target_x - 4)) $((target_y - 4)) && move "$target_x" "$target_y"; } ||
        warn "could not move the pointer onto the button"
    sleep 2
    if screendump "${WORK}/hover.ppm"; then
        timeout 60 convert "${WORK}/hover.ppm" "$OUT_DIR/show-apps-hover.png" || warn "could not convert the hovered frame"
        changed=$(timeout 60 python3 "$HERE/check_show_apps_icon.py" --changed \
            "${WORK}/rest.ppm" "${WORK}/hover.ppm" "$x" "$y") || changed=0
        # The cursor alone changes far less of the button than its highlight.
        if [ "$changed" -ge 25 ]; then
            log "pointer landed on the button: yes (${changed}% of it changed)"
        else
            log "pointer landed on the button: not confirmed (${changed}% of it changed); look at show-apps-hover.png"
        fi
    else
        warn "no hovered screendump"
    fi
    move $((WIDTH - 2)) $((HEIGHT / 2)) || warn "could not move the pointer away"
}

hover

# Older payloads must do too, so nothing here needs more than they have, and
# runa-tuna is not run: an old one starts a second shell for --version.
# shellcheck disable=SC2016 # expanded by the guest shell
timeout 150 "${SSH[@]}" 'bash -s' >>"$LOG" 2>&1 <<'GUEST' || warn "could not collect everything from the installed system"
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
failed=0
section() { echo; echo "== $*"; }
run() { timeout 20 "$@" </dev/null 2>&1 || { echo "(failed: $1)"; failed=1; }; }

section "Booted image"
timeout 90 python3 - <<'PY' 2>&1 || { echo "(failed: image metadata)"; failed=1; }
import json
import subprocess


def run(*command):
    return subprocess.run(command, capture_output=True, text=True, timeout=30, check=True).stdout


booted = json.loads(run("sudo", "-n", "bootc", "status", "--json"))["status"]["booted"]["image"]
ref, digest = booted["image"]["image"], booted["imageDigest"]
print("image:", ref)
print("digest:", digest)
repository = ref.split("@")[0]
if ":" in repository.rsplit("/", 1)[-1]:
    repository = repository.rsplit(":", 1)[0]
labels = json.loads(run("skopeo", "inspect", "--no-tags", f"docker://{repository}@{digest}"))["Labels"]
print("org.opencontainers.image.revision:", labels.get("org.opencontainers.image.revision", "(no label)"))
PY
run cat /usr/lib/os-release

section "Runa and Rune revisions"
echo "the image does not expose them: read elements/tuna/runa.bst at the ohio revision above"
run sha256sum /usr/bin/runa-tuna

section "Renderer"
pid=$(pgrep -o -x runa-tuna)
if [ -n "$pid" ]; then
    echo "Vulkan and GL drivers mapped by runa-tuna:"
    maps=$(timeout 20 cat "/proc/$pid/maps" </dev/null)
    printf '%s\n' "$maps" | grep -oE '/[^ ]*(libvulkan_|libgallium|_dri\.so)[^ ]*' | sort -u
    case "$maps" in
        *libvulkan_lvp*) echo "lavapipe: mapped (it is the renderer if no other Vulkan driver can use the GPU)" ;;
        *) echo "lavapipe: not mapped" ;;
    esac
    tr '\0' '\n' <"/proc/$pid/environ" | grep -E '^(WGPU|VK_|LIBGL|MESA|GSK|RUNE|RUNA)'
else
    echo "(runa-tuna is not running: lavapipe unknown)"
    failed=1
fi
run ls /usr/share/vulkan/icd.d

section "GPU and DRM driver"
for card in /sys/class/drm/card[0-9]; do echo "$card: $(readlink -f "$card/device/driver")"; done
timeout 30 sudo -n journalctl -b -k --no-pager -o cat </dev/null 2>&1 | grep -iE 'virtio.*(gpu|drm)|\[drm\]'

section "Mesa version"
run find /usr/lib /usr/lib64 -name 'libgallium*.so' -o -name 'libvulkan_*.so'

section "Icon theme"
run gsettings get org.gnome.desktop.interface icon-theme

section "Runa journal"
timeout 40 sudo -n journalctl -b --no-pager -o short-monotonic </dev/null 2>&1 |
    grep -iE 'runa|rune|mesa|lavapipe|llvmpipe|vulkan|wgpu|adapter|renderer' | tail -n 300
exit "$failed"
GUEST
echo "Show Apps evidence: $LOG"
