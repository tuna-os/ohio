#!/usr/bin/env python3
"""Offline checks that the /etc migrations share one framework (ohio#250)."""
from __future__ import annotations

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = {
    "pam-migrate": ROOT / "files/tuna/pam-migrate/ohio-pam-migrate",
    "pam-keyring-migrate": ROOT / "files/tuna/pam-keyring-migrate/ohio-pam-keyring-migrate",
    "nvidia-migrate": ROOT / "files/tuna/nvidia-migrate/ohio-nvidia-migrate",
    "signing-migrate": ROOT / "files/tuna/signing-migrate/ohio-signing-migrate",
    "nsswitch-migrate": ROOT / "files/tuna/nsswitch-migrate/ohio-nsswitch-migrate",
    "etc-labels-migrate": ROOT / "files/tuna/etc-labels-migrate/ohio-etc-labels-migrate",
}
SHARED_DEFS = ("_atomic_write_bytes", "_hold_file_path", "_clear_rollback_hold", "_sha256_bytes", "_is_ignored_filename")
PARSER_DEFS = ("parse_pam_entries", "_parse_rule_text", "_parse_bracket_tokens", "_rewrite_bracket_jumps")


class MigrateCommonTests(unittest.TestCase):
    def test_scripts_keep_no_private_framework_copies(self):
        for name, path in SCRIPTS.items():
            text = path.read_text(encoding="utf-8")
            for func in SHARED_DEFS + PARSER_DEFS:
                self.assertIsNone(re.search(rf"^def {func}\(", text, re.M), f"{name} defines {func}")
            self.assertIn("from ohio_etc_migrate import", text, name)

    def test_elements_depend_on_shared_module_element(self):
        for name in SCRIPTS:
            element = (ROOT / f"elements/tuna/{name}.bst").read_text(encoding="utf-8")
            self.assertIn("- tuna/migrate-common.bst", element, name)
        common = (ROOT / "elements/tuna/migrate-common.bst").read_text(encoding="utf-8")
        for module in ("ohio_etc_migrate.py", "ohio_pam.py"):
            self.assertTrue((ROOT / "files/tuna/migrate-common" / module).is_file())
            self.assertIn(f"/usr/lib/ohio/python/{module}", common)


if __name__ == "__main__":
    unittest.main()
