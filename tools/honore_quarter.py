"""The houses with their shops around the café of tools/honore.py, and the ground between them: the street, the square across
from the café, the passage beside the pharmacy and the narrow street behind the square.

Someone who walks there can look at all of it from near by. Frames run along a front to the right of who looks at it.
"""
import dataclasses

import numpy as np

import honore_textures
from honore_facades import glazing, inner_pane, rail, surround, wall, window
from honore_quarter_textures import SHOPS
from shapes import Bag, Frame, unit

STREET, CURB, ROAD = honore_textures.STREET, honore_textures.CURB, -0.13

# The far ends of the square and of the narrow street north of it.
WEST = -84.0
# The narrow street: its curbs.
LANE = (-29.7, -25.9)
# The way through the house north of the pharmacy: along the street, and how far it goes in.
PASSAGE, PASSAGE_END = (-24.05, -19.05), 4.8
# Where the pavement goes down to the road: from and to along the street.
CROSSINGS = ((9.0, 12.4), (-35.0, -32.0))
LANE_CROSSING = (-18.0, -15.4)


def front(start, end):
    """The frame of a front between two places (x, z), and its length. The street is on the left of the way."""
    way = np.array([end[0] - start[0], 0.0, end[1] - start[1]])
    long = float(np.linalg.norm(way))
    way = way / long
    return Frame((start[0], 0.0, start[1]), way, np.cross(way, (0, 1, 0))), long


@dataclasses.dataclass(frozen=True)
class Look:
    """What a house is like. `base` is where the first floor begins and `floors` are the heights of those above. `balconies`
    are the floors with a balcony along the whole front, counted from 0. The front is mirrored by others when it `throws`
    sunlight, for which its panes have to be flat."""

    wall: str
    floors: tuple
    base: float = 4.0
    bay: float = 2.7
    half: float = 0.54
    sash: str = "sash_white"
    louvre: str | None = None
    trim: bool = False
    balconies: tuple = ()
    roof: str = "slate"
    rise: float = 3.4
    depth: float = 9.0
    throws: bool = False
    # Whether a band of stone runs along the front below the first floor.
    band: bool = True
    # Without fine iron, for what nobody gets near to.
    far: bool = False

    @property
    def top(self):
        return self.base + sum(self.floors)


# --- The upper floors


def guard(b, f, a, h, o, far):
    """The iron in front of a window that goes down to the floor."""
    (a0, a1), high = a, 0.92
    for y, r in ((0.05, 0.010), (high - 0.16, 0.008), (high, 0.018)):
        b.box("iron", f, a, (h + y, h + y + 2 * r), (o - r, o + r), skip="aA")
    n = max(round((a1 - a0) / (0.22 if far else 0.115)), 2)
    for k in range(n + 1):
        x = a0 + (a1 - a0) * k / n
        b.box("iron", f, (x - 0.007, x + 0.007), (h + 0.05, h + high), (o - 0.007, o + 0.007), skip="hH")
    if not far:
        mid = (a0 + a1) / 2
        t = np.linspace(0, 2 * np.pi, 13)[:-1]
        b.tube("iron", f.at(mid + 0.2 * np.cos(t), h + 0.40 + 0.27 * np.sin(t), o + 0.012), 0.010, 4, closed=True)


def balcony(b, f, a, h, look, miter, every):
    """A ledge of stone on brackets along a whole front, with its iron."""
    a0, a1 = a
    b.profile(look.wall, f, [(h - 0.30, 0.0), (h - 0.26, 0.06), (h - 0.16, 0.10), (h - 0.12, 0.62), (h - 0.03, 0.66), (h, 0.66)], a, miter=miter)
    b.profile("lead", f, [(h, 0.67), (h + 0.02, 0.67), (h + 0.02, 0.0)], a, miter=miter)
    n = max(round((a1 - a0) / every), 1)
    for k in range(2 * n):
        x = a0 + (a1 - a0) * (k + 0.5) / (2 * n)
        b.profile(look.wall, f, [(h - 0.62, 0.0), (h - 0.60, 0.10), (h - 0.40, 0.18), (h - 0.26, 0.40), (h - 0.14, 0.46), (h - 0.14, 0.0)], (x - 0.09, x + 0.09), caps=True)
    rail(b, f, (a0 - 0.62 * miter[0], a1 + 0.62 * miter[1]), h + 0.02, 0.62, every=0.25 if look.far else 0.14, both=True)


def opening(b, f, a, h, look, rng, floor):
    """A window in the wall with what is on both sides of it."""
    one, (w0, w1), (h0, h1) = Bag(), a, h
    blind = rng.choice([0, 0, 0, 0, 0.3, 0.6]) * (not look.far)
    window(one, f, a, h, depth=0.24, rows=(0.72,), blind=blind, near=False)
    if look.throws:
        glazing(one, f, a, h, -0.17, lean=0.0, fine=False)
    b.take(one, names={"stone": look.wall, "sash": look.sash})
    b.box(look.wall, f, (w0 - 0.12, w1 + 0.12), (h0 - 0.09, h0), (0, 0.10), skip="o", edge=0.0)
    if floor not in look.balconies:
        guard(b, f, a, h0, 0.05, look.far)
    if look.trim:
        surround(one := Bag(), f, a, h, 0.16, 0.05)
        b.take(one, names={"stone": look.wall})
        if floor < 2:
            b.profile(look.wall, f, [(h1 + 0.20, 0.0), (h1 + 0.24, 0.10), (h1 + 0.30, 0.20), (h1 + 0.36, 0.22), (h1 + 0.38, 0.0)], (w0 - 0.28, w1 + 0.28), caps=True)
    if look.louvre:
        half = (w1 - w0) / 2
        shut = rng.random() < 0.10
        for x0, x1 in ((w0, w0 + half), (w1 - half, w1)) if shut else ((w0 - half - 0.02, w0 - 0.02), (w1 + 0.02, w1 + half + 0.02)):
            o = (-0.05, -0.015) if shut else (0.02, 0.055)
            b.box(look.louvre, f, (x0 + 0.004, x1 - 0.004), (h0, h1), o, skip="o", uv=lambda x, y, z: np.stack([(x - x0) / (x1 - x0), 1 - (y - h0) / (h1 - h0)], 1))


def chimneys(b, f, a, top, look, rng):
    """A wall between two roofs that stands above both, with pots on it."""
    middle = -look.depth * 0.45
    for o in (middle, middle - 2.6)[: 2 if look.depth > 7 else 1]:
        high = top + look.rise + rng.uniform(0.7, 1.3)
        b.box("washed_gray", f, (a - 0.22, a + 0.22), (top + look.rise * 0.5, high), (o - 0.8, o + 0.8), skip="h")
        b.box("washed_gray", f, (a - 0.27, a + 0.27), (high, high + 0.1), (o - 0.85, o + 0.85), skip="")
        for q in np.linspace(-0.6, 0.6, 4):
            tall = rng.uniform(0.35, 0.6)
            b.turned("chimney_pot", [(0.11, 0.0), (0.09, tall), (0.115, tall), (0.115, tall + 0.06), (0.07, tall + 0.06)], f.at(a, high + 0.1, o + q), 10)


def roof(b, f, long, look, rng, miter):
    """A steep part of slate or zinc with dormers, a flat part behind it, and walls at the ends."""
    top, rise, depth = look.top, look.rise, look.depth
    steep, knee = rise - 0.55, -1.35
    a = (0.0, long)
    b.profile(look.roof, f, [(top, 0.08), (top + steep, knee)], a, miter=miter)
    b.profile("zinc_sheet", f, [(top + steep - 0.05, knee + 0.07), (top + steep + 0.05, knee + 0.05), (top + rise, -depth / 2), (top + steep, -depth), (top, -depth)], a, miter=miter)
    # Gutter along the eaves.
    b.profile("gutter_pipe", f, [(top + 0.0, 0.40), (top - 0.03, 0.50), (top + 0.08, 0.55), (top + 0.10, 0.52), (top + 0.02, 0.47), (top + 0.02, 0.05)], a, miter=miter)
    line = np.array([(top - 0.2, 0.05), (top + 0.32, 0.12), (top + steep + 0.25, knee + 0.15), (top + rise + 0.28, -depth / 2), (top + steep + 0.25, -depth), (top - 0.2, -depth)])
    for k, x in enumerate(a):
        if miter[k] == 0:
            inside = (x, x + 0.18) if k == 0 else (x - 0.18, x)
            b.profile("washed_gray", f, line, inside, caps=True)
            chimneys(b, f, x + (0.22 if k == 0 else -0.22), top, look, rng)
    n = max(round(long / look.bay), 1)
    for k in range(n):
        mid = (k + 0.5) * long / n
        if mid < 1.6 * miter[0] or mid > long - 1.6 * miter[1] or (look.roof != "slate" and k % 2):
            continue
        h0, h1 = top + 0.35, top + min(2.05, steep - 0.2)
        b.box("zinc_sheet", f, (mid - 0.62, mid + 0.62), (h0 - 0.2, h1 + 0.12), (-1.7, -0.22), skip="ohO")
        b.box("zinc_sheet", f, (mid - 0.70, mid + 0.70), (h1 + 0.12, h1 + 0.18), (-1.8, -0.06), skip="o")
        face = Frame(f.at(0, 0, -0.22), f.along, f.out)
        wall(b, face, (mid - 0.62, mid + 0.62), (h0 - 0.2, h1 + 0.12), [(mid - 0.42, mid + 0.42, h0, h1)], material=look.sash)
        one = Bag()
        window(one, face, (mid - 0.42, mid + 0.42), (h0, h1), depth=0.12, rows=(), blind=rng.choice([0, 0, 0.5]), near=False)
        b.take(one, names={"stone": look.sash, "sash": look.sash})


def house(b, f, long, look, rng, units=(), miter=(0.0, 0.0), lift=None, solid=True, pipe=True):
    """A house from its pavement to its chimneys. `units` are its shops and doors as `ground_floor` takes them. With `lift`
    nothing of it is below that height. `miter` is 1 at an end where the front goes on around a corner of the house."""
    n = max(round(long / look.bay), 1)
    w = long / n
    low = look.base if lift is None else lift
    top = look.top
    h = look.base
    levels = []
    for tall in look.floors:
        levels.append((h, tall))
        h += tall
    for k in range(n):
        mid = (k + 0.5) * w
        holes = []
        for i, (h, tall) in enumerate(levels):
            holes.append((mid - look.half, mid + look.half, h + (0.10 if i in look.balconies else 0.30), h + tall - 0.52))
            opening(b, f, holes[-1][:2], holes[-1][2:], look, rng, i)
        wall(b, f, (k * w, (k + 1) * w), (low, top), holes, material=look.wall)
    # Bands between the floors, balconies and what the roof stands on.
    all_ = (0.0, long)
    if look.band:
        b.profile(look.wall, f, [(look.base - 0.18, 0.0), (look.base - 0.13, 0.06), (look.base - 0.02, 0.09), (look.base + 0.03, 0.12), (look.base + 0.06, 0.12), (look.base + 0.09, 0.0)], all_, miter=miter, caps=True)
    for i, (h, tall) in enumerate(levels):
        if i in look.balconies:
            balcony(b, f, all_, h + 0.08, look, miter, w)
        elif i and look.trim:
            b.profile(look.wall, f, [(h - 0.08, 0.0), (h - 0.05, 0.05), (h + 0.06, 0.07), (h + 0.08, 0.0)], all_, miter=miter, caps=True)
    b.profile(look.wall, f, [(top - 0.46, 0.0), (top - 0.42, 0.06), (top - 0.30, 0.09), (top - 0.26, 0.24), (top - 0.12, 0.34), (top - 0.02, 0.42), (top, 0.42), (top, 0.0)], all_, miter=miter, caps=True)
    roof(b, f, long, look, rng, miter)
    if solid:
        b.box(look.wall, f, all_, (low, top), (-look.depth - 0.02, -look.depth), skip="O")
        for k, x in enumerate(all_):
            if miter[k] == 0:
                b.box("washed_gray", f, (x - 0.005, x + 0.005), (low, top), (-look.depth, -0.001), skip="oOhH")
        b.box("soffit", f, all_, (low, low + 0.02), (-look.depth, 0.0), skip="aAHoO")
    if pipe:
        for x in (0.16,) if long < 20 else (0.16, long - 0.16):
            foot = low if lift is not None else 0.0
            b.tube("gutter_pipe", [f.at(x, top + 0.02, 0.42), f.at(x, top - 0.55, 0.40), f.at(x, top - 0.85, 0.16), f.at(x, top - 1.1, 0.14), f.at(x, foot + 1.6, 0.14)], 0.045, 8)
            if lift is None:
                b.tube("iron", [f.at(x, 1.6, 0.14), f.at(x, 0.12, 0.14), f.at(x, 0.02, 0.24)], 0.055, 8)
            for y in np.arange(foot + 1.6, top - 1.2, 2.4):
                b.box("iron", f, (x - 0.06, x + 0.06), (y, y + 0.05), (0.0, 0.2), skip="o")
    if units:
        ground_floor(b, f, long, units, look, rng)


# --- Shops and doors


# The windows that have been built: the frame, from and to along it, and how high their floor is, by the name of the shop.
SHOWN = {}


# How wide the front of a shop with a door is at least, in meters.
WITH_DOOR = 2.68


def shop_front(b, f, a, top, name, rng, high=None, cloth=None, shut=False, dark=False, door=1, far=False):
    """The wooden front of a shop below `top`, or lower with `high`: two pilasters, a board with the name and a cornice, and between them windows
    with a door at the left end (0), the right end (1) or nowhere (None). `shut` shops have a blind of steel in front of all that.
    The engine takes the 2048 strongest lamps of a scene and their number costs time in every frame, so `far` shops have few."""
    if door not in (0, 1, None):
        raise SystemExit(f"the door of the shop {name} is {door!r}. It can be 0 for the left end, 1 for the right end, or None")
    (a0, a1), high = a, high or top
    wood = f"wood_{name}"
    goods = f"window_{SHOPS[name][4]}" + ("_dark" if dark or shut else "")
    board = high - 0.20
    under = board - 0.52
    for x0, x1 in ((a0, a0 + 0.24), (a1 - 0.24, a1)):
        b.box(wood, f, (x0, x1), (0.0, under), (-0.12, 0.09), edge=0.008, skip="oh")
        b.box(wood, f, (x0 + 0.05, x1 - 0.05), (0.62, under - 0.14), (0.09, 0.108), edge=0.012, skip="o")
        b.box(wood, f, (x0 - 0.015, x1 + 0.015), (0.0, 0.42), (0.08, 0.125), edge=0.012, skip="oh")
        b.profile(wood, f, [(under - 0.10, 0.09), (under - 0.06, 0.13), (under, 0.15)], (x0 - 0.02, x1 + 0.02), caps=True)
    b.box(wood, f, a, (under, board), (-0.12, 0.13), skip="o")
    wide = min(a1 - a0 - 0.12, 8 * (board - under - 0.02))
    mid, half = (a0 + a1) / 2, (board - under) / 2
    q0, q1, y0, y1 = mid - wide / 2, mid + wide / 2, under + half - wide / 16, under + half + wide / 16
    b.quad(f"sign_{name}", f.at(q0, y0, 0.132), f.at(q1, y0, 0.132), f.at(q1, y1, 0.132), f.at(q0, y1, 0.132), [(0, 1), (1, 1), (1, 0), (0, 0)])
    b.profile(wood, f, [(board, 0.13), (board + 0.05, 0.18), (board + 0.09, 0.28), (board + 0.15, 0.32), (board + 0.17, 0.32), (board + 0.20, 0.0)], (a0 - 0.05, a1 + 0.05), caps=True)
    if not (dark or shut):
        for x in [(a0 + a1) / 2] if far else np.linspace(a0 + 0.5, a1 - 0.5, max(round((a1 - a0) / 1.5), 2)):
            sign_lamp(b, f, x, board)
    i0, i1 = a0 + 0.24, a1 - 0.24
    if shut:
        b.box("roller_a" if rng.random() < 0.5 else "roller_b", f, (i0, i1), (0.0, under), (-0.07, -0.06), skip="aAhHo", uv=lambda x, y, z: np.stack([(x - i0) / 3.0, 1 - y / 3.0], 1))
        return
    # The door, and the windows beside it.
    gap = 0.98
    parts, way = [(i0, i1)], None
    if door is not None:
        if a1 - a0 < WITH_DOOR:
            raise SystemExit(f"the front of the shop {name} is {a1 - a0:.2f} m wide, and with a door it needs {WITH_DOOR} m. Make it wider, or say \"door\": None")
        way = (i0, i0 + gap) if door == 0 else (i1 - gap, i1)
        parts = [(i0 + gap, i1) if door == 0 else (i0, i1 - gap)]
        if parts[0][1] - parts[0][0] > 3.4:
            m = sum(parts[0]) / 2
            parts = [(parts[0][0], m), (m, parts[0][1])]
    deep = 0.78
    for x0, x1 in parts:
        SHOWN.setdefault(name, []).append((f, x0, x1, 0.52))
        b.box(wood, f, (x0, x1), (0.0, 0.50), (-0.10, 0.02), skip="oh")
        b.box(wood, f, (x0 + 0.10, x1 - 0.10), (0.10, 0.42), (0.02, 0.035), edge=0.010, skip="o")
        b.box("threshold", f, (x0, x1), (0.50, 0.53), (-0.10, 0.045), skip="o")
        b.box("shop_floor", f, (x0, x1), (0.50, 0.52), (-deep, -0.10), skip="aAhoO")
        for x, y in ((x0, 0.05), (x1 - 0.05, 0.05)):
            b.box(wood, f, (x, x + y), (0.53, under), (-0.08, 0.0), skip="hH")
        b.box(wood, f, (x0 + 0.05, x1 - 0.05), (under - 0.62, under - 0.57), (-0.08, -0.01), skip="aA")
        if not far:
            glazing(b, f, (x0 + 0.05, x1 - 0.05), (0.53, under), -0.05, 0.0015, 0.0, material="front_glass", fine=False)
    if way:
        x0, x1 = way
        b.box("threshold", f, way, (0.0, 0.06), (-0.30, 0.06), skip="oh")
        for y0, y1 in ((0.06, 0.62), (2.18, 2.30)):
            b.box(wood, f, way, (y0, y1), (-0.16, -0.11), skip="aA")
        for x in (x0, x1 - 0.11):
            b.box(wood, f, (x, x + 0.11), (0.06, under), (-0.16, -0.09), skip="hH")
        b.box(wood, f, (x0 + 0.16, x1 - 0.16), (0.16, 0.52), (-0.11, -0.095), edge=0.01, skip="o")
        if not far:
            b.box("front_glass", f, (x0 + 0.11, x1 - 0.11), (0.62, under), (-0.14, -0.135), skip="aAhHo")
        side = x0 + 0.17 if door == 1 else x1 - 0.17
        b.tube("in_brass", [f.at(side, 0.95, -0.05), f.at(side, 1.30, -0.05)], 0.012, 6)
    # The room behind: a picture of it, and the sides of the window.
    n = 2 if i1 - i0 > 4.4 else 1
    for k in range(n):
        x0, x1 = i0 + (i1 - i0) * k / n, i0 + (i1 - i0) * (k + 1) / n
        u = (0.0, 1.0) if k == 0 else (1.0, 0.0)
        b.quad(goods, f.at(x0, 0.0, -deep), f.at(x1, 0.0, -deep), f.at(x1, under, -deep), f.at(x0, under, -deep), [(u[0], 1), (u[1], 1), (u[1], 0), (u[0], 0)])
    b.box("shop_ceiling", f, (i0, i1), (under, under + 0.01), (-deep, -0.1), skip="aAHoO")
    b.box("shop_floor", f, (i0, i1), (0.0, 0.02), (-deep, -0.1), skip="aAhoO")
    for x, side in ((i0 - 0.01, "a"), (i1, "A")):
        b.box("shop_ceiling", f, (x, x + 0.01), (0.0, under), (-deep, -0.1), skip="ohHO" + side)
    if not (dark or far):
        b.box("shop_strip", f, (i0 + 0.15, i1 - 0.15), (under - 0.012, under - 0.01), (-0.30, -0.27), skip="aAHoO")
    if cloth:
        awning(b, f, (a0 + 0.08, a1 - 0.08), under + 0.02, cloth, far)


def sign_lamp(b, f, x, h):
    """A lamp on an arm that shines on the board below it."""
    b.tube("black", [f.at(x, h + 0.12, 0.30), f.at(x, h + 0.20, 0.40), f.at(x, h + 0.17, 0.52), f.at(x, h + 0.08, 0.54)], 0.009, 6)
    way = unit(f.out * 0.75 + np.array([0.0, 1.0, 0.0]))
    side = np.cross(way, f.along)
    turn = np.stack([f.along, way, side], 1)
    at = f.at(x, h + 0.05, 0.53)
    b.turned("black", [(0.055, 0.0), (0.05, 0.03), (0.02, 0.07), (0.0, 0.075)], at, 12, turn=turn, smooth=50)
    b.turned("sign_lamp", [(0.0, 0.004), (0.045, 0.004)], at, 6, turn=turn)


def awning(b, f, a, high, cloth, far=False):
    """Cloth on two arms above the window of a shop."""
    a0, a1 = a
    n = 8 if far else 24
    x = np.linspace(a0, a1, n)[None]
    v = np.linspace(0, 1, 8)[:, None]
    low, out = high - 0.52, 1.28
    sag = -0.035 * np.sin(np.pi * v) * (1 + 0.3 * np.cos(x * 5.1))
    b.sheet(cloth, f.at(x, low + (high - low) * v + sag, out + (0.17 - out) * v))
    v = np.linspace(0, 1, 5)[:, None]
    b.sheet(cloth, f.at(x, low - 0.20 * (1 - v), out + 0.012 + (1 - v) * 0.012 * np.sin(x * 11)), hem=(f.at(x, low, out + 0.012), np.cross(f.out, f.up)))
    b.tube("steel", [f.at(a0, low, out), f.at(a1, low, out)], 0.018, 6)
    for x0, s in ((a0 + 0.25, 1), (a1 - 0.25, -1)):
        b.tube("steel", [f.at(x0, high - 0.10, 0.16), f.at(x0 + s * 0.42, high - 0.36, 0.72), f.at(x0, low - 0.01, out - 0.02)], 0.014, 6)


def panels(b, material, f, a, h, o, rows):
    """A leaf of a door with raised panels."""
    b.box(material, f, a, h, (o - 0.05, o), edge=0.004, skip="o")
    (a0, a1), (h0, h1) = a, h
    for r0, r1 in rows:
        y0, y1 = h0 + (h1 - h0) * r0, h0 + (h1 - h0) * r1
        b.box(material, f, (a0 + 0.10, a1 - 0.10), (y0, y1), (o, o + 0.016), edge=0.014, skip="o")
        b.box(material, f, (a0 + 0.17, a1 - 0.17), (y0 + 0.07, y1 - 0.07), (o + 0.016, o + 0.030), edge=0.012, skip="o")


def door(b, f, mid, half, high, look, material, lamp=True):
    """The door of a house in its surround of stone: two leaves, a pane above them, and a globe that burns at night."""
    a0, a1 = mid - half, mid + half
    d = 0.32
    for x, side in ((a0 - 0.001, "ahHoO"), (a1, "AhHoO")):
        b.box(look.wall, f, (x, x + 0.001), (0, high), (-d, 0), skip=side)
    b.box(look.wall, f, (a0, a1), (high, high + 0.001), (-d, 0), skip="aAHoO")
    for w, o0, o1 in ((0.24, 0.0, 0.05), (0.14, 0.05, 0.09)):
        b.box("threshold", f, (a0 - w, a0), (0, high + w), (o0, o1), skip="oh")
        b.box("threshold", f, (a1, a1 + w), (0, high + w), (o0, o1), skip="oh")
        b.box("threshold", f, (a0, a1), (high, high + w), (o0, o1), skip="oaA")
    b.profile("threshold", f, [(high + 0.24, 0.0), (high + 0.28, 0.12), (high + 0.36, 0.20), (high + 0.40, 0.20), (high + 0.42, 0.0)], (a0 - 0.32, a1 + 0.32), caps=True)
    b.box("threshold", f, (a0, a1), (0.0, 0.10), (-d, 0.06), skip="oh")
    lintel = high - 0.48
    o = -d + 0.06
    for x0, x1 in ((a0, mid - 0.004), (mid + 0.004, a1)):
        panels(b, material, f, (x0, x1), (0.10, lintel), o, ((0.04, 0.26), (0.30, 0.68), (0.72, 0.96)))
    b.box(material, f, (a0, a1), (lintel, lintel + 0.07), (o - 0.05, o + 0.05), edge=0.008, skip="aAo")
    pane = Bag()
    pane.box("pane", f, (a0, a1), (lintel + 0.07, high), (o - 0.03, o - 0.02), skip="aAhHo")
    inner_pane(b, "home", pane)
    for x in np.arange(a0 + 0.12, a1 - 0.05, 0.13):
        b.box("iron", f, (x, x + 0.014), (lintel + 0.07, high), (o - 0.01, o + 0.004), skip="hHo")
    for s in (-1, 1):
        b.ball("in_brass", f.at(mid + s * 0.12, 1.02, o + 0.05), 0.030, 12)
    # The plate with buttons beside the door.
    b.box("steel", f, (a1 + 0.36, a1 + 0.46), (1.25, 1.43), (0.0, 0.018), edge=0.004, skip="o")
    b.box("black", f, (a1 + 0.38, a1 + 0.44), (1.28, 1.36), (0.018, 0.021), skip="o")
    if lamp:
        b.tube("iron", [f.at(mid, high + 0.62, 0.0), f.at(mid, high + 0.66, 0.16), f.at(mid, high + 0.60, 0.24)], 0.012, 6)
        b.ball("opal_window", f.at(mid, high + 0.48, 0.24), 0.095, 6 if look.far else 10)


# What a front can have beside shops, and what each can say about itself.
UNITS = {"door": ("paint",), "gate": ("paint",), "window": (), "wall": ()}


def ground_floor(b, f, long, units, look, rng):
    """The wall at the pavement with its shops and doors. A unit is its kind, its width in meters, which is stretched so that
    all of them fill the front, and what else it says. The kind is the name of a shop, which says what `shop_front` takes, or
    one of `UNITS`."""
    for kind, _, *more in units:
        if kind not in SHOPS and kind not in UNITS:
            raise SystemExit(f"a front has a {kind!r}, which is no shop and nothing else that a front can have. There are {', '.join((*UNITS, *SHOPS))}")
        if unread := [k for x in more for k in x if kind in UNITS and k not in UNITS[kind]]:
            raise SystemExit(f"a {kind} of a front says {', '.join(unread)}, which nothing reads. It can say {', '.join(UNITS[kind]) or 'nothing'}")
    whole = sum(u[1] for u in units)
    high = look.base - 0.34
    holes, piers, x = [], [], 0.0
    for kind, wide, *more in units:
        wide *= long / whole
        a0, a1, more = x, x + wide, more[0] if more else {}
        mid, x = (a0 + a1) / 2, x + wide
        if kind in SHOPS:
            q = (a0 + 0.14, a1 - 0.14)
            holes.append((*q, 0.0, more.get("high", high)))
            shop_front(b, f, q, high, kind, rng, far=look.far, **more)
        elif kind in ("door", "gate"):
            half, tall = (0.68, 2.78) if kind == "door" else (1.32, min(3.35, high - 0.1))
            holes.append((mid - half, mid + half, 0.0, tall))
            door(b, f, mid, half, tall, look, more.get("paint", "gate_green"))
        elif kind == "window":
            q = (mid - 0.5, mid + 0.5, 1.25, 2.85)
            holes.append(q)
            one = Bag()
            window(one, f, q[:2], q[2:], depth=0.24, rows=(0.6,), blind=rng.choice([0, 0.5, 0.9]), near=False)
            b.take(one, names={"stone": look.wall, "sash": look.sash})
            for y in np.linspace(1.33, 2.77, 4):
                b.box("iron", f, q[:2], (y - 0.012, y + 0.012), (0.012, 0.022), skip="aA")
            for y in np.linspace(q[0] + 0.05, q[1] - 0.05, 8):
                b.box("iron", f, (y - 0.009, y + 0.009), (1.18, 2.92), (0.004, 0.024), skip="hH")
        if kind not in SHOPS:
            piers.append((a0, a1))
    wall(b, f, (0.0, long), (0.0, look.base), holes, material=look.wall)
    # A plinth where nothing covers the wall, with the gratings of the cellars.
    for a0, a1 in piers:
        inside = [q for q in holes if a0 <= q[0] and q[1] <= a1 and q[2] < 0.5]
        ends = [a0, *(v for q in inside for v in (q[0] - 0.25, q[1] + 0.25)), a1]
        for x0, x1 in zip(ends[::2], ends[1::2]):
            if x1 - x0 > 0.1:
                b.box("threshold", f, (x0, x1), (0.0, 0.58), (0.0, 0.035), edge=0.008, skip="oh")
                if x1 - x0 > 0.55 and rng.random() < 0.5:
                    m = x0 + 0.30 if rng.random() < 0.5 else x1 - 0.30
                    b.box("meter_box", f, (m - 0.17, m + 0.17), (0.72, 1.20), (0.0, 0.07), edge=0.008, skip="o")
                    b.box("black", f, (m + 0.10, m + 0.13), (0.94, 0.97), (0.07, 0.073), skip="o")
                if x1 - x0 > 1.0:
                    m = (x0 + x1) / 2
                    b.box("black", f, (m - 0.28, m + 0.28), (0.14, 0.38), (0.035, 0.037), skip="o")
                    for k in range(8):
                        b.box("iron", f, (m - 0.27 + 0.075 * k, m - 0.255 + 0.075 * k), (0.14, 0.38), (0.037, 0.045), skip="hHo")


def blade(b, f, a, h, size, material, out=0.12):
    """A sign that stands out from a front, with the same picture on both sides."""
    wide, tall = size
    for s in (-1, 1):
        x = a + s * 0.045
        p = [f.at(x, h, out + wide), f.at(x, h, out), f.at(x, h + tall, out), f.at(x, h + tall, out + wide)]
        uv = [(0, 1), (1, 1), (1, 0), (0, 0)]
        if s > 0:
            p, uv = [p[1], p[0], p[3], p[2]], uv
        b.quad(material, *p, uv)
    for o0, o1, h0, h1 in ((out - 0.01, out, h, h + tall), (out + wide, out + wide + 0.01, h, h + tall), (out, out + wide, h - 0.01, h), (out, out + wide, h + tall, h + tall + 0.01)):
        b.box("black", f, (a - 0.05, a + 0.05), (h0, h1), (o0, o1))
    for y in (h + tall * 0.15, h + tall * 0.85):
        b.box("iron", f, (a - 0.015, a + 0.015), (y, y + 0.03), (0.0, out))


def name_plate(b, f, a, h, material, wide=0.72):
    b.box(material, f, (a, a + wide), (h, h + wide * 0.583), (0.0, 0.014), skip="o", uv=lambda x, y, z: np.stack([(x - a) / wide, 1 - (y - h) / (wide * 0.583)], 1))


# --- All of the houses


CREAM = Look("washed_cream", (3.1, 3.0, 2.9, 2.8, 2.6), louvre="louvre_white", roof="zinc_sheet", rise=3.0)
WHITE = Look("washed_white", (3.0, 3.0, 2.8, 2.7, 2.5), louvre="louvre_gray", rise=3.2)
SAND = Look("washed_sand", (3.1, 2.9, 2.8, 2.6), louvre="louvre_white", bay=2.5, half=0.50, rise=3.2)
ROSE = Look("washed_rose", (3.2, 3.0, 2.8, 2.7), louvre="louvre_gray", bay=2.6, half=0.52, roof="zinc_sheet", rise=2.9)
GRAY = Look("washed_gray", (3.0, 2.9, 2.8, 2.6, 2.4), louvre="louvre_green", bay=2.55, half=0.50, rise=3.1)
GRAND = Look("ashlar_warm", (3.5, 3.3, 3.1, 2.9, 2.6), base=4.3, bay=2.9, half=0.60, trim=True, balconies=(1, 4), sash="sash_gray")
PALE = Look("ashlar_pale", (3.4, 3.2, 3.1, 2.9), base=4.3, bay=2.8, half=0.58, trim=True, balconies=(1, 3))
STONE = Look("ashlar_gray", (3.4, 3.2, 3.0, 2.8, 2.6), base=4.2, bay=2.75, half=0.57, trim=True, balconies=(1,), sash="sash_white")
distant = lambda look, **more: dataclasses.replace(look, far=True, **more)

green, navy, cream, rust = ({"cloth": f"awning_{k}"} for k in ("green", "navy", "cream", "rust"))
closed, dark = {"shut": True}, {"dark": True}


def rows(b, start, end, houses, rng, corners=(0.0, 0.0)):
    """Houses side by side on the way from one place (x, z) to another. Each has a share of the way, a look and units."""
    f, long = front(start, end)
    whole, x = sum(q[0] for q in houses), 0.0
    for k, (share, look, units) in enumerate(houses):
        wide = share * long / whole
        miter = (corners[0] if k == 0 else 0.0, corners[1] if k + 1 == len(houses) else 0.0)
        house(b, Frame(f.at(x, 0, 0), f.along, f.out), wide, look, rng, units, miter)
        x += wide
    return f, long


def south(b):
    """Both sides of the street south of the café, and the house where it ends."""
    rng = np.random.default_rng(21)
    f, _ = rows(b, (2.6, 14.0), (2.6, 62.0), (
        (15.4, WHITE, (("hotel", 6.4, green | {"door": 1}), ("wall", 1.7), ("fashion", 4.4), ("door", 2.0, {"paint": "gate_blue"}))),
        (17.0, GRAND, (("books", 5.4, {"door": 0}), ("gate", 3.8), ("tobacco", 4.8, rust), ("window", 2.4))),
        (15.6, SAND, (("grocer", 5.0, green), ("door", 2.2, {"paint": "gate_oak"}), ("shoes", 4.0, closed), ("clocks", 4.4, dark))),
    ), rng)
    blade(b, f, 7.3, 4.6, (0.75, 3.0), "hotel_sign")
    blade(b, f, 25.9, 3.95, (0.62, 1.24), "tobacco_sign")
    f, _ = rows(b, (STREET, 62.0), (STREET, 16.0), (
        (15.0, PALE, (("toys", 4.8), ("window", 2.2), ("door", 2.2), ("garden", 4.8, cream | {"door": 0}))),
        (15.8, CREAM, (("hair", 4.6, dark), ("gate", 3.6, {"paint": "gate_blue"}), ("cheese", 4.4, rust), ("window", 2.4))),
        (15.2, GRAND, (("glasses", 4.4), ("door", 2.2, {"paint": "gate_oak"}), ("vintage", 4.6, {"door": 0}), ("linen", 4.0, navy))),
    ), rng, corners=(0.0, 1.0))
    name_plate(b, f, 44.9, 3.0, "name_square", 0.62)
    rows(b, (2.6, 62.0), (STREET, 62.0), ((18.8, distant(STONE), (("butcher", 5.0, rust), ("door", 2.4), ("paper", 5.0), ("bar", 6.0, green))),), rng)


def square(b):
    """The houses around the square across from the café, and those of the narrow street."""
    rng = np.random.default_rng(22)
    f, _ = rows(b, (STREET, 16.0), (WEST, 16.0), (
        (17.4, GRAND, (("sweets", 4.4, navy | {"door": 0}), ("gate", 3.8), ("violins", 4.4), ("flowers", 4.6, green))),
        (15.4, ROSE, (("pancakes", 6.0, rust), ("door", 2.2, {"paint": "gate_red"}), ("old_books", 4.6, {"door": 0}), ("window", 2.4))),
        (17.0, PALE, (("tea", 4.8, green), ("shoes", 4.2), ("door", 2.4), ("comics", 4.8, closed))),
        (18.0, distant(GRAY), (("fish", 4.8, navy), ("door", 2.2), ("laundry", 4.4), ("buns", 4.8, cream))),
    ), rng, corners=(1.0, 0.0))
    name_plate(b, f, 0.30, 3.0, "name_square", 0.62)
    rows(b, (WEST, 16.0), (WEST, -32.1), (
        (15.8, distant(CREAM, floors=(3.0, 2.9, 2.7, 2.4), rise=2.8), (("hats", 4.6), ("door", 2.4), ("bar", 5.4, green), ("window", 2.4))),
        (16.8, distant(PALE, floors=(3.3, 3.1, 2.8), balconies=(1,)), (("frames", 4.6), ("gate", 3.8), ("paper", 4.6), ("cheese", 4.2, navy))),
        (15.5, distant(SAND), (("clocks", 4.6), ("door", 2.4), ("linen", 4.6, dark), ("window", 2.4))),
    ), rng)
    # The narrow street, on the side of the long house.
    f, _ = rows(b, (WEST, -32.1), (-35.85, -32.1), (
        (15.4, distant(ROSE), (("window", 2.4), ("door", 2.4), ("laundry", 4.4, closed), ("window", 2.4), ("window", 2.4))),
        (16.4, distant(STONE), (("gate", 3.8), ("tobacco", 4.4, closed), ("window", 2.4), ("comics", 4.6))),
        (16.4, SAND, (("window", 2.4), ("door", 2.2, {"paint": "gate_blue"}), ("violins", 4.6, dark), ("window", 2.2), ("frames", 4.4))),
    ), rng)
    # The end of the long house stands above them.
    b.box("washed_gray", f, (47.97, 48.15), (0.0, 17.4), (-9.0, 0.0), skip="oh")
    b.profile("washed_gray", f, [(17.4, 0.0), (21.3, -1.2), (22.2, -5.5), (22.2, -9.0), (17.4, -9.0)], (47.97, 48.15), caps=True)
    chimneys(b, f, 47.9, 18.2, Look("washed_gray", ()), rng)
    # A small block with a front on each side stands in the west of the square.
    island = Look("ashlar_pale", (3.2, 3.1, 3.0), base=3.9, bay=2.75, half=0.56, trim=True, balconies=(1,), depth=4.5)
    x0, x1, z0, z1 = -60.0, -40.0, -24.5, -15.5
    for start, end, units in (
        ((x0, z1), (x1, z1), (("butcher", 5.2, rust), ("buns", 5.0, cream), ("door", 2.6, {"paint": "gate_blue"}), ("bar", 6.2, green))),
        ((x1, z1), (x1, z0), (("tea", 5.0, green | {"door": None}), ("window", 2.6))),
        ((x1, z0), (x0, z0), (("window", 2.4), ("gate", 3.8, {"paint": "gate_oak"}), ("shoes", 4.4, closed), ("window", 2.4), ("window", 2.4))),
        ((x0, z0), (x0, z1), (("window", 2.4), ("vintage", 5.0))),
    ):
        rows(b, start, end, ((1.0, island, units),), rng, corners=(1.0, 1.0))


def above_cafe(b, cafe):
    """The house that the café is in, above its windows, and the narrow one south of it. `cafe` is the frame of the front."""
    rng = np.random.default_rng(23)
    here = Look("ashlar_warm", (3.4, 3.2, 3.0, 2.6), base=4.42, bay=2.66, half=0.58, trim=True, balconies=(1, 3), rise=3.2)
    p, q = cafe.at(12.36, 0, 0.0), cafe.at(-6.27, 0, 0.0)
    f, long = front((p[0], p[2]), (q[0], q[2]))
    house(b, f, long, here, rng, lift=4.40)
    # The nook between the café and the pharmacy ends at a wall with the door for deliveries.
    back = Frame(cafe.at(12.36, 0, -1.30), f.along, f.out)
    b.box("cladding", back, (0.0, 2.56), (0.0, 4.4), (-0.1, 0.0), skip="aAhHo")
    b.box("delivery_door", back, (0.9, 1.9), (0.0, 2.15), (0.0, 0.03), edge=0.006, skip="o")
    b.box("steel", back, (1.74, 1.80), (0.98, 1.10), (0.03, 0.06), edge=0.008, skip="o")
    b.box("cladding", cafe, (9.86, 9.9), (0.0, 4.4), (-1.32, -0.06), skip="hH")
    b.box("cladding", Frame((0, 0, -12.4), (1, 0, 0), (0, 0, 1)), (2.8, 3.4), (0.0, 4.5), (-0.7, 0.0), skip="ohHA")
    # Lamps between the windows light the front from below.
    for x in np.arange(1, 7) * long / 7:
        b.turned("black", [(0.045, -0.10), (0.05, 0.0), (0.044, 0.0)], f.at(x, 4.86, 0.17), 12)
        b.box("black", f, (x - 0.012, x + 0.012), (4.76, 4.79), (0.0, 0.17))
        b.turned("front_spot", [(0.0, -0.01), (0.044, -0.01)][::-1], f.at(x, 4.86, 0.17), 12)
    f, long = front((2.08, 6.01), (2.45, 14.0))
    narrow = dataclasses.replace(SAND, wall="washed_cream", base=4.3, floors=(3.0, 2.8, 2.7, 2.6), bay=2.66, louvre="louvre_gray")
    house(b, f, long, narrow, rng, (("bread", 5.0, cream | {"door": 1}), ("door", 2.1, {"paint": "gate_green"}), ("wall", 0.9)))


def north(b):
    """The pharmacy, the house with the passage, the higher one behind it, and the next one up the street."""
    rng = np.random.default_rng(24)
    x = -0.442
    f, long = front((x, PASSAGE[1]), (x, -12.44))
    look = Look("washed_sand", (3.0, 2.9, 2.8, 2.75), base=4.55, bay=2.2, half=0.50, rise=3.0, depth=8.0, band=False)
    house(b, f, long, look, rng, (("pharmacy", 6.6, {"door": 0, "high": 3.80}),))
    # Behind the shop the way through is open.
    b.box("washed_gray", f, (0.0, long), (0.0, 4.55), (-1.42, -1.40), skip="oahH")
    b.box("washed_gray", f, (0.0, 0.02), (0.0, 4.55), (-1.42, 0.0), skip="AohH")
    old = Look("washed_old", (2.6, 2.55, 2.55), base=4.6, bay=2.5, half=0.50, sash="sash_gray", louvre="louvre_gray", rise=3.4, depth=9.0, throws=True)
    f, long = front((x, -44.0), (x, PASSAGE[1]))
    house(b, f, long, old, rng, pipe=False)
    way = f.origin[2]
    shops = PASSAGE[0] - way
    ground_floor(b, f, shops, (("gallery", 5.0), ("door", 2.2, {"paint": "gate_red"}), ("antiques", 4.6, {"door": 0}), ("dinner", 6.2, {"door": 0})), old, rng)
    wall(b, f, (shops, long), (4.1, 4.6), [], material=old.wall)
    b.box(old.wall, f, (shops, long), (4.1, 4.102), (-0.5, 0.0), skip="aAHoO")
    passage(b, f, shops, long)
    behind = Look("stone_mild", (2.8, 2.8, 2.6), base=14.5, bay=2.8, half=0.55, sash="sash_gray", rise=3.2, depth=5.0, throws=True, far=True)
    f, long = front((3.5, -44.0), (3.5, PASSAGE[1]))
    house(b, f, long, behind, rng, lift=14.5, pipe=False)
    # The next house has the sun, and its windows throw it across the street.
    sunny = Look("stone_sun", (3.4,) * 6, base=3.6, bay=2.9, half=0.52, trim=True, balconies=(1, 4), sash="sash_white", throws=True)
    f, long = front((-0.42, -73.0), (-0.42, -44.0))
    house(b, f, long, sunny, rng, (("hair", 4.4), ("wine", 4.6), ("gate", 3.6), ("cheese", 4.4, navy), ("door", 2.2), ("hats", 4.4), ("garden", 4.8, green)))


def passage(b, f, a0, a1):
    """The way through the house to its court: a gate that stands open, walls with posters and lamps, and at the end bars to
    the court."""
    deep = PASSAGE_END - f.origin[0]
    b.box("soffit", f, (a0, a1 + 2.7), (4.1, 4.12), (-deep, -0.5), skip="aAHoO")
    for x in np.arange(a0 + 0.4, a1 + 2.6, 0.62):
        b.box("bentwood", f, (x, x + 0.14), (3.92, 4.1), (-deep, -0.5), skip="Ho")
    b.box("washed_cream", f, (a0 - 0.02, a0), (0.0, 4.1), (-deep, 0.0), skip="aohHO")
    b.box("threshold", f, (a0, a0 + 0.03), (0.0, 0.7), (-deep, 0.0), skip="aohO")
    # Behind the pharmacy the way is wider.
    b.box("washed_cream", f, (a1 + 2.65, a1 + 2.67), (0.0, 4.1), (-deep, -1.4), skip="AohHO")
    b.box("threshold", f, (a1 + 2.62, a1 + 2.65), (0.0, 0.7), (-deep, -1.4), skip="AohO")
    # Piers at the street, and both leaves of the gate folded against the walls.
    for x0, x1 in ((a0, a0 + 0.10), (a1 - 0.10, a1)):
        b.box("ashlar_gray", f, (x0, x1), (0.0, 4.1), (-0.5, 0.03), edge=0.01, skip="ohH")
    for x in (a0 + 0.13, a1 - 0.13):
        g = Frame(f.at(x, 0.0, -0.55), -f.out, f.along)
        bars(b, g, (0.0, 1.0 if x > a0 + 1 else 2.1), 3.0)
    # The bars at the end, with a gate in them that is shut.
    end = Frame(f.at(0, 0, -deep), f.along, f.out)
    bars(b, end, (a0, a1 + 2.65), 2.9)
    for x in (a0 + 1.6, a0 + 2.9, a1 + 0.2):
        b.box("iron", end, (x - 0.03, x + 0.03), (0.0, 3.05), (-0.03, 0.03), skip="h")
    for a, o in ((a0 + 2.4, -2.2), (a1 + 0.7, -3.6)):
        c = f.at(a, 3.35, o)
        b.ball("opal_window", c, 0.13, 12)
        b.turned("in_brass", [(0.06, 0.12), (0.06, 0.15), (0.0, 0.17)], c, 12)
        b.tube("in_brass", [c + (0, 0.15, 0), c + (0, 0.7, 0)], 0.007, 5)


def bars(b, f, a, high, every=0.13):
    """A fence of thin iron bars with points."""
    a0, a1 = a
    for y in (0.12, 1.1, high - 0.22):
        b.box("iron", f, a, (y, y + 0.035), (-0.016, 0.016))
    n = max(round((a1 - a0) / every), 1)
    for k in range(n + 1):
        x = a0 + (a1 - a0) * k / n
        b.box("iron", f, (x - 0.008, x + 0.008), (0.03, high), (-0.008, 0.008), skip="hH")
        b.turned("iron", [(0.016, 0.0), (0.0, 0.09)], f.at(x, high, 0.0), 4)


# --- The ground


def ramp(b, material, line, inward, cuts, reach=1.2):
    """The pavement beside a straight curb from `line[0]` to `line[1]` (x, z), `reach` wide in the direction `inward`. It goes
    down to the road at `cuts`, each from and to in meters along the line."""
    p, q = (np.array([v[0], 0.0, v[1]]) for v in line)
    long = float(np.linalg.norm(q - p))
    s = np.unique(np.concatenate([[0.0, long], *([c0 - 0.5, c0, c1, c1 + 0.5] for c0, c1 in cuts)]))
    low = lowered(s, cuts)
    way = (q - p) / long
    inward = np.array([inward[0], 0.0, inward[1]], np.float64)
    v = np.array([0.0, 0.3, 0.6, 1.0])[:, None]
    grid = p + s[None, :, None] * way + (v * reach)[..., None] * inward + ((1 - v) * low[None])[..., None] * np.array([0.0, 1.0, 0.0])
    flip = np.cross(way, inward)[1] < 0
    b.sheet(material, grid[::-1] if flip else grid)


def lowered(s, cuts):
    """How far below the pavement a curb is, for places along it."""
    down = np.zeros_like(s)
    for c0, c1 in cuts:
        down = np.minimum(down, np.interp(s, [c0 - 0.5, c0, c1, c1 + 0.5], [0.0, -0.105, -0.105, 0.0], left=0.0, right=0.0))
    return down


def curb(b, points, cuts=(), gutter=True):
    """Stones of a curb along a line of (x, z) points, with the road on the right of the way. The line is the edge of the road.
    `cuts` are as for `ramp`."""
    p = np.array(points, np.float64)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    more = np.unique(np.concatenate([s, *([c0 - 0.5, c0, c1, c1 + 0.5] for c0, c1 in cuts)]))
    p = np.stack([np.interp(more, s, p[:, k]) for k in (0, 1)], 1)
    d = np.gradient(p, more, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    # To the pavement, which is on the left.
    n = np.stack([d[:, 1], -d[:, 0]], 1)
    down = lowered(more, cuts)
    at = lambda out, h: np.stack([p[:, 0] + n[:, 0] * out, h, p[:, 1] + n[:, 1] * out], 1)
    b.sheet("curb", np.stack([at(0.0, np.full(len(p), ROAD - 0.1)), at(0.0, down - 0.012)]))
    b.sheet("curb", np.stack([at(0.0, down - 0.012), at(0.012, down)]))
    b.sheet("curb", np.stack([at(0.012, down), at(0.29, down)]))
    if gutter:
        b.sheet("gutter", np.stack([at(-0.26, np.full(len(p), ROAD + 0.002)), at(0.0, np.full(len(p), ROAD + 0.002))]))


FLAT = Frame((0, 0, 0), (1, 0, 0), (0, 0, 1))


def flat(b, material, x, z, y=0.0):
    b.box(material, FLAT, x, (y - 0.1, y), z, skip="aAhoO")


def arc(center, radius, start, stop, n=9):
    a = np.radians(np.linspace(start, stop, n))
    return [(center[0] + radius * np.cos(v), center[1] + radius * np.sin(v)) for v in a]


def ground(b):
    """The street with its pavements, the square, and the court behind the café."""
    # Earth below all of it, for what looks through the joints.
    flat(b, "black", (-120, 260), (-260, 190), -0.3)
    flat(b, "road", (WEST - 4, CURB - 0.2), (-260, 66), ROAD)
    # The side of the café. Near the camera the slabs have sharper pictures.
    k = 1.0 + 16 / 3
    for material, z0, z1, wide in (("slabs", -1.0, 6.0, 8.0), ("slabs_near", -k, -1.0, 16 / 3), ("slabs_mid", -17.0, -k, 8.0), ("slabs", -26.0, -17.0, 8.0)):
        flat(b, material, (CURB, CURB + wide), (z0, z1))
    flat(b, "slabs", (CURB + 16 / 3, CURB + 8.0), (-k, -1.0))
    edge = CURB + 1.2
    for z0, z1 in ((6.0, 66.0), (-170.0, -26.0)):
        flat(b, "slabs_far", (edge, 8.0), (z0, z1))
        cuts = [(z1 - q1, z1 - q0) for q0, q1 in CROSSINGS if z0 < q0 < z1]
        ramp(b, "slabs_far", ((CURB, z1), (CURB, z0)), (1, 0), cuts)
    curb(b, [(CURB - 0.29, 66.0), (CURB - 0.29, -170.0)][::-1], [(170.0 + q0, 170.0 + q1) for q0, q1 in CROSSINGS])
    # The other side: the square with the pavement in front of it, up to the narrow street.
    x0, x1, r = WEST - 4, STREET + 2.9, 1.6
    corner = (x1 - r, LANE[1] + r)
    curb(b, [(x1, 66.0), *arc(corner, r, 0, -90), (x0, LANE[1])], [(66.0 - q1, 66.0 - q0) for q0, q1 in CROSSINGS if q0 > corner[1]] + [lane_cut(corner, r, 66.0)])
    inner = r - 0.29
    fan(b, "slabs_far", corner, inner, 0, -90)
    in_x, in_z = x1 - 0.29, LANE[1] + 0.29
    flat(b, "slabs_far", (STREET - 1.2, in_x - 1.2), (corner[1], 66.0))
    ramp(b, "slabs_far", ((in_x, 66.0), (in_x, corner[1])), (-1, 0), [(66.0 - q1, 66.0 - q0) for q0, q1 in CROSSINGS if q0 > corner[1]])
    ramp(b, "slabs_far", ((corner[0], in_z), (x0, in_z)), (0, 1), [(corner[0] - LANE_CROSSING[1], corner[0] - LANE_CROSSING[0])], reach=inner)
    # Slabs along the houses and the narrow street, and granite between them.
    west = STREET - 1.2
    top = in_z + inner
    flat(b, "slabs_far", (x0, corner[0]), (top, corner[1]))
    flat(b, "slabs_far", (x0, west), (corner[1], -22.6))
    flat(b, "slabs_far", (x0, west), (12.6, 16.6))
    flat(b, "slabs_far", (x0, -39.0), (-22.6, -12.6))
    flat(b, "slabs_far", (-39.0, west), (0.9, 3.1))
    flat(b, "slabs_far", (-88.0, -80.0), (-12.6, 12.6))
    flat(b, "setts", (-39.0, west), (-22.6, 0.9))
    flat(b, "setts", (-39.0, west), (3.1, 12.6))
    flat(b, "setts", (-80.0, -39.0), (-12.6, 12.6))
    # North of the narrow street.
    corner = (x1 - r, LANE[0] - r)
    curb(b, [(x0, LANE[0]), *arc(corner, r, 90, 0), (x1, -170.0)], [(LANE_CROSSING[0] - x0, LANE_CROSSING[1] - x0), *north_cuts(corner, r, x0)])
    fan(b, "slabs_far", corner, inner, 90, 0)
    in_z = LANE[0] - 0.29
    flat(b, "slabs_far", (x0, corner[0]), (-33.0, in_z - inner))
    ramp(b, "slabs_far", ((x0, in_z), (corner[0], in_z)), (0, -1), [(LANE_CROSSING[0] - x0, LANE_CROSSING[1] - x0)], reach=inner)
    flat(b, "slabs_far", (STREET - 1.2, in_x - 1.2), (-170.0, corner[1]))
    ramp(b, "slabs_far", ((in_x, corner[1]), (in_x, -170.0)), (-1, 0), [(corner[1] - q1, corner[1] - q0) for q0, q1 in CROSSINGS if q1 < corner[1]])
    # The court behind the houses, which the panes across the street mirror.
    flat(b, "slabs_far", (5.0, 260.0), (-110, 190), -0.05)
    paint(b)
    iron(b)


def lane_cut(corner, r, start):
    """Where the crossing of the narrow street is along the curb of the square, which begins at `start`."""
    s = start - corner[1] + r * np.pi / 2 + corner[0]
    return (s - LANE_CROSSING[1], s - LANE_CROSSING[0])


def north_cuts(corner, r, x0):
    s = corner[0] - x0 + r * np.pi / 2 + corner[1]
    return [(s - q1, s - q0) for q0, q1 in CROSSINGS if q1 < corner[1]]


def fan(b, material, center, radius, start, stop, n=9):
    p = np.array([center, *arc(center, radius, start, stop, n)])
    p = np.stack([p[:, 0], np.zeros(len(p)), p[:, 1]], 1)
    tris = np.array([(0, i, i + 1) for i in range(1, n)])
    if np.cross(p[tris[0][1]] - p[0], p[tris[0][2]] - p[0])[1] < 0:
        tris = tris[:, ::-1]
    b.add(material, p, np.tile((0.0, 1.0, 0.0), (len(p), 1)), np.zeros((len(p), 2)), tris)


def paint(b):
    """White paint on the road: crossings, where cars can park, and arrows."""
    y = ROAD + 0.003
    stripe = lambda x, z: flat(b, "road_paint", x, z, y)
    for z0, z1 in CROSSINGS:
        for x in np.arange(-13.0, -3.5, 1.0):
            stripe((x, x + 0.5), (z0 + 0.2, z1 - 0.2))
    for z in np.arange(LANE[0] + 0.35, LANE[1] - 0.4, 1.0):
        stripe(LANE_CROSSING, (z, z + 0.5))
    for z0, z1 in ((-21.8, 6.4), (15.0, 58.0)):
        for z in np.arange(z0, z1, 1.0):
            stripe((-5.24, -5.14), (z, z + 0.5))
        for z in np.arange(z0, z1 + 0.1, 5.65):
            stripe((-5.14, -3.45), (z, z + 0.1))
    for z in np.arange(15.0, 58.0, 1.0):
        stripe((-11.36, -11.26), (z, z + 0.5))
    # Cars stop here for the crossing, and go south.
    stripe((-13.0, -5.4), (7.2, 7.5))
    for z in (0.5, 24.0, 44.0):
        x = -8.6
        stripe((x - 0.08, x + 0.08), (z, z + 1.7))
        p = np.array([(x - 0.32, y, z + 1.7), (x, y, z + 2.7), (x + 0.32, y, z + 1.7)])
        b.add("road_paint", p, np.tile((0.0, 1.0, 0.0), (3, 1)), np.zeros((3, 2)), [(0, 1, 2)])


# Lids of iron: x, z, how high the ground is and how wide.
COVERS = ((-8.7, -3.4, ROAD, 0.32), (-9.6, 13.6, ROAD, 0.32), (-7.4, 31.0, ROAD, 0.32), (-10.2, -21.0, ROAD, 0.32), (-1.2, 8.2, 0.0, 0.24), (-15.7, 1.4, 0.0, 0.24), (-20.6, -14.0, 0.0, 0.32), (-34.0, 2.0, 0.0, 0.32), (-1.4, 27.0, 0.0, 0.24), (-15.4, 34.0, 0.0, 0.24), (-31.0, -27.8, ROAD, 0.32))
# Where water runs from the gutter into the ground: x and z at the edge of the road, and which way the pavement is.
DRAINS = ((CURB - 0.29, 6.9, 1), (CURB - 0.29, 38.0, 1), (CURB - 0.29, -26.5, 1), (STREET + 2.9, -6.0, -1), (STREET + 2.9, 21.0, -1), (STREET + 2.9, -40.0, -1))


def iron(b):
    """Lids in the ground, and the openings below the curb."""
    for x, z, y, r in COVERS:
        a = np.linspace(0, 2 * np.pi, 25)[:-1]
        p = np.stack([x + r * np.cos(a), np.full(24, y + 0.004), z - r * np.sin(a)], 1)
        b.add("manhole", p, np.tile((0.0, 1.0, 0.0), (24, 1)), np.stack([0.5 + 0.5 * np.cos(a), 0.5 - 0.5 * np.sin(a)], 1), [(0, i, i + 1) for i in range(1, 23)])
    for x, z, s in DRAINS:
        f = Frame((x, 0, z), (0, 0, 1), (-s, 0, 0))
        b.box("black", f, (-0.45, 0.45), (ROAD, -0.025), (0.0, 0.004), skip="o")
        for k in range(8):
            b.box("iron", f, (-0.40 + 0.11 * k, -0.375 + 0.11 * k), (ROAD, -0.025), (0.004, 0.012), skip="o")
        b.box("iron", f, (-0.42, 0.42), (ROAD - 0.02, ROAD + 0.008), (0.04, 0.38), skip="h")
        for k in range(7):
            b.box("black", f, (-0.37 + 0.11 * k, -0.31 + 0.11 * k), (ROAD, ROAD + 0.0085), (0.07, 0.35), skip="ahAoO")
