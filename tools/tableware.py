"""More things for tables, for tools/props.py: baskets, plates that people eat from, what a waiter carries."""
import math

import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import griddata
from scipy.ndimage import gaussian_filter

import props
from props import BOOK, BREAD, TITLE, WHITE, Look, Part, bounds, bumps, crumbs, curve, lathe, moved, napkin, noise, normals, picture, print_on, simplified, turned
from shapes import Bag

PORCELAIN = Look("porcelain", (0.86, 0.85, 0.82), 0.12)
STEEL = Look("steel", (0.62, 0.6, 0.57), 0.28, 1.0)


def parts_of(bag, looks):
    return [Part(looks[k], *v) for k, v in bag.merged().items()]


def copy(parts):
    return [Part(p.look, p.pos.copy(), p.nor.copy(), p.uv.copy(), p.tris.copy()) for p in parts]


def standing(parts):
    """Parts moved so that they stand on the ground around the origin, as other props have it."""
    lo, hi = bounds(parts)
    return moved(parts, -(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2)


def fewer(parts, share, off):
    return [simplified(p, min(share, 1.0), off) for p in props.merged(parts)]


def borrowed(name, triangles=None):
    """A model of tools/props.py, standing, with as many triangles as it has there, or this many."""
    model = props.PROPS[name]
    parts = props.merged(standing(model.parts()))
    return fewer(parts, (triangles or model.triangles) / sum(len(p.tris) for p in parts), model.off)


def made_of(parts, look):
    """Those of the parts that have this look."""
    props.known([look], [p.look.name for p in parts], "part made of", "the model")
    return [p for p in parts if p.look.name == look]


def plate(radius=0.1325):
    """A white plate. The floor of its well is 6 millimeters high."""
    k = radius / 0.1325
    runs = [[(0.0, 0.0062), (0.05, 0.0063), (0.078, 0.0072), (0.088, 0.0105), (0.096, 0.0152), (0.122, 0.0205), (0.1325, 0.0222)], [(0.1325, 0.0222), (0.1342, 0.0215), (0.1335, 0.02), (0.11, 0.0145), (0.085, 0.004), (0.077, 0.0005), (0.07, 0.0005)]]
    return lathe(PORCELAIN, [curve([(r * k, y) for r, y in run][::-1]) for run in runs], 72)


# --- Bread


def basket_model():
    """A basket of black cane that gets wider to the top."""
    b, stakes, rows = Bag(), 26, 19
    high, low, top = 0.135, 0.047, 0.088
    t = np.linspace(0, 2 * np.pi, stakes * 4 + 1)[:-1]
    size = lambda y: low + (top - low) * (y / high) ** 0.85
    for k in range(rows):
        y = 0.004 + (high - 0.010) * k / (rows - 1)
        r = size(y) + 0.0021 * np.cos(t * stakes / 2 + np.pi * k)
        b.tube("cane", np.stack([r * np.cos(t), np.full_like(t, y), r * np.sin(t)], 1), 0.0031, 6, closed=True)
    for k in range(stakes):
        a = 2 * np.pi * k / stakes
        y = np.linspace(0.0, high, 14)
        b.tube("cane", np.stack([size(y) * np.cos(a), y, size(y) * np.sin(a)], 1), 0.0022, 6)
    # The rim is a braid of three canes.
    t = np.linspace(0, 2 * np.pi, 181)[:-1]
    for k in range(3):
        q = t * 20 + k * 2 * np.pi / 3
        r = top + 0.0045 * np.cos(q)
        b.tube("cane", np.stack([r * np.cos(t), high + 0.0035 * np.sin(q * 1.0), r * np.sin(t)], 1), 0.0034, 6, closed=True)
    b.turned("cane", [(low, 0.003), (0.0, 0.003)], sides=26)
    return b


def bread_basket():
    cane = Look("cane", (0.014, 0.013, 0.013), 0.38)
    parts = parts_of(basket_model(), {"cane": cane})
    slice_ = borrowed("bread", 900)
    rng = np.random.default_rng(6)
    for p in slice_:
        p.pos = p.pos * 0.92
    for lean, turn, x, z, y in ((70, 8, 0.004, -0.040, 0.112), (64, 22, -0.004, -0.016, 0.104), (74, -12, 0.006, 0.012, 0.110), (60, 5, 0.0, 0.038, 0.116)):
        parts += moved(turned(turned(copy(slice_), x=lean), y=turn + rng.uniform(-5, 5)), x, y, z)
    return parts


# --- Plates that people eat from


def halved(parts, angles, crumb, ground=0.0):
    """Takes a piece out of something round that lies around the origin, between two directions in degrees, and closes the
    cuts with walls that look like `crumb`."""
    a0, a1 = (math.radians(a) for a in angles)
    out, points = [], np.concatenate([p.pos[np.unique(p.tris)] for p in parts])
    top = points[points[:, 1] > ground]
    for p in parts:
        c = p.pos[p.tris].mean(1)
        a = np.mod(np.arctan2(c[:, 2], c[:, 0]) - a0, 2 * np.pi)
        out.append(Part(p.look, p.pos, p.nor, p.uv, p.tris[a > (a1 - a0) % (2 * np.pi)]))
    for a, side in ((a0, 1), (a1, -1)):
        way, across = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        r, off = top[:, [0, 2]] @ way, top[:, [0, 2]] @ across
        near = (np.abs(off) < 0.004) & (r > 0)
        steps = np.linspace(0, r[near].max(), 60)
        high = np.array([np.percentile(top[near][np.abs(r[near] - s) < 0.004, 1], 85) if (np.abs(r[near] - s) < 0.004).any() else ground for s in steps])
        line = np.concatenate([[(s * way[0], ground, s * way[1]), (s * way[0], h, s * way[1])] for s, h in zip(steps, high)])
        tris = props.grid(len(steps) - 1, 1)
        nor = np.tile([across[0] * side, 0.0, across[1] * side], (len(line), 1))
        flat = np.cross(line[tris[:, 1]] - line[tris[:, 0]], line[tris[:, 2]] - line[tris[:, 0]]) @ nor[0]
        out.append(Part(crumb, line, nor, np.stack([np.repeat(steps, 2), line[:, 1]], 1) / 0.05, np.where((flat > 0)[:, None], tris, tris[:, ::-1])))
    return out


def dough():
    rng = np.random.default_rng(12)
    holes = noise(rng, 256, 26)
    color = np.array([0.62, 0.46, 0.25]) * (0.55 + 0.6 * holes[..., None])
    return Look("dough", (1, 1, 1), 0.8, color=picture(color, True), normal=bumps(holes, 3.0), two=True)


def fork_and_knife(at, turn, lift=0.0, cross=26, apart=0.03):
    """Cutlery that someone put down on a plate or a napkin, the handles towards the guest."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    parts = []
    for name, side, a in (("fork", -1, cross / 2), ("knife", 1, -cross / 2)):
        parts += moved(turned(borrowed(name), y=turn + a), at[0] + side * apart * c, lift, at[1] - side * apart * s)
    return parts


def pizza_eaten():
    """A pizza on its board with three pieces gone."""
    parts = borrowed("pizza")
    board, food = made_of(parts, "Tarelka001__0"), made_of(parts, "pizza")
    y = float(np.percentile(np.concatenate([p.pos[:, 1] for p in board]), 90))
    rng = np.random.default_rng(4)
    return board + halved(food, (18, 152), dough(), y) + moved(crumbs(BREAD, rng, 40, 0.10), 0.0, y, 0.05)


def pizza_plate():
    """A piece of pizza on a plate, half eaten, with fork and knife."""
    food = made_of(borrowed("pizza"), "pizza")
    low = float(np.percentile(np.concatenate([p.pos[np.unique(p.tris), 1] for p in food]), 3))
    piece = halved(food, (128, 52), dough(), low)
    lo, hi = bounds(piece)
    piece = moved(piece, 0, -low + 0.0068, -(lo[2] + hi[2]) / 2 - 0.02)
    rng = np.random.default_rng(9)
    return props.used_plate() + piece + fork_and_knife((0.045, 0.035), -38, 0.014, 20, 0.022) + moved(crumbs(BREAD, rng, 20, 0.05), -0.03, 0.007, 0.05)


def fries_model(count, spread, seed, ground=0.0065):
    """Fries that fell on a heap, one after the other."""
    rng = np.random.default_rng(seed)
    n = 96
    cell = 2.4 * spread / n
    height = np.full((n, n), ground)
    pieces = []
    for _ in range(count):
        long, wide = rng.uniform(0.038, 0.078), rng.uniform(0.0074, 0.0104)
        at, turn = rng.normal(0, spread * 0.36, 2), rng.uniform(0, 2 * np.pi)
        way = np.array([math.cos(turn), math.sin(turn)])
        s = np.linspace(-long / 2, long / 2, 15)
        q = at + s[:, None] * way
        i, j = ((q / cell + n / 2).astype(int).clip(0, n - 1)).T
        h = height[i, j]
        # It touches the heap at the highest place on each half.
        a, b = np.argmax(h[:8]), 7 + np.argmax(h[7:])
        slope = (h[b] - h[a]) / max(s[b] - s[a], 0.01)
        slope = np.clip(slope, -0.7, 0.7)
        base = np.max(h - slope * s)
        axis = np.array([way[0], slope, way[1]]) / math.hypot(1, slope)
        side = np.array([-way[1], 0, way[0]])
        up = np.cross(axis, side)
        up = up if up[1] > 0 else -up
        middle = np.array([at[0], base + wide / 2, at[1]])
        pieces.append((middle, axis, side, up, long, wide, rng.uniform(-0.12, 0.12)))
        for d in (-0.5, 0, 0.5):
            p = q + d * wide * side[[0, 2]]
            i, j = ((p / cell + n / 2).astype(int).clip(0, n - 1)).T
            height[i, j] = np.maximum(height[i, j], base + slope * s + wide)
    return pieces, rng


def fries(count=46, spread=0.07, seed=5):
    pieces, rng = fries_model(count, spread, seed)
    b = Bag()
    ring = np.linspace(0, 2 * np.pi, 17)[:-1]
    ring = np.stack([np.sign(np.cos(ring)) * np.abs(np.cos(ring)) ** 0.35, np.sign(np.sin(ring)) * np.abs(np.sin(ring)) ** 0.35], 1) * 0.5
    for middle, axis, side, up, long, wide, bend in pieces:
        s = np.array([-0.5, -0.492, -0.47, -0.3, -0.1, 0.1, 0.3, 0.47, 0.492, 0.5])
        thin = np.array([0.0, 0.7, 1.0, 1.0, 1.02, 0.98, 1.0, 1.0, 0.7, 0.0])
        wob = 1 + rng.uniform(-0.09, 0.09, len(s))
        c = middle + s[:, None] * long * axis + (bend * long * (0.25 - s**2))[:, None] * side
        g = c[:, None] + (ring[None, :, :1] * side + ring[None, :, 1:] * up) * (wide * thin * wob)[:, None, None]
        g = np.concatenate([g, g[:, :1]], 1)
        u = np.linspace(0, 0.25, g.shape[1])[None] + rng.random()
        v = (s[:, None] + 0.5) * 0.98 + 0.01
        flat = np.stack(np.broadcast_arrays(u, v), 2)
        b.sheet("fries", g[::-1], flat[::-1])
    rng, n = np.random.default_rng(3), 256
    y = np.arange(n)[:, None] / n
    brown = np.clip(np.maximum(1 - y / 0.05, 1 - (1 - y) / 0.04), 0, 1) * 0.55 + np.clip(noise(rng, n, 10) - 0.52, 0, 1) * 1.5
    color = np.array([0.74, 0.47, 0.13]) * (1 - brown[..., None]) + np.array([0.40, 0.17, 0.035]) * brown[..., None]
    look = Look("fries", (1, 1, 1), 0.42, color=picture(np.clip(color * (0.85 + 0.3 * noise(rng, n, 60)[..., None]), 0, 1), True), normal=bumps(noise(rng, n, 40), 1.2))
    return parts_of(b, {"fries": look})


# The box around some slices at one side of the scan of the steak, above the plate that was scanned with them: its two corners.
SLICES = (-np.inf, 0.0240, 0.018), (-0.012, np.inf, np.inf)


def steak_frites():
    """Slices of beef and fries on a white plate, with a fork and a knife that rest on it."""
    kept = []
    for p in made_of(borrowed("steak"), "FlorenceSteak_Model_3_u1_v1"):
        c = p.pos[p.tris].mean(1)
        kept.append(Part(p.look, p.pos.copy(), p.nor, p.uv, p.tris[((c > SLICES[0]) & (c < SLICES[1])).all(1)]))
    lo, hi = bounds(kept)
    kept = moved(kept, -(lo[0] + hi[0]) / 2 - 0.035, 0.0068 - lo[1], -(lo[2] + hi[2]) / 2 + 0.03)
    return plate(0.14) + kept + moved(fries(44, 0.062, 5), 0.035, 0.0, -0.035) + fork_and_knife((0.07, 0.075), -62, 0.0215, 14, 0.016)


# --- For the table


def folded(look, edges, deep, rng, high=0.0022):
    """A paper napkin that was folded back and forth: `edges` are where the folds are across, from the lowest layer up. Its
    layers come apart at the end towards +z."""
    path, layer = [], []
    for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        path += [(x, k) for x in np.linspace(a, b, 26)]
        layer += [k] * 26
        if k < len(edges) - 2:
            q = np.linspace(0, np.pi, 8)[1:-1]
            path += [(b + np.sign(b - a) * high / 2 * np.sin(v), k + (1 - np.cos(v)) / 2) for v in q]
            layer += [k] * len(q)
    path, layer = np.array(path), np.array(layer)
    z = np.linspace(-1, 1, 49)
    rows, cols = len(path), len(z)
    soft = gaussian_filter(rng.standard_normal((rows, cols)), (9, 5), mode="nearest")
    fine = gaussian_filter(rng.standard_normal((rows, cols)), (3, 2.2), mode="nearest")
    ends = gaussian_filter(rng.standard_normal((rows, 2)), (4, 0), mode="nearest") * 0.006 + np.where(layer % 2, 0.0025, -0.0015)[:, None] * [1, -1]
    apart = np.exp(-(((z - 1) / 0.28) ** 2))
    y = 0.0006 + path[:, 1:] * high * (1 + 1.5 * apart) + (0.0009 * np.clip(soft / soft.std(), -1.5, 1.5) + 0.0004 * np.clip(fine / fine.std(), -2, 2)) * np.clip(path[:, 1:], 0.15, 2) * (0.7 + 0.8 * apart)
    x = np.repeat(path[:, :1], cols, 1) + 0.0012 * np.sin(2.1 * z + layer[:, None])
    # No layer goes through the one below.
    for k in range(1, layer.max() + 1):
        above, below = np.where(layer == k)[0][:26], np.where(layer == k - 1)[0][:26]
        below = below[np.argsort(path[below, 0])]
        for c in range(cols):
            y[above, c] = np.maximum(y[above, c], np.interp(path[above, 0], path[below, 0], y[below, c]) + 0.0007)
    along = z[None] * deep / 2 + ends[:, :1] * np.clip(-z, 0, 1) ** 4 + ends[:, 1:] * np.clip(z, 0, 1) ** 4
    pos = np.stack([x, y, along], 2).reshape(-1, 3)
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path * [1, high], axis=0), axis=1))])
    uv = np.stack([np.repeat(far[:, None] / 0.12, cols, 1), np.repeat(z[None] * deep / 0.24, rows, 0)], 2).reshape(-1, 2)
    tris = props.grid(rows - 1, cols - 1)
    return [Part(look, pos, normals(pos, tris), uv, tris)]


def place_setting():
    """A folded paper napkin with a fork and a knife on it, which reach beyond its end."""
    paper = folded(props.paper_look("paper", WHITE), (-0.058, 0.060, -0.041, 0.056, -0.047), 0.205, np.random.default_rng(14))
    p = paper[0].pos
    top = float(np.percentile(p[(np.abs(p[:, 0]) < 0.03) & (np.abs(p[:, 2]) < 0.06), 1], 97))
    return paper + fork_and_knife((0.002, -0.040), 5, top - 0.0008, 9, 0.016)


def ashtray():
    """An ashtray of black glazed clay with ends of cigarettes."""
    clay = Look("clay", (0.018, 0.018, 0.02), 0.16)
    runs = [[(0.0, 0.007), (0.034, 0.0072), (0.040, 0.010), (0.043, 0.020), (0.0445, 0.0275)], [(0.0445, 0.0275), (0.0475, 0.0292), (0.0515, 0.0285)], [(0.0515, 0.0285), (0.0520, 0.020), (0.0490, 0.004), (0.0465, 0.0)], [(0.0465, 0.0), (0.0, 0.0008)]]
    parts = lathe(clay, [curve(r[::-1]) for r in runs], 90)
    for p in parts:
        # Three hollows in the rim, to lay a cigarette in.
        a = np.arctan2(p.pos[:, 2], p.pos[:, 0])
        hollow = np.exp(-(((np.mod(a * 3 / (2 * np.pi) + 0.5, 1) - 0.5) / 0.05) ** 2))
        p.pos[:, 1] -= 0.0075 * hollow * np.clip((p.pos[:, 1] - 0.018) / 0.009, 0, 1)
        p.nor = normals(p.pos, p.tris)
    rng = np.random.default_rng(3)
    ash = noise(rng, 33, 6).ravel()
    gray = Look("ash", (0.24, 0.235, 0.23), 1.0, normal=bumps(noise(rng, 128, 40), 3.0))
    x, z = (v.ravel() for v in np.meshgrid(np.linspace(-1, 1, 33), np.linspace(-1, 1, 33), indexing="ij"))
    k = np.sqrt(1 - z * z / 2), np.sqrt(1 - x * x / 2)
    pos = np.stack([x * k[0] * 0.030 + 0.004, 0.0068 + 0.0035 * np.clip(ash - 0.35, 0, 1) * (1 - np.clip((x * k[0]) ** 2 + (z * k[1]) ** 2, 0, 1)), z * k[1] * 0.030], 1)
    tris = props.grid(32, 32)
    parts.append(Part(gray, pos, normals(pos, tris), pos[:, [0, 2]] / 0.03, tris))
    for x, z, turn, lean, y in ((-0.012, 0.010, 20, 0, 0.0085), (0.012, 0.004, 100, 6, 0.0090), (0.002, -0.016, 200, 0, 0.0085), (0.010, 0.014, 260, 14, 0.0140), (-0.0285, -0.0494, 30, 14, 0.0262)):
        parts += moved(turned(props.butt(), x=lean, y=turn), x, y, z)
    return parts


def mustard_pot(text="MOUTARDE"):
    """A small black pot of mustard, with a spoon in it."""
    img = print_on(Image.new("RGB", (1024, 256), (22, 21, 21)), TITLE, [(text, u, 0.44, 0.30, (232, 226, 210), "mm") for u in (0.25, 0.75)])
    print_on(img, BOOK, [("à l'ancienne", u, 0.72, 0.19, (232, 226, 210), "mm") for u in (0.25, 0.75)])
    clay = Look("clay", (1, 1, 1), 0.2, color=img)
    plain = Look("glaze", (0.0075, 0.007, 0.007), 0.2)
    parts = lathe(clay, [[(0.0275, 0.003), (0.0280, 0.02), (0.0280, 0.049)]], 48)
    for p in parts:
        p.uv = np.stack([1 - p.uv[:, 0], 1 - (p.pos[:, 1] - 0.003) / 0.046], 1)
    parts += lathe(plain, [curve(r) for r in ([(0.0, 0.0008), (0.025, 0.0), (0.0275, 0.003)], [(0.0280, 0.049), (0.0276, 0.0515), (0.0262, 0.0525), (0.0250, 0.0515)], [(0.0250, 0.0515), (0.0246, 0.044), (0.0246, 0.036)])], 48)
    rng = np.random.default_rng(8)
    grain = noise(rng, 256, 70)
    mustard = Look("mustard", (1, 1, 1), 0.45, color=picture(np.array([0.50, 0.31, 0.045]) * (0.5 + 0.8 * grain[..., None]), True), normal=bumps(grain, 4.0))
    top = lathe(mustard, [[(0.0246, 0.0385), (0.018, 0.0372), (0.006, 0.0388), (0.0, 0.039)]], 32)
    for p in top:
        p.uv = p.pos[:, [0, 2]] / 0.05
    spoon = borrowed("spoon")
    return parts + top + moved(turned(turned(spoon, x=-64), y=30), 0.012, 0.088, 0.021)


def sauce_jar():
    """A full jar of mayonnaise with a white lid and a paper label."""
    ink, red = (42, 40, 60), (168, 34, 36)
    img = Image.new("RGB", (1536, 384), (242, 236, 218))
    draw = ImageDraw.Draw(img)
    for y in (0, 366):
        draw.rectangle((0, y, 1536, y + 18), fill=red)
    for x in (384, 1152):
        draw.ellipse((x - 330, 52, x + 330, 332), outline=red, width=7)
        print_on(img, TITLE, [("MAYONNAISE", x / 1536, 0.47, 0.30, ink, "mm")])
        print_on(img, BOOK, [("recette de tradition", x / 1536, 0.71, 0.13, red, "mm")])
    body = curve([(0.0, 0.0008), (0.026, 0.0), (0.0305, 0.004), (0.0315, 0.012), (0.0315, 0.062), (0.0300, 0.071), (0.0262, 0.077), (0.0255, 0.080)])
    parts = lathe(Look("cream", (0.72, 0.66, 0.49), 0.06), [body], 48)
    label = lathe(Look("label", (1, 1, 1), 0.55, color=img), [[(0.0318, 0.018), (0.0318, 0.040), (0.0318, 0.058)]], 48)
    for p in label:
        p.uv = np.stack([1 - p.uv[:, 0], 1 - (p.pos[:, 1] - 0.018) / 0.040], 1)
    rng = np.random.default_rng(4)
    teeth = Look("lid", (0.80, 0.80, 0.78), 0.34, normal=picture(np.dstack([0.5 + 0.32 * np.sin(np.mgrid[0:256, 0:256][1] / 256 * 2 * np.pi * 8), np.full((256, 256), 0.5), np.full((256, 256), 0.95)])))
    side = lathe(teeth, [[(0.0288, 0.0795), (0.0290, 0.0800), (0.0290, 0.0920)]], 48)
    for p in side:
        p.uv = p.uv * (12, 1)
    return parts + label + side + lathe(Look("top", (0.80, 0.80, 0.78), 0.34, normal=bumps(noise(rng, 128, 60), 0.1)), [curve([(0.0290, 0.0920), (0.0283, 0.0936), (0.0268, 0.0942), (0.0, 0.0942)])], 48)


def pepper_mill():
    wood = Look("wood", (0.030, 0.014, 0.008), 0.22)
    body = curve([(0.0, 0.0005), (0.026, 0.0005), (0.0285, 0.004), (0.0280, 0.012), (0.0225, 0.022), (0.0190, 0.040), (0.0175, 0.062), (0.0195, 0.082), (0.0235, 0.094), (0.0245, 0.101), (0.0225, 0.108)])
    head = curve([(0.0225, 0.1095), (0.0240, 0.115), (0.0225, 0.126), (0.0170, 0.136), (0.0080, 0.1415), (0.0050, 0.143)])
    knob = curve([(0.0045, 0.143), (0.0060, 0.1445), (0.0068, 0.1485), (0.0050, 0.1525), (0.0, 0.1535)])
    return lathe(wood, [body, head], 40) + lathe(STEEL, [[(0.0225, 0.108), (0.0222, 0.1095)], knob], 32)


def coin(size, base, rng):
    """A coin with a milled edge and some relief."""
    head = noise(rng, 128, 9)
    y, x = np.mgrid[0:128, 0:128] / 64.0 - 1
    r = np.hypot(x, y)
    relief = np.where(r < 0.72, head, 0.3) + np.where((r > 0.88) & (r < 0.96), 0.7, 0)
    look = Look("coin", base, 0.3, 1.0, normal=bumps(relief, 1.6))
    parts = lathe(look, [[(size, 0.0), (size, 0.0021)], [(size, 0.0021), (0.0, 0.0021)]], 40)
    for p in parts:
        p.uv = p.pos[:, [0, 2]] / size / 2 + 0.5
    return parts


def bill():
    """The bill on a small dish, with coins on it."""
    dish = lathe(Look("dish", (0.02, 0.02, 0.022), 0.25), [curve(r[::-1]) for r in ([(0.0, 0.004), (0.045, 0.0042), (0.056, 0.0065), (0.066, 0.0125)], [(0.066, 0.0125), (0.0675, 0.0122), (0.058, 0.004), (0.048, 0.0), (0.0, 0.0006)])], 56)
    paper = turned(props.receipt(), y=14)
    for p in paper:
        # The paper bends down over the rim of the dish.
        far = np.linalg.norm(p.pos[:, [0, 2]], axis=1)
        p.pos[:, 1] += 0.0048 + 0.0095 * np.clip((far - 0.045) / 0.021, 0, 1) - 0.010 * np.clip((far - 0.068) / 0.02, 0, 1) ** 1.5
        p.nor = normals(p.pos, p.tris)
    rng = np.random.default_rng(5)
    gold, silver, copper = (0.72, 0.55, 0.28), (0.66, 0.64, 0.60), (0.62, 0.30, 0.17)
    coins = []
    for size, base, x, z, y, lean in ((0.0129, silver, 0.012, 0.010, 0.0058, 0), (0.0116, gold, -0.012, 0.022, 0.0058, 0), (0.0121, gold, 0.020, -0.012, 0.0058, 0), (0.0099, gold, 0.006, 0.022, 0.0080, 9), (0.0094, copper, -0.020, 0.002, 0.0058, 0)):
        coins += moved(turned(coin(size, base, rng), x=lean, y=rng.uniform(0, 360)), x, y, z)
    return dish + paper + coins


# --- A waiter's tray


def tray():
    """A round tray with a dark floor on which nothing slips, in a rim of steel."""
    rng = np.random.default_rng(6)
    mat = Look("mat", (0.018, 0.017, 0.016), 0.6, normal=bumps(noise(rng, 512, 120), 2.2))
    floor = lathe(mat, [[(0.158, 0.0042), (0.0, 0.0042)]], 72)
    for p in floor:
        p.uv = p.pos[:, [0, 2]] / 0.12
    rim = curve([(0.158, 0.0042), (0.162, 0.0055), (0.1655, 0.0125), (0.169, 0.021), (0.1715, 0.0222), (0.1725, 0.0208), (0.169, 0.0115), (0.165, 0.002), (0.158, 0.0)])
    return floor + lathe(STEEL, [rim[::-1], [(0.0, 0.0004), (0.158, 0.0)]], 72)


def tray_used():
    """The tray with what the waiter took from a table."""
    out = tray()
    for name, x, z, turn in (("espresso", -0.06, -0.07, 40), ("cappuccino", -0.03, 0.075, 120)):
        out += moved(turned(borrowed(name), y=turn), x, 0.0042, z)
    out += moved(turned(props.crumpled(WHITE, 8), y=60), 0.03, 0.0042, -0.10)
    return out + moved(turned(bill(), y=-30), 0.084, 0.0042, -0.02)


# --- Sunglasses


# The two arms of the sunglasses, as the first and last triangle of each node that they are made of, and by how many degrees each
# turns to close and how far behind the front it then lies.
ARMS = (
    (1, 88, -0.0025, {"Aviators_Gold metallic_0": (28848, 29951), "Aviators_Black gloss_0": (0, 3235)}),
    (-1, -85, -0.0055, {"Aviators_Gold metallic_0": (29952, 31055), "Aviators_Black gloss_0": (3236, 6471)}),
)


def sunglasses_folded():
    """The aviator glasses with their arms closed, on their back."""
    model = props.PROPS["sunglasses"]
    whole = standing(model.parts())
    hi, share = bounds(whole)[1], model.triangles / sum(len(p.tris) for p in whole)
    front = {p.node: p for p in whole}
    parts = []
    for side, turn, behind, pieces in ARMS:
        props.known(pieces, front, "node", "sunglasses")
        arm = fewer([Part(p.look, p.pos, p.nor, p.uv, p.tris[pieces[n][0] : pieces[n][1] + 1]) for n, p in front.items() if n in pieces], share, model.off)
        hinge = np.array([side * (hi[0] - 0.003), 0, hi[2] - 0.012])
        parts += moved(turned(moved(arm, *-hinge), y=turn), *(hinge + (0, 0, behind)))
    gone = {n: [arm[3][n] for arm in ARMS] for n in ARMS[0][3]}
    return turned(fewer(props.without(whole, gone), share, model.off) + parts, x=-82)
