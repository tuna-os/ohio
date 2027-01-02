"""The Tuna Desktop setting exposed by the GNOME Control Center patch queue."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/gnome-control-center/0009-keyboard-Expose-Tuna-Desktop-super-tap-action.patch"


class SuperTapActionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.patch = PATCH.read_text()

    def test_control_starts_hidden_and_offers_both_actions(self) -> None:
        self.assertIn("visible: false;", self.patch)
        self.assertIn('_("Overview")', self.patch)
        self.assertIn('_("Switchblade")', self.patch)
        self.assertIn('"overview"', self.patch)
        self.assertIn('"switchblade"', self.patch)

    def test_binding_is_guarded_by_schema_key_and_enum(self) -> None:
        lookup = self.patch.index("g_settings_schema_source_lookup")
        key_check = self.patch.index("g_settings_schema_has_key")
        enum_check = self.patch.index("if (!schema_key_has_enum_nick")
        settings_new = self.patch.index("g_settings_new (TUNA_KEYBOARD_SCHEMA)")
        show_control = self.patch.index("gtk_widget_set_visible")

        self.assertLess(lookup, key_check)
        self.assertLess(key_check, enum_check)
        self.assertLess(enum_check, settings_new)
        self.assertLess(settings_new, show_control)
        self.assertIn("g_settings_bind_with_mapping", self.patch)


if __name__ == "__main__":
    unittest.main()
