#!/usr/bin/env python3
"""gvfs's Google Drive v3 backend (tuna/gvfs-google-drive.bst), which no image ships.

The patch carries its own tests, against a mock server:
scripts/gvfs-google-drive-test.sh builds it and runs them.
"""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/tuna/gvfs-google-drive.bst"
PATCHES = ROOT / "patches/gvfs"


def added_lines() -> str:
    text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
    return "\n".join(line[1:] for line in text.splitlines()
                     if line.startswith("+") and not line.startswith("+++"))


class GvfsGoogleDriveTests(unittest.TestCase):
    def test_the_element_builds_the_release_with_the_patch_and_the_option(self) -> None:
        element = ELEMENT.read_text()
        self.assertRegex(element, r"url: gnome_downloads:gvfs/1\.\d+/gvfs-1\.\d+\.\d+\.tar\.xz")
        self.assertIn("- kind: patch_queue\n  path: patches/gvfs\n", element)
        self.assertIn("-Dgoogle_drive=true", element)

    def test_no_image_contains_it(self) -> None:
        # Shipping it, together with GOA's google_files option, is a later
        # change: until then nothing may depend on the element or replace
        # gnome-build-meta's gvfs with it.
        for path in sorted((ROOT / "elements").rglob("*.bst")):
            if path == ELEMENT:
                continue
            text = "\n".join(line for line in path.read_text().splitlines()
                             if not line.lstrip().startswith("#"))
            self.assertNotIn("gvfs-google-drive", text, path)
            self.assertNotIn("patches/gvfs", text, path)
            self.assertNotIn("google_files", text, path)

    def test_every_patch_has_a_status_and_an_exit_condition(self) -> None:
        patches = sorted(PATCHES.glob("*.patch"))
        self.assertTrue(patches)
        for number, patch in enumerate(patches, 1):
            self.assertTrue(patch.name.startswith(f"{number:04d}-"), patch.name)
            header = patch.read_text().split("\n---\n", 1)[0]
            self.assertRegex(header, r"\nUpstream-Status: Pending\b", patch.name)
            self.assertRegex(header, r"\nExit: \S", patch.name)

    def test_the_option_is_off_by_default_and_needs_neither_libgdata_nor_libsoup_2(self) -> None:
        added = added_lines()
        self.assertRegex(added, r"option\('google_drive', type: 'boolean', value: false,")
        self.assertNotIn("libgdata", added)
        self.assertNotRegex(added, r"libsoup-2|gdata_")

    def test_the_api_address_can_change_only_in_the_test_build(self) -> None:
        added = added_lines()
        self.assertIn('#define GOOGLE_DRIVE_API_URL "https://www.googleapis.com/drive/v3"', added)
        reads = [m.start() for m in re.finditer(r'g_getenv \("GOOGLE_DRIVE_TEST_API_URL"\)', added)]
        self.assertEqual(len(reads), 1)
        guard = added.rindex("#ifdef GOOGLE_DRIVE_TEST_API\n", 0, reads[0])
        self.assertNotIn("#endif", added[guard:reads[0]])
        self.assertEqual(added.count("-DGOOGLE_DRIVE_TEST_API'"), 1)

    def test_the_backend_never_deletes_permanently_or_makes_up_file_ids(self) -> None:
        text = "".join(p.read_text() for p in sorted(PATCHES.glob("*.patch")))
        daemon = "\n".join(
            line[1:]
            for part in re.split(r"^diff --git ", text, flags=re.M)
            if part.startswith("a/daemon/")
            for line in part.splitlines()
            if line.startswith("+") and not line.startswith("+++"))
        self.assertIn("google_drive_client_trash", daemon)
        self.assertNotRegex(daemon, r'SOUP_METHOD_DELETE|"DELETE"|files/trash')
        self.assertIn("/files/generateIds", daemon)

    def test_the_mock_server_tests_cover_writing(self) -> None:
        added = added_lines()
        for name in ("create", "replace", "new-folder", "rename", "trash", "write-duplicate-names",
                     "move", "copy", "read-only", "write-google-docs", "upload-recovery",
                     "interrupted-upload", "no-permanent-deletion", "no-token-in-log"):
            self.assertIn(f'("/google-drive/{name}"', added)


if __name__ == "__main__":
    unittest.main()
