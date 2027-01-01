"""Ohio ships Tuna extension ports in place of Dakota's GNOME Shell extensions.

Each of Dakota's GNOME Shell extensions is either built into Tuna Desktop
(its docs/extension-ports.md) or a Tuna extension of Ohio's own
(extensions/README.md). Ohio has no GNOME session, so the GNOME Shell extension
elements stay out of the image; the ports, their backends and Dakota's defaults
go in.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPS = ROOT / "elements/bluefin/deps.bst"
VALIDATOR = ROOT / "elements/bluefin/shell-extensions/disable-ext-validator.bst"
OVERRIDE = ROOT / "files/tuna-extensions/zz3-tuna-extensions.gschema.override"
DEFAULTS = ROOT / "elements/tuna/extension-defaults.bst"
DOCK = ROOT / "files/dconf/09-tuna-dock"
BLUR = ROOT / "files/dconf/10-tuna-blur"
CLIPBOARD = ROOT / "files/dconf/11-tuna-clipboard"
SHAKE = ROOT / "files/dconf/12-tuna-shake-to-find"
QUICK_SETTINGS = ROOT / "files/dconf/17-tuna-quick-settings"

# Dakota's default GNOME Shell extension uuid -> where Ohio gets it.
PORTS = {
    # Owner decision: Valent in place of GSConnect.
    "gsconnect@andyholmes.github.io": "org.tuna.extensions.Valent",
    "custom-command-list@storageb.github.com": "org.tuna.extensions.CommandMenu",
    "BudsLink-Companion@maniacx.github.com": "org.tuna.extensions.BudsLink",
}
# Tuna extensions Ohio turns on though Dakota does not.
# Tailscale (owner decision, #235): it shows nothing without a running tailscaled.
# Passwords: it shows nothing without Bitwarden's or 1Password's program.
OHIO_EXTRAS = {
    "org.tuna.extensions.Tailscale",
    "org.tuna.extensions.BudsLink",
    "org.tuna.extensions.Passwords",
}
BUILT_IN_OR_NATIVE = {
    "caffeine@patapon.info",
    "appindicatorsupport@rgcjonas.gmail.com",
    "bazaar-integration@kolunmi.github.io",
    "fuzzy-application-search@mkhl.codeberg.page",
    "gradia-integration@alexandervanhee.github.io",
    "blur-my-shell@aunetx",
    "dash-to-dock@micxgx.gmail.com",
    "tilingshell@ferrarodomenico.com",
}


def listed(text: str, key: str) -> list[str]:
    match = re.search(rf"^{key}=\[(.*)\]$", text, re.M)
    if not match:
        return []
    return re.findall(r"'([^']+)'", match.group(1))


class TunaExtensionPorts(unittest.TestCase):
    def test_gnome_shell_extensions_stay_out_of_the_image(self) -> None:
        deps = DEPS.read_text()
        self.assertNotIn("gnome-shell-extensions.bst", deps)
        self.assertNotIn("shell-extensions/", deps)
        self.assertIn("tuna/tuna-desktop.bst", deps)

    def test_every_dakota_default_has_a_tuna_home(self) -> None:
        dakota = listed(VALIDATOR.read_text(), "      enabled-extensions")
        self.assertTrue(dakota, "Dakota's default list was found")
        for uuid in dakota:
            self.assertTrue(
                uuid in PORTS or uuid in BUILT_IN_OR_NATIVE,
                f"{uuid} has no Tuna home in docs/extension-ports.md",
            )

    def test_tuna_defaults_match_dakota_defaults(self) -> None:
        dakota = set(listed(VALIDATOR.read_text(), "      enabled-extensions"))
        enabled = listed(OVERRIDE.read_text(), "enabled-extensions")
        expected = sorted({PORTS[uuid] for uuid in dakota if uuid in PORTS} | OHIO_EXTRAS)
        self.assertEqual(sorted(enabled), expected)
        self.assertIn("[org.tuna.shell.extensions]", OVERRIDE.read_text())

    def test_built_ins_follow_dakota(self) -> None:
        # Tuna enables these built-ins for no one; Ohio turns on each one
        # whose GNOME extension Dakota enables by default.
        text = OVERRIDE.read_text()
        dakota = set(listed(VALIDATOR.read_text(), "      enabled-extensions"))
        switches = {
            "caffeine@patapon.info": ("[org.tuna.shell.caffeine]", "show-toggle=true"),
            "fuzzy-application-search@mkhl.codeberg.page": ("[org.tuna.shell.search]", "fuzzy-app-search=true"),
            "bazaar-integration@kolunmi.github.io": ("[org.tuna.shell.app-menu]", "flatpak-store-pages=true"),
            "gradia-integration@alexandervanhee.github.io": ("[org.tuna.shell.screenshot]", "gradia-integration=true"),
            "appindicatorsupport@rgcjonas.gmail.com": ("[org.tuna.shell.tray]", "enabled=true"),
        }
        for uuid, (group, line) in switches.items():
            self.assertIn(uuid, dakota)
            self.assertIn(group, text)
            section = text.split(group, 1)[1].split("\n[", 1)[0]
            self.assertIn(line, section, f"{uuid} is on as in Dakota")

    def test_backends_and_defaults_ship(self) -> None:
        deps = DEPS.read_text()
        for element in (
            "bluefin/tailscale-setup.bst",
            "bluefin/syncthing.bst",
            "tuna/extension-defaults.bst",
        ):
            self.assertIn(element, deps)
        # Valent's Flatpak in place of GSConnect's daemon.
        self.assertFalse((ROOT / "elements/tuna/gsconnect.bst").exists())
        self.assertNotIn("gsconnect", deps)
        self.assertIn("tuna/valent.bst", deps)
        valent_bst = (ROOT / "elements/tuna/valent.bst").read_text()
        self.assertIn("%{datadir}/flatpak/preinstall.d/org.tunaos.valent.preinstall", valent_bst)
        self.assertIn("tuna/valent-nautilus.bst", deps)
        files_ext = (ROOT / "elements/tuna/valent-nautilus.bst").read_text()
        self.assertIn("nautilus-python/extensions/valent-nautilus.py", files_ext)
        preinstall = ROOT / "files/tuna/valent/org.tunaos.valent.preinstall"
        self.assertIn("[Flatpak Preinstall org.tunaos.valent]", preinstall.read_text())
        self.assertFalse(list((ROOT / "files/tuna/valent").glob("*.flatpakrepo")))
        self.assertFalse((ROOT / "files/oci/bluefin-flatpak/preinstall.d/ca.andyholmes.Valent.preinstall").exists())
        defaults = DEFAULTS.read_text()
        for keyfile in ("06-dakota-keybindings", "08-dakota-extension-defaults"):
            self.assertIn(f"distro.d/{keyfile}", defaults)
        self.assertIn("zz3-tuna-extensions.gschema.override", defaults)

    def test_tuna_desktop_installs_its_own_extensions(self) -> None:
        # Agent Quota. The ports are tuna/ohio-extensions.bst's
        # (scripts/test_ohio_extensions.py).
        element = (ROOT / "elements/tuna/tuna-desktop.bst").read_text()
        self.assertIn("-p tuna-extension-ports", element)
        self.assertIn("/libexec/tuna-extensions/", element)
        self.assertIn("%{datadir}/tuna/extensions/", element)
        self.assertIn("glib-compile-schemas --strict %{datadir}/tuna/extensions/schemas", element)


class TunaExtensionsWindow(unittest.TestCase):
    """The Extensions window is built and installed (tuna-os/ohio#600)."""

    ELEMENT = (ROOT / "elements/tuna/tuna-desktop.bst").read_text()

    def test_crate_is_built(self) -> None:
        build = self.ELEMENT.split("cargo build", 1)[1].split("install-commands:", 1)[0]
        self.assertIn("-p tuna-extensions-app", build)

    def test_window_is_installed_unconditionally(self) -> None:
        for name in (
            "target/release/tuna-extensions ",
            "org.tuna.Extensions.desktop",
            "org.tuna.Extensions.svg",
            "org.tuna.Extensions.service",
            "org.tuna.Extensions.search-provider.ini",
        ):
            self.assertIn(name, self.ELEMENT)
        # A guard would ship an image without the window and say nothing.
        self.assertNotIn("-x target/release/tuna-extensions ]", self.ELEMENT)


class TunaDock(unittest.TestCase):
    """Dakota ships Dash to Dock on; Ohio ships Tuna's dock on (#1507:
    an image's enabled-extensions default no longer turns it on)."""

    def section(self) -> dict[str, str]:
        keys, inside = {}, False
        for line in DOCK.read_text().splitlines():
            line = line.strip()
            if line.startswith("["):
                inside = line == "[org/gnome/shell/extensions/dash-to-dock]"
            elif inside and "=" in line and not line.startswith("#"):
                key, value = line.split("=", 1)
                keys[key] = value
        return keys

    def test_the_dock_is_on_with_dakotas_dock(self) -> None:
        keys = self.section()
        self.assertEqual(keys.get("enabled"), "true")
        # Dakota's effective dock: the extension's defaults.
        for key, value in {
            "dock-position": "'BOTTOM'",
            "intellihide": "true",
            "autohide": "true",
            "dash-max-icon-size": "48",
            "show-trash": "true",
        }.items():
            self.assertEqual(keys.get(key), value, key)

    def test_the_keyfile_is_installed_into_the_distro_database(self) -> None:
        self.assertIn(
            '"%{install-root}%{sysconfdir}/dconf/db/distro.d/09-tuna-dock"',
            DEFAULTS.read_text(),
        )


def keyfile_sections(path: Path) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {}
    current = None
    for line in path.read_text().splitlines():
        line = line.strip()
        if line.startswith("["):
            current = sections.setdefault(line.strip("[]"), {})
        elif current is not None and "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            current[key] = value
    return sections


class TunaBlur(unittest.TestCase):
    """Dakota ships Blur my Shell on; Ohio ships Tuna's shell blur on with
    Dakota's effective look."""

    def test_the_blur_is_on_with_dakotas_parts_and_look(self) -> None:
        sections = keyfile_sections(BLUR)
        blur = sections["org/tuna/shell/blur"]
        self.assertEqual(blur["enabled"], "true")
        for part in ("panel", "dash", "quick-settings"):
            self.assertEqual(blur[part], "true", part)
        # Blur my Shell does not override the bar's background next to
        # windows by default.
        self.assertEqual(blur["panel-opaque-near-windows"], "false")
        look = sections["org/gnome/shell/extensions/blur-my-shell"]
        self.assertEqual((look["sigma"], look["brightness"]), ("30", "0.6"))

    def test_the_keyfile_is_installed_into_the_distro_database(self) -> None:
        self.assertIn(
            '"%{install-root}%{sysconfdir}/dconf/db/distro.d/10-tuna-blur"',
            DEFAULTS.read_text(),
        )



class TunaClipboard(unittest.TestCase):
    """Owner decision (tuna-desktop#1556): Ohio turns Tuna's clipboard
    history on and binds it to Super+V; GNOME's notification list keeps
    Super+M."""

    def test_the_history_is_on_with_super_v(self) -> None:
        sections = keyfile_sections(CLIPBOARD)
        clipboard = sections["org/tuna/shell/clipboard"]
        self.assertEqual(clipboard["enabled"], "true")
        self.assertEqual(clipboard["toggle-clipboard-history"], "['<Super>v']")
        tray = sections["org/gnome/shell/keybindings"]["toggle-message-tray"]
        self.assertEqual(tray, "['<Super>m']")

    def test_the_keyfile_is_installed_into_the_distro_database(self) -> None:
        self.assertIn(
            '"%{install-root}%{sysconfdir}/dconf/db/distro.d/11-tuna-clipboard"',
            DEFAULTS.read_text(),
        )

    def test_no_other_keyfile_binds_super_v(self) -> None:
        for path in sorted((ROOT / "files/dconf").iterdir()):
            if path == CLIPBOARD:
                continue
            self.assertNotIn("<Super>v'", path.read_text(), path.name)


class TunaShakeToFindTests(unittest.TestCase):
    """Shake to find the pointer: off in Tuna Desktop, on in Ohio."""

    def test_shake_to_find_is_on(self) -> None:
        sections = keyfile_sections(SHAKE)
        self.assertEqual(sections["org/tuna/shell/pointer"]["shake-to-find"], "true")

    def test_the_keyfile_is_installed_into_the_distro_database(self) -> None:
        self.assertIn(
            '"%{install-root}%{sysconfdir}/dconf/db/distro.d/12-tuna-shake-to-find"',
            DEFAULTS.read_text(),
        )


class TunaQuickSettingsTests(unittest.TestCase):
    """Editable Quick Settings: off in Tuna Desktop, on in Ohio (owner
    decision, tuna-desktop#1645)."""

    def test_only_editing_is_set(self) -> None:
        # layout and hidden stay unset: users start from the standard grid.
        self.assertEqual(
            keyfile_sections(QUICK_SETTINGS),
            {"org/tuna/shell/quick-settings": {"editable": "true"}},
        )

    def test_the_keyfile_is_installed_into_the_distro_database(self) -> None:
        self.assertIn(
            'dconf/17-tuna-quick-settings "%{install-root}%{sysconfdir}/dconf/db/distro.d/17-tuna-quick-settings"',
            DEFAULTS.read_text(),
        )

    def test_the_pinned_tuna_desktop_has_the_editor_and_its_accessibility_fix(self) -> None:
        # tuna-desktop#2186 added the editor; #2273 (f174a0dc) let assistive
        # technology press its check boxes. `bst source track` counts 2042
        # commits from v1.0.0-beta.4 to f174a0dc (`git describe` counts
        # differently). A pin moved back past it must not ship this default.
        element = (ROOT / "elements/tuna/tuna-desktop.bst").read_text()
        match = re.search(r"^  ref: (v\S+)-(\d+)-g[0-9a-f]{40}$", element, re.M)
        self.assertIsNotNone(match, "the pin is a git describe of main")
        tag, commits = match.groups()
        # The count restarts at each tag, and every later tag has the fix.
        if tag == "v1.0.0-beta.4":
            self.assertGreaterEqual(int(commits), 2042)

    def test_editing_is_not_locked(self) -> None:
        # A dconf lock is a key's or directory's path in a file under a
        # database's locks/ directory. Any element, or a file or patch it
        # ships, could add one.
        locked = re.compile(r"/org/tuna/shell/quick-settings/|\bdconf/db/[\w.%{}-]+/locks\b")
        for tree in ("elements", "files", "include", "patches"):
            for path in sorted((ROOT / tree).rglob("*")):
                if path.is_file() and not path.is_symlink():
                    found = locked.search(path.read_text(errors="ignore"))
                    self.assertIsNone(found, path.relative_to(ROOT))


if __name__ == "__main__":
    unittest.main()
