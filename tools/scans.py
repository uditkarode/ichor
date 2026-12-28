# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["etcpak==0.9.15", "meshoptimizer==0.2.30a0", "pillow", "numpy", "scipy"]
# ///
"""Makes people in assets/scans out of HSRD-100, photogrammetry scans of people in their clothes by Digital Reality Lab (CC BY 4.0).

Run it with: uv run tools/scans.py [ID ...]
Each scan becomes assets/scans/ID/ID.gltf in meters, with its feet on the ground and its front towards -z.
Downloads go to assets/cache/scans. Maps that tools/scan_maps.py puts into assets/cache/scans/maps before make skin and
cloth look better. ID/mask.png is green where hair is, for tools/hair.py.
"""
import concurrent.futures as futures
import io
import pathlib
import sys
import urllib.request
import zipfile

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage, sparse
from scipy.sparse.csgraph import connected_components, dijkstra

import hair
import props
from pack import Gltf, put, tangents, to_dds

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "assets/cache/scans"
MAPS = CACHE / "maps"
OUT = ROOT / "assets/scans"
SOURCE = "https://huggingface.co/datasets/digitalrealitylab/HSRD-100/resolve/30afa4d7d40a2096bd9394c1d62a27002928a381/data/"
Image.MAX_IMAGE_PIXELS = None

WIDE = 4096
TRIANGLES = 60000
PEOPLE = """HSR0015-Body-009 HSR0027-Body-025 HSR0028-Body-010 HSR0040-Body-012 HSR0081-Body-004 HSR0102-Body-019 HSR0112-Body-062
HSR0161-Body-015""".split()


class Scan:
    """`pos` and `color` belong to vertices, `uv` to corners in the picture, whose origin is at the top left."""

    def __init__(self, pos, color, uv, tris, corners, picture):
        self.pos, self.color, self.uv, self.tris, self.corners, self.picture = pos, color, uv, tris, corners, picture


def read(name):
    path = CACHE / f"{name}.zip"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"{SOURCE}{name.split('-')[0]}/{name}/scans/{name}-Scan-LOD1.zip"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"}), timeout=600) as r:
            put(path, r.read())
    with zipfile.ZipFile(path) as z:
        lines = z.read(f"{name}_LOD1.obj").decode().splitlines()
        picture = Image.open(io.BytesIO(z.read(f"{name}_LOD1_u0_v0_diffuse.png"))).convert("RGB")
    v = np.array([x.split()[1:7] for x in lines if x.startswith("v ")], float)
    uv = np.array([x.split()[1:3] for x in lines if x.startswith("vt ")], float)
    f = np.array([x[2:].replace("/", " ").split() for x in lines if x.startswith("f ")], np.int64) - 1
    pos = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)
    return Scan(pos, v[:, 3:], np.stack([uv[:, 0], 1 - uv[:, 1]], 1), f[:, [0, 2, 4]], f[:, [1, 3, 5]], picture)


def drawn(uv, corners, size, faces):
    """Which face covers each pixel of a picture, or -1. Later ones cover earlier ones."""
    img = Image.new("I", (size, size), -1)
    pen = ImageDraw.Draw(img)
    p = uv[corners] * size
    for t in faces:
        pen.polygon([tuple(c) for c in p[t]], fill=int(t))
    return np.asarray(img)


def without_floor(s):
    """Takes away the scraps of the scanner's floor around the shoes."""
    fine = 0.002
    lo = s.pos[:, [0, 2]].min(0) - 0.02
    wide = np.ceil((s.pos[:, [0, 2]].max(0) + 0.02 - lo) / fine).astype(int)
    shoes = np.zeros(wide, bool)
    mid = s.pos[s.tris].mean(1)
    at = ((mid[:, [0, 2]] - lo) / fine).astype(int)
    of_shoe = (mid[:, 1] > 0.02) & (mid[:, 1] < 0.07)
    shoes[at[of_shoe, 0], at[of_shoe, 1]] = True
    shoes = ndimage.binary_erosion(ndimage.binary_fill_holes(ndimage.binary_closing(shoes, iterations=6)), iterations=1)
    keep = (s.pos[s.tris][:, :, 1].max(1) > 0.02) | shoes[at[:, 0], at[:, 1]]
    s.tris, s.corners = s.tris[keep], s.corners[keep]
    # Small pieces that this cut off go as well.
    n = len(s.pos)
    pairs = np.concatenate([s.tris[:, [0, 1]], s.tris[:, [1, 2]]])
    _, piece = connected_components(sparse.coo_matrix((np.ones(len(pairs)), pairs.T), (n, n)), False)
    of_face = piece[s.tris[:, 0]]
    keep = np.bincount(of_face)[of_face] > 300
    s.tris, s.corners = s.tris[keep], s.corners[keep]


def repaired(s):
    """Some of the pictures use one place for two parts of the body, and show only one of them there. One part of each two
    moves to new rows below the picture, and whatever does not look like the colors of its vertices is painted with those."""
    size, count = s.picture.width, len(s.tris)
    mid, center = s.pos[s.tris].mean(1), np.clip((s.uv[s.corners].mean(1) * size).astype(int), 0, size - 1)
    clash = []
    for order in (range(count), range(count - 1, -1, -1)):
        there = drawn(s.uv, s.corners, size, order)[center[:, 1], center[:, 0]]
        other = (there >= 0) & (there != np.arange(count))
        other[other] = np.linalg.norm(mid[there[other]] - mid[other], axis=1) > 0.03
        clash.append(np.stack([np.nonzero(other)[0], there[other]], 1))
    clash = np.concatenate(clash)
    if len(clash) < 40:
        return
    shared = Image.new("L", (size, size), 0)
    pen = ImageDraw.Draw(shared)
    for t in np.unique(clash):
        pen.polygon([tuple(c) for c in s.uv[s.corners[t]] * size], fill=255)
    shared = ndimage.binary_dilation(np.asarray(shared) > 0, iterations=12)
    unsure = np.nonzero(shared[center[:, 1], center[:, 0]])[0]

    n = len(s.uv)
    pairs = np.concatenate([s.corners[:, [0, 1]], s.corners[:, [1, 2]]])
    _, chart = connected_components(sparse.coo_matrix((np.ones(len(pairs)), pairs.T), (n, n)), False)
    of_face = chart[s.corners[:, 0]]
    large = np.bincount(of_face, minlength=chart.max() + 1)
    a, b = of_face[clash[:, 0]], of_face[clash[:, 1]]
    moves = np.unique(np.where(large[a] < large[b], a, b)[a != b])
    lo = np.full((len(large), 2), 9.0)
    hi = -lo
    np.minimum.at(lo, chart, s.uv)
    np.maximum.at(hi, chart, s.uv)
    lo, hi = np.maximum(np.floor(lo * size).astype(int) - 3, 0), np.ceil(hi * size).astype(int) + 3
    x, y, row = 0, size, 0
    shift = np.zeros((len(large), 2), int)
    boxes = []
    for c in sorted(moves, key=lambda c: lo[c, 1] - hi[c, 1]):
        w, h = hi[c] - lo[c]
        if x + w > size:
            x, y, row = 0, y + row, 0
        shift[c] = [x, y] - lo[c]
        boxes.append((s.picture.crop((*lo[c], *hi[c])), (x, y)))
        x, row = x + w, max(row, h)
    tall = y + row
    whole = Image.new("RGB", (size, tall))
    whole.paste(s.picture, (0, 0))
    for box, at in boxes:
        whole.paste(box, at)
    s.uv = (s.uv * size + shift[chart]) / [size, tall]

    fresh, stencil = Image.new("RGB", whole.size), Image.new("L", whole.size, 0)
    pen, marks = ImageDraw.Draw(fresh), ImageDraw.Draw(stencil)
    corner, colors = s.uv[s.corners] * whole.size, s.color[s.tris] * 255
    for t in unsure:
        marks.polygon([tuple(v) for v in corner[t]], fill=255)
        for p, c in zip(split(corner[t]), split(colors[t])):
            pen.polygon([tuple(v) for v in p], fill=tuple(int(v) for v in c.mean(0) + 0.5))
    is_, should, where = np.asarray(whole), np.asarray(fresh), np.asarray(stencil) > 0
    soft = lambda a: ndimage.gaussian_filter(a * where.astype(np.float32), 4)
    around = np.maximum(soft(np.ones(where.shape, np.float32)), 1e-3)
    off = np.max([np.abs(soft(is_[..., k].astype(np.float32)) - soft(should[..., k].astype(np.float32))) for k in range(3)], 0) / around
    paint = ndimage.binary_dilation((off > 14) & where, iterations=4) & where
    s.picture = Image.fromarray(np.where(paint[..., None], should, is_))


def split(p):
    a, b, c = p
    ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
    return np.stack([a, ab, ca]), np.stack([ab, b, bc]), np.stack([ca, bc, c]), np.stack([ab, bc, ca])


def filled(picture, uv, corners):
    """Paints between the parts of the picture with the colors at their edges, so that smaller versions show no seams."""
    img = Image.new("L", picture.size, 0)
    pen = ImageDraw.Draw(img)
    for p in uv[corners] * picture.size:
        pen.polygon([tuple(c) for c in p], fill=1)
    a, used = np.asarray(picture), np.asarray(img) > 0
    near = ndimage.distance_transform_edt(~used, return_distances=False, return_indices=True)
    return Image.fromarray(a[near[0], near[1]])


def pieces(pos, tris, reach=0.25):
    """Cuts a surface into about two hundred pieces that are nearly flat. Each has the triangles that are nearest to its middle,
    where a turn of the surface counts as a way."""
    count = len(tris)
    p = pos[tris]
    out = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    e = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), 1)
    order = np.lexsort(e.T)
    e, face = e[order], np.tile(np.arange(count), 3)[order]
    both = np.nonzero((e[1:] == e[:-1]).all(1))[0]
    a, b = face[both], face[both + 1]
    near = sparse.coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), (count, count)).tocsr() + sparse.eye(count)
    for _ in range(60):
        out = near @ out
    out, mid = props.unit(out), p.mean(1)
    way = np.linalg.norm(mid[a] - mid[b], axis=1) + 0.1 * np.linalg.norm(out[a] - out[b], axis=1) + 1e-6
    ways = sparse.coo_matrix((np.r_[way, way], (np.r_[a, b], np.r_[b, a])), (count, count)).tocsr()
    far, piece, n = np.full(count, np.inf), np.zeros(count, int), 0
    while far.max() > reach:
        from_here = dijkstra(ways, indices=int(far.argmax()), limit=min(far.max(), 9.0))
        nearer = from_here < far
        far[nearer], piece[nearer], n = from_here[nearer], n, n + 1
    return piece


def packed(sizes, wide, gap=16):
    """Places for boxes in rows, inside a square as wide as 1, and by how much the boxes have to shrink for that. The square is
    `wide` pixels across, and `gap` of those stay free between the boxes."""
    order = np.argsort(-sizes[:, 1])

    def rows(scale):
        at, x, y, row, gap_ = np.zeros_like(sizes), 0.0, 0.0, 0.0, gap / wide
        for i in order:
            w, h = sizes[i] * scale + gap_
            if x + w > 1:
                x, y, row = 0.0, y + row, 0.0
            at[i] = x + gap_ / 2, y + gap_ / 2
            x, row = x + w, max(row, h)
        return at, y + row

    lo, hi = 0.0, (1 - gap / wide) / sizes.max()
    for _ in range(30):
        middle = (lo + hi) / 2
        lo, hi = (middle, hi) if rows(middle)[1] <= 1 else (lo, middle)
    return rows(lo)[0], lo


class Layout:
    """The scans come with thousands of tiny parts in their pictures, and those mix in the small versions of a picture. This
    lays a surface out in few large parts, in a square picture that is `wide` across. `uv` belongs to `corners`. For the pixels
    in use, whose rows and columns are `at`, it has the triangle in `ids` and the weights of its corners in `share`."""

    def __init__(self, pos, tris, wide):
        piece, p = pieces(pos, tris), pos[tris]
        out = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        # A brim or a hem folds back under itself. Its lower side gets a piece of its own.
        for _ in range(2):
            axis = np.stack([np.bincount(piece, out[:, k]) for k in range(3)], 1)
            piece = np.unique(piece * 2 + (np.sum(out * axis[piece], 1) < 0), return_inverse=True)[1]
        high, turned = np.zeros(len(p)), np.zeros(len(p), bool)
        key, corners = np.unique(np.stack([np.repeat(piece, 3), tris.ravel()], 1), axis=0, return_inverse=True)
        corners, flat, sizes = corners.reshape(-1, 3), np.zeros((len(key), 2)), np.zeros((piece.max() + 1, 2))
        for i in range(len(sizes)):
            mine, of = key[:, 0] == i, piece == i
            axis = props.unit(out[of].sum(0))
            high[of], turned[of] = p[of].mean(1) @ axis, out[of] @ axis < 0
            q = pos[key[mine, 1]]
            q = q - q.mean(0)
            q = q - np.outer(q @ axis, axis)
            long = np.linalg.svd(q, full_matrices=False)[2][0]
            q = np.stack([q @ long, q @ np.cross(axis, long)], 1)
            flat[mine], sizes[i] = q - q.min(0), np.ptp(q, 0)
        places, self.scale = packed(sizes, wide)
        uv = flat * self.scale + places[key[:, 0]]

        # Where a piece folds over itself, the outer side wins.
        face = drawn(uv, corners, wide, np.lexsort([high, ~turned]))
        y, x = np.nonzero(face >= 0)
        ids = face[y, x]
        a, b, c = np.moveaxis(uv[corners[ids]] * wide, 1, 0)
        here, cross = np.stack([x, y], 1) + 0.5, lambda u, v: u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        whole = cross(b - a, c - a)
        whole = np.where(np.abs(whole) < 1e-6, 1e-6, whole)
        share = np.clip(np.stack([cross(b - here, c - here), cross(c - here, a - here), cross(a - here, b - here)], 1) / whole[:, None], 0, 1)
        share /= np.maximum(share.sum(1, keepdims=True), 1e-6)
        self.wide, self.uv, self.corners, self.at, self.ids, self.share = wide, uv, corners, (y, x), ids, share
        self.near = ndimage.distance_transform_edt(face < 0, return_distances=False, return_indices=True)

    def mix(self, values, tris, some=slice(None)):
        """What lies between the `values` of the corners of triangles, for `some` of the pixels in use."""
        return np.einsum("nk,nkd->nd", self.share[some], values[tris[self.ids[some]]])

    def filled(self, values):
        """A picture out of what each pixel in use has. The others take the nearest."""
        new = np.zeros((self.wide, self.wide, values.shape[1]), np.float32)
        new[self.at] = values
        return new[self.near[0], self.near[1]]


def laid_out(s):
    """Lays a scan out again. Returns a function that brings pictures of the old layout into the new one."""
    new = Layout(s.pos, s.tris, WIDE)
    old = new.mix(s.uv, s.corners)

    def carried(picture, first=None, colors=None):
        """Triangles from the number `first` on get `colors` of vertices instead of what the picture has."""
        a = np.asarray(picture).astype(np.float32)
        spot = (old * [a.shape[1], a.shape[0]] - 0.5).T[::-1]
        out = np.stack([ndimage.map_coordinates(a[..., k], spot, order=1, mode="nearest") for k in range(a.shape[2])], 1)
        if colors is not None:
            fresh = new.ids >= first
            out[fresh] = new.mix(colors, s.tris, fresh)
        return Image.fromarray((new.filled(out) + 0.5).astype(np.uint8))

    s.uv, s.corners = new.uv, new.corners
    return carried


def skin(picture):
    """How much each pixel looks like skin by its hue."""
    c = ndimage.gaussian_filter(props.linear(picture), (2, 2, 0))
    r, g, b = np.moveaxis(c / (c.sum(2, keepdims=True) + 1e-4), 2, 0)
    like = np.clip(1.5 - np.hypot((r - 0.50) / 0.07, (g - 0.29) / 0.035), 0, 1) * (c.mean(2) > 0.02)
    return ndimage.median_filter(like, 9)


def prepared(name, shaped=True):
    """The scan with a picture `WIDE` across that has no faults, in the shape that tools/scan_maps.py gave it, if it did."""
    s = read(name)
    if shaped and (MAPS / f"{name}_shape.npy").exists():
        s.pos = np.load(MAPS / f"{name}_shape.npy").astype(float)
    s.picture = s.picture.resize((WIDE, WIDE), Image.LANCZOS)
    without_floor(s)
    repaired(s)
    s.picture = filled(s.picture.resize((WIDE, WIDE), Image.LANCZOS), s.uv, s.corners)
    return s


def map_of(name, kind):
    """A map that tools/scan_maps.py made of a scan, or None."""
    path = MAPS / f"{name}_{kind}.png"
    return Image.open(path).convert("RGB") if path.exists() else None


def unlit(picture, light):
    """The picture without the light of the room where the scan was made. The scanner's pictures also have more contrast than
    the things in them: light skin comes out at 0.42 and black cotton at 0.015, where measured ones are at 0.35 and 0.03."""
    light = np.maximum(np.asarray(light.resize(picture.size, Image.BICUBIC)).astype(np.float32) / 255.0, 0.05)
    c = props.linear(picture) / light
    lum = np.maximum(c @ np.array([0.2126, 0.7152, 0.0722], np.float32), 0.002)
    return props.picture(c * (0.8 * lum**-0.15)[..., None], True)


def normal_map(relief, pos, tris, uv, corners):
    """The normal map, with green up, that a relief of tools/scan_maps.py is in a layout. `pos` stands as it was scanned."""
    key, back = np.unique(np.stack([tris.ravel(), corners.ravel()], 1), axis=0, return_inverse=True)
    faces, n = back.reshape(-1, 3), props.normals(pos, tris)[key[:, 0]]
    along = tangents(pos[key[:, 0]], n, uv[key[:, 1]], faces)[faces].mean(1)
    out = props.unit(n[faces].mean(1))
    x = props.unit(along[:, :3] - out * np.sum(along[:, :3] * out, 1, keepdims=True))
    y = np.cross(out, x) * np.where(along[:, 3:] < 0, -1, 1)
    face = drawn(uv, corners, relief.width, range(len(tris)))
    at = face >= 0
    lean, ids = np.asarray(relief)[at].astype(np.float32) / 127.5 - 1, face[at]
    slope = np.zeros((*face.shape, 3), np.float32)
    slope[at] = props.unit(np.stack([np.sum(lean * x[ids], 1), np.sum(lean * y[ids], 1), np.ones(len(ids))], 1))
    near = ndimage.distance_transform_edt(~at, return_distances=False, return_indices=True)
    return props.picture(slope[near[0], near[1]] * 0.5 + 0.5)


def with_darks(picture):
    """Black is too black in the pictures. Even black cloth gives back about three hundredths of the light."""
    a = props.linear(picture)
    return props.picture(a + 0.01 * (1 - a), True)


def tanned(picture, mask):
    """The picture with skin as dark and as warm as in photos of people in the evening sun. The scanner's soft light from all
    sides makes skin paler than it is, light skin more so than dark skin."""
    a, bare = props.linear(picture), np.asarray(mask.resize(picture.size, Image.BICUBIC))[..., 0].astype(np.float32) / 255
    if not (bare > 0.9).any():
        return picture
    light = np.median(a[bare > 0.9], 0) @ [0.2126, 0.7152, 0.0722]
    tone = 0.56 * (light / 0.39) ** -0.2 * np.array([1, 0.85, 0.97], np.float32)
    return props.picture(a * (1 + bare[..., None] * (tone - 1)), True)


def make(name):
    s = prepared(name)
    picture, light, gloss, mask = s.picture, *(map_of(name, kind) for kind in ("light", "gloss", "mask"))
    if light:
        picture = unlit(picture, light)
    picture = with_darks(picture)
    if mask:
        picture = tanned(picture, mask)
    if gloss is None:
        bare = skin(picture.resize((WIDE // 4, WIDE // 4), Image.LANCZOS))
        shine = np.full_like(bare, 0.1)
        gloss = props.picture(np.dstack([shine, bare, shine]))
    carried = laid_out(s)
    picture, gloss = carried(picture), carried(gloss).resize((WIDE // 2, WIDE // 2), Image.BOX)

    nor = props.normals(s.pos, s.tris)
    key, back = np.unique(np.stack([s.tris.ravel(), s.corners.ravel()], 1), axis=0, return_inverse=True)
    part = props.Part(None, s.pos[key[:, 0]], nor[key[:, 0]], s.uv[key[:, 1]], back.reshape(-1, 3))
    part = props.merged([props.Part(props.Look("body", color=picture), part.pos, part.nor, part.uv, part.tris)])[0]
    part = props.merged([props.simplified(part, TRIANGLES / len(part.tris), 0.004)])[0]

    to = OUT / name
    to.mkdir(parents=True, exist_ok=True)
    to_dds(picture, to / "color.dds", "bc7", True)
    to_dds(gloss, to / "gloss.dds", "bc5", False)
    if mask:
        carried(mask).resize((WIDE // 4, WIDE // 4), Image.BOX).save(to / "mask.png")
    files = ["color.dds", "gloss.dds"]
    look = {"name": f"{name}_body", "extras": {"layer": "body", "gloss": {"index": 1}}, "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0.0, "roughnessFactor": 0.8}}
    g = Gltf("tools/scans.py")
    g.g |= {
        "extensionsUsed": ["MSFT_texture_dds"],
        "images": [{"uri": f} for f in files],
        "textures": [{"extensions": {"MSFT_texture_dds": {"source": i}}} for i in range(len(files))],
        "materials": [look],
        "nodes": [{"name": name, "mesh": 0}],
        "scenes": [{"nodes": [0]}],
        "scene": 0,
    }
    g.g["meshes"] = [{"primitives": [{
        "attributes": {
            "POSITION": g.floats(part.pos, "VEC3", {"min": part.pos.min(0).tolist(), "max": part.pos.max(0).tolist()}),
            "NORMAL": g.floats(part.nor, "VEC3"),
            "TANGENT": g.floats(tangents(part.pos, part.nor, part.uv, part.tris), "VEC4"),
            "TEXCOORD_0": g.floats(part.uv, "VEC2"),
        },
        "indices": g.add(part.tris.astype(np.uint32).ravel(), "SCALAR", 5125),
        "material": 0,
    }]}]
    g.save(to / f"{name}.gltf")
    if name in hair.SCANS:
        hair.grow_scan(to / f"{name}.gltf")
    return f"{name}: {len(part.tris)} triangles, {part.pos[:, 1].max():.2f} m high, mean color {np.round(props.linear(picture).mean((0, 1)), 3)}"


def main():
    with futures.ProcessPoolExecutor(4) as pool:
        for line in pool.map(make, sys.argv[1:] or PEOPLE):
            print(line, flush=True)


if __name__ == "__main__":
    main()
