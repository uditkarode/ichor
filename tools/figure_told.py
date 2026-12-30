"""What is said about a body: its bones, who it is, what its materials are, how its face moves, and where it is from.

A VRM file says its bones, its face and its license itself. All else, and all of it for other glTF files, is in NAME.body.json beside
the model, as `ichor help bodies` tells. Exact names say it as well: a bone that is called `leftUpperArm`, a blend shape that is called
`eyeBlinkLeft`, or a material with `"is": "skin"` in its extras. What nobody says is refused, with one message for each field."""
import difflib
import json
import pathlib
import re

import numpy as np

import licenses
from figure_bones import MORE, REQUIRED, STANDARD, Rig
from figure_fit import MADE_HIGHER, MADE_SHOULDER
from figure_read import Refused, inside, opened

ROOT = pathlib.Path(__file__).resolve().parent.parent


def fabrics(path=ROOT / "pkg/scene/fabrics.blood"):
    """The names of the fabrics that the engine has, in the order of their numbers from 1 on."""
    found = re.search(r"FABRICS: \[str; \d+\] = (\[.*?\])", path.read_text())
    names = [f for f in json.loads(found[1]) if f] if found else []
    if not names:
        raise Refused(f"{path} has no names of fabrics. They are read from its line FABRICS: [str; COUNT] = [NAMES]")
    return names


# With "none" for cloth without threads of its own.
FABRICS = [*fabrics(), "none"]
FIELDS = ("bones", "follows", "person", "materials", "face", "about", "source", "license")
PEOPLE = ("woman", "man", "child")
WORDS = {
    "skin": "bare skin", "eyes": "eyeballs", "hair": "hair, beards and brows", "lashes": "eyelashes", "mouth": "teeth, tongue and gums", "nails": "nails of fingers and toes",
    "glasses": "glasses", "cloth": "what is woven, knitted or of leather, with its fabric", "thing": "anything else, with the metal, the roughness and the glass that its file gives it",
}  # fmt: skip
# What the engine moves in a face, with the names of VRM 1.0 and of ARKit, and the shapes of ARKit that say it by their name.
FACE = {
    "blinkLeft": ("eyeBlinkLeft", "the left eye shuts"), "blinkRight": ("eyeBlinkRight", "the right eye shuts"), "aa": ("jawOpen", "the mouth opens"),
    "mouthSmileLeft": ("mouthSmileLeft", "the left corner of the mouth smiles"), "mouthSmileRight": ("mouthSmileRight", "the right corner of the mouth smiles"),
}  # fmt: skip
OF_MATERIAL, OF_LABEL = ("is", "fabric", "threads", "bolt", "runs", "labels"), ("is", "fabric", "threads", "bolt", "runs", "garment")
RUNS = {"u": 0.0, "v": np.pi / 2}
# What keeps the glass of its file. All else is skin, cloth or hair, whatever its file says about light that goes through.
GLASS = ("eyes", "mouth", "glasses", "thing")
# How threads run, as the engine takes it: up each piece as it stands, or up in the picture.
THREADS = ("hang", "flat")
# Meters that a body is high, and degrees that a limb may be off its way in a T-pose.
SMALLEST, LARGEST, STRAIGHT = 0.4, 3.5, 20.0
# How much farther in than its arm a shoulder has to be to lift it, as a share of the way from one arm to the other.
INSIDE = 0.05
KNUCKLES = tuple(f"{f}Proximal" for f in ("Index", "Middle", "Ring", "Little"))
HELP = "ichor help bodies"


class Matter:
    """What a material is. `threads` has how those of cloth run, as the engine reads it. `labels` is the picture that says it for each place,
    as the number of an entry in `parts`, or None."""

    def __init__(self, word="", fabric="", runs=None, garment=""):
        self.word, self.fabric, self.threads, self.runs, self.garment, self.labels, self.parts, self.file = word, fabric, {}, runs, garment, None, [], None


class Told:
    """All that is said. `bones` has the node of each bone, `follows` the bone of each further node, or None for what is no part of the
    body, `matter` a `Matter` for each material in use, and `face` the blend shapes of each expression, as pairs of node and name with
    their share."""

    def __init__(self):
        self.bones, self.follows, self.person, self.matter, self.face, self.about, self.source, self.license = {}, {}, "", {}, {}, "", "", ""


def alike(name, names):
    """The names that are written most like a wrong one."""
    return difflib.get_close_matches(str(name), [str(n) for n in names], 6, 0.5)


def file_of(path):
    return path.with_name(f"{path.stem}.body.json")


def empty(x):
    return x in ("", [], {})


class Reader:
    """Reads what is said about a model, and collects all that is wrong or missing."""

    def __init__(self, model, joints=()):
        self.model, self.wrong, self.lacks, self.offers, self.told = model, [], {}, set(), Told()
        self.path = file_of(model.path)
        self.said = {}
        if self.path.exists():
            try:
                self.said = json.loads(self.path.read_text())
            except ValueError as e:
                raise Refused(f"{self.path.name} is no JSON: {e}", file=self.path) from None
            if not isinstance(self.said, dict):
                raise Refused(f"{self.path.name} has to be an object with {', '.join(FIELDS)}", file=self.path)
        self.skinned = sorted({int(j) for p in model.parts if p.joints is not None for j in np.unique(p.joints[p.weights > 0])})
        self.joints = sorted({int(j) for p in model.parts for j in p.inverse} | set(self.skinned) | set(joints))

    def refuse(self, why, valid=(), example=""):
        self.wrong.append(Refused(why, valid, example))

    def lack(self, field, what, *at, valid=(), offers="", start=""):
        """Something that nobody says. It goes into a new file as an empty text."""
        self.refuse(f"{field} is not said: {what}", valid)
        if offers:
            self.offers.add(offers)
        here = self.lacks
        for k in at[:-1]:
            here = here.setdefault(k, {})
        here[at[-1]] = start

    def group(self, name, kind=dict):
        """A field of the file that has more fields."""
        x = self.said.get(name, {})
        if not isinstance(x, kind):
            self.refuse(f"{name} has to be an object, and not {json.dumps(x)[:60]}")
            return {}
        return x

    def node(self, name, field):
        """The number of a node by its name."""
        found = [i for i, n in enumerate(self.model.names) if n == name]
        if len(found) == 1:
            return found[0]
        if found:
            self.refuse(f'{field} is "{name}", and {len(found)} nodes of {self.model.path.name} have that name. Give each its own')
        else:
            self.refuse(f'{field} is "{name}", and {self.model.path.name} has no node of that name', alike(name, self.model.names))
            self.offers.add("nodes")
        return None

    # --- Bones

    def bones(self):
        said, out, model = self.group("bones"), self.told.bones, self.model
        for b in said:
            if b not in STANDARD:
                self.refuse(f'bones has "{b}", which is no bone of VRM 1.0', alike(b, STANDARD))
        for b, what in {**REQUIRED, **dict.fromkeys(MORE, "")}.items():
            name = said.get(b, "")
            if b in said and name is None:
                if b in REQUIRED:
                    self.refuse(f"bones.{b} is null, and a body needs it: {what}")
                    self.offers.add("nodes")
                continue
            if b in said and not isinstance(name, str):
                self.refuse(f"bones.{b} has to be the name of a node, and not {json.dumps(name)[:60]}")
                continue
            if name:
                node = self.node(name, f"bones.{b}")
                if node is not None:
                    out[b] = node
            elif b in model.humanoid and 0 <= model.humanoid[b] < len(model.names):
                out[b] = model.humanoid[b]
            elif not model.humanoid and len(own := [j for j in self.joints if model.names[j] == b]) == 1:
                out[b] = own[0]
            elif b in REQUIRED or b in said:
                self.lack(f"bones.{b}", what or f"the name of a node, or null when the body has no {b}", "bones", b, offers="nodes")
        twice = {}
        for b, n in out.items():
            twice.setdefault(n, []).append(b)
        for n, of in twice.items():
            if len(of) > 1:
                self.refuse(f'"{model.names[n]}" can\'t be {" and ".join(of)} at once')

    def sizes(self):
        """Refuses bones that are pressed flat or to a point, since nothing on them can be seen. What hangs on such a node is flat as well,
        so only the first of them is named."""
        model, first = self.model, set()
        flat = np.linalg.norm(model.world[:, :3, :3], axis=1).min(1) < 1e-6
        for n in {*self.skinned, *self.told.bones.values()}:
            if flat[n]:
                while model.parents[n] is not None and flat[model.parents[n]]:
                    n = model.parents[n]
                first.add(n)
        for n in sorted(first):
            self.refuse(f'"{model.names[n]}" has the size 0, and with it all that hangs on it. Give it its scale of 1 in Blender')

    def follows(self):
        """What further bones and meshes move with, where they hang on none of the bones."""
        model, told = self.model, self.told
        for name, bone in self.group("follows").items():
            node = self.node(name, "the name in follows")
            if bone == "":
                self.lack(f'follows["{name}"]', "the bone that it moves with, or null when it is no part of the body", "follows", name, valid=told.bones)
            elif bone is not None and bone not in list(told.bones):
                self.refuse(f'follows["{name}"] is {json.dumps(bone)}, which is none of the bones of this body', alike(bone, told.bones) or list(told.bones))
            elif node is not None:
                told.follows[node] = bone
        if any(b not in told.bones for b in REQUIRED):
            return
        rig = self.rig()
        for n in [*self.skinned, *(p.node for p in model.parts if p.joints is None)]:
            holder, name = rig.holder(n), model.names[n]
            if holder == "" and name not in self.lacks.get("follows", {}) and name not in self.said.get("follows", {}):
                what = "skin hangs on this node, and it hangs on no bone. Say the bone that it moves with" if n in self.skinned else "this mesh hangs on no bone. Say the bone that it moves with, or null when it is no part of the body"
                self.lack(f'follows["{name}"]', what, "follows", name, valid=told.bones)
            if holder is None and n in self.skinned:
                self.refuse(f'follows["{name}"] is null, but skin hangs on it. Say the bone that it moves with', told.bones)

    def rig(self):
        model = self.model
        return Rig(model.names, model.parents, model.world[:, :3, 3].copy(), self.told.bones, self.told.follows, model.aims)

    # --- Who it is, and where it is from

    def words(self):
        said, model, told = self.said, self.model, self.told
        for name in said:
            if name not in FIELDS:
                self.refuse(f'there is no field "{name}"', alike(name, FIELDS) or FIELDS)
        person = said.get("person", "")
        if empty(person) or person is None:
            self.lack("person", "whose clips the body moves with. A child has those of a woman, in its own size", "person", valid=PEOPLE)
        elif person not in PEOPLE:
            self.refuse(f"person is {json.dumps(person)}", PEOPLE)
        else:
            told.person = person
        about = said.get("about") or model.title or person
        if isinstance(about, str):
            told.about = about
        else:
            self.refuse("about has to be a text, such as: a man with a gray beard in overalls")
        for name, own, what in (("source", model.source, "where the body is from: a link, or who made it"), ("license", model.license, f"the license that it is under. \"own work\" is for what you made yourself, and \"{licenses.LESS}\" for all that allows less than to pass it on in a game")):
            x, words = said.get(name) or own, list(licenses.known()) if name == "license" else ()
            if not x:
                self.lack(name, what, name, valid=words)
            elif not isinstance(x, str):
                self.refuse(f"{name} has to be a text", words)
            elif name == "license" and not licenses.named(x):
                self.refuse(f"license is {json.dumps(x, ensure_ascii=False)}, which is not in the list of licenses", words)
            else:
                setattr(told, name, licenses.named(x) if name == "license" else x)

    # --- Materials

    def materials(self, rig):
        said, model = self.group("materials"), self.model
        names = [look.name for look in model.looks]
        for name in said:
            if name not in names:
                self.refuse(f'materials has "{name}", and {model.path.name} has no material of that name', alike(name, names))
                self.offers.add("materials")
        used = [p for p in model.parts if not rig or p.joints is not None or rig.holder(p.node) is not None]
        for p in used:
            if p.look is None:
                self.refuse(f'the mesh "{p.name}" has no material, so nothing can say what it is. Give it one with a name')
        for k in sorted({p.look for p in used if p.look is not None}):
            name = names[k]
            if names.count(name) > 1:
                self.refuse(f'{names.count(name)} materials are called "{name}". Give each its own name')
                continue
            entry, at = said.get(name), f'materials["{name}"]'
            if entry is None or empty(entry):
                entry = {f: model.looks[k].extras[f] for f in OF_MATERIAL if f in model.looks[k].extras}
            if not isinstance(entry, dict):
                self.refuse(f'{at} has to be an object such as {{"is": "skin"}}, and not {json.dumps(entry)[:60]}')
                continue
            m = self.told.matter[k] = self.matter(entry, at, ("materials", name), OF_MATERIAL, model.path.parent)
            for bare in dict.fromkeys(p.name for p in used if p.look == k and p.uv is None) if m.labels is not None else ():
                self.refuse(f'the mesh "{bare}" has no texture coordinates, so nothing says where on it the colors of {m.file.name} are. Give it some in Blender, or a material of its own with is in place of labels')
            if any(part.word in GLASS for part in (m.parts if m.labels is not None else [m])):
                self.glass(model.looks[k])

    def glass(self, look):
        """Refuses what the engine can't show: light goes through all of a material there or through none of it, and glass does nothing else."""
        # No light goes through metal.
        if look.passes <= 0 or (look.metallic >= 1 and look.metal is None):
            return
        part = "as much light through as a picture says" if look.passes_by_picture else f"{look.passes:.0%} of the light through" if look.passes < 1 else "light through where it is no metal" if look.metallic > 0 else ""
        if part:
            self.refuse(f'the material "{look.name}" lets {part}, and here light goes through all of a material or through none of it. Give it the transmission 1 and no metal in the model, or the transmission 0')
        elif max(look.glow) > 0:
            self.refuse(f'the material "{look.name}" is glass and gives off light, and glass here only lets light through. Take its transmission or its emission out of the model')
        elif look.alpha == "MASK":
            self.refuse(f'the material "{look.name}" is glass with holes, which can\'t be shown. Take its transmission or its holes out of the model')

    def matter(self, entry, at, where, fields, folder):
        """What an entry says about a material, or about one color of its labels."""
        out, word = Matter(), entry.get("is", "")
        for f in entry:
            if f not in fields:
                self.refuse(f'{at} has no field "{f}"', fields)
        if entry.get("labels"):
            if word:
                self.refuse(f"{at} has is and labels. The labels say what is where, so leave is out")
            self.labels(entry["labels"], at, folder, out)
            return out
        if empty(word) or word is None:
            if where[0] == "materials":
                self.lack(f"{at}.is", "what it is. Where it is several things, give it labels in place of is", *where, valid=WORDS, start={"is": ""})
                self.offers.add("materials")
            else:
                self.refuse(f"{at}.is is not said", WORDS)
            return out
        if word not in list(WORDS):
            self.refuse(f"{at}.is is {json.dumps(word)}", WORDS)
            return out
        out.word, fabric, runs, garment = word, entry.get("fabric", ""), entry.get("runs", ""), entry.get("garment", "")
        if word == "cloth" and not fabric:
            self.refuse(f"{at}.fabric is not said: what the cloth is, or none when it has no threads that one could see", FABRICS)
        elif fabric and word != "cloth":
            self.refuse(f'{at} has a fabric, and only "is": "cloth" has one')
        elif fabric and fabric not in FABRICS:
            self.refuse(f"{at}.fabric is {json.dumps(fabric)}", FABRICS)
        else:
            out.fabric = fabric
            self.ways(entry, at, out)
        if runs and word != "hair":
            self.refuse(f"{at} has runs, which is the way that hair runs along its texture")
        elif runs and runs not in list(RUNS):
            self.refuse(f"{at}.runs is {json.dumps(runs)}. It is the way that the hair runs along its texture", RUNS)
        elif runs:
            out.runs = RUNS[runs]
        if not isinstance(garment, str):
            self.refuse(f"{at}.garment has to be a text")
        else:
            out.garment = garment
        return out

    def ways(self, entry, at, out):
        """How the threads of cloth run. Its file says it in one of two fields."""
        given = {k: entry[k] for k in ("threads", "bolt") if k in entry and entry[k] is not None and not empty(entry[k])}
        if out.fabric in ("", "none"):
            if given:
                self.refuse(f"{at} has {' and '.join(given)}, and only cloth with threads of its own has that")
        elif not given:
            self.refuse(f'{at}.threads is not said: how those of the {out.fabric} run. "hang" is up each piece as it stands, as in clothes, and "flat" is up in the picture. Where 1 in the texture coordinates is so many meters of cloth, say "bolt": [WIDE, HIGH] in place of it', THREADS)
        elif len(given) == 2:
            self.refuse(f"{at} has threads and bolt, which both say how its threads run. Leave one out")
        elif "threads" in given and given["threads"] not in list(THREADS):
            self.refuse(f"{at}.threads is {json.dumps(given['threads'])}", THREADS)
        elif "bolt" in given and not is_bolt(given["bolt"]):
            self.refuse(f"{at}.bolt is {json.dumps(given['bolt'])[:60]}. It is [WIDE, HIGH], the meters of cloth that 1 in the texture coordinates is, from 0.001 to 1000, and can have the degrees that the warp is turned clockwise as a third number", (), '"bolt": [1.4, 1.4]')
        else:
            out.threads = given

    def labels(self, name, at, folder, out):
        """Reads a picture of flat colors and the JSON beside it."""
        file = inside(folder, name) if isinstance(name, str) else None
        if file is None:
            self.refuse(f"{at}.labels is {json.dumps(name)}, and there is no such picture beside the model")
            return
        beside, img = file.with_suffix(".json"), opened(file.read_bytes())
        if img is None:
            self.refuse(f"the labels {file.name} can't be read as a picture")
            return
        try:
            table = json.loads(beside.read_text())
        except (OSError, ValueError) as e:
            why = "is missing" if isinstance(e, OSError) else f"is no JSON: {e}"
            self.refuse(f'{beside.name} {why}. It says what each color of {file.name} is', (), '{"#ff0000": {"is": "cloth", "garment": "jacket", "fabric": "wool"}, "#00ff00": {"is": "skin"}}')
            return
        a = np.asarray(img.convert("RGB")).astype(np.int64)
        colors = a[..., 0] << 16 | a[..., 1] << 8 | a[..., 2]
        out.labels, out.file = np.full(colors.shape, -1), file
        for color, entry in table.items() if isinstance(table, dict) else ():
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", color) or not isinstance(entry, dict):
                self.refuse(f'{beside.name} has "{color}". Each entry is a color with what is there', (), '"#ff0000": {"is": "skin"}')
                continue
            out.labels[colors == int(color[1:], 16)] = len(out.parts)
            out.parts.append(self.matter(entry, f'{beside.name}["{color}"]', ("labels",), OF_LABEL, folder))
        if len(ways := {json.dumps(part.threads) for part in out.parts if part.threads}) > 1:
            self.refuse(f"{beside.name} says {' and '.join(sorted(ways))}, and threads run one way in one material. Say the same for all of its cloth, or give what is different a material of its own")
        out.colors = colors

    def colors_known(self, uvs):
        """Checks that the labels say something for all places that a mesh uses. `uvs` has the corners of the triangles of each material."""
        for k, m in self.told.matter.items():
            if m.labels is None or k not in uvs:
                continue
            used = covered(uvs[k], m.labels.shape)
            unknown = m.colors[used & (m.labels < 0)]
            if len(unknown):
                kinds, count = np.unique(unknown, return_counts=True)
                top = np.argsort(-count)[:6]
                shown = ", ".join(f"#{kinds[t]:06x} at {count[t]}" for t in top)
                self.refuse(f"{m.file.name} has colors on the mesh that {m.file.with_suffix('.json').name} does not say: {shown} pixels{f', and {len(kinds) - 6} more colors' if len(kinds) > 6 else ''}. Paint flat colors without soft edges, and save it as PNG")

    # --- The face

    def shapes(self):
        """The names of all blend shapes with the nodes that have them."""
        return [(p.node, n) for p in self.model.parts for n in p.morphs]

    def face(self):
        said, model, there, out = self.group("face"), self.model, self.shapes(), self.told.face
        names = list(dict.fromkeys(n for _, n in there))
        for x in said:
            if x not in FACE:
                self.refuse(f'face has "{x}", which the engine does not move', FACE)
        of_file = {}
        for x, binds in model.expressions.items():
            of_file[x] = {(node, n): share for node, index, share in binds for p in model.parts if p.node == node for n in p.morphs if p.order[n] == index}
        for x, (of_arkit, what) in FACE.items():
            name = said.get(x, "")
            if x in said and name is None:
                continue
            if name:
                out[x] = {(node, n): 1.0 for node, n in there if n == name}
                if not out[x]:
                    self.refuse(f"face.{x} is {json.dumps(name)}, and {model.path.name} has no blend shape of that name", alike(name, names))
                    self.offers.add("shapes")
                continue
            # A VRM that has one expression for both eyes shuts both with it.
            by_vrm = of_file.get(x) or (of_file.get("blink") if x.startswith("blink") else None)
            by_name = {(node, n): 1.0 for node, n in there if n in (x, of_arkit)}
            if by_vrm or by_name:
                out[x] = by_vrm or by_name
            elif x in said or (there and not model.vrm):
                self.lack(f"face.{x}", f"the blend shape with which {what}, or null when there is none", "face", x, offers="shapes")

    # --- The pose

    def pose(self, height=None):
        """Checks that the body stands on y = 0 looking along +z in a T-pose, in meters."""
        at = {b: self.model.world[n, :3, 3] for b, n in self.told.bones.items()}
        if any(b not in at for b in REQUIRED):
            return
        file, turned = self.model.path.name, "Turn it in Blender, apply that with Object > Apply > All Transforms, and export it again"
        off = lambda a, b, way: float(np.degrees(np.arccos(np.clip((at[b] - at[a]) @ way / max(np.linalg.norm(at[b] - at[a]), 1e-9), -1, 1))))
        if off("hips", "head", np.array([0, 1, 0])) > 40:
            self.refuse(f"{file} does not stand upright: the way from its hips to its head is {off('hips', 'head', np.array([0, 1, 0])):.0f} degrees off +y, which is up in glTF. {turned}")
            return
        if at["leftUpperArm"][0] <= at["rightUpperArm"][0] or at["leftUpperLeg"][0] <= at["rightUpperLeg"][0]:
            self.refuse(f"the left arm or leg of {file} is not at +x, where it is for someone who looks along +z. Either the body looks another way, or left and right are swapped in bones. {turned}")
            return
        limbs = [(f"{s}{a}", f"{s}{b}", way, what) for s, x in (("left", 1.0), ("right", -1.0)) for a, b, way, what in (
            ("UpperArm", "LowerArm", (x, 0, 0), "straight out to the side"), ("LowerArm", "Hand", (x, 0, 0), "straight out to the side"),
            ("UpperLeg", "LowerLeg", (0, -1, 0), "straight down"), ("LowerLeg", "Foot", (0, -1, 0), "straight down"))]  # fmt: skip
        bent = [(a, d, what) for a, b, way, what in limbs if (d := off(a, b, np.array(way, float))) > STRAIGHT]
        if bent:
            shown = "; ".join(f"{a} is {d:.0f} degrees off from {what}" for a, d, what in bent)
            self.refuse(f"{file} is not in a T-pose, as VRM 1.0 has it: {shown}. Pose it so in Blender, apply the armature modifier of the mesh, make it the rest pose with Pose > Apply > Apply Pose as Rest Pose, and bind the mesh again")
        self.joints_in_place(at)
        if height is None and self.high is not None and not SMALLEST <= self.high <= LARGEST:
            self.refuse(f"{file} is {self.high:.4g} m high, and people are from {SMALLEST} to {LARGEST} m. Lengths in glTF are meters: export it at its real size, or give height=")

    def joints_in_place(self, at):
        """Refuses bones of the trunk and the shoulders with which a body would bend the wrong way. `at` has where the joints are."""
        named = lambda b: f'{b} ("{self.model.names[self.told.bones[b]]}")'
        low, below = (at["leftUpperLeg"] + at["rightUpperLeg"])[1] / 2, "the middle of both upper legs"
        for b in ("spine", "chest", "upperChest", "neck", "head"):
            if b not in at:
                continue
            if at[b][1] <= low:
                self.refuse(f"{named(b)} is no higher than {below}. The joints of spine, chest, upperChest, neck and head go up in this order. Name the bones that lie so, and say null for a chest, upperChest or neck that the body lacks")
                self.offers.add("nodes")
            low, below = at[b][1], named(b)
        across = at["leftUpperArm"] - at["rightUpperArm"]
        for s, x in (("left", 1.0), ("right", -1.0)):
            if f"{s}Shoulder" in at:
                inside = float((at[f"{s}UpperArm"] - at[f"{s}Shoulder"]) @ across * x / (across @ across))
                if inside < INSIDE:
                    where = f"only {inside:.0%} of the way between both arms farther in than" if inside > 0 else "no farther in than"
                    self.refuse(f'{named(f"{s}Shoulder")} is {where} {named(f"{s}UpperArm")}, and it lifts the arm from {INSIDE:.0%} on. Put its joint at the inner end of the collarbone, or say "{s}Shoulder": null in bones')

    def stands(self, moment):
        """Checks the pose that a motion is measured from. Arms may hang lower than in a T-pose, and with `moment` the body may look any way."""
        at, unit = {b: self.model.world[n, :3, 3] for b, n in self.told.bones.items()}, lambda v: v / max(np.linalg.norm(v), 1e-9)
        up = np.array([0.0, 1.0, 0.0])
        left = at["leftUpperLeg"] - at["rightUpperLeg"] + at["leftUpperArm"] - at["rightUpperArm"]
        left = unit(left * [1, 0, 1])
        off = lambda a, b, way: float(np.degrees(np.arccos(np.clip(unit(at[b] - at[a]) @ way, -1, 1))))
        when = "at that moment" if moment else "at rest"
        hint = "Give rest= another second" if moment else "Say with rest= at which second of the clip someone stands in a T-pose, or give the armature that rest pose in Blender"
        bent = [("the way from its hips to its head", d, "straight up") for d in [off("hips", "head", up)] if d > 30]
        for s, x in (("left", 1.0), ("right", -1.0)):
            bent += [(b, d, "straight down") for b, c in ((f"{s}UpperLeg", f"{s}LowerLeg"), (f"{s}LowerLeg", f"{s}Foot")) if (d := off(b, c, -up)) > 30]
            bent += [(b, d, "straight out to the side") for b, c in ((f"{s}UpperArm", f"{s}LowerArm"), (f"{s}LowerArm", f"{s}Hand")) if (d := off(b, c, left * x)) > 65]
        if bent:
            self.refuse(f"nobody stands in a T-pose {when} in {self.model.path.name}: {'; '.join(f'{b} is {d:.0f} degrees off from {what}' for b, d, what in bent)}. {hint}")
        elif not moment and left[0] < np.cos(np.radians(STRAIGHT)):
            self.refuse(f"the left arm and leg in {self.model.path.name} are not at +x at rest, where they are for someone who looks along +z. Either the body looks another way, or left and right are swapped in bones. Turn it in Blender, apply that with Object > Apply > All Transforms, and export it again")
        else:
            self.joints_in_place(at)

    # --- All of it

    def read(self, height=None):
        """Reads and checks everything. Returns what is said."""
        model = self.model
        known = False
        if not self.skinned:
            self.refuse(f"no mesh in {model.path.name} hangs on bones, so nothing moves its skin. In Blender, select the mesh and then the armature, and use Object > Parent > With Automatic Weights")
        else:
            self.bones()
            self.sizes()
            known = not self.wrong
            self.follows()
        for m in model.missing:
            self.refuse(m)
        for p in model.parts:
            if p.joints is not None and (bare := int((p.weights.sum(1) <= 0).sum())):
                self.refuse(f'{bare} corners of the mesh "{p.name}" hang on no bone. Give each a weight')
        whole = self.skinned and all(b in self.told.bones for b in REQUIRED)
        rig = self.rig() if whole else None
        self.high = self.height(rig) if whole else None
        self.words()
        self.materials(rig)
        self.colors_known({k: np.concatenate(x) for k in self.told.matter if (x := [p.uv[p.tris] for p in model.parts if p.look == k and p.uv is not None])})
        self.face()
        if known:
            self.pose(height)
        return self.told

    def height(self, rig):
        """How high the body is from its lowest corner to its highest one."""
        lo, hi = np.inf, -np.inf
        for p in self.model.parts:
            if p.joints is None and rig.holder(p.node) is None:
                continue
            y = shown(self.model, p)[:, 1]
            lo, hi = min(lo, y.min()), max(hi, y.max())
        return float(hi - lo)

    def refusal(self, writes):
        """All that is wrong, as one refusal. With `writes`, a model that has no file yet gets one with all empty fields."""
        model, has = self.model, {}
        if writes and self.lacks and not self.path.exists():
            order = {f: self.lacks[f] for f in FIELDS if f in self.lacks}
            self.path.write_text(json.dumps(order, indent=2, ensure_ascii=False) + "\n")
            has["wrote"] = f"{self.path} has every field that is missing, empty. Fill them in, null where the body has none, and run this again"
        if "nodes" in self.offers:
            has["nodes"] = [model.names[j] for j in self.joints] or list(model.names)
            has["more_bones"] = f"bones can also have {', '.join(b for b in MORE if b not in self.told.bones)}"
        if "materials" in self.offers:
            has["materials"] = [look.name for look in model.looks]
            has["words"] = WORDS
        if "shapes" in self.offers:
            has["shapes"] = list(dict.fromkeys(n for _, n in self.shapes()))
        if model.copyright and not (self.told.source and self.told.license):
            has["copyright"] = model.copyright
        return Refused(self.wrong[0].why, all=self.wrong, file=self.path if self.lacks or self.path.exists() else "", has=has | {"more": HELP})


def is_bolt(x):
    """Whether these are the meters of cloth across and up, with or without the degrees that the warp is turned."""
    numbers = isinstance(x, list) and len(x) in (2, 3) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in x)
    return numbers and all(0.001 <= v <= 1000 for v in x[:2]) and all(-360 <= v <= 360 for v in x[2:])


def shown(model, p):
    """Where the corners of a part are in the pose that the file shows."""
    if p.joints is None:
        m = model.world[p.node]
        return p.pos @ m[:3, :3].T + m[:3, 3]
    table = np.zeros((len(model.names), 4, 4))
    for j in np.unique(p.joints[p.weights > 0]):
        table[j] = model.world[j] @ p.inverse[int(j)]
    w = p.weights / np.maximum(p.weights.sum(1, keepdims=True), 1e-9)
    turned = np.einsum("nk,nkab->nab", w, table[p.joints])
    return np.einsum("nab,nb->na", turned[:, :3, :3], p.pos) + turned[:, :3, 3]


def covered(uv, size):
    """The pixels of a picture whose middles are in one of the triangles."""
    high, wide = size
    out = np.zeros(size, bool)
    for a, b, c in uv * [wide, high]:
        area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(area) < 1e-9:
            continue
        x = np.arange(int(np.ceil(min(a[0], b[0], c[0]) - 0.5)), int(np.floor(max(a[0], b[0], c[0]) - 0.5)) + 1)
        y = np.arange(int(np.ceil(min(a[1], b[1], c[1]) - 0.5)), int(np.floor(max(a[1], b[1], c[1]) - 0.5)) + 1)
        px, py = x[None] + 0.5 - a[0], y[:, None] + 0.5 - a[1]
        u, v = (px * (c[1] - a[1]) - (c[0] - a[0]) * py) / area, ((b[0] - a[0]) * py - px * (b[1] - a[1])) / area
        iy, ix = np.nonzero((u >= 0) & (v >= 0) & (u + v <= 1))
        out[y[iy] % high, x[ix] % wide] = True
    return out


def read(model, writes=False, height=None):
    """What is said about a model, or a refusal with all that is missing or wrong."""
    r = Reader(model)
    told = r.read(height)
    if r.wrong:
        raise r.refusal(writes)
    told.rig, told.height = r.rig(), r.high
    told.moving = [*r.skinned, *(p.node for p in model.parts if p.joints is None and told.rig.holder(p.node))]
    return told


def bones_of(moves, moment=False):
    """The bones of a file with movements, by the same rules as those of a body. Its `world` has where its nodes are when the body stands in
    a T-pose: at rest, or with `moment` at a moment of a clip, when it may look any way."""
    r = Reader(moves, moves.joints or range(len(moves.names)))
    for name in r.said:
        if name not in FIELDS:
            r.refuse(f'there is no field "{name}"', alike(name, FIELDS) or FIELDS)
    r.bones()
    if not r.wrong:
        r.stands(moment)
    if r.wrong:
        raise r.refusal(True)
    return r.rig()


def materials(model, told):
    """What each material is, in words."""
    word = lambda m: f"{m.word} of {m.fabric}" if m.fabric not in ("", "none") else m.word
    return {model.looks[k].name: word(m) if m.labels is None else {f"{p.garment}, {word(p)}" if p.garment else word(p): m.file.name for p in m.parts} for k, m in told.matter.items()}


def hands(bones):
    """How a hand is turned that has too few knuckles to say so."""
    out = []
    for s in ("left", "right"):
        own = [f"{s}{k}" for k in KNUCKLES if f"{s}{k}" in bones]
        if len(own) < 2:
            points = own[0] if own else "the farthest of what moves with it"
            out.append(f"two or more of {', '.join(f'{s}{k}' for k in KNUCKLES)}, so the {s} hand is turned as its forearm is and points to {points}, or straight on where that is over 45 degrees aside")
    return out


def shoulders(bones):
    """Where the shoulders are that nobody states."""
    where = f"so it is put at {MADE_SHOULDER:.0%} of the way from the middle between both arms to"
    return [f"{s}Shoulder, {where} {s}UpperArm, and {MADE_HIGHER:.0%} of the height of the body above that" for s in ("left", "right") if f"{s}Shoulder" not in bones]


def lacking(model, told):
    """What a body could have beside what it needs, and what follows from doing without it."""
    has, out = told.bones, []
    fingers = [b for b in MORE if any(f in b for f in ("Thumb", "Index", "Middle", "Ring", "Little"))]
    out += hands(has)
    if not any(b in has for b in fingers):
        out.append("bones of the fingers, so its hands keep the shape that they have")
    elif lost := [b for b in fingers if b not in has]:
        out.append(f"the fingers {', '.join(lost)}, which keep the shape that they have")
    if "neck" not in has:
        out.append("neck, so the skin of its neck is shared out by height")
    out += [f"{x}. It does not rise with the arm" for x in shoulders(has)]
    if toes := [b for b in ("leftToes", "rightToes") if b not in has]:
        out.append(f"{' and '.join(toes)}, so its feet bend where those of most people do")
    if not all(b in has for b in ("chest", "upperChest")):
        out.append(f"{' and '.join(b for b in ('chest', 'upperChest') if b not in has)}, so the skin of its trunk is shared out by height")
    if not all(b in has for b in ("leftEye", "rightEye")):
        out.append("leftEye and rightEye, so it never turns its eyes")
    if not all(x in told.face for x in ("blinkLeft", "blinkRight")):
        out.append("blend shapes for blinkLeft and blinkRight, so it never blinks")
    if not any(x in told.face for x in ("mouthSmileLeft", "mouthSmileRight")):
        out.append("blend shapes for mouthSmileLeft and mouthSmileRight, so it never smiles")
    if "aa" not in told.face and "jaw" not in has:
        out.append("a jaw or a blend shape for aa, so its mouth stays shut when it talks")
    each = [(look, part) for k, m in told.matter.items() for look in [model.looks[k]] for part in (m.parts if m.labels is not None else [m])]
    if hair := list(dict.fromkeys(look.name for look, part in each if part.word == "hair" and part.runs is None and look.runs is None)):
        out.append(f"runs on the hair {', '.join(hair)}, so no light runs along its strands")
    return out


def carried(told, most=12):
    """The further nodes that move something, by the bone that they move with."""
    out = {}
    named = {n: b for b, n in STANDARD.items()}
    for n in told.moving:
        if n not in told.rig.bone_of:
            out.setdefault(named[told.rig.holder(n)], []).append(told.rig.names[n])
    return {b: [*names[:most], *([f"and {len(names) - most} more"] if len(names) > most else [])] for b, names in out.items()}
