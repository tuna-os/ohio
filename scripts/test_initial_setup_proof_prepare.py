#!/usr/bin/env python3
"""Run initial-setup-proof-prepare.sh against a fake installed disk."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

PREPARE = Path(__file__).resolve().parent / "initial-setup-proof-prepare.sh"
STUBS = {
    "mount": 'mkdir -p "$2/state/deploy/test/etc"\n',
    "umount": 'mv "$1/state" "$RECORD/state"\n',
}


class InitialSetupProofPrepareTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.record = Path(tmp.name)
        self.etc = self.record / "state/deploy/test/etc"

    def prepare(self) -> subprocess.CompletedProcess[str]:
        bindir = self.record / "bin"
        bindir.mkdir(exist_ok=True)
        for name, body in STUBS.items():
            stub = bindir / name
            stub.write_text("#!/usr/bin/bash\n" + body)
            stub.chmod(0o755)
        return subprocess.run(
            ["bash", str(PREPARE), "/dev/fake"],
            env=dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}",
                     RECORD=str(self.record)),
            capture_output=True, text=True, check=False, timeout=60)

    def test_service_is_simple_and_wanted_by_graphical_target(self) -> None:
        result = self.prepare()
        self.assertEqual(result.returncode, 0, result.stderr)

        unit = (self.etc / "systemd/system/ohio-initial-setup-proof.service").read_text()
        self.assertIn("Type=simple\n", unit)
        self.assertNotIn("Type=oneshot", unit)
        self.assertIn("After=gdm.service\n", unit)
        self.assertIn("TimeoutStartSec=400\n", unit)
        self.assertIn("WantedBy=graphical.target\n", unit)
        self.assertNotIn("WantedBy=multi-user.target", unit)

        wants_link = self.etc / "systemd/system/graphical.target.wants/ohio-initial-setup-proof.service"
        self.assertTrue(wants_link.is_symlink())
        self.assertEqual(os.readlink(wants_link), "/etc/systemd/system/ohio-initial-setup-proof.service")
        old_link = self.etc / "systemd/system/multi-user.target.wants/ohio-initial-setup-proof.service"
        self.assertFalse(old_link.exists())

    def test_proof_script_syntax_and_diagnostics(self) -> None:
        result = self.prepare()
        self.assertEqual(result.returncode, 0, result.stderr)

        script = self.etc / "ohio-e2e/initial-setup-proof.sh"
        self.assertTrue(script.is_file())
        syntax = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)

        tty = self.record / "ttyS0.log"
        # Redirect /dev/ttyS0 to a writable temp file so we can run the proof script offline.
        patched = script.read_text().replace("/dev/ttyS0", str(tty))
        run_script = self.record / "run-proof.sh"
        run_script.write_text(patched)
        run_script.chmod(0o755)

        stub_bin = self.record / "stub_bin"
        stub_bin.mkdir()
        sleep_log = self.record / "sleeps.log"
        stubs = {
            "pgrep": 'exit 0\n',
            "sleep": f'echo "$1" >> {sleep_log}\n',
            "ps": 'echo "  100     1 gdm       Ss   /usr/bin/gdm"\necho "  200   100 gnome-initial-setup Ssl /usr/libexec/gnome-initial-setup"\n',
            "loginctl": (
                'if [[ "${1:-}" == "list-sessions" ]]; then\n'
                '  echo "c1 987 gnome-initial-setup seat0 tty1"\n'
                'else\n'
                '  printf "Id=c1\\nType=wayland\\nClass=greeter\\nState=active\\nTTY=tty1\\n"\n'
                'fi\n'
            ),
            "systemctl": 'echo "active"\n',
            "coredumpctl": 'echo "No coredumps found." >&2; exit 1\n',
            "journalctl": (
                'echo "tuna-compositor[1639]: session services: display environment imported"\n'
                'for i in $(seq 1 80); do echo "line $i gdm tuna wayland"; done\n'
            ),
        }
        for name, body in stubs.items():
            p = stub_bin / name
            p.write_text("#!/usr/bin/bash\n" + body)
            p.chmod(0o755)

        proc = subprocess.run(
            ["bash", str(run_script)],
            env=dict(os.environ, PATH=f"{stub_bin}:{os.environ['PATH']}"),
            capture_output=True, text=True, check=False, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(sleep_log.read_text().splitlines(), ["60"])

        log = tty.read_text()
        self.assertIn("OHIO_INITIAL_SETUP_OK\n", log)
        self.assertIn("OHIO_INITIAL_SETUP_DIAG_BEGIN\n", log)
        self.assertIn("OHIO_INITIAL_SETUP_DIAG_END\n", log)
        self.assertIn("/usr/libexec/gnome-initial-setup", log)
        self.assertIn("Type=wayland", log)
        self.assertIn("gdm:", log)
        self.assertIn("plymouth-quit-wait:", log)
        self.assertIn("graphical.target:", log)
        self.assertIn("No coredumps found.", log)
        # The compositor's own lines get a section of their own: the general
        # journal tail is dominated by Mesa noise from gnome-initial-setup.
        tuna_section = log.split("--- tuna journal ---\n", 1)[1]
        self.assertIn("tuna-compositor[1639]: session services:", tuna_section)
        # journalctl output is bounded to the last 60 matching lines.
        journal_lines = re.findall(r"^line \d+ gdm tuna wayland$", log, re.MULTILINE)
        self.assertEqual(len(journal_lines), 60)
        self.assertEqual(journal_lines[0], "line 21 gdm tuna wayland")
        self.assertEqual(journal_lines[-1], "line 80 gdm tuna wayland")


if __name__ == "__main__":
    unittest.main()
