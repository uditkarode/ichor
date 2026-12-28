"""Finds the joints of a person whose model has no bones, out of the shape alone, and how much each bone moves the skin.

The person stands upright. The body becomes small cubes. The places that are farthest from the chest on a way through these
cubes are the hands, the feet and the top of the head. Arms, legs and neck are what gets thin between them and the trunk.
Weights are those of heat that flows from the bones through the cubes, so that an arm does not warm the hip that it is next to.
"""
from itertools import takewhile

import numba
import numpy as np
from scipy import ndimage, sparse
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import cg
from scipy.spatial import cKDTree

import figure_bones
from figure_fit import along, unit
from figure_read import Refused

# Cubes from the ground to the top of the head, to look for joints and for the first look at which way is up, and the most
# in a whole body.
CUBES, FEW, MOST = 200, 96, 170_000
# How high the hips of most people are, as a share of the height of their shoulders.
HIPS = 0.675
# How far the skin of most people is from the bones in it, as a share of their height.
THICK = {"Head": 0.05, "Neck": 0.035, "Clavicle": 0.05, "UpperArm": 0.03, "Forearm": 0.025, "Hand": 0.02, "Thigh": 0.05, "Calf": 0.035, "Foot": 0.025, "Toe0": 0.02}
THICK |= dict.fromkeys(("Pelvis", "Spine", "Spine1", "Spine2"), 0.09)
UPRIGHT = "Without bones the model has to be one person who stands on both legs, with the arms away from the body"
TAKES = ("one person in a T-pose or an A-pose", "a model with bones")


@numba.njit(cache=True)
def touched(p, size, shape):
    """Which cubes the triangles go through."""
    out = np.zeros(shape, np.bool_)
    for f in range(len(p)):
        a, b, c = p[f, 0], p[f, 1], p[f, 2]
        long = max(np.abs(b - a).max(), np.abs(c - a).max(), np.abs(c - b).max()) / size
        n = int(long * 2) + 1
        for i in range(n + 1):
            for j in range(n + 1 - i):
                x = a + (b - a) * (i / n) + (c - a) * (j / n)
                out[int(x[0] / size), int(x[1] / size), int(x[2] / size)] = True
    return out


class Cubes:
    """The inside of a body. `at` has the middle of each cube, `cell` its place in the grid, and `slot` the cube at a place."""

    def __init__(self, pos, tris, count):
        self.size = float(np.ptp(pos[:, 1])) / count
        self.first = pos.min(0) - 2.5 * self.size
        shape = tuple(int(x) for x in np.ceil(np.ptp(pos, axis=0) / self.size) + 6)
        skin = touched((pos[tris] - self.first).astype(np.float64), self.size, shape)
        # What is outside is what can be reached from there, also when the skin has small holes.
        thick = ndimage.binary_dilation(skin, np.ones((3, 3, 3)))
        rooms, _ = ndimage.label(~thick)
        out = ndimage.binary_dilation(rooms == rooms[0, 0, 0], np.ones((3, 3, 3))) & ~skin
        self.full = ~out
        # A scan with open soles is hollow. Its inside has skin on all sides of it but below.
        within = np.ones(shape, np.bool_)
        for way in ((0, 1), (0, -1), (2, 1), (2, -1), (1, -1)):
            at = [slice(None)] * 3
            at[way[0]] = slice(None, None, way[1])
            within &= np.logical_or.accumulate(skin[tuple(at)], way[0])[tuple(at)]
        if self.full.sum() < 0.7 * (within | skin).sum():
            self.full |= within
        self.full[[0, -1]] = self.full[:, [0, -1]] = self.full[:, :, [0, -1]] = False
        self.cell = np.argwhere(self.full)
        self.slot = np.full(shape, -1)
        self.slot[tuple(self.cell.T)] = np.arange(len(self.cell))
        self.at = self.first + (self.cell + 0.5) * self.size

    def links(self):
        """How far each cube is from those around it, as a graph. Loose pieces are tied to what they are nearest to."""
        rows, cols, far = [], [], []
        for x, y, z in ((x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) > (0, 0, 0)):
            other = self.slot[tuple((self.cell + [x, y, z]).T)]
            has = np.flatnonzero(other >= 0)
            rows.append(has)
            cols.append(other[has])
            far.append(np.full(len(has), self.size * np.sqrt(x * x + y * y + z * z)))
        n = len(self.cell)
        g = sparse.coo_matrix((np.concatenate(far), (np.concatenate(rows), np.concatenate(cols))), (n, n)).tocsr()
        _, piece = connected_components(g, directed=False)
        sizes = np.bincount(piece)
        main = int(np.argmax(sizes))
        if len(sizes) > 1:
            tree = cKDTree(self.at[piece == main])
            index = np.flatnonzero(piece == main)
            a, b, d = [], [], []
            for k in np.flatnonzero(np.arange(len(sizes)) != main):
                mine = np.flatnonzero(piece == k)
                gap, near = tree.query(self.at[mine])
                i = int(np.argmin(gap))
                a.append(mine[i])
                b.append(index[near[i]])
                d.append(gap[i])
            g = g + sparse.coo_matrix((d, (a, b)), (n, n)).tocsr()
        self.main = piece == main
        return g.maximum(g.T)

    def nearest(self, p):
        """The cube of each place."""
        cell = np.clip(((p - self.first) / self.size).astype(int), 0, np.array(self.slot.shape) - 1)
        found = self.slot[tuple(cell.T)]
        if (found < 0).any():
            found = np.where(found < 0, cKDTree(self.at).query(p)[1], found)
        return found


def spans(cubes, y):
    """The separate areas of a level of cubes, larger ones first: how many cubes each has and which they are."""
    areas, n = ndimage.label(cubes.full[:, y], np.ones((3, 3)))
    if n == 0:
        return []
    sizes = np.bincount(areas.ravel())[1:]
    return [(int(sizes[k]), areas == k + 1) for k in np.argsort(-sizes) if sizes[k] > 0.04 * sizes.sum() and sizes[k] > 1]


def standing(pos, tris):
    """How much a shape looks like someone who stands with y up: from 0 to 2.2, and how many legs it has."""
    c = Cubes(pos, tris, FEW)
    levels = [spans(c, y + 2) for y in range(FEW + 1)]
    legs = [len(s) for s in levels[int(FEW * 0.1) : int(FEW * 0.36)]]
    area = np.array([sum(n for n, _ in s) for s in levels], float)
    chest = area[int(FEW * 0.55) : int(FEW * 0.8)].max(initial=1.0)
    head = [len(s) == 1 and s[0][0] < 0.8 * chest for s in levels[int(FEW * 0.9) : int(FEW * 0.97)]]
    # Feet are larger than the shins above them, and the top of a head is smaller than what is below it.
    feet = area[: int(FEW * 0.04)].max(initial=0) > 1.2 * area[int(FEW * 0.07) : int(FEW * 0.12)].mean()
    # Someone who lies is not high.
    wide = np.ptp(pos[:, [0, 2]], axis=0).max() / np.ptp(pos[:, 1])
    return np.mean([n == 2 for n in legs]) + 0.6 * np.mean(head) + 0.6 * feet - max(wide - 1.15, 0) * 3, int(np.median(legs))


def turned_up(pos, tris, ups, file):
    """The turn that lets a shape stand with its shoulders along x, and its front, if the file says so, to +z."""
    best, ways, legs = -9.0, None, 0
    for k, up in enumerate(ups):
        ahead = np.array([0, 0, 1.0]) if abs(up[2]) < 0.5 else np.array([0, -np.sign(up[2]), 0]) * 1.0
        turn = np.stack([np.cross(up, ahead), up, ahead])
        much, n = standing(pos @ turn.T, tris)
        # Files mostly tell the truth about what is up.
        much -= 0.15 * (k > 0)
        legs = n if k == 0 else legs
        if much > best:
            best, ways = much, turn
    if best < 0.75:
        raise Refused(f"the model in {file} has no bones, and its shape is not that of someone who stands{f': {legs} legs or other parts of it reach the ground' if legs > 2 else ''}. {UPRIGHT}. {figure_bones.OTHER_KINDS}", TAKES)
    p = pos @ ways.T
    high = np.ptp(p[:, 1])
    y = (p[:, 1] - p[:, 1].min()) / high
    # The trunk, and arms if they are out, are wider than deep.
    some = p[(y > 0.55) & (y < 0.83)][:, [0, 2]]
    _, axes = np.linalg.eigh(np.cov((some - some.mean(0)).T))
    side = axes[:, 1] * (np.sign(axes[0, 1]) if abs(axes[0, 1]) > 0.3 else -np.sign(axes[1, 1]))
    if side[0] > np.cos(np.radians(15)):
        side = np.array([1.0, 0.0])
    elif abs(side[1]) > np.cos(np.radians(15)):
        side = np.array([0.0, np.sign(side[1])])
    across = np.array([side[0], 0, side[1]])
    return np.stack([across, [0, 1, 0], np.cross(across, [0, 1, 0])]) @ ways


class Shape:
    """What is found out about a body that stands with y up and its shoulders along x: `joints` by the standard names, and
    in `doubts` what may be wrong with them."""

    def __init__(self, pos, tris, file):
        c = Cubes(pos, tris, CUBES)
        if len(c.cell) > MOST:
            c = Cubes(pos, tris, int(CUBES * (MOST / len(c.cell)) ** (1 / 3)))
        self.cubes = c
        self.graph, self.high, self.low = c.links(), float(np.ptp(pos[:, 1])), float(pos[:, 1].min())
        self.file, self.joints, self.doubts = file, {}, []
        self.chest = self.level_middle(0.68)
        self.from_chest, self.back = self.far_from([self.chest], True)
        self.need_ground()
        lines = self.arms()
        self.trunk(lines)
        self.need_one()
        self.raise_shoulders(lines)
        self.legs(lines)
        self.lost_arms(lines)
        self.feet()

    # Heights are shares of that of the body.
    def y(self, share):
        return self.low + share * self.high

    def row(self, y):
        return int((y - self.cubes.first[1]) / self.cubes.size)

    def far_from(self, cubes, back=False):
        found = dijkstra(self.graph, indices=np.atleast_1d(cubes), min_only=True, return_predecessors=back)
        return (found[0], found[1]) if back else found

    def nearest_line(self, lines, names):
        """For each cube how far it is from the nearest of some named lines, on a way through the body, and the number of its
        name. The line of a thick part of the body reaches farther than that of a thin one."""
        c, slot = self.cubes, np.full(len(self.cubes.cell), -1)
        for name, a, b in reversed(lines):
            n = int(np.linalg.norm(b - a) / c.size * 2) + 2
            slot[c.nearest(a + (b - a) * np.linspace(0.03, 0.97, n)[:, None])] = names.index(name)
        thin = np.array([THICK["Pelvis"] - THICK.get(name.split(" ")[-1], 0) for name in names]) * self.high + 1e-6 * c.size
        # Each name is a place more, that far from all cubes on its line.
        on, n = np.flatnonzero(slot >= 0), len(slot)
        starts = sparse.coo_matrix((thin[slot[on]], (slot[on], on)), (len(names), n))
        g = sparse.bmat([[self.graph, None], [starts, sparse.csr_matrix((len(names), len(names)))]]).tocsr()
        far, _, source = dijkstra(g, indices=n + np.unique(slot[on]), min_only=True, return_predecessors=True)
        of = source[:n] - n
        return far[:n] - thin[of], of

    def level_middle(self, share):
        """A cube in the middle of the largest area at a height."""
        c, y = self.cubes, self.row(self.y(share))
        area = np.argwhere(spans(c, y)[0][1])
        x, z = area[np.argmin(np.sum((area - area.mean(0)) ** 2, 1))]
        return int(c.slot[x, y, z])

    def way(self, i):
        """The cubes from one to the chest."""
        out = [i]
        while self.back[out[-1]] >= 0:
            out.append(int(self.back[out[-1]]))
        return np.array(out)

    def need_ground(self):
        """Refuses a statue on its base, or someone beside something large."""
        c = self.cubes
        levels = c.full.sum((0, 2))
        low = levels[self.row(self.y(0.01)) : self.row(self.y(0.06))].max(initial=0)
        chest = levels[self.row(self.y(0.6)) : self.row(self.y(0.78))].max(initial=1)
        if low > 2.5 * chest:
            raise Refused(f"the model in {self.file} has no bones, and what is on its ground is larger than two feet, such as a base or something beside the person. {UPRIGHT}", TAKES)

    def need_one(self):
        """Refuses a shape whose left and right differ more than those of someone who walks, like a person with an animal."""
        full = self.cubes.full
        x = int((self.neck_at[0] - self.cubes.first[0]) / self.cubes.size)
        r = min(x, len(full) - 1 - x)
        half = full[x - r : x + r + 1]
        if (half & half[::-1]).sum() < 0.3 * ((half | half[::-1]).sum() + full.sum() - half.sum()):
            raise Refused(f"the model in {self.file} has no bones, and its left and its right are not alike, so it is not one person alone who stands. {UPRIGHT}", TAKES)

    def raise_shoulders(self, lines):
        """Wide sleeves hang together with the trunk below the shoulder. The arm goes on straight there, up to its height."""
        at = self.neck - 0.4 * min(self.head_size, 0.15 * self.high)
        for p in lines.values():
            points = p.pop("line")
            way = unit(p["UpperArm"] - p["Forearm"])
            lacks = at - p["UpperArm"][1]
            if lacks < 0.03 * self.high or way[1] < 0.3:
                continue
            p["UpperArm"] = p["UpperArm"] + way * min(lacks / way[1], 0.12 * self.high)
            points = [*points, p["UpperArm"]]
            p["Forearm"], p["Hand"] = along(points, 0.58), along(points, 0.25)

    def ends(self):
        """The ends of the body: five cubes that are far from the chest and from each other."""
        c, far, out = self.cubes, np.where(self.cubes.main, self.from_chest, 0), []
        for _ in range(7):
            i = int(np.argmax(far))
            out.append(i)
            far = np.minimum(far, np.where(c.main, self.far_from([i]), 0))
        return out

    def trunk(self, lines):
        c = self.cubes
        x0 = c.at[self.chest, 0]
        middle = np.abs(c.at[:, 0] - x0) < 0.09 * self.high
        top = np.flatnonzero(middle & c.main)
        top = top[np.argmax(c.at[top, 1])]
        self.top = c.at[top]
        # The area around the line from the head to the chest, at each height.
        way = c.at[self.way(top)]
        rows, areas, mids = [], [], []
        for y in range(self.row(self.y(0.45)), self.row(self.top[1])):
            near = way[np.argmin(np.abs(way[:, 1] - (c.first[1] + (y + 0.5) * c.size)))]
            cell = ((near - c.first) / c.size).astype(int)
            found = [a for _, a in spans(c, y)]
            mine = next((a for a in found if a[cell[0], cell[2]]), None)
            if mine is None:
                continue
            xz = np.argwhere(mine)
            rows.append(c.first[1] + (y + 0.5) * c.size)
            areas.append(np.ptp(xz[:, 0]) + 1.0)
            mids.append(c.first[[0, 2]] + (xz.mean(0) + 0.5) * c.size)
        rows, wide, mids = np.array(rows), ndimage.gaussian_filter1d(np.array(areas), 1.5), np.array(mids)
        # The neck is the narrowest between the widest of the head and the shoulders.
        share = (rows - self.low) / self.high
        # It is right above the shoulders.
        arms = [(p["UpperArm"][1] - self.low) / self.high for p in lines.values()]
        upper = (share > np.mean(arms) - 0.02) & (share < min(np.mean(arms) + 0.16, 0.955)) if arms else (share > 0.76) & (share < 0.93)
        k = np.flatnonzero(upper)
        dips = [i for i in k[2:-2] if wide[i] <= wide[i - 2 : i + 3].min() and wide[i + 1 :].max() > 1.12 * wide[i] and wide[max(k[0] - 8, 0) : i].max(initial=0) > 1.25 * wide[i]]
        if dips:
            i = min(dips, key=lambda i: wide[i])
            neck, head_size = rows[i], self.top[1] - rows[i]
        else:
            self.doubts.append("its neck does not show, as under long hair or a hood, so neck and head are where most people have them")
            i = int(np.argmin(np.abs(share - (np.mean(arms) + 0.06 if arms else 0.86))))
            neck, head_size = rows[i], 0.97 * (self.top[1] - rows[i])
        at = lambda y: np.array([mids[np.argmin(np.abs(rows - y)), 0], y, mids[np.argmin(np.abs(rows - y)), 1]])
        self.neck, self.head_size, self.neck_at = neck, head_size, at(neck)
        self.joints["Head"] = at(neck + 0.06 * head_size)
        self.joints["Neck"] = at(neck - 0.28 * min(head_size, 0.15 * self.high))
        # The neck is thinner than the shoulders that it goes into, whose middle is farther back or front.
        self.joints["Neck"][[0, 2]] = (self.joints["Neck"][[0, 2]] + at(neck)[[0, 2]]) / 2

    def legs(self, lines):
        """Both legs, from the lowest level that has two areas to the one where they meet."""
        c = self.cubes
        seen, limit = [], self.row(self.y(0.62))
        for y in range(self.row(self.y(0.02)), limit):
            two = [a for _, a in spans(c, y)[:4]]
            mids = [np.argwhere(a).mean(0) for a in two]
            legs = [(m, a) for m, a in zip(mids, two) if c.at[self.chest, 0] - 0.2 * self.high < c.first[0] + m[0] * c.size < c.at[self.chest, 0] + 0.2 * self.high]
            if len(legs) >= 2:
                legs = sorted(legs[:2], key=lambda x: -x[0][0])
                seen.append((y, [c.first[[0, 2]] + (m + 0.5) * c.size for m, _ in legs]))
        rows = np.array([y for y, _ in seen])
        heights = c.first[1] + (rows + 0.5) * c.size if len(rows) else np.zeros(0)
        share = (heights - self.low) / self.high
        # Hands beside the thighs are areas too, so what counts is where two areas begin and how long they go on.
        joined_up = 0.0
        for a, b in zip(rows, share):
            if b < 0.08 or a - 1 in rows:
                joined_up = b
            elif b > 0.12:
                break
        good = len(rows) and joined_up > 0.12
        if not good:
            raise Refused(f"the legs of the model in {self.file} can't be told apart, as under a long skirt or a robe, and it has no bones. {UPRIGHT}", TAKES)
        shoulders = np.mean([p["UpperArm"][1] for p in lines.values()]) if lines else self.neck - 0.06 * self.high
        usual = HIPS * (shoulders - self.low) / self.high
        # Thighs that touch let the legs begin lower than they do.
        hips = min(max(usual, joined_up + 0.055), 1.12 * usual)
        if joined_up < usual - 0.17:
            self.doubts.append("its thighs touch or are under a skirt or a coat, so hips and knees are where most people have them")
        ankles = 0.055 / 0.54 * hips
        line = {s: np.array([m[k] for _, m in seen]) for k, s in enumerate("LR")}
        middle = self.level_at(hips)
        for s, side in (("L", 1.0), ("R", -1.0)):
            at = lambda b: np.array([np.interp(b, share, line[s][:, 0]), self.y(b), np.interp(b, share, line[s][:, 1])])
            top = at(joined_up - 0.01)
            off = np.clip(abs(top[0] - middle[0]) * 0.95, 0.035 * self.high, 0.09 * self.high)
            hip = np.array([middle[0] + side * off, self.y(hips), 0.5 * middle[2] + 0.5 * top[2]])
            ankle = at(ankles + 0.025) * [1, 0, 1] + [0, self.y(ankles), 0]
            half = (hips + ankles) / 2
            knee = at(half) if half < joined_up - 0.01 else (hip + ankle) / 2
            self.joints |= {f"{s} Thigh": hip, f"{s} Calf": knee, f"{s} Foot": ankle}
        self.joints["Pelvis"] = (self.joints["L Thigh"] + self.joints["R Thigh"]) / 2

    def feet(self):
        """Finds the balls of the feet and which way they point, which is the front."""
        c, found, ahead = self.cubes, {}, 0.0
        height = (c.at[:, 1] - self.low) / self.high
        for s in "LR":
            ankle = self.joints[f"{s} Foot"]
            near = (np.abs(c.at[:, 0] - ankle[0]) < 0.06 * self.high) & (np.abs(c.at[:, 2] - ankle[2]) < 0.17 * self.high)
            foot, shin = c.at[near & (height < 0.03)], c.at[near & (height > 0.075) & (height < 0.1)]
            if not len(foot) or not len(shin):
                continue
            ends = np.percentile(foot[:, 2], (2, 98))
            ahead += ends.sum() - np.percentile(shin[:, 2], (2, 98)).sum()
            found[s] = foot
        front = -1.0 if ahead < 0 else 1.0
        if abs(ahead) < 0.02 * self.high:
            self.doubts.append("its feet don't tell the front from the back, so it may walk backwards")
        for s in "LR":
            ankle, tip = self.joints[f"{s} Foot"], self.joints[f"{s} Foot"] + [0, 0, front * 0.1 * self.high]
            if s in found:
                far = found[s][:, 2] * front
                tip = found[s][far > far.max() - 0.15 * np.ptp(far)].mean(0)
            self.joints[f"{s} Toe0"] = (ankle + 0.68 * (tip - ankle)) * [1, 0, 1] + [0, self.y(0.012), 0]

    def level_at(self, share):
        """The middle of the area around the trunk at a height."""
        way = self.cubes.at[self.way(self.level_middle(share))]
        return way[0] * [1, 0, 1] + [0, self.y(share), 0]

    def arms(self):
        """The joints of those arms that stand out from the body."""
        c, hands = self.cubes, {}
        x0 = c.at[self.chest, 0]
        for i in self.ends():
            p, high = c.at[i], (c.at[i, 1] - self.low) / self.high
            if high < 0.2 or abs(p[0] - x0) < 0.09 * self.high:
                continue
            s = "L" if p[0] > x0 else "R"
            if s not in hands or self.from_chest[i] > self.from_chest[hands[s]]:
                hands[s] = i
        lines, long = {}, {}
        for s, i in hands.items():
            found = self.arm_line(i)
            if found is not None:
                lines[s], long[s] = found
        for s, other in (("L", "R"), ("R", "L")):
            if s in lines and other in lines and long[s] < 0.72 * long[other]:
                # An arm that is much shorter than the other one touches the body on its way.
                del lines[s]
        return lines

    def lost_arms(self, lines):
        """Adds the arms that were found, and guesses the others."""
        lost = [s for s in "LR" if s not in lines]
        if len(lost) == 2 and len(self.cubes.cell) * self.cubes.size**3 > 0.035 * self.high**3:
            raise Refused(f"the model in {self.file} has no bones, neither of its arms stands out from the body, and it is built too unlike most people to guess where they are. {UPRIGHT}", TAKES)
        if lost:
            which = "both arms touch" if len(lost) == 2 else f"its {'left' if lost == ['L'] else 'right'} arm touches"
            self.doubts.append(f"{which} the body, so where the joints are is a guess, and clothes stretch or show holes there when an arm is raised. It does for someone who stands, walks and talks far from the camera")
        for s, side in (("L", 1.0), ("R", -1.0)):
            if s in lines:
                self.joints |= {f"{s} {b}": p for b, p in lines[s].items()}
            else:
                self.guess_arm(s, side, lines)

    def arm_line(self, tip):
        """The joints of an arm from the end of its hand. An arm ends where a cut across it gets much larger, at the trunk."""
        c = self.cubes
        far = self.far_from([tip])
        step = 2.0 * c.size
        most = int(0.62 * self.high / step)
        ring = np.minimum((far / step).astype(int), most)
        area = np.bincount(ring, minlength=most + 1)[:most].astype(float)
        mids = np.stack([np.bincount(ring, c.at[:, k], most + 1)[:most] / np.maximum(area, 1) for k in range(3)], 1)
        k0 = int(0.10 * self.high / step)
        chest = c.full[:, self.row(self.y(0.68))].sum() * 2.0
        # From where the cut is as large as one through the trunk, back to where it begins to grow.
        joined_up = next((k for k in range(k0, most) if area[k] > max(0.75 * chest, 2.1 * np.median(area[k0 // 2 : k + 1]))), None)
        if joined_up is None:
            return None
        least = max(joined_up - int(0.09 * self.high / step), k0)
        while joined_up > least and area[joined_up - 1] < 0.93 * area[joined_up]:
            joined_up -= 1
        joined_up += 1
        points = mids[: joined_up + 1]
        end = points[-1]
        long = float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())
        if long < 0.2 * self.high or end[1] < self.y(0.5):
            return None
        shoulder = points[-1]
        smooth = np.array([along(points, t) for t in np.linspace(0, 1, 41)])
        wrist = along(points, 0.25)
        # Someone who bends an arm shows the elbow.
        chord = unit(shoulder - wrist)
        off = smooth - wrist
        bend = np.linalg.norm(off - np.outer(off @ chord, chord), axis=1)
        k = 18 + int(np.argmax(bend[18:30]))
        elbow = smooth[k] if bend[k] > 0.12 * np.linalg.norm(shoulder - wrist) else along(points, 0.58)
        return {"UpperArm": shoulder, "Forearm": elbow, "Hand": wrist, "tip": c.at[tip], "line": points}, long

    def guess_arm(self, s, side, lines):
        """An arm that hangs beside the body, like the other one if that is known."""
        neck, high = self.joints["Neck"], self.high
        other = lines.get("R" if s == "L" else "L")
        shoulder = np.array([neck[0] + side * 0.1 * high, self.neck - 0.06 * high, neck[2]])
        if other is not None:
            shoulder = other["UpperArm"] * [-1, 1, 1] + [2 * neck[0], 0, 0]
        c = self.cubes
        out = {"UpperArm": shoulder}
        for name, down in (("Forearm", 0.17), ("Hand", 0.315), ("tip", 0.41)):
            y = shoulder[1] - down * high
            level = c.at[(np.abs(c.at[:, 1] - y) < c.size) & ((c.at[:, 0] - neck[0]) * side > 0.05 * high)]
            # The arm is the outermost part.
            edge = level[(level[:, 0] * side) > (level[:, 0] * side).max() - 0.05 * high] if len(level) else np.array([[shoulder[0], y, shoulder[2]]])
            out[name] = np.array([edge[:, 0].mean(), y, edge[:, 2].mean()])
        self.joints |= {f"{s} {b}": p for b, p in out.items()}


# --- Weights


def bone_lines(at, tips, top):
    """The line that each bone of the standard skeleton is on in the body."""
    out = [("Pelvis", at["L Thigh"], at["R Thigh"]), ("Pelvis", at["Pelvis"], at["Spine"]), ("Spine", at["Spine"], at["Spine1"]), ("Spine1", at["Spine1"], at["Spine2"]), ("Spine2", at["Spine2"], at["Neck"]), ("Neck", at["Neck"], at["Head"]), ("Head", at["Head"], top)]
    for s in "LR":
        n = lambda b: at[f"{s} {b}"]
        clavicle = n("Clavicle") + 0.35 * (n("UpperArm") - n("Clavicle"))
        out += [(f"{s} Clavicle", clavicle, n("Clavicle") + 0.8 * (n("UpperArm") - n("Clavicle"))), (f"{s} UpperArm", n("UpperArm"), n("Forearm")), (f"{s} Forearm", n("Forearm"), n("Hand")), (f"{s} Hand", n("Hand"), tips[s])]
        out += [(f"{s} Thigh", n("Thigh"), n("Calf")), (f"{s} Calf", n("Calf"), n("Foot")), (f"{s} Foot", n("Foot"), n("Toe0")), (f"{s} Toe0", n("Toe0"), n("Toe0") + 0.5 * (n("Toe0") - n("Foot")) * [1, 0, 1])]
    return out


def warmed(shape, lines, names, pos):
    """How much each named bone moves each place of the skin: the heat that gets there when that bone alone is warm."""
    c = shape.cubes
    far, of = shape.nearest_line(lines, names)
    # Heat gets lost to the nearest bone the faster, the closer that is.
    near = np.maximum(far / c.size, 0.5)
    held = 1.6 / near**2
    g = shape.graph.copy()
    g.data = 1.0 / np.maximum(g.data / c.size, 1.0) ** 2 / 6
    flow = sparse.diags(np.asarray(g.sum(1)).ravel() + held) - g
    scale = sparse.diags(1.0 / flow.diagonal())
    out = np.zeros((len(c.cell), len(names)), np.float32)
    for k in np.unique(of):
        x, _ = cg(flow, np.where(of == k, held, 0.0), rtol=1e-3, maxiter=300, M=scale)
        out[:, k] = np.clip(x, 0, 1)
    return blended(c, out, pos)


def blended(c, values, pos):
    """What cubes have, between their middles."""
    p = (pos - c.first) / c.size - 0.5
    low = np.floor(p).astype(int)
    part = p - low
    out, total = np.zeros((len(pos), values.shape[1]), np.float32), np.zeros(len(pos))
    for x, y, z in np.ndindex(2, 2, 2):
        i = c.slot[tuple(np.clip(low + [x, y, z], 0, np.array(c.slot.shape) - 1).T)]
        w = np.where(i >= 0, np.prod(np.where([x, y, z], part, 1 - part), 1) + 1e-6, 0)
        out += values[np.maximum(i, 0)] * w[:, None].astype(np.float32)
        total += w
    bare = total <= 0
    out[bare], total[bare] = values[c.nearest(pos[bare])] if bare.any() else 0, 1
    out[out < 0.02 * out.max(1, keepdims=True)] = 0
    return out / np.maximum(out.sum(1, keepdims=True), 1e-9)


# What moves as one when it comes to which parts of a body are close to one another.
TRUNK = ("Pelvis", "Spine", "Spine1", "Spine2", "Neck")

# The joints that are looked for, with the one that each hangs on.
MAIN = {"Pelvis": None, "Neck": "Pelvis", "Head": "Neck"}
for _s in "LR":
    MAIN |= {f"{_s} {a}": b if b in MAIN else f"{_s} {b}" for a, b in (("UpperArm", "Neck"), ("Forearm", "UpperArm"), ("Hand", "Forearm"), ("Thigh", "Pelvis"), ("Calf", "Thigh"), ("Foot", "Calf"), ("Toe0", "Foot"))}


def weights_for(rig, std, at, pos):
    """How much each standard bone moves each place of a body whose rig came from `rig_for`, once its joints are known."""
    shape = rig.shape
    there = {b: rig.back(p) for b, p in at.items() if isinstance(b, str) and np.ndim(p) == 1}
    ends = [shape.joints[f"{s} tip"] for s in "LR"]
    tips = {s: min(ends, key=lambda p: np.linalg.norm(p - there[f"{s} Hand"])) for s in "LR"}
    return warmed(shape, bone_lines(there, tips, shape.top), std.names, rig.back(pos))


def take_apart(body, std, weights):
    """Parts of a body that only touch, such as a hand and a thigh or both feet, come apart: a place moves with bones that hang
    close to one another, and the triangles from one such part to the other go."""
    ways = [[*takewhile(lambda a: a not in TRUNK, [b, *std.above(b)]), ""] for b in std.names]
    steps = lambda a, b: min(i + b.index(x) for i, x in enumerate(a) if x in b)
    close = np.array([[steps(a, b) <= 2 for b in ways] for a in ways])
    _, same = np.unique(np.round(body.pos / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    n, sides = same.max() + 1, body.tris[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    most = weights.argmax(1)
    firm = close[most[sides[:, 0]], most[sides[:, 1]]]
    # A piece of the trousers that the hand holds goes back to them.
    a, b = same[sides[firm]].T
    _, piece = connected_components(sparse.coo_matrix((np.ones(len(a)), (a, b)), (n, n)), directed=False)
    piece = piece[same]
    main = np.bincount(piece).argmax()
    cut = sides[~firm]
    cut = np.concatenate([cut, cut[:, ::-1]])
    for k in np.setdiff1d(piece[cut], main):
        beside = most[cut[(piece[cut[:, 0]] == k) & (piece[cut[:, 1]] != k), 1]]
        if len(beside):
            bone, mine = np.bincount(beside).argmax(), piece == k
            weights[mine] = np.where(close[bone], weights[mine], 0)
            weights[mine, bone] += 1e-3
    most = weights.argmax(1)
    weights = np.where(close[most], weights, 0)
    a, b, c = most[body.tris].T
    keep = close[a, b] & close[b, c] & close[c, a]
    body.tris, body.part, body.look = body.tris[keep], body.part[keep], body.look[keep]
    return weights / weights.sum(1, keepdims=True)


def rig_for(model, body, ups):
    """A rig whose nodes are the joints that were found, for a body that has none. The body turns upright for it."""
    file = model.path.name
    ways = turned_up(body.pos, body.tris, ups, file)
    body.pos, body.nor = body.pos @ ways.T, body.nor @ ways.T
    body.morphs = [(name, first, d @ ways.T) for name, first, d in body.morphs]
    shape = Shape(body.pos, body.tris, file)
    names = list(MAIN)
    model.names, model.parents, model.aims = names, [None if up is None else names.index(up) for up in MAIN.values()], {}
    rig = figure_bones.Rig(model, np.array([shape.joints[b] for b in MAIN]), set(range(len(MAIN))))
    rig.of = {b: i for i, b in enumerate(MAIN)}
    rig.how, rig.shape = "by its shape", shape
    # Which bone a place is nearest to, on a way through the body, tells where hands and feet are.
    lines = [(b, shape.joints[b], shape.joints[to]) for b, to in (("Pelvis", "Neck"), ("Neck", "Head"))]
    lines.append(("Head", shape.joints["Head"], shape.top))
    for s in "LR":
        lines += [(f"{s} {a}", shape.joints[f"{s} {a}"], shape.joints[f"{s} {b}"]) for a, b in (("UpperArm", "Forearm"), ("Forearm", "Hand"), ("Hand", "tip"), ("Thigh", "Calf"), ("Calf", "Foot"), ("Foot", "Toe0"))]
    _, of = shape.nearest_line(lines, names)
    mine = of[shape.cubes.nearest(body.pos)]
    body.on, body.much = np.pad(mine[:, None], ((0, 0), (0, 7))), np.pad(np.ones((len(mine), 1)), ((0, 0), (0, 7)))
    rig.guessed += shape.doubts
    return rig
