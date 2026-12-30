"""Shapes made of triangles, for scripts that build scenes: boxes, tubes, turned and swept lines, and sheets.

A `Bag` collects triangles by the name of their material. Lengths are in meters, y is up. Texture coordinates are in meters
as well, unless a shape says otherwise, so that a material can say how large its picture is.
"""
import numpy as np


def unit(v):
    v = np.asarray(v, np.float64)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def turn_y(degrees):
    """The matrix that turns clockwise as seen from above, so that -z goes to the right at 90."""
    a = np.radians(degrees)
    return np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])


def tilt(axis, degrees):
    x, y, z = unit(axis)
    a = np.radians(degrees)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


class Frame:
    """Axes with an origin: `at(a, h, o)` is a point `a` along, `h` up and `o` out."""

    def __init__(self, origin, along, out, up=(0, 1, 0)):
        self.origin, self.along, self.out, self.up = (np.asarray(v, np.float64) for v in (origin, along, out, up))

    def at(self, a, h, o=0.0):
        a, h, o = np.broadcast_arrays(np.asarray(a, np.float64), h, o)
        return self.origin + a[..., None] * self.along + h[..., None] * self.up + o[..., None] * self.out


class Surface(tuple):
    """Positions, normals, texture coordinates and triangles. What the wind bends also has `pivot`, the point that holds the leaf or the
    hem of each vertex, and a hem has `along`, the way its held edge runs, with the free side to the left seen from above."""
    pivot = along = None

    def held(self, pivot, along=None):
        """The same with what holds it: one point for each vertex, and one way for all."""
        self.pivot = np.asarray(pivot, np.float64).reshape(-1, 3)
        self.along = None if along is None else np.broadcast_to(np.asarray(along, np.float64), self.pivot.shape)
        if len(self.pivot) != len(self[0]):
            raise ValueError(f"{len(self[0])} vertices are held at {len(self.pivot)} points")
        return self


class Bag:
    def __init__(self):
        self.parts = {}

    def add(self, material, pos, nor, uv, tris, pivot=None, along=None):
        piece = Surface((np.asarray(pos, np.float64).reshape(-1, 3), np.asarray(nor, np.float64).reshape(-1, 3), np.asarray(uv, np.float64).reshape(-1, 2), np.asarray(tris, np.int64).reshape(-1, 3)))
        self.parts.setdefault(material, []).append(piece if pivot is None else piece.held(pivot, along))

    def take(self, other, turn=None, move=(0, 0, 0), size=1.0, names=None):
        """Adds what is in another bag, turned, scaled and moved, under other names of materials if `names` has them."""
        turn = np.eye(3) if turn is None else np.asarray(turn)
        for m, parts in other.parts.items():
            for part in parts:
                p, n, uv, t = part
                pivot, along = None if part.pivot is None else part.pivot * size @ turn.T + np.asarray(move), None if part.along is None else part.along @ turn.T
                self.add((names or {}).get(m, m), p * size @ turn.T + np.asarray(move), n @ turn.T, uv, t, pivot, along)
        return self

    def split(self, material, other, test):
        """Gives `other` as material to the triangles of `material` whose normal passes `test`."""
        for part in self.parts.pop(material):
            p, n, uv, t = part
            one = test(n[t].mean(1))
            for name, some in ((material, t[~one]), (other, t[one])):
                if len(some):
                    self.add(name, p, n, uv, some, part.pivot, part.along)

    def merged(self):
        out = {}
        for m, parts in self.parts.items():
            first = np.cumsum([0] + [len(p[0]) for p in parts[:-1]])
            out[m] = Surface([*(np.concatenate([p[k] for p in parts]) for k in range(3)), np.concatenate([p[3] + f for p, f in zip(parts, first)])])
            # Beside something that the wind bends, what nothing holds stays where it is.
            if any(p.pivot is not None for p in parts):
                hem = any(p.along is not None for p in parts)
                out[m].held(np.concatenate([p[0] if p.pivot is None else p.pivot for p in parts]), np.concatenate([np.zeros_like(p[0]) if p.along is None else p.along for p in parts]) if hem else None)
        return out

    def triangles(self):
        return sum(len(p[3]) for parts in self.parts.values() for p in parts)

    def top(self):
        """How high the highest point is."""
        return float(max(p[0][:, 1].max() for parts in self.parts.values() for p in parts))

    # --- Flat things

    def quad(self, material, a, b, c, d, uv=None, pivot=None):
        """Four corners, counterclockwise as seen from the front. A leaf turns about `pivot` in the wind."""
        p = np.array([a, b, c, d], np.float64)
        n = unit(np.cross(p[1] - p[0], p[3] - p[0]))
        if uv is None:
            w, h = np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[3] - p[0])
            uv = [(0, h), (w, h), (w, 0), (0, 0)]
        self.add(material, p, np.repeat(n[None], 4, 0), uv, [(0, 1, 2), (0, 2, 3)], None if pivot is None else np.repeat([pivot], 4, 0))

    def box(self, material, frame, a, h, o, edge=0.0, skip="", uv=None):
        """A box between two values along each axis of a frame, with edges cut by `edge`. `skip` names sides to leave out, by
        the letters a, h and o in small for the low side and large for the high one. `uv` makes texture coordinates of the
        values along the axes."""
        (a0, a1), (h0, h1), (o0, o1) = (sorted(x) for x in (a, h, o))
        lo, hi = np.array([a0, h0, o0]), np.array([a1, h1, o1])
        e = min(edge, 0.49 * float((hi - lo).min()))
        axes = np.array([frame.along, frame.up, frame.out])
        flip = np.dot(np.cross(axes[0], axes[1]), axes[2]) < 0

        def face(points, normal):
            p, n = np.array(points), unit(np.asarray(normal, np.float64))
            if np.dot(np.cross(p[1] - p[0], p[2] - p[0]), n) < 0:
                p = p[::-1]
            order = [(0, 1, 2), (0, 2, 3)] if len(p) == 4 else [(0, 1, 2)]
            if flip:
                order = [t[::-1] for t in order]
            k = int(np.argmax(np.abs(n)))
            i, j = [(2, 1), (0, 2), (0, 1)][k]
            t = np.stack([p[:, i], -p[:, j]], 1) if uv is None else uv(p[:, 0], p[:, 1], p[:, 2])
            self.add(material, frame.origin + p @ axes, np.repeat((n @ axes)[None], len(p), 0), t, order)

        names = "aho"
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            for s, at in ((-1, lo[k]), (1, hi[k])):
                if (names[k] if s < 0 else names[k].upper()) in skip:
                    continue
                pts = []
                for x, y in ((lo[i] + e, lo[j] + e), (hi[i] - e, lo[j] + e), (hi[i] - e, hi[j] - e), (lo[i] + e, hi[j] - e)):
                    p = np.zeros(3)
                    p[k], p[i], p[j] = at, x, y
                    pts.append(p)
                n = np.zeros(3)
                n[k] = s
                face(pts, n)
        if e <= 0:
            return
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            for si in (-1, 1):
                for sj in (-1, 1):
                    ei, ej = (lo[i] if si < 0 else hi[i]), (lo[j] if sj < 0 else hi[j])
                    pts = []
                    for at, first in ((lo[k] + e, True), (hi[k] - e, True), (hi[k] - e, False), (lo[k] + e, False)):
                        p = np.zeros(3)
                        p[k], p[i], p[j] = at, (ei if first else ei - si * e), (ej - sj * e if first else ej)
                        pts.append(p)
                    n = np.zeros(3)
                    n[i], n[j] = si, sj
                    face(pts, n)

    def profile(self, material, frame, line, a, caps=False, v0=0.0, miter=(0.0, 0.0)):
        """A line of (h, o) points swept along a frame between two values, like a cornice. The line goes from the bottom to
        the top. Neighboring segments keep a hard edge between them. `miter` is how much longer each end gets for each meter
        that it stands out, so that two profiles meet at a corner."""
        a0, a1 = a
        line = np.asarray(line, np.float64)
        length = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        flip = np.dot(np.cross(frame.along, frame.up), frame.out) < 0
        for i in range(len(line) - 1):
            (h0, o0), (h1, o1) = line[i], line[i + 1]
            n = unit((h1 - h0) * frame.out + (o0 - o1) * frame.up)
            p = [frame.at(a0 - o0 * miter[0], h0, o0), frame.at(a1 + o0 * miter[1], h0, o0), frame.at(a1 + o1 * miter[1], h1, o1), frame.at(a0 - o1 * miter[0], h1, o1)]
            t = [(0, 1, 2), (0, 2, 3)]
            v = [(a0, v0 - length[i]), (a1, v0 - length[i]), (a1, v0 - length[i + 1]), (a0, v0 - length[i + 1])]
            self.add(material, p, np.repeat(n[None], 4, 0), v, [x[::-1] for x in t] if flip else t)
        if caps:
            for at, s in ((a0, -1), (a1, 1)):
                p = frame.at(at, line[:, 0], line[:, 1])
                tris = np.array([(0, i, i + 1) for i in range(1, len(p) - 1)])
                n = s * np.asarray(frame.along)
                if len(tris):
                    g = np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]]) @ n
                    tris[g < 0] = tris[g < 0][:, ::-1]
                    self.add(material, p, np.repeat(n[None], len(p), 0), np.stack([line[:, 1], -line[:, 0]], 1), tris)

    # --- Round things

    def sheet(self, material, grid, uv=None, normals=None, hem=None):
        """A smooth surface through a grid of points, rows by columns. The front is where a row and the next column turn
        counterclockwise. Cloth that hangs from an edge has `hem`: the point of the edge above each column, and the way the edge runs,
        with the side to which the cloth can swing to its left seen from above."""
        g = np.asarray(grid, np.float64)
        rows, cols = g.shape[:2]
        if normals is None:
            du, dv = np.gradient(g, axis=1), np.gradient(g, axis=0)
            # A line that closes has the same normal at both ends.
            if np.allclose(g[:, 0], g[:, -1], atol=1e-9):
                du[:, 0] = du[:, -1] = (g[:, 1] - g[:, -2]) / 2
            if np.allclose(g[0], g[-1], atol=1e-9):
                dv[0] = dv[-1] = (g[1] - g[-2]) / 2
            normals = unit(np.cross(du, dv))
        if uv is None:
            u = np.concatenate([np.zeros((rows, 1)), np.cumsum(np.linalg.norm(np.diff(g, axis=1), axis=2), 1)], 1)
            v = np.concatenate([np.zeros((1, cols)), np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=2), 0)], 0)
            uv = np.stack([u, v], 2)
        i = np.arange(rows * cols).reshape(rows, cols)
        a, b, c, d = (x.ravel() for x in (i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]))
        held = (None, None) if hem is None else (np.repeat(np.asarray(hem[0], np.float64).reshape(1, cols, 3), rows, 0), hem[1])
        self.add(material, g, normals, uv, np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]), *held)

    def turned(self, material, line, center=(0, 0, 0), sides=32, turn=None, smooth=35.0):
        """Turns a line of (radius, height) points around y, from the bottom to the top for something that is seen from
        outside. Corners sharper than `smooth` degrees stay sharp."""
        line = np.asarray(line, np.float64)
        d = unit(np.diff(line, axis=0))
        n = np.stack([d[:, 1], -d[:, 0]], 1)
        starts = [0] + [i for i in range(1, len(d)) if np.degrees(np.arccos(np.clip(d[i - 1] @ d[i], -1, 1))) > smooth] + [len(d)]
        t = np.linspace(0, 2 * np.pi, sides + 1)
        along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
        for s, e in zip(starts[:-1], starts[1:]):
            part = line[s:e + 1]
            m = np.array([unit(n[max(i - 1, s)] + n[min(i, e - 1)]) for i in range(s, e + 1)])
            p = np.stack([part[:, None, 0] * np.cos(t), np.repeat(part[:, 1:], len(t), 1), -part[:, None, 0] * np.sin(t)], 2)
            q = np.stack([m[:, None, 0] * np.cos(t), np.repeat(m[:, 1:], len(t), 1), -m[:, None, 0] * np.sin(t)], 2)
            r = max(line[:, 0].max(), 1e-3)
            uv = np.stack(np.broadcast_arrays(t[None] * r, along[s:e + 1, None]), 2)
            if turn is not None:
                p, q = p @ np.asarray(turn).T, q @ np.asarray(turn).T
            self.sheet(material, p + np.asarray(center), uv, q)

    def ball(self, material, center, radius, sides=32, stretch=(1, 1, 1)):
        a = np.linspace(-np.pi / 2, np.pi / 2, sides // 2 + 1)[:, None]
        t = np.linspace(0, 2 * np.pi, sides + 1)[None]
        n = np.stack(np.broadcast_arrays(np.cos(a) * np.cos(t), np.sin(a), -np.cos(a) * np.sin(t)), 2)
        self.sheet(material, n * radius * np.asarray(stretch) + np.asarray(center), None, unit(n / np.asarray(stretch)))

    def tube(self, material, points, radius, sides=10, closed=False, caps=True, twist=0.0, squash=1.0):
        """A tube along a line. `radius` is one number or one for each point. `squash` flattens it across the line's bend."""
        p = np.asarray(points, np.float64)
        r = np.broadcast_to(np.asarray(radius, np.float64), (len(p),))
        if closed:
            p, r = np.concatenate([p, p[:1]]), np.concatenate([r, r[:1]])
        d = np.gradient(p, axis=0)
        if closed:
            d[0] = d[-1] = p[1] - p[-2]
        d = unit(d)
        up = np.array([0.0, 1.0, 0.0]) if abs(d[0][1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        x = unit(np.cross(up, d[0]))
        xs = [x]
        for i in range(1, len(p)):
            x = unit(xs[-1] - d[i] * (xs[-1] @ d[i]))
            xs.append(x)
        xs = np.array(xs)
        if closed:
            # What the frame has turned on the way round is spread over all of it.
            y0 = np.cross(d[0], xs[0])
            off = np.arctan2(xs[-1] @ y0, xs[-1] @ xs[0])
            a = -off * np.linspace(0, 1, len(p))[:, None]
            xs = xs * np.cos(a) + np.cross(d, xs) * np.sin(a)
        ys = np.cross(d, xs)
        t = np.linspace(0, 2 * np.pi, sides + 1)
        along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        a = t[None] + twist * along[:, None]
        n = xs[:, None] * np.cos(a)[..., None] + ys[:, None] * np.sin(a)[..., None] * squash
        q = unit(xs[:, None] * np.cos(a)[..., None] * squash + ys[:, None] * np.sin(a)[..., None])
        uv = np.stack(np.broadcast_arrays(t[None] * float(r.max()), along[:, None]), 2)
        self.sheet(material, p[:, None] + n * r[:, None, None], uv, q)
        if caps and not closed:
            for i, s in ((0, -1), (-1, 1)):
                ring = p[i] + n[i] * r[i]
                k = np.arange(1, sides - 1)
                tris = np.stack([np.zeros_like(k), k, k + 1], 1)
                self.add(material, ring, np.repeat((s * d[i])[None], len(ring), 0), np.zeros((len(ring), 2)), tris[:, ::s])
