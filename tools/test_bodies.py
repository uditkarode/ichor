# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1", "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1", "gpytoolbox==0.3.8",
# ]
# [tool.uv]
# # gpytoolbox 0.3.8 asks for older ones, and remeshes to the same points with these.
# override-dependencies = ["numpy==2.5.5", "scipy==1.18.1"]
# ///
"""Tests what `ichor add character`, `ichor check body` and `ichor add clip` take and refuse, with a small body made here.

Run it with: uv run tools/test_bodies.py [NAME OF A TEST ...]
"""
import argparse
import copy
import io
import json
import pathlib
import re
import shutil
import struct
import subprocess
import tempfile
import types
import unittest
from unittest import mock

import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation

import add_character
import add_clip
import bvh
import check_body
import figure_motion as motion
import figure_read
import figure_told
import figure_solid
import clip_says
import licenses
import moves
from figure_bones import MORE, REQUIRED
from figure_fit import unit
from figure_read import Refused

# Each bone with the one that it hangs on and where its joint is, for someone who is 1.7 m high and stands in a T-pose.
JOINTS = {"hips": ("", (0, 0.92, 0)), "spine": ("hips", (0, 1.02, 0)), "chest": ("spine", (0, 1.16, -0.01)), "upperChest": ("chest", (0, 1.28, -0.02)), "neck": ("upperChest", (0, 1.44, -0.02)), "head": ("neck", (0, 1.53, 0))}
for _s, _x in (("left", 1), ("right", -1)):
    JOINTS |= {
        f"{_s}Eye": ("head", (_x * 0.032, 1.6, 0.075)), f"{_s}Shoulder": ("upperChest", (_x * 0.03, 1.4, -0.01)), f"{_s}UpperArm": (f"{_s}Shoulder", (_x * 0.17, 1.4, -0.02)),
        f"{_s}LowerArm": (f"{_s}UpperArm", (_x * 0.43, 1.4, -0.02)), f"{_s}Hand": (f"{_s}LowerArm", (_x * 0.67, 1.4, -0.02)),
        f"{_s}UpperLeg": ("hips", (_x * 0.09, 0.9, 0)), f"{_s}LowerLeg": (f"{_s}UpperLeg", (_x * 0.09, 0.49, 0.01)), f"{_s}Foot": (f"{_s}LowerLeg", (_x * 0.09, 0.08, -0.02)), f"{_s}Toes": (f"{_s}Foot", (_x * 0.09, 0.02, 0.11)),
    }  # fmt: skip
    for _k, _f in enumerate(("Index", "Middle", "Ring", "Little")):
        for _i, _j in enumerate(("Proximal", "Intermediate", "Distal")):
            JOINTS[f"{_s}{_f}{_j}"] = (f"{_s}Hand" if _i == 0 else f"{_s}{_f}{('Proximal', 'Intermediate')[_i - 1]}", (_x * (0.76 + 0.03 * _i), 1.4, 0.015 - 0.02 * _k))
    for _i, _j in enumerate(("Metacarpal", "Proximal", "Distal")):
        JOINTS[f"{_s}Thumb{_j}"] = (f"{_s}Hand" if _i == 0 else f"{_s}Thumb{('Metacarpal', 'Proximal')[_i - 1]}", (_x * (0.70 + 0.022 * _i), 1.395, 0.02 + 0.022 * _i))
# For each part of the body its bone, its material, and the two corners of a box.
BOXES = [("hips", "trousers", (-0.15, 0.86, -0.1), (0.15, 1.02, 0.1)), ("spine", "shirt", (-0.14, 1.02, -0.1), (0.14, 1.16, 0.1)), ("chest", "shirt", (-0.15, 1.16, -0.11), (0.15, 1.28, 0.11)), ("upperChest", "shirt", (-0.16, 1.28, -0.11), (0.16, 1.44, 0.1)), ("neck", "skin", (-0.05, 1.44, -0.06), (0.05, 1.53, 0.05)), ("head", "skin", (-0.08, 1.5, -0.1), (0.08, 1.7, 0.09))]
for _s, _x in (("left", 1), ("right", -1)):
    BOXES += [
        (b, m, (min(_x * x0, _x * x1), y0, z0), (max(_x * x0, _x * x1), y1, z1)) for b, m, (x0, y0, z0), (x1, y1, z1) in (
            (f"{_s}Eye", "eyes", (0.02, 1.588, 0.07), (0.044, 1.612, 0.094)), (f"{_s}UpperArm", "shirt", (0.16, 1.35, -0.07), (0.43, 1.45, 0.03)), (f"{_s}LowerArm", "skin", (0.43, 1.36, -0.06), (0.67, 1.44, 0.02)),
            (f"{_s}Hand", "skin", (0.67, 1.385, -0.07), (0.76, 1.415, 0.03)), (f"{_s}UpperLeg", "trousers", (0.02, 0.49, -0.07), (0.16, 0.9, 0.08)), (f"{_s}LowerLeg", "trousers", (0.04, 0.08, -0.06), (0.14, 0.49, 0.06)),
            (f"{_s}Foot", "shoes", (0.045, 0, -0.07), (0.135, 0.08, 0.11)), (f"{_s}Toes", "shoes", (0.045, 0, 0.11), (0.135, 0.05, 0.19)))]  # fmt: skip
SAID = {
    "bones": {b: f"Bone.{b}" for b in JOINTS}, "person": "man", "about": "a man out of boxes", "source": "tools/test_bodies.py", "license": "CC0",
    "materials": {"skin": {"is": "skin"}, "eyes": {"is": "eyes"}, "shirt": {"is": "cloth", "fabric": "jersey", "threads": "hang"}, "trousers": {"is": "cloth", "fabric": "denim", "threads": "hang"}, "shoes": {"is": "cloth", "fabric": "leather", "threads": "hang"}},
    "face": {"blinkLeft": "shut", "blinkRight": "shut", "aa": None, "mouthSmileLeft": None, "mouthSmileRight": None},
}  # fmt: skip


class Body:
    """A model as a GLB file, whose parts can be changed before it is written."""

    def __init__(self, name=lambda b: f"Bone.{b}"):
        self.data, self.g = bytearray(), {"asset": {"version": "2.0"}, "accessors": [], "bufferViews": [], "materials": [{"name": m, "pbrMetallicRoughness": {"roughnessFactor": 0.8, "metallicFactor": 0}} for m in ("skin", "eyes", "shirt", "trousers", "shoes")]}
        self.order = list(JOINTS)
        self.at = {b: np.array(p, float) for b, (_, p) in JOINTS.items()}
        nodes = []
        for b, (up, _) in JOINTS.items():
            kids = [self.order.index(c) for c, (p, _) in JOINTS.items() if p == b]
            nodes.append({"name": name(b), "translation": (self.at[b] - (self.at[up] if up else 0)).tolist()} | ({"children": kids} if kids else {}))
        self.g["nodes"] = [*nodes, {"name": "body", "mesh": 0, "skin": 0}]
        inverse = np.tile(np.eye(4), (len(self.order), 1, 1))
        inverse[:, :3, 3] = -np.array(list(self.at.values()))
        self.g["skins"] = [{"joints": list(range(len(self.order))), "inverseBindMatrices": self.numbers(inverse.transpose(0, 2, 1).reshape(-1, 16), "MAT4")}]
        self.g["meshes"] = [{"primitives": [self.boxes([x for x in BOXES if x[1] == m["name"]], k) for k, m in enumerate(self.g["materials"])], "extras": {"targetNames": ["shut"]}}]
        self.g["scenes"], self.g["scene"] = [{"nodes": [0, len(nodes)]}], 0

    def numbers(self, a, kind, component=5126, **more):
        a = np.ascontiguousarray(a, {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[component])
        self.data += bytes(-len(self.data) % 4)
        self.g["bufferViews"].append({"buffer": 0, "byteOffset": len(self.data), "byteLength": a.nbytes})
        self.data += a.tobytes()
        self.g["accessors"].append({"bufferView": len(self.g["bufferViews"]) - 1, "componentType": component, "count": len(a), "type": kind} | more)
        return len(self.g["accessors"]) - 1

    def boxes(self, boxes, material):
        pos, tris, joints, uv = [], [], [], []
        for bone, _, lo, hi in boxes:
            lo, hi = np.array(lo, float), np.array(hi, float)
            for axis in range(3):
                for side in (0, 1):
                    a, b = [k for k in range(3) if k != axis]
                    corner = np.tile(lo, (4, 1))
                    corner[:, axis] = (lo, hi)[side][axis]
                    corner[[1, 2], a], corner[[2, 3], b] = hi[a], hi[b]
                    turned = (np.cross(np.eye(3)[a], np.eye(3)[b])[axis] > 0) == (side == 1)
                    first = len(pos) * 4
                    pos.append(corner)
                    uv.append([[0, 0], [1, 0], [1, 1], [0, 1]])
                    tris += [[first, first + 1, first + 2], [first, first + 2, first + 3]] if turned else [[first, first + 2, first + 1], [first, first + 3, first + 2]]
                    joints += [[self.order.index(bone), 0, 0, 0]] * 4
        pos = np.concatenate(pos)
        out = {"attributes": {"POSITION": self.numbers(pos, "VEC3", min=pos.min(0).tolist(), max=pos.max(0).tolist()), "TEXCOORD_0": self.numbers(np.concatenate(uv), "VEC2"),
            "JOINTS_0": self.numbers(joints, "VEC4", 5123), "WEIGHTS_0": self.numbers(np.tile([1, 0, 0, 0], (len(pos), 1)), "VEC4")}, "indices": self.numbers(np.array(tris).ravel(), "SCALAR", 5125), "material": material}  # fmt: skip
        # The front of the head goes down around the eyes.
        down = np.zeros_like(pos)
        if material == 0:
            down[(pos[:, 1] > 1.6) & (pos[:, 2] > 0.08), 1] = -0.01
        return out | {"targets": [{"POSITION": self.numbers(down, "VEC3")}]}

    def node(self, name):
        return next(n for n in self.g["nodes"] if n["name"] == name)

    def texture(self, color, coordinates=0, **more):
        """A small picture of one color, as a material names it."""
        out = io.BytesIO()
        Image.new("RGB", (4, 4), color).save(out, "PNG")
        self.data += bytes(-len(self.data) % 4)
        self.g["bufferViews"].append({"buffer": 0, "byteOffset": len(self.data), "byteLength": len(out.getvalue())})
        self.data += out.getvalue()
        self.g.setdefault("images", []).append({"bufferView": len(self.g["bufferViews"]) - 1, "mimeType": "image/png"})
        self.g.setdefault("textures", []).append({"source": len(self.g["images"]) - 1})
        return {"index": len(self.g["textures"]) - 1, "texCoord": coordinates} | more

    def clip(self, name, moves, seconds=1.0, extras=None):
        """Adds a clip that turns bones or moves the hips. `moves` has a function of the share of the time for each."""
        times = np.linspace(0, seconds, 31)
        at, samplers, channels = self.numbers(times, "SCALAR", min=[0.0], max=[seconds]), [], []
        for (bone, path), f in moves.items():
            samplers.append({"input": at, "output": self.numbers(np.array([f(t / seconds) for t in times]), "VEC4" if path == "rotation" else "VEC3")})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": self.order.index(bone), "path": path}})
        self.g.setdefault("animations", []).append({"name": name, "samplers": samplers, "channels": channels} | ({"extras": extras} if extras else {}))

    def turned(self):
        """Lets the body look along -z, as those of VRM 0 do."""
        self.g["nodes"].append({"name": "turned", "rotation": [0, 1, 0, 0], "children": self.g["scenes"][0]["nodes"]})
        self.g["scenes"] = [{"nodes": [len(self.g["nodes"]) - 1]}]

    def write(self, path, said=None):
        text = json.dumps(self.g | {"buffers": [{"byteLength": len(self.data) + -len(self.data) % 4}]}).encode()
        text += b" " * (-len(text) % 4)
        data = bytes(self.data) + bytes(-len(self.data) % 4)
        path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(data)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(data), b"BIN\0") + data)
        if said is not None:
            path.with_name(f"{path.stem}.body.json").write_text(json.dumps(said))
        return path


def without(said, *way):
    """What is said, without one field."""
    out = copy.deepcopy(said)
    here = out
    for k in way[:-1]:
        here = here[k]
    del here[way[-1]]
    return out


class Case(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.folder = pathlib.Path(self.scratch.name)
        self.game = self.folder / "game"
        self.game.mkdir()

    def tearDown(self):
        self.scratch.cleanup()

    def refused(self, call, *words, count=1):
        """Whether a call is refused with so many messages, of which the first has all of these words. Returns the answer."""
        with self.assertRaises(Refused) as caught:
            call()
        answer = caught.exception.answer("")
        self.assertEqual(len(answer["failed"]), count, answer["failed"])
        for w in words:
            self.assertIn(w, answer["failed"][0]["why"])
        return answer

    def check(self, body=None, said=SAID, name="man.glb", **how):
        path = (body or Body()).write(self.folder / name, said)
        return check_body.check(path, **how)

    def add(self, path, name="man", **how):
        args = {"source": str(path), "game": str(self.game), "name": name, "height": None, "moves": ""} | how
        return add_character.add(argparse.Namespace(**args))

    def figure(self, name="man"):
        folder = self.game / "assets/figures" / name
        g = json.loads((folder / f"{name}.gltf").read_text())
        x = g["accessors"][g["skins"][0]["inverseBindMatrices"]]
        raw = np.frombuffer((folder / f"{name}.bin").read_bytes(), np.float32, x["count"] * 16, g["bufferViews"][x["bufferView"]]["byteOffset"])
        at = np.linalg.inv(raw.reshape(-1, 4, 4).transpose(0, 2, 1))[:, :3, 3]
        return g, {g["nodes"][j]["name"]: at[k] for k, j in enumerate(g["skins"][0]["joints"])}


class Bodies(Case):
    def test_a_complete_body_passes(self):
        out = self.check()
        self.assertTrue(out["ok"])
        self.assertEqual(out["lacks"][:1], ["blend shapes for mouthSmileLeft and mouthSmileRight, so it never smiles"])
        self.assertEqual(out["height"], 1.7)

    def test_each_missing_bone_has_its_own_message(self):
        for b in REQUIRED:
            answer = self.refused(lambda b=b: self.check(said=without(SAID, "bones", b)), f"bones.{b} is not said")
            self.assertIn(f"Bone.{b}", answer["nodes"])

    def test_other_bones_may_be_missing(self):
        said = SAID | {"bones": {b: n for b, n in SAID["bones"].items() if b in REQUIRED}, "follows": {}}
        out = self.check(said=said)
        self.assertEqual(out["moves_with"]["head"], ["Bone.leftEye", "Bone.rightEye"])
        self.assertIn("neck", " ".join(out["lacks"]))

    def test_each_missing_field_has_its_own_message(self):
        for way, words in (("person",), "person is not said"), (("source",), "source is not said"), (("license",), "license is not said"), (("materials", "shirt"), 'materials["shirt"].is is not said'), (("materials", "shirt", "fabric"), 'materials["shirt"].fabric is not said'), (("materials", "shirt", "threads"), 'materials["shirt"].threads is not said'), (("face", "aa"), "face.aa is not said"):
            self.refused(lambda way=way: self.check(said=without(SAID, *way)), words)

    def test_wrong_words_are_refused(self):
        said = copy.deepcopy(SAID)
        said["bones"]["leftHand"] = "Bone.leftHnad"
        answer = self.refused(lambda: self.check(said=said), 'bones.leftHand is "Bone.leftHnad"', "no node of that name")
        self.assertIn("Bone.leftHand", answer["failed"][0]["valid"])
        self.refused(lambda: self.check(said=SAID | {"bones": SAID["bones"] | {"leftWrist": "Bone.leftHand"}}), '"leftWrist", which is no bone of VRM 1.0')
        self.refused(lambda: self.check(said=SAID | {"bones": SAID["bones"] | {"rightHand": "Bone.leftHand"}}), "can't be leftHand and rightHand at once")
        self.assertIn("woman", self.refused(lambda: self.check(said=SAID | {"person": "boy"}), 'person is "boy"')["failed"][0]["valid"])
        self.refused(lambda: self.check(said=SAID | {"hight": 2}), 'no field "hight"')
        for entry, words in (({"is": "flesh"}, 'is "flesh"'), ({"is": "cloth", "fabric": "tin"}, 'fabric is "tin"'), ({"is": "skin", "fabric": "wool"}, "has a fabric"), ({"is": "skin", "color": "red"}, 'no field "color"'), ({"is": "skin", "runs": "u"}, "has runs"), ({"is": "lashes", "runs": "u"}, "has runs"), ({"is": "hair", "runs": "up"}, 'runs is "up"'), ({"is": ["skin"]}, 'is ["skin"]')):
            self.refused(lambda e=entry: self.check(said=SAID | {"materials": SAID["materials"] | {"skin": e}}), words)
        self.refused(lambda: self.check(said=SAID | {"materials": SAID["materials"] | {"hair": {"is": "hair"}}}), 'materials has "hair"')
        wool = {"is": "cloth", "fabric": "wool"}
        for entry, words in (
            (wool | {"threads": "up"}, 'threads is "up"'), (wool | {"threads": "flat", "bolt": [1, 1]}, "threads and bolt"), (wool | {"bolt": [1]}, "bolt is [1]"), (wool | {"bolt": [1, 0]}, "bolt is [1, 0]"),
            (wool | {"bolt": [1, 1, True]}, "bolt is [1, 1, true]"), (wool | {"bolt": 2}, "bolt is 2"), (wool | {"bolt": [10**400, 1]}, "bolt is [1000"), (wool | {"bolt": [1, 1e-30]}, "bolt is [1, 1e-30]"), (wool | {"bolt": [1, 1, float("nan")]}, "bolt is [1, 1, NaN]"), ({"is": "skin", "threads": "hang"}, "has threads, and only cloth"), ({"is": "cloth", "fabric": "none", "bolt": [1, 1]}, "has bolt, and only cloth"),
        ):  # fmt: skip
            self.refused(lambda e=entry: self.check(said=SAID | {"materials": SAID["materials"] | {"shirt": e}}), words)
        self.refused(lambda: self.check(said=SAID | {"face": SAID["face"] | {"aa": "open"}}), 'face.aa is "open"', "no blend shape")

    def test_glass_that_the_engine_refuses_is_refused(self):
        def body(through, **more):
            b = Body()
            made = b.g["materials"][1]
            made |= {"extensions": {"KHR_materials_transmission": through}} | more
            made["pbrMetallicRoughness"] = {"roughnessFactor": 0, "metallicFactor": 0} | more.get("pbrMetallicRoughness", {})
            return b
        whole = {"transmissionFactor": 1}
        for b, words in (
            (body({"transmissionFactor": 0.4}), "lets 40% of the light through"), (body(whole | {"transmissionTexture": {"index": 0}}), "as a picture says"), (body(whole, pbrMetallicRoughness={"metallicFactor": 0.5}), "where it is no metal"),
            (body(whole, emissiveFactor=[0, 0.2, 0]), "is glass and gives off light"), (body(whole, alphaMode="MASK"), "is glass with holes"),
        ):  # fmt: skip
            self.refused(lambda b=b: self.check(b, SAID), 'the material "eyes"', words)
        for b in (body(whole), body(whole, pbrMetallicRoughness={"metallicFactor": 1}), body({"transmissionFactor": 0}, emissiveFactor=[1, 1, 1])):
            self.assertTrue(self.check(b, SAID)["ok"])

    def test_a_new_file_gets_all_that_is_missing(self):
        path = Body().write(self.folder / "man.glb")
        answer = self.refused(lambda: self.add(path), "bones.hips is not said", count=15 + 3 + 5 + 5)
        beside = self.folder / "man.body.json"
        self.assertEqual(answer["file"], str(beside))
        made = json.loads(beside.read_text())
        self.assertEqual(set(made["bones"]), set(REQUIRED))
        self.assertEqual(made["materials"], {m: {"is": ""} for m in SAID["materials"]})
        self.assertEqual((made["person"], made["source"], made["license"]), ("", "", ""))
        # An empty field is one that is missing, and a file that is there stays as it is.
        beside.write_text(json.dumps(made | {"person": "man"}))
        self.refused(lambda: self.add(path), "bones.hips is not said", count=14 + 3 + 5 + 5)
        self.assertEqual(json.loads(beside.read_text()), made | {"person": "man"})
        made |= {"bones": {b: f"Bone.{b}" for b in REQUIRED}, "materials": SAID["materials"], "face": dict.fromkeys(made["face"]), "person": "man", "source": "here", "license": "CC0"}
        beside.write_text(json.dumps(made))
        self.assertTrue(self.add(path)["ok"])

    def test_the_checker_writes_nothing(self):
        self.refused(lambda: self.check(said=None), count=28)
        self.assertEqual([p.name for p in self.folder.iterdir() if p.is_file()], ["man.glb"])

    def test_exact_names_in_the_model_say_it(self):
        body = Body(name=lambda b: b)
        for m in body.g["materials"]:
            m["extras"] = SAID["materials"][m["name"]]
        body.g["asset"]["extras"] = {"source": "here", "license": "CC0"}
        body.g["meshes"][0]["extras"]["targetNames"] = ["blinkLeft"]
        out = self.check(body, {"person": "man", "face": without(SAID, "face", "blinkLeft")["face"] | {"blinkRight": None}})
        self.assertEqual((out["bones"]["leftHand"], out["face"], out["source"]), ("leftHand", {"blinkLeft": ["blinkLeft"]}, "here"))

    def test_other_files_are_refused(self):
        for name, words in (("man.fbx", "export it as glTF"), ("man.obj", "export it as glTF"), ("man.zip", "Unpack it first")):
            (self.folder / name).write_bytes(b"x")
            self.refused(lambda n=name: self.add(self.folder / n), words)
        self.assertEqual(self.refused(lambda: self.add(Body().write(self.folder / "man.glb", SAID).parent), "is a folder")["failed"][0]["valid"], [str(self.folder / "man.glb")])
        (self.folder / "bad.glb").write_bytes(b"glTF" + bytes(20))
        self.refused(lambda: self.add(self.folder / "bad.glb"), "is damaged")
        self.refused(lambda: self.add(self.folder / "man.glb", name=""), "name= is missing")

    def test_a_damaged_model_is_refused(self):
        for way, x in ((("meshes", 0), []), (("skins", 0, "joints", 3), 999), (("nodes", 2), 7), (("nodes", 0, "translation", 0), None), (("materials", 1, "pbrMetallicRoughness"), {"baseColorFactor": [1, 1]}), (("accessors", 3, "count"), 0), (("asset",), 2.5)):
            body = Body()
            here = body.g
            for k in way[:-1]:
                here = here[k]
            here[way[-1]] = x
            self.refused(lambda b=body: self.check(b), "man.glb is damaged")

    def test_a_bone_without_size_is_refused(self):
        body = Body()
        body.g["nodes"][body.order.index("leftHand")]["scale"] = [0, 1, 1]
        self.refused(lambda: self.check(body), '"Bone.leftHand" has the size 0')

    def test_the_pose_is_checked(self):
        body = Body()
        body.node("Bone.leftUpperArm")["rotation"] = Rotation.from_euler("z", -45, degrees=True).as_quat().tolist()
        self.refused(lambda: self.check(body), "not in a T-pose", "leftUpperArm is 45 degrees off")
        body = Body()
        body.turned()
        self.refused(lambda: self.check(body), "is not at +x")
        body = Body()
        body.g["nodes"].append({"name": "lies", "rotation": Rotation.from_euler("x", 90, degrees=True).as_quat().tolist(), "children": body.g["scenes"][0]["nodes"]})
        body.g["scenes"] = [{"nodes": [len(body.g["nodes"]) - 1]}]
        self.refused(lambda: self.check(body), "does not stand upright")

    def test_the_size_is_checked(self):
        body = Body()
        body.g["nodes"].append({"name": "large", "scale": [100, 100, 100], "children": body.g["scenes"][0]["nodes"]})
        body.g["scenes"] = [{"nodes": [len(body.g["nodes"]) - 1]}]
        self.refused(lambda: self.check(body), "is 170 m high", "height=")
        self.assertEqual(self.check(body, height=1.8)["height"], 1.8)

    def test_corners_without_a_bone_are_refused(self):
        body = Body()
        bare = body.numbers(np.zeros((body.g["accessors"][body.g["meshes"][0]["primitives"][1]["attributes"]["POSITION"]]["count"], 4)), "VEC4")
        body.g["meshes"][0]["primitives"][1]["attributes"]["WEIGHTS_0"] = bare
        self.refused(lambda: self.check(body), "hang on no bone")

    def test_what_hangs_on_no_bone_has_to_be_said(self):
        body = Body()
        body.g["meshes"].append({"primitives": [body.boxes([("hips", "shirt", (0.3, 1, 0), (0.4, 1.1, 0.1))], 2)]})
        for x in body.g["meshes"][1]["primitives"]:
            del x["attributes"]["JOINTS_0"], x["attributes"]["WEIGHTS_0"]
        body.g["nodes"].append({"name": "bag", "mesh": 1})
        body.g["scenes"][0]["nodes"].append(len(body.g["nodes"]) - 1)
        self.refused(lambda: self.check(body), 'follows["bag"] is not said')
        self.assertEqual(self.check(body, SAID | {"follows": {"bag": "leftHand"}})["moves_with"], {"leftHand": ["bag"]})
        self.assertEqual(self.check(body, SAID | {"follows": {"bag": None}})["moves_with"], {})
        self.refused(lambda: self.check(body, SAID | {"follows": {"bag": "leftHnad"}}), "none of the bones of this body")

    def test_joints_go_where_the_file_has_them(self):
        out = self.add(Body().write(self.folder / "man.glb", SAID))
        g, at = self.figure()
        middle = (JOINTS["leftUpperLeg"][1][0] + JOINTS["rightUpperLeg"][1][0]) / 2
        for b, name in {**{b: n for b, n in g["skins"][0]["extras"]["bones"].items() if b in JOINTS and b not in ("hips", "leftToes", "rightToes")}}.items():
            np.testing.assert_allclose(at[name], np.array(JOINTS[b][1]) - [middle, 0, 0], atol=1e-4, err_msg=b)
        says = g["skins"][0]["extras"]
        self.assertEqual((says["person"], says["height"], len(says["bones"])), ("man", 1.7, 81))
        self.assertAlmostEqual(says["eyes"], 1.6, delta=0.03)
        self.assertEqual(g["asset"]["extras"], {"about": "a man out of boxes", "source": "tools/test_bodies.py", "license": "CC0"})
        self.assertEqual([m["extras"]["layer"] for m in g["materials"]], ["skin", "eyes", "cloth", "cloth", "cloth"])
        self.assertEqual([m["extras"].get("fabric") for m in g["materials"]], [None, None, "jersey", "denim", "leather"])
        self.assertEqual([m["extras"].get("threads") for m in g["materials"]], [None, None, "hang", "hang", "hang"])
        self.assertEqual(out["face_moves"], ["eyes", "lids"])
        self.assertTrue((self.game / "out/man.png").exists())

    def test_stated_joints_stay_where_they_are(self):
        # A spine right above the legs, a chest without an upper chest, and shoulders at the breastbone.
        moved = {"spine": ("hips", (0, 0.905, 0)), "chest": ("spine", (0, 1.24, -0.01)), "upperChest": ("chest", (0, 1.28, -0.02)), "leftShoulder": ("upperChest", (0.1, 1.3, 0.02)), "rightShoulder": ("upperChest", (-0.1, 1.3, 0.02))}
        with mock.patch.dict(JOINTS, moved):
            path = Body().write(self.folder / "man.glb", SAID | {"bones": SAID["bones"] | {"upperChest": None}})
        out = self.add(path)
        at = self.figure()[1]
        bones = self.figure()[0]["skins"][0]["extras"]["bones"]
        for b in ("spine", "chest", "leftShoulder", "rightShoulder"):
            np.testing.assert_allclose(at[bones[b]], moved[b][1], atol=1e-4, err_msg=b)
        # What the body lacks is between its neighbors.
        self.assertTrue(1.24 < at[bones["upperChest"]][1] < 1.44)
        self.assertEqual([n.split()[0] for n in out["notes"]], ["leftShoulder", "rightShoulder"])
        self.assertIn("From 35 on it is taken to be at rest there", out["notes"][0])

    def test_joints_with_which_nobody_can_bend_are_refused(self):
        for moved, words in (
            ({"chest": ("spine", (0, 1.0, 0))}, ('chest ("Bone.chest") is no higher than spine ("Bone.spine")', "say null for a chest")),
            ({"spine": ("hips", (0, 0.88, 0))}, ('spine ("Bone.spine") is no higher than the middle of both upper legs',)),
            ({"leftShoulder": ("upperChest", (0.17, 1.4, -0.02))}, ('leftShoulder ("Bone.leftShoulder") is no farther in than leftUpperArm', '"leftShoulder": null')),
            ({"rightShoulder": ("upperChest", (-0.16, 1.45, -0.02))}, ('rightShoulder ("Bone.rightShoulder") is only 3% of the way between both arms farther in than rightUpperArm', "from 5% on")),
        ):  # fmt: skip
            with mock.patch.dict(JOINTS, moved):
                body = Body()
            self.refused(lambda: self.check(body), *words)
        # A shoulder that nobody states is made.
        with mock.patch.dict(JOINTS, {"leftShoulder": ("upperChest", (0.17, 1.4, -0.02))}):
            body = Body()
        self.assertTrue(self.check(body, SAID | {"bones": SAID["bones"] | {"leftShoulder": None}})["ok"])

    def test_a_shoulder_that_is_made_is_told(self):
        line = lambda s: f"{s}Shoulder, so it is put at 35% of the way from the middle between both arms to {s}UpperArm, and 1% of the height of the body above that. It does not rise with the arm"
        for gone in ([], ["right"], ["left", "right"]):
            lacks = self.check(said=SAID | {"bones": SAID["bones"] | {f"{s}Shoulder": None for s in gone}})["lacks"]
            self.assertEqual([x for x in lacks if "Shoulder" in x], [line(s) for s in gone])
        self.add(self.folder / "man.glb")
        at, high = self.figure()[1], 1.78
        np.testing.assert_allclose(at["L Clavicle"], [0.35 * 0.17, 1.4 + 0.01 * high, -0.02], atol=2e-3)
        lacks = self.check(said=SAID | {"bones": SAID["bones"] | {"rightToes": None}})["lacks"]
        self.assertIn("rightToes, so its feet bend where those of most people do", lacks)

    def test_the_fabrics_have_to_be_there(self):
        self.assertIn("denim", figure_told.fabrics())
        path = self.folder / "fabrics.blood"
        for text in ("pub const OTHERS: [str; 1] = [\"wool\"]", "FABRICS: [str; 1] = [\"\"]"):
            path.write_text(text)
            self.refused(lambda: figure_told.fabrics(path), "fabrics.blood has no names of fabrics")

    def test_a_hand_with_few_knuckles_says_where_it_points(self):
        for bones, points in (([], "the farthest of what moves with it"), (["leftIndexProximal"], "leftIndexProximal")):
            gone = {f"left{f}Proximal": None for f in ("Index", "Middle", "Ring", "Little") if f"left{f}Proximal" not in bones}
            lacks = self.check(said=SAID | {"bones": SAID["bones"] | gone})["lacks"]
            self.assertEqual([x for x in lacks if "hand is turned" in x], [f"two or more of leftIndexProximal, leftMiddleProximal, leftRingProximal, leftLittleProximal, so the left hand is turned as its forearm is and points to {points}, or straight on where that is over 45 degrees aside"])

    def test_labels_need_texture_coordinates(self):
        Image.new("RGB", (8, 8), (255, 0, 0)).save(self.folder / "what.png")
        (self.folder / "what.json").write_text(json.dumps({"#ff0000": {"is": "skin"}}))
        body = Body()
        del body.g["meshes"][0]["primitives"][2]["attributes"]["TEXCOORD_0"]
        self.refused(lambda: self.check(body, SAID | {"materials": SAID["materials"] | {"shirt": {"labels": "what.png"}}}), 'the mesh "body" has no texture coordinates', "what.png")
        self.assertTrue(self.check(body)["ok"])

    def test_cloth_can_say_how_many_meters_it_is(self):
        self.add(Body().write(self.folder / "man.glb", SAID | {"materials": SAID["materials"] | {"shirt": {"is": "cloth", "fabric": "wool", "bolt": [1.5, 0.75, 90]}}}))
        made = next(m for m in self.figure()[0]["materials"] if m["name"].startswith("man_cloth_2"))
        self.assertEqual(made["extras"], {"layer": "cloth", "gloss": made["extras"]["gloss"], "fabric": "wool", "bolt": [1.5, 0.75, 90]})

    def test_cloth_without_threads_says_so(self):
        out = self.add(Body().write(self.folder / "man.glb", SAID | {"materials": SAID["materials"] | {"shirt": {"is": "cloth", "fabric": "none"}}}))
        made = next(m for m in self.figure()[0]["materials"] if m["name"].startswith("man_cloth_2"))
        self.assertEqual((made["extras"]["layer"], made["extras"]["fabric"], out["materials"]["shirt"]), ("cloth", "none", "cloth"))

    def test_a_body_without_clothes_of_its_own_can_wear_garments(self):
        bare = {m: {"is": "skin"} for m in ("skin", "shirt", "trousers")} | {"eyes": {"is": "eyes"}, "shoes": {"is": "thing"}}
        out = self.add(Body().write(self.folder / "bare.glb", SAID | {"materials": bare}), "bare")
        self.assertEqual(out["wears_garments"], "yes")
        g, _ = self.figure("bare")
        [solid] = [i for i, n in enumerate(g["nodes"]) if n.get("extras") == {"solid": "cloth"}]
        self.assertIn(solid, g["scenes"][0]["nodes"])
        [part] = g["meshes"][g["nodes"][solid]["mesh"]]["primitives"]
        self.assertNotIn("material", part)
        self.assertEqual(sorted(part["attributes"]), ["JOINTS_0", "POSITION", "WEIGHTS_0"])
        tris = np.frombuffer((self.game / "assets/figures/bare/bare.bin").read_bytes(), np.uint32, g["accessors"][part["indices"]]["count"], g["bufferViews"][g["accessors"][part["indices"]]["bufferView"]]["byteOffset"]).reshape(-1, 3)
        self.assertGreater(len(tris), 5000)
        self.assertEqual(figure_solid.fault(tris), "")

    def test_who_can_wear_no_garments_is_told_why(self):
        out = self.add(Body().write(self.folder / "man.glb", SAID))
        self.assertEqual(out["wears_garments"], "no: it has clothes of its own")
        # The boxes of the feet and of the toes share an edge, so their skin is no closed surface.
        bare = {m: {"is": "skin"} for m in ("skin", "shirt", "trousers", "shoes")} | {"eyes": {"is": "eyes"}}
        out = self.add(Body().write(self.folder / "torn.glb", SAID | {"materials": bare}), "torn")
        self.assertIn("no: cloth can't lie on the skin: more than two triangles meet at an edge", out["wears_garments"])
        self.assertFalse(any("extras" in n for n in self.figure("torn")[0]["nodes"]))

    def test_a_child_moves_as_a_woman_does(self):
        self.add(Body().write(self.folder / "kid.glb", SAID | {"person": "child"}), "kid", height=1.1)
        says = self.figure("kid")[0]["skins"][0]["extras"]
        self.assertEqual((says["person"], says["moves"], says["height"]), ("child", "woman", 1.1))

    def test_vrm_says_the_same_as_the_file_beside(self):
        self.add(Body().write(self.folder / "man.glb", SAID))
        own = self.figure()[1]
        said = {"person": "man", "materials": SAID["materials"]}
        node = lambda body, b: body.order.index(b)
        body = Body()
        body.g["extensions"] = {"VRMC_vrm": {
            "humanoid": {"humanBones": {b: {"node": node(body, b)} for b in JOINTS}}, "meta": {"name": "Box", "authors": ["Ann", "Bob"], "licenseUrl": "https://vrm.dev/licenses/1.0/", "allowRedistribution": True, "modification": "allowModificationRedistribution", "commercialUsage": "corporation"},
            "expressions": {"preset": {"blink": {"morphTargetBinds": [{"node": len(body.order), "index": 0, "weight": 1.0}]}}},
        }}  # fmt: skip
        out = self.add(body.write(self.folder / "one.vrm", said), "one")
        self.assertEqual((out["source"], out["license"], out["face_moves"]), ("Box by Ann, Bob", "VRM 1.0", ["eyes", "lids"]))
        # VRM 0 has other names for the thumbs, and looks the other way.
        old = {"Metacarpal": "Proximal", "Proximal": "Intermediate", "Distal": "Distal"}
        body = Body()
        body.turned()
        body.g["extensions"] = {"VRM": {
            "humanoid": {"humanBones": [{"bone": b if "Thumb" not in b else b.split("Thumb")[0] + "Thumb" + old[b.split("Thumb")[1]], "node": node(body, b)} for b in JOINTS]},
            "meta": {"title": "Box", "author": "Ann", "licenseName": "CC_BY"}, "blendShapeMaster": {"blendShapeGroups": [{"presetName": "blink", "binds": [{"mesh": 0, "index": 0, "weight": 100}]}]},
        }}  # fmt: skip
        out = self.add(body.write(self.folder / "old.vrm", said), "old")
        self.assertEqual((out["source"], out["license"], out["face_moves"]), ("Box by Ann", "CC BY 4.0", ["eyes", "lids"]))
        for name in ("one", "old"):
            at = self.figure(name)[1]
            for b in own:
                np.testing.assert_allclose(at[b], own[b], atol=1e-4, err_msg=f"{name} {b}")

    def test_labels_say_what_is_where(self):
        a = np.zeros((64, 64, 3), np.uint8)
        a[:32], a[32:] = (255, 0, 0), (0, 255, 0)
        Image.fromarray(a).save(self.folder / "what.png")
        said = SAID | {"materials": SAID["materials"] | {"shirt": {"labels": "what.png"}}}
        self.refused(lambda: self.check(said=said), "what.json is missing")
        table = self.folder / "what.json"
        table.write_text(json.dumps({"#ff0000": {"is": "cloth", "garment": "vest", "fabric": "wool", "threads": "flat"}}))
        self.refused(lambda: self.check(said=said), "does not say: #00ff00")
        table.write_text(json.dumps({"#ff0000": {"is": "cloth", "garment": "vest"}, "#00ff00": {"is": "skin"}}))
        self.refused(lambda: self.check(said=said), 'what.json["#ff0000"].fabric is not said')
        table.write_text(json.dumps({"#ff0000": {"is": "cloth", "garment": "vest", "fabric": "wool", "threads": "flat"}, "#00ff00": {"is": "skin"}}))
        self.add(self.folder / "man.glb")
        g, _ = self.figure()
        made = next(m for m in g["materials"] if m["extras"]["layer"] == "body")
        file = g["images"][g["textures"][made["extras"]["fabrics"]["index"]]["source"]]["uri"]
        fabrics = np.asarray(Image.open(self.game / "assets/figures/man" / file))
        self.assertEqual((fabrics[10, 10].tolist(), fabrics[-10, 10].tolist()), ([16 * 8, 255, 128], [0, 128, 128]))
        self.assertEqual(made["extras"]["threads"], "flat")
        table.write_text(json.dumps({"#ff0000": {"is": "cloth", "fabric": "wool", "threads": "flat"}, "#00ff00": {"is": "cloth", "fabric": "denim", "bolt": [1, 1]}}))
        self.refused(lambda: self.check(said=said), "threads run one way in one material")
        table.write_text(json.dumps({"#ff0000": {"is": "cloth", "garment": "cape", "fabric": "none"}, "#00ff00": {"is": "skin"}}))
        self.add(self.folder / "man.glb")
        made = next(m for m in self.figure()[0]["materials"] if m["extras"]["layer"] == "body")
        self.assertEqual({k: v for k, v in made["extras"].items() if k != "gloss"}, {"layer": "body", "fabric": "none"})
        # Hair in the same picture is a mesh of its own.
        table.write_text(json.dumps({"#ff0000": {"is": "hair", "runs": "v"}, "#00ff00": {"is": "skin"}}))
        self.add(self.folder / "man.glb")
        self.assertEqual(sorted({m["extras"]["layer"] for m in self.figure()[0]["materials"]}), ["cloth", "eyes", "hair", "skin"])


class Models(Case):
    """What is read out of a file, and what is left out of it."""

    def read(self, body):
        return figure_read.read(body.write(self.folder / "man.glb", SAID))

    def looks(self, **more):
        """The materials of a body whose first one has these fields, with a second set of texture coordinates."""
        body = Body()
        for p in body.g["meshes"][0]["primitives"]:
            n = body.g["accessors"][p["attributes"]["POSITION"]]["count"]
            p["attributes"]["TEXCOORD_1"] = body.numbers(np.full((n, 2), 0.25), "VEC2")
        body.g["materials"][0] |= {k: f(body) for k, f in more.items()}
        return self.read(body)

    def test_a_relief_is_as_high_as_its_scale_says(self):
        color = (178, 128, 220)
        plain, twice = (np.asarray(self.looks(normalTexture=lambda b, s=s: b.texture(color, **s)).looks[0].normal.convert("RGB"))[0, 0] / 127.5 - 1 for s in ({}, {"scale": 2.0}))
        np.testing.assert_allclose(plain, np.array(color) / 127.5 - 1, atol=1e-6)
        self.assertAlmostEqual(twice[0] / twice[2], 2 * plain[0] / plain[2], delta=0.03)
        self.assertAlmostEqual(np.linalg.norm(twice), 1, delta=0.01)

    def test_pictures_that_lie_elsewhere_are_left_out(self):
        rough = lambda b: {"baseColorTexture": b.texture((9, 9, 9)), "metallicRoughnessTexture": b.texture((0, 51, 102), 1), "metallicFactor": 0.5}
        out = self.looks(pbrMetallicRoughness=rough, normalTexture=lambda b: b.texture((128, 128, 255), extensions={"KHR_texture_transform": {"scale": [2, 2]}}), emissiveTexture=lambda b: b.texture((255, 0, 0), 1), emissiveFactor=lambda b: [1, 1, 1])
        look = out.looks[0]
        self.assertEqual((look.normal, look.rough, look.metal, look.emissive, look.glow), (None, None, None, None, [0, 0, 0]))
        self.assertAlmostEqual(look.roughness, 0.2)
        self.assertAlmostEqual(look.metallic, 0.2)
        self.assertEqual([x.split(" of 1 material: skin. ")[0] for x in out.left_out], [f"man.glb: left out the picture of the {k}" for k in ("metal and roughness", "relief", "glow")])
        self.assertIn("so the mean of it is everywhere", out.left_out[0])
        self.assertEqual(self.looks(pbrMetallicRoughness=lambda b: {"baseColorTexture": b.texture((9, 9, 9))}, normalTexture=lambda b: b.texture((128, 128, 255))).left_out, [])

    def test_the_first_picture_says_where_all_lie(self):
        out = self.looks(normalTexture=lambda b: b.texture((128, 128, 255), 1))
        self.assertEqual((out.left_out, np.ptp(out.parts[0].uv), np.ptp(out.parts[1].uv)), ([], 0, 1))

    def test_what_is_left_out_is_told(self):
        self.assertNotIn("notes", self.check())
        body = Body()
        parts = body.g["meshes"][0]["primitives"]
        for k in (0, 2):
            body.g["materials"][k]["occlusionTexture"] = body.texture((200, 200, 200))
        parts[0]["targets"] = [{"POSITION": body.numbers(np.zeros((3, 3)), "VEC3")}]
        parts += [parts[1] | {"mode": 1}, parts[1] | {"indices": body.numbers(np.array([0, 1, 9999]), "SCALAR", 5125)}, parts[1] | {"indices": body.numbers(np.array([0]), "SCALAR", 5125)}]
        said = SAID | {"face": dict.fromkeys(SAID["face"])}
        notes = self.check(body, said)["notes"]
        self.assertEqual(notes, [
            "man.glb: left out the occlusion of 2 materials: skin, shirt. The engine finds itself how much light gets where",
            "man.glb: left out damaged shapes: 1 blend shape: body.shut. They have another number of corners than their mesh",
            "man.glb: left out lines and points of 1 mesh: body. They have no surface",
            "man.glb: left out damaged parts of 1 mesh: body. Their triangles have corners that are not there",
            "man.glb: left out empty parts of 1 mesh: body. They have no corners or no triangles",
        ])  # fmt: skip
        self.assertEqual(self.add(self.folder / "man.glb")["notes"], notes)

    def test_extensions_that_nothing_reads_are_told(self):
        body = Body()
        for k, names in ((0, ("KHR_materials_transmission", "KHR_materials_clearcoat")), (1, ("KHR_materials_clearcoat", "VRMC_materials_mtoon")), (4, ("KHR_materials_emissive_strength", "KHR_materials_anisotropy", "KHR_materials_pbrSpecularGlossiness"))):
            body.g["materials"][k]["extensions"] = {n: {} for n in names}
        why = "Nothing here reads it, so the other fields of the material say all about its look"
        self.assertEqual(self.read(body).left_out, [f"man.glb: left out KHR_materials_clearcoat of 2 materials: skin, eyes. {why}", f"man.glb: left out VRMC_materials_mtoon of 1 material: eyes. {why}"])
        self.assertEqual(len(self.check(body)["notes"]), 2)
        # VRM 0 has them in a list of its own.
        body = Body()
        shaders = ["VRM/MToon", "VRM_USE_GLTFSHADER", "VRM/MToon", "VRM/UnlitTexture"]
        body.g["extensions"] = {"VRM": {"materialProperties": [{"name": "any", "shader": s} for s in shaders]}}
        self.assertEqual(self.read(body).left_out, [f"man.glb: left out the shader VRM/MToon of 2 materials: skin, shirt. {why}", f"man.glb: left out the shader VRM/UnlitTexture of 1 material: trousers. {why}"])

    def test_pictures_need_the_coordinates_that_they_name(self):
        body = Body()
        body.g["materials"][2]["pbrMetallicRoughness"]["baseColorTexture"] = body.texture((9, 9, 9), 1)
        self.refused(lambda: self.read(body), 'the mesh "body" in man.glb has no TEXCOORD_1', 'its material "shirt"')


SALUTE = {("rightUpperArm", "rotation"): lambda t: Rotation.from_euler("z", 40 * np.sin(np.pi * t), degrees=True).as_quat()}


@unittest.skipUnless(shutil.which("blender"), "Blender is not installed")
class FromBlender(Case):
    def test_the_plain_body_needs_only_what_the_guide_says(self):
        path = self.folder / "plain.glb"
        subprocess.run(["blender", "-b", "--python", str(add_character.ROOT / "tools/blender_body.py"), "--", str(path)], check=True, capture_output=True)
        out = self.refused(lambda: check_body.check(path), "person is not said", count=3)
        self.assertEqual([x["why"].split()[0] for x in out["failed"]], ["person", "source", "license"])
        path.with_name("plain.body.json").write_text(json.dumps({k: SAID[k] for k in ("person", "about", "source", "license")}))
        out = check_body.check(path)
        self.assertEqual((out["height"], out["lacks"], out["materials"]["shirt"]), (1.78, [], "cloth of jersey"))
        out = add_character.add(argparse.Namespace(source=str(path), game=str(self.game), name="plain", height=None, moves=""))
        self.assertEqual(out["face_moves"], ["eyes", "lids", "jaw", "smile"])


class Clips(Case):
    def add(self, path, **how):
        args = {"source": str(path), "game": str(self.game), "name": "", "does": "", "speed": None, "loops": "", "way": "", "height": "", "stands": "", "hangs": "", "clip": "", "begin": None, "end": None, "rest": None, "blend_in": None, "blend_out": None} | how
        return add_clip.add(argparse.Namespace(**args))

    def body(self, moves, name="Take 001", extras=None, said=None, body=None):
        body = body or Body()
        body.clip(name, moves, extras=extras)
        return body.write(self.folder / "moves.glb", {"bones": SAID["bones"]} if said is None else said)

    def test_each_missing_word_has_its_own_message(self):
        path = self.body(SALUTE)
        whole = {"name": "hello", "does": "salutes", "speed": 0.0, "loops": "no"}
        for k, words in (("name", "name= is not said"), ("does", "does= is not said"), ("speed", "speed= is not said"), ("loops", "loops= is not said")):
            self.refused(lambda k=k: self.add(path, **{x: v for x, v in whole.items() if x != k}), words)
        self.refused(lambda: self.add(path), count=4)
        self.refused(lambda: self.add(path, **whole | {"way": "sideways"}), "way=sideways")
        self.refused(lambda: self.add(path, **whole | {"name": "wave"}), "the library has 'wave' already")
        self.refused(lambda: self.add(path, **whole | {"hangs": "left_hand"}), "hangs=left_hand for the clip 'Take 001' says no hands")
        # The motion is one second long.
        for spans in ([[0, 1.5]], [[-0.1, 0.5]], [[0, 0.6], [0.5, 0.9]], [[0, 0.5], [0.5, 0.9]], [[0.6, 0.2]], [[0.5]], [0, 0.5], "yes", 1):
            self.refused(lambda spans=spans: self.add(path, **whole | {"hangs": json.dumps({"left": True, "right": spans})}), "for right for the clip 'Take 001'")
        self.refused(lambda: self.add(path, **whole | {"hangs": '{"left_hand": true}'}), "It names the hands that hang")
        self.assertTrue(self.add(path, **whole)["ok"])

    def test_blends_fit_the_cut_and_allow_a_full_pose_at_its_boundary(self):
        path = self.body(SALUTE, extras={"blend_in": 0.3, "blend_out": 0.2})
        whole = {"name": "hello", "does": "salutes", "speed": 0.0, "loops": "no", "begin": 0.6}
        self.refused(lambda: self.add(path, **whole), "blend_in and blend_out")
        self.refused(lambda: self.add(path, **whole, blend_out=-0.1), "blend_in and blend_out")
        self.add(path, **whole, blend_out=0)
        for a in json.loads((self.game / "assets/clips/hello.gltf").read_text())["animations"]:
            self.assertEqual((a["extras"]["blend_in"], a["extras"]["blend_out"]), (0.3, 0))

    def test_hands_that_hang_are_said_or_still_open(self):
        whole = {"name": "hello", "does": "salutes", "speed": 0.0, "loops": "no"}
        for extras, given, hands in (
            (None, {"hangs": "left"}, {"left": True}),
            (None, {"hangs": "both"}, {"left": True, "right": True}),
            (None, {"hangs": "none"}, None),
            (None, {"hangs": '{"left": false, "right": [[0, 0.4], [0.7, 1]]}'}, {"right": [[0, 0.4], [0.7, 1]]}),
            ({"hangs": {"left": True}}, {}, {"left": True}),
            # Spans are seconds of the file, and the clip is the part of it from 0.2 to 0.8 s.
            ({"hangs": {"left": [[0, 0.1], [0.15, 0.5], [0.7, 1]]}}, {"begin": 0.2, "end": 0.8}, {"left": [[0, 0.3], [0.5, 0.6]]}),
            (None, {}, None),
        ):
            clip = self.add(self.body(SALUTE, extras=extras), **whole, **given)["clips"][0]
            for a in json.loads((self.game / "assets/clips/hello.gltf").read_text())["animations"]:
                self.assertEqual(a["extras"].get("hangs"), hands)
            self.assertEqual("still_open" in clip, not given and hands is None)
        self.assertIn("hangs= is not said for the clip 'Take 001'", clip["still_open"][0]["why"])

    def test_the_file_can_say_it(self):
        out = self.add(self.body(SALUTE, "hello", {"does": "salutes", "speed": 0, "loops": False}))
        self.assertEqual((out["clips"][0]["name"], out["clips"][0]["does"]), ("hello", "salutes"))
        g = json.loads((self.game / "assets/clips/hello.gltf").read_text())
        self.assertEqual([(a["name"], a["extras"]["for"]) for a in g["animations"]], [("hello", "man"), ("hello", "woman")])
        for a in g["animations"]:
            seconds = g["accessors"][a["samplers"][0]["input"]]["max"][0]
            self.assertEqual(a["extras"]["contacts"], {"left": [[0.0, seconds]], "right": [[0.0, seconds]]})
            self.assertNotIn("lead", a["extras"])

    def test_bones_have_to_be_said(self):
        path = self.body(SALUTE, said={"bones": {}})
        self.refused(lambda: self.add(path, name="hello", does="salutes", speed=0.0, loops="no"), "bones.hips is not said", count=15)
        (self.folder / "moves.body.json").unlink()
        self.refused(lambda: self.add(path, name="hello", does="salutes", speed=0.0, loops="no"), count=15)
        self.assertEqual(set(json.loads((self.folder / "moves.body.json").read_text())["bones"]), set(REQUIRED))

    def test_who_climbs_stands_while_going_up(self):
        path = self.body(SALUTE)
        for way, on in (("up", 1), ("walks", 0)):
            self.add(path, name=f"goes_{way}", does="goes", speed=2.0, loops="yes", way=way)
            g = json.loads((self.game / f"assets/clips/goes_{way}.gltf").read_text())
            for a in g["animations"]:
                self.assertEqual([len(x) for x in a["extras"]["contacts"].values()], [on, on], way)

    def test_the_speed_has_to_fit_the_motion(self):
        go = lambda way: {("hips", "translation"): lambda t: (np.array([0, 0.92, 0]) + np.array(way) * t).tolist()}
        path = self.body(go((0, 0, 1.2)))
        whole = {"name": "glide", "does": "glides ahead", "loops": "yes"}
        self.refused(lambda: self.add(path, **whole), "speed= is not said", "Its hips go 1.20 m/s")
        self.refused(lambda: self.add(path, **whole, speed=2.0), "speed=2 for the clip", "Its hips go 1.20 m/s")
        said = self.add(path, **whole, speed=1.2)["clips"][0]
        self.assertGreater(said["speed"], 1.0)
        self.assertIn("lead", said)
        self.refused(lambda: self.add(self.body(go((1.2, 0, 0))), **whole, speed=1.2), "90 degrees to the left")
        # A few degrees beside it are straightened.
        self.add(self.body(go((0.2, 0, 1.2))), **whole, speed=1.2)
        g = json.loads((self.game / "assets/clips/glide.gltf").read_text())
        way = next(c for c in g["animations"][0]["channels"] if c["target"]["path"] == "translation")
        x = g["accessors"][g["animations"][0]["samplers"][way["sampler"]]["output"]]
        raw = np.frombuffer((self.game / "assets/clips/glide.bin").read_bytes(), np.float32, x["count"] * 3, g["bufferViews"][x["bufferView"]]["byteOffset"]).reshape(-1, 3)
        self.assertLess(abs(raw[-1, 0]), 1e-4)

    def test_the_pose_at_rest_is_checked(self):
        body = Body()
        for s, by in (("left", -80), ("right", 80)):
            body.node(f"Bone.{s}UpperArm")["rotation"] = Rotation.from_euler("z", by, degrees=True).as_quat().tolist()
        turn = lambda by: lambda t: Rotation.from_euler("z", by * t, degrees=True).as_quat()
        path = self.body({("leftUpperArm", "rotation"): turn(-80), ("rightUpperArm", "rotation"): turn(80)}, body=body)
        whole = {"name": "sinks", "does": "lets the arms sink", "speed": 0.0, "loops": "no"}
        self.refused(lambda: self.add(path, **whole), "nobody stands in a T-pose at rest", "rest=")
        self.assertTrue(self.add(path, **whole, rest=0.0)["ok"])
        self.refused(lambda: self.add(path, **whole, rest=1.0), "at that moment")

    def test_a_straight_arm_stays_straight(self):
        up = lambda by: lambda t: Rotation.from_euler("z", by * t, degrees=True).as_quat()
        path = self.body({("leftUpperArm", "rotation"): up(60), ("rightUpperArm", "rotation"): up(-60)})
        source, library = add_clip.source_of(motion.read(path), None, "Take 001"), add_clip.Library()
        for like, std in library.std.items():
            m = motion.give(source, source.motion.at("Take 001", np.linspace(0, 1, 11)), std, library.fingers[like])
            shoulder, elbow, hand = (motion.settle(std, m)[:, std.index[f"L {b}"]] for b in ("UpperArm", "Forearm", "Hand"))
            bend = np.einsum("fa,fa->f", unit(elbow - shoulder), unit(hand - elbow))
            self.assertGreater(bend.min(), np.cos(np.radians(10)), like)

    def test_nobody_stands_in_water(self):
        source, library = add_clip.source_of(motion.read(self.body(SALUTE)), None, "Take 001"), add_clip.Library()
        for height, stands in (("ground", True), ("water", False)):
            made, _, _ = add_clip.make(library, source, "float", "Take 001", add_clip.options(does="treads water", loops=True, way="stays", height=height))
            self.assertEqual([bool(says["contacts"][side]) for _, _, says in made.values() for side in ("left", "right")], [stands] * 4)

    def hips(self, name="hello"):
        """How high the hips of a man are at each moment of a clip that was written."""
        g = json.loads((self.game / f"assets/clips/{name}.gltf").read_text())
        way = next(c for c in g["animations"][0]["channels"] if c["target"]["path"] == "translation")
        x = g["accessors"][g["animations"][0]["samplers"][way["sampler"]]["output"]]
        return np.frombuffer((self.game / f"assets/clips/{name}.bin").read_bytes(), np.float32, x["count"] * 3, g["bufferViews"][x["bufferView"]]["byteOffset"]).reshape(-1, 3)[:, 1]

    def test_a_clip_can_say_how_high_it_is(self):
        # Someone hangs 30 cm below where they stand in the end.
        up = lambda t: [0, 0.92 - 0.3 * (t < 0.5), 0]
        whole = {"name": "hello", "does": "gets up", "speed": 0.0, "loops": "no"}
        self.assertEqual(self.add(self.body(SALUTE), **whole)["clips"][0]["height"], "ground")
        stands = self.hips()[0]
        path = self.body({("hips", "translation"): up})
        self.add(path, **whole)
        self.assertAlmostEqual(self.hips()[0], stands, delta=0.01)
        for more in ({"stands": "0.6,1"}, {"height": "ground", "stands": "0.6,1"}):
            self.add(path, **whole, **more)
            self.assertAlmostEqual(self.hips()[-1], stands, delta=0.01)
            self.assertLess(self.hips()[0], stands - 0.25)
        high = self.add(path, **whole, height="file")["clips"][0]
        self.assertEqual(high["height"], "file")
        self.assertAlmostEqual(self.hips()[-1], stands, delta=0.05)
        self.assertLess(self.hips()[0], stands - 0.25)
        self.add(path, **whole, height="seat")
        self.assertLess(self.hips().mean(), stands - 0.25)
        self.add(path, **whole, height="water")
        self.assertAlmostEqual(self.hips().mean(), stands, delta=0.05)
        # The file can say it as well.
        self.add(self.body({("hips", "translation"): up}, "hello", {"does": "gets up", "speed": 0, "loops": False, "stands": [0.6, 1]}))
        self.assertAlmostEqual(self.hips()[-1], stands, delta=0.01)

    def test_a_wrong_height_is_refused(self):
        path, whole = self.body(SALUTE), {"name": "hello", "does": "salutes", "speed": 0.0, "loops": "no"}
        self.assertEqual(len(self.refused(lambda: self.add(path, **whole, height="2"), "height=2 for the clip")["failed"][0]["valid"]), 4)
        for stands in ("0.5", "0.5,x", "0.8,0.2", "-1,0.5", "0,1,2"):
            self.refused(lambda s=stands: self.add(path, **whole, stands=s), f"stands={stands} has to be two seconds")
        self.refused(lambda: self.add(path, **whole, stands="0.5,3"), "goes on after its end, which is at 1.00 s")
        self.refused(lambda: self.add(path, **whole, stands="0,1", height="seat"), "stands=0,1 says when a foot is on the ground, and height=seat")
        self.refused(lambda: add_clip.options(does="waves", hight="seat"), "a clip has no option hight")

    def test_names_that_never_play_are_refused(self):
        path, whole = self.body(SALUTE), {"does": "salutes", "speed": 0.0, "loops": "no"}
        for name in ("wave", "swim", "pull_up", "reload", "act_wave", "walk_neutral_01", "shoot_pistol"):
            self.refused(lambda n=name: self.add(path, **whole, name=n), f"the library has {name!r} already")

    def test_the_taken_names_are_those_of_the_engine(self):
        root, words = add_clip.ROOT, json.loads((add_clip.ROOT / "tools/labels/moves/taken.json").read_text())
        text = re.sub(r"/\*.*?\*/", "", (root / "script/ichor.d.ts").read_text(), flags=re.DOTALL)
        kinds = {k: re.findall(r'"(\w+)"', re.search(rf"export type {k} =(.*?)\n  export ", text, re.DOTALL)[1]) for k in ("Gesture", "Stance")}
        self.assertEqual((words["act"], words["stance"]), (kinds["Gesture"], kinds["Stance"]))
        every = {n for names in words.values() for n in names}
        rules, deeds, play = ((root / f).read_text() for f in ("script/runtime/moves.ts", "pkg/people/acts.blood", "app/play.blood"))
        table = lambda name: set(re.findall(r"(\w+): ", re.search(rf"const {name}.*? = \{{(.*?)\n\}}", rules, re.DOTALL)[1]))
        self.assertEqual((table("REACHES") | table("GESTURES")) - every, set())
        self.assertEqual({n for n in re.findall(r'\("(\w+)", \.', deeds)} - every, set())
        self.assertIn(re.search(r'RELOADS: str = "(\w+)"', play)[1], every)

    def test_animations_that_move_no_bones_are_told(self):
        whole = {"does": "salutes", "speed": 0.0, "loops": "no"}

        def shapes(body, name, path="weights"):
            """An animation that moves the shape of the eyes, or something that is no node."""
            at = body.numbers(np.array([0.0, 1.0]), "SCALAR", min=[0.0], max=[1.0])
            target = {"node": len(body.order), "path": path} if path == "weights" else {"path": path}
            body.g.setdefault("animations", []).append({"name": name, "samplers": [{"input": at, "output": body.numbers(np.array([0.0, 1.0]), "SCALAR")}], "channels": [{"sampler": 0, "target": target}]})

        body = Body()
        shapes(body, "blinks")
        shapes(body, "smiles")
        shapes(body, "shines", "pointer")
        path = self.body(SALUTE, "hello", body=body)
        told = ["moves.glb: left out 2 animations: blinks, smiles. They move blend shapes and no bones", "moves.glb: left out 1 animation: shines. They move no bones"]
        self.assertEqual(self.add(path, **whole, name="hello")["notes"], told)
        self.refused(lambda: self.add(path, **whole, clip="blinks", name="blinks"), "the clip 'blinks' of moves.glb moves blend shapes and no bones")
        self.assertEqual(self.refused(lambda: self.add(path, **whole, clip="hallo", name="hallo"), "moves.glb has no clip 'hallo'")["failed"][0]["valid"], ["hello"])
        with self.assertRaisesRegex(Refused, "the clip 'shines' of moves.glb moves no bones"):
            moves.only(motion.read(path), "act_wave", "shines")
        # One that moves both keeps its bones.
        body = Body()
        shapes(body, "hello")
        both = body.g.pop("animations")[0]
        body.clip("hello", SALUTE)
        own = body.g["animations"][0]
        own["samplers"].append(both["samplers"][0])
        own["channels"].append({"sampler": len(own["samplers"]) - 1, "target": both["channels"][0]["target"]})
        notes = self.add(body.write(self.folder / "moves.glb"), **whole, name="hello")["notes"]
        self.assertEqual(notes, ["moves.glb: left out the blend shapes in 1 animation: hello. A clip moves bones alone"])
        body = Body()
        shapes(body, "blinks")
        self.refused(lambda: motion.read(body.write(self.folder / "moves.glb")), "moves.glb has no animation in it that moves bones. blinks moves blend shapes and no bones")

    def test_what_nobody_reads_in_the_extras_is_told(self):
        said = {"does": "salutes", "speed": 0, "loops": False}
        self.assertNotIn("notes", self.add(self.body(SALUTE, "hello", said)))
        notes = self.add(self.body(SALUTE, "hello", said | {"mood": "glad", "hight": "seat"}))["notes"]
        self.assertEqual(notes, ["moves.glb: left out mood, hight in the extras of the clip 'hello'. It can say does, speed, loops, way, height, stands, hangs, blend_in, blend_out there"])

    def test_a_shoulder_that_is_made_is_told(self):
        bones = {b: n for b, n in SAID["bones"].items() if b != "leftShoulder"}
        notes = self.add(self.body(SALUTE, said={"bones": bones}), name="hello", does="salutes", speed=0.0, loops="no")["notes"]
        self.assertEqual(notes, ["the file lacks leftShoulder, so it is put at 35% of the way from the middle between both arms to leftUpperArm, and 1% of the height of the body above that"])

    def test_a_hand_without_knuckles_says_where_it_points(self):
        bones = {b: n for b, n in SAID["bones"].items() if "Proximal" not in b or "Thumb" in b}
        whole = {"name": "hello", "does": "salutes", "speed": 0.0, "loops": "no"}
        self.assertNotIn("notes", self.add(self.body(SALUTE), **whole))
        notes = self.add(self.body(SALUTE, said={"bones": bones}), **whole)["notes"]
        self.assertEqual([n[:32] for n in notes], ["the file lacks two or more of le", "the file lacks two or more of ri"])

    def test_several_clips_are_told_apart(self):
        body = Body()
        body.clip("One", SALUTE)
        path = self.body(SALUTE, "Two", body=body)
        self.assertEqual(self.refused(lambda: self.add(path, name="hello"), "has 2 clips")["failed"][0]["valid"], ["One", "Two"])
        whole = {"clip": "Two", "name": "hello", "does": "salutes", "speed": 0.0, "loops": "no"}
        self.assertTrue(self.add(path, **whole)["ok"])
        self.refused(lambda: self.add(path, **whole, begin=0.5, end=0.52), "nothing of it is between begin=0.5 and end=0.52")

    def test_other_files_are_refused(self):
        (self.folder / "walk.fbx").write_bytes(b"x")
        self.refused(lambda: self.add(self.folder / "walk.fbx"), "export it as glTF")
        self.refused(lambda: self.add(Body().write(self.folder / "still.glb")), "has no animation in it")
        for f in (lambda t: [0, 0, 0, 0], lambda t: [0, 0, 0, np.nan]):
            self.refused(lambda f=f: self.add(self.body({("head", "rotation"): f})), "moves.glb is damaged")
        body = Body()
        body.clip("hello", SALUTE)
        body.g["animations"][0]["channels"][0]["target"]["path"] = "translation"
        self.refused(lambda: self.add(body.write(self.folder / "moves.glb")), "moves.glb is damaged")


BVH = """HIERARCHY
ROOT Hips
{
OFFSET 0 0 0
CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
End Site
{
OFFSET 0 10 0
}
}
MOTION
Frames: 3
Frame Time: 0.5
"""


class Library(Case):
    """What tools/moves.py makes the movements of the library of."""

    def test_a_file_that_was_cut_off_is_refused(self):
        path, line = self.folder / "walk.bvh", "0 90 0 0 0 0\n"
        path.write_text(BVH + line * 3)
        self.assertEqual(bvh.read(path).clips, {"walk": (0.0, 1.0)})
        for data, words in ((line * 2, "It was cut off"), (line * 2 + "0 90", "It was cut off"), (line * 4, "It is damaged")):
            path.write_text(BVH + data)
            self.refused(lambda: bvh.read(path), "walk.bvh says that it has 3 moments with 6 numbers each, which are 18", words)

    def test_channels_that_nothing_reads(self):
        path, line = self.folder / "walk.bvh", "0 90 0 0 45 0 1 1\n"
        text = BVH.replace("CHANNELS 6", "CHANNELS 8").replace("Yrotation", "Yrotation Xscale Yscale")
        path.write_text(text + line * 3)
        out = bvh.read(path)
        why = "It is neither a position nor a rotation, and stays the same over the clip"
        self.assertEqual(out.left_out, [f"walk.bvh: left out the channel {c} of 1 bone: Hips. {why}" for c in ("Xscale", "Yscale")])
        path.write_text(text + line * 2 + line.replace("1 1", "1 2"))
        self.refused(lambda: bvh.read(path), "walk.bvh has channels that are neither a position nor a rotation, and they change over the clip: Hips Yscale")
        # Some write them in capitals.
        path.write_text(BVH.replace("Xrotation", "XROTATION").replace("Yposition", "YPOSITION") + "0 90 0 0 45 0\n" * 3)
        capitals = bvh.read(path)
        self.assertEqual(capitals.left_out, [])
        for a in (out, capitals):
            m = a.at("walk", np.array([0.0]))[0, 0]
            np.testing.assert_allclose((m[1, 3], m[1, 1]), (90, np.cos(np.pi / 4)), atol=1e-6)

    def test_the_foot_that_kicks_is_the_one_that_is_named(self):
        # The left foot comes higher, at the left, and the right one goes to the right.
        std = types.SimpleNamespace(index={"Pelvis": 0, "L Toe0": 1, "R Toe0": 2})
        at = np.array([[[0, 1, 0], [0.1, 0, 0], [-0.1, 0, 0]], [[0, 1, 0], [1, 0.9, 0], [-0.1, 0, 0]], [[0, 1, 0], [0.1, 0, 0], [-1, 0.7, 0]]], float)
        for side, moment, foot in (("L", 1, 1), ("R", 2, 2)):
            m = types.SimpleNamespace(turn=np.tile(np.eye(3), (3, 1, 1, 1)), root=np.zeros((3, 3)))
            with mock.patch.object(moves.motion, "settle", lambda *_: at):
                moves.kicks_ahead(side)(std, m, None)
            np.testing.assert_allclose((m.turn[0, 0] @ (at[moment, foot] - at[moment, 0]))[[0, 2]], [0, 1], atol=1e-9)

    def test_each_movement_says_where_it_is_from(self):
        for name in moves.MOVES:
            site, _, given = moves.told(name)
            self.assertEqual("moment" in given, site == "ACCAD", name)
            add_clip.options(**{k: v for k, v in given.items() if k not in ("moment", "clip")})
            self.assertTrue((add_clip.ROOT / "tools/labels/moves" / moves.SITES[site][1]).exists())
        self.assertIn("act_kick", self.refused(lambda: moves.told("act_kik"), "there is no movement act_kik")["failed"][0]["valid"])
        for told, words in ((("Mixamo", "kick", {}), "act_kick is from 'Mixamo'"), (("ACCAD", "a/b", {"does": "kicks"}), "act_kick does not say its moment")):
            with mock.patch.dict(moves.MOVES, {"act_kick": told}):
                self.refused(lambda: moves.told("act_kick"), words)

    def test_a_file_with_several_clips_needs_the_one_that_is_meant(self):
        one, two = (motion.Motion(pathlib.Path("kick.glb")) for _ in range(2))
        one.clips, two.clips = dict.fromkeys("A"), dict.fromkeys("AB")
        self.assertEqual((moves.only(one, "act_kick", None), moves.only(two, "act_kick", "B")), ("A", "B"))
        self.assertEqual(self.refused(lambda: moves.only(two, "act_kick", None), "kick.glb has 2 clips")["failed"][0]["valid"], ["A", "B"])
        self.refused(lambda: moves.only(one, "act_kick", "B"), "kick.glb has no clip 'B'")


STILL = np.zeros((2, 3))


class Licenses(Case):
    def test_a_license_is_told_by_its_word_or_its_address(self):
        for text, word in (("CC0", "CC0"), ("own work", "own work"), ("CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/)", "CC BY 4.0"), ("CC-BY-NC-4.0 (http://creativecommons.org/licenses/by-nc/4.0/)", ""), ("free", "")):
            self.assertEqual(licenses.named(text), word, text)
        path = Body().write(self.folder / "man.glb", SAID | {"license": "free"})
        out = self.refused(lambda: check_body.check(path), 'license is "free", which is not in the list')
        self.assertIn("CC BY 4.0", out["failed"][0]["valid"])

    def test_a_vrm_that_allows_less_is_not_to_pass_on(self):
        whole = {"licenseUrl": "https://vrm.dev/licenses/1.0/", "allowRedistribution": True, "modification": "allowModificationRedistribution", "commercialUsage": "corporation"}
        self.assertEqual(licenses.of_vrm(whole, "1"), "VRM 1.0")
        for less in ({"allowRedistribution": False}, {"modification": "prohibited"}, {"commercialUsage": "personalNonProfit"}, {"otherLicenseUrl": "https://example.com"}):
            self.assertEqual(licenses.of_vrm(whole | less, "1"), licenses.LESS, less)
        self.assertEqual([licenses.of_vrm({"licenseName": n}, "0") for n in ("CC0", "CC_BY", "CC_BY_NC", "Redistribution_Prohibited", "")], ["CC0", "CC BY 4.0", licenses.LESS, licenses.LESS, ""])


class Says(unittest.TestCase):
    def test_contacts_begin_and_end_at_their_own_heights(self):
        times = np.arange(11) / 10
        high = np.array([0.1, 0.05, 0.03, 0.019, 0.0, 0.03, 0.039, 0.041, 0.03, 0.03, 0.1])
        toes = np.zeros((11, 2, 3))
        toes[:, 0, 1], toes[:, 1, 1] = high + 0.01, 0.5
        self.assertEqual(clip_says.contacts(toes, STILL, 0.01, times, 0, False), {"left": [[0.3, 0.6]], "right": []})

    def test_a_contact_over_the_end_is_two(self):
        times, toes = np.arange(5) / 4, np.zeros((5, 2, 3))
        toes[:, 0, 1] = [0.03, 0.03, 0.1, 0.0, 0.03]
        self.assertEqual(clip_says.contacts(toes, STILL, 0, times, 0, True)["left"], [[0.0, 0.25], [0.75, 1.0]])
        self.assertEqual(clip_says.contacts(toes, STILL, 0, times, 0, False)["left"], [[0.75, 1.0]])

    def test_a_fast_foot_is_not_on_the_ground(self):
        times, toes = np.arange(11) / 10, np.zeros((11, 2, 3))
        # At 2 m/s in place, the left foot goes back with the ground, and the right one stays below the body.
        toes[:, 0, 2] = -2 * times
        self.assertEqual(clip_says.contacts(toes, STILL, 0, times, 2, False), {"left": [[0.0, 1.0]], "right": []})
        # The same when the body goes on in the clip.
        way = np.array([0, 0, 2.0]) * times[:, None]
        self.assertEqual(clip_says.contacts(toes + way[:, None], way, 0, times, 2, False), {"left": [[0.0, 1.0]], "right": []})

    def test_a_contact_ends_within_the_clip(self):
        for seconds in (0.7, 27 + 2 / 3, 33.3, 119.9, 120.0):
            times = np.linspace(0, seconds, int(round(seconds * 30)) + 1)
            for loops in (False, True):
                on = clip_says.contacts(np.zeros((len(times), 2, 3)), np.zeros((len(times), 3)), 0, times, 0, loops)
                # A clip in a file has 32 bits for its length.
                for length in (seconds, float(np.float32(seconds))):
                    end = clip_says.extras("man", "stands", 0, loops, length, on)["contacts"]["left"][0][1]
                    self.assertTrue(end <= seconds and seconds - end < 0.001, (seconds, end))

    def test_wrong_words_are_refused(self):
        whole = {"who": "man", "does": "waves", "speed": 0, "loops": True, "seconds": 1.0, "contacts": {"left": [], "right": []}}
        self.assertEqual(clip_says.extras(**whole)["for"], "man")
        self.assertEqual(clip_says.extras(**whole, holds="cup", hangs={"left": [[0, 0.5]], "right": False})["hangs"], {"left": [[0, 0.5]]})
        for more in ({"who": "boy"}, {"does": ""}, {"speed": -1}, {"speed": 1}, {"loops": "yes"}, {"way": "sideways"}, {"holds": "sword"}, {"at": "ear"}, {"mood": "glad"}, {"hangs": ["left"]}, {"hangs": {"left": [[0, 2]]}}, {"holds": "cup", "hangs": {"right": True}}, {"contacts": {"left": [[0, 2]], "right": []}}):
            with self.assertRaises(Refused, msg=str(more)):
                clip_says.extras(**whole | more)


class Names(unittest.TestCase):
    def test_every_bone_of_the_test_body_is_one_of_vrm(self):
        self.assertEqual(set(JOINTS) - set(REQUIRED) - set(MORE), set())


if __name__ == "__main__":
    unittest.main()
