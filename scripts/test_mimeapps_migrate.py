"""Tests for retained /etc/xdg/mimeapps.list migration on switch (#187)."""

from __future__ import annotations

import configparser
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent

BLUEFIN_STOCK_MIMEAPPS = (
    "[Default Applications]\n"
    "application/pdf=org.gnome.Papers.desktop\n"
    "application/vnd.flatpak.ref=io.github.kolunmi.Bazaar.desktop\n"
    "application/vnd.appimage=noop.desktop\n"
    "image/avif=org.gnome.Loupe.desktop\n"
    "image/bmp=org.gnome.Loupe.desktop\n"
    "image/gif=org.gnome.Loupe.desktop\n"
    "image/heic=org.gnome.Loupe.desktop\n"
    "image/jpeg=org.gnome.Loupe.desktop\n"
    "image/jxl=org.gnome.Loupe.desktop\n"
    "image/png=org.gnome.Loupe.desktop\n"
    "image/svg+xml=org.gnome.Loupe.desktop\n"
    "image/tiff=org.gnome.Loupe.desktop\n"
    "image/webp=org.gnome.Loupe.desktop\n"
    "video/3gpp=org.gnome.Showtime.desktop\n"
    "video/mp2t=org.gnome.Showtime.desktop\n"
    "video/mp4=org.gnome.Showtime.desktop\n"
    "video/mpeg=org.gnome.Showtime.desktop\n"
    "video/ogg=org.gnome.Showtime.desktop\n"
    "video/quicktime=org.gnome.Showtime.desktop\n"
    "video/webm=org.gnome.Showtime.desktop\n"
    "video/x-flv=org.gnome.Showtime.desktop\n"
    "video/x-m4v=org.gnome.Showtime.desktop\n"
    "video/x-matroska=org.gnome.Showtime.desktop\n"
    "video/x-msvideo=org.gnome.Showtime.desktop\n"
    "video/x-ms-wmv=org.gnome.Showtime.desktop\n"
)

FIVE_BAZAAR_MIME_TYPES = (
    "application/vnd.flatpak",
    "application/x-freedesktop-appstream-component",
    "x-scheme-handler/appstream",
    "x-scheme-handler/flatpak",
    "x-scheme-handler/flatpak+https",
)
BAZAAR_DESKTOP = "io.github.kolunmi.Bazaar.desktop"
WAREHOUSE_DESKTOP = "io.github.flattool.Warehouse.desktop"


def apply_patch_0008(bluefin_text: str) -> str:
    """Apply the added lines from patches/common/0008 to Bluefin's mimeapps.list."""
    patch = (ROOT / "patches/common/0008-mimeapps-bazaar-handles-flatpak-and-appstream.patch").read_text()
    added = [
        line[1:] + "\n"
        for line in patch.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    ]
    lines = bluefin_text.splitlines(keepends=True)
    anchor = "application/vnd.flatpak.ref=io.github.kolunmi.Bazaar.desktop\n"
    idx = lines.index(anchor) + 1
    return "".join(lines[:idx] + added + lines[idx:])


class MimeappsMigrationTests(unittest.TestCase):
    """Switch-path migration for retained /etc/xdg/mimeapps.list (#187)."""

    SCRIPT = ROOT / "files/tuna/mimeapps-migrate/ohio-mimeapps-migrate"
    SERVICE = ROOT / "files/tuna/mimeapps-migrate/ohio-mimeapps-migrate.service"
    DIGESTS_FILE = ROOT / "files/tuna/mimeapps-migrate/stock-digests.json"
    ELEMENT = ROOT / "elements/tuna/mimeapps-migrate.bst"

    def run_migrate(
        self,
        canonical_file: Path,
        live_file: Path,
        state_file: Path,
        digests_file: Path | None = None,
        extra_args: list[str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        args = [
            "python3",
            str(self.SCRIPT),
            "--canonical-file",
            str(canonical_file),
            "--live-file",
            str(live_file),
            "--digests",
            str(digests_file or self.DIGESTS_FILE),
            "--state-file",
            str(state_file),
            *(extra_args or []),
        ]
        return subprocess.run(args, capture_output=True, text=True, check=False)

    def write_file(self, path: Path, content: bytes, mode: int = 0o600) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        os.chmod(path, mode)

    def test_packaging_and_systemd_wiring(self) -> None:
        common = (ROOT / "elements/bluefin/common.bst").read_text()
        self.assertIn('%{sysconfdir}/xdg/mimeapps.list"', common)
        self.assertIn('%{datadir}/ohio/xdg/mimeapps.list"', common)

        element = self.ELEMENT.read_text()
        for expected in (
            "core/sandbox-tools.bst",
            "freedesktop-sdk.bst:components/python3.bst",
            '%{datadir}/ohio/mimeapps-stock-digests.json"',
            '%{prefix}/libexec/ohio-mimeapps-migrate"',
            '%{indep-libdir}/systemd/system/ohio-mimeapps-migrate.service"',
            '%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-mimeapps-migrate.service"',
            '%{indep-libdir}/systemd/system-preset/80-ohio-mimeapps-migrate.preset"',
            "enable ohio-mimeapps-migrate.service",
        ):
            self.assertIn(expected, element)

        deps = (ROOT / "elements/bluefin/deps.bst").read_text()
        self.assertIn("  - tuna/mimeapps-migrate.bst\n", deps)

        service = self.SERVICE.read_text()
        for unit in ("systemd-user-sessions.service", "display-manager.service", "gdm.service"):
            self.assertIn(f"Before={unit}", service)
        self.assertIn("After=local-fs.target", service)
        self.assertIn("ConditionPathExists=/usr/share/ohio/xdg/mimeapps.list", service)
        self.assertIn("ExecStart=/usr/libexec/ohio-mimeapps-migrate", service)

        justfile = (ROOT / "Justfile").read_text()
        self.assertIn("scripts.test_mimeapps_migrate", justfile)

    def test_stock_digests_manifest_covers_bluefin_and_ohio_hashes(self) -> None:
        digests = json.loads(self.DIGESTS_FILE.read_text())
        self.assertIn("mimeapps.list", digests)
        entries = digests["mimeapps.list"]
        self.assertTrue(entries)
        for value in entries:
            self.assertRegex(value, r"^[0-9a-f]{64}$")

        bluefin_bytes = BLUEFIN_STOCK_MIMEAPPS.encode("utf-8")
        self.assertEqual(len(bluefin_bytes), 988)
        self.assertIn(hashlib.sha256(bluefin_bytes).hexdigest(), entries)

        ohio_bytes = apply_patch_0008(BLUEFIN_STOCK_MIMEAPPS).encode("utf-8")
        self.assertEqual(len(ohio_bytes), 1409)
        self.assertIn(hashlib.sha256(ohio_bytes).hexdigest(), entries)

        # Ohio images before the .flatpakrepo and audio/flac defaults.
        self.assertIn("b82c8ddad8ebdb5a50861528fcce5f1bfac6975f08430a867e9346f5d3de5f09", entries)

        # Earlier projectbluefin/common commits (initial import + appimage addition).
        self.assertIn("70fcf9ed3326efe27240faa1d1e9af45f9724713e10fea6dcb626b1f2812b92a", entries)
        self.assertIn("9f47ed1c5d1cb04abc633d7c151451dc8b106a1786b8128c7282c1aa6e9d53d3", entries)

    def test_migrates_earlier_stock_bluefin_mimeapps_on_switch(self) -> None:
        ohio_canonical = apply_patch_0008(BLUEFIN_STOCK_MIMEAPPS).encode("utf-8")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical = root / "usr/share/ohio/xdg/mimeapps.list"
            live = root / "etc/xdg/mimeapps.list"
            state = root / "var/lib/ohio/mimeapps-migration.json"

            self.write_file(canonical, ohio_canonical)
            self.write_file(live, BLUEFIN_STOCK_MIMEAPPS.encode("utf-8"))

            res = self.run_migrate(canonical, live, state)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stderr, "")
            self.assertEqual(live.read_bytes(), ohio_canonical)
            self.assertFalse((root / "etc/xdg/mimeapps.list.ohio-new").exists())

            parser = configparser.ConfigParser(interpolation=None, strict=True)
            parser.optionxform = str
            parser.read_string(live.read_text(encoding="utf-8"))
            defaults = parser["Default Applications"]
            for mime_type in (*FIVE_BAZAAR_MIME_TYPES, "application/vnd.flatpak.ref"):
                self.assertEqual(defaults[mime_type], BAZAAR_DESKTOP)

            self.assertEqual(state.stat().st_mode & 0o777, 0o600)
            saved = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(saved["conflicts"], {})
            self.assertEqual(
                saved["files"]["mimeapps.list"],
                hashlib.sha256(ohio_canonical).hexdigest(),
            )

            # Future tracked Ohio updates migrate cleanly even without a digest entry.
            future = ohio_canonical + b"x-scheme-handler/example=org.example.App.desktop\n"
            self.write_file(canonical, future)
            res2 = self.run_migrate(canonical, live, state)
            self.assertEqual(res2.returncode, 0, res2.stderr)
            self.assertEqual(live.read_bytes(), future)

    def test_preserves_explicit_admin_override_and_reports_conflict(self) -> None:
        ohio_canonical = apply_patch_0008(BLUEFIN_STOCK_MIMEAPPS).encode("utf-8")
        custom_admin = (
            BLUEFIN_STOCK_MIMEAPPS
            + f"application/vnd.flatpak={WAREHOUSE_DESKTOP}\n"
            + f"x-scheme-handler/flatpak={WAREHOUSE_DESKTOP}\n"
            + f"[Removed Associations]\n"
            + f"x-scheme-handler/appstream={BAZAAR_DESKTOP};\n"
        ).encode("utf-8")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical = root / "usr/share/ohio/xdg/mimeapps.list"
            live = root / "etc/xdg/mimeapps.list"
            state = root / "var/lib/ohio/mimeapps-migration.json"

            self.write_file(canonical, ohio_canonical)
            self.write_file(live, custom_admin)

            res = self.run_migrate(canonical, live, state)
            self.assertEqual(res.returncode, 0)
            self.assertEqual(live.read_bytes(), custom_admin)
            sidecar = root / "etc/xdg/mimeapps.list.ohio-new"
            self.assertEqual(sidecar.read_bytes(), ohio_canonical)
            self.assertIn("CONFLICT:", res.stderr)
            self.assertIn(f"application/vnd.flatpak={WAREHOUSE_DESKTOP}", res.stderr)
            self.assertIn(f"x-scheme-handler/flatpak={WAREHOUSE_DESKTOP}", res.stderr)
            self.assertIn("preserved removed association(s): x-scheme-handler/appstream", res.stderr)
            self.assertIn("missing Bazaar default(s): application/x-freedesktop-appstream-component", res.stderr)

            saved = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(saved["conflicts"]["mimeapps.list"]["reason"], "local_edit")

            # Adopting the canonical file clears the conflict and removes the sidecar.
            self.write_file(live, ohio_canonical)
            res2 = self.run_migrate(canonical, live, state)
            self.assertEqual(res2.returncode, 0, res2.stderr)
            self.assertFalse(sidecar.exists())
            saved2 = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(saved2["conflicts"], {})

    def test_preserves_unrelated_admin_edit_without_overwriting(self) -> None:
        ohio_canonical = apply_patch_0008(BLUEFIN_STOCK_MIMEAPPS).encode("utf-8")
        unrelated_edit = BLUEFIN_STOCK_MIMEAPPS.replace(
            "application/pdf=org.gnome.Papers.desktop",
            "application/pdf=org.kde.okular.desktop",
        ).encode("utf-8")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical = root / "usr/share/ohio/xdg/mimeapps.list"
            live = root / "etc/xdg/mimeapps.list"
            state = root / "var/lib/ohio/mimeapps-migration.json"

            self.write_file(canonical, ohio_canonical)
            self.write_file(live, unrelated_edit)

            res = self.run_migrate(canonical, live, state)
            self.assertEqual(res.returncode, 0)
            self.assertEqual(live.read_bytes(), unrelated_edit)
            self.assertEqual((root / "etc/xdg/mimeapps.list.ohio-new").read_bytes(), ohio_canonical)
            for mime_type in FIVE_BAZAAR_MIME_TYPES:
                self.assertIn(mime_type, res.stderr)

    def test_user_mimeapps_is_untouched_and_takes_precedence(self) -> None:
        ohio_canonical = apply_patch_0008(BLUEFIN_STOCK_MIMEAPPS).encode("utf-8")
        user_override = (
            "[Default Applications]\n"
            f"application/vnd.flatpak={WAREHOUSE_DESKTOP}\n"
        ).encode("utf-8")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical = root / "usr/share/ohio/xdg/mimeapps.list"
            live = root / "etc/xdg/mimeapps.list"
            state = root / "var/lib/ohio/mimeapps-migration.json"
            user_file = root / "home/alice/.config/mimeapps.list"

            self.write_file(canonical, ohio_canonical)
            self.write_file(live, BLUEFIN_STOCK_MIMEAPPS.encode("utf-8"))
            self.write_file(user_file, user_override)

            res = self.run_migrate(canonical, live, state)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(live.read_bytes(), ohio_canonical)
            self.assertEqual(user_file.read_bytes(), user_override)

    def test_idempotent_installs_missing_and_preserves_admin_deletion(self) -> None:
        ohio_canonical = apply_patch_0008(BLUEFIN_STOCK_MIMEAPPS).encode("utf-8")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical = root / "usr/share/ohio/xdg/mimeapps.list"
            live = root / "etc/xdg/mimeapps.list"
            state = root / "var/lib/ohio/mimeapps-migration.json"

            self.write_file(canonical, ohio_canonical)
            self.assertEqual(self.run_migrate(canonical, live, state).returncode, 0)
            self.assertEqual(live.read_bytes(), ohio_canonical)

            mtime_before = state.stat().st_mtime_ns
            res = self.run_migrate(canonical, live, state)
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stdout, "")
            self.assertEqual(res.stderr, "")
            self.assertEqual(state.stat().st_mtime_ns, mtime_before)

            # Deleting tracked /etc/xdg/mimeapps.list is preserved on subsequent boots.
            live.unlink()
            res2 = self.run_migrate(canonical, live, state)
            self.assertEqual(res2.returncode, 0)
            self.assertFalse(live.exists())
            res3 = self.run_migrate(canonical, live, state)
            self.assertEqual(res3.returncode, 0)
            self.assertFalse(live.exists())

    def test_dry_run_and_symlink_directory_safety(self) -> None:
        ohio_canonical = apply_patch_0008(BLUEFIN_STOCK_MIMEAPPS).encode("utf-8")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            canonical = root / "usr/share/ohio/xdg/mimeapps.list"
            live = root / "etc/xdg/mimeapps.list"
            state = root / "var/lib/ohio/mimeapps-migration.json"

            self.write_file(canonical, ohio_canonical)
            self.write_file(live, BLUEFIN_STOCK_MIMEAPPS.encode("utf-8"))

            dry = self.run_migrate(canonical, live, state, extra_args=["--dry-run"])
            self.assertEqual(dry.returncode, 0)
            self.assertEqual(live.read_bytes(), BLUEFIN_STOCK_MIMEAPPS.encode("utf-8"))
            self.assertFalse(state.exists())

            # Local symlink target is never overwritten.
            outside = root / "custom-mimeapps.list"
            outside.write_text("[Default Applications]\n", encoding="utf-8")
            live.unlink()
            live.symlink_to(outside)

            sym_res = self.run_migrate(canonical, live, state)
            self.assertEqual(sym_res.returncode, 0)
            self.assertEqual(outside.read_text(encoding="utf-8"), "[Default Applications]\n")
            self.assertIn("CONFLICT:", sym_res.stderr)
            saved = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(saved["conflicts"]["mimeapps.list"]["reason"], "local_symlink")

            # Directory at live path reports conflict cleanly.
            live.unlink()
            live.mkdir()
            dir_res = self.run_migrate(canonical, live, state)
            self.assertEqual(dir_res.returncode, 0)
            self.assertTrue(live.is_dir())
            self.assertIn("CONFLICT:", dir_res.stderr)
            saved2 = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(saved2["conflicts"]["mimeapps.list"]["reason"], "local_directory")


if __name__ == "__main__":
    unittest.main()
