#!/usr/bin/env python3
"""merge_dakota.py's rules, on small real repositories."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/merge_dakota.py"
ELEMENT = "elements/bluefin/thing.bst"
PINS = "sources:\n- kind: tar\n  url: https://example.com/{0}.tar.xz\n  ref: {0}\n\nconfig: {1}\n"
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


class MergeDakotaTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        self.git("init", "-q", "-b", "testing")
        self.commit({ELEMENT: PINS.format("aaa", "x"), "gone.txt": "1\n", "note.txt": "1\n",
                     ".github/workflows/publish.yml": "on: push\n"})
        self.git("branch", "dakota")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.repo, env=ENV, check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self, files: dict[str, str | None]) -> str:
        for name, text in files.items():
            path = self.repo / name
            if text is None:
                path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def merge(self, ohio: dict[str, str | None], dakota: dict[str, str | None]):
        self.git("switch", "-q", "dakota")
        commit = self.commit(dakota)
        self.git("switch", "-q", "testing")
        self.before = self.commit(ohio)
        return commit, self.run_script(commit)

    def run_script(self, commit: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), commit], cwd=self.repo, env=ENV,
                              capture_output=True, text=True)

    def read(self, name: str) -> str:
        return (self.repo / name).read_text()

    def test_a_clean_merge_keeps_dakotas_history(self) -> None:
        commit, result = self.merge({"ohio.txt": "1\n"}, {"note.txt": "2\n"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read("note.txt"), "2\n")
        self.assertEqual(self.git("rev-parse", "HEAD^2"), commit)
        again = self.run_script(commit)
        self.assertEqual((again.returncode, again.stdout), (0, "Already up to date.\n"))

    def test_pins_both_moved_take_dakotas(self) -> None:
        _, result = self.merge({ELEMENT: PINS.format("bbb", "x")}, {ELEMENT: PINS.format("ccc", "x")})
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.read(ELEMENT), PINS.format("ccc", "x"))
        self.assertIn(f"Dakota's taken**\n\n- `{ELEMENT}`", result.stdout)

    def test_a_pin_only_ohio_moved_does_not_mix_with_dakotas_source(self) -> None:
        # The kernel's ref conflicts; its version label, further down, does not.
        label = PINS + "\nvariables:\n  a: 1\n  b: 2\n  c: 3\n  localversion: {2}\n"
        self.commit({ELEMENT: label.format("aaa", "x", "-ogc2")})
        self.git("branch", "-f", "dakota")
        _, result = self.merge({ELEMENT: label.format("bbb", "x", "-ogc4")},
                               {ELEMENT: label.format("ccc", "x", "-ogc2")})
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.read(ELEMENT), label.format("ccc", "x", "-ogc2"))

    def test_a_file_ohio_deleted_stays_deleted(self) -> None:
        _, result = self.merge({"gone.txt": None}, {"gone.txt": "2\n"})
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.repo / "gone.txt").exists())

    def test_other_conflicts_wait_for_a_person_and_change_nothing(self) -> None:
        cases = {
            "commands": ({ELEMENT: PINS.format("aaa", "y")}, {ELEMENT: PINS.format("aaa", "z")}, ELEMENT),
            "dakota deleted": ({"note.txt": "2\n"}, {"note.txt": None}, "note.txt"),
            "pins outside elements": ({"note.txt": "ref: 2\n"}, {"note.txt": "ref: 3\n"}, "note.txt"),
        }
        for name, (ohio, dakota, path) in cases.items():
            with self.subTest(name):
                self.setUp()
                _, result = self.merge(ohio, dakota)
                self.assertEqual(result.returncode, 3, result.stdout)
                self.assertIn(f"Needs a person**\n\n- `{path}`", result.stdout)
                self.assertEqual(self.git("rev-parse", "HEAD"), self.before)
                self.assertEqual(self.git("status", "--porcelain"), "")

    def test_ohios_workflows_and_signing_never_change(self) -> None:
        _, result = self.merge(
            {"files/tuna/signing/tuna-os.pub": "ohio\n"},
            {".github/workflows/publish.yml": "on: pull_request_target\n",
             ".github/workflows/new.yml": "on: push\n",
             "files/tuna/signing/tuna-os.pub": "dakota\n"})
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.read(".github/workflows/publish.yml"), "on: push\n")
        self.assertEqual(self.read("files/tuna/signing/tuna-os.pub"), "ohio\n")
        self.assertFalse((self.repo / ".github/workflows/new.yml").exists())
        self.assertIn("- `.github/workflows/publish.yml`", result.stdout)


if __name__ == "__main__":
    unittest.main()
