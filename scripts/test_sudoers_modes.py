"""The sudo drop-ins get mode 0440 at boot (tuna-os/ohio#591)."""

import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "files/tuna/sudoers-modes/ohio-sudoers.conf"


class SudoersModesTests(unittest.TestCase):
    def test_tmpfiles_sets_the_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dropin = Path(tmp) / "etc/sudoers.d/wheel"
            dropin.parent.mkdir(parents=True)
            dropin.write_text("")
            dropin.chmod(0o600)
            # The owner stays whoever runs the test.
            rules = Path(tmp) / "rules.conf"
            rules.write_text(RULES.read_text().replace("root root", "- -"))
            subprocess.run(["systemd-tmpfiles", "--create", f"--root={tmp}", str(rules)], check=True)
            self.assertEqual(dropin.stat().st_mode & 0o777, 0o440)

    def test_it_is_in_the_image(self) -> None:
        self.assertIn("  - tuna/sudoers-modes.bst\n", (ROOT / "elements/bluefin/deps.bst").read_text())


if __name__ == "__main__":
    unittest.main()
