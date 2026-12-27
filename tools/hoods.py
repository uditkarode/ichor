"""A hood that hangs down the back of a jacket: a bag of cloth between the shoulders with a stitched band along its edge.

Its shape is a height over the back, in a chart of angles around a point inside the chest. Folds hang from one shoulder to
the other and are steeper above than below, as in cloth that slides down on itself.
"""
import numpy as np
from scipy import ndimage

from raster import blend, raster

MIDDLE = np.array([0.0, -0.14, 0.03])  # of the chart, from the joint of the neck: across, up and to the front
STEP, SIDE, LOW, HIGH = 0.5, 100.0, -60.0, 60.0  # degrees
ENDS, DEEP = 76.0, -40.0  # where the hood ends to the sides, and below
BAND, THICK = 0.027, 0.011  # meters
# How far up the hood a fold is, how high in meters, how much it slants, and where its waves begin.
FOLDS = ((0.27, 0.011, 0.10, 0.9), (0.50, 0.019, -0.12, 2.1), (0.76, 0.015, 0.07, 0.2))


def edge(side):
    """The angle of the lower edge."""
    return DEEP + (41 - DEEP) * (np.abs(side + 3) / (ENDS + 3)) ** 2.5 + 1.2 * np.sin(side * 0.09 + 1)


def noise(shape, wide, seed):
    a = ndimage.gaussian_filter(np.random.default_rng(seed).normal(size=shape), wide)
    return a / a.std()


def chart(at, tris):
    """How far a surface is from the middle of the chart in each direction, or 0."""
    p = at - MIDDLE
    far = np.linalg.norm(p, axis=1)
    side, up = np.degrees(np.arctan2(p[:, 0], -p[:, 2])), np.degrees(np.arcsin(np.clip(p[:, 1] / far, -1, 1)))
    shape = (int((HIGH - LOW) / STEP), int(2 * SIDE / STEP))
    tris = tris[(p[tris, 2] < 0.06).all(1)].astype(np.int64)
    ids, share = raster(np.stack([(side + SIDE) / STEP, (HIGH - up) / STEP, 3 - far], 1), tris, shape[1], shape[0])
    out = np.zeros(shape)
    out[ids >= 0] = blend(far, tris, ids, share)
    return out


def hung(at, jacket, collar):
    """The mesh of the hood that hangs from under a collar over a jacket, both triangles of `at`, which are points from the
    joint of the neck: points, normals, places in its picture, and triangles."""
    far, above = chart(at, jacket), chart(at, collar) > 0
    near = ndimage.distance_transform_edt(far == 0, return_distances=False, return_indices=True)
    # Cloth spans hollows.
    far = ndimage.gaussian_filter(ndimage.grey_closing(far[near[0], near[1]], (25, 25)), 4)
    nu, nv = 330, 130
    side = np.linspace(-ENDS, ENDS, nu)[None]
    lowest = np.where(above.any(0), HIGH - STEP * (above.shape[0] - np.argmax(above[::-1], 0)), 42.0)
    high = np.interp(side[0], np.arange(above.shape[1]) * STEP - SIDE, ndimage.gaussian_filter1d(lowest, 5))[None] + 4
    low = np.minimum(edge(side), high - 3)
    v = np.linspace(0, 1, nv)[:, None] ** 1.35
    up = low + (high - low) * v
    r = ndimage.map_coordinates(far, [(HIGH - up) / STEP - 0.5, np.broadcast_to((side + SIDE) / STEP - 0.5, up.shape)], order=1, mode="nearest")
    s = np.radians(up - low) * r / np.sqrt(1 + (np.gradient(low[0], side[0]) * np.cos(np.radians(up))) ** 2)
    ends = np.clip(1.04 - np.abs(side) / ENDS, 0, 1) ** 0.6
    round_ = np.clip(s / 0.009, 0, 1)
    off = THICK * np.sqrt(1 - (1 - round_) ** 2) * np.clip(1.6 * ends, 0, 1) - 0.004 - 0.008 * np.clip(1 - 3 * ends, 0, 1)
    off = off - 0.0035 * np.exp(-(((s - BAND) / 0.0035) ** 2)) + 0.010 * ends * np.clip((s - BAND) / 0.05, 0, 1)
    for where, tall, slant, start in FOLDS:
        x = np.radians(side)
        over = (v - where - slant * x - 0.035 * np.sin(3.1 * x + start)) * np.radians(high - low) * r
        off = off + tall * ends * (0.75 + 0.25 * np.sin(4.3 * x + 2 * start)) * np.exp(-((over / np.where(over > 0, 0.007, 0.021)) ** 2)) * round_
    off = off - 0.005 * np.exp(-(((side + 3 + 8 * v) / 1.1) ** 2)) * round_ + 0.0016 * noise(off.shape, (4, 11), 1) * round_ * ends
    # Its upper edge goes down into the crease below the collar.
    r = r + off - 0.030 * np.clip((v - 0.86) / 0.14, 0, 1) ** 2
    a, b = np.radians(side), np.radians(up)
    p = np.stack([r * np.cos(b) * np.sin(a), r * np.sin(b), -r * np.cos(b) * np.cos(a)], 2) + MIDDLE
    n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-12)
    turned = np.sum(n * (p - MIDDLE), 2).mean() < 0
    uv = np.stack([(np.broadcast_to(side, up.shape) + SIDE) / (2 * SIDE), (HIGH - up) / (HIGH - LOW)], 2)
    i = np.arange(nu * nv).reshape(nv, nu)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    tris = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    return p.reshape(-1, 3), (-n if turned else n).reshape(-1, 3), uv.reshape(-1, 2), tris[:, ::-1] if turned else tris


def melange(wide=2048):
    """Its yarn of light and dark fibers, with the seams, as a share of its color."""
    tall = int(wide * (HIGH - LOW) / (2 * SIDE))
    side, up = np.linspace(-SIDE, SIDE, wide)[None], np.linspace(HIGH, LOW, tall)[:, None]
    low, across = edge(side), 0.22 * np.cos(np.radians(up))
    s = np.radians(up - low) * 0.22 / np.sqrt(1 + (np.gradient(low[0], side[0]) * np.cos(np.radians(up))) ** 2)
    middle = np.radians(side + 3 + 8 * np.clip((up - low) / 65, 0, 1) ** 0.74) * across
    yarn = 1 + 0.07 * noise((tall, wide), (3.0, 0.8), 2) + 0.05 * noise((tall, wide), (9, 2), 3)
    lines = 0.45 * np.exp(-(((s - BAND) / 0.0011) ** 2)) + 0.4 * np.exp(-((middle / 0.0012) ** 2)) + 0.12 * np.exp(-(((s - BAND) / 0.004) ** 2))
    return np.clip(yarn, 0.5, 1.5) * (1 - lines)
