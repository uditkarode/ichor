# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "pillow", "numpy", "scipy"]
# ///
"""Writes what people wear into their files: which fabric is where in a texture, and which way its threads run. Both are in
tools/labels/people, which tools/people_labels.py reads.

Run it with: uv run tools/garments.py [NAME ...]
It does so for the people in assets/people, or for those with the names, out of the files that are there. tools/people.py does it for new
ones.
"""
import json
import pathlib
import sys

import numpy as np
from PIL import Image

import people_labels
from hair import layer_of, told_of
from pack import load_gltf, put

PEOPLE = pathlib.Path(__file__).resolve().parent.parent / "assets/people"
WIDE = 1024


def encoded(number, c, s):
    """What the shaders read, as `fabric_texture` in shaders/core/types.h says: the number of the fabric, and twice the angle of the warp from
    the way down in the texture. `c` and `s` are the cosine and the sine of twice the angle from the right on and down."""
    return np.stack([number * 16, 128 - 127.5 * c, 128 + 127.5 * s], -1).clip(0, 255).astype(np.uint8)


def fabrics(labels, threads):
    """The picture of fabrics for the engine."""
    number = np.asarray(Image.fromarray(labels.fabrics()[labels.at].astype(np.uint8)).resize((WIDE, WIDE), Image.NEAREST))
    return Image.fromarray(encoded(number, *people_labels.ways(threads, WIDE, 2)))


def insert(g, kind, at, new):
    """Puts an image or a texture at the place `at` of a glTF file's list, and counts up what refers to those behind it."""
    g[kind].insert(at, new)
    if kind == "images":
        refer, key = [x for t in g["textures"] for x in (t, *t.get("extensions", {}).values())], "source"
    else:
        refer, key = [], "index"
        for m in g["materials"]:
            refer += [x for a in (m, m.get("pbrMetallicRoughness", {}), m.get("extras", {})) for x in a.values() if isinstance(x, dict)]
    for x in refer:
        if x.get(key, -1) >= at:
            x[key] += 1


def dress(path):
    """Writes what a figure wears into its `.gltf` file, and into a picture beside it."""
    who, (g, _, _) = people_labels.Person(path.stem), load_gltf(path)
    for k, q in enumerate(q for q in g["meshes"][0]["primitives"] if layer_of(g, q) == "body"):
        look, extras = who.material(told_of(g, q)), g["materials"][q["material"]]["extras"]
        file = f"{path.stem}_fabrics{k or ''}.png"
        fabrics(who.labels(look["labels"]), who.folder / look["threads"]).save(path.parent / file)
        if "fabrics" not in extras:
            # Hair that tools/hair.py grew comes last, so that it can go again.
            grown = g["asset"].get("extras", {}).get("bald", {}).get("counts", {})
            image, texture = (grown.get(kind, len(g[kind])) for kind in ("images", "textures"))
            insert(g, "images", image, {"uri": file})
            insert(g, "textures", texture, {"source": image})
            extras["fabrics"] = {"index": texture}
            for kind in ("images", "textures"):
                if kind in grown:
                    grown[kind] += 1
    for x in (m.get("extras", {}) for m in g["materials"]):
        # The pictures of clothes stretch. The ways of the warp are those in pieces that are laid flat.
        if "fabrics" in x or "fabric" in x:
            x["threads"] = "flat"
    people_labels.finished(g, path.stem)
    put(path, json.dumps(g).encode())
    return f"{path.stem}: dressed"


def main(names=()):
    for path in [PEOPLE / n / f"{n}.gltf" for n in names] or sorted(p for p in PEOPLE.glob("*/*.gltf") if p.stem == p.parent.name):
        print(dress(path), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
