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

    def test_archive_extraction_uses_a_locale_every_runtime_has(self) -> None:
        # bsdtar in FlatPark's apply_extra inherits this service's locale
        # (tuna-os/ohio#189); scope C.UTF-8 to the service, not the desktop.
        dropin = CONDITION.with_name("archive-locale.conf")
        lines = dropin.read_text().splitlines()
        self.assertIn("[Service]", lines)
        self.assertEqual([l for l in lines if l.startswith("Environment=")], ["Environment=LC_ALL=C.UTF-8"])
        element = (ROOT / "elements/bluefin/firstboot-services.bst").read_text()
        self.assertIn("flatpak-preinstall.service.d/archive-locale.conf", element)


    def test_system_helper_skips_revokefs_for_sandboxed_stores(self) -> None:
        # Bazaar's sandboxed revokefs-fuse mount fails on the host and
        # Flatpak falls back to a copying pull anyway (tuna-os/ohio#161).
        dropin = ROOT / "files/service-overrides/flatpak-system-helper.service.d/no-revokefs.conf"
        lines = dropin.read_text().splitlines()
        self.assertIn("[Service]", lines)
        self.assertEqual([l for l in lines if l.startswith("Environment=")], ["Environment=FLATPAK_DISABLE_REVOKEFS=1"])
        element = (ROOT / "elements/bluefin/firstboot-services.bst").read_text()
        self.assertIn("/usr/lib/systemd/system/flatpak-system-helper.service.d/no-revokefs.conf", element)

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

    def test_dconf_defaults_do_not_leak_into_custom_command_menu(self) -> None:
        custom_command = (ROOT / "elements/bluefin/shell-extensions/custom-command-menu.bst").read_text()
        self.assertIn("directory: src", custom_command)
        self.assertIn("directory: dconf", custom_command)
        self.assertIn('cp -R src/* "%{install-root}/usr/share/gnome-shell/extensions/${_uuid}/"', custom_command)
        self.assertNotIn("cp -R ./*", custom_command)
        for keyfile in sorted((ROOT / "files/dconf").iterdir()):
            # Ohio's *-tuna-* keyfiles are installed by tuna/extension-defaults.bst.
            if keyfile.is_file() and "-tuna-" not in keyfile.name:
                self.assertIn(f"install -Dm644 dconf/{keyfile.name}", custom_command)
                self.assertIn(f"%{{sysconfdir}}/dconf/db/distro.d/{keyfile.name}", custom_command)

    def test_supported_tiling_and_search_remain_enabled(self) -> None:
        enabled = self.enabled_extensions()
        # Dakota dropped the GNOME extension; Ohio keeps Tuna's own port
        # (OHIO_EXTRAS in test_tuna_extensions.py) and the app it talks to.
        self.assertNotIn("BudsLink-Companion@maniacx.github.com", enabled)
        self.assertTrue((ROOT / "files/oci/bluefin-flatpak/preinstall.d/io.github.maniacx.BudsLink.preinstall").exists())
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


class InitialSetupAiAssistantTests(unittest.TestCase):
    """GNOME Initial Setup's AI Assistant page (tuna/gnome-initial-setup.bst, #240)."""

    ELEMENT = ROOT / "elements/tuna/gnome-initial-setup.bst"
    PATCHES = ROOT / "patches/gnome-initial-setup"

    def patch_text(self) -> str:
        return "".join(p.read_text() for p in sorted(self.PATCHES.glob("*.patch")))

    def test_the_junction_replaces_gnome_build_metas_element(self) -> None:
        junction = (ROOT / "elements/gnome-build-meta.bst").read_text()
        self.assertIn("    core/gnome-initial-setup.bst: tuna/gnome-initial-setup.bst\n", junction)
        element = self.ELEMENT.read_text()
        self.assertRegex(element, r"url: gnome_downloads:gnome-initial-setup/\d+/gnome-initial-setup-\d+\.\d+\.tar\.xz")
        self.assertIn("- kind: patch_queue\n  path: patches/gnome-initial-setup\n", element)

    def test_every_patch_says_where_it_stands_upstream(self) -> None:
        patches = sorted(self.PATCHES.glob("*.patch"))
        self.assertTrue(patches)
        for number, patch in enumerate(patches, 1):
            self.assertTrue(patch.name.startswith(f"{number:04d}-"), patch.name)
            self.assertRegex(patch.read_text(), r"\nUpstream-Status: (Submitted|Pending|Inappropriate|Accepted|Backport)", patch.name)

    def test_default_agent_stays_empty_unless_the_person_chooses(self) -> None:
        # Nothing in the image gives default-agent a value.
        for path in list((ROOT / "files").rglob("*")) + list((ROOT / "elements").rglob("*.bst")):
            if path.is_file():
                self.assertIsNone(re.search(r"default-agent\s*=\s*['\"]?[a-z]", path.read_text(errors="ignore")), path)
        text = self.patch_text()
        # None is chosen and the page is incomplete, so the button is Skip ...
        self.assertIn('+  none_row = add_choice (page, page->apps_group, NULL, _("None")', text)
        self.assertIn("+  gtk_check_button_set_active (GTK_CHECK_BUTTON (page->none_check), TRUE);", text)
        self.assertIn("+  gis_page_set_complete (GIS_PAGE (page), FALSE);", text)
        # ... and None (or Skip) puts the empty default back.
        self.assertIn("+    g_settings_reset (page->shell_settings, DEFAULT_AGENT_KEY);", text)
        # Written only where Tuna Desktop's schema has the key.
        self.assertIn('+  if (schema == NULL || !g_settings_schema_has_key (schema, DEFAULT_AGENT_KEY))', text)

    def test_the_page_is_first_login_only_and_needs_omp(self) -> None:
        text = self.patch_text()
        self.assertIn("+  PAGE (ai_assistant, FALSE),", text)
        self.assertIn('+    if (!is_new_user && !g_strv_contains (existing_user_pages, page_data->page_id))', text)
        self.assertIn("+  if (gis_driver_get_mode (driver) != GIS_DRIVER_MODE_EXISTING_USER ||", text)
        self.assertIn('+  g_autofree char *omp = g_find_program_in_path ("omp");', text)
        # Registry ids shared with Tuna Desktop and Compass.
        for agent_id in ("agents", "claude-desktop", "codex-desktop", "antigravity", "omp", "claude",
                         "codex", "gemini", "opencode", "copilot", "agy", "crush", "grok", "pi"):
            self.assertIn(f'+  {{ "{agent_id}", ', text)
        # The sign-in drives omp's RPC mode without a session or extensions.
        self.assertIn('+                                           "--mode", "rpc",', text)
        self.assertIn('+                                           "--no-session",', text)
        self.assertIn('+                                           "--no-extensions",', text)

    def test_the_live_user_is_not_offered_the_page(self) -> None:
        installer = (ROOT / "elements/iso/installer.bst").read_text()
        self.assertIn('echo yes >"$home/.config/gnome-initial-setup-ai-assistant-done"', installer)
        self.assertIn('echo yes >"$home/.config/gnome-initial-setup-online-accounts-done"', installer)

    def test_online_accounts_comes_before_ai_assistant_and_adds_nothing_itself(self) -> None:
        text = self.patch_text()
        self.assertIn("   PAGE (parent_password, TRUE),\n #endif\n+  PAGE (online_accounts, FALSE),\n   PAGE (ai_assistant, FALSE),\n", text)
        self.assertIn('+  "online_accounts",', text)
        self.assertIn('+                                  "gnome-control-center", "online-accounts", NULL);', text)
        self.assertIn("+  gis_page_set_skippable (GIS_PAGE (page), TRUE);", text)
        self.assertIn("+  gis_page_set_complete (GIS_PAGE (page), FALSE);", text)
        self.assertIn("+ConditionPathExists=|!%E/gnome-initial-setup-online-accounts-done", text)
        self.assertNotIn("goa_", text.split("Add an Online Accounts page")[1])

    def test_store_buttons_require_appstream_handler_and_name_bazaar(self) -> None:
        patch = (self.PATCHES / "0001-Add-an-AI-Assistant-page-for-first-login.patch").read_text()
        ui_texts = re.findall(r'_\("([^"]+)"\)', patch) + re.findall(
            r'<property name="label"[^>]*>([^<]+)<', patch
        )
        for label in ui_texts:
            self.assertNotIn("Software", label)
        self.assertIn('+      GtkWidget *button = gtk_button_new_with_mnemonic (_("_View in Bazaar"));', patch)
        self.assertIn('+    subtitle = recommended ? _("Recommended. Not installed: you can get it from Bazaar later.")', patch)
        self.assertIn('+                           : _("Not installed: you can get it from Bazaar later.");', patch)
        self.assertIn(
            '+                <property name="label" translatable="yes">Apps that are not installed can be installed later from Bazaar. Nothing is installed now.</property>',
            patch,
        )
        self.assertIn('g_app_info_get_default_for_uri_scheme ("appstream")', patch)
        self.assertIn("+  if (info == NULL && has_store)", patch)

    def test_preinstalled_apps_show_installing_subtitle(self) -> None:
        patch = (self.PATCHES / "0001-Add-an-AI-Assistant-page-for-first-login.patch").read_text()
        self.assertIn('"/usr/share/flatpak/preinstall.d"', patch)
        self.assertIn('"Flatpak Preinstall "', patch)
        self.assertIn('+  else if (preinstalled)', patch)
        self.assertIn('+    subtitle = recommended ? _("Recommended. Installing…")', patch)
        self.assertIn('+                           : _("Installing…");', patch)
        self.assertIn(
            "[Flatpak Preinstall org.tunaos.Agents]",
            (ROOT / "files/tuna/agents/org.tunaos.Agents.preinstall").read_text(),
        )
        self.assertIn(
            '%{datadir}/flatpak/preinstall.d/org.tunaos.Agents.preinstall"',
            (ROOT / "elements/tuna/agents.bst").read_text(),
        )

    def test_timezone_page_is_complete_without_a_selected_location(self) -> None:
        patches = sorted(self.PATCHES.glob("0003-*.patch"))
        self.assertEqual(len(patches), 1, patches)
        patch = patches[0].read_text()
        self.assertRegex(patch, r"\nUpstream-Status: Inappropriate \[")
        self.assertRegex(patch, r"\nExit: .+")
        self.assertIn("a/gnome-initial-setup/pages/timezone/gis-timezone-page.c", patch)
        self.assertEqual(
            patch.count("-  gis_page_set_complete (GIS_PAGE (page), (location != NULL));"),
            2,
        )
        self.assertIn("-  page->is_complete = (location != NULL);", patch)
        self.assertEqual(
            patch.count("+  gis_page_set_complete (GIS_PAGE (page), TRUE);"),
            2,
        )
        self.assertEqual(patch.count("+  page->is_complete = TRUE;"), 2)
        self.assertIn(
            "-  update_timezone (page, location);\n"
            "-  queue_set_timezone (page, location->zone);\n"
            "+  if (location != NULL)\n"
            "+    {\n"
            "+      update_timezone (page, location);\n"
            "+      queue_set_timezone (page, location->zone);\n"
            "+    }",
            patch,
        )
        element = self.ELEMENT.read_text()
        self.assertRegex(element, r"(?m)^# - 0003\b")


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

    def test_thumbnailer_runs_the_host_converter(self) -> None:
        # GnomeDesktop's thumbnailer sandbox cannot run a Flatpak (#601).
        entry = self.parse(self.SOURCE / "org.tunaos.suite.thumbnailer")[
            "Thumbnailer Entry"
        ]
        self.assertEqual(entry["TryExec"], "suite-convert")
        self.assertEqual(entry["Exec"], "suite-convert --to png --size %s --page 1 %i %o")
        converter = (ROOT / "elements/tuna/suite-convert.bst").read_text()
        self.assertIn('"%{install-root}%{bindir}/suite-convert"', converter)
        self.assertIn(
            "- tuna/suite-convert.bst\n", (ROOT / "elements/tuna/office-suite.bst").read_text()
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
        # tuna-os/ohio#98: Compass may read the clipboard history without a prompt,
        # and the grant does not switch the history itself on.
        self.assertEqual(launcher["clipboard-history-allowed-clients"], "['org.tunaos.compass']")
        self.assertNotIn("clipboard-history-denied-clients", launcher)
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


class AgentFeatureDefaultsTests(unittest.TestCase):
    """Tuna's agent features ship installed and off (tuna-os/ohio#237)."""

    def keyfile(self) -> configparser.ConfigParser:
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        parser.read_string((ROOT / "files/dconf/15-tuna-agents").read_text())
        return parser

    def test_no_agent_is_chosen_and_the_key_is_bound(self) -> None:
        parser = self.keyfile()
        self.assertEqual(parser.sections(), ["org/tuna/shell", "org/tuna/shell/keybindings"])
        self.assertEqual(dict(parser["org/tuna/shell"]), {"default-agent": "''"})
        self.assertEqual(dict(parser["org/tuna/shell/keybindings"]),
                         {"open-agent": "['<Shift><Control><Super>a']"})

    def test_no_shipped_default_turns_an_agent_feature_on(self) -> None:
        for path in list((ROOT / "files").rglob("*")) + list((ROOT / "elements").rglob("*.bst")):
            if not path.is_file():
                continue
            text = path.read_text(errors="ignore")
            # Dictation is never an input source (its key is on, see
            # test_dictation_is_on_and_hex_is_preinstalled), the quota meter never an
            # enabled extension or given a server, tuna-mcp never configured.
            self.assertNotIn("tuna-dictation')", text, path)
            self.assertNotRegex(text, r"enabled-extensions=.*AgentQuota", path)
            self.assertNotRegex(text, r"(?m)^\[org/tuna/extensions/agent-quota\]", path)
            self.assertNotRegex(text, r"enable\s+tuna-crash-agent", path)

    def test_tuna_desktop_installs_the_features(self) -> None:
        element = (ROOT / "elements/tuna/tuna-desktop.bst").read_text()
        for target in (
            '%{bindir}/tuna-crash-agent"',
            '%{prefix}/lib/systemd/user/tuna-crash-agent.service"',
            '%{bindir}/tuna-mcp"',
            '%{datadir}/tuna-desktop/agent-skill/tuna-desktop/SKILL.md"',
            '%{datadir}/tuna-desktop/agent-skill/tuna-desktop/scripts/portal-screenshot.py"',
            '%{prefix}/libexec/tuna-dictation-engine"',
            '%{datadir}/ibus/component/tuna-dictation.xml"',
            '%{datadir}/glib-2.0/schemas/org.tuna.dictation.gschema.xml"',
            '%{datadir}/gnome-control-center/keybindings/50-tuna-shell.xml"',
        ):
            self.assertIn(target, element)
        for crate in ("tuna-crash-agent", "tuna-mcp", "tuna-dictation"):
            self.assertIn(crate, element)

    def test_agents_preinstall_comes_from_flatpark_like_compass(self) -> None:
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        parser.read_string((ROOT / "files/tuna/agents/org.tunaos.Agents.preinstall").read_text())
        self.assertEqual(parser.sections(), ["Flatpak Preinstall org.tunaos.Agents"])
        self.assertEqual(dict(parser["Flatpak Preinstall org.tunaos.Agents"]),
                         {"Branch": "stable", "IsRuntime": "false"})
        self.assertFalse(list((ROOT / "files/tuna/agents").glob("*.flatpakrepo")))

    def test_dictation_is_on_and_hex_is_preinstalled(self) -> None:
        files = ROOT / "files/tuna/dictation"
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        parser.read_string((files / "io.github.anomalyco.Hex.preinstall").read_text())
        self.assertEqual(parser.sections(), ["Flatpak Preinstall io.github.anomalyco.Hex"])
        parser.clear()
        parser.read_string((files / "16-tuna-dictation").read_text())
        self.assertEqual(dict(parser["org/tuna/dictation"]), {"enabled": "true"})
        self.assertIn("  - tuna/dictation.bst\n", (ROOT / "elements/bluefin/deps.bst").read_text())

    def test_omp_is_the_pinned_release_binary(self) -> None:
        element = (ROOT / "elements/tuna/omp.bst").read_text()
        self.assertIn("github_files:can1357/oh-my-pi/releases/download/", element)
        self.assertIn('install -Dm755 omp "%{install-root}%{bindir}/omp"', element)
        self.assertIn('strip-binaries: ""', element)
        self.assertEqual(len(re.findall(r"(?m)^\s*ref: [0-9a-f]{64}$", element)), 3)

    def test_elements_are_in_the_image(self) -> None:
        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        for element in ("tuna/agents.bst", "tuna/omp.bst", "tuna/tuna-desktop.bst"):
            self.assertIn(f"  - {element}\n", deps)
        self.assertIn(
            '%{datadir}/flatpak/preinstall.d/org.tunaos.Agents.preinstall"',
            (ROOT / "elements/tuna/agents.bst").read_text(),
        )
        self.assertIn(
            'dconf/15-tuna-agents "%{install-root}%{sysconfdir}/dconf/db/distro.d/15-tuna-agents"',
            (ROOT / "elements/tuna/extension-defaults.bst").read_text(),
        )


class IdentityServiceTests(unittest.TestCase):
    """tuna-identityd serves org.tunaos.Identity1, D-Bus activated (#385)."""

    ELEMENT = (ROOT / "elements/tuna/tuna-desktop.bst").read_text()

    def test_the_daemon_is_built_and_installed(self) -> None:
        self.assertRegex(self.ELEMENT, r"cargo build [^$]*-p tuna-identityd\b")
        binaries = re.search(r"for bin in ([^;]*); do", self.ELEMENT)
        self.assertIsNotNone(binaries)
        self.assertIn("tuna-identityd", binaries.group(1).split())

    def test_unit_and_activation_file_are_installed_unchanged(self) -> None:
        for source, target in (
            ("share/systemd/user/tuna-identityd.service",
             "%{prefix}/lib/systemd/user/tuna-identityd.service"),
            ("share/dbus-1/services/org.tunaos.Identity1.service",
             "%{datadir}/dbus-1/services/org.tunaos.Identity1.service"),
        ):
            # A plain command: a source without the file fails the build.
            self.assertIn(f'\n  - install -Dm0644 {source} "%{{install-root}}{target}"\n',
                          self.ELEMENT)

    def test_the_unit_is_neither_enabled_nor_overridden(self) -> None:
        for directory in ("elements", "files"):
            for path in (ROOT / directory).rglob("*"):
                if not path.is_file() or path.is_symlink():
                    continue
                self.assertNotIn("tuna-identityd.service.d", str(path))
                self.assertNotRegex(path.read_text(errors="replace"),
                                    r"enable\s+(--\S+\s+)*tuna-identityd", path)

    def test_the_system_proof_checks_the_installed_files(self) -> None:
        proof = (ROOT / "scripts/system-proof.sh").read_text()
        for text in (
            "/usr/bin/tuna-identityd",
            "/usr/lib/systemd/user/tuna-identityd.service",
            "/usr/share/dbus-1/services/org.tunaos.Identity1.service",
            "ExecStart=/usr/bin/tuna-identityd",
            "BusName=org.tunaos.Identity1",
            "Name=org.tunaos.Identity1",
            "SystemdService=tuna-identityd.service",
        ):
            self.assertIn(text, proof)

    FILES = {
        "/usr/bin/tuna-identityd": "",
        "/usr/lib/systemd/user/tuna-identityd.service":
            "BusName=org.tunaos.Identity1\nExecStart=/usr/bin/tuna-identityd\n",
        "/usr/share/dbus-1/services/org.tunaos.Identity1.service":
            "Name=org.tunaos.Identity1\nSystemdService=tuna-identityd.service\n",
    }
    NO_ACCOUNT = "Error: GDBus.Error:org.tunaos.Identity1.Error.NoAccount: No Matrix account"

    def run_proof(self, present: tuple[str, ...], reply: str = NO_ACCOUNT,
                  mode: str = "required") -> str:
        # Run the proof's own two sections against a scratch root.
        text = (ROOT / "scripts/system-proof.sh").read_text()
        section = ""
        for title in ("Identity service (#385)", "Tuna identity service"):
            part = text[text.index(f'\necho "{title}"\n') + 1:]
            section += part[:part.index('\necho "', 1)] + "\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in self.FILES:
                section = section.replace(name, f"{root}{name}")
            # The unit's ExecStart= line names the installed path.
            section = section.replace(f"ExecStart={root}", "ExecStart=")
            for name in present:
                path = root / name.lstrip("/")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(self.FILES[name])
                path.chmod(0o755)
            script = (
                'fails=0\nok() { echo "ok: $*"; }\n'
                'fail() { echo "FAIL: $*"; fails=$((fails + 1)); }\n'
                'timeout() { shift; "$@"; }\n'
                'systemctl() { :; }\n'
                'gdbus() { echo "$REPLY_TEXT" >&2; return 1; }\n'
                + section + 'echo "fails=$fails"\n'
            )
            result = subprocess.run(
                ["bash", "-uo", "pipefail", "-c", script],
                env={**os.environ, "REPLY_TEXT": reply, "OHIO_SYSTEM_PROOF": mode},
                capture_output=True, text=True, check=True, timeout=30,
            )
            return result.stdout

    def test_proof_passes_when_installed_and_without_an_account(self) -> None:
        out = self.run_proof(tuple(self.FILES))
        self.assertIn("ok: WhoAmI", out)
        self.assertIn("fails=0", out)

    def test_proof_fails_when_any_file_is_missing(self) -> None:
        for missing in self.FILES:
            with self.subTest(missing=missing):
                out = self.run_proof(tuple(n for n in self.FILES if n != missing))
                self.assertRegex(out, rf"FAIL: .*{re.escape(missing)}")

    def test_proof_skips_an_older_payload(self) -> None:
        self.assertIn("fails=0", self.run_proof((), mode="optional"))
        self.assertIn("FAIL:", self.run_proof(()))

    def test_proof_fails_on_another_reply(self) -> None:
        out = self.run_proof(tuple(self.FILES),
                             reply="Error: Unit tuna-identityd.service not found.")
        self.assertIn("FAIL: WhoAmI", out)


class QuarterTilingDefaultsTests(unittest.TestCase):
    """Quarter tiling is off in Tuna and on in Ohio (owner decision, tuna-desktop#1644)."""

    KEYFILE = ROOT / "files/dconf/16-tuna-tiling"
    ELEMENT = ROOT / "elements/tuna/extension-defaults.bst"

    def keyfile(self, path: Path) -> configparser.ConfigParser:
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        parser.read_string(path.read_text())
        return parser

    def test_corner_tiling_is_on(self) -> None:
        parser = self.keyfile(self.KEYFILE)
        self.assertEqual(parser.sections(), ["org/tuna/shell/wm"])
        self.assertEqual(dict(parser["org/tuna/shell/wm"]), {"corner-tiling": "true"})

    def test_the_keyfile_is_installed_into_the_distro_database(self) -> None:
        self.assertIn(
            'dconf/16-tuna-tiling "%{install-root}%{sysconfdir}/dconf/db/distro.d/16-tuna-tiling"',
            self.ELEMENT.read_text(),
        )

    def test_corner_tiling_is_not_locked(self) -> None:
        # dconf reads locks from distro.d/locks; each line is a key's path.
        self.assertNotIn("distro.d/locks", self.ELEMENT.read_text())
        for path in (ROOT / "files").rglob("*"):
            if path.is_file():
                self.assertNotIn("/org/tuna/shell/wm/", path.read_text(errors="ignore"), path)

    def test_the_optional_shortcuts_stay_unbound(self) -> None:
        for path in sorted((ROOT / "files/dconf").iterdir()):
            parser = self.keyfile(path)
            for section in parser.sections():
                for key in parser[section]:
                    if (section, key) != ("org/tuna/shell/wm", "corner-tiling"):
                        self.assertNotRegex(key, "corner|quarter", f"{path.name} [{section}]")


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

    def test_defaults_a_competing_app_would_take(self) -> None:
        patch = (ROOT / "patches/common/0008-mimeapps-bazaar-handles-flatpak-and-appstream.patch").read_text()
        # Warehouse claims .flatpakrepo (#602), and Firefox audio/flac (#587).
        self.assertIn("+application/vnd.flatpak.repo=org.tunaos.ohio.FlatpakRepo.desktop\n", patch)
        self.assertIn("+audio/flac=org.gnome.Decibels.desktop\n", patch)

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
            ["org.tunaos.compass", "org.tunaos.letters", "org.tunaos.tables", "org.tunaos.decks", "org.tunaos.valent"],
        )
        # Never the tuna-os remote: nothing here names a remote at all.
        self.assertNotIn("flatpakrepo", text)

    def test_hook_text_takes_the_os_name_from_os_release(self) -> None:
        common = (ROOT / "elements/bluefin/common.bst").read_text()
        self.assertIn("path: files/branding/generated/os-release", common)
        self.assertIn("0010-bazaar-tuna-curated-row-first.patch", common)
        self.assertIn('s/ on Bluefin / on ${OS_NAME} /g', common)
        self.assertIn('s/@OS_NAME@/${OS_NAME}/g', common)
        # common's MEGAsync notice (projectbluefin/common#1897) names the OS too.
        self.assertIn('s/ Bluefin installs / ${OS_NAME} installs /g', common)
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
        self.assertIn('bazaar.service.d/20-ohio-bazaar-daemon.conf"', element)
        self.assertIn(
            'dconf/14-tuna-bazaar "%{install-root}%{sysconfdir}/dconf/db/distro.d/14-tuna-bazaar"',
            (ROOT / "elements/tuna/extension-defaults.bst").read_text(),
        )

    def test_background_service_starts_the_daemon_without_a_window(self) -> None:
        dropin = configparser.ConfigParser(interpolation=None, strict=False)
        dropin.optionxform = str
        dropin.read_string((ROOT / "files/tuna/bazaar/20-ohio-bazaar-daemon.conf").read_text())
        self.assertEqual(dropin["Service"]["ExecStart"].split("\n")[-1],
                         "flatpak run --command=bazaar-daemon io.github.kolunmi.Bazaar --no-window")


class BazaarMigrationTests(unittest.TestCase):
    """Switch-path migration for inherited /etc/bazaar files (#160)."""

    MIGRATE_SCRIPT = ROOT / "files/tuna/bazaar/ohio-bazaar-migrate"
    MIGRATE_SERVICE = ROOT / "files/tuna/bazaar/ohio-bazaar-migrate.service"
    DIGESTS_FILE = ROOT / "files/tuna/bazaar/stock-digests.json"

    def run_migrate(
        self,
        canonical_dir: Path,
        live_dir: Path,
        state_file: Path,
        digests_file: Path | None = None,
        extra_args: list[str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        args = [
            "python3",
            str(self.MIGRATE_SCRIPT),
            "--canonical-dir",
            str(canonical_dir),
            "--live-dir",
            str(live_dir),
            "--digests",
            str(digests_file or self.DIGESTS_FILE),
            "--state-file",
            str(state_file),
            *(extra_args or []),
        ]
        return subprocess.run(args, capture_output=True, text=True, check=False)

    def write_file(self, path: Path, content: bytes, mode: int = 0o644) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        path.chmod(mode)

    def make_canonical(self, root: Path) -> Path:
        canonical = root / "canonical"
        self.write_file(
            canonical / "bazaar.yaml",
            b"curated-config-paths:\n  - /run/host/etc/bazaar/tuna-curated.yaml\n  - /run/host/etc/bazaar/curated.yaml\nhooks:\n  - id: tuna-extensions\n    shell: exec sh /run/host/etc/bazaar/tuna-hooks.sh\n",
        )
        self.write_file(canonical / "curated.yaml", b"rows:\n- section:\n    title: Bluefin Recommends\n")
        self.write_file(canonical / "blocklist.yaml", b"blocklists:\n  - block:\n    - com.epicgames.launcher\n")
        self.write_file(canonical / "hooks.py", b"# ohio/common canonical hooks.py\n")
        self.write_file(
            canonical / "tuna-curated.yaml",
            (ROOT / "files/tuna/bazaar/tuna-curated.yaml").read_bytes(),
        )
        self.write_file(
            canonical / "tuna-hooks.sh",
            (ROOT / "files/tuna/bazaar/tuna-hooks.sh").read_bytes(),
            mode=0o755,
        )
        return canonical

    def test_packaging_and_systemd_wiring(self) -> None:
        common = (ROOT / "elements/bluefin/common.bst").read_text()
        self.assertIn('install -d "%{install-root}%{datadir}/ohio/bazaar"', common)
        self.assertIn('cp -a "%{install-root}%{sysconfdir}/bazaar/." "%{install-root}%{datadir}/ohio/bazaar/"', common)

        element = (ROOT / "elements/tuna/bazaar.bst").read_text()
        for expected in (
            '%{datadir}/ohio/bazaar/tuna-hooks.sh"',
            '%{datadir}/ohio/bazaar/tuna-curated.yaml"',
            '%{datadir}/ohio/bazaar/tuna-banner.jpg"',
            '%{datadir}/ohio/bazaar-stock-digests.json"',
            '%{prefix}/libexec/ohio-bazaar-migrate"',
            '%{indep-libdir}/systemd/system/ohio-bazaar-migrate.service"',
            '%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-bazaar-migrate.service"',
            '%{indep-libdir}/systemd/system-preset/80-ohio-bazaar-migrate.preset"',
        ):
            self.assertIn(expected, element)

        service = self.MIGRATE_SERVICE.read_text()
        self.assertIn("Before=systemd-user-sessions.service", service)
        self.assertIn("Before=display-manager.service", service)
        self.assertIn("Before=gdm.service", service)
        self.assertIn("ConditionPathIsDirectory=/usr/share/ohio/bazaar", service)
        self.assertIn("ExecStart=/usr/libexec/ohio-bazaar-migrate", service)

    def test_stock_digests_manifest_includes_reported_and_current_hashes(self) -> None:
        import hashlib

        digests = json.loads(self.DIGESTS_FILE.read_text())
        for key in ("bazaar.yaml", "curated.yaml", "blocklist.yaml", "hooks.py", "tuna-curated.yaml", "tuna-hooks.sh"):
            self.assertIn(key, digests)
            self.assertTrue(digests[key])
            for value in digests[key]:
                self.assertRegex(value, r"^[0-9a-f]{64}$")

        # Exact stock digests from #160 (2,167B bazaar.yaml & 16,376B css curated.yaml)
        self.assertIn("43d4f9bd116dde4835f280f9b1922da846129dc9b7a5ad65bd3e76efcb04ba1f", digests["bazaar.yaml"])
        self.assertIn("56d5dbd3517e5447904ac282adc1c41217046a002579674f777230b87ee27a64", digests["curated.yaml"])
        # Ohio #112 and #144 bazaar.yaml digests
        self.assertIn("71fa885ebf390fe8b1c3841e9f917c4a0181e42f3cd94df28f078aa1d816a660", digests["bazaar.yaml"])
        self.assertIn("90c1d7202f072d0b83aede463652ecfdc87722a47a39a7ecdc88647d3bebe973", digests["bazaar.yaml"])
        # Current tuna-curated.yaml and tuna-hooks.sh
        for fname in ("tuna-curated.yaml", "tuna-hooks.sh"):
            h = hashlib.sha256((ROOT / "files/tuna/bazaar" / fname).read_bytes()).hexdigest()
            self.assertIn(h, digests[fname])

    def test_switch_with_older_stock_files_migrates_cleanly(self) -> None:
        import hashlib

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical = self.make_canonical(root)
            live = root / "etc/bazaar"
            state = root / "var/lib/ohio/bazaar-migration.json"
            digests = root / "digests.json"

            old_bazaar = b"curated-config-paths:\n  - /run/host/etc/bazaar/curated.yaml\n"
            old_curated = b"css: |\n  window { color: red; }\n"
            old_blocklist = b"blocklists:\n  - block:\n    - io.neovim.nvim\n"
            old_hooks = b"# old hooks.py\n"

            self.write_file(live / "bazaar.yaml", old_bazaar)
            self.write_file(live / "curated.yaml", old_curated)
            self.write_file(live / "blocklist.yaml", old_blocklist)
            self.write_file(live / "hooks.py", old_hooks)
            # Simulate bootc adding tuna-curated.yaml while retaining old files.
            self.write_file(live / "tuna-curated.yaml", (canonical / "tuna-curated.yaml").read_bytes())

            digests.write_text(
                json.dumps(
                    {
                        "bazaar.yaml": [hashlib.sha256(old_bazaar).hexdigest()],
                        "curated.yaml": [hashlib.sha256(old_curated).hexdigest()],
                        "blocklist.yaml": [hashlib.sha256(old_blocklist).hexdigest()],
                        "hooks.py": [hashlib.sha256(old_hooks).hexdigest()],
                    }
                )
            )

            res = self.run_migrate(canonical, live, state, digests_file=digests)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stderr, "")

            for name in ("bazaar.yaml", "curated.yaml", "blocklist.yaml", "hooks.py", "tuna-curated.yaml", "tuna-hooks.sh"):
                self.assertEqual((live / name).read_bytes(), (canonical / name).read_bytes(), name)
                self.assertFalse((live / f"{name}.ohio-new").exists())
            self.assertEqual(os.stat(live / "tuna-hooks.sh").st_mode & 0o777, 0o755)
            self.assertIn("/run/host/etc/bazaar/tuna-curated.yaml", (live / "bazaar.yaml").read_text())
            self.assertIn("/run/host/etc/bazaar/tuna-hooks.sh", (live / "bazaar.yaml").read_text())

            saved = json.loads(state.read_text())
            self.assertEqual(saved["conflicts"], {})

            # Future Ohio upgrade updates unmodified tracked files even without digests entry.
            self.write_file(canonical / "curated.yaml", b"rows:\n- section:\n    title: Updated\n")
            res2 = self.run_migrate(canonical, live, state, digests_file=digests)
            self.assertEqual(res2.returncode, 0, res2.stderr)
            self.assertEqual((live / "curated.yaml").read_text(), "rows:\n- section:\n    title: Updated\n")

    def test_local_edits_are_preserved_and_report_clear_conflict(self) -> None:
        import hashlib

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical = self.make_canonical(root)
            live = root / "etc/bazaar"
            state = root / "var/lib/ohio/bazaar-migration.json"
            digests = root / "digests.json"

            custom_bazaar = b"curated-config-paths:\n  - /run/host/etc/bazaar/my-custom.yaml\n"
            custom_curated = b"css: |\n  /* custom user css */\n"
            old_blocklist = b"blocklists:\n  - block:\n    - old.app\n"

            self.write_file(live / "bazaar.yaml", custom_bazaar)
            self.write_file(live / "curated.yaml", custom_curated)
            self.write_file(live / "blocklist.yaml", old_blocklist)
            digests.write_text(json.dumps({"blocklist.yaml": [hashlib.sha256(old_blocklist).hexdigest()]}))

            res = self.run_migrate(canonical, live, state, digests_file=digests)
            self.assertEqual(res.returncode, 0)

            # Locally edited files are untouched.
            self.assertEqual((live / "bazaar.yaml").read_bytes(), custom_bazaar)
            self.assertEqual((live / "curated.yaml").read_bytes(), custom_curated)
            # Clear sidecars and conflict diagnostics are present.
            self.assertEqual((live / "bazaar.yaml.ohio-new").read_bytes(), (canonical / "bazaar.yaml").read_bytes())
            self.assertEqual((live / "curated.yaml.ohio-new").read_bytes(), (canonical / "curated.yaml").read_bytes())
            self.assertIn("CONFLICT:", res.stderr)
            self.assertIn("missing /run/host/etc/bazaar/tuna-curated.yaml", res.stderr)
            self.assertIn("missing tuna-extensions hook", res.stderr)
            self.assertIn("legacy top-level 'css:'", res.stderr)

            # Unedited sibling files are still installed/migrated.
            self.assertEqual((live / "blocklist.yaml").read_bytes(), (canonical / "blocklist.yaml").read_bytes())
            self.assertEqual((live / "tuna-curated.yaml").read_bytes(), (canonical / "tuna-curated.yaml").read_bytes())
            self.assertEqual((live / "tuna-hooks.sh").read_bytes(), (canonical / "tuna-hooks.sh").read_bytes())

            saved = json.loads(state.read_text())
            self.assertEqual(sorted(saved["conflicts"].keys()), ["bazaar.yaml", "curated.yaml"])

            # Resolving a conflict removes its .ohio-new sidecar and clears its state entry.
            self.write_file(live / "bazaar.yaml", (canonical / "bazaar.yaml").read_bytes())
            res2 = self.run_migrate(canonical, live, state, digests_file=digests)
            self.assertEqual(res2.returncode, 0)
            self.assertFalse((live / "bazaar.yaml.ohio-new").exists())
            saved2 = json.loads(state.read_text())
            self.assertEqual(sorted(saved2["conflicts"].keys()), ["curated.yaml"])

    def test_idempotent_and_preserves_admin_deletions(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical = self.make_canonical(root)
            live = root / "etc/bazaar"
            state = root / "var/lib/ohio/bazaar-migration.json"

            self.assertEqual(self.run_migrate(canonical, live, state).returncode, 0)
            mtime_before = state.stat().st_mtime_ns
            res = self.run_migrate(canonical, live, state)
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "")
            self.assertEqual(res.stderr, "")
            self.assertEqual(state.stat().st_mtime_ns, mtime_before)

            # Deleting a tracked file is preserved on subsequent boots.
            (live / "blocklist.yaml").unlink()
            res2 = self.run_migrate(canonical, live, state)
            self.assertEqual(res2.returncode, 0)
            self.assertFalse((live / "blocklist.yaml").exists())
            res3 = self.run_migrate(canonical, live, state)
            self.assertEqual(res3.returncode, 0)
            self.assertFalse((live / "blocklist.yaml").exists())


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


class UresourcedSessionProtectionTests(unittest.TestCase):
    """The active desktop keeps a memory floor that covers Tuna's session.slice."""

    def test_config_raises_the_user_and_session_floors(self) -> None:
        conf = configparser.ConfigParser(interpolation=None)
        conf.read_string((ROOT / "files/tuna/integration/uresourced.conf").read_text())
        self.assertEqual(conf["ActiveUser"]["MemoryMin"], "1G")
        self.assertEqual(conf["SessionSlice"]["MemoryMin"], "768M")
        self.assertEqual(conf["Global"]["MaxMemoryMin"], "10%")

    def test_element_installs_it_over_etc(self) -> None:
        element = (ROOT / "elements/tuna/session-integration.bst").read_text()
        self.assertIn('install -Dm0644 uresourced.conf "%{install-root}%{datadir}/ohio/uresourced.conf"', element)
        self.assertIn("install -m0644 /usr/share/ohio/uresourced.conf /etc/uresourced.conf", element)


class GdmFallbackSessionTests(unittest.TestCase):
    """Tuna stays GDM's fallback even when /etc/gdm/custom.conf is replaced."""

    def test_greeter_rewrites_gdms_built_in_default(self) -> None:
        element = (ROOT / "elements/tuna/greeter.bst").read_text()
        self.assertIn("schemas=%{datadir}/gdm/gdm.schemas", element)
        self.assertIn("s#<default>gnome</default>#<default>tuna</default>#", element)
        self.assertIn("re-fit Tuna as the fallback", element)

    def test_custom_conf_still_names_tuna(self) -> None:
        self.assertIn("FallbackSession=tuna", (ROOT / "files/tuna/custom.conf").read_text())


class RunaSessionTests(unittest.TestCase):
    """Runa is the only shell."""

    def test_the_default_session_runs_runa(self) -> None:
        runa = (ROOT / "elements/tuna/runa.bst").read_text()
        self.assertIn(
            'install -Dm0644 runa/data/tuna.desktop '
            '"%{install-root}%{datadir}/wayland-sessions/tuna.desktop"', runa)
        # One entry for Runa at the login screen, not two.
        self.assertNotIn("wayland-sessions/runa.desktop", runa)
        self.assertIn("- tuna/runa.bst", (ROOT / "elements/bluefin/deps.bst").read_text())

    def test_no_gtk_shell_is_built_or_offered(self) -> None:
        element = (ROOT / "elements/tuna/tuna-desktop.bst").read_text()
        self.assertNotIn("tuna-shell-gtk", element)
        self.assertNotIn("tuna-gtk", element)
        # Two elements must not install the same file.
        self.assertNotIn('wayland-sessions/tuna.desktop"', element)


class DockFavouritesTests(unittest.TestCase):
    """The dock names only apps the image installs (#124)."""

    def test_favorite_apps_are_pinned(self) -> None:
        parser = configparser.ConfigParser(interpolation=None)
        parser.read(ROOT / "files/tuna/branding/zz2-ohio-branding.gschema.override")
        favourites = ast.literal_eval(parser["org.gnome.shell"]["favorite-apps"])
        self.assertEqual(favourites, [
            "org.mozilla.firefox.desktop",
            "org.gnome.Nautilus.desktop",
            "org.tunaos.blueshell.desktop",
            "io.github.kolunmi.Bazaar.desktop",
        ])
        for absent in ("org.mozilla.thunderbird.desktop", "org.gnome.Software.desktop", "code.desktop"):
            self.assertNotIn(absent, favourites)


class SpeechDefaultsTests(unittest.TestCase):
    def test_libpiper_does_not_install_the_unrelocatable_command_line_tool(self) -> None:
        element = (ROOT / "elements/tuna/spiel/libpiper.bst").read_text()
        self.assertIn('rm -f "%{install-root}%{libpiper-prefix}/bin/piper_exe"', element)

    def test_orca_defaults_speak_through_spiel_with_espeak(self) -> None:
        element = (ROOT / "elements/tuna/spiel/orca-defaults.bst").read_text()
        self.assertIn("speech-server-factory='spiel'", element)
        self.assertIn("synthesizer='org.espeak.Speech.Provider'", element)


class FirefoxSystemconfigTests(unittest.TestCase):
    """Flatpak Firefox systemconfig policies and reversible defaults (tuna-os/ohio#461, #474)."""

    COMMON = ROOT / "elements/bluefin/common.bst"

    def _heredoc(self, target_suffix: str) -> str:
        text = self.COMMON.read_text()
        pattern = re.compile(
            rf"cat > \"%{{install-root}}\${{FIREFOX_SYSTEMCONFIG}}/{re.escape(target_suffix)}\" <<'EOF'\n"
            rf"(.*?)\n\s*EOF\n",
            re.S,
        )
        match = pattern.search(text)
        self.assertIsNotNone(match, f"Missing heredoc for {target_suffix} in {self.COMMON}")
        lines = match.group(1).splitlines()
        indents = [len(line) - len(line.lstrip(" ")) for line in lines if line.strip()]
        margin = min(indents) if indents else 0
        return "\n".join(line[margin:] if len(line) >= margin else line for line in lines)

    def test_policies_omit_skip_terms_and_disable_password_prompt_by_default(self) -> None:
        policies = json.loads(self._heredoc("policies/policies.json"))["policies"]
        self.assertNotIn("SkipTermsOfUse", policies)
        self.assertIs(policies["OfferToSaveLoginsDefault"], False)
        self.assertNotIn("OfferToSaveLogins", policies)

    def test_self_close_pref_is_installed_and_unlocked(self) -> None:
        common = self.COMMON.read_text()
        self.assertIn(
            'L+ /var/lib/flatpak/extension/org.mozilla.firefox.systemconfig/%{arch}/stable - - - - %s\\n',
            common,
        )
        pref_js = self._heredoc("defaults/pref/99-ohio.js")
        self.assertIn('pref("dom.allow_scripts_to_close_windows", true);', pref_js)
        self.assertNotIn("lockPref", pref_js)


class CommonLeftoversTests(unittest.TestCase):
    """Ohio drops Bluefin's uwelcome links and uninstalled goose-desktop shortcuts (#462)."""

    COMMON = ROOT / "elements/bluefin/common.bst"
    UWELCOME_PATCH = ROOT / "patches/common/0013-uwelcome-ohio-links.patch"
    KEYBINDINGS_PATCH = ROOT / "patches/common/0014-keybindings-drop-goose-desktop.patch"
    MENU_PATCH = ROOT / "patches/common/0015-logo-menu-tunaos-docs.patch"
    CHAIRLIFT_PATCH = ROOT / "patches/common/0011-chairlift-tuna-config.patch"

    def test_uwelcome_links_point_to_ohio_and_tunaos(self) -> None:
        self.assertIn("path: patches/common/0013-uwelcome-ohio-links.patch", self.COMMON.read_text())
        patch = self.UWELCOME_PATCH.read_text()
        self.assertRegex(patch, r"^Upstream-Status:\s*(Submitted|Pending|Inappropriate|Accepted|Backport|Not-applicable)")
        self.assertIn("--- a/system_files/shared/etc/uwelcome/config.toml", patch)
        self.assertIn('-url = "https://issues.projectbluefin.io/"', patch)
        self.assertIn('-url = "https://docs.projectbluefin.io/"', patch)
        self.assertIn('+url = "https://github.com/tuna-os/ohio/issues/new?template=bug-report.yml"', patch)
        self.assertIn('+url = "https://tunaos.org/docs/"', patch)

    def test_chairlift_documentation_link_is_tunaos_docs(self) -> None:
        patch = self.CHAIRLIFT_PATCH.read_text()
        self.assertIn("+    chat: https://tunaos.org/docs/\n", patch)

    def test_logo_menu_opens_tunaos_docs_and_has_no_ask_bluefin(self) -> None:
        common = self.COMMON.read_text()
        self.assertIn("path: patches/common/0015-logo-menu-tunaos-docs.patch", common)
        # The patch replaces the old guard, which required Bluefin's PDF entry.
        self.assertNotIn("/usr/share/doc/bluefin/bluefin\\.pdf", common)
        patch = self.MENU_PATCH.read_text()
        self.assertRegex(patch, r"^Upstream-Status:\s*Inappropriate")
        self.assertIn("--- a/system_files/bluefin/etc/dconf/db/distro.d/04-bluefin-custom-command-menu", patch)
        # The menu as the patch leaves it: context and added lines.
        after = [line[1:] for line in patch.split("\n@@", 1)[1].splitlines() if line.startswith((" ", "+"))]
        self.assertIn("command10=('Documentation', 'xdg-open https://tunaos.org/docs/', '', true)", after)
        self.assertNotIn("Ask Bluefin", "\n".join(after))
        self.assertIn("command-order=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]", after)

    def test_goose_desktop_keybindings_are_dropped(self) -> None:
        self.assertIn("path: patches/common/0014-keybindings-drop-goose-desktop.patch", self.COMMON.read_text())
        patch = self.KEYBINDINGS_PATCH.read_text()
        self.assertRegex(patch, r"^Upstream-Status:\s*(Submitted|Pending|Inappropriate|Accepted|Backport|Not-applicable)")
        self.assertIn("--- a/system_files/bluefin/etc/dconf/db/distro.d/02-bluefin-keybindings", patch)
        self.assertIn("-[org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom3]", patch)
        self.assertIn("-binding='<Control><Alt>BackSpace'", patch)
        self.assertIn("-[org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom5]", patch)
        self.assertIn("-binding='<Super><Shift>Return'", patch)
        self.assertEqual(patch.count("-command='/home/linuxbrew/.linuxbrew/bin/goose-desktop'"), 2)
        self.assertIn(
            "--- a/system_files/bluefin/usr/share/glib-2.0/schemas/zz0-bluefin-modifications.gschema.override",
            patch,
        )
        added = "\n".join(line for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++"))
        self.assertNotIn("goose-desktop", added)
        self.assertNotIn("custom3", added)
        self.assertNotIn("custom5", added)
        for kept in ("custom0/", "custom1/", "custom2/", "custom4/"):
            self.assertIn(kept, added)
        self.assertNotIn("goose-desktop", (ROOT / "files/dconf/06-dakota-keybindings").read_text())
        self.assertIn("open-agent=['<Shift><Control><Super>a']", (ROOT / "files/dconf/15-tuna-agents").read_text())


class GnomeTourTests(unittest.TestCase):
    def test_no_element_ships_gnome_tour(self) -> None:
        # Its pages teach GNOME Shell's gestures; Tuna Desktop has its own tour.
        users = [
            str(element.relative_to(ROOT))
            for element in sorted((ROOT / "elements").rglob("*.bst"))
            if re.search(r"^\s*-.*\bgnome-tour\.bst", element.read_text(), re.MULTILINE)
        ]
        self.assertEqual(users, [])


if __name__ == "__main__":
    unittest.main()
