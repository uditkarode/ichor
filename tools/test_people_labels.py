# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["pillow", "numpy", "scipy"]
# ///
"""Tests what tools/people_labels.py takes and refuses, with small pictures made here, and whether all that is in tools/labels/people can
be read.

Run it with: uv run tools/test_people_labels.py [NAME OF A TEST ...]
"""
import json
import pathlib
import re
import tempfile
import unittest

import numpy as np
from PIL import Image

import people_labels
from people_labels import NEEDED, Labels, Person, Refused

SKIN, WOOL, NOTHING = (224, 160, 128, 255), (48, 96, 208, 255), (0, 0, 0, 0)
KINDS = {"#e0a080": {"is": "skin"}, "#3060d0": {"is": "cloth", "garment": "vest", "fabric": "wool"}}
WHO = {"person": "man", "bones": "all.bones.json", "materials": {"m_body": {"layer": "body", "labels": "m_body.png"}}, "source": "this test", "license": "CC0"}
CLIP = {"clip": "f_wave_01", "for": "woman", "name": "wave", "does": "waves", "loops": False}


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)

    def refused(self, *words):
        """Refuses with a message that has all these words."""
        return self.assertRaisesRegex(Refused, "(?s)" + "".join(f"(?=.*{re.escape(w)})" for w in words))

    def picture(self, kinds=None, pixels=None, name="m_body"):
        """A picture of four by four pixels: skin above, wool below, and one column that is not used."""
        a = np.array([[SKIN] * 4] * 2 + [[WOOL] * 4] * 2, np.uint8)
        a[:, 3] = NOTHING
        for (y, x), color in (pixels or {}).items():
            a[y, x] = color
        path = self.folder / f"{name}.png"
        Image.fromarray(a).save(path)
        path.with_suffix(".json").write_text(json.dumps(KINDS if kinds is None else kinds))
        return path

    def person(self, nodes=None, **said):
        """Someone whose file says what WHO does, but for what is given here. None leaves a field out. `nodes` is the file with their bones."""
        (self.folder / "Some_One").mkdir(exist_ok=True)
        (self.folder / "all.bones.json").write_text(json.dumps({b: f"Bone {b}" for b in NEEDED} if nodes is None else nodes))
        (self.folder / "Some_One/Some_One.body.json").write_text(json.dumps({k: v for k, v in (WHO | said).items() if v is not None}))
        return Person("Some_One", self.folder)

    def clips(self, **said):
        path = self.folder / "clips.json"
        path.write_text(json.dumps({"f_act_wave": {k: v for k, v in (CLIP | said).items() if v is not None}}))
        return people_labels.clips(path)


class Pictures(Case):
    def test_reads_what_is_where(self):
        l = Labels(self.picture())
        self.assertEqual(l.used.sum(), 12)
        self.assertEqual(l.where(**{"is": "skin"})[:, 0].tolist(), [True, True, False, False])
        # What is not used takes what is next to it.
        self.assertEqual(l.where(garment="vest")[:, 3].tolist(), [False, False, True, True])
        self.assertEqual(l.fabrics()[l.at][:, 0].tolist(), [0, 0, 8, 8])
        self.assertEqual([l.kinds[k]["is"] for k in l.of(np.array([[0.1, 0.1], [0.1, 0.9], [1.1, -0.1]]))], ["skin", "cloth", "cloth"])

    def test_one_of_several_values(self):
        l = Labels(self.picture({**KINDS, "#ff0000": {"is": "skin", "part": "lips"}}, {(0, 0): (255, 0, 0, 255)}))
        self.assertEqual(int(l.where(**{"is": "skin"}).sum()), 8)
        self.assertEqual(int(l.where(part=None, **{"is": "skin"}).sum()), 7)
        self.assertEqual(int(l.where(part=("lips", None), **{"is": "skin"}).sum()), 8)

    def test_share_keeps_the_area(self):
        l = Labels(self.picture())
        self.assertAlmostEqual(float(l.share(8, **{"is": "skin"}).mean()), 0.5, places=5)
        self.assertAlmostEqual(float(l.share(2, **{"is": "skin"}).mean()), 0.5, places=5)

    def test_color_without_a_name(self):
        with self.refused("m_body.png", "#010203", "at 1, 0", "1 more", "m_body.json does not name"):
            Labels(self.picture(pixels={(0, 1): (1, 2, 3, 255), (1, 1): (1, 2, 3, 255)}))

    def test_name_without_a_color(self):
        with self.refused("m_body.json names #ffffff", "does not have", "#3060d0"):
            Labels(self.picture({**KINDS, "#ffffff": {"is": "hair"}}))

    def test_color_written_otherwise(self):
        for color in ("#E0A080", "skin", "#fff"):
            with self.subTest(color), self.refused(repr(color), "#rrggbb"):
                Labels(self.picture({color: {"is": "skin"}}))

    def test_missing_files(self):
        with self.refused("nobody.json is missing"):
            Labels(self.folder / "nobody.png")
        (self.folder / "alone.json").write_text(json.dumps(KINDS))
        with self.refused("alone.png is missing", "alone.json"):
            Labels(self.folder / "alone.png")

    def test_empty_picture(self):
        path = self.picture()
        Image.new("RGBA", (4, 4)).save(path)
        with self.refused("m_body.png is empty"):
            Labels(path)

    def test_broken_json(self):
        path = self.picture()
        path.with_suffix(".json").write_text('{"#e0a080": {"is": "skin"')
        with self.refused("m_body.json is not JSON"):
            Labels(path)
        path.with_suffix(".json").write_text("[]")
        with self.refused("m_body.json has to be an object"):
            Labels(path)
        path.with_suffix(".json").write_text('{"#e0a080": {"is": "skin"}, "#e0a080": {"is": "hair"}}')
        with self.refused("m_body.json has #e0a080 more than once"):
            Labels(path)

    def test_what_a_color_cannot_be(self):
        for wrong, *words in (
            ({}, "does not say what it `is`", "skin, eyes, hair"), ({"is": "fur"}, "'fur'", "skin, eyes, hair"), ("skin", "needs an object"), ({"is": "skin", "color": 1}, "field color", "is, garment, fabric, part, drop"),
            ({"is": "cloth", "fabric": "wool"}, "needs a `garment`"), ({"is": "cloth", "garment": "coat"}, "coat, needs a `fabric`", "shirt, twill"), ({"is": "cloth", "garment": "coat", "fabric": "tin"}, "'tin'", "shirt, twill, denim"),
            ({"is": "skin", "fabric": "wool"}, "skin and has a fabric", "only cloth"), ({"is": "thing", "garment": "coat"}, "thing and has a garment"), ({"is": "thing", "drop": False}, "`drop`", "False"),
        ):  # fmt: skip
            with self.subTest(wrong), self.refused("m_body.json", "#e0a080", *words):
                Labels(self.picture({**KINDS, "#e0a080": wrong}))


class Ways(Case):
    def test_angles_become_ways(self):
        path = self.folder / "way.png"
        Image.fromarray(np.full((4, 4), 64, np.uint8)).save(path)
        c, s = people_labels.ways(path, 2)
        self.assertTrue(np.allclose(c, 0, atol=1e-6) and np.allclose(s, 1))

    def test_refuses(self):
        with self.refused("way.png is missing", "threads"):
            people_labels.ways(self.folder / "way.png", 4, 2)
        Image.new("RGB", (4, 4)).save(self.folder / "way.png")
        with self.refused("way.png has to be gray", "RGB"):
            people_labels.ways(self.folder / "way.png", 4)


class People(Case):
    def test_reads(self):
        who = self.person()
        self.assertEqual((who.woman, who.bones["leftFoot"], who.material("m_body")["layer"]), (False, "Bone leftFoot", "body"))
        who.check_nodes(list(who.bones.values()))

    def test_not_there(self):
        self.person()
        with self.refused("Nobody/Nobody.body.json is missing", "There are Some_One"):
            Person("Nobody", self.folder)

    def test_fields(self):
        for field in ("person", "bones", "materials", "source", "license"):
            with self.subTest(field), self.refused("Some_One.body.json needs", f"`{field}`"):
                self.person(**{field: None})
        with self.refused("needs `person`", "needs `license`"):
            self.person(person=None, license=None)
        with self.refused("has woman, which nobody reads", "person, bones"):
            self.person(woman=True)
        with self.refused("`person` is 'lady'", "woman, man, child"):
            self.person(person="lady")
        with self.refused("`license` is 'free'", "licenses/sources.json", "MIT, CC0"):
            self.person(license="free")

    def test_bones(self):
        whole = {b: f"Bone {b}" for b in NEEDED}
        with self.refused("all.bones.json", "tail is no bone", "leftUpperLeg"):
            self.person(whole | {"tail": "Bone 9"})
        with self.refused("all.bones.json", "leftFoot"):
            self.person({k: v for k, v in whole.items() if k != "leftFoot"})
        who = self.person()
        with self.refused("head: Bone head", "does not have"):
            who.check_nodes([v for v in whole.values() if v != "Bone head"])
        with self.refused("does not say which bones Antler of the model are"):
            who.check_nodes([*whole.values(), "Antler"])

    def test_material_that_nobody_told_of(self):
        with self.refused("does not say what m_hat is", "m_body", "the model has m_hat, m_body"):
            self.person().material("m_hat", ("m_hat", "m_body"))

    def test_figures(self):
        self.person(figures={"One": {"hair": {"style": "short"}}, "Two": {}})
        self.assertEqual(sorted(people_labels.figures(self.folder)), ["One", "Two"])
        self.person(figures={"One": {"hat": "red"}})
        with self.refused("One has hat, which nobody reads"):
            people_labels.figures(self.folder)


class Clips(Case):
    def test_reads(self):
        self.assertEqual(self.clips(**{"from": 0.5, "to": 2, "holds": "cup"})["f_act_wave"]["does"], "waves")

    def test_refuses(self):
        for field in CLIP:
            with self.subTest(field), self.refused("clips.json", "f_act_wave needs", f"`{field}`"):
                self.clips(**{field: None})
        with self.refused("f_act_wave has fast, which nobody reads", "clip, for, name"):
            self.clips(fast=1)
        with self.refused("`for` 'lady'", "woman, man"):
            self.clips(**{"for": "lady"})
        for span in ({"from": 1}, {"to": 1}, {"from": 2, "to": 1}, {"from": -1, "to": 1}):
            with self.subTest(span), self.refused("f_act_wave goes on from"):
                self.clips(**span)


class Ours(unittest.TestCase):
    """What is in tools/labels/people."""

    def test_all_can_be_read(self):
        names = people_labels.those_with("person")
        self.assertGreaterEqual(len(names), 17)
        for name in names:
            who = Person(name)
            for material, look in who.said["materials"].items():
                with self.subTest(f"{name} {material}"):
                    labels = who.labels(look["labels"])
                    if look["layer"] == "head":
                        self.assertTrue(labels.which(**{"is": "skin"}).any() and labels.which(**{"is": "eyes"}).any())
                    for turns, k in enumerate(("strands", "threads"), 1):
                        if k in look:
                            people_labels.ways(who.folder / look[k], 64, turns)

    def test_no_picture_is_left_over(self):
        for name in people_labels.those_with("materials"):
            who = Person(name)
            said = {who.path.name} | {f for look in who.said["materials"].values() for k in ("labels", "strands", "threads") if k in look for f in (look[k], *([pathlib.Path(look[k]).with_suffix(".json").name] if k == "labels" else []))}
            self.assertEqual({p.name for p in who.folder.iterdir()}, said, name)

    def test_clips(self):
        self.assertEqual({x["for"] for x in people_labels.clips().values() if x["name"] == "idle_neutral_01"}, {"woman", "man"})


if __name__ == "__main__":
    unittest.main()
