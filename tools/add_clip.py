# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = [
#     "DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "etcpak==0.9.15", "numba==0.68.1", "pillow==13.0.0", "numpy==2.5.5", "scipy==1.18.1",
# ]
# ///
"""Makes a clip that all people can play out of the motion in a glTF or VRM file, as `ichor add clip` does.

Run it with: uv run tools/add_clip.py --from FILE --game GAME --name NAME --does WORDS --speed METERS_A_SECOND --loops yes|no [--way WAY] [--blend_in SECONDS] [--blend_out SECONDS]
[--height ground|seat|water|file] [--stands FROM,TO] [--hangs HANDS] [--clip CLIP] [--begin SECONDS] [--end SECONDS] [--rest SECONDS]
Without --height it is ground: the lower foot is on the ground at the lowest moment of the clip, or with --stands at that between these two
seconds of it, counted from --begin. With seat the hips are where those of someone on a chair are, with water where those of someone who stands
are, and with file they are as high above the ground as in the file, whose ground is y = 0.
The file can say does, speed, loops, way, height, stands and hangs itself, in the extras of its animation. It says what its bones are as a body
does, with those of VRM or in NAME.body.json beside it. The tool writes GAME/assets/clips/NAME.gltf, with the clip for women and for men, and pictures
of it to GAME/out/NAME.png. What it prints is JSON. `notes` in it has what the tool left out of the file, and what it took for granted about the
pose at rest.
"""
import argparse
import json
import pathlib
import re
import sys
import types

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation

import clip_says
import figure_motion as motion
import figure_sheet
import figure_told
from figure_bones import STANDARD
from figure_fit import FIGURES, Standard
from figure_read import Refused
from pack import Gltf, load_gltf

ROOT = pathlib.Path(__file__).resolve().parent.parent
PEOPLE = ROOT / "assets/people"
EXAMPLE = 'ichor add clip downloads/salute.glb game=games/heist name=salute does="salutes with the right hand" speed=0 loops=no'
# Seconds that a movement takes at least.
SHORTEST = 0.1
# Clips whose last pose is this near to the first one, in meters for each joint, go on without a jump.
SAME = 0.01
# What is measured may be off from what is said by so much of it.
AGREES = 0.15
# What a clip has at the height at which a game puts whoever plays it.
HEIGHTS = {
    "ground": "the lower foot of someone who stands, walks, crouches or kneels", "seat": "the seat of someone who sits on something",
    "water": "the hips of someone who swims, as high as those of someone who stands", "file": "the ground of the file, at y = 0, for someone who lies, hangs or jumps",
}  # fmt: skip
# What the extras of an animation can say about its clip.
SAYS = ("does", "speed", "loops", "way", "height", "stands", "hangs", "blend_in", "blend_out")
OPTIONS = {"does": "", "speed": 0.0, "loops": False, "way": "", "hangs": {}, "begin": None, "end": None, "blend_in": None, "blend_out": None, "by_hips": False, "height": "ground", "stretch": 1.0, "change": None, "stands": None}


def options(**given):
    """What there is to say about a clip beside its source: what it `does`, its `speed` in meters a second as it goes in its file, or for each
    of the two skeletons, whether it `loops`, its `way`, and when its hands hang: `hangs`, in seconds of its file, or None when nobody says it.
    `by_hips` turns it to where the hips look, and otherwise the pose at rest says what is ahead. `height` is one of `HEIGHTS`. `stands` has
    the two seconds of the clip between which the lower foot is on the ground, or None when it is there at the lowest moment of all of it.
    `stretch` is how much longer it takes than in its file, and `change` a function that changes the motion."""
    if wrong := [k for k in given if k not in OPTIONS]:
        raise Refused(f"a clip has no option {', '.join(wrong)}", OPTIONS)
    return types.SimpleNamespace(**(OPTIONS | given))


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


def span(source, clip, how):
    """The seconds of a file that a clip is made of."""
    first, last = source.motion.clips[clip]
    begin, end = first + (how.begin or 0.0), last if how.end is None else min(first + how.end, last)
    if last - first < SHORTEST:
        raise Refused(f"the clip {clip!r} is {last - first:.2f} s long, which is a pose and no movement")
    if end - begin < SHORTEST:
        raise Refused(f"the clip {clip!r} is {last - first:.2f} s long, so nothing of it is between begin={begin - first:g} and end={end - first:g}")
    if end - begin > motion.MOST_SECONDS:
        raise Refused(f"the clip {clip!r} is {end - begin:.0f} s long. Give begin= and end= for {motion.MOST_SECONDS:.0f} s of it or less")
    return begin, end


def measured(library, source, clip, how):
    """How fast the hips and the feet of someone in a file go, in meters a second, and how far the last pose is from the first one."""
    begin, end = span(source, clip, how)
    times = np.linspace(0, end - begin, max(int((end - begin) * motion.FPS), 2) + 1)
    std = library.std["man"]
    m = motion.give(source, source.motion.at(clip, begin + times), std, library.fingers["man"])
    speeds = motion.on_ground(std, m, times, library.ball["man"])
    hips = float(np.linalg.norm((m.root[-1] - m.root[0])[[0, 2]])) / times[-1] / m.size
    feet = float(np.linalg.norm(np.median(speeds[:, [0, 2]], 0))) / m.size if len(speeds) else 0.0
    return types.SimpleNamespace(seconds=end - begin, hips=hips, feet=feet, apart=motion.gap(std, m))


def cut(hangs, begin, long, stretch):
    """What `hangs` says about the seconds of a file from `begin` on that a clip is made of, in seconds of that clip."""
    moment = lambda t: min(round((min(max(t, begin), begin + long) - begin) * stretch, 3), long * stretch)
    parts = lambda x: [[moment(a), moment(b)] for a, b in x if a < begin + long and b > begin]
    return {hand: x if isinstance(x, bool) else parts(x) for hand, x in hangs.items()}


def make(library, source, name, clip, how):
    """The motion for both skeletons with what each says about itself, and what is measured on it."""
    begin, end = span(source, clip, how)
    seconds = (end - begin) * how.stretch
    fades = {k: v for k in ("blend_in", "blend_out") if (v := getattr(how, k)) is not None}
    if any(type(v) not in (float, int) or not v >= 0 for v in fades.values()) or sum(fades.values()) > end - begin + 1e-5:
        raise Refused("blend_in and blend_out need nonnegative seconds that fit within the selected interval")
    count = max(int(round(seconds * motion.FPS)), 2) + 1
    local, times = source.motion.at(clip, np.linspace(begin, end, count)), np.linspace(0, seconds, count)
    made, told = {}, {}
    hangs = cut(how.hangs or {}, begin - source.motion.clips[clip][0], end - begin, how.stretch)
    for like, std in library.std.items():
        m = motion.give(source, local, std, library.fingers[like])
        motion.face_front(std, m, how.speed != 0, how.by_hips)
        if how.change:
            how.change(std, m, times)
        high = m.root[:, 1].copy()
        speeds = motion.on_ground(std, m, times, library.ball[like], how.stands)
        if how.height == "file":
            m.root[:, 1] = high
        elif how.height == "water":
            m.root[:, 1] += std.beside[0][1] - m.root[:, 1].mean()
        elif how.height == "seat":
            m.root[:, 1] += library.seat[like] - m.root[:, 1].mean()
        apart = motion.gap(std, m)
        if how.loops and apart >= SAME:
            motion.close(m, max(int(0.25 * motion.FPS), 4))
        # Someone with longer legs goes as much faster.
        speed = how.speed[like] if isinstance(how.speed, dict) else round(how.speed * m.size, 4)
        at, foot = motion.settle(std, m), [[std.index[f"{s} {b}"] for s in "LR"] for b in ("Toe0", "Foot")]
        lead = clip_says.lead(at[:, foot[1]], times) if speed > 0 else None
        # Nobody stands in water that is as deep as they swim in.
        stood = {"left": [], "right": []} if how.height == "water" else clip_says.contacts(at[:, foot[0]], m.root, library.ball[like], times, 0 if how.way == "up" else speed, how.loops)
        says = clip_says.extras(like, how.does, speed, how.loops, seconds, stood, lead, way=how.way, hangs=hangs)
        says.update({k: v * how.stretch for k, v in fades.items()})
        made[like] = (std, m, says)
        if like == "man":
            told = {"name": name, "clip": clip, "seconds": round(seconds, 2), "height": how.height, **{k: v for k, v in says.items() if k != "for"}}
            if len(speeds):
                gone = float(np.linalg.norm((m.root[-1] - m.root[0])[[0, 2]]))
                told["foot_slide_cm_per_s"] = round(float(np.median(np.linalg.norm(speeds[:, [0, 2]] + [0, speed if gone <= 0.25 else 0], axis=1))) * 100, 1)
            told["apart_cm"] = round(apart * 100, 1)
    return made, told, times


def write(made, times, name, path):
    """One file with the clip for women and for men."""
    g = Gltf("tools/add_clip.py")
    g.g["nodes"], g.g["animations"] = [], []
    for std, m, says in made.values():
        first = len(g.g["nodes"])
        # The engine moves faces itself.
        kept = [i for i, b in enumerate(std.names) if "Head" not in std.above(b)]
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
        g.g["animations"].append({"name": name, "channels": channels, "samplers": samplers, "extras": says})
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


def sheet(doll, m, times, path, label, pictures=10, scale=180):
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


def taken():
    """Names under which a clip of a game would never play: those of what the engine does itself, which are in tools/labels/moves/taken.json, and
    those of the clips of the library. The engine plays its act_wave for "wave" too."""
    words = {n for names in json.loads((ROOT / "tools/labels/moves/taken.json").read_text()).values() for n in names}
    clips = {a["name"] for p in sorted((PEOPLE / "clips").glob("*.gltf")) for a in json.loads(p.read_text())["animations"]}
    return words | clips | {n.removeprefix("act_") for n in clips}


def check_name(name, clip, library):
    if not name:
        return Refused(f"name= is not said for the clip {clip!r}: what the game calls it")
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", name):
        return Refused(f"{name!r} can't be the name of a clip. Names have small letters, digits and _, and begin with a letter")
    return Refused(f"the library has {name!r} already. Give name= another one") if name in library else None


def source_of(moves, rest, clip):
    """The motion with what its bones are, or a refusal. `rest` is the second of a clip at which the body stands in a T-pose."""
    moves.world = moves.placed(moves.rest)
    if rest is not None:
        first, last = moves.clips[clip]
        if not 0 <= rest <= last - first:
            raise Refused(f"rest={rest} is not in the clip {clip}, which is {last - first:.2f} s long", (), EXAMPLE)
        moves.world = moves.placed(moves.at(clip, np.array([first + rest])))[0]
    return motion.Source(moves, figure_told.bones_of(moves, rest is not None), moves.world, rest is not None)


def stood(said, height):
    """The two seconds between which the lower foot is on the ground, out of a text or a list, or None when nobody says them."""
    if said in (None, ""):
        return None
    try:
        out = [float(x) for x in (said.split(",") if isinstance(said, str) else said)]
    except (TypeError, ValueError):
        out = []
    if len(out) != 2 or not 0 <= out[0] <= out[1]:
        raise Refused(f"stands={said} has to be two seconds of the clip: the lower foot is on the ground from the first one to the second one", (), "stands=1.2,2")
    if height != "ground":
        raise Refused(f"stands={said} says when a foot is on the ground, and height={height} says in another way how high the clip is. Leave one of them out")
    return out


HANDS = {"left": {"left": True}, "right": {"right": True}, "both": {"left": True, "right": True}, "none": {}}
SPANS = '{"left": true, "right": [[0, 1.5], [2, 3]]}'
OPEN = "hangs= is not said{}: which hands hang beside the body, are on the hips or move freely around it, so that they go aside for someone wider or in more clothes. Until then all have their arms where the file has them. A hand that touches something, such as a thigh, the face or the other hand, or that is held up, is not one of these. One that is so for a part of the clip says from which second to which"


def says_what(args, moves, clip):
    """What the arguments and the file say about a clip, and refusals for what neither says or says wrongly."""
    own, at, wrong = moves.extras[clip], f" for the clip {clip!r}", []
    said = {k: getattr(args, k) if getattr(args, k) not in (None, "") else own.get(k) for k in SAYS}
    if isinstance(said["loops"], str):
        said["loops"] = {"yes": True, "no": False}.get(said["loops"], said["loops"])
    if not isinstance(said["does"], str) or not said["does"].strip():
        wrong.append(Refused(f'does= is not said{at}: what someone does in it, for whoever chooses a clip, such as "salutes with the right hand"'))
    if said["way"] and said["way"] not in clip_says.VALUES["way"]:
        wrong.append(Refused(f"way={said['way']} is none of the ways in which a clip can be a stance", clip_says.VALUES["way"]))
    height, stands = said["height"] or OPTIONS["height"], None
    if height not in list(HEIGHTS):
        wrong.append(Refused(f"height={height}{at} is none of the words for what is as high as the game has it", [f"{k}: {v}" for k, v in HEIGHTS.items()]))
    else:
        try:
            stands = stood(said["stands"], height)
        except Refused as e:
            wrong.append(e)
    hangs = said["hangs"]
    if isinstance(hangs, str):
        try:
            hangs = HANDS[hangs] if hangs in HANDS else json.loads(hangs)
        except ValueError:
            wrong.append(Refused(f"hangs={hangs}{at} says no hands", (*HANDS, SPANS)))
            hangs = {}
    if hangs is not None:
        first, last = moves.clips[clip]
        wrong += [Refused(f"{x.why}{at}", x.valid) for x in clip_says.wrong_hangs(hangs, last - first)]
    return options(does=said["does"] or "", speed=said["speed"], loops=said["loops"], way=said["way"] or "", hangs=hangs, begin=args.begin, end=args.end, height=height, stands=stands, blend_in=said["blend_in"], blend_out=said["blend_out"]), wrong


def numbers(how, clip, facts):
    """Refusals for a speed and an end that nobody says, or that are not what the motion does. `facts` is what is measured on it."""
    at, wrong = f" for the clip {clip!r}", []
    goes = f"Its hips go {facts.hips:.2f} m/s over the ground in the file" + (f", and its feet go back at {facts.feet:.2f} m/s below them" if facts.hips * 4 < facts.feet else "")
    if how.stands and how.stands[1] > facts.seconds + 0.005:
        wrong.append(Refused(f"stands={how.stands[0]:g},{how.stands[1]:g}{at} goes on after its end, which is at {facts.seconds:.2f} s"))
    if how.speed is None:
        wrong.append(Refused(f"speed= is not said{at}: how many meters a second it goes ahead, or 0 when it stays where it is. {goes}"))
    elif isinstance(how.speed, bool) or not isinstance(how.speed, (int, float)) or not 0 <= how.speed < 20:
        wrong.append(Refused(f"speed={how.speed}{at} is no speed in meters a second", ("0 to 20",)))
    elif how.speed > 0 and facts.hips > 0.1 and abs(facts.hips - how.speed) > AGREES * how.speed:
        wrong.append(Refused(f"speed={how.speed:g}{at} is not how fast it goes. {goes}"))
    if how.loops is None:
        wrong.append(Refused(f"loops= is not said{at}: whether its end goes over into its beginning. Its last pose is {facts.apart * 100:.0f} cm from its first one for each joint", ("yes", "no")))
    elif not isinstance(how.loops, bool):
        wrong.append(Refused(f"loops={how.loops}{at}", ("yes", "no")))
    return wrong


def add(args):
    game, path = pathlib.Path(args.game), pathlib.Path(args.source).resolve()
    if not game.is_dir():
        raise Refused(f"there is no game in {game}. Make one with: ichor new {game}", (), EXAMPLE)
    moves = motion.read(path)
    if args.clip:
        moves.need(args.clip, f"{EXAMPLE} clip={next(iter(moves.clips))}")
    clips, about = [args.clip] if args.clip else list(moves.clips), ("name", *SAYS, "begin", "end", "rest")
    if len(clips) > 1 and any(getattr(args, k) not in (None, "") for k in about):
        raise Refused(f"{path.name} has {len(clips)} clips. Say with clip= which one {'=, '.join(about)}= are about", clips, f'{EXAMPLE} clip="{clips[0]}"')
    source, library, of_library = source_of(moves, args.rest, clips[0]), Library(), taken()
    wrong, plans = [], []
    for clip in clips:
        # The names of clips in a file are often good ones.
        name = args.name or (clip if len(clips) > 1 or moves.extras[clip] else "")
        how, lacks = says_what(args, moves, clip)
        if bad := check_name(name, clip, of_library):
            lacks.append(bad)
        try:
            lacks += numbers(how, clip, measured(library, source, clip, how))
        except Refused as e:
            lacks = [e]
        wrong += lacks
        plans.append((name, clip, how))
    if wrong:
        raise Refused(wrong[0].why, all=wrong, has={"clips": {c: f"{b - a:.2f} s" for c, (a, b) in moves.clips.items()}, "example": EXAMPLE})
    out, doll = [], Doll(library.std["man"])
    for name, clip, how in plans:
        made, told, times = make(library, source, name, clip, how)
        file, pictures = game / "assets/clips" / f"{name}.gltf", game / "out" / f"{name}.png"
        write(made, times, name, file)
        sheet(doll, made["man"][1], times, pictures, name)
        use = f'self.act("{name}")' + (f', or self.stance("{name}") for as long as it takes' if how.way else "")
        still = {"still_open": [{"why": OPEN.format(f" for the clip {clip!r}"), "valid": [*HANDS, SPANS]}]} if how.hangs is None else {}
        out.append(told | {"file": str(file), "sheet": str(pictures), "use": use} | still)
    source.on(library.std["man"])
    bones = [b for b, n in STANDARD.items() if n in source.rig.of]
    notes = moves.left_out + [f"{path.name}: left out {', '.join(more)} in the extras of the clip {c!r}. It can say {', '.join(SAYS)} there" for c in clips if (more := [k for k in moves.extras[c] if k not in SAYS])]
    notes += source.notes + [f"the file lacks {x}" for x in figure_told.shoulders(bones) + figure_told.hands(bones)]
    answer = {"ok": True, "clips": out, "source": moves.source, "license": moves.license, "next": "Put a line for each file into credits.txt of the game: where it is from, and its license"}
    return answer | ({"notes": notes} if notes else {})


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from", dest="source", required=True)
    p.add_argument("--game", required=True)
    for word in ("--name", "--does", "--loops", "--way", "--height", "--stands", "--hangs", "--clip"):
        p.add_argument(word, default="")
    for number in ("--speed", "--begin", "--end", "--rest", "--blend_in", "--blend_out"):
        p.add_argument(number, type=float)
    try:
        answer = add(p.parse_args())
    except Refused as e:
        answer = e.answer(EXAMPLE)
    print(json.dumps(answer, ensure_ascii=False, separators=(",", ":")))
    sys.exit(0 if answer["ok"] else 1)


if __name__ == "__main__":
    main()
