# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.3.4"]
# ///
"""Lists what stands in the scenes of the bases and can be taken away by a place: lamp posts, trees, tables and so on.

Run it with: uv run tools/base_things.py write honore
It reads assets/honore/honore.gltf and writes script/bases/honore_things.ts. The nodes of the scene say in their `extras` what they are,
with `is`, and what they stand on, with `on`. Run it again when the scene changes.
With `uv run tools/base_things.py check` it reads all lists in script/bases, and refuses what it does not know in them. When a scene is
there, it has to have everything that its list names.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

import facts

ROOT = Path(__file__).resolve().parent.parent
# What a place cannot take away by itself.
STAYS = ("fixed", "item")
# The numbers of an object after its name, as `SceneObject` in script/runtime/scenery.ts has them.
NUMBERS = ("x", "z", "wide", "deep", "low", "high", "turn")


def box_of(g, n):
    """The middle, the size and the turn of an object, clockwise from above."""
    x, y, z, w = n.get("rotation", [0, 0, 0, 1])
    if abs(x) + abs(z) > 1e-6:
        raise SystemExit(f"{n['name']} leans, and the lists have only things that stand upright")
    low, high = [], []
    for part in (n, *(g["nodes"][c] for c in n.get("children", []))):
        if part is not n and part.keys() & {"rotation", "scale", "children"}:
            raise SystemExit(f"{part['name']} is turned, scaled or has others below it, which this tool does not read below {n['name']}")
        for p in g["meshes"][part["mesh"]]["primitives"]:
            a, at = g["accessors"][p["attributes"]["POSITION"]], np.array(part["translation"] if part is not n else [0, 0, 0])
            low.append(at + a["min"])
            high.append(at + a["max"])
    low, high = np.min(low, axis=0) * n.get("scale", [1, 1, 1]), np.max(high, axis=0) * n.get("scale", [1, 1, 1])
    t, a, m = n.get("translation", [0, 0, 0]), 2 * math.atan2(y, w), (low + high) / 2
    b = dict(x=t[0] + m[0] * math.cos(a) + m[2] * math.sin(a), z=t[2] - m[0] * math.sin(a) + m[2] * math.cos(a), wide=high[0] - low[0], deep=high[2] - low[2], low=t[1] + low[1], high=t[1] + high[1], turn=-math.degrees(a))
    if n["extras"]["is"] == "tree":
        # Around its trunk, which is not below the middle of its crown.
        wide = 2 * (max(b["wide"], b["deep"]) + math.hypot(b["x"] - t[0], b["z"] - t[2]))
        b |= {"x": t[0], "z": t[2], "wide": wide, "deep": wide}
    return b | {"object": n["name"]}


def things_of(g, file):
    """What stands in a scene that is open as `g`, each with what goes with it."""
    below = {c for n in g["nodes"] for c in n.get("children", [])}
    nodes = {n["name"]: n for i, n in enumerate(g["nodes"]) if i not in below and "mesh" in n and "person" not in n.get("extras", {}) and "alive" not in n.get("extras", {})}
    for name, n in nodes.items():
        if "is" not in n.get("extras", {}):
            facts.refuse(f"{file}: the node {name} does not say what it is. Give it extras.is, one of: {', '.join(facts.NODES)}")
        facts.node(n["extras"]["is"], f"{name} of {file}")
        if n["extras"].get("on", name) not in nodes:
            facts.refuse(f"{file}: {name} is on {n['extras']['on']}, and there is no such node")
    things = {name: box_of(g, n) | {"kind": n["extras"]["is"], "with": []} for name, n in nodes.items() if n["extras"]["is"] not in STAYS}
    for name, n in nodes.items():
        under = n["extras"].get("on")
        while under and under not in things:
            under = nodes[under]["extras"].get("on")
        if under and name not in things:
            things[under]["with"].append(box_of(g, n))
    return sorted(things.values(), key=lambda t: (t["kind"], round(t["z"], 1), t["x"]))


def text_of(name, things):
    def row(b):
        return f'"{b["object"]}", {", ".join(f"{round(float(b[k]), 2) + 0:g}" for k in NUMBERS[:-1])}, {round(b["turn"]) % 360}'

    lines = "\n".join(f'  ["{t["kind"]}", {row(t)}{"".join(", [" + row(w) + "]" for w in t["with"])}],' for t in things)
    return f"""import type {{ SceneThing }} from "../runtime/scenery.js"

/** What stands in assets/{name}/{name}.gltf by itself. tools/base_things.py writes this file. */
export const things: readonly SceneThing[] = [
{lines}
]
"""


def rows_of(text, file):
    """The rows of a list."""
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("  ["):
            try:
                out.append((number, json.loads(line.strip().removesuffix(","))))
            except json.JSONDecodeError as e:
                facts.refuse(f"{file}:{number}: {e}")
    if not out:
        facts.refuse(f"{file}: there is nothing in it")
    return out


def check(text, file, names=None):
    """Refuses a list with a word, a number or an object that is not known. `names` are the objects that the scene has."""
    for number, (kind, *rest) in rows_of(text, file):
        if facts.node(kind, f"line {number} of {file}") in STAYS:
            facts.refuse(f"{file}:{number}: {kind} is nothing that a place can take away")
        for o in (rest[: len(NUMBERS) + 1], *rest[len(NUMBERS) + 1 :]):
            if not (isinstance(o, list) and len(o) == len(NUMBERS) + 1 and isinstance(o[0], str) and all(type(v) in (int, float) for v in o[1:])):
                facts.refuse(f"{file}:{number}: {o} is no object. It needs its name and the numbers {', '.join(NUMBERS)}")
            _, _, _, wide, deep, low, high, _ = o
            if wide < 0 or deep < 0 or high < low:
                facts.refuse(f"{file}:{number}: {o[0]} has a size below 0")
            if names is not None and o[0] not in names:
                facts.refuse(f"{file}:{number}: the scene has no object {o[0]}")


def objects_of(g):
    """The names that the engine has for the objects of a scene: that of the node above a mesh, or of the node itself when there is none."""
    above = {c: i for i, n in enumerate(g["nodes"]) for c in n.get("children", [])}
    return {g["nodes"][above.get(i, i)].get("name", "") for i, n in enumerate(g["nodes"]) if "mesh" in n}


def main(what, *names):
    if what == "check" and not names:
        for path in sorted((ROOT / "script/bases").glob("*_things.ts")):
            name = path.stem.removesuffix("_things")
            scene = ROOT / f"assets/{name}/{name}.gltf"
            check(path.read_text(), path.name, objects_of(json.loads(scene.read_text())) if scene.exists() else None)
            print(f"{path.name} is fine{'' if scene.exists() else ', but its scene is not here to compare it with'}")
    elif what == "write" and names:
        for name in names:
            path = ROOT / f"assets/{name}/{name}.gltf"
            if not path.exists():
                facts.refuse(f"there is no {path}. Build it first")
            things = things_of(json.loads(path.read_text()), path.name)
            out = ROOT / f"script/bases/{name}_things.ts"
            out.write_text(text_of(name, things))
            check(out.read_text(), out.name, objects_of(json.loads(path.read_text())))
            print(f"{len(things)} things in {out}")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(*sys.argv[1:] or ["help"])
