#!/usr/bin/env python3
"""Check that visible Tuna and Ohio launchers in a rootfs have full-colour icons.

The image-side counterpart of tuna-desktop's scripts/check-launcher-icons,
limited to Tuna's and Ohio's own launchers: other projects' launchers are not
Ohio's to judge. Ohio's own must also find their icon in hicolor, whatever its
name.
"""
from __future__ import annotations

import argparse
import configparser
from pathlib import Path
import sys

TUNA_PREFIXES = ("org.tuna.", "org.tunaos.")
# Launchers Ohio's own elements install under the inherited Dakota IDs.
OHIO_PREFIXES = ("org.projectbluefin.dakota.", "io.projectbluefin.dakota.")


def check(root: Path) -> list[str]:
    errors: list[str] = []
    checked = 0
    for path in sorted((root / "usr/share/applications").glob("*.desktop")):
        if not path.name.startswith(TUNA_PREFIXES + OHIO_PREFIXES):
            continue
        parser = configparser.ConfigParser(
            interpolation=None, strict=False, delimiters=("=",), comment_prefixes=("#",)
        )
        parser.read_string(path.read_text(encoding="utf-8"), source=str(path))
        entry = parser["Desktop Entry"]
        if entry.get("NoDisplay", "").strip() == "true":
            continue
        checked += path.name.startswith(TUNA_PREFIXES)
        icon = entry.get("Icon", "").strip()
        if not icon:
            errors.append(f"{path.name}: no Icon")
        elif icon.endswith("-symbolic"):
            errors.append(f"{path.name}: symbolic icon {icon}")
        elif (
            path.name.startswith(OHIO_PREFIXES) or icon.startswith(TUNA_PREFIXES)
        ) and not any(
            (root / "usr/share/icons/hicolor").glob(f"*/apps/{icon}.*")
        ):
            errors.append(f"{path.name}: icon {icon} is not in hicolor")
    if not checked:
        errors.append("no visible Tuna launchers found in usr/share/applications")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="rootfs to check")
    errors = check(parser.parse_args().root)
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
