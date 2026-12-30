"""The image trims on a schedule (tuna-os/ohio#599)."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FstrimTests(unittest.TestCase):
    def test_timer_is_installed_enabled_and_in_the_image(self) -> None:
        element = (ROOT / "elements/tuna/fstrim.bst").read_text()
        self.assertIn("system/fstrim.service", element)
        self.assertIn("system/timers.target.wants/fstrim.timer", element)
        self.assertIn("  - tuna/fstrim.bst\n", (ROOT / "elements/bluefin/deps.bst").read_text())


if __name__ == "__main__":
    unittest.main()
