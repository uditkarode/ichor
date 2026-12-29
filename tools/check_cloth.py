# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow"]
# ///
"""Checks light through cloth against what it has to be.

    uv run tools/check_cloth.py OUT [CASE...] [--mode paths] [--samples 1000] [--frames 256] [--run WRAPPER]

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
    "furnace": ((0, 1.5, .5), (0, 0, -1), 20),
    "well": ((0, .95, 0), (0, -1, 0), 80),
    "card": ((0, 2.2, 0), (0, -1, 0), 40),
}

# How cloth divides light, as `core/leaf.h` has it: the share that goes straight through, and the rest by the color of the cloth.
PASSES = .45


def spread_through(color): return PASSES * np.asarray(color, float)
def sent_back(color): return (1 - PASSES) * np.asarray(color, float)
def straight(color, cosine): return np.zeros(np.shape(cosine) + (3,))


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
    if case == "shroud":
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
    right = np.array([1., 0, 0]) if forward[2] <= 0 else np.array([-1., 0, 0])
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



def light_of(path):
    raw = np.fromfile(path, "<u4")
    w, h = int(raw[0]), int(raw[1])

    def one(words):
        c = np.stack([words & 511, words >> 9 & 511, words >> 18 & 511], -1).astype(np.float64)
        return c * np.exp2((words >> 27).astype(np.float64) - 24)[..., None]

    return [one(raw[2 + i * w * h:2 + (i + 1) * w * h].reshape(h, w)) for i in range(2)]


def render(args, case, view, extra=""):
    """What a frame and the reference see, as light."""
    folder = args.out / case
    if not (folder / "scene.gltf").exists():
        folder.mkdir(parents=True, exist_ok=True)
        scenes.scene(folder, case)
    eye, forward, fov = VIEWS[view]
    pitch = np.degrees(np.arcsin(forward[1]))
    yaw = 0 if abs(pitch) > 80 else np.degrees(np.arctan2(forward[0], -forward[2]))
    to = folder / f"{view}-{args.mode}.light"
    lines = [CLEAR, f"set eye.x={eye[0]} eye.y={eye[1]} eye.z={eye[2]} yaw={yaw} pitch={pitch} fov={fov} {extra}", "step frames=60",
             f"compare what=input fresh=1 samples={args.samples} frames={args.frames} light={to} out={folder}/{view}-{args.mode}.png", "quit"]
    script = folder / f"{view}-{args.mode}.txt"
    script.write_text("\n".join(lines) + "\n")
    run = subprocess.run([*shlex.split(args.run), "./build/ichor", "serve", f"name=cloth{case}", "people=0", f"scene={folder}/scene.gltf", f"light={args.mode}",
                          f"size={WIDE}x{TALL}", "upscale=1", "denoiser=own", "without=window", "sound=0", "dlss5=0", f"run={script}"], stdout=subprocess.PIPE, text=True)
    for line in run.stdout.splitlines():
        if line.startswith("{") and not json.loads(line).get("ok"):
            raise SystemExit(f"{case}: {line}")
    if run.returncode or not to.exists():
        raise SystemExit(f"{case} stopped: {run.stdout[-600:]}")
    return light_of(to)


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
    a.add_argument("--run", default="")
    args = a.parse_args()
    args.out = args.out.resolve()
    lamp = None
    for case in args.cases or ["open", "veil", "veils", "veils3", "shroud", "furnace"]:
        print(case, flush=True)
        if case == "furnace":
            ours, exact = render(args, case, "furnace")
            # The middle of the picture is cloth, and its rim the glowing wall behind.
            wall = np.concatenate([exact[:8].reshape(-1, 3), exact[-8:].reshape(-1, 3)]).mean(0)
            color = np.array([.9] * 3)
            most = matte_all(CLOTH_ROUGH, sent_back(color), .999) + spread_through(color) + straight(color, np.array(.999))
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
        tell("reference / right", in_blocks(exact), right, where)
        tell(f"{args.mode} / right", in_blocks(ours), right, where)
        tell(f"{args.mode} / reference", in_blocks(ours), in_blocks(exact), where)


if __name__ == "__main__":
    main()
