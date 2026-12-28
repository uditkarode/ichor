# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "ufbx==0.0.13", "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1",
#     "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1", "usd-core==26.11",
# ]
# ///
"""Makes a figure for a game out of a model of a person or an animal from anywhere, as `ichor add character` does.

Run it with: uv run tools/add_character.py --from FILE_OR_FOLDER_OR_ZIP --game GAME [--name NAME] [--height METERS] [--moves man|woman]
It writes GAME/assets/figures/NAME with NAME.gltf, its textures and recipe.json, and a sheet of poses to GAME/out/NAME.png. What
it prints is JSON.
"""
import argparse
import json
import pathlib
import re
import shutil
import sys
import tempfile

import numpy as np

import creature
import creature_add
import figure_bones
import figure_face
import figure_fit
import figure_look
import figure_read
import figure_shape
import figure_sheet
from figure_read import Refused

ROOT = pathlib.Path(__file__).resolve().parent.parent
PEOPLE = ROOT / "assets/people"
LIBRARIES = (PEOPLE, ROOT / "assets/honore/people", ROOT / "assets/animals")
EXAMPLE = "ichor add character from=downloads/thief.glb game=games/heist name=thief height=1.75"
# What may be up in a file, the likeliest first.
UPS = [np.array(x, float) for x in ((0, 1, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0), (1, 0, 0), (-1, 0, 0))]
# Names of files that say nothing about the character.
PLAIN = r"^(scene|model|source|character|mesh|untitled|export|avatar|figure|body|output|low|high)?[_\d]*$"


def name_for(wanted, path, source, title):
    """The name of the figure: the wanted one, or one out of the names of the files."""
    if wanted:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", wanted) or wanted == "clips":
            raise Refused(f"{wanted!r} can't be the name of a figure. Names begin with a letter and have letters, digits, _ and -", (), EXAMPLE)
        name = wanted
    else:
        plain = lambda s: re.sub(r"[^a-z0-9]+", "_", re.sub(r"([a-z])([A-Z])", r"\1_\2", s).lower()).strip("_")[:40].strip("_")
        texts = [plain(s) for s in (path.stem, title, source.stem, path.parent.name)]
        name = next((t for t in texts if not re.match(PLAIN, t)), "character")
        name = name if name[0].isalpha() else f"figure_{name}"
    for library in LIBRARIES:
        if (library / name).exists():
            raise Refused(f"the library has a figure with the name {name} already. Give name= for another one", (), EXAMPLE)
    return name


def fit(model, body, height, moves):
    """Hangs a body with bones on the standard skeleton. Returns the figure and what is to be told about it."""
    told = {"matched": [], "guessed": [], "missing": []}
    boned = any(p.joints is not None for p in model.parts)
    try:
        rig = figure_bones.recognise(model, body.at, body, figure_fit.used_nodes(body, len(model.names)), UPS, model.path.name)
    except Refused:
        if boned:
            raise
        rig = figure_shape.rig_for(model, body, UPS)
    ways, _ = figure_fit.upright(rig, body)
    figure_fit.set_up(body, rig, ways, height)
    like, why = (moves, "") if moves else figure_fit.gender_of(model, rig)
    std = figure_fit.Standard(PEOPLE, like)
    at, made = figure_fit.places(body, rig, std)
    turned = figure_fit.turns(at, std, rig)
    shaped = rig.how == "by its shape"
    weights, merged = (figure_shape.weights_for(rig, std, at, body.pos), {}) if shaped else figure_fit.carried(body, rig, std, at, made)
    if shaped:
        weights = figure_shape.take_apart(body, std, weights)
    fitted = figure_fit.Fitted(body, std, at, turned, weights)
    face = figure_face.move(fitted, model, rig)

    fingers = {f"{b[0]} {b[8]}" for b in rig.of if "Finger" in b}
    limbs = [b for b in rig.of if b[1:2] == " " and "Finger" not in b]
    if shaped:
        told["guessed"].append("the model has no bones, so all joints and how they move the skin come from its shape. Look at the sheet before you use it")
    else:
        told["matched"].append(f"its bones, {rig.how}: {len(limbs)} of arms and legs, {len(rig.spine)} of the spine, {len(fingers)} fingers")
    told["guessed"] += rig.guessed
    if made and not shaped:
        told["guessed"].append(f"joints that the model lacks, by the shape of the body: {', '.join(made)}")
    if merged:
        shown = [f"{a} moves with {b}" for a, b in merged.items()]
        told["matched"].append(f"bones that people of the library lack, with their nearest one: {'; '.join(shown[:6])}{f' and {len(shown) - 6} more' if len(shown) > 6 else ''}")
    if not fingers:
        told["missing"].append("bones of the fingers, so its hands keep the shape that they have")
    tell_moves(told, like, why, moves)
    tell_face(told, face)
    return fitted, told


def tell_moves(told, like, why, asked):
    other = "woman" if like == "man" else "man"
    if not asked:
        told["guessed"].append(f"it moves like a {like}{', ' + why if why else ''}. Give moves={other} for the other clips")


def tell_face(told, face):
    if face:
        told["matched"].append(f"the face moves: {', '.join(face)}")
    lacks = [what for part, what in (("lids", "blinks"), ("jaw", "moves its mouth when it talks"), ("eyes", "turns its eyes")) if part not in face]
    if lacks:
        told["missing"].append(f"bones or blend shapes of the face, so it never {' or '.join(lacks)}")


def look_told(told, model, groups, tone):
    """What there is to say about materials."""
    skin = [g for g in groups if getattr(g, "skin", 0) > 0.01]
    if tone is None:
        told["missing"].append("a color of skin on its face, so skin is lit like cloth")
    elif skin:
        told["matched"].append("its skin, by the color of the face")
    if not any(look.normal is not None for look in model.looks):
        told["missing"].append("normal maps, so its cloth has no fine folds")
    if not any(look.base is not None for look in model.looks):
        told["missing"].append("textures, so each material has one color")
    told["missing"] += [f"the picture {name}, in whose place there is one color" for name in dict.fromkeys(model.missing)]


def add(args):
    game = pathlib.Path(args.game)
    if not game.is_dir():
        raise Refused(f"there is no game in {game}. Make one with: ichor new {game}", (), EXAMPLE)
    if args.height is not None and not figure_fit.SMALLEST <= args.height <= figure_fit.LARGEST:
        raise Refused(f"height={args.height} is no height in meters for someone who walks like a person", [f"{figure_fit.SMALLEST} to {figure_fit.LARGEST}"], EXAMPLE)
    source = pathlib.Path(args.source)
    with tempfile.TemporaryDirectory() as scratch:
        scratch = pathlib.Path(scratch)
        path, folder = figure_read.find_model(source, scratch / "unpacked" if source.suffix.lower() == ".zip" else scratch)
        model = figure_read.read(path, folder)
        name = name_for(args.name, path, source, model.title)
        body = figure_fit.joined(model)
        away = figure_fit.left_out(model, body)
        boned = any(p.joints is not None for p in model.parts)
        if boned and not args.moves and creature.kind_of(f"{name} {source.stem} {model.title}"):
            return add_creature(args, game, scratch / "made", model, source, name, None)
        try:
            fitted, told = fit(model, body, args.height, args.moves)
        except Refused as no_person:
            if not boned or args.moves:
                raise
            return add_creature(args, game, scratch / "made", model, source, name, no_person)
        fitted.settle(figure_sheet.Clip(fitted.std, "idle_neutral_01"))
        made = scratch / "made"
        counts, groups, tone = figure_look.write(fitted, made, name)
        look_told(told, model, groups, tone)
        slides = figure_sheet.slide(fitted, figure_sheet.Clip(fitted.std, "walk_neutral_01"))
        sheet = game / "out" / f"{name}.png"
        figure_sheet.sheet(fitted, sheet)
        if away:
            told["left_out"] = [f"{n}, which is no part of the body" for n in away]
        recipe = {
            "source": source.name, "model": path.name, "title": model.title, "author": model.author, "license": model.license,
            "height": round(fitted.body.height, 3), "moves": fitted.std.like, **told,
        }
        (made / "recipe.json").write_text(json.dumps(recipe, indent=1, ensure_ascii=False) + "\n")
        to = game / "assets/figures" / name
        if to.exists():
            shutil.rmtree(to)
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(made, to)
    answer = {"ok": True, "name": name, "file": str(to / f"{name}.gltf"), "height": round(fitted.body.height, 2), "triangles": dict(zip(("near", "middle", "far"), counts))}
    answer |= {"foot_slide_cm": round(slides, 1), **told}
    if model.license:
        answer["license"] = model.license
    else:
        answer["missing"].append("a license: none is named in the file or beside it, so find out whether the game may use it")
    return answer | {"sheet": str(sheet), "use": f'figure: "{name}"'}


def add_creature(args, game, made, model, source, name, no_person):
    """Makes the figure of a model with bones that are not those of a person. `no_person` says why, when its name does not."""
    sheet = game / "out" / f"{name}.png"
    sheet.parent.mkdir(parents=True, exist_ok=True)
    try:
        told = creature_add.make(model, made, name, f"{name} {source.stem} {model.title}", args.height, sheet=sheet)
    except Refused as no_creature:
        if no_person is None:
            raise
        raise Refused(f"{no_person.why}. As an animal it does not work either: {no_creature.why}", no_person.valid, EXAMPLE) from no_creature
    (made / "recipe.json").write_text(creature_add.recipe(model, source.name, told))
    to = game / "assets/figures" / name
    if to.exists():
        shutil.rmtree(to)
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(made, to)
    if not model.license:
        told["missing"].append("a license: none is named in the file or beside it, so find out whether the game may use it")
    more = {"license": model.license} if model.license else {}
    return {"ok": True, "name": name, "is": "an animal", "file": str(to / f"{name}.gltf"), **told, **more, "sheet": str(sheet), "use": f'figure: "{name}"', "more": "ichor help animals"}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from", dest="source", required=True)
    p.add_argument("--game", required=True)
    p.add_argument("--name", default="")
    p.add_argument("--height", type=float)
    p.add_argument("--moves", choices=figure_fit.FIGURES)
    try:
        answer = add(p.parse_args())
    except Refused as e:
        failed = {"why": e.why}
        if e.valid:
            failed["valid"] = [str(v) for v in e.valid]
        failed["example"] = e.example or EXAMPLE
        answer = {"ok": False, "failed": [failed]}
    print(json.dumps(answer, ensure_ascii=False, separators=(",", ":")))
    sys.exit(0 if answer["ok"] else 1)


if __name__ == "__main__":
    main()
