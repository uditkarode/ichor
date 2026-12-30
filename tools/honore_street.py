"""What stands in the streets and on the square around the café of tools/honore.py: trees, benches, bollards, bins, lamps,
a kiosk, a column with posters, a fountain, signs, bikes and cars.

Each model is a function that gives a `Bag` with its origin on the ground. `furnish` puts all of them into the scene.
"""
import numpy as np

import honore_night
import honore_textures
from honore_quarter import ROAD, SHOWN
from shapes import Bag, Frame, tilt, turn_y, unit

STREET, CURB = honore_textures.STREET, honore_textures.CURB
HERE = Frame((0, 0, 0), (1, 0, 0), (0, 0, 1))


def picture_box(b, material, f, a, h, o, uv_a=None):
    """The front of a flat box with a whole picture on it."""
    (a0, a1), (h0, h1) = uv_a or a, h
    b.box(material, f, a, h, o, skip="aAhHo", uv=lambda x, y, z: np.stack([(x - a0) / (a1 - a0), 1 - (y - h0) / (h1 - h0)], 1))


# --- Trees


# Where the corners of a leaf are on its picture: the stem, a side, the tip and the other side.
LEAF = ((0.5, 0.0), (1.0, 0.47), (0.5, 1.0), (0.0, 0.47))


def plane_tree(seed, high=8.4, wide=3.0, leaves=8000):
    """A plane tree as they stand on squares: a tall trunk, limbs that rise, and the leaves of late October."""
    rng = np.random.default_rng(seed)
    b, tips = Bag(), []

    def limb(p, way, long, r, depth):
        n = 5 if depth < 2 else 4
        points, radii, q, d = [p], [r], np.array(p), np.array(way)
        for k in range(n):
            d = unit(d + rng.normal(size=3) * (0.10 if depth == 0 else 0.20) + (0, 0.10 if depth else 0.02, 0))
            q = q + d * long / n
            points.append(q)
            radii.append(r * (1 - 0.42 * (k + 1) / n))
        b.tube("bark_of_plane", points, np.array(radii), 9 if depth == 0 else 6 if depth == 1 else 4, caps=False)
        if depth >= 2:
            tips.extend(points[1:])
        if depth == 4 or long < 0.35:
            return
        count = (5, 4, 3, 3)[depth]
        first = rng.uniform(0, 2 * np.pi)
        for k in range(count):
            at = 1.0 if depth == 0 or k == 0 else rng.uniform(0.45, 1.0)
            i = min(int(at * n), n)
            a = first + 2 * np.pi * k / count + rng.normal() * 0.3
            lean = rng.uniform(0.45, 0.85) if depth == 0 else rng.uniform(0.5, 0.95)
            side = unit(np.cross(d, [np.cos(a), 0.2, np.sin(a)]))
            limb(points[i], unit(d * np.cos(lean) + side * np.sin(lean)), long * rng.uniform(0.62, 0.80) * (0.62 if depth == 0 else 1.0), radii[i] * rng.uniform(0.55, 0.72), depth + 1)

    trunk = 0.36 * high
    b.turned("bark_of_plane", [(0.34, 0.0), (0.24, 0.10), (0.19, 0.4), (0.175, 0.9)], sides=14, smooth=60)
    limb(np.array([0.0, 0.85, 0.0]), np.array([0.0, 1.0, 0.0]), trunk, 0.175, 0)
    tips = np.array(tips)
    # Keeps the crown in its shape.
    middle, reach = np.array([0, high - 0.42 * high * 0.72, 0]), np.array([wide, 0.42 * high * 0.78, wide])
    tips = tips[(((tips - middle) / reach) ** 2).sum(1) < 1.25]
    at = tips[rng.integers(len(tips), size=leaves)] + rng.normal(size=(leaves, 3)) * (0.17, 0.15, 0.17)
    # A leaf is a rhombus that is folded along its middle. Most hang down.
    down = unit(rng.normal(size=(leaves, 3)) * (0.8, 0.5, 0.8) - (0, 0.75, 0))
    side = unit(np.cross(down, rng.normal(size=(leaves, 3))))
    face = np.cross(side, down)
    size = rng.uniform(0.045, 0.085, (leaves, 1))
    fold = rng.uniform(0.15, 0.5, (leaves, 1))
    p = np.stack([at, at + (0.9 * down + 0.75 * side + fold * face) * size, at + 1.9 * down * size, at + (0.9 * down - 0.75 * side + fold * face) * size], 1)
    kinds = rng.choice(3, leaves, p=[0.46, 0.36, 0.18])
    for k, name in enumerate(("leaf_gold", "leaf_green", "leaf_brown")):
        some = p[kinds == k]
        n = len(some)
        first = unit(np.cross(some[:, 1] - some[:, 0], some[:, 2] - some[:, 0]))
        second = unit(np.cross(some[:, 2] - some[:, 0], some[:, 3] - some[:, 0]))
        nor = np.stack([unit(first + second), first, unit(first + second), second], 1)
        tris = (np.arange(n)[:, None, None] * 4 + np.array([(0, 1, 2), (0, 2, 3)])).reshape(-1, 3)
        b.add(name, some.reshape(-1, 3), nor.reshape(-1, 3), np.tile(LEAF, (n, 1)), tris, np.repeat(some[:, 0], 4, 0))
    return b


def tree_grate():
    """The iron on the ground around a tree, with a hole for the trunk."""
    b, half = Bag(), 0.75
    a = np.linspace(0, 2 * np.pi, 25)
    ring = np.stack([0.36 * np.cos(a), 0.36 * np.sin(a)], 1)
    edge = np.stack([np.cos(a), np.sin(a)], 1)
    edge *= half / np.abs(edge).max(1, keepdims=True)
    p = np.stack([np.concatenate([ring, edge])[:, 0], np.full(50, 0.006), np.concatenate([ring, edge])[:, 1]], 1)
    tris = [t for i in range(24) for t in ((i, i + 1, 25 + i), (i + 1, 26 + i, 25 + i))]
    b.add("grate", p, np.tile((0.0, 1.0, 0.0), (50, 1)), np.stack([0.5 + p[:, 0] / 1.5, 0.5 + p[:, 2] / 1.5], 1), tris)
    b.turned("soil", [(0.37, 0.002), (0.0, 0.004)], sides=20)
    for f in (HERE, Frame((0, 0, 0), (0, 0, 1), (-1, 0, 0))):
        for o in (-half, half - 0.03):
            b.box("iron", f, (-half, half), (-0.02, 0.012), (o, o + 0.03), skip="h")
    return b


def shrub(b, center, radius, rng, material="leaf_box", count=900, flowers=None):
    """A clipped bush: small leaves close below its surface."""
    way = unit(rng.normal(size=(count, 3)))
    at = np.asarray(center) + way * np.asarray(radius) * rng.uniform(0.80, 1.03, (count, 1))
    d, u = unit(rng.normal(size=(count, 3))), unit(way + 0.7 * rng.normal(size=(count, 3)))
    s = np.cross(d, u)
    # The end of a leaf that is closer to the middle of the bush holds it.
    stem = np.where((d * way).sum(1, keepdims=True) > 0, -d, d)
    for name, part, big in ((material, slice(None), 0.026), (flowers, slice(0, count // 7), 0.024)):
        if name is None:
            continue
        lift = way[part] * (0.0 if name == material else 0.03)
        p = np.stack([at[part] + lift + (x * d[part] + y * s[part]) * big for x, y in ((-1, -0.6), (1, -0.6), (1, 0.6), (-1, 0.6))], 1)
        n = len(p)
        tris = (np.arange(n)[:, None, None] * 4 + np.array([(0, 1, 2), (0, 2, 3)])).reshape(-1, 3)
        b.add(name, p.reshape(-1, 3), np.repeat(unit(np.cross(p[:, 1] - p[:, 0], p[:, 3] - p[:, 0])), 4, 0), np.tile(LEAF, (n, 1)), tris, np.repeat(at[part] + lift + stem[part] * big, 4, 0))


def planter(seed, flowers):
    """A square tub of stone with a round bush."""
    b, rng = Bag(), np.random.default_rng(seed)
    b.box("planter", HERE, (-0.30, 0.30), (0.05, 0.55), (-0.30, 0.30), edge=0.015)
    b.box("planter", HERE, (-0.33, 0.33), (0.50, 0.58), (-0.33, 0.33), edge=0.012)
    b.box("soil", HERE, (-0.27, 0.27), (0.54, 0.585), (-0.27, 0.27), skip="aAhoO")
    for x in (-0.24, 0.24):
        for z in (-0.24, 0.24):
            b.box("planter", HERE, (x - 0.05, x + 0.05), (0.0, 0.05), (z - 0.05, z + 0.05), skip="hH")
    b.turned("bark_of_plane", [(0.025, 0.55), (0.02, 0.9)], sides=6)
    shrub(b, (0, 0.98, 0), (0.33, 0.36, 0.33), rng, count=1500, flowers=flowers)
    return b


# --- Small iron things


def bollard():
    """A post that keeps cars off the pavement."""
    b = Bag()
    b.turned("city_brown", [(0.075, 0.0), (0.075, 0.05), (0.052, 0.09), (0.042, 0.14), (0.036, 0.86), (0.050, 0.90), (0.050, 0.93), (0.030, 0.96)], sides=14, smooth=40)
    b.turned("bollard_ring", [(0.0415, 0.74), (0.0405, 0.80)], sides=14)
    b.ball("city_brown", (0, 1.005, 0), 0.052, 14)
    return b


def bench():
    """The old double bench of Paris: green slats on iron legs, to sit on from both sides."""
    b = Bag()
    for x in (-0.88, 0.88):
        for s in (-1, 1):
            b.tube("city_green", [(x, 0.0, s * 0.36), (x, 0.10, s * 0.33), (x, 0.30, s * 0.20), (x, 0.40, s * 0.10)], 0.022, 6)
            b.tube("city_green", [(x, 0.36, s * 0.06), (x, 0.395, s * 0.30), (x, 0.42, s * 0.50)], 0.018, 6)
        b.tube("city_green", [(x, 0.36, 0.0), (x, 0.98, 0.0)], 0.024, 6)
        b.ball("city_green", (x, 1.0, 0), 0.035, 10)
    for s in (-1, 1):
        for k in range(5):
            z = s * (0.13 + 0.085 * k)
            b.box("bench_wood", HERE, (-1.0, 1.0), (0.405 + 0.006 * k, 0.430 + 0.006 * k), (z - 0.036, z + 0.036), edge=0.006)
        b.box("bench_wood", HERE, (-1.0, 1.0), (0.66, 0.74), (s * 0.026, s * 0.048), edge=0.006)
    b.box("bench_wood", HERE, (-1.0, 1.0), (0.84, 0.96), (-0.022, 0.022), edge=0.008)
    return b


def bin_():
    """A ring on a post, with a sack in it that light comes through."""
    b = Bag()
    b.turned("city_brown", [(0.14, 0.0), (0.14, 0.02), (0.03, 0.05), (0.025, 0.95), (0.0, 0.96)], (0, 0, -0.24), 12, smooth=40)
    a = np.linspace(0, 2 * np.pi, 25)[:-1]
    b.tube("city_brown", np.stack([0.21 * np.cos(a), np.full(24, 0.90), 0.21 * np.sin(a)], 1), 0.013, 6, closed=True)
    b.tube("city_brown", np.stack([0.17 * np.cos(a), np.full(24, 0.14), 0.17 * np.sin(a)], 1), 0.010, 6, closed=True)
    for k in range(4):
        q = np.pi / 4 + k * np.pi / 2
        b.tube("city_brown", [(0.21 * np.cos(q), 0.90, 0.21 * np.sin(q)), (0.17 * np.cos(q), 0.14, 0.17 * np.sin(q))], 0.007, 5)
    t = np.linspace(0, 2 * np.pi, 49)[None]
    v = np.linspace(0, 1, 9)[:, None]
    r = 0.12 + 0.075 * v**0.4 + 0.010 * np.sin(9 * t + 3 * v) * (1 - v) + 0.006 * np.sin(17 * t)
    b.sheet("bin_sack", np.stack(np.broadcast_arrays(r * np.cos(t), 0.20 + 0.71 * v, -r * np.sin(t)), 2))
    b.turned("bin_sack", [(0.0, 0.20), (0.12, 0.21)][::-1], sides=24)
    b.ball("napkin", (0.03, 0.42, 0.02), 0.09, 10, stretch=(1, 0.7, 1))
    b.ball("city_green", (-0.05, 0.36, 0.05), 0.08, 10, stretch=(1, 0.6, 1))
    return b


def bike_stand():
    b = Bag()
    b.tube("steel", [(-0.38, -0.02, 0), (-0.38, 0.62, 0), (-0.35, 0.72, 0), (-0.26, 0.78, 0), (0.26, 0.78, 0), (0.35, 0.72, 0), (0.38, 0.62, 0), (0.38, -0.02, 0)], 0.024, 10)
    return b


def cabinet():
    """A box for cables, with what people stuck to it."""
    b = Bag()
    b.box("city_brown", HERE, (-0.42, 0.42), (0.0, 1.22), (-0.17, 0.17), edge=0.012, skip="h")
    b.box("city_brown", HERE, (-0.45, 0.45), (1.22, 1.27), (-0.20, 0.20), edge=0.012)
    b.box("black", HERE, (-0.003, 0.003), (0.12, 1.18), (0.17, 0.172), skip="o")
    b.box("steel", HERE, (0.04, 0.07), (0.62, 0.74), (0.17, 0.185), edge=0.004)
    b.box("pole", HERE, (-0.34, -0.12), (0.55, 0.95), (0.17, 0.173), skip="o")
    return b


# --- What is higher than people


def poster_column():
    """The round column with posters of plays, with its roof like that of a small temple."""
    b, r = Bag(), 0.62
    b.turned("city_green", [(0.80, 0.0), (0.80, 0.16), (0.74, 0.20), (0.72, 0.52), (0.76, 0.56), (0.76, 0.62), (0.66, 0.66)], sides=36, smooth=30)
    for k in range(3):
        t = np.linspace(k, k + 0.965, 17)[None] / 3 * 2 * np.pi + 0.3
        v = np.linspace(0, 1, 2)[:, None]
        g = np.stack(np.broadcast_arrays(r * np.cos(t), 0.68 + 2.12 * v, -r * np.sin(t)), 2)
        n = np.stack(np.broadcast_arrays(np.cos(t), 0 * v, -np.sin(t)), 2)
        b.sheet(f"show_{k}", g, np.stack(np.broadcast_arrays(np.linspace(0, 1, 17)[None], 1 - v), 2), n)
        a = (k + 0.9825) / 3 * 2 * np.pi + 0.3
        b.tube("city_green", [(r * np.cos(a), 0.66, -r * np.sin(a)), (r * np.cos(a), 2.84, -r * np.sin(a))], 0.022, 6)
    b.turned("city_green", [(0.62, 2.78), (0.72, 2.82), (0.70, 2.90), (0.78, 2.96), (0.80, 3.06), (0.94, 3.14), (0.98, 3.24), (0.90, 3.28)], sides=36, smooth=30)
    for k in range(12):
        a = 2 * np.pi * k / 12
        b.turned("city_green", [(0.05, 0.0), (0.035, 0.05), (0.05, 0.12), (0.0, 0.20)], (0.92 * np.cos(a), 3.26, 0.92 * np.sin(a)), 8)
    b.turned("city_green", [(0.88, 3.27), (0.84, 3.42), (0.70, 3.62), (0.48, 3.78), (0.24, 3.88), (0.12, 3.92), (0.14, 3.98), (0.06, 4.04), (0.03, 4.30), (0.0, 4.42)], sides=24, smooth=50)
    return b


def kiosk():
    """The green stand of a newspaper seller, with a roof like a tent of zinc. Its front looks to +z."""
    b = Bag()
    w, d, h = 1.75, 0.95, 2.45
    b.box("city_green", HERE, (-w, w), (0.0, 0.30), (-d, d), edge=0.02, skip="h")
    for x in (-w + 0.06, -0.58, 0.58, w - 0.06):
        for z in (-d + 0.06, d - 0.06):
            b.box("city_green", HERE, (x - 0.05, x + 0.05), (0.28, h), (z - 0.05, z + 0.05), edge=0.01, skip="hH")
    b.box("city_green", HERE, (-w + 0.05, w - 0.05), (0.28, h), (-d + 0.03, -d + 0.07), skip="hH")
    back = Frame((0, 0, 0), (-1, 0, 0), (0, 0, -1))
    for k in range(3):
        picture_box(b, f"show_{k}" if k != 1 else "advert", back, (-1.68 + 1.16 * k, -0.64 + 1.16 * k), (0.50, 2.22), (d - 0.03, d - 0.02))
    for s in (-1, 1):
        side = Frame((0, 0, 0), (0, 0, -s), (s, 0, 0))
        b.box("city_green", side, (-d + 0.05, d - 0.05), (0.28, h), (w - 0.10, w - 0.06), skip="hH")
        picture_box(b, "magazines", side, (-d + 0.14, d - 0.14), (0.60, 2.15), (w - 0.06, w - 0.05), (-0.95, 0.95))
    # The front: racks left and right of the counter, and the light inside.
    for x0, x1 in ((-w + 0.12, -0.64), (0.64, w - 0.12)):
        picture_box(b, "magazines", HERE, (x0, x1), (0.42, 2.20), (d - 0.05, d - 0.04), (-1.63, 0.75) if x0 < 0 else (-0.75, 1.63))
    b.box("city_green", HERE, (-0.54, 0.54), (0.28, 0.98), (d - 0.09, d - 0.03), edge=0.01, skip="o")
    picture_box(b, "magazines", HERE, (-0.50, 0.50), (0.34, 0.92), (d - 0.03, d - 0.02), (-0.5, 1.0))
    b.box("bench_wood", HERE, (-0.56, 0.56), (0.98, 1.03), (d - 0.40, d + 0.22), edge=0.008)
    for k, (x, wide) in enumerate(((-0.42, 0.2), (-0.18, 0.24), (0.12, 0.2), (0.36, 0.17))):
        picture_box(b, "magazines", Frame((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, -1)), (x, x + wide), (-d - 0.17, -d + 0.12), (1.03, 1.05 + 0.012 * k), (x - 0.9, x + 1.1))
    b.box("shop_ceiling", HERE, (-w + 0.1, w - 0.1), (0.30, h), (-d + 0.07, -d + 0.08), skip="aAhHo")
    picture_box(b, "magazines", HERE, (-0.54, 0.54), (1.15, 2.2), (-d + 0.08, -d + 0.10), (-1.0, 1.0))
    b.box("shop_strip", HERE, (-0.5, 0.5), (h - 0.06, h - 0.05), (0.2, 0.3), skip="aAHoO")
    # The roof: a board around it, a canopy over the counter, and four slopes up to a knob.
    b.box("city_green", HERE, (-w - 0.22, w + 0.22), (h, h + 0.26), (-d - 0.22, d + 0.40), edge=0.02)
    b.box("sign_tobacco", HERE, (-1.0, 1.0), (h + 0.02, h + 0.24), (d + 0.40, d + 0.405), skip="aAhHo", uv=lambda x, y, z: np.stack([0.5 + x / 1.8, 1 - (y - h + 0.02) / 0.26], 1))
    low, m0, m1 = h + 0.26, d + 0.36, d + 0.18
    ring = lambda q, y: [np.array([x * ((w + 0.18) * q + 0.12 * (1 - q)), y, (z * (m0 + m1) / 2 * q + (m0 - m1) / 2 * q)]) for x, z in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    steps = [ring(q, y) for q, y in ((1.0, low), (0.80, low + 0.22), (0.52, low + 0.50), (0.20, low + 0.78), (0.0, low + 0.86))]
    for lower, upper in zip(steps[:-1], steps[1:]):
        for k in range(4):
            i = (k + 1) % 4
            b.quad("zinc_sheet", lower[k], lower[i], upper[i], upper[k])
    b.turned("city_green", [(0.10, 0.0), (0.06, 0.08), (0.10, 0.18), (0.03, 0.34), (0.0, 0.5)], (0, low + 0.80, 0), 12)
    return b


def fountain():
    """A small green fountain: four women in long dresses carry a dome above a thread of water."""
    b = Bag()
    b.turned("city_green", [(0.62, 0.0), (0.62, 0.12), (0.52, 0.16), (0.50, 0.20)], sides=8, smooth=20)
    b.turned("city_green", [(0.46, 0.18), (0.40, 0.26), (0.38, 0.72), (0.44, 0.78), (0.47, 0.86), (0.42, 0.90), (0.40, 0.92), (0.16, 0.88), (0.0, 0.86)], sides=8, smooth=20)
    dress = [(0.080, 0.0), (0.085, 0.04), (0.070, 0.30), (0.075, 0.52), (0.082, 0.60), (0.058, 0.74), (0.074, 0.88), (0.070, 0.95), (0.030, 1.00), (0.027, 1.03)]
    for k in range(4):
        a = np.pi / 4 + k * np.pi / 2
        c = np.array([0.30 * np.cos(a), 0.92, 0.30 * np.sin(a)])
        b.turned("city_green", dress, c, 12, smooth=60)
        b.ball("city_green", c + (0, 1.09, 0), 0.058, 12, stretch=(0.9, 1.15, 1))
        out = np.array([np.cos(a), 0, np.sin(a)])
        side = np.array([-out[2], 0, out[0]])
        for s in (-1, 1):
            b.tube("city_green", [c + side * s * 0.07 + (0, 0.93, 0), c + side * s * 0.12 + out * 0.03 + (0, 1.04, 0), c + side * s * 0.09 + (0, 1.17, 0)], 0.019, 6)
    b.turned("city_green", [(0.40, 2.08), (0.46, 2.12), (0.47, 2.20), (0.42, 2.26), (0.36, 2.36), (0.27, 2.50), (0.15, 2.60), (0.08, 2.64), (0.10, 2.70), (0.05, 2.76), (0.04, 2.86), (0.0, 2.95)], sides=24, smooth=45)
    b.turned("city_green", [(0.40, 2.08), (0.0, 2.10)][::-1], sides=24)
    b.tube("spout", [(0, 2.10, 0), (0, 0.88, 0)], 0.006, 6)
    return b


def advert_case():
    """A tall case with a lit poster on both sides."""
    b = Bag()
    b.box("city_brown", HERE, (-0.16, 0.16), (0.0, 0.62), (-0.08, 0.08), edge=0.02, skip="h")
    b.box("city_brown", HERE, (-0.68, 0.68), (0.60, 2.72), (-0.10, 0.10), edge=0.035)
    for s, name in ((1, "advert"), (-1, "show_2")):
        f = Frame((0, 0, 0), (s, 0, 0), (0, 0, s))
        picture_box(b, name, f, (-0.58, 0.58), (0.70, 2.62), (0.100, 0.104))
    return b


def signal(go):
    """A traffic light: three lamps for cars above a small one for people on foot."""
    one = Bag()
    one.tube("city_green", [(0, 0, 0), (0, 3.15, 0)], 0.05, 12)
    one.turned("city_green", [(0.09, 0.0), (0.09, 0.30), (0.055, 0.40)], sides=12)
    one.box("black", HERE, (-0.13, 0.13), (2.28, 3.12), (0.05, 0.22), edge=0.03)
    for k, name in enumerate(("signal_go" if go else "signal_off", "signal_off", "signal_off" if go else "signal_red")):
        c = (0, 2.44 + 0.26 * k, 0.222)
        one.turned(name, [(0.0, 0.0), (0.095, 0.0), (0.10, -0.01)], c, 20, turn=tilt((1, 0, 0), 90) @ np.diag([1, 1, 1]))
        t = np.linspace(0.05 * np.pi, 0.95 * np.pi, 13)[None]
        v = np.linspace(0, 1, 2)[:, None]
        one.sheet("black", np.stack(np.broadcast_arrays(0.105 * np.cos(t), c[1] + 0.105 * np.sin(t), 0.215 + 0.14 * v), 2))
    side = Frame((0, 0, 0), (0, 0, 1), (-1, 0, 0))
    one.box("black", side, (-0.10, 0.10), (1.98, 2.24), (0.05, 0.14), edge=0.02)
    one.turned("signal_red" if go else "signal_go", [(0.0, 0.0), (0.05, 0.0)], (-0.142, 2.11, 0.0), 14, turn=tilt((0, 0, 1), 90))
    return one


def road_sign(name, round_=True):
    """A sign on a gray post, which looks to +z."""
    b = Bag()
    b.tube("signback", [(0, 0, 0), (0, 2.75, 0)], 0.03, 10)
    r, y = 0.22, 2.48
    if round_:
        a = np.linspace(0, 2 * np.pi, 33)[:-1]
        for z, s in ((0.034, 1), (0.030, -1)):
            p = np.stack([s * r * np.cos(a), y + r * np.sin(a), np.full(32, z)], 1)
            b.add(name if s > 0 else "signback", p, np.tile((0.0, 0.0, float(s)), (32, 1)), np.stack([0.5 + 0.5 * np.cos(a), 0.5 - 0.5 * np.sin(a)], 1), [(0, i, i + 1) for i in range(1, 31)])
    else:
        b.box("signback", HERE, (-r, r), (y - r, y + r), (0.03, 0.034), skip="O")
        picture_box(b, name, HERE, (-r, r), (y - r, y + r), (0.034, 0.036))
    return b


# --- Where everything is

TREES = [(x, z) for z in (-9.6, 5.8) for x in (-26.0, -32.5, -39.0)] + [(x, z) for z in (-7.4, 5.8) for x in (-46.0, -53.0, -60.0, -67.0)]
BENCHES = [(-29.3, -8.9, 0), (-29.3, 5.1, 0), (-42.5, 5.1, 0), (-49.5, -6.7, 0), (-49.5, 5.1, 0), (-36.0, -1.9, 90)]
COLUMN, KIOSK, FOUNTAIN = (-20.4, 9.6), (-21.6, -6.4), (-30.0, -1.9)
# More of the old lanterns: x and z.
LANTERNS = [(-22.0, -14.8), (-36.0, -13.2), (-36.0, 9.4), (-22.5, 2.9), (-49.0, 9.4), (-63.0, -0.6), (-74.0, 9.4), (CURB + 0.35, 31.0), (STREET + 2.2, 37.0), (CURB + 0.35, 48.0), (STREET + 2.2, 54.0), (-46.0, -30.6), (CURB + 0.35, -30.0)]
BINS = [(-24.6, 4.4), (-33.8, -8.0), (-14.0, 0.9), (CURB + 0.33, 5.4), (-46.8, 3.4), (CURB + 0.33, 24.4), (-14.0, 28.0)]


def small_candle():
    """A candle in a glass, of few triangles and few parts that shine: each of those costs time in every frame."""
    b = Bag()
    b.turned("candle_glass", [(0.027, 0.0), (0.035, 0.030), (0.034, 0.050), (0.0325, 0.050), (0.029, 0.008)], sides=10, smooth=50)
    b.ball("flame", (0, 0.049, 0), 0.0055, 6, stretch=(1, 2.7, 1))
    return b


def furnish(s, table):
    """`s` is the scene of tools/honore.py."""
    for x, z, go in ((-13.95, 8.5, True), (CURB + 0.33, 8.5, True), (CURB + 0.33, -35.6, False)):
        s.add("signal_go" if go else "signal_stop", lambda: signal(go), "signal", (x, 0, z), 180)
    trees = [plane_tree(300 + k) for k in range(3)]
    leans = [{"wind": {"moves": "leans", "root": [0.0, 0.0, 0.0], "reach": round(b.top(), 3)}} for b in trees]
    for i, (x, z) in enumerate(TREES):
        k = i % 3
        s.add("tree_grate", tree_grate, "fixed", (x, 0, z), on=s.add(f"plane_{k}", lambda: trees[k], "tree", (x, 0, z), 47.0 * i % 360, says=leans[k]))
    for x, z in ((13.5, -21.5), (19.0, -18.5)):
        s.add("plane_1", lambda: trees[1], "tree", (x, -0.05, z), 130, says=leans[1])
    for x, z, turn in BENCHES:
        s.add("bench", bench, "bench", (x, 0, z), turn)
    s.add("poster_column", poster_column, "column", (COLUMN[0], 0, COLUMN[1]))
    s.add("kiosk", kiosk, "kiosk", (KIOSK[0], 0, KIOSK[1]), -90)
    s.add("fountain", fountain, "fountain", (FOUNTAIN[0], 0, FOUNTAIN[1]))
    s.add("advert_case", advert_case, "advert", (-16.9, 0, -13.4), 90)
    s.add("advert_case", advert_case, "advert", (0.6, 0, 20.4))
    for x, z in BINS:
        s.add("bin", bin_, "bin", (x, 0, z))
    # Posts along the curbs, close enough that no car gets between them.
    posts = [(x, z) for x, z0, z1 in ((-14.0, -23.6, -13.4), (-14.0, -9.4, 1.0), (CURB + 0.32, 13.2, 18.0)) for z in np.arange(z0, z1, 1.9)]
    posts += [(x, -25.2) for x in np.arange(-38.0, -19.5, 1.9)] + [(x, -30.4) for x in np.arange(-34.0, -23.0, 1.9)]
    for x, z in posts:
        s.add("bollard", bollard, "bollard", (float(x), 0, float(z)))
    for name, x, z, turn, round_ in (("no_parking", CURB + 0.3, 6.6, 180, True), ("blue_sign", -14.0, -30.9, 90, False), ("no_parking", -14.0, 15.6, 180, True), ("no_parking", -27.6, -25.2, 90, True)):
        s.add(f"road_sign_{name}", lambda: road_sign(name, round_), "sign", (x, 0, z), turn)
    s.add("cabinet", cabinet, "cabinet", (-16.05, 0, 22.4), 90)
    s.add("cabinet", cabinet, "cabinet", (-23.5, 0, 15.75), 180)
    for k in range(5):
        s.add("bike_stand", bike_stand, "bike_stand", (-18.6, 0, -15.8 - 1.0 * k))
    s.prop("bicycle", (-18.7, 0, -16.1), 92)
    s.prop("racing_bicycle", (-18.5, 0, -17.1), 88)
    s.prop("bicycle", (-18.65, 0, -19.1), -88)
    tubs = [(-0.42, 17.2, 0), (-0.42, 24.5, 1), (2.0, 5.5, 2), (-17.4, 21.5, 1), (-33.8, 14.6, 0), (-39.4, 14.6, 2), (-41.0, -13.6, 1), (-46.0, -13.6, 0)]
    for x, z, k in tubs:
        s.add(f"planter_{k}", lambda: planter(320 + k, ("flower_red", "flower_white", "flower_violet")[k]), "planter", (x, 0, z))
    terraces(s, table)
    parked(s)
    shown(s)
    left(s)


def terraces(s, table):
    """Tables and chairs in front of the places to eat on the square."""
    for x, z, turn in ((-37.4, 13.0, 0), (-39.4, 13.1, 8), (-41.4, 12.9, -5), (-38.4, 11.4, 4), (-40.5, 11.3, 0), (-43.4, -13.0, 0), (-45.4, -13.1, 6), (-47.3, -12.9, -4), (-44.4, -11.5, 0)):
        here = s.add("table", table, "table", (x, 0, z), turn)
        s.add("small_candle", small_candle, "item", (x + 0.21, 0.7315, z - 0.12), on=here)
        for side in (-1, 1):
            s.add("bentwood_chair", honore_night.bentwood_chair, "chair", (x + side * 0.56, 0, z + 0.05 * side), turn - 90 * side, says=honore_night.bentwood_seat(here))


def parked(s):
    """Cars along both sides of the street south of the café, and what has two wheels."""
    white = {"Paint2": {"color": (0.62, 0.63, 0.62)}}
    blue = {"Paint2": {"color": (0.02, 0.05, 0.13), "metal": 0.5, "rough": 0.4}}
    gray = {"material": {"color": (0.12, 0.125, 0.13)}}
    for name, x, z, turn, more in (
        ("car_dark", -4.0, 18.9, 180.5, {"name": "car_blue", "paint": blue}), ("car_red", -3.98, 24.3, 179.4, {"name": "car_gray", "paint": gray, "size": 0.95}),
        ("van_white", -3.95, 29.9, 180.0, {}), ("car_dark", -4.02, 41.0, 180.0, {"name": "car_white", "paint": white}), ("car_red", -4.0, 52.4, 181.0, {}),
        ("car_red", -12.5, 19.6, 180.0, {"name": "car_gray", "paint": gray, "size": 0.95}), ("car_dark", -12.45, 25.2, 179.5, {}), ("car_dark", -12.5, 36.4, 180.4, {"name": "car_blue", "paint": blue}), ("van_white", -12.5, 47.6, 180.0, {}),
        ("car_dark", -52.0, -27.0, 90.0, {"name": "car_white", "paint": white}),
    ):
        s.prop(name, (x, ROAD, z), turn, **more)
    for name, x, z, turn in (("scooter", -12.2, 16.2, 72), ("moped", -12.3, 17.2, 80), ("scooter", -31.0, -24.4, 8), ("moped", -29.6, -24.3, 14), ("scooter", -28.3, -24.4, 5)):
        s.prop(name, (x, ROAD if x > -13.3 else 0.0, z), turn)


def shown(s):
    """Goods in the shop windows that one can stand in front of."""
    goods = {
        "bread": (("baguette", 0.20), ("croissant", 0.0), ("bread_basket", 0.0), ("quiche", 0.0), ("croissant", 0.0), ("apple_pie", 0.0), ("baguette", 0.20), ("bread_basket", 0.0)),
        "fashion": (("handbag", 0.0), ("scarf", 0.0), ("bag_suede", 0.0), ("straw_hat", 0.0), ("travel_bag", 0.0)),
        "antiques": (("newspaper", 0.0), ("pepper_mill", 0.0), ("straw_hat", 0.0), ("tray", 0.0)),
        "wine": (("water_bottle", 0.0), ("wineglass_red", 0.0), ("cheese_board", 0.0), ("wineglass_white", 0.0)),
    }
    rng = np.random.default_rng(330)
    for name, all_ in goods.items():
        for f, x0, x1, h in SHOWN.get(name, ()):
            at = x0 + 0.35
            k = rng.integers(len(all_))
            while at < x1 - 0.25:
                thing, _ = all_[k % len(all_)]
                if thing != "scarf":
                    p = f.at(at, h, rng.uniform(-0.45, -0.28))
                    s.prop(thing, tuple(float(v) for v in p), float(rng.uniform(0, 360)))
                at += rng.uniform(0.34, 0.5)
                k += 1


def left(s):
    """What waits for the garbage truck, posters on the walls, and what lies on the ground."""
    for name, x, z, turn in (("bin_bag", 1.9, 26.2, 20), ("bin_bag", 1.8, 26.8, 160), ("box_open", 1.7, 27.5, 70), ("crate_orange", -15.8, 30.6, 95), ("crate_low", -15.8, 31.2, 82), ("bin_bag", -26.5, -31.6, 130), ("bin_bag", -27.1, -31.5, 60), ("box", -27.9, -31.6, 15), ("hand_truck", 1.35, -23.6, 180), ("box", 2.1, -23.6, 8), ("crate_red", 2.7, -23.6, 100)):
        s.prop(name, (x, 0, z), turn)
    rng = np.random.default_rng(331)
    for k in range(70):
        x, z = TREES[rng.integers(len(TREES))]
        s.prop("fallen_a", (x + rng.normal() * 2.0, 0.0, z + rng.normal() * 2.0), rng.uniform(0, 360))
    for k in range(26):
        s.prop("fallen_b", (-14.0 + 0.6 + 0.09 * rng.normal(), ROAD + 0.002, rng.uniform(-22, 40)), rng.normal(0, 4) + 180 * (k % 2))
    for k in range(50):
        s.prop("butt", (rng.uniform(-24, -14.2) if k % 2 else CURB + 0.1 + 0.3 * rng.random(), 0.0, rng.uniform(-20, 40) if k % 2 else rng.uniform(4, 40)), rng.uniform(0, 360))
