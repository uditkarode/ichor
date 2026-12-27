"""Clothes that hang over chairs or lie in heaps: flat pieces that are sewn together and then fall until they rest.

A `Cloth` collects pieces, which are grids of points. `sew` joins their edges, `fall` lets gravity pull at them, and
`surface` gives triangles with some thickness. Lengths are in meters, y is up.
"""
import math

import numba
import numpy as np
from scipy.ndimage import gaussian_filter1d, zoom
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

STEP = 0.0115  # between two points of a grid


class Solid:
    """What cloth lies on: the distance to the surface of triangles, in a grid of cells."""

    def __init__(self, triangles, cell=0.006, margin=0.06):
        t = np.asarray(triangles, np.float64)
        rng = np.random.default_rng(0)
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
        count = np.maximum((area / 0.0025**2).astype(int), 1)
        a, b = rng.random((2, count.sum()))
        a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
        t = np.repeat(t, count, 0)
        points = t[:, 0] + a[:, None] * (t[:, 1] - t[:, 0]) + b[:, None] * (t[:, 2] - t[:, 0])
        self.lo, self.cell = points.min(0) - margin, cell
        size = np.ceil((points.max(0) + margin - self.lo) / cell).astype(int) + 1
        at = np.stack(np.meshgrid(*(np.arange(n) * cell for n in size), indexing="ij"), -1).reshape(-1, 3) + self.lo
        self.far = cKDTree(points).query(at, distance_upper_bound=margin, workers=-1)[0]
        self.far = np.minimum(self.far, margin).reshape(size).astype(np.float64)


def capsule(a, b, radius, rings=24):
    """Triangles of a thick line with round ends, such as a thigh."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    x = np.cross(d, (0.3, 1.0, 0.2))
    x /= np.linalg.norm(x)
    y = np.cross(d, x)
    s, t = np.linspace(-np.pi / 2, np.pi / 2, rings), np.linspace(0, 2 * np.pi, rings)
    s, t = np.meshgrid(s, t, indexing="ij")
    p = np.where((s < 0)[..., None], a, b) + radius * (np.cos(s) * np.cos(t))[..., None] * x + radius * (np.cos(s) * np.sin(t))[..., None] * y + radius * np.sin(s)[..., None] * d
    return p.reshape(-1, 3)[cells(rings - 1, rings - 1)]


def cells(rows, cols):
    """The triangles of a grid with so many cells."""
    i = np.arange((rows + 1) * (cols + 1)).reshape(rows + 1, cols + 1)
    a, b, c, d = (v.ravel() for v in (i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]))
    return np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])


@numba.njit(fastmath=True)
def _distance(far, lo, cell, p):
    q = (p - lo) / cell
    i, j, k = int(math.floor(q[0])), int(math.floor(q[1])), int(math.floor(q[2]))
    if i < 0 or j < 0 or k < 0 or i >= far.shape[0] - 1 or j >= far.shape[1] - 1 or k >= far.shape[2] - 1:
        return 1.0, 0.0, 0.0, 0.0
    u, v, w = q[0] - i, q[1] - j, q[2] - k
    c = far[i:i + 2, j:j + 2, k:k + 2]
    x0 = (c[0, 0, 0] * (1 - v) + c[0, 1, 0] * v) * (1 - w) + (c[0, 0, 1] * (1 - v) + c[0, 1, 1] * v) * w
    x1 = (c[1, 0, 0] * (1 - v) + c[1, 1, 0] * v) * (1 - w) + (c[1, 0, 1] * (1 - v) + c[1, 1, 1] * v) * w
    y0 = (c[0, 0, 0] * (1 - u) + c[1, 0, 0] * u) * (1 - w) + (c[0, 0, 1] * (1 - u) + c[1, 0, 1] * u) * w
    y1 = (c[0, 1, 0] * (1 - u) + c[1, 1, 0] * u) * (1 - w) + (c[0, 1, 1] * (1 - u) + c[1, 1, 1] * u) * w
    z0 = (c[0, 0, 0] * (1 - u) + c[1, 0, 0] * u) * (1 - v) + (c[0, 1, 0] * (1 - u) + c[1, 1, 0] * u) * v
    z1 = (c[0, 0, 1] * (1 - u) + c[1, 0, 1] * u) * (1 - v) + (c[0, 1, 1] * (1 - u) + c[1, 1, 1] * u) * v
    gx, gy, gz = x1 - x0, y1 - y0, z1 - z0
    size = math.sqrt(gx * gx + gy * gy + gz * gz) + 1e-12
    return x0 * (1 - u) + x1 * u, gx / size, gy / size, gz / size


@numba.njit(fastmath=True)
def _fall(x, edges, rest, soft, held, far, lo, cell, steps, dt, thick, near, grip, drag, calm):
    n = len(x)
    v = np.zeros_like(x)
    old = np.empty_like(x)
    slots = 1 << 15
    first = np.empty(slots + 1, np.int64)
    order = np.empty(n, np.int64)
    key = np.empty(n, np.int64)
    a = soft / (dt * dt)
    for step in range(steps):
        slow = drag if step < steps - calm else drag * 6
        for i in range(n):
            for k in range(3):
                old[i, k] = x[i, k]
                if held[i]:
                    continue
                v[i, k] *= 1 - slow * dt
                if k == 1:
                    v[i, k] -= 9.81 * dt
                x[i, k] += v[i, k] * dt
        for turn in range(3):
            for m in range(len(edges)):
                i, j = edges[m]
                dx, dy, dz = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]
                long = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-12
                wi, wj = 0.0 if held[i] else 1.0, 0.0 if held[j] else 1.0
                if wi + wj == 0:
                    continue
                s = (long - rest[m]) / long / (wi + wj + a[m])
                x[i, 0] -= wi * s * dx
                x[i, 1] -= wi * s * dy
                x[i, 2] -= wi * s * dz
                x[j, 0] += wj * s * dx
                x[j, 1] += wj * s * dy
                x[j, 2] += wj * s * dz
        # Points that are not neighbors keep their distance, so that folds lie on each other.
        first[:] = 0
        for i in range(n):
            q0, q1, q2 = int(math.floor(x[i, 0] / near)), int(math.floor(x[i, 1] / near)), int(math.floor(x[i, 2] / near))
            key[i] = ((q0 * 73856093) ^ (q1 * 19349663) ^ (q2 * 83492791)) & (slots - 1)
            first[key[i] + 1] += 1
        for s in range(slots):
            first[s + 1] += first[s]
        for i in range(n):
            order[first[key[i]]] = i
            first[key[i]] += 1
        for s in range(slots, 0, -1):
            first[s] = first[s - 1]
        first[0] = 0
        for i in range(n):
            q0, q1, q2 = int(math.floor(x[i, 0] / near)), int(math.floor(x[i, 1] / near)), int(math.floor(x[i, 2] / near))
            for e0 in range(q0 - 1, q0 + 2):
                for e1 in range(q1 - 1, q1 + 2):
                    for e2 in range(q2 - 1, q2 + 2):
                        h = ((e0 * 73856093) ^ (e1 * 19349663) ^ (e2 * 83492791)) & (slots - 1)
                        for s in range(first[h], first[h + 1]):
                            j = order[s]
                            if j <= i:
                                continue
                            dx, dy, dz = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]
                            long2 = dx * dx + dy * dy + dz * dz
                            if long2 >= near * near or long2 < 1e-14:
                                continue
                            long = math.sqrt(long2)
                            push = 0.5 * (near - long) / long
                            # They also drag each other along.
                            for k in range(3):
                                d = (dx, dy, dz)[k] * push
                                rub = 0.12 * ((x[i, k] - old[i, k]) - (x[j, k] - old[j, k]))
                                if not held[i]:
                                    x[i, k] += d - rub
                                if not held[j]:
                                    x[j, k] -= d - rub
        for i in range(n):
            if held[i]:
                continue
            d, nx, ny, nz = _distance(far, lo, cell, x[i])
            deep = thick - d
            if x[i, 1] < thick and thick - x[i, 1] > deep:
                deep, nx, ny, nz = thick - x[i, 1], 0.0, 1.0, 0.0
            if deep > 0:
                x[i, 0] += deep * nx
                x[i, 1] += deep * ny
                x[i, 2] += deep * nz
                tx, ty, tz = x[i, 0] - old[i, 0], x[i, 1] - old[i, 1], x[i, 2] - old[i, 2]
                off = tx * nx + ty * ny + tz * nz
                tx, ty, tz = tx - off * nx, ty - off * ny, tz - off * nz
                slide = math.sqrt(tx * tx + ty * ty + tz * tz) + 1e-12
                stop = min(1.0, grip * (deep + 2e-5) / slide)
                x[i, 0] -= stop * tx
                x[i, 1] -= stop * ty
                x[i, 2] -= stop * tz
        for i in range(n):
            size = 0.0
            for k in range(3):
                v[i, k] = (x[i, k] - old[i, k]) / dt
                size += v[i, k] ** 2
            if size > 9.0:
                for k in range(3):
                    v[i, k] *= 3.0 / math.sqrt(size)
    return x


class Piece:
    def __init__(self, first, shape, looks, along, flip):
        self.index = first + np.arange(shape[0] * shape[1]).reshape(shape)
        self.looks, self.along, self.flip = looks, along, flip


class Cloth:
    def __init__(self):
        self.points, self.pieces, self.seams, self.count = [], [], [], 0

    def piece(self, wide, long, place, looks, along=1, narrow=lambda t: 1.0, flip=False):
        """A rectangle. `place(s, t)` tells where it starts, for meters across and down. `looks(s, t)` gives the number of the
        look of a place. `narrow` tells how wide it is at a share of the way down, as a factor. Its outside is where across, down
        and out make a right hand, or a left one with `flip`."""
        n, m = max(round(wide / STEP), 1) + 1, max(round(long / STEP), 1) + 1
        s, t = np.meshgrid(np.arange(n) * STEP, np.arange(m) * STEP, indexing="ij")
        p = Piece(self.count, (n, m), looks, along, flip)
        p.narrow = np.array([narrow(k / (m - 1)) for k in range(m)])
        self.points.append(np.asarray(place(s, t), np.float64).reshape(-1, 3))
        self.pieces.append(p)
        self.count += n * m
        return p

    def sew(self, a, b):
        """Joins two lines of points, each as (piece, row, column) slices of an index."""
        a, b = np.ravel(a), np.ravel(b)
        assert len(a) == len(b), (len(a), len(b))
        self.seams.append(np.stack([a, b], 1))

    def fall(self, solid, seconds=2.5, stiff=1.0, thick=0.006, grip=0.6, hold=(), drag=0.6, seed=1):
        """`stiff` is how much it minds folds, from 0.2 for silk to 10 for leather."""
        rng = np.random.default_rng(seed)
        x = np.concatenate(self.points)
        s = np.concatenate(self.seams) if self.seams else np.zeros((0, 2), int)
        _, self.to = connected_components(coo_matrix((np.ones(len(s)), (s[:, 0], s[:, 1])), shape=(len(x), len(x))), directed=False)
        x = np.stack([np.bincount(self.to, x[:, k]) for k in range(3)], 1) / np.bincount(self.to)[:, None]
        edges, rest, soft = [], [], []
        for p in self.pieces:
            i, w = p.index, p.narrow
            wide = np.broadcast_to(w, i.shape) * STEP

            def link(a, b, long, give):
                edges.append(np.stack([a.ravel(), b.ravel()], 1))
                rest.append(np.broadcast_to(long, a.shape).ravel())
                soft.append(np.full(a.size, give))

            link(i[:-1], i[1:], wide[:-1], 1e-8)
            link(i[:, :-1], i[:, 1:], STEP, 1e-8)
            across = np.hypot((wide[:-1, 1:] + wide[:-1, :-1]) / 2, STEP)
            link(i[:-1, :-1], i[1:, 1:], across, 4e-6)
            link(i[1:, :-1], i[:-1, 1:], across, 4e-6)
            link(i[:-2], i[2:], 2 * wide[:-2], 6e-5 / stiff)
            link(i[:, :-2], i[:, 2:], 2 * STEP, 6e-5 / stiff)
        edges, rest, soft = self.to[np.concatenate(edges)], np.concatenate(rest), np.concatenate(soft)
        keep = edges[:, 0] != edges[:, 1]
        order = rng.permutation(np.nonzero(keep)[0])
        held = np.zeros(len(x), bool)
        held[self.to[np.asarray(hold, int)]] = True
        x += rng.normal(0, 0.0004, x.shape)
        steps = int(seconds * 600)
        self.x = _fall(x, edges[order].astype(np.int64), rest[order], soft[order], held, solid.far, solid.lo, solid.cell, steps, 1 / 600, thick, 0.82 * STEP, grip, drag, steps // 4)
        return self

    def surface(self, thickness, fine=2):
        """For each look the points, normals, meters along the cloth and triangles: first of the outside of the pieces, which is
        where they turn counterclockwise, then of the inside, then of the rims."""
        sheets, whole = [], []
        for p in self.pieces:
            g = self.x[self.to[p.index]]
            g = np.stack([zoom(g[..., k], [(fine * (n - 1) + 1) / n for n in g.shape[:2]], order=3, mode="nearest", grid_mode=False) for k in range(3)], -1)
            whole.append(g)
        p = np.concatenate([g.reshape(-1, 3) for g in whole])
        # Edges that are sewn together share their normals.
        same = np.unique(np.round(p, 5), axis=0, return_inverse=True)[1].ravel()
        tris, first = [], 0
        for piece, g in zip(self.pieces, whole):
            q = cells(g.shape[0] - 1, g.shape[1] - 1)
            tris.append(first + (q[:, ::-1] if piece.flip else q))
            first += g.shape[0] * g.shape[1]
        t = np.concatenate(tris)
        n = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        n = np.stack([np.bincount(same[t].T.ravel(), np.tile(n[:, k], 3), same.max() + 1) for k in range(3)], 1)[same]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        # An edge that only one triangle has is a rim.
        pairs = np.sort(np.stack([same[t].T.ravel(), same[t][:, [1, 2, 0]].T.ravel()], 1), 1)
        back = np.unique(pairs, axis=0, return_inverse=True)[1].ravel()
        lone = np.split((np.bincount(back)[back] == 1).reshape(3, -1).T, np.cumsum([len(q) for q in tris])[:-1])
        first = 0
        for piece, g, q, free in zip(self.pieces, whole, tris, lone):
            rows, cols = g.shape[:2]
            s, d = np.meshgrid(np.arange(rows) * STEP / fine, np.arange(cols) * STEP / fine, indexing="ij")
            uv = np.stack([s, d] if piece.along else [d, s], -1).reshape(-1, 2)
            here = slice(first, first + rows * cols)
            middle = np.stack([s.ravel()[q - first].mean(1), d.ravel()[q - first].mean(1)], 1)
            look = np.broadcast_to(piece.looks(middle[:, 0], middle[:, 1]), len(q))
            sheets.append((p[here], n[here], uv, q - first, look, free))
            first += rows * cols
        out = []
        for pos, nor, uv, q, look, free in sheets:
            for k in np.unique(look):
                f = q[look == k]
                out.append((int(k), "outside", pos + nor * thickness / 2, nor, uv, f))
                out.append((int(k), "inside", pos - nor * thickness / 2, -nor, uv * (-1, 1), f[:, ::-1]))
                e = np.concatenate([np.stack([q[look == k][:, a], q[look == k][:, b]], 1)[free[look == k][:, a]] for a, b in ((0, 1), (1, 2), (2, 0))])
                if len(e):
                    # A round hem: its normals turn from the outside to the inside.
                    a, b = e.T
                    way = np.cross(pos[b] - pos[a], (nor[a] + nor[b]) / 2)
                    way /= np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-12)
                    ring = np.linspace(-np.pi / 2, np.pi / 2, 5)
                    pts, nrm, tex, tri = [], [], [], []
                    for j, r in enumerate(ring):
                        for end in (a, b):
                            m = nor[end] * -np.sin(r) + way * np.cos(r)
                            pts.append(pos[end] + m * thickness / 2)
                            nrm.append(m)
                            tex.append(uv[end] + (0, j * thickness / 3))
                    c = len(a)
                    for j in range(len(ring) - 1):
                        w, z = np.arange(c) + 2 * j * c, np.arange(c) + (2 * j + 1) * c
                        tri += [np.stack([z, w, w + 2 * c], 1), np.stack([z, w + 2 * c, z + 2 * c], 1)]
                    out.append((int(k), "rim", np.concatenate(pts), np.concatenate(nrm), np.concatenate(tex), np.concatenate(tri)))
        return out

    def line(self, index, lift=0.0, fine=4):
        """Where some points of a piece ended, as a smooth line, `lift` above the outside."""
        p = next(p for p in self.pieces if p.index.min() <= np.min(index) <= p.index.max())
        g = self.x[self.to[p.index]]
        n = np.cross(np.gradient(g, axis=0), np.gradient(g, axis=1)) * (-1 if p.flip else 1)
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-12)
        q = (g + n * lift).reshape(-1, 3)[np.ravel(index) - p.index[0, 0]]
        q = np.stack([zoom(q[:, k], (fine * (len(q) - 1) + 1) / len(q), order=3, mode="nearest") for k in range(3)], 1)
        return gaussian_filter1d(q, fine / 2, axis=0, mode="nearest")


def garment(place, wide, long, sleeve, arm, looks, neck=0.17, cuff=0.62, open_=True, collar=0.0, gather=1.0):
    """A cardigan, a jacket or a sweater, as it lies flat on a table: `place(x, y, z)` takes x to its left, y down from the
    shoulders, and z of 1 for its back and -1 for its front. `looks(part, s, t)` gives the look of a place in the parts back,
    front, sleeve and collar."""
    c = Cloth()
    snap = lambda v, even=False: (round(v / STEP / 2) * 2 if even else round(v / STEP)) * STEP
    wide, long, sleeve, arm, neck = snap(wide / 2) * 2, snap(long), snap(sleeve), snap(arm), snap(neck / 2) * 2
    narrow = (lambda t: 1 + (gather - 1) * np.clip((t - 0.8) * 5, 0, 1))
    count = lambda v: round(v / STEP)
    back = c.piece(wide, long, lambda s, t: place(s - wide / 2, t, np.ones_like(s)), lambda s, t: looks("back", s, t), narrow=narrow)
    side = count((wide - neck) / 2) + 1
    if open_:
        half = count(wide / 2) + 1
        left = c.piece(wide / 2, long, lambda s, t: place(s - wide / 2, t, -np.ones_like(s)), lambda s, t: looks("front", s, t), narrow=narrow, flip=True)
        right = c.piece(wide / 2, long, lambda s, t: place(s, t, -np.ones_like(s)), lambda s, t: looks("front", wide / 2 - s, t), narrow=narrow, flip=True)
        fronts = [(left.index[:, :], 0, slice(0, side)), (right.index[:, :], half - 1, slice(half - side, half))]
        c.fronts = (left, right)
    else:
        front = c.piece(wide, long, lambda s, t: place(s - wide / 2, t, -np.ones_like(s)), lambda s, t: looks("front", s, t), narrow=narrow, flip=True)
        fronts = [(front.index, 0, slice(0, side)), (front.index, front.index.shape[0] - 1, slice(front.index.shape[0] - side, front.index.shape[0]))]
        c.fronts = (front,)
    c.back, c.sleeves = back, []
    na = count(arm)
    for sign, (f, edge, top), own, own_top in ((-1, fronts[0], 0, slice(0, side)), (1, fronts[1], back.index.shape[0] - 1, slice(back.index.shape[0] - side, back.index.shape[0]))):
        c.sew(back.index[own_top, 0], f[top, 0])
        c.sew(back.index[own, na:], f[edge, na:])

        def tube(s, t, sign=sign):
            down = np.where(s <= arm, s, 2 * arm - s)
            thin = 1 + (cuff - 1) * t / sleeve
            return place(sign * (wide / 2 + t), arm / 2 + (down - arm / 2) * thin, np.where(s <= arm, 1.0, -1.0) * np.where((s < STEP / 2) | (abs(s - arm) < STEP / 2) | (s > 2 * arm - STEP / 2), 0, 1))

        p = c.piece(2 * arm, sleeve, tube, lambda s, t: looks("sleeve", s, t), narrow=lambda t: 1 + (cuff - 1) * t, flip=sign > 0)
        c.sew(p.index[0], p.index[-1])
        c.sew(p.index[: na + 1, 0], back.index[own, : na + 1])
        c.sew(p.index[na:, 0], f[edge, : na + 1][::-1])
        c.sleeves.append(p)
    if collar:
        p = c.piece(neck, collar, lambda s, t: place(s - neck / 2, -t, np.ones_like(s)), lambda s, t: looks("collar", s, t), flip=True)
        c.sew(p.index[:, 0], back.index[side - 1: side - 1 + p.index.shape[0], 0])
        c.collar = p
    return c
