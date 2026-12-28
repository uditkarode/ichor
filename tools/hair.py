# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "pillow", "numpy", "scipy"]
# ///
"""Grows strands on heads: ribbons that begin at a surface with hair on it, run the way that its texture shows, and take
their colors from it. The surface is that of a scan or of a figure that tools/people.py has made.

Run it with: uv run tools/hair.py [NAME ...]
It gives hair to the people in assets/people, assets/honore/people and assets/scans, or to those with the names. Without
names it leaves out who has the hair of this very file already. The tools that make those people run it too.
"""
import concurrent.futures as futures
import hashlib
import json
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree

from pack import Gltf, load_gltf, picture, to_dds

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION = hashlib.md5(pathlib.Path(__file__).read_bytes()).hexdigest()
DOWN = np.array([0.0, -1.0, 0.0])

# For people who are near, farther away, and far: which share of the strands there is, how much wider those are, and the
# share of the points along each one.
DETAILS = ((1.0, 1.0, 1.0), (0.3, 2.2, 0.7), (0.08, 5.5, 0.5))
# A strand's column in the picture with the colors of all strands, and how many are beside each other.
COLOR_ROWS, COLOR_COLUMNS = 8, 512
MOST_STRANDS = 12000

# Meters. There are `dense` strands for each square meter of hair. `long` is at the top of the head and `short` at the sides
# and the nape. `lift` is how far strands get above the surface, `wide` is a ribbon's width and `locks` the distance between
# locks, to which strands are drawn by `clump`. `mess` turns locks out of the way that they are combed, in radians, and
# `uneven` is how much they differ in height. `follow` says how much the texture counts for that way, beside a guess from the
# shape. `loose` is the share of strands that leave the others, and `white` that of white ones. `back` is how far long hair is
# combed out of the face. At 0.3 it falls into it, as a fringe does. Hair that `bends` hangs on more bones than that of the
# head. A sharp hairline has a small `edge`, and hair of another `color` keeps the light and dark that it has.
# `deep` is how much darker strands are that others lie on, and `under` how much darker the skin is below them. There are at
# `most` so many strands.
STYLES = {
    "cropped": dict(way="whorl", dense=108000, points=4, long=0.018, short=0.010, lift=0.010, wide=0.0013, locks=0.011, clump=0.35, mess=0.14, stand=0.75, uneven=0.3, loose=0.04),
    "short": dict(way="whorl", dense=69000, points=7, long=0.050, short=0.028, lift=0.015, wide=0.0013, locks=0.019, clump=0.75, mess=0.15, stand=0.5, uneven=0.45, loose=0.04),
    "brushed": dict(way="back", dense=73000, points=8, long=0.055, short=0.012, lift=0.026, wide=0.0013, locks=0.017, clump=0.86, mess=0.22, stand=0.6, uneven=0.6),
    "straight": dict(way="down", dense=28000, points=11, long=0.20, short=0.20, lift=0.012, wide=0.0014, locks=0.024, clump=0.9, mess=0.07, stand=0.25, uneven=0.6, loose=0.03, back=2.0, over=0.1, bends=True),
    "wavy": dict(way="down", dense=22000, points=14, long=0.16, short=0.16, lift=0.012, wide=0.0015, locks=0.022, clump=0.85, mess=0.08, stand=0.3, uneven=0.5, loose=0.03, wave=(0.004, 0.07), back=2.0, over=0.1, bends=True),
    "tied": dict(way="tie", dense=60000, points=9, long=0.09, short=0.08, lift=0.005, wide=0.0013, locks=0.014, clump=0.8, mess=0.10, stand=0.15, uneven=0.8, loose=0.05, bends=True),
    "curly": dict(way="out", dense=40000, points=16, long=0.10, short=0.07, lift=0.040, wide=0.0013, locks=0.013, clump=0.85, mess=0.6, stand=0.8, uneven=0.5, wave=(0.007, 0.024)),
}
# Whose hair is how, by the name of the figure. Whoever is not named here has none, or a hat over it.
PEOPLE = {
    "Male_Adult_02": ("short", dict(way="back", mess=0.25)),
    "Male_Adult_04": ("curly", dict(long=0.05, short=0.03, lift=0.022, wave=(0.004, 0.014))),
    "Male_Adult_05": ("cropped", dict(way="back", long=0.030, short=0.010, lift=0.016)),
    "Male_Adult_09": ("tied", dict(tie=-0.05)),
    "Male_Adult_12": ("cropped", dict(long=0.007, short=0.006, lift=0.005)),
    "Male_Adult_14": ("cropped", {}),
    "Male_Adult_16": ("cropped", dict(long=0.022, short=0.010, lift=0.012)),
    "Female_Adult_01": ("tied", {}),
    "Female_Adult_02": ("tied", {}),
    "Female_Adult_07": ("tied", {}),
    "Female_Adult_08": ("straight", dict(back=0.35)),
    "Female_Adult_15": ("wavy", dict(wave=(0.004, 0.08))),
    "Female_Adult_17": ("tied", {}),
    "Business_Female_02": ("straight", dict(long=0.13, short=0.13, back=0.35)),
    "Chef_Female_01": ("straight", dict(long=0.09, short=0.09, back=0.35, hat=True)),
}
# The same for scans.
SCANS = {
    "HSR0015-Body-009": ("wavy", dict(back=0.35)),
    "HSR0023-Body-017": ("cropped", dict(way="back", long=0.026, short=0.012)),
    "HSR0027-Body-025": ("straight", dict(long=0.12, short=0.10, back=0.35)),
    "HSR0028-Body-010": ("straight", dict(back=0.35)),
    "HSR0040-Body-012": ("short", dict(long=0.035, short=0.015, color=(0.060, 0.040, 0.028))),
    "HSR0081-Body-004": ("wavy", dict(back=0.35)),
    "HSR0102-Body-019": ("curly", dict(long=0.07, short=0.07, lift=0.02)),
    "HSR0112-Body-062": ("short", {}),
    "Female_Scan_black": ("straight", {}),
    "Female_Scan_blond": ("short", dict(color=(0.300, 0.195, 0.115))),
    "Female_Scan_bun": ("wavy", {}),
    "Female_Scan_green": ("wavy", dict(wave=(0.002, 0.10), color=(0.062, 0.038, 0.026))),
    "Female_Scan_hat": ("straight", dict(back=0.35)),
    "Female_Scan_lady": ("short", dict(color=(0.085, 0.048, 0.030))),
    "Female_Scan_long": ("straight", dict(color=(0.240, 0.145, 0.078))),
    "Female_Scan_specs": ("curly", dict(long=0.09, short=0.09, lift=0.018, bends=True)),
    "Female_Scan_tail": ("curly", dict(long=0.09, short=0.09, lift=0.018, bends=True)),
    "Female_Scan_tank": ("straight", dict(long=0.14, short=0.14, back=0.35, color=(0.230, 0.115, 0.055))),
    "Female_Scan_walks_coat": ("wavy", dict(dense=8000, wide=0.0026, points=10, back=0.35)),
    "Female_Scan_walks_curls": ("straight", dict(dense=10000, wide=0.0024, long=0.10, short=0.14, back=0.35)),
    "Female_Scan_walks_suit": ("short", dict(dense=25000, wide=0.0021)),
    "Male_Scan_back": ("cropped", dict(way="back", long=0.030, short=0.012, color=(0.080, 0.050, 0.033))),
    "Male_Scan_gray": ("cropped", dict(way="back", long=0.030, short=0.012)),
    "Male_Scan_puffer": ("cropped", dict(way="back", long=0.030, short=0.012)),
    "Male_Scan_walks_sweater": ("cropped", dict(dense=40000, wide=0.0021, way="back", long=0.030, short=0.012, color=(0.060, 0.040, 0.028))),
    "Male_Scan_shirt": ("brushed", dict(dense=105000, long=0.038, short=0.013, lift=0.010, under=0.4, locks=0.012, clump=0.4, mess=0.06, uneven=0.2, loose=0.03, follow=0.25, edge=0.25, deep=0.2, color=(0.095, 0.046, 0.025))),
}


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
    that there is `hair`. Meters, with y up. `picture` has the colors, and `hair` holds a number for each vertex."""

    def __init__(self, pos, nor, uv, tris, img, hair, rng, count=90000):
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
        # The same over a wider area, and the way from the edge of the hair into it.
        self.deep = self.hair
        for _ in range(12):
            self.deep = self.deep[near].mean(1)
        self.inward = flat(np.einsum("ij,ijk->ik", self.deep[near] - self.deep[:, None], self.pos[near] - self.pos[:, None]), self.nor)
        for _ in range(6):
            self.inward = self.inward[near].mean(1)
        self.inward = unit(self.inward) * smooth((0.95 - self.deep) / 0.3)[:, None]
        # How dark it is between hairs. Light goes through light hair and fills the gaps.
        self.gaps = 1 - 0.65 * float(smooth(np.median(img[self.pixels()][self.hair > 0.8]) / 0.22))
        hairy = self.pos[self.hair > 0.5]
        self.top = np.percentile(hairy[:, 1], 99.7)
        crown = hairy[hairy[:, 1] > self.top - 0.09]
        self.middle = np.array([np.median(crown[:, 0]), self.top - 0.10, np.median(crown[:, 2])])
        self.fronts(owner, e1, e2, uv, tris)

    def fronts(self, owner, e1, e2, uv, tris):
        """What one step to the right and one down in the picture are on the surface, at each point."""
        d1, d2 = (uv[tris[owner, k]] - uv[tris[owner, 0]] for k in (1, 2))
        det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
        det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]
        a, b = e1[owner], e2[owner]
        self.right = (a * d2[:, 1:] - b * d1[:, 1:]) / det
        self.under = (b * d1[:, :1] - a * d2[:, :1]) / det

    def pixels(self, uv=None):
        h, w = self.img.shape[:2]
        p = (self.uv if uv is None else uv) % 1
        return np.clip((p[:, 1] * h).astype(int), 0, h - 1), np.clip((p[:, 0] * w).astype(int), 0, w - 1)

    def flow(self, guess, follow):
        """Which way hair runs at each point. Brightness changes across strands, so its gradients on the surface give the
        axis, and `guess` tells its two ends apart and helps where the texture says little."""
        lum = np.log(self.img.mean(2) + 0.01).astype(np.float32)
        lum -= ndimage.gaussian_filter(lum, 5.0)
        gy, gx = ndimage.gaussian_filter1d(lum, 1.2, axis=0, order=1), ndimage.gaussian_filter1d(lum, 1.2, axis=1, order=1)
        xx, yy, xy = (ndimage.gaussian_filter(a, 2.5) for a in (gx * gx, gy * gy, gx * gy))
        at = self.pixels()
        h, w = self.img.shape[:2]
        # The gradient on the surface: g = J (J' J)^-1 (gx, gy), for the steps to the right and down as the columns of J.
        r, u = self.right / w, self.under / h
        rr, uu, ru = np.sum(r * r, 1), np.sum(u * u, 1), np.sum(r * u, 1)
        det = np.maximum(rr * uu - ru * ru, 1e-30)[:, None]
        a, b = (r * uu[:, None] - u * ru[:, None]) / det, (u * rr[:, None] - r * ru[:, None]) / det
        outer = lambda p, q: p[:, :, None] * q[:, None, :]
        m = lambda s: s[at].astype(np.float64)[:, None, None]
        across = outer(a, a) * m(xx) + outer(b, b) * m(yy) + (outer(a, b) + outer(b, a)) * m(xy)
        size = np.trace(across, axis1=1, axis2=2)
        across /= np.maximum(size, np.percentile(size, 20) + 1e-12)[:, None, None]
        # The axis is the way along the surface that brightness changes least in.
        far = np.linalg.norm(self.pos[self.near] - self.pos[:, None], axis=2)
        for _ in range(2):
            across = spread_over(across, self.near, np.exp(-(far / 0.007) ** 2) * (self.hair[self.near] + 0.02))
            across /= np.maximum(np.trace(across, axis1=1, axis2=2), 1e-12)[:, None, None]
        other = np.cross(self.nor, guess)
        # The edge itself is a change of brightness that has no bearing on which way hair runs.
        follow = follow * smooth((self.deep - 0.55) / 0.35)[:, None, None]
        across = across * follow + outer(other, other) * (1 - follow) + outer(self.nor, self.nor) * 4.0
        _, axes = np.linalg.eigh(across)
        d = axes[:, :, 0]
        d = d * np.where(np.sum(d * guess, 1) < 0, -1.0, 1.0)[:, None]
        for _ in range(25):
            others = spread_over(d, self.near, self.hair[self.near] + 0.02) + guess * 0.25
            d = d * np.where(np.sum(d * others, 1) < 0, -1.0, 1.0)[:, None]
        return unit(flat(d, self.nor))

    def around(self, p):
        """The surface near points: a point on it, its normal, and samples with their weights."""
        far, i = self.tree.query(p, 6)
        w = 1.0 / (far + 2e-4)
        w /= w.sum(1, keepdims=True)
        return spread_over(self.pos, i, w), unit(spread_over(self.nor, i, w)), i, w


def whorl_of(s, x):
    return x.get("whorl", s.middle + (0.012, 0.085, -0.055))


def guess_way(s, way, x):
    """Which way hair is combed, from the shape of the head alone."""
    p, n = s.pos, s.nor
    r = p - s.middle
    high = smooth((p[:, 1] - s.top + 0.07) / 0.06)[:, None]
    if way == "whorl":
        d = unit(flat(p - whorl_of(s, x), n)) + 0.35 * DOWN
    elif way == "back":
        d = np.array([0.10, 0.0, -1.0]) * (0.35 + high) + DOWN * (1 - high) * smooth((0.05 - r[:, 2:]) / 0.12 + 0.15) * 1.3
    elif way == "down":
        side = np.where(r[:, :1] > x.get("part", 0.0), 1.0, -1.0)
        face = smooth((r[:, 2:] + 0.02) / 0.03) * smooth((p[:, 1:2] - s.top + 0.17) / 0.04)
        d = DOWN + high * side * (1.0, 0, 0) + high * (0, 0, -x["back"]) + 1.5 * max(x["back"] - 0.35, 0) * face * s.inward
    elif way == "tie":
        # To the place where it is tied together, and down from there.
        tie = s.middle + (0, x.get("tie", 0.03), -0.115)
        behind = smooth((tie[2] + 0.015 - p[:, 2:]) / 0.015)
        d = unit(flat(tie - p, n)) * (1 - behind) + DOWN * behind
    else:
        d = unit(r) * 0.6 + 0.5 * DOWN
    return unit(flat(d, n))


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
    combed = s.flow(guess_way(s, x["way"], x), x.get("follow", 0.85))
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
    if x["way"] in ("whorl", "back"):
        lift = lift * (0.4 + 0.6 * high)
    if x["way"] == "whorl":
        # Hair turns around the whorl and lies flat there.
        whorl = smooth(1.2 - np.linalg.norm(p - whorl_of(s, x), axis=1) / 0.04)
        lift = lift * (1 - 0.6 * whorl)
    else:
        whorl = 0.0
    turn = whorl + rng.normal(0, x["mess"], guides)[lock] + rng.normal(0, x["mess"] * 0.4, wisps)[wisp] + rng.normal(0, x["mess"] * 0.3, count) + np.where(loose, rng.normal(0, min(0.4, 1.5 * x["mess"]), count), 0)
    curl = rng.uniform(0, 2 * np.pi, guides)[lock] + rng.normal(0, 0.35, count)

    def way_at(near, w, m):
        d = unit(flat(spread_over(combed, near, w), m))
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


def cover(pos, nor, uv, tris, img, hair, style, change=None, seed=1, details=DETAILS, skin=None):
    """Hair for any surface with y up whose face looks along +z, in meters. `img` is its color texture, `uv` has its origin at
    the top left, `hair` says for each vertex from 0 to 1 whether there is hair, and `style` is one of STYLES, with values that
    `change` replaces. Returns a small texture with the colors of the strands; for each of `details` the positions, normals,
    tangents with four numbers, uv, triangles, and the vertex of the surface that each vertex moves with; and the color
    texture, or the one that is given as `skin`, with the hair darker, as it is between strands. The material needs extras
    {"layer": "strands"}."""
    rng = np.random.default_rng(seed)
    if "color" in (change or {}):
        img = recolored(img, uv, tris, hair, change["color"])
    s = Surface(pos, nor, uv, tris, linear(img), hair, rng)
    strands = groom(s, style, change or {}, rng)
    made = []
    for much in details:
        p, n, along, at, from_, t = ribbons(strands, *much)
        made.append((p, n, np.column_stack([along, np.ones(len(along))]), at, t, from_))
    return color_picture(strands), made, shaded(skin or img, uv, tris, hair, (change or {}).get("under", 0.72) * s.gaps)


# --- Figures


def learn(features, hair, skin):
    """How much more like the samples of `hair` than like those of `skin` everything is, from -1 to 1 between their middles.
    After Fisher 1936."""
    a, b = features[hair], features[skin]
    away = np.linalg.norm(a - np.median(a, 0), axis=1)
    a = a[away <= np.percentile(away, 80)]
    ma, mb = np.median(a, 0), np.median(b, 0)
    way = np.linalg.solve(np.cov(a.T) + np.cov(b.T) + np.eye(len(ma)) * 0.02, ma - mb)
    return (features - (ma + mb) / 2) @ way / max(abs((ma - mb) @ way) / 2, 1e-6)


def painted(img, size=1024):
    """What hair and skin differ in, for each pixel of a texture: color, and how uneven it is."""
    lin = linear(img.resize((size, size), Image.LANCZOS))
    lum = np.log(lin.mean(2) + 0.01)
    fine = np.sqrt(ndimage.gaussian_filter((lum - ndimage.gaussian_filter(lum, 3)) ** 2, 5))
    return np.dstack([np.log(ndimage.gaussian_filter(lin, (3, 3, 0)) + 0.01), np.log(fine + 0.02) * 0.7])


def hair_of_figure(pos, uv, img, eye, hat=False, reach=0.0):
    """Where there is hair on the head of a figure from Rocketbox, for each vertex. The crown and the face show how hair and
    skin are painted on this person. More of what is between the two is hair with a larger `reach`."""
    f = painted(img)
    at = np.clip((uv % 1 * f.shape[0]).astype(int), 0, f.shape[0] - 1)
    f = f[at[:, 1], at[:, 0]]
    p = pos - eye
    skull = pos[(p[:, 1] > 0) & (np.abs(p[:, 0]) < 0.09)]
    top, middle = skull[:, 1].max(), (np.percentile(skull[:, 2], 1) + eye[2] + 0.02) / 2
    back = pos[:, 2] - middle
    crown = (pos[:, 1] > top - 0.06) & (back < -0.01) | (p[:, 1] > 0.02) & (p[:, 1] < 0.08) & (back < -0.06)
    face = (np.abs(p[:, 0]) < 0.06) & (p[:, 1] < 0.03) & (p[:, 1] > -0.07) & (p[:, 2] > -0.02) & (np.abs(p[:, 1] + 0.055) > 0.015)
    if hat:
        crown = (p[:, 1] < -0.02) & (p[:, 1] > -0.09) & (back < -0.02)
    far = learn(f, crown, face)
    if hat:
        far = np.where((f[:, :3].mean(1) > np.median(f[crown, :3].mean(1)) + 1.2) | (p[:, 1] > 0.05), -1.5, far)
    # Brows, lips and beards are in front of the ears and below the forehead, and the throat is bare.
    front = smooth((p[:, 2] + 0.045) / 0.02) * smooth((0.045 - p[:, 1]) / 0.02) * smooth((0.075 - np.abs(p[:, 0])) / 0.01)
    ears = (np.abs(p[:, 0]) > 0.062) & (np.abs(p[:, 1] + 0.02) < 0.045) & (np.abs(back - 0.01) < 0.028)
    neck = (p[:, 1] < -0.09) & (np.abs(p[:, 0]) < 0.06) & (back > 0.0)
    far = np.clip(far, -1.5, 1.5) - 3 * front - 0.8 * ears - 3 * neck
    _, near = cKDTree(pos).query(pos, 24)
    return smooth(far[near].mean(1) * 1.5 + 0.5 + reach)


def image_of(g, material):
    """The entry of a material's color texture among the images."""
    index = g["materials"][material]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    return g["images"][g["textures"][index]["extensions"]["MSFT_texture_dds"]["source"]]


def layer_of(g, primitive):
    return g["materials"][primitive["material"]].get("extras", {}).get("layer")


def shave(g):
    """Takes grown hair off a figure again. Returns how many bytes of its buffer are its own, or None if it had no hair."""
    was = g["asset"].pop("extras", {}).get("bald")
    if was is None:
        return None
    for m in g["meshes"]:
        m["primitives"] = [p for p in m["primitives"] if layer_of(g, p) != "strands"]
        for p in m["primitives"]:
            if "all" in p.get("extras", {}):
                p["indices"] = p.pop("extras")["all"]
    image_of(g, was["material"])["uri"] = was["uri"]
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
    g["asset"]["extras"] = {"bald": {"counts": counts, "material": part["material"], "uri": image["uri"], "bytes": len(data), "version": VERSION}}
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


def grow(path):
    """Gives the figure in a `.gltf` file its hair."""
    g, data, read = load_gltf(path)
    data = data[:shave(g)]
    names = [n["name"] for n in g["nodes"]]
    rest = np.linalg.inv(read(g["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(np.float64))
    eyes = np.array([rest[names.index(n), :3, 3] for n in ("LEye", "REye")])
    part = next(p for p in g["meshes"][1]["primitives"] if layer_of(g, p) == "head")
    pos, nor, uv = (read(part["attributes"][k]).astype(np.float64) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
    tris = read(part["indices"]).reshape(-1, 3).astype(np.int64)
    img = picture(path.parent / image_of(g, part["material"])["uri"]).convert("RGB")
    style, change = PEOPLE[path.stem]
    where = hair_of_figure(pos, uv, img, eyes.mean(0), change.get("hat", False), change.get("reach", 0.0))
    colors, levels, scalp = cover(pos, nor, uv, tris, img, where, style, change, sum(path.stem.encode()))
    out = put_on(g, data, path, part, (colors, scalp))
    for detail, level in enumerate(levels):
        strands = strands_of(out, level)
        strands["attributes"] |= hung(out, level[5], part, read, None if (STYLES[style] | change).get("bends", False) else names.index("Head"))
        g["meshes"][detail]["primitives"].append(strands)
        # Painted strips make room, apart from lashes and glasses.
        for q in g["meshes"][detail]["primitives"]:
            if layer_of(g, q) != "hair" or "glasses" in image_of(g, q["material"])["uri"]:
                continue
            old = read(q["indices"]).reshape(-1, 3)
            middle = read(q["attributes"]["POSITION"])[old].mean(1)
            lash = (np.linalg.norm(middle[:, None] - eyes[None], axis=2).min(1) < 0.034) & (middle[:, 2] > eyes[0, 2])
            # A mesh needs at least one triangle.
            lash[0] |= not lash.any()
            q["extras"] = {"all": q["indices"]}
            q["indices"] = out.add(old[lash].astype(np.uint32).ravel(), "SCALAR", 5125)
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


def grow_scan(path):
    """Gives a scan its hair, where the picture mask.png beside it is green."""
    g, data, read = load_gltf(path)
    data = data[:shave(g)]
    part = g["meshes"][0]["primitives"][0]
    style, change = SCANS[path.stem]
    bends = (STYLES[style] | change).get("bends", False)
    turn = way_of_head(g, read, bends)
    pos, nor, uv = (read(part["attributes"][k]).astype(np.float64) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
    green = np.asarray(Image.open(path.parent / "mask.png").convert("RGB"))[..., 1] / 255.0
    green = ndimage.uniform_filter(green, 2 * (green.shape[0] // 1024) + 1)
    at = np.clip((uv % 1 * green.shape[::-1]).astype(int), 0, np.array(green.shape[::-1]) - 1)
    img = picture(path.parent / image_of(g, part["material"])["uri"]).convert("RGB")
    # A scan without a skeleton is some way off, and has one mesh for all distances.
    details = DETAILS if "skins" in g else DETAILS[1:2]
    colors, levels, scalp = cover(pos @ turn, nor @ turn, uv, read(part["indices"]).reshape(-1, 3).astype(np.int64), img, green[at[:, 1], at[:, 0]], style, change, sum(path.stem.encode()), details)
    out = put_on(g, data, path, part, (colors, scalp))
    for mesh, (p, n, along, *more) in zip(g["meshes"], levels):
        strands = strands_of(out, (p @ turn.T, n @ turn.T, np.column_stack([along[:, :3] @ turn.T, along[:, 3]]), *more))
        if "skins" in g:
            strands["attributes"] |= hung(out, more[-1], part, read, None if bends else [n["name"] for n in g["nodes"]].index("Head"))
        mesh["primitives"].append(strands)
    out.save(path)
    return f"{path.stem}: {style}, {[len(x[4]) for x in levels]} triangles"


def covered(img, uv, tris, hair):
    """How much hair there is at each point of a picture."""
    size = 1024
    out = Image.new("L", (size, size))
    pen = ImageDraw.Draw(out)
    tris = tris[hair[tris].mean(1) > 0.35]
    corners = (uv[tris] - np.floor(uv[tris].min(1, keepdims=True))) * size
    for points, h in zip(corners, smooth(hair[tris].mean(1) * 1.6 - 0.6)):
        pen.polygon([tuple(p) for p in points], fill=int(h * 255))
    return np.asarray(out.resize(img.size, Image.BILINEAR))[..., None] / np.float32(255)


def shaded(img, uv, tris, hair, much):
    """A color texture with the hair darker by the share `much`, as it is between strands."""
    return Image.fromarray((np.asarray(img.convert("RGB")) * (1 - much * covered(img, uv, tris, hair))).astype(np.uint8))


def recolored(img, uv, tris, hair, color):
    """A color texture whose hair has another color, with less than all of the light and dark that it had."""
    share, light = covered(img, uv, tris, hair), (np.asarray(img.convert("RGB")) / np.float32(255)) ** 2.2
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
            for people, make, needs in ((PEOPLE, grow, "."), (SCANS, grow_scan, "mask.png")):
                paths = [ROOT / "assets" / folder / n / f"{n}.gltf" for n in people if n in (names or people)]
                jobs += [pool.submit(make, f) for f in paths if f.exists() and (f.parent / needs).exists() and (names or not is_new(f))]
        for job in jobs:
            print(job.result(), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
