"""Plays clips on a fitted figure, measures how its feet slide, and draws it in poses beside each other, without a graphics card."""
import math

import numba
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation

from pack import load_gltf

WIDE, HIGH, SHARP = 300, 460, 2
TILE = 512
# The seat below the middle of a figure in the clips that sit, as in pkg/people/actor.blood.
SEATS = {"woman": 0.455, "man": 0.442}


class Clip:
    """A clip of assets/people, with places and turns for the bones of a skeleton."""

    def __init__(self, std, name):
        path = std.folder / "clips" / f"{'f' if std.like == 'woman' else 'm'}_{name}.gltf"
        g, _, read = load_gltf(path)
        x = g["animations"][0]
        self.std, self.speed = std, x.get("extras", {}).get("speed", 0.0)
        self.times = read(x["samplers"][0]["input"])[:, 0].astype(float)
        self.move = np.repeat(std.beside[None], len(self.times), 0)
        self.turn = np.repeat(std.local[None], len(self.times), 0)
        for c in x["channels"]:
            name = g["nodes"][c["target"]["node"]]["name"]
            if name not in std.index:
                continue
            out, i = read(x["samplers"][c["sampler"]]["output"]).astype(float), std.index[name]
            if c["target"]["path"] == "translation":
                self.move[:, i] = out
            else:
                self.turn[:, i] = Rotation.from_quat(out).as_matrix()
        if self.speed > 0:
            # The way that the clip walks goes out of it, as the engine does it.
            way = (self.move[-1, 0] - self.move[0, 0]) * [1, 0, 1]
            self.move[:, 0] -= way * np.linspace(0, 1, len(self.times))[:, None]

    def root_to(self, beside, bone, k=0):
        """How far a bone is below the root at a moment, for bones that are `beside` their parents."""
        moved = np.where(np.arange(len(beside))[:, None] == 0, beside, beside + (self.move[k] - self.std.beside))
        at, _ = self.std.placed(self.turn[k], moved)
        return at[0, 1] - at[bone, 1]

    def pose(self, fitted, k):
        """Where the bones of a figure are at a moment, and how they are turned."""
        return self.std.placed(self.turn[k], self.move[k] * fitted.size + fitted.shifts)


def skinned(fitted, at, turns):
    """Where the vertices and normals are in a pose."""
    m = np.zeros((len(at), 3, 4))
    m[:, :, :3] = np.einsum("nab,nbc->nac", turns, fitted.inverse[:, :3, :3])
    m[:, :, 3] = np.einsum("nab,nb->na", turns, fitted.inverse[:, :3, 3]) + at
    top = np.argsort(-fitted.weights, 1)[:, :4]
    w = np.take_along_axis(fitted.weights, top, 1)
    w = w / np.maximum(w.sum(1, keepdims=True), 1e-9)
    whole = np.einsum("nk,nkab->nab", w, m[top])
    b = fitted.body
    pos = np.einsum("nab,nb->na", whole[:, :, :3], b.pos) + whole[:, :, 3]
    nor = np.einsum("nab,nb->na", whole[:, :, :3], b.nor)
    return pos, nor / np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)


def slide(fitted, clip):
    """How many centimeters a foot slips on the ground in one step of a walk, for someone as fast as the engine has them go."""
    std, out = fitted.std, []
    at = np.array([clip.pose(fitted, k)[0] for k in range(len(clip.times))])
    dt, speed = clip.times[1] - clip.times[0], clip.speed * fitted.size
    for s in "LR":
        ball = at[:, std.index[f"{s} Toe0"]]
        low = ball[:, 1] < ball[:, 1].min() + 0.02 * fitted.size
        ahead = np.diff(ball[:, 2]) + speed * dt
        aside = np.diff(ball[:, 0])
        held = low[1:] & low[:-1]
        out.append(np.hypot(ahead[held], aside[held]).sum())
    return float(np.mean(out) * 100)


@numba.njit(cache=True, fastmath=True)
def paint(p, n, uv, tris, looks, tiles, cut, light, width, height):
    """Draws triangles seen from far away. `p` has pixels in x and y and the depth in z. Tiles are the pictures of materials."""
    depth = np.full((height, width), 1e9, np.float32)
    out = np.full((height, width, 3), 236.0, np.float32)
    size = tiles.shape[1]
    for f in range(len(tris)):
        a, b, c = p[tris[f, 0]], p[tris[f, 1]], p[tris[f, 2]]
        area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(area) < 1e-9:
            continue
        x0, x1 = max(int(math.floor(min(a[0], b[0], c[0]))), 0), min(int(math.ceil(max(a[0], b[0], c[0]))), width - 1)
        y0, y1 = max(int(math.floor(min(a[1], b[1], c[1]))), 0), min(int(math.ceil(max(a[1], b[1], c[1]))), height - 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + 0.5 - a[0], y + 0.5 - a[1]
                u = (px * (c[1] - a[1]) - (c[0] - a[0]) * py) / area
                v = ((b[0] - a[0]) * py - px * (b[1] - a[1])) / area
                if u < 0 or v < 0 or u + v > 1:
                    continue
                z = a[2] + (b[2] - a[2]) * u + (c[2] - a[2]) * v
                if z >= depth[y, x]:
                    continue
                w = 1 - u - v
                s = uv[tris[f, 0], 0] * w + uv[tris[f, 1], 0] * u + uv[tris[f, 2], 0] * v
                t = uv[tris[f, 0], 1] * w + uv[tris[f, 1], 1] * u + uv[tris[f, 2], 1] * v
                tx, ty = int((s - math.floor(s)) * size) % size, int((t - math.floor(t)) * size) % size
                look = looks[f]
                if tiles[look, ty, tx, 3] < cut[look]:
                    continue
                depth[y, x] = z
                nx = n[tris[f, 0], 0] * w + n[tris[f, 1], 0] * u + n[tris[f, 2], 0] * v
                ny = n[tris[f, 0], 1] * w + n[tris[f, 1], 1] * u + n[tris[f, 2], 1] * v
                nz = n[tris[f, 0], 2] * w + n[tris[f, 1], 2] * u + n[tris[f, 2], 2] * v
                if nz < 0:
                    nx, ny, nz = -nx, -ny, -nz
                much = 0.45 + 0.62 * max(nx * light[0] + ny * light[1] + nz * light[2], 0.0)
                for k in range(3):
                    out[y, x, k] = min(tiles[look, ty, tx, k] * much, 255.0)
    return out


LIGHT = np.array([0.35, 0.55, 0.76])


def tiles_of(looks):
    """The pictures of materials, all of one size, and the least alpha that is seen of each."""
    out, cut = np.full((len(looks) + 1, TILE, TILE, 4), 200, np.uint8), np.zeros(len(looks) + 1)
    for i, look in enumerate(looks):
        img = look.base.convert("RGBA").resize((TILE, TILE), Image.BILINEAR) if look.base is not None else Image.new("RGBA", (TILE, TILE), (255, 255, 255, 255))
        a = np.asarray(img).astype(np.float32)
        shown = np.clip(np.array(look.color[:3], float), 0, 1) ** (1 / 2.2)
        a = np.concatenate([a[..., :3] * shown, a[..., 3:] * look.color[3]], 2)
        out[i] = np.clip(a, 0, 255)
        cut[i] = 0 if look.alpha == "OPAQUE" else 90
    return out, cut


def view(fitted, pos, nor, tiles, cut, seen_from, scale):
    """A picture of a body from the front or the side, whose feet are near the lower edge."""
    b, w, h = fitted.body, WIDE * SHARP, HIGH * SHARP
    if seen_from == "side":
        pos, nor = pos[:, [2, 1, 0]] * [1, 1, -1], nor[:, [2, 1, 0]] * [1, 1, -1]
        # Seen from its right, the figure looks to the right of the picture.
    p = np.stack([w / 2 + pos[:, 0] * scale * SHARP, h - 34 * SHARP - pos[:, 1] * scale * SHARP, -pos[:, 2] * scale * SHARP], 1)
    looks = np.where(b.look < 0, len(tiles) - 1, b.look)
    return paint(p.astype(np.float32), nor.astype(np.float32), b.uv.astype(np.float32), b.tris.astype(np.int64), looks.astype(np.int64), tiles, cut.astype(np.float32), LIGHT.astype(np.float32), w, h)


def highest_hand(fitted, clip):
    hand = fitted.std.index["R Hand"], fitted.std.index["L Hand"]
    return max(range(0, len(clip.times), 3), key=lambda k: max(clip.pose(fitted, k)[0][h][1] for h in hand))


def farthest_step(fitted, clip):
    a, b = fitted.std.index["L Foot"], fitted.std.index["R Foot"]
    return max(range(0, len(clip.times)), key=lambda k: (lambda at: at[a][2] - at[b][2])(clip.pose(fitted, k)[0]))


POSES = (("rest", None), ("walk", "walk_neutral_01"), ("run", "run_neutral"), ("sit", "sit_chair_idle_neutral_01"), ("talk", "gestic_talk_neutral_01"), ("wave", "wave_01"))


def sheet(fitted, path):
    """Writes a picture of the figure in all poses, from the front above and from the side below."""
    std, looks = fitted.std, fitted.body.looks
    tiles, cut = tiles_of(looks)
    scale = (HIGH - 60) / max(fitted.body.height * 1.12, 0.1)
    out = Image.new("RGB", (WIDE * len(POSES), HIGH * 2), (236, 236, 236))
    pen, font = ImageDraw.Draw(out), ImageFont.load_default(18)
    lowest = {}
    for i, (label, name) in enumerate(POSES):
        if name is None:
            at, turns = std.placed(std.local, fitted.beside)
        else:
            clip = Clip(std, name)
            k = highest_hand(fitted, clip) if label == "wave" else farthest_step(fitted, clip) if label in ("walk", "run") else len(clip.times) // 3
            at, turns = clip.pose(fitted, k)
        pos, nor = skinned(fitted, at, turns)
        up = 0.0
        if label == "sit":
            # A chair is as high as the shins are long.
            up = max(-float(pos[:, 1].min()), 0.0)
            pos[:, 1] += up
        lowest[label] = float(pos[:, 1].min())
        for row, side in enumerate(("front", "side")):
            a = view(fitted, pos, nor, tiles, cut, side, scale)
            h, w = a.shape[:2]
            small = a.reshape(h // SHARP, SHARP, w // SHARP, SHARP, 3).mean((1, 3))
            out.paste(Image.fromarray(small.astype(np.uint8)), (i * WIDE, row * HIGH))
            ground = (row + 1) * HIGH - 34
            pen.line([(i * WIDE + 8, ground), ((i + 1) * WIDE - 8, ground)], fill=(120, 120, 120))
            if label == "sit":
                high = (SEATS[std.like] * fitted.size + fitted.shifts[0][1] + up) * scale
                pen.line([(i * WIDE + 60, ground - high), ((i + 1) * WIDE - 60, ground - high)], fill=(190, 120, 90))
            pen.text((i * WIDE + 10, ground + 8), f"{label}, {side}", fill=(40, 40, 40), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
    return lowest
