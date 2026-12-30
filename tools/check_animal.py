# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1",
#     "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1",
# ]
# ///
"""Checks how animals are made out of a model and NAME.animal.json, on an animal of boxes that it builds itself.

Run it with: uv run tools/check_animal.py
"""
import copy
import json
import pathlib
import sys
import tempfile

import numpy as np
from scipy.spatial.transform import Rotation

import creature_add
import creature_file
from figure_read import Refused
from pack import Gltf

# Name, the bone that it hangs on, place, and half the size of the box that it moves. It looks along x, in centimeters.
BONES = (
    ("root", None, (0, 0, 0), None),
    ("pelvis", "root", (-30, 50, 0), (12, 8, 9)),
    ("back", "pelvis", (0, 52, 0), (12, 8, 9)),
    ("breast", "back", (25, 52, 0), (12, 8, 9)),
    ("throat", "breast", (35, 60, 0), (6, 6, 5)),
    ("skull", "throat", (45, 70, 0), (10, 6, 5)),
    ("chin", "skull", (50, 63, 0), (5, 1, 3)),
    ("tail_1", "pelvis", (-42, 52, 0), (6, 2, 2)),
    ("tail_2", "tail_1", (-54, 52, 0), (6, 2, 2)),
    *((f"{end}_{part}_{side}", f"{end}_{up}_{side}" if up else trunk, (x + dx, y, z), (3, high, 3))
      for end, trunk, x, bend in (("arm", "breast", 25, -5), ("thigh", "pelvis", -30, 5))
      for side, z in (("l", -8), ("r", 8))
      for part, up, y, dx, high in (("a", "", 42, 0, 8), ("b", "a", 25, bend, 8), ("c", "b", 9, 0, 8), ("d", "c", 3, 2, 3))),
)
PLACES = {n: np.array(p, float) for n, _, p, _ in BONES}
CORNERS = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
FACES = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
LEG = lambda end, side: [f"{end}_{part}_{side}" for part in "abcd"]
TOLD = {
    "about": "animal of boxes", "front": "+x", "stands": "bind", "shoulder": 0.6, "hips": "pelvis", "spine": ["back"], "chest": "breast", "neck": ["throat"], "head": "skull", "jaw": "chin",
    "tail": ["tail_1", "tail_2"], "wings": None, "eyes": [52, 72, 0], "mouth": ["chin"],
    "legs": [{"end": e, "side": s, "bones": LEG(b, s[0]), "joints": LEG(b, s[0])[:3], "bend": way} for e, b, way in (("front", "arm", "back"), ("hind", "thigh", "ahead")) for s in ("left", "right")],
    "materials": {"coat": {"is": "hide"}, "collar": {"is": "thing"}},
    "clips": {"Take 001": {"does": "walk", "loops": True, "speed": 0.5}, "Take 002": {"does": "idle", "loops": True}, "Take 003": {"does": "nothing"}},
    "borrow": None, "gaits": ["trot"], "speeds": {"walk": 0.5, "trot": 1.5, "run": 3, "creep": 0.3}, "source": "made for a test", "license": "https://creativecommons.org/publicdomain/zero/1.0/",
}


def model(path, ahead=0, slides=False):
    """Writes the animal of boxes, with a walk in which each leg swings, a clip in which it stands, and one that is of no use, in which it
    also bends its chest down. `ahead` moves its front legs away from the chest, and with `slides` they stay where they are when it bends."""
    g = Gltf("tools/check_animal.py")
    names = [b[0] for b in BONES]
    places = {n: PLACES[n] + [ahead * n.startswith("arm"), 0, 0] for n in names}
    pos, nor, on, tris = [], [], [], []
    for i, (name, _, _, half) in enumerate(BONES):
        if half:
            tris.append(FACES + 8 * len(pos))
            pos.append(places[name] + CORNERS * half)
            nor.append(CORNERS / 3**0.5)
            on.append(np.full(8, i))
    pos, nor, on = (np.concatenate(x) for x in (pos, nor, on))
    joints = np.stack([on, on * 0, on * 0, on * 0], 1).astype(np.uint16)
    weights = np.tile([1.0, 0, 0, 0], (len(on), 1))
    shape = {"POSITION": g.floats(pos, "VEC3", {"min": pos.min(0).tolist(), "max": pos.max(0).tolist()}), "NORMAL": g.floats(nor, "VEC3"), "JOINTS_0": g.add(joints, "VEC4", 5123), "WEIGHTS_0": g.floats(weights, "VEC4")}
    tris = np.concatenate(tris).astype(np.uint32)
    collar = on[tris[:, 0]] == names.index("throat")
    parts = [{"attributes": shape, "indices": g.add(tris[mine].ravel(), "SCALAR", 5125), "material": k} for k, mine in enumerate((~collar, collar))]
    back = np.tile(np.eye(4), (len(names), 1, 1))
    back[:, :3, 3] = [-places[n] for n in names]
    beside = [places[n] - (places[up] if up else 0) for n, up, _, _ in BONES]
    g.g |= {
        # As exporters write it, which leave out that it is no metal.
        "materials": [{"name": "coat", "pbrMetallicRoughness": {"baseColorFactor": [0.4, 0.3, 0.2, 1]}}, {"name": "collar", "pbrMetallicRoughness": {"metallicFactor": 1.0, "roughnessFactor": 0.3}}],
        "meshes": [{"primitives": parts}],
        "skins": [{"joints": list(range(len(names))), "inverseBindMatrices": g.floats(back.transpose(0, 2, 1).reshape(-1, 16), "MAT4")}],
        "nodes": [{"name": n, "translation": beside[i].tolist(), "children": [k for k, b in enumerate(BONES) if b[1] == n]} for i, n in enumerate(names)] + [{"name": "skin", "mesh": 0, "skin": 0}],
        "scenes": [{"nodes": [0, len(names)]}], "scene": 0, "animations": [],
    }
    for n in g.g["nodes"]:
        if not n.get("children", [0]):
            del n["children"]
    times = np.linspace(0, 1, 31)
    at = g.floats(times[:, None], "SCALAR", {"min": [0.0], "max": [1.0]})
    for clip, much in (("Take 001", 0.35), ("Take 002", 0.0), ("Take 003", 0.1)):
        made = {"name": clip, "samplers": [], "channels": []}
        turns = {bone: much * np.sin(2 * np.pi * (times + late)) for bone, late in (("arm_a_l", 0.0), ("arm_a_r", 0.5), ("thigh_a_l", 0.5), ("thigh_a_r", 0.0))}
        if clip == "Take 003":
            turns["breast"] = -0.8 * np.sin(np.pi * times)
        for bone, swing in turns.items():
            made["samplers"].append({"input": at, "output": g.floats(Rotation.from_euler("z", swing[:, None]).as_quat(), "VEC4")})
            made["channels"].append({"sampler": len(made["samplers"]) - 1, "target": {"node": names.index(bone), "path": "rotation"}})
        if clip == "Take 003" and slides:
            back = Rotation.from_euler("z", -turns["breast"][:, None])
            for bone in ("arm_a_l", "arm_a_r"):
                made["samplers"] += [{"input": at, "output": g.floats(back.apply(places[bone] - places["breast"]), "VEC3")}]
                made["channels"].append({"sampler": len(made["samplers"]) - 1, "target": {"node": names.index(bone), "path": "translation"}})
        g.g["animations"].append(made)
    g.save_glb(path)


class Trial:
    """A game with the model in a folder of its own."""

    def __init__(self, folder):
        self.game, self.path = folder / "game", folder / "downloads/boxes.glb"
        self.game.mkdir()
        self.path.parent.mkdir()
        model(self.path)
        self.file = creature_file.path_beside(self.path)

    def says(self, told=None, **how):
        """What the answer to `ichor add character` has when the file says this."""
        if told is not None:
            self.file.write_text(json.dumps(told))
        try:
            return creature_add.add(self.path, self.game, "boxes", **how)
        except Refused as e:
            return e.answer(creature_add.EXAMPLE)

    def refuses(self, told, *words):
        """Checks that the file is refused for one reason, with these words in it."""
        a = self.says(told)
        assert not a["ok"], f"it was not refused, but should have named {words}"
        whys = [f["why"] for f in a["failed"]]
        assert len(whys) == 1 and all(w in json.dumps(a["failed"][0], ensure_ascii=False) for w in words), (words, a["failed"])


def but(*path, to):
    """The file with another value in one place."""
    told = copy.deepcopy(TOLD)
    at = told
    for k in path[:-1]:
        at = at[k]
    at[path[-1]] = to
    return told


def first_time(t):
    """A model without a file gets one with empty fields, and the answer has all that belongs there."""
    a = t.says()
    assert not a["ok"] and a["file"] == str(t.file)
    whys = [f["why"] for f in a["failed"]]
    blank = json.loads(t.file.read_text())
    assert list(blank) == list(creature_file.FIELDS)
    for f in creature_file.FIELDS:
        assert any(w.startswith(f) for w in whys), f"nothing is said about {f}"
    assert "thigh_a_l" in a["nodes"] and a["materials"] == ["coat", "collar"] and list(a["clips"]) == ["Take 001", "Take 002", "Take 003"]
    assert all(pathlib.Path(p).stat().st_size > 5000 for p in a["pictures"]) and len(a["pictures"]) == 2
    # What somebody has filled in stays.
    blank["about"] = "half done"
    t.says(blank)
    assert json.loads(t.file.read_text())["about"] == "half done"


def whole(t):
    """A complete file gives a figure that has all of it."""
    a = t.says(TOLD)
    assert a["ok"], a
    folder = t.game / "assets/figures/boxes"
    facts, g = (json.loads((folder / f).read_text()) for f in ("creature.json", "boxes.gltf"))
    names = [n["name"].split(" ")[1] for n in g["nodes"][: len(g["skins"][0]["joints"])]]
    named = lambda row: [names[i] for i in row]
    assert named([facts["hips"], facts["chest"], facts["head"], facts["jaw"]]) == ["pelvis", "breast", "skull", "chin"]
    assert named(facts["spine"]) == ["pelvis", "back", "breast"] and named(facts["neck"]) == ["throat"] and named(facts["tail"]) == TOLD["tail"]
    assert [(leg["front"], leg["ahead"], named(leg["bones"])) for leg in facts["legs"]] == [(x["end"] == "front", x["bend"] == "ahead", x["bones"]) for x in TOLD["legs"]]
    # The shoulders of the boxes are 60 cm high and get 0.6 m, so everything becomes a hundredth, and it looks along z.
    assert abs(facts["shoulder"] - 0.6) < 1e-6 and abs(facts["height"] - 0.76) < 0.001 and abs(facts["eye_height"] - 0.72) < 0.001
    assert facts["reach"] > 0.3 and facts["speeds"] == TOLD["speeds"] and not facts["wings"]
    clips = {c["name"]: c for c in facts["clips"]}
    assert list(clips) == ["walk", "idle", "trot"] == [x["name"] for x in g["animations"]]
    assert clips["walk"]["speed"] == 0.5 and clips["trot"]["speed"] > 0.5 and all(c["loops"] for c in clips.values())
    # Feet across from each other go together in this walk, and all of them stand when it stands.
    walk = clips["walk"]["contacts"]
    assert len(walk) == 4 and all(walk) and walk[0] == walk[3] and walk[0] != walk[1]
    assert clips["idle"]["contacts"] == [[[0.0, 1.0]]] * 4
    assert 0 < clips["walk"]["lead"] < 1
    # A trot is made with a lower body than a walk.
    assert abs(facts["hips_height"] - 0.5) < 0.001 and all(abs(clips[c]["eyes"] - 0.72) < 0.001 for c in ("idle", "walk")) and 0.68 < clips["trot"]["eyes"] < 0.715
    assert g["asset"]["extras"] == {"about": "animal of boxes", "source": "made for a test", "license": "CC0"}
    layers = {m["extras"]["layer"]: m["pbrMetallicRoughness"] for m in g["materials"]}
    assert layers["hide"]["metallicFactor"] == 0 and layers["thing"]["metallicFactor"] == 1
    assert "feet_slip" not in a or "walk" in a["feet_slip"][0]


def one_missing(t):
    """Each field that is empty or gone gives its own message, and only that."""
    for f in creature_file.FIELDS:
        gone = {k: v for k, v in TOLD.items() if k != f}
        t.refuses(gone, f, creature_file.FIELDS[f][:20])
        empty = [] if isinstance(TOLD[f], list) else {} if isinstance(TOLD[f], dict) else ""
        t.refuses(TOLD | {f: empty}, f)
    for f in creature_file.LEG:
        t.refuses(but("legs", 2, f, to=[] if f in ("bones", "joints") else ""), f"legs[2].{f} is empty")
    for f in ("does", "loops"):
        t.refuses(but("clips", "Take 002", f, to=""), f"clips.Take 002.{f} is empty")
    t.refuses(but("materials", "collar", "is", to=""), "materials.collar.is is empty", "nothing")
    for g in creature_file.GAITS:
        t.refuses(but("speeds", g, to=""), f"speeds.{g} is empty")
    # The feet tell how fast they go, which somebody can write down after a look at it.
    a = t.says(but("clips", "Take 001", to={"does": "walk", "loops": True}))
    assert len(a["failed"]) == 1 and "clips.Take 001.speed is empty" in a["failed"][0]["why"]
    assert 0.3 < float(a["failed"][0]["why"].split("about ")[1]) < 1.5


def wrong(t):
    """What can't be is refused with what can."""
    t.refuses(TOLD | {"colour": "brown"}, "colour is no field of this file")
    t.refuses(TOLD | {"front": "north"}, "front can't be", "+x")
    a = t.says(TOLD | {"front": "-x"})
    assert not a["ok"] and any("legs has the left front leg to the right of the other one" in f["why"] for f in a["failed"])
    t.refuses(TOLD | {"head": "skul"}, "no node of the model", "skull")
    t.refuses(TOLD | {"hips": None}, "hips can't be null")
    t.refuses(TOLD | {"shoulder": -1}, "needs a number above 0")
    t.refuses(TOLD | {"tail": ["tail_1", "skull"]}, "tail is no row")
    t.refuses(TOLD | {"legs": TOLD["legs"][:3]}, "Each needs one on the other side")
    t.refuses(but("legs", 0, "joints", to=["arm_a_l", "arm_c_l"]), "legs[0].joints needs three")
    t.refuses(but("legs", 0, "bend", to="ahead"), "the left front leg bend ahead", "to the other side")
    t.refuses(but("legs", 1, "side", to="up"), "legs[1].side can't be", "right")
    t.refuses(but("materials", "coat", "is", to="fur"), "materials.coat.is can't be", "hide")
    t.refuses(but("materials", "cape", to={"is": "thing"}), "materials.cape is no material of the model")
    t.refuses(but("clips", "Take 002", "does", to="stand"), "clips.Take 002.does can't be", "idle")
    t.refuses(but("clips", "Take 004", to={"does": "sit", "loops": False}), "clips.Take 004 is no clip of the model")
    t.refuses(but("clips", "Take 003", to={"does": "walk", "loops": True, "speed": 1}), "more than one walk")
    t.refuses(but("clips", "Take 003", to={"does": "other", "loops": False}), "clips.Take 003.name is empty")
    t.refuses(but("clips", "Take 001", "loops", to=False), "a walk goes on again and again")
    t.refuses(but("clips", "Take 002", "end", to=3), "goes from 0.0 to 3 s")
    t.refuses(TOLD | {"stands": {"clip": "Take 9", "at": 0}}, "stands names the clip")
    t.refuses(TOLD | {"license": "free"}, "license is", "which is not in the list of licenses", "own work")
    t.refuses(TOLD | {"gaits": ["gallop"]}, "gaits can't be", "trot")
    t.refuses(TOLD | {"borrow": {"sit": "unicorn"}}, "borrow names the unicorn", "there is no such animal")
    a = t.says(TOLD | {"about": "", "head": "", "front": "up"})
    assert len(a["failed"]) == 3, "all that is wrong is told at once"
    a = t.says(TOLD, height=1.2)
    assert not a["ok"] and "shoulder" in a["failed"][0]["why"]
    t.file.write_text("{")
    assert "is no JSON" in t.says()["failed"][0]["why"]


def other_ways(t):
    """Parts of a clip, a clip with a name of its own, and an animal that stands in a clip."""
    told = but("clips", "Take 001", to=[{"does": "walk", "loops": True, "speed": 0.5}, {"does": "other", "name": "stamp", "loops": False, "begin": 0.2, "end": 0.6}])
    told["stands"] = {"clip": "Take 002", "at": 0.5}
    a = t.says(told)
    assert a["ok"] and a["clips"]["stamp"]["seconds"] == 0.4
    # Bones of a model can begin at the tip of the tail.
    folder = t.game / "assets/figures/boxes"
    a = t.says(TOLD | {"hips": "back", "spine": None, "tail": ["pelvis", "tail_1", "tail_2"]})
    assert a["ok"], a
    facts, g = (json.loads((folder / f).read_text()) for f in ("creature.json", "boxes.gltf"))
    assert facts["hips"] == 0 and g["nodes"][0]["name"].endswith(" back")


def lent(t):
    """The paws of a borrower are turned as those of the other animal, also when its trunk has to be turned for its shoulders. That is not
    needed for shoulders that slide along the chest."""

    def apart(ahead, slides):
        """How far the hips and the paws of the borrower are turned from those of the lender."""
        model(t.path, slides=slides)
        assert t.says(but("clips", "Take 003", to={"does": "sniff", "loops": False}))["ok"]
        model(t.path, ahead=ahead)
        t.file.write_text(json.dumps(TOLD | {"borrow": {"sniff": "boxes"}}))
        assert creature_add.add(t.path, t.game, "borrower")["ok"]
        both = [creature_add.finder([t.game / "assets/figures"])(name) for name in ("boxes", "borrower")]
        turns = [next(m.at for m in c.clips if m.label == "sniff")[..., :3, :3] @ np.swapaxes(c.rest[:, :3, :3], -1, -2) for c in both]
        off = lambda bones: max(np.abs(turns[0][:, a] - turns[1][:, b]).max() for a, b in zip(*map(bones, both)))
        return off(lambda c: [c.hips]), off(lambda c: [leg.bones[-1] for leg in c.legs])

    trunk, paws = apart(15, False)
    assert trunk > 0.1 and paws < 0.02, (trunk, paws)
    trunk, paws = apart(0, True)
    assert trunk < 0.02 and paws < 0.02, (trunk, paws)


def main():
    for check in (first_time, whole, one_missing, wrong, other_ways, lent):
        with tempfile.TemporaryDirectory() as folder:
            check(Trial(pathlib.Path(folder)))
        print("ok", check.__name__, flush=True)


if __name__ == "__main__":
    sys.exit(main())
