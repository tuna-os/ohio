#!/usr/bin/env python3
"""Check that the dock's Show Apps icon in a screenshot is its 3x3 dot grid.

The bottom of the screen must hold a grid of nine bright dots, and the icon box
around it exactly those nine blobs, covering less than 25% of it. A wrong shape
in the button (tuna-os/tuna-desktop#3727) leaves no such grid, and neither does
a dock that is hidden, covered or dimmed: look at the screenshot.

Takes a binary PGM, or anything ImageMagick's convert turns into one.

For scripts/show-apps-evidence.sh, --locate SCREENSHOT prints the screen's size
and the Show Apps button's centre, and --changed BEFORE AFTER X Y the share of
the button at X,Y that differs between two screenshots, in percent.
"""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys

BAND = 120  # rows from the bottom of the screen that the dock is in
BRIGHT = 180  # the symbolic icon is white on the dark dash


def read_pgm(path: Path) -> tuple[int, int, bytes]:
    data = path.read_bytes()
    if not data.startswith(b"P5"):
        data = subprocess.run(["convert", str(path), "-colorspace", "gray", "-depth", "8", "pgm:-"],
                              check=True, capture_output=True).stdout
    # One whitespace byte ends the header: a pixel can have the value of one too.
    header = re.match(rb"P5\s+(\d+)\s+(\d+)\s+255\s", data)
    if header:
        width, height = int(header[1]), int(header[2])
        pixels = data[header.end():]
        if len(pixels) >= width * height:
            return width, height, pixels[:width * height]
    raise ValueError(f"{path}: not an 8-bit PGM")


def blobs(pixels: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """The 8-connected groups of pixels."""
    left, found = set(pixels), []
    while left:
        blob = [left.pop()]
        for x, y in blob:  # grows while it is walked
            for near in [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]:
                if near in left:
                    left.remove(near)
                    blob.append(near)
        found.append(blob)
    return found


def dots(found: list[list[tuple[int, int]]]) -> list[tuple[float, float, int]]:
    """Centre and width of the blobs that are small and round enough to be a dot."""
    result = []
    for blob in found:
        xs, ys = [x for x, _ in blob], [y for _, y in blob]
        w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        if 2 <= w <= 16 and 2 <= h <= 16 and abs(w - h) <= 1 and len(blob) >= 0.6 * w * h:
            result.append(((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, w))
    return result


def grids(found: list[tuple[float, float, int]]):
    """Centre and dot pitch of every 3x3 grid of like dots."""
    def at(x, y, width):
        return any(abs(a - x) <= 1.5 and abs(b - y) <= 1.5 and abs(w - width) <= 1 for a, b, w in found)

    for x, y, width in found:
        for right, level, _ in found:
            pitch = right - x
            # Adwaita's grid: the dots are half as wide as they are apart.
            if (abs(level - y) <= 1.5 and 1.5 * width <= pitch <= 2.5 * width
                    and all(at(x + i * pitch, y + j * pitch, width) for i in range(3) for j in range(3))):
                yield x + pitch, y + pitch, pitch


def check(path: Path) -> str | None:
    """What is wrong with the Show Apps icon, or None."""
    width, height, data = read_pgm(path)
    bright = {(x, y) for y in range(max(0, height - BAND), height) for x in range(width)
              if data[y * width + x] >= BRIGHT}
    problem = ("no 3x3 dot grid found at the bottom of the screen "
               "(the dock may be hidden, covered or dimmed, or its icon wrong)")
    for cx, cy, pitch in grids(dots(blobs(bright))):
        # The dots are 4 apart in the icon's 16 units.
        half = 2 * pitch
        box = {(x, y) for x, y in bright if -half <= x - cx < half and -half <= y - cy < half}
        count, cover = len(blobs(box)), len(box) / (2 * half) ** 2
        if count == 9 and cover < 0.25:
            return None
        problem = f"the icon box holds {count} blobs covering {cover:.0%} of it"
    return problem


def locate(path: Path) -> tuple[int, int, int, int, str]:
    """Screen width and height, the Show Apps button's centre, and how it was found."""
    width, height, data = read_pgm(path)
    bright = {(x, y) for y in range(max(0, height - BAND), height) for x in range(width)
              if data[y * width + x] >= BRIGHT}
    for cx, cy, _ in grids(dots(blobs(bright))):
        return width, height, round(cx), round(cy), "the 3x3 dot grid"
    # Show Apps is the rightmost item of the centred dock, 50 rows from the bottom.
    row = height - 50
    right = [x for x, y in bright if width // 4 <= x < 3 * width // 4 and abs(y - row) <= 30]
    if right:
        return width, height, max(right) - 20, row, "no grid: the rightmost bright thing in the dock"
    return width, height, width // 2 + 100, row, "no grid: a guess from the dock's usual place"


def changed(before: Path, after: Path, x: int, y: int) -> int:
    """Percentage of the button's pixels that differ between two screenshots."""
    width, height, old = read_pgm(before)
    new_width, new_height, new = read_pgm(after)
    if (width, height) != (new_width, new_height):
        raise ValueError("the screenshots differ in size")
    box = [j * width + i for j in range(max(0, y - 32), min(height, y + 32))
           for i in range(max(0, x - 32), min(width, x + 32))]
    return 100 * sum(abs(old[p] - new[p]) > 8 for p in box) // len(box)


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--locate":
        print(*locate(Path(sys.argv[2])))
        return 0
    if len(sys.argv) == 6 and sys.argv[1] == "--changed":
        print(changed(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])))
        return 0
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} SCREENSHOT", file=sys.stderr)
        return 2
    problem = check(Path(sys.argv[1]))
    if problem:
        print(f"OHIO_SHOW_APPS_FAIL {problem}")
        return 1
    print("OHIO_SHOW_APPS_OK nine dots")
    return 0


if __name__ == "__main__":
    sys.exit(main())
