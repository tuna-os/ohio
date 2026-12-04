#!/usr/bin/env python3
"""Source checks for Ohio's TunaOS branding and its default terminal.

These read the files the image is built from; the installed-image proof is
scripts/branding-proof.sh, run by test-plain-install.yml.
"""

from pathlib import Path
import json
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / "files/tuna/branding"
WALLPAPER_URI = "'file:///usr/share/backgrounds/tunaos/tunaos-default.jpg'"
# tuna-os/tunaOS docs/branding/anime-wallpapers.json, albacore's jpeg_sha256.
ALBACORE_SHA256 = "01f96d5dfba7c2570937eadc71de12388ca11ddf927031786fdbfb0d7b48ea2c"


def element(name: str) -> str:
    # Plain text: CI's Python has no YAML parser, and these are substring checks.
    return (ROOT / "elements" / name).read_text()


def override_keys() -> dict[tuple[str, str], str]:
    keys, section = {}, None
    for line in (BRANDING / "zz2-ohio-branding.gschema.override").read_text().splitlines():
        if line.startswith("["):
            section = line.strip("[]")
        elif "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            keys[(section, key)] = value
    return keys


class BrandingSourceTests(unittest.TestCase):
    def test_image_ships_tunaos_branding_and_blueshell_not_bluefin_art_or_ghostty(self):
        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        for wanted in ("tuna/branding.bst", "tuna/blueshell.bst", "tuna/gnome-shell-schemas.bst"):
            self.assertIn(f"  - {wanted}", deps)
        for gone in ("bluefin/ghostty.bst", "bluefin/wallpapers.bst", "bluefin/wallpaper-month.bst"):
            self.assertNotIn(gone, deps)
        self.assertFalse((ROOT / "elements/bluefin/wallpapers.bst").exists())
        self.assertFalse((ROOT / "files/wallpaper-month").exists())

    def test_wallpaper_is_tunaos_albacore_art_pinned_by_its_record_checksum(self):
        text = element("tuna/branding.bst")
        self.assertEqual(text.count("- kind: remote"), 1)
        self.assertRegex(text, r"\n  url: github-raw:tuna-os/tunaOS/[0-9a-f]{40}/system_files/"
                         r"usr/share/backgrounds/tunaos/albacore\.jpg\n  ref: " + ALBACORE_SHA256 + "\n")

    def test_defaults_name_the_wallpaper_accent_and_terminal(self):
        keys = override_keys()
        self.assertEqual(keys[("org.gnome.desktop.background", "picture-uri")], WALLPAPER_URI)
        self.assertEqual(keys[("org.gnome.desktop.background", "picture-uri-dark")], WALLPAPER_URI)
        self.assertEqual(keys[("org.gnome.desktop.screensaver", "picture-uri")], WALLPAPER_URI)
        self.assertEqual(keys[("org.gnome.desktop.interface", "accent-color")], "'blue'")
        self.assertEqual(keys[("org.gnome.desktop.default-applications.terminal", "exec")],
                         "'xdg-terminal-exec'")
        self.assertIn("'org.tunaos.blueshell.desktop'", keys[("org.gnome.shell", "favorite-apps")])
        # Sorted after common's zz0/zz1 overrides, so these values win.
        self.assertLess("zz1-bluefin-gdm.gschema.override", "zz2-ohio-branding.gschema.override")

    def test_terminal_lists_and_keybindings_launch_blueshell(self):
        entries = [line for line in (BRANDING / "xdg-terminals.list").read_text().splitlines()
                   if line and not line.startswith("#")]
        self.assertEqual(entries, ["org.tunaos.blueshell.desktop"])
        install = element("tuna/branding.bst")
        self.assertIn("tuna-xdg-terminals.list gnome-xdg-terminals.list", install)
        self.assertIn('"%{install-root}%{sysconfdir}/xdg/xdg-terminals.list"', install)
        common = element("bluefin/common.bst")
        self.assertIn("xdg-terminal-exec/gnome-xdg-terminals.list", common)
        keybindings = (ROOT / "files/dconf/06-dakota-keybindings").read_text()
        self.assertEqual(keybindings.count("command='/usr/bin/xdg-terminal-exec'"), 2)

    def test_blueshell_windows_and_launchers_carry_its_app_id(self):
        install = element("tuna/blueshell.bst")
        self.assertIn("Exec=ghostty --class=org.tunaos.blueshell ", install)
        self.assertIn("'Open in Blueshell'", install)
        self.assertIn("NoDisplay=true", install)
        self.assertIn("rm -f \"%{install-root}%{datadir}\"/icons/hicolor/*/apps/com.mitchellh.ghostty.*",
                      install)
        self.assertRegex(install, r"\n    url: github_files:tuna-os/blueshell/archive/[0-9a-f]{40}\.tar\.gz\n")

    def test_fastfetch_is_tunaos_layout_without_bluefin_aliases(self):
        config = json.loads(re.sub(r"^\s*//.*$", "", (BRANDING / "fastfetch.jsonc").read_text(),
                                   flags=re.MULTILINE))
        self.assertEqual(config["logo"]["source"], "/usr/share/tunaos/fastfetch/ohio.txt")
        self.assertEqual(config["logo"]["color"]["1"], "38;2;0;105;218")
        system = next(m for m in config["modules"] if isinstance(m, dict) and m["type"] == "os")
        self.assertIn("part of TunaOS", system["format"])
        logo = (BRANDING / "ohio-fastfetch.txt").read_text()
        self.assertTrue(logo.startswith(" $1██████$2╗ $1██$2╗  $1██$2╗$1██$2╗ $1██████$2╗\n"))
        install = element("tuna/branding.bst")
        self.assertIn('"%{install-root}%{datadir}/tunaos/fastfetch/ohio.txt"', install)
        self.assertIn('"%{install-root}%{sysconfdir}/xdg/fastfetch/config.jsonc"', install)
        common = element("bluefin/common.bst")
        for alias in ("profile.d/ublue-fastfetch.sh", "vendor_conf.d/ublue-fastfetch.fish",
                      "%{bindir}/ublue-fastfetch"):
            self.assertIn(alias, common)
        self.assertNotIn("alias fastfetch", (BRANDING / "tunaos-fastfetch.sh").read_text())

    def test_boot_splash_is_ohio_branded_and_carried_by_the_initramfs(self):
        # `splash` (never `quiet`: CI's serial assertions read the boot text).
        self.assertIn("  - tuna/splash-kargs.bst", (ROOT / "elements/bluefin/deps.bst").read_text())
        kargs = element("tuna/splash-kargs.bst")
        self.assertIn('kargs = ["splash"]', kargs)
        self.assertNotIn('"quiet"', kargs)
        # bgrt draws the firmware logo with Ohio's boot logo as its
        # watermark. The theme element replaces GNOME OS's Plymouth theme in
        # the junction, so the initramfs, which includes that element,
        # carries it.
        defaults = (ROOT / "files/plymouth/plymouthd.defaults").read_text()
        self.assertIn("Theme=bgrt", defaults)
        theme = element("bluefin/plymouth-bluefin-theme.bst")
        self.assertIn('ohio-boot-logo.png "%{install-root}%{datadir}/plymouth/themes/spinner/watermark.png"', theme)
        self.assertIn("gnomeos-deps/plymouth-gnome-theme.bst: bluefin/plymouth-bluefin-theme.bst",
                      (ROOT / "elements/gnome-build-meta.bst").read_text())
        self.assertEqual((ROOT / "files/plymouth/ohio-boot-logo.png").read_bytes(),
                         (BRANDING / "ohio-boot-logo.png").read_bytes())

    def test_os_release_names_no_other_project(self):
        text = (ROOT / "include/os-release.yml").read_text()
        self.assertNotIn("projectbluefin", text)
        self.assertNotIn('variant="Bluefin', text)
        self.assertIn('LOGO: "tunaos"', text)
        self.assertIn("ANSI_COLOR=", text)


if __name__ == "__main__":
    unittest.main()
