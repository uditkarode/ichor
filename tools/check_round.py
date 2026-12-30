# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow"]
# ///
"""Checks that round cloth looks round, however few triangles it is made of.

    uv run tools/check_round.py OUT [FABRIC...] [--samples 400] [--frames 64] [--run WRAPPER] [--again]

Tubes of 12 centimeters with 16, 32 and 128 sides stand in rooms whose walls all glow the same, or of which only the left one glows. Whatever is even in them has to look
even, so a step in brightness from one side of a tube to the next comes from the cloth. Tubes without a fabric stand in the same rooms and tell what the triangles do on their
own. Each line tells for a pixel of so many millimeters on the cloth:

- how much the brightness jumps from side to side at most, in red, green and blue, and how much the contrast of the threads does
- how far the brightness is off from that of the tube with 128 sides at most

and after that how bright each part of the finest tube is over what the same part is where no threads show. What threads show from near has to be on average what they are from
afar, or their end is seen as a border.

It ends with 1 when something is off by more than it may be. With --again it judges the pictures in OUT that it took before. WRAPPER is a command that gets the one of Ichor behind it, for computers whose graphics card has a queue."""
import argparse
import json
from pathlib import Path
import shlex
import struct
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from check_cloth import CLEAR, light_of

SIZE, FAR, RADIUS, HIGH, ROOM = 480, .8, .06, .6, 2.
SIDES = (16, 32, 128)
# Millimeters of cloth that a pixel covers where it is seen from straight ahead.
PIXELS = (.1, .35, .7, 3.)
COLORS = {"denim": (.0812, .1309, .199), "": (.3, .3, .3)}
# Steps of brightness that nobody sees between threads, how much the contrast of threads may jump, and how much brighter or darker threads may be than their mean.
STEP, CONTRAST, MEAN = .04, .15, .06
# The same mean for pixels that show single threads. These don't keep light from each other that comes from the side, so they are brighter, the more the steeper they are.
MEAN_NEAR = .25
# The share of the brightest light from which on a place counts as lit. Where hardly any arrives, cloth and what is without a fabric differ by how they shine.
LIT = .25
# How many degrees of a tube are looked at together when tones are compared.
PART = 12
# Where the first side begins, in degrees from the camera, so that the sides on the left are seen at other slants than those on the right.
TURN = 5.
# How far the threads lean from upright, in degrees, so that each column of pixels goes over many of them.
LEAN = 20.


def tube(sides, x):
    """Corners, normals, meters of cloth and triangles of a tube around the upright line at `x`."""
    angle = np.radians(TURN) + np.arange(sides + 1) / sides * 2 * np.pi
    normal = np.stack([np.sin(angle), 0 * angle, np.cos(angle)], -1)
    points = np.concatenate([normal * RADIUS + [x, y, 0] for y in (-HIGH / 2, HIGH / 2)])
    # All tubes have the same cloth at the same angle.
    c, s = np.cos(np.radians(LEAN)), np.sin(np.radians(LEAN))
    cloth = np.concatenate([np.stack([angle * RADIUS, np.full_like(angle, -y)], -1) for y in (-HIGH / 2, HIGH / 2)]) @ [[c, -s], [s, c]]
    i, n = np.arange(sides)[:, None], sides + 1
    return points, np.concatenate([normal, normal]), cloth, np.concatenate([i + [0, 1, n + 1], i + [0, n + 1, n]])


def wall(x, way, glows):
    """One wall of the room around `x`, which faces its middle."""
    n = np.zeros(3)
    n[way // 2] = 1 if way % 2 else -1
    a, b = np.roll(n, 1), np.roll(n, 2)
    if np.cross(a, b) @ n < 0:
        a, b = b, a
    points = np.array([-n + a * u + b * v for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]) * ROOM / 2 + [x, 0, 0]
    return points, np.tile(n, (4, 1)), None, np.array([(0, 1, 2), (0, 2, 3)])


def write(folder, fabrics, lit):
    data, views, accessors, materials, meshes = bytearray(), [], [], [], []

    def add(values, kind, fmt):
        views.append(dict(buffer=0, byteOffset=len(data), byteLength=values.size * 4))
        data.extend(values.astype("<u4" if fmt == 5125 else "<f4").tobytes())
        flat = values.reshape(len(values), -1)
        accessors.append(dict(bufferView=len(views) - 1, componentType=fmt, count=len(values), type=kind, min=flat.min(0).tolist(), max=flat.max(0).tolist()))
        return len(accessors) - 1

    def put(shape, material):
        points, normals, cloth, triangles = shape
        attributes = dict(POSITION=add(points, "VEC3", 5126), NORMAL=add(normals, "VEC3", 5126))
        if cloth is not None:
            attributes["TEXCOORD_0"] = add(cloth, "VEC2", 5126)
        materials.append(material)
        meshes.append(dict(primitives=[dict(attributes=attributes, indices=add(triangles.reshape(-1, 1), "SCALAR", 5125), material=len(materials) - 1)]))

    def matter(color, **more):
        return dict(doubleSided=True, pbrMetallicRoughness=dict(baseColorFactor=[*color, 1], metallicFactor=0, roughnessFactor=.9),
                    extensions=dict(KHR_materials_specular=dict(specularFactor=0), **more))

    for k, (fabric, sides) in enumerate((f, s) for f in ("", *fabrics) for s in SIDES):
        x = k * (ROOM + 1)
        cloth = matter(COLORS.get(fabric, (.4, .4, .4)))
        if fabric:
            cloth["extras"] = dict(fabric=fabric, bolt=[1, 1])
        put(tube(sides, x), cloth)
        for way in range(6):
            glows = lit == "all" or way == 1
            put(wall(x, way, glows), dict(matter((0, 0, 0), **(dict(KHR_materials_emissive_strength=dict(emissiveStrength=10.)) if glows else {})), **(dict(emissiveFactor=[1, 1, 1]) if glows else {})))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "scene.bin").write_bytes(data)
    (folder / "scene.gltf").write_text(json.dumps(dict(
        asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=list(range(len(meshes))))], nodes=[dict(mesh=i, name=f"shape{i}") for i in range(len(meshes))], meshes=meshes,
        materials=materials, buffers=[dict(uri="scene.bin", byteLength=len(data))], bufferViews=views, accessors=accessors)))


def render(args, fabrics, lit):
    """The light of each tube at each size of a pixel, as the reference sees it."""
    folder = args.out / lit
    lines, files = [CLEAR], {}
    for k, key in enumerate((f, s) for f in ("", *fabrics) for s in SIDES):
        for mm in PIXELS:
            to = folder / f"{key[0] or 'plain'}-{key[1]}-{mm}"
            files[key + (mm,)] = Path(f"{to}.light")
            fov = 2 * np.degrees(np.arctan(SIZE / 2 * mm / 1000 / (FAR - RADIUS)))
            lines += [f"set eye.x={k * (ROOM + 1)} eye.y=0 eye.z={FAR} yaw=0 pitch=0 fov={fov}", "step frames=4",
                      f"compare what=input fresh=1 samples={args.samples} frames={args.frames} light={to}.light out={to}.png"]
    if args.again:
        return {key: tube_of(f, key[2]) for key, f in files.items()}
    write(folder, fabrics, lit)
    script = folder / "run.txt"
    script.write_text("\n".join([*lines, "quit"]) + "\n")
    run = subprocess.run([*shlex.split(args.run), "./build/ichor", "serve", f"name=round{lit}", "people=0", f"scene={folder}/scene.gltf", "light=paths", f"size={SIZE}x{SIZE}",
                          "upscale=1", "denoiser=own", "without=window", "sound=0", "dlss5=0", f"run={script}"], stdout=subprocess.PIPE, text=True)
    for line in run.stdout.splitlines():
        if line.startswith("{") and not json.loads(line).get("ok"):
            raise SystemExit(line)
    if run.returncode or not all(f.exists() for f in files.values()):
        raise SystemExit(f"stopped: {run.stdout[-600:]}")
    return {key: tube_of(f, key[2]) for key, f in files.items()}


def tube_of(file, mm):
    """The rows of a picture that show nothing but the tube from side to side."""
    rows = min(int(.8 * HIGH / 2 / FAR * (FAR - RADIUS) / mm * 1000), SIZE // 2)
    return light_of(file)[1][SIZE // 2 - rows:SIZE // 2 + rows]


def across(mm):
    """Where the middle of each column of pixels meets the tube, over its radius."""
    k = (np.arange(SIZE) + .5 - SIZE / 2) * mm / 1000 / (FAR - RADIUS)
    # The point of the circle that the ray from the camera meets.
    c = 1 / np.sqrt(1 + k * k)
    rest = RADIUS ** 2 - (FAR * k * c) ** 2
    way = FAR * c - np.sqrt(np.maximum(rest, 0))
    return np.where(rest > 0, k * c * way / RADIUS, 2.)


def judge(light, plain, sides, mm):
    """The largest jumps of brightness and of contrast between the sides of a tube, and how far it is off from the finest one."""
    x = across(mm)
    there = plain[128].mean((0, 2)) * (np.abs(x) < .95)
    shows = there > LIT * there.max()
    over = lambda a: np.maximum(a[sides].mean(0), 1e-9) / np.maximum(a[128].mean(0), 1e-9)
    share = over(light) / over(plain)
    contrast = lambda a: a.mean(-1).std(0) / np.maximum(a.mean((0, 2)), 1e-9)
    detail = (contrast(light[sides]) + .02) / (contrast(light[128]) + .02)
    near = max(int(3 / mm), 3)
    jumps, breaks = [], []
    for k in range(-sides, sides):
        a = np.radians(TURN) + k / sides * 2 * np.pi
        if abs(a) > np.pi / 2 or abs(np.sin(a)) > .93:
            continue
        # The edge of the side lies on the circle.
        at = int(np.argmin(np.abs(x - np.sin(a))))
        left, right = slice(max(at - 1 - near, 0), at - 1), slice(at + 2, at + 2 + near)
        if not (shows[left].all() and shows[right].all()) or at + 2 + near > SIZE:
            continue
        jumps.append(np.abs(np.log(share[right].mean(0) / share[left].mean(0))))
        breaks.append(abs(np.log(detail[right].mean() / detail[left].mean())))
    smooth = np.stack([np.convolve(share[:, c], np.ones(near) / near, "same") for c in range(3)], -1)
    inside = np.convolve(shows, np.ones(near) / near, "same") > .99
    off = np.abs(smooth[inside] - 1).max(0)
    return (np.max(jumps, 0) if jumps else np.zeros(3)), (max(breaks) if breaks else 0.), off


def tones(light, plain, mm):
    """How bright cloth is over what is without a fabric, for each part of the tube that is lit and shows enough threads."""
    x, bright = across(mm), plain.mean((0, 2))
    turned = np.degrees(np.arcsin(np.clip(x, -1, 1)))
    shows = (np.abs(x) < .95) & (bright > LIT * bright[np.abs(x) < .95].max())
    parts = {k: (np.abs(turned - k) < PART / 2) & (np.abs(x) < 1) for k in range(-60, 61, PART)}
    return {k: light[:, i].mean((0, 1)) / plain[:, i].mean((0, 1)) for k, i in parts.items() if shows[i].all() and i.sum() * mm > .8 * np.radians(PART) * np.cos(np.radians(k)) * RADIUS * 1000}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("out", type=Path)
    a.add_argument("fabrics", nargs="*", default=["denim", "jersey"])
    a.add_argument("--samples", type=int, default=400)
    a.add_argument("--frames", type=int, default=64)
    a.add_argument("--run", default="")
    a.add_argument("--again", action="store_true")
    args = a.parse_args()
    args.out = args.out.resolve()
    bad = 0
    for lit in ("all", "left"):
        all_ = render(args, args.fabrics, lit)
        of = lambda fabric, mm: {s: all_[fabric, s, mm] for s in SIDES}
        for fabric in args.fabrics:
            print(f"{fabric}, light from {'all sides' if lit == 'all' else 'the left'}")
            for mm in PIXELS:
                for sides in SIDES[:2]:
                    jump, contrast, off = judge(of(fabric, mm), of("", mm), sides, mm)
                    wrong = jump.max() > STEP or contrast > CONTRAST
                    bad += wrong
                    print(f"  {mm:4} mm, {sides:3} sides: jumps " + " ".join(f"{v:.3f}" for v in jump) + f", contrast {contrast:.3f}, off " + " ".join(f"{v:.3f}" for v in off) + ("  WRONG" if wrong else ""))
            print("  over what it is from afar, by the degrees that it turns away to the right")
            far = tones(of(fabric, PIXELS[-1])[128], of("", PIXELS[-1])[128], PIXELS[-1])
            for mm in PIXELS[:-1]:
                near = tones(of(fabric, mm)[128], of("", mm)[128], mm)
                told = {k: near[k] / far[k] for k in near if k in far}
                wrong = max(np.abs(v - 1).max() for v in told.values()) > (MEAN_NEAR if mm < .2 else MEAN)
                bad += wrong
                print(f"  {mm:4} mm: " + "  ".join(f"{k:+} " + "/".join(f"{v:.2f}" for v in s) for k, s in told.items()) + ("  WRONG" if wrong else ""))
    print("all is even" if not bad else f"{bad} are off by more than they may be")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
