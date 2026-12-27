"""Records what the denoiser gets, with exact pictures beside it, from many places and in many lights.

    python tools/denoiser/record.py DIR MINUTES SEED [--scene assets/honore/honore.gltf] [--samples 40]

Run it where `build/ichor` is. It needs a graphics card with ray tracing: a recording of 12 frames takes about ten seconds.
The views in KEPT_OUT and what is near them are left out, so that they can tell how good a trained denoiser is.
"""
import argparse
import json
import math
import random
import subprocess
import sys
import time

# For a scene: places, how far around them, and the directions.
KEPT_OUT = {
    "assets/bistro/bistro.gltf": [((-26.4, 11.2), 9, (107, 190)), ((-17.8, 13.7), 9, (60,))],
    "assets/honore/honore.gltf": [((0, 0), 2.5, (3,))],
}


class Display:
    def __init__(self, name, *options):
        self.name = name
        self.process = subprocess.Popen(["build/ichor", "serve", "name=" + name, *options], stdout=subprocess.PIPE, text=True)
        while '"ok":true' not in self.process.stdout.readline():
            if self.process.poll() is not None:
                sys.exit("the display does not start")

    def do(self, command):
        done = subprocess.run(["build/ichor", "do", "name=" + self.name, *command.split()], capture_output=True, text=True)
        if self.process.poll() is not None:
            sys.exit("the display is gone")
        return json.loads(done.stdout)


def light(r):
    kind = r.choices(["day", "low", "dusk", "night"], [0.4, 0.22, 0.08, 0.3])[0]
    height = r.uniform(*{"day": (18, 65), "low": (2, 14), "dusk": (-5, 1), "night": (-20, -8)}[kind])
    wet = 0 if r.random() < 0.6 else r.uniform(0.2, 1)
    return (
        f"set sun.height={height:.1f} sun.heading={r.uniform(0, 360):.0f} wet={wet:.2f} fog={r.choice([0.0001, 0.0003, 0.001, 0.004, 0.012])}"
        f" warmth={r.uniform(0.2, 0.9):.2f} clouds={r.choice([0, 0.2, 0.5, 0.8])} exposure.fixed=0"
    )


def view(r, spots):
    """A place to look from, how to move from there, and how near things may be."""
    x, z, ground = r.choice(spots)
    fov = r.choice([19, 25, 38, 47, 60])
    if r.random() < 0.4:
        # Someone's head and shoulders, from close by to across the street.
        far, a = r.choice([0.8, 1.2, 2, 3.5, 7]), r.uniform(0, 2 * math.pi)
        yaw = math.degrees(math.atan2(-math.sin(a), math.cos(a))) % 360 + r.uniform(-8, 8)
        x, z, up, pitch = x + far * math.sin(a), z + far * math.cos(a), r.uniform(1.1, 1.8), r.uniform(-8, 4)
        speed, turn, nearest = r.choice([0.05, 0.2, 0.6]), r.choice([0, 0, 3, 10]), 0.35
    else:
        x, z, up, yaw, pitch = x + r.uniform(-2, 2), z + r.uniform(-2, 2), r.choice([1.6, 1.6, 1.7, 1.2, 0.5, 2.5, 4, 6]), r.uniform(0, 360), r.uniform(-28, 18)
        speed, turn, nearest = r.choice([0.3, 1, 2, 5]), r.choice([0, 0, 5, 20, 60]) * fov / 40, 0.7
    move = ""
    if r.random() > 0.2:
        move = (
            f" forward={r.uniform(-speed, speed):.2f} right={r.uniform(-speed, speed):.2f} up={r.uniform(-speed, speed) * 0.2:.2f}"
            f" turn={r.uniform(-turn, turn):.1f} tilt={r.uniform(-turn, turn) * 0.3:.1f}"
        )
    return (x, z, yaw), f"set eye.x={x:.2f} eye.y={ground + up:.2f} eye.z={z:.2f} yaw={yaw:.1f} pitch={pitch:.1f} fov={fov}", move, nearest


def is_kept_out(scene, x, z, yaw):
    return any(
        math.hypot(x - a, z - b) < far and any(abs((yaw - w + 180) % 360 - 180) < 55 for w in ways)
        for (a, b), far, ways in KEPT_OUT.get(scene, [])
    )


def main():
    a = argparse.ArgumentParser()
    a.add_argument("folder")
    a.add_argument("minutes", type=float)
    a.add_argument("seed", type=int)
    a.add_argument("--scene", default="assets/bistro/bistro.gltf")
    a.add_argument("--samples", type=int, default=40)
    a.add_argument("--frames", type=int, default=12)
    a = a.parse_args()
    r, end, made = random.Random(a.seed), time.time() + 60 * a.minutes, 0
    display = Display(f"record{a.seed}", "size=640x360", "upscale=2", "denoiser=own", "scene=" + a.scene)
    display.do("step frames=240")
    while time.time() < end:
        if made % 10 == 0:
            display.do(light(r))
            display.do("step frames=90")
            # Where people are is where a camera can be.
            spots = [(p["x"], p["z"], p["y"]) for p in display.do("people")["people"] if p["shown"]]
        place, look, move, nearest = view(r, spots)
        if is_kept_out(a.scene, *place):
            continue
        display.do(look)
        display.do("step frames=1")
        if display.do("pick").get("distance", 99) < nearest:
            continue
        display.do(f"record out={a.folder}/{a.seed}_{made:05d}.bin frames={a.frames} lead={r.choice([0, 4, 12, 30])} samples={a.samples}{move}")
        made += 1
    display.do("quit")
    print(made, "recordings")


if __name__ == "__main__":
    main()
