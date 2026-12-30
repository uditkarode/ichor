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
from people_labels import NEEDED, PLACED, Labels, Person, Refused, Scanned

SKIN, WOOL, NOTHING = (224, 160, 128, 255), (48, 96, 208, 255), (0, 0, 0, 0)
KINDS = {"#e0a080": {"is": "skin"}, "#3060d0": {"is": "cloth", "garment": "vest", "fabric": "wool"}}
WHO = {"person": "man", "bones": "all.bones.json", "materials": {"m_body": {"layer": "body", "labels": "m_body.png"}}, "source": "this test", "license": "CC0"}
WAYS = {"at": [0.1, 1.2, 0.0], "up": [0, 1, 0], "front": [0, 0, -1], "fingers": [0, -1, 0], "palm": [1, 0, 0], "sole": [0, -0.08, 0.01]}
PLACES = {b: {k: WAYS[k] for k in needs} for b, needs in PLACED.items()}
SCAN = {"layer": "body", "labels": "Some_One.png", "bones": "Some_One_bones.png"}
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

    def test_words_for_parts(self):
        for x, *words in (({"is": "thing", "part": "handel"}, "'handel'", "handle"), ({"is": "cloth", "garment": "vest", "fabric": "wool", "part": "wax"}, "'wax'", "waxed"), ({"is": "thing", "part": "whorl"}, "'whorl'", "phone"), ({"is": "eyes", "part": "lips"}, "The parts of eyes are nothing"), ({"is": "skin", "part": None}, "None", "lips")):
            with self.subTest(x), self.refused("m_body.json: `part` of #ff0000", *words):
                Labels(self.picture({**KINDS, "#ff0000": x}, {(0, 0): (255, 0, 0, 255)}))

    def test_share_keeps_the_area(self):
        l = Labels(self.picture())
        self.assertAlmostEqual(float(l.share(8, **{"is": "skin"}).mean()), 0.5, places=5)
        self.assertAlmostEqual(float(l.share(2, **{"is": "skin"}).mean()), 0.5, places=5)

    def test_leather_is_glossy(self):
        boots = KINDS | {"#3060d0": {"is": "cloth", "garment": "boots", "fabric": "leather"}}
        dull = np.zeros((4, 4))
        self.assertEqual(people_labels.polished(dull, Labels(self.picture(boots)))[:, 0].tolist(), [0, 0, 0.25, 0.25])
        self.assertEqual(people_labels.polished(dull + 0.6, Labels(self.picture(boots))).min(), 0.6)
        self.assertEqual(people_labels.polished(dull, Labels(self.picture())).max(), 0)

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
            ({"is": "cloth", "fabric": "wool"}, "needs a `garment`"), ({"is": "cloth", "garment": "coat"}, "coat, needs a `fabric`", "cotton, twill"), ({"is": "cloth", "garment": "coat", "fabric": "tin"}, "'tin'", "cotton, twill, denim"),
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
        self.assertEqual((who.said["person"], who.bones["leftFoot"], who.material("m_body")["layer"]), ("man", "Bone leftFoot", "body"))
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


class Scans(Case):
    def scan(self, places=None, look=None, **said):
        self.person(PLACES if places is None else places, **({"materials": {"scan": look or SCAN}, "figures": {"One": {"about": "man, gray vest"}}} | said))
        return Scanned("Some_One", self.folder)

    def test_reads(self):
        who = self.scan()
        self.assertEqual(who.place("leftFoot", "sole").tolist(), [0, -0.08, 0.01])
        self.assertEqual(who.along("leftHand").tolist(), [0, -1, 0])
        self.assertEqual(self.scan(PLACES | {"leftLowerArm": {"at": [0.1, 0.7, 0]}}).along("leftUpperArm").tolist(), [0, -1, 0])

    def test_figures(self):
        self.scan(figures={"One": {"about": "man"}, "Two": {"about": "man, brown hair"}})
        self.assertEqual(sorted(people_labels.figures(self.folder)), ["One", "Two"])
        with self.refused("One has hat, which nobody reads"):
            self.scan(figures={"One": {"about": "man", "hat": "red"}})
        with self.refused("One needs `about`", "a line about how they look"):
            self.scan(figures={"One": {}})
        with self.refused("One has hair", "needs `strands`"):
            self.scan(figures={"One": {"about": "man", "hair": {"style": "short"}}})

    def test_a_figure_has_one_scan(self):
        self.scan()
        (self.folder / "Other").mkdir()
        (self.folder / "Other/Other.body.json").write_text((self.folder / "Some_One/Some_One.body.json").read_text())
        with self.refused("One is made out of", "already"):
            people_labels.figures(self.folder)

    def test_whose_clips(self):
        self.scan(person="child")
        self.assertEqual(people_labels.who_is("One", self.folder), "woman")
        self.assertEqual(people_labels.who_is("Some_One", self.folder), "woman")
        self.scan()
        self.assertEqual(people_labels.who_is("One", self.folder), "man")
        with self.refused("Nobody says who Three is", "One"):
            people_labels.who_is("Three", self.folder)

    def test_what_a_scan_needs(self):
        with self.refused("the material scan needs bones"):
            self.scan(look={"layer": "body", "labels": "Some_One.png"})
        with self.refused("needs `figures`"):
            self.scan(figures=None)

    def test_places(self):
        with self.refused("does not say where the bones chest, leftToes are"):
            self.scan({k: v for k, v in PLACES.items() if k not in ("chest", "leftToes")})
        with self.refused("leftFoot is", "sole: the way from the ankle"):
            self.scan(PLACES | {"leftFoot": {"at": [0, 0, 0]}})
        with self.refused("head is 'Bip01 Head'", "front: the way"):
            self.scan(PLACES | {"head": "Bip01 Head"})
        with self.refused("`at` of head is [1, 2]", "[x, y, z]"):
            self.scan(PLACES | {"head": WAYS | {"at": [1, 2]}} | {"head": {"at": [1, 2], "up": [0, 1, 0], "front": [0, 0, -1]}})
        with self.refused("`up` of head is 2.000 long"):
            self.scan(PLACES | {"head": {"at": [0, 1, 0], "up": [0, 2, 0], "front": [0, 0, -1]}})

    def test_picture_of_bones(self):
        kinds = {"#e0a080": {"bone": "head"}, "#3060d0": {"bone": "hips"}}
        self.assertEqual([x["bone"] for x in Labels(self.picture(kinds), people_labels.check_bone).kinds], ["hips", "head"])
        for wrong in ({"bone": "tail"}, {"bone": "leftToes"}, {"is": "skin"}, {"bone": "head", "part": "nose"}, "head"):
            with self.subTest(wrong), self.refused("m_body.json: #e0a080 is", "leftUpperLeg"):
                Labels(self.picture(kinds | {"#e0a080": wrong}), people_labels.check_bone)

    def test_directions(self):
        path = self.folder / "ways.png"
        with self.refused("ways.png is missing", "which way the hair of a scan runs"):
            people_labels.directions(path)
        Image.new("RGB", (4, 4), (255, 128, 128)).save(path)
        np.testing.assert_allclose(people_labels.directions(path)[1, 2], (1, 0, 0), atol=0.01)
        few = Image.fromarray(np.array([[0, 1]], np.uint8)).convert("P")
        few.putpalette([128, 0, 128, 128, 128, 255])
        few.save(path)
        np.testing.assert_allclose(people_labels.directions(path), [[(0, -1, 0), (0, 0, 1)]], atol=0.01)
        Image.new("L", (4, 4)).save(path)
        with self.refused("ways.png has to have red, green and blue", "is L"):
            people_labels.directions(path)


class Finished(unittest.TestCase):
    """What a finished figure has to say."""

    def figure(self, **extras):
        """One with a face and clothes, whose clothes say what is given here. None leaves something out."""
        cloth = {"layer": "body", "gloss": {"index": 0}, "fabrics": {"index": 1}, "threads": "flat"} | extras
        return {
            "asset": {"extras": {"about": "man", "source": "this test", "license": "CC0"}},
            "skins": [{"extras": {"person": "man", "height": 1.8, "eyes": 1.7, "ball": 0.02, "bones": {}}}],
            "materials": [{"name": "face", "extras": {"layer": "head", "gloss": {"index": 0}, "strands": {"index": 2}}}, {"name": "clothes", "extras": {k: v for k, v in cloth.items() if v is not None}}],
        }  # fmt: skip

    def test_lacks_nothing(self):
        self.assertEqual(people_labels.lacking(self.figure()), [])
        self.assertEqual(people_labels.lacking(self.figure(fabrics=None, fabric="wool", threads=None, bolt=[0.5, 0.5])), [])

    def test_names_what_is_missing(self):
        lacks = lambda **extras: people_labels.lacking(self.figure(**extras))
        self.assertEqual(lacks(threads=None), ["the material clothes has a fabric, but neither `bolt` nor `threads`, which say how its threads run"])
        self.assertEqual(lacks(fabrics=None), ["the material clothes, a body, has no `fabrics` or `fabric`"])
        self.assertEqual(lacks(gloss=None), ["the material clothes, a body, has no `gloss`"])
        self.assertIn("the `layer` of the material clothes is 'coat', which is not one of body, head", lacks(layer="coat")[0])
        g = self.figure(threads=None)
        del g["skins"][0]["extras"]["ball"], g["asset"]["extras"]["license"]
        self.assertEqual(len(people_labels.lacking(g)), 3)
        with self.assertRaisesRegex(Refused, "(?s)Someone is not finished.*license.*ball.*threads"):
            people_labels.finished(g, "Someone")


class Fabrics(Case):
    def test_there_have_to_be_some(self):
        self.assertIn("wool", people_labels.fabrics())
        path = self.folder / "fabrics.blood"
        for text in ('pub const OTHERS: [str; 1] = ["wool"]', "FABRICS: [str; 0] = []"):
            path.write_text(text)
            with self.refused("fabrics.blood has no names of fabrics"):
                people_labels.fabrics(path)


class Clips(Case):
    def test_reads(self):
        self.assertEqual(self.clips(**{"from": 0.5, "to": 2, "holds": "cup"})["f_act_wave"]["does"], "waves")
        for speed in (0, 1.4):
            self.assertEqual(self.clips(speed=speed, **{"in": "xy"})["f_act_wave"]["speed"], speed)

    def test_refuses(self):
        for field in CLIP:
            with self.subTest(field), self.refused("clips.json", "f_act_wave needs", f"`{field}`"):
                self.clips(**{field: None})
        for speed in (-1, "fast", True, float("nan"), float("inf")):
            with self.subTest(speed=speed), self.refused("f_act_wave has the `speed`", "a number of meters a second, 0 or more"):
                self.clips(speed=speed)
        with self.refused("f_act_wave is `in` 'yz'", "static, xy, xyz"):
            self.clips(**{"in": "yz"})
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
            if "figures" in who.said:
                continue
            for material, look in who.said["materials"].items():
                with self.subTest(f"{name} {material}"):
                    labels = who.labels(look["labels"])
                    if look["layer"] == "head":
                        self.assertTrue(labels.which(**{"is": "skin"}).any() and labels.which(**{"is": "eyes"}).any())
                    for turns, k in enumerate(("strands", "threads"), 1):
                        if k in look:
                            people_labels.ways(who.folder / look[k], 64, turns)

    def test_all_scans_can_be_read(self):
        for name in people_labels.those_with("figures"):
            with self.subTest(name):
                who = Scanned(name)
                look = who.material("scan")
                labels, bones = who.labels(look["labels"]), who.labels(look["bones"], people_labels.check_bone)
                # A high collar hides a neck, and a pocket a hand.
                hidden = {"neck"} | ({"leftHand"} if name == "HSR0028-Body-010" else set())
                self.assertLessEqual(set(people_labels.MOVING) - {x["bone"] for x in bones.kinds}, hidden)
                self.assertEqual(any("hair" in x for x in who.said["figures"].values()), "strands" in look)
                if "strands" in look:
                    self.assertEqual(people_labels.directions(who.folder / look["strands"]).shape[:2], bones.at.shape)
                self.assertAlmostEqual(labels.at.shape[0] / labels.at.shape[1], bones.at.shape[0] / bones.at.shape[1], 2)

    def test_no_picture_is_left_over(self):
        for name in people_labels.those_with("materials"):
            who = Person(name)
            said = {who.path.name} | {f for look in who.said["materials"].values() for k in ("labels", "bones", "strands", "threads") if k in look for f in (look[k], *([pathlib.Path(look[k]).with_suffix(".json").name] if k in ("labels", "bones") else []))}
            self.assertEqual({p.name for p in who.folder.iterdir()}, said, name)

    def test_clips(self):
        self.assertEqual({x["for"] for x in people_labels.clips().values() if x["name"] == "idle_neutral_01"}, {"woman", "man"})
        for file, x in people_labels.clips().items():
            # Hands that lie on the thighs or clap stay where they are.
            if x["name"].startswith(("sit_", "act_clap")):
                self.assertNotIn("hangs", x, file)
            if x["name"].startswith("walk_"):
                self.assertEqual(x["hangs"], {"left": True, "right": True}, file)


if __name__ == "__main__":
    unittest.main()
