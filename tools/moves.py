# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "ufbx==0.0.13", "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1",
#     "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1", "usd-core==26.11",
# ]
# ///
"""Makes the movements of action games for the people of the library: aiming, fighting, climbing, swimming, driving and more.

Run it with: uv run tools/moves.py [NAME ...]
It downloads motions of Mesh2Motion (CC0) and of the Open Motion Project by ACCAD, The Ohio State University (CC BY 3.0) to
assets/cache/moves, and writes clips to assets/people/clips and pictures of them to out/moves.
"""
import json
import sys
import urllib.request
import zipfile

import numpy as np
from scipy.spatial.transform import Rotation

import figure_motion as motion
from add_clip import PEOPLE, ROOT, Doll, Library, make, options, sheet, write
from pack import put

CACHE = ROOT / "assets/cache/moves"
MESH2MOTION = "https://raw.githubusercontent.com/Mesh2Motion/mesh2motion-app/HEAD/static/assets/human/animations/"
ACCAD = "https://accad.osu.edu/sites/accad.osu.edu/files/"


def by_feet(std, m, times):
    """Meters a second at which a foot on a rung goes down beside the body, which stays where it is."""
    at = motion.settle(std, m)
    feet = np.stack([at[:, std.index[f"{s} Toe0"], 1] for s in "LR"], 1)
    down = -np.gradient(feet, times[1] - times[0], axis=0)
    return float(np.median(down[down > 0.15]))


def kicks_ahead(std, m, times):
    """Turns the motion so that the foot that comes highest goes straight ahead."""
    at = motion.settle(std, m)
    feet = np.stack([at[:, std.index[f"{s} Toe0"]] for s in "LR"], 1)
    f, k = np.unravel_index(np.argmax(feet[:, :, 1]), feet.shape[:2])
    way = feet[f, k] - at[f, std.index["Pelvis"]]
    q = Rotation.from_rotvec([0, -np.arctan2(way[0], way[2]), 0]).as_matrix()
    m.turn, m.root = np.einsum("ab,fnbc->fnac", q, m.turn), m.root @ q.T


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


# What each clip is: its file, and what is to be done with it. Those of ACCAD have a folder.
MOVES = {
    "stance_aim_pistol": ("pistol-idle-aim", {}),
    "stance_aim_rifle": ("rifle-fire", {"begin": 1.05, "end": 1.2, "loop": True}),
    "stance_block": ("Male2_bvh/Male2_E17_BlockMiddleHigh", {"begin": 0.8, "end": 1.1, "loop": True}),
    "stance_crouch": ("crouch-idle", {}),
    "stance_crawl": ("Male1_bvh/Male1_A11_CrawlForward", {"cycle": (3.0, 8.5, 1.4, 2.6)}),
    "stance_climb": ("climb-ladder", {"end": 1.2, "loop": True, "speed": by_feet}),
    "stance_swim": ("swim-fwd", {"loop": True, "speed": 0.9, "height": "water"}),
    "stance_float": ("swim-idle", {"height": "water"}),
    "stance_push": ("push", {"speed": "feet"}),
    "stance_drive": ("driving", {"height": "seat"}),
    "stance_ride": ("mount-idle", {"height": "seat"}),
    "act_shoot_pistol": ("pistol-fire", {"end": 0.46, "loop": False}),
    "act_reload_pistol": ("pistol-reload", {"loop": False}),
    "act_shoot_rifle": ("rifle-fire", {"end": 0.5, "loop": False}),
    "act_reload_rifle": ("rifle-reload", {"loop": False}),
    "act_punch": ("punch-cross", {"loop": False}),
    "act_kick": ("Male2_bvh/Male2_G2_FrontKick", {"begin": 0.3, "end": 1.6, "loop": False, "change": kicks_ahead}),
    "act_swing": ("two-handed-horizontal-swing", {"loop": False}),
    "act_slash": ("sword-attack", {"loop": False}),
    "act_hit": ("hit-chest", {"loop": False, "stretch": 1.7}),
    "act_pull_up": ("ledge-climb-up", {"loop": False, "change": carried, "stands": (0.93, 1.0)}),
}


def fetch(name):
    if "/" not in name:
        to = CACHE / f"{name}.glb"
        if not to.exists():
            with urllib.request.urlopen(f"{MESH2MOTION}{name}.glb", timeout=60) as r:
                put(to, r.read())
        return to
    folder, file = name.split("/")
    if not (CACHE / folder).exists():
        pack = CACHE / f"{folder}.zip"
        asked = urllib.request.Request(f"{ACCAD}{folder}.zip", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(asked, timeout=300) as r:
            put(pack, r.read())
        with zipfile.ZipFile(pack) as z:
            for n in z.namelist():
                if n.endswith(".bvh"):
                    (CACHE / folder).mkdir(exist_ok=True)
                    put(CACHE / folder / n.split("/")[-1], z.read(n))
    return CACHE / folder / f"{file}.bvh"


def cycle(library, source, clip, begin, end, shortest, longest):
    """The seconds between which a motion does the same thing once, so that it can begin again."""
    std = library.std["man"]
    times = np.arange(begin, end, 1 / motion.FPS)
    m = motion.give(source, source.motion.at(clip, times), std, library.fingers["man"])
    motion.face_front(std, m, not source.of_motion)
    use = [std.index[b] for b in ("Head", *[f"{s} {b}" for s in "LR" for b in ("Hand", "Forearm", "Foot", "Calf")])]
    at = motion.settle(std, m)[:, use] - m.root[:, None] * [1, 0, 1]
    speed = np.gradient(at, axis=0) * 4
    whole = np.concatenate([at, speed], 1)
    best = min(((np.linalg.norm(whole[a] - whole[b], axis=1).mean(), a, b) for a in range(len(times)) for b in range(a + int(shortest * motion.FPS), min(a + int(longest * motion.FPS), len(times)))))
    return times[best[1]], times[best[2]]


def main():
    wanted = sys.argv[1:] or list(MOVES)
    CACHE.mkdir(parents=True, exist_ok=True)
    library, told = Library(), {}
    doll = Doll(library.std["man"])
    for name in wanted:
        file, given = MOVES[name]
        given = dict(given)
        moves = motion.read(fetch(file))
        clip = next(iter(moves.clips))
        first, last = moves.clips[clip]
        source = motion.Source(moves, moves.at(clip, np.linspace(first, last, 120)))
        if span := given.pop("cycle", None):
            given["begin"], given["end"] = cycle(library, source, clip, *span)
            given["loop"] = True
        speed = given.pop("speed", "way")
        how = options(**given, speed="way" if callable(speed) else speed)
        made, tells, times = make(library, source, name, clip, how)
        if callable(speed):
            how.speed = speed(*made["man"][:2], times)
            made, tells, times = make(library, source, name, clip, how)
        std, m, _ = made["man"]
        at = motion.settle(std, m)
        tells["hands"] = {s: np.round(at[len(at) // 2, std.index[f"{s} Hand"]], 2).tolist() for s in "LR"}
        write(made, times, name, PEOPLE / "clips" / f"{name}.gltf", tells["loops"])
        sheet(doll, m, times, ROOT / "out/moves" / f"{name}.png", name, scale=170)
        print(json.dumps(tells), flush=True)
    if "pull_up" in PATHS:
        path = PATHS["pull_up"]
        print("pull_up:", [[round(float(np.interp(t, path[:, 0], path[:, k])), 3) for k in range(3)] for t in np.linspace(0, 1, 15)])


if __name__ == "__main__":
    main()
