"""Closes holes in a mesh, for tools/seated.py."""
import numba
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve


def loops(tris, count):
    """The rims of the holes in a mesh, each as vertices in the order in which a patch goes around."""
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]).astype(np.int64)
    rim = e[~np.isin(e[:, 0] * count + e[:, 1], e[:, 1] * count + e[:, 0])]
    after = {}
    for a, b in rim.tolist():
        after.setdefault(b, []).append(a)
    out = []
    while after:
        path = [next(iter(after))]
        while path and path[-1] in after:
            here = path[-1]
            step = after[here].pop()
            if not after[here]:
                del after[here]
            if step in path:
                # The path met itself, so a loop is complete.
                i = path.index(step)
                out.append(path[i:])
                path = path[: i + 1]
            else:
                path.append(step)
    return [np.array(x) for x in out if len(x) >= 3]


def by_side(rim, side):
    """Splits a rim that runs down one side and up another, as between an arm and the trunk, so that each side gets a patch of
    its own."""
    change = np.nonzero(side != np.roll(side, 1))[0]
    if len(change) == 0 or len(rim) < 16:
        return [rim]
    rim, side = np.roll(rim, -change[0]), np.roll(side, -change[0])
    if len(change) == 2:
        # Both patches share the line between the places where the sides meet.
        middle = int(np.argmax(side != side[0]))
        parts = [rim[: middle + 1], np.concatenate([rim[middle:], rim[:1]])]
    else:
        parts = [rim[side == s] for s in np.unique(side)]
    return [x for x in parts if len(x) > 2]


@numba.njit(cache=True)
def _middles(p):
    """For each two corners of a polygon the third one of the triangle there that makes the whole area least."""
    n = len(p)
    cost, best = np.zeros((n, n)), np.zeros((n, n), np.int32)
    for d in range(2, n):
        for i in range(n - d):
            k = i + d
            least = 1e18
            for j in range(i + 1, k):
                area = np.sqrt((np.cross(p[j] - p[i], p[k] - p[i]) ** 2).sum())
                c = cost[i, j] + cost[j, k] + area + 0.02 * ((p[i] - p[k]) ** 2).sum()
                if c < least:
                    least, best[i, k] = c, j
            cost[i, k] = least
    return best


def triangles(p):
    """Triangles between the points of a rim: after Barequet and Sharir 1995."""
    best, out, todo = _middles(np.ascontiguousarray(p)), [], [(0, len(p) - 1)]
    while todo:
        i, k = todo.pop()
        if k - i >= 2:
            j = best[i, k]
            out.append((i, j, k))
            todo += [(i, j), (j, k)]
    return np.array(out)


def split(p, tris, longest):
    """Splits edges inside of a patch until none is longer than `longest` meters."""
    for _ in range(12):
        e = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1)
        e, back, uses = np.unique(e, axis=0, return_inverse=True, return_counts=True)
        back = back.ravel().reshape(3, -1).T
        length = np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1)
        chosen = np.zeros(len(e), bool)
        chosen[back[np.arange(len(tris)), length[back].argmax(1)]] = True
        chosen &= (length > longest) & (uses == 2)
        if not chosen.any():
            break
        middle = np.full(len(e), -1)
        middle[chosen] = len(p) + np.arange(chosen.sum())
        p, out = np.concatenate([p, p[e[chosen]].mean(1)]), []
        for (a, b, c), (x, y, z) in zip(tris.tolist(), middle[back].tolist()):
            if max(x, y, z) < 0:
                out.append((a, b, c))
                continue
            while x < 0:
                a, b, c, x, y, z = b, c, a, y, z, x
            if y < 0 and z < 0:
                out += [(a, x, c), (x, b, c)]
            elif z < 0:
                out += [(x, b, y), (a, x, y), (a, y, c)]
            elif y < 0:
                out += [(a, x, z), (x, b, z), (z, b, c)]
            else:
                out += [(a, x, z), (x, b, y), (z, y, c), (x, y, z)]
        tris = turned(p, np.array(out))
    return p, tris


def turned(p, tris):
    """Gives two triangles the shorter diagonal of their four corners."""
    for _ in range(2):
        by_edge = {}
        for f, t in enumerate(tris.tolist()):
            for i in range(3):
                by_edge.setdefault(tuple(sorted((t[i], t[(i + 1) % 3]))), []).append((f, i))
        done = set()
        for (x, y), uses in by_edge.items():
            if len(uses) != 2 or done & {uses[0][0], uses[1][0]}:
                continue
            (f, i), (g, j) = uses
            a, b, u, v = tris[f][(i + 2) % 3], tris[g][(j + 2) % 3], tris[f][i], tris[f][(i + 1) % 3]
            if a != b and tuple(sorted((a, b))) not in by_edge and np.linalg.norm(p[a] - p[b]) < 0.95 * np.linalg.norm(p[x] - p[y]):
                tris[f], tris[g] = (u, b, a), (b, v, a)
                done |= {f, g}
        if not done:
            break
    return tris


def laplacian(tris, count):
    e = np.unique(np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1), axis=0)
    w = sparse.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (count, count)).tocsr()
    return sparse.csr_matrix(sparse.diags(np.asarray(w.sum(1)).ravel()) - w)


def patch(rim, longest):
    """A taut skin over a rim: the points of the rim, then those inside, and its triangles."""
    p, tris = split(rim.copy(), triangles(rim), longest)
    n = len(rim)
    if len(p) > n:
        a = laplacian(tris, len(p))
        p[n:] = spsolve(a[n:, n:].tocsc(), -(a[n:, :n] @ rim))
    return p, tris
