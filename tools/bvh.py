"""Reads motions out of BVH files, as studios of motion capture write them, in the form of figure_motion.py."""
import numpy as np
from scipy.spatial.transform import Rotation

from figure_motion import Motion, matrices
from figure_read import Refused, left_out

# What a channel can move, in small letters.
MOVES = tuple(f"{way}{what}" for way in "xyz" for what in ("position", "rotation"))


def read(path):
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
    except (StopIteration, ValueError, IndexError) as e:
        raise Refused(f"{path.name} is damaged, or it is no BVH file: {type(e).__name__} {e}") from None
    if len(data) != count * width:
        raise Refused(f"{path.name} says that it has {count} moments with {width} numbers each, which are {count * width}, and it has {len(data)}. {'It was cut off' if len(data) < count * width else 'It is damaged'}: get it again")
    data = data.reshape(count, width)
    if count < 2:
        raise Refused(f"{path.name} has no motion in it")
    others = [(k, name, c) for k, (name, c) in enumerate((n, c) for n, own in zip(out.names, channels) for c in own) if c.lower() not in MOVES]
    if moved := [f"{name} {c}" for k, name, c in others if np.ptp(data[:, k]) > 0]:
        raise Refused(f"{path.name} has channels that are neither a position nor a rotation, and they change over the clip: {', '.join(moved)}. Export it without them")
    for c in dict.fromkeys(c for _, _, c in others):
        out.left_out.append(left_out(path.name, f"the channel {c} of", "bone", [n for _, n, own in others if own == c], "It is neither a position nor a rotation, and stays the same over the clip"))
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
            turns = [k for k, c in enumerate(own) if c.lower() in MOVES and c.lower().endswith("rotation")]
            for k, c in enumerate(own):
                if c.lower() in MOVES and c.lower().endswith("position"):
                    m[:, i, "XYZ".index(c[0].upper())] = v[:, k]
            if turns:
                t[:, i] = Rotation.from_euler("".join(own[k][0].upper() for k in turns), v[:, turns], degrees=True).as_quat().reshape(-1, 4)
        return matrices(m, t, np.ones_like(m))

    out.at = at
    return out
