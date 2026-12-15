#!/usr/bin/env python3
"""Offline tests for tuna/flatpak-remote-migrate.bst and ohio-flatpak-remote-migrate."""
from __future__ import annotations

import configparser
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/flatpak-remote-migrate/ohio-flatpak-remote-migrate"
SERVICE = ROOT / "files/tuna/flatpak-remote-migrate/ohio-flatpak-remote-migrate.service"
ELEMENT = ROOT / "elements/tuna/flatpak-remote-migrate.bst"

FAKE_FLATPAK = """#!/usr/bin/env python3
import configparser
import json
from pathlib import Path
import sys

log_path = Path({log_path!r})
config_path = Path({config_path!r})
repo_dir = Path({repo_dir!r})
fail_remotes = set({fail_remotes!r})

argv = sys.argv[1:]
calls = json.loads(log_path.read_text()) if log_path.exists() else []
calls.append(argv)
log_path.write_text(json.dumps(calls))

if len(argv) >= 3 and argv[0] == "remote-modify" and argv[1] == "--system":
    remote = argv[-1]
    if remote in fail_remotes:
        print(f"error: failed to modify {{remote}}", file=sys.stderr)
        sys.exit(1)
    cp = configparser.RawConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    with config_path.open("r", encoding="utf-8") as fh:
        cp.read_file(fh)
    section = f'remote "{{remote}}"'
    if "--no-filter" in argv:
        cp.remove_option(section, "xa.filter")
    for arg in argv:
        if arg.startswith("--filter="):
            target = arg.split("=", 1)[1]
            cp.set(section, "xa.filter", target)
            content = Path(target).read_text(encoding="utf-8")
            (repo_dir / f"{{remote}}.filter").write_text(
                f"# backup copy of {{target}}, do not edit!\\n{{content}}",
                encoding="utf-8",
            )
    with config_path.open("w", encoding="utf-8") as fh:
        cp.write(fh, space_around_delimiters=False)
sys.exit(0)
"""

FLATHUB_REPO_NO_FILTER = """[Flatpak Repo]
Title=Flathub
Url=https://dl.flathub.org/repo/
"""

FLATPARK_REPO_WITH_FILTER = """[Flatpak Repo]
Title=FlatPark
Url=https://dl.flatpark.org/
Filter={filter_path}
"""


class FlatpakRemoteMigrateTests(unittest.TestCase):
    """Tests for packaging wiring and boot-time remote filter reconciliation."""

    def write_file(self, path: Path, content: str, mode: int | None = None) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        if mode is not None:
            path.chmod(mode)
        return path

    def make_fake_flatpak(
        self,
        root: Path,
        config_path: Path,
        repo_dir: Path,
        fail_remotes: list[str] | None = None,
    ) -> tuple[Path, Path]:
        log_path = root / "flatpak-calls.json"
        bin_path = root / "fake-flatpak"
        self.write_file(
            bin_path,
            FAKE_FLATPAK.format(
                log_path=str(log_path),
                config_path=str(config_path),
                repo_dir=str(repo_dir),
                fail_remotes=fail_remotes or [],
            ),
            mode=0o755,
        )
        return bin_path, log_path

    def run_migrate(
        self,
        root: Path,
        flatpak_bin: Path,
        extra_args: list[str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        args = [
            sys.executable,
            "-B",
            str(SCRIPT),
            "--repo-config",
            str(root / "var/lib/flatpak/repo/config"),
            "--repo-dir",
            str(root / "var/lib/flatpak/repo"),
            "--etc-remotes-dir",
            str(root / "etc/flatpak/remotes.d"),
            "--system-remotes-dir",
            str(root / "usr/share/flatpak/remotes.d"),
            "--vendor-prefix",
            str(root / "usr/share"),
            "--flatpak-bin",
            str(flatpak_bin),
            *(extra_args or []),
        ]
        return subprocess.run(args, capture_output=True, text=True, check=False)

    def read_calls(self, log_path: Path) -> list[list[str]]:
        import json

        if not log_path.exists():
            return []
        return json.loads(log_path.read_text(encoding="utf-8"))

    def read_config(self, config_path: Path) -> configparser.RawConfigParser:
        cp = configparser.RawConfigParser(interpolation=None, strict=False)
        cp.optionxform = str
        cp.read(config_path, encoding="utf-8")
        return cp

    def test_element_systemd_and_justfile_wiring(self) -> None:
        self.assertTrue(SCRIPT.is_file())
        self.assertTrue(SCRIPT.stat().st_mode & stat.S_IXUSR)

        element = ELEMENT.read_text(encoding="utf-8")
        for expected in (
            "path: files/tuna/flatpak-remote-migrate",
            "freedesktop-sdk.bst:components/flatpak.bst",
            "freedesktop-sdk.bst:components/python3.bst",
            '%{prefix}/libexec/ohio-flatpak-remote-migrate"',
            '%{indep-libdir}/systemd/system/ohio-flatpak-remote-migrate.service"',
            '%{indep-libdir}/systemd/system/multi-user.target.wants/ohio-flatpak-remote-migrate.service"',
            '%{indep-libdir}/systemd/system-preset/80-ohio-flatpak-remote-migrate.preset"',
            "enable ohio-flatpak-remote-migrate.service",
        ):
            self.assertIn(expected, element)

        deps = (ROOT / "elements/bluefin/deps.bst").read_text(encoding="utf-8")
        self.assertIn("  - tuna/flatpak-remote-migrate.bst\n", deps)

        service = SERVICE.read_text(encoding="utf-8")
        for unit in (
            "flatpak-preinstall.service",
            "flatpak-appstream-refresh.service",
            "flatpak-system-helper.service",
            "systemd-user-sessions.service",
            "display-manager.service",
            "gdm.service",
        ):
            self.assertIn(f"Before={unit}", service)
        self.assertIn("After=local-fs.target", service)
        self.assertIn("ConditionPathExists=/usr/bin/flatpak", service)
        self.assertIn("ConditionPathExists=/var/lib/flatpak/repo/config", service)
        self.assertIn("ExecStart=/usr/libexec/ohio-flatpak-remote-migrate", service)

        justfile = (ROOT / "Justfile").read_text(encoding="utf-8")
        self.assertIn("scripts.test_flatpak_remote_migrate", justfile)

    def test_missing_repo_config_is_noop(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake_bin, log_path = self.make_fake_flatpak(
                root, root / "var/lib/flatpak/repo/config", root / "var/lib/flatpak/repo"
            )
            res = self.run_migrate(root, fake_bin)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(res.stdout, "")
            self.assertEqual(res.stderr, "")
            self.assertEqual(self.read_calls(log_path), [])

    def test_clears_inherited_bluefin_blocklist_and_backup_on_flathub(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            vendor_blocklist = root / "usr/share/ublue-os/flatpak-blocklist"
            flatpark_filter = self.write_file(
                root / "usr/share/flatpak/flatpark.filter",
                "deny app/com.google.Chrome/*\n",
            )
            self.write_file(
                root / "usr/share/flatpak/remotes.d/flathub.flatpakrepo",
                FLATHUB_REPO_NO_FILTER,
            )
            self.write_file(
                root / "usr/share/flatpak/remotes.d/flatpark.flatpakrepo",
                FLATPARK_REPO_WITH_FILTER.format(filter_path=str(flatpark_filter)),
            )

            repo_dir = root / "var/lib/flatpak/repo"
            config_path = self.write_file(
                repo_dir / "config",
                "[core]\nrepo_version=1\n\n"
                '[remote "flathub"]\n'
                "url=https://dl.flathub.org/repo/\n"
                "gpg-verify=true\n"
                f"xa.filter={vendor_blocklist}\n\n"
                '[remote "flatpark"]\n'
                "url=https://dl.flatpark.org/\n"
                f"xa.filter={flatpark_filter}\n",
            )
            flathub_backup = self.write_file(
                repo_dir / "flathub.filter",
                f"# backup copy of {vendor_blocklist}, do not edit!\n"
                "deny com.valvesoftware.Steam/*\n"
                "deny net.lutris.Lutris/*\n"
                "deny app.devsuite.Ptyxis/*\n",
            )
            flatpark_backup = self.write_file(
                repo_dir / "flatpark.filter",
                f"# backup copy of {flatpark_filter}, do not edit!\n"
                "deny app/com.google.Chrome/*\n",
            )

            fake_bin, log_path = self.make_fake_flatpak(root, config_path, repo_dir)
            res = self.run_migrate(root, fake_bin)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(
                self.read_calls(log_path),
                [["remote-modify", "--system", "--no-filter", "flathub"]],
            )

            cfg = self.read_config(config_path)
            self.assertFalse(cfg.has_option('remote "flathub"', "xa.filter"))
            self.assertEqual(cfg.get('remote "flathub"', "url"), "https://dl.flathub.org/repo/")
            self.assertEqual(cfg.get('remote "flatpark"', "xa.filter"), str(flatpark_filter))
            self.assertFalse(flathub_backup.exists())
            self.assertTrue(flatpark_backup.exists())

            # Second boot is an idempotent no-op with zero subprocess calls.
            log_path.unlink()
            res2 = self.run_migrate(root, fake_bin)
            self.assertEqual(res2.returncode, 0, res2.stderr)
            self.assertEqual(res2.stdout, "")
            self.assertEqual(res2.stderr, "")
            self.assertEqual(self.read_calls(log_path), [])

    def test_updates_missing_vendor_filter_when_repo_declares_available_filter(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old_vendor = root / "usr/share/ublue-os/old-flatpark.filter"
            new_filter = self.write_file(
                root / "usr/share/flatpak/flatpark.filter",
                "deny app/com.google.Chrome/*\n",
            )
            self.write_file(
                root / "usr/share/flatpak/remotes.d/flatpark.flatpakrepo",
                FLATPARK_REPO_WITH_FILTER.format(filter_path=str(new_filter)),
            )
            repo_dir = root / "var/lib/flatpak/repo"
            config_path = self.write_file(
                repo_dir / "config",
                '[remote "flatpark"]\n'
                "url=https://dl.flatpark.org/\n"
                f"xa.filter={old_vendor}\n",
            )

            fake_bin, log_path = self.make_fake_flatpak(root, config_path, repo_dir)
            res = self.run_migrate(root, fake_bin)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(
                self.read_calls(log_path),
                [["remote-modify", "--system", f"--filter={new_filter}", "flatpark"]],
            )
            cfg = self.read_config(config_path)
            self.assertEqual(cfg.get('remote "flatpark"', "xa.filter"), str(new_filter))
            self.assertTrue((repo_dir / "flatpark.filter").is_file())

    def test_preserves_deliberate_custom_administrator_filters(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.write_file(
                root / "usr/share/flatpak/remotes.d/flathub.flatpakrepo",
                FLATHUB_REPO_NO_FILTER,
            )
            etc_existing = self.write_file(
                root / "etc/flatpak/flathub-custom.filter",
                "deny app/org.example.Blocked/*\n",
            )
            etc_missing = root / "etc/flatpak/temporarily-unmounted.filter"
            local_missing = root / "usr/local/share/flatpak/admin.filter"
            traversal = root / "usr/share/../etc/flatpak/traversal.filter"

            repo_dir = root / "var/lib/flatpak/repo"
            config_path = self.write_file(
                repo_dir / "config",
                '[remote "flathub"]\n'
                f"xa.filter={etc_existing}\n\n"
                '[remote "custom-missing-etc"]\n'
                f"xa.filter={etc_missing}\n\n"
                '[remote "custom-local"]\n'
                f"xa.filter={local_missing}\n\n"
                '[remote "custom-traversal"]\n'
                f"xa.filter={traversal}\n",
            )
            self.write_file(
                root / "usr/share/flatpak/remotes.d/custom-traversal.flatpakrepo",
                FLATHUB_REPO_NO_FILTER,
            )

            fake_bin, log_path = self.make_fake_flatpak(root, config_path, repo_dir)
            res = self.run_migrate(root, fake_bin)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(self.read_calls(log_path), [])

            cfg = self.read_config(config_path)
            self.assertEqual(cfg.get('remote "flathub"', "xa.filter"), str(etc_existing))
            self.assertEqual(cfg.get('remote "custom-missing-etc"', "xa.filter"), str(etc_missing))
            self.assertEqual(cfg.get('remote "custom-local"', "xa.filter"), str(local_missing))
            self.assertEqual(cfg.get('remote "custom-traversal"', "xa.filter"), str(traversal))

    def test_etc_remotes_d_overrides_system_remotes_d(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old_vendor = root / "usr/share/ublue-os/flatpak-blocklist"
            admin_filter = self.write_file(
                root / "etc/flatpak/admin-flathub.filter",
                "deny app/com.example.App/*\n",
            )
            self.write_file(
                root / "usr/share/flatpak/remotes.d/flathub.flatpakrepo",
                FLATHUB_REPO_NO_FILTER,
            )
            self.write_file(
                root / "etc/flatpak/remotes.d/flathub.flatpakrepo",
                FLATPARK_REPO_WITH_FILTER.format(filter_path=str(admin_filter)),
            )

            repo_dir = root / "var/lib/flatpak/repo"
            config_path = self.write_file(
                repo_dir / "config",
                '[remote "flathub"]\n'
                f"xa.filter={old_vendor}\n",
            )
            fake_bin, log_path = self.make_fake_flatpak(root, config_path, repo_dir)
            res = self.run_migrate(root, fake_bin)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(
                self.read_calls(log_path),
                [["remote-modify", "--system", f"--filter={admin_filter}", "flathub"]],
            )

    def test_cleans_orphaned_vendor_backup_without_xa_filter(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old_vendor = root / "usr/share/ublue-os/flatpak-blocklist"
            repo_dir = root / "var/lib/flatpak/repo"
            config_path = self.write_file(
                repo_dir / "config",
                '[remote "flathub"]\nurl=https://dl.flathub.org/repo/\n',
            )
            orphan = self.write_file(
                repo_dir / "flathub.filter",
                f"# backup copy of {old_vendor}, do not edit!\ndeny app.devsuite.Ptyxis/*\n",
            )
            non_backup = self.write_file(
                repo_dir / "other.filter",
                "deny com.example.Custom/*\n",
            )
            self.write_file(
                repo_dir / "config",
                '[remote "flathub"]\nurl=https://dl.flathub.org/repo/\n\n'
                '[remote "other"]\nurl=https://example.com/\n',
            )

            fake_bin, log_path = self.make_fake_flatpak(root, config_path, repo_dir)
            res = self.run_migrate(root, fake_bin)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(self.read_calls(log_path), [])
            self.assertFalse(orphan.exists())
            self.assertTrue(non_backup.exists())

    def test_reports_flatpak_cli_failure_and_undeclared_remote_safely(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.write_file(
                root / "usr/share/flatpak/remotes.d/flathub.flatpakrepo",
                FLATHUB_REPO_NO_FILTER,
            )
            repo_dir = root / "var/lib/flatpak/repo"
            config_path = self.write_file(
                repo_dir / "config",
                '[remote "flathub"]\n'
                f"xa.filter={root / 'usr/share/ublue-os/flatpak-blocklist'}\n\n"
                '[remote "thirdparty"]\n'
                f"xa.filter={root / 'usr/share/thirdparty/missing.filter'}\n",
            )
            fake_bin, _ = self.make_fake_flatpak(
                root, config_path, repo_dir, fail_remotes=["flathub"]
            )
            res = self.run_migrate(root, fake_bin)
            self.assertEqual(res.returncode, 1)
            self.assertIn("failed to modify flathub", res.stderr)
            self.assertIn("no .flatpakrepo declaration", res.stderr)


if __name__ == "__main__":
    unittest.main()
