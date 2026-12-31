"""The X13s installer VM test's live-session check (#578).

Runs the check the ISO boot's guest script makes before it installs, with
stand-ins for the guest's commands: no VM.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent / "x13s-installer-test.sh").read_text(encoding="utf-8")

STUBS = """
runuser() { echo "$SESSION"; [ "$SESSION" = active ]; }
getent() { echo "liveuser:x:1000:1000:Live User:$LIVE_HOME:/bin/bash"; }
id() { echo 1000; }
ps() { echo "$PROCS"; }
loginctl() { :; }
sleep() { :; }
systemctl() { :; }
"""

STAMPS = ("gnome-initial-setup-done", "gnome-initial-setup-online-accounts-done")


def check(session="active", procs="tuna-compositor", stamps=STAMPS):
    """Run the guest script up to the install; return its output and status."""
    guest = re.search(r"<<'GUEST'\n(.*?)\nGUEST\n", SCRIPT, re.S).group(1)
    guest = guest.split("\n# Show that the install", 1)[0]
    with tempfile.TemporaryDirectory() as home:
        config = Path(home, ".config")
        config.mkdir()
        for stamp in stamps:
            (config / stamp).touch()
        return subprocess.run(
            ["bash", "-c", STUBS + guest],
            env={"PATH": "/usr/bin:/bin", "SESSION": session, "PROCS": procs, "LIVE_HOME": home},
            capture_output=True, text=True, timeout=60,
        )


class LiveSessionCheck(unittest.TestCase):
    def assert_fails(self, result):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertRegex(result.stdout, r"(?m)^X13S_TEST_FAILED$")
        self.assertNotRegex(result.stdout, r"(?m)^X13S_LIVE_SESSION_OK$")

    def test_clean_session_passes(self):
        result = check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout, r"(?m)^X13S_LIVE_SESSION_OK$")

    def test_no_session_fails(self):
        self.assert_fails(check(session="inactive"))

    def test_forbidden_processes_fail(self):
        for process in ("/usr/libexec/gnome-initial-setup --existing-user", "tuna-setup --existing-user",
                        "/usr/libexec/oo7-daemon", "gnome-keyring-daemon --start", "/usr/libexec/gcr-prompter"):
            with self.subTest(process):
                self.assert_fails(check(procs=f"tuna-compositor\n{process}"))

    def test_missing_stamp_fails(self):
        for stamp in STAMPS:
            with self.subTest(stamp):
                self.assert_fails(check(stamps=[s for s in STAMPS if s != stamp]))

    def test_host_requires_the_marker(self):
        self.assertIn("""grep -aq '^X13S_LIVE_SESSION_OK' "$logs/install.log\"""", SCRIPT)


if __name__ == "__main__":
    unittest.main()
