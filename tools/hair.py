# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "pillow", "numpy", "scipy"]
# ///
"""Grows strands on heads: ribbons that begin at a surface with hair on it, run the way that hair does there, and take their colors
from its texture. The surface is that of a scan or of a figure that tools/people.py has made. tools/labels/people says where the hair
is, which way it runs and in which style it grows.

Run it with: uv run tools/hair.py [NAME ...]
It gives hair to the people in assets/people, assets/honore/people and assets/scans who have a style there, or to those with the names.
Without names it leaves out who has the hair of this very file already. The tools that make those people run it too.
"""
import concurrent.futures as futures
import hashlib
import json
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage, sparse
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

import people_labels
from pack import Gltf, load_gltf, picture, to_dds
from people_labels import Refused

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = hashlib.md5(pathlib.Path(__file__).read_bytes()).hexdigest()
DOWN = np.array([0.0, -1.0, 0.0])

# For people who are near, farther away, and far: which share of the strands there is, how much wider those are, and the
# share of the points along each one.
DETAILS = ((1.0, 1.0, 1.0), (0.3, 2.2, 0.7), (0.08, 5.5, 0.5))
# A strand's column in the picture with the colors of all strands, and how many are beside each other.
COLOR_ROWS, COLOR_COLUMNS = 8, 512
MOST_STRANDS = 12000
# The size in pixels to which pictures of which way hair runs are brought.
WAYS = 1024

# Meters. There are `dense` strands for each square meter of hair. `long` is at the top of the head and `short` at the sides
# and the nape. `lift` is how far strands get above the surface, `wide` is a ribbon's width and `locks` the distance between
# locks, to which strands are drawn by `clump`. `mess` turns locks out of the way that they are combed, in radians, and
# `uneven` is how much they differ in height. `loose` is the share of strands that leave the others, and `white` that of white
# ones. Hair that lies `flat` does so at the sides of the head, and around its `whorl`, which is a place, if it has one. Hair that
# `bends` hangs on more bones than that of the head. A sharp hairline has a small `edge`, and hair of another `color` keeps the light
# and dark that it has. `deep` is how much darker strands are that others lie on, and `under` how much darker the skin is below them.
# `over` is how far a strand goes on where the hair on the surface ends, and `stand` how fast it rises. There are at `most` so many strands.
STYLES = {
    "cropped": dict(flat=True, dense=108000, points=4, long=0.018, short=0.010, lift=0.010, wide=0.0013, locks=0.011, clump=0.35, mess=0.14, stand=0.75, uneven=0.3, loose=0.04),
    "short": dict(flat=True, dense=69000, points=7, long=0.050, short=0.028, lift=0.015, wide=0.0013, locks=0.019, clump=0.75, mess=0.15, stand=0.5, uneven=0.45, loose=0.04),
    "brushed": dict(flat=True, dense=73000, points=8, long=0.055, short=0.012, lift=0.026, wide=0.0013, locks=0.017, clump=0.86, mess=0.22, stand=0.6, uneven=0.6),
    "straight": dict(dense=28000, points=11, long=0.20, short=0.20, lift=0.012, wide=0.0014, locks=0.024, clump=0.9, mess=0.07, stand=0.25, uneven=0.6, loose=0.03, over=0.1, bends=True),
    "wavy": dict(dense=22000, points=14, long=0.16, short=0.16, lift=0.012, wide=0.0015, locks=0.022, clump=0.85, mess=0.08, stand=0.3, uneven=0.5, loose=0.03, wave=(0.004, 0.07), over=0.1, bends=True),
    "tied": dict(dense=60000, points=9, long=0.09, short=0.08, lift=0.005, wide=0.0013, locks=0.014, clump=0.8, mess=0.10, stand=0.15, uneven=0.8, loose=0.05, bends=True),
    "curly": dict(dense=40000, points=16, long=0.10, short=0.07, lift=0.040, wide=0.0013, locks=0.013, clump=0.85, mess=0.6, stand=0.8, uneven=0.5, wave=(0.007, 0.024)),
}
# What else a style can have.
MORE = ("color", "edge", "deep", "under", "over", "white", "most", "wave", "loose", "flat", "bends")


def style_of(said, where):
    """The style that somebody has, as one of STYLES and what differs from it."""
    said = dict(said)
    if (style := said.pop("style", None)) not in STYLES:
        raise Refused(f"{where}: the hair has the `style` {style!r}. The styles are {', '.join(STYLES)}")
    known = {*(k for x in STYLES.values() for k in x), *MORE}
    if wrong := [k for k in said if k not in known]:
        raise Refused(f"{where}: the hair has {', '.join(wrong)}, which nobody reads. It can have {', '.join(sorted(known))}")
    return style, said


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def flat(v, n):
    """What of a vector is along a surface."""
    return v - n * np.sum(v * n, -1, keepdims=True)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def spread_over(a, near, w):
    return np.einsum("ij,ij...->i...", w, a[near])


class Surface:
    """A surface as many points: `pos`, `nor`, `uv`, `from_`, the vertex that each one is nearest to, and how likely it is
    that there is `hair`. Meters, with y up. `img` has the colors, `hair` holds a number for each vertex, and `ways` are two pictures:
    how far to the right and how far down in the texture hair runs."""

    def __init__(self, pos, nor, uv, tris, img, hair, ways, rng, count=90000):
        self.img = img
        at = hair[tris].mean(1)
        e1, e2 = pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]]
        area = np.linalg.norm(np.cross(e1, e2), axis=1)
        # Where there is no hair, a few points are enough.
        chance = area * (0.15 + at)
        self.density = count / chance.sum()
        t = tris[(owner := rng.choice(len(tris), count, p=chance / chance.sum()))]
        r = rng.random((count, 2))
        r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r)
        b = np.column_stack([1 - r.sum(1), r])[..., None]
        self.pos, self.nor, self.uv, self.hair = ((v[t] * b).sum(1) for v in (pos, nor, uv, hair[:, None]))
        self.hair = self.hair[:, 0]
        self.area = float((area * at).sum() / 2)
        self.from_ = t[np.arange(count), b[..., 0].argmax(1)]
        self.tree = cKDTree(self.pos)
        # Folds and dents are finer than the way that hair falls.
        far, near = self.tree.query(self.pos, 24)
        self.nor = unit(spread_over(unit(self.nor), near, np.exp(-(far / 0.006) ** 2)))
        self.near = near
        # How dark it is between hairs. Light goes through light hair and fills the gaps.
        self.gaps = 1 - 0.65 * float(smooth(np.median(img[self.pixels()][self.hair > 0.8]) / 0.22))
        hairy = self.pos[self.hair > 0.5]
        self.top = np.percentile(hairy[:, 1], 99.7)
        self.fronts(owner, e1, e2, uv, tris)
        self.combed = self.flow(*ways)

    def fronts(self, owner, e1, e2, uv, tris):
        """What one step to the right and one down in the picture are on the surface, at each point."""
        d1, d2 = (uv[tris[owner, k]] - uv[tris[owner, 0]] for k in (1, 2))
        det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
        det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]
        a, b = e1[owner], e2[owner]
        self.right = (a * d2[:, 1:] - b * d1[:, 1:]) / det
        self.under = (b * d1[:, :1] - a * d2[:, :1]) / det

    def pixels(self, uv=None, img=None):
        h, w = (self.img if img is None else img).shape[:2]
        p = (self.uv if uv is None else uv) % 1
        return np.clip((p[:, 1] * h).astype(int), 0, h - 1), np.clip((p[:, 0] * w).astype(int), 0, w - 1)

    def flow(self, across, down):
        """Which way hair runs at each point."""
        at = self.pixels(img=across)
        d = unit(flat(self.right * across[at][:, None] + self.under * down[at][:, None], self.nor))
        # The pictures are coarse. Neighbors on the surface can be far apart in them.
        far = np.linalg.norm(self.pos[self.near] - self.pos[:, None], axis=2)
        return unit(flat(spread_over(d, self.near, np.exp(-((far / 0.004) ** 2)) * (self.hair[self.near] + 0.02)), self.nor))

    def around(self, p):
        """The surface near points: a point on it, its normal, and samples with their weights."""
        far, i = self.tree.query(p, 6)
        w = 1.0 / (far + 2e-4)
        w /= w.sum(1, keepdims=True)
        return spread_over(self.pos, i, w), unit(spread_over(self.nor, i, w)), i, w


def gathered(p, area, apart, rng):
    """Groups of points. Returns how many there are, the group of each point, and the point in the middle of each group.
    The middles are spread evenly."""
    groups = min(max(int(area / apart ** 2), 12), len(p) // 6)
    pool = p[(pick := rng.permutation(len(p))[: groups * 6])]
    chosen, away = [0], np.linalg.norm(pool - pool[0], axis=1)
    for _ in range(groups - 1):
        chosen.append(away.argmax())
        away = np.minimum(away, np.linalg.norm(pool - pool[chosen[-1]], axis=1))
    middle = pick[chosen]
    group = cKDTree(p[middle]).query(p + rng.normal(size=p.shape) * apart * 0.18)[1]
    group[middle] = np.arange(groups)
    return groups, group, middle


def groom(s, style, change, rng):
    x = STYLES[style] | change
    count, points = int(min(x["dense"] * s.area, x.get("most", MOST_STRANDS))), x["points"]
    # Hair gets thin, short and flat towards its edge, so that the hairline is no line.
    edge = x.get("edge", 0.5)
    w = smooth((s.hair - 0.55) / edge + 0.5)
    roots = rng.choice(len(w), count, replace=count > np.count_nonzero(w), p=w / w.sum())
    p, n = s.pos[roots] + unit(rng.normal(size=(count, 3))) * 0.0006, s.nor[roots]

    # Every strand follows the nearest one of a wisp, and wisps do the same in locks.
    guides, lock, lead = gathered(p, s.area, x["locks"], rng)
    wisps, wisp, tip = gathered(p, s.area, x["locks"] * 0.4, rng)
    lock = lock[tip][wisp]

    high = smooth((p[:, 1] - s.top + 0.085) / 0.06)
    length = x["short"] + (x["long"] - x["short"]) * high
    length = length * rng.uniform(0.78, 1.15, guides)[lock] * rng.uniform(0.8, 1.08, count)
    inside = smooth((s.hair[roots] - 0.65 + 0.5 * edge) / (1.1 * edge))
    length = length * (0.35 + 0.65 * inside)
    loose = rng.random(count) < x.get("loose", 0.08)
    layer = np.where(loose, rng.uniform(1.0, 2.2, count), (0.65 * rng.random(wisps)[wisp] + 0.35 * rng.random(count)) ** 0.7)
    lift = x["lift"] * layer * (1 + x["uneven"] * rng.uniform(-1, 1, guides)[lock]) * (0.3 + 0.7 * inside)
    if x.get("flat"):
        lift = lift * (0.4 + 0.6 * high)
    if "whorl" in x:
        # Hair turns around the whorl and lies flat there.
        whorl = smooth(1.2 - np.linalg.norm(p - np.array(x["whorl"]), axis=1) / 0.04)
        lift = lift * (1 - 0.6 * whorl)
    else:
        whorl = 0.0
    turn = whorl + rng.normal(0, x["mess"], guides)[lock] + rng.normal(0, x["mess"] * 0.4, wisps)[wisp] + rng.normal(0, x["mess"] * 0.3, count) + np.where(loose, rng.normal(0, min(0.4, 1.5 * x["mess"]), count), 0)
    curl = rng.uniform(0, 2 * np.pi, guides)[lock] + rng.normal(0, 0.35, count)

    def way_at(near, w, m):
        d = unit(flat(spread_over(s.combed, near, w), m))
        return d * np.cos(turn)[:, None] + np.cross(m, d) * np.sin(turn)[:, None]

    at, _, near, w = s.around(p)
    d = way_at(near, w, n)
    # Colors come from places with hair alone: a strand keeps its last one where it hangs over skin or cloth.
    paint = near[np.arange(count), s.hair[near].argmax(1)]
    out, normals, from_, paints = [p - n * 0.001], [n], [near[:, 0]], [paint]
    q, steps, gone, live = p.copy(), np.linspace(0, 1, points), np.zeros(count), np.ones(count)
    for k in range(1, points):
        dt = (steps[k] - steps[k - 1]) * length * live
        d = unit(flat(d * 0.55 + way_at(near, w, normals[-1]) * 0.45, normals[-1]))
        q = q + d * dt[:, None]
        at, m, near, w = s.around(q)
        # Past the end of the surface hair goes on straight and begins to fall.
        off = np.linalg.norm(flat(q - at, m), axis=1)
        gone = np.maximum(gone, smooth((off - 0.004) / 0.008))
        covered = np.where(gone > 0.5, 0, np.sum(s.hair[near] * w, 1))
        # It ends soon after the hair does.
        live = np.minimum(live, np.where(covered < 0.45, x.get("over", 0.3), 1.0))
        best = near[np.arange(count), s.hair[near].argmax(1)]
        paint = np.where(covered > 0.6, best, paint)
        m = unit(m * (1 - gone[:, None]) + normals[-1] * gone[:, None])
        d = unit(d + DOWN * 0.25 * gone[:, None])
        q = q - m * (np.clip(np.sum((q - at) * m, 1), -0.01, 0.003) * (1 - gone))[:, None]
        t = steps[k] * length
        rise = lift * (1 - np.exp(-t / np.maximum(lift, 1e-4) * x["stand"] * 1.6))
        r = q + m * rise[:, None]
        if "wave" in x:
            size, pitch = x["wave"]
            a = curl + 2 * np.pi * t / pitch
            r = r + (np.cross(d, m) * np.sin(a)[:, None] + m * np.cos(a)[:, None]) * (size * min(1.0, 2 * steps[k]))
        out.append(r)
        normals.append(m)
        from_.append(near[:, 0])
        paints.append(paint)
    line, normals, from_, paints = (np.stack(a, 1) for a in (out, normals, from_, paints))

    steps_ = smooth(steps * 1.3)[None, :, None]

    def drawn(line, middle, group, narrow, much):
        """The strands on their way to the one in the middle of their group. There they are `narrow` times as far apart."""
        to = line[middle][group]
        return line + (to + (line[:, :1] - to[:, :1]) * narrow - line) * (np.where(loose, 0.0, much)[:, None, None] * steps_)

    line = drawn(line, tip, wisp, 0.35, 0.8 * rng.uniform(0.7, 1.0, count))
    line = drawn(line, lead, lock, 0.3, x["clump"] * rng.uniform(0.75, 1.0, wisps)[wisp])
    away = line - line[lead][lock]
    # Hairs of a wisp shine as one. Each wisp leans its own way, so the light on hair breaks into streaks.
    along = unit(np.gradient(line, axis=1))
    lean = rng.normal(0, 0.13, wisps)[wisp][:, None, None] * normals + rng.normal(0, 0.10, wisps)[wisp][:, None, None] * np.cross(along, normals)
    ways = unit(along + (1.6 * along[tip][wisp] + 1.4 * lean) * np.where(loose, 0.0, 1.0)[:, None, None])
    # Each lock is round.
    normals = unit(normals + 0.55 * away / (0.3 * x["locks"]) * steps_ * np.where(loose, 0.0, x["clump"])[:, None, None])

    # Colors along each strand, a little uneven, darker under other hair and at the root.
    full = np.flatnonzero(s.hair > 0.8)
    paints = np.where(s.hair[paints] > 0.8, paints, full[cKDTree(s.pos[full]).query(s.pos[paints].reshape(-1, 3))[1]].reshape(paints.shape))
    img = s.img if s.img.shape[0] <= 1024 else ndimage.uniform_filter(s.img, (3, 3, 0))
    c = np.stack([img[s.pixels(s.uv[paints[:, k]])] for k in range(points)], 1)
    c = ndimage.uniform_filter1d(c, max(points // 3, 1), axis=1, mode="nearest")
    c = c * (rng.lognormal(0, 0.2, guides)[lock] * rng.lognormal(0, 0.15, wisps)[wisp] * rng.lognormal(0, 0.05, count))[:, None, None]
    c = np.where((rng.random(count) < x.get("white", 0.0))[:, None, None], 0.5 * c + 0.15, c)
    below = np.clip(1.0 - layer, 0, 1)[:, None] * (1 - 0.4 * steps)
    c = c * (1 - s.gaps * (x.get("deep", 0.4) * below + 0.4 * (1 - steps) ** 2))[..., None]

    # Neighbors in the picture of colors are neighbors on the head, since a picture seen from afar mixes them.
    order = np.lexsort((rng.random(count), lock))
    rank = rng.permutation(count)
    wide = x["wide"] * rng.uniform(0.75, 1.25, count) * np.where(loose, 0.6, 1.0)
    return dict(line=line[order], ways=ways[order], normals=normals[order], wide=wide[order], colors=c[order], roll=rng.uniform(-1.2, 1.2, count), from_=s.from_[from_][order], rank=rank)


def ribbons(strands, share, wider, fewer):
    """Two triangles for each piece of a strand, and one for its tip. Returns positions, normals, tangents, uv, the vertex of
    the surface that each vertex is nearest to, and triangles."""
    keep = np.flatnonzero(strands["rank"] < len(strands["rank"]) * share)
    line, ways, normals, from_ = (strands[k][keep] for k in ("line", "ways", "normals", "from_"))
    count, points = len(line), max(int(round(line.shape[1] * fewer)), 3)
    at = np.round(np.linspace(0, line.shape[1] - 1, points)).astype(int)
    line, ways, normals, from_ = line[:, at], ways[:, at], normals[:, at], from_[:, at]
    along = unit(np.gradient(line, axis=1))
    side = unit(np.cross(along, normals))
    roll = strands["roll"][keep, None, None]
    side = side * np.cos(roll) + np.cross(along, side) * np.sin(roll)
    t = np.linspace(0, 1, points)
    half = strands["wide"][keep, None] * wider * 0.5 * (1 - 0.75 * t ** 2.5)[None]
    pos = np.stack([line - side * half[..., None], line + side * half[..., None]], 2).reshape(count, -1, 3)
    pos[:, -1] = pos[:, -2] = line[:, -1]
    blocks = -(-len(strands["rank"]) // COLOR_COLUMNS)
    u = (keep % COLOR_COLUMNS + 0.5) / COLOR_COLUMNS
    v = (keep[:, None] // COLOR_COLUMNS + (0.5 + t * (COLOR_ROWS - 1)) / COLOR_ROWS) / blocks
    uv = np.stack([np.repeat(u[:, None], points, 1), v], 2)
    pair = lambda a: np.repeat(a, 2, 1).reshape(count * points * 2, -1)
    first = np.arange(points - 1) * 2
    quad = np.concatenate([np.column_stack([first, first + 1, first + 2]), np.column_stack([first + 1, first + 3, first + 2])[:-1]])
    tris = (np.arange(count)[:, None, None] * points * 2 + quad[None]).reshape(-1, 3)
    return pos.reshape(-1, 3), pair(normals), pair(ways), pair(uv), pair(from_[..., None])[:, 0], tris


def color_picture(strands):
    """A column of pixels for each strand, from its root down to its tip, in rows of blocks."""
    c = strands["colors"]
    at = np.linspace(0, c.shape[1] - 1, COLOR_ROWS)
    low = np.minimum(at.astype(int), c.shape[1] - 2)
    c = c[:, low] * (1 - (at - low))[None, :, None] + c[:, low + 1] * (at - low)[None, :, None]
    c = np.concatenate([c, np.repeat(c[-1:], -len(c) % COLOR_COLUMNS, 0)])
    c = c.reshape(-1, COLOR_COLUMNS, COLOR_ROWS, 3).transpose(0, 2, 1, 3).reshape(-1, COLOR_COLUMNS, 3)
    return Image.fromarray((np.clip(c, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))


def linear(img):
    return (np.asarray(img.convert("RGB")).astype(np.float32) / 255) ** 2.2


def cover(pos, nor, uv, tris, img, hair, painted, ways, style, change=None, seed=1, details=DETAILS, deep=None):
    """Hair for any surface with y up, in meters. `img` is its color texture, `uv` has its origin at the top left, `hair` says for each
    vertex from 0 to 1 whether there is hair, `painted` is a picture of that, `ways` which way it runs, as `Surface` has it, and
    `style` is one of STYLES, with values that `change` replaces. Returns a small texture with the colors of the strands; for each
    of `details` the positions, normals, tangents with four numbers, uv, triangles, and the vertex of the surface that each vertex
    moves with; and the color texture with the hair darker, as it is between strands. The material needs extras
    {"layer": "strands"}. Where `deep` is given, which is like `hair`, strands take their colors only from there."""
    rng, share = np.random.default_rng(seed), covered(img, uv, tris, hair, painted)
    if "color" in (change or {}):
        img = recolored(img, share, change["color"])
    own = img if deep is None else inner(img, covered(img, uv, tris, deep, painted))
    s = Surface(pos, nor, uv, tris, linear(own), hair, ways, rng)
    strands = groom(s, style, change or {}, rng)
    made = []
    for much in details:
        p, n, along, at, from_, t = ribbons(strands, *much)
        made.append((p, n, np.column_stack([along, np.ones(len(along))]), at, t, from_))
    return color_picture(strands), made, shaded(img, share, (change or {}).get("under", 0.72) * s.gaps)


# --- Figures


def hair_at(pos, uv, share):
    """How much hair there is at each vertex, out of a picture. Its edge gets a few millimeters wide on the side of the hair, so
    that skin which hair hangs in front of has none."""
    at = np.clip((uv % 1 * share.shape[0]).astype(int), 0, share.shape[0] - 1)
    own = share[at[:, 1], at[:, 0]]
    return np.minimum(own, own[cKDTree(pos).query(pos, 24)[1]].mean(1))


def image_of(g, material):
    """The entry of a material's color texture among the images."""
    index = g["materials"][material]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    return g["images"][g["textures"][index]["extensions"]["MSFT_texture_dds"]["source"]]


def layer_of(g, primitive):
    return g["materials"][primitive["material"]].get("extras", {}).get("layer")


def shave(g):
    """Takes grown hair off a figure again. Returns how many bytes of its buffer are its own, or None if it had no hair."""
    was = g["asset"].get("extras", {}).pop("bald", None)
    if was is None:
        return None
    if "strips" not in was:
        raise Refused(f"{g['nodes'][-1]['name']} got its hair from an older tools/hair.py, which cannot be taken off any more. Make the figure anew first")
    for m, strips in zip(g["meshes"], was["strips"]):
        m["primitives"] = [p for p in m["primitives"] if layer_of(g, p) != "strands"]
        for at, p in strips:
            m["primitives"].insert(at, p)
    image_of(g, was["material"])["uri"] = was["uri"]
    if "height" in was:
        g["skins"][0]["extras"]["height"] = was["height"]
    for k, n in was["counts"].items():
        del g[k][n:]
    return was["bytes"]


def put_on(g, data, path, part, cover_):
    """Adds the pictures and the material of grown hair to the file at `path`, for the primitive `part` that it is on. Returns
    the file to add the strands to. It says how to take the hair off again."""
    colors, scalp = cover_
    out = Gltf("tools/hair.py")
    out.g, out.data = g, bytearray(data)
    image = image_of(g, part["material"])
    counts = {k: len(g[k]) for k in ("accessors", "bufferViews", "materials", "textures", "images")}
    # Painted strips of hair make room.
    strips = [[[i, p] for i, p in enumerate(m["primitives"]) if layer_of(g, p) == "hair"] for m in g["meshes"]]
    for m in g["meshes"]:
        m["primitives"] = [p for p in m["primitives"] if layer_of(g, p) != "hair"]
    g["asset"].setdefault("extras", {})["bald"] = {"counts": counts, "material": part["material"], "uri": image["uri"], "bytes": len(data), "strips": strips, "version": VERSION}
    to_dds(scalp, path.parent / f"{path.stem}_scalp.dds", "bc7", True)
    to_dds(colors, path.parent / f"{path.stem}_strands.dds", "bc7", True)
    image["uri"] = f"{path.stem}_scalp.dds"
    g["images"].append({"uri": f"{path.stem}_strands.dds"})
    g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(g["images"]) - 1}}})
    look = {"baseColorTexture": {"index": len(g["textures"]) - 1}, "metallicFactor": 0.0, "roughnessFactor": 0.4}
    g["materials"].append({"name": f"{path.stem}_strands", "doubleSided": True, "extras": {"layer": "strands"}, "pbrMetallicRoughness": look})
    return out


def strands_of(out, level):
    """A primitive with the strands of one of the levels that `cover` made."""
    p, n, along, uv, t, _ = level
    return {
        "attributes": {
            "POSITION": out.floats(p, "VEC3", {"min": p.min(0).tolist(), "max": p.max(0).tolist()}),
            "NORMAL": out.floats(n, "VEC3"),
            "TANGENT": out.floats(along, "VEC4"),
            "TEXCOORD_0": out.floats(uv, "VEC2"),
        },
        "indices": out.add(t.astype(np.uint32).ravel(), "SCALAR", 5125),
        "material": len(out.g["materials"]) - 1,
    }


def hung(out, from_, part, read, bone):
    """The attributes that let strands move with one bone, or with the surface below them when there is none."""
    joints, weights = np.zeros((len(from_), 4), np.uint16), np.tile([1.0, 0, 0, 0], (len(from_), 1))
    if bone is None:
        joints, weights = (read(part["attributes"][k])[from_] for k in ("JOINTS_0", "WEIGHTS_0"))
    else:
        joints[:, 0] = bone
    return {"JOINTS_0": out.add(joints.astype(np.uint16), "VEC4", 5123), "WEIGHTS_0": out.floats(weights, "VEC4")}


def told_of(g, primitive):
    """The name that tools/labels/people has for the texture of a primitive that tools/people.py made."""
    return image_of(g, primitive["material"])["uri"].removesuffix("_color.dds")


def whorl_in(pos, there):
    """The place of the whorl, where the label picture has it, or nothing."""
    return {"whorl": pos[there].mean(0)} if there.any() else {}


def grow(path):
    """Gives the figure in a `.gltf` file its hair."""
    who = people_labels.Person(path.stem)
    style, change = style_of(who.said["hair"], people_labels.short(who.path))
    g, data, read = load_gltf(path)
    data = data[:shave(g)]
    names = [n["name"] for n in g["nodes"]]
    part = next(p for p in g["meshes"][1]["primitives"] if layer_of(g, p) == "head")
    pos, nor, uv = (read(part["attributes"][k]).astype(np.float64) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
    tris = read(part["indices"]).reshape(-1, 3).astype(np.int64)
    img = picture(path.parent / image_of(g, part["material"])["uri"]).convert("RGB")
    look = who.material(told_of(g, part))
    labels = who.labels(look["labels"])
    painted = labels.share(len(labels.at), part=(None, "whorl"), **{"is": "hair"})
    where = hair_at(pos, uv, painted)
    change |= whorl_in(pos, labels.which(part="whorl")[labels.of(uv)])
    colors, levels, scalp = cover(pos, nor, uv, tris, img, where, painted, people_labels.ways(who.folder / look["strands"], WAYS), style, change, sum(path.stem.encode()))
    out = put_on(g, data, path, part, (colors, scalp))
    # Hair makes somebody taller.
    said = g["skins"][0]["extras"]
    g["asset"]["extras"]["bald"]["height"] = said["height"]
    said["height"] = max(said["height"], round(float(levels[0][0][:, 1].max()), 4))
    for detail, level in enumerate(levels):
        strands = strands_of(out, level)
        strands["attributes"] |= hung(out, level[5], part, read, None if (STYLES[style] | change).get("bends", False) else names.index("Head"))
        g["meshes"][detail]["primitives"].append(strands)
    out.save(path)
    return f"{path.stem}: {style}, {[len(x[4]) for x in levels]} triangles"


def way_of_head(g, read, level):
    """The turn of a scan's head from facing z, as a matrix. When it has to stay `level`, that is only the turn to the side."""
    if "skins" not in g:
        # Scans that stand face -z.
        return np.diag([-1.0, 1.0, -1.0])
    skin = g["skins"][0]
    bone = [g["nodes"][j]["name"] for j in skin["joints"]].index("Head")
    x, y, _ = np.linalg.inv(read(skin["inverseBindMatrices"]).reshape(-1, 4, 4)[bone].T.astype(np.float64))[:3, :3].T
    # The bone's x goes up through a head that leans 9 degrees back from it, and its y to the front.
    lean = np.radians(9.0)
    up, front = (DOWN * -1, y) if level else (x * np.cos(lean) - y * np.sin(lean), y)
    front = unit(front - up * (front @ up))
    return np.column_stack([np.cross(up, front), up, front])


def inward(share, pos, tris, wide=0.008):
    """How deep each vertex of a scan is in its hair, from 0 at the edge to 1 at `wide` meters from it."""
    _, one = np.unique(pos.round(6), axis=0, return_inverse=True)
    e = one.ravel()[np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])]
    long, count = np.linalg.norm(pos[tris] - pos[tris[:, [1, 2, 0]]], axis=2).T.ravel(), one.max() + 1
    bare = np.unique(one.ravel()[share < 0.5])
    far = dijkstra(sparse.csr_matrix((np.maximum(long, 1e-9), e.T), (count, count)), False, bare, min_only=True)
    return share * np.clip(far[one.ravel()] / wide, 0, 1)


def grow_scan(path):
    """Gives a scan its hair. In the picture mask.png beside it, green is where there is hair, red which way it runs, as in the pictures of
    tools/labels/people, and blue where its whorl is."""
    g, data, read = load_gltf(path)
    data = data[:shave(g)]
    part = g["meshes"][0]["primitives"][0]
    who, said = people_labels.figures()[path.stem]
    style, change = style_of(said["hair"], people_labels.short(who.path))
    bends = (STYLES[style] | change).get("bends", False)
    turn = way_of_head(g, read, bends)
    pos, nor, uv = (read(part["attributes"][k]).astype(np.float64) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
    red, green, blue = np.moveaxis(np.asarray(Image.open(path.parent / "mask.png").convert("RGB")), 2, 0)
    ways = np.cos(red * (np.pi / 128)), np.sin(red * (np.pi / 128))
    green = ndimage.uniform_filter(green / 255.0, 2 * (green.shape[0] // 1024) + 1)
    at = np.clip((uv % 1 * green.shape[::-1]).astype(int), 0, np.array(green.shape[::-1]) - 1)
    change |= whorl_in(pos @ turn, blue[at[:, 1], at[:, 0]] > 127)
    tris = read(part["indices"]).reshape(-1, 3).astype(np.int64)
    where = green[at[:, 1], at[:, 0]]
    img = picture(path.parent / image_of(g, part["material"])["uri"]).convert("RGB")
    # A scan without a skeleton is some way off, and has one mesh for all distances.
    details = DETAILS if "skins" in g else DETAILS[1:2]
    # Skin shows through thin hair at an edge, and what is beside hair has colored it.
    colors, levels, scalp = cover(pos @ turn, nor @ turn, uv, tris, img, where, green, ways, style, change, sum(path.stem.encode()), details, inward(where, pos, tris))
    out = put_on(g, data, path, part, (colors, scalp))
    for mesh, (p, n, along, *more) in zip(g["meshes"], levels):
        strands = strands_of(out, (p @ turn.T, n @ turn.T, np.column_stack([along[:, :3] @ turn.T, along[:, 3]]), *more))
        if "skins" in g:
            strands["attributes"] |= hung(out, more[-1], part, read, None if bends else [n["name"] for n in g["nodes"]].index("Head"))
        mesh["primitives"].append(strands)
    out.save(path)
    return f"{path.stem}: {style}, {[len(x[4]) for x in levels]} triangles"


def covered(img, uv, tris, hair, painted):
    """How much hair there is at each point of a picture, and none where none is `painted`."""
    size = 1024
    out = Image.new("L", (size, size))
    pen = ImageDraw.Draw(out)
    tris = tris[hair[tris].mean(1) > 0.35]
    corners = (uv[tris] - np.floor(uv[tris].min(1, keepdims=True))) * size
    for points, h in zip(corners, smooth(hair[tris].mean(1) * 1.6 - 0.6)):
        pen.polygon([tuple(p) for p in points], fill=int(h * 255))
    edge = Image.fromarray(ndimage.gaussian_filter(np.asarray(painted, np.float32), len(painted) / 500)).resize(img.size, Image.BILINEAR)
    return np.asarray(out.resize(img.size, Image.BILINEAR))[..., None] / np.float32(255) * np.clip(np.asarray(edge) * 2 - 1, 0, 1)[..., None]


def inner(img, share):
    """The picture with the color of the nearest point that is most of all hair, at every point."""
    near = ndimage.distance_transform_edt(share[..., 0] < 0.9 * share.max(), return_distances=False, return_indices=True)
    return Image.fromarray(np.asarray(img.convert("RGB"))[near[0], near[1]])


def shaded(img, share, much):
    """A color texture with the hair, of which each point has a `share`, darker by `much`, as it is between strands."""
    return Image.fromarray((np.asarray(img.convert("RGB")) * (1 - much * share)).astype(np.uint8))


def recolored(img, share, color):
    """A color texture whose hair has another color, with less than all of the light and dark that it had."""
    light = (np.asarray(img.convert("RGB")) / np.float32(255)) ** 2.2
    lum = light.mean(2, keepdims=True)
    own = np.clip(lum / np.median(lum[share > 0.9]), 0.25, 3.0) ** 0.8
    light = light * (1 - share) + share * own * np.float32(color)
    return Image.fromarray((np.clip(light, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))


def is_new(path):
    """Whether a figure has the hair that this file grows now."""
    return json.loads(path.read_text())["asset"].get("extras", {}).get("bald", {}).get("version") == VERSION


def main(names=(), folders=("people", "honore/people", "scans")):
    with futures.ProcessPoolExecutor(3) as pool:
        jobs = []
        for folder in folders:
            make, haired = (grow, people_labels.those_with("hair")) if folder == "people" else (grow_scan, [n for n, (_, x) in people_labels.figures().items() if "hair" in x])
            paths = [ROOT / "assets" / folder / n / f"{n}.gltf" for n in haired if n in (names or haired)]
            jobs += [pool.submit(make, f) for f in paths if f.exists() and (names or not is_new(f))]
        for job in jobs:
            print(job.result(), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
