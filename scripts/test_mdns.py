#!/usr/bin/env python3
"""Check that avahi is the image's only mDNS stack (bluefin/network.bst)."""
from __future__ import annotations

import configparser
import os
import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/bluefin/network.bst"


def install_commands() -> str:
    text = ELEMENT.read_text()
    _, _, block = text.partition("  install-commands:\n")
    commands = re.findall(r"(?m)^  - \|\n((?:^    .*\n|^ *\n)+)", block)
    if not commands:
        raise AssertionError("element has no install-commands block")
    return "\n".join(textwrap.dedent(command) for command in commands)


class MdnsTests(unittest.TestCase):
    def test_resolved_leaves_mdns_to_avahi(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            commands = (
                install_commands()
                .replace("%{install-root}", tmp)
                .replace("%{indep-libdir}", "/usr/lib")
                .replace("%{sysconfdir}", "/etc")
            )
            subprocess.run(
                ["bash", "-eu", "-c", commands],
                env={"PATH": os.environ["PATH"]},
                check=True,
            )
            dropin = Path(tmp) / "usr/lib/systemd/resolved.conf.d/ohio-mdns.conf"
            self.assertTrue(dropin.is_file(), "ohio-mdns.conf is not installed")
            self.assertEqual(dropin.stat().st_mode & 0o777, 0o644)
            config = configparser.ConfigParser()
            config.read_string(dropin.read_text())
            self.assertEqual(config["Resolve"]["MulticastDNS"], "no")


if __name__ == "__main__":
    unittest.main()
