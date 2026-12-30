# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["numpy", "scipy", "numba", "pypardiso", "pillow"]
# ///
"""Measures cloth of the engine's numbers as textile laboratories measure real cloth, beside what they found.

uv run tools/cloth_measure.py bend|drape|stretch|slide [FABRIC ...]
FABRIC is a name of `FABRICS` in pkg/scene/fabrics.blood, with the numbers of pkg/scene/measured.blood, or one of `REAL` below, whose drape was measured.
Without names it takes all that the measurement has real values for.

bend: a strip is pushed over an edge until its end hangs 41.5 degrees below it. Half of its length then is the bending length (Peirce 1930, ISO 9073-7).
  Along the bias it twists where warp and weft differ in stiffness, which the equation knows nothing of, and hangs further down.
drape: a round piece lies on a smaller round stand. The drape coefficient is the share of what sticks out that its shadow still covers (Cusick 1968, ISO 9073-9),
  and the folds are the waves of that shadow.
stretch: how much longer a strip gets with a weight of 98 N to each meter of its width, or of 4.9 N where it is cut along the bias (FAST-2 and FAST-3).
slide: the angle at which a piece begins to slide down a tilted board.
"""
import argparse
import pathlib
import re

import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import Delaunay

import cloth_reference as reference

ROOT = pathlib.Path(__file__).resolve().parent.parent

# FAST finds a longer bending length than the instrument of Peirce, by 13, 24 and 13% for three woven fabrics: Sanad 2013, thesis at the
# University of Leeds, table 6.5. The moment goes with the third power of it.
FAST = np.mean([(1.36 / 1.54) ** 3, (1.15 / 1.43) ** 3, (1.63 / 1.84) ** 3])
# The radius of the piece and of the stand, in meters.
LARGE, SMALL = (0.15, 0.09), (0.12, 0.06)


def real(weight, warp, weft, shear, bend_warp, bend_weft, drape, folds=None, size=LARGE, by=FAST):
    """Bending in 1e-6 N m, stretch as the force over it, and the drape coefficient. No table has the bending along the bias, which is about 0.75 of the
    mean of the others in the fabrics of [Wang] and [Shinshu] in pkg/scene/measured.blood."""
    return dict(weight=weight, warp=warp, weft=weft, both=0.0, shear=shear, bend_warp=by * bend_warp * 1e-6, bend_bias=by * 0.375e-6 * (bend_warp + bend_weft),
                bend_weft=by * bend_weft * 1e-6, drape=drape, folds=folds, size=size)


# Cloth with bending, shear, stretch and drape of the same piece. The first nine: Materials 2021, 14, 6259, tables 1 to 3, with bending and stretch by FAST
# and the drape of 30 cm on a stand of 18 cm. The others: Hu et al. 2020, Industria Textila 71, tables 1 to 5, silks with numbers by KES-FB and the drape of 24 cm,
# whose stand is taken to be the 12 cm that go with this size. The stretch of silks that have none there is rounded, as it hardly changes how cloth drapes.
REAL = {
    "wool plain": real(0.1618, 98 / 0.014, 98 / 0.049, 33, 7.6, 3.9, 0.319),
    "wool blend": real(0.1787, 98 / 0.049, 98 / 0.059, 24, 5.7, 5.3, 0.348),
    "cotton twill": real(0.2534, 98 / 0.016, 98 / 0.106, 60, 32.1, 10.3, 0.548),
    "polyester twill": real(0.1352, 98 / 0.011, 98 / 0.039, 23, 4.5, 1.9, 0.222),
    "polyester light": real(0.0837, 98 / 0.016, 98 / 0.18, 16, 2.1, 1.1, 0.227),
    "polyester 286": real(0.2861, 98 / 0.119, 98 / 0.117, 27, 7.7, 6.3, 0.285),
    "polyester 160": real(0.1598, 98 / 0.065, 98 / 0.051, 24, 9.1, 9.3, 0.403),
    "polyester 178": real(0.1781, 98 / 0.032, 98 / 0.034, 38, 11.9, 9.8, 0.442),
    "polyester 367": real(0.3668, 98 / 0.015, 98 / 0.028, 67, 94.3, 23.4, 0.647),
    "silk habotai": real(0.0721, 2550, 19500, 13.8, 1.86, 6.18, 0.427, 6, SMALL, 1.0),
    "silk crepe de chine": real(0.0631, 1000, 1000, 11.5, 1.18, 0.98, 0.262, 6, SMALL, 1.0),
    "silk satin": real(0.0703, 5700, 3000, 13.9, 4.90, 1.86, 0.371, 5, SMALL, 1.0),
    "silk shun satin": real(0.0528, 5000, 3000, 13.0, 4.51, 0.69, 0.366, 5, SMALL, 1.0),
    "silk taffeta": real(0.0712, 5000, 5000, 59.0, 4.22, 1.67, 0.64, 2, SMALL, 1.0),
    "silk twill": real(0.0603, 5000, 3000, 13.3, 2.94, 2.06, 0.434, 5, SMALL, 1.0),
}


def fabrics():
    """The numbers of the engine's fabrics, from the table that it is built with."""
    names = re.search(r"FABRICS: \[str; \d+\] = \[(.*?)\]", (ROOT / "pkg/scene/fabrics.blood").read_text())[1].replace('"', "").split(", ")
    rows = re.findall(r"^    Measured \{(.*?)\}", (ROOT / "pkg/scene/measured.blood").read_text(), re.S | re.M)
    out = {}
    for name, row in zip(names, rows, strict=True):
        if name:
            out[name] = {k: float(v) for k, v in re.findall(r"(\w+): ([-\d.e]+)", row)}
    return out


def disc(radius, stand, apart):
    """Points on rings around the middle of a stand, the first of them at its edge."""
    points, turn = [np.zeros((1, 2))], 0.0
    for r in np.linspace(stand, radius, max(round((radius - stand) / apart), 2) + 1):
        n = round(2 * np.pi * r / apart)
        turn += np.pi / n
        a = turn + np.arange(n) * 2 * np.pi / n
        points.append(np.stack([r * np.cos(a), r * np.sin(a)], 1))
    points = np.concatenate(points)
    return points, Delaunay(points).simplices


def shadow(x, triangles, radius, wide=2400):
    """The area that the triangles cover from above, and how far out it goes along each way."""
    image = Image.new("1", (wide, wide))
    draw, scale = ImageDraw.Draw(image), wide / (2.1 * radius)
    at = x[:, :2] * scale + wide / 2
    for t in triangles:
        draw.polygon([tuple(at[k]) for k in t], fill=1)
    a = np.asarray(image)
    y, z = np.nonzero(a)
    far = np.hypot(y + 0.5 - wide / 2, z + 0.5 - wide / 2) / scale
    way = ((np.arctan2(y + 0.5 - wide / 2, z + 0.5 - wide / 2) / (2 * np.pi)) % 1.0 * 360).astype(int)
    out = np.zeros(360)
    np.maximum.at(out, way, far)
    return a.sum() / scale**2, out


def waves(out):
    """How many folds the edge of a shadow has: its tops that stand out from the valleys at both sides by a twentieth of the largest difference."""
    f = np.fft.rfft(out)
    f[31:] = 0
    s = np.fft.irfft(f, 360)
    least, tops = 0.05 * np.ptp(s), 0
    if np.ptp(s) < 0.0005:
        return 0
    s = np.roll(s, -int(np.argmin(s)))
    low = high = s[0]
    rising = True
    for v in [*s, s[0]]:
        if rising:
            high = max(high, v)
            if v < high - least:
                tops, rising, low = tops + 1, False, v
        else:
            low = min(low, v)
            if v > low + least:
                rising, high = True, v
    return tops


def drape(fabric, apart=0.005, seed=1, say=None, size=None):
    radius, stand = size or fabric.get("size") or (0.15, 0.09)
    points, triangles = disc(radius, stand, apart)
    loose = np.hypot(*points.T) > stand + 1e-6
    sheet = reference.Sheet(points, triangles, fabric, ~loose)
    x = np.column_stack([points, np.zeros(len(points))])
    # Cloth is never perfectly flat, and folds need something to begin with.
    x[loose, 2] += np.random.default_rng(seed).normal(0, 2e-5, loose.sum())
    free = np.repeat(loose[:, None], 3, 1).astype(float)
    load = np.zeros_like(x)
    load[:, 2] = -reference.G * sheet.mass
    x, steps, far = sheet.settle(x, free, load, say=say)
    area, out = shadow(x, sheet.t, radius)
    return dict(drape=(area - np.pi * stand**2) / (np.pi * (radius**2 - stand**2)), folds=waves(out), steps=steps, far=far, x=x, t=sheet.t)


WAYS = {"warp": 0.0, "bias": np.pi / 4, "weft": np.pi / 2}


def cusick(fabric):
    """The drape coefficient that Cusick 1965 found from the bending length and the shear angle of 130 woven fabrics, for a piece of 30 cm on a stand
    of 18 cm. The length is in centimeters, and the angle in degrees at 2 grams of force to a centimeter."""
    warp, bias, weft = (100 * (fabric[f"bend_{way}"] / (fabric["weight"] * reference.G)) ** (1 / 3) for way in WAYS)
    c, a = (warp + weft + 2 * bias) / 4, np.degrees(0.2 * reference.G / fabric["shear"])
    return (35.6 * c - 3.61 * c**2 - 2.59 * a + 0.0461 * a**2 + 17.0) / 100


def strip(long, wide, apart, way, table=0.0):
    """Points of a strip along +x and `table` meters before that, their places on the bolt when it is cut `way` from the warp, and triangles whose slants
    go both ways by turns."""
    n, k = max(round(long / apart), 4), max(round(wide / apart), 2)
    along = np.concatenate([[-table] if table else [], np.linspace(0, long, n + 1)])
    n = len(along) - 1
    x, y = np.meshgrid(along, np.linspace(-wide / 2, wide / 2, k + 1), indexing="ij")
    flat = np.stack([x.ravel(), y.ravel()], 1)
    i = np.arange((n + 1) * (k + 1)).reshape(n + 1, k + 1)
    a, b, c, d = i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]
    odd = (np.add.outer(np.arange(n), np.arange(k)) % 2).astype(bool)
    one = np.where(odd[..., None], np.stack([a, b, c], 2), np.stack([a, b, d], 2))
    two = np.where(odd[..., None], np.stack([a, c, d], 2), np.stack([b, c, d], 2))
    up, right = np.array([np.sin(way), np.cos(way)]), np.array([np.cos(way), -np.sin(way)])
    return flat, flat[:, :1] * up + flat[:, 1:] * right, np.concatenate([one.reshape(-1, 3), two.reshape(-1, 3)])


def droop(fabric, long, way, apart=0.002):
    """How many degrees below the edge of a table the end of a strip is that sticks out so far."""
    flat, bolt, triangles = strip(long, 0.025, apart, way, apart)
    held = flat[:, 0] < 1e-6
    sheet = reference.Sheet(bolt, triangles, fabric, held)
    x = np.column_stack([flat, np.zeros(len(flat))])
    load = np.zeros_like(x)
    load[:, 2] = -reference.G * sheet.mass
    x, *_ = sheet.settle(x, np.repeat(~held[:, None], 3, 1).astype(float), load, moves=0.1)
    end = x[flat[:, 0] > long - 1e-6].mean(0)
    return np.degrees(np.arctan2(-end[2], end[0]))


def bending_length(fabric, way):
    """Half of the length that hangs 41.5 degrees below the edge, in meters."""
    stiff = fabric[f"bend_{way}"]
    guess = 2 * (stiff / (fabric["weight"] * reference.G)) ** (1 / 3)
    low, high = 0.8 * guess, 1.25 * guess
    for _ in range(7):
        middle = (low + high) / 2
        low, high = (middle, high) if droop(fabric, middle, WAYS[way], middle / 20) < 41.5 else (low, middle)
    return (low + high) / 4


def elastica(fabric, way):
    """The same from the equation of a thin strip that bends under its own weight."""
    from scipy.integrate import solve_bvp

    stiff, pull = fabric[f"bend_{way}"], fabric["weight"] * reference.G

    def angle(long):
        k = pull * long**3 / stiff
        s = solve_bvp(lambda s, y: np.array([y[1], -k * (1 - s) * np.cos(y[0])]), lambda a, b: np.array([a[0], b[1]]), np.linspace(0, 1, 60), np.array([np.linspace(0, 0.9, 60), np.linspace(1.5, 0, 60)]))
        q = np.linspace(0, 1, 2001)
        way = s.sol(q)[0]
        return np.degrees(np.arctan2(np.trapezoid(np.sin(way), q), np.trapezoid(np.cos(way), q)))

    low, high = 0.5 * (stiff / pull) ** (1 / 3), 5 * (stiff / pull) ** (1 / 3)
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if angle(middle) < 41.5 else (low, middle)
    return (low + high) / 4


PULL = {"warp": 98.0, "bias": 4.9, "weft": 98.0}


def longer(fabric, way):
    """The share by which a flat strip gets longer with `PULL` newtons at each meter of its width."""
    flat, bolt, triangles = strip(0.1, 0.05, 0.005, WAYS[way])
    sheet = reference.Sheet(bolt, triangles, fabric)
    x = np.column_stack([flat, np.zeros(len(flat))])
    end, start = flat[:, 0] > 0.1 - 1e-6, flat[:, 0] < 1e-6
    free = np.repeat(~start[:, None], 3, 1).astype(float)
    free[start, 1] = np.abs(flat[start, 1]) > 1e-6
    free[:, 2] = 0
    share = np.where(np.abs(np.abs(flat[end, 1]) - 0.025) < 1e-6, 0.5, 1.0)
    load = np.zeros_like(x)
    load[end, 0] = share / share.sum() * PULL[way] * 0.05
    x, *_ = sheet.settle(x, free, load, moves=0.0, limit=0.02)
    return x[end, 0].mean() / 0.1 - 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["bend", "drape", "stretch", "slide"])
    p.add_argument("fabric", nargs="*")
    p.add_argument("--apart", type=float, default=0.005, help="meters between points of the round piece")
    a = p.parse_args()
    own = fabrics()
    known = {**own, **REAL}
    for name in a.fabric:
        if name not in known:
            raise SystemExit(f"{name} is no fabric. There are {', '.join(known)}")
    for name in a.fabric or (known if a.what == "drape" else own):
        f = known[name]
        if a.what == "drape":
            r = drape(f, a.apart)
            was = f", {100 * f['drape']:.1f}% in the laboratory" if "drape" in f else ""
            print(f"{name}: {100 * r['drape']:.1f}%{was}, {100 * cusick(f):.1f}% by Cusick, {r['folds']} folds" + (f", {f['folds']} in the laboratory" if f.get("folds") else ""), flush=True)
        elif a.what == "bend":
            print(f"{name}: " + ", ".join(f"{way} {1000 * bending_length(f, way):.1f} mm, by the equation {1000 * elastica(f, way):.1f}" for way in WAYS), end="", flush=True)
            # Peirce's formula, from which `BIAS` in pkg/trials/laboratory.blood takes the length.
            long = 2 * (f["bend_bias"] / (f["weight"] * reference.G)) ** (1 / 3)
            print(f"; {1000 * long:.1f} mm along the bias hang {droop(f, long, WAYS['bias'], long / 20):.1f} degrees below the edge", flush=True)
        elif a.what == "stretch":
            print(f"{name}: " + ", ".join(f"{way} {100 * longer(f, way):.2f}%" for way in WAYS), flush=True)
        elif "slides" in f:
            print(f"{name}: {np.degrees(np.arctan(f['slides'])):.1f} degrees on polished metal, {np.degrees(np.arctan(f['grips'])):.1f} on the same cloth", flush=True)


if __name__ == "__main__":
    main()
