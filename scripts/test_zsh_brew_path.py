#!/usr/bin/env python3
"""Zsh must append Homebrew to PATH, behind the system tools (#588)."""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/common/0016-zshrc-append-brew-path.patch"
ELEMENT = ROOT / "elements/bluefin/common.bst"
PREFIX = "/home/linuxbrew/.linuxbrew"


class ZshBrewPathTests(unittest.TestCase):
    def test_common_applies_the_patch(self) -> None:
        self.assertIn(f"path: {PATCH.relative_to(ROOT)}", ELEMENT.read_text())

    def test_system_tools_stay_ahead_of_brew(self) -> None:
        # Run the lines the patch adds, against a fake brew. They are plain
        # POSIX shell, so bash stands in where zsh is not installed.
        added = "\n".join(
            line[1:].strip()
            for line in PATCH.read_text().splitlines()
            if line.startswith("+") and not line.startswith("+++")
        )
        shell = shutil.which("zsh") or shutil.which("bash")
        with tempfile.TemporaryDirectory() as prefix:
            brew = Path(prefix, "bin/brew")
            brew.parent.mkdir()
            # What `brew shellenv` prints on Linux, cut to the lines that matter.
            brew.write_text(
                "#!/bin/sh\n"
                "cat <<'OUT'\n"
                f'export HOMEBREW_PREFIX="{prefix}";\n'
                f'export PATH="{prefix}/bin:{prefix}/sbin${{PATH+:$PATH}}";\n'
                f'export INFOPATH="{prefix}/share/info:${{INFOPATH:-}}";\n'
                "OUT\n"
            )
            brew.chmod(0o755)
            result = subprocess.run(
                [shell, "-c", added.replace(PREFIX, prefix)
                 + '\nprintf "%s\\n" "$PATH" "$HOMEBREW_PREFIX"'],
                env={"PATH": os.defpath},
                capture_output=True,
                text=True,
                check=True,
                timeout=10,
            )
        self.assertEqual(
            result.stdout.splitlines(),
            [f"{os.defpath}:{prefix}/bin:{prefix}/sbin", prefix],
        )


if __name__ == "__main__":
    unittest.main()
