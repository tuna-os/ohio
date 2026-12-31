"""A machine left with systemd's stock nsswitch.conf gets Ohio's back (#594)."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "files/tuna/nsswitch-migrate/ohio-nsswitch-migrate"

loader = importlib.machinery.SourceFileLoader("ohio_nsswitch_migrate", str(SCRIPT))
migrate = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
sys.modules[loader.name] = migrate
loader.exec_module(migrate)

# systemd's factory/etc/nsswitch.conf, the same bytes from v255 to v261.5.
STOCK = (ROOT / "scripts/testdata/nsswitch/systemd-factory.conf").read_text()


def ohio_nsswitch() -> str:
    """What bluefin/nsswitch-sss.bst makes of the stock file."""
    element = (ROOT / "elements/bluefin/nsswitch-sss.bst").read_text()
    block = re.search(r"(?m)^  install-commands:\n  - \|\n((?:^    .*\n|^ *\n)+)", element)[1]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        factory = root / "usr/share/factory/etc/nsswitch.conf"
        factory.parent.mkdir(parents=True)
        factory.write_text(STOCK)
        commands = (
            block.replace("%{install-root}%{datadir}", f"{tmp}/image/usr/share")
            .replace("%{datadir}", f"{tmp}/usr/share")
            .replace("%{install-root}", f"{tmp}/image")
            .replace("%{sysconfdir}", "/etc")
        )
        subprocess.run(["bash", "-eu", "-c", commands], env={"PATH": os.environ["PATH"]}, check=True)
        installed = (root / "image/etc/nsswitch.conf").read_text()
        # The migration reads its own copy, which must not differ.
        assert (root / "image" / migrate.IMAGE_REL).read_text() == installed
        return installed


OHIO = ohio_nsswitch()


class NsswitchMigrate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.target = self.root / "etc/nsswitch.conf"
        self.write(migrate.IMAGE_REL, OHIO)
        self.write("etc/nsswitch.conf", STOCK)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def run_tool(self, command):
        return migrate.main([command, "--root", str(self.root)])

    def backups(self):
        base = self.root / migrate.BACKUP_REL
        return sorted(p.name for p in base.iterdir()) if base.is_dir() else []

    def test_replaces_the_stock_file_after_a_backup(self):
        self.target.chmod(0o644)
        self.assertEqual(self.run_tool("check"), 1)
        self.assertEqual(self.target.read_text(), STOCK)
        self.assertEqual(self.run_tool("boot"), 0)
        self.assertEqual(self.target.read_text(), OHIO)
        self.assertEqual(self.target.stat().st_mode & 0o777, 0o644)
        latest = self.root / migrate.BACKUP_REL / "latest"
        self.assertEqual((latest / "nsswitch.conf").read_text(), STOCK)
        self.assertEqual(self.run_tool("check"), 0)

    def test_the_factory_copy_is_not_the_reference(self):
        # #611 makes the factory file Ohio's; the stock file is still known.
        self.write("usr/share/factory/etc/nsswitch.conf", OHIO)
        self.run_tool("boot")
        self.assertEqual(self.target.read_text(), OHIO)

    def test_second_run_changes_nothing(self):
        self.run_tool("boot")
        backups = self.backups()
        before = self.target.stat().st_mtime_ns
        self.run_tool("boot")
        self.assertEqual(self.backups(), backups)
        self.assertEqual(self.target.stat().st_mtime_ns, before)

    def test_leaves_other_files_alone(self):
        for name, text in (("edited", STOCK + "# mine\n"), ("correct", OHIO)):
            with self.subTest(name):
                self.target.write_text(text)
                self.run_tool("boot")
                self.assertEqual(self.target.read_text(), text)
                self.assertEqual(self.backups(), [])

    def test_leaves_a_symlink_alone(self):
        self.write("etc/authselect/nsswitch.conf", STOCK)
        self.target.unlink()
        self.target.symlink_to("authselect/nsswitch.conf")
        self.run_tool("boot")
        self.assertTrue(self.target.is_symlink())
        self.assertEqual(self.target.read_text(), STOCK)
        self.assertEqual(self.backups(), [])

    def test_writes_nothing_without_the_image_copy(self):
        (self.root / migrate.IMAGE_REL).unlink()
        self.run_tool("boot")
        self.assertEqual(self.target.read_text(), STOCK)

    def test_rollback_is_respected_on_the_next_boot(self):
        self.run_tool("boot")
        self.run_tool("rollback")
        self.assertEqual(self.target.read_text(), STOCK)
        self.run_tool("boot")
        self.assertEqual(self.target.read_text(), STOCK)
        self.run_tool("apply")
        self.assertEqual(self.target.read_text(), OHIO)

    def test_element_is_in_the_image_and_enabled(self):
        self.assertIn("- tuna/nsswitch-migrate.bst", (ROOT / "elements/bluefin/deps.bst").read_text())
        element = (ROOT / "elements/tuna/nsswitch-migrate.bst").read_text()
        self.assertIn("multi-user.target.wants/ohio-nsswitch-migrate.service", element)


if __name__ == "__main__":
    unittest.main()
