#!/usr/bin/env python3
"""Exercise bluefin/nsswitch-sss.bst against a staged systemd factory config."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/bluefin/nsswitch-sss.bst"


def _install_commands() -> str:
    text = ELEMENT.read_text()
    match = re.search(
        r"(?m)^  install-commands:\n  - \|\n((?:^    .*\n|^ *\n)+)",
        text,
    )
    if match is None:
        raise AssertionError("element has no install-commands block")
    return textwrap.dedent(match.group(1))


class NsswitchSssTests(unittest.TestCase):
    def test_installs_from_systemd_factory_and_preserves_other_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            datadir = root / "staged/usr/share"
            sysconfdir = root / "glibc/etc"
            install_root = root / "image"
            factory = datadir / "factory/etc/nsswitch.conf"
            factory.parent.mkdir(parents=True)
            factory.write_text(
                "passwd: files systemd\n"
                "group: files systemd\n"
                "shadow: files\n"
                "hosts: mymachines resolve [!UNAVAIL=return] files myhostname dns\n"
                "netgroup: nis\n"
            )

            commands = (
                _install_commands()
                .replace("%{datadir}", str(datadir))
                .replace("%{install-root}", str(install_root))
                .replace("%{sysconfdir}", str(sysconfdir))
            )
            result = subprocess.run(
                ["bash", "-eu", "-c", commands],
                cwd=root,
                env={"PATH": os.environ["PATH"]},
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            installed = (
                install_root / str(sysconfdir).lstrip("/") / "nsswitch.conf"
            ).read_text()
            self.assertIn("passwd: files sss systemd\n", installed)
            self.assertIn("group: files sss systemd\n", installed)
            self.assertIn("shadow: files sss\n", installed)
            self.assertIn("hosts: mymachines resolve [!UNAVAIL=return] files myhostname dns\n", installed)
            self.assertIn("netgroup: nis\n", installed)


if __name__ == "__main__":
    unittest.main()
