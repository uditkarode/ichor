# /// script
# requires-python = "==3.11.*"
# dependencies = ["bpy==5.0.1", "numpy", "numba", "pillow", "etcpak", "meshoptimizer==0.2.30a0", "scipy"]
# ///
"""Tests how tools/alley.py reads the graphs of surfaces, with small ones made here. It downloads nothing but Blender.

Run it with: uv run tools/test_alley.py [NAME OF A TEST ...]
"""
import contextlib
import io
import pathlib
import re
import tempfile
import unittest
from unittest import mock

import bpy
import numpy as np

import alley
import facts


class Graph:
    """A surface with one Principled shader."""

    def __init__(self, name="oak"):
        self.material = bpy.data.materials.new(name)
        self.material.use_nodes = True
        self.nodes, self.links = self.material.node_tree.nodes, self.material.node_tree.links
        self.shader = next(n for n in self.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        self.end = next(n for n in self.nodes if n.bl_idname == "ShaderNodeOutputMaterial")

    def add(self, kind, to=None, at="Color", **more):
        """Adds a node, and links its output `at` to an input."""
        n = self.nodes.new(kind)
        for k, v in more.items():
            setattr(n, k, v)
        if to:
            self.links.new(n.outputs[at], to)
        return n

    def picture(self, to, at="Color", color=(0.25, 0.5, 0.75, 1), space="Non-Color", alpha=True):
        image = bpy.data.images.new("picture", 2, 2, alpha=alpha)
        image.colorspace_settings.name = space
        image.pixels.foreach_set(np.tile(np.float32(color), 4))
        return self.add("ShaderNodeTexImage", to, at, image=image)


class Case(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        alley.lie_of.cache_clear()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)

    def refused(self, *words):
        """Refuses with a message that has all these words."""
        return self.assertRaisesRegex(SystemExit, "(?s)" + "".join(f"(?=.*{re.escape(w)})" for w in words))


class Reading(Case):
    def test_a_picture_goes_in_as_it_is_or_is_changed(self):
        g = Graph()
        n = g.picture(g.shader.inputs["Base Color"], space="sRGB")
        shown = alley.straight(g.shader.inputs["Base Color"], ())
        self.assertEqual((shown.node, shown.channel, shown.space()), (n, None, "sRGB"))
        split = g.add("ShaderNodeSeparateColor", g.shader.inputs["Roughness"], "Green")
        g.links.new(n.outputs["Color"], split.inputs["Color"])
        self.assertEqual(alley.straight(g.shader.inputs["Roughness"], ()).channel, 1)
        ramp = g.add("ShaderNodeValToRGB", g.shader.inputs["Metallic"])
        g.links.new(n.outputs["Color"], ramp.inputs["Fac"])
        self.assertIsNone(alley.straight(g.shader.inputs["Metallic"], ()))
        self.assertEqual(alley.pictures_behind(g.shader.inputs["Metallic"], ()), [(n, ())])

    def test_numbers_are_read_as_the_file_has_them(self):
        g = Graph()
        g.picture(g.shader.inputs["Roughness"], color=(0.5, 0.5, 0.5, 1))
        plain = alley.straight(g.shader.inputs["Roughness"], ()).values()
        np.testing.assert_allclose(plain, 0.5, atol=0.01)
        g.picture(g.shader.inputs["Roughness"], color=(0.5, 0.5, 0.5, 1), space="sRGB")
        np.testing.assert_allclose(alley.straight(g.shader.inputs["Roughness"], ()).values(), 0.216, atol=0.01)

    def test_a_group_is_looked_into(self):
        group = bpy.data.node_groups.new("bricks", "ShaderNodeTree")
        group.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
        group.interface.new_socket("Paint", in_out="INPUT", socket_type="NodeSocketColor")
        inner, start, end = (group.nodes.new(k) for k in ("ShaderNodeBsdfPrincipled", "NodeGroupInput", "NodeGroupOutput"))
        group.links.new(start.outputs["Paint"], inner.inputs["Base Color"])
        group.links.new(inner.outputs["BSDF"], end.inputs["Shader"])
        g = Graph("wall")
        g.nodes.remove(g.shader)
        outer = g.add("ShaderNodeGroup", node_tree=group)
        g.links.new(outer.outputs["Shader"], g.end.inputs["Surface"])
        n = g.picture(outer.inputs["Paint"], space="sRGB")
        found, around = alley.shader(g.material)
        self.assertEqual((found, around), (inner, (outer,)))
        self.assertEqual(alley.straight(found.inputs["Base Color"], around).node, n)

    def test_a_surface_has_one_shader(self):
        g = Graph("window")
        g.links.new(g.add("ShaderNodeBsdfGlass").outputs["BSDF"], g.end.inputs["Surface"])
        with self.refused("window has 0 Principled shaders", "say is=pane or is=glass in tools/facts_alley.txt"):
            alley.shader(g.material)

    def test_normals_come_out_of_a_normal_map(self):
        g = Graph()
        self.assertIsNone(alley.bumps(g.shader, (), "oak"))
        bend = g.add("ShaderNodeNormalMap", g.shader.inputs["Normal"], "Normal")
        g.picture(bend.inputs["Color"], color=(0.8, 0.5, 0.9, 1))
        np.testing.assert_allclose(alley.bumps(g.shader, (), "oak")[0, 0], (0.8, 0.5, 0.9), atol=0.01)
        bend.inputs["Strength"].default_value = 0
        np.testing.assert_allclose(alley.bumps(g.shader, (), "oak")[0, 0], (0.5, 0.5, 1), atol=0.01)
        bend.space = "OBJECT"
        with self.refused("the normals of oak go through a Normal Map that this tool does not read"):
            alley.bumps(g.shader, (), "oak")
        bend.space = "TANGENT"
        g.picture(bend.inputs["Color"], space="sRGB")
        with self.refused("the normals of oak are a picture whose numbers are colors"):
            alley.bumps(g.shader, (), "oak")
        g.links.new(g.add("ShaderNodeBump").outputs["Normal"], g.shader.inputs["Normal"])
        with self.refused("the normals of oak are no picture that goes through a Normal Map"):
            alley.bumps(g.shader, (), "oak")

    def test_holes_are_said_by_a_picture(self):
        g = Graph("fence")
        self.assertIsNone(alley.holes(g.material, g.shader, ()))
        g.shader.inputs["Alpha"].default_value = 0.5
        with self.refused("fence is see-through, and nothing says that it is glass"):
            alley.holes(g.material, g.shader, ())
        n = g.picture(g.shader.inputs["Alpha"], "Alpha")
        self.assertEqual(alley.holes(g.material, g.shader, ()).channel, alley.ALPHA)
        n.image = bpy.data.images.new("whole", 2, 2, alpha=False)
        self.assertIsNone(alley.holes(g.material, g.shader, ()))
        g.add("ShaderNodeMath", g.shader.inputs["Alpha"], "Value")
        with self.refused("what goes into the alpha of fence is no picture"):
            alley.holes(g.material, g.shader, ())

    def test_holes_can_be_a_mix_with_nothing(self):
        g = Graph("leaf")
        mix, nothing = g.add("ShaderNodeMixShader", g.end.inputs["Surface"], "Shader"), g.add("ShaderNodeBsdfTransparent")
        n = g.picture(mix.inputs["Fac"])
        for first, second in ((nothing, g.shader), (g.shader, nothing)):
            g.links.new(first.outputs["BSDF"], mix.inputs[1])
            g.links.new(second.outputs["BSDF"], mix.inputs[2])
            if first == nothing:
                self.assertEqual(alley.holes(g.material, g.shader, ()).node, n)
        with self.refused("leaf is mixed with a transparent shader in a way that this tool does not read"):
            alley.holes(g.material, g.shader, ())

    def test_all_pictures_of_a_surface_lie_in_one_way(self):
        g = Graph()
        color, rough = (g.picture(g.shader.inputs[k]) for k in ("Base Color", "Roughness"))
        self.assertEqual(alley.lie_of(g.material), (None, None))
        name = g.add("ShaderNodeAttribute", color.inputs["Vector"], "Vector", attribute_name="second")
        alley.lie_of.cache_clear()
        with self.refused("the pictures of oak lie in 2 different ways"):
            alley.lie_of(g.material)
        turn = g.add("ShaderNodeMapping", color.inputs["Vector"], "Vector")
        g.links.new(name.outputs["Vector"], turn.inputs["Vector"])
        g.links.new(turn.outputs["Vector"], rough.inputs["Vector"])
        self.assertEqual(alley.lie_of(g.material), (turn, "second"))
        g.links.new(g.add("ShaderNodeTexCoord").outputs["Object"], turn.inputs["Vector"])
        alley.lie_of.cache_clear()
        with self.refused("the pictures of oak lie by Object of ShaderNodeTexCoord"):
            alley.lie_of(g.material)

    def test_coordinates_are_found_by_their_name(self):
        me = bpy.data.meshes.new("plate")
        me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
        me.uv_layers.new(name="first")
        with self.refused("plate has no coordinates called second, only first"):
            alley.coordinates(me, np.arange(3), "second")
        self.assertEqual(alley.coordinates(me, np.arange(3), "first").shape, (3, 2))

    def test_every_triangle_has_a_material(self):
        me = bpy.data.meshes.new("plate")
        me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [], [(0, 1, 2), (0, 2, 3)])
        me.uv_layers.new(name="first")
        oak, elm = Graph("oak").material, Graph("elm").material
        for slots, numbers, much in (([], (0, 0), 2), ([None], (0, 0), 2), ([oak, None], (0, 1), 1)):
            me.polygons.foreach_set("material_index", np.array(numbers, np.int32))
            with self.subTest(slots), self.refused(f"table has {much} triangles without a material", "Give them one in the scene"):
                alley.parts_of(me, "table", slots, lambda _: "first")
        # Blender shows the last material where a number is too high.
        me.polygons.foreach_set("material_index", np.array((0, 7), np.int32))
        self.assertEqual([(p.material, len(p.points)) for p in alley.parts_of(me, "table", [oak, elm], lambda _: "first")], [(oak, 3), (elm, 3)])

    def test_a_picture_that_is_not_there(self):
        image = bpy.data.images.new("lost", 2, 2)
        image.source, image.filepath = "FILE", str(self.folder / "lost.png")
        image.reload()
        with self.refused("the picture lost is missing"):
            alley.pixels(image, True)


class Gathering(Case):
    def thing(self, name, *materials):
        """An object with a triangle of each material."""
        me = bpy.data.meshes.new(name)
        me.from_pydata([(0, 0, 0), (1, 0, 0), (1, 1, 0)], [], [(0, 1, 2)] * len(materials))
        me.uv_layers.new(name="first")
        for m in materials:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", np.arange(len(materials), dtype=np.int32))
        self.link(name, me)

    def link(self, name, data):
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(name, data))

    def gathered(self, *left_out):
        out = io.StringIO()
        with mock.patch.object(alley, "LEFT_OUT", left_out), contextlib.redirect_stdout(out):
            kept, placed = alley.gathered(lambda _: "first")
        return [(name, [p.material.name for p in kept[key]]) for key, name, _ in placed], out.getvalue()

    def test_what_is_left_out_is_in_the_scene(self):
        oak, sky, fog = (Graph(n).material for n in ("oak", "sky", "fog"))
        self.thing("table", oak, fog)
        self.thing("dome", sky)
        self.assertEqual(self.gathered("sky", "fog"), ([("table", ["oak"])], ""))
        # Of a material that nothing in the scene has.
        Graph("glass")
        with self.refused("LEFT_OUT has names that no surface of the scene has: glass, skye"):
            self.gathered("skye", "fog", "glass")

    def test_things_that_are_no_shapes_are_told(self):
        self.thing("table", Graph("oak").material)
        self.link("eye", bpy.data.cameras.new("eye"))
        for k in range(2):
            self.link(f"lamp_{k}", bpy.data.lights.new("lamp", "POINT"))
        things, said = self.gathered()
        self.assertEqual(things, [("table", ["oak"])])
        self.assertIn("left out, since only meshes and curves are read: 1 x camera, 2 x light\n", said)


class Writing(Case):
    def alley(self, **said):
        with mock.patch.object(facts, "read", return_value={"": said}):
            return alley.Alley(self.folder)

    def test_what_a_surface_is_comes_from_the_list(self):
        g = Graph("oak")
        g.shader.inputs["Base Color"].default_value = (0.5, 0.25, 0.125, 1)
        with self.refused("nothing says what oak is", 'Add a line for it to tools/facts_alley.txt, such as "oak is=plain like=metal"'):
            self.alley().material(g.material)
        a = self.alley(oak={"is": "wood", "like": "wood"})
        a.material(g.material)
        (m,) = a.g.g["materials"]
        self.assertEqual((m["extras"], m["pbrMetallicRoughness"]["baseColorFactor"]), ({"is": "wood", "like": "wood"}, [0.5, 0.25, 0.125, 1]))

    def test_names_that_the_scene_does_not_have(self):
        with self.refused("tools/facts_alley.txt has names that no surface of the scene has: elm"):
            self.alley(elm={"is": "wood", "like": "wood"}).save()

    def test_holes_need_a_picture_to_be_cut_into(self):
        g = Graph("fence")
        g.picture(g.shader.inputs["Alpha"], "Alpha")
        with self.refused("fence has holes and one color"):
            self.alley(fence={"is": "plain", "like": "metal"}).material(g.material)

    def test_a_computer_without_a_card_that_can_bake(self):
        with mock.patch.object(alley.sys, "platform", "darwin"), self.refused("add the word cpu"):
            alley.ready(False)
        alley.ready(True)
        self.assertEqual(bpy.context.scene.cycles.device, "CPU")


if __name__ == "__main__":
    unittest.main()
