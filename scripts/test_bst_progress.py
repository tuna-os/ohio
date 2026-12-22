#!/usr/bin/env python3
"""Tests for files/scripts/bst-progress.py, the build.yml progress filter.

The script keeps its state at module level and reads its environment on
import, so every case runs it as a subprocess, the way build.yml does.
Nothing here touches BuildStream or the network.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "files/scripts/bst-progress.py"
H1, H2 = "d37613a5", "0badc0de"


def terminal(action: str, hash_: str, element: str = "a.bst", state: str = "SUCCESS") -> bytes:
    return (f"[23:37:43][00:00:04][{hash_}][    {action}:{element}] {state} "
            f"fds/{hash_}-{action}.20260622.log\n").encode()


def run(stdin: bytes, **env: str) -> subprocess.CompletedProcess:
    clean = {k: v for k, v in os.environ.items()
             if k not in ("ELEMENT_TOTAL", "BST_PROGRESS_INTERVAL", "GITHUB_STEP_SUMMARY")}
    clean["BST_PROGRESS_INTERVAL"] = "3600"  # only the final line unless a case lowers it
    clean.update(env)
    return subprocess.run([sys.executable, "-I", str(SCRIPT)], input=stdin,
                          capture_output=True, env=clean, check=True, timeout=60)


class Passthrough(unittest.TestCase):
    def test_every_input_byte_is_forwarded_unchanged(self) -> None:
        raw = b"plain\n\x1b[32mcolour\x1b[0m\n\xff\xfe not utf-8\n" + terminal("pull", H1)
        self.assertTrue(run(raw).stdout.startswith(raw))

    def test_empty_input_reports_zero_elements_and_exits_cleanly(self) -> None:
        out = run(b"").stdout.decode()
        self.assertIn(">>> BST Final: 0 elements completed", out)


class Counting(unittest.TestCase):
    def final(self, *lines: bytes, **env: str) -> str:
        return run(b"".join(lines), **env).stdout.decode()

    def test_each_element_counts_once_per_hash(self) -> None:
        out = self.final(terminal("pull", H1), terminal("pull", H1), terminal("fetch", H2))
        self.assertIn("Final: 2 elements completed pull:1 build:0 fetch:1", out)

    def test_higher_priority_action_replaces_the_earlier_one(self) -> None:
        out = self.final(terminal("fetch", H1), terminal("build", H1))
        self.assertIn("Final: 1 elements completed pull:0 build:1 fetch:0", out)

    def test_lower_priority_action_does_not_replace_a_build(self) -> None:
        out = self.final(terminal("build", H1), terminal("pull", H1), terminal("push", H1))
        self.assertIn("Final: 1 elements completed pull:0 build:1 fetch:0", out)

    def test_skipped_counts_but_failure_does_not(self) -> None:
        out = self.final(terminal("pull", H1, state="SKIPPED"), terminal("build", H2, state="FAILURE"))
        self.assertIn("Final: 1 elements completed pull:1 build:0", out)

    def test_lines_that_do_not_end_in_a_log_path_are_ignored(self) -> None:
        line = f"[23:37:43][00:00:04][{H1}][    build:a.bst] SUCCESS done\n".encode()
        self.assertIn("Final: 0 elements", self.final(line))

    def test_ansi_colour_codes_are_stripped_before_matching(self) -> None:
        coloured = b"\x1b[32m" + terminal("build", H1).rstrip(b"\n") + b"\x1b[0m\n"
        self.assertIn("Final: 1 elements completed pull:0 build:1", self.final(coloured))

    def test_unknown_action_in_the_log_is_not_matched(self) -> None:
        line = terminal("stage", H1)
        self.assertIn("Final: 0 elements", self.final(line))


class Reporting(unittest.TestCase):
    def test_total_gives_a_percentage_and_notice(self) -> None:
        out = run(terminal("pull", H1) + terminal("build", H2), ELEMENT_TOTAL="4").stdout.decode()
        self.assertIn(">>> BST Final: 2/4 (50%) pull:1 build:1 fetch:0", out)
        self.assertIn("2/4 elements  pull:1 build:1  done", out)
        self.assertIn("::notice::BST 50%", out)

    def test_without_a_total_there_is_no_percentage(self) -> None:
        out = run(terminal("pull", H1)).stdout.decode()
        self.assertNotIn("%", out)
        self.assertIn("::notice::BST 1 elements", out)
        self.assertIn("pull:1 build:0", out)

    def test_interval_zero_emits_a_progress_line_per_element(self) -> None:
        out = run(terminal("pull", H1) + terminal("pull", H2),
                  BST_PROGRESS_INTERVAL="0", ELEMENT_TOTAL="2").stdout.decode()
        self.assertEqual(out.count(">>> BST Progress:"), 2)
        self.assertEqual(out.count(">>> BST Final:"), 1)

    def test_a_long_interval_suppresses_progress_lines(self) -> None:
        out = run(terminal("pull", H1)).stdout.decode()
        self.assertNotIn(">>> BST Progress:", out)


class Summary(unittest.TestCase):
    def test_summary_table_is_appended_with_the_cache_miss_rate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            summary = Path(tmp) / "summary.md"
            summary.write_text("earlier step\n")
            run(terminal("pull", H1) + terminal("build", H2), ELEMENT_TOTAL="4",
                GITHUB_STEP_SUMMARY=str(summary))
            text = summary.read_text()
        self.assertTrue(text.startswith("earlier step\n"))
        self.assertIn("| Total elements | 4 |", text)
        self.assertIn("| Completed | 2 (50.0%) |", text)
        self.assertIn("| Cache hits (pull) | 1 |", text)
        self.assertIn("| Local builds (miss) | 1 |", text)
        self.assertIn("| Cache miss rate | 50.0% |", text)

    def test_summary_without_a_total_says_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            summary = Path(tmp) / "summary.md"
            run(terminal("pull", H1), GITHUB_STEP_SUMMARY=str(summary))
            text = summary.read_text()
        self.assertIn("| Total elements | unknown |", text)
        self.assertIn("(n/a%)", text)

    def test_an_unwritable_summary_path_does_not_fail_the_build(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run(terminal("pull", H1), GITHUB_STEP_SUMMARY=str(Path(tmp) / "missing/dir/s.md"))
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
