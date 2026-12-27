# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["mediapipe", "numba", "etcpak==0.9.15", "meshoptimizer==0.2.30a0", "pillow", "numpy", "scipy"]
# ///
"""Finds the joints of scanned people and writes them to tools/joints.json, where tools/seated.py reads them.

Run it with: uv run tools/joints.py ID ...
It draws each scan from many sides, lets MediaPipe find the joints in the pictures, and takes the place that most of the
rays through them agree on. Joints are in meters, in the space of a figure: y is up, and the front is towards z.
"""
import json
import pathlib
import sys
import urllib.request

import mediapipe
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision
from PIL import Image

import scans
from raster import Camera

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILE = ROOT / "tools/joints.json"
MODELS = "https://storage.googleapis.com/mediapipe-models/"
# The numbers of MediaPipe for wrists, tips of the index fingers and elbows.
ARMS = {"L": (15, 19, 13), "R": (16, 20, 14)}


def model(kind, name):
    path = ROOT / "assets/cache/scans" / f"{name}.task"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(f"{MODELS}{kind}/{name}/float16/latest/{name}.task", timeout=300) as r:
            path.write_bytes(r.read())
    return BaseOptions(model_asset_path=str(path))


def around(middle, distance, degrees, width, height, lifts):
    for lift in lifts:
        for a in np.radians(np.arange(0, 360, 30)) + lift * 0.7:
            way = np.array([np.sin(a) * np.cos(lift), np.sin(lift), np.cos(a) * np.cos(lift)])
            yield Camera(middle + way * distance, middle, degrees, width, height)


def meeting(rays, eyes, weights, near):
    """The point that most rays pass within `near` meters of."""
    rng = np.random.default_rng(0)

    def point(w):
        m = (np.eye(3) - rays[:, :, None] * rays[:, None]) * w[:, None, None]
        return np.linalg.solve(m.sum(0) + 1e-9 * np.eye(3), np.einsum("nij,nj->i", m, eyes))

    def away(p):
        q = p - eyes
        return np.linalg.norm(q - rays * np.sum(q * rays, 1, keepdims=True), axis=1)

    best = (-1.0, None)
    for _ in range(200):
        pair = rng.choice(len(rays), 2, replace=False, p=weights / weights.sum())
        if abs(rays[pair[0]] @ rays[pair[1]]) < 0.97:
            w = np.zeros(len(rays))
            w[pair] = 1.0
            p = point(w)
            best = max(best, (float(weights[away(p) < near].sum()), p), key=lambda x: x[0])
    p = best[1]
    for _ in range(5):
        p = point(weights / (1 + (away(p) / (near / 2)) ** 2) ** 2)
    return p


def places(found, near):
    """Each joint out of what was found in each picture: a camera, points in pixels and how sure they are."""
    eyes = np.array([c.eye for c, _, _ in found])
    rays = np.array([[c.ray(*p) for p in points] for c, points, _ in found])
    sure = np.array([s for _, _, s in found])
    return np.array([meeting(rays[:, j], eyes, sure[:, j], near) for j in range(rays.shape[1])])


def find(name):
    s = scans.read(name)
    picture = np.asarray(s.picture.resize((4096, 4096), Image.LANCZOS))
    pos = s.pos * [-1, 1, -1]

    def seen(camera, detector):
        img = camera.draw(pos, s.tris, s.uv, s.corners, picture)
        return detector.detect(mediapipe.Image(image_format=mediapipe.ImageFormat.SRGB, data=img))

    found = []
    with vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(model("pose_landmarker", "pose_landmarker_heavy"), min_pose_detection_confidence=0.3)) as detector:
        for c in around((pos.min(0) + pos.max(0)) / 2, 3.4, 36, 640, 960, (0.0, 0.35, -0.25)):
            for p in seen(c, detector).pose_landmarks[:1]:
                found.append((c, [(q.x * c.width, q.y * c.height) for q in p], [q.visibility**2 + 1e-3 for q in p]))
    body = places(found, 0.04)
    out = {"body": np.round(body, 4).tolist()}
    with vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(model("hand_landmarker", "hand_landmarker"), num_hands=2, min_hand_detection_confidence=0.25)) as detector:
        for side, (wrist, finger, elbow) in ARMS.items():
            way = body[finger] - body[elbow]
            found = []
            for c in around(body[wrist] + way / np.linalg.norm(way) * 0.07, 0.75, 28, 480, 480, (-0.5, 0.1, 0.7)):
                r = seen(c, detector)
                for p, kind in zip(r.hand_landmarks, r.handedness):
                    points = [(q.x * c.width, q.y * c.height) for q in p]
                    ray, q = c.ray(*points[0]), body[wrist] - c.eye
                    # The other hand may be in the picture too.
                    if np.linalg.norm(q - ray * (q @ ray)) < 0.07:
                        found.append((c, points, [kind[0].score * (1.0 if kind[0].category_name[0] != side else 0.6)] * len(points)))
            if len(found) >= 4:
                out[side] = np.round(places(found, 0.015), 4).tolist()
    return out


def main():
    known = json.loads(FILE.read_text()) if FILE.exists() else {}
    for name in sys.argv[1:]:
        known[name] = find(name)
        print(name, "with hands", [k for k in "LR" if k in known[name]], flush=True)
    FILE.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in sorted(known.items())) + "\n}\n")


if __name__ == "__main__":
    main()
