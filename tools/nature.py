# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "pillow", "numpy"]
# ///
"""Makes the pictures of open ground and of bark, in assets/nature.

Run it with: uv run tools/nature.py [NAME ...]
Each one becomes NAME.dds, with its color and in alpha how high each place of it is, and NAME_relief.dds, with how it bends light in
red and green and how rough it is in blue. pkg/scene/land.blood has how many meters wide they are.
They come from scans of Poly Haven, which are CC0 and are downloaded to assets/cache/nature.
"""
import pathlib
import sys
import urllib.request

import numpy as np
from PIL import Image

from pack import put, to_dds

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "assets/cache/nature"
OUT = ROOT / "assets/nature"

# From a scan: its name, the mean share of light that it reflects, how much of the scan's variation of color stays, and the mean of
# its roughness.
SCANS = {
    "grass": ("leafy_grass", (0.082, 0.098, 0.034), 0.9, 0.92),
    "soil": ("dirt_floor", (0.125, 0.088, 0.056), 1.0, 0.95),
    "rock": ("rock_face", (0.215, 0.195, 0.168), 1.0, 0.82),
    "sand": ("coast_sand_01", (0.430, 0.345, 0.235), 0.7, 0.93),
    "snow": ("snow_02", (0.800, 0.830, 0.880), 0.6, 0.70),
    "gravel": ("gravel_ground_01", (0.260, 0.230, 0.190), 1.0, 0.90),
    "forest": ("forrest_ground_01", (0.105, 0.078, 0.043), 1.0, 0.95),
    "pebbles": ("ganges_river_pebbles", (0.240, 0.215, 0.180), 1.0, 0.75),
    "bark": ("bark_willow", (0.150, 0.118, 0.086), 1.0, 0.92),
    "pine_bark": ("pine_bark", (0.170, 0.105, 0.068), 1.0, 0.90),
}


def scan(name, kind):
    """A scan as an array from 0 to 1: `diff` is its color as light, `nor_gl` its normals, `rough` its roughness, `disp` its height."""
    path = CACHE / name / f"{name}_{kind}_2k.{'png' if kind == 'disp' else 'jpg'}"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        end = path.suffix[1:]
        q = urllib.request.Request(f"https://dl.polyhaven.org/file/ph-assets/Textures/{end}/2k/{name}/{path.name}", headers={"User-Agent": "scene-builder"})
        with urllib.request.urlopen(q, timeout=120) as r:
            put(path, r.read())
    img = Image.open(path)
    if kind == "disp":
        a = np.asarray(img.convert("F") if img.mode.startswith("I") else img.convert("L").convert("F")).astype(np.float32)
        low, high = np.percentile(a, (1, 99))
        return np.clip((a - low) / max(high - low, 1e-6), 0, 1)
    a = np.asarray(img.convert("L" if kind == "rough" else "RGB").resize((2048, 2048), Image.LANCZOS)).astype(np.float32) / 255.0
    return a**2.2 if kind == "diff" else a


def bytes_of(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def make(name):
    source, mean, varies, shine = SCANS[name]
    color, normal, rough, height = (scan(source, k) for k in ("diff", "nor_gl", "rough", "disp"))
    # Large spots of light and dark show how often a picture repeats, so only what is smaller than a quarter of it stays.
    broad = np.asarray(bytes_of(color ** (1 / 2.2)).resize((8, 8), Image.BOX).resize((2048, 2048), Image.BICUBIC)).astype(np.float32) / 255.0
    color = color / np.maximum(broad**2.2, 1e-3) * color.reshape(-1, 3).mean(0) * 0.7 + color * 0.3
    color = np.asarray(mean) * np.maximum(1 + (color / color.reshape(-1, 3).mean(0) - 1) * varies, 0.02)
    if height.shape != (2048, 2048):
        height = np.asarray(Image.fromarray(height).resize((2048, 2048), Image.BILINEAR))
    img = bytes_of(np.dstack([np.clip(color, 0, 1) ** (1 / 2.2), height]))
    to_dds(img, OUT / f"{name}.dds", "bc7", True)
    to_dds(bytes_of(np.dstack([normal[..., :2], np.clip(shine + rough - rough.mean(), 0.05, 1.0)])), OUT / f"{name}_relief.dds", "bc7", False)
    print(name, flush=True)


def main():
    if unknown := [n for n in sys.argv[1:] if n not in SCANS]:
        raise SystemExit(f"there is no material called {', '.join(unknown)}, only {', '.join(SCANS)}")
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or SCANS:
        make(name)


if __name__ == "__main__":
    main()
