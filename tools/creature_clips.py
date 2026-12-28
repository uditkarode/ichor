"""Reads the clips of a model file: where all of its nodes are, thirty times a second."""
import numpy as np
from scipy.spatial.transform import Rotation, Slerp

from figure_read import GltfFile, Refused

FPS = 30
# Seconds of the longest clip that is read, and how many clips.
LONGEST, MOST = 60.0, 64


class Clip:
    """`world` has a matrix for each moment and each node. `moves` are the nodes that the clip itself turns or shifts."""

    def __init__(self, name, seconds, world, moves):
        self.name, self.seconds, self.world, self.moves = name, seconds, world, moves


def order_of(parents):
    """All nodes, each after the one that it hangs on."""
    out, seen = [], set()
    for first in range(len(parents)):
        way, i = [], first
        while i is not None and i not in seen:
            seen.add(i)
            way.append(i)
            i = parents[i]
        out += reversed(way)
    return out


def worlds(parents, turns, places, scales):
    """Matrices in the world from those beside the parents, for all moments at once."""
    n = len(parents)
    local = np.zeros((*turns.shape[:2], 4, 4))
    local[..., :3, :3] = turns * scales[..., None, :]
    local[..., :3, 3] = places
    local[..., 3, 3] = 1
    out = np.empty_like(local)
    for i in order_of(parents):
        out[:, i] = local[:, i] if parents[i] is None else out[:, parents[i]] @ local[:, i]
    assert out.shape[1] == n
    return out


def apart(m):
    """Place, turn and scale of a matrix."""
    scale = np.linalg.norm(m[:3, :3], axis=0)
    scale = np.where(scale < 1e-9, 1e-9, scale)
    if np.linalg.det(m[:3, :3]) < 0:
        scale = -scale
    return m[:3, 3], m[:3, :3] / scale, scale


def sampled(times, values, at, kind, how):
    """The values of a curve at some moments."""
    if how == "CUBICSPLINE":
        values = values[1::3]
    times, first = np.unique(times, return_index=True)
    values = values[first]
    if len(times) == 1:
        return np.repeat(values[:1], len(at), 0)
    at = np.clip(at, times[0], times[-1])
    if how == "STEP":
        return values[np.clip(np.searchsorted(times, at, "right") - 1, 0, len(times) - 1)]
    if kind == "rotation":
        length = np.linalg.norm(values, axis=1, keepdims=True)
        return Slerp(times, Rotation.from_quat(np.where(length > 1e-9, values, [0, 0, 0, 1])))(at).as_quat()
    return np.stack([np.interp(at, times, values[:, k]) for k in range(values.shape[1])], 1)


def of_gltf(model):
    f = GltfFile(model.path)
    n = len(model.names)
    rest = [apart(m) for m in model.local]
    out = []
    for k, a in enumerate(f.g.get("animations", [])[:MOST]):
        samplers = a["samplers"]
        ends = [f.numbers(s["input"])[:, 0] for s in samplers]
        seconds = min(max((float(e.max()) for e in ends if len(e)), default=0.0), LONGEST)
        if seconds < 0.1:
            continue
        frames = int(np.ceil(seconds * FPS - 0.01)) + 1
        at = np.linspace(0, seconds, frames)
        places = np.repeat(np.array([r[0] for r in rest])[None], frames, 0)
        turns = np.repeat(np.array([r[1] for r in rest])[None], frames, 0)
        scales = np.repeat(np.array([r[2] for r in rest])[None], frames, 0)
        moves = set()
        for c in a["channels"]:
            node, path = c["target"].get("node"), c["target"]["path"]
            if node is None or path not in ("rotation", "translation", "scale"):
                continue
            s = samplers[c["sampler"]]
            values = sampled(ends[c["sampler"]], f.numbers(s["output"]).astype(float), at, path, s.get("interpolation", "LINEAR"))
            if path == "rotation":
                turns[:, node] = Rotation.from_quat(values).as_matrix()
            elif path == "translation":
                places[:, node] = values
            else:
                scales[:, node] = values
            if np.ptp(values, axis=0).max() > 1e-4:
                moves.add(node)
        out.append(Clip(str(a.get("name") or f"clip {k + 1}"), seconds, worlds(model.parents, turns, places, scales), moves))
    return out


def of_fbx(model):
    import ufbx

    scene = ufbx.load_file(str(model.path), target_axes=ufbx.axes_right_handed_y_up, target_unit_meters=1.0, space_conversion=ufbx.SpaceConversion.MODIFY_GEOMETRY)
    out = []
    for stack in list(scene.anim_stacks)[:MOST]:
        begin, seconds = stack.time_begin, min(stack.time_end - stack.time_begin, LONGEST)
        if seconds < 0.1:
            continue
        frames = int(np.ceil(seconds * FPS - 0.01)) + 1
        n = len(scene.nodes)
        places, turns, scales = np.zeros((frames, n, 3)), np.zeros((frames, n, 3, 3)), np.ones((frames, n, 3))
        for i, node in enumerate(scene.nodes):
            quats = np.zeros((frames, 4))
            for k in range(frames):
                t = ufbx.evaluate_transform(stack.anim, node, begin + k / (frames - 1) * seconds)
                places[k, i] = t.translation.x, t.translation.y, t.translation.z
                quats[k] = t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w
                scales[k, i] = t.scale.x, t.scale.y, t.scale.z
            turns[:, i] = Rotation.from_quat(quats).as_matrix()
        moves = {i for i in range(n) if np.ptp(places[:, i], axis=0).max() > 1e-4 or np.ptp(turns[:, i], axis=0).max() > 1e-4}
        out.append(Clip(str(stack.name), seconds, worlds(model.parents, turns, places, scales), moves))
    return out


def clips_of(model):
    """All clips of a model that was read with figure_read."""
    if model.kind in ("glb", "gltf", "vrm"):
        return of_gltf(model)
    if model.kind == "fbx":
        return of_fbx(model)
    raise Refused(f"clips can't be read out of a .{model.kind} file. Export the model as glTF or FBX with its animations", ("glb", "gltf", "fbx"))
