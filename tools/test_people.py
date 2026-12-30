# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["ufbx==0.0.13", "etcpak==0.9.15", "meshoptimizer==0.2.30a0", "pillow", "numpy", "scipy"]
# ///
"""Tests what tools/people.py takes from the files of the Rocketbox library and what it refuses, without those files.

Run it with: uv run tools/test_people.py [NAME OF A TEST ...]
"""
import types
import unittest

import people
from people_labels import Refused


def material(**pictures):
    """A material of an FBX file that names these pictures."""
    named = [types.SimpleNamespace(material_prop=prop, texture=types.SimpleNamespace(filename=file)) for prop, file in pictures.items()]
    return types.SimpleNamespace(name="m_body", textures=named)


class Pictures(unittest.TestCase):
    THERE = {"m_body_color.tga": "a", "m_body_normal.tga": "b"}

    def test_a_picture_is_found_by_the_name_that_the_material_has_for_it(self):
        for file in ("m_body_normal.tga", "C:\\work\\m_body_normal.tga", "../textures/m_body_normal.tga"):
            self.assertEqual(people.picture_of("man.fbx", material(DiffuseColor="m_body_color.tga", NormalMap=file), "NormalMap", self.THERE), "b")

    def test_a_missing_picture_is_refused(self):
        with self.assertRaisesRegex(Refused, r"man.fbx: the material m_body has its gloss in m_body_specular.tga, which is not among m_body_color.tga, m_body_normal.tga"):
            people.picture_of("man.fbx", material(SpecularColor="m_body_specular.tga"), "SpecularColor", self.THERE)
        with self.assertRaisesRegex(Refused, r"man.fbx: the material m_body names no picture for its relief \(NormalMap\)"):
            people.picture_of("man.fbx", material(DiffuseColor="m_body_color.tga"), "NormalMap", self.THERE)


class Files(unittest.TestCase):
    AT = "Assets/Animations/all_animations_max_motextr_{}/m_walk.max.fbx"

    def test_a_clip_that_is_there_once_needs_no_folder(self):
        for x in ({}, {"in": "xy"}):
            self.assertEqual(people.source_of("m_walk", {"clip": "m_walk"} | x, [self.AT.format("xy")]), self.AT.format("xy"))

    def test_a_clip_that_is_there_more_than_once_says_its_folder(self):
        paths, x = [self.AT.format(w) for w in ("static", "xyz")], {"clip": "m_walk"}
        with self.assertRaisesRegex(Refused, "The library has m_walk in static, xyz. Say in rocketbox.clips.json which of them m_walk is made of"):
            people.source_of("m_walk", x, paths)
        with self.assertRaisesRegex(Refused, "m_walk is `in` xy, and the library has m_walk in static, xyz"):
            people.source_of("m_walk", x | {"in": "xy"}, paths)
        with self.assertRaisesRegex(Refused, "The library has no clip m_run"):
            people.source_of("m_run", {"clip": "m_run"}, paths)
        self.assertEqual(people.source_of("m_walk", x | {"in": "xyz"}, paths), paths[1])
        # Files of the same name in two folders do not take each other's place.
        self.assertEqual(len({people.file_of(x | y) for y in ({}, {"in": "static"}, {"in": "xyz"})}), 3)


class Speeds(unittest.TestCase):
    def test_the_node_of_a_clip_says_how_fast_it_goes(self):
        walk = {"clip": "m_walk"}
        self.assertEqual(people.speed_of("m_walk", walk, 1.5, 1.2), 1.25)
        self.assertEqual(people.speed_of("m_act_sit", walk | {"from": 1.0, "to": 3.0}, 0.4, 2.0), 0)

    def test_a_clip_without_that_node_says_its_speed(self):
        with self.assertRaisesRegex(Refused, "m_walk.max.fbx has no node MotionExtractionHelper.*Say its `speed` in rocketbox.clips.json"):
            people.speed_of("m_walk", {"clip": "m_walk"}, None, 1.2)
        self.assertEqual([people.speed_of("m_walk", {"clip": "m_walk", "speed": v}, None, 1.2) for v in (0, 1.4)], [0, 1.4])


if __name__ == "__main__":
    unittest.main()
