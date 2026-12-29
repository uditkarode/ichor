# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "pillow", "numpy", "scipy"]
# ///
"""Makes the materials that rooms and models of games are built with, in assets/materials.

Run it with: uv run tools/materials.py [NAME ...]
Each material has up to three pictures: NAME.dds has its color, NAME_normal.dds how it bends light, and NAME_shine.dds how
rough it is, in green, and how much of it is metal, in blue. pkg/scene/finish.blood has the meters that a picture is wide,
and its mean color. Wood has its grain from top to bottom.
Most of them come from scans of Poly Haven, which are CC0 and are downloaded to assets/cache/materials. The others are made
here. All of them can be put side by side without a seam.
"""
import pathlib
import sys
import urllib.request

import numpy as np
from PIL import Image

from pack import put, to_dds

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "assets/cache/materials"
OUT = ROOT / "assets/materials"

# From a scan: its name, the mean share of light that it reflects, how much of the scan's variation of color stays, the mean of
# its roughness and how much that varies, how deep its relief is, and whether its grain lies from side to side.
SCANS = {
    "oak": ("oak_veneer_01", (0.400, 0.255, 0.135), 0.9, (0.42, 0.6), 1.0, False),
    "oak_floor": ("laminate_floor_03", (0.340, 0.205, 0.105), 1.0, (0.38, 0.8), 1.0, False),
    "walnut": ("walnut_veneer", (0.150, 0.082, 0.046), 1.0, (0.40, 0.6), 1.0, False),
    "walnut_floor": ("wood_floor", (0.130, 0.072, 0.040), 1.0, (0.36, 0.8), 1.0, False),
    "pine": ("coated_pine", (0.560, 0.360, 0.170), 0.6, (0.45, 0.8), 0.8, True),
    "pine_floor": ("hinoki_planks", (0.500, 0.340, 0.185), 0.9, (0.45, 0.8), 0.7, True),
    "plaster": ("painted_plaster_wall", (0.760, 0.735, 0.690), 0.45, (0.88, 0.5), 0.9, False),
    "brick": ("red_brick", (0.270, 0.115, 0.068), 1.0, (0.88, 1.0), 1.0, False),
    "concrete": ("concrete_wall_008", (0.370, 0.355, 0.330), 0.9, (0.82, 1.0), 1.0, False),
    "tiles": ("long_white_tiles", (0.680, 0.660, 0.610), 1.0, (0.22, 1.0), 1.0, False),
    "tiles_floor": ("floor_tiles_06", (0.280, 0.250, 0.225), 1.0, (0.35, 1.0), 1.0, False),
    "leather": ("brown_leather", (0.130, 0.052, 0.026), 1.0, (0.45, 1.0), 1.0, False),
    "cloth": ("rough_linen", (0.430, 0.400, 0.350), 0.8, (0.95, 0.5), 1.0, False),
    "paint": ("beige_wall_001", (0.790, 0.775, 0.735), 1.0, (0.72, 1.0), 1.0, False),
}
# Those that are less than a meter wide, for which 2048 pixels are enough. The others have 4096.
SMALL = {"pine", "leather", "cloth"}
# Those of which only the shade is taken, and the color goes with it, as dark wood is more red than light wood.
FADED = {"pine"}
# Where the picture of a scan's color has another name.
COLOR = {"brown_leather": "albedo"}


def scan(name, kind, size):
    """A scan of 2048 or 4096 pixels as an array from 0 to 1: `diff` is its color as light, `nor_gl` its normals, `rough` its roughness."""
    detail = f"{size // 1024}k"
    path = CACHE / name / f"{name}_{COLOR.get(name, kind) if kind == 'diff' else kind}_{detail}.jpg"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        q = urllib.request.Request(f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/{detail}/{name}/{path.name}", headers={"User-Agent": "scene-builder"})
        with urllib.request.urlopen(q, timeout=120) as r:
            put(path, r.read())
    a = np.asarray(Image.open(path).convert("L" if kind == "rough" else "RGB").resize((size, size), Image.LANCZOS)).astype(np.float32) / 255.0
    return a ** 2.2 if kind == "diff" else a


def upright(a, vectors=False):
    """A picture whose grain lies, turned so that it stands."""
    a = np.rot90(a).copy()
    if vectors:
        a = np.dstack([1.0 - a[..., 1], a[..., 0], a[..., 2]])
    return a


def bytes_of(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def save(name, color=None, normal=None, rough=None, metal=0.0):
    if color is not None:
        to_dds(bytes_of(np.clip(color, 0, 1) ** (1 / 2.2)), OUT / f"{name}.dds", "bc7", True)
    if normal is not None:
        to_dds(bytes_of(normal), OUT / f"{name}_normal.dds", "bc5", False)
    if rough is not None:
        to_dds(bytes_of(np.dstack([np.ones_like(rough), rough, np.full_like(rough, metal)])), OUT / f"{name}_shine.dds", "bc7", False)


def from_scan(name):
    source, mean, varies, (shine, shine_varies), relief, lies = SCANS[name]
    size = 2048 if name in SMALL else 4096
    color, normal, rough = (scan(source, kind, size) for kind in ("diff", "nor_gl", "rough"))
    if lies:
        color, normal, rough = upright(color), upright(normal, True), upright(rough)
    if name in FADED:
        color = np.maximum(color @ (0.2126, 0.7152, 0.0722), 1e-3)[..., None] ** (0.8, 1.0, 1.3)
    color = np.asarray(mean) * (1 + (color / color.reshape(-1, 3).mean(0, dtype=np.float64) - 1) * varies)
    xy = (normal[..., :2] * 2 - 1) * relief
    normal = np.dstack([xy * 0.5 + 0.5, np.ones(xy.shape[:2])])
    save(name, color, normal, np.clip(shine + (rough - rough.mean()) * shine_varies, 0.06, 1.0))


def grain(rng, n, long, short, tall=1.0):
    """Noise without a seam, around 0 with a spread of 1. Its spots are from `short` to `long` pixels wide, and `tall` times as
    high as they are wide."""
    y, x = np.fft.fftfreq(n)[:, None] * tall, np.fft.rfftfreq(n)[None]
    f = np.hypot(x, y)
    keep = np.where((f > 0) & (f >= 1 / long) & (f <= 1 / short), 1 / np.maximum(f, 1e-9), 0)
    a = np.fft.irfft2(np.fft.rfft2(rng.standard_normal((n, n))) * keep, s=(n, n))
    return (a / a.std()).astype(np.float32)


def slopes(height, wide):
    """The normals of a height in meters over a square that is `wide` meters wide."""
    per = height.shape[0] / wide
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5 * per
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5 * per
    n = np.dstack([-dx, dy, np.ones_like(dx)])
    return n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5


def steel():
    """Fine lines from top to bottom, and marks that hands left."""
    rng = np.random.default_rng(1)
    lines, marks = grain(rng, 1024, 24, 2, 60), grain(rng, 1024, 400, 40)
    save("steel", normal=slopes(4e-7 * lines, 0.3), rough=0.30 + 0.05 * lines + 0.04 * marks, metal=1.0)


def brass():
    """Polished once, and dull where it was touched."""
    rng = np.random.default_rng(2)
    marks, scratches = grain(rng, 1024, 500, 12), grain(rng, 1024, 12, 2, 8)
    save("brass", normal=slopes(1.5e-6 * grain(rng, 1024, 200, 30) + 1e-7 * scratches, 0.3), rough=0.22 + 0.06 * marks + 0.02 * scratches, metal=1.0)


def iron():
    """Cast in sand, and painted black."""
    rng = np.random.default_rng(3)
    lumps = grain(rng, 1024, 30, 5)
    save("iron", normal=slopes(3e-5 * lumps + 6e-5 * grain(rng, 1024, 200, 60), 0.3), rough=0.48 + 0.05 * lumps)


def paper():
    rng = np.random.default_rng(4)
    save("paper", normal=slopes(4e-6 * grain(rng, 1024, 20, 3), 0.2))


def plastic():
    """The fine grain that molds give to it."""
    rng = np.random.default_rng(5)
    save("plastic", normal=slopes(3e-6 * grain(rng, 1024, 12, 4), 0.15), rough=0.42 + 0.03 * grain(rng, 1024, 300, 20))


def rubber():
    rng = np.random.default_rng(6)
    save("rubber", normal=slopes(6e-6 * grain(rng, 1024, 16, 3), 0.15), rough=0.80 + 0.05 * grain(rng, 1024, 300, 20))


MADE = {f.__name__: f for f in (steel, brass, iron, paper, plastic, rubber)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    names = sys.argv[1:] or [*SCANS, *MADE]
    if unknown := [n for n in names if n not in SCANS and n not in MADE]:
        raise SystemExit(f"there is no material called {', '.join(unknown)}, only {', '.join([*SCANS, *MADE])}")
    for name in names:
        if name in SCANS:
            from_scan(name)
        else:
            MADE[name]()
        print(name, flush=True)


if __name__ == "__main__":
    main()
