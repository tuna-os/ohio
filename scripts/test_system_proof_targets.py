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
    end = text.index('echo "${fails} failure(s)"')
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

    def test_section_is_last(self):
        text = PROOF.read_text()
        tail = text[text.index('echo "System targets"'):]
        self.assertEqual(tail.count('echo "${fails} failure(s)"'), 1)
        self.assertNotIn('\necho "LocalSearch', tail)


if __name__ == "__main__":
    unittest.main()
