#!/usr/bin/env python3
"""The System targets section of system-proof.sh: fails by default, warns when optional."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROOF = ROOT / "scripts/system-proof.sh"


def _section() -> str:
    text = PROOF.read_text()
    start = text.index('echo "System targets"')
    end = text.index('echo "bluefin-cli migration"')
    return text[start:end]


def _run(optional: bool) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as tmp:
        bindir = Path(tmp)
        stubs = {
            # A lingering plymouth-quit-wait job, inactive targets, "starting".
            "systemctl": 'case "$1" in\n'
            "list-jobs) echo '493 plymouth-quit-wait.service start running';;\n"
            "is-active) echo inactive;;\n"
            "is-system-running) echo starting;;\n"
            "esac\n",
            "gdbus": "exit 1\n",
            "timeout": 'shift; "$@"\n',
            "sleep": "exit 0\n",
        }
        for name, body in stubs.items():
            path = bindir / name
            path.write_text("#!/bin/bash\n" + body)
            path.chmod(0o755)
        script = (
            "fails=0\nok() { echo \"  ok: $*\"; }\n"
            'fail() { echo "  FAIL: $*"; fails=$((fails+1)); }\n'
            + _section()
            + 'echo "fails=$fails"\n'
        )
        env = {"PATH": f"{bindir}:{os.environ['PATH']}"}
        if optional:
            env["OHIO_TARGETS_PROOF"] = "optional"
        r = subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout


class SystemTargetsTests(unittest.TestCase):
    def test_default_fails(self):
        rc, out = _run(False)
        self.assertNotIn("fails=0", out)
        self.assertIn("FAIL: graphical.target is inactive", out)
        self.assertIn("FAIL: systemctl is-system-running = starting", out)
        self.assertNotIn("warn:", out)

    def test_optional_only_warns(self):
        rc, out = _run(True)
        self.assertEqual(rc, 0, out)
        self.assertIn("fails=0", out)
        self.assertIn("warn: systemd jobs still queued", out)
        self.assertNotIn("FAIL:", out)

    def test_only_the_bluefin_cli_section_follows(self):
        text = PROOF.read_text()
        tail = text[text.index('echo "System targets"'):]
        self.assertEqual(tail.count('echo "${fails} failure(s)"'), 1)
        self.assertNotIn('\necho "LocalSearch', tail)


class AnnotationTests(unittest.TestCase):
    """The whole script, with the guest's output and exit status faked."""

    def run_proof(self, output: str, status: int) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "sshpass"
            stub.write_text(
                "#!/bin/bash\n"
                'case "$*" in *"bash -s") cat >/dev/null; printf "%s" "$FAKE_OUTPUT"; exit "$FAKE_STATUS";; esac\n')
            stub.chmod(0o755)
            env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}",
                       FAKE_OUTPUT=output, FAKE_STATUS=str(status))
            return subprocess.run(["bash", str(PROOF), "22", "u", "p", f"{tmp}/proof.log"],
                                  env=env, capture_output=True, text=True, timeout=60)

    def errors(self, r: subprocess.CompletedProcess[str]) -> list[str]:
        self.assertEqual(r.returncode, 1)
        self.assertIn("OHIO_SYSTEM_PROOF_FAIL", r.stderr)
        return [line for line in r.stdout.splitlines() if line.startswith("::")]

    def test_failure_names_the_failed_checks(self):
        r = self.run_proof("  ok: a\n  FAIL: b is 5% off\n    | FAIL: quoted\n  FAIL: c\n2 failure(s)\n", 1)
        self.assertEqual(self.errors(r), ["::error::system proof failed: FAIL: b is 5%25 off; FAIL: c"])

    def test_failure_without_a_fail_line(self):
        r = self.run_proof("Connection closed\n", 255)
        self.assertEqual(self.errors(r), ["::error::system proof failed: no FAIL line, see the log"])

    def test_long_failure_is_capped(self):
        r = self.run_proof(f"  FAIL: {'x' * 2000}\n", 1)
        self.assertLess(len(self.errors(r)[0]), 700)

    def test_pass_has_no_annotation(self):
        r = self.run_proof("  ok: a\n0 failure(s)\n", 0)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("::", r.stdout)


class UnreachableTests(unittest.TestCase):
    """The whole script when SSH fails, as after a failed install or boot."""

    def assert_unreachable(self, stub_body: str) -> None:
        for mode in ("optional", "required"):
            with self.subTest(mode), tempfile.TemporaryDirectory() as tmp:
                for name, body in (("sshpass", stub_body), ("sleep", "exit 0\n")):
                    stub = Path(tmp) / name
                    stub.write_text("#!/bin/bash\n" + body)
                    stub.chmod(0o755)
                env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}", OHIO_SYSTEM_PROOF=mode)
                log = Path(tmp) / "proof.log"
                r = subprocess.run(["bash", str(PROOF), "22", "u", "p", str(log)],
                                   env=env, capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                error = "::error::system proof failed: the installed system is unreachable over SSH"
                self.assertIn(error, r.stdout)
                self.assertIn(error, log.read_text())
                self.assertIn("OHIO_SYSTEM_PROOF_FAIL", r.stderr)
                self.assertNotIn("predates", r.stdout)

    def test_ssh_never_answers(self):
        self.assert_unreachable("exit 255\n")

    def test_ssh_drops_before_the_payload_check(self):
        self.assert_unreachable('case "$*" in *" true") exit 0;; esac\nexit 255\n')


class DefaultSessionTest(unittest.TestCase):
    """A pull request installs :testing, which ships no tuna-gtk.desktop (#525)."""

    def test_runa_session_without_the_gtk_fallback_reads_runa(self):
        text = PROOF.read_text()
        section = text[text.index('echo "Default session"'):text.index('echo "GeoClue"')]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "tuna.desktop").write_text(
                "Exec=env TUNA_SHELL_BIN=runa-tuna tuna-session\n")
            result = subprocess.run(
                ["bash", "-c",
                 'ok() { echo "ok: $*"; }\nfail() { echo "FAIL: $*"; }\n'
                 'pgrep() { :; }\njournal() { :; }\n'
                 + section.replace("/usr/share/wayland-sessions", tmp)
                 + 'echo "shell=$shell"\n'],
                env={**os.environ, "OHIO_SYSTEM_PROOF": "optional"},
                capture_output=True, text=True, check=True, timeout=30,
            )
        self.assertNotIn("FAIL:", result.stdout)
        self.assertIn("shell=runa-tuna", result.stdout)


if __name__ == "__main__":
    unittest.main()
