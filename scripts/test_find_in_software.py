#!/usr/bin/env python3
""""Find More in Software" opens Bazaar, since Ohio has no GNOME Software."""

import importlib.machinery
import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/tuna/bazaar/gnome-software"


def load():
    loader = importlib.machinery.SourceFileLoader("gnome_software", str(SCRIPT))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(loader.name, loader)
    )
    loader.exec_module(module)
    return module


class FindInSoftwareTests(unittest.TestCase):
    def test_the_image_ships_the_command(self):
        element = (ROOT / "elements/tuna/bazaar.bst").read_text()
        self.assertIn(
            'install -Dm0755 gnome-software "%{install-root}%{bindir}/gnome-software"',
            element,
        )

    def test_content_types_become_searches(self):
        module = load()
        for content_type, words in (
            ("x-scheme-handler/https", "web browser"),
            ("image/png", "image"),
            ("application/pdf", "pdf"),
            ("application/x-blender", "blender"),
            ("x-scheme-handler/magnet", "magnet"),
        ):
            self.assertEqual(
                module.command([f"--search={content_type}"]),
                module.BAZAAR + [f"--search-for={words}"],
                content_type,
            )

    def test_without_a_type_the_store_opens(self):
        module = load()
        self.assertEqual(module.command(["--mode=overview"]), module.BAZAAR)


if __name__ == "__main__":
    unittest.main()
