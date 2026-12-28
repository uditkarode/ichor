# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.3.4", "scipy>=1.16.3"]
# ///
"""Lists what stands in the scenes of the bases and can be taken away by a place: lamp posts, trees, tables and so on.

Run it with: uv run tools/base_things.py
It reads the scenes in assets/honore and assets/bistro and writes script/bases/honore_things.ts and bistro_things.ts. Run it again
when a scene changes.
"""
import json
import math
import re
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ROOT = Path(__file__).resolve().parent.parent

# What the objects of honore are called in a place, by how their names in the file begin.
KINDS = [
    (r"bentwood_chair|chair_\d", "chair"), (r"table$", "table"), (r"stool_\d", "stool"), (r"plane_\d", "tree"), (r"bollard", "bollard"), (r"bench", "bench"),
    (r"poster_column", "column"), (r"kiosk", "kiosk"), (r"fountain", "fountain"), (r"advert_case", "advert"), (r"bin_bag", "bin_bag"), (r"bin$", "bin"),
    (r"road_sign|sign_post", "sign"), (r"cabinet", "cabinet"), (r"bike_stand", "bike_stand"), (r"bicycle|racing_bicycle|folding_bike", "bicycle"), (r"scooter", "scooter"),
    (r"moped", "moped"), (r"planter", "planter"), (r"car_", "car"), (r"van_", "van"), (r"bus$", "bus"), (r"crate_", "crate"), (r"box", "box"), (r"hand_truck", "hand_truck"),
]
# Objects of the file that have many things in one mesh, and what those are.
MERGED = {"square_lanterns": "lamp_post", "night_street": "lamp_post", "lanterns": "lamp_post", "signals": "signal"}
# Lights of parked cars are in one mesh for all of them.
CAR_LIGHTS = "night_cars"
# The same for the nodes of the bistro. What is below such a node belongs to the thing.
BISTRO = [
    (r"Paris_Bistro_(Interior_)?Chair_\d", "chair"), (r"paris_barstool", "stool"), (r"Paris_Table_\d|Paris_Bistro_Interior_Table", "table"), (r"Paris_Bollard|paris_streetPivot_", "bollard"),
    (r"paris_streetlight_\d", "lamp_post"), (r"Conifer_\d|Tree_Large", "tree"), (r"Barrier_\d", "barrier"), (r"Paris_Plant_Pot_\d|paris_flower_pot_01a", "planter"),
    (r"paris_trashcan", "bin"), (r"Vespa", "scooter"), (r"Menusign_Large", "sign"), (r"bux_hedge_(box|cylinder).*\d$", "hedge"), (r"paris_coat_rack_01a", "coat_rack"), (r"Bar_Trolley", "trolley"),
    (r"paris_electricbox_\d", "cabinet"),
]
# How much wider what stands on such a thing can be, and from where to where it is, from the top of the thing. A table has all
# that is there, and the others what is called so.
ON = {"table": (0.1, -0.03, 0.5, ""), "planter": (0.8, -0.4, 1.4, "bux_hedge_ball"), "barrier": (1.3, -0.95, 0.6, "Flower"), "lamp_post": (1.4, -2.8, 0.0, "lowers|Wicker")}
TYPES = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}


def bistro():
    """What stands in the bistro, whose nodes are turned and scaled by those above them."""
    g = json.loads((ROOT / "assets/bistro/bistro.gltf").read_text())
    nodes, above, places = g["nodes"], {}, {}
    for i, n in enumerate(nodes):
        above |= {c: i for c in n.get("children", [])}

    def place(i):
        if i not in places:
            n, m = nodes[i], np.eye(4)
            x, y, z, w = n.get("rotation", [0, 0, 0, 1])
            turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            m[:3, :3], m[:3, 3] = turn * np.array(n.get("scale", [1, 1, 1])), n.get("translation", [0, 0, 0])
            places[i] = place(above[i]) @ m if i in above else m
        return places[i]

    def corners(i):
        out = []
        for p in g["meshes"][nodes[i]["mesh"]]["primitives"]:
            a = g["accessors"][p["attributes"]["POSITION"]]
            ends = [a["min"], a["max"]]
            out += [(place(i) @ [ends[k & 1][0], ends[k >> 1 & 1][1], ends[k >> 2 & 1][2], 1])[:3] for k in range(8)]
        return np.array(out)

    def box_of(points, turn):
        c, s = math.cos(turn), math.sin(turn)
        u, v = points[:, 0] * c + points[:, 2] * s, points[:, 2] * c - points[:, 0] * s
        a, b = (u.min() + u.max()) / 2, (v.min() + v.max()) / 2
        return dict(x=a * c - b * s, z=a * s + b * c, wide=np.ptp(u), deep=np.ptp(v), low=points[:, 1].min(), high=points[:, 1].max(), turn=math.degrees(turn))

    # The engine calls an object by the node above its meshes.
    things, loose = [], []

    def walk(i, thing, path):
        n = nodes[i]
        path += "/" + n.get("name", "")
        if thing is None:
            kind = next((k for pattern, k in BISTRO if re.match(pattern, n.get("name", ""))), None)
            if kind:
                x = place(i)[:3, 0]
                thing = dict(kind=kind, turn=math.atan2(x[2], x[0]), points=[], objects=[])
                things.append(thing)
        if "mesh" in n:
            name = nodes[above[i]]["name"]
            if thing is None:
                loose.append((name, path, corners(i)))
            else:
                thing["points"].append(corners(i))
                thing["objects"] += [name] if name not in thing["objects"] else []
        for c in n.get("children", []):
            walk(c, thing, path)

    for i in range(len(nodes)):
        if i not in above:
            walk(i, None, "")
    out = []
    for t in things:
        if not t["points"]:
            continue
        b, objects = box_of(np.concatenate(t["points"]), t["turn"]), t["objects"]
        more = [b | {"object": o} for o in objects[1:]]
        if t["kind"] in ON:
            # What stands on it or hangs on it, by the names of the objects there.
            more_wide, low, high, called = ON[t["kind"]]
            on = b | {"wide": b["wide"] + more_wide, "deep": b["deep"] + more_wide, "low": b["high"] + low, "high": b["high"] + high}
            c, s = math.cos(t["turn"]), math.sin(t["turn"])
            names = set()
            for name, path, p in loose:
                if not re.search(called, path):
                    continue
                dx, dz = p[:, 0] - b["x"], p[:, 2] - b["z"]
                if np.abs(dx * c + dz * s).max() < on["wide"] / 2 and np.abs(dz * c - dx * s).max() < on["deep"] / 2 and on["low"] < p[:, 1].min() + 0.01 and p[:, 1].max() < on["high"]:
                    if called:
                        more.append(box_of(p, t["turn"]) | {"object": name})
                    else:
                        names.add(name)
            more += [on | {"object": o} for o in sorted(names)]
        out.append(b | {"kind": t["kind"], "object": objects[0], "with": more})
    return out


def honore():
    g = json.loads((ROOT / "assets/honore/honore.gltf").read_text())
    data = np.fromfile(ROOT / "assets/honore/honore.bin", dtype=np.uint8)

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        at, wide, t = v.get("byteOffset", 0) + a.get("byteOffset", 0), {"SCALAR": 1, "VEC3": 3}[a["type"]], np.dtype(TYPES[a["componentType"]])
        step = v.get("byteStride", 0) or wide * t.itemsize
        rows = np.lib.stride_tricks.as_strided(data[at:], (a["count"], step))[:, : wide * t.itemsize]
        return rows.copy().view(t).reshape(-1, wide)

    def box_of(node):
        """The middle, the size and the turn of an object, clockwise from above."""
        prims = [g["accessors"][p["attributes"]["POSITION"]] for p in g["meshes"][node["mesh"]]["primitives"]]
        low = np.min([p["min"] for p in prims], axis=0) * node.get("scale", [1, 1, 1])
        high = np.max([p["max"] for p in prims], axis=0) * node.get("scale", [1, 1, 1])
        t, r = node.get("translation", [0, 0, 0]), node.get("rotation", [0, 0, 0, 1])
        a = 2 * math.atan2(r[1], r[3])
        m = (low + high) / 2
        x = t[0] + m[0] * math.cos(a) + m[2] * math.sin(a)
        z = t[2] - m[0] * math.sin(a) + m[2] * math.cos(a)
        return dict(x=x, z=z, wide=high[0] - low[0], deep=high[2] - low[2], low=t[1] + low[1], high=t[1] + high[1], turn=-math.degrees(a))

    def pieces_of(name):
        """The boxes around the parts of a merged mesh that stand apart from each other."""
        node = next(n for n in g["nodes"] if n.get("name") == name)
        points, corners, first = [], [], 0
        for p in g["meshes"][node["mesh"]]["primitives"]:
            v = read(p["attributes"]["POSITION"])
            points.append(v)
            corners.append(read(p["indices"]).reshape(-1).astype(int) + first)
            first += len(v)
        v, k = np.concatenate(points), np.concatenate(corners).reshape(-1, 3)
        same = np.unique(np.round(v, 3), axis=0, return_inverse=True)[1].reshape(-1)
        t = same[k]
        joined = coo_matrix((np.ones(len(t) * 2), (np.r_[t[:, 0], t[:, 1]], np.r_[t[:, 1], t[:, 2]])), shape=(same.max() + 1,) * 2)
        count, label = connected_components(joined, directed=False)
        label = label[same]
        low, high = np.full((count, 3), 1e9), np.full((count, 3), -1e9)
        np.minimum.at(low, label, v)
        np.maximum.at(high, label, v)
        boxes, moved = [(a, b) for a, b in zip(low, high) if a[0] < 1e8], True
        while moved:
            moved, out = False, []
            for a, b in boxes:
                for i, (p, q) in enumerate(out):
                    if (a[[0, 2]] < q[[0, 2]] + 0.12).all() and (b[[0, 2]] > p[[0, 2]] - 0.12).all():
                        out[i], moved = (np.minimum(a, p), np.maximum(b, q)), True
                        break
                else:
                    out.append((a, b))
            boxes = out
        return [dict(x=(a[0] + b[0]) / 2, z=(a[2] + b[2]) / 2, wide=b[0] - a[0], deep=b[2] - a[2], low=a[1], high=b[1], turn=0.0) for a, b in boxes]

    things, small = [], []
    for n in g["nodes"]:
        if "mesh" not in n or re.match(r"butt|fallen|crumbs", n["name"]):
            continue
        kind = next((k for pattern, k in KINDS if re.match(pattern, n["name"])), None)
        b = box_of(n) | {"object": n["name"]}
        if kind == "tree":
            # Around its trunk, which is not below the middle of its crown.
            t = n.get("translation", [0, 0, 0])
            wide = 2 * (max(b["wide"], b["deep"]) + math.hypot(b["x"] - t[0], b["z"] - t[2]))
            b |= {"x": t[0], "z": t[2], "wide": wide, "deep": wide}
        if kind:
            things.append(b | {"kind": kind, "with": []})
        elif max(b["wide"], b["deep"]) < 1.6 and b["high"] < 1.4:
            small.append(b)
    heads = []
    for name, kind in MERGED.items():
        for b in pieces_of(name):
            b["object"] = name
            if b["low"] < 0.5 and b["high"] > 2:
                things.append(b | {"kind": kind, "with": []})
            elif b["low"] > 6 and max(b["wide"], b["deep"]) < 1:
                heads.append(b)
    # The heads of tall street lamps are in another mesh than their posts.
    for h in heads:
        near = [t for t in things if t["kind"] == "lamp_post" and math.hypot(t["x"] - h["x"], t["z"] - h["z"]) < 1.2]
        if near:
            near[0]["with"].append(h)

    def inside(t, b, more):
        a, dx, dz = math.radians(t["turn"]), b["x"] - t["x"], b["z"] - t["z"]
        return abs(dx * math.cos(a) + dz * math.sin(a)) <= t["wide"] / 2 + more and abs(dz * math.cos(a) - dx * math.sin(a)) <= t["deep"] / 2 + more

    # What lies on a table or hangs on a chair goes with it, and the grate around a tree goes with the tree.
    for b in small:
        kinds = ("table",) if b["low"] > 0.55 else ("tree",) if b["object"].startswith("tree_grate") else ("chair", "stool", "table")
        near = [t for t in things if t["kind"] in kinds and inside(t, b, 0.0 if b["low"] > 0.55 else 0.15)]
        if near:
            min(near, key=lambda t: math.hypot(t["x"] - b["x"], t["z"] - b["z"]))["with"].append(b)
    for t in things:
        if t["kind"] in ("car", "van", "bus"):
            t["with"].append(t | {"wide": t["wide"] + 0.2, "deep": t["deep"] + 0.2, "low": t["low"] - 0.05, "high": t["high"] + 0.1, "object": CAR_LIGHTS})
    return things


def write(name, things):
    out = ROOT / f"script/bases/{name}_things.ts"

    def row(b):
        return f'"{b["object"]}", {", ".join(f"{round(float(b[k]), 2) + 0:g}" for k in ("x", "z", "wide", "deep", "low", "high"))}, {round(b["turn"]) % 360}'

    things.sort(key=lambda t: (t["kind"], round(t["z"], 1), t["x"]))
    lines = "\n".join(f'  ["{t["kind"]}", {row(t)}{"".join(", [" + row(w) + "]" for w in t["with"])}],' for t in things)
    out.write_text(f"""import type {{ SceneThing }} from "../runtime/scenery.js"

/** What stands in assets/{name}/{name}.gltf by itself. tools/base_things.py writes this file. */
export const things: readonly SceneThing[] = [
{lines}
]
""")
    print(f"{len(things)} things in {out}")


write("honore", honore())
write("bistro", bistro())
