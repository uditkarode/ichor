# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "ufbx==0.0.13", "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1",
#     "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1", "usd-core==26.11",
# ]
# ///
"""Makes a clip that all figures can play out of the motion in a file, as `ichor add clip` does.

Run it with: uv run tools/add_clip.py --from FILE --game GAME [--name NAME] [--clip CLIP] [--begin SECONDS] [--end SECONDS] [--loop yes|no]
It writes GAME/assets/clips/NAME.gltf, with the clip for women and for men, and pictures of it to GAME/out/NAME.png. What it prints
is JSON.
"""
import argparse
import json
import pathlib
import re
import sys
import tempfile
import types

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation

import figure_motion as motion
import figure_read
import figure_sheet
from figure_fit import FIGURES, Standard
from figure_read import Refused
from pack import Gltf, load_gltf

ROOT = pathlib.Path(__file__).resolve().parent.parent
PEOPLE = ROOT / "assets/people"
EXAMPLE = "ichor add clip from=downloads/salute.fbx game=games/heist name=salute"
# A clip whose last pose is this near to its first one, in meters for each joint, goes on without a jump.
LOOPS, NEARLY = 0.03, 0.12
MOST_CLIPS = 60
# Feet on the ground that go back faster than this, in meters a second, are those of someone who walks without getting on.
WALKS = 0.3


def options(**given):
    """What there is to say about a clip beside its source. `speed` is "feet" to take it from the feet that are on the ground, `height`
    is what the figure's place is: "ground", "seat" for the top of what they sit on, or "water" where they swim. `stands` is the part
    of the clip in which the lower foot is on the ground, `stretch` how much longer it takes than in its file, and `change` a function
    that changes the motion."""
    base = {"begin": None, "end": None, "loop": None, "speed": "way", "height": "ground", "stretch": 1.0, "change": None, "stands": (0.0, 1.0)}
    return types.SimpleNamespace(**(base | given))


class Library:
    """The standard skeletons of women and men, with what the clips of the library have measured on them."""

    def __init__(self):
        self.std, self.fingers, self.ball, self.seat = {}, {}, {}, {}
        for like in FIGURES:
            std = Standard(PEOPLE, like)
            idle, sits = figure_sheet.Clip(std, "idle_neutral_01"), figure_sheet.Clip(std, "sit_chair_idle_neutral_01")
            at, _ = std.placed(idle.turn[0], idle.move[0])
            self.std[like], self.fingers[like], self.ball[like] = std, idle.turn[0], at[std.index["L Toe0"], 1]
            self.seat[like] = sits.move[0, 0, 1] - figure_sheet.SEATS[like]


def make(library, source, name, clip, how):
    """The motion for both skeletons, and what is to be told about it."""
    first, last = source.motion.clips[clip]
    begin = first if how.begin is None else first + how.begin
    end = last if how.end is None else min(first + how.end, last)
    if end - begin < 0.1:
        raise Refused(f"the clip {clip} is {last - first:.2f} s long, so nothing is left between begin={how.begin or 0} and end={how.end}", (), EXAMPLE)
    if end - begin > motion.MOST_SECONDS:
        raise Refused(f"the clip {clip} is {end - begin:.0f} s long. Give begin= and end= for {motion.MOST_SECONDS:.0f} s of it or less", (), EXAMPLE)
    count = max(int(round((end - begin) * how.stretch * motion.FPS)), 2) + 1
    local = source.motion.at(clip, np.linspace(begin, end, count))
    seconds = (end - begin) * how.stretch
    times = np.linspace(0, seconds, count)
    made, told = {}, {}
    for like, std in library.std.items():
        m = motion.give(source, local, std, library.fingers[like])
        motion.face_front(std, m, not source.of_motion)
        if how.change:
            how.change(std, m, times)
        near, speeds = motion.on_ground(std, m, times, library.ball[like], how.stands)
        if how.height == "water":
            m.root[:, 1] += std.beside[0][1] - m.root[:, 1].mean()
        elif how.height == "seat":
            m.root[:, 1] += library.seat[like] - m.root[:, 1].mean()
        apart = motion.gap(std, m)
        loops = apart < LOOPS if how.loop is None else how.loop
        if loops and apart >= LOOPS / 3:
            motion.close(m, max(int(0.25 * motion.FPS), 4))
        way = float(np.linalg.norm((m.root[-1] - m.root[0])[[0, 2]]))
        speed = way / seconds if loops and way > 0.25 else 0.0
        slip = None
        if how.speed == "feet" and len(speeds):
            speed = float(-np.median(speeds[:, 2]))
        elif how.speed == "way" and loops and way <= 0.25 and len(speeds) and -np.median(speeds[:, 2]) > WALKS:
            speed = float(-np.median(speeds[:, 2]))
        elif isinstance(how.speed, (int, float)):
            speed = how.speed
        if len(speeds):
            slip = float(np.median(np.linalg.norm(speeds[:, [0, 2]] + [0, speed if way <= 0.25 else 0], axis=1)))
        made[like] = (std, m, speed)
        if like == "man":
            told = {"name": name, "clip": clip, "seconds": round(seconds, 2), "loops": loops, "speed": round(speed, 2)}
            told["on_ground"] = {k: motion.spans(v, times) for k, v in near.items()}
            if slip is not None:
                told["foot_slide_cm_per_s"] = round(slip * 100, 1)
            told["apart_cm"] = round(apart * 100, 1)
    return made, told, times


def write(made, times, name, path, loops):
    """One file with the clip for women and for men."""
    g = Gltf("tools/add_clip.py")
    g.g["nodes"], g.g["animations"] = [], []
    for like, (std, m, speed) in made.items():
        first = len(g.g["nodes"])
        kept = [i for i, b in enumerate(std.names) if not re.match(r"^[LRM][A-Z]", b)]
        slot = {i: first + k for k, i in enumerate(kept)}
        for i in kept:
            node = {"name": std.names[i], "translation": std.beside[i].tolist(), "rotation": std.nodes[i]["rotation"]}
            kids = [slot[j] for j in kept if std.parents[j] == i]
            g.g["nodes"].append(node | ({"children": kids} if kids else {}))
        at = g.floats(times, "SCALAR", {"min": [0.0], "max": [float(times[-1])]})
        channels, samplers = [], []
        for i in kept:
            p = std.parents[i]
            own = m.turn[:, i] if p < 0 else np.einsum("fba,fbc->fac", m.turn[:, p], m.turn[:, i])
            q = Rotation.from_matrix(own).as_quat()
            for k in range(1, len(q)):
                if q[k] @ q[k - 1] < 0:
                    q[k] = -q[k]
            still = np.abs(q - q[0]).max() < 1e-5
            samplers.append({"input": at, "output": g.floats(np.repeat(q[:1], len(q), 0) if still else q, "VEC4")})
            channels.append({"sampler": len(samplers) - 1, "target": {"node": slot[i], "path": "rotation"}})
            if p < 0:
                samplers.append({"input": at, "output": g.floats(m.root, "VEC3")})
                channels.append({"sampler": len(samplers) - 1, "target": {"node": slot[i], "path": "translation"}})
        g.g["animations"].append({"name": f"{like[0].replace('w', 'f')}_{name}", "channels": channels, "samplers": samplers, "extras": {"speed": speed, "loops": loops}})
    roots = [k for k, n in enumerate(g.g["nodes"]) if n["name"] == "Root"]
    g.g["scenes"], g.g["scene"] = [{"nodes": roots}], 0
    path.parent.mkdir(parents=True, exist_ok=True)
    g.save(path)


class Doll:
    """A figure of the library with few triangles, to draw poses with."""

    def __init__(self, std):
        name = FIGURES[std.like]
        g, _, read = load_gltf(PEOPLE / name / f"{name}.gltf")
        self.std, self.body = std, types.SimpleNamespace()
        inverse = read(g["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
        self.inverse = np.repeat(np.eye(4)[None], len(std.names), 0)
        for k, j in enumerate(g["skins"][0]["joints"]):
            self.inverse[j] = inverse[k]
        pos, nor, uv, tris, look, weights, first = [], [], [], [], [], [], 0
        for p in g["meshes"][-1]["primitives"]:
            a = p["attributes"]
            pos.append(read(a["POSITION"]))
            nor.append(read(a["NORMAL"]))
            uv.append(read(a["TEXCOORD_0"]))
            tris.append(read(p["indices"]).reshape(-1, 3).astype(int) + first)
            look.append(np.full(len(tris[-1]), p["material"] % 5))
            w = np.zeros((len(pos[-1]), len(std.names)))
            joints, much = read(a["JOINTS_0"]).astype(int), read(a["WEIGHTS_0"])
            for k in range(4):
                np.add.at(w, (np.arange(len(w)), np.array(g["skins"][0]["joints"])[joints[:, k]]), much[:, k])
            weights.append(w)
            first += len(pos[-1])
        b = self.body
        b.pos, b.nor, b.uv, b.tris, b.look = (np.concatenate(x) for x in (pos, nor, uv, tris, look))
        self.weights = np.concatenate(weights)

    def drawn(self, at, turns, side, scale):
        pos, nor = figure_sheet.skinned(self, at, turns)
        tiles = np.full((6, 1, 1, 4), 255, np.uint8)
        for k, c in enumerate(((150, 160, 185), (170, 150, 140), (120, 120, 120), (120, 120, 120), (95, 105, 140), (150, 150, 150))):
            tiles[k, 0, 0, :3] = c
        a = figure_sheet.view(self, pos, nor, tiles, np.zeros(6), side, scale)
        h, w, n = *a.shape[:2], figure_sheet.SHARP
        return Image.fromarray(a.reshape(h // n, n, w // n, n, 3).mean((1, 3)).astype(np.uint8))


def sheet(doll, m, times, path, label, pictures=10, scale=205):
    """Poses of a clip beside each other in time, from the right above and from the front below."""
    at = motion.settle(doll.std, m)
    wide, high = figure_sheet.WIDE, figure_sheet.HIGH
    out = Image.new("RGB", (wide * pictures, high * 2), (236, 236, 236))
    pen, font = ImageDraw.Draw(out), ImageFont.load_default(18)
    for n, k in enumerate(np.linspace(0, len(times) - 1, pictures).astype(int)):
        for row, side in enumerate(("side", "front")):
            place = at[k] - m.root[k] * [1, 0, 1] * (1 if np.ptp(m.root[:, 2]) > 0.8 else 0) + [0, 0.12, 0]
            out.paste(doll.drawn(place, m.turn[k], side, scale), (n * wide, row * high))
            ground = (row + 1) * high - 34 - 0.12 * scale
            pen.line([(n * wide + 8, ground), ((n + 1) * wide - 8, ground)], fill=(120, 120, 120))
            pen.text((n * wide + 10, row * high + 8), f"{label if n == 0 else ''} {times[k]:.2f} s", fill=(40, 40, 40), font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.save(path)


def named(wanted, clip, path, one):
    if wanted:
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", wanted):
            raise Refused(f"{wanted!r} can't be the name of a clip. Names have small letters, digits and _, and begin with a letter", (), EXAMPLE)
        return wanted
    name = motion.slug(clip)
    # Many files call their only clip "Take 001" or "mixamo.com".
    if one and re.match(r"^(take|mixamo|scene|armature|animation|action|clip|untitled|default|anim|base_?layer)[_\d]*(com)?$", name):
        name = motion.slug(path.stem)
    return name if name[0].isalpha() else f"clip_{name}"


def taken():
    """Names that the library has for gestures and stances."""
    text = re.sub(r"/\*.*?\*/", "", (ROOT / "script/ichor.d.ts").read_text(), flags=re.DOTALL)
    out = {"pull_up", "sit", "rise", "fall", "get_up", "take", "put", "give", "throw", "reach", "knock", "play"}
    for kind in ("Gesture", "Stance"):
        out |= set(re.findall(r'"(\w+)"', re.search(rf"export type {kind} =(.*?)\n  export ", text, re.DOTALL)[1]))
    return out


def add(args):
    game, path = pathlib.Path(args.game), pathlib.Path(args.source)
    if not game.is_dir():
        raise Refused(f"there is no game in {game}. Make one with: ichor new {game}", (), EXAMPLE)
    with tempfile.TemporaryDirectory() as scratch:
        if not path.exists():
            raise Refused(f"there is no file {path}", (), EXAMPLE)
        if path.suffix.lower() == ".zip":
            folder = figure_read.unzip(path, pathlib.Path(scratch) / "unpacked")
            files = sorted(p for p in folder.rglob("*") if p.suffix.lower() in motion.KINDS)
            if len(files) != 1:
                raise Refused(f"there are {len(files)} files with motion in {path.name}. Unpack it and name one of them", [str(f.relative_to(folder)) for f in files[:40]], EXAMPLE)
            path = files[0]
        moves = motion.read(path)
        if args.clip and args.clip not in moves.clips:
            raise Refused(f"{path.name} has no clip {args.clip!r}", list(moves.clips), f"{EXAMPLE} clip={next(iter(moves.clips))}")
        clips = [args.clip] if args.clip else [c for c in moves.clips if not re.search(r"t[-_ ]?pose|rest[-_ ]?pose|bind", c, re.IGNORECASE)] or list(moves.clips)
        if len(clips) > 1 and (args.name or args.begin is not None or args.end is not None):
            raise Refused(f"{path.name} has {len(clips)} clips. Say with clip= which one name=, begin= and end= are about", clips, f'{EXAMPLE} clip="{clips[0]}"')
        library, out = Library(), []
        first, last = moves.clips[clips[0]]
        source = motion.Source(moves, moves.at(clips[0], np.linspace(first, last, min(int((last - first) * 10) + 2, 300))))
        how = options(begin=args.begin, end=args.end, loop=None if args.loop is None else args.loop == "yes")
        doll = Doll(library.std["man"])
        for clip in clips[:MOST_CLIPS]:
            name = named(args.name, clip, path, len(clips) == 1)
            if name in taken():
                raise Refused(f"the library has {name!r} already. Give name= for another one", (), EXAMPLE)
            made, told, times = make(library, source, name, clip, how)
            write(made, times, name, game / "assets/clips" / f"{name}.gltf", told["loops"])
            sheet(doll, made["man"][1], times, game / "out" / f"{name}.png", name)
            told["file"], told["sheet"] = str(game / "assets/clips" / f"{name}.gltf"), str(game / "out" / f"{name}.png")
            if not told["loops"] and told["apart_cm"] < NEARLY * 100:
                told["hint"] = f"its end is {told['apart_cm']} cm from its beginning, so loop=yes would let it go on"
            told["use"] = f'self.act("{name}")' + (f', or self.stance("{name}") for as long as it takes' if told["loops"] else "")
            out.append(told)
    answer = {"ok": True, "clips": out, "bones": source.rig.how, "guessed": source.rig.guessed}
    if len(clips) > MOST_CLIPS:
        answer["left_out"] = clips[MOST_CLIPS:]
    license_, _ = figure_read.license_beside(pathlib.Path(args.source), pathlib.Path(args.source).parent)
    return answer | ({"license": license_} if license_ else {"missing": ["a license: none is named beside the file, so find out whether the game may use it"]})


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from", dest="source", required=True)
    p.add_argument("--game", required=True)
    p.add_argument("--name", default="")
    p.add_argument("--clip", default="")
    p.add_argument("--begin", type=float)
    p.add_argument("--end", type=float)
    p.add_argument("--loop", choices=("yes", "no"))
    try:
        answer = add(p.parse_args())
    except Refused as e:
        failed = {"why": e.why} | ({"valid": [str(v) for v in e.valid]} if e.valid else {}) | {"example": e.example or EXAMPLE}
        answer = {"ok": False, "failed": [failed]}
    print(json.dumps(answer, ensure_ascii=False, separators=(",", ":")))
    sys.exit(0 if answer["ok"] else 1)


if __name__ == "__main__":
    main()
