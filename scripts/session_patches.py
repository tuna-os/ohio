#!/usr/bin/env python3
"""Keep Ohio's session restore and passkey patches equal to Tuna Desktop's.

tuna-desktop owns them (patches/gtk-session-restore and
patches/xdg-desktop-portal-save-restore) and proves them there; Ohio builds
the image's GTK and portal with copies. A copy may differ from its original
in one thing: an "Upstream-Status:" paragraph in the commit message
(docs/patches.md). This compares them with the tuna-desktop commit that
tuna/tuna-desktop.bst pins, so moving the pin past a patch change fails until
the change is copied here.

    scripts/session_patches.py [--tuna-desktop DIR]

Without DIR it fetches the pinned commit's patches from GitHub.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ELEMENT = ROOT / "elements/tuna/tuna-desktop.bst"
URL = "https://github.com/tuna-os/tuna-desktop.git"

# Ohio's queue, tuna-desktop's, and Ohio's own patches at the front of the queue.
QUEUES = (
    ("patches/gtk", "patches/gtk-session-restore", 1),
    ("patches/xdg-desktop-portal", "patches/xdg-desktop-portal-save-restore", 0),
    ("patches/credentialsd", "patches/credentialsd", 1),
)

STATUS = re.compile(r"^Upstream-Status: .*\n(?:.+\n)*\n", re.M)


def without_status(text: str) -> str:
    """The patch without the status paragraph of its commit message."""
    head, separator, rest = text.partition("\n---\n")
    return STATUS.sub("", head + "\n", count=1).rstrip("\n") + separator + rest


def pinned_commit(element: str) -> str:
    match = re.search(r"url: github:tuna-os/tuna-desktop\.git\n(?:  .*\n)*?  ref: \S*-g([0-9a-f]{40})\n", element)
    if not match:
        raise SystemExit(f"no tuna-desktop ref in {ELEMENT.relative_to(ROOT)}")
    return match[1]


def differences(ohio: Path, tuna: Path, own: int) -> list[str]:
    """Why Ohio's queue is not `own` patches followed by tuna's."""
    copies = sorted(ohio.glob("*.patch"))[own:]
    originals = sorted(tuna.glob("*.patch"))
    if not originals:
        return [f"tuna-desktop has no patches in {tuna.name}"]
    names = {path.name[5:]: path for path in copies}
    problems = []
    for original in originals:
        copy = names.pop(original.name[5:], None)
        if copy is None:
            problems.append(f"{ohio.name}: {original.name} is missing")
        elif without_status(copy.read_text()) != without_status(original.read_text()):
            problems.append(f"{ohio.name}: {copy.name} differs from tuna-desktop's {original.name}")
    problems += [f"{ohio.name}: tuna-desktop has no {path.name}" for path in names.values()]
    if not problems and [p.name[5:] for p in copies] != [p.name[5:] for p in originals]:
        problems.append(f"{ohio.name}: the patches are in another order")
    return problems


def fetch(commit: str, directory: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(directory), *args], check=True)

    git("init", "-q")
    git("sparse-checkout", "set", "--no-cone", *(f"/{tuna}/" for _, tuna, _ in QUEUES))
    git("fetch", "-q", "--depth", "1", "--filter=blob:none", URL, commit)
    # The filter needs a remote to fetch the checked-out files from.
    git("remote", "add", "origin", URL)
    git("config", "remote.origin.promisor", "true")
    git("config", "remote.origin.partialclonefilter", "blob:none")
    git("checkout", "-q", "FETCH_HEAD")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tuna-desktop", type=Path, help="a checkout to compare with")
    args = parser.parse_args()
    commit = pinned_commit(ELEMENT.read_text())
    with tempfile.TemporaryDirectory() as scratch:
        tuna = args.tuna_desktop or Path(scratch)
        if args.tuna_desktop is None:
            fetch(commit, tuna)
        problems = [p for ohio, theirs, own in QUEUES
                    for p in differences(ROOT / ohio, tuna / theirs, own)]
    if problems:
        print("\n".join(problems), file=sys.stderr)
        print(f"Copy the patches from tuna-desktop {commit[:12]}, keep each Upstream-Status "
              "paragraph, and change a patch in tuna-desktop first.", file=sys.stderr)
        return 1
    print(f"The session restore patches match tuna-desktop {commit[:12]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
