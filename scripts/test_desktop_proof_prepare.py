"""desktop-proof-prepare.sh on a fake installed root, with mount stubbed."""
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent / "desktop-proof-prepare.sh"
KEY = "/org/gnome/shell/welcome-dialog-last-shown-version"

STUBS = {
    # The partition is a directory; its files move to the mount point and back.
    "mount": 'mv "$1"/* "$2"/\n',
    "umount": 'mv "$1"/* "$FAKE_PART"/\n',
}
# Where dconf is missing: the "database" is the concatenated keyfiles.
DCONF_STUB = '[ "$1" = compile ] && cat "$3"/* >"$2"\n'


class DesktopProofPrepare(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        self.part = self.tmp / "part"
        self.etc = self.part / "state/deploy/abc/etc"
        (self.etc / "dconf/profile").mkdir(parents=True)
        (self.etc / "dconf/db").mkdir()
        self.profile = self.etc / "dconf/profile/user"
        self.profile.write_text("user-db:user\nsystem-db:distro\n")

    def prepare(self, real_dconf=False):
        bindir = self.tmp / "bin"
        bindir.mkdir()
        stubs = STUBS if real_dconf else {**STUBS, "dconf": DCONF_STUB}
        for name, body in stubs.items():
            stub = bindir / name
            stub.write_text("#!/usr/bin/bash\n" + body)
            stub.chmod(0o755)
        env = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", FAKE_PART=str(self.part))
        return subprocess.run(["bash", str(SCRIPT), str(self.part), "tester"],
                              capture_output=True, text=True, env=env, timeout=60)

    def test_first_login_opens_no_welcome_dialog(self):
        r = self.prepare()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # After the user's own database and the image's defaults.
        self.assertEqual(self.profile.read_text(),
                         "user-db:user\nsystem-db:distro\nsystem-db:ohio-e2e\n")
        database = self.etc / "dconf/db/ohio-e2e"
        self.assertEqual(database.read_text(),
                         "[org/gnome/shell]\nwelcome-dialog-last-shown-version='99.0'\n")
        self.assertEqual(database.stat().st_mode & 0o777, 0o644)
        self.assertIn("AutomaticLogin=tester", (self.etc / "gdm/custom.conf").read_text())

    @unittest.skipUnless(shutil.which("dconf"), "needs dconf")
    def test_dconf_reads_the_key_from_the_compiled_database(self):
        r = self.prepare(real_dconf=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        profile = self.tmp / "profile"
        profile.write_text(f"file-db:{self.etc}/dconf/db/ohio-e2e\n")
        read = subprocess.run(["dconf", "read", KEY], capture_output=True, text=True,
                              env=dict(os.environ, DCONF_PROFILE=str(profile)), timeout=60)
        self.assertEqual(read.stdout.strip(), "'99.0'", read.stderr)

    def test_missing_dconf_profile_fails(self):
        self.profile.unlink()
        r = self.prepare()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no dconf profile", r.stderr)


if __name__ == "__main__":
    unittest.main()
