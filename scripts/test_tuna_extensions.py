"""Ohio ships Tuna extension ports in place of Dakota's GNOME Shell extensions.

tuna-desktop docs/extension-ports.md decides where each of Dakota's GNOME
Shell extensions lives under Tuna Desktop. Ohio has no GNOME session, so the
GNOME Shell extension elements stay out of the image; the Tuna ports, their
backends and Dakota's defaults go in.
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

# Dakota's default GNOME Shell extension uuid -> where Ohio gets it.
PORTS = {
    # Owner decision: Valent in place of GSConnect.
    "gsconnect@andyholmes.github.io": "org.tuna.extensions.Valent",
    "custom-command-list@storageb.github.com": "org.tuna.extensions.CommandMenu",
    "BudsLink-Companion@maniacx.github.com": "org.tuna.extensions.BudsLink",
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
        expected = sorted(PORTS[uuid] for uuid in dakota if uuid in PORTS)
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
        self.assertIn("tuna/valent-nautilus.bst", deps)
        files_ext = (ROOT / "elements/tuna/valent-nautilus.bst").read_text()
        self.assertIn("nautilus-python/extensions/valent-nautilus.py", files_ext)
        preinstall = ROOT / "files/oci/bluefin-flatpak/preinstall.d/org.tunaos.valent.preinstall"
        self.assertIn("[Flatpak Preinstall org.tunaos.valent]", preinstall.read_text())
        # Tuna's build from FlatPark (signed, from bluefin/common.bst), not
        # ca.andyholmes.Valent (not on Flathub) and not a remote of Ohio's own.
        self.assertIn("Branch=stable", preinstall.read_text())
        self.assertFalse(
            (ROOT / "files/oci/bluefin-flatpak/preinstall.d/ca.andyholmes.Valent.preinstall").exists()
        )
        self.assertFalse(list(ROOT.joinpath("files").rglob("*.flatpakrepo")))
        self.assertIn("bluefin/common.bst", deps)
        defaults = DEFAULTS.read_text()
        for keyfile in ("06-dakota-keybindings", "08-dakota-extension-defaults"):
            self.assertIn(f"distro.d/{keyfile}", defaults)
        self.assertIn("zz3-tuna-extensions.gschema.override", defaults)

    def test_tuna_desktop_installs_ports_when_present(self) -> None:
        element = (ROOT / "elements/tuna/tuna-desktop.bst").read_text()
        self.assertIn("-p tuna-extension-ports", element)
        self.assertIn("/libexec/tuna-extensions/", element)
        self.assertIn("%{datadir}/tuna/extensions/", element)
        self.assertIn("glib-compile-schemas --strict %{datadir}/tuna/extensions/schemas", element)


if __name__ == "__main__":
    unittest.main()
