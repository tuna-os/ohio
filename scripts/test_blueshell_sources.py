"""Offline coverage for files/scripts/generate_blueshell_sources.py."""

import importlib.util
import io
import json
from pathlib import Path
import re
import tarfile
import unittest
from unittest import mock

REPOSITORY = Path(__file__).resolve().parents[1]
COMMIT = "a" * 40
ZON = '.{\n    .name = .blueshell,\n    .version = "1.4.2",\n    .minimum_zig_version = "0.16.0",\n}\n'


def load():
    spec = importlib.util.spec_from_file_location(
        "generate_blueshell_sources", REPOSITORY / "files/scripts/generate_blueshell_sources.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def release(version, sha="e" * 64):
    return {f"{arch}-linux": {
        "tarball": f"https://ziglang.org/download/{version}/zig-{arch}-linux-{version}.tar.xz",
        "shasum": sha if arch == "x86_64" else "d" * 64} for arch in ("x86_64", "aarch64")}


def archive(files):
    """A tarball holding files under the blueshell-<commit>/ prefix."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, text in files.items():
            data = text.encode()
            info = tarfile.TarInfo(f"blueshell-{COMMIT}/{name}")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class ZigPinTests(unittest.TestCase):
    def setUp(self):
        self.gen = load()

    def test_zig_follows_the_newest_patch_of_the_minimum_minor(self):
        index = {"master": {}, "0.16.0": release("0.16.0"), "0.16.3": release("0.16.3"),
                 "0.17.0": release("0.17.0")}
        version, shas = self.gen.zig_pins("0.16.0", index)
        self.assertEqual(version, "0.16.3")
        self.assertEqual(shas, {"x86_64": "e" * 64, "aarch64": "d" * 64})

    def test_an_arch_entry_that_is_not_ziglangs_is_refused(self):
        for field, value in (("tarball", "https://evil.invalid/zig.tar.xz"), ("shasum", "not-a-sha")):
            index = {"0.16.0": release("0.16.0")}
            index["0.16.0"]["aarch64-linux"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.gen.zig_pins("0.16.0", index)

    def test_a_minimum_with_no_release_is_refused(self):
        with self.assertRaises(ValueError):
            self.gen.zig_pins("0.19.0", {"0.16.0": release("0.16.0")})

    def test_both_arches_move_in_the_element(self):
        text = (REPOSITORY / "elements/tuna/blueshell-zig.bst").read_text()
        updated = self.gen.pin_zig(text, "9.8.7", {"x86_64": "f" * 64, "aarch64": "c" * 64})
        self.assertIn("url: ziglang:download/9.8.7/zig-x86_64-linux-9.8.7.tar.xz\n      ref: " + "f" * 64, updated)
        self.assertIn("url: ziglang:download/9.8.7/zig-aarch64-linux-9.8.7.tar.xz\n      ref: " + "c" * 64, updated)
        self.assertNotIn("0.16.0/zig", updated)

    def test_an_element_missing_an_arch_is_refused(self):
        text = (REPOSITORY / "elements/tuna/blueshell-zig.bst").read_text()
        only_x86 = re.sub(r'(?s)  - arch == "aarch64":.*?\n\n', "\n", text, count=1)
        self.assertNotIn("aarch64-linux", only_x86)
        with self.assertRaises(ValueError):
            self.gen.pin_zig(only_x86, "9.8.7", {"x86_64": "f" * 64, "aarch64": "c" * 64})
        with self.assertRaises(ValueError):
            self.gen.pin_zig("kind: manual\n", "9.8.7", {"x86_64": "f" * 64, "aarch64": "c" * 64})


class CommitMetadataTests(unittest.TestCase):
    def setUp(self):
        self.gen = load()

    def metadata(self, files):
        data = archive(files)

        def download(url, out=None):
            self.assertEqual(url, self.gen.ARCHIVE_URL.format(commit=COMMIT))
            out.write(data)
            return "9" * 64

        with mock.patch.object(self.gen.ghostty, "download", side_effect=download):
            return self.gen.commit_metadata(COMMIT)

    def test_reads_version_minimum_zig_and_graph_from_the_archive(self):
        graph = {"pkg": {"url": "https://example.invalid/pkg.tar.gz"}}
        sha, version, minimum, parsed = self.metadata(
            {"build.zig.zon": ZON, "build.zig.zon.json": json.dumps(graph)})
        self.assertEqual((sha, version, minimum, parsed), ("9" * 64, "1.4.2", "0.16.0", graph))

    def test_a_zon_without_version_or_minimum_zig_is_refused(self):
        for zon in ('.{ .minimum_zig_version = "0.16.0" }', '.{\n    .version = "1.0.0",\n}'):
            with self.subTest(zon=zon), self.assertRaises(ValueError):
                self.metadata({"build.zig.zon": zon, "build.zig.zon.json": "{}"})


class MainTests(unittest.TestCase):
    def test_a_commit_that_is_not_a_full_sha_is_refused_before_any_download(self):
        gen = load()
        for argv in (["x"], ["x", "main"], ["x", COMMIT[:12]], ["x", COMMIT, "extra"]):
            with self.subTest(argv=argv), mock.patch.object(gen.ghostty, "download") as download, \
                    mock.patch("sys.stderr", new_callable=io.StringIO):
                self.assertEqual(gen.main(argv), 2)
                download.assert_not_called()


if __name__ == "__main__":
    unittest.main()
