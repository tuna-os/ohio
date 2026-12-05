#!/usr/bin/env python3
"""Pin a Blueshell commit and its complete Zig dependency graph.

Blueshell (tuna-os/blueshell) is Ghostty with Ptyxis's interface, so it builds
offline the same way: every package in its Zig dependency graph must be a
BuildStream source. The graph is the committed build.zig.zon.json. This pins
the commit's source archive and each dependency by sha256, rewrites the
generated source block and the version string in tuna/blueshell.bst, and moves
tuna/blueshell-zig.bst to the newest Zig of the minor series the commit's
minimum_zig_version names (Zig breaks compatibility between minors, and
Blueshell's series can differ from Ghostty's in bluefin/zig.bst).

Usage: generate_blueshell_sources.py <commit>
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sys
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
ELEMENT = ROOT / "elements/tuna/blueshell.bst"
ZIG_ELEMENT = ROOT / "elements/tuna/blueshell-zig.bst"
ARCHIVE_URL = "https://github.com/tuna-os/blueshell/archive/{commit}.tar.gz"
ZIG_INDEX = "https://ziglang.org/download/index.json"

# The archive download, alias lookup and source-block rendering are Ghostty's.
_spec = importlib.util.spec_from_file_location(
    "generate_ghostty_sources", Path(__file__).with_name("generate_ghostty_sources.py"))
ghostty = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ghostty)


def commit_metadata(commit: str) -> tuple[str, str, str, dict]:
    """Return the archive sha256, app version, minimum Zig and dependency graph."""
    with tempfile.TemporaryFile() as tarball:
        sha = ghostty.download(ARCHIVE_URL.format(commit=commit), tarball)
        tarball.seek(0)
        with tarfile.open(fileobj=tarball) as tar:
            prefix = f"blueshell-{commit}/"
            zon = tar.extractfile(prefix + "build.zig.zon").read().decode()
            graph = json.load(tar.extractfile(prefix + "build.zig.zon.json"))
    version = re.search(r'^\s*\.version\s*=\s*"([^"]+)"', zon, re.MULTILINE)
    minimum = re.search(r'\.minimum_zig_version\s*=\s*"([^"]+)"', zon)
    if not version or not minimum:
        raise ValueError("Blueshell build.zig.zon declares no version or minimum_zig_version")
    return sha, version[1], minimum[1], graph


def zig_pins(minimum: str, index: dict) -> tuple[str, dict[str, str]]:
    """Return the newest Zig of the minimum's minor series and its sha256 per arch."""
    version, _ = ghostty.zig_for(minimum, index)
    shas = {}
    for arch in ("x86_64", "aarch64"):
        entry = index[version][f"{arch}-linux"]
        if (entry["tarball"] != f"https://ziglang.org/download/{version}/zig-{arch}-linux-{version}.tar.xz"
                or not re.fullmatch(r"[0-9a-f]{64}", entry["shasum"])):
            raise ValueError(f"Unexpected ziglang.org index entry for {version} {arch}")
        shas[arch] = entry["shasum"]
    return version, shas


def pin_zig(text: str, version: str, shas: dict[str, str]) -> str:
    for arch, sha in shas.items():
        text, count = re.subn(
            rf"(url: ziglang:download/)[0-9.]+(/zig-{arch}-linux-)[0-9.]+(\.tar\.xz\n\s+ref: )[0-9a-f]{{64}}",
            lambda m: f"{m[1]}{version}{m[2]}{version}{m[3]}{sha}", text)
        if count != 1:
            raise ValueError(f"Expected exactly one {arch} Zig tarball in tuna/blueshell-zig.bst")
    return text


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not re.fullmatch(r"[0-9a-f]{40}", argv[1]):
        print(__doc__, file=sys.stderr)
        return 2
    commit = argv[1]
    archive_sha, version, minimum, graph = commit_metadata(commit)
    with urllib.request.urlopen(ZIG_INDEX, timeout=120) as response:
        zig_version, zig_shas = zig_pins(minimum, json.load(response))

    text = ELEMENT.read_text()
    start, stop = text.index(ghostty.BEGIN), text.index(ghostty.END) + len(ghostty.END)
    text = text[:start] + ghostty.render(graph, ghostty.load_aliases()) + text[stop:]
    text, count = re.subn(
        r"(url: github_files:tuna-os/blueshell/archive/)[0-9a-f]{40}(\.tar\.gz\n\s+ref: )[0-9a-f]{64}",
        rf"\g<1>{commit}\g<2>{archive_sha}", text)
    # Ghostty's build accepts a semantic version; the build metadata names the commit.
    text, vcount = re.subn(r"-Dversion-string=\S+", f"-Dversion-string={version}+{commit[:9]}", text)
    if count != 1 or vcount != 1:
        raise ValueError("Expected exactly one Blueshell archive source and one -Dversion-string")
    ELEMENT.write_text(text)
    ZIG_ELEMENT.write_text(pin_zig(ZIG_ELEMENT.read_text(), zig_version, zig_shas))
    print(f"blueshell {version} ({commit[:9]}): {len(graph)} Zig dependencies "
          f"(Zig {zig_version}, needs >= {minimum})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
