#!/usr/bin/bash
# Speech proof on the installed system (booted and auto-logged-in to Tuna by
# desktop-proof-prepare.sh), run over SSH in the user's session:
#
#   1. spiel-proof.py: Spiel lists voices from both providers the image ships
#      (speech-provider-espeak, speech-provider-piper), picks the default
#      Piper voice for English and speaks with it into a file sink; the
#      captured samples must not be silent.
#   2. Orca keeps Speech Dispatcher as its default speech system, and starts
#      with `--speech-system spiel` using its Spiel backend, without errors.
#
#   spiel-tts-proof.sh <ssh_port> <user> <password> <out_dir>
#
# Leaves spiel-piper.wav, spiel-proof.log and orca-spiel.debug in <out_dir>.
# Needs sshpass and python3 on the host.
set -euo pipefail

PORT=${1:?}; USER_NAME=${2:?}; PASSWORD=${3:?}; OUT=${4:?}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
SCP=(sshpass -p "$PASSWORD" scp "${OPTS[@]}" -P "$PORT")
mkdir -p "$OUT"

echo "Waiting for SSH on the installed system..."
for _ in $(seq 1 60); do
    "${SSH[@]}" true 2>/dev/null && break
    sleep 5
done
"${SSH[@]}" true

"${SCP[@]}" "$HERE/spiel-proof.py" "${USER_NAME}@127.0.0.1:/var/tmp/spiel-proof.py"

# The session's environment: its bus (D-Bus activation starts the providers)
# and, for Orca, its Wayland socket. Expanded by the guest shell, not here.
# shellcheck disable=SC2016
SESSION_ENV='export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
socket=$(systemctl --user show-environment | sed -n "s/^WAYLAND_DISPLAY=//p")
[ -n "$socket" ] || socket=$(cd "$XDG_RUNTIME_DIR" && ls -t wayland-[0-9] tuna-nested-[0-9]* 2>/dev/null | grep -v "\.lock$" | head -1)
[ -n "$socket" ] || { echo "no Wayland socket for $(id -un): is the session logged in?" >&2; exit 1; }
export WAYLAND_DISPLAY=$socket'

echo "== Spiel: providers, voices and the default Piper voice"
status=0
"${SSH[@]}" "set -e; ${SESSION_ENV}
    spiel --list-providers
    python3 /var/tmp/spiel-proof.py --raw /var/tmp/spiel-proof.raw" \
    > "$OUT/spiel-proof.log" 2>&1 || status=$?
grep -v '^voice: org.espeak' "$OUT/spiel-proof.log" || true
if "${SCP[@]}" "${USER_NAME}@127.0.0.1:/var/tmp/spiel-proof.raw" "$OUT/spiel-proof.raw" 2>/dev/null; then
    python3 - "$OUT/spiel-proof.raw" "$OUT/spiel-piper.wav" <<'PY'
import sys, wave
raw = open(sys.argv[1], "rb").read()
with wave.open(sys.argv[2], "wb") as out:
    out.setnchannels(1); out.setsampwidth(2); out.setframerate(22050)
    out.writeframes(raw)
PY
    rm -f "$OUT/spiel-proof.raw"
fi
[ "$status" -eq 0 ] || { echo "Spiel proof failed (exit $status)" >&2; exit 1; }

echo "== Orca: default speech system, and its Spiel backend"
"${SSH[@]}" "set -e; ${SESSION_ENV}
    default=\$(python3 -c 'from gi.repository import Gio
s = Gio.SettingsSchemaSource.get_default().lookup(\"org.gnome.Orca.Speech\", True)
print(s.get_key(\"speech-server-factory\").get_default_value().get_string())')
    echo \"Orca default speech-server-factory: \$default\"
    [ \"\$default\" = speechdispatcherfactory ] || { echo 'Orca no longer defaults to Speech Dispatcher' >&2; exit 1; }
    rm -f /var/tmp/orca-spiel.debug /var/tmp/orca-spiel.out
    systemd-run --user --collect --unit=ohio-e2e-orca-spiel \
        -E WAYLAND_DISPLAY=\"\$WAYLAND_DISPLAY\" -E XDG_RUNTIME_DIR=\"\$XDG_RUNTIME_DIR\" \
        -p StandardOutput=append:/var/tmp/orca-spiel.out -p StandardError=append:/var/tmp/orca-spiel.out \
        orca --replace --speech-system spiel --debug --debug-file /var/tmp/orca-spiel.debug
    for _ in \$(seq 1 30); do
        grep -q 'SPEECH MANAGER: Server initialized' /var/tmp/orca-spiel.debug 2>/dev/null && break
        sleep 2
    done
    sleep 5
    systemctl --user is-active ohio-e2e-orca-spiel || { echo 'Orca exited' >&2; cat /var/tmp/orca-spiel.out >&2; exit 1; }
    systemctl --user stop ohio-e2e-orca-spiel || true"
"${SCP[@]}" "${USER_NAME}@127.0.0.1:/var/tmp/orca-spiel.debug" "$OUT/orca-spiel.debug"
"${SCP[@]}" "${USER_NAME}@127.0.0.1:/var/tmp/orca-spiel.out" "$OUT/orca-spiel.out" 2>/dev/null || true

fail=0
for want in 'ORCA: Valid speech server factory: spiel' \
            'SPEECH MANAGER: Using speech server factory: spiel' \
            'SPEECH MANAGER: Server initialized'; do
    if grep -qF "$want" "$OUT/orca-spiel.debug"; then
        echo "ORCA-SPIEL OK: $want"
    else
        echo "ORCA-SPIEL FAIL: missing '$want' in orca-spiel.debug" >&2
        fail=1
    fi
done
# Orca's full debug log records benign exceptions of its own; judge it by
# the speech manager's verdicts, and Orca's stdout and stderr by any traceback.
if grep -n -E 'SPEECH MANAGER: (Speech not available|No speech server for factory: spiel|Failed to import module: spiel)' \
        "$OUT/orca-spiel.debug"; then
    echo "ORCA-SPIEL FAIL: the speech manager could not use Spiel (above)" >&2
    fail=1
fi
if grep -n 'Traceback' "$OUT/orca-spiel.out" 2>/dev/null; then
    echo "ORCA-SPIEL FAIL: Orca raised an exception (above)" >&2
    cat "$OUT/orca-spiel.out" >&2
    fail=1
fi
if grep -q 'unavailable' "$OUT/orca-spiel.out" 2>/dev/null; then
    echo "ORCA-SPIEL FAIL: $(cat "$OUT/orca-spiel.out")" >&2
    fail=1
fi
[ "$fail" -eq 0 ] || { grep -n -i 'spiel\|speech manager' "$OUT/orca-spiel.debug" | tail -40 >&2; exit 1; }
echo "Speech proof passed: Spiel speaks with Piper, Orca runs on Spiel"
