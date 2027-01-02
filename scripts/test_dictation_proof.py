"""dictation-proof.sh: its checks in order, its diagnostics, and its CI wiring.

A fake sshpass runs each guest command locally with flatpak, gsettings, the
PipeWire tools and the rest stubbed; a fake socat stands in for the QEMU
monitor, where the second F9 types what Hex would have heard. The guest starts
in the overview, as an Ohio login does, and the clock is fake: sleep moves it,
and a hung command takes the whole time limit it was given.
"""
import os
import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = pathlib.Path(__file__).with_name("dictation-proof.sh")
WORKFLOW = ROOT / ".github/workflows/test-plain-install.yml"

PW_DUMP = r'''
capture=""
if [ -e "$FAKE/f9" ] && [ "${FAKE_NO_CAPTURE:-0}" = 0 ]; then
    capture=',{"id":9,"type":"PipeWire:Interface:Node","info":{"props":{"node.name":"hex","media.class":"Stream/Input/Audio"}}},
    {"id":10,"type":"PipeWire:Interface:Link","info":{"output-node-id":8,"input-node-id":9}}'
fi
echo '[{"id":7,"type":"PipeWire:Interface:Node","info":{"props":{"node.name":"ohio-mic-sink","media.class":"Audio/Sink"}}},
    {"id":8,"type":"PipeWire:Interface:Node","info":{"props":{"node.name":"ohio-mic","media.class":"Audio/Source"}}}'"$capture]"
'''

STUBS = {
    "sshpass": r'''
echo 'enable -n test' > "$FAKE/bashenv"
export BASH_ENV=$FAKE/bashenv
while [ $# -gt 0 ]; do case "$1" in *@127.0.0.1) shift; break;; *) shift;; esac; done
cd "$FAKE" && HOME=$FAKE exec bash -c "$*"
''',
    "date": 'cat "$FAKE/clock"\n',
    "sleep": 'echo $(( $(< "$FAKE/clock") + $1 )) > "$FAKE/clock"\n',
    "timeout": r'''
limit=$1; shift
if [ -n "${FAKE_HANG:-}" ] && [[ "$*" == *"$FAKE_HANG"* ]]; then
    sleep "$limit"
    exit 124
fi
exec "$@"
''',
    # The overview takes the keyboard until Escape closes it.
    "gdbus": r'''
if [ -e "$FAKE/esc" ] || [ "${FAKE_NO_OVERVIEW:-0}" = 1 ]; then echo '(<false>,)'; else echo '(<true>,)'; fi
''',
    # The locked keyring's prompt, read off the screen until the password is in.
    "tesseract": r'''
[ ! -e "$FAKE/prompt" ] || echo "The login keyring is locked. Authentication required"
''',
    "sudo": '[ "$1" = -n ] && shift\nexec "$@"\n',
    "convert": 'cp "$1" "${@: -1}"\n',
    "gsettings": 'echo "${FAKE_ENABLED:-true}"\n',
    "flatpak": r'''
echo "$*" >> "$FAKE/flatpak.log"
case "$1" in
    info) [ "${FAKE_NO_HEX:-0}" = 0 ] ;;
    list) echo io.github.anomalyco.Hex ;;
    run)
        if [ -n "${FAKE_LISTENER_ERROR:-}" ]; then
            printf '{"listener":{"running":false,"status":"%s"},"model":{"installed":%s}}\n' \
                "$FAKE_LISTENER_ERROR" "${FAKE_MODEL:-true}"
        else
            printf '{"listener":{"running":true,"status":"Enabled"},"model":{"installed":%s}}\n' \
                "${FAKE_MODEL:-true}"
        fi ;;
esac
''',
    "systemctl": '[ "$2" = show-environment ] && echo WAYLAND_DISPLAY=wayland-0\nexit 0\n',
    # The text field gets the focus when neither the overview nor the prompt
    # has the keyboard. FAKE_KEYRING=late: the prompt comes up just after.
    "systemd-run": r'''
case "$*" in *field.py*) : > "$FAKE/field" ;; esac
''',
    "test": r'''
case "$2" in
    */focused)
        [ -e "$FAKE/field" ] && [ ! -e "$FAKE/prompt" ] &&
            { [ -e "$FAKE/esc" ] || [ "${FAKE_NO_OVERVIEW:-0}" = 1 ]; } || exit 1
        if [ "${FAKE_KEYRING:-}" = late ] && [ ! -e "$FAKE/prompted" ]; then
            : > "$FAKE/prompt"; : > "$FAKE/prompted"
        fi
        exit 0 ;;
esac
exec /usr/bin/test "$@"
''',
    "pw-cli": "exit 0\n",
    "pw-dump": PW_DUMP,
    "pw-record": "exit 0\n",
    "wpctl": '[ "$1" = inspect ] && echo \'node.name = "ohio-mic"\'\nexit 0\n',
    "spd-say": 'echo "$*" >> "$FAKE/spoken.log"\n',
    "journalctl": 'echo "journal line $*"\n',
    "socat": r'''
while read -r line; do
    echo "$line" >> "$FAKE/monitor.log"
    case "$line" in
        "screendump "*) echo P6 > "${line#screendump }" ;;
        "sendkey esc") [ -e "$FAKE/prompt" ] || : > "$FAKE/esc" ;;
        "sendkey ret") rm -f "$FAKE/prompt" ;;
        "sendkey f9")
            [ ! -e "$FAKE/prompt" ] || continue
            if [ -e "$FAKE/f9" ]; then
                printf '%s' "${FAKE_HEARD-The quick brown fox jumps over the lazy dog.}" \
                    > "$FAKE/.local/share/dictation-proof/text"
            fi
            : > "$FAKE/f9" ;;
    esac
done
''',
}

CHECKS = [
    "dictation is enabled",
    "Hex is installed by the first-boot preinstall",
    "Hex's speech model is downloaded",
    "the virtual microphone is the default source",
    "Hex is listening",
    "the text field has focus",
    "Hex is recording",
    "the text field has the sentence",
]


class DictationProofTests(unittest.TestCase):
    def run_proof(self, **fake):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            bin_dir, home, out = tmp / "bin", tmp / "home", tmp / "out"
            bin_dir.mkdir()
            home.mkdir()
            for name, body in STUBS.items():
                (bin_dir / name).write_text("#!/usr/bin/bash\n" + body)
                (bin_dir / name).chmod(0o755)
            monitor = tmp / "monitor"
            monitor.touch()
            (home / "clock").write_text("0\n")
            if fake.get("FAKE_KEYRING") == "locked":
                (home / "prompt").touch()
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", FAKE=str(home), **fake)
            r = subprocess.run(
                ["bash", str(SCRIPT), "2223", str(monitor), "tester", "secret", str(out)],
                env=env, capture_output=True, text=True, timeout=300)
            self.elapsed = int((home / "clock").read_text())

            def read(path):
                return path.read_text() if path.exists() else ""

            self.log = read(out / "dictation-proof.log")
            self.files = {p.name for p in out.iterdir()} if out.exists() else set()
            self.saved = {name: read(out / name) for name in self.files if name.endswith(".log")}
            self.keys = [line.split()[1] for line in read(home / "monitor.log").splitlines()
                         if line.startswith("sendkey ")]
            self.flatpak = read(home / "flatpak.log")
            self.spoken = read(home / "spoken.log")
            return r

    def verdicts(self):
        return re.findall(r"^  (PASS|FAIL): (.*?)(?: \(.*\))?$", self.log, re.M)

    def assert_fails_at(self, r, check):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(self.verdicts(),
                         [("PASS", c) for c in CHECKS[:CHECKS.index(check)]] + [("FAIL", check)])
        [annotation] = [line for line in r.stdout.splitlines() if line.startswith("::error")]
        self.assertIn(check, annotation)
        self.assertLessEqual(
            {"hex-status.json", "journal.log", "flatpak-list.log", "pw-dump.json", "failure.png"},
            self.files)

    def test_passes_every_check_in_order(self):
        r = self.run_proof()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.verdicts(), [("PASS", c) for c in CHECKS])
        self.assertEqual(self.keys, ["esc", "f9", "f9"])
        self.assertIn("quick brown fox", self.spoken)
        self.assertIn('"installed":true', self.log)
        # The proof never installs Hex itself.
        self.assertNotIn("install", self.flatpak)

    def test_some_recognition_error_is_allowed(self):
        r = self.run_proof(FAKE_HEARD="the Quick brown box jumps over a lazy dock")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_listener_failure_reports_hex_error(self):
        error = "Couldn't enable (Could not register app ID)"
        r = self.run_proof(FAKE_LISTENER_ERROR=error)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(self.verdicts()[-1], ("FAIL", "Hex is listening"))
        self.assertIn(
            'Hex listener diagnostic: running=false, status="Couldn\'t enable '
            '(Could not register app ID)"',
            self.log,
        )

    def test_no_escape_without_an_overview(self):
        r = self.run_proof(FAKE_NO_OVERVIEW="1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.keys, ["f9", "f9"])

    def test_keyring_prompt_is_cleared_before_the_field_and_before_f9(self):
        password = ["s", "e", "c", "r", "e", "t", "ret"]
        for when, keys in (("locked", password + ["esc", "f9", "f9"]),
                           ("late", ["esc"] + password + ["f9", "f9"])):
            with self.subTest(when=when):
                r = self.run_proof(FAKE_KEYRING=when)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(self.keys, keys)

    def test_failure_keeps_the_earlier_boots_journals(self):
        self.run_proof(FAKE_NO_HEX="1")
        for name in ("journal.log", "flatpak-preinstall.log"):
            self.assertIn("journal line", self.saved[name])
            self.assertNotIn(" -b", self.saved[name])

    def test_hung_commands_end_in_a_verdict_before_the_step_times_out(self):
        step = WORKFLOW.read_text().split("id: dictation\n", 1)[1].split("\n      - name:", 1)[0]
        limit = int(re.search(r"timeout-minutes: (\d+)", step)[1]) * 60
        for hang, check in (("status --json", CHECKS[2]),
                            ("flatpak info", CHECKS[1]),
                            ("pw-dump", CHECKS[3]),
                            ("cat $HOME/.local", CHECKS[7]),
                            ("tester@", None)):
            with self.subTest(hang=hang):
                r = self.run_proof(FAKE_HANG=hang)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertEqual(self.verdicts()[-1], ("FAIL", check or "the desktop session is up"))
                # The workflow's own two guest commands take up to a minute each.
                self.assertLess(self.elapsed, limit - 120)

    def test_each_failure_stops_at_its_check(self):
        for fake, value, check in (
                ("FAKE_ENABLED", "false", CHECKS[0]),
                ("FAKE_NO_HEX", "1", CHECKS[1]),
                ("FAKE_MODEL", "false", CHECKS[2]),
                ("FAKE_NO_CAPTURE", "1", CHECKS[6]),
                ("FAKE_HEARD", "", CHECKS[7]),
                ("FAKE_HEARD", "the dog", CHECKS[7])):
            with self.subTest(fake=fake, value=value):
                self.assert_fails_at(self.run_proof(**{fake: value}), check)


class DictationProofWiringTests(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text()
        self.step = self.workflow.split("id: dictation\n", 1)[1].split("\n      - name:", 1)[0]

    def test_recipe_runs_the_script(self):
        recipe = (ROOT / "iso.justfile").read_text().split("\nplain-dictation-proof target:\n", 1)[1]
        self.assertIn("./scripts/dictation-proof.sh {{installed-ssh-port}}", recipe.split("\n\n")[0])

    def test_step_is_advisory_and_only_for_pull_requests_and_dispatch(self):
        self.assertIn("continue-on-error: true", self.step)
        self.assertIn("github.event_name == 'pull_request' || "
                      "(github.event_name == 'workflow_dispatch' && inputs.dictation_proof)", self.step)
        self.assertIn("plain-dictation-proof", self.step)
        call = self.workflow.split("  workflow_call:\n", 1)[1].split("  workflow_dispatch:\n", 1)[0]
        self.assertNotIn("dictation_proof", call)

    def test_step_runs_between_session_restore_and_password_login(self):
        order = [self.workflow.index(f"run: just output_dir=output {name}")
                 for name in ("plain-session-restore-proof", "plain-password-login-proof")]
        self.assertTrue(order[0] < self.workflow.index("plain-dictation-proof") < order[1])

    def test_pull_request_without_hex_is_skipped_and_reported(self):
        self.assertIn("/usr/share/flatpak/preinstall.d/io.github.anomalyco.Hex.preinstall", self.step)
        summary = self.workflow.split("- name: Write job summary\n", 1)[1].split("\n      - name:", 1)[0]
        self.assertIn('echo "| Dictation proof | ${DICTATION} |"', summary)
        self.assertIn("steps.dictation.outputs.skipped", summary)

    def test_the_steps_own_guest_commands_are_bounded(self):
        self.assertIn("GUEST=(timeout 60 sshpass ", self.step)

    def test_artifact_and_paths_filter(self):
        self.assertIn("path: output/dictation/", self.workflow)
        self.assertIn("      - 'scripts/dictation-proof.sh'\n", self.workflow)


if __name__ == "__main__":
    unittest.main()
