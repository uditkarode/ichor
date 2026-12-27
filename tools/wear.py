"""Changes what a figure wears: glasses and hats out of assets/props, sleeves, and a hood."""
import json
import pathlib

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.interpolate import PchipInterpolator

from pack import Gltf, tangents, to_dds
from shapes import Bag

ROOT = pathlib.Path(__file__).resolve().parent.parent
KINDS = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}
SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load(path):
    g = json.loads(path.read_text())
    data = path.with_suffix(".bin").read_bytes()

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        n = SIZES[a["type"]]
        return np.frombuffer(data, KINDS[a["componentType"]], a["count"] * n, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, n)

    return g, data, read


def sleeves(g, read, source, to, names):
    """Paints the bare arms of a figure as cloth of the color of its chest, and says that they are no skin."""
    body = next(p for p in g["meshes"][2]["primitives"] if g["materials"][p["material"]]["extras"]["layer"] == "body")
    uv, joints, weights = (read(body["attributes"][k]) for k in ("TEXCOORD_0", "JOINTS_0", "WEIGHTS_0"))
    arm = np.array([n.endswith(("Forearm", "UpperArm", "Clavicle")) for n in names])
    chest = np.array([n in ("Spine1", "Spine2") for n in names])
    tris = read(body["indices"]).reshape(-1, 3)
    made = g["materials"][body["material"]]
    color, gloss = made["pbrMetallicRoughness"]["baseColorTexture"]["index"], made["extras"]["gloss"]["index"]
    color, gloss = (g["textures"][i]["extensions"]["MSFT_texture_dds"]["source"] for i in (color, gloss))
    pictures = [Image.open(source / pathlib.PurePath(g["images"][i]["uri"]).name).convert("RGB") for i in (color, gloss)]
    size = pictures[0].width

    def region(bones):
        drawn = Image.new("L", (size, size), 0)
        pen = ImageDraw.Draw(drawn)
        much = (weights * bones[joints]).sum(1)
        for f in tris:
            if (much[f] > 0.5).all():
                pen.polygon([tuple(uv[c] * size) for c in f], fill=255, outline=255)
        return ndimage.grey_dilation(np.asarray(drawn), 5) > 0

    a, x = (np.asarray(p).copy() for p in pictures)
    where, cloth = region(arm), region(chest) & (x[..., 1] < 60)
    rng = np.random.default_rng(1)
    a[where] = np.clip(np.median(a[cloth], axis=0) + rng.normal(0, 5, (where.sum(), 1)), 0, 255)
    x[where] = np.median(x[cloth], axis=0)
    x[where, 1] = 0
    for i, picture, kind in ((color, a, "bc7"), (gloss, x, "bc5")):
        name = f"sleeves_{kind}.dds"
        to_dds(Image.fromarray(picture), to / name, kind, kind == "bc7")
        g["images"][i]["uri"] = name


def hood(neck, skin):
    """A hood that lies on someone's back and shoulders, as points around the neck and from the collar outwards. `skin` is
    the surface that it lies on."""
    around, out = np.meshgrid(np.linspace(-2.3, 2.3, 90), np.linspace(0, 1, 40))
    behind = np.clip(np.cos(around * 0.66), 0, 1)
    hang = np.clip((out - 0.28) / 0.64, 0, 1)
    under = np.clip((out - 0.92) / 0.08, 0, 1)
    h = -0.035 + 0.028 * np.sin(np.pi * np.clip(out / 0.56, 0, 1)) - (0.02 + 0.27 * behind ** 2.0) * hang ** 1.1
    p = skin - neck
    p = p[(np.abs(p[:, 0]) < 0.24) & (np.abs(p[:, 1]) < 0.32)]
    length = np.hypot(p[:, 0], p[:, 2])
    r = np.zeros_like(h)
    for i, (a, y) in enumerate(zip(around.ravel(), h.ravel())):
        near = (np.abs(p[:, 1] - y) < 0.03) & ((p[:, 0] * np.sin(a) - p[:, 2] * np.cos(a)) > 0.96 * length)
        r.flat[i] = min(length[near].max(initial=0.07), 0.19)
    r = ndimage.gaussian_filter(r, (2.5, 4), mode="nearest")
    bag = 0.010 + 0.030 * behind * np.sin(np.pi * np.clip(hang, 0, 1)) ** 0.7 + 0.010 * np.sin(np.pi * np.clip(out / 0.4, 0, 1))
    lump = 0.007 * np.sin(4.1 * around + 5 * out) * np.sin(np.pi * out) + 0.005 * np.sin(9 * around - 8 * out + 1) * out + 0.006 * np.sin(80 * h + 2 * np.cos(2 * around)) * hang
    r = r + bag + lump - 0.05 * under
    return neck + np.stack([np.sin(around) * r, h, -np.cos(around) * r], 2)


def shades(eyes):
    """Dark glasses that bend around the face, as points from ear to ear and from the bottom up."""
    line = np.array([(-0.079, -0.090), (-0.077, -0.040), (-0.072, 0.004), (-0.058, 0.026), (-0.030, 0.036), (0.0, 0.037)])
    line = np.concatenate([line, line[-2::-1] * (-1, 1)])
    at = np.linspace(0, 1, len(line))
    s = np.linspace(0, 1, 81)
    x, z = (PchipInterpolator(at, line[:, k])(s) for k in (0, 1))
    front = np.clip((0.068 - np.abs(x)) / 0.012, 0, 1)
    bridge = np.exp(-((x / 0.009) ** 2))
    low, high = -0.004 - 0.022 * front * (1 - 0.75 * bridge), 0.006 + 0.012 * front
    v = np.linspace(0, 1, 7)[:, None]
    y = low + (high - low) * v
    return eyes + np.stack([np.broadcast_to(x, y.shape), y, z + 0.004 * np.sin(np.pi * v)], 2)


def dress(folder, name, figure, props=(), long_sleeves=False, hood_color=None, hood_knit=None, dark_glasses=False):
    """Writes the figure `name`: a `figure` that wears `props`, each with the name of a prop, "eyes" or "top" for where it
    goes, how far it is moved from there, its size, and a color or None. `hood_knit` is a picture of normals and its width in
    meters."""
    source = next(p for p in (folder / figure, ROOT / "assets/people" / figure) if p.exists())
    g, data, read = load(source / f"{figure}.gltf")
    to = folder / name
    to.mkdir(parents=True, exist_ok=True)
    out = Gltf("tools/wear.py")
    out.g, out.data = g, bytearray(data)
    names = [n["name"] for n in g["nodes"]]
    away = pathlib.PurePath("..") / figure if source.parent == folder else pathlib.PurePath("../../../people") / figure
    for x in g["images"]:
        x["uri"] = str(away / x["uri"])
    if long_sleeves:
        sleeves(g, read, source, to, names)
    rest = np.linalg.inv(read(g["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1))

    def hang(bone, material, pos, nor, tangent, uv, tris):
        """Adds a piece that moves with one bone."""
        joints = np.zeros((len(pos), 4), np.uint16)
        joints[:, 0] = names.index(bone)
        part = {
            "attributes": {
                "POSITION": out.floats(pos, "VEC3", {"min": pos.min(0).tolist(), "max": pos.max(0).tolist()}),
                "NORMAL": out.floats(nor, "VEC3"),
                "TANGENT": out.floats(tangent, "VEC4"),
                "TEXCOORD_0": out.floats(uv, "VEC2"),
                "JOINTS_0": out.add(joints, "VEC4", 5123),
                "WEIGHTS_0": out.floats(np.tile([1.0, 0, 0, 0], (len(pos), 1)), "VEC4"),
            },
            "indices": out.add(tris.astype(np.uint32).ravel(), "SCALAR", 5125),
            "material": material,
        }
        for mesh in g["meshes"]:
            mesh["primitives"].append(part)

    eyes = (rest[names.index("LEye"), :3, 3] + rest[names.index("REye"), :3, 3]) / 2
    head = next(p for p in g["meshes"][0]["primitives"] if g["materials"][p["material"]]["extras"]["layer"] == "head")
    clothes = [p for p in g["meshes"][0]["primitives"] if g["materials"][p["material"]].get("extras", {}).get("layer") == "body"]
    skull = read(head["attributes"]["POSITION"])
    skull = skull[skull[:, 1] > eyes[1]]
    top = np.array([0.0, skull[:, 1].max(), (skull[:, 2].min() + skull[:, 2].max()) / 2])
    # Props face -z, and figures at rest face z.
    turn = np.diag([-1.0, 1.0, -1.0])
    for prop, where, move, size, paint in props:
        p, _, take = load(ROOT / "assets/props" / prop / f"{prop}.gltf")
        images, first = len(g["textures"]), len(g["materials"])
        for x in p.get("textures", []):
            g["images"].append({"uri": f"../../../props/{prop}/" + p["images"][x["extensions"]["MSFT_texture_dds"]["source"]]["uri"]})
            g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(g["images"]) - 1}}})
        for m in p["materials"]:
            pbr = m["pbrMetallicRoughness"]
            for holder, key in ((pbr, "baseColorTexture"), (pbr, "metallicRoughnessTexture"), (m, "normalTexture")):
                if key in holder:
                    holder[key]["index"] += images
            if paint:
                pbr["baseColorFactor"] = [*paint, 1.0]
            g["materials"].append(m)
        g["extensionsUsed"] = sorted({*g["extensionsUsed"], *p.get("extensionsUsed", [])})
        for q in p["meshes"][0]["primitives"]:
            a = {k: take(i).astype(np.float64) for k, i in q["attributes"].items()}
            hang("Head", q["material"] + first, a["POSITION"] * size @ turn + (eyes if where == "eyes" else top) + move, a["NORMAL"] @ turn, np.concatenate([a["TANGENT"][:, :3] @ turn, a["TANGENT"][:, 3:]], 1), a["TEXCOORD_0"], take(q["indices"]))
    for name_, bone, points, color, rough in (("hood", "Spine2", hood(rest[names.index("Neck"), :3, 3], np.concatenate([read(p["attributes"]["POSITION"]) for p in clothes])), hood_color, 0.95), ("shades", "Head", shades(eyes), (0.006, 0.008, 0.016) if dark_glasses else None, 0.06)):
        if color:
            g["materials"].append({"name": name_, "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [*color, 1.0], "metallicFactor": 0.0, "roughnessFactor": rough}})
            bag = Bag()
            bag.sheet(name_, points)
            pos, nor, uv, tris = bag.merged()[name_]
            if name_ == "hood" and hood_knit:
                g["images"].append({"uri": hood_knit[0]})
                g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(g["images"]) - 1}}})
                g["materials"][-1]["normalTexture"] = {"index": len(g["textures"]) - 1}
                uv = uv / hood_knit[1]
            hang(bone, len(g["materials"]) - 1, pos, nor, tangents(pos, nor, uv, tris), uv, tris)
    out.save(to / f"{name}.gltf")
