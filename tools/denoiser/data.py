"""Reads what the command `record` writes. `app/session.blood` and `shaders/passes/record.h` say how it is laid out."""
import os

import numpy as np
import torch

MAGIC = 0x52484349
HEAD = 8  # words before the frames
FRAME_HEAD = 16  # numbers before each frame: jitter, exposure, near, then the camera's forward, right and up
NOTE = 16  # words for a traced pixel


def layout(path):
    """Traced width and height, those of the picture, and the number of frames."""
    head = np.fromfile(path, np.uint32, HEAD)
    if len(head) < HEAD or head[0] != MAGIC:
        return None
    return tuple(int(v) for v in head[1:6])


def frame_words(w, h, wide, high):
    return FRAME_HEAD + w * h * NOTE + wide * high


def is_whole(path):
    """Whether a recording was written to its end."""
    size = layout(path)
    return size is not None and os.path.getsize(path) == 4 * (HEAD + size[4] * frame_words(*size[:4]))


def read(path):
    """Numbers of the frames, words of the traced pixels, words of the exact pictures, and the layout."""
    w, h, wide, high, n = size = layout(path)
    words = np.fromfile(path, np.int32, offset=HEAD * 4).reshape(n, frame_words(w, h, wide, high))
    cut = FRAME_HEAD + w * h * NOTE
    heads = torch.from_numpy(words[:, :FRAME_HEAD].copy()).view(torch.float32)
    return heads, torch.from_numpy(words[:, FRAME_HEAD:cut].reshape(n, h, w, NOTE)), torch.from_numpy(words[:, cut:].reshape(n, high, wide)), size


def halves(words):
    """Two half floats from each word, along the last dimension."""
    return words.contiguous().unsqueeze(-1).view(torch.int16).view(torch.float16).float().flatten(-2)


def color(words):
    parts = torch.stack([(words >> shift) & 255 for shift in (0, 8, 16)], -1).float() / 255
    return parts * parts


def direction(words):
    """Unfolds an octahedron."""
    v = words.contiguous().unsqueeze(-1).view(torch.int16).float() / 32767
    x, y = v[..., 0].clamp(-1, 1), v[..., 1].clamp(-1, 1)
    z = 1 - x.abs() - y.abs()
    fold = (-z).clamp(min=0)
    x = x + torch.where(x >= 0, -fold, fold)
    y = y + torch.where(y >= 0, -fold, fold)
    return torch.nn.functional.normalize(torch.stack([x, y, z], -1), dim=-1)


def decode_input(words):
    """What the denoiser gets, from words (..., 16), as a picture for each name with its channels last."""
    h = halves(words[..., 0:8])
    moved = halves(words[..., 12:14])
    flags = words[..., 15]
    diffuse, specular = color(words[..., 8]), color(words[..., 9])
    return {
        "light": h[..., 0:3],  # paths, divided by what the surface reflects
        "seen": h[..., 3:4],  # the share of the sun that arrives
        "sun": h[..., 4:7],  # its light without shadows
        "reach": h[..., 7:8],  # how far away what is mirrored is
        "base": h[..., 8:11],  # light without noise
        "rough": h[..., 11:12],
        "fog": h[..., 12:16],
        "diffuse": diffuse,
        "specular": specular,
        "albedo": (diffuse + specular).clamp(min=0.01),
        "normal": direction(words[..., 10]),
        "depth": words[..., 11:12].contiguous().view(torch.float32),  # near / distance, 0 for the sky
        "motion": moved[..., 0:2],  # to where the pixel was in the last picture, in traced pixels
        "past": moved[..., 2:4],  # to where its surface was in the last frame
        "open": torch.stack([(flags >> i) & 1 for i in range(4)], -1).float(),  # which of the four pixels there show it
    }


def decode_exact(words):
    """Colors with one exponent for the three."""
    parts = torch.stack([(words >> shift) & 511 for shift in (0, 9, 18)], -1).float()
    return parts * torch.exp2(((words >> 27) & 31).float() - 24).unsqueeze(-1)
