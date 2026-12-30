#!/usr/bin/env python3
"""Check that the dock's Show Apps icon in a screenshot is its 3x3 dot grid.

The bottom of the screen must hold a grid of nine bright dots, and the icon box
around it exactly those nine blobs, covering less than 25% of it. A wrong shape
in the button (tuna-os/tuna-desktop#3727) leaves no such grid, and neither does
a dock that is hidden, covered or dimmed: look at the screenshot.

Takes a binary PGM, or anything ImageMagick's convert turns into one.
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


def main() -> int:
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
