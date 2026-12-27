"""The green cross of a pharmacy: a case of painted metal in two steps, and a face of lamps that shows a pattern.

`cross(b, frame, at)` adds one to a bag, `MATERIALS` says what it is made of and `ALL` are the functions that make its
pictures. The lamps are 21 mm apart, so from across the street each is about two pixels wide.
"""
import numpy as np
from PIL import Image

HALF, ARM = 0.386, 0.165
# From the edge of the case to the inner frame, and to the lamps.
RIM, FRAME = 0.021, 0.057
LAMPS = 32

MATERIALS = {
    "cross_case": {"color": (0.004, 0.170, 0.115), "rough": 0.75},
    "cross_frame": {"color": (0.050, 0.056, 0.060), "rough": 0.7},
    "cross_arm": {"color": (0.001, 0.195, 0.098), "rough": 0.75},
    "cross_post": {"color": (0.72, 0.70, 0.68), "rough": 0.6},
    "cross": {"color": (0.006, 0.010, 0.006), "rough": 0.9, "glow": (9.5, 9.5, 9.5), "maps": {"glow": "cross"}},
}


# Lamps that are off: columns and rows, each from the first to the last. They make three slanted strokes, the outer two with
# a bar at their top.
OFF = (
    ((6, 9), (11, 11)), ((10, 10), (12, 13)), ((9, 9), (14, 15)), ((8, 8), (17, 20)),
    ((17, 17), (11, 13)), ((16, 16), (14, 15)), ((15, 15), (16, 17)), ((14, 14), (18, 20)),
    ((20, 24), (11, 11)), ((25, 25), (12, 13)), ((23, 23), (14, 15)), ((22, 22), (17, 20)),
)


def lamps(save):
    """The face of the cross with every lamp on it. No two lamps are alike in strength and color."""
    rng = np.random.default_rng(11)
    per = 16
    y, x = np.mgrid[0:LAMPS, 0:LAMPS]
    left, down = (x + 0.5) / LAMPS, (y + 0.5) / LAMPS
    patches = np.repeat(np.repeat(rng.normal(0, 0.22, (LAMPS // 2, LAMPS // 2)), 2, 0), 2, 1)
    strength = np.clip(1.0 + patches + rng.normal(0, 0.26, x.shape), 0.35, 1.7)
    strength[rng.random(x.shape) < 0.008] *= 0.4
    for (c0, c1), (r0, r1) in OFF:
        strength[r0:r1 + 1, c0:c1 + 1] = 0.0
        # The light of a neighbor is half hidden.
        strength[r0:r1 + 1, c1 + 1] *= 0.35
    # From blue green on the left to yellow green below.
    vary = rng.normal(0, 0.012, (2, *x.shape))
    color = np.dstack([np.clip(0.002 + 0.020 * left + 0.055 * down**2 + vary[0], 0.0, 1), np.ones_like(left), np.clip(0.100 - 0.055 * left - 0.010 * down + vary[1], 0.02, 1)])
    v, u = np.mgrid[0:LAMPS * per, 0:LAMPS * per]
    r = np.hypot((u + 0.5) / per % 1 - 0.5, (v + 0.5) / per % 1 - 0.5)
    dot = np.clip((0.49 - r) / 0.10, 0, 1) * (0.75 + 0.25 * np.clip(1 - r / 0.3, 0, 1))
    light = np.repeat(np.repeat(color * strength[..., None], per, 0), per, 1) * dot[..., None] * 0.58
    save("cross", Image.fromarray((np.clip(light, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)), "bc7", True)


ALL = (lamps,)


def corners(half, arm):
    """The twelve corners of a cross, counterclockwise from the right."""
    h, t = half, arm
    return np.array([(h, -t), (h, t), (t, t), (t, h), (-t, h), (-t, t), (-h, t), (-h, -t), (-t, -t), (-t, -h), (t, -h), (t, -t)])


def cross(b, frame, at, wall):
    """A cross whose middle is `at` (along, up) in a frame, and the arm that holds it, which goes along to `wall`."""
    x, y = at
    loops = [
        ("cross_case", 0.0, -0.075), ("cross_case", 0.0, 0.0), ("cross_case", RIM, 0.0),
        ("cross_frame", FRAME, 0.0), ("cross_frame", FRAME, -0.006),
    ]
    for (_, i0, o0), (name, i1, o1) in zip(loops[:-1], loops[1:]):
        if i0 == i1 and o0 == o1:
            continue
        a, c = corners(HALF - i0, ARM - i0), corners(HALF - i1, ARM - i1)
        for k in range(12):
            n = (k + 1) % 12
            b.quad(name, *(frame.at(x + p[0], y + p[1], o) for p, o in ((a[k], o0), (a[n], o0), (c[n], o1), (c[k], o1))))
    h, t = HALF - FRAME, ARM - FRAME
    uv = lambda u, v, o: np.stack([(u - x) / (2 * h) + 0.5, 0.5 - (v - y) / (2 * h)], 1)
    for p0, p1, q0, q1 in ((-h, h, -t, t), (-t, t, t, h), (-t, t, -h, -t)):
        b.box("cross", frame, (x + p0, x + p1), (y + q0, y + q1), (-0.02, -0.006), skip="aAhHo", uv=uv)
    b.box("cross_arm", frame, (x + HALF, wall), (y - 0.143, y + 0.150), (-0.062, -0.012), edge=0.003)
    b.box("cross_post", frame, (wall - 0.082, wall - 0.062), (y - 0.120, y + 0.150), (-0.012, -0.004), edge=0.002)
