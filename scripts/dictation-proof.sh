#!/usr/bin/bash
# Dictation proof (#715) on the installed system that plain-test-qemu left
# running with DESKTOP_PROOF=1, as its first boot left it. In order:
#
#   - org.tuna.dictation enabled is true in the user's session;
#   - the first-boot preinstall has installed Hex (this script never does);
#   - Hex has downloaded its speech model (several hundred MB);
#   - a PipeWire null sink and a virtual source on it are the default
#     microphone (the VM's sound card has only an output), and Hex listens;
#   - a text field has the focus; F9, sent through the QEMU monitor, makes Hex
#     record; the image's Piper voice speaks a sentence into the sink; F9 again,
#     and the field has the sentence's main words.
#
# Each check has its own bounded wait and its own PASS or FAIL line, and the
# first failure ends the run (tuna-desktop docs/dictation.md).
#
#   dictation-proof.sh <ssh_port> <monitor_socket> <user> <password> <out_dir>
#
# Leaves the log, the status, screenshots and what the microphone heard in
# <out_dir>; a failure adds the journal, the Flatpaks and the audio graph.
# Needs sshpass, socat, imagemagick and python3 on the host.
set -euo pipefail

PORT=${1:?}; MONITOR=${2:?}; USER_NAME=${3:?}; PASSWORD=${4:?}; OUT=${5:?}
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password
      -o ServerAliveInterval=5 -o ServerAliveCountMax=6)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
HEX=io.github.anomalyco.Hex
SENTENCE='The quick brown fox jumps over the lazy dog.'
WORDS='quick brown fox jumps lazy dog'
WORDS_NEEDED=4
# In the guest, relative to the user's home.
DIR=.local/share/dictation-proof
LOG="$OUT/dictation-proof.log"
mkdir -p "$OUT"
: > "$LOG"
WORK=$(mktemp -d)

# The session's environment: its bus, its locale (spd-say asks for that
# language) and its Wayland socket. Expanded by the guest shell, not here.
# shellcheck disable=SC2016
SESSION_ENV='export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
unset LANG LC_ALL LC_MESSAGES
for var in $(systemctl --user show-environment | grep -E "^(LANG|LC_ALL|LC_MESSAGES)="); do export "$var"; done
WAYLAND_DISPLAY=$(systemctl --user show-environment | sed -n "s/^WAYLAND_DISPLAY=//p")
[ -n "$WAYLAND_DISPLAY" ] || exit 1
export WAYLAND_DISPLAY'

say() { echo "$*" | tee -a "$LOG"; }
pass() { say "  PASS: $*"; }
die() { say "  FAIL: $*"; exit 1; }

# In the user's session.
session() { timeout 60 "${SSH[@]}" "${SESSION_ENV}
$1"; }

# wait_for <tries> <seconds between them> <command...>
wait_for() {
    local tries=$1 pause=$2 i
    shift 2
    for (( i = 0; i < tries; i++ )); do
        "$@" && return 0
        sleep "$pause"
    done
    return 1
}

monitor() {
    local prefix=""
    test -w "$MONITOR" || prefix=sudo
    echo "$1" | $prefix socat - "UNIX-CONNECT:${MONITOR}" >/dev/null
}

# A missing screenshot must not decide the proof.
screenshot() {  # screenshot <name.png>
    rm -f "$WORK/shot.ppm"
    monitor "screendump $WORK/shot.ppm" || true
    sleep 2
    # In CI QEMU runs under sudo, so the dump belongs to root.
    [ -r "$WORK/shot.ppm" ] || sudo chown "$(id -u):$(id -g)" "$WORK/shot.ppm" || true
    convert "$WORK/shot.ppm" "$OUT/$1" || say "no screenshot $1"
}

hex_status() { session "flatpak run $HEX status --json" 2>/dev/null || true; }

# Saves the status, and logs it when it changes, so the real field names can be
# checked against what this script reads.
last_status=
read_status() {
    local status
    status=$(hex_status)
    printf '%s\n' "$status" > "$OUT/hex-status.json"
    if [ "$status" != "$last_status" ]; then
        say "  hex status: $status"
        last_status=$status
    fi
}

# The fields tuna-dictation-engine reads (tuna-desktop crates/dictation/src/hex.rs).
status_is() {  # status_is <model|listening>
    python3 -c '
import json, sys
try:
    status = json.load(open(sys.argv[1]))
    if sys.argv[2] == "model":
        ok = status["model"]["installed"] is True
    else:
        listener = status["listener"]
        ok = listener["running"] is True and not str(listener.get("status", "")).startswith(
            ("Enabling", "Disabling", "Disabled", "No microphone"))
except (ValueError, KeyError, TypeError):
    ok = False
sys.exit(0 if ok else 1)
' "$OUT/hex-status.json" "$1"
}

# The id of the PipeWire node with this name.
node_id() {
    session pw-dump | python3 -c '
import json, sys
for obj in json.load(sys.stdin):
    if ((obj.get("info") or {}).get("props") or {}).get("node.name") == sys.argv[1]:
        print(obj["id"])
        break
' "$1"
}

# Something records from the virtual microphone.
hex_records() {
    session pw-dump | python3 -c '
import json, sys
graph = json.load(sys.stdin)
info = {obj["id"]: obj.get("info") or {} for obj in graph}
props = {i: v.get("props") or {} for i, v in info.items()}
mic = [i for i, p in props.items() if p.get("node.name") == "ohio-mic"]
for obj in graph:
    link = info[obj["id"]]
    if link.get("output-node-id") in mic:
        reader = props.get(link.get("input-node-id"), {})
        if reader.get("media.class") == "Stream/Input/Audio":
            print(reader.get("application.name") or reader.get("node.name"))
            sys.exit(0)
sys.exit(1)
' >> "$LOG"
}

finish() {
    local status=$? fails
    trap - EXIT
    set +e
    if [ "$status" != 0 ]; then
        screenshot failure.png
        hex_status > "$OUT/hex-status.json"
        # The engine and Runa log to the user's journal.
        session 'journalctl --user -b --no-pager -o short-monotonic' > "$OUT/journal.log" 2>&1
        timeout 60 "${SSH[@]}" 'sudo -n journalctl -b --no-pager -o short-monotonic -u flatpak-preinstall' \
            > "$OUT/flatpak-preinstall.log" 2>&1
        session 'flatpak list --columns=application,branch,origin,installation' > "$OUT/flatpak-list.log" 2>&1
        session pw-dump > "$OUT/pw-dump.json" 2>&1
        session 'wpctl status' > "$OUT/wpctl-status.log" 2>&1
    fi
    session "systemctl --user stop ohio-e2e-field ohio-e2e-mic; rm -rf \$HOME/$DIR" >/dev/null 2>&1
    rm -rf "$WORK"
    if [ "$status" != 0 ]; then
        fails=$(sed -n 's/^  FAIL: //p' "$LOG" | tail -n 1)
        fails=${fails:-exit $status, see the log}
        echo "::error title=Dictation proof::${fails//%/%25}"
        exit 1
    fi
    echo "::notice::dictation proof passed: F9 typed what was said"
}
trap finish EXIT

say "Wait for the desktop session"
wait_for 60 5 session true 2>/dev/null || die "the desktop session is up"

say "Dictation setting"
enabled=$(session 'gsettings get org.tuna.dictation enabled') || enabled="unreadable"
[ "$enabled" = true ] || die "dictation is enabled (org.tuna.dictation enabled is $enabled)"
pass "dictation is enabled"

say "Hex from the first-boot preinstall (up to 10 minutes)"
wait_for 60 10 session "flatpak info $HEX >/dev/null 2>&1" ||
    die "Hex is installed by the first-boot preinstall"
pass "Hex is installed by the first-boot preinstall"

say "Hex's speech model (up to 15 minutes)"
model_ready() { read_status; status_is model; }
wait_for 90 10 model_ready || die "Hex's speech model is downloaded"
pass "Hex's speech model is downloaded"

say "Virtual microphone"
session "pw-cli create-node adapter '{ factory.name=support.null-audio-sink node.name=ohio-mic-sink media.class=Audio/Sink object.linger=true audio.position=[FL,FR] }'
systemd-run --user --collect -q --unit=ohio-e2e-mic pw-loopback \
    --capture-props='{ stream.capture.sink=true target.object=ohio-mic-sink }' \
    --playback-props='{ media.class=Audio/Source node.name=ohio-mic node.description=ohio-mic }'" >> "$LOG" 2>&1 ||
    die "the virtual microphone is the default source (could not create it)"
default_mic() {
    local sink source
    sink=$(node_id ohio-mic-sink) && source=$(node_id ohio-mic) && [ -n "$sink" ] && [ -n "$source" ] &&
        session "wpctl set-default $sink && wpctl set-default $source &&
            wpctl inspect @DEFAULT_AUDIO_SOURCE@ | grep -q ohio-mic" >/dev/null
}
wait_for 15 2 default_mic || die "the virtual microphone is the default source"
pass "the virtual microphone is the default source"
hex_listens() { read_status; status_is listening; }
wait_for 36 5 hex_listens || die "Hex is listening"
pass "Hex is listening"

say "Text field"
timeout 60 "${SSH[@]}" "mkdir -p $DIR && cat > $DIR/field.py" <<'APP'
"""A focused text field that writes what it holds to DIR/text."""
import pathlib
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

out = pathlib.Path(sys.argv[1])


def activate(app):
    entry = Gtk.Entry()
    entry.connect("changed", lambda e: (out / "text").write_text(e.get_text()))
    window = Gtk.ApplicationWindow(application=app, title="Dictation Proof",
                                   default_width=800, child=entry)

    def report_focus():
        if window.is_active() and window.get_focus() is not None:
            (out / "focused").touch()
            return GLib.SOURCE_REMOVE
        entry.grab_focus()
        return GLib.SOURCE_CONTINUE

    window.present()
    GLib.timeout_add(500, report_focus)


app = Gtk.Application(application_id="org.tunaos.DictationProof")
app.connect("activate", activate)
app.run([])
APP
session "rm -f \$HOME/$DIR/text \$HOME/$DIR/focused
systemd-run --user --collect -q --unit=ohio-e2e-field -E WAYLAND_DISPLAY=\"\$WAYLAND_DISPLAY\" \
    /usr/bin/python3 \$HOME/$DIR/field.py \$HOME/$DIR" >> "$LOG" 2>&1 ||
    die "the text field has focus (could not start it)"
wait_for 30 2 session "test -e \$HOME/$DIR/focused" || die "the text field has focus"
pass "the text field has focus"

say "Dictate"
sleep 3
monitor "sendkey f9"
wait_for 30 2 hex_records || die "Hex is recording (nothing records from the microphone after F9)"
# The stream is there before the first samples are.
sleep 3
read_status
pass "Hex is recording"
screenshot recording.png
# The default sink is the microphone's, and Speech Dispatcher speaks with the
# image's Piper voice. Keep what the microphone heard.
session "rm -f /var/tmp/dictation-mic.wav
    pw-record --target ohio-mic /var/tmp/dictation-mic.wav & rec=\$!
    sleep 1
    spd-say -w -l en '$SENTENCE'
    sleep 1
    kill -INT \$rec; wait \$rec || true" >> "$LOG" 2>&1 || say "  could not speak the sentence"
monitor "sendkey f9"

text=
has_words() {
    local word found=0
    text=$(session "cat \$HOME/$DIR/text" 2>/dev/null || true)
    for word in $WORDS; do
        if grep -qiw -- "$word" <<< "$text"; then found=$((found + 1)); fi
    done
    [ "$found" -ge "$WORDS_NEEDED" ]
}
# Hex gets 120 seconds for the transcript.
typed=1
wait_for 75 2 has_words || typed=
timeout 60 "${SSH[@]}" cat /var/tmp/dictation-mic.wav > "$OUT/dictation-mic.wav" 2>/dev/null || true
screenshot typed.png
[ -n "$typed" ] || die "the text field has the sentence (it has: '$text')"
pass "the text field has the sentence (it has: '$text')"
