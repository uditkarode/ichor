# /// script
# requires-python = ">=3.12"
# ///
"""Writes into glTF files what their materials are, in the `extras` that the engine reads, and has the words for what things are.

Run it with: uv run tools/facts.py LIST FILE.gltf...
A list is one of tools/facts_*.txt: alley, street, cafe or props. Each line has the name of a material, and then:
  is=WORD     what it is, and
  like=WORD   what it sounds like, which each material has to say
  varnish=N   a layer of clear varnish that is this rough
  base=R,G,B  what the color in its picture is multiplied with
  rough=N     how rough it is, from 0 to 1, where a picture does not say more
  gray=N      for a floor outside, the share of its color that feet, wheels and weather have taken, from 0 to 1
  finished    for walls, floors and painted wood: its pictures show weather, wear and gloss already, and the engine adds none
  relief=WORD what its bumps do: shadows for casting some in the sun, carved for being there as triangles
  glow=R,G,B  the light that it gives off, in kilocandelas for each square meter
A line [NAME] begins the materials of the model with that name. Whatever is unknown, missing or said twice is refused.

For all words and what they mean: uv run tools/facts.py words
"""
import difflib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / "pkg"

# What a material can be, in `is` of its extras. pkg/scene/wear.blood reads these words.
MATERIALS = {
    "plain": "none of the others: neither weather nor wear shows on it",
    "leaves": "leaves, grass and flowers, which pass light on",
    "trunk": "the bark of a tree",
    "twigs": "thin branches",
    "wood": "wood without paint or varnish",
    "paint": "painted wood",
    "wall": "stone, brick and plaster, which rain and soot leave their traces on",
    "road": "where cars drive",
    "sidewalk": "where people walk, squares and terraces too",
    "curb": "the edge of a sidewalk",
    "ground": "any other floor outside: a court, a path, gravel",
    "pane": "the glass of a window or a door between a room and the open, see-through or with a picture of the room behind it",
    "door": "the leaf of a door between a room and the open, whatever it is made of",
    "glass": "all other glass that one looks through, and what is drunk out of it. Frosted glass that glows is plain",
    "curtain": "curtains and blinds",
    "awning": "cloth that is stretched over a frame",
    "decal": "paint, dirt or a crack on another surface, which throws no shadow",
}
# What a node can be, in `is` of its extras. The kinds after the first two are those that script/runtime/scenery.ts takes away.
NODES = {
    "fixed": "part of the place: houses, ground, lamps on walls",
    "item": "a small thing that someone put down, such as a glass or a jacket. `on` says on what",
    "advert": "a case with a lit poster",
    "barrier": "a rail with flower boxes that closes off a terrace",
    "bench": "a bench",
    "bicycle": "a bicycle",
    "bike_stand": "a hoop to lock bicycles to",
    "bin": "a bin for garbage",
    "bin_bag": "a bag of garbage",
    "bollard": "a post that keeps cars off the pavement",
    "box": "a box of cardboard",
    "bus": "a bus",
    "cabinet": "a cabinet for cables",
    "car": "a car",
    "chair": "a chair",
    "coat_rack": "a stand for coats",
    "column": "a column with posters",
    "crate": "a crate of plastic",
    "fountain": "a fountain",
    "hand_truck": "a hand truck",
    "hedge": "a clipped hedge in a box",
    "kiosk": "a stand that sells newspapers",
    "lamp_post": "a street lamp on its post",
    "moped": "a moped",
    "planter": "a tub with a plant",
    "scooter": "a motor scooter",
    "sign": "a sign on its post",
    "signal": "a traffic light",
    "stool": "a stool",
    "table": "a table",
    "tree": "a tree",
    "trolley": "a serving trolley",
    "van": "a van",
}
# What something can sound like. pkg/sound/stuff.blood reads these words.
SOUNDS = ("stone", "plaster", "brick", "wood", "glass", "metal", "fabric", "grass", "plastic", "ceramic", "rubber")

# What each material has to say.
NEEDED = {"is": ("what it is", MATERIALS), "like": ("what it sounds like", SOUNDS)}
# What the bumps of a material can do. pkg/scene/wear.blood reads these words.
RELIEFS = ("shadows", "carved")

NUMBERS = {"varnish": 1, "base": 3, "rough": 1, "gray": 1, "glow": 3}
# Those of them that go from 0 to 1.
SHARES = ("varnish", "rough", "gray")
KEYS = ("is", "like", "relief", "finished", *NUMBERS)
# What the engine adds weather, wear and gloss to, unless it is finished.
AGES = ("wall", "paint", "road", "sidewalk", "curb", "ground")


def refuse(text):
    raise SystemExit(text)


def word(w, known, what):
    """`w`, if it is one of the known words for `what`."""
    if w not in known:
        refuse(f"\"{w}\" is no word for {what}. The words are {', '.join(known)}")
    return w


def material(w, of):
    return word(w, MATERIALS, f"what the material {of} is")


def node(w, of):
    return word(w, NODES, f"what the node {of} is")


def sound(w, of):
    return word(w, SOUNDS, f"what the material {of} sounds like")


def bumps(w, of):
    return word(w, RELIEFS, f"what the bumps of {of} do")


def fact(text, of, place):
    """One word of a line, as its key and its value."""
    key, _, value = text.partition("=")
    if text == "finished":
        return key, True
    if key not in KEYS or key == "finished" or not value:
        refuse(f"{place}: {of} has \"{text}\". What can be said is {', '.join(k if k == 'finished' else f'{k}={k[0].upper()}' if k in NUMBERS else f'{k}=WORD' for k in KEYS)}")
    if key not in NUMBERS:
        return key, {"is": material, "like": sound, "relief": bumps}[key](value, f"{of} ({place})")
    try:
        numbers = [float(x) for x in value.split(",")]
    except ValueError:
        numbers = []
    if len(numbers) != NUMBERS[key]:
        refuse(f"{place}: {of} has \"{text}\". {key} needs {'a number' if NUMBERS[key] == 1 else f'{NUMBERS[key]} numbers with commas between them'}")
    if key in SHARES and not 0 <= numbers[0] <= 1:
        refuse(f"{place}: {of} has \"{text}\". {key} goes from 0 to 1")
    return key, numbers


def parse(text, file, models=None):
    """What a list says: the facts by the name of the material, in a dictionary for each model, and those before the first model under "".
    `models` are those that it can have, or None where whoever reads it does not know them."""
    out = {"": {}}
    model = ""
    for number, line in enumerate(text.splitlines(), 1):
        place = f"{file}:{number}"
        if not line.strip() or line.startswith("#"):
            continue
        if head := re.fullmatch(r"\[(\S+)\]", line.strip()):
            model = head[1]
            if models is not None and model not in models:
                refuse(f"{place}: there is no model {model}, " + (f"only {', '.join(models)}" if models else "since this list is about one scene, whose materials stand below no name in brackets"))
            if model in out:
                refuse(f"{place}: [{model}] is there twice")
            out[model] = {}
            continue
        name, *said = line.split()
        if name in out[model]:
            refuse(f"{place}: {name} is there twice")
        facts = [fact(x, name, place) for x in said]
        if twice := {k for k, _ in facts if sum(k == other for other, _ in facts) > 1}:
            refuse(f"{place}: {name} says {', '.join(sorted(twice))} twice")
        for key, (what, words) in NEEDED.items():
            if key not in dict(facts):
                refuse(f"{place}: {name} does not say {what}. Add {key}= with one of: {', '.join(words)}")
        out[model][name] = facts = dict(facts)
        if "finished" in facts and facts["is"] not in AGES:
            refuse(f"{place}: {name} is finished, which only {', '.join(AGES)} can be. Nothing else gets weather, wear or gloss from the engine")
        if "finished" in facts and "gray" in facts:
            refuse(f"{place}: {name} is finished, so it keeps the color of its picture, and gray takes some of it. Leave one of the two out")
    return out


def read(name, models=None):
    path = HERE / f"facts_{name}.txt"
    if not path.exists():
        refuse(f"there is no list {name}, only {', '.join(sorted(p.stem.removeprefix('facts_') for p in HERE.glob('facts_*.txt')))}")
    return parse(path.read_text(), f"tools/{path.name}", models)


def light(m, glow):
    """Lets a material give off light, in kilocandelas for each square meter. A factor goes up to 1, and what is more is its strength."""
    most = max(1.0, *glow)
    m["emissiveFactor"] = [x / most for x in glow]
    m.get("extensions", {}).pop("KHR_materials_emissive_strength", None)
    if most > 1:
        m.setdefault("extensions", {})["KHR_materials_emissive_strength"] = {"emissiveStrength": most}


def put(m, facts):
    """Writes what holds for a material into it."""
    m["extras"] = m.get("extras", {}) | {k: facts[k] for k in (*NEEDED, "relief", "finished") if k in facts}
    if "gray" in facts:
        m["extras"]["gray"] = facts["gray"][0]
    if "varnish" in facts:
        m.setdefault("extensions", {})["KHR_materials_clearcoat"] = {"clearcoatFactor": 1.0, "clearcoatRoughnessFactor": facts["varnish"][0]}
    if "glow" in facts:
        light(m, facts["glow"])
    gloss = m.get("extensions", {}).get("KHR_materials_pbrSpecularGlossiness")
    if "rough" in facts:
        if gloss is not None:
            gloss["glossinessFactor"] = 1 - facts["rough"][0]
        else:
            m.setdefault("pbrMetallicRoughness", {})["roughnessFactor"] = facts["rough"][0]
    if "base" in facts:
        holder, key = (gloss, "diffuseFactor") if gloss is not None else (m.setdefault("pbrMetallicRoughness", {}), "baseColorFactor")
        holder[key] = facts["base"] + holder.get(key, [1, 1, 1, 1])[3:]


def tell(g, facts, file, source):
    """Writes facts into the materials of a glTF file that is open as `g`, and returns the names that it does not have. A material
    that does not say afterwards what it is and what it sounds like, or that says it with an unknown word, is refused. `file` and
    `source` are where the materials and the facts are, for messages."""
    names = [m.get("name", f"number {i}, which has no name") for i, m in enumerate(g["materials"])]
    for name, m in zip(names, g["materials"]):
        if name in facts:
            put(m, facts[name])
    for key, (what, words) in NEEDED.items():
        if silent := [n for n, m in zip(names, g["materials"]) if key not in m.get("extras", {})]:
            refuse(f"{file}: nothing says {what}, for these materials: {', '.join(silent)}. Add a line for each to {source}, such as \"{silent[0]} is=plain like=stone\". The words for {key}= are {', '.join(words)}")
    for name, m in zip(names, g["materials"]):
        material(m["extras"]["is"], f"{name} of {file}")
        sound(m["extras"]["like"], f"{name} of {file}")
        # The engine draws glass clear, and its own light and what it spreads would be lost.
        if m["extras"]["is"] == "glass" and (any(m.get("emissiveFactor", ())) or "KHR_materials_diffuse_transmission" in m.get("extensions", {})):
            refuse(f"{file}: {name} is glass, which one looks through, and it glows or spreads light. Say is=plain in {source}, which is right for frosted glass and the covers of lamps, or take its light away")
    if used := {k for m in g["materials"] for k in m.get("extensions", {})}:
        g["extensionsUsed"] = sorted({*g.get("extensionsUsed", []), *used})
    return sorted(set(facts) - set(names))


def tell_all(g, facts, file, source):
    """The same for a file that has to have all of the names."""
    if missing := tell(g, facts, file, source):
        names = sorted({m["name"] for m in g["materials"]})
        refuse(f"{source} has names that are not in {file}: {', '.join(missing)}. Take them out, or name what the file has. Most like {missing[0]} are: {', '.join(difflib.get_close_matches(missing[0], names, 5, 0))}")


def main(name, files):
    source = f"tools/facts_{name}.txt"
    lists, missing, files = read(name), None, [Path(f) for f in files]
    if lists[""] and (idle := [k for k in lists if k and k not in [f.stem for f in files]]):
        refuse(f"{source} has a part for {', '.join(idle)}, and the files are {', '.join(f.stem for f in files)}")
    for path in files:
        g = json.loads(path.read_text())
        # A list with models has the materials of this one below its name.
        facts = {f"{path.stem}_{k}": v for k, v in lists[path.stem].items()} if path.stem in lists else lists[""]
        if not facts:
            refuse(f"{source} says nothing about {path.stem}. It has {', '.join(k for k in lists if k)}")
        absent = set(tell(g, facts, path, source))
        missing = absent if missing is None else missing & absent
        part = path.with_name(path.name + ".part")
        part.write_text(json.dumps(g))
        os.replace(part, path)
    if missing:
        refuse(f"{source} has names that are in none of the files: {', '.join(sorted(missing))}")


def engine_words():
    """The words that the engine reads, for materials and for sounds."""
    matters = (ENGINE / "scene/wear.blood").read_text()
    stuffs = (ENGINE / "sound/stuff.blood").read_text()
    return re.findall(r'\("(\w+)", \.\w+\)', matters.partition("const MATTERS")[2].partition("\n]")[0]), re.findall(r'"(\w+)" => \.Some', stuffs)


def words():
    """All words with what they mean."""
    matters, sounds = engine_words()
    print("Materials, with is=")
    for w, means in MATERIALS.items():
        print(f"  {w:11} {means}" + ("" if w in matters else ". The engine takes it for a word that it does not know"))
    print("Nodes, with is=")
    for w, means in NODES.items():
        print(f"  {w:11} {means}")
    print("Sounds of materials, with like=\n  " + " ".join(SOUNDS))


if __name__ == "__main__":
    if sys.argv[1:] == ["words"]:
        words()
    elif len(sys.argv) < 3:
        sys.exit(__doc__)
    else:
        main(sys.argv[1], sys.argv[2:])
