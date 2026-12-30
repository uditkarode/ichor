# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["mediapipe==1.5.0", "open3d==0.20.0", "etcpak==0.9.15", "meshoptimizer==0.2.30a0", "pillow", "numpy", "scipy"]
# ///
"""Finds out which part of someone's clothes is which garment, and which way its threads run. tools/standing.py uses it for scans.

Run it with: uv run tools/garments.py [NAME ...]
It tells the people in assets/people, or those with the names, what they wear, out of the files that are there. tools/people.py
does so for new ones.

It works for any figure whose joints are known, as tools/joints.py finds them: a hat, a top with sleeves, trousers and shoes
begin at the joints and grow over the surface until the color changes, the surface folds inwards, or skin or hair begins. What
they are made of is in tools/garments.json, which has to name it for each garment that is found. There, all lengths are in centimeters:
    hat, top, legs, shoes   what those are made of, by the names in pkg/scene/fabrics.blood, or `none` for what is no fabric
    sleeves                 the same for sleeves that are not those of the top, as below a vest
    bare                    `hands` if skin shows only there and at the head, for clothes that have the color of skin
    ribs                    how wide the ribbed ends of the top are, at its `neck`, `waist` and `wrists`
    more                    other parts, or more places that belong to one of the above, which have "" for what is said there already:
                            the name, the fabric, the way of the threads,
                            how far it reaches from there at most if that is known, and lines on it. Threads run along the `body`,
                            its arms and legs, `around` it, or `up`
    zips, metal, plain      lines, and spots with a radius, that are metal, and spots that are neither metal nor fabric
A line is what one sees it from, `f` for the front, `l` and `r` for the picture's left and right side of it, and `b` for the back, and x and y
of its points: x to the right from the middle of the figure, y up from the ground.
"""
import concurrent.futures as futures
import json
import multiprocessing
import pathlib
import re
import sys

import numpy as np
import open3d as o3d
from PIL import Image
from scipy import ndimage, sparse
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

import scan_maps
from hair import image_of, layer_of
from pack import load_gltf, picture, put, to_dds

PEOPLE = pathlib.Path(__file__).resolve().parent.parent / "assets/people"
FILE = pathlib.Path(__file__).resolve().parent / "garments.json"
NAMES = re.findall(r'"(\w*)"', re.search(r"FABRICS: \[str; \d+\] = \[(.*?)\]", (FILE.parent.parent / "pkg/scene/fabrics.blood").read_text()).group(1))
# The words for them in tools/garments.json, and the garments that this file finds by itself.
WORDS, WORN = [*NAMES[1:], "none"], ("hat", "top", "sleeves", "legs", "shoes")
# Where one looks from, and which way.
SIDES = {"f": 0, "l": 90, "b": 180, "r": 270}
# The size of the pictures in which garments grow, and of those that come out.
COARSE, WIDE = 1024, 2048
# How far apart points of one surface are at most, in meters.
STEP = 0.005
# How often colors are averaged with those next to them, how far apart colors are that surely belong to different garments, and how
# often garments grow, each time with the colors that they had before. Borders become even as often as EVEN says.
SOFT, OTHER, ROUNDS, EVEN = 4, 0.02, 3, 4
# How far the threads of a photo reach that are taken out of it, in meters. The engine has threads of its own, which are sharper.
# Cables and curls of wool are larger, and leather keeps its creases.
THREADS = {"cotton": 0.0008, "twill": 0.001, "denim": 0.001, "jersey": 0.001, "rib": 0.0012, "knit": 0.0011, "fleece": 0.001, "wool": 0.001,
           "corduroy": 0.0012, "nylon": 0.0008, "satin": 0.0008, "linen": 0.0011}
# Loose fibers: how many there are on a square centimeter, and between how many meters long they are.
FIBERS = {"knit": (11, 0.0015, 0.0055), "rib": (9, 0.0012, 0.0040), "fleece": (13, 0.0015, 0.0045), "wool": (11, 0.0010, 0.0035)}
# How wide loose fibers are in their middle, in meters. Real ones are thinner and more.
FIBER = 0.0002
# The numbers of joints in MediaPipe, those of the left side first.
SHOULDERS, ELBOWS, WRISTS, HIPS, KNEES, ANKLES, EARS, TOES = (11, 12), (13, 14), (15, 16), (23, 24), (25, 26), (27, 28), (7, 8), (31, 32)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


class Points:
    """The pixels in use of pictures of `size` that the parts of a figure have, all in one list."""

    def __init__(self, parts, size):
        self.size, self.at, self.pos, self.nor, self.across, self.down = size, [], [], [], [], []
        for x in parts:
            flat = np.stack([x["uv"][:, 0], 1 - x["uv"][:, 1]], 1)
            t, w = scan_maps.unfold(flat, x["tris"], size)
            y, i = np.nonzero(t >= 0)
            t, w = t[y, i], w[y, i]
            mix = lambda a: np.einsum("nk,nkc->nc", w, a[x["tris"][t]])
            p, uv = x["pos"][x["tris"][t]], x["uv"][x["tris"][t]]
            e1, e2, d1, d2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
            area = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
            area = np.where(np.abs(area) < 1e-14, 1e-14, area)[:, None]
            self.at.append((y, i))
            self.pos.append(mix(x["pos"]))
            self.nor.append(unit(mix(x["nor"])))
            # The ways on the surface in which the picture goes to the right and down.
            self.across.append(unit((e1 * d2[:, 1:] - e2 * d1[:, 1:]) / area))
            self.down.append(unit((e2 * d1[:, :1] - e1 * d2[:, :1]) / area))
        self.first = np.cumsum([0] + [len(p) for p in self.pos])
        self.pos, self.nor, self.across, self.down = (np.concatenate(a) for a in (self.pos, self.nor, self.across, self.down))

    def read(self, pictures):
        """What pictures of the parts have at the points, on average over a pixel."""
        out = []
        for (y, x), a in zip(self.at, pictures):
            k = len(a) // self.size
            a = a.reshape(self.size, k, self.size, k, -1).astype(np.float32).mean((1, 3)) if k > 1 else a.reshape(self.size, self.size, -1)
            out.append(a[y, x])
        return np.concatenate(out)

    def pictures(self, values):
        """The values of the points as a picture for each part. Pixels without a point take the nearest."""
        out = []
        for k, at in enumerate(self.at):
            used, a = np.zeros((self.size, self.size), bool), np.zeros((self.size, self.size, *values.shape[1:]), values.dtype)
            used[at], a[at] = True, values[self.first[k] : self.first[k + 1]]
            near = ndimage.distance_transform_edt(~used, return_distances=False, return_indices=True)
            out.append(a[near[0], near[1]])
        return out


def neighbors(points, count=9, reach=STEP):
    """Pairs of points that are next to each other on the surface, across the borders of its pictures too, and how far apart."""
    far, i = cKDTree(points.pos).query(points.pos, count, distance_upper_bound=reach, workers=-1)
    a, k = np.nonzero(np.isfinite(far[:, 1:]))
    b, far = i[a, k + 1], far[a, k + 1]
    same = np.sum(points.nor[a] * points.nor[b], 1) > 0.2
    return a[same], b[same], np.maximum(far[same], 1e-5)


def lines(scene, points, tree, seen, reach=0.004):
    """The points along lines that are drawn on a figure from one side."""
    out = []
    for side, *xy in seen:
        a = np.radians(SIDES[side])
        ahead = np.array([np.sin(a), 0, np.cos(a)])
        right = np.cross(ahead, (0.0, 1.0, 0.0))
        p = np.array(xy, float).reshape(-1, 2) / 100
        far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        t = np.linspace(0, far[-1], max(int(far[-1] / 0.002), 1) + 1)
        p = np.stack([np.interp(t, far, p[:, k]) for k in range(2)], 1)
        eye = p[:, :1] * right + p[:, 1:] * [0, 1, 0] - 3 * ahead
        far = scene.cast_rays(o3d.core.Tensor(np.concatenate([eye, np.broadcast_to(ahead, eye.shape)], 1).astype(np.float32)))["t_hit"].numpy()
        eye, far = eye[np.isfinite(far)], far[np.isfinite(far)]
        hit = eye + far[:, None] * ahead
        if len(hit) == 0:
            continue
        near = np.unique(np.concatenate([np.array(x, int) for x in tree.query_ball_point(hit, reach)]))
        out.append(near[points.nor[near] @ ahead < 0])
    return np.unique(np.concatenate(out)) if out else np.zeros(0, int)


def coarseness(picture):
    """How much the brightness around each pixel differs from one to the next, as a logarithm."""
    lum = np.log((picture.astype(np.float32) / 255) ** 2.2 @ np.array([0.2126, 0.7152, 0.0722], np.float32) + 0.01)
    lum -= ndimage.gaussian_filter(lum, 3)
    return 0.5 * np.log(ndimage.gaussian_filter(lum * lum, 10) + 1e-4)


def middles(colors, count=8, most=6000):
    """The colors that a garment has, as the middles of `count` groups."""
    rng = np.random.default_rng(0)
    c = colors[rng.choice(len(colors), most)] if len(colors) > most else colors
    out = c[np.linspace(0, len(c) - 1, count).astype(int)][np.argsort(c[np.linspace(0, len(c) - 1, count).astype(int), 0])]
    for _ in range(12):
        of = cKDTree(out).query(c)[1]
        out = np.stack([c[of == k].mean(0) if (of == k).any() else out[k] for k in range(count)])
    return out


def on_limb(points, a, b, wide):
    """Where points are along the line from one joint to another, and whether they are the surface of the limb around it."""
    way = b - a
    t = (points.pos - a) @ way / (way @ way)
    out = points.pos - (a + np.clip(t, 0, 1)[:, None] * way)
    far = np.linalg.norm(out, axis=1)
    return t, (np.sum(out * points.nor, 1) > 0.55 * far) & (far < wide)


def begun(points, joints, bare, color):
    """Points that surely belong to the hat, the top, the trousers, the shoes and the soles of someone, by where the joints are."""
    p, y = points.pos, points.pos[:, 1]
    mid = lambda pair: joints[list(pair)].mean(0)
    ears, shoulders, hips, knees, ankles = (mid(x) for x in (EARS, SHOULDERS, HIPS, KNEES, ANKLES))
    out = {}
    on_head = np.linalg.norm((p - ears)[:, [0, 2]], axis=1) < 0.15
    head = on_head & (y > ears[1] + 0.045)
    # A few specks among hair are no hat.
    if (head & ~bare).sum() > 0.35 * head.sum():
        out["hat"] = head & ~bare
    trunk = (y > hips[1] + 0.13) & (y < shoulders[1] - 0.02) & ~on_head
    sleeve = np.zeros(len(p), bool)
    for s, e, w in zip(SHOULDERS, ELBOWS, WRISTS):
        for a, b, most in ((s, e, 1.0), (e, w, 0.6)):
            t, there = on_limb(points, joints[a], joints[b], 0.11)
            sleeve |= there & (t > (0.25 if a in SHOULDERS else 0)) & (t < most)
    out["top"], out["sleeves"] = trunk & ~sleeve & ~bare, sleeve & ~bare
    legs = np.zeros(len(p), bool)
    for k, a in zip(KNEES, ANKLES):
        t, there = on_limb(points, joints[k], joints[a], 0.14)
        legs |= there & (t > 0.08) & (t < 0.5)
    out["legs"] = legs & ~bare
    # Trousers can reach down to the ground, but not over the toes.
    front = np.zeros(len(p), bool)
    for a, t in zip(ANKLES, TOES):
        way = (joints[t] - joints[a]) * [1, 0, 1]
        far = (p - joints[a]) * [1, 0, 1]
        front |= (far @ unit(way) > 0.65 * np.linalg.norm(way)) & (np.linalg.norm(far, axis=1) < 0.3)
    out["shoes"] = front & (y > 0.015) & (y < 0.08) & ~bare
    # The heel is only sure where its color is nearer to that of the toes.
    if out["shoes"].any() and out["legs"].any():
        shoe, leg = (cKDTree(middles(color[out[k]])).query(color)[0] for k in ("shoes", "legs"))
        out["shoes"] |= (y > 0.035) & (y < 0.055) & ~bare & (shoe < leg - 0.5 * OTHER)
    out["soles"] = y < 0.008
    return out


def hands_and_head(p, joints):
    """Whether places are where only gloves, hats and scarfs could cover the skin."""
    shoulders, ears = joints[list(SHOULDERS)].mean(0), joints[list(EARS)].mean(0)
    out = (p[:, 1] > shoulders[1] + 0.03) & (np.linalg.norm((p - ears)[:, [0, 2]], axis=1) < 0.14)
    for e, w in zip(ELBOWS, WRISTS):
        out |= ((p - joints[w]) @ unit(joints[w] - joints[e]) > -0.02) & (np.linalg.norm(p - joints[w], axis=1) < 0.3)
    return out


def limb_of(points, pairs, joints):
    """The number of the limb that each point is on: 0 for the trunk, 1 and 2 for the arms, 3 and 4 for the legs."""
    a, b, far = pairs
    seeds = np.full(len(points.pos), -1)
    hips, shoulders = joints[list(HIPS)].mean(0), joints[list(SHOULDERS)].mean(0)
    half = 0.5 * np.linalg.norm(joints[SHOULDERS[0]] - joints[SHOULDERS[1]])
    way = unit(shoulders - hips)
    t = (points.pos - hips) @ way
    out = points.pos - hips - t[:, None] * way
    aside = np.abs(out @ unit(joints[SHOULDERS[0]] - joints[SHOULDERS[1]]))
    seeds[(aside < 0.75 * half) & (np.sum(out * points.nor, 1) > 0.3 * np.linalg.norm(out, axis=1)) & (t > 0)] = 0
    seeds[points.pos[:, 1] > shoulders[1] + 0.04] = 0
    for k in (0, 1):
        s, e, w, h, n, f = (joints[x[k]] for x in (SHOULDERS, ELBOWS, WRISTS, HIPS, KNEES, ANKLES))
        for p, q, least in ((s, e, 0.35), (e, w, 0.0)):
            u, there = on_limb(points, p, q, 0.10)
            seeds[there & (u > least)] = 1 + k
        for p, q, least in ((h, n, 0.35), (n, f, 0.0)):
            u, there = on_limb(points, p, q, 0.13)
            seeds[there & (u > least) & (points.pos[:, 1] < hips[1])] = 3 + k
    count = len(points.pos)
    graph = sparse.coo_matrix((far * (1 + folds(points, pairs)), (a, b)), (count, count)).tocsr()
    apart = np.stack([dijkstra(graph, True, np.flatnonzero(seeds == k), min_only=True) if (seeds == k).any() else np.full(count, np.inf) for k in range(5)], 1)
    return apart.argmin(1)


def folds(points, pairs):
    """How much the surface folds inwards between neighbors, as a factor for how far apart they seem: garments end in such folds."""
    a, b, far = pairs
    bend = np.sum((points.nor[b] - points.nor[a]) * (points.pos[b] - points.pos[a]), 1) / far**2
    return np.clip(-bend / 80, 0, 2)


def threads(points, near, joints, limb, kind, hat):
    """Which way threads run at each point, as a direction on the surface. `kind` is 0 for along the body, 1 for around it, 2 for
    up, and 3 for a hat, whose top lies in the direction `hat`."""
    n, p, up = points.nor, points.pos, np.array([0.0, 1.0, 0.0])
    flat = lambda v: v - n * np.sum(v * n, 1, keepdims=True)
    side = unit(joints[SHOULDERS[0]] - joints[SHOULDERS[1]])
    out = np.zeros_like(p)
    # The front and the back of a top hang from the shoulders, over which the threads go from the front to the back. At the
    # sides they hang straight down.
    over, down = np.cross(n, side), flat(np.broadcast_to(up, p.shape))
    over *= np.where(np.sum(over * down, 1) < 0, -1, 1)[:, None]
    trunk = over + down * (np.clip(1 - np.abs(n @ up) * 1.6, 0, 1) ** 2)[:, None]
    out[limb == 0] = trunk[limb == 0]
    for k in (0, 1):
        for number, chain, begin in ((1 + k, (SHOULDERS, ELBOWS, WRISTS), None), (3 + k, (HIPS, KNEES, ANKLES), up)):
            a, b, c = (joints[x[k]] for x in chain)
            mine = limb == number
            first, second = unit(a - b), unit(b - c)
            # From one bone to the next over some centimeters.
            t = np.clip(((p[mine] - b) @ unit(first + second)) / 0.10 + 0.5, 0, 1)[:, None]
            way = first * t + second * (1 - t)
            if begin is not None:
                t = np.clip((p[mine, 1] - a[1] + 0.12) / 0.15, 0, 1)[:, None]
                way = begin * t + way * (1 - t)
            out[mine] = way - n[mine] * np.sum(way * n[mine], 1, keepdims=True)
    out[kind == 1] = np.cross(n, up)[kind == 1]
    out[kind == 2] = down[kind == 2]
    out[kind == 3] = flat(np.broadcast_to(hat, p.shape))[kind == 3]
    # Threads have no sense of direction, so they are averaged with twice the angle to the picture's axes, which only fits
    # within a picture: neighbors turn into those of each point.
    long = np.linalg.norm(out, axis=1)
    out = unit(out)
    for _ in range(12):
        x = out[near]
        x = x - n[:, None] * np.sum(x * n[:, None], 2, keepdims=True)
        x = x * np.where(np.sum(x * out[:, None], 2) < 0, -1, 1)[..., None] * (long[near] + 0.02)[..., None]
        out = x.mean(1)
        long = np.minimum(np.linalg.norm(out, axis=1), 1)
        out = unit(out)
    return out


class Unnamed(Exception):
    """Nobody said what someone's clothes are made of."""


def known(names):
    """What tools/garments.json has for the people with these names."""
    table, wrong = json.loads(FILE.read_text()), []
    for name in names:
        if name not in table:
            wrong.append(f"{name} is not in {FILE.name}")
    for name, x in table.items():
        said = {k: x[k] for k in WORN if k in x}
        wrong += [f"{name}: there is no fabric {v} for {k}" for k, v in said.items() if v not in WORDS]
        for garment, fabric, *_ in x.get("more", []):
            if fabric not in WORDS and not (fabric == "" and garment in said):
                wrong.append(f"{name}: there is no fabric {fabric} for {garment}" if fabric else f"{name}: {garment} needs a fabric")
            said[garment] = fabric
    if wrong:
        raise Unnamed("\n".join(wrong))
    return table


def stop(missing):
    sys.exit("\n".join([*missing, f"The fabrics are {', '.join(WORDS)}."]))


def check(names):
    """Stops when someone with these names is not in tools/garments.json, or a word there is no fabric. Returns what is there."""
    try:
        return known(names)
    except Unnamed as e:
        stop([str(e)])


def told(jobs):
    """Prints what jobs return. When some lack a fabric, it stops after the last one and says so for all of them."""
    missing = []
    for job in jobs:
        try:
            print(job.result(), flush=True)
        except Unnamed as e:
            missing.append(str(e))
    if missing:
        stop(missing)


def find(name, parts, joints, wide=WIDE):
    """The garments of a figure. `parts` has positions, normals, places in a picture and triangles, the colors and the mask of
    tools/scan_maps.py for each part of its surface. `joints` are those of tools/joints.py in the same space.
    Returns for each part a picture that is `wide` pixels wide as the shaders read it (see `fabric_texture` in shaders/core/types.h), one of what is metal,
    and one of what is worn, which is all but skin and hair."""
    table = known([name])[name]
    points = Points(parts, COARSE)
    scene = o3d.t.geometry.RaycastingScene()
    for x in parts:
        scene.add_triangles(o3d.core.Tensor(x["pos"].astype(np.float32)), o3d.core.Tensor(x["tris"].astype(np.uint32)))
    mask = points.read([x["mask"] for x in parts]) / 255
    # Colors as they look, with brightness counting for less since folds change it, and how much threads and fur differ in it.
    color = scan_maps.lab(points.read([x["color"] for x in parts])) * [0.7, 1.6, 1.6]
    color = np.column_stack([color, 0.03 * points.read([coarseness(x["color"]) for x in parts])])
    pairs, tree = neighbors(points), cKDTree(points.pos)
    count = len(points.pos)
    (a, b, far) = pairs
    # Threads differ in color, garments do on the whole.
    near = sparse.coo_matrix((np.ones(len(a)), (a, b)), (count, count)).tocsr() + sparse.identity(count)
    near = sparse.diags(1 / np.asarray(near.sum(1)).ravel()) @ near
    for _ in range(SOFT):
        color = near @ color
    if table.get("bare") == "hands":
        mask[~hands_and_head(points.pos, joints), 0] = 0
    # The network that finds skin takes red shoes for it. Bare legs and feet have the color of the skin above.
    knees, calves = joints[list(KNEES), 1].mean(), joints[[*KNEES, *ANKLES], 1].mean()
    if (mask[points.pos[:, 1] > knees, 0] > 0.9).sum() > 100:
        skin = middles(color[(mask[:, 0] > 0.9) & (points.pos[:, 1] > knees)])
        most = np.where(points.pos[:, 1] > calves, 4, 2) * OTHER
        mask[(points.pos[:, 1] < knees) & (cKDTree(skin[:, :3]).query(color[:, :3])[0] > most), 0] = 0
    bare = mask[:, 0] + mask[:, 1] > 0.5

    sure, fabrics, ways = begun(points, joints, bare, color), {}, {}
    if "sleeves" not in table:
        sure["top"] |= sure.pop("sleeves")
    sure = {k: v for k, v in sure.items() if v.sum() > 5 or k in table}
    missing = [k for k in sure if k not in table and k != "soles"]
    if missing:
        raise Unnamed("\n".join(f"{name}: {FILE.name} has no fabric for {k}" for k in missing))
    for garment in sure:
        fabrics[garment], ways[garment] = table.get(garment, "none"), {"hat": 3, "shoes": 2}.get(garment, 0)
    sure["skin"], fabrics["skin"], ways["skin"] = mask[:, 0] + mask[:, 1] > 0.9, "none", 0
    drawn, reach = {}, {}
    for garment, fabric, way, *seen in table.get("more", []):
        if not isinstance(seen[0], list):
            reach[garment] = seen.pop(0) / 100
        drawn[garment] = lines(scene, points, tree, seen)
        if garment not in fabrics:
            fabrics[garment], ways[garment] = fabric, ["body", "around", "up", "hat"].index(way or "body")
    # What is drawn holds against what the joints say, at the lines and where the color around them is nearer to that at the lines.
    extra = [k for k in drawn if k not in sure]
    places = {k: sure[k] if k in sure and sure[k].any() else drawn.get(k, []) for k in [*sure, *extra]}
    own = {k: cKDTree(middles(color[v])) for k, v in places.items() if len(v)}
    for garment in sure:
        for k, some in drawn.items():
            if k != garment and len(some) and garment in own:
                away = cKDTree(points.pos[some]).query(points.pos, distance_upper_bound=0.15, workers=-1)[0]
                sure[garment] &= (away > 0.025) & ((away > 0.15) | (own[garment].query(color)[0] < own[k].query(color)[0]))
    for garment, some in drawn.items():
        sure[garment] = np.isin(np.arange(count), some) | sure.get(garment, np.zeros(count, bool))
    sure = {k: v for k, v in sure.items() if v.sum() > 5}

    names, fold, below = list(sure), folds(points, pairs), np.zeros(count, np.float32)
    some, flat = sure, sparse.coo_matrix((far, (a, b)), (count, count)).tocsr()
    beyond = {k: ~np.isfinite(dijkstra(flat, True, drawn[k], min_only=True, limit=reach[k])) for k in reach if k in sure}
    beyond["soles"] = points.pos[:, 1] > 0.035
    beyond["skin"] = ~np.isfinite(dijkstra(flat, True, np.flatnonzero(bare), min_only=True, limit=0.025)) if bare.any() else ~bare
    for turn in range(ROUNDS):
        off = np.stack([cKDTree(middles(color[some[k]])).query(color, workers=-1)[0] for k in names], 1)
        # Where two garments have the same color, it says nothing about where one of them ends.
        plain = off
        told = np.array([[np.clip(np.median(off[some[j], k] - off[some[j], i]) / OTHER - 0.5, 0, 1) for i, j in enumerate(names)] for k in range(len(names))])
        off = np.stack([np.max([told[k, i] * (off[:, k] - off[:, i]) for i in range(len(names))], 0) for k in range(len(names))], 1).clip(0)
        apart = np.zeros((count, len(names)), np.float32)
        for k in range(len(names)):
            cost = far * (0.1 + np.clip((off[a, k] + off[b, k]) / OTHER, 0, 12) + fold)
            apart[:, k] = np.minimum(dijkstra(sparse.coo_matrix((cost, (a, b)), (count, count)).tocsr(), True, np.flatnonzero(sure[names[k]]), min_only=True), 9.0)
            if names[k] in beyond:
                apart[beyond[names[k]], k] = 10.0
            if names[k] == "top":
                apart[:, k] += below
        owner = apart.argmin(1)
        # What has been found has more of the colors of each garment than the first places had.
        clear = np.partition(apart, 1, 1)
        clear = clear[:, 1] - clear[:, 0] > 0.03
        some = {k: sure[k] | clear & (owner == i) for i, k in enumerate(names)}
        if turn == 0 and "top" in sure and "legs" in sure:
            # Between the knees and the waist a coat ends, or trousers begin, and their colors say which of them it is.
            y, i, j = points.pos[:, 1], names.index("top"), names.index("legs")
            between = (y > joints[list(KNEES), 1].mean()) & (y < joints[list(HIPS), 1].mean() + 0.13) & ~bare & (np.minimum(plain[:, i], plain[:, j]) < 0.5 * OTHER)
            for k in drawn:
                if len(drawn[k]):
                    between &= ~np.isfinite(cKDTree(points.pos[drawn[k]]).query(points.pos, distance_upper_bound=0.025, workers=-1)[0])
            more = (plain[:, j] - plain[:, i]) * min(told[i, j], told[j, i], 0.5) * 2
            # A top that is this long is around both legs. Where much of a height has the color of trousers and little has that of the
            # top, that is a shadow on them.
            level = np.maximum((y / 0.02).astype(int), 0)
            of_top, of_legs = (np.bincount(level, between & x) / np.maximum(np.bincount(level, ~bare), 1) for x in (more > 0.5 * OTHER, more < -0.5 * OTHER))
            ends = 0.02 * max(np.flatnonzero((of_top < 0.25) & (of_legs > 0.3)), default=-1) + 0.02
            below[(y < min([ends, *y[drawn.get("top", [])]])) & ~sure["top"]] = 0.4
            for k, there in (("top", (more > 0.5 * OTHER) & (y > ends)), ("legs", more < -0.5 * OTHER)):
                # What is not connected to the rest is a shadow.
                on = sure[k] | between & there
                there = on[a] & on[b]
                _, piece = connected_components(sparse.coo_matrix((np.ones(there.sum()), (a[there], b[there])), (count, count)), False)
                sure[k] = on & (np.bincount(piece, sure[k])[piece] > 500)
                sure[k][drawn.get(k, [])] = True

    # Specks belong to what is around them.
    for _ in range(2):
        same = owner[a] == owner[b]
        _, piece = connected_components(sparse.coo_matrix((np.ones(same.sum()), (a[same], b[same])), (count, count)), False)
        speck = (np.bincount(piece)[piece] < 60) & ~np.isin(np.arange(count), np.concatenate([*drawn.values(), [-1]]))
        around = np.eye(len(names), dtype=np.float32)[owner] * ~speck[:, None]
        for _ in range(12):
            around = near @ around
        speck &= around.max(1) > 0
        apart[speck] = 9.0
        apart[speck, around[speck].argmax(1)] = 0
        owner = apart.argmin(1)

    # Ribs are as wide as someone said, from where the top ends.
    if table.get("ribs") and "top" in names:
        names += ["ribs"]
        fabrics["ribs"], ways["ribs"] = "rib", 0
        top = owner == names.index("top")
        inside = top[a] & top[b]
        graph = sparse.coo_matrix((far[inside], (a[inside], b[inside])), (count, count)).tocsr()
        edge = np.zeros(count, bool)
        # What is sewn onto the top is not where it ends.
        on_top = np.isin(owner, [names.index(k) for k in extra if k in sure])
        edge[a[top[a] & ~top[b] & ~on_top[b]]] = True
        shoulders, hips = joints[list(SHOULDERS)].mean(0), joints[list(HIPS)].mean(0)
        wrist = np.min([np.linalg.norm(points.pos - joints[w], axis=1) for w in WRISTS], 0) < 0.13
        neck = points.pos[:, 1] > shoulders[1] - 0.06
        places = {"neck": neck & ~wrist, "wrists": wrist, "waist": ~neck & ~wrist & (points.pos[:, 1] < hips[1] + 0.22)}
        ribbed = np.full(count, 9.0)
        for place, most in table["ribs"].items():
            begin = np.flatnonzero(edge & places[place])
            if len(begin):
                ribbed = np.minimum(ribbed, dijkstra(graph, False, begin, min_only=True, limit=0.2) - most / 100)
        apart = np.column_stack([apart, np.where(top, apart[:, names.index("top")] + 0.12 * ribbed, 9.0)])

    # The same in the larger pictures, where borders run between the coarse points.
    fine = Points(parts, wide)
    far, i = tree.query(fine.pos, 6, workers=-1)
    w = 1 / (far + 5e-4) ** 2 * (np.einsum("nkc,nc->nk", points.nor[i], fine.nor) > 0.2) + 1e-6
    w /= w.sum(1, keepdims=True)
    share = np.eye(len(names), dtype=np.float32)[apart.argmin(1)]
    for _ in range(EVEN):
        share = near @ share
    owner = np.stack([np.einsum("nk,nk->n", w, share[:, k][i]) for k in range(len(names))], 1).argmax(1)
    owner[(fine.read([x["mask"][..., :2] for x in parts]).sum(1) > 0.6 * 255) & (bare[i[:, 0]] | (fine.pos[:, 1] > knees) & (table.get("bare") != "hands"))] = names.index("skin")

    limb, of = limb_of(points, pairs, joints), apart.argmin(1)
    kind = np.array([ways[k] for k in names])[of]
    # The top of a hat is where it is from between the ears.
    hat = unit(points.pos[kind == 3].mean(0) - joints[list(EARS)].mean(0)) if (kind == 3).any() else np.array([0.0, 1.0, 0.0])
    way = threads(points, tree.query(points.pos, 8, workers=-1)[1], joints, limb, kind, hat)
    turned = np.where(np.sum(way[i] * way[i[:, :1]], 2) < 0, -1, 1)
    way = np.einsum("nk,nkc->nc", w * turned, way[i])
    way = unit(way - fine.nor * np.sum(way * fine.nor, 1, keepdims=True))
    x, y = np.sum(way * fine.across, 1), np.sum(way * fine.down, 1)
    turn = 2 * np.arctan2(x, y)
    number = np.array([0 if fabrics[k] == "none" else NAMES.index(fabrics[k]) for k in names])[owner]

    metal, tree = np.zeros(len(fine.pos), bool), cKDTree(fine.pos)
    for spots, value in ((table.get("metal", []), True), (table.get("plain", []), False)):
        for *seen, radius in spots:
            some = lines(scene, fine, tree, [seen], radius / 100)
            number[some], metal[some] = 0, value
    out = np.stack([number * 16, 127.5 + 127.5 * np.cos(turn) + 0.5, 127.5 + 127.5 * np.sin(turn) + 0.5], 1).clip(0, 255).astype(np.uint8)
    return list(zip(fine.pictures(out), fine.pictures(metal), fine.pictures(owner != names.index("skin"))))


def without_threads(picture, number, size):
    """A picture without the threads of its fabrics, but with folds, seams and prints, which differ from what is around them by more
    than threads do. `number` has the fabric of each pixel, and a pixel is `size` meters wide."""
    out = picture.copy()
    for k in np.unique(number):
        if NAMES[k] not in THREADS:
            continue
        on = number == k
        box = tuple(slice(max(a.start - 80, 0), a.stop + 80) for a in ndimage.find_objects(on.astype(np.uint8))[0])
        on, x = on[box], picture[box] / 255
        whole = on.astype(np.float32)

        def mean(a, wide):
            return ndimage.gaussian_filter(a * whole, wide / size) / np.maximum(ndimage.gaussian_filter(whole, wide / size), 1e-3)

        wide = THREADS[NAMES[k]]
        even = np.dstack([mean(x[..., c], wide) for c in range(x.shape[2])])
        much = mean(np.sum((x - even) ** 2, 2), wide) + 1e-6
        # Threads are everywhere, seams are rare: the mean of logarithms is about what threads have. No thread differs by more than
        # a dark pattern does.
        usual = np.minimum(np.exp(mean(np.log(much), 0.012)), 0.08**2)
        keep = np.clip(1.3 - 2.6 * usual / much, 0, 1)
        out[box][on] = (even + mean(keep, wide * 0.7)[..., None] * (x - even))[on] * 255
    return out


def fuzz(pos, nor, uv, tris, number, seed=1):
    """Loose fibers that stand off the surface of fabrics which have them, as `strands_of` in tools/hair.py takes them. `number` has the fabric
    of each pixel. A fiber has the place in the picture that it grows from, and so its color."""
    rng = np.random.default_rng(seed)
    p = pos[tris]
    area = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2
    most = max(x[0] for x in FIBERS.values())
    count = int(area.sum() * 1e4 * most)
    t = rng.choice(len(tris), count, p=area / area.sum())
    w = rng.dirichlet((1, 1, 1), count)
    mix = lambda a: np.einsum("nk,nkc->nc", w, a[tris[t]])
    at = mix(uv)
    spot = np.clip((at * len(number)).astype(int), 0, len(number) - 1)
    table = np.array([FIBERS.get(k, (0, 0, 0)) for k in NAMES])[number[spot[:, 1], spot[:, 0]]]
    keep = rng.random(count) * most < table[:, 0]
    if not keep.any():
        return None
    root, n, at, (_, least, longest) = mix(pos)[keep], unit(mix(nor))[keep], at[keep], table[keep].T
    count = len(root)
    long = least + (longest - least) * rng.random(count) ** 2
    side = lambda: unit(np.cross(n, rng.normal(size=(count, 3))))
    # Most lie down on the cloth, and all of them bend.
    first = unit(side() + n * rng.uniform(0.4, 1.8, (count, 1)))
    then = unit(first + 0.9 * side() - n * rng.uniform(0, 0.7, (count, 1)))
    middle = root + first * long[:, None] * 0.5
    across = unit(np.cross(first + then, rng.normal(size=(count, 3)))) * FIBER / 2
    points = np.stack([root - n * 0.0002, middle - across, middle + across, middle + then * long[:, None] * 0.5], 1)
    ways = np.stack([first, unit(first + then), unit(first + then), then], 1)
    each = lambda a: np.repeat(a[:, None], 4, 1).reshape(count * 4, -1)
    tris = (np.arange(count)[:, None, None] * 4 + np.array([[0, 1, 2], [1, 3, 2]])).reshape(-1, 3)
    return points.reshape(-1, 3), each(n), np.column_stack([ways.reshape(-1, 3), np.ones(count * 4)]), each(at), tris, None


# What tools/joints.py finds, by the bones of a figure.
BONES = {11: "L UpperArm", 12: "R UpperArm", 13: "L Forearm", 14: "R Forearm", 15: "L Hand", 16: "R Hand", 23: "L Thigh", 24: "R Thigh", 25: "L Calf",
         26: "R Calf", 27: "L Foot", 28: "R Foot"}


def insert(g, kind, at, new):
    """Puts an image or a texture at the place `at` of a glTF file's list, and counts up what refers to those behind it."""
    g[kind].insert(at, new)
    if kind == "images":
        refer, key = [x for t in g["textures"] for x in (t, *t.get("extensions", {}).values())], "source"
    else:
        refer, key = [], "index"
        for m in g["materials"]:
            refer += [x for a in (m, m.get("pbrMetallicRoughness", {}), m.get("extras", {})) for x in a.values() if isinstance(x, dict)]
    for x in refer:
        if x.get(key, -1) >= at:
            x[key] += 1


def dress(path):
    """Writes what a figure wears into its `.gltf` file, and into a picture beside it."""
    g, _, read = load_gltf(path)
    turn, parts = np.array([-1.0, 1.0, -1.0]), []
    for q in g["meshes"][0]["primitives"]:
        if layer_of(g, q) == "body":
            look = g["materials"][q["material"]]
            pos, nor, uv = (read(q["attributes"][k]).astype(np.float64) for k in ("POSITION", "NORMAL", "TEXCOORD_0"))
            shine = path.parent / g["images"][g["textures"][look["extras"]["gloss"]["index"]]["extensions"]["MSFT_texture_dds"]["source"]]["uri"]
            color, gloss = (np.asarray(picture(x).convert("RGB")) for x in (path.parent / image_of(g, q["material"])["uri"], shine))
            mask = np.dstack([gloss[..., 1], np.zeros_like(gloss[..., :2])])
            parts.append(dict(look=look, shine=shine, gloss=gloss, pos=pos * turn, nor=nor * turn, uv=uv, tris=read(q["indices"]).reshape(-1, 3).astype(np.int64), color=color, mask=mask))
    names = [g["nodes"][k]["name"].removeprefix("Bip01").strip() for k in g["skins"][0]["joints"]]
    places = np.linalg.inv(read(g["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(np.float64))[:, :3, 3] * turn
    joints = np.zeros((33, 3))
    for k, bone in BONES.items():
        joints[k] = places[names.index(bone)]
    for toe, ankle in zip(TOES, ANKLES):
        joints[toe] = places[names.index(f"{BONES[ankle][0]} Toe0")]
    # The bone of the head begins below the ears.
    joints[list(EARS)] = places[names.index("Head")] + [0, 0.07, 0]
    for k, (x, (fabric, _, clothed)) in enumerate(zip(parts, find(path.stem, parts, joints, COARSE))):
        # What is worn is no skin.
        clothed = np.asarray(Image.fromarray(clothed).resize(x["gloss"].shape[1::-1]))
        if (x["gloss"][clothed, 1] > 127).mean() > 0.01:
            x["gloss"] = x["gloss"] * np.dstack([np.ones_like(clothed), ~clothed, np.ones_like(clothed)])
            to_dds(Image.fromarray(x["gloss"].astype(np.uint8)), x["shine"], "bc7", False)
        file = f"{path.stem}_fabrics{k or ''}.png"
        Image.fromarray(fabric).save(path.parent / file)
        if "fabrics" not in x["look"]["extras"]:
            # Hair that tools/hair.py grew comes last, so that it can go again.
            grown = g["asset"].get("extras", {}).get("bald", {}).get("counts", {})
            image, texture = (grown.get(kind, len(g[kind])) for kind in ("images", "textures"))
            insert(g, "images", image, {"uri": file})
            insert(g, "textures", texture, {"source": image})
            x["look"]["extras"]["fabrics"] = {"index": texture}
            for kind in ("images", "textures"):
                if kind in grown:
                    grown[kind] += 1
        # The pictures of scans stretch, and the ways of the warp in this one are those of pieces that are laid flat.
        x["look"]["extras"]["threads"] = "flat"
    put(path, json.dumps(g).encode())
    return f"{path.stem}: dressed"


def main(names=()):
    table = check(names)
    paths = [p for n in names or table if (p := PEOPLE / n / f"{n}.gltf").exists()]
    with futures.ProcessPoolExecutor(3, multiprocessing.get_context("spawn")) as pool:
        told([pool.submit(dress, p) for p in paths])


if __name__ == "__main__":
    main(sys.argv[1:])
