#!/usr/bin/env python3
"""GNOME Settings with the patches Ohio carries (tuna/gnome-control-center.bst)."""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/tuna/gnome-control-center.bst"
PATCHES = ROOT / "patches/gnome-control-center"


class GccOverrideTests(unittest.TestCase):
    def test_the_junction_replaces_gnome_build_metas_element(self) -> None:
        junction = (ROOT / "elements/gnome-build-meta.bst").read_text()
        self.assertIn("    core/gnome-control-center.bst: tuna/gnome-control-center.bst\n", junction)

    def test_the_element_builds_the_release_with_the_patch_queue(self) -> None:
        element = ELEMENT.read_text()
        self.assertRegex(
            element,
            r"url: gnome_downloads:gnome-control-center/\d+/gnome-control-center-\d+\.\d+\.tar\.xz",
        )
        self.assertIn("- kind: patch_queue\n  path: patches/gnome-control-center\n", element)

    def test_every_patch_says_where_it_stands_upstream(self) -> None:
        patches = sorted(PATCHES.glob("*.patch"))
        self.assertTrue(patches)
        for number, patch in enumerate(patches, 1):
            self.assertTrue(patch.name.startswith(f"{number:04d}-"), patch.name)
            self.assertRegex(
                patch.read_text(),
                r"\nUpstream-Status: (Submitted|Pending|Inappropriate|Accepted|Backport)",
                patch.name,
            )

    def test_the_seeing_page_offers_tunas_color_filter(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("panels/universal-access/cc-ua-seeing-page.blp", text)
        self.assertIn('#define TUNA_COLOR_FILTER_SCHEMA "org.tuna.shell.color-filter"', text)
        self.assertTrue(re.search(r'^\+.*g_settings_bind \(self->color_filter_settings, "enabled"', text, re.M))

    def test_accessibility_offers_a_speech_page_that_spiel_and_orca_follow(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("panels/universal-access/cc-ua-speech-page.c", text)
        self.assertRegex(text, re.compile(r"^\+template \$CcUaSpeechPage: Adw\.NavigationPage \{$", re.M))
        self.assertRegex(text, re.compile(r'^\+#define ORCA_SPEECH_PATH "/org/gnome/orca/default/speech/"$', re.M))
        self.assertRegex(text, re.compile(r'^\+ +g_settings_set_string \(self->orca_speech_settings, "synthesizer",$', re.M))
        self.assertRegex(text, re.compile(r'^\+ +\$CcListRow voice_row \{$', re.M))
        self.assertRegex(text, re.compile(r"^\+.*;Speech;Voice;Text;to;speech;TTS;Read;aloud;Piper;eSpeak;Narrator;", re.M))
        self.assertIn("- tuna/spiel/libspiel.bst\n", ELEMENT.read_text())

    def test_the_speech_page_writes_the_voice_to_tunas_read_aloud(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn('#define TUNA_SPEECH_SCHEMA "org.tuna.speech"', text)
        for key in ("provider", "voice", "rate", "pitch", "shortcuts-enabled", "read-notifications"):
            self.assertRegex(text, re.compile(rf'^\+.*"{key}"', re.M))

    def test_the_speech_page_turns_on_tunas_dictation_key(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn('#define TUNA_DICTATION_SCHEMA "org.tuna.dictation"', text)
        self.assertIn('#define TUNA_DICTATE_KEY "dictate"', text)
        self.assertRegex(text, re.compile(r'^\+ +g_settings_bind \(self->tuna_dictation_settings, "enabled", self->dictation_row', re.M))

    def test_online_accounts_names_providers_it_has_no_strings_for(self) -> None:
        # The Matrix provider showed as "Other" (tuna-desktop#1546).
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("panels/online-accounts/cc-online-account-provider-row.c", text)
        self.assertTrue(re.search(r'^-.*C_\("Online Account", "Other"\), NULL \};$', text, re.M))
        self.assertTrue(re.search(r"^\+ +provider_name = goa_provider_get_provider_name \(provider, NULL\);$", text, re.M))

    def test_power_panel_watches_power_profiles_asynchronously(self) -> None:
        # Avoid 25 s main-thread freeze when Power Profiles activation stalls (ohio#153).
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("panels/power/cc-power-panel.c", text)
        self.assertRegex(
            text,
            re.compile(r'^\+.*g_bus_watch_name \(G_BUS_TYPE_SYSTEM, "org\.freedesktop\.UPower\.PowerProfiles"', re.M),
        )
        self.assertRegex(
            text,
            re.compile(r"^\+.*g_dbus_proxy_new \(connection, G_DBUS_PROXY_FLAGS_DO_NOT_AUTO_START", re.M),
        )
        self.assertRegex(
            text,
            re.compile(r"^-.*cc_object_storage_create_dbus_proxy_sync \(", re.M),
        )

    def test_remote_desktop_page_offers_tuna_remote(self) -> None:
        # Shown only while org.tunaos.Remote is installed (ohio#341).
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("panels/system/remote-desktop/cc-desktop-sharing-page.blp", text)
        self.assertIn('#define TUNA_REMOTE_DESKTOP_ID "org.tunaos.Remote.desktop"', text)
        self.assertRegex(text, re.compile(r"^\+.*g_desktop_app_info_new \(TUNA_REMOTE_DESKTOP_ID\)", re.M))
        self.assertRegex(
            text,
            re.compile(r"^\+ +Adw\.PreferencesGroup tuna_remote_group \{\n\+ +visible: false;$", re.M),
        )
        self.assertNotRegex(text, re.compile(r'^\+.*"flatpak', re.M))

    def test_the_build_runs_the_tuna_remote_test(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("+++ b/tests/system/test-tuna-remote-launcher.c\n", text)
        self.assertRegex(ELEMENT.read_text(), r"\n +meson test -C %\{build-dir\} .*\btest-tuna-remote-launcher\n")


if __name__ == "__main__":
    unittest.main()
