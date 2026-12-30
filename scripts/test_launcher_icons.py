#!/usr/bin/env python3
"""Tests for the Tuna launcher icon check (scripts/check_launcher_icons.py)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/check_launcher_icons.py"


class LauncherIconTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, relative, text=""):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def launcher(self, name, *lines):
        self.write(
            f"usr/share/applications/{name}.desktop",
            "\n".join(["[Desktop Entry]", "Type=Application", *lines, ""]),
        )

    def theme_icon(self, name, size="scalable", suffix="svg"):
        self.write(f"usr/share/icons/hicolor/{size}/apps/{name}.{suffix}")

    def check(self):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root)],
            capture_output=True,
            text=True,
        )

    def assertFails(self, message):
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(message, result.stderr)

    def assertPasses(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_full_colour_icons_pass(self):
        self.launcher("org.tuna.Extensions", "Icon=org.tuna.Extensions")
        self.theme_icon("org.tuna.Extensions")
        self.launcher("org.tunaos.Thing", "Icon=org.tunaos.Thing")
        self.theme_icon("org.tunaos.Thing", size="128x128", suffix="png")
        self.assertPasses()

    def test_visible_symbolic_icon_fails(self):
        self.launcher("org.tuna.Extensions", "Icon=application-x-addon-symbolic")
        self.assertFails("org.tuna.Extensions.desktop: symbolic icon")

    def test_missing_icon_fails(self):
        self.launcher("org.tunaos.Thing")
        self.assertFails("org.tunaos.Thing.desktop: no Icon")

    def test_app_id_icon_absent_from_hicolor_fails(self):
        self.launcher("org.tuna.Extensions", "Icon=org.tuna.Extensions")
        self.write("usr/share/icons/Adwaita/scalable/apps/org.tuna.Extensions.svg")
        self.assertFails("org.tuna.Extensions.desktop: icon org.tuna.Extensions is not in hicolor")

    def test_no_display_launcher_is_skipped(self):
        self.launcher("org.tuna.Shell", "Icon=org.tuna.Shell")
        self.theme_icon("org.tuna.Shell")
        self.launcher("org.tuna.Hidden", "NoDisplay=true", "Icon=x-symbolic")
        self.assertPasses()

    def test_other_projects_launchers_are_skipped(self):
        self.launcher("org.tuna.Shell", "Icon=computer")
        self.launcher("org.gnome.Thing", "Icon=thing-symbolic")
        self.assertPasses()

    def test_ohios_own_launchers_need_a_hicolor_icon(self):
        self.launcher("org.tuna.Shell", "Icon=computer")
        for prefix in ("org.projectbluefin.dakota", "io.projectbluefin.dakota"):
            self.launcher(f"{prefix}.Thing", "Icon=network-vpn")
            self.assertFails(f"{prefix}.Thing.desktop: icon network-vpn is not in hicolor")
            self.theme_icon("network-vpn")
            self.assertPasses()
            (self.root / "usr/share/icons/hicolor/scalable/apps/network-vpn.svg").unlink()
            (self.root / f"usr/share/applications/{prefix}.Thing.desktop").unlink()

    def test_tailscale_setup_installs_its_icon(self):
        name = "org.projectbluefin.dakota.TailscaleSetup"
        entry = (ROOT / f"files/tailscale/{name}.desktop").read_text()
        self.assertIn(f"\nIcon={name}\n", entry)
        self.assertTrue((ROOT / f"files/tailscale/{name}.svg").is_file())
        element = (ROOT / "elements/bluefin/tailscale-setup.bst").read_text()
        self.assertIn(f"icons/hicolor/scalable/apps/{name}.svg", element)

    def test_only_the_desktop_entry_group_counts(self):
        self.launcher("org.tuna.Shell", "Icon=computer", "[Desktop Action a]", "Icon=a-symbolic")
        self.assertPasses()

    def test_no_tuna_launchers_fails(self):
        self.launcher("org.gnome.Thing", "Icon=thing")
        self.launcher("org.tuna.Hidden", "NoDisplay=true")
        self.assertFails("no visible Tuna launchers")

    def test_desktop_audit_runs_the_check_on_the_built_image(self):
        recipe = (ROOT / "Justfile").read_text().split("\ndesktop-audit:\n", 1)[1]
        recipe = recipe.split("\n# ──", 1)[0]
        self.assertIn("scripts/check_launcher_icons.py", recipe)

    def test_tuna_desktop_installs_the_extensions_icon(self):
        element = (ROOT / "elements/tuna/tuna-desktop.bst").read_text()
        icon = "share/icons/hicolor/scalable/apps/org.tuna.Extensions.svg"
        self.assertIn(f"install -Dm0644 {icon}", element)


if __name__ == "__main__":
    unittest.main()
