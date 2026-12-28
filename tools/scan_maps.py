# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["mediapipe==1.5.0", "open3d==0.20.0", "etcpak==0.9.15", "meshoptimizer==0.2.30a0", "pillow", "numpy", "scipy"]
# ///
"""Tells tools/scans.py what a scanned person is made of. A scan is one mesh with one color texture; this makes the rest.

Run it with: uv run tools/scan_maps.py [ID ...], before tools/scans.py
For each scan it writes to assets/cache/scans/maps, in the layout of the color texture:
ID_mask.png    red is skin, green is hair, blue is leather and rubber, and black is cloth
ID_gloss.png   red is the shine and green the skin of `person_roughness` in shaders/core/scene.h
ID_light.png   how much light of the scanner's room is painted into the color, to be divided out
ID_relief.png  how the surface leans between the vertices, out of the scan's finest mesh, and threads out of its color, for
               those in NEAR. It is a direction in the axes of tools/scans.py, so it fits any layout.
ID_shape.npy   the places of its vertices without the spikes that hair on arms, chests and brows leaves on the skin

For the masks the scan is drawn from many sides. A small network that Google trained on photographs (MediaPipe's segmenter,
Apache 2.0) labels each picture, all pictures vote for each point of the texture, and color settles the borders.
"""
import io
import json
import pathlib
import sys
import urllib.request
import zipfile

import mediapipe as mp
import numpy as np
import open3d as o3d
from mediapipe.tasks.python import BaseOptions, vision
from PIL import Image, ImageDraw
from scipy import ndimage, sparse
from scipy.spatial import cKDTree

import scans
from pack import put, tangents

MODEL = "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/1/selfie_multiclass_256x256.tflite"
FACES = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
TO = scans.MAPS
# Those whom tools/seated.py seats have their joints there.
JOINTS = scans.ROOT / "tools/joints.json"
NEAR = "HSR0161-Body-012 HSR0040-Body-086 HSR0042-Body-008 HSR0028-Body-028".split()
# Coats of nylon and of waxed cotton, and how much they shine.
COATS = {"HSR0015-Body-009": 0.22, "HSR0015-Body-015": 0.22, "HSR0040-Body-012": 0.15}
# What the network tells apart.
NOTHING, HAIR, BODY, FACE, CLOTHES, OTHER = range(6)
SEEN = 512


def network(cache):
    path = pathlib.Path(cache) / "selfie_multiclass_256x256.tflite"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(MODEL, timeout=300) as r:
            path.write_bytes(r.read())
    options = vision.ImageSegmenterOptions(base_options=BaseOptions(model_asset_path=str(path)), output_confidence_masks=True)
    return vision.ImageSegmenter.create_from_options(options)


def rays(v, f):
    s = o3d.t.geometry.RaycastingScene()
    s.add_triangles(o3d.core.Tensor(v.astype(np.float32)), o3d.core.Tensor(f.astype(np.uint32)))
    return s


def cast(scene, at, to):
    """The triangle, the weights of its corners and the distance for each ray. The triangle is -1 where there is none."""
    a = scene.cast_rays(o3d.core.Tensor(np.concatenate([np.broadcast_to(at, to.shape), to], -1).astype(np.float32)))
    t, uv, far = a["primitive_ids"].numpy(), a["primitive_uvs"].numpy(), a["t_hit"].numpy()
    return np.where(np.isfinite(far), t.astype(np.int64), -1), np.stack([1 - uv.sum(-1), uv[..., 0], uv[..., 1]], -1), far


def unfold(vt, ft, size):
    """The triangle and its weights at each point of a texture of that size. Rows run from the top."""
    flat = np.concatenate([vt, np.zeros((len(vt), 1))], 1)
    x, y = np.meshgrid((np.arange(size) + 0.5) / size, 1 - (np.arange(size) + 0.5) / size)
    at = np.stack([x, y, np.ones_like(x)], -1)
    return cast(rays(flat, ft), at, np.broadcast_to(np.array([0.0, 0.0, -1.0]), at.shape))[:2]


def normals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    out = np.zeros_like(v)
    for k in range(3):
        np.add.at(out, f[:, k], n)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


class View:
    """A camera at `eye` that looks at `at` and shows a square that is `wide` meters there."""

    def __init__(self, eye, at, wide):
        self.eye, z = np.asarray(eye, float), np.asarray(at, float) - eye
        far = np.linalg.norm(z)
        self.z = z / far
        self.x = np.cross(self.z, (0.0, 0.0, 1.0))
        self.x /= np.linalg.norm(self.x)
        self.y = np.cross(self.x, self.z)
        self.scale = SEEN / (wide / far)

    def draw(self, scene, color, vt, ft):
        s = (np.arange(SEEN) + 0.5 - SEEN / 2) / self.scale
        d = self.z + self.x * s[None, :, None] - self.y * s[:, None, None]
        t, w, _ = cast(scene, self.eye, d)
        size = len(color)
        uv = np.einsum("hwk,hwkc->hwc", w, vt[ft[np.maximum(t, 0)]])
        c = color[((1 - uv[..., 1]) * size).astype(int).clip(0, size - 1), (uv[..., 0] * size).astype(int).clip(0, size - 1)].copy()
        c[t < 0] = (96, 96, 96)
        return c

    def place(self, p):
        d = p - self.eye
        z = d @ self.z
        return np.stack([d @ self.x / z * self.scale + SEEN / 2, -(d @ self.y) / z * self.scale + SEEN / 2], -1), z


def views(v):
    """Cameras around the whole body, its upper half, and the head."""
    top, mid = v[:, 2].max(), np.median(v[:, :2], 0)
    skull = v[v[:, 2] > top - 0.22]
    head = np.array([*np.median(skull[:, :2], 0), top - 0.13])
    out = []
    for at, wide, far, ups, count in ((np.array([*mid, top / 2]), top * 1.08, 4.5, (0.0,), 12), (np.array([*mid, top - 0.42]), 1.0, 3.0, (-0.1, 0.25), 12), (head, 0.62, 1.6, (-0.25, 0.15, 0.6), 12), (np.array([*mid, top * 0.27]), top * 0.62, 3.0, (0.0,), 12)):
        for up in ups:
            for a in np.arange(count) * 2 * np.pi / count:
                out.append(View(at + far * np.array([np.sin(a) * np.cos(up), np.cos(a) * np.cos(up), np.sin(up)]), at, wide))
    return out


def votes(v, f, vt, ft, color, net, size=2048):
    """The chance of each class for each point of a texture of that size, and the place, the normal and the triangle there."""
    scene = rays(v, f)
    t, w = unfold(vt, ft, size)
    used = t >= 0
    n = normals(v, f)
    p = np.einsum("nk,nkc->nc", w[used], v[f[t[used]]])
    m = np.einsum("nk,nkc->nc", w[used], n[f[t[used]]])
    total, weight = np.zeros((len(p), 6), np.float32), np.full(len(p), 1e-6, np.float32)
    for view in views(v):
        picture = view.draw(scene, color, vt, ft)
        out = net.segment(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(picture)))
        chance = np.dstack([c.numpy_view().reshape(SEEN, SEEN) for c in out.confidence_masks])
        at, z = view.place(p)
        toward = view.eye - p
        far = np.linalg.norm(toward, axis=1)
        facing = np.sum(toward * m, 1) / far
        inside = (facing > 0.15) & (np.abs(at - SEEN / 2) < SEEN / 2 - 1).all(1) & (z > 0)
        i = np.flatnonzero(inside)
        # What something else hides gets no vote.
        o = o3d.core.Tensor(np.concatenate([p[i] + m[i] * 2e-3, toward[i] / far[i, None]], 1).astype(np.float32))
        i = i[~scene.test_occlusions(o).numpy()]
        x, y = at[i].T
        c = np.stack([ndimage.map_coordinates(chance[..., k], [y - 0.5, x - 0.5], order=1, mode="nearest") for k in range(6)], 1)
        k = facing[i] ** 2
        total[i] += c * k[:, None]
        weight[i] += k
    out = np.zeros((size, size, 6), np.float32)
    out[used] = total / weight[:, None]
    places, ways = np.zeros((size, size, 3), np.float32), np.zeros((size, size, 3), np.float32)
    places[used], ways[used] = p, m
    return out, places, ways, used


def lab(rgb):
    """Colors in Oklab (Björn Ottosson), where equal steps look equal."""
    c = (rgb.astype(np.float32) / 255.0) ** 2.2
    m = np.cbrt(c @ np.array([[0.4122, 0.2119, 0.0883], [0.5363, 0.6807, 0.2817], [0.0514, 0.1074, 0.6300]], np.float32))
    return m @ np.array([[0.2105, 1.9780, 0.0259], [0.7936, -2.4286, 0.7828], [-0.0041, 0.4506, -0.8087]], np.float32)


def near(places, colors, p, c, reach, count=24):
    """How far the color of points is from that of the places next to them, and how far away those are."""
    tree = cKDTree(places)
    far, i = tree.query(p, count, distance_upper_bound=reach, workers=-1)
    there = np.isfinite(far)
    apart = np.linalg.norm(colors[np.where(there, i, 0)] - c[:, None], axis=2) + np.where(there, 0, 9.0)
    return np.sort(apart, 1)[:, : count // 4].mean(1), far[:, 0]


def masks(found, color):
    """Skin, hair and leather as pictures from 0 to 1 in the layout of the texture, out of what `votes` found. The rest is
    cloth. Leather stands for everything smooth that people have on them: shoes, straps, phones."""
    chance, places, ways, used = found
    size, p = len(used), places[used]
    face = chance[..., FACE][used]
    chance = np.dstack([chance[..., BODY] + chance[..., FACE], chance[..., HAIR], chance[..., OTHER], chance[..., CLOTHES]])[used].astype(np.float32)
    c = lab(np.asarray(Image.fromarray(color).resize((size, size), Image.BOX))[used])
    # Whatever else is on a head is a hat, and most hats are cloth.
    high = np.clip((p[:, 2] / p[:, 2].max() - 0.74) / 0.04, 0, 1) * chance[:, 2]
    chance[:, 2] -= high
    chance[:, 3] += high
    # Someone's skin has one hue, apart from lips, eyes and shade in the face.
    skin = c[face > 0.9][:, 1:]
    if len(skin) > 1000:
        mid = np.median(skin, 0)
        off = np.abs(c[:, 1:] - mid) / (1.4826 * np.median(np.abs(skin - mid), 0) + 0.008)
        other = np.clip((np.hypot(*off.T) - 3.0) / 1.5, 0, 1) * np.clip((0.8 - face) / 0.2, 0, 1) * chance[:, 0]
        chance[:, 0] -= other
        chance[:, 3] += other
    # Feet: the network was trained on faces and does not tell shoes from trousers.
    foot = np.clip((0.09 - p[:, 2]) / 0.02, 0, 1) * chance[:, 3]
    chance[:, 2] += foot
    chance[:, 3] -= foot
    total = chance.sum(1)
    chance /= np.maximum(total, 1e-6)[:, None]
    # Points that no camera saw well take after those that are next to them.
    seen = total > 0.3
    _, i = cKDTree(p[seen]).query(p[~seen], 1, workers=-1)
    chance[~seen] = chance[seen][i]
    # Along the borders, color decides between the surfaces on both sides.
    best = chance.argmax(1)
    sure = seen & (chance.max(1) > 0.85)
    score = np.log(chance + 0.02)
    some = np.random.default_rng(1)
    kinds = [np.flatnonzero(sure & (best == k)) for k in range(4)]
    open_ = ~sure
    for k in range(4):
        # So close to another kind, a sure vote may still be on the wrong side.
        if len(kinds[k]) > 50:
            others = np.flatnonzero(sure & (best != k))
            far, _ = cKDTree(p[some.choice(kinds[k], min(len(kinds[k]), 60000), False)]).query(p[others], 1, distance_upper_bound=0.012, workers=-1)
            open_[others[np.isfinite(far)]] = True
    todo = np.flatnonzero(open_)
    for k in range(4):
        base = kinds[k][~open_[kinds[k]]]
        if len(base) < 50:
            score[todo, k] -= 8.0
            continue
        base = some.choice(base, min(len(base), 400000), False)
        apart, _ = near(p[base], c[base], p[todo], c[todo], 0.09)
        score[todo, k] -= np.minimum(apart / 0.045, 4.0) ** 2 * 0.5
    chance[todo] = np.exp(score[todo])
    chance[todo] /= chance[todo].sum(1, keepdims=True)
    # Each place takes the mean of its neighbors on the surface.
    tree = cKDTree(p)
    for _ in range(2):
        _, i = tree.query(p[todo], 24, workers=-1)
        chance[todo] = np.clip((chance[i].mean(1) - 0.25) * 2.0, 0, 1)
    out = np.zeros((size, size, 4), np.float32)
    out[used] = chance
    gap = ndimage.distance_transform_edt(~used, return_distances=False, return_indices=True)
    return np.clip((out[gap[0], gap[1]] - 0.3) / 0.4, 0, 1)


def shaved(v, f, skin, marks):
    """Places of the vertices without the spikes that single hairs on skin leave in a scan, and how much each one was one.
    Ears, noses and fingers, which are thin, keep their shape. So do eyes and lips, which are `marks`."""
    pairs = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    pairs = np.concatenate([pairs, pairs[:, ::-1]])
    links = sparse.coo_matrix((np.ones(len(pairs)), pairs.T), (len(v), len(v))).tocsr()
    links.data[:] = 1
    links = sparse.diags(1 / np.maximum(np.asarray(links.sum(1)).ravel(), 1)) @ links
    # How much the triangles around a place differ in direction.
    faces = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    faces /= np.maximum(np.linalg.norm(faces, axis=1, keepdims=True), 1e-12)
    mean, count = np.zeros_like(v), np.zeros(len(v))
    for k in range(3):
        np.add.at(mean, f[:, k], faces)
        np.add.at(count, f[:, k], 1)
    rough = 1 - np.linalg.norm(mean, axis=1) / np.maximum(count, 1)

    def even(p, times):
        # Taubin 1995: a step in and a slightly longer one out keep the volume.
        for _ in range(times):
            p = p + 0.5 * (links @ p - p)
            p = p - 0.53 * (links @ p - p)
        return p

    flat = even(v, 25)
    n = normals(flat, f)
    _, _, thick = cast(rays(flat, f), flat - n * 1e-3, -n)
    thick = np.clip((np.where(np.isfinite(thick), thick, 1.0) - 0.02) / 0.015, 0, 1)
    fixed = np.maximum(1 - skin, np.maximum(marks, 1 - thick))
    for _ in range(3):
        rough, fixed = links @ rough, np.maximum(links @ fixed, fixed)
    much = np.clip((rough - 0.03) / 0.04, 0, 1) * (1 - fixed)
    for _ in range(2):
        much = links @ much
    return v + (flat - v) * much[:, None], much


def fine_heights(color, used, scale):
    """Threads, pores and stitches, as heights in meters, out of the color: what is deep gets less light. `scale` is meters
    for each point of the picture. Edges of prints and stripes are larger steps, and count no more than threads do."""
    lum = np.log(((color.astype(np.float32) / 255.0) ** 2.2).mean(2) + 0.01)
    lum = np.where(used, lum, 0.0)
    share = np.maximum(ndimage.gaussian_filter(used.astype(np.float32), 0.0012 / scale), 1e-3)
    high = np.where(used, lum - ndimage.gaussian_filter(lum, 0.0012 / scale) / share, 0.0)
    much = np.sqrt(ndimage.gaussian_filter(high * high, 0.01 / scale)) + 0.03
    return np.tanh(high / (2.0 * much)) * 2.0 * much * 0.0004


def relief(v, f, vt, ft, fine_v, fine_f, color, shaved_, size=4096, reach=0.006):
    """How much the surface leans, and which way, between the vertices of a scan's coarse mesh: the shape of its fine mesh,
    except where that was shaved, and threads out of its color. Gray is a surface that does not lean."""
    t, w = unfold(vt, ft, size)
    used = t >= 0
    t, w = t[used], w[used]
    n = normals(v, f)
    corners, back = np.unique(np.stack([f.ravel(), ft.ravel()], 1), axis=0, return_inverse=True)
    tris = back.ravel().reshape(-1, 3)
    flipped = np.stack([vt[corners[:, 1], 0], 1 - vt[corners[:, 1], 1]], 1)
    along = tangents(v[corners[:, 0]], n[corners[:, 0]], flipped, tris)
    mix = lambda a: np.einsum("nk,nkc->nc", w, a[tris[t]])
    p, z = mix(v[corners[:, 0]]), mix(n[corners[:, 0]])
    z /= np.maximum(np.linalg.norm(z, axis=1, keepdims=True), 1e-9)
    x, side = mix(along[:, :3]), np.where(along[tris[t[:]], 3].mean(1) < 0, -1.0, 1.0)[:, None]
    x -= z * np.sum(x * z, 1, keepdims=True)
    x /= np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
    y = np.cross(z, x) * side
    hit, h, far = cast(rays(fine_v, fine_f), p + z * reach, -z)
    m = np.einsum("nk,nkc->nc", h, normals(fine_v, fine_f)[fine_f[np.maximum(hit, 0)]])
    # Where the fine mesh is too far away, or is another part of the body, the coarse one stays as it is.
    good = (hit >= 0) & (far < 2 * reach) & (np.sum(m * z, 1) > 0.2)
    m = np.where(good[:, None], m, z)
    s = np.stack([np.sum(m * x, 1), np.sum(m * y, 1), np.sum(m * z, 1)], 1)
    slope = np.zeros((size, size, 2), np.float32)
    slope[used] = s[:, :2] / np.maximum(s[:, 2:], 0.2) * (1 - np.einsum("nk,nk->n", w, shaved_[f[t]]))[:, None]
    gap = ndimage.distance_transform_edt(~used, return_distances=False, return_indices=True)
    slope = slope[gap[0], gap[1]]
    area = np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1).sum() / 2
    scale = np.sqrt(area / used.sum())
    fine = fine_heights(np.asarray(Image.fromarray(color).resize((size, size), Image.LANCZOS)), used, scale)
    slope[..., 0] -= ndimage.sobel(fine, 1) / 8 / scale
    slope[..., 1] += ndimage.sobel(fine, 0) / 8 / scale
    lean = np.zeros((size, size, 3), np.float32)
    lean[used] = x * slope[used][:, :1] + y * slope[used][:, 1:]
    lean = lean[gap[0], gap[1]] @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], np.float32)
    return Image.fromarray((np.clip(lean * 0.5 + 0.5, 0, 1) * 255 + 0.5).astype(np.uint8))


# Points of MediaPipe's face mesh around the eyes and the lips.
EYES = ((33, 160, 158, 133, 153, 144), (362, 385, 387, 263, 373, 380))
LIPS = ((61, 39, 0, 269, 291, 405, 17, 181),)


def features(v, f, vt, ft, color, places, ways, used, cache):
    """Where the eyes and the lips are, from 0 to 1. Someone whose face the network does not find has none."""
    path = pathlib.Path(cache) / "face_landmarker.task"
    if not path.exists():
        with urllib.request.urlopen(FACES, timeout=300) as r:
            path.write_bytes(r.read())
    finder = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(path)), num_faces=1, min_face_detection_confidence=0.3))
    scene, p, m = rays(v, f), places[used], ways[used]
    out = np.zeros((2, len(p)), np.float32)
    votes_ = np.full(len(p), 1e-3, np.float32)
    # The head's views come after those of the whole body and of its upper half.
    for view in views(v)[36:72]:
        found = finder.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(view.draw(scene, color, vt, ft)))).face_landmarks
        if not found:
            continue
        marks = np.array([(k.x, k.y) for k in found[0]]) * SEEN
        shapes = []
        for rings in (EYES, LIPS):
            img = Image.new("L", (SEEN * 4, SEEN * 4), 0)
            for ring in rings:
                ImageDraw.Draw(img).polygon([tuple(marks[k] * 4) for k in ring], fill=255)
            shapes.append(np.asarray(img.resize((SEEN, SEEN), Image.BOX)).astype(np.float32) / 255)
        at, z = view.place(p)
        toward = view.eye - p
        far = np.linalg.norm(toward, axis=1)
        facing = np.sum(toward * m, 1) / far
        i = np.flatnonzero((facing > 0.3) & (np.abs(at - SEEN / 2) < SEEN / 2 - 1).all(1) & (p[:, 2] > p[:, 2].max() - 0.3))
        i = i[~scene.test_occlusions(o3d.core.Tensor(np.concatenate([p[i] + m[i] * 2e-3, toward[i] / far[i, None]], 1).astype(np.float32))).numpy()]
        x, y = at[i].T
        for k, shape in enumerate(shapes):
            out[k, i] += ndimage.map_coordinates(shape, [y - 0.5, x - 0.5], order=1) * facing[i] ** 2
        votes_[i] += facing[i] ** 2
    maps = np.zeros((*used.shape, 2), np.float32)
    maps[used] = np.clip((out / votes_).T * 2 - 0.5, 0, 1)
    return maps


def gloss(mask, features, places, used, color, coat=0.0):
    """The shine and the skin of `person_roughness` in shaders/core/scene.h. `coat` is the shine of a coat of nylon or wax."""
    skin, hair, leather = np.moveaxis(mask[..., :3], 2, 0)
    z = np.where(used, places[..., 2], 0) / places[used][:, 2].max()
    chest = np.clip((z - 0.45) / 0.02, 0, 1) * np.clip((0.86 - z) / 0.02, 0, 1)
    shine = 0.03 + (coat - 0.03) * chest if coat else np.full(z.shape, 0.03, np.float32)
    shine = shine * (1 - hair - leather) + 0.2 * hair + 0.22 * leather
    # Skin that bulges out is brighter than what is around it, and oilier.
    lum = ((color.astype(np.float32) / 255.0) ** 2.2).mean(2)
    soft = lambda s: ndimage.gaussian_filter(np.where(used, lum, 0), s) / np.maximum(ndimage.gaussian_filter(used.astype(np.float32), s), 1e-3)
    face = np.clip((z - 0.86) / 0.01, 0, 1)
    oil = np.clip(0.30 + 0.12 * face + 0.5 * np.log(np.maximum(soft(4), 1e-3) / np.maximum(soft(40), 1e-3)), 0.15, 0.6)
    oil += (0.6 - oil) * features[..., 1]
    oil += (1.0 - oil) * features[..., 0]
    shine = shine * (1 - skin) + oil * skin
    gap = ndimage.distance_transform_edt(~used, return_distances=False, return_indices=True)
    out = np.dstack([shine[gap[0], gap[1]], skin, shine[gap[0], gap[1]]])
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))


# How the color of skin, hair, leather and cloth falls with the share of the room that a place is open to, as a power for
# red, green and blue. Light that goes from skin to skin gets redder. Fitted to the scans.
PAINTED = np.array([[0.5, 0.62, 0.65], [0.2, 0.2, 0.2], [0.7, 0.7, 0.7], [0.75, 0.75, 0.75]], np.float32)


def painted_light(v, f, vt, ft, mask, small, count=128):
    """How much of the room's light each point got, as a share for each color. `small` is the color in the size of `mask`."""
    size = len(mask)
    n, scene, rng = normals(v, f), rays(v, f), np.random.default_rng(0)
    way = rng.normal(size=(count, 3))
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    open_ = np.zeros(len(v))
    for d in way:
        to = n + d * 0.999
        to /= np.linalg.norm(to, axis=1, keepdims=True)
        open_ += 1 - scene.test_occlusions(o3d.core.Tensor(np.concatenate([v + n * 1.5e-3, to], 1).astype(np.float32)), 0.0, 1.5).numpy()
    # Deep inside folds the scan is a guess, and so is this.
    open_ = np.clip(open_ / count, 0.2, 1.0)
    # Taking the shade away makes nothing brighter than the same kind of surface is where it lies open next to it.
    corner = np.zeros((len(v), 2), int)
    corner[f.ravel()] = np.clip(np.stack([(1 - vt[ft.ravel(), 1]) * size, vt[ft.ravel(), 0] * size], 1).astype(int), 0, size - 1)
    kinds = np.concatenate([mask, np.clip(1 - mask.sum(2, keepdims=True), 0, 1)], 2)
    kind = kinds[corner[:, 0], corner[:, 1]].argmax(1)
    lum = ndimage.gaussian_filter(np.log(((small.astype(np.float32) / 255.0) ** 2.2).mean(2) + 0.004), 1.5)[corner[:, 0], corner[:, 1]]
    dark = -np.log(open_)
    most = np.zeros(len(v))
    for k in range(4):
        mine, light = np.flatnonzero(kind == k), np.flatnonzero((kind == k) & (open_ > 0.85))
        if len(light) > 50:
            _, i = cKDTree(v[light]).query(v[mine], 24, workers=-1)
            most[mine] = np.maximum(lum[light][i].mean(1) - lum[mine], 0)
    shade = np.minimum(dark * PAINTED[kind].mean(1), most)
    _, i = cKDTree(v).query(v, 16, workers=-1)
    shade = shade[i].mean(1)
    t, w = unfold(vt, ft, size)
    used = t >= 0
    share = np.zeros((size, size), np.float32)
    share[used] = np.einsum("nk,nk->n", w[used], shade[f[t[used]]])
    gap = ndimage.distance_transform_edt(~used, return_distances=False, return_indices=True)
    power = kinds @ (PAINTED / PAINTED.mean(1, keepdims=True))
    out = np.exp(-share[gap[0], gap[1]][..., None] * power)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))


def fine_file(name):
    """The scan with a million triangles, as it was downloaded."""
    path = scans.CACHE / f"{name}_fine.zip"
    if not path.exists():
        with urllib.request.urlopen(f"{scans.SOURCE}{name.split('-')[0]}/{name}/scans/{name}-Scan-LOD0.zip", timeout=900) as r:
            put(path, r.read())
    return path


def fine_mesh(name):
    with zipfile.ZipFile(fine_file(name)) as z:
        lines = z.read(f"{name}_LOD0.obj").decode().splitlines()
    v = np.array([x.split()[1:4] for x in lines if x.startswith("v ")], float)
    f = np.array([[c.split("/")[0] for c in x.split()[1:]] for x in lines if x.startswith("f ")], np.int64) - 1
    return v, f


def at_corners(picture, f, vt, ft, count):
    """What a picture shows at each of the vertices."""
    size = len(picture)
    out = np.zeros((count, *picture.shape[2:]), np.float32)
    at = np.clip(np.stack([(1 - vt[ft.ravel(), 1]) * size, vt[ft.ravel(), 0] * size], 1).astype(int), 0, size - 1)
    out[f.ravel()] = picture[at[:, 0], at[:, 1]]
    return out


def make(name):
    s = scans.prepared(name, False)
    # The scanner's axes have z up, and its pictures begin at the bottom.
    v, vt = np.stack([s.pos[:, 0], -s.pos[:, 2], s.pos[:, 1]], 1), np.stack([s.uv[:, 0], 1 - s.uv[:, 1]], 1)
    f, ft, color = s.tris, s.corners, np.asarray(s.picture.convert("RGB"))
    TO.mkdir(parents=True, exist_ok=True)
    found = votes(v, f, vt, ft, color, network(TO))
    chance, places, ways, used = found
    size = len(used)
    small = np.asarray(Image.fromarray(color).resize((size, size), Image.BOX))
    mask = masks(found, color)[..., :3]
    Image.fromarray((mask * 255 + 0.5).astype(np.uint8)).save(TO / f"{name}_mask.png")
    marks = features(v, f, vt, ft, color, places, ways, used, TO)
    gloss(mask, marks, places, used, small, COATS.get(name, 0.0)).save(TO / f"{name}_gloss.png")
    v, spikes = shaved(v, f, at_corners(mask[..., 0], f, vt, ft, len(v)), at_corners(ndimage.maximum_filter(marks.max(2), 25), f, vt, ft, len(v)))
    np.save(TO / f"{name}_shape.npy", np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype(np.float32))
    painted_light(v, f, vt, ft, mask, small).save(TO / f"{name}_light.png")
    if name in NEAR:
        relief(v, f, vt, ft, *fine_mesh(name), color, spikes).save(TO / f"{name}_relief.png")
    print(f"{name}: skin {mask[..., 0].mean():.2f}, hair {mask[..., 1].mean():.2f}, leather {mask[..., 2].mean():.2f}", flush=True)


def main():
    for name in sys.argv[1:] or sorted({*scans.PEOPLE, *json.loads(JOINTS.read_text())}):
        make(name)


if __name__ == "__main__":
    main()
