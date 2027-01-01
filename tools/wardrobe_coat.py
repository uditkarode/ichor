# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "numpy", "pillow"]
# ///
"""Build the wearer for games/wardrobe_coat from the local Rocketbox rig and Still scan.

Run with uv run tools/wardrobe_coat.py. Only the head, hair and boots come from the
scan. The three garments are cut and sewn at runtime against the closed body.
"""
from pathlib import Path

import numpy as np

from pack import Gltf, load_gltf, put

ROOT = Path(__file__).resolve().parents[1]
RIG = "Female_Adult_17"
PEOPLE = ROOT / "assets/people"
SCAN = ROOT / "games/still/assets/gray_coat.glb"
OUT = ROOT / "games/wardrobe_coat/assets/figures/reader"
SCALE = .97


def relax(x, edges, moving, steps, weight):
    """Smooth welded vertices while keeping the ends of the selected region fixed."""
    i, j = edges[moving[edges[:, 0]]].T
    count = np.bincount(i, minlength=len(x))
    for _ in range(steps):
        mean = np.column_stack([np.bincount(i, a[j], minlength=len(x))[moving] for a in x.T])
        x[moving] += weight(x[moving]) * (mean / count[moving, None] - x[moving])


def shape(x, edges):
    """Remove the raised collar, blouse and waistband of the original rig. Distances in meters."""
    relax(x, edges, np.ones(len(x), bool), 7, lambda p: np.clip((.49 - abs(p[:, :1])) / .1, 0, .4))
    width, y, depth = x.T
    # Taper the pant legs around each shin and ankle.
    taper = np.interp(y, [0, .08, .145, .21, .33, .4, .525, .64, 1], [1, .9, .8, .88, 1.02, 1.01, .92, .94, 1])
    cx = np.sign(width) * np.interp(y, [.1, .25, .4, .52, .75], [.118, .101, .098, .103, .09])
    cz = np.interp(y, [.05, .15, .35, .52, .75], [-.044, -.062, -.064, -.023, -.012])
    width[:] = cx + (width - cx) * taper
    depth[:] = cz + (depth - cz) * taper
    neck = .14 - abs(width)
    depth -= np.clip(1.52 - abs(1.41 - y) * 15, 0, 1) * np.clip(neck * 16, 0, 1) * np.maximum(depth + .024, 0) * .52
    depth -= np.clip((y - 1.3) / .12, 0, 1) * np.clip(neck * 8, 0, 1) * np.minimum(depth + .102, 0) * .36

    # Flatten the rolled waistband before projecting it onto smooth hip sections.
    belt = (y > .836) & (y < 1) & (abs(width) < .23)
    relax(x, edges, belt, 85, lambda p: .65)
    amount = np.interp(y, [.8, .89, 1.01, 1.11], [0, 1, 1, 0]) * (abs(width) < .22)
    rx = np.interp(y, [.81, .895, .95, 1, 1.06, 1.12], [.166, .159, .15, .139, .123, .109])
    rz = np.interp(y, [.81, .905, .95, 1, 1.06, 1.12], [.108, .113, .11, .107, .098, .088])
    radius = np.hypot(width / rx, (depth + .017) / rz)
    ratio = 1 + amount * (1 / np.maximum(.1, radius) - 1)
    width *= ratio
    depth[:] = (depth + .017) * ratio - .017
    return belt


def primitive(out, a, faces, material=None):
    attrs = {}
    for key, values in a.items():
        if key == "JOINTS_0":
            attrs[key] = out.add(values.astype(np.uint16), "VEC4", 5123)
        else:
            bounds = {"min": values.min(0).tolist(), "max": values.max(0).tolist()} if key == "POSITION" else None
            attrs[key] = out.floats(values, f"VEC{values.shape[1]}", bounds)
    p = {"attributes": attrs, "indices": out.add(faces.ravel().astype(np.uint32), "SCALAR", 5125)}
    if material is None:
        out.g["meshes"][-1]["primitives"].append(p)
    else:
        p["material"] = len(out.g["materials"])
        out.g["materials"].append(material)
        for mesh in out.g["meshes"][:-1]:
            mesh["primitives"].append(p)


def body(out, source, read, bone, head):
    a = {k: read(v) for k, v in source["attributes"].items()}
    triangles = read(source["indices"]).reshape(-1, 3)
    # Weld the texture seams. The one open ring at the neck gets a cap for collisions.
    x, first, index = np.unique(a["POSITION"].round(5), axis=0, return_index=True, return_inverse=True)
    faces = index[triangles]
    edges = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    _, which, counts = np.unique(np.sort(edges, axis=1), axis=0, return_index=True, return_counts=True)
    rim = edges[which[counts == 1]]
    if not len(rim) or x[rim, 1].min() < 1.3 or counts.max() > 2:
        raise ValueError("Expected a single body with an open neckline")
    belt = shape(x, edges)
    joints, weights = a["JOINTS_0"][first], a["WEIGHTS_0"][first]
    # Blend each thigh into the pelvis across the flattened waistband.
    joints[belt] = [bone[k] for k in ("hips", "leftUpperLeg", "rightUpperLeg", "spine")]
    x *= SCALE
    y = x[belt, 1] / SCALE
    thigh = np.clip((.977 - y) / .21, 0, 1)
    left = np.clip((x[belt, 0] + .046) / .092, 0, 1)
    spine = np.clip((y - .91) * 3.7, 0, 1)
    weights[belt] = np.column_stack([1 - thigh - spine, thigh * left, thigh * (1 - left), spine])
    solid = {
        "POSITION": np.vstack([x, head + [0, .104, 0]]).astype(np.float32),
        "JOINTS_0": np.vstack([joints, [bone["head"], 0, 0, 0]]),
        "WEIGHTS_0": np.vstack([weights, [1, 0, 0, 0]]),
    }
    cap = np.column_stack([rim[:, ::-1], np.full(len(rim), len(x))])
    primitive(out, solid, np.vstack([faces, cap]))

    # The rendered surface stops inside the boots. Keep the full feet in the solid.
    points = x[faces]
    normals = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    normal = np.zeros_like(x)
    for corner in faces.T:
        np.add.at(normal, corner, normals)
    normal /= np.maximum(1e-8, np.linalg.norm(normal, axis=1, keepdims=True))
    a.update(POSITION=x[index], NORMAL=normal[index], JOINTS_0=joints[index], WEIGHTS_0=weights[index])
    skin = {"name": "reader_skin", "extras": {"layer": "skin"}, "doubleSided": True,
            "pbrMetallicRoughness": {"baseColorFactor": [.47, .275, .203, 1], "metallicFactor": 0, "roughnessFactor": .57}}
    primitive(out, a, triangles[(points[:, :, 1] > .14).all(1)], skin)


def boots(a, bone):
    x, joints, weights = a["POSITION"], a["JOINTS_0"], a["WEIGHTS_0"]
    # Recenter each foot in the bind pose. The tongues follow the shins.
    right = x[:, 0] < -.047
    shin = np.clip((x[:, 1] - .07) / .09, 0, 1)
    x[:, 0] += np.where(right, -.020, .111) + np.where(right, .006, -.006) * shin
    x[:, 2] += .062 + .006 * shin
    joints[:, 0] = np.where(right, bone["rightFoot"], bone["leftFoot"])
    joints[:, 1] = np.where(right, bone["rightLowerLeg"], bone["leftLowerLeg"])
    weights[:, 0], weights[:, 1] = 1 - shin, shin


def portrait(a, bone, head):
    x, joints, weights = a["POSITION"], a["JOINTS_0"], a["WEIGHTS_0"]
    y = x[:, 1].copy()
    x += [.034, .018, .029]
    # Lay the long locks over the coat collar. Let their ends follow the shoulders.
    depth = np.maximum(-x[:, 2], abs(x[:, 0] - .033) - .057)
    hair = np.clip((depth - .04) / .064, 0, 1) * np.clip((1.485 - x[:, 1]) / .083, 0, 1)
    x[:, 0] += hair * (-.034 - .11 * (x[:, 0] - .033))
    back = np.interp(x[:, 1], [1.2, 1.28, 1.35, 1.4, 1.43, 1.49], [-.085, -.159, -.176, -.184, -.164, -.124])
    x[:, 2] += hair * (np.minimum(0, back + .14 * x[:, 0] - x[:, 2]) * .935 - .009)
    x[:, 2] += np.clip((1.31 - x[:, 1]) / .099, 0, 1) * np.clip((-x[:, 2] - .14) * 13, 0, 1) * .025

    # Undo the tilt already supplied by the texting animation.
    pitch, yaw = np.radians([-11.5, 12])
    sx, sy = np.sin([pitch, yaw])
    cx, cy = np.cos([pitch, yaw])
    turn = np.array([[cy, sy * sx, sy * cx], [0, cx, -sx], [-sy, cy * sx, cy * cx]])
    blend = (np.clip((x[:, 1] - 1.29) / .16, 0, 1) * (1 - hair * .70))[:, None]
    x += ((x - head) @ (turn.T - np.eye(3))) * blend
    for vector in (a["NORMAL"], a["TANGENT"][:, :3]):
        vector += (vector @ (turn.T - np.eye(3))) * blend
        vector /= np.maximum(1e-8, np.linalg.norm(vector, axis=1, keepdims=True))
    joints[:, :2] = [bone["head"], bone["upperChest"]]
    weights[:, 0] = np.clip((y - 1.33) / .14, 0, 1) * (1 - hair * .73)
    weights[:, 1] = 1 - weights[:, 0]


def accessories(out, bone, head):
    scan, data, read = load_gltf(SCAN)
    for p, layer in zip(scan["meshes"][0]["primitives"], ("head", "thing", "strands")):
        faces = read(p["indices"]).reshape(-1, 3)
        x = read(p["attributes"]["POSITION"])
        # The head material also contains the phone hand. The boots share the coat material.
        if layer == "thing":
            right = x[faces, 0] > .047
            keep = (x[faces, 1].min(1) < .183) & (right.all(1) | ~right.any(1))
        else:
            keep = x[faces, 1].min(1) > 1.187
        used, indices = np.unique(faces[keep], return_inverse=True)
        a = {k: read(v)[used] for k, v in p["attributes"].items()}
        for key in ("POSITION", "NORMAL", "TANGENT"):
            a[key][:, [0, 2]] *= -1
        a["JOINTS_0"] = np.zeros((len(used), 4), np.uint16)
        a["WEIGHTS_0"] = np.zeros((len(used), 4), np.float32)
        if layer == "thing":
            boots(a, bone)
        else:
            portrait(a, bone, head)

        material = scan["materials"][p["material"]]
        extras = material["extras"]
        extras["layer"] = layer
        for tex in (material.get("normalTexture"), material["pbrMetallicRoughness"]["baseColorTexture"],
                    extras.get("gloss"), extras.get("strands")):
            if tex is None:
                continue
            source = scan["textures"][tex["index"]]["source"]
            image = scan["images"][source]
            view = scan["bufferViews"][image["bufferView"]]
            start = view.get("byteOffset", 0)
            path = OUT / (str(source) + (".png" if image["mimeType"] == "image/png" else ".jpg"))
            put(path, data[start:start + view["byteLength"]])
            tex["index"] = len(out.g["textures"])
            out.g["textures"].append({"source": len(out.g["images"])})
            out.g["images"].append({"uri": path.name})
        primitive(out, a, indices, material)


def main():
    path = PEOPLE / RIG / f"{RIG}.gltf"
    if not path.exists():
        raise SystemExit(f"First run uv run tools/people.py {RIG}")
    if not SCAN.exists():
        raise SystemExit("First run games/still/fetch.sh")
    OUT.mkdir(exist_ok=True, parents=True)
    rig, _, read = load_gltf(path)
    out = Gltf("tools/wardrobe_coat.py")
    g = out.g
    g["asset"]["extras"] = {
        "about": "Reader with a retargeted head, hair and boots",
        "source": "https://huggingface.co/datasets/digitalrealitylab/HSRD-100 HSR0028-Body-010, Digital Reality Lab, 2025",
        "license": "CC BY 4.0 https://creativecommons.org/licenses/by/4.0/",
        "rig": (rig["asset"].get("extras", {}).get("source") or RIG) + " (MIT, see LICENSE.md)",
    }
    if (PEOPLE / "LICENSE.md").is_file():
        put(OUT / "LICENSE.md", (PEOPLE / "LICENSE.md").read_bytes())
    g.update({k: rig[k] for k in ("nodes", "skins", "scenes", "scene")})
    g.update(extensionsUsed=["MSFT_lod"], materials=[], images=[], textures=[])
    g["meshes"] = [{"primitives": []} for _ in range(len(rig["meshes"]) + 1)]
    g["scenes"][g["scene"]]["nodes"].append(len(g["nodes"]))
    g["nodes"].append({"name": "reader solid", "mesh": len(rig["meshes"]), "skin": 0, "extras": {"solid": "cloth"}})
    skin = g["skins"][0]
    extras = skin["extras"]
    names = [g["nodes"][i]["name"] for i in skin["joints"]]
    bone = {k: names.index(v) for k, v in extras["bones"].items()}
    extras.update(size=SCALE, shifts=[0.] * (3 * len(names)))
    for k in ("height", "eyes", "ball"):
        extras[k] *= SCALE
    for node in g["nodes"]:
        if "translation" in node:
            node["translation"] = [v * SCALE for v in node["translation"]]
        if "name" in node:
            node["name"] = node["name"].replace(RIG, "reader")
    inverse = read(skin["inverseBindMatrices"]).copy()
    inverse[:, 12:15] *= SCALE
    skin["inverseBindMatrices"] = out.floats(inverse, "MAT4")
    head = np.linalg.inv(inverse[bone["head"]].reshape(4, 4).T)[:3, 3]
    body(out, rig["meshes"][0]["primitives"][0], read, bone, head)
    accessories(out, bone, head)
    out.save(OUT / "reader.gltf")


if __name__ == "__main__":
    main()
