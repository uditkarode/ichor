# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["ufbx==0.0.13", "mediapipe==1.5.0", "open3d==0.20.0", "etcpak==0.9.15", "meshoptimizer==0.2.30a0", "pillow", "numpy", "scipy"]
# ///
"""Turns people from Microsoft's Rocketbox library (MIT) into glTF with compressed textures, in assets/people.

Run it with: uv run tools/people.py [NAME ...]
It downloads what it needs to assets/cache/rocketbox. Clips land in assets/people/clips.
"""
import concurrent.futures as futures
import json
import pathlib
import sys
import urllib.parse
import urllib.request

import numpy as np
import ufbx
from PIL import Image, ImageChops, ImageDraw
from scipy import ndimage

import hair
from pack import Gltf, put, tangents, to_dds

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "assets/cache/rocketbox"
OUT = ROOT / "assets/people"
SOURCE = "https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox/master/"
TREE = "https://api.github.com/repos/microsoft/Microsoft-Rocketbox/git/trees/master?recursive=1"

PEOPLE = """Female_Adult_01 Female_Adult_02 Female_Adult_07 Female_Adult_08 Female_Adult_15 Female_Adult_17 Business_Female_02
Male_Adult_02 Male_Adult_04 Male_Adult_05 Male_Adult_09 Male_Adult_12 Male_Adult_14 Male_Adult_16 Business_Male_04 Business_Male_07
Chef_Female_01""".split()
MOVES = """f_walk_neutral_01 f_walk_neutral_02 f_walk_neutral_03 f_walk_cool_01 f_walk_stroll_01 f_walk_self-assured f_walk_fast_01 f_run_neutral
m_walk_neutral_01 m_walk_neutral_02 m_walk_neutral_03 m_walk_cool_01 m_walk_slow_01 m_walk_stroll_01 m_walk_fast_01 m_run_neutral""".split()
STAYS = [f"{g}_{n}" for g in "fm" for n in """idle_neutral_01 idle_neutral_03 idle_breathe_01 idle_look_around_01 idle_waiting_01
gestic_talk_neutral_01 gestic_talk_neutral_02 gestic_talk_relaxed_01 gestic_listen_neutral_01 gestic_listen_relaxed_01 gestic_laugh_low
sit_chair_idle_neutral_01 sit_chair_idle_look_around sit_table_idle_neutral_01 sit_table_gestic_thoughtful cell_phone_textmessage
drink_idle wave_01""".split()] + ["m_cell_phone_talk_01"]
# What is done once or for a while: the clip of a woman and that of a man, and the seconds between which it goes on. They
# land in files such as f_act_wave.
ACTS = {
    "wave": (("f_wave_01", 0.4, 3.1), ("m_wave_01", 0.1, 2.6)), "shrug": (("f_gestic_shrug_02", 0.9, 3.3), ("m_gestic_shrug_02", 0.7, 2.8)),
    "clap": (("f_claphands_01", 0.9, 6.1), ("m_claphands_01", 0.2, 5.4)), "cheer": (("f_cheer_01", 0.6, 5.6), ("m_cheer_04", 0.2, 4.9)),
    "laugh": (("f_gestic_laugh_loud", 0.4, 5.6), ("m_gestic_laugh_loud", 0.4, 5.6)), "think": (("f_gestic_thoughtful_01", 0.5, 8.3), ("m_gestic_thoughtful_01", 0.3, 12.2)),
    "yawn": (("f_idle_yawn_01", 0.7, 5.7), ("m_idle_yawn_01", 1.6, 7.0)), "cough": (("f_idle_cough_01", 0.15, 3.0), ("m_idle_cough_01", 0.15, 3.0)),
    "stretch": (("f_idle_stretch_arms_01", 0.3, 6.4), ("m_idle_stretch_arms_01", 0.2, 5.9)), "drink": (("f_drink_drinking", 1.6, 8.6), ("m_drink_drinking", 2.5, 10.0)),
    "dance": (("f_dancing_cool", 0.4, 23.2), ("m_dancing_cool", 0.4, 29.1)), "knock": (("f_knock_door", 0.13, 3.13), ("m_knock_door", 2.3, 5.3)),
    "crouch": (("f_crouch_in", 0.3, 1.75), ("m_crouch_in", 1.0, 2.5)),
    "sit": (("f_sit_down_chair_01", 1.05, 4.4), ("m_sit_down_chair_01", 0.25, 2.3)), "rise": (("f_sit_stand_up_chair_01", 0.75, 2.45), ("m_sit_stand_up_chair_01", 0.25, 1.75)),
}
CUTS = {f"{g}_act_{act}": pair[i] for act, pair in ACTS.items() for i, g in enumerate("fm")}

HEAD_TEXTURE, BODY_TEXTURE = 2048, 1024
# How often the triangles of the head and of the rest are split, for people who are near, farther away, and far.
DETAILS = ((2, 1), (1, 0), (0, 0))
# Bones whose skin may be bare. The rest of the body counts as clothes.
BARE = ("Head", "Neck", "Hand", "Finger", "Forearm", "UpperArm", "Clavicle", "Calf", "Thigh", "Foot", "Spine2")
FPS = 30
# What people wear above and below the waist where tools/garments.py finds no fabric, as `worn_fabric` in shaders/core/fabrics.h has it: 1 is jersey,
# 2 twill or denim, 3 plain weave, and 0 is leather, or knitwear that is in the textures already.
CLOTH = {
    "Business_Female_02": (3, 2), "Business_Male_04": (3, 2), "Business_Male_07": (3, 2), "Chef_Female_01": (2, 2),
    "Female_Adult_01": (2, 2), "Female_Adult_02": (0, 2), "Female_Adult_07": (0, 2), "Female_Adult_15": (2, 2),
    "Male_Adult_04": (3, 2), "Male_Adult_05": (2, 2), "Male_Adult_12": (2, 2), "Male_Adult_14": (3, 2),
}
# Normal maps whose green points down. In all others it points up.
GREEN_DOWN = ("f008_head",)


def fetch(path):
    to = CACHE / path.split("/")[-1]
    if not to.exists():
        with urllib.request.urlopen(SOURCE + urllib.parse.quote(path), timeout=300) as r:
            put(to, r.read())
    return to


def download(people):
    CACHE.mkdir(parents=True, exist_ok=True)
    listing = CACHE / "tree.json"
    if not listing.exists():
        with urllib.request.urlopen(TREE, timeout=60) as r:
            put(listing, r.read())
    paths = [x["path"] for x in json.loads(listing.read_text())["tree"] if x["type"] == "blob"]
    want = [p for p in paths if p.startswith("Assets/Avatars/") and p.split("/")[3] in people and p.endswith((".fbx", ".tga"))]
    clips = "Assets/Animations/all_animations_max_motextr_"
    want += [f"{clips}xy/{n}.max.fbx" for n in MOVES] + [f"{clips}static/{n}.max.fbx" for n in STAYS] + ["LICENSE.md"]
    want += [next(p for w in ("static", "xy", "xyz") if (p := f"{clips}{w}/{n}.max.fbx") in paths) for n, _, _ in CUTS.values()]
    with futures.ThreadPoolExecutor(8) as pool:
        list(pool.map(fetch, want))
    return {n: [CACHE / p.split("/")[-1] for p in want if f"/{n}/" in p] for n in people}


def load(path):
    return ufbx.load_file(str(path), target_axes=ufbx.axes_right_handed_y_up, target_unit_meters=1.0, space_conversion=ufbx.SpaceConversion.MODIFY_GEOMETRY)


def vec(v):
    return (v.x, v.y, v.z)


def short(name):
    return name.removeprefix("Bip01").strip() or "Root"


# --- Textures


def spread(img):
    """Fills what cannot be seen, or was left without paint, with the color of what is next to it."""
    a = np.asarray(img)
    bare = ndimage.binary_dilation(ndimage.binary_opening(a[..., :3].max(2) < 10, iterations=2), iterations=6)
    near = ndimage.distance_transform_edt((a[..., 3] < 64) | bare, return_distances=False, return_indices=True)
    return Image.fromarray(np.dstack([a[near[0], near[1], :3], a[..., 3]]))


def linear(img):
    return (np.asarray(img.convert("RGB")).astype(np.float32) / 255.0) ** 2.2


def skin_mask(img, tone, allowed, face, hands):
    """Where a color texture shows skin: colors near `tone`, or near that of bare hands, on parts of the body that may be
    bare. On the face, lips and stubble count too."""
    c = ndimage.gaussian_filter(linear(img), (1.5, 1.5, 0))
    lum = c.mean(2) + 1e-4
    away = lambda t: np.linalg.norm(c / lum[..., None] - t / (t.mean() + 1e-4), axis=2)
    off = away(tone)
    # Cheeks are redder than arms. Gloves have another hue than any skin.
    if (hands > 0.5).any():
        palm = np.median(c[hands > 0.5], axis=0)
        if np.linalg.norm(palm / palm.mean() - tone / tone.mean()) < 0.75 and palm[0] > palm[1] > palm[2]:
            off = np.minimum(off, away(palm))
    ratio = lum / (tone.mean() + 1e-4)
    m = ((off < 0.3) & (ratio > 0.3) & (ratio < 2.6)) | ((off < 0.75) & (ratio > 0.2) & (face > 0.5))
    m = ndimage.median_filter(m.astype(np.float32), 7) * allowed
    # Small dark spots, like nostrils and the shadow above the lips, are skin as well.
    spots, _ = ndimage.label((m < 0.5) & (allowed > 0.5))
    small = np.bincount(spots.ravel()) < m.size / 400
    small[0] = False
    m = np.maximum(m, small[spots])
    return np.clip(ndimage.gaussian_filter(m, 2.0), 0, 1)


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


# Where the eye is in the textures of heads, as shares of their size: its middle, and where to stop changing it.
EYE, EYE_WIDE = np.array([0.2637, 0.9325]), 0.045


def clear_eyes(img):
    """Paints over the windows and lashes that are mirrored in the photographed eye, with the clean part below its middle."""
    a, size = np.asarray(img).astype(np.float32), img.width
    r = int(EYE_WIDE * size)
    cx, cy = (EYE * size).round().astype(int)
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


def hanging(pos, uv, faces, size):
    """Which way hair that hangs down would run in the texture, as `strands` gives it, and where the texture is in use."""
    out = [Image.new("F", (size, size), 0.0) for _ in range(3)]
    pens = [ImageDraw.Draw(o) for o in out]
    for f in faces:
        e1, e2, d1, d2 = pos[f[1]] - pos[f[0]], pos[f[2]] - pos[f[0]], uv[f[1]] - uv[f[0]], uv[f[2]] - uv[f[0]]
        g = np.array([[e1 @ e1, e1 @ e2], [e1 @ e2, e2 @ e2]])
        if np.linalg.det(g) < 1e-16:
            continue
        a, b = np.linalg.solve(g, [-e1[1], -e2[1]])
        x, y = a * d1 + b * d2
        angle = 2.0 * np.arctan2(y, x)
        for pen, v in zip(pens, (np.cos(angle), np.sin(angle), 1.0)):
            pen.polygon([tuple(uv[c] * size) for c in f], fill=float(v), outline=float(v))
    c, s, used = (np.asarray(o) for o in out)
    near = np.maximum(ndimage.gaussian_filter(used, size / 128), 1e-3)
    return ndimage.gaussian_filter(c, size / 128) / near, ndimage.gaussian_filter(s, size / 128) / near, ndimage.grey_erosion(used, 7)


def strands(img, hair, hangs, length=1.0, everywhere=False):
    """Which way hair runs in a texture, as the cosine and sine of twice the angle, out of how its brightness changes. Where
    that says little, it is the way that hair hangs. The shader takes a `length` of a half for cropped hair, which stands up."""
    seen = hair * hangs[2]
    near = np.maximum(ndimage.gaussian_filter(seen, 14.0), 1e-3)
    lum = np.log(linear(img).mean(2) + 0.01)
    lum = lum - ndimage.gaussian_filter(lum, 6.0)
    y, x = ndimage.gaussian_filter1d(lum, 1.0, axis=0, order=1), ndimage.gaussian_filter1d(lum, 1.0, axis=1, order=1)
    xx, yy, xy = (ndimage.gaussian_filter(a * seen, 14.0) / near for a in (x * x, y * y, x * y))
    # Brightness changes across hair, so hair runs at a right angle to that.
    c, s, both = yy - xx, -2.0 * xy, xx + yy + 1e-6
    sure = (c * c + s * s) / (both * both) * np.minimum(both / 0.004, 1.0)
    c, s = c / both * sure + hangs[0] * 0.25, s / both * sure + hangs[1] * 0.25
    size = np.maximum(np.sqrt(c * c + s * s), 1e-6)
    out = np.dstack([c / size, s / size, np.zeros_like(c)]) * (1.0 if everywhere else hair[..., None]) * length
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


def smoothen(v, tris):
    """One step of Boubekeur and Alexa 2008, "Phong Tessellation": four triangles for each, bent towards the normals."""
    pos, nor, uv, w = v
    # Copies of a vertex along a seam have to move together.
    _, same = np.unique(np.round(pos, 6), axis=0, return_inverse=True)
    same = same.ravel()
    smooth = np.zeros((same.max() + 1, 3))
    np.add.at(smooth, same, nor)
    smooth /= np.maximum(np.linalg.norm(smooth, axis=1, keepdims=True), 1e-9)
    ns = smooth[same]
    edges, back = np.unique(np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1), axis=0, return_inverse=True)
    a, b = edges[:, 0], edges[:, 1]
    mid = (pos[a] + pos[b]) / 2
    pa = mid - ns[a] * np.sum((mid - pos[a]) * ns[a], 1, keepdims=True)
    pb = mid - ns[b] * np.sum((mid - pos[b]) * ns[b], 1, keepdims=True)
    # Sharp corners, as at the edge of a sleeve, stay as they are.
    bend = 0.75 * np.clip((np.sum(ns[a] * ns[b], 1, keepdims=True) - 0.2) / 0.3, 0, 1)
    mid = mid * (1 - bend) + (pa + pb) / 2 * bend
    n = nor[a] + nor[b]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    first = len(pos)
    ab, bc, ca = (back.ravel().reshape(3, -1) + first)
    i, j, k = tris.T
    out = np.concatenate([np.stack([i, ab, ca], 1), np.stack([ab, j, bc], 1), np.stack([ca, bc, k], 1), np.stack([ab, bc, ca], 1)])
    return (np.concatenate([pos, mid]), np.concatenate([nor, n]), np.concatenate([uv, (uv[a] + uv[b]) / 2]), np.concatenate([w, (w[a] + w[b]) / 2])), out


# --- glTF


def bone_nodes(scene):
    """The bones that skin hangs on, parents first."""
    used = {c.bone_node.name for m in scene.meshes for s in m.skin_deformers for c in s.clusters}
    return [n for n in scene.nodes if n.name in used or n.name == "Bip01"]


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


def person(name, files):
    to = OUT / name
    to.mkdir(parents=True, exist_ok=True)
    scene = load(next(f for f in files if f.name == f"{name}.fbx"))
    mesh = scene.meshes[0]
    g = Gltf("tools/people.py")
    nodes = bone_nodes(scene)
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
    names = [short(n.name) for n in nodes]
    of_face = np.array([n[0] in "LRM" and n[1:2].isupper() and "Eye" not in n.replace("Eyebrow", "") for n in names])
    eyes = [names.index(n) for n in ("LEye", "REye")]
    bare = np.array([any(n.split()[-1].startswith(b) or b in n for b in BARE) or n[1:] in ("Cheek", "Masseter") or n.startswith("M") or "Eye" in n or "Mouth" in n for n in names])

    of_hands = np.array(["Hand" in n or "Finger" in n for n in names])

    # The face's own color says what skin looks like on this person.
    kinds = [m.name for m in mesh.materials]
    head = next(i for i, k in enumerate(kinds) if "head" in k)
    pictures = {f.name: f for f in files if f.suffix == ".tga"}

    def picture(m, prop):
        for t in mesh.materials[m].textures:
            f = pictures.get(t.texture.filename.split("/")[-1])
            if t.material_prop == prop and f is not None:
                return Image.open(f)
        return None

    head_color = picture(head, "DiffuseColor").convert("RGB")
    cheeks = [names.index(n) for n in ("LCheek", "RCheek", "MNose") if n in names]
    on_cheeks = [c for f in faces[material == head] for c in f if all_weights[index[c]][cheeks].sum() > 0.5]
    lin = linear(head_color)
    spots = np.clip((uv[on_cheeks] * [head_color.width, head_color.height]).astype(int), 0, head_color.width - 1)
    tone = np.median(lin[spots[:, 1], spots[:, 0]], axis=0)

    g.g |= {"materials": [], "textures": [], "images": [], "meshes": [{"primitives": []} for _ in DETAILS], "extensionsUsed": ["MSFT_texture_dds", "MSFT_lod"]}

    def texture(img, label, kind, srgb):
        to_dds(img, to / f"{label}.dds", kind, srgb)
        g.g["images"].append({"uri": f"{label}.dds"})
        g.g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(g.g["images"]) - 1}}})
        return {"index": len(g.g["textures"]) - 1}

    flat = (pos, nor, uv, all_weights[index])
    cropped = not any("opacity" in label and np.any(material == m) for m, label in enumerate(kinds))
    for m, label in enumerate(kinds):
        picked = faces[material == m]
        if len(picked) == 0:
            continue
        color = picture(m, "DiffuseColor")
        if color is None:
            print(f"{name}: no color for {label}")
            continue
        is_head, holes = "head" in label, "opacity" in label or "glasses" in label
        size = HEAD_TEXTURE if is_head or holes else BODY_TEXTURE
        textures = {}
        if holes:
            textures["base"] = texture(spread(color.convert("RGBA")).resize((size, size), Image.LANCZOS), label + "_color", "bc3", True)
            solid = (np.asarray(color.convert("RGBA").getchannel("A").resize((size, size), Image.LANCZOS)) > 96).astype(np.float32)
            filled = spread(color.convert("RGBA")).convert("RGB").resize((size, size), Image.LANCZOS)
            textures["strands"] = texture(strands(filled, solid, hanging(pos, uv, picked, size), everywhere=True), label + "_strands", "bc5", False)
        else:
            def region(bones):
                drawn = Image.new("L", (size, size), 0)
                pen = ImageDraw.Draw(drawn)
                for f in picked:
                    if all(all_weights[index[c]][bones].sum() > 0.4 for c in f):
                        pen.polygon([tuple(uv[c] * size) for c in f], fill=255, outline=255)
                return ndimage.grey_dilation(np.asarray(drawn), 5).astype(np.float32) / 255.0

            rgb = color.convert("RGB").resize((size, size), Image.LANCZOS)
            mask = skin_mask(rgb, tone, region(bare), region(of_face), region(of_hands))
            if is_head:
                rgb = clear_eyes(unlit(rgb, mask, facing(nor, uv, picked, size // 4)))
            textures["base"] = texture(rgb, label + "_color", "bc7", True)
            if (n := picture(m, "NormalMap")) is not None:
                n = n.convert("RGB").resize((size, size), Image.LANCZOS)
                if label in GREEN_DOWN:
                    r, up, b = n.split()
                    n = Image.merge("RGB", (r, ImageChops.invert(up), b))
                textures["normal"] = texture(n, label + "_normal", "bc5", False)
            shine = picture(m, "SpecularColor")
            shine = shine.convert("L").resize((size, size), Image.LANCZOS) if shine is not None else Image.new("L", (size, size), 128)
            above, below = CLOTH.get(name, (1, 2))
            feet = region(np.array([n.endswith(("Foot", "Toe0")) for n in names]))
            legs = region(np.array([n.endswith(("Thigh", "Calf")) for n in names]))
            cloth = np.where(feet + mask > 0.5, 0, np.where(legs > 0.5, below, above)) * (0 if is_head else 85)
            both = Image.merge("RGB", (shine, *(Image.fromarray(a.astype(np.uint8)) for a in (mask * 255, cloth))))
            textures["gloss"] = texture(both, label + "_gloss", "bc7", False)
            if is_head:
                textures["strands"] = texture(strands(rgb, 1.0 - mask, hanging(pos, uv, picked, size), 0.5 if cropped else 1.0), label + "_strands", "bc5", False)

        of_eyes = np.array([all(all_weights[index[c]][eyes].sum() > 0.6 for c in f) for f in picked])
        for part, chosen in (("hair" if holes else "head" if is_head else "body", ~of_eyes), ("eyes", of_eyes)):
            if not chosen.any():
                continue
            used, tris = np.unique(picked[chosen].ravel(), return_inverse=True)
            key = np.concatenate([np.round(flat[0][used], 6), np.round(flat[1][used], 3), np.round(flat[2][used], 6)], 1)
            _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
            v = tuple(a[used][first] for a in flat)
            tris = back.ravel()[tris.ravel()].reshape(-1, 3)
            made = {
                "name": f"{name}_{part}",
                "extras": {"layer": part},
                "pbrMetallicRoughness": {"baseColorTexture": textures["base"], "metallicFactor": 0.0, "roughnessFactor": 0.6},
            }
            if "normal" in textures and part != "eyes":
                made["normalTexture"] = textures["normal"]
            if "strands" in textures and part != "eyes":
                made["extras"]["strands"] = textures["strands"]
            if "gloss" in textures:
                made["extras"]["gloss"] = textures["gloss"]
            if part == "hair":
                made |= {"alphaMode": "MASK", "doubleSided": True}
            g.g["materials"].append(made)
            plain = v, tris
            for detail, (of_head, of_rest) in enumerate(DETAILS):
                v, tris = plain
                for _ in range(0 if part == "hair" else of_head if part == "head" else of_rest):
                    v, tris = smoothen(v, tris)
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
    g.g["skins"] = [{"joints": list(range(len(nodes))), "inverseBindMatrices": g.floats(inverse.reshape(-1, 16), "MAT4")}]
    first = len(nodes)
    g.g["nodes"].append({"name": name, "mesh": 0, "skin": 0, "extensions": {"MSFT_lod": {"ids": [first + d for d in range(1, len(DETAILS))]}}})
    g.g["nodes"] += [{"name": f"{name}_{d}", "mesh": d, "skin": 0} for d in range(1, len(DETAILS))]
    g.g["scenes"], g.g["scene"] = [{"nodes": [0, first]}], 0
    g.save(to / f"{name}.gltf")
    made = [sum(g.g["accessors"][p["indices"]]["count"] // 3 for p in m["primitives"]) for m in g.g["meshes"]]
    return f"{name}: {made} triangles, {[m['extras']['layer'] for m in g.g['materials']]}, height {pos[:, 1].max():.2f}, skin tone {np.round(tone, 2)}"


def clip(name):
    source, begin, end = CUTS.get(name, (name, 0.0, None))
    scene = load(CACHE / f"{source}.max.fbx")
    stack = scene.anim_stacks[0]
    begin, end = stack.time_begin + begin, stack.time_end if end is None else stack.time_begin + end
    nodes = [n for n in scene.nodes if n.name.startswith("Bip01") and not n.name.endswith("Nub") and "Footsteps" not in n.name]
    count = max(int(round((end - begin) * FPS)), 1) + 1
    times = np.linspace(begin, end, count)
    move, turn = np.zeros((len(nodes), count, 3)), np.zeros((len(nodes), count, 4))
    for i, n in enumerate(nodes):
        for k, t in enumerate(times):
            x = ufbx.evaluate_transform(stack.anim, n, float(t))
            move[i, k] = vec(x.translation)
            q = np.array((x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w))
            turn[i, k] = -q if k > 0 and np.dot(q, turn[i, k - 1]) < 0 else q
    helper = next((n for n in scene.nodes if n.name == "MotionExtractionHelper"), None)
    gone = 0.0
    if helper is not None and name not in CUTS:
        a, b = (np.array(vec(ufbx.evaluate_transform(stack.anim, helper, float(t)).translation)) for t in (times[0], times[-1]))
        gone = float(np.linalg.norm((b - a)[[0, 2]]))
    g = Gltf("tools/people.py")
    add_bones(g, nodes)
    at = g.floats(times - times[0], "SCALAR", {"min": [0.0], "max": [float(times[-1] - times[0])]})
    channels, samplers = [], []
    for i in range(len(nodes)):
        for path, a, kind in (("translation", move[i], "VEC3"), ("rotation", turn[i], "VEC4")):
            still = np.abs(a - a[0]).max() < 1e-5
            samplers.append({"input": at, "output": g.floats(np.repeat(a[:1], count, 0) if still else a, kind)})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": i, "path": path}})
    seconds = float(times[-1] - times[0])
    g.g["animations"] = [{"name": name, "channels": channels, "samplers": samplers, "extras": {"speed": gone / seconds}}]
    g.g["scenes"], g.g["scene"] = [{"nodes": [0]}], 0
    g.save(OUT / "clips" / f"{name}.gltf")
    return f"{name}: {seconds:.2f} s, {gone / seconds:.2f} m/s"


def main():
    # Files that only import this one go without the packages that it needs.
    import garments

    people = sys.argv[1:] or PEOPLE
    garments.check(people)
    files = download(people)
    (OUT / "clips").mkdir(parents=True, exist_ok=True)
    (OUT / "LICENSE.md").write_bytes((CACHE / "LICENSE.md").read_bytes())
    with futures.ProcessPoolExecutor(6) as pool:
        jobs = [pool.submit(person, n, f) for n, f in files.items()]
        jobs += [pool.submit(clip, n) for n in [*MOVES, *STAYS, *CUTS] if not (OUT / "clips" / f"{n}.gltf").exists()]
        for j in jobs:
            print(j.result(), flush=True)
    hair.main(people)
    garments.main(people)


if __name__ == "__main__":
    main()
