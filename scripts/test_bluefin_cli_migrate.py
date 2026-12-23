#!/usr/bin/env python3
"""Offline tests for tuna/bluefin-cli-migrate.bst and ohio-bluefin-cli-migrate."""
from __future__ import annotations

import configparser
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/bluefin-cli-migrate/ohio-bluefin-cli-migrate"
SERVICE = ROOT / "files/tuna/bluefin-cli-migrate/ohio-bluefin-cli-migrate.service"
ELEMENT = ROOT / "elements/tuna/bluefin-cli-migrate.bst"

OLD_TAP = "ublue-os/experimental-tap"
NEW_TAP = "tuna-os/tap"
FORMULA = f"{NEW_TAP}/bluefin-cli"
MANUAL_COMMANDS = (
    "brew tap tuna-os/tap",
    "brew uninstall --ignore-dependencies bluefin-cli",
    "brew install tuna-os/tap/bluefin-cli",
)
MIGRATION = [
    ["tap", NEW_TAP],
    ["trust", "--formula", FORMULA],
    ["fetch", "--formula", FORMULA],
    ["uninstall", "--ignore-dependencies", "bluefin-cli"],
    ["install", "--formula", FORMULA],
]

# Logs each call and mirrors what uninstall and install do to the keg.
FAKE_BREW = """#!{python}
import json
from pathlib import Path
import shutil
import sys

prefix = Path({prefix!r})
argv = sys.argv[1:]
with (prefix / "calls").open("a") as log:
    log.write(json.dumps(argv) + "\\n")
if argv[0] in {fail!r}:
    sys.exit(1)
keg = prefix / "opt/bluefin-cli"
if argv[0] == "uninstall":
    shutil.rmtree(keg)
if argv[0] == "install":
    keg.mkdir(parents=True)
    (keg / "INSTALL_RECEIPT.json").write_text('{{"source": {{"tap": "tuna-os/tap"}}}}')
"""


class BluefinCliMigrateTests(unittest.TestCase):
    """Tests for packaging wiring and the per-user bluefin-cli migration."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.home.mkdir()
        self.prefix = Path(tmp.name) / "linuxbrew"
        (self.prefix / "Cellar").mkdir(parents=True)

    def install_brew(self, *fail: str) -> None:
        brew = self.prefix / "bin/brew"
        brew.parent.mkdir(exist_ok=True)
        brew.write_text(
            FAKE_BREW.format(python=sys.executable, prefix=str(self.prefix), fail=fail)
        )
        brew.chmod(0o755)

    def install_cli(self, receipt: str) -> None:
        keg = self.prefix / "opt/bluefin-cli"
        keg.mkdir(parents=True)
        (keg / "INSTALL_RECEIPT.json").write_text(receipt)

    def install_cli_from(self, tap: str) -> None:
        self.install_cli(json.dumps({"source": {"tap": tap}}))

    def tap(self) -> str:
        receipt = self.prefix / "opt/bluefin-cli/INSTALL_RECEIPT.json"
        return json.loads(receipt.read_text())["source"]["tap"]

    def migrate(self) -> tuple[list[list[str]], str]:
        """Run the hook once; return the brew calls it made and its output."""
        log = self.prefix / "calls"
        log.unlink(missing_ok=True)
        env = {k: v for k, v in os.environ.items() if k != "XDG_STATE_HOME"}
        res = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--prefix", str(self.prefix)],
            env={**env, "HOME": str(self.home)},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        calls = log.read_text().splitlines() if log.exists() else []
        return [json.loads(call) for call in calls], res.stdout + res.stderr

    def assert_manual_commands(self, output: str) -> None:
        for command in MANUAL_COMMANDS:
            self.assertIn(command, output)

    def test_element_service_and_justfile_wiring(self) -> None:
        self.assertTrue(SCRIPT.stat().st_mode & stat.S_IXUSR)
        element = ELEMENT.read_text(encoding="utf-8")
        for expected in (
            "path: files/tuna/bluefin-cli-migrate",
            "freedesktop-sdk.bst:components/python3.bst",
            '%{prefix}/libexec/ohio-bluefin-cli-migrate"',
            '%{indep-libdir}/systemd/user/ohio-bluefin-cli-migrate.service"',
            '%{indep-libdir}/systemd/user/default.target.wants/ohio-bluefin-cli-migrate.service"',
        ):
            self.assertIn(expected, element)
        deps = (ROOT / "elements/bluefin/deps.bst").read_text(encoding="utf-8")
        self.assertIn("  - tuna/bluefin-cli-migrate.bst\n", deps)
        justfile = (ROOT / "Justfile").read_text(encoding="utf-8")
        self.assertIn("scripts.test_bluefin_cli_migrate", justfile)

        service = configparser.RawConfigParser(strict=False)
        service.optionxform = str
        service.read(SERVICE, encoding="utf-8")
        self.assertEqual(
            service["Service"]["ExecStart"],
            "/usr/libexec/ohio-bluefin-cli-migrate --wait-online",
        )
        # A oneshot would hold default.target for the whole download.
        self.assertEqual(service["Service"]["Type"], "exec")
        self.assertEqual(service["Install"]["WantedBy"], "default.target")

    def test_readme_lists_the_manual_commands(self) -> None:
        self.assert_manual_commands((ROOT / "README.md").read_text(encoding="utf-8"))

    def test_moves_experimental_tap_install_once(self) -> None:
        self.install_brew()
        self.install_cli_from(OLD_TAP)
        calls, _ = self.migrate()
        self.assertEqual(calls, MIGRATION)
        self.assertEqual(self.tap(), NEW_TAP)
        self.assertEqual(self.migrate(), ([], ""))

    def test_leaves_other_states_alone(self) -> None:
        self.install_brew()
        self.assertEqual(self.migrate(), ([], ""), "bluefin-cli not installed")
        for receipt in (
            '{"source": {"tap": "tuna-os/tap"}}',
            '{"source": {"tap": "someone/else"}}',
            '{"source": {"tap": null}}',
            '{"source": null}',
            "[]",
            "not json",
        ):
            with self.subTest(receipt=receipt):
                self.install_cli(receipt)
                self.assertEqual(self.migrate(), ([], ""))
                (self.prefix / "opt/bluefin-cli/INSTALL_RECEIPT.json").unlink()
                (self.prefix / "opt/bluefin-cli").rmdir()

    def test_without_brew(self) -> None:
        self.assertEqual(self.migrate(), ([], ""), "nothing to migrate")
        self.install_cli_from(OLD_TAP)
        calls, output = self.migrate()
        self.assertEqual(calls, [])
        self.assert_manual_commands(output)

    def test_brew_without_trust_command_still_migrates(self) -> None:
        self.install_brew("trust")
        self.install_cli_from(OLD_TAP)
        self.assertEqual(self.migrate()[0], MIGRATION)
        self.assertEqual(self.tap(), NEW_TAP)

    def test_failure_before_uninstall_keeps_the_old_install(self) -> None:
        for step in ("tap", "fetch", "uninstall"):
            with self.subTest(step=step):
                self.install_brew(step)
                if step == "tap":
                    self.install_cli_from(OLD_TAP)
                calls, output = self.migrate()
                self.assertEqual(calls[-1][0], step)
                self.assert_manual_commands(output)
                self.assertEqual(self.tap(), OLD_TAP)

    def test_failed_install_is_retried_at_the_next_login(self) -> None:
        self.install_brew("install")
        self.install_cli_from(OLD_TAP)
        calls, output = self.migrate()
        self.assertEqual(calls, MIGRATION)
        self.assert_manual_commands(output)

        self.install_brew()
        calls, _ = self.migrate()
        self.assertEqual(calls, [c for c in MIGRATION if c[0] != "uninstall"])
        self.assertEqual(self.tap(), NEW_TAP)

        # Finished: a later deliberate uninstall is not undone.
        (self.prefix / "opt/bluefin-cli/INSTALL_RECEIPT.json").unlink()
        (self.prefix / "opt/bluefin-cli").rmdir()
        self.assertEqual(self.migrate(), ([], ""))

    @unittest.skipIf(os.geteuid() == 0, "root can write everywhere")
    def test_skips_users_who_cannot_write_the_prefix(self) -> None:
        self.install_brew()
        self.install_cli_from(OLD_TAP)
        cellar = self.prefix / "Cellar"
        cellar.chmod(0o555)
        self.addCleanup(cellar.chmod, 0o755)
        self.assertEqual(self.migrate(), ([], ""))


if __name__ == "__main__":
    unittest.main()
