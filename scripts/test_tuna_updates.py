"""Automatic updates (elements/tuna/updates.bst, files/tuna/updates/)."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/updates/tuna-update"
SAME_DIGEST = "error: Target image has the same fs-verity digest as the existing staged deployment"

STUB = """#!/usr/bin/bash
name="${0##*/}"
echo "$name $*" >> "$CALLS"
err="STUB_${name^^}_ERR"; out="STUB_${name^^}_OUT"; rc="STUB_${name^^}_RC"
[ -z "${!err:-}" ] || echo "${!err}" >&2
[ -z "${!out:-}" ] || echo "${!out}"
exit "${!rc:-0}"
"""


class TunaUpdate(unittest.TestCase):
    def run_script(self, action, **env):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("bootc", "flatpak", "busctl", "systemctl"):
                (Path(tmp) / name).write_text(STUB)
                (Path(tmp) / name).chmod(0o755)
            calls = Path(tmp) / "calls"
            calls.touch()
            done = subprocess.run(
                ["bash", str(SCRIPT), action], capture_output=True, text=True,
                env={"PATH": f"{tmp}:{os.environ['PATH']}", "CALLS": str(calls), **env})
            return done.returncode, calls.read_text().splitlines()

    def test_system_stages_and_never_reboots(self):
        rc, calls = self.run_script("system")
        self.assertEqual(rc, 0)
        self.assertIn("bootc upgrade --quiet", calls)
        self.assertIn("flatpak update --system -y --noninteractive", calls)
        self.assertFalse([c for c in calls if "apply" in c or "reboot" in c])

    def test_already_up_to_date_is_success(self):
        rc, _ = self.run_script("system", STUB_BOOTC_RC="1", STUB_BOOTC_ERR=SAME_DIGEST)
        self.assertEqual(rc, 0)

    def test_an_image_failure_fails_but_flatpaks_still_update(self):
        rc, calls = self.run_script("system", STUB_BOOTC_RC="1", STUB_BOOTC_ERR="no network")
        self.assertEqual(rc, 1)
        self.assertIn("flatpak update --system -y --noninteractive", calls)

    def test_a_flatpak_failure_does_not_fail(self):
        for action in ("system", "user"):
            rc, calls = self.run_script(action, STUB_FLATPAK_RC="1")
            self.assertEqual(rc, 0, action)
            self.assertEqual(sum(c.startswith("flatpak ") for c in calls), 2)

    def test_metered_connections_are_left_alone(self):
        for answer, rc in (("u 1", 1), ("u 3", 1), ("u 2", 0), ("u 4", 0), ("u 0", 0)):
            self.assertEqual(self.run_script("unmetered", STUB_BUSCTL_OUT=answer)[0], rc, answer)

    def test_the_timer_is_the_switch(self):
        self.assertEqual(self.run_script("allowed")[0], 0)
        self.assertNotEqual(self.run_script("allowed", STUB_SYSTEMCTL_RC="1")[0], 0)


if __name__ == "__main__":
    unittest.main()
