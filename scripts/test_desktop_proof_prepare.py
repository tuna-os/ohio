#!/usr/bin/env python3
"""Run desktop-proof-prepare.sh against a fake installed disk: the first login
must land on a bare desktop, so that OCR can read the terminal opened there."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PREPARE = Path(__file__).resolve().parent / "desktop-proof-prepare.sh"
# mount provides one deployment; umount moves its tree to where the test reads
# it, which also leaves the mount point empty for the script's rmdir. dconf
# records its arguments, with the mount point cut off.
STUBS = {
    "mount": 'mkdir -p "$2/$SUBVOL/state/deploy/test/etc"\n',
    "umount": 'mv "$1"/* "$RECORD/"\n',
    "dconf": 'echo "$1 ${2#*/state/}" >"$RECORD/dconf"\nexit "$DCONF_STATUS"\n',
}


class DesktopProofPrepareTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.record = Path(tmp.name)
        self.etc = self.record / "state/deploy/test/etc"

    def prepare(self, dconf_status: int = 0, subvol: str = ".") -> subprocess.CompletedProcess[str]:
        bindir = self.record / "bin"
        bindir.mkdir()
        for name, body in STUBS.items():
            stub = bindir / name
            stub.write_text("#!/usr/bin/bash\n" + body)
            stub.chmod(0o755)
        return subprocess.run(
            ["bash", str(PREPARE), "/dev/fake", "ohiotest"],
            env=dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}",
                     RECORD=str(self.record), DCONF_STATUS=str(dconf_status), SUBVOL=subvol),
            capture_output=True, text=True, check=False, timeout=60)

    def test_logs_the_user_in_automatically(self) -> None:
        result = self.prepare()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.etc / "gdm/custom.conf").read_text(),
                         "[daemon]\nAutomaticLoginEnable=True\nAutomaticLogin=ohiotest\n")

    def test_no_welcome_dialog_and_no_idle_blanking(self) -> None:
        self.prepare()
        keyfile = self.etc / "dconf/db/distro.d/99-ohio-e2e"
        self.assertTrue(keyfile.is_file(), "no dconf defaults for the proof")
        text = keyfile.read_text()
        self.assertIn("[org/gnome/shell]\nwelcome-dialog-last-shown-version='99.0'\n", text)
        self.assertIn("[org/gnome/desktop/session]\nidle-delay=uint32 0\n", text)
        # The session reads the compiled database, not the keyfile.
        self.assertEqual((self.record / "dconf").read_text(),
                         "update deploy/test/etc/dconf/db\n")

    def test_no_initial_setup_window(self) -> None:
        self.prepare()
        unit = self.etc / "systemd/user/gnome-initial-setup-first-login.service"
        self.assertTrue(unit.is_symlink(), "the first-login Initial Setup is not masked")
        self.assertEqual(os.readlink(unit), "/dev/null")

    def test_finds_the_deployment_in_the_btrfs_root_subvolume(self) -> None:
        # The installer GUI's recipe asks for btrfs subvolumes.
        self.etc = self.record / "@/state/deploy/test/etc"
        result = self.prepare(subvol="@")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.etc / "gdm/custom.conf").is_file())

    def test_passwordless_sudo_outranks_the_wheel_rule(self) -> None:
        self.prepare()
        rules = sorted(path.name for path in (self.etc / "sudoers.d").iterdir())
        self.assertGreater(rules[-1], "wheel")

    def test_a_dconf_failure_stops_the_install(self) -> None:
        self.assertNotEqual(self.prepare(dconf_status=1).returncode, 0)


if __name__ == "__main__":
    unittest.main()
