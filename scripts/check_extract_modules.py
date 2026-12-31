#!/usr/bin/env python3
"""Fail when a LocalSearch extractor module in an image cannot load.

A module with a missing library only costs metadata: LocalSearch skips it and
indexes the files without title, artist or duration. Run inside the image:

    python3 - --root / < scripts/check_extract_modules.py
"""

from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys


MODULES = "usr/lib*/**/localsearch-3.0/extract-modules/*.so"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("/"))
    parser.add_argument("--ldd", default="ldd")
    args = parser.parse_args()

    modules = sorted(args.root.glob(MODULES))
    if not modules:
        print(f"ERROR: no extractor modules match {MODULES}", file=sys.stderr)
        return 1

    failed = False
    for module in modules:
        result = subprocess.run(
            [args.ldd, str(module)], capture_output=True, text=True
        )
        missing = [
            line.strip() for line in result.stdout.splitlines() if "not found" in line
        ]
        if result.returncode != 0:
            missing.append(f"ldd failed: {result.stderr.strip()}")
        for problem in missing:
            print(f"ERROR: {module}: {problem}", file=sys.stderr)
        failed = failed or bool(missing)

    if not failed:
        print(f"All {len(modules)} extractor modules resolve their libraries.")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
