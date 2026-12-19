#!/usr/bin/env python3
"""Source checks for Ohio's TunaOS branding and its default terminal.

These read the files the image is built from; the installed-image proof is
scripts/branding-proof.sh, run by test-plain-install.yml.
"""

from pathlib import Path
import json
import os
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
BRANDING = ROOT / "files/tuna/branding"
GENERATED = ROOT / "files/branding/generated"


def branding_env() -> dict[str, str]:
    """tunaos.toml's values, as scripts/render-branding.sh rendered them."""
    out = subprocess.run(["bash", "-c", f'set -a; . "{GENERATED}/branding.env"; env -0'],
                         check=True, capture_output=True, text=True).stdout
    return dict(item.split("=", 1) for item in out.split("\0") if "=" in item)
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

    def test_stale_bluefin_wallpaper_timer_and_keyring_launchers_are_neutralised(self):
        text = element("tuna/branding.bst")
        for unit in ("bluefin-dynamic-wallpaper.timer", "bluefin-dynamic-wallpaper.service"):
            self.assertIn(unit, text)
        self.assertIn("ln -sf /dev/null", text)
        for launcher in ("gnome-keyring-secrets", "gnome-keyring-pkcs11"):
            self.assertIn(launcher, text)
            desktop = (BRANDING / f"{launcher}.desktop").read_text()
            self.assertIn("\nHidden=true\n", desktop)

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
        # The accent is tunaos.toml's, in the rendered override that sorts
        # before this one; this file no longer sets it.
        self.assertNotIn(("org.gnome.desktop.interface", "accent-color"), keys)
        accent = GENERATED / "rootfs/usr/share/glib-2.0/schemas/zz1-tunaos-ohio-accent.gschema.override"
        self.assertIn(f"accent-color='{branding_env()['SIBLING_GNOME_ACCENT']}'", accent.read_text())
        self.assertLess("zz1-bluefin-gdm.gschema.override", accent.name)
        self.assertLess(accent.name, "zz2-ohio-branding.gschema.override")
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

    def test_blueshell_is_a_preinstalled_flatpak_not_built_into_the_image(self):
        install = element("tuna/blueshell.bst")
        self.assertIn("  path: files/tuna/blueshell\n", install)
        self.assertIn("org.tunaos.blueshell.preinstall", install)
        self.assertIn("'/usr/bin/flatpak', 'run', 'org.tunaos.blueshell'", install)
        self.assertIn("nautilus-python/extensions/ghostty.py", install)
        self.assertNotIn("github_files:tuna-os/blueshell/archive", install)
        self.assertNotIn("zig build", install)
        preinstall = (ROOT / "files/tuna/blueshell/org.tunaos.blueshell.preinstall").read_text()
        self.assertIn("[Flatpak Preinstall org.tunaos.blueshell]", preinstall)
        self.assertIn("Branch=stable", preinstall)
        self.assertIn("FlatPark", preinstall)

    def test_fastfetch_is_tunaos_layout_without_bluefin_aliases(self):
        env = branding_env()
        config = json.loads(re.sub(r"^\s*//.*$", "", (GENERATED / "rootfs/etc/xdg/fastfetch/config.jsonc").read_text(),
                                   flags=re.MULTILINE))
        self.assertEqual(config["logo"]["source"], f"/usr/share/tunaos/fastfetch/{env['SIBLING_ID']}.txt")
        self.assertEqual(config["logo"]["color"]["1"], "38;2;" + env["SIBLING_ACCENT_RGB"].replace(",", ";"))
        system = next(m for m in config["modules"] if isinstance(m, dict) and m["type"] == "os")
        self.assertIn(f"part of {env['TUNAOS_PROJECT_NAME']}", system["format"])
        install = element("tuna/branding.bst")
        self.assertIn("path: files/branding/generated/rootfs", install)
        self.assertIn('cp -a generated/. "%{install-root}/"', install)
        common = element("bluefin/common.bst")
        for alias in ("profile.d/ublue-fastfetch.sh", "vendor_conf.d/ublue-fastfetch.fish",
                      "%{bindir}/ublue-fastfetch"):
            self.assertIn(alias, common)
        self.assertNotIn("alias fastfetch", (GENERATED / "rootfs/etc/profile.d/tunaos-fastfetch.sh").read_text())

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
        defaults = (GENERATED / "rootfs/usr/share/plymouth/plymouthd.defaults").read_text()
        self.assertIn(f"Theme={branding_env()['SIBLING_PLYMOUTH']}\n", defaults)
        theme = element("bluefin/plymouth-bluefin-theme.bst")
        self.assertIn("path: files/branding/generated/rootfs/usr/share/plymouth/plymouthd.defaults", theme)
        self.assertIn('ohio-boot-logo.png "%{install-root}%{datadir}/plymouth/themes/spinner/watermark.png"', theme)
        self.assertIn("gnomeos-deps/plymouth-gnome-theme.bst: bluefin/plymouth-bluefin-theme.bst",
                      (ROOT / "elements/gnome-build-meta.bst").read_text())
        self.assertEqual((ROOT / "files/plymouth/ohio-boot-logo.png").read_bytes(),
                         (BRANDING / "ohio-boot-logo.png").read_bytes())

    def test_bluetooth_ertm_karg_overrides_retained_legacy_value(self):
        # bluetooth.disable_ertm=0 (the kernel default) so a retained legacy
        # =1 from an earlier deployment cannot make bluetoothd fail its
        # L2CAP listeners with EINVAL (tuna-os/ohio#168).
        self.assertIn("  - tuna/bluetooth-kargs.bst", (ROOT / "elements/bluefin/deps.bst").read_text())
        kargs = element("tuna/bluetooth-kargs.bst")
        self.assertIn('kargs = ["bluetooth.disable_ertm=0"]', kargs)
        self.assertIn("/usr/lib/bootc/kargs.d/31-bluetooth.toml", kargs)
        self.assertNotIn('kargs = ["bluetooth.disable_ertm=1"]', kargs)

    def test_os_release_names_no_other_project(self):
        text = (ROOT / "include/os-release.yml").read_text()
        self.assertNotIn("projectbluefin", text)
        self.assertNotIn('variant="Bluefin', text)
        self.assertIn("path: files/branding/generated/os-release", text)
        rendered = (GENERATED / "os-release").read_text()
        env = branding_env()
        self.assertIn(f'NAME="{env["SIBLING_NAME"]}"\n', rendered)
        self.assertIn(f'LOGO="{env["TUNAOS_PROJECT_ID"]}"\n', rendered)
        self.assertIn("ANSI_COLOR=", rendered)

    def test_no_hand_written_branding(self):
        result = subprocess.run(["bash", str(ROOT / "scripts/check-branding-hardcodes.sh")],
                                check=False, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipIf(os.environ.get("OHIO_OFFLINE") == "1", "fetches the pinned tunaOS commit")
    def test_generated_branding_matches_the_pinned_config(self):
        result = subprocess.run(["bash", str(ROOT / "scripts/render-branding.sh"), "--check"],
                                check=False, capture_output=True, text=True, timeout=600)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_the_pin_is_renovate_tracked(self):
        pin = (ROOT / "branding/tunaos.pin").read_text()
        self.assertRegex(pin, r"(?m)^TUNAOS_COMMIT=[0-9a-f]{40}$")
        self.assertIn("/^branding/tunaos\\\\.pin$/", (ROOT / "renovate.json").read_text())


if __name__ == "__main__":
    unittest.main()
