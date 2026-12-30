# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "meshoptimizer==0.2.30a0", "numba", "pillow==13.0.0", "numpy", "scipy", "ufbx==0.0.13"]
# ///
"""Tests how tools/scans.py, tools/scan_maps.py, tools/seated.py, tools/walkers.py and tools/poses.py use what tools/labels/people says
about a scan, on a sheet of cloth and skin that is made here.

Run it with: uv run tools/test_scans.py [NAME OF A TEST ...]
"""
import json
import pathlib
import re
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np
from PIL import Image

import hair
import patches
import people_labels
import poses
import scans
import seated
import walkers
from pack import Gltf
from people_labels import PLACED, Refused, Scanned

# The tests need no rays, and Open3D is large.
with mock.patch.dict(sys.modules, {"open3d": mock.Mock()}):
    import scan_maps

COLORS = {
    "skin": (224, 160, 128), "vest": (48, 96, 208), "letters": (144, 64, 176), "hair": (128, 64, 16), "floor": (20, 20, 20), "phone": (96, 128, 32),
}  # fmt: skip
KINDS = {
    "skin": {"is": "skin"}, "vest": {"is": "cloth", "garment": "vest", "fabric": "wool"}, "letters": {"is": "cloth", "garment": "vest", "fabric": "satin", "part": "letters"},
    "hair": {"is": "hair"}, "floor": {"is": "thing", "part": "floor", "drop": True}, "phone": {"is": "thing", "part": "phone", "drop": True},
}  # fmt: skip
# From the top of the sheet to its bottom, in rows of 8 pixels, and which bone each moves with.
ROWS = ("hair", "skin", "skin", "vest", "letters", "vest", "phone", "floor")
BONES = ("head", "head", "neck", "upperChest", "chest", "spine", "hips", "leftFoot")
WAYS = {"up": [0, 1, 0], "front": [0, 0, -1], "fingers": [0, -1, 0], "palm": [1, 0, 0], "sole": [0, -0.1, 0]}


def places():
    """Someone who stands with their arms down and faces -z, so their left is at -x."""
    at = {"hips": (0, 0.9, 0), "spine": (0, 1.0, 0), "chest": (0, 1.15, 0), "upperChest": (0, 1.3, 0), "neck": (0, 1.45, 0), "head": (0, 1.55, 0), "leftEye": (-0.03, 1.65, -0.08), "rightEye": (0.03, 1.65, -0.08)}
    for side, x in (("left", -1), ("right", 1)):
        at |= {f"{side}{b}": (x * wide, high, deep) for b, wide, high, deep in (
            ("UpperArm", 0.18, 1.4, 0), ("LowerArm", 0.2, 1.12, 0.02), ("Hand", 0.2, 0.87, 0), ("UpperLeg", 0.09, 0.88, 0), ("LowerLeg", 0.09, 0.5, 0), ("Foot", 0.09, 0.1, 0), ("Toes", 0.09, 0.03, -0.13))}  # fmt: skip
    return {b: {k: list(map(float, at[b])) if k == "at" else WAYS[k] for k in needs} for b, needs in PLACED.items()}


def sheet(steps=16):
    """An upright sheet, 1.6 m high and 0.4 m wide, whose picture lies on it from side to side."""
    u, v = np.meshgrid(np.linspace(0, 1, steps + 1), np.linspace(0, 1, 2 * steps + 1))
    pos = np.stack([0.2 - 0.4 * u, 1.6 - 1.6 * v, 0 * u], -1).reshape(-1, 3)
    i = np.arange(u.size).reshape(u.shape)
    a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    tris = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    return scans.Scan(pos, np.full((len(pos), 3), 0.5), np.stack([u, v], -1).reshape(-1, 2), tris, tris.copy(), Image.new("RGB", (64, 64), (120, 110, 100)))


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        for name, to in (("taken", lambda name: sheet()), ("WIDE", 256), ("SMALL", 64)):
            self.patch(scans, name, to)
        self.patch(people_labels, "Scanned", lambda name: Scanned(name, self.folder))
        self.label()

    def patch(self, *what):
        p = mock.patch.object(*what)
        p.start()
        self.addCleanup(p.stop)

    def refused(self, *words):
        return self.assertRaisesRegex(Refused, "(?s)" + "".join(f"(?=.*{re.escape(w)})" for w in words))

    def label(self, rows=ROWS, bones=BONES, high=64, hair=False, figure="Someone"):
        """Writes the labels of the sheet, in rows from its top on."""
        to = self.folder / "One"
        to.mkdir(exist_ok=True)

        def picture(name, rows, colors, said):
            a = np.repeat(np.array([colors[r] for r in rows], np.uint8), high // len(rows), 0)
            Image.fromarray(np.repeat(a[:, None], 64, 1)).save(to / f"{name}.png")
            (to / f"{name}.json").write_text(json.dumps({"#%02x%02x%02x" % tuple(colors[r]): said[r] for r in dict.fromkeys(rows)}))

        picture("One", rows, COLORS, KINDS)
        picture("One_bones", bones, {b: (10 * i, 200, 255 - 10 * i) for i, b in enumerate(PLACED)}, {b: {"bone": b} for b in PLACED})
        Image.new("RGB", (64, high), (128, 0, 128)).save(to / "One_strands.png")
        said = {"about": "someone flat"} | ({"hair": {"style": "short"}} if hair else {})
        look = {"layer": "body", "labels": "One.png", "bones": "One_bones.png", "strands": "One_strands.png"}
        (to / "One.body.json").write_text(json.dumps({"person": "man", "bones": places(), "materials": {"scan": look}, "figures": {figure: said}, "source": "this test", "license": "CC0"}))


class Prepared(Case):
    def test_takes_what_the_labels_say(self):
        s = scans.prepared("One", False)
        kind = [s.labels.kinds[k] for k in s.kind]
        at = lambda high: next(i for i, p in enumerate(s.pos) if abs(p[1] - high) < 0.06 and abs(p[0]) < 0.1)
        self.assertEqual([kind[at(h)].get("part") or kind[at(h)]["is"] for h in (1.5, 1.3, 0.9, 0.7)], ["hair", "skin", "cloth", "letters"])
        self.assertEqual([s.bones[s.bone[at(h)]] for h in (1.5, 0.9)], ["head", "upperChest"])
        np.testing.assert_allclose(s.along[at(0.9)], (0, -1, 0))

    def test_leaves_away_what_is_dropped(self):
        lowest = lambda s: s.pos[np.unique(s.tris)][:, 1].min()
        # The lowest of eight rows is floor. The phone above it stays, since it leaves a hole in the hand that holds it.
        self.assertAlmostEqual(lowest(scans.prepared("One", False)), 0.2, places=5)
        for part, drop, low in (("stand", True, 0.4), ("stand", False, 0.2), ("floor", False, 0.2)):
            with self.subTest(part=part, drop=drop), mock.patch.dict(KINDS, phone={"is": "thing", "part": part} | ({"drop": True} if drop else {})):
                self.label()
                self.assertAlmostEqual(lowest(scans.prepared("One", False)), low, places=5)

    def test_closes_the_hand_that_held_something(self):
        self.label(rows=("hair", "skin", "skin", "skin", "vest", "vest", "vest", "floor"))
        labels, said = self.folder / "One/One.png", self.folder / "One/One.json"
        a = np.array(Image.open(labels))
        a[16:24, 24:40] = COLORS["phone"]
        Image.fromarray(a).save(labels)
        said.write_text(json.dumps(json.loads(said.read_text()) | {"#608020": KINDS["phone"]}))
        s = scans.prepared("One", False)
        area = lambda s: np.linalg.norm(np.cross(s.pos[s.tris[:, 1]] - s.pos[s.tris[:, 0]], s.pos[s.tris[:, 2]] - s.pos[s.tris[:, 0]]), axis=1).sum() / 2
        whole, count = area(s), len(s.pos)
        first, colors = scans.empty_hands(s)
        self.assertLess(area(scans.Scan(s.pos, None, None, s.tris[:first], None, None)), 0.95 * whole)
        self.assertAlmostEqual(area(s), whole, places=6)
        self.assertEqual({s.labels.kinds[k]["is"] for k in s.kind[count:]}, {"skin"})
        # The phone and the rim of the skin around it are green in the picture, and the patch is not.
        a = np.full((64, 64, 3), (220, 160, 130), np.uint8)
        a[16:25, 24:41] = 0, 200, 0
        np.testing.assert_allclose(colors(Image.fromarray(a))[count:], np.tile([220, 160, 130], (len(s.pos) - count, 1)), atol=0.01)

    def test_hands_that_hold_nothing(self):
        self.label(rows=("hair", "skin", "skin", "skin", "vest", "vest", "vest", "floor"))
        s = scans.prepared("One", False)
        tris, pos = s.tris.copy(), s.pos.copy()
        # Vertices at the rim of a shoe can be of the floor, and stay.
        s.kind[tris[0]] = np.flatnonzero(s.labels.which(part="floor"))[0]
        self.assertEqual(scans.empty_hands(s)[0], len(tris))
        np.testing.assert_array_equal(s.tris, tris)
        np.testing.assert_array_equal(s.pos, pos)

    def test_labels_of_another_layout(self):
        self.label(high=32)
        with self.refused("One.png is 64 x 32", "64 x 64", "another layout"):
            scans.prepared("One", False)

    def test_maps_that_are_missing(self):
        self.patch(scans, "MAPS", self.folder)
        with self.refused("One_shape.npy is missing", "uv run tools/scan_maps.py One"):
            scans.prepared("One")

    def test_maps_of_other_labels(self):
        self.patch(scans, "MAPS", self.folder)
        np.save(self.folder / "One_shape.npy", sheet().pos + (0, 1, 0))
        with self.refused("One_shape.npy was made from other labels", "uv run tools/scan_maps.py One"):
            scans.prepared("One")
        (self.folder / "One_labels.txt").write_text(scans.sum_of_labels("One"))
        np.testing.assert_allclose(scans.prepared("One").pos, sheet().pos + (0, 1, 0), atol=1e-6)
        # Who the figures are is not in the maps, and where a garment is, is.
        self.label(figure="Another")
        scans.prepared("One")
        self.label(rows=("hair", "skin", "vest", "vest", "letters", "vest", "phone", "floor"))
        with self.refused("One_shape.npy was made from other labels"):
            scans.prepared("One")


class Standing(Case):
    """Someone who stays as they were scanned."""

    def setUp(self):
        super().setUp()
        self.patch(scans, "MAPS", self.folder)
        self.patch(scans, "OUT", self.folder)
        np.save(self.folder / "One_shape.npy", sheet().pos)
        (self.folder / "One_labels.txt").write_text(scans.sum_of_labels("One"))
        for kind, mode, color in (("light", "RGB", (200, 200, 200)), ("gloss", "RGBA", (0, 128, 0, 255))):
            Image.new(mode, (64, 64), color).save(self.folder / f"One_{kind}.png")

    def test_file(self):
        self.label(figure="One")
        scans.make("One")
        g = json.loads((self.folder / "One/One.gltf").read_text())
        self.assertEqual(g["asset"]["extras"], {"about": "someone flat", "source": "this test", "license": "CC0"})
        self.assertEqual(g["nodes"][0]["extras"], {"alive": {"hips": [0, 0.9, 0], "neck": [0, 1.45, 0]}})
        said = g["materials"][0]["extras"]
        self.assertEqual((said["layer"], said["threads"], said["fabrics"]), ("body", "flat", {"index": 2}))
        self.assertEqual(people_labels.lacking(g), [])

    def test_scans_that_are_only_bent(self):
        with self.refused("One.body.json", "as it was scanned", "Someone"):
            scans.make("One")


class Shine(unittest.TestCase):
    """How much of the light tools/scan_maps.py lets cloth throw back."""

    def test_cloth_shines_as_its_fabric(self):
        rough = {f: 0.95 - 2 * scan_maps.shine_of({"is": "cloth", "garment": "coat", "fabric": f}) for f in people_labels.FABRICS}
        smooth = {"satin": 0.45, "silk": 0.5, "nylon": 0.5, "leather": 0.5}
        self.assertEqual({f: round(r, 6) for f, r in rough.items()}, {f: smooth.get(f, 0.9) for f in people_labels.FABRICS})
        self.assertEqual(scan_maps.shine_of({"is": "cloth", "garment": "coat", "fabric": "cotton", "part": "waxed"}), scan_maps.WAXED)
        self.assertEqual(scan_maps.shine_of({"is": "skin"}), 0)

    def test_the_shader_takes_it_so(self):
        self.assertIn("is_worn(m) ? max(0.95f - 2.0f * gloss, 0.3f)", (scans.ROOT / "shaders/core/scene.h").read_text())

    def test_numbers_that_cannot_be_read(self):
        for text in ("", "fn fabric_rough(f: u32) -> f32 { match FABRICS[f] { \"satin\" => 0.4 } }", "fn fabric_rough(f: u32) -> f32 { match FABRICS[f] { \"velvet\" => 0.4, _ => 0.9 } }"):
            with self.subTest(text), self.assertRaisesRegex(Refused, "fabrics.blood: `fabric_rough` does not say"):
                scan_maps.shines(text)


class Walkers(unittest.TestCase):
    def test_names_that_nobody_has(self):
        walking = [{"scan": s, "at": i} for i, s in enumerate(("coat", "suit", "coat"))]
        self.assertEqual([p["at"] for p in walkers.chosen([], walking)], [2, 1])
        self.assertEqual([p["scan"] for p in walkers.chosen(["suit"], walking)], ["suit"])
        with self.assertRaisesRegex(SystemExit, "there is no walker called cape, hat, only coat, suit"):
            walkers.chosen(["cape", "suit", "hat"], walking)


class Laid(Case):
    """A scan in its new layout."""

    def test_fabrics_and_their_ways(self):
        s = scans.prepared("One", False)
        new = scans.Relaid(s)
        a = np.asarray(new.fabrics(s.labels, s.kind, s.along))
        there = np.zeros(a.shape[:2], bool)
        there[new.rows, new.columns] = True
        self.assertEqual({int(n) for n in np.unique(a[there][:, 0] // 16)}, {0, people_labels.FABRICS.index("wool") + 1, people_labels.FABRICS.index("satin") + 1})
        # The warp runs down the sheet, whichever way the sheet lies in the picture.
        cloth = np.flatnonzero(new.kinds(s.labels, s.kind) == np.flatnonzero(s.labels.which(garment="vest", part=None))[0])
        c, d = new.angles(new.nearest(s.along))[:, cloth]
        u = s.pos[s.tris[new.ids[new.few][cloth]]]
        uv = new.uv[new.corners[new.ids[new.few][cloth]]]
        for k in range(0, len(cloth), 40):
            # What one step that way in the picture is on the sheet.
            m = np.linalg.solve(np.array([uv[k, 1] - uv[k, 0], uv[k, 2] - uv[k, 0]]), np.array([u[k, 1] - u[k, 0], u[k, 2] - u[k, 0]]))
            step = np.array([c[k], d[k]]) @ m
            np.testing.assert_allclose(step / np.linalg.norm(step), (0, -1, 0), atol=1e-3)

    def test_hair_is_where_the_labels_have_it(self):
        s = scans.prepared("One", False)
        new = scans.Relaid(s)
        a = np.asarray(new.hair(s.labels, people_labels.directions(self.folder / "One/One_strands.png")))
        high = s.pos[s.tris[new.ids[new.few]]][:, :, 1].mean(1)
        green = a[new.rows, new.columns, 1]
        self.assertGreater(green[high > 1.5].min(), 200)
        self.assertLess(green[high < 1.3].max(), 50)
        self.assertEqual(a[..., 2].max(), 0)


class Hair(unittest.TestCase):
    def test_skin_behind_hair_has_none(self):
        across, down = (x.ravel() for x in np.meshgrid(np.linspace(0, 1, 12), np.linspace(0, 1, 12)))
        skin = np.column_stack([across * 0.03, down * 0.03, 0 * across])
        # Skin has the left half of the picture, and a sheet that hangs 2 mm in front of it the right half.
        pos, uv = np.concatenate([skin, skin + (0, 0, 0.002)]), np.concatenate([np.column_stack([x + across * 0.4, down]) for x in (0.05, 0.55)])
        share = hair.hair_at(pos, uv, np.repeat([[0.0, 1.0]], 64, 0).repeat(32, 1))
        self.assertEqual(share[:144].max(), 0)
        self.assertGreater(share[144:].min(), 0.3)

    def test_how_deep_in_the_hair_a_vertex_is(self):
        # Each half of the strip has its own vertices, as at the seams of a picture, and the first 2 of 10 cm are bare.
        x = np.concatenate([np.linspace(0, 0.05, 26), np.linspace(0.05, 0.1, 26)])
        pos = np.array([(a, b, 0) for a in x for b in (0, 0.002)])
        tris = np.array([t for k in range(51) if k != 25 for t in ((2 * k, 2 * k + 1, 2 * k + 2), (2 * k + 1, 2 * k + 3, 2 * k + 2))])
        much = hair.inward((pos[:, 0] > 0.0201).astype(float), pos, tris, 0.04)
        np.testing.assert_allclose(much, np.clip((pos[:, 0] - 0.02) / 0.04, 0, 1), atol=1e-6)

    def test_strands_take_their_color_from_inside_the_hair(self):
        # Brown hair on 10 x 10 cm, with orange cloth beside it that has colored its edge.
        x, y = (v.ravel() for v in np.meshgrid(np.linspace(0, 1, 21), np.linspace(0, 1, 21)))
        pos, uv = np.column_stack([0.1 * x, 0.1 * y, 0 * x]), np.column_stack([x, 1 - y])
        tris = np.array([t for j in range(20) for i in range(20) for a in (21 * j + i,) for t in ((a, a + 1, a + 21), (a + 1, a + 22, a + 21))])
        img = np.full((64, 64, 3), (60, 45, 35), np.uint8)
        img[:, :6] = 240, 120, 0
        ways = np.zeros((64, 64)), np.ones((64, 64))
        red = lambda **k: np.asarray(hair.cover(pos, pos * 0 + (0, 0, 1), uv, tris, Image.fromarray(img), np.ones(441), np.ones((64, 64)), ways, "cropped", details=hair.DETAILS[:1], **k)[0])[..., 0]
        self.assertGreater(red().max(), 200)
        self.assertLess(red(deep=(x > 0.15).astype(float)).max(), 130)

    def test_the_shade_under_hair_ends_with_the_paint(self):
        uv, tris = np.array([[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]), np.array([[0, 1, 2], [0, 2, 3]])
        much = hair.covered(Image.new("RGB", (64, 64)), uv, tris, np.ones(4), np.repeat([[0.0, 1.0]], 64, 0).repeat(32, 1))[..., 0]
        self.assertEqual(much[:, :32].max(), 0)
        self.assertGreater(much[10:54, 35:54].min(), 0.95)


class Bodies(Case):
    """A scan with bones, as tools/seated.py bends it."""

    def setUp(self):
        super().setUp()
        whole = scans.prepared
        self.patch(scans, "prepared", lambda name: whole(name, False))

    def body(self, **guest):
        return seated.Body(seated.Guest("One", **guest))

    def test_bones_stand_as_they_are_said(self):
        b = self.body().bones
        # Figures face z, so left is at x.
        np.testing.assert_allclose(b.at["L Hand"], (0.2, 0.87, 0))
        np.testing.assert_allclose(b.turns["Head"], np.eye(3), atol=1e-9)
        np.testing.assert_allclose(b.turns["L Hand"][:, :2].T, [(0, -1, 0), (-1, 0, 0)], atol=1e-9)
        np.testing.assert_allclose(b.eyes, (0, 1.65, 0.08))
        self.assertAlmostEqual(b.ball(), 0.03)
        self.assertAlmostEqual(self.body(size=1.1).bones.ball(), 0.033)

    def test_parts_and_kinds(self):
        b = self.body()
        high = b.pos[:, 1]
        self.assertEqual({seated.NAMES[p] for p in b.part[(high > 1.02) & (high < 1.18)]}, {"Neck"})
        self.assertTrue(b.skin[(high > 1.05) & (high < 1.35)].all())
        self.assertFalse((b.skin | b.hair)[high < 0.95].any())
        self.assertTrue(b.hair[high > 1.45].all())

    def test_a_bone_that_nothing_moves_with(self):
        self.label(bones=(*BONES[:-1], "leftToes"))
        with self.refused("One_bones.json", "leftToes", "leftFoot"):
            self.body()

    def test_takes_away_what_is_dropped(self):
        b = self.body()
        self.patch(seated.Body, "close", lambda self: None)
        b.cut()
        self.assertFalse(b.is_(drop=True)[np.unique(b.tris)].any())
        self.assertTrue(b.is_(garment="vest")[np.unique(b.tris)].any())

    def test_closed_places_have_no_letters(self):
        self.label(rows=("hair", "skin", "vest", "letters", "phone", "letters", "vest", "floor"))
        b = self.body()
        b.cut()
        new, letters = b.kind[b.scanned[0] :], b.labels.which(part="letters")
        self.assertTrue(b.labels.which(garment="vest", part=None)[new].any())
        self.assertTrue(letters[b.kind[np.unique(b.tris[: b.scanned[1]])]].any())
        self.assertFalse(letters[new].any())

    def test_closes_a_collar(self):
        open_, b = self.body(), self.body(collar=("vest", -0.3))
        self.assertGreater(b.covered.sum(), 0)
        self.assertTrue(open_.skin[b.covered].all())
        self.assertFalse(b.skin[b.covered].any())
        self.assertTrue(b.is_(garment="vest", part=None)[b.covered].all())
        # The picture has it as well.
        self.assertGreater(b.labels.which(garment="vest", part=None)[b.labels.at].sum(), open_.labels.which(garment="vest", part=None)[open_.labels.at].sum())
        with self.refused("no garment 'shirt'", "It has vest"):
            self.body(collar=("shirt", -0.3))

    def test_a_dye_finds_its_garment(self):
        b = self.body()
        self.patch(seated, "WIDE", 64)
        self.assertAlmostEqual(seated.shown(b, garment="vest").mean(), 3 / 8)
        self.assertAlmostEqual(seated.shown(b, garment="vest", part=None).mean(), 2 / 8)
        with self.refused("One.json has nothing with {'garment': 'coat'}"):
            seated.shown(b, garment="coat")

    def test_a_dye_reaches_over_the_rims_of_pieces(self):
        b = self.body()
        self.patch(seated, "WIDE", 128)
        # The scan has the left half of its picture, and what the labels have in the other half begins too early.
        b.uv = b.uv * (0.5, 1)
        b.labels.at[:, 31:] = np.flatnonzero(b.labels.which(**{"is": "skin"}))[0]
        dyed = seated.shown(b, garment="vest").mean(0)
        np.testing.assert_allclose(dyed[2:67], 3 / 8, atol=0.02)
        self.assertEqual(dyed[70:].max(), 0)

    def test_a_dye_leaves_letters_that_are_finer_than_triangles(self):
        b = self.body()
        self.patch(seated, "WIDE", 128)
        vest, letters = (np.flatnonzero(b.labels.which(garment="vest", part=p))[0] for p in (None, "letters"))
        # No corner of a triangle is on the letters, and the scan has the left half of its picture.
        b.kind[b.kind == letters], b.uv = vest, b.uv * (0.5, 1)
        rows = np.repeat((b.labels.at[:, 0] == letters), 2)
        whole, own = seated.shown(b, garment="vest"), seated.shown(b, garment="vest", part=None)
        self.assertTrue(whole[rows].any())
        np.testing.assert_array_equal(whole & ~own, whole & rows[:, None])

    def test_closed_places_take_no_color_of_another_thing(self):
        # A round hole in a ring of 48 corners: one half of it is white skin and the other a black vest.
        b = self.body()
        x = np.arange(48) * np.pi / 24
        ring = lambda far: np.column_stack([far * np.cos(x), far * np.sin(x), 0 * x])
        around = np.array([t for i in range(48) for j in [(i + 1) % 48] for t in ((i, j, 48 + i), (j, 48 + j, 48 + i))])
        p, inner = patches.patch(ring(0.05), 0.012)
        b.pos, b.tris, b.scanned = np.concatenate([ring(0.06), p]), np.concatenate([around, inner + 48]), (96, 96)
        skin, vest = (np.flatnonzero(b.labels.which(**said))[0] for said in ({"is": "skin"}, {"garment": "vest", "part": None}))
        b.kind = np.where(b.pos[:, 1] > 0, skin, vest)
        ((*_, new),) = [np.split(c, [96]) for c in b.into_patches([np.repeat(np.where(b.kind == skin, 255.0, 0.0)[:, None], 3, 1) * (np.arange(len(b.pos)) < 96)[:, None]])]
        self.assertGreater(len(new), 40)
        self.assertGreater(new[b.kind[96:] == skin].min(), 250)
        self.assertLess(new[b.kind[96:] == vest].max(), 5)

    def test_threads_of_closed_places(self):
        # The left half of the picture is scanned cloth, and the right half a place that was closed.
        a = np.random.default_rng(1).normal(100, 4, (256, 256))
        a[:, 60:63], a[:, 40:43], a[:, 128:] = 250, 0, 100
        # The upper half of the cloth is printed.
        a[:128, :128] = np.random.default_rng(2).normal(128, 60, (128, 128))
        plain = np.repeat([False, True], 32)[:, None].repeat(64, 1)
        uv = np.array([(x, y) for x in (0, 0.5, 1) for y in (0, 1)], float)
        tris = np.array([(0, 1, 2), (1, 3, 2), (2, 3, 4), (3, 5, 4)])
        b = SimpleNamespace(scanned=(4, 2), uv=uv, corners=tris, tris=tris)
        new = np.asarray(seated.Body.with_threads(b, Image.fromarray(np.dstack([a] * 3).round().astype(np.uint8)), plain, np.ones(6))).astype(float)[:, 130:]
        self.assertGreater(new.std(), 3)
        self.assertGreater(new.min(), 80)
        self.assertLess(new.max(), 120)

    def test_a_ribbon_goes_around_the_whole_crown(self):
        # A crown from 14 to 24 cm over the joint of the head, and in front a band below it. The hat is 8 cm around, and 9 at the band.
        around, high = (x.ravel() for x in np.meshgrid(np.linspace(-np.pi, np.pi, 73)[:-1], np.linspace(0.11, 0.24, 14)))
        far, band = np.where(high < 0.135, 0.09, 0.08), (high < 0.135) & (np.abs(around) < 1.5)
        q, tris = np.column_stack([far * np.sin(around), high, far * np.cos(around)]), np.array([(72 * j + i, 72 * j + (i + 1) % 72, 72 * j + 72 + i) for j in range(13) for i in range(72)])
        hat = lambda there: SimpleNamespace(bones=SimpleNamespace(turns={"Head": np.eye(3)}), in_head=lambda: q, pos=q, tris=tris, is_=lambda garment, part: {"crown": there & (high > 0.135), "band": band}.get(part, band & False), guest=SimpleNamespace(hat=()), labels=SimpleNamespace(path=self.folder / "One.png"))
        ((name, at, *_),) = seated.hat(hat(np.ones(len(q), bool)))
        self.assertEqual(name, "ribbon")
        front, behind = (np.hypot(at[m, 0], at[m, 2]) for m in (at[:, 2] > 0.05, at[:, 2] < -0.05))
        np.testing.assert_allclose(front, 0.0915, atol=0.004)
        np.testing.assert_allclose(behind, 0.0815, atol=0.004)
        self.assertGreater(at[:, 1].min(), 0.10)
        self.assertLess(at[:, 1].max(), 0.16)
        turned = np.degrees(np.arctan2(at[:, 0], at[:, 2]))
        self.assertLess(np.diff(np.sort(turned)).max(), 5)
        with self.refused("One.png", "'crown'", "all around"):
            next(seated.hat(hat(np.abs(around) < 2)))

    def test_a_figure_that_nobody_told_of(self):
        with self.refused("does not say who Nobody is", "It has Someone"):
            seated.write(self.body(), None, None, self.folder, "Nobody", None)


class Moves(Case):
    def test_a_clip_that_does_not_say_what_it_is(self):
        g = {"nodes": [], "accessors": [], "bufferViews": [], "animations": [{"samplers": [], "channels": [], "extras": {"speed": 0}}]}
        path = self.folder / "f_waits.gltf"
        path.write_text(json.dumps(g))
        path.with_suffix(".bin").write_bytes(b"")
        with self.refused("f_waits.gltf does not say for, does, loops", "tools/people.py"):
            poses.Clip(path)

    def test_what_a_new_clip_says(self):
        g = Gltf("this test")
        g.g["nodes"] = [
            {"name": "Root", "children": [1, 3], "translation": [0, 0.9, 0]}, {"name": "L Foot", "children": [2], "translation": [0.1, -0.8, 0]}, {"name": "L Toe0", "translation": [0, -0.07, 0.12]},
            {"name": "R Foot", "children": [4], "translation": [-0.1, -0.8, 0]}, {"name": "R Toe0", "translation": [0, -0.07, 0.12]},
        ]  # fmt: skip
        times, move = np.linspace(0, 1, 5), [np.tile(np.array(n["translation"], float), (5, 1)) for n in g.g["nodes"]]
        # The right foot goes up in the second half.
        move[3][3:, 1] += 0.2
        at = g.floats(times, "SCALAR")
        samplers = [{"input": at, "output": g.floats(a, kind)} for m in move for a, kind in ((m, "VEC3"), (np.tile([0.0, 0, 0, 1], (5, 1)), "VEC4"))]
        channels = [{"sampler": i, "target": {"node": i // 2, "path": ("translation", "rotation")[i % 2]}} for i in range(10)]
        g.g["animations"] = [{"samplers": samplers, "channels": channels, "extras": {"for": "man", "does": "lifts a foot", "speed": 0, "loops": False}}]
        g.save(self.folder / "m_lifts.gltf")
        clip = poses.Clip(self.folder / "m_lifts.gltf")

        def said(**more):
            poses.save(clip, clip.times, poses.Body(clip, np.arange(5)), self.folder / "new/lifts.gltf", 0.03, **more)
            return json.loads((self.folder / "new/lifts.gltf").read_text())["animations"][0]["extras"]

        self.assertEqual(said(), {"for": "man", "does": "lifts a foot", "speed": 0.0, "loops": False, "contacts": {"left": [[0.0, 1.0]], "right": [[0.0, 0.5]]}})
        # Below a floor that is lower, nobody stands on it.
        self.assertEqual(said(ground=-0.3)["contacts"], {"left": [], "right": []})
        self.assertEqual(said(speed=1.0)["lead"], 0.0)

    def test_a_clip_for_someone(self):
        self.assertEqual(people_labels.clip_of("man", "idle_neutral_01"), "m_idle_neutral_01")
        with self.refused("no clip 'flies' for a woman", "idle_neutral_01"):
            people_labels.clip_of("woman", "flies")


if __name__ == "__main__":
    unittest.main()
