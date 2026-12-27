# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "meshoptimizer==0.2.30a0", "numba", "pillow", "numpy", "scipy", "ufbx==0.0.13"]
# ///
"""Seats scanned people in the poses of tools/honore_people.py: it bends scans of tools/scans.py, who all stand, and writes
them as figures with bones.

tools/honore.py makes the guests who are missing. To make some again: uv run tools/seated.py [NAME ...]. NAME is that of a
guest in GUESTS.

A scan is one closed skin around body and clothes. Bones go where tools/joints.json has the joints. Heat that flows from the
bones along the surface says how much each place moves with each bone. Where arms, trunk and legs touched in the scan, the
surface is cut and both sides are closed. The mesh is then bent once and bound to the bones in that pose, so that breath and
glances still move it.
"""
import concurrent.futures as futures
import copy
import json
import pathlib
import sys

import numpy as np
from PIL import Image
from scipy import ndimage, sparse
from scipy.interpolate import PchipInterpolator
from scipy.sparse.csgraph import breadth_first_order, connected_components, maximum_flow
from scipy.sparse.linalg import splu
from scipy.spatial import ConvexHull, cKDTree
from scipy.spatial.transform import Rotation

import hair
import hoods
import patches
import poses
import props
import scans
import wrinkles
from pack import Gltf, load_gltf, tangents, to_dds
from poses import unit
from raster import blend, raster
from shapes import Bag, Frame

ROOT = pathlib.Path(__file__).resolve().parent.parent
CLIPS = ROOT / "assets/people/clips"
JOINTS = ROOT / "tools/joints.json"
WIDE = 4096
# The share of the triangles and how far they may move, in meters, for up to 3.7 m from the camera, up to 11.5 m and beyond.
LEVELS = ((1.0, 0.0), (0.4, 0.002), (0.12, 0.006))


class Guest:
    """How a scan becomes someone at a table.

    `hold` has hands that stay where the scan has them beside another part, like a phone at the ear. `armpit` is how far down
    an upper arm may be joined to the trunk, as a part of its length. `dye` changes the picture. `drops` finds what hands let
    go. `stub` is how much of the top of the head is only a stub, in meters, because the scanner saw little of it. `size`
    makes someone taller. `phone` is one whose screen the scanner could not see: the hand, the middle of its back, and where
    its long side and its screen point. `folds` says how loose a jacket or shirt is, as `creased` wants it. `collar` closes a
    shirt that is open at the neck, up to that height over the joint of the neck, in meters, with a ribbed band. `wears` is the cloth above and
    below the waist, as CLOTH in tools/people.py numbers it. `hooded` hangs a hood of tools/hoods.py from the collar. `hem` is
    how high above the ground the hem of a coat is that goes around both legs. `dotted` tells of a print above the waist that
    the relief took for bumps. `hat` has places from the joint of the head where the scan of a hat's brim has holes. `combed` is how often lumps in the hair
    are evened out."""

    def __init__(self, scan, dye=None, hold=None, armpit=0.42, drops=None, stub=0.0, glasses=False, size=1.0, phone=None, folds=None, collar=None, wears=(1, 2), hooded=False, hem=None, dotted=False, hat=(), combed=0):
        self.scan, self.dye, self.hold, self.armpit = scan, dye, hold or {}, armpit
        self.drops, self.stub, self.glasses, self.size, self.phone = drops, stub, glasses, size, phone
        self.folds, self.collar, self.wears, self.hooded, self.hem, self.dotted, self.hat, self.combed = folds, collar, wears, hooded, hem, dotted, hat, combed


# --- The parts of a body

# Each part with the bones where it begins and ends, how thick it is, and how far its weights reach over the next one.
PARTS = [
    ("Pelvis", "Pelvis", "Spine", 0.13, 0.05), ("Spine", "Spine", "Spine1", 0.13, 0.06), ("Spine1", "Spine1", "Spine2", 0.13, 0.06),
    ("Spine2", "Spine2", "Neck", 0.13, 0.045), ("Neck", "Neck", "Head", 0.06, 0.02), ("Head", "Head", None, 0.09, 0.018),
]  # fmt: skip
MEET = [("Pelvis", "Spine"), ("Spine", "Spine1"), ("Spine1", "Spine2"), ("Spine2", "Neck"), ("Neck", "Head"), ("Spine2", "Head"), ("L Thigh", "R Thigh")]
for _s in ("L ", "R "):
    PARTS += [
        (_s + "UpperArm", _s + "UpperArm", _s + "Forearm", 0.05, 0.030), (_s + "Forearm", _s + "Forearm", _s + "Hand", 0.042, 0.022), (_s + "Hand", _s + "Hand", None, 0.03, 0.010),
        (_s + "Thigh", _s + "Thigh", _s + "Calf", 0.075, 0.04), (_s + "Calf", _s + "Calf", _s + "Foot", 0.05, 0.030), (_s + "Foot", _s + "Foot", _s + "Toe0", 0.035, 0.015),
    ]  # fmt: skip
    MEET += [("Spine2", _s + "UpperArm"), ("Neck", _s + "UpperArm"), (_s + "UpperArm", _s + "Forearm"), (_s + "Forearm", _s + "Hand"), ("Pelvis", _s + "Thigh"), ("Spine", _s + "Thigh"), (_s + "Thigh", _s + "Calf"), (_s + "Calf", _s + "Foot")]
NAMES = [p[0] for p in PARTS]
I = NAMES.index
TRUNK = ("Pelvis", "Spine", "Spine1", "Spine2")
LEGS = [I(f"{s} {b}") for s in "LR" for b in ("Thigh", "Calf")]
# Heights above the hips of a trunk that is as long as that of the figures of assets/people.
HEIGHTS = {"Spine": 0.12, "Spine1": 0.273, "Spine2": 0.426, "Neck": 0.60}
SHOULDERS = 0.533


def axes(along, across):
    """A turn whose first way is `along`, with `across` as close to the second as it gets."""
    x = unit(along)
    y = unit(across - x * (across @ x))
    return np.stack([x, y, np.cross(x, y)], 1)


def limbs(at, turns, palms):
    """How arms and legs are turned, by the planes in which they bend. A knee that is straight bends to the back of its foot."""
    for s in ("L ", "R "):
        a, b, c = (at[s + n] for n in ("UpperArm", "Forearm", "Hand"))
        turns[s + "UpperArm"], turns[s + "Forearm"] = axes(b - a, np.cross(b - a, c - b)), axes(c - b, np.cross(b - a, c - b))
        turns[s + "Hand"] = axes(*palms[s[0]]) if s[0] in palms else turns[s + "Forearm"]
        a, b, c, d = (at[s + n] for n in ("Thigh", "Calf", "Foot", "Toe0"))
        ahead = d - c
        bends = np.cross(b - a, c - b)
        bent = np.linalg.norm(bends) > 0.5 * np.linalg.norm(b - a) * np.linalg.norm(c - b)
        turns[s + "Thigh"], turns[s + "Calf"] = (axes(v, bends if bent else np.cross(ahead, v)) for v in (b - a, c - b))
        turns[s + "Foot"] = axes(ahead, np.cross(ahead, b - c))
    return turns


class Skeleton:
    """The joints of a scan as places, and the turn of each part from a figure that stands upright."""

    def __init__(self, found):
        body = np.array(found["body"])
        up = unit(body[11] + body[12] - body[23] - body[24])
        # Joints of shoulders are below what can be seen of them.
        body[[11, 12]] -= up * 0.02
        at = {"Pelvis": (body[23] + body[24]) / 2}
        middle = (body[11] + body[12]) / 2
        self.size = np.linalg.norm(middle - at["Pelvis"]) / SHOULDERS

        def upright(side):
            z = unit(np.cross(side, up))
            return np.stack([np.cross(up, z), up, z], 1)

        hips, chest = upright(body[23] - body[24]), upright(body[11] - body[12])
        twist = Rotation.from_matrix(chest @ hips.T).as_rotvec()
        turns = {"Pelvis": hips, "Spine2": chest}
        for n, part in (("Spine", 0.35), ("Spine1", 0.7)):
            turns[n] = Rotation.from_rotvec(twist * part).as_matrix() @ hips
        for n, h in HEIGHTS.items():
            at[n] = at["Pelvis"] + up * h * self.size
        at["Neck"] = at["Neck"] + chest @ [0, 0, 0.013 * self.size]
        eyes = (body[2] + body[5]) / 2
        ears, x = (body[7] + body[8]) / 2, unit(body[7] - body[8])
        # A nose points down from the ears of a head that is upright.
        nose = Rotation.from_rotvec(-x * np.radians(12)).apply(body[0] - ears)
        z = unit(nose - x * (nose @ x))
        turns["Head"] = np.stack([x, np.cross(z, x), z], 1)
        # The middle of the eyes is behind what can be seen of them.
        self.eyes = eyes - turns["Head"][:, 2] * 0.012
        turns["Neck"] = Rotation.from_rotvec(Rotation.from_matrix(turns["Head"] @ chest.T).as_rotvec() * 0.45).as_matrix() @ chest
        at["Head"] = ears - turns["Head"] @ [0, 0.105, 0.03]
        palms = {}
        for i, s in enumerate("LR"):
            for bone, k in (("UpperArm", 11), ("Forearm", 13), ("Hand", 15), ("Thigh", 23), ("Calf", 25), ("Foot", 27), ("Toe0", 31)):
                at[f"{s} {bone}"] = body[k + i]
            if s in found:
                hand = np.array(found[s])
                at[f"{s} Hand"] = (hand[0] + body[15 + i]) / 2
                fingers, over = hand[9] - hand[0], hand[5] - hand[17]
                palms[s] = fingers, np.cross(fingers, over) if s == "L" else np.cross(over, fingers)
        self.at, self.turns = at, limbs(at, turns, palms)

    def ends(self, name):
        _, a, b, _, _ = PARTS[I(name)]
        a = self.at[a]
        if name == "Head":
            return a, a + self.turns["Head"] @ [0, 0.17, 0.02]
        if name.endswith("Hand"):
            return a, a + self.turns[name][:, 0] * 0.17
        return a, self.at[b]


def beside(p, a, b):
    """How far along a line from `a` to `b` each point is, and its way from there."""
    d = b - a
    u = np.clip((p - a) @ d / (d @ d), 0, 1)
    return u, p - a - u[:, None] * d


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def normals(pos, tris):
    n = np.zeros_like(pos)
    of_face = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    for k in range(3):
        for c in range(3):
            n[:, c] += np.bincount(tris[:, k], of_face[:, c], len(pos))
    return unit(n)


def edges(tris):
    return np.unique(np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1), axis=0)


def pieces(pairs, count):
    return connected_components(sparse.coo_matrix((np.ones(len(pairs)), pairs.T), (count, count)), False)[1]


def mixer(tris, count):
    """A matrix that gives each vertex the mean of those around it."""
    around = -patches.laplacian(tris, count)
    around.setdiag(0)
    return sparse.diags(1 / np.maximum(np.asarray(around.sum(1)).ravel(), 1)) @ around


# --- Which part each place belongs to


class Body:
    """A scan with its skeleton. `pos` and `part` belong to vertices, `uv` to corners in the picture."""

    def __init__(self, guest):
        s = scans.prepared(guest.scan)
        found = json.loads(JOINTS.read_text())[guest.scan]
        self.guest, self.bones = guest, Skeleton({k: np.array(v) * guest.size for k, v in found.items()})
        # Scans face -z and figures z.
        self.pos, self.uv, self.tris, self.corners, self.picture = s.pos * np.array([-1, 1, -1]) * guest.size, s.uv, s.tris, s.corners, s.picture
        self.scanned = len(self.pos), len(self.tris)
        self.color = self.at_vertices((np.asarray(self.picture.resize((WIDE // 2, WIDE // 2), Image.LANCZOS)) / 255.0) ** 2.2)
        self.skin, self.hair, _ = (self.at_vertices(np.asarray(scans.map_of(guest.scan, "mask")) / 255.0) > 0.5).T
        if guest.stub:
            low = self.pos[np.unique(self.tris)][:, 1].max() - guest.stub
            self.pos[:, 1] = np.where(self.pos[:, 1] > low, low + (self.pos[:, 1] - low) * 0.35, self.pos[:, 1])

    def at_vertices(self, picture):
        """The mean of what a picture has at the corners of each vertex."""
        x, y = np.clip((self.uv * picture.shape[1::-1]).astype(int), 0, np.array(picture.shape[1::-1]) - 1).T
        tris, corners = self.tris[: self.scanned[1]].ravel(), self.corners[: self.scanned[1]].ravel()
        count = np.maximum(np.bincount(tris, minlength=len(self.pos)), 1)
        return np.stack([np.bincount(tris, c, len(self.pos)) for c in picture[y, x][corners].T], 1) / count[:, None]

    def in_head(self):
        return (self.pos - self.bones.at["Head"]) @ self.bones.turns["Head"]

    def find_parts(self):
        """Gives each vertex to the nearest part whose surface faces away from its bones."""
        out, away = normals(self.pos, self.tris), []
        for name, _, _, thick, _ in PARTS:
            _, q = beside(self.pos, *self.bones.ends(name))
            if name in TRUNK:
                # A trunk is wider than deep.
                side = self.bones.turns[name][:, 0]
                q = q - side * np.clip(q @ side, -0.07, 0.07)[:, None]
                thick -= 0.05
            facing = np.sum(unit(q) * out, 1)
            away.append(np.maximum(np.linalg.norm(q, axis=1) - thick, 0) + np.where(facing < -0.1, 0.05 - 0.10 * facing, 0))
        self.part = np.argmin(away, 0)

        head, mean = self.in_head(), mixer(self.tris, len(self.pos))
        above = np.isin(self.part, [I("Neck"), I("Head")])
        self.part[above & ~self.skin & ~self.hair & (head[:, 1] < 0)] = I("Spine2")
        self.part[above & self.skin & (head[:, 1] > 0.01)] = I("Head")
        share = self.skin.astype(float)
        for _ in range(6):
            share = mean @ share
        self.skin = share > 0.5
        self.hair &= ~self.skin
        self.tidy()
        self.covered = np.zeros(len(self.pos), bool)
        if self.guest.collar is not None:
            high = (self.pos - self.bones.at["Neck"]) @ self.bones.turns["Spine2"][:, 1]
            self.covered = (self.skin | self.hair) & np.isin(self.part, [I("Neck"), I("Spine2")]) & (high < self.guest.collar)
            self.skin &= ~self.covered
            self.hair &= ~self.covered

    def tidy(self):
        """Small islands of a part go to the part around them."""
        e, count = edges(self.tris), len(self.pos)
        for _ in range(4):
            piece = pieces(e[self.part[e[:, 0]] == self.part[e[:, 1]]], count)
            size, owner, largest = np.bincount(piece), np.zeros(piece.max() + 1, int), np.zeros(len(PARTS), int)
            owner[piece] = self.part
            np.maximum.at(largest, owner, size)
            small = size[piece] < 0.35 * largest[self.part]
            if not small.any():
                return
            grown = np.where(small, -1, self.part)
            for _ in range(400):
                for a, b in (e.T, e.T[::-1]):
                    m = (grown[a] < 0) & (grown[b] >= 0)
                    grown[a[m]] = grown[b[m]]
                if (grown >= 0).all():
                    break
            self.part = np.where(grown < 0, self.part, grown)

    # --- Where parts touched

    def cut(self):
        """Takes away the triangles between parts that do not meet, and closes the holes with patches."""
        meet = np.eye(len(PARTS), dtype=bool)
        pairs = MEET + [(f"{s} Hand", to) for s, other in self.guest.hold.items() for to in (other, "Neck")]
        for a, b in pairs:
            meet[I(a), I(b)] = meet[I(b), I(a)] = True
        of = self.part[self.tris]
        bad = ~meet[of[:, [0, 1, 2]], of[:, [1, 2, 0]]].all(1)
        joins = lambda a, b: (of == I(a)).any(1) & (of == I(b)).any(1)
        for s in "LR":
            u, _ = beside(self.pos, *self.bones.ends(f"{s} UpperArm"))
            for n in ("Spine2", "Neck"):
                bad |= joins(f"{s} UpperArm", n) & (u[self.tris].max(1) > self.guest.armpit)
        height = self.pos[self.tris][:, :, 1].min(1)
        bad |= joins("L Thigh", "R Thigh") & (height < self.bones.at["Pelvis"][1] - 0.14) & (height < (self.guest.hem or 9.0))
        # The rims are ragged and dark, so cloth goes a bit farther away.
        cloth_ = ~(self.skin | self.hair | np.isin(self.part, [I(n) for n in NAMES if n.endswith(("Head", "Hand", "Foot"))]))[self.tris].any(1)
        for _ in range(3):
            rim = np.zeros(len(self.pos), bool)
            rim[self.tris[bad]] = True
            bad |= cloth_ & rim[self.tris].any(1)
        if self.guest.drops:
            bad |= (self.guest.drops(self) & np.isin(self.part, [I("L Hand"), I("R Hand")]))[self.tris].any(1)
        self.tris, self.corners = self.tris[~bad], self.corners[~bad]
        piece = pieces(edges(self.tris), len(self.pos))
        keep = np.bincount(piece)[piece[self.tris[:, 0]]] > 200
        self.tris, self.corners = self.tris[keep], self.corners[keep]
        self.close()

    def close(self):
        self.scanned = len(self.pos), len(self.tris)
        pos, uv, part, tris, corners = [self.pos], [self.uv], [self.part], [self.tris], [self.corners]
        count, count_uv = len(self.pos), len(self.uv)
        side = np.array([0 if n in TRUNK + ("Neck", "Head") else "LR".index(n[0]) + (1 if n[2:] in ("UpperArm", "Forearm", "Hand") else 3) for n in NAMES])
        for whole in patches.loops(self.tris, count):
            if self.pos[whole][:, 1].max() < 0.05:
                continue
            if len(whole) > 12 and not self.skin[whole].any():
                for _ in range(10):
                    p = pos[0][whole]
                    pos[0][whole] = p * 0.5 + (np.roll(p, 1, 0) + np.roll(p, -1, 0)) * 0.25
            sides = side[self.part[whole]]
            if np.isin(sides, (1, 2)).any():
                # Beside an arm, trunk and legs are one side.
                sides[sides > 2] = 0
            for rim in patches.by_side(whole, sides):
                p, t = patches.patch(self.pos[rim], 0.012)
                index = np.concatenate([rim, count + np.arange(len(p) - len(rim))])
                pos.append(p[len(rim):])
                uv.append(np.zeros((len(p), 2)))
                part.append(np.full(len(p) - len(rim), -1))
                tris.append(index[t])
                corners.append(count_uv + t)
                count, count_uv = count + len(p) - len(rim), count_uv + len(p)
        self.pos, self.uv, self.part, self.tris, self.corners = (np.concatenate(a) for a in (pos, uv, part, tris, corners))
        grow = lambda a: np.concatenate([a, np.zeros(count - len(a), bool)])
        self.skin, self.hair, self.covered = grow(self.skin), grow(self.hair), grow(self.covered)

    def laid_out(self, pictures):
        """Lays the body out again, and returns the pictures for that. Patches mix the colors around their rims, and the
        first picture also gets threads there."""
        vertices, tris = self.scanned
        flow, colors = patches.laplacian(self.tris, len(self.pos))[vertices:], []
        inside = splu(flow[:, vertices:].tocsc())
        into_patches = lambda c: inside.solve(-(flow[:, :vertices] @ c[:vertices]))
        around, kinds = mixer(self.tris[:tris], len(self.pos)), np.stack([self.skin, self.hair, ~self.skin & ~self.hair], 1).astype(float)
        for picture in pictures:
            c = self.at_vertices(np.asarray(picture).astype(np.float32))
            mixed = np.zeros_like(c)
            for kind in kinds.T:
                much, share = c * kind[:, None], kind
                for _ in range(8):
                    much, share = around @ much, around @ share
                mixed += kind[:, None] * much / np.maximum(share, 1e-6)[:, None]
            c[vertices:] = into_patches(mixed)
            colors.append(c)
        carried = scans.laid_out(self)
        first, *others = (carried(p, tris, c) for p, c in zip(pictures, colors))
        legs = np.isin(self.part, [I(n) for n in ("Pelvis", "L Thigh", "R Thigh", "L Calf", "R Calf")])
        for m in (legs, ~legs):
            share = (kinds[:, 2] * m)[:, None]
            share[vertices:] = into_patches(share)
            first = self.with_threads(first, share[:, 0])
        return [first, *others]

    def with_threads(self, picture, cloth):
        """Adds threads to the patches, where they are `cloth`: those of the largest piece of the same cloth in the picture."""
        n, size = self.scanned[1], picture.size[0]
        points = np.concatenate([self.uv * size, np.ones((len(self.uv), 1))], 1)
        ids, share = raster(points, self.corners[:n].astype(np.int64), size, size)
        used = ids >= 0
        used[used] = blend(cloth, self.tris, ids, share) > 0.98
        room = ndimage.distance_transform_cdt(np.pad(used, 1), "chessboard")[1:-1, 1:-1]
        y, x = np.unravel_index(np.argmax(room), room.shape)
        r = int(min(room[y, x], 256)) - 4
        if r < 24:
            return picture
        a = np.asarray(picture).astype(np.float32)
        piece = a[y - r : y + r, x - r : x + r]
        piece = piece - np.stack([ndimage.gaussian_filter(piece[..., c], 8) for c in range(3)], 2)
        # Without the dark lines of stripes and seams, which would show again and again.
        piece = np.maximum(piece, -4 * np.median(np.abs(piece)))
        ids, share = raster(points, self.corners[n:].astype(np.int64), size, size)
        at = np.nonzero(ids >= 0)
        there, back = blend(cloth, self.tris[n:], ids, share), lambda k: np.abs(k % (4 * r - 2) - (2 * r - 1))
        a[at] += there[:, None] * piece[back(at[0]), back(at[1])]
        return Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8))

    def drawn(self, values, size, grow=0):
        """Values of vertices in the picture, and where it is in use."""
        n = self.scanned[1]
        ids, share = raster(np.concatenate([self.uv * size, np.ones((len(self.uv), 1))], 1), self.corners[:n].astype(np.int64), size, size)
        used = ids >= 0
        out = np.zeros((size, size), np.float32)
        out[used] = blend(np.asarray(values, np.float32), self.tris, ids, share)
        if grow:
            off, near = ndimage.distance_transform_edt(~used, return_indices=True)
            out = np.where(off <= grow, out[near[0], near[1]], 0)
        return out, used

    def weigh(self):
        """How much each vertex moves with each part."""
        e, count = edges(self.tris), len(self.pos)
        flow, step = patches.laplacian(self.tris, count), np.linalg.norm(self.pos[e[:, 0]] - self.pos[e[:, 1]], axis=1).mean()
        known, reach = self.part >= 0, np.array([p[4] for p in PARTS])

        def spread(rate, held):
            return splu((flow + sparse.diags(rate)).tocsc()).solve(rate[:, None] * held)

        one = np.zeros((count, len(PARTS)))
        one[np.nonzero(known)[0], self.part[known]] = 1
        w = np.clip(spread(np.where(known, (step / reach[self.part]) ** 2, 1e-7), one), 0, None)
        if self.hair.any():
            # Hair hangs from the head and lies on the back.
            high = self.in_head()[:, 1]
            with_head = 0.1 + 0.9 * smoothstep(1.15 * min(high[self.hair].min(), 0), 0.02, high)
            hanging = np.zeros_like(w)
            hanging[:, I("Head")], hanging[:, I("Spine2")] = with_head, 1 - with_head
            w = spread(np.where(self.hair, 0.02, 0.5), np.where(self.hair[:, None], hanging, w))
        if self.guest.hem:
            w = self.with_skirt(w, spread)
        w[w < 0.01] = 0
        self.weights = w / np.maximum(w.sum(1, keepdims=True), 1e-9)

    def with_skirt(self, w, spread):
        """The skirt of a coat hangs from the hips. The lower a place, the more it goes along with the leg behind it."""
        hips, hem = self.bones.at["Pelvis"], self.guest.hem
        coat = np.isin(self.part, [I("Pelvis"), I("L Thigh"), I("R Thigh")]) & ~self.hair & ~self.skin & (self.pos[:, 1] > hem) & (self.pos[:, 1] < hips[1])
        low = 0.75 * smoothstep(0, 1, (hips[1] - self.pos[:, 1]) / (hips[1] - hem))
        left = smoothstep(-0.13, 0.13, (self.pos - hips) @ self.bones.turns["Pelvis"][:, 0])
        skirt = np.zeros_like(w)
        skirt[:, I("Pelvis")], skirt[:, I("L Thigh")], skirt[:, I("R Thigh")] = 1 - low, low * left, low * (1 - left)
        # Sleeves and hands beside the coat are parts of their own already.
        return spread(np.full(len(w), 0.1), np.where(coat[:, None], skirt, w))

    def soles(self):
        """Where the sole of each foot faces, and how far it is from the ankle. Someone who was scanned while walking has a
        heel in the air."""
        out = {}
        for s in "LR":
            ankle, knee = self.bones.at[f"{s} Foot"], self.bones.at[f"{s} Calf"]
            p = self.pos[self.part == I(f"{s} Foot")] - ankle
            hull = ConvexHull(p)
            a, b, c = p[hull.simplices.T]
            facing = hull.equations[:, :3]
            area = np.linalg.norm(np.cross(b - a, c - a), axis=1) * (facing @ unit(ankle - knee) > 0.5)
            alike = facing @ facing.T > 0.985
            down = unit((facing * area[:, None])[alike[np.argmax((alike @ area) * (area > 0))]].sum(0))
            out[s] = down, (p @ down).max()
        return out

    # --- Bending

    def bent(self, at, turns):
        """The vertices when the parts are at other places with other turns."""
        return self.healed(self.with_relief(self.moved(at, turns)))

    def moved(self, at, turns):
        """What the bones alone do to the vertices. The twist of a limb grows along it."""
        whole = {n: turns[n] @ self.bones.turns[n].T for n in NAMES}
        first, twist = dict(whole), dict.fromkeys(NAMES, 0.0)
        for s in ("L ", "R "):
            for n, up in ((s + "UpperArm", "Spine2"), (s + "Thigh", "Pelvis")):
                first[n] = poses.arc(whole[up] @ self.bones.turns[n][:, 0], turns[n][:, 0]).as_matrix().reshape(3, 3) @ whole[up]
                twist[n] = Rotation.from_matrix(whole[n] @ first[n].T).as_rotvec() @ turns[n][:, 0]
            for n, down in ((s + "Forearm", s + "Hand"), (s + "Calf", s + "Foot")):
                last = poses.arc(whole[down] @ self.bones.turns[n][:, 0], turns[n][:, 0]).as_matrix().reshape(3, 3) @ whole[down]
                twist[n] = Rotation.from_matrix(last @ first[n].T).as_rotvec() @ turns[n][:, 0]
        out = np.zeros_like(self.pos)
        for i, n in enumerate(NAMES):
            m = self.weights[:, i] > 0
            q = (self.pos[m] - self.bones.at[n]) @ first[n].T
            if abs(twist[n]) > 1e-3:
                u, _ = beside(self.pos[m], *self.bones.ends(n))
                u = smoothstep(0, 1, u) if n.endswith(("UpperArm", "Thigh")) else u
                q = Rotation.from_rotvec(turns[n][:, 0] * (twist[n] * u)[:, None]).apply(q)
            out[m] += self.weights[m, i : i + 1] * (q + at[n])
        return out

    def with_relief(self, bent, steps=12):
        """Smooths what bending broke, and puts the folds of the scan back on top: Mancewicz et al. 2014, "Delta Mush"."""
        mean, next_ = mixer(self.tris, len(bent)), np.zeros(len(bent), int)
        next_[self.tris.ravel()] = np.roll(self.tris, -1, 1).ravel()

        def smooth(p):
            for _ in range(steps):
                p = p + (mean @ p - p) * 0.6
            n = normals(p, self.tris)
            t = p[next_] - p
            t = unit(t - n * np.sum(t * n, 1, keepdims=True))
            return p, np.stack([t, np.cross(n, t), n], 2)

        before, turned = smooth(self.pos)
        relief = np.einsum("vab,va->vb", turned, self.pos - before)
        after, turned = smooth(bent)
        return after + np.einsum("vab,vb->va", turned, relief)

    def healed(self, p, rings=5, steps=40):
        """Smooths the patches and the rims around them."""
        vertices, tris = self.scanned
        share = np.zeros(len(p))
        share[vertices:] = 1
        share[np.unique(self.tris[tris:])] = 1
        share[self.skin] = 0
        mean = mixer(self.tris, len(p))
        for _ in range(rings):
            share = np.maximum(share, mean @ share)
        share = smoothstep(0.05, 0.8, share)[:, None] * 0.6
        for _ in range(steps):
            p = p + share * (mean @ p - p)
        return p


# --- Poses


def lengths(bones, now):
    """By which factor each bone is longer than in the pose `now`, for limbs as long as those of the scan."""
    ratio = lambda a, b: float(np.linalg.norm(bones.at[a] - bones.at[b]) / np.linalg.norm(now[a][0] - now[b][0]))
    wide = ratio("L UpperArm", "R UpperArm")
    out = {b: ratio(a, b) for a, b in (("Pelvis", "Spine"), ("Spine", "Spine1"), ("Spine1", "Spine2"), ("Spine2", "Neck"), ("Neck", "Head"))}
    for s in ("L ", "R "):
        out |= {s + "Clavicle": wide, s + "UpperArm": wide, s + "Thigh": ratio("Pelvis", s + "Thigh")}
        for a, b in (("UpperArm", "Forearm"), ("Forearm", "Hand"), ("Thigh", "Calf"), ("Calf", "Foot"), ("Foot", "Toe0")):
            out[s + b] = ratio(s + a, s + b)
    return out


class Pose:
    """The bones of someone in tools/honore_people.py, with limbs as long as those of the scan."""

    def __init__(self, bones, pose, standing):
        self.pose = pose
        clip = poses.Clip(CLIPS / f"{pose['base']}.gltf")
        keys = np.arange(0, len(clip.times), poses.STEP)
        key = int(np.argmin(np.abs(np.linspace(0, clip.times[-1], len(keys)) - pose["time"])))
        self.lengths = lengths(bones, poses.Body(clip, keys[key : key + 1]))
        self.take(poses.shape(clip, keys, pose, self.lengths)[0], key, standing)

    def take(self, body, key, standing):
        """Takes the moment `key` of a body."""
        self.body, self.key = body, key
        self.at = {n: body[n][key] for n in body.index}
        turns = {n: body.facing(n).as_matrix()[key] @ standing[n].T for n in TRUNK + ("Neck", "Head")}
        self.turns = limbs(self.at, turns, {s: [v[key] for v in body.palm(s)] for s in "LR"})


def posed(b, pose, standing):
    """A hand that holds something beside another part stays there, and its arm reaches for it. Someone who sits rests on the
    seat, with the feet flat on the ground, unless the pose lifts the toes."""
    bones, soles, flat = b.bones, b.soles(), {}
    out = Pose(bones, pose, standing)
    sits = pose["seat"] > 0
    for _ in range(3 if sits or b.guest.hold else 0):
        pose = copy.deepcopy(pose)
        _, _, back = poses.to_rig(pose)
        if sits:
            low = b.moved(out.at, out.turns)[np.isin(b.part, [I(n) for n in ("Pelvis", "L Thigh", "R Thigh")])]
            low = np.percentile(low[np.hypot(low[:, 0], low[:, 2]) < 0.17, 1], 2)
            pose["rise"] = pose.get("rise", 0.0) + poses.SEATS[pose["base"][0]] - 0.015 - low
            for s, key in (("L", "left_foot"), ("R", "right_foot")):
                if key in pose and pose[key]["toes"][1] != 0:
                    continue
                at, (down, far) = out.at[f"{s} Foot"], soles[s]
                ahead = (out.at[f"{s} Toe0"] - at) * [1, 0, 1]
                flat[s] = axes(ahead, np.array([0.0, 1.0, 0.0])) @ axes(bones.turns[f"{s} Foot"][:, 0] - down * (bones.turns[f"{s} Foot"][:, 0] @ down), -down).T @ bones.turns[f"{s} Foot"]
                pose[key] = {"knee": back(out.at[f"{s} Calf"])} | pose.get(key, {})
                pose[key] |= {"at": back(at) * [1, 0, 1] + [0, far, 0], "toes": back(flat[s][:, 0]) - back(np.zeros(3))}
        for s, to in b.guest.hold.items():
            turn = out.turns[to] @ bones.turns[to].T
            key = {"L": "left", "R": "right"}[s]
            hand = turn @ bones.turns[f"{s} Hand"]
            way = lambda d: back(d) - back(np.zeros(3))
            pose[key] = pose.get(key, {}) | {"at": back(out.at[to] + turn @ (bones.at[f"{s} Hand"] - bones.at[to])), "fingers": way(hand[:, 0]), "palm": way(hand[:, 1]), "curl": 0}
        out = Pose(bones, pose, standing)
        out.turns |= {f"{s} Foot": turn for s, turn in flat.items()}
    return out


def on_seat(p, height):
    """Presses what is below the seat of a chair onto it."""
    off = p[:, 1] - height
    share = 1 - smoothstep(0.17, 0.23, np.hypot(p[:, 0], p[:, 2]))
    return p + np.stack([0 * off, np.where(off < 0.05, share * ((off + np.sqrt(off * off + 0.012**2)) / 2 - off), 0), 0 * off], 1)


def slim(b, pos, pose, wide=0.038, keep=0.35):
    """The bent body with sleeves that hang close to its arms: `keep` is the share of what they are wider than `wide`."""
    move, mean = np.zeros_like(pos), mixer(b.tris, len(pos))
    for s in "LR":
        arm = np.isin(b.part, [I(f"{s} UpperArm"), I(f"{s} Forearm")]) & ~b.skin
        best, way = np.full(arm.sum(), 9.0), np.zeros((arm.sum(), 3))
        for n, to in (("UpperArm", "Forearm"), ("Forearm", "Hand")):
            a, z = pose.at[f"{s} {n}"], pose.at[f"{s} {to}"]
            t = np.clip((pos[arm] - a) @ (z - a) / ((z - a) @ (z - a)), 0, 1)
            q = pos[arm] - a - t[:, None] * (z - a)
            far = np.linalg.norm(q, axis=1)
            near = far < best
            # The shoulder keeps its shape.
            share = smoothstep(0.35, 0.75, t) if n == "UpperArm" else 1 - smoothstep(0.6, 0.9, t)
            way[near] = (-q * (np.maximum(far - wide, 0) * (1 - keep) / np.maximum(far, 1e-6) * share)[:, None])[near]
            best = np.where(near, far, best)
        move[arm] = np.where((best < 0.13)[:, None], way, 0)
    for _ in range(12):
        move = mean @ move
    return pos + move


def creased(b, pos, sleeves, trunk):
    """The bent body with folds in its jacket or shirt, whose sleeves and trunk are longer than the body by these shares."""
    arms = [f"{s} {n}" for s in "LR" for n in ("UpperArm", "Forearm")]
    loose = np.isin(b.part, [I(n) for n in ("Spine", "Spine1", "Spine2", "Neck", *arms)])
    loose = (loose & ~b.skin & ~b.hair).astype(float)
    mean = mixer(b.tris, len(pos))
    for _ in range(3):
        loose = np.minimum(loose, mean @ loose)
    slack, along = np.full(len(pos), trunk), np.tile([0.0, 1.0, 0.0], (len(pos), 1))
    for n in arms:
        mine = b.part == I(n)
        slack[mine], along[mine] = sleeves, b.bones.turns[n][:, 0]
    for _ in range(8):
        slack, along = mean @ slack, mean @ along
    folds = wrinkles.wrinkled(pos, b.tris, normals(pos, b.tris), b.pos, np.where(loose < 0.3, 0, loose), slack, along) - pos
    out = pos + folds + 0.6 * (mean @ folds - folds)
    # At the seams and in the bends of sleeves cloth lies even.
    even = np.zeros(len(pos))
    for s in "LR":
        for part in ("UpperArm", "Forearm"):
            share = np.isin(b.part, [I(f"{s} UpperArm"), I(f"{s} Forearm")] if part == "UpperArm" else [I(f"{s} Forearm")]).astype(float)
            for _ in range(5):
                share = mean @ share
            even = np.maximum(even, np.clip(4 * share * (1 - share), 0, 1))
    for _ in range(6):
        out = out + (0.6 * even * loose)[:, None] * (mean @ out - out)
    # Short sleeves stand off the arm.
    return out + normals(out, b.tris) * (0.007 * np.clip(1 - sleeve_ends(b) / 0.05, 0, 1) * loose)[:, None]


def sleeve_ends(b):
    """How far each place on a sleeve is from the bare arm that comes out of it, up to a meter."""
    out, mean = np.ones(len(b.pos)), mixer(b.tris, len(b.pos))
    bare = b.skin.astype(float)
    for _ in range(3):
        bare = mean @ bare
    for s in "LR":
        arm = np.isin(b.part, [I(f"{s} UpperArm"), I(f"{s} Forearm")])
        if (arm & (bare > 0.5)).sum() > 200:
            out[arm & ~b.skin] = cKDTree(b.pos[arm & (bare > 0.5)]).query(b.pos[arm & ~b.skin])[0]
    return out


# --- Dyes. They change the light of a picture, which is linear.


def cloth(b, parts):
    """Where the picture shows cloth of some parts."""
    of = np.where(b.part < 0, I("Spine2"), b.part)
    return b.drawn(np.isin(of, [I(n) for n in parts]) & ~b.skin & ~b.hair, WIDE, 6)[0] > 0.5


def without_gaps(m, wide):
    """Closes gaps up to twice as wide."""
    a = np.pad(ndimage.distance_transform_edt(~m) <= wide, wide + 2, mode="edge")
    return ndimage.distance_transform_edt(a)[wide + 2 : -wide - 2, wide + 2 : -wide - 2] > wide


def soft(a, m, wide):
    """The mean of what is around each place, out of `m` alone."""
    return ndimage.gaussian_filter(np.where(m, a, 0).astype(np.float32), wide) / np.maximum(ndimage.gaussian_filter(m.astype(np.float32), wide), 1e-3)


def painted(light, where, shade, color):
    share = ndimage.gaussian_filter(where.astype(np.float32), 1.0)[..., None]
    return light * (1 - share) + share * shade[..., None] * np.array(color, np.float32)


def tinted(b, light, part, color):
    """A part, for example the hair, in another tone."""
    share = np.clip(b.drawn(part, WIDE, 6)[0], 0, 1)[..., None]
    return light * (1 - share + share * np.array(color, np.float32))


def sewn(b, light, where):
    """The dark lines of seams where sleeves join the trunk, and of the stitches 2 cm above their ends."""
    mean = mixer(b.tris, len(b.pos))
    for s in "LR":
        sleeve = np.isin(b.part, [I(f"{s} UpperArm"), I(f"{s} Forearm")]).astype(float)
        for _ in range(8):
            sleeve = mean @ sleeve
        light = light * (1 - 0.6 * np.exp(-(((b.drawn(sleeve, WIDE)[0] - 0.5) / 0.05) ** 2)) * where)[..., None]
    return light * (1 - 0.5 * np.exp(-(((b.drawn(sleeve_ends(b), WIDE)[0] - 0.02) / 0.0012) ** 2)) * where)[..., None]


def flecks(wide, much):
    """Yarn that is spun out of lighter and darker fibers."""
    a = ndimage.gaussian_filter(np.random.default_rng(1).normal(size=(wide, wide)).astype(np.float32), (1.1, 2.0))
    return np.clip(1 + much * a / a.std(), 0.5, 1.6)


# How far below the neck's joint the middle of a print is, in meters.
PRINT = 0.23
UPPER = TRUNK + ("Neck", "L UpperArm", "R UpperArm", "L Forearm", "R Forearm")


def jacket(color, trousers=None):
    """A green jacket gets another color, without the letters on it, and so can the trousers."""

    def dye(b, light):
        lum = light.mean(2)
        green = cloth(b, UPPER + ("L Thigh", "R Thigh")) & (light[..., 1] > 1.25 * light[..., 0]) & (lum > 0.006)
        green = ndimage.binary_opening(green, iterations=3)
        whole = green | (without_gaps(green, 42) & cloth(b, UPPER))
        grain = ndimage.gaussian_filter(np.random.default_rng(0).normal(size=lum.shape).astype(np.float32), 1.0)
        shade = np.where(whole & ~green, soft(lum, green, 24) * (1 + 0.5 * grain), lum) / np.median(lum[green])
        light = painted(light, whole, np.clip(shade, 0.2, 2.2) ** 0.8 * flecks(WIDE, 0.12), color)
        if not trousers:
            return light
        legs = cloth(b, ("Pelvis", "L Thigh", "R Thigh", "L Calf", "R Calf")) & ~whole
        return painted(light, legs, np.clip(lum / np.median(lum[legs]), 0.4, 2.0), trousers)

    return dye


def black_top(b, light):
    """A white top with dark spots becomes black, and hair, skin and leggings darker. The leggings glitter."""
    lum, part = light.mean(2), np.where(b.part < 0, I("Spine2"), b.part)
    trunk = np.isin(part, [I(n) for n in UPPER + ("L Hand", "R Hand", "L Thigh", "R Thigh") if n != "Neck"])
    pale = (b.drawn(trunk & ~b.skin, WIDE, 6)[0] > 0.5) & (lum > 0.12) & (light.max(2) < 1.6 * light.min(2))
    top = cloth(b, UPPER) | ndimage.binary_dilation(pale, iterations=2)
    folds = soft(ndimage.grey_closing(np.where(top, lum, np.median(lum[top])), 41), top, 6)
    grain = np.where(lum > 0.7 * folds, np.clip(lum / np.maximum(ndimage.gaussian_filter(lum, 3), 1e-3), 0.8, 1.25), 1)
    legs = cloth(b, ("Pelvis", "L Thigh", "R Thigh", "L Calf", "R Calf"))[..., None]
    glitter = (np.random.default_rng(3).random(lum.shape, np.float32) > 0.992)[..., None]
    light = np.where(legs, light * 0.22 + glitter * 0.3, light)
    light = painted(light, top, np.clip(folds / np.median(folds[top]), 0.25, 1.5) ** 1.6 * grain, (0.011, 0.012, 0.0155))
    return tinted(b, light, b.hair, (0.42, 0.38, 0.40))


def hood(b):
    """The part of a hoodie behind the neck, as a share that is a half at its edge. The cheapest cut between it and the back
    goes along the crease."""
    count, p = len(b.tris), b.pos[b.tris]
    e = np.sort(np.concatenate([b.tris[:, [0, 1]], b.tris[:, [1, 2]], b.tris[:, [2, 0]]]), 1)
    order = np.lexsort(e.T)
    e, face = e[order], np.tile(np.arange(count), 3)[order]
    both = np.nonzero((e[1:] == e[:-1]).all(1))[0]
    x, y, long = face[both], face[both + 1], np.linalg.norm(b.pos[e[both, 0]] - b.pos[e[both, 1]], axis=1)
    out, middle = unit(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])), p.mean(1)
    way = unit(middle[y] - middle[x])
    crease = np.clip(np.sum(way * (out[x] - out[y]), 1), 0, None)
    cost = long * (0.005 + np.exp(-crease / 0.08))
    at, part = (middle - b.bones.at["Neck"]) @ b.bones.turns["Spine2"], b.part[b.tris[:, 0]]
    back = (part == I("Spine2")) & ~b.skin[b.tris].any(1)
    inside = back & (at[:, 2] < -0.06) & (np.abs(at[:, 0]) < 0.05) & (np.abs(at[:, 1] + 0.035) < 0.065)
    around = np.isin(part, [I(n) for n in ("Spine2", "Neck", "L UpperArm", "R UpperArm")]) & ~b.skin[b.tris].any(1)
    outside = ~inside & (~around | (at[:, 1] < -0.26) | ((at[:, 2] > 0.05) & (at[:, 1] < -0.10)) | (np.abs(at[:, 0]) > 0.21))
    inside, outside = np.nonzero(inside)[0], np.nonzero(outside)[0]
    pull, much = np.maximum(cost / cost.mean() * 200, 1), 10**8
    a = np.concatenate([x, y, np.full(len(inside), count), outside])
    c = np.concatenate([y, x, inside, np.full(len(outside), count + 1)])
    flow = sparse.csr_matrix((np.concatenate([pull, pull, np.full(len(inside) + len(outside), much)]).astype(np.int32), (a, c)), (count + 2, count + 2))
    left = flow - maximum_flow(flow, count, count + 1).flow
    left.data[left.data < 0] = 0
    left.eliminate_zeros()
    reached = np.zeros(count + 2, bool)
    reached[breadth_first_order(left, count, return_predecessors=False)] = True
    share = np.bincount(b.tris.ravel(), np.repeat(reached[:count], 3), len(b.pos)) / np.maximum(np.bincount(b.tris.ravel(), minlength=len(b.pos)), 1)
    mean = mixer(b.tris, len(b.pos))
    for _ in range(8):
        share = mean @ share
    return share


HOOD = (0.23, 0.23, 0.236)


def gray_hoodie(b, light):
    """A black hoodie becomes dark gray, with a hood of light gray. The trousers get the light of their own cloth."""
    lum, all_ = light.mean(2), cloth(b, UPPER + ("L Thigh", "R Thigh", "L Calf", "R Calf"))
    shade = np.clip(lum / np.median(lum[all_]), 0.4, 2.0)
    light = painted(light, all_, shade * flecks(WIDE, 0.35), (0.0125, 0.0125, 0.0138))
    light = sewn(b, light, all_)
    share = b.drawn(hood(b), WIDE, 6)[0]
    seam = 1 - 0.4 * np.exp(-(((share - 0.56) / 0.03) ** 2))
    return painted(light, share > 0.5, shade**0.5 * flecks(WIDE, 0.2) * seam, HOOD)


def slate_shirt(b, light):
    """A blue shirt fades to a dark gray, and light jeans become dark."""
    lum = light.mean(2)[..., None]
    light = np.where(cloth(b, UPPER)[..., None], (light * 0.35 + lum * np.array((0.62, 0.65, 0.70), np.float32)) * 0.62, light)
    jeans = cloth(b, ("Pelvis", "L Thigh", "R Thigh"))[..., None] & (lum > 0.12) & (light[..., 2:] > light[..., :1])
    return np.where(jeans, light * np.array((0.30, 0.36, 0.45), np.float32), light)


SHIRT = (0.053, 0.056, 0.062)


def printed_shirt(b, light):
    """A blue shirt with white dots becomes a plain one of faded black, with a worn print on the chest: a pale sun behind
    mountains, over red water. Light jeans become dark, gray hair brown and skin ruddy."""
    lum, high = light.mean(2), b.drawn(b.pos[:, 1], WIDE)[0]
    worn = cloth(b, UPPER + ("L Thigh", "R Thigh"))
    # Around its hem the shirt is darker than the jeans.
    shirt = worn & ((high > 0.97) | (high > 0.87) & (soft(lum, worn, 5) < 0.14))
    jeans = worn & ~shirt & (light[..., 2] > light[..., 0])
    light = np.where(jeans[..., None], light * np.array((0.30, 0.36, 0.45), np.float32), light)
    around = ndimage.median_filter(lum, 15)
    folds = np.where(lum > 1.25 * around, around, lum)
    folds = np.where(b.drawn(b.covered, WIDE, 6)[0] > 0.3, 1, np.clip(folds / np.median(folds[shirt]), 0.4, 1.7) ** 0.8)
    light = sewn(b, painted(light, shirt, folds, SHIRT), shirt)
    hair = b.drawn(b.hair, WIDE, 6)[0] > 0.5
    light = painted(light, hair, np.clip(lum / np.median(lum[hair]), 0.3, 2.5), (0.050, 0.026, 0.016))
    light = tinted(b, light, b.skin, (1.0, 0.92, 0.86))

    at = (b.pos - b.bones.at["Neck"]) @ b.bones.turns["Spine2"]
    chest = shirt & (b.drawn((at[:, 2] > 0) & np.isin(b.part, [I("Spine1"), I("Spine2")]), WIDE)[0] > 0.5)
    x, y = b.drawn(at[:, 0], WIDE)[0], b.drawn(at[:, 1], WIDE)[0] + PRINT
    ink = lambda inside: np.clip(inside / 0.0008 + 0.5, 0, 1) * chest
    peaks = np.maximum(0.045 - 1.1 * np.abs(x - 0.022), 0.018 - 0.9 * np.abs(x + 0.038)) + 0.004 * np.sin(x * 420)
    sun = ink(np.minimum(0.088 - np.hypot(x, y - 0.012), y - np.maximum(peaks, -0.022)))
    water = ink(np.minimum(0.098 - np.abs(x) - 0.4 * np.abs(y + 0.052), 0.014 + 0.004 * np.sin(x * 130) - np.abs(y + 0.052)))
    left = 0.9 - 0.25 * (ndimage.gaussian_filter(np.random.default_rng(2).normal(size=x.shape).astype(np.float32), 2.0) > 0.22)
    for share, color in ((sun, (0.56, 0.54, 0.52)), (water, (0.40, 0.045, 0.05))):
        light = light + (share * left)[..., None] * (folds[..., None] ** 0.5 * np.array(color, np.float32) - light)
    return light


def recolored(light, where, color):
    """Cloth in another color, with the light and dark that it has."""
    lum = light.mean(2)
    return painted(light, ndimage.binary_opening(where, iterations=2), np.clip(lum / np.median(lum[where]), 0.3, 2.0), color)


def black_shirt(b, light):
    """An orange shirt becomes black. Hair from below the top of the head goes there."""
    light = recolored(light, cloth(b, UPPER + ("L Thigh", "R Thigh")) & (light[..., 0] > 1.2 * light[..., 2]), (0.03, 0.03, 0.038))
    below = b.pos[:, 1].max() - b.pos[:, 1]
    top, near = (b.drawn(m & b.hair, WIDE, 6)[0] > 0.5 for m in (below < 0.035, (below > 0.045) & (below < 0.09)))
    lum = light.mean(2)
    return painted(light, top, np.clip(lum / np.median(lum[top]), 0.5, 1.7), np.median(light[near], 0))


def gray_top(b, light):
    """A purple top becomes gray, and a headband with flowers plain and dark."""
    red, green, blue = np.moveaxis(light, 2, 0)
    light = recolored(light, (blue > 1.6 * green) & (red > 1.15 * green) & (blue > 0.1), (0.09, 0.10, 0.13))
    band = (b.in_head()[:, 1] > 0.12) & ~b.skin & ~b.hair
    # Small pieces are hair.
    piece = pieces(edges(b.tris[band[b.tris].all(1)]), len(band))
    band &= np.bincount(piece)[piece] > 40
    band = b.drawn(band, WIDE, 6)[0] > 0.1
    return painted(light, band, np.clip(soft(light.mean(2), band, 4) / 0.2, 0.5, 1.5), (0.02, 0.022, 0.035))


def navy(b, light):
    """A blue sweater becomes a darker one."""
    return recolored(light, (light[..., 2] > 1.25 * light[..., 0]) & (light[..., 2] > 0.03), (0.035, 0.055, 0.13))


def denim_shirt(b, light):
    """A shirt with stripes becomes a plain one of blue denim, and white trousers dark ones."""
    top, lum = ndimage.binary_opening(cloth(b, UPPER), iterations=2), light.mean(2)
    light = np.where(cloth(b, ("Pelvis", "L Thigh", "R Thigh", "L Calf", "R Calf"))[..., None], light * 0.06, light)
    return painted(light, top, np.clip(lum / np.median(lum[top]), 0.1, 2.0) ** 0.25, (0.10, 0.135, 0.20))


# --- Who sits where

# The bright green handles that people hold for the scanner.
HANDLE = lambda b: b.color[:, 1] > 1.1 * b.color[:, 0]


def dark_bits(b):
    """What the scanner saw of a dark phone, between the fingers."""
    wrists = np.minimum(*(np.linalg.norm(b.pos - b.bones.at[f"{s} Hand"], axis=1) for s in "LR"))
    return (wrists > 0.06) & (b.color.max(1) < 0.08) & (b.color[:, 0] < 1.5 * b.color[:, 2])


GUESTS = {
    "hood": Guest("HSR0161-Body-012", gray_hoodie, drops=dark_bits, folds=dict(sleeves=0.10, trunk=0.035), hooded=True, hat=((0.1134, 0.1309, -0.0187),)),
    "shirt": Guest("HSR0040-Body-086", printed_shirt, armpit=0.62, drops=HANDLE, glasses=True, folds=dict(sleeves=0.10, trunk=0.06), collar=-0.005, dotted=True, combed=60),
    "cap": Guest("HSR0042-Body-008", jacket((0.028, 0.026, 0.030), trousers=(0.017, 0.026, 0.046)), hold={"R": "Head"}),
    "black": Guest("HSR0028-Body-028", black_top, size=1.04, phone=("R", (-0.1134, 1.1391, 0.2346), (-0.381, 0.492, 0.783), (0.179, 0.87, -0.459)), wears=(1, 0), dotted=True),
    "green": Guest("HSR0015-Body-032", drops=HANDLE),
    "blond": Guest("HSR0112-Body-065", hold={"R": "Head"}, drops=HANDLE),
    "gray": Guest("HSR0023-Body-042", armpit=0.62, drops=HANDLE),
    "tank": Guest("HSR0027-Body-053", black_shirt, armpit=0.62, drops=HANDLE, stub=0.03, glasses=True),
    "specs": Guest("HSR0102-Body-042", gray_top, armpit=0.62, drops=HANDLE),
    "dark": Guest("HSR0042-Body-011", drops=HANDLE),
    "hat": Guest("HSR0015-Body-015", drops=HANDLE),
    "long": Guest("HSR0028-Body-058", drops=HANDLE),
    "lady": Guest("HSR0112-Body-045", drops=HANDLE),
    "puffer": Guest("HSR0023-Body-017", navy, drops=HANDLE, wears=(0, 2)),
    "bun": Guest("HSR0081-Body-020", drops=HANDLE),
    "back": Guest("HSR0023-Body-046", denim_shirt, drops=HANDLE, wears=(2, 2)),
    "tail": Guest("HSR0102-Body-042", armpit=0.62, drops=HANDLE),
    "guest": Guest("HSR0042-Body-011", slate_shirt, drops=HANDLE),
}


def shades():
    """Dark glasses that bend around the face, as points from ear to ear and from the bottom up. The place
    between the eyes is at 0."""
    line = np.array([(-0.079, -0.090), (-0.077, -0.040), (-0.072, 0.004), (-0.058, 0.026), (-0.030, 0.036), (0.0, 0.037)])
    line = np.concatenate([line, line[-2::-1] * (-1, 1)])
    at = np.linspace(0, 1, len(line))
    s = np.linspace(0, 1, 81)
    x, z = (PchipInterpolator(at, line[:, k])(s) for k in (0, 1))
    front = np.clip((0.068 - np.abs(x)) / 0.012, 0, 1)
    bridge = np.exp(-((x / 0.009) ** 2))
    low, high = -0.004 - 0.022 * front * (1 - 0.75 * bridge), 0.006 + 0.012 * front
    v = np.linspace(0, 1, 7)[:, None]
    y = low + (high - low) * v
    return np.stack([np.broadcast_to(x, y.shape), y, z + 0.004 * np.sin(np.pi * v)], 2)


FELT = (0.034, 0.035, 0.034)


def hat(b):
    """Patches for the holes in the brim of a hat, and a ribbon around its crown, from the joint of the head."""
    turn = b.bones.turns["Head"]
    q, n = (b.pos - b.bones.at["Head"]) @ turn, np.nan_to_num(normals(b.pos, b.tris)) @ turn
    felt = (b.part == I("Head")) & ~b.skin
    s, t = np.meshgrid(np.linspace(0, 1, 15), np.linspace(0, 2 * np.pi, 49), indexing="ij")
    i = np.arange(s.size).reshape(s.shape)
    c = [i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()]
    disc = np.concatenate([np.stack([c[0], c[2], c[1]], 1), np.stack([c[0], c[3], c[2]], 1)])
    for place in b.guest.hat:
        d = q - place
        # The brim is seen from outside and below.
        near = felt & (np.linalg.norm(d, axis=1) < 0.045) & (n @ unit(unit(np.array(place) * [1, 0, 1]) - [0, 1, 0]) > 0.6)
        out = unit(n[near].mean(0))
        along = unit(np.cross([0, 1, 0], out))
        across = np.cross(out, along)
        u, v, h = d[near] @ along, d[near] @ across, d[near] @ out
        terms = lambda u, v: np.stack([np.ones_like(u), u, v, u * u, u * v, v * v], -1)
        w = np.ones(len(h))
        for _ in range(12):
            fit = np.linalg.lstsq(terms(u, v) * w[:, None], h * w, rcond=None)[0]
            w = 1 / np.sqrt(np.maximum(np.abs(h - terms(u, v) @ fit), 5e-4))
        u, v = 0.018 * s * np.cos(t), 0.012 * s * np.sin(t)
        p = np.array(place) + u[..., None] * along + v[..., None] * across + (terms(u, v) @ fit + 0.0008 - 0.002 * s**4)[..., None] * out
        yield "felt", p.reshape(-1, 3), normals(p.reshape(-1, 3), disc), np.stack([s, t], 2).reshape(-1, 2), disc

    around = lambda p: np.arctan2(p[:, 0], p[:, 2])
    crown = felt & (np.abs(n[:, 1]) < 0.5) & (q[:, 1] > 0.15) & (q[:, 1] < 0.21) & (np.sum(n * q * [1, 0, 1], 1) > 0)
    middle = np.array([np.median(q[crown, 0]), 0, np.median(q[crown, 2])])
    wall, brim = q[crown] - middle, q[felt & (q[:, 1] > 0.09)] - middle
    lean = np.polyfit(wall[:, 1], np.hypot(wall[:, 0], wall[:, 2]), 1)[0]
    a, rim = np.linspace(-np.pi, np.pi, 41)[:-1], []
    for x in a:
        side = lambda p: np.cos(around(p) - x) > 0.96
        r, y = np.hypot(wall[:, 0], wall[:, 2]) - lean * (wall[:, 1] - 0.17), brim[side(brim)]
        far = np.hypot(y[:, 0], y[:, 2])
        top = np.median(y[far > np.quantile(far, 0.8), 1]) + 0.020
        r = np.median(r[side(wall)]) + lean * (top - 0.17)
        rim.append(middle + [r * np.sin(x), top, r * np.cos(x)])
    yield "ribbon", *hoods.band(np.array(rim), np.array([0.0, 1.0, 0.0]), wide=0.030, thick=0.005, rib=0.002)


def things(b):
    """What someone wears or holds that the scan lacks, in the space of the scan: its material, the bone that moves it, and its
    mesh."""
    plain = lambda name, color, rough: {"name": name, "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [*color, 1.0], "metallicFactor": 0.0, "roughnessFactor": rough}}
    if b.guest.glasses:
        sheet = Bag()
        sheet.sheet("shades", shades())
        at, nor, uv, tris = sheet.merged()["shades"]
        yield plain("shades", (0.006, 0.008, 0.016), 0.06), "Head", (at @ b.bones.turns["Head"].T + b.bones.eyes, nor @ b.bones.turns["Head"].T, uv, tris)
    if b.guest.hat:
        turn = b.bones.turns["Head"]
        for part, at, nor, uv, tris in hat(b):
            yield plain(part, FELT if part == "felt" else (0.008, 0.008, 0.009), 0.8), "Head", (at @ turn.T + b.bones.at["Head"], nor @ turn.T, uv, tris)
    if b.guest.phone:
        from honore_night import PHONE

        side, middle, along, out = b.guest.phone
        along, out = unit(np.array(along)), np.array(out)
        out = unit(out - along * (out @ along))
        flat = Frame(np.array(middle) * b.guest.size, along, out, np.cross(out, along))
        bag = Bag()
        bag.box("phone", flat, (-0.0715, 0.0715), (-0.0385, 0.0385), (0.0, 0.0085), edge=0.002)
        bag.box("screen", flat, (-0.067, 0.067), (-0.0345, 0.0345), (0.0084, 0.0088), skip="aAhHo")
        yield plain("phone", (0.012, 0.012, 0.013), 0.35), f"{side} Hand", bag.merged()["phone"]
        yield plain("screen", (0.006, 0.006, 0.008), 0.05) | {"emissiveFactor": PHONE["Wallpaper"]["glow"], "extras": {"shines": "night"}}, f"{side} Hand", bag.merged()["screen"]


def hanging(b, pos, pose):
    """The hood that hangs from the collar of a hoodie, over its back as it is bent."""
    turn, share = pose.turns["Spine2"], hood(b)
    of = np.where(b.part < 0, I("Spine2"), b.part)
    jacket = np.isin(of, [I(n) for n in ("Spine1", "Spine2", "Neck", "L UpperArm", "R UpperArm")]) & ~b.skin & ~b.hair & (share < 0.5)
    at, nor, uv, tris = hoods.hung((pos - pose.at["Neck"]) @ turn, b.tris[jacket[b.tris].all(1)], b.tris[(share[b.tris] > 0.5).all(1)])
    return at @ turn.T + pose.at["Neck"], nor @ turn.T, uv, tris


def neckband(b, pos, pose):
    """The band of a shirt, where cloth and the skin of the neck meet."""
    near, mean = b.skin.astype(float), mixer(b.tris, len(pos))
    for _ in range(2):
        near = mean @ near
    of = np.where(b.part < 0, I("Spine2"), b.part)
    rim = (near > 0.3) & (near < 0.7) & np.isin(of, [I("Neck"), I("Spine2"), I("Head")]) & (np.linalg.norm(b.pos - b.bones.at["Neck"], axis=1) < 0.15)
    return hoods.band(pos[rim], pose.turns["Neck"][:, 1])


def sewn_on(b, pos, pose):
    """Parts of the clothes that the scan lacks: the name, the picture and the mesh of each."""
    drawn = lambda light: Image.fromarray((np.clip(light, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))
    if b.guest.hooded:
        yield "hood", drawn(hoods.melange()[..., None] * np.array(HOOD, np.float32)), hanging(b, pos, pose)
    if b.guest.collar is not None:
        yield "band", drawn(np.broadcast_to(np.array(SHIRT, np.float32), (4, 4, 3))), neckband(b, pos, pose)


def write(b, pos, pose, folder, name, given, levels=LEVELS, wide=WIDE):
    """Writes the figure and its bones, as they are in the pose. `wide` is the width of its picture."""
    bones = [{k: v for k, v in given["nodes"][j].items() if k != "mesh"} for j in given["skins"][0]["joints"]]
    above = {c: i for i, n in enumerate(bones) for c in n.get("children", [])}
    names, places = [n["name"] for n in bones], np.tile(np.eye(4), (len(bones), 1, 1))
    for i, n in enumerate(bones):
        if n["name"] in pose.lengths:
            n["translation"] = [v * pose.lengths[n["name"]] for v in n["translation"]]
        if n["name"] in pose.body.index:
            places[i, :3, :3], places[i, :3, 3] = pose.body.facing(n["name"]).as_matrix()[pose.key], pose.at[n["name"]]
        else:
            places[i, :3, :3], places[i, :3, 3] = Rotation.from_quat(n.get("rotation", [0, 0, 0, 1])).as_matrix(), n.get("translation", [0, 0, 0])
            places[i] = places[above[i]] @ places[i]

    to = folder / name
    to.mkdir(parents=True, exist_ok=True)
    picture = scans.with_darks(scans.unlit(b.picture, scans.map_of(b.guest.scan, "light")))
    if b.guest.dye:
        light = b.guest.dye(b, (np.asarray(picture).astype(np.float32) / 255) ** 2.2)
        picture = Image.fromarray((np.clip(light, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))
    gloss, mask, relief = (scans.map_of(b.guest.scan, kind) for kind in ("gloss", "mask", "relief"))
    if b.covered.any():
        gloss, mask = (Image.fromarray(np.where(b.drawn(b.covered, m.width, 6)[0][..., None] > 0.5, np.array(cloth_, np.uint8), np.asarray(m))) for m, cloth_ in ((gloss, (8, 0, 8)), (mask, (0, 0, 0))))
    above, below = (cloth(b, parts) for parts in (UPPER, ("L Thigh", "R Thigh", "L Calf", "R Calf")))
    kinds = np.where(below, b.guest.wears[1], above * b.guest.wears[0])[:: WIDE // gloss.width, :: WIDE // gloss.width] * 85
    gloss = Image.fromarray(np.dstack([np.asarray(gloss)[..., :2], kinds.astype(np.uint8)]))
    if b.guest.combed:
        locks = b.drawn(b.hair, WIDE, 6)[0][..., None]
        relief = Image.fromarray((np.asarray(relief) * (1 - 0.8 * locks) + 127.5 * 0.8 * locks + 0.5).astype(np.uint8))
    if b.guest.dotted:
        top, lean = cloth(b, UPPER + ("L Thigh", "R Thigh")), np.asarray(relief)
        relief = Image.fromarray(np.dstack([np.where(top, soft(lean[..., k], top, 14), lean[..., k]) for k in range(3)]).astype(np.uint8))
    picture, gloss, mask, *relief = b.laid_out([m for m in (scans.tanned(picture, mask), gloss, mask, relief) if m])
    sized = lambda m, size: m if m.size[0] == size else m.resize((size, size), Image.BOX)
    to_dds(sized(picture, wide), to / "color.dds", "bc7", True)
    to_dds(sized(gloss, wide // 2), to / "gloss.dds", "bc7", False)
    mask.resize((WIDE // 4, WIDE // 4), Image.BOX).save(to / "mask.png")
    files = ["color.dds", "gloss.dds"]
    look = {"name": f"{name}_body", "doubleSided": True, "extras": {"layer": "body", "gloss": {"index": 1}}, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.8}}
    if relief:
        # The relief is that of someone who stands and faces -z.
        bumps = scans.normal_map(relief[0].resize((wide // 2, wide // 2), Image.BOX), b.pos * [-1, 1, -1], b.tris, b.uv, b.corners)
        to_dds(bumps, to / "normal.dds", "bc5", False)
        files.append("normal.dds")
        look["normalTexture"] = {"index": 2}

    g = Gltf("tools/seated.py")
    g.g |= {
        "extensionsUsed": ["MSFT_texture_dds", "MSFT_lod"],
        "images": [{"uri": f} for f in files],
        "textures": [{"extensions": {"MSFT_texture_dds": {"source": i}}} for i in range(len(files))],
        "materials": [look],
    }
    pairs, tris = np.unique(np.stack([b.tris.ravel(), b.corners.ravel()], 1), axis=0, return_inverse=True)
    tris, uv, nor = tris.reshape(-1, 3), b.uv[pairs[:, 1]], normals(pos, b.tris)[pairs[:, 0]]
    top = np.argsort(-b.weights, 1)[:, :4]
    share = np.take_along_axis(b.weights, top, 1)
    share /= share.sum(1, keepdims=True)
    bone, at = np.array([names.index(n) for n in NAMES]), pos[pairs[:, 0]]
    joints, weights = bone[top][pairs[:, 0]].astype(np.uint16), share[pairs[:, 0]]

    def level(share, most_off):
        used, index = np.unique(props.simplified(props.Part(None, at, nor, uv, tris), share, most_off).tris, return_inverse=True)
        p, n, t, index = at[used], nor[used], uv[used], index.reshape(-1, 3)
        return {
            "attributes": {
                "POSITION": g.floats(p, "VEC3", {"min": p.min(0).tolist(), "max": p.max(0).tolist()}),
                "NORMAL": g.floats(n, "VEC3"),
                "TANGENT": g.floats(tangents(p, n, t, index), "VEC4"),
                "TEXCOORD_0": g.floats(t, "VEC2"),
                "JOINTS_0": g.add(joints[used], "VEC4", 5123),
                "WEIGHTS_0": g.floats(weights[used], "VEC4"),
            },
            "indices": g.add(index.astype(np.uint32).ravel(), "SCALAR", 5125),
            "material": 0,
        }

    meshes = [[level(*l)] for l in levels]
    added = []
    for material, bone, (at, nor, uv, tris) in things(b):
        turn = pose.turns[bone] @ b.bones.turns[bone].T
        added.append((material, bone, (at - b.bones.at[bone]) @ turn.T + pose.at[bone], nor @ turn.T, uv, tris))
    for part, picture, mesh in sewn_on(b, pos, pose):
        look = {"name": part, "doubleSided": True, "extras": {"layer": "body", "gloss": {"index": len(files) + 1}}, "pbrMetallicRoughness": {"baseColorTexture": {"index": len(files)}, "metallicFactor": 0.0, "roughnessFactor": 0.8}}
        for file, img, srgb in ((f"{part}.dds", picture, True), (f"{part}_gloss.dds", Image.new("RGB", (4, 4), (8, 0, 85)), False)):
            to_dds(img, to / file, "bc7", srgb)
            g.g["images"].append({"uri": file})
            g.g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(files)}}})
            files.append(file)
        added.append((look, "Spine2", *mesh))
    for material, bone, at, nor, uv, tris in added:
        g.g["materials"].append(material)
        joints = np.zeros((len(at), 4), np.uint16)
        joints[:, 0] = names.index(bone)
        thing = {
            "attributes": {
                "POSITION": g.floats(at, "VEC3", {"min": at.min(0).tolist(), "max": at.max(0).tolist()}),
                "NORMAL": g.floats(nor, "VEC3"),
                "TANGENT": g.floats(tangents(at, nor, uv, tris), "VEC4"),
                "TEXCOORD_0": g.floats(uv, "VEC2"),
                "JOINTS_0": g.add(joints, "VEC4", 5123),
                "WEIGHTS_0": g.floats(np.tile([1.0, 0, 0, 0], (len(at), 1)), "VEC4"),
            },
            "indices": g.add(tris.astype(np.uint32).ravel(), "SCALAR", 5125),
            "material": len(g.g["materials"]) - 1,
        }  # fmt: skip
        for m in meshes:
            m.append(thing)
    g.g["meshes"] = [{"primitives": m} for m in meshes]
    g.g["skins"] = [{"joints": list(range(len(bones))), "inverseBindMatrices": g.floats(np.linalg.inv(places).transpose(0, 2, 1).reshape(-1, 16), "MAT4")}]
    figures = [{"name": f"{name}_{i}" if i else name, "mesh": i, "skin": 0} for i in range(len(meshes))]
    figures[0]["extensions"] = {"MSFT_lod": {"ids": [len(bones) + i for i in range(1, len(meshes))]}}
    g.g["nodes"], g.g["scene"] = bones + figures, 0
    g.g["scenes"] = [{"nodes": [0, len(bones)]}]
    g.save(to / f"{name}.gltf")
    return [g.g["accessors"][m[0]["indices"]]["count"] // 3 for m in meshes]


def rig(figure):
    """The file of a figure that has the bones for one of that name, and how each bone is turned when they stand upright."""
    name = "Female_Adult_02" if "Female" in figure else "Male_Adult_02"
    given, _, read = load_gltf(ROOT / f"assets/people/{name}/{name}.gltf")
    rest = np.linalg.inv(read(given["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float))
    return given, {given["nodes"][j]["name"]: rest[i, :3, :3] for i, j in enumerate(given["skins"][0]["joints"])}


def seat(p, folder):
    """Makes the figure and the clip of one of the people of tools/honore_people.py."""
    guest = GUESTS[p["name"]]
    b = Body(guest)
    b.find_parts()
    b.cut()
    b.weigh()
    given, standing = rig(p["figure"])
    pose = posed(b, p["pose"], standing)
    pos = b.bent(pose.at, pose.turns)
    if guest.combed:
        share, mean = b.hair.astype(float), mixer(b.tris, len(pos))
        for _ in range(2):
            share = np.minimum(share, mean @ share)
        # The second step takes back what the first one shrinks: Taubin 1995.
        for much in (0.6, -0.62) * guest.combed:
            pos = pos + (much * share)[:, None] * (mean @ pos - pos)
    if guest.folds:
        pos = creased(b, slim(b, pos, pose) if guest.hooded else pos, **guest.folds)
    if p["seat"] > 0:
        pos = on_seat(pos, poses.SEATS[p["pose"]["base"][0]])
    counts = write(b, pos, pose, folder, p["figure"], given)
    poses.make(pose.pose, CLIPS, folder / "clips" / f"{p['clip']}.gltf", pose.lengths)
    return f"seated {p['name']}: {counts} triangles of {guest.scan}"


def make(people, folder):
    with futures.ProcessPoolExecutor(4) as pool:
        for line in pool.map(seat, people, [folder] * len(people)):
            print(line, flush=True)
    hair.main(folders=("honore/people",))


if __name__ == "__main__":
    from honore_people import PLACED

    make([p for p in PLACED if p["name"] in (sys.argv[1:] or GUESTS)], ROOT / "assets/honore/people")
