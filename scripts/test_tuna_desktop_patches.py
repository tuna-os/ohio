#!/usr/bin/env python3
"""Tuna Desktop patches carried by Ohio (tuna/tuna-desktop.bst).

Ohio currently carries none: 0001 (hide the app grid while search is
active, tuna-os/ohio#154) shipped upstream as tuna-os/tuna-desktop#1844.
When a patch is added again, patches/tuna-desktop/ and the element's
patch_queue source come back together and these tests check both.
"""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/tuna/tuna-desktop.bst"
PATCHES = ROOT / "patches/tuna-desktop"
PATCH_QUEUE = "- kind: patch_queue\n  path: patches/tuna-desktop\n"


class TunaDesktopPatchTests(unittest.TestCase):
    def patches(self) -> list[Path]:
        return sorted(PATCHES.glob("*.patch")) if PATCHES.is_dir() else []

    def test_the_patch_queue_exists_exactly_when_patches_do(self) -> None:
        element = ELEMENT.read_text()
        if self.patches():
            self.assertIn(PATCH_QUEUE, element)
            self.assertLess(element.index(PATCH_QUEUE), element.index("- kind: cargo2\n"))
        else:
            self.assertNotIn("patches/tuna-desktop", element)

    def test_every_patch_says_where_it_stands_upstream(self) -> None:
        for number, patch in enumerate(self.patches(), 1):
            self.assertTrue(patch.name.startswith(f"{number:04d}-"), patch.name)
            text = patch.read_text()
            self.assertRegex(
                text,
                r"\nUpstream-Status: (Submitted|Pending|Inappropriate|Accepted|Backport)",
                patch.name,
            )
            self.assertRegex(text, r"\nExit: ", patch.name)


if __name__ == "__main__":
    unittest.main()
