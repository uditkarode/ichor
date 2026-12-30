# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["DracoPy==2.2.0", "meshoptimizer==0.2.30a0", "pillow==13.0.0", "numpy==2.5.5"]
# ///
"""Says whether a model of a person has all that `ichor add character` needs, as `ichor check body` does. It writes nothing.

Run it with: uv run tools/check_body.py --from FILE [--height METERS]
What it prints is JSON.
"""
import argparse
import json
import pathlib
import sys

import figure_read
import figure_told
from figure_read import Refused

EXAMPLE = "ichor check body downloads/thief.glb"


def check(path, height=None):
    model = figure_read.read(path)
    told = figure_told.read(model, height=height)
    return {
        "ok": True, "file": str(path), "person": told.person, "height": round(height or told.height, 2), "bones": {b: model.names[n] for b, n in told.bones.items()},
        "materials": figure_told.materials(model, told), "face": {x: list(dict.fromkeys(name for _, name in binds)) for x, binds in told.face.items()},
        "moves_with": figure_told.carried(told), "lacks": figure_told.lacking(model, told), "source": told.source, "license": told.license,
        "next": f"ichor add character {path} name=NAME",
    } | ({"notes": model.left_out} if model.left_out else {})  # fmt: skip


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--from", dest="source", required=True)
    p.add_argument("--height", type=float)
    args = p.parse_args()
    try:
        answer = check(pathlib.Path(args.source).resolve(), args.height)
    except Refused as e:
        answer = e.answer(EXAMPLE)
    print(json.dumps(answer, ensure_ascii=False, separators=(",", ":")))
    sys.exit(0 if answer["ok"] else 1)


if __name__ == "__main__":
    main()
