"""The speech proof names its failed check in a job annotation.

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


if __name__ == "__main__":
    unittest.main()
