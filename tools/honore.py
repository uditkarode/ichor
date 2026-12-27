# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["ufbx==0.0.13", "etcpak==0.9.15", "meshoptimizer==0.2.30a0", "numba", "pillow", "numpy", "scipy"]
# ///
"""Builds a sidewalk café in the Rue Saint-Honoré in Paris on an autumn afternoon, in assets/honore.

Run it with: uv run tools/honore.py, after tools/people.py, tools/props.py, tools/scan_maps.py and tools/scans.py
It makes the guests with tools/seated.py and those who walk by with tools/walkers.py.
Then: build/ichor serve scene=assets/honore/honore.gltf size=1620x1080

Places are in meters. The street runs along -z, x goes to the right and y up. The camera is above the origin. The front of
the café is not quite parallel to the houses across the street.
"""
import json
import pathlib
import sys

import numpy as np

import glassware
import honore_night
import honore_people
import honore_textures
from honore_people import EYE, FOV, PITCH, ROLL, YAW
from honore_textures import BAY, FIRST, OPEN
from pack import Gltf, tangents
from shapes import Bag, Frame, tilt, turn_y, unit

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/honore"

# The start of a session. The sun is that of 30 October 2016 at 14:51 in Paris, clockwise from the street.
SETTINGS = {
    "sun.height": 20.6, "sun.heading": 278.7, "clouds": 0.0, "wind": 5.0, "haze": 3.0, "fog": 0.0001,
    "aperture": 12.2, "focus": 3.4, "shutter": 0.004,
    "exposure": -0.55, "local": 0.0, "balance": 0.7,
}

STREET = -16.2  # the houses across the street
CORNER = -35.2  # where they begin
CURB = -2.81
ROAD = -0.13

s = np.sin(np.radians(-2.66))
c = np.cos(np.radians(-2.66))
# Along the front of the café, away from the camera, and out of it towards the street.
CAFE = Frame((2.45, 0, 0), (s, 0, -c), (-c, 0, -s))
MATERIALS = honore_night.materials(honore_textures.MATERIALS)


def bag():
    return Bag()


# --- The houses across the street


def rail(b, f, a, h, o, height=0.92, every=0.125, panel=0.24, both=False):
    """An iron balcony: bars between two rails, and a panel with two diamonds and a circle at its end, or at both."""
    a0, a1 = a
    b.box("iron", f, (a0, a1), (h + height - 0.035, h + height), (o - 0.025, o + 0.025))
    b.box("iron", f, (a0, a1), (h + 0.06, h + 0.085), (o - 0.012, o + 0.012))
    first = a0 + panel * both
    n = max(int((a1 - panel - first) / every), 1)
    for k in range(n):
        x = first + (a1 - panel - first) * k / n
        b.box("iron", f, (x - 0.008, x + 0.008), (h, h + height - 0.03), (o - 0.008, o + 0.008), skip="hH")
    for x0 in (a0, a1 - panel)[not both:]:
        x1 = x0 + panel
        mid = (x0 + x1) / 2
        for x in (x0 + 0.012, x1 - 0.012):
            b.box("iron", f, (x - 0.016, x + 0.016), (h, h + height), (o - 0.016, o + 0.016), skip="hH")
        r = panel / 2 - 0.024
        for y, sides in zip(np.linspace(h + 0.2, h + height - 0.17, 3), (4, 16, 4)):
            t = np.linspace(0, 2 * np.pi, sides + 1)[:-1]
            b.tube("iron", f.at(mid + r * np.cos(t), y + (r + 0.035 * (sides == 4)) * np.sin(t), o), 0.016, 4, closed=True)


def glazing(b, f, a, h, o, lean=0.0035, wave=0.0011, material="windowpane", fine=True):
    """One pane of glass. No pane hangs quite straight, and glass is a little wavy, so each shows what is across the street
    in its own way: its normal leans by about `lean` and swings by `wave`, in radians. Without `fine` it is one plain quad."""
    (a0, a1), (h0, h1) = a, h
    # The same place gets the same pane, whatever else is built.
    rng = np.random.default_rng([int(v) for v in np.abs(np.round(f.at(a0, h0, o) * 1000))])
    nx, ny = (max(int(np.ceil(v / 0.08)), 2) for v in (a1 - a0, h1 - h0)) if fine else (1, 1)
    x, y = np.meshgrid(np.linspace(a0, a1, nx + 1), np.linspace(h0, h1, ny + 1))
    turn = [np.full(x.shape, v) for v in rng.normal(0, 1, 2) * lean]
    if fine:
        for t in turn:
            way, long, start = rng.uniform(0, np.pi), rng.uniform(0.4, 0.8), rng.uniform(0, 6)
            t += wave * np.sin(2 * np.pi * (x * np.cos(way) + y * np.sin(way)) / long + start)
    normal = unit(np.asarray(f.out)[None, None] + turn[0][..., None] * np.asarray(f.along) + turn[1][..., None] * np.asarray(f.up))
    b.sheet(material, np.stack([f.at(p, q, o) for p, q in zip(x.ravel(), y.ravel())]).reshape(ny + 1, nx + 1, 3), normals=normal)


def window(b, f, a, h, depth=0.19, rows=(0.72,), rail_height=0.0, blind=0.0, near=True):
    """A tall window behind the wall: reveals, a frame in two wings with a pane in each, and behind them the inner pane of a
    dark room."""
    (a0, a1), (h0, h1) = a, h
    b.box("stone", f, (a0 - 0.001, a0), (h0, h1), (-depth, 0), skip="ahHoO")
    b.box("stone", f, (a1, a1 + 0.001), (h0, h1), (-depth, 0), skip="AhHoO")
    b.box("stone", f, (a0, a1), (h1, h1 + 0.001), (-depth, 0), skip="aAHoO")
    b.box("stone", f, (a0, a1), (h0 - 0.001, h0), (-depth, 0.0), skip="aAhoO")
    g = -depth + 0.03
    w = 0.055
    mid = (a0 + a1) / 2
    levels = [h0, *(h0 + (h1 - h0) * r for r in rows), h1]
    if near:
        for x0, x1 in ((a0, mid), (mid, a1)):
            for y0, y1 in zip(levels[:-1], levels[1:]):
                glazing(b, f, (x0, x1), (y0, y1), g)
    inner = g - 0.06 if near else g
    # It is larger than the opening, so that no look past its edge ends in the hollow house.
    glazing(b, f, (a0 - 0.18, a1 + 0.18), (h0 - 0.1, h1 + 0.18), inner, material="pane", fine=False)
    for x0, x1 in ((a0, a0 + w), (a1 - w, a1), (mid - 0.055, mid + 0.055)):
        b.box("sash", f, (x0, x1), (h0, h1), (g, g + 0.05), skip="hHo")
    for y in (h0, h1 - 0.07, *(h0 + (h1 - h0) * r for r in rows)):
        b.box("sash", f, (a0 + w, a1 - w), (y, y + 0.07), (g, g + 0.05), skip="aAo")
    if blind > 0:
        b.box("curtain", f, (a0 + w, a1 - w), (h1 - (h1 - h0) * blind, h1), (inner + 0.012, inner + 0.015), skip="aAhHo")
    if rail_height > 0:
        o = -0.05
        b.box("iron", f, (a0, a1), (h0 + rail_height - 0.03, h0 + rail_height), (o - 0.02, o + 0.02))
        b.box("iron", f, (a0, a1), (h0 + 0.05, h0 + 0.075), (o - 0.012, o + 0.012))
        # A circle in the middle, and curls that swing out to both sides.
        t = np.linspace(0, 2 * np.pi, 17)[:-1]
        r = (rail_height - 0.12) / 2
        y = h0 + 0.075 + r
        b.tube("iron", f.at(mid + r * np.cos(t), y + r * np.sin(t), o), 0.012, 4, closed=True)
        s = np.linspace(0, 1, 14)
        half = (a1 - a0) / 2 - 0.02
        for side in (-1, 1):
            for flip in (-1, 1):
                b.tube("iron", f.at(mid + side * (r + (half - r) * s), y + flip * r * np.cos(1.5 * np.pi * s) * (1 - 0.25 * s), o), 0.011, 4)
        for x in (a0 + 0.012, a1 - 0.012):
            b.box("iron", f, (x - 0.01, x + 0.01), (h0, h0 + rail_height), (o - 0.012, o + 0.012), skip="hH")


def surround(b, f, a, h, wide=0.17, out=0.05):
    """The raised stone band around a window, in two steps."""
    (a0, a1), (h0, h1) = a, h
    for w, o0, o1 in ((wide, 0.0, 0.55 * out), (0.6 * wide, 0.55 * out, out)):
        b.box("stone", f, (a0 - w, a0), (h0, h1 + w), (o0, o1), skip="oh")
        b.box("stone", f, (a1, a1 + w), (h0, h1 + w), (o0, o1), skip="oh")
        b.box("stone", f, (a0, a1), (h1, h1 + w), (o0, o1), skip="oaA")


def wall(b, f, a, h, holes, o=0.0, material="stone"):
    """A wall with holes, each (a0, a1, h0, h1)."""
    xs = sorted({a[0], a[1], *(x for q in holes for x in q[:2])})
    ys = sorted({h[0], h[1], *(y for q in holes for y in q[2:])})
    for x0, x1 in zip(xs[:-1], xs[1:]):
        for y0, y1 in zip(ys[:-1], ys[1:]):
            if any(q[0] <= x0 and x1 <= q[1] and q[2] <= y0 and y1 <= q[3] for q in holes):
                continue
            b.quad(material, f.at(x0, y0, o), f.at(x1, y0, o), f.at(x1, y1, o), f.at(x0, y1, o))


def shop_pane(b, f, a, o, near):
    """The window of a shop, with a bar across it."""
    glazing(b, f, a, (0.35, 2.75), o, 0.0008, 0.0002, fine=near)
    b.box("display", f, a, (0.35, 2.75), (o - 0.05, o - 0.04), skip="aAhHo")
    b.box("black", f, a, (2.02, 2.08), (o - 0.02, o + 0.03), skip="aAo")


# Heights of the house.
SHOP_TOP, SLAB, STRING, SLAB2, CORNICE = 5.72, 6.52, 11.37, 14.9, 17.1


def bay(b, f, a, rng, near=True, opening=OPEN / 2, wide=0.60, shop="film", door=False, before=0.0, miter=(0.0, 0.0), turned=0.0):
    """One bay of the long house, `a` from its start to its end. What stands out begins `before` it, and `miter` is for
    corners as in `Bag.profile`. With `turned` the pane of the shop stands across the opening, and comes this much nearer for
    each meter that it goes in."""
    a0, a1 = a
    whole = (a0 - before, a1)
    ends = lambda o: (a0 - before - o * miter[0], a1 + o * miter[1])
    mid = (a0 + a1) / 2
    # The arcade: piers, and deep openings with a shop behind them.
    q0, q1 = mid - opening, mid + opening
    d = 0.75
    for x0, x1 in ((a0, q0), (q1, a1)):
        b.box("stone", f, (x0, x1), (0.0, 0.62), (-d, 0.05), skip="oh", edge=0.012)
        b.box("stone", f, (x0, x1), (0.62, 4.0), (-d, 0.0), skip="ohH")
        b.box("stone", f, (x0, x1), (4.0, SHOP_TOP), (-d, -0.05), skip="oH")
        b.box("stone", f, (x0, x1), (3.96, 4.04), (-0.02, 0.012), skip="o", edge=0.008)
    b.box("stone", f, (a0, a1), (SHOP_TOP, 5.86), (-d, -0.05), skip="oaA")
    # The shop: glass that mirrors the street, or a door in front of a lit wall, and below the arch a band and a blind.
    g = -0.27
    if door:
        b.box("lit_wall", f, (q0 + 0.5, q1), (0.0, 2.45), (g - 0.7, g - 0.68), skip="aAhHo")
        for x0, x1, y0, y1 in ((q0, q0 + 0.16, 0, 2.7), (q1 - 0.16, q1, 0, 2.7), (q0 + 0.16, q1 - 0.16, 2.4, 2.7), (q0 + 0.62, q0 + 0.70, 0, 2.4)):
            b.box("black", f, (x0, x1), (y0, y1), (g - 0.06, g + 0.03), skip="o")
    elif turned:
        deep = -1.18
        t = q1 - turned * (g - deep)
        way = f.at(q1, 0, g) - f.at(t, 0, deep)
        shop_pane(b, Frame(f.at(t, 0, deep), unit(way), np.cross(unit(way), [0, 1, 0])), (0, np.linalg.norm(way)), 0.0, near)
    else:
        shop_pane(b, f, (q0, q1), g, near)
    b.box("transom", f, (q0, q1), (2.72, 4.0), (g - 0.02, g + 0.05), skip="aAo")
    b.box("black", f, (q0, q1), (0.0, 0.35), (g - 0.02, g + 0.06), skip="aAo")
    b.box(shop, f, (q0, q1), (4.0, SHOP_TOP), (g - 0.02, g + 0.04), skip="aAoH", uv=lambda x, y, z: np.stack([(x - a0) / BAY * 1.55, 1 - (y - 4.0) / (SHOP_TOP - 4.0)], 1))
    b.box("transom", f, (q0, q1), (3.95, 4.05), (g - 0.02, g + 0.08), skip="aAo")
    for x in (q0, q1 - 0.05):
        b.box("black", f, (x, x + 0.05), (0, 4.0), (g - 0.02, g + 0.06), skip="ohH")
    # The balcony on its corbels.
    b.profile("stone", f, [(5.80, -0.05), (5.90, 0.03), (5.95, 0.05), (6.0, 0.05)], whole, miter=miter)
    b.box("soot", f, (a0, a1), (6.0, 6.52), (-0.1, 0.0), skip="oaAhH")
    b.box("soot", f, (a0, a1), (6.50, 6.515), (0.0, 0.62), skip="oaAH")
    n = round((a1 - a0) / 0.47)
    for k in range(n):
        x = a0 + (a1 - a0) * (k + 0.5) / n
        corbel = [(5.90, 0.0), (5.91, 0.13), (5.97, 0.2), (6.06, 0.23), (6.13, 0.24), (6.17, 0.32), (6.24, 0.45), (6.33, 0.54), (6.42, 0.58), (6.42, 0.0)]
        b.profile("trim", f, corbel, (x - 0.095, x + 0.095), caps=True)
        b.box("trim", f, (x - 0.12, x + 0.12), (6.42, 6.52), (0, 0.63), skip="oH")
    b.profile("stone", f, [(6.52, 0.0), (6.52, 0.72), (6.57, 0.74), (6.6, 0.8), (6.74, 0.82), (6.74, 0.0)], whole, miter=miter)
    rail(b, f, ends(0.74), 6.74, 0.74, every=0.125 if near else 0.25, both=miter[1] > 0)
    # The first floor, with a small roof above each window.
    w0, w1 = mid - wide, mid + wide
    window(b, f, (w0, w1), (6.76, 9.64), blind=rng.choice([0, 0, 0.3, 0.9]), near=near)
    surround(b, f, (w0, w1), (6.76, 9.64))
    b.profile("stone", f, [(10.02, 0.0), (10.08, 0.05), (10.14, 0.09), (10.18, 0.19), (10.27, 0.21), (10.31, 0.27), (10.36, 0.28), (10.36, 0.0)], (w0 - 0.56, w1 + 0.56), caps=True)
    b.box("trim_dark", f, (w0 - 0.54, w1 + 0.54), (10.172, 10.178), (0.0, 0.17), skip="H")
    b.profile("lead", f, [(10.36, 0.29), (10.375, 0.29), (10.42, 0.0)], (w0 - 0.565, w1 + 0.565))
    # The second floor on its string course.
    b.profile("stone", f, [(11.05, 0.0), (11.11, 0.04), (11.2, 0.05), (11.24, 0.12), (11.32, 0.14)], whole, miter=miter)
    b.profile("lead", f, [(11.32, 0.155), (11.34, 0.155), (11.39, 0.0)], whole, miter=miter)
    window(b, f, (w0, w1), (11.42, 13.77), rows=(), rail_height=0.45, blind=rng.choice([0, 0, 0.25, 0.6]), near=near)
    surround(b, f, (w0, w1), (11.42, 13.77), 0.15)
    # The cornice below the upper balcony, with its teeth.
    b.profile("stone", f, [(14.06, 0.0), (14.13, 0.05), (14.22, 0.08), (14.26, 0.12), (14.5, 0.12)], whole, miter=miter)
    n = round((a1 - a0) / 0.19)
    for k in range(n):
        x = a0 + (a1 - a0) * (k + 0.5) / n
        b.box("trim", f, (x - 0.052, x + 0.052), (14.385, 14.52), (0.1, 0.30), skip="oH")
    b.profile("stone", f, [(14.5, 0.0), (14.5, 0.46), (14.62, 0.5), (14.68, 0.56), (14.86, 0.6), (14.9, 0.6), (14.9, 0.0)], whole, miter=miter)
    rail(b, f, ends(0.52), 14.95, 0.52, every=0.125 if near else 0.25, both=miter[1] > 0)
    window(b, f, (w0, w1), (15.0, 16.57), rows=(), blind=rng.choice([0, 0.2]), near=near)
    surround(b, f, (w0, w1), (15.0, 16.57), 0.14)
    b.profile("stone", f, [(17.05, 0.0), (17.1, 0.05), (17.18, 0.06), (17.24, 0.16), (17.38, 0.2), (17.42, 0.36), (17.5, 0.4)], whole, miter=miter)
    b.profile("zinc", f, [(17.5, 0.4), (17.58, 0.42), (17.58, -0.5), (17.6, -0.5)], whole, miter=miter)
    rail(b, f, ends(0.24), 17.58, 0.24, 0.86, every=0.125 if near else 0.25, both=miter[1] > 0)
    # The roof with a dormer.
    slope = [(17.6, -0.35), (20.9, -1.65)]
    b.profile("slate", f, slope, whole, miter=miter)
    b.profile("zinc", f, [(20.9, -1.6), (21.0, -1.6), (21.05, -1.75), (21.9, -5.5)], whole, miter=miter)
    e0, e1 = mid - 0.62, mid + 0.62
    face = -0.42
    wall(b, f, (e0, e1), (17.7, 19.35), [(mid - 0.42, mid + 0.42, 17.75, 19.15)], face, "dormer")
    window(b, Frame(f.at(0, 0, face), f.along, f.out), (mid - 0.42, mid + 0.42), (17.75, 19.15), 0.12, rows=(), blind=rng.choice([0, 0.5, 1.0]), near=near)
    for x, side in ((e0, "oAhH"), (e1, "oahH")):
        b.box("slate", f, (x - 0.01, x + 0.01), (17.7, 19.35), (-1.6, face), skip=side)
    b.profile("dormer", f, [(19.3, face - 0.02), (19.32, face + 0.12), (19.42, face + 0.16), (19.44, face + 0.16)], (e0 - 0.14, e1 + 0.14), caps=True)
    # Its gable and the two halves of its roof.
    lo, hi, back = 19.44, 19.9, -1.9
    p = [f.at(e0 - 0.14, lo, face + 0.1), f.at(e1 + 0.14, lo, face + 0.1), f.at(mid, hi, face + 0.1)]
    b.add("dormer", p, np.repeat(np.asarray(f.out, np.float64)[None], 3, 0), np.zeros((3, 2)), [(0, 1, 2)])
    for x in (e0 - 0.14, e1 + 0.14):
        q = [f.at(x, lo, face + 0.16), f.at(mid, hi, face + 0.16), f.at(mid, hi, back), f.at(x, lo, back)]
        b.quad("dormer", *q)
    # The thin walls between the bays' windows.
    holes = [(w0, w1, 6.76, 9.64), (w0, w1, 11.42, 13.77), (w0, w1, 15.0, 16.57)]
    wall(b, f, (a0, a1), (6.5, 17.1), holes)
    # A cage of iron on top of most dormers.
    if rng.random() < 0.8:
        far = face - 1.3
        for y in (20.05, 20.4):
            for x in (mid - 0.55, mid + 0.52):
                b.box("iron", f, (x, x + 0.025), (y, y + 0.025), (far, face - 0.25))
            for o in (far, face - 0.28):
                b.box("iron", f, (mid - 0.55, mid + 0.545), (y, y + 0.025), (o, o + 0.025))
        for x in (mid - 0.55, mid + 0.52):
            for o in (far, face - 0.28):
                b.box("iron", f, (x, x + 0.025), (19.5, 20.4), (o, o + 0.025))


def long_house(b):
    rng = np.random.default_rng(3)
    f = Frame((STREET, 0, CORNER), (0, 0, -1), (1, 0, 0))
    first = FIRST
    # Halves of the angles at the corner, as tangents.
    turn = (0.447, 0.382)
    for k in range(len(honore_textures.BAYS)):
        one = Bag()
        bay(one, f, (first + k * BAY, first + (k + 1) * BAY), rng, near=k < 14, shop="film_ochre" if k == 0 else "film", door=k % 2 == 1 and k < 12, turned={0: 0.802, 2: 0.766}.get(k, 0.0), before=0.0 if k else first, miter=(0.0 if k else turn[0], 0.0))
        b.take(one, names={"stone": "stone_near"} if k < 8 else {})
    end = first + len(honore_textures.BAYS) * BAY
    b.box("stone", f, (end, end + 0.4), (0, 17.5), (-6, 0.05), skip="oh")
    b.box("stone_near", f, (0, first), (0, 4.0), (-1, 0.0), skip="ohA")
    b.box("stone_near", f, (0, first), (4.0, SHOP_TOP + 0.14), (-1, -0.05), skip="ohA")
    b.box("stone_near", f, (0, first), (SHOP_TOP + 0.14, 17.1), (-1, 0.0), skip="ohA")
    b.box("plate", f, (0.26, 0.60), (2.30, 2.75), (0.0, 0.012), skip="o", uv=lambda x, y, z: np.stack([(x - 0.26) / 0.34, 1 - (y - 2.30) / 0.45], 1))
    # The cut corner.
    along = unit(np.array([-19.04 - -16.16, 0, -32.72 - -35.3]))
    g = Frame((STREET, 0, CORNER), along, (-along[2], 0, along[0]))
    if g.out[0] < 0:
        g.out = -g.out
    one = Bag()
    bay(one, g, (0.0, 4.6), rng, opening=1.32, wide=0.63, shop="shutter", miter=turn)
    # Lamps on the ceiling of an office on the first floor, between the two panes of its window.
    for a, wide, h in ((1.87, 0.37, 9.04), (1.87, 0.37, 8.67), (2.36, 0.12, 8.67), (2.50, 0.38, 8.08), (1.87, 0.37, 7.84), (2.36, 0.52, 7.80), (1.87, 0.37, 7.71), (2.36, 0.52, 7.67), (2.60, 0.28, 7.12)):
        one.box("tubelight", g, (a, a + wide), (h, h + 0.018), (-0.20, -0.19), skip="aAhHo")
    b.take(one, names={"stone": "stone_corner"})
    h = Frame(g.at(4.6, 0, 0), (-1, 0, 0), (0, 0, 1))
    for k in range(5):
        bay(b, h, (k * BAY, (k + 1) * BAY), rng, near=False, miter=(0.0 if k else turn[1], 0.0))
    b.box("roof", Frame((STREET, 0, CORNER), (0, 0, -1), (1, 0, 0)), (1.0, end), (20.8, 20.9), (-14, -5), skip="hoO")


def plain_house(b, f, length, floors, rng, stone="stone_far", height=3.2, bay_width=2.7, first=3.6, roof=True, depth=9.0, glass=False):
    """A house that is only seen from far away or in reflections. With `glass` its windows throw sunlight across the street,
    for which their panes have to be flat."""
    n = max(int(length / bay_width), 1)
    w = length / n
    top = first + floors * height
    for k in range(n):
        a0 = k * w
        mid = a0 + w / 2
        holes = [(mid - 0.95, mid + 0.95, 0.4, first - 0.5)] + [(mid - 0.52, mid + 0.52, first + i * height + 0.35, first + i * height + 2.45) for i in range(floors)]
        wall(b, f, (a0, a0 + w), (0, top), holes, material=stone)
        for i, q in enumerate(holes):
            glazing(b, f, q[:2], q[2:], -0.25, material="pane", fine=False)
            if glass:
                glazing(b, f, q[:2], q[2:], -0.22, lean=0.0, fine=False)
            for x in (q[0], q[1] - 0.05, mid - 0.04):
                b.box("sash", f, (x, x + 0.06), q[2:], (-0.25, -0.2), skip="hHo")
            b.box(stone, f, (q[0] - 0.001, q[0]), q[2:], (-0.26, 0), skip="ahHoO")
            b.box(stone, f, (q[1], q[1] + 0.001), q[2:], (-0.26, 0), skip="AhHoO")
            b.box(stone, f, q[:2], (q[3], q[3] + 0.001), (-0.26, 0), skip="aAHoO")
            if i:
                b.box("iron", f, (q[0] - 0.1, q[1] + 0.1), (q[2] + 0.8, q[2] + 0.84), (0.08, 0.12))
                for x in np.arange(q[0] - 0.08, q[1] + 0.1, 0.15):
                    b.box("iron", f, (x, x + 0.018), (q[2] - 0.05, q[2] + 0.82), (0.09, 0.108), skip="hH")
                b.box(stone, f, (q[0] - 0.15, q[1] + 0.15), (q[2] - 0.16, q[2] - 0.05), (0, 0.18), skip="o")
    b.box(stone, f, (0, length), (first - 0.1, first + 0.05), (0, 0.14), skip="o")
    b.box(stone, f, (0, length), (top - 0.35, top), (0, 0.4), skip="o")
    if roof:
        b.profile("slate", f, [(top, 0.1), (top + 3.0, -1.4), (top + 3.4, -4.5)], (0, length))
        for k in range(n):
            mid = (k + 0.5) * w
            b.box("dormer", f, (mid - 0.55, mid + 0.55), (top + 0.3, top + 2.1), (-1.6, -0.1), skip="oh")
            b.box("pane", f, (mid - 0.4, mid + 0.4), (top + 0.5, top + 1.9), (-0.1, -0.09), skip="aAhHo")
    b.box(stone, f, (0, length), (0, top), (-depth, 0.1 - depth), skip="o")
    for a, side in ((0, "Ah"), (length, "ah")):
        b.box(stone, f, (a - 0.01, a + 0.01), (0, top), (-depth, 0), skip=side)


def arcade_house(b, origin, heading, length, size=1.0, width=3.1, depth=9.0, glass=False, open_=0.3226, rise=None, stone="stone_sun"):
    """A long house with arches, whose front runs from `origin` along `heading`, clockwise from the street, with the house
    on the right. It is only mirrored, by panes that look along it, so its openings are flat and still show from the side.
    `open_` is half the width of an arch as a share of its bay, `rise` its height above the piers, and `glass` is as for
    `plain_house`."""
    whole, b = b, Bag()
    f = Frame((0, 0, 0), (0, 0, -1), (-1, 0, 0))
    length /= size
    n = int(length / width)
    width = length / n
    r, half, top = open_ * width, 0.187 * width, 5.1
    rise = rise or r
    spring = top - 0.55 - rise
    for k in range(n):
        a0, a1 = k * width, (k + 1) * width
        mid = (a0 + a1) / 2
        t = np.linspace(np.pi, 0, 13)
        x, y = mid + r * np.cos(t), spring + rise * np.sin(t)
        for x0, x1 in ((a0, mid - r), (mid + r, a1)):
            b.box("stone_sun", f, (x0, x1), (0, spring), (-0.03, 0), skip="ohH")
            b.quad("stone_sun", f.at(x0, spring), f.at(x1, spring), f.at(x1, top), f.at(x0, top))
            b.box("stone_sun", f, (x0, x1), (spring - 0.16, spring), (-0.5, 0.06), skip="o")
        for i in range(12):
            b.quad("stone_sun", f.at(x[i], y[i]), f.at(x[i + 1], y[i + 1]), f.at(x[i + 1], top), f.at(x[i], top))
        b.box("dark", f, (mid - r, mid + r), (0, spring + rise), (-0.08, -0.04), skip="aAhHo")
        holes = [(mid - half, mid + half, h0, h1) for h0, h1 in ((6.0, 8.75), (9.75, 12.0), (13.0, 14.7))]
        wall(b, f, (a0, a1), (top, 15.3), holes, material="stone_sun")
        for q in holes:
            b.box("shopglass", f, q[:2], q[2:], (-0.04, -0.03), skip="aAhHo")
            for x0, x1, y0, y1 in ((0, 0.07, 0, 1), (0.93, 1, 0, 1), (0.46, 0.54, 0, 1), (0, 1, 0, 0.03), (0, 1, 0.70, 0.73), (0, 1, 0.97, 1)):
                b.box("sash", f, (q[0] + x0 * (q[1] - q[0]), q[0] + x1 * (q[1] - q[0])), (q[2] + y0 * (q[3] - q[2]), q[2] + y1 * (q[3] - q[2])), (-0.03, -0.015), skip="aAhHo")
            for x0, x1, y0, y1 in ((q[0] - 0.16, q[0], q[2], q[3] + 0.16), (q[1], q[1] + 0.16, q[2], q[3] + 0.16), (q[0], q[1], q[3], q[3] + 0.16)):
                b.box("stone_sun", f, (x0, x1), (y0, y1), (0, 0.05), skip="o")
            for y in (0.0, 0.45, 0.9):
                b.box("iron", f, (q[0] - 0.05, q[1] + 0.05), (q[2] + y, q[2] + y + 0.04), (0.06, 0.09), skip="aAo")
            if glass:
                glazing(b, f, q[:2], q[2:], -0.01, lean=0.0, fine=False)
    along = (0, length)
    b.profile("stone_sun", f, [(top, 0.0), (top, 0.08), (5.3, 0.1), (5.36, 0.3), (5.5, 0.5), (5.8, 0.75), (5.95, 0.75), (5.95, 0.0)], along)
    b.box("dark", f, along, (5.95, 6.8), (0.66, 0.68), skip="aAhHo")
    b.profile("stone_sun", f, [(9.05, 0.0), (9.05, 0.1), (9.2, 0.25), (9.3, 0.25), (9.35, 0.0)], along)
    b.profile("stone_sun", f, [(15.0, 0.0), (15.0, 0.1), (15.2, 0.4), (15.4, 0.5), (15.4, 0.0)], along)
    b.profile("slate", f, [(15.4, 0.1), (18.6, -min(1.5, depth)), (19.2, -min(6.0, depth))], along)
    for a, side in ((0, "Ah"), (length, "ah")):
        b.box("stone_sun", f, (a - 0.01, a + 0.01), (0, 15.4), (-depth, 0), skip=side)
    b.box("stone_sun", f, along, (0, 15.4), (-depth, 0.1 - depth), skip="o")
    whole.take(b, turn_y(heading), origin, size, names={"stone_sun": stone})


def end_house(b, rng):
    """The house at the corner where the street ends, with balconies along two of its floors, a taller one behind it, and a
    flag on a roof."""
    seen = honore_people.seen
    p, corner, q = seen(752, 727, -166.0), seen(805, 727, -166.0), seen(823, 727, -205.0)
    for start, stop, side in ((p, corner, 1), (corner, q, 1)):
        way = unit((stop - start) * (1, 0, 1))
        f = Frame((start[0], 0, start[2]), way, np.cross(way, [0, 1, 0]))
        if f.out[2] < 0:
            f.out = -f.out
        length = np.linalg.norm((stop - start) * (1, 0, 1))
        n = max(round(length / 2.9), 1)
        w = length / n
        for k in range(n):
            mid = (k + 0.5) * w
            holes = [(mid - 0.95, mid + 0.95, 0.0, 4.2), (mid - 0.6, mid + 0.6, 5.5, 8.0), (mid - 0.6, mid + 0.6, 8.75, 10.3), (mid - 0.55, mid + 0.55, 11.2, 13.0)]
            wall(b, f, (k * w, (k + 1) * w), (0, 13.4), holes, material="stone_haze")
            for i, (x0, x1, y0, y1) in enumerate(holes):
                glazing(b, f, (x0, x1), (y0, y1), -0.25, material="pane", fine=False)
                b.box("dark", f, (x0, x1), (y0, y1), (-0.3, -0.27), skip="aAhHo")
                if i:
                    for x in (x0, x1 - 0.12, mid - 0.07):
                        b.box("sash", f, (x, x + 0.14), (y0, y1), (-0.25, -0.2), skip="hHo")
                    if rng.random() < 0.5:
                        b.box("curtain", f, (x0, x1), (y0 + (y1 - y0) * rng.uniform(0.2, 0.7), y1), (-0.24, -0.23), skip="aAhHo")
                b.box("stone_haze", f, (x0 - 0.16, x1 + 0.16), (y1, y1 + 0.16), (0, 0.08), skip="o")
            b.box("dormer", f, (mid - 0.6, mid + 0.6), (13.7, 15.6), (-1.9, -0.5), skip="oh")
            b.box("pane", f, (mid - 0.42, mid + 0.42), (13.9, 15.3), (-0.5, -0.49), skip="aAhHo")
        for h, out in ((5.2, 0.75), (8.3, 0.12), (10.75, 0.6), (13.4, 0.3)):
            b.profile("stone_haze", f, [(h - 0.35, 0.0), (h - 0.3, out * 0.4), (h - 0.1, out), (h, out), (h, 0.0)], (0, length), caps=True)
        for h, out in ((5.2, 0.7), (10.75, 0.55), (13.4, 0.25)):
            b.box("iron", f, (0, length), (h + 0.9, h + 0.96), (out - 0.04, out))
            for x in np.arange(0, length, 0.2):
                b.box("iron", f, (x, x + 0.03), (h, h + 0.9), (out - 0.03, out), skip="hH")
        b.profile("slate", f, [(13.4, -0.1), (17.0, -1.7), (17.6, -5.0)], (0, length))
        b.box("stone_haze", f, (0, length), (0, 13.4), (-9.0, -8.9), skip="o")
    # The taller house behind it, whose roof mirrors the sky.
    p, q = seen(806, 727, -235.0), seen(870, 727, -235.0)
    f = Frame((p[0], 0, p[2]), (1, 0, 0), (0, 0, 1))
    plain_house(b, f, q[0] - p[0], 3, rng, stone="stone_haze", roof=False)
    length = q[0] - p[0]
    b.profile("roof_blue", f, [(13.2, 0.1), (18.4, -2.6), (19.2, -6.0)], (0, length))
    for x in np.arange(1.2, length, 2.7):
        b.box("dormer", f, (x - 0.6, x + 0.6), (13.6, 15.7), (-2.0, -0.1), skip="oh")
        b.box("pane", f, (x - 0.42, x + 0.42), (13.9, 15.4), (-0.1, -0.09), skip="aAhHo")
    # The flag hangs from its pole.
    p = seen(769.5, 578, -195.0)
    b.tube("iron", [p, p + (0, 5.0, 0)], 0.05, 6)
    for k, name in enumerate(("flag_blue", "white", "flag_red")):
        i, j = np.linspace(k, k + 1, 8)[None], np.linspace(0, 1, 8)[:, None]
        b.sheet(name, np.stack(np.broadcast_arrays(p[0] - (0.72 - 0.18 * j) * i, p[1] + 4.2 - 1.9 * j - 0.28 * i * i ** 0.5, p[2] + 0.16 * np.sin(2.4 * i + j)), 2))


def other_houses(b):
    rng = np.random.default_rng(8)
    # Across the street and nearer than the corner. The sun comes through the gap before them, also to the ground behind the
    # camera, which lights all that faces it.
    left = lambda z: Frame((STREET, 0, z), (0, 0, -1), (1, 0, 0))
    plain_house(b, left(62.0), 46.0, 5, rng)
    # On this side, farther up the street.
    side = Frame((2.45, 0, 14.0), CAFE.along, CAFE.out)
    right = lambda z, x: Frame((x, 0, z), (0, 0, -1), (-1, 0, 0))
    plain_house(b, right(-44.0, -0.42), 29.0, 6, rng, stone="stone_sun", height=3.4, glass=True)
    # A sunny front that the shop windows facing this way mirror. They show it from so far to the side that its bays have to be
    # wide.
    start, end = np.array([176.0, 0, 107.0]), np.array([35.6, 0, -1.9])
    way = unit(end - start)
    arcade_house(b, start, np.degrees(np.arctan2(way[0], -way[2])) % 360, np.linalg.norm(end - start), size=0.8, width=11.5, depth=1.5, open_=0.41, rise=1.3, stone="stone_front")
    arcade_house(b, (-0.42, 0, -74.0), 0.0, 100.0, size=1.4, glass=True)
    # The upper floors of the houses next to the café, which the windows at the cut corner mirror: one with a dark roof, and a
    # higher one behind it. The shop at the corner mirrors the sunny front through the gap below them.
    arcade_house(b, (0.2, 6.5, -13.6), 0.0, 30.0, size=0.38, depth=1.5, glass=True)
    b.profile("slate", right(-13.6, 0.2), [(12.3, 0.1), (15.3, -1.4)], (0, 30.0))
    arcade_house(b, (3.5, 14.5, -13.6), 0.0, 30.0, size=0.55, depth=1.5, glass=True)
    b.box("stone_sun", right(-34.0, 0.2), (0, 9.6), (0, 6.5), (-1.2, 0))
    # The windows of the parked cars mirror the shop next to the café.
    shop, w = right(-13.6, 0.2), 5.4
    wall(b, shop, (0, w), (0, 6.5), [(0.4, 2.55, 0, 3.6), (2.85, 5.0, 0, 3.6), (0.95, 2.0, 4.1, 6.3), (3.4, 4.45, 4.1, 6.3)], material="stone_sun")
    b.box("stone_sun", shop, (w - 0.02, w), (0, 6.5), (-1.2, 0), skip="ahH")
    for x0, x1 in ((0.4, 2.55), (2.85, 5.0)):
        b.box("cladding", shop, (x0, x1), (3.0, 3.6), (-0.3, 0.04), skip="oH")
        b.box("shopglass", shop, (x0, x1), (0.5, 3.0), (-0.3, -0.28), skip="aAhHo")
        b.box("black", shop, (x0, x1), (0, 0.5), (-0.3, -0.2), skip="aAo")
        b.box("black", shop, ((x0 + x1) / 2 - 0.04, (x0 + x1) / 2 + 0.04), (0.5, 3.0), (-0.3, -0.2), skip="ohH")
    for x0, x1 in ((0.95, 2.0), (3.4, 4.45)):
        b.box("shopglass", shop, (x0, x1), (4.1, 6.3), (-0.2, -0.18), skip="aAhHo")
        for q0, q1 in ((x0, x0 + 0.07), ((x0 + x1) / 2 - 0.05, (x0 + x1) / 2 + 0.05), (x1 - 0.07, x1)):
            b.box("sash", shop, (q0, q1), (4.1, 6.3), (-0.18, -0.14), skip="ohH")
    # Where the street ends, a square and houses across it.
    end_house(b, rng)
    one, f = Bag(), Frame((-3.5, 0, -182.0), (0.42, 0, -0.9075), (-0.9075, 0, -0.42))
    for k in range(8):
        bay(one, f, (k * BAY, (k + 1) * BAY), rng, near=False)
    b.take(one, names={"stone": "stone_far"})
    plain_house(b, Frame((-24.0, 0, -250.0), (1, 0, 0), (0, 0, 1)), 60.0, 5, rng)
    # Behind the camera, and along the street that begins across from the café. They keep the light of the low sky out.
    plain_house(b, right(62.0, 2.6), 48.0, 5, rng)
    plain_house(b, Frame((8.0, 0, 62.0), (-1, 0, 0), (0, 0, -1)), 30.0, 5, rng)
    b.box("stone_far", side, (0, 8.0), (0, 4.3), (-9, 0), skip="o")
    plain_house(b, Frame((STREET, 0, 16.0), (-1, 0, 0), (0, 0, -1)), 34.0, 4, rng)
    plain_house(b, Frame((STREET - 44.0, 0, -15.5), (1, 0, 0), (0, 0, 1)), 20.0, 3, rng)
    plain_house(b, Frame((-105.0, 0, 30.0), (0, 0, -1), (1, 0, 0)), 80.0, 4, rng)


# --- The ground


def ground(b):
    # Earth below all of it, for what looks through the joints.
    b.box("black", Frame((0, 0, 0), (0, 0, -1), (1, 0, 0)), (-190, 260), (-0.31, -0.3), (-80, 260), skip="aAhoO")
    b.box("road", Frame((0, 0, 0), (0, 0, -1), (1, 0, 0)), (-50, 260), (ROAD - 0.1, ROAD), (STREET + 2.6, CURB - 0.29), skip="aAhoO")
    f = Frame((0, 0, 0), (0, 0, -1), (1, 0, 0))
    b.box("gutter", f, (-50, 170), (ROAD - 0.1, ROAD + 0.002), (CURB - 0.55, CURB - 0.29), skip="aAhoO")
    b.box("curb", f, (-50, 170), (ROAD - 0.1, 0.0), (CURB - 0.29, CURB), edge=0.012, skip="aAho")
    b.box("curb", f, (-50, 170), (ROAD - 0.1, 0.0), (STREET + 2.6, STREET + 2.9), edge=0.012, skip="aAho")
    # Near the camera the slabs have sharper pictures.
    for material, (a0, a1), wide in (("slabs", (-6.0, 1.0), 8.0), ("slabs_near", (1.0, 1.0 + 16 / 3), 16 / 3), ("slabs_mid", (1.0 + 16 / 3, 17.0), 8.0), ("slabs", (17.0, 26.0), 8.0)):
        b.box(material, f, (a0, a1), (-0.1, 0.0), (CURB, CURB + wide), skip="aAhoO")
    b.box("slabs", f, (1.0, 1.0 + 16 / 3), (-0.1, 0.0), (CURB + 16 / 3, CURB + 8.0), skip="aAhoO")
    b.box("slabs_far", f, (26.0, 170.0), (-0.1, 0.0), (CURB, 8.0), skip="aAhoO")
    b.box("slabs_far", f, (-50.0, -6.0), (-0.1, 0.0), (CURB, 8.0), skip="aAhoO")
    b.box("slabs_far", f, (-50, 170), (-0.1, 0.0), (STREET - 1.2, STREET + 2.6), skip="aAhoO")
    # The square that the panes across the street mirror.
    b.box("slabs_far", f, (-190, 60), (-0.15, -0.05), (7.9, 260.0), skip="aAhoO")
    b.box("road", f, (17, 35.5), (ROAD - 0.1, ROAD - 0.001), (STREET - 60, STREET + 2.7), skip="aAhoO")
    b.box("slabs_far", f, (-16.5, -3), (ROAD - 0.1, ROAD), (STREET - 60, STREET - 1.1), skip="aAhoO")
    b.box("road", f, (-3, 15.5), (ROAD - 0.1, ROAD - 0.001), (STREET - 60, STREET + 2.7), skip="aAhoO")


# --- The café


def profile(b, f, a, h, o, skip="hH"):
    """An upright bar of the frames, with a groove along its front."""
    (a0, a1), (o0, o1) = a, o
    m = a0 + 0.36 * (a1 - a0)
    b.box("black", f, (a0 + 0.004, a1 - 0.004), h, (o0, o1 - 0.009), skip=skip + "aAo")
    for x0, x1 in ((a0, m - 0.003), (m + 0.003, a1)):
        b.box("frame", f, (x0, x1), h, o, edge=0.0025, skip=skip)


def cafe_front(b):
    f = CAFE
    top, fascia, upper = 2.98, 3.17, 3.4
    b.box("frame", f, (-6, 9.75), (top, fascia), (-0.1, 0.05), edge=0.004, skip="aAo")
    b.box("frame", f, (-6, 9.75), (fascia, upper), (-0.1, 0.1), edge=0.004, skip="aAo")
    b.box("frame", f, (-6, 9.75), (top - 0.035, top - 0.012), (0.045, 0.062), skip="aAo")
    # The windows above, and the dark ceiling of the terrace.
    b.box("glass", f, (-6, 9.75), (upper, 4.05), (-0.02, -0.015), skip="aAhHo")
    b.box("frame", f, (-6, 9.75), (4.05, 4.4), (-0.1, 0.06), skip="aAo")
    posts = [3.41, 4.33, 5.43, 6.5, 7.5, 8.46, 9.66]
    for i, a in enumerate(posts):
        profile(b, f, (a - 0.022, a + 0.022), (0, top), (-0.05, 0.07))
        b.box("frame", f, (a - 0.03, a + 0.03), (upper, 4.05), (-0.04, 0.04), edge=0.003, skip="hH")
        if i + 1 < len(posts):
            q = posts[i + 1]
            m = 0.045
            for x in (a + 0.026, q - 0.026 - m):
                profile(b, f, (x, x + m), (0.02, top - 0.03), (-0.045, 0.012))
            for y0, y1 in ((0.02, 0.22), (top - 0.1, top - 0.035)):
                b.box("frame", f, (a + 0.04 + m, q - 0.04 - m), (y0, y1), (-0.03, 0.035), edge=0.004, skip="aA")
            b.box("glass", f, (a + 0.1, q - 0.1), (0.22, top - 0.1), (0.0, 0.005), skip="aAhHo")
            b.box("frame", f, (a + 0.115, a + 0.14), (1.35, 1.62), (0.05, 0.075), edge=0.004)
    # Doors that are folded back stand in front of each other.
    for k, (a0, a1, o, wide) in enumerate(((3.44, 4.12, 0.265, 0.075), (3.4, 4.08, 0.155, 0.036), (3.36, 4.04, 0.21, 0.036))):
        h = 2.48 - (0.03 if k else 0)
        for x0, x1 in ((a0, a0 + wide), (a1 - 0.075, a1)):
            profile(b, f, (x0, x1), (0.02, h), (o - 0.022, o + 0.022), skip="")
        for y0, y1 in ((0.02, 0.2), (h - 0.085, h)):
            b.box("frame", f, (a0 + wide, a1 - 0.075), (y0, y1), (o - 0.022, o + 0.022), edge=0.004, skip="aA")
        b.box("glass", f, (a0 + wide, a1 - 0.075), (0.2, h - 0.085), (o - 0.003, o + 0.003), skip="aAhHo")
    # The edge of the wall beside the camera, which the sun catches, and leaves of the door that are folded up behind it.
    b.box("frame", f, (3.105, 3.16), (0, top), (-0.3, 0.096), edge=0.004, skip="hH")
    b.tube("black", [f.at(3.06, 0, 0.055), f.at(3.06, 3.4, 0.055)], 0.03, 20)
    b.box("frame", f, (3.283, 3.303), (0, top), (-0.3, 0.165), edge=0.002, skip="hH")
    b.box("panel", f, (3.28, 3.284), (0, top), (-0.3, 0.162), skip="hH")
    for o0, o1 in ((-0.02, 0.03), (0.034, 0.084), (0.088, 0.119), (0.123, 0.157)):
        b.box("panel", f, (3.2765, 3.28), (0, top), (o0, o1), skip="hH")
    for h in (0.62, 1.62, 2.52):
        b.box("panel", f, (3.268, 3.28), (h - 0.045, h + 0.045), (0.05, 0.125), edge=0.002)
    # The sides of the posts that face each other get little light, and are dirtier.
    b.split("frame", "frame_side", lambda n: n @ f.out < 0.6)
    for v in (575, 772, 927):
        c = honore_people.seen(1988, v, -3.105)
        b.box("steel", Frame(c, (1, 0, 0), (0, 0, 1)), (-0.03, 0.04), (-0.02, 0.02), (-0.004, 0.004), edge=0.002)


def grid01(rows, cols):
    """Texture coordinates from one corner of a sheet to the other."""
    return np.stack(np.meshgrid(np.linspace(0, 1, cols), np.linspace(0, 1, rows)), 2)


def awning(b):
    """The red canvas over the terrace: a slope that hangs a little between its bars, a hem with waves, arms, and the
    flank at the far end."""
    f = CAFE
    a0, a1 = -4.0, 9.7
    front, bar = (3.40, 2.103), (3.44, 2.09)
    back = (3.86, 1.0)
    na, no = 180, 26
    u = np.linspace(0, 1, na)[None]
    v = np.linspace(0, 1, no)[:, None]
    a = a0 + (a1 - a0) * u
    sag = -0.055 * np.sin(np.pi * v) - 0.012 * np.sin(np.pi * v) * np.cos(a * 4.2) - 0.007 * np.sin(np.pi * v) * np.sin(a * 11.3 + 3.5 * v)
    ripple = 0.002 * np.sin(a * 23 + 3 * v) * (1 - v) + 0.003 * np.sin(a * 9.0 + 1.0)
    h = front[0] + (back[0] - front[0]) * v + sag + ripple
    o = front[1] + (back[1] - front[1]) * v
    b.sheet("canvas", f.at(a, h, o))
    # Letters on its outside let less light through.
    for x in np.arange(a1 - 0.7, a0 + 4.0, -5.1):
        cut, rows = slice(*np.searchsorted(a[0], [x - 4.4, x])), slice(3, 21)
        uv = np.stack(np.broadcast_arrays((x - a[:, cut]) / 4.4, np.linspace(1, 0, 18)[:, None]), 2)
        b.sheet("print_slope", f.at(a[:, cut], (h - 0.004)[rows, cut], np.broadcast_to(o, h.shape)[rows, cut]), uv)
    # Its seams are double, so they let less light through.
    for x in np.arange(a0 + 0.6, a1, 1.2):
        i = np.linspace(0.0, 1, 24)
        hh = front[0] + (back[0] - front[0]) * i - 0.055 * np.sin(np.pi * i) - 0.012 * np.sin(np.pi * i) * np.cos(x * 4.2) - 0.004
        b.sheet("seam", np.stack([f.at(x - 0.018, hh, front[1] + (back[1] - front[1]) * i), f.at(x + 0.018, hh, front[1] + (back[1] - front[1]) * i)]))
    # The hem, which hangs from the bar in front.
    v = np.linspace(0, 1, 14)[:, None]
    a = np.linspace(a0, a1, 420)[None]
    wave = lambda a, v: v * (0.005 * np.sin(a * 5.1) + 0.002 * np.sin(a * 13 + 1.7))
    b.sheet("canvas_hem", f.at(a, 3.38 - 0.52 * v, bar[1] + 0.035 + wave(a, v)))
    b.sheet("canvas_lining", f.at(a, 3.38 - 0.52 * v, bar[1] + 0.032 + wave(a, v)))
    for x in np.arange(a1 - 0.1, a0 + 2.4, -2.45):
        i, j = np.linspace(x, x - 2.3, 60)[None], np.linspace(0.06, 0.96, 12)[:, None]
        b.sheet("print_hem", f.at(i, 3.38 - 0.52 * j, bar[1] + 0.038 + wave(i, j)), grid01(12, 60))
    b.tube("canvas_tube", f.at(np.linspace(a0, a1, 60), 3.43, bar[1] + 0.02), 0.045, 14)
    # The ceiling between the canvas and the house, which lets no light through.
    b.box("ceiling", f, (a0, a1), (3.87, 3.9), (0.0, 1.02), skip="aA")
    b.tube("roller", f.at(np.linspace(a0, a1, 40), 3.8, 0.98), 0.05, 14)
    # Ribs that carry it, with a gas pipe and cables along them.
    for x in np.arange(a0 + 0.35, a1, 0.85):
        b.box("rib", f, (x, x + 0.035), (3.82, 3.87), (0.02, 0.98), skip="H")
        b.box("rib", f, (x - 0.015, x + 0.05), (3.55, 3.87), (0.0, 0.03), skip="H")
    for o, h, r in ((0.32, 3.80, 0.014), (0.38, 3.805, 0.009), (0.66, 3.79, 0.02)):
        b.tube("pipe", f.at(np.linspace(a0, a1, 60), h - 0.008 * np.abs(np.sin(np.linspace(0, 48, 60))), o), r, 8)
    # Folding arms.
    for front_at, elbow, root in ((6.9, (5.2, 3.66, 1.42), (4.6, 3.74, 0.6)), (9.3, (7.4, 3.6, 1.55), (6.9, 3.72, 0.7)), (0.9, (3.0, 3.66, 1.42), (3.5, 3.74, 0.6)), (2.0, (0.2, 3.66, 1.42), (-0.4, 3.74, 0.6))):
        p = f.at(front_at, 3.37, 2.06)
        q = f.at(*elbow)
        r = f.at(*root)
        for s, e, size in ((p, q, 0.026), (q, r, 0.032)):
            d = unit(e - s)
            b.tube("arm", [s, e], size * 0.85, 14)
            for end, way in ((s, d), (e, -d)):
                b.tube("arm", [end, end + way * 0.07], size * 1.15, 14)
        # The joint, in which a spring pulls the arm straight.
        b.tube("black", [q - (0, 0.045, 0), q + (0, 0.045, 0)], 0.036, 16)
    # The flank of the neighbor's awning, with its own hem.
    e = Frame(f.at(9.72, 0, 0), f.out, -f.along)
    nx, ny = 90, 40
    x = np.linspace(-0.05, 2.72, nx)[None]
    y = np.linspace(0, 1, ny)[:, None]
    top = 3.0 + (2.72 - x) * 0.74
    low = 2.53
    z = 0.02 * np.sin(x * 2.2) * np.sin(np.pi * y) + 0.006 * np.sin(x * 26 + 5 * y) * (1 - y) ** 2
    b.sheet("canvas_flank", e.at(x, low + (top - low) * y, z))
    j = np.linspace(0, 0.5, 20)[:, None]
    i = np.linspace(0.0, 2.72, nx)[None]
    y2 = j * 1.87 / (3.0 + (2.72 - i) * 0.74 - low)
    b.sheet("print_flank", e.at(i, low + j * 1.87, 0.02 * np.sin(i * 2.2) * np.sin(np.pi * y2) + 0.006 * np.sin(i * 26 + 5 * y2) * (1 - y2) ** 2 - 0.003), np.stack(np.broadcast_arrays(i / 2.72, 1 - j), 2))
    hang = lambda x, y: 0.02 * (1 - y) * np.sin(x * 9) + 0.006 * np.sin(x * 23) * (1 - y) + 0.02
    b.sheet("canvas_flank", e.at(x, 2.24 + 0.31 * y, hang(x, y)))
    i, j = np.linspace(0.25, 2.3, 60)[None], np.linspace(0.04, 0.96, 10)[:, None]
    b.sheet("print_hem", e.at(i, 2.24 + 0.31 * j, hang(i, j) - 0.003), np.stack(np.broadcast_arrays((i - 0.25) / 2.05, 1 - (j - 0.04) / 0.92), 2))
    b.box("roller", e, (-0.05, 2.73), (2.5, 2.56), (-0.02, 0.03), edge=0.01)
    b.tube("canvas_tube", [e.at(2.72, 3.0, 0), e.at(1.96, 3.56, 0.0), e.at(-0.05, 5.05, 0)], 0.028, 10)
    b.tube("rod", [e.at(2.73, 2.98, 0.0), e.at(1.86, 3.86, 0.0), e.at(1.0, 4.7, 0.0)], 0.015, 8)


# The heaters are this much larger, and farther from the camera, than the places in `terrace` say. There the shadow of the
# awning ends at the middle of their bodies.
HEATER_SIZE, HEATER_BASE = 1.256, 2.07


def gas_pipes(b, x, z):
    """The pipes that bring the gas to a heater and carry it."""
    e = Frame((0, 0, 0), CAFE.along, CAFE.out)
    d = 2.45 / HEATER_SIZE - 0.0465 * -z - x
    r = np.array([x, HEATER_BASE + 0.16, z])
    pipe = [r - e.out * 0.05, r - e.out * (d - 0.32), r - e.out * (d - 0.28) + (0, 0.04, 0), r - e.out * (d - 0.28) + (0, 1.17, 0), r - e.out * (d - 0.02) + (0, 1.21, 0)]
    b.tube("pipe", pipe, 0.014, 10)
    top = np.array([x, HEATER_BASE + 0.66, z])
    b.tube("pipe", [top, top + (0, 0.36, 0) - e.out * 0.1, top + (0, 0.7, 0) - e.out * (d - 0.05)], 0.014, 8)


# Heaters below the canvas, and what is on them: x, z, and models of assets/props with their turns.
HEATERS = (
    (0.80, -1.92, (("heater_bars", 158),)),
    (0.765, -3.64, (("lamp_arm", 162), ("lamp_arm_bare", 342))),
    (0.73, -5.45, (("lamp_arm", 180), ("lamp_arm", 0))),
    (0.62, -6.95, (("lamp_arm", 161), ("lamp_arm", 341))),
)


def heaters(s):
    for x, z, more in HEATERS:
        for name, turn in (("heater", 0), *more):
            s.prop(name, (x * HEATER_SIZE, EYE + (HEATER_BASE - EYE) * HEATER_SIZE, z * HEATER_SIZE), turn, paint=honore_night.HEATER, size=HEATER_SIZE)


def terrace(b):
    pipes = Bag()
    for x, z, _ in HEATERS:
        gas_pipes(pipes, x, z)
    b.take(pipes, size=HEATER_SIZE, move=(0, EYE * (1 - HEATER_SIZE), 0))
    # A screen of glass closes the terrace at the far end, in front of the hem of the flank.
    e = Frame((0, 0, -9.62), (1, 0, 0), (0, 0, 1))
    for x0, x1, m in ((0.32, 0.37, "frame"), (0.975, 1.02, "white"), (1.02, 1.28, "cladding"), (1.66, 1.99, "frame")):
        b.box(m, e, (x0, x1), (0, 2.33), (-0.03, 0.03), edge=0.004, skip="hH")
    b.box("frame", e, (0.32, 1.99), (2.25, 2.33), (-0.032, 0.032), edge=0.004)
    b.box("frame_side", e, (0.37, 1.66), (0.0, 0.3), (-0.025, 0.025), edge=0.004)
    for x0, x1 in ((0.37, 0.975), (1.28, 1.66)):
        b.box("glass", e, (x0, x1), (0.3, 2.25), (-0.003, 0.003), skip="aAhHo")
    # The house after it stands farther out: a wall with old plaster above a shop.
    w = Frame((-0.44, 0, -12.4), (1, 0, 0), (0, 0, 1))
    b.box("plaster", w, (0, 3.2), (4.55, 16.0), (-1.1, 0))
    b.box("render", w, (0, 0.21), (0, 4.55), (-0.2, 0.0), skip="oH")
    b.box("cladding", w, (0.21, 1.38), (0.0, 4.55), (-0.2, 0.02), skip="o")
    b.box("cladding", w, (0.14, 0.62), (3.9, 4.0), (0.02, 0.22), edge=0.01)
    # Painted boards above the shop, with a window, a rail along the top and a cable that hangs from it.
    b.box("boards", w, (0.075, 3.2), (4.55, 5.36), (0.0, 0.03), skip="o", edge=0.004)
    b.box("iron", w, (0.06, 3.2), (5.36, 5.385), (0.0, 0.06), skip="o")
    b.box("iron", w, (0.27, 1.05), (4.55, 4.93), (0.03, 0.045), skip="o")
    b.box("pane", w, (0.30, 1.02), (4.55, 4.90), (0.045, 0.05), skip="aAhHo")
    b.tube("cable", w.at(0.13 + 0.05 * np.sin(np.linspace(0, 2.2, 9)), 5.36 - 0.12 * np.sin(np.linspace(0, 3.1, 9)), 0.05), 0.006, 5)
    for x0, x1, y0, y1 in ((0.33, 0.38, 2.03, 3.1), (1.13, 1.18, 2.03, 3.1), (0.38, 1.13, 2.03, 2.08), (0.38, 1.13, 3.05, 3.1)):
        b.box("cladding", w, (x0, x1), (y0, y1), (0.02, 0.1), edge=0.006)
    b.box("poster_food", w, (0.38, 1.13), (2.08, 3.05), (0.02, 0.03), skip="aAhHo", uv=lambda x, y, z: np.stack([(x - 0.38) / 0.75, 1 - (y - 2.08) / 0.97], 1))
    b.box("glass", w, (0.38, 1.13), (2.08, 3.05), (0.085, 0.09), skip="aAhHo")
    b.box("cladding", w, (0.28, 1.22), (1.92, 1.98), (0.02, 0.14), edge=0.006)
    for x in (0.40, 1.08):
        b.tube("steel", [w.at(x, 2.08, 0.1), w.at(x, 2.08, 0.125)], 0.018, 10)
    b.box("poster_care", w, (0.49, 0.96), (0.85, 1.78), (0.02, 0.03), skip="ho", uv=lambda x, y, z: np.stack([(x - 0.49) / 0.47, 1 - (y - 0.85) / 0.93], 1))
    # Its door stands back from the street, so that the sun reaches the side of the recess.
    e = -0.9
    b.box("cladding", w, (1.2, 1.7), (2.5, 4.55), (e - 0.1, 0.02), skip="o")
    b.box("poster_shop", w, (1.22, 1.68), (2.24, 2.5), (e - 0.02, e + 0.02), skip="o", uv=lambda x, y, z: np.stack([(x - 1.22) / 0.46, 1 - (y - 2.24) / 0.26], 1))
    b.box("white", w, (1.2, 1.7), (2.04, 2.24), (e - 0.02, e + 0.06), edge=0.004, skip="o")
    b.box("display", w, (1.2, 1.7), (0.0, 2.04), (e - 0.02, e), skip="aAhHo")
    b.box("white", w, (1.70, 1.76), (0.0, 4.55), (e, 0.0), edge=0.004, skip="o")
    b.box("cladding", w, (1.70, 2.02), (0.0, 4.55), (-0.2, 0.02), skip="o")
    b.box("white", w, (2.02, 2.08), (0.0, 4.55), (-0.7, 0.0), edge=0.004, skip="o")
    b.box("bright", w, (2.08, 2.8), (0.3, 3.0), (-0.7, -0.66), skip="aAhHo", uv=lambda x, y, z: np.stack([(x - 2.08) / 0.72, 1 - (y - 0.3) / 2.7], 1))
    b.box("cladding", w, (0.0, 3.2), (0.0, 4.6), (-1.1, -1.05), skip="aAhH")
    b.box("black", w, (2.22, 2.50), (1.0, 1.95), (-0.66, -0.65), skip="aAhHo")
    b.box("cladding", w, (2.02, 3.0), (3.0, 4.55), (-0.7, 0.02), skip="o")
    for x, o in ((1.36, e + 0.03), (2.12, -0.62)):
        b.tube("led_green", [w.at(x, 0.3, o), w.at(x, 2.2, o)], 0.006, 5)
    # The menu on a lectern at the end of the terrace.
    m = turn_y(8) @ tilt((0, 0, 1), 32)
    lectern = Bag()
    g = Frame((0, 0, 0), (1, 0, 0), (0, 0, 1))
    lectern.box("rod", g, (-0.19, 0.19), (-0.02, 0.02), (-0.24, 0.24), edge=0.006)
    lectern.box("napkin", g, (-0.165, 0.165), (0.02, 0.022), (-0.215, 0.215), skip="h")
    for k in range(7):
        lectern.box("black", g, (0.11 - 0.035 * k, 0.12 - 0.035 * k), (0.022, 0.0225), (-0.17 + 0.03 * (k % 3), 0.17 - 0.04 * (k % 2)), skip="h")
    b.take(lectern, m, (0.31, 1.24, -9.0))
    b.tube("black", [(0.33, 0, -9.0), (0.33, 1.22, -9.0)], 0.022, 12)
    b.turned("black", [(0.0, 0.0), (0.2, 0.0), (0.2, 0.02), (0.0, 0.03)], (0.33, 0, -9.0), 24)
    # The green cross of a pharmacy, and the arm that holds it.
    g = Frame((0, 0, -12.1), (1, 0, 0), (0, 0, 1))
    x, y = -1.13, 4.93
    r, t = 0.385, 0.165
    for p0, p1, q0, q1 in ((-r, r, -t, t), (-t, t, t, r), (-t, t, -r, -t)):
        b.box("cross_case", g, (x + p0, x + p1), (y + q0, y + q1), (-0.02, 0.05), edge=0.004)
    i = 0.018
    for p0, p1, q0, q1 in ((-r + i, r - i, -t + i, t - i), (-t + i, t - i, t - i, r - i), (-t + i, t - i, -r + i, -t + i)):
        b.box("black", g, (x + p0, x + p1), (y + q0, y + q1), (0.05, 0.053), skip="aAhHo")
    i = 0.052
    for p0, p1, q0, q1 in ((-r + i, r - i, -t + i, t - i), (-t + i, t - i, t - i, r - i), (-t + i, t - i, -r + i, -t + i)):
        b.box("cross", g, (x + p0, x + p1), (y + q0, y + q1), (0.05, 0.056), skip="aAhHo", uv=lambda u, v, z: np.stack([(u - x) / (2 * r) + 0.5, 0.5 - (v - y) / (2 * r)], 1))
    b.box("cross_arm", g, (x + r, -0.43), (y - 0.14, y + 0.12), (-0.07, 0.03), edge=0.004)
    # A purple sign farther up the street.
    n = Frame((-2.22, 0, -24.0), (1, 0, 0), (0, 0, 1))
    i, j = np.linspace(0, 1, 25)[None], np.linspace(0, 1, 3)[:, None]
    arch = 0.62 + 0.13 * np.sin(np.pi * i) ** 0.8
    for o in (0.0, -0.04):
        b.sheet("sign", n.at(0.95 * i, 3.02 + arch * j, o), np.stack(np.broadcast_arrays(i, 1 - arch * j / 0.8), 2))
    b.tube("iron", n.at(np.concatenate([[0, 0.95], np.linspace(0.95, 0, 25)]), np.concatenate([[3.02, 3.02], 3.02 + arch[0]]), -0.02), 0.022, 6, closed=True)
    b.ball("iron", n.at(-0.12, 3.86, -0.015), 0.05, 10)
    b.box("iron", n, (-0.1, 1.7), (3.84, 3.88), (-0.03, 0.0))
    # Words painted on the panes. They are for the guests inside, so they are mirrored here.
    c = CAFE
    b.quad("word_white", c.at(3.525, 1.548, 0.275), c.at(3.945, 1.548, 0.275), c.at(3.945, 1.700, 0.275), c.at(3.525, 1.700, 0.275), [(0, 1), (1, 1), (1, 0), (0, 0)])
    b.quad("word_gold", c.at(6.6, 1.47, 0.012), c.at(7.42, 1.47, 0.012), c.at(7.42, 1.59, 0.012), c.at(6.6, 1.59, 0.012), [(1, 1), (0, 1), (0, 0), (1, 0)])
    b.quad("word_beer", c.at(8.52, 1.46, 0.012), c.at(9.12, 1.46, 0.012), c.at(9.12, 1.60, 0.012), c.at(8.52, 1.60, 0.012), [(1, 1), (0, 1), (0, 0), (1, 0)])
    # A string of small lamps behind a pane.
    for k in range(34):
        b.ball("neon", honore_people.seen(1712 + 4.7 * k, 400 + 0.0011 * (4.7 * k) * (160 - 4.7 * k) + 4 * (-1) ** k, -4.75), 0.006, 6)
    b.quad("word_gold", (0.40, 1.50, -9.6), (0.94, 1.50, -9.6), (0.94, 1.625, -9.6), (0.40, 1.625, -9.6), [(1, 1), (0, 1), (0, 0), (1, 0)])
    # A flower pot at the corner of the wall, and the cable of the cross.
    rng = np.random.default_rng(4)
    b.turned("terracotta", [(0.0, 0.0), (0.045, 0.0), (0.066, 0.17), (0.074, 0.17), (0.074, 0.2), (0.0, 0.2)], w.at(-0.055, 5.48, -0.03), 20)
    for _ in range(420):
        # The plants hang over to the side of the street.
        q = rng.normal(size=3) * (0.075, 0.065, 0.07)
        p = w.at(-0.11 + q[0] - 0.35 * abs(q[1]), 5.70 + q[1] - 0.5 * max(-q[0], 0), -0.03 + q[2])
        petal = rng.random() < 0.22 + 1.5 * q[1]
        size = rng.uniform(0.007, 0.013) if petal else rng.uniform(0.008, 0.018)
        d, u = unit(rng.normal(size=3)) * size, unit(rng.normal(size=3)) * size
        b.quad("petal" if petal else "leaf", p - d - u, p + d - u, p + d + u, p - d + u)
    b.tube("cable", [(x, y + r, -12.12), (x + 0.35, y + 0.62, -12.2), (-0.44, 5.76, -12.3)], 0.005, 5)
    # A machine for parking tickets.
    k = Frame((-0.60, 0, -12.1), (1, 0, 0), (0, 0, 1))
    b.box("meter", k, (0, 0.29), (0, 1.70), (-0.2, 0), edge=0.012, uv=lambda u, v, z: np.stack([u / 0.29, 1 - v / 1.70], 1))
    # The end of a zone where cars go slowly.
    z = Frame((-1.51, 1.98, -26.0), (1, 0, 0), (0, 0, 1))
    b.box("zone", z, (0, 0.40), (0, 0.50), (-0.02, 0), uv=lambda u, v, o: np.stack([u / 0.40, 1 - v / 0.50], 1))
    b.tube("signback", [(-1.31, 0, -26.05), (-1.31, 2.6, -26.05)], 0.03, 8)


# --- Street furniture


def street_things(b):
    """A pole, a bin and a sign."""
    b.tube("pole", [(-3.3, 0, 6), (-3.3, 5.5, 6)], 0.04, 12)
    # A bin of ribbed steel at the curb.
    c = (-2.58, 0.0, -9.75)
    r = 0.19 + 0.008 * np.cos(np.linspace(0, 2 * np.pi, 193) * 24)
    q = np.linspace(0, 2 * np.pi, 193)
    b.sheet("white", np.stack([np.stack([c[0] + r * k * np.cos(q), np.full_like(q, h), c[2] - r * k * np.sin(q)], 1) for h, k in ((0.04, 0.9), (0.10, 0.94), (0.80, 1.0), (0.86, 1.05))]))
    b.turned("black", [(0.0, 0.8), (0.185, 0.8)][::-1], c, 24)
    b.turned("china", [(0.17, 0.8), (0.215, 0.84), (0.22, 0.88), (0.17, 0.89), (0.16, 0.82)], c, 24, smooth=80)
    # A round sign for no entry across the street.
    b.tube("pole", [(-7.35, ROAD, -28), (-7.35, 2.1, -28)], 0.03, 10)
    b.turned("noentry", [(0.0, 0.0), (0.19, 0.0), (0.195, 0.006), (0.0, 0.01)][::-1], (-7.35, 1.9, -27.95), 32, turn=tilt((1, 0, 0), 90))
    b.box("white", Frame((-7.35, 1.9, -27.93), (1, 0, 0), (0, 0, 1)), (-0.13, 0.13), (-0.025, 0.025), (0, 0.004))


# Along the houses across the street.
LAMPS = (-51.0, -72.0, -95.0, -120.0, -145.0)
# One more stands at the left edge of the picture.
CORNER_LAMP = (-14.1, -22.9)


def lantern(b, x, z, side):
    """A tall street lamp with a flat head on a bent arm."""
    p = [(x, 0, z), (x, 6.6, z), (x + side * 0.1, 6.95, z), (x + side * 0.4, 7.1, z), (x + side * 0.85, 7.0, z)]
    b.tube("iron", p[:2], 0.05, 10)
    b.tube("iron", p[1:], 0.03, 8)
    b.turned("iron", [(0.0, -0.08), (0.2, -0.08), (0.26, -0.03), (0.2, 0.06), (0.06, 0.12), (0.0, 0.13)], (x + side * 0.95, 6.98, z), 20)


# --- What stands on the terrace


# Canes lie in pairs of one color. With pairs that go over two and under two, the light ones join to steps.
PAIRS = ("weft", "weft", "warp", "warp")


def steps(middle, turns):
    """Steps of light and dark pairs that climb to both sides of the pair `middle`, and turn around after `turns` pairs."""

    def over(i, j):
        k, m = np.abs(i // 2 - middle), np.abs((j // 2 - 8) % (2 * turns) - turns)
        return (k + m) % 4 < 2

    return over


def chair_model():
    """A bistro chair of rattan canes, whose seat and back are woven in steps of black and white. It faces -z."""
    b = Bag()
    wide, deep, seat = 0.43, 0.41, 0.46
    lean = np.radians(13)

    def back(u, v, o=0.0):
        """The plane of the back: u from the left to the right, v from the seat up, o to the rear."""
        u, v = np.broadcast_arrays(np.asarray(u, float), v)
        return np.stack([u, seat + v * np.cos(lean) - o * np.sin(lean), 0.17 - 0.030 * (u / 0.2) ** 2 + v * np.sin(lean) + o * np.cos(lean)], -1)

    def arch(half, height, square, count=41):
        a = np.pi * (1 - np.linspace(0, 1, count))
        x = half * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** (2 / square)
        y = height * np.abs(np.sin(a)) ** (2 / square) * (1 - 0.10 * (x / 0.17) ** 2)
        return x, y

    # The outer cane is one hoop from one foot to the other, wider than the frame of the back that hangs in it.
    x, y = arch(0.222, 0.505, 2.35)
    line = back(x, y / (1 - 0.10 * (x / 0.17) ** 2) * (1 - 0.03 * (x / 0.17) ** 2))
    legs = [np.array([s * 0.19, 0.0, 0.25]) for s in (-1, 1)]
    outer = np.concatenate([[legs[0], legs[0] * 0.5 + line[0] * 0.5 + (0, 0, -0.008)], line, [legs[1] * 0.5 + line[-1] * 0.5 + (0, 0, -0.008), legs[1]]])
    b.tube("cane", outer, 0.0135, 14)
    for half, height, o, r, name in ((0.176, 0.481, 0.006, 0.0068, "binding"), (0.163, 0.468, 0.009, 0.0068, "binding"), (0.150, 0.455, -0.004, 0.0115, "cane")):
        x, y = arch(half, height, 5.5, 61)
        b.tube(name, back(x, y, o), r, 10)
    # Black cord ties the frame to the hoop.
    for s in (-1, 1):
        for k in range(6):
            q = np.linspace(0, 2 * np.pi, 15)[:-1]
            c = back(s * 0.184, 0.285 + 0.0052 * k, 0.0)
            b.tube("tie", c + np.stack([0.026 * np.cos(q), np.zeros(14), 0.016 * np.sin(q)], 1), 0.0026, 5, closed=True)

    def panel(u, v):
        """Canes end where the frame is: what is beyond it lies on its middle line."""
        x, h = (1 - u * 2) * 0.150, v * 0.455
        top = 0.455 * np.clip(1 - np.abs(x / 0.1501) ** 5.5, 0, 1) ** (1 / 5.5) * (1 - 0.10 * (x / 0.17) ** 2)
        p = back(x, np.minimum(h, top), -0.004)
        return p, np.broadcast_to([0, -np.sin(lean), np.cos(lean)], p.shape)

    b.weave((PAIRS, PAIRS), panel, (62, 92), steps(15, 17), 0.0018)
    # The seat: a rounded square with a rim.
    a = np.linspace(0, 2 * np.pi, 49)
    k = 3.2
    ring = lambda r: np.stack([wide / 2 * r * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** (2 / k), np.full_like(a, seat - 0.012), deep / 2 * r * np.sign(np.sin(a)) * np.abs(np.sin(a)) ** (2 / k)], 1)
    b.tube("cane", ring(1.0)[:-1], 0.013, 10, closed=True)
    b.tube("binding", ring(1.045)[:-1] + (0, 0.004, 0), 0.0085, 8, closed=True)

    def disc(u, v):
        x, z = u * 2 - 1, v * 2 - 1
        half = np.clip(1 - np.abs(z) ** k, 0, 1) ** (1 / k)
        p = np.stack([x * half * wide / 2 * 0.985, seat + 0.002 - 0.012 * (1 - x * x) * (1 - z * z), z * deep / 2 * 0.985], -1)
        return p, np.broadcast_to([0.0, 1.0, 0.0], p.shape)

    b.weave((PAIRS, PAIRS), disc, (60, 58), steps(15, 14), 0.0018)
    # Legs, and the bent canes that brace them.
    for s in (-1, 1):
        top, foot = np.array([s * 0.17, seat - 0.02, -0.165]), np.array([s * 0.185, 0.0, -0.19])
        b.tube("cane", [foot, top], 0.0145, 12)
        for y in (0.30, 0.31, 0.32, 0.33):
            b.tube("tie", [foot + (top - foot) * y / seat + (0.0155 * np.cos(q), 0, 0.0155 * np.sin(q)) for q in np.linspace(0, 2 * np.pi, 12)[:-1]], 0.0028, 5, closed=True)
        q = np.linspace(0, 1, 15)[:, None]
        rear = np.array([s * 0.19, 0.2, 0.225])
        front = np.array([s * 0.18, 0.2, -0.18])
        b.tube("cane", front + (rear - front) * q + np.sin(np.pi * q) * (0, 0.19, 0), 0.0095, 8)
    q = np.linspace(0, 1, 15)[:, None]
    for z in (-0.18, 0.225):
        l, r = np.array([-0.18, 0.2, z]), np.array([0.18, 0.2, z])
        b.tube("cane", l + (r - l) * q + np.sin(np.pi * q) * (0, 0.19, 0), 0.0095, 8)
    return b


def stool_model():
    """The same without a back, and round."""
    b = Bag()
    seat, r = 0.46, 0.185
    a = np.linspace(0, 2 * np.pi, 49)[:-1]
    b.tube("cane", np.stack([r * np.cos(a), np.full_like(a, seat - 0.014), r * np.sin(a)], 1), 0.013, 10, closed=True)
    b.tube("binding", np.stack([(r + 0.008) * np.cos(a), np.full_like(a, seat - 0.006), (r + 0.008) * np.sin(a)], 1), 0.0095, 8, closed=True)

    def disc(u, v):
        x, z = u * 2 - 1, v * 2 - 1
        half = np.sqrt(np.clip(1 - z * z, 0, 1))
        p = np.stack([x * half * r * 0.99, seat + 0.003 - 0.008 * (1 - x * x) * (1 - z * z), z * r * 0.99], -1)
        return p, np.broadcast_to([0.0, 1.0, 0.0], p.shape)

    b.weave((PAIRS, PAIRS), disc, (54, 54), steps(13, 13), 0.0018)
    q = np.linspace(0, 1, 15)[:, None]
    feet = [np.array([sx * 0.145, 0, sz * 0.145]) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for i, p in enumerate(feet):
        top = p * 0.86 + (0, seat - 0.02, 0)
        b.tube("cane", [p, top], 0.0145, 12)
        for y in (0.30, 0.31, 0.32, 0.33):
            b.tube("tie", [p + (top - p) * y / seat + (0.0155 * np.cos(t), 0, 0.0155 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 12)[:-1]], 0.0028, 5, closed=True)
        o = feet[(i + 1) % 4]
        b.tube("cane", p * 0.95 + (0, 0.2, 0) + (o - p) * 0.95 * q + np.sin(np.pi * q) * (0, 0.19, 0), 0.0095, 8)
    return b


def table_model():
    """A round table: a black top in a rim of steel on a foot of iron."""
    b = Bag()
    r, y = 0.333, 0.73
    b.turned("tabletop", [(r - 0.012, y - 0.001), (0.0, y - 0.0008)], sides=64)
    # The rim is a flat band with round edges.
    rim = [(r - 0.02, y - 0.044), (r - 0.003, y - 0.044), (r, y - 0.043), (r + 0.002, y - 0.040), (r + 0.002, y - 0.005), (r, y - 0.0015), (r - 0.003, y - 0.0005), (r - 0.012, y), (r - 0.013, y - 0.004)]
    b.turned("rim", rim, sides=96, smooth=50)
    b.turned("black", [(0.0, y - 0.03), (r - 0.02, y - 0.03)][::-1], sides=32)
    b.turned("castiron", [(0.035, 0.04), (0.03, 0.08), (0.021, 0.12), (0.021, y - 0.08), (0.03, y - 0.05), (0.05, y - 0.03)], sides=20)
    b.turned("castiron", [(0.21, 0.0), (0.215, 0.012), (0.19, 0.024), (0.08, 0.036), (0.035, 0.05)], sides=40)
    return b


def glass_model(shape, level=None, drink=None, size=1.0):
    """A shape of `glassware`, with a drink in it. Beer has foam on it."""
    b = Bag()
    parts = getattr(glassware, shape)(level)
    if drink == "beer":
        parts["foam"] = glassware.foam(level)
    names = {"glass": "crystal", "wet": f"{drink}_wet", "top": drink}
    for k, (p, n, uv, t) in parts.items():
        b.add(names.get(k, k), p * size, n, uv, t)
    return b


def mat_model():
    """A black paper mat with red letters."""
    b = Bag()
    b.box("papermat", Frame((0, 0, 0), (1, 0, 0), (0, 0, 1)), (-0.16, 0.16), (0.0, 0.0012), (-0.11, 0.11), skip="h", uv=lambda x, y, z: np.stack([x / 0.32 + 0.5, z / 0.22 + 0.5], 1))
    return b


# Tables: x and z. The first is on the right, next to the camera.
TABLES = [(1.28, -3.90), (-0.74, -2.80), (-0.72, -4.50), (1.06, -5.20), (0.86, -8.35), (-0.78, -5.98), (1.40, -6.45)]

# Chairs that nobody sits on, and stools: x, z and where they face, clockwise from the street.
CHAIRS = [(0.74, -1.69, 4), (0.10, -7.6, -80), (1.6, -8.3, -90), (-1.3, -7.6, 85)]
STOOLS = [(1.04, -3.52), (-0.98, -2.62), (0.47, -7.0), (0.55, -7.7)]


def chairs():
    for p in honore_people.PLACED:
        if p["seat"] > 0:
            a = np.radians(p["heading"])
            yield p["at"][0] + 0.02 * np.sin(a), p["at"][1] - 0.02 * np.cos(a), p["heading"]
    yield from CHAIRS


def on_table(u, v):
    """The place on a table that the camera sees at a point of a picture 2000 wide."""
    eye = np.array([0, EYE, 0])
    way = honore_people.seen(u, v, -1.0) - eye
    return tuple(eye + way * (0.733 - EYE) / way[1])


def furniture(s):
    for x, z in TABLES:
        s.add("table", table_model, (x, 0, z), 20)
    for x, z, turn in chairs():
        s.add("chair", chair_model, (x, 0, z), turn)
    for i, (x, z) in enumerate(STOOLS):
        s.add("stool", stool_model, (x, 0, z), 17 + 31 * i)
    y = 0.7315
    for x, z, turn in ((1.30, -3.80, 10), (1.27, -4.05, 190), (1.12, -5.12, 100), (-0.70, -4.45, 80)):
        s.add("mat", mat_model, (x, y, z), turn)
    place = y + 0.0015
    for name, x, z, turn in (
        ("place_setting", 1.33, -5.30, -100),
        ("bread_basket", -0.98, -2.86, 0), ("salad", -0.62, -2.74, 40), ("sunglasses_folded", -0.60, -2.78, 30), ("sauce_jar", -0.63, -2.98, 200),
        ("pizza_plate", -0.62, -4.52, -90), ("plate_used", -0.84, -4.28, 0), ("steak_frites", 1.16, -5.15, 120), ("napkin_red", 0.98, -4.99, 20),
        ("steak", -0.80, -6.20, 0), ("bill", -0.74, -5.95, 60), ("salad", 0.75, -8.3, 0), ("pepper_mill", 0.80, -8.28, 0), ("espresso", 1.30, -6.35, 0),
    ):
        s.prop(name, (x, place, z), turn)
    for shape, drink, level, size, x, z in (
        ("wine_glass", "water", 0.147, 1.25, 1.270, -4.08), ("wine_glass", "water", 0.147, 1.25, 1.236, -3.87), ("wine_glass", "redwine", 0.144, 1.25, 1.336, -3.87), ("wine_glass", "redwine", 0.146, 1.25, 1.435, -4.06), ("bottle", "water", 0.150, 1.2, 1.52, -3.97),
        ("bottle", "water", 0.093, 1.2, -0.918, -2.725), ("wine_glass", "water", 0.122, 1.2, -0.868, -2.612), ("wine_glass", "redwine", 0.128, 1.2, -0.765, -3.00), ("wine_glass", None, None, 1.2, -0.86, -2.93),
        ("beer_glass", "beer", 0.121, 1.1, -0.835, -4.725), ("wine_glass", None, None, 1.2, -0.94, -4.55), ("wine_glass", None, None, 1.2, -0.955, -5.80), ("bottle", "water", 0.120, 1.15, -0.895, -5.765), ("beer_glass", "beer", 0.060, 1.1, -0.80, -5.79),
        ("tumbler", "water", 0.055, 1.4, 1.02, -5.33), ("wine_glass", None, None, 1.2, 1.45, -6.6),
        ("wine_glass", None, None, 1.2, 0.80, -8.52), ("wine_glass", None, None, 1.2, 0.87, -8.45), ("wine_glass", "redwine", 0.128, 1.2, 0.95, -8.52), ("wine_glass", None, None, 1.2, 1.00, -8.44), ("wine_glass", None, None, 1.2, 0.93, -8.17), ("bottle", "water", 0.165, 1.15, 1.07, -8.36),
        ("ashtray", None, None, 1.0, -0.775, -2.565), ("ashtray", None, None, 1.0, 1.15, -4.07), ("ashtray", None, None, 1.0, -0.62, -4.72),
    ):
        s.add(f"{shape}_{drink}_{level}_{size}", lambda: glass_model(shape, level, drink, size), (x, place, z), 0)
    for x, z, turn in ((1.087, -3.873, 172), (1.502, -3.756, 353)):
        s.prop("place_setting", (x, place, z), turn, size=1.2)
    s.prop("mustard_pot", (1.59, place, -3.915), 40, name="jar_black", paint={"": {"color": (0.02, 0.02, 0.022)}})
    s.prop("phone", on_table(1498, 978), 75, paint=honore_night.PHONE)
    # Clothes and bags, most of them on chairs.
    for name, at, turn in (
        ("cardigan", (1.730, 0, -3.4035), -80), ("jacket_navy", (0.619, 0, -5.1762), 72), ("coat_wool", (-0.0385, 0, -2.6725), -112), 
        ("scarf", (0.10, 0, -7.6), -80), ("jacket_beige", (-1.3, 0, -7.6), 85), ("bag_suede", (1.50, 0.60, -3.42), 100), ("bag_canvas", (-0.45, 0, -2.35), 30),
    ):
        s.prop(name, at, turn)
    s.prop("sweatshirt", (-1.05, 0.46 * 0.28, -2.62), 48, size=0.72)
    s.prop("sign_post", (-2.585, 0, -9.14), 0, paint={"back": {"color": (1.8, 1.5, 1.05)}})
    litter(s)


def litter(s):
    """What falls to the ground below the tables and collects along the curb."""
    rng = np.random.default_rng(31)
    for k in range(60):
        at = (CURB + 0.06 + abs(rng.normal()) * 0.25, -rng.uniform(3.2, 12.0)) if k % 2 else (rng.uniform(-1.6, 1.9), -rng.uniform(2.6, 9.0))
        s.prop("butt", (at[0], 0, at[1]), rng.uniform(0, 360))
    for x, z, turn in ((0.42, -3.75, 20), (1.15, -4.75, 140), (-0.35, -4.95, 60), (0.55, -5.7, 200)):
        s.prop("crumbs", (x, 0, z), turn)
    for name, x, z, turn in (("napkin_used_white", 0.30, -4.35, 40), ("receipt", 0.62, -4.9, 110), ("napkin_used_red", -1.62, -5.4, 0), ("receipt", -2.30, -6.4, 70)):
        s.prop(name, (x, 0, z), turn)


# --- Vehicles


def bus(b):
    """The front of a city bus that comes down the street."""
    f = Frame((-7.1, ROAD, -37.0), (1, 0, 0), (0, 0, 1))
    b.box("bus_green", f, (0, 2.5), (0.3, 1.05), (-11, 0), edge=0.1)
    b.box("bus_white", f, (0, 2.5), (1.0, 2.85), (-11, -0.02), edge=0.14)
    b.box("bus_green", f, (2.5, 2.515), (2.40, 2.72), (-10.9, -0.3), skip="ahHoO")
    b.box("bus_glass", f, (0.08, 2.42), (1.05, 2.42), (-0.05, 0.02), edge=0.03)
    b.box("bus_glass", f, (2.44, 2.52), (1.2, 2.3), (-10.5, -0.4), skip="ahHoO")
    b.box("bus_lamps", f, (0.7, 1.8), (2.18, 2.36), (0.0, 0.03), uv=lambda x, y, z: np.stack([(x - 0.7) / 1.1, 1 - (y - 2.18) / 0.18], 1))
    for x in (0.22, 2.02):
        b.box("bus_light", f, (x, x + 0.26), (0.55, 0.72), (0.0, 0.03), edge=0.01)
        b.turned("black", [(0.0, 0.0), (0.48, 0.0), (0.48, 0.3), (0.0, 0.3)], f.at(x + (0.3 if x > 1 else 0.0), 0.48, -2.2), 24, turn=tilt((0, 0, 1), 90))


def vehicles(s):
    """The parked cars stand a hand's breadth from the curb, and half a step from each other."""
    s.prop("folding_bike", (-2.60, 0, -4.515), 178)
    s.prop("car_dark", (-3.99, ROAD, -6.1), 180.5, name="car_black", paint={"Paint2": {"color": (0.015, 0.016, 0.019)}, "_Glass": {"color": (0.42, 0.45, 0.43)}, "_GlassTinted": {"color": (0.14, 0.15, 0.145)}})
    s.prop("car_red", (-3.95, ROAD, -10.4), 179.0, paint={"_material": {"color": (0.36, 0.008, 0.022)}}, size=0.92)
    s.prop("car_dark", (-4.02, ROAD, -14.75), 180.0, name="car_silver", paint={"Paint2": {"color": (0.50, 0.52, 0.55), "metal": 0.8, "rough": 0.42}})
    s.prop("car_dark", (-12.6, ROAD, -27.0), 95.0)
    s.prop("van_white", (-3.95, ROAD, -20.0), 180.0)
    s.prop("scooter", (-13.0, 0.0, -40.0), 70.0)
    s.prop("car_dark", (-9.9, ROAD, -47.0), 180.0)
    for k, z in enumerate((-46.0, -52.5, -59.0, -66.0)):
        s.prop(("car_red", "car_dark")[k % 2], (-4.02, ROAD, z), 180.0)


# --- The file


class Scene:
    def __init__(self):
        self.g = Gltf("tools/honore.py")
        self.g.g |= {"meshes": [], "nodes": [], "materials": [], "textures": [], "images": [], "cameras": [], "extensionsUsed": ["MSFT_texture_dds"]}
        self.materials, self.models = {}, {}

    def texture(self, name):
        for i, x in enumerate(self.g.g["images"]):
            if x["uri"] == f"textures/{name}.dds":
                return {"index": next(k for k, t in enumerate(self.g.g["textures"]) if t["extensions"]["MSFT_texture_dds"]["source"] == i)}
        self.g.g["images"].append({"uri": f"textures/{name}.dds"})
        self.g.g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(self.g.g["images"]) - 1}}})
        return {"index": len(self.g.g["textures"]) - 1}

    def material(self, name):
        if name in self.materials:
            return self.materials[name]
        x = MATERIALS[name]
        m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": [*x.get("color", (1, 1, 1)), 1.0], "metallicFactor": x.get("metal", 0.0), "roughnessFactor": x.get("rough", 0.6)}}
        maps = x.get("maps", {})
        if "color" in maps:
            m["pbrMetallicRoughness"]["baseColorTexture"] = self.texture(maps["color"])
        if "shine" in maps:
            m["pbrMetallicRoughness"]["metallicRoughnessTexture"] = self.texture(maps["shine"])
        if "normal" in maps:
            m["normalTexture"] = self.texture(maps["normal"])
        if "glow" in x:
            m["emissiveFactor"] = list(x["glow"])
            if "glow" in maps:
                m["emissiveTexture"] = self.texture(maps["glow"])
        e = {}
        if x.get("glass"):
            e["KHR_materials_transmission"] = {"transmissionFactor": 1.0}
        if "coat" in x:
            e["KHR_materials_clearcoat"] = {"clearcoatFactor": 1.0, "clearcoatRoughnessFactor": x["coat"]}
        if "depth" in x:
            e["KHR_materials_volume"] = {"thicknessFactor": 1.0, "attenuationDistance": x["depth"], "attenuationColor": list(x["color"])}
            e["KHR_materials_ior"] = {"ior": x["index"]}
            m["extras"] = {"around": x.get("around", 1.0)}
        if x.get("thin"):
            e["KHR_materials_diffuse_transmission"] = {"diffuseTransmissionFactor": x["thin"]}
        if "mirror" in x:
            # What it mirrors when it is seen head on. Stone and cloth full of dust mirror less than the usual 0.04.
            e["KHR_materials_pbrSpecularGlossiness"] = {"diffuseFactor": [*x.get("color", (1, 1, 1)), 1.0], "specularFactor": [x["mirror"]] * 3, "glossinessFactor": 1 - x["rough"]}
            if "color" in maps:
                e["KHR_materials_pbrSpecularGlossiness"]["diffuseTexture"] = self.texture(maps["color"])
        if e:
            m["extensions"] = e
        if x.get("cut"):
            m["alphaMode"] = "MASK"
        if "shines" in x:
            m["extras"] = {"shines": x["shines"]}
        self.g.g["materials"].append(m)
        self.materials[name] = len(self.g.g["materials"]) - 1
        return self.materials[name]

    def mesh(self, bag):
        out = []
        for name, (pos, nor, uv, tris) in bag.merged().items():
            x = MATERIALS[name]
            uv = x["project"](pos, nor) if "project" in x else uv / x.get("size", 1.0)
            keep = np.linalg.norm(np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]]), axis=1) > 1e-12
            tris = tris[keep]
            out.append({
                "attributes": {
                    "POSITION": self.g.floats(pos, "VEC3", {"min": pos.min(0).tolist(), "max": pos.max(0).tolist()}),
                    "NORMAL": self.g.floats(nor, "VEC3"),
                    "TANGENT": self.g.floats(tangents(pos, nor, uv, tris), "VEC4"),
                    "TEXCOORD_0": self.g.floats(uv, "VEC2"),
                },
                "indices": self.g.add(tris.astype(np.uint32).ravel(), "SCALAR", 5125),
                "material": self.material(name),
            })
        self.g.g["meshes"].append({"primitives": out})
        return len(self.g.g["meshes"]) - 1

    def node(self, name, mesh, at=(0, 0, 0), turn=0.0, size=1.0):
        a = -np.radians(turn) / 2
        self.g.g["nodes"].append({"name": name, "mesh": mesh, "translation": [float(v) for v in at], "rotation": [0.0, float(np.sin(a)), 0.0, float(np.cos(a))], "scale": [size] * 3})

    def build(self, name, make):
        b = Bag()
        make(b)
        honore_night.light_windows(b)
        self.node(name, self.mesh(b))
        print(f"{name}: {b.triangles()} triangles", flush=True)

    def add(self, name, make, at, turn):
        if name not in self.models:
            b = make()
            self.models[name] = self.mesh(b)
            print(f"{name}: {b.triangles()} triangles", flush=True)
        self.node(name, self.models[name], at, turn)

    def prop(self, model, at, turn, name=None, paint={}, size=1.0):
        """Puts a model of assets/props somewhere. `paint` gives another color, metal or rough to the materials whose names
        end in one of its keys."""
        name = name or model
        if name not in self.models:
            self.models[name] = self.borrow(model, paint)
        self.node(name, self.models[name], at, turn, size)

    def borrow(self, model, paint, kind="props"):
        folder = ROOT / "assets" / kind / model
        g = json.loads((folder / f"{model}.gltf").read_text())
        data = (folder / g["buffers"][0]["uri"]).read_bytes()
        mine = self.g.g
        while len(self.g.data) % 4:
            self.g.data.append(0)
        start, views, accessors, images, materials = len(self.g.data), len(mine["bufferViews"]), len(mine["accessors"]), len(mine["textures"]), len(mine["materials"])
        self.g.data += data
        mine["bufferViews"] += [v | {"byteOffset": v.get("byteOffset", 0) + start} for v in g["bufferViews"]]
        mine["accessors"] += [a | {"bufferView": a["bufferView"] + views} for a in g["accessors"]]
        for x in g.get("textures", []):
            mine["images"].append({"uri": f"../{kind}/{model}/" + g["images"][x["extensions"]["MSFT_texture_dds"]["source"]]["uri"]})
            mine["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(mine["images"]) - 1}}})
        for m in g["materials"]:
            m = json.loads(json.dumps(m))
            pbr = m["pbrMetallicRoughness"]
            for holder, key in ((pbr, "baseColorTexture"), (pbr, "metallicRoughnessTexture"), (m, "normalTexture"), (m, "emissiveTexture")):
                if key in holder:
                    holder[key]["index"] += images
            if "gloss" in m.get("extras", {}):
                m["extras"]["gloss"]["index"] += images
            for key, x in paint.items():
                if m["name"].endswith(key):
                    pbr["baseColorFactor"] = [*x.get("color", pbr["baseColorFactor"][:3]), 1.0]
                    pbr["metallicFactor"], pbr["roughnessFactor"] = x.get("metal", pbr["metallicFactor"]), x.get("rough", pbr["roughnessFactor"])
                    if "glow" in x:
                        m |= {"emissiveFactor": list(x["glow"]), "extras": {"shines": x["shines"]}}
            mine["materials"].append(m)
        mesh = json.loads(json.dumps(g["meshes"][g["nodes"][0]["mesh"]]))
        for p in mesh["primitives"]:
            p["attributes"] = {k: v + accessors for k, v in p["attributes"].items()}
            p["indices"] += accessors
            p["material"] += materials
        mine["meshes"].append(mesh)
        mine["extensionsUsed"] = sorted({*mine["extensionsUsed"], *g.get("extensionsUsed", [])})
        return len(mine["meshes"]) - 1

    def camera(self):
        yaw, pitch, roll = (np.radians(v) for v in (YAW, PITCH, ROLL))
        m = turn_y(YAW) @ tilt((1, 0, 0), PITCH) @ tilt((0, 0, 1), -ROLL)
        self.g.g["cameras"].append({"type": "perspective", "perspective": {"yfov": float(FOV), "znear": 0.05}})
        full = np.eye(4)
        full[:3, :3] = m
        full[:3, 3] = (0, EYE, 0)
        self.g.g["nodes"].append({"name": "camera", "camera": 0, "matrix": full.T.ravel().tolist()})

    def people(self):
        for p in (*honore_people.PLACED, *honore_night.guests(CAFE)):
            a = -np.radians(p["heading"]) / 2
            extras = {"person": p["figure"], "clip": p["clip"], "time": p.get("time", 0.0), "pace": p.get("pace", 0.0), "seat": p.get("seat", 0.0), "dye": list(p["dye"]), "keeps": p["keeps"], "hair": list(p["hair"])}
            self.g.g["nodes"].append({"name": p["name"], "translation": [p["at"][0], 0.0, p["at"][1]], "rotation": [0.0, float(np.sin(a)), 0.0, float(np.cos(a))], "extras": extras})

    def walkers(self):
        """People who go along a way. They begin where the picture has them."""
        for p in honore_people.WALKING:
            extras = {"person": p["figure"], "clip": p["stands"], "walk": p["walks"], "pace": p["pace"], "way": [float(v) for corner in p["way"] for v in corner]}
            self.g.g["nodes"].append({"name": p["name"], "translation": [p["at"][0], 0.0, p["at"][1]], "extras": extras})

    def scans(self):
        """People out of scans. The engine lets bodies that are `alive` breathe and shift a little."""
        for name, (x, z), heading in honore_people.SCANNED:
            if name not in self.models:
                self.models[name] = self.borrow(name, {}, "scans")
            self.node(name, self.models[name], (x, 0, z), heading)
            self.g.g["nodes"][-1]["extras"] = {"alive": 1}

    def save(self):
        OUT.mkdir(parents=True, exist_ok=True)
        extras = {"settings": [{"name": k, "value": v} for k, v in SETTINGS.items()]}
        self.g.g["scenes"], self.g.g["scene"] = [{"nodes": list(range(len(self.g.g["nodes"]))), "extras": extras}], 0
        self.g.save(OUT / "honore.gltf")
        print(f"{len(self.g.data) / 1e6:.0f} MB")


def main():
    if "plain" not in sys.argv:
        honore_textures.make(OUT / "textures", (*honore_textures.ALL, *honore_night.ALL))
        honore_people.make(OUT / "people")
    s = Scene()
    for name, make in (("long_house", long_house), ("houses", other_houses), ("ground", ground), ("cafe", cafe_front), ("awning", awning), ("terrace", terrace), ("street_things", street_things), ("bus", bus)):
        s.build(name, make)
    s.build("lanterns", lambda b: [lantern(b, x, z, 1) for x, z in (CORNER_LAMP, *((STREET + 2.9, z) for z in LAMPS))])
    s.build("night_room", lambda b: honore_night.room(b, CAFE))
    s.build("night_front", lambda b: (honore_night.front(b, CAFE), honore_night.outside(b, CAFE)))
    s.build("night_street", lambda b: honore_night.street(b, [(x + 0.95, 6.98, z) for x, z in (CORNER_LAMP, *((STREET + 2.9, z) for z in LAMPS))]))
    s.build("night_cars", lambda b: honore_night.headlights(b, [((-9.9, ROAD, -47.0), 0.62, 0.62, 2.03), ((-5.85, ROAD, -37.0), 0.635, 0.90, 0.045)]))
    honore_night.furnish(s, CAFE, table_model)
    heaters(s)
    vehicles(s)
    furniture(s)
    s.camera()
    s.people()
    s.walkers()
    s.scans()
    s.save()


if __name__ == "__main__":
    main()
