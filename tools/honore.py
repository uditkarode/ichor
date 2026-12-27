# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["ufbx==0.0.13", "etcpak==0.9.15", "pillow", "numpy", "scipy"]
# ///
"""Builds a sidewalk café in the Rue Saint-Honoré in Paris on an autumn afternoon, in assets/honore.

Run it with: uv run tools/honore.py, after tools/people.py
Then: build/ichor serve scene=assets/honore/honore.gltf size=1620x1080

Places are in meters. The street runs along -z, x goes to the right and y up. The camera is above the origin. The front of
the café is not quite parallel to the houses across the street.
"""
import json
import pathlib
import sys

import numpy as np

import honore_people
import honore_textures
import people
from shapes import Bag, Frame, tilt, turn_y, unit

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets/honore"

EYE = 1.42
# Degrees: where the camera looks, clockwise from the street, up, and how far it leans to the right.
YAW, PITCH, ROLL = 3.07, 2.24, 0.49
# 18 mm on a sensor of 23.5 by 15.67 mm.
FOV = 2 * np.arctan(15.67 / 2 / 18.0)

# The start of a session. The sun is that of 30 October 2016 at 14:51 in Paris, clockwise from the street.
SETTINGS = {
    "sun.height": 20.6, "sun.heading": 278.7, "clouds": 0.0, "wind": 5.0, "haze": 1.3, "fog": 0.0005,
    "aperture": 12.2, "focus": 3.4, "shutter": 0.004,
}

STREET = -16.2  # the houses across the street
CORNER = -35.2  # where they begin
BAY = 3.25
BAYS = 39
CURB = -2.81
ROAD = -0.13

s = np.sin(np.radians(-2.66))
c = np.cos(np.radians(-2.66))
# Along the front of the café, away from the camera, and out of it towards the street.
CAFE = Frame((2.45, 0, 0), (s, 0, -c), (-c, 0, -s))


def bag():
    return Bag()


# --- The houses across the street


def rail(b, f, a, h, o, height=0.92, every=0.125, panel=0.42):
    """An iron balcony: bars between two rails, and a panel with circles at each end."""
    a0, a1 = a
    b.box("iron", f, (a0, a1), (h + height - 0.035, h + height), (o - 0.025, o + 0.025))
    b.box("iron", f, (a0, a1), (h + 0.06, h + 0.085), (o - 0.012, o + 0.012))
    n = max(int((a1 - a0 - panel) / every), 1)
    for k in range(n + 1):
        x = a0 + panel / 2 + (a1 - a0 - panel) * k / n
        b.box("iron", f, (x - 0.008, x + 0.008), (h, h + height - 0.03), (o - 0.008, o + 0.008), skip="hH")
    for x0 in (a0, a1 - panel / 2):
        x1 = x0 + panel / 2
        mid = (x0 + x1) / 2
        for x in (x0 + 0.012, x1 - 0.012):
            b.box("iron", f, (x - 0.012, x + 0.012), (h, h + height), (o - 0.014, o + 0.014), skip="hH")
        r = panel / 4 - 0.02
        t = np.linspace(0, 2 * np.pi, 17)
        for y in np.linspace(h + 0.2, h + height - 0.18, 3):
            b.tube("iron", f.at(mid + r * np.cos(t[:-1]), y + r * np.sin(t[:-1]), o), 0.009, 4, closed=True)


def window(b, f, a, h, depth=0.34, rows=(0.72,), rail_height=0.0, blind=0.0):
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
    for x0, x1 in ((a0, a0 + w), (a1 - w, a1), (mid - 0.06, mid + 0.06)):
        b.box("sash", f, (x0, x1), (h0, h1), (g, g + 0.06), skip="hHo")
    for y in (h0, h1 - 0.07, *(h0 + (h1 - h0) * r for r in rows)):
        b.box("sash", f, (a0 + w, a1 - w), (y, y + 0.07), (g, g + 0.05), skip="aAo")
    if blind > 0:
        b.box("curtain", f, (a0 + w, a1 - w), (h1 - (h1 - h0) * blind, h1), (g + 0.001, g + 0.004), skip="aAhHo")
    if rail_height > 0:
        o = -0.05
        b.box("iron", f, (a0, a1), (h0 + rail_height - 0.03, h0 + rail_height), (o - 0.02, o + 0.02))
        b.box("iron", f, (a0, a1), (h0 + 0.05, h0 + 0.075), (o - 0.012, o + 0.012))
        t = np.linspace(0, 2 * np.pi, 13)[:-1]
        r = (rail_height - 0.12) / 2
        for k in range(4):
            x = a0 + (a1 - a0) * (k + 0.5) / 4
            b.tube("iron", f.at(x + r * 1.15 * np.cos(t), h0 + 0.06 + r + r * np.sin(t), o), 0.010, 4, closed=True)


def surround(b, f, a, h, wide=0.17, out=0.05):
    """The raised stone band around a window."""
    (a0, a1), (h0, h1) = a, h
    b.box("stone", f, (a0 - wide, a0), (h0, h1 + wide), (0, out), skip="oh")
    b.box("stone", f, (a1, a1 + wide), (h0, h1 + wide), (0, out), skip="oh")
    b.box("stone", f, (a0, a1), (h1, h1 + wide), (0, out), skip="oaA")
    b.box("stone", f, (a0 - wide, a1 + wide), (h1 + wide, h1 + wide + 0.05), (0, out + 0.03), skip="o")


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


def bay(b, f, a, rng, near=True, opening=1.05, wide=0.61, posters=True):
    """One bay of the long house, `a` from its start to its end."""
    a0, a1 = a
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
    b.box("pane", f, (q0, q1), (0.35, 2.75), (-0.62, -0.6), skip="aAhHo")
    if near and posters:
        b.box("poster", f, (q0 + 0.05, q1 - 0.05), (0.4, 2.7), (-0.6, -0.597), skip="aAhHo", uv=lambda x, y, z: np.stack([(x - q0) / (q1 - q0), 1 - (y - 0.4) / 2.3], 1))
    b.box("black", f, (q0, q1), (2.72, 4.0), (-0.58, -0.52), skip="aAo")
    b.box("black", f, (q0, q1), (0.0, 0.35), (-0.6, -0.5), skip="aAo")
    b.box("shutter", f, (q0, q1), (4.0, SHOP_TOP), (-0.5, -0.44), skip="aAoH")
    b.box("black", f, (q0, q1), (3.98, 4.03), (-0.5, -0.41), skip="aAo")
    for x in (q0, q1 - 0.05):
        b.box("black", f, (x, x + 0.05), (0, 4.0), (-0.6, -0.5), skip="ohH")
    # The balcony on its corbels.
    b.profile("stone", f, [(5.86, -0.05), (5.86, 0.03), (5.94, 0.05), (6.0, 0.05)], (a0, a1))
    b.box("stone", f, (a0, a1), (6.0, 6.52), (-0.1, 0.0), skip="oaAhH")
    n = 6
    for k in range(n):
        x = a0 + (a1 - a0) * (k + 0.5) / n
        corbel = [(5.9, 0.0), (5.95, 0.2), (6.08, 0.3), (6.2, 0.33), (6.28, 0.5), (6.4, 0.62), (6.52, 0.62), (6.52, 0.0)]
        b.profile("stone", f, corbel, (x - 0.11, x + 0.11), caps=True)
    b.profile("stone", f, [(6.52, 0.0), (6.52, 0.72), (6.57, 0.74), (6.6, 0.8), (6.74, 0.82), (6.74, 0.0)], (a0, a1))
    rail(b, f, (a0, a1), 6.74, 0.74, every=0.125 if near else 0.25)
    # The first floor, with a small roof above each window.
    w0, w1 = mid - wide, mid + wide
    window(b, f, (w0, w1), (6.76, 9.64), blind=rng.choice([0, 0, 0.3, 0.9]))
    surround(b, f, (w0, w1), (6.76, 9.64))
    b.profile("stone", f, [(10.02, 0.0), (10.02, 0.05), (10.12, 0.08), (10.22, 0.1), (10.25, 0.26), (10.34, 0.28), (10.38, 0.33), (10.42, 0.33), (10.52, 0.0)], (w0 - 0.38, w1 + 0.38), caps=True)
    # The second floor on its string course.
    b.profile("stone", f, [(11.1, 0.0), (11.1, 0.04), (11.2, 0.05), (11.24, 0.12), (11.33, 0.14), (11.37, 0.0)], (a0, a1))
    window(b, f, (w0, w1), (11.42, 13.77), rows=(), rail_height=0.45, blind=rng.choice([0, 0, 0.25, 0.6]))
    surround(b, f, (w0, w1), (11.42, 13.77), 0.15)
    # The cornice below the upper balcony, with its teeth.
    b.profile("stone", f, [(14.12, 0.0), (14.12, 0.05), (14.22, 0.08), (14.26, 0.12), (14.5, 0.12)], (a0, a1))
    n = 13
    for k in range(n):
        x = a0 + (a1 - a0) * (k + 0.5) / n
        b.box("stone", f, (x - 0.065, x + 0.065), (14.34, 14.52), (0.1, 0.42), skip="oH")
    b.profile("stone", f, [(14.5, 0.0), (14.5, 0.46), (14.62, 0.5), (14.68, 0.56), (14.86, 0.6), (14.9, 0.6), (14.9, 0.0)], (a0, a1))
    rail(b, f, (a0, a1), 14.95, 0.52, every=0.125 if near else 0.25)
    window(b, f, (w0, w1), (15.0, 16.57), rows=(), blind=rng.choice([0, 0.2]))
    surround(b, f, (w0, w1), (15.0, 16.57), 0.14)
    b.profile("stone", f, [(17.05, 0.0), (17.1, 0.05), (17.18, 0.06), (17.24, 0.16), (17.38, 0.2), (17.42, 0.36), (17.5, 0.4)], (a0, a1))
    b.profile("zinc", f, [(17.5, 0.4), (17.58, 0.42), (17.58, -0.5), (17.6, -0.5)], (a0, a1))
    rail(b, f, (a0, a1), 17.58, 0.24, 0.86, every=0.125 if near else 0.25)
    # The roof with a dormer.
    slope = [(17.6, -0.35), (20.9, -1.65)]
    b.profile("slate", f, slope, (a0, a1))
    b.profile("zinc", f, [(20.9, -1.6), (21.0, -1.6), (21.05, -1.75), (21.9, -5.5)], (a0, a1))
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
        b.quad("zinc", *q)
    # The thin walls between the bays' windows.
    holes = [(w0, w1, 6.76, 9.64), (w0, w1, 11.42, 13.77), (w0, w1, 15.0, 16.57)]
    wall(b, f, (a0, a1), (6.5, 17.1), holes)
    b.box("dark", f, (a0, a1), (0, 6.0), (-1.2, -1.19), skip="aAhHo")
    # One window in ten has something on the balcony on the roof.
    if rng.random() < 0.6:
        b.box("iron", f, (mid - 0.5, mid + 0.5), (19.95, 19.98), (face - 0.5, face - 0.46))
        for x in (mid - 0.5, mid + 0.47):
            b.box("iron", f, (x, x + 0.03), (19.5, 19.98), (face - 0.5, face - 0.46))


def long_house(b):
    rng = np.random.default_rng(3)
    f = Frame((STREET, 0, CORNER), (0, 0, -1), (1, 0, 0))
    first = 0.35
    for k in range(BAYS):
        bay(b, f, (first + k * BAY, first + (k + 1) * BAY), rng, near=k < 14)
    end = first + BAYS * BAY
    b.box("stone", f, (end, end + 0.4), (0, 17.5), (-6, 0.05), skip="oh")
    b.box("stone", f, (0, first), (0, 17.1), (-1, 0.0), skip="ohA")
    # The cut corner.
    along = unit(np.array([-19.04 - -16.16, 0, -32.72 - -35.3]))
    g = Frame((STREET, 0, CORNER), along, (-along[2], 0, along[0]))
    if g.out[0] < 0:
        g.out = -g.out
    bay(b, g, (0.0, 4.6), rng, opening=1.32, wide=0.78)
    h = Frame(g.at(4.6, 0, 0), (-1, 0, 0), (0, 0, 1))
    for k in range(5):
        bay(b, h, (k * BAY, (k + 1) * BAY), rng, near=False)
    b.box("roof", Frame((STREET, 0, CORNER), (0, 0, -1), (1, 0, 0)), (1.0, end), (20.8, 20.9), (-14, -5), skip="hoO")


def plain_house(b, f, length, floors, rng, stone="stone_far", height=3.2, bay_width=2.7, first=3.6, roof=True):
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
    b.box(stone, f, (0, length), (0, top), (-9, -8.9), skip="o")
    for a, side in ((0, "Ah"), (length, "ah")):
        b.box(stone, f, (a - 0.01, a + 0.01), (0, top), (-9, 0), skip=side)


def other_houses(b):
    rng = np.random.default_rng(8)
    # Across the street and nearer than the corner. The sun comes through the gaps between them.
    left = lambda z: Frame((STREET, 0, z), (0, 0, -1), (1, 0, 0))
    plain_house(b, left(-15.5), 7.5, 5, rng)
    plain_house(b, left(34.0), 31.0, 5, rng)
    # On this side, above the café and farther up the street.
    side = Frame((2.45, 0, 14.0), CAFE.along, CAFE.out)
    up = Frame(side.at(0, 4.3, 0), side.along, side.out)
    plain_house(b, up, 26.0, 4, rng, first=0.3)
    right = lambda z, x: Frame((x, 0, z), (0, 0, -1), (-1, 0, 0))
    plain_house(b, right(-12.6, -0.42), 44.0, 5, rng)
    plain_house(b, right(-63.0, -0.9), 90.0, 5, rng)
    # Where the street ends, a square and a house across it.
    plain_house(b, Frame((-13.0, 0, -182.0), (1, 0, 0), (0, 0, 1)), 9.5, 4, rng)
    plain_house(b, Frame((-3.5, 0, -182.0), (0.42, 0, -0.91), (-0.91, 0, -0.42)), 60.0, 4, rng)
    plain_house(b, Frame((-24.0, 0, -250.0), (1, 0, 0), (0, 0, 1)), 60.0, 5, rng)
    # Behind the camera.
    plain_house(b, Frame((8.0, 0, 46.0), (-1, 0, 0), (0, 0, -1)), 30.0, 5, rng)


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
        b.box("frame", f, (a - 0.035, a + 0.035), (0, top), (-0.05, 0.07), edge=0.004, skip="hH")
        b.box("frame", f, (a - 0.03, a + 0.03), (upper, 4.05), (-0.04, 0.04), edge=0.003, skip="hH")
        if i + 1 < len(posts):
            q = posts[i + 1]
            m = 0.062
            for x in (a + 0.04, q - 0.04 - m):
                b.box("frame", f, (x, x + m), (0.02, top - 0.03), (-0.03, 0.035), edge=0.004, skip="hH")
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
    # The dark pillar beside the camera.
    b.box("frame", f, (3.16, 3.3), (0, top), (-0.1, 0.16), edge=0.006, skip="hH")
    b.box("black", f, (-1.0, 3.16), (0, 4.4), (-0.1, 0.12), edge=0.006, skip="hH")
    b.box("black", f, (2.95, 3.1), (0, top), (0.1, 0.2), edge=0.006, skip="hH")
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
    b.box("neon", f, (2.6, 4.8), (2.62, 2.64), (-3.05, -3.03))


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
    ripple = 0.006 * np.sin(a * 23 + 3 * v) * (1 - v) + 0.004 * np.sin(a * 9.0 + 1.0)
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
    wave = v * (0.012 * np.sin(a * 11) + 0.009 * np.sin(a * 27 + 1.7) + 0.02 * np.sin(a * 2.7))
    b.sheet("hem", f.at(a, 3.38 - 0.52 * v, bar[1] + 0.035 + wave), np.stack(np.broadcast_arrays((a - a0) / (a1 - a0), v), 2))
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
    b.sheet("flank", e.at(x, low + (top - low) * y, z), np.stack(np.broadcast_arrays(x / 2.72, 1 - (low + (top - low) * y - low) / 2.4), 2))
    z = 0.03 * (1 - y) * np.sin(x * 14) + 0.012 * np.sin(x * 31) * (1 - y)
    b.sheet("flank_hem", e.at(x, 2.24 + 0.31 * y, z + 0.02), np.stack(np.broadcast_arrays(x / 2.72, 1 - y), 2))
    b.box("roller", e, (-0.05, 2.73), (2.5, 2.56), (-0.02, 0.03), edge=0.01)
    # Its own canvas goes on up the street.
    g = np.linspace(0, 1, 12)[:, None]
    i = np.linspace(0, 2.4, 24)[None]
    b.sheet("canvas", e.at(2.72 - 2.77 * g, 3.0 + 2.77 * 0.74 * g - 0.05 * np.sin(np.pi * g), -i))
    b.tube("canvas", [e.at(2.72, 3.0, 0), e.at(1.96, 3.56, 0.0), e.at(-0.05, 5.05, 0)], 0.025, 10)
    b.tube("rod", [e.at(2.73, 2.98, 0.0), e.at(1.86, 3.86, 0.0), e.at(1.0, 4.7, 0.0)], 0.011, 8)


def heater(b, at, globes):
    """A gas heater that hangs below the canvas: a wide hood, a burner in a cage, a cup, and lamps on brass arms."""
    x, z = at
    p = lambda y: (x, y, z)
    hood = [(0.02, 0.62), (0.05, 0.615), (0.11, 0.6), (0.2, 0.575), (0.38, 0.53), (0.4, 0.52), (0.405, 0.505), (0.4, 0.497), (0.385, 0.505), (0.2, 0.55), (0.12, 0.565)]
    b.turned("galvanized", hood[::-1], p(2.55), 64, smooth=80)
    b.turned("black", [(0.0, 0.66), (0.08, 0.66), (0.085, 0.63), (0.05, 0.62)][::-1], p(2.55), 24)
    b.turned("burner", [(0.122, 0.33), (0.128, 0.335), (0.128, 0.565), (0.12, 0.57)], p(2.55), 40)
    for y in (0.33, 0.37, 0.41):
        b.turned("burner", [(0.128, y), (0.135, y + 0.006), (0.135, y + 0.018), (0.128, y + 0.024)], p(2.55), 40)
    cup = [(0.03, -0.38), (0.042, -0.375), (0.045, -0.35), (0.05, -0.31), (0.078, -0.2), (0.079, -0.19), (0.066, -0.185), (0.069, -0.16), (0.082, -0.06), (0.088, -0.02), (0.108, 0.06), (0.128, 0.16), (0.134, 0.24), (0.134, 0.3), (0.13, 0.33)]
    b.turned("cup", cup, p(2.55), 48, smooth=30)
    b.turned("cup", [(0.0, -0.42), (0.085, -0.42), (0.09, -0.415), (0.09, -0.402), (0.085, -0.398), (0.03, -0.396), (0.03, -0.37)], p(2.55), 40)
    # The thermostat.
    f = Frame((x, 2.55, z), (0, 0, 1), (-1, 0, 0))
    b.box("black", f, (-0.035, 0.035), (-0.2, -0.05), (0.07, 0.095), edge=0.006)
    b.turned("black", [(0.0, 0.05), (0.02, 0.05), (0.025, 0.045), (0.027, 0.0)][::-1], (x - 0.095, 2.55 - 0.1, z), 20, turn=tilt((0, 0, 1), 90))
    b.box("steel", f, (0.02, 0.05), (-0.4, -0.16), (-0.09, -0.086))
    # The pipe that brings the gas and carries it all.
    e = Frame((0, 0, 0), CAFE.along, CAFE.out)
    d = 2.45 - 0.0465 * -z - x
    r = np.array([x, 2.55 - 0.12, z])
    pipe = [r - e.out * 0.07, r - e.out * (d - 0.32), r - e.out * (d - 0.28) + (0, 0.04, 0), r - e.out * (d - 0.28) + (0, 1.0, 0), r - e.out * (d - 0.02) + (0, 1.04, 0)]
    b.tube("pipe", pipe, 0.016, 10)
    b.tube("pipe", [r + (0, 0.77, 0), r + (0, 1.05, 0) - e.out * 0.1, r + (0, 1.38, 0) - e.out * (d - 0.05)], 0.014, 8)
    for turn, lit in globes:
        t = turn_y(turn)
        w = lambda q: t @ np.asarray(q) + np.array([x, 2.13, z])
        b.tube("brass", [w((0, 0, -0.05)), w((0, 0.0, -0.1)), w((0, 0.035, -0.15))], 0.006, 8)
        b.tube("cable", [w((0.01, 0, -0.06)), w((0.02, -0.05, -0.11)), w((0.01, -0.03, -0.15)), w((0.0, 0.03, -0.152))], 0.004, 6)
        b.turned("brass", [(0.01, 0.0), (0.03, 0.005), (0.032, 0.02), (0.018, 0.028), (0.018, 0.04), (0.04, 0.045), (0.042, 0.052), (0.03, 0.058)], w((0, 0.03, -0.15)), 20)
        if lit:
            b.ball("globe", w((0, 0.16, -0.15)), 0.075, 40)


def terrace(b):
    f = CAFE
    for (x, z), globes in {(0.80, -1.92): [(200, 0)], (0.765, -3.64): [(78, 1), (250, 0)], (0.73, -5.45): [(60, 1), (330, 1)], (0.62, -6.95): [(75, 1), (300, 1)]}.items():
        heater(b, (x, z), globes)
    # A screen of glass closes the terrace at the far end.
    e = Frame((0, 0, -9.92), (1, 0, 0), (0, 0, 1))
    for x0, x1, m in ((0.31, 0.37, "frame"), (1.0, 1.14, "frame"), (1.72, 2.06, "black")):
        b.box(m, e, (x0, x1), (0, 2.4), (-0.03, 0.03), edge=0.004, skip="hH")
    b.box("frame", e, (0.31, 2.06), (2.31, 2.4), (-0.032, 0.032), edge=0.004)
    b.box("frame", e, (0.37, 1.72), (0.0, 0.3), (-0.025, 0.025), edge=0.004)
    for x0, x1 in ((0.37, 1.0), (1.14, 1.72)):
        b.box("glass", e, (x0, x1), (0.3, 2.31), (-0.003, 0.003), skip="aAhHo")
    # The house after it stands farther out: a wall with old plaster above a shop.
    w = Frame((-0.44, 0, -12.4), (1, 0, 0), (0, 0, 1))
    b.box("plaster", w, (0, 3.2), (4.55, 16.0), (-0.2, 0), skip="o")
    b.box("plaster", w, (0, 0.21), (0, 4.55), (-0.2, 0.0), skip="oH")
    b.box("cladding", w, (0.21, 2.9), (0.0, 4.55), (-0.2, 0.02), skip="o")
    b.box("cladding", w, (0.14, 0.62), (3.9, 4.0), (0.02, 0.22), edge=0.01)
    b.box("frame", w, (0.42, 1.35), (2.05, 3.1), (0.02, 0.06), edge=0.004)
    b.box("poster_food", w, (0.47, 1.3), (2.1, 3.05), (0.05, 0.062), skip="aAhHo", uv=lambda x, y, z: np.stack([(x - 0.47) / 0.83, 1 - (y - 2.1) / 0.95], 1))
    b.box("cladding", w, (0.4, 1.4), (1.92, 1.98), (0.02, 0.14), edge=0.006)
    b.box("poster_care", w, (0.62, 1.09), (0.85, 1.78), (0.02, 0.03), skip="ho", uv=lambda x, y, z: np.stack([(x - 0.62) / 0.47, 1 - (y - 0.85) / 0.93], 1))
    b.box("white", w, (1.9, 2.32), (0.4, 3.0), (0.02, 0.05), edge=0.004)
    b.box("cladding", w, (1.45, 1.52), (0.0, 3.2), (0.02, 0.1), edge=0.004)
    b.box("cladding", w, (1.72, 1.84), (0.0, 3.2), (0.02, 0.1), edge=0.004)
    b.box("shopglass", w, (1.52, 1.72), (0.2, 3.1), (0.02, 0.03), skip="ho")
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
    # A machine for parking tickets.
    k = Frame((-0.62, 0, -13.7), (1, 0, 0), (0, 0, 1))
    b.box("meter", k, (0, 0.32), (0, 1.78), (-0.2, 0), edge=0.012, uv=lambda u, v, z: np.stack([u / 0.32, 1 - v / 1.78], 1))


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


def zigzag(period, run=3):
    """Canes that go over and under `run` others, one farther in each row, and turn back every `period`."""

    def over(i, j):
        k = np.abs((i % (2 * period)) - period)
        return ((k + j) % (2 * run)) < run

    return over


def chair_model():
    """A bistro chair of rattan canes, whose seat and back are woven in a zigzag of black and white. It faces -z."""
    b = Bag()
    wide, deep, seat = 0.43, 0.41, 0.46
    lean = np.radians(13)

    def back(u, v):
        """The plane of the back: u from the left to the right, v from the seat up."""
        u, v = np.broadcast_arrays(np.asarray(u, float), v)
        return np.stack([u, seat + v * np.cos(lean), 0.17 + 0.045 * (u / 0.2) ** 2 * -1 + v * np.sin(lean)], -1)

    # The outer cane is one arch from one foot to the other.
    t = np.linspace(0, 1, 41)

    def arch(half, height, square=2.6):
        a = np.pi * (1 - t)
        x = half * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** (2 / square)
        y = height * np.abs(np.sin(a)) ** (2 / square)
        return x, y

    x, y = arch(0.205, 0.46)
    line = back(x, y)
    legs = [np.array([s * 0.19, 0.0, 0.25]) for s in (-1, 1)]
    outer = np.concatenate([[legs[0], legs[0] * 0.5 + line[0] * 0.5 + (0, 0, -0.008)], line, [legs[1] * 0.5 + line[-1] * 0.5 + (0, 0, -0.008), legs[1]]])
    b.tube("cane", outer, 0.0145, 12)
    x, y = arch(0.172, 0.425)
    inner = back(x, y)
    b.tube("binding", inner - (0, 0, 0.004), 0.0095, 10)
    x, y = arch(0.158, 0.41)
    b.tube("binding", back(x, y) - (0, 0, 0.004), 0.007, 8)

    def panel(u, v):
        uu, vv = u * 2 - 1, v
        h = 0.40 * vv
        half = 0.155 * np.clip(1 - np.clip((h - 0.24) / 0.17, 0, 1) ** 2.6, 0, 1) ** (1 / 2.6) + 0.002
        p = back(uu * half, h + 0.01)
        n = np.broadcast_to([0, np.sin(lean), -np.cos(lean)], p.shape)
        return p, n

    b.weave(("weft", "warp"), panel, (30, 40), zigzag(7, 2), 0.0021)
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

    b.weave(("weft", "warp"), disc, (38, 36), zigzag(9, 2), 0.0021)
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

    b.weave(("weft", "warp"), disc, (34, 34), zigzag(8, 2), 0.0021)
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


def glass_model(kind):
    """Glasses are thin panes to the engine, so one wall each does."""
    b = Bag()
    if kind == "wine":
        bowl = [(0.004, 0.085), (0.018, 0.092), (0.03, 0.108), (0.0355, 0.13), (0.034, 0.155), (0.029, 0.185)]
        b.turned("crystal", bowl, sides=32, smooth=60)
        b.turned("crystal", [(0.03, 0.0), (0.031, 0.002), (0.012, 0.005), (0.005, 0.012), (0.0036, 0.03), (0.0036, 0.075), (0.005, 0.086)], sides=24, smooth=60)
    elif kind == "bottle":
        line = [(0.0, 0.002), (0.034, 0.0), (0.037, 0.006), (0.037, 0.17), (0.034, 0.195), (0.022, 0.22), (0.0145, 0.24), (0.0135, 0.29), (0.0165, 0.292), (0.0165, 0.302), (0.0135, 0.305)]
        b.turned("crystal", line, sides=32, smooth=50)
        b.turned("water", [(0.0, 0.004), (0.0345, 0.004), (0.0345, 0.12), (0.0, 0.1202)], sides=32, smooth=50)
    elif kind == "tumbler":
        b.turned("crystal", [(0.0, 0.004), (0.03, 0.002), (0.0315, 0.006), (0.036, 0.14)], sides=32, smooth=50)
        b.turned("water", [(0.0, 0.008), (0.029, 0.008), (0.0325, 0.06), (0.0, 0.0602)], sides=32, smooth=50)
    elif kind == "beer":
        b.turned("crystal", [(0.0, 0.003), (0.03, 0.001), (0.033, 0.006), (0.037, 0.06), (0.040, 0.14)], sides=32, smooth=50)
        b.turned("beer", [(0.0, 0.012), (0.0305, 0.012), (0.0355, 0.06), (0.038, 0.1), (0.0, 0.1002)], sides=32, smooth=50)
        b.turned("foam", [(0.038, 0.1), (0.0385, 0.112), (0.0, 0.114)], sides=32, smooth=50)
    if kind == "wine":
        b.names = {}
    return b


def wine(color):
    b = glass_model("wine")
    if color:
        b.turned(color, [(0.004, 0.0865), (0.0175, 0.0935), (0.0292, 0.109), (0.0343, 0.13), (0.0, 0.1302)], sides=32, smooth=50)
    return b


def cutlery_model():
    """A folded napkin with a fork and a knife."""
    b = Bag()
    f = Frame((0, 0, 0), (1, 0, 0), (0, 0, 1))
    b.box("napkin", f, (-0.045, 0.045), (0.0, 0.005), (-0.1, 0.1), edge=0.002)
    b.box("napkin", f, (-0.043, 0.041), (0.005, 0.009), (-0.098, 0.09), edge=0.002)
    b.box("steel", f, (0.012, 0.022), (0.009, 0.0115), (-0.02, 0.1), edge=0.001)
    b.box("steel", f, (0.01, 0.027), (0.009, 0.0108), (-0.11, -0.02), edge=0.0006)
    b.box("steel", f, (-0.022, -0.014), (0.009, 0.0115), (-0.04, 0.1), edge=0.001)
    b.box("steel", f, (-0.028, -0.008), (0.011, 0.0125), (-0.07, -0.04), edge=0.0006)
    for k in range(4):
        x = -0.028 + k * 0.0056
        b.box("steel", f, (x, x + 0.003), (0.011, 0.0125), (-0.115, -0.07), edge=0.0005)
    return b


def mat_model():
    """A black paper mat with red letters."""
    b = Bag()
    b.box("papermat", Frame((0, 0, 0), (1, 0, 0), (0, 0, 1)), (-0.16, 0.16), (0.0, 0.0012), (-0.11, 0.11), skip="h", uv=lambda x, y, z: np.stack([x / 0.32 + 0.5, z / 0.22 + 0.5], 1))
    return b


def plate_model():
    b = Bag()
    b.turned("china", [(0.0, 0.006), (0.075, 0.006), (0.085, 0.009), (0.125, 0.02), (0.127, 0.0185), (0.085, 0.004), (0.06, 0.0)][::-1], sides=48, smooth=60)
    return b


# Tables: x, z and how they are turned. T1 is on the right, next to the camera.
TABLES = {"t1": (1.28, -3.90), "t2": (-0.74, -2.80), "t3": (-0.72, -4.55), "t4": (1.12, -5.20), "t5": (0.86, -8.35), "t6": (-0.84, -6.10), "t7": (1.35, -7.0)}

# Chairs: x, z and where they face, clockwise from the street.
CHAIRS = [
    (-0.26, -1.98, -28), (0.02, -2.78, -92), (1.92, -3.36, -72), (0.56, -3.98, 92), (0.60, -5.35, 78), (1.50, -5.62, -60),
    (0.02, -4.5, -88), (0.02, -5.1, -95), (-1.42, -5.7, 85), (0.0, -6.2, -90), (0.1, -7.0, -80), (0.36, -8.45, 88), (1.45, -8.2, -90),
    (0.52, -1.35, -168), (1.7, -4.55, 175), (-1.45, -6.4, 92), (1.9, -6.9, -90),
]
STOOLS = [(1.04, -3.52), (-0.98, -2.62), (0.47, -7.0), (1.16, -4.62), (0.55, -7.7)]


def furniture(add):
    for x, z in TABLES.values():
        add("table", table_model, (x, 0, z), 20)
    for x, z, turn in CHAIRS:
        add("chair", chair_model, (x, 0, z), turn)
    for i, (x, z) in enumerate(STOOLS):
        add("stool", stool_model, (x, 0, z), 17 + 31 * i)
    y = 0.7315
    things = [
        ("mat", mat_model, 1.30, -3.80, 10), ("mat", mat_model, 1.27, -4.05, 190), ("cutlery", cutlery_model, 1.08, -3.88, 60), ("cutlery", cutlery_model, 1.47, -3.80, 65),
        ("water", lambda: wine("water"), 1.23, -3.83, 0), ("empty", lambda: wine(None), 1.235, -4.0, 0), ("red", lambda: wine("redwine"), 1.35, -3.90, 0), ("empty", lambda: wine(None), 1.45, -4.05, 0),
        ("bottle", lambda: glass_model("bottle"), 1.53, -3.93, 0),
        ("bottle", lambda: glass_model("bottle"), -0.88, -2.66, 0), ("water", lambda: wine("water"), -0.86, -2.60, 0), ("empty", lambda: wine(None), -0.80, -2.78, 0), ("red", lambda: wine("redwine"), -0.72, -2.92, 0),
        ("plate", plate_model, -0.66, -2.72, 0), ("beer", lambda: glass_model("beer"), -0.86, -4.75, 0), ("plate", plate_model, -0.62, -4.47, 0),
        ("tumbler", lambda: glass_model("tumbler"), 1.19, -5.35, 0), ("mat", mat_model, 1.12, -5.12, 100), ("bottle", lambda: glass_model("bottle"), -0.90, -5.92, 0), ("empty", lambda: wine(None), -0.98, -6.05, 0), ("beer", lambda: glass_model("beer"), -0.70, -6.05, 0),
        ("empty", lambda: wine(None), 0.90, -8.2, 0), ("empty", lambda: wine(None), 0.97, -8.4, 0), ("empty", lambda: wine(None), 1.05, -8.3, 0), ("empty", lambda: wine(None), 0.8, -8.5, 0), ("bottle", lambda: glass_model("bottle"), 1.02, -8.5, 0),
    ]
    for name, make, x, z, turn in things:
        add(name, make, (x, y, z), turn)


# --- Cars, as simple bodies


def blocks(b):
    """Stand-ins for cars, until there are better ones."""
    f = Frame((0, ROAD, 0), (0, 0, -1), (1, 0, 0))
    for m, a0, a1, o, h in (("car_black", 2.6, 7.4, -3.05, 1.45), ("car_red", 7.95, 11.3, -3.1, 1.45), ("car_white", 12.6, 17.0, -3.2, 1.75)):
        b.box(m, f, (a0, a1), (0.25, h * 0.62), (o - 1.7, o), edge=0.12)
        b.box(m, f, (a0 + 0.8, a1 - 0.5), (h * 0.6, h), (o - 1.55, o - 0.15), edge=0.14)


# --- The file


class Scene:
    def __init__(self):
        self.g = people.Gltf()
        self.g.g |= {"meshes": [], "nodes": [], "materials": [], "textures": [], "images": [], "cameras": [], "extensionsUsed": ["MSFT_texture_dds"]}
        self.materials, self.models = {}, {}

    def texture(self, name):
        for i, x in enumerate(self.g.g["images"]):
            if x["uri"] == f"textures/{name}.dds":
                return {"index": i}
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
                    "TANGENT": self.g.floats(people.tangents(pos, nor, uv, tris), "VEC4"),
                    "TEXCOORD_0": self.g.floats(uv, "VEC2"),
                },
                "indices": self.g.add(tris.astype(np.uint32).ravel(), "SCALAR", 5125),
                "material": self.material(name),
            })
        self.g.g["meshes"].append({"primitives": out})
        return len(self.g.g["meshes"]) - 1

    def node(self, name, mesh, at=(0, 0, 0), turn=0.0):
        a = -np.radians(turn) / 2
        self.g.g["nodes"].append({"name": name, "mesh": mesh, "translation": [float(v) for v in at], "rotation": [0.0, float(np.sin(a)), 0.0, float(np.cos(a))]})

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
            extras = {"person": p["figure"], "clip": p["clip"], "time": p.get("time", 0.0), "pace": p.get("pace", 0.0), "seat": p.get("seat", 0.0)}
            self.g.g["nodes"].append({"name": p["name"], "translation": [p["at"][0], 0.0, p["at"][1]], "rotation": [0.0, float(np.sin(a)), 0.0, float(np.cos(a))], "extras": extras})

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
    for name, make in (("long_house", long_house), ("houses", other_houses), ("ground", ground), ("cafe", cafe_front), ("awning", awning), ("terrace", terrace), ("signs", sign_pole), ("cars", blocks)):
        s.build(name, make)
    s.build("lanterns", lambda b: [lantern(b, STREET + 2.9, z, 1) for z in (-51.0, -72, -95, -120, -145)])
    furniture(s.add)
    s.camera()
    s.people()
    s.save()


if __name__ == "__main__":
    main()
