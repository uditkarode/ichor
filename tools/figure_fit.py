"""Fits a model to the skeleton that the clips of assets/people are made for: joints go where those of the model are, bones
get the turns that the clips expect, and skin moves with the standard bones.

Clips hold the place of each bone beside its parent, for a man or a woman of one size. What `Standard.shifts` returns lets
the engine play them with the lengths of the new figure.
"""
import json
import re

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

import figure_bones
from figure_read import Refused

FIGURES = {"man": "Male_Adult_02", "woman": "Female_Adult_01"}
TRUNK = ("Spine", "Spine1", "Spine2")
SIDES = (("L", 1.0), ("R", -1.0))
# Heights in meters that a person or someone like one may have, and those that a unit is chosen by.
SMALLEST, LARGEST, LIKELY = 0.4, 3.5, (1.3, 2.15)
UNITS = ((1.0, ""), (0.01, "centimeters"), (0.001, "millimeters"), (0.0254, "inches"), (100.0, "hundreds of meters"), (10.0, "tens of meters"), (0.1, "tenths of meters"))


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def arc(a, b):
    """The shortest turn from one way to another, as a matrix."""
    a, b = unit(a), unit(b)
    axis = np.cross(a, b)
    s = np.linalg.norm(axis)
    if s < 1e-9:
        return np.eye(3) if a @ b > 0 else Rotation.from_rotvec(np.pi * unit(np.cross(a, [0.3, 0.5, 0.8]))).as_matrix()
    return Rotation.from_rotvec(axis / s * np.arctan2(s, a @ b)).as_matrix()


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Standard:
    """The standard skeleton: names, parents, and the place and turn of each bone at rest in the space of the figure."""

    def __init__(self, folder, like):
        self.folder, self.like = folder, like
        name = FIGURES[like]
        path = folder / name / f"{name}.gltf"
        if not path.exists():
            raise Refused(f"{path} is missing, from which the standard skeleton comes. Make it with: uv run tools/people.py")
        nodes = [n for n in json.loads(path.read_text())["nodes"] if "mesh" not in n]
        self.names, self.nodes = [n["name"] for n in nodes], nodes
        self.index = {n: i for i, n in enumerate(self.names)}
        self.parents = [-1] * len(nodes)
        for i, n in enumerate(nodes):
            for c in n.get("children", []):
                self.parents[c] = i
        self.local = np.array([Rotation.from_quat(n["rotation"]).as_matrix() for n in nodes])
        self.beside = np.array([n["translation"] for n in nodes], float)
        self.at, self.turns = self.placed(self.local, self.beside)

    def placed(self, turns, beside):
        """Where bones are in the space of the figure. A parent comes before its children."""
        at, out = np.zeros((len(turns), 3)), np.zeros((len(turns), 3, 3))
        for i, p in enumerate(self.parents):
            at[i] = beside[i] if p < 0 else at[p] + out[p] @ beside[i]
            out[i] = turns[i] if p < 0 else out[p] @ turns[i]
        return at, out

    def above(self, name):
        """The bones from the one that this one hangs on up to the first."""
        out, i = [], self.parents[self.index[name]]
        while i >= 0:
            out.append(self.names[i])
            i = self.parents[i]
        return out

    def __getitem__(self, name):
        return self.at[self.index[name]]


# --- One shape in one pose


class Body:
    """All parts of a model in one space: `pos`, `nor`, `uv` and `color` of each vertex, `part` and `look` of each triangle,
    and `on` and `much`, the nodes that move a vertex and how much. `at` has where each node was when the skin was bound."""


def bound(model, resting=False):
    """Where each node was when the skins were bound, or with `resting` where the file has them."""
    places, moves = {}, {}
    if resting:
        places = dict(enumerate(model.world))
    skins = sorted((p for p in model.parts if p.inverse), key=lambda p: -len(p.pos))
    for p in skins:
        own = {j: np.linalg.inv(m) for j, m in p.inverse.items() if abs(np.linalg.det(m)) > 1e-18}
        if not own:
            continue
        shared = next((j for j in own if j in places), None)
        if not places:
            to = np.eye(4)
        elif shared is not None:
            to = places[shared] @ p.inverse[shared]
        else:
            j = next(iter(own))
            to = beside(model, places, j) @ p.inverse[j]
        moves[id(p)] = to
        for j, m in own.items():
            places.setdefault(j, to @ m)
    if not places:
        places = dict(enumerate(model.world))
    return places, moves


def beside(model, places, node):
    """Where a node is that no skin tells about, from its nearest neighbor in the file."""
    near, to = node, np.eye(4)
    while near is not None and near not in places:
        to, near = model.local[near] @ to, model.parents[near]
    if near is not None:
        return places[near] @ to
    known = next(iter(places))
    return places[known] @ np.linalg.inv(model.world[known]) @ model.world[node]


def joined(model, resting=False):
    places, _ = bound(model, resting)
    out = Body()
    every = {i: beside(model, places, i) for i in range(len(model.names))}
    out.at = np.array([every[i][:3, 3] for i in range(len(model.names))]).reshape(-1, 3)
    joints = {j for p in model.parts if p.inverse for j in p.inverse}
    pos, nor, uv, color, part, look, tris, on, much, morphs, first = [], [], [], [], [], [], [], [], [], [], 0
    out.loose = []
    for k, p in enumerate(model.parts):
        n = len(p.pos)
        normal = p.nor if p.nor is not None else normals(p.pos, p.tris)
        if p.joints is not None and p.weights.sum() > 0:
            w = p.weights / np.maximum(p.weights.sum(1, keepdims=True), 1e-9)
            js = np.unique(p.joints[w > 0])
            m = {j: every[int(j)] @ p.inverse.get(int(j), np.linalg.inv(model.world[int(j)])) for j in js}
            table = np.zeros((max(js.max(), p.joints.max()) + 1, 4, 4))
            for j, x in m.items():
                table[j] = x
            turned = np.einsum("nk,nkab->nab", w, table[p.joints])
            joint, weight = p.joints[:, :8], w[:, :8]
        else:
            # What hangs on a bone without a skin of its own, like a hat, moves with that bone.
            holder = p.node
            while holder is not None and joints and holder not in joints:
                holder = model.parents[holder]
            to = every[p.node] if model.kind not in ("fbx", "obj") else every[p.node] @ np.linalg.inv(model.world[p.node])
            if joints and holder is None:
                out.loose.append(k)
                to = beside(model, places, p.node)
            turned = np.repeat(to[None], n, 0)
            joint, weight = np.full((n, 1), p.node if holder is None else holder), np.ones((n, 1))
        pos.append(np.einsum("nab,nb->na", turned[:, :3, :3], p.pos) + turned[:, :3, 3])
        nor.append(unit(np.einsum("nab,nb->na", turned[:, :3, :3], normal)))
        for name, by in p.morphs.items():
            morphs.append((name, first, np.einsum("nab,nb->na", turned[:, :3, :3], by)))
        uv.append(p.uv if p.uv is not None else np.zeros((n, 2)))
        color.append(np.ones((n, 4)) if p.color is None else np.concatenate([p.color, np.ones((n, 4 - p.color.shape[1]))], 1) if p.color.shape[1] < 4 else p.color)
        part.append(np.full(len(p.tris), k))
        look.append(np.full(len(p.tris), -1 if p.look is None else p.look))
        tris.append(p.tris + first)
        on.append(np.pad(joint, ((0, 0), (0, 8 - joint.shape[1]))))
        much.append(np.pad(weight, ((0, 0), (0, 8 - weight.shape[1]))))
        first += n
    out.pos, out.nor, out.uv, out.color, out.tris = (np.concatenate(x) for x in (pos, nor, uv, color, tris))
    out.part, out.look, out.on, out.much = np.concatenate(part), np.concatenate(look), np.concatenate(on), np.concatenate(much)
    out.part_names, out.looks = [p.name for p in model.parts], model.looks
    out.morphs, out.colored = morphs, any(p.color is not None and np.ptp(p.color[:, :3]) > 0.02 for p in model.parts)
    return out


HELD = re.compile(r"slot|socket|attach|weapon|holster|axe|sword|shield|\bgun|rifle|pistol|\bbow\b|arrow|quiver|staff|wand|dagger|knife|spear|hammer|\bmug\b|crossbow|spellbook", re.IGNORECASE)


def left_out(model, body):
    """Takes away what is no part of someone: things that they hold, and whatever else is in the scene. Returns its names."""
    skinned = any(p.joints is not None for p in model.parts)
    out = []
    for k, p in enumerate(model.parts):
        mine = body.pos[np.unique(body.tris[body.part == k])]
        if p.joints is not None or not skinned or not len(mine):
            continue
        names, i = [], p.node
        while i is not None:
            names.append(model.names[i])
            i = model.parents[i]
        if any(HELD.search(n) for n in names):
            out.append(k)
        elif k in body.loose:
            # A part that hangs on no bone belongs to the body if it is on it.
            rest = body.pos[np.unique(body.tris[np.isin(body.part, [j for j, q in enumerate(model.parts) if q.joints is not None])])]
            lo, hi = rest.min(0), rest.max(0)
            room = 0.05 * (hi - lo).max()
            if (mine.min(0) < lo - room).any() or (mine.max(0) > hi + room).any():
                out.append(k)
    if out:
        keep_parts(body, ~np.isin(body.part, out))
    return list(dict.fromkeys(model.parts[k].name for k in out))


def normals(pos, tris):
    """Smooth normals for a mesh that has none, also where it has several vertices at one place."""
    _, place = np.unique(np.round(pos / max(np.ptp(pos), 1e-9), 6), axis=0, return_inverse=True)
    place = place.ravel()
    n = np.zeros((len(pos), 3))
    of_face = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    for k in range(3):
        for c in range(3):
            n[:, c] += np.bincount(place[tris[:, k]], of_face[:, c], len(pos))
    return unit(n[place])


def used_nodes(body, count):
    """The nodes that carry a share of the skin that can be seen."""
    much = np.bincount(body.on.ravel(), body.much.ravel(), count)
    return set(np.flatnonzero(much > max(0.05, 1e-6 * len(body.pos))).tolist())


def keep_parts(body, keep):
    """Leaves out triangles, and vertices that no triangle has."""
    used, tris = np.unique(body.tris[keep].ravel(), return_inverse=True)
    slot = np.full(len(body.pos), -1)
    slot[used] = np.arange(len(used))
    morphs = []
    for name, first, by in body.morphs:
        s = slot[first : first + len(by)]
        if (s >= 0).any():
            full = np.zeros((len(used), 3))
            full[s[s >= 0]] = by[s >= 0]
            morphs.append((name, 0, full))
    body.morphs = morphs
    for name in ("pos", "nor", "uv", "color", "on", "much"):
        setattr(body, name, getattr(body, name)[used])
    body.tris, body.part, body.look = tris.reshape(-1, 3), body.part[keep], body.look[keep]


# --- Upright, in meters


def snapped(ways):
    """A turn that is close to one between axes becomes that one."""
    near = np.zeros((3, 3))
    for k in range(3):
        a = int(np.argmax(np.abs(ways[k])))
        near[k, a] = np.sign(ways[k][a])
    return near if abs(np.linalg.det(near)) > 0.5 and np.trace(near @ ways.T) > 1 + 2 * np.cos(np.radians(14)) else ways


def upright(rig, body):
    """The turn that lets the model stand on its feet and face +z, by its bones and feet."""
    at = lambda b: rig.at[rig.of[b]]
    low = [at(f"{s} Foot") if f"{s} Foot" in rig.of else at(f"{s} Calf") if f"{s} Calf" in rig.of else lowest(body, rig, s) for s in "LR"]
    hips, shoulders, feet = (at("L Thigh") + at("R Thigh")) / 2, (at("L UpperArm") + at("R UpperArm")) / 2, np.mean(low, 0)
    up = unit(shoulders - feet)
    left = at("L Thigh") - at("R Thigh") + at("L UpperArm") - at("R UpperArm")
    left = unit(left - up * (left @ up))
    ways = snapped(np.stack([left, up, np.cross(left, up)]))
    # Feet tell the front from the back, whatever the names say about left and right.
    ahead = 0.0
    for s in "LR":
        if f"{s} Foot" in rig.of:
            ankle = at(f"{s} Foot")
            if f"{s} Toe0" in rig.of:
                ahead += (at(f"{s} Toe0") - ankle) @ ways[2]
            else:
                reach = (body.pos[on_limb(body, rig, s, "Foot")] - ankle) @ ways[2]
                if len(reach):
                    ahead += reach.max() + reach.min()
    high = (shoulders - feet) @ ways[1]
    if ahead < -0.01 * high:
        for name in list(rig.of):
            if name.startswith("L "):
                other = "R " + name[2:]
                rig.of[name], rig.of[other] = rig.of.get(other), rig.of[name]
        rig.of = {k: v for k, v in rig.of.items() if v is not None}
        if "LEye" in rig.of and "REye" in rig.of:
            rig.of["LEye"], rig.of["REye"] = rig.of["REye"], rig.of["LEye"]
        ways = ways * np.array([-1, 1, -1])[:, None]
        if rig.how not in ("by where the bones are", "by its shape"):
            rig.guessed.append("its feet point to where the names have its back, so left and right are swapped")
    return ways, (hips, shoulders, feet)


def lowest(body, rig, side):
    """The end of a leg that is a single bone."""
    mine = on_limb(body, rig, side, "Thigh")
    away = body.pos[mine] - rig.at[rig.of[f"{side} Thigh"]]
    shoulders = (rig.at[rig.of["L UpperArm"]] + rig.at[rig.of["R UpperArm"]]) / 2
    down = unit((rig.at[rig.of["L Thigh"]] + rig.at[rig.of["R Thigh"]]) / 2 - shoulders)
    return rig.at[rig.of[f"{side} Thigh"]] + down * max((away @ down).max(), 0) if len(away) else rig.at[rig.of[f"{side} Thigh"]]


def on_limb(body, rig, side, bone):
    """The vertices that move with a bone or what hangs on it."""
    mine = np.isin(body.on, rig.below(rig.of[f"{side} {bone}"]))
    return np.sum(np.where(mine, body.much, 0), 1) > 0.5


def unit_of(high, wanted):
    """The factor that makes a model of this height as high as a person, and what to say about it."""
    if wanted:
        return wanted / high, ""
    if LIKELY[0] <= high <= LIKELY[1]:
        return 1.0, ""
    if SMALLEST <= high <= LARGEST:
        return 1.0, f"it is {high:.2f} m high, as its file says. Give height= for someone smaller or larger"
    for by, name in UNITS:
        if LIKELY[0] <= high * by <= LIKELY[1]:
            return by, f"its lengths are in {name}"
    return 1.75 / high, "its file says nothing useful about its size, so it is 1.75 m high. Give height= for another one"


def set_up(body, rig, ways, height):
    """Moves the body and its bones to where a figure stands: upright on the ground, in meters, facing +z."""
    pos = body.pos @ ways.T
    high = np.ptp(pos[:, 1])
    by, told = unit_of(high, height)
    if told:
        rig.guessed.append(told)
    middle = (rig.at[rig.of["L Thigh"]] + rig.at[rig.of["R Thigh"]]) / 2 @ ways.T
    origin = np.array([middle[0], pos[:, 1].min(), middle[2]])
    body.pos = (pos - origin) * by
    body.nor = body.nor @ ways.T
    rig.at = (rig.at @ ways.T - origin) * by
    body.morphs = [(name, first, d @ ways.T * by) for name, first, d in body.morphs]
    body.height = high * by
    # Where a place of the figure was before.
    rig.back = lambda p: (p / by + origin) @ ways


# --- Joints of the standard skeleton


def along(points, share):
    """The point at a share of the length of a line of points."""
    points = np.asarray(points, float)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    return np.array([np.interp(share * far[-1], far, points[:, k]) for k in range(3)])


def places(body, rig, std):
    """Where the joints of the standard skeleton are in the body, and which of them had to be guessed."""
    node = lambda b: rig.at[rig.of[b]]
    at, made = {}, []
    at["Pelvis"] = at["Root"] = (node("L Thigh") + node("R Thigh")) / 2
    shoulders = (node("L UpperArm") + node("R UpperArm")) / 2
    long = np.linalg.norm(shoulders - at["Pelvis"])
    if "Neck" in rig.of and node("Neck")[1] > shoulders[1] - 0.25 * long:
        at["Neck"] = node("Neck")
    else:
        at["Neck"] = shoulders + [0, 0.10 * long, -0.02 * long]
        made.append("Neck")
        if "Head" in rig.of and node("Head")[1] < at["Neck"][1] + 0.05 * long:
            at["Neck"] = node("Head") - [0, 0.09 * long, 0]
    if "Head" in rig.of and node("Head")[1] > at["Neck"][1]:
        at["Head"] = node("Head")
    else:
        at["Head"] = at["Neck"] + np.array([0, 0.12, 0.03]) * long
        made.append("Head")
    if len(rig.spine) == 3 and all(node_y > at["Pelvis"][1] + 0.02 * long for node_y in rig.at[rig.spine][:, 1]):
        at |= dict(zip(TRUNK, rig.at[rig.spine]))
    else:
        line = [at["Pelvis"], *[p for p in rig.at[rig.spine] if at["Pelvis"][1] + 0.05 * long < p[1] < at["Neck"][1] - 0.05 * long], at["Neck"]]
        whole = std["Neck"][1] - std["Pelvis"][1]
        at |= {b: along(line, (std[b][1] - std["Pelvis"][1]) / whole) for b in TRUNK}
    for s, side in SIDES:
        arm(body, rig, std, at, made, s, side, shoulders)
        leg(body, rig, std, at, made, s)
    face_places(body, rig, std, at)
    return at, made


def arm(body, rig, std, at, made, s, side, shoulders):
    name = lambda b: f"{s} {b}"
    node = lambda b: rig.at[rig.of[name(b)]] if name(b) in rig.of else None
    upper = at[name("UpperArm")] = node("UpperArm")
    clavicle = node("Clavicle")
    if clavicle is None or np.linalg.norm(clavicle - upper) < 0.01 * body.height:
        clavicle = shoulders + (upper - shoulders) * 0.35 + [0, 0.01 * body.height, 0]
        made.append(name("Clavicle"))
    at[name("Clavicle")] = clavicle
    mine = body.pos[on_limb(body, rig, s, "UpperArm")]
    tip = upper + [side * 0.4 * body.height, 0, 0] if len(mine) < 3 else mine[np.argmax(np.linalg.norm(mine - upper, axis=1))]
    fore, hand = node("Forearm"), node("Hand")
    whole = np.linalg.norm(tip - upper)
    if hand is None:
        hand = upper + (tip - upper) * 0.76 if fore is None else fore + (tip - fore) * 0.58
        made.append(name("Hand"))
    if fore is None:
        fore = (upper + hand) / 2 + [0, 0, -0.01 * body.height]
        made.append(name("Forearm"))
    at[name("Forearm")], at[name("Hand")] = fore, hand
    # Fingers that the model lacks keep the shape of a standard hand of its size.
    reach = np.linalg.norm(tip - hand)
    size = np.clip(reach / 0.19, 0.3, 3.0)
    missing = [b for b in std.names if b.startswith(name("Finger")) and b not in rig.of]
    for b in std.names:
        if b.startswith(name("Finger")) and b in rig.of:
            at[b] = rig.at[rig.of[b]]
    at[name("fingers")] = (missing, size, unit(tip - hand) if whole > 0 else None)


def leg(body, rig, std, at, made, s):
    name = lambda b: f"{s} {b}"
    node = lambda b: rig.at[rig.of[name(b)]] if name(b) in rig.of else None
    thigh = at[name("Thigh")] = node("Thigh")
    calf, foot, toe = node("Calf"), node("Foot"), node("Toe0")
    mine = body.pos[on_limb(body, rig, s, "Foot" if foot is not None else "Calf" if calf is not None else "Thigh")]
    floor = float(mine[:, 1].min()) if len(mine) else 0.0
    if foot is None:
        foot = np.array([thigh[0], floor + 0.055 * body.height, thigh[2] - 0.01 * body.height])
        if calf is not None:
            low = mine[mine[:, 1] < floor + 0.1 * body.height]
            foot = np.array([low[:, 0].mean(), floor + min(0.055 * body.height, 0.5 * (calf[1] - floor)), low[:, 2].min() + 0.3 * np.ptp(low[:, 2])])
        made.append(name("Foot"))
    if calf is None:
        calf = thigh + (foot - thigh) * 0.5 + [0, 0, 0.012 * body.height]
        made.append(name("Calf"))
    sole = mine[mine[:, 1] < floor + 0.05 * body.height] if len(mine) else np.array([foot + [0, -0.05, 0.12]])
    ahead = max(float(sole[:, 2].max() - foot[2]), 0.02 * body.height)
    if toe is None or np.linalg.norm((toe - foot)[[0, 2]]) < 0.2 * ahead:
        toe = foot + [0, 0, 0.62 * ahead]
        made.append(name("Toe0"))
    # The ball of the foot rests on the ground, as the clips have it.
    at[name("Calf")], at[name("Foot")], at[name("Toe0")] = calf, foot, np.array([toe[0], floor + 0.002, toe[2]])


def face_places(body, rig, std, at):
    """The bones of the face, for a head as large as that of the body."""
    top = body.pos[np.isin(body.on[:, 0], rig.below(rig.of["Head"]) if "Head" in rig.of else []) & (body.much[:, 0] > 0.5)]
    chin_to_top = (top[:, 1].max() if len(top) else body.height) - at["Head"][1]
    size = np.clip(chin_to_top / (1.78 - std["Head"][1]), 0.4, 3.0)
    eyes = [rig.at[rig.of[f"{s}Eye"]] for s in "LR" if f"{s}Eye" in rig.of]
    beside_head = {b: (std[b] - std["Head"]) * size for b in std.names if b[:1] in "LRM" and b[1:2].isupper()}
    shift = np.zeros(3)
    if len(eyes) == 2:
        middle = np.mean(eyes, 0)
        shift = middle - at["Head"] - (beside_head["LEye"] + beside_head["REye"]) / 2
        shift[0] = 0
    for b, off in beside_head.items():
        at[b] = at["Head"] + off + shift
    for b in beside_head:
        if b in rig.of:
            at[b] = rig.at[rig.of[b]]
    at["head size"] = size


# --- Turns


def turns(at, std, rig):
    """The turn of each standard bone in the pose of the model. Bones of the trunk are as in the figure at rest, since both
    stand upright. Those of limbs turn with them."""
    by = {b: np.eye(3) for b in std.names}
    way = lambda a, b: unit(std[b] - std[a])
    for s, side in SIDES:
        n = lambda b: f"{s} {b}"
        clavicle = arc(way(n("Clavicle"), n("UpperArm")), at[n("UpperArm")] - at[n("Clavicle")])
        # A clavicle that is drawn far off its usual way says more about the rig than about the shoulder.
        by[n("Clavicle")] = clavicle if np.trace(clavicle) > 1 + 2 * np.cos(np.radians(35)) else np.eye(3)
        turn = np.eye(3)
        for a, b in (("UpperArm", "Forearm"), ("Forearm", "Hand")):
            turn = arc(turn @ way(n(a), n(b)), at[n(b)] - at[n(a)]) @ turn
            by[n(a)] = turn
        by[n("Hand")] = hand = hand_turn(at, std, rig, s, turn)
        # A hand that is turned around the arm turns the forearm with it, and half of the upper arm.
        way_ = unit(at[n("Hand")] - at[n("Forearm")])
        twist = Rotation.from_matrix(hand @ by[n("Forearm")].T).as_quat()
        angle = 2 * np.arctan2(twist[:3] @ way_, twist[3])
        angle = (angle + np.pi) % (2 * np.pi) - np.pi
        by[n("Forearm")] = Rotation.from_rotvec(way_ * angle).as_matrix() @ by[n("Forearm")]
        by[n("UpperArm")] = Rotation.from_rotvec(unit(at[n("Forearm")] - at[n("UpperArm")]) * angle / 2).as_matrix() @ by[n("UpperArm")]
        fingers(at, std, by, s)
        turn = np.eye(3)
        for a, b in (("Thigh", "Calf"), ("Calf", "Foot")):
            turn = arc(turn @ way(n(a), n(b)), at[n(b)] - at[n(a)]) @ turn
            by[n(a)] = turn
        flat = np.array([1, 0, 1])
        by[n("Foot")] = by[n("Toe0")] = arc(way(n("Foot"), n("Toe0")) * flat, (at[n("Toe0")] - at[n("Foot")]) * flat)
    return np.array([by[b] @ std.turns[i] for i, b in enumerate(std.names)])


def hand_frame(p, s):
    """Where the fingers of a hand point and how they lie side by side, as a turn, by the places of its knuckles."""
    knuckles = [p[f"{s} Finger{k}"] for k in (1, 2, 3, 4) if f"{s} Finger{k}" in p]
    if len(knuckles) < 2:
        return None
    ahead = unit(np.mean(knuckles, 0) - p[f"{s} Hand"])
    across = knuckles[0] - knuckles[-1]
    across = unit(across - ahead * (across @ ahead))
    return np.stack([ahead, across, np.cross(ahead, across)], 1)


def hand_turn(at, std, rig, s, forearm):
    own = {b: at[b] for b in at if isinstance(b, str) and b.startswith(f"{s} ") and (b in rig.of or b == f"{s} Hand")}
    have = [b for b in own if b[2:] in ("Finger1", "Finger2", "Finger3", "Finger4")]
    frame = hand_frame({b: own[b] for b in [*have, f"{s} Hand"]}, s) if len(have) > 1 else None
    if frame is not None:
        return frame @ hand_frame({b: std[b] for b in [*have, f"{s} Hand"]}, s).T
    ahead = at[have[0]] - at[f"{s} Hand"] if have else at[f"{s} fingers"][2]
    mine = forearm @ unit(np.mean([std[f"{s} Finger{k}"] for k in (1, 2, 3, 4)], 0) - std[f"{s} Hand"])
    if ahead is None or unit(ahead) @ mine < 0.7:
        return forearm
    return arc(mine, ahead) @ forearm


def fingers(at, std, by, s):
    """Turns the fingers along their bones, and gives a hand those that it lacks."""
    missing, size, _ = at.pop(f"{s} fingers")
    hand = by[f"{s} Hand"]
    for f in range(5):
        chain = [f"{s} Finger{f}{k}" for k in ("", "1", "2")]
        turn = hand
        for k, b in enumerate(chain):
            up = f"{s} Hand" if k == 0 else chain[k - 1]
            if b in missing:
                at[b] = at[up] + turn @ (std[b] - std[up]) * size
        for k, b in enumerate(chain):
            if k < 2 and np.linalg.norm(at[chain[k + 1]] - at[b]) > 1e-5:
                turn = arc(turn @ (std[chain[k + 1]] - std[b]), at[chain[k + 1]] - at[b]) @ turn
            by[b] = turn


# --- Skin


def divide(p, points, soft):
    """How much each piece of a line of points moves the places `p`. Two pieces share what is within `soft` of their joint."""
    points = np.asarray(points, float)
    out = np.zeros((len(p), len(points) - 1))
    left = np.ones(len(p))
    for k in range(len(points) - 1):
        if k + 2 == len(points):
            out[:, k] = left
            break
        joint, before, after = points[k + 1], unit(points[k + 1] - points[k]), unit(points[k + 2] - points[k + 1])
        over = smoothstep(-soft, soft, (p - joint) @ unit(before + after))
        out[:, k] = left * (1 - over)
        left = left * over
    return out


def carried(body, rig, std, at, made):
    """How much each standard bone moves each vertex, and what became of the bones that the standard lacks."""
    out = np.zeros((len(body.pos), len(std.names)), np.float32)
    add = lambda bone, w: np.add(out[:, std.index[bone]], w, out=out[:, std.index[bone]])
    of_node = {n: b for b, n in rig.of.items()}
    long = at["Neck"][1] - at["Pelvis"][1]
    line = [at["Pelvis"], *[at[b] for b in TRUNK], at["Neck"]]
    merged, spine = {}, dict(zip(rig.spine, TRUNK)) if len(rig.spine) == 3 else {}
    # A bone that stands for more than one standard bone shares its skin out along the limb.
    whole, skirt, hair = {}, np.zeros(len(out)), np.zeros(len(out))
    for s in "LR":
        for first, *rest in (("UpperArm", "Forearm", "Hand"), ("Thigh", "Calf", "Foot", "Toe0"), ("Forearm", "Hand"), ("Calf", "Foot", "Toe0"), ("Foot", "Toe0")):
            chain = [first]
            for b in rest:
                if f"{s} {b}" not in made:
                    break
                chain.append(b)
            if len(chain) > 1:
                whole[f"{s} {first}"] = [f"{s} {b}" for b in chain]
    for n in np.flatnonzero(np.bincount(body.on.ravel(), body.much.ravel(), len(rig.names)) > 0):
        w = np.sum(np.where(body.on == n, body.much, 0), 1)
        has = w > 0
        bone = of_node.get(n) or spine.get(n)
        if bone is None and n not in rig.spine:
            bone = nearest(rig, of_node, n, at)
            merged[rig.names[n]] = "the trunk" if bone in rig.spine else "the thighs and hips" if bone == "skirt" else bone
            if bone in ("skirt", "Head"):
                (skirt if bone == "skirt" else hair)[:] += w
                continue
            if bone in rig.spine:
                n, bone = bone, spine.get(bone)
        if n in rig.spine and bone is None:
            # Two bones of the spine for three of the standard, or five: each vertex goes by how high it is.
            i = rig.spine.index(n)
            low = rig.at[n][1] if i > 0 else -1e9
            high = rig.at[rig.spine[i + 1]][1] if i + 1 < len(rig.spine) else 1e9
            inside = [k for k, b in enumerate(TRUNK) if at[b][1] < high - 0.02 * long and line[k + 2][1] > low + 0.02 * long]
            if not inside:
                mid = (max(low, at["Pelvis"][1]) + min(high, at["Neck"][1])) / 2
                inside = [int(np.argmin([abs((line[k + 1][1] + line[k + 2][1]) / 2 - mid) for k in range(3)]))]
            shares = divide(body.pos[has], [line[inside[0] + 1], *[line[k + 2] for k in inside]], 0.12 * long)
            for c, k in enumerate(inside):
                part = np.zeros(len(w))
                part[has] = shares[:, c] * w[has]
                add(TRUNK[k], part)
            continue
        if bone == "Head" and ("Neck" in made or ("Neck" not in rig.of)):
            # A head without a neck bone carries the neck too.
            over = smoothstep(at["Neck"][1] - 0.02 * long, at["Head"][1] + 0.04 * long, body.pos[:, 1])
            add("Neck", w * (1 - over))
            add("Head", w * over)
            continue
        if bone in whole:
            chain = whole[bone]
            points = [at[b] for b in chain]
            points.append(points[-1] * 2 - points[-2])
            shares = divide(body.pos[has], points, 0.16 * np.linalg.norm(points[1] - points[0]) if len(chain) > 1 else 0.02)
            for c, b in enumerate(chain):
                part = np.zeros(len(w))
                part[has] = shares[:, c] * w[has]
                add(b, part)
            continue
        add(bone, w)
    if hair.any():
        # Long hair hangs from the head and lies on the back.
        over = smoothstep(at["Neck"][1] - 0.25 * long, at["Neck"][1] + 0.05 * long, body.pos[:, 1])
        add("Head", hair * over)
        add("Spine2", hair * (1 - over))
    if skirt.any():
        share_skirt(out, std, at, body.pos, skirt)
    total = out.sum(1, keepdims=True)
    bare = total[:, 0] < 1e-6
    out /= np.maximum(total, 1e-9)
    if bare.any():
        out[bare] = nearest_bones(body.pos[bare], std, at)
    return out, merged


LIMB_BONES = {"thigh": "Thigh", "leg": "Thigh", "calf": "Calf", "foot": "Foot", "toe": "Toe0", "upperarm": "UpperArm", "arm": "UpperArm", "forearm": "Forearm", "hand": "Hand", "clavicle": "Clavicle"}
NEXT = {"Clavicle": "UpperArm", "UpperArm": "Forearm", "Forearm": "Hand", "Hand": "Finger2", "Thigh": "Calf", "Calf": "Foot", "Foot": "Toe0"}


def nearest(rig, of_node, n, at):
    """The standard bone, or the bone of the spine, that a node is best merged into."""
    kind, side, _, _ = rig.kinds.get(n, ("", "", 0, False))
    up = [i for i in rig.above(n) if i in of_node or i in rig.spine]
    holder = of_node.get(up[0], up[0]) if up else None
    if n in rig.aims:
        # A bone that points at an elbow turns as the upper arm does.
        target = [i for i in rig.above(rig.aims[n]) if i in of_node]
        if target:
            return of_node[target[0]]
    if kind in figure_bones.FINGERS and holder == f"{side} Forearm":
        return f"{side} Hand"
    if kind == "lid" and side and holder in ("Head", "Neck"):
        return f"{side}EyeBlink{'Bottom' if re.search(r'low|bot|under', rig.names[n], re.IGNORECASE) else 'Top'}"
    if kind in LIMB_BONES and side:
        # What helps a limb may hang on the trunk, but it is close to that limb.
        bone = f"{side} {LIMB_BONES[kind]}"
        if bone in at and beside_line(rig.at[n], at[bone], at.get(f"{side} {NEXT.get(LIMB_BONES[kind])}", at[bone])) < 0.05 * at["Head"][1]:
            return bone
    if holder is None:
        return nearest_bones(rig.at[n][None], None, at)
    if holder == "Pelvis" and rig.at[n][1] < 1.12 * at["Pelvis"][1] and kind != "tail":
        return "skirt"
    return holder


def beside_line(p, a, b):
    """How far places are from a line that ends at a and b."""
    d = b - a
    return np.linalg.norm(p - a - np.clip((p - a) @ d / max(d @ d, 1e-12), 0, 1)[..., None] * d, axis=-1)


def share_skirt(out, std, at, pos, w):
    """Cloth below the hips goes with both thighs, more so the lower it is. Where it is on the body it moves as that does."""
    close = np.zeros(len(pos))
    firm = out.sum(1) > 0.9
    if firm.sum() > 100:
        high, some = at["Head"][1], w > 0
        far, near = cKDTree(pos[firm]).query(pos[some], 6, distance_upper_bound=0.05 * high)
        much = np.where(np.isfinite(far), 1 / (far + 0.002 * high), 0)
        good = much.sum(1) > 0
        much /= np.maximum(much.sum(1, keepdims=True), 1e-9)
        body = out[np.append(np.flatnonzero(firm), 0)[near]]
        close[some] = np.where(good, 1 - smoothstep(0.02 * high, 0.05 * high, far[:, 0]), 0)
        own = np.einsum("nk,nkb->nb", much, body)
        own /= np.maximum(own.sum(1, keepdims=True), 1e-9)
        out[some] += (own * (close[some] * w[some])[:, None]).astype(np.float32)
    w = w * (1 - close)
    hips, knee = at["Pelvis"][1], (at["L Calf"][1] + at["R Calf"][1]) / 2
    down = smoothstep(0.0, 0.75, (hips - pos[:, 1]) / max(hips - knee, 1e-6)) * 0.92
    wide = abs(at["L Thigh"][0] - at["R Thigh"][0])
    left = smoothstep(-0.55 * wide, 0.55 * wide, pos[:, 0])
    for bone, share in (("Pelvis", 1 - down), ("L Thigh", down * left), ("R Thigh", down * (1 - left))):
        out[:, std.index[bone]] += w * share


SEGMENTS = [("Pelvis", "Spine"), ("Spine", "Spine1"), ("Spine1", "Spine2"), ("Spine2", "Neck"), ("Neck", "Head"), ("Head", "MNose")]
for _s in "LR":
    SEGMENTS += [(f"{_s} {a}", f"{_s} {b}") for a, b in (("UpperArm", "Forearm"), ("Forearm", "Hand"), ("Hand", "Finger2"), ("Thigh", "Calf"), ("Calf", "Foot"), ("Foot", "Toe0"))]


def nearest_bones(p, std, at):
    """For each place the bone that is nearest: as weights, or without `std` the name for the first of them."""
    far = []
    for a, b in SEGMENTS:
        far.append(beside_line(p, at[a], at[b]))
    best = np.argmin(far, 0)
    if std is None:
        return SEGMENTS[best[0]][0]
    out = np.zeros((len(p), len(std.names)), np.float32)
    out[np.arange(len(p)), [std.index[SEGMENTS[k][0]] for k in best]] = 1
    return out


# --- The figure


class Fitted:
    """A body that hangs on the standard skeleton. `turns` and `at` are those of its bones in the pose of its mesh, `beside`
    has where each bone is beside its parent, and `size` and `shifts` tell how the places in a clip become those of this
    figure: `place * size + shift`."""

    def __init__(self, body, std, at, turned, weights):
        self.body, self.std, self.weights = body, std, weights
        self.at = np.array([at[b] for b in std.names])
        self.turns = turned
        self.head_size, self.face = at["head size"], 1.0
        self.bind()

    def bind(self):
        std, turned = self.std, self.turns
        self.beside = np.array([self.at[i] if p < 0 else turned[p].T @ (self.at[i] - self.at[p]) for i, p in enumerate(std.parents)])
        self.inverse = np.tile(np.eye(4), (len(std.names), 1, 1))
        self.inverse[:, :3, :3] = turned.transpose(0, 2, 1)
        self.inverse[:, :3, 3] = -np.einsum("nab,nb->na", self.inverse[:, :3, :3], self.at)

    def move_bone(self, i, to):
        self.at[i] = to
        self.bind()

    def settle(self, clip):
        """Finds `size` and `shifts` from a clip in which the figure stands."""
        std, toes = self.std, [self.std.index[f"{s} Toe0"] for s in "LR"]
        drop = lambda beside: np.mean([clip.root_to(beside, t) for t in toes])
        ours, theirs = drop(self.beside), drop(std.beside)
        self.size = float(ours / theirs)
        self.shifts = self.beside - std.beside * self.size
        ball = np.mean(self.at[toes, 1])
        self.shifts[0] = [0.0, ball - self.size * float(np.mean(std.at[toes, 1])), 0.0]
        # At rest the figure is where a clip would have it.
        self.beside[0] = std.beside[0] * self.size + self.shifts[0]


def gender_of(model, rig):
    """Whose clips fit better, a man's or a woman's, and why."""
    text = " ".join([model.path.stem, model.title, *[look.name for look in model.looks]]).lower()
    if re.search(r"female|woman|girl|\blady\b|\bmrs\b|princess|queen|witch|michelle", text):
        return "woman", "by its name"
    if re.search(r"\bmale\b|_male|male_|\bman\b|\bboy\b|\bguy\b|soldier|knight|\bking\b|barbarian|beard|moustache", text):
        return "man", "by its name"
    if re.search(r"bust|breast|skirt", " ".join(rig.names).lower()):
        return "woman", "by its bones"
    return "man", ""
