"""Check what the camera takes for white in rooms whose lamps have known colors.

Run from a checkout with its own build/ichor and shaders, and slangc on PATH.
    python3 tools/check_white.py /tmp/white

It builds closed rooms beside each other, with one lamp in most of them, and an
open yard. White has to be that of the lamp whatever stands between the lamp and
the picture, the same with light=steady and light=paths, and at rest while the
camera is. On a card, pass its Vulkan ICD with --driver. Use --views for pictures
of each place. With --only-show nothing is checked.
"""
import argparse
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys

WARM, COOL = (1, .76, .456), (.55, .75, 1)
WHITE, RED, GREEN = (.75, .75, .75), (.55, .04, .03), (.08, .4, .1)
CLOTH = dict(KHR_materials_diffuse_transmission=dict(diffuseTransmissionFactor=1))
GLASS = dict(KHR_materials_transmission=dict(transmissionFactor=1))
# Meters from the middle of one room to that of the next, and a room's own size.
APART, WIDE, HIGH = 12, 4.4, 2.6

# The color of the walls, those of the lamps with their strength, and what stands around them.
ROOMS = dict(
    white=(WHITE, [(WARM, 6)], None), red=(RED, [(WARM, 6)], None), cloth=(WHITE, [(WARM, 6)], "cloth"), glass=(WHITE, [(WARM, 6)], "glass"),
    shelf=(GREEN, [(WARM, 6)], "shelf"), cool=(WHITE, [(COOL, 6)], None), two=(WHITE, [(WARM, 6), (COOL, 6)], None), dark=(WHITE, [], None))
# Exposures at which the camera takes a place for a night and for a day.
NIGHT, DAY = 40, 4
VISITS = [("white by day", "white", DAY)] + [(room, room, NIGHT) for room in ROOMS]
# What the sun at 45 degrees and a clear sky are together.
DAYLIGHT = (.99, 1.01, .93)


class Scene:
    def __init__(self):
        self.data, self.views, self.accessors, self.materials, self.meshes, self.nodes = bytearray(), [], [], [], [], []

    def add(self, values, form, kind):
        start = len(self.data)
        for value in values:
            self.data.extend(struct.pack("<" + form, *value))
        self.views.append(dict(buffer=0, byteOffset=start, byteLength=len(self.data) - start))
        self.accessors.append(dict(bufferView=len(self.views) - 1, componentType=5125 if form == "I" else 5126, count=len(values), type=kind,
                                   min=list(map(min, zip(*values))), max=list(map(max, zip(*values)))))
        return len(self.accessors) - 1

    def box(self, center, size, color, glow=None, strength=1, extensions=None):
        extensions = dict(extensions or {})
        material = dict(pbrMetallicRoughness=dict(baseColorFactor=[*color, 1], metallicFactor=0, roughnessFactor=.05 if extensions == GLASS else .8))
        if glow:
            material["emissiveFactor"] = glow
            extensions["KHR_materials_emissive_strength"] = dict(emissiveStrength=strength)
        self.materials.append(dict(material, extensions=extensions))
        vertices, normals, indices = [], [], []
        for axis in range(3):
            for sign in (-1, 1):
                indices.extend((len(vertices) + i,) for i in [0, 1, 2, 2, 3, 0])
                for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                    v = [0, 0, 0]
                    v[axis] = sign
                    normals.append(v.copy())
                    v[(axis + 1) % 3], v[(axis + 2) % 3] = x, y * sign
                    vertices.append([p + c * r / 2 for p, c, r in zip(center, v, size)])
        attributes = dict(POSITION=self.add(vertices, "fff", "VEC3"), NORMAL=self.add(normals, "fff", "VEC3"))
        self.meshes.append(dict(primitives=[dict(attributes=attributes, indices=self.add(indices, "I", "SCALAR"), material=len(self.materials) - 1)]))
        self.nodes.append(dict(mesh=len(self.meshes) - 1, name=f"box{len(self.nodes)}"))

    def room(self, x, walls, lamps, around):
        for axis, size in enumerate((WIDE, HIGH, WIDE)):
            for side in (-1, 1):
                center, extent = [x, HIGH / 2, 0], [WIDE + .4, HIGH + .4, WIDE + .4]
                center[axis] += side * (size / 2 + .1)
                extent[axis] = .2
                self.box(center, extent, walls)
        # Things of other colors in the picture.
        self.box((x - .9, .35, -1.2), (.7, .7, .7), (.05, .12, .5))
        self.box((x + 1, .5, -1.4), (.6, 1, .6), (.7, .6, .1))
        for i, (color, strength) in enumerate(lamps):
            at = (x + .2 - 1.6 * i, 1.75, -.6)
            self.box(at, (.12, .12, .12), (.8, .8, .8), color, strength)
            if around:
                self.hide(at, around)

    def hide(self, at, around):
        if around == "shelf":
            # Only the ceiling and the upper walls have light straight from the lamp.
            self.box((at[0], at[1] - .12, at[2]), (1.6, .03, 1.6), (.5, .5, .5))
            return
        for axis in range(3):
            for side in (-1, 1):
                center, size = list(at), [.44, .44, .44]
                center[axis] += side * .22
                size[axis] = .004
                self.box(center, size, (.6, .02, .03), extensions=CLOTH if around == "cloth" else GLASS)

    def yard(self, x):
        self.box((x, -.6, 0), (30, .2, 30), (.3, .28, .24))
        self.box((x - 2, .8, -4), (2.5, 2.6, 2), (.5, .2, .12))
        self.box((x + 2, .4, -3), (1.6, 1.8, 1.6), (.7, .68, .62))
        self.box((x, 1, -9), (14, 3, .4), (.62, .56, .45))

    def write(self, folder):
        (folder / "scene.bin").write_bytes(self.data)
        (folder / "scene.gltf").write_text(json.dumps(dict(
            asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=list(range(len(self.nodes))))], meshes=self.meshes, nodes=self.nodes,
            materials=self.materials, buffers=[dict(uri="scene.bin", byteLength=len(self.data))], bufferViews=self.views, accessors=self.accessors)))


def measure(folder, mode, args):
    """What the camera takes for white in each place, and how far that moves while the camera rests and while it turns."""
    asked, commands = [], ["set look=night fog=0 clouds=0 wind=0 warmth=0.85 lamps=1 balance=0.9 " + args.set]

    def ask(place, what):
        asked.append((place, what))
        commands.append("state")

    def visit(place, x, z, height, exposure):
        commands.extend([f"set eye.x={x} eye.y={height} eye.z={z} yaw=0 pitch=-8 exposure.fixed={exposure}", "step frames=150"])
        if args.views:
            commands.append("shot out=" + json.dumps(str(folder / f"{mode}-{place.replace(' ', '_')}.png")))
        ask(place, "white")
        for _ in range(12):
            commands.append("step frames=1")
            ask(place, "rest")
        for _ in range(40):
            commands.extend(["look right=1", "step frames=1"])
            ask(place, "turn")

    for place, room, exposure in VISITS:
        visit(place, list(ROOMS).index(room) * APART, 1.9, 1.5, exposure)
    commands.append("set sun.height=45 sun.heading=150 clouds=0")
    visit("yard", len(ROOMS) * APART + 30, 6, 1.6, .02)
    script = folder / f"{mode}.txt"
    script.write_text("\n".join(commands + ["quit"]) + "\n")
    env = dict(os.environ)
    if args.driver:
        env.update(VK_DRIVER_FILES=str(args.driver.resolve()), VK_ICD_FILENAMES=str(args.driver.resolve()))
    run = subprocess.run(["./build/ichor", "serve", f"name=white{os.getpid()}", "people=0", f"scene={folder}/scene.gltf", f"light={mode}",
                          f"size={args.size}", "upscale=1", "denoiser=own", "without=window", "sound=0", "dlss5=0", "budget=0", f"run={script}"],
                         env=env, stdout=subprocess.PIPE, text=True)
    (folder / f"{mode}.log").write_text(run.stdout)
    answers = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
    refused = [a for a in answers if not a.get("ok")]
    states = [a for a in answers if "white" in a]
    if run.returncode or refused or len(states) != len(asked):
        raise SystemExit(f"{mode} stopped with code {run.returncode} after {len(states)} of {len(asked)} answers: {refused[:1]}. See {folder / f'{mode}.log'}")
    found = {}
    for (place, what), state in zip(asked, states):
        found.setdefault(place, {}).setdefault(what, []).append(state["white"])
    return found


def apart(a, b):
    """How far two colors differ at most, as a share."""
    return max(abs(x / y - 1) for x, y in zip(a, b))


def lean(color):
    """How much warmer than gray a color is, and how much greener."""
    red, green, blue = map(math.log, color)
    return (red - blue) / 2, green - (red + blue) / 2


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path, help="new output folder")
    parser.add_argument("--driver", type=Path)
    parser.add_argument("--size", default="640x360")
    parser.add_argument("--mode", choices=["steady", "paths"], action="append")
    parser.add_argument("--set", default="", help="more fields to set, as NAME=NUMBER ...")
    parser.add_argument("--views", action="store_true")
    parser.add_argument("--only-show", action="store_true")
    args = parser.parse_args()
    folder = args.out.resolve()
    folder.mkdir(parents=True)
    scene = Scene()
    for i, room in enumerate(ROOMS.values()):
        scene.room(i * APART, *room)
    scene.yard(len(ROOMS) * APART + 30)
    scene.write(folder)

    wrong, all_found = [], {}

    def check(name, off, most):
        print(f"{'ok   ' if off <= most else 'WRONG'} {name}: {off:.4f}, at most {most}")
        if off > most:
            wrong.append(name)

    for mode in args.mode or ["steady", "paths"]:
        found = all_found[mode] = measure(folder, mode, args)
        whites = {place: f["white"][0] for place, f in found.items()}
        for place, f in found.items():
            print(f"{mode} {place}: white {whites[place]}, moves by {max(apart(w, whites[place]) for w in f['rest']):.4f} at rest and by "
                  f"{max(map(apart, f['turn'], f['turn'][1:])):.4f} a frame while it turns, {apart(f['turn'][-1], whites[place]):.4f} in all")
        if args.only_show:
            continue
        # At night 0.45 of what is warm about a lamp stays, and by day less than 0.2 of what is warmer than a low sun. The balance takes 0.9 of the rest.
        (warm, green), cool = lean(WARM), lean(COOL)[0]
        by_day = .9 * (warm - .2 * (1 - math.exp(-3 * (warm - .27))))
        check(f"{mode}: the stated part of a lamp's warmth stays at night", abs(lean(whites["white"])[0] - .9 * .55 * warm), .01)
        check(f"{mode}: and by day", abs(lean(whites["white by day"])[0] - by_day), .01)
        check(f"{mode}: nothing of a cool lamp stays", abs(lean(whites["cool"])[0] - .9 * cool), .01)
        # Grays lean to magenta by 0.08 at night.
        check(f"{mode}: the green of a lamp goes", abs(lean(whites["white"])[1] - .9 * green - .08), .01)
        for place in ("red", "cloth", "glass", "shelf"):
            check(f"{mode}: the lamp in {place} is as white as in a white room", apart(whites[place], whites["white"]), .01)
        check(f"{mode}: white between two lamps lies between theirs", max(0, lean(whites["cool"])[0] - lean(whites["two"])[0], lean(whites["two"])[0] - lean(whites["white"])[0]), 0)
        check(f"{mode}: without light white is that of daylight", abs(lean(whites["dark"])[0]), .01)
        check(f"{mode}: white in the sun", apart(whites["yard"], DAYLIGHT), .03)
        for place, f in found.items():
            # Half a percent is about half a step of an 8-bit picture where it is white, and less where it is darker, so nobody sees it.
            check(f"{mode}: white rests in {place}", max(apart(w, whites[place]) for w in f["rest"]), .005)
            check(f"{mode}: and goes slowly while the camera turns", max(map(apart, f["turn"], f["turn"][1:])), .02)
    if not args.only_show and len(all_found) == 2:
        for place in all_found["steady"]:
            check(f"both modes agree in {place}", apart(*(f[place]["white"][0] for f in all_found.values())), .01)
    if wrong:
        sys.exit(f"{len(wrong)} wrong")


if __name__ == "__main__":
    main()
