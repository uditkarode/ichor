"""The camera of tools/honore.py, who is on its terrace, and how they sit and stand."""
import numpy as np
from scipy.spatial.transform import Rotation

import people_labels
import seated
import walkers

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


def someone(name, figure, at, heading, clip=None, seat=0.46, time=0.5, dye=(1, 1, 1), keeps=1.0, hair=(1, 1, 1), **pose):
    """`heading` is clockwise from the street, so 90 faces the café. Clothes are dyed with a color that is multiplied with
    what is left of their own, and so is hair. A pose makes a clip out of the clip `base`."""
    if clip is None:
        who = people_labels.who_is(figure)
        base = people_labels.clip_of(who, pose.pop("base", "sit_table_idle_neutral_01"))
        pose |= {"for": who, "base": base, "at": at, "heading": heading, "seat": seat, "time": time}
        clip = f"honore_{name}"
    return {"name": name, "figure": figure, "at": at, "heading": heading, "clip": clip, "seat": seat, "time": time, "dye": dye, "keeps": keeps, "hair": hair, "pose": pose}


def hand(at, elbow, fingers=None, palm=(0, -1, 0), curl=15, **more):
    x = {"at": at, "elbow": elbow} | more
    return x | ({"fingers": fingers, "palm": palm, "curl": curl} if fingers else {})


def foot(at, knee, toes):
    return {"at": at, "knee": knee, "toes": toes}


# Scanned people, whom tools/seated.py bends into these poses.
PLACED = [
    someone("hood", "Male_Scan_hood", (-0.33, -2.12), -38, head=seen(558, 925, -2.38), look=(-0.95, 0.80, -2.75),
        left=hand(seen(444, 1062, -2.42), seen(385, 1240, -2.12), (0.5, 0.75, -0.3), (0.7, -0.3, 0.4), 35, thumb=20),
        right=hand((-0.50, 0.79, -2.60), (-0.02, 0.75, -2.15), (-0.7, -0.1, -0.7), curl=20)),
    someone("shirt", "Male_Scan_shirt", (-0.02, -2.68), -112, hair=(1.3, 1.48, 1.65), shrug=8, twist=26, head=seen(812, 860, -2.60), look=(-1.3, 0.80, -2.70),
        left=hand(seen(775, 1036, -2.52), seen(985, 1100, -2.30), (-1, -0.2, -0.25), (0.1, -1, -0.3), 25, thumb=15),
        right=hand((-0.43, 0.80, -2.93), (-0.05, 0.72, -3.2), (-1, -0.12, 0.2), curl=50)),
    someone("cap", "Male_Scan_cap", (1.28, -4.38), 212, head=seen(1372, 785, -3.98), look=(1.42, 0.85, -3.35), tilt=-6,
        right=hand(seen(1380, 855, -3.90), seen(1322, 990, -3.98), (-0.12, 1, -0.05), (-0.1, 0.05, -1), 6),
        left=hand(seen(1450, 975, -4.08), seen(1530, 960, -4.4), (-1, -0.05, 0.25), curl=15),
        right_foot=foot(seen(1262, 1292, -3.72), seen(1268, 1030, -3.7), (-0.25, 0, 1)), left_foot=foot((1.44, 0.10, -3.92), (1.55, 0.8, -3.7), (0.1, 0, 1))),
    someone("black", "Female_Scan_black", (1.75, -3.40), -55, dye=(0.94, 1.0, 1.18), hair=(0.90, 0.56, 0.44), head=seen(1677, 815, -3.37), look=(1.41, 0.85, -3.61),
        left=hand((1.526, 0.945, -3.35), (1.67, 0.80, -3.11), (0.06, -0.25, -0.96), (-0.29, -0.95, 0.14), 12),
        right=hand((1.627, 0.845, -3.491), (1.93, 0.80, -3.67), (-0.92, 0.12, -0.27), (-0.06, 0.9, 0.36), 0),
        left_foot=foot((1.42, 0.10, -3.50), (1.25, 0.9, -3.62), (-0.8, 0, -0.6)), right_foot=foot((1.53, 0.10, -3.70), (1.25, 0.9, -3.95), (-0.95, 0, -0.2))),
    someone("green", "Female_Scan_green", (0.60, -5.17), 72, head=seen(1178, 800, -5.0), look=(1.15, 0.80, -5.15),
        right=hand(seen(1208, 832, -4.90), seen(1236, 910, -4.86), (-0.35, 1, 0.0), (-1, -0.2, 0.0), 14),
        left=hand(seen(1200, 830, -5.16), seen(1230, 905, -5.33), (-0.35, 1, 0.0), (-1, -0.2, 0.0), 14)),
    someone("blond", "Female_Scan_blond", (1.35, -5.80), 200, head=seen(1268, 802, -5.38), look=(1.05, 0.75, -4.70), tilt=8,
        right=hand(seen(1254, 838, -5.18), seen(1250, 915, -5.2), (0.15, 1, -0.15), (0.05, -0.1, -1), 12),
        left=hand((1.38, 0.77, -5.35), (1.75, 0.8, -5.6), (-1, 0, 0.3))),
    someone("gray", "Male_Scan_gray", (-0.08, -4.10), -100, head=seen(702, 868, -3.88), look=(-0.92, 0.72, -4.35),
        left=hand((-0.44, 0.785, -4.30), (-0.12, 0.72, -3.80), (-0.9, -0.1, -0.35), curl=30), right=hand(seen(672, 916, -4.28), (-0.2, 0.7, -4.75), (-0.9, -0.3, 0.2), curl=40)),
    someone("tank", "Female_Scan_tank", (-1.20, -5.30), 80, head=seen(672, 800, -5.2), look=(-0.34, 1.02, -4.91),
        left=hand((-0.86, 0.77, -5.66), (-1.1, 0.7, -5.75), (0.8, 0, -0.4)), right=hand((-0.90, 0.635, -5.19), (-1.18, 0.70, -4.98), (1, -0.05, -0.05))),
    someone("specs", "Female_Scan_specs", (-1.20, -6.25), 88, head=seen(714, 800, -6.2), look=(-0.18, 1.02, -5.71),
        right=hand((-0.86, 0.79, -5.98), (-1.15, 0.75, -5.9), (1, 0, -0.15), (0, -0.5, -1)), left=hand((-1.04, 0.79, -6.22), (-1.25, 0.70, -6.55), (1, 0, 0.35), curl=50)),
    someone("dark", "Male_Scan_dark", (0.0, -4.95), -95, head=seen(797, 798, -4.9), look=(-0.95, 1.00, -5.23),
        left=hand((-0.35, 0.785, -4.60), (0.02, 0.72, -4.50), (-1, 0, -0.1), curl=45), right=hand((-0.42, 0.785, -4.84), (-0.08, 0.72, -5.15), (-0.8, 0, 0.5))),
    someone("hat", "Female_Scan_hat", (0.06, -5.75), -95, head=seen(866, 803, -5.7), look=(-0.75, 0.80, -5.95),
        left=hand((-0.44, 0.785, -5.84), (-0.05, 0.72, -5.45), (-0.9, 0, -0.45)), right=hand((-0.44, 0.785, -6.04), (-0.05, 0.72, -6.15), (-1, 0, 0.1))),
    someone("long", "Female_Scan_long", (0.12, -6.45), -80, head=seen(918, 783, -6.4), look=(-0.91, 1.00, -6.21)),
    someone("lady", "Female_Scan_lady", (0.25, -8.40), 88, head=seen(987, 787, -8.3), look=(0.85, 0.78, -8.3),
        right=hand(seen(1018, 828, -8.15), (0.4, 0.75, -8.0), (1, 0.1, 0)), left=hand(seen(1034, 834, -8.5), (0.5, 0.75, -8.75), (1, 0.1, 0))),
    someone("puffer", "Male_Scan_puffer", (0.98, -6.72), -80, seat=0.0, base="idle_neutral_01", head=seen(1098, 697, -6.6), look=(0.2, 0.9, -6.4),
        left=hand((0.62, 0.92, -6.42), (0.95, 1.0, -6.3), (-1, -0.3, 0)), right=hand((0.60, 0.92, -6.85), (0.95, 1.0, -7.0), (-1, -0.3, 0))),
    someone("bun", "Female_Scan_bun", (2.0, -5.95), -80, head=seen(1432, 768, -5.95), look=(1.30, 0.80, -6.35)),
    # Guests at the tables behind.
    someone("back", "Male_Scan_back", (1.62, -4.95), 15, head=seen(1408, 790, -5.0), look=(1.75, 0.95, -5.9)),
    someone("tail", "Female_Scan_tail", (1.55, -7.35), 150, head=seen(1236, 745, -7.2), look=(1.30, 0.85, -6.5),
        left=hand((1.58, 0.77, -6.72), (1.80, 0.72, -7.0), (-0.2, 0, 1)), right=hand((1.32, 0.77, -6.72), (1.15, 0.72, -7.0), (0.2, 0, 1))),
    someone("guest", "Male_Scan_guest", (1.35, -8.75), -95, look=(0.4, 1.1, -8.4)),
]

# Corners of ways through the street: from a passage beside the shops along the café, from the far end of the street, on the
# sidewalk across the street, and over the street behind the parked cars. All of them end behind the camera.
CAFE = [(-1.55, -16.0), (-1.95, -9.6), (-1.95, -4.4), (-1.60, 2.0), (-1.0, 26.0)]
PASSAGE = [(3.2, -22.6), (-0.7, -21.6), *CAFE]
ALONG = [(-1.5, -56.0), (-1.6, -30.0), *CAFE]
ACROSS = [(-14.8, -56.0), (-14.8, -34.0), (-14.8, -14.0), (-14.8, 26.0)]
OVER = [(-14.8, -56.0), (-14.6, -35.0), (-5.6, -27.0), (-1.8, -25.0), *CAFE]


def walker(name, figure, at, way, pace=1.0):
    """Someone of tools/walkers.py who goes along `way` again and again, and begins at `at`. `pace` is how fast they are
    beside the clip that they walk with."""
    who = figure.removeprefix("Female_Scan_walks_").removeprefix("Male_Scan_walks_")
    return {"name": name, "scan": who, "figure": figure, "stands": f"honore_{who}_stands", "walks": f"honore_{who}_walks", "at": at, "way": way, "pace": pace}


WALKING = [
    walker("coat", "Female_Scan_walks_coat", (-2.02, -9.75), PASSAGE),
    walker("sweater", "Male_Scan_walks_sweater", (-1.56, -10.6), ALONG),
    walker("bomber", "Male_Scan_walks_bomber", (-1.62, -13.0), OVER),
    walker("suit", "Female_Scan_walks_suit", (-1.05, -13.8), ALONG),
    walker("hoodie", "Male_Scan_walks_hoodie", (-1.90, -18.5), ALONG[::-1]),
    walker("scarf", "Female_Scan_walks_scarf", (-1.20, -25.0), PASSAGE[::-1]),
    walker("curls", "Female_Scan_walks_curls", (-14.8, -31.0), ACROSS[::-1]),
    # Who follows when those above have passed the camera, far from the one of the same figure.
    walker("suit_2", "Female_Scan_walks_suit", (-1.45, -36.0), ALONG, 1.05),
    walker("bomber_2", "Male_Scan_walks_bomber", (-1.65, -47.0), ALONG),
    walker("hoodie_2", "Male_Scan_walks_hoodie", (-14.6, -44.0), ACROSS, 0.95),
    walker("sweater_2", "Male_Scan_walks_sweater", (-15.0, -19.0), ACROSS[::-1]),
    walker("curls_2", "Female_Scan_walks_curls", (-15.0, -52.0), ACROSS, 0.95),
]

# People who stand as they were scanned by tools/scans.py, across the street where nobody can see that they stand still: where,
# and which way they face.
SCANNED = [
    ("HSR0015-Body-009", (-12.95, -53.0), 176),
    ("HSR0028-Body-010", (-12.35, -53.8), 168),
    ("HSR0102-Body-019", (-11.75, -53.2), 183),
]


def make(folder):
    """Makes who is not there yet. After a change, tools/seated.py and tools/walkers.py make people again by their names."""
    missing = lambda people: list({p["figure"]: p for p in people if not (folder / p["figure"] / f"{p['figure']}.gltf").exists()}.values())
    seated.make(missing(PLACED), folder)
    walkers.make(missing(WALKING), folder)
