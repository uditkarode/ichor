"""Lets the eyes, lids, jaw and lips of a figure move with the bones that the engine moves for blinks, glances and speech.

Models have bones for them, or blend shapes that tell where each vertex goes when an eye shuts or the mouth opens. From such
a shape comes how much each vertex has to hang on a bone, so that the bone does nearly the same.
"""
import re

import numpy as np

# How bones move beside their parents, in millimeters, for shut eyes, an open mouth and a smile, as in pkg/people/face.blood.
SHUT_TOP, SHUT_BOTTOM, SMILE = np.array([-11.9, 3.0, 0.0]) / 1000, np.array([3.7, -0.9, 0.0]) / 1000, np.array([11.7, -2.0, 7.7]) / 1000
JAW = 0.13
# Names of blend shapes: those of ARKit, Ready Player Me, VRoid, VRM, Character Creator and Daz. The first pattern counts most.
SHAPES = {
    "L shut": (r"eyeblink_?l(eft)?$", r"eye_?close_?l$", r"blink_?l(eft)?$", r"eye_blink_l$", r"^eyesclosedl$"),
    "R shut": (r"eyeblink_?r(ight)?$", r"eye_?close_?r$", r"blink_?r(ight)?$", r"eye_blink_r$", r"^eyesclosedr$"),
    "shut": (r"eyesclosed$", r"eye_?close$", r"^(eyes?_?)?blink$", r"eye_?close$"),
    "open": (r"jaw_?open$", r"mouth_?open$", r"mouse_?open$", r"mth_a$", r"viseme_aa$", r"^(lip_?|vrc\.v_)?aa?$", r"mouthopen$"),
    "smile": (r"mouth_?smile$", r"mth_joy$", r"mth_fun$", r"mouth_?wide$", r"^smile$"),
    "L smile": (r"mouth_?smile_?l(eft)?$",),
    "R smile": (r"mouth_?smile_?r(ight)?$",),
}
VRM = {"blinkLeft": "L shut", "blinkRight": "R shut", "blink": "shut", "aa": "open", "a": "open", "blink_l": "L shut", "blink_r": "R shut"}


def shape_of(body, role, told):
    """How far each vertex goes in the best of the blend shapes for a role, or nothing."""
    names = {n for n, _, _ in body.morphs}
    chosen = {n for n in told.get(role, ()) if n in names}
    for pattern in SHAPES[role] if not chosen else ():
        chosen = {n for n in names if re.search(pattern, n.split(".")[-1], re.IGNORECASE)}
        if chosen:
            break
    if not chosen:
        return None
    out = np.zeros_like(body.pos)
    for name, first, by in body.morphs:
        if name in chosen:
            out[first : first + len(by)] += by
    return out if np.abs(out).max() > 1e-4 else None


def named_by_vrm(model):
    """The blend shapes that a VRM file names for its expressions."""
    out = {}
    for name, binds in getattr(model, "expressions", {}).items():
        if name in VRM:
            of = {n for p in model.parts for k, n in enumerate(p.morphs) if any(p.node == node and index == p.order[n] for node, index, _ in binds)}
            if of:
                out[VRM[name]] = of
    return out


def share(by, way):
    """How much a vertex has to hang on a bone that goes `way`, to get where a shape brings it."""
    return np.clip(np.sum(by * way, -1) / np.maximum(np.sum(way * way, -1), 1e-12), 0, 1)


def move(fitted, model, rig):
    """Hangs eyes, lids and mouth on their bones. Returns what of the face can move."""
    b, std, w = fitted.body, fitted.std, fitted.weights
    bone, place = std.index, lambda n: fitted.at[std.index[n]]
    told, able = named_by_vrm(model), []
    head = fitted.turns[bone["Head"]]
    fitted.face = float(fitted.head_size)

    if "LEye" in rig.of and "REye" in rig.of and w[:, [bone["LEye"], bone["REye"]]].sum() > 1:
        able.append("eyes")
        # Drawn eyes are nearly flat and lie in the face, so they may turn a part of the way alone.
        if model.humanoid:
            for s in "LR":
                w[:, bone["Head"]] += w[:, bone[f"{s}Eye"]] * 0.7
                w[:, bone[f"{s}Eye"]] *= 0.3
    elif balls(fitted):
        able.append("eyes")

    on_face = w[:, [i for i, n in enumerate(std.names) if n == "Head" or n[1:2].isupper()]].sum(1) > 0.5
    middle = place("Head")[0]
    shut = {s: shape_of(b, f"{s} shut", told) for s in "LR"}
    if any(v is None for v in shut.values()):
        both = shape_of(b, "shut", told)
        shut = {s: both * ((b.pos[:, 0] > middle) == (s == "L"))[:, None] if both is not None else None for s in "LR"}
    if all(v is not None for v in shut.values()):
        down = np.concatenate([-(v[on_face] @ head[:, 0]) for v in shut.values()])
        # Large eyes need lids that go farther.
        fitted.face = float(np.clip(np.percentile(down[down > 0.2 * down.max()], 90) / np.linalg.norm(SHUT_TOP), fitted.head_size * 0.6, 6.0)) if down.max() > 1e-3 else fitted.face
        for s, by in shut.items():
            falls = by @ head[:, 0] < 0
            for name, way in ((f"{s}EyeBlinkTop", SHUT_TOP), (f"{s}EyeBlinkBottom", SHUT_BOTTOM)):
                much = share(by, head @ way * fitted.face) * on_face * (falls if name.endswith("Top") else ~falls)
                take(w, bone, name, much)
        able.append("lids")
    elif any(w[:, bone[f"{s}EyeBlinkTop"]].max() > 0.3 for s in "LR"):
        able.append("lids")

    opens = shape_of(b, "open", told)
    if opens is not None:
        axis = fitted.turns[bone["MJaw"]][:, 2]
        way = np.cross(axis, b.pos - place("MJaw")) * JAW
        much = share(opens, way) * on_face
        # Whatever the shape does to upper lips and cheeks is no work of a jaw.
        much = np.where(np.linalg.norm(opens, axis=1) > 0.15 * np.linalg.norm(opens, axis=1).max(), much, much**2)
        take(w, bone, "MJaw", much)
        able.append("jaw")
    elif w[:, bone["MJaw"]].max() > 0.3:
        able.append("jaw")

    for s, side in (("L", 1.0), ("R", -1.0)):
        by = shape_of(b, f"{s} smile", told)
        by = shape_of(b, "smile", told) if by is None else by
        if by is None:
            continue
        way = head @ (SMILE * [1, 1, side]) * fitted.face
        much = share(by, way) * on_face * ((b.pos[:, 0] - middle) * side > 0)
        take(w, bone, f"{s}MouthCorner", much * 0.9)
        if "smile" not in able:
            able.append("smile")
    return able


def take(w, bone, name, much):
    """Gives a bone its share of vertices, out of what the bones that they had keep."""
    was = w[:, bone[name]].copy()
    much = np.maximum(much.astype(np.float32), 0)
    changed = much > 0.01
    w[changed] *= (1 - much[changed])[:, None]
    w[changed, bone[name]] = np.maximum(was[changed], much[changed])
    w[changed] /= np.maximum(w[changed].sum(1, keepdims=True), 1e-9)


def balls(fitted):
    """Lets eyeballs turn that are shapes of their own, in a model without bones for them. Says whether there are two."""
    b, std = fitted.body, fitted.std
    named = [k for k, look in enumerate(b.looks) if re.search(r"eye|cornea|iris|sclera", look.name, re.IGNORECASE) and not re.search(r"brow|lash|lid|line|shadow", look.name, re.IGNORECASE)]
    parts = [k for k, name in enumerate(b.part_names) if re.search(r"eye", name, re.IGNORECASE) and not re.search(r"brow|lash|lid|line|shadow|wear|glass", name, re.IGNORECASE)]
    mine = np.unique(b.tris[np.isin(b.look, named) | np.isin(b.part, parts)])
    middle = fitted.at[std.index["Head"]][0]
    found = []
    for s, side in (("L", 1.0), ("R", -1.0)):
        v = mine[(b.pos[mine, 0] - middle) * side > 0]
        if len(v) < 12:
            return False
        size = np.ptp(b.pos[v], axis=0)
        # An eyeball is as wide as high, and at least half as deep. Drawn eyes are flat.
        if size.max() > 1.5 * min(size[0], size[1]) or size[2] < 0.45 * size.max() or size.max() > 0.12 * fitted.body.height:
            return False
        found.append((s, v, size))
    for s, v, size in found:
        i = std.index[f"{s}Eye"]
        front = b.pos[v, 2].max()
        center = (b.pos[v].min(0) + b.pos[v].max(0)) / 2
        center[2] = front - max(size[0], size[1]) / 2
        fitted.move_bone(i, center)
        fitted.weights[v] = 0
        fitted.weights[v, i] = 1
    return True
