"""Japanese and Chinese text gets its own glyph forms (tuna-os/ohio#585)."""

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "files/tuna/integration/66-ohio-noto-cjk.conf"
REGIONS = {"ja": "JP", "zh-cn": "SC", "zh-tw": "TC", "zh-hk": "HK"}


class CjkFontTests(unittest.TestCase):
    def test_every_language_and_generic_has_its_family(self) -> None:
        found = {}
        for match in ET.parse(RULES).getroot():
            tests = {t.get("name"): t.findtext("string") for t in match.findall("test")}
            found[tests["lang"], tests["family"]] = match.findtext("edit/string")
        for lang, region in REGIONS.items():
            for generic in ("sans-serif", "serif", "monospace"):
                self.assertTrue(found[lang, generic].endswith(f"CJK {region}"), (lang, generic))

    def test_it_is_installed(self) -> None:
        element = (ROOT / "elements/tuna/session-integration.bst").read_text()
        self.assertIn("fonts/conf.d/66-ohio-noto-cjk.conf", element)


if __name__ == "__main__":
    unittest.main()
