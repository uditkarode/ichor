# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "meshoptimizer==0.2.30a0", "numba", "pillow==13.0.0", "numpy", "scipy", "ufbx==0.0.13"]
# ///
"""Gives scanned people bones to walk with: it writes scans of tools/scans.py as figures, each with a clip that stands and one
that walks, for the walkers of tools/honore_people.py.

Run it with: uv run tools/walkers.py [NAME ...], after tools/people.py. NAME is that of a walker in WALKERS.

It works like tools/seated.py, with an upright pose. The clips are those of assets/people, for limbs as long as those of the scan.
"""
import concurrent.futures as futures
import sys

import numpy as np
from scipy.spatial.transform import Rotation

import hair
import people_labels
import poses
import seated
from poses import unit
from seated import CLIPS, ROOT, Guest, axes, recolored, shown

# Those who walk are seldom near the camera: shares of the triangles for up to 3.7 m, up to 11.5 m and beyond.
LEVELS = ((0.38, 0.001), (0.10, 0.004), (0.03, 0.012))
WIDE = 2048


class Walker(Guest):
    """`gait` is the clip that they walk with, and `arms` how many degrees their arms are farther from the trunk than in it."""

    def __init__(self, scan, gait="walk_neutral_02", arms=0.0, **more):
        super().__init__(scan, **more)
        self.gait, self.arms = gait, arms


def olive_top(b, light):
    """A top of orange and beige becomes olive."""
    return recolored(light, shown(b, garment="shirt"), (0.075, 0.070, 0.045))


def dark_jeans(b, light):
    """Light jeans become dark."""
    return recolored(light, shown(b, garment="jeans"), (0.030, 0.034, 0.046))


WALKERS = {
    "coat": Walker("HSR0081-Body-004", "walk_neutral_01", arms=4, armpit=0.5, hem=0.62, dye=dark_jeans),
    "suit": Walker("HSR0112-Body-062", "walk_neutral_02", arms=3, armpit=0.5),
    "sweater": Walker("HSR0040-Body-037", "walk_neutral_01", arms=4, armpit=0.5, dye=dark_jeans),
    "hoodie": Walker("HSR0161-Body-006", "walk_neutral_02", arms=5, armpit=0.5),
    "bomber": Walker("HSR0042-Body-011", "walk_cool_01", arms=5, armpit=0.5, dye=seated.jacket((0.085, 0.058, 0.042))),
    "scarf": Walker("HSR0027-Body-004", "walk_neutral_01", arms=5, armpit=0.5),
    "curls": Walker("HSR0027-Body-053", "walk_self-assured", arms=4, armpit=0.6, stub=0.03, dye=olive_top),
}


class Upright(seated.Pose):
    """Someone who stands with their feet flat on the ground. `legs` is how long their legs are beside those of the clips."""

    def __init__(self, b, clip, standing):
        now, bones, high = poses.Body(clip, [0]), b.bones, []
        flat = {}
        for s in "LR":
            foot, toe = f"{s} Foot", f"{s} Toe0"
            ankle, ball = now[foot][0], now[toe][0]
            ahead = ball - ankle
            flat[s] = now.facing(foot).as_matrix()[0].T @ axes(ahead, np.cross(ahead, [0, 1, 0]))
            down, above = bones.soles[s]
            up = -down
            high.append(above)
            # The joint of the toes comes to where it is in the clips when the shoe is flat.
            way = bones.at[toe] - bones.at[foot]
            way = unit(way - up * (way @ up)) * np.hypot(ahead[0], ahead[2]) / -ahead[1] - up
            bones.at[toe] = bones.at[foot] + way * (above - ball[1])
            bones.turns[foot] = axes(way, np.cross(way, up))
        self.pose, by = None, seated.lengths(bones, now)
        for n in ("Clavicle", "UpperArm", "Forearm", "Hand", "Calf", "Foot"):
            by[f"L {n}"] = by[f"R {n}"] = (by[f"L {n}"] + by[f"R {n}"]) / 2
        thigh, calf = (np.linalg.norm(now[f"L {a}"][0] - now[f"L {b}"][0]) for a, b in (("Thigh", "Calf"), ("Calf", "Foot")))
        self.legs = float((thigh * by["L Calf"] + calf * by["L Foot"]) / (thigh + calf))
        hips, drops = now["Root"][0][1], []
        for s in "LR":
            n, drop = f"{s} Foot", {}
            while n != "Root":
                up = clip.names[clip.parents[clip.names.index(n)]]
                drop[n], n = (now[up][0][1] - now[n][0][1]) * by.get(n, 1.0), up
            drops.append(drop)
        ground = np.mean([sum(d.values()) for d in drops]) + np.mean(high)
        by["Root"] = float(ground / hips)
        for s, above, drop in zip("LR", high, drops):
            # Both soles are on the ground, though one ankle is higher above its sole.
            leg = drop[f"{s} Calf"] + drop[f"{s} Foot"]
            for n in ("Calf", "Foot"):
                by[f"{s} {n}"] *= float((ground - above - sum(drop.values()) + leg) / leg)
        self.lengths = by
        self.take(resized(clip, by, b.guest.arms), 0, standing)
        for s in "LR":
            self.turns[f"{s} Foot"] = self.body.facing(f"{s} Foot").as_matrix()[0] @ flat[s]


def resized(clip, by, arms):
    """A clip in place, for bones that are longer by the factors `by`, with arms that are `arms` degrees farther out."""
    for name, times in by.items():
        clip.move[:, clip.names.index(name)] *= times
    root = clip.move[:, clip.names.index("Root")]
    root -= (root[-1] - root[0]) * [1, 0, 1] * np.linspace(0, 1, len(root))[:, None]
    body = poses.Body(clip, np.arange(len(clip.times)))
    for s, out in (("L", 1), ("R", -1)):
        body.rotate(f"{s} UpperArm", Rotation.from_rotvec([0, 0, np.radians(arms) * out]))
    return body


def walk(p, folder):
    """Makes the figure and the clips of one of the walkers of tools/honore_people.py."""
    guest, who = WALKERS[p["scan"]], people_labels.who_is(p["figure"])
    b = seated.Body(guest)
    b.cut()
    b.weigh()
    given, standing = seated.rig(p["figure"])
    clips = {kind: poses.Clip(CLIPS / f"{people_labels.clip_of(who, name)}.gltf") for kind, name in (("stands", "idle_neutral_01"), ("walks", guest.gait))}
    pose = Upright(b, clips["stands"], standing)
    counts = seated.write(b, b.bent(pose.at, pose.turns), pose, folder, p["figure"], given, LEVELS, WIDE)
    walks = resized(clips["walks"], pose.lengths, guest.arms)
    for (kind, clip), body in zip(clips.items(), (pose.body, walks)):
        poses.save(clip, clip.times, body, folder / "clips" / f"{p[kind]}.gltf", b.bones.ball(), clip.said["speed"] * pose.legs)
    return f"walks {p['scan']}: {counts} triangles of {guest.scan}, legs {pose.legs:.2f}, {clips['walks'].said['speed'] * pose.legs:.2f} m/s"


def chosen(names, walking):
    """One of each kind of walker in `walking`, or those with the names."""
    there = {p["scan"]: p for p in walking}
    if unknown := [n for n in names if n not in there]:
        raise SystemExit(f"there is no walker called {', '.join(unknown)}, only {', '.join(there)}")
    return [there[n] for n in names or there]


def make(people, folder):
    with futures.ProcessPoolExecutor(4) as pool:
        for line in pool.map(walk, people, [folder] * len(people)):
            print(line, flush=True)
    hair.main(folders=("honore/people",))


if __name__ == "__main__":
    from honore_people import WALKING

    make(chosen(sys.argv[1:], WALKING), ROOT / "assets/honore/people")
