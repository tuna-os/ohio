#!/usr/bin/env python3
"""Tuna Desktop patches carried by Ohio (tuna/tuna-desktop.bst)."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/tuna/tuna-desktop.bst"
PATCHES = ROOT / "patches/tuna-desktop"


class TunaDesktopPatchTests(unittest.TestCase):
    def test_the_element_applies_the_patch_queue_before_cargo_sources(self) -> None:
        element = ELEMENT.read_text()
        patch_queue = "- kind: patch_queue\n  path: patches/tuna-desktop\n"
        self.assertIn(patch_queue, element)
        self.assertLess(
            element.index(patch_queue),
            element.index("- kind: cargo2\n"),
        )

    def test_every_patch_says_where_it_stands_upstream(self) -> None:
        patches = sorted(PATCHES.glob("*.patch"))
        self.assertTrue(patches)
        for number, patch in enumerate(patches, 1):
            self.assertTrue(patch.name.startswith(f"{number:04d}-"), patch.name)
            text = patch.read_text()
            self.assertRegex(
                text,
                r"\nUpstream-Status: (Submitted|Pending|Inappropriate|Accepted|Backport)",
                patch.name,
            )
            self.assertRegex(text, r"\nExit: ", patch.name)

    def test_search_suspends_and_restores_the_app_grid(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        for symbol in (
            "fn grid_action_for_search(",
            "fn suspend_grid_for_search(&self)",
            "fn clear_search(ui: &Rc<RefCell<Self>>)",
            "mod grid_search_tests",
        ):
            self.assertIn(symbol, text)


if __name__ == "__main__":
    unittest.main()
