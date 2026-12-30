#!/usr/bin/env python3
"""Draw Ohio's "harvest night" Plymouth theme images into files/plymouth/ohio/.

    python3 scripts/make-plymouth-theme.py

Fireflies over a corn field at night. ohio.script moves the fireflies; this
draws the still images it moves. Every shape is drawn here; the only borrowed
input is the outline of the name in Ohio's own lettermark
(files/tuna/branding/ohio-lettermark.svg, Baloo 2). Needs pycairo and
rsvg-convert. The output is committed: builds never run this.

docs/branding.md "Boot splash" says what each file is for.
"""

import math
import random
import re
import subprocess
from pathlib import Path

import cairo

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "files/plymouth/ohio"
LETTERMARK = ROOT / "files/tuna/branding/ohio-lettermark.svg"

TAU = 2 * math.pi


def rgb(hexa, a=1.0):
    return (int(hexa[0:2], 16) / 255, int(hexa[2:4], 16) / 255, int(hexa[4:6], 16) / 255, a)


def glow(c, x, y, r, colour, alpha):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *rgb(colour, alpha))
    g.add_color_stop_rgba(0.45, *rgb(colour, alpha * 0.35))
    g.add_color_stop_rgba(1, *rgb(colour, 0))
    c.set_source(g)
    c.arc(x, y, r, 0, TAU)
    c.fill()


def surface(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    return s, cairo.Context(s)


def firefly(size):
    """One firefly, lit: a halo with a small bright body."""
    s, c = surface(size, size)
    mid = size / 2
    glow(c, mid, mid, mid, "d9ff5a", 0.95)
    c.set_source_rgba(*rgb("fbffd2"))
    c.arc(mid, mid, size / 11, 0, TAU)
    c.fill()
    return s


def bar(colour):
    """One pixel of the update progress bar; the script stretches it."""
    s, c = surface(1, 1)
    c.set_source_rgba(*rgb(colour))
    c.paint()
    return s


def stalk(c, x, ground, height, lean, rng):
    c.set_line_width(2.5 + height / 70)
    top = (x + lean, ground - height)
    c.move_to(x, ground)
    c.curve_to(x, ground - height * 0.4, x + lean * 0.5, ground - height * 0.7, *top)
    c.stroke()
    for i in range(1, 5):
        side = -1 if i % 2 else 1
        y = ground - height * i / 5.2
        lx = x + lean * (i / 6)
        reach = height * (0.26 + rng.random() * 0.14)
        c.move_to(lx, y)
        c.curve_to(lx + side * reach * 0.4, y - reach * 0.75,
                   lx + side * reach * 0.8, y - reach * 0.55,
                   lx + side * reach, y - reach * 0.05)
        c.curve_to(lx + side * reach * 0.7, y - reach * 0.35,
                   lx + side * reach * 0.35, y - reach * 0.45, lx, y + 6)
        c.fill()
    for i in range(-2, 3):
        c.set_line_width(1.2)
        c.move_to(*top)
        c.rel_curve_to(i * 3, -10, i * 7, -16, i * 11, -12 - rng.random() * 8)
        c.stroke()


def background(w=1920, h=1080):
    """Night sky and two rows of corn. Plymouth stretches it to the screen."""
    s, c = surface(w, h)
    sky = cairo.LinearGradient(0, 0, 0, h)
    sky.add_color_stop_rgba(0, *rgb("02040c"))
    sky.add_color_stop_rgba(0.62, *rgb("070d22"))
    sky.add_color_stop_rgba(1, *rgb("14213d"))
    c.set_source(sky)
    c.paint()
    rng = random.Random(1803)
    for _ in range(260):
        x, y = rng.random() * w, rng.random() ** 1.4 * h * 0.78
        size = 0.6 + rng.random() ** 3 * 1.5
        c.set_source_rgba(*rgb("cfe0ff", 0.15 + rng.random() * 0.55))
        c.arc(x, y, size, 0, TAU)
        c.fill()
    # A thin moon, upper right.
    mx, my = w * 0.84, h * 0.16
    glow(c, mx, my, 120, "fff1c9", 0.16)
    c.push_group()
    c.set_source_rgba(*rgb("fdf3d3"))
    c.arc(mx, my, 34, 0, TAU)
    c.fill()
    c.set_operator(cairo.OPERATOR_DEST_OUT)
    c.arc(mx - 15, my - 9, 32, 0, TAU)
    c.fill()
    c.pop_group_to_source()
    c.paint()
    # The field: a far row and a near one, taller at the sides than the middle
    # so that the passphrase box and the name stay on plain dark sky.
    for colour, count, base, low, high in (("0b1a2a", 120, h - 24, 50, 105),
                                           ("040a10", 80, h + 8, 70, 165)):
        c.set_source_rgba(*rgb(colour))
        for i in range(count):
            x = (i + rng.random() * 0.8) * w / count
            edge = abs(x / w - 0.5) * 2
            height = low + (high - low) * edge ** 1.5 * (0.7 + 0.3 * rng.random())
            stalk(c, x, base, height, (rng.random() - 0.5) * 18, rng)
        c.rectangle(0, base - 12, w, h - base + 12)
        c.fill()
    return s


def entry():
    """The passphrase box. Light: ohio.script writes non-secret answers in black."""
    s, c = surface(260, 40)
    for inset, colour in ((0, "ffc21f"), (2.5, "f4f7fb")):
        x0, y0, x1, y1, k = inset, inset, 260 - inset, 40 - inset, 10 - inset
        c.new_sub_path()
        c.arc(x1 - k, y0 + k, k, -TAU / 4, 0)
        c.arc(x1 - k, y1 - k, k, 0, TAU / 4)
        c.arc(x0 + k, y1 - k, k, TAU / 4, TAU / 2)
        c.arc(x0 + k, y0 + k, k, TAU / 2, 3 * TAU / 4)
        c.close_path()
        c.set_source_rgba(*rgb(colour))
        c.fill()
    return s


def bullet():
    """One typed character: a dark kernel. The margin spaces them apart."""
    s, c = surface(14, 14)
    c.set_source_rgba(*rgb("1b1403"))
    c.arc(7, 7, 4.8, 0, TAU)
    c.fill()
    return s


def lock():
    s, c = surface(44, 40)
    c.set_line_width(4)
    c.set_source_rgba(*rgb("f4f7fb"))
    c.arc(18, 15, 8.5, TAU / 2, TAU)
    c.line_to(26.5, 20)
    c.move_to(9.5, 15)
    c.line_to(9.5, 20)
    c.stroke()
    c.set_source_rgba(*rgb("ffc21f"))
    c.rectangle(4, 18, 28, 20)
    c.fill()
    c.set_source_rgba(*rgb("3a2600"))
    c.arc(18, 26, 3.4, 0, TAU)
    c.fill()
    c.rectangle(16.5, 27, 3, 6)
    c.fill()
    return s


def capslock():
    """Shown under the passphrase box while Caps Lock is on."""
    s, c = surface(32, 32)
    c.set_source_rgba(*rgb("ffc21f"))
    for point in ((16, 3), (29, 17), (21.5, 17), (21.5, 23), (10.5, 23), (10.5, 17), (3, 17)):
        c.line_to(*point)
    c.close_path()
    c.fill()
    c.rectangle(10.5, 26, 11, 4)
    c.fill()
    return s


def watermark():
    """The name, from the lettermark's outline, without its corn or underline."""
    svg = LETTERMARK.read_text(encoding="utf-8")
    name = re.search(r'<path transform="translate\([^"]*\)" fill="#F4F7FB" d="[^"]*"/>', svg)
    assert name, "the lettermark's name path moved"
    wrapped = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="119 10 220 84" '
               f'width="115" height="44">{name[0]}</svg>')
    subprocess.run(["rsvg-convert", "-o", str(OUT / "watermark.png")],
                   input=wrapped.encode(), check=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    for name, image in (("background", background()), ("entry", entry()), ("bullet", bullet()),
                        ("lock", lock()), ("capslock", capslock()),
                        ("firefly-1", firefly(20)), ("firefly-2", firefly(34)),
                        ("firefly-3", firefly(54)),
                        ("bar-back", bar("33405c")), ("bar", bar("ffc21f"))):
        image.write_to_png(str(OUT / f"{name}.png"))
    watermark()


if __name__ == "__main__":
    main()
