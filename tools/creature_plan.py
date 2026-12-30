"""Draws a model of an animal as its file has it, so that somebody can see which bone is which and what each clip does, and write it
into NAME.animal.json."""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import figure_fit
import figure_sheet
from creature import moved

SIZE, EDGE = 1100, 60
WIDE, HIGH, MOMENTS = 340, 280, 6
# Where each view is from, with what goes to the right, up, and away from there.
VIEWS = (("from +z", (0, 1.0), (1, 1.0), (2, -1.0)), ("from +x", (2, -1.0), (1, 1.0), (0, -1.0)), ("from above", (0, 1.0), (2, -1.0), (1, -1.0)))


class Raw:
    """The skin of a model on all of its nodes."""

    def __init__(self, model):
        self.model, self.body = model, figure_fit.joined(model)
        places, _ = figure_fit.bound(model)
        self.every = np.array([figure_fit.beside(model, places, i) for i in range(len(model.names))])
        self.back = np.linalg.inv(self.every)
        self.used = {int(i) for i in figure_fit.used_nodes(self.body, len(model.names))}
        self.tiles, self.cut = figure_sheet.tiles_of(self.body.looks)

    def at(self, world):
        b, m = self.body, world @ self.back
        whole = np.einsum("nk,nkab->nab", b.much / np.maximum(b.much.sum(1, keepdims=True), 1e-9), m[b.on.astype(int)])
        nor = np.einsum("nab,nb->na", whole[:, :3, :3], b.nor)
        return moved(whole, b.pos), nor / np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)

    def paint(self, pos, nor, view, wide, high, middle, scale):
        """The skin from one side, with `middle` in the middle of the picture."""
        b, (_, *axes) = self.body, view
        p, n = (np.stack([x[:, k] * s for k, s in axes], 1) for x in (pos - middle, nor))
        p = np.stack([wide / 2 + p[:, 0] * scale, high / 2 - p[:, 1] * scale, p[:, 2] * scale], 1)
        looks = np.where(b.look < 0, len(self.tiles) - 1, b.look)
        light = figure_sheet.LIGHT * [1, 1, 1]
        a = figure_sheet.paint(p.astype(np.float32), (n * [1, 1, -1]).astype(np.float32), b.uv.astype(np.float32), b.tris.astype(np.int64), looks.astype(np.int64), self.tiles, self.cut.astype(np.float32), light.astype(np.float32), wide, high)
        return Image.fromarray(a.astype(np.uint8))

    def carried(self):
        """The nodes that move the skin, and those that these hang on."""
        out = set()
        for i in self.used:
            while i is not None and i not in out:
                out.add(i)
                i = self.model.parents[i]
        return sorted(out)


def step_of(size):
    """A round length of which about eight fit into a size."""
    raw = size / 8
    ten = 10.0 ** math.floor(math.log10(raw))
    return next(ten * k for k in (1, 2, 5, 10) if ten * k >= raw)


def bones(raw, path):
    """Draws the poses in which the model comes from three sides, with the number of each bone and the lengths of the file."""
    model = raw.model
    first = next(iter(sorted(raw.used)))
    poses = [("bind", model.world[first] @ raw.back[first] @ raw.every), ("file", model.world)]
    if np.abs(raw.at(poses[0][1])[0] - raw.at(poses[1][1])[0]).max() < 0.002 * np.ptp(raw.body.pos):
        poses = [("bind and file", model.world)]
    out = Image.new("RGB", (SIZE * len(VIEWS), SIZE * len(poses)), (236, 236, 236))
    pen, font, small = ImageDraw.Draw(out), ImageFont.load_default(18), ImageFont.load_default(12)
    for row, (label, world) in enumerate(poses):
        pos, nor = raw.at(world)
        low, high = pos.min(0), pos.max(0)
        middle, scale = (low + high) / 2, (SIZE - 2 * EDGE) / (high - low).max()
        step = step_of((high - low).max())
        joints = np.array([(world[i] @ raw.back[i] @ raw.every[i])[:3, 3] for i in range(len(model.names))])
        for column, view in enumerate(VIEWS):
            x0, y0 = column * SIZE, row * SIZE
            out.paste(Image.blend(raw.paint(pos, nor, view, SIZE, SIZE, middle, scale), Image.new("RGB", (SIZE, SIZE), (236, 236, 236)), 0.45), (x0, y0))
            name, (across, sx), (up, sy), _ = view
            on = lambda p: (x0 + SIZE / 2 + (p[across] - middle[across]) * sx * scale, y0 + SIZE / 2 - (p[up] - middle[up]) * sy * scale)
            for axis in (across, up):
                for k in range(math.ceil(low[axis] / step), math.floor(high[axis] / step) + 1):
                    p = middle.copy()
                    p[axis] = k * step
                    x, y = on(p)
                    if axis == across:
                        pen.line([(x, y0 + 30), (x, y0 + SIZE - 30)], fill=(205, 205, 205))
                        pen.text((x + 2, y0 + SIZE - 28), f"{'xyz'[axis]} {k * step:.4g}", fill=(90, 90, 90), font=small)
                    else:
                        pen.line([(x0 + 30, y), (x0 + SIZE - 30, y)], fill=(205, 205, 205))
                        pen.text((x0 + 4, y - 14), f"{'xyz'[axis]} {k * step:.4g}", fill=(90, 90, 90), font=small)
            taken = []
            for i in raw.carried():
                x, y = on(joints[i])
                if model.parents[i] is not None and model.parents[i] in raw.used:
                    pen.line([on(joints[model.parents[i]]), (x, y)], fill=(40, 90, 200), width=2)
                pen.circle((x, y), 3, fill=(210, 40, 40) if i in raw.used else (150, 150, 150))
                if all(abs(x - a) > 20 or abs(y - b) > 12 for a, b in taken):
                    taken.append((x, y))
                    pen.text((x + 4, y - 13), str(i), fill=(20, 20, 20), font=small)
            pen.text((x0 + 8, y0 + 6), f"{label}, {name}", fill=(20, 20, 20), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)


def clips(raw, all_, path):
    """Draws moments of each clip, from the side from which the model is longest."""
    rest, _ = raw.at(raw.model.world)
    view = VIEWS[1] if np.ptp(rest[:, 2]) >= np.ptp(rest[:, 0]) else VIEWS[0]
    out = Image.new("RGB", (WIDE * MOMENTS, HIGH * len(all_)), (236, 236, 236))
    pen, font = ImageDraw.Draw(out), ImageFont.load_default(14)
    for row, clip in enumerate(all_):
        times = [clip.seconds * k / MOMENTS for k in range(MOMENTS)]
        poses = [raw.at(clip.between(t, t)[0]) for t in times]
        size = max(max(np.ptp(p[:, view[1][0]]) / (WIDE - 30), np.ptp(p[:, 1]) / (HIGH - 60)) for p, _ in poses)
        ground = min(p[:, 1].min() for p, _ in poses)
        for column, (t, (pos, nor)) in enumerate(zip(times, poses)):
            middle = (pos.min(0) + pos.max(0)) / 2
            middle[1] = ground + (HIGH / 2 - 34) * size
            out.paste(raw.paint(pos, nor, view, WIDE, HIGH, middle, 1 / size), (column * WIDE, row * HIGH))
            pen.text((column * WIDE + 6, (row + 1) * HIGH - 22), f"{clip.name} {t:.2f} s", fill=(30, 30, 30), font=font)
        pen.line([(4, (row + 1) * HIGH - 34), (WIDE * MOMENTS - 4, (row + 1) * HIGH - 34)], fill=(120, 120, 120))
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
