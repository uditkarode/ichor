"""Pictures of rooms with light in them, for the windows of tools/honore_night.py: homes as they look from the street below,
and shops. The rooms are made of boxes and balls, and their light is found by following paths."""
import numba
import numpy as np
from scipy.ndimage import gaussian_filter, zoom

from honore_textures import picture

PATHS, BOUNCES = 90, 4
FAR = 1e9


def heat(kelvin):
    """The color of something that glows from heat, as linear light with a luminance of one. After Wyman, Sloan and Shirley
    2013, "Simple Analytic Approximations to the CIE XYZ Color Matching Functions"."""
    w = np.arange(380, 781, 5.0)
    e = w**-5 / (np.exp(1.4388e7 / (w * kelvin)) - 1)
    lobe = lambda m, a, b: np.exp(-0.5 * ((w - m) / np.where(w < m, a, b)) ** 2)
    x = 1.056 * lobe(599.8, 37.9, 31.0) + 0.362 * lobe(442.0, 16.0, 26.7) - 0.065 * lobe(501.1, 20.4, 26.2)
    y = 0.821 * lobe(568.8, 46.9, 40.5) + 0.286 * lobe(530.9, 16.3, 31.1)
    z = 1.217 * lobe(437.0, 11.8, 36.0) + 0.681 * lobe(459.0, 26.0, 13.8)
    m = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    rgb = np.clip(m @ np.array([(e * x).sum(), (e * y).sum(), (e * z).sum()]), 0, None)
    return rgb / (rgb @ [0.2126, 0.7152, 0.0722])


@numba.njit(fastmath=True)
def hit(boxes, balls, o, d):
    """How far a ray goes and the thing it hits, counted through boxes and then balls."""
    best, what = FAR, -1
    for k in range(len(boxes)):
        near, far = -FAR, FAR
        for i in range(3):
            one = 1 / (d[i] if abs(d[i]) > 1e-7 else 1e-7)
            a, b = (boxes[k, i] - o[i]) * one, (boxes[k, 3 + i] - o[i]) * one
            near, far = max(near, min(a, b)), min(far, max(a, b))
        t = near if near > 1e-3 else far
        if near <= far and 1e-3 < t < best:
            best, what = t, k
    for k in range(len(balls)):
        a = b = 0.0
        c = -1.0
        for i in range(3):
            p, q = (o[i] - balls[k, i]) / balls[k, 3 + i], d[i] / balls[k, 3 + i]
            a, b, c = a + q * q, b + p * q, c + p * p
        root = b * b - a * c
        if root > 0:
            t = (-b - np.sqrt(root)) / a
            if t <= 1e-3:
                t = (-b + np.sqrt(root)) / a
            if 1e-3 < t < best:
                best, what = t, len(boxes) + k
    return best, what


@numba.njit(fastmath=True)
def somewhere():
    """A direction, each as likely as the others."""
    z, a = 2 * np.random.random() - 1, 2 * np.pi * np.random.random()
    r = np.sqrt(1 - z * z)
    return np.array([r * np.cos(a), r * np.sin(a), z])


@numba.njit(fastmath=True)
def look(boxes, balls, color, light, thin, lamps, o, d):
    """The light that comes back along a ray."""
    out, left = np.zeros(3), np.ones(3)
    for step in range(BOUNCES):
        t, k = hit(boxes, balls, o, d)
        if k < 0:
            break
        if light[k].sum() > 0:
            if step == 0:
                out += light[k]
            break
        p = o + d * t
        n = np.zeros(3)
        if k < len(boxes):
            most, axis = -1.0, 0
            for i in range(3):
                x = (2 * p[i] - boxes[k, i] - boxes[k, 3 + i]) / (boxes[k, 3 + i] - boxes[k, i])
                if abs(x) > most:
                    most, axis = abs(x), i
            n[axis] = 1.0
        else:
            q = k - len(boxes)
            n = (p - balls[q, :3]) / balls[q, 3:] ** 2
            n /= np.sqrt((n * n).sum())
        if (n * d).sum() > 0:
            n = -n
        # Half of the light on cloth comes through it.
        if thin[k] and np.random.random() < 0.5:
            n = -n
        o = p + n * 2e-3
        left = left * color[k]
        # One of the lamps, for all of them.
        m = lamps[np.random.randint(len(lamps))]
        e = balls[m, :3] + balls[m, 3] * somewhere() - o
        far = np.sqrt((e * e).sum())
        e /= far
        cosine = (n * e).sum()
        if cosine > 0:
            _, seen = hit(boxes, balls, o, e)
            if seen == len(boxes) + m:
                out += left * light[seen] * cosine * min(balls[m, 3] ** 2 / far**2, 0.25 if step == 0 else 0.01) * len(lamps)
        d = n + 0.999 * somewhere()
        d /= np.sqrt((d * d).sum())
    return out


@numba.njit(parallel=True, fastmath=True)
def render(boxes, balls, color, light, thin, lamps, h, w, window, eye):
    out = np.zeros((h, w, 3))
    for y in numba.prange(h):
        np.random.seed(y)
        for x in range(w):
            for _ in range(PATHS):
                u, v = (x + np.random.random()) / w, (y + np.random.random()) / h
                o = np.array([window[0] + (window[1] - window[0]) * u, window[3] + (window[2] - window[3]) * v, -1e-3])
                d = o - eye
                out[y, x] += look(boxes, balls, color, light, thin, lamps, o, d / np.sqrt((d * d).sum()))
    return out / PATHS


class Room:
    """A room `wide`, `high` and `deep` in meters, behind a window that is open towards +z at z = 0."""

    def __init__(self, wide, high, deep, wall, floor, ceiling):
        self.boxes, self.balls = [], []
        w, t = wide / 2, 0.05
        for lo, hi, color in (
            ((-w - t, 0, -deep - t), (w + t, high, -deep), wall), ((-w - t, 0, -deep), (-w, high, 0), wall), ((w, 0, -deep), (w + t, high, 0), wall),
            ((-w, -t, -deep), (w, 0, 0), floor), ((-w, high, -deep), (w, high + t, 0), ceiling),
        ):
            self.box(lo, hi, color)

    def box(self, lo, hi, color):
        self.boxes.append((*lo, *hi, *color))

    def ball(self, middle, radius, color, light=(0, 0, 0), thin=0):
        """A ball, or an egg with a radius for each direction. `light` is what a lamp shines, and light passes `thin` cloth."""
        self.balls.append((*middle, *np.broadcast_to(np.asarray(radius, np.float64), 3), *color, *light, thin))

    def picture(self, size, window, eye):
        """What is seen from `eye` through a window with `window` = (left, right, bottom, top)."""
        boxes, balls = np.array(self.boxes, np.float64), np.array(self.balls, np.float64)
        color = np.concatenate([boxes[:, 6:9], balls[:, 6:9]])
        light = np.concatenate([np.zeros((len(boxes), 3)), balls[:, 9:12]])
        thin = np.concatenate([np.zeros(len(boxes)), balls[:, 12]]) > 0
        return render(boxes[:, :6].copy(), balls[:, :6].copy(), color, light, thin, np.flatnonzero(balls[:, 9:12].sum(1)), *size, np.array(window, np.float64), np.array(eye, np.float64))


def finish(light, white):
    """Takes the grain of the paths out and makes `white` the brightest value."""
    light = np.minimum(light, 3 * white)
    soft = np.stack([gaussian_filter(light[..., c], 1.0) for c in range(3)], 2)
    return np.clip(zoom(soft, (2, 2, 1), order=1) / white, 0, 1)


def curtains(room, x0, x1, top, color, rng, z=-0.12):
    """Cloth in folds between two places."""
    n = max(int((x1 - x0) / 0.065), 1)
    for k in range(n):
        room.ball((x0 + (x1 - x0) * (k + 0.5) / n, top / 2, z + rng.uniform(-0.02, 0.02)), (0.040, top * 0.72, 0.07), color, thin=1)


def home(rng, wall, cloth, warm, kind):
    """A living room with a lamp, pictures and a bookcase."""
    high = 2.9
    room = Room(4.2, high, 4.6, wall, (0.22, 0.12, 0.06), (0.78, 0.76, 0.72))
    # A stucco edge below the ceiling, and a rose around the lamp.
    for lo, hi in (((-2.1, high - 0.16, -4.6), (2.1, high - 0.05, -4.5)), ((-2.1, high - 0.16, -4.6), (-2.0, high - 0.05, 0)), ((2.0, high - 0.16, -4.6), (2.1, high - 0.05, 0))):
        room.box(lo, hi, (0.80, 0.78, 0.74))
    x, z = rng.uniform(-0.25, 0.25), rng.uniform(-2.6, -1.8)
    room.ball((x, high, z), (0.32, 0.04, 0.32), (0.8, 0.78, 0.74))
    if kind == 0:
        # A chandelier with bulbs on a ring.
        for k in range(5):
            a = 2 * np.pi * (k + 0.3) / 5
            room.ball((x + 0.30 * np.cos(a), high - 0.62, z + 0.30 * np.sin(a)), 0.035, (0.8, 0.8, 0.8), np.array(warm) * 260)
            room.ball((x + 0.15 * np.cos(a), high - 0.70, z + 0.15 * np.sin(a)), (0.15 * abs(np.cos(a)) + 0.02, 0.02, 0.15 * abs(np.sin(a)) + 0.02), (0.4, 0.28, 0.12))
        room.box((x - 0.012, high - 0.72, z - 0.012), (x + 0.012, high, z + 0.012), (0.3, 0.2, 0.1))
    elif kind == 1:
        room.ball((x, high - 0.75, z), 0.20, (0.8, 0.8, 0.78), np.array(warm) * 34)
        room.box((x - 0.006, high - 0.6, z - 0.006), (x + 0.006, high, z + 0.006), (0.05, 0.05, 0.05))
    else:
        # Lamps on the wall.
        for a in (-0.75, 0.3):
            room.ball((a, 2.22, -4.45), 0.09, (0.8, 0.8, 0.78), np.array(warm) * 110)
            room.box((a - 0.02, 2.08, -4.6), (a + 0.02, 2.14, -4.45), (0.4, 0.28, 0.12))
    # Pictures in frames, and a bookcase.
    for k in range(rng.integers(2, 5)):
        a, c, s = rng.uniform(-1.6, 0.9), rng.uniform(1.55, 2.1), rng.uniform(0.25, 0.5)
        room.box((a - 0.03, c - 0.03, -4.6), (a + s + 0.03, c + s * 0.8 + 0.03, -4.57), (0.12, 0.08, 0.04) if k % 2 else (0.5, 0.38, 0.16))
        room.box((a, c, -4.6), (a + s, c + s * 0.8, -4.56), rng.uniform(0.05, 0.5, 3))
    side = rng.choice([-1, 1])
    room.box((min(side * 2.1, side * 1.78), 0, -3.4), (max(side * 2.1, side * 1.78), 2.35, -1.6), (0.30, 0.20, 0.11))
    for row in range(5):
        at = -3.35
        while at < -1.7:
            wide, tall = rng.uniform(0.03, 0.09), rng.uniform(0.22, 0.33)
            lo, hi = sorted((side * 1.80, side * 1.765))
            room.box((lo, 0.25 + 0.42 * row, at), (hi, 0.25 + 0.42 * row + tall, at + wide), rng.uniform(0.03, 0.5) * np.array([1.0, rng.uniform(0.4, 1), rng.uniform(0.2, 1)]))
            at += wide * rng.uniform(1.0, 2.2) + 0.02
    curtains(room, -0.68, rng.uniform(-0.45, -0.32), 2.7, cloth, rng)
    curtains(room, rng.uniform(0.32, 0.45), 0.68, 2.7, cloth, rng)
    return room


def homes(save):
    """Rooms as they look from the street below."""
    looks = (((0.62, 0.50, 0.34), (0.80, 0.66, 0.44), 2600), ((0.50, 0.52, 0.46), (0.70, 0.22, 0.14), 2900), ((0.72, 0.66, 0.56), (0.82, 0.79, 0.72), 2700), ((0.30, 0.36, 0.42), (0.62, 0.66, 0.74), 3300), ((0.40, 0.18, 0.12), (0.80, 0.72, 0.60), 2500), ((0.66, 0.68, 0.70), (0.30, 0.38, 0.34), 4000))
    for k, (wall, cloth, warm) in enumerate(looks):
        rng = np.random.default_rng(40 + k)
        light = home(rng, wall, cloth, heat(warm), k % 3).picture((224, 112), (-0.6, 0.6, 0.25, 2.55), (0.9, -4.5, 13.0))
        save(f"home_{k}", picture(finish(light, 2.2 * np.percentile(light.max(2), 80))), "bc7", True)


def doll(room, x, z, dress, rng):
    """A figure in a dress or a coat on a stand."""
    room.box((x - 0.012, 0.42, z - 0.012), (x + 0.012, 1.0, z + 0.012), (0.3, 0.3, 0.3))
    room.ball((x, 0.42, z), (0.17, 0.015, 0.17), (0.4, 0.4, 0.4))
    slim = rng.uniform(0.9, 1.1)
    room.ball((x, 1.55, z), (0.165 * slim, 0.27, 0.11), dress)
    room.ball((x, 1.28, z), (0.135 * slim, 0.32, 0.11), dress)
    room.ball((x, 1.02, z), (0.19 * slim, rng.uniform(0.34, 0.5), 0.15), dress)
    for s in (-1, 1):
        room.ball((x + s * 0.175 * slim, 1.42, z), (0.045, 0.36, 0.055), dress)
    room.ball((x, 1.84, z), (0.045, 0.09, 0.045), (0.62, 0.55, 0.47))
    room.ball((x, 1.99, z), (0.075, 0.115, 0.09), (0.62, 0.55, 0.47))


def shop(rng, wall, warm, kind):
    """A window of a shop with its goods in light from above, and the room behind them."""
    room = Room(4.6, 3.1, 4.5, wall, (0.30, 0.22, 0.15), (0.55, 0.54, 0.52))
    room.box((-2.3, 0, -1.25), (2.3, 0.40, 0), (0.42, 0.37, 0.31))
    room.box((-2.0, 2.90, -0.57), (2.0, 2.93, -0.53), (0.03, 0.03, 0.03))
    for x in np.linspace(-1.2, 1.3, 4):
        room.ball((x, 2.84, -0.55), 0.04, (0.8, 0.8, 0.8), np.array(warm) * 420)
    room.ball((-1.0, 2.75, -3.2), 0.12, (0.8, 0.8, 0.8), np.array(warm) * 60)
    room.ball((1.1, 2.75, -3.2), 0.12, (0.8, 0.8, 0.8), np.array(warm) * 60)
    colors = [(0.42, 0.02, 0.03), (0.02, 0.025, 0.05), (0.62, 0.56, 0.46), (0.03, 0.03, 0.03), (0.38, 0.22, 0.09), (0.05, 0.10, 0.07), (0.60, 0.60, 0.60), (0.45, 0.28, 0.30)]
    pick = lambda: colors[rng.integers(len(colors))]
    if kind == 0:
        for x in (-0.95, -0.2, 0.75):
            doll(room, x + rng.uniform(-0.1, 0.1), rng.uniform(-0.75, -0.45), pick(), rng)
        room.box((1.15, 0.4, -0.8), (1.45, 0.95, -0.45), (0.6, 0.57, 0.5))
        room.ball((1.3, 1.08, -0.62), (0.15, 0.12, 0.08), pick())
    else:
        # Shelves with bags and boxes, or with books and bottles.
        for y in (0.85, 1.3, 1.75, 2.2):
            room.box((-1.6, y, -1.2), (1.6, y + 0.025, -0.85), (0.35, 0.24, 0.14) if kind == 1 else (0.7, 0.7, 0.68))
            at = -1.55
            while at < 1.45:
                wide = rng.uniform(0.05, 0.10) if kind == 1 else rng.uniform(0.18, 0.32)
                tall = rng.uniform(0.18, 0.32)
                color = np.array(pick()) * rng.uniform(0.7, 1.2)
                if kind == 1 or rng.random() < 0.4:
                    room.box((at, y + 0.025, -1.12), (at + wide, y + 0.025 + tall, -0.95), color)
                else:
                    room.ball((at + wide / 2, y + 0.02 + tall * 0.36, -1.02), (wide / 2, tall * 0.4, 0.07), color)
                    room.ball((at + wide / 2, y + 0.02 + tall * 0.7, -1.02), (wide / 4, tall * 0.35, 0.012), color)
                at += wide + (rng.uniform(0.005, 0.03) if kind == 1 else rng.uniform(0.08, 0.3))
        room.box((-0.5, 0.4, -0.7), (0.5, 0.72, -0.35), (0.55, 0.5, 0.42))
        room.ball((0.0, 0.84, -0.52), (0.17, 0.13, 0.09), pick())
    # Racks with clothes on both sides of the room.
    for s in (-1, 1):
        for z in np.linspace(-4.0, -1.8, 16):
            room.box((s * 1.95 - 0.22, 0.75, z), (s * 1.95 + 0.22, 1.75 + rng.uniform(-0.1, 0.05), z + 0.06), np.array(pick()) * rng.uniform(0.6, 1.2))
    return room


def shops(save):
    """Shop windows from the street."""
    looks = (((0.62, 0.58, 0.50), 3000, 0), ((0.30, 0.20, 0.12), 2800, 1), ((0.66, 0.64, 0.60), 3300, 2), ((0.50, 0.50, 0.50), 3700, 0))
    for k, (wall, warm, kind) in enumerate(looks):
        rng = np.random.default_rng(60 + k)
        light = shop(rng, wall, heat(warm), kind).picture((176, 208), (-1.5, 1.5, 0.3, 2.85), (3.5, 1.6, 9.0))
        save(f"shop_{k}", picture(finish(light, 2.4 * np.percentile(light.max(2), 80))), "bc7", True)


def pharmacy(save):
    """The white shop beside the café: shelves full of small packs, in cool light."""
    rng = np.random.default_rng(77)
    room = Room(3.4, 3.3, 3.2, (0.78, 0.79, 0.80), (0.55, 0.55, 0.54), (0.80, 0.80, 0.80))
    for x in (-0.55, 0.65):
        for z in (-0.7, -2.0):
            room.ball((x, 3.16, z), 0.07, (0.8, 0.8, 0.8), np.array(heat(6000)) * 150)
    packs = [(0.75, 0.76, 0.78), (0.70, 0.73, 0.76), (0.10, 0.35, 0.55), (0.05, 0.42, 0.30), (0.70, 0.35, 0.12), (0.62, 0.10, 0.16), (0.74, 0.70, 0.55)]
    for y in np.arange(0.35, 2.7, 0.31):
        room.box((-1.7, y, -3.2), (1.7, y + 0.02, -2.86), (0.8, 0.8, 0.8))
        at = -0.9
        while at < 0.9:
            color, wide, tall = packs[rng.integers(len(packs))], rng.uniform(0.05, 0.10), rng.uniform(0.10, 0.22)
            for _ in range(rng.integers(2, 5)):
                room.box((at, y + 0.02, -3.1), (at + wide, y + 0.02 + tall, -2.92 + rng.uniform(-0.02, 0.02)), color)
                at += wide + 0.006
            at += rng.uniform(0.01, 0.05)
    # A counter with a screen on it.
    room.box((-0.15, 0, -2.0), (1.2, 1.02, -1.5), (0.72, 0.73, 0.74))
    room.box((0.12, 1.12, -1.8), (0.46, 1.36, -1.77), (0.02, 0.02, 0.02))
    room.box((0.27, 1.02, -1.8), (0.31, 1.12, -1.77), (0.02, 0.02, 0.02))
    light = room.picture((270, 72), (-0.36, 0.36, 0.3, 3.0), (0.2, 1.4, 7.0))
    save("bright", picture(finish(light, 1.25 * np.percentile(light.max(2), 85))), "bc7", True)
