"""The café of tools/honore.py at night: the room behind its windows, its lamps, and lights in the street and the houses.

Light is given in candelas for each square meter, as a light meter reads it. What shines only from dusk to dawn has
"shines": "night", and signs and lamps that are bright enough for the day and dim themselves have "dims".
"""
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import honore_textures
from honore_people import someone
from honore_textures import CURB, STREET, font, noise, picture
from shapes import Bag, Frame, tilt, unit

# The engine takes this much green and blue out of all lamps, for the orange of old street lamps.
WARMTH = 0.85
TINT = 1 - WARMTH * np.array([0.0, 0.3, 0.62])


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


def glow(color, strength):
    """What a material needs to shine with so many candelas. `color` is a heat in kelvin, or red, green and blue."""
    c = heat(color) if np.isscalar(color) else np.asarray(color, np.float64)
    return tuple(float(v) for v in c * strength / 1000 / TINT)


MATERIALS = {
    # The room.
    "in_tiles": {"rough": 0.35, "maps": {"color": "in_tiles"}, "size": 1.2},
    "in_wall": {"color": (0.27, 0.185, 0.10), "rough": 0.8},
    "in_ceiling": {"color": (0.38, 0.32, 0.23), "rough": 0.85},
    "in_panel": {"color": (0.085, 0.036, 0.016), "rough": 0.35},
    "in_leather": {"color": (0.20, 0.010, 0.012), "rough": 0.38},
    "in_marble": {"color": (0.50, 0.47, 0.43), "rough": 0.15},
    "in_zinc": {"color": (0.55, 0.56, 0.56), "rough": 0.28, "metal": 1.0},
    "in_brass": {"color": (0.72, 0.50, 0.22), "rough": 0.22, "metal": 1.0},
    "in_mirror": {"color": (0.80, 0.82, 0.80), "rough": 0.03, "metal": 1.0},
    "in_shade": {"color": (0.02, 0.06, 0.04), "rough": 0.3},
    "in_menu": {"rough": 0.7, "maps": {"color": "in_menu"}},
    "bentwood": {"color": (0.055, 0.022, 0.010), "rough": 0.3},
    "bottle_green": {"color": (0.008, 0.028, 0.010), "rough": 0.06},
    "bottle_brown": {"color": (0.040, 0.014, 0.004), "rough": 0.06},
    "bottle_amber": {"color": (0.30, 0.10, 0.018), "rough": 0.06},
    "bottle_clear": {"color": (0.30, 0.33, 0.31), "rough": 0.05},
    "bottle_red": {"color": (0.22, 0.012, 0.010), "rough": 0.06},
    "bottle_label": {"color": (0.62, 0.55, 0.42), "rough": 0.7},
    "opal": {"color": (0.82, 0.79, 0.73), "rough": 0.3, "glow": glow(3000, 1000)},
    "shade_bulb": {"color": (0.8, 0.8, 0.8), "glow": glow(2900, 5000)},
    "led": {"color": (0.8, 0.8, 0.8), "glow": glow(3000, 1500)},
    "kitchen": {"color": (0.7, 0.7, 0.68), "rough": 0.6, "glow": glow(3800, 90)},
    # What burns on the terrace and above it.
    "burner_grid": {"color": (0.007, 0.007, 0.008), "rough": 0.9, "glow": glow(1150, 520), "maps": {"glow": "burner_grid"}, "size": 0.032, "shines": "night"},
    "downlight": {"color": (0.35, 0.35, 0.35), "glow": glow(3000, 26000), "shines": "night"},
    "uplight": {"color": (0.35, 0.35, 0.35), "glow": glow(2800, 60000), "shines": "night"},
    "menu_case": {"color": (0.7, 0.68, 0.6), "rough": 0.3, "maps": {"color": "menu_case", "glow": "menu_case_lit"}, "glow": glow(3000, 80), "shines": "night"},
    "neon_red": {"color": (0.55, 0.35, 0.33), "rough": 0.2, "glow": glow((3.2, 0.10, 0.09), 1000), "shines": "night"},
    "candle_glass": {"color": (0.55, 0.30, 0.14), "rough": 0.25, "glow": glow(1900, 170), "maps": {"glow": "candle_glow"}, "size": 0.1, "shines": "night"},
    "flame": {"color": (0.8, 0.7, 0.5), "glow": glow(1950, 7000), "shines": "night"},
    # The street.
    "lantern_glass": {"color": (0.45, 0.46, 0.44), "rough": 0.12, "glow": glow(3200, 9000), "maps": {"glow": "lantern_glow"}, "shines": "night"},
    "lamp_head": {"color": (0.35, 0.36, 0.36), "rough": 0.15, "glow": glow(2900, 14000), "shines": "night"},
    "headlight": {"color": (0.55, 0.56, 0.56), "rough": 0.1, "glow": glow(4200, 26000), "shines": "night"},
}

# Materials of tools/honore_textures.py that shine at night as well, and those that are signs and dim themselves.
AT_NIGHT = {
    "bus_light": {"glow": glow(4200, 26000), "shines": "night"},
    "bus_glass": {"glow": glow((1, 1, 1), 260), "maps": {"glow": "bus_inside"}, "shines": "night"},
    "poster_food": {"glow": glow((1, 0.94, 0.84), 100), "shines": "night"},
    "poster_care": {"glow": glow((1, 1, 1), 130), "shines": "night"},
    "sign": {"glow": glow((1, 1, 1), 200), "shines": "night"},
    "bright": {"shines": "dims"},
    "cross": {"shines": "dims"},
    "word_white": {"shines": "dims"},
    "bus_lamps": {"shines": "dims"},
}

# The screen of a phone, for `Scene.prop`.
PHONE = {"Wallpaper": {"glow": glow(7500, 130), "shines": "night"}}

# How many of the homes and of the shops have light, how many pictures of each there are, and how bright white is in them.
HOMES, SHOPS = (0.27, 4, 150), (0.72, 4, 520)
BLINDS = {"curtain_lit": glow(2500, 45), "curtain_dim": glow(2700, 14)}


def materials(all_):
    """The materials of the scene with all that shines at night."""
    out = {**all_, **MATERIALS}
    for name, x in AT_NIGHT.items():
        if name not in out:
            continue
        old = out[name]
        maps = old.get("maps", {}) | x.get("maps", {})
        if "glow" in x and "color" in maps and "glow" not in maps:
            maps |= {"glow": f"{name}_lit"}
        out[name] = old | x | ({"maps": maps} if maps else {})
    for source in ("pane", "display"):
        for kind, (_, count, strength) in (("home", HOMES), ("shop", SHOPS)):
            for k in range(count):
                x = all_.get(source, all_["pane"])
                out[f"{source}_{kind}_{k}"] = {k_: v for k_, v in x.items() if k_ not in ("size", "project")} | {"maps": x.get("maps", {}) | {"glow": f"{kind}_{k}"}, "glow": glow((1, 1, 1), strength), "shines": "night"}
    for name, light in BLINDS.items():
        out[name] = all_["curtain"] | {"glow": light, "shines": "night"}
    out["blind"] = all_["curtain"]
    return out


def light_windows(b):
    """Gives some of the windows and shops in a bag a room with light behind them, and hangs lit cloth where a blind is in
    front of one. The place of a window decides, so a house keeps its lights."""
    lit = []
    for source in ("pane", "display"):
        keep = []
        for part in b.parts.pop(source, []):
            p, n, _, tris = part
            size = np.ptp(p, axis=0)
            middle = (p.min(0) + p.max(0)) / 2
            r = np.random.default_rng(zlib.crc32(np.round(middle * 4).astype(np.int64).tobytes()))
            shop = source == "display" or middle[1] < 3.3
            chance, count, _ = SHOPS if shop else HOMES
            if len(p) != 4 or min(np.hypot(size[0], size[2]), size[1]) < 0.4 or r.random() > chance:
                keep.append(part)
                continue
            along = unit(np.cross([0, 1, 0], n[0]))
            a = p @ along
            u, v = (a - a.min()) / np.ptp(a), (p[:, 1].max() - p[:, 1]) / size[1]
            b.add(f"{source}_{'shop' if shop else 'home'}_{r.integers(count)}", p, n, np.stack([u, v], 1), tris)
            lit.append((middle, size[1], r.random()))
        if keep:
            b.parts[source] = keep
    for part in b.parts.pop("curtain", []):
        middle = (part[0].min(0) + part[0].max(0)) / 2
        name = "blind"
        for at, tall, much in lit:
            if np.hypot(*(at - middle)[[0, 2]]) < 0.3 and abs(at[1] - middle[1]) < tall / 2:
                name = "curtain_lit" if much < 0.6 else "curtain_dim"
        b.parts.setdefault(name, []).append(part)
    return b


# --- The room

LONG, DEEP, HIGH = (-5.95, 9.8), 7.0, 4.3


def lathe(b, name, line, at, sides=16, **more):
    b.turned(name, line, at, sides, **more)


def panels(b, f, a, h=1.15, every=0.8):
    """Wood on the lower part of a wall, in frames, with a rail on top."""
    a0, a1 = a
    b.box("in_panel", f, a, (0, h), (0, 0.02), skip="oaA")
    b.box("in_panel", f, a, (0, 0.14), (0.02, 0.045), edge=0.006, skip="oh")
    b.box("in_panel", f, a, (h, h + 0.05), (0, 0.07), edge=0.01, skip="o")
    n = max(round((a1 - a0) / every), 1)
    for k in range(n):
        x0, x1 = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n
        for q0, q1, y0, y1 in ((x0, x0 + 0.07, 0.14, h), (x1 - 0.07, x1, 0.14, h), (x0 + 0.07, x1 - 0.07, 0.14, 0.24), (x0 + 0.07, x1 - 0.07, h - 0.1, h)):
            b.box("in_panel", f, (q0, q1), (y0, y1), (0.02, 0.038), edge=0.004, skip="o")


def sconce(b, f, a, h):
    """Two glass tulips on arms of brass."""
    lathe(b, "in_brass", [(0.0, 0.0), (0.05, 0.0), (0.045, 0.02), (0.0, 0.03)][::-1], f.at(a, h, 0.0), 16, turn=np.stack([f.along, f.out, np.cross(f.along, f.out)], 1))
    for s in (-1, 1):
        b.tube("in_brass", [f.at(a, h, 0.02), f.at(a + s * 0.05, h - 0.05, 0.1), f.at(a + s * 0.12, h - 0.02, 0.14), f.at(a + s * 0.12, h + 0.04, 0.14)], 0.008, 6)
        lathe(b, "opal", [(0.02, 0.0), (0.045, 0.03), (0.055, 0.08), (0.05, 0.13), (0.058, 0.16)], f.at(a + s * 0.12, h + 0.04, 0.14), 14, smooth=60)


def globe(b, at, radius=0.12):
    """A lamp of white glass that hangs from the ceiling."""
    x, y, z = at
    b.ball("opal", at, radius, 18)
    lathe(b, "in_brass", [(radius * 0.45, radius * 0.88), (radius * 0.45, radius * 1.1), (0.02, radius * 1.3), (0.0, radius * 1.3)], at, 14)
    b.tube("in_brass", [(x, y + radius * 1.2, z), (x, HIGH, z)], 0.006, 6)


def shaded(b, at):
    """A lamp in a dark shade above the bar."""
    x, y, z = at
    lathe(b, "in_shade", [(0.15, 0.0), (0.145, 0.03), (0.09, 0.09), (0.035, 0.13), (0.03, 0.17), (0.0, 0.175)], at, 24, smooth=50)
    lathe(b, "in_ceiling", [(0.146, 0.002), (0.141, 0.03), (0.086, 0.086), (0.03, 0.126)][::-1], at, 24, smooth=50)
    b.ball("shade_bulb", (x, y + 0.05, z), 0.035, 12)
    b.tube("in_shade", [(x, y + 0.17, z), (x, HIGH, z)], 0.005, 6)


BOTTLES = {
    "wine": [(0.037, 0.0), (0.038, 0.01), (0.038, 0.19), (0.030, 0.215), (0.015, 0.24), (0.014, 0.30), (0.016, 0.305), (0.0, 0.306)],
    "burgundy": [(0.041, 0.0), (0.042, 0.01), (0.042, 0.14), (0.034, 0.19), (0.016, 0.25), (0.014, 0.295), (0.016, 0.30), (0.0, 0.301)],
    "spirit": [(0.044, 0.0), (0.045, 0.01), (0.045, 0.18), (0.036, 0.20), (0.016, 0.215), (0.016, 0.265), (0.019, 0.27), (0.019, 0.29), (0.0, 0.291)],
    "flask": [(0.050, 0.0), (0.052, 0.01), (0.050, 0.10), (0.030, 0.15), (0.017, 0.17), (0.017, 0.215), (0.022, 0.22), (0.022, 0.245), (0.0, 0.246)],
}


def bottles(b, f, a, h, o, rng, every=0.092):
    """A row of bottles on a shelf, with gaps where some are taken."""
    x = a[0] + 0.06
    while x < a[1] - 0.05:
        if rng.random() < 0.93:
            kind = list(BOTTLES)[rng.integers(4)]
            line = np.array(BOTTLES[kind]) * rng.uniform(0.94, 1.08)
            name = "bottle_" + rng.choice(["green", "brown", "amber", "clear", "red"], p=[0.3, 0.18, 0.24, 0.2, 0.08])
            at = f.at(x + rng.uniform(-0.008, 0.008), h, o + rng.uniform(-0.03, 0.03))
            b.turned(name, line, at, 10, smooth=50)
            r = line[2, 0] + 0.0008
            b.turned("bottle_label", [(r, line[2, 1] * 0.22), (r, line[2, 1] * rng.uniform(0.6, 0.85))], at, 10, smooth=80)
        x += every * rng.uniform(0.95, 1.15)


def bar(b, e):
    """The bar at the far end of the room. `e` runs from the windows into the room, and stands out towards the camera."""
    rng = np.random.default_rng(12)
    d0, d1 = 1.5, 5.2
    # The counter, with a rail for the feet.
    b.box("in_panel", e, (d0, d1), (0, 1.06), (1.18, 1.70), skip="h")
    n = 5
    for k in range(n):
        x0, x1 = d0 + (d1 - d0) * k / n, d0 + (d1 - d0) * (k + 1) / n
        for q0, q1, y0, y1 in ((x0, x0 + 0.08, 0.12, 1.06), (x1 - 0.08, x1, 0.12, 1.06), (x0 + 0.08, x1 - 0.08, 0.12, 0.26), (x0 + 0.08, x1 - 0.08, 0.92, 1.06)):
            b.box("in_panel", e, (q0, q1), (y0, y1), (1.70, 1.725), edge=0.006, skip="o")
    b.box("in_zinc", e, (d0 - 0.06, d1 + 0.06), (1.06, 1.11), (1.12, 1.80), edge=0.015)
    b.tube("in_brass", [e.at(d0, 0.17, 1.84), e.at(d1, 0.17, 1.84)], 0.02, 10)
    # A column for beer, and glasses that stand to dry.
    lathe(b, "in_brass", [(0.07, 0.0), (0.05, 0.03), (0.045, 0.30), (0.06, 0.34), (0.05, 0.40), (0.0, 0.42)], e.at(2.35, 1.11, 1.42), 20, smooth=50)
    for k in (-1, 0, 1):
        b.tube("in_brass", [e.at(2.35 + 0.05 * k, 1.38, 1.44), e.at(2.35 + 0.08 * k, 1.40, 1.54), e.at(2.35 + 0.08 * k, 1.34, 1.56)], 0.01, 6)
        b.tube("black", [e.at(2.35 + 0.05 * k, 1.42, 1.46), e.at(2.35 + 0.07 * k, 1.55, 1.50)], 0.012, 6)
    for k in range(9):
        lathe(b, "crystal", [(0.028, 0.0), (0.031, 0.05), (0.036, 0.13)], e.at(3.1 + 0.085 * (k % 5), 1.112, 1.32 + 0.09 * (k // 5)), 14)
    # Behind it a cabinet, and shelves with light at their backs.
    b.box("in_panel", e, (d0 - 0.2, d1 + 0.2), (0, 0.95), (0, 0.46), skip="o")
    b.box("in_marble", e, (d0 - 0.22, d1 + 0.22), (0.95, 0.985), (0, 0.49), edge=0.008)
    for x in np.linspace(d0 - 0.1, d1 + 0.1, 4):
        b.box("in_panel", e, (x - 0.025, x + 0.025), (0.98, 2.98), (0, 0.27))
    b.box("in_panel", e, (d0 - 0.18, d1 + 0.18), (2.96, 3.12), (0, 0.33), edge=0.02)
    for h in (1.34, 1.75, 2.16, 2.57):
        b.box("in_panel", e, (d0 - 0.1, d1 + 0.1), (h, h + 0.025), (0, 0.25), skip="aA")
        b.box("led", e, (d0 - 0.06, d1 + 0.06), (h - 0.010, h), (0.012, 0.024), skip="oHaA")
        bottles(b, e, (d0, d1), h + 0.025, 0.14, rng)
    b.box("led", e, (d0 - 0.06, d1 + 0.06), (2.95, 2.96), (0.012, 0.024), skip="oHaA")
    # The machine for coffee.
    b.box("in_zinc", e, (3.45, 4.35), (1.06, 1.42), (0.06, 0.46), edge=0.03)
    b.box("black", e, (3.52, 4.28), (1.12, 1.24), (0.46, 0.47), edge=0.004)
    b.box("in_zinc", e, (3.45, 4.35), (0.99, 1.03), (0.06, 0.52), edge=0.01)
    for x in (3.7, 4.1):
        lathe(b, "in_zinc", [(0.03, 0.0), (0.035, 0.05), (0.0, 0.055)], e.at(x, 1.12, 0.52), 14)
        b.tube("black", [e.at(x, 1.13, 0.54), e.at(x, 1.12, 0.70)], 0.013, 8)
    for x in np.linspace(3.5, 4.3, 9):
        lathe(b, "china", [(0.0, 0.0), (0.022, 0.0), (0.036, 0.05), (0.034, 0.05), (0.02, 0.004), (0.0, 0.004)], e.at(x, 1.425, 0.26), 12)
    for d in (1.95, 2.85, 3.75, 4.65):
        shaded(b, e.at(d, 1.98, 1.46))


# Tables in the room: along the front and how deep, and which way their two chairs face.
ROOM_TABLES = [(4.95, -1.15, 0), (7.05, -1.25, 0), (5.7, -3.05, 0), (1.9, -1.2, 0), (-0.6, -1.2, 0), (-3.4, -1.25, 0), (3.1, -3.3, 0), (-1.9, -3.4, 0)]
BENCH_TABLES = [-4.4, -2.5, -0.6, 1.3, 3.2, 5.1]


def room(b, f):
    """The room behind the windows: a bar with bottles at its far end, a bench below mirrors, and lamps."""
    a0, a1 = LONG
    w = Frame(f.at(0, 0, -DEEP), f.along, f.out)
    e = Frame(f.at(a1, 0, 0), -f.out, -f.along)
    near = Frame(f.at(a0, 0, 0), -f.out, f.along)
    b.box("in_tiles", f, (a0, a1), (-0.02, 0.0), (-DEEP, 0), skip="aAhoO")
    b.box("in_ceiling", f, (a0, a1), (HIGH, HIGH + 0.05), (-DEEP, -0.1), skip="aAHoO")
    for g, long in ((w, (a0, a1)), (e, (0.1, DEEP)), (near, (0.1, DEEP))):
        b.box("in_wall", g, long, (0, HIGH), (-0.05, 0), skip="aAhHo")
        b.profile("in_ceiling", g, [(4.02, 0.0), (4.04, 0.05), (4.12, 0.07), (4.2, 0.17), (4.26, 0.2), (HIGH, 0.21)], long)
    panels(b, w, (a0, a1))
    panels(b, e, (0.1, 1.3))
    panels(b, e, (5.4, DEEP))
    panels(b, near, (0.1, DEEP))
    bar(b, e)
    # The way to the kitchen, and the menu on a board with its own lamp.
    b.box("kitchen", e, (5.75, 6.55), (0.0, 2.1), (0.041, 0.043), skip="aAhHo")
    for x0, x1, y0, y1 in ((5.65, 5.75, 0, 2.2), (6.55, 6.65, 0, 2.2), (5.75, 6.55, 2.1, 2.2)):
        b.box("in_panel", e, (x0, x1), (y0, y1), (0.0, 0.08), edge=0.008)
    b.box("in_panel", e, (0.28, 1.18), (1.42, 2.62), (0.0, 0.03), edge=0.006)
    b.box("in_menu", e, (0.32, 1.14), (1.46, 2.58), (0.03, 0.034), skip="aAhHo", uv=lambda x, y, z: np.stack([(1.14 - x) / 0.82, 1 - (y - 1.46) / 1.12], 1))
    b.box("in_brass", e, (0.48, 0.98), (2.74, 2.77), (0.14, 0.18), edge=0.006, skip="h")
    b.box("led", e, (0.5, 0.96), (2.735, 2.74), (0.145, 0.175), skip="HaAoO")
    for x in (0.55, 0.91):
        b.tube("in_brass", [e.at(x, 2.66, 0.02), e.at(x, 2.78, 0.09), e.at(x, 2.765, 0.15)], 0.006, 6)
    # The bench, with mirrors and lamps above it.
    long = (-5.4, 6.2)
    b.box("black", w, long, (0, 0.16), (0.03, 0.46), skip="o")
    n = 10
    for k in range(n):
        x0, x1 = long[0] + (long[1] - long[0]) * k / n, long[0] + (long[1] - long[0]) * (k + 1) / n
        b.box("in_leather", w, (x0 + 0.004, x1 - 0.004), (0.16, 0.46), (0.03, 0.56), edge=0.035)
        b.box("in_leather", w, (x0 + 0.004, x1 - 0.004), (0.44, 1.06), (0.03, 0.16), edge=0.03)
    b.box("in_panel", w, long, (1.06, 1.12), (0.0, 0.19), edge=0.012)
    for x in (-4.3, -1.9, 0.5, 2.9, 5.3):
        b.box("in_mirror", w, (x - 0.85, x + 0.85), (1.42, 2.92), (0.03, 0.034), skip="oaAhH")
        for x0, x1, y0, y1 in ((x - 0.93, x - 0.85, 1.34, 3.0), (x + 0.85, x + 0.93, 1.34, 3.0), (x - 0.85, x + 0.85, 1.34, 1.42), (x - 0.85, x + 0.85, 2.92, 3.0)):
            b.box("in_brass", w, (x0, x1), (y0, y1), (0.0, 0.05), edge=0.012)
    for x in (-5.5, -3.1, -0.7, 1.7, 4.1, 6.5):
        sconce(b, w, x, 2.1)
    for a, o in ((-4.2, -2.0), (-1.4, -4.2), (0.9, -2.0), (2.9, -4.3), (4.9, -2.1), (6.7, -4.0), (7.0, -1.7)):
        globe(b, f.at(a, 2.75, o))


def front(b, f):
    """The windows on this side of the pillar that is beside the camera, like those beyond it."""
    top = 2.98
    b.box("lacquer", f, (2.86, 3.16), (0, 4.4), (-0.1, 0.12), edge=0.006, skip="hH")
    b.box("lacquer", f, (-6.25, -5.9), (0, 4.4), (-0.1, 0.12), edge=0.006, skip="hH")
    # The menu for those who pass by, in a case with a lamp.
    b.box("in_brass", f, (-6.24, -5.92), (1.22, 1.76), (0.12, 0.16), edge=0.008, skip="o")
    b.box("menu_case", f, (-6.215, -5.945), (1.245, 1.735), (0.16, 0.1605), skip="aAhHo", uv=lambda x, y, z: np.stack([(-5.945 - x) / 0.27, 1 - (y - 1.245) / 0.49], 1))
    posts = np.linspace(-5.88, 2.84, 9)
    for a, q in zip(posts[:-1], posts[1:]):
        b.box("frame", f, (a - 0.022, a + 0.022), (0, top), (-0.05, 0.07), edge=0.004, skip="hH")
        b.box("frame", f, (a - 0.03, a + 0.03), (3.4, 4.05), (-0.04, 0.04), edge=0.003, skip="hH")
        for x in (a + 0.026, q - 0.071):
            b.box("frame", f, (x, x + 0.045), (0.02, top - 0.03), (-0.045, 0.012), edge=0.004, skip="hH")
        for y0, y1 in ((0.02, 0.5), (top - 0.1, top - 0.035)):
            b.box("frame", f, (a + 0.071, q - 0.071), (y0, y1), (-0.03, 0.035), edge=0.004, skip="aA")
        b.box("glass", f, (a + 0.07, q - 0.07), (0.5, top - 0.1), (0.0, 0.005), skip="aAhHo")


def bentwood_chair():
    """A chair of bent beech, with a round seat. It faces -z."""
    b = Bag()
    b.turned("bentwood", [(0.0, 0.445), (0.195, 0.445), (0.205, 0.455), (0.205, 0.468), (0.19, 0.475), (0.0, 0.468)], sides=24, smooth=50)
    for s in (-1, 1):
        b.tube("bentwood", [(s * 0.17, 0.0, -0.18), (s * 0.13, 0.45, -0.13)], 0.014, 7)
    t = np.linspace(0, np.pi, 13)
    for wide, high in ((0.19, 0.90), (0.12, 0.82)):
        x, y = -wide * np.cos(t), 0.52 + (high - 0.52) * np.sin(t) ** 0.7
        arch = np.stack([x, y, 0.15 + 0.16 * (y - 0.45)], 1)
        feet = [(-0.17, 0.0, 0.22), (-0.16, 0.46, 0.14)] if wide > 0.15 else [(-0.10, 0.46, 0.15)]
        b.tube("bentwood", [*feet, *arch, *[(-p[0], p[1], p[2]) for p in feet[::-1]]], 0.013, 7)
    a = np.linspace(0, 2 * np.pi, 17)[:-1]
    b.tube("bentwood", np.stack([0.155 * np.cos(a), np.full(16, 0.22), 0.155 * np.sin(a)], 1), 0.009, 6, closed=True)
    return b


def candle():
    """A small glass with a candle in it."""
    b = Bag()
    b.turned("candle_glass", [(0.0, 0.0), (0.026, 0.0), (0.031, 0.01), (0.034, 0.062), (0.032, 0.063), (0.029, 0.045), (0.0, 0.043)], sides=20, smooth=50)
    b.ball("flame", (0, 0.056, 0), 0.0055, 8, stretch=(1, 2.3, 1))
    return b


# Where candles stand on the tables of the terrace: x and z.
CANDLES = [(1.13, -4.03), (-0.66, -2.95), (-0.73, -4.62), (1.17, -5.27), (0.93, -8.56), (-0.72, -5.88), (1.47, -6.37)]


def furnish(s, f, table):
    """Tables, chairs and candles. `s` is the scene and `table` makes one of its tables."""
    spots = [(a, o, t) for a, o, t in ROOM_TABLES] + [(a, -DEEP + 0.92, 90) for a in BENCH_TABLES]
    for a, o, turn in spots:
        x, y, z = f.at(a, 0, o)
        s.add("table", table, (x, 0, z), 20)
        s.add("candle", candle, (x + 0.05, 0.7315, z - 0.08), 0)
        for side in (-1, 1) if turn == 0 else (1,):
            p = f.at(a + 0.56 * side, 0, o) if turn == 0 else f.at(a, 0, o + 0.56)
            s.add("bentwood_chair", bentwood_chair, tuple(p), -2.66 + (180 if side > 0 else 0) if turn == 0 else 87.3)
    for x, z in CANDLES:
        s.add("candle", candle, (x, 0.733, z), 0)


# --- On the front of the café

# How far the wall above the awning stands out from the windows below it.
WALL = 0.65


def outside(b, f):
    """Lamps in the ceiling of the terrace, a red tube above the canvas, and lamps that shine up the wall."""
    for a in np.arange(-3.0, 9.5, 1.35):
        c = f.at(a, 3.866, 0.52)
        b.turned("black", [(0.036, 0.0), (0.05, 0.0), (0.052, 0.006)], c - (0, 0.006, 0), 20)
        b.turned("downlight", [(0.0, 0.0), (0.036, 0.0)], c - (0, 0.003, 0), 16)
    for a in np.arange(-3.9, 9.6, 1.5):
        b.tube("neon_red", [f.at(a, 3.98, 0.9), f.at(min(a + 1.46, 9.65), 3.98, 0.9)], 0.008, 6)
        b.box("black", f, (a - 0.01, a + 0.01), (3.9, 3.985), (0.88, 0.92))
    for a in (-5.32, -2.43, 0.46, 3.35, 6.24, 9.12):
        c = f.at(a, 4.86, WALL + 0.24)
        b.box("black", f, (a - 0.09, a + 0.09), (4.76, 4.85), (WALL + 0.16, WALL + 0.32), edge=0.01, skip="H")
        b.box("black", f, (a - 0.02, a + 0.02), (4.79, 4.82), (WALL, WALL + 0.17))
        b.quad("uplight", c + (0.0, 0, 0.05), c + (0.05, 0, 0.0), c - (0.0, 0, 0.05), c - (0.05, 0, 0.0))


# --- The street

# Where old lanterns on posts stand: x, z and how high their light is.
OLD_LANTERNS = [(CURB + 0.35, 2.6, 3.5), (CURB + 0.35, 14.0, 3.5), (STREET + 2.2, -11.8, 3.5), (STREET + 2.2, 4.0, 3.5), (STREET + 2.2, 20.0, 3.5), (STREET - 5.2, -31.8, 3.5)]


def old_lantern(b, at):
    """One of the lanterns of Paris, a glass case with four sides on a post of cast iron."""
    x, z, high = at
    c = (x, 0.0, z)
    b.turned("iron", [(0.17, 0.0), (0.17, 0.10), (0.14, 0.14), (0.13, 0.55), (0.15, 0.60), (0.10, 0.68), (0.075, 0.95), (0.09, 1.0), (0.052, 1.06), (0.042, high - 0.35), (0.06, high - 0.3), (0.035, high - 0.24), (0.03, high - 0.06), (0.09, high)], c, 20, smooth=40)
    low, top, tall = 0.105, 0.185, 0.46
    corner = lambda r, y: [np.array([x + r * i, high + y, z + r * j]) for i, j in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    p, q = corner(low, 0.0), corner(top, tall)
    for k in range(4):
        i = (k + 1) % 4
        b.quad("lantern_glass", p[k], p[i], q[i], q[k], [(0, 1), (1, 1), (1, 0), (0, 0)])
        b.tube("iron", [p[k], q[k]], 0.011, 5)
        b.tube("iron", [q[k], q[i]], 0.014, 5)
        b.tube("iron", [p[k], p[i]], 0.012, 5)
    b.turned("iron", [(0.20, 0.0), (0.19, 0.03), (0.13, 0.13), (0.10, 0.15), (0.11, 0.17), (0.06, 0.24), (0.02, 0.26), (0.02, 0.32), (0.0, 0.34)], (x, high + tall, z), 4 * 5, smooth=40)


def street(b, lamps):
    """Lanterns, and the bowls of glass below the heads of the tall lamps, which are at `lamps`."""
    for at in OLD_LANTERNS:
        old_lantern(b, at)
    for p in lamps:
        b.turned("lamp_head", [(0.0, -0.20), (0.09, -0.185), (0.16, -0.145), (0.19, -0.083)], p, 20, smooth=60)


def headlights(b, cars):
    """The front lamps of cars, each with the place of the car, and the height and distance of its lamps."""
    for (x, y, z), high, apart, front in cars:
        for s in (-1, 1):
            b.turned("headlight", [(0.0, 0.0), (0.05, 0.0), (0.062, -0.01)], (x + s * apart, y + high, z + front), 16, turn=tilt((1, 0, 0), -90))


# --- Who is inside


def guests(f):
    def at(a, o):
        x, _, z = f.at(a, 0, o)
        return float(x), float(z)

    away, here = -2.66, 177.34
    return [
        someone("barman", "Business_Male_04", at(8.95, -3.0), here + 12, "idle_look_around_01", 0.0, dye=(0.9, 0.9, 0.9)),
        someone("in_talk", "Male_Adult_09", at(7.55, -2.35), away + 40, "gestic_talk_neutral_01", 0.0, dye=(0.3, 0.3, 0.36), keeps=0.5),
        someone("in_listen", "Female_Adult_17", at(7.6, -3.1), away - 25, "drink_idle", 0.0),
        someone("in_a", "Female_Adult_01", at(4.95 - 0.53, -1.15), away, "sit_table_idle_neutral_01", 0.46),
        someone("in_b", "Male_Adult_12", at(4.95 + 0.53, -1.15), here, "sit_table_gestic_thoughtful", 0.46),
        someone("in_c", "Female_Adult_07", at(5.7 - 0.53, -3.05), away, "sit_table_gestic_thoughtful", 0.46, 1.4),
        someone("in_d", "Business_Male_07", at(5.7 + 0.53, -3.05), here, "sit_table_idle_neutral_01", 0.46, 2.0),
    ]


# --- The pictures


def tiles(save):
    """Floor tiles in cream and dark red, worn where people walk."""
    rng = np.random.default_rng(31)
    n = 1024
    y, x = np.mgrid[0:n, 0:n] / n * 6
    check = (np.floor(x) + np.floor(y)) % 2
    own = rng.random((6, 6))[np.floor(y).astype(int), np.floor(x).astype(int)]
    light = np.where(check[..., None] > 0, [0.36, 0.30, 0.21], [0.11, 0.028, 0.018]) * (0.85 + 0.3 * own + 0.1 * noise(rng, (n, n), 160, 5))[..., None]
    seam = np.minimum(np.minimum(x % 1, 1 - x % 1), np.minimum(y % 1, 1 - y % 1)) < 0.012
    light[seam] = [0.07, 0.06, 0.05]
    save("in_tiles", picture(light), "bc7", True)


def grid(save):
    """The metal sheet around a burner, whose holes glow and whose metal glows less."""
    n = 128
    y, x = np.mgrid[0:n, 0:n] / n * 4
    row = np.floor(y)
    r = np.hypot((x + 0.5 * (row % 2)) % 1 - 0.5, y % 1 - 0.5)
    save("burner_grid", picture(np.repeat(np.where(r < 0.33, 1.0, 0.28)[..., None], 3, 2)), "bc7", True)


def lantern_glow(save):
    """The light on a pane of a lantern, brightest in front of the lamp."""
    n = 128
    y, x = np.mgrid[0:n, 0:n] / n
    near = np.exp(-((x - 0.5) ** 2 / 0.045 + (y - 0.45) ** 2 / 0.06))
    save("lantern_glow", picture(np.repeat((0.16 + 0.84 * near)[..., None], 3, 2)), "bc7", True)


def candle_glow(save):
    """The light on the glass around a candle, brightest beside the flame at its rim."""
    n = 64
    y = (np.arange(n) + 0.5)[:, None, None] / n * 0.1
    light = (0.22 + 0.78 * np.exp(-(((y - 0.066) / 0.022) ** 2))) * np.array([1.0, 0.92, 0.8])
    save("candle_glow", picture(np.broadcast_to(light, (n, n, 3))), "bc7", True)


def homes(save):
    """Rooms as they look from the street below: a ceiling with its lamp, curtains, and the tops of furniture."""
    for k, (wall, cloth, warm) in enumerate((((0.62, 0.50, 0.34), (0.75, 0.62, 0.42), 2600), ((0.55, 0.56, 0.50), (0.62, 0.30, 0.18), 2900), ((0.70, 0.60, 0.46), (0.80, 0.74, 0.62), 2700), ((0.42, 0.44, 0.48), (0.34, 0.36, 0.42), 3400))):
        rng = np.random.default_rng(40 + k)
        h, w = 512, 256
        y, x = np.mgrid[0:h, 0:w]
        u, v = x / w, y / h
        lx, ly = rng.uniform(0.35, 0.65), rng.uniform(0.14, 0.24)
        pool = 1 / (1 + ((u - lx) ** 2 * 0.5 + (v - ly) ** 2 * 3.0) * 7)
        im = Image.new("L", (w, h), 255)
        d = ImageDraw.Draw(im)
        # Pictures and shelves on the wall, and furniture in front of it.
        for _ in range(3):
            a, c = rng.uniform(0.2, 0.7) * w, rng.uniform(0.38, 0.6) * h
            d.rectangle([a, c, a + rng.uniform(20, 60), c + rng.uniform(24, 70)], fill=int(rng.uniform(40, 170)))
        top = rng.uniform(0.70, 0.82) * h
        d.rectangle([rng.uniform(0.1, 0.4) * w, top, rng.uniform(0.6, 0.95) * w, h], fill=60)
        d.ellipse([0.3 * w, top - 26, 0.52 * w, top + 60], fill=50)
        things = np.asarray(im.filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255
        light = np.array(wall) * (pool * things * np.where(v < 0.1, 1.25, 1.0))[..., None]
        # The curtains at both sides hang in folds.
        side = np.minimum(u, 1 - u)
        fold = 0.55 + 0.45 * np.sin(u * w * 0.33 + 1.5 * np.sin(v * 3))
        light = np.where((side < 0.17 + 0.03 * np.sin(v * 5))[..., None], np.array(cloth) * (0.5 * pool * fold)[..., None], light)
        lamp = np.exp(-(((u - lx) * w) ** 2 + ((v - ly) * h) ** 2) / 11.0**2)
        light = (light * 0.75 + 2.5 * lamp[..., None]) * heat(warm)
        save(f"home_{k}", picture(light), "bc7", True)


def shops(save):
    """Shop windows from the street: goods on shelves or on dolls, below spots."""
    goods = [(0.7, 0.5, 0.3), (0.3, 0.05, 0.06), (0.08, 0.12, 0.25), (0.6, 0.55, 0.45), (0.05, 0.05, 0.06), (0.5, 0.3, 0.1), (0.2, 0.25, 0.12)]
    for k, warm in enumerate((3000, 3300, 2700, 3900)):
        rng = np.random.default_rng(60 + k)
        n = 512
        y, x = np.mgrid[0:n, 0:n] / n
        im = Image.new("RGB", (n, n), (188, 180, 168))
        d = ImageDraw.Draw(im)
        color = lambda: tuple(int(255 * v ** (1 / 2.2)) for v in np.array(goods[rng.integers(len(goods))]) * rng.uniform(0.7, 1.2))
        d.rectangle([0, 400, n, n], fill=(120, 100, 80))
        if k in (1, 2):
            for row in range(4):
                top = 70 + 88 * row
                d.rectangle([20, top + 66, n - 20, top + 72], fill=(90, 74, 60))
                a = 28
                while a < n - 50:
                    wide, tall = rng.uniform(12, 44) if k == 1 else rng.uniform(26, 50), rng.uniform(26, 58)
                    d.rectangle([a, top + 66 - tall, a + wide, top + 66], fill=color())
                    a += wide + rng.uniform(2, 14)
        else:
            d.rectangle([60, 60, 230, 380], fill=(150, 140, 130))
            for a in (130, 270, 400):
                c = color()
                d.ellipse([a - 13, 120, a + 13, 156], fill=(214, 202, 190))
                d.polygon([(a - 34, 170), (a + 34, 170), (a + 24, 270), (a + 40, 400), (a - 40, 400), (a - 24, 270)], fill=c)
                d.rectangle([a - 14, 400, a + 14, 450], fill=(60, 50, 46))
        base = (np.asarray(im.filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255) ** 2.2
        light = 0.22 + 0.25 * (1 - y)
        spots = np.zeros((n, n))
        for a in np.linspace(0.12, 0.88, 5):
            light = light + 0.55 * np.exp(-((x - a) ** 2) / 0.006 * (0.25 / (0.1 + y)) ** 1.2) * np.exp(-y * 1.1)
            spots += np.exp(-(((x - a) * n) ** 2 + ((y - 0.045) * n) ** 2) / 5.0**2)
        save(f"shop_{k}", picture((base * light[..., None] * 1.1 + 2.0 * spots[..., None]) * heat(warm)), "bc7", True)


def bus_inside(save):
    """The front window of a bus: lamps below its ceiling, bars, seats and the driver."""
    w, h = 512, 300
    im = Image.new("RGB", (w, h), (52, 56, 54))
    d = ImageDraw.Draw(im)
    d.polygon([(150, 70), (362, 70), (320, 150), (192, 150)], fill=(150, 156, 150))
    for a in (190, 322):
        d.polygon([(a - 8, 70), (a + 8, 70), (256 + (a - 256) * 0.6 + 3, 140), (256 + (a - 256) * 0.6 - 3, 140)], fill=(255, 255, 246))
    for a in (170, 215, 300, 345):
        d.line([(a, 80), (a, 260)], fill=(190, 160, 60), width=3)
    rng = np.random.default_rng(71)
    for _ in range(12):
        a, c = rng.uniform(130, 380), rng.uniform(165, 205)
        d.ellipse([a - 11, c - 14, a + 11, c + 14], fill=(26, 22, 20))
        d.rectangle([a - 20, c + 12, a + 20, h], fill=(20, 20, 26))
    d.ellipse([70, 110, 108, 158], fill=(60, 42, 34))
    d.rectangle([44, 156, 134, h], fill=(16, 18, 28))
    d.rectangle([0, 230, w, h], fill=(6, 6, 7))
    save("bus_inside", im.filter(ImageFilter.GaussianBlur(1.5)), "bc7", True)


def menu(save):
    """What there is to eat, in chalk."""
    w, h = 768, 1040
    im = Image.new("RGB", (w, h), (22, 24, 23))
    d = ImageDraw.Draw(im)
    chalk = "Chalkduster.ttf"
    d.text((w / 2, 90), "Plats du jour", font=font(86, chalk), fill=(226, 224, 214), anchor="mm")
    d.line([(150, 160), (w - 150, 156)], fill=(200, 198, 190), width=5)
    for k, (dish, price) in enumerate((("Soupe à l'oignon", "9"), ("Œuf mayonnaise", "7"), ("Confit de canard", "19"), ("Steak frites", "21"), ("Moules marinières", "17"), ("Croque-monsieur", "13"), ("Tarte aux pommes", "8"), ("Crème brûlée", "8"))):
        y = 230 + 92 * k
        d.text((52, y), dish, font=font(48, chalk), fill=(214, 212, 200) if k % 3 else (232, 200, 120), anchor="lm")
        d.text((w - 52, y), price, font=font(50, chalk), fill=(226, 224, 214), anchor="rm")
    save("in_menu", im.filter(ImageFilter.GaussianBlur(1)), "bc7", True)


def menu_case(save):
    """The menu on paper, and the light of the lamp above it."""
    w, h = 432, 784
    im = Image.new("RGB", (w, h), (238, 230, 212))
    d = ImageDraw.Draw(im)
    d.text((w / 2, 60), "Le Merle Bavard", font=font(46, "Brush Script.ttf"), fill=(120, 16, 24), anchor="mm")
    rng = np.random.default_rng(9)
    y = 120
    for k in range(26):
        if k % 7 == 0:
            d.text((w / 2, y + 8), ("Entrées", "Plats", "Desserts", "Boissons")[k // 7], font=font(26, "Didot.ttc"), fill=(40, 34, 30), anchor="mm")
        else:
            d.rectangle([40, y + 4, 40 + rng.uniform(150, 280), y + 9], fill=(92, 84, 76))
            d.rectangle([w - 70, y + 4, w - 42, y + 9], fill=(92, 84, 76))
        y += 25
    save("menu_case", im, "bc7", True)
    down = np.exp(-np.linspace(0, 1, h) * 1.4)[:, None, None]
    save("menu_case_lit", picture((np.asarray(im).astype(np.float32) / 255) ** 2.2 * down), "bc7", True)


def lit_signs(save):
    """The pictures of signs again, as the light that comes through them."""

    def keep(name, image, kind, srgb):
        if name in AT_NIGHT:
            save(f"{name}_lit", image, kind, srgb)

    honore_textures.posters(keep)
    honore_textures.signs(keep)


ALL = (tiles, grid, lantern_glow, candle_glow, homes, shops, bus_inside, menu, menu_case, lit_signs)
