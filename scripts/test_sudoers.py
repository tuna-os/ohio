"""No passwordless sudo rule in the composed image (scripts/check_sudoers.py)."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "scripts/check_sudoers.py"
BOOTC_RULE = "%wheel ALL=(ALL) NOPASSWD: /usr/bin/bootc upgrade\n"


class Check(unittest.TestCase):
    def run_check(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "etc/sudoers.d").mkdir(parents=True)
            for name, text in files.items():
                (Path(tmp) / "etc" / name).write_text(text)
            return subprocess.run(
                [sys.executable, str(CHECK), "--root", tmp], capture_output=True, text=True)

    def test_rules_that_ask_for_a_password_pass(self):
        done = self.run_check({
            "sudoers": "# %wheel ALL=(ALL) NOPASSWD: ALL\n@includedir /etc/sudoers.d\n",
            "sudoers.d/wheel": "%wheel ALL=(ALL) ALL\n",
        })
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_passwordless_rule_fails_wherever_it_is(self):
        for name, text in (
            ("sudoers.d/001-bootc", BOOTC_RULE),
            ("sudoers", BOOTC_RULE),
            ("sudoers.d/split", "%wheel ALL=(ALL) NOPASS\\\nWD: ALL\n"),
            ("sudoers.d/auth", "Defaults:%wheel !authenticate\n"),
            ("sudoers.d/gid", "#1000 ALL=(ALL) NOPASSWD: ALL\n"),
        ):
            done = self.run_check({name: text})
            self.assertEqual(done.returncode, 1, name)
            self.assertIn(f"etc/{name}", done.stderr)


class Image(unittest.TestCase):
    def test_commons_bootc_rule_is_removed(self):
        element = (ROOT / "elements/bluefin/common.bst").read_text()
        lines = [line.strip() for line in element.splitlines()]
        removal = 'rm -f "%{install-root}%{sysconfdir}/sudoers.d/001-bootc"'
        self.assertIn(removal, lines)
        with tempfile.TemporaryDirectory() as tmp:
            rule = Path(tmp) / "etc/sudoers.d/001-bootc"
            rule.parent.mkdir(parents=True)
            rule.write_text(BOOTC_RULE)
            command = removal.replace("%{install-root}", tmp).replace("%{sysconfdir}", "/etc")
            subprocess.run(["bash", "-c", command], check=True, env=os.environ)
            self.assertFalse(rule.exists())

    def test_every_image_is_checked(self):
        tool = (ROOT / "elements/oci/desktop-entry-check-tool.bst").read_text()
        self.assertIn("scripts/check_sudoers.py", tool)
        for name in ("bluefin-base", "bluefin-nvidia-base"):
            element = (ROOT / f"elements/oci/{name}.bst").read_text()
            self.assertIn("check_sudoers.py --root /layer", element, name)

    def test_image_assembly_sets_the_drop_in_mode(self) -> None:
        # visudo -c wants 0440, and artifacts do not keep it (#591).
        for name in ("bluefin-base.bst", "bluefin-nvidia-base.bst"):
            with self.subTest(name):
                text = (CHECK.parents[1] / "elements/oci" / name).read_text()
                self.assertIn("      chmod 0440 /layer/etc/sudoers.d/*\n", text)


if __name__ == "__main__":
    unittest.main()
