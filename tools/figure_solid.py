"""Makes the solid of a figure: its whole skin as one closed surface of even triangles, which cloth lies on and which is never drawn.

`solid` makes it out of the skin before that is split into materials and levels, and `add` puts it into the file of the figure.
"""
import gpytoolbox
import numpy as np
from scipy.spatial import cKDTree

# Meters from corner to corner. Cloth has points that are 12 to 20 mm apart, and fingers are about 15 mm thick.
SIDE = 0.0125
# Meters between the places on the old skin that the bones of the new one are taken from.
APART = 0.002


def edges_of(tris):
    return np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])


def fault(tris):
    """Why a surface is not closed, or an empty text. Each edge has to be between two triangles that go around it in opposite ways."""
    ways = edges_of(tris)
    if len(np.unique(ways, axis=0)) != len(ways):
        return "more than two triangles meet at an edge, or some are turned inside out"
    _, count = np.unique(np.sort(ways, 1), axis=0, return_counts=True)
    return f"{(count == 1).sum()} edges have a triangle on one side only" if (count != 2).any() else ""


def welded(pos, tris, weights):
    """One point for each place, without triangles that have no area."""
    _, first, same = np.unique(np.round(pos, 6), axis=0, return_index=True, return_inverse=True)
    tris = same.ravel()[tris]
    tris = tris[(tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])]
    used, index = np.unique(tris, return_inverse=True)
    return pos[first][used], index.reshape(-1, 3), weights[first][used]


def filled(pos, tris):
    """Closes the holes for eyes and mouth with triangles around the middle of each."""
    ways = edges_of(tris)
    have = set(map(tuple, ways.tolist()))
    after = {}
    for a, b in ways.tolist():
        if (b, a) not in have:
            if b in after:
                raise ValueError("two holes in the skin meet at a point")
            after[b] = a
    middles, more = [], []
    while after:
        loop = [next(iter(after))]
        while (to := after.pop(loop[-1], None)) is not None and to != loop[0]:
            loop.append(to)
        if to is None:
            raise ValueError("the edge of a hole in the skin does not come back to where it began")
        middles.append(pos[loop].mean(0))
        more += [[a, b, len(pos) + len(middles) - 1] for a, b in zip(loop, loop[1:] + loop[:1])]
    return (np.concatenate([pos, middles]), np.concatenate([tris, more])) if middles else (pos, tris)


def solid(pos, tris, weights, side=SIDE):
    """The points, the triangles and the weights of the solid. `weights` has a row for each vertex and a column for each bone."""
    pos, tris, weights = welded(np.asarray(pos, float), np.asarray(tris, np.int64), np.asarray(weights, float))
    whole, closed = filled(pos, tris)
    if why := fault(closed):
        raise ValueError(f"cloth can't lie on the skin: {why}. It has to be one closed surface, but for the holes of eyes and mouth")
    points, new = gpytoolbox.remesh_botsch(whole, closed.astype(np.int32), 12, side, True)
    if why := fault(new):
        raise ValueError(f"cloth can't lie on the skin after it got even triangles: {why}")

    # Each new point moves with the bones of the place on the old skin that is nearest.
    a, b, c = (pos[tris[:, k]] for k in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    of = np.repeat(np.arange(len(tris)), np.ceil(area / APART ** 2).astype(int))
    u, v = np.random.default_rng(1).random((2, len(of)))
    over = u + v > 1
    u[over], v[over] = 1 - u[over], 1 - v[over]
    shares = np.stack([1 - u - v, u, v], 1)
    near = cKDTree(np.einsum("nk,nkd->nd", shares, pos[tris[of]])).query(points, workers=4)[1]
    return points, new, np.einsum("nk,nkb->nb", shares[near], weights[tris[of[near]]])


def add(g, name, made):
    """Adds what `solid` made to a glTF file. Returns the node, which has to be in the scene."""
    points, tris, weights = made
    top = np.argsort(-weights, 1)[:, :4]
    w = np.take_along_axis(weights, top, 1)
    w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
    g.g["meshes"].append({"primitives": [{
        "attributes": {
            "POSITION": g.floats(points, "VEC3", {"min": points.min(0).tolist(), "max": points.max(0).tolist()}),
            "JOINTS_0": g.add(top.astype(np.uint16), "VEC4", 5123),
            "WEIGHTS_0": g.floats(w, "VEC4"),
        },
        "indices": g.add(tris.astype(np.uint32).ravel(), "SCALAR", 5125),
    }]})
    g.g["nodes"].append({"name": f"{name} solid", "mesh": len(g.g["meshes"]) - 1, "skin": 0, "extras": {"solid": "cloth"}})
    return len(g.g["nodes"]) - 1
