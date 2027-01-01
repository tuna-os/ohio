#!/usr/bin/env python3
"""Session save and restore: the GTK and portal patches Ohio carries."""

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from scripts import session_patches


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

    def test_no_source_checksum_has_text_joined_to_it(self) -> None:
        # YAML starts a comment only after whitespace, so "<sha># why" is one
        # value that no download matches.
        for path in sorted((ROOT / "elements").rglob("*.bst")):
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if line.lstrip().startswith("sha:"):
                    self.assertRegex(line, r"^\s+sha: [0-9a-f]{64}(\s+#.*)?$",
                                     f"{path.relative_to(ROOT)}:{number}")

    def test_the_backend_is_installed_once_the_source_has_it(self) -> None:
        element = read("elements/tuna/tuna-desktop.bst")
        self.assertIn("if [ -f share/xdg-desktop-portal/portals/tuna-session.portal ]; then", element)

    def test_the_proof_runs_before_the_one_that_ends_automatic_login(self) -> None:
        workflow = read(".github/workflows/test-plain-install.yml")
        self.assertLess(workflow.index("plain-session-restore-proof"), workflow.index("plain-password-login-proof"))
        self.assertTrue(re.search(r"^plain-session-restore-proof target:", read("iso.justfile"), re.M))

    def test_a_promotion_candidate_older_than_the_proof_skips_it(self) -> None:
        # promote-stable.yml runs this workflow's steps on the candidate's commit.
        step = read(".github/workflows/test-plain-install.yml").split("id: session_restore_proof", 1)[1]
        condition = step.split("run:", 1)[0]
        self.assertIn("hashFiles('scripts/session-restore-proof.sh') != ''", condition)

    def test_nothing_in_ohio_turns_it_on(self) -> None:
        for path in (ROOT / "files").rglob("*"):
            if path.is_file():
                self.assertNotRegex(path.read_bytes(), rb"(?m)^\s*(app-restore|restore-windows)\s*=", str(path))

    def test_the_bus_summary_pairs_an_answer_with_its_question(self) -> None:
        portal = "org.freedesktop.portal.SaveRestore"
        capture = [
            {"type": "method_call", "sender": ":1.5", "cookie": 7, "interface": portal, "member": "Register",
             "payload": {"data": [{}]}},
            {"type": "method_call", "sender": ":1.6", "cookie": 7, "interface": "org.example.Other", "member": "Register",
             "payload": {"data": []}},
            {"type": "method_return", "destination": ":1.6", "reply_cookie": 7, "payload": {"data": ["no"]}},
            {"type": "error", "destination": ":1.5", "reply_cookie": 7, "error_name": "org.example.Failed",
             "payload": {"data": ["refused"]}},
        ]
        result = subprocess.run(
            [sys.executable, "-I", ROOT / "scripts/session-restore-bus.py"],
            input="cut off {\n" + "".join(json.dumps(m) + "\n" for m in capture),
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(result.stdout.splitlines(), [
            f":1.5 method_call {portal}.Register [{{}}]",
            f':1.5 error {portal}.Register org.example.Failed ["refused"]',
        ])


STATUS = "\nUpstream-Status: Pending [a branch,\nnot yet submitted]\n"


def patch(body: str, status: str = "") -> str:
    return f"From 0\nSubject: [PATCH] one\n\nWhy.\n{status}\n---\n file.c | 1 +\n\n{body}\n"


class SessionPatchesTests(unittest.TestCase):
    def differences(self, ohio: dict[str, str], tuna: dict[str, str], own: int = 1) -> list[str]:
        with tempfile.TemporaryDirectory() as scratch:
            for name, files in (("ohio", ohio), ("tuna", tuna)):
                (Path(scratch) / name).mkdir()
                for file, text in files.items():
                    (Path(scratch) / name / file).write_text(text)
            return session_patches.differences(Path(scratch) / "ohio", Path(scratch) / "tuna", own)

    def test_a_copy_may_add_its_upstream_status(self) -> None:
        self.assertEqual(self.differences(
            {"0001-own.patch": patch("+x"), "0002-one.patch": patch("+a", STATUS)},
            {"0001-one.patch": patch("+a")}), [])

    def test_a_changed_missing_or_extra_patch_is_reported(self) -> None:
        tuna = {"0001-one.patch": patch("+a")}
        self.assertIn("differs", self.differences({"0001-one.patch": patch("+b", STATUS)}, tuna, 0)[0])
        self.assertIn("missing", self.differences({}, tuna, 0)[0])
        self.assertIn("no 0002-two.patch", self.differences(
            {"0001-one.patch": patch("+a"), "0002-two.patch": patch("+c")}, tuna, 0)[0])
        self.assertIn("no patches", self.differences({}, {}, 0)[0])

    def test_the_pinned_commit_is_read_from_the_element(self) -> None:
        self.assertRegex(session_patches.pinned_commit(read("elements/tuna/tuna-desktop.bst")), "^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
