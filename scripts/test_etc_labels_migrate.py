#!/usr/bin/env python3
"""Offline tests for ohio-etc-labels-migrate (ohio#583).

security.selinux cannot be set unprivileged, so the tool runs here against a
user.* attribute standing in for it.
"""
from __future__ import annotations

from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/etc-labels-migrate/ohio-etc-labels-migrate"
loader = SourceFileLoader("etc_labels", str(SCRIPT))
tool = module_from_spec(spec_from_loader("etc_labels", loader))
sys.modules["etc_labels"] = tool
loader.exec_module(tool)
tool.LABEL = "user.test_label"


def _writable(change):
    """root may relabel a read-only file; an unprivileged test must chmod first."""
    def wrapper(path, *args):
        mode = path.lstat().st_mode & 0o7777
        path.chmod(mode | 0o200)
        try:
            change(path, *args)
        finally:
            path.chmod(mode)
    return wrapper


tool.set_label = _writable(tool.set_label)
tool.remove_label = _writable(tool.remove_label)


def write(base: Path, rel: str, text: str, mode: int = 0o644) -> Path:
    path = base / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(mode)
    return path


def snapshot(etc: Path) -> dict:
    return {
        rel: (tool.describe(path), tool.LABEL in os.listxattr(path, follow_symlinks=False))
        for rel, path in tool.walk(etc)
    }


class EtcLabelsMigrateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.root = base / "root"
        self.etc = self.root / "etc"
        self.old = base / "old"
        self.new = base / "new"
        self.backups = base / "backups"

        write(self.old, "keys", "v1")
        write(self.new, "keys", "v2")
        write(self.etc, "keys", "v1")                      # stale
        write(self.old, "edited", "v1")
        write(self.new, "edited", "v2")
        write(self.etc, "edited", "mine")                  # user edit
        write(self.old, "pam.d/gdm-pin", "pin")
        write(self.etc, "pam.d/gdm-pin", "pin")            # dropped by the image
        write(self.old, "gone/only", "x")
        write(self.etc, "gone/only", "x")                  # dropped directory
        write(self.new, "cert", "c")
        write(self.etc, "cert", "c", 0o444)                # carried-over mode
        write(self.new, "secret", "s", 0o644)
        write(self.etc, "secret", "s", 0o600)              # tightened by the user
        write(self.old, "passwd", "root")
        write(self.new, "passwd", "root\nnew")
        write(self.etc, "passwd", "root")                  # protected
        write(self.etc, "added", "local")                  # user file
        for base_dir, target in ((self.old, "a.service"), (self.etc, "a.service")):
            (base_dir / "wants").mkdir(parents=True)
            (base_dir / "wants/a").symlink_to(target)      # enablement the image dropped
        (self.new / "pam.d").mkdir(parents=True)
        (self.new / "wants").mkdir()
        for _, path in tool.walk(self.etc):
            if not path.is_symlink():
                tool.set_label(path, b"system_u:object_r:etc_t:s0")

    def run_tool(self, command: str) -> int:
        return tool.main([command, "--root", str(self.root), "--backup-dir", str(self.backups),
                          "--booted-etc", str(self.new), "--older-etc", str(self.old)])

    def test_apply_repairs_only_unedited_files(self):
        self.assertEqual(self.run_tool("boot"), 0)
        self.assertEqual((self.etc / "keys").read_text(), "v2")
        self.assertEqual((self.etc / "edited").read_text(), "mine")
        self.assertFalse((self.etc / "pam.d/gdm-pin").exists())
        self.assertTrue((self.etc / "pam.d").is_dir())
        self.assertFalse((self.etc / "gone").exists())
        self.assertFalse((self.etc / "wants/a").is_symlink())
        self.assertEqual((self.etc / "cert").stat().st_mode & 0o777, 0o644)
        self.assertEqual((self.etc / "secret").stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.etc / "passwd").read_text(), "root")
        self.assertEqual((self.etc / "added").read_text(), "local")
        self.assertEqual(tool.find_labels(self.etc), {})

    def test_check_writes_nothing(self):
        before = snapshot(self.etc)
        self.assertEqual(self.run_tool("check"), 1)
        self.assertEqual(snapshot(self.etc), before)
        self.assertFalse(self.backups.exists())

    def test_rollback_restores_and_holds(self):
        before = snapshot(self.etc)
        self.run_tool("boot")
        self.assertEqual(self.run_tool("rollback"), 0)
        self.assertEqual(snapshot(self.etc), before)
        self.run_tool("boot")
        self.assertEqual(snapshot(self.etc), before)
        self.run_tool("apply")
        self.assertEqual((self.etc / "keys").read_text(), "v2")

    def test_labels_go_even_without_older_images(self):
        result = tool.apply(self.etc, None, [], self.backups)
        self.assertEqual(result["repaired"], [])
        self.assertEqual(tool.find_labels(self.etc), {})
        self.assertEqual((self.etc / "keys").read_text(), "v1")

    def test_image_symlinks_are_not_followed_to_the_host(self):
        (self.new / "linked").symlink_to(self.etc / "host")
        write(self.etc, "host/file", "local")
        self.assertIsNone(tool.in_image(self.new, "linked/file"))

    def test_active_selinux_is_left_alone(self):
        write(self.root, "sys/fs/selinux/enforce", "0")
        before = snapshot(self.etc)
        self.assertEqual(self.run_tool("boot"), 0)
        self.assertEqual(snapshot(self.etc), before)

    def test_booted_digest_reads_both_cmdline_forms(self):
        digest = "c7" * 64
        self.assertEqual(tool.booted_digest(f"quiet composefs.digest=v1-sha512-12:{digest} x"), digest)
        self.assertEqual(tool.booted_digest(f"composefs={digest}"), digest)
        self.assertIsNone(tool.booted_digest("quiet ostree=/ostree/boot.0"))


if __name__ == "__main__":
    unittest.main()
