#!/usr/bin/env python3
"""Unit tests for .github/scripts/sbom_diff.py.

Covers version normalisation, SBOM loading and de-duplication, notable
chip extraction, the full diff, and the main() CLI contract that writes the
versions.json consumed by the release card.
"""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPOSITORY = Path(__file__).resolve().parents[1]
MODULE_PATH = REPOSITORY / ".github" / "scripts" / "sbom_diff.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("sbom_diff_under_test", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sbom_diff = _load_module()

SHA40 = "965cd7b99b04faf55819606178a5e8233cfd8b9e"


def _pkg(name, version="", spdxid=None):
    return {
        "name": name,
        "versionInfo": version,
        "SPDXID": spdxid or f"SPDXRef-{name}",
    }


class CleanVersionTests(unittest.TestCase):
    def test_empty_values_return_none(self):
        self.assertIsNone(sbom_diff.clean_version(None))
        self.assertIsNone(sbom_diff.clean_version(""))
        self.assertIsNone(sbom_diff.clean_version("   "))

    def test_semver_is_kept_and_stripped(self):
        self.assertEqual(sbom_diff.clean_version(" 1.15.2 "), "1.15.2")

    def test_git_describe_suffix_removed(self):
        raw = "2.0.0-rc.2-9-gc74dc52ac1b796557a6ef3eb18b8884a0c722324"
        self.assertEqual(sbom_diff.clean_version(raw), "2.0.0-rc.2")

    def test_bare_sha_returns_none(self):
        self.assertIsNone(sbom_diff.clean_version(SHA40))

    def test_long_content_hash_returns_none(self):
        self.assertIsNone(sbom_diff.clean_version("a" * 32 + "/167"))


class ShortShaTests(unittest.TestCase):
    def test_bare_sha_is_truncated_to_eight(self):
        self.assertEqual(sbom_diff.short_sha(SHA40), SHA40[:8])
        self.assertEqual(sbom_diff.short_sha(f" {SHA40} "), SHA40[:8])

    def test_non_sha_returns_none(self):
        self.assertIsNone(sbom_diff.short_sha("1.2.3"))
        self.assertIsNone(sbom_diff.short_sha("abc123"))
        self.assertIsNone(sbom_diff.short_sha(""))
        self.assertIsNone(sbom_diff.short_sha(None))


class BestVersionTests(unittest.TestCase):
    def test_prefers_clean_version(self):
        self.assertEqual(sbom_diff.best_version("6.19.14"), "6.19.14")

    def test_falls_back_to_short_sha(self):
        self.assertEqual(sbom_diff.best_version(SHA40), SHA40[:8])

    def test_none_when_nothing_usable(self):
        self.assertIsNone(sbom_diff.best_version(""))
        self.assertIsNone(sbom_diff.best_version(None))
        self.assertIsNone(sbom_diff.best_version("a" * 33))


class LoadPkgMapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _write(self, content, name="sbom.json"):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content if isinstance(content, str) else json.dumps(content))
        return path

    def test_basic_packages_loaded(self):
        path = self._write({"packages": [
            _pkg("mesa", "25.0.3", "SPDXRef-mesa"),
            _pkg("bootc", SHA40, "SPDXRef-bootc"),
        ]})
        pkgs = sbom_diff.load_pkg_map(path)
        self.assertEqual(pkgs["mesa"], {"ver": "25.0.3", "spdxid": "SPDXRef-mesa"})
        self.assertEqual(pkgs["bootc"]["ver"], SHA40[:8])

    def test_empty_sbom_and_missing_packages_key(self):
        self.assertEqual(sbom_diff.load_pkg_map(self._write({"packages": []})), {})
        self.assertEqual(sbom_diff.load_pkg_map(self._write({})), {})

    def test_duplicate_prefers_semver_over_sha_and_none(self):
        path = self._write({"packages": [
            _pkg("foo", "", "SPDXRef-a"),
            _pkg("foo", SHA40, "SPDXRef-b"),
            _pkg("foo", "1.2.3", "SPDXRef-c"),
        ]})
        self.assertEqual(
            sbom_diff.load_pkg_map(path)["foo"],
            {"ver": "1.2.3", "spdxid": "SPDXRef-c"},
        )

    def test_duplicate_keeps_first_semver(self):
        path = self._write({"packages": [
            _pkg("foo", "1.0.0", "SPDXRef-a"),
            _pkg("foo", "2.0.0", "SPDXRef-b"),
        ]})
        self.assertEqual(sbom_diff.load_pkg_map(path)["foo"]["ver"], "1.0.0")

    def test_duplicate_does_not_replace_with_none(self):
        path = self._write({"packages": [
            _pkg("foo", SHA40, "SPDXRef-a"),
            _pkg("foo", "", "SPDXRef-b"),
        ]})
        self.assertEqual(sbom_diff.load_pkg_map(path)["foo"]["spdxid"], "SPDXRef-a")

    def test_linux_prefers_components_linux_entry(self):
        path = self._write({"packages": [
            _pkg("linux", "9.9.9", "SPDXRef-other"),
            _pkg("linux", "6.19.14", "SPDXRef-components-linux.bst-1"),
        ]})
        self.assertEqual(
            sbom_diff.load_pkg_map(path)["linux"],
            {"ver": "6.19.14", "spdxid": "SPDXRef-components-linux.bst-1"},
        )

    def test_linux_ranks_semver_before_sha_before_none(self):
        path = self._write({"packages": [
            _pkg("linux", "", "SPDXRef-components-linux.bst-a"),
            _pkg("linux", SHA40, "SPDXRef-components-linux.bst-b"),
            _pkg("linux", "6.1.0", "SPDXRef-components-linux.bst-c"),
        ]})
        self.assertEqual(sbom_diff.load_pkg_map(path)["linux"]["ver"], "6.1.0")

    def test_linux_falls_back_to_any_entry_without_filter_match(self):
        path = self._write({"packages": [_pkg("linux", "6.2.0", "SPDXRef-x")]})
        self.assertEqual(sbom_diff.load_pkg_map(path)["linux"]["ver"], "6.2.0")

    def test_package_without_name_is_keyed_by_empty_string(self):
        path = self._write({"packages": [{"versionInfo": "1.0"}]})
        self.assertEqual(sbom_diff.load_pkg_map(path)[""]["ver"], "1.0")

    def test_malformed_json_raises(self):
        with self.assertRaises(json.JSONDecodeError):
            sbom_diff.load_pkg_map(self._write("{not json"))

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            sbom_diff.load_pkg_map(os.path.join(self.tmp.name, "nope.json"))


class ExtractNotableTests(unittest.TestCase):
    def test_empty_map_gives_no_chips(self):
        self.assertEqual(sbom_diff.extract_notable({}, None), [])

    def test_only_notable_packages_in_notable_order(self):
        curr = {
            "podman": {"ver": "5.0.0", "spdxid": "p"},
            "unrelated": {"ver": "1", "spdxid": "u"},
            "linux": {"ver": "6.19.14", "spdxid": "l"},
        }
        result = sbom_diff.extract_notable(curr, None)
        self.assertEqual(
            result,
            [
                {"name": "Kernel", "version": "6.19.14", "prev": None, "changed": False},
                {"name": "Podman", "version": "5.0.0", "prev": None, "changed": False},
            ],
        )

    def test_changed_version_sets_prev(self):
        curr = {"mesa": {"ver": "25.0.3", "spdxid": "m"}}
        prev = {"mesa": {"ver": "25.0.1", "spdxid": "m"}}
        self.assertEqual(
            sbom_diff.extract_notable(curr, prev),
            [{"name": "Mesa", "version": "25.0.3", "prev": "25.0.1", "changed": True}],
        )

    def test_unchanged_version_has_no_prev(self):
        curr = {"mesa": {"ver": "25.0.3", "spdxid": "m"}}
        result = sbom_diff.extract_notable(curr, dict(curr))
        self.assertIsNone(result[0]["prev"])
        self.assertFalse(result[0]["changed"])

    def test_package_missing_from_prev_is_not_changed(self):
        curr = {"mesa": {"ver": "25.0.3", "spdxid": "m"}}
        result = sbom_diff.extract_notable(curr, {"podman": {"ver": "5", "spdxid": "p"}})
        self.assertFalse(result[0]["changed"])

    def test_unknown_version_is_labelled(self):
        result = sbom_diff.extract_notable({"gum": {"ver": None, "spdxid": "g"}}, None)
        self.assertEqual(result[0]["version"], "(unknown)")

    def test_empty_prev_map_is_treated_as_no_prev(self):
        curr = {"mesa": {"ver": "25.0.3", "spdxid": "m"}}
        self.assertFalse(sbom_diff.extract_notable(curr, {})[0]["changed"])


class DiffSbomsTests(unittest.TestCase):
    def test_both_empty(self):
        self.assertEqual(
            sbom_diff.diff_sboms({}, {}),
            {
                "changed_count": 0, "added_count": 0, "removed_count": 0,
                "changed": [], "added": [], "removed": [],
            },
        )

    def test_added_removed_changed(self):
        curr = {
            "new": {"ver": "1.0", "spdxid": "n"},
            "same": {"ver": "2.0", "spdxid": "s"},
            "bumped": {"ver": "3.1", "spdxid": "b"},
        }
        prev = {
            "old": {"ver": "0.9", "spdxid": "o"},
            "same": {"ver": "2.0", "spdxid": "s"},
            "bumped": {"ver": "3.0", "spdxid": "b"},
        }
        diff = sbom_diff.diff_sboms(curr, prev)
        self.assertEqual(diff["added"], [{"name": "new", "version": "1.0"}])
        self.assertEqual(diff["removed"], [{"name": "old", "version": "0.9"}])
        self.assertEqual(
            diff["changed"], [{"name": "bumped", "prev": "3.0", "curr": "3.1"}]
        )
        self.assertEqual(
            (diff["added_count"], diff["removed_count"], diff["changed_count"]),
            (1, 1, 1),
        )

    def test_results_sorted_by_name(self):
        curr = {n: {"ver": "1", "spdxid": n} for n in ("zeta", "alpha", "mid")}
        names = [e["name"] for e in sbom_diff.diff_sboms(curr, {})["added"]]
        self.assertEqual(names, ["alpha", "mid", "zeta"])

    def test_unknown_versions_labelled_on_add_and_remove(self):
        diff = sbom_diff.diff_sboms(
            {"a": {"ver": None, "spdxid": "a"}},
            {"b": {"ver": None, "spdxid": "b"}},
        )
        self.assertEqual(diff["added"], [{"name": "a", "version": "(unknown)"}])
        self.assertEqual(diff["removed"], [{"name": "b", "version": "(unknown)"}])

    def test_value_to_none_is_not_counted_as_change(self):
        # Pinned behaviour: a version that becomes unknown (or vice versa)
        # is not reported as a change.
        diff = sbom_diff.diff_sboms(
            {"a": {"ver": None, "spdxid": "a"}, "b": {"ver": "1.0", "spdxid": "b"}},
            {"a": {"ver": "1.0", "spdxid": "a"}, "b": {"ver": None, "spdxid": "b"}},
        )
        self.assertEqual(diff["changed"], [])
        self.assertEqual(diff["changed_count"], 0)


class MainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = os.path.join(self.tmp.name, "versions.json")

    def _sbom(self, name, packages):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"packages": packages}, f)
        return path

    def _run(self, *argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        code = 0
        with mock.patch.object(sys, "argv", ["sbom_diff.py", *argv]), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                sbom_diff.main()
            except SystemExit as exc:
                code = exc.code
        return code, stdout.getvalue(), stderr.getvalue()

    def _read(self):
        with open(self.out, encoding="utf-8") as f:
            return json.load(f)

    def test_current_only_writes_empty_diff(self):
        cur = self._sbom("cur.json", [_pkg("mesa", "25.0.3")])
        code, _, _ = self._run("--current", cur, "--output", self.out)
        self.assertEqual(code, 0)
        data = self._read()
        self.assertEqual(set(data), {"notable", "diff", "has_prev"})
        self.assertFalse(data["has_prev"])
        self.assertEqual(
            data["notable"],
            [{"name": "Mesa", "version": "25.0.3", "prev": None, "changed": False}],
        )
        self.assertEqual(data["diff"]["changed_count"], 0)
        self.assertEqual(data["diff"]["added"], [])

    def test_current_and_previous_produce_diff(self):
        cur = self._sbom("cur.json", [
            _pkg("mesa", "25.0.3"), _pkg("gum", "0.14.0"),
        ])
        prev = self._sbom("prev.json", [
            _pkg("mesa", "25.0.1"), _pkg("podman", "5.0.0"),
        ])
        code, _, _ = self._run(
            "--current", cur, "--previous", prev, "--output", self.out
        )
        self.assertEqual(code, 0)
        data = self._read()
        self.assertTrue(data["has_prev"])
        mesa = next(n for n in data["notable"] if n["name"] == "Mesa")
        self.assertEqual(mesa["prev"], "25.0.1")
        self.assertTrue(mesa["changed"])
        diff = data["diff"]
        self.assertEqual(diff["added"], [{"name": "gum", "version": "0.14.0"}])
        self.assertEqual(diff["removed"], [{"name": "podman", "version": "5.0.0"}])
        self.assertEqual(
            diff["changed"], [{"name": "mesa", "prev": "25.0.1", "curr": "25.0.3"}]
        )
        self.assertEqual(
            (diff["changed_count"], diff["added_count"], diff["removed_count"]),
            (1, 1, 1),
        )

    def test_missing_previous_file_is_skipped(self):
        cur = self._sbom("cur.json", [_pkg("mesa", "25.0.3")])
        code, stdout, _ = self._run(
            "--current", cur,
            "--previous", os.path.join(self.tmp.name, "absent.json"),
            "--output", self.out,
        )
        self.assertEqual(code, 0)
        self.assertFalse(self._read()["has_prev"])
        self.assertIn("No previous SBOM", stdout)

    def test_missing_current_exits_with_error(self):
        code, _, stderr = self._run(
            "--current", os.path.join(self.tmp.name, "absent.json"),
            "--output", self.out,
        )
        self.assertEqual(code, 1)
        self.assertIn("current SBOM not found", stderr)
        self.assertFalse(os.path.exists(self.out))

    def test_malformed_current_raises_and_writes_nothing(self):
        bad = os.path.join(self.tmp.name, "bad.json")
        Path(bad).write_text("{oops", encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            self._run("--current", bad, "--output", self.out)
        self.assertFalse(os.path.exists(self.out))

    def test_missing_required_args_exit_nonzero(self):
        code, _, _ = self._run("--output", self.out)
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
