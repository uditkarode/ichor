"""Writes textures and glTF files in the form that `ichor.scene` reads. The tools that convert assets share it."""
import io
import json
import os
import struct
import threading

import etcpak
import numpy as np
from PIL import Image

KINDS = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}
SIZES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load_gltf(path):
    """A glTF file, the bytes of its first buffer, and a function that reads one of its accessors."""
    if path.suffix == ".glb":
        # The JSON and BIN chunks that save_glb writes, each with an eight-byte header.
        raw = path.read_bytes()
        size = struct.unpack_from("<I", raw, 12)[0]
        g = json.loads(raw[20:20 + size])
        data = memoryview(raw)[28 + size:]
    else:
        g = json.loads(path.read_text())
        data = path.with_suffix(".bin").read_bytes()

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        n = SIZES[a["type"]]
        return np.frombuffer(data, KINDS[a["componentType"]], a["count"] * n, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, n)

    return g, data, read


def picture(path):
    """A DDS file as a picture. Pillow reads BC3 with sRGB colors only under the name of the plain kind."""
    raw = bytearray(path.read_bytes())
    if raw[84:88] == b"DX10" and raw[128] == 78:
        raw[128] = 77
    return Image.open(io.BytesIO(bytes(raw)))


def put(path, data):
    """Writes a file that gets its name once it is complete, so that a stop in the middle leaves none that looks whole."""
    # Several processes can write the same file at once.
    part = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.part")
    part.write_bytes(data)
    part.replace(path)


def every(a, step):
    """Each `step`th pixel of a picture that repeats on all sides, without what is too fine for so few: means over squares keep some of it, and threads
    then beat with the pixels, which shows as stripes from afar."""
    f = np.fft.fft2(a, axes=(0, 1))
    for axis in (0, 1):
        x = np.fft.fftfreq(a.shape[axis])
        t = np.clip((np.abs(x) * step - 0.3) / 0.25, 0, 1)
        # The middle of a new pixel is that of the ones that it stands for.
        keep = (1 - t * t * (3 - 2 * t)) * np.exp(1j * np.pi * x * (step - 1))
        f = f * keep.reshape((-1, 1, 1) if axis == 0 else (1, -1, 1))
    return np.fft.ifft2(f, axes=(0, 1)).real[::step, ::step].astype(np.float32)


def to_dds(img, path, kind, srgb, repeats=False):
    """`kind` is bc7 for solid colors, bc3 for colors with alpha, or bc5 for two channels. `repeats` is for pictures of threads, whose opposite sides fit."""
    levels, a = [], np.asarray(img.convert("RGBA")).astype(np.float32) / 255.0
    whole = a
    w0, h0 = img.size
    while True:
        h, w = a.shape[:2]
        pad = np.pad(a, ((0, -h % 4), (0, -w % 4), (0, 0)), mode="edge")
        raw = (np.clip(pad, 0, 1) * 255.0 + 0.5).astype(np.uint8)
        size = (raw.tobytes(), pad.shape[1], pad.shape[0])
        levels.append({"bc3": etcpak.compress_bc3, "bc5": etcpak.compress_bc5}[kind](*size) if kind != "bc7" else etcpak.compress_bc7(*size, None))
        if w == 1 and h == 1:
            break
        step = 2 ** len(levels)
        if repeats and w0 % step == 0 and h0 % step == 0:
            a = every(whole, step)
            continue
        c = a.copy()
        if srgb:
            c[..., :3] = c[..., :3] ** 2.2
        c = c[: max(h // 2 * 2, 1), : max(w // 2 * 2, 1)]
        if h > 1:
            c = (c[0::2] + c[1::2]) / 2
        if w > 1:
            c = (c[:, 0::2] + c[:, 1::2]) / 2
        if srgb:
            c[..., :3] = c[..., :3] ** (1 / 2.2)
        a = c
    dxgi = {"bc3": 77, "bc5": 83, "bc7": 98}[kind] + (1 if srgb else 0)
    head = struct.pack("<4s7I44x", b"DDS ", 124, 0xA1007, h0, w0, len(levels[0]), 0, len(levels))
    head += struct.pack("<2I4s5I", 32, 4, b"DX10", 0, 0, 0, 0, 0) + struct.pack("<5I", 0x401008, 0, 0, 0, 0)
    put(path, head + struct.pack("<5I", dxgi, 3, 0, 1, 0) + b"".join(levels))


def tangents(pos, nor, uv, tris):
    """As glTF wants them: the bitangent, `cross(normal, tangent) * w`, points to the top of the picture, as green does."""
    e1, e2 = pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]]
    d1, d2 = uv[tris[:, 1]] - uv[tris[:, 0]], uv[tris[:, 2]] - uv[tris[:, 0]]
    r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    r = np.where(np.abs(r) < 1e-12, 1e-12, r)
    t = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / r[:, None]
    b = (e2 * d1[:, :1] - e1 * d2[:, :1]) / r[:, None]
    st, sb = np.zeros_like(pos), np.zeros_like(pos)
    for k in range(3):
        np.add.at(st, tris[:, k], t)
        np.add.at(sb, tris[:, k], b)
    st -= nor * np.sum(st * nor, 1, keepdims=True)
    length = np.linalg.norm(st, axis=1, keepdims=True)
    st = np.where(length > 1e-9, st / np.maximum(length, 1e-9), np.cross(nor, [0.0, 0.0, 1.0]))
    side = np.where(np.sum(np.cross(nor, st) * sb, 1) > 0, -1.0, 1.0)
    return np.concatenate([st, side[:, None]], 1)


def smoothen(v, tris):
    """One step of Boubekeur and Alexa 2008, "Phong Tessellation": four triangles for each, bent towards the normals. `v` has
    positions, normals, texture coordinates and the weights of bones."""
    pos, nor, uv, w = v
    # Copies of a vertex along a seam have to move together.
    _, same = np.unique(np.round(pos, 6), axis=0, return_inverse=True)
    same = same.ravel()
    smooth = np.zeros((same.max() + 1, 3))
    np.add.at(smooth, same, nor)
    smooth /= np.maximum(np.linalg.norm(smooth, axis=1, keepdims=True), 1e-9)
    ns = smooth[same]
    edges, back = np.unique(np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1), axis=0, return_inverse=True)
    a, b = edges[:, 0], edges[:, 1]
    mid = (pos[a] + pos[b]) / 2
    pa = mid - ns[a] * np.sum((mid - pos[a]) * ns[a], 1, keepdims=True)
    pb = mid - ns[b] * np.sum((mid - pos[b]) * ns[b], 1, keepdims=True)
    # Sharp corners, as at the edge of a sleeve, stay as they are.
    bend = 0.75 * np.clip((np.sum(ns[a] * ns[b], 1, keepdims=True) - 0.2) / 0.3, 0, 1)
    mid = mid * (1 - bend) + (pa + pb) / 2 * bend
    n = nor[a] + nor[b]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    first = len(pos)
    ab, bc, ca = (back.ravel().reshape(3, -1) + first)
    i, j, k = tris.T
    out = np.concatenate([np.stack([i, ab, ca], 1), np.stack([ab, j, bc], 1), np.stack([ca, bc, k], 1), np.stack([ab, bc, ca], 1)])
    return (np.concatenate([pos, mid]), np.concatenate([nor, n]), np.concatenate([uv, (uv[a] + uv[b]) / 2]), np.concatenate([w, (w[a] + w[b]) / 2])), out


class Gltf:
    def __init__(self, tool):
        self.data = bytearray()
        self.g = {"asset": {"version": "2.0", "generator": f"ichor {tool}"}, "buffers": [], "bufferViews": [], "accessors": []}

    def add(self, a, kind, component, extra=None):
        while len(self.data) % 4:
            self.data.append(0)
        raw = a.tobytes()
        self.g["bufferViews"].append({"buffer": 0, "byteOffset": len(self.data), "byteLength": len(raw)})
        self.data += raw
        x = {"bufferView": len(self.g["bufferViews"]) - 1, "componentType": component, "count": len(a), "type": kind}
        self.g["accessors"].append(x | (extra or {}))
        return len(self.g["accessors"]) - 1

    def floats(self, a, kind, extra=None):
        return self.add(np.asarray(a, np.float32), kind, 5126, extra)

    def save(self, path):
        put(path.with_suffix(".bin"), self.data)
        self.g["buffers"] = [{"uri": path.with_suffix(".bin").name, "byteLength": len(self.data)}]
        put(path, json.dumps(self.g).encode())

    def picture(self, img, **how):
        """Puts a picture into the file itself, and returns the number of its texture. `how` is what Pillow saves it with."""
        raw = io.BytesIO()
        img.save(raw, **how)
        while len(self.data) % 4:
            self.data.append(0)
        self.g["bufferViews"].append({"buffer": 0, "byteOffset": len(self.data), "byteLength": len(raw.getvalue())})
        self.data += raw.getvalue()
        self.g.setdefault("images", []).append({"bufferView": len(self.g["bufferViews"]) - 1, "mimeType": Image.MIME[how["format"]]})
        self.g.setdefault("textures", []).append({"source": len(self.g["images"]) - 1})
        return len(self.g["textures"]) - 1

    def save_glb(self, path):
        """Writes one `.glb` file with all in it."""
        self.data += bytes(-len(self.data) % 4)
        self.g["buffers"] = [{"byteLength": len(self.data)}]
        text = json.dumps(self.g).encode()
        text += b" " * (-len(text) % 4)
        head = struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(self.data))
        put(path, head + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(self.data), b"BIN\0") + self.data)
