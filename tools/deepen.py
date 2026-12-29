"""Gives walls the depth that their height map tells of: joints between bricks go in, and stones stand out.

Triangles are cut into small ones, their corners are moved by the height map, and what is flat enough is joined again. Pictures stay where they were
on the wall. The normals stay those of the flat wall too, since its normal map already has the slopes of the joints.
"""
import concurrent.futures as cf

import meshoptimizer
import numpy as np
from scipy.spatial import cKDTree

# Up to so many meters from where a wall ends on it, another wall goes in nowhere, and from the second number on as deep as it is.
SHUT = (0.03, 0.06)
# Each side of a triangle is cut into so many pieces.
CUTS = 16
# No place moves further than this, in meters.
MOST = 0.08
# How many meters wide the blocks are that are joined at once.
BLOCK = 3.0
# Up to which distance from an eye walls get depth, and how many meters the joined surface may be off there.
BANDS = ((2.0, 0.0012), (4.0, 0.0022), (9.0, 0.004))


def sampled(picture, uv):
    """A picture between its pixels, at coordinates that count from its top left corner."""
    h, w = picture.shape
    x, y = np.clip(uv[:, 0] * w - 0.5, 0, w - 1.001), np.clip(uv[:, 1] * h - 0.5, 0, h - 1.001)
    i, j = x.astype(np.int64), y.astype(np.int64)
    fx, fy = (x - i).astype(np.float32), (y - j).astype(np.float32)
    top = picture[j, i] * (1 - fx) + picture[j, i + 1] * fx
    low = picture[j + 1, i] * (1 - fx) + picture[j + 1, i + 1] * fx
    return top * (1 - fy) + low * fy


def grid(cuts):
    """The corners of a triangle that is cut up, as weights of its own three, and the triangles between them."""
    at = [(i, j) for i in range(cuts + 1) for j in range(cuts + 1 - i)]
    number = {p: k for k, p in enumerate(at)}
    weights = np.array([(cuts - i - j, i, j) for i, j in at], np.int64)
    small = []
    for i, j in at:
        if i + j < cuts:
            small.append((number[i, j], number[i + 1, j], number[i, j + 1]))
        if i + j < cuts - 1:
            small.append((number[i + 1, j], number[i + 1, j + 1], number[i, j + 1]))
    return weights, np.array(small, np.int64)


def numbered(tris, weights, cuts, count):
    """The number of each small corner of each triangle. Triangles that share a side have the same corners on it."""
    out = np.empty((len(tris), len(weights)), np.int64)
    sides = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1)
    _, side = np.unique(sides[:, 0] * count + sides[:, 1], return_inverse=True)
    side = side.reshape(3, -1)
    inner = count + (side.max() + 1) * (cuts - 1)
    zero = (weights == 0).sum(1)
    for k in range(3):
        out[:, np.flatnonzero(weights[:, k] == cuts)[0]] = tris[:, k]
        a, b = k, (k + 1) % 3
        on = np.flatnonzero((zero == 1) & (weights[:, 3 - a - b] == 0))
        # Counted from the end with the lower number.
        turned = tris[:, a] > tris[:, b]
        step = np.where(turned[:, None], weights[on, a][None], weights[on, b][None])
        out[:, on] = count + side[k][:, None] * (cuts - 1) + step - 1
    inside = np.flatnonzero(zero == 0)
    out[:, inside] = inner + np.arange(len(tris))[:, None] * len(inside) + np.arange(len(inside))[None]
    return out, inner + len(tris) * len(inside)


def simpler(points, tris, off):
    """Fewer triangles that are at most about `off` meters away from these.

    The library counts in numbers of 32 bits, which are too coarse for millimeters on a whole street. So it gets blocks, whose borders stay as
    they are, and then blocks that have those borders in their middle.
    """

    def one(own):
        used, index = np.unique(own, return_inverse=True)
        p = points[used]
        p = (p - p.mean(0)).astype(np.float32)
        index = index.reshape(-1).astype(np.uint32)
        out = np.empty_like(index)
        n = meshoptimizer.simplify(out, index, p, target_index_count=0, target_error=off, options=meshoptimizer.SIMPLIFY_LOCK_BORDER | meshoptimizer.SIMPLIFY_ERROR_ABSOLUTE)
        return used[out[:n]].reshape(-1, 3)

    for shift in (0, 0.5):
        block = np.floor(points[tris].mean(1) / BLOCK + shift).astype(np.int64) + 1000
        _, block = np.unique(block @ np.array([1, 10000, 100000000]), return_inverse=True)
        order = np.argsort(block, kind="stable")
        with cf.ThreadPoolExecutor() as pool:
            tris = np.concatenate(list(pool.map(one, np.split(tris[order], np.flatnonzero(np.diff(block[order])) + 1))))
    return tris


def deepen(points, normals, tangents, uv, tris, depth, away, tell=print):
    """The same mesh with depth. `depth` is a picture of heights in meters, and `away` says from how near each triangle can be looked at."""
    # Numbers of sides are products of these, which 32 bits are too few for.
    points, tris = points.astype(np.float64), tris.astype(np.int64)
    _, place = np.unique(np.round(points * 1e4).astype(np.int64), axis=0, return_inverse=True)
    place = place.reshape(-1)
    spots = np.zeros((place.max() + 1, 3))
    spots[place] = points
    corners = spots[place[tris]]
    facing = np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0])
    size = np.linalg.norm(facing, axis=1)
    facing *= np.where(np.einsum("fd,fd->f", facing, normals[tris].sum(1)) < 0, -1, 1)[:, None] / np.maximum(size, 1e-15)[:, None]
    deep = np.flatnonzero((away < BANDS[-1][0]) & (size > 1e-9))
    rest = np.setdiff1d(np.arange(len(tris)), deep)
    t = tris[deep]
    weights, small = grid(CUTS)
    share = weights / CUTS
    corner, corner_count = numbered(t, weights, CUTS, len(points))
    spot, spot_count = numbered(place[t], weights, CUTS, len(spots))
    tell(len(deep), "triangles become", len(deep) * len(small))

    # Where the walls end.
    p = place[t]
    sides = np.sort(np.concatenate([p[:, [0, 1]], p[:, [1, 2]], p[:, [2, 0]]]), 1)
    _, index, times = np.unique(sides[:, 0] * len(spots) + sides[:, 1], return_inverse=True, return_counts=True)
    alone = times[index].reshape(3, -1) == 1
    along = [weights[:, (k + 2) % 3] == 0 for k in range(3)]
    ends = np.concatenate([spot[np.ix_(alone[k], along[k])].reshape(-1) for k in range(3)])
    ending = cKDTree(np.concatenate([(share[along[k]] @ spots[p[alone[k]]]).reshape(-1, 3) for k in range(3)]))
    middle = spots[p].mean(1)
    reach = np.linalg.norm(spots[p] - middle[:, None], axis=2).max(1)
    beside = ending.query(middle, workers=-1)[0] < reach + SHUT[1]

    # Where each small corner is on the flat wall, and which way out of it each of its triangles and their heights push it.
    flat = np.zeros((spot_count, 3))
    of_corner = np.zeros(corner_count, np.int64)
    push = np.zeros((spot_count, 3))
    ways = np.zeros((spot_count, 6))
    pairs = [(0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2)]
    at = np.zeros((corner_count, 2), np.float32)
    for part in np.array_split(np.arange(len(deep)), max(len(deep) // 20000, 1)):
        s, c = spot[part].reshape(-1), corner[part].reshape(-1)
        flat[s] = np.einsum("gk,fkd->fgd", share, spots[place[t[part]]]).reshape(-1, 3)
        at[c] = np.einsum("gk,fkd->fgd", share, uv[t[part]]).reshape(-1, 2)
        of_corner[c] = s
        n = np.repeat(facing[deep[part]], len(weights), 0)
        h = sampled(depth, at[c]).reshape(len(part), -1)
        by = beside[part]
        off = ending.query(flat[spot[part[by]]], workers=-1)[0]
        h[by] = np.where(h[by] < 0, h[by] * np.clip((off - SHUT[0]) / (SHUT[1] - SHUT[0]), 0, 1), h[by])
        h = h.reshape(-1)
        for k in range(3):
            push[:, k] += np.bincount(s, n[:, k] * h, spot_count)
        for k, (a, b) in enumerate(pairs):
            ways[:, k] += np.bincount(s, n[:, a] * n[:, b], spot_count)
    # At the edge of a wall both of its sides keep their depth.
    m = np.zeros((spot_count, 3, 3))
    for k, (a, b) in enumerate(pairs):
        m[:, a, b] = m[:, b, a] = ways[:, k]
    m += np.eye(3) * (np.trace(m, axis1=1, axis2=2) * 0.01 + 1e-9)[:, None, None]
    move = np.linalg.solve(m, push[..., None])[..., 0]
    far = np.linalg.norm(move, axis=1)
    move *= np.minimum(1, MOST / np.maximum(far, 1e-9))[:, None]
    # Where the wall ends, it stays as it is, so that no gap opens to what is next to it.
    move[ends] = 0
    tell("moved", *(f"{x * 1000:.1f}" for x in np.quantile(-far[far > 0], (0.0, 0.05, 0.5))), "mm at most, for one in 20, and for half")
    moved = (flat + move)[of_corner].astype(np.float32)

    indices = []
    low = 0.0
    for high, off in BANDS:
        own = corner[(away[deep] >= low) & (away[deep] < high)]
        low = high
        if len(own):
            indices.append(simpler(moved, own[:, small].reshape(-1, 3), off))
            tell(f"up to {high} m: {len(own) * len(small)} triangles joined to {len(indices[-1])}")
    joined = np.concatenate(indices)

    used, joined = np.unique(joined, return_inverse=True)
    where = np.zeros(corner_count, np.int64)
    where[corner.reshape(-1)] = np.arange(corner.size)
    face, on = np.divmod(where[used], len(weights))

    def between(values):
        return np.einsum("vk,vkd->vd", share[on], values[t[face]].astype(np.float64)).astype(np.float32)

    def unit(v):
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)

    old, index = np.unique(tris[rest], return_inverse=True)
    side = tangents[t[face, 0], 3:]
    return (
        np.concatenate([points[old].astype(np.float32), moved[used]]),
        np.concatenate([normals[old], unit(between(normals))]),
        np.concatenate([tangents[old], np.concatenate([unit(between(tangents[:, :3])), side], 1)]),
        np.concatenate([uv[old], between(uv)]),
        np.concatenate([index.reshape(-1, 3), joined.reshape(-1, 3) + len(old)]).astype(np.uint32),
    )
