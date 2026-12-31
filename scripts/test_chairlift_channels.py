#!/usr/bin/env python3
"""Control Center must offer only Ohio's own signed streams, both ways."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "files/tuna/chairlift/channels.yml"


class ChairLiftChannelTests(unittest.TestCase):
    def test_both_images_switch_between_stable_and_testing(self) -> None:
        # Read as text: the build and CI hosts have no YAML library to rely on.
        lines = [
            line
            for line in TABLE.read_text().splitlines()
            if line and not line.lstrip().startswith("#")
        ]
        entry = [
            "    stable_tags: [stable]",
            "    testing_tags: [testing]",
            "    to_testing:",
            "      stable: testing",
            "    to_stable:",
            "      testing: stable",
        ]
        self.assertEqual(
            lines,
            ["images:", "  ghcr.io/tuna-os/ohio:", *entry]
            + ["  ghcr.io/tuna-os/ohio-nvidia:", *entry],
        )

    def test_the_image_ships_the_table(self) -> None:
        element = (ROOT / "elements/bluefin/common.bst").read_text()
        self.assertIn("path: files/tuna/chairlift", element)
        self.assertIn("%{datadir}/chairlift/channels.yml", element)


if __name__ == "__main__":
    unittest.main()
