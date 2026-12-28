"""Writes an animal or another creature as a figure of a game: its skin, its bones and its clips in one glTF file, and creature.json
with what pkg/people/creature.blood and the scripts have to know about its body."""
import json
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation

import figure_look
import figure_sheet
from creature import GAITS, rigid
from figure_look import Group

FUR = re.compile(r"fur|hair|mane|coat|wolf|fox|dog|cat|bear", re.IGNORECASE)


class Bones:
    """The skeleton in the form that figure_look.save takes."""

    def __init__(self, tree, local):
        self.names, self.like, self.parents = tree.names, "man", tree.parents
        self.nodes = [{"name": n, "rotation": Rotation.from_matrix(local[i]).as_quat().tolist()} for i, n in enumerate(tree.names)]
        for i, p in enumerate(tree.parents):
            if p >= 0:
                self.nodes[p].setdefault("children", []).append(i)


class Beast:
    """A creature in the form that figure_look.save and figure_sheet take."""

    def __init__(self, own):
        self.own, self.body, self.weights = own, own.body, own.weights
        self.body.pos, self.body.nor, self.body.height = own.pos, own.nor, own.height
        rest = own.rest
        parents = own.tree.parents
        beside = np.array([rest[i] if p < 0 else np.linalg.inv(rest[p]) @ rest[i] for i, p in enumerate(parents)])
        self.beside = beside[:, :3, 3]
        self.std = Bones(own.tree, beside[:, :3, :3])
        self.inverse = np.linalg.inv(rest)
        self.size, self.shifts, self.face = 1.0, np.zeros((len(rest), 3)), 1.0


class Track:
    """A clip that goes into the file of the figure."""

    def __init__(self, own, movement):
        parents = own.tree.parents
        self.name, self.seconds, self.speed = movement.label, movement.seconds, movement.speed
        at = movement.at
        self.local = np.stack([at[:, i] if p < 0 else np.linalg.inv(at[:, p]) @ at[:, i] for i, p in enumerate(parents)], 1)

    def put(self, g, fitted):
        frames, bones = self.local.shape[:2]
        times = np.linspace(0, self.seconds, frames)
        of_time = g.floats(times[:, None], "SCALAR", {"min": [0.0], "max": [float(self.seconds)]})
        samplers, channels = [], []

        def add(node, path, values, kind):
            samplers.append({"input": of_time, "output": g.floats(values, kind)})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": path}})

        for i in range(bones):
            q = Rotation.from_matrix(self.local[:, i, :3, :3]).as_quat()
            # The shorter way from each moment to the next.
            flips = np.cumprod(np.concatenate([[1.0], np.where(np.sum(q[1:] * q[:-1], 1) < 0, -1.0, 1.0)]))
            add(i, "rotation", q * flips[:, None], "VEC4")
            place = self.local[:, i, :3, 3]
            if np.abs(place - fitted.beside[i]).max() > 0.0005 * fitted.body.height:
                add(i, "translation", place, "VEC3")
        g.g.setdefault("animations", []).append({"name": self.name, "samplers": samplers, "channels": channels, "extras": {"speed": self.speed}})


def groups_of(fitted, fur):
    """The skin in parts of one material each. Those that are fur are lit as hair is."""
    b, out = fitted.body, []
    for k in np.unique(b.look):
        look = b.looks[k] if k >= 0 else None
        tris = b.tris[b.look == k]
        if look is None or look.base is None:
            out += figure_look.plain_groups(fitted, [(look, tris)], None)
            for g in out[-1:]:
                g.layer = ""
            continue
        name = look.name
        layer = "eyes" if re.search(figure_look.EYES, name.lower()) else "hair" if fur and FUR.search(name) else ""
        g = Group(layer, tris, b.uv[tris], look)
        figure_look.finish(fitted, g, None)
        if layer == "" and g.gloss is not None:
            # Hide and feathers have the roughness that their file gives them.
            g.gloss, g.layer = None, ""
            g.roughness = float(np.clip(look.roughness, 0.45, 1.0))
        out.append(g)
    return out


def facts(own, kind):
    """What the engine and the scripts know about a body."""
    at = own.rest[:, :3, 3]
    head = np.isin(own.main, np.flatnonzero(own.tree.below(own.head)))
    face = own.pos[head] if head.any() else at[[own.head]]
    long = np.ptp(face[:, 2])
    snout = face[face[:, 2] >= face[:, 2].max() - 0.2 * long]
    mouth = np.array([0.0, np.percentile(snout[:, 1], 30), snout[:, 2].max() - 0.12 * long])
    names = own.tree.names
    eyes = [i for i, n in enumerate(names) if re.search(r"eye|\baug", n, re.IGNORECASE) and not re.search(r"lid|brow|braun", n, re.IGNORECASE)]
    eye = at[eyes].mean(0) if eyes else np.array([0.0, np.percentile(face[:, 1], 70), np.percentile(face[:, 2], 60)])
    trunk = np.isin(own.main, [*own.spine, own.hips, own.chest])
    wide = float(np.ptp(own.pos[trunk, 0])) if trunk.any() else float(np.ptp(own.pos[:, 0]))
    back = np.linalg.inv(own.rest[own.head])
    return {
        "kind": kind, "height": own.height, "shoulder": own.shoulder, "long": float(np.ptp(own.pos[:, 2])), "wide": wide,
        "reach": float(mouth[2] - at[[own.hips, own.chest], 2].mean()),
        "eyes": [float(x) for x in (back[:3, :3] @ (eye - at[own.head]))], "eye_height": float(eye[1]), "mouth": [float(x) for x in back[:3, :3] @ (mouth - at[own.head])],
        "hips": own.hips, "chest": own.chest, "spine": own.spine, "neck": own.neck, "head": own.head, "jaw": own.jaw, "tail": own.tail,
        "legs": [{"bones": leg.bones, "bend": leg.bend or [], "sole": [float(x) for x in leg.sole]} for leg in own.legs],
        "wings": len(own.wings) > 1,
        "clips": [{"name": m.label, "does": m.role, "seconds": m.seconds, "speed": m.speed, "lead": m.lead, "loops": m.loops} for m in own.clips],
    }


def write(own, to, name, kind, fur):
    fitted = Beast(own)
    groups = groups_of(fitted, fur)
    counts = figure_look.save(fitted, groups, to, name, [Track(own, m) for m in own.clips])
    (to / "creature.json").write_text(json.dumps(facts(own, kind), default=lambda x: x.item()) + "\n")
    return fitted, counts


def sheet(own, fitted, path):
    """Draws a moment of each clip from the side, and of those that walk three moments, with the soles that touch the ground."""
    shown = [("rest", own.rest)]
    for m in own.clips:
        n = len(m.at)
        for k in ((0, n // 3, 2 * n // 3) if m.role in GAITS else (n // 2,)):
            shown.append((f"{m.label} {k / max(n - 1, 1) * m.seconds:.2f}", m.at[k]))
    shown = shown[:24]
    wide, high, row = 380, 300, 6
    rows = (len(shown) + row - 1) // row
    out = Image.new("RGB", (wide * min(row, len(shown)), high * rows), (236, 236, 236))
    pen, font = ImageDraw.Draw(out), ImageFont.load_default(15)
    tiles, cut = figure_sheet.tiles_of(own.body.looks)
    b = own.body
    looks = np.where(b.look < 0, len(tiles) - 1, b.look)
    scale = min((wide - 40) / (np.ptp(own.pos[:, 2]) * 1.25), (high - 60) / (own.height * 1.15)) * 2
    for i, (label, at) in enumerate(shown):
        pos, nor = figure_sheet.skinned(fitted, at[:, :3, 3], rigid(at)[:, :3, :3])
        pos, nor = pos[:, [2, 1, 0]] * [1, 1, -1], nor[:, [2, 1, 0]] * [1, 1, -1]
        p = np.stack([wide + pos[:, 0] * scale, high * 2 - 60 - pos[:, 1] * scale, -pos[:, 2] * scale], 1)
        a = figure_sheet.paint(p.astype(np.float32), nor.astype(np.float32), b.uv.astype(np.float32), b.tris.astype(np.int64), looks.astype(np.int64), tiles, cut.astype(np.float32), figure_sheet.LIGHT.astype(np.float32), wide * 2, high * 2)
        x, y = i % row * wide, i // row * high
        out.paste(Image.fromarray(a.reshape(high, 2, wide, 2, 3).mean((1, 3)).astype(np.uint8)), (x, y))
        pen.line([(x + 6, y + high - 30), (x + wide - 6, y + high - 30)], fill=(120, 120, 120))
        pen.text((x + 8, y + high - 24), label, fill=(40, 40, 40), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
