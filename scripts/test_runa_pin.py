import unittest
from pathlib import Path

from scripts import update_sources as updater

ELEMENTS = Path(__file__).resolve().parents[1] / "elements" / "tuna"
SHA = "a" * 40
RUNE = "b" * 40
ADWAITA = "c" * 40
CARGO_TOML = f'''[dependencies]
rune = {{ git = "https://github.com/anomalyco/rune", rev = "{RUNE}" }}
adw = {{ package = "rune-adwaita", git = "https://github.com/hanthor/rune-adwaita", rev = "{ADWAITA}", default-features = false }}
'''


class RunaPinTest(unittest.TestCase):
    def test_runa_uses_the_compositors_tuna_desktop_commit(self):
        desktop = updater.tuna_desktop_commit((ELEMENTS / "tuna-desktop.bst").read_text())
        runa = updater.tuna_desktop_commit((ELEMENTS / "runa.bst").read_text())
        self.assertEqual(runa, desktop)

    def test_sync_moves_all_three_pins(self):
        runa = (ELEMENTS / "runa.bst").read_text()
        revisions = updater.runa_dependency_revisions(CARGO_TOML)
        synced = updater.sync_runa_text(runa, SHA, revisions)
        for pin in (SHA, RUNE, ADWAITA):
            self.assertEqual(synced.count(f"ref: {pin}\n"), 1)
        self.assertEqual(updater.tuna_desktop_commit(synced), SHA)

    def test_describe_style_ref_is_read_by_commit(self):
        self.assertEqual(updater.tuna_desktop_commit(f"  ref: v1.0.0-beta.4-6025-g{SHA}\n"), SHA)

    def test_missing_dependency_is_an_error(self):
        with self.assertRaises(ValueError):
            updater.runa_dependency_revisions("[dependencies]\n")


if __name__ == "__main__":
    unittest.main()
