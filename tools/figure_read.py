"""Reads a model from a glTF, GLB or VRM file, as one `Model`.

The files come from anywhere, so nothing outside of the folder of the file is read, and sizes have limits.
"""
import base64
import io
import json
import re
import struct
import urllib.parse

import numpy as np
from PIL import Image, ImageOps

from figure_bones import THUMBS_OF_VRM_0

Image.MAX_IMAGE_PIXELS = 1 << 28
MOST_BYTES, MOST_NUMBERS = 2 << 30, 200_000_000
KINDS = (".glb", ".gltf", ".vrm")
EXPORT = "Open it in Blender and export it as glTF 2.0: File > Export > glTF 2.0"


class Refused(Exception):
    """Why something can't be done, what would be possible, and an example. Where several things are wrong at once, `all` has one
    of these for each of them. `file` is the one to change, and `has` what there is to choose from, such as its nodes."""

    def __init__(self, why, valid=(), example="", all=(), file="", has=None):
        super().__init__(why)
        self.why, self.valid, self.example, self.all, self.file, self.has = why, list(valid), example, list(all), file, has or {}

    def answer(self, example):
        """What the commands print. `example` is for a mistake that has none of its own."""
        failed = []
        for r in self.all or [self]:
            shown = r.example or ("" if self.all else example)
            failed.append({"why": r.why} | ({"valid": [str(v) for v in r.valid]} if r.valid else {}) | ({"example": shown} if shown else {}))
        return {"ok": False, "failed": failed} | ({"file": str(self.file)} if self.file else {}) | self.has


def left_out(file, what, kind, names, why):
    """A line about what a file has and nothing here takes, with how many things had it."""
    names = list(dict.fromkeys(names))
    many = {"mesh": "meshes"}.get(kind, f"{kind}s") if len(names) > 1 else kind
    shown = ", ".join(names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")
    return f"{file}: left out {f'{what} ' if what else ''}{len(names)} {many}: {shown}. {why}"


class Look:
    """A material. Pictures are of Pillow, or None. `rough` and `metal` are pictures with one channel. `runs` is the way of the hair on
    it in the layout of its texture, in radians from u towards the top, or a picture of such ways, and `extras` what the file says beside
    the fields of glTF. All pictures lie on the mesh by the texture coordinates of the number `uv_set`, after what `moves` does to them.
    `uv_set` is None without a picture. `lost` has why a picture that the file names can't be had, by what it is for."""

    def __init__(self, name):
        self.name, self.color, self.roughness, self.metallic, self.glow = name, [1.0, 1.0, 1.0, 1.0], 1.0, 1.0, [0.0, 0.0, 0.0]
        self.uv_set, self.moves, self.lost = None, None, {}
        self.base = self.normal = self.rough = self.metal = self.emissive = self.runs = None
        self.alpha, self.cutoff, self.two_sided, self.passes, self.passes_by_picture, self.extras = "OPAQUE", 0.5, False, 0.0, False, {}


def no_glass(look):
    """Why the engine can't show the light that goes through a material, or an empty text. There it goes through all of a material or through none
    of it, and glass does nothing else."""
    # No light goes through metal.
    if look.passes <= 0 or (look.metallic >= 1 and look.metal is None):
        return ""
    part = "as much light through as a picture says" if look.passes_by_picture else f"{look.passes:.0%} of the light through" if look.passes < 1 else "light through where it is no metal" if look.metallic > 0 else ""
    if part:
        return f"lets {part}, and here light goes through all of a material or through none of it. Give it the transmission 1 and no metal in the model, or the transmission 0"
    if max(look.glow) > 0:
        return "is glass and gives off light, and glass here only lets light through. Take its transmission or its emission out of the model"
    return "is glass with holes, which can't be shown. Take its transmission or its holes out of the model" if look.alpha == "MASK" else ""


class Part:
    """A mesh with one material. `joints` are nodes, and `inverse` has where each of them was when the skin was bound."""

    def __init__(self, name, node, look, pos, tris, nor=None, uv=None, color=None, joints=None, weights=None, inverse=None, morphs=None):
        self.name, self.node, self.look, self.pos, self.tris, self.nor, self.uv, self.color = name, node, look, pos, tris, nor, uv, color
        self.joints, self.weights, self.inverse, self.morphs = joints, weights, inverse or {}, morphs or {}
        # The number that the file gives to each blend shape.
        self.order = {n: k for k, n in enumerate(self.morphs)}


class Model:
    def __init__(self, path):
        self.path, self.kind = path, path.suffix.lower()[1:]
        self.names, self.parents, self.local, self.parts, self.looks = [], [], [], [], []
        # Bones that always point at another one.
        self.aims = {}
        # Pictures that can't be read, and a line for each kind of thing in the file that the model does without.
        self.missing, self.left_out = [], []

    def place(self):
        """Where each node is in the world, for nodes in any order."""
        self.world, state = [None] * len(self.names), [0] * len(self.names)
        for first in range(len(self.names)):
            way, i = [], first
            while i is not None and state[i] == 0:
                state[i] = 1
                way.append(i)
                i = self.parents[i]
            if i is not None and state[i] == 1:
                raise Refused("the bones of this file hang on each other in a circle")
            for i in reversed(way):
                p = self.parents[i]
                self.world[i] = self.local[i] if p is None else self.world[p] @ self.local[i]
                state[i] = 2
        self.world = np.array(self.world).reshape(-1, 4, 4)


# --- Files


def inside(folder, name):
    """The path of a file that another one names, if it is within the folder."""
    name = urllib.parse.unquote(name).replace("\\", "/")
    if re.match(r"^([a-zA-Z][a-zA-Z0-9+.-]*:|/)", name):
        return None
    path = (folder / name).resolve()
    return path if path.is_relative_to(folder.resolve()) and path.is_file() else None


def opened(data):
    """A picture out of bytes, turned the way that it is meant to be seen, or None when Pillow can't read it."""
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
        return ImageOps.exif_transpose(img)
    except Exception:  # noqa: BLE001 - Pillow raises many kinds for damaged files
        return None


# --- glTF, GLB and VRM

# What Python raises when a file has something else in a place than glTF has there.
DAMAGED = (KeyError, IndexError, ValueError, TypeError, AttributeError, struct.error, UnicodeDecodeError, RecursionError)
NUMBERS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


class GltfFile:
    def __init__(self, path):
        self.path, raw = path, path.read_bytes()
        self.binary = b""
        if raw[:4] == b"glTF":
            at, text = 12, b"{}"
            while at + 8 <= len(raw):
                size, kind = struct.unpack_from("<I4s", raw, at)
                if kind == b"JSON":
                    text = raw[at + 8 : at + 8 + size]
                elif kind[:3] == b"BIN":
                    self.binary = raw[at + 8 : at + 8 + size]
                at += 8 + size
            if text == b"{}":
                raise ValueError("it ends too early")
        else:
            text = raw
        self.g = json.loads(text.decode("utf-8", "replace"))
        # `lost` has why a texture can't be had, by its number.
        self.buffers, self.views, self.pictures, self.lost, self.left = {}, {}, {}, {}, {}

    def leave(self, what, kind, name, why):
        """Notes what a material, a mesh or an animation has to do without."""
        self.left.setdefault((what, kind, why), []).append(name)

    def left_out(self):
        """A line for each kind of thing that was left out."""
        return [left_out(self.path.name, what, kind, names, why) for (what, kind, why), names in self.left.items()]

    def uri(self, uri):
        """The bytes of a file that this one names, or None when it is not beside it."""
        if uri.startswith("data:"):
            return base64.b64decode(uri.split(",", 1)[1])
        path = inside(self.path.parent, uri)
        return path.read_bytes() if path else None

    def buffer(self, i):
        if i not in self.buffers:
            uri = self.g["buffers"][i].get("uri")
            data = self.uri(uri) if uri else self.binary
            if data is None:
                raise Refused(f"the file {uri}, which holds the shape of the model, is not beside it")
            self.buffers[i] = data
        return self.buffers[i]

    def view(self, i):
        """The bytes of a buffer view, and the step from one element to the next."""
        if i not in self.views:
            v = self.g["bufferViews"][i]
            packed = v.get("extensions", {}).get("EXT_meshopt_compression") or v.get("extensions", {}).get("KHR_meshopt_compression")
            if packed:
                self.views[i] = unpacked(packed, self.buffer(packed["buffer"])), packed["byteStride"]
            else:
                at = v.get("byteOffset", 0)
                self.views[i] = self.buffer(v["buffer"])[at : at + v["byteLength"]], v.get("byteStride", 0)
        return self.views[i]

    def numbers(self, i, whole=False):
        a = self.g["accessors"][i]
        kind, width, count = NUMBERS[a["componentType"]], WIDTHS[a["type"]], a["count"]
        if count * width > MOST_NUMBERS:
            raise Refused("the model is too large")

        def read(view, offset, n, kind, width):
            data, step = self.view(view)
            tight = np.dtype(kind).itemsize * width
            if step in (0, tight):
                return np.frombuffer(data, kind, n * width, offset).reshape(n, width)
            rows = np.lib.stride_tricks.as_strided(np.frombuffer(data, np.uint8)[offset:], (n, tight), (step, 1)) if offset + step * (n - 1) + tight <= len(data) else None
            if rows is None:
                raise ValueError("a buffer is too short")
            return np.ascontiguousarray(rows).view(kind).reshape(n, width)

        out = read(a["bufferView"], a.get("byteOffset", 0), count, kind, width) if "bufferView" in a else np.zeros((count, width), kind)
        if "sparse" in a:
            s = a["sparse"]
            out = out.copy()
            at = read(s["indices"]["bufferView"], s["indices"].get("byteOffset", 0), s["count"], NUMBERS[s["indices"]["componentType"]], 1)[:, 0]
            out[at] = read(s["values"]["bufferView"], s["values"].get("byteOffset", 0), s["count"], kind, width)
        if whole or kind == np.float32:
            return out
        if not a.get("normalized"):
            return out.astype(np.float32)
        return np.maximum(out.astype(np.float32) / np.iinfo(kind).max, -1.0)

    def picture(self, i):
        """The picture of a texture, or None when it can't be had."""
        if i not in self.pictures:
            t = self.g["textures"][i]
            more = t.get("extensions", {})
            source = t.get("source")
            for e in ("EXT_texture_webp", "EXT_texture_avif", "MSFT_texture_dds"):
                if e in more and source is None:
                    source = more[e]["source"]
            img = None
            if source is None:
                self.lost[i] = "a texture is in the KTX2 format, which can't be read here. Export the model with PNG or JPEG textures"
            else:
                x = self.g["images"][source]
                data = self.view(x["bufferView"])[0] if "bufferView" in x else self.uri(x.get("uri", ""))
                if data is None:
                    self.lost[i] = f"the file {x.get('uri')}, which the model names, is not beside it"
                elif (img := opened(bytes(data))) is None:
                    self.lost[i] = f"the texture {x.get('name') or x.get('uri') or source} can't be read"
            self.pictures[i] = img
        return self.pictures[i]


def unpacked(x, data):
    """A buffer view that meshoptimizer has packed."""
    import meshoptimizer

    raw = np.frombuffer(data, np.uint8, x["byteLength"], x.get("byteOffset", 0))
    count, step = x["count"], x["byteStride"]
    if count * step > MOST_NUMBERS:
        raise Refused("the model is too large")
    if x["mode"] == "ATTRIBUTES":
        out = np.ascontiguousarray(meshoptimizer.decode_vertex_buffer(count, step, raw))
        way = {"OCTAHEDRAL": meshoptimizer.decode_filter_oct, "QUATERNION": meshoptimizer.decode_filter_quat, "EXPONENTIAL": meshoptimizer.decode_filter_exp}.get(x.get("filter", "NONE"))
        if way:
            out = way(out, count, step)
        return out.tobytes()
    if x["mode"] == "TRIANGLES":
        return np.asarray(meshoptimizer.decode_index_buffer(count, step, raw)).astype({2: np.uint16, 4: np.uint32}[step]).tobytes()
    return np.asarray(meshoptimizer.decode_index_sequence(count, step, raw)).astype({2: np.uint16, 4: np.uint32}[step]).tobytes()


def channel(img, name):
    """One channel of a picture as a picture of its own."""
    return img.convert("RGBA").getchannel(name) if img is not None else None


def factors(x, count):
    """The numbers of a field that has so many of them."""
    out = [float(v) for v in x]
    if len(out) != count:
        raise ValueError(f"{x} are not {count} numbers")
    return out


def place_of(t):
    """Where a picture of a material lies: the number of its texture coordinates, and what a KHR_texture_transform does to them."""
    moves = t.get("extensions", {}).get("KHR_texture_transform") or {}
    offset, scale = factors(moves.get("offset", [0, 0]), 2), factors(moves.get("scale", [1, 1]), 2)
    return int(moves.get("texCoord", t.get("texCoord", 0))), *offset, *scale, float(moves.get("rotation", 0.0))


def raised(img, by):
    """A picture of a relief that is so many times as high."""
    if img is None or by == 1:
        return img
    n = (np.asarray(img.convert("RGB"), np.float32) / 127.5 - 1) * [by, by, 1]
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    return Image.fromarray(np.round((n + 1) * 127.5).astype(np.uint8))


def mean(img):
    return float(np.asarray(img, np.float32).mean()) / 255


# The extensions of a material that `look_of` reads.
READ = ("KHR_materials_pbrSpecularGlossiness", "KHR_materials_anisotropy", "KHR_materials_transmission", "KHR_materials_emissive_strength")
UNREAD = "Nothing here reads it, so the other fields of the material say all about its look"


def look_of(f, m, i):
    out = Look(str(m.get("name") or f"material_{i}"))
    more, p = m.get("extensions", {}), m.get("pbrMetallicRoughness", {})
    old, along = more.get("KHR_materials_pbrSpecularGlossiness"), more.get("KHR_materials_anisotropy", {})
    # The first of the pictures that a material has says where all of them lie on the mesh.
    pictures = {
        "color": p.get("baseColorTexture") if old is None else old.get("diffuseTexture"), "metal and roughness": p.get("metallicRoughnessTexture") if old is None else old.get("specularGlossinessTexture"),
        "relief": m.get("normalTexture"), "glow": m.get("emissiveTexture"), "way of the hair": along.get("anisotropyTexture"),
    }  # fmt: skip
    first = next((t for t in pictures.values() if t), None)
    if first:
        out.uv_set, out.moves = place_of(first)[0], first.get("extensions", {}).get("KHR_texture_transform")
    apart = {k for k, t in pictures.items() if t and place_of(t) != place_of(first)}
    shown = lambda k: f.picture(pictures[k]["index"]) if pictures[k] else None
    lying = lambda k: shown(k) if k not in apart else None
    out.base, both = shown("color"), shown("metal and roughness")
    if old is None:
        out.color = factors(p.get("baseColorFactor", [1, 1, 1, 1]), 4)
        out.roughness, out.metallic = factors([p.get("roughnessFactor", 1.0), p.get("metallicFactor", 1.0)], 2)
        out.rough, out.metal = channel(both, "G"), channel(both, "B")
    else:
        out.color = factors(old.get("diffuseFactor", [1, 1, 1, 1]), 4)
        out.roughness, out.metallic = 1.0 - float(old.get("glossinessFactor", 1.0)), 0.0
        if both is not None:
            out.rough, out.roughness = ImageOps.invert(channel(both, "A")), 1.0
    if both is not None and "metal and roughness" in apart:
        out.roughness, out.metallic = out.roughness * mean(out.rough), out.metallic * (mean(out.metal) if out.metal is not None else 1.0)
        out.rough = out.metal = None
    if "KHR_materials_anisotropy" in more:
        out.runs = float(along.get("anisotropyRotation", 0.0))
        if (ways := lying("way of the hair")) is not None:
            a = np.asarray(ways.convert("RGB"), np.float32) / 127.5 - 1
            out.runs = out.runs + np.arctan2(a[..., 1], a[..., 0])
    through = more.get("KHR_materials_transmission", {})
    out.passes, out.passes_by_picture = float(through.get("transmissionFactor", 0.0)), "transmissionTexture" in through
    out.normal = raised(lying("relief"), float((m.get("normalTexture") or {}).get("scale", 1.0)))
    out.emissive, out.glow = lying("glow"), factors(m.get("emissiveFactor", [0, 0, 0]), 3)
    strength = float(more.get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1.0))
    out.glow = [x * strength for x in out.glow] if out.emissive is not None or not pictures["glow"] else [0.0, 0.0, 0.0]
    out.alpha, out.cutoff, out.two_sided = m.get("alphaMode", "OPAQUE"), float(m.get("alphaCutoff", 0.5)), bool(m.get("doubleSided", False))
    if out.alpha not in ("OPAQUE", "MASK", "BLEND"):
        raise ValueError(f"alphaMode is {out.alpha!r}")
    out.extras = m["extras"] if isinstance(m.get("extras"), dict) else {}
    out.lost = {k: f.lost[t["index"]] for k, t in pictures.items() if t and t["index"] in f.lost}
    left(f, m, out, pictures, apart)
    return out


def left(f, m, look, pictures, apart):
    """Notes what of a material is left out. `apart` has the pictures that lie elsewhere on the mesh than the first one."""
    glow = {"glow": ", so nothing glows"}
    for k in pictures:
        what = f"the picture of the {k} of"
        if why := look.lost.get(k):
            f.leave(what, "material", look.name, f"{why[0].upper()}{why[1:]}{glow.get(k, '')}")
        elif k in apart:
            then = glow | {"metal and roughness": ", so the mean of it is everywhere"}
            f.leave(what, "material", look.name, f"It lies elsewhere on the mesh than the first picture of its material{then.get(k, '')}. Bake both to one UV map")
    if m.get("occlusionTexture"):
        f.leave("the occlusion of", "material", look.name, "The engine finds itself how much light gets where")
    for x in m.get("extensions", {}):
        if x not in READ:
            f.leave(f"{x} of", "material", look.name, UNREAD)


def moved(uv, t):
    """Texture coordinates after a KHR_texture_transform."""
    if not t or uv is None:
        return uv
    c, s = np.cos(t.get("rotation", 0.0)), np.sin(t.get("rotation", 0.0))
    return (uv * t.get("scale", [1, 1])) @ np.array([[c, -s], [s, c]]) + t.get("offset", [0, 0])


def draco(f, p):
    """The attributes and corners of a primitive that Draco has packed."""
    import DracoPy

    x = p["extensions"]["KHR_draco_mesh_compression"]
    mesh = DracoPy.decode(bytes(f.view(x["bufferView"])[0]))
    out = {}
    for name, unique in x["attributes"].items():
        a = np.asarray(mesh.get_attribute_by_unique_id(unique)["data"])
        meta = f.g["accessors"][p["attributes"][name]]
        if meta.get("normalized") and a.dtype != np.float32:
            a = np.maximum(a.astype(np.float32) / np.iinfo(NUMBERS[meta["componentType"]]).max, -1.0)
        out[name] = a.reshape(len(a), -1)
    return out, np.asarray(mesh.faces).astype(np.int64).reshape(-1, 3)


def read_gltf(path):
    f, out = GltfFile(path), Model(path)
    g = f.g
    nodes = g.get("nodes", [])
    out.parents = [None] * len(nodes)
    for i, n in enumerate(nodes):
        out.names.append(str(n.get("name") or f"node_{i}"))
        for c in n.get("children", []):
            out.parents[c] = i
        if "matrix" in n:
            m = np.array(n["matrix"], float).reshape(4, 4).T
        else:
            m = np.eye(4)
            m[:3, :3] = turn(n.get("rotation", [0, 0, 0, 1])) * np.array(n.get("scale", [1, 1, 1]), float)
            m[:3, 3] = n.get("translation", [0, 0, 0])
        out.local.append(m)
        aim = n.get("extensions", {}).get("VRMC_node_constraint", {}).get("constraint", {}).get("aim")
        if aim:
            out.aims[i] = aim["source"]
    says(out, g)
    if out.vrm == "0":
        # People in VRM 0 look along -z.
        for i, p in enumerate(out.parents):
            if p is None:
                out.local[i] = np.diag([-1.0, 1.0, -1.0, 1.0]) @ out.local[i]
    out.place()
    if not np.isfinite(out.world).all():
        raise ValueError("a node has no place")
    out.looks = [look_of(f, m, i) for i, m in enumerate(g.get("materials", []))]
    # VRM 0 has the look of all materials in one list, where this shader is that of glTF.
    for look, x in zip(out.looks, g.get("extensions", {}).get("VRM", {}).get("materialProperties", [])):
        if (shader := x.get("shader", "VRM_USE_GLTFSHADER")) != "VRM_USE_GLTFSHADER":
            f.leave(f"the shader {shader} of", "material", look.name, UNREAD)
    shown = drawn_nodes(g)
    for i, n in enumerate(nodes):
        if "mesh" not in n or i not in shown:
            continue
        m = g["meshes"][n["mesh"]]
        names = (m.get("extras") or {}).get("targetNames", []) if isinstance(m.get("extras"), dict) else []
        skin = g["skins"][n["skin"]] if "skin" in n else None
        for p in m["primitives"]:
            if p.get("mode", 4) not in (4, 5, 6):
                f.leave("lines and points of", "mesh", out.names[i], "They have no surface")
                continue
            packed, tris = draco(f, p) if "KHR_draco_mesh_compression" in p.get("extensions", {}) else ({}, None)
            get = lambda name, whole=False: packed[name] if name in packed else f.numbers(p["attributes"][name], whole) if name in p["attributes"] else None
            pos = get("POSITION")
            if pos is None or len(pos) == 0:
                f.leave("empty parts of", "mesh", out.names[i], "They have no corners or no triangles")
                continue
            if tris is None:
                index = f.numbers(p["indices"], True)[:, 0].astype(np.int64) if "indices" in p else np.arange(len(pos))
                tris = listed(index, p.get("mode", 4))
            if len(tris) == 0:
                f.leave("empty parts of", "mesh", out.names[i], "They have no corners or no triangles")
                continue
            if tris.max() >= len(pos):
                f.leave("damaged parts of", "mesh", out.names[i], "Their triangles have corners that are not there")
                continue
            look = p.get("material")
            made = out.looks[look] if look is not None else None
            of = made.uv_set if made else None
            uv = moved(get(f"TEXCOORD_{of or 0}"), made.moves if made else None)
            if uv is None and of is not None:
                raise Refused(f'the mesh "{out.names[i]}" in {path.name} has no TEXCOORD_{of}, by which the pictures of its material "{made.name}" lie on it. Give it texture coordinates (a UV map in Blender), or take the pictures out of the material')
            part = Part(out.names[i], i, look, pos.astype(float), tris, get("NORMAL"), uv, get("COLOR_0"))
            if skin:
                sets = [k for k in range(4) if f"JOINTS_{k}" in p["attributes"]]
                if sets:
                    nodes_of = np.array(skin["joints"], int)
                    if nodes_of.min() < 0 or nodes_of.max() >= len(nodes):
                        raise ValueError("a skin names a node that is not there")
                    part.joints = nodes_of[np.concatenate([get(f"JOINTS_{k}", True) for k in sets], 1).astype(int)]
                    part.weights = np.concatenate([get(f"WEIGHTS_{k}") for k in sets], 1).astype(float)
                    if "inverseBindMatrices" in skin:
                        inverse = f.numbers(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
                    else:
                        inverse = np.linalg.inv(out.world[nodes_of])
                    if len(inverse) < len(nodes_of) or not np.isfinite(inverse).all():
                        raise ValueError("a skin says too little about its bones")
                    part.inverse = {int(j): inverse[k] for k, j in enumerate(nodes_of)}
            for k, t in enumerate(p.get("targets", [])):
                if "POSITION" in t:
                    by, name = f.numbers(t["POSITION"]), str(names[k]) if k < len(names) else f"shape_{k}"
                    if by.shape != pos.shape:
                        f.leave("damaged shapes:", "blend shape", f"{out.names[i]}.{name}", "They have another number of corners than their mesh")
                    elif np.abs(by).max() > 0:
                        part.morphs[name], part.order[name] = by.astype(float), k
            wide = ((part.pos, (3,)), (part.nor, (3,)), (part.uv, (2,)), (part.color, (3, 4)), (part.joints, (4, 8, 12, 16)), (part.weights, (4, 8, 12, 16)))
            if any(a is not None and (len(a) != len(pos) or a.shape[1] not in widths) for a, widths in wide) or tris.min() < 0 or not np.isfinite(pos).all():
                raise ValueError(f"the numbers of the mesh {part.name} do not fit each other")
            out.parts.append(part)
    out.missing += dict.fromkeys(f.lost.values())
    out.left_out = f.left_out()
    return out


def drawn_nodes(g):
    """The nodes of the scene that the file shows."""
    if not g.get("scenes"):
        return set(range(len(g.get("nodes", []))))
    todo, seen = list(g["scenes"][g.get("scene", 0)].get("nodes", [])), set()
    while todo:
        i = todo.pop()
        if i not in seen:
            seen.add(i)
            todo += g["nodes"][i].get("children", [])
    return seen


def listed(index, mode):
    """Triangles out of a list of corners, a strip or a fan."""
    if mode == 4:
        return index[: len(index) // 3 * 3].reshape(-1, 3)
    if mode == 5:
        t = np.stack([index[:-2], index[1:-1], index[2:]], 1)
        t[1::2] = t[1::2, [1, 0, 2]]
        return t
    return np.stack([np.full(len(index) - 2, index[0]), index[1:-1], index[2:]], 1)


# What VRM 0 calls the expressions that VRM 1.0 has other names for.
OLD_EXPRESSIONS = {"blink": "blink", "blink_l": "blinkLeft", "blink_r": "blinkRight", "a": "aa"}


def says(out, g):
    """What a glTF file tells about where it is from, and what a VRM file tells about its bones and its face. `vrm` becomes the version of
    VRM, `humanoid` the nodes of its bones, with the names of VRM 1.0, `expressions` the node, the number of the blend shape and its share
    for each of those of VRM 1.0, and `gaze` how far the eyes turn for each degree that someone looks aside."""
    out.vrm, out.humanoid, out.expressions, out.gaze = "", {}, {}, 1.0
    asset = g.get("asset", {})
    more = asset.get("extras") if isinstance(asset.get("extras"), dict) else {}
    out.title, out.author, out.source, out.license = (str(more.get(k, "")) for k in ("title", "author", "source", "license"))
    e = g.get("extensions", {})
    if "VRMC_vrm_animation" in e:
        out.humanoid = {k: int(v["node"]) for k, v in e["VRMC_vrm_animation"].get("humanoid", {}).get("humanBones", {}).items()}
    if "VRMC_vrm" in e:
        x = e["VRMC_vrm"]
        out.vrm, out.humanoid = "1", {k: int(v["node"]) for k, v in x.get("humanoid", {}).get("humanBones", {}).items()}
        meta = x.get("meta", {})
        out.title, out.author = str(meta.get("name", "")), ", ".join(map(str, meta.get("authors", [])))
        out.license = meta.get("otherLicenseUrl") or meta.get("licenseUrl") or out.license
        out.expressions = {k: [(int(b["node"]), int(b["index"]), float(b.get("weight", 1.0))) for b in v.get("morphTargetBinds", [])] for k, v in x.get("expressions", {}).get("preset", {}).items()}
        look = x.get("lookAt", {})
        out.gaze = gaze_of(look.get("type", "bone") == "bone", look.get("rangeMapHorizontalOuter", {}), "inputMaxValue", "outputScale")
    elif "VRM" in e:
        x = e["VRM"]
        bones = {b["bone"]: int(b["node"]) for b in x.get("humanoid", {}).get("humanBones", [])}
        out.vrm, out.humanoid = "0", {THUMBS_OF_VRM_0.get(k, k): n for k, n in bones.items()}
        groups = x.get("blendShapeMaster", {}).get("blendShapeGroups", [])
        holder = {n["mesh"]: i for i, n in enumerate(g.get("nodes", [])) if "mesh" in n}
        out.expressions = {OLD_EXPRESSIONS[b["presetName"]]: [(holder.get(y["mesh"], -1), int(y["index"]), float(y.get("weight", 100)) / 100) for y in b.get("binds", [])] for b in groups if b.get("presetName") in OLD_EXPRESSIONS}
        meta = x.get("meta", {})
        out.title, out.author = str(meta.get("title", "")), str(meta.get("author", ""))
        out.license = meta.get("otherLicenseUrl") or meta.get("licenseName") or out.license
        look = x.get("firstPerson", {})
        out.gaze = gaze_of(look.get("lookAtTypeName", "Bone") == "Bone", look.get("lookAtHorizontalOuter", {}), "xRange", "yRange")
    if out.vrm and out.title:
        out.source = f"{out.title} by {out.author}" if out.author else out.title


def gaze_of(by_bones, range_, most, turns):
    """How many degrees the eyes turn for each one that someone looks aside. Eyes that are blend shapes do not turn."""
    if not by_bones:
        return 0.0
    return float(np.clip(range_[turns] / range_[most], 0, 1)) if range_.get(most) and turns in range_ else 1.0


def turn(q):
    x, y, z, w = np.array(q, float) / max(np.linalg.norm(q), 1e-12)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def need_gltf(path):
    """Refuses a file that is no glTF, GLB or VRM."""
    if not path.exists():
        raise Refused(f"there is no file {path}")
    if path.is_dir():
        there = sorted(p for p in path.iterdir() if p.suffix.lower() in KINDS)
        raise Refused(f"{path} is a folder. Name the model in it", there or KINDS)
    if path.suffix.lower() not in KINDS:
        raise Refused(f"{path.name} is no glTF, GLB or VRM file. {'Unpack it first' if path.suffix.lower() == '.zip' else EXPORT}", KINDS)
    if path.stat().st_size > MOST_BYTES:
        raise Refused(f"{path.name} is larger than {MOST_BYTES >> 30} GB")


def read(path):
    """The model in a file. Files that are damaged are refused."""
    need_gltf(path)
    try:
        out = read_gltf(path)
    except DAMAGED as e:
        raise Refused(f"{path.name} is damaged, or it is no {path.suffix.lower()[1:]} file: {type(e).__name__} {e}") from None
    if not out.parts:
        raise Refused(f"{path.name} has no shape in it, so it may hold an animation alone")
    return out
