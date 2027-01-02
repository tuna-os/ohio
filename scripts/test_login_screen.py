"""A switch from another desktop must still reach Ohio's login screen."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
FILES = ROOT / "files/tuna/login-screen"
ELEMENT = ROOT / "elements/tuna/login-screen.bst"


def generate(old: str) -> dict[str, str]:
    """Run the generator over an Ohio-like root whose link points at ``old``."""
    with tempfile.TemporaryDirectory() as t:
        root, early = Path(t) / "root", Path(t) / "early"
        units = root / "usr/lib/systemd/system"
        etc = root / "etc/systemd/system"
        record = root / "usr/lib/tunaos"
        for directory in (units, etc, record, early):
            directory.mkdir(parents=True)
        (units / "gdm.service").write_text("")
        (record / "display-manager").write_text("gdm.service\n")
        (etc / "display-manager.service").symlink_to(old)
        env = dict(os.environ, TUNAOS_ROOT=str(root))
        subprocess.run([str(FILES / "ohio-login-screen"), t, str(early), t], env=env, check=True)
        return {link.name: os.readlink(link) for link in early.iterdir()}


class LoginScreenTest(unittest.TestCase):
    def test_a_login_screen_ohio_does_not_have_is_replaced_by_gdm(self):
        for old in ("plasmalogin.service", "sddm.service", "lightdm.service"):
            with self.subTest(old=old):
                self.assertEqual(
                    generate(f"/usr/lib/systemd/system/{old}"),
                    {"display-manager.service": "/usr/lib/systemd/system/gdm.service"},
                )

    def test_a_link_that_works_is_left_alone(self):
        self.assertEqual(generate("/usr/lib/systemd/system/gdm.service"), {})
        self.assertEqual(generate("/dev/null"), {})

    def test_greeter_state_of_an_account_ohio_does_not_declare_is_left_alone(self):
        # GDM makes its users on the fly: a leftover gdm user must not have
        # /var/lib/gdm, with their files in it, handed to it.
        with tempfile.TemporaryDirectory() as t:
            root, stubs = Path(t) / "root", Path(t) / "stubs"
            for directory in (root / "var/lib/gdm", root / "etc", root / "usr/lib/sysusers.d", stubs):
                directory.mkdir(parents=True)
            (root / "usr/lib/sysusers.d/gdm.conf").write_text("g gdm -\n")
            other = os.getuid() + 1
            (root / "etc/passwd").write_text(f"gdm:x:{other}:{other}::/var/lib/gdm:/bin/false\n")
            for name in ("chown", "systemd-sysusers"):
                (stubs / name).write_text(f'#!/bin/sh\necho {name} >>"{t}/calls"\n')
                (stubs / name).chmod(0o755)
            env = dict(os.environ, TUNAOS_ROOT=str(root), PATH=f"{stubs}:{os.environ['PATH']}")
            subprocess.run([str(FILES / "ohio-login-screen-repair")], env=env, check=True)
            self.assertEqual((Path(t) / "calls").read_text().split(), ["systemd-sysusers"])

    def test_the_element_ships_and_enables_the_repair_from_usr(self):
        element = ELEMENT.read_text()
        self.assertIn('  strip-binaries: ""', element.splitlines())
        self.assertIn("system-generators/ohio-login-screen", element)
        self.assertIn("graphical.target.wants/ohio-login-screen.service", element)
        self.assertIn("tuna/login-screen.bst", (ROOT / "elements/bluefin/deps.bst").read_text())
        for name in ("ohio-login-screen", "ohio-login-screen-repair"):
            self.assertTrue(os.access(FILES / name, os.X_OK), name)


if __name__ == "__main__":
    unittest.main()
