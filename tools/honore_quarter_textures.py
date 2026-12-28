"""The materials of the streets and the square around the café of tools/honore.py, and the pictures that they need: walls,
signs and windows of shops, posters, stones on the ground."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

from honore_night import glow
from honore_rooms import Room, doll, finish, heat
from honore_textures import detail, flat_on_ground, font, normals, picture, scan, standing

# --- The shops: what their sign says, the colors of the wood and of the letters, the letters, and what is in the window.
SHOPS = {
    "bread": ("Boulangerie Tilleul", (36, 52, 44), (222, 184, 104), "Didot.ttc", "bakery"),
    "books": ("Librairie de la Pie", (30, 38, 56), (232, 224, 204), "Georgia Bold.ttf", "library"),
    "wine": ("Cave Bourdon", (78, 18, 26), (222, 186, 112), "Baskerville.ttc", "cellar"),
    "flowers": ("Fleurs Capucine", (104, 124, 100), (244, 242, 232), "Brush Script.ttf", "florist"),
    "fashion": ("MAISON VAUCLAIR", (20, 20, 22), (236, 234, 228), "Didot.ttc", "tailor"),
    "antiques": ("Antiquités Loriot", (98, 42, 28), (226, 192, 120), "Baskerville.ttc", "attic"),
    "grocer": ("Épicerie Roitelet", (172, 122, 40), (44, 26, 16), "Georgia Bold.ttf", "larder"),
    "dinner": ("Chez Odile", (56, 28, 58), (226, 214, 226), "Brush Script.ttf", "tables"),
    "glasses": ("OPTIQUE LUCARNE", (206, 206, 200), (40, 44, 52), "GillSans.ttc", "cases"),
    "gallery": ("Galerie Séraphin", (74, 76, 78), (240, 240, 236), "GillSans.ttc", "paintings"),
    "pharmacy": ("PHARMACIE DU MERLE", (226, 234, 230), (10, 122, 78), "Arial Bold.ttf", "cases"),
    "tobacco": ("Le Grillon  ·  Tabac  ·  Presse", (148, 24, 22), (246, 240, 230), "Georgia Bold.ttf", "larder"),
    "hair": ("Coiffure Hirondelle", (48, 84, 88), (240, 240, 234), "GillSans.ttc", "tailor"),
    "sweets": ("Chocolats Mésange", (64, 34, 24), (232, 206, 160), "SnellRoundhand.ttc", "larder"),
    "toys": ("Jouets Pinson", (88, 140, 168), (250, 238, 170), "Georgia Bold.ttf", "toys"),
    "hotel": ("HÔTEL DES MERLES", (32, 36, 50), (226, 192, 120), "Didot.ttc", "tables"),
    "linen": ("Linge de Lison", (150, 158, 164), (38, 44, 52), "GillSans.ttc", "tailor"),
    "shoes": ("Chaussures Belette", (54, 42, 36), (232, 220, 196), "Georgia Bold.ttf", "cases"),
    "tea": ("Thés du Vieux Pont", (40, 52, 50), (222, 190, 120), "Baskerville.ttc", "larder"),
    "cheese": ("Fromagerie Pervenche", (190, 176, 136), (66, 38, 22), "Georgia Bold.ttf", "larder"),
    "fish": ("Poissonnerie Goéland", (46, 70, 94), (242, 242, 236), "Georgia Bold.ttf", "cases"),
    "violins": ("Violons Fauvette", (82, 52, 32), (226, 192, 120), "Baskerville.ttc", "attic"),
    "clocks": ("Horlogerie Minuit", (28, 30, 32), (226, 200, 140), "Didot.ttc", "cases"),
    "bar": ("Bar du Hérisson", (104, 34, 28), (240, 228, 200), "Georgia Bold.ttf", "tables"),
    "pancakes": ("Crêperie Marjolaine", (200, 186, 150), (112, 32, 28), "Brush Script.ttf", "tables"),
    "paper": ("Papeterie Libellule", (96, 48, 58), (240, 226, 206), "Didot.ttc", "library"),
    "comics": ("Bulles & Cie", (198, 154, 62), (34, 26, 24), "Rockwell.ttc", "library"),
    "garden": ("Au Jardin d'Émile", (60, 72, 50), (238, 232, 208), "Brush Script.ttf", "florist"),
    "hats": ("Chapeaux Colibri", (44, 40, 46), (230, 210, 170), "SnellRoundhand.ttc", "tailor"),
    "vintage": ("Vins Corneille", (48, 34, 36), (226, 206, 176), "Didot.ttc", "cellar"),
    "laundry": ("Pressing Mistral", (186, 198, 204), (34, 70, 124), "Arial Bold.ttf", "cases"),
    "buns": ("Au Pain de Margot", (112, 72, 42), (244, 232, 206), "Georgia Bold.ttf", "bakery"),
    "frames": ("Encadrements Dorval", (62, 58, 52), (222, 196, 140), "GillSans.ttc", "paintings"),
    "butcher": ("Boucherie Lescaut", (120, 28, 30), (244, 240, 232), "Georgia Bold.ttf", "cases"),
    "old_books": ("Livres anciens Ormeau", (48, 58, 48), (224, 196, 132), "Baskerville.ttc", "library"),
}
linear = lambda rgb: tuple(float(v) for v in (np.array(rgb) / 255) ** 2.2)

# How warm the light in each kind of window is, in kelvin, and how bright its picture gets, in candelas for each square meter.
WINDOWS = {"bakery": (2900, 42), "library": (2900, 28), "cellar": (2600, 22), "florist": (3600, 34), "tailor": (3300, 40), "attic": (2600, 20), "larder": (3000, 34), "tables": (2500, 20), "cases": (5200, 46), "paintings": (3800, 44), "toys": (3200, 38)}

cloth = lambda color: {"color": color, "rough": 0.9, "mirror": 0.012, "thin": 0.2, "maps": {"color": "weave", "normal": "weave_normal"}, "size": 0.8}
paint = lambda color, coat=0.12: {"color": color, "rough": 0.5, "coat": coat}
wall = lambda color: {"color": color, "rough": 0.92, "maps": {"color": "washed", "normal": "washed_normal"}, "project": standing(8.0)}
stone = lambda color: {"color": color, "rough": 0.9, "maps": {"color": "ashlar", "normal": "ashlar_normal"}, "project": standing(8.0)}

# Candelas per square meter of white paper with a lamp behind it.
POSTER = 4
# The colors of leaves and of the flowers in the tubs.
LEAVES = {
    "leaf_gold": (0.30, 0.19, 0.030), "leaf_green": (0.105, 0.135, 0.022), "leaf_brown": (0.17, 0.080, 0.022), "leaf_box": (0.035, 0.075, 0.018),
    "flower_red": (0.55, 0.030, 0.040), "flower_white": (0.78, 0.76, 0.70), "flower_violet": (0.28, 0.08, 0.36),
}

MATERIALS = {
    # Fronts of houses.
    "ashlar_warm": stone((1.0, 1.0, 1.0)),
    "ashlar_pale": stone((1.08, 1.12, 1.16)),
    "ashlar_gray": stone((0.80, 0.86, 0.92)),
    "washed_cream": wall((1.0, 0.96, 0.86)),
    "washed_white": wall((1.05, 1.08, 1.08)),
    "washed_sand": wall((0.94, 0.80, 0.60)),
    "washed_rose": wall((0.96, 0.80, 0.70)),
    "washed_gray": wall((0.78, 0.82, 0.84)),
    "washed_old": wall((0.42, 0.42, 0.40)),
    # A window whose room stays dark at night.
    "pane_unlit": {"color": (0.05, 0.056, 0.060), "rough": 0.03, "metal": 1.0},
    "sash_white": {"color": (0.62, 0.62, 0.59), "rough": 0.45},
    "sash_gray": {"color": (0.34, 0.36, 0.37), "rough": 0.45},
    "louvre_white": {"color": (0.72, 0.72, 0.69), "rough": 0.6, "maps": {"color": "louvre", "normal": "louvre_normal"}},
    "louvre_gray": {"color": (0.42, 0.45, 0.46), "rough": 0.6, "maps": {"color": "louvre", "normal": "louvre_normal"}},
    "louvre_green": {"color": (0.16, 0.22, 0.18), "rough": 0.6, "maps": {"color": "louvre", "normal": "louvre_normal"}},
    "zinc_sheet": {"color": (0.27, 0.29, 0.31), "rough": 0.5},
    "chimney_pot": {"color": (0.42, 0.17, 0.09), "rough": 0.85},
    "gutter_pipe": {"color": (0.20, 0.21, 0.215), "rough": 0.55},
    "threshold": stone((0.78, 0.80, 0.82)),
    "meter_box": {"color": (0.42, 0.41, 0.37), "rough": 0.6},
    "gate_green": paint((0.022, 0.040, 0.031)),
    "gate_blue": paint((0.026, 0.036, 0.058)),
    "gate_oak": paint((0.085, 0.040, 0.018)),
    "gate_red": paint((0.110, 0.014, 0.014)),
    "soffit": {"color": (0.30, 0.28, 0.25), "rough": 0.9},
    "shop_floor": {"color": (0.17, 0.11, 0.07), "rough": 0.5},
    "shop_ceiling": {"color": (0.45, 0.43, 0.40), "rough": 0.9},
    "shop_strip": {"color": (0.6, 0.6, 0.6), "glow": glow(3000, 700), "shines": "night"},
    "sign_lamp": {"color": (0.4, 0.4, 0.4), "glow": glow(2900, 9000), "shines": "night"},
    "front_spot": {"color": (0.35, 0.35, 0.35), "glow": glow(2700, 16000), "shines": "night"},
    "roller_a": {"rough": 0.55, "maps": {"color": "roller_a", "normal": "roller_normal"}},
    "roller_b": {"rough": 0.55, "maps": {"color": "roller_b", "normal": "roller_normal"}},
    "hotel_sign": {"rough": 0.4, "maps": {"color": "hotel_sign", "glow": "hotel_sign"}, "glow": glow((1.0, 0.98, 0.92), 160), "shines": "night"},
    "tobacco_sign": {"rough": 0.4, "maps": {"color": "tobacco_sign", "glow": "tobacco_sign"}, "glow": glow((1.6, 0.9, 0.8), 160), "shines": "night"},
    "name_square": {"rough": 0.2, "maps": {"color": "name_square"}},
    "name_street": {"rough": 0.2, "maps": {"color": "name_street"}},
    "awning_green": cloth((0.030, 0.095, 0.060)),
    "awning_navy": cloth((0.030, 0.045, 0.110)),
    "awning_cream": cloth((0.72, 0.64, 0.48)),
    "awning_rust": cloth((0.30, 0.085, 0.035)),
    # The ground.
    "setts": {"rough": 0.8, "maps": {"color": "setts", "normal": "setts_normal"}, "project": flat_on_ground(2.4)},
    "road_paint": {"rough": 0.8, "maps": {"color": "road_paint"}, "project": flat_on_ground(2.0)},
    "manhole": {"rough": 0.6, "maps": {"color": "manhole", "normal": "manhole_normal"}},
    "grate": {"rough": 0.6, "maps": {"color": "grate", "normal": "grate_normal"}},
    "soil": {"color": (0.045, 0.032, 0.022), "rough": 1.0},
    # What stands in the street.
    "city_green": {"color": (0.010, 0.034, 0.022), "rough": 0.4, "coat": 0.2},
    "city_brown": {"color": (0.040, 0.026, 0.018), "rough": 0.45},
    "bench_wood": {"color": (0.030, 0.085, 0.050), "rough": 0.55},
    "bollard_ring": {"color": (0.70, 0.70, 0.68), "rough": 0.4},
    "bin_sack": {"color": (0.30, 0.42, 0.34), "rough": 0.35, "thin": 0.5},
    "bark_of_plane": {"rough": 0.9, "maps": {"color": "plane_bark"}, "size": 1.2},
    # The wind moves what is cut out and has "leaf" or "flower" in its name, and the engine lets light through it.
    **{name: {"rough": 0.6, "cut": True, "maps": {"color": name}} for name in LEAVES},
    "planter": {"color": (0.36, 0.35, 0.33), "rough": 0.8},
    **{f"show_{k}": {"rough": 0.35, "coat": 0.05, "maps": {"color": f"show_{k}", "glow": f"show_{k}_lit"}, "glow": glow((1.0, 0.97, 0.90), POSTER), "shines": "night"} for k in range(3)},
    "advert": {"rough": 0.3, "coat": 0.03, "maps": {"color": "advert", "glow": "advert_lit"}, "glow": glow((1.0, 1.0, 1.0), POSTER), "shines": "night"},
    "magazines": {"rough": 0.4, "maps": {"color": "magazines", "glow": "magazines_lit"}, "glow": glow((1.0, 0.95, 0.86), 16), "shines": "night"},
    "signal_off": {"color": (0.03, 0.02, 0.01), "rough": 0.2},
    "signal_go": {"color": (0.02, 0.10, 0.05), "rough": 0.2, "glow": glow((0.25, 1.5, 0.8), 3000), "shines": "dims"},
    "no_parking": {"rough": 0.4, "maps": {"color": "no_parking"}},
    "blue_sign": {"rough": 0.4, "maps": {"color": "blue_sign"}},
}
for _name, (_kelvin, _strength) in WINDOWS.items():
    MATERIALS[f"window_{_name}"] = {"color": (0.9, 0.9, 0.9), "rough": 0.7, "maps": {"color": f"window_{_name}", "glow": f"window_{_name}"}, "glow": glow((1, 1, 1), _strength), "shines": "night"}
    # The same rooms after closing time.
    MATERIALS[f"window_{_name}_dark"] = {"color": (0.9, 0.9, 0.9), "rough": 0.7, "maps": {"color": f"window_{_name}"}}
for _name, (_, _back, _, _, _) in SHOPS.items():
    MATERIALS[f"wood_{_name}"] = {"color": linear(_back), "rough": 0.45, "coat": 0.15}
    MATERIALS[f"sign_{_name}"] = {"rough": 0.45, "coat": 0.15, "maps": {"color": f"sign_{_name}"}}


# --- Helpers


def waves(rng, size, cells, octaves=4, fall=0.5):
    """Smooth noise around 0 that repeats at its edges. `cells` is how many spots fit from top to bottom and across."""
    out, much = np.zeros(size, np.float32), 1.0
    cells = np.broadcast_to(np.asarray(cells, np.float64), 2)
    for k in range(octaves):
        g = [int(np.clip(round(c * 2.0**k), 1, s)) for c, s in zip(cells, size)]
        z = np.pad(rng.standard_normal(g).astype(np.float32), 2, mode="wrap")
        big = [round((q + 4) * s / q) for q, s in zip(g, size)]
        z = np.asarray(Image.fromarray(z).resize((big[1], big[0]), Image.BICUBIC))
        at = [round(2 * s / q) for q, s in zip(g, size)]
        out += much * z[at[0] : at[0] + size[0], at[1] : at[1] + size[1]]
        much *= fall
    return out / 1.3


def ashlars(rng, n, meters, rows, lengths, joint):
    """Rows of cut stones that repeat at the edges: a number for each pixel that is the same in a stone, how near a joint is
    from 0 to 1, and how far a pixel is from the nearest joint in meters."""
    per = n / meters
    y, x = (np.arange(n) + 0.5) / per, (np.arange(n) + 0.5) / per
    tall = meters / rows
    ident, near = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
    for r in range(rows):
        wide = rng.uniform(*lengths, int(meters / np.mean(lengths)))
        ends = np.concatenate([[0], np.cumsum(wide) / wide.sum() * meters])
        q = (x + rng.uniform(0, meters)) % meters
        k = np.clip(np.searchsorted(ends, q) - 1, 0, len(wide) - 1)
        row = np.floor(y / tall).astype(int) == r
        ident[row] = rng.random(len(wide)).astype(np.float32)[k]
        near[row] = np.minimum(q - ends[k], ends[k + 1] - q)
    near = np.minimum(near, (np.abs((y / tall + 0.5) % 1.0 - 0.5) * tall)[:, None])
    return ident, np.clip(1.5 - near / max(joint, 0.6 / per), 0, 1), near


def drawn(size, back):
    im = Image.new("RGB", size, back)
    return im, ImageDraw.Draw(im)


# --- Walls


def ashlar(save):
    """Limestone of Paris in rows a foot high, with rain marks. The picture shows 8 m."""
    rng, n = np.random.default_rng(101), 2048
    ident, seam, near = ashlars(rng, n, 8.0, 22, (0.6, 1.3), 0.0025)
    grain, spots, big = waves(rng, (n, n), 420, 2), waves(rng, (n, n), 60, 4), waves(rng, (n, n), 3, 5)
    runs = np.clip(waves(rng, (n, n), (3, 90), 4), -1, 2)
    scanned = detail("plastered_wall_03", (n, n), 1.0)
    warm = ((ident * 7.13) % 1.0)[..., None]
    color = np.array([0.405, 0.362, 0.300]) * (1 + np.array([0.03, 0.0, -0.05]) * (2 * warm - 1))
    light = 1 + 0.13 * (ident - 0.5) + 0.05 * big + 0.03 * spots + 0.035 * grain + 0.35 * (scanned - 1) - 0.06 * np.clip(runs, 0, 2) * (0.6 + big)
    light *= 1 - 0.32 * seam * (0.7 + 0.3 * np.clip(big + 1, 0, 2))
    light *= 1 - 0.05 * np.exp(-near / 0.02)
    save("ashlar", picture(color * light[..., None]), "bc7", True)
    save("ashlar_normal", normals(-0.0022 * seam + 0.0006 * spots + 0.0004 * grain + 0.0016 * (scanned - 1), n / 8.0), "bc5", False)


def washed(save):
    """Lime plaster with old paint, streaks below what sticks out, patches of repair and fine cracks. It shows 8 m."""
    rng, n = np.random.default_rng(102), 2048
    big, mid, fine = waves(rng, (n, n), 2, 6), waves(rng, (n, n), 24, 5), waves(rng, (n, n), 500, 2)
    runs = np.clip(waves(rng, (n, n), (2, 130), 4), -1, 2)
    scanned = detail("plastered_wall_03", (n, n), 1.0)
    crack = np.abs(waves(rng, (n, n), 3, 7, 0.6))
    patch = np.clip((waves(rng, (n, n), 5, 3) - 1.05) * 12, 0, 1)
    light = 1 + 0.05 * big + 0.03 * mid + 0.03 * fine + 0.45 * (scanned - 1) - 0.07 * np.clip(runs, 0, 2) + 0.05 * patch
    light *= 1 - 0.30 * np.clip(1 - crack / 0.006, 0, 1) * (big > 0.2)
    gray = 0.06 * np.clip(runs + 0.5 * big, 0, 1.5)[..., None]
    color = np.array([0.52, 0.485, 0.425]) * light[..., None]
    color = color * (1 - gray) + color.mean(2, keepdims=True) * gray
    save("washed", picture(color), "bc7", True)
    save("washed_normal", normals(0.0022 * (scanned - 1) + 0.0010 * mid + 0.0003 * fine, n / 8.0), "bc5", False)


def louvre(save):
    """A leaf of a shutter with slats. The picture is one leaf."""
    w, h, rows = 256, 1024, 34
    y, x = (np.mgrid[0:h, 0:w] + 0.5) / np.array([h, w])[:, None, None]
    edge = np.minimum(np.minimum(x, 1 - x) * w, np.minimum(np.minimum(y, 1 - y), np.abs(y - 0.5) + 0.004) * h)
    frame = edge < 26
    q = (y * rows) % 1.0
    slat = np.where(frame, 1.0, np.interp(q, [0, 0.12, 0.75, 0.9, 1.0], [0.45, 1.0, 0.86, 0.35, 0.40]))
    rng = np.random.default_rng(103)
    slat = slat * (1 + 0.05 * waves(rng, (h, w), (8, 3), 4)) * np.where(np.abs(edge - 26) < 1.5, 0.55, 1.0)
    save("louvre", picture(np.repeat((slat * 0.9)[..., None], 3, 2)), "bc7", True)
    save("louvre_normal", normals(np.where(frame, 0.012, 0.012 - 0.010 * q), 512), "bc5", False)


def rollers(save):
    """Blinds of steel slats in front of closed shops, with what people sprayed on them."""
    n, rows = 1024, 40
    y = (np.arange(n) + 0.5) / n * rows % 1.0
    slat = np.interp(y, [0, 0.1, 0.5, 0.88, 0.94, 1.0], [0.55, 0.95, 1.0, 0.86, 0.35, 0.45])[:, None]
    for name, seed, metal in (("roller_a", 104, (0.33, 0.34, 0.35)), ("roller_b", 105, (0.42, 0.40, 0.36))):
        rng = np.random.default_rng(seed)
        color = np.array(metal) * (1 + 0.10 * waves(rng, (n, n), 4, 5))[..., None]
        for _ in range(3 if name == "roller_a" else 5):
            layer = Image.new("L", (n, n), 0)
            d = ImageDraw.Draw(layer)
            cx, cy, big = rng.uniform(0.15, 0.7) * n, rng.uniform(0.35, 0.8) * n, rng.uniform(0.06, 0.15) * n
            t = np.linspace(0, 1, 90)
            a, b = rng.uniform(2, 5, 2) * np.pi, rng.uniform(0, 6, 2)
            line = [(cx + 3.2 * big * p + 0.6 * big * np.sin(a[0] * p + b[0]), cy + big * np.sin(a[1] * 2.2 * p + b[1]) * (1 - 0.4 * p)) for p in t]
            d.line(line, fill=235, width=int(rng.uniform(9, 26)), joint="curve")
            m = np.asarray(layer.filter(ImageFilter.GaussianBlur(3))).astype(np.float32)[..., None] / 255
            tint = np.array(((0.02, 0.02, 0.03), (0.42, 0.02, 0.05), (0.03, 0.10, 0.36), (0.62, 0.62, 0.60), (0.02, 0.24, 0.16))[rng.integers(5)])
            color = color * (1 - 0.9 * m) + tint * 0.9 * m
        save(name, picture(color * slat[..., None]), "bc7", True)
    height = np.interp(y, [0, 0.5, 0.88, 0.94, 1.0], [0.004, 0.012, 0.006, 0.0, 0.0])[:, None]
    save("roller_normal", normals(np.repeat(height, n, 1), n / 3.0), "bc5", False)


# --- What is in the windows of the shops


def show_room(rng, kind):
    """The room of a shop, 3 m wide, as `Room` draws it."""
    # An eye that has been outside takes half of the orange out.
    warm = 0.5 + 0.5 * heat(WINDOWS[kind][0])
    lamp = lambda s: np.array(warm) * s
    walls = {"cases": (0.76, 0.77, 0.78), "paintings": (0.80, 0.80, 0.78), "cellar": (0.30, 0.22, 0.16), "library": (0.36, 0.27, 0.18), "attic": (0.34, 0.16, 0.12), "tables": (0.42, 0.24, 0.14), "toys": (0.62, 0.66, 0.60)}
    room = Room(4.4, 3.0, 4.2, walls.get(kind, (0.62, 0.56, 0.46)), (0.30, 0.21, 0.14), (0.62, 0.60, 0.57))
    for x in np.linspace(-1.35, 1.35, 4):
        room.ball((x, 2.92, -0.75), 0.045, (0.8, 0.8, 0.8), lamp(260))
    for x in (-0.9, 0.9):
        room.ball((x, 2.75, -3.0), 0.11, (0.8, 0.8, 0.8), lamp(70))
    wood, dark = (0.34, 0.22, 0.12), (0.16, 0.09, 0.05)
    some = lambda colors: np.array(colors[rng.integers(len(colors))]) * rng.uniform(0.75, 1.2)

    def shelf(y, z, deep=0.32, color=wood, x0=-1.7, x1=1.7):
        room.box((x0, y, z - deep), (x1, y + 0.03, z), color)

    if kind == "bakery":
        crust = ((0.42, 0.20, 0.07), (0.50, 0.27, 0.10), (0.36, 0.15, 0.05))
        for k, y in enumerate((1.05, 1.5, 1.95)):
            shelf(y, -1.9)
            for x in np.arange(-1.55, 1.6, 0.20 if k else 0.34):
                room.ball((x, y + 0.10, -2.04), (0.085, 0.075, 0.13) if k else (0.15, 0.11, 0.13), some(crust))
        for x in np.arange(-1.6, 1.6, 0.075):
            room.ball((x, 2.42, -2.0), (0.032, 0.30, 0.035), some(crust))
        room.box((-1.7, 0.0, -1.15), (1.7, 0.72, -0.5), (0.62, 0.58, 0.50))
        for row in range(3):
            for x in np.arange(-1.6, 1.62, 0.13):
                room.ball((x, 0.77, -0.62 - 0.17 * row), (0.05, 0.04, 0.06), some(((0.55, 0.30, 0.10), (0.62, 0.12, 0.10), (0.30, 0.13, 0.05), (0.75, 0.66, 0.45))))
    elif kind in ("library", "larder", "cases"):
        goods = {
            "library": ((0.40, 0.05, 0.04), (0.05, 0.12, 0.28), (0.62, 0.56, 0.42), (0.08, 0.20, 0.12), (0.55, 0.36, 0.10), (0.70, 0.68, 0.62)),
            "larder": ((0.55, 0.33, 0.08), (0.40, 0.06, 0.04), (0.14, 0.24, 0.08), (0.70, 0.62, 0.42), (0.10, 0.08, 0.07), (0.22, 0.34, 0.44)),
            "cases": ((0.70, 0.72, 0.74), (0.10, 0.36, 0.56), (0.08, 0.42, 0.30), (0.72, 0.74, 0.76), (0.66, 0.30, 0.10)),
        }[kind]
        for z, x0, x1 in ((-2.6, -1.9, 1.9),):
            for y in (0.35, 0.78, 1.21, 1.64, 2.07):
                shelf(y, z, 0.34, wood if kind != "cases" else (0.8, 0.8, 0.8), x0, x1)
                at = x0 + 0.05
                while at < x1 - 0.1:
                    wide = rng.uniform(0.03, 0.07) if kind == "library" else rng.uniform(0.07, 0.13)
                    tall = rng.uniform(0.22, 0.33) if kind == "library" else rng.uniform(0.12, 0.28)
                    if kind == "larder" and rng.random() < 0.6:
                        room.ball((at + wide / 2, y + 0.03 + tall / 2, z - 0.14), (wide / 2, tall / 2, wide / 2), some(goods))
                    else:
                        room.box((at, y + 0.03, z - 0.28), (at + wide, y + 0.03 + tall, z - 0.08), some(goods))
                    at += wide + rng.uniform(0.002, 0.02) + (0.03 if kind == "cases" else 0)
        for x in (-1.0, 0.05, 1.1):
            room.box((x - 0.42, 0.0, -1.1), (x + 0.42, 0.62, -0.45), wood if kind != "cases" else (0.78, 0.78, 0.78))
            for _ in range(9):
                p, q, r = x + rng.uniform(-0.34, 0.24), -0.98 + rng.uniform(0, 0.38), rng.uniform(0.04, 0.2)
                room.box((p, 0.62, q), (p + 0.14, 0.62 + r, q + 0.10), some(goods))
    elif kind == "cellar":
        glass = ((0.02, 0.05, 0.02), (0.05, 0.02, 0.01), (0.12, 0.09, 0.03), (0.03, 0.04, 0.03))
        for y in (0.3, 0.75, 1.2, 1.65, 2.1):
            shelf(y, -1.8, 0.34, dark)
            for x in np.arange(-1.62, 1.65, 0.105):
                if rng.random() < 0.94:
                    room.box((x - 0.036, y + 0.03, -2.0), (x + 0.036, y + 0.24, -1.93), some(glass))
                    room.box((x - 0.013, y + 0.24, -1.98), (x + 0.013, y + 0.33, -1.95), some(((0.30, 0.03, 0.03), (0.35, 0.28, 0.10), (0.03, 0.03, 0.04))))
                    room.box((x - 0.033, y + 0.08, -1.929), (x + 0.033, y + 0.18, -1.925), (0.62, 0.57, 0.45))
        for x in (-1.1, 0.0, 1.0):
            room.ball((x, 0.42, -0.85), (0.30, 0.46, 0.30), (0.26, 0.15, 0.07))
            for k in range(5):
                a = 2 * np.pi * k / 5
                room.box((x + 0.12 * np.cos(a) - 0.036, 0.86, -0.85 + 0.12 * np.sin(a) - 0.036), (x + 0.12 * np.cos(a) + 0.036, 1.12, -0.85 + 0.12 * np.sin(a) + 0.036), some(glass))
    elif kind == "florist":
        petals = ((0.62, 0.05, 0.08), (0.78, 0.74, 0.66), (0.70, 0.34, 0.05), (0.42, 0.10, 0.44), (0.74, 0.30, 0.38), (0.70, 0.60, 0.10))
        for y, z, n in ((0.0, -0.6, 8), (0.42, -1.1, 8), (0.85, -1.6, 8), (1.28, -2.1, 8)):
            room.box((-1.8, 0, z - 0.45), (1.8, max(y, 0.01), z), (0.30, 0.30, 0.28))
            for x in np.linspace(-1.55, 1.55, n) + rng.uniform(-0.05, 0.05, n):
                tint = petals[rng.integers(len(petals))]
                room.ball((x, y + 0.13, z - 0.22), (0.11, 0.16, 0.11), (0.42, 0.44, 0.45))
                for _ in range(9):
                    room.ball((x + rng.normal() * 0.09, y + 0.40 + rng.normal() * 0.06, z - 0.22 + rng.normal() * 0.08), 0.05, (0.06, 0.16, 0.04))
                for _ in range(11):
                    room.ball((x + rng.normal() * 0.09, y + 0.49 + rng.normal() * 0.05, z - 0.18 + rng.normal() * 0.08), 0.040, np.array(tint) * rng.uniform(0.8, 1.15))
    elif kind == "tailor":
        colors = ((0.38, 0.03, 0.04), (0.03, 0.04, 0.08), (0.62, 0.56, 0.46), (0.03, 0.03, 0.03), (0.34, 0.20, 0.09), (0.30, 0.32, 0.34))
        room.box((-2.2, 0, -1.3), (2.2, 0.30, 0), (0.50, 0.46, 0.40))
        for x in (-1.1, -0.35, 0.95):
            doll(room, x, rng.uniform(-0.8, -0.5), some(colors), rng)
        room.box((0.2, 0.30, -0.8), (0.55, 0.78, -0.45), (0.62, 0.60, 0.55))
        room.ball((0.37, 0.90, -0.62), (0.16, 0.12, 0.08), some(colors))
        for s in (-1, 1):
            for z in np.linspace(-3.8, -1.7, 18):
                room.box((s * 1.9 - 0.2, 0.75, z), (s * 1.9 + 0.2, 1.75, z + 0.06), some(colors))
    elif kind == "attic":
        room.box((-1.7, 0, -1.7), (-0.5, 0.86, -1.1), dark)
        room.box((-1.55, 0.86, -1.55), (-1.45, 1.35, -1.45), (0.45, 0.32, 0.12))
        room.ball((-1.5, 1.5, -1.5), (0.17, 0.13, 0.17), (0.75, 0.62, 0.42), np.array(warm) * 12)
        room.ball((-0.9, 1.08, -1.4), (0.13, 0.22, 0.13), (0.10, 0.22, 0.42))
        room.box((0.1, 0, -1.3), (0.65, 0.46, -0.75), (0.36, 0.07, 0.05))
        room.box((0.1, 0.46, -1.3), (0.65, 1.1, -1.22), (0.36, 0.07, 0.05))
        room.ball((1.25, 0.75, -1.0), (0.22, 0.36, 0.22), (0.30, 0.34, 0.24))
        room.box((1.05, 0, -1.2), (1.45, 0.40, -0.8), dark)
        for x, y, w, h in ((-1.5, 1.75, 0.6, 0.75), (-0.6, 1.5, 0.9, 1.05), (0.65, 1.6, 0.7, 0.9), (1.5, 1.5, 0.45, 0.6)):
            room.box((x, y, -2.45), (x + w, y + h * 0.9, -2.38), (0.50, 0.35, 0.12))
            room.box((x + 0.07, y + 0.07, -2.45), (x + w - 0.07, y + h * 0.9 - 0.07, -2.36), rng.uniform(0.08, 0.4, 3))
        room.box((-2.2, 0, -2.6), (2.2, 3.0, -2.45), (0.30, 0.14, 0.10))
    elif kind == "tables":
        for x, z in ((-1.2, -0.9), (0.15, -1.1), (1.35, -0.85), (-0.6, -2.4), (0.9, -2.6)):
            room.ball((x, 0.74, z), (0.38, 0.02, 0.38), (0.72, 0.70, 0.66))
            room.box((x - 0.03, 0, z - 0.03), (x + 0.03, 0.72, z + 0.03), dark)
            room.ball((x + 0.05, 0.80, z), (0.03, 0.05, 0.03), (0.8, 0.7, 0.5), np.array(warm) * 40)
            for s in (-1, 1):
                room.box((x + s * 0.55 - 0.19, 0.44, z - 0.19), (x + s * 0.55 + 0.19, 0.48, z + 0.19), dark)
                room.box((x + s * 0.74 - 0.02, 0.44, z - 0.19), (x + s * 0.74 + 0.02, 0.92, z + 0.19), dark)
        room.box((-1.9, 0, -3.6), (1.2, 1.1, -3.1), dark)
        for x in np.arange(-1.7, 1.1, 0.12):
            room.box((x, 1.5, -4.0), (x + 0.07, 1.5 + rng.uniform(0.2, 0.3), -3.9), some(((0.03, 0.08, 0.03), (0.20, 0.08, 0.02), (0.4, 0.3, 0.1))))
    elif kind == "paintings":
        for x, y, w, h in ((-1.75, 1.0, 1.3, 1.5), (-0.2, 1.15, 0.8, 1.2), (0.85, 1.0, 1.0, 1.4)):
            room.box((x, y, -2.62), (x + w, y + h, -2.55), (0.06, 0.06, 0.06))
            tint = rng.uniform(0.1, 0.7, (4, 3))
            for k in range(14):
                p, q = rng.uniform(0, 0.7, 2)
                room.box((x + 0.03 + p * w, y + 0.03 + q * h, -2.6), (x + w * min(p + rng.uniform(0.15, 0.4), 0.97), y + h * min(q + rng.uniform(0.1, 0.4), 0.97), -2.548 + 0.001 * k), tint[k % 4])
        room.box((-2.2, 0, -2.8), (2.2, 3.0, -2.6), (0.80, 0.80, 0.78))
        room.box((0.35, 0, -1.2), (0.75, 1.0, -0.8), (0.82, 0.82, 0.80))
        room.ball((0.55, 1.22, -1.0), (0.12, 0.24, 0.10), (0.05, 0.05, 0.06))
    elif kind == "toys":
        bright = ((0.70, 0.06, 0.05), (0.05, 0.22, 0.60), (0.75, 0.55, 0.06), (0.08, 0.42, 0.16), (0.70, 0.66, 0.58), (0.44, 0.24, 0.12))
        for y in (0.45, 0.95, 1.45, 1.95):
            shelf(y, -1.5, 0.4, (0.70, 0.68, 0.62))
            for x in np.arange(-1.5, 1.55, 0.29):
                c = some(bright)
                if rng.random() < 0.5:
                    room.ball((x, y + 0.13, -1.7), (0.085, 0.10, 0.08), c)
                    room.ball((x, y + 0.27, -1.7), 0.065, c)
                    for s in (-1, 1):
                        room.ball((x + s * 0.05, y + 0.33, -1.7), 0.022, c)
                else:
                    room.box((x - 0.1, y + 0.03, -1.82), (x + 0.1, y + rng.uniform(0.15, 0.34), -1.6), c)
        room.box((-1.8, 0, -1.0), (1.8, 0.30, -0.4), (0.72, 0.70, 0.64))
        for x in np.arange(-1.6, 1.6, 0.36):
            room.box((x - 0.13, 0.34, -0.8), (x + 0.13, 0.46, -0.68), some(bright))
            room.box((x - 0.06, 0.46, -0.8), (x + 0.08, 0.54, -0.68), some(bright))
    return room


def show_windows(save):
    for k, kind in enumerate(WINDOWS):
        light = show_room(np.random.default_rng(200 + k), kind).picture((200, 240), (-1.5, 1.5, 0.0, 2.5), (0.6, 1.5, 5.0))
        save(f"window_{kind}", picture(finish(light, 2.0 * np.percentile(light.max(2), 85))), "bc7", True)


# --- Signs and posters


def shop_signs(save):
    for name, (words, back, front, letters, _) in SHOPS.items():
        w, h = 1536, 192
        im, d = drawn((w, h), tuple(back))
        size = 150
        while size > 40 and d.textlength(words, font=font(size, letters)) > w * 0.90:
            size -= 4
        d.text((w / 2 + 3, h / 2 + 4), words, font=font(size, letters), fill=tuple(int(v * 0.45) for v in back), anchor="mm")
        d.text((w / 2, h / 2), words, font=font(size, letters), fill=tuple(front), anchor="mm")
        save(f"sign_{name}", im, "bc7", True)
    im, d = drawn((256, 1024), (22, 28, 56))
    d.rectangle([10, 10, 245, 1013], outline=(230, 200, 130), width=8)
    for k, letter in enumerate("HÔTEL"):
        d.text((128, 130 + 190 * k), letter, font=font(190, "Didot.ttc"), fill=(255, 246, 226), anchor="mm")
    save("hotel_sign", im, "bc7", True)
    im, d = drawn((256, 512), (30, 6, 6))
    d.polygon([(128, 4), (252, 256), (128, 508), (4, 256)], fill=(196, 22, 24))
    d.text((128, 256), "TABAC", font=font(64, "Arial Bold.ttf"), fill=(255, 250, 244), anchor="mm")
    save("tobacco_sign", im, "bc7", True)
    for name, first, second in (("name_square", "PLACE", "DES MERLES"), ("name_street", "RUE", "DE LA PIE")):
        im, d = drawn((768, 448), (28, 74, 52))
        d.rectangle([16, 16, 752, 432], fill=(24, 44, 98), outline=(225, 228, 230), width=6)
        d.text((384, 78), "1er Arrt", font=font(46, "Arial Bold.ttf"), fill=(235, 238, 240), anchor="mm")
        d.text((384, 192), first, font=font(110, "Arial Bold.ttf"), fill=(235, 238, 240), anchor="mm")
        d.text((384, 330), second, font=font(110, "Arial Bold.ttf"), fill=(235, 238, 240), anchor="mm")
        save(name, im, "bc7", True)
    # No parking, and a white arrow on blue.
    n = 256
    im, d = drawn((n, n), (190, 192, 194))
    d.ellipse([4, 4, n - 4, n - 4], fill=(180, 20, 26))
    d.ellipse([32, 32, n - 32, n - 32], fill=(28, 62, 140))
    d.line([(58, 58), (n - 58, n - 58)], fill=(180, 20, 26), width=28)
    save("no_parking", im, "bc7", True)
    im, d = drawn((n, n), (28, 62, 140))
    d.rectangle([6, 6, n - 7, n - 7], outline=(235, 238, 240), width=6)
    d.polygon([(128, 40), (196, 118), (150, 118), (150, 214), (106, 214), (106, 118), (60, 118)], fill=(240, 242, 244))
    save("blue_sign", im, "bc7", True)


def save_lit(save, name, image):
    """Saves a picture with a lamp behind it twice: as the color of the paper and as its light. The engine takes one picture
    for both as a curtain, whose light is up to three times as strong in some places as in others."""
    save(name, image, "bc7", True)
    save(f"{name}_lit", image, "bc7", True)


def leaves(save):
    """One leaf with its veins for each color, from its stem at the top to its tip."""
    n = 128
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n
    aside = np.abs(x - 0.5)
    veins = np.exp(-((aside / 0.014) ** 2)) + 0.6 * np.exp(-((np.abs((y - 1.1 * aside) * 7 % 1 - 0.5) / 0.07) ** 2))
    for k, (name, color) in enumerate(LEAVES.items()):
        spots = waves(np.random.default_rng(120 + k), (n, n), 5, 4)
        shade = 0.92 + 0.12 * spots + 0.22 * veins
        save(name, picture(np.array(color) * shade[..., None]), "bc7", True)


def shows(save):
    """Posters of plays that nobody will see, for the round column, and one for a scent."""
    w, h = 768, 1280
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    rng = np.random.default_rng(111)
    # A blackbird on a branch in front of the moon.
    base = np.array([0.012, 0.030, 0.10]) * (1.6 - y / h)[..., None]
    r = np.hypot(x - 420, y - 470)
    base += np.array([0.85, 0.74, 0.45]) * np.clip((250 - r) / 4, 0, 1)[..., None] * (0.86 + 0.08 * waves(rng, (h, w), 7, 4))[..., None]
    im = picture(base)
    d = ImageDraw.Draw(im)
    d.line([(0, 760), (300, 705), (768, 640)], fill=(6, 7, 12), width=22)
    d.ellipse([330, 450, 560, 660], fill=(8, 8, 12))
    d.ellipse([480, 380, 600, 500], fill=(8, 8, 12))
    d.polygon([(590, 425), (668, 446), (590, 462)], fill=(232, 150, 30))
    d.polygon([(350, 560), (180, 690), (400, 650)], fill=(8, 8, 12))
    d.ellipse([548, 418, 562, 432], fill=(230, 200, 120))
    d.text((w / 2, 110), "THÉÂTRE DES TUILES", font=font(56, "GillSans.ttc"), fill=(236, 226, 200), anchor="mm")
    d.text((w / 2, 880), "La Nuit", font=font(190, "Didot.ttc"), fill=(244, 234, 208), anchor="mm")
    d.text((w / 2, 1050), "des merles", font=font(150, "Didot.ttc"), fill=(244, 234, 208), anchor="mm")
    d.text((w / 2, 1200), "à partir du 4 novembre", font=font(50, "GillSans.ttc"), fill=(236, 200, 120), anchor="mm")
    save_lit(save, "show_0", im)
    im, d = drawn((w, h), (226, 206, 160))
    for k in range(18):
        a0 = k * 20
        d.pieslice([-300, -100, w + 300, h - 60], a0, a0 + 10, fill=(196, 46, 34))
    d.ellipse([174, 300, 594, 720], fill=(238, 222, 184), outline=(40, 24, 20), width=10)
    d.polygon([(384, 330), (560, 640), (208, 640)], fill=(30, 74, 120))
    for a in range(5):
        d.ellipse([260 + 55 * a, 560, 300 + 55 * a, 600], fill=(236, 178, 40))
    d.rectangle([0, 820, w, h], fill=(34, 22, 24))
    d.text((w / 2, 930), "CIRQUE", font=font(170, "Rockwell.ttc"), fill=(238, 214, 150), anchor="mm")
    d.text((w / 2, 1080), "PIVOINE", font=font(150, "Rockwell.ttc"), fill=(214, 52, 38), anchor="mm")
    d.text((w / 2, 1205), "Porte des Lilas, tous les soirs", font=font(46, "GillSans.ttc"), fill=(238, 224, 196), anchor="mm")
    save_lit(save, "show_1", im)
    color = np.zeros((h, w, 3)) + np.array([0.62, 0.58, 0.48])
    for k in range(60):
        cx, cy, s = rng.uniform(0, w), rng.uniform(120, 860), rng.uniform(40, 150)
        m = np.exp(-(((x - cx) / s) ** 2 + ((y - cy) / (0.5 * s)) ** 2))[..., None]
        color = color * (1 - m) + np.array(((0.70, 0.30, 0.05), (0.60, 0.44, 0.10), (0.16, 0.24, 0.10), (0.30, 0.44, 0.62), (0.50, 0.12, 0.05))[rng.integers(5)]) * m
    im = picture(color)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 900, w, h], fill=(238, 234, 224))
    d.text((40, 980), "Lumières d'automne", font=font(78, "Baskerville.ttc"), fill=(36, 34, 32), anchor="lm")
    d.text((40, 1075), "Dessins et aquarelles", font=font(52, "GillSans.ttc"), fill=(80, 74, 68), anchor="lm")
    d.text((40, 1190), "Musée du Vieux Pont", font=font(52, "GillSans.ttc"), fill=(176, 60, 30), anchor="lm")
    save_lit(save, "show_2", im)
    # The scent.
    fall = np.exp(-(((x - 384) / 330) ** 2 + ((y - 560) / 480) ** 2))[..., None]
    im = picture(np.array([0.09, 0.02, 0.035]) + np.array([0.62, 0.24, 0.12]) * fall)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([254, 460, 514, 880], 26, fill=(226, 160, 96), outline=(250, 226, 190), width=6)
    d.rectangle([330, 380, 438, 462], fill=(38, 30, 32))
    d.rectangle([286, 620, 482, 740], fill=(248, 240, 226))
    d.text((384, 680), "sorbier", font=font(58, "Didot.ttc"), fill=(50, 30, 30), anchor="mm")
    d.text((384, 170), "SORBIER", font=font(140, "Didot.ttc"), fill=(250, 236, 220), anchor="mm")
    d.text((384, 1080), "l'hiver sera doux", font=font(70, "SnellRoundhand.ttc"), fill=(250, 226, 200), anchor="mm")
    save_lit(save, "advert", im)


def magazines(save):
    """The front of a newspaper stand: rows of covers."""
    rng = np.random.default_rng(112)
    w, h = 1024, 768
    im, d = drawn((w, h), (24, 26, 26))
    names = ("LE SOIR", "JARDIN", "Vélo", "MARÉE", "Cuisine", "L'ÉCHO", "Trains", "PLUIE", "MODE 12", "Astres")
    for row in range(5):
        for col in range(11):
            x, y = 6 + col * 93 + rng.integers(-3, 3), 8 + row * 152
            tint = lambda: tuple(int(v) for v in rng.integers(40, 230) * (0.45 + 0.55 * rng.random(3)))
            back = tint()
            d.rectangle([x, y, x + 84, y + 138], fill=back)
            d.ellipse([x + 16, y + 44, x + 68, y + 112], fill=tint())
            d.rectangle([x, y, x + 84, y + 30], fill=tint())
            d.text((x + 42, y + 15), names[rng.integers(len(names))], font=font(19, "Arial Bold.ttf"), fill=(250, 250, 246) if sum(back) < 420 else (20, 20, 24), anchor="mm")
            for k in range(2):
                d.line([(x + 8, y + 120 + 8 * k), (x + rng.integers(40, 78), y + 120 + 8 * k)], fill=(240, 240, 236), width=3)
    save_lit(save, "magazines", im)


# --- Cloth, the ground and trees


def weave(save):
    """Cloth in a light gray that takes any color."""
    rng, n = np.random.default_rng(113), 1024
    y, x = np.mgrid[0:n, 0:n] / n
    threads = 0.5 + 0.25 * np.sin(x * 2 * np.pi * 256) + 0.25 * np.sin(y * 2 * np.pi * 256)
    save("weave", picture(np.repeat((0.80 * (0.94 + 0.10 * threads + 0.06 * waves(rng, (n, n), 3, 5)))[..., None], 3, 2)), "bc7", True)
    save("weave_normal", normals(0.00012 * threads, n / 0.8), "bc5", False)


def setts(save):
    """Cubes of granite, laid in arcs. The picture shows 2.4 m."""
    rng, n, meters = np.random.default_rng(114), 2048, 2.4
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * meters
    arc, size = 0.8, 0.10
    column = np.floor(x / arc).astype(int)
    u = (x / arc) % 1.0 * 2 - 1
    v = y + 0.26 * u**2
    row = np.floor(v / size).astype(int) % round(meters / size)
    # Lengths along an arc grow to its sides, where it runs down.
    along = arc / 2 * (u + 0.25 * u * np.abs(u))
    k = np.floor(along / size + 0.5 * (row % 2) + 20).astype(int)
    q = (along / size + 0.5 * (row % 2)) % 1.0
    own = lambda a, b: (np.sin((row * 12.9898 + k * 78.233 + column * 37.719) * a) * b) % 1.0
    wobble = 0.006 * waves(rng, (n, n), 40, 3)
    down = np.abs((v / size + 0.5) % 1.0 - 0.5) * size + wobble
    side = np.abs((q + 0.5) % 1.0 - 0.5) * size + wobble
    near = np.minimum(np.minimum(down, side), (1 - np.abs(u)) * arc / 2 + 0.004)
    dome = np.clip(near / 0.016, 0, 1)
    dome = 1 - (1 - dome) ** 2
    grit = waves(rng, (n, n), 500, 2)
    shade = own(1.0, 43758.5)
    color = np.array([0.150, 0.142, 0.132]) * (0.72 + 0.62 * shade + 0.09 * grit)[..., None] * (1 + np.array([0.10, 0.0, -0.10]) * (own(1.7, 9631.1)[..., None] - 0.5))
    sand = np.array([0.075, 0.062, 0.047]) * (1 + 0.2 * grit + 0.2 * waves(rng, (n, n), 6, 4))[..., None]
    m = np.clip(near / 0.007 - 0.4, 0, 1)[..., None]
    color = (color * m + sand * (1 - m)) * (1 + 0.10 * waves(rng, (n, n), 2, 4))[..., None]
    save("setts", picture(color), "bc7", True)
    save("setts_normal", normals(0.009 * dome + 0.0008 * grit * dome + 0.004 * (shade - 0.5) * dome, n / meters), "bc5", False)


def road_paint(save):
    """White paint on asphalt that tires have worn."""
    rng, n = np.random.default_rng(115), 1024
    a = scan("asphalt_04").mean(2)
    a = a / a.mean()
    a = np.asarray(Image.fromarray(np.tile(a, (1, 1))).resize((n, n), Image.LANCZOS))
    left = np.clip(1.25 + 0.8 * waves(rng, (n, n), 5, 5) + 0.7 * waves(rng, (n, n), 160, 2) - 0.8 * np.clip(a - 1, -1, 1), 0, 1)[..., None]
    save("road_paint", picture(np.array([0.46, 0.45, 0.43]) * left * (0.9 + 0.1 * a[..., None]) + np.array([0.075, 0.074, 0.076]) * a[..., None] * (1 - left)), "bc7", True)


def iron_covers(save):
    """The lid of a sewer with small squares, and the iron that lies around a tree."""
    n = 512
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    r = np.hypot(x, y)
    rng = np.random.default_rng(116)
    bump = ((np.abs((x * 9) % 1 - 0.5) < 0.32) & (np.abs((y * 9) % 1 - 0.5) < 0.32) & (r < 0.80)).astype(np.float32)
    bump = np.maximum(bump, ((r > 0.88) & (r < 0.95)).astype(np.float32))
    bump[(np.abs(y) < 0.10) & (np.abs(x) < 0.40)] = 0.8
    soft = ndimage.gaussian_filter(bump, 1.5)
    rust = waves(rng, (n, n), 5, 5)[..., None]
    color = np.array([0.060, 0.056, 0.052]) * (0.6 + 0.7 * soft)[..., None] * (1 + 0.2 * rust) + np.array([0.05, 0.018, 0.006]) * np.clip(rust - 0.3, 0, 1)
    save("manhole", picture(color), "bc7", True)
    save("manhole_normal", normals(0.004 * soft, n / 0.64), "bc5", False)
    a = np.arctan2(y, x) / (2 * np.pi)
    far = np.maximum(np.abs(x), np.abs(y))
    slot = (np.abs((r * 9) % 1 - 0.5) < 0.24) & (np.abs((a * 24) % 1 - 0.5) < 0.42) & (r > 0.36) & (far < 0.92)
    open_ = ndimage.gaussian_filter(slot.astype(np.float32), 1.2)
    save("grate", picture((np.array([0.050, 0.046, 0.042]) * (1 + 0.2 * rust)) * (1 - 0.93 * open_)[..., None]), "bc7", True)
    save("grate_normal", normals(-0.012 * open_, n / 1.4), "bc5", False)


def plane_bark(save):
    """Bark that comes off in plates: pale yellow below, olive and gray above."""
    rng, n = np.random.default_rng(117), 1024
    a = waves(rng, (n, n), (7, 11), 4)
    b = waves(rng, (n, n), (9, 13), 4)
    color = np.zeros((n, n, 3)) + np.array([0.23, 0.215, 0.165])
    for field, level, tint in ((a, 0.15, (0.36, 0.33, 0.22)), (b, 0.45, (0.135, 0.125, 0.095)), (a + b, 1.3, (0.44, 0.41, 0.30))):
        m = np.clip((field - level) * 18, 0, 1)[..., None]
        color = color * (1 - m) + np.array(tint) * m
    save("plane_bark", picture(color * (1 + 0.10 * waves(rng, (n, n), 90, 3))[..., None]), "bc7", True)


ALL = (ashlar, washed, louvre, rollers, show_windows, shop_signs, shows, magazines, weave, setts, road_paint, iron_covers, plane_bark, leaves)
