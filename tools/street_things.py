"""What hangs and stands around a terrace, for tools/props.py: gas heaters, lamps, a sign post, a folding bicycle.

A heater has its origin in the middle of the plate at its lower end. The arms with lamps have the same origin and reach to
-z, so they go to the same place as the heater, each with a heading of its own.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import Akima1DInterpolator, PchipInterpolator
from scipy.ndimage import gaussian_filter

from props import FONTS, TITLE, Look, Part, fetch, noise, picture
from shapes import Bag, Frame, tilt, turn_y, unit


class Finish:
    """A look for shapes whose texture coordinates are meters. `tile` is how many meters its picture covers, across and up."""

    def __init__(self, name, base, rough, metal=0.0, tile=(1.0, 1.0), **more):
        self.look, self.tile = Look(name, base, rough, metal, **more), np.array(tile)


def parts_of(bag, finishes):
    return [Part(finishes[k].look, p, n, uv / finishes[k].tile, t) for k, (p, n, uv, t) in bag.merged().items()]


def slopes(high, across, up):
    """The normal map of heights in meters. `across` and `up` are how many meters the picture covers."""
    dx = (np.roll(high, -1, 1) - np.roll(high, 1, 1)) / 2 * high.shape[1] / across
    dy = (np.roll(high, -1, 0) - np.roll(high, 1, 0)) / 2 * high.shape[0] / up
    return picture(unit(np.dstack([-dx, dy, np.ones_like(high)])) * 0.5 + 0.5)


def shine(rough, metal):
    return picture(np.dstack([np.ones_like(rough), rough, np.broadcast_to(metal, rough.shape)]))


def grain(rng, shape, sigma):
    """Smooth noise with a spread of one that repeats from left to right."""
    a = gaussian_filter(rng.standard_normal(shape), sigma, mode=("reflect", "wrap"))
    return a / a.std()


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mixed(a, b, share):
    """From one color to another. Both can be pictures."""
    return np.asarray(a) * (1 - share[..., None]) + np.asarray(b) * share[..., None]


# --- Finishes


def spun(grooves, brim):
    """Sheet aluminium that was turned on a lathe, with streaks that point to the middle and soot there. The picture goes from
    the middle to the edge: `grooves` hold dirt, and the brim, which hands and brooms have rubbed, starts at `brim`."""
    rng, h, w = np.random.default_rng(1), 512, 2048
    v = np.linspace(0, 1, h)[:, None] * np.ones((1, w))
    streaks, fine = grain(rng, (h, w), (90, 1.2)), grain(rng, (h, w), (30, 0.6))
    rings, blots = grain(rng, (h, w), (0.9, 260)), grain(rng, (h, w), (26, 42))
    scuffs = np.clip(grain(rng, (h, w), (1.2, 9)) - 0.9, 0, 1.5)
    grit = np.clip(grain(rng, (h, w), (1.6, 1.6)) - 1.3, 0, 1.5)
    band = step(brim - 0.01, brim + 0.01, v)
    ditch = sum(np.exp(-(((v - g) / 0.011) ** 2)) for g in grooves)
    soot = (1 - step(0.05, 0.60, v + 0.05 * blots)) * 0.72 + 0.80 * ditch * (1 + 0.3 * blots)
    light = 0.185 + 0.050 * step(0.4, 0.75, v) + 0.085 * band + 0.07 * step(0.955, 0.975, v)
    light = light + (0.026 * streaks + 0.018 * fine) * (1 - 0.7 * band) + 0.006 * rings + 0.008 * blots + 0.09 * scuffs * band - 0.05 * grit * band
    light = np.clip(light * (1 - 0.70 * np.clip(soot, 0, 1.2)), 0.015, 0.55)
    dirt = np.clip(0.22 + 0.10 * blots + 0.55 * soot + 0.15 * band + 0.2 * grit, 0, 1)
    color = mixed(light[..., None] * [0.98, 0.99, 1.0], light[..., None] * [0.86, 0.82, 0.78], dirt)
    high = 0.0002 * blots + 0.000012 * streaks + 0.00001 * rings
    return dict(color=picture(color, True), orm=shine(np.clip(0.40 + 0.03 * streaks + 0.28 * dirt, 0.2, 0.9), 1 - 0.45 * dirt), normal=slopes(high, 2.51, 0.285))


def cast_paint(seed, rgb, tile, worn=1.0):
    """Thick paint on cast metal: small bumps, dust, streaks that ran down, a few chips."""
    rng, n = np.random.default_rng(seed), 1024
    bumpy = noise(rng, n, 190) + 0.8 * noise(rng, n, 95)
    dust, runs = noise(rng, n, 9) - 0.5, gaussian_filter(rng.standard_normal((n, n)), (60, 3), mode="wrap")
    runs /= runs.std()
    chips = np.clip((noise(rng, n, 52) - 0.97) * 14, 0, 1) * worn
    light = 1 + 0.30 * dust * worn + 0.045 * runs * worn + 0.05 * (noise(rng, n, 160) - 0.5)
    color = mixed(np.asarray(rgb) * light[..., None], (0.045, 0.034, 0.028), chips)
    high = 0.00014 * bumpy - 0.00012 * gaussian_filter(chips, 1.0, mode="wrap")
    return dict(color=picture(color, True), orm=shine(np.clip(0.50 + 0.5 * dust + 0.03 * runs, 0.3, 0.9), 0.0), normal=slopes(high, tile, tile))


def scorched(seed, rust, tile, burns=False):
    """Steel with fine holes that has been hot for years. When it burns, most light comes out of the holes, and some parts
    are hotter than others."""
    rng, n = np.random.default_rng(seed), 1024
    y, x = np.meshgrid(np.arange(n) / n * 112, np.arange(n) / n * 112, indexing="ij")
    row = np.floor(y)
    hole = np.hypot((x + 0.5 * (row % 2)) % 1 - 0.5, y % 1 - 0.5)
    open_ = 1 - step(0.24, 0.36, hole)
    old = 0.75 * step(0.60 - 0.30 * rust, 0.95 - 0.25 * rust, noise(rng, n, 12) * 0.6 + noise(rng, n, 60) * 0.4)
    runs = gaussian_filter(rng.standard_normal((n, n)), (70, 5), mode="wrap")
    light = 1 + 0.13 * runs / runs.std() + 0.6 * (noise(rng, n, 7) - 0.5)
    color = mixed(np.array([0.030, 0.029, 0.030]) * light[..., None], np.array([0.070, 0.036, 0.022]) * light[..., None], old)
    color = color * (1 - 0.85 * open_[..., None])
    out = dict(color=picture(color, True), orm=shine(np.clip(0.62 + 0.25 * old + 0.2 * open_, 0, 1), 0.0), normal=slopes(-0.0005 * open_ + 0.0002 * noise(rng, n, 90), tile, tile))
    if burns:
        heat = np.clip(0.75 + 0.9 * (noise(rng, n, 5) - 0.5) + 0.5 * (noise(rng, n, 22) - 0.5), 0.3, 1)
        out["lit"] = picture(np.repeat((heat * (0.22 + 0.78 * open_))[..., None], 3, 2) * np.stack([np.ones_like(heat), heat, heat], 2), True)
    return out


def old_brass():
    rng, n = np.random.default_rng(7), 256
    dark = step(0.30, 0.85, noise(rng, n, 9) * 0.4 + noise(rng, n, 50) * 0.6)
    color = mixed((0.40, 0.31, 0.18), (0.12, 0.092, 0.055), dark)
    return dict(color=picture(color, True), orm=shine(0.36 + 0.30 * dark, 1 - 0.35 * dark))


def scratched(seed, rgb, rough, metal, tile, much=1.0, up=False):
    """Paint or bare metal that hands, bags and other posters have rubbed for years."""
    rng, n = np.random.default_rng(seed), 1024
    img = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(img)
    for _ in range(int(130 * much)):
        x, y, a, r = rng.uniform(0, n), rng.uniform(0, n), rng.normal(np.pi / 2 if up else 0.3, 0.5), rng.exponential(60)
        d.line([(x, y), (x + r * np.cos(a), y + r * np.sin(a))], int(rng.uniform(40, 200)), 1)
    lines = gaussian_filter(np.asarray(img) / 255.0, 0.6)
    runs = gaussian_filter(rng.standard_normal((n, n)), (110, 4), mode="wrap")
    dust = noise(rng, n, 7) - 0.5 + 0.10 * runs / runs.std()
    color = np.asarray(rgb) * (1 + 0.55 * dust[..., None]) + 0.18 * lines[..., None]
    return dict(color=picture(color, True), orm=shine(np.clip(rough * (1 + 0.8 * dust) + 0.15 * lines, 0.05, 1), metal), normal=slopes(-0.00004 * lines + 0.00006 * noise(rng, n, 24), tile, tile))


def frosted():
    """Opal glass, with dust near the opening."""
    rng, n = np.random.default_rng(9), 256
    v = np.linspace(0, 1, n)[:, None]
    dust = np.clip(0.75 * np.exp(-v / 0.05) + 0.10 * np.exp(-(1 - v) / 0.12), 0, 1) * (0.6 + 0.8 * noise(rng, n, 20))
    return dict(color=picture(mixed((0.80, 0.735, 0.62), (0.50, 0.43, 0.33), np.clip(dust, 0, 1)), True))


# --- Shapes


def outline(sides, radius, corner, turn=0.0, n=5):
    """A polygon with round corners as points (x, z)."""
    out = []
    a = 2 * np.pi / sides
    for k in range(sides):
        way = k * a + turn
        middle = (radius - corner / np.cos(a / 2)) * np.array([np.cos(way), np.sin(way)])
        t = way + np.linspace(-a / 2, a / 2, n)
        out.append(middle + corner * np.stack([np.cos(t), np.sin(t)], 1))
    return np.concatenate(out)


def board(wide, high, corner, n=6):
    """A rectangle with round corners as points (x, z)."""
    out = []
    for k, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        t = (k + np.linspace(0, 1, n)) * np.pi / 2
        out.append(np.array([sx * (wide / 2 - corner), sz * (high / 2 - corner)]) + corner * np.stack([np.cos(t), np.sin(t)], 1))
    return np.concatenate(out)


def slab(b, material, line, low, high, edge=0.0008, turn=None, move=(0, 0, 0), top=None):
    """A flat plate with the outline `line` of points (x, z), between two heights, turned and moved. The edges are rounded.
    `top` is another material for its upper face, whose picture covers the plate once."""
    turn = np.eye(3) if turn is None else turn
    line = np.asarray(line)
    d = unit(np.roll(line, -1, 0) - np.roll(line, 1, 0))
    out = np.stack([d[:, 1], -d[:, 0]], 1)
    if np.sum(out * line) < 0:
        out = -out
    p, n, c = [], [], np.arange(len(line) + 1) % len(line)
    for y, inset, lean in ((low, edge, -0.8), (low + edge, 0.0, 0.0), (high - edge, 0.0, 0.0), (high, edge, 0.8)):
        q = line - out * inset
        p.append(np.stack([q[c, 0], np.full(len(c), y), q[c, 1]], 1))
        n.append(unit(np.stack([out[c, 0], np.full(len(c), lean), out[c, 1]], 1)))
    p, n = np.array(p), np.array(n)
    if np.sum(np.cross(p[1, 1] - p[1, 0], p[2, 0] - p[1, 0]) * n[1, 0]) < 0:
        p, n = p[:, ::-1], n[:, ::-1]
    b.sheet(material, p @ turn.T + np.asarray(move), None, n @ turn.T)
    size = np.ptp(line, axis=0)
    for y, s, m in ((low, -1.0, material), (high, 1.0, top or material)):
        q = line - out * edge
        ring = np.concatenate([[q.mean(0)], q])
        k = np.arange(1, len(q) + 1)
        tris = np.stack([np.zeros_like(k), k, np.roll(k, -1)], 1)
        pos = np.stack([ring[:, 0], np.full(len(ring), y), ring[:, 1]], 1)
        if np.cross(pos[tris[0, 1]] - pos[0], pos[tris[0, 2]] - pos[0])[1] * s < 0:
            tris = tris[:, ::-1]
        uv = (line.max(0) - ring) / size if m == top else ring
        b.add(m, pos @ turn.T + np.asarray(move), np.repeat((turn @ [0, s, 0])[None], len(ring), 0), uv, tris)


def bolt(b, material, at, way, radius=0.004, long=0.003):
    """The head of a bolt with six sides that looks along `way`."""
    up = unit(np.asarray(way, np.float64))
    x = unit(np.cross(up, [0.0, 1.0, 0.0] if abs(up[1]) < 0.9 else [1.0, 0.0, 0.0]))
    slab(b, material, outline(6, radius, radius * 0.08, n=2), 0.0, long, long * 0.15, np.stack([x, up, np.cross(x, up)], 1), at)


def smooth_line(points, n=40):
    """A smooth line through points."""
    p = np.asarray(points, np.float64)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    return Akima1DInterpolator(t, p)(np.linspace(0, t[-1], n))


def rise(points, n):
    """Points (radius, height) of a smooth outline through some of them, which are given as (height, radius)."""
    h, r = np.array(points).T
    y = np.linspace(h[0], h[-1], n)
    return [*zip(PchipInterpolator(h, r)(y), y)]


# --- The heater

BODY = [(0.1125, 0.0455), (0.130, 0.0495), (0.155, 0.0575), (0.180, 0.0645), (0.205, 0.0690), (0.2215, 0.0710)]
BELL = [(0.2255, 0.0720), (0.245, 0.0757), (0.280, 0.0865), (0.320, 0.1030), (0.350, 0.1160), (0.3725, 0.1250)]


def on_body(h):
    both = np.array(BODY + BELL)
    return PchipInterpolator(both[:, 0], both[:, 1])(h)


def heater():
    """A gas heater that hangs from a pipe: a dish of spun metal, a burner, and a body of painted cast metal."""
    b = Bag()
    # From the middle a slope, a groove, a bead, a groove, and the rolled edge.
    under = [(0.115, 0.5806), (0.18, 0.5665), (0.25, 0.5505), (0.31, 0.5355), (0.3395, 0.5274), (0.3430, 0.5284), (0.3490, 0.5268), (0.3535, 0.5235), (0.3570, 0.5195), (0.3605, 0.5165), (0.3650, 0.5148), (0.3690, 0.5150), (0.3720, 0.5168),
             (0.3745, 0.5168), (0.3775, 0.5135), (0.3820, 0.5098), (0.3885, 0.5075), (0.3945, 0.5080), (0.3985, 0.5105), (0.3998, 0.5135), (0.3990, 0.5150)]
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(under, axis=0), axis=1))])
    metal = spun([far[6] / far[-1], far[13] / far[-1]], far[8] / far[-1])
    b.turned("dish", under, sides=128, smooth=70)
    b.turned("dish_top", [(0.3990, 0.5150), (0.3960, 0.5170), (0.386, 0.5190), (0.352, 0.5310), (0.31, 0.5415), (0.18, 0.5725), (0.09, 0.5940), (0.045, 0.6000)], sides=128, smooth=70)
    # Small bends and dents in the dish.
    for m in ("dish", "dish_top"):
        for p, *_ in b.parts[m]:
            r, a = np.hypot(p[:, 0], p[:, 2]) / 0.4, np.arctan2(p[:, 2], p[:, 0])
            p[:, 1] += r**3 * (0.0030 * np.sin(2 * a + 0.6) + 0.0012 * np.sin(5 * a + 2) + 0.0030 * np.exp(-(((a - 2.2) / 0.13) ** 2)) - 0.0022 * np.exp(-(((a + 0.7) / 0.09) ** 2)))
    b.turned("black", [(0.045, 0.597), (0.050, 0.607), (0.078, 0.6085), (0.082, 0.611), (0.082, 0.616), (0.078, 0.619), (0.030, 0.622), (0.019, 0.624), (0.019, 0.640), (0.015, 0.644), (0.0, 0.644)], sides=40)
    # The burner stands in the body with a gap around it.
    b.turned("gap", [(0.121, 0.4255), (0.112, 0.427), (0.112, 0.4375), (0.127, 0.4375)], sides=64, smooth=20)
    b.turned("band", [(0.1262, 0.4375), (0.1290, 0.4388), (0.1292, 0.4500), (0.1274, 0.4515), (0.1274, 0.4535), (0.1288, 0.4550), (0.1290, 0.4680), (0.1272, 0.4695)], sides=96, smooth=50)
    b.turned("cage", [(0.1272, 0.4695), (0.1272, 0.4760)], sides=96)
    b.turned("cage", [(0.1272, 0.5020), (0.1284, 0.5030), (0.1284, 0.5060), (0.1272, 0.5070)], sides=96, smooth=50)
    # Each triangle that glows is a lamp to the engine, so these are few.
    for low, high in ((0.4760, 0.5020), (0.5070, 0.5850)):
        b.turned("burner_grid", [(0.1272, low), (0.1272, high)], sides=60)
    b.tube("band", [(0.1278 * np.cos(2.1), 0.4695, -0.1278 * np.sin(2.1)), (0.1278 * np.cos(2.1), 0.583, -0.1278 * np.sin(2.1))], 0.0011, 6)
    # The body, cast in three pieces.
    # The plate is round with two flat sides, and has a hole in the middle.
    t = np.linspace(0, 2 * np.pi, 73)[:-1]
    flat = np.minimum(0.0520, 0.0425 / np.maximum(np.abs(np.sin(t + np.radians(20))), 0.1))
    slab(b, "bare", np.stack([-flat * np.sin(t), flat * np.cos(t)], 1), 0.0, 0.0095, 0.0014)
    b.turned("gap", [(0.0060, -0.0002), (0.0, -0.0001)][::-1], sides=24)
    neck = [(0.0265, 0.0085), (0.0265, 0.0200), (0.0282, 0.0215), (0.0282, 0.0285), (0.0265, 0.0300), (0.0248, 0.0320), *rise([(0.034, 0.0246), (0.050, 0.0256), (0.069, 0.0300), (0.085, 0.0375), (0.100, 0.0455), (0.1045, 0.0478)], 14)]
    b.turned("paint", [*neck, (0.0496, 0.1052), (0.0502, 0.1078), (0.0496, 0.1102), (0.0462, 0.1118), (0.0455, 0.1125)], sides=72, smooth=48)
    b.turned("paint", [*rise(BODY, 16), (0.0700, 0.2222), (0.0716, 0.2228), (0.0726, 0.2242), (0.0716, 0.2256), (0.0708, 0.2262), *rise(BELL, 22)[1:], (0.1240, 0.3732), (0.1262, 0.3740), (0.1272, 0.3758), (0.1262, 0.3776), (0.1252, 0.3784), (0.1262, 0.3800), (0.1268, 0.4000), (0.1268, 0.4190), (0.1258, 0.4238), (0.1225, 0.4262), (0.1120, 0.4270)], sides=96, smooth=48)
    a = np.radians(-72)
    h = np.concatenate([np.linspace(0.114, 0.2215, 12), np.linspace(0.226, 0.372, 14)])
    b.tube("paint", np.stack([(on_body(h) - 0.0015) * np.cos(a), h, -(on_body(h) - 0.0015) * np.sin(a)], 1), 0.0022, 8)
    # A slot through which the flame is lit.
    s, u = np.meshgrid(np.linspace(-1, 1, 7), np.linspace(-1, 1, 17), indexing="ij")
    h = 0.2065 + 0.0042 * s
    r = on_body(h) + 0.0005
    t = a + u * (0.0175 - 0.0042 * (1 - np.sqrt(1 - 0.98 * s**2))) / r
    b.sheet("gap", np.stack([r * np.cos(t), h, -r * np.sin(t)], 2))
    for k in range(6):
        t = np.radians(25 + 60 * k)
        w = np.array([np.cos(t), 0, -np.sin(t)])
        bolt(b, "dark_steel", w * 0.1262 + (0, 0.399, 0), w, 0.0036, 0.0030)
        bolt(b, "dark_steel", w * 0.1286 + (0, 0.4615, 0), w, 0.0030, 0.0022)
    thermostat(b)
    # The gas comes through a hose from the pipe above. It hangs down behind the dish.
    loop = [(0.352 + 0.092 * np.cos(q), 0.545 + 0.080 * np.sin(q), -0.425) for q in np.radians(np.arange(10, -200, -30))]
    b.tube("hose", smooth_line([(0.010, 0.685, 0.0), (0.10, 0.690, -0.07), (0.28, 0.655, -0.24), (0.400, 0.610, -0.360), *loop, (0.230, 0.600, -0.365), (0.13, 0.632, -0.20), (0.05, 0.624, -0.05)], 120), 0.0085, 14)
    paint = cast_paint(2, (0.046, 0.050, 0.057), 0.265)
    return parts_of(b, {
        "dish": Finish("dish", (1, 1, 1), 1.0, 1.0, (2 * np.pi * 0.3998, far[-1]), **metal),
        "dish_top": Finish("dish_top", (0.8, 0.8, 0.8), 1.0, 1.0, (2 * np.pi * 0.399, -0.37), **metal),
        "cage": Finish("cage", (1, 1, 1), 1.0, tile=(0.402, 0.402), **scorched(3, 0.10, 0.402)),
        "burner_grid": Finish("burner_grid", (1, 1, 1), 1.0, tile=(0.402, 0.402), glow=(1.64, 0.1006, 0.0), shines="night", **scorched(3, 0.10, 0.402, True)),
        "band": Finish("band", (1, 1, 1), 1.0, tile=(0.405, 0.405), **scorched(4, 0.95, 0.405)),
        "paint": Finish("paint", (1, 1, 1), 1.0, tile=(0.2656, 0.2656), **paint),
        "bare": Finish("bare", (1, 1, 1), 1.0, tile=(0.2656, 0.2656), **cast_paint(5, (0.20, 0.197, 0.190), 0.265, 1.3)),
        "black": Finish("black", (0.012, 0.012, 0.013), 0.62), "gap": Finish("gap", (0.004, 0.004, 0.004), 0.95),
        "dark_steel": Finish("dark_steel", (0.10, 0.09, 0.085), 0.5, 0.6), "silver": Finish("silver", (0.80, 0.79, 0.76), 0.24, 1.0),
        "red": Finish("red", (0.20, 0.010, 0.009), 0.35), "hose": Finish("hose", (0.56, 0.265, 0.225), 0.65),
    })


def thermostat(b):
    """A black plate on the side of the body with a knob and a button, that looks to -x."""
    out = np.array([-np.cos(np.radians(6)), 0, np.sin(np.radians(6))])
    f = Frame((0, 0, 0), np.cross([0, 1, 0], out), out)
    b.box("black", f, (-0.0165, 0.0165), (0.106, 0.208), (0.0715, 0.0745), edge=0.0008)
    for s in (-1, 1):
        b.box("black", f, (s * 0.0165, s * 0.0145), (0.106, 0.208), (0.054, 0.0718), edge=0.0005)
        for h in (0.112, 0.202):
            bolt(b, "silver", f.at(s * 0.0105, h, 0.0745), out, 0.0021, 0.0012)
    b.tube("black", f.at(0.0, np.array([0.108, 0.101, 0.101, 0.106]), np.array([0.073, 0.066, 0.056, 0.047])), 0.0045, 8)
    turn = np.stack([f.along, out, np.cross(f.along, out)], 1)
    for h, line in ((0.158, [(0.0075, 0.0), (0.0075, 0.005)]), (0.1225, [(0.0072, 0.0), (0.0072, 0.006), (0.0050, 0.0064)])):
        b.turned("black", line, f.at(0.0, h, 0.0745), 24, turn=turn)
    # The knob has ribs for fingers.
    t = np.linspace(0, 2 * np.pi, 24 * 6 + 1)
    r = 0.0158 + 0.0006 * np.clip(np.cos(t * 24) * 1.6, -1, 1)
    rows = [np.stack([(r - e) * np.cos(t), np.full_like(t, y), -(r - e) * np.sin(t)], 1) for y, e in ((0.0045, 0.001), (0.0055, 0.0), (0.0225, 0.0002), (0.0240, 0.0014))]
    b.sheet("black", np.array(rows) @ turn.T + f.at(0.0, 0.158, 0.0745))
    b.turned("black", [(0.0148, 0.0240), (0.0135, 0.0240), (0.0130, 0.0232)], f.at(0.0, 0.158, 0.0745), 40, turn=turn)
    b.turned("silver", [(0.0130, 0.0232), (0.0122, 0.0240), (0.0, 0.0243)], f.at(0.0, 0.158, 0.0745), 40, turn=turn, smooth=60)
    b.box("black", f, (-0.0006, 0.0006), (0.1635, 0.1695), (0.0987, 0.0991))
    b.turned("red", [(0.0049, 0.0060), (0.0049, 0.0115), (0.0040, 0.0127), (0.0, 0.0131)], f.at(0.0, 0.1225, 0.0745), 20, turn=turn, smooth=60)


def heater_bars():
    """Two flat bars that stand on the plate of a heater without lamps."""
    b = Bag()
    for s in (-1, 1):
        # They lean outwards and meet the body where it is wider.
        lean = tilt((1, 0, 0), s * 7.5)
        turn, at = lean @ np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]]), lambda x, y, z=0.0: lean @ [x, y, s * z] + (0, 0.0085, s * 0.0420)
        slab(b, "bare", board(0.0285, 0.162, 0.002, 3), -0.0016, 0.0016, 0.0005, turn, at(0, 0.081))
        for o in (-1, 1):
            b.turned("gap", [(0.0052, 0.0), (0.0, 0.0001)], at(0.0015, 0.150, o * 0.00165), 20, turn=lean @ tilt((1, 0, 0), s * 90 * o))
        bolt(b, "silver", at(0.0, 0.046, 0.0016), lean @ [0, 0, s], 0.0050, 0.0035)
        b.box("bare", Frame((0, 0, s * 0.036), (1, 0, 0), (0, 0, 1)), (-0.0142, 0.0142), (0.0085, 0.0115), (-0.007, 0.005), edge=0.0005)
    return parts_of(b, {
        "bare": Finish("bare", (1, 1, 1), 1.0, tile=(0.2656, 0.2656), **cast_paint(5, (0.20, 0.197, 0.190), 0.265, 1.3)),
        "gap": Finish("gap", (0.006, 0.006, 0.006), 0.95), "silver": Finish("silver", (0.55, 0.54, 0.52), 0.32, 1.0),
    })


# --- Lamps on arms

LAMP = np.array([0.0, 0.0, -0.122])


def arm(b):
    """An arm of square steel from below the plate of the heater, the cable of the lamp, and the lower cup of its holder."""
    slab(b, "arm", board(0.0095, 0.104, 0.001, 2), -0.0045, 0.0040, 0.0008, tilt((1, 0, 0), 6), (0.0, 0.0, -0.074))
    bolt(b, "steel", (0.0, 0.0095, -0.037), (0, 1, 0), 0.0045, 0.004)
    b.tube("cable", smooth_line([(0.0045, 0.010, -0.119), (0.0100, -0.004, -0.1165), (0.0125, -0.018, -0.1085), (0.0120, -0.027, -0.097), (0.0105, -0.0285, -0.086), (0.0090, -0.0235, -0.076), (0.0075, -0.0165, -0.067), (0.0055, -0.0115, -0.058), (0.0030, -0.0085, -0.048)], 48), 0.0024, 10)
    bolt(b, "brass", LAMP + (0, 0.0045, 0), (0, 1, 0), 0.0082, 0.007)
    b.turned("brass", [(0.0085, 0.0105), (0.0150, 0.0112), (0.0215, 0.0135), (0.0262, 0.0170), (0.0272, 0.0192), (0.0262, 0.0210), (0.0238, 0.0210), (0.0215, 0.0180), (0.0100, 0.0150)], LAMP, 40)


def ribs(b, line, count, radius):
    """Curved bars around the axis of the lamp, along a line of (radius, height)."""
    line = np.array(line)
    for k in range(count):
        t = 2 * np.pi * (k + 0.5) / count
        b.tube("brass", np.stack([line[:, 0] * np.cos(t), line[:, 1], -line[:, 0] * np.sin(t)], 1) + LAMP, radius, 6)


def lamp_finishes():
    # The light in the opal glass is that of a weak bulb. By day it stands for the sun that is scattered in the glass.
    return {
        "arm": Finish("arm", (0.24, 0.236, 0.226), 0.5),
        "brass": Finish("brass", (1, 1, 1), 1.0, 1.0, (0.06, 0.06), **old_brass()), "steel": Finish("steel", (0.60, 0.58, 0.55), 0.35, 1.0),
        "cable": Finish("cable", (0.66, 0.65, 0.61), 0.6), "black": Finish("black", (0.008, 0.008, 0.008), 0.6),
        "opal": Finish("opal", (1, 1, 1), 0.22, tile=(2 * np.pi * 0.074, 0.22), glow=(1.05, 0.514, 0.1944), **frosted()),
    }


def lamp_arm():
    """An arm with a globe of opal glass in a holder of brass."""
    b = Bag()
    arm(b)
    ribs(b, [(0.0250, 0.0195), (0.0268, 0.0225), (0.0272, 0.0265)], 9, 0.0018)
    b.turned("brass", [(0.0262, 0.0240), (0.0288, 0.0244), (0.0304, 0.0262), (0.0308, 0.0295), (0.0320, 0.0325), (0.0315, 0.0340), (0.0295, 0.0340), (0.0282, 0.0315), (0.0272, 0.0285), (0.0262, 0.0240)], LAMP, 48)
    for k in range(3):
        t = 2 * np.pi * k / 3 + 0.5
        w = np.array([np.cos(t), 0, -np.sin(t)])
        b.tube("brass", [LAMP + (0, 0.0275, 0) + w * 0.030, LAMP + (0, 0.0275, 0) + w * 0.0375], 0.0014, 8)
        b.ball("brass", LAMP + (0, 0.0275, 0) + w * 0.0385, 0.0030, 12)
    b.turned("black", [(0.0125, 0.0140), (0.0125, 0.0310)], LAMP, 20)
    q = np.linspace(np.arcsin(0.0255 / 0.0715), np.pi, 24)
    globe = [(0.0248, 0.0280), (0.0248, 0.0340), (0.0250, 0.0360), *zip(0.0715 * np.sin(q), 0.1050 - 0.0715 * np.cos(q))]
    b.turned("opal", globe, LAMP, 56, smooth=60)
    return parts_of(b, lamp_finishes())


def lamp_arm_bare():
    """An arm whose lamp has lost its globe."""
    b = Bag()
    arm(b)
    ribs(b, [(0.0250, 0.0190), (0.0240, 0.0260), (0.0200, 0.0340), (0.0155, 0.0395), (0.0130, 0.0425)], 8, 0.0022)
    b.turned("brass", [(0.0222, 0.0265), (0.0245, 0.0268), (0.0245, 0.0288), (0.0222, 0.0290), (0.0222, 0.0265)], LAMP, 40)
    b.turned("brass", [(0.0120, 0.0405), (0.0150, 0.0410), (0.0152, 0.0445), (0.0128, 0.0460), (0.0118, 0.0470), (0.0128, 0.0480), (0.0118, 0.0493), (0.0128, 0.0505), (0.0118, 0.0517), (0.0128, 0.0530), (0.0128, 0.0550), (0.0104, 0.0555), (0.0100, 0.0465)], LAMP, 36, smooth=80)
    b.turned("black", [(0.0120, 0.0140), (0.0120, 0.0410)], LAMP, 20)
    b.turned("black", [(0.0102, 0.0470), (0.0, 0.0465)], LAMP, 20)
    return parts_of(b, lamp_finishes())


# --- The sign post


def torn(rng, w, h, rough=0.05, n=90):
    """The outline of a piece of paper with torn edges, in pixels."""
    t = np.linspace(0, 4, n, endpoint=False)
    k = np.floor(t).astype(int)
    c = np.array([(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)], np.float64)
    p = c[k] + (c[k + 1] - c[k]) * (t - k)[:, None]
    wobble = np.cumsum(rng.standard_normal((n, 2)), 0)
    wobble = (wobble - np.linspace(0, 1, n)[:, None] * wobble[-1]) * rough * 0.35 + rng.standard_normal((n, 2)) * rough * 0.18
    p = 0.5 + (p - 0.5) * (1 - 2.2 * rough) + wobble
    return [tuple(q) for q in np.clip(p, 0.004, 0.996) * [w, h]]


def lettering(size):
    path, sha = TITLE
    return ImageFont.truetype(fetch(sha[:12], [(FONTS + path, "font.ttf")], sha)[0], int(size))


def cut_out(w, h, shape, fill, draw):
    """A picture with the color `fill` that `draw` draws on, inside a mask that `shape` draws."""
    img, mask = Image.new("RGB", (w, h), fill), Image.new("L", (w, h), 0)
    shape(ImageDraw.Draw(mask))
    draw(ImageDraw.Draw(img), img)
    img.putalpha(mask)
    return img


def tag(d, rng, w, h, ink, width):
    """What someone wrote with a thick pen in one go."""
    t = np.linspace(0, 1, 60)
    x = 0.18 + 0.62 * t + 0.10 * np.sin(17 * t + rng.uniform(0, 6))
    y = 0.5 + 0.22 * np.sin(23 * t + rng.uniform(0, 6)) * (1 - 0.5 * t)
    d.line([*zip(x * w, y * h)], ink, width, joint="curve")
    d.line([(0.2 * w, 0.74 * h), (0.8 * w, 0.68 * h)], ink, width)


def stickers():
    """What is stuck on the post, as pictures with a mask, and one picture with all of them."""
    rng = np.random.default_rng(21)
    full = lambda w, h, r=0: (lambda m: m.rounded_rectangle((1, 1, w - 2, h - 2), r, 255))

    def words(d, img):
        for k, word in enumerate(("PAS", "DE", "PUB")):
            d.text((90, 8 + 58 * k), word, (225, 222, 214), lettering(62), "mt")
        d.rectangle((14, 66, 166, 70), (225, 222, 214))

    def letters(d, img):
        for k, (c, x) in enumerate(zip("ZOUK", (12, 88, 168, 246))):
            for r, ink in ((9, (20, 16, 40)), (5, (235, 225, 210)), (0, ((214, 40, 52), (240, 176, 28), (40, 120, 190), (226, 92, 40))[k])):
                d.text((x + 4 * k, 4 + (k % 2) * 10), c, ink, lettering(130), stroke_width=r, stroke_fill=ink)

    def orange(d, img):
        for k in range(4):
            d.line((18, 40 + 26 * k, 150 - 25 * (k % 3), 40 + 26 * k), (196, 136, 82), 6)

    def label(d, img):
        d.ellipse((6, 232, 66, 292), (30, 58, 150))
        d.polygon([(20, 270), (36, 244), (52, 270)], (235, 235, 240))
        turned_ = Image.new("RGB", (212, 60), (150, 148, 152))
        ImageDraw.Draw(turned_).text((4, 4), "NE PAS PEINDRE", (34, 48, 120), lettering(38))
        img.paste(turned_.rotate(90, expand=True), (6, 8))

    def ticket(d, img):
        for k in range(3):
            d.text((14, 20 + 74 * k), ("CE SOIR", "LIVE", "0-24 H")[k], (236, 234, 226), lettering(62))
        d.rectangle((0, 90, 240, 96), (236, 234, 226))
        d.polygon([(0, 210), (240, 170), (240, 300), (0, 300)], (228, 224, 214))

    def figure(d, img):
        # Someone in a coat before a white wall, as a copying machine prints it.
        d.rectangle((0, 0, 200, 40), (24, 24, 24))
        d.text((100, 4), "RETOUR", (230, 228, 220), lettering(30), "mt")
        d.polygon([(30, 440), (44, 236), (78, 196), (122, 196), (158, 240), (172, 440)], (26, 26, 28))
        d.polygon([(88, 196), (112, 196), (104, 330)], (214, 212, 205))
        d.ellipse((66, 96, 134, 190), (150, 148, 142))
        d.pieslice((58, 78, 142, 184), 170, 370, (16, 16, 18))
        d.ellipse((80, 134, 92, 142), (22, 22, 24))
        d.ellipse((108, 134, 120, 142), (22, 22, 24))
        d.line((88, 168, 112, 166), (40, 38, 38), 4)
        y, x = np.mgrid[0:440, 0:200]
        dots = 0.5 + 0.25 * (np.sin((x + y) * 1.1) + np.sin((x - y) * 1.1))
        a = np.asarray(img.convert("L")) / 255.0
        a = np.clip((a - 0.5) * 1.5 + 0.5 + (dots - 0.5) * 0.7 * (np.abs(a - 0.5) < 0.42), 0.04, 0.90)
        img.paste(Image.fromarray((a * 255).astype(np.uint8)).convert("RGB"))

    def stencil(d, img):
        for k in range(4):
            d.polygon([(0, 20 + 88 * k), (110, 4 + 88 * k), (70, 48 + 88 * k), (160, 60 + 88 * k), (0, 74 + 88 * k)], (18, 15, 14))
            d.ellipse((96, 30 + 88 * k, 128, 62 + 88 * k), (236, 140, 24))

    made = {
        "words": cut_out(180, 190, full(180, 190), (20, 20, 22), words),
        "letters": cut_out(330, 160, full(330, 160, 14), (66, 30, 92), letters),
        "orange": cut_out(180, 180, full(180, 180), (216, 160, 106), orange),
        "label": cut_out(72, 300, full(72, 300, 6), (150, 148, 152), label),
        "ticket": cut_out(240, 300, lambda m: m.polygon(torn(rng, 240, 300, 0.07), 255), (26, 25, 27), ticket),
        "figure": cut_out(200, 440, full(200, 440), (222, 219, 210), figure),
        "oval": cut_out(220, 290, full(220, 290, 60), (222, 220, 212), lambda d, img: tag(d, rng, 220, 290, (30, 30, 34), 9)),
        "scrap": cut_out(170, 380, lambda m: [m.polygon([(x * 0.9, y * f + at) for x, y in torn(rng, 170, 380, 0.13)], 255) for f, at in ((0.5, 0), (0.42, 200))], (214, 208, 196), lambda d, img: tag(d, rng, 170, 380, (120, 112, 104), 4)),
        "stencil": cut_out(160, 360, lambda m: m.polygon(torn(rng, 160, 360, 0.03), 255), (226, 112, 20), stencil),
        "round": cut_out(210, 210, lambda m: m.ellipse((2, 2, 208, 208), 255), (226, 225, 220), lambda d, img: [tag(d, rng, 210, 210, (36, 34, 40), 7), d.ellipse((14, 14, 196, 196), None, (60, 58, 66), 4)]),
    }
    sheet, where, x, y, row = Image.new("RGBA", (1024, 1024)), {}, 0, 0, 0
    for name, img in sorted(made.items(), key=lambda k: -k[1].height):
        if x + img.width > 1024:
            x, y, row = 0, y + row + 8, 0
        # Rain and sun have taken some of the ink.
        a = np.asarray(img).astype(np.float32)
        worn = noise(rng, 512, 26)[:a.shape[0], :a.shape[1], None]
        a[..., :3] = a[..., :3] * (0.80 + 0.12 * worn) + 26 * worn
        a[..., 3] *= worn[..., 0] > 0.14
        sheet.paste(Image.fromarray(a.clip(0, 255).astype(np.uint8)), (x, y))
        where[name] = (np.array([x, y]) / 1024, np.array([img.width, img.height]) / 1024)
        x, row = x + img.width + 8, max(row, img.height)
    # Between the pieces the color goes on, so that the edges stay clean when they are far away.
    a = np.asarray(sheet).astype(np.float32)
    k = a[..., 3:] / 255
    spread = np.dstack([gaussian_filter(a[..., c] * k[..., 0], 4) for c in range(3)]) / np.maximum(gaussian_filter(k[..., 0], 4), 1e-3)[..., None]
    a[..., :3] = np.where(k > 0, a[..., :3], spread)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8)), where


def around(b, material, place, radius, way, h, wide, high, lean=0.0):
    """A sticker around the post. `way` is the heading that its middle looks to, `lean` turns it on the surface."""
    (u0, v0), (du, dv) = place
    s, t = np.meshgrid(np.linspace(-0.5, 0.5, 15), np.linspace(-0.5, 0.5, 9))
    c, n = np.cos(np.radians(lean)), np.sin(np.radians(lean))
    a, y = s * wide * c - t * high * n, s * wide * n + t * high * c
    q = np.radians(way) - a / radius
    out = np.stack([np.sin(q), np.zeros_like(q), -np.cos(q)], 2)
    b.sheet(material, out * radius + np.stack([np.zeros_like(y), h + y, np.zeros_like(y)], 2), np.stack([u0 + (s + 0.5) * du, v0 + (0.5 - t) * dv], 2), out)


def flat(b, material, place, at, wide, high, lean=0.0):
    """A sticker on something flat that looks to +z."""
    (u0, v0), (du, dv) = place
    r = tilt((0, 0, 1), lean)
    p = np.array([(-wide, -high, 0), (wide, -high, 0), (wide, high, 0), (-wide, high, 0)]) / 2
    b.quad(material, *(p @ r.T + np.asarray(at)), uv=[(u0, v0 + dv), (u0 + du, v0 + dv), (u0 + du, v0), (u0, v0)])


def no_parking():
    n = 1024
    img = Image.new("RGB", (n, n), (172, 20, 28))
    d = ImageDraw.Draw(img)
    d.ellipse((14, 14, n - 14, n - 14), (232, 232, 230))
    d.ellipse((30, 30, n - 30, n - 30), (172, 20, 28))
    d.ellipse((130, 130, n - 130, n - 130), (22, 62, 150))
    d.line((215, 215, n - 215, n - 215), (172, 20, 28), 100)
    return img.resize((512, 512), Image.LANCZOS)


def exception():
    img = Image.new("RGB", (512, 224), (228, 228, 224))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, 503, 215), 24, None, (24, 24, 26), 5)
    for k, line in enumerate(("SAUF LIVRAISONS", "8 H - 11 H")):
        d.text((256, 62 + 92 * k), line, (24, 24, 26), lettering((62, 66)[k]), "mm")
    return img


POLE = 0.0300


def sign_post():
    """A post with a round sign and a plate below it, which look to -z, and with what people have stuck on it."""
    b = Bag()
    b.turned("pole", [(POLE, 0.0), (POLE, 2.868)], sides=48)
    b.turned("cap", [(POLE, 2.861), (POLE + 0.0022, 2.862), (POLE + 0.0022, 2.879), (POLE - 0.001, 2.884), (0.0, 2.888)], sides=32, smooth=50)
    b.turned("foot", [(0.075, 0.0), (0.074, 0.006), (0.040, 0.010), (0.034, 0.022), (POLE, 0.024)], sides=32, smooth=60)
    face, back = tilt((1, 0, 0), -90), tilt((1, 0, 0), 90)
    front = -POLE - 0.034
    # The round sign: a disc whose edge is bent back.
    ring = np.linspace(0, 2 * np.pi, 97)[:-1]
    slab(b, "back", 0.2245 * np.stack([np.cos(ring), np.sin(ring)], 1), 0.0, 0.0015, 0.0004, face, (0.010, 2.619, front), top="parking")
    b.turned("rim", [(0.2235, 0.0), (0.2300, 0.0), (0.2322, 0.0018), (0.2322, 0.0165), (0.2308, 0.0180), (0.2278, 0.0180), (0.2265, 0.0165), (0.2262, 0.0035), (0.2235, 0.0030)], (0.010, 2.619, front - 0.0018), 128, turn=back, smooth=40)
    # The plate, with a bent edge as well.
    line, inner = board(0.520, 0.226, 0.034, 8), board(0.512, 0.218, 0.031, 8)
    slab(b, "back", line, 0.0, 0.0015, 0.0004, face, (-0.018, 2.277, front), top="hours")
    g = lambda q, z: np.concatenate([np.concatenate([q, q[:1]]), np.full((len(q) + 1, 1), z)], 1)
    rows = np.array([g(line, 0.0), g(line, 0.013), g(inner, 0.013), g(inner, 0.0015)])
    for i in range(3):
        b.sheet("back", rows[[i + 1, i]] + (-0.018, 2.277, front))
    for h, long, tall in ((2.819, 0.15, 0.030), (2.419, 0.15, 0.030), (2.280, 0.315, 0.034)):
        rail(b, h, long, tall, front)
    # A clamp that once held something, with its arm to the side, and one more band.
    for h in (0.795, 0.760):
        clamp(b, h, POLE)
    slab(b, "zinc", np.array([(0.030, -0.018), (0.112, -0.034), (0.118, -0.028), (0.118, 0.020), (0.100, 0.024), (0.030, 0.012)]), -0.0014, 0.0014, 0.0004, back, (0, 0.782, 0.012))
    bolt(b, "zinc", (0.092, 0.782, 0.0134), (0, 0, 1), 0.006, 0.005)
    clamp(b, 1.060, POLE)
    sheet, at = stickers()
    r = POLE + 0.0004
    for name, way, h, wide, high, lean in (
        ("ticket", 184, 2.045, 0.066, 0.092, 22), ("figure", 172, 1.892, 0.066, 0.146, 0), ("oval", 186, 1.640, 0.066, 0.090, 3),
        ("scrap", 212, 1.510, 0.060, 0.160, -4), ("stencil", 158, 1.375, 0.078, 0.255, 1), ("round", 188, 1.205, 0.068, 0.068, 12),
        ("words", 60, 1.60, 0.070, 0.074, -5), ("letters", 20, 1.42, 0.110, 0.053, 4), ("round", -40, 1.72, 0.050, 0.050, 0), ("oval", 100, 1.15, 0.055, 0.072, -8), ("orange", -80, 1.50, 0.050, 0.050, 5),
    ):
        around(b, "stickers", at[name], r, way, h, wide, high, lean)
    r = POLE + 0.0007
    around(b, "stickers", at["scrap"], r, 176, 1.525, 0.040, 0.110, 30)
    around(b, "stickers", at["label"], r, 170, 2.175, 0.014, 0.058, 0)
    z = front + 0.0006
    for name, x, h, wide, high, lean in (
        ("orange", 0.092, 2.616, 0.050, 0.050, 0), ("label", 0.104, 2.506, 0.020, 0.084, 0),
        ("words", -0.222, 2.222, 0.054, 0.057, 0), ("words", 0.166, 2.204, 0.050, 0.053, 3), ("letters", 0.076, 2.214, 0.104, 0.050, 0), ("orange", 0.188, 2.268, 0.050, 0.050, 0),
    ):
        flat(b, "stickers", at[name], (x, h, z), wide, high, lean)
    return parts_of(b, {
        "pole": Finish("pole", (1, 1, 1), 1.0, tile=(2 * np.pi * POLE, 2 * np.pi * POLE * 4), **scratched(11, (0.018, 0.0095, 0.0085), 0.20, 0.0, 0.19, 0.35, True)),
        "cap": Finish("cap", (0.012, 0.011, 0.011), 0.35), "foot": Finish("foot", (0.018, 0.013, 0.012), 0.55),
        "back": Finish("back", (1, 1, 1), 1.0, tile=(0.5, 0.5), **scratched(12, (0.118, 0.120, 0.138), 0.45, 0.2, 0.5, 0.8)),
        "rim": Finish("rim", (0.62, 0.61, 0.60), 0.45),
        "strap": Finish("strap", (0.030, 0.019, 0.017), 0.4), "zinc": Finish("zinc", (1, 1, 1), 1.0, 1.0, (0.2, 0.2), **scratched(14, (0.50, 0.50, 0.49), 0.46, 0.85, 0.2, 0.7)),
        "parking": Finish("parking", (1, 1, 1), 0.35, color=no_parking()), "hours": Finish("hours", (1, 1, 1), 0.35, color=exception()),
        "stickers": Finish("stickers", (1, 1, 1), 0.48, kind="holes", color=sheet),
    })


def clamp(b, h, radius):
    """A band of sheet metal around the post, with a screw that closes it."""
    b.turned("zinc", [(radius, h - 0.0085), (radius + 0.0016, h - 0.0080), (radius + 0.0016, h + 0.0080), (radius, h + 0.0085)], sides=40, smooth=20)
    f = Frame((0, h, 0), (1, 0, 0), (0, 0, 1))
    b.box("zinc", f, (-0.0085, 0.0085), (-0.0065, 0.0065), (radius + 0.001, radius + 0.010), edge=0.001)
    b.tube("zinc", [(-0.015, h, radius + 0.0060), (0.015, h, radius + 0.0060)], 0.0022, 8)
    bolt(b, "zinc", (0.0085, h, radius + 0.0060), (1, 0, 0), 0.0045, 0.004)


def rail(b, h, long, tall, front):
    """An open channel behind a sign, held on the post by a band and two bolts."""
    f = Frame((0, h, front), (1, 0, 0), (0, 0, 1))
    t = tall / 2
    b.box("zinc", f, (-long / 2, long / 2), (-t, t), (0.0015, 0.0032), edge=0.0003)
    for s in (-1, 1):
        b.box("zinc", f, (-long / 2, long / 2), (s * t, s * (t - 0.0018)), (0.003, 0.016), edge=0.0003)
        b.box("zinc", f, (-long / 2, long / 2), (s * (t - 0.0015), s * (t - 0.0075)), (0.0145, 0.0163), edge=0.0003)
        b.box("zinc", f, (s * (POLE + 0.001), s * (POLE + 0.017)), (-0.010, 0.010), (0.016, 0.0185), edge=0.0004)
        bolt(b, "zinc", (s * (POLE + 0.0095), h, front + 0.0185), (0, 0, 1), 0.0062, 0.0050)
        b.tube("zinc", [(s * (POLE + 0.0095), h, front + 0.020), (s * (POLE + 0.0095), h, front + 0.029)], 0.0030, 8)
    a = np.linspace(-0.12, np.pi + 0.12, 25)
    c, s = (POLE + 0.001) * np.cos(a), (POLE + 0.001) * np.sin(a)
    strap = np.concatenate([[(POLE + 0.013, front + 0.0195)], np.stack([c, s], 1), [(-POLE - 0.013, front + 0.0195)]])
    b.sheet("strap", np.stack([np.stack([strap[:, 0], np.full(len(strap), h + o), strap[:, 1]], 1) for o in (-0.010, 0.010)])[:, ::-1])
    b.sheet("strap", np.stack([np.stack([strap[:, 0] * 1.045, np.full(len(strap), h + o), strap[:, 1] * 1.045], 1) for o in (-0.010, 0.010)])[::-1, ::-1])


# --- The bicycle

BETWEEN = 0.930  # from one hub to the other
HUB = 0.2030  # the height of the hubs


def bike(a, y, o=0.0):
    """A place on the bicycle: `a` in front of the rear hub, `y` above the ground, `o` to its right. Its front looks to -z."""
    a, y, o = np.broadcast_arrays(np.asarray(a, np.float64), y, o)
    return np.stack([o, y, BETWEEN / 2 - a], -1)


AXLE = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])  # turns what stands upright to the right of the bicycle


def wheel(b, a, half, spokes=28):
    c = bike(a, HUB)
    q = np.linspace(-np.pi, np.pi, 25)
    tire = np.stack([0.1800 + 0.0230 * np.cos(q), 0.0225 * np.sin(q)], 1)
    b.turned("tire", tire, c, 96, turn=AXLE, smooth=80)
    for s in (-1, 1):
        b.turned("line", [(0.1690, 0.0204), (0.1715, 0.0215)][::-s] if s > 0 else [(0.1690, -0.0204), (0.1715, -0.0215)], c, 96, turn=AXLE)
    for run in ([(0.1435, -0.0120), (0.1465, -0.0128), (0.1625, -0.0128)], [(0.1625, 0.0128), (0.1465, 0.0128), (0.1435, 0.0120), (0.1390, 0.0075), (0.1380, 0.0), (0.1390, -0.0075), (0.1435, -0.0120)]):
        b.turned("alloy", run, c, 96, turn=AXLE, smooth=50)
    side = half * 0.55
    b.turned("alloy", [(0.0, -half), (0.0055, -half), (0.0060, -side - 0.012), (0.0130, -side - 0.011), (0.0150, -side - 0.003), (0.0300, -side - 0.0015), (0.0310, -side), (0.0300, -side + 0.0015), (0.0215, -side + 0.004), (0.0205, 0.0), (0.0215, side - 0.004), (0.0300, side - 0.0015), (0.0310, side), (0.0300, side + 0.0015), (0.0150, side + 0.003), (0.0130, side + 0.011), (0.0060, side + 0.012), (0.0055, half), (0.0, half)], c, 40, turn=AXLE)
    for k in range(spokes):
        s = 1 if k % 2 else -1
        at = 2 * np.pi * k / spokes
        start = at + (1.15 if (k // 2) % 2 else -1.15)
        p = lambda r, t, o: bike(a + r * np.cos(t), HUB + r * np.sin(t), o)
        b.tube("spoke", [p(0.0275, start, s * side), p(0.1385, at, s * 0.002)], 0.00095, 5, caps=False)
        b.tube("alloy", [p(0.1270, at + 0.012 * np.sign(start - at), s * 0.0032), p(0.1390, at, s * 0.002)], 0.0017, 6, caps=False)
    b.tube("tire", [p(0.140, 0.7, 0), p(0.108, 0.7, 0)], 0.0028, 8)


def fender(b, a, first, last, flap=False):
    """A band over a wheel between two angles, which go from the front over the top."""
    t = np.radians(np.linspace(first, last, 40))
    w = np.linspace(-1, 1, 11)
    r = 0.2175 - 0.010 * np.abs(w) ** 2.4
    for lift, flip in ((0.0, 1), (-0.0012, -1)):
        g = np.array([bike(a + (r + lift) * np.cos(q), HUB + (r + lift) * np.sin(q), w * 0.0265) for q in t])
        b.sheet("glossy", g[::flip])
    end = np.radians(last - 8)
    for s in (-1, 1):
        b.tube("steel", [bike(a + 0.2125 * np.cos(end), HUB + 0.2125 * np.sin(end), s * 0.0255), bike(a - 0.004, HUB + 0.016, s * 0.062)], 0.0016, 6)
        bolt(b, "steel", bike(a + 0.2125 * np.cos(end), HUB + 0.2125 * np.sin(end), s * 0.0262), (s, 0, 0), 0.0042, 0.0035)
    if flap:
        e = t[-1]
        q = lambda d, o, k: bike(a + (0.2170 + k) * np.cos(e) - d * np.sin(e), HUB + (0.2170 + k) * np.sin(e) + d * np.cos(e), o)
        g = np.array([[q(d, o * f, 0.042 * (max(d, 0) / 0.055) ** 1.2) for o in np.linspace(-0.024, 0.024, 7)] for d, f in ((-0.004, 1.0), (0.02, 1.05), (0.04, 1.0), (0.052, 0.72), (0.056, 0.4))])
        b.sheet("plastic", g)
        b.sheet("plastic", g[::-1] - (0, 0.0014, 0))


def pedal(b, at, degrees):
    """A pedal of two plates with teeth, with reflectors in front and behind, turned on its axle. `at` is its middle."""
    way = tilt((1, 0, 0), degrees)
    b.tube("steel", [at - (0.050, 0, 0), at + (0.050, 0, 0)], 0.0070, 10)
    b.box("plastic", Frame(at, (1, 0, 0), way @ (0, 0, 1), way @ (0, 1, 0)), (-0.040, 0.040), (-0.0095, 0.0095), (-0.012, 0.012), edge=0.003)
    for s in (-1, 1):
        f = Frame(at + way @ (0, 0, s * 0.032), (1, 0, 0), way @ (0, 0, s), way @ (0, 1, 0))
        b.box("plastic", f, (-0.047, 0.047), (-0.0125, 0.0125), (-0.003, 0.003), edge=0.0015)
        b.box("orange", f, (-0.031, 0.031), (-0.0080, 0.0080), (0.0015, 0.0042), edge=0.001)
        for x in (-0.045, 0.045):
            b.box("plastic", Frame(at, (1, 0, 0), way @ (0, 0, 1), way @ (0, 1, 0)), (x - 0.0025, x + 0.0025), (-0.0125, 0.0125), (-0.034, 0.034), edge=0.001)


def saddle(b, a, y):
    """A saddle with a groove in the middle. Its rear end is at `a`, its lowest edge at the height `y`."""
    s, v = np.meshgrid(np.linspace(-1, 1, 41), np.concatenate([np.linspace(0, 0.06, 7), np.linspace(0.08, 0.90, 30), np.linspace(0.915, 1, 12)]))
    half = PchipInterpolator([0, 0.12, 0.28, 0.45, 0.65, 0.85, 1.0], [0.066, 0.075, 0.074, 0.050, 0.028, 0.021, 0.017])(v)
    ends = np.sqrt(np.clip(1 - np.clip((0.07 - v) / 0.07, 0, 1) ** 2, 0, 1)) * np.sqrt(np.clip(1 - np.clip((v - 0.90) / 0.10, 0, 1) ** 2, 0, 1))
    q = s * np.pi / 2 * 1.08
    top = 0.045 + 0.015 * (1 - step(0.0, 0.45, v)) - 0.004 * step(0.8, 1.0, v)
    o = half * (0.35 + 0.65 * ends) * np.sin(q)
    c = np.cos(q)
    h = top * (0.45 + 0.55 * ends) * np.sign(c) * np.abs(c) ** (0.62 + 0.30 * (1 - step(0.2, 0.6, v)))
    h -= 0.0065 * np.exp(-((o / 0.009) ** 2)) * step(0.03, 0.15, v) * (1 - step(0.55, 0.8, v))
    b.sheet("vinyl", bike(a + 0.262 * v, y + h, o)[:, ::-1])
    edge = bike(a + 0.262 * v, y + h, o)
    b.sheet("plastic", np.stack([edge[:, 0], (edge[:, 0] + edge[:, -1]) / 2 + (0, 0.010, 0), edge[:, -1]], 1))
    for k in (-1, 1):
        b.tube("steel", smooth_line([bike(a + 0.020, y + 0.014, k * 0.040), bike(a + 0.050, y - 0.010, k * 0.026), bike(a + 0.150, y - 0.014, k * 0.022), bike(a + 0.235, y + 0.012, k * 0.006)], 20), 0.0035, 8)


def folding_bike():
    """A red folding bicycle with small wheels that leans on nothing: its saddle post is let down to the ground."""
    b = Bag()
    wheel(b, 0.0, 0.066)
    wheel(b, BETWEEN, 0.050)
    fender(b, 0.0, 50, 127, flap=True)
    fender(b, BETWEEN, 48, 150)
    lean = lambda y: 0.300 + (0.480 - y) * 0.270  # the line of the saddle post
    low = np.array([0.342, 0.248])  # where the cranks turn
    # The frame. A thick bent tube goes from the post to the rear hub and parts in two on the way.
    b.tube("red", [bike(lean(0.225), 0.225), bike(lean(0.470), 0.470)], 0.0215, 24)
    b.tube("red", smooth_line([bike(0.335, 0.388), bike(0.270, 0.408), bike(0.195, 0.400), bike(0.150, 0.381)], 14), np.linspace(0.0310, 0.0290, 14), 24)
    for s in (-1, 1):
        b.tube("red", smooth_line([bike(0.205, 0.401, s * 0.008), bike(0.150, 0.381, s * 0.030), bike(0.085, 0.324, s * 0.050), bike(0.032, 0.250, s * 0.056), bike(0.010, 0.212, s * 0.057)], 26), np.linspace(0.0235, 0.0125, 26), 18)
        b.tube("red", smooth_line([bike(low[0] - 0.005, low[1] + 0.012, s * 0.020), bike(0.255, 0.322, s * 0.034), bike(0.140, 0.366, s * 0.040)], 16), 0.0098, 12)
        slab(b, "red", outline(6, 0.0200, 0.006), -0.0024, 0.0024, 0.0006, AXLE @ turn_y(30), bike(0.004, HUB + 0.002, s * 0.0575))
        bolt(b, "steel", bike(0.0, HUB, s * 0.0600), (s, 0, 0), 0.0085, 0.0090)
        b.tube("steel", [bike(0.0, HUB, s * 0.066), bike(0.0, HUB, s * 0.077)], 0.0046, 10)
    main = smooth_line([bike(lean(0.30), 0.300), bike(0.470, 0.302), bike(0.590, 0.338), bike(0.700, 0.420), bike(0.785, 0.520)], 30)
    b.tube("red", main, 0.0290, 24, squash=0.78)
    b.tube("red", smooth_line([bike(lean(0.41), 0.408), bike(0.400, 0.380), bike(0.470, 0.338), bike(0.540, 0.320)], 16), 0.0185, 16)
    # The hinge in the middle, with its lever.
    way = unit(main[17] - main[15])
    x = np.array([1.0, 0, 0])
    turn = np.stack([x, way, np.cross(x, way)], 1)
    for o in (-0.0075, 0.0075):
        slab(b, "red", outline(24, 0.0400, 0.004, n=3) * [0.86, 1.0], o - 0.006, o + 0.006, 0.0016, turn, main[16])
    b.tube("steel", main[16] + np.array([(-0.036, 0.020, 0.0), (-0.044, 0.010, 0.012), (-0.046, -0.012, 0.050), (-0.044, -0.022, 0.082)]), [0.0060, 0.0064, 0.0056, 0.0044], 10, squash=0.6)
    b.tube("steel", [main[16] + (-0.040, 0.022, 0), main[16] + (0.040, 0.022, 0)], 0.0042, 10)
    # The post for the saddle.
    b.tube("alloy", [bike(lean(0.026), 0.026), bike(lean(0.550), 0.550)], 0.0166, 24)
    b.tube("rubber", [bike(lean(0.0), 0.0), bike(lean(0.034), 0.034)], [0.0185, 0.0195], 20)
    axis = unit(bike(lean(0.5), 0.5) - bike(lean(0.4), 0.4))
    x = np.array([1.0, 0, 0])
    turn = np.stack([x, axis, np.cross(x, axis)], 1)
    b.turned("alloy", [(0.0215, 0.0), (0.0252, 0.0008), (0.0258, 0.004), (0.0258, 0.018), (0.0245, 0.021), (0.0200, 0.0215), (0.0200, 0.027), (0.0168, 0.028)], bike(lean(0.462), 0.462), 32, turn=turn)
    b.tube("steel", [bike(lean(0.475) - 0.030, 0.474, -0.018), bike(lean(0.475) - 0.030, 0.474, 0.022)], 0.0038, 10)
    b.tube("steel", smooth_line([bike(lean(0.475) - 0.030, 0.474, -0.024), bike(lean(0.475) - 0.012, 0.472, -0.032), bike(lean(0.475) + 0.030, 0.466, -0.030)], 10), np.linspace(0.0062, 0.0035, 10), 8, squash=0.55)
    b.turned("steel", [(0.0166, 0.0), (0.0190, 0.001), (0.0190, 0.030), (0.0150, 0.033), (0.0, 0.034)], bike(lean(0.528), 0.528), 28, turn=turn)
    b.box("dark_steel", Frame(bike(lean(0.553) - 0.004, 0.556), (1, 0, 0), (0, 0, 1)), (-0.030, 0.030), (-0.010, 0.010), (-0.020, 0.020), edge=0.004)
    saddle(b, lean(0.56) - 0.130, 0.572)
    # The cranks and what they drive.
    c = lambda da, dy, o: bike(low[0] + da, low[1] + dy, o)
    b.tube("red", [c(0, 0, -0.034), c(0, 0, 0.034)], 0.0210, 24)
    b.tube("dark_steel", [c(0, 0, -0.062), c(0, 0, 0.062)], 0.0080, 14)
    for s, da, dy in ((-1, -0.014, -0.164), (1, 0.014, 0.164)):
        b.tube("crank", smooth_line([c(-da * 0.08, -dy * 0.08, s * 0.064), c(da * 0.25, dy * 0.25, s * 0.066), c(da * 0.7, dy * 0.7, s * 0.074), c(da * 1.06, dy * 1.06, s * 0.078)], 14), np.interp(np.linspace(0, 1, 14), [0, 0.12, 0.5, 1], [0.0190, 0.0205, 0.0155, 0.0170]), 24, squash=0.62)
        for w, r in ((0.0, 0.0195), (1.0, 0.0165)):
            b.turned("crank", [(r, -0.0085), (r + 0.0012, -0.0070), (r + 0.0012, 0.0070), (r, 0.0085), (0.0, 0.0090)], c(da * w, dy * w, s * (0.066 + 0.011 * w)), 32, turn=AXLE if s > 0 else AXLE @ np.diag([1, -1, -1]), smooth=60)
        b.turned("steel", [(0.0120, 0.0), (0.0110, 0.0025), (0.0, 0.0030)], c(0, 0, s * 0.0755), 24, turn=AXLE if s > 0 else AXLE @ np.diag([1, -1, -1]))
        b.tube("steel", [c(da, dy, s * 0.076), c(da, dy, s * 0.090)], 0.0075, 12)
        pedal(b, c(da, dy, s * 0.137), 62 * s)
    teeth = np.linspace(0, 2 * np.pi, 46 * 4 + 1)[:-1]
    r = 0.0920 + 0.0022 * np.sign(np.sin(teeth * 46))
    slab(b, "dark_steel", np.stack([r * np.cos(teeth), r * np.sin(teeth)], 1), -0.0012, 0.0012, 0.0002, AXLE, c(0, 0, 0.046))
    b.turned("plastic", [(0.0960, 0.0), (0.1010, 0.0002), (0.1010, 0.0022), (0.0960, 0.0024), (0.0960, 0.0)], c(0, 0, 0.0500), 64, turn=AXLE @ np.diag([1, -1, -1]))
    for sign, long in ((1, 1), (-1, 1)):
        d = np.array([low[0], low[1] - HUB])
        n = np.array([-d[1], d[0]]) / np.hypot(*d) * sign
        p, q = low + n * 0.0920, np.array([0.0, HUB]) + n * 0.0300
        b.tube("dark_steel", [bike(*p, 0.046), bike(*q, 0.046)], 0.0040, 8, squash=0.55)
    b.tube("steel", smooth_line([c(-0.045, -0.018, -0.030), c(-0.058, -0.100, -0.075), c(-0.070, -0.234, -0.158)], 12), 0.0066, 12)
    b.tube("rubber", [c(-0.0690, -0.222, -0.150), c(-0.0705, -0.244, -0.165)], [0.0085, 0.0100], 12)
    # The front: fork, post for the handlebar, handlebar.
    b.tube("red", [bike(0.812, 0.470), bike(0.774, 0.585)], 0.0225, 20)
    for y in (0.468, 0.587):
        b.tube("dark_steel", [bike(0.812 - (y - 0.470) * 0.33, y), bike(0.812 - (y + 0.012 - 0.470) * 0.33, y + 0.012)], 0.0250, 20)
    b.tube("red", [bike(0.822, 0.440, -0.048), bike(0.822, 0.440, 0.048)], 0.0170, 14, squash=0.8)
    for s in (-1, 1):
        b.tube("red", smooth_line([bike(0.820, 0.448, s * 0.044), bike(0.856, 0.350, s * 0.049), bike(BETWEEN, HUB, s * 0.050)], 14), np.linspace(0.0125, 0.0090, 14), 12)
        bolt(b, "steel", bike(BETWEEN, HUB, s * 0.0560), (s, 0, 0), 0.0080, 0.0080)
    b.tube("dark_steel", [bike(0.770, 0.598), bike(0.762, 0.626)], 0.0245, 20)
    # The post of the handlebar has a hinge and is folded down to the right, so that the handlebar is beside the wheel.
    up, hinge = Bag(), bike(0.762, 0.630, 0.030)
    way, on = unit(bike(0.655, 0.980) - bike(0.755, 0.650)), bike(0.755, 0.650)
    turn = tilt(way, 74.0)
    fold = tilt((0, 0, 1), -171.0)
    there = lambda q: ((np.asarray(q) - on) @ turn.T + on - hinge) @ fold.T + hinge
    up.tube("dark_steel", [bike(0.761, 0.632), bike(0.752, 0.662)], 0.0245, 20)
    up.tube("alloy", [bike(0.755, 0.650), bike(0.655, 0.980)], 0.0170, 20)
    up.tube("alloy", [bike(0.655, 0.985, -0.275), bike(0.650, 0.990, 0.0), bike(0.655, 0.985, 0.275)], 0.0112, 14)
    cable = []
    for s in (-1, 1):
        up.tube("rubber", [bike(0.653, 0.9865, s * 0.165), bike(0.655, 0.985, s * 0.285)], 0.0162, 16)
        up.tube("steel", smooth_line([bike(0.668, 0.980, s * 0.130), bike(0.700, 0.962, s * 0.150), bike(0.712, 0.950, s * 0.205), bike(0.708, 0.940, s * 0.250)], 14), 0.0052, 8, squash=0.6)
        cable.append([there(bike(0.690, 0.966, s * 0.120)), bike(0.740, 0.360, 0.080 - s * 0.05), bike(0.790, 0.560, 0.085), bike(0.812, 0.690, 0.040)])
    b.take(up, turn=fold @ turn, move=there((0, 0, 0)))
    b.tube("steel", [bike(0.742, 0.630, 0.030), bike(0.782, 0.630, 0.030)], 0.0060, 10)
    # Cables to both brakes and to the gears in the hub. The one for the rear brake runs along the frame.
    lines = [
        cable[0] + [bike(0.780, 0.660, -0.040), bike(0.700, 0.470, -0.045), bike(0.560, 0.382, -0.048), bike(0.430, 0.352, -0.054), bike(0.310, 0.350, -0.058), bike(0.200, 0.392, -0.060), bike(0.130, 0.440, -0.040), bike(0.096, 0.446, -0.014)],
        cable[1] + [bike(0.840, 0.620, 0.040), bike(0.862, 0.470, 0.012)],
        [there(bike(0.670, 0.975, 0.115)), bike(0.750, 0.370, 0.100), bike(0.790, 0.600, 0.100), bike(0.800, 0.710, 0.020), bike(0.770, 0.620, -0.048), bike(0.690, 0.455, -0.052), bike(0.560, 0.360, -0.055), bike(0.400, 0.310, -0.048), bike(0.240, 0.262, -0.062), bike(0.100, 0.232, -0.070), bike(0.030, 0.208, -0.076), bike(0.004, 0.204, -0.076)],
    ]
    for q in lines:
        b.tube("housing", smooth_line(q, 90), 0.0030, 8)
    for a, way in ((0.0, 72.0), (BETWEEN, 108.0)):
        brake(b, a, np.radians(way))
    # A reflector between the spokes of each wheel.
    for a, t in ((0.0, -2.25), (BETWEEN, 0.6)):
        out = np.array([0.0, np.sin(t), -np.cos(t)])
        b.box("orange", Frame(bike(a, HUB) + out * 0.098, np.cross([1.0, 0, 0], out), (1, 0, 0), out), (-0.0105, 0.0105), (-0.034, 0.034), (-0.0045, 0.0045), edge=0.002)
    return parts_of(b, {
        "red": Finish("red", (0.205, 0.0045, 0.0140), 0.35, coat=0.05), "alloy": Finish("alloy", (1, 1, 1), 1.0, 1.0, (0.21, 0.21), **scratched(31, (0.66, 0.655, 0.64), 0.26, 1.0, 0.21, 0.4)),
        "crank": Finish("crank", (0.66, 0.655, 0.64), 0.30, 0.9), "steel": Finish("steel", (0.72, 0.71, 0.69), 0.17, 1.0), "spoke": Finish("spoke", (0.68, 0.67, 0.65), 0.28, 1.0), "dark_steel": Finish("dark_steel", (0.075, 0.072, 0.07), 0.42, 0.7),
        "tire": Finish("tire", (1, 1, 1), 1.0, tile=(0.0709, 0.1430), **tread()), "line": Finish("line", (0.42, 0.42, 0.41), 0.5),
        "rubber": Finish("rubber", (0.017, 0.017, 0.018), 0.62), "plastic": Finish("plastic", (0.014, 0.014, 0.015), 0.38), "glossy": Finish("glossy", (0.012, 0.012, 0.014), 0.07),
        "vinyl": Finish("vinyl", (1, 1, 1), 1.0, tile=(0.09, 0.09), **grained()), "orange": Finish("orange", (0.80, 0.20, 0.012), 0.16),
        "housing": Finish("housing", (0.58, 0.58, 0.57), 0.30, 0.55),
    })


def brake(b, a, way):
    """Two arms that press on the rim, joined over the tire."""
    p = lambda r, o: bike(a + r * np.cos(way), HUB + r * np.sin(way), o)
    for s in (-1, 1):
        b.tube("alloy", smooth_line([p(0.146, s * 0.036), p(0.175, s * 0.039), p(0.205, s * 0.036), p(0.246, s * 0.024)], 14), np.linspace(0.0070, 0.0050, 14), 10, squash=0.7)
        b.tube("rubber", [p(0.153, s * 0.021) - (0, 0, 0.024), p(0.153, s * 0.021) + (0, 0, 0.024)], 0.0062, 10)
        b.tube("steel", [p(0.153, s * 0.018), p(0.153, s * 0.044)], 0.0034, 8)
        bolt(b, "steel", p(0.153, s * 0.043), (s, 0, 0), 0.0052, 0.0040)
    b.tube("steel", [p(0.244, -0.030), p(0.246, 0.030)], 0.0016, 8)
    b.tube("steel", smooth_line([p(0.244, -0.028), p(0.262, -0.036), p(0.272, -0.020), p(0.262, -0.012)], 10), 0.0026, 8)


def tread():
    """A tire: small blocks where it rolls, smooth sides with road dust."""
    rng, n = np.random.default_rng(33), 512
    v, u = np.meshgrid(np.arange(n) / n, np.arange(n) / n, indexing="ij")
    top = 1 - step(0.13, 0.17, np.abs(v - 0.5))
    side = (u * 6 + 0.5 * np.abs(v - 0.5) * 6) % 1
    cut = np.maximum(1 - step(0.10, 0.17, np.abs(side - 0.5)), 1 - step(0.010, 0.022, np.abs(np.abs(v - 0.5) - 0.055)))
    high = 0.0011 * top * (1 - cut) + 0.00005 * noise(rng, n, 90)
    dust = np.clip(0.35 * noise(rng, n, 10) + 0.35 * top * (1 - cut), 0, 1)
    color = mixed((0.016, 0.016, 0.017), (0.085, 0.078, 0.070), dust * 0.7)
    return dict(color=picture(color, True), orm=shine(np.clip(0.62 + 0.3 * dust, 0, 1), 0.0), normal=slopes(gaussian_filter(high, 1.0, mode="wrap"), 0.0709, 0.143))


def grained():
    rng, n = np.random.default_rng(34), 512
    cells = np.abs(noise(rng, n, 60) - 0.5) + 0.6 * np.abs(noise(rng, n, 110) - 0.5)
    worn = noise(rng, n, 5)
    color = np.array([0.015, 0.015, 0.017]) * (0.7 + 0.8 * worn[..., None])
    return dict(color=picture(color, True), orm=shine(np.clip(0.68 + 0.18 * (worn - 0.5) - 0.12 * cells, 0.2, 0.9), 0.0), normal=slopes(0.00030 * np.clip(cells, 0, 0.18), 0.09, 0.09))
