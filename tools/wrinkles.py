"""Folds in the clothes of a body that was bent, for tools/seated.py.

Bending squeezes cloth at one side of a joint and stretches it at the other. Here each triangle gets back the size that it had
before, and a bit more for loose clothes, while the cloth stays close above the body. Where there is too much of it, it buckles.
The solver is that of Macklin et al. 2016, "XPBD: Position-Based Simulation of Compliant Constrained Dynamics".
"""
import numba
import numpy as np


@numba.njit(cache=True, fastmath=True)
def _relax(p, pairs, rest, give, moves, start, out, low, high, room, fall, steps):
    before = p.copy()
    for step in range(steps):
        for i in range(len(p)):
            if moves[i] > 0:
                for k in range(3):
                    v = (p[i, k] - before[i, k]) * 0.9
                    before[i, k] = p[i, k]
                    p[i, k] += v
                p[i, 1] -= fall * moves[i]
        for j in range(len(pairs)):
            a, b = pairs[j, 0], pairs[j, 1]
            wa, wb = moves[a], moves[b]
            if wa + wb == 0:
                continue
            x, y, z = p[a, 0] - p[b, 0], p[a, 1] - p[b, 1], p[a, 2] - p[b, 2]
            long = (x * x + y * y + z * z) ** 0.5
            if long < 1e-9:
                continue
            s = give[j] * (long - rest[j]) / (long * (wa + wb))
            p[a, 0] -= s * wa * x
            p[a, 1] -= s * wa * y
            p[a, 2] -= s * wa * z
            p[b, 0] += s * wb * x
            p[b, 1] += s * wb * y
            p[b, 2] += s * wb * z
        for i in range(len(p)):
            if moves[i] > 0:
                d = (p[i, 0] - start[i, 0]) * out[i, 0] + (p[i, 1] - start[i, 1]) * out[i, 1] + (p[i, 2] - start[i, 2]) * out[i, 2]
                push = low * moves[i] - d if d < low * moves[i] else high * moves[i] - d if d > high * moves[i] else 0.0
                far = 0.0
                for k in range(3):
                    p[i, k] += push * out[i, k]
                    far += (p[i, k] - start[i, k]) ** 2
                far, most = far**0.5, room * moves[i]
                if far > most:
                    for k in range(3):
                        p[i, k] = start[i, k] + (p[i, k] - start[i, k]) * most / far
    return p


def wrinkled(p, tris, normals, before, moves, slack, along, low=-0.004, high=0.018, room=0.022, stiff=0.5, fall=6e-5, steps=600):
    """`p` is the bent body and `before` the one that stood. `moves` is 1 where there is loose cloth and falls to 0 at its
    edges. The cloth is longer by `slack` in the direction `along` of each vertex. It gets no deeper than `low` and no higher
    than `high`, and slides no farther than `room`."""
    e = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1)
    across = np.concatenate([tris[:, 2], tris[:, 0], tris[:, 1]])
    order = np.lexsort(e.T)
    e, across = e[order], across[order]
    both = np.nonzero((e[1:] == e[:-1]).all(1))[0]
    # Threads pull along edges, and the corners across from an edge keep their distance, which makes cloth stiff.
    bends = np.stack([across[both], across[both + 1]], 1)
    e = np.unique(e, axis=0)
    pairs = np.concatenate([e, bends])
    give = np.concatenate([np.full(len(e), 0.9), np.full(len(bends), stiff)])
    keep = moves[pairs].max(1) > 0
    pairs, give = pairs[keep], give[keep]
    way = before[pairs[:, 0]] - before[pairs[:, 1]]
    rest = np.linalg.norm(way, axis=1)
    share = np.abs(np.sum(way * (along[pairs[:, 0]] + along[pairs[:, 1]]) / 2, 1)) / np.maximum(rest, 1e-9)
    # What bending stretched has slid along the body.
    rest = np.maximum(rest, np.linalg.norm(p[pairs[:, 0]] - p[pairs[:, 1]], axis=1))
    rest *= 1 + slack[pairs].mean(1) * share**2 * moves[pairs].mean(1)
    mix = np.random.default_rng(0).permutation(len(pairs))
    rng = np.random.default_rng(1)
    start = p.astype(np.float64)
    first = start + normals * (rng.normal(size=len(p)) * 0.0004 * moves)[:, None]
    return _relax(first, pairs[mix], rest[mix], give[mix], moves.astype(np.float64), start, normals.astype(np.float64), low, high, room, fall, steps)
