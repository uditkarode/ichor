"""Lets down sheets of paving, stones and covers that hover a little above the ground, and gives them sides down to it, so that no dark gap
shows below their edges. tools/scenery.py calls it for what a list has under "rests"."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

# Points of a mesh that are closer than this, in meters, are the same.
SAME = 0.0002
# Meters up to which a wide sheet and a stone count as hovering, and the share of that which is left. Stones that lie on one another keep
# their order this way.
HOVERS = 0.04
STONE_HOVERS = 0.06
LEFT = 0.2
# Meters below which a gap stays open.
CLOSED = 0.002
# Meters across from which a sheet is a floor for others. Stones and covers are smaller.
WIDE = 1.5
# Meters that sides reach into the ground.
SINKS = 0.001
# Meters on each side of the squares that triangles are sorted into.
SQUARE = 0.5


def joined(points, triangles):
    """For each point the number of the connected piece that it is in."""
    same = np.unique(np.floor(points / SAME).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    t = same[triangles]
    a, b = np.concatenate([t[:, 0], t[:, 0]]), np.concatenate([t[:, 1], t[:, 2]])
    n = same.max() + 1
    return connected_components(coo_matrix((np.ones(len(a), np.int8), (a, b)), (n, n)), directed=False)[1][same]


class Floor:
    """The ground in the world: its points, which connected sheet each belongs to, and the level triangles of wide sheets."""

    def __init__(self, points, sheet, triangles, wide):
        self.points, self.sheet = points, sheet
        t = triangles[wide[sheet[triangles[:, 0]]]]
        k = points[t]
        n = np.cross(k[:, 1] - k[:, 0], k[:, 2] - k[:, 0])
        self.triangles = t[np.abs(n[:, 1]) > 0.7 * np.linalg.norm(n, axis=1)]
        self.squares = {}
        k = points[self.triangles][:, :, [0, 2]]
        low, high = np.floor(k.min(1) / SQUARE).astype(int), np.floor(k.max(1) / SQUARE).astype(int)
        for i, (a, b) in enumerate(zip(low.tolist(), high.tolist())):
            for x in range(a[0], b[0] + 1):
                for z in range(a[1], b[1] + 1):
                    self.squares.setdefault((x, z), []).append(i)

    def gap(self, p, sheet):
        """How far below a point the floor is, without the sheet of that point, or None where there is none."""
        near = self.squares.get((int(np.floor(p[0] / SQUARE)), int(np.floor(p[2] / SQUARE))))
        if near is None:
            return None
        t = self.triangles[near]
        a, b, c = self.points[t[self.sheet[t[:, 0]] != sheet]].transpose(1, 0, 2)
        area = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
        u = ((b[:, 2] - c[:, 2]) * (p[0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (p[2] - c[:, 2])) / area
        v = ((c[:, 2] - a[:, 2]) * (p[0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (p[2] - c[:, 2])) / area
        d = p[1] - (u * a[:, 1] + v * b[:, 1] + (1 - u - v) * c[:, 1])
        d = d[(u >= -0.0001) & (v >= -0.0001) & (u + v <= 1.0001) & (d > -0.0005)]
        return d.min() if len(d) else None


def lower(floor, wide):
    """Lets down all sheets that hover above another one, and returns how many went down. The lowest go first, so that what lies on
    another sheet follows it."""
    order = np.argsort(floor.sheet, kind="stable")
    members = np.split(order, np.cumsum(np.bincount(floor.sheet))[:-1])
    count = 0
    for k in np.argsort([floor.points[m, 1].min() for m in members], kind="stable"):
        gaps = [floor.gap(floor.points[i], k) for i in members[k]]
        known = sorted(g for g in gaps if g is not None)
        if not known or len(known) * 4 < len(gaps) * 3:
            continue
        usual = known[len(known) // 2]
        if known[len(known) // 4] <= CLOSED or usual > (HOVERS if wide[k] else STONE_HOVERS):
            continue
        for i, g in zip(members[k], gaps):
            floor.points[i, 1] -= (usual if g is None or g > 2 * HOVERS else g) * (1 - LEFT)
        count += 1
    return count


def sides(floor, points, triangles, sheet, uv):
    """Sides below the open edges of a part of the ground where they hover: points, normals, tangents, places on the picture, triangles."""
    one = np.unique(np.floor(points / SAME).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    a, b, across = (np.concatenate([triangles[:, (k + j) % 3] for k in range(3)]) for j in range(3))
    keys = np.sort(np.stack([one[a], one[b]], 1), axis=1)
    _, first, times = np.unique(keys, axis=0, return_index=True, return_counts=True)
    out = [[], [], [], [], []]
    for e in np.sort(first[times == 1]):
        i, j, k = a[e], b[e], across[e]
        p, q = points[i], points[j]
        middle = (p + q) / 2
        gap = floor.gap(middle, sheet[i])
        if gap is None or gap <= CLOSED or gap > HOVERS:
            continue
        along = (q - p) / max(np.linalg.norm(q - p), 1e-12)
        inward = points[k] - middle
        deep = np.linalg.norm(inward - along * inward.dot(along))
        away = np.cross(along, [0.0, 1.0, 0.0])
        level = np.linalg.norm(away)
        if deep < 1e-4 or level < 1e-6:
            continue
        away /= level
        if away.dot(inward) > 0:
            away = -away
        at = len(out[0])
        for v, r in ((i, p), (j, q)):
            g = floor.gap(r, sheet[i])
            drop = (gap if g is None or g > HOVERS else g) + SINKS
            # The picture on the stone goes on around the edge.
            step = (uv[k] - (uv[i] + uv[j]) / 2) * drop / deep
            out[0] += [r, r - [0, drop, 0]]
            out[1] += [away] * 2
            out[2] += [along] * 2
            out[3] += [uv[v], uv[v] + step]
        # Counterclockwise from outside.
        turned = np.cross(along, [0.0, 1.0, 0.0]).dot(away) > 0
        out[4] += [[at + x for x in t] for t in (((0, 2, 1), (1, 2, 3)) if turned else ((0, 1, 2), (1, 3, 2)))]
    return [np.array(x) for x in out]


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=1), 1e-12)[:, None]


def down(s, rule):
    """Lets down what hovers in the ground of a scene. `rule` has the nodes and the materials of the ground."""
    parts, first, sheets = [], 0, 0
    for name in rule["nodes"]:
        [node] = s.need(name)
        for i, p, _ in s.need_parts(name, node, rule["of"]):
            way = s.world(i)
            points, triangles = s.shape(p, way)
            piece = joined(points, triangles)
            parts.append((name, i, p, way, triangles, first, piece + sheets))
            first, sheets = first + len(points), sheets + piece.max() + 1
    points = np.concatenate([s.shape(p, way)[0] for _, _, p, way, *_ in parts])
    sheet = np.concatenate([x[-1] for x in parts])
    low, high = np.full((sheets, 3), np.inf), np.full((sheets, 3), -np.inf)
    np.minimum.at(low, sheet, points)
    np.maximum.at(high, sheet, points)
    wide = (high - low)[:, [0, 2]].max(1) >= WIDE
    before = points.copy()
    floor = Floor(points, sheet, np.concatenate([t + f for *_, t, f, _ in parts]), wide)
    print(f"{lower(floor, wide)} of {sheets} parts of the ground went down")
    for name, i, p, way, triangles, f, mine in parts:
        own = points[f:f + len(mine)]
        turn = np.linalg.inv(way[:3, :3])
        if (own != before[f:f + len(mine)]).any():
            p["attributes"]["POSITION"] = s.write((own - way[:3, 3]) @ turn.T)
        q, n, t, uv, k = sides(floor, own, triangles, mine, s.read(p["attributes"]["TEXCOORD_0"]).astype(float))
        if len(k):
            s.add_mesh(i, f"{name} sides", {
                "attributes": {
                    "POSITION": s.write((q - way[:3, 3]) @ turn.T), "NORMAL": s.write(unit(n @ way[:3, :3])),
                    "TANGENT": s.write(np.c_[unit(t @ turn.T), np.ones(len(t))]), "TEXCOORD_0": s.write(uv),
                }, "indices": s.write(k.ravel()), "material": p["material"],
            })
