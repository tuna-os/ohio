"""check_show_apps_icon.py finds the dock's Show Apps grid in a screenshot."""
import pathlib
import tempfile
import unittest

from scripts import check_show_apps_icon as check

WIDTH, HEIGHT = 640, 200
# The Adwaita view-app-grid-symbolic icon at 48px: 6px dots, 12px apart.
DOTS = [(400 + 12 * x, 150 + 12 * y) for y in range(3) for x in range(3)]


def screenshot(dots=DOTS, extra=()):
    pixels = bytearray([40]) * (WIDTH * HEIGHT)

    def paint(x, y):
        pixels[y * WIDTH + x] = 255

    for cx, cy in dots:
        for dy in range(-3, 3):
            for dx in range(-3, 3):
                if (dx + 0.5) ** 2 + (dy + 0.5) ** 2 <= 9:
                    paint(cx + dx, cy + dy)
    for x, y in extra:
        paint(x, y)
    return b"P5\n%d %d\n255\n" % (WIDTH, HEIGHT) + bytes(pixels)


class ShowAppsIcon(unittest.TestCase):
    def run_check(self, data):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "shot.pgm")
            path.write_bytes(data)
            return check.check(path)

    def test_the_dot_grid_passes(self):
        self.assertIsNone(self.run_check(screenshot()))

    def test_a_white_quarter_circle_fails(self):
        shape = [(x, y) for x in range(388, 436) for y in range(138, 186)
                 if (x - 436) ** 2 + (y - 186) ** 2 <= 48 ** 2]
        self.assertIsNotNone(self.run_check(screenshot(dots=[], extra=shape)))

    def test_eight_dots_fail(self):
        self.assertIsNotNone(self.run_check(screenshot(dots=DOTS[:-1])))

    def test_a_tenth_blob_in_the_icon_box_fails(self):
        arc = [(x, 141) for x in range(392, 432)]
        self.assertIn("10 blobs", self.run_check(screenshot(extra=arc)))

    def test_a_grid_above_the_dock_does_not_count(self):
        high = [(x, y - 130) for x, y in DOTS]
        self.assertIsNotNone(self.run_check(screenshot(dots=high)))


if __name__ == "__main__":
    unittest.main()
