#!/usr/bin/bash
# Speech proof on the installed system (booted and auto-logged-in to Tuna by
# desktop-proof-prepare.sh), run over SSH in the user's session:
#
#   1. spiel-proof.py: Spiel lists voices from both providers the image ships
#      (speech-provider-espeak, speech-provider-piper), picks the default
#      Piper voice for English and speaks with it into a file sink; the
#      captured samples must not be silent.
#   2. orca-spiel-proof.py: Orca's Spiel backend, with Ohio's defaults, echoes
#      a key through speech-provider-espeak (audible) and reads Say All with
#      word progress from SSML marks; then Orca itself starts with no options
#      on Spiel and the eSpeak NG provider, without errors.
#   3. Speech Dispatcher's default module is spiel: `spd-say -o spiel -L`
#      lists Piper voices, and `spd-say -w` is audible on the default sink.
#
#   spiel-tts-proof.sh <ssh_port> <user> <password> <out_dir>
#
# Leaves the logs, spiel-piper.wav, spd-say.wav, orca-spiel.debug and
# spd-say-pw-dump.json (the audio graph while spd-say speaks) in <out_dir>.
# Needs sshpass and python3 on the host. A failure also prints a GitHub error
# annotation naming the check: annotations are readable without a login, the
# job log and the artifact are not.
set -euo pipefail

PORT=${1:?}; USER_NAME=${2:?}; PASSWORD=${3:?}; OUT=${4:?}
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
OPTS=(-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
      -o ConnectTimeout=5 -o PreferredAuthentications=password)
SSH=(sshpass -p "$PASSWORD" ssh "${OPTS[@]}" -p "$PORT" "${USER_NAME}@127.0.0.1")
SCP=(sshpass -p "$PASSWORD" scp "${OPTS[@]}" -P "$PORT")
mkdir -p "$OUT"

CHECK="SSH to the installed system"
CHECK_LOG=
annotate_failure() {
    local status=$? detail=
    [ "$status" -ne 0 ] || return 0
    if [ -f "$CHECK_LOG" ]; then
        # The verdict and exception lines, else the end of the log.
        detail=$(grep -E 'FAIL|Error|Traceback' "$CHECK_LOG" | tail -n 8) ||
            detail=$(tail -n 8 "$CHECK_LOG")
    fi
    detail=${detail:-exit $status}
    detail=${detail//'%'/%25}
    detail=${detail//$'\r'/%0D}
    detail=${detail//$'\n'/%0A}
    echo "::error title=Speech proof::$CHECK: $detail"
}
trap annotate_failure EXIT

echo "Waiting for SSH on the installed system..."
for _ in $(seq 1 60); do
    "${SSH[@]}" true 2>/dev/null && break
    sleep 5
done
"${SSH[@]}" true

"${SCP[@]}" "$HERE/spiel-proof.py" "${USER_NAME}@127.0.0.1:/var/tmp/spiel-proof.py"

# The session's environment: its bus (D-Bus activation starts the providers),
# its locale and, for Orca, its Wayland socket. The SSH shell has the runner's
# locale or none, and spd-say asks for that language: no voice speaks "C", so
# sd_spiel would take whichever voice it lists first instead of the default
# one. Expanded by the guest shell, not here.
# shellcheck disable=SC2016
SESSION_ENV='export XDG_RUNTIME_DIR=/run/user/$(id -u)
export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus
unset LANG LC_ALL LC_MESSAGES
for var in $(systemctl --user show-environment | grep -E "^(LANG|LC_ALL|LC_MESSAGES)="); do export "$var"; done
socket=$(systemctl --user show-environment | sed -n "s/^WAYLAND_DISPLAY=//p")
[ -n "$socket" ] || socket=$(cd "$XDG_RUNTIME_DIR" && ls -t wayland-[0-9] tuna-nested-[0-9]* 2>/dev/null | grep -v "\.lock$" | head -1)
[ -n "$socket" ] || { echo "no Wayland socket for $(id -un): is the session logged in?" >&2; exit 1; }
export WAYLAND_DISPLAY=$socket'

echo "== Spiel: providers, voices and the default Piper voice"
CHECK="Spiel" CHECK_LOG="$OUT/spiel-proof.log"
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

echo "== Orca on Spiel: key echo through eSpeak NG, Say All by marks"
CHECK="Orca Spiel backend" CHECK_LOG="$OUT/orca-spiel-proof.log"
"${SCP[@]}" "$HERE/orca-spiel-proof.py" "${USER_NAME}@127.0.0.1:/var/tmp/orca-spiel-proof.py"
status=0
"${SSH[@]}" "set -e; ${SESSION_ENV}
    python3 /var/tmp/orca-spiel-proof.py --raw /var/tmp/orca-key-echo.raw" \
    > "$OUT/orca-spiel-proof.log" 2>&1 || status=$?
cat "$OUT/orca-spiel-proof.log"
[ "$status" -eq 0 ] || { echo "Orca Spiel proof failed (exit $status)" >&2; exit 1; }

echo "== Orca starts on Spiel with Ohio's defaults (no options)"
CHECK="Orca start" CHECK_LOG="$OUT/orca-start.log"
: > "$CHECK_LOG"
"${SSH[@]}" "set -e; ${SESSION_ENV}
    rm -f /var/tmp/orca-spiel.debug /var/tmp/orca-spiel.out
    systemd-run --user --collect --unit=ohio-e2e-orca-spiel \
        -E WAYLAND_DISPLAY=\"\$WAYLAND_DISPLAY\" -E XDG_RUNTIME_DIR=\"\$XDG_RUNTIME_DIR\" \
        -p StandardOutput=append:/var/tmp/orca-spiel.out -p StandardError=append:/var/tmp/orca-spiel.out \
        orca --replace --debug --debug-file /var/tmp/orca-spiel.debug
    for _ in \$(seq 1 30); do
        grep -q 'SPEECH MANAGER: Server initialized' /var/tmp/orca-spiel.debug 2>/dev/null && break
        sleep 2
    done
    sleep 5
    systemctl --user is-active ohio-e2e-orca-spiel || { echo 'Orca exited' >&2; cat /var/tmp/orca-spiel.out >&2; exit 1; }
    systemctl --user stop ohio-e2e-orca-spiel || true" 2>&1 | tee -a "$CHECK_LOG"
"${SCP[@]}" "${USER_NAME}@127.0.0.1:/var/tmp/orca-spiel.debug" "$OUT/orca-spiel.debug"
"${SCP[@]}" "${USER_NAME}@127.0.0.1:/var/tmp/orca-spiel.out" "$OUT/orca-spiel.out" 2>/dev/null || true

fail=0
# (Orca logs "Valid speech server factory" only when given --speech-system.)
for want in 'SPEECH MANAGER: Using speech server factory: spiel' \
            'org.espeak.Speech.Provider' \
            'SPEECH MANAGER: Server initialized'; do
    if grep -qF "$want" "$OUT/orca-spiel.debug"; then
        echo "ORCA-SPIEL OK: $want"
    else
        echo "ORCA-SPIEL FAIL: missing '$want' in orca-spiel.debug" | tee -a "$CHECK_LOG" >&2
        fail=1
    fi
done
# Orca's full debug log records benign exceptions of its own; judge it by
# the speech manager's verdicts, and Orca's stdout and stderr by any traceback.
if grep -n -E 'SPEECH MANAGER: (Speech not available|No speech server for factory: spiel|Failed to import module: spiel)' \
        "$OUT/orca-spiel.debug"; then
    echo "ORCA-SPIEL FAIL: the speech manager could not use Spiel (above)" | tee -a "$CHECK_LOG" >&2
    fail=1
fi
if grep -n 'Traceback' "$OUT/orca-spiel.out" 2>/dev/null; then
    echo "ORCA-SPIEL FAIL: Orca raised an exception (above)" | tee -a "$CHECK_LOG" >&2
    cat "$OUT/orca-spiel.out" >&2
    fail=1
fi
[ "$fail" -eq 0 ] || { grep -n -i 'spiel\|speech manager' "$OUT/orca-spiel.debug" | tail -40 >&2; exit 1; }

echo "== Speech Dispatcher: Spiel is the default module, with Piper's voices"
CHECK="Speech Dispatcher" CHECK_LOG="$OUT/speechd-proof.log"
status=0
"${SSH[@]}" "set -e; ${SESSION_ENV}
    grep -n '^DefaultModule' /etc/speech-dispatcher/speechd.conf
    grep -q '^DefaultModule spiel\$' /etc/speech-dispatcher/speechd.conf
    echo \"locale: LANG=\${LANG-} LC_ALL=\${LC_ALL-} LC_MESSAGES=\${LC_MESSAGES-}\"
    spd-say -O
    spd-say -O | grep -qx 'spiel'
    spd-say -O | grep -qx 'espeak-ng'
    spd-say -o spiel -L > /var/tmp/spd-spiel-voices.txt
    grep -n 'Piper:' /var/tmp/spd-spiel-voices.txt
    # Record what the default sink plays while spd-say speaks through the
    # default module, and require sound in it.
    rm -f /var/tmp/spd-say.wav
    pw-record --properties='{ stream.capture.sink = true }' --rate 22050 --channels 1 \
        --format s16 /var/tmp/spd-say.wav & rec=\$!
    sleep 2
    # The capture's level depends on the session's volumes: record them, with
    # the streams as they are while spd-say speaks.
    wpctl get-volume @DEFAULT_AUDIO_SINK@ || true
    (sleep 1; pw-dump > /var/tmp/spd-say-pw-dump.json) & dump=\$!
    spd-say -w 'Speech Dispatcher speaks through Spiel in Ohio.'
    wait \$dump || true
    sleep 1
    kill -INT \$rec; wait \$rec || true
    pgrep -a sd_spiel" > "$OUT/speechd-proof.log" 2>&1 || status=$?
cat "$OUT/speechd-proof.log"
"${SCP[@]}" "${USER_NAME}@127.0.0.1:/var/tmp/spd-say-pw-dump.json" "$OUT/spd-say-pw-dump.json" 2>/dev/null || true
[ "$status" -eq 0 ] || { echo "Speech Dispatcher proof failed (exit $status)" >&2; exit 1; }
"${SCP[@]}" "${USER_NAME}@127.0.0.1:/var/tmp/spd-say.wav" "$OUT/spd-say.wav"
python3 - "$OUT/spd-say.wav" 2>&1 <<'PY' | tee -a "$CHECK_LOG"
import array, math, sys, wave
with wave.open(sys.argv[1]) as audio:
    frames = audio.readframes(audio.getnframes())
    rate, width, channels = audio.getframerate(), audio.getsampwidth(), audio.getnchannels()
samples = array.array("h")
samples.frombytes(frames[: len(frames) // 2 * 2])
rms = math.sqrt(sum(s * s for s in samples) / len(samples)) if samples else 0.0
loud = sum(1 for s in samples if abs(s) > 1000) / rate / channels if samples else 0.0
print(f"spd-say capture: {len(samples) / rate / channels:.2f}s at {rate} Hz, rms {rms:.1f}, {loud:.2f}s above 1000")
if rms < 100 or loud < 0.3:
    print("SPEECHD FAIL: spd-say -w through the default module was silent", file=sys.stderr)
    sys.exit(1)
print("SPEECHD OK: spd-say -w through the default module (spiel) is audible")
PY
echo "Speech proof passed: Spiel speaks with Piper, Orca runs on Spiel, Speech Dispatcher speaks through Spiel"
