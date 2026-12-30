"""check_show_apps_icon.py finds the dock's Show Apps grid in a screenshot."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from scripts import check_show_apps_icon as check

WIDTH, HEIGHT = 640, 200
# The Adwaita view-app-grid-symbolic icon at 48px: 6px dots, 12px apart.
DOTS = [(400 + 12 * x, 150 + 12 * y) for y in range(3) for x in range(3)]
NO_GRID = ("no 3x3 dot grid found at the bottom of the screen "
           "(the dock may be hidden, covered or dimmed, or its icon wrong)")


# The dock: centred, its padding rows ending 34px past the Show Apps button's centre.
DOCK = (193, 447, 109, 192)


def screenshot(dots=DOTS, extra=(), background=40, dock=None, wallpaper=()):
    pixels = bytearray([background]) * (WIDTH * HEIGHT)
    for x, y in wallpaper:
        pixels[y * WIDTH + x] = 230
    if dock:
        left, right, top, bottom = dock
        for y in range(top, bottom):
            pixels[y * WIDTH + left:y * WIDTH + right] = bytes([40]) * (right - left)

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

    def test_a_background_of_a_whitespace_byte_value_is_still_pixels(self):
        # The grey values that are also ASCII whitespace.
        for grey in (9, 10, 11, 12, 13, 32):
            with self.subTest(grey=grey):
                self.assertIsNone(self.run_check(screenshot(background=grey)))

    @unittest.skipUnless(shutil.which("convert"), "needs ImageMagick")
    def test_a_ppm_or_png_screenshot_is_converted(self):
        # A screendump is a PPM; the published copies are PNGs.
        for kind in ("ppm", "png"):
            with self.subTest(kind=kind):
                image = subprocess.run(["convert", "pgm:-", f"{kind}:-"], input=screenshot(background=32),
                                       check=True, capture_output=True).stdout
                self.assertIsNone(self.run_check(image))

    def test_a_truncated_screenshot_is_refused(self):
        with self.assertRaisesRegex(ValueError, "not an 8-bit PGM"):
            self.run_check(screenshot()[:-1])

    def test_a_dimmed_dock_is_reported_as_no_grid(self):
        # As under a modal prompt: the dots fall below BRIGHT.
        header, pixels = screenshot().split(b"255\n", 1)
        dimmed = header + b"255\n" + bytes(int(p * 0.7) for p in pixels)
        self.assertEqual(self.run_check(dimmed), NO_GRID)

    def test_a_white_quarter_circle_fails(self):
        shape = [(x, y) for x in range(388, 436) for y in range(138, 186)
                 if (x - 436) ** 2 + (y - 186) ** 2 <= 48 ** 2]
        self.assertEqual(self.run_check(screenshot(dots=[], extra=shape)), NO_GRID)

    def test_eight_dots_fail(self):
        self.assertEqual(self.run_check(screenshot(dots=DOTS[:-1])), NO_GRID)

    def test_a_tenth_blob_in_the_icon_box_fails(self):
        arc = [(x, 141) for x in range(392, 432)]
        self.assertIn("10 blobs", self.run_check(screenshot(extra=arc)))

    def test_a_grid_above_the_dock_does_not_count(self):
        high = [(x, y - 130) for x, y in DOTS]
        self.assertEqual(self.run_check(screenshot(dots=high)), NO_GRID)

    def locate(self, **kwargs):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "shot.pgm")
            path.write_bytes(screenshot(**kwargs))
            return check.locate(path)[2:4]

    def test_the_button_is_located_from_the_grid(self):
        self.assertEqual(self.locate(), (412, 162))

    def test_without_a_grid_bright_wallpaper_beside_the_dock_does_not_win(self):
        shape = [(x, y) for x in range(388, 436) for y in range(138, 186)]
        beside = [(x, y) for x in range(460, 480) for y in range(120, 195)]
        self.assertEqual(self.locate(dots=[], extra=shape, background=90, dock=DOCK,
                                     wallpaper=beside), (412, 150))

    def test_without_a_grid_a_running_dot_in_the_dock_padding_does_not_matter(self):
        dot = [(x, 182) for x in range(317, 323)]
        self.assertEqual(self.locate(dots=[], extra=dot, background=90, dock=DOCK), (412, 150))

    def test_without_a_grid_or_a_dock_the_usual_place_is_guessed(self):
        for background in (40, 230):
            with self.subTest(background=background):
                self.assertEqual(self.locate(dots=[], background=background), (420, 150))


if __name__ == "__main__":
    unittest.main()
