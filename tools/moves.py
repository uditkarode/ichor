# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1", "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1",
# ]
# ///
"""Makes the movements of action games for the people of the library: aiming, fighting, climbing, swimming, driving and more.

Run it with: uv run tools/moves.py [NAME ...]
It downloads motions of Mesh2Motion (CC0) and of the Open Motion Project by ACCAD, The Ohio State University (CC BY 3.0) to
assets/cache/moves, and writes clips to assets/people/clips and pictures of them to out/moves. `MOVES` says what each of them is, and
tools/labels/moves what the bones of the files are.
"""
import json
import sys
import urllib.request
import zipfile

import numpy as np
from scipy.spatial.transform import Rotation

import bvh
import figure_motion as motion
from add_clip import PEOPLE, ROOT, Doll, Library, make, options, sheet, write
from figure_bones import Rig
from figure_read import Refused
from pack import put

CACHE = ROOT / "assets/cache/moves"
# Where the files of each site are, and what their bones are, in tools/labels/moves.
SITES = {
    "Mesh2Motion": ("https://raw.githubusercontent.com/Mesh2Motion/mesh2motion-app/HEAD/static/assets/human/animations/", "mesh2motion.body.json"),
    "ACCAD": ("https://accad.osu.edu/sites/accad.osu.edu/files/", "accad.body.json"),
}  # fmt: skip


def kicks_ahead(side):
    """Turns a motion so that the foot of a side, "L" or "R", is straight ahead where it is highest."""

    def change(std, m, times):
        at = motion.settle(std, m)
        foot = at[:, std.index[f"{side} Toe0"]]
        f = np.argmax(foot[:, 1])
        way = foot[f] - at[f, std.index["Pelvis"]]
        q = Rotation.from_rotvec([0, -np.arctan2(way[0], way[2]), 0]).as_matrix()
        m.turn, m.root = np.einsum("ab,fnbc->fnac", q, m.turn), m.root @ q.T

    return change


PATHS = {}


def carried(std, m, times):
    """Takes the way of the body over the edge out of a clip, and keeps it as [part of the time, up, ahead] for the rules to move them."""
    up = np.minimum(np.maximum.accumulate(m.root[:, 1] - m.root[-1, 1]), 0)
    ahead = m.root[:, 2] - m.root[-1, 2]
    if std.like == "woman":
        own = PATHS["pull_up"]
        up, ahead = (np.interp(np.linspace(0, 1, len(times)), own[:, 0], own[:, k]) for k in (1, 2))
    else:
        PATHS["pull_up"] = np.stack([np.linspace(0, 1, len(times)), up, ahead], 1)
    m.root[:, 1] -= up
    m.root[:, 2] -= ahead


# What each clip is: the site and the file that it is from, what someone does in it, and how it is made of the motion, with the `options` of
# add_clip.py. A file of ACCAD is in the pack that is named before it. Bones there lie in a heap at rest, so `moment` is the second at which the
# body stands the straightest.
MOVES = {
    "stance_aim_pistol": ("Mesh2Motion", "pistol-idle-aim", {"does": "aims a pistol with both hands", "loops": True, "way": "arms"}),
    "stance_aim_rifle": ("Mesh2Motion", "rifle-fire", {"does": "aims a rifle from the shoulder", "begin": 1.05, "end": 1.2, "loops": True, "way": "arms"}),
    "stance_block": ("ACCAD", "Male2_bvh/Male2_E17_BlockMiddleHigh", {"does": "holds both arms up against blows", "moment": 0.0, "by_hips": True, "begin": 0.8, "end": 1.1, "loops": True, "way": "arms"}),
    "stance_crouch": ("Mesh2Motion", "crouch-idle", {"does": "crouches", "loops": True, "way": "low"}),
    "stance_crawl": ("ACCAD", "Male1_bvh/Male1_A11_CrawlForward", {"does": "crawls on hands and knees", "moment": 1.165, "by_hips": True, "begin": 4.7333, "end": 6.7000, "loops": True, "speed": {"man": 0.4439, "woman": 0.461}, "way": "along"}),
    "stance_climb": ("Mesh2Motion", "climb-ladder", {"does": "climbs a ladder", "end": 1.2, "loops": True, "speed": {"man": 0.6834, "woman": 0.6834}, "way": "up"}),
    "stance_swim": ("Mesh2Motion", "swim-fwd", {"does": "swims on the front", "loops": True, "speed": {"man": 0.9, "woman": 0.9}, "height": "water", "way": "along"}),
    "stance_float": ("Mesh2Motion", "swim-idle", {"does": "treads water", "loops": True, "height": "water", "way": "stays"}),
    "stance_push": ("Mesh2Motion", "push", {"does": "pushes something heavy ahead", "loops": True, "speed": {"man": 0.2351, "woman": 0.2475}, "way": "walks"}),
    "stance_drive": ("Mesh2Motion", "driving", {"does": "sits and holds a steering wheel", "loops": True, "height": "seat", "way": "stays"}),
    "stance_ride": ("Mesh2Motion", "mount-idle", {"does": "sits astride and holds reins", "loops": True, "height": "seat", "way": "stays"}),
    "act_shoot_pistol": ("Mesh2Motion", "pistol-fire", {"does": "shoots a pistol once", "end": 0.46}),
    "act_reload_pistol": ("Mesh2Motion", "pistol-reload", {"does": "puts a new magazine into a pistol"}),
    "act_shoot_rifle": ("Mesh2Motion", "rifle-fire", {"does": "shoots a rifle once", "end": 0.5}),
    "act_reload_rifle": ("Mesh2Motion", "rifle-reload", {"does": "puts a new magazine into a rifle"}),
    "act_punch": ("Mesh2Motion", "punch-cross", {"does": "punches with the rear hand"}),
    "act_kick": ("ACCAD", "Male2_bvh/Male2_G2_FrontKick", {"does": "kicks ahead", "moment": 1.121, "by_hips": True, "begin": 0.3, "end": 1.6, "change": kicks_ahead("R")}),
    "act_swing": ("Mesh2Motion", "two-handed-horizontal-swing", {"does": "swings something long with both hands from the side"}),
    "act_slash": ("Mesh2Motion", "sword-attack", {"does": "slashes with a sword"}),
    "act_hit": ("Mesh2Motion", "hit-chest", {"does": "is hit in the chest", "stretch": 1.7, "hangs": {"left": True, "right": True}}),
    "act_pull_up": ("Mesh2Motion", "ledge-climb-up", {"does": "pulls themselves up over an edge", "change": carried, "stands": (3.2, 3.46)}),
}


def source_of(moves, site, clip, moment):
    """The motion of a file with what its bones are."""
    bones = json.loads((ROOT / "tools/labels/moves" / SITES[site][1]).read_text())["bones"]
    pose = moves.placed(moves.rest) if moment is None else moves.placed(moves.at(clip, np.array([moment])))[0]
    rig = Rig(moves.names, moves.parents, pose[:, :3, 3], {b: moves.names.index(n) for b, n in bones.items()})
    return motion.Source(moves, rig, pose, moment is not None)


def fetch(site, name):
    address = SITES[site][0]
    if site == "Mesh2Motion":
        to = CACHE / f"{name}.glb"
        if not to.exists():
            with urllib.request.urlopen(f"{address}{name}.glb", timeout=60) as r:
                put(to, r.read())
        return to
    folder, file = name.split("/")
    if not (CACHE / folder).exists():
        pack = CACHE / f"{folder}.zip"
        asked = urllib.request.Request(f"{address}{folder}.zip", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(asked, timeout=300) as r:
            put(pack, r.read())
        with zipfile.ZipFile(pack) as z:
            for n in z.namelist():
                if n.endswith(".bvh"):
                    (CACHE / folder).mkdir(exist_ok=True)
                    put(CACHE / folder / n.split("/")[-1], z.read(n))
    return CACHE / folder / f"{file}.bvh"


def told(name):
    """The site and the file of a clip, and what `MOVES` says about it."""
    if name not in MOVES:
        raise Refused(f"there is no movement {name}", MOVES, "uv run tools/moves.py act_kick")
    site, file, given = MOVES[name]
    if site not in SITES:
        raise Refused(f"{name} is from {site!r}, which is none of the sites", SITES)
    if site == "ACCAD" and "moment" not in given:
        raise Refused(f"{name} does not say its moment. The bones in {file}.bvh lie in a heap at rest, so it needs the second at which the body stands the straightest")
    return site, file, dict(given)


def only(moves, name, clip):
    """The clip of a file that a movement is made of: the one that `MOVES` names, or the only one that there is."""
    if clip is None and len(moves.clips) > 1:
        raise Refused(f"{moves.path.name} has {len(moves.clips)} clips. Say in MOVES which one {name} is made of", moves.clips, f'"clip": "{next(iter(moves.clips))}"')
    if clip is not None:
        moves.need(clip)
    return clip or next(iter(moves.clips))


def main():
    wanted = [(name, *told(name)) for name in sys.argv[1:] or MOVES]
    CACHE.mkdir(parents=True, exist_ok=True)
    library = Library()
    doll = Doll(library.std["man"])
    for name, site, file, given in wanted:
        path = fetch(site, file)
        moves = bvh.read(path) if path.suffix == ".bvh" else motion.read(path)
        clip = only(moves, name, given.pop("clip", None))
        source = source_of(moves, site, clip, given.pop("moment", None))
        made, tells, times = make(library, source, name, clip, options(**given))
        std, m, _ = made["man"]
        at = motion.settle(std, m)
        tells["hands"] = {s: np.round(at[len(at) // 2, std.index[f"{s} Hand"]], 2).tolist() for s in "LR"}
        write(made, times, name, PEOPLE / "clips" / f"{name}.gltf")
        sheet(doll, m, times, ROOT / "out/moves" / f"{name}.png", name, scale=170)
        if notes := moves.left_out + source.notes:
            tells["notes"] = notes
        print(json.dumps(tells), flush=True)
    if "pull_up" in PATHS:
        path = PATHS["pull_up"]
        print("pull_up:", [[round(float(np.interp(t, path[:, 0], path[:, k])), 3) for k in range(3)] for t in np.linspace(0, 1, 15)])


if __name__ == "__main__":
    try:
        main()
    except Refused as e:
        sys.exit(e.why + (f". There are: {', '.join(map(str, e.valid))}" if e.valid else "") + (f"\nFor example: {e.example}" if e.example else ""))
