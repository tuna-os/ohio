#!/usr/bin/env python3
"""Unit coverage for .github/scripts/sbom_diff.py.

The release card and release notes are built from the versions.json this
module writes. These tests drive the version normalisation, SBOM loading,
notable extraction, diff and CLI entry point with synthetic SPDX documents.
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY / ".github/scripts"))

import sbom_diff  # noqa: E402

SHA = "965cd7b99b04faf55819606178a5e8233cfd8b9e"


def pkg(name, version, spdxid=None):
    return {
        "name": name,
        "versionInfo": version,
        "SPDXID": spdxid or f"SPDXRef-{name}",
    }


def write_sbom(directory, name, packages):
    path = Path(directory) / name
    path.write_text(json.dumps({"packages": packages}), encoding="utf-8")
    return str(path)


class VersionHelpers(unittest.TestCase):
    def test_clean_version_empty_values(self):
        self.assertIsNone(sbom_diff.clean_version(None))
        self.assertIsNone(sbom_diff.clean_version(""))

    def test_clean_version_semver_is_kept(self):
        self.assertEqual(sbom_diff.clean_version(" 1.15.2 "), "1.15.2")

    def test_clean_version_strips_git_describe_suffix(self):
        self.assertEqual(
            sbom_diff.clean_version(f"2.0.0-rc.2-9-g{SHA}"), "2.0.0-rc.2"
        )

    def test_clean_version_bare_sha_is_none(self):
        self.assertIsNone(sbom_diff.clean_version(SHA))

    def test_clean_version_content_hash_is_none(self):
        self.assertIsNone(sbom_diff.clean_version(SHA + "/167"))

    def test_short_sha_only_for_bare_40_char_sha(self):
        self.assertEqual(sbom_diff.short_sha(SHA), SHA[:8])
        self.assertIsNone(sbom_diff.short_sha("1.2.3"))
        self.assertIsNone(sbom_diff.short_sha(None))

    def test_best_version_prefers_semver_then_short_sha(self):
        self.assertEqual(sbom_diff.best_version("1.2.3"), "1.2.3")
        self.assertEqual(sbom_diff.best_version(SHA), SHA[:8])
        self.assertIsNone(sbom_diff.best_version(""))


class LoadPkgMap(unittest.TestCase):
    def load(self, packages):
        with tempfile.TemporaryDirectory() as tmp:
            return sbom_diff.load_pkg_map(write_sbom(tmp, "a.spdx.json", packages))

    def test_semver_replaces_short_sha_duplicate(self):
        got = self.load([pkg("mesa", SHA, "id-sha"), pkg("mesa", "25.1.0", "id-ver")])
        self.assertEqual(got["mesa"], {"ver": "25.1.0", "spdxid": "id-ver"})

    def test_first_entry_kept_when_later_is_not_better(self):
        got = self.load([pkg("mesa", "25.1.0", "first"), pkg("mesa", SHA, "second")])
        self.assertEqual(got["mesa"]["spdxid"], "first")

    def test_version_replaces_missing_version(self):
        got = self.load([pkg("gum", "", "empty"), pkg("gum", SHA, "sha")])
        self.assertEqual(got["gum"], {"ver": SHA[:8], "spdxid": "sha"})

    def test_kernel_prefers_components_linux_entry_with_semver(self):
        got = self.load([
            pkg("linux", "5.4.0", "SPDXRef-other"),
            pkg("linux", SHA, "SPDXRef-components-linux.bst-a"),
            pkg("linux", "6.19.14", "SPDXRef-components-linux.bst-b"),
        ])
        self.assertEqual(got["linux"]["ver"], "6.19.14")
        self.assertIn("components-linux.bst", got["linux"]["spdxid"])

    def test_kernel_falls_back_to_any_linux_entry(self):
        got = self.load([pkg("linux", "6.1.0", "SPDXRef-elsewhere")])
        self.assertEqual(got["linux"]["ver"], "6.1.0")

    def test_no_linux_entry_means_no_kernel_key(self):
        self.assertNotIn("linux", self.load([pkg("mesa", "1.0")]))

    def test_nameless_package_does_not_crash(self):
        got = self.load([{"versionInfo": "1.0"}])
        self.assertEqual(got[""]["ver"], "1.0")

    def test_missing_packages_key_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.json"
            path.write_text("{}", encoding="utf-8")
            self.assertEqual(sbom_diff.load_pkg_map(str(path)), {})


class ExtractNotable(unittest.TestCase):
    def test_only_present_packages_in_declared_order(self):
        curr = {"podman": {"ver": "5.0", "spdxid": "x"}, "linux": {"ver": "6.1", "spdxid": "y"}}
        got = sbom_diff.extract_notable(curr, None)
        self.assertEqual([c["name"] for c in got], ["Kernel", "Podman"])
        self.assertTrue(all(c["prev"] is None and not c["changed"] for c in got))

    def test_changed_chip_carries_previous_version(self):
        curr = {"bootc": {"ver": "2.0", "spdxid": "x"}}
        prev = {"bootc": {"ver": "1.9", "spdxid": "x"}}
        (chip,) = sbom_diff.extract_notable(curr, prev)
        self.assertEqual(chip, {"name": "bootc", "version": "2.0", "prev": "1.9", "changed": True})

    def test_unchanged_and_new_packages_are_not_marked_changed(self):
        curr = {"bootc": {"ver": "2.0", "spdxid": "x"}, "gum": {"ver": "0.1", "spdxid": "x"}}
        prev = {"bootc": {"ver": "2.0", "spdxid": "x"}}
        chips = {c["name"]: c for c in sbom_diff.extract_notable(curr, prev)}
        self.assertFalse(chips["bootc"]["changed"])
        self.assertFalse(chips["gum"]["changed"])

    def test_unknown_version_is_labelled(self):
        (chip,) = sbom_diff.extract_notable({"gum": {"ver": None, "spdxid": "x"}}, None)
        self.assertEqual(chip["version"], "(unknown)")


class DiffSboms(unittest.TestCase):
    def test_added_removed_changed_are_sorted_and_counted(self):
        curr = {
            "b": {"ver": "2", "spdxid": ""},
            "a": {"ver": "1", "spdxid": ""},
            "new": {"ver": None, "spdxid": ""},
            "same": {"ver": "1", "spdxid": ""},
        }
        prev = {
            "b": {"ver": "1", "spdxid": ""},
            "a": {"ver": "1", "spdxid": ""},
            "gone": {"ver": "9", "spdxid": ""},
            "same": {"ver": "1", "spdxid": ""},
        }
        got = sbom_diff.diff_sboms(curr, prev)
        self.assertEqual(got["changed"], [{"name": "b", "prev": "1", "curr": "2"}])
        self.assertEqual(got["added"], [{"name": "new", "version": "(unknown)"}])
        self.assertEqual(got["removed"], [{"name": "gone", "version": "9"}])
        self.assertEqual((got["changed_count"], got["added_count"], got["removed_count"]), (1, 1, 1))

    def test_version_losing_or_gaining_a_value_is_not_reported_as_changed(self):
        # Pins current behaviour: a None on either side is skipped, not diffed.
        curr = {"x": {"ver": None, "spdxid": ""}, "y": {"ver": "1", "spdxid": ""}}
        prev = {"x": {"ver": "1", "spdxid": ""}, "y": {"ver": None, "spdxid": ""}}
        self.assertEqual(sbom_diff.diff_sboms(curr, prev)["changed"], [])


class Main(unittest.TestCase):
    def run_main(self, *argv):
        out = io.StringIO()
        err = io.StringIO()
        with mock.patch.object(sys, "argv", ["sbom_diff.py", *argv]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                sbom_diff.main()
                code = 0
            except SystemExit as exc:
                code = exc.code
        return code, err.getvalue()

    def test_current_only_writes_empty_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            cur = write_sbom(tmp, "cur.json", [pkg("bootc", "2.0")])
            out = str(Path(tmp) / "versions.json")
            code, _ = self.run_main("--current", cur, "--output", out)
            data = json.loads(Path(out).read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertFalse(data["has_prev"])
        self.assertEqual(data["diff"]["changed"], [])
        self.assertEqual(data["notable"][0]["name"], "bootc")

    def test_current_and_previous_write_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            cur = write_sbom(tmp, "cur.json", [pkg("bootc", "2.0"), pkg("gum", "0.1")])
            prev = write_sbom(tmp, "prev.json", [pkg("bootc", "1.9")])
            out = str(Path(tmp) / "versions.json")
            code, _ = self.run_main("--current", cur, "--previous", prev, "--output", out)
            data = json.loads(Path(out).read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertTrue(data["has_prev"])
        self.assertEqual(data["diff"]["changed_count"], 1)
        self.assertEqual(data["diff"]["added_count"], 1)
        self.assertTrue(data["notable"][0]["changed"])

    def test_missing_previous_file_is_treated_as_no_previous(self):
        with tempfile.TemporaryDirectory() as tmp:
            cur = write_sbom(tmp, "cur.json", [pkg("bootc", "2.0")])
            out = str(Path(tmp) / "versions.json")
            code, _ = self.run_main(
                "--current", cur, "--previous", str(Path(tmp) / "nope.json"), "--output", out
            )
            data = json.loads(Path(out).read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertFalse(data["has_prev"])

    def test_missing_current_exits_1_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "versions.json"
            code, err = self.run_main("--current", str(Path(tmp) / "nope.json"), "--output", str(out))
            self.assertEqual(code, 1)
            self.assertIn("current SBOM not found", err)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
