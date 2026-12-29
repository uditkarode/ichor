"""Reads a model with or without bones from a file of any kind that tools/add_character.py takes, as one `Model`.

The files come from anywhere, so nothing outside of the given file or folder is read, and sizes have limits.
"""
import base64
import io
import json
import pathlib
import re
import stat
import struct
import urllib.parse
import zipfile

import numpy as np
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 1 << 28
MOST_BYTES, MOST_FILES, MOST_NUMBERS = 2 << 30, 5000, 200_000_000
# The first kinds say the most about a character.
KINDS = (".vrm", ".glb", ".gltf", ".fbx", ".usdz", ".usdc", ".usda", ".usd", ".obj")
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".tga", ".bmp", ".tif", ".tiff", ".dds")


class Refused(Exception):
    """Why something can't be done, what would be possible, and an example. Where several things are wrong at once, `all` has one
    of these for each of them. `file` is the one to change, and `has` what there is to choose from, such as its nodes."""

    def __init__(self, why, valid=(), example="", all=(), file="", has=None):
        super().__init__(why)
        self.why, self.valid, self.example, self.all, self.file, self.has = why, list(valid), example, list(all), file, has or {}


class Look:
    """A material. Pictures are of Pillow, or None. `rough` and `metal` are pictures with one channel."""

    def __init__(self, name):
        self.name, self.color, self.roughness, self.metallic, self.glow = name, [1.0, 1.0, 1.0, 1.0], 0.8, 0.0, [0.0, 0.0, 0.0]
        self.base = self.normal = self.rough = self.metal = self.shine = self.emissive = None
        self.alpha, self.cutoff, self.two_sided = "OPAQUE", 0.5, False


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
        # Names of bones of the VRM standard with their nodes, and what the file says about who made it.
        self.humanoid, self.license, self.author, self.title = {}, "", "", ""
        # Bones that always point at another one.
        self.aims = {}
        self.missing = []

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


def unzip(path, to):
    """Unpacks an archive into an empty folder. Entries that point out of it, links and anything too large are refused."""
    with zipfile.ZipFile(path) as z:
        entries = [e for e in z.infolist() if not e.is_dir()]
        if len(entries) > MOST_FILES or sum(e.file_size for e in entries) > MOST_BYTES:
            raise Refused(f"{path.name} holds more than {MOST_FILES} files or {MOST_BYTES >> 30} GB")
        for e in entries:
            name = e.filename.replace("\\", "/")
            out = (to / name).resolve()
            if stat.S_ISLNK(e.external_attr >> 16) or name.startswith("/") or re.match(r"^[a-zA-Z]:", name) or not out.is_relative_to(to.resolve()):
                raise Refused(f"{path.name} holds the entry {e.filename!r}, which points out of the archive")
            if "__MACOSX/" in name or name.split("/")[-1].startswith("."):
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            left = e.file_size
            with z.open(e) as a, open(out, "wb") as b:
                while chunk := a.read(min(1 << 20, left + 1)):
                    left -= len(chunk)
                    if left < 0:
                        raise Refused(f"{path.name} holds the entry {e.filename!r}, which is larger than it says")
                    b.write(chunk)
    return to


def find_model(source, scratch):
    """The file with the model, and the folder that its pictures may be in."""
    given = source.name
    if not source.exists():
        raise Refused(f"there is no file or folder {source}")
    if source.is_file() and source.suffix.lower() == ".zip":
        try:
            source = unzip(source, scratch)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError) as e:
            raise Refused(f"{source.name} can't be unpacked: {e}") from None
    if source.is_file():
        if source.suffix.lower() not in KINDS:
            raise Refused(f"{source.name} is no model that can be read", [*KINDS, ".zip", "a folder with one of them"])
        if source.stat().st_size > MOST_BYTES:
            raise Refused(f"{source.name} is larger than {MOST_BYTES >> 30} GB")
        # Exports often have their pictures in a folder beside that of the model.
        return source, source.parent
    files = sorted(p for p in source.rglob("*") if p.is_file() and not p.is_symlink())[: MOST_FILES * 4]
    # Packs often come with inner archives, such as source/model.zip.
    models = [p for p in files if p.suffix.lower() in KINDS]
    if not models:
        inner = [p for p in files if p.suffix.lower() == ".zip"]
        if len(inner) == 1 and scratch in inner[0].parents:
            to = inner[0].with_suffix("")
            to.mkdir(exist_ok=True)
            return find_model(unzip(inner[0], to), scratch)
        raise Refused(f"there is no model in {given}", KINDS)
    # The same model in several formats counts once.
    by_name = {}
    for p in sorted(models, key=lambda p: (KINDS.index(p.suffix.lower()), len(p.parts))):
        by_name.setdefault(p.stem.lower(), p)
    if len(by_name) > 1:
        packed = scratch in by_name[next(iter(by_name))].parents
        shown = [str(p.relative_to(source) if packed else p) for p in by_name.values()]
        example = f"ichor add character from={'FOLDER/' if packed else ''}{shown[0]} game=games/x moves=man"
        raise Refused(f"there are {len(by_name)} models in {given}. {'Unpack it and name' if packed else 'Name'} one of them", shown[:40], example)
    return next(iter(by_name.values())), source


def opened(data):
    """A picture out of bytes, turned the way that it is meant to be seen, or None when Pillow can't read it."""
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
        return ImageOps.exif_transpose(img)
    except Exception:  # noqa: BLE001 - Pillow raises many kinds for damaged files
        return None


LICENSES = (
    (r"creativecommons\.org/publicdomain/zero|\bcc0\b|cc-0|public domain", "CC0"), (r"creativecommons\.org/licenses/by-nc-nd|cc[- ]by[- ]nc[- ]nd", "CC-BY-NC-ND"),
    (r"creativecommons\.org/licenses/by-nc-sa|cc[- ]by[- ]nc[- ]sa", "CC-BY-NC-SA"), (r"creativecommons\.org/licenses/by-nc|cc[- ]by[- ]nc|noncommercial", "CC-BY-NC"),
    (r"creativecommons\.org/licenses/by-sa|cc[- ]by[- ]sa", "CC-BY-SA"), (r"creativecommons\.org/licenses/by-nd|cc[- ]by[- ]nd", "CC-BY-ND"),
    (r"creativecommons\.org/licenses/by|cc[- ]by|creative commons attribution", "CC-BY"), (r"\bmit license|permission is hereby granted, free of charge", "MIT"),
    (r"apache license", "Apache-2.0"),
)


def license_in(text):
    """The short name of a license that a text gives or links to, or nothing."""
    for pattern, name in LICENSES:
        if re.search(pattern, text, re.IGNORECASE):
            return name
    return ""


def license_beside(path, folder):
    """The license in a text file beside the model or in the folder that holds it."""
    for at in dict.fromkeys((path.parent, folder)):
        for f in sorted(at.iterdir()):
            if f.is_file() and not f.is_symlink() and re.match(r"(license|licence|copying|readme|credits)", f.name, re.IGNORECASE) and f.suffix.lower() in ("", ".txt", ".md", ".html"):
                found = license_in(f.read_bytes()[: 1 << 20].decode("utf-8", "replace"))
                if found:
                    return found, f.name
    return "", ""


# --- glTF, GLB and VRM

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
        self.buffers, self.views, self.pictures, self.missing = {}, {}, {}, []

    def uri(self, uri):
        if uri.startswith("data:"):
            return base64.b64decode(uri.split(",", 1)[1])
        path = inside(self.path.parent, uri)
        if path is None:
            self.missing.append(f"the file {uri}, which the model names, is not beside it")
            return None
        return path.read_bytes()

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
        """The picture of a texture."""
        if i not in self.pictures:
            t = self.g["textures"][i]
            more = t.get("extensions", {})
            source = t.get("source")
            for e in ("EXT_texture_webp", "EXT_texture_avif", "MSFT_texture_dds"):
                if e in more and source is None:
                    source = more[e]["source"]
            img = None
            if source is None:
                self.missing.append("a texture is in the KTX2 format, which can't be read here. Export the model with PNG or JPEG textures")
            else:
                x = self.g["images"][source]
                data = self.view(x["bufferView"])[0] if "bufferView" in x else self.uri(x.get("uri", ""))
                img = opened(bytes(data)) if data else None
                if data and img is None:
                    self.missing.append(f"the texture {x.get('name') or x.get('uri') or source} can't be read")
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


def look_of(f, m, i):
    out = Look(m.get("name") or f"material_{i}")
    more = m.get("extensions", {})
    shown = lambda t: f.picture(t["index"]) if t else None
    p = m.get("pbrMetallicRoughness", {})
    out.color = list(p.get("baseColorFactor", [1, 1, 1, 1]))
    out.base = shown(p.get("baseColorTexture"))
    out.roughness, out.metallic = p.get("roughnessFactor", 1.0), p.get("metallicFactor", 1.0)
    both = shown(p.get("metallicRoughnessTexture"))
    out.rough, out.metal = channel(both, "G"), channel(both, "B")
    if both is None and ("metallicFactor" not in p or "VRMC_materials_mtoon" in more or "KHR_materials_unlit" in more):
        # Files that say nothing about metal mean none, whatever the standard has as its default.
        out.metallic, out.roughness = 0.0, p.get("roughnessFactor", 0.8) if out.metallic == 0.0 else 0.8
    if "KHR_materials_pbrSpecularGlossiness" in more:
        x = more["KHR_materials_pbrSpecularGlossiness"]
        out.color, out.base = list(x.get("diffuseFactor", [1, 1, 1, 1])), shown(x.get("diffuseTexture"))
        out.roughness, out.metallic = 1.0 - x.get("glossinessFactor", 1.0), 0.0
        gloss = shown(x.get("specularGlossinessTexture"))
        if gloss is not None:
            out.rough, out.roughness = ImageOps.invert(channel(gloss, "A")), 1.0
    out.normal = shown(m.get("normalTexture"))
    out.emissive, out.glow = shown(m.get("emissiveTexture")), m.get("emissiveFactor", [0, 0, 0])
    strength = more.get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1.0)
    out.glow = [x * strength for x in out.glow]
    out.alpha, out.cutoff, out.two_sided = m.get("alphaMode", "OPAQUE"), m.get("alphaCutoff", 0.5), m.get("doubleSided", False)
    out.moves = (p.get("baseColorTexture") or {}).get("extensions", {}).get("KHR_texture_transform")
    out.uv_set = (out.moves or {}).get("texCoord", (p.get("baseColorTexture") or {}).get("texCoord", 0))
    return out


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
    out.place()
    out.looks = [look_of(f, m, i) for i, m in enumerate(g.get("materials", []))]
    shown = drawn_nodes(g, out.parents)
    for i, n in enumerate(nodes):
        if "mesh" not in n or i not in shown:
            continue
        m = g["meshes"][n["mesh"]]
        names = (m.get("extras") or {}).get("targetNames", []) if isinstance(m.get("extras"), dict) else []
        skin = g["skins"][n["skin"]] if "skin" in n else None
        for p in m["primitives"]:
            if p.get("mode", 4) not in (4, 5, 6):
                continue
            packed, tris = draco(f, p) if "KHR_draco_mesh_compression" in p.get("extensions", {}) else ({}, None)
            get = lambda name, whole=False: packed[name] if name in packed else f.numbers(p["attributes"][name], whole) if name in p["attributes"] else None
            pos = get("POSITION")
            if pos is None or len(pos) == 0:
                continue
            if tris is None:
                index = f.numbers(p["indices"], True)[:, 0].astype(np.int64) if "indices" in p else np.arange(len(pos))
                tris = listed(index, p.get("mode", 4))
            if len(tris) == 0 or tris.max() >= len(pos):
                continue
            look = p.get("material")
            made = out.looks[look] if look is not None else None
            uv = get(f"TEXCOORD_{getattr(made, 'uv_set', 0)}")
            uv = moved(uv if uv is not None else get("TEXCOORD_0"), getattr(made, "moves", None))
            part = Part(out.names[i], i, look, pos.astype(float), tris, get("NORMAL"), uv, get("COLOR_0"))
            if skin:
                sets = [k for k in range(4) if f"JOINTS_{k}" in p["attributes"]]
                if sets:
                    nodes_of = np.array(skin["joints"])
                    part.joints = nodes_of[np.concatenate([get(f"JOINTS_{k}", True) for k in sets], 1).astype(int)]
                    part.weights = np.concatenate([get(f"WEIGHTS_{k}") for k in sets], 1).astype(float)
                    if "inverseBindMatrices" in skin:
                        inverse = f.numbers(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
                    else:
                        inverse = np.linalg.inv(out.world[nodes_of])
                    part.inverse = {int(j): inverse[k] for k, j in enumerate(nodes_of[: len(inverse)])}
            for k, t in enumerate(p.get("targets", [])):
                if "POSITION" in t:
                    by = f.numbers(t["POSITION"])
                    if len(by) == len(pos) and np.abs(by).max() > 0:
                        name = str(names[k]) if k < len(names) else f"shape_{k}"
                        part.morphs[name], part.order[name] = by.astype(float), k
            out.parts.append(part)
    says(out, g)
    out.missing += dict.fromkeys(f.missing)
    return out


def drawn_nodes(g, parents):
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


def says(out, g):
    """What a glTF file tells about its author, its license and its bones."""
    asset = g.get("asset", {})
    more = asset.get("extras") if isinstance(asset.get("extras"), dict) else {}
    out.title, out.author = str(more.get("title", "")), str(more.get("author", ""))
    told = str(more.get("license", "")) or str(asset.get("copyright", ""))
    out.license = license_in(told) or told[:200]
    e = g.get("extensions", {})
    if "VRMC_vrm" in e:
        x = e["VRMC_vrm"]
        out.humanoid = {k: v["node"] for k, v in x.get("humanoid", {}).get("humanBones", {}).items()}
        meta = x.get("meta", {})
        out.title, out.author = str(meta.get("name", "")), ", ".join(map(str, meta.get("authors", [])))
        out.license = str(meta.get("licenseUrl", ""))
        out.expressions = {k: [(b["node"], b["index"], b.get("weight", 1.0)) for b in v.get("morphTargetBinds", [])] for k, v in x.get("expressions", {}).get("preset", {}).items()}
    elif "VRM" in e:
        x = e["VRM"]
        out.humanoid = {b["bone"]: b["node"] for b in x.get("humanoid", {}).get("humanBones", [])}
        groups = x.get("blendShapeMaster", {}).get("blendShapeGroups", [])
        holder = {n["mesh"]: i for i, n in enumerate(g.get("nodes", [])) if "mesh" in n}
        out.expressions = {b.get("presetName", ""): [(holder.get(y["mesh"], -1), y["index"], y.get("weight", 100) / 100) for y in b.get("binds", [])] for b in groups}
        meta = x.get("meta", {})
        out.title, out.author = str(meta.get("title", "")), str(meta.get("author", ""))
        out.license = str(meta.get("licenseName", "")).replace("_", "-") or str(meta.get("otherLicenseUrl", ""))


def turn(q):
    x, y, z, w = np.array(q, float) / max(np.linalg.norm(q), 1e-12)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


# --- FBX and OBJ


def numbers_of(items, width):
    return np.array(memoryview(items), dtype=float).reshape(-1, width) if len(items) else np.zeros((0, width))


def matrix(m):
    return np.array([[m.c0.x, m.c1.x, m.c2.x, m.c3.x], [m.c0.y, m.c1.y, m.c2.y, m.c3.y], [m.c0.z, m.c1.z, m.c2.z, m.c3.z], [0, 0, 0, 1]], float)


class Pictures:
    """Finds the pictures that a file names. Paths are often those of the computer that it was made on, so the name counts."""

    def __init__(self, folder):
        self.by_name, self.read = {}, {}
        for at in dict.fromkeys((folder, folder.parent if (folder.parent / "textures").is_dir() else folder)):
            for f in sorted(at.rglob("*"))[: MOST_FILES * 4]:
                if f.suffix.lower() in PICTURES and f.is_file() and not f.is_symlink():
                    self.by_name.setdefault(f.name.lower(), f)

    def find(self, name, content=None):
        key = re.split(r"[\\/]", name)[-1].lower()
        if key not in self.read:
            img = opened(content) if content else None
            if img is None and key in self.by_name:
                img = opened(self.by_name[key].read_bytes())
            if img is None:
                other = next((f for n, f in self.by_name.items() if pathlib.PurePath(n).stem == pathlib.PurePath(key).stem), None)
                img = opened(other.read_bytes()) if other else None
            self.read[key] = img
        return self.read[key]

    # What a picture shows, by the end of its name.
    ROLES = (
        ("normal", r"(normal|normals|normalgl|nrm|nor|_n|bump_normal)$"), ("rough", r"(roughness|rough|_r|rgh)$"), ("metal", r"(metallic|metalness|metal|_m)$"),
        ("shine", r"(specular|spec|gloss|glossiness|_s)$"), ("emissive", r"(emissive|emission|emit|_e)$"), ("base", r"(basecolor|base_color|albedo|diffuse|diff|color|colour|col|_d|_a|_bc)$"),
    )  # fmt: skip

    def guess(self, look, role, alone):
        """A picture that nobody names, whose own name tells what it is for."""
        for name, f in self.by_name.items():
            stem = re.sub(r"[ .-]", "_", pathlib.PurePath(name).stem)
            kind = next((k for k, pattern in self.ROLES if re.search(pattern, stem)), None)
            words = [w for w in re.split(r"[^a-z0-9]+", look.lower()) if len(w) > 2 and w not in ("mat", "material")]
            if kind == role and (alone or any(w in stem for w in words)):
                return self.find(f.name)
        return None


FBX_ROLES = {"base": ("base_color", "diffuse_color"), "normal": ("normal_map",), "rough": ("roughness",), "metal": ("metalness",), "shine": ("specular_color", "specular_factor"), "emissive": ("emission_color",)}
FBX_PROPS = {"DiffuseColor": "base", "NormalMap": "normal", "Bump": "normal", "SpecularColor": "shine", "EmissiveColor": "emissive", "ShininessExponent": "shine", "TransparentColor": "alpha", "TransparencyFactor": "alpha"}


def fbx_look(m, pictures, alone, missing):
    out = Look(m.name or "material")
    p = m.pbr
    c = p.base_color.value_vec4
    out.color = [c.x, c.y, c.z, 1.0]
    if p.roughness.has_value:
        out.roughness = p.roughness.value_vec4.x
    if p.metalness.has_value:
        out.metallic = p.metalness.value_vec4.x
    alpha = None
    for t in m.textures:
        role = FBX_PROPS.get(t.material_prop) or next((r for r, (word, *_) in {"base": ("base",), "normal": ("normal",), "rough": ("rough",), "metal": ("metal",)}.items() if word in t.material_prop.lower()), None)
        if role is None:
            continue
        name = t.texture.relative_filename or t.texture.filename
        img = pictures.find(name, bytes(t.texture.content) if t.texture.content else None)
        if img is None:
            missing.append(f"the texture {re.split(r'[\\/]', name)[-1] or t.texture.name} of {out.name} is not beside the file")
        elif role == "alpha":
            alpha = img
        elif getattr(out, role) is None:
            setattr(out, role, img)
    for role in ("base", "normal", "rough", "metal", "shine"):
        if getattr(out, role) is None:
            setattr(out, role, pictures.guess(out.name, role, alone))
    if out.base is not None:
        out.color = [1.0, 1.0, 1.0, 1.0]
        if alpha is not None and "A" not in out.base.getbands():
            out.base = out.base.convert("RGB")
            out.base.putalpha(alpha.convert("RGBA").getchannel("A" if "A" in alpha.getbands() else "R").resize(out.base.size))
            out.alpha = "MASK"
        elif "A" in out.base.getbands() and out.base.getchannel("A").getextrema()[0] < 128 and (alpha is not None or re.search(r"opacity|hair|lash|brow|glass|alpha|transp", out.name, re.IGNORECASE)):
            out.alpha = "MASK"
    for role in ("rough", "metal", "shine"):
        if getattr(out, role) is not None:
            setattr(out, role, getattr(out, role).convert("L"))
    if out.rough is not None:
        out.roughness = 1.0
    if out.metal is not None:
        out.metallic = 1.0
    return out


def read_fbx(path, folder):
    import ufbx

    try:
        if path.suffix.lower() == ".obj":
            scene = ufbx.load_file(str(path), load_external_files=True, ignore_missing_external_files=True)
        else:
            scene = ufbx.load_file(str(path), target_axes=ufbx.axes_right_handed_y_up, target_unit_meters=1.0, space_conversion=ufbx.SpaceConversion.MODIFY_GEOMETRY)
    except Exception as e:  # noqa: BLE001 - ufbx raises its own kinds
        raise Refused(f"{path.name} can't be read: {e}") from None
    out, pictures = Model(path), Pictures(folder)
    index = {n.typed_id: i for i, n in enumerate(scene.nodes)}
    for n in scene.nodes:
        out.names.append(n.name or f"node_{len(out.names)}")
        out.parents.append(index[n.parent.typed_id] if n.parent is not None else None)
        out.local.append(matrix(n.node_to_parent))
    out.place()
    of_look = {}
    for m in scene.materials:
        of_look[m.typed_id] = len(out.looks)
        out.looks.append(fbx_look(m, pictures, len(scene.materials) == 1, out.missing))
    for mesh in scene.meshes:
        if mesh.num_faces == 0 or not mesh.vertex_position.exists:
            continue
        for node in mesh.instances:
            read_mesh(out, mesh, node, index, of_look)
    out.missing = list(dict.fromkeys(out.missing))
    return out


def triangles(mesh):
    """The corners of the triangles of a mesh, and the face of each."""
    faces = [(f.index_begin, f.num_indices) for f in mesh.faces]
    begin, count = np.array(faces, np.int64).reshape(-1, 2).T
    out, owner = [], []
    for n in np.unique(count[count > 2]):
        of = np.flatnonzero(count == n)
        for k in range(1, n - 1):
            out.append(np.stack([begin[of], begin[of] + k, begin[of] + k + 1], 1))
            owner.append(of)
    if not out:
        return np.zeros((0, 3), np.int64), np.zeros(0, np.int64)
    return np.concatenate(out), np.concatenate(owner)


def read_mesh(out, mesh, node, index, of_look):
    vertex = np.array(mesh.vertex_indices, np.int64)
    if mesh.num_indices > MOST_NUMBERS // 16:
        raise Refused("the model is too large")

    def corner(attribute, width):
        if not attribute.exists:
            return None
        return numbers_of(attribute.values, width)[np.array(attribute.indices, np.int64)]

    pos, nor, uv = corner(mesh.vertex_position, 3), corner(mesh.vertex_normal, 3), corner(mesh.vertex_uv, 2)
    color = corner(mesh.vertex_color, 4)
    if uv is not None:
        uv = uv * [1, -1] + [0, 1]
    tris, owner = triangles(mesh)
    material = np.array(mesh.face_material, np.int64)[owner] if len(mesh.face_material) else np.zeros(len(tris), int)
    to_node = matrix(node.geometry_to_node)
    joints = weights = None
    inverse = {}
    if len(mesh.skin_deformers):
        skin = mesh.skin_deformers[0]
        clusters = [c for c in skin.clusters if c.bone_node is not None]
        slot = np.zeros((mesh.num_vertices, 8), np.int64)
        much, used = np.zeros((mesh.num_vertices, 8)), np.zeros(mesh.num_vertices, int)
        for c in clusters:
            bone = index[c.bone_node.typed_id]
            inverse[bone] = matrix(c.geometry_to_bone)
            at, w = np.array(c.vertices, np.int64), np.array(c.weights, float)
            keep = (w > 1e-4) & (at < mesh.num_vertices)
            at, w = at[keep], w[keep]
            full = used[at] >= 8
            # The least of eight makes room for a larger one.
            least = np.argmin(much[at], 1)
            k = np.where(full, least, np.minimum(used[at], 7))
            ok = ~full | (w > much[at, k])
            slot[at[ok], k[ok]], much[at[ok], k[ok]] = bone, w[ok]
            np.add.at(used, at[~full], 1)
        joints, weights = slot[vertex], much[vertex]
    morphs = {}
    for d in mesh.blend_deformers:
        for ch in d.channels:
            if len(ch.keyframes) == 0:
                continue
            shape = ch.keyframes[-1].shape
            by = np.zeros((mesh.num_vertices, 3))
            at = np.array(shape.offset_vertices, np.int64)
            by[at] = numbers_of(shape.position_offsets, 3)
            if np.abs(by).max() > 0:
                morphs[ch.name or shape.name] = by[vertex]
    for m in np.unique(material):
        used, corners = np.unique(tris[material == m].ravel(), return_inverse=True)
        look = of_look.get(mesh.materials[m].typed_id) if m < len(mesh.materials) else None
        pick = lambda a: a[used] if a is not None else None
        p = Part(node.name, index[node.typed_id], look, pos[used], corners.reshape(-1, 3), pick(nor), pick(uv), pick(color), pick(joints), pick(weights), inverse, {k: v[used] for k, v in morphs.items()})
        if joints is None:
            p.pos = p.pos @ to_node[:3, :3].T + to_node[:3, 3]
            if p.nor is not None:
                p.nor = p.nor @ np.linalg.pinv(to_node[:3, :3])
        out.parts.append(p)


# --- USD


def read_usd(path):
    from pxr import Usd, UsdGeom, UsdShade, UsdSkel

    stage = Usd.Stage.Open(str(path))
    if not stage:
        raise Refused(f"{path.name} can't be read")
    for layer in stage.GetUsedLayers():
        if layer.realPath and not pathlib.Path(layer.realPath.split("[")[0]).resolve().is_relative_to(path.parent.resolve()):
            raise Refused(f"{path.name} takes parts from {layer.realPath}, which is outside of its folder")
    out = Model(path)
    scale, up = UsdGeom.GetStageMetersPerUnit(stage), UsdGeom.GetStageUpAxis(stage)
    whole = np.diag([scale, scale, scale, 1.0])
    if up == "Z":
        whole = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1.0]]) @ whole
    out.names, out.parents, out.local = ["stage"], [None], [whole]
    to_np = lambda m: np.array(m, float).T
    archive = zipfile.ZipFile(path) if path.suffix.lower() == ".usdz" else None
    looks, skeletons, cache = {}, {}, UsdSkel.Cache()

    def picture(shader, name):
        """The picture and the channel that feed an input of a shader."""
        i = shader.GetInput(name)
        source = i.GetConnectedSources()[0] if i else []
        if not source:
            return None, None
        s = UsdShade.Shader(source[0].source.GetPrim())
        f = s.GetInput("file")
        asset = f.Get() if f else None
        if not asset:
            return None, None
        inner = re.split(r"[\[\]]", asset.path)[-1] or asset.path
        img = None
        if archive:
            hit = next((n for n in archive.namelist() if n == inner or n.split("/")[-1] == inner.split("/")[-1]), None)
            img = opened(archive.read(hit)) if hit and archive.getinfo(hit).file_size < MOST_BYTES else None
        else:
            at = inside(path.parent, asset.path)
            img = opened(at.read_bytes()) if at else None
        if img is None:
            out.missing.append(f"the texture {inner} can't be read")
        return img, source[0].sourceName

    def look(prim):
        material, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()
        if not material:
            return None
        key = str(material.GetPath())
        if key in looks:
            return looks[key]
        made = Look(material.GetPrim().GetName())
        found = material.ComputeSurfaceSource()
        shader = found[0] if isinstance(found, tuple) else found
        if shader:
            value = lambda n, other: (shader.GetInput(n).Get() if shader.GetInput(n) else None) or other
            made.color = [*value("diffuseColor", (0.6, 0.6, 0.6)), 1.0]
            made.roughness, made.metallic = float(value("roughness", 0.6)), float(value("metallic", 0.0))
            made.base, _ = picture(shader, "diffuseColor")
            made.normal, _ = picture(shader, "normal")
            for role, name in (("rough", "roughness"), ("metal", "metallic")):
                img, ch = picture(shader, name)
                if img is not None:
                    setattr(made, role, channel(img, {"r": "R", "g": "G", "b": "B", "a": "A"}.get(ch, "R")))
            if made.base is not None:
                made.color = [1.0, 1.0, 1.0, 1.0]
            if picture(shader, "opacity")[0] is not None:
                made.alpha = "MASK"
        looks[key] = len(out.looks)
        out.looks.append(made)
        return looks[key]

    def skeleton(root):
        if root.GetPath() in skeletons:
            return skeletons[root.GetPath()]
        s = UsdSkel.Skeleton(root)
        q = cache.GetSkelQuery(s)
        joints = [str(j) for j in s.GetJointsAttr().Get()]
        bind = [to_np(m) for m in s.GetBindTransformsAttr().Get()]
        first = len(out.names)
        for k, j in enumerate(joints):
            up_ = j.rpartition("/")[0]
            p = joints.index(up_) if up_ in joints else None
            out.names.append(j.rsplit("/", 1)[-1])
            out.parents.append(0 if p is None else first + p)
            out.local.append(bind[k] if p is None else np.linalg.inv(bind[p]) @ bind[k])
        skeletons[root.GetPath()] = first, joints, bind, q
        return skeletons[root.GetPath()]

    for prim in stage.TraverseAll():
        if not prim.IsA(UsdGeom.Mesh):
            continue
        mesh = UsdGeom.Mesh(prim)
        points, counts, index = mesh.GetPointsAttr().Get(), mesh.GetFaceVertexCountsAttr().Get(), mesh.GetFaceVertexIndicesAttr().Get()
        if not points or not counts:
            continue
        pos, counts, index = np.array(points, float), np.array(counts, int), np.array(index, int)
        begin = np.concatenate([[0], np.cumsum(counts)[:-1]])
        rows, owner = [], []
        for n in np.unique(counts[counts > 2]):
            of = np.flatnonzero(counts == n)
            for k in range(1, n - 1):
                rows.append(np.stack([begin[of], begin[of] + k, begin[of] + k + 1], 1))
                owner.append(of)
        corners, owner = np.concatenate(rows), np.concatenate(owner)

        def spread(values, how, indices=None, width=2):
            values = np.array(values, float).reshape(-1, width)
            if indices is not None and len(indices):
                values = values[np.array(indices, int)]
            return values if how == "faceVarying" else values[index] if how in ("vertex", "varying") else None

        uv = None
        for name in ("st", "st0", "UVMap", "map1"):
            v = UsdGeom.PrimvarsAPI(prim).GetPrimvar(name)
            if v and v.HasValue():
                uv = spread(v.Get(), v.GetInterpolation(), v.GetIndices())
                break
        nor = mesh.GetNormalsAttr().Get()
        nor = spread(nor, mesh.GetNormalsInterpolation(), width=3) if nor else None
        joints = weights = None
        inverse = {}
        b = UsdSkel.BindingAPI(prim)
        root = b.GetInheritedSkeleton()
        geometry = to_np(UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(0))
        if root and b.GetJointIndicesPrimvar().HasValue():
            first, names, bind, _ = skeleton(root.GetPrim())
            wide = b.GetJointIndicesPrimvar().GetElementSize()
            own = b.GetJointsAttr().Get()
            to = np.array([names.index(str(j)) for j in own]) if own else np.arange(len(names))
            joints = to[np.array(b.GetJointIndicesPrimvar().Get(), int).reshape(-1, wide)] + first
            weights = np.array(b.GetJointWeightsPrimvar().Get(), float).reshape(-1, wide)
            if len(joints) == 1:
                joints, weights = np.repeat(joints, len(pos), 0), np.repeat(weights, len(pos), 0)
            g = b.GetGeomBindTransformAttr().Get()
            g = to_np(g) if g else np.eye(4)
            # In meters and with y up, as all other kinds of files come.
            pos = pos @ whole[:3, :3].T
            nor = nor @ whole[:3, :3].T / scale if nor is not None else None
            inverse = {first + k: np.linalg.inv(m) @ g @ np.linalg.inv(whole) for k, m in enumerate(bind)}
        else:
            pos = pos @ geometry[:3, :3].T + geometry[:3, 3]
        pieces = [(look(s.GetPrim()), np.isin(owner, np.array(s.GetIndicesAttr().Get(), int))) for s in UsdShade.MaterialBindingAPI(prim).GetMaterialBindSubsets()] or [(look(prim), np.ones(len(owner), bool))]
        for l, chosen in pieces:
            if not chosen.any():
                continue
            used, tris = np.unique(corners[chosen].ravel(), return_inverse=True)
            v = index[used]
            out.parts.append(Part(prim.GetName(), 0, l, pos[v], tris.reshape(-1, 3), nor[used] if nor is not None else None, uv[used] * [1, -1] + [0, 1] if uv is not None else None, None, joints[v] if joints is not None else None, weights[v] if weights is not None else None, inverse))
    out.place()
    return out


def read(path, folder=None):
    """The model in a file, whose pictures may be anywhere in `folder`, or beside it. Files that are damaged are refused."""
    kind, folder = path.suffix.lower(), folder or path.parent
    try:
        out = read_gltf(path) if kind in (".glb", ".gltf", ".vrm") else read_usd(path) if kind.startswith(".usd") else read_fbx(path, folder)
    except (KeyError, IndexError, ValueError, TypeError, struct.error, UnicodeDecodeError, RecursionError) as e:
        raise Refused(f"{path.name} is damaged, or it is no {kind[1:]} file: {type(e).__name__} {e}") from None
    if not out.parts:
        raise Refused(f"{path.name} has no shape in it, so it may hold an animation alone")
    if not out.license:
        out.license, _ = license_beside(path, folder)
    return out
