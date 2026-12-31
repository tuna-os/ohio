#!/usr/bin/env python3
"""Ja and zh text gets its own Noto CJK family, not the Korean one (#585).

testdata/noto-cjk/generate-config.sh is gnome-build-meta's
files/noto-cjk/generate-config.sh, unpatched, at the pinned junction ref.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "files/noto-cjk/generate-config.sh"
FIXTURE = ROOT / "scripts/testdata/noto-cjk/generate-config.sh"
QUEUE = ROOT / "patches/gnome-build-meta"
ADWAITA = ROOT / "files/tuna/integration/56-ohio-adwaita-fonts.conf"
PROOF = ROOT / "scripts/system-proof.sh"

REGIONS = {"ja": "JP", "ko": "KR", "zh-cn": "SC", "zh-tw": "TC", "zh-hk": "HK"}
FAMILIES = {"sans-serif": "Sans", "serif": "Serif", "monospace": "Sans Mono"}
# fontconfig's stock fonts.conf rewrites "sans" before it includes conf.d.
CONFIG = """<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <match target="pattern">
    <test qual="any" name="family"><string>sans</string></test>
    <edit name="family" mode="assign" binding="same"><string>sans-serif</string></edit>
  </match>
  <include>{adwaita}</include>
  <include>{noto}</include>
</fontconfig>
"""


def patched_config(tmp: Path) -> str:
    """What the patched generator writes to 65-noto-cjk.conf."""
    script = tmp / SCRIPT
    script.parent.mkdir(parents=True)
    shutil.copy(FIXTURE, script)
    for patch in sorted(QUEUE.glob("*.patch")):
        if f"+++ b/{SCRIPT}\n" in patch.read_text():
            subprocess.run(["git", "apply", str(patch)], cwd=tmp, check=True,
                           env={**os.environ, "GIT_CEILING_DIRECTORIES": str(tmp.parent)})
    return subprocess.run(["bash", str(script)], capture_output=True, text=True, check=True).stdout


class GeneratorTests(unittest.TestCase):
    def setUp(self) -> None:
        if not shutil.which("fc-pattern"):
            if os.environ.get("OHIO_GTK_TESTS") == "required":
                self.fail("fc-pattern is not installed")
            self.skipTest("fc-pattern is not installed")

    def test_each_language_and_generic_asks_for_its_family(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            tmp = Path(name)
            noto = tmp / "65-noto-cjk.conf"
            noto.write_text(patched_config(tmp))
            config = tmp / "fonts.conf"
            config.write_text(CONFIG.format(adwaita=ADWAITA, noto=noto))
            for lang, region in REGIONS.items():
                for generic, kind in FAMILIES.items():
                    with self.subTest(lang=lang, generic=generic):
                        families = subprocess.run(
                            ["fc-pattern", "-c", "-f", "%{family}", f"{generic}:lang={lang}"],
                            env={**os.environ, "FONTCONFIG_FILE": str(config)},
                            capture_output=True, text=True, check=True,
                        ).stdout.split(",")
                        self.assertEqual(
                            [f for f in families if f.startswith("Noto")],
                            [f"Noto {kind} CJK {region}"])


class ProofTests(unittest.TestCase):
    """The CJK part of system-proof.sh's Fonts section, run against stubs."""

    def prove(self, *, fixed: bool, optional: bool = False, answer: str | None = None) -> str:
        text = PROOF.read_text()
        start = text.index("# CJK fonts (#585)")
        section = text[start:text.index('echo "Tuna dock"')]
        with tempfile.TemporaryDirectory() as name:
            conf = Path(name) / "65-noto-cjk.conf"
            conf.write_text(f"<string>Noto Sans CJK {'JP' if fixed else 'JA'}</string>\n")
            # A stub fc-match that answers with the right family, or `answer`.
            stub = (
                'fc-match() {\n'
                '    [ -z "$ANSWER" ] || { printf %s "$ANSWER"; return; }\n'
                '    local kind region\n'
                '    case ${3%%:*} in sans-serif) kind=Sans ;; serif) kind=Serif ;; *) kind="Sans Mono" ;; esac\n'
                '    case ${3##*=} in ja) region=JP ;; zh-cn) region=SC ;; zh-tw) region=TC ;; *) region=HK ;; esac\n'
                '    printf "Noto %s CJK %s" "$kind" "$region"\n'
                '}\n'
            )
            script = (
                'fails=0\nok() { echo "  ok: $*"; }\n'
                'fail() { echo "  FAIL: $*"; fails=$((fails + 1)); }\n'
                + stub
                + section.replace("/etc/fonts/conf.d/65-noto-cjk.conf", str(conf))
                + 'echo "fails=$fails"\n'
            )
            env = {"PATH": "/usr/bin:/bin", "ANSWER": answer or ""}
            if optional:
                env["OHIO_SYSTEM_PROOF"] = "optional"
            r = subprocess.run(["bash", "-uc", script], env=env, capture_output=True, text=True, timeout=60)
            return r.stdout + r.stderr

    def test_right_families_pass(self) -> None:
        output = self.prove(fixed=True)
        self.assertIn("fails=0", output)
        self.assertEqual(output.count("  ok: "), 12)

    def test_korean_forms_fail(self) -> None:
        self.assertIn("fails=12", self.prove(fixed=True, answer="Noto Sans CJK KR"))

    def test_payload_without_the_fix(self) -> None:
        output = self.prove(fixed=False, optional=True, answer="Noto Sans CJK KR")
        self.assertIn("fails=0", output)
        self.assertIn("skipped", output)
        # An image that must have the fix cannot skip the check.
        self.assertIn("fails=12", self.prove(fixed=False, answer="Noto Sans CJK KR"))


if __name__ == "__main__":
    unittest.main()
