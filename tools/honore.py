# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["ufbx==0.0.13", "etcpak==0.9.15", "pillow", "numpy", "scipy"]
# ///
"""Builds a sidewalk café in the Rue Saint-Honoré in Paris on an autumn afternoon, in assets/honore.

Run it with: uv run tools/honore.py, after tools/people.py and tools/props.py
Then: build/ichor serve scene=assets/honore/honore.gltf size=1620x1080

Places are in meters. The street runs along -z, x goes to the right and y up. The camera is above the origin. The front of
the café is not quite parallel to the houses across the street.
"""
import json
import pathlib
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator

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
    "exposure.fixed": 0.56, "contrast": 1.5, "local": 0.0, "saturation": 1.15, "balance": 1.0,
}

STREET = -16.2  # the houses across the street
CORNER = -35.2  # where they begin
CURB = -2.81
ROAD = -0.13

s = np.sin(np.radians(-2.66))
c = np.cos(np.radians(-2.66))
# Along the front of the café, away from the camera, and out of it towards the street.
CAFE = Frame((2.45, 0, 0), (s, 0, -c), (-c, 0, -s))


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


def window(b, f, a, h, depth=0.19, rows=(0.72,), rail_height=0.0, blind=0.0):
    """A tall window behind the wall: reveals, a frame in two wings, and dark glass."""
    (a0, a1), (h0, h1) = a, h
    b.box("stone", f, (a0 - 0.001, a0), (h0, h1), (-depth, 0), skip="ahHoO")
    b.box("stone", f, (a1, a1 + 0.001), (h0, h1), (-depth, 0), skip="AhHoO")
    b.box("stone", f, (a0, a1), (h1, h1 + 0.001), (-depth, 0), skip="aAHoO")
    b.box("stone", f, (a0, a1), (h0 - 0.001, h0), (-depth, 0.0), skip="aAhoO")
    g = -depth + 0.03
    b.box("pane", f, (a0, a1), (h0, h1), (g - 0.001, g), skip="aAhHo")
    w = 0.055
    mid = (a0 + a1) / 2
    for x0, x1 in ((a0, a0 + w), (a1 - w, a1), (mid - 0.055, mid + 0.055)):
        b.box("sash", f, (x0, x1), (h0, h1), (g, g + 0.05), skip="hHo")
    for y in (h0, h1 - 0.07, *(h0 + (h1 - h0) * r for r in rows)):
        b.box("sash", f, (a0 + w, a1 - w), (y, y + 0.07), (g, g + 0.05), skip="aAo")
    if blind > 0:
        b.box("curtain", f, (a0 + w, a1 - w), (h1 - (h1 - h0) * blind, h1), (g + 0.001, g + 0.004), skip="aAhHo")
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
        b.quad("display", f.at(t, 0.35, deep), f.at(q1, 0.35, g), f.at(q1, 2.75, g), f.at(t, 2.75, deep))
        b.box("black", Frame(f.at(t, 0, deep), unit(f.at(q1, 0, g) - f.at(t, 0, deep)), np.cross(unit(f.at(q1, 0, g) - f.at(t, 0, deep)), [0, 1, 0])), (0, 1.3), (2.02, 2.08), (0.0, 0.03), skip="aAo")
    else:
        b.box("display", f, (q0, q1), (0.35, 2.75), (g - 0.02, g), skip="aAhHo")
        b.box("black", f, (q0, q1), (2.02, 2.08), (g - 0.02, g + 0.03), skip="aAo")
    b.box("lacquer", f, (q0, q1), (2.72, 4.0), (g - 0.02, g + 0.05), skip="aAo")
    b.box("black", f, (q0, q1), (0.0, 0.35), (g - 0.02, g + 0.06), skip="aAo")
    b.box(shop, f, (q0, q1), (4.0, SHOP_TOP), (g - 0.02, g + 0.04), skip="aAoH", uv=lambda x, y, z: np.stack([(x - a0) / BAY * 1.55, 1 - (y - 4.0) / (SHOP_TOP - 4.0)], 1))
    b.box("lacquer", f, (q0, q1), (3.95, 4.05), (g - 0.02, g + 0.08), skip="aAo")
    for x in (q0, q1 - 0.05):
        b.box("black", f, (x, x + 0.05), (0, 4.0), (g - 0.02, g + 0.06), skip="ohH")
    # The balcony on its corbels.
    b.profile("stone", f, [(5.80, -0.05), (5.90, 0.03), (5.95, 0.05), (6.0, 0.05)], whole, miter=miter)
    b.box("stone", f, (a0, a1), (6.0, 6.52), (-0.1, 0.0), skip="oaAhH")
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
    window(b, f, (w0, w1), (6.76, 9.64), blind=rng.choice([0, 0, 0.3, 0.9]))
    surround(b, f, (w0, w1), (6.76, 9.64))
    b.profile("stone", f, [(9.97, 0.0), (10.04, 0.05), (10.12, 0.08), (10.22, 0.1), (10.25, 0.26), (10.34, 0.28), (10.38, 0.33), (10.42, 0.33)], (w0 - 0.38, w1 + 0.38), caps=True)
    b.profile("lead", f, [(10.42, 0.35), (10.445, 0.35), (10.54, 0.0)], (w0 - 0.40, w1 + 0.40))
    # The second floor on its string course.
    b.profile("stone", f, [(11.05, 0.0), (11.11, 0.04), (11.2, 0.05), (11.24, 0.12), (11.32, 0.14)], whole, miter=miter)
    b.profile("lead", f, [(11.32, 0.155), (11.34, 0.155), (11.39, 0.0)], whole, miter=miter)
    window(b, f, (w0, w1), (11.42, 13.77), rows=(), rail_height=0.45, blind=rng.choice([0, 0, 0.25, 0.6]))
    surround(b, f, (w0, w1), (11.42, 13.77), 0.15)
    # The cornice below the upper balcony, with its teeth.
    b.profile("stone", f, [(14.06, 0.0), (14.13, 0.05), (14.22, 0.08), (14.26, 0.12), (14.5, 0.12)], whole, miter=miter)
    n = round((a1 - a0) / 0.19)
    for k in range(n):
        x = a0 + (a1 - a0) * (k + 0.5) / n
        b.box("trim", f, (x - 0.052, x + 0.052), (14.385, 14.52), (0.1, 0.30), skip="oH")
    b.profile("stone", f, [(14.5, 0.0), (14.5, 0.46), (14.62, 0.5), (14.68, 0.56), (14.86, 0.6), (14.9, 0.6), (14.9, 0.0)], whole, miter=miter)
    rail(b, f, ends(0.52), 14.95, 0.52, every=0.125 if near else 0.25, both=miter[1] > 0)
    window(b, f, (w0, w1), (15.0, 16.57), rows=(), blind=rng.choice([0, 0.2]))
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
    window(b, Frame(f.at(0, 0, face), f.along, f.out), (mid - 0.42, mid + 0.42), (17.75, 19.15), 0.12, rows=(), blind=rng.choice([0, 0.5, 1.0]))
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
    b.box("dark", f, (a0, a1), (0, 6.0), (-1.2, -1.19), skip="aAhHo")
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
        bay(one, f, (first + k * BAY, first + (k + 1) * BAY), rng, near=k < 14, shop="film_ochre" if k == 0 else "film", door=k % 2 == 1 and k < 12, turned={0: 0.915, 2: 0.86}.get(k, 0.0), before=0.0 if k else first, miter=(0.0 if k else turn[0], 0.0))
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
    b.take(one, names={"stone": "stone_corner"})
    h = Frame(g.at(4.6, 0, 0), (-1, 0, 0), (0, 0, 1))
    for k in range(5):
        bay(b, h, (k * BAY, (k + 1) * BAY), rng, near=False, miter=(0.0 if k else turn[1], 0.0))
    b.box("roof", Frame((STREET, 0, CORNER), (0, 0, -1), (1, 0, 0)), (1.0, end), (20.8, 20.9), (-14, -5), skip="hoO")


def plain_house(b, f, length, floors, rng, stone="stone_far", height=3.2, bay_width=2.7, first=3.6, roof=True, depth=9.0):
    """A house that is only seen from far away or in reflections."""
    n = max(int(length / bay_width), 1)
    w = length / n
    top = first + floors * height
    for k in range(n):
        a0 = k * w
        mid = a0 + w / 2
        holes = [(mid - 0.95, mid + 0.95, 0.4, first - 0.5)] + [(mid - 0.52, mid + 0.52, first + i * height + 0.35, first + i * height + 2.45) for i in range(floors)]
        wall(b, f, (a0, a0 + w), (0, top), holes, material=stone)
        for i, q in enumerate(holes):
            b.box("pane", f, q[:2], q[2:], (-0.26, -0.25), skip="aAhHo")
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


def arcade_house(b, origin, heading, length, rng, size=1.0, width=3.1, near=True, depth=9.0):
    """A long house with arches, whose front runs from `origin` along `heading`, clockwise from the street, with the house
    on the right. The shop windows across the street mirror it. Without `near` its openings are plain and flat, so that
    they still show from the side."""
    whole, b = b, Bag()
    f = Frame((0, 0, 0), (0, 0, -1), (-1, 0, 0))
    length /= size
    n = int(length / width)
    width = length / n
    r, spring, top, back = 1.0, 3.55, 5.1, 0.55 if near else 0.03
    for k in range(n):
        a0, a1 = k * width, (k + 1) * width
        mid = (a0 + a1) / 2
        t = np.linspace(np.pi, 0, 13)
        x, y = mid + r * np.cos(t), spring + r * np.sin(t)
        for x0, x1 in ((a0, mid - r), (mid + r, a1)):
            b.box("stone_sun", f, (x0, x1), (0, spring), (-back, 0), skip="ohH")
            b.quad("stone_sun", f.at(x0, spring), f.at(x1, spring), f.at(x1, top), f.at(x0, top))
            b.box("stone_sun", f, (x0, x1), (spring - 0.16, spring), (-0.5, 0.06), skip="o")
        for i in range(12):
            b.quad("stone_sun", f.at(x[i], y[i]), f.at(x[i + 1], y[i + 1]), f.at(x[i + 1], top), f.at(x[i], top))
        b.sheet("stone_sun", np.stack([f.at(x, y, -back), f.at(x, y, 0.0)]))
        b.box("dark", f, (mid - r, mid + r), (0, spring + r), (-back - 0.05, -back - 0.01), skip="aAhHo")
        holes = [(mid - 0.58, mid + 0.58, h0, h1) for h0, h1 in ((6.0, 8.75), (9.75, 12.0), (13.0, 14.7))]
        wall(b, f, (a0, a1), (top, 15.3), holes, material="stone_sun")
        part = Bag()
        for q in holes:
            if near:
                window(part, f, q[:2], q[2:], blind=rng.choice([0, 0, 0.4]))
                surround(part, f, q[:2], q[2:])
            else:
                part.box("shopglass", f, q[:2], q[2:], (-0.04, -0.02), skip="aAhHo")
        b.take(part, names={"stone": "stone_sun"})
    along = (0, length)
    b.profile("stone_sun", f, [(top, 0.0), (top, 0.08), (5.3, 0.1), (5.36, 0.3), (5.5, 0.5), (5.8, 0.75), (5.95, 0.75), (5.95, 0.0)], along)
    if near:
        rail(b, f, along, 5.95, 0.68, 0.95, every=0.2)
    else:
        b.box("dark", f, along, (5.95, 6.8), (0.66, 0.68), skip="aAhHo")
    b.profile("stone_sun", f, [(9.05, 0.0), (9.05, 0.1), (9.2, 0.25), (9.3, 0.25), (9.35, 0.0)], along)
    b.profile("stone_sun", f, [(15.0, 0.0), (15.0, 0.1), (15.2, 0.4), (15.4, 0.5), (15.4, 0.0)], along)
    b.profile("slate", f, [(15.4, 0.1), (18.6, -min(1.5, depth)), (19.2, -min(6.0, depth))], along)
    for a, side in ((0, "Ah"), (length, "ah")):
        b.box("stone_sun", f, (a - 0.01, a + 0.01), (0, 15.4), (-depth, 0), skip=side)
    b.box("stone_sun", f, along, (0, 15.4), (-depth, 0.1 - depth), skip="o")
    whole.take(b, turn_y(heading), origin, size)


def other_houses(b):
    rng = np.random.default_rng(8)
    # Across the street and nearer than the corner. The sun comes through the gaps between them.
    left = lambda z: Frame((STREET, 0, z), (0, 0, -1), (1, 0, 0))
    plain_house(b, left(62.0), 59.0, 5, rng)
    # On this side, farther up the street.
    side = Frame((2.45, 0, 14.0), CAFE.along, CAFE.out)
    right = lambda z, x: Frame((x, 0, z), (0, 0, -1), (-1, 0, 0))
    plain_house(b, right(-44.0, -0.42), 29.0, 5, rng, stone="stone_sun")
    # Sunny fronts that stand behind each other, one for each of the panes that look this way.
    arcade_house(b, (48.4, 0, 14.9), 308.1, 62.0, rng, size=0.73, near=False, depth=1.5)
    for z in (-4.1, -11.6):
        arcade_house(b, (32.6, 0, z), 308.1, 42.0, rng, size=0.73, near=False, depth=1.5)
    # Above them a taller one, for the windows of the upper floors.
    a = np.radians(308.1)
    along, out = np.array([np.sin(a), 0, -np.cos(a)]), np.array([-np.cos(a), 0, -np.sin(a)])
    arcade_house(b, np.array([48.4, 0, 14.9]) - 3.0 * out - 60.0 * along, 308.1, 120.0, rng, size=1.75, near=False, depth=0.8)
    arcade_house(b, (-0.42, 0, -74.0), 0.0, 100.0, rng, near=False)
    # Where the street ends, a square and a house across it.
    for f, n in ((Frame((-13.25, 0, -182.0), (1, 0, 0), (0, 0, 1)), 3), (Frame((-3.5, 0, -182.0), (0.42, 0, -0.9075), (-0.9075, 0, -0.42)), 8)):
        one = Bag()
        for k in range(n):
            bay(one, f, (k * BAY, (k + 1) * BAY), rng, near=False)
        b.take(one, names={"stone": "stone_far"})
    plain_house(b, Frame((-24.0, 0, -250.0), (1, 0, 0), (0, 0, 1)), 60.0, 5, rng)
    # Behind the camera, and along the street that begins across from the café. They keep the light of the low sky out.
    plain_house(b, right(62.0, 2.6), 48.0, 5, rng)
    plain_house(b, Frame((8.0, 0, 62.0), (-1, 0, 0), (0, 0, -1)), 30.0, 5, rng)
    b.box("stone_far", side, (0, 8.0), (0, 4.3), (-9, 0), skip="o")
    plain_house(b, Frame((STREET, 0, 3.0), (-1, 0, 0), (0, 0, -1)), 34.0, 5, rng)
    plain_house(b, Frame((STREET - 44.0, 0, -15.5), (1, 0, 0), (0, 0, 1)), 20.0, 3, rng)
    plain_house(b, Frame((-105.0, 0, 30.0), (0, 0, -1), (1, 0, 0)), 80.0, 4, rng)


# --- The ground


def ground(b):
    b.box("road", Frame((0, 0, 0), (0, 0, -1), (1, 0, 0)), (-50, 260), (ROAD - 0.1, ROAD), (STREET + 2.6, CURB - 0.29), skip="aAhoO")
    f = Frame((0, 0, 0), (0, 0, -1), (1, 0, 0))
    b.box("curb", f, (-50, 170), (ROAD - 0.1, 0.0), (CURB - 0.29, CURB), edge=0.012, skip="aAho")
    b.box("curb", f, (-50, 170), (ROAD - 0.1, 0.0), (STREET + 2.6, STREET + 2.9), edge=0.012, skip="aAho")
    b.box("slabs", f, (-6.0, 26.0), (-0.1, 0.0), (CURB, CURB + 8.0), skip="aAhoO")
    b.box("slabs_far", f, (26.0, 170.0), (-0.1, 0.0), (CURB, 8.0), skip="aAhoO")
    b.box("slabs_far", f, (-50.0, -6.0), (-0.1, 0.0), (CURB, 8.0), skip="aAhoO")
    b.box("slabs_far", f, (-50, 170), (-0.1, 0.0), (STREET - 1.2, STREET + 2.6), skip="aAhoO")
    b.box("road", f, (17, 35.5), (ROAD - 0.1, ROAD - 0.001), (STREET - 60, STREET + 2.7), skip="aAhoO")
    b.box("road", f, (-3, 15.5), (ROAD - 0.1, ROAD - 0.001), (STREET - 60, STREET + 2.7), skip="aAhoO")


# --- The café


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
        b.box("frame", f, (a - 0.022, a + 0.022), (0, top), (-0.05, 0.07), edge=0.004, skip="hH")
        b.box("frame", f, (a - 0.03, a + 0.03), (upper, 4.05), (-0.04, 0.04), edge=0.003, skip="hH")
        if i + 1 < len(posts):
            q = posts[i + 1]
            m = 0.045
            for x in (a + 0.026, q - 0.026 - m):
                b.box("frame", f, (x, x + m), (0.02, top - 0.03), (-0.045, 0.012), edge=0.004, skip="hH")
            for y0, y1 in ((0.02, 0.22), (top - 0.1, top - 0.035)):
                b.box("frame", f, (a + 0.04 + m, q - 0.04 - m), (y0, y1), (-0.03, 0.035), edge=0.004, skip="aA")
            b.box("glass", f, (a + 0.1, q - 0.1), (0.22, top - 0.1), (0.0, 0.005), skip="aAhHo")
            b.box("frame", f, (a + 0.115, a + 0.14), (1.35, 1.62), (0.05, 0.075), edge=0.004)
    # Doors that are folded back stand in front of each other.
    for k, (a0, a1, o) in enumerate(((3.44, 4.12, 0.265), (3.4, 4.08, 0.155), (3.36, 4.04, 0.21))):
        h = 2.48 - (0.03 if k else 0)
        for x in (a0, a1 - 0.075):
            b.box("frame", f, (x, x + 0.075), (0.02, h), (o - 0.022, o + 0.022), edge=0.004)
        for y0, y1 in ((0.02, 0.2), (h - 0.085, h)):
            b.box("frame", f, (a0 + 0.075, a1 - 0.075), (y0, y1), (o - 0.022, o + 0.022), edge=0.004, skip="aA")
        b.box("glass", f, (a0 + 0.075, a1 - 0.075), (0.2, h - 0.085), (o - 0.003, o + 0.003), skip="aAhHo")
    # The sides of the posts that face each other get little light, and are dirtier.
    b.split("frame", "frame_side", lambda n: n @ f.out < 0.6)
    # The dark pillar beside the camera.
    b.box("lacquer", f, (3.16, 3.3), (0, top), (-0.1, 0.16), edge=0.006, skip="hH")
    b.box("lacquer", f, (-1.0, 3.16), (0, 4.4), (-0.1, 0.12), edge=0.006, skip="hH")
    b.box("lacquer", f, (2.95, 3.1), (0, top), (0.1, 0.2), edge=0.006, skip="hH")
    b.tube("steel", [f.at(3.05, 1.98, 0.2), f.at(3.05, 1.98, 0.26)], 0.02)
    # The room behind: floor, ceiling, walls, a bar with bottles, and a few lamps.
    b.box("room_floor", f, (-2, 12), (-0.02, 0.0), (-7, 0), skip="aAhoO")
    b.box("room", f, (-2, 12), (4.3, 4.35), (-7, -0.1), skip="aAHoO")
    b.box("room", f, (-2, 12), (0, 4.3), (-7.05, -7), skip="aAhHo")
    b.box("room", f, (9.8, 9.85), (0, 4.3), (-7, -0.1), skip="AhHoO")
    b.box("room", f, (-2.05, -2), (0, 4.3), (-7, -0.1), skip="ahHoO")
    b.box("wood", f, (1.5, 8.0), (0, 1.12), (-4.6, -4.0), edge=0.01)
    b.box("wood", f, (1.5, 8.0), (1.12, 1.17), (-4.7, -3.92), edge=0.01)
    for h in (1.5, 1.9, 2.3):
        b.box("wood", f, (1.5, 8.0), (h, h + 0.03), (-6.95, -6.65))
    for k in range(8):
        a = 1.2 + k * 1.15
        b.ball("bulb", f.at(a, 2.9 + 0.1 * (k % 2), -2.4 - 0.8 * (k % 3)), 0.06, 12)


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
    sag = -0.055 * np.sin(np.pi * v) - 0.012 * np.sin(np.pi * v) * np.cos(a * 4.2)
    ripple = 0.002 * np.sin(a * 23 + 3 * v) * (1 - v) + 0.003 * np.sin(a * 9.0 + 1.0)
    h = front[0] + (back[0] - front[0]) * v + sag + ripple
    o = front[1] + (back[1] - front[1]) * v
    b.sheet("canvas", f.at(a, h, o))
    # Its seams are double, so they let less light through.
    for x in np.arange(a0 + 0.6, a1, 1.2):
        i = np.linspace(0.0, 1, 24)
        hh = front[0] + (back[0] - front[0]) * i - 0.055 * np.sin(np.pi * i) - 0.012 * np.sin(np.pi * i) * np.cos(x * 4.2) - 0.004
        b.sheet("seam", np.stack([f.at(x - 0.018, hh, front[1] + (back[1] - front[1]) * i), f.at(x + 0.018, hh, front[1] + (back[1] - front[1]) * i)]))
    # The hem, which hangs from the bar in front.
    v = np.linspace(0, 1, 14)[:, None]
    a = np.linspace(a0, a1, 420)[None]
    wave = lambda a, v: v * (0.010 * np.sin(a * 5.1) + 0.005 * np.sin(a * 13 + 1.7) + 0.02 * np.sin(a * 2.3))
    b.sheet("canvas_hem", f.at(a, 3.38 - 0.52 * v, bar[1] + 0.035 + wave(a, v)))
    for x in np.arange(a1 - 0.1, a0 + 2.4, -2.45):
        i, j = np.linspace(x, x - 2.3, 60)[None], np.linspace(0.06, 0.96, 12)[:, None]
        b.sheet("print_hem", f.at(i, 3.38 - 0.52 * j, bar[1] + 0.038 + wave(i, j)), grid01(12, 60))
    b.tube("canvas", f.at(np.linspace(a0, a1, 60), 3.43, bar[1] + 0.02), 0.04, 14)
    # The ceiling between the canvas and the house, which lets no light through.
    b.box("ceiling", f, (a0, a1), (3.87, 3.9), (0.0, 1.02), skip="aA")
    b.tube("roller", f.at(np.linspace(a0, a1, 40), 3.8, 0.98), 0.05, 14)
    # Folding arms.
    for front_at, elbow, root in ((6.9, (5.2, 3.66, 1.42), (4.6, 3.74, 0.6)), (9.3, (7.4, 3.6, 1.55), (6.9, 3.72, 0.7)), (0.9, (3.0, 3.66, 1.42), (3.5, 3.74, 0.6)), (2.0, (0.2, 3.66, 1.42), (-0.4, 3.74, 0.6))):
        p = f.at(front_at, 3.37, 2.06)
        q = f.at(*elbow)
        r = f.at(*root)
        for s, e, size in ((p, q, 0.026), (q, r, 0.032)):
            d = unit(e - s)
            up = unit(np.array([0, 1, 0]) - d * d[1])
            b.box("arm", Frame(s, d, np.cross(d, up), up), (0, np.linalg.norm(e - s)), (-size, size), (-size * 0.7, size * 0.7), edge=0.007)
        b.ball("black", q, 0.05, 12)
    # The flank of the neighbor's awning, with its own hem.
    e = Frame(f.at(9.72, 0, 0), f.out, -f.along)
    nx, ny = 90, 40
    x = np.linspace(-0.05, 2.72, nx)[None]
    y = np.linspace(0, 1, ny)[:, None]
    top = 3.0 + (2.72 - x) * 0.74
    low = 2.53
    z = 0.02 * np.sin(x * 2.2) * np.sin(np.pi * y) + 0.006 * np.sin(x * 26 + 5 * y) * (1 - y) ** 2
    b.sheet("canvas_flank", e.at(x, low + (top - low) * y, z))
    high = low + 1.87
    j = np.linspace(0, 0.5, 20)[:, None]
    i = np.linspace(0.0, 2.72, nx)[None]
    y2 = j * 1.87 / (3.0 + (2.72 - i) * 0.74 - low)
    b.sheet("print_flank", e.at(i, low + j * 1.87, 0.02 * np.sin(i * 2.2) * np.sin(np.pi * y2) + 0.006 * np.sin(i * 26 + 5 * y2) * (1 - y2) ** 2 - 0.003), np.stack(np.broadcast_arrays(i / 2.72, 1 - j), 2))
    hang = lambda x, y: 0.02 * (1 - y) * np.sin(x * 9) + 0.006 * np.sin(x * 23) * (1 - y) + 0.02
    b.sheet("canvas_flank", e.at(x, 2.24 + 0.31 * y, hang(x, y)))
    i, j = np.linspace(0.25, 2.3, 60)[None], np.linspace(0.04, 0.96, 10)[:, None]
    b.sheet("print_hem", e.at(i, 2.24 + 0.31 * j, hang(i, j) - 0.003), np.stack(np.broadcast_arrays((i - 0.25) / 2.05, 1 - (j - 0.04) / 0.92), 2))
    b.box("roller", e, (-0.05, 2.73), (2.5, 2.56), (-0.02, 0.03), edge=0.01)
    b.tube("canvas", [e.at(2.72, 3.0, 0), e.at(1.96, 3.56, 0.0), e.at(-0.05, 5.05, 0)], 0.025, 10)
    b.tube("rod", [e.at(2.73, 2.98, 0.0), e.at(1.86, 3.86, 0.0), e.at(1.0, 4.7, 0.0)], 0.011, 8)


def heater(b, at, globes):
    """A gas heater that hangs below the canvas: a wide hood, a burner in a cage, a cup, and lamps on brass arms."""
    x, z = at
    base = 2.07
    c = (x, base, z)
    hood = [(0.02, 0.622), (0.05, 0.62), (0.11, 0.607), (0.2, 0.585), (0.36, 0.54), (0.395, 0.528), (0.403, 0.516), (0.398, 0.507), (0.384, 0.514), (0.2, 0.562), (0.12, 0.578)]
    b.turned("galvanized", hood[::-1], c, 72, smooth=80)
    b.turned("black", [(0.0, 0.665), (0.08, 0.665), (0.085, 0.635), (0.05, 0.622)][::-1], c, 24)
    b.turned("burner", [(0.115, 0.42), (0.118, 0.425), (0.118, 0.575), (0.11, 0.58)], c, 48)
    for y in (0.425, 0.448, 0.471, 0.494, 0.517):
        b.turned("burner", [(0.118, y), (0.123, y + 0.004), (0.123, y + 0.011), (0.118, y + 0.015)], c, 48)
    cup = [(0.026, 0.02), (0.026, 0.045), (0.034, 0.06), (0.053, 0.1), (0.055, 0.108), (0.047, 0.114), (0.049, 0.13), (0.066, 0.18), (0.083, 0.22), (0.090, 0.24)]
    b.turned("cup", cup, c, 56, smooth=30)
    b.turned("burner", [(0.090, 0.24), (0.098, 0.26), (0.115, 0.3), (0.126, 0.35), (0.129, 0.385), (0.129, 0.42), (0.116, 0.425)], c, 56, smooth=30)
    b.turned("bracket", [(0.0, 0.0), (0.05, 0.0), (0.052, 0.002), (0.052, 0.010), (0.05, 0.012), (0.026, 0.014)], c, 6)
    # The thermostat, and the bracket beside it.
    f = Frame(c, (0, 0, 1), (-1, 0, 0))
    b.box("black", f, (-0.03, 0.03), (0.2, 0.32), (0.09, 0.115), edge=0.006)
    b.turned("black", [(0.0, 0.05), (0.02, 0.05), (0.025, 0.045), (0.027, 0.0)][::-1], (x - 0.11, base + 0.27, z), 20, turn=tilt((0, 0, 1), 90))
    b.box("bracket", Frame(c, (1, 0, 0), (0, 0, 1)), (0.018, 0.046), (0.012, 0.20), (0.050, 0.054), edge=0.001)
    for h in (0.05, 0.185):
        b.tube("black", [(x + 0.032, base + h, z + 0.054), (x + 0.032, base + h, z + 0.057)], 0.005, 8)
    # The gas comes through a hose from the pipe under the hood.
    q = np.linspace(0, 1, 18)[:, None]
    b.tube("hose", np.array([x + 0.125, base + 0.44, z + 0.03]) + q * np.array([0.12, 0.09, -0.05]) - (0, 1, 0) * np.sin(np.pi * q) * 0.075, 0.0065, 8)
    # The pipe that brings the gas and carries it all.
    e = Frame((0, 0, 0), CAFE.along, CAFE.out)
    d = 2.45 - 0.0465 * -z - x
    r = np.array([x, base + 0.16, z])
    pipe = [r - e.out * 0.05, r - e.out * (d - 0.32), r - e.out * (d - 0.28) + (0, 0.04, 0), r - e.out * (d - 0.28) + (0, 1.17, 0), r - e.out * (d - 0.02) + (0, 1.21, 0)]
    b.tube("pipe", pipe, 0.014, 10)
    top = np.array([x, base + 0.66, z])
    b.tube("pipe", [top, top + (0, 0.36, 0) - e.out * 0.1, top + (0, 0.7, 0) - e.out * (d - 0.05)], 0.014, 8)
    for turn, lit in globes:
        t = turn_y(turn)
        w = lambda q: t @ np.asarray(q) + np.array(c)
        b.tube("brass", [w((0, 0.01, -0.05)), w((0, 0.01, -0.1)), w((0, 0.035, -0.14))], 0.006, 8)
        b.tube("cable", [w((0.01, 0.01, -0.06)), w((0.02, -0.04, -0.11)), w((0.01, -0.02, -0.15)), w((0.0, 0.03, -0.142))], 0.004, 6)
        b.turned("brass", [(0.01, 0.0), (0.03, 0.005), (0.032, 0.02), (0.018, 0.028), (0.018, 0.034), (0.04, 0.04), (0.042, 0.047), (0.03, 0.053)], w((0, 0.03, -0.14)), 20)
        if lit:
            b.ball("globe", w((0, 0.145, -0.14)), 0.075, 40)


def terrace(b):
    f = CAFE
    for (x, z), globes in {(0.80, -1.92): [], (0.765, -3.64): [(78, 1), (250, 0)], (0.73, -5.45): [(60, 1), (330, 1)], (0.62, -6.95): [(75, 1), (300, 1)]}.items():
        heater(b, (x, z), globes)
    # A screen of glass closes the terrace at the far end.
    e = Frame((0, 0, -9.92), (1, 0, 0), (0, 0, 1))
    for x0, x1, m in ((0.31, 0.37, "frame_side"), (1.0, 1.14, "frame_side"), (1.72, 2.06, "black")):
        b.box(m, e, (x0, x1), (0, 2.4), (-0.03, 0.03), edge=0.004, skip="hH")
    b.box("frame_side", e, (0.31, 2.06), (2.31, 2.4), (-0.032, 0.032), edge=0.004)
    b.box("frame_side", e, (0.37, 1.72), (0.0, 0.3), (-0.025, 0.025), edge=0.004)
    for x0, x1 in ((0.37, 1.0), (1.14, 1.72)):
        b.box("glass", e, (x0, x1), (0.3, 2.31), (-0.003, 0.003), skip="aAhHo")
    # The house after it stands farther out: a wall with old plaster above a shop.
    w = Frame((-0.44, 0, -12.4), (1, 0, 0), (0, 0, 1))
    b.box("plaster", w, (0, 3.2), (4.55, 16.0), (-1.1, 0))
    b.box("plaster", w, (0, 0.21), (0, 4.55), (-0.2, 0.0), skip="oH")
    b.box("cladding", w, (0.21, 1.38), (0.0, 4.55), (-0.2, 0.02), skip="o")
    b.box("cladding", w, (0.14, 0.62), (3.9, 4.0), (0.02, 0.22), edge=0.01)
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
    b.box("bright", w, (2.08, 2.8), (0.3, 3.0), (-0.7, -0.66), skip="aAhHo")
    b.box("cladding", w, (0.0, 3.2), (0.0, 4.6), (-1.1, -1.05), skip="aAhH")
    b.box("black", w, (2.22, 2.50), (1.0, 1.95), (-0.66, -0.65), skip="aAhHo")
    b.box("cladding", w, (2.02, 3.0), (3.0, 4.55), (-0.7, 0.02), skip="o")
    for x, o in ((1.36, e + 0.03), (2.12, -0.62)):
        b.tube("led", [w.at(x, 0.3, o), w.at(x, 2.2, o)], 0.006, 5)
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
        b.box("cross_case", g, (x + p0, x + p1), (y + q0, y + q1), (-0.09, 0.05), edge=0.004)
    i = 0.045
    for p0, p1, q0, q1 in ((-r + i, r - i, -t + i, t - i), (-t + i, t - i, t - i, r - i), (-t + i, t - i, -r + i, -t + i)):
        b.box("cross", g, (x + p0, x + p1), (y + q0, y + q1), (0.05, 0.056), skip="aAhHo", uv=lambda u, v, z: np.stack([(u - x) / (2 * r) + 0.5, 0.5 - (v - y) / (2 * r)], 1))
    b.box("cross_arm", g, (x + r, -0.43), (y - 0.14, y + 0.12), (-0.07, 0.03), edge=0.004)
    # A purple sign farther up the street.
    n = Frame((-2.22, 0, -24.0), (1, 0, 0), (0, 0, 1))
    b.box("sign", n, (0, 0.95), (3.02, 3.66), (-0.04, 0.0), uv=lambda u, v, z: np.stack([u / 0.95, 1 - (v - 3.02) / 0.8], 1))
    b.box("sign", n, (0.2, 0.75), (3.66, 3.76), (-0.04, 0.0), uv=lambda u, v, z: np.stack([u / 0.95, 1 - (v - 3.02) / 0.8], 1))
    b.box("iron", n, (-0.1, 1.7), (3.84, 3.88), (-0.03, 0.0))
    # Words painted on the panes. They are for the guests inside, so they are mirrored here.
    c = CAFE
    b.quad("word_white", c.at(3.50, 1.565, 0.275), c.at(3.86, 1.565, 0.275), c.at(3.86, 1.695, 0.275), c.at(3.50, 1.695, 0.275), [(0, 1), (1, 1), (1, 0), (0, 0)])
    b.quad("word_gold", c.at(6.6, 1.47, 0.012), c.at(7.42, 1.47, 0.012), c.at(7.42, 1.59, 0.012), c.at(6.6, 1.59, 0.012), [(1, 1), (0, 1), (0, 0), (1, 0)])
    b.quad("word_beer", c.at(8.52, 1.46, 0.012), c.at(9.12, 1.46, 0.012), c.at(9.12, 1.60, 0.012), c.at(8.52, 1.60, 0.012), [(1, 1), (0, 1), (0, 0), (1, 0)])
    # A string of small lamps behind a pane.
    for k in range(34):
        b.ball("neon", honore_people.seen(1712 + 4.7 * k, 400 + 0.0011 * (4.7 * k) * (160 - 4.7 * k) + 4 * (-1) ** k, -4.75), 0.006, 6)
    b.quad("word_gold", (0.41, 1.50, -9.9), (0.97, 1.50, -9.9), (0.97, 1.63, -9.9), (0.41, 1.63, -9.9), [(1, 1), (0, 1), (0, 0), (1, 0)])
    # A window box on the wall, and the cable of the cross.
    rng = np.random.default_rng(4)
    b.box("terracotta", w, (-0.16, 0.06), (5.52, 5.68), (0.02, 0.2), edge=0.01)
    for _ in range(150):
        p = w.at(rng.uniform(-0.24, 0.1), rng.uniform(5.64, 5.95), rng.uniform(0.0, 0.24))
        d, u = unit(rng.normal(size=3)) * 0.03, unit(rng.normal(size=3)) * 0.025
        b.quad("petal" if rng.random() < 0.25 else "leaf", p - d - u, p + d - u, p + d + u, p - d + u)
    b.tube("cable", [(x, y + r, -12.12), (x + 0.4, y + 0.85, -12.2), (-0.44, 6.15, -12.3)], 0.005, 5)
    # A machine for parking tickets.
    k = Frame((-0.60, 0, -12.1), (1, 0, 0), (0, 0, 1))
    b.box("meter", k, (0, 0.29), (0, 1.70), (-0.2, 0), edge=0.012, uv=lambda u, v, z: np.stack([u / 0.29, 1 - v / 1.70], 1))
    # The end of a zone where cars go slowly.
    z = Frame((-1.51, 1.98, -26.0), (1, 0, 0), (0, 0, 1))
    b.box("zone", z, (0, 0.40), (0, 0.50), (-0.02, 0), uv=lambda u, v, o: np.stack([u / 0.40, 1 - v / 0.50], 1))
    b.tube("signback", [(-1.31, 0, -26.05), (-1.31, 2.6, -26.05)], 0.03, 8)


# --- Street furniture


def sign_pole(b):
    x, z = -2.585, -9.14
    b.tube("pole", [(x, 0, z), (x, 2.92, z)], 0.032, 16)
    f = Frame((x, 2.62, z + 0.05), (1, 0, 0), (0, 0, 1))
    b.turned("steel", [(0.0, 0.0), (0.222, 0.0), (0.23, 0.006), (0.23, 0.014), (0.222, 0.018), (0.0, 0.018)], (x, 2.62, z - 0.05), 48, turn=tilt((1, 0, 0), 90))
    b.box("signback", f, (-0.26, 0.26), (-0.46, -0.25), (-0.12, -0.105), edge=0.004)
    for y in (0.14, -0.14, -0.31, -0.4):
        b.box("steel", f, (-0.13, 0.13), (y - 0.014, y + 0.014), (-0.1, -0.085), edge=0.003)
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
            c = back(s * 0.196, 0.360 + 0.0052 * k, 0.0)
            b.tube("tie", c + np.stack([0.030 * np.cos(q), np.zeros(14), 0.016 * np.sin(q)], 1), 0.0026, 5, closed=True)

    def panel(u, v):
        """Canes end where the frame is: what is beyond it lies on its middle line."""
        x, h = (1 - u * 2) * 0.150, v * 0.455
        top = 0.455 * np.clip(1 - np.abs(x / 0.1501) ** 5.5, 0, 1) ** (1 / 5.5) * (1 - 0.10 * (x / 0.17) ** 2)
        p = back(x, np.minimum(h, top), -0.004)
        return p, np.broadcast_to([0, -np.sin(lean), np.cos(lean)], p.shape)

    b.weave((PAIRS, PAIRS), panel, (50, 74), steps(12, 14), 0.0018)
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
    r, y = 0.30, 0.73
    b.turned("tabletop", [(r - 0.012, y - 0.001), (0.0, y - 0.0008)], sides=64)
    rim = [(r - 0.02, y - 0.036), (r - 0.003, y - 0.036), (r + 0.001, y - 0.032), (r + 0.002, y - 0.02), (r + 0.001, y - 0.005), (r - 0.003, y - 0.0005), (r - 0.012, y), (r - 0.013, y - 0.004)]
    b.turned("rim", rim, sides=72, smooth=60)
    b.turned("black", [(0.0, y - 0.03), (r - 0.02, y - 0.03)][::-1], sides=32)
    b.turned("castiron", [(0.035, 0.04), (0.03, 0.08), (0.021, 0.12), (0.021, y - 0.08), (0.03, y - 0.05), (0.05, y - 0.03)], sides=20)
    b.turned("castiron", [(0.21, 0.0), (0.215, 0.012), (0.19, 0.024), (0.08, 0.036), (0.035, 0.05)], sides=40)
    return b


def glass_model(kind, drink=None, size=1.0):
    """Walls of glasses are thin panes. Stems, thick bottoms and drinks are solid pieces with closed surfaces."""
    b = Bag()
    turned = lambda m, line, sides=48: b.turned(m, np.asarray(line) * size, sides=sides, smooth=50)
    if kind == "wine":
        bowl = np.array([(0.004, 0.0850), (0.018, 0.0915), (0.030, 0.1075), (0.0350, 0.1260), (0.0355, 0.1360), (0.0335, 0.1560), (0.0290, 0.1850)])
        turned("crystal", smoothed(bowl, 24))
        turned("solid", [(0.0, 0.0), (0.0300, 0.0), (0.0315, 0.0010), (0.0300, 0.0022), (0.0140, 0.0045), (0.0060, 0.0110), (0.0038, 0.0280), (0.0036, 0.0600), (0.0048, 0.0800), (0.0090, 0.0868), (0.0, 0.0872)])
        if drink:
            inner = smoothed(bowl, 24) - (0.0006, 0.0)
            inner = inner[(inner[:, 1] > 0.0885) & (inner[:, 1] < 0.137)]
            turned(drink, [(0.0, 0.0882), *inner, (0.0, inner[-1, 1])])
    elif kind == "bottle":
        line = smoothed(np.array([(0.0370, 0.008), (0.0370, 0.10), (0.0370, 0.17), (0.0340, 0.195), (0.0220, 0.222), (0.0150, 0.245), (0.0140, 0.29)]), 40)
        turned("crystal", line)
        turned("solid", [(0.0, 0.004), (0.0300, 0.0), (0.0350, 0.001), (0.0369, 0.007), (0.0366, 0.012), (0.0, 0.013)])
        turned("solid", [(0.0125, 0.288), (0.0165, 0.289), (0.0170, 0.294), (0.0165, 0.302), (0.0135, 0.304), (0.0125, 0.300), (0.0125, 0.288)])
        if drink:
            inner = line[line[:, 1] < 0.165] - (0.0007, 0.0)
            turned(drink, [(0.0, 0.0135), (inner[0, 0], 0.0135), *inner[1:], (0.0, inner[-1, 1])])
    elif kind == "tumbler":
        wall = np.array([(0.0300, 0.008), (0.0320, 0.05), (0.0350, 0.12)])
        turned("crystal", wall)
        turned("solid", [(0.0, 0.0), (0.0290, 0.0), (0.0300, 0.002), (0.0298, 0.009), (0.0, 0.0085)])
        if drink:
            turned(drink, [(0.0, 0.0095), (0.0292, 0.0095), (0.0313, 0.05), (0.0322, 0.07), (0.0, 0.0701)])
    elif kind == "beer":
        turned("crystal", [(0.0330, 0.008), (0.0370, 0.06), (0.0400, 0.15)])
        turned("solid", [(0.0, 0.0), (0.0320, 0.0), (0.0330, 0.002), (0.0328, 0.009), (0.0, 0.0085)])
        turned("beer", [(0.0, 0.0095), (0.0322, 0.0095), (0.0362, 0.06), (0.0382, 0.108), (0.0, 0.1081)])
        turned("foam", [(0.0384, 0.1085), (0.0390, 0.124), (0.0, 0.126)])
    return b


def smoothed(line, count):
    """More points on a line of (radius, height), along a curve through those that it has."""
    line = np.asarray(line, np.float64)
    at = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    return PchipInterpolator(at, line)(np.linspace(0, at[-1], count))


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
        ("napkin_white", 1.08, -3.88, 60), ("fork", 1.07, -3.88, 62), ("knife", 1.10, -3.86, 58), ("napkin_white", 1.45, -3.78, 65), ("fork", 1.44, -3.78, 66), ("knife", 1.465, -3.77, 63),
        ("salad", -0.62, -2.74, 40), ("pizza", -0.62, -4.40, 30), ("plate_used", -0.84, -4.28, 0), ("fork", -0.52, -4.62, 80),
        ("napkin_red", 1.02, -5.05, 20), ("steak", -0.80, -6.20, 0), ("salad", 0.75, -8.3, 0), ("espresso", 1.30, -6.35, 0),
    ):
        s.prop(name, (x, place, z), turn)
    for kind, drink, size, x, z in (
        ("wine", "water", 1.25, 1.270, -4.08), ("wine", "water", 1.25, 1.236, -3.87), ("wine", "redwine", 1.25, 1.336, -3.87), ("wine", "redwine", 1.25, 1.435, -4.06), ("bottle", "water", 1.2, 1.52, -3.97),
        ("bottle", "water", 1.15, -0.886, -2.62), ("wine", "water", 1.25, -0.80, -2.60), ("wine", "redwine", 1.2, -0.80, -2.98), ("wine", None, 1.2, -0.90, -2.90),
        ("beer", None, 1.1, -0.90, -4.76), ("wine", None, 1.2, -0.94, -4.55), ("wine", None, 1.2, -0.98, -5.80), ("bottle", "water", 1.15, -1.0, -5.92), ("beer", None, 1.1, -0.70, -6.05),
        ("tumbler", "water", 1.25, 1.24, -5.05), ("tumbler", None, 1.1, 1.05, -5.35), ("wine", None, 1.2, 1.45, -6.6),
        ("wine", None, 1.2, 0.90, -8.2), ("wine", None, 1.2, 0.97, -8.4), ("wine", "redwine", 1.2, 1.05, -8.3), ("wine", None, 1.2, 0.8, -8.5), ("wine", None, 1.2, 0.7, -8.15), ("bottle", "water", 1.15, 1.02, -8.5),
    ):
        s.add(f"{drink or 'empty'}_{kind}_{size}", lambda: glass_model(kind, drink, size), (x, place, z), 0)
    s.prop("satchel", (1.47, 0.57, -3.36), 80, paint={"": {"color": (0.45, 0.36, 0.32)}}, size=0.62)
    s.prop("phone", tuple(honore_people.seen(1562, 972, -3.40)), 60)
    s.prop("coat_leather", (0.25, 0.24, -3.04), 68, name="coat_black", paint={"": {"color": (0.05, 0.05, 0.06)}}, size=0.75)
    s.prop("coat_denim", (0.40, 0.18, -5.20), 72, name="coat_navy", paint={"": {"color": (0.10, 0.13, 0.32)}})


# --- Vehicles


def bus(b):
    """The front of a city bus that comes down the street."""
    f = Frame((-7.1, ROAD, -37.0), (1, 0, 0), (0, 0, 1))
    b.box("bus_green", f, (0, 2.5), (0.3, 1.05), (-11, 0), edge=0.1)
    b.box("bus_white", f, (0, 2.5), (1.0, 2.85), (-11, -0.02), edge=0.14)
    b.box("bus_glass", f, (0.08, 2.42), (1.05, 2.42), (-0.05, 0.02), edge=0.03)
    b.box("bus_glass", f, (2.44, 2.52), (1.2, 2.3), (-10.5, -0.4), skip="ahHoO")
    b.box("bus_lamps", f, (0.7, 1.8), (2.18, 2.36), (0.0, 0.03), uv=lambda x, y, z: np.stack([(x - 0.7) / 1.1, 1 - (y - 2.18) / 0.18], 1))
    for x in (0.22, 2.02):
        b.box("bus_light", f, (x, x + 0.26), (0.55, 0.72), (0.0, 0.03), edge=0.01)
        b.turned("black", [(0.0, 0.0), (0.48, 0.0), (0.48, 0.3), (0.0, 0.3)], f.at(x + (0.3 if x > 1 else 0.0), 0.48, -2.2), 24, turn=tilt((0, 0, 1), 90))


def bicycle(b):
    """A red folding bicycle, of which the camera catches the rear half."""
    x, z, r = -2.62, -4.98, 0.205
    hub = np.array([x, r + 0.004, z])
    side = turn_y(12)
    w = lambda y, a, o=0.0: hub + side @ np.array([o, y, a])
    front = 1.02
    for at in (0.0, front):
        c = w(0.0, at)
        axle = side @ tilt((0, 0, 1), 90)
        t = np.linspace(0, 2 * np.pi, 41)[:-1]
        ring = lambda q: np.stack([w(q * np.sin(k), at + q * np.cos(k)) for k in t])
        b.tube("rubber", ring(r - 0.018), 0.02, 10, closed=True)
        b.tube("steel", ring(r - 0.043), 0.011, 8, closed=True)
        b.turned("steel", [(0.0, -0.045), (0.018, -0.045), (0.024, -0.035), (0.012, -0.03), (0.012, 0.03), (0.024, 0.035), (0.018, 0.045), (0.0, 0.045)], c, 14, turn=axle)
        for k in range(20):
            a = 2 * np.pi * k / 20
            s = 0.03 if k % 2 else -0.03
            b.tube("steel", [w(0.02 * np.sin(a + 0.6), at + 0.02 * np.cos(a + 0.6), s), w((r - 0.05) * np.sin(a), at + (r - 0.05) * np.cos(a))], 0.0011, 4, caps=False)
        # Fenders.
        k = np.linspace(0.15, 2.7, 16)
        b.tube("bike_red", [w((r + 0.016) * np.sin(q), at - (r + 0.016) * np.cos(q) * (1 if at == 0 else -1)) for q in k], 0.019, 8, squash=0.35)
    crank = w(0.06, 0.36)
    seat = w(0.42, 0.16)
    for o in (-0.05, 0.05):
        b.tube("bike_red", [w(0, 0, o), w(0.055, 0.33, o * 0.6)], 0.009, 8)
        b.tube("bike_red", [w(0, 0, o), w(0.27, 0.2, o * 0.4)], 0.008, 8)
    b.tube("bike_red", [crank, w(0.30, 0.19)], 0.017, 12)
    b.tube("steel", [w(0.26, 0.205), seat], 0.0135, 12)
    b.tube("bike_red", [w(0.1, 0.32), w(0.2, 0.55), w(0.27, 0.84)], 0.024, 12)
    b.tube("bike_red", [w(0.18, 0.90), w(0.36, 0.82)], 0.018, 12)
    b.tube("steel", [w(0.36, 0.82), w(0.78, 0.72)], 0.014, 12)
    b.tube("steel", [w(0.78, 0.72, -0.27), w(0.8, 0.70, 0.0), w(0.78, 0.72, 0.27)], 0.011, 10)
    for o in (-0.22, 0.22):
        b.tube("black", [w(0.78, 0.72, o - 0.05), w(0.78, 0.72, o + 0.05)], 0.016, 10)
        b.tube("bike_red", [w(0.0, front, o * 0.2), w(0.2, 0.91, o * 0.15)], 0.009, 8)
    # The saddle, the luggage rack, the chain wheel and pedals.
    u, v = np.meshgrid(np.linspace(-1, 1, 15), np.linspace(0, 1, 21))
    half = 0.012 + 0.058 * np.clip(1 - v * 1.35, 0, 1) ** 0.8 + 0.012 * v
    top = 0.455 + 0.012 * np.cos(v * 5) - 0.030 * np.abs(u) ** 2.6
    b.sheet("black", np.stack([w(h, 0.02 + 0.27 * q, o) for h, q, o in zip(top.ravel(), v.ravel(), (u * half).ravel())]).reshape(21, 15, 3)[:, ::-1])
    for o in (-0.055, 0.0, 0.055):
        b.tube("bike_red", [w(0.265, -0.2, o), w(0.265, 0.17, o)], 0.0055, 6)
    for o in (-0.055, 0.055):
        b.tube("bike_red", [w(0.0, -0.01, o), w(0.265, -0.1, o)], 0.005, 6)
    b.turned("steel", [(0.0, -0.003), (0.075, -0.003), (0.075, 0.003), (0.0, 0.003)], crank + side @ np.array([0.05, 0, 0]), 32, turn=side @ tilt((0, 0, 1), 90))
    for s in (-1, 1):
        end = crank + side @ np.array([0.075 * s, -0.12 * s, 0.1 * s])
        b.tube("steel", [crank + side @ np.array([0.06 * s, 0, 0]), end], 0.008, 8)
        b.box("black", Frame(end, side @ np.array([1.0, 0, 0]), side @ np.array([0.0, 0, 1])), (0, 0.09) if s > 0 else (-0.09, 0), (-0.012, 0.012), (-0.03, 0.03), edge=0.004)


def crumpled(b, material, at, size, turn, seed):
    """Clothes that someone put down: a heap with folds."""
    rng = np.random.default_rng(seed)
    n = 110
    u, v = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    fold = np.zeros((n, n))
    for q in (3, 4, 6, 7, 10, 13, 17):
        a, s = rng.uniform(0, np.pi), rng.uniform(0, 6)
        way = u * np.cos(a) + v * np.sin(a) + 0.16 * np.sin(2.6 * u + s) * np.cos(2.1 * v - s) + 0.06 * np.sin(6 * v + 2 * s)
        fold += (1 - 2 * np.abs(np.sin(q * way * 0.5 + s))) * 1.5 / q
    round_ = np.arctan2(v, u)
    edge = 1 + 0.10 * np.sin(3 * round_ + seed) + 0.05 * np.sin(7 * round_ + 2 * seed)
    h = np.clip(1 - np.maximum(np.abs(u), np.abs(v)) ** 4, 0, 1) ** 0.6 * np.clip(0.55 + 0.75 * fold, 0.04, 2)
    p = np.stack([u * size[0] * edge, h * size[1], v * size[2] * edge], 2) @ turn_y(turn).T + np.asarray(at)
    b.sheet(material, p[::-1], None)


def basket(b, at):
    """A small basket of black cane for bread."""
    t = np.linspace(0, 2 * np.pi, 33)[:-1]
    for k in range(11):
        r = 0.062 + 0.026 * (k / 10) ** 0.8
        y = 0.004 + 0.0105 * k
        b.tube("warp", np.stack([at[0] + (r + 0.002 * (-1) ** (np.arange(32) + k)) * np.cos(t), np.full(32, at[1] + y), at[2] + (r + 0.002 * (-1) ** (np.arange(32) + k)) * np.sin(t)], 1), 0.0052, 6, closed=True)
    b.turned("warp", [(0.06, 0.002), (0.0, 0.002)][::-1], at, 24)


def clothes(b):
    crumpled(b, "sweatshirt", (-1.03, 0.465, -2.64), (0.21, 0.085, 0.14), 25, 3)
    # A cardigan that someone sits on, and hangs from the seat.
    crumpled(b, "cardigan", (1.62, 0.47, -3.20), (0.22, 0.10, 0.09), -8, 5)
    a, h = np.meshgrid(np.linspace(0, 1, 40), np.linspace(0, 1, 24))
    fold = 0.018 * np.sin(a * 21 + 2 * h) * (0.3 + h) + 0.010 * np.sin(a * 47 + 1)
    b.sheet("cardigan", np.stack([1.60 + 0.30 * a + 0.03 * h * np.sin(9 * a), 0.52 - (0.20 + 0.16 * np.sin(np.pi * np.clip(a * 1.2 - 0.1, 0, 1))) * h, -3.13 + fold + 0.02 * h], 2)[::-1])
    basket(b, (-0.98, 0.7315, -2.86))


def vehicles(s):
    s.prop("car_dark", (-3.80, ROAD, -5.86), 180.5, name="car_black", paint={"Paint2": {"color": (0.015, 0.016, 0.019)}})
    s.prop("car_red", (-3.86, ROAD, -9.55), 179.0, paint={"_material": {"color": (0.36, 0.008, 0.022)}})
    s.prop("car_dark", (-3.95, ROAD, -14.4), 180.0, name="car_silver", paint={"Paint2": {"color": (0.42, 0.44, 0.47), "metal": 0.0, "rough": 0.16}})
    s.prop("car_dark", (-12.6, ROAD, -27.0), 95.0)
    s.prop("van_white", (-3.95, ROAD, -20.0), 180.0)
    s.prop("scooter", (-13.0, 0.0, -40.0), 70.0)
    for k, z in enumerate((-46.0, -52.5, -59.0, -66.0)):
        s.prop(("car_red", "car_dark")[k % 2], (-3.9, ROAD, z), 180.0)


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
        x = honore_textures.MATERIALS[name]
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
        if x.get("solid"):
            e["KHR_materials_volume"] = {"thicknessFactor": 0.01}
        if x.get("thin"):
            e["KHR_materials_diffuse_transmission"] = {"diffuseTransmissionFactor": x["thin"]}
        if e:
            m["extensions"] = e
        if x.get("cut"):
            m["alphaMode"] = "MASK"
        self.g.g["materials"].append(m)
        self.materials[name] = len(self.g.g["materials"]) - 1
        return self.materials[name]

    def mesh(self, bag):
        out = []
        for name, (pos, nor, uv, tris) in bag.merged().items():
            x = honore_textures.MATERIALS[name]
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
        for p in honore_people.PLACED:
            a = -np.radians(p["heading"]) / 2
            extras = {"person": p["figure"], "clip": p["clip"], "time": p.get("time", 0.0), "pace": p.get("pace", 0.0), "seat": p.get("seat", 0.0), "dye": list(p["dye"]), "keeps": p["keeps"], "hair": list(p["hair"])}
            self.g.g["nodes"].append({"name": p["name"], "translation": [p["at"][0], 0.0, p["at"][1]], "rotation": [0.0, float(np.sin(a)), 0.0, float(np.cos(a))], "extras": extras})

    def scans(self):
        for name, (x, z), heading in honore_people.SCANNED:
            self.node(name, self.borrow(name, {}, "scans"), (x, 0, z), heading)

    def save(self):
        OUT.mkdir(parents=True, exist_ok=True)
        extras = {"settings": [{"name": k, "value": v} for k, v in SETTINGS.items()]}
        self.g.g["scenes"], self.g.g["scene"] = [{"nodes": list(range(len(self.g.g["nodes"]))), "extras": extras}], 0
        self.g.save(OUT / "honore.gltf")
        print(f"{len(self.g.data) / 1e6:.0f} MB")


def main():
    if "plain" not in sys.argv:
        honore_textures.make(OUT / "textures")
        honore_people.make(OUT / "people")
    s = Scene()
    for name, make in (("long_house", long_house), ("houses", other_houses), ("ground", ground), ("cafe", cafe_front), ("awning", awning), ("terrace", terrace), ("signs", sign_pole), ("bus", bus), ("bicycle", bicycle)):
        s.build(name, make)
    s.build("lanterns", lambda b: [lantern(b, STREET + 2.9, z, 1) for z in (-51.0, -72, -95, -120, -145)])
    s.build("clothes", clothes)
    vehicles(s)
    furniture(s)
    s.camera()
    s.people()
    s.scans()
    s.save()


if __name__ == "__main__":
    main()
