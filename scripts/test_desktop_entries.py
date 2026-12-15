#!/usr/bin/env python3
"""Tests for scripts/check_desktop_entries.py and Ohio's cups.desktop fix."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from scripts import check_desktop_entries as checker

ROOT = Path(__file__).resolve().parents[1]


def _make_exec(root: Path, rel_path: str) -> Path:
    target = root / rel_path.lstrip("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("#!/bin/sh\nexit 0\n")
    target.chmod(0o755)
    return target


def _make_desktop(root: Path, rel_path: str, body: str) -> Path:
    target = root / rel_path.lstrip("/")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body)
    return target


class CheckDesktopEntriesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_cups_htmlview_fails_and_xdg_open_passes(self) -> None:
        _make_exec(self.root, "usr/bin/xdg-open")
        cups = _make_desktop(
            self.root,
            "usr/share/applications/cups.desktop",
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Manage Printing\n"
            "Exec=htmlview http://localhost:631/\n",
        )
        self.assertEqual(checker.main(["--root", str(self.root)]), 1)
        checked, errors = checker.check_root(self.root)
        self.assertEqual(checked, 1)
        self.assertEqual(len(errors), 1)
        self.assertIn("cups.desktop", errors[0])
        self.assertIn("htmlview", errors[0])

        cups.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Manage Printing\n"
            "Exec=xdg-open http://localhost:631/\n"
        )
        self.assertEqual(checker.main(["--root", str(self.root)]), 0)

    def test_try_exec_guards_absent_command_only_when_unresolved(self) -> None:
        _make_exec(self.root, "usr/bin/present")
        _make_desktop(
            self.root,
            "usr/share/applications/guarded.desktop",
            "[Desktop Entry]\n"
            "Type=Application\n"
            "TryExec=absent-guard\n"
            "Exec=absent-runner\n",
        )
        _make_desktop(
            self.root,
            "usr/share/applications/broken-guarded.desktop",
            "[Desktop Entry]\n"
            "Type=Application\n"
            "TryExec=/usr/bin/present\n"
            "Exec=absent-runner\n",
        )
        checked, errors = checker.check_root(self.root)
        self.assertEqual(checked, 2)
        self.assertEqual(len(errors), 1)
        self.assertIn("broken-guarded.desktop", errors[0])

    def test_hidden_link_and_dbus_activatable_handling(self) -> None:
        _make_desktop(
            self.root,
            "usr/share/applications/hidden.desktop",
            "[Desktop Entry]\nType=Application\nHidden=true\nExec=missing\n",
        )
        _make_desktop(
            self.root,
            "usr/share/applications/link.desktop",
            "[Desktop Entry]\nType=Link\nURL=https://example.com\n",
        )
        _make_desktop(
            self.root,
            "usr/share/applications/dbus-only.desktop",
            "[Desktop Entry]\nType=Application\nDBusActivatable=true\n",
        )
        _make_desktop(
            self.root,
            "usr/share/applications/dbus-bad-exec.desktop",
            "[Desktop Entry]\nType=Application\nDBusActivatable=true\nExec=missing\n",
        )
        checked, errors = checker.check_root(self.root)
        self.assertEqual(checked, 4)
        self.assertEqual(len(errors), 1)
        self.assertIn("dbus-bad-exec.desktop", errors[0])

    def test_nodisplay_entry_without_exec_passes(self) -> None:
        # QEMU's upstream ui/qemu.desktop: an icon and app id, nothing to run.
        _make_desktop(
            self.root,
            "usr/share/applications/qemu.desktop",
            "[Desktop Entry]\nVersion=1.0\nName=QEMU\nIcon=qemu\nType=Application\n"
            "Terminal=false\nNoDisplay=true\n",
        )
        _make_desktop(
            self.root,
            "usr/share/applications/nodisplay-bad-exec.desktop",
            "[Desktop Entry]\nType=Application\nNoDisplay=true\nExec=missing\n",
        )
        _make_desktop(
            self.root,
            "usr/share/applications/shown-no-exec.desktop",
            "[Desktop Entry]\nType=Application\nName=Shown\n",
        )
        checked, errors = checker.check_root(self.root)
        self.assertEqual(checked, 3)
        self.assertEqual(len(errors), 2)
        self.assertTrue(any("nodisplay-bad-exec.desktop" in e for e in errors))
        self.assertTrue(any("shown-no-exec.desktop" in e for e in errors))

    def test_desktop_actions_and_env_wrapper_are_checked(self) -> None:
        _make_exec(self.root, "usr/bin/env")
        _make_exec(self.root, "usr/bin/xdg-open")
        _make_desktop(
            self.root,
            "usr/share/applications/actions.desktop",
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Exec=env FOO=1 xdg-open\n"
            "Actions=Broken;\n\n"
            "[Desktop Action Broken]\n"
            "Name=Broken\n"
            "Exec=env -u BAR missing-tool %U\n",
        )
        checked, errors = checker.check_root(self.root)
        self.assertEqual(checked, 1)
        self.assertEqual(len(errors), 1)
        self.assertIn("Desktop Action Broken", errors[0])
        self.assertIn("missing-tool", errors[0])

    def test_symlink_resolution_is_confined_to_root(self) -> None:
        bin_dir = self.root / "usr/bin"
        bin_dir.mkdir(parents=True)
        # /usr/bin/sh exists on the host, but NOT inside self.root yet.
        os.symlink("/usr/bin/sh", bin_dir / "host-leak")
        os.symlink("loop", bin_dir / "loop")
        _make_desktop(
            self.root,
            "usr/share/applications/leak.desktop",
            "[Desktop Entry]\nType=Application\nExec=/usr/bin/host-leak\n",
        )
        _make_desktop(
            self.root,
            "usr/share/applications/loop.desktop",
            "[Desktop Entry]\nType=Application\nExec=loop\n",
        )
        checked, errors = checker.check_root(self.root)
        self.assertEqual(checked, 2)
        self.assertEqual(len(errors), 2)

        _make_exec(self.root, "usr/bin/sh")
        self.assertEqual(checker.check_desktop_file(self.root, self.root / "usr/share/applications/leak.desktop"), [])

    def test_non_executable_target_fails(self) -> None:
        target = _make_exec(self.root, "usr/bin/not-exec")
        target.chmod(0o644)
        _make_desktop(
            self.root,
            "usr/share/applications/nonexec.desktop",
            "[Desktop Entry]\nType=Application\nExec=/usr/bin/not-exec\n",
        )
        _, errors = checker.check_root(self.root)
        self.assertEqual(len(errors), 1)

    def test_homebrew_preinstall_wrappers_require_matching_brewfile(self) -> None:
        _make_desktop(
            self.root,
            "usr/share/applications/io.projectbluefin.chairlift.desktop",
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Exec=/home/linuxbrew/.linuxbrew/bin/chairlift-wrapper\n",
        )
        _make_desktop(
            self.root,
            "usr/share/applications/unknown-brew.desktop",
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Exec=/home/linuxbrew/.linuxbrew/bin/other-wrapper\n",
        )
        _, errors = checker.check_root(self.root)
        self.assertEqual(len(errors), 2)

        brewfile = self.root / "usr/share/ublue-os/homebrew/preinstall.d/chairlift.Brewfile"
        brewfile.parent.mkdir(parents=True, exist_ok=True)
        brewfile.write_text('cask "projectbluefin/tap/chairlift"\n')
        _, errors = checker.check_root(self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn("unknown-brew.desktop", errors[0])

    def test_repository_wires_cups_fix_and_image_checks(self) -> None:
        stack = (ROOT / "elements/oci/layers/bluefin-stack.bst").read_text()
        self.assertIn("/usr/share/applications/cups.desktop", stack)
        self.assertIn("Exec=xdg-open ", stack)

        for base in ("elements/oci/bluefin-base.bst", "elements/oci/bluefin-nvidia-base.bst"):
            text = (ROOT / base).read_text()
            self.assertIn("oci/desktop-entry-check-tool.bst", text)
            self.assertIn("check_desktop_entries.py --root /layer", text)

        justfile = (ROOT / "Justfile").read_text()
        self.assertIn("desktop-audit:", justfile)
        self.assertIn("just desktop-audit", justfile)
        self.assertIn("scripts.test_desktop_entries", justfile)

        proof = (ROOT / "scripts/system-proof.sh").read_text()
        self.assertIn("check_desktop_entries.py", proof)
        self.assertIn("cups.desktop", proof)


if __name__ == "__main__":
    unittest.main()
