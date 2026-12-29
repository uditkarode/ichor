"""Gives a fitted figure the materials that the engine has for people, out of what its file says that they are, and meshes for three
distances, and writes it as glTF with compressed textures."""
import concurrent.futures as futures
import math

import numba
import numpy as np
from PIL import Image
from scipy import ndimage

import figure_sheet
import people
import props
from figure_bones import ROLES
from figure_told import FABRICS
from pack import Gltf, tangents, to_dds

# The most triangles for someone who is near, farther away, and far, as many as tools/people.py makes.
DETAILS = (110_000, 28_000, 9_000)
# Meshes with fewer smooth triangles than this get rounder for someone who is near.
COARSE = 14_000
LARGEST_PICTURE, MASK = 2048, 1024
# What is skin, with how glossy it is at least.
SKIN = {"skin": 0.2, "nails": 0.5}


class Group:
    """Triangles of one material: `uv` is of the corners of `tris`, which are vertices of the body. `word` is what it is, as
    figure_told.py has it, or an empty text for several things in one picture, whose words are in `share`. `worth` is how many more
    triangles it keeps far away than others."""

    def __init__(self, layer, tris, uv, look, word="", share=(), worth=None):
        self.layer, self.tris, self.uv, self.look, self.word, self.share = layer, tris, uv, look, word, list(share)
        self.worth = worth or (3.0 if layer in ("head", "hair", "eyes") else 1.0)
        self.base = self.normal = self.gloss = self.metal_rough = self.strands = self.fabrics = self.emissive = None
        self.color, self.metallic, self.roughness, self.glow, self.alpha, self.cutoff = [1, 1, 1, 1], 0.0, 0.6, None, "OPAQUE", 0.5
        self.fabric, self.passes, self.two_sided = "", 0.0, False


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


# --- Groups


def pieces(tris, uv, m):
    """The triangles of a material by what they are: each with its words, and what is said about it. Skin, nails and cloth of one
    picture stay together, since their pictures say what is where."""
    if m.labels is None:
        return [(np.ones(len(tris), bool), [m])]
    high, wide = m.labels.shape
    x, y = (np.mod(uv.mean(1), 1.0) * [wide, high]).astype(int).T
    of = full(m.labels)[np.minimum(y, high - 1), np.minimum(x, wide - 1)]
    together = [k for k, part in enumerate(m.parts) if part.word in SKIN or part.word == "cloth"]
    out = [(np.isin(of, together), [m.parts[k] for k in together])] if together else []
    out += [(of == k, [part]) for k, part in enumerate(m.parts) if k not in together]
    return [(mine, parts) for mine, parts in out if mine.any()]


def full(labels):
    """Labels in which places that say nothing have what is next to them."""
    if (labels >= 0).all():
        return labels
    near = ndimage.distance_transform_edt(labels < 0, return_distances=False, return_indices=True)
    return labels[near[0], near[1]]


def flat(*values):
    """A small picture of one color."""
    return Image.new("RGB", (16, 16), tuple(int(np.clip(v, 0, 1) * 255 + 0.5) for v in values))


def small(img):
    return np.asarray(img.resize((MASK, MASK), Image.LANCZOS)).astype(np.float32) / 255


def shine(word, rough):
    """How glossy the engine has skin or cloth of a roughness, the other way around than `person_roughness` in shaders/core/scene.h."""
    if word in SKIN:
        return np.clip((0.56 - rough) / 0.36, SKIN[word], 0.7)
    return np.clip((0.95 - rough) / 2, 0, 0.33)


def worn(g, m, parts):
    """The pictures of skin and cloth: how glossy each place is, how much of it is skin, and what it is woven of."""
    look = g.look
    rough = np.clip(look.roughness * (small(look.rough) if look.rough is not None else 1.0), 0, 1)
    if m.labels is None:
        g.fabric = m.fabric
        glossy, skin = shine(m.word, rough), float(m.word in SKIN)
        g.gloss = flat(glossy, skin, 0) if np.ndim(rough) == 0 else picture(glossy, np.full_like(glossy, skin), np.zeros_like(glossy))
        return
    at = np.asarray(Image.fromarray(full(m.labels).astype(np.int32)).resize((MASK, MASK), Image.NEAREST))
    glossy, skin, number = np.zeros((MASK, MASK), np.float32), np.zeros((MASK, MASK), np.float32), np.zeros((MASK, MASK), np.uint8)
    for k, part in enumerate(m.parts):
        here = at == k
        glossy[here] = np.broadcast_to(shine(part.word, rough), here.shape)[here]
        skin[here] = part.word in SKIN
        number[here] = 16 * (FABRICS.index(part.fabric) + 1) if part.fabric else 0
    g.gloss = picture(glossy, skin, np.zeros_like(skin))
    if any(part.fabric for part in parts):
        # The warp runs up the picture.
        g.fabrics = Image.fromarray(np.dstack([number, np.where(number > 0, 255, 128), np.full_like(number, 128)]).astype(np.uint8))


def picture(*layers):
    return Image.fromarray((np.dstack(layers) * 255 + 0.5).astype(np.uint8))


def strands(runs):
    """Which way hair runs on its texture, as cosine and sine of twice the angle, or no way when nobody says it."""
    if runs is None:
        return flat(0.5, 0.5, 0.5)
    # The angles of glTF turn from u to the top of the picture, and those of the engine to its bottom.
    if np.ndim(runs) == 0:
        return flat(np.cos(2 * runs) / 2 + 0.5, -np.sin(2 * runs) / 2 + 0.5, 0.5)
    return power(picture(np.cos(2 * runs) / 2 + 0.5, -np.sin(2 * runs) / 2 + 0.5, np.full(runs.shape, 0.5)), MASK)


def painted(fitted, g):
    """Gives a group without a texture the colors of its corners: a picture with a block for each of them, whose middle its triangles have."""
    own = np.round(np.clip(fitted.body.color[g.tris].mean(1)[:, :3] * g.look.color[:3], 0, 1) ** (1 / 2.2) * 40) / 40
    kinds, which = np.unique(own, axis=0, return_inverse=True)
    which = which.ravel()
    wide = int(2 ** math.ceil(math.log2(max(math.sqrt(len(kinds)), 1))))
    blocks = np.concatenate([kinds, np.repeat(kinds[:1], wide * wide - len(kinds), 0)]).reshape(wide, wide, 3)
    g.base = picture(np.repeat(np.repeat(blocks, 8, 0), 8, 1))
    g.uv = np.repeat(np.stack([(which % wide + 0.5) / wide, (which // wide + 0.5) / wide], 1)[:, None], 3, 1)
    g.color = [1, 1, 1, g.look.color[3]]


def groups_of(fitted, matter):
    """Sorts the triangles of a figure by their materials and by what these are."""
    b, std, out = fitted.body, fitted.std, []
    on_head = fitted.weights[:, [i for i, n in enumerate(std.names) if n == "Head" or n[1:2].isupper()]].sum(1)
    for k in np.unique(b.look):
        look, m, all_ = b.looks[k], matter[k], b.tris[b.look == k]
        for mine, parts in pieces(all_, b.uv[all_], m):
            tris, words = all_[mine], list(dict.fromkeys(part.word for part in parts))
            skin, cloth = any(w in SKIN for w in words), "cloth" in words
            layer = "body" if skin and cloth else "skin" if skin else words[0]
            # Faces are looked at, so they keep more of their triangles.
            g = Group(layer, tris, b.uv[tris], look, "" if m.labels is not None and len(words) > 1 else words[0], words, 1 + 2 * float(on_head[tris].mean()))
            finish(fitted, g, m, parts)
            out.append(g)
    return out


def finish(fitted, g, m, parts):
    """Makes the pictures of a group out of those of its material."""
    look = g.look
    g.two_sided, g.cutoff, g.alpha, g.color = look.two_sided, look.cutoff, look.alpha, [float(x) for x in look.color]
    if look.base is not None:
        img = colored(look)
        g.color = [1, 1, 1, 1]
        g.base = img.convert("RGB") if look.alpha == "OPAQUE" else filled(img)
    elif np.ptp(fitted.body.color[g.tris].reshape(-1, 4)[:, :3], 0).max() > 0.02:
        painted(fitted, g)
    if g.layer in ("skin", "cloth", "body"):
        worn(g, m, parts)
        g.normal = power(look.normal.convert("RGB")) if look.normal is not None else None
        g.roughness = 1.0
    elif g.layer in ("hair", "lashes"):
        # The alpha of hair is how much of a pixel it covers.
        g.alpha, g.roughness = "OPAQUE" if look.alpha == "OPAQUE" else "MASK", float(look.roughness)
        if g.layer == "hair":
            g.strands = strands(parts[0].runs if parts[0].runs is not None else look.runs)
        return
    else:
        g.roughness, g.metallic, g.passes = float(look.roughness), float(look.metallic), float(look.passes)
        if look.rough is not None or look.metal is not None:
            channels = [small(x) if x is not None else np.ones((MASK, MASK), np.float32) for x in (look.rough, look.metal)]
            g.metal_rough = picture(np.zeros((MASK, MASK), np.float32), *channels)
        g.normal = power(look.normal.convert("RGB")) if look.normal is not None and g.layer != "eyes" else None
    if max(look.glow) > 0:
        g.emissive, g.glow = power(look.emissive.convert("RGB"), 1024) if look.emissive is not None else None, [float(x) for x in look.glow]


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
    worth = np.array([len(t) * g.worth for g, (_, t) in zip(groups, all_)])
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


def write(fitted, to, name, told):
    """Writes the figure into a folder of its own. Returns its groups, and how many triangles it has at each distance."""
    groups = groups_of(fitted, told.matter)
    return groups, save(fitted, groups, to, name, facts=facts(fitted, told), about={"about": told.about, "source": told.source, "license": told.license})


def facts(fitted, told):
    """What the engine has to know about the body of a person."""
    std, idle = fitted.std, figure_sheet.Clip(fitted.std, "idle_neutral_01")
    rest, stands = std.placed(std.local, fitted.beside)[0][:, 1], idle.pose(fitted, 0)[0][:, 1]
    out = {"person": told.person} | ({"moves": std.like} if std.like != told.person else {})
    return out | {
        "height": round(fitted.body.height, 4), "eyes": round(float(rest[[std.index["LEye"], std.index["REye"]]].mean()), 4),
        "ball": round(float(stands[std.index["L Toe0"]]), 4), "bones": ROLES,
    }  # fmt: skip


def save(fitted, groups, to, name, clips=(), about=None, facts=None):
    """Writes the skin and the bones of a figure, and clips of its own. `about` is what the file says about where it is from, and
    `facts` what the skin says about the body beside its sizes. Returns how many triangles it has at each distance."""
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
        label = f"{part.word or part.layer or 'gear'}_{k}"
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
        if part.fabrics is not None:
            # Each place has the number of its fabric, which a compressed picture would change.
            part.fabrics.save(to / f"{label}_fabrics.png")
            g.g["images"].append({"uri": f"{label}_fabrics.png"})
            g.g["textures"].append({"source": len(g.g["images"]) - 1})
            made["extras"]["fabrics"] = {"index": len(g.g["textures"]) - 1}
        elif part.fabric:
            made["extras"]["fabric"] = part.fabric
        if part.passes > 0:
            made["extensions"] = {"KHR_materials_transmission": {"transmissionFactor": part.passes}}
            g.g["extensionsUsed"] = list(dict.fromkeys([*g.g["extensionsUsed"], "KHR_materials_transmission"]))
        if part.metal_rough is not None:
            pbr["metallicRoughnessTexture"] = texture(part.metal_rough, f"{label}_metal", "bc7", False)
        if part.emissive is not None:
            made["emissiveTexture"] = texture(part.emissive, f"{label}_glow", "bc7", True)
        if part.glow is not None:
            most = max(1.0, *part.glow)
            made["emissiveFactor"] = [x / most for x in part.glow]
            if most > 1:
                made.setdefault("extensions", {})["KHR_materials_emissive_strength"] = {"emissiveStrength": most}
                g.g["extensionsUsed"] = list(dict.fromkeys([*g.g["extensionsUsed"], "KHR_materials_emissive_strength"]))
        if part.alpha != "OPAQUE":
            made |= {"alphaMode": part.alpha} | ({"alphaCutoff": float(part.cutoff)} if part.alpha == "MASK" else {})
        if part.alpha != "OPAQUE" or part.two_sided:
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
    g.g["skins"] = [{"joints": list(range(bones)), "inverseBindMatrices": g.floats(fitted.inverse.transpose(0, 2, 1).reshape(-1, 16), "MAT4"), "extras": {"size": fitted.size, "shifts": fitted.shifts.ravel().tolist(), "face": fitted.face} | (facts or {})}]
    g.g["nodes"].append({"name": name, "mesh": 0, "skin": 0, "extensions": {"MSFT_lod": {"ids": [bones + d for d in range(1, len(DETAILS))]}}})
    g.g["nodes"] += [{"name": f"{name}_{d}", "mesh": d, "skin": 0} for d in range(1, len(DETAILS))]
    g.g["scenes"], g.g["scene"] = [{"nodes": [0, bones]}], 0
    for clip in clips:
        clip.put(g, fitted)
    g.save(to / f"{name}.gltf")
    return [sum(g.g["accessors"][p["indices"]]["count"] // 3 for p in m["primitives"]) for m in g.g["meshes"]]
