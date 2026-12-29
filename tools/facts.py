# /// script
# requires-python = ">=3.12"
# ///
"""Writes into glTF files what their materials and nodes are, in the `extras` that the engine reads.

Run it with: uv run tools/facts.py LIST FILE.gltf...
A list is one of tools/facts_*.txt: street, cafe or props. Each line has the name of a material or of a node, and then some of:
  is=WORD     what it is, by the words in pkg/scene/wear.blood
  like=WORD   what it sounds like, by the words in pkg/sound/stuff.blood
  varnish=N   a layer of clear varnish that is this rough
  base=R,G,B  its color, and glow=R,G,B the light that it gives off
  loose       people can push it
  swings      all that is below this node hangs from the top of it
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    """What a list says, by the names in it."""
    out = {}
    for line in (HERE / f"facts_{name}.txt").read_text().splitlines():
        if line and not line.startswith("#"):
            words = line.split()
            out[words[0]] = dict((w.split("=") if "=" in w else (w, 1)) for w in words[1:])
    return out


def put(m, facts):
    """Writes what holds for a material into it."""
    said = {k: facts[k] for k in ("is", "like") if k in facts}
    if said:
        m["extras"] = m.get("extras", {}) | said
    if "varnish" in facts:
        m.setdefault("extensions", {})["KHR_materials_clearcoat"] = {"clearcoatFactor": 1.0, "clearcoatRoughnessFactor": float(facts["varnish"])}
    if "glow" in facts:
        m["emissiveFactor"] = [float(x) for x in facts["glow"].split(",")]
    if "base" in facts:
        color = [float(x) for x in facts["base"].split(",")]
        gloss = m.get("extensions", {}).get("KHR_materials_pbrSpecularGlossiness")
        holder, key = (gloss, "diffuseFactor") if gloss is not None else (m.setdefault("pbrMetallicRoughness", {}), "baseColorFactor")
        holder[key] = color + holder.get(key, [1, 1, 1, 1])[3:]


def tell(g, *lists):
    """Writes what the lists say into a glTF file that is open as `g`. Returns the names in them that it does not have."""
    facts = {k: v for x in lists for k, v in read(x).items()}
    loose, met = set(), set()
    for i, m in enumerate(g["materials"]):
        if m.get("name") in facts:
            put(m, facts[m["name"]])
            met.add(m["name"])
            if "loose" in facts[m["name"]]:
                loose.add(i)
    if any(m.get("extensions", {}).get("KHR_materials_clearcoat") for m in g["materials"]):
        g["extensionsUsed"] = sorted({*g.get("extensionsUsed", []), "KHR_materials_clearcoat"})
    for n in g["nodes"]:
        of = facts.get(n.get("name"), {})
        met |= {n["name"]} if of else set()
        if "swings" in of:
            n.setdefault("extras", {})["swings"] = 1
        # What is loose is said by its meshes.
        for k in (n, *(g["nodes"][c] for c in n.get("children", []))):
            if "mesh" in k and ("loose" in of or any(p.get("material") in loose for p in g["meshes"][k["mesh"]]["primitives"])):
                k.setdefault("extras", {})["loose"] = 1
    return sorted(set(facts) - met)


def main(name, files):
    missing = None
    for path in map(Path, files):
        g = json.loads(path.read_text())
        absent = set(tell(g, name))
        missing = absent if missing is None else missing & absent
        if not g["asset"].get("generator", "").startswith("ichor "):
            g["asset"]["generator"] = f"ichor tools/facts.py, from {g['asset'].get('generator', 'another program')}"
        part = path.with_name(path.name + ".part")
        part.write_text(json.dumps(g))
        os.replace(part, path)
    if missing:
        sys.exit(f"tools/facts_{name}.txt has names that are in none of the files: {', '.join(sorted(missing))}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2:])
