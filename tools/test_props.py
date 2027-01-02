# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "meshoptimizer==0.2.30a0", "numba", "ufbx==0.0.13", "pillow", "numpy", "scipy"]
# ///
"""Tests what the tools for props, scenery and materials take and refuse, with small models made here. It downloads nothing.

Run it with: uv run tools/test_props.py [NAME OF A TEST ...]
"""
import contextlib
import io
import json
import pathlib
import re
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

import after_hours
import base_things
import facts
import honore
import honore_facades
import honore_people
import honore_quarter
import honore_street
import honore_textures
import materials
import nature
import props
import scenery
import seats
from pack import Gltf
from shapes import Bag, Frame

CORNERS = np.array([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)], np.float64)
SIDES = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])


def box(look, low, high, node=""):
    """A part of twelve triangles between two corners."""
    pos = CORNERS * np.subtract(high, low) + low
    return props.Part(look, pos, props.unit(CORNERS - 0.5), CORNERS[:, :2].copy(), SIDES.copy(), node)


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)

    def refused(self, *words):
        """Refuses with a message that has all these words."""
        return self.assertRaisesRegex(SystemExit, "(?s)" + "".join(f"(?=.*{re.escape(w)})" for w in words))

    def patch(self, *args, **more):
        p = mock.patch.object(*args, **more)
        self.addCleanup(p.stop)
        return p.start()

    def quiet(self):
        return contextlib.redirect_stdout(io.StringIO())


class Facts(Case):
    def test_what_is_wrong_in_a_list_has_its_own_message(self):
        for text, *words in (
            ("oak is=timber like=wood", '"timber" is no word for what the material oak (x.txt:1) is', "plain, leaves, trunk"),
            ("oak is=wood like=timber", '"timber" is no word for what the material oak (x.txt:1) sounds like', "stone, plaster, brick"),
            ("oak is=wood", "x.txt:1: oak does not say what it sounds like", "Add like= with one of: stone"),
            ("oak like=wood", "x.txt:1: oak does not say what it is", "Add is= with one of: plain"),
            ("oak is=wood like=wood shiny=1", 'x.txt:1: oak has "shiny=1"', "is=WORD, like=WORD"),
            ("oak is=wood like=wood wood", 'x.txt:1: oak has "wood"'),
            ("oak is=wood like=", 'x.txt:1: oak has "like="'),
            ("oak is=wood is=plain like=wood", "x.txt:1: oak says is twice"),
            ("oak is=wood like=wood base=1,0", 'oak has "base=1,0"', "base needs 3 numbers"),
            ("oak is=wood like=wood varnish=thin", 'oak has "varnish=thin"', "varnish needs a number"),
            ("oak is=road like=wood gray=1.5", 'oak has "gray=1.5"', "gray goes from 0 to 1"),
            ("oak is=road like=wood relief=deep", "what the bumps of oak (x.txt:1) do", "shadows"),
            ("oak is=wood like=wood finished", "x.txt:1: oak is finished, which only wall, paint, road, sidewalk, curb, ground can be"),
            ("oak is=road like=stone finished gray=0.3", "x.txt:1: oak is finished, so it keeps the color of its picture", "Leave one of the two out"),
            ("oak is=wall like=stone finished=yes", 'x.txt:1: oak has "finished=yes"', "relief=WORD, finished, varnish=V"),
            ("# trees\n\noak is=wood like=wood\noak is=wood like=wood", "x.txt:4: oak is there twice"),
            ("[car]\noak is=wood like=wood\n[car]", "x.txt:3: [car] is there twice"),
        ):
            with self.subTest(text), self.refused(*words):
                facts.parse(text, "x.txt")

    def test_a_list_says_what_goes_into_a_file(self):
        said = facts.parse("a is=wood like=wood varnish=0.1 base=1,0.5,0\n[car]\nb is=plain like=glass glow=2,1,0.5\nc is=road like=stone rough=0.8 gray=0.45 relief=shadows\nd is=wall like=stone finished", "x.txt")
        shiny = {"extensions": {"KHR_materials_pbrSpecularGlossiness": {"glossinessFactor": 1}}}
        g = {"materials": [{"name": "a"}, {"name": "b", "extras": {"shines": "night"}}, {"name": "c"} | shiny, {"name": "d"}]}
        facts.tell_all(g, said[""] | said["car"], "f.gltf", "x.txt")
        a, b, c, d = g["materials"]
        self.assertEqual(d["extras"], {"is": "wall", "like": "stone", "finished": True})
        self.assertEqual(a["extras"], {"is": "wood", "like": "wood"})
        self.assertEqual(a["pbrMetallicRoughness"]["baseColorFactor"], [1, 0.5, 0, 1])
        self.assertEqual(a["extensions"]["KHR_materials_clearcoat"], {"clearcoatFactor": 1.0, "clearcoatRoughnessFactor": 0.1})
        self.assertEqual((b["extras"], b["emissiveFactor"]), ({"shines": "night", "is": "plain", "like": "glass"}, [1, 0.5, 0.25]))
        self.assertEqual(b["extensions"]["KHR_materials_emissive_strength"], {"emissiveStrength": 2})
        self.assertEqual(c["extras"], {"is": "road", "like": "stone", "gray": 0.45, "relief": "shadows"})
        self.assertAlmostEqual(c["extensions"]["KHR_materials_pbrSpecularGlossiness"]["glossinessFactor"], 0.2)
        self.assertEqual(g["extensionsUsed"], sorted(["KHR_materials_clearcoat", "KHR_materials_emissive_strength", "KHR_materials_pbrSpecularGlossiness"]))

    def test_a_file_has_to_be_said_in_full(self):
        said = {"oak": {"is": "wood", "like": "wood"}}
        for g, *words in (
            ([{"name": "oak"}, {"name": "elm"}], "f.gltf: nothing says what it is, for these materials: elm", 'Add a line for each to x.txt, such as "elm is=plain like=stone"'),
            ([{"name": "oak"}, {"name": "elm", "extras": {"is": "wood"}}], "nothing says what it sounds like, for these materials: elm"),
            ([{"name": "oak"}, {}], "number 1, which has no name"),
            ([{"name": "oak"}, {"name": "elm", "extras": {"is": "tree", "like": "wood"}}], '"tree" is no word for what the material elm of f.gltf is'),
            ([{"name": "oaks", "extras": {"is": "wood", "like": "wood"}}], "x.txt has names that are not in f.gltf: oak", "Most like oak are: oaks"),
        ):
            with self.subTest(words[0]), self.refused(*words):
                facts.tell_all({"materials": g}, said, "f.gltf", "x.txt")

    def test_glass_that_one_looks_through_does_not_glow(self):
        for light in ({"emissiveFactor": [1, 1, 1]}, {"extensions": {"KHR_materials_diffuse_transmission": {}}}):
            with self.subTest(light), self.refused("f.gltf: globe is glass", "Say is=plain in x.txt"):
                facts.tell_all({"materials": [{"name": "globe"} | light]}, {"globe": {"is": "glass", "like": "glass"}}, "f.gltf", "x.txt")
        facts.tell_all({"materials": [{"name": "globe", "emissiveFactor": [0, 0, 0]}]}, {"globe": {"is": "glass", "like": "glass"}}, "f.gltf", "x.txt")

    def test_a_list_that_is_not_there(self):
        with self.refused("there is no list kitchen, only", "cafe", "props", "street"):
            facts.read("kitchen")

    def test_facts_go_into_files_that_are_there(self):
        self.patch(facts, "read", return_value=facts.parse("oak is=wood like=wood\nelm is=trunk like=wood", "x.txt"))
        old = {"asset": {"version": "2.0", "generator": "Blender"}, "nodes": [{"name": "a"}]}
        one, two = self.folder / "one.gltf", self.folder / "two.gltf"
        for path, name in ((one, "oak"), (two, "elm")):
            path.write_text(json.dumps(old | {"materials": [{"name": name}]}))
        facts.main("street", [one, two])
        self.assertEqual(json.loads(one.read_text()), old | {"materials": [{"name": "oak", "extras": {"is": "wood", "like": "wood"}}]})
        with self.refused("tools/facts_street.txt has names that are in none of the files: elm"):
            facts.main("street", [one])

    def test_a_part_for_a_model_that_is_not_there(self):
        text = "\n[cup]\nglaze is=plain like=ceramic\n"
        self.assertEqual(list(facts.parse(text, "x.txt", ("cup", "jug"))), ["", "cup"])
        with self.refused("x.txt:2: there is no model cup, only jug, vase"):
            facts.parse(text, "x.txt", ("jug", "vase"))
        with self.refused("x.txt:2: there is no model cup, since this list is about one scene"):
            facts.parse(text, "x.txt", ())
        self.patch(facts, "read", return_value=facts.parse("oak is=wood like=wood\n[cup]\n", "x.txt"))
        with self.refused("tools/facts_street.txt has a part for cup, and the files are street"):
            facts.main("street", [self.folder / "street.gltf"])

    def test_every_list_can_be_read(self):
        for path in facts.HERE.glob("facts_*.txt"):
            name = path.stem.removeprefix("facts_")
            self.assertTrue(any(facts.read(name, props.PROPS if name == "props" else ()).values()), path)

    def test_the_words_are_those_of_the_engine(self):
        matters, sounds = facts.engine_words()
        self.assertTrue(matters and sounds)
        self.assertEqual(set(matters), set(facts.MATERIALS))
        self.assertEqual(set(sounds), set(facts.SOUNDS))

    def test_the_things_of_props_and_bases_are_words(self):
        for name, kind in props.THINGS.items():
            facts.node(kind, name)
        with self.refused('"lamp" is no word for what the node x is', "lamp_post"):
            facts.node("lamp", "x")


class Lists(Case):
    """What tools/scenery.py reads about a scene of others."""

    def test_what_is_wrong_in_a_list_is_said_with_its_line(self):
        held, lamp = {"of": {"leaf": 0.1}, "held_by": "middle"}, {"nodes": {"lamp": 1}, "glass": "pane", "bulb": "wire", "material": {"name": "bulb"}}
        for said, line, *words in (
            ({"leafs": {}}, 2, 'the list has "leafs", which nothing reads', "leaves, hems, lit"),
            ({"scene": {"strat": [0, 0]}}, 3, '"scene" has "strat"', "start, props, outside"),
            ({"materials": {"stones": {"stones": "cobble"}, "oak": {"gleam": 1}}}, 7, '"oak" of "materials" has "gleam"', "glow, stones, is, like"),
            ({"nodes": {"pot": {"count": 1, "below": {"leaf": {"wind": {"moves": "leans", "stif": 1}}}}}}, 9, '"wind" of "leaf" of "below" of "pot" of "nodes" has "stif"', "moves, root, axis, reach, stiff"),
            ({"nodes": {"pot": {"cout": 1}}}, 4, '"pot" of "nodes" has "cout"', "count, below, up, is"),
            ({"nodes": {"chair": {"count": 2, "up": "x"}}}, 5, '"chair" of "nodes" has "up" "x". It can be "z"'),
            ({"nodes": {"chair": {"seat": {"high": 0.4}}}}, 5, '"seat" of "chair" of "nodes" has "high"', "height"),
            ({"leaves": {"hedge": held | {"coore": 1.9}}}, 8, '"hedge" of "leaves" has "coore"', "of, held_by, count, core"),
            ({"leaves": {"hedge": {"of": {"leaf": 0.1}}}}, 3, '"hedge" of "leaves" does not say held_by'),
            ({"leaves": {"hedge": held | {"held_by": "midle"}}}, 7, '"hedge" is held by "midle"', "middle, foot"),
            ({"hems": {"awning": {"of": "cloth", "first": 0}}}, 3, '"awning" of "hems" does not say along'),
            ({"lit": {"house": {"of": "curtain", "brigt": [1]}}}, 5, '"house" of "lit" has "brigt"', "of, dim, some, bright"),
            ({"lit": {"house": {"of": "curtain"}}}, 3, '"house" of "lit" does not say which', "dim, some, bright"),
            ({"lamps": [lamp, lamp | {"outter": True}]}, 22, '"lamps" has "outter"', "outer"),
            ({"lamps": [lamp | {"material": {"name": "bulb", "extras": {"shine": "x"}}}]}, 12, '"extras" of "material" of "lamps" has "shine"', "shines"),
            ({"rests": {"nodes": [], "off": []}}, 4, '"rests" has "off"', "nodes, of"),
        ):
            with self.subTest(said), self.refused(f"x.json:{line}: ", *words):
                scenery.check(json.dumps(said, indent=2), "x.json")
        with self.refused("x.json: oak is there twice in one place"):
            scenery.check('{"materials": {"oak": {}, "oak": {}}}', "x.json")

    def test_a_line_is_found_where_the_same_name_is_elsewhere(self):
        text = '{"a": {"b": {"c": "b"}},\n "b": [{"c": 1},\n  {"b": 2, "c":\n 3}],\n "c": 4}'
        for way, line in (((), 1), (("a",), 1), (("b",), 2), (("b", 1), 3), (("b", 1, "c"), 3), (("c",), 5)):
            self.assertEqual(scenery.line_of(text, way), line, way)

    def test_axes_are_turned_where_the_list_says_which_goes_up(self):
        half = 0.5 ** 0.5
        path = self.folder / "room.gltf"
        path.write_text(json.dumps({"buffers": [], "nodes": [
            {"name": "chair", "rotation": [-half, 0, 0, half], "translation": [5, 0, 1], "scale": [1, 2, 3], "children": [1]},
            {"name": "legs", "rotation": [0, half, 0, half], "translation": [1, 2, 3]},
        ]}))
        seat = {"at": [0, 0, 0], "heading": 180, "height": 0.5}
        for said, up in (({"seat": seat}, (0, 0, 1)), ({"seat": seat, "up": "z"}, (0, 1, 0)), ({"loose": True, "up": "z"}, (0, 1, 0))):
            with self.subTest(said):
                s = scenery.Scene(path, 1.0)
                legs = s.world(1)
                scenery.add_nodes(s, {"chair": said}, {})
                np.testing.assert_allclose(scenery.up_in(s, 0), up, atol=1e-12)
                np.testing.assert_allclose(s.world(1), legs, atol=1e-12)
                self.assertEqual(s.g["nodes"][0]["extras"], {k: v for k, v in said.items() if k != "up"})

    def test_the_lists_in_the_repository(self):
        for path in (scenery.HERE / "labels").glob("*.json"):
            self.assertTrue(scenery.check(path.read_text(), path.name))
        for name, folder in (("street", "labels"), ("moss", "labels/stones")):
            with self.refused(f"there is no list {name} in tools/{folder}, only "):
                scenery.listed(name, scenery.HERE / folder)

    def test_the_fields_are_those_of_the_engine(self):
        """What a list can say is what the engine reads, but for the pictures of a material."""
        text = "".join((facts.ENGINE / "scene" / f).read_text() for f in ("gltf.blood", "told.blood"))

        def fields(name):
            body = re.sub(r"///.*", "", re.search(rf"struct {name} \{{(.*?)\}}", text, re.S)[1])
            return {k for k, kind in re.findall(r"(\w+): (\w+(?:<\w+>)?)", body) if kind != "Option<GTextureRef>"}

        for name, ours in (("GSceneExtras", scenery.OF_SCENE), ("GMaterialExtras", scenery.OF_MATERIAL), ("GNodeExtras", scenery.OF_NODE), ("GWind", scenery.INSIDE["wind"]), ("GSeat", scenery.INSIDE["seat"]), ("GBody", scenery.INSIDE["alive"])):
            self.assertEqual(fields(name), set(ours), name)
        levels = re.search(r"const LITS: .*?= \[(.*?)\]", text)[1]
        self.assertEqual(tuple(re.findall(r'"(\w+)"', levels)), scenery.LEVELS)


class Models(Case):
    """Models of others, as tools/props.py reads them."""

    def file(self, material, primitive=None):
        g = Gltf("test")
        p = box(None, (0, 0, 0), (1, 1, 1))
        g.g |= {"materials": [{"name": "body"} | material], "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "hull", "mesh": 0}]}
        g.g["meshes"] = [{"primitives": [{"attributes": {"POSITION": g.floats(p.pos, "VEC3", {"min": [0, 0, 0], "max": [1, 1, 1]})}, "indices": g.add(p.tris.astype(np.uint32).ravel(), "SCALAR", 5125), "material": 0} | (primitive or {})]}]
        g.save(self.folder / "model.gltf")
        return self.folder / "model.gltf"

    def test_metal_and_normal_maps_are_said_by_name(self):
        shiny = {"extensions": {"KHR_materials_pbrSpecularGlossiness": {"specularFactor": [0.9, 0.8, 0.7], "glossinessFactor": 0.75}}}
        path = self.file(shiny)
        with self.refused("a car: the file has only the color of the shine of body", "Say in `metal`"):
            props.read_model(path, "a car")
        with self.refused("a car: there is no material with a color for its shine called hood. The file has body"):
            props.read_model(path, "a car", {"body": 1, "hood": 0})
        with self.refused("a car: body has no picture of its shine", "not (0.1, 0.3)"):
            props.read_model(path, "a car", {"body": (0.1, 0.3)})
        with self.refused("a car: there is no material with a normal map called body"):
            props.read_model(path, "a car", {"body": 1}, ("body",))
        for wrong in ("steel", (0.3, 0.1), (0.1,), (0.1, 30)):
            with self.subTest(wrong), self.refused(f"a car: `metal` says {wrong!r} for body. It can be 1, 0 or two numbers"):
                props.read_model(path, "a car", {"body": wrong})
        metal, paint = (props.read_model(path, "a car", {"body": m})[0].look for m in (1, 0))
        self.assertEqual((metal.metal, paint.metal, metal.rough), (1, 0, 0.25))
        np.testing.assert_allclose(metal.base, (0.9, 0.8, 0.7))
        np.testing.assert_allclose(paint.base, (1, 1, 1))

    def test_two_numbers_say_where_a_picture_shows_metal(self):
        # These give back 0.10, 0.22 and 0.40 of the light.
        shine = props.Image.fromarray(np.uint8([[(v, v, v, 255) for v in (89, 128, 168)]]))
        self.patch(props.Image, "open", side_effect=lambda *_: shine)
        path = self.file({"extensions": {"KHR_materials_pbrSpecularGlossiness": {"specularGlossinessTexture": {"index": 0}}}}, {"attributes": {"POSITION": 0, "TEXCOORD_0": 0}})
        path.write_text(json.dumps(json.loads(path.read_text()) | {"images": [{"bufferView": 0}], "textures": [{"source": 0}]}))
        for said, metal in ((0, (0, 0, 0)), (1, (1, 1, 1)), ((0.12, 0.32), (0, 0.5, 1)), ((0.3, 0.5), (0, 0, 0.5))):
            with self.subTest(said):
                (part,) = props.read_model(path, "a car", {"body": said})
                np.testing.assert_allclose(np.asarray(part.look.orm)[0, :, 2] / 255, metal, atol=0.02)

    def test_a_mesh_without_a_material_or_triangles(self):
        path = self.file({})
        g = json.loads(path.read_text())
        del g["meshes"][0]["primitives"][0]["material"]
        path.write_text(json.dumps(g))
        with self.refused("a car: the node hull has a mesh without a material"):
            props.read_model(path, "a car")
        with self.refused("a car: the node hull has points, lines or strips"):
            props.read_model(self.file({}, {"mode": 1}), "a car")

    def told(self, material, primitive=None, **more):
        """What is said about a file while it is read. `more` goes into the file."""
        path = self.file(material, primitive)
        path.write_text(json.dumps(json.loads(path.read_text()) | more))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            props.read_model(path, "a car")
        return out.getvalue()

    def test_what_a_file_has_and_nobody_takes_is_said(self):
        spot = {"attributes": {"POSITION": 0, "TEXCOORD_0": 0}}
        images = {"images": [{"bufferView": 0}], "textures": [{"source": 0}]}
        self.patch(props.Image, "open", side_effect=lambda *_: props.Image.new("RGB", (4, 4)))
        self.assertEqual(self.told({}), "")
        self.assertEqual(self.told({"normalTexture": {"index": 0, "scale": 1}, "emissiveFactor": [0, 0, 0], "alphaCutoff": 0.5}, spot, **images), "")
        for material, what in (
            ({"emissiveFactor": [1, 0, 0]}, "emissiveFactor"), ({"emissiveFactor": [1, 1, 1], "emissiveTexture": {"index": 0}}, "emissiveTexture"),
            ({"occlusionTexture": {"index": 0}}, "occlusionTexture"), ({"normalTexture": {"index": 0, "scale": 0.5}}, "scale of normalTexture"),
            ({"alphaMode": "MASK", "alphaCutoff": 0.2}, "alphaCutoff"), ({"alphaMode": "BLEND", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 0.3]}}, "alpha of the color"),
            ({"pbrMetallicRoughness": {"baseColorTexture": {"index": 0, "texCoord": 1}}}, "texCoord"),
            ({"pbrMetallicRoughness": {"baseColorTexture": {"index": 0, "extensions": {"KHR_texture_transform": {"scale": [2, 2]}}}}}, "KHR_texture_transform"),
            ({"extensions": {"KHR_materials_sheen": {}}}, "KHR_materials_sheen"),
        ):
            with self.subTest(what):
                self.assertEqual(self.told(material, spot, **images), f"a car, {self.folder / 'model.gltf'}: left out: {what} of 1 material\n")
        self.assertIn("left out: targets of 1 mesh, COLOR_0 of 1 mesh; 1 mesh without TEXCOORD_0", self.told({"normalTexture": {"index": 0}}, {"attributes": {"POSITION": 0, "COLOR_0": 0}, "targets": [{}]}, **images))
        self.assertIn("left out: skin of 1 node, 2 animations\n", self.told({}, nodes=[{"name": "hull", "mesh": 0, "skin": 0}], animations=[{}, {}]))

    def model(self, parts, **more):
        self.patch(props, "fetch", return_value=[None])
        self.patch(props, "read_model", side_effect=lambda *_: [props.Part(p.look, p.pos, p.nor, p.uv, p.tris, p.node) for p in parts])
        return props.Model("a car", "someone", "", [], "0" * 64, **more)

    def test_names_that_a_model_does_not_have(self):
        parts = [box(props.Look("paint"), (0, 0, 0), (1, 1, 1), "hull")]
        for more in ({"only": ("tin",)}, {"drop": ("tin",)}, {"looks": {("paint", "tin"): props.solid}}):
            with self.subTest(more), self.refused("a car: there is no part made of tin. The file has paint"):
                self.model(parts, **more).parts()
        with self.refused("a car: there is no node or material hub. The file has hull, paint"):
            self.model(parts, wheels=[(("hub",), None)]).parts()

    def test_what_lets_light_through_says_how(self):
        parts = [box(props.Look("window", kind="cover"), (0, 0, 0), (1, 1, 1))]
        for picture in (None, props.Image.new("RGB", (4, 4))):
            parts[0].look.color = picture
            with self.refused("a car: window lets light through, and no picture says where", "`glass`, `pane(COLOR)` or `solid`"):
                self.model(parts).parts()
        self.assertEqual(self.model(parts, looks={"window": props.pane((0.5, 0.5, 0.5))}).parts()[0].look.kind, "glass")

    def test_triangles_to_leave_out_are_said_by_node(self):
        parts = [box(props.Look("glass"), (0, 0, 0), (1, 1, 1), "window")]
        with self.refused("the list of triangles: there is no node door. The file has window"):
            props.without(parts, {"door": [(0, 1)]})
        self.assertEqual(len(props.without(parts, {"window": [(0, 1), (4, 6)]})[0].tris), 7)


class Written(Case):
    """Props as they are written."""

    def setUp(self):
        super().setUp()
        self.patch(props, "OUT", self.folder / "assets/props")
        self.patch(facts, "read", return_value={"": {}, "car_red": {"tire": {"is": "plain", "like": "rubber"}, "paint": {"is": "plain", "like": "metal"}}, "beer": {"glass": {"is": "glass", "like": "glass"}}})

    def car(self):
        """A car with a node for the wheels of each axle."""
        tire, paint = props.Look("tire"), props.Look("paint")
        parts = [box(paint, (-0.8, 0.2, -2), (0.8, 1.4, 2), "hull")]
        for node, z in (("front", -1.2), ("rear", 1.3)):
            for x in (-0.7, 0.7):
                parts.append(box(tire, (x - 0.1, 0, z - 0.3), (x + 0.1, 0.6, z + 0.3), node))
        return props.with_wheels(parts, [*props.pair("front"), *props.pair("rear")], "a car")

    def written(self, name, parts):
        props.write(name, parts, 64, None, 0.0)
        return json.loads((props.OUT / name / f"{name}.gltf").read_text())

    def test_each_wheel_is_a_node_with_its_number(self):
        g = self.written("car_red", self.car())
        car, *wheels = g["nodes"]
        self.assertEqual((car["name"], car["extras"], car["children"]), ("car_red", {"is": "car"}, [1, 2, 3, 4]))
        self.assertEqual([w["extras"] for w in wheels], [{"wheel": n} for n in range(4)])
        np.testing.assert_allclose([w["translation"] for w in wheels], [(x, 0.3, z) for z in (-1.2, 1.3) for x in (-0.7, 0.7)], atol=1e-6)
        for w in wheels:
            (p,) = g["meshes"][w["mesh"]]["primitives"]
            self.assertEqual(g["materials"][p["material"]]["name"], "car_red_tire")
            np.testing.assert_allclose(g["accessors"][p["attributes"]["POSITION"]]["min"], (-0.1, -0.3, -0.3), atol=1e-6)
        self.assertEqual([m["name"] for m in g["materials"]], ["car_red_paint", "car_red_tire"])

    def test_wheels_by_material_and_by_runs_of_triangles(self):
        tire = props.Look("tire")
        bike = props.merged([box(tire, (-0.1, 0, z - 0.3), (0.1, 0.6, z + 0.3)) for z in (-0.5, 0.5)])
        for wheels in ([(("tire",), "front"), (("tire",), "back")], [(("tire",), [(0, 11)]), (("tire",), [(12, 23)])]):
            parts = props.with_wheels(bike, wheels, "a bicycle")
            self.assertEqual([(p.wheel, len(p.tris)) for p in parts], [(0, 12), (1, 12)])
            self.assertTrue(parts[0].pos[parts[0].tris][..., 2].max() < 0 < parts[1].pos[parts[1].tris][..., 2].min())
        with self.refused("a bicycle: its nodes have nothing for the wheel 1"):
            props.with_wheels(bike, [(("tire",), None), (("tire",), [(24, 30)])], "a bicycle")

    def test_a_prop_that_no_list_has(self):
        with self.refused("tools/facts_props.txt says nothing about moped", "Add [moped] and below it what its materials are: tire"):
            props.write("moped", [box(props.Look("tire"), (0, 0, 0), (1, 1, 1))], 64, None, 0.0)

    def test_what_props_weigh_and_sound_like(self):
        self.patch(props, "WEIGHTS", {"cup": (0.2, None), "bag": (1, "wool")})
        self.assertEqual(props.weight("cup", {"ceramic"}), {"kg": 0.2})
        with self.refused("cup is made of ceramic, metal", "Say in WEIGHTS"):
            props.weight("cup", {"metal", "ceramic"})
        with self.refused("WEIGHTS says that bag is made of wool, and its materials are fabric"):
            props.weight("bag", {"fabric"})

    def test_a_vessel_is_of_solid_glass(self):
        self.assertIs(self.written("beer", [box(props.Look("glass", kind="glass", depth=0.1), (0, 0, 0), (1, 1, 1))])["nodes"][0]["extras"]["vessel"], True)
        with self.refused("beer is in VESSELS, and none of its materials is solid glass"):
            self.written("beer", [box(props.Look("glass", kind="glass"), (0, 0, 0), (1, 1, 1))])

    def test_the_tables_name_the_same_props(self):
        for table, change, *words in (
            ("THINGS", {"spaceship": "item"}, "THINGS and PROPS have not the same names", "spaceship"),
            ("WEIGHTS", {"car_red": (900, "metal")}, "WEIGHTS has to have all things that can be pushed or carried", "car_red"),
        ):
            with mock.patch.dict(getattr(props, table), change), self.refused(*words):
                props.main()
        with mock.patch.object(sys, "argv", ["props.py", "spaceship"]), self.refused("there is no prop called spaceship, only"):
            props.main()

    def test_the_cafe_takes_a_car_with_its_wheels(self):
        self.written("car_red", self.car())
        self.patch(honore, "ROOT", self.folder)
        self.patch(honore, "OUT", self.folder / "assets/honore")
        s = honore.Scene()
        with self.refused("car_red has no material car_red_roof to paint. It has car_red_paint, car_red_tire"):
            s.prop("car_red", (0, 0, 0), 0, paint={"roof": {"rough": 0.1}})
        with self.refused("the paint of car_red says dull, which nothing reads. It can say color, glow"):
            s.prop("car_red", (0, 0, 0), 0, paint={"paint": {"dull": 0.1}})
        self.assertEqual([s.prop("car_red", (x, 0, 0), 90, paint={"paint": {"rough": 0.1}}) for x in (0, 5)], ["car_red", "car_red_2"])
        nodes = s.g.g["nodes"]
        self.assertEqual([n["name"] for n in nodes[5:]], ["car_red_2", *(f"car_red_2_wheel_{n}" for n in range(4))])
        self.assertEqual(nodes[5]["children"], [6, 7, 8, 9])
        self.assertFalse(any("extras" in n for n in nodes[6:]))
        self.assertEqual([n["mesh"] for n in nodes[:5]], [n["mesh"] for n in nodes[5:]])
        with mock.patch.object(facts, "tell_all"), self.quiet():
            s.save()
        g = json.loads((honore.OUT / "honore.gltf").read_text())
        self.assertEqual(g["scenes"][0]["nodes"], [0, 5])
        car, other = base_things.things_of(g, "honore.gltf")
        self.assertEqual((car["object"], car["kind"], other["object"]), ("car_red", "car", "car_red_2"))
        np.testing.assert_allclose([car[k] for k in ("wide", "deep", "low", "high")], (1.6, 4, 0, 1.4), atol=1e-6)


class Cafe(Case):
    def scene(self):
        self.patch(honore, "OUT", self.folder)
        return honore.Scene()

    def test_nodes_say_what_they_are_and_have_names_of_their_own(self):
        s = self.scene()
        with self.refused('"lantern" is no word for what the node lamp is', "lamp_post"):
            s.node("lamp", 0, "lantern")
        self.assertEqual([s.node("cup", 0, "item", on="table"), s.node("cup", 0, "item")], ["cup", "cup_2"])
        self.assertEqual([n["extras"] for n in s.g.g["nodes"]], [{"is": "item", "on": "table"}, {"is": "item"}])
        s.node("cup_2", 0, "item")
        with self.refused("these nodes have the same name: cup_2"):
            s.save()

    def test_materials_say_how_rough_they_are_and_nothing_unknown(self):
        self.patch(honore, "MATERIALS", {
            "tin": {"color": (1, 1, 1), "roughh": 0.5}, "zinc": {"color": (1, 1, 1), "metal": 1},
            "lead": {"rough": 0.5, "maps": {"normal": "dents"}}, "gold": {"rough": 0.5, "maps": {"color": "gold", "metal": "gold"}},
        })
        s = self.scene()
        with self.refused("the material tin says roughh, which nothing reads. It can say", "color", "rough"):
            s.material("tin")
        with self.refused("the material zinc does not say how rough it is"):
            s.material("zinc")
        with self.refused("the material lead does not say which color it has"):
            s.material("lead")
        with self.refused("the material gold has a picture for metal, which nothing reads. There can be one for color, glow, normal, shine"):
            s.material("gold")

    def test_lamps_give_the_light_that_the_tables_say(self):
        self.assertAlmostEqual(np.dot(honore.honore_night.glow(2500, 6000), (0.2126, 0.7152, 0.0722)), 6, places=1)
        self.patch(honore, "MATERIALS", {"neon": {"color": (0.8, 0.8, 0.8), "rough": 0.6, "glow": (18, 9, 1.8), "shines": "night"}})
        s = self.scene()
        s.material("neon")
        (m,) = s.g.g["materials"]
        np.testing.assert_allclose(m["emissiveFactor"], (1, 0.5, 0.1))
        self.assertEqual((m["extensions"], m["extras"]), ({"KHR_materials_emissive_strength": {"emissiveStrength": 18}}, {"shines": "night"}))

    def test_a_window_says_what_is_behind_it(self):
        pane = Bag()
        pane.box("pane", Frame((0, 0, 0), (1, 0, 0), (0, 1, 0)), (0, 1), (0, 1), (0, 0.01))
        with self.refused("behind a window is no 'office'. Say one of: home, shop, dark"):
            honore_facades.inner_pane(Bag(), "office", pane)

    def test_a_shop_is_wide_enough_for_its_door(self):
        def windows(wide, **more):
            """Where the front of a shop has glass."""
            self.patch(honore_quarter, "SHOWN", {})
            honore_quarter.shop_front(Bag(), Frame((0, 0, 0), (1, 0, 0), (0, 0, 1)), (0, wide), 4.0, "cheese", np.random.default_rng(1), **more)
            return [(round(x0, 2), round(x1, 2)) for _, x0, x1, _ in honore_quarter.SHOWN.get("cheese", [])]

        self.assertEqual([windows(3, door=k) for k in (0, 1, None)], [[(1.22, 2.76)], [(0.24, 1.78)], [(0.24, 2.76)]])
        for more in ({"door": 0}, {"door": 1}, {}):
            with self.subTest(more), self.refused("the front of the shop cheese is 2.60 m wide, and with a door it needs 2.68 m", '"door": None'):
                windows(2.6, **more)
        self.assertEqual([windows(2.6, door=None), windows(2.6, shut=True)], [[(0.24, 2.36)], []])
        with self.refused("the door of the shop cheese is 'left'. It can be 0 for the left end, 1 for the right end, or None"):
            windows(3, door="left")

    def test_leaves_and_hems_say_what_holds_them(self):
        b = Bag()
        b.quad("leaf", (0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), pivot=(0, 0.5, 0))
        b.quad("leaf", (2, 0, 0), (3, 0, 0), (3, 1, 0), (2, 1, 0))
        # A quarter turn about y, so that x becomes -z.
        turned = Bag().take(b, np.array([(0, 0, 1), (0, 1, 0), (-1, 0, 0)]), move=(5, 0, 0), size=2.0).merged()["leaf"]
        np.testing.assert_allclose(turned.pivot, [(5, 1, 0)] * 4 + [tuple(p) for p in turned[0][4:]])
        self.assertIsNone(turned.along)
        with self.assertRaisesRegex(ValueError, "3 vertices are held at 2 points"):
            b.add("leaf", np.zeros((3, 3)), np.zeros((3, 3)), np.zeros((3, 2)), [(0, 1, 2)], np.zeros((2, 3)))

        # Its front is the line z = 0, and the street in front of it is on the side of z.
        shop = Bag()
        honore_quarter.awning(shop, Frame((0, 0, 0), (1, 0, 0), (0, 0, 1)), (0, 4), 3.0, "awning_green")
        cloth = shop.merged()["awning_green"]
        hangs = (cloth.along != 0).any(1)
        self.assertTrue(0 < hangs.sum() < len(hangs))
        np.testing.assert_allclose(cloth.pivot[~hangs], cloth[0][~hangs])
        np.testing.assert_allclose(cloth.pivot[hangs][:, 1], 3.0 - 0.52)
        # The street is to the left of the held edge.
        np.testing.assert_allclose(np.cross((0, 1, 0), cloth.along[hangs]), [(0, 0, 1)] * hangs.sum())

        s = self.scene()
        self.patch(facts, "tell_all")
        s.node("shop", s.mesh(shop), "fixed")
        with self.quiet():
            s.save()
        g = json.loads((self.folder / "honore.gltf").read_text())
        has = {g["materials"][p["material"]]["name"]: sorted(k for k in p["attributes"] if k.startswith("_")) for p in g["meshes"][0]["primitives"]}
        self.assertEqual(has, {"awning_green": ["_ALONG", "_PIVOT"], "steel": []})

    def test_leaves_of_trees_and_bushes_hang_on_their_stems(self):
        for bag, names in ((honore_street.plane_tree(1, leaves=300), ("leaf_gold", "leaf_green", "leaf_brown")), (honore_street.planter(1, "flower_red"), ("leaf_box", "flower_red"))):
            for name, piece in bag.merged().items():
                self.assertEqual(piece.pivot is not None, name in names, name)
                if name in names:
                    leaves, stems = piece[0].reshape(-1, 4, 3), piece.pivot.reshape(-1, 4, 3)
                    self.assertTrue((stems == stems[:, :1]).all())
                    self.assertLess(np.linalg.norm(leaves - stems, axis=2).max(), 0.2)

    def test_guests_sit_on_chairs_at_tables(self):
        s = self.scene()
        self.patch(honore.seats, "clear", side_effect=lambda folder, person, place: place)
        self.patch(honore.Scene, "prop", return_value="prop")
        with self.quiet():
            honore.furniture(s)
            honore.honore_night.furnish(s, honore.CAFE, honore.table_model)
        s.people()
        nodes = {n["name"]: n.get("extras", {}) for n in s.g.g["nodes"]}
        sitting = {name: x for name, x in nodes.items() if "sits" in x}
        self.assertEqual(set(sitting), set(honore.AT_TABLE) | set(honore.honore_night.AT_TABLE.values()))
        self.assertEqual(len({x["chair"] for x in sitting.values()}), len(sitting))
        for name, x in sitting.items():
            self.assertIs(nodes[nodes[x["chair"]]["seat"]["table"]]["table"], True, name)
        # Everyone sits where their chair says it, and can reach their table, which is not behind them.
        at = {n["name"]: np.array(n["translation"]) for n in s.g.g["nodes"]}
        for name, x in sitting.items():
            chair = next(n for n in s.g.g["nodes"] if n["name"] == x["chair"])
            _, sin, _, cos = chair["rotation"]
            front = np.array([-2 * sin * cos, 0, -(cos * cos - sin * sin)])
            behind = chair["extras"]["seat"]["at"][2]
            self.assertLess(np.linalg.norm(at[name] - (at[x["chair"]] - front * behind)), 0.09, name)
            to = at[nodes[x["chair"]]["seat"]["table"]] - at[name]
            self.assertGreater(front @ to, 0, name)
            self.assertLess(np.linalg.norm(to), 1.1, name)

        with mock.patch.dict(honore.AT_TABLE, clear=True), self.refused("AT_TABLE in tools/honore.py has to say of each guest who sits", "hood"):
            honore.furniture(s)
        s.chairs.clear()
        with self.refused("hood sits, and no chair is for them"):
            s.people()

    def test_a_scan_says_where_it_breathes(self):
        s = self.scene()
        self.patch(honore_people, "SCANNED", [("someone", (0, 1), 90)])
        with mock.patch.object(s, "borrow", return_value=(0, {}, [])), self.refused("assets/scans/someone/someone.gltf does not say in the `alive` of its node", "uv run tools/scans.py someone"):
            s.scans()
        s.models.clear()
        body = {"hips": [0, 1, 0], "neck": [0, 1.5, 0]}
        with mock.patch.object(s, "borrow", return_value=(0, {"alive": body}, [])):
            s.scans()
        self.assertEqual(s.g.g["nodes"][-1]["extras"], {"alive": body})

    def test_hair_is_known_by_its_layer(self):
        self.patch(seats, "load_gltf", return_value=({"skins": [{"joints": [], "inverseBindMatrices": 0}], "meshes": [{"primitives": [{"material": 0}]}], "materials": [{"name": "strands"}]}, None, lambda a: np.zeros((0, 16))))
        self.patch(seats.poses, "Clip", return_value=mock.Mock(times=np.zeros(1)))
        self.patch(seats.poses, "Body")
        (self.folder / "someone").mkdir()
        with self.refused("someone.gltf does not say in the `layer` of its material strands"):
            seats.body(self.folder, {"figure": "someone", "clip": "sits", "time": 0})

    def test_a_front_has_shops_and_what_is_listed(self):
        b, f, look = Bag(), Frame((0, 0, 0), (1, 0, 0), (0, 0, 1)), honore_quarter.SAND
        rng = np.random.default_rng(0)
        with self.refused("a front has a 'windw'", "door, gate, window, wall, bread, books"):
            honore_quarter.ground_floor(b, f, 9.0, (("wall", 2.0), ("windw", 2.4)), look, rng)
        with self.refused("a door of a front says color", "It can say paint"):
            honore_quarter.ground_floor(b, f, 9.0, (("door", 2.0, {"color": "gate_red"}),), look, rng)
        with self.refused("a wall of a front says paint", "It can say nothing"):
            honore_quarter.ground_floor(b, f, 9.0, (("wall", 2.0, {"paint": "gate_red"}),), look, rng)
        honore_quarter.ground_floor(b, f, 9.0, (("wall", 2.0), ("window", 2.4), ("door", 2.0, {"paint": "gate_red"})), look, rng)

    def test_letters_that_nobody_listed(self):
        with self.refused("there are no letters 'Chalkduster', only", "gelasio"):
            honore_textures.font(20, "Chalkduster")


class Frames(Case):
    """The frames that games/after_hours hangs its paintings in."""

    def file(self, canvas="gold_canvas", picture={"baseColorTexture": {"index": 0}}):
        return {
            "nodes": [{"name": "gold", "mesh": 0}, {"name": canvas, "mesh": 1}], "meshes": [{"primitives": [{"material": m}]} for m in (0, 1)],
            "materials": [{"pbrMetallicRoughness": {}}, {"pbrMetallicRoughness": picture}], "textures": [{"source": 4}],
        }

    def test_parts_are_found_by_their_names(self):
        self.assertEqual(after_hours.frame_parts(self.file(), "gold"), (0, 1, 4))
        with self.refused("the model gold has no node gold_canvas, only gold, picture"):
            after_hours.frame_parts(self.file("picture"), "gold")
        with self.refused("the canvas of gold has no picture"):
            after_hours.frame_parts(self.file(picture={}), "gold")


class Fetched(Case):
    """What tools/after_hours.py gets from Poly Haven."""

    def test_each_file_says_what_it_is_made_of(self):
        self.patch(after_hours, "CACHE", self.folder)
        make = self.patch(after_hours.subprocess, "run", side_effect=lambda *_, **__: (self.folder / "game/assets/chandelier_01").mkdir(parents=True))
        self.assertEqual(after_hours.from_poly_haven("Chandelier_01"), self.folder / "game/assets/chandelier_01")
        self.assertEqual(make.call_args.args[0][1:4], ["make", "polyhaven:Chandelier_01", "like=metal"])
        with self.refused("nothing says what oak_veneer_01 is made of", "ONLY_PARTS in tools/after_hours.py", "diagonal_parquet"):
            after_hours.from_poly_haven("oak_veneer_01")

    def test_the_words_are_those_of_make(self):
        words = re.search(r"const LIKE_WORDS: .*?= \[(.*?)\]", (after_hours.ROOT / "app/make.blood").read_text())[1]
        self.assertLessEqual(set(after_hours.FILES.values()), set(re.findall(r'"(\w+)"', words)))
        self.assertLessEqual({source for source, *_ in after_hours.RECOLORED.values()}, set(after_hours.FILES))


class Things(Case):
    """The lists of what a place can take away, assets/bases/*_things.jsonl."""

    ROW = '  ["chair", "chair_1", 1, 2, 0.5, 0.5, 0, 0.9, 90, ["cup", 1, 2, 0.1, 0.1, 0.4, 0.5, 0]]'

    def scene(self, *nodes):
        g = Gltf("test")
        at = g.floats(CORNERS, "VEC3", {"min": [0, 0, 0], "max": [1, 1, 1]})
        return g.g | {"meshes": [{"primitives": [{"attributes": {"POSITION": at}}]}], "nodes": [{"name": name, "mesh": 0, "extras": extras} for name, extras in nodes]}

    def test_things_come_from_what_nodes_say(self):
        g = self.scene(("house", {"is": "fixed"}), ("table", {"is": "table"}), ("tray", {"is": "item", "on": "table"}), ("cup", {"is": "item", "on": "tray"}), ("coin", {"is": "item"}))
        (table,) = base_things.things_of(g, "x.gltf")
        self.assertEqual((table["object"], [w["object"] for w in table["with"]]), ("table", ["tray", "cup"]))
        text = base_things.text_of("x", [table])
        base_things.check(text, "x_things.jsonl", {"table", "tray", "cup"})
        self.assertIn('["table", "table", 0.5, 0.5, 1, 1, 0, 1, 0, ["tray", 0.5, 0.5, 1, 1, 0, 1, 0], ["cup", ', text)

    def test_a_scene_that_says_too_little(self):
        for node, *words in (
            (("lamp", {}), "x.gltf: the node lamp does not say what it is", "Give it extras.is, one of: fixed, item"),
            (("lamp", {"is": "lantern"}), '"lantern" is no word for what the node lamp of x.gltf is'),
            (("cup", {"is": "item", "on": "desk"}), "x.gltf: cup is on desk, and there is no such node"),
        ):
            with self.subTest(words[0]), self.refused(*words):
                base_things.things_of(self.scene(node), "x.gltf")

    def test_what_is_wrong_in_a_list(self):
        base_things.check(self.ROW, "x.jsonl", {"chair_1", "cup"})
        for text, *words in (
            (self.ROW.replace('["chair"', '["sofa"'), '"sofa" is no word for what the node line 1 of x.jsonl is'),
            (self.ROW.replace('["chair"', '["item"'), "x.jsonl:1: item is nothing that a place can take away"),
            (self.ROW.replace("0.9, 90,", "0.9,"), "x.jsonl:1:", "is no object. It needs its name and the numbers x, z, wide, deep, low, high, turn"),
            (self.ROW.replace("0.5, 0.5, 0, 0.9", "0.5, -0.5, 0, 0.9"), "x.jsonl:1: chair_1 has a size below 0"),
            (self.ROW.replace('"cup"', '"mug"'), "x.jsonl:1: the scene has no object mug"),
            (self.ROW.replace("90, [", "90, [["), "x.jsonl:1:"),
            ("", "x.jsonl: there is nothing in it"),
        ):
            with self.subTest(text), self.refused(*words):
                base_things.check(text, "x.jsonl", {"chair_1", "cup"})

    def test_the_lists_in_the_repository(self):
        lists = sorted((base_things.ROOT / "assets/bases").glob("*_things.jsonl"))
        self.assertEqual([p.name for p in lists], ["bistro_things.jsonl", "honore_things.jsonl"])
        for path in lists:
            base_things.check(path.read_text(), path.name)

    def test_a_scene_that_is_not_built(self):
        with self.refused("there is no", "kitchen.gltf. Build it first"):
            base_things.main("write", "kitchen")


class Names(Case):
    def test_materials_that_nobody_listed(self):
        for tool in (materials, nature):
            with self.subTest(tool.__name__), mock.patch.object(sys, "argv", [tool.__name__, "moss"]), self.refused("there is no material called moss, only"):
                tool.main()


if __name__ == "__main__":
    unittest.main()
