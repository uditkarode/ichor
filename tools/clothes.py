"""What guests of a café hang over their chairs and put down on stools, for tools/props.py.

Everything is made for the chair and the stool of tools/chairs.py and has the same origin, so it goes to the same place with
the same heading. The parts that belong to a sitter leave room for someone on the chair.
"""
import functools

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

import chairs
from cloth import STEP, Cloth, Solid, capsule, garment
from props import Look, Part, bumps, noise
from shapes import Bag

BACK_TOP, BACK_Z = 0.966, 0.285  # the top of the chair's back


def triangles(bag):
    return np.concatenate([p[t] for p, _, _, t in bag.merged().values()])


@functools.cache
def chair(sitter=None):
    """The chair, alone or with someone on it who sits in the middle or a bit to the left."""
    all_ = [triangles(chairs.chair(0, far=True))]
    if sitter == "middle":
        all_ += [capsule((0, 0.57, 0.02), (0, 0.98, 0.05), 0.135), capsule((-0.06, 0.56, 0.03), (0.06, 0.56, 0.03), 0.115)]
        all_ += [capsule((s * 0.08, 0.545, 0.0), (s * 0.095, 0.535, -0.40), 0.075) for s in (-1, 1)]
    elif sitter == "left":
        all_ += [capsule((-0.06, 0.60, 0.05), (-0.06, 0.98, 0.06), 0.125), capsule((-0.105, 0.575, 0.01), (0.02, 0.575, 0.01), 0.11)]
        all_ += [capsule((0.04, 0.54, 0.0), (0.01, 0.50, -0.42), 0.085), capsule((-0.135, 0.535, -0.02), (-0.155, 0.50, -0.42), 0.09)]
    return Solid(np.concatenate(all_))


# --- Fabrics. `tile` is how many meters a picture covers.


class Fabric:
    def __init__(self, name, tile, color, normal, rough):
        self.look = Look(name, (1, 1, 1), rough, color=color, normal=normal, two=True)
        self.tile = tile


def shade(rgb, light):
    """A picture of one color, made lighter and darker."""
    v = np.clip(np.asarray(rgb) * light[..., None], 0, 1)
    return Image.fromarray((np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8))


def melange(rng, n, much):
    """Fibers of lighter and darker wool."""
    a = rng.standard_normal((n, n))
    long = gaussian_filter(a, (2.2, 0.7), mode="wrap") + gaussian_filter(rng.standard_normal((n, n)), (0.8, 1.8), mode="wrap")
    return 1 + much * np.clip(long / long.std(), -2.5, 2.5) * 0.4


def knit(name, rgb, ribs, seed, tile=0.044, n=512, deep=1.0):
    """Stitches in columns. With `ribs`, two columns stand out and two lie deep, by turns. `deep` is how far they stand
    out, in half millimeters."""
    rng = np.random.default_rng(seed)
    v, u = np.meshgrid(np.arange(n) / n, np.arange(n) / n, indexing="ij")
    s, t = (u * 16) % 1 - 0.5, (v * 12) % 1
    leg = np.abs(np.abs(s) - 0.10 - 0.26 * t)
    stitch = np.sqrt(np.clip(1 - (leg / 0.21) ** 2, 0, 1)) * (0.75 + 0.25 * np.sin(np.pi * t))
    out = 0.5 + 0.5 * np.cos(2 * np.pi * (u * 4 - 0.25)) if ribs else np.ones_like(u)
    purl = 0.5 + 0.5 * np.cos(2 * np.pi * v * 24)
    high = 0.95 * out + 0.32 * stitch * out + 0.20 * purl * (1 - out)
    high = gaussian_filter(high, 2.2, mode="wrap") + 0.02 * noise(rng, n, 120)
    light = (0.85 + 0.15 * out if ribs else 1.0) * (0.72 + 0.36 * gaussian_filter(np.where(out > 0.5, stitch, purl), 1.2, mode="wrap")) * melange(rng, n, 0.16)
    return Fabric(name, tile, shade(rgb, light), bumps(high, deep * n / tile / 2000), 0.95)


def quilted(name, rgb, seed, tile=0.075, n=512):
    """Lining that is sewn in diamonds, with something soft behind it."""
    rng = np.random.default_rng(seed)
    v, u = np.meshgrid(np.arange(n) / n, np.arange(n) / n, indexing="ij")
    a, b = np.abs(np.sin(np.pi * (2 * u + v * 2))), np.abs(np.sin(np.pi * (2 * u - v * 2)))
    puff = (a * b) ** 0.45
    pull = (noise(rng, n, 34) - 0.5) * (1 - 0.6 * puff)
    high = 2.4 * puff + 1.1 * pull
    return Fabric(name, tile, shade(rgb, 0.45 + 0.62 * puff), bumps(gaussian_filter(high, 3.0, mode="wrap"), n / tile / 2000), 0.58)


def woven(name, rgb, rough, seed, tile=0.12, fibers=0.10, creases=0.5, n=512):
    """Cloth with threads too fine to see, some fibers and small creases."""
    rng = np.random.default_rng(seed)
    high = creases * (np.abs(noise(rng, n, 7) - 0.5) * 2 + 0.6 * noise(rng, n, 16)) + fibers * 0.25 * noise(rng, n, 120)
    return Fabric(name, tile, shade(rgb, melange(rng, n, fibers)), bumps(gaussian_filter(high, 2.0, mode="wrap"), n / tile / 2000), rough)


def dressed(cloth, thickness, fabrics):
    """Parts of a cloth that has come to rest. `fabrics[k]` is what look `k` has outside and inside."""
    parts = []
    for k, side, pos, nor, uv, tris in cloth.surface(thickness):
        f = fabrics[k][1 if side == "inside" else 0]
        parts.append(Part(f.look, pos, nor, uv / f.tile, tris))
    return parts


# --- Clothes


def coat(place, wide, long, sleeve, arm, looks, fabrics, hold, sitter=None, thickness=0.006, seconds=3.0, stiff=1.6, **more):
    g = garment(place, wide, long, sleeve, arm, looks, **more)
    g.fall(chair(sitter), seconds, stiff=stiff, hold=hold(g), grip=1.0)
    return g, dressed(g, thickness, fabrics)


def plain(part, s, t):
    return np.zeros(np.shape(s), int)


def jacket_navy():
    """A jacket of navy nylon that hangs open on the left of a guest, its quilted lining outside. They sit in the middle."""
    wide, fold, corner = 0.56, 0.10, 0.17
    nylon, lining = woven("nylon", (0.012, 0.019, 0.060), 0.50, 3, creases=1.4, fibers=0.03), quilted("lining", (0.016, 0.016, 0.018), 4)
    tag = woven("tag", (0.75, 0.75, 0.72), 0.7, 5, creases=0.0)

    def looks(part, s, t):
        if part == "front":
            return np.where(s < 0.075, 1, 0)
        if part == "back":
            return np.where((np.abs(s - wide / 2) < 0.022) & (t > 0.03) & (t < 0.058), 2, np.where(t < 0.025, 1, 0))
        return np.full(np.shape(s), 1 if part == "collar" else 0)

    def place(x, y, z):
        front, arm = (z < 0) & (np.abs(x) <= wide / 2 + 1e-6), np.abs(x) > wide / 2 + 1e-6
        x = np.where(front, np.where(x < -1e-9, -(x + wide), wide - x), x)
        a = np.radians(6)
        along, down = x * np.cos(a) + (y - fold) * np.sin(a) + 0.16 - corner, -x * np.sin(a) + (y - fold) * np.cos(a)
        off = np.where(arm, 0.012 * (2 + z), 0.0)
        # Behind the back of the chair, and around its corner along the seat.
        px = np.where(along < 0, along + corner, corner + 0.075 - off)
        pz = np.where(along < 0, np.where(down < 0, 0.24 + off, 0.315 - off), 0.315 - along)
        return np.stack([px, 0.93 - np.abs(down) * np.where(down < 0, -0.3, 1), pz], -1)

    def hold(g):
        b, x = g.back.index, np.concatenate(g.points)
        row = b[:, round(fold / STEP)]
        return row[(np.abs(x[row][:, 0] - 0.09) < 0.07) & (x[row][:, 2] > 0.2)]

    g, parts = coat(place, wide, 0.74, 0.60, 0.21, looks, {0: (nylon, lining), 1: (nylon, nylon), 2: (nylon, tag)}, hold, "middle", collar=0.06, cuff=0.7)
    # Red edging where the lining begins, and on two pockets.
    b, k = Bag(), round(0.075 / STEP)
    for i, f in enumerate(g.fronts):
        q = f.index if i == 0 else f.index[::-1]
        n = q.shape[0] - 1
        b.tube("cord", g.line(q[n - k, 6:], -0.0045), 0.0018, 6)
        b.tube("cord", g.line(q[n - k - 11: n - k + 1, 30], -0.0055), 0.0024, 6)
        b.tube("cord", g.line(q[n - k - 10: n - k + 1, 44], -0.0050), 0.0018, 6)
    red = Look("cord", (0.42, 0.012, 0.018), 0.5)
    return parts + [Part(red, *p) for p in b.merged().values()]


def hung(wide, long, sleeve, arm, fabrics, fold=0.13, shift=0.03, turn=5, thickness=0.006, stiff=1.6, looks=plain, **more):
    """A coat whose collar lies over the back of the chair, with nobody on it."""

    def place(x, y, z):
        a = np.radians(turn)
        along, down = x * np.cos(a) + (y - fold) * np.sin(a) + shift, -x * np.sin(a) + (y - fold) * np.cos(a)
        return np.stack([-along, BACK_TOP - np.abs(down), np.where(down < 0, BACK_Z - 0.03 - z * 0.006, BACK_Z + 0.035 + z * 0.006)], -1)

    def hold(g):
        n = g.back.index.shape[0] // 2
        return g.back.index[n - 9: n + 10, round(fold / STEP)]

    return coat(place, wide, long, sleeve, arm, looks, fabrics, hold, thickness=thickness, stiff=stiff, **more)[1]


def coat_wool():
    wool = woven("wool", (0.012, 0.012, 0.0135), 0.88, 6, fibers=0.30, creases=0.15)
    return hung(0.60, 0.98, 0.62, 0.23, {0: (wool, woven("satin", (0.02, 0.018, 0.02), 0.35, 7, creases=0.4, fibers=0.02))}, collar=0.09, cuff=0.75, stiff=3.0, thickness=0.007)


def jacket_beige():
    twill = woven("twill", (0.190, 0.140, 0.088), 0.85, 8, fibers=0.12, creases=0.5)
    return hung(0.56, 0.70, 0.60, 0.21, {0: (twill, twill)}, collar=0.07, cuff=0.7, shift=-0.05, turn=-7, stiff=1.8)


def cardigan():
    """A ribbed cardigan beside its owner, who sits on its edge: it hangs in long folds from the left thigh over the edge of
    the seat, between the knee and the back of the chair."""
    wide, long, arm, sleeve = 0.52, 0.62, 0.17, 0.34
    ribbed, smooth = knit("ribbed", (0.235, 0.215, 0.242), True, 10, 0.048, deep=2.4), knit("plain", (0.215, 0.198, 0.222), False, 11, 0.05)
    # Where the cloth is held, from the side of the thigh down to the seat, and how far it hangs out between these places.
    rows = np.array([(-0.205, 0.600), (-0.240, 0.555), (-0.250, 0.510), (-0.225, 0.476)])
    n = len(rows) - 1

    def place(x, y, z):
        q, t = np.clip(x / wide + 0.5, 0, 1), np.clip(y / long, 0, 1)
        at = np.stack([np.interp(q * n, np.arange(n + 1), rows[:, k]) for k in (0, 1)], -1)
        out = np.abs(np.sin(np.pi * n * q)) * 0.055 + 0.004 + z * 0.006
        body = np.stack([at[..., 0] - out, at[..., 1] - out * 0.7 - 0.025 * np.sin(np.pi * t), 0.17 - y * 0.83], -1)
        # One sleeve lies across the folds, the other hangs down from the seat.
        far = np.abs(x) - wide / 2
        high = np.stack([-0.285 - 0.02 * np.sin(np.pi * far / sleeve) - z * 0.006, 0.585 - 0.28 * far - (y - arm / 2) * 0.6, 0.12 - far * 0.9 - (y - arm / 2) * 0.5], -1)
        low = np.stack([np.where(far < 0.08, -0.225 - far * 0.9, -0.297) - z * 0.006, np.where(far < 0.08, 0.462, 0.542 - far), 0.16 - y * 0.85 + 0.06 * far], -1)
        return np.where((far > 1e-6)[..., None], np.where((x < 0)[..., None], high, low), body)

    def hold(g):
        b, cuff = g.back.index, g.sleeves[0].index
        across, along = b.shape
        at = [round(k * (across - 1) / n) for k in range(n + 1)]
        ends = np.r_[0:along // 7, along - along // 7:along]
        return np.concatenate([b[at[0], : along * 3 // 4], b[at[1], ends], b[at[2], ends], b[at[-1], along // 6:], cuff[::3, -1]])

    g = garment(place, wide, long, sleeve, arm, lambda part, s, t: np.full(np.shape(s), int(part == "sleeve")), collar=0.07, cuff=0.66, gather=0.88)
    g.fall(chair("left"), 2.6, stiff=0.9, grip=1.1, thick=0.010, hold=hold(g))
    return dressed(g, 0.009, {0: (ribbed, ribbed), 1: (smooth, smooth)})


def scarf():
    """A long knitted scarf over the back of the chair."""
    wool = knit("scarf", (0.30, 0.055, 0.045), True, 12)
    c = Cloth()
    wide, long, over = 0.30, 1.42, 0.50

    def place(s, t):
        d = t - over
        # It is gathered where it lies on the chair, and one end is thrown to the side.
        gather = 0.45 + 0.55 * np.clip(np.abs(d) / 0.35, 0, 1)
        return np.stack([(s - wide / 2) * gather + 0.05 + 0.10 * d, BACK_TOP - np.abs(d), np.where(d < 0, BACK_Z - 0.04 + 0.23 * d, BACK_Z + 0.04) + 0.012 * np.sin(s * 60)], -1)

    p = c.piece(wide, long, place, lambda s, t: np.zeros(np.shape(s), int))
    c.fall(chair(), 3.0, stiff=0.8, thick=0.007, grip=1.2, hold=p.index[4:-4, round(over / STEP)])
    b = Bag()
    rng = np.random.default_rng(2)
    for end, inner in ((0, 1), (-1, -2)):
        x = c.x[c.to[p.index]]
        for k in range(0, p.index.shape[0], 2):
            a = x[k, end]
            d = a - x[k, inner]
            d = d / np.linalg.norm(d)
            q = np.linspace(0, 1, 6)[:, None]
            b.tube("fringe", a + (d * (1 - q) + np.array([0, -1.0, 0]) * q) * q * 0.075 + rng.normal(0, 0.004, 3) * q**2, 0.0022, 5)
    return dressed(c, 0.0055, {0: (wool, wool)}) + [Part(Look("fringe", (0.26, 0.045, 0.04), 0.95), *v) for v in b.merged().values()]


def sweatshirt():
    """A gray sweatshirt with red edges, thrown on a stool."""
    jersey, trim = woven("jersey", (0.165, 0.168, 0.176), 0.95, 13, fibers=0.20, creases=0.12), woven("trim", (0.36, 0.012, 0.024), 0.8, 14, creases=0.1)
    wide, long = 0.48, 0.56

    def looks(part, s, t):
        return np.where(t < 0.02, 1, 0) if part == "collar" else np.where(s < 0.012, 1, 0) if part == "front" else np.zeros(np.shape(s), int)

    def place(x, y, z):
        # It lies in long folds, with the sleeves crossed on top of it.
        a = np.radians(35)
        arm = np.clip(np.abs(x) - wide / 2, 0, None)
        u, v = np.clip(x, -wide / 2, wide / 2) * 0.30 - np.sign(x) * arm * 0.38, (y - long / 2) * 0.88 + arm * 0.30 + 0.09
        up = 0.525 + 0.016 * z + 0.026 * (1 + np.sin(x * 44 + 3 * y)) + np.where(arm > 0, 0.070 + 0.035 * (x > 0), 0)
        return np.stack([u * np.cos(a) - v * np.sin(a) - 0.005, up, u * np.sin(a) + v * np.cos(a) - 0.02], -1)

    g = garment(place, wide, long, 0.48, 0.18, looks, collar=0.09, cuff=0.6, gather=0.85)
    g.fall(Solid(triangles(chairs.stool(0, far=True))), 2.6, stiff=1.6, grip=1.1)
    return dressed(g, 0.0035, {0: (jersey, jersey), 1: (trim, trim)})


def bag(name, rgb, rough, wide, high, strap, contents, seed, stiff=5.0):
    """A soft bag on the ground that sinks onto what is in it, with a strap that falls to the side."""
    hide = woven(name, rgb, rough, seed, tile=0.10, fibers=0.22, creases=0.9)
    binding = woven(name + "_binding", np.multiply(rgb, 0.45), 0.6, seed + 40, tile=0.05, creases=0.6)
    c = Cloth()
    n = round(wide / STEP)
    wide = n * STEP

    def wall(side):
        def place(s, t):
            u = np.clip(2 * s / wide - 1, -1, 1)
            return np.stack([s - wide / 2, high + 0.004 - t, side * 0.075 * np.sqrt(np.clip(1 - u**4, 0, 1)) * np.clip((high - t) / 0.05, 0, 1) ** 0.5], -1)

        return place

    # Its seams and the strap are bound with a darker band.
    bound = lambda s, t: ((s < 0.011) | (s > wide - 0.011) | (t < 0.011)).astype(int)
    front, back = c.piece(wide, high, wall(-1), bound), c.piece(wide, high, wall(1), bound, flip=True)
    for i in (0, -1):
        c.sew(front.index[i], back.index[i])
    c.sew(front.index[:, -1], back.index[:, -1])

    def loop(s, t):
        a = np.pi * t / (round(strap / STEP) * STEP)
        return np.stack([-np.cos(a) * wide / 2, high + np.sin(a) * strap * 0.32, (s - STEP) * 1.0 - 0.04 * np.sin(a)], -1)

    band = c.piece(2 * STEP, strap, loop, lambda s, t: np.ones(np.shape(s), int))
    for end, i in ((0, 0), (-1, -1)):
        near = 1 if i == 0 else -2
        c.sew(band.index[:, end], [front.index[near, 0], front.index[i, 0], back.index[near, 0]])
    c.fall(Solid(np.concatenate([capsule(a, b, r) for a, b, r in contents])), 2.5, stiff=stiff, thick=0.004, grip=1.0)
    return dressed(c, 0.0032, {0: (hide, hide), 1: (binding, binding)})


def bag_suede():
    return bag("suede", (0.066, 0.0148, 0.0046), 0.90, 0.34, 0.25, 0.72, [((-0.095, 0.060, 0.0), (0.09, 0.055, 0.01), 0.055), ((-0.06, 0.115, 0.01), (0.07, 0.110, -0.01), 0.045)], 15, stiff=3.5)


def bag_canvas():
    return bag("canvas", (0.030, 0.034, 0.042), 0.85, 0.38, 0.36, 0.60, [((-0.11, 0.05, 0.0), (0.10, 0.05, 0.0), 0.045), ((0.05, 0.05, 0.0), (0.06, 0.22, 0.01), 0.034), ((-0.08, 0.12, 0.0), (0.0, 0.14, 0.0), 0.034)], 16)

