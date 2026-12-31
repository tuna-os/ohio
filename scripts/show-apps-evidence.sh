#!/usr/bin/bash
# Evidence for the dock's Show Apps icon on the installed system
# (tuna-os/tuna-desktop#3727), written to <out_dir>:
#
#   show-apps-evidence.sh <ssh_port> <monitor_socket> <user> <password> \
#       <out_dir> <boot_screenshot>
#
#   show-apps-rest.png      the screen with the pointer away from the dock
#   show-apps-hover.png     the screen with the pointer over Show Apps
#   show-apps-evidence.log  session, shell, image, renderer, Mesa, icon theme
#                           and Runa's log
#
# OHIO_PAYLOAD_REF_FILE names the file in which iso-sd-boot recorded the
# published image it put on the ISO; its revision is looked up from the host.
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
    if screendump "${WORK}/rest.ppm"; then
        timeout 60 convert "${WORK}/rest.ppm" "$OUT_DIR/show-apps-rest.png" || warn "could not convert the rest frame"
    else
        warn "no screendump at rest"
    fi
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

# The installed image was squashed into the ISO and never pushed, so its own
# digest is in no registry: ask for the payload the ISO was built from.
payload() {
    local ref revision error="${WORK}/revision.err"
    echo >>"$LOG"
    log "== Published payload"
    ref=$(tr -d '[:space:]' 2>/dev/null <"${OHIO_PAYLOAD_REF_FILE:-}")
    [[ "$ref" == *@sha256:* ]] || { warn "no pinned payload reference: image revision unknown"; return; }
    log "payload: $ref"
    # As root, like iso.justfile: the job's registry login is root's, and skopeo
    # fails on an auth.json it cannot read.
    revision=$(timeout 90 sudo -n skopeo inspect --no-tags "docker://$ref" 2>"$error" |
        python3 -c 'import json, sys; print(json.load(sys.stdin)["Labels"]["org.opencontainers.image.revision"])' 2>>"$error") || {
        cat "$error" >>"$LOG"
        # The first line is the cause; python's traceback may follow it.
        warn "no revision label read from the payload: $(head -n 1 "$error")"
        return
    }
    log "org.opencontainers.image.revision: $revision"
    log "Runa and Rune revisions: the image does not expose them; see https://github.com/tuna-os/ohio/blob/${revision}/elements/tuna/runa.bst"
}

# guest_failed <status>: name the failed steps or, when ssh or the guest shell
# gave up before any of them, the last thing it said.
guest_failed() {
    local why
    why=$(grep -o '^(failed: [^)]*)' "$LOG" | tr '\n' ' ')
    [ -n "$why" ] || why="exit $1: $(tail -n 1 "$LOG")"
    warn "could not collect everything from the installed system: $why"
}

hover
payload

# Older payloads must do too, so nothing here needs more than they have, and
# runa-tuna is not run: an old one starts a second shell for --version.
# shellcheck disable=SC2016 # expanded by the guest shell
timeout 150 "${SSH[@]}" 'bash -s' >>"$LOG" 2>&1 <<'GUEST' || guest_failed $?
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
failed=0
section() { echo; echo "== $*"; }
run() { timeout 20 "$@" </dev/null 2>&1 || { echo "(failed: $1)"; failed=1; }; }
# files <find tests>: the matching files under /usr. find fails on a directory
# that is missing or closed to the user, so only finding nothing is a failure.
files() {
    local found
    found=$(timeout 30 find /usr/lib /usr/share '(' "$@" ')' </dev/null 2>/dev/null)
    [ -n "$found" ] && echo "$found" || { echo "(failed: find $*)"; failed=1; }
}

section "Photographed session"
for s in $(timeout 20 loginctl list-sessions --no-legend </dev/null | awk '{print $1}'); do
    run loginctl show-session "$s" -p Name -p Type -p Class -p State -p Desktop
done
timeout 20 systemctl --user show-environment </dev/null 2>&1 |
    grep -E '^(DESKTOP_SESSION|XDG_SESSION_DESKTOP|XDG_CURRENT_DESKTOP|TUNA_SHELL_BIN)='
for name in runa-tuna tuna-shell-gtk; do
    found=$(timeout 20 pgrep -a -x "$name" </dev/null) && echo "shell: $found"
done
timeout 20 pgrep -x runa-tuna </dev/null >/dev/null ||
    echo "runa-tuna is NOT running: the frames do not show Runa"

section "Booted image"
timeout 90 python3 - <<'PY' 2>&1 || { echo "(failed: image metadata)"; failed=1; }
import json
import subprocess

status = subprocess.run(["sudo", "-n", "bootc", "status", "--json"],
                        capture_output=True, text=True, timeout=30, check=True).stdout
booted = json.loads(status)["status"]["booted"]["image"]
print("image:", booted["image"]["image"])
print("digest of the locally prepared image:", booted["imageDigest"])
PY
run cat /usr/lib/os-release

section "Runa binary"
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
fi
files -path '*/vulkan/icd.d/*.json'

section "GPU and DRM driver"
for card in /sys/class/drm/card[0-9]; do echo "$card: $(readlink -f "$card/device/driver")"; done
timeout 30 sudo -n journalctl -b -k --no-pager -o cat </dev/null 2>&1 | grep -iE 'virtio.*(gpu|drm)|\[drm\]'

section "Mesa version"
files -name 'libgallium*.so' -o -name 'libvulkan_*.so'

section "Icon theme"
run gsettings get org.gnome.desktop.interface icon-theme

section "Runa journal"
timeout 40 sudo -n journalctl -b --no-pager -o short-monotonic </dev/null 2>&1 |
    grep -iE 'runa|rune|mesa|lavapipe|llvmpipe|vulkan|wgpu|adapter|renderer' | tail -n 300
exit "$failed"
GUEST
! grep -q '^runa-tuna is NOT running' "$LOG" || warn "runa-tuna is not running: the frames do not show Runa"
echo "Show Apps evidence: $LOG"
