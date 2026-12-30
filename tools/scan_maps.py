# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["open3d==0.20.0", "etcpak==0.9.15", "meshoptimizer==0.2.30a0", "numba", "pillow==13.0.0", "numpy", "scipy"]
# ///
"""Makes the maps that tools/scans.py needs of a scanned person. A scan is one mesh with one color texture; this makes the rest.

Run it with: uv run tools/scan_maps.py [ID ...], before tools/scans.py
What is skin, hair, or a garment and of what fabric is in tools/labels/people. For each scan this writes to assets/cache/scans/maps, in the
layout of those labels:
ID_gloss.png   red is the shine and green the skin of `person_roughness` in shaders/core/scene.h, and alpha is 0 where an eye is
ID_light.png   how much light of the scanner's room is painted into the color, to be divided out
ID_relief.png  how the surface leans between the vertices, out of the scan's finest mesh, and threads out of its color, for
               those in scans.NEAR. It is a direction in the axes of tools/scans.py, so it fits any layout.
ID_shape.npy   the places of its vertices without the spikes that hair on arms, chests and brows leaves on the skin
ID_labels.txt  the sum of the labels that these were made from, by which tools/scans.py knows when they have to be made again
"""
import re
import sys
import urllib.request
import zipfile

import numpy as np
import open3d as o3d
from PIL import Image
from scipy import ndimage, sparse
from scipy.spatial import cKDTree

import people_labels
import scans
from pack import put, tangents

TO = scans.MAPS
# How much cloth shines whose `part` is `waxed`, hair, and things and glasses. The shine of other cloth comes from its fabric.
WAXED, HAIR, THING = 0.15, 0.2, 0.22
SIZE = 2048


def shines(text):
    """How much cloth of each fabric shines, so that `person_roughness` makes it as rough as `fabric_rough` of the engine has that fabric.
    `text` is pkg/scene/fabrics.blood."""
    found = re.search(r"fn fabric_rough\(.*?match .*?\{(.*?)\}", text, re.S)
    said = {name: float(rough) for names, rough in re.findall(r'((?:"\w+"(?: \| )?)+|_) => ([\d.]+)', found[1] if found else "") for name in re.findall(r"\w+", names)}
    if "_" not in said or said.keys() - {"_", *people_labels.FABRICS}:
        raise people_labels.Refused("pkg/scene/fabrics.blood: `fabric_rough` does not say how rough each fabric is, in a way that tools/scan_maps.py can read: names of fabrics => a number, and _ => a number for all others")
    return {f: (0.95 - said.get(f, said["_"])) / 2 for f in people_labels.FABRICS}


SHINE = shines((scans.ROOT / "pkg/scene/fabrics.blood").read_text())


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


def masks(labels):
    """How much of each pixel is skin, hair, leather or cloth. Things and glasses count as leather, since they are as smooth."""
    skin, hair = (labels.share(SIZE, 1.0, **{"is": x}) for x in (people_labels.BARE, "hair"))
    smooth = labels.share(SIZE, 1.0, fabric="leather") + labels.share(SIZE, 1.0, **{"is": ("thing", "glasses")})
    return np.dstack([skin, hair, smooth, np.clip(1 - skin - hair - smooth, 0, 1)])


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


def shine_of(x):
    """The shine of a label that is no skin."""
    if x["is"] == "cloth":
        return WAXED if x.get("part") == "waxed" else SHINE[x["fabric"]]
    return {"hair": HAIR, "thing": THING, "glasses": THING}.get(x["is"], 0.0)


def gloss(labels, face, used, color):
    """The shine and the skin of `person_roughness` in shaders/core/scene.h, and where eyes are not. `face` is how much is head."""
    share = lambda **x: labels.share(SIZE, 1.0, **x)
    even = Image.fromarray(np.array([shine_of(x) for x in labels.kinds], np.float32)[labels.at])
    shine, skin, eyes = ndimage.gaussian_filter(np.asarray(even.resize((SIZE, SIZE), Image.BOX)), 1.0), share(**{"is": people_labels.BARE}), share(**{"is": "eyes"})
    # Skin that bulges out is brighter than what is around it, and oilier.
    lum = ((color.astype(np.float32) / 255.0) ** 2.2).mean(2)
    soft = lambda s: ndimage.gaussian_filter(np.where(used, lum, 0), s) / np.maximum(ndimage.gaussian_filter(used.astype(np.float32), s), 1e-3)
    oil = np.clip(0.30 + 0.12 * face + 0.5 * np.log(np.maximum(soft(4), 1e-3) / np.maximum(soft(40), 1e-3)), 0.15, 0.6)
    oil += (0.6 - oil) * share(part="lips")
    oil += (1.0 - oil) * eyes
    gap = ndimage.distance_transform_edt(~used, return_distances=False, return_indices=True)
    out = np.dstack([(shine + oil * skin)[gap[0], gap[1]], skin, np.zeros_like(skin), 1 - eyes])
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))


# How the color of skin, hair, leather and cloth falls with the share of the room that a place is open to, as a power for
# red, green and blue. Light that goes from skin to skin gets redder. Fitted to the scans.
PAINTED = np.array([[0.5, 0.62, 0.65], [0.2, 0.2, 0.2], [0.7, 0.7, 0.7], [0.75, 0.75, 0.75]], np.float32)


def painted_light(v, f, vt, ft, mask, small, count=128):
    """How much of the room's light each point got, as a share for each color. `mask` is what `masks` gives, and `small` the color in its size."""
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
    kind = mask[corner[:, 0], corner[:, 1]].argmax(1)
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
    power = mask @ (PAINTED / PAINTED.mean(1, keepdims=True))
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
    f, ft, color = s.tris, s.corners, np.asarray(s.picture)
    TO.mkdir(parents=True, exist_ok=True)
    used = unfold(vt, ft, SIZE)[0] >= 0
    small, mask = np.asarray(s.picture.resize((SIZE, SIZE), Image.BOX)), masks(s.labels)
    face = s.who.labels(s.who.material("scan")["bones"], people_labels.check_bone).share(SIZE, 8.0, bone="head")
    gloss(s.labels, face, used, small).save(TO / f"{name}_gloss.png")
    # Eyes and lips keep their shape.
    marks = ndimage.maximum_filter(s.labels.share(SIZE, 1.0, **{"is": "eyes"}) + s.labels.share(SIZE, 1.0, part="lips"), 25)
    v, spikes = shaved(v, f, at_corners(mask[..., 0], f, vt, ft, len(v)), at_corners(marks, f, vt, ft, len(v)))
    np.save(TO / f"{name}_shape.npy", np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1).astype(np.float32))
    painted_light(v, f, vt, ft, mask, small).save(TO / f"{name}_light.png")
    if name in scans.NEAR:
        relief(v, f, vt, ft, *fine_mesh(name), color, spikes).save(TO / f"{name}_relief.png")
    (TO / f"{name}_labels.txt").write_text(scans.sum_of_labels(name))
    print(f"{name}: " + ", ".join(f"{k} {m:.2f}" for k, m in zip(("skin", "hair", "smooth", "cloth"), mask[used].mean(0))), flush=True)


def main():
    for name in sys.argv[1:] or people_labels.those_with("figures"):
        make(name)


if __name__ == "__main__":
    main()
