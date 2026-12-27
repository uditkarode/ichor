"""Bottles and glasses with what is in them, for scripts that build scenes.

Each is one closed piece of glass with a wall as thick as it really is. Where a drink touches it there is a single surface
between both, so that light bends there as it does from one into the other. Lengths are in meters, y is up.
"""
import numpy as np

# The index of refraction of glass, and the share of light that is left after so many meters of it.
GLASS = 1.52
TINT = (0.88, 0.955, 0.92), 0.02
# What is in glasses: a name, the share of light that is left after so many meters, those meters, and its index.
WATER = ("water", (0.97, 0.985, 0.985), 0.06, 1.333)
RED_WINE = ("wine", (0.36, 0.012, 0.030), 0.022, 1.345)
WHITE_WINE = ("wine", (0.93, 0.84, 0.42), 0.05, 1.345)
BEER = ("beer", (0.95, 0.62, 0.10), 0.045, 1.345)


def curve(points):
    """A smooth line through (radius, height) points, with a point every third of a millimeter. After Barry and Goldman 1988."""
    p = np.asarray(points, np.float64)
    p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    t = np.concatenate([[0], np.cumsum(np.sqrt(np.linalg.norm(np.diff(p, axis=0), axis=1)))])
    out = []
    for i in range(1, len(p) - 2):
        n = max(int(np.ceil(np.linalg.norm(p[i + 1] - p[i]) / 0.0003)), 4)
        x = np.linspace(t[i], t[i + 1], n, endpoint=False)[:, None]
        mix = lambda a, b, ta, tb: a * ((tb - x) / (tb - ta)) + b * ((x - ta) / (tb - ta))
        a = [mix(p[i + k - 1], p[i + k], t[i + k - 1], t[i + k]) for k in range(3)]
        b = [mix(a[k], a[k + 1], t[i + k - 1], t[i + k + 1]) for k in range(2)]
        out.append(mix(b[0], b[1], t[i], t[i + 1]))
    line = np.concatenate([*out, p[-2:-1]])
    line[:, 0] = np.maximum(line[:, 0], 0)
    return line


def heading(line):
    """The direction of a line at each of its points."""
    way = np.gradient(line, np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]), axis=0)
    return way / np.linalg.norm(way, axis=1, keepdims=True)


def thinned(line, way, turn=5.0, longest=0.012):
    """Only the points of a line that its shape needs: one for each `turn` degrees or `longest` meters."""
    bend = np.degrees(np.arccos(np.clip((way[1:] * way[:-1]).sum(1), -1, 1)))
    long = np.linalg.norm(np.diff(line, axis=0), axis=1)
    keep, gone, bent = [0], 0.0, 0.0
    for i in range(1, len(line) - 1):
        gone, bent = gone + long[i - 1], bent + bend[i - 1]
        # A straight part ends where the next bend begins.
        if gone > longest or bent > turn or (gone > 0.002 and bent < 1.0 and bend[i] > 0.5):
            keep.append(i)
            gone, bent = 0.0, 0.0
    keep.append(len(line) - 1)
    return line[keep], way[keep]


def turned(line, way, sides):
    """Turns a line of (radius, height) around the y axis: places, normals, texture coordinates and triangles. The front is
    to the right of the way along the line, which `way` gives at each point."""
    line, way = thinned(line, way)
    a = np.linspace(0, 2 * np.pi, sides + 1)
    a[-1] = 0
    c, s = np.cos(a)[:, None], np.sin(a)[:, None]
    r, y, out, up = line[:, 0], line[:, 1], way[:, 1], -way[:, 0]
    flat = lambda *v: np.stack(np.broadcast_arrays(*v), 2).reshape(-1, len(v))
    uv = flat(np.linspace(0, 1, sides + 1)[:, None], np.linspace(0, 1, len(line)))
    n = len(line)
    i = (np.arange(sides)[:, None] * n + np.arange(n - 1)).ravel()[:, None]
    tris = np.concatenate([i + [0, 1, n], i + [1, n + 1, n]])
    pos = flat(c * r, y, s * r)
    area = np.linalg.norm(np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]]), axis=1)
    return pos, flat(c * out, up, s * out), uv, tris[area > 1e-13]


def vessel(outside, inside, level=None, sides=72, open_top=False):
    """The surfaces of a vessel as {part: (places, normals, texture coordinates, triangles)}. `outside` goes from the middle
    of its bottom up to the rim, and `inside` from the rim down to the middle. With something in it up to `level`, "wet" is
    where that touches the glass and "top" is its surface, which rises a little at the wall. `open_top` leaves "top" out,
    for a drink under foam."""
    line = np.concatenate([outside, inside])
    way = heading(line)
    way[0], way[-1] = (1, 0), (-1, 0)
    if level is None:
        return {"glass": turned(line, way, sides)}
    climb = 0.0 if open_top else 0.0016
    k = len(outside) + int(np.argmax(inside[:, 1] < level + climb))
    f = (level + climb - line[k, 1]) / (line[k - 1, 1] - line[k, 1])
    edge, bend = (line[k] + (line[k - 1] - line[k]) * f)[None], (way[k] + (way[k - 1] - way[k]) * f)[None]
    dry, wet = (np.concatenate([line[:k], edge]), np.concatenate([way[:k], bend])), (np.concatenate([edge, line[k:]]), np.concatenate([bend, way[k:]]))
    parts = {"glass": turned(*dry, sides), "wet": turned(wet[0][::-1], -wet[1][::-1], sides)}
    if not open_top:
        r = edge[0, 0]
        off = np.concatenate([np.linspace(0, 0.006, 61), np.linspace(0.006, r, 9)[1:]])
        steep = climb / 0.0015 * np.exp(-off / 0.0015)
        top, slope = np.stack([r - off, level + climb * np.exp(-off / 0.0015)], 1), np.stack([-np.ones_like(off), -steep], 1)
        parts["top"] = turned(top, slope / np.linalg.norm(slope, axis=1, keepdims=True), sides)
    return parts


def wine_glass(level=None):
    out = curve([
        (0, 0.0012), (0.020, 0.0010), (0.0300, 0.0004), (0.0318, 0.0011), (0.0305, 0.0024), (0.0225, 0.0050), (0.0140, 0.0105), (0.0085, 0.0210), (0.0062, 0.0360),
        (0.0053, 0.0530), (0.0055, 0.0700), (0.0066, 0.0835), (0.0095, 0.0930), (0.0165, 0.1015), (0.0255, 0.1115), (0.0325, 0.1245), (0.0355, 0.1385), (0.0350, 0.1540), (0.0330, 0.1710), (0.0313, 0.1848), (0.0308, 0.1854)
    ])
    into = curve([(0.0303, 0.1848), (0.0319, 0.1710), (0.0339, 0.1540), (0.0343, 0.1385), (0.0311, 0.1255), (0.0238, 0.1135), (0.0142, 0.1040), (0.0060, 0.0985), (0, 0.0970)])
    return vessel(out, into, level)


def bottle(level=None):
    out = curve([
        (0, 0.0140), (0.0110, 0.0115), (0.0220, 0.0045), (0.0290, 0.0004), (0.0335, 0.0012), (0.0356, 0.0050), (0.0360, 0.0120), (0.0360, 0.0400), (0.0360, 0.0800), (0.0360, 0.1200), (0.0360, 0.1600), (0.0360, 0.1900),
        (0.0350, 0.2020), (0.0310, 0.2130), (0.0235, 0.2210), (0.0175, 0.2275), (0.0149, 0.2360), (0.0141, 0.2500), (0.0135, 0.2700), (0.0132, 0.2840), (0.0141, 0.2856), (0.0144, 0.2885), (0.0138, 0.2915), (0.0143, 0.2940), (0.0142, 0.2975), (0.0128, 0.3000)
    ])
    into = curve([
        (0.0110, 0.2996), (0.0098, 0.2970), (0.0096, 0.2700), (0.0104, 0.2500), (0.0113, 0.2360), (0.0140, 0.2255), (0.0205, 0.2180), (0.0285, 0.2100), (0.0322, 0.2000), (0.0331, 0.1890),
        (0.0332, 0.1600), (0.0331, 0.1200), (0.0333, 0.0800), (0.0331, 0.0400), (0.0329, 0.0140), (0.0305, 0.0080), (0.0250, 0.0085), (0.0130, 0.0155), (0, 0.0185)
    ])
    return vessel(out, into, level, 96)


def tumbler(level=None):
    out = curve([(0, 0.0014), (0.0200, 0.0011), (0.0270, 0.0004), (0.0290, 0.0018), (0.0298, 0.0080), (0.0312, 0.0300), (0.0335, 0.0640), (0.0352, 0.0905), (0.0347, 0.0914)])
    into = curve([(0.0339, 0.0905), (0.0318, 0.0640), (0.0295, 0.0300), (0.0278, 0.0125), (0.0245, 0.0092), (0.0130, 0.0085), (0, 0.0082)])
    return vessel(out, into, level)


def beer_glass(level=None):
    out = curve([(0, 0.0016), (0.0200, 0.0012), (0.0262, 0.0004), (0.0282, 0.0020), (0.0288, 0.0120), (0.0300, 0.0400), (0.0322, 0.0850), (0.0342, 0.1200), (0.0355, 0.1470), (0.0350, 0.1479)])
    into = curve([(0.0341, 0.1470), (0.0326, 0.1200), (0.0305, 0.0850), (0.0281, 0.0400), (0.0266, 0.0170), (0.0230, 0.0128), (0.0120, 0.0118), (0, 0.0115)])
    return vessel(out, into, level, open_top=True)


def ashtray(level=None):
    out = curve([(0, 0.0016), (0.0300, 0.0012), (0.0390, 0.0004), (0.0425, 0.0020), (0.0450, 0.0100), (0.0475, 0.0220), (0.0480, 0.0275), (0.0465, 0.0300), (0.0445, 0.0303)])
    into = curve([(0.0420, 0.0290), (0.0385, 0.0180), (0.0350, 0.0110), (0.0290, 0.0082), (0.0150, 0.0076), (0, 0.0075)])
    return vessel(out, into, level)


def foam(level, high=0.014):
    """The head of a beer in `beer_glass`, which goes up from the drink's surface."""
    r = np.interp(level + high * 0.5, [0.017, 0.04, 0.085, 0.12, 0.147], [0.0266, 0.0281, 0.0305, 0.0326, 0.0341]) - 0.0002
    line = np.concatenate([[(r, level)], curve([(r, level + 0.0004), (r, level + high * 0.8), (r - 0.004, level + high * 0.97), (r * 0.5, level + high * 1.07), (0, level + high * 1.04)])])
    return turned(line, heading(line), 48)
