"""Reads NAME.animal.json, the file beside a model that says how an animal is built, what its clips do and how fast it goes.
Everything about it comes from there. What is empty or wrong is refused with what belongs there, all of it at once.

An empty text, list or object is not filled in yet. `null` says that it has none, such as a jaw."""
import difflib
import json

import numpy as np

import licenses
from figure_read import Refused, no_glass

FRONTS = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}
ENDS, SIDES, BENDS = ("front", "hind"), ("left", "right"), ("ahead", "back")
# What a material is. Only a thing shines like metal or lets light through, and only eyes and things glow.
MATERIALS = ("hide", "hair", "eyes", "mouth", "thing", "nothing")
IS = "what it is: hide for skin, short fur, feathers, claws and horn, hair for sheets with pictures of long hair, eyes, mouth for teeth and tongue, a thing that it wears, or nothing to leave it out"
# The clips in which the feet carry it over the ground, those that go somewhere, and all that a clip can do.
GAITS = ("walk", "trot", "run", "creep")
GOING = (*GAITS, "swim", "fly", "glide")
DOES = (*GOING, "idle", "sit", "lie", "sleep", "die", "eat", "drink", "sniff", "bark", "howl", "attack", "hurt", "shake", "wag", "roll", "jump", "other", "nothing")
# What stands on its feet, and what is off the ground, when nobody says where the ground is in a clip.
ON_FEET = (*GAITS, "idle", "sit", "eat", "drink", "sniff", "bark", "howl", "attack", "hurt", "shake", "wag")
ALOFT = ("swim", "fly", "glide", "jump")
GROUNDS = ("feet", "file")
MADE = ("walk", "trot")
PLACE = "or a place as [x, y, z] in the lengths of the file, where it stands"
# What each field is, as messages say it.
FIELDS = {
    "about": "a line that says what it is, such as: gray wolf with a dark back",
    "front": "the way that it looks in the file",
    "stands": 'the pose in which it stands on all feet: "bind" for that in which its skin was made, "file" for that of the nodes, or {"clip": NAME, "at": SECONDS}',
    "shoulder": "how high its shoulders are above the ground, in meters, or the back of an animal with two legs. The model gets that size",
    "hips": "the bone at the hind end of the spine, which carries the hind legs",
    "spine": "the bones between the hips and the chest in a row, or null",
    "chest": "the bone that the front legs hang on, or the neck of an animal with two legs",
    "neck": "the bones between the chest and the head in a row, or null",
    "head": "the bone that turns the whole head",
    "jaw": "the bone that opens the mouth, or null",
    "tail": "the bones of the tail in a row from the body to its tip, or null",
    "wings": 'the bones of the wings from the body to their tips, as {"left": [...], "right": [...]}, or null',
    "eyes": f"the bones of its eyes or eyelids, {PLACE}, in the middle between both eyes",
    "mouth": f"the bones between which it holds things, {PLACE}",
    "legs": "a list with each leg, or null",
    "materials": 'what each material is, as {"is": WORD}',
    "clips": 'what each clip does, as {"does": WORD, "loops": true or false, "speed": METERS A SECOND, "ground": "feet" or "file"}. "nothing" leaves it out',
    "borrow": 'the clips that it gets from another figure, as {"sit": "wolf"}, or null',
    "gaits": "the gaits that are made for its size out of its walk or out of how it stands, or null",
    "speeds": "how many meters a second it goes when a game does not say",
    "source": "where the model comes from, such as the address of its page",
    "license": f'the license that it is under. "own work" is for what you made yourself, and "{licenses.LESS}" for all that allows less than to pass it on in a game',
}
LEG = {
    "end": "whether it is a front or a hind leg. An animal with two legs has hind ones",
    "side": "the side of the animal that it is on, as the animal sees it",
    "bones": "its bones in a row from the body to the foot. The last one carries the sole",
    "joints": "the three of its bones that bend to put the foot somewhere: hip, knee and hock, or shoulder, elbow and wrist. null for a leg that can't",
    "bend": "the way that the middle one of these joints points when the leg is bent: ahead as a knee, or back as an elbow",
}
CLIP = {
    "does": "what it is for",
    "loops": "whether it goes on again and again, true or false",
    "speed": "how many meters a second the ground goes by under it. Each way to go needs it, with 0 for what swims or flies on the spot, and so does what goes on and on while its hips get farther than a tenth of the height of its shoulders",
    "ground": f"where the ground is: feet when the lowest foot of the clip is on it, or file when it is where the model stands in the file, as for one that lies on its back. Left out, it is feet for {', '.join(ON_FEET)}, and file for {', '.join(ALOFT)}",
}
EXAMPLE = '"legs": [{"end": "front", "side": "left", "bones": ["shoulder_l", "arm_l", "wrist_l", "paw_l"], "joints": ["arm_l", "wrist_l", "paw_l"], "bend": "back"}, ...]'
NO_MATERIAL = "no material"
EMPTY = ("", [], {})


def told_apart(names):
    """Names of which none is there twice: the second one gets a (2) behind it."""
    out, seen = [], {}
    for n in names:
        seen[n] = seen.get(n, 0) + 1
        out.append(n if seen[n] == 1 else f"{n} ({seen[n]})")
    return out


def materials_of(model):
    """The names of the materials that parts of the model have, each with the parts."""
    names, out = told_apart([look.name for look in model.looks]), {}
    for p in model.parts:
        out.setdefault(NO_MATERIAL if p.look is None else names[p.look], []).append(p)
    return out


def path_beside(model_path):
    return model_path.with_name(f"{model_path.stem}.animal.json")


def blank(model, clips):
    """The file for a model, with all fields and nothing in them."""
    out = {f: "" for f in FIELDS}
    out |= {f: [] for f in ("spine", "neck", "tail", "eyes", "mouth", "gaits")}
    out |= {"wings": {"left": [], "right": []}, "borrow": {}, "speeds": {g: "" for g in GAITS}}
    out["legs"] = [{k: [] if k in ("bones", "joints") else "" for k in LEG}]
    out["materials"] = {n: {"is": ""} for n in materials_of(model)}
    out["clips"] = {c.name: {k: "" for k in CLIP} for c in clips}
    return out


def there(model, clips, used):
    """What a model has to choose from. Each node has its number in the pictures, that of the node it hangs on, its place in the
    file, and whether it moves the skin."""
    place = lambda i: " ".join(f"{x:.4g}" for x in model.world[i][:3, 3])
    on = lambda i: f" on {model.parents[i]}" if model.parents[i] is not None else ""
    nodes = {n: f"{i}{on(i)} at {place(i)}{', moves skin' if i in used else ''}" for i, n in enumerate(told_apart(model.names))}
    return {"nodes": nodes, "materials": list(materials_of(model)), "clips": {c.name: f"{c.seconds:.2f} s" for c in clips}}


class Leg:
    def __init__(self, front, left, bones, joints, ahead):
        self.front, self.left, self.bones, self.joints, self.ahead = front, left, bones, joints, ahead


class ClipTold:
    """`speed` is None where the file lacks it, and `ground` is one of `GROUNDS`."""

    def __init__(self, clip, does, label, loops, speed, ground, begin, end):
        self.clip, self.does, self.label, self.loops, self.speed, self.ground, self.begin, self.end = clip, does, label, loops, speed, ground, begin, end


class Told:
    """What a file says about a model. Bones are numbers of its nodes."""

    def __init__(self, path, data, model, clips):
        self.path, self.data, self.model = path, data, model
        self.nodes = {n: i for i, n in enumerate(told_apart(model.names))}
        self.raw = {c.name: c for c in clips}
        self.wrong, self.slow = [], []
        for f in data:
            if f not in FIELDS:
                self.no(f, "is no field of this file", alike(f, FIELDS))
        self.front = np.array(FRONTS.get(self.word("front", FRONTS), FRONTS["+z"]))
        self.stands = self.pose()
        self.shoulder = self.number("shoulder", data.get("shoulder", ""), FIELDS["shoulder"])
        self.hips, self.chest, self.head = (self.bone(f, data.get(f, ""), FIELDS[f]) for f in ("hips", "chest", "head"))
        self.jaw = self.bone("jaw", data.get("jaw", ""), FIELDS["jaw"], True)
        self.spine, self.neck, self.tail = (self.row(f, data.get(f, ""), FIELDS[f], True) for f in ("spine", "neck", "tail"))
        self.wings = self.both_wings()
        self.eyes, self.mouth = self.spot("eyes"), self.spot("mouth")
        self.legs = self.all_legs()
        self.materials = self.all_materials()
        self.clips = self.all_clips()
        self.borrow = self.all_borrowed()
        self.gaits = self.made_gaits()
        self.speeds = self.all_speeds()
        self.about, self.source = (self.text(f, data.get(f, ""), FIELDS[f]) for f in ("about", "source"))
        self.license = self.listed()
        if self.wrong:
            raise self.refused(self.wrong + self.slow)

    def refused(self, wrong):
        return Refused(f"{self.path.name} is not complete", all=wrong, file=self.path)

    def no(self, field, why, valid=(), example=""):
        self.wrong.append(Refused(f"{field} {why}", valid, example))

    def lacks(self, field, value, what, valid=(), example=""):
        """Whether a field is empty, which is told with what belongs there."""
        if value in EMPTY:
            self.no(field, f"is empty. It is {what}", valid, example)
        return value in EMPTY

    def text(self, field, value, what):
        if self.lacks(field, value, what):
            return ""
        if not isinstance(value, str):
            self.no(field, f"needs a text. It is {what}")
        return value

    def listed(self):
        """The word of the license, which can be told by its address too."""
        value, words = self.data.get("license", ""), list(licenses.known())
        if self.lacks("license", value, FIELDS["license"], words):
            return ""
        word = licenses.named(value) if isinstance(value, str) else ""
        if not word:
            self.no("license", f"is {json.dumps(value, ensure_ascii=False)}, which is not in the list of licenses", words)
        return word

    def word(self, field, words, value=None, what=None):
        value = self.data.get(field, "") if value is None else value
        if self.lacks(field, value, what or FIELDS.get(field), words):
            return None
        if value not in tuple(words):
            self.no(field, f"can't be {json.dumps(value)}. It is {what or FIELDS.get(field)}", words)
            return None
        return value

    def number(self, field, value, what):
        if self.lacks(field, value, what):
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value < 1000:
            self.no(field, f"needs a number above 0, and not {json.dumps(value)}. It is {what}")
            return None
        return float(value)

    def bone(self, field, value, what, none=False):
        if none and value is None:
            return None
        if value is None or self.lacks(field, value, what):
            if value is None:
                self.no(field, f"can't be null. It is {what}")
            return None
        if not isinstance(value, str) or value not in self.nodes:
            self.no(field, f"names {json.dumps(value)}, which is no node of the model. It is {what}", alike(value, self.nodes))
            return None
        return self.nodes[value]

    def row(self, field, value, what, none=False):
        """Bones of which each hangs on the one before, or carries it in a model whose bones begin at another end."""
        if none and value is None:
            return []
        if value is None or self.lacks(field, value, what):
            if value is None:
                self.no(field, f"can't be null. It is {what}")
            return []
        if not isinstance(value, list):
            self.no(field, f"needs a list. It is {what}")
            return []
        out = [self.bone(field, v, what) for v in value]
        if None in out:
            return []
        for ways in (lambda a, b: a in self.above(b), lambda a, b: b in self.above(a)):
            if all(ways(a, b) for a, b in zip(out, out[1:])):
                return out
        a, b = next((a, b) for a, b in zip(value, value[1:]) if self.nodes[a] not in self.above(self.nodes[b]))
        self.no(field, f"is no row: {b} does not hang on {a}. It is {what}")
        return []

    def above(self, node):
        out, i = [], self.model.parents[node]
        while i is not None:
            out.append(i)
            i = self.model.parents[i]
        return out

    def pose(self):
        value, words = self.data.get("stands", ""), ("bind", "file", '{"clip": NAME, "at": SECONDS}')
        if self.lacks("stands", value, FIELDS["stands"], words):
            return None
        if isinstance(value, dict) and set(value) == {"clip", "at"}:
            clip = self.raw.get(value["clip"])
            if clip is None:
                self.no("stands", f"names the clip {json.dumps(value['clip'])}, which the model does not have", alike(value["clip"], self.raw))
            elif not isinstance(value["at"], (int, float)) or not 0 <= value["at"] <= clip.seconds:
                self.no("stands", f"is at {json.dumps(value['at'])} s of {clip.name}, which goes from 0 to {clip.seconds:.2f}")
            else:
                return clip, float(value["at"])
        elif value in ("bind", "file"):
            return value
        else:
            self.no("stands", f"can't be {json.dumps(value)}. It is {FIELDS['stands']}", words)
        return None

    def both_wings(self):
        value = self.data.get("wings", "")
        if value is None or self.lacks("wings", value, FIELDS["wings"]):
            return {}
        if not isinstance(value, dict) or set(value) != set(SIDES):
            self.no("wings", f"needs left and right. It is {FIELDS['wings']}")
            return {}
        if all(v in EMPTY for v in value.values()):
            self.lacks("wings", "", FIELDS["wings"])
            return {}
        return {side: self.row(f"wings.{side}", value[side], FIELDS["wings"]) for side in SIDES}

    def spot(self, field):
        """Bones, or a place in the file."""
        value = self.data.get(field, "")
        if self.lacks(field, value, FIELDS[field]):
            return None
        if isinstance(value, list) and len(value) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in value):
            return np.array(value, float)
        if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            self.no(field, f"needs a list of bones or of three numbers. It is {FIELDS[field]}")
            return None
        return [self.bone(field, v, FIELDS[field]) for v in value]

    def all_legs(self):
        """The legs in pairs, the left one of each first, and the front ones before the hind ones."""
        value = self.data.get("legs", "")
        if value is None or self.lacks("legs", value, FIELDS["legs"], example=EXAMPLE):
            return []
        if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
            self.no("legs", f"is {FIELDS['legs']}", example=EXAMPLE)
            return []
        out, had = [], len(self.wrong)
        for k, x in enumerate(value):
            name = f"legs[{k}]"
            for f in x:
                if f not in LEG:
                    self.no(f"{name}.{f}", "is no field of a leg", alike(f, LEG))
            end = self.word(f"{name}.end", ENDS, x.get("end", ""), LEG["end"])
            side = self.word(f"{name}.side", SIDES, x.get("side", ""), LEG["side"])
            bones, joints, ahead = self.row(f"{name}.bones", x.get("bones", ""), LEG["bones"]), None, False
            if x.get("joints", "") is not None:
                joints = self.row(f"{name}.joints", x.get("joints", ""), LEG["joints"])
                if bones and joints and (len(joints) != 3 or [b for b in bones if b in joints] != joints):
                    self.no(f"{name}.joints", f"needs three of its bones, in their order. It is {LEG['joints']}", x.get("bones", ()))
                ahead = self.word(f"{name}.bend", BENDS, x.get("bend", ""), LEG["bend"]) == "ahead"
            out.append(Leg(end == "front", side == "left", bones, joints, ahead))
        if len(self.wrong) > had:
            return []
        pairs = []
        for front in (True, False):
            left, right = ([leg for leg in out if leg.front == front and leg.left == side] for side in (True, False))
            if len(left) != len(right):
                self.no("legs", f"has {len(left)} left and {len(right)} right ones at the {'front' if front else 'hind'} end. Each needs one on the other side")
            pairs += [leg for pair in zip(left, right) for leg in pair]
        return pairs

    def all_materials(self):
        has, value = materials_of(self.model), self.data.get("materials", "")
        if not has or self.lacks("materials", value, FIELDS["materials"], MATERIALS):
            return {}
        if not isinstance(value, dict):
            self.no("materials", f"is {FIELDS['materials']}", MATERIALS)
            return {}
        out = {}
        for n in value:
            if n not in has:
                self.no(f"materials.{n}", "is no material of the model", alike(n, has))
        for n in has:
            x = value.get(n, {})
            x = x if isinstance(x, dict) else {"is": x}
            for f in x:
                if f != "is":
                    self.no(f"materials.{n}.{f}", "is no field of a material", ("is",))
            out[n] = self.word(f"materials.{n}.is", MATERIALS, x.get("is", ""), IS)
            look = self.model.looks[has[n][0].look] if n != NO_MATERIAL else None
            if look and "color" in look.lost and out[n] != "nothing":
                self.no(f"materials.{n}", f'needs the picture of its color: {look.lost["color"]}. "nothing" leaves the material out')
            if look and out[n] == "thing" and (why := no_glass(look)):
                self.no(f"materials.{n}", why)
        return out

    def all_clips(self):
        value = self.data.get("clips", "")
        if not self.raw:
            if value not in (None, {}, ""):
                self.no("clips", "names clips, and the model has none")
            return []
        if self.lacks("clips", value, FIELDS["clips"], DOES):
            return []
        if not isinstance(value, dict):
            self.no("clips", f"is {FIELDS['clips']}", DOES)
            return []
        for n in value:
            if n not in self.raw:
                self.no(f"clips.{n}", "is no clip of the model", alike(n, self.raw))
        out, taken = [], {}
        for n, clip in self.raw.items():
            told = value.get(n, {})
            for k, x in enumerate(told if isinstance(told, list) else [told]):
                made = self.one_clip(f"clips.{n}[{k}]" if isinstance(told, list) else f"clips.{n}", clip, x)
                if made is None:
                    continue
                # The second one of a kind gets a number.
                if made.label is None:
                    taken[made.does] = taken.get(made.does, 0) + 1
                    made.label = made.does if taken[made.does] == 1 else f"{made.does}_{taken[made.does]}"
                out.append(made)
        for does in GAITS:
            if sum(c.does == does for c in out) > 1:
                self.no("clips", f"has more than one {does}. Say nothing for the others")
        labels = [c.label for c in out]
        for n in sorted({n for n in labels if labels.count(n) > 1}):
            self.no("clips", f"has the name {n} twice")
        return out

    def one_clip(self, name, clip, x):
        if not isinstance(x, dict):
            self.no(name, f"is {FIELDS['clips']}", DOES)
            return None
        for f in x:
            if f not in (*CLIP, "name", "begin", "end"):
                self.no(f"{name}.{f}", "is no field of a clip", (*CLIP, "name", "begin", "end"))
        if clip.seconds < clip.SHORTEST and x.get("does") != "nothing":
            return self.no(name, f'is {clip.seconds:.2f} s long, which is a pose and no movement. Say that it does "nothing". stands can name it all the same')
        does = self.word(f"{name}.does", DOES, x.get("does", ""), CLIP["does"])
        if does == "nothing":
            return None
        loops, label = x.get("loops", ""), x.get("name")
        if not isinstance(loops, bool):
            self.no(f"{name}.loops", f"{'is empty' if loops == '' else f'can not be {json.dumps(loops)}'}. It is {CLIP['loops']}", ("true", "false"))
        elif does in GAITS and not loops:
            self.no(f"{name}.loops", f"can't be false, since a {does} goes on again and again")
        if does == "other" and not label:
            self.no(f"{name}.name", "is empty. It is the NAME by which self.act(NAME) plays a clip that does something else than the words here say")
        elif label is not None and (not isinstance(label, str) or not label.replace("_", "a").isalnum()):
            self.no(f"{name}.name", f"can't be {json.dumps(label)}. Names have letters, digits and _")
        speed = x.get("speed", "")
        if speed == "" or speed == 0 and does in GAITS:
            speed = None
            if does in GOING:
                # The answer can say what it measures there, once all bones are known.
                self.slow.append(Refused(f"{name}.speed is empty. It is {CLIP['speed']}"))
        elif isinstance(speed, bool) or not isinstance(speed, (int, float)) or not 0 <= speed < 1000:
            self.no(f"{name}.speed", f"needs a number from 0 on, and not {json.dumps(speed)}. It is {CLIP['speed']}")
        ground = x.get("ground", "")
        if ground == "" and (does in (None, *ON_FEET, *ALOFT) or not self.legs):
            ground = "feet" if does in ON_FEET and self.legs else "file"
        ground = self.word(f"{name}.ground", GROUNDS, ground, CLIP["ground"])
        if ground == "feet" and self.data.get("legs", "") is None:
            self.no(f"{name}.ground", "is feet, and legs is null, so there are none", ("file",))
        begin, end = x.get("begin", 0.0), x.get("end", clip.seconds)
        if not all(isinstance(t, (int, float)) for t in (begin, end)) or not 0 <= begin < end <= clip.seconds + 0.01:
            self.no(name, f"goes from {json.dumps(begin)} to {json.dumps(end)} s, and the clip from 0 to {clip.seconds:.2f}")
        elif end - begin > clip.LONGEST:
            self.no(name, f"is {end - begin:.0f} s long, and a clip has {clip.LONGEST:.0f} at most. Say with begin and end which part it is")
        return ClipTold(clip, does, label, loops, speed, ground, begin, min(end, clip.seconds) if isinstance(end, (int, float)) else end)

    def all_borrowed(self):
        value = self.data.get("borrow", "")
        if value is None or self.lacks("borrow", value, FIELDS["borrow"]):
            return {}
        if not isinstance(value, dict) or not all(isinstance(x, str) and x for x in value.values()):
            self.no("borrow", f"is {FIELDS['borrow']}")
            return {}
        for n in value:
            if any(c.label == n for c in self.clips):
                self.no(f"borrow.{n}", f"is a clip of the model as well. Leave one of them out")
        return value

    def made_gaits(self):
        value = self.data.get("gaits", "")
        if value is None or self.lacks("gaits", value, FIELDS["gaits"], MADE):
            return []
        if not isinstance(value, list) or any(x not in MADE for x in value):
            self.no("gaits", f"can't be {json.dumps(value)}. It is {FIELDS['gaits']}", MADE)
            return []
        for x in value:
            if x == "trot" and (any(c.label == x for c in self.clips) or x in self.borrow):
                self.no("gaits", "has a trot, and there is one already")
        return value

    def all_speeds(self):
        value = self.data.get("speeds", "")
        if not isinstance(value, dict) or not value:
            self.no("speeds", f"needs {', '.join(GAITS)}. It is {FIELDS['speeds']}")
            return {}
        for f in value:
            if f not in GAITS:
                self.no(f"speeds.{f}", "is no way to go", GAITS)
        return {g: self.number(f"speeds.{g}", value.get(g, ""), f"{FIELDS['speeds']}: {g}") for g in GAITS}

    def bones(self):
        """All nodes that the file names."""
        out = {self.hips, self.chest, self.head, *self.spine, *self.neck, *self.tail}
        out |= {b for leg in self.legs for b in leg.bones} | {b for row in self.wings.values() for b in row}
        out |= {b for x in (self.eyes, self.mouth) if isinstance(x, list) for b in x}
        return out | ({self.jaw} if self.jaw is not None else set())


def alike(word, words):
    """Those of some names that are written most like one."""
    return difflib.get_close_matches(str(word), [str(w) for w in words], 6, 0.3) or list(words)[:12]


def read(path, model, clips):
    """What the file says about the model. Refuses it with all that is missing or wrong in it."""
    try:
        data = json.loads(path.read_text())
    except ValueError as e:
        raise Refused(f"{path.name} is no JSON: {e}", file=path) from None
    if not isinstance(data, dict):
        raise Refused(f"{path.name} needs an object with the fields of an animal", FIELDS, file=path)
    return Told(path, data, model, clips)
