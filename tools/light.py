# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow"]
# ///
"""How much of the exact light boxes of a picture have, from files that `ichor do compare what=input light=FILE` writes.

uv run tools/light.py [--map OUT.png] BOXES.txt FILE...

A line of BOXES.txt is a name and a box: `paving 180,960,100,50`. Each file gets a column with the share of the exact light. The map
shows for each file where the light is too dark (blue) or too bright (red), up to a factor of two."""
import argparse
import numpy as np
from PIL import Image

EYE = np.array([0.2126, 0.7152, 0.0722])


def light(words):
    c = np.stack([words & 511, words >> 9 & 511, words >> 18 & 511], -1).astype(np.float64)
    return c * np.exp2((words >> 27).astype(np.float64) - 24)[..., None]


def load(path):
    raw = np.fromfile(path, "<u4")
    w, h = int(raw[0]), int(raw[1])
    return [light(raw[2 + i * w * h:2 + (i + 1) * w * h].reshape(h, w)) for i in range(2)]


def blocks(v, n):
    h, w = v.shape[0] // n * n, v.shape[1] // n * n
    return v[:h, :w].reshape(h // n, n, w // n, n).mean((1, 3))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--map")
    a.add_argument("boxes")
    a.add_argument("files", nargs="+")
    a = a.parse_args()
    boxes = [(n, [int(v) for v in b.split(",")]) for n, b in (l.split() for l in open(a.boxes) if l.strip())]
    every = [load(f) for f in a.files]
    print(f"{'':18}{'exact':>9}  " + "".join(f"{f.rsplit('/', 1)[-1].split('.')[0][:16]:>18}" for f in a.files))
    for name, (x, y, w, h) in boxes + [("all", [0, 0, 1 << 20, 1 << 20])]:
        row = f"{name:18}{every[0][1][y:y + h, x:x + w].mean((0, 1)) @ EYE:9.4f}  "
        for ours, exact in every:
            o, e = ours[y:y + h, x:x + w].mean((0, 1)), exact[y:y + h, x:x + w].mean((0, 1))
            row += f"{o @ EYE / max(e @ EYE, 1e-9):6.3f}" + "".join(f"{v:4.0f}" for v in 100 * o / np.maximum(e, 1e-9))
        print(row)
    if a.map:
        rows = []
        for ours, exact in every:
            r = np.log2((blocks(ours @ EYE, 8) + 1e-4) / (blocks(exact @ EYE, 8) + 1e-4)).clip(-1, 1)
            c = np.stack([np.where(r > 0, 1, 1 + r), 1 - abs(r), np.where(r < 0, 1, 1 - r)], -1)
            rows.append(np.asarray(Image.fromarray((c * 255).astype(np.uint8)).resize((r.shape[1] * 5, r.shape[0] * 5), 0)))
        Image.fromarray(np.hstack(rows)).save(a.map)


main()
