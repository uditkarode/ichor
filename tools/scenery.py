# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "pillow"]
# ///
"""Writes into the scene of someone else what is in it: what the wind moves and what holds it, which lamps and windows shine, where one sits.

Run it with: uv run tools/scenery.py LIST FILE.gltf
A list is one of tools/labels/*.json, such as bistro or alley. The first run keeps the file as it was beside it, as as_loaded.gltf, and later
ones begin with that one, so it can run again after a list has changed. What it adds goes into scenery.bin. The fields of nodes and materials
are those that pkg/scene/told.blood reads. A list has some of:
  facts      the list of tools/facts.py that says what the materials are
  meters     how many meters one unit is in the nodes that the list names. All that the list says is in meters, along the axes of the node
  scene      what goes into the extras of the scene, start in the axes and the units of the file
  materials  for names of materials what goes into their extras. glow: the light that it gives off, as in tools/facts.py. stones: where its single stones are, a list in
             tools/labels/stones, of which tools/stones.py makes a map beside the file
  groups     for new names the nodes that are one thing: a new node with the axes of what they are in gets them, for others to name
  nodes      for names of nodes what goes into theirs. # stands for any number, and count says how many nodes that has to find. below: for
             names of materials what goes into the nodes with them that are below. up: "z" where the z of the nodes goes up. Their axes
             are turned first so that y does, as a seat needs it, and all else that is said about them is along the turned ones
  tables     for names of tables the chairs at each
  leaves     plants. of: the materials of the leaves, each with the size in meters of cubes in which all parts are one leaf or flower, or 0
             where the parts of a leaf are connected. held_by: the materials of what holds them, "middle" where they grow out of the
             middle of the plant, or "foot" where each blade stands on the ground. core: larger pieces than this are the inside of a
             hedge, which stays
  hems       cloth that hangs down from the edges of an awning. first: the number of the first triangle of each such piece. along: which way
             the edges run that hold them, with their free side to the left seen from above
  lit        curtains with a lamp behind them: for dim, some and bright the numbers of the first triangles of the pieces
  lamps      glass that shines in place of the bulbs behind it, which go. outer: panes behind other panes go too
  rests      ground that hovers a little above other ground, and is let down onto it, with sides below its open edges
Parts and fields that are not among these are refused, and so is a name that is there twice.
"""
import json
import os
import re
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import facts  # noqa: E402
import settle  # noqa: E402
import stones  # noqa: E402
from settle import joined  # noqa: E402

HERE = Path(__file__).resolve().parent
MADE_BY = "ichor tools/scenery.py"
KINDS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
# What a run writes into nodes, and takes out of a file that has it already.
OURS = {"wind", "seat", "table", "loose", "kg", "made_of", "lit", "solid", "hidden", "alive", "swings"}

PARTS = ("facts", "meters", "scene", "materials", "groups", "nodes", "tables", "leaves", "hems", "lit", "lamps", "rests")
# How much light the room behind a curtain has.
LEVELS = ("dim", "some", "bright")
# What leaves can grow on where no material does it.
HOLDS = ("middle", "foot")
# The fields that the rules of a part need, and those that they can have as well.
RULES = {
    "leaves": (("of", "held_by"), ("count", "core")), "hems": (("of", "first", "along"), ("count",)), "lit": (("of",), LEVELS),
    "lamps": (("nodes", "glass", "bulb", "material"), ("outer",)), "rests": (("nodes", "of"), ()),
}
# What pkg/scene/gltf.blood reads out of the extras of a scene, of a material, where pictures are left to the tools that make them, and of a node.
OF_SCENE = ("settings", "start", "props", "outside")
OF_MATERIAL = ("is", "like", "layer", "shines", "around", "dust", "gray", "finished", "relief", "solid", "fabric", "threads", "bolt", "vertex_colors", "scanned", "grip", "drink")
OF_NODE = ("is", "on", "wind", "alive", "seat", "table", "wheel", "loose", "kg", "made_of", "solid", "hidden", "vessel", "lit", "person", "clip", "time", "pace", "sits", "chair", "dye", "keeps", "hair", "walk", "way")
INSIDE = {"wind": ("moves", "root", "axis", "reach", "stiff"), "seat": ("at", "heading", "height", "table"), "alive": ("hips", "neck")}


def once(pairs):
    """An object of a list, whose names are all different."""
    names = [k for k, _ in pairs]
    if twice := sorted({k for k in names if names.count(k) > 1}):
        raise ValueError(f"{', '.join(twice)} is there twice in one place")
    return dict(pairs)


def line_of(text, way):
    """The line of a value in the text of a JSON file. `way` has the names, and the numbers in arrays, that lead to it."""
    value, at, line = json.JSONDecoder().raw_decode, re.compile(r"\s*").match(text).end(), 0
    after = lambda at: re.compile(r"[\s,:]*").match(text, at).end()
    for step in way:
        at, number = after(at + 1), 0
        while True:
            line, name = at, number
            if isinstance(step, str):
                name, end = value(text, at)
                at = after(end)
            if name == step:
                break
            at, number = after(value(text, at)[1]), number + 1
    return text.count("\n", 0, line) + 1


def check(text, file):
    """What a list says, if this tool or the engine reads all of its parts and fields."""
    try:
        label = json.loads(text, object_pairs_hook=once)
    except ValueError as e:
        sys.exit(f"{file}: {e}")

    def only(said, needs, can, *way):
        what = " of ".join(f'"{x}"' for x in reversed(way) if isinstance(x, str)) or "the list"
        for k in said:
            if k not in needs and k not in can:
                sys.exit(f'{file}:{line_of(text, (*way, k))}: {what} has "{k}", which nothing reads. It can have {", ".join((*needs, *can))}')
        if missing := [k for k in needs if k not in said]:
            sys.exit(f"{file}:{line_of(text, way)}: {what} does not say {', '.join(missing)}")

    def node(said, more, *way):
        only(said, (), (*more, *OF_NODE), *way)
        for k in [k for k in INSIDE if k in said]:
            only(said[k], (), INSIDE[k], *way, k)

    only(label, (), PARTS)
    only(label.get("scene", {}), (), OF_SCENE, "scene")
    for name, x in label.get("materials", {}).items():
        only(x, (), ("glow", "stones", *OF_MATERIAL), "materials", name)
    for name, x in label.get("nodes", {}).items():
        node(x, ("count", "below", "up"), "nodes", name)
        if x.get("up", "z") != "z":
            sys.exit(f'{file}:{line_of(text, ("nodes", name, "up"))}: "{name}" of "nodes" has "up" {json.dumps(x["up"])}. It can be "z", and is left out where y goes up')
        for material, y in x.get("below", {}).items():
            node(y, (), "nodes", name, "below", material)
    for part in ("leaves", "hems", "lit"):
        for name, rule in label.get(part, {}).items():
            only(rule, *RULES[part], part, name)
            if part == "leaves" and isinstance(rule["held_by"], str) and rule["held_by"] not in HOLDS:
                sys.exit(f'{file}:{line_of(text, (part, name, "held_by"))}: "{name}" is held by "{rule["held_by"]}". That can be {", ".join(HOLDS)}, or a list of materials')
            if part == "lit" and not any(k in rule for k in LEVELS):
                sys.exit(f'{file}:{line_of(text, (part, name))}: "{name}" of "lit" does not say which of its curtains are {", ".join(LEVELS)}')
    for i, rule in enumerate(label.get("lamps", [])):
        only(rule, *RULES["lamps"], "lamps", i)
        only(rule["material"].get("extras", {}), (), OF_MATERIAL, "lamps", i, "material", "extras")
    if "rests" in label:
        only(label["rests"], *RULES["rests"], "rests")
    return label


class Scene:
    """A glTF file with its buffers, and with a new one for what is added."""

    def __init__(self, path, meters):
        self.path, self.meters = path, meters
        self.g = json.loads(path.read_text())
        self.buffers = [np.memmap(path.parent / b["uri"], np.uint8, "r") for b in self.g["buffers"]]
        self.new = bytearray()
        self.parent = {c: i for i, n in enumerate(self.g["nodes"]) for c in n.get("children", [])}
        self.names = {}
        for i, n in enumerate(self.g["nodes"]):
            self.names.setdefault(n.get("name", ""), []).append(i)

    def read(self, accessor):
        a = self.g["accessors"][accessor]
        v = self.g["bufferViews"][a["bufferView"]]
        kind, wide = np.dtype(KINDS[a["componentType"]]), WIDE[a["type"]]
        step = v.get("byteStride", kind.itemsize * wide)
        at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        raw = self.buffers[v["buffer"]][at:at + step * (a["count"] - 1) + kind.itemsize * wide]
        rows = np.lib.stride_tricks.as_strided(raw, (a["count"], kind.itemsize * wide), (step, 1))
        return np.frombuffer(rows.tobytes(), kind).reshape(a["count"], wide)

    def write(self, values):
        """Adds an accessor with rows of numbers and returns its number."""
        values = np.asarray(values)
        kind = np.uint32 if values.dtype.kind in "iu" else np.float32
        values = values.astype(kind)
        rows = values.reshape(len(values), -1)
        at = len(self.new)
        self.new += values.tobytes()
        self.g["bufferViews"].append({"buffer": len(self.buffers), "byteOffset": at, "byteLength": len(self.new) - at})
        out = {"bufferView": len(self.g["bufferViews"]) - 1, "componentType": 5125 if kind is np.uint32 else 5126, "count": len(rows), "type": {1: "SCALAR", 2: "VEC2", 3: "VEC3", 4: "VEC4"}[rows.shape[1]]}
        if rows.shape[1] == 3:
            out |= {"min": rows.min(0).tolist(), "max": rows.max(0).tolist()}
        self.g["accessors"].append(out)
        return len(self.g["accessors"]) - 1

    def matrix(self, node):
        n = self.g["nodes"][node]
        if "matrix" in n:
            return np.array(n["matrix"], float).reshape(4, 4).T
        x, y, z, w = n.get("rotation", [0, 0, 0, 1])
        out = np.eye(4)
        out[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * n.get("scale", [1, 1, 1])
        out[:3, 3] = n.get("translation", [0, 0, 0])
        return out

    def world(self, node):
        out = self.matrix(node)
        while node in self.parent:
            node = self.parent[node]
            out = self.matrix(node) @ out
        return out

    def find(self, name):
        """The nodes with a name, in which # stands for any number."""
        if "#" not in name:
            return self.names.get(name, [])
        shape = re.compile(re.escape(name).replace(r"\#", r"\d+"))
        return [i for n, all_ in self.names.items() if shape.fullmatch(n) for i in all_]

    def need(self, name, count=1):
        out = self.find(name)
        if len(out) != count:
            sys.exit(f"{self.path} has {len(out)} nodes \"{name}\", and the list counts {count}")
        return out

    def parts(self, node, materials):
        """The primitives with one of these materials below a node: the node that has each, the primitive, and the way from there to `node` in meters."""
        out = []
        todo = [(node, np.diag([self.meters, self.meters, self.meters, 1.0]))]
        while todo:
            i, way = todo.pop(0)
            n = self.g["nodes"][i]
            for p in self.g["meshes"][n["mesh"]]["primitives"] if "mesh" in n else []:
                if self.g["materials"][p["material"]]["name"] in materials:
                    out.append((i, p, way))
            todo += [(c, way @ self.matrix(c)) for c in n.get("children", [])]
        return out

    def need_parts(self, name, node, materials):
        out = self.parts(node, materials)
        for m in materials:
            if not any(self.g["materials"][p["material"]]["name"] == m for _, p, _ in out):
                sys.exit(f"nothing below the node {name} of {self.path} is made of {m}")
        return out

    def shape(self, primitive, way):
        """The points of a primitive in meters, and its triangles."""
        return moved(way, self.read(primitive["attributes"]["POSITION"])), self.read(primitive["indices"]).reshape(-1, 3).astype(np.int64)

    def add_mesh(self, parent, name, primitive, extras=None):
        """Adds a node with a mesh of its own below another node."""
        self.g["meshes"].append({"name": name, "primitives": [primitive]})
        self.g["nodes"].append({"name": name, "mesh": len(self.g["meshes"]) - 1} | ({"extras": extras} if extras else {}))
        self.g["nodes"][parent].setdefault("children", []).append(len(self.g["nodes"]) - 1)

    def save(self):
        if self.new:
            name = "scenery.bin"
            self.g["buffers"].append({"uri": name, "byteLength": len(self.new)})
            put(self.path.parent / name, bytes(self.new))
        put(self.path, json.dumps(self.g).encode())


def put(path, data):
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    os.replace(part, path)


def moved(way, points):
    return points @ way[:3, :3].T + way[:3, 3]


def back(way, points):
    return (points - way[:3, 3]) @ np.linalg.inv(way[:3, :3]).T


def boxes(points, piece):
    """The middle, the lowest and the highest corner of each piece."""
    n = piece.max() + 1
    count = np.bincount(piece, minlength=n)
    middle = np.stack([np.bincount(piece, points[:, k], n) for k in range(3)], 1) / count[:, None]
    low, high = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
    np.minimum.at(low, piece, points)
    np.maximum.at(high, piece, points)
    return middle, low, high


def leaves_of(points, triangles, together):
    """The pieces of a mesh of leaves. Those whose middles are within one cube of `together` meters are one."""
    piece = joined(points, triangles)
    if not together:
        return piece
    middle = boxes(points, piece)[0]
    return np.unique(np.floor(middle / together).astype(np.int64), axis=0, return_inverse=True)[1].ravel()[piece]


def pivots(points, piece, held, core):
    """The point of each leaf that is nearest to what holds it. `held` returns that for the middles of leaves."""
    middle, low, high = boxes(points, piece)
    to = held(middle)
    far = ((points - to[piece]) ** 2).sum(1)
    order = np.lexsort((far, piece))
    first = order[np.r_[True, piece[order][1:] != piece[order][:-1]]]
    out = points[first][piece]
    if core:
        stays = np.linalg.norm(high - low, axis=1) > core
        out[stays[piece]] = points[stays[piece]]
    return out


def add_leaves(s, name, rule):
    done = set()
    for node in s.need(name, rule.get("count", 1)):
        stems = [] if rule["held_by"] in HOLDS else [s.shape(p, way)[0] for _, p, way in s.need_parts(name, node, rule["held_by"])]
        near = cKDTree(np.concatenate(stems)) if stems else None
        for _, p, way in s.need_parts(name, node, rule["of"]):
            if id(p) in done or "_PIVOT" in p["attributes"]:
                continue
            done.add(id(p))
            points, triangles = s.shape(p, way)
            low, high = points.min(0), points.max(0)
            inner = ((low + high) / 2 - (high - low) * 0.2, (low + high) / 2 + (high - low) * 0.2)
            together = rule["of"][s.g["materials"][p["material"]]["name"]]
            held = (lambda m: near.data[near.query(m)[1]]) if near else (lambda m: np.clip(m, *inner)) if rule["held_by"] == "middle" else (lambda m: m - 100 * up_in(s, node))
            p["attributes"]["_PIVOT"] = s.write(back(way, pivots(points, leaves_of(points, triangles, together), held, rule.get("core"))))


def up_in(s, node):
    """The way up in the axes of a node."""
    up = np.linalg.inv(s.world(node)[:3, :3]) @ [0, 1, 0]
    return up / np.linalg.norm(up)


def add_hems(s, name, rule):
    for node in s.need(name, rule.get("count", 1)):
        up = up_in(s, node)
        for _, p, way in s.need_parts(name, node, [rule["of"]]):
            if "_PIVOT" in p["attributes"]:
                continue
            points, triangles = s.shape(p, way)
            piece = joined(points, triangles)
            held, along = points.copy(), np.zeros_like(points)
            for first in rule["first"]:
                mine = piece == piece[triangles[first, 0]]
                high = points[mine] @ up
                held[mine] += np.outer(high.max() - high, up)
                along[mine] = np.array(rule["along"]) / np.linalg.norm(rule["along"])
            along = along @ way[:3, :3]
            p["attributes"] |= {"_PIVOT": s.write(back(way, held)), "_ALONG": s.write(settle.unit(along))}


def own_mesh(s, node, primitive):
    """Gives a node a mesh of its own, if others have the same, and returns its copy of the primitive."""
    n = s.g["nodes"][node]
    mesh = s.g["meshes"][n["mesh"]]
    at = next(i for i, p in enumerate(mesh["primitives"]) if p is primitive)
    s.g["meshes"].append({**mesh, "primitives": [{**p, "attributes": {**p["attributes"]}} for p in mesh["primitives"]]})
    n["mesh"] = len(s.g["meshes"]) - 1
    return s.g["meshes"][-1]["primitives"][at]


def split_curtains(s, name, rule):
    """Puts the pieces of a curtain with light behind them into nodes of their own."""
    [node] = s.need(name)
    for i, p, way in s.need_parts(name, node, [rule["of"]]):
        points, triangles = s.shape(p, way)
        piece = joined(points, triangles)[triangles[:, 0]]
        left = np.ones(len(triangles), bool)
        for level in LEVELS:
            mine = np.isin(piece, [piece[k] for k in rule.get(level, [])])
            if not mine.any():
                continue
            left &= ~mine
            s.add_mesh(i, f"{name} {level}", {**p, "indices": s.write(triangles[mine].ravel())}, {"lit": level})
        if left.any():
            own_mesh(s, i, p)["indices"] = s.write(triangles[left].ravel())
        else:
            take(s, i, p)


def take(s, node, primitive):
    """Takes a primitive out of the mesh of one node."""
    kept = own_mesh(s, node, primitive)
    mesh = s.g["meshes"][s.g["nodes"][node]["mesh"]]
    mesh["primitives"] = [p for p in mesh["primitives"] if p is not kept]
    if not mesh["primitives"]:
        s.g["meshes"].pop()
        del s.g["nodes"][node]["mesh"]


def outer(points, triangles):
    """Which triangles have none behind which they are, seen from outside."""
    k = points[triangles] - (points[triangles.ravel()].min(0) + points[triangles.ravel()].max(0)) / 2
    n = np.cross(k[:, 1] - k[:, 0], k[:, 2] - k[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    away = (n * k[:, 0]).sum(1)
    n, away = n * np.where(away < 0, -1, 1)[:, None], np.abs(away)
    return ~((n @ n.T > 0.97) & (away[None, :] > away[:, None] + 0.003 * away.max())).any(1)


def add_lamps(s, rule):
    """Lets glass shine in place of its bulbs."""
    s.g["materials"].append(rule["material"])
    made = len(s.g["materials"]) - 1
    shells = {}
    for name, count in rule["nodes"].items():
        for node in s.need(name, count):
            for i, p, way in s.need_parts(name, node, [rule["glass"]]):
                if p["indices"] not in shells:
                    points, triangles = s.shape(p, way)
                    shells[p["indices"]] = s.write(triangles[outer(points, triangles)].ravel()) if rule.get("outer") else p["indices"]
                own = own_mesh(s, i, p)
                own |= {"indices": shells[p["indices"]], "material": made}
            for i, p, _ in s.need_parts(name, node, [rule["bulb"]]):
                take(s, i, p)


def merge(a, b):
    """`b` over `a`, with what is inside of objects."""
    return {**a, **{k: merge(a[k], v) if isinstance(v, dict) and isinstance(a.get(k), dict) else v for k, v in b.items()}}


# Which fields of a node are points or ways, and which are lengths. A list has them in meters.
PLACES = {"wind": (("root", "axis"), ("reach",)), "seat": (("at",), ("height",)), "alive": (("hips", "neck"), ())}


def in_units(said, meters):
    out = dict(said)
    for field, (points, lengths) in PLACES.items():
        if field in out:
            out[field] = {k: [x / meters for x in v] if k in points else v / meters if k in lengths else v for k, v in out[field].items()}
    return out


# The quarter turn from axes with y up to axes with z up, as a quaternion x, y, z, w.
UP = (np.sqrt(0.5), 0.0, 0.0, np.sqrt(0.5))


def turned(a, b):
    """One turn after another."""
    v, w = np.array(a[:3]), np.array(b[:3])
    return [*(a[3] * w + b[3] * v + np.cross(v, w)).tolist(), float(a[3] * b[3] - v @ w)]


def stand(s, node):
    """Turns the axes of a node whose z goes up, so that its y does. All below it stays where it is."""
    n = s.g["nodes"][node]
    if "mesh" in n or "matrix" in n:
        sys.exit(f"{s.path}: the node {n['name']} has a mesh or a matrix of its own, and only one without them can be turned")
    back_ = (-UP[0], 0.0, 0.0, UP[3])
    n["rotation"] = turned(n.get("rotation", [0, 0, 0, 1]), UP)
    x, y, z = n.get("scale", [1, 1, 1])
    n["scale"] = [x, z, y]
    for c in n.get("children", []):
        k = s.g["nodes"][c]
        k["rotation"] = turned(back_, k.get("rotation", [0, 0, 0, 1]))
        x, y, z = k.get("translation", [0, 0, 0])
        k["translation"] = [x, z, -y]


def add_nodes(s, said, tables):
    for name, x in said.items():
        x = dict(x)
        below, up = x.pop("below", {}), x.pop("up", None)
        for i in s.need(name, x.pop("count", 1)):
            if up:
                stand(s, i)
            told = [(i, x)]
            for material, y in below.items():
                told += [(k, y) for k, _, _ in s.need_parts(name, i, [material])]
            for k, y in told:
                n = s.g["nodes"][k]
                n["extras"] = merge(n.get("extras", {}), in_units(y, s.meters))
    for table, chairs in tables.items():
        [t] = s.need(table)
        s.g["nodes"][t].setdefault("extras", {})["table"] = True
        for c in chairs:
            [i] = s.need(c)
            if "seat" not in s.g["nodes"][i].get("extras", {}):
                sys.exit(f"{c} is at the table {table}, and the list does not say where one sits on it")
            s.g["nodes"][i]["extras"]["seat"]["table"] = table


def listed(name, folder):
    """The file of a list by its name."""
    path = folder / f"{name}.json"
    if not path.exists():
        sys.exit(f"there is no list {name} in {short(folder)}, only {', '.join(sorted(p.stem for p in folder.glob('*.json')))}")
    return path


def short(path):
    return path.relative_to(HERE.parent)


def add_stones(s, name):
    """Makes the map of the stones of a wall beside the file, and returns the number of a new texture with it."""
    to = s.path.parent / "stones" / f"{name}.png"
    to.parent.mkdir(exist_ok=True)
    stones.write_map(listed(name, HERE / "labels" / "stones"), to)
    s.g.setdefault("images", []).append({"uri": f"stones/{name}.png"})
    s.g.setdefault("textures", []).append({"source": len(s.g["images"]) - 1})
    return len(s.g["textures"]) - 1


def add_materials(s, said):
    known = {m.get("name"): m for m in s.g["materials"]}
    maps = {}
    for name, x in said.items():
        if name not in known:
            sys.exit(f"{s.path} has no material \"{name}\"")
        if "stones" in x:
            if x["stones"] not in maps:
                maps[x["stones"]] = add_stones(s, x["stones"])
            x = x | {"stones": {"index": maps[x["stones"]]}}
        if "glow" in x:
            facts.put(known[name], {"glow": x["glow"]})
        known[name]["extras"] = known[name].get("extras", {}) | {k: v for k, v in x.items() if k != "glow"}


def add_groups(s, groups):
    """Puts the nodes of each group below a new node."""
    roots = s.g["scenes"][s.g.get("scene", 0)]["nodes"]
    for name, of in groups.items():
        nodes = [i for n, count in of.items() for i in s.need(n, count)]
        above = {s.parent.get(i) for i in nodes}
        if len(above) > 1:
            sys.exit(f"{s.path}: the nodes of the group {name} are below different ones")
        [above] = above
        siblings = roots if above is None else s.g["nodes"][above]["children"]
        gone = set(nodes)
        s.g["nodes"].append({"name": name, "children": nodes})
        new = len(s.g["nodes"]) - 1
        siblings[:] = [i for i in siblings if i not in gone] + [new]
        s.names.setdefault(name, []).append(new)
        s.parent |= {i: new for i in nodes} | ({} if above is None else {new: above})


def main(name, path):
    source = listed(name, HERE / "labels")
    label = check(source.read_text(), short(source))
    loaded = path.with_name("as_loaded.gltf")
    if not json.loads(path.read_text())["asset"].get("generator", "").startswith(MADE_BY):
        shutil.copyfile(path, loaded)
    elif loaded.exists():
        put(path, loaded.read_bytes())
    else:
        sys.exit(f"{path} has these facts already, and {loaded.name}, the file without them, is not beside it. Fetch the scene again")
    s = Scene(path, label.get("meters", 1.0))
    for n in s.g["nodes"]:
        if "extras" in n:
            n["extras"] = {k: v for k, v in n["extras"].items() if k not in OURS}
    if "facts" in label:
        facts.tell_all(s.g, facts.read(label["facts"], ())[""], path.name, f"tools/facts_{label['facts']}.txt")
    add_materials(s, label.get("materials", {}))
    add_groups(s, label.get("groups", {}))
    add_nodes(s, label.get("nodes", {}), label.get("tables", {}))
    for part, add in (("leaves", add_leaves), ("hems", add_hems), ("lit", split_curtains)):
        for n, rule in label.get(part, {}).items():
            add(s, n, rule)
    for rule in label.get("lamps", []):
        add_lamps(s, rule)
    if "rests" in label:
        settle.down(s, label["rests"])
    scene = s.g["scenes"][s.g.get("scene", 0)]
    scene["extras"] = scene.get("extras", {}) | label.get("scene", {})
    s.g["asset"]["generator"] = f"{MADE_BY}, from {json.loads(loaded.read_text())['asset'].get('generator', 'another program')}"
    s.save()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], Path(sys.argv[2]))
