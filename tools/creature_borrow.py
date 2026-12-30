"""Gives a creature the clips of another one that is built alike, such as those of a wolf to a dog. Its trunk, neck and tail turn as
those of the other one do, and its feet go where the other one puts them, in its own size."""
import numpy as np
from scipy.spatial.transform import Rotation

from creature import GAITS, Movement, rigid
from figure_read import Refused


def turned(at, rest):
    """How far each bone is turned from rest, for all moments."""
    return at[..., :3, :3] @ np.swapaxes(rest[:, :3, :3], -1, -2)[None]


def shares(at, chain):
    """How far along a row of bones each of them is, from 0 to 1."""
    if len(chain) < 2:
        return np.zeros(len(chain))
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(at[chain], axis=0), axis=1))])
    return far / max(far[-1], 1e-9)


def along(own, other, mine, theirs, out):
    """The turns of a row of bones out of those of another row, by how far along they are."""
    if not mine or not theirs:
        return
    u, v = shares(own.rest[:, :3, 3], mine), shares(other.rest[:, :3, 3], theirs)
    for b, x in zip(mine, u):
        k = int(np.clip(np.searchsorted(v, x, "right") - 1, 0, max(len(v) - 2, 0)))
        if len(v) < 2:
            out[b] = (theirs[0], theirs[0], 0.0)
            continue
        out[b] = (theirs[k], theirs[k + 1], float(np.clip((x - v[k]) / max(v[k + 1] - v[k], 1e-9), 0, 1)))


def leg_pairs(own, other):
    """For each bone of a leg the one that does the same in the other body: before the shoulder, shoulder, elbow, wrist, foot."""
    out = {}
    for mine, theirs in zip(own.legs, other.legs):
        parts = lambda leg: [sum(leg.bones.index(j) <= k for j in leg.joints) for k in range(len(leg.bones))]
        p, q = parts(mine), parts(theirs)
        for k, b in enumerate(mine.bones):
            same = [j for j, x in enumerate(q) if x == p[k]]
            if not same:
                continue
            # The last bone of the foot goes with the last one of the other foot.
            j = same[min(p[:k].count(p[k]), len(same) - 1)] if p[k] < 3 or k < len(mine.bones) - 1 else same[-1]
            out[b] = (theirs.bones[j], theirs.bones[j], 0.0)
    return out


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def arc(a, b):
    """The shortest turn from one way to another."""
    a, b = unit(a), unit(b)
    axis = np.cross(a, b)
    s, c = np.linalg.norm(axis), float(a @ b)
    return np.eye(3) if s < 1e-9 else Rotation.from_rotvec(axis / s * np.arctan2(s, c)).as_matrix()


def reach(at, below, leg, to, keeps=None):
    """Bends a leg so that its third joint gets to a place, with the middle one to the side where it belongs. Bones that hang on it
    go along. `keeps` is how the third joint is turned in the end, which is as before when it is left out."""
    a, b, c = leg.joints
    hip, knee, end = at[a, :3, 3].copy(), at[b, :3, 3].copy(), at[c, :3, 3].copy()
    up, low = np.linalg.norm(knee - hip), np.linalg.norm(end - knee)
    way = to - hip
    far = np.clip(np.linalg.norm(way), abs(up - low) + 1e-4, (up + low) * 0.998)
    way = unit(way)
    was = unit(end - hip)
    side = knee - hip - was * ((knee - hip) @ was)
    side = arc(was, way) @ side
    side = unit(side - way * (side @ way))
    if side @ np.cross(way, [1, 0, 0]) * (1 if leg.ahead else -1) < 0:
        side = -side
    x = (up * up - low * low + far * far) / (2 * far)
    bent = hip + way * x + side * np.sqrt(max(up * up - x * x, 0.0))
    ends = hip + way * far

    def spin(bone, turn, middle, to):
        for i in np.flatnonzero(below[bone]):
            at[i, :3, 3] = turn @ (at[i, :3, 3] - middle) + to
            at[i, :3, :3] = turn @ at[i, :3, :3]

    keeps = at[c, :3, :3].copy() if keeps is None else keeps
    spin(a, arc(knee - hip, bent - hip), hip, hip)
    spin(b, arc(at[c, :3, 3] - at[b, :3, 3], ends - bent), at[b, :3, 3].copy(), bent)
    spin(c, keeps @ at[c, :3, :3].T, at[c, :3, 3].copy(), ends)


def slid(body, at, leg):
    """How far a shoulder is along the chest from where it is at rest. The chest goes down between the shoulder blades when the nose is on
    the ground."""
    chest, joint, rest = body.chest, leg.joints[0], body.rest
    return at[:, joint, :3, 3] - at[:, chest, :3, 3] - turned(at, rest)[:, chest] @ (rest[joint, :3, 3] - rest[chest, :3, 3])


def borrowed(own, other, movement):
    """A clip of `other` on the bones of `own`."""
    tree, rest, theirs = own.tree, own.rest, movement.at
    turns = turned(theirs, other.rest)
    of = {}
    along(own, other, own.tail, other.tail, of)
    along(own, other, own.spine, other.spine, of)
    along(own, other, [own.chest, *own.neck, own.head], [other.chest, *other.neck, other.head], of)
    if own.jaw >= 0 and other.jaw >= 0:
        of[own.jaw] = (other.jaw, other.jaw, 0.0)
    of |= leg_pairs(own, other)
    # A tail moves as the other one does, but each animal has its own way to carry it.
    carried = {b: Rotation.from_matrix(turns[:, of[b][0]]).mean().inv().as_matrix() for b in own.tail if b in of}
    by = rest[own.hips, 1, 3] / other.rest[other.hips, 1, 3]
    n, parents = len(theirs), tree.parents
    at = np.tile(np.eye(4), (n, len(parents), 1, 1))
    beside = [rest[i] if p < 0 else np.linalg.inv(rest[p]) @ rest[i] for i, p in enumerate(parents)]
    for i, p in enumerate(parents):
        at[:, i] = beside[i] if p < 0 else at[:, p] @ beside[i]
        if i in of:
            a, b, t = of[i]
            q = turns[:, a] if t < 1e-3 else turns[:, b] if t > 0.999 else blended(turns[:, a], turns[:, b], t)
            at[:, i, :3, :3] = (q @ carried[i] if i in carried else q) @ rest[i, :3, :3]
    # The hips and the shoulders go up, down and aside as far as those of the other one.
    begin = lambda body, m, legs: np.mean([m[..., leg.joints[0], :3, 3] for leg in legs], 0)
    half = sum(leg.front for leg in own.legs)
    goal = lambda some: begin(own, rest, own.legs[some]) + (begin(other, theirs, other.legs[some]) - begin(other, other.rest, other.legs[some])) * by
    hips, shoulders = goal(slice(half, None)), goal(slice(0, half or None))
    level = at[:, :, :3, :3].copy()
    below = [tree.below(i) for i in range(len(parents))]
    for mine, their in zip(own.legs[:half], other.legs[:half]):
        more = slid(other, theirs, their) * by - slid(own, at, mine)
        for i in np.flatnonzero(below[mine.bones[0]]):
            at[:, i, :3, 3] += more
    at[:, :, :3, 3] += (hips - begin(own, at, own.legs[half:]))[:, None]
    for f in range(n if half else 0):
        middle, front = hips[f], begin(own, at[f], own.legs[:half])
        pitch = lambda p: np.arctan2(p[1] - middle[1], np.hypot(p[0] - middle[0], p[2] - middle[2]))
        turn = Rotation.from_rotvec([np.clip(pitch(front) - pitch(shoulders[f]), -0.5, 0.5), 0, 0]).as_matrix()
        at[f, :, :3, 3] = (at[f, :, :3, 3] - middle) @ turn.T + middle
        at[f, :, :3, :3] = turn @ at[f, :, :3, :3]
    soles = movement.soles()
    for k, (mine, their) in enumerate(zip(own.legs, other.legs)):
        foot, ankle = mine.bones[-1], mine.joints[2]
        first = other.rest[their.bones[-1], :3, :3] @ their.sole + other.rest[their.bones[-1], :3, 3]
        own_first = rest[foot, :3, :3] @ mine.sole + rest[foot, :3, 3]
        goal = own_first + (soles[:, k] - first) * by
        for f in range(n):
            # What turned the trunk for the height of the shoulders is not for the paws.
            sole = at[f, foot, :3, :3] @ mine.sole + at[f, foot, :3, 3]
            paw = level[f, ankle] @ at[f, ankle, :3, :3].T @ (sole - at[f, ankle, :3, 3])
            reach(at[f], below, mine, goal[f] - paw, level[f, ankle])
    # Small animals move their legs faster.
    faster = by**0.5 if movement.does in GAITS else 1.0
    return Movement(own, f"{movement.name} of {other.name}", movement.does, movement.label, movement.seconds * faster, rigid(at), movement.loops, movement.speed * by / faster)


def blended(a, b, t):
    p, q = Rotation.from_matrix(a), Rotation.from_matrix(b)
    return (Rotation.from_rotvec((q * p.inv()).as_rotvec() * t) * p).as_matrix()


def lend(own, find):
    """Gives a creature the clips that its file borrows, and tells where these come from. `find` returns the finished creature of a
    name."""
    wrong, others = [], {name: find(name) for name in dict.fromkeys(own.told.borrow.values())}
    for label, name in own.told.borrow.items():
        other = others[name]
        clip = next((m for m in other.clips if m.label == label), None)
        if clip is None:
            wrong.append(Refused(f"borrow.{label} is no clip of the {name}", [m.label for m in other.clips]))
        elif [leg.front for leg in own.legs] != [leg.front for leg in other.legs] or not own.legs:
            wrong.append(Refused(f"borrow.{label} can't come from the {name}, which has {len(other.legs)} legs and this animal {len(own.legs)}"))
        elif any(leg.joints is None for leg in own.legs + other.legs):
            wrong.append(Refused(f"borrow.{label} can't come from the {name}, since a leg has null as its joints"))
        else:
            own.clips.append(borrowed(own, other, clip))
    if wrong:
        raise own.told.refused(wrong)
    return {name: other.source for name, other in others.items()}
