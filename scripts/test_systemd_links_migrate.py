"""Tests for stale systemd enablement link cleanup on switch (#262)."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parent.parent / "files/tuna/systemd-links-migrate/ohio-systemd-links-migrate"


class SystemdLinksMigrateTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
