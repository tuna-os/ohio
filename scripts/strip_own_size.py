#!/usr/bin/python3
"""Whether a scroll-mode client ended up drawing the size it was told.

Reads a WAYLAND_DEBUG trace of strip-own-size.js.
"""
import re
import sys

CONFIGURE = re.compile(r"xdg_toplevel[#@]\d+\.configure\((\d+), (\d+),")
GEOMETRY = re.compile(r"xdg_surface[#@]\d+\.set_window_geometry\(-?\d+, -?\d+, (\d+), (\d+)\)")


def check(trace):
    """Return (passed, message)."""
    told = [m for m in CONFIGURE.findall(trace) if "0" not in m]
    drawn = GEOMETRY.findall(trace)
    if not told or not drawn:
        return False, "the test window was never configured and drawn"
    want, got = "x".join(told[-1]), "x".join(drawn[-1])
    if want != got:
        return False, f"told {want}, still drawing {got}"
    return True, f"drawing its column size, {got}"


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        passed, message = check(f.read())
    print(message)
    sys.exit(0 if passed else 1)
