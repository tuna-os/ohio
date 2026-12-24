#!/usr/bin/env python3
"""Merge a projectbluefin/dakota commit into the checked-out branch.

    merge_dakota.py <commit>

merge-dakota.yml runs this every day. It commits the merge only when every
conflict falls under a rule that needs no judgement:

- A file Ohio deleted stays deleted.
- A conflict in an element where both sides changed only source pins (ref,
  url, version, checksum) takes Dakota's: that combination is the one Dakota
  built, and its public cache holds the result. A pin of the same element that
  only Ohio moved goes back to Dakota's too, or git would silently join
  Dakota's source with Ohio's version of it.

Ohio's side always wins in PROTECTED, also where git sees no conflict: another
project's commit must not change Ohio's workflows, signing or agent rules
without a person reading it. The report lists what was left out.

Exit status: 0 merged or already up to date, 3 a person must resolve the
listed files (nothing is committed, and the working tree is restored).
"""

import re
import subprocess
import sys
from pathlib import Path

NEEDS_PERSON = 3
PROTECTED = (
    ".github", ".agents", "AGENTS.md", "CLAUDE.md", "SECURITY.md",
    "files/boot-keys", "files/tuna/signing",
)
CONFLICT = re.compile(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", re.S)
PIN = re.compile(
    r"(-\s+)?(ref|url|version|sha|sha256sum|filename|[a-z-]*version):\s+\S+")


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], check=check, capture_output=True, text=True)


def lines(*args: str) -> list[str]:
    return [item for item in git(*args).stdout.split("\0") if item]


def only_pins(side: str) -> bool:
    rows = [row.strip() for row in side.splitlines()]
    return bool(rows) and all(PIN.fullmatch(row) for row in rows)


def keys(side: str) -> list[str]:
    return [row.split(":", 1)[0].strip(" -") for row in side.splitlines()]


def take_pins(text: str) -> str | None:
    """`text` with Dakota's pins, or None if a conflict is about more than pins."""
    conflicts = CONFLICT.findall(text)
    if not conflicts or not all(
            only_pins(ours) and only_pins(theirs) and keys(ours) == keys(theirs)
            for ours, theirs in conflicts):
        return None
    return CONFLICT.sub(lambda match: match[2], text)


def whole_pins(text: str, dakota: str) -> str | None:
    """`text` with each pin Ohio moved alone put back to Dakota's, or None if
    it is not clear which line replaces which."""
    here = [row for row in text.splitlines() if PIN.fullmatch(row.strip())]
    there = [row for row in dakota.splitlines() if PIN.fullmatch(row.strip())]
    missing = [row for row in there if row not in here]
    for row in missing:
        key = keys(row)
        ohio = [other for other in here if other not in there and keys(other) == key]
        if len(ohio) != 1 or [keys(other) for other in missing].count(key) != 1 \
                or text.splitlines().count(ohio[0]) != 1:
            return None
        text = text.replace(ohio[0] + "\n", row + "\n")
    return text


def protect(before: str) -> list[str]:
    """Put Ohio's side of PROTECTED back. Returns the files Dakota had changed."""
    changed = lines("diff", "--name-only", "--no-renames", "-z", before, "--", *PROTECTED)
    for path in changed:
        if git("cat-file", "-e", f"{before}:{path}", check=False).returncode == 0:
            git("checkout", before, "--", path)
        else:
            git("rm", "-qf", "--", path)
    return changed


def resolve(before: str) -> tuple[list[str], list[str]]:
    """Apply the rules. Returns (elements that took Dakota's pins, files left)."""
    pinned, left = [], []
    for path in lines("diff", "--name-only", "--diff-filter=U", "-z"):
        if git("cat-file", "-e", f"{before}:{path}", check=False).returncode != 0 \
                and git("ls-files", "-u", "--", path).stdout.count("\n") == 2:
            # Only the base and Dakota have it: Ohio deleted it.
            git("rm", "-qf", "--", path)
            continue
        text = None
        if path.startswith("elements/") and Path(path).is_file():
            text = take_pins(Path(path).read_text())
            if text is not None:
                text = whole_pins(text, git("show", f"MERGE_HEAD:{path}").stdout)
        if text is None:
            left.append(path)
            continue
        Path(path).write_text(text)
        git("add", "--", path)
        pinned.append(path)
    return pinned, left


def section(title: str, paths: list[str]) -> str:
    return "\n".join([f"\n**{title}**\n", *(f"- `{path}`" for path in paths)]) + "\n" if paths else ""


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not re.fullmatch(r"[0-9a-f]{40}", argv[1]):
        print("usage: merge_dakota.py <40-character commit>", file=sys.stderr)
        return 2
    commit = argv[1]
    before = git("rev-parse", "HEAD").stdout.strip()
    if git("merge-base", "--is-ancestor", commit, before, check=False).returncode == 0:
        print("Already up to date.")
        return 0
    count = git("rev-list", "--count", "--no-merges", f"{before}..{commit}").stdout.strip()
    merge = git("merge", "--no-commit", "--no-ff", commit, check=False)
    if git("rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode != 0:
        print(merge.stdout + merge.stderr, file=sys.stderr)
        return 1
    protected = protect(before)
    pinned, left = resolve(before)
    print(f"Merges `projectbluefin/dakota` at `{commit[:12]}` ({count} commits).")
    print(section("Left as Ohio has them; read Dakota's change and port what applies", protected), end="")
    print(section("Both sides moved these pins; Dakota's taken", pinned), end="")
    print(section("Needs a person", left), end="")
    if left:
        git("merge", "--abort")
        return NEEDS_PERSON
    git("commit", "-q", "-m", f"chore(deps): merge projectbluefin/dakota ({commit[:12]})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
