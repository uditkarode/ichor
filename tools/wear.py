"""Puts things of assets/props on the head of a figure, such as glasses or a hat. They hang on the bone of the head."""
import json
import pathlib

import numpy as np

import people

ROOT = people.ROOT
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


def dress(folder, name, figure, things):
    """Writes the figure `name`: a `figure` that wears `things`, each with the name of a prop, "eyes" or "top" for where it
    goes, how far it is moved from there, and colors for its materials."""
    source = next(p for p in (folder / figure, ROOT / "assets/people" / figure) if p.exists())
    g, data, read = load(source / f"{figure}.gltf")
    to = folder / name
    to.mkdir(parents=True, exist_ok=True)
    out = people.Gltf()
    out.g, out.data = g, bytearray(data)
    away = pathlib.PurePath("..") / figure if source.parent == folder else pathlib.PurePath("../../../people") / figure
    for x in g["images"]:
        x["uri"] = str(away / x["uri"])
    names = [n["name"] for n in g["nodes"]]
    rest = np.linalg.inv(read(g["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1))
    eyes = (rest[names.index("LEye"), :3, 3] + rest[names.index("REye"), :3, 3]) / 2
    head = next(p for p in g["meshes"][0]["primitives"] if g["materials"][p["material"]]["extras"]["layer"] == "head")
    skull = read(head["attributes"]["POSITION"])
    top = np.array([0.0, skull[:, 1].max(), np.mean([skull[skull[:, 1] > eyes[1]][:, 2].min(), skull[skull[:, 1] > eyes[1]][:, 2].max()])])
    for prop, where, move, paint in things:
        p, _, take = load(ROOT / "assets/props" / prop / f"{prop}.gltf")
        images = len(g["textures"])
        for x in p.get("textures", []):
            g["images"].append({"uri": f"../../../props/{prop}/" + p["images"][x["extensions"]["MSFT_texture_dds"]["source"]]["uri"]})
            g["textures"].append({"extensions": {"MSFT_texture_dds": {"source": len(g["images"]) - 1}}})
        first = len(g["materials"])
        for m in p["materials"]:
            pbr = m["pbrMetallicRoughness"]
            for holder, key in ((pbr, "baseColorTexture"), (pbr, "metallicRoughnessTexture"), (m, "normalTexture")):
                if key in holder:
                    holder[key]["index"] += images
            if paint:
                pbr["baseColorFactor"] = [*paint, 1.0]
            g["materials"].append(m)
        g["extensionsUsed"] = sorted({*g["extensionsUsed"], *p.get("extensionsUsed", [])})
        # Props face -z, and figures at rest face z.
        turn = np.diag([-1.0, 1.0, -1.0])
        at = (eyes if where == "eyes" else top) + move
        parts = []
        for q in p["meshes"][0]["primitives"]:
            a = {k: take(i).astype(np.float64) for k, i in q["attributes"].items()}
            pos = a["POSITION"] @ turn + at
            count = len(pos)
            bone = np.zeros((count, 4), np.uint16)
            bone[:, 0] = names.index("Head")
            parts.append({
                "attributes": {
                    "POSITION": out.floats(pos, "VEC3", {"min": pos.min(0).tolist(), "max": pos.max(0).tolist()}),
                    "NORMAL": out.floats(a["NORMAL"] @ turn, "VEC3"),
                    "TANGENT": out.floats(np.concatenate([a["TANGENT"][:, :3] @ turn, a["TANGENT"][:, 3:]], 1), "VEC4"),
                    "TEXCOORD_0": out.floats(a["TEXCOORD_0"], "VEC2"),
                    "JOINTS_0": out.add(bone, "VEC4", 5123),
                    "WEIGHTS_0": out.floats(np.tile([1.0, 0, 0, 0], (count, 1)), "VEC4"),
                },
                "indices": out.add(take(q["indices"]).astype(np.uint32).ravel(), "SCALAR", 5125),
                "material": q["material"] + first,
            })
        for mesh in g["meshes"]:
            mesh["primitives"] += json.loads(json.dumps(parts))
    out.save(to / f"{name}.gltf")
