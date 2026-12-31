#!/usr/bin/env python3
"""Write and publish the changelog of an Ohio image as a GitHub release.

The changes between two images are:
- the notes in changelog.d/ that the newer image's commit added;
- Ohio's feat, fix and perf commits that added no note;
- Tuna Desktop's feat, fix and perf changes between the two commits pinned in
  elements/tuna/tuna-desktop.bst.

`render` needs only the two git histories. `publish` reads the image that a
channel's tag points to and, if that commit has no release yet, creates one.
It changes nothing in the registry, so it is safe to run at any time.
"""

import argparse
import json
import re
import subprocess
import sys

IMAGE = "ghcr.io/tuna-os/ohio"
OHIO_URL = "https://github.com/tuna-os/ohio"
DESKTOP_URL = "https://github.com/tuna-os/tuna-desktop"
PIN = "elements/tuna/tuna-desktop.bst"
NOTE_SECTIONS = [
    ("security-", "Security"),
    ("added-", "New"),
    ("changed-", "Changed"),
    ("fixed-", "Fixed"),
    ("removed-", "Removed"),
]
TYPE_SECTIONS = [("feat", "New"), ("perf", "Faster"), ("fix", "Fixed")]
# Scopes that change nothing on an installed system.
INTERNAL_SCOPES = {
    "bench", "ci", "docs", "lint", "proof", "proofs", "site", "test", "tests",
    "vm", "vm-lane", "website",
}
SUBJECT = re.compile(r"^(?P<type>[a-z]+)(\((?P<scope>[^)]*)\))?!?:\s*(?P<text>.+)$")
FOLD_AFTER = 15
# GitHub refuses a release body over 125,000 characters.
MAX_BODY = 120_000


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def git(repo, *args):
    return run("git", "-C", repo, *args)


def is_ancestor(repo, older, newer):
    return subprocess.run(
        ["git", "-C", repo, "merge-base", "--is-ancestor", older, newer],
        capture_output=True,
    ).returncode == 0


def desktop_pin(ohio, commit):
    """The Tuna Desktop commit that an Ohio commit builds."""
    text = git(ohio, "show", f"{commit}:{PIN}")
    found = re.search(r"^\s*ref:\s*\S*?(?:-g)?([0-9a-f]{40})\s*$", text, re.M)
    if not found:
        raise SystemExit(f"no Tuna Desktop commit in {PIN} at {commit}")
    return found.group(1)


def clean(text):
    """Keep a commit title from mentioning a person."""
    return re.sub(r"(?<![\w`/])@([A-Za-z0-9][\w./-]*)", r"`@\1`", text.strip())


def changes(repo, previous, new):
    """(sha, title, pull request number) for each change on the branch.

    Follows the first parent, so a merged pull request counts once, under its
    own title.
    """
    log = git(repo, "log", "--first-parent", "--format=%H%x00%s%x00%b%x01",
              f"{previous}..{new}")
    for record in log.split("\x01"):
        if not record.strip():
            continue
        sha, subject, body = record.lstrip("\n").split("\x00")
        merge = re.match(r"Merge pull request #(\d+) ", subject)
        squash = re.search(r"\s*\(#(\d+)\)$", subject)
        if merge:
            title = next((line for line in body.splitlines() if line.strip()), "")
            yield sha, title.strip(), merge.group(1)
        elif squash:
            yield sha, subject[: squash.start()], squash.group(1)
        else:
            yield sha, subject, None


def typed_changes(repo, previous, new, url, skip=frozenset()):
    """Sorted feat, fix and perf lines, and the number of other changes."""
    sections = {name: [] for _, name in TYPE_SECTIONS}
    names = dict(TYPE_SECTIONS)
    other = 0
    for sha, title, number in changes(repo, previous, new):
        if sha in skip:
            continue
        found = SUBJECT.match(title)
        if not found or found["type"] not in names or found["scope"] in INTERNAL_SCOPES:
            other += 1
            continue
        text = clean(found["text"])
        text = text[:1].upper() + text[1:]
        if found["scope"]:
            text = f"**{found['scope']}:** {text}"
        if number:
            text += f" ([#{number}]({url}/pull/{number}))"
        sections[names[found["type"]]].append(text)
    return sections, other


def added_notes(ohio, previous, new):
    paths = git(ohio, "diff", "--name-only", "--no-renames", "--diff-filter=A",
                previous, new, "--", "changelog.d").split()
    sections = {name: [] for _, name in NOTE_SECTIONS}
    for path in sorted(paths):
        base = path.rsplit("/", 1)[-1]
        for prefix, name in NOTE_SECTIONS:
            if base.startswith(prefix) and base.endswith(".md"):
                note = " ".join(git(ohio, "show", f"{new}:{path}").split())
                sections[name].append(clean(note))
    return sections


def commits_with_notes(ohio, previous, new):
    return set(git(ohio, "log", "--first-parent", "--diff-merges=first-parent",
                   "--format=%H", "--name-only", "--diff-filter=A",
                   f"{previous}..{new}", "--", "changelog.d")
               .split())


def bullet_list(title, lines, level="###", fold=False):
    if not lines:
        return []
    body = [f"- {line}" for line in lines]
    if fold and len(lines) > FOLD_AFTER:
        return [f"<details><summary><b>{title}</b> ({len(lines)})</summary>", "",
                *body, "", "</details>", ""]
    return [f"{level} {title}", "", *body, ""]


def render(ohio, desktop, previous, new, channel):
    out = [
        f"`{IMAGE}:{channel}` and `{IMAGE}-nvidia:{channel}`, built from "
        f"[`{new[:9]}`]({OHIO_URL}/commit/{new}). Changes since "
        f"[`{previous[:9]}`]({OHIO_URL}/commit/{previous}).",
        "",
    ]

    notes = added_notes(ohio, previous, new)
    if any(notes.values()):
        out += ["## Ohio", ""]
        for _, name in NOTE_SECTIONS:
            out += bullet_list(name, notes[name])

    sections, _ = typed_changes(
        ohio, previous, new, OHIO_URL, commits_with_notes(ohio, previous, new))
    extra = [f"{name}: {line}" for _, name in TYPE_SECTIONS for line in sections[name]]
    if extra:
        out += ["<details><summary><b>Other Ohio changes</b> "
                f"({len(extra)})</summary>", "",
                *[f"- {line}" for line in extra], "", "</details>", ""]

    old_pin, new_pin = desktop_pin(ohio, previous), desktop_pin(ohio, new)
    out += ["## Tuna Desktop", ""]
    if old_pin == new_pin:
        out += ["No change.", ""]
    elif not is_ancestor(desktop, old_pin, new_pin):
        out += [f"Moved from `{old_pin[:9]}` to `{new_pin[:9]}`, which is not "
                "a later commit.", ""]
    else:
        sections, other = typed_changes(desktop, old_pin, new_pin, DESKTOP_URL)
        for _, name in TYPE_SECTIONS:
            out += bullet_list(name, sections[name], fold=True)
        out += [f"{other} more changes to tests, documentation and tooling. "
                f"[All changes]({DESKTOP_URL}/compare/{old_pin}...{new_pin}).", ""]

    out += [f"[All Ohio changes]({OHIO_URL}/compare/{previous}...{new})."]
    body = "\n".join(out) + "\n"
    if len(body) > MAX_BODY:
        body = (body[:MAX_BODY].rsplit("\n", 1)[0]
                + "\n\n</details>\n\nCut off here: see "
                f"[all Ohio changes]({OHIO_URL}/compare/{previous}...{new}).\n")
    return body


def inspect(reference):
    return json.loads(run("skopeo", "inspect", "--no-tags", f"docker://{reference}"))


def revision(info):
    value = (info.get("Labels") or {}).get("org.opencontainers.image.revision", "")
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise SystemExit(f"image has no commit label: {value!r}")
    return value


def release_tags(channel):
    """Tags of the releases this script published.

    Not every git tag: the repository has Dakota's stable-YYYYMMDD tags.
    """
    pages = run("gh", "api", "--paginate", "repos/tuna-os/ohio/releases?per_page=100",
                "--jq", ".[] | [.tag_name, .name] | @tsv")
    return [tag for tag, _, title in (line.partition("\t") for line in pages.splitlines())
            if tag.startswith(f"{channel}-") and title == f"Ohio {tag}"]


def previous_release(ohio, channel, new):
    """The released commit nearest before `new` on this channel, or None."""
    found = []
    for tag in release_tags(channel):
        commit = git(ohio, "rev-list", "-n", "1", tag).strip()
        if commit != new and is_ancestor(ohio, commit, new):
            count = int(git(ohio, "rev-list", "--count", f"{commit}..{new}"))
            found.append((count, commit))
    return min(found)[1] if found else None


def dated_images(channel):
    """The channel's dated image tags, newest first."""
    tags = json.loads(run("skopeo", "list-tags", f"docker://{IMAGE}"))["Tags"]
    return sorted((t for t in tags if re.fullmatch(rf"{channel}-\d{{8}}", t)),
                  reverse=True)


def previous_image(ohio, channel, new):
    """For the first release: the newest older image in the registry."""
    for tag in dated_images(channel)[:30]:
        commit = revision(inspect(f"{IMAGE}:{tag}"))
        if commit != new and is_ancestor(ohio, commit, new):
            return commit
    return None


def release_name(ohio, channel, info, new):
    """testing-YYYYMMDD-<commit>, or the stable-YYYYMMDD of the image."""
    if channel == "testing":
        date = info["Created"][:10].replace("-", "")
        return f"testing-{date}-{new[:7]}"
    for tag in dated_images(channel)[:10]:
        if revision(inspect(f"{IMAGE}:{tag}")) == new:
            name = tag
            break
    else:
        raise SystemExit(f"no dated {channel} tag holds {new}")
    taken = set(git(ohio, "tag", "--list", f"{channel}-*").split())
    return name if name not in taken else f"{name}-{new[:7]}"


def publish(ohio, desktop, channel, verify_key, dry_run):
    info = inspect(f"{IMAGE}:{channel}")
    new = revision(info)
    released = {git(ohio, "rev-list", "-n", "1", tag).strip()
                for tag in release_tags(channel)}
    if new in released:
        print(f"{channel}: {new[:9]} already has a release", file=sys.stderr)
        return
    if verify_key:
        # Installed systems refuse an image without this signature, so there
        # is nothing to announce until it has one.
        signed = subprocess.run(
            ["cosign", "verify", "--key", verify_key, "--new-bundle-format=false",
             f"{IMAGE}@{info['Digest']}"], capture_output=True)
        if signed.returncode != 0:
            print(f"{channel}: {info['Digest']} is not signed yet", file=sys.stderr)
            return
    previous = previous_release(ohio, channel, new) or previous_image(ohio, channel, new)
    if not previous:
        print(f"{channel}: no earlier image to compare {new[:9]} with", file=sys.stderr)
        return
    name = release_name(ohio, channel, info, new)
    body = render(ohio, desktop, previous, new, channel)
    if dry_run:
        print(f"===== {name}\n{body}")
        return
    flags = ["--prerelease", "--latest=false"] if channel == "testing" else ["--latest"]
    subprocess.run(
        ["gh", "release", "create", name, "--repo", "tuna-os/ohio", "--target", new,
         "--title", f"Ohio {name}", "--notes-file", "-", *flags],
        input=body, text=True, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ohio", default=".", help="Ohio clone with full history")
    parser.add_argument("--desktop", required=True,
                        help="Tuna Desktop clone with full history")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("render", help="print the notes between two commits")
    one.add_argument("previous")
    one.add_argument("new")
    one.add_argument("--channel", default="testing", choices=["testing", "stable"])
    two = commands.add_parser("publish", help="release the channel's current image")
    two.add_argument("channel", choices=["testing", "stable"])
    two.add_argument("--verify-key", help="require a signature from this key")
    two.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.command == "render":
        previous, new = (git(args.ohio, "rev-parse", f"{c}^{{commit}}").strip()
                         for c in (args.previous, args.new))
        sys.stdout.write(render(args.ohio, args.desktop, previous, new, args.channel))
    else:
        publish(args.ohio, args.desktop, args.channel, args.verify_key, args.dry_run)


if __name__ == "__main__":
    main()
