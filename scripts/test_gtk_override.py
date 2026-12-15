#!/usr/bin/env python3
"""GTK with the patches Ohio carries (tuna/gtk.bst)."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/tuna/gtk.bst"
PATCHES = ROOT / "patches/gtk"


class GtkOverrideTests(unittest.TestCase):
    def test_the_junction_replaces_gnome_build_metas_element(self) -> None:
        junction = (ROOT / "elements/gnome-build-meta.bst").read_text()
        self.assertIn("    sdk/gtk.bst: tuna/gtk.bst\n", junction)

    def test_the_element_builds_the_release_with_the_patch_queue(self) -> None:
        element = ELEMENT.read_text()
        self.assertRegex(element, r"url: gnome_downloads:gtk/4\.\d+/gtk-4\.\d+\.\d+\.tar\.xz")
        self.assertIn("- kind: patch_queue\n  path: patches/gtk\n", element)
        # The split rules keep the devel tools and demos out of the image.
        self.assertIn("'%{bindir}/gtk4-demo'", element)

    def test_every_patch_says_where_it_stands_upstream(self) -> None:
        patches = sorted(PATCHES.glob("*.patch"))
        self.assertTrue(patches)
        for number, patch in enumerate(patches, 1):
            self.assertTrue(patch.name.startswith(f"{number:04d}-"), patch.name)
            self.assertRegex(
                patch.read_text(),
                r"\nUpstream-Status: (Submitted|Pending|Inappropriate|Accepted|Backport)",
                patch.name,
            )

    def test_the_sensitive_clipboard_hint_is_carried(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        self.assertIn("gdk_content_provider_set_sensitive", text)
        # KDE's exact, case-sensitive type and value.
        self.assertIn('#define SENSITIVE_HINT_MIME_TYPE "x-kde-passwordManagerHint"', text)
        self.assertIn('#define SENSITIVE_HINT_VALUE "secret"', text)

    def test_the_hint_is_written_without_waiting_for_the_reader(self) -> None:
        # The reader supplies the fd and the request is handled in the main
        # loop, so a blocking write would let it freeze the application.
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        added = "\n".join(line[1:] for line in text.splitlines() if line.startswith("+"))
        start = added.index("if (g_str_equal (mime_type, SENSITIVE_HINT_MIME_TYPE))")
        block = added[start:added.index("return;", start)]
        nonblocking = "if (!g_unix_set_fd_nonblocking (fd, TRUE, NULL))"
        write = "write (fd, hint, len)"
        self.assertIn(write, block)
        self.assertIn(nonblocking, block)
        self.assertLess(block.index(nonblocking), block.index(write))


if __name__ == "__main__":
    unittest.main()
