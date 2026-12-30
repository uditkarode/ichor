# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow"]
# ///
"""Checks light through cloth against what it has to be.

    uv run tools/check_cloth.py OUT [CASE...] [--mode paths] [--samples 1000] [--frames 256] [--settle 60] [--run WRAPPER]

Each case is a scene of `VEILS` in tools/check_tracing.py: a black tunnel with a lamp, sheets of cloth and a white wall. What
arrives at the wall is added up here from the sizes of all that, without a ray: the light of each triangle of the lamp, times what goes
straight through each sheet, and the light that the sheets spread, with what goes back and forth between them and the wall.

Ichor then renders the same wall twice, with the slow reference and as in a frame, and writes the light down before a denoiser gets
it. Each line tells for red, green and blue how much of the right light there is on average, and how far single blocks of the
picture are off at most.

WRAPPER is a command that gets the one of Ichor behind it, for computers whose graphics card has a queue."""
import argparse
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import check_tracing as scenes

# Pixels of a picture, and of a block whose mean counts.
WIDE, TALL, BLOCK = 320, 192, 16
CLEAR = "set fog=0 clouds=0 wind=0 rain=0 bloom=0 wet=0"
# The camera's place, where it looks, and its angle from top to bottom.
VIEWS = {
    "tunnel": ((0, 1.5, -1.4), (0, 0, -1), 80),
    "lamp": ((.15, 1.6, .9), (0, 0, -1), 5),
    "furnace": ((0, 1.5, .5), (0, 0, -1), 60),
    "well": ((0, .9, 1.3), (0, -.8, -.6), 60),
    "card": ((0, 2.4, 1.3), (0, -.8, -.6), 40),
}
# Where the sun stands above the well, in degrees.
SUN_HEIGHT, SUN_HEADING = 65, 140

# How cloth divides light, as `core/cloth.h` and `thin_spread` have it. Black linen only leaves the light between its threads. The threads of other fabrics
# send light back in ways of their own, for which there are no numbers here, so those cases only compare the two tracers.
def passing(fabric): return [float(x) for x in re.search(r"\{([\d.]+)f, ([\d.]+)f\},  // " + fabric, Path("shaders/core/cloth.h").read_text()).groups()]


OPEN = passing("linen")[0]
is_black = False


def spread_through(color): return (0 if is_black else scenes.SHEET_PASSES) * np.asarray(color, float)
def sent_back(color): return (0 if is_black else 1 - scenes.SHEET_PASSES) * np.asarray(color, float)
def straight(color, cosine): return (OPEN if is_black else 0) * (np.abs(cosine) ** max(-.35 * np.log(max(OPEN, .01)), .35))[..., None] * np.ones(3)


def woven_all(fabric, color):
    """What a fabric sends back, lets through between its fibers and leaves straight between its threads, all together."""
    open_, turns = passing(fabric)
    y = np.exp((color - 1 / color) * turns / 2)
    return (color * (1 - y * y) + y * (1 - color * color)) * (1 - open_) / (1 - color * color * y * y) + open_


# The matte layer of `core/brdf.h`.
FLAT, MEAN = .2877934, .0724882


def rim(u):
    x = 1 - u
    return x * (.0571085289 + x * (.491881867 + x * (-.332181442 + x * .0714429953)))


def matte(rough, color, nol, nov, lov):
    """What a matte surface reflects over pi, for cosines of any shape. Colors are in the last axis."""
    m = .7071068 * rough * rough
    once = (1 + m * MEAN) / (1 + m * FLAT)
    more = color * once / (1 - color * (1 - once)) * ((FLAT - rim(nov)) / (FLAT - MEAN) * m / (1 + m * FLAT))[..., None]
    s = lov - nol * nov
    t = np.where(s > 0, np.maximum(np.maximum(nol, nov), 1e-6), 1)
    return color / np.pi * (((1 + m * s / t) / (1 + m * FLAT))[..., None] + more * (FLAT - rim(nol))[..., None])


def matte_all(rough, color, nov):
    """The share of light from all sides that it sends to one, which is also that of light from there that it sends anywhere."""
    z, turn = (np.arange(64) + .5) / 64, (np.arange(128) + .5) / 128 * 2 * np.pi
    c, a = np.meshgrid(np.sqrt(z), turn)
    lov = c * nov + np.sqrt(1 - c * c) * np.sqrt(1 - nov * nov) * np.cos(a)
    return (matte(rough, color, c, np.full_like(c, nov), lov) * np.pi).mean((0, 1))


def matte_mean(rough, color):
    z = (np.arange(32) + .5) / 32
    return np.mean([matte_all(rough, color, c) for c in np.sqrt(z)], 0)


N = 96
STEP = scenes.TUNNEL["wide"] / N
MID = (np.arange(N) + .5) * STEP
CLOTH_ROUGH = .9


def plane(z):
    x, y = np.meshgrid(MID - scenes.TUNNEL["wide"] / 2, MID)
    return np.stack([x, y, np.full_like(x, z)], -1)


def from_lamp(points, center, radius, facing=(0, 0, 1)):
    """For each point the way to each triangle of the lamp that faces it, and the light on a surface there for a lamp of brightness one."""
    corners, _, sides = scenes.ball(center, radius)
    a, b, c = (np.array(corners)[[s[i] for s in sides]] for i in range(3))
    area = np.cross(b - a, c - a) / 2
    middle = (a + b + c) / 3
    to = middle - points[..., None, :]
    far = np.linalg.norm(to, axis=-1)
    to = to / far[..., None]
    shows = np.maximum(-(to * area).sum(-1), 0)
    return to, shows * np.maximum(to @ np.array(facing, float), 0) / far ** 2


def spreads(apart, through):
    """The kernel of light from the squares of one plane to those of another. `through` is what is left of it by its cosine."""
    fine = 6
    off = (np.arange(fine) + .5) / fine - .5
    d = np.arange(-N + 1, N)[:, None, None] + off[:, None] - off[None, :]
    d = d.reshape(2 * N - 1, -1) * STEP
    # The differences of two such places repeat, and `share` counts how often.
    d, share = d[:, [i * fine + j for i in range(fine) for j in range(fine) if i == 0 or j == 0]], None
    weight = np.array([fine - abs(i - j) for i in range(fine) for j in range(fine) if i == 0 or j == 0], float) / fine ** 2
    out = np.zeros((2 * N - 1, 2 * N - 1, 3))
    for i, wi in enumerate(weight):
        for j, wj in enumerate(weight):
            r2 = d[:, None, i] ** 2 + d[None, :, j] ** 2 + apart ** 2
            out += wi * wj * (apart ** 2 / (np.pi * r2 ** 2) * STEP ** 2)[..., None] * through(apart / np.sqrt(r2))
    return out


def carry(kernel, light):
    size = 3 * N
    f = np.fft.rfft2(kernel, (size, size), axes=(0, 1)) * np.fft.rfft2(light, (size, size), axes=(0, 1))
    return np.fft.irfft2(f, (size, size), axes=(0, 1))[N - 1:2 * N - 1, N - 1:2 * N - 1]


def through_all(colors):
    def f(cosine):
        out = np.ones(np.shape(cosine) + (3,))
        for c in colors:
            out = out * straight(c, cosine)
        return out
    return f


def wall_of(case, eye):
    """Tells the light that comes to `eye` from points of the wall, for a lamp of brightness one."""
    count = scenes.VEILS[case]
    sheets = [(z, np.array(c)) for z, c in scenes.SHEETS[:count]]
    wall = scenes.TUNNEL["wall"]
    center, radius = scenes.LAMP, scenes.LAMP_RADIUS
    zs = [z for z, _ in sheets] + [wall]
    back = [matte_mean(CLOTH_ROUGH, sent_back(c)) for _, c in sheets] + [matte_mean(scenes.WALL_ROUGH, np.array(scenes.WALL_COLOR))]
    passes = [spread_through(c) for _, c in sheets] + [np.zeros(3)]
    lamps = [(center, radius, 1., None)]
    if case in ("shroud", "cocoon"):
        # The sheet is a second lamp around the first, which hides that. What it does not pass on goes back to a black lamp, or on to
        # another part of itself.
        color, outer = np.array(scenes.SHEETS[0][1]), radius + scenes.SHROUD_GAP
        share = (radius / outer) ** 2
        inside = share / (1 - (1 - share) * matte_mean(CLOTH_ROUGH, sent_back(color)))
        lamps = [(center, radius, 1., color), (center, outer, inside * spread_through(color), None)]

    def direct(points, first, facing):
        to, light = [], []
        for c, r, bright, over in lamps:
            way, e = from_lamp(points, c, r, facing)
            cosine = np.abs(way[..., 2])
            left = through_all([c for _, c in sheets[:first]])(cosine)
            if over is not None:
                # Through a sheet that lies on the lamp, at the cosine that it is met at there.
                near = np.array(points)[..., None, :] - np.array(center)
                b = (near * way).sum(-1)
                left = left * straight(over, np.sqrt(np.maximum(1 - ((near ** 2).sum(-1) - b * b) / outer ** 2, 0)))
            to.append(way)
            light.append(e[..., None] * left * bright)
        return np.concatenate(to, -2), np.concatenate(light, -2)

    here = len(zs)
    front = [np.zeros((N, N, 3)) for _ in range(here)]
    first = []
    for i, z in enumerate(zs):
        _, e = direct(plane(z), i, (0, 0, 1))
        first.append(e.sum(-2))
    kernels = {(i, j): spreads(zs[i] - zs[j], through_all([c for _, c in sheets[i + 1:j]])) for i in range(here) for j in range(i + 1, here)}
    # `front` is what each plane gives off towards the lamp and `rear` towards the wall.
    rear = [np.zeros((N, N, 3)) for _ in range(here)]
    for _ in range(12):
        lit = [first[j] + sum((carry(kernels[i, j], rear[i]) for i in range(j)), 0) for j in range(here)]
        behind = [sum((carry(kernels[i, j], front[j]) for j in range(i + 1, here)), np.zeros((N, N, 3))) for i in range(here)]
        front = [back[i] * lit[i] + passes[i] * behind[i] for i in range(here)]
        rear = [back[i] * behind[i] + passes[i] * lit[i] for i in range(here)]

    def light(points):
        v = np.asarray(eye) - points
        v = v / np.linalg.norm(v, axis=-1, keepdims=True)

        def seen(to, light):
            nov = v[:, None, 2] * np.ones(to.shape[:-1])
            return (matte(scenes.WALL_ROUGH, np.array(scenes.WALL_COLOR), np.maximum(to[..., 2], 1e-6), nov, (to * v[:, None]).sum(-1)) * light).sum(-2)

        out = seen(*direct(points, count, (0, 0, 1)))
        for i in range(count):
            to = plane(zs[i]).reshape(-1, 3) - points[:, None]
            far = np.linalg.norm(to, axis=-1)
            to = to / far[..., None]
            out += seen(to, rear[i].reshape(-1, 3) / np.pi * (to[..., 2] ** 2 / far ** 2 * STEP ** 2)[..., None] * through_all([c for _, c in sheets[i + 1:]])(to[..., 2]))
        return out

    return light


def pixels(view):
    """The middles of the blocks of a picture, as directions from its camera."""
    eye, forward, fov = VIEWS[view]
    forward = np.array(forward, float)
    right = np.array([1., 0, 0])
    up = np.cross(right, forward)
    across, down = WIDE // BLOCK, TALL // BLOCK
    fine = 3
    x = (np.arange(across * fine) + .5) / (across * fine) * 2 - 1
    y = 1 - (np.arange(down * fine) + .5) / (down * fine) * 2
    k = np.tan(np.radians(fov) / 2)
    x, y = np.meshgrid(x * k * WIDE / TALL, y * k)
    return np.array(eye, float), forward + x[..., None] * right + y[..., None] * up, fine


def blocks_of(values, fine):
    h, w = values.shape[0] // fine, values.shape[1] // fine
    return values.reshape(h, fine, w, fine, 3).mean((1, 3))


def expected_wall(case):
    eye, way, fine = pixels("tunnel")
    t = (scenes.TUNNEL["wall"] - eye[2]) / way[..., 2]
    p = eye + way * t[..., None]
    inside = (np.abs(p[..., 0]) < scenes.TUNNEL["wide"] / 2 - .05) & (p[..., 1] > .05) & (p[..., 1] < scenes.TUNNEL["high"] - .05)
    out = np.zeros(p.shape)
    where, light = np.argwhere(inside), wall_of(case, eye)
    for k in range(0, len(where), 32):
        part = where[k:k + 32]
        out[part[:, 0], part[:, 1]] = light(p[part[:, 0], part[:, 1]])
    return blocks_of(out, fine), blocks_of(np.repeat(inside[..., None], 3, -1).astype(float), fine)[..., 0] > .999


def expected_floor(open_floor, card):
    """The light on the floor of a well with a lid of cloth, from what the floor has without a lid and what a white card has in place of it."""
    wall, rough, cloth = np.array(scenes.WALL_COLOR), scenes.WALL_ROUGH, np.array(scenes.SHEETS[0][1])
    h, a = np.radians(SUN_HEIGHT), np.radians(SUN_HEADING)
    # Here and below the floor is the plane of x and y.
    sun = np.array([np.cos(h) * np.sin(a), np.cos(h) * np.cos(a), np.sin(h)])
    look = -np.array([0, .6, -.8])
    sends = matte(rough, wall, np.array(sun[2]), np.array(look[2]), np.array(sun @ look))
    top = card / sends
    kernel = spreads(1., lambda c: np.ones(np.shape(c) + (3,)))
    lid_back, floor_back, ones = matte_mean(CLOTH_ROUGH, sent_back(cloth)), matte_mean(rough, wall), np.ones((N, N, 3))
    left = straight(cloth, np.array(sun[2]))
    # What each square of the lid and of the floor gives off, begun with an even floor, whose edges hardly matter.
    lid = ones * top * spread_through(cloth)
    base = ones * open_floor.mean((0, 1)) * np.pi * left
    floor = base
    for _ in range(12):
        floor = base + floor_back * carry(kernel, lid)
        lid = ones * top * spread_through(cloth) + lid_back * carry(kernel, floor)
    eye, way, fine = pixels("well")
    flat = np.array([1., -1, 1])
    p = eye + way * (-eye[1] / way[..., 1])[..., None]
    p, eye = p[..., [0, 2, 1]] * flat + [0, 1.5, 0], eye[[0, 2, 1]] * flat + [0, 1.5, 0]
    inside = (np.abs(p[..., 0]) < 1.4) & (p[..., 1] > .1) & (p[..., 1] < 2.9)
    v = (eye - p) / np.linalg.norm(eye - p, axis=-1, keepdims=True)
    out = np.zeros(p.shape)
    squares = plane(1.).reshape(-1, 3)
    for y in range(p.shape[0]):
        to = squares - p[y][:, None]
        far = np.linalg.norm(to, axis=-1)
        to = to / far[..., None]
        light = lid.reshape(-1, 3) / np.pi * (to[..., 2] ** 2 / far ** 2 * STEP ** 2)[..., None]
        out[y] = (matte(rough, wall, to[..., 2], v[y][:, None, 2] * np.ones(far.shape), (to * v[y][:, None]).sum(-1)) * light).sum(1)
    return open_floor * left + blocks_of(out, fine), blocks_of(np.repeat(inside[..., None], 3, -1).astype(float), fine)[..., 0] > .999


def unpacked(words):
    c = np.stack([words & 511, words >> 9 & 511, words >> 18 & 511], -1).astype(np.float64)
    return c * np.exp2((words >> 27).astype(np.float64) - 24)[..., None]


def light_of(path):
    raw = np.fromfile(path, "<u4")
    w, h = int(raw[0]), int(raw[1])

    return [unpacked(raw[2 + i * w * h:2 + (i + 1) * w * h].reshape(h, w)) for i in range(2)]


def render(args, case, view, extra=""):
    """What a frame and the reference see, as light."""
    folder = args.out / case
    if not (folder / "scene.gltf").exists():
        folder.mkdir(parents=True, exist_ok=True)
        scenes.scene(folder, case)
    eye, forward, fov = VIEWS[view]
    pitch, yaw = np.degrees(np.arcsin(forward[1])), np.degrees(np.arctan2(forward[0], -forward[2]))
    to = folder / f"{view}-{args.mode}.light"
    lines = [CLEAR, f"set eye.x={eye[0]} eye.y={eye[1]} eye.z={eye[2]} yaw={yaw} pitch={pitch} fov={fov} {extra}", f"step frames={args.settle}",
             f"compare what=input fresh=1 samples={args.samples} frames={args.frames} light={to} out={folder}/{view}-{args.mode}.png", "quit"]
    script = folder / f"{view}-{args.mode}.txt"
    script.write_text("\n".join(lines) + "\n")
    start(args, case, folder, script, to)
    return light_of(to)


def start(args, case, folder, script, to):
    """Runs the commands in `script`, which have to write the file `to`."""
    run = subprocess.run([*shlex.split(args.run), "./build/ichor", "serve", f"name=cloth{case}", "people=0", f"scene={folder}/scene.gltf", f"light={args.mode}",
                          f"size={WIDE}x{TALL}", "upscale=1", "denoiser=own", "without=window", "sound=0", "dlss5=0", f"run={script}"], stdout=subprocess.PIPE, text=True)
    for line in run.stdout.splitlines():
        if line.startswith("{") and not json.loads(line).get("ok"):
            raise SystemExit(f"{case}: {line}")
    if run.returncode or not to.exists():
        raise SystemExit(f"{case} stopped: {run.stdout[-600:]}")


def in_motion(args, case, view, wind):
    """The light on the way to the denoiser over what the reference sees, for each frame and block, while the wind blows."""
    folder = args.out / case
    folder.mkdir(parents=True, exist_ok=True)
    scenes.scene(folder, case)
    eye = VIEWS[view][0]
    to, script = folder / f"wind{wind}.record", folder / f"wind{wind}.txt"
    script.write_text("\n".join([CLEAR.replace("wind=0", f"wind={wind}"), f"set eye.x={eye[0]} eye.y={eye[1]} eye.z={eye[2]} yaw=0 pitch=0 fov={VIEWS[view][2]}", "step frames=60",
                                 f"record out={to} frames=48 lead=60 samples={args.samples // 4}", "quit"]) + "\n")
    start(args, case, folder, script, to)
    raw = np.fromfile(to, "<u4")
    # A film has 200 MB.
    to.unlink()
    size, frames = WIDE * TALL, int(raw[5])
    if tuple(raw[1:5]) != (WIDE, TALL, WIDE, TALL):
        raise SystemExit(f"{to} has pictures of another size")
    out, exact = [], []
    for part in raw[8:].reshape(frames, -1):
        halves = part[16:16 + size * 16].reshape(size, 16)[:, :4].copy().view("<f2").astype(np.float64)
        out.append(in_blocks((halves[:, :3] + halves[:, 4:7]).reshape(TALL, WIDE, 3)))
        exact.append(in_blocks(unpacked(part[16 + size * 16:]).reshape(TALL, WIDE, 3)))
    return np.array(out), np.array(exact)


def in_blocks(light): return light.reshape(TALL // BLOCK, BLOCK, WIDE // BLOCK, BLOCK, 3).mean((1, 3))


def tell(name, found, right, where):
    a, b = found[where], right[where]
    share = a.sum(0) / np.maximum(b.sum(0), 1e-30)
    off = np.abs(a / np.maximum(b, 1e-30) - 1)
    # The noise of a block is not of interest, so the largest hundredth is left out.
    print(f"  {name:24}" + " ".join(f"{v:6.3f}" for v in share) + f"   blocks off by up to {np.quantile(off, .99):.3f}", flush=True)
    return share


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("out", type=Path)
    a.add_argument("cases", nargs="*", default=[])
    a.add_argument("--mode", default="paths", choices=["paths", "steady"])
    a.add_argument("--samples", type=int, default=1000)
    a.add_argument("--frames", type=int, default=256)
    a.add_argument("--settle", type=int, default=60, help="frames before those that count")
    a.add_argument("--run", default="")
    args = a.parse_args()
    args.out = args.out.resolve()
    lamp = None
    global is_black
    for case in args.cases or [c for c in scenes.VEILS if c not in ("sunny", "card")]:
        print(case, flush=True)
        is_black = case in scenes.BLACK
        if case == "billow":
            # What the denoiser gets is light without the color of the wall, so the same wall without wind tells how the two go together.
            still, exact = in_motion(args, case, "tunnel", 0)
            as_one = still.mean(0) / np.maximum(exact.mean(0), 1e-30)
            where = expected_wall("open")[1]
            for wind in (0, 9, 36):
                ours, exact = (still, exact) if wind == 0 else in_motion(args, case, "tunnel", wind)
                right = exact * as_one
                off = np.sqrt(((ours - right)[:, where] ** 2).mean()) / right[:, where].mean()
                share = ours[:, where].sum((0, 1)) / right[:, where].sum((0, 1))
                sway = np.abs(np.diff(exact[:, where], axis=0)).mean() / exact[:, where].mean()
                print(f"  wind {wind:2}: {args.mode} / reference " + " ".join(f"{v:6.3f}" for v in share) + f"   a block in a frame is off by {off:.3f}, and changes by {sway:.4f} a frame", flush=True)
            continue
        if case == "shade":
            sun = f"sun.height={SUN_HEIGHT} sun.heading={SUN_HEADING} haze=0"
            card = in_blocks(render(args, "card", "card", sun)[1])[4:8, 8:12].mean((0, 1))
            open_floor = in_blocks(render(args, "sunny", "well", sun)[1])
            ours, exact = render(args, case, "well", sun)
            right, where = expected_floor(open_floor, card)
        elif case in ("furnace", "bleached"):
            ours, exact = render(args, case, "furnace")
            # The middle of the picture is cloth, and its rim the glowing wall behind.
            wall = np.concatenate([exact[:8].reshape(-1, 3), exact[-8:].reshape(-1, 3)]).mean(0)
            color = np.array([.9] * 3)
            most = woven_all("cotton", color) if case == "bleached" else matte_all(CLOTH_ROUGH, sent_back(color), .999) + spread_through(color)
            right = np.broadcast_to(wall * most, (TALL // BLOCK, WIDE // BLOCK, 3))
            where = np.zeros((TALL // BLOCK, WIDE // BLOCK), bool)
            where[4:8, 8:12] = True
            print("  the cloth has to look", " ".join(f"{v:.3f}" for v in most), "as bright as the light around it")
        else:
            if lamp is None:
                lamp = render(args, "open", "lamp")[1][TALL // 2 - 8:TALL // 2 + 8, WIDE // 2 - 8:WIDE // 2 + 8].mean((0, 1))
                print("  the lamp's brightness is", lamp)
            ours, exact = render(args, case, "tunnel")
            right, where = expected_wall(case)
            right = right * lamp
        if case in scenes.WOVEN and not is_black and case != "bleached":
            tell(f"{args.mode} / reference", in_blocks(ours), in_blocks(exact), where)
            continue
        tell("reference / right", in_blocks(exact), right, where)
        tell(f"{args.mode} / right", in_blocks(ours), right, where)
        tell(f"{args.mode} / reference", in_blocks(ours), in_blocks(exact), where)


if __name__ == "__main__":
    main()
