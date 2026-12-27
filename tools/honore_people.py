"""The camera of tools/honore.py, who is on its terrace, and how they sit and stand."""
import numpy as np
from scipy.spatial.transform import Rotation

import people
import poses
import wear

ROOT = people.ROOT

EYE = 1.42
# Degrees: where the camera looks, clockwise from the street, up, and how far it leans to the right.
YAW, PITCH, ROLL = 3.07, 2.24, 0.49
# 18 mm on a sensor of 23.5 by 15.67 mm.
FOV = 2 * np.arctan(15.67 / 2 / 18.0)
VIEW = Rotation.from_euler("YXZ", [-YAW, PITCH, -ROLL], degrees=True)


def seen(u, v, z):
    """The place at a depth that the camera sees at a point of a picture 2000 wide."""
    d = VIEW.apply([(u - 1000) / 1532, -(v - 666.7) / 1532, -1.0])
    return np.array([0, EYE, 0]) + d * (z / d[2])


def someone(name, figure, at, heading, clip=None, seat=0.46, time=0.5, dye=(1, 1, 1), keeps=1.0, hair=(1, 1, 1), wears=None, **pose):
    """`heading` is clockwise from the street, so 90 faces the café. Clothes are dyed with a color that is multiplied with
    what is left of their own, and so is hair. A pose makes a clip out of the clip `base`."""
    source, figure = figure, f"{figure}_{name}" if wears else figure
    woman = "Female" in figure
    if clip is None:
        base = pose.pop("base", "sit_table_idle_neutral_01")
        pose |= {"base": f"{'f' if woman else 'm'}_{base}", "at": at, "heading": heading, "seat": seat, "time": time}
        clip = f"honore_{name}"
    return {"name": name, "figure": figure, "at": at, "heading": heading, "clip": clip, "seat": seat, "time": time, "dye": dye, "keeps": keeps, "hair": hair, "source": source, "wears": wears, "pose": pose}


def hand(at, elbow, fingers=None, palm=(0, -1, 0), curl=15, **more):
    x = {"at": at, "elbow": elbow} | more
    return x | ({"fingers": fingers, "palm": palm, "curl": curl} if fingers else {})


def foot(at, knee, toes):
    return {"at": at, "knee": knee, "toes": toes}


PLACED = [
    someone("hood", "Male_Adult_10", (-0.33, -2.12), -38, dye=(0.10, 0.10, 0.115), keeps=0.0, wears={"hood_color": (0.15, 0.15, 0.17), "hood_knit": ("../../textures/knit_normal.dds", 0.045)}, head=seen(558, 925, -2.38), look=(-0.95, 0.80, -2.75),
        left=hand(seen(444, 1062, -2.42), seen(385, 1240, -2.12), (0.5, 0.75, -0.3), (0.7, -0.3, 0.4), 35, thumb=20),
        right=hand((-0.50, 0.79, -2.60), (-0.02, 0.75, -2.15), (-0.7, -0.1, -0.7), curl=20)),
    someone("shirt", "Male_Adult_11", (-0.02, -2.68), -112, dye=(0.24, 0.28, 0.36), keeps=0.4, wears={"dark_glasses": True}, shrug=34, twist=26, head=seen(812, 860, -2.60), look=(-1.3, 0.80, -2.70),
        left=hand(seen(775, 1036, -2.52), seen(985, 1100, -2.30), (-1, -0.2, -0.25), (0.1, -1, -0.3), 25, thumb=15),
        right=hand((-0.44, 0.86, -2.98), (-0.05, 0.75, -3.2), (-1, -0.25, 0.25), curl=40)),
    someone("cap", "Delivery_Male_01", (1.28, -4.38), 212, dye=(0.14, 0.13, 0.16), keeps=0.12, hair=(1.9, 2.0, 2.6), head=seen(1372, 785, -3.98), look=(1.42, 0.85, -3.35), tilt=-6,
        right=hand(seen(1380, 855, -3.90), seen(1322, 990, -3.98), (-0.12, 1, -0.05), (-0.1, 0.05, -1), 6),
        left=hand(seen(1450, 975, -4.08), seen(1530, 960, -4.4), (-1, -0.05, 0.25), curl=15),
        right_foot=foot(seen(1262, 1292, -3.72), seen(1268, 1030, -3.7), (-0.25, 0, 1)), left_foot=foot((1.44, 0.10, -3.92), (1.55, 0.8, -3.7), (0.1, 0, 1))),
    someone("black", "Female_Adult_08", (1.75, -3.40), -80, dye=(0.045, 0.045, 0.055), keeps=0.0, hair=(0.25, 0.2, 0.2), wears={"long_sleeves": True}, head=seen(1688, 815, -3.35), look=(1.25, 0.72, -3.80),
        left=hand(seen(1592, 1022, -3.27), seen(1690, 1130, -3.1), (-0.55, 0.8, -0.1), (0.1, 0.3, -1), 32, thumb=20),
        right=hand(seen(1632, 966, -3.55), seen(1690, 1040, -3.75), (-1, 0.12, 0.2), (0, -0.9, 0.5), 22, thumb=15),
        left_foot=foot(seen(1388, 1243, -3.30), (0.9, 1.3, -3.3), (-1, -0.35, 0.1)), right_foot=foot((1.38, 0.10, -3.56), (1.0, 0.9, -3.5), (-1, 0, -0.1))),
    someone("green", "Female_Adult_02", (0.60, -5.17), 72, dye=(0.60, 0.64, 0.34), keeps=0.6, head=seen(1178, 800, -5.0), look=(1.15, 0.80, -5.15),
        right=hand(seen(1222, 838, -4.88), seen(1238, 910, -4.86), (-0.35, 1, 0.0), (-1, -0.2, 0.0), 14),
        left=hand(seen(1212, 836, -5.20), seen(1230, 905, -5.33), (-0.35, 1, 0.0), (-1, -0.2, 0.0), 14)),
    someone("blond", "Female_Adult_13", (1.35, -5.80), 200, dye=(0.12, 0.12, 0.14), keeps=0.3, head=seen(1268, 802, -5.38), look=(1.05, 0.75, -4.70), tilt=8,
        right=hand(seen(1254, 838, -5.18), seen(1250, 915, -5.2), (0.15, 1, -0.15), (0.05, -0.1, -1), 12),
        left=hand((1.38, 0.77, -5.35), (1.75, 0.8, -5.6), (-1, 0, 0.3))),
    someone("gray", "Male_Adult_03", (-0.08, -4.10), -100, dye=(4.0, 3.9, 3.9), keeps=0.2, head=seen(702, 868, -3.88), look=(-0.92, 0.72, -4.35),
        left=hand(seen(712, 948, -3.98), (-0.15, 0.7, -3.6), (-0.8, -0.35, -0.3), curl=40), right=hand(seen(672, 916, -4.28), (-0.2, 0.7, -4.75), (-0.9, -0.3, 0.2), curl=40)),
    someone("tank", "Female_Party_01", (-1.20, -5.30), 80, dye=(0.03, 0.03, 0.035), keeps=0.0, wears={"dark_glasses": True}, head=seen(672, 800, -5.2), look=(0.3, 1.10, -5.0),
        left=hand((-0.86, 0.77, -5.66), (-1.1, 0.7, -5.75), (0.8, 0, -0.4)), right=hand((-0.80, 0.77, -5.12), (-1.05, 0.7, -4.85), (1, 0, 0.1))),
    someone("specs", "Business_Female_02", (-1.20, -6.25), 88, dye=(0.4, 0.4, 0.45), keeps=0.3, head=seen(714, 800, -6.2), look=(0.2, 1.1, -5.8)),
    someone("dark", "Male_Adult_02", (0.0, -4.95), -95, dye=(0.12, 0.12, 0.14), keeps=0.2, head=seen(797, 798, -4.9), look=(-1.2, 1.1, -5.2)),
    someone("hat", "Male_Adult_07", (0.06, -5.75), -95, dye=(0.35, 0.26, 0.21), keeps=0.6, wears={"props": [("straw_hat", "top", (0.0, -0.08, 0.0), 1.05, (0.012, 0.012, 0.014))]}, head=seen(866, 803, -5.7), look=(-1.2, 1.0, -5.6)),
    someone("long", "Female_Adult_15", (0.12, -6.45), -80, dye=(0.5, 0.28, 0.17), keeps=0.0, hair=(1.5, 1.4, 1.1), head=seen(918, 783, -6.4), look=(-1.2, 1.1, -6.3)),
    someone("lady", "Female_Adult_09", (0.25, -8.40), 88, dye=(6.0, 5.1, 4.8), keeps=0.2, hair=(5.0, 4.6, 4.4), head=seen(987, 787, -8.3), look=(1.2, 0.9, -8.3),
        right=hand(seen(1018, 828, -8.15), (0.4, 0.75, -8.0), (1, 0.1, 0)), left=hand(seen(1034, 834, -8.5), (0.5, 0.75, -8.75), (1, 0.1, 0))),
    someone("puffer", "Male_Adult_14", (0.98, -6.72), -80, seat=0.0, base="idle_neutral_01", dye=(0.035, 0.06, 0.15), keeps=0.0, head=seen(1098, 697, -6.6), look=(0.2, 0.9, -6.4),
        left=hand((0.62, 0.92, -6.42), (0.95, 1.0, -6.3), (-1, -0.3, 0)), right=hand((0.60, 0.92, -6.85), (0.95, 1.0, -7.0), (-1, -0.3, 0))),
    someone("bun", "Female_Party_02", (2.0, -5.95), -80, dye=(6.0, 5.4, 5.4), keeps=0.0, head=seen(1432, 768, -5.95), look=(0.8, 1.0, -6.2)),
    # Guests at the tables behind.
    someone("back", "Male_Adult_02", (1.78, -5.02), 205, dye=(0.34, 0.40, 0.50), keeps=0.3, head=seen(1440, 772, -4.75), look=(1.45, 0.8, -4.2)),
    someone("tail", "Female_Adult_04", (1.55, -7.35), 150, dye=(0.05, 0.05, 0.06), keeps=0.0, hair=(0.3, 0.25, 0.25), head=seen(1236, 745, -7.2), look=(1.0, 0.9, -8.0)),
    someone("guest", "Male_Adult_16", (1.35, -8.75), -95, dye=(0.40, 0.42, 0.50), keeps=0.2, look=(0.4, 1.1, -8.4)),
    someone("friend", "Female_Adult_13", (0.62, -9.25), 160, dye=(1.6, 0.5, 0.5), keeps=0.2, look=(0.9, 0.9, -8.4)),
    someone("curls", "Female_Adult_04", (-1.86, -9.0), 170, "walk_neutral_01", 0.0, dye=(1.5, 1.5, 1.3), keeps=0.5),
    someone("vest", "Business_Male_04", (-1.55, -9.7), 172, "walk_neutral_01", 0.0, 0.3),
    someone("brown", "Male_Adult_16", (-1.52, -13.0), 175, "walk_neutral_02", 0.0, dye=(0.22, 0.17, 0.13), keeps=0.2),
    someone("orange", "Male_Adult_05", (-1.10, -13.6), 178, "walk_neutral_01", 0.0, 0.8, dye=(0.12, 0.10, 0.10), keeps=0.5),
]


# Figures and clips that only this scene needs. They stay out of assets/people, whose people walk in every other scene.
FIGURES = """Male_Adult_10 Female_Adult_13 Female_Adult_04 Female_Adult_09 Female_Party_01 Female_Party_02
Male_Adult_03 Male_Adult_07 Male_Adult_11 Delivery_Male_01""".split()


def make(folder):
    folder.mkdir(parents=True, exist_ok=True)
    people.OUT = folder
    missing = [n for n in FIGURES if not (folder / n / f"{n}.gltf").exists()]
    if missing:
        for name, files in people.download(missing).items():
            print(people.person(name, files), flush=True)
    for p in PLACED:
        if p["wears"]:
            wear.dress(folder, p["figure"], p["source"], **p["wears"])
    out = {}
    for p in PLACED:
        if p["pose"]:
            out[p["name"]], lean = poses.make(p["pose"], ROOT / "assets/people/clips", folder / "clips" / f"{p['clip']}.gltf")
            miss = np.linalg.norm(out[p["name"]]["middle"] - p["pose"].get("head", out[p["name"]]["middle"]))
            print(f"pose {p['name']}: head {miss * 100:.0f} cm off, bent {lean[0]:.0f} to the front, {lean[1]:.0f} to the side, slumped {lean[2]:.0f}", flush=True)
    return out
