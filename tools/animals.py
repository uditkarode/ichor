# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "ufbx==0.0.13", "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1",
#     "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1", "usd-core==26.11",
# ]
# ///
"""Fetches the animals of the library and makes their figures in assets/animals.

Run it with: uv run tools/animals.py [NAME...]
The models are from Sketchfab under CC BY 4.0, out of the Objaverse collection. THIRD_PARTY.md names their authors.
"""
import json
import pathlib
import shutil
import sys
import tempfile
import urllib.request

import creature_add
import figure_read

ROOT = pathlib.Path(__file__).resolve().parent.parent
FROM = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/"
# The wolf is first, because it lends its clips to the others. `shoulder` is how high its shoulders are in meters. `but` are clips of the model that are left out, and `bald` materials.
ANIMALS = json.loads((ROOT / "tools/animals.json").read_text())


def main():
    wanted = sys.argv[1:] or list(ANIMALS)
    for name in wanted:
        a = ANIMALS[name]
        with tempfile.TemporaryDirectory() as scratch:
            scratch = pathlib.Path(scratch)
            path = scratch / f"{name}.glb"
            urllib.request.urlretrieve(FROM + a["file"], path)
            model = creature_add.without(figure_read.read(path, scratch), a.get("bald", ()))
            model.title, model.author, model.license = a["title"], a["author"], "CC BY 4.0"
            sheet = ROOT / "out" / f"{name}.png"
            sheet.parent.mkdir(exist_ok=True)
            told = creature_add.make(model, scratch / "made", name, shoulder=a["shoulder"], legs=a["legs"], lends=name != "wolf", but=tuple(a.get("but", ())), sheet=sheet)
            (scratch / "made/recipe.json").write_text(creature_add.recipe(model, a["page"], told))
            to = ROOT / "assets/animals" / name
            shutil.rmtree(to, ignore_errors=True)
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(scratch / "made", to)
            print(name, json.dumps(told, ensure_ascii=False))


if __name__ == "__main__":
    main()
