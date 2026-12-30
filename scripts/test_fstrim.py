#!/usr/bin/env python3
"""Check the weekly TRIM units (bluefin/fstrim.bst) and the fstrim section of
system-proof.sh that measures them on a booted system."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/bluefin/fstrim.bst"
FILES = ROOT / "files/fstrim"
PROOF = ROOT / "scripts/system-proof.sh"


def install(root: str) -> None:
    text = ELEMENT.read_text()
    _, _, block = text.partition("  install-commands:\n")
    commands = re.findall(r"(?m)^  - \|\n((?:^    .*\n|^ *\n)+)", block)
    if not commands:
        raise AssertionError("element has no install-commands block")
    script = "\n".join(textwrap.dedent(command) for command in commands)
    script = script.replace("%{install-root}", root).replace("%{indep-libdir}", "/usr/lib")
    subprocess.run(
        ["bash", "-eu", "-c", script],
        cwd=FILES,
        env={"PATH": os.environ["PATH"]},
        check=True,
    )


class ElementTests(unittest.TestCase):
    def test_installs_units_and_enables_the_timer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            install(tmp)
            systemd = Path(tmp) / "usr/lib/systemd"
            for unit in ("fstrim.service", "fstrim.timer"):
                path = systemd / "system" / unit
                self.assertEqual(path.stat().st_mode & 0o777, 0o644)
                self.assertNotRegex(path.read_text(), r"@\w+@")
            self.assertIn(
                "\nExecStart=/usr/bin/fstrim ",
                (systemd / "system/fstrim.service").read_text(),
            )
            self.assertEqual(
                (systemd / "system-preset/80-fstrim.preset").read_text(),
                "enable fstrim.timer\n",
            )

    def test_element_is_in_the_image(self) -> None:
        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        self.assertIn("\n  - bluefin/fstrim.bst\n", deps)


class ProofTests(unittest.TestCase):
    def run_proof(self, *, preset: bool, enabled: str, active: str, mode: str = "required") -> str:
        text = PROOF.read_text()
        start = text.index('echo "fstrim"')
        section = text[start:text.index('echo "Tuna extensions"', start)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "80-fstrim.preset"
            if preset:
                path.write_text("enable fstrim.timer\n")
            section = section.replace("/usr/lib/systemd/system-preset/80-fstrim.preset", str(path))
            script = textwrap.dedent(f"""\
                ok() {{ echo "ok: $*"; }}
                fail() {{ echo "FAIL: $*"; }}
                systemctl() {{
                    case "$1" in
                        is-enabled) echo {enabled} ;;
                        is-active) echo {active} ;;
                    esac
                }}
                """) + section
            return subprocess.run(
                ["bash", "-u", "-c", script],
                env={"PATH": os.environ["PATH"], "OHIO_SYSTEM_PROOF": mode},
                check=True,
                capture_output=True,
                text=True,
            ).stdout

    def test_enabled_and_waiting_passes(self) -> None:
        out = self.run_proof(preset=True, enabled="enabled", active="active")
        self.assertIn("ok: fstrim.timer is enabled and waiting", out)

    def test_disabled_or_inactive_fails(self) -> None:
        for enabled, active in (("disabled", "inactive"), ("enabled", "inactive")):
            out = self.run_proof(preset=True, enabled=enabled, active=active)
            self.assertIn(f"FAIL: fstrim.timer is {enabled}/{active}", out)

    def test_missing_units_fail_unless_the_payload_predates_them(self) -> None:
        out = self.run_proof(preset=False, enabled="", active="inactive")
        self.assertIn("FAIL:", out)
        out = self.run_proof(preset=False, enabled="", active="inactive", mode="optional")
        self.assertIn("skipped:", out)
        self.assertNotIn("FAIL:", out)


if __name__ == "__main__":
    unittest.main()
