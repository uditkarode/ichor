"""Draws triangles on the processor: people for tools/joints.py, and parts of the body in a texture for tools/seated.py."""
import math

import numba
import numpy as np


@numba.njit(cache=True, fastmath=True)
def raster(points, tris, width, height):
    """`points` have pixels in x and y and a depth above zero in z. Returns which triangle is in front at each pixel, or -1,
    and the shares of its second and third corner there."""
    depth = np.full((height, width), 1e9, np.float32)
    ids = np.full((height, width), -1, np.int32)
    share = np.zeros((height, width, 2), np.float32)
    for f in range(len(tris)):
        a, b, c = points[tris[f, 0]], points[tris[f, 1]], points[tris[f, 2]]
        if a[2] < 0.02 or b[2] < 0.02 or c[2] < 0.02:
            continue
        area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(area) < 1e-12:
            continue
        x0, x1 = max(int(math.floor(min(a[0], b[0], c[0]))), 0), min(int(math.ceil(max(a[0], b[0], c[0]))), width - 1)
        y0, y1 = max(int(math.floor(min(a[1], b[1], c[1]))), 0), min(int(math.ceil(max(a[1], b[1], c[1]))), height - 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + 0.5 - a[0], y + 0.5 - a[1]
                u = (px * (c[1] - a[1]) - (c[0] - a[0]) * py) / area
                v = ((b[0] - a[0]) * py - px * (b[1] - a[1])) / area
                if u < 0 or v < 0 or u + v > 1:
                    continue
                z = 1 / ((1 - u - v) / a[2] + u / b[2] + v / c[2])
                if z < depth[y, x]:
                    depth[y, x], ids[y, x] = z, f
                    share[y, x, 0], share[y, x, 1] = u / b[2] * z, v / c[2] * z
    return ids, share


def blend(values, tris, ids, share):
    """The values of the corners at the pixels that a triangle covers."""
    seen = ids >= 0
    s = share[seen]
    s = np.stack([1 - s.sum(1), s[:, 0], s[:, 1]], 1)
    v = values[tris[ids[seen]]]
    return (v * s.reshape(s.shape + (1,) * (v.ndim - 2))).sum(1)


class Camera:
    def __init__(self, eye, target, degrees, width, height):
        self.eye = np.asarray(eye, float)
        ahead = np.asarray(target, float) - self.eye
        ahead /= np.linalg.norm(ahead)
        right = np.cross(ahead, (0, 1, 0))
        right /= np.linalg.norm(right)
        self.axes = np.stack([right, np.cross(ahead, right), ahead])
        self.zoom = height / 2 / math.tan(math.radians(degrees) / 2)
        self.width, self.height = width, height

    def project(self, p):
        q = (np.asarray(p, float) - self.eye) @ self.axes.T
        return np.stack([q[:, 0] / q[:, 2] * self.zoom + self.width / 2, q[:, 1] / q[:, 2] * self.zoom + self.height / 2, q[:, 2]], 1)

    def ray(self, x, y):
        d = np.array([(x - self.width / 2) / self.zoom, (y - self.height / 2) / self.zoom, 1.0]) @ self.axes
        return d / np.linalg.norm(d)

    def draw(self, pos, tris, uv, corners, picture):
        """A picture of a textured body without light."""
        p = self.project(pos)
        ids, share = raster(p, tris, self.width, self.height)
        out = np.full((self.height, self.width, 3), 200, np.uint8)
        at = blend(uv, corners, ids, share)
        size = np.array(picture.shape[1::-1])
        x, y = np.clip((at * size).astype(int), 0, size - 1).T
        out[ids >= 0] = np.clip((picture[y, x] / 255.0) ** 0.7 * 255, 0, 255)
        return out
