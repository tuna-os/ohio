"""elements/tuna/ohio-extensions.bst builds and installs extensions/."""

from __future__ import annotations

import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "extensions"
ELEMENT = (ROOT / "elements/tuna/ohio-extensions.bst").read_text()
TUNA_DESKTOP = (ROOT / "elements/tuna/tuna-desktop.bst").read_text()
CARGO = tomllib.loads((SOURCE / "Cargo.toml").read_text())
MANIFESTS = {path: tomllib.loads(path.read_text()) for path in (SOURCE / "share/tuna/extensions").glob("*.toml")}

# Extensions that tuna-desktop never had.
NEW = {"org.tuna.extensions.Passwords"}


def locked() -> set[tuple[str, str, str]]:
    """(name, version, checksum or commit) of each crate Cargo.lock names."""
    lock = tomllib.loads((SOURCE / "Cargo.lock").read_text())
    return {
        (crate["name"], crate["version"], crate.get("checksum") or crate["source"].rsplit("#", 1)[1])
        for crate in lock["package"]
        if "source" in crate
    }


def fetched() -> set[tuple[str, str, str]]:
    """The same of each crate the element fetches."""
    crates = set()
    for block in re.split(r"^  - kind: ", ELEMENT.split("\nbuild-depends:", 1)[0], flags=re.M)[1:]:
        fields = dict(re.findall(r"^    (\w+): (\S+)$", block, re.M))
        crates.add((fields["name"], fields["version"], fields.get("sha") or fields["commit"]))
    return crates


class OhioExtensions(unittest.TestCase):
    def test_the_element_fetches_the_locked_crates(self) -> None:
        self.assertTrue(locked())
        self.assertEqual(fetched(), locked())

    def test_the_image_has_the_element(self) -> None:
        self.assertIn("  - tuna/ohio-extensions.bst\n", (ROOT / "elements/bluefin/deps.bst").read_text())

    def test_every_manifest_names_a_program_built_here(self) -> None:
        programs = {binary["name"] for binary in CARGO["bin"]}
        self.assertEqual(
            {manifest["exec"].removeprefix("/usr/libexec/tuna-extensions/") for manifest in MANIFESTS.values()},
            programs,
        )
        for path, manifest in MANIFESTS.items():
            self.assertEqual(path.stem, manifest["id"])

    def test_extensions_on_by_default_are_shipped(self) -> None:
        override = (ROOT / "files/tuna-extensions/zz3-tuna-extensions.gschema.override").read_text()
        enabled = re.search(r"^enabled-extensions=\[(.*)\]$", override, re.M).group(1)
        shipped = {manifest["id"] for manifest in MANIFESTS.values()}
        self.assertLessEqual(set(re.findall(r"'([^']+)'", enabled)), shipped)

    def test_tuna_desktops_copies_stay_out(self) -> None:
        # Until the tracked source drops them, both elements would install
        # the same files.
        moved = dict(re.findall(r"\b(\w+):([a-z-]+)", TUNA_DESKTOP.split("for moved in ", 1)[1].split("; do", 1)[0]))
        self.assertEqual(
            {f"org.tuna.extensions.{name}": f"/usr/libexec/tuna-extensions/tuna-ext-{port}" for name, port in moved.items()},
            {manifest["id"]: manifest["exec"] for manifest in MANIFESTS.values() if manifest["id"] not in NEW},
        )


if __name__ == "__main__":
    unittest.main()
