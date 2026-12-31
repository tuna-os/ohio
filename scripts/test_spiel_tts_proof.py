"""The speech proof runs in the session's locale and names its failed check.

The job log and the artifact need a login; annotations are public.
"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "spiel-tts-proof.sh"

# Stands in for sshpass: every ssh and scp succeeds, except the guest command
# containing $FAKE_FAIL_ON, which prints $FAKE_OUTPUT and fails, and the copy of
# the Spiel audio, which a failed run never wrote. Orca's debug log is faked.
FAKE_SSHPASS = """#!/usr/bin/bash
[[ "$3" != ssh || -z "${FAKE_COMMANDS:-}" ]] || printf '%s\\0' "${*: -1}" >> "$FAKE_COMMANDS"
if [[ "$3" == ssh && "${*: -1}" == *"$FAKE_FAIL_ON"* ]]; then
    printf '%s\\n' "$FAKE_OUTPUT"
    exit 1
fi
[[ "$3" == scp ]] || exit 0
case "${*: -1}" in
    *.raw) exit 1 ;;
    */orca-spiel.debug)
        printf '%s\\n' 'SPEECH MANAGER: Using speech server factory: spiel' \\
            org.espeak.Speech.Provider 'SPEECH MANAGER: Server initialized' > "${*: -1}" ;;
esac
"""


class SpeechProofAnnotationTests(unittest.TestCase):
    def run_proof(self, fail_on: str, output: str) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "sshpass"
            fake.write_text(FAKE_SSHPASS)
            fake.chmod(0o755)
            env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}",
                       FAKE_FAIL_ON=fail_on, FAKE_OUTPUT=output)
            return subprocess.run(
                ["bash", str(SCRIPT), "2222", "user", "password", f"{tmp}/out"],
                env=env, capture_output=True, text=True, timeout=60)

    def annotations(self, result: subprocess.CompletedProcess) -> list[str]:
        return [line for line in result.stdout.splitlines() if line.startswith("::error ")]

    def test_spiel_failure_is_annotated_with_the_failed_check(self):
        result = self.run_proof(
            "spiel-proof.py --raw",
            "voice: ai.piper.Speech.Provider x y en\n"
            "SPIEL-PROOF FAIL: captured 100% silence")
        self.assertEqual(result.returncode, 1, result.stderr)
        [annotation] = self.annotations(result)
        self.assertIn("title=Speech proof::Spiel:", annotation)
        self.assertIn("SPIEL-PROOF FAIL: captured 100%25 silence", annotation)
        self.assertNotIn("voice:", annotation)

    def test_failure_without_a_verdict_line_is_annotated_with_the_log_tail(self):
        result = self.run_proof("spd-say -O", "first line\nconnection refused")
        self.assertEqual(result.returncode, 1, result.stderr)
        [annotation] = self.annotations(result)
        self.assertIn("title=Speech proof::Speech Dispatcher:", annotation)
        self.assertIn("first line%0Aconnection refused", annotation)


class SpeechProofSessionTests(unittest.TestCase):
    """spd-say asks for the language of its shell's locale. Over SSH that is
    the runner's (C.UTF-8), which no voice speaks, so sd_spiel would take the
    first voice listed instead of the default one."""

    def session_locale(self, manager_environment: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "sshpass").write_text(FAKE_SSHPASS)
            (tmp / "systemctl").write_text(
                "#!/usr/bin/bash\nprintf '%s\\n' \"$FAKE_MANAGER_ENVIRONMENT\"\n")
            for fake in tmp.iterdir():
                fake.chmod(0o755)
            env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}",
                       FAKE_COMMANDS=str(tmp / "commands"),
                       FAKE_FAIL_ON="spd-say -O", FAKE_OUTPUT="stop here",
                       FAKE_MANAGER_ENVIRONMENT=manager_environment)
            subprocess.run(
                ["bash", str(SCRIPT), "2222", "user", "password", f"{tmp}/out"],
                env=env, capture_output=True, text=True, timeout=60)
            [command] = [c for c in (tmp / "commands").read_text().split("\0")
                         if "spd-say -O" in c]
            # Run the session setup of that guest command, as the guest would.
            setup, marker, _ = command.partition("export WAYLAND_DISPLAY=$socket\n")
            self.assertTrue(marker, command)
            guest = subprocess.run(
                ["bash", "-c", setup + marker +
                 'printf "%s|%s|%s" "${LANG-}" "${LC_ALL-}" "${LC_MESSAGES-}"'],
                env=dict(env, LANG="C.UTF-8", LC_ALL="C.UTF-8", LC_MESSAGES="C"),
                capture_output=True, text=True, timeout=60, check=True)
            return guest.stdout

    def test_guest_commands_use_the_sessions_locale_not_the_ssh_clients(self):
        self.assertEqual(
            self.session_locale("LANG=en_US.UTF-8\nWAYLAND_DISPLAY=wayland-0"),
            "en_US.UTF-8||")

    def test_session_message_locale_is_kept(self):
        self.assertEqual(
            self.session_locale("LANG=en_US.UTF-8\nLC_MESSAGES=de_DE.UTF-8\n"
                                "WAYLAND_DISPLAY=wayland-0"),
            "en_US.UTF-8||de_DE.UTF-8")


if __name__ == "__main__":
    unittest.main()
