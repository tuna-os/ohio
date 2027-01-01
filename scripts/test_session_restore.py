#!/usr/bin/env python3
"""Session save and restore: the GTK and portal patches Ohio carries."""

from pathlib import Path
import re
import subprocess
import tempfile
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

    def test_the_build_compares_the_gtk_patches_with_tuna_desktops(self) -> None:
        element = read("elements/tuna/tuna-desktop.bst")
        self.assertIn("  path: patches/gtk\n  directory: ohio-gtk-patches\n", element)
        self.assertIn("  path: scripts/check-gtk-session-restore.sh\n", element)
        self.assertIn(
            "bash check-gtk-session-restore.sh patches/gtk-session-restore ohio-gtk-patches",
            element,
        )


class GtkPatchCopyTests(unittest.TestCase):
    """scripts/check-gtk-session-restore.sh: tuna-desktop's patches against Ohio's."""

    BODY = "Subject: [PATCH] {name}\n\n{status}---\n+{name}\n"
    STATUS = "Upstream-Status: Pending [not yet\nsubmitted]\n\n"

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.theirs = Path(tmp.name, "theirs")
        self.ours = Path(tmp.name, "ours")
        self.theirs.mkdir()
        self.ours.mkdir()
        (self.ours / "0001-ohio-only.patch").write_text("ohio only\n")
        for number, name in enumerate(("one", "two"), 1):
            (self.theirs / f"{number:04d}-{name}.patch").write_text(
                self.BODY.format(name=name, status="")
            )
            (self.ours / f"{number + 1:04d}-{name}.patch").write_text(
                self.BODY.format(name=name, status=self.STATUS)
            )

    def check(self) -> int:
        script = ROOT / "scripts/check-gtk-session-restore.sh"
        return subprocess.run(
            ["bash", script, self.theirs, self.ours], capture_output=True
        ).returncode

    def test_copies_that_differ_only_in_upstream_status_pass(self) -> None:
        self.assertEqual(self.check(), 0)

    def test_a_changed_patch_fails(self) -> None:
        with (self.ours / "0003-two.patch").open("a") as patch:
            patch.write("+more\n")
        self.assertEqual(self.check(), 1)

    def test_a_patch_only_tuna_desktop_has_fails(self) -> None:
        (self.theirs / "0003-three.patch").write_text("new\n")
        self.assertEqual(self.check(), 1)

    def test_a_patch_only_ohio_has_fails(self) -> None:
        (self.ours / "0004-three.patch").write_text("new\n")
        self.assertEqual(self.check(), 1)

    def test_missing_tuna_desktop_patches_fail(self) -> None:
        for patch in self.theirs.iterdir():
            patch.unlink()
        self.assertEqual(self.check(), 1)


if __name__ == "__main__":
    unittest.main()
