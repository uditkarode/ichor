"""Reads the motion of a person from FBX, glTF, VRM or BVH, and gives it to the standard skeleton that all clips have."""
import re

import numpy as np
from scipy.spatial.transform import Rotation

import figure_bones
import figure_fit
import figure_read
from figure_read import Refused

FPS = 30
UPS = [np.array(x, float) for x in ((0, 1, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0), (1, 0, 0), (-1, 0, 0))]
KINDS = (".fbx", ".glb", ".gltf", ".vrm", ".bvh")
# Meters: a foot, a hand or a knee this near its lowest place is on the ground, when it moves slower than that in a second.
ON_GROUND, STANDS = 0.03, 0.35
MOST_SECONDS = 120.0


class Motion:
    """The nodes of a file with their places at rest, and what moves them. `clips` has the seconds between which each of them goes on,
    and `at(name, times)` gives the matrices of all nodes beside their parents, for each time."""

    def __init__(self, path):
        self.path, self.names, self.parents, self.rest, self.used, self.clips, self.aims, self.humanoid = path, [], [], [], set(), {}, {}, {}

    def order(self):
        done, out = set(), []
        while len(out) < len(self.names):
            more = [i for i, p in enumerate(self.parents) if i not in done and (p is None or p in done)]
            if not more:
                raise Refused("the bones of this file hang on each other in a circle")
            out += more
            done |= set(more)
        return out

    def world(self, local):
        """Where all nodes are, from where they are beside their parents."""
        out = np.zeros_like(local)
        for i in self.order():
            p = self.parents[i]
            out[..., i, :, :] = local[..., i, :, :] if p is None else out[..., p, :, :] @ local[..., i, :, :]
        return out


def matrices(move, turn, size):
    out = np.zeros((*move.shape[:-1], 4, 4))
    out[..., :3, :3] = Rotation.from_quat(turn.reshape(-1, 4)).as_matrix().reshape(*turn.shape[:-1], 3, 3) * size[..., None, :]
    out[..., :3, 3], out[..., 3, 3] = move, 1
    return out


def between(keys, values, times, how="LINEAR"):
    """The values of a curve at some times. Turns take the short way."""
    values = values.astype(float)
    if how == "CUBICSPLINE":
        values = values.reshape(len(keys), 3, -1)[:, 1]
    if values.shape[1] == 4:
        values = values.copy()
        flips = np.concatenate([[1.0], np.cumprod(np.where(np.sum(values[1:] * values[:-1], 1) < 0, -1.0, 1.0))])
        values = values * flips[:, None]
    k = np.clip(np.searchsorted(keys, times, "right") - 1, 0, max(len(keys) - 2, 0))
    n = np.minimum(k + 1, len(keys) - 1)
    span = np.maximum(keys[n] - keys[k], 1e-9)
    part = np.zeros(len(times)) if how == "STEP" else np.clip((times - keys[k]) / span, 0, 1)
    return values[k] * (1 - part[:, None]) + values[n] * part[:, None]


def from_gltf(path):
    f, out = figure_read.GltfFile(path), Motion(path)
    g = f.g
    nodes = g.get("nodes", [])
    out.parents = [None] * len(nodes)
    rest = []
    for i, n in enumerate(nodes):
        out.names.append(str(n.get("name") or f"node_{i}"))
        for c in n.get("children", []):
            out.parents[c] = i
        if "matrix" in n:
            m = np.array(n["matrix"], float).reshape(4, 4).T
            size = np.linalg.norm(m[:3, :3], axis=0)
            rest.append((m[:3, 3], Rotation.from_matrix(m[:3, :3] / size).as_quat(), size))
        else:
            rest.append((np.array(n.get("translation", [0, 0, 0]), float), np.array(n.get("rotation", [0, 0, 0, 1]), float), np.array(n.get("scale", [1, 1, 1]), float)))
    move, turn, size = (np.array([r[k] for r in rest]).reshape(len(nodes), -1) for k in range(3))
    out.rest = matrices(move, turn, size)
    out.used = {j for s in g.get("skins", []) for j in s["joints"]}
    own = {}
    for i, a in enumerate(g.get("animations", [])):
        channels = [c for c in a["channels"] if "node" in c["target"] and c["target"]["path"] in ("translation", "rotation", "scale")]
        name = str(a.get("name") or f"clip_{i}")
        if not channels:
            continue
        ends = [f.numbers(a["samplers"][c["sampler"]]["input"])[[0, -1], 0] for c in channels]
        own[name] = (a, channels)
        out.clips[name] = (float(min(e[0] for e in ends)), float(max(e[1] for e in ends)))

    def at(name, times):
        a, channels = own[name]
        m, t, s = (np.repeat(x[None], len(times), 0) for x in (move, turn, size))
        for c in channels:
            x = a["samplers"][c["sampler"]]
            v = between(f.numbers(x["input"])[:, 0].astype(float), f.numbers(x["output"]), times, x.get("interpolation", "LINEAR"))
            {"translation": m, "rotation": t, "scale": s}[c["target"]["path"]][:, c["target"]["node"]] = v
        return matrices(m, t, s)

    out.at = at
    return out


def from_fbx(path):
    import ufbx

    try:
        scene = ufbx.load_file(str(path), target_axes=ufbx.axes_right_handed_y_up, target_unit_meters=1.0, space_conversion=ufbx.SpaceConversion.MODIFY_GEOMETRY)
    except Exception as e:  # noqa: BLE001 - ufbx raises its own kinds
        raise Refused(f"{path.name} can't be read: {e}") from None
    out = Motion(path)
    index = {n.typed_id: i for i, n in enumerate(scene.nodes)}
    out.names = [n.name or f"node_{i}" for i, n in enumerate(scene.nodes)]
    out.parents = [index[n.parent.typed_id] if n.parent is not None else None for n in scene.nodes]
    out.rest = np.array([figure_read.matrix(n.node_to_parent) for n in scene.nodes])
    out.used = {index[c.bone_node.typed_id] for m in scene.meshes for s in m.skin_deformers for c in s.clusters if c.bone_node is not None}
    stacks = {s.name or f"clip_{i}": s for i, s in enumerate(scene.anim_stacks)}
    out.clips = {n: (s.time_begin, s.time_end) for n, s in stacks.items() if s.time_end > s.time_begin}

    def at(name, times):
        m, t, s = np.zeros((len(times), len(scene.nodes), 3)), np.zeros((len(times), len(scene.nodes), 4)), np.ones((len(times), len(scene.nodes), 3))
        for i, n in enumerate(scene.nodes):
            for k, time in enumerate(times):
                x = ufbx.evaluate_transform(stacks[name].anim, n, float(time))
                m[k, i], t[k, i], s[k, i] = (x.translation.x, x.translation.y, x.translation.z), (x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w), (x.scale.x, x.scale.y, x.scale.z)
        return matrices(m, t, s)

    out.at = at
    return out


def from_bvh(path):
    """A BVH file: bones with their places beside each other, and for each moment the turns of all of them in degrees."""
    out = Motion(path)
    words = iter(path.read_text(errors="replace").split())
    offsets, channels, way = [], [], []
    try:
        for w in words:
            if w in ("ROOT", "JOINT", "End"):
                name = next(words)
                out.names.append(f"{out.names[way[-1]]}_end" if w == "End" else name)
                out.parents.append(way[-1] if way else None)
                offsets.append(np.zeros(3))
                channels.append([])
            elif w == "{":
                way.append(len(out.names) - 1)
            elif w == "}":
                way.pop()
            elif w == "OFFSET":
                offsets[way[-1]] = np.array([float(next(words)) for _ in range(3)])
            elif w == "CHANNELS":
                channels[way[-1]] = [next(words) for _ in range(int(next(words)))]
            elif w == "MOTION":
                break
        next(words)
        count = int(next(words))
        next(words)
        next(words)
        step = float(next(words))
        width = sum(map(len, channels))
        data = np.array([float(x) for x in words])
        data = data[: len(data) // width * width].reshape(-1, width)
        count = min(count, len(data))
    except (StopIteration, ValueError, IndexError, ZeroDivisionError) as e:
        raise Refused(f"{path.name} is damaged, or it is no BVH file: {type(e).__name__} {e}") from None
    if count < 2:
        raise Refused(f"{path.name} has no motion in it")
    offsets = np.array(offsets)
    still = np.tile([0.0, 0.0, 0.0, 1.0], (len(offsets), 1))
    out.rest = matrices(offsets, still, np.ones_like(offsets))
    out.clips = {path.stem: (0.0, (count - 1) * step)}

    def at(name, times):
        pick = np.clip(np.round(times / step).astype(int), 0, count - 1)
        m, t, first = np.repeat(offsets[None], len(times), 0), np.repeat(still[None], len(times), 0), 0
        for i, own in enumerate(channels):
            v = data[pick, first : first + len(own)]
            first += len(own)
            turns = [k for k, c in enumerate(own) if c.endswith("rotation")]
            for k, c in enumerate(own):
                if c.endswith("position"):
                    m[:, i, "XYZ".index(c[0].upper())] = v[:, k]
            if turns:
                t[:, i] = Rotation.from_euler("".join(own[k][0].upper() for k in turns), v[:, turns], degrees=True).as_quat().reshape(-1, 4)
        return matrices(m, t, np.ones_like(m))

    out.at = at
    return out


def read(path):
    kind = path.suffix.lower()
    if kind not in KINDS:
        raise Refused(f"{path.name} is no file with motion that can be read", KINDS)
    out = from_bvh(path) if kind == ".bvh" else from_fbx(path) if kind == ".fbx" else from_gltf(path)
    if not out.clips:
        raise Refused(f"{path.name} has no animation in it")
    return out


# --- From one skeleton to the other


def flat_turns(m):
    """The turns in matrices, without their sizes. A mirrored one counts as the turn that is left without the mirror."""
    r = m[..., :3, :3] / np.maximum(np.linalg.norm(m[..., :3, :3], axis=-2, keepdims=True), 1e-12)
    return np.where(np.linalg.det(r)[..., None, None] < 0, -r, r)


def stands(places, rig):
    """How far a pose is from someone who stands straight, from 0 on."""
    at = lambda b: places[rig.of[b]]
    ends = [b if f"L {b}" in rig.of and f"R {b}" in rig.of else None for b in ("Foot", "Calf")]
    foot = next((b for b in ends if b), "Thigh")
    unit = figure_fit.unit
    trunk = unit((at("L UpperArm") + at("R UpperArm") - at("L Thigh") - at("R Thigh")) / 2)
    out = 0.0
    for s in "LR":
        out += np.arccos(np.clip(unit(at(f"{s} Thigh") - at(f"{s} {foot}")) @ trunk, -1, 1))
        if f"{s} Calf" in rig.of and f"{s} Foot" in rig.of:
            out += np.arccos(np.clip(unit(at(f"{s} Calf") - at(f"{s} Thigh")) @ unit(at(f"{s} Foot") - at(f"{s} Calf")), -1, 1))
    return out


def shape_of(places):
    """A body with a point for each node, so that bones can be told by where they are."""
    b = figure_fit.Body()
    n = len(places)
    b.pos, b.nor, b.tris, b.morphs = places.copy(), np.zeros((n, 3)), np.zeros((0, 3), int), []
    b.on, b.much = np.arange(n)[:, None], np.ones((n, 1))
    return b


class Source:
    """A file with motion whose bones are known: how the standard skeleton is turned in the pose that it is measured in."""

    def __init__(self, motion, sample):
        self.motion = motion
        used = motion.used or set(range(len(motion.names)))
        rest = motion.world(motion.rest)
        self.rig, self.pose, self.of_motion = self.known(rest, used), rest, False
        # Files of motion capture often have bones at rest that lie in a heap. Their straightest moment tells more.
        if self.rig is None or stands(rest[:, :3, 3], self.rig) > 1.2:
            moments = motion.world(sample)
            first = self.rig or next((r for r in (self.known(moments[k], used) for k in np.linspace(0, len(moments) - 1, 7).astype(int)) if r), None)
            if first is None:
                figure_bones.recognise(motion, rest[:, :3, 3], shape_of(rest[:, :3, 3]), used, UPS, motion.path.name)
            best = min(range(len(moments)), key=lambda k: stands(moments[k][:, :3, 3], first))
            self.pose, self.of_motion = moments[best], True
            self.rig = self.known(self.pose, used) or first

    def known(self, world, used):
        at = world[:, :3, 3]
        try:
            return figure_bones.recognise(self.motion, at.copy(), shape_of(at), used, UPS, self.motion.path.name)
        except Refused:
            return None

    def on(self, std):
        """What it takes to move `std`: the turns of its bones in the pose that was measured, the ways of the file that are left, up
        and ahead of the trunk then, and the turn from there to the ground."""
        rig, body = self.rig, shape_of(self.pose[:, :3, 3])
        rig.at = self.pose[:, :3, 3].copy()
        if self.of_motion:
            ways = trunk_ways(rig)
        else:
            ways, _ = figure_fit.upright(rig, body)
        figure_fit.set_up(body, rig, ways, None)
        at, _ = figure_fit.places(body, rig, std)
        turns = figure_fit.turns(at, std, rig)
        if not self.of_motion:
            return ways, turns, np.eye(3)
        # Feet are flat in a pose at rest. In a moment of a motion they are as the leg has them.
        for s in "LR":
            foot, toe = f"{s} Foot", f"{s} Toe0"
            if foot in rig.of and toe in rig.of:
                calf = turns[std.index[f"{s} Calf"]] @ std.turns[std.index[f"{s} Calf"]].T
                by = figure_fit.arc(calf @ (std[toe] - std[foot]), rig.at[rig.of[toe]] - rig.at[rig.of[foot]]) @ calf
                for b in (foot, toe):
                    turns[std.index[b]] = by @ std.turns[std.index[b]]
        # The files have y up.
        up = np.array([0.0, 1.0, 0.0])
        ahead = ways[2] if abs(ways[2] @ up) < 0.7 else ways[1]
        ahead = figure_fit.unit(ahead - up * (ahead @ up))
        return ways, turns, np.stack([np.cross(up, ahead), up, ahead]) @ ways.T


def trunk_ways(rig):
    """Left, up and ahead of the trunk of a rig, as rows."""
    at = lambda b: rig.at[rig.of[b]]
    up = figure_fit.unit(at("L UpperArm") + at("R UpperArm") - at("L Thigh") - at("R Thigh"))
    left = at("L Thigh") - at("R Thigh") + at("L UpperArm") - at("R UpperArm")
    left = figure_fit.unit(left - up * (left @ up))
    return np.stack([left, up, np.cross(left, up)])


def nodes_for(rig, std):
    """For each standard bone the nodes that it turns with, and how much of the second one."""
    of, line = rig.of, [rig.of["Pelvis"], *rig.spine]
    middle = (len(line) - 1) / 2
    top = line[-1]
    neck = of.get("Neck", of.get("Head", top))
    out = {"Root": (line[0], line[0], 0.0), "Pelvis": (line[0], line[0], 0.0), "Spine": (line[0], line[0], 0.0), "Spine2": (top, top, 0.0)}
    out["Spine1"] = (line[int(middle)], line[min(int(middle) + 1, len(line) - 1)], middle - int(middle))
    out["Neck"], out["Head"] = (neck, neck, 0.0), (of.get("Head", neck),) * 2 + (0.0,)
    for s in "LR":
        last = top
        for b in ("Clavicle", "UpperArm", "Forearm", "Hand"):
            last = of.get(f"{s} {b}", last)
            out[f"{s} {b}"] = (last, last, 0.0)
        last = line[0]
        for b in ("Thigh", "Calf", "Foot", "Toe0"):
            last = of.get(f"{s} {b}", last)
            out[f"{s} {b}"] = (last, last, 0.0)
        for f in range(5):
            last = None
            for k in ("", "1", "2"):
                last = of.get(f"{s} Finger{f}{k}", last)
                if last is not None:
                    out[f"{s} Finger{f}{k}"] = (last, last, 0.0)
    return {b: x for b, x in out.items() if b in std.index}


def length(places, bones):
    return sum(np.linalg.norm(places[b] - places[a], axis=-1).mean() for a, b in zip(bones, bones[1:]))


def bent(a, b, c, to):
    """Where the joint in the middle of a limb is when its end goes to `to`. The joint keeps its side."""
    upper, lower = np.linalg.norm(b - a), np.linalg.norm(c - b)
    way = to - a
    far = np.clip(np.linalg.norm(way), abs(upper - lower) + 0.02, (upper + lower) * 0.998)
    way = figure_fit.unit(way)
    out = b - a
    out = figure_fit.unit(out - way * (out @ way))
    along = (upper**2 - lower**2 + far**2) / (2 * far)
    return a + way * along + out * np.sqrt(max(upper**2 - along**2, 0.0)), a + way * far


class Moved:
    """The motion on the standard skeleton: places of the root, and the turn of each bone in the space of the figure."""


def give(source, local, std, fingers):
    """Gives a motion to the standard skeleton. `local` are the matrices of the nodes for each moment, and `fingers` the pose of the
    fingers for models without them."""
    ways, still, ground = source.on(std)
    rig = source.rig
    world = source.motion.world(local)
    turns, before = flat_turns(world), flat_turns(source.pose)
    places = world[..., :3, 3] @ ways.T
    by = np.einsum("ab,fnbc,ndc,ed->fnae", ways, turns, before, ways)
    count = len(world)
    out = Moved()
    out.turn = np.repeat(std.turns[None], count, 0)
    nodes = nodes_for(rig, std)
    for b, (first, second, part) in nodes.items():
        d = by[:, first]
        if part > 0:
            step = Rotation.from_matrix(np.einsum("fab,fcb->fac", by[:, second], d)).as_rotvec() * part
            d = np.einsum("fab,fbc->fac", Rotation.from_rotvec(step).as_matrix(), d)
        out.turn[:, std.index[b]] = d @ still[std.index[b]]
    # What the file does not move keeps its place beside the bone that it hangs on.
    for i, b in enumerate(std.names):
        if b not in nodes and std.parents[i] >= 0:
            out.turn[:, i] = out.turn[:, std.parents[i]] @ (fingers[i] if "Finger" in b else std.local[i])
    # The legs tell how large the steps are.
    node = lambda b: places[:, rig.of[b]]
    legs = [b for b in ("Thigh", "Calf", "Foot") if f"L {b}" in rig.of and f"R {b}" in rig.of]
    own = np.mean([length(places.transpose(1, 0, 2), [rig.of[f"{s} {b}"] for b in legs]) for s in "LR"])
    size = np.mean([length(std.at, [std.index[f"{s} {b}"] for b in legs]) for s in "LR"]) / own
    hips = (node("L Thigh") + node("R Thigh")) / 2 * size
    out.root = np.zeros((count, 3))
    at = settle(std, out)
    out.root = hips - (at[:, std.index["L Thigh"]] + at[:, std.index["R Thigh"]]) / 2
    if all(f"{s} {b}" in rig.of for s in "LR" for b in ("Forearm", "Hand")):
        keep_hands(std, out, node, size)
    out.turn, out.root, out.size = np.einsum("ab,fnbc->fnac", ground, out.turn), out.root @ ground.T, size
    return out


def settle(std, m):
    """Where all bones are."""
    at = np.zeros((len(m.root), len(std.names), 3))
    for i, p in enumerate(std.parents):
        at[:, i] = m.root if p < 0 else at[:, p] + np.einsum("fab,b->fa", m.turn[:, p], std.beside[i])
    return at


def keep_hands(std, m, node, size):
    """Puts the hands as far from the shoulders, and from each other, as they are in the file, for an arm of another length."""
    at = settle(std, m)
    i = std.index
    arm = lambda s: [i[f"{s} UpperArm"], i[f"{s} Forearm"], i[f"{s} Hand"]]
    middle_own, middle = (node("L UpperArm") + node("R UpperArm")) / 2, (at[:, i["L UpperArm"]] + at[:, i["R UpperArm"]]) / 2
    for s in "LR":
        a, b, c = arm(s)
        long = np.linalg.norm(std.at[b] - std.at[a]) + np.linalg.norm(std.at[c] - std.at[b])
        own = np.linalg.norm(node(f"{s} Forearm")[0] - node(f"{s} UpperArm")[0]) + np.linalg.norm(node(f"{s} Hand")[0] - node(f"{s} Forearm")[0])
        goal = middle + (node(f"{s} Hand") - middle_own) * (long / own + size) / 2
        for k in range(len(at)):
            elbow, hand = bent(at[k, a], at[k, b], at[k, c], goal[k])
            m.turn[k, a] = figure_fit.arc(at[k, b] - at[k, a], elbow - at[k, a]) @ m.turn[k, a]
            m.turn[k, b] = figure_fit.arc(at[k, c] - at[k, b], hand - elbow) @ m.turn[k, b]


def ahead_of(std, m):
    """The way that the hips look, for each moment, along the ground."""
    i = std.index
    at = settle(std, m)
    left = at[:, i["L Thigh"]] - at[:, i["R Thigh"]]
    way = np.cross(left, [0.0, 1.0, 0.0])
    return way / np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-9)


def face_front(std, m, sure=False):
    """Turns the motion so that it goes on to +z, which is ahead, and begins in the middle. With `sure` the file has a pose at rest that
    looks ahead, so that hips which are turned aside, as in those who aim, stay so."""
    ahead = ahead_of(std, m).mean(0)
    if sure and ahead[2] > 0.25:
        ahead = np.array([0.0, 0.0, 1.0])
    gone = (m.root[-1] - m.root[0]) * [1, 0, 1]
    if np.linalg.norm(gone) > 0.6 and figure_fit.unit(gone) @ figure_fit.unit(ahead) > 0.8:
        ahead = gone
    q = Rotation.from_rotvec([0, -np.arctan2(ahead[0], ahead[2]), 0]).as_matrix()
    m.turn, m.root = np.einsum("ab,fnbc->fnac", q, m.turn), m.root @ q.T
    m.root -= m.root[0] * [1, 0, 1]


def on_ground(std, m, times, ball, stands=(0.0, 1.0)):
    """Puts the lowest place of the feet in a part of the clip where feet are that stand, and returns when each of them is on the ground and how far they
    slide then, in meters a second."""
    at, i = settle(std, m), std.index
    toes = np.stack([at[:, i[f"{s} Toe0"]] for s in "LR"], 1)
    ankles = np.stack([at[:, i[f"{s} Foot"]] for s in "LR"], 1)
    high = ball + (std["L Foot"][1] - std["L Toe0"][1])
    some = slice(int(stands[0] * (len(at) - 1)), int(stands[1] * (len(at) - 1)) + 1)
    low = min(np.percentile(toes[some, :, 1], 3) - ball, np.percentile(ankles[some, :, 1], 3) - high)
    m.root[:, 1] -= low
    dt = times[1] - times[0]
    out, speeds = {}, []
    for k, name in enumerate(("left_foot", "right_foot")):
        p = toes[:, k] - [0, low + ball, 0]
        v = np.gradient(p, dt, axis=0)
        near = (p[:, 1] < ON_GROUND) & (np.abs(v[:, 1]) < 0.5)
        out[name], speeds = near, [*speeds, *[v[j] for j in np.flatnonzero(near)]]
    return out, np.array(speeds).reshape(-1, 3)


def spans(near, times):
    """The seconds between which something is on the ground."""
    edges = np.flatnonzero(np.diff(np.concatenate([[0], near.astype(int), [0]])))
    return [[round(float(times[a] - times[0]), 2), round(float(times[b - 1] - times[0]), 2)] for a, b in zip(edges[::2], edges[1::2]) if b - a > 2]


def gap(std, m):
    """How far the last pose is from the first one, in meters, for each joint of arms, legs and head."""
    at = settle(std, m)
    at = at - m.root[:, None] * [1, 0, 1]
    use = [std.index[b] for b in ("Head", *[f"{s} {b}" for s in "LR" for b in ("Hand", "Forearm", "Foot", "Calf")])]
    return float(np.linalg.norm(at[-1, use] - at[0, use], axis=1).mean())


def close(m, frames):
    """Lets the end of a motion go over into its beginning."""
    n = min(frames, len(m.root) // 3)
    off = (m.root[-1] - m.root[0]) * [0, 1, 0]
    step = Rotation.from_matrix(np.einsum("nab,ncb->nac", m.turn[0], m.turn[-1])).as_rotvec()
    for j in range(n + 1):
        part = j / n
        part = part * part * (3 - 2 * part)
        k = len(m.root) - 1 - n + j
        m.root[k] = m.root[k] - off * part
        m.turn[k] = np.einsum("nab,nbc->nac", Rotation.from_rotvec(step * part).as_matrix(), m.turn[k])


def slug(name):
    """A plain name out of that of a clip."""
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", re.split(r"[|:]", name)[-1]).lower()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")[:40] or "clip"
