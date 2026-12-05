#!/usr/bin/env python3
"""Regression coverage for shipped desktop defaults and the preinstall probe."""

import ast
import configparser
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CONDITION = ROOT / "files/service-overrides/flatpak-preinstall.service.d/condition-check.conf"
EXTENSIONS = ROOT / "elements/bluefin/shell-extensions/disable-ext-validator.bst"


class FlatpakPreinstallTests(unittest.TestCase):
    def run_condition(self, status: int | None) -> tuple[int, list[str]]:
        # Execute the actual unit's condition, not a copy of its implementation.
        commands = [
            line.split("=", 1)[1]
            for line in CONDITION.read_text().splitlines()
            if line.startswith("ExecCondition=")
        ]
        self.assertEqual(len(commands), 1)
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            log = temp / "arguments"
            if status is not None:
                binary = temp / "flatpak"
                binary.write_text(
                    '#!/bin/sh\n'
                    'printf "%s\\n" "$@" > "$PROBE_LOG"\n'
                    '[ "$#" -eq 2 ] && [ "$1" = preinstall ] && '
                    '[ "$2" = --help ] || exit 99\n'
                    # Successful help need not mention an English command name.
                    'printf "Aide disponible\\n"\n'
                    'exit "$PROBE_STATUS"\n'
                )
                binary.chmod(0o755)
            result = subprocess.run(
                shlex.split(commands[0]),
                env={
                    **os.environ,
                    "PATH": str(temp),
                    "PROBE_LOG": str(log),
                    "PROBE_STATUS": str(status),
                },
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            arguments = log.read_text().splitlines() if log.exists() else []
        return result.returncode, arguments

    def test_supported_preinstall_is_not_skipped(self) -> None:
        status, arguments = self.run_condition(0)
        self.assertEqual(status, 0)
        self.assertEqual(arguments, ["preinstall", "--help"])

    def test_older_flatpak_skips_without_installing(self) -> None:
        status, arguments = self.run_condition(1)
        self.assertEqual(status, 1)
        self.assertEqual(arguments, ["preinstall", "--help"])

    def test_missing_flatpak_does_not_pass(self) -> None:
        status, arguments = self.run_condition(None)
        self.assertNotEqual(status, 0)
        self.assertEqual(arguments, [])

    def test_probe_error_is_not_mistaken_for_success(self) -> None:
        status, _ = self.run_condition(255)
        self.assertEqual(status, 255)


class DesktopDefaultsTests(unittest.TestCase):
    def enabled_extensions(self) -> list[str]:
        matches = re.findall(r"^\s*enabled-extensions=(\[.*\])$", EXTENSIONS.read_text(), re.M)
        self.assertEqual(len(matches), 1)
        return ast.literal_eval(matches[0])

    def test_personal_integrations_are_opt_in_with_backends_shipped(self) -> None:
        enabled = self.enabled_extensions()
        for uuid in (
            "syncthing-toggle@rehhouari.github.com",
            "syncthing-toggle@projectbluefin.io",
            "tailscale-gnome-qs@tailscale-qs.github.io",
            "quicksettings-audio-devices-hider@marcinjahn.com",
            "quicksettings-audio-devices-renamer@marcinjahn.com",
            "power-status-color@projectbluefin.io",
        ):
            self.assertNotIn(uuid, enabled)
        self.assertIn("bluefin/syncthing.bst", (ROOT / "elements/bluefin/shell-extensions/syncthing-toggle.bst").read_text())
        self.assertIn("bluefin/tailscale-setup.bst", (ROOT / "elements/bluefin/shell-extensions/tailscale-qs.bst").read_text())
        # Native backends and interactive authorization ship with their controls.
        stack = (ROOT / "elements/bluefin/gnome-shell-extensions.bst").read_text()
        self.assertIn("bluefin/shell-extensions/syncthing-toggle.bst", stack)
        self.assertIn("bluefin/shell-extensions/tailscale-qs.bst", stack)
        self.assertIn("bluefin/tailscale.bst", (ROOT / "elements/bluefin/deps.bst").read_text())

    def test_budslink_and_supported_tiling_remain_enabled(self) -> None:
        enabled = self.enabled_extensions()
        self.assertIn("BudsLink-Companion@maniacx.github.com", enabled)
        self.assertIn("tilingshell@ferrarodomenico.com", enabled)
        self.assertIn("fuzzy-application-search@mkhl.codeberg.page", enabled)
        self.assertEqual(len(enabled), len(set(enabled)))
        self.assertNotIn("dakota-desktop-extensions", EXTENSIONS.read_text())
        self.assertFalse((ROOT / "files/desktop-integration").exists())

    def test_vicinae_package_and_keyboard_override_are_removed(self) -> None:
        self.assertFalse((ROOT / "elements/bluefin/vicinae.bst").exists())
        self.assertNotIn("vicinae", (ROOT / "elements/bluefin/deps.bst").read_text())
        keybindings = (ROOT / "files/dconf/06-dakota-keybindings").read_text()
        self.assertNotIn("vicinae", keybindings.lower())
        self.assertNotIn("switch-input-source=", keybindings)
        self.assertIn("command='/usr/bin/xdg-terminal-exec'", keybindings)

    def test_tuna_gets_gnome_shell_and_mutter_schemas_and_shortcut_lists(self) -> None:
        """Tuna honours these keys only when their schemas are installed,
        and GNOME Settings lists a shortcut only when its schema is."""
        element = (ROOT / "elements/tuna/gnome-keybinding-schemas.bst").read_text()
        for name in (
            "org.gnome.shell.gschema.xml",
            "org.gnome.mutter.gschema.xml",
            "org.gnome.mutter.wayland.gschema.xml",
            "00_org.gnome.shell.gschema.override",
            "50-gnome-shell-launchers.xml",
            "50-gnome-shell-screenshots.xml",
            "50-gnome-shell-system.xml",
            "50-mutter-navigation.xml",
            "50-mutter-system.xml",
            "50-mutter-windows.xml",
        ):
            self.assertIn(name, element)
        # Tuna keeps Super+Escape fixed: Settings must not offer it.
        self.assertNotIn("50-mutter-wayland.xml", element.split("config:")[1])
        # Only the files: GNOME Shell and Mutter stay out of the image.
        self.assertIn("gnome-build-meta.bst:core/gnome-shell.bst", element.split("depends:")[1].split("variables:")[0])
        self.assertNotIn("\ndepends:", element)
        self.assertIn("tuna/gnome-keybinding-schemas.bst", (ROOT / "elements/bluefin/deps.bst").read_text())


@unittest.skipUnless(shutil.which("jq"), "jq is required to exercise the BST metadata guard")
class OfficeSuitePreinstallTests(unittest.TestCase):
    """The TunaOS office suite ships as preinstalled Flatpaks (tuna/office-suite.bst)."""

    SOURCE = ROOT / "files/tuna/office-suite"
    APPS = ("org.tunaos.letters", "org.tunaos.tables", "org.tunaos.decks")

    def parse(self, path: Path) -> configparser.ConfigParser:
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        parser.read_string(path.read_text())
        return parser

    def test_preinstall_names_the_three_apps_from_master(self) -> None:
        parser = self.parse(self.SOURCE / "org.tunaos.office.preinstall")
        self.assertEqual(
            parser.sections(), [f"Flatpak Preinstall {app}" for app in self.APPS]
        )
        for section in parser.sections():
            # The tuna-os remote publishes one branch, master (DefaultBranch).
            self.assertEqual(parser[section]["Branch"], "master")
            self.assertEqual(parser[section]["IsRuntime"], "false")

    def test_remote_is_the_tuna_os_oci_remote_the_live_iso_uses(self) -> None:
        repo = self.parse(self.SOURCE / "tuna-os.flatpakrepo")["Flatpak Repo"]
        self.assertEqual(repo["Url"], "oci+https://tunaos.org/flatpak")
        self.assertEqual(repo["DefaultBranch"], "master")
        self.assertEqual(repo["AuthenticatorName"], "org.flatpak.Authenticator.Oci")
        # flatpak names a remotes.d remote after its file: the live ISO's
        # `flatpak remote-add ... tuna-os` and this file must agree.
        self.assertIn(
            "tuna-os https://tunaos.org/flatpak/tuna-os.flatpakrepo",
            " ".join(
                (ROOT / "ohio/src/install-flatpaks.sh").read_text().replace("\\\n", " ").split()
            ),
        )

    def test_element_installs_both_files_and_is_in_the_image(self) -> None:
        element = (ROOT / "elements/tuna/office-suite.bst").read_text()
        self.assertIn('%{datadir}/flatpak/remotes.d/tuna-os.flatpakrepo"', element)
        self.assertIn(
            '%{datadir}/flatpak/preinstall.d/org.tunaos.office.preinstall"', element
        )
        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        self.assertIn("  - tuna/office-suite.bst\n", deps)

    def test_no_file_type_default_points_at_the_pre_alpha_suite(self) -> None:
        for path in ROOT.joinpath("files").rglob("*mimeapps.list"):
            text = path.read_text()
            for app in self.APPS:
                self.assertNotIn(app, text, path)


class TilingCompatibilityTests(unittest.TestCase):
    def check_metadata(
        self, versions: list[str], uuid: str = "tilingshell@ferrarodomenico.com"
    ) -> int:
        element = ROOT / "elements/bluefin/shell-extensions/tilingshell.bst"
        commands = [
            line.strip() for line in element.read_text().splitlines()
            if line.strip().startswith("jq -e ")
        ]
        self.assertEqual(len(commands), 1)
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "metadata.json").write_text(
                json.dumps({"uuid": uuid, "shell-version": versions})
            )
            result = subprocess.run(
                ["/bin/sh", "-c", commands[0]],
                cwd=directory,
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
        return result.returncode

    def test_shell_51_package_is_accepted(self) -> None:
        self.assertEqual(self.check_metadata(["45", "46", "47", "48", "49", "50", "51"]), 0)

    def test_old_shell_50_package_is_rejected(self) -> None:
        self.assertNotEqual(self.check_metadata(["45", "46", "47", "48", "49", "50"]), 0)

    def test_wrong_extension_is_rejected(self) -> None:
        self.assertNotEqual(self.check_metadata(["51"], uuid="wrong@example.com"), 0)


if __name__ == "__main__":
    unittest.main()
