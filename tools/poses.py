"""Makes clips for people in a scene out of the clips of assets/people: it leans someone until their head is at a given
place, turns their face, and puts hands and feet where they belong.

Places are in the world, in meters. Someone's heading is clockwise from -z. A clip keeps the small movements of the one it
is made from, while what it holds on to stays in place.
"""
import json

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

import clip_says
from pack import Gltf
from people_labels import Refused

# The seat below the middle of a figure in the clips that sit, as in pkg/people/actor.blood.
SEATS = {"woman": 0.455, "man": 0.442}
# Every so many moments of the clip are kept.
STEP = 6
TYPES = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def dot(a, b):
    return np.sum(a * b, axis=-1, keepdims=True)


def arc(a, b):
    """The shortest turns from some ways to others."""
    a, b = np.broadcast_arrays(unit(a), unit(b))
    axis = np.cross(a, b)
    s = np.linalg.norm(axis, axis=-1, keepdims=True)
    return Rotation.from_rotvec(axis / np.maximum(s, 1e-9) * np.arctan2(s, dot(a, b)))


class Clip:
    def __init__(self, path):
        g = json.loads(path.read_text())
        data = path.with_suffix(".bin").read_bytes()

        def read(i):
            a = g["accessors"][i]
            v = g["bufferViews"][a["bufferView"]]
            n = TYPES[a["type"]]
            return np.frombuffer(data, np.float32, a["count"] * n, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, n).astype(float)

        self.nodes = g["nodes"]
        self.names = [n["name"] for n in self.nodes]
        self.parents = [-1] * len(self.nodes)
        for i, n in enumerate(self.nodes):
            for c in n.get("children", []):
                self.parents[c] = i
        x = g["animations"][0]
        self.said = x.get("extras", {})
        if missing := [k for k in ("for", "does", "speed", "loops") if k not in self.said]:
            raise Refused(f"The clip {path} does not say {', '.join(missing)}. Make it again with tools/people.py")
        self.times = read(x["samplers"][0]["input"])[:, 0]
        self.move = np.zeros((len(self.times), len(self.nodes), 3))
        self.turn = np.zeros((len(self.times), len(self.nodes), 4))
        for c in x["channels"]:
            out = read(x["samplers"][c["sampler"]]["output"])
            (self.move if c["target"]["path"] == "translation" else self.turn)[:, c["target"]["node"]] = out


class Body:
    """Moments of a clip, whose bones can be turned in the space of the figure. A place is a row for each moment."""

    def __init__(self, clip, keys):
        self.clip = clip
        self.move = clip.move[keys].transpose(1, 0, 2).copy()
        self.local = [Rotation.from_quat(q) for q in clip.turn[keys].transpose(1, 0, 2)]
        self.index = {n: i for i, n in enumerate(clip.names)}
        self.at, self.turns = np.zeros_like(self.move), [None] * len(clip.names)
        self.place(0)

    def place(self, first):
        """Finds where a bone and those below it are. Children come after their parents."""
        moved = {first}
        for i in range(first, len(self.local)):
            p = self.clip.parents[i]
            if i != first and p not in moved:
                continue
            moved.add(i)
            self.at[i] = self.move[i] if p < 0 else self.at[p] + self.turns[p].apply(self.move[i])
            self.turns[i] = self.local[i] if p < 0 else self.turns[p] * self.local[i]

    def __getitem__(self, name):
        return self.at[self.index[name]]

    def facing(self, name):
        return self.turns[self.index[name]]

    def shift(self, by):
        self.move[0] += by
        self.place(0)

    def rotate(self, name, r, hold=()):
        """Turns a bone in the space of the figure. Bones in `hold` stay as they are."""
        kept = [(self.index[h], self.at[self.index[h]].copy(), self.turns[self.index[h]]) for h in hold]
        i = self.index[name]
        self.local[i] = self.turns[self.clip.parents[i]].inv() * r * self.turns[i]
        self.place(i)
        for j, at, turn in kept:
            p = self.clip.parents[j]
            self.move[j] = self.turns[p].inv().apply(at - self.at[p])
            self.local[j] = self.turns[p].inv() * turn
            self.place(j)

    def reach(self, names, target, hint):
        """Bends a limb of two bones so that its end is at `target` and its middle points to `hint`."""
        a, b, c = (self[n].copy() for n in names)
        l1, l2 = np.linalg.norm(b - a, axis=1, keepdims=True), np.linalg.norm(c - b, axis=1, keepdims=True)
        way = np.asarray(target, float) - a
        d = np.clip(np.linalg.norm(way, axis=1, keepdims=True), np.abs(l1 - l2) + 0.01, (l1 + l2) * 0.998)
        way = unit(way)
        out = np.asarray(hint, float) - a
        out = unit(out - way * dot(out, way))
        cos = np.clip((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1)
        middle = a + way * l1 * cos + out * l1 * np.sqrt(1 - cos * cos)
        self.rotate(names[0], arc(b - a, middle - a))
        self.rotate(names[1], arc(self[names[2]] - self[names[1]], a + way * d - self[names[1]]))

    def palm(self, side):
        """Where the fingers of a hand point, and what its palm faces."""
        fingers = unit(self[f"{side} Finger2"] - self[f"{side} Hand"])
        across = self[f"{side} Finger1"] - self[f"{side} Finger4"]
        return fingers, unit(np.cross(fingers, across) if side == "L" else np.cross(across, fingers))

    def aim_hand(self, side, fingers, palm):
        f0, p0 = self.palm(side)
        f1 = np.broadcast_to(unit(fingers), f0.shape)
        p1 = unit(palm - f1 * dot(np.asarray(palm, float), f1))
        m0, m1 = np.stack([f0, p0, np.cross(f0, p0)], 2), np.stack([f1, p1, np.cross(f1, p1)], 2)
        self.rotate(f"{side} Hand", Rotation.from_matrix(m1 @ m0.transpose(0, 2, 1)))

    def curl(self, side, degrees, thumb=0.0):
        """Bends the fingers towards the palm."""
        axis = np.cross(*self.palm(side))
        for f in (1, 2, 3, 4):
            for joint in ("", "1", "2"):
                self.rotate(f"{side} Finger{f}{joint}", Rotation.from_rotvec(axis * np.radians(degrees)))
        if thumb:
            self.rotate(f"{side} Finger01", Rotation.from_rotvec(axis * np.radians(thumb)))


def to_rig(pose):
    """The way from the world to the space of the figure."""
    turn = Rotation.from_rotvec([0, np.pi - np.radians(pose["heading"]), 0])
    down = pose["seat"] - SEATS[pose["for"]] if pose["seat"] > 0 else 0.0
    at = np.array([pose["at"][0], down, pose["at"][1]])
    return (lambda q: turn.inv().apply(np.asarray(q, float) - at)), (lambda d: turn.inv().apply(np.asarray(d, float))), (lambda q: turn.apply(q) + at)


SPINE = (("Spine", 0.4), ("Spine1", 0.3), ("Spine2", 0.3))
# From the start of the bone of the head to the middle between the ears, along the bone and to the front.
HEAD = np.array([0.10, 0.015, 0.0])


def bend(body, forward, side, slump, twist):
    """`slump` rounds the back: the hips tip backwards and the chest forwards."""
    body.rotate("Pelvis", Rotation.from_rotvec([-np.radians(slump), 0, 0]), ("L Thigh", "R Thigh"))
    body.rotate("Spine1", Rotation.from_rotvec([np.radians(slump), 0, 0]))
    body.rotate("Spine2", Rotation.from_rotvec([np.radians(slump), 0, 0]))
    for name, part in SPINE:
        r = Rotation.from_rotvec([0, np.radians(twist) * part, 0]) * Rotation.from_rotvec([np.radians(forward) * part, 0, np.radians(side) * part])
        body.rotate(name, r, ("L Thigh", "R Thigh") if name == "Spine" else ())


def head_at(body):
    return body["Head"] + body.facing("Head").apply(HEAD)


def start(clip, keys, rise):
    """Moments of a clip with the hips above the place where someone is, higher by `rise`."""
    body = Body(clip, keys)
    body.shift(-body["Pelvis"].mean(0) * [1, 0, 1] + [0, rise, 0])
    return body


# Where a face looks, in the space of its bone, which leans back a little in a head that is upright.
FACE = unit(np.array([0.155, 0.988, 0.0]))


def look(body, goal, tilt):
    """Turns the head to a place, upright but for its own tilt."""
    # The neck moves the head, so it takes a few turns until the face points at the place.
    for name, part in (("Neck", 0.45), ("Head", 1.0)) * 3:
        body.rotate(name, Rotation.from_rotvec(arc(body.facing("Head").apply(FACE), unit(goal - head_at(body))).as_rotvec() * part))
    now, up = body.facing("Head").apply(FACE), body.facing("Head").apply([FACE[1], -FACE[0], 0])
    level = unit([0, 1, 0] - now * now[:, 1:2])
    roll = np.arctan2(dot(np.cross(up, level), now), dot(up, level))
    body.rotate("Head", Rotation.from_rotvec(now * (roll * 0.8 + np.radians(tilt))))


def shape(clip, keys, pose, lengths=None):
    """`lengths` makes bones longer by a factor, by their names."""
    for name, by in (lengths or {}).items():
        clip.move[:, clip.names.index(name)] *= by
    point, way, _ = to_rig(pose)
    lean, rise = np.zeros(3), pose.get("rise", 0.0)

    def upper(body, lean):
        bend(body, *lean, pose.get("twist", 0.0))
        if "look" in pose:
            look(body, point(pose["look"]), pose.get("tilt", 0.0))
        return body

    if "head" in pose:
        goal = point(pose["head"])

        def miss(x):
            b = upper(start(clip, [int(np.argmin(np.abs(clip.times - pose["time"])))], rise), x)
            return np.concatenate([head_at(b)[0] - goal, x * [0.0002, 0.0004, 0.0008]])

        found = [least_squares(miss, x, bounds=([-25, -35, 0], [75, 35, 40])) for x in ([10, 0, 5], [35, 0, 30], [55, 10, 5])]
        lean = min(found, key=lambda f: f.cost).x
    body = upper(start(clip, keys, rise), lean)
    for side, up in (("L", 1), ("R", -1)):
        body.rotate(f"{side} Clavicle", Rotation.from_rotvec([0, 0, np.radians(pose.get("shrug", 0.0)) * up]))
    for side, key in (("L", "left"), ("R", "right")):
        hand = pose.get(key)
        if hand:
            body.reach([f"{side} UpperArm", f"{side} Forearm", f"{side} Hand"], point(hand["at"]), point(hand["elbow"]))
            if "fingers" in hand:
                body.aim_hand(side, way(hand["fingers"]), way(hand["palm"]))
                body.curl(side, hand["curl"], hand.get("thumb", 0.0))
        foot = pose.get(key + "_foot")
        if foot:
            was, toes = body.facing(f"{side} Foot"), body[f"{side} Toe0"] - body[f"{side} Foot"]
            body.reach([f"{side} Thigh", f"{side} Calf", f"{side} Foot"], point(foot["at"]), point(foot["knee"]))
            body.rotate(f"{side} Foot", arc(toes, way(foot["toes"])) * was * body.facing(f"{side} Foot").inv())
    return body, lean


def save(clip, times, body, out, ball, speed=0.0, ground=0.0):
    """Writes the moments `times` of a body as a clip like the one that it was made from. `ball` is how high the joints of the toes are when
    this body stands, and `ground` how high the floor is on which it sits or stands."""
    g = Gltf("tools/poses.py")
    g.g["nodes"] = [{k: v for k, v in n.items() if k != "mesh"} for n in clip.nodes]
    at = g.floats(times, "SCALAR", {"min": [0.0], "max": [float(times[-1])]})
    channels, samplers = [], []
    for i in range(len(clip.nodes)):
        turn = body.local[i].as_quat()
        for k in range(1, len(turn)):
            if turn[k] @ turn[k - 1] < 0:
                turn[k] = -turn[k]
        for path, a, kind in (("translation", body.move[i], "VEC3"), ("rotation", turn, "VEC4")):
            samplers.append({"input": at, "output": g.floats(a, kind)})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": i, "path": path}})
    said, sides = clip.said, lambda bone: np.stack([body[f"{s} {bone}"] for s in "LR"], 1) - [0, ground, 0]
    on = clip_says.contacts(sides("Toe0"), body["Root"], ball, times, speed, said["loops"])
    lead = clip_says.lead(sides("Foot"), times) if speed > 0 else None
    extras = clip_says.extras(said["for"], said["does"], speed, said["loops"], float(np.float32(times[-1])), on, lead, speaks=said.get("speaks"))
    g.g["animations"] = [{"name": out.stem, "channels": channels, "samplers": samplers, "extras": extras}]
    g.g["scenes"], g.g["scene"] = [{"nodes": [0]}], 0
    out.parent.mkdir(parents=True, exist_ok=True)
    g.save(out)


def make(pose, clips, out, ball, lengths=None):
    """Writes the clip of a pose, and returns places of the moment `time`, for which its head is where it should be. `ball` is as in `save`."""
    clip = Clip(clips / f"{pose['base']}.gltf")
    body, lean = shape(clip, np.arange(0, len(clip.times), STEP), pose, lengths)
    times = np.linspace(0, clip.times[-1], body.at.shape[1])
    save(clip, times, body, out, ball, ground=to_rig(pose)[0]([pose["at"][0], 0, pose["at"][1]])[1])
    _, _, back = to_rig(pose)
    head = body.facing("Head")
    k = int(np.argmin(np.abs(times - pose["time"])))
    places = {n: body[n][k] for n in body.index} | {"top": (body["Head"] + head.apply([0.22, 0, 0]))[k], "nose": (body["Head"] + head.apply([0.07, 0.13, 0]))[k], "middle": head_at(body)[k]}
    return {n: back(p) for n, p in places.items()}, lean
