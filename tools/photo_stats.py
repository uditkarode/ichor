# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "numpy", "scipy"]
# ///
"""Measures what tells a rendered picture from a photograph, and compares pictures with a set of photos.

    uv run tools/photo_stats.py photos 'refs/*.jpg' out/ours.png [more.png ...]

Everything is brought to 1920 pixels in width first, since that is how both are seen. For each number it prints the
photos' 10th, 50th and 90th percentile, and where each picture falls among them (0 to 100).
"""
import glob
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

WIDTH = 1920


def load(path):
    im = Image.open(path).convert("RGB")
    if im.width != WIDTH:
        im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32) / 255
    # The middle part in the shape of a screen, so that portrait photos do not weigh on the horizon.
    h = min(a.shape[0], 1080)
    y = (a.shape[0] - h) // 2
    return a[y : y + h]


def spectrum(gray):
    """Energy at 1/2, 1/4, 1/8 ... of the finest detail, from squares of 256 pixels, in decibels against the coarsest."""
    n, w = 256, np.hanning(256)
    w = np.outer(w, w)
    fy, fx = np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n), indexing="ij")
    f = np.hypot(fy, fx)
    total = np.zeros((n, n))
    for y in range(0, gray.shape[0] - n + 1, 128):
        for x in range(0, gray.shape[1] - n + 1, 128):
            c = gray[y : y + n, x : x + n]
            total += np.abs(np.fft.fft2((c - c.mean()) * w)) ** 2
    edges = [0.02, 0.04, 0.08, 0.16, 0.25, 0.35, 0.5]
    # Times the frequency squared, a natural picture is about flat.
    e = [10 * np.log10((total * f**2)[(f >= a) & (f < b)].mean() + 1e-12) for a, b in zip(edges, edges[1:])]
    return [x - (e[0] + e[1]) / 2 for x in e]


def edge_shape(gray):
    """Width of the strongest edges from 10 to 90 percent, in pixels, and how far they overshoot."""
    g = ndimage.gaussian_filter(gray, 0.7)
    gx, gy = ndimage.sobel(g, 1) / 8, ndimage.sobel(g, 0) / 8
    m = np.hypot(gx, gy)
    peak = (m == ndimage.maximum_filter(m, 7)) & (m > np.quantile(m, 0.985))
    ys, xs = np.nonzero(peak)
    keep = (ys > 14) & (ys < gray.shape[0] - 14) & (xs > 14) & (xs < gray.shape[1] - 14)
    ys, xs = ys[keep], xs[keep]
    if len(ys) > 6000:
        pick = np.random.default_rng(1).choice(len(ys), 6000, replace=False)
        ys, xs = ys[pick], xs[pick]
    d = np.stack([gy[ys, xs], gx[ys, xs]]) / np.maximum(m[ys, xs], 1e-9)
    t = np.arange(-9, 9.01, 0.25)
    line = ndimage.map_coordinates(gray, [ys[:, None] + d[0][:, None] * t, xs[:, None] + d[1][:, None] * t], order=1)
    low, high = np.median(line[:, :12], 1), np.median(line[:, -12:], 1)
    step = high - low
    # Clean steps only: flat on both sides.
    clean = (step > 0.12) & (line[:, :14].std(1) < 0.12 * step) & (line[:, -14:].std(1) < 0.12 * step)
    if clean.sum() < 20:
        return np.nan, np.nan
    s = (line[clean] - low[clean, None]) / step[clean, None]
    first90 = np.argmax(s > 0.9, 1)
    last10 = s.shape[1] - 1 - np.argmax(s[:, ::-1] < 0.1, 1)
    width = np.median(np.abs(first90 - last10)) * 0.25
    over = np.median(np.maximum(s.max(1) - 1, 0) + np.maximum(-s.min(1), 0)) * 50
    return width, over


def measure(a):
    out = {}
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    gray = np.where(lum <= 0.0031308, lum * 12.92, 1.055 * np.maximum(lum, 1e-9) ** (1 / 2.4) - 0.055)
    for name, v in zip(("fine/2-3px", "fine/3-4px", "mid/4-6px", "mid/6-12px"), spectrum(gray)[:1:-1]):
        out[f"detail {name} dB"] = v
    out["edge width px"], out["edge overshoot %"] = edge_shape(gray)

    q = np.percentile(gray, [1, 5, 25, 50, 75, 95, 99])
    for k, v in zip((1, 5, 25, 50, 75, 95, 99), q):
        out[f"tone p{k:02d}"] = v
    out["black share %"] = (gray < 0.02).mean() * 100
    out["white share %"] = (a.min(2) > 0.985).mean() * 100
    for sigma, name in ((3, "small"), (12, "middle"), (50, "large")):
        mean = ndimage.gaussian_filter(gray, sigma)
        out[f"local contrast {name}"] = np.sqrt(np.maximum(ndimage.gaussian_filter(gray**2, sigma) - mean**2, 0)).mean()

    high, low = a.max(2), a.min(2)
    chroma = high - low
    out["chroma mean"] = chroma.mean()
    out["chroma p95"] = np.percentile(chroma, 95)
    sat = chroma / np.maximum(high, 1e-3)
    for lo, hi, name in ((0.04, 0.2, "dark"), (0.2, 0.5, "middle"), (0.5, 0.8, "light"), (0.8, 1.01, "bright")):
        m = (gray >= lo) & (gray < hi)
        out[f"saturation {name}"] = sat[m].mean() if m.sum() > 2000 else np.nan
    # Log ratio of blue to red, for the darker and the lighter part of what has little color of its own.
    dull = sat < 0.35
    for name, m in (("shade", dull & (gray > 0.05) & (gray < q[2])), ("light", dull & (gray > q[4]) & (gray < 0.97))):
        out[f"blue/red {name}"] = np.log2(max(lin[..., 2][m].mean(), 1e-4) / max(lin[..., 0][m].mean(), 1e-4)) if m.sum() > 2000 else np.nan

    # Grain: what a median filter takes away in the smoothest hundredth of the picture's squares.
    rest = gray - ndimage.median_filter(gray, 3)
    h, w = gray.shape[0] // 16 * 16, gray.shape[1] // 16 * 16
    blocks = rest[:h, :w].reshape(h // 16, 16, w // 16, 16).std((1, 3))
    level = gray[:h, :w].reshape(h // 16, 16, w // 16, 16).mean((1, 3))
    ok = (level > 0.08) & (level < 0.9)
    out["grain x1000"] = np.percentile(blocks[ok], 3) * 1000 if ok.sum() > 50 else np.nan
    hh, ww = gray.shape
    ring = np.hypot((np.arange(hh)[:, None] - hh / 2) / (hh / 2), (np.arange(ww) - ww / 2) / (ww / 2))
    out["corner/middle stops"] = np.log2(max(np.median(lum[ring > 1.15]), 1e-4) / max(np.median(lum[ring < 0.5]), 1e-4))
    return out


def main():
    if len(sys.argv) < 3 or sys.argv[1] != "photos":
        sys.exit(__doc__)
    photos = [measure(load(p)) for p in sorted(glob.glob(sys.argv[2]))]
    if not photos:
        sys.exit(f"no photos at {sys.argv[2]}")
    ours = [measure(load(p)) for p in sys.argv[3:]]
    print(f"{len(photos)} photos".ljust(26), "  p10    p50    p90 ", " ".join(p.split("/")[-1][:14].rjust(16) for p in sys.argv[3:]))
    for k in photos[0]:
        v = np.array([p[k] for p in photos])
        v = v[~np.isnan(v)]
        cells = []
        for o in ours:
            rank = (v < o[k]).mean() * 100 if not np.isnan(o[k]) else np.nan
            mark = " " if 10 <= rank <= 90 else "*"
            cells.append(f"{o[k]:8.3f} ({rank:3.0f}){mark}".rjust(16))
        print(k.ljust(26), *(f"{x:6.2f}" for x in np.percentile(v, [10, 50, 90])), " ", " ".join(cells))


if __name__ == "__main__":
    main()
