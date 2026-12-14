#!/usr/bin/env python3
"""List the elements whose patches a pull request could break.

A patch that no longer applies only fails when BuildStream stages the
element's sources. `bst show` stages the junctions, so a junction's own patch
queue is checked on every pull request, but a patch queue that a junction
patch adds inside the junction is not: patches/gnome-build-meta/0108 gives
gnome-build-meta's core-deps/oo7-pam.bst a patch queue, and it broke twice
when the junction moved oo7 (#128, #143), each time in the nightly build.

validate.yml pipes a pull request's changed files into this script and runs
`bst source fetch` on what it prints, which applies each listed element's
patches. An element is listed when its .bst file or one of its patch paths
changed, and every element a junction patch gives patches is listed when that
junction or its patch queue changed. Without changed files on stdin (or with
--all) every element is listed.

    gh pr diff N --name-only | scripts/patched_sources.py
    scripts/patched_sources.py --all
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
ELEMENTS = ROOT / "elements"

# The junctions whose patch queues may add patches to the elements inside
# them, and the queue each one applies.
JUNCTIONS = {
    "gnome-build-meta.bst": "patches/gnome-build-meta",
    "freedesktop-sdk.bst": "patches/freedesktop-sdk-dakota",
}

# Elements not fetched, and why. The kernels' git sources are several
# gigabytes, more than the validate job's disk and time allow; their patches
# are applied by the build of every kernel bump.
SKIP = {
    "core/linux-fdsdk.bst": "kernel source is too large for the validate job",
    "core/linux-ogc.bst": "kernel source is too large for the validate job",
}

PATCH_SOURCE = re.compile(r"^\s*-\s*kind:\s*(patch|patch_queue)\s*$")
PATH_KEY = re.compile(r"^\s*path:\s*(\S+)\s*$")
NEW_FILE = re.compile(r"^\+\+\+ b/(elements/\S+\.bst)$")


@dataclass(frozen=True)
class Patched:
    element: str
    # Repository paths whose change can break the element's patches.
    triggers: tuple[str, ...]


def patch_paths(text: str) -> list[str] | None:
    """The paths of the element's patch sources, or None if it has none."""
    lines = text.splitlines()
    paths: list[str] = []
    found = False
    for i, line in enumerate(lines):
        if not PATCH_SOURCE.match(line):
            continue
        found = True
        indent = len(line) - len(line.lstrip(" -"))
        for following in lines[i + 1:]:
            stripped = following.strip()
            if not stripped:
                continue
            if stripped.startswith("- ") or len(following) - len(following.lstrip()) < indent:
                break
            match = PATH_KEY.match(following)
            if match:
                paths.append(match[1])
                break
    return paths if found else None


def junction_patched(junction: str, queue: Path) -> list[str]:
    """Elements inside the junction to which its patch queue adds patches."""
    found: list[str] = []
    for patch in sorted(queue.glob("*.patch")):
        current = None
        for line in patch.read_text().splitlines():
            match = NEW_FILE.match(line)
            if match:
                current = match[1].removeprefix("elements/")
            elif line.startswith("diff --git "):
                current = None
            elif current and line.startswith("+") and PATCH_SOURCE.match(line[1:]):
                element = f"{junction}:{current}"
                if element not in found:
                    found.append(element)
    return found


def discover(root: Path = ROOT) -> list[Patched]:
    patched: list[Patched] = []
    for path in sorted((root / "elements").rglob("*.bst")):
        name = path.relative_to(root / "elements").as_posix()
        text = path.read_text()
        if name in JUNCTIONS or name in SKIP or re.search(r"^kind:\s*junction\s*$", text, re.M):
            continue
        paths = patch_paths(text)
        if paths is not None:
            patched.append(Patched(name, (f"elements/{name}", *paths)))
    for junction, queue in JUNCTIONS.items():
        for element in junction_patched(junction, root / queue):
            patched.append(Patched(element, (f"elements/{junction}", queue)))
    return patched


def touches(changed: str, trigger: str) -> bool:
    return changed == trigger or changed.startswith(trigger.rstrip("/") + "/")


def select(patched: list[Patched], changed: list[str] | None) -> list[str]:
    if changed is None:
        return [p.element for p in patched]
    return [p.element for p in patched
            if any(touches(c, t) for c in changed for t in p.triggers)]


def main(argv: list[str]) -> int:
    changed = None
    if "--all" not in argv and not sys.stdin.isatty():
        changed = [line.strip() for line in sys.stdin if line.strip()]
    for element in select(discover(), changed):
        print(element)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
