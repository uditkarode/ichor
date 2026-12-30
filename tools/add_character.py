# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1",
#     "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1", "gpytoolbox==0.3.8",
# ]
# [tool.uv]
# # gpytoolbox 0.3.8 asks for older ones, and remeshes to the same points with these.
# override-dependencies = ["numpy==2.5.5", "scipy==1.18.1"]
# ///
"""Makes a figure for a game out of a model of a person or an animal, as `ichor add character` does.

Run it with: uv run tools/add_character.py --from FILE --game GAME --name NAME [--height METERS] [--moves animal]
The model is a glTF, GLB or VRM file. What a person is made of is in the file or in NAME.body.json beside it, as tools/figure_told.py
reads it, and what an animal is in NAME.animal.json. It writes GAME/assets/figures/NAME with NAME.gltf and its textures, and a sheet of
poses to GAME/out/NAME.png. What it prints is JSON.
"""
import argparse
import json
import pathlib
import re
import shutil
import sys
import tempfile

import creature_add
import figure_face
import figure_fit
import figure_look
import figure_read
import figure_sheet
import figure_told
from figure_read import Refused

ROOT = pathlib.Path(__file__).resolve().parent.parent
PEOPLE = ROOT / "assets/people"
LIBRARIES = (PEOPLE, ROOT / "assets/honore/people", ROOT / "assets/animals")
EXAMPLE = "ichor add character downloads/thief.glb game=games/heist name=thief"


def check_name(name):
    if not name:
        raise Refused("name= is missing: what the game calls the figure", (), EXAMPLE)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", name) or name == "clips":
        raise Refused(f"{name!r} can't be the name of a figure. Names begin with a letter and have letters, digits, _ and -", (), EXAMPLE)
    if any((library / name).exists() for library in LIBRARIES):
        raise Refused(f"the library has a figure with the name {name} already. Give name= another one", (), EXAMPLE)


def put_in(game, made, name):
    """Puts a finished figure into the game, in the place of an older one of its name. Returns where its file is."""
    to = game / "assets/figures" / name
    if to.exists():
        shutil.rmtree(to)
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(made, to)
    return to / f"{name}.gltf"


def add(args):
    game, path = pathlib.Path(args.game), pathlib.Path(args.source).resolve()
    if not game.is_dir():
        raise Refused(f"there is no game in {game}. Make one with: ichor new {game}", (), EXAMPLE)
    check_name(args.name)
    if args.moves == "animal":
        return creature_add.add(path, game, args.name, args.height)
    if args.height is not None and not figure_told.SMALLEST <= args.height <= figure_told.LARGEST:
        raise Refused(f"height={args.height} is no height in meters for a person", [f"{figure_told.SMALLEST} to {figure_told.LARGEST}"], EXAMPLE)
    model = figure_read.read(path)
    told = figure_told.read(model, writes=True, height=args.height)
    fitted = figure_fit.hang(model, told, PEOPLE, args.height)
    face = figure_face.move(fitted, told, model.gaze)
    fitted.settle(figure_sheet.Clip(fitted.std, "idle_neutral_01"))
    sheet = game / "out" / f"{args.name}.png"
    with tempfile.TemporaryDirectory() as scratch:
        made = pathlib.Path(scratch) / "made"
        groups, counts, dressed = figure_look.write(fitted, made, args.name, told)
        slides = figure_sheet.slide(fitted, figure_sheet.Clip(fitted.std, "walk_neutral_01"))
        figure_sheet.sheet(fitted, sheet)
        file = put_in(game, made, args.name)
    notes = model.left_out + fitted.notes
    return {
        "ok": True, "name": args.name, "file": str(file), "person": told.person, "height": round(fitted.body.height, 2), "triangles": dict(zip(("near", "middle", "far"), counts)),
        "foot_slide_cm": round(slides, 1), "materials": figure_told.materials(model, told), "wears_garments": "no: " + dressed if dressed else "yes", "face_moves": face, "moves_with": figure_told.carried(told), "lacks": figure_told.lacking(model, told),
        "source": told.source, "license": told.license, "sheet": str(sheet), "use": f'figure: "{args.name}"',
    } | ({"notes": notes} if notes else {})  # fmt: skip


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from", dest="source", required=True)
    p.add_argument("--game", required=True)
    p.add_argument("--name", default="")
    p.add_argument("--height", type=float)
    p.add_argument("--moves", choices=("animal",), default="")
    try:
        answer = add(p.parse_args())
    except Refused as e:
        answer = e.answer(EXAMPLE)
    print(json.dumps(answer, ensure_ascii=False, separators=(",", ":")))
    sys.exit(0 if answer["ok"] else 1)


if __name__ == "__main__":
    main()
