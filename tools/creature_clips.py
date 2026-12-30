"""Reads the clips of a model file: where all of its nodes are, thirty times a second."""
import numpy as np
from scipy.spatial.transform import Rotation, Slerp

from creature_file import told_apart
from figure_read import GltfFile

FPS = 30


class Clip:
    # Seconds of the longest one that a creature can have.
    LONGEST = 60.0

    def __init__(self, model, file, animation, name):
        self.model, self.file, self.animation, self.name = model, file, animation, name
        self.ends = [file.numbers(s["input"])[:, 0] for s in animation["samplers"]]
        self.seconds = max((float(e.max()) for e in self.ends if len(e)), default=0.0)

    def between(self, begin, end):
        """Where all nodes are from one moment to another: a matrix for each moment and each node."""
        frames = int(np.ceil((end - begin) * FPS - 0.01)) + 1
        at = np.linspace(begin, end, frames)
        rest = [apart(m) for m in self.model.local]
        places, turns, scales = (np.repeat(np.array([r[k] for r in rest])[None], frames, 0) for k in range(3))
        for c in self.animation["channels"]:
            node, path = c["target"].get("node"), c["target"]["path"]
            if node is None or path not in ("rotation", "translation", "scale"):
                continue
            s = self.animation["samplers"][c["sampler"]]
            values = sampled(self.ends[c["sampler"]], self.file.numbers(s["output"]).astype(float), at, path, s.get("interpolation", "LINEAR"))
            if path == "rotation":
                turns[:, node] = Rotation.from_quat(values).as_matrix()
            else:
                (places if path == "translation" else scales)[:, node] = values
        return worlds(self.model.parents, turns, places, scales)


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


def clips_of(model):
    """The clips of a glTF model that was read with figure_read. Those that hold one pose are none."""
    f = GltfFile(model.path)
    named = f.g.get("animations", [])
    names = told_apart([str(a.get("name") or f"clip {k + 1}") for k, a in enumerate(named)])
    clips = [Clip(model, f, a, n) for a, n in zip(named, names)]
    return [c for c in clips if c.seconds >= 0.1]
