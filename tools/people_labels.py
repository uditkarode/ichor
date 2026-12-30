"""Reads what tools/labels/people says about the people that the tools build: who they are, where skin, hair and each garment are, what
those are made of, and which way hair and threads run. The tools find none of that out by themselves: what is missing or wrong stops them
with a message that says what to add.

A folder NAME for each person has
NAME.body.json          who it is. Its fields are in `PERSON`
PICTURE.png             flat colors in the coordinates of a texture: which thing is where. Where it is transparent, the texture is not used
PICTURE.json            what each color of that picture is: {"#c08060": {"is": "skin"}, "#203040": {"is": "cloth", "garment": "jacket", "fabric": "wool"}}
PICTURE_strands.png     which way hair runs to its tips, as gray: 0 is to the right of the texture, 64 down, 128 to the left and 192 up
PICTURE_threads.png     which way the warp of cloth runs, as gray: 0 is to the right, 64 to the lower right, 128 down and 192 to the lower left

A folder ID for each scan of tools/scans.py has the first three, in the coordinates of the scan's own texture after `scans.taken` moved the parts of
it that shared a place. Its warp runs along the bones, as that of sleeves and trousers does. It also has
ID_bones.png, .json     which bone each place moves with: {"#4060c0": {"bone": "leftUpperArm"}}
ID_strands.png          which way hair runs to its tips, as a direction in space: red, green and blue are x, y and z, from -1 at 0 to 1 at 255

A color has these fields:
is          one of `KINDS`
garment     what the garment is called. `cloth` needs it
fabric      one of `FABRICS`. `cloth` needs it, and nothing else has it
part        which part of a garment, of skin or of hair it is, or which thing, by one of `PARTS`
drop        true for what a scan has too much, like the floor of the scanner. The tools take it away
"""
import json
import pathlib
import re

import numpy as np
from PIL import Image
from scipy import ndimage

import licenses

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOLDER = ROOT / "tools/labels/people"


class Refused(Exception):
    """Something is not said, or is said wrongly. The message says what to change."""


def fabrics(path=ROOT / "pkg/scene/fabrics.blood"):
    """The names of the fabrics that the engine has."""
    found = re.search(r"FABRICS: \[str; \d+\] = \[(.*?)\]", path.read_text())
    names = tuple(re.findall(r'"(\w+)"', found[1])) if found else ()
    if not names:
        raise Refused(f"{path} has no names of fabrics. They are read from its line FABRICS: [str; COUNT] = [NAMES]")
    return names


# The fabrics of the engine. A picture for it has their numbers, which begin at 1.
FABRICS = fabrics()
# What a picture of a person shows of the body itself, without hair.
BARE = ("skin", "eyes", "mouth", "nails")
# How glossy leather is at least. The engine draws clothes with a roughness of 0.95 - 2 * gloss, so this is 0.45.
LEATHER = 0.25
KINDS = ("skin", "eyes", "hair", "lashes", "mouth", "nails", "glasses", "cloth", "thing")
FIELDS = ("is", "garment", "fabric", "part", "drop")
# The words for `part`, by what a color is. Tools look for some of them by name.
PARTS = {
    "skin": ("lips", "whorl"),
    "hair": ("beard", "whorl"),
    "cloth": ("band", "belt", "brim", "crown", "hood", "letters", "lining", "print", "trim", "waxed"),
    "thing": ("bracelet", "buckle", "button", "cufflink", "cup", "earring", "floor", "hair tie", "hairpin", "handle", "necklace", "phone", "ring", "rivet", "snap", "sole", "watch", "zipper"),
}
PERSON = {
    "person": "\"woman\", \"man\" or \"child\"",
    "bones": "the node of each bone by its name in `BONES`, or the name of a file with that. For a scan it has places, as `PLACES` says",
    "materials": "for each material of the model, its `layer` and its `labels`, the picture that says what is where",
    "hair": "the style of tools/hair.py for hair that is grown, and what differs from it",
    "figures": "for each figure that the tools make out of a scan, its `about` as below, and its `hair` as above if some is grown",
    "about": "a line about how they look, for whoever chooses a figure, like \"woman, brown hair, glasses, dark red blazer\"",
    "source": "where the model comes from",
    "license": "the license of the model, by its word in licenses/sources.json",
}
WHO = ("woman", "man", "child")
# The bones of VRM 1.0, `root` for what carries them all, and the joints of a face, which VRM has no names for. Then those that every person
# has to have.
SIDED = ("UpperLeg", "LowerLeg", "Foot", "Toes", "Shoulder", "UpperArm", "LowerArm", "Hand", *(f"{f}{k}" for f, ks in (("Thumb", ("Metacarpal", "Proximal", "Distal")), *((f, ("Proximal", "Intermediate", "Distal")) for f in ("Index", "Middle", "Ring", "Little"))) for k in ks))
FACE = ("UpperLid", "LowerLid", "InnerBrow", "OuterBrow", "Cheek", "Masseter", "UpperLip", "LowerLip", "LipCorner", "Canine")
BONES = ("root", "hips", "spine", "chest", "upperChest", "neck", "head", "leftEye", "rightEye", "jaw", "middleBrow", "nose", "tongue", "upperLip", "lowerLip", *(f"{s}{b}" for b in (*SIDED, *FACE) for s in ("left", "right")))
NEEDED = ("hips", "spine", "head", *(f"{s}{b}" for b in ("UpperLeg", "LowerLeg", "Foot", "UpperArm", "LowerArm", "Hand") for s in ("left", "right")))

# What is said about the bones of a scan, in meters and as directions, with y up and the front of the scan towards -z.
PLACES = {
    "at": "where the bone begins", "up": "the way up through this part of the body", "front": "the way that this part of the body faces",
    "fingers": "the way that the fingers point", "palm": "the way that the palm faces", "sole": "the way from the ankle straight to what the shoe stands on, as long as that is far",
}
PLACED = {
    **{b: ("at", "up", "front") for b in ("hips", "spine", "chest", "upperChest", "neck", "head")}, "leftEye": ("at",), "rightEye": ("at",),
    **{f"{s}{b}": ("at", *more) for s in ("left", "right") for b, more in (("UpperArm", ()), ("LowerArm", ()), ("Hand", ("fingers", "palm")), ("UpperLeg", ()), ("LowerLeg", ()), ("Foot", ("sole",)), ("Toes", ()))},
}
# Those that the surface of a scan moves with. The others only have a place.
MOVING = [b for b in PLACED if not b.endswith(("Eye", "Toes"))]


def listed(words):
    return ", ".join(str(w) for w in words) or "nothing"


def short(path):
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else path


def read_json(path):
    if not path.exists():
        raise Refused(f"{short(path)} is missing. tools/people_labels.py says what is in it")

    def once(pairs):
        keys = [k for k, _ in pairs]
        if twice := sorted({k for k in keys if keys.count(k) > 1}):
            raise Refused(f"{short(path)} has {listed(twice)} more than once")
        return dict(pairs)

    try:
        out = json.loads(path.read_text(), object_pairs_hook=once)
    except json.JSONDecodeError as e:
        raise Refused(f"{short(path)} is not JSON: {e}") from None
    if not isinstance(out, dict):
        raise Refused(f"{short(path)} has to be an object, {{...}}")
    return out


def check_color(where, color, x):
    """Refuses what a color cannot be."""
    if not re.fullmatch("#[0-9a-f]{6}", color):
        raise Refused(f"{where} has the color {color!r}. Colors are written as #rrggbb, in small letters")
    if not isinstance(x, dict):
        raise Refused(f'{where}: {color} needs an object such as {{"is": "skin"}}')
    if wrong := [k for k in x if k not in FIELDS]:
        raise Refused(f"{where}: {color} has the field {listed(wrong)}, which nobody reads. The fields are {listed(FIELDS)}")
    if "is" not in x:
        raise Refused(f"{where}: {color} does not say what it `is`: {listed(KINDS)}")
    if x["is"] not in KINDS:
        raise Refused(f"{where}: {color} is {x['is']!r}, which is not one of {listed(KINDS)}")
    if x["is"] == "cloth":
        if not x.get("garment"):
            raise Refused(f"{where}: {color} is cloth and needs a `garment`, like \"jacket\"")
        if "fabric" not in x:
            raise Refused(f"{where}: {color}, {x['garment']}, needs a `fabric`: {listed(FABRICS)}")
        if x["fabric"] not in FABRICS:
            raise Refused(f"{where}: {color}, {x['garment']}, is of {x['fabric']!r}. The fabrics are {listed(FABRICS)}")
    elif wrong := [k for k in ("garment", "fabric") if k in x]:
        raise Refused(f"{where}: {color} is {x['is']} and has a {listed(wrong)}, which only cloth has")
    if "part" in x and x["part"] not in PARTS.get(x["is"], ()):
        raise Refused(f"{where}: `part` of {color} is {x['part']!r}. The parts of {x['is']} are {listed(PARTS.get(x['is'], ()))}. A new word goes into PARTS of tools/people_labels.py")
    if x.get("drop", True) is not True:
        raise Refused(f"{where}: `drop` of {color} is {x['drop']!r}. It is true, or is not there")


def check_bone(where, color, x):
    """Refuses what a color of a picture of bones cannot be."""
    if not re.fullmatch("#[0-9a-f]{6}", color):
        raise Refused(f"{where} has the color {color!r}. Colors are written as #rrggbb, in small letters")
    if not isinstance(x, dict) or set(x) != {"bone"} or x["bone"] not in MOVING:
        raise Refused(f'{where}: {color} is {x!r}. It needs an object such as {{"bone": "head"}}, with one of {listed(MOVING)}')


class Labels:
    """A label picture. `kinds` has what its colors are, and `at` the number of the kind at each pixel. Pixels that are not used take the
    nearest, so that what lies on the rim of a part of the texture finds its own label."""

    def __init__(self, path, check=check_color):
        self.path, said = path, read_json(path.with_suffix(".json"))
        if not path.exists():
            raise Refused(f"{short(path)} is missing, the picture whose colors {path.stem}.json names")
        for color, x in said.items():
            check(short(path.with_suffix(".json")), color, x)
        a = np.asarray(Image.open(path).convert("RGBA")).astype(np.uint32)
        flat = a[..., 0] << 16 | a[..., 1] << 8 | a[..., 2]
        self.used = a[..., 3] > 0
        if not self.used.any():
            raise Refused(f"{short(path)} is empty")
        there, first, back, count = np.unique(flat[self.used], return_index=True, return_inverse=True, return_counts=True)
        names, places = [f"#{c:06x}" for c in there], np.argwhere(self.used)
        for name, k, much in zip(names, first, count):
            if name not in said:
                y, x = places[k]
                raise Refused(f"{short(path)} has the color {name} at {x}, {y} and at {much - 1} more pixels, which {path.stem}.json does not name. It names {listed(said)}")
        if gone := [c for c in said if c not in names]:
            raise Refused(f"{path.stem}.json names {listed(gone)}, which {short(path)} does not have. It has {listed(names)}")
        self.kinds = [said[c] for c in names]
        whole = np.zeros(flat.shape, np.int16)
        whole[self.used] = back.ravel()
        if not self.used.all():
            near = ndimage.distance_transform_edt(~self.used, return_distances=False, return_indices=True)
            whole = whole[near[0], near[1]]
        self.at = whole

    def which(self, **said):
        """Which kinds have these fields. A field can have one of several values."""
        fits = lambda x, k, v: x.get(k) in v if isinstance(v, (tuple, list, set)) else x.get(k) == v
        return np.array([all(fits(x, k, v) for k, v in said.items()) for x in self.kinds])

    def where(self, **said):
        return self.which(**said)[self.at]

    def share(self, size, soft=0.0, **said):
        """How much of each pixel of a picture of that size is such a thing, from 0 to 1. Borders get `soft` over so many pixels."""
        return self.sized(self.which(**said), size, soft)

    def sized(self, kinds, size, soft=0.0):
        """The same for the kinds that `kinds` is true for."""
        out = np.asarray(Image.fromarray(kinds[self.at].astype(np.float32)).resize((size, size), Image.BILINEAR if size > len(self.at) else Image.BOX))
        return np.clip(ndimage.gaussian_filter(out, soft), 0, 1) if soft else out

    def of(self, uv):
        """The number of the kind at places of the texture, which begins at the top left."""
        h, w = self.at.shape
        return self.at[np.clip((uv[..., 1] % 1 * h).astype(int), 0, h - 1), np.clip((uv[..., 0] % 1 * w).astype(int), 0, w - 1)]

    def fabrics(self):
        """The number that the engine has for the fabric of each kind, 0 for what is none."""
        return np.array([FABRICS.index(x["fabric"]) + 1 if "fabric" in x else 0 for x in self.kinds])


def polished(gloss, labels):
    """A square picture of gloss, from 0 to 1, in which leather is as glossy as leather is."""
    return np.maximum(gloss, LEATHER * labels.share(len(gloss), fabric="leather"))


def ways(path, size, turns=1):
    """A picture of angles in another size, as their cosines and sines. With 2 `turns` the ends of a way are alike, as with threads, and
    the angles that come out are twice as large."""
    if not path.exists():
        raise Refused(f"{short(path)} is missing, the picture of which way {'threads' if turns == 2 else 'hair'} runs. tools/people_labels.py says how it is read")
    with Image.open(path) as img:
        if img.mode != "L":
            raise Refused(f"{short(path)} has to be gray with 8 bits, and is {img.mode}")
        a = np.asarray(img).astype(np.float32) * (np.pi / 128)
    c, s = (np.asarray(Image.fromarray(x).resize((size, size), Image.BILINEAR)) for x in (np.cos(a), np.sin(a)))
    long = np.maximum(np.hypot(c, s), 1e-6)
    return c / long, s / long


def directions(path):
    """A picture of directions in space, as unit vectors."""
    if not path.exists():
        raise Refused(f"{short(path)} is missing, the picture of which way the hair of a scan runs. tools/people_labels.py says how it is read")
    with Image.open(path) as img:
        if img.mode not in ("RGB", "P"):
            raise Refused(f"{short(path)} has to have red, green and blue with 8 bits each, or a palette of them, and is {img.mode}")
        d = np.asarray(img.convert("RGB")).astype(np.float32) / 127.5 - 1
    return d / np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-6)


class Person:
    """What a folder of tools/labels/people says about someone."""

    def __init__(self, name, folder=FOLDER, needs=("person", "bones", "materials", "source", "license")):
        self.name, self.folder = name, folder / name
        self.path = self.folder / f"{name}.body.json"
        if not self.path.exists():
            there = sorted(p.parent.name for p in folder.glob("*/*.body.json"))
            raise Refused(f"{short(self.path)} is missing, which says who {name} is. It needs {listed(needs)}. There are {listed(there)}")
        self.said = read_json(self.path)
        if wrong := [k for k in self.said if k not in PERSON]:
            raise Refused(f"{short(self.path)} has {listed(wrong)}, which nobody reads. The fields are {listed(PERSON)}")
        if missing := [k for k in needs if k not in self.said]:
            raise Refused("\n".join(f"{short(self.path)} needs `{k}`: {PERSON[k]}" for k in missing))
        if self.said["person"] not in WHO:
            raise Refused(f"{short(self.path)}: `person` is {self.said['person']!r}, which is not one of {listed(WHO)}")
        if "license" in self.said and self.said["license"] not in licenses.known():
            raise Refused(f"{short(self.path)}: `license` is {self.said['license']!r}, which licenses/sources.json does not have. It has {listed(licenses.known())}")
        bones, self.bones_in = self.said["bones"], self.path
        if isinstance(bones, str):
            self.bones_in = folder / bones
            bones = read_json(self.bones_in)
        self.bones = bones
        self.check_bones()

    def check_bones(self):
        if wrong := [k for k in self.bones if k not in BONES]:
            raise Refused(f"{short(self.bones_in)}: {listed(wrong)} is no bone. The bones are {listed(BONES)}")
        if missing := [k for k in NEEDED if not self.bones.get(k)]:
            raise Refused(f"{short(self.bones_in)} does not say which bones are {listed(missing)}")

    def check_nodes(self, there):
        """Refuses bones that the model does not have, and nodes of the model that nobody says what they are."""
        if gone := [f"{k}: {v}" for k, v in self.bones.items() if v not in there]:
            raise Refused(f"{short(self.bones_in)} names {listed(gone)}, which the model does not have. Its nodes are {listed(there)}")
        if more := [n for n in there if n not in self.bones.values()]:
            raise Refused(f"{short(self.bones_in)} does not say which bones {listed(more)} of the model are")

    def material(self, name, there=()):
        """What is said about a material of the model, whose materials are `there`."""
        known = self.said["materials"]
        if name not in known:
            raise Refused(f"{short(self.path)}: `materials` does not say what {name} is. It has {listed(known)}" + (f", and the model has {listed(there)}" if there else ""))
        return known[name]

    def labels(self, picture, check=check_color):
        return Labels(self.folder / picture, check)


class Scanned(Person):
    """What a folder of tools/labels/people says about someone who was scanned. The scan is one mesh, whose material is called "scan" there."""

    def __init__(self, name, folder=FOLDER):
        super().__init__(name, folder, ("person", "bones", "materials", "figures", "source", "license"))
        look = self.material("scan")
        if missing := [k for k in ("labels", "bones") if k not in look]:
            raise Refused(f"{short(self.path)}: the material scan needs {listed(missing)}, the names of its label pictures")
        for figure, x in self.said["figures"].items():
            if wrong := [k for k in x if k not in ("hair", "about")]:
                raise Refused(f"{short(self.path)}: {figure} has {listed(wrong)}, which nobody reads. It can have hair and about")
            if not x.get("about"):
                raise Refused(f"{short(self.path)}: {figure} needs `about`: {PERSON['about']}")
            if "hair" in x and "strands" not in look:
                raise Refused(f"{short(self.path)}: {figure} has hair, so the material scan needs `strands`, the picture of which way it runs")

    def check_bones(self):
        super().check_bones()
        where = short(self.bones_in)
        if missing := [b for b in PLACED if b not in self.bones]:
            raise Refused(f"{where} does not say where the bones {listed(missing)} are")
        for bone, x in self.bones.items():
            needs = PLACED.get(bone, ("at",))
            if not isinstance(x, dict) or set(x) != set(needs):
                raise Refused(f"{where}: {bone} is {x!r}. A bone of a scan needs these and nothing else:\n" + "\n".join(f"{k}: {PLACES[k]}, as [x, y, z]" for k in needs))
            for k, v in x.items():
                if not isinstance(v, list) or len(v) != 3 or not all(isinstance(c, (int, float)) and abs(c) < 3 for c in v):
                    raise Refused(f"{where}: `{k}` of {bone} is {v!r}, and has to be [x, y, z]: {PLACES[k]}")
                if k in ("up", "front", "fingers", "palm") and abs(np.linalg.norm(v) - 1) > 0.01:
                    raise Refused(f"{where}: `{k}` of {bone} is {np.linalg.norm(v):.3f} long. Directions are 1 long")

    def place(self, bone, what="at"):
        return np.array(self.bones[bone][what], float)

    def along(self, bone):
        """The way along a bone, towards its end."""
        side = next((s for s in ("left", "right") if bone.startswith(s)), "")
        after = {"UpperArm": "LowerArm", "LowerArm": "Hand", "UpperLeg": "LowerLeg", "LowerLeg": "Foot", "Foot": "Toes"}.get(bone.removeprefix(side))
        way = self.place(side + after) - self.place(bone) if after else self.place(bone, "fingers") if bone.endswith("Hand") else -self.place(bone, "up")
        return way / np.linalg.norm(way)


# What the `extras` of a finished figure have to say for the engine, in its skin, and in a material by its layer. One of several is enough.
OF_SKIN = ("person", "height", "eyes", "ball", "bones")
OF_LAYER = {"body": (("gloss",), ("fabrics", "fabric")), "head": (("gloss",), ("strands",)), "skin": (), "cloth": (("fabric", "fabrics"),), "eyes": (), "hair": (("strands",),), "strands": (), "lashes": (), "glasses": (), "mouth": (), "thing": ()}


def lacking(g):
    """All that the glTF file of a finished figure does not say, a line for each."""
    out = [f"asset.extras has no `{k}`" for k in ("about", "source", "license") if not g["asset"].get("extras", {}).get(k)]
    out += [f"skins[0].extras has no `{k}`" for x in g.get("skins", [])[:1] for k in OF_SKIN if k not in x.get("extras", {})]
    for m in g["materials"]:
        x = m.get("extras", {})
        if x.get("layer") not in OF_LAYER:
            out.append(f"the `layer` of the material {m['name']} is {x.get('layer')!r}, which is not one of {listed(OF_LAYER)}")
            continue
        out += [f"the material {m['name']}, a {x['layer']}, has no {' or '.join(f'`{k}`' for k in some)}" for some in OF_LAYER[x["layer"]] if not any(k in x for k in some)]
        if ("fabric" in x or "fabrics" in x) and "bolt" not in x and "threads" not in x:
            out.append(f"the material {m['name']} has a fabric, but neither `bolt` nor `threads`, which say how its threads run")
    return out


def finished(g, name):
    """Refuses a figure that lacks something."""
    if missing := lacking(g):
        raise Refused(f"{name} is not finished:\n" + "\n".join(missing))


CLIP = {
    "clip": "the name of the file that it comes from",
    "for": "whose movement it is, \"woman\" or \"man\"",
    "name": "the name by which the engine and games ask for it",
    "does": "a sentence about what someone does in it, like \"stands and waits\"",
    "loops": "true when its end goes over into its beginning, false for what is done once",
}
CLIP_MORE = {
    "from": "the second of the file at which it begins", "to": "the second at which it ends", "holds": "\"phone\" or \"cup\", what the engine puts into the right hand",
    "at": "\"ear\" or \"fingers\", where a phone is", "looks": "\"hand\" when the eyes stay on what the hand holds", "speaks": "true when the lips move in the clip itself",
    "speed": "how many meters a second it goes, for a file without the node MotionExtractionHelper",
    "in": "\"static\", \"xy\" or \"xyz\", the folder of the library that it is from, when the file is in several of them",
    "hangs": "for \"left\" and \"right\" whether that hand hangs beside the body, is on the hip or moves freely around it, so that it goes aside for a wider one: true, or a list of [from, to] in seconds of the clip. A hand that touches something or is held up is left out",
}
# The folders of the library that have clips.
CLIP_FOLDERS = ("static", "xy", "xyz")


def clips(path=FOLDER / "rocketbox.clips.json"):
    """What each clip is that tools/people.py makes, by the name of its file."""
    out = read_json(path)
    for name, x in out.items():
        if wrong := [k for k in x if k not in CLIP and k not in CLIP_MORE]:
            raise Refused(f"{short(path)}: {name} has {listed(wrong)}, which nobody reads. A clip can have {listed((*CLIP, *CLIP_MORE))}")
        if missing := [k for k in CLIP if k not in x]:
            raise Refused("\n".join(f"{short(path)}: {name} needs `{k}`: {CLIP[k]}" for k in missing))
        if x["for"] not in ("woman", "man"):
            raise Refused(f"{short(path)}: {name} is `for` {x['for']!r}, which is not one of woman, man")
        if ("from" in x) != ("to" in x) or not 0 <= x.get("from", 0) < x.get("to", 1):
            raise Refused(f"{short(path)}: {name} goes on from {x.get('from')} to {x.get('to')}. It needs both, and the first has to be before the second, or neither")
        if "speed" in x and (isinstance(x["speed"], bool) or not isinstance(x["speed"], (int, float)) or not 0 <= x["speed"] < float("inf")):
            raise Refused(f"{short(path)}: {name} has the `speed` {x['speed']!r}. It is a number of meters a second, 0 or more")
        if "in" in x and x["in"] not in CLIP_FOLDERS:
            raise Refused(f"{short(path)}: {name} is `in` {x['in']!r}, which is not one of {listed(CLIP_FOLDERS)}")
    return out


def clip_of(who, name, path=FOLDER / "rocketbox.clips.json"):
    """The name of the file with a clip for a woman or a man."""
    there = {x["name"]: file for file, x in clips(path).items() if x["for"] == who}
    if name not in there:
        raise Refused(f"{short(path)} has no clip {name!r} for a {who}. It has {listed(there)}")
    return there[name]


def those_with(field, folder=FOLDER):
    """The names of all whose NAME.body.json has a field."""
    return [p.parent.name for p in sorted(folder.glob("*/*.body.json")) if field in read_json(p)]


def figures(folder=FOLDER):
    """Each figure that is made out of a scan: the scan, and what is said about the figure."""
    out = {}
    for name in those_with("figures", folder):
        who = Scanned(name, folder)
        for figure, said in who.said["figures"].items():
            if figure in out:
                raise Refused(f"{short(who.path)}: {figure} is made out of {out[figure][0].name} already")
            out[figure] = who, said
    return out


def who_is(figure, folder=FOLDER):
    """Whose clips a figure plays, "woman" or "man"."""
    who = Person(figure, folder) if (folder / figure).exists() else figures(folder).get(figure, (None,))[0]
    if who is None:
        raise Refused(f"Nobody says who {figure} is. There are {listed(sorted((*figures(folder), *(p.parent.name for p in folder.glob('*/*.body.json')))))}")
    return "man" if who.said["person"] == "man" else "woman"
