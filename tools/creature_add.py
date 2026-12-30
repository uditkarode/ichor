"""Makes the figure of an animal or of another creature out of a model with bones and NAME.animal.json beside it, which says how it
is built and what its clips do. `ichor add character ... moves=animal` and tools/animals.py use it."""
import json
import pathlib
import shutil
import tempfile

import creature
import creature_borrow
import creature_clips
import creature_file
import creature_gait
import creature_plan
import creature_write
import figure_read
from figure_read import Refused

LIBRARY = pathlib.Path(__file__).resolve().parent.parent / "assets/animals"
KINDS = (".glb", ".gltf")
EXAMPLE = "ichor add character downloads/horse.glb name=horse game=games/farm moves=animal"
# What the engine does by itself for each creature.
BY_ITSELF = "eat, drink, sniff, bark, howl, attack, shake, wag, sit, lie, sleep and die"


def finder(folders):
    """A function that returns the finished creature of a name, out of the first folder that has it."""

    def find(name):
        there = {p.parent.name: p.parent for f in reversed(folders) for p in sorted(f.glob("*/creature.json"))}
        if name not in there:
            raise Refused(f"borrow names the {name}, and there is no such animal. Those of the library are made with: uv run tools/animals.py", there)
        try:
            return creature.Finished(there[name])
        except (KeyError, OSError):
            raise Refused(f"the {name} in {there[name]} was made by other tools than these. Make it again before others borrow its clips") from None

    return find


def make(model, told, to, name, find, sheet):
    """Writes the figure into the folder `to`. Returns what there is to tell about it."""
    names = creature_file.told_apart([look.name for look in model.looks])
    words = {k: told.materials.get(n) for k, n in enumerate(names)} | {-1: told.materials.get(creature_file.NO_MATERIAL)}
    model.parts = [p for p in model.parts if words[-1 if p.look is None else p.look] != "nothing"]
    if not model.parts:
        raise told.refused([Refused("materials leaves everything out")])
    clear = [n for k, n in enumerate(names) if words[k] not in (None, "thing", "nothing") and model.looks[k].passes > 0]
    if clear:
        model.left_out.append(figure_read.left_out(model.path.name, "the light through", "material", clear, 'Here it goes only through what is a "thing"'))
    own = creature.Creature(model, told)
    own.words = words
    slips = {m.label: (m.speed, m.ground_speed()) for m in own.clips if m.does in creature_file.GAITS}
    lent = creature_borrow.lend(own, find)
    made = creature_gait.complete(own)
    fitted, counts = creature_write.write(own, to, name)
    creature_write.sheet(own, fitted, sheet)
    does = {m.label: {"seconds": round(float(m.seconds), 2)} | ({"meters_a_second": round(float(m.speed), 2)} if m.speed else {}) for m in own.clips}
    out = {"height": round(float(own.height), 2), "shoulder": round(float(own.shoulder), 2), "triangles": dict(zip(("near", "middle", "far"), counts)), "clips": does}
    out |= {"borrowed": told.borrow, "clips_from": lent} if told.borrow else {}
    out |= {"made": {k: f"out of {v}" for k, v in made.items()}} if made else {}
    slips = [f"{n} has a speed of {said} in the file, and its feet go by at about {seen:.2f}" for n, (said, seen) in slips.items() if abs(seen / said - 1) > 0.25]
    out |= {"feet_slip": slips} if slips else {}
    return out | {"also": f"without a clip it can {BY_ITSELF}"}


def notes(model):
    """What to tell about a model beside its figure, which is only there when something was left out."""
    return {"notes": model.left_out} if model.left_out else {}


def recipe(model, told, made):
    """Where a figure comes from, which goes beside it."""
    return json.dumps({"about": told.about, "source": told.source, "model": model.path.name, "title": model.title, "author": model.author, "license": told.license, **made}, indent=1, ensure_ascii=False) + "\n"


def read(path):
    """The model and its clips. Those without bones are refused."""
    if path.suffix.lower() not in KINDS:
        raise Refused(f"{path.name} is no glTF file. Export the animal as glTF with its bones and animations, as Blender does", KINDS, EXAMPLE)
    if not path.is_file():
        raise Refused(f"there is no file {path}", (), EXAMPLE)
    model = figure_read.read(path)
    if not any(p.joints is not None for p in model.parts):
        raise Refused(f"the model in {path.name} has no bones, and an animal needs them to move", (), EXAMPLE)
    return model, creature_clips.clips_of(model)


def add(source, game, name, height=None):
    """Makes the figure of an animal for a game. A model without its file gets one with empty fields, and is refused."""
    if height is not None:
        raise Refused(f"height= is for people. The size of an animal is in {creature_file.path_beside(source).name}: shoulder is {creature_file.FIELDS['shoulder']}", (), EXAMPLE)
    model, clips = read(source)
    path = creature_file.path_beside(source)
    if not path.exists():
        path.write_text(json.dumps(creature_file.blank(model, clips), indent=1, ensure_ascii=False) + "\n")
    out = game / "out"
    try:
        with tempfile.TemporaryDirectory() as scratch:
            made = pathlib.Path(scratch) / "made"
            told = creature_file.read(path, model, clips)
            answer = make(model, told, made, name, finder([game / "assets/figures", LIBRARY]), out / f"{name}.png")
            (made / "recipe.json").write_text(recipe(model, told, answer))
            to = game / "assets/figures" / name
            shutil.rmtree(to, ignore_errors=True)
            shutil.copytree(made, to)
    except Refused as e:
        if e.file:
            e.has = shown(figure_read.read(source), clips, out, name, path) | e.has
        raise
    return {"ok": True, "name": name, "is": "an animal", "file": str(to / f"{name}.gltf"), **answer, **notes(model), "license": told.license, "sheet": str(out / f"{name}.png"), "use": f'figure: "{name}"', "more": "ichor help animals"}


def shown(model, clips, out, name, path):
    """All that somebody needs to fill in the file of a model: what the model has, and pictures of its bones and its clips."""
    raw = creature_plan.Raw(model)
    pictures = [out / f"{name}_bones.png"] + ([out / f"{name}_clips.png"] if clips else [])
    creature_plan.bones(raw, pictures[0])
    if clips:
        creature_plan.clips(raw, clips, pictures[1])
    next_ = f"Fill in {path.name} and run this again. The pictures show each bone with its number in `nodes`, and what the clips do. null says that the animal has none, such as a jaw"
    return creature_file.there(model, clips, raw.used) | {"pictures": [str(p) for p in pictures], "next": next_}
