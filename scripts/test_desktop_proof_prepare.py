#!/usr/bin/env python3
"""Run desktop-proof-prepare.sh against a fake installed disk: it must keep
Tuna's welcome dialog closed, and never lose the autologin over it."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREPARE = ROOT / "scripts/desktop-proof-prepare.sh"
# mount creates one deployment; umount keeps a copy of the tree for the test
# and empties the mount point, so the script's rmdir works.
STUBS = {
    "mount": 'mkdir -p "${!#}/state/deploy/test/etc"\nprintf "%s" "${!#}" > "$RECORD/root"\n',
    "umount": 'cp -a "$1/state" "$RECORD/" && rm -rf "$1/state"\n',
    "dconf": 'printf "%s\\n" "$@" > "$RECORD/dconf"\nexit "$DCONF_STATUS"\n',
}


class DesktopProofPrepareTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.record = Path(tmp.name)
        self.etc = self.record / "state/deploy/test/etc"

    def prepare(self, dconf_status: int = 0) -> subprocess.CompletedProcess[str]:
        bindir = self.record / "bin"
        bindir.mkdir()
        for name, body in STUBS.items():
            path = bindir / name
            path.write_text("#!/bin/bash\n" + body)
            path.chmod(0o755)
        env = {
            "PATH": f"{bindir}:{os.environ['PATH']}",
            "RECORD": str(self.record),
            "DCONF_STATUS": str(dconf_status),
        }
        result = subprocess.run(
            ["bash", str(PREPARE), "/dev/fake", "ohiotest"],
            env=env, capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.etc / "gdm/custom.conf").read_text(),
            "[daemon]\nAutomaticLoginEnable=True\nAutomaticLogin=ohiotest\n",
        )
        return result

    def test_welcome_dialog_is_marked_as_shown(self) -> None:
        result = self.prepare()
        keyfile = self.etc / "dconf/db/distro.d/99-ohio-e2e"
        self.assertTrue(keyfile.is_file(), "99-ohio-e2e is not written")
        self.assertEqual(
            keyfile.read_text(),
            "[org/gnome/shell]\nwelcome-dialog-last-shown-version='99.0'\n",
        )
        root = (self.record / "root").read_text()
        self.assertEqual(
            (self.record / "dconf").read_text().splitlines(),
            ["update", f"{root}/state/deploy/test/etc/dconf/db"],
        )
        self.assertNotIn("warning", result.stderr)

    def test_dconf_failure_only_warns(self) -> None:
        result = self.prepare(dconf_status=1)
        self.assertIn("warning: could not update dconf in /state/deploy/test/etc;", result.stderr)


if __name__ == "__main__":
    unittest.main()
