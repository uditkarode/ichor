"""The materials of tools/honore.py, and the pictures that they need.

Colors are the share of light that a surface reflects. The pictures are made here, with details from scans of Poly Haven
(CC0) that are downloaded to assets/cache/honore. Large surfaces have one picture for all of them, so that nothing repeats.
"""
import functools
import pathlib
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

import glassware
from pack import put, to_dds
from props import FONTS, fetch

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "assets/cache/honore"

STREET, CORNER, CURB = -16.2, -35.2, -2.81

# The heights that the pictures of the long house show, in meters.
WALL_UP = (-0.2, 18.2)
# Where its bays begin, how wide they are, and the part of a bay that is open on the ground floor.
FIRST, BAY, OPEN = 0.35, 3.25, 2.1
BAYS = [(FIRST + (k + 0.5) * BAY - OPEN / 2, FIRST + (k + 0.5) * BAY + OPEN / 2) for k in range(39)]
# The three pictures of the house: where the wall begins, the way along it, the part that is shown in meters, how many
# pixels each meter gets, and the openings of the ground floor.
HOUSE = {
    "stone": ((STREET, CORNER), (0.0, -1.0), (-12.0, 130.0), 57.6, BAYS),
    "stone_near": ((STREET, CORNER), (0.0, -1.0), (-1.0, 27.0), 200.0, BAYS[:8]),
    "stone_corner": ((STREET, CORNER), (-0.7448, 0.6673), (-1.0, 5.4), 200.0, [(0.98, 3.13)]),
}
# The part of the sidewalk that has its own picture.
WALK_ALONG, WALK_ACROSS = (-6.0, 26.0), (CURB, CURB + 8.0)


def on_wall(material):
    (x, z), (dx, dz), (a0, a1), _, _ = HOUSE[material]

    def project(pos, nor):
        px, pz = pos[:, 0] - x, pos[:, 2] - z
        out = -px * dz + pz * dx
        a, h = px * dx + pz * dz + out, pos[:, 1] + out * 0.3
        return np.stack([(a - a0) / (a1 - a0), 1 - (h - WALL_UP[0]) / (WALL_UP[1] - WALL_UP[0])], 1)

    return project


def on_walk(pos, nor):
    return np.stack([(-pos[:, 2] - WALK_ALONG[0]) / 16.0, (pos[:, 0] - WALK_ACROSS[0]) / 8.0], 1)


def on_walk_part(start, long, wide):
    """A part of that picture, from `start` along the street."""
    return lambda pos, nor: np.stack([(-pos[:, 2] - start) / long, (pos[:, 0] - WALK_ACROSS[0]) / wide], 1)


def flat_on_ground(size):
    return lambda pos, nor: np.stack([pos[:, 0], pos[:, 2]], 1) / size


def standing(size, start=0.0):
    """For walls of any heading: along the wall and up. The picture begins `start` meters before zero."""

    def project(pos, nor):
        flat = np.abs(nor[:, 1]) > 0.7
        a = np.where(np.abs(nor[:, 0]) > np.abs(nor[:, 2]), pos[:, 2], pos[:, 0])
        return np.stack([np.where(flat, pos[:, 0], a) + start, np.where(flat, pos[:, 2], -pos[:, 1])], 1) / size

    return project


MATERIALS = {
    "stone": {"color": (0.80, 0.87, 0.95), "rough": 0.9, "maps": {"color": "wall", "normal": "wall_normal"}, "project": on_wall("stone")},
    "stone_near": {"color": (1.03, 0.98, 0.93), "rough": 0.9, "maps": {"color": "wall_near", "normal": "wall_near_normal"}, "project": on_wall("stone_near")},
    "stone_corner": {"color": (1.17, 1.05, 0.93), "rough": 0.9, "maps": {"color": "wall_corner", "normal": "wall_corner_normal"}, "project": on_wall("stone_corner")},
    "stone_far": {"color": (0.85, 0.93, 0.95), "rough": 0.9, "maps": {"color": "blocks", "normal": "blocks_normal"}, "project": standing(8.0)},
    "stone_front": {"color": (0.95, 1.05, 1.02), "rough": 0.9, "maps": {"color": "blocks", "normal": "blocks_normal"}, "project": standing(8.0)},
    "stone_haze": {"color": (0.98, 1.15, 1.34), "rough": 0.9, "maps": {"color": "blocks", "normal": "blocks_normal"}, "project": standing(8.0)},
    "roof_blue": {"color": (0.15, 0.23, 0.32), "rough": 0.5},
    "stone_mild": {"color": (0.66, 0.74, 0.76), "rough": 0.9, "maps": {"color": "blocks", "normal": "blocks_normal"}, "project": standing(8.0)},
    "stone_dim": {"color": (0.16, 0.22, 0.25), "rough": 0.9, "maps": {"color": "blocks", "normal": "blocks_normal"}, "project": standing(8.0)},
    "stone_sun": {"color": (1.62, 1.54, 1.46), "rough": 0.9, "maps": {"color": "blocks", "normal": "blocks_normal"}, "project": standing(8.0)},
    "lead": {"color": (0.17, 0.165, 0.16), "rough": 0.6},
    "slate": {"color": (0.92, 1.08, 0.84), "rough": 0.55, "maps": {"color": "slate"}, "project": standing(3.0)},
    "zinc": {"color": (0.16, 0.18, 0.20), "rough": 0.6},
    "roof": {"color": (0.2, 0.2, 0.2), "rough": 0.9},
    "dormer": {"color": (0.150, 0.175, 0.185), "rough": 0.75},
    "iron": {"color": (0.022, 0.023, 0.028), "rough": 0.45},
    "sash": {"color": (0.30, 0.31, 0.32), "rough": 0.5},
    "corbel": {"color": (0.23, 0.195, 0.155), "rough": 0.9},
    "ledge": {"color": (0.205, 0.176, 0.142), "rough": 0.9},
    "trim_dark": {"color": (0.17, 0.15, 0.12), "rough": 0.9},
    "soot": {"color": (0.085, 0.072, 0.056), "rough": 0.9},
    # The inner panes of windows, with a dark room behind them, and what is behind the glass of a shop.
    "pane": {"color": (0.05, 0.056, 0.060), "rough": 0.03, "metal": 1.0},
    "display": {"color": (0.008, 0.010, 0.010), "rough": 0.6, "mirror": 0.01},
    "windowpane": {"color": (0.88, 0.92, 0.90), "rough": 0.03, "glass": True},
    "tubelight": {"color": (0.8, 0.8, 0.8), "rough": 0.6, "glow": (3.2, 3.3, 3.0)},
    "blind": {"color": (0.38, 0.38, 0.35), "rough": 0.9},
    "shutter": {"color": (0.33, 0.35, 0.35), "rough": 0.35, "maps": {"color": "shutter"}},
    "film": {"color": (0.40, 0.66, 0.74), "rough": 0.45, "maps": {"color": "film"}, "size": 2.1},
    "film_ochre": {"color": (0.42, 0.26, 0.10), "rough": 0.45, "maps": {"color": "film"}, "size": 2.1},
    "plate": {"rough": 0.2, "maps": {"color": "plate"}},
    "lit_wall": {"color": (0.26, 0.18, 0.11), "rough": 0.8, "glow": (0.03, 0.022, 0.013)},
    "dark": {"color": (0.01, 0.01, 0.01), "rough": 0.9},
    "black": {"color": (0.012, 0.012, 0.013), "rough": 0.4},
    "drainpipe": {"color": (0.005, 0.005, 0.0045), "rough": 0.7, "mirror": 0.005},
    "transom": {"color": (0.008, 0.008, 0.010), "rough": 0.9, "mirror": 0.004},
    "lacquer": {"color": (0.008, 0.008, 0.009), "rough": 0.6, "metal": 1.0},
    "white": {"color": (0.72, 0.73, 0.74), "rough": 0.5},
    "road": {"rough": 0.95, "maps": {"color": "road", "normal": "road_normal"}, "project": flat_on_ground(4.0)},
    "gutter": {"color": (0.022, 0.021, 0.020), "rough": 0.8},
    "curb": {"color": (0.38, 0.34, 0.29), "rough": 0.85, "maps": {"color": "granite"}, "project": flat_on_ground(1.0)},
    "slabs": {"color": (0.90, 0.90, 0.88), "rough": 0.6, "mirror": 0.028, "maps": {"color": "walk", "normal": "walk_normal"}, "project": on_walk},
    "slabs_near": {"color": (0.90, 0.90, 0.88), "rough": 0.6, "mirror": 0.028, "maps": {"color": "walk_near", "normal": "walk_near_normal"}, "project": on_walk_part(1.0, 16 / 3, 16 / 3)},
    "slabs_mid": {"color": (0.90, 0.90, 0.88), "rough": 0.6, "mirror": 0.028, "maps": {"color": "walk_mid", "normal": "walk_mid_normal"}, "project": on_walk_part(1.0 + 16 / 3, 32 / 3, 8.0)},
    "slabs_far": {"color": (0.90, 0.90, 0.88), "rough": 0.9, "mirror": 0.012, "maps": {"color": "walk"}, "project": on_walk},
    "frame": {"color": (2.0, 2.05, 1.95), "rough": 1.0, "coat": 0.3, "maps": {"color": "anodized", "shine": "anodized_shine"}, "size": 0.7},
    "frame_side": {"color": (0.55, 0.58, 0.57), "rough": 1.0, "coat": 0.3, "maps": {"color": "anodized", "shine": "anodized_shine"}, "size": 0.7},
    "panel": {"color": (0.115, 0.128, 0.115), "rough": 0.45},
    "word_beer": {"color": (0.62, 0.16, 0.12), "rough": 0.35, "cut": True, "maps": {"color": "word_beer"}},
    "glass": {"color": (0.93, 0.95, 0.94), "rough": 0.03, "glass": True},
    "steel": {"color": (0.56, 0.55, 0.53), "rough": 0.3, "metal": 1.0},
    "neon": {"color": (0.8, 0.8, 0.8), "rough": 0.6, "glow": (6.0, 4.2, 0.8)},
    "bright": {"color": (0.75, 0.76, 0.78), "rough": 0.5, "glow": (2.6, 2.7, 2.75)},
    "word_white": {"color": (0.9, 0.82, 0.84), "rough": 0.4, "glow": (2.6, 1.7, 2.0), "cut": True, "maps": {"color": "word_white"}},
    "word_gold": {"color": (0.85, 0.60, 0.08), "rough": 0.35, "cut": True, "maps": {"color": "word_gold"}},
    "terracotta": {"color": (0.36, 0.09, 0.04), "rough": 0.8},
    "leaf": {"color": (0.09, 0.16, 0.03), "rough": 0.6, "thin": 0.45},
    "petal": {"color": (0.6, 0.05, 0.08), "rough": 0.6, "thin": 0.45},
    "flag_blue": {"color": (0.05, 0.13, 0.36), "rough": 0.8, "thin": 0.25},
    "flag_red": {"color": (0.55, 0.02, 0.03), "rough": 0.8, "thin": 0.25},
    "bus_green": {"color": (0.03, 0.22, 0.17), "rough": 0.5, "coat": 0.05},
    "bus_white": {"color": (0.55, 0.58, 0.58), "rough": 0.5, "coat": 0.05},
    "bus_glass": {"color": (0.012, 0.014, 0.015), "rough": 0.03},
    "bus_lamps": {"color": (0.02, 0.02, 0.02), "rough": 0.3, "glow": (22.0, 6.0, 0.4), "maps": {"glow": "destination"}},
    "bus_light": {"color": (0.7, 0.7, 0.7), "rough": 0.15},
    "canvas": {"color": (0.118, 0.0052, 0.0105), "rough": 0.9, "mirror": 0.012, "thin": 0.25, "maps": {"color": "canvas", "normal": "canvas_normal"}, "size": 0.8},
    "canvas_hem": {"color": (1.35, 0.095, 0.105), "rough": 0.9, "mirror": 0.012, "thin": 0.25, "maps": {"color": "canvas", "normal": "canvas_normal"}, "size": 0.8},
    "canvas_lining": {"color": (0.95, 0.03, 0.05), "rough": 0.9, "mirror": 0.012, "thin": 0.25, "maps": {"color": "canvas"}, "size": 0.8},
    "canvas_tube": {"color": (0.95, 0.024, 0.033), "rough": 0.9, "mirror": 0.012, "maps": {"color": "canvas", "normal": "canvas_normal"}, "size": 0.8},
    "canvas_flank": {"color": (0.48, 0.012, 0.036), "rough": 0.9, "mirror": 0.012, "thin": 0.25, "maps": {"color": "canvas", "normal": "canvas_normal"}, "size": 0.8},
    "seam": {"color": (0.050, 0.0040, 0.0080), "rough": 0.9, "thin": 0.25, "maps": {"color": "canvas"}, "size": 0.8},
    "hem_front": {"color": (1.35, 1.35, 1.35), "rough": 0.9, "mirror": 0.012, "thin": 0.25, "maps": {"color": "hem_front"}},
    "print_hem": {"color": (0.85, 0.85, 0.84), "rough": 0.7, "thin": 0.25, "cut": True, "maps": {"color": "print_hem"}},
    "print_flank": {"color": (0.85, 0.85, 0.84), "rough": 0.7, "thin": 0.25, "cut": True, "maps": {"color": "print_flank"}},
    "ceiling": {"color": (0.03, 0.004, 0.005), "rough": 0.9},
    "rib": {"color": (0.045, 0.012, 0.013), "rough": 0.5},
    "roller": {"color": (0.10, 0.015, 0.018), "rough": 0.6},
    "arm": {"color": (0.86, 0.82, 0.78), "rough": 0.5},
    "rod": {"color": (0.7, 0.7, 0.7), "rough": 0.4},
    "pipe": {"color": (0.02, 0.018, 0.018), "rough": 0.5},
    "cable": {"color": (0.6, 0.6, 0.58), "rough": 0.5},
    "plaster": {"color": (0.79, 0.89, 1.0), "rough": 0.95, "maps": {"color": "plaster", "normal": "plaster_normal"}, "project": standing(12.0, 5.0)},
    "render": {"color": (0.215, 0.205, 0.18), "rough": 0.9},
    "cladding": {"color": (0.200, 0.235, 0.235), "rough": 0.5},
    "boards": {"color": (0.78, 0.74, 0.62), "rough": 0.5},
    "poster_food": {"rough": 0.6, "coat": 0.03, "maps": {"color": "poster_food"}},
    "poster_care": {"rough": 0.6, "coat": 0.03, "maps": {"color": "poster_care"}},
    "shopglass": {"color": (0.03, 0.035, 0.035), "rough": 0.05},
    "shopfront": {"color": (0.018, 0.023, 0.022), "rough": 0.12},
    "sign": {"rough": 0.4, "maps": {"color": "sign"}},
    "meter": {"rough": 0.4, "maps": {"color": "meter"}},
    "zone": {"rough": 0.4, "maps": {"color": "zone"}},
    "poster_shop": {"rough": 0.12, "maps": {"color": "poster_shop"}},
    "led_green": {"color": (0.1, 0.3, 0.2), "rough": 0.6, "glow": (0.75, 2.3, 1.35)},
    "napkin": {"color": (0.80, 0.79, 0.77), "rough": 0.9},
    "pole": {"rough": 0.45, "maps": {"color": "pole"}, "size": 1.0},
    "signback": {"color": (0.17, 0.155, 0.145), "rough": 0.6},
    "noentry": {"color": (0.45, 0.01, 0.015), "rough": 0.4},
    "tabletop": {"color": (0.008, 0.008, 0.008), "rough": 0.06},
    "rim": {"rough": 1.0, "metal": 1.0, "color": (0.6, 0.6, 0.6), "maps": {"color": "brushed", "shine": "brushed_shine", "normal": "brushed_normal"}, "size": 0.25},
    "castiron": {"color": (0.03, 0.03, 0.03), "rough": 0.5},
    "crystal": {"color": glassware.TINT[0], "depth": glassware.TINT[1], "index": glassware.GLASS, "rough": 0.03, "glass": True},
    "foam": {"color": (0.85, 0.80, 0.68), "rough": 0.9},
    "papermat": {"rough": 0.1, "maps": {"color": "papermat"}},
    "china": {"color": (0.75, 0.74, 0.72), "rough": 0.6, "coat": 0.04},
}
# The same looks for what is something else: panes between a room and the street, and a door.
MATERIALS |= {"front_glass": MATERIALS["glass"], "delivery_door": MATERIALS["frame_side"]}
# A drink meets the air at its top and glass everywhere else.
for name, (_, tint, depth, index) in {"water": glassware.WATER, "redwine": glassware.RED_WINE, "beer": glassware.BEER}.items():
    MATERIALS[name] = {"color": tint, "depth": depth, "index": index, "rough": 0.03, "glass": True, "drink": True}
    MATERIALS[f"{name}_wet"] = MATERIALS[name] | {"around": glassware.GLASS}
# What runs out of the fountain.
MATERIALS["spout"] = MATERIALS["water"]


# --- Helpers


def scan(name, kind="diff"):
    """A scan as an array from 0 to 1: `diff` is its color as light, `nor_gl` its normals."""
    path = CACHE / name / f"{name}_{kind}_2k.jpg"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        q = urllib.request.Request(f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/{name}/{path.name}", headers={"User-Agent": "scene-builder"})
        with urllib.request.urlopen(q, timeout=120) as r:
            put(path, r.read())
    a = np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255.0
    return a ** 2.2 if kind == "diff" else a


def detail(name, size, blur=0.0):
    """How a scan's light differs from its own mean, over an area of `size` (height, width) pixels, repeated."""
    a = scan(name).mean(2)
    if blur:
        a = ndimage.gaussian_filter(a, blur, mode="wrap")
    a = a / a.mean()
    reps = [int(np.ceil(s / n)) for s, n in zip(size, a.shape)]
    return np.tile(a, reps)[:size[0], :size[1]]


def shrunk(a, size):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((size[1], size[0]), Image.LANCZOS))


def noise(rng, size, cell, octaves=4, fall=0.5):
    """Smooth noise around 0, whose largest spots are `cell` pixels wide."""
    out, much = np.zeros(size, np.float32), 1.0
    for _ in range(octaves):
        n = [max(int(np.ceil(s / cell)), 1) + 3 for s in size]
        z = ndimage.zoom(rng.standard_normal(n).astype(np.float32), [min(cell, 4096)] * 2, order=1) if cell < 3 else np.asarray(Image.fromarray(rng.standard_normal(n).astype(np.float32)).resize((int(n[1] * cell), int(n[0] * cell)), Image.BICUBIC))
        out += much * z[:size[0], :size[1]]
        much *= fall
        cell = max(cell / 2.1, 1.0)
    return out / 1.4


def picture(light):
    """An array of light as an image in the way of screens."""
    return Image.fromarray((np.clip(light, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))


def normals(height, per_meter):
    """The normals of a height in meters."""
    y, x = np.gradient(height * per_meter)
    n = np.dstack([-x, y, np.ones_like(x)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8))


def shine(rough, metal=None):
    metal = np.ones_like(rough) if metal is None else metal
    return Image.fromarray((np.dstack([np.ones_like(rough), np.clip(rough, 0, 1), metal]) * 255 + 0.5).astype(np.uint8))


def courses(rng, size, per_meter, height, lengths, joint=0.008):
    """Blocks of stone in rows: a number for each pixel that is the same in a block, how near a joint is from 0 to 1, and how
    far down in its block a pixel is."""
    rows, cols = size
    y = np.arange(rows) / per_meter
    x = np.arange(cols) / per_meter
    ident, seam = np.zeros(size, np.float32), np.zeros(size, np.float32)
    row = np.floor(y / height).astype(int)
    soft = max(joint, 0.7 / per_meter)
    for r in range(row[-1] + 1):
        at = [-rng.uniform(*lengths)]
        while at[-1] < x[-1] + lengths[1]:
            at.append(at[-1] + rng.uniform(*lengths))
        at = np.array(at)
        k = np.searchsorted(at, x) - 1
        near = np.minimum(x - at[k], at[np.minimum(k + 1, len(at) - 1)] - x)
        own = rng.random(len(at)).astype(np.float32)
        ident[row == r] = own[k]
        seam[row == r] = np.clip(1.5 - near / soft, 0, 1)
    down = np.abs(((y / height) + 0.5) % 1.0 - 0.5) * height
    return ident, np.maximum(seam, np.clip(1.5 - down / soft, 0, 1)[:, None])


# The letters on signs, from Google Fonts: the file, its checksum, and the values of its axes in the order that it has them.
LETTERS = {
    "gelasio": ("gelasio/Gelasio%5Bwght%5D.ttf", "4daecea457258c9ebeb8bc99ed3fd24353618bfad3ea4b93fa0b5d0468fc04e4", (700,)),
    "arimo_bold": ("arimo/Arimo%5Bwght%5D.ttf", "e43898b143ec826ac8cb4034816458a7047fbe0836558de2a1f8c6223ae3e0ca", (700,)),
    "arimo": ("arimo/Arimo%5Bwght%5D.ttf", "e43898b143ec826ac8cb4034816458a7047fbe0836558de2a1f8c6223ae3e0ca", (400,)),
    "archivo_black": ("archivoblack/ArchivoBlack-Regular.ttf", "dd9a89a019b4849f66ab75455fe7bdf931311042cbb0f0f97acc061539703180", ()),
    "pinyon_script": ("pinyonscript/PinyonScript-Regular.ttf", "4aab130a6ed27f8b8117738c84a5602edf9300cdcc0651a9a65bf96f451ac29a", ()),
    "kaushan_script": ("kaushanscript/KaushanScript-Regular.ttf", "6d8d379d9bba98178bee476d68114c8f83812c18005ecccf679e70f60e03d8f6", ()),
    "tinos_bold": ("tinos/Tinos-Bold.ttf", "393269dbab8899f938db19783eca5eac92eb431f7ae0ab45b8349ca895f1a06b", ()),
    "bodoni_moda": ("bodonimoda/BodoniModa%5Bopsz,wght%5D.ttf", "550f5e34ee0a828d7941b1fe9bc58b34e5260d3f33a61532e6d0a0114e79a5cf", (400, 11)),
    "libre_baskerville": ("librebaskerville/LibreBaskerville%5Bwght%5D.ttf", "05a95421961341c5b2556285e8415df9db27dab4f4abe22b446b3c6a8b916c5d", (400,)),
    "cabin": ("cabin/Cabin%5Bwdth,wght%5D.ttf", "a16576e6cec01cf994c46838ed1c17ffdb62cf6da8430edfbcb011f57dd62457", (400, 100)),
    "rokkitt": ("rokkitt/Rokkitt%5Bwght%5D.ttf", "737b2881d2e98f85424b473ab049da3216289a1f84266becb972c87664de2b40", (500,)),
    "caveat_brush": ("caveatbrush/CaveatBrush-Regular.ttf", "e565bd7bffd895ca64f8d1cb77c816b9b38d9c010246386a07c9648592f6f282", ()),
}


@functools.cache
def font(size, name):
    if name not in LETTERS:
        raise SystemExit(f"there are no letters {name!r}, only {', '.join(LETTERS)}")
    path, sha, axes = LETTERS[name]
    out = ImageFont.truetype(fetch(sha[:12], [(FONTS + path, "font.ttf")], sha)[0], size)
    if axes:
        out.set_variation_by_axes(list(axes))
    return out


# --- The pictures


def wall(save):
    house_wall(save, "wall", 5, "stone")
    house_wall(save, "wall_near", 15, "stone_near")
    house_wall(save, "wall_corner", 25, "stone_corner")


def house_wall(save, name, seed, material):
    """Limestone of the long house: blocks that differ little, dirt that rain left below ledges and in patches, and the piers
    of the ground floor with their grooves."""
    _, _, (a0, a1), per, openings = HOUSE[material]
    rng = np.random.default_rng(seed)
    size = h, w = int((WALL_UP[1] - WALL_UP[0]) * per) // 4 * 4, int((a1 - a0) * per) // 4 * 4
    x, y = a0 + (np.arange(w) + 0.5) / per, WALL_UP[1] - (np.arange(h) + 0.5) / per
    ident, seam = courses(rng, size, per, 0.36, (0.7, 1.4), 0.006)
    big = noise(rng, size, 4.5 * per, 5)
    # Tools and rain leave marks that are longer than high.
    long = shrunk(noise(rng, (h, w // 4 + 1), 0.10 * per, 4), size)
    patches = np.clip(shrunk(noise(rng, (h, w // 3 + 1), 0.7 * per, 5, 0.65), size) - 0.25, 0, 1.2)
    fine = noise(rng, size, max(0.025 * per, 1.5), 2)
    scanned = detail("plastered_wall_03", size, 1.0)
    base = np.array([0.378, 0.341, 0.298])
    warm = (ident * 7.13 % 1.0)[..., None]
    color = base * (1 + np.array([0.04, 0.0, -0.06]) * (2 * warm - 1))
    light = 1 + 0.24 * (ident - 0.5) + 0.08 * big + 0.012 * long + 0.06 * fine + 0.4 * (scanned - 1)
    light = np.where(ident > 0.93, light * 1.10, light)
    light *= 1 + 0.10 * np.clip(noise(rng, size, 1.3 * per, 4), -1, 1)
    # Rust and old paint make some parts warmer.
    color = color * (1 + np.array([0.03, 0.0, -0.08]) * np.clip(noise(rng, size, 1.6 * per, 4) + 0.4, -0.3, 1)[..., None] * (0.3 + 0.7 * (y > 6.0))[:, None, None])
    # Dirt hangs below what sticks out, and gathers on what faces up.
    streak = noise(rng, (1, w), 0.16 * per, 3)[0] * 0.5 + noise(rng, (1, w), 1.0 * per, 3)[0] * 0.5
    dirt = np.zeros(size, np.float32)
    for ledge, far, much in ((17.05, 0.35, 0.5), (14.1, 0.35, 0.6), (11.1, 0.3, 0.5), (6.0, 0.9, 0.4), (9.97, 0.25, 0.35)):
        d = ledge - y
        length = far * np.clip(0.7 + 0.5 * streak, 0.15, 2.0)
        dirt += much * np.where(d[:, None] > 0, np.exp(-d[:, None] / length[None]), 0)
    for ledge in (6.7, 11.37, 14.9):
        dirt += 0.25 * np.exp(-(((y - ledge) / 0.12) ** 2))[:, None]
    dirt = dirt * (0.75 + 0.25 * big) + 0.10 * patches * (y > 6.0)[:, None]
    groove = 0.45 * seam * (0.7 + 0.5 * np.clip(big, -1, 1))
    # The piers: pale blocks up to a wide groove, and above them a browner stone with a panel in it.
    line = lambda v, at, half: np.clip(1.5 - np.abs(v - at) / max(half, 0.6 / per), 0, 1)
    low, mid = y < 4.0, (y >= 4.0) & (y < 6.0)
    light[low] = 1 + (light[low] - 1) * 0.6
    color[mid] *= np.array([0.60, 0.565, 0.53])
    color[low] *= np.array([0.92, 0.89, 0.885])
    groove[y < 6.0] = 0
    rows = np.zeros(h)
    for at, half in ((3.49, 0.014), *((3.49 - 0.47 * k, 0.004) for k in range(1, 7)), *((4.42 + 0.42 * k, 0.004) for k in range(4))):
        rows = np.maximum(rows, line(y, at, half))
    ends = np.array([a0, *(q for o in openings for q in o), a1])
    piers = [(p, q) for p, q in zip(ends[::2], ends[1::2]) if q > p]
    for p, q in piers:
        inside = (x > p - 0.8) & (x < q + 0.8)
        groove[np.ix_(y < 6.0, inside)] = np.maximum(groove[np.ix_(y < 6.0, inside)], rows[y < 6.0][:, None])
        left, right = p + 0.14, q - 0.14
        up = (y > 4.2) & (y < 5.58)
        frame = np.maximum(line(x, left, 0.007), line(x, right, 0.007)) * up[:, None]
        frame = np.maximum(frame, np.maximum(line(y, 4.2, 0.007), line(y, 5.58, 0.007))[:, None] * ((x > left) & (x < right)))
        groove = np.maximum(groove, frame)
        # Each stone of a pier has its own shade.
        for k in range(8):
            row = (y > 0.67 + 0.47 * (k - 1)) & (y < 0.67 + 0.47 * k)
            light[np.ix_(row, inside)] *= 1 + 0.05 * rng.uniform(-1, 1)
    light *= 1 - np.clip(dirt, 0, 0.62)
    light *= 1 - 0.55 * groove
    light *= (1 - 0.35 * np.clip(1 - y / 0.7, 0, 1) ** 1.5)[:, None]
    save(name, picture(color * light[..., None]), "bc7", True)
    save(f"{name}_normal", normals(-0.007 * groove + 0.0010 * fine + 0.0012 * long + 0.002 * (scanned - 1), per), "bc5", False)


def blocks(save):
    rng = np.random.default_rng(6)
    n, per = 1024, 128
    ident, seam = courses(rng, (n, n), per, 0.4, (0.7, 1.3))
    color = np.array([0.40, 0.37, 0.34]) * (1 + 0.14 * (ident - 0.5) + 0.05 * noise(rng, (n, n), 200, 5) - 0.2 * seam)[..., None]
    save("blocks", picture(color), "bc7", True)
    save("blocks_normal", normals(-0.004 * seam, per), "bc5", False)


def slate(save):
    rng = np.random.default_rng(7)
    n, per = 1024, 1024 / 3.0
    ident, seam = courses(rng, (n, n), per, 0.13, (0.16, 0.24), 0.004)
    color = np.array([0.075, 0.095, 0.135]) * (1 + 0.7 * (ident - 0.5) + 0.12 * noise(rng, (n, n), 120, 4) - 0.6 * seam)[..., None]
    save("slate", picture(color), "bc7", True)


def shutter(save):
    """Thin slats of a blind, paler where they catch the sky, and wooden ones at its end."""
    rng = np.random.default_rng(9)
    n = 1024
    rows = np.arange(n) / n * 26
    y = rows % 1.0
    line = np.interp(y, [0, 0.12, 0.6, 0.8, 1.0], [0.62, 0.84, 0.79, 0.60, 0.59])[:, None]
    tint = np.where((rows > 23.2)[:, None, None], np.array([0.40, 0.26, 0.15]), np.array([0.25, 0.25, 0.235]))
    color = tint * line[..., None] * (1 + 0.12 * noise(rng, (n, n), 300, 4))[..., None]
    # Scratches and folds of the glass in front.
    marks = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(marks)
    for _ in range(16):
        x, y, a, long = rng.uniform(0, n), rng.uniform(0, 0.8 * n), rng.normal(-0.9, 0.3), rng.uniform(80, 420)
        d.line([(x + s * long * np.cos(a), y + s * long * np.sin(a) + 10 * np.sin(3 * s + x)) for s in np.linspace(0, 1, 12)], fill=int(rng.uniform(40, 150)), width=int(rng.integers(1, 6)))
    color = color + 0.12 * (np.asarray(marks.filter(ImageFilter.GaussianBlur(2))).astype(np.float32) / 255)[..., None]
    save("shutter", picture(color), "bc7", True)


def film(save):
    """Paper or film on the inside of a shop window, with folds and scratches."""
    rng = np.random.default_rng(12)
    n = 1024
    marks = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(marks)
    for _ in range(26):
        x, y, a, long = rng.uniform(0, n), rng.uniform(0, n) ** 1.3 / n ** 0.3, rng.normal(0.35, 0.35), rng.uniform(80, 480)
        points = [(x + s * long * np.cos(a), y + s * long * np.sin(a) + 14 * np.sin(3 * s + x)) for s in np.linspace(0, 1, 12)]
        d.line(points, fill=int(rng.uniform(60, 220)), width=int(rng.integers(1, 5)))
    marks = np.asarray(marks.filter(ImageFilter.GaussianBlur(1.6))).astype(np.float32) / 255
    cloudy = noise(rng, (n, n), 420, 5)
    light = 0.24 * (1 + 0.16 * cloudy + 0.03 * noise(rng, (n, n), 5, 2)) + 0.25 * marks
    save("film", picture(np.dstack([light] * 3)), "bc7", True)


def plate(save):
    """The name of the street, white on blue in a green rim."""
    w, h = 384, 512
    im = Image.new("RGB", (w, h), (28, 74, 52))
    d = ImageDraw.Draw(im)
    d.rectangle([14, 150, w - 14, h - 14], fill=(24, 44, 98), outline=(225, 228, 230), width=5)
    d.pieslice([70, 14, w - 70, 270], 180, 360, fill=(24, 44, 98), outline=(225, 228, 230), width=5)
    d.text((w / 2, 100), "1er Arrt", font=font(40, "arimo_bold"), fill=(235, 238, 240), anchor="mm")
    for y, word in ((225, "RUE"), (310, "DES"), (400, "MERLES")):
        d.text((w / 2, y), word, font=font(78, "arimo_bold"), fill=(235, 238, 240), anchor="mm")
    save("plate", im, "bc7", True)


def road(save):
    a = scan("asphalt_04")
    gray = a.mean(2, keepdims=True)
    save("road", picture((a * 0.4 + gray * 0.6) / gray.mean() * np.array([0.075, 0.074, 0.076])), "bc7", True)
    save("road_normal", Image.fromarray((scan("asphalt_04", "nor_gl") * 255).astype(np.uint8)), "bc5", False)


def granite(save):
    rng = np.random.default_rng(11)
    n = 512
    color = np.array([0.20, 0.20, 0.205]) * (1 + 0.22 * noise(rng, (n, n), 3, 2) + 0.12 * noise(rng, (n, n), 120, 4))[..., None]
    save("granite", picture(color), "bc7", True)


def walk(save):
    """Slabs of the sidewalk in rows across it, each with its own shade, with worn joints, spots and stains."""
    rng = np.random.default_rng(12)
    per = 384
    h, w = 8 * per, 16 * per
    v, u = np.mgrid[0:h, 0:w].astype(np.float32) / per
    # Rows run across the sidewalk, almost at a right angle to the front of the café.
    turn = np.radians(-2.66)
    a = u * np.cos(turn) + v * np.sin(turn) + 0.6 + 0.035 * v
    x = -u * np.sin(turn) + v * np.cos(turn)
    size, long_ = 0.49, 0.92
    row = np.floor(a / size).astype(int)
    shift = rng.uniform(0, long_, row.max() + 2)[row]
    stretch = rng.uniform(0.85, 1.2, row.max() + 2)[row]
    q = (x + shift) / (long_ * stretch)
    col = np.floor(q).astype(int)
    ident = (np.sin(row * 127.1 + col * 311.7) * 43758.5453) % 1.0
    wobble = 0.0034 * noise(rng, (h, w), 40, 3)
    da = np.abs((a / size + 0.5) % 1.0 - 0.5) * size + wobble
    dx = np.abs((q + 0.5) % 1.0 - 0.5) * long_ * stretch + wobble
    near = np.minimum(da, dx)
    # The stones of the curb are longer and lie in one row.
    curb = v < 0.34
    along = np.abs((u / 1.13 + 0.3) % 1.0 - 0.5) * 1.13 + wobble
    near = np.minimum(np.where(curb, along, near), np.abs(v - 0.34 + wobble) * 0.7)
    ident = np.where(curb, (np.sin(np.floor(u / 1.13 + 0.8) * 91.7) * 43758.5453) % 1.0, ident)
    # Sandy mortar fills joints of changing width. In places it is gone, and there they are dark.
    seam = np.clip((0.0046 * np.clip(1 + 0.6 * noise(rng, (h, w), 160, 4), 0.35, 2.0) - near) / 0.0016 + 0.5, 0, 1)
    gone = np.clip(1.6 * noise(rng, (h, w), 420, 5) + 0.6, 0, 1)
    edge = np.exp(-near / 0.02)
    big, mid = noise(rng, (h, w), 900, 5), noise(rng, (h, w), 70, 4)
    worn = detail("concrete_floor_worn_001", (h, w))
    grit = noise(rng, (h, w), 2.2, 2)
    light = 1 + 0.22 * (ident - 0.5) + 0.10 * big + 0.03 * mid + 0.30 * (worn - 1) + 0.16 * grit + 0.06 * noise(rng, (h, w), 4.5, 2)
    # Grains of quartz and mica, light and dark.
    grain = noise(rng, (h, w), 3.4, 1)
    light += 0.35 * np.clip(grain - 0.75, 0, 1.2) - 0.20 * np.clip(-grain - 0.6, 0, 1.2) + 0.06 * noise(rng, (h, w), 7, 2) + 0.03 * noise(rng, (h, w), 16, 2)
    tone = np.array([0.096, 0.081, 0.063])
    cool, warm = np.array([0.93, 0.99, 1.10]), np.array([1.08, 1.0, 0.90])
    t = ((ident * 5.7) % 1.0)[..., None]
    color = tone * (cool * t + warm * (1 - t)) * light[..., None]
    color *= np.where(curb[..., None], np.array([1.02, 0.98, 0.93]), 1.0)
    mortar = np.array([0.112, 0.095, 0.072]) * (1 + 0.15 * grit)[..., None] * (1 - 0.62 * gone)[..., None]
    color = color * (1 - 0.14 * edge)[..., None] * (1 - seam)[..., None] + mortar * seam[..., None]
    # Old chewing gum and spilled drinks.
    marks = np.zeros((h, w), np.float32)
    for _ in range(420):
        cy, cx, r = rng.uniform(0, h), rng.uniform(0, w), rng.uniform(0.006, 0.017) * per
        y0, y1, x0, x1 = int(max(cy - r * 2, 0)), int(min(cy + r * 2, h)), int(max(cx - r * 2, 0)), int(min(cx + r * 2, w))
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d = np.hypot((yy - cy) * rng.uniform(0.8, 1.2), xx - cx)
        marks[y0:y1, x0:x1] = np.maximum(marks[y0:y1, x0:x1], np.clip((r - d) / 2.0, 0, 1) * rng.uniform(0.25, 0.6))
    color *= (1 - marks * 0.6)[..., None]
    # Drops that fell from glasses and are not dry yet, in groups.
    drops = np.zeros((h, w), np.float32)
    for _ in range(70):
        gy, gx = rng.uniform(0.5, 8.0) * per, rng.uniform(0, w)
        for _ in range(rng.integers(3, 16)):
            cy, cx, r = gy + rng.normal() * 0.09 * per, gx + rng.normal() * 0.09 * per, rng.uniform(0.002, 0.008) * per
            y0, y1, x0, x1 = int(max(cy - r * 2, 0)), int(min(cy + r * 2 + 1, h)), int(max(cx - r * 2, 0)), int(min(cx + r * 2 + 1, w))
            if y1 > y0 and x1 > x0:
                yy, xx = np.mgrid[y0:y1, x0:x1]
                drops[y0:y1, x0:x1] = np.maximum(drops[y0:y1, x0:x1], np.clip((r - np.hypot(yy - cy, xx - cx)) / 1.5 + 0.5, 0, 1))
    color *= (1 - 0.5 * drops)[..., None]
    spill = np.clip(noise(rng, (h, w), 330, 5) - 0.9, 0, 0.6)
    color *= (1 - 0.4 * spill)[..., None]
    height = -(0.0010 + 0.0030 * gone) * seam - 0.0012 * edge + 0.0009 * (worn - 1) + 0.0003 * grit + 0.0008 * (ident - 0.5)
    # The whole, and what is near the camera, which gets more pixels. No side is longer than 2048.
    for name, start, long, wide, less in (("walk", -6.0, 16.0, 8.0, 3), ("walk_mid", 1.0 + 16 / 3, 32 / 3, 8.0, 2), ("walk_near", 1.0, 16 / 3, 16 / 3, 1)):
        x0 = round((start + 6.0) * per)
        part = lambda a: ndimage.uniform_filter(a, (less, less))[: round(wide * per), x0 : x0 + round(long * per)][less // 2 :: less, less // 2 :: less]
        save(name, picture(np.dstack([part(color[..., k]) for k in range(3)])), "bc7", True)
        save(f"{name}_normal", normals(part(height), per / less), "bc5", False)


def anodized(save):
    """Dark profiles of aluminum that many hands have touched."""
    rng = np.random.default_rng(13)
    n = 1024
    cloud, scuff = noise(rng, (n, n), 200, 5), detail("scuffed_cement", (n, n))
    color = np.array([0.052, 0.053, 0.053]) * (1 + 0.10 * cloud + 0.35 * (scuff - 1))[..., None]
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    for _ in range(90):
        x, y, a, r = rng.uniform(0, n), rng.uniform(0, n), rng.uniform(-0.4, 0.4) + (np.pi / 2 if rng.random() < 0.7 else 0), rng.uniform(5, 60)
        d.line([(x, y), (x + r * np.cos(a), y + r * np.sin(a))], fill=int(rng.uniform(40, 160)), width=1)
    scratch = np.asarray(im).astype(np.float32) / 255
    save("anodized", picture(color + 0.04 * scratch[..., None]), "bc7", True)
    save("anodized_shine", shine(np.clip(0.40 + 0.07 * cloud + 0.25 * (scuff - 1) + 0.1 * scratch, 0.2, 0.8), np.zeros((n, n))), "bc7", False)


def brushed(save):
    """Steel with fine lines along the first axis, scratches and old fingerprints."""
    rng = np.random.default_rng(23)
    n = 1024
    lines = np.asarray(Image.fromarray(noise(rng, (n, 24), 1.6, 2)).resize((n, n), Image.BICUBIC))
    cloud = noise(rng, (n, n), 160, 5)
    save("brushed", picture(np.array([0.62, 0.60, 0.565]) * (1 + 0.10 * lines + 0.03 * cloud)[..., None]), "bc7", True)
    save("brushed_shine", shine(np.clip(0.30 + 0.05 * lines + 0.03 * cloud, 0.2, 0.6)), "bc7", False)
    save("brushed_normal", normals(0.000006 * lines, n / 0.25), "bc5", False)


def canvas(save):
    """Woven red cloth that the sun has faded a little."""
    rng = np.random.default_rng(14)
    n = 1024
    y, x = np.mgrid[0:n, 0:n] / n
    threads = 0.5 + 0.25 * np.sin(x * 2 * np.pi * 256) + 0.25 * np.sin(y * 2 * np.pi * 256)
    fade = noise(rng, (n, n), 300, 5)
    fade = (fade + fade[::-1] + fade[:, ::-1] + fade[::-1, ::-1]) / 4
    # Green and blue are stored ten times lighter than the cloth is, since dark channels lose most when they are packed.
    color = np.array([0.44, 0.13, 0.20]) * (0.94 + 0.12 * threads + 0.12 * fade)[..., None]
    save("canvas", picture(color), "bc7", True)
    save("canvas_normal", normals(0.00012 * threads, n / 0.8), "bc5", False)


def printed(save):
    """White letters on the outside of the awning. From below they show dark, since less light gets through them."""

    def text(size, lines, name, mirrored=False):
        im = Image.new("L", size, 0)
        d = ImageDraw.Draw(im)
        for at, words, f in lines:
            d.text(at, words, fill=255, font=f, anchor="mm")
        if mirrored:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        white = Image.new("RGB", size, (232, 230, 224))
        save(name, Image.merge("RGBA", (*white.split(), im)), "bc3", True)

    text((2048, 256), [((1024, 122), "Le Merle Bavard", font(208, "archivo_black"))], "print_hem")
    # The hem that hangs in the sun, bleached, with letters that wear off at their edges.
    im = Image.new("L", (2048, 416), 0)
    ImageDraw.Draw(im).text((1024, 206), "Le Merle Bavard", fill=255, font=font(222, "archivo_black"), anchor="mm")
    letters = np.asarray(im.filter(ImageFilter.GaussianBlur(5))).astype(np.float32)[..., None] / 255
    worn = 0.85 + 0.15 * noise(np.random.default_rng(18), (416, 2048), 90, 5)[..., None]
    save("hem_front", picture(np.array([0.58, 0.014, 0.014]) * (1 - 0.8 * letters * worn) + np.array([0.66, 0.62, 0.60]) * 0.8 * letters * worn), "bc7", True)
    f = font(140, "arimo")
    text((2048, 1408), [((1150, 896), "Salle au 1er Etage", f), ((1024, 1084), "Réception Privatisation", f), ((1100, 1272), "01 99 00 27 66", f)], "print_flank")
    text((1024, 320), [((512, 160), "Cocktails", font(270, "pinyon_script"))], "word_white")
    text((1024, 160), [((512, 78), "Vins & Liqueurs", font(148, "kaushan_script"))], "word_gold")
    text((512, 128), [((256, 64), "BIÈRES", font(112, "tinos_bold"))], "word_beer")
    im = Image.new("L", (256, 48), 0)
    ImageDraw.Draw(im).text((128, 24), "72 PLACE BAVARDE", fill=255, font=font(24, "arimo_bold"), anchor="mm")
    save("destination", im.convert("RGB"), "bc7", True)


def plaster(save):
    """Old plaster on the side of a house, darker where water runs down."""
    rng = np.random.default_rng(15)
    n = 2048
    a = shrunk(detail("plastered_wall_03", (2048, 2048)), (n // 2, n // 2))
    a = np.tile(a, (2, 2))
    b = noise(rng, (n, n), 700, 6)
    run = noise(rng, (1, n), 40, 4)[0]
    color = np.array([0.95, 0.65, 0.385]) * (1 + 0.4 * (a - 1) + 0.06 * b + 0.04 * run[None])[..., None]
    # Ochre from an old coat of paint, and gray where the rain washes it.
    old, wash = noise(rng, (n, n), 520, 6, 0.6), np.clip(noise(rng, (n, n // 6 + 1), 160, 5), -1, 1.5)
    color *= 1 + np.array([0.03, -0.02, -0.09]) * np.clip(old, -0.8, 1.4)[..., None]
    color *= 1 - 0.08 * np.clip(shrunk(wash, (n, n)), 0, 1.2)[..., None]
    crack = np.abs(noise(rng, (n, n), 500, 6))
    color *= (1 - 0.25 * np.clip(1 - crack / 0.012, 0, 1))[..., None]
    save("plaster", picture(color), "bc7", True)
    save("plaster_normal", normals(0.004 * a + 0.003 * noise(rng, (n, n), 60, 4), n / 12.0), "bc5", False)


def posters(save):
    # Bowls with cream, herbs and slices, out of focus.
    rng = np.random.default_rng(21)
    w, h = 768, 880
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x + 60 * noise(rng, (h, w), 300, 3), y + 60 * noise(rng, (h, w), 300, 3)
    color = np.array([0.42, 0.45, 0.42]) * (1 + 0.25 * noise(rng, (h, w), 260, 4))[..., None]
    for cx, cy, r, rim, inside in ((250, 330, 205, (0.30, 0.44, 0.22), (0.66, 0.68, 0.66)), (600, 210, 160, (0.55, 0.50, 0.42), (0.70, 0.66, 0.58)), (545, 620, 190, (0.40, 0.42, 0.36), (0.72, 0.70, 0.64)), (150, 720, 120, (0.20, 0.30, 0.12), (0.52, 0.58, 0.46))):
        d, a = np.hypot(x - cx, y - cy) / r, np.arctan2(y - cy, x - cx)
        swirl = 0.5 + 0.5 * np.sin(9 * d + 2 * a + 1.2 * noise(rng, (h, w), 120, 3))
        bowl = np.array(inside) * (0.62 + 0.45 * swirl)[..., None]
        m = np.clip((1.0 - d) * r / 14, 0, 1)[..., None]
        edge = np.exp(-(((d - 0.95) / 0.07) ** 2))[..., None]
        color = color * (1 - m) + bowl * m
        color = color * (1 - 0.75 * edge) + np.array(rim) * 0.75 * edge
        color *= (1 - 0.35 * np.exp(-(((d - 1.12) / 0.12) ** 2)) * (d > 1))[..., None]
    for _ in range(26):
        cx, cy, s, a = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(16, 46), rng.uniform(0, 3.2)
        u, v = (x - cx) * np.cos(a) + (y - cy) * np.sin(a), -(x - cx) * np.sin(a) + (y - cy) * np.cos(a)
        m = np.clip((1 - np.hypot(u / s, v / (0.38 * s))) * 6, 0, 1)[..., None]
        color = color * (1 - m) + np.array(((0.08, 0.13, 0.05), (0.30, 0.05, 0.06), (0.75, 0.74, 0.70))[rng.integers(3)]) * m
    save("poster_food", picture(ndimage.gaussian_filter(color, (3, 3, 0))), "bc7", True)
    w, h = 512, 1012
    y = np.linspace(0, 1, h)[:, None, None]
    sky = np.array([14, 120, 200]) * (1 - y) + np.array([90, 190, 235]) * y
    im = Image.fromarray(np.broadcast_to(sky, (h, w, 3)).astype(np.uint8).copy())
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 210], fill=(238, 244, 248))
    d.rectangle([24, 40, 60, 110], fill=(30, 130, 205))
    d.text((80, 60), "LUNARIA", font=font(44, "arimo_bold"), fill=(30, 60, 110))
    d.text((22, 260), "VELOUR", font=font(96, "arimo_bold"), fill=(14, 30, 70))
    for k, words in enumerate(("Une crème légère", "pour les jours froids", "et les peaux claires")):
        d.text((60, 390 + 46 * k), words, font=font(36, "arimo"), fill=(225, 240, 250))
    d.ellipse([120, 640, 420, 940], fill=(236, 240, 244))
    d.ellipse([160, 600, 380, 700], fill=(250, 250, 250))
    save("poster_care", im.filter(ImageFilter.GaussianBlur(1)), "bc7", True)


def signs(save):
    w, h = 512, 430
    im = Image.new("RGB", (w, h), (58, 18, 62))
    d = ImageDraw.Draw(im)
    d.text((w / 2, 150), "Chez Odile", font=font(106, "kaushan_script"), fill=(214, 206, 214), anchor="mm")
    d.text((w / 2, 260), "Restaurant", font=font(70, "arimo"), fill=(196, 184, 200), anchor="mm")
    d.text((w / 2, 350), "Bar à Tisanes", font=font(66, "arimo"), fill=(196, 184, 200), anchor="mm")
    save("sign", im, "bc7", True)
    w, h = 256, 1408
    im = Image.new("RGB", (w, h), (206, 208, 212))
    d = ImageDraw.Draw(im)
    d.rectangle([26, 18, 200, 88], fill=(40, 44, 50))
    d.rectangle([26, 18, 104, 60], fill=(214, 216, 220))
    d.line([(32, 30), (98, 30)], fill=(40, 42, 48), width=8)
    d.line([(32, 46), (84, 46)], fill=(40, 42, 48), width=8)
    d.rectangle([108, 22, 196, 82], fill=(52, 104, 150))
    d.ellipse([116, 28, 160, 76], fill=(70, 150, 80))
    d.rectangle([190, 106, 224, 185], fill=(44, 58, 104))
    d.line([(62, 146), (134, 146)], fill=(150, 152, 158), width=5)
    for k in range(5):
        c = ((214, 96, 60), (168, 56, 96), (216, 118, 56), (72, 132, 184), (62, 118, 176))[k]
        y = 177 + k * 55
        d.rectangle([62, y, 129, y + 42], fill=c)
        d.line([(68, y + 14), (110, y + 14)], fill=(240, 240, 240), width=6)
        d.line([(68, y + 28), (122, y + 28)], fill=(226, 226, 230), width=4)
        d.ellipse([202, y + 12, 222, y + 32], outline=(76, 80, 96), width=5)
    d.rectangle([22, 470, 88, 506], fill=(60, 62, 68))
    d.rectangle([100, 470, 164, 506], fill=(168, 172, 178))
    d.rectangle([178, 456, 238, 518], fill=(92, 70, 56))
    d.rectangle([60, 700, 196, 770], fill=(28, 30, 34))
    d.line([(14, 1180), (242, 1180)], fill=(120, 122, 128), width=5)
    save("meter", im.filter(ImageFilter.GaussianBlur(1.0)), "bc7", True)
    w, h = 512, 640
    im = Image.new("RGB", (w, h), (222, 222, 218))
    d = ImageDraw.Draw(im)
    d.rectangle([12, 12, w - 12, h - 12], outline=(40, 40, 44), width=14)
    d.text((w / 2, 74), "FIN DE ZONE", font=font(62, "arimo_bold"), fill=(36, 36, 40), anchor="mm")
    d.line([(60, 585), (452, 150)], fill=(30, 30, 34), width=70)
    d.ellipse([106, 210, 406, 510], fill=(206, 206, 204), outline=(84, 84, 90), width=46)
    d.text((w / 2, 360), "30", font=font(170, "arimo_bold"), fill=(34, 34, 38), anchor="mm")
    save("zone", im, "bc7", True)
    w, h = 512, 288
    im = Image.new("RGB", (w, h), (17, 20, 24))
    d = ImageDraw.Draw(im)
    d.text((w / 2, 110), "SORBIER", font=font(92, "arimo_bold"), fill=(222, 224, 226), anchor="mm")
    d.text((w / 2, 210), "soins & parfums", font=font(44, "arimo"), fill=(170, 176, 180), anchor="mm")
    save("poster_shop", im, "bc7", True)
    rng = np.random.default_rng(19)
    w, h = 256, 2048
    im = Image.new("RGB", (w, h), (38, 25, 24))
    d = ImageDraw.Draw(im)
    for _ in range(60):
        x, y, a, b = rng.uniform(-20, w), rng.uniform(0, h * 0.98), rng.uniform(30, 110), rng.uniform(25, 90)
        c = [(208, 204, 196), (190, 188, 184), (170, 120, 40), (150, 40, 36), (60, 90, 120), (28, 26, 26)][rng.integers(6)]
        d.rectangle([x, y, x + a, y + b], fill=c)
        d.line([(x + 6, y + b / 2), (x + a - 8, y + b / 2 + rng.uniform(-8, 8))], fill=(40, 38, 36), width=int(rng.uniform(3, 14)))
    save("pole", im.filter(ImageFilter.GaussianBlur(1.2)), "bc7", True)


def papermat(save):
    w, h = 1024, 704
    im = Image.new("RGB", (w, h), (18, 11, 11))
    d = ImageDraw.Draw(im)
    for k, words in enumerate(("Le Merle", "Bavard")):
        d.text((w / 2, 200 + k * 300), words, font=font(200 + 25 * k, "archivo_black"), fill=(214, 22, 40), anchor="mm")
    save("papermat", im, "bc7", True)


ALL = (wall, blocks, slate, shutter, film, plate, road, granite, walk, anodized, brushed, canvas, printed, plaster, posters, signs, papermat)


def make(folder, all_=ALL, only=()):
    folder.mkdir(parents=True, exist_ok=True)

    def save(name, image, kind, srgb):
        to_dds(image, folder / f"{name}.dds", kind, srgb)
        image.convert("RGB").resize((max(image.width // 4, 1), max(image.height // 4, 1))).save(folder / f"{name}.jpg")

    for f in all_:
        if not only or f.__name__ in only:
            f(save)
            print(f"picture {f.__name__}", flush=True)
