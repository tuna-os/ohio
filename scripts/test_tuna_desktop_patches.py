#!/usr/bin/env python3
"""Tuna Desktop patches carried by Ohio (tuna/tuna-desktop.bst).

patches/tuna-desktop/ and the element's patch_queue source come and go
together; these tests check both, and each patch's own contract.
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
            self.assertEqual(element.count(PATCH_QUEUE), 1)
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

    def test_extension_migration_settles_before_watching_or_reloading(self) -> None:
        text = "".join(p.read_text() for p in self.patches())
        for symbol in (
            "fn start_watching_and_reload(",
            "fn should_reload_on_key(",
            "fn apply_gnome_migration(",
            "fn migration_ignores_bookkeeping_key_and_updates_list_before_flag(",
            "fn migration_without_user_gnome_selection_preserves_image_defaults(",
        ):
            self.assertIn(symbol, text)


if __name__ == "__main__":
    unittest.main()
