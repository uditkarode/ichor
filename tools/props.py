# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "meshoptimizer==0.2.30a0", "numba", "ufbx==0.0.13", "pillow", "numpy", "scipy"]
# ///
"""Collects the things that people leave on tables and in streets, in assets/props.

Run it with: uv run tools/props.py [NAME ...]
Each prop becomes assets/props/NAME/NAME.gltf in meters, with its origin on what it stands on and its front towards -z.
What it is and what its materials are comes from THINGS below and from tools/facts_props.txt. The table PROPS says about each
model what its file does not: which parts to take, how they lie, what is metal, glass or a wheel. Its names are those of the
file, and one that the file does not have is refused.
assets/props/list.txt has the size, the license and the maker of each. Downloads go to assets/cache/props, and a file that
is not the one listed here is refused.
"""
import concurrent.futures as futures
import ctypes
import hashlib
import importlib
import io
import json
import math
import pathlib
import re
import struct
import sys
import urllib.parse
import urllib.request
import zipfile

import meshoptimizer
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import facts  # noqa: E402
import glassware  # noqa: E402
from pack import Gltf, put, tangents, to_dds  # noqa: E402

CACHE = ROOT / "assets/cache/props"
OUT = ROOT / "assets/props"
# What can be seen in files of others, written down piece by piece: tools/labels/props/NAME.json.
LABELS = ROOT / "tools/labels/props"
OBJAVERSE = "https://huggingface.co/datasets/allenai/objaverse/resolve/d77892b9b88fbd7967754d6f022fe8fe2bec15a9/glbs/"
POLY_HAVEN = "https://dl.polyhaven.org/file/ph-assets/Models/"
CC0, CC_BY = "CC0", "CC BY 4.0"


# --- Reading models


class Look:
    """What a part is made of. `kind` is solid, holes, cover (a coverage, for decals) or glass. Glass is a thin pane, unless
    `depth` says how many meters of it give light its color. `index` is its index of refraction, and `around` that of what is
    on the other side of its surface. `coat` is the roughness of a layer of clear varnish on top, and `gloss` the share
    of its shine that wear has left. The rest is lost in the dirt. `glow` is the light of
    a lamp behind it, `lit` a picture of that light, and `shines` is "night" for what burns only then. `dust` is the share of it
    that dust covers where it faces up. A `drink` has neither dust nor marks of fingers on it."""

    def __init__(self, name, base=(0.8, 0.8, 0.8), rough=0.5, metal=0.0, kind="solid", color=None, orm=None, normal=None, two=False, depth=0.0, index=1.5, around=1.0, coat=None, gloss=1.0, glow=None, lit=None, shines=None, dust=0.0, drink=False):
        self.name, self.base, self.rough, self.metal, self.kind = name, tuple(base), rough, metal, kind
        self.color, self.orm, self.normal, self.two, self.depth, self.index, self.around, self.coat, self.gloss = color, orm, normal, two, depth, index, around, coat, gloss
        self.glow, self.lit, self.shines, self.dust, self.drink = glow, lit, shines, dust, drink


class Part:
    """Triangles of one look. `node` is the name of the node that they come from, and `wheel` the number of the wheel that they are
    a part of."""

    def __init__(self, look, pos, nor, uv, tris, node="", wheel=None):
        self.look, self.pos, self.nor, self.uv, self.tris, self.node, self.wheel = look, pos, nor, uv, tris, node, wheel


def fetch(name, urls, sha):
    """Downloads files into a directory of their own. `sha` is that of all of them, one after the other."""
    to = CACHE / name
    to.mkdir(parents=True, exist_ok=True)
    paths = []
    for url, local in urls:
        path = to / local
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"}), timeout=600) as r:
                put(path, r.read())
        paths.append(path)
    got = hashlib.sha256(b"".join(p.read_bytes() for p in paths)).hexdigest()
    if sha != got:
        raise SystemExit(f"{name}: the files changed, their sha256 is {got}")
    return paths


SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}


def local_matrix(n):
    if "matrix" in n:
        return np.array(n["matrix"], np.float64).reshape(4, 4).T
    x, y, z, w = n.get("rotation", (0, 0, 0, 1))
    turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = turn * np.array(n.get("scale", (1, 1, 1)))
    m[:3, 3] = n.get("translation", (0, 0, 0))
    return m


def normals(pos, tris):
    n = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    _, same = np.unique(np.round(pos, 6), axis=0, return_inverse=True)
    out = np.zeros((same.max() + 1, 3))
    for k in range(3):
        np.add.at(out, same.ravel()[tris[:, k]], n)
    return unit(out[same.ravel()])


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def linear(a):
    return (np.asarray(a.convert("RGB")).astype(np.float32) / 255.0) ** 2.2


def picture(a, srgb=False):
    a = np.clip(a, 0, 1)
    return Image.fromarray(((a ** (1 / 2.2) if srgb else a) * 255 + 0.5).astype(np.uint8))


def green_down(img):
    """A normal map whose green points down in the picture, with it turned up, as glTF has it."""
    r, g, b = img.convert("RGB").split()
    return Image.merge("RGB", (r, ImageChops.invert(g), b))


def known(names, have, what, of):
    """Refuses names that a file does not have."""
    if missing := [n for n in names if n not in have]:
        raise SystemExit(f"{of}: there is no {what} {', '.join(missing)}. The file has {', '.join(dict.fromkeys(have))}")


def left_out(g, drawn):
    """What a file says about the look or the shape of a model that `read_model` does not take, and how many have it. `drawn` has its
    nodes with a mesh, each with one of the primitives there."""
    who = {}

    def tell(what, kind, number):
        who.setdefault((what, kind), set()).add(number)

    pictures = {}
    for i in sorted({p["material"] for _, p in drawn}):
        m = g["materials"][i]
        more = dict(m.get("extensions", {}))
        color = more.pop("KHR_materials_pbrSpecularGlossiness", m.get("pbrMetallicRoughness", {}))
        pictures[i] = [x for x in (*color.values(), m.get("normalTexture")) if isinstance(x, dict)]
        for name in more:
            tell(name, "material", i)
        if any(m.get("emissiveFactor", ())):
            tell("emissiveTexture" if "emissiveTexture" in m else "emissiveFactor", "material", i)
        if "occlusionTexture" in m:
            tell("occlusionTexture", "material", i)
        if m.get("normalTexture", {}).get("scale", 1) != 1:
            tell("scale of normalTexture", "material", i)
        if m.get("alphaMode") == "MASK" and m.get("alphaCutoff", 0.5) != 0.5:
            tell("alphaCutoff", "material", i)
        if m.get("alphaMode") in ("MASK", "BLEND") and color.get("diffuseFactor", color.get("baseColorFactor", [1] * 4))[3] != 1:
            tell("alpha of the color", "material", i)
        for x in pictures[i]:
            if x.get("texCoord", 0) != 0:
                tell("texCoord", "material", i)
            for name in x.get("extensions", {}):
                tell(name, "material", i)
    flat = 0
    for number, (i, p) in enumerate(drawn):
        if "skin" in g["nodes"][i]:
            tell("skin", "node", i)
        for name in g["nodes"][i].get("extensions", {}):
            tell(name, "node", i)
        for name in (*(k for k in ("targets",) if k in p), *(k for k in ("COLOR_0",) if k in p["attributes"]), *p.get("extensions", {})):
            tell(name, "mesh", number)
        flat += "TEXCOORD_0" not in p["attributes"] and len(pictures[p["material"]]) > 0
    many = lambda n, one, more: f"{n} {one if n == 1 else more}"
    lost = [f"{what} of {many(len(x), kind, 'meshes' if kind == 'mesh' else kind + 's')}" for (what, kind), x in who.items()]
    lost += [many(len(g["animations"]), "animation", "animations")] if g.get("animations") else []
    return "; ".join([f"left out: {', '.join(lost)}"] * bool(lost) + [f"{many(flat, 'mesh', 'meshes')} without TEXCOORD_0, so one spot of their pictures is all over them"] * bool(flat))


def read_model(path, of, metal={}, down=()):
    """The parts of a model, with a message about what else the file has. `metal` says for each material that has only the color of its
    shine whether it is metal: 1, 0, or two numbers where its picture tells that. These are shares of the light that meets a place head on:
    one that gives back up to the first is not metal, and one that gives back the second or more is. What is not metal gives back at most
    about 0.08, and metal more than 0.5. `down` names those whose normal map has its green pointing down, against the rule of glTF. `of` is
    the name of the model, for messages."""
    raw = path.read_bytes()
    if raw[:4] == b"glTF":
        size = struct.unpack("<I", raw[12:16])[0]
        g, blobs = json.loads(raw[20 : 20 + size]), [raw[28 + size :]]
    else:
        g = json.loads(raw)
        blobs = [(path.parent / urllib.parse.unquote(b["uri"])).read_bytes() for b in g["buffers"]]

    def values(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        kind, wide = np.dtype(TYPES[a["componentType"]]), SIZES[a["type"]]
        step = v.get("byteStride", kind.itemsize * wide)
        at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        out = np.ndarray((a["count"], wide), kind, blobs[v["buffer"]], at, (step, kind.itemsize)).copy()
        return out.astype(np.float64) / np.iinfo(kind).max if a.get("normalized") else out

    def image(ref):
        if ref is None:
            return None
        i = g["images"][g["textures"][ref["index"]]["source"]]
        if "uri" in i:
            return Image.open(path.parent / urllib.parse.unquote(i["uri"]))
        v = g["bufferViews"][i["bufferView"]]
        at = v.get("byteOffset", 0)
        return Image.open(io.BytesIO(blobs[v["buffer"]][at : at + v["byteLength"]]))

    names = [m.get("name") or f"number {i}, which has no name," for i, m in enumerate(g["materials"])]
    shiny = [n for n, m in zip(names, g["materials"]) if "KHR_materials_pbrSpecularGlossiness" in m.get("extensions", {})]
    known(down, [n for n, m in zip(names, g["materials"]) if "normalTexture" in m], "material with a normal map called", of)
    known(metal, shiny, "material with a color for its shine called", of)
    if silent := [n for n in shiny if n not in metal]:
        raise SystemExit(f"{of}: the file has only the color of the shine of {', '.join(silent)}. Say in `metal` of this model whether each is metal: 1, 0 or two numbers")
    if wrong := [n for n, said in metal.items() if said not in (0, 1) and not (isinstance(said, tuple) and len(said) == 2 and 0 <= said[0] < said[1] <= 1)]:
        raise SystemExit(f"{of}: `metal` says {metal[wrong[0]]!r} for {wrong[0]}. It can be 1, 0 or two numbers from 0 to 1, the smaller one first, like (0.12, 0.32)")

    looks = []
    for name, m in zip(names, g["materials"]):
        kind, two = {"OPAQUE": "solid", "MASK": "holes", "BLEND": "cover"}[m.get("alphaMode", "OPAQUE")], m.get("doubleSided", False)
        normal = image(m.get("normalTexture"))
        if name in down:
            normal = green_down(normal)
        old = m.get("extensions", {}).get("KHR_materials_pbrSpecularGlossiness")
        if old is None:
            p = m.get("pbrMetallicRoughness", {})
            looks.append(Look(name, p.get("baseColorFactor", (1, 1, 1))[:3], p.get("roughnessFactor", 1.0), p.get("metallicFactor", 1.0), kind, image(p.get("baseColorTexture")), image(p.get("metallicRoughnessTexture")), normal, two))
            continue
        diffuse, shine = np.array(old.get("diffuseFactor", (1, 1, 1, 1))[:3]), np.array(old.get("specularFactor", (1, 1, 1)))
        color, both = image(old.get("diffuseTexture")), image(old.get("specularGlossinessTexture"))
        gloss = old.get("glossinessFactor", 1.0)
        if both is None:
            if metal[name] not in (0, 1):
                raise SystemExit(f"{of}: {name} has no picture of its shine, so whether it is metal is 1 or 0, not {metal[name]!r}")
            looks.append(Look(name, shine if metal[name] else diffuse, 1.0 - gloss, metal[name], kind, None if metal[name] else color, None, normal, two))
            continue
        both = both.convert("RGBA")
        s = linear(both) * shine
        said = metal[name]
        share = np.clip((s.max(2) - said[0]) / (said[1] - said[0]), 0, 1) if isinstance(said, tuple) else np.full(s.shape[:2], float(said))
        paint = (linear(color.resize(both.size)) if color is not None else np.ones_like(s)) * diffuse
        out = picture(paint * (1 - share[..., None]) + s * share[..., None], True)
        if kind != "solid" and color is not None:
            out.putalpha(color.convert("RGBA").getchannel("A").resize(both.size))
        rough = 1.0 - np.asarray(both)[..., 3] / 255.0 * gloss
        looks.append(Look(name, (1, 1, 1), 1.0, 1.0, kind, out, picture(np.dstack([np.zeros_like(rough), rough, share])), normal, two))

    parts, drawn = [], []

    def walk(i, outer):
        n = g["nodes"][i]
        m = outer @ local_matrix(n)
        for p in g["meshes"][n["mesh"]]["primitives"] if "mesh" in n else []:
            if p.get("mode", 4) != 4 or "material" not in p:
                raise SystemExit(f"{of}: the node {n.get('name')} has {'a mesh without a material' if 'material' not in p else 'points, lines or strips'}, which this tool does not read")
            a = p["attributes"]
            pos = values(a["POSITION"]).astype(np.float64) @ m[:3, :3].T + m[:3, 3]
            tris = values(p["indices"]).astype(np.int64).reshape(-1, 3) if "indices" in p else np.arange(len(pos) // 3 * 3).reshape(-1, 3)
            if np.linalg.det(m[:3, :3]) < 0:
                tris = tris[:, ::-1]
            nor = unit(values(a["NORMAL"]).astype(np.float64) @ np.linalg.inv(m[:3, :3])) if "NORMAL" in a else normals(pos, tris)
            uv = values(a["TEXCOORD_0"]).astype(np.float64) if "TEXCOORD_0" in a else np.zeros((len(pos), 2))
            parts.append(Part(looks[p["material"]], pos, nor, uv, tris, n.get("name", "")))
            drawn.append((i, p))
        for c in n.get("children", []):
            walk(c, m)

    for i in g["scenes"][g["scene"]]["nodes"]:
        walk(i, np.eye(4))
    if lost := left_out(g, drawn):
        print(f"{of}, {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}: {lost}", flush=True)
    return parts


# --- Changing them


def turned(parts, x=0.0, y=0.0, z=0.0):
    """Turns parts by degrees around z, then x, then y."""
    cx, sx, cy, sy, cz, sz = (f(math.radians(a)) for a in (x, y, z) for f in (math.cos, math.sin))
    m = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]) @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    for p in parts:
        p.pos, p.nor = p.pos @ m.T, p.nor @ m.T
    return parts


def laid(parts, axes):
    """Turns parts so that these three directions of theirs become those to the right, up and to the back."""
    m = np.array(axes)
    for p in parts:
        p.pos, p.nor = p.pos @ m.T, p.nor @ m.T
    return parts


def without(parts, gone):
    """Takes triangles away: for the name of a node, the first and last number of each run of them."""
    known(gone, [p.node for p in parts], "node", "the list of triangles")
    for p in parts:
        keep = np.ones(len(p.tris), bool)
        for first, last in gone.get(p.node, ()):
            keep[first : last + 1] = False
        p.tris = p.tris[keep]
    return parts


def bounds(parts):
    used = [p.pos[p.tris.ravel()] for p in parts if len(p.tris)]
    return np.min([u.min(0) for u in used], 0), np.max([u.max(0) for u in used], 0)


def merged(parts):
    """One part for each look, and for each look of each wheel, without vertices that are the same."""
    out = {}
    for p in parts:
        out.setdefault((id(p.look), p.wheel), []).append(p)
    result = []
    for same in out.values():
        firsts, k = np.cumsum([0] + [len(p.pos) for p in same]), same[0].look
        if k.color is k.orm is k.normal is None:
            for p in same:
                p.uv = np.zeros_like(p.uv)
        pos, nor, uv = (np.concatenate([getattr(p, k) for p in same]) for k in ("pos", "nor", "uv"))
        tris = np.concatenate([p.tris + f for p, f in zip(same, firsts)])
        key = np.concatenate([np.round(pos, 6), np.round(nor, 3), np.round(uv, 5)], 1)
        used = np.unique(tris)
        _, first, back = np.unique(key[used], axis=0, return_index=True, return_inverse=True)
        slot = np.zeros(len(pos), np.int64)
        slot[used] = back.ravel()
        tris = slot[tris]
        area = np.linalg.norm(np.cross(pos[used][first][tris[:, 1]] - pos[used][first][tris[:, 0]], pos[used][first][tris[:, 2]] - pos[used][first][tris[:, 0]]), axis=1)
        result.append(Part(k, pos[used][first], nor[used][first], uv[used][first], tris[area > 1e-14], wheel=same[0].wheel))
    return result


# The Python package leaves out what the arguments are, which passes them in the wrong places on Macs.
SIMPLIFY = meshoptimizer.simplifier.lib.meshopt_simplifyWithAttributes
SIMPLIFY.restype = ctypes.c_size_t
SIMPLIFY.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t]
SIMPLIFY.argtypes += [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float, ctypes.c_uint, ctypes.c_void_p]


def simplified(p, share, most_off):
    """Fewer triangles, `share` of them, or as few as stay within `most_off` meters of the shape."""
    if share >= 1.0 or len(p.tris) < 100:
        return p
    pos, attributes = p.pos.astype(np.float32), np.concatenate([p.nor * 0.5, p.uv], 1).astype(np.float32)
    index = p.tris.astype(np.uint32).ravel()
    out, weights = np.zeros_like(index), np.array([0.5, 0.5, 0.5, 0.2, 0.2], np.float32)
    options = meshoptimizer.SIMPLIFY_ERROR_ABSOLUTE | meshoptimizer.SIMPLIFY_PRUNE
    n = SIMPLIFY(out.ctypes, index.ctypes, len(index), pos.ctypes, len(pos), 12, attributes.ctypes, 20, weights.ctypes, 5, None, int(len(index) * share) // 3 * 3, most_off, options, None)
    return Part(p.look, p.pos, p.nor, p.uv, out[:n].astype(np.int64).reshape(-1, 3), wheel=p.wheel)


# --- Writing them


def fitted(img, most):
    size = [max(4, 2 ** math.floor(math.log2(min(s, most)) + 0.01)) for s in img.size]
    return img if list(img.size) == size else img.resize(size, Image.LANCZOS)


def weight(name, likes):
    """What a prop weighs, and which of the sounds of its materials it makes when it falls. One with a single sound makes that."""
    kg, made_of = WEIGHTS[name]
    if made_of is None and len(likes) > 1:
        raise SystemExit(f"{name} is made of {', '.join(sorted(likes))}. Say in WEIGHTS which of them it sounds like when it falls")
    if made_of is not None and made_of not in likes:
        raise SystemExit(f"WEIGHTS says that {name} is made of {made_of}, and its materials are {', '.join(sorted(likes))}")
    return {"kg": kg} | ({"made_of": made_of} if made_of else {})


def write(name, parts, most, triangles, most_off, centered=True):
    if centered:
        lo, hi = bounds(parts)
        parts = moved(parts, -(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2)
    parts = merged(parts)
    # The body, and then the wheels, whose origin is in their middle.
    groups = [None, *sorted({p.wheel for p in parts} - {None})]
    middle = {n: np.mean(bounds([p for p in parts if p.wheel == n]), 0) for n in groups[1:]}
    count = sum(len(p.tris) for p in parts)
    if triangles:
        parts = merged([simplified(p, triangles / count, most_off) for p in parts])
    to = OUT / name
    to.mkdir(parents=True, exist_ok=True)
    g = Gltf("tools/props.py")
    g.g |= {"materials": [], "textures": [], "images": [], "meshes": [{"primitives": []} for _ in groups], "extensionsUsed": ["MSFT_texture_dds", "KHR_materials_clearcoat", "KHR_materials_diffuse_transmission", "KHR_materials_ior", "KHR_materials_specular", "KHR_materials_transmission", "KHR_materials_volume"]}
    known = {}

    def texture(img, label, kind, srgb):
        key = (id(img), kind)
        if key not in known:
            to_dds(fitted(img, most), to / f"{label}.dds", kind, srgb)
            g.g["images"].append({"uri": f"{label}.dds"})
            g.g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(g.g["images"]) - 1}}})
            known[key] = len(g.g["textures"]) - 1
        return {"index": known[key]}

    looks = list(dict.fromkeys(p.look for p in parts))
    for i, k in enumerate(looks):
        made = {"name": f"{name}_{re.sub(r'[^A-Za-z0-9]+', '_', k.name)}", "pbrMetallicRoughness": {"baseColorFactor": [*map(float, k.base), 1.0], "metallicFactor": float(k.metal), "roughnessFactor": float(k.rough)}}
        if k.kind == "glass":
            made["extensions"] = {"KHR_materials_transmission": {"transmissionFactor": 1.0}}
            if k.depth:
                made["extensions"]["KHR_materials_volume"] = {"thicknessFactor": 1.0, "attenuationDistance": k.depth, "attenuationColor": list(k.base)}
                made["extensions"]["KHR_materials_ior"] = {"ior": k.index}
                made["extras"] = {"around": k.around}
        else:
            if k.coat is not None:
                made["extensions"] = {"KHR_materials_clearcoat": {"clearcoatFactor": k.gloss, "clearcoatRoughnessFactor": k.coat}}
                if k.gloss < 1:
                    made["extensions"]["KHR_materials_specular"] = {"specularFactor": 0.0}
            if k.color is not None:
                made["pbrMetallicRoughness"]["baseColorTexture"] = texture(k.color, f"color{i}", "bc7" if k.kind == "solid" else "bc3", True)
            if k.orm is not None:
                made["pbrMetallicRoughness"]["metallicRoughnessTexture"] = texture(k.orm, f"rough{i}", "bc7", False)
        if k.normal is not None:
            made["normalTexture"] = texture(k.normal, f"normal{i}", "bc5", False)
        if k.kind in ("holes", "cover"):
            made["alphaMode"] = {"holes": "MASK", "cover": "BLEND"}[k.kind]
        if k.two:
            made["doubleSided"] = True
        if k.glow:
            facts.light(made, k.glow)
        if k.lit is not None:
            made["emissiveTexture"] = texture(k.lit, f"lit{i}", "bc7", True)
        if k.shines:
            made.setdefault("extras", {})["shines"] = k.shines
        if k.dust:
            made.setdefault("extras", {})["dust"] = k.dust
        if k.drink:
            made.setdefault("extras", {})["drink"] = True
        g.g["materials"].append(made)
    for p in parts:
        pos = p.pos - middle[p.wheel] if p.wheel is not None else p.pos
        g.g["meshes"][groups.index(p.wheel)]["primitives"].append({
            "attributes": {
                "POSITION": g.floats(pos, "VEC3", {"min": pos.min(0).tolist(), "max": pos.max(0).tolist()}),
                "NORMAL": g.floats(p.nor, "VEC3"),
                "TANGENT": g.floats(tangents(p.pos, p.nor, p.uv, p.tris), "VEC4"),
                "TEXCOORD_0": g.floats(p.uv, "VEC2"),
            },
            "indices": g.add(p.tris.astype(np.uint32).ravel(), "SCALAR", 5125),
            "material": looks.index(p.look),
        })
    g.g["nodes"], g.g["scenes"], g.g["scene"] = [{"name": name, "mesh": 0, "extras": {"is": facts.node(THINGS[name], name)}}], [{"nodes": [0]}], 0
    if middle:
        g.g["nodes"][0]["children"] = [groups.index(n) for n in middle]
        g.g["nodes"] += [{"name": f"{name}_wheel_{n}", "mesh": groups.index(n), "translation": at.tolist(), "extras": {"wheel": n}} for n, at in middle.items()]
    said = facts.read("props", PROPS).get(name)
    if said is None:
        raise SystemExit(f"tools/facts_props.txt says nothing about {name}. Add [{name}] and below it what its materials are: {', '.join(m['name'].removeprefix(name + '_') for m in g.g['materials'])}")
    facts.tell_all(g.g, {f"{name}_{k}": v for k, v in said.items()}, f"{name}.gltf", f"tools/facts_props.txt under [{name}]")
    if name in WEIGHTS:
        g.g["nodes"][0]["extras"] |= weight(name, {m["extras"]["like"] for m in g.g["materials"]})
    if name in VESSELS:
        if not any(p.look.depth for p in parts):
            raise SystemExit(f"{name} is in VESSELS, and none of its materials is solid glass, which a `depth` makes it")
        g.g["nodes"][0]["extras"]["vessel"] = True
    g.save(to / f"{name}.gltf")
    lo, hi = bounds(parts)
    return hi - lo, sum(len(p.tris) for p in parts)


# --- Shapes made here


def curve(points, fine=3):
    """A smooth line through (radius, height) points."""
    c = np.array(points, np.float64)
    c = np.concatenate([[2 * c[0] - c[1]], c, [2 * c[-1] - c[-2]]])
    t = np.linspace(0, 1, fine, endpoint=False)[:, None]
    spans = [0.5 * (2 * c[i] + (c[i + 1] - c[i - 1]) * t + (2 * c[i - 1] - 5 * c[i] + 4 * c[i + 1] - c[i + 2]) * t**2 + (3 * c[i] - c[i - 1] - 3 * c[i + 1] + c[i + 2]) * t**3) for i in range(1, len(c) - 2)]
    return np.concatenate([*spans, c[-2:-1]])


def lathe(look, runs, sides=36):
    """Turns outlines around the y axis. A run is a list of (radius, height), counterclockwise as seen with the axis at the
    left, and there is an edge where one run ends and the next begins."""
    parts = []
    for run in runs:
        c = np.array(run, np.float64)
        way = unit(np.gradient(c, axis=0))
        a = np.linspace(0, 2 * math.pi, sides + 1)
        ca, sa = np.cos(a)[:, None], np.sin(a)[:, None]
        r, y = c[:, 0], c[:, 1]
        pos = np.stack([ca * r, np.broadcast_to(y, (sides + 1, len(c))), sa * r], 2).reshape(-1, 3)
        nor = np.stack([ca * way[:, 1], np.broadcast_to(-way[:, 0], (sides + 1, len(c))), sa * way[:, 1]], 2).reshape(-1, 3)
        uv = np.stack(np.broadcast_arrays(a[:, None] / (2 * math.pi), np.linspace(0, 1, len(c))), 2).reshape(-1, 2)
        parts.append(Part(look, pos, nor, uv, grid(sides, len(c) - 1)))
    return parts


def grid(across, along):
    i = (np.arange(across)[:, None] * (along + 1) + np.arange(along)).ravel()[:, None]
    return np.concatenate([i + [0, 1, along + 1], i + [1, along + 2, along + 1]])


def sheet(look, wide, deep, height, cells=24, thick=0.0):
    """A sheet that lies on the ground, the top of its picture towards -z. `height` gives how high it is at x and z, both from -1 to 1."""
    x, z = (a.ravel() for a in np.meshgrid(np.linspace(-1, 1, cells + 1), np.linspace(-1, 1, cells + 1), indexing="ij"))
    pos = np.stack([x * wide / 2, height(x, z) + thick, z * deep / 2], 1)
    uv = np.stack([x, z], 1) / 2 + 0.5
    tris = grid(cells, cells)
    parts = [Part(look, pos, normals(pos, tris), uv, tris)]
    if thick:
        n = cells + 1
        side = np.arange(n)
        rim = np.concatenate([side * n, (n - 1) * n + side[1:], (side * n + n - 1)[::-1][1:], side[::-1][1:]])
        low = pos - [0, thick, 0]
        edge = np.stack([pos[rim], low[rim]], 1).reshape(-1, 3)
        t = grid(len(rim) - 1, 1)[:, ::-1]
        parts.append(Part(look, edge, normals(edge, t), np.repeat(uv[rim], 2, 0), t))
    return parts


def moved(parts, x=0.0, y=0.0, z=0.0):
    for p in parts:
        p.pos = p.pos + [x, y, z]
    return parts


def crumbs(look, rng, count, spread, least=0.0008, most=0.003):
    """Bits of bread, scattered around the origin."""
    corners = unit(np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], np.float64))
    faces = np.array([[0, 2, 4], [4, 2, 1], [1, 2, 5], [5, 2, 0], [4, 3, 0], [1, 3, 4], [5, 3, 1], [0, 3, 5]])[:, ::-1]
    parts = []
    for _ in range(count):
        size = least * (most / least) ** (rng.random() ** 2)
        pos = corners * rng.uniform(0.5, 1.2, (6, 1)) * size
        at = rng.normal(0, spread / 2, 2)
        parts += moved([Part(look, pos, normals(pos, faces), np.zeros((6, 2)), faces)], at[0], -pos[:, 1].min(), at[1])
    return parts


def noise(rng, size, detail):
    """Smooth noise between 0 and 1 that repeats at the edges, `detail` bumps across."""
    f = np.fft.fftfreq(size)[:, None] ** 2 + np.fft.fftfreq(size) ** 2
    a = np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * np.exp(-f * (size / detail) ** 2 * 8)).real
    return np.clip(a / a.std() * 0.2 + 0.5, 0, 1)


def bumps(high, strength):
    """The normal map of a map of heights."""
    dx, dy = (np.roll(high, -1, k) - np.roll(high, 1, k) for k in (1, 0))
    n = unit(np.dstack([-dx * strength, dy * strength, np.ones_like(high)]))
    return picture(n * 0.5 + 0.5)


FONTS = "https://raw.githubusercontent.com/google/fonts/d50d12f162efc7bde4ce60f64b03949c56c9f317/ofl/"
TITLE = ("anton/Anton-Regular.ttf", "a4ba3a92350ebb031da0cb47630ac49eb265082ca1bc0450442f4a83ab947cab")
BOOK = ("ebgaramond/EBGaramond%5Bwght%5D.ttf", "ef9512f92f6d579e5dc75af59a5a4b1b8b47d2eda89e00b954d44520e5369027")
TILL = ("sharetechmono/ShareTechMono-Regular.ttf", "9ceab1f87414829af259c0f537573ae03ef7dd3147c0b27a36a1a0beb6732677")
ROAD = ("barlow/Barlow-Medium.ttf", "f8906f762cb73dca441da034bc363b2d8e2e68bc10d5c05e58717646c20cc4b4")


def lettering(font, size):
    """A font of Google Fonts, `size` pixels high."""
    path, sha = font
    return ImageFont.truetype(fetch(sha[:12], [(FONTS + path, "font.ttf")], sha)[0], size)


def print_on(img, font, lines):
    """Prints lines of (text, x, y, size, ink, anchor), whose places and sizes are shares of the width and height."""
    draw = ImageDraw.Draw(img)
    for text, x, y, size, ink, anchor in lines:
        draw.text((x * img.width, y * img.height), text, ink, lettering(font, size * img.height), anchor)
    return img


# --- The props that are made here

CLEAR = (0.97, 0.985, 0.98)

BREAD = Look("crumb", (0.52, 0.33, 0.15), 0.9)


def drinking(shape, drink=None):
    """A shape of `glassware`, with something in it that has a name, a color and how many meters of it give that color."""
    name, tint, depth, index = drink or glassware.WATER
    looks = {
        "glass": Look("glass", glassware.TINT[0], 0.0, 0.0, "glass", depth=glassware.TINT[1], index=glassware.GLASS),
        "wet": Look(f"{name}_wet", tint, 0.0, 0.0, "glass", depth=depth, index=index, around=glassware.GLASS, drink=True),
        "top": Look(name, tint, 0.0, 0.0, "glass", depth=depth, index=index, drink=True),
    }
    return [Part(looks[k], *v) for k, v in shape.items()]


def beer(full=0.121):
    foam = Look("foam", (0.9, 0.86, 0.76), 0.75, normal=bumps(noise(np.random.default_rng(3), 256, 60), 2.0))
    return drinking(glassware.beer_glass(full), glassware.BEER) + [Part(foam, *glassware.foam(full))]


def paper_look(name, base, color=None, crepe=0.2):
    return Look(name, base, 0.85, color=color, normal=bumps(noise(np.random.default_rng(5), 256, 90), crepe), two=True)


def napkin(base):
    """A paper napkin, folded twice."""
    look, rng = paper_look("paper", base), np.random.default_rng(2)
    parts = []
    for i, (size, turn) in enumerate(((0.165, 1.5), (0.163, -0.8), (0.164, 0.4))):
        soft = noise(rng, 25, 2.5)

        def height(x, z):
            sag = (1 - np.abs(x) ** 6) * (1 - np.abs(z) ** 6)
            crease = np.exp(-((x / 0.02) ** 2)) + np.exp(-((z / 0.02) ** 2))
            return 0.0013 * i + 0.0011 * sag + (0.0025 * soft.ravel() * (0.4 + 0.6 * np.maximum(x, 0) ** 2) - 0.0005 * crease) * max(i - 0.5, 0)

        parts += turned(sheet(look, size, size, height, 24, 0.0009), y=turn)
    return parts


def crumpled(base, seed):
    """A paper napkin that was pressed together in a hand and let go: a sheet of points that keep their distances."""
    from scipy.spatial import cKDTree

    n, wide, rng = 45, 0.17, np.random.default_rng(seed)
    u, v = (a.ravel() for a in np.meshgrid(np.arange(n), np.arange(n), indexing="ij"))
    at, step = u * n + v, wide / (n - 1)
    links = [(at[(u + i < n) & (v + j < n) & (v + j >= 0)], i * n + j, math.hypot(i, j) * step) for i, j in ((1, 0), (0, 1), (1, 1), (1, -1), (2, 0), (0, 2))]
    a = np.concatenate([x for x, _, _ in links])
    b = np.concatenate([x + d for x, d, _ in links])
    long = np.concatenate([np.full(len(x), z) for x, _, z in links])
    held = np.concatenate([np.full(len(x), 0.15 if z > 1.9 * step else 1.0) for x, _, z in links])
    many = np.bincount(np.r_[a, b], np.r_[held, held], n * n)[:, None]
    p = np.stack([(u / (n - 1) - 0.5) * wide, 0.16 * noise(rng, n, 1.6).ravel() + 0.01 * noise(rng, n, 5).ravel(), (v / (n - 1) - 0.5) * wide], 1)

    def spread(who, by):
        return np.stack([np.bincount(who, by[:, k], n * n) for k in range(3)], 1)

    for i in range(360):
        if i < 240:
            # The hand closes, and turns a little.
            size, middle = 0.13 - 0.095 * min(i / 200, 1.0), np.array([0.004 * math.sin(i / 23), 0.08, 0.004 * math.cos(i / 17)])
            away = (p - middle) * [0.85, 1.2, 1.1]
            far = np.linalg.norm(away, axis=1, keepdims=True)
            p -= (p - middle) * np.maximum(1 - size / np.maximum(far, 1e-9), 0) * 0.5
        else:
            p[:, 1] -= p[:, 1].min() if i == 240 else 0.0001
        for _ in range(4):
            d = p[b] - p[a]
            far = np.linalg.norm(d, axis=1)
            by = d * ((far - long) / np.maximum(far, 1e-9) * held * 0.5)[:, None]
            p += (spread(a, by) - spread(b, by)) / many * 1.6
        near = cKDTree(p).query_pairs(0.0036, output_type="ndarray")
        near = near[np.maximum(abs(u[near[:, 0]] - u[near[:, 1]]), abs(v[near[:, 0]] - v[near[:, 1]])) > 1]
        d = p[near[:, 1]] - p[near[:, 0]]
        far = np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        by = d / far * (0.0036 - far) * 0.25
        p += spread(near[:, 1], by) - spread(near[:, 0], by)
        p[:, 1] = np.maximum(p[:, 1], 0)
    tris = grid(n - 1, n - 1)
    return [Part(paper_look("paper", base), p, normals(p, tris), np.stack([u, v], 1) / (n - 1), tris)]


def mat():
    ink = (120, 24, 28)
    img = Image.new("RGB", (1024, 768), (238, 232, 219))
    print_on(img, BOOK, [("Bon appétit", 0.5, 0.46, 0.12, ink, "mm"), ("CAFÉ  ·  BRASSERIE  ·  VINS", 0.5, 0.58, 0.034, ink, "mm")])
    draw = ImageDraw.Draw(img)
    for inset, wide in ((26, 5), (38, 2)):
        draw.rectangle((inset, inset, 1023 - inset, 767 - inset), outline=ink, width=wide)
    rng = np.random.default_rng(8)
    wave = noise(rng, 25, 1.5).ravel()
    return sheet(paper_look("paper", (1, 1, 1), img, 0.15), 0.38, 0.28, lambda x, z: 0.0004 + 0.0022 * wave * np.maximum(np.abs(x), np.abs(z)) ** 4)


DISHES = [("Entrées", [("Soupe à l'oignon", "9,50"), ("Œuf mayonnaise", "6,00"), ("Salade de chèvre chaud", "11,50"), ("Terrine de campagne", "9,00")]), ("Plats", [("Croque-monsieur", "12,00"), ("Entrecôte, frites", "24,50"), ("Moules marinières", "18,00"), ("Confit de canard", "21,00"), ("Quiche du jour", "13,50")]), ("Desserts", [("Crème brûlée", "8,00"), ("Tarte aux pommes", "8,50"), ("Mousse au chocolat", "7,50")]), ("Boissons", [("Café", "2,60"), ("Verre de vin rouge", "6,00"), ("Demi pression", "4,80")])]


def menu():
    ink, red, y = (42, 34, 30), (122, 28, 30), 0.145
    img, titles, lines = Image.new("RGB", (768, 1448), (240, 233, 216)), [("Carte", 0.5, 0.072, 0.07, red, "mm")], []
    for title, dishes in DISHES:
        titles.append((title, 0.5, y, 0.036, red, "mm"))
        for dish, price in dishes:
            y += 0.036
            lines += [(dish, 0.1, y, 0.025, ink, "lm"), (price, 0.9, y, 0.025, ink, "rm")]
        y += 0.058
    print_on(img, BOOK, titles + lines)
    ImageDraw.Draw(img).rectangle((24, 24, 743, 1423), outline=red, width=3)
    return sheet(Look("card", (1, 1, 1), 0.35, color=img), 0.13, 0.245, lambda x, z: 0.0008 * z**2 + 0.0006 * x**2, 12, 0.0012)


def receipt():
    ink = (70, 70, 84)
    lines = [("CAFÉ BRASSERIE", 0.5, 0.06, 0.036, ink, "mm"), ("Table 7    2 couverts", 0.5, 0.115, 0.024, ink, "mm")]
    bought = [("2 VERRE BORDEAUX", "12,00"), ("1 CROQUE MONSIEUR", "12,00"), ("1 QUICHE DU JOUR", "13,50"), ("2 CAFE", "5,20")]
    for i, (what, price) in enumerate(bought):
        lines += [(what, 0.07, 0.2 + i * 0.05, 0.024, ink, "lm"), (price, 0.93, 0.2 + i * 0.05, 0.024, ink, "rm")]
    lines += [("TOTAL EUR", 0.07, 0.44, 0.032, ink, "lm"), ("42,70", 0.93, 0.44, 0.032, ink, "rm"), ("TVA 10,00 %   3,88", 0.07, 0.5, 0.022, ink, "lm"), ("Service compris", 0.5, 0.6, 0.024, ink, "mm"), ("Merci de votre visite", 0.5, 0.65, 0.024, ink, "mm")]
    img = print_on(Image.new("RGB", (384, 1024), (244, 243, 238)), TILL, lines)
    return sheet(Look("paper", (1, 1, 1), 0.45, color=img, two=True), 0.058, 0.15, lambda x, z: 0.0003 + 0.016 * np.maximum(z - 0.1, 0) ** 2.2 + 0.006 * np.maximum(-z - 0.4, 0) ** 2 + 0.0008 * np.sin(4 * z + x), 20)


def used_plate():
    """A white plate that someone ate from."""
    rng = np.random.default_rng(21)
    n = 512
    y, x = np.mgrid[0:n, 0:n] / n * 2 - 1
    color = np.ones((n, n, 3)) * [0.86, 0.85, 0.82]
    streaks = noise(rng, n, 9) * 0.5 + noise(rng, n, 34) * 0.5
    for ink, cx, cy, wide, turn, much in (((0.5, 0.27, 0.12), 0.1, -0.05, 0.4, 0.7, 0.74), ((0.66, 0.45, 0.16), -0.16, 0.12, 0.3, -0.5, 0.78), ((0.5, 0.12, 0.06), 0.02, 0.24, 0.2, 0.2, 0.8)):
        a, b = (x - cx) * math.cos(turn) + (y - cy) * math.sin(turn), (y - cy) * math.cos(turn) - (x - cx) * math.sin(turn)
        cover = np.clip((np.exp(-((a / wide) ** 2) - (b / wide * 2.4) ** 2) * 0.55 + streaks - much) * 4, 0, 0.7)[..., None]
        color = color * (1 - cover) + np.array(ink) * cover
    runs = [[(0.0005, 0.0062), (0.05, 0.0063), (0.078, 0.0072), (0.088, 0.0105), (0.096, 0.0152), (0.122, 0.0205), (0.1325, 0.0222)], [(0.1325, 0.0222), (0.1342, 0.0215), (0.1335, 0.02), (0.11, 0.0145), (0.085, 0.004), (0.077, 0.0005), (0.07, 0.0005)]]
    parts = lathe(Look("porcelain", (1, 1, 1), 0.12, color=picture(color, True)), [curve(r[::-1]) for r in runs], 64)
    for p in parts:
        p.uv = p.pos[:, [0, 2]] / 0.27 + 0.5
    return parts + moved(crumbs(BREAD, rng, 34, 0.075), 0.01, 0.0064, 0.01)


def butt():
    """The end of a cigarette."""
    img = Image.new("RGB", (64, 8), (236, 232, 224))
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 38, 7), fill=(196, 138, 74))
    draw.rectangle((39, 0, 40, 7), fill=(150, 110, 60))
    draw.rectangle((55, 0, 59, 7), fill=(120, 108, 96))
    draw.rectangle((60, 0, 63, 7), fill=(38, 34, 32))
    r = 0.0039
    parts = lathe(Look("paper", (1, 1, 1), 0.9, color=img), [[(0, 0), (r, 0)], [(r, 0), (r, 0.01), (r * 0.93, 0.019), (r * 0.8, 0.029)], [(r * 0.8, 0.029), (0, 0.0275)]], 12)
    for p, at in zip(parts, (0.02, None, 0.98)):
        p.uv = np.stack([p.pos[:, 1] / 0.029 if at is None else np.full(len(p.pos), at), np.full(len(p.pos), 0.5)], 1)
        p.pos[:, 0] += 0.0035 * (p.pos[:, 1] / 0.029) ** 2
    return turned(parts, x=90)


def poster(img, seed):
    """Paper that was pasted on a wall and has dried. It stands upright, with its picture towards -z."""
    rng = np.random.default_rng(seed)
    n = 512
    wet = noise(rng, n, 7) * 1.4 + np.abs(noise(rng, n, 5) - 0.5) * 3 + noise(rng, n, 60) * 0.15
    grime = 1 - 0.22 * np.clip(noise(rng, n, 4) * 2.4 - 1.1, 0, 1) - 0.06 * noise(rng, n, 90)
    faded = np.asarray(img.convert("RGB").resize((n * 2, n * 2), Image.LANCZOS)).astype(np.float32) / 255 * 0.86 + 0.06
    img = Image.fromarray((faded * np.kron(grime, np.ones((2, 2)))[..., None] * 255).astype(np.uint8))
    look = Look("paper", (1, 1, 1), 0.7, color=img, normal=bumps(wet, 5.0), two=True)
    loose = sheet(look, 0.6, 0.8, lambda x, z: 0.05 * np.maximum(x - z - 1.55, 0) ** 1.6 + 0.03 * np.maximum(-x - z - 1.7, 0) ** 1.5, 20)
    return turned(loose, x=90, y=180)


def concert():
    img = Image.new("RGB", (900, 1200), (16, 34, 74))
    draw = ImageDraw.Draw(img)
    for i, ink in enumerate(((228, 84, 44), (240, 170, 60), (244, 226, 190), (228, 84, 44), (16, 34, 74))):
        r = 330 - i * 66
        draw.ellipse((450 - r, 440 - r, 450 + r, 440 + r), fill=ink)
    for i in range(9):
        draw.rectangle((0, 830 + i * 12, 900, 832 + i * 12), fill=(228, 84, 44))
    cream, gold = (244, 226, 190), (240, 170, 60)
    print_on(img, TITLE, [("NUITS DE JAZZ", 0.5, 0.775, 0.115, cream, "mm"), ("DU 12 AU 28 MARS", 0.5, 0.912, 0.044, cream, "mm")])
    print_on(img, BOOK, [("trio  ·  quartet  ·  grand orchestre", 0.5, 0.86, 0.036, gold, "mm"), ("tous les soirs à 20 h 30", 0.5, 0.957, 0.03, cream, "mm")])
    return poster(img, 31)


def market():
    rng = np.random.default_rng(14)
    img = Image.new("RGB", (900, 1200), (238, 228, 204))
    draw = ImageDraw.Draw(img)
    inks = ((196, 52, 60), (226, 128, 60), (232, 182, 74), (120, 70, 120), (210, 110, 130))
    for _ in range(34):
        x, y, r, turn = rng.uniform(40, 860), rng.uniform(330, 1010), rng.uniform(34, 88), rng.uniform(0, 7)
        draw.line((x, y, x + rng.uniform(-40, 40), y + 260), fill=(58, 96, 66), width=7)
        for k in range(7):
            a = turn + k * 2 * math.pi / 7
            px, py = x + math.cos(a) * r * 0.62, y + math.sin(a) * r * 0.62
            draw.ellipse((px - r * 0.42, py - r * 0.42, px + r * 0.42, py + r * 0.42), fill=inks[_ % 5])
        draw.ellipse((x - r * 0.3, y - r * 0.3, x + r * 0.3, y + r * 0.3), fill=(62, 44, 36))
    draw.rectangle((0, 1040, 900, 1200), fill=(34, 74, 58))
    print_on(img, TITLE, [("MARCHÉ", 0.5, 0.09, 0.12, (34, 74, 58), "mm"), ("AUX FLEURS", 0.5, 0.2, 0.082, (196, 52, 60), "mm")])
    print_on(img, BOOK, [("place du quartier  ·  samedi et dimanche", 0.5, 0.905, 0.038, (238, 228, 204), "mm"), ("de 8 h à 19 h, entrée libre", 0.5, 0.95, 0.034, (232, 182, 74), "mm")])
    return poster(img, 32)


LEAVES = "e51d466f7a52b4f4ff3e964f6b03175fc3c1c89a3bd5b413eeefd6c1b20ca247"


def leaves(count, wide, deep, seed):
    """Leaves that fell off a maple, scattered around the origin."""
    rng, name = np.random.default_rng(seed), "LeafSet028_1K-JPG"
    with zipfile.ZipFile(fetch(LEAVES[:12], [(f"https://ambientcg.com/get?file={name}.zip", "leaves.zip")], LEAVES)[0]) as z:
        color, cover, normal = (Image.open(io.BytesIO(z.read(f"{name}_{m}.jpg"))) for m in ("Color", "Opacity", "NormalGL"))
    alpha = np.asarray(cover.convert("L"))
    color = color.convert("RGB")
    color.putalpha(Image.fromarray(alpha))
    look = Look("maple", (0.8, 0.8, 0.8), 0.65, kind="holes", color=color, normal=normal, two=True)
    whole = json.loads((LABELS / f"{name}.json").read_text())
    if whole["size"] != [*color.size]:
        raise SystemExit(f"tools/labels/props/{name}.json is about a picture of {whole['size']}, and this one has {color.size}")
    parts = []
    for _ in range(count):
        left, top, right, low = whole["leaves"][rng.integers(len(whole["leaves"]))]
        w, h = right - left, low - top
        size = rng.uniform(0.09, 0.13) / max(w, h)
        curl, twist, up = rng.uniform(0.0, 0.016), rng.uniform(-0.008, 0.008), rng.uniform(0, 0.004)
        leaf = sheet(look, w * size, h * size, lambda x, z: curl * (x**2 + 0.6 * z**2) + twist * x * z, 5)
        leaf[0].uv = (leaf[0].uv * [w, h] + [left, top]) / color.size
        leaf[0].pos[:, 1] += up - leaf[0].pos[:, 1].min()
        at = rng.normal(0, 0.5, 2) * [wide / 2, deep / 2]
        parts += moved(turned(leaf, x=rng.uniform(-6, 6), y=rng.uniform(0, 360)), at[0], 0.001, at[1])
    return parts


# --- The props that others made


def plate_number(text, wide=1024, high=216):
    """A French license plate."""
    img = Image.new("RGB", (wide, high), (232, 232, 228))
    draw = ImageDraw.Draw(img)
    for x in (0, wide - 92):
        draw.rectangle((x, 0, x + 92, high), fill=(18, 52, 140))
    draw.text((46, high * 0.74), "F", (240, 240, 240), lettering(ROAD, high * 0.36), "mm", stroke_width=2)
    draw.text((wide / 2, high * 0.52), text, (14, 14, 14), lettering(ROAD, high * 0.82), "mm", stroke_width=5)
    return img


def with_plate(text, box, flip):
    """Prints a license plate over the old one in a picture, at `box`, which is in shares of its size."""

    def change(look):
        img = look.color.convert("RGB")
        x0, y0, x1, y1 = (round(v * s) for v, s in zip(box, img.size * 2))
        img.paste(plate_number(text).resize((x1 - x0, y1 - y0), Image.LANCZOS).transpose(flip), (x0, y0))
        look.color, look.metal, look.rough = img, 0.0, 0.35

    return change


def paint(base, rough, metal=0.0, kind="solid"):
    """Makes looks of one plain color."""

    def change(look):
        look.base, look.rough, look.metal, look.kind, look.color, look.orm = base, rough, metal, kind, None, None

    return change


def varnished(coat, base=None, rough=None, metal=None, dust=0.0, gloss=1.0):
    """Lays clear varnish of this roughness on a look, and gives what is below it another color, roughness or metal."""

    def change(look):
        look.coat, look.gloss, look.dust = coat, gloss, dust
        if base is not None:
            look.base, look.color, look.orm = base, None, None
        look.rough, look.metal = look.rough if rough is None else rough, look.metal if metal is None else metal

    return change


def solid(look):
    look.kind = "solid"


def glass(look):
    look.kind = "glass"


def pane(base):
    return paint(base, 0.0, kind="glass")


FLIP, MIRROR = Image.Transpose.FLIP_TOP_BOTTOM, Image.Transpose.FLIP_LEFT_RIGHT
STEEL = paint((0.60, 0.58, 0.55), 0.17, 1.0)
# The share of its shine that the paint of a car keeps after some years in the street.
WORN = 0.55
# The seats and boards of cars, their tires, and their black plastic. All of it is a little dusty and faded.
CABIN, RUBBER, PLASTIC = paint((0.18, 0.18, 0.185), 0.7), paint((0.032, 0.031, 0.030), 0.85), paint((0.028, 0.028, 0.030), 0.6)


class Model:
    """A model that someone else made. `size` is how long its longest side is, in meters. `smooth` is for those without edges.
    `depth` makes it flatter from front to back. `only` and `drop` name the materials whose parts to take or to leave, and
    `looks` has changes of materials, for the name of one or for several. `metal` and `down` are those of `read_model`. `axes`
    are the directions of the model that come to lie to the right, up and to the back, before `turn` turns it, in degrees
    around x, y and z. `wheels` are those of `with_wheels`, and `axles` says how far the front ones and the back ones are along the
    model. `lent` puts a car on the wheels of another one, see `on_wheels_of`, and `straight` is for one whose front wheels are
    turned: it gets copies of the back ones there. `sheets` is the name of a file in LABELS with triangles to leave out, since a
    pane that is made of two sheets needs only the outer one: it mirrors light on both of its faces already."""

    def __init__(self, title, by, url, files, sha, license=CC_BY, size=None, turn=(0, 0, 0), only=None, drop=(), looks={}, metal={}, down=(), triangles=8000, most=1024, off=0.002, axes=None, smooth=False, depth=1.0, wheels=(), axles=None, straight=False, lent=None, sheets=None):
        self.title, self.by, self.url, self.files, self.sha, self.license, self.size, self.turn = title, by, url, files, sha, license, size, turn
        self.only, self.drop, self.looks, self.metal, self.down, self.triangles, self.most, self.off = only, drop, looks, metal, down, triangles, most, off
        self.axes, self.smooth, self.depth, self.sheets = axes, smooth, depth, sheets
        self.wheels, self.axles, self.straight, self.lent = wheels, axles, straight, lent

    def parts(self):
        parts = read_model(fetch(self.sha[:12], self.files, self.sha)[0], self.title, self.metal, self.down)
        have = [p.look.name for p in parts]
        changes = [(n, change) for names, change in self.looks.items() for n in ((names,) if isinstance(names, str) else names)]
        known([*(self.only or ()), *self.drop, *(n for n, _ in changes)], have, "part made of", self.title)
        if self.sheets:
            parts = without(parts, json.loads((LABELS / f"{self.sheets}.json").read_text())["inner sheets"])
        parts = [p for p in parts if (self.only is None or p.look.name in self.only) and p.look.name not in self.drop]
        looks = {p.look.name: p.look for p in parts}
        for name, change in changes:
            if name in looks:
                change(looks[name])
        if thin := [k.name for k in looks.values() if k.kind == "cover" and (k.color is None or "A" not in k.color.getbands())]:
            raise SystemExit(f"{self.title}: {', '.join(thin)} lets light through, and no picture says where. Say in `looks` of this model what it is: `glass`, `pane(COLOR)` or `solid`")
        parts = turned(laid(parts, self.axes) if self.axes else parts, *self.turn)
        if self.smooth:
            tris = np.concatenate([p.tris + f for p, f in zip(parts, np.cumsum([0] + [len(p.pos) for p in parts]))])
            nor = np.split(normals(np.concatenate([p.pos for p in parts]), tris), np.cumsum([len(p.pos) for p in parts])[:-1])
            for p, n in zip(parts, nor):
                p.nor = n
        if self.size:
            lo, hi = bounds(parts)
            for p in parts:
                p.pos = p.pos * (self.size / (hi - lo).max()) * [1, 1, self.depth]
                p.nor = unit(p.nor / [1, 1, self.depth])
        if self.wheels:
            parts = with_wheels(parts, self.wheels, self.title)
        if self.straight:
            back = [Part(p.look, p.pos + [0, 0, self.axles[0] - self.axles[1]], p.nor, p.uv, p.tris, p.node, p.wheel - 2) for p in parts if p.wheel in (2, 3)]
            parts = [p for p in parts if p.wheel not in (0, 1)] + back
        return on_wheels_of(parts, self.axles, *self.lent) if self.lent else parts


def with_wheels(parts, wheels, of):
    """Says which triangles belong to which wheel. `wheels` has them in the order of script/runtime/vehicles.ts: front left, front
    right, back left and back right, or front and back. Each has the names of its nodes, or of its materials, and which of their
    triangles are its own: all for None, those on one side of the model for "left", "right", "front" and "back", or runs of them
    with the first and last number of each."""
    known([n for names, _ in wheels for n in names], [x for p in parts for x in (p.node, p.look.name)], "node or material", of)
    low, high = bounds(parts)
    out = []
    for p in parts:
        at, number = p.pos[p.tris].mean(1) - (low + high) / 2, np.full(len(p.tris), -1)
        for n, (names, where) in enumerate(wheels):
            if p.node not in names and p.look.name not in names:
                continue
            if where is None:
                number[:] = n
            elif isinstance(where, str):
                number[{"left": at[:, 0] < 0, "right": at[:, 0] >= 0, "front": at[:, 2] < 0, "back": at[:, 2] >= 0}[where]] = n
            else:
                for first, last in where:
                    number[first : last + 1] = n
        out += [Part(p.look, p.pos, p.nor, p.uv, p.tris[number == n], p.node, int(n) if n >= 0 else None) for n in np.unique(number)]
    if none := [n for n in range(len(wheels)) if not any(p.wheel == n for p in out)]:
        raise SystemExit(f"{of}: its nodes have nothing for the wheel {none[0]}")
    return out


def on_wheels_of(parts, axles, other, lift):
    """A car on the wheels of another one, with its body higher by `lift`."""
    lent = PROPS[other].parts()
    ground, level = bounds(parts)[0][1], bounds(lent)[0][1]
    out = [p for p in parts if p.wheel is None]
    for p in out:
        p.pos = p.pos + [0, lift, 0]
    for k, (to, at) in enumerate(zip(axles, PROPS[other].axles)):
        out += moved([p for p in lent if p.wheel in (2 * k, 2 * k + 1)], 0, ground - level, to - at)
    return out


def pair(*nodes):
    """The two wheels of an axle, when each of these nodes has something of both."""
    return (nodes, "left"), (nodes, "right")


def numbered(*numbers):
    """The names of nodes of models that only have numbers."""
    return tuple(f"Object_{n}" for n in numbers)


# The wheels of the models whose nodes have many parts in them.
GOLF_WHEELS = [w for tire, rim in ((".023", "Badge2_front.078"), (".024", "WheelRimBack.012")) for w in pair(f"Tyre_low{tire}_TyreTread_0", f"Tyre_low{tire}_TyreWall_0", *(f"{rim}_{m}_0" for m in ("Paint", "GlassHeadlight", "Chrome", "Wheel", "BlackGloss", "BrakeDisc", "BrakeDiscInner", "Chrome.001", "BrakeCaliber")))]
VERONA_WHEELS = [
    (("vtulka_pered_low_lambert2_0", *(f"polySurface{n}_0" for n in ("14_lambert3", "17_lambert2", "18_lambert3", "19_lambert2", "20_lambert3"))), None),
    (("vtulka_zad_low_lambert2_0", "spizi_low_lambert3_0", "zvezda_zad_low_lambert3_0", "nipel_low_lambert3_0", "rama_kolesa_low1_lambert2_0", "shyna2_low1_lambert2_0", "polySurface21_lambert3_0"), None),
]


def sketchfab(uid, folder, sha, by, title, **more):
    return Model(title, by, f"https://sketchfab.com/3d-models/{uid}", [(f"{OBJAVERSE}{folder}/{uid}.glb", "model.glb")], sha, **more)


def poly_haven(name, bin_, maps, sha, by, **more):
    files = [(f"{POLY_HAVEN}gltf/1k/{name}/{name}_1k.gltf", f"{name}.gltf"), (f"{POLY_HAVEN}gltf/{bin_}/{name}/{name}.bin", f"{name}.bin")]
    files += [(f"{POLY_HAVEN}jpg/1k/{name}/{name}_{m}_1k.jpg", f"textures/{name}_{m}_1k.jpg") for m in maps]
    return Model(name.replace("_", " "), by, f"https://polyhaven.com/a/{name}", files, sha, CC0, **more)


class Made:
    """A prop that a function of another module makes. `uses` names the props that it has parts of. One that is `placed` keeps
    its origin, which for clothes is that of the chair or the stool that they belong to."""

    def __init__(self, module, triangles=None, uses=(), placed=False):
        self.module, self.triangles, self.uses, self.placed = module, triangles, uses, placed

    def source(self):
        said = dict.fromkeys(f"{m.title}, by {m.by}, {m.url}" for m in (PROPS[n] for n in self.uses))
        return f"{CC_BY} | made by tools/props.py with {'; '.join(said)}" if said else "made by tools/props.py"


# --- The list

MAPS = ("diff", "nor_gl", "arm")
# What of the red car is metal, since its file has only the color of the shine.
MICRA = dict.fromkeys(("Chromes", "alloy", "alloy_insert", "Lights", "light_rear", "material_21"), 1) | {"wheelgroup": (0.12, 0.32)}
MICRA |= dict.fromkeys(("ground_occlu", "CarSecondary", "CarPlastics", "CarPlasticsGlossy", "plastics_gum", "material", "Glass", "Interior", "LightGlass", "BlackMatte", "LightGlassRed", "light_black", "light_chev", "light_orange", "light_fog", "GlassClear", "Glass_Tinted", "glass_dotted", "Glass_Dark"), 0)
RED, WHITE = (0.34, 0.016, 0.022), (0.8, 0.79, 0.76)
# Where the pictures come from on shapes that are made here.
PICTURES = dict.fromkeys(("fallen_a", "fallen_b"), f"{CC0} | Leaf Set 028, by ambientCG, https://ambientcg.com/a/LeafSet028")
# What each prop is, in the words of facts.NODES.
THINGS = {
    name: kind
    for kind, names in {
        "item": "wineglass wineglass_red wineglass_white tumbler water_bottle water_bottle_low beer beer_low napkin_red napkin_white napkin_used_red napkin_used_white mat menu receipt plate_used crumbs butt knife fork spoon espresso cappuccino vienna_coffee pizza salad burger quiche sandwich steak oysters cheese_board apple_pie bread baguette croissant phone sunglasses lighter keys salt_pepper newspaper cigarette_pack satchel handbag travel_bag backpack straw_hat coat_leather coat_army coat_denim bread_basket pizza_eaten pizza_plate steak_frites place_setting ashtray mustard_pot sauce_jar pepper_mill bill tray tray_used sunglasses_folded bag_suede bag_canvas cardigan jacket_navy jacket_beige coat_wool scarf sweatshirt",
        "fixed": "poster_concert poster_market fallen_a fallen_b heater heater_bars lamp_arm lamp_arm_bare",
        "car": "car_red car_dark",
        "van": "van_white",
        "bicycle": "bicycle racing_bicycle folding_bike",
        "moped": "moped",
        "scooter": "scooter",
        "hand_truck": "hand_truck",
        "crate": "crate_red crate_orange crate_low",
        "box": "box box_open",
        "bin_bag": "bin_bag",
        "sign": "sign_post",
    }.items()
    for name in names.split()
}
# Glasses and bottles, which throw a pattern of light when the sun goes through them.
VESSELS = "wineglass wineglass_red wineglass_white tumbler water_bottle water_bottle_low beer beer_low".split()
# What props weigh that someone can push over or carry, in kilograms, with what is in them. After "=" is which of the sounds of
# its materials the whole makes when it falls, for those whose materials do not all sound the same.
WEIGHTS = {
    name.partition("=")[0]: (kg, name.partition("=")[2] or None)
    for kg, names in {
        0.0005: "butt",
        0.002: "receipt",
        0.005: "crumbs",
        0.012: "napkin_red napkin_white napkin_used_red napkin_used_white",
        0.02: "mat lighter",
        0.025: "cigarette_pack",
        0.03: "spoon bread sunglasses=plastic sunglasses_folded=plastic",
        0.05: "fork",
        0.06: "croissant keys",
        0.08: "knife",
        0.1: "straw_hat",
        0.15: "bill=ceramic",
        0.16: "wineglass",
        0.2: "newspaper scarf place_setting=metal",
        0.24: "phone=glass",
        0.25: "menu baguette",
        0.3: "salt_pepper=glass sauce_jar=glass",
        0.31: "wineglass_red wineglass_white",
        0.32: "espresso=ceramic",
        0.35: "tumbler ashtray=ceramic mustard_pot=ceramic pepper_mill=wood",
        0.4: "apple_pie bread_basket=wood",
        0.45: "beer_low sandwich",
        0.5: "cappuccino vienna_coffee cardigan sweatshirt box box_open",
        0.55: "plate_used=ceramic",
        0.6: "jacket_beige",
        0.65: "beer",
        0.7: "pizza=wood jacket_navy",
        0.8: "water_bottle_low salad quiche=ceramic tray=metal bag_canvas",
        0.9: "burger pizza_eaten=wood steak=ceramic",
        1.1: "coat_denim bag_suede pizza_plate=ceramic steak_frites=ceramic crate_low",
        1.2: "water_bottle handbag=fabric",
        1.3: "cheese_board",
        1.4: "coat_army",
        1.5: "oysters",
        1.6: "coat_wool crate_red crate_orange",
        1.8: "satchel",
        2: "coat_leather tray_used=metal",
        4: "travel_bag backpack",
        5: "bin_bag",
        10: "hand_truck",
    }.items()
    for name in names.split()
}
PROPS = {
    "wineglass": lambda: drinking(glassware.wine_glass()),
    "wineglass_red": lambda: drinking(glassware.wine_glass(0.132), glassware.RED_WINE),
    "wineglass_white": lambda: drinking(glassware.wine_glass(0.138), glassware.WHITE_WINE),
    "tumbler": lambda: drinking(glassware.tumbler(0.055), glassware.WATER),
    "water_bottle": lambda: drinking(glassware.bottle(0.165), glassware.WATER),
    "water_bottle_low": lambda: drinking(glassware.bottle(0.07), glassware.WATER),
    "beer": beer,
    "beer_low": lambda: beer(0.05),
    "napkin_red": lambda: napkin(RED),
    "napkin_white": lambda: napkin(WHITE),
    "napkin_used_red": lambda: crumpled(RED, 3),
    "napkin_used_white": lambda: crumpled(WHITE, 8),
    "mat": mat,
    "menu": menu,
    "receipt": receipt,
    "plate_used": used_plate,
    "crumbs": lambda: crumbs(BREAD, np.random.default_rng(4), 36, 0.075),
    "butt": butt,
    "poster_concert": concert,
    "poster_market": market,
    "fallen_a": lambda: leaves(9, 1.3, 0.9, 1),
    "fallen_b": lambda: leaves(16, 2.2, 0.3, 2),
    "knife": sketchfab("33c02fde9da04482b227b07c6e9aa91b", "000-112", "a84e659ae013f4e87df0bf7dd70568dfcf18f0361ddc35fee0b283d298e654ed", "3DDomino", "Cutlery", only=("Steel", "Steel_6"), looks={("Steel", "Steel_6"): STEEL}, size=0.205, turn=(0, -90, 0), triangles=1500),
    "fork": sketchfab("33c02fde9da04482b227b07c6e9aa91b", "000-112", "a84e659ae013f4e87df0bf7dd70568dfcf18f0361ddc35fee0b283d298e654ed", "3DDomino", "Cutlery", only=("Steel_5",), looks={"Steel_5": STEEL}, size=0.195, turn=(0, -90, 0), triangles=2500),
    "spoon": sketchfab("33c02fde9da04482b227b07c6e9aa91b", "000-112", "a84e659ae013f4e87df0bf7dd70568dfcf18f0361ddc35fee0b283d298e654ed", "3DDomino", "Cutlery", only=("Steel_1", "Steel_2"), looks={("Steel_1", "Steel_2"): STEEL}, size=0.14, turn=(0, -90, 0), triangles=1500),
    "espresso": sketchfab("b00505c3fc5b488da2ec1aa7bcfc2bc0", "000-070", "2c70f091c085a0f3a1472a20fc0526d9586e748f534d0003fbc7d7be4ac147bc", "broccoletto", "Coffee cup", size=0.125, triangles=7000, most=512, down=("coffee",), metal={"coffee-mug": 0, "plate": 0, "coffee": 0, "spoon": 1}, looks={("coffee-mug", "plate"): paint((0.84, 0.83, 0.81), 0.1), "spoon": STEEL}),
    "cappuccino": sketchfab("88be308975644de6b6d188915294f5c2", "000-158", "69d7fc6dfdffdd12c3fb18a6bee02a4797b24a707f14c79f1bd0c6ef01c18d9a", "simonustal", "Coffee Cup", size=0.155, triangles=8000, most=512),
    "vienna_coffee": sketchfab("cd87fcf156eb4379b3f57e738d82d4f3", "000-114", "ce5bffd983b7069e7411b4e828e35dd9d4caf368439211b1c88e170e79b48c01", "alban", "Vienna coffee with Chantilly", size=0.15, triangles=6000),
    "pizza": sketchfab("40d50989fec1460f8838b608d999ccd0", "000-078", "ca10e4a4496c3568ce86982b6efd9e9bce5f5226ee5616c065396a82e4aef5f4", "rigsters", "Pizza", down=("pizza",), size=0.31, triangles=9000),
    "salad": sketchfab("e2a3f48382574bfba83e1ae8ba52860a", "000-066", "8b1ebeb95a9b02bda46be1d0fac0ac88339fbf7eb820a078fcf2bf18324f812b", "alban", "Salad plate", size=0.27, triangles=9000),
    "burger": sketchfab("1c6f76f53e8a4f8ba29de91630e4cadc", "000-018", "c269625b834fa5c1eacfc8b2a635348203f9fb5c618ad31ef056e09928d7533a", "alban", "Home made burger by T & Q", size=0.245, triangles=8000),
    "quiche": sketchfab("72265e59796a408b898456305da92b3f", "000-024", "cb8ab99f6592e92890513f45907e523af3709b85a5092c972096e09c05482e9b", "topfrank2013", "Quiche Kake", down=("End1",), size=0.24, triangles=8000),
    "sandwich": sketchfab("206269c3186c48ababd247d017a9fca6", "000-096", "05d862a596a25d3f394ac3ef44f37ab2dd1e4bfd18bcd6be26cd3ab957b06265", "sdimaging", "Chicken Sandwich", size=0.28, triangles=10000),
    "steak": sketchfab("969285ae788c41cd914387cecf088708", "000-137", "7d59b07c8c3b727fdaaa8f10ef281529e4e0a291ed7a473d03adf0146bc049c0", "shahriyarshahrabi", "Florence Steak - Fiorentina bistecca", size=0.29, triangles=9000, smooth=True),
    "oysters": sketchfab("4256cb215da54681bc63b2742be119be", "000-073", "c518731f7a2ccf5714a948e713927abc2eada4a109e12f46f377aba8217ecb45", "alban", "Oysters", size=0.3, triangles=10000),
    "cheese_board": sketchfab("34f6a85cd5bf48c797f34199309f161e", "000-158", "a765e50166b5404e5da8602e7ce68e0cab629c5a8d0dff6954fae23d421c6c52", "alban", "Cheese board", size=0.33, triangles=10000),
    "apple_pie": sketchfab("1e96b1fd3d3c42f3aef4f3cdb6051746", "000-010", "51f748ed634c158e306015ac5a3c8efd7f5146ad3cf6dd92005cbbb0d46af862", "alban", "Slice of apple pie on a coffee plate", size=0.17, triangles=6000),
    "bread": sketchfab("5e8f3d6175d24aab97266f0cad5f1b7f", "000-151", "ba75f4dae7f39ca9687b06edc8b99447e791dc01fdfebbf8c0611d3473dbf83d", "smallpoly", "Sliced Bread", down=("bread_20k",), size=0.11, triangles=1200, most=512, smooth=True),
    "baguette": sketchfab("f6ef41903e27424a9e5fab584e8db7e7", "000-058", "171cdb41062718daaa79e5e65d2efec22a32791dec4a46bc837602905fc52551", "alban", "Baguette with paper", size=0.58, triangles=8000),
    "croissant": poly_haven("croissant", "8k", MAPS, "26f457734a7833575f5430855a96df18e660db4df8c39ced6ee446ed434fab25", "Greg Zaal, Dario Barresi", size=0.15, most=512),
    "phone": sketchfab("4328dea00e47497dbeac73c556121bc9", "000-073", "94985cdf950329956b5b7c816cbc23fd595d30a37d66b65845bc8fb0f5ac0b9e", "DatSketch", "Apple iPhone 13 Pro Max", turn=(90, 180, 0), size=0.158, triangles=3000, most=512, looks={("Glass", "Camera_Glass"): pane((0.3, 0.3, 0.32)), "Wallpaper": paint((0.006, 0.006, 0.008), 0.05)}, drop=("Screen_Glass", "Logo")),
    "sunglasses": sketchfab("00d1cb5aa82745228a3b764c97f867de", "000-000", "0b451ae77d125dfff18b4b25734d7bdaca5d2bfbcc15b63c3617f54d1e4c483f", "Kimppo", "Aviator sunglasses", looks={("Glass_tinted", "Transparent"): glass}, triangles=6000, size=0.145, off=0.0005),
    "lighter": sketchfab("d593d46b2ad240d5a482ad6944bc3db3", "000-036", "5b514f508eaac08338603fa418387c560d7b759a6052968df8e8e7b77e327e22", "makivic", "Lighter (Game Model)", down=("01___Default",), turn=(90, 0, 0), size=0.08, most=256),
    "keys": sketchfab("30afb0dd7d714f6bbbcd4acc891214da", "000-101", "c97775fa6e68b7ccb251bf2828a216a577687e75f341925b1869ea09959829c4", "artemtem", "door keys", axes=((-0.32814, -0.24458, 0.91242), (0.94262, -0.02178, 0.33316), (-0.06162, 0.96939, 0.23769)), size=0.075, most=256),
    "salt_pepper": sketchfab("5f2adebdda754e40915d1330a61fa70c", "000-005", "e8a7914b6bda664cdb2285914de531cdf15c7fee9efcd47c83ebe80a8ab95dd2", "Yanez-Designs", "Salt And Pepper Shakers", down=("03_-_Default", "07_-_Default"), looks={("01_-_Default", "08_-_Default"): glass}, size=0.108, most=256),
    "newspaper": sketchfab("84683791c7e74992b8f2baeb52595de6", "000-067", "14f0855aa5e82504dd8f184824314ea29a09a40ffab1fb4922ff5e7b978003ab", "JeremyGrayson", "Newspaper", axes=((-0.91096, 0.06979, -0.40656), (0.40596, -0.02321, -0.9136), (-0.0732, -0.99729, -0.00719)), size=0.36, triangles=5000),
    "cigarette_pack": poly_haven("cigarette_pack", "8k", MAPS, "0b384e23ec93d14907dfc0dd03b16600cb6bb00afe16d88bc4601c23dcb47088", "Ulrich Büch", turn=(90, 180, 0), triangles=2500, most=512, off=0.0005),
    "satchel": sketchfab("c1969377971847a5aa98aab13613d424", "000-152", "ff2e1a5bc9f8110e166397de16f97350956a669d158aad261c1e9b7adaa0904e", "maestronoov", "Leather Bag", down=("bag_gastadalow_defaultMat",), size=0.4),
    "handbag": sketchfab("96b255f1a8844de18a97ccad657bc6ca", "000-095", "e4139e3512255c49b429237d825954122f41cc50770845366f5cb1a180d8eb23", "kiarash8585", "leather purse", down=("lambert27SG",), size=0.36, triangles=12000, smooth=True, looks={"VRayMtl5SG": paint((0.6, 0.48, 0.2), 0.25, 1.0)}),
    "travel_bag": sketchfab("0c32b5e717bd4a76a0420120f919e003", "000-123", "02839842e2bde84dabefe1bec349764b60b48fb9507b6db56569003495bd8db2", "Gold_Richman", "Handbag", size=0.48, triangles=14000, smooth=True),
    "backpack": sketchfab("3f5948f7f47343acb868072a7fe92ada", "000-004", "e1b50a0d23305a01a72173ac33fb784d9e183bde94df7fbd67b584f791b9ccb1", "alban", "Retreat Herschel bag", size=0.46, triangles=12000),
    "straw_hat": sketchfab("7934c5914213431d94272b50f8b82fcd", "000-068", "75497b22b433cbd68748569a817c8dd05ccd658762fcddac98e3d08f3d8b046a", "topfrank2013", "Hat - Cappello", size=0.36, looks={"hat_2_mat": solid}, triangles=6000),
    "coat_leather": sketchfab("7a83e42df056449cae4465039a73a691", "000-041", "9395757fb0086a49c5a098835bb76a990bd228e6ae0d148d901cd47543b992de", "nebulousflynn", "Cheap Shearling Jacket #AgisoftClothesChallenge", turn=(0, 180, 0), size=0.72, depth=0.55, triangles=14000, smooth=True),
    "coat_army": sketchfab("730e9269cdb647f1898b2b87190d6b4e", "000-083", "e9a1c84ec9ccfed6ba88d1d09e5a86ae0b352ef838ac7ca2ded276180690b8c7", "csheffield", "REAL Army Jacket", turn=(0, 180, 0), size=0.72, depth=0.55, triangles=14000, smooth=True),
    "coat_denim": sketchfab("4348be24475c45dd9a5bdf6e62ba7ebc", "000-039", "7c6c9651013166e0d6b6fea2ff28f40bf88f15e34465e78591433ea6ef52e918", "Sircher", "Jeans Jacket #AgisoftClothesChallenge", down=("material0",), turn=(0, 180, 0), size=0.66, depth=0.75, triangles=14000, smooth=True),
    "car_red": sketchfab("66aa00a8fd2c44498d1541c399df3673", "000-029", "f6972787f09dffce285312dba9c150fa2c3bb7e4469c84ad36d99ac7250441ea", "NissanFR", "- NISSAN MICRA -", size=3.99, turn=(0, -90, 0), drop=("ground_occlu",), metal=MICRA, wheels=[*pair("tire_group_front_wheelgroup_0", "jante_part5_alloy_0", "jante_part5_Chromes_0", "jante_part5_alloy_insert_0"), *pair("tire_group_rear_wheelgroup_0", "jante_rear_alloy_0", "jante_rear_Chromes_0", "jante_rear_alloy_insert_0")], axles=(-1.208, 1.305), triangles=45000, most=512, off=0.004, looks={"material": varnished(0.05, (0.42, 0.006, 0.012), 0.5, 0.0, 0.025, WORN), ("Glass", "Glass_Tinted"): pane((0.74, 0.79, 0.76)), ("Lights", "LightGlass", "LightGlassRed"): pane((0.85, 0.85, 0.85)), "GlassClear": pane(CLEAR), "alloy": paint((0.45, 0.45, 0.46), 0.3, 1.0), "Interior": CABIN, "plastics_gum": RUBBER, ("CarPlastics", "BlackMatte"): PLASTIC}),
    "car_dark": sketchfab("8171332b39be45e896a7fdf3c3e66354", "000-060", "cc53aa1b3b673227ca1fde1a503df9a2a31ab083d654038e4a689d72dac9b8df", "nickbroad", "Golf R32", size=4.15, turn=(0, 180, 0), triangles=50000, most=1024, off=0.004, wheels=GOLF_WHEELS, axles=(-1.158, 1.339), lent=("car_red", 0.055), sheets="car_dark", drop=("GlassHeater",), down=("TyreTread", "TyreWall"), looks={"FrontBumper": paint((0.01, 0.01, 0.011), 0.4), "Seat": CABIN, "Rubber": RUBBER, "PlasticBlack": PLASTIC, ("Paint", "Paint2"): varnished(0.05, (0.006, 0.007, 0.009), 0.5, 0.0, 0.07, WORN), "Glass": pane((0.74, 0.79, 0.76)), "GlassTinted": pane((0.5, 0.53, 0.51)), "GlassHeadlight": pane((0.9, 0.9, 0.9)), "GlassTaillight": pane((0.6, 0.02, 0.02)), "GlassTaillightAmber": pane((0.7, 0.25, 0.02)), ("LicenseWhite", "LicenseYellow"): with_plate("DK-418-RN", (0, 0.4, 1, 0.6), FLIP)}),
    "van_white": sketchfab("5c0007c0c6ed4d298b8c80646efa09d2", "000-032", "d16b32f3e47dc8716217c46dee08b6afc8b38bb430d06f260b28344375d1b6ec", "ProPolyModels", "Suzuki Carry Minivan", wheels=[(numbered(51, 52, 55, 58, 61), None), (numbered(5, 6, 9, 12, 15), None), (numbered(38, 41, 44, 47, 48), None), (numbered(25, 26, 29, 32, 35), None)], axles=(-0.874, 0.938), straight=True, size=3.25, turn=(0, -135, 0), triangles=45000, off=0.004, looks={"S_Boya": varnished(0.05, (0.8, 0.8, 0.78), 0.5, 0.0, 0.05, WORN), "Material_326": pane((0.7, 0.74, 0.72)), "Zemin": with_plate("BX-902-QM", (0.01, 0.553, 0.71, 0.78), MIRROR)}),
    "bicycle": sketchfab("99d6dce2e49e4ba185ac108ab044524d", "000-054", "ea89f5da6545ea57e4e14fc4e267e15e2a198c5a37f0bec470100b0b24f47e06", "oksana_grym", "Bike Ardis Verona 28\"", wheels=VERONA_WHEELS, size=1.8, triangles=35000, most=1024, off=0.0015),
    "racing_bicycle": sketchfab("223901fe94de4d55b6324e7d7e273469", "000-115", "1a962b683f4b776d56a9a5a12d55e9a1461e7bc0685918c056b8789e0c7b5b8a", "topfrank2013", "Racing Bicycle", metal={"BiciCorsa_A1": (0.12, 0.32)}, wheels=[(("Object_3",), [(5148, 6107)]), (("Object_3",), [(6108, 7787)])], size=1.68, turn=(0, 180, 0), triangles=40000, off=0.0015),
    "moped": sketchfab("bb7549d851784b238b917ade58dad1c5", "000-047", "84597451be90ca37caff5a47064464c16f7abb36fed20c8f669b49acb5d03b17", "kird3rf", "Moped - Vespa Piaggio Bravo", wheels=[(("Hjul",), "front"), (("Hjul",), "back")], size=1.7, triangles=40000, down=("Main", "Motor_og_dempere", "Hjul"), looks={"Main": solid}, off=0.0015),
    "scooter": sketchfab("d8d0022e70d048b4a87f7248655f73bf", "000-123", "ae7d8a5b614135765e5fc1843cf008aab23902f7a7fa732987f782060dba2ba5", "alban", "Vespa px125", size=1.75, triangles=26000, off=0.0015),
    "hand_truck": poly_haven("hand_truck", "8k", MAPS, "cd1f924de1da6e151b53daa80cf1f27f2414427793f44cbbba724ead6fb0e35f", "Mutanzom3D"),
    "crate_red": poly_haven("plastic_crate_01", "4k", MAPS, "5529f8e81c043f8df3aefc4a3e8a16ac3bbb504deedeae78931311b3265e0d13", "PierreB3D"),
    "crate_orange": poly_haven("plastic_crate_02", "4k", MAPS, "815ad12add84d1a3d1d05a9eadbcf34b4fcaffa347c2cfc085c5469f5a75f9d9", "Fabi_G", looks={"plastic_crate_02": solid}),
    "crate_low": poly_haven("plastic_crate_03", "8k", MAPS, "61aaccd0a6c5acbeec2290d8f849c2adce9e37ab6654c8cce85532634279ef6d", "Pacific Penguin"),
    "box": poly_haven("cardboard_box_01", "4k", MAPS, "0896669db1c39e463a9c7b604541662dec293b7e89208a558f999c58c25b842f", "Rahul Chaudhary"),
    "box_open": sketchfab("c4e96709c1c9469bace0dceec55ae608", "000-079", "d355b00d192b0afdb0f69c1ab4b8bd6c02443c86dc5085682f80fa396ac0bf57", "ArtDmitriyK", "Cardboard Box", down=("Material",), size=0.48, triangles=1500),
    "bin_bag": poly_haven("trashbag", "8k", MAPS, "6ecc9cbd8c0df34087f1cc045267fe0a86dee4fcfd3ada751e2d46ab45dc871c", "Benny Weimer"),
    "bread_basket": Made("tableware", 24000, ("bread",)),
    "pizza_eaten": Made("tableware", uses=("pizza",)),
    "pizza_plate": Made("tableware", uses=("pizza", "fork")),
    "steak_frites": Made("tableware", uses=("steak", "fork")),
    "place_setting": Made("tableware", uses=("fork",)),
    "ashtray": Made("tableware"),
    "mustard_pot": Made("tableware", uses=("spoon",)),
    "sauce_jar": Made("tableware"),
    "pepper_mill": Made("tableware"),
    "bill": Made("tableware"),
    "tray": Made("tableware"),
    "tray_used": Made("tableware", uses=("espresso", "cappuccino")),
    "sunglasses_folded": Made("tableware", uses=("sunglasses",)),
    "bag_suede": Made("clothes", 14000),
    "bag_canvas": Made("clothes", 16000),
    "cardigan": Made("clothes", 36000, placed=True),
    "jacket_navy": Made("clothes", 36000, placed=True),
    "jacket_beige": Made("clothes", 30000, placed=True),
    "coat_wool": Made("clothes", 32000, placed=True),
    "scarf": Made("clothes", 20000, placed=True),
    "sweatshirt": Made("clothes", 32000, placed=True),
    "heater": Made("street_things", placed=True),
    "heater_bars": Made("street_things", placed=True),
    "lamp_arm": Made("street_things", placed=True),
    "lamp_arm_bare": Made("street_things", placed=True),
    "sign_post": Made("street_things", placed=True),
    "folding_bike": Made("street_things", placed=True),
}


def make(name):
    prop = PROPS[name]
    if isinstance(prop, Model):
        size, count = write(name, prop.parts(), prop.most, prop.triangles, prop.off)
        models = [prop, PROPS[prop.lent[0]]] if prop.lent else [prop]
        source = f"{prop.license} | {'; '.join(f'{m.title}, by {m.by}, {m.url}' for m in models)}"
    elif isinstance(prop, Made):
        parts = getattr(importlib.import_module(prop.module), name)()
        size, count = write(name, parts, 1024, prop.triangles, 0.0015, not prop.placed)
        source = prop.source()
    else:
        size, count = write(name, prop(), 1024, None, 0.0)
        source = PICTURES.get(name, "made by tools/props.py")
    return f"{name} | {' x '.join(f'{v:.3f}' for v in size)} | {count} | {source}"


def main():
    if set(PROPS) != set(THINGS):
        raise SystemExit(f"THINGS and PROPS have not the same names. Only in one of them: {', '.join(sorted(set(PROPS) ^ set(THINGS)))}")
    carried = {n for n, kind in THINGS.items() if kind in ("item", "hand_truck", "crate", "box", "bin_bag")}
    if set(WEIGHTS) != carried:
        raise SystemExit(f"WEIGHTS has to have all things that can be pushed or carried, and only those. Wrong are: {', '.join(sorted(set(WEIGHTS) ^ carried))}")
    names = sys.argv[1:] or list(PROPS)
    for name in names:
        if name not in PROPS:
            raise SystemExit(f"there is no prop called {name}, only {', '.join(PROPS)}")
    listed = OUT / "list.txt"
    OUT.mkdir(parents=True, exist_ok=True)
    lines = {x.split(" ")[0]: x for x in listed.read_text().splitlines() if not x.startswith("#")} if listed.exists() else {}
    with futures.ProcessPoolExecutor() as pool:
        for line in pool.map(make, names):
            print(line, flush=True)
            lines[line.split(" ")[0]] = line
    head = "# NAME | width x height x depth in meters | triangles | license and maker"
    listed.write_text("\n".join([head, *(lines[n] for n in PROPS if n in lines)]) + "\n")


if __name__ == "__main__":
    main()
