"""Regression tests for Ohio's retained GDM custom.conf reconciliation.

The boot helper ensures a switch from another GNOME deployment cannot leave
/etc/gdm/custom.conf selecting a session that is not installed on Ohio.
"""

from __future__ import annotations

import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/gdm-custom-migrate/ohio-gdm-custom-migrate"
SERVICE = ROOT / "files/tuna/gdm-custom-migrate/ohio-gdm-custom-migrate.service"
ELEMENT = ROOT / "elements/tuna/greeter.bst"
CANONICAL = ROOT / "files/tuna/custom.conf"


class GdmCustomMigrateTests(unittest.TestCase):
    def make_root(
        self,
        custom: str | None = None,
        sessions: tuple[str, ...] = ("tuna", "gnome-greeter"),
    ) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "usr/share/gdm/greeter/wayland-sessions").mkdir(parents=True)
        for session in sessions:
            if session == "gnome-greeter":
                directory = "usr/share/gdm/greeter/wayland-sessions"
            elif session.startswith("custom"):
                directory = "usr/share/xsessions"
            else:
                directory = "usr/share/wayland-sessions"
            (root / directory).mkdir(parents=True, exist_ok=True)
            (root / directory / f"{session}.desktop").write_text("[Desktop Entry]\n")
        (root / "usr/share/ohio/gdm").mkdir(parents=True)
        (root / "usr/share/ohio/gdm/custom.conf").write_text(CANONICAL.read_text())
        if custom is not None:
            (root / "etc/gdm").mkdir(parents=True)
            (root / "etc/gdm/custom.conf").write_text(custom)
        return root

    def run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        # The script has no --root option (a CLI-controlled root is an
        # uncontrolled path); drive reconcile() with the scratch root instead.
        argv = list(args)
        flags = {"dry_run": "--dry-run" in argv, "check": "--check" in argv}
        root = argv[argv.index("--root") + 1]
        code = (
            "import sys, importlib.machinery as m, importlib.util as u\n"
            "from pathlib import Path\n"
            "l = m.SourceFileLoader('migrate', sys.argv[1])\n"
            "s = u.spec_from_loader('migrate', l)\n"
            "mod = u.module_from_spec(s); l.exec_module(mod)\n"
            f"sys.exit(mod.reconcile(Path(sys.argv[2]), **{flags!r}))\n"
        )
        return subprocess.run(
            [sys.executable, "-c", code, str(SCRIPT), root],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )

    def custom_text(self, root: Path) -> str:
        # newline="" keeps CRLF line endings intact; read_text() would
        # universal-newline translate them back to LF.
        with (root / "etc/gdm/custom.conf").open(
            encoding="utf-8", newline=""
        ) as handle:
            return handle.read()

    def test_retained_autologin_without_fallback_gets_tuna(self) -> None:
        # The field failure: an old custom.conf is retained and GDM falls
        # through its built-in "gnome" default to the first session on disk.
        root = self.make_root(
            "# kept from the previous deployment\n"
            "[daemon]\n"
            "AutomaticLoginEnable=True\n"
            "AutomaticLogin=user\n"
            "[security]\n"
            "DisallowTCP=true\n"
        )
        result = self.run_cli("--root", str(root))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = self.custom_text(root)
        self.assertIn("FallbackSession=tuna\n", text)
        # Other local settings survive; the key is in [daemon], not appended
        # as a duplicate section at the end.
        self.assertIn("AutomaticLoginEnable=True\n", text)
        self.assertIn("AutomaticLogin=user\n", text)
        self.assertIn("DisallowTCP=true\n", text)
        self.assertEqual(text.count("[daemon]"), 1)
        self.assertLess(text.index("FallbackSession=tuna"), text.index("[security]"))

    def test_retained_removed_gnome_session_fallback_is_migrated(self) -> None:
        root = self.make_root("[daemon]\nFallbackSession=gnome # old desktop\n")
        result = self.run_cli("--root", str(root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.custom_text(root),
            "[daemon]\nFallbackSession=tuna # old desktop\n",
        )

    def test_local_still_installed_fallback_is_preserved(self) -> None:
        root = self.make_root(
            "[daemon]\nFallbackSession=custom-x11\n",
            sessions=("tuna", "custom-x11"),
        )
        result = self.run_cli("--root", str(root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("preserving", result.stdout)
        self.assertEqual(
            self.custom_text(root),
            "[daemon]\nFallbackSession=custom-x11\n",
        )

    def test_missing_file_is_seeded_from_image_copy(self) -> None:
        root = self.make_root(None)
        result = self.run_cli("--root", str(root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.custom_text(root), CANONICAL.read_text())
        mode = stat.S_IMODE((root / "etc/gdm/custom.conf").stat().st_mode)
        self.assertEqual(mode, 0o644)

    def test_already_migrated_is_idempotent(self) -> None:
        root = self.make_root("[daemon]\nFallbackSession=tuna\nAutomaticLogin=user\n")
        before = self.custom_text(root)
        first = self.run_cli("--root", str(root))
        second = self.run_cli("--root", str(root))
        self.assertEqual((first.returncode, second.returncode), (0, 0))
        self.assertIn("already selects", second.stdout)
        self.assertEqual(self.custom_text(root), before)

    def test_comments_and_crlf_are_preserved(self) -> None:
        root = self.make_root(
            "[daemon]\r\nAutomaticLoginEnable=True\r\n# keep this\r\n"
        )
        result = self.run_cli("--root", str(root))
        self.assertEqual(result.returncode, 0, result.stderr)
        text = self.custom_text(root)
        self.assertIn("FallbackSession=tuna\r\n", text)
        self.assertIn("# keep this\r\n", text)
        self.assertNotIn("\n", text.replace("\r\n", ""))

    def test_check_reports_needed_change_without_writing(self) -> None:
        root = self.make_root("[daemon]\nFallbackSession=gnome\n")
        before = self.custom_text(root)
        result = self.run_cli("--check", "--root", str(root))
        self.assertEqual(result.returncode, 1)
        self.assertIn("would update", result.stdout)
        self.assertEqual(self.custom_text(root), before)

    def test_symlink_is_not_replaced(self) -> None:
        root = self.make_root(None)
        elsewhere = root / "elsewhere.conf"
        elsewhere.write_text("[daemon]\n")
        link = root / "etc/gdm/custom.conf"
        link.parent.mkdir(parents=True)
        link.symlink_to(elsewhere)
        result = self.run_cli("--root", str(root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(link.is_symlink())
        self.assertEqual(elsewhere.read_text(), "[daemon]\n")

    def test_image_missing_tuna_is_noop(self) -> None:
        root = self.make_root(
            "[daemon]\nFallbackSession=gnome\n",
            sessions=("gnome-greeter",),
        )
        before = self.custom_text(root)
        result = self.run_cli("--root", str(root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not installed", result.stdout)
        self.assertEqual(self.custom_text(root), before)

    def test_greeter_sessions_are_not_valid_fallbacks(self) -> None:
        # GDM's greeter directory holds gnome-greeter (Exec=gnome-session
        # --session gnome-login), which must never become a user's fallback.
        root = self.make_root(None)
        result = self.run_cli(
            "--root",
            str(root),
            "--dry-run",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        source = SCRIPT.read_text()
        self.assertNotIn('"usr/share/gdm/greeter/wayland-sessions"', source)

    def test_script_is_valid_python(self) -> None:
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", str(SCRIPT)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


class GdmCustomMigrationPackagingTests(unittest.TestCase):
    def test_element_ships_migration_and_canonical_copy(self) -> None:
        element = ELEMENT.read_text()
        self.assertIn("files/tuna/gdm-custom-migrate", element)
        self.assertIn("%{datadir}/ohio/gdm/custom.conf", element)
        self.assertIn("%{prefix}/libexec/ohio-gdm-custom-migrate", element)
        self.assertIn("multi-user.target.wants", element)

    def test_service_runs_before_gdm_reads_config(self) -> None:
        unit = SERVICE.read_text()
        self.assertIn("Before=gdm.service", unit)
        self.assertIn("Before=display-manager.service", unit)
        self.assertIn("Before=systemd-user-sessions.service", unit)
        self.assertIn("ExecStart=/usr/libexec/ohio-gdm-custom-migrate", unit)
        self.assertIn("ConditionPathExists=/usr/share/ohio/gdm/custom.conf", unit)

    def test_canonical_copy_is_the_image_default(self) -> None:
        self.assertEqual(
            CANONICAL.read_text(),
            "# Ohio: Tuna Desktop is the only session. GDM 51 starts the FallbackSession\n"
            "# for accounts that have not chosen one (tunaOS experiences/tuna README).\n"
            "[daemon]\n"
            "FallbackSession=tuna\n",
        )


if __name__ == "__main__":
    unittest.main()
