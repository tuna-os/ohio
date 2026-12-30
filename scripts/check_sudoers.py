#!/usr/bin/env python3
"""Fail if the image's sudoers lets anyone run a command without a password."""

import argparse
import re
import sys
from pathlib import Path

PASSWORDLESS = re.compile(r"\bNOPASSWD\b|!\s*authenticate\b")


def passwordless_rules(root):
    etc = Path(root) / "etc"
    for path in [etc / "sudoers", *sorted((etc / "sudoers.d").glob("*"))]:
        if not path.is_file():
            continue
        for line in path.read_text().replace("\\\n", "").splitlines():
            line = line.strip()
            # "#1000 ALL=..." is a rule for a uid, not a comment.
            if line.startswith("#") and not re.match(r"#\d", line):
                continue
            if PASSWORDLESS.search(line):
                yield f"{path.relative_to(root)}: {line}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    rules = list(passwordless_rules(parser.parse_args().root))
    for rule in rules:
        print(f"FATAL: passwordless sudo rule in {rule}", file=sys.stderr)
    return 1 if rules else 0


if __name__ == "__main__":
    sys.exit(main())
