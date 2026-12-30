"""LocalSearch's extractor modules must be able to load in the image."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "scripts/check_extract_modules.py"
MODULES = "usr/lib/x86_64-linux-gnu/localsearch-3.0/extract-modules"


class CheckTests(unittest.TestCase):
    def check(self, *modules, ldd_output="", ldd_status=0):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in modules:
                path = root / MODULES / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            ldd = root / "ldd"
            ldd.write_text(
                f"#!/bin/sh\ncat <<'EOF'\n{ldd_output}\nEOF\nexit {ldd_status}\n"
            )
            ldd.chmod(0o755)
            return subprocess.run(
                [sys.executable, str(CHECK), "--root", tmp, "--ldd", str(ldd)],
                capture_output=True,
                text=True,
            )

    def test_passes_when_every_library_resolves(self):
        result = self.check(
            "libextract-mediainfo.so",
            ldd_output="\tlibzen.so.0 => /usr/lib/libzen.so.0 (0x1)",
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_fails_on_a_missing_library(self):
        result = self.check(
            "libextract-mediainfo.so",
            ldd_output="\tlibmediainfo.so.0 => not found",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("libextract-mediainfo.so", result.stderr)
        self.assertIn("libmediainfo.so.0", result.stderr)

    def test_fails_when_ldd_fails(self):
        result = self.check("libextract-mp3.so", ldd_status=1)
        self.assertEqual(result.returncode, 1)

    def test_fails_when_there_are_no_modules(self):
        result = self.check()
        self.assertEqual(result.returncode, 1)


class WiringTests(unittest.TestCase):
    def test_image_lint_runs_the_check(self):
        justfile = (ROOT / "Justfile").read_text()
        lint = justfile.split("\nlint:\n", 1)[1].split("\n# ──", 1)[0]
        self.assertIn("check_extract_modules.py", lint)

    def test_junction_makes_libmediainfo_a_runtime_dependency(self):
        patches = [
            p.read_text()
            for p in (ROOT / "patches/gnome-build-meta").glob("*.patch")
        ]
        added = "+- core-deps/libmediainfo.bst\n"
        self.assertTrue(
            any(
                "a/elements/core-deps/localsearch.bst" in p and added in p
                for p in patches
            )
        )


if __name__ == "__main__":
    unittest.main()
