"""Finds out which bones of a model are the thighs, the forearms and so on of a person.

Names tell it for the usual rigs. For others the shape of the tree of bones does, together with where the bones are. The
standard names are those of tools/people.py, such as "L Forearm" and "Spine1".
"""
import re

import numpy as np

from figure_read import Refused

LIMBS = {"arm": ("Clavicle", "UpperArm", "Forearm", "Hand"), "leg": ("Thigh", "Calf", "Foot", "Toe0")}
NEEDED = [f"{s} {b}" for s in "LR" for b in ("UpperArm", "Thigh")]
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
OTHER_KINDS = "The clips of the library are those of people, and models can't bring their own clips yet"

# What a bone is by its name, without its side and without spaces. The first that fits counts.
HELPERS = re.compile(r"twist|roll|share|(^|[^a-z])ik|ik$|^ik|pole|target|control|ctrl|dummy|helper|corrective|slot|attach|socket|weapon|prop$|cloth|skirt|tops|cape|bust|breast|boob|muscle|collider|buffer")
KNOWN = [
    ("jaw", r"^(?!.*upper).*jaw"), ("lid", r"eyelid|eyeblink|^lid|lid(upper|lower)|blink"), ("brow", r"brow"), ("eye", r"^(faceeye|eye|eyeball|eyejoint|eyebone)\d*$"),
    ("hair", r"hair|ponytail|braid|bang|ahoge"), ("ear", r"^ear"), ("tail", r"tail"),
    ("thumb", r"thumb|^finger0"), ("index", r"index|^finger1"), ("middle", r"middle|^mid\d|fingermid|^finger2"), ("ring", r"ring|^finger3"), ("pinky", r"pinky|pinkie|little|^finger4"),
    ("toe", r"toe|^ball\d*$|^football"), ("foot", r"foot|ankle"), ("thigh", r"^(up|upper)_?leg|thigh|^legupper|^leg0?1$|^hipjoint|^femur"), ("calf", r"^(low|lower)_?leg|calf|shin|knee|^leg0?2$|^leglower|^tibia"), ("leg", r"^legs?$"),
    ("forearm", r"fore_?arm|(low|lower)_?arm|elbow|^arm0?2$|^armlower"), ("upperarm", r"(up|upper)_?arm|shldr|^arm0?1$|^armupper|^humerus"), ("arm", r"^arms?$"),
    ("hand", r"^hand|wrist|^palm\d*$"), ("clavicle", r"clavicle|collar|shoulder|scapula"),
    ("head", r"^(face)?head\d*$|^skull"), ("neck", r"^neck"), ("spine", r"spine|chest|abdomen|torso|waist|belly|stomach|trunk|ribcage|^body$|thorax"), ("hips", r"^(hips?|pelvis|cog|bip\d*pelvis|lowerbody)\d*$"),
]  # fmt: skip
KNOWN = [(kind, re.compile(p)) for kind, p in KNOWN]
FAMILIES = (
    ("Mixamo", r"mixamorig"), ("Rocketbox or 3ds Max Biped", r"^Bip\d+ "), ("VRoid", r"^J_Bip_"), ("Character Creator", r"^CC_Base_"), ("Rigify", r"^(DEF|ORG)-"),
    ("Unreal", r"^(upperarm_[lr]|lowerarm_[lr]|clavicle_[lr])$"), ("Daz", r"^(lShldr|abdomen|lThigh)"), ("Ready Player Me or Mixamo", r"^(LeftForeArm|RightUpLeg)$"),
)  # fmt: skip


def words_of(name):
    """The words of a name in small letters: "mixamorig:LeftForeArm" has left, fore and arm."""
    name = re.sub(r"^mixamorig\d*[_ ]?", "", re.split(r"[:|]", name)[-1])
    name = re.sub(r"^(Bip\d+|J_Bip|J_Adj|J_Sec|J_Aim|J_Roll|CC_Base|DEF|ORG|MCH|Armature|Skeleton|b|jnt|joint|bone)[ _.-]+", "", name, flags=re.IGNORECASE)
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    name = re.sub(r"([A-Z])([A-Z][a-z])", r"\1 \2", name)
    return [w for w in re.split(r"[^A-Za-z0-9]+", name.lower()) if w and w not in ("jnt", "joint", "bone", "def", "skeleton", "c", "m", "bip", "end")]


def without_numbers(names):
    """The names without the running numbers that Sketchfab puts behind all of them."""
    ends = [re.search(r"_(\d+)$", n) for n in names]
    if sum(e is not None for e in ends) < 0.7 * len(names) or len({e[1] for e in ends if e}) < 0.95 * sum(e is not None for e in ends):
        return list(names)
    return [n[: e.start()] if e else n for n, e in zip(names, ends)]


def side_of(words):
    """L or R, and the words without it."""
    for i, w in enumerate(words):
        if w in ("l", "left", "r", "right", "lt", "rt", "lf"):
            return w[0].upper(), words[:i] + words[i + 1 :]
    if words and (m := re.match(r"^(left|right)(\w+)$", words[0])):
        return m[1][0].upper(), [m[2], *words[1:]]
    if words and (m := re.match(r"^(\w+?)(left|right)$", words[-1])):
        return m[2][0].upper(), [*words[:-1], m[1]]
    return "", words


def kind_of(name):
    """What a bone is by its name, its side, its number, and whether it only helps another one."""
    words = words_of(name)
    side, rest = side_of(words)
    text = "".join(rest)
    helps = bool(HELPERS.search(" ".join(rest)) or HELPERS.search(text)) or re.search(r"([_.]end|nub|_tip)$", name, re.IGNORECASE) is not None
    number = [int(x) for x in re.findall(r"\d+", text)]
    # In "LeftHandIndex1" the finger counts, and in "UpperChest" the chest.
    for kind, p in KNOWN:
        if p.search(text):
            return kind, side, number[-1] if number else 0, helps
    return "", side, number[-1] if number else 0, helps


VRM = {"hips": "Pelvis", "neck": "Neck", "head": "Head", "jaw": "MJaw", "leftEye": "LEye", "rightEye": "REye"}
for _s, _l in (("L", "left"), ("R", "right")):
    VRM |= {f"{_l}{a}": f"{_s} {b}" for a, b in (("Shoulder", "Clavicle"), ("UpperArm", "UpperArm"), ("LowerArm", "Forearm"), ("Hand", "Hand"), ("UpperLeg", "Thigh"), ("LowerLeg", "Calf"), ("Foot", "Foot"), ("Toes", "Toe0"))}
    for _i, _f in enumerate(("Thumb", "Index", "Middle", "Ring", "Little")):
        for _k, _j in enumerate(("Metacarpal", "Proximal", "Distal") if _f == "Thumb" else ("Proximal", "Intermediate", "Distal")):
            VRM[f"{_l}{_f}{_j}"] = f"{_s} Finger{_i}{_k or ''}"


class Rig:
    """The bones of a model: `at` has where each node is while the shape is as it was made, and `of` the node of each
    standard bone. `spine` are the nodes between hips and neck, from below."""

    def __init__(self, model, at, used):
        self.names, self.parents, self.at, self.used = without_numbers(model.names), model.parents, at, used
        self.of, self.spine, self.kinds, self.guessed, self.reach = {}, [], {}, [], {}
        self.aims = model.aims
        self.children = [[] for _ in self.names]
        for i, p in enumerate(self.parents):
            if p is not None:
                self.children[p].append(i)

    def below(self, i):
        out, todo = [], [i]
        while todo:
            x = todo.pop()
            out.append(x)
            todo += self.children[x]
        return out

    def above(self, i):
        out = []
        while (i := self.parents[i]) is not None:
            out.append(i)
        return out

    def depth(self, i):
        return len(self.above(i))


def family(names):
    for name, p in FAMILIES:
        if any(re.search(p, n) for n in names):
            return name
    return ""


def by_vrm(rig, humanoid):
    """The bones that a VRM file names."""
    for bone, node in humanoid.items():
        if bone in VRM and node is not None and node < len(rig.names):
            rig.of[VRM[bone]] = node
    if all(b in rig.of for b in ("Pelvis", "Head", *NEEDED)):
        # The chain between hips and neck may have more bones than the three that the standard knows.
        rig.spine = spine_between(rig)
        return True
    return False


def spine_between(rig):
    top = rig.of.get("Neck", rig.of.get("Head"))
    way = rig.above(top)
    hips = rig.of["Pelvis"]
    return list(reversed(way[: way.index(hips)])) if hips in way else [i for i in reversed(way) if rig.kinds.get(i, ("",))[0] == "spine"]


def by_names(rig):
    """The bones by what they are called. Returns whether all that a person needs was found."""
    order = sorted(range(len(rig.names)), key=lambda i: (rig.depth(i), i))
    rig.kinds = {i: kind_of(rig.names[i]) for i in order}
    weighted = {i for i in order if any(j in rig.used for j in rig.below(i))}
    found = {}
    for i in order:
        kind, side, number, helps = rig.kinds[i]
        if kind and not helps and i in weighted:
            found.setdefault((kind, side), []).append(i)
    first = lambda kind, side="": next(iter(found.get((kind, side), [])), None)
    for side in "LR":
        # In "LeftArm" and "LeftLeg" of Mixamo the arm is the upper one, and the leg the lower one.
        names = {"UpperArm": first("upperarm", side), "Forearm": first("forearm", side), "Hand": first("hand", side), "Clavicle": first("clavicle", side)}
        arm, leg = first("arm", side), first("leg", side)
        if names["UpperArm"] is None:
            names["UpperArm"] = arm
        elif names["Forearm"] is None:
            names["Forearm"] = arm
        if names["UpperArm"] is None and names["Clavicle"] is not None and names["Forearm"] is not None:
            # Others name joints, so that the shoulder is where the upper arm begins, and may come after a collar.
            *collars, names["UpperArm"] = found[("clavicle", side)][:2]
            names["Clavicle"] = collars[0] if collars else None
        names |= {"Thigh": first("thigh", side), "Calf": first("calf", side), "Foot": first("foot", side), "Toe0": first("toe", side)}
        if names["Toe0"] is None and len(feet := found.get(("foot", side), [])) > 1 and names["Foot"] in rig.above(feet[1]):
            names["Toe0"] = feet[1]
        if names["Thigh"] is None:
            names["Thigh"] = leg if leg is not None else first("hips", side)
        elif names["Calf"] is None:
            names["Calf"] = leg
        rig.of |= {f"{side} {k}": v for k, v in names.items() if v is not None}
        for f, name in enumerate(FINGERS):
            chain = finger_chain(rig, found.get((name, side), []), names["Forearm"])
            for k, node in enumerate(chain[:3]):
                rig.of[f"{side} Finger{f}{k or ''}"] = node
        find_fingers(rig, side)
        if (eye := first("eye", side)) is not None:
            rig.of[f"{side}Eye"] = eye
    for kind, name in (("hips", "Pelvis"), ("neck", "Neck"), ("head", "Head"), ("jaw", "MJaw")):
        if (i := first(kind)) is not None:
            rig.of[name] = i
    # Bones of a face with the very names of the standard.
    for i in weighted:
        name = re.sub(r"^Bip\d+ ", "", rig.names[i])
        if re.match(r"^[LRM](Eye|Jaw|Masseter|Cheek|Caninus|Mouth|Upperlip|UpperLip|BottomLip|Tongue|Nose|(Inner|Outer|Middle)Eyebrow)", name) and name != rig.names[i]:
            rig.of[name] = i
    rig.spine = found.get(("spine", ""), [])
    settle_trunk(rig)
    return all(b in rig.of for b in ("Pelvis", *NEEDED)) and ("Head" in rig.of or "Neck" in rig.of or bool(rig.spine))


def finger_chain(rig, nodes, arm):
    """The three bones of a finger, without the one in the palm that some rigs have."""
    nodes = [i for i in nodes if arm is None or arm in rig.above(i)]
    if not nodes:
        return []
    chain = [nodes[0]]
    while next_ := [i for i in nodes if rig.parents[i] == chain[-1]]:
        chain.append(next_[0])
    if len(chain) > 3 and re.search(r"meta|carpal|palm", rig.names[chain[0]], re.IGNORECASE):
        chain = chain[1:]
    elif len(chain) > 3:
        # A fourth one marks the tip, unless skin hangs on it.
        chain = chain[1:4] if chain[3] in rig.used and not re.search(r"4$|end", rig.names[chain[3]], re.IGNORECASE) else chain[:3]
    return chain


def find_fingers(rig, side):
    """The fingers of a hand whose bones have names that tell nothing: four or five chains that end about as far away."""
    hand = rig.of.get(f"{side} Hand")
    if hand is None or any(b.startswith(f"{side} Finger") for b in rig.of):
        return
    chains = [limb_ends(rig, c)[1] for c in rig.children[hand] if any(j in rig.used for j in rig.below(c))]
    chains = [c for c in chains if len(c) > 1]
    if len(chains) not in (4, 5):
        return
    ways = np.array([rig.at[c[1]] - rig.at[c[0]] for c in chains])
    ways /= np.maximum(np.linalg.norm(ways, axis=1, keepdims=True), 1e-12)
    # The thumb points away from the others.
    thumb = int(np.argmin((ways @ ways.T).sum(1)))
    others = sorted((k for k in range(len(chains)) if k != thumb), key=lambda k: np.linalg.norm(rig.at[chains[k][0]] - rig.at[chains[thumb][0]]))
    for f, k in enumerate([thumb, *others]):
        for j, node in enumerate(chains[k][:3]):
            rig.of[f"{side} Finger{f}{j or ''}"] = node


def settle_trunk(rig):
    """Sorts hips, spine, neck and head by how they hang on each other."""
    thighs = [rig.of[f"{s} Thigh"] for s in "LR" if f"{s} Thigh" in rig.of]
    arms = [rig.of[f"{s} UpperArm"] for s in "LR" if f"{s} UpperArm" in rig.of]
    if len(thighs) == 2:
        both = [i for i in rig.above(thighs[0]) if i in rig.above(thighs[1])]
        # Hips are what both legs and the spine hang on, whatever they are called. A rig can have a root of that name as well.
        joint = next((i for i in both if i in rig.used), both[0] if both else None)
        named = rig.of.get("Pelvis")
        # The legs of a Biped hang on the first bone of the spine, right above the hips.
        on_spine = joint is not None and named in rig.used and rig.parents[joint] == named and rig.kinds[joint][0] == "spine"
        if joint is not None and not on_spine and (named is None or named not in both or named in rig.above(joint)):
            rig.of["Pelvis"] = joint
    if "Head" in rig.of and "Pelvis" in rig.of:
        way = list(reversed(rig.above(rig.of["Head"])))
        hips = rig.of["Pelvis"]
        way = way[way.index(hips) + 1 :] if hips in way else [i for i in way if rig.kinds[i][0] in ("spine", "neck")]
        if len(arms) == 2:
            hold = [i for i in way if all(i in rig.above(a) for a in arms)]
            # The collar bones of a Biped hang on the neck.
            hold = hold[:-1] if hold and rig.kinds[hold[-1]][0] == "neck" else hold
            over = [i for i in way if i not in hold]
            necks = [i for i in over if i in rig.used or rig.kinds.get(i, ("",))[0] == "neck"]
            # The bones above where the arms begin are the neck. Rigify calls them spine as well.
            if necks:
                rig.of["Neck"] = necks[0]
                way = hold
            else:
                rig.of.pop("Neck", None)
        else:
            way = [i for i in way if i != rig.of.get("Neck") and rig.kinds[i][0] != "neck"]
        rig.spine = way
    elif rig.spine and "Pelvis" in rig.of:
        rig.spine = [i for i in rig.spine if i != rig.of["Pelvis"]]
        over = [i for i in rig.spine if arms and not any(i in rig.above(a) for a in arms)]
        if len(over) > 1 and "Neck" not in rig.of:
            # Rigify calls neck and head spine as well.
            rig.of["Neck"], rig.of["Head"] = over[0], over[-1]
            rig.spine = [i for i in rig.spine if i not in over]


# --- Bones without names that help


def limb_ends(rig, start):
    """The leaf that is farthest from where a limb starts, along its bones, and the way there."""
    best, way = 0.0, [start]
    todo = [(start, 0.0, [start])]
    while todo:
        i, far, path = todo.pop()
        if far >= best:
            best, way = far, path
        for c in rig.children[i]:
            if any(j in rig.used for j in rig.below(c)):
                todo.append((c, far + float(np.linalg.norm(rig.at[c] - rig.at[i])), [*path, c]))
    return best, way


def pairs(rig, up, high):
    """Two limbs that hang on the same bone and mirror each other: the bone, both chains, and how long they are."""
    out = []
    for n in range(len(rig.names)):
        kids = [c for c in rig.children[n] if any(j in rig.used for j in rig.below(c))]
        ends = [limb_ends(rig, c) for c in kids]
        for a in range(len(kids)):
            for b in range(a + 1, len(kids)):
                (la, wa), (lb, wb) = ends[a], ends[b]
                if min(la, lb) < 0.1 * high or len(wa) < 2 or len(wb) < 2:
                    continue
                # One of the two may end in more bones than the other, like a hand with a tool, if both begin alike.
                like = min(la, lb) > 0.75 * max(la, lb)
                apart = rig.at[wa[-1 if like else 0]] - rig.at[wb[-1 if like else 0]]
                if abs(apart @ up) > 0.12 * high or np.linalg.norm(apart) < 0.02 * high:
                    continue
                out.append((n, wa, wb, (la + lb) / 2))
    return out


def by_shape(rig, up, high):
    """The bones by how they hang on each other and where they are, for a model that is `high` along `up`."""
    y = lambda i: float(rig.at[i] @ up)
    all_ = pairs(rig, up, high)
    legs = [p for p in all_ if y(p[1][0]) - y(p[1][-1]) > 0.25 * high]
    if not legs:
        return False
    low = min(y(p[1][-1]) for p in legs)
    legs = max((p for p in legs if y(p[1][-1]) < low + 0.12 * high), key=lambda p: (p[3], -rig.depth(p[0])))
    taken = set(rig.below(legs[1][0])) | set(rig.below(legs[2][0]))
    arms = [p for p in all_ if not taken & {p[0], p[1][0]} and y(p[1][0]) > y(legs[0]) + 0.08 * high]
    if not arms:
        return False
    arms = max(arms, key=lambda p: (round(p[3] / high, 1), -rig.depth(p[0])))
    rig.of, rig.spine = {"Pelvis": legs[0]}, []
    held = set(rig.below(arms[1][0])) | set(rig.below(arms[2][0]))
    others = [c for c in rig.children[arms[0]] if c not in held and any(j in rig.used for j in rig.below(c))]
    if others:
        # Of what else is on the shoulders, the head gets highest.
        top = max(others, key=lambda c: max(y(i) for i in rig.below(c) if i in rig.used) + 0.01 * len(rig.below(c)))
        _, way = limb_ends(rig, top)
        way = [i for i in way if i in rig.used] or way
        rig.of["Neck" if len(way) > 1 else "Head"] = way[0]
        if len(way) > 1:
            rig.of["Head"] = way[1]
    way = list(reversed([arms[0], *rig.above(arms[0])]))
    rig.spine = [i for i in (way[way.index(legs[0]) + 1 :] if legs[0] in way else way) if i in rig.used or i == arms[0]]
    # Which side is left comes from the way that the feet point, once both are known.
    for s, chain in (("L", arms[1]), ("R", arms[2])):
        name_limb(rig, s, chain, LIMBS["arm"], up, high)
        find_fingers(rig, s)
    for s, chain in (("L", legs[1]), ("R", legs[2])):
        name_limb(rig, s, chain, LIMBS["leg"], up, high)
    rig.guessed.append("the names of the bones tell little, so arms, legs and head come from where the bones are")
    return True


def name_limb(rig, side, chain, names, up, high):
    """Finds the shoulder, elbow and wrist of a chain, or hip, knee and ankle: two bones about as long, and a short end."""
    p = [rig.at[i] for i in chain]
    n = len(chain)
    arm = names is LIMBS["arm"]
    if arm:
        # Fingers begin where a chain splits.
        split = next((k for k in range(1, n) if len([c for c in rig.children[chain[k]] if any(j in rig.used for j in rig.below(c))]) > 1), n - 1)
    else:
        floor = min(q @ up for q in p)
        split = next((k for k in range(1, n) if p[k] @ up < floor + 0.09 * high), n - 1)
    best, found = -1e9, (0, max(split - 1, 0), split)
    for i in range(0, max(split - 1, 1)):
        for j in range(i + 1, split):
            a, b = np.linalg.norm(p[j] - p[i]), np.linalg.norm(p[split] - p[j])
            if min(a, b) < 1e-6:
                continue
            much = (a + b) / high - 1.5 * abs(a - b) / (a + b)
            if much > best:
                best, found = much, (i, j, split)
    i, j, k = found
    if k == 1 and arm and rig.reach[chain[1]] > np.linalg.norm(p[1] - p[0]):
        # What is left beyond the second of two bones is too long for a hand.
        j = 1
    rig.of[f"{side} {names[1 if arm else 0]}"] = chain[i]
    if j > i:
        rig.of[f"{side} {names[2 if arm else 1]}"] = chain[j]
    if k > j:
        rig.of[f"{side} {names[3 if arm else 2]}"] = chain[k]
    if arm and i > 0:
        rig.of[f"{side} Clavicle"] = chain[i - 1]
    if not arm and k + 1 < n:
        rig.of[f"{side} Toe0"] = chain[k + 1]


# --- Is it a person?


def ends_of(rig, bones):
    """For both sides the first of these bones that is known."""
    return [next(rig.at[rig.of[f"{s} {b}"]] for b in bones if f"{s} {b}" in rig.of) for s in "LR"]


def upwards(rig):
    """The way from the feet to the hips."""
    way = np.mean(ends_of(rig, ("Thigh",)), 0) - np.mean(ends_of(rig, ("Foot", "Calf", "Thigh")), 0)
    if np.linalg.norm(way) < 1e-9:
        way = np.mean(ends_of(rig, ("UpperArm",)), 0) - np.mean(ends_of(rig, ("Thigh",)), 0)
    return way / max(np.linalg.norm(way), 1e-12)


def need_person(rig, high, file):
    """Refuses what does not stand on two legs with two arms and a head."""
    up = upwards(rig)
    trunk = np.mean(ends_of(rig, ("UpperArm",)), 0) - np.mean(ends_of(rig, ("Thigh",)), 0)
    lean = np.degrees(np.arccos(np.clip(trunk @ up / max(np.linalg.norm(trunk), 1e-9), -1, 1)))
    hands = max(float(h @ up) for h in ends_of(rig, ("Hand", "Forearm", "UpperArm")))
    feet = min(float(f @ up) for f in ends_of(rig, ("Foot", "Calf", "Thigh")))
    # The front feet of an animal are where its hands would be. Hands that hang down are far above the feet.
    if lean > 50 or (lean > 25 and hands < feet + 0.2 * high):
        raise Refused(f"the model in {file} walks on four legs, or lies: its trunk leans {lean:.0f} degrees from the way that its legs stand. Only people and others who stand on two legs fit the skeleton. {OTHER_KINDS}")
    if any(rig.kinds.get(i, ("",))[0] == "tail" for i in rig.used):
        rig.guessed.append("its tail does not move by itself and follows the hips")


def refuse(rig, file):
    shown = [rig.names[i] for i in sorted(rig.used)][:12]
    lacks = [what for what, bone in (("two arms", "UpperArm"), ("two legs", "Thigh")) if not all(f"{s} {bone}" in rig.of for s in "LR")]
    raise Refused(f"the bones of the model in {file} are not those of a whole person: {' and '.join(lacks) or 'hips that hold legs and trunk'} were not found among {', '.join(shown)}{' and others' if len(rig.used) > 12 else ''}. {OTHER_KINDS}")


def fill_hips(rig):
    """Rigs whose legs do not hang on the hips still have one bone that carries most of the lower trunk."""
    if "Pelvis" not in rig.of and rig.spine:
        rig.of["Pelvis"] = rig.spine[0]
        rig.spine = rig.spine[1:]


def found(rig):
    """How many of the bones that move most are known."""
    return sum(f"{s} {b}" in rig.of for s in "LR" for b in ("UpperArm", "Forearm", "Hand", "Thigh", "Calf", "Foot"))


def recognise(model, at, body, used, ups, file):
    """The `Rig` of a model whose nodes are `at` these places and whose skin is that of `body`. `used` are the nodes with skin
    on them, and `ups` ways that may point up, the likeliest first."""
    named = Rig(model, at, used)
    ok = by_names(named)
    named.how = f"the names of the bones are those of {name}" if (name := family(named.names)) else "by the names of the bones"
    rig = named
    given = Rig(model, at, used)
    if by_vrm(given, model.humanoid):
        rig, ok = given, True
        rig.kinds, rig.how = named.kinds, "the VRM file names its bones"
    if not ok or found(rig) < 12:
        main = body.on[np.arange(len(body.on)), np.argmax(body.much, 1)]
        reach = {n: float(np.linalg.norm(body.pos[main == n] - at[n], axis=1).max()) if (main == n).any() else 0.0 for n in used}
        for up in ups:
            other = Rig(model, at, used)
            other.reach = reach
            other.kinds = {i: ("", *k[1:]) for i, k in named.kinds.items()}
            if by_shape(other, up, float(np.ptp(body.pos @ up))) and (not ok or found(other) > found(rig)):
                other.how = "by where the bones are"
                rig, ok = other, True
                break
    fill_hips(rig)
    if not ok or not all(b in rig.of for b in ("Pelvis", *NEEDED)):
        refuse(rig, file)
    need_person(rig, float(np.ptp(body.pos @ upwards(rig))), file)
    return rig
