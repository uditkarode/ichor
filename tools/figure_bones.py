"""The bones of people: what VRM 1.0 calls them, which of them a body has to have, and which bone of the standard skeleton each is.

The standard names are those of tools/people.py, such as "L Forearm" and "Spine1"."""

# What each bone that a body needs turns.
REQUIRED = {"hips": "the bone at the crotch that the trunk and both legs hang on", "spine": "the lowest bone of the trunk above the hips", "head": "the bone that turns the head, where the neck ends"}
for _s in ("left", "right"):
    REQUIRED |= {
        f"{_s}UpperLeg": f"the {_s} thigh, from the hip joint on", f"{_s}LowerLeg": f"the {_s} shin, from the knee on", f"{_s}Foot": f"the {_s} foot, from the ankle on",
        f"{_s}UpperArm": f"the {_s} upper arm, from the shoulder joint on", f"{_s}LowerArm": f"the {_s} forearm, from the elbow on", f"{_s}Hand": f"the {_s} hand, from the wrist on",
    }  # fmt: skip

STANDARD = {"hips": "Pelvis", "spine": "Spine", "chest": "Spine1", "upperChest": "Spine2", "neck": "Neck", "head": "Head", "jaw": "MJaw", "leftEye": "LEye", "rightEye": "REye"}
for _s, _l in (("L", "left"), ("R", "right")):
    STANDARD |= {f"{_l}{a}": f"{_s} {b}" for a, b in (("Shoulder", "Clavicle"), ("UpperArm", "UpperArm"), ("LowerArm", "Forearm"), ("Hand", "Hand"), ("UpperLeg", "Thigh"), ("LowerLeg", "Calf"), ("Foot", "Foot"), ("Toes", "Toe0"))}
    for _i, _f in enumerate(("Thumb", "Index", "Middle", "Ring", "Little")):
        for _k, _j in enumerate(("Metacarpal", "Proximal", "Distal") if _f == "Thumb" else ("Proximal", "Intermediate", "Distal")):
            STANDARD[f"{_l}{_f}{_j}"] = f"{_s} Finger{_i}{_k or ''}"
# The names of all joints of a finished figure by what they are: those of VRM 1.0, and ours for what VRM has none for.
ROLES = {"root": "Root"} | STANDARD | {
    "middleBrow": "MMiddleEyebrow", "upperLip": "MUpperLip", "lowerLip": "MBottomLip", "nose": "MNose", "tongue": "MTongue",
}  # fmt: skip
for _s, _l in (("L", "left"), ("R", "right")):
    ROLES |= {f"{_l}{a}": f"{_s}{b}" for a, b in (
        ("UpperLid", "EyeBlinkTop"), ("LowerLid", "EyeBlinkBottom"), ("InnerBrow", "InnerEyebrow"), ("OuterBrow", "OuterEyebrow"), ("Cheek", "Cheek"),
        ("Masseter", "Masseter"), ("UpperLip", "Upperlip"), ("LowerLip", "MouthBottom"), ("LipCorner", "MouthCorner"), ("Canine", "Caninus"))}  # fmt: skip
# Those that a body may have beside the ones that it needs.
MORE = [b for b in STANDARD if b not in REQUIRED]
TRUNK = ("spine", "chest", "upperChest")

# VRM 0 calls the three bones of a thumb by the names of those of the other fingers.
THUMBS_OF_VRM_0 = {f"{s}Thumb{a}": f"{s}Thumb{b}" for s in ("left", "right") for a, b in (("Proximal", "Metacarpal"), ("Intermediate", "Proximal"))}


class Rig:
    """The bones of a body. `at` has where each node is in the pose of the file, `of` the node of each standard bone that the body
    has, `spine` the nodes of its trunk between hips and neck from below, and `follows` the standard bone that a further node
    moves with where the tree of nodes is not what says it, or None for what is no part of the body."""

    def __init__(self, names, parents, at, bones, follows=None, aims=None):
        self.names, self.parents, self.at = names, parents, at
        self.of = {STANDARD[b]: n for b, n in bones.items()}
        self.spine = [bones[b] for b in TRUNK if b in bones]
        self.follows = {n: STANDARD[b] if b else None for n, b in (follows or {}).items()}
        self.aims = aims or {}
        self.bone_of = {n: b for b, n in self.of.items()}

    def above(self, i):
        """The nodes that this one hangs on, the nearest first."""
        out = []
        while (i := self.parents[i]) is not None:
            out.append(i)
        return out

    def below(self, i):
        """This node and all that hang on it."""
        return [n for n in range(len(self.names)) if n == i or i in self.above(n)]

    def holder(self, node):
        """The standard bone that a node moves with: what is said about it, or the nearest bone that it hangs on. None for what is no
        part of the body, and an empty text when nothing says it."""
        for i in (node, *self.above(node)):
            if i in self.follows:
                return self.follows[i]
            if i in self.bone_of:
                return self.bone_of[i]
            if i in self.aims:
                # What always points at an elbow turns as the upper arm does.
                target = next((self.bone_of[n] for n in self.above(self.aims[i]) if n in self.bone_of), None)
                if target:
                    return target
        return ""
