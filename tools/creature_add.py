"""Makes the figure of an animal or of another creature out of a model with bones, as `ichor add character` does with models that
are no people. It takes the clips of the model by what they do, and gives it the gaits that it lacks."""
import json
import pathlib

import creature
import creature_borrow
import creature_gait
import creature_write
import figure_read
from figure_read import Refused

# Whose clips other animals with four legs get for what they can't do themselves.
LENDER = pathlib.Path(__file__).resolve().parent.parent / "assets/animals/wolf/wolf.gltf"
# What the engine does by itself for each creature.
BY_ITSELF = "eat, drink, sniff, bark, howl, attack, shake, wag, sit, lie, sleep and die"


def without(model, names):
    """Takes the parts away that have these materials."""
    model.parts = [p for p in model.parts if not (p.look is not None and p.look >= 0 and model.looks[p.look].name in names)] if names else model.parts
    return model


def make(model, to, name, words, height=None, lends=True, but=(), sheet=None):
    """Writes the figure into the folder `to`. Returns what there is to tell about it."""
    own = creature.Creature(model, height, words)
    if not own.legs and not own.clips:
        raise Refused(f"the model in {model.path.name} is no person, and it has neither feet on the ground nor clips, so nothing tells how it moves")
    kind = creature.kind_of(words)
    if kind and len(own.legs) != (2 if creature.BIRDS.search(kind) else 4):
        raise Refused(f"the model in {model.path.name} should be a {kind}, but {len(own.legs)} feet were found that touch the ground. All feet have to stand on it in one of its clips or in the pose of the file, and nothing else may be in the file")
    told = {"matched": [], "guessed": [], "missing": []}
    had = [m.label for m in own.clips if m.role not in but]
    lent = []
    if lends and len(own.legs) == 4 and LENDER.exists():
        lender = creature.Creature(figure_read.read(LENDER, LENDER.parent), None, "wolf")
        if own.shoulder > 0.95:
            # Cattle and horses do not sit down as dogs do.
            lender.clips = [m for m in lender.clips if m.role != "sit"]
        lent = creature_borrow.lend(own, lender, but)
    made = creature_gait.complete(own)
    fitted, counts = creature_write.write(own, to, name, words.split()[0], False)
    if sheet:
        creature_write.sheet(own, fitted, sheet)
    told["matched"].append(f"its body: {len(own.legs)} legs, {len(own.neck)} bones of the neck, {len(own.tail)} of the tail{', a jaw' if own.jaw >= 0 else ''}{', wings' if len(own.wings) > 1 else ''}. The head was found {own.how_head}")
    told["guessed"].append(f"its size: {own.how_size}")
    unnamed = [m for m in own.clips if not m.by_name and m.label in had and m.label not in made]
    if unnamed:
        told["guessed"].append("what clips do whose names do not say it, by how they move: " + ", ".join(f"{m.name!r} is {m.label}" for m in unnamed))
    if lent:
        told["guessed"].append(f"clips that the model lacks, which come from the wolf of the library: {', '.join(lent)}")
    if made:
        told["guessed"].append(f"gaits that its clips do not have, made out of its walk or out of how it stands: {', '.join(made)}")
    if not any(m.role in creature.GAITS for m in own.clips):
        told["missing"].append("a clip that walks, so it glides over the ground")
    if own.jaw < 0:
        told["missing"].append("a bone of the jaw, so its mouth stays shut")
    does = {m.label: {"seconds": round(float(m.seconds), 2)} | ({"meters_a_second": round(float(m.speed), 2)} if m.speed else {}) for m in own.clips}
    return {"height": round(float(own.height), 2), "shoulder": round(float(own.shoulder), 2), "triangles": dict(zip(("near", "middle", "far"), counts)), "clips": does, **told, "also": f"without a clip it can {BY_ITSELF}"}


def recipe(model, source, told):
    return json.dumps({"source": source, "model": model.path.name, "title": model.title, "author": model.author, "license": model.license, **told}, indent=1, ensure_ascii=False) + "\n"
