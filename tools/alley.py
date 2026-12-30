# /// script
# requires-python = "==3.11.*"
# dependencies = ["bpy==5.0.1", "numpy", "pillow", "etcpak", "meshoptimizer==0.2.30a0", "scipy"]
# ///
"""Makes the alley of games/still out of the Blender scene "Hidden Alley" by Poly Haven, https://polyhaven.com, CC0.

Run it with: uv run tools/alley.py [OUT] [CACHE]
It downloads the scene, and larger versions of those of its pictures that Poly Haven has in 1K there, to assets/cache/alley: 3.2 GB. Most materials of the scene are pictures that glTF can name. Walls and the ground mix several of them by paint, dirt and noise, and those
are baked into pictures of their own: finer where someone in the alley can come close.
"""
import collections
import concurrent.futures as cf
import json
import math
import pathlib
import sys
import time
import urllib.request
import zipfile

import bpy
import numpy as np
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from deepen import deepen  # noqa: E402
from pack import Gltf, put, tangents  # noqa: E402

import scenery  # noqa: E402

Image.MAX_IMAGE_PIXELS = None

LEFT_OUT = ("LightBlocker_100Percent", "Sky", "paralax_interiors", "security_light_glass")
# Which surfaces are baked, together with others in one picture of so many pixels.
BAKED = {
    "alley_floor": (8192, ["floor_01_Main_02"]),
    "alley_walls": (8192, [f"modular_factory_facade_brick_worldspace_building_0{k}" for k in (1, 2, 5)]),
    "alley_house": (8192, [
        "modular_urban_apartments_facade_building_01", "modular_urban_apartments_facade_building_02", "modular_urban_apartments_facade", "modular_urban_apartments_facade_trim_01",
        "modular_factory_facade_trim_01", "modular_factory_facade_garage", "grey_plaster", "blocking_red_plaster_weathered",
    ]),
    "alley_beyond": (4096, ["modular_factory_facade_brick_worldspace_building_03", "modular_factory_facade_brick_worldspace_building_06", "ph_brick_worldspace"]),
}
# The walls whose bricks and joints get their real depth.
DEEP = ("alley_walls",)
FOLIAGE = ("leaves", "ivy", "grass", "weed")
# How many leaves hang in the air.
HANGING = 90
# Where one can walk, in the axes of Blender.
WALK = ((-2.2, 3.6), (-4.6, 13.6), (0.6, 2.2))
# A place counts as seen when a ray from there ends so many meters from it.
SEEN_NEAR = 0.35
PANES = ("blocking_glass_fake", "modular_factory_facade_windows_glass", "modular_urban_apartments_facade_glass")
BULBS = {"security_light_bulb": 450, "street_lamp_01_bulb": 900, "street_lamp_02_bulb": 900}

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCENE = "https://dl.polyhaven.org/file/ph-assets/Scenes/hidden_alley.zip"
API = "https://api.polyhaven.com"

begun = time.time()


def tell(*what) -> None:
    print(f"{time.time() - begun:6.1f}", *what, flush=True)


# --------------------------------------------------------------------------------------------------------------------
# Downloads


def fetch(url: str, to: pathlib.Path) -> None:
    if to.exists():
        return
    to.parent.mkdir(parents=True, exist_ok=True)
    part = to.with_name(to.name + ".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "scene-builder"}), timeout=300) as r, open(part, "wb") as f:
        while piece := r.read(1 << 20):
            f.write(piece)
    part.rename(to)


def answer(path: str):
    with urllib.request.urlopen(urllib.request.Request(f"{API}/{path}", headers={"User-Agent": "scene-builder"}), timeout=120) as r:
        return json.load(r)


def scene_files(folder: pathlib.Path) -> None:
    if (folder / "ph_hidden_alley.blend").exists():
        return
    zipped = folder.with_suffix(".zip")
    fetch(SCENE, zipped)
    with zipfile.ZipFile(zipped) as z:
        for i in z.infolist():
            to = (folder / i.filename).resolve()
            if not to.is_relative_to(folder.resolve()):
                raise SystemExit(f"{i.filename} would leave the folder")
        z.extractall(folder)
    zipped.unlink()


def finer_pictures(textures: pathlib.Path, out: pathlib.Path) -> None:
    """The scene's 1K pictures of surfaces in 4K, and those of things in 2K, under the names that they have in the scene."""
    names = [f.name for f in textures.iterdir() if "_1k." in f.name and not (out / f.name).exists()]
    if not names:
        return
    known = {k.lower(): (k, v["type"]) for t in ("models", "textures") for k, v in answer(f"assets?type={t}").items()}
    wanted = collections.defaultdict(list)
    for n in names:
        of = max((k for k in known if n.lower().startswith(k)), key=len, default=None)
        if of:
            wanted[known[of]].append(n)

    def one(asset) -> None:
        (name, kind), names = asset
        sizes, has = ("4k", "2k") if kind == 1 else ("2k",), {}
        files = answer(f"files/{name}").get("blend", {})
        for size in sizes:
            for path, f in files.get(size, {}).get("blend", {}).get("include", {}).items():
                has[path.rsplit("/", 1)[-1].lower()] = f["url"]
        for n in names:
            url = next((has[f] for f in (n.lower().replace("_1k.", f"_{s}.") for s in sizes) if f in has), None)
            if url:
                fetch(url, out / n)

    with cf.ThreadPoolExecutor(8) as pool:
        list(pool.map(one, wanted.items()))


# --------------------------------------------------------------------------------------------------------------------
# What materials are made of


def source(socket):
    """The socket that feeds this one, past the dots of the graph."""
    while socket.is_linked:
        s = socket.links[0].from_socket
        if s.node.bl_idname != "NodeReroute":
            return s
        socket = s.node.inputs[0]
    return None


def shader(tree):
    """The Principled shader that a surface is mostly made of, and the graph that it is in."""

    def walk(tree, socket):
        s = source(socket)
        if s is None:
            return None
        n = s.node
        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            return n, tree
        if n.bl_idname == "ShaderNodeGroup":
            end = next(x for x in n.node_tree.nodes if x.bl_idname == "NodeGroupOutput")
            return walk(n.node_tree, end.inputs[s.name])
        for i in reversed(n.inputs):
            if i.type == "SHADER":
                found = walk(tree, i)
                if found:
                    return found
        return None

    end = next(x for x in tree.nodes if x.bl_idname == "ShaderNodeOutputMaterial" and x.is_active_output)
    return walk(tree, end.inputs["Surface"])


def pictures_of(tree, out=None) -> list:
    out = [] if out is None else out
    for n in tree.nodes:
        if n.bl_idname == "ShaderNodeTexImage" and n.image:
            out.append(n)
        if n.bl_idname == "ShaderNodeGroup" and n.node_tree:
            pictures_of(n.node_tree, out)
    return out


class Probe:
    """While it is open, a material gives off what goes into one input of its shader, so that a bake of light writes that."""

    def __init__(self, material, name: str):
        self.material, self.name = material, name

    def __enter__(self):
        tree = self.material.node_tree
        found = shader(tree)
        if not found:
            raise SystemExit(f"{self.material.name} has no shader that can be read")
        n, inner = found
        e = inner.nodes.new("ShaderNodeEmission")
        i, s = n.inputs[self.name], source(n.inputs[self.name])
        if s:
            inner.links.new(s, e.inputs["Color"])
        else:
            v = i.default_value
            e.inputs["Color"].default_value = (*v[:3], 1) if hasattr(v, "__len__") else (v, v, v, 1)
        self.made, self.inner, self.old = e, inner, []
        end = next(x for x in tree.nodes if x.bl_idname == "ShaderNodeOutputMaterial" and x.is_active_output)
        if inner is tree:
            self.wire(tree, e.outputs[0], end.inputs["Surface"])
        else:
            group = next(x for x in tree.nodes if x.bl_idname == "ShaderNodeGroup" and x.node_tree is inner)
            inside = next(x for x in inner.nodes if x.bl_idname == "NodeGroupOutput")
            at = next(k for k, x in enumerate(inside.inputs) if x.type == "SHADER" and source(x) and source(x).node is not e)
            self.wire(inner, e.outputs[0], inside.inputs[at])
            self.wire(tree, group.outputs[at], end.inputs["Surface"])
        return self

    def wire(self, tree, a, b):
        self.old.append((tree, b.links[0].from_socket, b))
        tree.links.new(a, b)

    def __exit__(self, *_):
        for tree, a, b in reversed(self.old):
            tree.links.new(a, b)
        self.inner.nodes.remove(self.made)


class Depth(Probe):
    """While it is open, a material gives off how far it stands out of its flat surface: eight for each meter, from 0.6 on."""

    PER_METER, FROM = 8, 0.6

    def __init__(self, material):
        super().__init__(material, "Displacement")

    def __enter__(self):
        tree = self.inner = self.material.node_tree
        end = next(x for x in tree.nodes if x.bl_idname == "ShaderNodeOutputMaterial" and x.is_active_output)
        moves = source(end.inputs["Displacement"])
        self.made, self.old = tree.nodes.new("ShaderNodeEmission"), []
        out, scaled = tree.nodes.new("ShaderNodeVectorMath"), tree.nodes.new("ShaderNodeMath")
        self.more = [out, scaled, tree.nodes.new("ShaderNodeNewGeometry")]
        out.operation, scaled.operation = "DOT_PRODUCT", "MULTIPLY_ADD"
        scaled.inputs[1].default_value, scaled.inputs[2].default_value = self.PER_METER, self.FROM
        if moves:
            tree.links.new(moves, out.inputs[0])
            tree.links.new(self.more[2].outputs["Normal"], out.inputs[1])
            tree.links.remove(end.inputs["Displacement"].links[0])
            self.moves = moves, end.inputs["Displacement"]
        else:
            self.moves = None
        tree.links.new(out.outputs["Value"], scaled.inputs[0])
        tree.links.new(scaled.outputs[0], self.made.inputs["Color"])
        self.wire(tree, self.made.outputs[0], end.inputs["Surface"])
        return self

    def __exit__(self, *_):
        super().__exit__()
        for n in self.more:
            self.inner.nodes.remove(n)
        if self.moves:
            self.inner.links.new(*self.moves)

    @classmethod
    def meters(cls, picture):
        return (picture[..., 0] - cls.FROM) / cls.PER_METER


def with_attributes(material, objects: dict) -> None:
    """Lets a surface that goes by the place of its object read that from attributes, since many objects are baked as one."""

    def walk(tree, seen):
        for n in list(tree.nodes):
            if n.bl_idname == "ShaderNodeGroup" and n.node_tree and n.node_tree not in seen:
                walk(n.node_tree, seen | {n.node_tree})
            wanted = {"ShaderNodeTexCoord": "Object", "ShaderNodeObjectInfo": "Location"}.get(n.bl_idname)
            if wanted and n.outputs[wanted].is_linked:
                name = "object_place" if wanted == "Location" else "object_point"
                if wanted == "Object" and n.object:
                    name = f"point_in_{n.object.name}"
                    objects[name] = np.array(n.object.matrix_world.inverted())
                a = tree.nodes.new("ShaderNodeAttribute")
                a.attribute_name = name
                for link in list(n.outputs[wanted].links):
                    tree.links.new(a.outputs["Vector"], link.to_socket)
            if n.bl_idname == "ShaderNodeVertexColor" and n.layer_name == "":
                n.layer_name = "shown_color"

    walk(material.node_tree, {material.node_tree})
    material.displacement_method = "BUMP"


# --------------------------------------------------------------------------------------------------------------------
# Meshes


class Part:
    """The triangles of one material of one mesh."""

    def __init__(self, material, points, normals, uv, colors):
        self.material, self.points, self.normals, self.uv, self.colors = material, points, normals, uv, colors


def parts_of(me, slots) -> list:
    me.calc_loop_triangles()
    n, loops = len(me.loop_triangles), len(me.loops)
    if n == 0:
        return []
    tri, mat, vert = np.empty(n * 3, np.int32), np.empty(n, np.int32), np.empty(loops, np.int32)
    me.loop_triangles.foreach_get("loops", tri)
    me.loop_triangles.foreach_get("material_index", mat)
    me.loops.foreach_get("vertex_index", vert)
    co, normals = np.empty(len(me.vertices) * 3, np.float32), np.empty(loops * 3, np.float32)
    me.vertices.foreach_get("co", co)
    me.corner_normals.foreach_get("vector", normals)
    co, normals, tri = co.reshape(-1, 3), normals.reshape(-1, 3), tri.reshape(-1, 3)
    uv = np.zeros(loops * 2, np.float32)
    layer = next((u for u in me.uv_layers if u.active_render), None)
    if layer:
        layer.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    colors = {}
    for a in me.color_attributes:
        c = np.empty(len(a.data) * 4, np.float32)
        a.data.foreach_get("color", c)
        c = c.reshape(-1, 4)
        c = c if a.domain == "CORNER" else c[vert]
        colors[a.name] = c
        if a.name == me.color_attributes.default_color_name:
            colors["shown_color"] = c
    out = []
    for k in np.unique(mat):
        slot = slots[min(max(k, 0), len(slots) - 1)] if slots else None
        if slot is None:
            continue
        t = tri[mat == k].reshape(-1)
        out.append(Part(slot, co[vert[t]], normals[t], uv[t], {n: c[t] for n, c in colors.items()}))
    return out


def welded(points, normals, uv):
    """Corners that are the same become one vertex."""
    key = np.concatenate([np.round(points * 1e5), np.round(normals * 500), np.round(uv * 2e5)], 1).astype(np.int64)
    mix = np.zeros(len(key), np.uint64)
    for c in range(key.shape[1]):
        mix = (mix ^ key[:, c].astype(np.uint64)) * np.uint64(0x9E3779B97F4A7C15)
        mix ^= mix >> np.uint64(29)
    _, first, index = np.unique(mix, return_index=True, return_inverse=True)
    return points[first], normals[first], uv[first], index.reshape(-1, 3).astype(np.uint32)


def turned(v):
    """From the axes of Blender to those of glTF."""
    return np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)


TURN = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float)

# --------------------------------------------------------------------------------------------------------------------


def singly(part) -> list:
    """The pieces of a part that hang together, such as the leaves of a heap, each around its own middle."""
    _, corner = np.unique(np.round(part.points * 1e4).astype(np.int64), axis=0, return_inverse=True)
    corner = corner.reshape(-1, 3)
    group = np.arange(corner.max() + 1)
    while True:
        low = group[corner].min(1)
        after = group.copy()
        for k in range(3):
            np.minimum.at(after, corner[:, k], low)
        after = after[after]
        if (after == group).all():
            break
        group = after
    of, out = group[corner[:, 0]], []
    for g in np.unique(of):
        own = np.repeat(of == g, 3)
        p = part.points[own]
        out.append(Part(part.material, p - p.mean(0), part.normals[own], part.uv[own], {}))
    return out


def srgb(a):
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.maximum(a, 0.0031308) ** (1 / 2.4) - 0.055)


def pixels(image, color: bool) -> np.ndarray:
    """A picture as numbers from 0 to 1, from its top on, as a file for games has them."""
    w, h = image.size
    if w == 0:
        return np.full((4, 4, 4), 0.5, np.float32)
    a = np.empty(w * h * 4, np.float32)
    image.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[::-1]
    if color and image.is_float:
        a = np.concatenate([srgb(a[..., :3]), a[..., 3:]], 2)
    return a


class Alley:
    def __init__(self, out: pathlib.Path):
        self.out, self.g, self.saving, self.pool = out, Gltf("alley.py"), [], cf.ThreadPoolExecutor(6)
        self.g.g |= {"materials": [], "textures": [], "images": [], "meshes": [], "nodes": [], "extensionsUsed": ["KHR_materials_emissive_strength", "KHR_materials_diffuse_transmission", "KHR_materials_transmission"]}
        self.materials, self.meshes, self.names = {}, {}, {}
        (out / "textures").mkdir(parents=True, exist_ok=True)

    def picture(self, name: str, a: np.ndarray, alpha: bool = False) -> dict:
        """Writes a picture, and returns how a material names it."""
        if name not in self.names:
            file = f"textures/{name}.{'png' if alpha else 'jpg'}"
            b = (np.clip(a[..., : 4 if alpha else 3], 0, 1) * 255 + 0.5).astype(np.uint8)
            save = {} if alpha else {"quality": 93, "subsampling": 0}
            self.saving.append(self.pool.submit(lambda: Image.fromarray(b).save(self.out / file, **save)))
            self.g.g["images"].append({"uri": file})
            self.g.g["textures"].append({"source": len(self.g.g["images"]) - 1})
            self.names[name] = len(self.g.g["textures"]) - 1
        return {"index": self.names[name]}

    # -- Materials that need no bake of their own place ---------------------------------------------------------------

    def material(self, m):
        """The number of a material, and how its coordinates are turned and moved."""
        if m.name in self.materials:
            return self.materials[m.name]
        name = m.name.lower().replace(".", "_").replace(" ", "_")
        out = {"name": name, "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}
        rough = out["pbrMetallicRoughness"]
        way = np.eye(2, 3)
        n, tree = shader(m.node_tree) or (None, None)
        nodes = pictures_of(m.node_tree)
        foliage = any(w in name for w in FOLIAGE)
        if m.name in PANES:
            rough |= {"baseColorFactor": [0.012, 0.014, 0.016, 1], "roughnessFactor": 0.06}
        elif m.name in BULBS:
            rough |= {"baseColorFactor": [0.8, 0.8, 0.8, 1], "roughnessFactor": 0.4}
            out |= {"emissiveFactor": [1, 0.6407, 0.3122], "extensions": {"KHR_materials_emissive_strength": {"emissiveStrength": BULBS[m.name]}}, "extras": {"shines": "night"}}
        elif "glass" in name:
            rough |= {"baseColorFactor": [1, 1, 1, 1], "roughnessFactor": 0.05}
            out["extensions"] = {"KHR_materials_transmission": {"transmissionFactor": 1}}
        elif n:
            mapping = next((x for x in m.node_tree.nodes if x.bl_idname == "ShaderNodeMapping" and x.outputs[0].is_linked), None)
            if mapping and nodes:
                size, turn, at = (mapping.inputs[k].default_value for k in ("Scale", "Rotation", "Location"))
                c, k = math.cos(turn[2]), math.sin(turn[2])
                way = np.array([[c * size[0], -k * size[1], at[0]], [k * size[0], c * size[1], at[1]]])
            base, alpha = self.colors(m, n, name, mapping, nodes, foliage)
            if isinstance(base, tuple):
                rough["baseColorFactor"] = list(base) + [1]
            else:
                rough["baseColorTexture"] = self.picture(name + "_color", base, alpha)
            if alpha:
                out |= {"alphaMode": "MASK", "alphaCutoff": 0.4}
            if foliage:
                out["extensions"] = {"KHR_materials_diffuse_transmission": {"diffuseTransmissionFactor": 0.5}}
            r, metal = self.value(n, "Roughness", nodes, "rough"), self.value(n, "Metallic", nodes, "metal")
            if isinstance(r, float) and isinstance(metal, float):
                rough |= {"roughnessFactor": r, "metallicFactor": metal}
            else:
                shape = (r if not isinstance(r, float) else metal).shape
                orm = np.ones((*shape, 3), np.float32)
                orm[..., 1] = r if isinstance(r, float) or r.shape == shape else np.asarray(Image.fromarray(r).resize(shape[::-1]))
                orm[..., 2] = metal if isinstance(metal, float) or metal.shape == shape else np.asarray(Image.fromarray(metal).resize(shape[::-1]))
                rough |= {"metallicRoughnessTexture": self.picture(name + "_shine", orm), "metallicFactor": 0 if isinstance(metal, float) and metal == 0 else 1}
            bumps = next((x for x in nodes if "_nor" in x.image.name.lower() or "normal" in x.image.name.lower()), None)
            if bumps:
                out["normalTexture"] = self.picture(name + "_normal", pixels(bumps.image, False))
        else:
            rough |= {"baseColorFactor": [0.05, 0.05, 0.05, 1], "roughnessFactor": 0.8}
        out["doubleSided"] = foliage or "wire" in name or m.name in PANES or not m.use_backface_culling
        kind = "leaves" if foliage else "bulb" if m.name in BULBS else "part"
        out["name"] = f"alley_{kind}_{len(self.g.g['materials'])}"
        if foliage:
            out["extras"] = {"is": "leaves", "like": "grass"}
        self.g.g["materials"].append(out)
        self.materials[m.name] = (len(self.g.g["materials"]) - 1, way)
        return self.materials[m.name]

    def colors(self, m, n, name, mapping, nodes, foliage):
        s = source(n.inputs["Base Color"])
        if s is None:
            return tuple(float(x) for x in n.inputs["Base Color"].default_value[:3]), False
        if s.node.bl_idname == "ShaderNodeTexImage" and not foliage:
            a = pixels(s.node.image, True)
        else:
            a = self.flat(m, name, mapping, nodes)
        cut = source(n.inputs["Alpha"])
        mask = next((x.image for x in nodes if "_alpha" in x.image.name.lower()), None)
        if mask is None and foliage:
            mask = next((x.image for x in nodes if "_diff" in x.image.name.lower() and x.outputs["Alpha"].is_linked), None)
            if mask:
                return self.cut(a, pixels(mask, True)[..., 3]), True
        if mask and (cut or foliage):
            return self.cut(a, pixels(mask, False)[..., 0]), True
        return a, False

    @staticmethod
    def cut(a, mask):
        if mask.shape != a.shape[:2]:
            mask = np.asarray(Image.fromarray(mask).resize(a.shape[1::-1], Image.LANCZOS))
        return np.concatenate([a[..., :3], mask[..., None]], 2)

    @staticmethod
    def value(n, socket, nodes, word):
        s = source(n.inputs[socket])
        if s is None:
            return float(n.inputs[socket].default_value)
        found = next((x for x in nodes if x is s.node), None) or next((x for x in nodes if word in x.image.name.lower()), None)
        if found:
            return pixels(found.image, False)[..., 0].copy()
        arm = next((x for x in nodes if "_arm" in x.image.name.lower()), None)
        if arm:
            return pixels(arm.image, False)[..., 1 if word == "rough" else 2].copy()
        return 0.7 if word == "rough" else 0.0

    def flat(self, m, name, mapping, nodes):
        """The colors of a surface whose pictures are changed on the way: baked on a square that shows each picture once."""
        size = max((max(x.image.size) for x in nodes if "_diff" in x.image.name.lower()), default=256)
        me = bpy.data.meshes.new(name)
        # High above the ground, where no moss grows.
        me.from_pydata([(0, 0, 60), (1, 0, 60), (1, 1, 60), (0, 1, 60)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="flat")
        for k, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
            uv.data[k].uv = c
        me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        old = {k: tuple(mapping.inputs[k].default_value) for k in ("Scale", "Rotation", "Location")} if mapping else {}
        for k in old:
            mapping.inputs[k].default_value = (1, 1, 1) if k == "Scale" else (0, 0, 0)
        with Probe(m, "Base Color"):
            image = bake([o], [m], name, size, "EMIT", True, 1)
        for k, v in old.items():
            mapping.inputs[k].default_value = v
        bpy.data.objects.remove(o)
        a = pixels(image, True).copy()
        bpy.data.images.remove(image)
        return a

    # -- Geometry -----------------------------------------------------------------------------------------------------

    def mesh(self, parts: list, depth=None, away=None) -> int:
        """Parts with a `depth` get that, where they can be seen from as near as `away` says for each triangle."""
        primitives = []
        for p in parts:
            m, way = (p.material, np.eye(2, 3)) if isinstance(p.material, int) else self.material(p.material)
            points, normals, uv, tris = welded(p.points, p.normals, (p.uv @ way[:, :2].T + way[:, 2]).astype(np.float32))
            points, normals = turned(points), turned(normals)
            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
            uv = np.stack([uv[:, 0], 1 - uv[:, 1]], 1)
            along = tangents(points, normals, uv, tris)
            if depth is not None:
                points, normals, along, uv, tris = deepen(points, normals, along, uv, tris, depth, away, tell)
            g = self.g
            attributes = {
                "POSITION": g.floats(points, "VEC3", {"min": points.min(0).tolist(), "max": points.max(0).tolist()}), "NORMAL": g.floats(normals, "VEC3"),
                "TANGENT": g.floats(along, "VEC4"), "TEXCOORD_0": g.floats(uv, "VEC2"),
            }
            primitives.append({"attributes": attributes, "indices": g.add(tris.reshape(-1), "SCALAR", 5125), "material": m})
        self.g.g["meshes"].append({"primitives": primitives})
        return len(self.g.g["meshes"]) - 1

    def place(self, mesh: int, name: str, world=None) -> None:
        node = {"name": name, "mesh": mesh}
        if world is not None:
            node["matrix"] = [float(x) for x in (TURN @ world @ np.linalg.inv(TURN)).T.reshape(-1)]
        self.g.g["nodes"].append(node)

    def save(self) -> None:
        for s in self.saving:
            s.result()
        self.g.g["scenes"], self.g.g["scene"] = [{"nodes": list(range(len(self.g.g["nodes"])))}], 0
        self.g.save(self.out / "alley.gltf")


# --------------------------------------------------------------------------------------------------------------------
# Baking


def bake(objects, materials, name, size, kind, color, samples, fine=False):
    image = bpy.data.images.new(name, size, size, alpha=False, float_buffer=fine, is_data=not color)
    added = []
    for m in materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = image
        for x in m.node_tree.nodes:
            x.select = False
        n.select = True
        m.node_tree.nodes.active = n
        added.append((m, n))
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objects:
        o.hide_render = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.context.scene.cycles.samples = samples
    bpy.ops.object.bake(type=kind, margin=16, margin_type="EXTEND", use_clear=True, normal_space="TANGENT")
    for m, n in added:
        m.node_tree.nodes.remove(n)
    return image


def baked(o, materials, probes, *how) -> np.ndarray:
    """What a bake writes while the probes are open."""
    for p in probes:
        p.__enter__()
    image = bake([o], materials, *how)
    for p in reversed(probes):
        p.__exit__()
    a = pixels(image, how[3]).copy()
    bpy.data.images.remove(image)
    return a


def joined(name: str, pieces: list, objects: dict):
    """One object out of the parts that are baked together. `pieces` have a part, its place in the world and what it belongs to."""
    points, normals, uv, colors, own, places, index, materials = [], [], [], collections.defaultdict(list), [], [], [], []
    points_in = {o: [] for o in objects}
    names = {c for p, _ in pieces for c in p.colors}
    for p, world in pieces:
        if p.material not in materials:
            materials.append(p.material)
        q = p.points @ world[:3, :3].T + world[:3, 3]
        back = np.linalg.inv(world[:3, :3])
        nn = p.normals @ back
        points.append(q)
        normals.append(nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9))
        uv.append(p.uv)
        own.append(p.points)
        places.append(np.repeat(world[None, :3, 3], len(q), 0))
        index.append(np.full(len(q) // 3, materials.index(p.material), np.int32))
        for o, inverse in objects.items():
            points_in[o].append(q @ inverse[:3, :3].T + inverse[:3, 3])
        for c in names:
            colors[c].append(p.colors.get(c, np.zeros((len(q), 4), np.float32)))
    points, normals, uv = np.concatenate(points).astype(np.float32), np.concatenate(normals), np.concatenate(uv)
    # Vertices are shared by their place within an object, so that flat pieces unfold as wholes.
    which = np.concatenate([np.full(len(p.points), k) for k, (p, _) in enumerate(pieces)])
    key = np.concatenate([np.round(points * 1e4).astype(np.int64), which[:, None]], 1)
    _, first, corner = np.unique(key, axis=0, return_index=True, return_inverse=True)
    corner = corner.reshape(-1)
    good = (corner[0::3] != corner[1::3]) & (corner[1::3] != corner[2::3]) & (corner[0::3] != corner[2::3])
    order = np.sort(corner.reshape(-1, 3), 1)
    _, once = np.unique(order, axis=0, return_index=True)
    keep = np.zeros(len(good), bool)
    keep[once] = True
    keep &= good
    loops = np.repeat(keep, 3)
    me = bpy.data.meshes.new(name)
    n = int(keep.sum())
    me.vertices.add(len(first))
    me.vertices.foreach_set("co", points[first].reshape(-1))
    me.loops.add(n * 3)
    me.loops.foreach_set("vertex_index", corner[loops].astype(np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set("loop_start", np.arange(0, n * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("material_index", np.concatenate(index)[keep])
    for m in materials:
        me.materials.append(m)
    me.update(calc_edges=True)
    layer = me.uv_layers.new(name="source")
    layer.data.foreach_set("uv", uv[loops].reshape(-1).astype(np.float32))
    layer.active_render = True
    for c, parts in colors.items():
        a = me.color_attributes.new(c, "FLOAT_COLOR", "CORNER")
        a.data.foreach_set("color", np.concatenate(parts)[loops].reshape(-1).astype(np.float32))
    vectors = {"object_point": own, "object_place": places} | points_in
    for a_name, parts in vectors.items():
        a = me.attributes.new(a_name, "FLOAT_VECTOR", "CORNER")
        a.data.foreach_set("vector", np.concatenate(parts)[loops].reshape(-1).astype(np.float32))
    me.normals_split_custom_set(normals[loops].tolist())
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o, materials


def unfold(o, size: int, tree) -> None:
    """Coordinates for the picture that is baked. What nobody can come near gets fewer pixels, and what is not seen hardly any."""
    me = o.data
    layer = me.uv_layers.new(name="baked")
    me.uv_layers.active = layer
    n = len(me.polygons)
    uv = np.empty(n * 6, np.float32)
    if o.name == "alley_floor":
        vert, co = np.empty(n * 3, np.int32), np.empty(len(me.vertices) * 3, np.float32)
        me.loops.foreach_get("vertex_index", vert)
        me.vertices.foreach_get("co", co)
        p = co.reshape(-1, 3)[vert][:, :2]
        lo, hi = p.min(0), p.max(0)
        # Two halves side by side, cut at the middle of its length.
        long = (hi[1] - lo[1]) / 2
        middle = p.reshape(-1, 3, 2)[:, :, 1].mean(1)
        half = np.repeat(middle > lo[1] + long, 3)
        edge = 0.02
        side = max(long + 2 * edge, 2 * (hi[0] - lo[0]) + 4 * edge)
        u = (p[:, 0] - lo[0] + edge + half * (hi[0] - lo[0] + 2 * edge)) / side
        v = (p[:, 1] - lo[1] - half * long + edge) / side
        layer.data.foreach_set("uv", np.clip(np.stack([u, v], 1), 0, 1).reshape(-1).astype(np.float32))
        return
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.view_layer.objects:
        x.select_set(x is o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    from bpy_extras.mesh_utils import mesh_linked_uv_islands

    layer = me.uv_layers["baked"]
    layer.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 3, 2)
    near = tree.near(o)
    for island in mesh_linked_uv_islands(me):
        f = np.array(island)
        d = near[f].min()
        part = 0.04 if d > 1e8 else float(np.clip(2.2 / d, 0.1, 1))
        middle = uv[f].reshape(-1, 2).mean(0)
        uv[f] = (uv[f] - middle) * part + middle
    layer.data.foreach_set("uv", uv.reshape(-1))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", margin_method="ADD", margin=3 / size, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


class Views:
    """From how near each face can be looked at, by rays from where one can walk."""

    def __init__(self, triangles: np.ndarray, rays: int = 700000):
        self.tree = BVHTree.FromPolygons(triangles.reshape(-1, 3).tolist(), np.arange(len(triangles) * 3).reshape(-1, 3).tolist(), all_triangles=True)
        rng = np.random.default_rng(1)
        eyes = np.stack([rng.uniform(*w, rays) for w in WALK], 1)
        ways = rng.normal(size=(rays, 3))
        ways /= np.linalg.norm(ways, axis=1, keepdims=True)
        self.hits, self.away = np.zeros((rays, 3), np.float32), np.full(rays, 1e9, np.float32)
        for k in range(rays):
            at, _, _, d = self.tree.ray_cast(Vector(eyes[k]), Vector(ways[k]), 300)
            if at is not None:
                self.hits[k], self.away[k] = at, d
        hit = self.away < 1e8
        self.hits, self.away = self.hits[hit], self.away[hit]

    def near(self, o) -> np.ndarray:
        me = o.data
        n = len(me.polygons)
        vert, co = np.empty(n * 3, np.int32), np.empty(len(me.vertices) * 3, np.float32)
        me.loops.foreach_get("vertex_index", vert)
        me.vertices.foreach_get("co", co)
        own = BVHTree.FromPolygons(co.reshape(-1, 3).tolist(), vert.reshape(-1, 3).tolist(), all_triangles=True)
        out = np.full(n, 1e9)
        # Some faces lie on others, so all that are at a place count.
        for p, d in zip(self.hits, self.away):
            for _, _, f, _ in own.find_nearest_range(Vector(p), 0.004):
                if d < out[f]:
                    out[f] = d
        return out

    def away_from(self, points: np.ndarray) -> np.ndarray:
        """How far each triangle is from where one can walk, or very far when nobody there can see it."""
        middle = points.reshape(-1, 3, 3).mean(1)
        lo, hi = np.array(WALK).T
        far = np.linalg.norm(middle - np.clip(middle, lo, hi), axis=1)
        seen = KDTree(len(self.hits))
        for k, p in enumerate(self.hits):
            seen.insert(p, k)
        seen.balance()
        return np.where([seen.find(p)[2] < SEEN_NEAR for p in middle], far, 1e9)


def in_the_air(alley: Alley, kept: dict) -> None:
    """Leaves that hang where they were when time stopped, most of them below the tree."""
    rng = np.random.default_rng(7)
    heap = next(p for parts in kept.values() for p in parts if p.material.name == "leaves_scatter")
    leaves = [x for x in singly(heap) if 0.05 < np.ptp(x.points, 0).max() < 0.16]
    meshes = [alley.mesh([leaves[k]]) for k in rng.choice(len(leaves), 14, replace=False)]
    for k in range(HANGING):
        at = rng.normal((-0.6, 9.4), (1.7, 2.6)) if k % 3 else (rng.uniform(-1.6, 1.7), rng.uniform(-4, 5))
        turn = np.array(Euler(rng.uniform(0, 2 * math.pi, 3)).to_matrix().to_4x4())
        turn[:3, 3] = np.clip(at[0], -3.2, 3.6), np.clip(at[1], -4.4, 13.4), 0.15 + 3.2 * rng.beta(1.2, 1.4)
        alley.place(meshes[k % len(meshes)], "hanging_leaf", turn)


def ready() -> None:
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    try:
        p = bpy.context.preferences.addons["cycles"].preferences
        p.compute_device_type = "METAL" if sys.platform == "darwin" else "OPTIX"
        p.get_devices()
        for d in p.devices:
            d.use = d.type != "CPU"
        s.cycles.device = "GPU"
    except TypeError:
        s.cycles.device = "CPU"
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False


def main() -> None:
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "games/still/assets/alley"
    cache = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "assets/cache/alley"
    folder, finer = cache / "files", cache / "finer"
    scene_files(folder)
    finer_pictures(folder / "textures", finer)
    tell("downloaded")
    bpy.ops.wm.open_mainfile(filepath=str(folder / "ph_hidden_alley.blend"), load_ui=False, use_scripts=False)
    for i in bpy.data.images:
        name = pathlib.PurePath(i.filepath.replace("\\", "/")).name
        for at in (finer / name, folder / "textures" / name):
            if name and at.exists():
                i.filepath = str(at)
                i.reload()
                break
    ready()
    tell("opened")

    group_of = {m: g for g, (_, ms) in BAKED.items() for m in ms}
    alley = Alley(out)
    kept, pieces, solid = {}, collections.defaultdict(list), []
    placed = []
    d = bpy.context.evaluated_depsgraph_get()
    for i in d.object_instances:
        o = i.object
        if o.type not in ("MESH", "CURVE"):
            continue
        slots = [s.material for s in o.material_slots]
        slots = [m.original if m else None for m in slots]
        if slots and all(m is None or m.name in LEFT_OUT for m in slots):
            continue
        curve = o.type == "CURVE"
        me = o.to_mesh() if curve else o.data
        key = (me.as_pointer(), o.name if curve else "", tuple(m.name if m else "" for m in slots))
        if key not in kept:
            kept[key] = [p for p in parts_of(me, slots) if p.material.name not in LEFT_OUT]
        if curve:
            o.to_mesh_clear()
        placed.append((key, o.name, np.array(i.matrix_world)))
    tell(len(placed), "things of", len(kept), "meshes")

    for key, name, world in placed:
        for p in kept[key]:
            q = p.points @ world[:3, :3].T + world[:3, 3]
            if p.material.name in group_of:
                pieces[group_of[p.material.name]].append((p, world))
            if p.material.name in group_of or (len(p.points) < 60000 and not any(w in p.material.name.lower() for w in FOLIAGE + ("wire", "bg_"))):
                solid.append(q)
    views = Views(np.concatenate(solid).astype(np.float32).reshape(-1, 3, 3))
    tell("seen from the alley:", len(views.hits), "places")

    objects = {}
    for m in bpy.data.materials:
        if m.name in group_of:
            with_attributes(m, objects)
    # From here on the scene is only what is baked, since each bake would work out all of its plants again.
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for key, name, world in placed:
        rest = [p for p in kept[key] if p.material.name not in group_of]
        if not rest:
            continue
        if key not in alley.meshes:
            alley.meshes[key] = alley.mesh(rest)
        alley.place(alley.meshes[key], name, world)
    in_the_air(alley, kept)
    tell("small things written")
    walls = {name: joined(name, pieces[name], objects) for name in BAKED}
    bpy.context.view_layer.update()
    for name, (size, _) in BAKED.items():
        o, materials = walls[name]
        unfold(o, size, views)
        tell(name, len(o.data.polygons), "triangles unfolded")
        if name in DEEP:
            depth = Depth.meters(baked(o, materials, [Depth(m) for m in materials], f"{name}_depth", size, "EMIT", False, 1, True))
            tell(name, "depth baked")
        maps = {}
        for kind, socket, samples in (("color", "Base Color", 16), ("shine", "Roughness", 2), ("normal", None, 4)):
            a = baked(o, materials, [Probe(m, socket) for m in materials] if socket else [], f"{name}_{kind}", size, "EMIT" if socket else "NORMAL", kind == "color", samples)
            if kind == "shine":
                a[..., 0], a[..., 2] = 1, 0
            maps[kind] = alley.picture(f"{name}_{kind}", a)
            tell(name, kind, "baked")
        alley.g.g["materials"].append({"name": name, "pbrMetallicRoughness": {"baseColorTexture": maps["color"], "metallicRoughnessTexture": maps["shine"], "metallicFactor": 0}, "normalTexture": maps["normal"], "extras": {"relief": "carved" if name in DEEP else "shadows"}})
        me = o.data
        me.uv_layers["baked"].active_render = True
        part = parts_of(me, [len(alley.g.g["materials"]) - 1] * len(materials))
        whole = Part(len(alley.g.g["materials"]) - 1, *(np.concatenate([getattr(p, k) for p in part]) for k in ("points", "normals", "uv")), {})
        if name in DEEP:
            alley.place(alley.mesh([whole], depth, views.away_from(whole.points)), name)
        else:
            alley.place(alley.mesh([whole]), name)

    tell("writing")
    alley.save()
    scenery.main("alley", alley.out / "alley.gltf")
    g = alley.g.g
    tell(len(g["nodes"]), "nodes,", len(g["meshes"]), "meshes,", len(g["materials"]), "materials,", len(alley.g.data) // 1000000, "MB of shapes")


if __name__ == "__main__":
    main()
