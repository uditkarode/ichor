"""Makes gaits for a creature with four legs out of its walk: a walk with longer strides when its own is slow, and a trot when it
has none, so that there is a gait for each speed between a slow walk and a gallop."""
import copy

import numpy as np
from scipy.spatial.transform import Rotation

from creature import Movement, moved, rigid
from creature_borrow import reach

# Seconds of a round of the feet, for shoulders one meter high. They go with the root of the height.
WALKS, TROTS = 1.3, 0.68
# The part of a trot in which a foot is on the ground, and when each foot comes down: those across from each other together.
DOWN = 0.42
ACROSS = (0.0, 0.5, 0.5, 0.0)
MOMENTS = 25
# The same for birds that walk, and how long each of their feet is down.
STRUTS, STRUT_PACE, STANDS = 1.05, 0.3, 0.6
GRAVITY = 9.81
# How fast animals walk and trot, for shoulders of any height: beside the root of gravity times the height.
WALK_PACE, TROT_PACE = 0.42, 0.95


def at_time(of, x):
    """Matrices of a loop at a part of it from 0 to 1."""
    x = (x % 1.0) * (len(of) - 1)
    k = min(int(x), len(of) - 2)
    out = of[k] + (of[k + 1] - of[k]) * (x - k)
    return rigid(out[None])[0]


def spot(of, x):
    x = (x % 1.0) * (len(of) - 1)
    k = min(int(x), len(of) - 2)
    return of[k] + (of[k + 1] - of[k]) * (x - k)


def gait(own, walk, role, seconds, stride, across=None):
    """The walk with strides that are `stride` times as long, and with feet that come down when `across` says."""
    tree, parents = own.tree, own.tree.parents
    beside = np.stack([walk.at[:, i] if p < 0 else np.linalg.inv(walk.at[:, p]) @ walk.at[:, i] for i, p in enumerate(parents)], 1)
    soles = walk.soles()
    below = [tree.below(i) for i in range(len(parents))]
    of_leg = {b: k for k, leg in enumerate(own.legs) for b in range(len(parents)) if below[leg.bones[0]][b]}
    fore = [int(np.argmax(soles[:-1, k, 2])) / (len(soles) - 1) for k in range(len(own.legs))]
    back = [int(np.argmin(soles[:-1, k, 2])) / (len(soles) - 1) for k in range(len(own.legs))]
    middle = rigid(beside.mean(0))
    n = MOMENTS if across else len(walk.at)
    at = np.tile(np.eye(4), (n, len(parents), 1, 1))
    for f in range(n):
        now = f / (n - 1)
        times = []
        for k in range(len(own.legs)):
            if not across:
                times.append(now)
                continue
            down = (back[k] - fore[k]) % 1.0
            p = (now - across[k]) % 1.0
            times.append(fore[k] + (p / DOWN * down if p < DOWN else down + (p - DOWN) / (1 - DOWN) * (1 - down)))
        for i, p in enumerate(parents):
            own_way = at_time(beside[:, i], times[of_leg[i]]) if i in of_leg else middle[i] if across else at_time(beside[:, i], now)
            at[f, i] = own_way if p < 0 else at[f, p] @ own_way
        # The trunk is lowest while two feet carry it, and highest between.
        rise = own.shoulder * (-0.025 - 0.02 * np.cos(4 * np.pi * (now - DOWN / 2)) if across else -0.02)
        at[f, :, 1, 3] += rise
        for k, leg in enumerate(own.legs):
            goal = spot(soles[:, k], times[k])
            mean = soles[:, k].mean(0)
            goal = np.array([goal[0], goal[1] * (1.5 if across else 1.0), mean[2] + (goal[2] - mean[2]) * stride])
            foot = leg.bones[-1]
            sole = at[f, foot, :3, :3] @ leg.sole + at[f, foot, :3, 3]
            reach(at[f], below, leg.bend, at[f, leg.bend[2], :3, 3] + goal - sole)
    out = copy.copy(walk)
    out.at, out.seconds, out.role, out.name, out.label = rigid(at), seconds, role, role, role
    out.by_name = False
    out.measure(out.soles(), (n - 1) / seconds)
    return out


def strut(own):
    """A walk for a bird that has none: one foot after the other, with the head ahead at each step."""
    still = next((m for m in own.clips if m.role == "idle"), None)
    size, seconds = np.sqrt(GRAVITY * own.shoulder), STRUTS * np.sqrt(own.shoulder)
    stride = STRUT_PACE * size * seconds * STANDS
    tree, below = own.tree, [own.tree.below(i) for i in range(len(own.tree.parents))]
    pose = own.rest.copy()
    soles = [moved(pose[leg.bones[-1]], leg.sole) for leg in own.legs]
    at = np.tile(pose, (MOMENTS, 1, 1, 1))
    nods = [*own.neck, own.head]
    for f in range(MOMENTS):
        now = f / (MOMENTS - 1)
        # Lowest when both feet are down, and leaning over the one that stands.
        sway = Rotation.from_euler("zx", [0.05 * np.sin(2 * np.pi * now), 0.03 * np.cos(4 * np.pi * now)]).as_matrix()
        middle = pose[own.hips, :3, 3]
        at[f, :, :3, 3] = (at[f, :, :3, 3] - middle) @ sway.T + middle - [0, own.shoulder * (0.05 + 0.015 * np.cos(4 * np.pi * now)), 0]
        at[f, :, :3, :3] = sway @ at[f, :, :3, :3]
        for n, bone in enumerate(nods):
            turn = Rotation.from_rotvec([(0.22 if n < len(nods) / 2 else -0.22) * np.sin(4 * np.pi * now) / max(len(nods) / 2, 1), 0, 0]).as_matrix()
            hang, joint = below[bone], at[f, bone, :3, 3].copy()
            at[f, hang, :3, 3] = (at[f, hang, :3, 3] - joint) @ turn.T + joint
            at[f, hang, :3, :3] = turn @ at[f, hang, :3, :3]
        for k, leg in enumerate(own.legs):
            p = (now + 0.5 * k) % 1.0
            if p < STANDS:
                z, y = stride * (0.5 - p / STANDS), 0.0
            else:
                s = (p - STANDS) / (1 - STANDS)
                z, y = stride * (s * s * (3 - 2 * s) - 0.5), 0.22 * own.shoulder * np.sin(np.pi * s)
            foot = leg.bones[-1]
            sole = at[f, foot, :3, :3] @ leg.sole + at[f, foot, :3, 3]
            reach(at[f], below, leg.bend, at[f, leg.bend[2], :3, 3] + soles[k] + [0, y, z] - sole)
    out = copy.copy(still) if still else Movement(own, "walk", seconds, at.copy())
    out.at, out.seconds, out.role, out.name, out.label, out.by_name, out.loops = rigid(at), seconds, "walk", "walk", "walk", False, True
    out.measure(out.soles(), (MOMENTS - 1) / seconds)
    return out


def paced(own, walk, role, seconds, goal, most, across=None):
    """A gait whose strides are as long as its speed needs, but no longer than `most` times those of the walk."""
    stride = 1.0
    for _ in range(3):
        made = gait(own, walk, role, seconds, stride, across)
        stride = float(np.clip(stride * goal / made.speed, 0.4, most))
    return gait(own, walk, role, seconds, stride, across)


def complete(own):
    """Adds the gaits that a creature lacks. Returns their names."""
    walk = next((m for m in own.clips if m.role == "walk"), None)
    if walk is None and len(own.legs) == 2 and all(leg.bend for leg in own.legs):
        own.clips.append(strut(own))
        return ["walk"]
    if walk is None or len(own.legs) != 4 or any(not leg.bend for leg in own.legs):
        return []
    made, root, size = [], np.sqrt(own.shoulder), np.sqrt(GRAVITY * own.shoulder)
    if walk.speed < 0.3 * size:
        own.clips[own.clips.index(walk)] = paced(own, walk, "walk", min(walk.seconds, WALKS * root), WALK_PACE * size, 1.4)
        made.append("walk")
    if not any(m.role == "trot" for m in own.clips):
        own.clips.append(paced(own, walk, "trot", TROTS * root, TROT_PACE * size, 1.6, ACROSS))
        made.append("trot")
    return made
