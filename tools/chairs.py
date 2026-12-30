"""Chairs and stools of a Paris café: bent rattan, with a seat and a back woven of flat strips of black and gray resin.

`chair(kind)` and `stool(kind)` give the triangles of one, `MATERIALS` what they are made of, and `ALL` the functions that
make the pictures. A kind is a number: it has its own wear, knots and strips. A chair stands at the origin and faces -z.

All canes share one picture of 8 m of rattan. A cane takes a stretch of it, so its knots are where the picture has them.
"""
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.interpolate import CubicSpline, PchipInterpolator

from shapes import Bag, Surface, unit

KINDS, STOOLS = 3, 2

# One strip of the weave is three strands wide. Meters across and up.
ACROSS, UP = 0.0100, 0.0088
STRANDS = 3
# How far strands stand out where they cross, and how wide the picture of strands is, in strands.
RISE, SLOTS = 0.0008, 8
STRAND_LENGTH = 0.4

ROD_LENGTH = 8.0
# The stretch of the picture that the arch of each kind has, then that of the frame, then that of all other canes.
ARCH, FRAME, REST = (0.0, 1.5, 3.0), 4.5, 6.7


def knots():
    rng = np.random.default_rng(23)
    at = [0.09]
    while at[-1] < ROD_LENGTH - 0.3:
        at.append(at[-1] + rng.uniform(0.14, 0.38))
    return np.array(at)


KNOTS = knots()

MATERIALS = {
    "rattan": {"rough": 1.0, "maps": {"color": "rattan", "normal": "rattan_normal", "shine": "rattan_shine"}},
    "strip_gray": {"color": (0.60, 0.61, 0.63), "rough": 1.0, "maps": {"color": "strip", "normal": "strip_normal", "shine": "strip_shine"}},
    "strip_black": {"color": (0.032, 0.031, 0.032), "rough": 0.9, "maps": {"color": "strip", "normal": "strip_normal", "shine": "strip_shine"}},
    "seat_cord": {"color": (0.62, 0.67, 0.67), "rough": 1.0, "maps": {"color": "seat_cord", "normal": "seat_cord_normal", "shine": "seat_cord_shine"}},
    "wrap": {"color": (0.012, 0.011, 0.011), "rough": 0.34},
    "nail": {"color": (0.42, 0.40, 0.37), "rough": 0.45, "metal": 1.0},
}


# --- Pictures


def smooth_noise(rng, size, cells):
    """Smooth noise around 0 that repeats across. `cells` is how many spots there are along each side."""
    z = rng.standard_normal((max(cells[0], 2), max(cells[1], 2))).astype(np.float32)
    y = np.arange(size[0]) / size[0] * z.shape[0]
    x = np.arange(size[1]) / size[1] * z.shape[1]
    return ndimage.map_coordinates(z, np.meshgrid(y, x, indexing="ij"), order=3, mode="grid-wrap", output=np.float32)


def layers(rng, size, cells, count, fall=0.55):
    out, much, total = 0.0, 1.0, 0.0
    for k in range(count):
        out = out + much * smooth_noise(rng, size, (cells[0] * 2**k, min(cells[1] * 2**k, size[1])))
        total += much * much
        much *= fall
    return out / np.sqrt(total)


def step(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def to_picture(light):
    return Image.fromarray((np.clip(light, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))


def to_normals(height, per_across, per_down):
    """The normals of a height in meters on a grid with so many pixels for each meter."""
    x = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * per_across / 2
    y = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * per_down / 2
    n = np.dstack([-x, y, np.ones_like(x)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8))


def to_shine(rough):
    return Image.fromarray((np.dstack([np.ones_like(rough), np.clip(rough, 0, 1), np.zeros_like(rough)]) * 255 + 0.5).astype(np.uint8))


def rods(save):
    """Rattan below old varnish. Across the picture is once around a cane, with its outer side in the middle, and down it are
    8 m. The varnish is scraped off where hands and other chairs touch the arches."""
    rng = np.random.default_rng(31)
    h, w = 8192, 256
    size = (h, w)
    down = (np.arange(h) + 0.5) / h * ROD_LENGTH
    around = np.abs((np.arange(w) + 0.5) / w - 0.5) * 2
    part = np.searchsorted(KNOTS, down)
    # How far a knot is, in meters: below it, and past it.
    edge = np.concatenate([[-1.0], KNOTS, [ROD_LENGTH + 1]])
    wobble = 0.0022 * layers(rng, size, (900, 5), 3)
    past, before = down[:, None] + wobble - edge[part][:, None], edge[part + 1][:, None] - down[:, None] - wobble
    near = np.minimum(np.abs(past), np.abs(before))

    fiber = layers(rng, size, (90, 64), 3) * 0.6 + layers(rng, size, (220, 128), 2) * 0.5
    blotch = layers(rng, size, (60, 3), 4)
    tone = rng.uniform(-1, 1, len(edge))[part][:, None]
    red = rng.uniform(-1, 1, len(edge))[part][:, None]
    varnish = np.array([0.270, 0.106, 0.029]) * (1 + np.array([0.02, 0.07, 0.16]) * red[..., None])
    color = varnish * (1 + 0.13 * tone + 0.12 * blotch + 0.13 * fiber)[..., None]
    # Dirt and dark varnish gather at a knot, in ragged tongues on the side that grew first.
    tongue = np.clip(1 - past / (0.010 + 0.007 * layers(rng, size, (300, 24), 2)), 0, 1) * (past > 0)
    ring = np.exp(-((near / 0.0016) ** 2))
    color *= (1 - 0.42 * tongue)[..., None]
    color *= (1 - 0.62 * ring)[..., None]
    rough = 0.30 + 0.05 * blotch + 0.04 * fiber + 0.22 * ring

    # Worn places. The top of an arch wears most, and the kinds are not worn alike.
    reach = np.zeros(h, np.float32)
    for start, much, long in ((ARCH[0], 1.0, 0.36), (ARCH[1], 0.42, 0.34), (ARCH[2], 0.72, 0.30)):
        reach = np.maximum(reach, much * step(long - np.abs(down - start - 0.64), 0.0, 0.12))
    reach = np.maximum(reach, 0.22)[:, None]
    ragged = layers(rng, size, (420, 9), 4) * 0.5 + layers(rng, size, (900, 60), 2) * 0.35
    edge_of = reach * 1.02 - around[None] * 1.5 + 0.22 * ragged - 0.45
    bare = step(edge_of, 0.0, 0.10)
    # Below the worn strip the varnish is thin and pale, and dirt has settled along the edge.
    rim = np.exp(-(((edge_of + 0.05) / 0.10) ** 2)) * step(layers(rng, size, (500, 40), 3) + 0.5 * ragged, -0.2, 0.9)
    faded = np.clip(reach - 0.3, 0, 1)[..., None] * 0.75
    color = color * (1 - faded) + np.array([0.33, 0.175, 0.075]) * (1 + 0.14 * blotch + 0.16 * fiber - 0.5 * ring)[..., None] * faded
    wood = np.array([0.33, 0.205, 0.125]) * (1 + 0.16 * fiber + 0.14 * blotch - 0.35 * ring)[..., None]
    gray = np.array([0.19, 0.125, 0.085]) * (1 + 0.25 * fiber)[..., None]
    soiled = step(layers(rng, size, (170, 7), 4), 0.15, 0.9)[..., None] * 0.75
    wood = wood * (1 - soiled) + gray * soiled
    color = color * (1 - bare[..., None]) + wood * bare[..., None]
    color *= (1 - 0.68 * rim * np.clip(reach * 1.4, 0, 1))[..., None]
    rough = rough * (1 - bare) + (0.60 + 0.08 * blotch) * bare
    height = 0.00004 * fiber + 0.00035 * np.exp(-((near / 0.0035) ** 2)) - 0.00025 * ring - 0.00010 * bare

    # Nicks: pale where they are fresh, dark where dirt has filled them. Most are on the outer side.
    mark, dark = np.zeros(size, np.float32), np.zeros(size, np.float32)
    for k in range(2600):
        y = rng.uniform(0, h)
        worn = float(reach[int(y), 0])
        if rng.random() > 0.05 + 0.8 * worn:
            continue
        x = (0.5 + rng.normal(0, 0.15)) * w
        long, wide = (rng.uniform(0.7, 3.0) ** 1.4, rng.uniform(0.8, 2.6)) if rng.random() < 0.7 else (rng.uniform(0.6, 1.3), rng.uniform(3, 11))
        r0, r1, c0, c1 = int(y - 3 * long), int(y + 3 * long) + 2, int(x - 3 * wide), int(x + 3 * wide) + 2
        rows, cols = np.arange(r0, r1), np.arange(c0, c1)
        lean = rng.uniform(-0.4, 0.4)
        spot = np.exp(-(((rows[:, None] - y + lean * (cols - x)) / long) ** 2) - ((cols - x) / wide) ** 2) * rng.uniform(0.5, 1.0)
        into = mark if rng.random() < 0.42 else dark
        at = np.ix_(rows % h, cols % w)
        into[at] = np.maximum(into[at], spot)
    mark, dark = step(mark, 0.25, 0.6)[..., None], step(dark, 0.25, 0.7)[..., None]
    color = color * (1 - 0.72 * dark) * (1 - mark) + np.array([0.62, 0.47, 0.33]) * mark
    rough = rough + 0.2 * np.maximum(mark, dark)[..., 0]
    height = height - 0.00022 * mark[..., 0] - 0.00028 * dark[..., 0]
    save("rattan", to_picture(color), "bc7", True)
    save("rattan_normal", to_normals(height, w / 0.066, h / ROD_LENGTH), "bc7", False)
    save("rattan_shine", to_shine(np.clip(rough, 0.22, 0.85)), "bc7", False)


def strands(save):
    """Strips of resin side by side. Each is flat with round edges, and has its own shade of gray, scratches and dirt."""
    rng = np.random.default_rng(37)
    h, w = 1024, 32 * SLOTS
    size = (h, w)
    x = (np.arange(w) + 0.5) / 32
    slot, across = x.astype(int), np.abs(x % 1 - 0.5) * 2
    shade = np.array([1.0, 0.92, 1.07, 0.88, 1.03, 0.96, 1.10, 0.90])[slot]
    warm = np.array([0.0, 0.6, -0.4, 0.3, -0.8, 0.9, 0.2, -0.3])[slot]
    grain = layers(rng, size, (12, w // 2), 2)
    spots = layers(rng, size, (24, SLOTS * 2), 4)
    light = shade * (1 + 0.05 * grain + 0.06 * spots) * (1 - 0.40 * np.clip((across - 0.72) / 0.28, 0, 1) ** 2)
    color = np.array([0.315, 0.285, 0.255]) * (1 + np.array([0.02, 0.0, -0.05]) * warm[:, None]) * light[..., None]
    pitch = ACROSS / STRANDS
    height = 0.00042 * (1 - across**3.0) + 0.000012 * grain
    save("strip", to_picture(color), "bc7", True)
    save("strip_normal", to_normals(height, 32 / pitch, h / STRAND_LENGTH), "bc7", False)
    save("strip_shine", to_shine(np.clip(0.33 + 0.05 * spots + 0.03 * grain + 0.18 * across**4, 0.2, 0.8)), "bc7", False)


def cords(save):
    """The gray cords of resin that hide the ends of the weave. They have cracks across them and dark scuffs."""
    rng = np.random.default_rng(41)
    h, w = 4096, 64
    size = (h, w)
    grain, spots = layers(rng, size, (30, 32), 2), layers(rng, size, (80, 3), 4)
    crack = np.zeros(size, np.float32)
    for _ in range(150):
        y, x, long = rng.uniform(0, h), rng.uniform(0, w), rng.uniform(3, 14)
        cols = np.arange(int(x - long), int(x + long))
        rows = (y + rng.uniform(-0.3, 0.3) * (cols - x)).astype(int)
        crack[rows % h, cols % w] = rng.uniform(0.4, 1.0)
    crack = ndimage.gaussian_filter(crack, 0.7, mode="wrap") * 1.5
    scuff = step(layers(rng, size, (260, 6), 3), 1.1, 2.0)
    light = (1 + 0.06 * grain + 0.09 * spots) * (1 - 0.7 * np.clip(crack, 0, 1)) * (1 - 0.55 * scuff)
    save("seat_cord", to_picture(np.array([0.375, 0.335, 0.325]) * light[..., None]), "bc7", True)
    save("seat_cord_normal", to_normals(0.00002 * grain - 0.00015 * np.clip(crack, 0, 1), w / 0.027, h / 2.0), "bc7", False)
    save("seat_cord_shine", to_shine(np.clip(0.36 + 0.06 * spots + 0.25 * scuff, 0.2, 0.8)), "bc7", False)


ALL = (rods, strands, cords)


# --- Canes


class Piece(Bag):
    """The parts of a chair or a stool. One that is `far` looks the same from four meters and has a tenth of the triangles."""

    def __init__(self, far):
        super().__init__()
        self.far = far


def along(points):
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])


def evenly(points, apart, at=()):
    """A line through points with new ones at even distances, and at the distances `at` from its start."""
    p = np.asarray(points, np.float64)
    s = along(p)
    t = np.linspace(0, s[-1], max(int(np.ceil(s[-1] / apart)), 1) + 1)
    t = np.unique(np.concatenate([t, [x for x in at if 0 < x < s[-1]]]))
    return np.stack([np.interp(t, s, p[:, k]) for k in range(3)], 1), t


def curve(points, apart=0.004):
    p = np.asarray(points, np.float64)
    s = along(p)
    return CubicSpline(s, p)(np.linspace(0, s[-1], int(s[-1] / apart) + 2))


def rod(b, points, radius, start, outside=(0, 1, 0), sides=14, straight=False):
    """A cane along a line, with the stretch of rattan that begins at `start`. `radius` is one number or a function of the
    height above the ground. `outside` is the way that its worn side faces in the middle of the line."""
    if b.far:
        sides = 6
    near = KNOTS[(KNOTS > start) & (KNOTS < start + along(np.asarray(points, np.float64))[-1])] - start
    p, s = evenly(points, 0.2 if straight else 0.03 if b.far else 0.013, () if b.far else (near[:, None] + np.array([-0.007, -0.003, 0.0, 0.003, 0.007])).ravel())
    r = (radius(p[:, 1]) if callable(radius) else radius) * (1 + 0.05 * np.exp(-((np.min(np.abs(s[:, None] - near), axis=1, initial=1.0) / 0.0042) ** 2)))
    # Rattan is a little crooked at its knots and thinner towards the tip.
    rng = np.random.default_rng(int(start * 1000))
    r = r * (1 + 0.03 * np.sin(s * 7 + rng.uniform(0, 6)))
    ends = np.concatenate([[-0.01], near, [s[-1] + 0.01]])
    p = p + np.stack([np.interp(s, ends, rng.uniform(-0.0009, 0.0009, len(ends))) for _ in range(3)], 1)
    parts = b.parts.setdefault("rattan", [])
    first = len(parts)
    b.tube("rattan", p, r, sides)
    pos, nor, uv, tris = parts[first]
    middle = nor.reshape(len(p), sides + 1, 3)[len(p) // 2, :-1]
    turn = np.argmax(middle @ unit(outside)) / sides
    parts[first] = Surface((pos, nor, np.stack([uv[:, 0] / (2 * np.pi * r.max()) - turn + 0.5, (start + uv[:, 1]) / ROD_LENGTH], 1), tris))
    for k in range(first + 1, len(parts)):
        pos, nor, uv, tris = parts[k]
        parts[k] = Surface((pos, nor, np.full_like(uv, 0.02), tris))


def cord(b, points, radius, start=0.0, sides=8, closed=False):
    parts = b.parts.setdefault("seat_cord", [])
    first = len(parts)
    if b.far:
        points, sides = np.concatenate([points[:-1:6], points[-1:]]), 5
    b.tube("seat_cord", points, radius, sides, closed=closed)
    pos, nor, uv, tris = parts[first]
    parts[first] = Surface((pos, nor, np.stack([uv[:, 0] / (2 * np.pi * radius), start + uv[:, 1] / 2.0], 1), tris))


def wrap(b, a, c, radius, turns=8, sides=14):
    """Black tape wound around a joint, from one point to another."""
    if b.far:
        turns, sides = 1, 6
    q = np.linspace(0, 1, turns * 4 + 1)
    r = radius + 0.0011 * np.abs(np.sin(np.pi * q * turns)) ** 0.6
    b.tube("wrap", np.asarray(a) + (np.asarray(c) - np.asarray(a)) * q[:, None], r, sides)


def nail(b, at, out, radius=0.0032):
    if b.far:
        return
    n = unit(out)
    x = unit(np.cross(n, (0.31, 0.95, 0.07)))
    y = np.cross(n, x)
    ring = np.linspace(0, 2 * np.pi, 11)[None, :, None]
    lift = np.array([0.0, 0.7, 1.0])[:, None, None] * 0.5
    wide = np.array([1.0, 0.72, 0.0])[:, None, None]
    d = (x * np.cos(ring) + y * np.sin(ring)) * wide
    b.sheet("nail", np.asarray(at) + (d + n * lift) * radius, None, unit(d + n * (lift + 0.25)))


# --- The weave


class Outline:
    """A closed line in a plane that goes around counterclockwise. The weave lies flat inside of it and bends around it."""

    def __init__(self, points, apart=0.0015):
        p = np.asarray(points, np.float64)
        p = np.concatenate([p, p[:1]])
        s = along(p)
        t = np.arange(0, s[-1], apart)
        self.p = np.stack([np.interp(t, s, p[:, k]) for k in range(2)], 1)
        d = unit(np.roll(self.p, -2, 0) - np.roll(self.p, 2, 0))
        for _ in range(3):
            d = unit(np.roll(d, 1, 0) + d + np.roll(d, -1, 0))
        self.d, self.out = d, np.stack([d[:, 1], -d[:, 0]], 1)

    def near(self, q):
        """The nearest point of the line, the way out there, and how far inside a point is."""
        k = np.concatenate([np.argmin(((c[:, None] - self.p[None]) ** 2).sum(2), 1) for c in np.array_split(q, max(len(q) // 4000, 1))])
        off = q - self.p[k]
        slide = np.clip((off * self.d[k]).sum(1), -0.0015, 0.0015)
        return self.p[k] + self.d[k] * slide[:, None], self.out[k], -(off * self.out[k]).sum(1)


def bent(outline, radius, side, q, lift):
    """Where a point of the weave is: its place in the plane and its height above the middle of the cane along the outline.
    From the plane the weave bends around the outer side of a cane, goes straight down by `side`, and bends in below it."""
    c, out, inside = outline.near(q)
    s = np.clip(-inside, 0, None)
    quarter = radius * np.pi / 2
    down = np.clip(s - quarter, 0, side)
    turn = (s - down) / radius
    flat = inside >= 0
    p = np.where(flat[:, None], q, c + out * ((radius + lift) * np.sin(turn))[:, None])
    return p, np.where(flat, radius + lift, (radius + lift) * np.cos(turn)) + side - down


def zigzag(row, column, turn=None):
    """Whether the strip across is above the one that goes up. Steps of two strips run outward from the middle. `turn` is
    the row where they turn back once more."""
    row = np.abs(row) if turn is None else np.abs((row + turn) % (2 * turn) - turn)
    return (row + np.abs(column) + 1) % 4 < 2


def weave(b, outline, radius, side, place, over, cell, around, seed):
    """Strips in both directions inside an outline and around the cane along it, by an angle `around`. `place(p, h)` puts a
    point of the plane at a height above it into the world. Strips are gray and black in turns, black in the middle."""
    rng = np.random.default_rng(seed)
    beyond = radius * around + side
    strands = 1 if b.far else STRANDS
    lo, hi = outline.p.min(0) - beyond, outline.p.max(0) + beyond
    for way in (0, 1):
        pitch, long = cell[1 - way], cell[way]
        first, last = int(np.floor(lo[1 - way] / pitch + 0.5)), int(np.ceil(hi[1 - way] / pitch - 0.5))
        for k in range(first, last + 1):
            for n in range(strands):
                at = (k + (n + 0.5) / strands - 0.5) * pitch + rng.normal(0, 0.00007)
                # Where the strand is inside.
                probe = np.arange(lo[way], hi[way], 0.0015)
                q = np.zeros((len(probe), 2))
                q[:, way], q[:, 1 - way] = probe, at
                ok = np.flatnonzero(outline.near(q)[2] > -beyond)
                if len(ok) < 6:
                    continue
                a, c = probe[ok[0]], probe[ok[-1]]
                cells = np.arange(int(np.floor(a / long)) - 1, int(np.ceil(c / long)) + 2)
                s = ((cells[:, None] + np.array([-0.33, 0.33])) * long).ravel()
                up = over(np.full(len(cells), k), cells) if way == 0 else ~over(cells, np.full(len(cells), k))
                # A strip that goes over two others is highest between them.
                high = np.where(up, 1.0, -1.0)
                left, right = np.concatenate([[high[0]], high[:-1]]), np.concatenate([high[1:], [high[-1]]])
                h = np.stack([high * (0.62 + 0.38 * (left == high)), high * (0.62 + 0.38 * (right == high))], 1).ravel()
                if b.far:
                    # Inside of the rim one point is enough for each stretch above or below.
                    q = np.zeros((len(s), 2))
                    q[:, way], q[:, 1 - way] = s, at
                    rim = outline.near(q)[2] < 0.004
                    turns = np.concatenate([[0], np.flatnonzero(high[1:] != high[:-1]) + 1, [len(cells)]])
                    middle = (cells[turns[:-1]] + cells[turns[1:] - 1]) / 2 * long
                    inner = (middle > s[~rim].min(initial=np.inf)) & (middle < s[~rim].max(initial=-np.inf))
                    s, h = np.concatenate([s[rim], middle[inner]]), np.concatenate([h[rim], high[turns[:-1]][inner]])
                    s, h = s[np.argsort(s)], h[np.argsort(s)]
                keep = (s > a + 0.0008) & (s < c - 0.0008)
                h = np.concatenate([[np.interp(a, s, h)], h[keep], [np.interp(c, s, h)]]) * RISE + rng.normal(0, 0.00008)
                s = np.concatenate([[a], s[keep], [c]])
                half = pitch / strands * 0.455
                q = np.zeros((len(s) * 2, 2))
                q[:, way] = np.repeat(s, 2)
                q[:, 1 - way] = at + np.tile([-half, half], len(s))
                p, height = bent(outline, radius, side, q, np.repeat(h, 2))
                grid = place(p, height).reshape(len(s), 2, 3)
                slot, wide = rng.integers(SLOTS - STRANDS + 1), STRANDS // strands
                v = s / STRAND_LENGTH + rng.uniform(0, 1)
                uv = np.stack([np.tile([(slot + 0.05) / SLOTS, (slot + wide - 0.05) / SLOTS], len(s)), np.repeat(v, 2)], 1)
                b.sheet("strip_black" if k % 2 == 0 else "strip_gray", grid, uv)


# --- The chair


SEAT = 0.46


def told(at, height, table=None):
    """What a chair says about who sits there: how far behind its middle the floor below their hips is, how high its seat is, and the table
    in front. Chairs face -z."""
    return {"seat": {"at": [0.0, 0.0, at], "heading": 0.0, "height": height} | ({"table": table} if table else {})}


# The middle of the back, how far it leans back, and how much it curves around who sits there.
BACK, LEAN, CURVE = np.array([0.0, 0.74, 0.222]), np.radians(7.0), 0.59
ACROSS_BACK, UP_BACK, BEHIND = np.array([1.0, 0, 0]), np.array([0, np.cos(LEAN), np.sin(LEAN)]), np.array([0, -np.sin(LEAN), np.cos(LEAN)])
FRAME_RADIUS, ARCH_RADIUS = 0.0112, 0.0121
# How deep the sides of the woven back are, and where its front is, in the axes of the back.
SIDE = 0.010
FRONT = -(FRAME_RADIUS + 0.001 + SIDE)
# The right half of the arch over the back, from the top to its end below the seat: across, up and behind, in the axes of the
# back.
ARCH_HALF = np.array([(0, 185, 5), (34, 183.5, 3), (78, 176.5, -3), (129, 157, -13), (164, 136, -21), (186, 113, -26), (200, 90, -29.5), (207, 58, -34), (213, 15, -49), (216, -30, -67), (217, -97, -95), (216, -200, -140), (214, -300, -185), (213, -348, -207)]) / 1000


def on_back(x, y, behind, curve=CURVE):
    x, y, behind = np.broadcast_arrays(np.asarray(x, np.float64), y, behind)
    return BACK + x[..., None] * ACROSS_BACK + y[..., None] * UP_BACK + (behind - curve * x * x)[..., None] * BEHIND


def mirrored(half):
    """A line from the right end over the middle to the left, of its right half from the middle to the end."""
    half = np.asarray(half, np.float64)
    flip = np.ones(half.shape[1])
    flip[0] = -1
    return np.concatenate([half[::-1], half[1:] * flip])


def outward(line):
    """The way to the right of a line in a plane, at each of its points."""
    d = unit(np.gradient(line, axis=0))
    return np.stack([d[:, 1], -d[:, 0]], 1)


def frame_line():
    """The cane that the back is woven around, in the plane of the back, from the right end to the left one."""
    outer = mirrored(np.array([(0, 179), (30, 178), (62, 174), (92, 166), (120, 154.5), (143, 142), (160, 126), (170.5, 108), (173, 89), (170.5, 62), (166, 30), (162, 0), (157, -60), (151, -114), (147, -160), (143, -210), (141, -262)]) / 1000)
    line = curve(np.c_[outer, np.zeros(len(outer))], 0.003)[:, :2]
    return line - outward(line) * 0.0195


def ring(half, depth, back, k, count=241):
    """A square with round sides, counterclockwise."""
    a = np.linspace(0, 2 * np.pi, count)[:-1]
    x, z = np.cos(a), np.sin(a)
    return np.stack([half * np.sign(x) * np.abs(x) ** (2 / k), depth * np.sign(z) * np.abs(z) ** (2 / k) + back], 1)


def seat(b, line, height, sag, seed):
    """The seat inside a line of (x, z) points."""
    r = 0.0098
    # The plane of the seat has z to the front, so that it is seen from above.
    outline = Outline(line[::-1] * (1, -1))
    size = np.abs(line).max(0)

    def place(p, h):
        inside = np.clip(1 - (p[:, 0] / size[0]) ** 2, 0, 1) * np.clip(1 - (p[:, 1] / size[1]) ** 2, 0, 1)
        return np.stack([p[:, 0], height - r + h - sag * inside, -p[:, 1]], 1)

    b.tube("covered", np.c_[line[:, 0], np.full(len(line), height - r), line[:, 1]][::10 if b.far else 4], r - 0.0018, 6 if b.far else 8, closed=True)
    weave(b, outline, r, 0.0, place, zigzag, (ACROSS, ACROSS), 2.1, seed)
    # Two cords hide the ends of the weave, one on the outer side of the cane and one below it.
    for turn, start in ((1.72, 0.1), (2.55, 0.6)):
        p = outline.p + outline.out * ((r + 0.0048) * np.sin(turn))
        cord(b, np.c_[p[:, 0], np.full(len(p), height - r + (r + 0.0048) * np.cos(turn)), -p[:, 1]][::4], 0.0044, start, closed=True)


def brace(b, a, c, crown, start, radius=0.0098):
    """A thin cane that is bent into an arch between two legs."""
    q = np.linspace(0, 1, 33)[:, None]
    a, c = np.asarray(a), np.asarray(c)
    rod(b, a + (c - a) * q + np.sin(np.pi * q) ** 0.62 * (0, crown, 0), radius, start, sides=10)


def leg_joint(b, foot, top, height, radius=0.0166):
    d = unit(np.asarray(top) - np.asarray(foot))
    at = np.asarray(foot) + d * height
    wrap(b, at - d * 0.017, at + d * 0.017, radius)


def chair(kind, far=False):
    b = Piece(far)
    rng = np.random.default_rng(100 + kind)
    rest = lambda: REST + rng.uniform(0, 0.55)

    # The back. Its cane goes on down as the hind legs.
    line = frame_line()
    bottom = np.stack([np.linspace(line[-1, 0], line[0, 0], 60), np.full(60, line[0, 1])], 1)[1:-1]
    outline = Outline(np.concatenate([line, bottom]))
    place = lambda p, h: on_back(p[:, 0], p[:, 1], -h)
    weave(b, outline, FRAME_RADIUS + 0.001, SIDE, place, lambda i, j: ~zigzag(i, j, 22), (ACROSS, UP), 2.15, 10 + kind)
    end = np.array([[0.1255, SEAT - 0.02, 0.196], [0.142, 0.25, 0.222], [0.163, 0.0, 0.258]])
    upright = on_back(line[:, 0], line[:, 1], 0.0)
    hind = np.concatenate([end[::-1], upright[4:-4:6], end * (-1, 1, 1)])
    rod(b, curve(hind), lambda y: np.interp(y, [0.2, 0.55], [0.0145, FRAME_RADIUS]), FRAME + 0.07 * kind, BEHIND)
    b.tube("covered", on_back(bottom[::6, 0], bottom[::6, 1], 0.0), FRAME_RADIUS - 0.0005, 8)
    # On most chairs two cords hide the ends of the weave, on others one that is thicker.
    for turn, thick, start in ((2.35, 0.0060, 0.0), (3.2, 0.0034, 0.5)) if kind == 0 else ((2.24, 0.0044, 0.0), (2.83, 0.0044, 0.5)):
        r = FRAME_RADIUS + thick + 0.0008
        p = line + outward(line) * (r * np.sin(turn))
        cord(b, on_back(p[:, 0], p[:, 1], -r * np.cos(turn))[::3], thick, start + 0.13 * kind)

    # The arch that goes over the back and comes down in front of it to the sides of the seat.
    world = lambda p: on_back(p[:, 0], p[:, 1], p[:, 2], 0.0)
    rod(b, world(curve(mirrored(ARCH_HALF))), ARCH_RADIUS, ARCH[kind], UP_BACK, 16)
    # A second cane starts at each shoulder and goes along behind the arch.
    deep = PchipInterpolator(-ARCH_HALF[4:, 1], ARCH_HALF[4:, 2])
    wide = PchipInterpolator(-ARCH_HALF[4:, 1], ARCH_HALF[4:, 0])
    for side in (1, -1):
        y = np.array([0.02, -0.03, -0.097, -0.2, -0.3, -0.345])
        own = np.stack([wide(-y) - 0.010, y - 0.007, deep(-y) + 0.0185], 1)
        own = np.concatenate([[(0.156, 0.112, -0.010), (0.180, 0.066, -0.0145)], own]) * (side, 1, 1)
        second = curve(own)
        start = rest()
        rod(b, world(second), 0.0098, start, (side, 0, 0.4), 12)
        at = lambda y: world(np.stack([np.interp(-np.asarray(y), -second[:, 1], second[:, k]) for k in range(3)], -1))
        wrap(b, *at([0.047, 0.022]), 0.0112)
        nail(b, at([0.006])[0] + unit((side * 0.45, 0, 1)) * 0.0096, (side * 0.45, 0, 1))
        nail(b, at([-0.105])[0] + unit((side * 0.45, 0, 1)) * 0.0096, (side * 0.45, 0, 1))
        # A strip of the binding that ends between the canes.
        y = np.linspace(0.122, -0.030, 14)
        t = np.linspace(0, 1, 14)[:, None]
        out = unit(np.array([side * 0.75, 0.0, 0.0]) + BEHIND * 0.65)
        lie = at(y) + out * 0.0106
        lie[:4] += (on_back(side * np.array([0.150, 0.157, 0.163, 0.168]), y[:4], 0.0178) - lie[:4]) * np.array([1.0, 0.8, 0.5, 0.2])[:, None]
        width = np.cross(out, unit(np.gradient(lie, axis=0))) * 0.0048 * (1 - 0.75 * t)
        b.sheet("seat_cord", np.stack([lie - width, lie + out * 0.0014, lie + width], 1), np.stack(np.broadcast_arrays(np.array([0.1, 0.25, 0.4]), t * 0.05 + 0.3), 2))
        nail(b, at([-0.262])[0] + (side * 0.0096, 0, 0), (side, 0, 0), 0.004)

    seat(b, ring(0.188, 0.176, -0.018, 3.3), SEAT, 0.009, 30 + kind)

    front = [(np.array([s * 0.176, 0, -0.196]), np.array([s * 0.160, SEAT - 0.016, -0.166])) for s in (-1, 1)]
    rear = [(end[2] * (s, 1, 1), end[1] * (s, 1, 1)) for s in (-1, 1)]
    for foot, top in front:
        rod(b, [foot, top], 0.0148, rest(), (0, 0, -1), 14, straight=True)
    joints = []
    for foot, top in (*front, *rear):
        leg_joint(b, foot, top, 0.292)
        joints.append(foot + unit(top - foot) * 0.285)
    middle = np.mean(joints, axis=0)
    for i, j in ((0, 1), (2, 3), (0, 2), (1, 3)):
        a, c = joints[i], joints[j]
        inward = unit((middle - (a + c) / 2) * (1, 0, 1)) * 0.012
        brace(b, a + inward, c + inward, 0.142, rest())
    return plain(b)


def stool(kind, far=False):
    b = Piece(far)
    rng = np.random.default_rng(200 + kind)
    rest = lambda: REST + rng.uniform(0, 0.55)
    seat(b, ring(0.176, 0.176, 0.0, 2.0), SEAT, 0.007, 50 + kind)
    feet = [np.array([x * 0.142, 0, z * 0.142]) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    joints = []
    for foot in feet:
        top = foot * 0.84 + (0, SEAT - 0.016, 0)
        rod(b, [foot, top], 0.0165, rest(), foot, 14, straight=True)
        leg_joint(b, foot, top, 0.292, 0.0182)
        joints.append(foot + unit(top - foot) * 0.285)
    for i in range(4):
        a, c = joints[i], joints[(i + 1) % 4]
        inward = -unit((a + c) * (1, 0, 1)) * 0.012
        brace(b, a + inward, c + inward, 0.142, rest())
    # Two canes cross between the legs near the ground.
    for i, lift in ((0, 0.0), (1, 0.017)):
        q = np.linspace(0, 1, 9)[:, None]
        a, c = feet[i] * 0.95, feet[i + 2] * 0.95
        rod(b, a + (c - a) * q + (0, 0.135 + lift, 0) + np.sin(np.pi * q) * (0, 0.012, 0), 0.0085, rest(), sides=10)
    return plain(b)


def plain(b):
    """Canes that the weave covers take their color from one place of the picture."""
    for pos, nor, uv, tris in b.parts.pop("covered", []):
        b.add("rattan", pos, nor, np.stack([uv[:, 0] / 0.066, (REST + uv[:, 1] % 1.0) / ROD_LENGTH], 1), tris)
    return b


if __name__ == "__main__":
    for k in range(KINDS):
        x = chair(k)
        print("chair", k, x.triangles(), {m: sum(len(p[3]) for p in v) for m, v in x.parts.items()})
    print("stool", stool(0).triangles())
