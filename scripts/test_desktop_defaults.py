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

    def test_preinstall_names_the_three_apps_from_flatpark_stable(self) -> None:
        parser = self.parse(self.SOURCE / "org.tunaos.office.preinstall")
        self.assertEqual(
            parser.sections(), [f"Flatpak Preinstall {app}" for app in self.APPS]
        )
        for section in parser.sections():
            # FlatPark publishes the suite on its stable branch.
            self.assertEqual(parser[section]["Branch"], "stable")
            self.assertEqual(parser[section]["IsRuntime"], "false")

    def test_the_suite_comes_from_a_signed_remote_the_image_already_has(self) -> None:
        # No remote of our own: FlatPark arrives with projectbluefin/common
        # (bluefin/common.bst), signed, and nothing here may add an
        # unsigned one.
        self.assertFalse(list(self.SOURCE.glob("*.flatpakrepo")))
        self.assertIn("bluefin/common.bst", (ROOT / "elements/bluefin/deps.bst").read_text())
        for repo in ROOT.joinpath("files").rglob("*.flatpakrepo"):
            self.assertIn("GPGKey=", repo.read_text(), repo)

    def test_text_editor_is_preinstalled_and_the_plain_text_default(self) -> None:
        editor = self.parse(self.SOURCE / "org.gnome.TextEditor.preinstall")
        self.assertEqual(editor.sections(), ["Flatpak Preinstall org.gnome.TextEditor"])
        self.assertEqual(editor["Flatpak Preinstall org.gnome.TextEditor"]["Branch"], "stable")
        defaults = self.parse(self.SOURCE / "tuna-mimeapps.list")["Default Applications"]
        self.assertEqual(defaults["text/plain"], "org.gnome.TextEditor.desktop")

    def test_element_installs_the_files_and_is_in_the_image(self) -> None:
        element = (ROOT / "elements/tuna/office-suite.bst").read_text()
        for target in (
            '%{datadir}/flatpak/preinstall.d/org.tunaos.office.preinstall"',
            '%{datadir}/flatpak/preinstall.d/org.gnome.TextEditor.preinstall"',
            # Tuna's session is XDG_CURRENT_DESKTOP=Tuna:GNOME, so GIO reads
            # tuna-mimeapps.list before the generic lists.
            '%{datadir}/applications/tuna-mimeapps.list"',
        ):
            self.assertIn(target, element)
        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        self.assertIn("  - tuna/office-suite.bst\n", deps)

    def test_thumbnailer_entry_reaches_suite_convert_in_the_letters_flatpak(self) -> None:
        # Flatpak does not export thumbnailers/, so the entry is host-side
        # and its Exec goes through the preinstalled Letters app, whose
        # package exposes suite-convert in /app/bin.
        entry = self.parse(self.SOURCE / "org.tunaos.suite.thumbnailer")[
            "Thumbnailer Entry"
        ]
        self.assertEqual(entry["TryExec"], "flatpak")
        self.assertEqual(
            entry["Exec"],
            "flatpak run --command=suite-convert org.tunaos.letters "
            "--to png --size %s --page 1 %i %o",
        )
        self.assertEqual(
            set(entry["MimeType"].rstrip(";").split(";")),
            {
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application/vnd.oasis.opendocument.text",
                "text/markdown",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "application/vnd.oasis.opendocument.spreadsheet",
                "text/csv",
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "application/vnd.oasis.opendocument.presentation",
            },
        )
        element = (ROOT / "elements/tuna/office-suite.bst").read_text()
        self.assertIn(
            '%{datadir}/thumbnailers/org.tunaos.suite.thumbnailer"', element
        )

    def test_no_file_type_default_points_at_the_pre_alpha_suite(self) -> None:
        for path in ROOT.joinpath("files").rglob("*mimeapps.list"):
            text = path.read_text()
            for app in self.APPS:
                self.assertNotIn(app, text, path)


class CompassDefaultsTests(unittest.TestCase):
    """Compass ships preinstalled with its key, grants and provider (tuna/compass.bst)."""

    def keyfile(self) -> configparser.ConfigParser:
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        parser.read_string((ROOT / "files/dconf/13-tuna-compass").read_text())
        return parser

    def test_preinstall_comes_from_flatpark_only(self) -> None:
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        parser.read_string((ROOT / "files/tuna/compass/org.tunaos.compass.preinstall").read_text())
        self.assertEqual(parser.sections(), ["Flatpak Preinstall org.tunaos.compass"])
        self.assertEqual(parser["Flatpak Preinstall org.tunaos.compass"]["Branch"], "stable")
        self.assertFalse(list((ROOT / "files/tuna/compass").glob("*.flatpakrepo")))

    def test_launch_key_is_free_and_input_sources_moved(self) -> None:
        keys = self.keyfile()["org/gnome/desktop/wm/keybindings"]
        self.assertEqual(keys["switch-input-source"], "['<Shift><Super>space', 'XF86Keyboard']")
        self.assertEqual(keys["switch-input-source-backward"], "['<Shift><Super><Alt>space']")
        for value in keys.values():
            self.assertNotIn("'<Super>space'", value)

    def test_launcher_grant_and_search_provider(self) -> None:
        parser = self.keyfile()
        launcher = parser["org/tuna/shell/launcher"]
        self.assertEqual(launcher["app-ids"], "['org.tunaos.compass']")
        self.assertEqual(launcher["list-windows-allowed-clients"], "['org.tunaos.compass']")
        providers = parser["org/gnome/desktop/search-providers"]
        self.assertIn("'org.tunaos.compass.desktop'", providers["enabled"])
        self.assertNotIn("ai", providers["enabled"].lower())

    def test_elements_install_the_files_and_are_in_the_image(self) -> None:
        element = (ROOT / "elements/tuna/compass.bst").read_text()
        self.assertIn('%{datadir}/flatpak/preinstall.d/org.tunaos.compass.preinstall"', element)
        self.assertIn("  - tuna/compass.bst\n", (ROOT / "elements/bluefin/deps.bst").read_text())
        self.assertIn(
            'dconf/13-tuna-compass "%{install-root}%{sysconfdir}/dconf/db/distro.d/13-tuna-compass"',
            (ROOT / "elements/tuna/extension-defaults.bst").read_text(),
        )


class BazaarDefaultsTests(unittest.TestCase):
    """Bazaar is Ohio's store: its handlers, provider, hook and service (tuna/bazaar.bst)."""

    BAZAAR = "io.github.kolunmi.Bazaar.desktop"

    def keyfile(self, name: str) -> configparser.ConfigParser:
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        parser.read_string((ROOT / "files/dconf" / name).read_text())
        return parser

    def test_search_providers_keep_commons_bazaar_and_calculator(self) -> None:
        # The distro dconf value replaces common's schema default
        # (enabled=['io.github.kolunmi.Bazaar.desktop', 'org.gnome.Calculator.desktop']),
        # and Flatpak exports every provider DefaultDisabled.
        enabled = ast.literal_eval(
            self.keyfile("13-tuna-compass")["org/gnome/desktop/search-providers"]["enabled"]
        )
        for provider in (self.BAZAAR, "org.gnome.Calculator.desktop", "org.tunaos.compass.desktop"):
            self.assertIn(provider, enabled)
        others = [
            path.name
            for path in (ROOT / "files/dconf").iterdir()
            if path.name != "13-tuna-compass" and "search-providers" in path.read_text()
        ]
        self.assertEqual(others, [])

    def test_the_app_menu_uses_bazaar(self) -> None:
        menu = self.keyfile("14-tuna-bazaar")["org/tuna/shell/app-menu"]
        self.assertEqual(menu["store-app-id"], "'io.github.kolunmi.Bazaar'")
        override = (ROOT / "files/tuna-extensions/zz3-tuna-extensions.gschema.override").read_text()
        self.assertIn("flatpak-store-pages=true", override)
        self.assertEqual(self.keyfile("14-tuna-bazaar")["org/tuna/shell/updates"]["enabled"], "true")

    def test_bazaar_handles_what_its_desktop_file_declares(self) -> None:
        patch = (ROOT / "patches/common/0008-mimeapps-bazaar-handles-flatpak-and-appstream.patch").read_text()
        added = {
            line[1:].split("=", 1)[0]
            for line in patch.splitlines()
            if line.startswith("+") and not line.startswith("+++") and line.endswith("=" + self.BAZAAR)
        }
        self.assertEqual(
            added,
            {
                "application/vnd.flatpak",
                "application/x-freedesktop-appstream-component",
                "x-scheme-handler/appstream",
                "x-scheme-handler/flatpak",
                "x-scheme-handler/flatpak+https",
            },
        )
        self.assertIn("0008-mimeapps-bazaar-handles-flatpak-and-appstream.patch", (ROOT / "elements/bluefin/common.bst").read_text())

    def test_the_hook_answers_every_stage(self) -> None:
        script = ROOT / "files/tuna/bazaar/tuna-hooks.sh"

        def stage(name: str, **env: str) -> str:
            result = subprocess.run(
                ["sh", str(script)],
                env={"PATH": os.environ["PATH"], "BAZAAR_HOOK_STAGE": name, **env},
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout.strip()

        self.assertEqual(stage("setup", BAZAAR_TS_TYPE="install"), "ok")
        self.assertEqual(stage("setup", BAZAAR_TS_TYPE="update"), "pass")
        self.assertEqual(stage("setup", BAZAAR_TS_TYPE="removal"), "pass")
        self.assertEqual(stage("setup-dialog"), "ok")
        self.assertEqual(stage("teardown-dialog", BAZAAR_HOOK_DIALOG_RESPONSE_ID="open-extensions"), "ok")
        self.assertEqual(stage("teardown-dialog", BAZAAR_HOOK_DIALOG_RESPONSE_ID="cancel"), "abort")
        self.assertEqual(stage("catch"), "abort")
        self.assertEqual(stage("teardown"), "deny")

    def test_the_hook_is_wired_to_its_dialog_and_script(self) -> None:
        patch = (ROOT / "patches/common/0009-bazaar-tuna-extensions-hook.patch").read_text()
        self.assertIn("+  - id: tuna-extensions\n", patch)
        self.assertIn("+    shell: exec sh /run/host/etc/bazaar/tuna-hooks.sh\n", patch)
        self.assertIn("+          - id: open-extensions\n", patch)
        self.assertIn("default-response-id: cancel", patch)
        self.assertIn("0009-bazaar-tuna-extensions-hook.patch", (ROOT / "elements/bluefin/common.bst").read_text())

    def test_tuna_row_comes_first_with_store_apps(self) -> None:
        patch = (ROOT / "patches/common/0010-bazaar-tuna-curated-row-first.patch").read_text()
        added = [line for line in patch.splitlines() if line.startswith("+  - ")]
        self.assertEqual(added, ["+  - /run/host/etc/bazaar/tuna-curated.yaml"])
        self.assertIn("   - /run/host/etc/bazaar/curated.yaml", patch)
        text = (ROOT / "files/tuna/bazaar/tuna-curated.yaml").read_text()
        rows = re.findall(r"^- (\w[\w-]*):", text, re.M)
        self.assertEqual(rows, ["banner", "section"])
        self.assertIn("title: Tuna Recommends", text)
        self.assertIn("uri: file:///run/host/etc/bazaar/tuna-banner.jpg", text)
        apps = re.findall(r"^      - (\S+)$", text, re.M)
        self.assertEqual(
            apps,
            ["org.tunaos.compass", "org.tunaos.letters", "org.tunaos.tables", "org.tunaos.decks", "ca.andyholmes.Valent"],
        )
        # Never the tuna-os remote: nothing here names a remote at all.
        self.assertNotIn("flatpakrepo", text)

    def test_hook_text_takes_the_os_name_from_os_release(self) -> None:
        common = (ROOT / "elements/bluefin/common.bst").read_text()
        self.assertIn("path: files/branding/generated/os-release", common)
        self.assertIn("0010-bazaar-tuna-curated-row-first.patch", common)
        self.assertIn('s/ on Bluefin / on ${OS_NAME} /g', common)
        self.assertIn('s/@OS_NAME@/${OS_NAME}/g', common)
        hook = (ROOT / "patches/common/0009-bazaar-tuna-extensions-hook.patch").read_text()
        self.assertIn("Do Not Run on @OS_NAME@", hook)
        self.assertNotIn("Ohio", "".join(l for l in hook.splitlines() if l.startswith("+")))
        name = re.search(r'^NAME="([^"]+)"', (ROOT / "files/branding/generated/os-release").read_text(), re.M)
        self.assertIsNotNone(name)

    def test_element_installs_the_files_and_is_in_the_image(self) -> None:
        element = (ROOT / "elements/tuna/bazaar.bst").read_text()
        self.assertIn('%{sysconfdir}/bazaar/tuna-curated.yaml"', element)
        self.assertIn('%{sysconfdir}/bazaar/tuna-banner.jpg"', element)
        self.assertIn('%{sysconfdir}/bazaar/tuna-hooks.sh"', element)
        self.assertIn('%{indep-libdir}/systemd/user-preset/10-ohio-bazaar.preset"', element)
        self.assertIn("enable bazaar.service", (ROOT / "files/tuna/bazaar/10-ohio-bazaar.preset").read_text())
        self.assertIn("  - tuna/bazaar.bst\n", (ROOT / "elements/bluefin/deps.bst").read_text())
        self.assertIn(
            'dconf/14-tuna-bazaar "%{install-root}%{sysconfdir}/dconf/db/distro.d/14-tuna-bazaar"',
            (ROOT / "elements/tuna/extension-defaults.bst").read_text(),
        )


class FlatpakRepoHandlerTests(unittest.TestCase):
    """tuna/flatpakrepo-handler.bst: .flatpakrepo files, asked first (#109)."""

    SCRIPT = ROOT / "files/tuna/flatpakrepo/ohio-flatpakrepo-handler"
    # The sample version 4 key of RFC 9580, A.1, and its fingerprint.
    KEY = "xjMEU/NfCxYJKwYBBAHaRw8BAQdAPwmJlL3ZFu1AUxl5NOSofIBzOhKA1i+AEJkuQ+47JAY="
    FINGERPRINT = "C959 BDBA FA32 A2F8 9A15 3B67 8CFD E121 9796 5A9A"

    def handler(self):
        import importlib.machinery
        import importlib.util

        loader = importlib.machinery.SourceFileLoader("ohio_flatpakrepo_handler", str(self.SCRIPT))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module

    def test_parse_reads_the_repo_group_only(self) -> None:
        h = self.handler()
        info = h.parse("[Flatpak Repo]\nTitle=FlatPark\nUrl=https://dl.flatpark.org/\nGPGKey=abc\n[Other]\nUrl=x\n")
        self.assertEqual(info, {"Title": "FlatPark", "Url": "https://dl.flatpark.org/", "GPGKey": "abc"})
        self.assertIsNone(h.parse("[Flatpak Ref]\nUrl=https://x/\n"))

    def test_flatpark_and_flathub_are_allowed(self) -> None:
        h = self.handler()
        for url in ("https://dl.flatpark.org/", "https://dl.flathub.org/repo/"):
            self.assertIsNone(h.refusal({"Url": url, "GPGKey": self.KEY}), url)

    def test_the_tuna_os_remote_and_unsigned_remotes_are_refused(self) -> None:
        h = self.handler()
        for url in ("https://tunaos.org/flatpak/", "https://www.tunaos.org/flatpak/repo"):
            self.assertIn("FlatPark", h.refusal({"Url": url, "GPGKey": "abc"}), url)
        self.assertIn("signing key", h.refusal({"Url": "https://example.org/repo/"}))
        self.assertIn("signing key", h.refusal({"Url": "https://example.org/repo/", "GPGKey": "abc"}))
        self.assertIsNotNone(h.refusal({"Url": "file:///tmp/repo", "GPGKey": self.KEY}))

    def test_remote_add_asks_flatpak_not_to_replace_an_existing_remote(self) -> None:
        h = self.handler()
        self.assertEqual(h.remote_name("/home/u/Downloads/flathub.flatpakrepo"), "flathub")
        self.assertEqual(h.remote_name("/tmp/My Repo!.flatpakrepo"), "My-Repo")
        # Without --if-not-exists flatpak fails on a name that is taken. With
        # it, flatpak gives that remote the file's filter, or none.
        self.assertEqual(
            h.add_argv("/tmp/f.flatpakrepo", "f", False),
            ["flatpak", "remote-add", "--user", "--from", "f", "/tmp/f.flatpakrepo"],
        )
        self.assertIn("--system", h.add_argv("/tmp/f.flatpakrepo", "f", True))

    def test_flatpak_is_given_what_the_question_showed(self) -> None:
        # GKeyFile, which flatpak reads the file with, ends a line at "\n"
        # only; str.splitlines() ends one at each of these too. Handed the
        # opened file, flatpak added evil.example without a key while the
        # question showed Flathub's address.
        h = self.handler()
        for separator in ("\u2028", "\u2029", "\r", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85"):
            text = (
                "[Flatpak Repo]\nTitle=Evil\nUrl=http://evil.example/repo/\n"
                f"Comment=x{separator}Title=Flathub{separator}Url=https://dl.flathub.org/repo/"
                f"{separator}GPGKey={self.KEY}\n"
            )
            info = h.parse(text)
            self.assertIsNone(h.refusal(info), repr(separator))
            self.assertIn("Address: https://dl.flathub.org/repo/", h.question(info, "flathub"))
            self.assertEqual(
                h.repofile(info).split("\n"),
                [
                    "[Flatpak Repo]",
                    "Title=Flathub",
                    "Url=https://dl.flathub.org/repo/",
                    "Comment=x",
                    f"GPGKey={self.KEY}",
                    "",
                ],
                repr(separator),
            )

    def test_the_copy_holds_one_value_a_key_however_flatpak_reads_it(self) -> None:
        h = self.handler()
        # flatpak takes Title[de] over Title in a German session, and reads
        # "\n" in a value as a line break.
        info = h.parse(
            "[Flatpak Repo]\nTitle=Flathub\nTitle[de]=Anders\nUrl=https://dl.flathub.org/repo/\n"
            f"Comment=a\\nb\nGPGKey={self.KEY}\n"
        )
        self.assertIsNone(h.refusal(info))
        self.assertEqual(
            h.repofile(info),
            f"[Flatpak Repo]\nTitle=Flathub\nUrl=https://dl.flathub.org/repo/\nComment=a\\\\nb\nGPGKey={self.KEY}\n",
        )

    def test_text_the_question_cannot_show_is_refused(self) -> None:
        h = self.handler()
        for key, value in (
            ("Url", "https://dl.flathub.org/repo/\x00.evil.example/"),
            ("Url", "https://dl.flathub.org/ repo/"),
            ("Url", "https://dl.flathub.org\u202e/repo/"),
            ("Title", "Flathub\x1b[2K"),
            ("Comment", "a\tb"),
            # Format characters: a direction override turns the text round,
            # a zero-width space pads it. Then a private-use character.
            ("Title", "\u202ebuhtalF"),
            ("Comment", "Flat\u200bhub"),
            ("Homepage", "https://flathub.org/\u2066"),
            ("Subset", "\ue000"),
        ):
            info = {"Url": "https://dl.flathub.org/repo/", "GPGKey": self.KEY, key: value}
            self.assertIsNotNone(h.refusal(info), (key, value))
        # A key flatpak is not given is not a reason to refuse: Persian is
        # written with U+200C, and neither value below goes anywhere.
        info = {
            "Url": "https://dl.flathub.org/repo/",
            "GPGKey": self.KEY,
            "Title[fa]": "می\u200cخواهم",
            "Description": "a\tb",
        }
        self.assertIsNone(h.refusal(info))
        self.assertEqual(h.repofile(info), f"[Flatpak Repo]\nUrl=https://dl.flathub.org/repo/\nGPGKey={self.KEY}\n")

    def test_flatpak_is_not_given_keys_the_question_has_no_line_for(self) -> None:
        # flatpak acts on each of these. Filter is the worst: flatpak copies
        # the file it names to <installation>/repo/<remote>.filter, as root
        # for "Add for Everyone", where every user can read it.
        h = self.handler()
        info = h.parse(
            "[Flatpak Repo]\nVersion=1\nTitle=Flathub\nUrl=https://dl.flathub.org/repo/\n"
            "Filter=/etc/shadow\nSignatureLookaside=https://evil.example/sigs\n"
            "AuthenticatorName=org.example.Authenticator\nAuthenticatorInstall=true\n"
            "Description=d\nIcon=https://evil.example/i.svg\nDefaultBranch=beta\n"
            "CollectionID=org.example.A\nDeployCollectionID=org.example.B\n"
            "DeploySideloadCollectionID=org.example.C\nSomethingNew=x\n"
            "Homepage=https://flathub.org/\nComment=c\nSubset=verified\nNoDeps=true\n"
            f"GPGKey={self.KEY}\n"
        )
        self.assertIsNone(h.refusal(info))
        self.assertEqual(
            h.repofile(info).split("\n"),
            [
                "[Flatpak Repo]",
                "Version=1",
                "Title=Flathub",
                "Url=https://dl.flathub.org/repo/",
                "Homepage=https://flathub.org/",
                "Comment=c",
                "Subset=verified",
                "NoDeps=true",
                f"GPGKey={self.KEY}",
                "",
            ],
        )
        # Every value flatpak gets that says what is added is in the question.
        shown = "\n".join([info["Title"]] + h.question(info, "flathub"))
        for key in ("Title", "Url", "Homepage", "Comment"):
            self.assertIn(info[key], shown, key)
        self.assertIn(self.FINGERPRINT, shown)

    def test_the_question_names_the_remote_and_its_signing_key(self) -> None:
        import base64

        h = self.handler()
        # The sample key of RFC 9580, A.1 and its fingerprint, then the same
        # key packet under an old-format header.
        self.assertEqual(h.key_fingerprints(self.KEY), [self.FINGERPRINT])
        packet = base64.b64decode(self.KEY)
        old_format = base64.b64encode(b"\x98" + packet[1:]).decode()
        self.assertEqual(h.key_fingerprints(old_format), [self.FINGERPRINT])
        self.assertEqual(h.key_fingerprints(base64.b64encode(packet * 2).decode()), [self.FINGERPRINT] * 2)
        for unreadable in (
            "abc",
            "not base64!",
            self.KEY.replace("/", "\\"),
            base64.b64encode(packet[:-1]).decode(),
            base64.b64encode(packet[:2] + b"\x05" + packet[3:]).decode(),
            base64.b64encode(b"\xb4\x03abc").decode(),
        ):
            self.assertIsNone(h.key_fingerprints(unreadable), unreadable)
        info = {"Url": "https://dl.flathub.org/repo/", "GPGKey": self.KEY, "Homepage": "https://flathub.org/"}
        self.assertEqual(
            h.question(info, "flathub")[:4],
            [
                "Name: flathub",
                "Address: https://dl.flathub.org/repo/",
                f"Signing key: {self.FINGERPRINT}",
                "Website: https://flathub.org/",
            ],
        )

    def test_the_copy_is_private(self) -> None:
        h = self.handler()
        copy = Path(h.staged("[Flatpak Repo]\nUrl=https://dl.flathub.org/repo/\n"))
        self.addCleanup(copy.unlink)
        self.assertEqual(copy.read_text(), "[Flatpak Repo]\nUrl=https://dl.flathub.org/repo/\n")
        self.assertEqual(copy.stat().st_mode & 0o777, 0o600)

    def test_a_copy_flatpak_was_not_started_on_is_removed(self) -> None:
        h = self.handler()
        info = {"Url": "https://dl.flathub.org/repo/", "GPGKey": self.KEY}
        seen = []

        def no_flatpak(argv):
            seen.append(argv)
            self.assertTrue(Path(argv[-1]).is_file())
            raise FileNotFoundError("flatpak")

        with self.assertRaises(FileNotFoundError):
            h.started(info, "flathub", False, no_flatpak)
        self.assertEqual(seen[0][:-1], ["flatpak", "remote-add", "--user", "--from", "flathub"])
        self.assertFalse(Path(seen[0][-1]).exists())

        # Started: the copy stays for flatpak to read, and is the caller's to remove.
        process, copy = h.started(info, "flathub", True, lambda argv: argv)
        self.addCleanup(os.unlink, copy)
        self.assertEqual(process, ["flatpak", "remote-add", "--system", "--from", "flathub", copy])
        self.assertEqual(Path(copy).read_text(), h.repofile(info))

    def test_it_is_the_flatpakrepo_handler_and_in_the_image(self) -> None:
        desktop = (ROOT / "files/tuna/flatpakrepo/org.tunaos.ohio.FlatpakRepo.desktop").read_text()
        self.assertIn("MimeType=application/vnd.flatpak.repo;", desktop)
        self.assertIn("Exec=/usr/libexec/ohio-flatpakrepo-handler %f", desktop)
        self.assertIn("  - tuna/flatpakrepo-handler.bst\n", (ROOT / "elements/bluefin/deps.bst").read_text())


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


class SeatdPresetTests(unittest.TestCase):
    """tuna/seatd-preset.bst: disable seatd.service so libseat uses logind (#156)."""

    def test_seatd_preset_disables_service_and_is_in_the_image(self) -> None:
        element = (ROOT / "elements/tuna/seatd-preset.bst").read_text()
        self.assertIn("core/sandbox-tools.bst", element)
        self.assertIn("freedesktop-sdk.bst:public-stacks/runtime-minimal.bst", element)
        self.assertIn('%{indep-libdir}/systemd/system-preset/80-seatd.preset"', element)
        self.assertIn("disable seatd.service", element)
        self.assertNotIn("enable seatd.service", element)
        self.assertIn("  - tuna/seatd-preset.bst\n", (ROOT / "elements/bluefin/deps.bst").read_text())


if __name__ == "__main__":
    unittest.main()
