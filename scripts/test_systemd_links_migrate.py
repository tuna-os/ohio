"""Tests for stale systemd enablement link cleanup on switch (#262)."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "files/tuna/systemd-links-migrate/ohio-systemd-links-migrate"
ELEMENT = ROOT / "elements/tuna/systemd-links-migrate.bst"


class SystemdLinksMigrateTest(unittest.TestCase):
    def test_element_does_not_strip(self):
        # A manual element strips by default with freedesktop-sdk-stripper,
        # which core/sandbox-tools.bst does not provide: the build fails with
        # exit 127. The payload has no binaries, so stripping is turned off.
        lines = ELEMENT.read_text().splitlines()
        self.assertIn("variables:", lines)
        self.assertIn('  strip-binaries: ""', lines)

    def test_removes_only_stale_links(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            usr = root / "usr/lib/systemd/system"
            wants = root / "etc/systemd/system/multi-user.target.wants"
            usr.mkdir(parents=True)
            wants.mkdir(parents=True)
            (usr / "keep.service").write_text("")
            (usr / "tmpl@.service").write_text("")
            for n in ("keep.service", "nm-cloud-setup.timer", "tmpl@x.service"):
                (wants / n).symlink_to("/usr/lib/systemd/system/" + n)
            (wants / "local.service").write_text("")
            env = dict(os.environ, OHIO_ROOT=str(root))
            subprocess.run([str(SCRIPT)], env=env, check=True)
            left = sorted(p.name for p in wants.iterdir())
            self.assertEqual(left, ["keep.service", "local.service", "tmpl@x.service"])
            self.assertTrue((root / "var/lib/ohio/systemd-links-migrate.done").exists())

    def test_keeps_links_for_units_in_other_unit_dirs(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            wants = root / "etc/systemd/system/multi-user.target.wants"
            wants.mkdir(parents=True)
            dirs = ["etc/systemd/system.attached", "run/systemd/system.attached",
                    "run/systemd/generator", "run/systemd/generator.early",
                    "run/systemd/generator.late", "run/systemd/transient"]
            for i, d in enumerate(dirs):
                (root / d).mkdir(parents=True)
                (root / d / f"u{i}.service").write_text("")
                (wants / f"u{i}.service").symlink_to(f"/x/u{i}.service")
            env = dict(os.environ, OHIO_ROOT=str(root))
            subprocess.run([str(SCRIPT)], env=env, check=True)
            self.assertEqual(len(list(wants.iterdir())), len(dirs))

    def test_does_not_call_systemctl(self):
        self.assertNotIn("systemctl preset", SCRIPT.read_text())


if __name__ == "__main__":
    unittest.main()
