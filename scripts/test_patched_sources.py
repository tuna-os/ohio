#!/usr/bin/env python3
"""The patched-source fetch in validate.yml (scripts/patched_sources.py)."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patched_sources as ps  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]


class PatchedSourcesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.patched = ps.discover()
        self.names = [p.element for p in self.patched]

    def test_the_oo7_pam_queue_a_junction_patch_adds_is_found(self) -> None:
        # The patch that drifted twice when the junction moved oo7 (#128, #143).
        self.assertIn("gnome-build-meta.bst:core-deps/oo7-pam.bst", self.names)

    def test_every_patch_queue_element_is_found_or_skipped(self) -> None:
        for path in (ROOT / "elements").rglob("*.bst"):
            name = path.relative_to(ROOT / "elements").as_posix()
            if "kind: patch_queue" not in path.read_text() or name in ps.JUNCTIONS:
                continue
            self.assertTrue(name in self.names or name in ps.SKIP, name)

    def test_a_junction_bump_fetches_what_its_patches_patch(self) -> None:
        selected = ps.select(self.patched, ["elements/gnome-build-meta.bst"])
        self.assertEqual(selected, ["gnome-build-meta.bst:core-deps/oo7-pam.bst",
                                    "gnome-build-meta.bst:core/gnome-settings-daemon.bst"])
        selected = ps.select(self.patched, ["patches/gnome-build-meta/0108-oo7-pam-no-authtok-length.patch"])
        self.assertIn("gnome-build-meta.bst:core-deps/oo7-pam.bst", selected)
        selected = ps.select(self.patched, ["patches/gnome-build-meta/0110-gnome-settings-daemon-keyboard-null-options.patch"])
        self.assertIn("gnome-build-meta.bst:core/gnome-settings-daemon.bst", selected)

    def test_an_element_or_patch_change_fetches_that_element(self) -> None:
        self.assertEqual(ps.select(self.patched, ["patches/gtk/0001-new.patch"]), ["tuna/gtk.bst"])
        self.assertEqual(ps.select(self.patched, ["elements/tuna/orca.bst"]), ["tuna/orca.bst"])

    def test_unrelated_changes_fetch_nothing(self) -> None:
        self.assertEqual(ps.select(self.patched, ["README.md", "elements/tuna/xprop.bst",
                                                  "patches/gtk-extra/x.patch"]), [])

    def test_no_changed_file_list_fetches_everything(self) -> None:
        self.assertEqual(ps.select(self.patched, None), self.names)

    def test_patch_paths_reads_each_patch_source(self) -> None:
        text = ("sources:\n- kind: tar\n  url: x\n- kind: patch_queue\n  path: patches/a\n"
                "- kind: patch\n  strip-level: 1\n  path: patches/b/1.patch\n- kind: local\n  path: files/c\n")
        self.assertEqual(ps.patch_paths(text), ["patches/a", "patches/b/1.patch"])
        self.assertIsNone(ps.patch_paths("sources:\n- kind: local\n  path: files/c\n"))


if __name__ == "__main__":
    unittest.main()
