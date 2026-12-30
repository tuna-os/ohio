#!/usr/bin/env python3
"""Session save and restore: the GTK and portal patches Ohio carries."""

from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text()


class SessionRestoreTests(unittest.TestCase):
    def test_the_portal_override_replaces_gnome_build_metas_element(self) -> None:
        junction = read("elements/gnome-build-meta.bst")
        self.assertIn("    core-deps/xdg-desktop-portal-base.bst: tuna/xdg-desktop-portal-base.bst\n", junction)
        element = read("elements/tuna/xdg-desktop-portal-base.bst")
        self.assertIn("- kind: patch_queue\n  path: patches/xdg-desktop-portal\n", element)

    def test_every_portal_patch_says_where_it_stands_upstream(self) -> None:
        patches = sorted((ROOT / "patches/xdg-desktop-portal").glob("*.patch"))
        self.assertTrue(patches)
        for number, patch in enumerate(patches, 1):
            self.assertTrue(patch.name.startswith(f"{number:04d}-"), patch.name)
            self.assertRegex(patch.read_text(), r"\nUpstream-Status: (Pending|Inappropriate)", patch.name)

    def test_gtk_and_the_portal_agree_on_the_interface(self) -> None:
        for queue in ("patches/gtk", "patches/xdg-desktop-portal"):
            text = "".join(p.read_text() for p in sorted((ROOT / queue).glob("*.patch")))
            self.assertIn("org.freedesktop.portal.SaveRestore", text, queue)

    def test_the_backend_is_installed_once_the_source_has_it(self) -> None:
        element = read("elements/tuna/tuna-desktop.bst")
        self.assertIn("if [ -f share/xdg-desktop-portal/portals/tuna-session.portal ]; then", element)

    def test_the_proof_runs_before_the_one_that_ends_automatic_login(self) -> None:
        workflow = read(".github/workflows/test-plain-install.yml")
        self.assertLess(workflow.index("plain-session-restore-proof"), workflow.index("plain-password-login-proof"))
        self.assertTrue(re.search(r"^plain-session-restore-proof target:", read("iso.justfile"), re.M))


if __name__ == "__main__":
    unittest.main()
