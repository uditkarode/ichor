"""Writes trained weights as `shaders/passes/learned.h` reads them.

    python export.py model.pt shaders/learned.bin

They are half floats in the order of the layers in `pkg/render/learned.blood`, in groups of four numbers.
"""
import sys

import torch
from model import FEATURES, GUIDES, HIDDEN, INPUTS, SAID, WIDTHS

TOLD = 28  # numbers for a traced pixel in the shader, which pads the inputs to whole groups

# Each part of a layer makes some of its channels and has its weights in one piece.
PARTS = {
    "fold": 4, "same0": 4, "down1": 3, "same1": 6, "down2": 4, "same2": 8, "down3": 5, "same3": 10,
    "rise2": 1, "after2": 8, "rise1": 1, "after1": 6, "rise0": 1, "after0": 4, "unfold": 14,
}


def columns(weight, bias, parts):
    """For each part its bias, then for each group in, each tap and each group out a column for each number in."""
    made, taken, high, wide = weight.shape
    n = made // parts
    out = []
    for p in range(parts):
        w = weight[p * n : p * n + n].reshape(n // 4, 4, taken // 4, 4, high * wide)
        out += [bias[p * n : p * n + n], w.permute(2, 4, 0, 3, 1).flatten()]
    return torch.cat(out)


def export(state, path):
    of = lambda name: (state[f"net.{name}.weight"].float().cpu(), state[f"net.{name}.bias"].float().cpu())
    likeness = torch.zeros(FEATURES, 12)
    likeness[:, :GUIDES] = state["net.likeness.weight"].float().cpu()[:, :, 0, 0]
    out = [likeness[o : o + 4].T.flatten() for o in range(0, FEATURES, 4)]
    for name, parts in PARTS.items():
        weight, bias = of(name)
        if name == "fold":
            # The shader folds four pixels with all their inputs one after another, PyTorch each input with its four pixels.
            folded = torch.zeros(WIDTHS[0], 4 * TOLD + HIDDEN, 1, 1)
            for pixel in range(4):
                for i in range(INPUTS):
                    folded[:, pixel * TOLD + i] = weight[:, i * 4 + pixel]
            folded[:, 4 * TOLD :] = weight[:, INPUTS * 4 :]
            weight = folded
        if name == "unfold":
            order = list(range(HIDDEN)) + [HIDDEN + i * 4 + pixel for pixel in range(4) for i in range(SAID)]
            weight, bias = weight[order], bias[order]
        out.append(columns(weight, bias, parts))
    numbers = torch.cat(out)
    print(len(numbers), "numbers, the largest", numbers.abs().max().item())
    with open(path, "wb") as f:
        f.write(numbers.half().numpy().tobytes())


if __name__ == "__main__":
    export(torch.load(sys.argv[1], map_location="cpu")["model"], sys.argv[2])
