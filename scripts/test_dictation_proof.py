"""dictation-proof.sh: its checks in order, its diagnostics, and its CI wiring.

A fake sshpass runs each guest command locally with flatpak, gsettings, the
PipeWire tools and the rest stubbed; a fake socat stands in for the QEMU
monitor, where the second F9 types what Hex would have heard.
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
while [ $# -gt 0 ]; do case "$1" in *@127.0.0.1) shift; break;; *) shift;; esac; done
cd "$FAKE" && HOME=$FAKE exec bash -c "$*"
''',
    "sleep": "exit 0\n",
    "timeout": 'shift; exec "$@"\n',
    "sudo": '[ "$1" = -n ] && shift\nexec "$@"\n',
    "convert": 'cp "$1" "$2"\n',
    "gsettings": 'echo "${FAKE_ENABLED:-true}"\n',
    "flatpak": r'''
echo "$*" >> "$FAKE/flatpak.log"
case "$1" in
    info) [ "${FAKE_NO_HEX:-0}" = 0 ] ;;
    list) echo io.github.anomalyco.Hex ;;
    run) printf '{"listener":{"running":true,"status":"Enabled"},"model":{"installed":%s}}\n' \
             "${FAKE_MODEL:-true}" ;;
esac
''',
    "systemctl": '[ "$2" = show-environment ] && echo WAYLAND_DISPLAY=wayland-0\nexit 0\n',
    # The text field: focused as soon as it is started.
    "systemd-run": r'''
case "$*" in *field.py*) : > "$FAKE/.local/share/dictation-proof/focused" ;; esac
''',
    "pw-cli": "exit 0\n",
    "pw-dump": PW_DUMP,
    "pw-record": "exit 0\n",
    "wpctl": '[ "$1" = inspect ] && echo \'node.name = "ohio-mic"\'\nexit 0\n',
    "spd-say": 'echo "$*" >> "$FAKE/spoken.log"\n',
    "journalctl": "echo journal line\n",
    "socat": r'''
while read -r line; do
    echo "$line" >> "$FAKE/monitor.log"
    case "$line" in
        "screendump "*) echo P6 > "${line#screendump }" ;;
        "sendkey f9")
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
            env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", FAKE=str(home), **fake)
            r = subprocess.run(
                ["bash", str(SCRIPT), "2223", str(monitor), "tester", "secret", str(out)],
                env=env, capture_output=True, text=True, timeout=300)

            def read(path):
                return path.read_text() if path.exists() else ""

            self.log = read(out / "dictation-proof.log")
            self.files = {p.name for p in out.iterdir()} if out.exists() else set()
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
        self.assertEqual(self.keys, ["f9", "f9"])
        self.assertIn("quick brown fox", self.spoken)
        self.assertIn('"installed":true', self.log)
        # The proof never installs Hex itself.
        self.assertNotIn("install", self.flatpak)

    def test_some_recognition_error_is_allowed(self):
        r = self.run_proof(FAKE_HEARD="the Quick brown box jumps over a lazy dock")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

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

    def test_artifact_and_paths_filter(self):
        self.assertIn("path: output/dictation/", self.workflow)
        self.assertIn("      - 'scripts/dictation-proof.sh'\n", self.workflow)


if __name__ == "__main__":
    unittest.main()
