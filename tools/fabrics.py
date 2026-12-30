# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "pillow", "numpy", "scipy"]
# ///
"""Makes the threads, stitches, pile and grain that clothes have up close, in assets/fabrics.

Run it with: uv run tools/fabrics.py [NAME ...]
Each fabric of shaders/core/fabrics.h gets two pictures of the same small square, which repeats without a seam. Its warp, or its
columns of stitches, run from top to bottom.
NAME_lean.dds: how far the surface leans across the warp in red, and along it in green.
NAME_look.dds: in red the share of light that gets to a place of black cloth over the mean, in green how much of what is seen is warp, in blue
the square of the slope, and in alpha the height. In other cloth threads light each other, which the shader adds.
All are shares of numbers that the tool writes into shaders/core/threads.h.
Most come from scans of real cloth of known size, which are CC0 and are downloaded to assets/cache/fabrics: those of colormass at
Poly Haven, and the leather of ambientCG. Denim, jersey, knits, nylon and silk are drawn thread by thread from the counts of their threads, as the
scans show them without the shape of single yarns or are of other counts, and so are ribs. Wool is drawn by its locks of hairs, which are finer than a scan shows.
"""
import io
import pathlib
import re
import sys
import urllib.request
import zipfile

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, map_coordinates

from pack import put, to_dds

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "assets/cache/fabrics"
OUT = ROOT / "assets/fabrics"
SHADER = ROOT / "shaders/core/threads.h"
SIDE = 1280
Image.MAX_IMAGE_PIXELS = None

# From a scan: where it comes from, its name and its thousands of pixels, the millimeters that it is wide, how wide the square is that is cut out of it, how far apart its threads or
# stitches are, how many quarters it is turned for its warp to stand, how much larger it is made, how much deeper its relief is made, and
# the share of what is seen that is warp and what tells it from weft: "slopes" that are steep along the warp are weft, a long warp is "held" down
# at points that are steep all around, and "pile" hides both. Scans show soft yarn flatter than it is, since light goes on inside of it: with
# these numbers the relief is about half as deep as the yarn is thick. The ribs of corduroy are so large that light from the side shows them as steep as they are.
SCANS = {
    "cotton": ("haven", "stretch_poplin", 8, 291.02, 45.0, 0.47, 0, 1.0, 1.9, 0.62, "slopes"),
    "twill": ("haven", "terlenka", 8, 265.71, 45.0, 0.55, 0, 1.0, 1.7, 0.67, "slopes"),
    "fleece": ("haven", "polar_fleece", 4, 273.29, 85.0, 0.0, 0, 1.0, 2.0, 0.5, "pile"),
    "corduroy": ("haven", "ribbed_corduroy", 8, 266.40, 60.0, 2.35, 0, 1.0, 1.0, 0.5, "pile"),
    "satin": ("haven", "crepe_satin", 8, 263.20, 40.0, 0.50, 0, 1.0, 1.0, 0.92, "held"),
    "linen": ("haven", "rough_linen", 8, 270.71, 60.0, 0.55, 0, 1.0, 1.8, 0.5, "slopes"),
    "leather": ("ambient", "Leather030", 2, 450.0, 300.0, 0.0, 0, 0.3, 0.65, 0.5, "pile"),
}
# Fabrics whose weft is not dyed, and the share of light that this gives back.
UNDYED = {"denim": 0.8}
# How much the light of dark cloth spreads around its mean over 2 millimeters, since yarn is thicker here and thinner there. Photos of a T-shirt in olive from 0.1, 0.7 and
# 1 meter away have 2.4, 2.7 and 2.3 % for waves of 2.5 to 5 millimeters and 1.9 % for those of 5 to 10, without the noise of the camera. The contrast of the photo is taken out. A photo
# of a yellow cotton with thick warps has 0.7 % for waves of 6 to 12 threads, half of which the scan of ours has too, and its threads light up 0.57 of their shade.
UNEVEN = {"jersey": 0.019, "cotton": 0.014}


def fetch(path, url):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "scene-builder"}), timeout=600) as r:
            put(path, r.read())
    return path


def scan(source, name, k):
    """The slopes to the right and down, and the color as light, of a scan of about `k` times 1024 pixels."""
    if source == "ambient":
        with zipfile.ZipFile(fetch(CACHE / f"{name}_{k}K.zip", f"https://ambientcg.com/get?file={name}_{k}K-JPG.zip")) as z:
            normal, color = (Image.open(io.BytesIO(z.read(f"{name}_{k}K-JPG_{what}.jpg"))) for what in ("NormalGL", "Color"))
            normal.load(), color.load()
    else:
        normal, color = (Image.open(fetch(CACHE / f"{name}_{what}_{k}k.jpg", f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/{k}k/{name}/{name}_{what}_{k}k.jpg")) for what in ("nor_gl", "diff"))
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


def shade_of(color):
    """How much light gets to each place, over the mean around it, from the colors of a scan. Threads light each other, so that a color of light that they give back
    much of differs less: by 1 less its share, which scans in seven colors hold to. A color that the cloth gives back far less of than of others says nothing."""
    mean, color = color.mean((0, 1)), np.maximum(color, 0.0005)
    says = np.where(mean > 0.1 * mean.max(), 1 - mean, 0.0)
    # Large spots would show how often the square repeats.
    spread = np.dstack([np.log(color[..., c] / soft(color[..., c], 0.12 * SIDE)) for c in range(3)])
    return np.exp(spread @ says / (says**2).sum())


def from_scan(name):
    source, title, k, across, wide, apart, turns, larger, deeper, warps, told = SCANS[name]
    lean, color = scan(source, title, k)
    per = lean.shape[1] / across
    if turns:
        lean, color = np.rot90(lean, turns), np.rot90(color, turns)
        lean = np.dstack([lean[..., 1], -lean[..., 0]])
    lean, color, a, b = cut(lean, color, int(wide * per), apart * per)
    wide = wide * larger / 1000
    texel, thread = wide / SIDE, apart * larger / 1000 / (wide / SIDE)
    lean = (lean - lean.mean((0, 1))) * deeper
    shade = shade_of(color)
    if not apart:
        lean = np.dstack([lean[..., c] - soft(lean[..., c], 0.12 * SIDE) for c in range(2)])
        # Clumps of deep grain would show it too.
        strong = np.sqrt(soft((lean**2).sum(2), 0.04 * SIDE))
        lean *= (strong.mean() / strong)[..., None]
        shade /= soft(shade, 0.03 * SIDE)
        # Flatter relief hides less light too.
        shade = 1 + (shade - 1) * min(deeper, 1.0)
        return lean, shade, np.full_like(shade, warps), wide
    if told == "pile":
        return lean, shade, np.full_like(shade, warps), wide
    if told == "held":
        under = soft((lean**2).sum(2), 0.05 * thread)
    else:
        x, y = (soft(lean[..., c] ** 2, 0.22 * thread) for c in range(2))
        under = y / (x + y + 1e-9)
        # A few threads that lie flatter must not make one of both ways win there.
        under /= soft(under, 1.5 * thread)
    order = np.argsort(np.argsort(under, None)).reshape(under.shape) / under.size
    return lean, shade, soft(smooth(warps + 0.08, warps - 0.08, order), 0.7), wide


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
    lean = leans(height, texel)
    if strands:
        for axis in (0, 1):
            fine = gaussian_filter(rng.normal(size=(SIDE, SIDE)), (12, 0.6) if axis == 0 else (0.6, 12), mode="wrap")
            lean[..., axis] += strands * fine / fine.std() * (share if axis == 0 else 1 - share)
    return lean, tone * open_sky(height, texel), share, wide


def streaks(rng, turned, long, fine):
    """Noise that repeats, drawn out into lines `long` pixels long and `fine` wide, which are `turned` degrees clockwise from up, with a spread of 1."""
    y, x = np.fft.fftfreq(SIDE)[:, None], np.fft.rfftfreq(SIDE)[None]
    s, c = np.sin(np.radians(turned)), np.cos(np.radians(turned))
    along, across = x * s - y * c, x * c + y * s
    a = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(SIDE, SIDE))) * np.exp(-2 * np.pi**2 * ((along * long) ** 2 + (across * fine) ** 2)), (SIDE, SIDE))
    return a / a.std()


def hairs(rng, wide, many, long):
    """Loose fibers of spun yarn that lie on the cloth: how much of each pixel they cover. There are `many` to a square millimeter, about `long` meters long."""
    fine, texel = 3, wide / SIDE / 3
    image = Image.new("L", (SIDE * fine, SIDE * fine))
    draw = ImageDraw.Draw(image)
    for _ in range(int(many * (wide * 1000) ** 2)):
        at, way, bend = rng.uniform(0, SIDE * fine, 2), rng.uniform(0, 2 * np.pi), rng.normal(0, 0.16)
        points = [at]
        for _ in range(12):
            way += bend + rng.normal(0, 0.08)
            points.append(points[-1] + np.array([np.cos(way), np.sin(way)]) * long * rng.uniform(0.7, 1.3) / 12 / texel)
        points = np.array(points)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                moved = points + np.array([dx, dy]) * SIDE * fine
                if (moved.max(0) > 0).all() and (moved.min(0) < SIDE * fine).all():
                    draw.line([tuple(q) for q in moved], fill=255, width=1)
    return np.asarray(image, np.float32).reshape(SIDE, fine, SIDE, fine).mean((1, 3)) / 255


def open_sky(height, texel):
    """The share of the light from all sides that gets to each place of a relief."""
    seen = np.zeros_like(height)
    for way in np.arange(16) * np.pi / 8:
        steepest = np.zeros_like(height)
        for far in (1.5, 2.5, 4, 6, 9, 13, 19, 28):
            x, y = int(round(np.cos(way) * far)), int(round(np.sin(way) * far))
            steepest = np.maximum(steepest, (np.roll(height, (y, x), (0, 1)) - height) / (np.hypot(x, y) * texel))
        seen += 1 / (1 + steepest**2) / 16
    return seen


def uneven(rng, threads, long):
    """How thick each thread is along its way, with a spread of 1: places where more fibers came together are `long` shares of the picture long."""
    a = gaussian_filter(rng.normal(size=(threads, SIDE)), (0, long * SIDE), mode="wrap") + 0.6 * gaussian_filter(rng.normal(size=(threads, SIDE)), (0, 0.25 * long * SIDE), mode="wrap") / 2
    # Spots where many threads side by side are thick would show how often the picture repeats.
    a -= gaussian_filter(a, (2.5, 0.06 * SIDE), mode="wrap")
    return a / a.std()


def spun(height, share, tone, fibers, rng, wide, fuzz, long, flatter=1.0, coarse=1.0, even=0.05):
    """The slopes and the shade of spun yarn, with what lies on top of it: `fibers` that wind around it, with a spread of 1, and `fuzz` loose ones to a square millimeter that
    are `long` meters long. Light goes into yarn and comes out beside, so that its flanks look `flatter` than they are. `coarse` is how
    much the fibers show, and what changes over more than the share `even` of the picture is taken out, since it would show how often that repeats."""
    texel = wide / SIDE
    height = soft(height, 0.9)
    shade = tone * open_sky(height, texel) * (1 + 0.09 * coarse * fibers)
    height = flatter * height + 0.000003 * coarse * fibers
    shade /= soft(shade, even * SIDE)
    loose = hairs(rng, wide, fuzz, long)
    height = height - soft(height, even * SIDE) + 0.000015 * soft(loose, 0.6)
    return leans(height, texel), shade * (1 - 0.5 * loose) + 0.5 * loose * np.quantile(shade, 0.97), share * (1 - 0.5 * loose) + 0.25 * loose, wide


def slowly(rng, threads, long):
    """A number for each thread that changes along it over `long` shares of the picture, with a spread of 1, and that threads side by side don't share."""
    a = gaussian_filter(rng.normal(size=(threads, SIDE)), (0, long * SIDE), mode="wrap")
    a -= gaussian_filter(a, (2.5, 0), mode="wrap")
    return a / a.std()


def denim():
    """Twill with the warp over three threads of weft and under one, with 60 threads of warp and 40 of weft to an inch, as in jeans. Each time a warp comes up it lies on top as an
    upright stroke with a dark line on both sides, and the weft shows as a small light square between its ends. What looks slanted are only the steps from one stroke to the next.
    The shader gives the weft its lighter color, and wears the dye off what stands out."""
    warps, wefts, wide = 108, 72, 0.0457
    rng = np.random.default_rng(7)
    y, x = np.mgrid[0:SIDE, 0:SIDE] / SIDE
    row, column = np.mgrid[0:SIDE, 0:SIDE]
    thick = uneven(rng, warps, 0.05), uneven(rng, wefts, 0.05)
    wander = uneven(rng, warps, 0.03), uneven(rng, wefts, 0.03)
    i, j = np.floor(x * warps).astype(int), np.floor(y * wefts).astype(int)
    # A thread is thick or thin over a centimeter or two, so that its strokes are alike. How much of the weft shows differs most.
    proud = 1 + 0.08 * rng.normal(size=(warps, wefts // 4)), 0.08 * slowly(rng, warps, 0.2)
    shows = 1 + 0.36 * rng.normal(size=(wefts, warps // 4)), 0.15 * slowly(rng, wefts, 0.2)
    # Fibers stand off yarn, so that its edges are nowhere straight.
    loose = [streaks(rng, turned, 5, 1.2) * 0.06 for turned in (22, 112)]
    warp, weft, seen = np.full((SIDE, SIDE), -1.0), np.full((SIDE, SIDE), -1.0), i
    for k in (-1, 0, 1):
        n = i + k
        # Up in the picture the steps go to the right. `p` is below the weft from 0 to 1, and on top from there to 4.
        q = y * wefts + n % warps + 0.12 * wander[0][(n + 31) % warps, row] + loose[1]
        p, own = q % 4.0, np.clip(proud[0][n % warps, np.floor(q / 4).astype(int) % (wefts // 4)] + proud[1][n % warps, row], 0.6, 1.4)
        middle = np.abs(p - 2.5)
        up = 1 - smooth(1.45, 1.9, middle)
        # Where it dives a warp is pressed together. It lies highest in the middle of a stroke, where wear rubs off its dye first.
        full = 0.8 * (0.7 + 0.3 * np.sqrt(up)) * (1 + 0.07 * thick[0][n % warps, row]) * (0.6 + 0.4 * own)
        u = 2 * (x * warps - n) - 1 - 0.18 * wander[0][n % warps, row] + loose[0]
        h = 0.00016 * (up - 1) * own + 0.0002 * (1 - (middle / 1.5) ** 2) + 0.00026 * full * np.sqrt(np.maximum(1 - 0.99 * (u / full) ** 2, 0)) - 0.001 * (np.abs(u) > full)
        seen = np.where(h > warp, n % warps, seen)
        warp = np.maximum(warp, h)
    for k in (-1, 0, 1):
        n = j + k
        v = 2 * (y * wefts - n) - 1 - 0.18 * wander[1][n % wefts, column] + loose[1]
        q = x * warps + n % wefts
        # It comes up over one warp, and lies too deep to be seen everywhere else.
        size = np.clip(shows[0][n % wefts, np.floor(q / 4).astype(int) % (warps // 4)] + shows[1][n % wefts, column], 0.35, 1.25)
        over = np.maximum(1 - (np.abs(q % 4.0 - 0.5) / (0.4 * size)) ** 5, 0)
        full = 0.46 * size * (1 + 0.1 * thick[1][n % wefts, column])
        weft = np.maximum(weft, 0.00013 * over - 0.0004 * (over <= 0) + 0.00012 * np.sqrt(np.maximum(1 - 0.94 * (v / full) ** 2, 0)) - 0.001 * (np.abs(v) > full))
    # Gaps between threads lead down to other dyed ones.
    floor = -0.00016
    share = soft(((warp >= weft) | (weft <= floor)).astype(np.float64), 0.6)
    height = np.maximum(np.maximum(warp, weft), floor)
    tone = (1 + 0.05 * thick[0][seen, row]) * share + (1 - share)
    fibers = streaks(rng, 22, 12, 0.6) * share + streaks(rng, 112, 12, 0.6) * (1 - share)
    return spun(height, share, tone, fibers, rng, wide, 2.2, 0.0016, flatter=0.3, coarse=2.0, even=0.02)


def stitches(rng, columns, rows, leg, places, slip, thick, rough=1.0, behind=0.38, tilt=0.0, differ=0.0):
    """The right side of plain knitting. Both legs of a stitch lie on top and lean apart, and their upper ends go behind the next stitch. In shares of a column,
    `leg` is half of the width of a leg, `places` how far from the middle it begins and ends, and `slip` how far it lies out of its place. The yarn is `thick`
    meters thick and `rough` times as uneven as that of a sweater, and what shows between the legs lies at `behind` of its thickness. Gives the height, what of
    it is yarn on top, the tone, and the fibers along the legs. The twist of single yarn turns each stitch, so that its upper end lies `tilt` farther to the left. Then its
    right leg goes on from that of the stitch below as a line along the column and lies on top, and the left ones lean between these lines as short strokes. From stitch to stitch
    the light of the yarn differs by the share `differ`."""
    y, x = np.mgrid[0:SIDE, 0:SIDE] / SIDE
    # All stitches of a row are of one yarn.
    fat, wander = uneven(rng, rows, 0.12), uneven(rng, columns, 0.04)
    loose = streaks(rng, 0, 4, 1.2) * 0.07
    row, column = np.mgrid[0:SIDE, 0:SIDE]
    up = (1 - y) * rows + 0.1 * gaussian_filter(rng.normal(size=(SIDE, SIDE)), 40, mode="wrap") * 140
    x = x * columns + 0.02 * wander[np.floor(x * columns).astype(int), row]
    i = np.floor(x).astype(int) % columns
    u = x - np.floor(x) - 0.5
    grain, pixels = streaks(rng, 12, 9, 0.7), SIDE / rows
    # What shows between them is the yarn behind.
    height, tone, best, fibers = np.full((SIDE, SIDE), behind * thick), np.full((SIDE, SIDE), 1.0), np.full((SIDE, SIDE), -1.0), np.zeros((SIDE, SIDE))
    off, turn = rng.normal(size=(2, rows, columns)) * slip, rng.uniform(0, SIDE, (2, rows, columns))
    each = 1 + differ * rng.normal(size=(rows, columns)) if differ else np.ones((rows, columns))
    for back in (0, 1, 2):
        j = np.floor(up).astype(int) - back
        t = (up - j) / 1.75
        lies = np.sin(np.pi * np.clip(0.06 + 0.86 * t, 0, 1)) ** 0.8
        for n, side in enumerate((-1, 1)):
            middle = side * (places[0] + (places[1] - places[0]) * smooth(0.0, 0.85, t)) - tilt * (smooth(0.0, 0.85, t) - 0.5) + off[n, j % rows, i]
            # Yarn that leans is as thick as any other, so it is wider from side to side.
            lean = (side * (places[1] - places[0]) - tilt) / 0.85 / 1.75 * rows / columns
            across = (u - middle) / (leg * np.hypot(1, lean) * (1 + 0.07 * rough * fat[j % rows, column])) + loose
            # It comes up from behind, lies on top, and goes behind again.
            h = np.where((np.abs(across) < 1) & (t < 1), thick * (0.56 * lies + 0.44 * np.sqrt(np.maximum(1 - 0.94 * across**2, 0)) + 0.5 * tilt * side), -1.0)
            top = h > height
            tone = np.where(top, each[j % rows, i] * (1 + 0.03 * rough * fat[j % rows, column]), tone)
            wound = map_coordinates(grain, [-1.75 * t * pixels + turn[n, j % rows, i], across * leg * SIDE / columns], order=1, mode="wrap")
            fibers = np.where(top, wound, fibers)
            best = np.where(top, 1.0, best)
            height = np.maximum(height, h)
    return height, soft((best > 0).astype(np.float64), 0.6), tone, fibers


def jersey():
    """36 columns of stitches and 54 rows to an inch, as in T-shirts, of single yarn."""
    rng, wide = np.random.default_rng(8), 0.045
    height, share, tone, fibers = stitches(rng, 64, 96, 0.135, (0.05, 0.43), 0.025, 0.0004, 0.2, 0.0, 0.37, 0.028)
    # Loops lie over each other, so the cloth is twice as thick as its yarn, and the gaps are that deep.
    return spun(height, share, tone, fibers, rng, wide, 1.6, 0.0016, flatter=0.2)


def knit():
    """A sweater from a machine with seven needles to an inch: 4.4 columns of stitches and 6.5 rows to a centimeter, of soft yarn that fills them."""
    rng, wide = np.random.default_rng(9), 0.054
    return spun(*stitches(rng, 24, 35, 0.205, (0.08, 0.33), 0.02, 0.0006), rng, wide, 2.0, 0.004)


def rib():
    """The collar of a T-shirt: by turns one column of stitches that stands out and one that lies behind, 1.2 mm from one to the next, and 48 rows to an inch."""
    rng, wide, pairs = np.random.default_rng(10), 0.048, 40
    height, share, tone, fibers = stitches(rng, 2 * pairs, 90, 0.21, (0.08, 0.34), 0.012, 0.0004, 0.6, 0.55)
    x = np.arange(SIDE) / SIDE * pairs
    t = x - np.floor(x)
    # The column in front takes up 0.72 of the width, and the other is pressed together in between.
    edge = 0.14
    from_ = np.where(t < edge, t / edge * 0.5, np.where(t > 1 - edge, 1.5 + (t - 1 + edge) / edge * 0.5, 0.5 + (t - edge) / (1 - 2 * edge)))
    at = [np.mgrid[0:SIDE, 0:SIDE][0], np.broadcast_to((np.floor(x) * 2 + from_) / (2 * pairs) * SIDE, (SIDE, SIDE))]
    height, share, tone, fibers = (map_coordinates(a, at, order=1, mode="wrap") for a in (height, share, tone, fibers))
    lift = np.sqrt(np.maximum(1 - (2 * t - 1) ** 2, 0.0))
    # Columns in front stand above the others by about as much as the loops of one yarn are thick.
    return spun(height * (0.6 + 0.4 * lift) + 0.0004 * soft(np.broadcast_to(lift, height.shape), 1.5), share, tone, fibers, rng, wide, 1.6, 0.0016, flatter=0.42)


def nylon():
    """Taffeta of yarn that is pressed flat: 46 threads of warp and 36 of weft to a centimeter, as cloth that is sold as 210T has."""
    return filaments(0.0265, 122, 96, 0.00006, 4)


def silk():
    """Habotai as in pkg/scene/measured.blood: 67 threads of warp and 46 of weft to a centimeter, of 6 and 7 grams a kilometer. Reeled silk is
    not as even as spun plastic. Its yarn has no twist, so that it lies flat and leaves no gaps."""
    return filaments(0.0269, 180, 124, 0.000035, 5, cover=(1.05, 1.0), uneven=0.03, strands=0.03)


def wool():
    """Milled cloth for coats. Its threads are hidden below curled locks of hairs, 0.6 mm long and 0.08 mm thick, that lie over each other. In red its light differs by 7.4, 6.0,
    4.1 and 3.0 % between blurs of 0.08, 0.16, 0.32, 0.64 and 1.28 mm, and that of red wool on beaded panels from the late 1800s (Cleveland Museum of Art, no. 118090) by 7.9, 6.3, 3.4 and 2.8 %."""
    rng, wide, fine = np.random.default_rng(21), 0.04, 2
    side, texel, long, thick = SIDE * fine, wide / SIDE / fine, 0.0006, 0.00008
    many, step = int(5 * wide**2 / (long * thick)), 0.8

    def clumps(size, at):
        a = soft(rng.normal(size=(SIDE, SIDE)), size / wide * SIDE)
        return (a / a.std())[tuple((at // fine).astype(int).T)]

    at, size, thickness = rng.uniform(0, side, (many, 2)), long * rng.gamma(5, 0.2, many), thick * np.clip(rng.gamma(6, 1 / 6, many), 0.35, 2)
    # Neighbors lie about the same way, and each lock is bent as a piece of a circle of half a millimeter.
    way, bend = 0.6 * clumps(0.00175, at) + rng.normal(0, 0.9, many), rng.normal(0, 2000, many)
    lies = rng.uniform(0, 1, many) + 0.06 * clumps(0.0007, at)
    order, light, hair = np.argsort(lies), np.exp(0.5 * rng.normal(size=many)), rng.normal(size=(many, 9))
    height, tone = np.full(side * side, -0.6, np.float32), np.full(side * side, np.exp(-2.0), np.float32)
    along = (np.arange(int(long * 2.2 / texel / step)) - long * 1.1 / texel / step)[None] * step * texel
    rows = int(thick * 0.8 / texel / step) + 1
    for i in range(0, many, 2000):
        k = order[i : i + 2000]
        turn, end = way[k, None] + bend[k, None] * along, 2 * along / size[k, None]
        y, x = at[k, :1] - np.cumsum(np.cos(turn), 1) * step, at[k, 1:] + np.cumsum(np.sin(turn), 1) * step
        # A lock is thickest in its middle, and both ends run out below others.
        half = thickness[k, None] / 2 * np.sqrt(np.maximum(1 - end**2, 0))
        for row in range(-rows, rows + 1):
            off = row * step * texel
            on, u = np.abs(off) < half, off / np.maximum(half, 1e-9)
            to = (np.floor(y + off / texel * np.sin(turn)).astype(np.int64) % side * side + np.floor(x + off / texel * np.cos(turn)).astype(np.int64) % side)[on]
            h = (lies[k, None] - 0.25 * end**2 + 0.16 * np.sqrt(np.maximum(1 - u**2, 0)))[on]
            strand = np.take_along_axis(hair[k], np.clip((u + 1) * 4.5, 0, 8).astype(int), 1)
            top = h > height[to]
            height[to[top]], tone[to[top]] = h[top], (light[k, None] * np.exp(0.3 * strand))[on][top] * np.exp(2.0 * (h[top] - 1))
    height, tone = (a.reshape(SIDE, fine, SIDE, fine).mean((1, 3)) for a in (height, tone))
    # Large spots would show how often the square repeats.
    height, tone = 0.0001 * soft(height - soft(height, 0.06 * SIDE), 1.0), tone / soft(tone, 0.08 * SIDE)
    return leans(height, wide / SIDE), tone, np.full_like(tone, 0.5), wide


# Those that are not simply cut out of a scan, and how often their weave repeats across and along the picture: every 4 threads in this twill and
# every 2 in plain weave. Below 0 there are no threads to be seen.
DRAWN = {"denim": (denim, 27, 18), "jersey": (jersey, 64, 96), "knit": (knit, 24, 35), "rib": (rib, 40, 90), "nylon": (nylon, 61, 48), "silk": (silk, 90, 62), "wool": (wool, -1, -1)}


def save(name):
    lean, shade, warp, wide = DRAWN[name][0]() if name in DRAWN else from_scan(name)
    if not all(np.isfinite(a).all() for a in (lean, shade, warp)):
        sys.exit(f"{name}: some places of it have no number for their slope, shade or warp")
    if name in UNDYED:
        # Weft lies in the shadow of the warp. The share of light that it gives back counts that already, and so does the color of the warp.
        warps, wefts = ((shade * x).sum() / x.sum() for x in (warp, 1 - warp))
        shade = shade / (warps * warp + wefts * (1 - warp))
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
    # How much of the light such slopes give back: that from the front by their cosine, that from all sides by how much of the sky they see. This is the mean of both.
    facing = float((shade * (1 + 3 / np.sqrt(1 + square)) / 4).mean())
    seen = np.clip((height - low) / (high - low), 0, 1)
    pic = lambda *a: Image.fromarray((np.clip(np.dstack(a), 0, 1) * 255 + 0.5).astype(np.uint8))
    flat = np.zeros_like(shade)
    to_dds(pic(lean[..., 0] / steepest * 0.5 + 0.5, lean[..., 1] / steepest * 0.5 + 0.5, flat), OUT / f"{name}_lean.dds", "bc5", False, True)
    to_dds(pic(shade / 2, warp, square / most, seen), OUT / f"{name}_look.dds", "bc7", False, True)
    # No thread in a scan is as far from the next one as the last.
    alike = DRAWN[name][1:] if name in DRAWN else (0, 0) if SCANS[name][5] else (-1, -1)
    lit = warp * shade
    top = float((seen * lit).sum() / lit.sum())
    row = [wide, steepest, most, float(np.clip(square / most, 0, 1).mean() * most), high - low, float(warp.mean()), facing, UNDYED.get(name, 0.0), top, float(np.sqrt((lit * (seen - top) ** 2).sum() / lit.sum())), UNEVEN.get(name, 0.0), *alike]
    note(name, ", ".join(number(x) for x in row))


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
    for name in sys.argv[1:] or {**SCANS, **DRAWN}:
        save(name)


if __name__ == "__main__":
    main()
