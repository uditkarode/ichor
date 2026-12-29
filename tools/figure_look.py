"""Gives a fitted figure materials as those of tools/people.py, with skin marked as skin, and meshes for three distances, and
writes it as glTF with compressed textures."""
import concurrent.futures as futures
import math
import re

import numba
import numpy as np
from PIL import Image, ImageChops
from scipy import ndimage

import people
import props
from pack import Gltf, tangents, to_dds

# The most triangles for someone who is near, farther away, and far, as many as tools/people.py makes.
DETAILS = (110_000, 28_000, 9_000)
# Meshes with fewer smooth triangles than this get rounder for someone who is near.
COARSE = 14_000
LARGEST_PICTURE, MASK = 2048, 1024
HAIR = r"hair|beard|brow|lash|moustache|mustache|ponytail|braid|fringe"
EYES = r"^(?!.*(brow|lash|lid|line|shadow|extra|wet)).*(eye|cornea|iris|sclera|pupil)"
CLOTHS = ((2, r"jean|denim|pants|trouser|bottom|shorts"), (1, r"shirt|tee|hoodie|sweat|jersey|sock|tops?\b"), (3, r"coat|jacket|suit|dress|skirt|outfit|cloth|scarf|robe|uniform|wear"))


class Group:
    """Triangles of one material: `uv` is of the corners of `tris`, which are vertices of the body."""

    def __init__(self, layer, tris, uv, look):
        self.layer, self.tris, self.uv, self.look = layer, tris, uv, look
        self.base = self.normal = self.gloss = self.metal_rough = self.strands = self.emissive = None
        self.color, self.metallic, self.roughness, self.glow, self.alpha = [1, 1, 1, 1], 0.0, 0.6, None, "OPAQUE"


@numba.njit(cache=True)
def spread_out(uv, values, out, size):
    """Draws triangles into the layout of their texture, which goes on beyond its edges. `uv` has pixels, and `values` what
    each corner has."""
    for f in range(len(uv)):
        a, b, c = uv[f, 0], uv[f, 1], uv[f, 2]
        area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        x0, x1 = int(math.floor(min(a[0], b[0], c[0]) - 0.5)), int(math.ceil(max(a[0], b[0], c[0]) + 0.5))
        y0, y1 = int(math.floor(min(a[1], b[1], c[1]) - 0.5)), int(math.ceil(max(a[1], b[1], c[1]) + 0.5))
        x1, y1 = min(x1, x0 + size), min(y1, y0 + size)
        for y in range(y0, y1):
            for x in range(x0, x1):
                if abs(area) < 1e-9:
                    u = v = 1 / 3
                else:
                    px, py = x + 0.5 - a[0], y + 0.5 - a[1]
                    u = (px * (c[1] - a[1]) - (c[0] - a[0]) * py) / area
                    v = ((b[0] - a[0]) * py - px * (b[1] - a[1])) / area
                    # Half a pixel around a triangle counts as well, so that thin ones leave a mark.
                    if u < -0.1 or v < -0.1 or u + v > 1.1:
                        continue
                for k in range(values.shape[2]):
                    out[y % size, x % size, k] = values[f, 0, k] * (1 - u - v) + values[f, 1, k] * u + values[f, 2, k] * v


def drawn(uv, values, size):
    """What the corners of triangles have, as a picture in the layout of their texture. Its last layer tells where it is used."""
    values = np.concatenate([values, np.ones((*values.shape[:2], 1))], 2).astype(np.float32)
    out = np.zeros((size, size, values.shape[2]), np.float32)
    spread_out((uv * size).astype(np.float64), values, out, size)
    return out


def power(img, most=LARGEST_PICTURE):
    """A picture whose sides are powers of two."""
    size = tuple(int(np.clip(2 ** round(math.log2(max(s, 1))), 4, most)) for s in img.size)
    return img if img.size == size else img.resize(size, Image.LANCZOS)


def colored(look):
    """The color of a material as one picture, with its factor in it."""
    img = power(look.base.convert("RGBA")) if look.base is not None else Image.new("RGBA", (16, 16), (255, 255, 255, 255))
    factor = np.append(np.clip(np.array(look.color[:3], float), 0, None) ** (1 / 2.2), look.color[3])
    if np.abs(factor - 1).max() > 0.004:
        img = Image.fromarray(np.clip(np.asarray(img) * factor + 0.5, 0, 255).astype(np.uint8))
    return img


def filled(img):
    """Fills what cannot be seen with the color of what is next to it."""
    a = np.asarray(img.convert("RGBA"))
    seen = a[..., 3] > 48
    if seen.all() or not seen.any():
        return img
    near = ndimage.distance_transform_edt(~seen, return_distances=False, return_indices=True)
    return Image.fromarray(np.dstack([a[near[0], near[1], :3], a[..., 3]]))


def green_down(img):
    """Whether the green of a normal map points down. The slopes of a real surface fit together in one way alone."""
    n = np.asarray(img.convert("RGB").resize((512, 512), Image.BILINEAR)).astype(float) / 127.5 - 1
    z = np.maximum(n[..., 2], 0.2)
    a, b = np.gradient(n[..., 0] / z, axis=0).ravel(), np.gradient(n[..., 1] / z, axis=1).ravel()
    both = np.sqrt((a @ a) * (b @ b))
    return both > 1e-6 and (a @ b) / both > 0.12


# --- Skin


def like_skin(c):
    """Which of some colors people have, from the palest to the darkest."""
    r, g, b = np.moveaxis(np.asarray(c, float), -1, 0)
    return (r > g) & (g > 0.8 * b) & (r > 1.12 * b) & (r < 14 * b + 0.02) & (g > 0.22 * r) & (r > 0.012)


def sampled(look, uv):
    """The colors of a material at texture coordinates, as light."""
    factor = np.array(look.color[:3], float)
    if look.base is None:
        return np.repeat(factor[None], len(uv), 0)
    a = np.asarray(look.base.convert("RGB"))
    x, y = (np.mod(uv, 1.0) * [a.shape[1], a.shape[0]]).astype(int).T
    return (a[np.minimum(y, a.shape[0] - 1), np.minimum(x, a.shape[1] - 1)] / 255.0) ** 2.2 * factor


def tone_of(fitted):
    """What skin looks like on this figure: the usual color of its face, if that is one of skin."""
    b, std = fitted.body, fitted.std
    size = fitted.head_size
    eyes = (fitted.at[std.index["LEye"]] + fitted.at[std.index["REye"]]) / 2
    faces = fitted.weights[:, [i for i, n in enumerate(std.names) if n == "Head" or (n[:1] in "LRM" and n[1:2].isupper() and "Eye" not in n)]].sum(1)
    front = (faces > 0.5) & (b.nor[:, 2] > 0.35) & (b.pos[:, 1] < eyes[1] + 0.005 * size) & (b.pos[:, 1] > eyes[1] - 0.075 * size) & (np.abs(b.pos[:, 0]) < 0.055 * size)
    corners = b.tris[front[b.tris].all(1)]
    owner = b.look[front[b.tris].all(1)]
    picked = []
    for k in np.unique(owner):
        look = b.looks[k] if k >= 0 else None
        if look is None or re.search(HAIR + "|teeth|mouth|tongue|eye|glass", look.name, re.IGNORECASE):
            continue
        t = corners[owner == k]
        picked.append(sampled(look, b.uv[t].mean(1)) * (b.color[t].mean(1)[:, :3] if b.colored else 1))
    if not picked:
        return None
    c = np.concatenate(picked)
    good = like_skin(c)
    if good.mean() < 0.3 or good.sum() < 3:
        return None
    return np.median(c[good], 0)


def skin_regions(std):
    """Which bones have skin that may be bare, which are of the face, and which of the hands."""
    names = std.names
    face = np.array([n[0] in "LRM" and n[1:2].isupper() and "Eye" not in n.replace("Eyebrow", "") for n in names])
    bare = np.array([any(n.split()[-1].startswith(b) or b in n for b in people.BARE) or face[i] or "Eye" in n or n == "Spine1" for i, n in enumerate(names)])
    return bare, face, np.array(["Hand" in n or "Finger" in n for n in names])


def masked(fitted, group, img, tone):
    """The share of skin at each place of a texture, and what hangs on the head."""
    regions = skin_regions(fitted.std)
    w = fitted.weights[group.tris]
    values = np.stack([w[..., r].sum(-1) for r in regions], -1)
    on = drawn(group.uv, values, MASK)
    grown = ndimage.grey_dilation(on, (5, 5, 1))
    small = img.convert("RGB").resize((MASK, MASK), Image.LANCZOS)
    allowed, face, hands = ((grown[..., k] > 0.4).astype(np.float32) for k in range(3))
    return people.skin_mask(small, tone, allowed, face, hands)


# --- Groups


def layer_of(look, fitted, tris):
    name = look.name.lower()
    on_head = fitted.weights[np.unique(tris)][:, [i for i, n in enumerate(fitted.std.names) if n in ("Head", "Neck") or (n[:1] in "LRM" and n[1:2].isupper())]].sum(1).mean() > 0.6
    if on_head and look.base is not None and re.search(HAIR, name):
        return "hair"
    if on_head and re.search(EYES, name):
        return "eyes"
    return "head" if on_head else "body"


def groups_of(fitted):
    """Sorts the triangles of a figure by what they are made of."""
    b, out, plain = fitted.body, [], []
    for k in np.unique(b.look):
        look = b.looks[k] if k >= 0 else None
        tris = b.tris[b.look == k]
        if look is None or (look.base is None and look.alpha != "BLEND" and look.normal is None and not b.colored):
            plain.append((look, tris))
            continue
        if look.base is None and b.colored:
            plain.append((look, tris))
            continue
        out.append(Group(layer_of(look, fitted, tris), tris, b.uv[tris], look))
    return out, plain


def plain_groups(fitted, plain, tone):
    """One group for all materials that are a single color, with a picture of those colors, and one for metal."""
    out, b = [], fitted.body
    for metal in (False, True):
        chosen, colors, looks = [], [], []
        for look, tris in plain:
            shiny = look is not None and look.metallic > 0.5
            if shiny != metal:
                continue
            factor = np.array(look.color[:3], float) if look is not None else np.full(3, 0.6)
            if b.colored:
                own = b.color[tris].mean(1)[:, :3] * factor
                own = np.round(np.clip(own, 0, 1) ** (1 / 2.2) * 40) / 40
                kinds, which = np.unique(own, axis=0, return_inverse=True)
                kinds = kinds**2.2
            else:
                kinds, which = factor[None], np.zeros(len(tris), int)
            chosen.append((tris, which.ravel() + len(colors)))
            colors += list(kinds)
            looks += [look] * len(kinds)
        if not colors:
            continue
        # Each color has a block of its own, whose middle is sampled.
        wide = int(2 ** math.ceil(math.log2(max(math.sqrt(len(colors)), 1))))
        rows = lambda values: np.repeat(np.repeat(np.array([*values, *[values[0]] * (wide * wide - len(values))]).reshape(wide, wide, -1), 8, 0), 8, 1)
        tris, which = np.concatenate([t for t, _ in chosen]), np.concatenate([w for _, w in chosen])
        uv = np.stack([(which % wide + 0.5) / wide, (which // wide + 0.5) / wide], 1)
        g = Group("body", tris, np.repeat(uv[:, None], 3, 1), None)
        shown = np.clip(np.array(colors), 0, 1)
        g.base = Image.fromarray((rows(list(shown ** (1 / 2.2))) * 255 + 0.5).astype(np.uint8))
        rough = np.array([look.roughness if look is not None else 0.8 for look in looks])
        if metal:
            g.layer, g.metallic, g.roughness = "", 1.0, 1.0
            g.metal_rough = Image.fromarray((rows([(0.0, r, look.metallic) for r, look in zip(rough, looks)]) * 255 + 0.5).astype(np.uint8))
        else:
            named = np.array([look is not None and re.search(r"skin|flesh", look.name, re.IGNORECASE) is not None for look in looks])
            skin = named | (like_skin(shown) & (np.linalg.norm(shown / (shown.mean(1, keepdims=True) + 1e-4) - tone / (tone.mean() + 1e-4), axis=1) < 0.25) & (np.abs(np.log((shown.mean(1) + 1e-3) / (tone.mean() + 1e-3))) < 0.7) if tone is not None else False)
            gloss = np.where(skin, np.clip((0.56 - rough) / 0.36, 0.15, 0.7), np.clip((0.95 - rough) / 2, 0, 0.33))
            g.gloss = Image.fromarray((rows([(a, float(s), 0.0) for a, s in zip(gloss, skin)]) * 255 + 0.5).astype(np.uint8))
            g.skin = float(skin[which].mean())
        out.append(g)
    return out


def finish(fitted, g, tone):
    """Makes the pictures of a group out of those of its material."""
    look = g.look
    img = colored(look)
    g.two_sided = look.two_sided
    if look.normal is not None:
        n = power(look.normal.convert("RGB"))
        if green_down(n):
            r, up, b = n.split()
            n = Image.merge("RGB", (r, ImageChops.invert(up), b))
        g.normal = n
    alpha = np.asarray(img.getchannel("A"))
    holes = look.alpha != "OPAQUE" and (alpha < 128).mean() > 0.002
    if g.layer == "hair":
        g.base = filled(img) if holes else img
        g.alpha = "MASK" if holes else "OPAQUE"
        g.strands = locks(fitted, g, img)
        g.normal = None
        return
    if holes:
        # What is thin everywhere is glass, and the rest has holes.
        thin = look.alpha == "BLEND" and np.percentile(alpha, 90) < 200
        g.alpha = "BLEND" if thin else "MASK"
        g.base, g.layer = filled(img), "eyes" if g.layer == "eyes" else ""
        g.roughness = 0.1 if thin else min(look.roughness, 1.0)
        return
    g.base = img.convert("RGB")
    if g.layer == "eyes":
        g.normal = None
        return
    small = lambda a: np.asarray(a.resize((MASK, MASK), Image.LANCZOS)).astype(np.float32) / 255 if a is not None else 1.0
    metal, rough = look.metallic * small(look.metal), np.clip(look.roughness * small(look.rough), 0, 1)
    # Exporters write 0.5 for all kinds of things.
    if np.mean(metal) > 0.08 and np.percentile(metal, 95) > 0.6:
        # Metal shines in its own color, which materials of people can't.
        full = np.ones((MASK, MASK), np.float32)
        g.layer, g.metallic, g.roughness = "", 1.0, 1.0
        g.metal_rough = Image.fromarray((np.dstack([full * 0, full * rough, full * metal]) * 255 + 0.5).astype(np.uint8))
        return
    skin = masked(fitted, g, img, tone) if tone is not None and not re.search(r"teeth|tongue", look.name, re.IGNORECASE) else np.zeros((MASK, MASK), np.float32)
    g.skin = float(skin.mean())
    if look.shine is not None and look.rough is None:
        shine = small(look.shine)
    else:
        shine = np.where(skin > 0.5, np.clip((0.56 - rough) / 0.36, 0.2, 0.7), np.clip((0.95 - rough) / 2, 0, 0.33))
    kind = next((n for n, words in CLOTHS if re.search(words, look.name, re.IGNORECASE)), 0) if g.layer == "body" else 0
    cloth = np.where(skin > 0.3, 0, kind) / 3
    g.gloss = Image.fromarray((np.dstack([np.broadcast_to(shine, skin.shape), skin, cloth]) * 255 + 0.5).astype(np.uint8))
    if max(look.glow) > 0 and look.emissive is not None and np.asarray(look.emissive.convert("L")).max() > 8:
        g.emissive, g.glow = power(look.emissive.convert("RGB"), 1024), [float(x) for x in look.glow]


def locks(fitted, g, img):
    """Which way the hair in a texture runs, as tools/people.py finds it."""
    size = min(img.size[0], 1024)
    small = img.convert("RGBA").resize((size, size), Image.LANCZOS)
    solid = (np.asarray(small.getchannel("A")) > 96).astype(np.float32)
    # A part of the triangles tells enough.
    step = max(len(g.tris) // 20_000, 1)
    uv = g.uv[::step] - np.floor(g.uv[::step].min(1, keepdims=True))
    hangs = people.hanging(fitted.body.pos[g.tris[::step]].reshape(-1, 3), uv.reshape(-1, 2), np.arange(uv.shape[0] * 3).reshape(-1, 3), size)
    return people.strands(filled(small).convert("RGB"), solid, hangs, everywhere=True)


# --- Meshes


def welded(fitted, g):
    """The vertices of a group, each with its place, normal, texture coordinates and bones, and its triangles."""
    b, v = fitted.body, g.tris.ravel()
    uv = g.uv.reshape(-1, 2)
    key = np.concatenate([np.round(b.pos[v], 5), np.round(b.nor[v], 2), np.round(uv, 5)], 1)
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    tris = back.ravel().reshape(-1, 3)
    tris = tris[(tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])]
    return (b.pos[v[first]], b.nor[v[first]], uv[first], fitted.weights[v[first]]), tris


def is_smooth(v):
    """Whether light goes smoothly over most edges, as on a body, and not from facet to facet."""
    _, same = np.unique(np.round(v[0], 5), axis=0, return_inverse=True)
    same = same.ravel()
    mean = np.zeros((same.max() + 1, 3))
    np.add.at(mean, same, v[1])
    mean /= np.maximum(np.linalg.norm(mean, axis=1, keepdims=True), 1e-9)
    return np.mean(np.sum(mean[same] * v[1], 1) > 0.97) > 0.8


def levels_of(fitted, groups):
    """For each group its meshes for the three distances."""
    all_ = [welded(fitted, g) for g in groups]
    count = sum(len(t) for _, t in all_)
    smooth = count < COARSE and is_smooth(tuple(np.concatenate([v[k] for v, _ in all_]) for k in range(3)))
    out = []
    # Faces are looked at, so they keep more of their triangles.
    worth = np.array([len(t) * (3.0 if g.layer in ("head", "hair", "eyes") else 1.0) for g, (_, t) in zip(groups, all_)])
    for g, (v, tris), much in zip(groups, all_, worth):
        meshes = []
        for level, most in enumerate(DETAILS):
            if count <= most:
                made = people.smoothen(v, tris) if level == 0 and smooth and g.layer != "hair" else (v, tris)
            else:
                share = min(most * much / worth.sum() / max(len(tris), 1), 1.0)
                part = props.simplified(props.Part(None, v[0], v[1], v[2], tris), share, (0.004, 0.012, 0.03)[level] * fitted.body.height)
                used, index = np.unique(part.tris, return_inverse=True)
                made = tuple(a[used] for a in v), index.reshape(-1, 3)
            meshes.append(made)
        out.append(meshes)
    return out


def write(fitted, to, name):
    """Writes the figure into a folder of its own, and returns how many triangles it has at each distance and what it shows."""
    tone = tone_of(fitted)
    pictured, plain = groups_of(fitted)
    for g in pictured:
        finish(fitted, g, tone)
    groups = pictured + plain_groups(fitted, plain, tone)
    return save(fitted, groups, to, name), groups, tone


def save(fitted, groups, to, name, clips=(), about=None):
    """Writes the skin and the bones of a figure, and clips of its own. Returns how many triangles it has at each distance."""
    std = fitted.std
    to.mkdir(parents=True, exist_ok=True)
    levels = levels_of(fitted, groups)

    g = Gltf("tools/add_character.py")
    if about:
        g.g["asset"]["extras"] = about
    g.g["nodes"] = [{**{k: v for k, v in n.items() if k == "children"}, "name": n["name"], "translation": fitted.beside[i].tolist(), "rotation": n["rotation"]} for i, n in enumerate(std.nodes)]
    g.g |= {"materials": [], "textures": [], "images": [], "meshes": [{"primitives": []} for _ in DETAILS], "extensionsUsed": ["MSFT_texture_dds", "MSFT_lod"]}

    pictures = []

    def texture(img, label, kind, srgb):
        pictures.append((img, to / f"{label}.dds", kind, srgb))
        g.g["images"].append({"uri": f"{label}.dds"})
        g.g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(g.g["images"]) - 1}}})
        return {"index": len(g.g["textures"]) - 1}

    for k, (part, meshes) in enumerate(zip(groups, levels)):
        label = f"{part.layer or 'gear'}_{k}"
        pbr = {"baseColorFactor": [float(x) for x in part.color], "metallicFactor": part.metallic, "roughnessFactor": float(part.roughness)}
        made = {"name": f"{name}_{label}", "pbrMetallicRoughness": pbr, "extras": {}}
        if part.layer:
            made["extras"]["layer"] = part.layer
        if part.base is not None:
            pbr["baseColorTexture"] = texture(part.base, f"{label}_color", "bc7" if part.alpha == "OPAQUE" else "bc3", True)
        if part.normal is not None:
            made["normalTexture"] = texture(part.normal, f"{label}_normal", "bc5", False)
        if part.gloss is not None:
            made["extras"]["gloss"] = texture(part.gloss, f"{label}_gloss", "bc7", False)
        if part.strands is not None:
            made["extras"]["strands"] = texture(part.strands, f"{label}_strands", "bc5", False)
        if part.metal_rough is not None:
            pbr["metallicRoughnessTexture"] = texture(part.metal_rough, f"{label}_metal", "bc7", False)
        if part.emissive is not None:
            made |= {"emissiveTexture": texture(part.emissive, f"{label}_glow", "bc7", True), "emissiveFactor": part.glow}
        if part.alpha != "OPAQUE":
            made |= {"alphaMode": part.alpha}
        if part.alpha != "OPAQUE" or getattr(part, "two_sided", False):
            made["doubleSided"] = True
        g.g["materials"].append(made)
        for level, (v, tris) in enumerate(meshes):
            if len(tris) == 0:
                continue
            top = np.argsort(-v[3], 1)[:, :4]
            w = np.take_along_axis(v[3], top, 1)
            w = w / np.maximum(w.sum(1, keepdims=True), 1e-9)
            g.g["meshes"][level]["primitives"].append({
                "attributes": {
                    "POSITION": g.floats(v[0], "VEC3", {"min": v[0].min(0).tolist(), "max": v[0].max(0).tolist()}),
                    "NORMAL": g.floats(v[1], "VEC3"),
                    "TANGENT": g.floats(tangents(v[0], v[1], v[2], tris), "VEC4"),
                    "TEXCOORD_0": g.floats(v[2], "VEC2"),
                    "JOINTS_0": g.add(top.astype(np.uint16), "VEC4", 5123),
                    "WEIGHTS_0": g.floats(w, "VEC4"),
                },
                "indices": g.add(tris.astype(np.uint32).ravel(), "SCALAR", 5125),
                "material": k,
            })

    with futures.ThreadPoolExecutor(4) as pool:
        for made in [pool.submit(to_dds, *p) for p in pictures]:
            made.result()
    bones = len(std.names)
    fit = {"size": fitted.size, "shifts": fitted.shifts.ravel().tolist(), "face": fitted.face, "woman": std.like == "woman"}
    g.g["skins"] = [{"joints": list(range(bones)), "inverseBindMatrices": g.floats(fitted.inverse.transpose(0, 2, 1).reshape(-1, 16), "MAT4"), "extras": fit}]
    g.g["nodes"].append({"name": name, "mesh": 0, "skin": 0, "extensions": {"MSFT_lod": {"ids": [bones + d for d in range(1, len(DETAILS))]}}})
    g.g["nodes"] += [{"name": f"{name}_{d}", "mesh": d, "skin": 0} for d in range(1, len(DETAILS))]
    g.g["scenes"], g.g["scene"] = [{"nodes": [0, bones]}], 0
    for clip in clips:
        clip.put(g, fitted)
    g.save(to / f"{name}.gltf")
    return [sum(g.g["accessors"][p["indices"]]["count"] // 3 for p in m["primitives"]) for m in g.g["meshes"]]
