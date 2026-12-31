#!/usr/bin/env python3
"""tuna/tuna-setup.bst: the first-login launcher and the element's wiring."""
from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ROOT / "files/tuna/tuna-setup"
ELEMENT = ROOT / "elements/tuna/tuna-setup.bst"


class LauncherTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.config_home = self.dir / "config"
        self.config_home.mkdir()
        self.record = self.dir / "record"
        self.conf = self.dir / "initial-setup.conf"
        self.write_program("gnome-initial-setup", "echo gnome-initial-setup $@ >>$RECORD\n")

    def write_program(self, name: str, body: str) -> None:
        path = self.dir / name
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def launch(self, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
        environment = {
            "PATH": f"{self.dir}:/usr/bin:/bin",
            "RECORD": str(self.record),
            "XDG_CONFIG_HOME": str(self.config_home),
            "TUNA_INITIAL_SETUP_CONF": str(self.conf),
            "GNOME_INITIAL_SETUP": str(self.dir / "gnome-initial-setup"),
            **env,
        }
        return subprocess.run(["/bin/sh", str(FILES / "tuna-initial-setup"), *args],
                              env=environment, capture_output=True, text=True)

    def started(self) -> list[str]:
        return self.record.read_text().splitlines() if self.record.exists() else []

    def install_tuna_setup(self, exit_status: int, writes_stamp: bool) -> None:
        stamp = "".join(f"echo yes >{self.config_home}/gnome-initial-setup-{name}\n"
                        for name in ("done", "ai-assistant-done")) if writes_stamp else ""
        self.write_program("tuna-setup", f"echo tuna-setup $@ >>$RECORD\n{stamp}exit {exit_status}\n")

    def test_shipped_default_is_tuna_setup(self) -> None:
        self.conf.write_text((FILES / "initial-setup.conf").read_text())
        self.install_tuna_setup(0, True)
        self.launch()
        self.assertEqual(self.started(), ["tuna-setup --existing-user"])

    def test_shipped_default_sets_up_a_new_computer_with_tuna_setup(self) -> None:
        self.conf.write_text((FILES / "initial-setup.conf").read_text())
        self.install_tuna_setup(0, True)
        self.launch("--new-user")
        self.assertEqual(self.started(), ["tuna-setup"])

    def test_new_account_setup_has_its_own_setting(self) -> None:
        self.conf.write_text("app=tuna-setup\nnew_account_app=gnome\n")
        self.install_tuna_setup(0, True)
        self.launch("--new-user")
        self.assertEqual(self.started(), ["gnome-initial-setup"])

    def test_new_account_setup_that_quits_early_falls_back(self) -> None:
        self.conf.write_text("new_account_app=tuna-setup\n")
        self.install_tuna_setup(1, False)
        self.launch("--new-user")
        self.assertEqual(self.started(), ["tuna-setup", "gnome-initial-setup"])

    def test_first_login_after_new_account_setup_still_falls_back(self) -> None:
        self.conf.write_text("app=tuna-setup\n")
        (self.config_home / "gnome-initial-setup-done").write_text("yes")
        self.install_tuna_setup(1, False)
        self.launch()
        self.assertEqual(self.started(), ["tuna-setup --existing-user", "gnome-initial-setup --existing-user"])

    def test_configured_app_runs_in_existing_user_mode(self) -> None:
        self.conf.write_text("app=tuna-setup\n")
        self.install_tuna_setup(0, True)
        self.assertEqual(self.launch().returncode, 0)
        self.assertEqual(self.started(), ["tuna-setup --existing-user"])

    def test_environment_overrides_the_file(self) -> None:
        self.conf.write_text("app=gnome\n")
        self.install_tuna_setup(0, True)
        self.launch(TUNA_INITIAL_SETUP="tuna-setup")
        self.assertEqual(self.started(), ["tuna-setup --existing-user"])

    def test_missing_binary_falls_back(self) -> None:
        self.conf.write_text("app=tuna-setup\n")
        self.launch()
        self.assertEqual(self.started(), ["gnome-initial-setup --existing-user"])

    def test_failure_before_the_done_stamp_falls_back(self) -> None:
        self.conf.write_text("app=tuna-setup\n")
        self.install_tuna_setup(1, False)
        self.launch()
        self.assertEqual(self.started(), ["tuna-setup --existing-user", "gnome-initial-setup --existing-user"])

    def test_failure_after_the_done_stamp_does_not_start_both(self) -> None:
        self.conf.write_text("app=tuna-setup\n")
        self.install_tuna_setup(1, True)
        self.assertEqual(self.launch().returncode, 1)
        self.assertEqual(self.started(), ["tuna-setup --existing-user"])


class ElementTests(unittest.TestCase):
    def test_drop_in_replaces_the_first_login_command(self) -> None:
        drop_in = (FILES / "10-tuna-setup.conf").read_text().splitlines()
        self.assertEqual(drop_in, ["[Service]", "ExecStart=", "ExecStart=/usr/libexec/tuna-initial-setup"])
        element = ELEMENT.read_text()
        self.assertIn("gnome-initial-setup-first-login.service.d/10-tuna-setup.conf", element)
        self.assertTrue(os.access(FILES / "tuna-initial-setup", os.X_OK))

    def test_drop_in_replaces_the_new_account_command(self) -> None:
        drop_in = (FILES / "10-tuna-setup-new-user.conf").read_text().splitlines()
        self.assertEqual(drop_in[-1], "ExecStart=/usr/libexec/tuna-initial-setup --new-user")
        self.assertIn("/gnome-initial-setup.service.d/10-tuna-setup.conf", ELEMENT.read_text())

    def test_image_installs_the_element(self) -> None:
        self.assertIn("- tuna/tuna-setup.bst", (ROOT / "elements/bluefin/deps.bst").read_text())

    def test_every_crate_is_pinned_by_checksum(self) -> None:
        element = ELEMENT.read_text()
        self.assertEqual(element.count("kind: registry"), element.count("    sha: "))
        self.assertIn("kind: registry", element)


if __name__ == "__main__":
    unittest.main()
