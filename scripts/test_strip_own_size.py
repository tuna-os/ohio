from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strip_own_size import check  # noqa: E402

TOLD = "[1.0] xdg_toplevel#81.configure(440, 1040, array[4])\n"


def drew(w, h):
    return f"[2.0]  -> xdg_surface#80.set_window_geometry(14, 12, {w}, {h})\n"


class CheckTest(unittest.TestCase):
    def test_corrected_client_passes(self):
        self.assertTrue(check(TOLD + drew(1340, 784) + TOLD + drew(440, 1040))[0])

    def test_client_left_at_its_own_size_fails(self):
        passed, message = check(TOLD + drew(1340, 784))
        self.assertFalse(passed)
        self.assertIn("still drawing 1340x784", message)

    def test_empty_trace_fails(self):
        self.assertFalse(check("")[0])


if __name__ == "__main__":
    unittest.main()
