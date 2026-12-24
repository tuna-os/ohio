#!/usr/bin/env python3
"""evolution-data-server with the patches Ohio carries (tuna/evolution-data-server.bst)."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/tuna/evolution-data-server.bst"
PATCHES = ROOT / "patches/evolution-data-server"
FIXTURES = ROOT / "scripts/testdata/evolution-data-server"
MODULE = "src/modules/gnome-online-accounts/module-gnome-online-accounts.c"
MAPPING = "gnome_online_accounts_get_backend_name"

# The few GLib names the mapping function uses, so that the test needs only
# a C compiler. Prints the backend of each provider type given.
PROGRAM = """\
#include <stdio.h>
#include <string.h>
typedef char gchar;
#define g_str_equal(a, b) (strcmp ((a), (b)) == 0)
#define g_return_val_if_fail(expr, val) do { if (!(expr)) return (val); } while (0)
#include "%s"
int
main (int argc, char **argv)
{
	for (int ii = 1; ii < argc; ii++) {
		const gchar *name = gnome_online_accounts_get_backend_name (argv[ii]);
		puts (name ? name : "(no collection)");
	}
	return 0;
}
"""


def mapping_hunks(patch: str) -> str:
    """The part of a patch that changes the mapping function, or nothing."""
    for part in re.split(r"^(?=diff --git )", patch, flags=re.M)[1:]:
        if part.startswith(f"diff --git a/{MODULE} "):
            header, *hunks = re.split(r"^(?=@@ )", part, flags=re.M)
            hunks = [hunk for hunk in hunks if f" {MAPPING} (" in hunk.splitlines()[0]]
            return header + "".join(hunks) if hunks else ""
    return ""


class EdsOverrideTests(unittest.TestCase):
    def test_the_junction_replaces_gnome_build_metas_element(self) -> None:
        junction = (ROOT / "elements/gnome-build-meta.bst").read_text()
        self.assertIn(
            "    core-deps/evolution-data-server.bst: tuna/evolution-data-server.bst\n", junction
        )

    def test_the_element_builds_the_release_with_the_patch_queue(self) -> None:
        element = ELEMENT.read_text()
        self.assertRegex(
            element,
            r"url: gnome_downloads:evolution-data-server/3\.\d+/evolution-data-server-3\.\d+\.\d+\.tar\.xz",
        )
        self.assertIn("- kind: patch_queue\n  path: patches/evolution-data-server\n", element)

    def test_every_patch_has_a_status_and_an_exit_condition(self) -> None:
        patches = sorted(PATCHES.glob("*.patch"))
        self.assertTrue(patches)
        for number, patch in enumerate(patches, 1):
            self.assertTrue(patch.name.startswith(f"{number:04d}-"), patch.name)
            header = patch.read_text().split("\n---\n", 1)[0]
            self.assertRegex(
                header,
                r"\nUpstream-Status: (Submitted|Pending|Inappropriate|Accepted|Backport)",
                patch.name,
            )
            self.assertRegex(header, r"\nExit: \S", patch.name)

    def test_the_patched_module_maps_each_goa_provider_type(self) -> None:
        # Applies what the patch queue changes in the release's own mapping
        # function and runs the result.
        version = re.search(r"evolution-data-server-([0-9.]+)\.tar\.xz", ELEMENT.read_text())[1]
        expected = {
            "mail_oauth": "webdav",  # the OAuth mail provider (#365)
            "exchange": "ews",
            "ms_graph": "microsoft365",
            "google": "google",
            "imap_smtp": "none",
            "owncloud": "webdav",
            "webdav": "webdav",
            "windows_live": "outlook",
            "yahoo": "yahoo",
            "matrix": "(no collection)",
        }
        with tempfile.TemporaryDirectory() as tmp:
            module = Path(tmp) / MODULE
            module.parent.mkdir(parents=True)
            shutil.copy(FIXTURES / f"get-backend-name-{version}.c", module)
            changes = [mapping_hunks(patch.read_text()) for patch in sorted(PATCHES.glob("*.patch"))]
            self.assertTrue(any(changes))
            for change in filter(None, changes):
                applied = subprocess.run(
                    ["patch", "-d", tmp, "-p1", "--fuzz=0"],
                    input=change, text=True, capture_output=True,
                )
                self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
            program = Path(tmp) / "mapping"
            source = Path(tmp) / "mapping.c"
            source.write_text(PROGRAM % module)
            built = subprocess.run(
                ["cc", "-Wall", "-Werror", "-o", str(program), str(source)],
                text=True, capture_output=True,
            )
            self.assertEqual(built.returncode, 0, built.stderr)
            output = subprocess.run(
                [str(program), *expected], text=True, capture_output=True, check=True
            ).stdout
        self.assertEqual(dict(zip(expected, output.splitlines(), strict=True)), expected)


if __name__ == "__main__":
    unittest.main()
