# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "ufbx==0.0.13", "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1",
#     "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1", "usd-core==26.11",
# ]
# ///
"""Fetches the animals of the library and makes their figures in assets/animals.

Run it with: uv run tools/animals.py [NAME...]
The models are from Sketchfab under CC BY 4.0, out of the Objaverse collection, and are downloaded to assets/cache/animals.
THIRD_PARTY.md names their authors. tools/labels/animals has NAME.animal.json for each of them, which says how it is built, what its
clips do and what it borrows from another one.
"""
import hashlib
import json
import pathlib
import shutil
import sys
import tempfile
import urllib.request

import creature_add
import creature_file
from figure_read import Refused

ROOT = pathlib.Path(__file__).resolve().parent.parent
FROM = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/"
CACHE, LABELS = ROOT / "assets/cache/animals", ROOT / "tools/labels/animals"
# Where each one comes from. The wolf is first, because others borrow its clips.
ANIMALS = json.loads((ROOT / "tools/animals.json").read_text())


def fetched(name):
    """The model of an animal, which is downloaded once."""
    path, a = CACHE / f"{name}.glb", ANIMALS[name]
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        urllib.request.urlretrieve(FROM + a["file"], part)
        part.rename(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != a["sha256"]:
        raise Refused(f"{path} is another file than the one that tools/labels/animals/{name}.animal.json is about. Delete it and run this again")
    return path


def main():
    for name in sys.argv[1:] or ANIMALS:
        if name not in ANIMALS:
            raise Refused(f"there is no {name} here. There are {', '.join(ANIMALS)}")
        model, clips = creature_add.read(fetched(name))
        model.title, model.author = ANIMALS[name]["title"], ANIMALS[name]["author"]
        told = creature_file.read(LABELS / f"{name}.animal.json", model, clips)
        with tempfile.TemporaryDirectory() as scratch:
            made = pathlib.Path(scratch) / "made"
            answer = creature_add.make(model, told, made, name, creature_add.finder([creature_add.LIBRARY]), ROOT / "out" / f"{name}.png")
            (made / "recipe.json").write_text(creature_add.recipe(model, told, answer))
            to = creature_add.LIBRARY / name
            shutil.rmtree(to, ignore_errors=True)
            shutil.copytree(made, to)
        print(name, json.dumps(answer, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Refused as e:
        sys.exit("\n".join(r.why + (f". There are {', '.join(map(str, r.valid))}" if r.valid else "") for r in [e, *e.all]))
