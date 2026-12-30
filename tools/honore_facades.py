"""Parts of the fronts of houses, for tools/honore.py and tools/honore_quarter.py: walls with holes, windows, and iron balconies.

A frame has its origin at the foot of a front, runs along it and points out of it to the street."""
import zlib

import numpy as np

from honore_night import EVENING, ROOMS
from shapes import Bag, unit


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


def inner_pane(b, room, pane):
    """Adds the inner pane of a window with what is behind it: the `home` of somebody, a `shop`, or a `dark` room. `pane` is a bag
    with nothing but the pane in it. Some homes and shops have light in the evening. The place of the pane decides which, so
    a house keeps its lights. Returns whether there is light, and what a curtain in front of the pane is made of."""
    if room not in ROOMS:
        raise SystemExit(f"behind a window is no {room!r}. Say one of: {', '.join(ROOMS)}")
    ((material, ((p, n, uv, tris),)),) = pane.parts.items()
    middle = (p.min(0) + p.max(0)) / 2
    r = np.random.default_rng(zlib.crc32(np.round(middle * 4).astype(np.int64).tobytes(), EVENING))
    chance, strengths = ROOMS[room]
    if not strengths or r.random() > chance:
        b.add(material, p, n, uv, tris)
        return False, "blind"
    # The picture of the room fills the pane.
    a = p @ unit(np.cross([0, 1, 0], n[0]))
    b.add(f"{material}_{room}_{r.integers(len(strengths))}", p, n, np.stack([(a - a.min()) / np.ptp(a), (p[:, 1].max() - p[:, 1]) / np.ptp(p[:, 1])], 1), tris)
    return True, "curtain_lit" if r.random() < 0.6 else "curtain_dim"


def window(b, f, a, h, depth=0.28, rows=(0.72,), rail_height=0.0, blind=0.0, near=True, room="home"):
    """A tall window behind the wall: reveals, a frame in two wings with a pane in each, and behind them the inner pane, with
    a `room` as `inner_pane` takes it."""
    (a0, a1), (h0, h1) = a, h
    b.box("stone", f, (a0 - 0.001, a0), (h0, h1), (-depth, 0), skip="ahHoO")
    b.box("stone", f, (a1, a1 + 0.001), (h0, h1), (-depth, 0), skip="AhHoO")
    b.box("stone", f, (a0, a1), (h1, h1 + 0.001), (-depth, 0), skip="aAHoO")
    b.box("stone", f, (a0, a1), (h0 - 0.001, h0), (-depth, 0.0), skip="aAhoO")
    g = -depth + 0.03
    w = 0.045
    mid = (a0 + a1) / 2
    levels = [h0, *(h0 + (h1 - h0) * r for r in rows), h1]
    if near:
        for x0, x1 in ((a0, mid), (mid, a1)):
            for y0, y1 in zip(levels[:-1], levels[1:]):
                glazing(b, f, (x0, x1), (y0, y1), g)
    inner = g - 0.06 if near else g
    # It is larger than the opening, so that no look past its edge ends in the hollow house.
    glazing(pane := Bag(), f, (a0 - 0.18, a1 + 0.18), (h0 - 0.1, h1 + 0.18), inner, material="pane", fine=False)
    _, cloth = inner_pane(b, room, pane)
    for x0, x1 in ((a0, a0 + w), (a1 - w, a1), (mid - 0.04, mid + 0.04)):
        b.box("sash", f, (x0, x1), (h0, h1), (g, g + 0.032), skip="hHo")
    for y in (h0, h1 - 0.07, *(h0 + (h1 - h0) * r for r in rows)):
        b.box("sash", f, (a0 + w, a1 - w), (y, y + 0.07), (g, g + 0.032), skip="aAo")
    if blind > 0:
        b.box(cloth, f, (a0 + w, a1 - w), (h1 - (h1 - h0) * blind, h1), (inner + 0.012, inner + 0.015), skip="aAhHo")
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
