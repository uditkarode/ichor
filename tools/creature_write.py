"""Writes an animal or another creature as a figure of a game: its skin, its bones and its clips in one glTF file, and creature.json
with what pkg/people/creature.blood and the scripts have to know about its body."""
import json
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation

import figure_look
import figure_sheet
from creature import moved, rigid
from creature_file import GAITS
from figure_look import Group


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
        self.name, self.seconds, self.extras = movement.label, movement.seconds, {"does": movement.does, "speed": movement.speed, "loops": movement.loops}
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
        g.g.setdefault("animations", []).append({"name": self.name, "samplers": samplers, "channels": channels, "extras": self.extras})


def painted(b, tris, color):
    """A picture with a block for each color that triangles without a picture have, and where each triangle is in it."""
    own = np.repeat(np.array(color[:3], float)[None], len(tris), 0) * (b.color[tris].mean(1)[:, :3] if b.colored else 1.0)
    colors, which = np.unique(np.round(np.clip(own, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8), axis=0, return_inverse=True)
    which = which.ravel()
    wide = 2 ** math.ceil(math.log2(max(math.sqrt(len(colors)), 1)))
    blocks = np.resize(colors, (wide * wide, 3)).reshape(wide, wide, 3)
    uv = np.stack([(which % wide + 0.5) / wide, (which // wide + 0.5) / wide], 1)
    return Image.fromarray(np.repeat(np.repeat(blocks, 8, 0), 8, 1)), np.repeat(uv[:, None], 3, 1)


def group_of(b, tris, look, word):
    """The triangles of one material as a material of the figure. `word` is what the file of the animal says that it is."""
    g = Group(word, tris, b.uv[tris], look)
    if look is None or look.base is None:
        img, g.uv = painted(b, tris, look.color if look else [1, 1, 1])
    else:
        img = figure_look.colored(look)
    g.base = img.convert("RGB")
    if look is None:
        return g
    g.two_sided = look.two_sided
    if look.alpha != "OPAQUE" and "A" in img.getbands() and (np.asarray(img.getchannel("A")) < 128).any():
        # Fur and feathers are never glass, so what can't be seen of them is a hole.
        g.base, g.alpha = figure_look.filled(img), look.alpha if word == "thing" else "MASK"
    if look.normal is not None and word not in ("eyes", "hair"):
        g.normal = figure_look.power(look.normal.convert("RGB"))
    # Exporters leave out what is no metal, and glTF takes that for metal, so only things are believed.
    metal = look.metallic if word == "thing" else 0.0
    g.metallic, g.roughness = metal, look.roughness
    g.passes = look.passes if word == "thing" else 0.0
    if look.rough is not None or (look.metal is not None and metal):
        shape = look.rough or look.metal
        channel = lambda img, much: Image.new("L", shape.size, 255) if img is None or not much else img.convert("L").resize(shape.size)
        g.metal_rough = figure_look.power(Image.merge("RGB", (Image.new("L", shape.size), channel(look.rough, 1), channel(look.metal, metal))))
    if word in ("eyes", "thing") and max(look.glow) > 0:
        g.emissive = figure_look.power(look.emissive.convert("RGB"), 1024) if look.emissive is not None else Image.new("RGB", (4, 4), (255, 255, 255))
        g.glow = [float(x) for x in look.glow]
    return g


def groups_of(own):
    b, out = own.body, []
    for k in np.unique(b.look):
        look = b.looks[k] if k >= 0 else None
        out.append(group_of(b, b.tris[b.look == k], look, own.words[k]))
    return out


def spot(own, told):
    """The middle of some bones, or a place of the file, on the creature."""
    return own.rest[[own.tree.slot[n] for n in told], :3, 3].mean(0) if isinstance(told, list) else moved(own.to, told)


def facts(own):
    """What the engine and the scripts know about a body, as `CreatureFacts` in pkg/people/creature.blood reads it."""
    at = own.rest[:, :3, 3]
    eyes, mouth = spot(own, own.told.eyes), spot(own, own.told.mouth)
    trunk = np.isin(own.main, [*own.spine, own.hips, own.chest])
    on_head = lambda p: [float(x) for x in own.rest[own.head][:3, :3].T @ (p - at[own.head])]
    return {
        "height": own.height, "shoulder": own.shoulder, "long": float(np.ptp(own.pos[:, 2])), "wide": float(np.ptp(own.pos[trunk, 0])),
        "reach": float(mouth[2] - at[[own.hips, own.chest], 2].mean()),
        "eyes": on_head(eyes), "eye_height": float(eyes[1]), "mouth": on_head(mouth), "hips_height": float(at[own.hips, 1]),
        "hips": own.hips, "chest": own.chest, "spine": own.spine, "neck": own.neck, "head": own.head, "jaw": own.jaw, "tail": own.tail, "wings": bool(own.wings),
        "legs": [{"front": leg.front, "bones": leg.bones, "bend": leg.joints or [], "ahead": leg.ahead, "sole": [float(x) for x in leg.sole]} for leg in own.legs],
        "speeds": own.told.speeds,
        "clips": [{"name": m.label, "does": m.does, "seconds": m.seconds, "speed": m.speed, "lead": m.lead(), "loops": m.loops, "eyes": m.eyes(np.array(on_head(eyes))), "contacts": m.contacts()} for m in own.clips],
    }


def write(own, to, name):
    fitted = Beast(own)
    about = {"about": own.told.about, "source": own.told.source, "license": own.told.license}
    counts = figure_look.save(fitted, groups_of(own), to, name, [Track(own, m) for m in own.clips], about=about)
    (to / "creature.json").write_text(json.dumps(facts(own), default=lambda x: x.item()) + "\n")
    return fitted, counts


def sheet(own, fitted, path):
    """Draws a moment of each clip from the side, and of those that walk three moments, with the soles that touch the ground. How it
    stands comes first, with its eyes in red and its mouth in blue."""
    shown = [("rest", own.rest)]
    for m in own.clips:
        n = len(m.at)
        for k in ((0, n // 3, 2 * n // 3) if m.does in GAITS else (n // 2,)):
            shown.append((f"{m.label} {k / max(n - 1, 1) * m.seconds:.2f}", m.at[k]))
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
        if i == 0:
            for told, color in ((own.told.eyes, (220, 30, 30)), (own.told.mouth, (30, 70, 230))):
                _, up, ahead = spot(own, told)
                pen.circle((x + (wide + ahead * scale) / 2, y + (high * 2 - 60 - up * scale) / 2), 3, fill=color)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)
