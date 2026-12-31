#!/usr/bin/env python3
"""Check that the image ships ipp-usb (bluefin/ipp-usb.bst), the daemon behind
driverless IPP-over-USB printing and eSCL scanning, and the section of
system-proof.sh that looks for it on an installed system."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/bluefin/ipp-usb.bst"
PROOF = ROOT / "scripts/system-proof.sh"
BINARY = "/usr/bin/ipp-usb"
UNIT = "/usr/lib/systemd/system/ipp-usb.service"
RULES = "/usr/lib/udev/rules.d/71-ipp-usb.rules"
# The files of upstream's source tree that the install commands read.
UPSTREAM = (
    "ipp-usb",
    "ipp-usb.8",
    "ipp-usb.conf",
    "LICENSE",
    "vendor/github.com/OpenPrinting/goipp/LICENSE",
    "systemd-udev/71-ipp-usb.rules",
    "systemd-udev/ipp-usb.service",
    "ipp-usb-quirks/default.conf",
    "ipp-usb-quirks/HP.conf",
    "ipp-usb-quirks/README",
)


class ElementTests(unittest.TestCase):
    def test_the_image_depends_on_ipp_usb(self) -> None:
        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        self.assertRegex(deps, r"(?m)^  - bluefin/ipp-usb\.bst$")

    def test_install_commands_ship_the_daemon_and_its_hotplug_files(self) -> None:
        _, _, block = ELEMENT.read_text().partition("  install-commands:\n")
        commands = [textwrap.dedent(c) for c in
                    re.findall(r"(?m)^  - \|\n((?:^    .*\n|^ *\n)+)", block)]
        self.assertTrue(commands, "element has no install-commands")
        with tempfile.TemporaryDirectory() as tmp:
            source, root = Path(tmp) / "source", Path(tmp) / "root"
            for name in UPSTREAM:
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name)
            script = "\n".join(commands)
            for variable, value in {
                "install-root": str(root), "indep-libdir": "/usr/lib",
                "bindir": "/usr/bin", "sysconfdir": "/etc",
                "datadir": "/usr/share", "mandir": "/usr/share/man",
                "install-extra": "",
            }.items():
                script = script.replace("%{" + variable + "}", value)
            subprocess.run(["bash", "-eu", "-c", script], cwd=source,
                           env={"PATH": os.environ["PATH"]}, check=True)
            for name in (BINARY, UNIT, RULES, "/etc/ipp-usb/ipp-usb.conf",
                         "/usr/share/ipp-usb/quirks/default.conf",
                         "/usr/share/ipp-usb/quirks/HP.conf",
                         "/usr/share/man/man8/ipp-usb.8",
                         "/usr/share/licenses/ipp-usb/LICENSE",
                         "/usr/share/licenses/ipp-usb/LICENSE.goipp"):
                self.assertTrue((root / name[1:]).is_file(), f"{name} is not installed")
            self.assertTrue(os.access(root / BINARY[1:], os.X_OK))


class SystemProofTests(unittest.TestCase):
    def run_proof(self, present: tuple[str, ...], mode: str = "required") -> str:
        text = PROOF.read_text()
        start = text.index('\necho "IPP over USB"\n') + 1
        section = text[start:text.index('\necho "', start)]
        with tempfile.TemporaryDirectory() as tmp:
            # The unit starts /sbin/ipp-usb, which merged-usr resolves to BINARY.
            names = {"/sbin/ipp-usb": BINARY, UNIT: UNIT, RULES: RULES}
            for name in names:
                section = section.replace(name, tmp + name)
            for name, installed in names.items():
                if installed in present:
                    path = Path(tmp + name)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("")
                    path.chmod(0o755)
            script = ('fails=0\nok() { echo "ok: $*"; }\n'
                      'fail() { echo "FAIL: $*"; fails=$((fails + 1)); }\n'
                      + section + '\necho "fails=$fails"\n')
            return subprocess.run(
                ["bash", "-uo", "pipefail", "-c", script],
                env={"PATH": os.environ["PATH"], "OHIO_SYSTEM_PROOF": mode},
                capture_output=True, text=True, check=True, timeout=30,
            ).stdout

    def test_passes_when_installed(self) -> None:
        self.assertIn("fails=0", self.run_proof((BINARY, UNIT, RULES)))

    def test_fails_for_each_missing_file(self) -> None:
        for missing in (BINARY, UNIT, RULES):
            with self.subTest(missing=missing):
                present = tuple(n for n in (BINARY, UNIT, RULES) if n != missing)
                self.assertIn("fails=1", self.run_proof(present))

    def test_an_older_payload_is_skipped_only_when_optional(self) -> None:
        self.assertIn("skipped", self.run_proof((), mode="optional"))
        self.assertIn("fails=3", self.run_proof(()))


if __name__ == "__main__":
    unittest.main()
