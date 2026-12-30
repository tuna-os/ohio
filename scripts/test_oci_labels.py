"""Both images describe themselves as Ohio's, not the image they fork (#580)."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent.parent


class OciLabels(unittest.TestCase):
    def test_labels_name_ohio(self):
        for name, title in (("bluefin-base", "Ohio"), ("bluefin-nvidia-base", "Ohio NVIDIA")):
            text = (ROOT / f"elements/oci/{name}.bst").read_text()
            labels = dict(re.findall(r"'org\.opencontainers\.image\.(title|vendor|url|source)': '([^']*)'", text))
            self.assertEqual(labels, {
                "title": title,
                "vendor": "TunaOS",
                "url": "https://tunaos.org",
                "source": "https://github.com/tuna-os/ohio",
            }, name)


if __name__ == "__main__":
    unittest.main()
