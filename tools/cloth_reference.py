"""Cloth at rest, slowly and with care: what tools/cloth_measure.py holds the engine's solver against.

A sheet is a mesh of triangles that stretch and shear as Baraff and Witkin 1998 have it. Its bending is that of a thin plate which bends along warp, bias
and weft each as stiffly as was measured. A triangle has one curvature, from how its normal turns to that at the middle of each of its sides, and those
normals are free to turn too (Morley 1968, and Grinspun et al. 2006, "Computing discrete shape operators on general meshes"). With that, sheets bend as
the equation of a plate says, however the triangles lie. All of a step is solved at once.
"""
import numba
import numpy as np
import pypardiso
import scipy.sparse as sp

G = 9.81
# For matrices that are symmetric and positive, of which it gets the upper half.
SOLVER = pypardiso.PyPardisoSolver(mtype=2)


class Sheet:
    """`bolt` has the places on the bolt, x across the warp and y along it. `fabric` has the names of `Measured` in pkg/scene/measured.blood. `held` is true
    for the points that lie flat and stay there, and the cloth between them does so too, up to its last side."""

    def __init__(self, bolt, triangles, fabric, held=None):
        self.bolt, self.fabric = np.asarray(bolt, float), fabric
        t = np.array(triangles, np.int64)
        a, b, c = (self.bolt[t[:, k]] for k in range(3))
        turn = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        t[turn < 0] = t[turn < 0][:, [0, 2, 1]]
        self.t, self.area = t, 0.5 * np.abs(turn)
        a, b, c = (self.bolt[t[:, k]] for k in range(3))
        self.inverse = np.linalg.inv(np.stack([b - a, c - a], 2))
        self.mass = np.bincount(t.ravel(), np.repeat(self.area / 3, 3), len(self.bolt)) * fabric["weight"]
        self.held = np.zeros(len(self.bolt), bool) if held is None else held
        self._sides()
        w, s, v = fabric["bend_warp"], fabric["bend_bias"], fabric["bend_weft"]
        # Along the bias a plate has a quarter of what it has along warp and weft, and all of what it has against twist.
        self.bend = np.array([v, w, max(s - 0.25 * (w + v), 0.02 * s)])
        self.stretch = np.array([fabric["weft"], fabric["warp"], fabric["both"], fabric["shear"]])
        self._pattern()

    def _sides(self):
        """The number of each side of each triangle, which one of its two triangles this is, and the point across it, or none."""
        t, known, flat = self.t, {}, self.held[self.t].all(1)
        self.side, self.first, self.across = np.zeros((len(t), 3), np.int64), np.zeros((len(t), 3)), -np.ones((len(t), 3), np.int64)
        # The normal at a side lies between those of its triangles, but beside a triangle that stays flat it is that one's.
        self.part = np.full((len(t), 3), 0.5)
        for i, tri in enumerate(t):
            for k in range(3):
                p, q = tri[(k + 1) % 3], tri[(k + 2) % 3]
                number, j, m = known.setdefault((min(p, q), max(p, q)), (len(known), i, k))
                self.side[i, k], self.first[i, k] = number, 1.0 if j == i else -1.0
                if j != i:
                    self.across[i, k], self.across[j, m] = t[j, m], tri[k]
                    for own, at, other in ((i, k, j), (j, m, i)):
                        if flat[other]:
                            self.part[own, at], self.first[own, at] = 1.0, 0.0
        self.sides = len(known)
        self.moves = np.flatnonzero(~flat)
        turned = np.zeros(self.sides, bool)
        turned[self.side[~flat][self.first[~flat] != 0]] = True
        self.still = np.flatnonzero(~turned)
        # How much a turn of the normal at each side bends the triangle: along x, along y, and twice the twist.
        self.shape = np.zeros((len(t), 3, 3))
        for k in range(3):
            e = self.bolt[t[:, (k + 2) % 3]] - self.bolt[t[:, (k + 1) % 3]]
            long = np.hypot(*e.T)
            out = np.stack([e[:, 1], -e[:, 0]], 1) / long[:, None]
            self.shape[:, k] = np.stack([out[:, 0] ** 2, out[:, 1] ** 2, 2 * out[:, 0] * out[:, 1]], 1) * (long / self.area)[:, None]

    def _pattern(self):
        n = len(self.bolt)
        points = np.concatenate([self.t, np.where(self.across >= 0, self.across, self.t)], 1)
        # Three numbers for each of six points, and one for each side.
        self.numbers = np.concatenate([(points[:, :, None] * 3 + np.arange(3)).reshape(len(self.t), 18), 3 * n + self.side], 1)
        self.size = 3 * n + self.sides
        rows, cols = np.repeat(self.numbers, 21, 1).ravel(), np.tile(self.numbers, (1, 21)).ravel()
        keys = rows * self.size + cols
        upper = rows <= cols
        diagonal = np.arange(self.size) * (self.size + 1)
        unique = np.unique(np.concatenate([keys[upper], diagonal]))
        self.where = np.where(upper, np.searchsorted(unique, keys), -1).reshape(len(self.t), 21, 21)
        self.row, self.col, self.diagonal = unique // self.size, unique % self.size, np.searchsorted(unique, diagonal)
        self.pointer = np.searchsorted(self.row, np.arange(self.size + 1))

    def forces(self, x, turns, slopes=True):
        return _forces(x, turns, self.t, self.area, self.inverse, self.stretch, self.side, self.first, self.part, self.across, self.moves, self.shape, self.bend, self.numbers, self.where, len(self.row) if slopes else 0, self.size)

    def step(self, x, turns, v, dt, free, load, keep):
        """One step of `dt` seconds from the places `x`, the turns of the normals at the sides, and the ways `v`, of which it keeps the share `keep`.
        `free` is 0 where a point is held, along each axis, and `load` a force on each point. Returns how far the points and the normals go."""
        force, values, _ = self.forces(x, turns)
        n = 3 * len(x)
        heavy = np.repeat(self.mass / dt**2, 3)
        right = force.copy()
        right[:n] += load.ravel() + heavy * dt * keep * v.ravel()
        loose = np.ones(self.size)
        loose[:n] = free.ravel()
        values *= loose[self.row] * loose[self.col]
        values[self.diagonal[:n]] += heavy
        values[self.diagonal[n + self.still]] = 1.0
        go = SOLVER.solve(sp.csr_matrix((values, self.col, self.pointer), (self.size, self.size)), right * loose)
        return go[:n].reshape(-1, 3), go[n:]

    def energy(self, x, turns, load):
        return self.forces(x, turns, False)[2] - (load * x).sum()

    def settle(self, x, free, load, moves=0.6, dt=0.004, close=2e-6, most=900, limit=0.004, say=None):
        """Lets go of the cloth, and after `moves` seconds of falling takes away all swing until it rests. No point goes farther than `limit` in a step."""
        x, v, turns = x.copy(), np.zeros_like(x), np.zeros(self.sides)
        for i in range(most):
            falls = i * dt < moves
            go, turn = self.step(x, turns, v, dt if falls else 0.05, free, load, 0.98 if falls else 0.0)
            far = np.sqrt((go**2).sum(1)).max()
            share = min(1.0, limit / max(far, 1e-12))
            if not falls:
                # Newton's way can be too long where a fold tips over.
                was = self.energy(x, turns, load)
                while share > 0.02 and self.energy(x + share * go, turns + share * turn, load) > was:
                    share *= 0.5
            x, turns, v = x + share * go, turns + share * turn, share * go / dt
            if say and i % 25 == 0:
                say(i, x, far)
            if not falls and far < close:
                break
        return x, i, far


@numba.njit(cache=True, fastmath=True)
def _cross(a, b):
    return np.array([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])


@numba.njit(cache=True, fastmath=True)
def _angle(a, b, c, d):
    """The angle of a fold along `a` and `b` with `c` and `d` beside it, and how it changes with these four points."""
    e = b - a
    long = np.sqrt((e**2).sum())
    n, m = _cross(e, c - a), _cross(d - a, e)
    nn, mm = (n**2).sum(), (m**2).sum()
    g = np.empty((4, 3))
    g[2] = -n * (long / nn)
    g[3] = -m * (long / mm)
    s, r = ((c - a) * e).sum() / long**2, ((d - a) * e).sum() / long**2
    g[0] = -g[2] * (1 - s) - g[3] * (1 - r)
    g[1] = -g[2] * s - g[3] * r
    return np.arctan2((_cross(n, m) * e).sum() / long, (n * m).sum()), g


@numba.njit(cache=True, fastmath=True)
def _forces(x, turns, t, area, inverse, stretch, side, first, part, across, moves, shape, bend, numbers, where, count, size):
    """The force on each number, how it changes as far as that is a sum of squares, and the energy."""
    force, values, energy = np.zeros(size), np.zeros(count), 0.0
    local, slope = np.zeros((21, 21)), np.zeros((3, 21))
    for i in moves:
        p, u = t[i], inverse[i]
        d0, d1 = x[p[1]] - x[p[0]], x[p[2]] - x[p[0]]
        wide, long = d0 * u[0, 0] + d1 * u[1, 0], d0 * u[0, 1] + d1 * u[1, 1]
        la, lb = np.sqrt((wide**2).sum()), np.sqrt((long**2).sum())
        na, nb = wide / la, long / lb
        ea, eb, turn = la - 1, lb - 1, (wide * long).sum()
        sa, sb, ss = stretch[0] * ea + stretch[2] * eb, stretch[1] * eb + stretch[2] * ea, stretch[3] * turn
        energy += 0.5 * area[i] * (sa * ea + sb * eb + ss * turn)
        share = np.array([[-u[0, 0] - u[1, 0], -u[0, 1] - u[1, 1]], [u[0, 0], u[0, 1]], [u[1, 0], u[1, 1]]])
        fa, fb = na * sa + long * ss, nb * sb + wide * ss
        for k in range(3):
            for r in range(3):
                force[numbers[i, 3 * k + r]] -= area[i] * (share[k, 0] * fa[r] + share[k, 1] * fb[r])

        slope[:] = 0.0
        curve = np.zeros(3)
        for k in range(3):
            a, b = (k + 1) % 3, (k + 2) % 3
            angle = first[i, k] * turns[side[i, k]]
            if across[i, k] >= 0:
                fold, g = _angle(x[p[a]], x[p[b]], x[p[k]], x[across[i, k]])
                angle += part[i, k] * fold
                for c in range(3):
                    for r in range(3):
                        slope[c, 3 * a + r] += part[i, k] * shape[i, k, c] * g[0, r]
                        slope[c, 3 * b + r] += part[i, k] * shape[i, k, c] * g[1, r]
                        slope[c, 3 * k + r] += part[i, k] * shape[i, k, c] * g[2, r]
                        slope[c, 9 + 3 * k + r] += part[i, k] * shape[i, k, c] * g[3, r]
            for c in range(3):
                curve[c] += shape[i, k, c] * angle
                slope[c, 18 + k] = shape[i, k, c] * first[i, k]
        for c in range(3):
            energy += 0.5 * area[i] * bend[c] * curve[c] ** 2
            for k in range(21):
                force[numbers[i, k]] -= area[i] * bend[c] * curve[c] * slope[c, k]
        if count == 0:
            continue

        for k in range(21):
            for m in range(21):
                local[k, m] = area[i] * (bend[0] * slope[0, k] * slope[0, m] + bend[1] * slope[1, k] * slope[1, m] + bend[2] * slope[2, k] * slope[2, m])
        ga, gb = max(sa, 0.0) / la, max(sb, 0.0) / lb
        for k in range(3):
            for m in range(3):
                for r in range(3):
                    for q in range(3):
                        same = 1.0 if r == q else 0.0
                        h = share[k, 0] * share[m, 0] * (stretch[0] * na[r] * na[q] + ga * (same - na[r] * na[q]))
                        h += share[k, 1] * share[m, 1] * (stretch[1] * nb[r] * nb[q] + gb * (same - nb[r] * nb[q]))
                        h += stretch[2] * (share[k, 0] * share[m, 1] * na[r] * nb[q] + share[k, 1] * share[m, 0] * nb[r] * na[q])
                        h += stretch[3] * (share[k, 0] * long[r] + share[k, 1] * wide[r]) * (share[m, 0] * long[q] + share[m, 1] * wide[q])
                        local[3 * k + r, 3 * m + q] += area[i] * h
        for k in range(21):
            for m in range(21):
                if where[i, k, m] >= 0:
                    values[where[i, k, m]] += local[k, m]
    return force, values, energy
