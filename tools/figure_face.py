"""Lets the eyes, lids, jaw and lips of a figure move with the bones that the engine moves for blinks, glances and speech.

A body has bones for them, or blend shapes that tell where each vertex goes when an eye shuts or the mouth opens. From such a shape
comes how much each vertex has to hang on a bone, so that the bone does nearly the same.
"""
import numpy as np

# How bones move beside their parents, in millimeters, for shut eyes, an open mouth and a smile, as in pkg/people/face.blood.
SHUT_TOP, SHUT_BOTTOM, SMILE = np.array([-11.9, 3.0, 0.0]) / 1000, np.array([3.7, -0.9, 0.0]) / 1000, np.array([11.7, -2.0, 7.7]) / 1000
JAW = 0.13


def shape_of(body, binds):
    """How far each vertex goes in the blend shapes of an expression, or None for one that moves nothing."""
    out = np.zeros_like(body.pos)
    for name, first, by in body.morphs:
        if name in binds:
            out[first : first + len(by)] += by * binds[name]
    return out if np.abs(out).max() > 1e-4 else None


def share(by, way):
    """How much a vertex has to hang on a bone that goes `way`, to get where a shape brings it."""
    return np.clip(np.sum(by * way, -1) / np.maximum(np.sum(way * way, -1), 1e-12), 0, 1)


def move(fitted, told, gaze):
    """Hangs eyes, lids and mouth on their bones. `gaze` is how far the eyes turn for each degree that someone looks aside. Returns what
    of the face can move."""
    b, std, w = fitted.body, fitted.std, fitted.weights
    bone, place = std.index, lambda n: fitted.at[std.index[n]]
    shape, able = {x: shape_of(b, binds) for x, binds in told.face.items()}, []
    head = fitted.turns[bone["Head"]]
    fitted.face = float(fitted.head_size)

    if "leftEye" in told.bones and "rightEye" in told.bones and gaze > 0 and w[:, [bone["LEye"], bone["REye"]]].sum() > 1:
        able.append("eyes")
        for s in "LR":
            w[:, bone["Head"]] += w[:, bone[f"{s}Eye"]] * (1 - gaze)
            w[:, bone[f"{s}Eye"]] *= gaze

    on_face = w[:, [i for i, n in enumerate(std.names) if n == "Head" or n[1:2].isupper()]].sum(1) > 0.5
    middle = place("Head")[0]
    shut = {s: shape.get(f"blink{side}") for s, side in (("L", "Left"), ("R", "Right"))}
    if "blinkLeft" in told.face and told.face["blinkLeft"] == told.face.get("blinkRight") and shut["L"] is not None:
        # One shape that shuts both eyes.
        shut = {s: by * ((b.pos[:, 0] > middle) == (s == "L"))[:, None] for s, by in shut.items()}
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

    opens = shape.get("aa")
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

    for s, side, name in (("L", 1.0, "mouthSmileLeft"), ("R", -1.0, "mouthSmileRight")):
        by = shape.get(name)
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
