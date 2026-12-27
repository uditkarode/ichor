# /// script
# requires-python = ">=3.12"
# dependencies = ["torch", "numpy"]
# ///
"""Trains the network that steers the denoiser, with recordings of the engine's own scenes.

    python record.py DIR 40 1                     # recordings, on a graphics card with ray tracing
    python train.py DIR[,DIR...] model.pt 100     # minutes, on any card with CUDA
    python export.py model.pt shaders/learned.bin
    python check.py model.pt record.bin           # whether the shaders do the same as PyTorch

A model to go on from can follow the minutes. All recordings are held in memory. Each folder is used as often as the others,
however many recordings it has, or as often as a number says that follows it: `DIR*3`. A few recordings of each are kept out of the
training to measure it with.
"""
import argparse
import glob
import math
import queue
import random
import threading
import time

import numpy as np
import torch
import torch.nn.functional as fn

import data
from model import Denoiser, luminance, squeeze

WARM_UP = 300  # steps
WIDE = 8, 32  # pixels of the areas whose brightness should be right


class Recordings:
    def __init__(self, folders, frames, size):
        self.held, self.used, often = [], [], []
        for part in folders.split(","):
            folder, _, times = part.partition("*")
            often.append(float(times or 1))
            files = sorted(f for f in glob.glob(folder + "/*.bin") if data.is_whole(f))
            self.held += [data.read(f) for f in files[::20][:8]]
            self.used.append([data.read(f) for i, f in enumerate(files) if i % 20 or i >= 160])
        self.often = np.array(often) / sum(often)
        self.frames, self.size, self.random = frames, size, np.random.default_rng()

    def part(self, recording, first, frames, y, x, size):
        heads, inputs, exact, (w, h, *_) = recording
        t = slice(first, first + frames)
        crop = torch.tensor([x, y, w, h], dtype=torch.float32)
        return heads[t], inputs[t, y : y + size, x : x + size], exact[t, 2 * y : 2 * (y + size), 2 * x : 2 * (x + size)], crop

    def pick(self):
        folder = self.used[self.random.choice(len(self.used), p=self.often)]
        r = folder[self.random.integers(len(folder))]
        w, h, _, _, n = r[3]
        # Corners are even, since the network folds pixels in twos.
        y, x = (2 * self.random.integers(0, (side - self.size) // 2 + 1) for side in (h, w))
        return self.part(r, self.random.integers(0, n - self.frames + 1), self.frames, y, x, self.size)

    def feed(self, batch):
        """Batches that a thread prepares."""
        ready = queue.Queue(8)

        def work():
            while True:
                ready.put([torch.stack(z).pin_memory() for z in zip(*[self.pick() for _ in range(batch)])])

        threading.Thread(target=work, daemon=True).start()
        return ready


def frame(batch, t):
    heads, inputs, exact, crop = batch
    f = {k: v.movedim(-1, 1) for k, v in data.decode_input(inputs[:, t]).items()}
    f.update(jitter=heads[:, t, 0:2], exposure=heads[:, t, 2], near=heads[:, t, 3], axes=heads[:, t, 4:13], crop=crop)
    return f, data.decode_exact(exact[:, t]).movedim(-1, 1)


def tone(c, exposure):
    """About as the eye weighs it."""
    return torch.sqrt(squeeze(c.float(), exposure) + 1e-3)


def to_traced(c, like):
    """A picture at the traced size."""
    return c if c.shape[3] == like.shape[3] else fn.avg_pool2d(c, 2)


def level(f, exact, exposure):
    """Brings wide areas of the exact picture to the brightness of the light that the denoiser gets. Where the two differ, that
    is not for the denoiser to mend."""

    def blur(c):
        c = luminance(c * (top / c.amax(1, keepdim=True).clamp(min=1e-9)).clamp(max=1))
        for _ in range(2):
            c = fn.avg_pool2d(c, 31, 1, 15, count_include_pad=False)
        return c + 1e-3 / exposure

    top = 8 / exposure
    live = f["base"] + f["sun"] * f["seen"] + f["light"] * f["albedo"]
    live = live * (1 - f["fog"][:, 3:4]) + f["fog"][:, :3]
    share = (blur(live) / blur(to_traced(exact, live))).clamp(0.5, 1.5)
    return exact * (share if share.shape == exact[:, :1].shape else fn.interpolate(share, scale_factor=2, mode="bilinear", align_corners=False))


def edges(c):
    return c[..., 1:] - c[..., :-1], c[..., 1:, :] - c[..., :-1, :]


def losses(model, batch, ratio):
    """What to make small, and for each frame how far the picture is off, how far wide areas are, and how much more or less than the
    exact one it changes.
    The recordings are of pictures of twice the traced size, which also show what one of the same size looks like."""
    f, _ = frame(batch, 0)
    state, total, info, before, n = model.start(f, ratio), 0, [], None, batch[1].shape[1]
    for t in range(n):
        f, exact = frame(batch, t)
        exposure = f["exposure"].view(-1, 1, 1, 1)
        if ratio == 1:
            exact = fn.avg_pool2d(exact, 2)
        with torch.no_grad():
            exact = level(f, exact, exposure)
            goal = tone(exact, exposure)
        picture, state, clean = model.forward(f, state)
        made = tone(picture, exposure)
        off = (made - goal).abs().mean()
        off_clean = (tone(clean, exposure) - to_traced(goal, clean)).abs().mean()
        off_edges = sum((a - b).abs().mean() for a, b in zip(edges(made), edges(goal)))
        # Single pixels are too noisy to tell how bright an area should be: what is right for most of them leaves out the few bright ones.
        off_wide = sum((tone(fn.avg_pool2d(picture, n), exposure) - tone(fn.avg_pool2d(exact, n), exposure)).abs().mean() for n in WIDE)
        change = ((made - before[0]) - (goal - before[1])).abs().mean() if before else off.new_zeros(())
        before = made, goal
        # Most of what one looks at has been in view for a while.
        total = total + min(0.4 + 0.1 * t, 1.2) * (off + 0.3 * off_clean + 0.5 * off_edges + 0.5 * change + off_wide)
        info.append((off.detach(), off_wide.detach(), change.detach()))
    return total / n, info


def measure(model, recordings, device, ratio):
    """The same over the later half of the recordings that were held back."""
    out = []
    with torch.no_grad():
        for r in recordings.held:
            w, h, _, _, n = r[3]
            batch = [z.unsqueeze(0).to(device) for z in recordings.part(r, 0, n, 0, 0, max(w, h))]
            # The network halves the picture four times.
            high, wide = h // 16 * 16, w // 16 * 16
            batch[1], batch[2] = batch[1][:, :, :high, :wide], batch[2][:, :, : 2 * high, : 2 * wide]
            _, info = losses(model, batch, ratio)
            out.append([sum(v[i].item() for v in info[n // 2 :]) / (n - n // 2) for i in range(3)])
    return np.mean(out, 0)


def quicken(model):
    """Lets the compiler join the many small operations of the filter, which takes a few minutes at the start."""
    global level
    torch._dynamo.config.cache_size_limit = 64
    for name in ("soften", "enlarge", "near_by_place", "recall"):
        setattr(model, name, torch.compile(getattr(model, name), dynamic=False))
    level = torch.compile(level, dynamic=False)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("recordings")
    a.add_argument("model")
    a.add_argument("minutes", type=float)
    a.add_argument("start", nargs="?")
    a.add_argument("--batch", type=int, default=11)
    a.add_argument("--frames", type=int, default=12)
    a.add_argument("--size", type=int, default=128)
    a.add_argument("--rate", type=float, default=1.5e-3)
    a.add_argument("--same", type=float, default=0.4, help="how often to train for pictures of the traced size")
    a.add_argument("--save", type=int, default=500)
    a = a.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    recordings = Recordings(a.recordings, a.frames, a.size)
    print([len(r) for r in recordings.used], "recordings to train with,", len(recordings.held), "held back", flush=True)
    model = Denoiser().to(device)
    if a.start:
        model.load_state_dict(torch.load(a.start, map_location=device)["model"])
    # The one that is saved is an average over the last steps.
    calm = Denoiser().to(device)
    calm.load_state_dict(model.state_dict())
    if device == "cuda":
        model.half = True
        quicken(model)
    best = torch.optim.AdamW(model.parameters(), lr=a.rate, weight_decay=1e-4, betas=(0.9, 0.99))
    scaler = torch.amp.GradScaler(enabled=model.half, init_scale=4096)
    ready, total, since, begin = recordings.feed(a.batch), 0, time.time(), time.time()
    step, done = 0, 0
    while done < 1:
        done = min((time.time() - begin) / 60 / a.minutes, 1)
        for g in best.param_groups:
            g["lr"] = a.rate * min(1, (step + 1) / WARM_UP) * (0.5 + 0.5 * math.cos(math.pi * done)) + 1e-6
        ratio = 1 if random.random() < a.same else 2
        loss, _ = losses(model, [z.to(device, non_blocking=True) for z in ready.get()], ratio)
        best.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.unscale_(best)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 0.5)
        scaler.step(best)
        scaler.update()
        with torch.no_grad():
            for slow, new in zip(calm.parameters(), model.parameters()):
                slow.lerp_(new, 0.005)
        total += loss.item()
        step += 1
        if step % 100 == 0:
            print(f"{step}: {total / 100:.5f}, {100 / (time.time() - since):.2f} steps a second", flush=True)
            total, since = 0, time.time()
        if step % a.save == 0 or done == 1:
            torch.save({"model": calm.state_dict()}, a.model)
            for ratio in (2, 1):
                print("held back, %d times the traced size: off by %.5f, wide areas by %.5f, changes by %.5f" % (ratio, *measure(calm, recordings, device, ratio)), flush=True)
            since = time.time()


if __name__ == "__main__":
    main()
