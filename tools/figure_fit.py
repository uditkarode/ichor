"""Fits a model to the skeleton that the clips of assets/people are made for: joints go where those of the model are, bones
get the turns that the clips expect, and skin moves with the standard bones.

Clips hold the place of each bone beside its parent, for a man or a woman of one size. What `Standard.shifts` returns lets
the engine play them with the lengths of the new figure.
"""
import json

import numpy as np
from scipy.spatial.transform import Rotation

from figure_read import Refused

FIGURES = {"man": "Male_Adult_02", "woman": "Female_Adult_01"}
# Whose clips someone moves with.
CLIPS = {"man": "man", "woman": "woman", "child": "woman"}
TRUNK = ("Spine", "Spine1", "Spine2")
# Degrees that a shoulder may lie off the way of the standard one to count as raised, and a hand off its forearm to count as bent.
MOST_RAISED, MOST_BENT = 35, 45
# Where the joint of a shoulder is that a body lacks: how far from the middle between both arms to its arm, and how much higher, as a
# share of the height of the body.
MADE_SHOULDER, MADE_HIGHER = 0.35, 0.01
SIDES = (("L", 1.0), ("R", -1.0))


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

    def head(self):
        """The numbers of the head and of all bones that hang on it."""
        return [i for i, b in enumerate(self.names) if "Head" in (b, *self.above(b))]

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
    for k, p in enumerate(model.parts):
        n = len(p.pos)
        normal = p.nor if p.nor is not None else normals(p.pos, p.tris)
        if p.joints is not None and p.weights.sum() > 0:
            w = p.weights / np.maximum(p.weights.sum(1, keepdims=True), 1e-9)
            js = np.unique(p.joints[w > 0])
            m = {j: every[int(j)] @ p.inverse[int(j)] for j in js}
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
            turned = np.repeat(every[p.node][None], n, 0)
            joint, weight = np.full((n, 1), p.node if holder is None else holder), np.ones((n, 1))
        pos.append(np.einsum("nab,nb->na", turned[:, :3, :3], p.pos) + turned[:, :3, 3])
        nor.append(unit(np.einsum("nab,nb->na", turned[:, :3, :3], normal)))
        for name, by in p.morphs.items():
            morphs.append(((p.node, name), first, np.einsum("nab,nb->na", turned[:, :3, :3], by)))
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


# --- On the ground


def worn(model, rig):
    """The model as one body in the pose that its file shows, without what is no part of it. What hangs on a node without a skin moves
    with that node."""
    body = joined(model, True)
    for k, p in enumerate(model.parts):
        if p.joints is None:
            mine = np.unique(body.tris[body.part == k])
            body.on[mine], body.much[mine] = p.node, np.eye(8)[0]
    keep = np.array([p.joints is not None or rig.holder(p.node) is not None for p in model.parts])
    if not keep.all():
        keep_parts(body, keep[body.part])
    return body


def set_up(body, rig, height):
    """Moves the body and its bones to where a figure stands: with its lowest corner on the ground and the middle of its hips above the
    origin. With `height` it gets that high."""
    high = float(np.ptp(body.pos[:, 1]))
    by = 1.0 if height is None else height / high
    middle = (rig.at[rig.of["L Thigh"]] + rig.at[rig.of["R Thigh"]]) / 2
    origin = np.array([middle[0], body.pos[:, 1].min(), middle[2]])
    body.pos, rig.at = (body.pos - origin) * by, (rig.at - origin) * by
    body.morphs = [(name, first, d * by) for name, first, d in body.morphs]
    body.height = high * by


# --- Joints of the standard skeleton


def places(body, rig, std, eyes=()):
    """Where the joints of the standard skeleton are in the body, and which of them it does not have. Those lie between its own ones, as
    far along as in the standard skeleton. `eyes` are the numbers of the materials of its eyes."""
    node = lambda b: rig.at[rig.of[b]]
    at, made = {}, []
    at["Pelvis"] = at["Root"] = (node("L Thigh") + node("R Thigh")) / 2
    at["Head"] = node("Head")
    if "Neck" in rig.of:
        at["Neck"] = node("Neck")
    else:
        own = [b for b in TRUNK if b in rig.of][-1]
        whole = np.linalg.norm(std["Neck"] - std[own]) + np.linalg.norm(std["Head"] - std["Neck"])
        at["Neck"] = node(own) + (at["Head"] - node(own)) * np.linalg.norm(std["Neck"] - std[own]) / whole
        made.append("Neck")
    at |= {b: node(b) for b in TRUNK if b in rig.of}
    for k, b in enumerate(TRUNK):
        if b not in rig.of:
            low = next((x for x in reversed(TRUNK[:k]) if x in rig.of), "Pelvis")
            high = next((x for x in TRUNK[k + 1 :] if x in rig.of), "Neck")
            at[b] = at[low] + (at[high] - at[low]) * (std[b][1] - std[low][1]) / (std[high][1] - std[low][1])
    shoulders = (node("L UpperArm") + node("R UpperArm")) / 2
    for s, _ in SIDES:
        arm(body, rig, std, at, made, s, shoulders)
        leg(body, rig, at, made, s)
    face_places(body, rig, std, at, eyes)
    return at, made


def arm(body, rig, std, at, made, s, shoulders):
    name = lambda b: f"{s} {b}"
    for b in ("UpperArm", "Forearm", "Hand"):
        at[name(b)] = rig.at[rig.of[name(b)]]
    if name("Clavicle") in rig.of:
        at[name("Clavicle")] = rig.at[rig.of[name("Clavicle")]]
    else:
        at[name("Clavicle")] = shoulders + (at[name("UpperArm")] - shoulders) * MADE_SHOULDER + [0, MADE_HIGHER * body.height, 0]
        made.append(name("Clavicle"))
    way = lambda p: sum(np.linalg.norm(p(name(b)) - p(name(a))) for a, b in (("UpperArm", "Forearm"), ("Forearm", "Hand")))
    at |= {b: rig.at[rig.of[b]] for b in std.names if b.startswith(name("Finger")) and b in rig.of}
    # A hand without knuckles points to the mean of its farthest places.
    reach = body.pos[on_limb(body, rig, s, "Hand")] - at[name("Hand")]
    far = np.linalg.norm(reach, axis=1)
    points = unit(reach[far > 0.85 * far.max()].mean(0)) if len(far) and far.max() > 1e-6 else None
    # Fingers that the body lacks are those of a standard hand, as large as the arm is long.
    at[name("fingers")] = [b for b in std.names if b.startswith(name("Finger")) and b not in rig.of], way(at.get) / way(lambda b: std[b]), points


def on_limb(body, rig, side, bone):
    """The vertices that move with a bone or what hangs on it."""
    mine = np.isin(body.on, rig.below(rig.of[f"{side} {bone}"]))
    return np.sum(np.where(mine, body.much, 0), 1) > 0.5


def leg(body, rig, at, made, s):
    name = lambda b: f"{s} {b}"
    for b in ("Thigh", "Calf", "Foot"):
        at[name(b)] = rig.at[rig.of[name(b)]]
    foot, mine = at[name("Foot")], body.pos[on_limb(body, rig, s, "Foot")]
    floor = float(mine[:, 1].min()) if len(mine) else 0.0
    sole = mine[mine[:, 1] < floor + 0.05 * body.height] if len(mine) else np.array([foot])
    ahead = max(float(sole[:, 2].max() - foot[2]), 0.02 * body.height)
    if name("Toe0") in rig.of:
        toe = rig.at[rig.of[name("Toe0")]]
    else:
        toe = foot + [0, 0, 0.62 * ahead]
        made.append(name("Toe0"))
    # The ball of the foot rests on the ground, as the clips have it.
    at[name("Toe0")] = np.array([toe[0], floor + 0.002, toe[2]])


def eyeballs(body, looks, head):
    """The middles of the two eyeballs out of the places that their materials have, or nothing. `looks` are the numbers of those."""
    pos, out = body.pos[np.unique(body.tris[np.isin(body.look, looks)])], []
    for _, side in SIDES:
        mine = pos[(pos[:, 0] - head[0]) * side > 0]
        if len(mine):
            lo, hi = mine.min(0), mine.max(0)
            out.append(np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2] - max(hi[0] - lo[0], hi[1] - lo[1]) / 2]))
    return out if len(out) == 2 else []


def face_places(body, rig, std, at, looks):
    """The bones of the face, for a head as large as that of the body. `looks` are the materials of its eyes."""
    top = body.pos[np.isin(body.on[:, 0], rig.below(rig.of["Head"])) & (body.much[:, 0] > 0.5)]
    chin_to_top = (top[:, 1].max() if len(top) else body.height) - at["Head"][1]
    size = np.clip(chin_to_top / (1.78 - std["Head"][1]), 0.4, 3.0)
    eyes = [rig.at[rig.of[f"{s}Eye"]] for s in "LR" if f"{s}Eye" in rig.of] or eyeballs(body, looks, at["Head"])
    beside_head = {b: (std[b] - std["Head"]) * size for b in std.names if "Head" in std.above(b)}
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
    """The turn of each standard bone in the pose of the model, and a line for each shoulder that is taken to be at rest there. Bones of the
    trunk are as in the figure at rest, since both stand upright. Those of limbs turn with them."""
    notes = []
    by = {b: np.eye(3) for b in std.names}
    way = lambda a, b: unit(std[b] - std[a])
    for s, side in SIDES:
        n = lambda b: f"{s} {b}"
        clavicle = arc(way(n("Clavicle"), n("UpperArm")), at[n("UpperArm")] - at[n("Clavicle")])
        off = np.degrees(np.arccos(np.clip((np.trace(clavicle) - 1) / 2, -1, 1)))
        # Where the inner end of a clavicle is differs between rigs, and from there on that turns it more than a T-pose does.
        if off < MOST_RAISED:
            by[n("Clavicle")] = clavicle
        else:
            notes.append(f"{'left' if s == 'L' else 'right'}Shoulder lies {off:.0f} degrees off the way of a standard one. From {MOST_RAISED} on it is taken to be at rest there, and below that to be raised by as much")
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
    return np.array([by[b] @ std.turns[i] for i, b in enumerate(std.names)]), notes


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
    """How a hand is turned: as its knuckles lie, with two or more of them, along the one that it has or to where it points, or as the forearm
    when that would bend it far."""
    have = [f"{s} Finger{k}" for k in (1, 2, 3, 4) if f"{s} Finger{k}" in rig.of]
    frame = hand_frame({b: at[b] for b in [*have, f"{s} Hand"]}, s)
    if frame is not None:
        return frame @ hand_frame({b: std[b] for b in [*have, f"{s} Hand"]}, s).T
    mine = have or [f"{s} Finger{k}" for k in (1, 2, 3, 4)]
    usual, points = forearm @ unit(np.mean([std[b] for b in mine], 0) - std[f"{s} Hand"]), unit(at[have[0]] - at[f"{s} Hand"]) if have else at[f"{s} fingers"][2]
    return forearm if points is None or points @ usual < np.cos(np.radians(MOST_BENT)) else arc(usual, points) @ forearm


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
    """How much each standard bone moves each vertex."""
    out = np.zeros((len(body.pos), len(std.names)), np.float32)
    add = lambda bone, w: np.add(out[:, std.index[bone]], w, out=out[:, std.index[bone]])
    long = at["Neck"][1] - at["Pelvis"][1]
    line = [at["Pelvis"], *[at[b] for b in TRUNK], at["Neck"]]
    for n in np.flatnonzero(np.bincount(body.on.ravel(), body.much.ravel(), len(rig.names)) > 0):
        w = np.sum(np.where(body.on == n, body.much, 0), 1)
        has = w > 0

        def divided(bones, points, soft):
            shares = divide(body.pos[has], points, soft)
            for c, b in enumerate(bones):
                part = np.zeros(len(w))
                part[has] = shares[:, c] * w[has]
                add(b, part)

        bone = rig.holder(n)
        if bone in TRUNK and len(rig.spine) < 3:
            # Fewer bones than the three of the standard stand for all of them: each vertex goes by how high it is.
            i = rig.spine.index(rig.of[bone])
            low = rig.at[rig.spine[i]][1] if i > 0 else -np.inf
            high = rig.at[rig.spine[i + 1]][1] if i + 1 < len(rig.spine) else np.inf
            inside = [k for k, b in enumerate(TRUNK) if at[b][1] < high - 0.02 * long and line[k + 2][1] > low + 0.02 * long]
            if not inside:
                middle = (max(low, at["Pelvis"][1]) + min(high, at["Neck"][1])) / 2
                inside = [int(np.argmin([abs((line[k + 1][1] + line[k + 2][1]) / 2 - middle) for k in range(3)]))]
            divided([TRUNK[k] for k in inside], [line[inside[0] + 1], *[line[k + 2] for k in inside]], 0.12 * long)
        elif bone == "Head" and "Neck" in made:
            # A head without a neck bone carries the neck too.
            over = smoothstep(at["Neck"][1] - 0.02 * long, at["Head"][1] + 0.04 * long, body.pos[:, 1])
            add("Neck", w * (1 - over))
            add("Head", w * over)
        elif bone[2:] == "Foot" and f"{bone[0]} Toe0" in made:
            # A foot in one piece bends where the ball of a foot is.
            foot, toe = at[bone], at[f"{bone[0]} Toe0"]
            divided([bone, f"{bone[0]} Toe0"], [foot, toe, toe * 2 - foot], 0.16 * np.linalg.norm(toe - foot))
        else:
            add(bone, w)
    return out / np.maximum(out.sum(1, keepdims=True), 1e-9)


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


def hang(model, told, folder, height=None):
    """Hangs a model that says what its bones are on the standard skeleton. `notes` of what comes out has a line for each thing in its pose
    that nobody says."""
    rig = told.rig
    body = worn(model, rig)
    set_up(body, rig, height)
    std = Standard(folder, CLIPS[told.person])
    at, made = places(body, rig, std, [k for k, m in told.matter.items() if m.word == "eyes"])
    turned, notes = turns(at, std, rig)
    out = Fitted(body, std, at, turned, carried(body, rig, std, at, made))
    out.notes = notes
    return out
