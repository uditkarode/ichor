"""Reads the motion of a person from a glTF or VRM file, and gives it to the standard skeleton that all clips have."""
import types

import numpy as np
from scipy.spatial.transform import Rotation

import figure_fit
import figure_read
from figure_read import Refused

FPS = 30
KINDS = (*figure_read.KINDS, ".vrma")
# Meters: a foot this near its lowest place is on the ground.
ON_GROUND = 0.03
MOST_SECONDS = 120.0
# Degrees that someone who gets on may go beside the way that they look.
ASIDE = 30


class Motion:
    """The nodes of a file with their places at rest, and what moves them. `clips` has the seconds between which each of them goes on,
    `extras` what the file says about it, and `at(name, times)` gives the matrices of all nodes beside their parents, for each time.
    `joints` are the nodes that move skin, `still` has the animations that move no bones, each with what it moves, and `left_out` a line for
    each kind of thing in the file that is not taken."""

    def __init__(self, path):
        self.path, self.names, self.parents, self.rest, self.joints, self.clips, self.extras, self.aims = path, [], [], [], set(), {}, {}, {}
        self.still, self.left_out = {}, []
        # What a body has beside them, as figure_told.py reads it.
        self.parts, self.looks, self.humanoid = [], [], {}

    def need(self, name, example=""):
        """Refuses a clip that the file does not have, or that moves no bones."""
        if name not in self.clips:
            why = f"the clip {name!r} of {self.path.name} moves {self.still[name]}" if name in self.still else f"{self.path.name} has no clip {name!r}"
            raise Refused(why, list(self.clips), example)

    def order(self):
        done, out = set(), []
        while len(out) < len(self.names):
            more = [i for i, p in enumerate(self.parents) if i not in done and (p is None or p in done)]
            if not more:
                raise Refused("the bones of this file hang on each other in a circle")
            out += more
            done |= set(more)
        return out

    def placed(self, local):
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


# What moves in a node, with how many numbers.
WIDE = {"translation": 3, "rotation": 4, "scale": 3}


def curve(f, sampler, target, nodes):
    """How one node moves: its `keys` in seconds, and its `values` at them."""
    out = types.SimpleNamespace(node=int(target["node"]), path=target["path"], how=sampler.get("interpolation", "LINEAR"))
    out.keys, out.values = f.numbers(sampler["input"])[:, 0].astype(float), f.numbers(sampler["output"])
    each = {"LINEAR": 1, "STEP": 1, "CUBICSPLINE": 3}[out.how]
    if not 0 <= out.node < nodes or len(out.keys) == 0 or out.values.shape != (len(out.keys) * each, WIDE[out.path]):
        raise ValueError("the numbers of a clip do not fit each other")
    if not np.isfinite(out.keys).all() or not np.isfinite(out.values).all() or (np.diff(out.keys) < 0).any():
        raise ValueError("a clip has moments or places that are none")
    # Between the two tangents of CUBICSPLINE is the value itself.
    if out.path == "rotation" and np.linalg.norm(out.values[each // 2 :: each], axis=1).min() < 1e-6:
        raise ValueError("a clip has turns that are none")
    return out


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
    out.joints = {int(j) for s in g.get("skins", []) for j in s["joints"]}
    if not np.isfinite(out.rest).all() or any(not 0 <= j < len(nodes) for j in out.joints):
        raise ValueError("its bones have no place")
    figure_read.says(out, g)
    if out.vrm == "0":
        # People in VRM 0 look along -z.
        about = np.array([p is None for p in out.parents])[:, None, None] * np.diag([-2.0, 0.0, -2.0, 0.0]) + np.eye(4)
        out.rest = about @ out.rest
    own = {}
    for i, a in enumerate(g.get("animations", [])):
        curves = [curve(f, a["samplers"][c["sampler"]], c["target"], len(nodes)) for c in a["channels"] if "node" in c["target"] and c["target"]["path"] in WIDE]
        name = str(a.get("name") or f"clip_{i}")
        shapes = any(c["target"].get("path") == "weights" for c in a["channels"])
        if not curves:
            out.still[name] = "blend shapes and no bones" if shapes else "no bones"
            f.leave("", "animation", name, f"They move {out.still[name]}")
            continue
        if shapes:
            f.leave("the blend shapes in", "animation", name, "A clip moves bones alone")
        own[name] = curves
        if name in out.clips:
            raise Refused(f"{path.name} has two clips with the name {name}. Give each its own")
        out.clips[name] = (float(min(c.keys[0] for c in curves)), float(max(c.keys[-1] for c in curves)))
        out.extras[name] = a["extras"] if isinstance(a.get("extras"), dict) else {}

    def at(name, times):
        m, t, s = (np.repeat(x[None], len(times), 0) for x in (move, turn, size))
        for c in own[name]:
            {"translation": m, "rotation": t, "scale": s}[c.path][:, c.node] = between(c.keys, c.values, times, c.how)
        return about @ matrices(m, t, s) if out.vrm == "0" else matrices(m, t, s)

    out.at, out.left_out = at, f.left_out()
    return out


def read(path):
    if path.suffix.lower() not in KINDS:
        raise Refused(f"{path.name} is no glTF, GLB or VRM file. {figure_read.EXPORT}", KINDS)
    if path.suffix.lower() != ".vrma":
        figure_read.need_gltf(path)
    elif not path.exists():
        raise Refused(f"there is no file {path}")
    try:
        out = from_gltf(path)
    except figure_read.DAMAGED as e:
        raise Refused(f"{path.name} is damaged, or it is no {path.suffix.lower()[1:]} file: {type(e).__name__} {e}") from None
    if not out.clips:
        raise Refused(f"{path.name} has no animation in it" + (f" that moves bones. {'; '.join(f'{n} moves {what}' for n, what in out.still.items())}" if out.still else ""))
    return out


# --- From one skeleton to the other


def flat_turns(m):
    """The turns in matrices, without their sizes. A mirrored one counts as the turn that is left without the mirror."""
    r = m[..., :3, :3] / np.maximum(np.linalg.norm(m[..., :3, :3], axis=-2, keepdims=True), 1e-12)
    return np.where(np.linalg.det(r)[..., None, None] < 0, -r, r)


def points(places):
    """A body with a point for each node, which measures as one with skin does."""
    b, n = figure_fit.Body(), len(places)
    b.pos, b.tris, b.morphs, b.height = places, np.zeros((0, 3), int), [], float(np.ptp(places[:, 1]))
    b.look, b.on, b.much = np.zeros(0, int), np.arange(n)[:, None], np.ones((n, 1))
    return b


class Source:
    """A file with motion, and what its bones are. `pose` is where its nodes are when the body stands as the standard skeleton does: at
    rest, where it looks along +z, or with `moment` at that moment, where it may look any way. `notes` has a line for each thing in that
    pose that nobody says."""

    def __init__(self, motion, rig, pose, moment=False):
        self.motion, self.rig, self.pose, self.moment, self.notes = motion, rig, pose, moment, []

    def on(self, std):
        """What it takes to move `std`: the ways of the file that are left, up and ahead of the body, the turns of its bones in the pose
        that was measured, and the turn from there to the ground."""
        rig, ways = self.rig, np.eye(3)
        rig.at = self.pose[:, :3, 3].copy()
        if self.moment:
            ways = trunk_ways(rig)
            rig.at = rig.at @ ways.T
        at, _ = figure_fit.places(points(rig.at), rig, std)
        turns, self.notes = figure_fit.turns(at, std, rig)
        if not self.moment:
            return ways, turns, np.eye(3)
        # Feet are flat in a pose at rest. In a moment of a motion they are as the leg has them.
        for s in "LR":
            foot, toe = f"{s} Foot", f"{s} Toe0"
            if toe in rig.of:
                calf = turns[std.index[f"{s} Calf"]] @ std.turns[std.index[f"{s} Calf"]].T
                by = figure_fit.arc(calf @ (std[toe] - std[foot]), rig.at[rig.of[toe]] - rig.at[rig.of[foot]]) @ calf
                for b in (foot, toe):
                    turns[std.index[b]] = by @ std.turns[std.index[b]]
        up = np.array([0.0, 1.0, 0.0])
        ahead = figure_fit.unit(ways[2] - up * (ways[2] @ up))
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
    neck = of.get("Neck", of["Head"])
    out = {"Root": (line[0], line[0], 0.0), "Pelvis": (line[0], line[0], 0.0), "Spine": (line[0], line[0], 0.0), "Spine2": (top, top, 0.0)}
    out["Spine1"] = (line[int(middle)], line[min(int(middle) + 1, len(line) - 1)], middle - int(middle))
    out["Neck"], out["Head"] = (neck, neck, 0.0), (of["Head"], of["Head"], 0.0)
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


# An arm that reaches this much of its length is as straight as in the file, and from the other one down its hand is where the file has it.
STRAIGHT, BENT = 0.98, 0.93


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
    world = source.motion.placed(local)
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
    legs = ("Thigh", "Calf", "Foot")
    own = np.mean([length(places.transpose(1, 0, 2), [rig.of[f"{s} {b}"] for b in legs]) for s in "LR"])
    size = np.mean([length(std.at, [std.index[f"{s} {b}"] for b in legs]) for s in "LR"]) / own
    hips = (node("L Thigh") + node("R Thigh")) / 2 * size
    out.root = np.zeros((count, 3))
    at = settle(std, out)
    out.root = hips - (at[:, std.index["L Thigh"]] + at[:, std.index["R Thigh"]]) / 2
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
    """Puts the hands as far from the shoulders, and from each other, as they are in the file, for an arm of another length. An arm that is
    straight in the file is straight here as well."""
    at = settle(std, m)
    i = std.index
    arm = lambda s: [i[f"{s} UpperArm"], i[f"{s} Forearm"], i[f"{s} Hand"]]
    middle_own, middle = (node("L UpperArm") + node("R UpperArm")) / 2, (at[:, i["L UpperArm"]] + at[:, i["R UpperArm"]]) / 2
    for s in "LR":
        a, b, c = arm(s)
        long = np.linalg.norm(std.at[b] - std.at[a]) + np.linalg.norm(std.at[c] - std.at[b])
        own = np.linalg.norm(node(f"{s} Forearm")[0] - node(f"{s} UpperArm")[0]) + np.linalg.norm(node(f"{s} Hand")[0] - node(f"{s} Forearm")[0])
        goal = middle + (node(f"{s} Hand") - middle_own) * (long / own + size) / 2
        # How much of its length an arm reaches. A straight one bends by many degrees when its hand comes nearer by a centimeter.
        reach = np.linalg.norm(node(f"{s} Hand") - node(f"{s} UpperArm"), axis=1) / own
        straight = np.clip((reach - BENT) / (STRAIGHT - BENT), 0, 1)
        way = goal - at[:, a]
        far = np.linalg.norm(way, axis=1)
        goal = at[:, a] + way * (1 + straight * (reach * long / np.maximum(far, 1e-6) - 1))[:, None]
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


def face_front(std, m, goes, by_hips=False):
    """Turns the motion so that it begins in the middle and looks along +z, where the pose at rest looks, or with `by_hips` where the hips
    look most of the time. One that `goes` on gets the way that it takes there."""
    ahead = ahead_of(std, m).mean(0) if by_hips else np.array([0.0, 0.0, 1.0])
    gone = (m.root[-1] - m.root[0]) * [1, 0, 1]
    if goes and np.linalg.norm(gone) > 0.25:
        off = np.degrees(np.arctan2(gone[0], gone[2]) - np.arctan2(ahead[0], ahead[2]))
        off = (off + 180) % 360 - 180
        if abs(off) > ASIDE:
            raise Refused(f"it goes {abs(off):.0f} degrees to the {'left' if off > 0 else 'right'} of where the body looks at rest, and with a speed it has to go ahead. Give speed=0 if it is a step aside, or turn the motion in Blender")
        ahead = gone
    q = Rotation.from_rotvec([0, -np.arctan2(ahead[0], ahead[2]), 0]).as_matrix()
    m.turn, m.root = np.einsum("ab,fnbc->fnac", q, m.turn), m.root @ q.T
    m.root -= m.root[0] * [1, 0, 1]


def on_ground(std, m, times, ball, stands=None):
    """Puts the lowest place of the feet where feet are that stand: in all of the clip, or between the two seconds that `stands` has. Returns
    how fast each foot goes at the moments in which it is on the ground, in meters a second."""
    at, i = settle(std, m), std.index
    toes = np.stack([at[:, i[f"{s} Toe0"]] for s in "LR"], 1)
    ankles = np.stack([at[:, i[f"{s} Foot"]] for s in "LR"], 1)
    high = ball + (std["L Foot"][1] - std["L Toe0"][1])
    dt = times[1] - times[0]
    some = slice(None) if stands is None else (times >= stands[0] - dt / 2) & (times <= stands[1] + dt / 2)
    low = min(np.percentile(toes[some, :, 1], 3) - ball, np.percentile(ankles[some, :, 1], 3) - high)
    m.root[:, 1] -= low
    speeds = []
    for k in range(2):
        p = toes[:, k] - [0, low + ball, 0]
        v = np.gradient(p, dt, axis=0)
        speeds.append(v[(p[:, 1] < ON_GROUND) & (np.abs(v[:, 1]) < 0.5)])
    return np.concatenate(speeds)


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
