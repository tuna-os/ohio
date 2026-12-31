#!/usr/bin/env python3
"""The stock tmpfiles.d override in bluefin-stack.bst and its boot-log check (#593)."""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
STACK = ROOT / "elements/oci/layers/bluefin-stack.bst"
PROOF = ROOT / "scripts/system-proof.sh"

# As systemd ships them.
HOME_CONF = "# See tmpfiles.d(5) for details.\n\nQ /home 0755 - - -\nq /srv 0755 - - -\n"
ROOT_CONF = "# See tmpfiles.d(5) for details.\n\nz / 555 - - -\n"
# As gnome-build-meta's bootc-config.bst ships it (the lines that matter here).
BOOTC_CONF = "d /var/home 0755 root root -\nd /var/srv 0755 root root -\n"
SRV_ERROR = '"/srv" already exists and is not a directory.'
ROOT_ERROR = "fchmod() of / failed: Read-only file system"
DUPLICATE = '/usr/lib/tmpfiles.d/home.conf:11: Duplicate line for path "/var/srv", ignoring.'


def _rules(text: str) -> list[str]:
    return [line for line in text.splitlines() if line and not line.startswith("#")]


class OverrideTests(unittest.TestCase):
    """The integration command, run against a copy of the stock files."""

    def command(self) -> str:
        blocks = re.findall(r"^      - \|\n((?:(?:        .*)?\n)+)", STACK.read_text(), re.M)
        found = [b for b in blocks if "tmpfiles.d" in b]
        self.assertEqual(len(found), 1, "one integration command overrides tmpfiles.d")
        return textwrap.dedent(found[0])

    def run_command(
        self, home: str | None, root: str | None, bootc: str | None = BOOTC_CONF
    ) -> tuple[int, dict[str, str]]:
        with tempfile.TemporaryDirectory() as tmp:
            files = {"home.conf": home, "root.conf": root, "10-bootc.conf": bootc}
            for name, text in files.items():
                if text is not None:
                    (Path(tmp) / name).write_text(text)
            script = self.command().replace("/usr/lib/tmpfiles.d", tmp)
            r = subprocess.run(["sh", "-e", "-c", script], capture_output=True, text=True, timeout=60)
            return r.returncode, {p.name: p.read_text() for p in Path(tmp).iterdir()}

    def test_stock_files_are_overridden(self) -> None:
        rc, files = self.run_command(HOME_CONF, ROOT_CONF)
        self.assertEqual(rc, 0)
        self.assertEqual(_rules(files["home.conf"]), ["Q /home 0755 - - -"])
        self.assertEqual(_rules(files["root.conf"]), [])
        # /var/srv keeps its one rule: a second, different one is logged and ignored.
        self.assertEqual(files["10-bootc.conf"], BOOTC_CONF)

    def test_missing_or_changed_stock_files_fail_the_build(self) -> None:
        for home, root, bootc in (
            (None, ROOT_CONF, BOOTC_CONF),
            (HOME_CONF, None, BOOTC_CONF),
            ("Q /home 0755 - - -\n", ROOT_CONF, BOOTC_CONF),
            (HOME_CONF, "# nothing\n", BOOTC_CONF),
            (HOME_CONF, ROOT_CONF, None),
            (HOME_CONF, ROOT_CONF, "d /var/home 0755 root root -\n"),
        ):
            with self.subTest(home=home, root=root, bootc=bootc):
                self.assertNotEqual(self.run_command(home, root, bootc)[0], 0)


class ProofTests(unittest.TestCase):
    """The Boot tmpfiles section of system-proof.sh, run against stubs."""

    def prove(self, log: str, *, stock: bool = False, optional: bool = False, status: int = 0) -> str:
        text = PROOF.read_text()
        start = text.index('echo "Boot tmpfiles"')
        section = text[start:text.index('echo "LocalSearch"')]
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "home.conf"
            conf.write_text(HOME_CONF if stock else "Q /home 0755 - - -\n")
            script = (
                'fails=0\nok() { echo "  ok: $*"; }\n'
                'fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }\n'
                f'journal() {{ printf "%s\\n" "$LOG"; return {status}; }}\n'
                + section.replace("/usr/lib/tmpfiles.d/home.conf", str(conf))
                + 'echo "fails=$fails"\n'
            )
            env = {"PATH": "/usr/bin:/bin", "LOG": log}
            if optional:
                env["OHIO_SYSTEM_PROOF"] = "optional"
            r = subprocess.run(["bash", "-uc", script], env=env, capture_output=True, text=True, timeout=60)
            return r.stdout + r.stderr

    def test_clean_boot_passes(self) -> None:
        self.assertIn("fails=0", self.prove("an unrelated line"))

    def test_each_error_fails(self) -> None:
        for line in (SRV_ERROR, ROOT_ERROR, DUPLICATE):
            with self.subTest(line):
                output = self.prove(line)
                self.assertIn("fails=1", output)
                self.assertIn(line, output)

    def test_unreadable_journal_fails(self) -> None:
        self.assertIn("fails=1", self.prove("", status=1))

    def test_payload_without_the_override(self) -> None:
        self.assertIn("fails=0", self.prove(SRV_ERROR, stock=True, optional=True))
        # An image that must have the override cannot skip the check.
        self.assertIn("fails=1", self.prove(SRV_ERROR, stock=True))


if __name__ == "__main__":
    unittest.main()
