"""An animal or another creature out of a model with bones and the file that says how it is built (tools/creature_file.py): its bones
in the pose in which it stands, in the size that it should have and looking along z, and its clips on them."""
import json

import numpy as np
from scipy.spatial.transform import Rotation

import creature_clips
import creature_file
import figure_fit
import figure_read
from creature_file import GAITS, GOING
from figure_read import Refused

# How far the hips may get in a clip that goes on and on before it has to say a speed, for shoulders one meter high.
DRIFTS = 0.1
# How far above the place where it stands a sole is when it comes down, and when it leaves it, for shoulders one meter high.
DOWN, UP = 0.03, 0.05
MOST_BONES = 250


def rigid(m):
    """The place and turn of matrices without their scale."""
    x = m[..., :3, 0] / np.maximum(np.linalg.norm(m[..., :3, 0], axis=-1, keepdims=True), 1e-12)
    y = m[..., :3, 1] - x * np.sum(m[..., :3, 1] * x, -1, keepdims=True)
    y /= np.maximum(np.linalg.norm(y, axis=-1, keepdims=True), 1e-12)
    out = np.zeros_like(m)
    out[..., :3, 0], out[..., :3, 1], out[..., :3, 2] = x, y, np.cross(x, y)
    out[..., :3, 3], out[..., 3, 3] = m[..., :3, 3], 1
    return out


def moved(m, p):
    return np.einsum("...ab,...b->...a", m[..., :3, :3], p) + m[..., :3, 3]


class Tree:
    """The bones that move the skin or have a name in the file, and those where they come together."""

    def __init__(self, model, used):
        under = {}
        for i in used:
            at, last = i, None
            while at is not None:
                under.setdefault(at, set())
                if last is not None:
                    under[at].add(last)
                at, last = model.parents[at], at
        keep = set(used) | {i for i, below in under.items() if len(below) > 1}

        def nearest(i):
            while i is not None and i not in keep:
                i = model.parents[i]
            return i

        parent = {i: nearest(model.parents[i]) for i in keep}
        self.nodes = [i for i in creature_clips.order_of(model.parents) if i in keep]
        slot = {n: k for k, n in enumerate(self.nodes)}
        self.parents = [-1 if parent[n] is None else slot[parent[n]] for n in self.nodes]
        self.names = [f"{k} {model.names[n]}" for k, n in enumerate(self.nodes)]
        self.slot = {i: slot.get(nearest(i), 0) for i in range(len(model.names))}

    def path(self, i):
        """A bone and all that it hangs on, up to the first."""
        out = []
        while i >= 0:
            out.append(i)
            i = self.parents[i]
        return out

    def below(self, i):
        inside = np.zeros(len(self.parents), bool)
        inside[i] = True
        for k in range(i + 1, len(self.parents)):
            inside[k] = self.parents[k] >= 0 and inside[self.parents[k]]
        return inside

    def begin_at(self, first):
        """Lets all bones hang on this one. Returns the new place of each in the order of the bones, and pairs of those that hang the
        other way around with the bone that they hung on."""
        parents, row = list(self.parents), self.path(first)
        parents[first] = -1
        for child, parent in zip(row, row[1:]):
            parents[parent] = child
        order = [first]
        for b in order:
            order += [c for c, p in enumerate(parents) if p == b]
        now = np.argsort(order)
        self.nodes, self.names = [self.nodes[b] for b in order], [self.names[b] for b in order]
        self.parents = [int(now[parents[b]]) if parents[b] >= 0 else -1 for b in order]
        self.slot = {node: int(now[b]) for node, b in self.slot.items()}
        return order, [(int(now[b]), int(now[of])) for of, b in zip(row, row[1:])]


class Leg:
    """`bones` go from the trunk to the foot. `joints` are the three that reach for a place: hip, knee and hock, or shoulder, elbow
    and wrist, and `ahead` says that the middle one points ahead. `sole` is where the foot touches the ground, beside its last bone."""

    def __init__(self, front, left, bones, joints, ahead, sole=None):
        self.front, self.left, self.bones, self.joints, self.ahead, self.sole = front, left, bones, joints, ahead, sole

    def name(self):
        return f"the {'left' if self.left else 'right'} {'front' if self.front else 'hind'} leg"


class Creature:
    def __init__(self, model, told):
        self.model, self.told = model, told
        body = figure_fit.joined(model)
        places, _ = figure_fit.bound(model)
        every = np.array([figure_fit.beside(model, places, i) for i in range(len(model.names))])
        self.tree = tree = Tree(model, sorted({*map(int, figure_fit.used_nodes(body, len(model.names))), *told.bones()}))
        if len(tree.nodes) > MOST_BONES:
            raise Refused(f"{model.path.name} has {len(tree.nodes)} bones that move its skin. The engine takes {MOST_BONES} for each creature")
        self.weights = np.zeros((len(body.pos), len(tree.nodes)))
        table = np.array([tree.slot[i] for i in range(len(model.names))])
        for k in range(body.on.shape[1]):
            np.add.at(self.weights, (np.arange(len(body.pos)), table[body.on[:, k]]), body.much[:, k])
        self.body, self.every, self.back = body, every, np.linalg.inv(every)
        # Rigs whose spine begins at the tip of the tail have the hips hang on it. Such a bone turns at its other end.
        self.joints = []
        if any(tree.slot[b] in tree.path(tree.slot[told.hips]) for b in told.tail):
            order, self.joints = tree.begin_at(tree.slot[told.hips])
            self.weights = self.weights[:, order]
        self.main = np.argmax(self.weights, 1)
        self.name_parts()
        self.ref = self.standing()
        self.turn_and_size()
        self.take_clips()

    def name_parts(self):
        """The numbers that the bones of the file have in the tree."""
        told, slot = self.told, self.tree.slot
        row = lambda nodes: [slot[b] for b in nodes]
        self.hips, self.chest, self.head = row((told.hips, told.chest, told.head))
        self.jaw = -1 if told.jaw is None else slot[told.jaw]
        self.spine = list(dict.fromkeys([self.hips, *row(told.spine), self.chest]))
        self.neck, self.tail, self.wings = row(told.neck), row(told.tail), [row(told.wings[side]) for side in told.wings]
        self.legs = [Leg(leg.front, leg.left, row(leg.bones), row(leg.joints) if leg.joints else None, leg.ahead) for leg in told.legs]

    def standing(self):
        """Where all nodes are in the pose in which it stands."""
        stands, first = self.told.stands, self.tree.nodes[0]
        if stands == "bind":
            # The mesh can be made in other units than those of the clips.
            return self.model.world[first] @ self.back[first] @ self.every
        return self.model.world if stands == "file" else stands[0].between(stands[1], stands[1])[0]

    def skin_at(self, worlds, to):
        """The skin and its normals as the bones at these places move it."""
        nodes = self.tree.nodes
        m = np.einsum("ab,nbc,ncd->nad", to, worlds[nodes], self.back[nodes])
        top = np.argsort(-self.weights, 1)[:, :4]
        w = np.take_along_axis(self.weights, top, 1)
        w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
        whole = np.einsum("nk,nkab->nab", w, m[top])
        nor = np.einsum("nab,nb->na", whole[:, :3, :3], self.body.nor)
        return moved(whole, self.body.pos), nor / np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)

    def turn_and_size(self):
        """Turns the creature so that it looks along z, and gives it the size that its shoulders should have."""
        told, nodes = self.told, self.tree.nodes
        pos, _ = self.skin_at(self.ref, np.eye(4))
        soles = np.array([self.sole_of(pos, leg.bones[-1], k) for k, leg in enumerate(self.legs)]).reshape(-1, 3)
        ground = min((pos[self.foot(leg), 1].min() for leg in self.legs), default=pos[:, 1].min())
        # The shoulders are the top of what the chest and the first bones of the front legs move.
        back = np.isin(self.main, [self.chest, *(leg.bones[0] for leg in self.legs if leg.front)])
        if not back.any():
            raise told.refused([Refused(f"chest names {self.model.names[told.chest]!r}, which moves no skin, nor do the first bones of the front legs, so nothing tells how high the shoulders are. It is {creature_file.FIELDS['chest']}")])
        high = float(np.percentile(pos[back, 1], 95) - ground)
        x, _, z = told.front
        turn = np.array([[z, 0, -x], [0, 1, 0], [x, 0, z]])
        self.by = by = told.shoulder / high
        middle = turn @ ((soles.min(0) + soles.max(0)) / 2 if len(soles) else pos.mean(0))
        to = np.eye(4)
        to[:3, :3] = turn * by
        to[:3, 3] = -by * np.array([middle[0], ground, middle[2]])
        self.to = to
        # The mesh as it hangs on its bones at rest.
        self.rest = rigid(to @ np.array([self.ref[n] @ self.back[n] @ self.every[n] for n in nodes]))
        places = self.rest[:, :3, 3].copy()
        for bone, of in self.joints:
            self.rest[bone, :3, 3] = places[of]
        self.pos, self.nor = self.skin_at(self.ref, to)
        self.height, self.shoulder = float(np.ptp(self.pos[:, 1])), told.shoulder
        for leg, sole in zip(self.legs, soles):
            foot = self.rest[leg.bones[-1]]
            leg.sole = foot[:3, :3].T @ (moved(to, sole) - foot[:3, 3])
        self.check_legs()

    def foot(self, leg):
        """The skin that the foot of a leg moves."""
        return np.flatnonzero(self.tree.below(leg.bones[-1])[self.main])

    def sole_of(self, pos, bone, k):
        """The middle of what a foot has near the ground."""
        v = np.flatnonzero(self.tree.below(bone)[self.main])
        if len(v) == 0:
            raise self.told.refused([Refused(f"legs has {self.legs[k].name()} end with a bone that moves no skin, so nothing tells where its foot is. The last one of `bones` is that of the foot")])
        return pos[v[pos[v, 1] < pos[v, 1].min() + 0.03 * np.ptp(pos[:, 1])]].mean(0)

    def check_legs(self):
        """Refuses legs whose place in the model is not what the file says."""
        at, wrong = self.rest[:, :3, 3], []
        soles = [moved(self.rest[leg.bones[-1]], leg.sole) for leg in self.legs]
        for k in range(0, len(self.legs), 2):
            if soles[k][0] <= soles[k + 1][0]:
                wrong.append(Refused(f"legs has {self.legs[k].name()} to the right of the other one, for an animal that looks to {self.told.data['front']}. Either front or side is the wrong way around"))
        for leg in self.legs:
            if not leg.joints:
                continue
            a, b, c = at[leg.joints]
            off = (b - a - (c - a) * ((b - a) @ (c - a)) / max((c - a) @ (c - a), 1e-12))[2] * (1 if leg.ahead else -1)
            if off < -0.05 * (np.linalg.norm(b - a) + np.linalg.norm(c - b)):
                wrong.append(Refused(f"legs has {leg.name()} bend {'ahead' if leg.ahead else 'back'}, and as it stands the middle joint is {-off:.3f} m to the other side. Bend is {creature_file.LEG['bend']}"))
        if wrong:
            raise self.told.refused(wrong)

    def take_clips(self):
        """Puts the clips on the bones of the creature."""
        nodes = self.tree.nodes
        off = np.linalg.inv(self.to @ self.ref[nodes]) @ self.rest
        self.clips, wrong = [], []
        for c in self.told.clips:
            at = rigid(np.einsum("ab,fnbc,ncd->fnad", self.to, c.clip.between(c.begin, c.end)[:, nodes], off))
            m = Movement(self, c.clip.name, c.does, c.label, c.end - c.begin, at, c.loops, c.speed)
            gone = float(np.linalg.norm((at[-1, self.hips, :3, 3] - at[0, self.hips, :3, 3])[[0, 2]]))
            m.settle(c.ground)
            if m.speed is None and (m.does in GOING or m.loops and gone > DRIFTS * self.shoulder):
                seen = f"In this clip that is about {m.ground_speed():.3g}" if m.does in GAITS else f"Its hips go {gone:.2f} m in this clip, which is {gone / m.seconds:.3g} meters a second. Say 0 if it stays where it is"
                wrong.append(Refused(f"clips.{m.name}.speed is empty. It is {creature_file.CLIP['speed']}. {seen}"))
            m.speed = m.speed or 0.0
            self.clips.append(m)
        if wrong:
            raise self.told.refused(wrong)


class Movement:
    """A clip on the bones of a creature. `at` has a matrix for each moment and each bone, `does` says what it is for, and `label` is
    its name in the figure."""

    def __init__(self, own, name, does, label, seconds, at, loops, speed=0.0):
        self.own, self.name, self.does, self.label, self.seconds, self.at, self.loops, self.speed = own, name, does, label, seconds, at, loops, speed

    def settle(self, ground):
        """Puts a clip on the spot, and on the ground by its feet when that is what `ground` says, and lets one that goes on end as it begins."""
        own, at = self.own, self.at
        if self.loops or self.does in GOING:
            # The game moves it, so the clip stays where it is.
            hips = at[:, own.hips, :3, 3]
            at[:, :, :3, 3] -= np.linspace(0, 1, len(at))[:, None, None] * ((hips[-1] - hips[0]) * [1, 0, 1])
        if ground == "feet":
            at[:, :, 1, 3] -= np.percentile(self.soles()[:, :, 1].min(1), 20)
        if self.loops:
            middle = at[:, own.hips, :3, 3].mean(0) - own.rest[own.hips, :3, 3]
            at[:, :, 0, 3] -= middle[0]
            at[:, :, 2, 3] -= middle[2]
            self.close()

    def soles(self):
        return np.stack([moved(self.at[:, leg.bones[-1]], leg.sole) for leg in self.own.legs], 1) if self.own.legs else np.zeros((len(self.at), 0, 3))

    def close(self):
        """Lets a clip end as it begins, within its last quarter."""
        at, n = self.at, len(self.at)
        first, last = at[0], at[-1]
        over = max(min(n // 4, 12), 1)
        gone = (Rotation.from_matrix(first[:, :3, :3]) * Rotation.from_matrix(last[:, :3, :3]).inv()).as_rotvec()
        by = first[:, :3, 3] - last[:, :3, 3]
        for k in range(over + 1):
            s = k / over
            s = s * s * (3 - 2 * s)
            i = n - 1 - over + k
            at[i, :, :3, :3] = Rotation.from_rotvec(gone * s).as_matrix() @ at[i, :, :3, :3]
            at[i, :, :3, 3] += by * s

    def ground_speed(self):
        """How fast the ground goes by under the feet, measured where they are down."""
        soles, fps = self.soles(), (len(self.at) - 1) / self.seconds
        v = np.diff(soles[:, :, 2], axis=0) * fps
        low = np.maximum(soles[1:, :, 1], soles[:-1, :, 1])
        speeds = []
        for leg in range(soles.shape[1]):
            # A foot that carries weight goes back, and one that swings goes ahead.
            down = (v[:, leg] < 0) & (low[:, leg] < low[:, leg].min() + 0.3 * np.ptp(low[:, leg]))
            if down.sum() > 1:
                speeds.append(np.percentile(-v[down, leg], 60))
        return max(float(np.median(speeds)), 0.05) if speeds else 0.0

    def lead(self):
        """Seconds until the left hind foot of a gait is farthest ahead."""
        if self.does not in GAITS or not self.own.legs:
            return 0.0
        hind = self.soles()[:, next(k for k, leg in enumerate(self.own.legs) if leg.left and not leg.front), 2]
        return float(np.argmax(hind[:-1])) / max(len(hind) - 1, 1) * self.seconds

    def eyes(self, spot):
        """How high the eyes are, which are at `spot` beside the head: in the middle of its moments, or as it stays when it ends."""
        high = moved(self.at[:, self.own.head], spot)[:, 1]
        return float(np.median(high) if self.loops else high[-1])

    def contacts(self):
        """For each leg the spans in seconds in which its sole is on the ground."""
        soles, size, n = self.soles(), self.own.shoulder, len(self.at)
        # Not all feet of a model stand at one height. Each comes down once in every round of a gait.
        high = soles[:, :, 1].min(0) if self.does in GAITS else np.array([moved(self.own.rest[leg.bones[-1]], leg.sole)[1] for leg in self.own.legs])
        dt = self.seconds / (n - 1)
        # The last moment of a clip that goes on is the first one again.
        way = np.diff(np.concatenate([soles[-2:-1], soles]) if self.loops else np.concatenate([soles[:1], soles]), axis=0) / dt + [0, 0, self.speed]
        fast = np.linalg.norm(way[:, :, [0, 2]], axis=2) > self.speed / 2 + 0.7 * size / 0.95
        out = []
        for k in range(soles.shape[1]):
            down, there = np.zeros(n, bool), False
            # Whoever goes on has its feet at the beginning as at the end.
            for f in [*range(n), *range(n)] if self.loops else range(n):
                there = down[f] = soles[f, k, 1] - high[k] < (UP if there else DOWN) * size and not (self.does in GAITS and fast[f, k])
            edges = np.flatnonzero(np.diff(np.concatenate([[False], down, [False]])))
            # Each moment stands for the time from halfway before it to halfway after it.
            out.append([[max((a - 0.5) * dt, 0.0), min((b - 0.5) * dt, self.seconds)] for a, b in zip(edges[::2], edges[1::2])])
        return out


class Finished:
    """A creature whose figure is made already, as far as others need it to borrow its clips. All of it is in creature.json."""

    def __init__(self, folder):
        self.name = folder.name
        path = folder / f"{self.name}.gltf"
        self.model = figure_read.read(path)
        facts = json.loads((folder / "creature.json").read_text())
        # The bones are the first nodes of a figure.
        bones = len(self.model.parts[0].inverse)
        self.rest = rigid(self.model.world[:bones])
        self.hips, self.chest, self.head, self.jaw = (facts[k] for k in ("hips", "chest", "head", "jaw"))
        self.spine, self.neck, self.tail = facts["spine"], facts["neck"], facts["tail"]
        self.legs = [Leg(leg["front"], k % 2 == 0, leg["bones"], leg["bend"] or None, leg["ahead"], np.array(leg["sole"])) for k, leg in enumerate(facts["legs"])]
        self.shoulder, self.source = facts["shoulder"], json.loads((folder / "recipe.json").read_text())["source"]
        raw = {c.name: c for c in creature_clips.clips_of(self.model)}
        self.clips = [Movement(self, c["name"], c["does"], c["name"], c["seconds"], rigid(raw[c["name"]].between(0.0, raw[c["name"]].seconds)[:, :bones]), c["loops"], c["speed"]) for c in facts["clips"]]
