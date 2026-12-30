# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "pillow", "numpy", "scipy"]
# ///
"""Makes the threads, stitches, pile and grain that clothes have up close, in assets/fabrics.

Run it with: uv run tools/fabrics.py [NAME ...]
Each fabric of shaders/core/fabrics.h gets two pictures of the same small square, which repeats without a seam. Its warp, or its
columns of stitches, run from top to bottom.
NAME_lean.dds: how far the surface leans across the warp in red, and along it in green.
NAME_look.dds: in red the share of light that is reflected there over the mean, in green how much of what is seen is warp, in blue
the square of the slope, and in alpha the height.
All are shares of numbers that the tool writes into shaders/core/threads.h.
They come from scans of real cloth of known size, which are CC0 and are downloaded to assets/cache/fabrics: those of colormass at
Poly Haven, and the leather of ambientCG. No good scan is there of nylon taffeta, of plain silk and of ribs. The first two are drawn from the
counts of their threads, and ribs are the stitches of a scan in folds.
"""
import io
import pathlib
import re
import sys
import urllib.request
import zipfile

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

from pack import put, to_dds

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "assets/cache/fabrics"
OUT = ROOT / "assets/fabrics"
SHADER = ROOT / "shaders/core/threads.h"
SIDE = 1280
Image.MAX_IMAGE_PIXELS = None

# From a scan: its name, the millimeters that it is wide, how wide the square is that is cut out of it, how far apart its threads or
# stitches are, how many quarters it is turned for its warp to stand, how much larger it is made, how much deeper its relief is made, and
# the share of what is seen that is warp. Scans show soft yarn flatter than it is, since light goes on inside of it: with these numbers the
# relief is about half as deep as the yarn is thick.
SCANS = {
    "cotton": ("stretch_poplin", 291.02, 45.0, 0.47, 0, 1.0, 1.9, 0.62),
    "twill": ("terlenka", 265.71, 45.0, 0.55, 0, 1.0, 1.7, 0.67),
    # The denim of jeans has about 60 threads of warp and 40 of weft to an inch, and the scan has 79 and 56.
    "denim": ("denim_fabric_05", 270.15, 50.0, 0.70, 0, 1.3, 1.3, 0.85),
    "jersey": ("cotton_jersey", 263.60, 45.0, 0.70, 1, 1.0, 1.8, 0.8),
    "rib": ("jogging_melange", 273.47, 48.0, 0.92, 0, 1.0, 1.5, 0.8),
    # A sweater of machines with seven needles to an inch has about 4.5 stitches to a centimeter, and the scan has 5.2.
    "knit": ("knitted_fleece", 266.36, 45.0, 1.75, 0, 1.2, 1.5, 0.75),
    "fleece": ("polar_fleece", 273.29, 85.0, 0.0, 0, 1.0, 2.0, 0.5),
    "wool": ("caban", 273.99, 75.0, 0.0, 1, 1.0, 1.5, 0.5),
    "corduroy": ("ribbed_corduroy", 266.40, 60.0, 2.35, 0, 1.0, 1.5, 0.5),
    "satin": ("crepe_satin", 263.20, 40.0, 0.50, 0, 1.0, 1.0, 0.92),
    "linen": ("rough_linen", 270.71, 60.0, 0.55, 0, 1.0, 1.8, 0.5),
    "leather": ("Leather030", 450.0, 100.0, 0.0, 0, 1.0, 0.7, 0.5),
}
# Fabrics whose pile hides the warp and the weft.
PILE = {"fleece", "wool", "corduroy"}
# Fabrics whose weft is not dyed, and the share of light that this gives back.
UNDYED = {"denim": 0.45}


def fetch(path, url):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "scene-builder"}), timeout=600) as r:
            put(path, r.read())
    return path


def scan(name):
    """The slopes to the right and down, and the color as light, of a scan of about 8192 pixels."""
    if name.startswith("Leather"):
        with zipfile.ZipFile(fetch(CACHE / f"{name}.zip", f"https://ambientcg.com/get?file={name}_8K-JPG.zip")) as z:
            normal, color = (Image.open(io.BytesIO(z.read(f"{name}_8K-JPG_{k}.jpg"))) for k in ("NormalGL", "Color"))
            normal.load(), color.load()
    else:
        normal, color = (Image.open(fetch(CACHE / f"{name}_{k}_8k.jpg", f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/8k/{name}/{name}_{k}_8k.jpg")) for k in ("nor_gl", "diff"))
    n = np.asarray(normal.convert("RGB"), np.float32) / 127.5 - 1.0
    z = np.maximum(n[..., 2], 0.25)
    # Right and down are the ways of the rows and columns, and green points up.
    lean = np.dstack([n[..., 0] / z, -n[..., 1] / z])
    return lean, (np.asarray(color.convert("RGB"), np.float32) / 255.0) ** 2.2


def match(a, b):
    """Where in `b` the smaller picture `a` fits best, and how well, from -1 to 1. Both have two channels."""
    size = b.shape[:2]
    top = sum(np.fft.irfft2(np.fft.rfft2(b[..., c]) * np.conj(np.fft.rfft2(a[..., c], size)), size) for c in range(2))
    ones = np.conj(np.fft.rfft2(np.ones(a.shape[:2], np.float32), size))
    power = np.fft.irfft2(np.fft.rfft2((b**2).sum(2)) * ones, size)
    score = (top / np.sqrt(np.maximum(power, 1e-9) * (a**2).sum()))[: size[0] - a.shape[0] + 1, : size[1] - a.shape[1] + 1]
    y, x = np.unravel_index(np.argmax(score), score.shape)
    return x, y, score[y, x]


def cut(lean, color, n, apart):
    """A square of about `n` pixels whose opposite sides fit, as pictures of `SIDE` pixels. Its sides follow the threads, which are `apart`
    pixels apart, or 0 where there are none."""
    h, w = lean.shape[:2]
    rng = np.random.default_rng(1)
    reach = int(1.6 * apart) if apart else 0
    band, over = max(int(3 * apart), 48), 0.05 if apart else 0.16
    best = None
    if apart:
        for _ in range(60):
            x, y = rng.integers(reach + 8, w - int(n * (1 + over)) - reach - band - 8), rng.integers(reach + 8, h - int(n * (1 + over)) - reach - band - 8)
            right = match(lean[y : y + n : 2, x : x + band : 2], lean[y - reach : y + n + reach : 2, x + n - reach : x + n + band + reach : 2])
            down = match(lean[y : y + band : 2, x : x + n : 2], lean[y + n - reach : y + n + band + reach : 2, x - reach : x + n + reach : 2])
            fit = min(right[2], down[2])
            if best is None or fit > best[0]:
                best = fit, x, y, (n - reach + 2 * right[0], 2 * right[1] - reach), (2 * down[0] - reach, n - reach + 2 * down[1])
    else:
        best = 0.0, reach + 64, reach + 64, (n, 0), (0, n)
    fit, x0, y0, (ax, ay), (bx, by) = best

    # What is left between the sides changes slowly along them, as threads are not straight.
    knots, side = np.linspace(0, 1, 25), max(int(2.2 * apart), 32)
    off = np.zeros((2, len(knots), 2))
    if apart:
        near = int(0.45 * apart) + 2
        for i, k in enumerate(knots):
            for s, (sx, sy, tx, ty) in enumerate([(bx * k, by * k, ax, ay), (ax * k, ay * k, bx, by)]):
                x, y = int(x0 + sx) - side // 2, int(y0 + sy) - side // 2
                x, y = max(x, near), max(y, near)
                a = lean[y : y + side, x : x + side]
                u, v = int(round(x + tx)), int(round(y + ty))
                m = match(a, lean[v - near : v + side + near, u - near : u + side + near])
                off[s, i] = m[0] - near + (u - x - tx), m[1] - near + (v - y - ty)
        off = np.dstack([gaussian_filter(off[..., c], (0, 1.0), mode="nearest") for c in range(2)])
        # The corners belong to both sides.
        off *= np.minimum(1, np.minimum(knots, 1 - knots) * 12)[None, :, None]

    m = int(SIDE * (1 + over))
    v, u = np.mgrid[0:m, 0:m].astype(np.float32) / SIDE
    along = [[np.interp(t % 1.0, knots, off[s, :, c]) for c in range(2)] for s, t in ((0, np.arange(m) / SIDE), (1, np.arange(m) / SIDE))]
    px = x0 + u * ax + v * bx + u * along[0][0][:, None] + v * along[1][0][None, :]
    py = y0 + u * ay + v * by + u * along[0][1][:, None] + v * along[1][1][None, :]
    x1, y1 = int(px.min()) - 4, int(py.min()) - 4
    x2, y2 = int(px.max()) + 5, int(py.max()) + 5
    blur = 0.35 * n / SIDE
    fine = [gaussian_filter(p[max(y1, 0) : y2, max(x1, 0) : x2, c], blur) for p in (lean, color) for c in range(p.shape[2])]
    all_ = np.dstack([map_coordinates(p, [py - max(y1, 0), px - max(x1, 0)], order=1, mode="nearest") for p in fine])

    # Where the sides overlap, one goes over into the other.
    lap = m - SIDE
    t = np.clip(np.arange(SIDE) / lap, 0, 1)
    t = t * t * (3 - 2 * t)
    mean = all_.mean((0, 1))
    all_ -= mean
    for axis in (0, 1):
        keep = t[:, None, None] if axis == 0 else t[None, :, None]
        first, last = (all_[:SIDE], all_[SIDE:]) if axis == 0 else (all_[:, :SIDE], all_[:, SIDE:])
        more = np.zeros_like(first)
        if axis == 0:
            more[:lap] = last
        else:
            more[:, :lap] = last
        # Threads that fit are averaged, and what is unlike keeps its spread.
        all_ = first * keep + more * (1 - keep) if apart else first * np.sqrt(keep) + more * np.sqrt(1 - keep)
    all_ += mean
    print(f"  cut at {x0} {y0}, fit {fit:.2f}, sides {ax} {ay} and {bx} {by}")
    return all_[..., :2], np.maximum(all_[..., 2:], 1e-4), np.hypot(ax, ay), np.hypot(bx, by)


def soft(a, wide):
    return gaussian_filter(a, wide, mode="wrap")


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def height_of(lean, texel):
    """The height in meters whose slopes these are, over a square that repeats."""
    y, x = np.fft.fftfreq(SIDE)[:, None] * 2 * np.pi, np.fft.rfftfreq(SIDE)[None] * 2 * np.pi
    k = x * x + y * y
    k[0, 0] = 1
    f = (-1j * x * np.fft.rfft2(-lean[..., 0]) - 1j * y * np.fft.rfft2(-lean[..., 1])) / k
    f[0, 0] = 0
    return np.fft.irfft2(f, (SIDE, SIDE)) * texel


def leans(height, texel):
    return np.dstack([np.roll(height, 1, 1) - np.roll(height, -1, 1), np.roll(height, 1, 0) - np.roll(height, -1, 0)]) / (2 * texel)


def from_scan(name):
    source, across, wide, apart, turns, larger, deeper, warps = SCANS[name]
    lean, color = scan(source)
    per = lean.shape[1] / across
    if turns:
        lean, color = np.rot90(lean, turns), np.rot90(color, turns)
        lean = np.dstack([lean[..., 1], -lean[..., 0]])
    lean, color, a, b = cut(lean, color, int(wide * per), apart * per)
    wide = wide * larger / 1000
    texel, thread = wide / SIDE, apart * larger / 1000 / (wide / SIDE)
    lean = (lean - lean.mean((0, 1))) * deeper
    light = color @ (0.2126, 0.7152, 0.0722)
    # Large spots would show how often the square repeats, and stitches of a mixed yarn are not all as dark.
    shade = light / soft(light, 1.3 * thread if name == "rib" else 0.12 * SIDE)
    if not apart:
        lean = np.dstack([lean[..., c] - soft(lean[..., c], 0.12 * SIDE) for c in range(2)])
        return lean, shade, np.full_like(shade, warps), wide
    if name in PILE:
        return lean, shade, np.full_like(shade, warps), wide
    # White weft, the points where a long thread is held down, or else what is steep along the warp and not across it.
    if name == "denim":
        under = light / soft(light, 1.5 * thread)
    elif name == "satin":
        under = soft((lean**2).sum(2), 0.05 * thread)
    else:
        x, y = (soft(lean[..., c] ** 2, 0.22 * thread) for c in range(2))
        under = y / (x + y + 1e-9)
    order = np.argsort(np.argsort(under, None)).reshape(under.shape) / under.size
    warp = soft(smooth(warps + 0.08, warps - 0.08, order), 0.7)
    if name == "denim":
        # The shader gives the weft its lighter color, so the shade is only what is left without that.
        steps = np.clip((warp * 16).astype(int), 0, 15)
        shade = shade / soft((np.bincount(steps.ravel(), shade.ravel(), 16) / np.maximum(np.bincount(steps.ravel(), minlength=16), 1))[steps], 0.7)
    return lean, shade, warp, wide


def rib():
    """Two columns of stitches that stand out, and two that lie behind them and hardly show, by turns."""
    lean, shade, warp, wide = from_scan("rib")
    texel = wide / SIDE
    # How many columns the scan's square has.
    line = np.abs(np.fft.rfft(lean[..., 0], axis=1)).mean(0)
    columns = 10 + int(np.argmax(line[10:120]))
    pairs = columns // 3
    x = np.arange(SIDE) / SIDE * pairs
    t = x - np.floor(x)
    # Out of three columns two take up 0.76 of the width, and the third is pressed together in between.
    edge = 0.12
    from_ = np.where(t < edge, t / edge * 0.5, np.where(t > 1 - edge, 2.5 + (t - 1 + edge) / edge * 0.5, 0.5 + (t - edge) / (1 - 2 * edge) * 2))
    at = (np.floor(x) * 3 + from_) / columns * SIDE
    yy, xx = np.mgrid[0:SIDE, 0:SIDE].astype(np.float32)
    xx = np.broadcast_to(at, xx.shape)
    take = lambda a: map_coordinates(a, [yy, xx], order=1, mode="wrap")
    height = take(height_of(lean, texel))
    lift = np.sqrt(np.maximum(1 - (2 * t - 1) ** 2, 0.0))
    height = height * (0.35 + 0.65 * lift) + 0.00055 * soft(np.broadcast_to(lift, height.shape), 1.5)
    shade = take(shade) * soft(np.broadcast_to(0.42 + 0.58 * smooth(0.25, 0.8, lift), height.shape), 1.0)
    lean = leans(height, texel)
    return lean, shade, take(warp), wide


def filaments(wide, warps, wefts, thick, seed, cover=(1.0, 1.0), uneven=0.0, strands=0.0):
    """Plain weave of flat yarn without twist. `cover` is how much of their room threads of warp and weft fill, `uneven` how much a thread's width
    and shade change along its way, and `strands` how steep the single filaments are that show on it."""
    rng = np.random.default_rng(seed)
    texel = wide / SIDE
    y, x = np.mgrid[0:SIDE, 0:SIDE] / SIDE
    # No thread is as wide as the next one, or straight.
    wander = lambda n, axis: np.interp(np.arange(SIDE) / SIDE * n, np.arange(n + 1), np.append(d := rng.normal(0, 0.05, n), d[0]))
    x = x * warps + wander(warps, 1)[None] + 0.05 * np.sin(2 * np.pi * (2 * y + 0.3))
    y = y * wefts + wander(wefts, 0)[:, None]
    i, j = np.floor(x).astype(int) % warps, np.floor(y).astype(int) % wefts
    u, v = 2 * (x - np.floor(x)) - 1, 2 * (y - np.floor(y)) - 1
    up = np.where((i + j) % 2 == 0, 1.0, -1.0)
    tones = rng.normal(1, 0.03, warps), rng.normal(1, 0.03, wefts)

    def along(threads, number, axis):
        """Noise that belongs to a thread and changes slowly along it, with a spread of 1."""
        a = gaussian_filter(rng.normal(size=(threads, SIDE)), (0, 0.05 * SIDE), mode="wrap")
        return (a / a.std())[number, np.mgrid[0:SIDE, 0:SIDE][axis]]

    more = [uneven * along(n, k, a) if uneven else 0.0 for n, k, a in ((warps, i, 0), (wefts, j, 1))]
    # A flat yarn is a lens across, and bends over the other one along its way.
    lens = lambda a, full: np.sqrt(np.maximum(1 - 0.92 * np.abs(a / full) ** 3, 0))
    bend = lambda a: np.cos(np.pi / 2 * a)
    warp = thick * (0.5 * up * bend(v) + 0.55 * lens(u, cover[0] * (1 + more[0])))
    weft = thick * (-0.5 * up * bend(u) + 0.55 * lens(v, cover[1] * (1 + more[1])))
    over = warp > weft
    share = soft(over.astype(np.float64), 0.6)
    height = soft(np.maximum(warp, weft), 0.9)
    tone = tones[0][i] * share + tones[1][j] * (1 - share)
    if uneven:
        tone += 0.4 * (more[0] * share + more[1] * (1 - share))
    low = smooth(0.25, 0.75, (height - height.min()) / np.ptp(height))
    lean = leans(height, texel)
    if strands:
        for axis in (0, 1):
            fine = gaussian_filter(rng.normal(size=(SIDE, SIDE)), (12, 0.6) if axis == 0 else (0.6, 12), mode="wrap")
            lean[..., axis] += strands * fine / fine.std() * (share if axis == 0 else 1 - share)
    return lean, tone * (0.72 + 0.28 * low), share, wide


def nylon():
    """Taffeta of yarn that is pressed flat: 46 threads of warp and 36 of weft to a centimeter, as cloth that is sold as 210T has."""
    return filaments(0.0265, 122, 96, 0.00006, 4)


def silk():
    """Habotai as in pkg/scene/measured.blood: 67 threads of warp and 46 of weft to a centimeter, of 6 and 7 grams a kilometer. Reeled silk is
    not as even as spun plastic, most of all in the weft."""
    return filaments(0.0269, 180, 124, 0.00005, 5, cover=(0.95, 0.85), uneven=0.09, strands=0.05)


def save(name):
    lean, shade, warp, wide = {"rib": rib, "nylon": nylon, "silk": silk}.get(name, lambda: from_scan(name))()
    height = height_of(lean, wide / SIDE)
    height -= soft(height, 0.1 * SIDE)
    steepest = float(np.quantile(np.abs(lean), 0.998))
    lean = np.clip(lean, -steepest, steepest)
    lean -= lean.mean((0, 1))
    shade = np.clip(shade / shade.mean(), 0.05, 2.0)
    shade /= shade.mean()
    low, high = np.quantile(height, (0.002, 0.998))
    square = (lean**2).sum(2)
    most = float(np.quantile(square, 0.998))
    # What the mean normal lacks of its length: light over the whole is as strong as on a flat surface.
    facing = float((1 / np.sqrt(1 + square)).mean())
    pic = lambda *a: Image.fromarray((np.clip(np.dstack(a), 0, 1) * 255 + 0.5).astype(np.uint8))
    flat = np.zeros_like(shade)
    to_dds(pic(lean[..., 0] / steepest * 0.5 + 0.5, lean[..., 1] / steepest * 0.5 + 0.5, flat), OUT / f"{name}_lean.dds", "bc5", False)
    to_dds(pic(shade / 2, warp, square / most, (height - low) / (high - low)), OUT / f"{name}_look.dds", "bc7", False)
    grain = name in SCANS and not SCANS[name][3]
    row = [wide, steepest, most, float(np.clip(square / most, 0, 1).mean() * most), high - low, float(warp.mean()), facing, UNDYED.get(name, 0.0)]
    note(name, ", ".join(number(x) for x in row) + f", {str(bool(grain)).lower()}")


def number(x):
    text = np.format_float_positional(x, precision=4, unique=False, fractional=False, trim="-")
    return (text if "." in text else text + ".0") + "f"


def note(name, row):
    """Writes the numbers of a fabric into its line of the shader."""
    text, times = re.subn(rf"(case FABRIC_{name.upper()}: return threads\().*?(\);)", lambda m: m[1] + row + m[2], SHADER.read_text())
    if times != 1:
        sys.exit(f"{SHADER} has no line for {name}")
    SHADER.write_text(text)
    print(f"{name}: {row}", flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or [*SCANS, "nylon", "silk"]:
        save(name)


if __name__ == "__main__":
    main()
