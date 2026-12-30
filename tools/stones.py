# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "pillow>=11"]
# ///
"""Makes the map of the single stones of a wall or of paving, by which the engine gives each stone a shade of its own.

Run it with: uv run tools/stones.py WALL.json MAP.png

WALL.json states where the stones are on the picture that the wall repeats. All numbers are parts of its width or height, from its
top left corner:

  {"joint": 0.01, "rows": [{"high": 0.5, "joints": [0.0, 0.5]}, {"high": 0.5, "joints": [0.25, 0.75]}]}
  {"joint": 0.01, "stones": [[[0.0, 0.0], [0.5, 0.1], [0.4, 0.6]], ...]}

  joint    how wide the joints are
  rows     from top to bottom, with their heights and where their upright joints are. A row without any goes on without an end
  stones   or else the outline of each stone, from corner to corner. What is outside of all of them is joint
  top      where the first row begins, 0 when it is left out
  repeat   [across, down]: rows and stones state only one part of the picture, which has so many of it. [1, 1] when it is left out

Rows and outlines go to the middle of the joints. A stone can go on over the edge of the picture, where the picture repeats.

The map has 256x256 pixels with three numbers: red is the same all over a stone, green says in which repeat of the picture the stone
begins, and blue is how much of the pixel is joint. The material of a glTF file names it in its extras, as
{"stones": {"index": TEXTURE}}.
"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw

SIDE = 256
# The map is drawn so many times larger, for joints that are finer than a pixel.
FINER = 8
# As in pkg/render/stones.blood and shaders/core/wear.h.
ENDLESS_ACROSS = 16
FIELDS = {"joint", "rows", "stones", "top", "repeat"}


def outlines(wall):
    """The outline of each stone of one part, and whether it goes on without an end across."""
    if "stones" in wall:
        return [([tuple(p) for p in s], False) for s in wall["stones"]]
    out, y = [], wall.get("top", 0.0)
    for row in wall["rows"]:
        low, joints = y + row["high"], row["joints"]
        for i, x in enumerate(joints):
            end = joints[i + 1] if i + 1 < len(joints) else joints[0] + 1 / wall.get("repeat", [1, 1])[0]
            out.append(([(x, y), (end, y), (end, low), (x, low)], False))
        if not joints:
            out.append(([(0, y), (1, y), (1, low), (0, low)], True))
        y = low
    return out


def check(wall):
    """Why the file states no wall, or nothing."""
    if odd := set(wall) - FIELDS:
        return f"{sorted(odd)[0]} is none of {', '.join(sorted(FIELDS))}"
    if not 0 < wall.get("joint", 0) < 0.5:
        return "it needs joint, how wide the joints are, above 0 and below 0.5"
    if ("rows" in wall) == ("stones" in wall):
        return "it needs either rows or stones"
    if not wall.get("rows", wall.get("stones")):
        return "there are no stones in it"
    across, down = wall.get("repeat", [1, 1])
    if "rows" in wall:
        for i, r in enumerate(wall["rows"]):
            if set(r) != {"high", "joints"}:
                return f"row {i} needs high and joints, and nothing else"
        high = sum(r["high"] for r in wall["rows"])
        if abs(high - 1 / down) > 0.001:
            return f"its rows are {high:.4f} high together, and that has to be {1 / down:.4f}"
        for i, r in enumerate(wall["rows"]):
            if r["joints"] != sorted(set(r["joints"])) or r["joints"] and r["joints"][-1] - r["joints"][0] >= 1 / across:
                return f"the joints of row {i} have to go from left to right, over less than {1 / across:.4f}"
            if not r["joints"] and across > 1:
                return f"row {i} goes on without an end, which needs repeat to begin with 1"
    for i, s in enumerate(wall.get("stones", [])):
        if len(s) < 3 or any(not -1 <= v <= 2 for p in s for v in p):
            return f"stone {i} needs three corners or more, each from -1 to 2"
    return None


def map_of(wall):
    """The map as a picture, and how many stones there are."""
    side = SIDE * FINER
    number = Image.new("I", (side, side), 0)
    joint = Image.new("L", (side, side), 255)
    paint, line = ImageDraw.Draw(number), ImageDraw.Draw(joint)
    across, down = wall.get("repeat", [1, 1])
    homes, count = [0], 0
    parts = [([(x + i / across, y + j / down) for x, y in s], endless) for j in range(down) for i in range(across) for s, endless in outlines(wall)]
    tiles = [(a, d) for a in (-1, 0, 1) for d in (-1, 0, 1)]
    for s, endless in parts:
        count += 1
        for a, d in tiles:
            # Seen from the pixel, the stone begins `a` repeats to the left and `d` up, which the map has as one less.
            homes.append(1 - a | 1 - d << 2 | (ENDLESS_ACROSS if endless else 0))
            at = [((x + a) * side, (y + d) * side) for x, y in s]
            paint.polygon(at, fill=len(homes) - 1)
            line.polygon(at, fill=0)
    wide = max(1, round(wall["joint"] * side))
    for s, endless in parts:
        for a, d in tiles:
            at = [((x + a) * side, (y + d) * side) for x, y in s]
            for i, p in enumerate(at):
                if not (endless and i % 2):
                    line.line([p, at[(i + 1) % len(at)]], fill=255, width=wide)
    number = np.asarray(number)[FINER // 2 :: FINER, FINER // 2 :: FINER].copy()
    if not number.any():
        sys.exit("all its stones are smaller than a pixel of the map")
    # What is outside of all outlines belongs to the stone that is nearest.
    while (number == 0).any():
        for axis, by in ((1, 1), (0, 1), (1, -1), (0, -1)):
            other = np.roll(number, by, axis)
            number = np.where(number == 0, other, number)
    # Neighbors get numbers that are far apart.
    red = ((number - 1) // len(tiles) * 97 % 256).astype(np.uint8)
    green = np.array(homes)[number].astype(np.uint8)
    blue = np.asarray(joint.resize((SIDE, SIDE), Image.Resampling.BOX))
    return Image.fromarray(np.stack([red, green, blue], 2)), count


def write_map(source, to):
    with open(source) as f:
        wall = json.load(f)
    if why := check(wall):
        sys.exit(f"{source}: {why}")
    picture, count = map_of(wall)
    picture.save(to, optimize=True)
    return count


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(f"{sys.argv[2]}: {write_map(*sys.argv[1:])} stones")
