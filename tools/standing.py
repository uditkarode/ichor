# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["mediapipe==1.5.0", "open3d==0.20.0", "etcpak==0.9.15", "meshoptimizer==0.2.30a0", "ufbx==0.0.13", "numba", "pillow", "numpy", "scipy"]
# ///
"""Makes people that stand still, for close pictures, out of HSRD-100, photogrammetry scans of people in their clothes by
Digital Reality Lab (CC BY 4.0).

Run it with: uv run tools/standing.py [POSE=NAME ...] [--out FOLDER]
Each pose, such as HSR0042-Body-007, becomes FOLDER/NAME.glb in meters, with its feet on the ground and its front towards -z,
and FOLDER/NAME.ts, which makes it a model of a game when both are in the game's assets/. Without poses it makes the people of
games/still. Downloads and what tools/scan_maps.py finds out go to assets/cache/scans.

The shape and the color come from a scan of a million triangles. Skin and heads have half of the triangles and a picture of
their own. What gets lost of the shape is in a normal map. tools/garments.py finds out what the clothes are made of.
"""
import argparse
import concurrent.futures as futures
import io
import json
import multiprocessing
import pathlib
import zipfile

import numpy as np
import open3d as o3d
from PIL import Image, ImageDraw
from scipy import ndimage, sparse
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import cg

import garments
import hair
import joints
import people
import props
import scan_maps
import scans
from pack import Gltf, put, tangents

CREDIT = "HSRD-100 by Digital Reality Lab, CC BY 4.0"
# The people of games/still, by what they are called there.
STILL = {
    "HSR0023-Body-017": "blue_sweater",
    "HSR0027-Body-006": "pink_hat",
    "HSR0028-Body-010": "gray_coat",
    "HSR0040-Body-012": "olive_jacket",
    "HSR0042-Body-007": "varsity_jacket",
    "HSR0081-Body-004": "photographer",
    "HSR0112-Body-018": "green_sweater",
    "HSR0161-Body-007": "brimmed_hat",
}
WIDE = 4096
# How many triangles heads and hands get, and clothes, and by how many meters fewer triangles may change the shape.
TRIANGLES = ((70000, 0.0006), (80000, 0.0015))
# Hair grows strands in a style of tools/hair.py with values that differ. They are finer than on people who move. Without them
# the hair of a scan is a smooth surface.
SHORT = dict(dense=320000, wide=0.0005, most=42000, under=0.35)
LONG = dict(dense=130000, wide=0.0007, most=16000, under=0.35, points=11, lift=0.005, loose=0.05)
HAIR = {
    "HSR0015": ("wavy", LONG | dict(back=0.35)),
    "HSR0023": ("cropped", SHORT | dict(way="back", long=0.026, short=0.012)),
    "HSR0027": ("straight", LONG | dict(long=0.12, short=0.10, back=0.35)),
    "HSR0028": ("straight", LONG | dict(back=0.35)),
    "HSR0040": ("cropped", SHORT | dict(way="back", long=0.030, short=0.012)),
    "HSR0081": ("wavy", LONG | dict(back=0.35)),
    "HSR0112": ("short", SHORT | dict(long=0.035, short=0.020, under=0.8)),
}
# Whose clothes have fur, which grows strands as hair does.
FUR = {"HSR0112-Body-007"}
# Scans of phones have holes where the screen is. A new phone with a lit screen takes their place. This has the middle of its
# front, which way its top is, and which way its screen looks.
PHONES = {
    "HSR0015-Body-009": ((0.0310, 1.2395, -0.1796), (0.411, 0.636, -0.653), (-0.136, 0.751, 0.646)),
    "HSR0028-Body-010": ((0.0973, 1.1504, -0.2550), (0.414, 0.384, -0.825), (-0.174, 0.923, 0.342)),
    "HSR0042-Body-007": ((0.0485, 1.1200, -0.3060), (0.000, 0.316, -0.947), (0.065, 0.947, 0.316)),
    "HSR0112-Body-007": ((-0.0090, 1.1857, -0.2206), (-0.130, 0.710, -0.690), (0.237, 0.692, 0.682)),
    "HSR0161-Body-007": ((0.0275, 1.1764, -0.1920), (0.000, 0.130, -0.990), (-0.119, 0.984, 0.129)),
}
# How steep the detail of skin can be.
SKIN_LEAN = 0.25
PHONE = np.array([0.072, 0.150, 0.009])
# The light of a screen in lux on its own surface, as `glow` in script/ichor.d.ts.
SCREEN_GLOW = 500
# How far apart the surfaces of the scan and of the model can be, in meters.
REACH = 0.006
# How much the colors of patches change to be alike at a seam: how even a change is within a patch, how much a color stays as it is,
# and the largest difference that is of light, as a logarithm. Beyond it, two photos show something else.
EVEN, STAY, OF_LIGHT = 0.6, 5e-5, 0.3


def fine_scan(name):
    """The scan with a million triangles and its picture."""
    with zipfile.ZipFile(scan_maps.fine_file(name)) as z:
        text = z.read(f"{name}_LOD0.obj")
        picture = np.asarray(Image.open(io.BytesIO(z.read(f"{name}_LOD0_u0_v0_diffuse.png"))).convert("RGB"))
    kinds = {b"v": [], b"vt": [], b"f": []}
    for line in text.splitlines():
        kind, _, rest = line.partition(b" ")
        if kind in kinds:
            kinds[kind].append(rest)
    v = np.loadtxt(kinds[b"v"], usecols=range(6), ndmin=2)
    uv = np.loadtxt(kinds[b"vt"], usecols=(0, 1), ndmin=2)
    f = np.loadtxt([x.replace(b"/", b" ") for x in kinds[b"f"]], np.int64, ndmin=2) - 1
    pos = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)
    return scans.Scan(pos, v[:, 3:], np.stack([uv[:, 0], 1 - uv[:, 1]], 1), f[:, [0, 2, 4]], f[:, [1, 3, 5]], picture)


def without_floor(f):
    """Takes away what is left of the scanner's floor around the shoes: low triangles that are large, or outside of the outline that the shoes have from above."""
    p = f.pos[f.tris]
    longest, low, flat = np.linalg.norm(p - np.roll(p, 1, axis=1), axis=2).max(1), p[:, :, 1].min(1), p[:, :, [0, 2]]
    shoes, fine = (longest < 0.006) & (low > 0.008) & (low < 0.07), 0.001
    lo = flat[shoes].min((0, 1)) - 0.03
    size = np.ceil((flat[shoes].max((0, 1)) + 0.03 - lo) / fine).astype(int)
    at = np.clip((flat - lo) / fine, 0, size - 1).astype(int)
    outline = np.zeros(size, bool)
    outline[at[shoes][..., 0], at[shoes][..., 1]] = True
    outline = ndimage.binary_opening(ndimage.binary_fill_holes(ndimage.binary_closing(outline, iterations=4)), iterations=4)
    keep = (low > 0.02) | (longest < 0.015) & ndimage.binary_dilation(outline)[at[..., 0], at[..., 1]].all(1)
    f.tris, f.corners = f.tris[keep], f.corners[keep]


def closest(scene, p):
    a = scene.compute_closest_points(o3d.core.Tensor(p.astype(np.float32)))
    uv = a["primitive_uvs"].numpy()
    return a["primitive_ids"].numpy().astype(np.int64), np.stack([1 - uv.sum(-1), uv[..., 0], uv[..., 1]], -1), np.linalg.norm(a["points"].numpy() - p, axis=1)


def hit(scene, p, n, reach=REACH):
    """The triangle of a scan at places on another surface, and the weights of its corners."""
    reach = np.broadcast_to(reach, len(p))
    ids, share, far = scan_maps.cast(scene, p + n * reach[:, None], -n)
    lost = np.flatnonzero((ids < 0) | (far > 2 * reach))
    if len(lost):
        ids[lost], share[lost], _ = closest(scene, p[lost])
    return ids, share


def mixed(values, tris, ids, share):
    return np.einsum("nk,nkd->nd", share, values[tris[ids]])


def shown(picture, uv):
    """The colors of a picture at places, between its pixels."""
    h, w = picture.shape[:2]
    x, y = uv[:, 0] * w - 0.5, uv[:, 1] * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    a, b = (x - x0)[:, None].astype(np.float32), (y - y0)[:, None].astype(np.float32)
    at = lambda i, j: picture[np.clip(y0 + j, 0, h - 1), np.clip(x0 + i, 0, w - 1)].reshape(len(uv), -1).astype(np.float32)
    return (at(0, 0) * (1 - a) + at(1, 0) * a) * (1 - b) + (at(0, 1) * (1 - a) + at(1, 1) * a) * b


def links(count, tris):
    pairs = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    pairs = np.concatenate([pairs, pairs[:, ::-1]])
    m = sparse.coo_matrix((np.ones(len(pairs)), pairs.T), (count, count)).tocsr()
    m.data[:] = 1
    return sparse.diags(1 / np.maximum(np.asarray(m.sum(1)).ravel(), 1)) @ m


def evened(f):
    """What the colors of a scan are multiplied by at each corner of its layout, as logarithms, so that no seam shows.
    Its patches come from different photos, each with its own light. At a seam both sides show the same place, and what they differ
    by is spread over the patches beside it, after Waechter et al. 2014, "Let There Be Color!"."""
    n = len(f.uv)
    # A little inside of the triangles, since what is beside a patch in the picture belongs to other places.
    color, times = np.zeros((n, 3)), np.maximum(np.bincount(f.corners.ravel(), minlength=n), 1)[:, None]
    for k in range(3):
        c = shown(f.picture, 0.6 * f.uv[f.corners[:, k]] + 0.2 * f.uv[f.corners[:, k - 1]] + 0.2 * f.uv[f.corners[:, k - 2]])
        for d in range(3):
            color[:, d] += np.bincount(f.corners[:, k], c[:, d], n)
    color, near = np.log(np.maximum(color / times, 4)), links(n, f.corners)
    for _ in range(4):
        color = 0.5 * (color + near @ color)
    both = np.unique(np.stack([f.tris.ravel(), f.corners.ravel()], 1), axis=0)
    same = both[1:, 0] == both[:-1, 0]
    a, b = both[1:, 1][same], both[:-1, 1][same]
    off = color[b] - color[a]
    sure = np.exp(-((np.abs(off).max(1) / OF_LIGHT) ** 4))
    edges = np.concatenate([f.corners[:, [0, 1]], f.corners[:, [1, 2]], f.corners[:, [2, 0]]])
    edges = np.unique(np.sort(edges, 1), axis=0)
    i, j, w = (np.concatenate(x) for x in ((a, edges[:, 0]), (b, edges[:, 1]), (sure, np.full(len(edges), EVEN))))
    m = sparse.coo_matrix((np.concatenate([w, w, -w, -w]), (np.concatenate([i, j, i, j]), np.concatenate([i, j, j, i]))), (n, n)).tocsr() + sparse.identity(n) * STAY
    change, scale = np.zeros((n, 3), np.float32), sparse.diags(1 / m.diagonal())
    for d in range(3):
        change[:, d] = cg(m, np.bincount(a, sure * off[:, d], n) - np.bincount(b, sure * off[:, d], n), rtol=1e-4, maxiter=3000, M=scale)[0]
    return change


def along_edges(pos, tris, begin, most):
    """How far it is along the edges of a surface from the vertices in `begin` to the others, up to `most` meters."""
    pairs = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    pairs = np.unique(np.sort(pairs, 1), axis=0)
    long = np.maximum(np.linalg.norm(pos[pairs[:, 0]] - pos[pairs[:, 1]], axis=1), 1e-7)
    graph = sparse.coo_matrix((long, pairs.T), (len(pos), len(pos))).tocsr()
    return np.minimum(dijkstra(graph, False, np.flatnonzero(begin), min_only=True, limit=most), most)


def closed(pos, tris, most=80):
    """The surface without its small holes, which have up to `most` edges. Large ones are where clothes and shoes end."""
    ways = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    key = lambda e: e[:, 0] * len(pos) + e[:, 1]
    edge = ways[~np.isin(key(ways), key(ways[:, ::-1]))]
    # The hole is on the other side of its edges, so its own run backwards.
    after, points, more = dict(zip(edge[:, 1].tolist(), edge[:, 0].tolist())), [pos], [tris]
    count = len(pos)
    while after:
        start, at = after.popitem()
        ring = [start]
        while at != start and at in after:
            ring.append(at)
            at = after.pop(at)
        if at == start and 2 < len(ring) <= most:
            points.append(pos[ring].mean(0)[None])
            more.append(np.stack([ring, np.roll(ring, -1), np.full(len(ring), count)], 1))
            count += 1
    return np.concatenate(points), np.concatenate(more)


def fewer(pos, nor, tris, most, off):
    """Fewer triangles for a part of a surface, whose border stays as it is."""
    index, p, n = tris.astype(np.uint32).ravel(), pos.astype(np.float32), nor.astype(np.float32)
    out, weights = np.zeros_like(index), np.full(3, 0.25, np.float32)
    options = props.meshoptimizer.SIMPLIFY_ERROR_ABSOLUTE | props.meshoptimizer.SIMPLIFY_LOCK_BORDER | props.meshoptimizer.SIMPLIFY_SPARSE
    got = props.SIMPLIFY(out.ctypes, index.ctypes, len(index), p.ctypes, len(p), 12, n.ctypes, 12, weights.ctypes, 3, None, min(most * 3, len(index)), off, options, None)
    return out[:got].astype(np.int64).reshape(-1, 3)


class Person:
    """A pose with the maps of its coarse scan, and a new surface out of its fine one."""

    def __init__(self, name):
        if not (scans.MAPS / f"{name}_light.png").exists():
            scan_maps.make(name)
        self.name, self.coarse, self.fine = name, scans.prepared(name, False), fine_scan(name)
        self.maps = {k: np.asarray(scans.map_of(name, k)) for k in ("mask", "gloss", "light")} | {"color": np.asarray(self.coarse.picture)}
        self.coarse_scene = scan_maps.rays(self.coarse.pos, self.coarse.tris)
        f = self.fine
        # The floor of the scanner is gone in the coarse scan, and goes here.
        _, _, far = closest(self.coarse_scene, f.pos[f.tris].mean(1))
        keep = far < 0.004
        n = len(f.pos)
        pairs = np.concatenate([f.tris[keep][:, [0, 1]], f.tris[keep][:, [1, 2]]])
        _, piece = connected_components(sparse.coo_matrix((np.ones(len(pairs)), pairs.T), (n, n)), False)
        of_face = piece[f.tris[:, 0]]
        keep &= np.bincount(of_face[keep], minlength=piece.max() + 1)[of_face] > 3000
        f.tris, f.corners = f.tris[keep], f.corners[keep]
        without_floor(f)
        if name in PHONES:
            self.without_phone()
        self.fine_scene, self.fine_nor, self.tints = scan_maps.rays(f.pos, f.tris), props.normals(f.pos, f.tris), evened(f)
        self.shape()

    def without_phone(self):
        f = self.fine
        middle, axes = phone_axes(self.name)
        p = f.pos[f.tris].mean(1)
        at = np.abs((p - middle) @ axes.T + [0, 0, PHONE[2] / 2])
        skin = self.of_coarse("mask", p, props.unit(props.normals(f.pos, f.tris)[f.tris].mean(1)))[:, 0]
        # Fingers stay.
        keep = (at > PHONE / 2 + [0.012, 0.012, 0.010]).any(1) | (skin > 0.6)
        f.tris, f.corners = f.tris[keep], f.corners[keep]

    def of_coarse(self, kind, p, n, reach=REACH):
        """What a map of the coarse scan has at places on the surface, from 0 to 1."""
        ids, share = hit(self.coarse_scene, p, n, reach)
        return shown(self.maps[kind], mixed(self.coarse.uv, self.coarse.corners, ids, share)) / 255

    def shape(self):
        """Sets the vertices, the triangles of skin and heads, and those of the rest."""
        f = self.fine
        used, back = np.unique(f.tris, return_inverse=True)
        pos, tris = closed(f.pos[used], back.reshape(-1, 3))
        nor, near = props.normals(pos, tris), links(len(pos), tris)
        mask, self.fur = self.of_coarse("mask", pos, nor), np.zeros(len(pos))
        if self.name in FUR:
            # Fur is where the surface is rough and no skin, around the shoulders.
            mean = nor
            for _ in range(6):
                mean = near @ mean
            rough = 1 - np.linalg.norm(mean, axis=1)
            for _ in range(25):
                rough = near @ rough
            self.fur = np.clip((rough - 0.10) / 0.04, 0, 1) * (1 - mask[:, 0]) * np.clip((pos[:, 1] / pos[:, 1].max() - 0.73) / 0.02, 0, 1)
            self.fur = np.clip(self.evenly(near, self.fur, 40) * 3 - 0.5, 0, 1)
            mask[:, 1] = np.maximum(mask[:, 1], self.fur)
        marks = np.clip(self.of_coarse("gloss", pos, nor)[:, 0] * 4 - 2, 0, 1) * mask[:, 0]
        for _ in range(8):
            marks = np.maximum(near @ marks, marks)
        z_up = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)
        smooth, self.shaved = scan_maps.shaved(z_up(pos), tris, mask[:, 0], marks)
        pos = np.stack([smooth[:, 0], smooth[:, 2], -smooth[:, 1]], 1)
        # Black cloth gives a scanner little to go by, and its surface comes out full of dents.
        ids, share = hit(self.fine_scene, pos, nor)
        light = (shown(self.fine.picture, mixed(self.fine.uv, self.fine.corners, ids, share)) / 255) ** 2.2
        black = hair.smooth((0.04 - self.evenly(near, light.mean(1), 15)) / 0.02) * (1 - self.evenly(near, np.maximum(mask[:, 0], mask[:, 1]))) * (1 - self.fur)
        even = pos
        for _ in range(40):
            even = even + 0.5 * (near @ even - even)
            even = even - 0.51 * (near @ even - even)
        pos = pos + (even - pos) * black[:, None]
        self.shaved = np.maximum(self.shaved, 0.8 * black)
        # Creases in skin are fine lines in the photos. In the shape they get shallower by up to a millimeter.
        was, out = pos, props.normals(pos, tris)
        for _ in range(12):
            pos = pos + out * np.maximum(np.sum((near @ pos - pos) * out, 1), 0)[:, None] * 0.7
        filled = np.linalg.norm(pos - was, axis=1)
        pos = was + (pos - was) * (np.minimum(1, 0.001 / np.maximum(filled, 1e-9)) * np.clip(2 * mask[:, 0] - 1, 0, 1) * (marks < 0.7))[:, None]
        # Scans show hair as lumps, which end in cliffs where bare skin begins. The surface below the strands is even, and leaves
        # the skin without a step: what is bare holds it in place, and hair does so little by little farther from its edge.
        hairy = self.evenly(near, mask[:, 1]) > 0.5
        # Specks on hats and clothes are no hair.
        both = tris[hairy[tris].all(1)]
        _, piece = connected_components(sparse.coo_matrix((np.ones(2 * len(both)), np.concatenate([both[:, :2], both[:, 1:]]).T), near.shape), False)
        hairy &= np.bincount(piece)[piece] > 300
        out, deep = along_edges(pos, tris, hairy, 0.03), along_edges(pos, tris, ~hairy, 0.03)
        free = hairy | (self.evenly(near, mask[:, 0] + mask[:, 1]) > 0.7) & (marks < 0.7)
        # Ears are thin, and larger than locks that hang over skin. More than their edge would lose its shape.
        nor = props.normals(pos, tris)
        _, _, thick = scan_maps.cast(scan_maps.rays(pos, tris), pos - nor * 1e-3, -nor)
        ear = np.clip(self.evenly(near, (thick < 0.025).astype(float), 60) * 4 - 1.6, 0, 1)
        bound = 0.020 - 0.016 * ear
        held = np.where(hairy, 0.04 * np.maximum(hair.smooth((deep - 0.004) / 0.02), self.fur), np.where(free, hair.smooth((out - bound) / 0.006), 1))
        was = pos
        for _ in range(500):
            pos = was * held[:, None] + (near @ pos) * (1 - held[:, None])
        # The photos show what is far above or below the new surface there.
        loose = self.evenly(near, (held < 0.99).astype(float))
        self.reach, self.shaved = REACH + 0.010 * loose, np.maximum(self.shaved, np.clip(loose * 1.5, 0, 1))
        # Hair gets thin towards its edge on the new surface. tools/hair.py is sure of hair above 0.8, and has none below 0.3.
        there = np.maximum(self.of_coarse("mask", pos, props.normals(pos, tris), self.reach)[:, 1], self.fur)
        hairy = self.evenly(near, there) > 0.5
        self.grows = np.clip(0.55 + (along_edges(pos, tris, ~hairy, 0.02) - along_edges(pos, tris, hairy, 0.02)) / 0.024, 0, 1)
        # Fur begins at a seam.
        self.grows[~hairy & (self.evenly(near, self.fur, 60) > 0.02)] = 0
        bare, top = np.maximum(mask[:, 0], mask[:, 1]), pos[:, 1].max()
        bare = np.maximum(bare, np.clip((pos[:, 1] - top + 0.22) / 0.01, 0, 1))
        for _ in range(30):
            bare = near @ bare
        close = bare[tris].mean(1) > 0.4
        self.pos, self.nor = pos, props.normals(pos, tris)
        self.parts = [fewer(pos, self.nor, tris[some], *how) for some, how in zip((close, ~close), TRIANGLES)]
        # The normals of the new surface, on which the normal map lies.
        self.nor = props.normals(pos, np.concatenate(self.parts))

    @staticmethod
    def evenly(near, values, times=8):
        for _ in range(times):
            values = near @ values
        return values

    def baked(self, tris):
        """The layout of a part of the surface, with its maps, and its vertices as a file has them."""
        used, back = np.unique(tris, return_inverse=True)
        pos, nor, tris = self.pos[used], self.nor[used], back.reshape(-1, 3)
        new = scans.Layout(pos, tris, WIDE)
        key, back = np.unique(np.stack([tris.ravel(), new.corners.ravel()], 1), axis=0, return_inverse=True)
        faces, uv = back.reshape(-1, 3), new.uv[key[:, 1]]
        p, n = pos[key[:, 0]], nor[key[:, 0]]
        along = tangents(p, n, uv, faces)
        count, step = len(new.ids), 1 << 20
        color, tint = np.zeros((count, 3), np.float32), np.zeros((count, 3), np.float32)
        slope, maps = np.zeros((count, 2), np.float32), {k: np.zeros((count, 3), np.float32) for k in self.maps}
        # A pixel here covers several of the scan's where the layout is coarser.
        pixel = 1 / new.scale / WIDE
        for i in range(0, count, step):
            some = slice(i, i + step)
            mix = lambda a: np.einsum("nk,nkd->nd", new.share[some], a[faces[new.ids[some]]])
            at, z = mix(p), props.unit(mix(n))
            x = mix(along[:, :3])
            x = props.unit(x - z * np.sum(x * z, 1, keepdims=True))
            reach = mix(self.reach[used][key[:, 0], None])[:, 0]
            y = np.cross(z, x) * np.where(along[faces[new.ids[some]], 3].mean(1) < 0, -1, 1)[:, None]
            for dx, dy in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
                ids, share = hit(self.fine_scene, at + (x * dx + y * dy) * pixel, z, reach)
                color[some] += shown(self.fine.picture, mixed(self.fine.uv, self.fine.corners, ids, share)) / 4
            ids, share = hit(self.fine_scene, at, z, reach)
            tint[some] = np.exp(mixed(self.tints, self.fine.corners, ids, share))
            m = props.unit(mixed(self.fine_nor, self.fine.tris, ids, share))
            up = np.maximum(np.sum(m * z, 1), 0.25)
            slope[some] = np.stack([np.sum(m * x, 1) / up, np.sum(m * y, 1) / up], 1) * (np.sum(m * z, 1) > 0)[:, None]
            for k in maps:
                maps[k][some] = self.of_coarse(k, at, z, reach)
        maps["mask"][:, 1] = np.maximum(maps["mask"][:, 1], new.mix(self.fur[used][:, None], tris)[:, 0])
        maps = {k: new.filled(v) for k, v in maps.items()}
        color = np.minimum(self.repaired(new, new.filled(color), maps.pop("color") * 255) * new.filled(tint), 255)
        shaved = new.filled(new.mix(self.shaved[used][:, None], tris))
        return new, (p, n, along, uv, faces, self.grows[used][key[:, 0]]), color, new.filled(slope) * (1 - shaved), maps

    def repaired(self, new, color, should):
        """Some of the scans' pictures use one place for two parts of the body. `scans.repaired` found those in the coarse one,
        and where the fine one is far from that, it gets its colors."""
        far = np.max([np.abs(ndimage.gaussian_filter(color[..., k] - should[..., k], 6)) for k in range(3)], 0)
        wrong = ndimage.binary_opening(far > 22, iterations=3)
        wrong = ndimage.gaussian_filter(ndimage.binary_dilation(wrong, iterations=12).astype(np.float32), 3)[..., None]
        self.wrong = float((wrong[new.at] > 0.5).mean())
        return color * (1 - wrong) + should * wrong

    def toned(self, light, skin):
        """`scans.unlit` brings dark things to what black cloth gives back, and skin would get too light by that."""
        lum = light @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        return light * (1 - skin * np.clip(0.36 - 0.6 * lum, 0.12, 0.3))[..., None]

    def pictures(self, new, color, slope, maps, geometry, number):
        """The color, the normal map, the gloss and which way hair runs. `number` has the fabric of each pixel."""
        size = 1 / new.scale / WIDE
        color = garments.without_threads(color, number, size)
        as_picture = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
        mask, raw = maps["mask"], as_picture(color / 255)
        picture = as_picture(self.toned(props.linear(scans.with_darks(scans.unlit(raw, as_picture(maps["light"])))), mask[..., 0]) ** (1 / 2.2))
        luma = np.array([0.2126, 0.7152, 0.0722], np.float32)
        p, _, _, uv, faces, grows = geometry
        light, skin, hairy = props.linear(picture), mask[..., 0] * (1 - mask[..., 1]), mask[..., 1]
        if (hairy[new.at] > 0.9).mean() > 0.01:
            # Beside hair, skin is in the shadow of its locks, and the scan has scraps of those on it. It gets the color of the
            # skin farther away, and keeps its pores and single hairs.
            near = lambda a, wide: np.dstack([ndimage.gaussian_filter(a[..., k], wide / size) for k in range(a.shape[2])])
            here = near(light * skin[..., None], 0.0012) / np.maximum(near(skin[..., None], 0.0012), 1e-3)
            _, first, one = np.unique(np.round(p, 6), axis=0, return_index=True, return_inverse=True)
            spread, at = links(len(first), one.ravel()[faces]), np.clip((uv[first] * WIDE).astype(int), 0, WIDE - 1)
            bare = (skin[at[:, 1], at[:, 0]] * (grows[first] < 0.02))[:, None]
            far, known, close = here[at[:, 1], at[:, 0]] * bare, bare, (grows[first] > 0.55).astype(float)[:, None]
            for _ in range(80):
                far, known, close = (0.5 * (a + spread @ a) for a in (far, known, close))
            over = lambda a: new.filled(new.mix(a[one.ravel()], faces))
            far = over((far / np.maximum(known, 1e-6)).astype(np.float32))
            sure = np.clip(known * 1e3, 0, 1)
            much = over(np.clip(grows[first][:, None] * 6, 0, 1) * sure)[..., 0]
            # Scraps that are farther away are lighter than skin, and gray, as only eyes are too.
            hue = lambda a: np.maximum(a[..., 0], 1e-3) / np.maximum(a[..., 2], 1e-3)
            scrap = np.clip(5 * (here @ luma) / np.maximum(far @ luma, 1e-3) - 4.5, 0, 1) * np.clip(3 - 4 * hue(here) / hue(far), 0, 1)
            eyes = np.clip(20 * ndimage.gaussian_filter((maps["gloss"][..., 0] > 0.75).astype(np.float32), 0.003 / size), 0, 1)
            much = np.maximum(much, ndimage.gaussian_filter(scrap, 0.001 / size) * over(sure * np.clip(close * 20, 0, 1))[..., 0]) * skin * (1 - eyes)
            # Single hairs are as light or as dark as the others.
            dark, of_skin = (np.median(light[a > 0.95] @ luma) for a in (hairy, skin))
            detail = np.clip(light / np.maximum(here, 1e-3), 0.65, np.clip(0.8 + dark / of_skin, 1.15, 1.8))
            light = light + (far * detail - light) * much[..., None]
            # Scans of hair have dark pits.
            light = np.maximum(light, 0.5 * near(light, 0.003) * hairy[..., None])
            picture = as_picture(light ** (1 / 2.2))
        # Seams of clothes, pores and lines in skin.
        used = np.zeros((WIDE, WIDE), bool)
        used[new.at] = True
        fine = scan_maps.fine_heights(np.asarray(raw), used, size) * (1 - mask[..., 1])
        slope = slope * (1 - mask[..., 1:2])
        # The sky lights up whatever leans to it in a crease of the skin, since shadows begin a little above the surface.
        lean = np.linalg.norm(slope, axis=-1, keepdims=True)
        slope = slope * (1 + (SKIN_LEAN * np.tanh(lean / SKIN_LEAN) / np.maximum(lean, 1e-6) - 1) * mask[..., :1])
        slope[..., 0] -= ndimage.sobel(fine, 1) / 8 / size
        slope[..., 1] += ndimage.sobel(fine, 0) / 8 / size
        normal = props.unit(np.dstack([slope, np.ones(slope.shape[:2], np.float32)]))
        gloss = maps["gloss"].copy()
        gloss[..., 2] = 0
        half = lambda a: a.reshape(WIDE // 2, 2, WIDE // 2, 2, -1).mean((1, 3))
        out = [picture, as_picture(normal * 0.5 + 0.5), as_picture(half(gloss))]
        hair = np.clip(half(mask)[..., 1] * 2 - 0.5, 0, 1)
        if hair[half(used)[..., 0] > 0.5].mean() > 0.01:
            p, _, _, uv, faces, _ = geometry
            hangs = people.hanging(p, uv, faces, WIDE // 2)
            out.append(people.strands(raw.resize((WIDE // 2, WIDE // 2), Image.BOX), hair, hangs))
        return out


def cut(geometry, metal):
    """What is metal gets triangles of its own. Returns the geometry of the rest and that of the metal."""
    p, n, along, uv, faces, grows = geometry
    of = lambda at: metal[tuple(np.clip((at * len(metal)).astype(int), 0, len(metal) - 1).T[::-1])]
    # Triangles into which one is cut, as the weights of its corners.
    k = 6
    up = [(i, j) for i in range(k) for j in range(k - i)]
    pieces = [((i, j), (i + 1, j), (i, j + 1)) for i, j in up] + [((i + 1, j), (i + 1, j + 1), (i, j + 1)) for i, j in up if i + j < k - 1]
    share = np.array([[(k - i - j, i, j) for i, j in piece] for piece in pieces]) / k
    inside = of(np.einsum("sk,fkc->fsc", share.mean(1), uv[faces]).reshape(-1, 2)).reshape(len(faces), -1)
    some = inside.any(1) & ~inside.all(1)
    small = np.einsum("sck,fkd->fscd", share, np.column_stack([p, n, along, uv, grows])[faces[some]])
    split = lambda a: (a[:, :3], props.unit(a[:, 3:6]), np.column_stack([props.unit(a[:, 6:9]), np.sign(a[:, 9])]), a[:, 10:12], np.arange(len(a)).reshape(-1, 3), a[:, 12])

    def joined(whole, parts):
        q = split(parts.reshape(-1, 13))
        used, back = np.unique(whole, return_inverse=True)
        old = [a[used] for a in (p, n, along, uv)]
        return (*(np.concatenate([a, b]) for a, b in zip(old, q)), np.concatenate([back.reshape(-1, 3), q[4] + len(used)]), np.concatenate([grows[used], q[5]]))

    return joined(faces[~inside.any(1)], small[~inside[some]]), joined(faces[inside.all(1)], small[inside[some]])


def surface(g, geometry, material):
    p, n, along, uv, faces, _ = geometry
    return {
        "attributes": {
            "POSITION": g.floats(p, "VEC3", {"min": p.min(0).tolist(), "max": p.max(0).tolist()}),
            "NORMAL": g.floats(n, "VEC3"),
            "TANGENT": g.floats(along, "VEC4"),
            "TEXCOORD_0": g.floats(uv, "VEC2"),
        },
        "indices": g.add(faces.astype(np.uint32).ravel(), "SCALAR", 5125),
        "material": material,
    }


def of_hair(picture, hairy, size):
    """A picture in which hair has one hue, most of all near its edge, where skin shows between strands, and no light scraps.
    `size` is meters for a pixel."""
    light = props.linear(picture)
    lum = np.maximum(light @ np.array([0.2126, 0.7152, 0.0722], np.float32), 1e-4)
    deep = np.clip((ndimage.gaussian_filter(hairy, 0.006 / size) - 0.6) / 0.38, 0, 1)
    sure = deep > 0.95
    hue, most = np.median(light[sure] / lum[sure][:, None], 0), 1.6 * np.median(lum[sure])
    light = light + (lum[..., None] * hue - light) * (hairy * (1 - 0.6 * deep))[..., None]
    light *= (1 + (np.minimum(most / ndimage.gaussian_filter(lum, 0.0015 / size), 1) - 1) * hairy)[..., None]
    return Image.fromarray((np.clip(light, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))


def grown(name, geometry, picture, paint):
    """Strands on hair that no hat covers: a picture with their colors, which are those of `paint`, one level of them, and
    the picture of what is below them."""
    style, change = HAIR[name.split("-")[0]]
    p, n, _, uv, faces, hairy = geometry
    # tools/hair.py has faces look along +z.
    turn = np.array([-1.0, 1.0, -1.0])
    paint = paint.resize((WIDE // 2, WIDE // 2), Image.BOX)
    colors, (level,), below = hair.cover(p * turn, n * turn, uv, faces, paint, hairy, style, change, sum(name.encode()), hair.DETAILS[:1], picture)
    q, m, along, *rest = level
    return colors, (q * turn, m * turn, np.column_stack([along[:, :3] * turn, along[:, 3]]), *rest), below


def phone(name):
    """The case of a phone and its screen, as positions, normals, places in the picture and triangles."""
    middle, axes = phone_axes(name)
    # Rounded corners, and an edge that is round from the side as well.
    turn = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    side = np.stack([np.cos(turn), np.sin(turn)], 1)
    rings = []
    for a in np.linspace(-np.pi / 2, np.pi / 2, 9):
        radius = 0.010 - PHONE[2] / 2 * (1 - np.cos(a))
        rings.append(np.column_stack([np.sign(side) * (PHONE[:2] / 2 - 0.010) + side * radius, np.full(48, np.sin(a) * PHONE[2] / 2)]))
    p = np.concatenate([[[0, 0, -PHONE[2] / 2]], *rings, [[0, 0, PHONE[2] / 2]]])
    around, last = np.arange(48), len(p) - 1
    after = (around + 1) % 48
    tris = [np.stack([np.zeros(48, int), 1 + after, 1 + around], 1), np.stack([np.full(48, last), last - 48 + around, last - 48 + after], 1)]
    for k in range(8):
        a, b = 1 + k * 48 + around, 1 + k * 48 + after
        tris += [np.stack([a, b, b + 48], 1), np.stack([a, b + 48, a + 48], 1)]
    tris = np.concatenate(tris)
    wide, high = PHONE[:2] / 2 - 0.0035
    glass = np.array([[-wide, -high, 0], [wide, -high, 0], [wide, high, 0], [-wide, high, 0]]) + [0, 0, PHONE[2] / 2 + 0.0002]
    place = lambda q: middle + (q - [0, 0, PHONE[2] / 2]) @ axes
    case = (place(p), props.normals(p, tris) @ axes, np.zeros((len(p), 2)), tris)
    return case, (place(glass), np.tile(axes[2], (4, 1)), np.array([[0, 1], [1, 1], [1, 0], [0, 0]], float), np.array([[0, 1, 2], [0, 2, 3]]))


def screen():
    """A page with a photo and some lines of text, as a phone shows it."""
    img = Image.new("RGB", (256, 544), (236, 238, 242))
    pen = ImageDraw.Draw(img)
    pen.rectangle((0, 0, 256, 56), fill=(250, 250, 252))
    pen.ellipse((14, 20, 42, 48), fill=(96, 130, 190))
    pen.rounded_rectangle((52, 28, 150, 38), 4, fill=(60, 64, 72))
    sky = np.linspace(0, 1, 200)[:, None, None] * np.array([70, 30, -50]) + np.array([120, 160, 215])
    img.paste(Image.fromarray(np.broadcast_to(sky, (200, 256, 3)).astype(np.uint8)), (0, 64))
    pen.polygon([(0, 264), (0, 205), (70, 160), (130, 215), (190, 175), (256, 225), (256, 264)], fill=(52, 70, 66))
    for y, w in ((284, 200), (304, 224), (324, 150), (364, 214), (384, 186), (404, 226), (424, 90)):
        pen.rounded_rectangle((16, y, 16 + w, y + 9), 4, fill=(120, 126, 136))
    pen.rounded_rectangle((16, 460, 240, 500), 18, fill=(66, 122, 214))
    return img


def phone_axes(name):
    """The middle of a phone's front, and its ways to the right, to the top and out of the screen."""
    middle, up, out = (np.array(x) for x in PHONES[name])
    out = props.unit(out)
    up = props.unit(up - out * (up @ out))
    return middle, np.stack([np.cross(up, out), up, out])


def make(job):
    name, called, to = job
    person, g, meshes, off, strands = Person(name), Gltf("tools/standing.py"), [], [], None
    low = person.pos[np.unique(np.concatenate(person.parts))].min(0)
    high = person.pos[np.unique(np.concatenate(person.parts))].max(0)
    middle = np.array([(low[0] + high[0]) / 2, low[1], (low[2] + high[2]) / 2])
    g.g |= {"materials": [], "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}]}
    baked = []
    for tris in person.parts:
        baked.append(person.baked(tris))
        off.append(person.wrong)
    known = json.loads(joints.FILE.read_text())
    body = np.array((known[name] if name in known else joints.find(name))["body"]) * [-1, 1, -1] - middle
    as_bytes = lambda a: np.clip(a, 0, 255).astype(np.uint8)
    parts = [dict(pos=x[0] - middle, nor=x[1], uv=x[3], tris=x[4], color=as_bytes(color), mask=as_bytes(maps["mask"] * 255)) for _, x, color, _, maps in baked]
    for part, (new, geometry, color, slope, maps), (fabric, metal, clothed) in zip(("near", "clothes"), baked, garments.find(name, parts, body)):
        wide = lambda a: a.repeat(WIDE // len(a), 0).repeat(WIDE // len(a), 1)
        # Skin ends where a garment begins.
        maps["mask"][..., 0] *= ~wide(clothed)
        maps["gloss"][..., 1] *= ~wide(clothed)
        number = fabric[..., 0] // 16
        pictures = person.pictures(new, color, slope, maps, geometry, wide(number))
        if part == "near" and name.split("-")[0] in HAIR:
            colors, strands, pictures[0] = grown(name, geometry, pictures[0], of_hair(pictures[0], maps["mask"][..., 1], 1 / new.scale / WIDE))
        kinds = [dict(format="JPEG", quality=93, subsampling=0)] * 2 + [dict(format="PNG")] * 3
        texture = [{"index": g.picture(img, **how)} for img, how in zip([*pictures[:3], Image.fromarray(fabric), *pictures[3:]], kinds)]
        look = {"layer": "body", "gloss": texture[2], "fabrics": texture[3], "threads": "flat"} | ({"strands": texture[4]} if len(texture) > 4 else {})
        g.g["materials"].append({"name": f"{name}_{part}", "extras": look, "normalTexture": texture[1], "pbrMetallicRoughness": {"baseColorTexture": texture[0], "metallicFactor": 0.0, "roughnessFactor": 0.8}})
        geometry = (geometry[0] - middle, *geometry[1:])
        soft = garments.fuzz(*geometry[:2], *geometry[3:5], number, sum(name.encode()))
        plain, shiny = cut(geometry, metal) if metal.any() else (geometry, None)
        meshes.append(surface(g, plain, len(g.g["materials"]) - 1))
        if shiny is not None:
            g.g["materials"].append({"name": f"{name}_{part}_metal", "normalTexture": texture[1], "pbrMetallicRoughness": {"baseColorTexture": texture[0], "metallicFactor": 1.0, "roughnessFactor": 0.35}})
            meshes.append(surface(g, shiny, len(g.g["materials"]) - 1))
        if soft:
            g.g["materials"].append({"name": f"{name}_{part}_fibers", "doubleSided": True, "extras": {"layer": "strands"}, "pbrMetallicRoughness": {"baseColorTexture": texture[0], "metallicFactor": 0.0, "roughnessFactor": 0.5}})
            meshes.append(hair.strands_of(g, soft))
    if strands:
        look = {"baseColorTexture": {"index": g.picture(colors, format="PNG")}, "metallicFactor": 0.0, "roughnessFactor": 0.4}
        g.g["materials"].append({"name": f"{name}_strands", "doubleSided": True, "extras": {"layer": "strands"}, "pbrMetallicRoughness": look})
        meshes.append(hair.strands_of(g, (strands[0] - middle, *strands[1:])))
    if name in PHONES:
        # White as a screen has it, under the tint that the engine gives to all lamps.
        glow = SCREEN_GLOW / (np.pi * 1000) / 0.6 * np.array([0.92, 1.0, 1.12]) / [1.0, 0.745, 0.473]
        looks = [
            {"name": f"{name}_case", "pbrMetallicRoughness": {"baseColorFactor": [0.012, 0.012, 0.014, 1], "metallicFactor": 0.0, "roughnessFactor": 0.35}},
            {"name": f"{name}_screen", "extras": {"shines": "screen"}, "emissiveFactor": glow.tolist(), "emissiveTexture": {"index": g.picture(screen(), format="PNG")}, "pbrMetallicRoughness": {"baseColorFactor": [0.006, 0.006, 0.007, 1], "metallicFactor": 0.0, "roughnessFactor": 0.06}},
        ]
        for look, (p, n, uv, faces) in zip(looks, phone(name)):
            p = p - middle
            g.g["materials"].append(look)
            meshes.append({
                "attributes": {
                    "POSITION": g.floats(p, "VEC3", {"min": p.min(0).tolist(), "max": p.max(0).tolist()}),
                    "NORMAL": g.floats(n, "VEC3"),
                    "TEXCOORD_0": g.floats(uv, "VEC2"),
                },
                "indices": g.add(faces.astype(np.uint32).ravel(), "SCALAR", 5125),
                "material": len(g.g["materials"]) - 1,
            })
    g.g["meshes"] = [{"primitives": meshes}]
    to.mkdir(parents=True, exist_ok=True)
    g.save_glb(to / f"{called}.glb")
    size = ", ".join(f"{x:.3f}" for x in high - low)
    put(to / f"{called}.ts", f'import {{ model }} from "ichor"\n\nexport default model({{ size: [{size}], file: "{called}.glb", credit: "{CREDIT}" }})\n'.encode())
    return f"{name}: {' + '.join(str(len(t)) for t in person.parts)} triangles, {(to / f'{called}.glb').stat().st_size / 1e6:.0f} MB, size {size}, painted {off[0]:.3f} {off[1]:.3f}"


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("poses", nargs="*", default=[f"{pose}={name}" for pose, name in STILL.items()])
    a.add_argument("--out", type=pathlib.Path, default=scans.ROOT / "games/still/assets")
    a = a.parse_args()
    jobs = [(pose, name or pose, a.out) for pose, _, name in (p.partition("=") for p in a.poses)]
    garments.check([pose for pose, _, _ in jobs])
    with futures.ProcessPoolExecutor(min(3, len(jobs)), multiprocessing.get_context("spawn")) as pool:
        garments.told([pool.submit(make, job) for job in jobs])


if __name__ == "__main__":
    main()
