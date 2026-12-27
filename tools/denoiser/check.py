"""Whether the shaders do the same as PyTorch.

    build/ichor do record out=out/own.bin frames=5 lead=0 samples=0 right=2 turn=10   # on a display with denoiser=learned
    python check.py model.pt out/own.bin

With `samples=0` a recording holds the pictures that the engine made of its inputs.
"""
import sys

import torch

import data
from model import Denoiser, squeeze
from train import frame

model = Denoiser()
model.load_state_dict(torch.load(sys.argv[1], map_location="cpu")["model"])
heads, inputs, pictures, (w, h, wide, _, n) = data.read(sys.argv[2])
batch = [z.unsqueeze(0) for z in (heads, inputs, pictures, torch.tensor([0, 0, w, h], dtype=torch.float32))]
state = model.start(frame(batch, 0)[0], wide // w)
for t in range(n):
    f, engine = frame(batch, t)
    exposure = f["exposure"].view(1, 1, 1, 1)
    with torch.no_grad():
        picture, state, _ = model(f, state)
    off = (squeeze(picture, exposure) - squeeze(engine, exposure)).abs().amax(1).flatten()
    print(f"frame {t}: off by {off.mean():.5f}, 99 of 100 pixels by less than {off.kthvalue(int(len(off) * 0.99))[0]:.4f}, the worst by {off.max():.3f}")
