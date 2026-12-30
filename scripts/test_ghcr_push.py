#!/usr/bin/env python3
"""The "Push to GHCR" step waits for GHCR to show a tag it just wrote.

The step's own script runs against fake sudo, podman, skopeo and sleep. The
fake registry answers wrongly for the first LAG reads of one tag, the way
GHCR did in build run 52692695847.
"""

from pathlib import Path
import hashlib
import os
import re
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/build-ohio.yml"
SHA = "c" * 40
MANIFEST = "the pushed manifest"
DIGEST = "sha256:" + hashlib.sha256(MANIFEST.encode()).hexdigest()

FAKES = {
    "sudo": 'exec "$@"',
    "sleep": 'echo "$1" >> "$STATE/sleeps"',
    "podman": """
        while [ $# -gt 0 ]; do
          [ "$1" = --digestfile ] && printf %s "$DIGEST" > "$2"
          shift
        done""",
    "skopeo": """
        [ "$1" = inspect ] || exit 0
        ref="${@: -1}"
        if [ "$ref" = "docker://$SLOW_REF" ]; then
          echo read >> "$STATE/reads"
          if [ "$(wc -l < "$STATE/reads")" -le "$LAG" ]; then
            [ "$ANSWER" = old ] && { printf 'an older manifest'; exit 0; }
            echo "manifest unknown" >&2; exit 1
          fi
        fi
        printf %s "$MANIFEST\"""",
}


def push_script() -> str:
    """The run block of the step with id push."""
    step = WORKFLOW.read_text().split("      - name: Push to GHCR\n", 1)[1]
    block = re.search(r"        run: \|\n((?:          .*\n|\n)+)", step)
    assert block
    return textwrap.dedent(block.group(1))


class PushToGhcrTests(unittest.TestCase):
    def push(self, lag: int, answer: str = "missing"):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            fakes = state / "bin"
            fakes.mkdir()
            for name, body in FAKES.items():
                (fakes / name).write_text("#!/usr/bin/env bash\n" + textwrap.dedent(body) + "\n")
                (fakes / name).chmod(0o755)
            env = {
                "PATH": f"{fakes}:{os.environ['PATH']}", "STATE": tmp, "RUNNER_TEMP": tmp,
                "MANIFEST": MANIFEST, "DIGEST": DIGEST, "LAG": str(lag), "ANSWER": answer,
                "SLOW_REF": f"ghcr.io/tuna-os/ohio-nvidia:{SHA}",
                "IMAGE_REGISTRY": "ghcr.io/tuna-os", "PUBLISH_NAME": "ohio",
                "NVIDIA_IMAGE_NAME": "ohio-nvidia", "GITHUB_SHA": SHA,
                "GITHUB_OUTPUT": f"{tmp}/output", "GITHUB_STEP_SUMMARY": f"{tmp}/summary",
            }
            run = subprocess.run(["bash", "-e", "-c", push_script()], env=env,
                                 capture_output=True, text=True, timeout=60)
            sleeps = state / "sleeps"
            return (run, (state / "output").read_text(),
                    sleeps.read_text().split() if sleeps.exists() else [])

    def test_a_registry_that_answers_at_once_is_not_waited_for(self) -> None:
        run, output, sleeps = self.push(lag=0)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(output, f"digest={DIGEST}\ndigest_nvidia={DIGEST}\n")
        self.assertEqual(sleeps, [])

    def test_a_tag_that_shows_up_late_still_publishes_both_digests(self) -> None:
        for answer in ("missing", "old"):
            with self.subTest(answer=answer):
                run, output, sleeps = self.push(lag=5, answer=answer)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn(f"digest_nvidia={DIGEST}\n", output)
                self.assertEqual(sleeps, ["10"] * 5)

    def test_a_tag_that_stays_missing_or_wrong_fails_the_step(self) -> None:
        for answer in ("missing", "old"):
            with self.subTest(answer=answer):
                run, output, _ = self.push(lag=99, answer=answer)
                self.assertEqual(run.returncode, 1)
                self.assertIn(f"::error::tag ohio-nvidia:{SHA} is", run.stdout)
                self.assertNotIn("digest_nvidia=", output)


if __name__ == "__main__":
    unittest.main()
