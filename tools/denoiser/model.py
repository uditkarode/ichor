"""The denoiser of `shaders/passes/learned.h` in PyTorch. What a shader does for a pixel is written the same way here.

Pictures are (batch, channels, height, width). A frame is what `data.decode_input` gives, along with the numbers of the frame:
`jitter`, `exposure`, `near`, `axes` (forward, right, up), and `crop`, the corner of the part and the size of the whole.
"""
import torch
import torch.nn as nn
import torch.nn.functional as fn

INPUTS = 28  # numbers that the network gets for a traced pixel
GUIDES = 10  # those among them that say what the surface is
HIDDEN = 16  # numbers that are kept for four traced pixels until the next frame
FEATURES = 8  # what pixels can have in common
STEPS = 5  # of the filter
SAID = 24  # numbers that it gives for a traced pixel
WIDTHS = 32, 48, 64, 80
PLAIN_FRAMES = 16.0

# Where in those numbers is what.
SHARE_LIGHT, SHARE_SUN, ALIKE = 0, 1, 2
COUNTS = ALIKE + FEATURES
COUNTS_SUN = COUNTS + 4
OWN = COUNTS_SUN + 2
WORTH = OWN + 1
ROOM = WORTH + 4
HOLD = SAID - 1


def squeeze(c, exposure):
    c = c * exposure
    return c / (1 + c.amax(1, keepdim=True))


def unsqueeze(c, exposure):
    return c / ((1 - c.amax(1, keepdim=True)).clamp(min=1e-3) * exposure)


def luminance(c):
    return c[:, 0:1] * 0.2126 + c[:, 1:2] * 0.7152 + c[:, 2:3] * 0.0722


def to_log(x):
    return torch.log2(1 + x.clamp(min=0, max=4000.0)) * 0.25


def to_ycocg(c):
    r, g, b = c[:, 0:1], c[:, 1:2], c[:, 2:3]
    return torch.cat([r * 0.25 + g * 0.5 + b * 0.25, r * 0.5 - b * 0.5, -r * 0.25 + g * 0.5 - b * 0.25], 1)


def from_ycocg(c):
    y, o, g = c[:, 0:1], c[:, 1:2], c[:, 2:3]
    return torch.cat([y + o - g, y + g, y - o - g], 1)


def grid(h, w, device):
    y, x = torch.meshgrid(torch.arange(h, device=device), torch.arange(w, device=device), indexing="ij")
    return y, x


def take(picture, y, x):
    """A picture at whole places (batch, height, width), and whether they are inside."""
    b, c, h, w = picture.shape
    inside = (y >= 0) & (y < h) & (x >= 0) & (x < w)
    at = (y.clamp(0, h - 1) * w + x.clamp(0, w - 1)).view(b, 1, -1).expand(-1, c, -1)
    return picture.flatten(2).gather(2, at).view(b, c, *y.shape[1:]), inside.unsqueeze(1)


def between(x, y):
    """The corner of the four pixels around a place, and the shares of the four."""
    left, top = torch.floor(x + 0.001), torch.floor(y + 0.001)
    u, v = (x - left).clamp(0, 1), (y - top).clamp(0, 1)
    return left.long(), top.long(), [(u if i & 1 else 1 - u) * (v if i >> 1 else 1 - v) for i in range(4)]


def past_picture(picture, x, y):
    """Catmull and Rom's filter in five reads, as `past_picture` in `shaders/passes/denoise.h`."""
    h, w = picture.shape[2:]
    mx, my = torch.floor(x - 0.5) + 0.5, torch.floor(y - 0.5) + 0.5

    def shares(f):
        return f * (-0.5 + f * (1 - 0.5 * f)), 1 + f * f * (-2.5 + 1.5 * f), f * (0.5 + f * (2 - 1.5 * f)), f * f * (-0.5 + 0.5 * f)

    ax, bx, cx, dx = shares(x - mx)
    ay, by, cy, dy = shares(y - my)
    middle_x, middle_y = bx + cx, by + cy
    px, py = (mx + cx / middle_x, mx - 1, mx + 2), (my + cy / middle_y, my - 1, my + 2)
    reads = (
        (px[0], py[0], middle_x * middle_y), (px[0], py[1], middle_x * ay), (px[1], py[0], ax * middle_y),
        (px[2], py[0], dx * middle_y), (px[0], py[2], middle_x * dy),
    )
    total, weight, first = 0, 0, None
    for rx, ry, share in reads:
        at = torch.stack([rx / w * 2 - 1, ry / h * 2 - 1], -1)
        v = fn.grid_sample(picture, at, mode="bilinear", padding_mode="border", align_corners=False)
        first = v if first is None else first
        total = total + v * share.unsqueeze(1)
        weight = weight + share.unsqueeze(1)
    return (total[:, :3] / weight).clamp(min=0), first[:, 3:4]


class Net(nn.Module):
    """A small U-shaped network over pictures of half the traced size, with a memory."""

    def __init__(self):
        super().__init__()
        a, b, c, d = WIDTHS
        conv = lambda taken, made, wide=3, stride=1: nn.Conv2d(taken, made, wide, stride, wide // 2)
        self.fold = conv(INPUTS * 4 + HIDDEN, a, 1)
        self.same0 = conv(a, a)
        self.down1, self.same1 = conv(a, b, 3, 2), conv(b, b)
        self.down2, self.same2 = conv(b, c, 3, 2), conv(c, c)
        self.down3, self.same3 = conv(c, d, 3, 2), conv(d, d)
        self.rise2, self.after2 = conv(d, c, 1), conv(c, c)
        self.rise1, self.after1 = conv(c, b, 1), conv(b, b)
        self.rise0, self.after0 = conv(b, a, 1), conv(a, a)
        self.unfold = conv(a, HIDDEN + 4 * SAID, 1)
        self.likeness = nn.Conv2d(GUIDES, FEATURES, 1, bias=False)
        with torch.no_grad():
            self.unfold.weight.mul_(0.3)
            self.unfold.bias.zero_()

    def forward(self, x, hidden):
        def up(small, to):
            return fn.interpolate(small, scale_factor=2, mode="nearest")[..., : to.shape[2], : to.shape[3]]

        a = fn.relu(self.same0(fn.relu(self.fold(torch.cat([fn.pixel_unshuffle(x, 2), hidden], 1)))))
        b = fn.relu(self.same1(fn.relu(self.down1(a))))
        c = fn.relu(self.same2(fn.relu(self.down2(b))))
        d = fn.relu(self.same3(fn.relu(self.down3(c))))
        c = fn.relu(self.after2(fn.relu(up(self.rise2(d), c) + c)))
        b = fn.relu(self.after1(fn.relu(up(self.rise1(c), b) + b)))
        a = fn.relu(self.after0(fn.relu(up(self.rise0(b), a) + a)))
        said = self.unfold(a)
        return torch.tanh(said[:, :HIDDEN]), fn.pixel_shuffle(said[:, HIDDEN:], 2)


class Denoiser(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = Net()
        self.half = False  # whether the network computes in half precision

    def start(self, f, ratio=2):
        """What there is before the first frame. The picture has RATIO times the traced width and height, 1 or 2."""
        b, _, h, w = f["light"].shape
        none = f["light"].new_zeros
        return {"light": none(b, 4, h, w), "frames": none(b, 1, h, w), "hidden": none(b, HIDDEN, h // 2, w // 2), "picture": none(b, 4, h * ratio, w * ratio)}

    def recall(self, f, state):
        """The light that each pixel's place had in the last frame, for how many frames it was seen, and whether it was."""
        h, w = f["light"].shape[2:]
        y, x = grid(h, w, f["light"].device)
        left, top, shares = between(f["past"][:, 0] + x, f["past"][:, 1] + y)
        before = torch.cat([state["light"], state["frames"]], 1)
        total, weight = 0, 0
        for i in range(4):
            v, inside = take(before, top + (i >> 1), left + (i & 1))
            share = (shares[i] * f["open"][:, i]).unsqueeze(1) * inside
            total = total + v * share
            weight = weight + share
        found = (weight > 0.01).float()
        v = total / weight.clamp(min=0.01) * found
        return v[:, :4], v[:, 4:5], found

    def recall_hidden(self, f, state, found):
        """The network's memory moves with the picture."""
        hidden = state["hidden"]
        h, w = hidden.shape[2:]
        y, x = grid(h, w, hidden.device)
        past = f["past"][:, :, ::2, ::2]
        left, top, shares = between(x + past[:, 0] * 0.5, y + past[:, 1] * 0.5)
        out = 0
        for i in range(4):
            v, inside = take(hidden, top + (i >> 1), left + (i & 1))
            out = out + v * (shares[i].unsqueeze(1) * inside)
        return out * found[:, :, ::2, ::2]

    def near_by_place(self, f):
        """How much each neighbour counts in each step of the filter by its place alone: it should lie in the pixel's plane."""
        b, _, h, w = f["light"].shape
        y, x = grid(h, w, f["light"].device)
        crop, jitter, axes = f["crop"].view(b, 4, 1, 1), f["jitter"].view(b, 2, 1, 1), f["axes"].view(b, 9, 1, 1)
        sx = (x + crop[:, 0:1] + 0.5 + jitter[:, 0:1]) / crop[:, 2:3] * 2 - 1
        sy = (y + crop[:, 1:2] + 0.5 + jitter[:, 1:2]) / crop[:, 3:4] * 2 - 1
        far = f["near"].view(b, 1, 1, 1) / f["depth"].clamp(min=1e-6)
        place = (axes[:, 0:3] + axes[:, 3:6] * sx - axes[:, 6:9] * sy) * far
        wide = far * (4 * axes[:, 6:9].norm(dim=1, keepdim=True) / crop[:, 3:4]) + 0.001
        solid = (f["depth"] > 0).float()
        steps = []
        for i in range(STEPS):
            reach, near = 1 << i, []
            padded = fn.pad(torch.cat([place, solid], 1), (reach,) * 4)
            for ty, tx in TAPS:
                v = padded[:, :, ty * reach : ty * reach + h, tx * reach : tx * reach + w]
                off = ((v[:, :3] - place) * f["normal"]).sum(1, keepdim=True) / (wide * reach)
                near.append((0.5 if ty != 1 else 1.0) * (0.5 if tx != 1 else 1.0) * v[:, 3:4] * torch.exp(-off * off))
            steps.append(torch.cat(near, 1))
        return steps, solid

    def soften(self, c, alike, counts, counts_sun, own, near, reach):
        """One step of the filter."""
        h, w = c.shape[2:]
        padded, padded_alike = fn.pad(c, (reach,) * 4), fn.pad(alike, (reach,) * 4)
        light, weight, seen, weight_seen = c[:, :3] * own, own, c[:, 3:4], 1.0
        for i, (ty, tx) in enumerate(TAPS):
            part = (slice(None), slice(None), slice(ty * reach, ty * reach + h), slice(tx * reach, tx * reach + w))
            v = padded[part]
            apart = ((padded_alike[part] - alike) ** 2).sum(1, keepdim=True)
            share = near[:, i : i + 1] * torch.exp(-apart * counts)
            light = light + v[:, :3] * share
            weight = weight + share
            if counts_sun is not None:
                share = near[:, i : i + 1] * torch.exp(-apart * counts_sun)
                seen = seen + v[:, 3:4] * share
                weight_seen = weight_seen + share
        return torch.cat([light / weight.clamp(min=1e-6), seen / weight_seen], 1)

    def last_picture(self, f, state, exposure):
        """What the last picture shows where each traced pixel was, how far away that is, and whether it is in the picture."""
        h, w = f["light"].shape[2:]
        y, x = grid(h, w, f["light"].device)
        at = torch.stack([(x + 0.5 + f["motion"][:, 0]) / w * 2 - 1, (y + 0.5 + f["motion"][:, 1]) / h * 2 - 1], -1)
        v = fn.grid_sample(state["picture"], at, mode="bilinear", padding_mode="zeros", align_corners=False)
        found = (v[:, 3:4] > 0).float()
        return torch.cat([squeeze(v[:, :3], exposure) * found, to_log(f["motion"].norm(dim=1, keepdim=True)), found], 1)

    def enlarge(self, f, state, clean, worth, room, hold, exposure):
        """The finished picture: the clean one, laid into the last picture."""
        b, _, h, w = clean.shape
        ratio = state["picture"].shape[3] // w
        # As `look_around` in `shaders/passes/denoise.h`.
        tight = 0.5 * ratio * ratio / 0.3
        y, x = grid(h * ratio, w * ratio, clean.device)
        jitter = f["jitter"].view(b, 2, 1, 1)
        ax, ay = (x + 0.5) / ratio - jitter[:, 0] - 0.5, (y + 0.5) / ratio - jitter[:, 1] - 0.5
        mx, my = torch.floor(ax + 0.5).long(), torch.floor(ay + 0.5).long()
        c = to_ycocg(squeeze(clean, exposure))
        guides = torch.cat([f["depth"], f["motion"]], 1)
        sharp = wide = weight = weight_wide = first = second = 0
        low = high = nearest = confident = None
        for j in (-1, 0, 1):
            for i in (-1, 0, 1):
                px, py = (mx + i).clamp(0, w - 1), (my + j).clamp(0, h - 1)
                v, _ = take(c, py, px)
                with torch.no_grad():
                    off = ((mx + i - ax) ** 2 + (my + j - ay) ** 2).unsqueeze(1)
                    guide, _ = take(guides, py, px)
                    nearest = guide if nearest is None else torch.where(guide[:, :1] > nearest[:, :1], guide, nearest)
                    share, share_wide = torch.exp(-off * tight), torch.exp(-off * 2.0)
                    confident = share if confident is None else torch.maximum(share, confident)
                sharp, weight = sharp + v * share, weight + share
                wide, weight_wide = wide + v * share_wide, weight_wide + share_wide
                first, second = first + v, second + v * v
                low = v if low is None else torch.minimum(low, v)
                high = v if high is None else torch.maximum(high, v)
        sharp, wide, mean = sharp / weight.clamp(min=1e-3), wide / weight_wide, first / 9
        deviation = torch.sqrt((second / 9 - mean * mean).clamp(min=1e-8))
        bx, by = x + 0.5 + nearest[:, 1] * ratio, y + 0.5 + nearest[:, 2] * ratio
        past, held_before = past_picture(state["picture"], bx, by)
        found = ((bx > 0) & (by > 0) & (bx < w * ratio) & (by < h * ratio)).unsqueeze(1) & (held_before > 0)
        if ratio == 2:
            room, hold = (fn.interpolate(v, scale_factor=2, mode="nearest") for v in (room, hold))
        span, edge = deviation * room + hold, deviation * 0.5 * room + hold
        held = torch.maximum(to_ycocg(squeeze(past, exposure)), torch.maximum(mean - span, low - edge))
        held = torch.minimum(held, torch.minimum(mean + span, high + edge))
        # Each traced pixel says something about the four of the picture in it. The last counts where there is only one.
        worth = fn.pixel_shuffle(worth, 2) if ratio == 2 else worth[:, 3:4]
        out = torch.where(found, held + (sharp - held) * (confident / (worth + confident)), wide)
        out = unsqueeze(from_ycocg(out).clamp(min=0), exposure).clamp(max=60000)
        return torch.cat([out, torch.ones_like(worth)], 1)

    def forward(self, f, state):
        """The picture, the state for the next frame, and the clean picture at the traced size."""
        exposure = f["exposure"].view(-1, 1, 1, 1)
        with torch.no_grad():
            near, solid = self.near_by_place(f)
        past, frames, found = self.recall(f, state)
        hidden = self.recall_hidden(f, state, found)
        now = torch.cat([f["light"], f["seen"]], 1)
        frames = torch.minimum(frames * found + 1, frames.new_tensor(PLAIN_FRAMES))

        def put_together(light):
            c = f["base"] + f["sun"] * light[:, 3:4] + light[:, :3] * f["albedo"]
            return (c * (1 - f["fog"][:, 3:4]) + f["fog"][:, :3]).clamp(0, 60000)

        axes = fn.normalize(f["axes"].view(-1, 3, 3), dim=2)
        guides = torch.cat([
            torch.einsum("bij,bjhw->bihw", axes, f["normal"]), f["rough"],
            luminance(f["specular"]) / luminance(f["albedo"]).clamp(min=1e-3), torch.sqrt(luminance(f["albedo"])),
            torch.log2(f["depth"].clamp(min=1e-6)) * 0.1, f["seen"], to_log(luminance(f["sun"]) * exposure), solid,
        ], 1)
        told = torch.cat([
            to_log(f["light"] * exposure), to_log(past[:, :3] * exposure), past[:, 3:4], frames / PLAIN_FRAMES, found, guides,
            to_log(f["reach"].clamp(0, 1000)), squeeze(put_together(now), exposure), self.last_picture(f, state, exposure),
        ], 1)
        with torch.autocast("cuda", dtype=torch.float16, enabled=self.half and told.is_cuda):
            hidden, said = self.net(told, hidden)
        hidden, said = hidden.float(), said.float()

        def says(at, count, low, high, more=0.0):
            return torch.exp(said[:, at : at + count].clamp(low, high) + more)

        # The shares of the new light begin near the plain average of all frames.
        plain = torch.log((frames - 1).clamp(min=0.05))
        share = torch.where(found > 0, torch.sigmoid(said[:, SHARE_LIGHT : SHARE_SUN + 1] - plain), 1.0)
        share = torch.cat([share[:, :1].expand(-1, 3, -1, -1), share[:, 1:]], 1)
        c = past * (1 - share) + now * share
        alike, own = said[:, ALIKE : ALIKE + FEATURES] + self.net.likeness(guides), says(OWN, 1, -8, 3)
        for i in range(STEPS):
            c = self.soften(c, alike, says(COUNTS + min(i, 3), 1, -8, 8), says(COUNTS_SUN, 1, -8, 8, 2.0) if i < 2 else None, own, near[i], 1 << i)
        c = c * solid
        clean = put_together(c)
        picture = self.enlarge(f, state, clean, says(WORTH, 4, -6, 4), says(ROOM, 1, -4, 4), says(HOLD, 1, -4, 6, -6.0), exposure)
        return picture[:, :3], {"light": c, "frames": frames, "hidden": hidden, "picture": picture}, clean


# The eight neighbours, as row and column of a square of nine.
TAPS = [(i // 3, i % 3) for i in range(9) if i != 4]
