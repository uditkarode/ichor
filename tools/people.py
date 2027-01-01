# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["ufbx==0.0.13", "etcpak==0.9.15", "meshoptimizer==0.2.30a0", "pillow", "numpy", "scipy"]
# ///
"""Turns people from Microsoft's Rocketbox library (MIT) into glTF with compressed textures, in assets/people.

Run it with: uv run tools/people.py [NAME ...]
It downloads what it needs to assets/cache/rocketbox. Clips land in assets/people/clips. Who they are, where their skin, hair and
clothes are and what those are made of is in tools/labels/people, which tools/people_labels.py reads.
"""
import concurrent.futures as futures
import contextlib
import functools
import json
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import ufbx
from PIL import Image, ImageChops
from scipy import ndimage
from scipy.spatial.transform import Rotation

import clip_says
import garments
import hair
import people_labels
from pack import Gltf, put, smoothen, tangents, to_dds
from people_labels import Refused, listed

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "assets/cache/rocketbox"
OUT = ROOT / "assets/people"
SOURCE = "https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox/master/"
TREE = "https://api.github.com/repos/microsoft/Microsoft-Rocketbox/git/trees/master?recursive=1"

PEOPLE = """Female_Adult_01 Female_Adult_02 Female_Adult_07 Female_Adult_08 Female_Adult_15 Female_Adult_17 Business_Female_02
Male_Adult_02 Male_Adult_04 Male_Adult_05 Male_Adult_09 Male_Adult_12 Male_Adult_14 Male_Adult_16 Business_Male_04 Business_Male_07
Chef_Female_01""".split()

HEAD_TEXTURE, BODY_TEXTURE = 2048, 1024
# How often the triangles of the head and of the rest are split, for people who are near, farther away, and far.
DETAILS = ((2, 1), (1, 0), (0, 0))
# Pictures a second in a clip, and how many moments for each of them are looked at to see when feet are on the ground.
FPS, FINE = 30, 4
# The layers of a finished person, and what a material of tools/labels/people has to say for each.
LAYERS = {"body": ("labels", "threads"), "head": ("labels", "strands", "eye"), "hair": ("labels", "strands"), "glasses": ("labels",)}
# What a material can say.
LOOK = {
    "layer": f"one of {listed(LAYERS)}", "labels": "the picture that says what is where", "strands": "the picture of which way hair runs",
    "threads": "the picture of which way threads run", "eye": "the middle of the eye in the texture and how far from there it is painted over, as shares of its size",
    "size": "how many pixels wide its finished pictures are, if not as wide as those of others", "cropped": "true for hair so short that it stands up", "green": "\"down\" when that is where the green of its normal map points",
}


def fetch(path, folder=""):
    to = CACHE / folder / path.split("/")[-1]
    if not to.exists():
        to.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen(SOURCE + urllib.parse.quote(path), timeout=300) as r:
            put(to, r.read())
    return to


def source_of(name, x, paths):
    """Which of the files of the library a clip is made of."""
    there = {w: p for w in people_labels.CLIP_FOLDERS if (p := f"Assets/Animations/all_animations_max_motextr_{w}/{x['clip']}.max.fbx") in paths}
    if not there:
        raise Refused(f"The library has no clip {x['clip']}, out of which rocketbox.clips.json makes {name}")
    if "in" in x and x["in"] not in there:
        raise Refused(f"rocketbox.clips.json says that {name} is `in` {x['in']}, and the library has {x['clip']} in {listed(there)}")
    if "in" not in x and len(there) > 1:
        raise Refused(f"The library has {x['clip']} in {listed(there)}. Say in rocketbox.clips.json which of them {name} is made of, such as \"in\": \"{next(iter(there))}\"")
    return there[x["in"]] if "in" in x else next(iter(there.values()))


def file_of(x):
    """Where the file of a clip is kept. Those that say their folder have one of their own, since the names in all of them are the same."""
    return CACHE / x.get("in", "") / f"{x['clip']}.max.fbx"


def download(people):
    CACHE.mkdir(parents=True, exist_ok=True)
    listing = CACHE / "tree.json"
    if not listing.exists():
        with urllib.request.urlopen(TREE, timeout=60) as r:
            put(listing, r.read())
    paths = [x["path"] for x in json.loads(listing.read_text())["tree"] if x["type"] == "blob"]
    want = [p for p in paths if p.startswith("Assets/Avatars/") and p.split("/")[3] in people and p.endswith((".fbx", ".tga"))]
    if "LICENSE.md" in paths:
        with contextlib.suppress(urllib.error.URLError):
            fetch("LICENSE.md")
    clips = [(source_of(name, x, paths), x.get("in", "")) for name, x in people_labels.clips().items()]
    with futures.ThreadPoolExecutor(8) as pool:
        # Several clips can be cut out of one file.
        list(pool.map(lambda file: fetch(*file), dict.fromkeys([(p, "") for p in want] + clips)))
    return {n: [CACHE / p.split("/")[-1] for p in want if f"/{n}/" in p] for n in people}


def load(path):
    return ufbx.load_file(str(path), target_axes=ufbx.axes_right_handed_y_up, target_unit_meters=1.0, space_conversion=ufbx.SpaceConversion.MODIFY_GEOMETRY)


def vec(v):
    return (v.x, v.y, v.z)


def short(name):
    return name.removeprefix("Bip01").strip() or "Root"


# --- Textures


def spread(img, used, size):
    """Another size of a picture with holes, in which what cannot be seen, or is not `used`, has the color of what is next to it."""
    a = np.asarray(img)
    near = ndimage.distance_transform_edt((a[..., 3] < 64) | ~used, return_distances=False, return_indices=True)
    # Color and holes one by one, since together they lose the color where there is almost a hole.
    color, holes = Image.fromarray(a[near[0], near[1], :3]), img.getchannel("A")
    return Image.merge("RGBA", (*color.resize((size, size), Image.LANCZOS).split(), holes.resize((size, size), Image.LANCZOS)))


def linear(img):
    return (np.asarray(img.convert("RGB")).astype(np.float32) / 255.0) ** 2.2


def facing(nor, uv, faces, size):
    """The normals of a mesh as a picture in the layout of its texture."""
    k = (np.arange(24) + 0.5) / 24
    a, b = (c[np.add.outer(k, k) < 1] for c in np.meshgrid(k, k))
    w = np.stack([1 - a - b, a, b], 1)
    at = np.clip((np.einsum("kc,fcd->fkd", w, uv[faces]).reshape(-1, 2) * size).astype(int), 0, size - 1)
    out = np.zeros((size, size, 3), np.float32)
    np.add.at(out, (at[:, 1], at[:, 0]), np.einsum("kc,fcd->fkd", w, nor[faces]).reshape(-1, 3))
    near = ndimage.distance_transform_edt(~out.any(2), return_distances=False, return_indices=True)
    out = ndimage.gaussian_filter(out[near[0], near[1]] / np.maximum(np.linalg.norm(out[near[0], near[1]], axis=2, keepdims=True), 1e-6), (6, 6, 0))
    return out / np.maximum(np.linalg.norm(out, axis=2, keepdims=True), 1e-6)


def unlit(img, skin, normals):
    """Takes the light out of skin that is painted into its color: the part of its brightness that goes with the way it faces,
    as nine spherical harmonics (Ramamoorthi and Hanrahan 2001)."""
    c, small = linear(img), (normals.shape[1], normals.shape[0])
    lum = np.log(np.asarray(Image.fromarray(c.mean(2)).resize(small, Image.BOX)) + 0.004)
    m = np.asarray(Image.fromarray(skin.astype(np.float32)).resize(small, Image.BOX)) > 0.95
    x, y, z = np.moveaxis(normals, 2, 0)
    ways = np.stack([np.ones_like(x), x, y, z, x * y, y * z, x * z, x * x - y * y, 3 * z * z - 1], 2)
    a, b, w = ways[m], lum[m], np.ones(m.sum())
    for _ in range(12):
        # Lips, brows and freckles are far off, and count little.
        k = np.linalg.solve((a * w[:, None]).T @ a + np.eye(9) * 1e-3 * len(a), (a * w[:, None]).T @ b)
        w = 1 / (1 + ((b - a @ k) / 0.12) ** 2)
    light = ways @ k
    light = 0.7 * np.clip(light - np.median(light[m]), -0.35, 0.35)
    light = np.asarray(Image.fromarray(light.astype(np.float32)).resize(img.size, Image.BICUBIC)) * ndimage.gaussian_filter(skin, 12)
    return Image.fromarray((np.clip(c * np.exp(-light)[..., None], 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8))


def clear_eyes(img, middle, wide):
    """Paints over the windows and lashes that are mirrored in the photographed eye, with the clean part below its middle. That and
    where to stop changing it are shares of the size of the texture."""
    a, size = np.asarray(img).astype(np.float32), img.width
    r = int(wide * size)
    cx, cy = (np.array(middle) * size).round().astype(int)
    y, x = np.mgrid[-r : r + 1, -r : r + 1]
    far, turn = np.hypot(x, y), np.degrees(np.arctan2(x, y))
    turn = np.mod(turn + 60, 240)
    turn = np.radians(np.where(turn < 120, turn - 60, 180 - turn))
    at = [cy + far * np.cos(turn), cx + far * np.sin(turn)]
    clean = np.dstack([ndimage.map_coordinates(a[..., k], at, order=1) for k in range(3)])
    much = np.clip((r - far) / (0.3 * r), 0, 1)[..., None]
    out = a.copy()
    part = out[cy - r : cy + r + 1, cx - r : cx + r + 1]
    part += (clean - part) * much
    return Image.fromarray((out + 0.5).astype(np.uint8))


def strands(ways, long):
    """Which way hair runs in a texture, as the cosine and sine of twice the angle, as `long` as the shader takes it: 1 for hair, a half for
    cropped hair, which stands up, and 0 where there is none."""
    c, s = ways
    out = np.dstack([c * c - s * s, 2 * c * s, np.zeros_like(c)]) * long[..., None]
    return Image.fromarray(((np.clip(out, -1, 1) * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8))


# --- Meshes


def corners(mesh):
    """Position, normal, uv and material of each triangle corner, and its vertex."""
    p, n, t = mesh.vertex_position, mesh.vertex_normal, mesh.vertex_uv
    index = np.array(list(mesh.vertex_indices), np.int64)
    pos = np.array([vec(p.values[i]) for i in p.indices], np.float64)
    nor = np.array([vec(n.values[i]) for i in n.indices], np.float64)
    uv = np.array([(t.values[i].x, 1.0 - t.values[i].y) for i in t.indices], np.float64)
    faces, material = [], []
    owner = list(mesh.face_material)
    for f, face in enumerate(mesh.faces):
        b = face.index_begin
        for k in range(1, face.num_indices - 1):
            faces.append((b, b + k, b + k + 1))
            material.append(owner[f])
    return index, pos, nor, uv, np.array(faces), np.array(material)


def weights_of(mesh, bones):
    skin = mesh.skin_deformers[0]
    names = [c.bone_node.name for c in skin.clusters]
    slot = [bones[n] for n in names]
    out = np.zeros((mesh.num_vertices, len(bones)), np.float32)
    for v, s in enumerate(skin.vertices):
        for k in range(s.weight_begin, s.weight_begin + s.num_weights):
            w = skin.weights[k]
            out[v, slot[w.cluster_index]] += w.weight
    return out / np.maximum(out.sum(1, keepdims=True), 1e-9)


# --- glTF


def bone_nodes(scene):
    """The bones that skin hangs on, parents first."""
    used = {c.bone_node.name for m in scene.meshes for s in m.skin_deformers for c in s.clusters}
    return [n for n in scene.nodes if n.name in used or n.name == "Bip01"]


def poses(nodes, transforms):
    """How far each bone is from the one that carries it and how it is turned, at each moment, out of its transforms."""
    move, turn = np.zeros((len(nodes), len(transforms[0]), 3)), np.zeros((len(nodes), len(transforms[0]), 4))
    for i, of_bone in enumerate(transforms):
        for k, x in enumerate(of_bone):
            move[i, k] = vec(x.translation)
            q = np.array((x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w))
            turn[i, k] = -q if k > 0 and np.dot(q, turn[i, k - 1]) < 0 else q
    return move, turn


def places(nodes, move, turn):
    """Where each bone is at each moment, by its name."""
    at, turned = {}, {}
    for n, m, t in zip(nodes, move, turn):
        t = Rotation.from_quat(t)
        up = n.parent.name if n.parent is not None else None
        at[n.name], turned[n.name] = (at[up] + turned[up].apply(m), turned[up] * t) if up in at else (m, t)
    return at


def add_bones(g, nodes):
    where = {n.name: i for i, n in enumerate(nodes)}
    out = []
    for n in nodes:
        t = n.local_transform
        out.append({"name": short(n.name), "translation": vec(t.translation), "rotation": (t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w)})
    for i, n in enumerate(nodes):
        if n.parent is not None and n.parent.name in where:
            out[where[n.parent.name]].setdefault("children", []).append(i)
    g.g["nodes"] = out
    return where


def look_of(who, name, there):
    """What tools/labels/people says about a material."""
    look = who.material(name, there)
    if wrong := [k for k in look if k not in LOOK]:
        raise Refused(f"{people_labels.short(who.path)}: {name} has {listed(wrong)}, which nobody reads. A material can have {listed(LOOK)}")
    if look.get("layer") not in LAYERS:
        raise Refused(f"{people_labels.short(who.path)}: the `layer` of {name} is {look.get('layer')!r}. It has to be {LOOK['layer']}")
    if missing := [k for k in LAYERS[look["layer"]] if k not in look]:
        raise Refused("\n".join(f"{people_labels.short(who.path)}: {name} needs `{k}`: {LOOK[k]}" for k in missing))
    return look


def fabric_on(who, look, labels):
    """The one fabric of all that is worn on a head."""
    there = sorted({x["fabric"] for x in labels.kinds if x["is"] == "cloth"})
    if len(there) != 1:
        raise Refused(f"{people_labels.short(who.path)}: {look['labels']} has cloth of {listed(there)}. What is worn on a head can be of one fabric")
    return there[0]


# What the pictures of a person are for, by the names that the files have for them.
PICTURES = {"DiffuseColor": "colors", "NormalMap": "relief", "SpecularColor": "gloss"}


def picture_of(file, material, prop, pictures):
    """The picture that a material names for one of `PICTURES`. `pictures` has those that were downloaded, by their names."""
    named = [t.texture.filename.replace("\\", "/").split("/")[-1] for t in material.textures if t.material_prop == prop]
    if not named:
        raise Refused(f"{file}: the material {material.name} names no picture for its {PICTURES[prop]} ({prop}). There are {listed(sorted(pictures))}")
    if named[0] not in pictures:
        raise Refused(f"{file}: the material {material.name} has its {PICTURES[prop]} in {named[0]}, which is not among {listed(sorted(pictures))}")
    return pictures[named[0]]


def person(name, files):
    who = people_labels.Person(name, needs=("person", "bones", "materials", "about"))
    to = OUT / name
    to.mkdir(parents=True, exist_ok=True)
    source = next(f for f in files if f.name == f"{name}.fbx")
    scene = load(source)
    if len(scene.meshes) != 1:
        raise Refused(f"{source.name} has {len(scene.meshes)} meshes, {listed(m.name for m in scene.meshes)}, and a person has to be one")
    mesh = scene.meshes[0]
    g = Gltf("tools/people.py")
    nodes = bone_nodes(scene)
    who.check_nodes([n.name for n in nodes])
    where = add_bones(g, nodes)
    index, pos, nor, uv, faces, material = corners(mesh)
    # Vertices go to where they stand in the world, so that the mesh is upright.
    m = next(n for n in scene.nodes if n.mesh is not None).geometry_to_world
    upright = np.array([vec(m.c0), vec(m.c1), vec(m.c2)])
    pos = pos @ upright + vec(m.c3)
    nor = nor @ np.linalg.inv(upright).T
    nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
    to_geometry = np.linalg.inv(np.block([[upright, np.zeros((3, 1))], [np.array(vec(m.c3))[None], np.ones((1, 1))]]))
    all_weights = weights_of(mesh, where)
    kinds = [m.name for m in mesh.materials]
    looks = {k: look_of(who, k, kinds) for i, k in enumerate(kinds) if np.any(material == i)}
    pictures = {f.name: f for f in files if f.suffix == ".tga"}

    picture = lambda m, prop: Image.open(picture_of(source.name, mesh.materials[m], prop, pictures))

    g.g |= {"materials": [], "textures": [], "images": [], "meshes": [{"primitives": []} for _ in DETAILS], "extensionsUsed": ["MSFT_texture_dds", "MSFT_lod"]}

    def texture(img, label, kind, srgb):
        to_dds(img, to / f"{label}.dds", kind, srgb)
        g.g["images"].append({"uri": f"{label}.dds"})
        g.g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(g.g["images"]) - 1}}})
        return {"index": len(g.g["textures"]) - 1}

    flat = (pos, nor, uv, all_weights[index])
    for m, label in enumerate(kinds):
        picked = faces[material == m]
        if len(picked) == 0:
            continue
        color = picture(m, "DiffuseColor")
        look, labels = looks[label], who.labels(looks[label]["labels"])
        is_head, holes = look["layer"] == "head", look["layer"] in ("hair", "glasses")
        size = look.get("size", HEAD_TEXTURE if is_head or holes else BODY_TEXTURE)
        textures = {}
        if holes:
            used = np.asarray(Image.fromarray(labels.used).resize(color.size, Image.NEAREST))
            textures["base"] = texture(spread(color.convert("RGBA"), used, size), label + "_color", "bc3", True)
            if "strands" in look:
                textures["strands"] = texture(strands(people_labels.ways(who.folder / look["strands"], size), np.ones((size, size))), label + "_strands", "bc5", False)
        else:
            rgb = color.convert("RGB").resize((size, size), Image.LANCZOS)
            mask = labels.share(size, 2.0, **{"is": people_labels.BARE})
            if is_head:
                rgb = clear_eyes(unlit(rgb, mask, facing(nor, uv, picked, size // 4)), look["eye"]["middle"], look["eye"]["wide"])
            textures["base"] = texture(rgb, label + "_color", "bc7", True)
            n = picture(m, "NormalMap").convert("RGB").resize((size, size), Image.LANCZOS)
            if look.get("green") == "down":
                r, up, b = n.split()
                n = Image.merge("RGB", (r, ImageChops.invert(up), b))
            textures["normal"] = texture(n, label + "_normal", "bc5", False)
            shine = picture(m, "SpecularColor").convert("L").resize((size, size), Image.LANCZOS)
            shine = Image.fromarray((people_labels.polished(np.asarray(shine) / 255, labels) * 255 + 0.5).astype(np.uint8))
            both = Image.merge("RGB", (shine, Image.fromarray((mask * 255).astype(np.uint8)), Image.new("L", (size, size))))
            textures["gloss"] = texture(both, label + "_gloss", "bc7", False)
            if is_head:
                # Hair of a few millimeters stands up, as a beard does.
                long = 1.0 - 0.5 * (1.0 if look.get("cropped") else labels.share(size, part="beard"))
                textures["strands"] = texture(strands(people_labels.ways(who.folder / look["strands"], size), labels.share(size, 2.0, **{"is": "hair"}) * long), label + "_strands", "bc5", False)

        # Eyes, lashes and glasses are layers of their own, and so is what is worn on a head.
        own = np.array([x["is"] if x["is"] in ("eyes", "lashes", "glasses") or is_head and x["is"] == "cloth" else look["layer"] for x in labels.kinds])[labels.of(uv[picked].mean(1))]
        for part in dict.fromkeys((look["layer"], *sorted(set(own)))):
            if part not in own:
                continue
            # What is worn on a head bends with it, so that the two still meet. Eyes are on their own.
            chosen = own == part if part == "eyes" else own != "eyes"
            used, tris = np.unique(picked[chosen].ravel(), return_inverse=True)
            key = np.concatenate([np.round(flat[0][used], 6), np.round(flat[1][used], 3), np.round(flat[2][used], 6)], 1)
            _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
            made = {
                "name": f"{name}_{part}",
                "extras": {"layer": part},
                "pbrMetallicRoughness": {"baseColorTexture": textures["base"], "metallicFactor": 0.0, "roughnessFactor": 0.6},
            }
            if "normal" in textures and part != "eyes":
                made["normalTexture"] = textures["normal"]
            if part == "cloth":
                made["extras"]["fabric"] = fabric_on(who, look, labels)
            if "strands" in textures and part not in ("eyes", "cloth"):
                made["extras"]["strands"] = textures["strands"]
            if "gloss" in textures:
                made["extras"]["gloss"] = textures["gloss"]
            if holes:
                made |= {"alphaMode": "MASK", "doubleSided": True}
            g.g["materials"].append(made)
            plain = tuple(a[used][first] for a in flat), back.ravel()[tris.ravel()].reshape(-1, 3)
            for detail, (of_head, of_rest) in enumerate(DETAILS):
                (v, tris), whose = plain, own[chosen]
                for _ in range(0 if holes else of_head if is_head and part != "eyes" else of_rest):
                    (v, tris), whose = smoothen(v, tris), np.tile(whose, 4)
                kept, tris = np.unique(tris[whose == part], return_inverse=True)
                v, tris = tuple(a[kept] for a in v), tris.reshape(-1, 3)
                top = np.argsort(-v[3], 1)[:, :4]
                w = np.take_along_axis(v[3], top, 1)
                w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
                g.g["meshes"][detail]["primitives"].append({
                    "attributes": {
                        "POSITION": g.floats(v[0], "VEC3", {"min": v[0].min(0).tolist(), "max": v[0].max(0).tolist()}),
                        "NORMAL": g.floats(v[1], "VEC3"),
                        "TANGENT": g.floats(tangents(v[0], v[1], v[2], tris), "VEC4"),
                        "TEXCOORD_0": g.floats(v[2], "VEC2"),
                        "JOINTS_0": g.add(top.astype(np.uint16), "VEC4", 5123),
                        "WEIGHTS_0": g.floats(w, "VEC4"),
                    },
                    "indices": g.add(tris.astype(np.uint32).ravel(), "SCALAR", 5125),
                    "material": len(g.g["materials"]) - 1,
                })

    inverse = np.tile(np.eye(4, dtype=np.float64), (len(nodes), 1, 1))
    for c in mesh.skin_deformers[0].clusters:
        m = c.geometry_to_bone
        inverse[where[c.bone_node.name]] = to_geometry @ np.array([(*vec(m.c0), 0), (*vec(m.c1), 0), (*vec(m.c2), 0), (*vec(m.c3), 1)])
    rest = places(nodes, *poses(nodes, [[n.local_transform] for n in nodes]))
    said = {
        "person": who.said["person"], "height": round(float(pos[:, 1].max()), 4), "eyes": round(float(rest[who.bones["leftEye"]][0, 1]), 4),
        "ball": round(stands(who.said["person"], who.bones["leftToes"]), 5), "bones": {k: short(v) for k, v in who.bones.items()},
    }  # fmt: skip
    g.g["skins"] = [{"joints": list(range(len(nodes))), "inverseBindMatrices": g.floats(inverse.reshape(-1, 16), "MAT4"), "extras": said}]
    g.g["asset"]["extras"] = {k: who.said[k] for k in ("about", "source", "license") if k in who.said}
    first = len(nodes)
    g.g["nodes"].append({"name": name, "mesh": 0, "skin": 0, "extensions": {"MSFT_lod": {"ids": [first + d for d in range(1, len(DETAILS))]}}})
    g.g["nodes"] += [{"name": f"{name}_{d}", "mesh": d, "skin": 0} for d in range(1, len(DETAILS))]
    g.g["scenes"], g.g["scene"] = [{"nodes": [0, first]}], 0
    g.save(to / f"{name}.gltf")
    made = [sum(g.g["accessors"][p["indices"]]["count"] // 3 for p in m["primitives"]) for m in g.g["meshes"]]
    return f"{name}: {made} triangles, {[m['extras']['layer'] for m in g.g['materials']]}, height {pos[:, 1].max():.2f}"


def bones_of_clip(scene):
    """The bones in the file of a clip. Helpers of the program that it was made with are none."""
    known = people_labels.read_json(people_labels.FOLDER / "rocketbox.bones.json").values()
    return [n for n in scene.nodes if n.name in known]


@functools.cache
def stands(who, toes):
    """How high the joint of the toes is when a woman or a man of the library stands."""
    x = next((x for x in people_labels.clips().values() if x["for"] == who and x["name"] == "idle_neutral_01"), None)
    if x is None:
        raise Refused(f"rocketbox.clips.json has no clip idle_neutral_01 for a {who}, whose first pose says how high the ball of a foot is")
    scene = load(file_of(x))
    nodes, stack = bones_of_clip(scene), scene.anim_stacks[0]
    first = [[ufbx.evaluate_transform(stack.anim, n, stack.time_begin + x.get("from", 0.0))] for n in nodes]
    return float(places(nodes, *poses(nodes, first))[toes][0, 1])


# The node that goes where whoever moves goes, in the clips of the library.
GOES = "MotionExtractionHelper"


def speed_of(name, x, gone, seconds):
    """How many meters a second someone goes in a clip. `gone` is how far the node `GOES` gets in it, or None without that node."""
    if "speed" in x:
        return x["speed"]
    if gone is None:
        raise Refused(f"{x['clip']}.max.fbx has no node {GOES}, so nothing tells how fast {name} goes. Say its `speed` in rocketbox.clips.json: how many meters a second it goes, or 0 when it stays where it is")
    # What is cut out of a clip is done on the spot, and the body moves in the clip itself.
    return 0.0 if "from" in x else gone / seconds


def clip(name, x):
    scene = load(file_of(x))
    stack = scene.anim_stacks[0]
    begin, end = stack.time_begin + x.get("from", 0.0), stack.time_begin + x["to"] if "to" in x else stack.time_end
    nodes = bones_of_clip(scene)
    count = max(int(round((end - begin) * FPS)), 1) + 1
    times, fine = np.linspace(begin, end, count), np.linspace(begin, end, (count - 1) * FINE + 1)
    all_move, all_turn = poses(nodes, [[ufbx.evaluate_transform(stack.anim, n, float(t)) for t in fine] for n in nodes])
    helper, gone = next((n for n in scene.nodes if n.name == GOES), None), None
    if helper is not None:
        a, b = (np.array(vec(ufbx.evaluate_transform(stack.anim, helper, float(t)).translation)) for t in (times[0], times[-1]))
        gone = float(np.linalg.norm((b - a)[[0, 2]]))
    seconds = float(np.float32(times[-1] - times[0]))
    speed = speed_of(name, x, gone, seconds)
    bones, at = people_labels.read_json(people_labels.FOLDER / "rocketbox.bones.json"), places(nodes, all_move, all_turn)
    toes, feet = (np.stack([at[bones[f"{s}{b}"]] for s in ("left", "right")], 1) for b in ("Toes", "Foot"))
    on = clip_says.contacts(toes, at[bones["root"]], stands(x["for"], bones["leftToes"]), fine - fine[0], speed, x["loops"])
    more = {k: x[k] for k in ("holds", "at", "looks", "speaks", "hangs") if k in x}
    extras = clip_says.extras(x["for"], x["does"], speed, x["loops"], seconds, on, clip_says.lead(feet, fine - fine[0]) if speed > 0 else None, **more)
    g = Gltf("tools/people.py")
    add_bones(g, nodes)
    when = g.floats(times - times[0], "SCALAR", {"min": [0.0], "max": [seconds]})
    channels, samplers = [], []
    for i in range(len(nodes)):
        for path, a, kind in (("translation", all_move[i, ::FINE], "VEC3"), ("rotation", all_turn[i, ::FINE], "VEC4")):
            still = np.abs(a - a[0]).max() < 1e-5
            samplers.append({"input": when, "output": g.floats(np.repeat(a[:1], count, 0) if still else a, kind)})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": i, "path": path}})
    g.g["animations"] = [{"name": x["name"], "channels": channels, "samplers": samplers, "extras": extras}]
    g.g["scenes"], g.g["scene"] = [{"nodes": [0]}], 0
    g.save(OUT / "clips" / f"{name}.gltf")
    return f"{name}: {seconds:.2f} s, {speed:.2f} m/s"


def main():
    people, moves = sys.argv[1:] or PEOPLE, people_labels.clips()
    for name in people:
        people_labels.Person(name)
    files = download(people)
    (OUT / "clips").mkdir(parents=True, exist_ok=True)
    if (CACHE / "LICENSE.md").is_file():
        (OUT / "LICENSE.md").write_bytes((CACHE / "LICENSE.md").read_bytes())
    with futures.ProcessPoolExecutor(6) as pool:
        jobs = [pool.submit(person, n, f) for n, f in files.items()]
        jobs += [pool.submit(clip, n, x) for n, x in moves.items() if not (sys.argv[1:] and (OUT / "clips" / f"{n}.gltf").exists())]
        for j in jobs:
            print(j.result(), flush=True)
    hair.main(people)
    garments.main(people)


if __name__ == "__main__":
    main()
