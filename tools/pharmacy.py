"""The green cross of a pharmacy: a case of painted metal in two steps, and a face of lamps that shows a pattern.

`cross(b, frame, at)` adds one to a bag, `MATERIALS` says what it is made of and `ALL` are the functions that make its
pictures. The lamps are 21 mm apart, so from across the street each is about two pixels wide.
"""
import colorsys

import numpy as np
from PIL import Image

HALF, ARM = 0.386, 0.165
# From the edge of the case to the inner frame, and to the lamps.
RIM, FRAME = 0.021, 0.057
LAMPS = 32

MATERIALS = {
    "cross_case": {"color": (0.004, 0.170, 0.115), "rough": 0.75},
    "cross_frame": {"color": (0.050, 0.056, 0.060), "rough": 0.7},
    "cross_arm": {"color": (0.002, 0.160, 0.098), "rough": 0.75},
    "cross_post": {"color": (0.42, 0.42, 0.42), "rough": 0.6},
    "cross": {"color": (0.006, 0.010, 0.006), "rough": 0.9, "glow": (1.0, 5.2, 1.0), "maps": {"glow": "cross"}},
}


def lamps(save):
    """The face of the cross with every lamp on it. No two lamps are alike in strength and color, and those along three
    slanted strokes are off."""
    rng = np.random.default_rng(11)
    per = 16
    y, x = np.mgrid[0:LAMPS, 0:LAMPS]
    left, down = (x + 0.5) / LAMPS, (y + 0.5) / LAMPS
    # The face runs from blue green on the left to yellow green on the right and below.
    hue = 0.385 - 0.060 * left - 0.028 * down + rng.normal(0, 0.012, x.shape)
    strength = np.clip(rng.normal(1.0, 0.24, x.shape), 0.45, 1.6) * (1 + 0.10 * np.sin(y * 1.9)) * (1 - 0.12 * (x % 8 == 7))
    strength[rng.random(x.shape) < 0.012] *= 0.2
    for first in (6.6, 13.2, 19.8):
        for k in range(10):
            # Each stroke goes down two lamps for every one that it goes to the left.
            row, col = 11 + k, int(round(first + 4.4 - k * 0.5))
            if first != 13.2 and k in (4, 5):
                continue
            strength[row, col] *= 0.03
    for first in (6, 20):
        strength[11, first - 1:first + 4] *= 0.05
    color = np.array([colorsys.hsv_to_rgb(h, 0.93, 1.0) for h in hue.ravel()]).reshape(LAMPS, LAMPS, 3) ** 2.2
    v, u = np.mgrid[0:LAMPS * per, 0:LAMPS * per]
    r = np.hypot((u + 0.5) / per % 1 - 0.5, (v + 0.5) / per % 1 - 0.5)
    dot = np.clip((0.47 - r) / 0.10, 0, 1) * (0.72 + 0.28 * np.clip(1 - r / 0.3, 0, 1)) + 0.05
    light = np.repeat(np.repeat(color * strength[..., None], per, 0), per, 1) * dot[..., None] * 0.62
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
        ("cross_frame", RIM, 0.0), ("cross_frame", RIM + 0.004, 0.018), ("cross_frame", FRAME - 0.006, 0.018), ("cross_frame", FRAME, 0.004),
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
        b.box("cross", frame, (x + p0, x + p1), (y + q0, y + q1), (0.0, 0.005), skip="aAhHo", uv=uv)
    b.box("cross_arm", frame, (x + HALF, wall), (y - 0.143, y + 0.150), (-0.062, -0.012), edge=0.003)
    b.box("cross_post", frame, (wall - 0.052, wall - 0.032), (y - 0.120, y + 0.150), (-0.012, -0.004), edge=0.002)
