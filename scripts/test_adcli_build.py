#!/usr/bin/env python3
"""Keep adcli's configure-time `rev` provider in its build environment."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADCLI = ROOT / "elements/bluefin/adcli.bst"
REV_PROVIDER = "freedesktop-sdk.bst:components/util-linux.bst"


def build_dependencies(element: str) -> list[str]:
    lines = element.splitlines()
    start = lines.index("build-depends:") + 1
    dependencies = []
    for line in lines[start:]:
        if line.startswith("- "):
            dependencies.append(line[2:])
        elif line.startswith("#") or not line.strip():
            continue
        else:
            break
    return dependencies


def has_rev_provider_as_build_dependency(element: str) -> bool:
    return REV_PROVIDER in build_dependencies(element)


class AdcliBuildTests(unittest.TestCase):
    def test_util_linux_is_a_build_dependency(self):
        element = ADCLI.read_text(encoding="utf-8")
        self.assertTrue(has_rev_provider_as_build_dependency(element))

    def test_runtime_dependency_does_not_satisfy_build_dependency(self):
        element = (
            "kind: autotools\n"
            "build-depends:\n"
            "- freedesktop-sdk.bst:public-stacks/buildsystem-autotools.bst\n"
            "depends:\n"
            f"- {REV_PROVIDER}\n"
        )
        self.assertFalse(has_rev_provider_as_build_dependency(element))


if __name__ == "__main__":
    unittest.main()
