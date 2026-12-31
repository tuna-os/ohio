#!/usr/bin/env python3
"""Run tuna-setup-proof-prepare.sh against a fake installed disk."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PREPARE = Path(__file__).resolve().parent / "tuna-setup-proof-prepare.sh"
STUBS = {
    "mount": 'mkdir -p "$2/state/deploy/test/etc/systemd/user" "$2/state/deploy/test/etc/dconf/db/distro.d"\n'
             'printf "[org/gnome/shell]\\nwelcome-dialog-last-shown-version=99\\n" > "$2/state/deploy/test/etc/dconf/db/distro.d/99-ohio-e2e"\n'
             'ln -s /dev/null "$2/state/deploy/test/etc/systemd/user/gnome-initial-setup-first-login.service"\n',
    "dconf": "",
    "umount": 'mv "$1/state" "$RECORD/state"\n',
}


class TunaSetupProofPrepareTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.record = Path(tmp.name)
        self.etc = self.record / "state/deploy/test/etc"
        bindir = self.record / "bin"
        bindir.mkdir()
        for name, body in STUBS.items():
            stub = bindir / name
            stub.write_text("#!/usr/bin/bash\n" + body)
            stub.chmod(0o755)
        self.result = subprocess.run(
            ["bash", str(PREPARE), "/dev/fake"],
            env=dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", RECORD=str(self.record)),
            capture_output=True, text=True, check=False, timeout=60)

    def test_selects_tuna_setup(self) -> None:
        self.assertEqual(self.result.returncode, 0, self.result.stderr)
        self.assertEqual((self.etc / "tuna/initial-setup.conf").read_text(), "app=tuna-setup\n")

    def test_first_login_unit_is_no_longer_masked(self) -> None:
        self.assertFalse((self.etc / "systemd/user/gnome-initial-setup-first-login.service").exists())

    def test_welcome_is_not_marked_as_shown(self) -> None:
        self.assertNotIn("welcome-dialog", (self.etc / "dconf/db/distro.d/99-ohio-e2e").read_text())

    def test_marker_unit_is_enabled(self) -> None:
        wants = self.etc / "systemd/system/multi-user.target.wants/ohio-tuna-setup-proof.service"
        self.assertTrue(wants.is_symlink())
        self.assertIn("OHIO_TUNA_SETUP_OK", (self.etc / "ohio-e2e/tuna-setup-proof.sh").read_text())

    def test_the_compositor_answers_the_guest_report(self) -> None:
        # first-login-proof.sh asks for the window list over SSH, which the
        # compositor refuses unless its own environment allows it.
        self.assertEqual((self.etc / "environment.d/90-ohio-e2e.conf").read_text(),
                         "TUNA_INTROSPECT_UNRESTRICTED=1\n")


if __name__ == "__main__":
    unittest.main()
