"""Finds out how an animal or another creature is built, out of a model with bones: where its legs, its spine, its neck and its
head are, which way it looks, and what each of its clips does. tools/add_character.py uses it for all that do not walk like people."""
import re

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial.transform import Rotation

import creature_clips
import figure_fit
from figure_read import Refused

HEAD = re.compile(r"head|skull|kopf|cabeza|tete", re.IGNORECASE)
NOT_HEAD = re.compile(r"fore|nub|end$|_end|headtop|top_|ahead", re.IGNORECASE)
JAW = re.compile(r"jaw|unterkiefer|mouth|mund|maulunten|beak_?l", re.IGNORECASE)
TAIL = re.compile(r"tail|schwanz|queue_", re.IGNORECASE)
WING = re.compile(r"wing|fluegel", re.IGNORECASE)
# What clips do, by words in their names. The first that fits counts.
ROLES = (
    ("walk_to_stop", r"to[ _]?(stop|idle|stand|walk|run)"), ("swim", r"swim"), ("glide", r"glide|soar"), ("fly", r"fly|flap|flight"), ("attack", r"attack|bite|claw|maul|strike|hit_?player|kick|pounce"),
    ("die", r"\b(die|dies|dead|death|dying|killed)\b|play_dead"), ("hurt", r"hurt|damage|get_?hit|\bhit\b"), ("eat", r"\beat|graz|feed|\bpeck"), ("drink", r"drink"), ("howl", r"howl"), ("bark", r"bark|growl|roar|rrar|snarl|meow|neigh|moo\b"),
    ("sniff", r"sniff|smell"), ("sleep", r"sleep"), ("lie", r"\blie\b|lying|lay|laying|prone|rest(ing)?\b|down"), ("sit", r"\bsit|sitting|seat"), ("shake", r"shake"), ("roll", r"roll"), ("jump", r"jump|leap"),
    ("creep", r"creep|crawl|sneak|stalk|crouch"), ("trot", r"trot|walk[ _]?fast|fast[ _]?walk|jog"), ("run", r"run|gallop|sprint|canter|charge"), ("walk", r"walk|step"), ("idle", r"idle|stand|breath|look"),
)
ROLES = tuple((role, re.compile(p, re.IGNORECASE)) for role, p in ROLES)
# Those in which the feet carry it over the ground, and those that go on until something else begins.
GAITS = ("walk", "trot", "run", "creep")
LOOPS = {*GAITS, "idle", "fly", "glide", "swim", "eat", "drink", "sniff", "sleep", "lie", "sit"}
# How high the shoulders of an animal are in meters, by words in the name of the model.
SIZES = tuple((re.compile(rf"(?<![a-z])({p})", re.IGNORECASE), high) for p, high in (
    ("wolf|wolves", 0.8), ("fox", 0.38), ("cat|kitten", 0.25), ("tiger|lion", 0.95), ("leopard|cheetah|panther", 0.7), ("horse", 1.55), ("pony|foal|donkey", 1.1), ("deer|stag", 1.05), ("elk|moose", 1.7), ("cow|bull|bison", 1.4),
    ("sheep|goat", 0.75), ("pig|boar", 0.75), ("bear", 1.1), ("rabbit|hare", 0.18), ("rat", 0.07), ("mouse", 0.03), ("crow|raven", 0.24), ("pigeon|dove", 0.18), ("gull|seagull", 0.28), ("eagle|hawk", 0.45), ("chicken|hen|rooster", 0.3), ("dog|hound|labrador|shepherd|husky", 0.55), ("puppy|shiba|corgi|terrier", 0.38),
))


# Those of them that walk on two legs.
BIRDS = re.compile(r"crow|raven|pigeon|dove|gull|eagle|hawk|chicken|hen|rooster", re.IGNORECASE)
# Creatures that come in any size, with the number of their legs.
OTHERS = tuple((re.compile(rf"(?<![a-z])({p})(?![a-z])", re.IGNORECASE), legs) for p, legs in ((r"spiders?(?![- _]?man)|tarantula|scorpion", 8), ("ants?|beetle|insect", 6), ("dragon|dinosaur|lizard|crocodile", 4)))


def kind_of(words):
    """The animal that these words name, or nothing."""
    return next((p.search(words).group(1).lower() for p, _ in SIZES + OTHERS if p.search(words)), "")


def legs_of(words):
    """How many legs the animal has that these words name, or 0."""
    kind = kind_of(words)
    return next((legs for p, legs in OTHERS if p.search(kind)), 2 if BIRDS.search(kind) else 4 if kind else 0)


def role_of(name):
    plain = re.sub(r"([a-z])([A-Z])", r"\1_\2", name).replace("|", " ").replace(".", " ")
    plain = re.sub(r"_", " ", plain)
    return next((role for role, p in ROLES if p.search(plain)), None)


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
    """The bones that the skin hangs on, and those where they come together."""

    def __init__(self, model, used):
        up = lambda i: model.parents[i]
        under = {}
        for i in used:
            at, last = i, None
            while at is not None:
                under.setdefault(at, set())
                if last is not None:
                    under[at].add(last)
                at, last = up(at), at
        keep = set(used) | {i for i, below in under.items() if len(below) > 1}
        nearest = lambda i: next((p for p in self.above(model, i) if p in keep), None)
        parent = {i: nearest(i) for i in keep}
        order = [i for i in creature_clips.order_of(model.parents) if i in keep]
        self.nodes = order
        slot = {n: k for k, n in enumerate(order)}
        self.parents = [-1 if parent[n] is None else slot[parent[n]] for n in order]
        self.names = [f"{k} {model.names[n]}" for k, n in enumerate(order)]
        self.slot = {}
        for i in range(len(model.names)):
            near = i
            while near is not None and near not in slot:
                near = model.parents[near]
            self.slot[i] = slot[near] if near is not None else 0

    @staticmethod
    def above(model, i):
        i = model.parents[i]
        while i is not None:
            yield i
            i = model.parents[i]

    def path(self, i):
        """A bone and all that it hangs on, up to the first."""
        out = []
        while i >= 0:
            out.append(i)
            i = self.parents[i]
        return out

    def meet(self, some):
        """The bone that all of these hang on."""
        paths = [self.path(i)[::-1] for i in some]
        out = -1
        for level in zip(*paths):
            if len(set(level)) > 1:
                break
            out = level[0]
        return out

    def between(self, a, b):
        """The bones on the way from one to another, both of them included."""
        x, y = self.path(a), self.path(b)
        top = self.meet([a, b])
        return x[: x.index(top) + 1] + y[: y.index(top)][::-1] if top in x and top in y else [a, b]

    def below(self, i):
        inside = np.zeros(len(self.parents), bool)
        inside[i] = True
        for k in range(i + 1, len(self.parents)):
            inside[k] = self.parents[k] >= 0 and inside[self.parents[k]]
        return inside


def carrier(tree, bones):
    """The lowest bone that most of these hang on."""
    some, much = np.unique(bones, return_counts=True)
    under = np.zeros(len(tree.parents))
    for b, n in zip(some, much):
        under[tree.path(b)] += n
    return max(np.flatnonzero(under > 0.6 * len(bones)), key=lambda b: len(tree.path(b)))


def feet_in(pos, tris, main, tree, at, wanted):
    """The parts of a body that touch the ground, each as the bone that carries it and the middle of its sole.
    `wanted` is how many the animal has, or 0 for as many as there are."""
    low, high = pos[:, 1].min(), pos[:, 1].max()
    _, same = np.unique(np.round(pos / max(high - low, 1e-9), 4), axis=0, return_inverse=True)
    same = same.ravel()
    best = []
    for share in (0.03, 0.05, 0.08, 0.12, 0.17):
        near = pos[:, 1] < low + share * (high - low)
        t = tris[near[tris].all(1)]
        if len(t) == 0:
            continue
        a, b = same[t[:, [0, 1, 2]].ravel()], same[t[:, [1, 2, 0]].ravel()]
        _, of = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(same.max() + 1,) * 2), directed=False)
        found = {}
        for part in np.unique(of[same[t[:, 0]]]):
            v = np.flatnonzero(near & (of[same] == part))
            foot = carrier(tree, main[v])
            found.setdefault(foot, []).append(v)
        # Claws of one foot have bones of their own, which hang on the same one.
        feet = {}
        for foot, vs in found.items():
            v = np.concatenate(vs)
            feet[foot] = (foot, pos[v].mean(0), len(v))
        feet = whole_feet(list(feet.values()), tree, at, low + 0.25 * (high - low))
        feet = [f for f in feet if not any(g[0] != f[0] and tree.below(g[0])[f[0]] for g in feet)]
        # Tails and the tips of wings lie on the ground too.
        pairs = paired([f for f in feet if not (WING.search(tree.names[f[0]]) or TAIL.search(tree.names[f[0]]))], tree)
        if wanted:
            # Fangs and feelers hang close above it.
            pairs = sorted(pairs, key=lambda p: max(foot[1][1] for foot in p))[: wanted // 2]
        if closer(pairs, best, wanted):
            best = pairs
    return best


def closer(pairs, best, wanted):
    """If these feet fit better than the best so far."""
    return abs(2 * len(pairs) - wanted) < abs(2 * len(best) - wanted) if wanted else len(pairs) > len(best)


def whole_feet(feet, tree, at, high):
    """Joins the parts of one foot, which hang on a bone that is below `high`."""
    out = list(feet)
    while True:
        for i, a in enumerate(out):
            for j in range(i + 1, len(out)):
                b, top = out[j], tree.meet([a[0], out[j][0]])
                if top >= 0 and at[top][1] < high and tree.parents[top] >= 0:
                    n = a[2] + b[2]
                    out = [f for k, f in enumerate(out) if k not in (i, j)] + [(top, (a[1] * a[2] + b[1] * b[2]) / n, n)]
                    break
            else:
                continue
            break
        else:
            return out


def paired(feet, tree):
    """Pairs of feet, left and right, that hang on the same bone."""
    left, out = list(feet), []
    # Toes that stand apart are one foot when they share more than their other partner.
    while len(left) > 1:
        deep = [(len(tree.path(tree.meet([a[0], b[0]]))), -abs(len(tree.path(a[0])) - len(tree.path(b[0]))), i, j) for i, a in enumerate(left) for j, b in enumerate(left) if i < j]
        _, uneven, i, j = max(deep)
        a, b = left[i], left[j]
        left = [f for k, f in enumerate(left) if k not in (i, j)]
        if uneven >= -1:
            out.append((a, b))
    return out


class Leg:
    """`bones` go from the trunk to the foot. `bend` are the three joints that reach for a place: hip, knee and hock, or shoulder,
    elbow and wrist. `sole` is where the foot touches the ground, beside its last bone."""

    def __init__(self, bones, bend, sole):
        self.bones, self.bend, self.sole = bones, bend, sole


def joints_of(tree, top, foot, at):
    """The bones of a leg from the trunk to the foot, and those of them that are apart from each other."""
    bones = [b for b in tree.path(foot)[::-1] if top in tree.path(b) and b != top] or [foot]
    joints = [bones[0]]
    whole = sum(np.linalg.norm(at[b] - at[a]) for a, b in zip(bones, bones[1:])) + 1e-9
    for b in bones[1:]:
        if np.linalg.norm(at[b] - at[joints[-1]]) > 0.06 * whole:
            joints.append(b)
    return bones, joints


def bent(joints, at, forward):
    """How well each three joints in a row are a hip, a knee and a hock, or with `forward` below zero a shoulder, an elbow and a
    wrist: knees point ahead and elbows back."""
    out = []
    for a, b, c in zip(joints, joints[1:], joints[2:]):
        up, low = at[b] - at[a], at[c] - at[b]
        long = np.linalg.norm(up) + np.linalg.norm(low)
        line = at[c] - at[a]
        off = up - line * (up @ line) / max(line @ line, 1e-12)
        out.append(long * (1.0 + 2.0 * np.clip(forward * off[2] / max(long, 1e-9), -0.3, 0.3)) if line[1] < 0 else 0.0)
    return np.array(out)


class Creature:
    def __init__(self, model, height, words):
        self.model = model
        body = figure_fit.joined(model)
        places, _ = figure_fit.bound(model)
        every = np.array([figure_fit.beside(model, places, i) for i in range(len(model.names))])
        used = figure_fit.used_nodes(body, len(model.names))
        self.tree = tree = Tree(model, used)
        if len(tree.nodes) > 250:
            raise Refused(f"{model.path.name} has {len(tree.nodes)} bones that move its skin. The engine takes 250 for each creature")
        self.weights = np.zeros((len(body.pos), len(tree.nodes)))
        table = np.array([tree.slot[i] for i in range(len(model.names))])
        for k in range(body.on.shape[1]):
            np.add.at(self.weights, (np.arange(len(body.pos)), table[body.on[:, k]]), body.much[:, k])
        self.main = np.argmax(self.weights, 1)
        self.body = body
        self.back = np.linalg.inv(every)
        self.every = every
        self.raw = creature_clips.clips_of(model)
        self.joints = []
        # From where the mesh was made to where the file shows it.
        self.stand(legs_of(words))
        self.find_parts(words)
        self.turn_and_size(height, words)
        self.take_clips()

    def skin(self, world):
        """The body as the nodes at these places move it."""
        m = np.einsum("nab,nbc->nac", world[self.tree.nodes], self.back[self.tree.nodes])
        top = np.argsort(-self.weights, 1)[:, :4]
        w = np.take_along_axis(self.weights, top, 1)
        w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
        whole = np.einsum("nk,nkab->nab", w, m[top])
        return moved(whole, self.body.pos)

    def stand(self, legs):
        """Finds the moment at which most feet are on the ground."""
        names = [(role_of(c.name), c) for c in self.raw]
        # The mesh can be made in other units than those of the clips.
        first = self.tree.nodes[0]
        looks = [("bind", self.model.world[first] @ self.back[first] @ self.every), ("file", self.model.world)]
        for wanted in ("idle", "walk", None):
            for role, c in names:
                if role == wanted:
                    looks += [(c.name, c.world[k]) for k in sorted({0, len(c.world) // 3, len(c.world) * 2 // 3})]
        self.pairs, self.ref, risen = [], None, 0.0
        up = lambda world: np.ptp(self.skin(world)[:, 1])
        for name, world in looks[:12]:
            pos = self.skin(world)
            if name == "bind" and self.raw and len(looks) > 2:
                # Meshes are often made lying on their side.
                other = max(up(w) for _, w in looks[2:12]) / max(np.ptp(pos[:, 1]), 1e-9)
                if not 0.7 < other < 1.4:
                    continue
            at = np.array([(world[n] @ self.back[n] @ self.every[n])[:3, 3] for n in self.tree.nodes])
            pairs = feet_in(pos, self.body.tris, self.main, self.tree, at, legs)
            # Among poses with as many feet, one that stands on all of them comes before one that rears up.
            rises = max((foot[1][1] for pair in pairs for foot in pair), default=0.0) - pos[:, 1].min()
            rises /= max(np.ptp(pos[:, 1]), 1e-9)
            lower = len(pairs) == len(self.pairs) and rises < risen - 0.04
            if self.ref is None or closer(pairs, self.pairs, legs) or lower:
                risen = rises
                self.pairs, self.ref, self.pos, self.seen = pairs, world, pos, name
        self.at = np.array([(self.ref[n] @ self.back[n] @ self.every[n])[:3, 3] for n in self.tree.nodes])

    def find_parts(self, words):
        tree, at = self.tree, self.at
        named = lambda p, but=None: [i for i, n in enumerate(tree.names) if p.search(n) and not (but and but.search(n))]
        skin = np.bincount(self.main, minlength=len(tree.nodes))
        heads = named(HEAD, NOT_HEAD)
        self.head = max(heads, key=lambda i: (len(tree.path(i)) < 40, skin[tree.below(i)].sum()), default=-1)
        while self.head >= 0 and not skin[tree.below(self.head)].any():
            self.head = tree.parents[self.head]
        self.how_head = "by the name of its bone" if self.head >= 0 else ""
        self.tail = named(TAIL, NOT_HEAD)
        self.wings = named(WING)
        jaw = [i for i in named(JAW, NOT_HEAD) if self.head < 0 or tree.below(self.head)[i]]
        self.jaw = jaw[0] if jaw else -1
        self.legs = []
        for a, b in self.pairs:
            top = tree.meet([a[0], b[0]])
            for foot, sole, _ in (a, b):
                self.legs.append((top, foot, sole))
        # Hips and shoulders stay beside each other in all poses, and feet do not.
        wide = 0.04 * np.ptp(self.pos[:, 1])

        def beside(k):
            (top, one, sole), (_, other, across) = self.legs[k], self.legs[k + 1]
            rows = [[b for b in tree.path(foot)[::-1] if b != top and top in tree.path(b)] for foot in (one, other)]
            joints = (at[b] - at[a] for a, b in zip(*rows))
            return next((x for x in joints if np.linalg.norm(x * [1, 0, 1]) > wide), across - sole)

        across = [beside(k) for k in range(0, len(self.legs), 2)]
        if across:
            main = across[0]
            total = sum(x if x @ main >= 0 else -x for x in across) * [1, 0, 1]
            side = total / max(np.linalg.norm(total), 1e-9)
        else:
            # Without feet, the body is as long as it goes farthest.
            flat = (self.pos - self.pos.mean(0))[:, [0, 2]]
            _, _, ways = np.linalg.svd(flat[:: max(len(flat) // 5000, 1)], full_matrices=False)
            side = np.array([ways[1][0], 0, ways[1][1]])
        ahead = np.cross(side, [0, 1, 0])
        middle = np.mean([s for _, _, s in self.legs], 0) if self.legs else self.pos.mean(0)
        if self.head >= 0:
            sign = (at[self.head] - middle) @ ahead
        elif self.tail:
            sign = (middle - at[self.tail].mean(0)) @ ahead
        else:
            sign = self.treads(ahead)
        self.ahead = ahead * (1 if sign >= 0 else -1)
        if self.head < 0:
            # The legs of spiders and beetles reach farther ahead than their heads.
            legs = np.zeros(len(tree.nodes), bool)
            for top, foot, _ in self.legs:
                legs |= tree.below(next((b for b in tree.path(foot) if tree.parents[b] == top), foot))
            free = np.flatnonzero(~legs[self.main])
            free = free if len(free) else np.arange(len(self.pos))
            front = free[np.argsort(self.pos[free] @ (self.ahead + [0, 0.3, 0]))[-max(len(free) // 40, 10):]]
            bones, much = np.unique(self.main[front], return_counts=True)
            self.head = self.whole_head(int(bones[np.argmax(much)]))
            self.how_head = "as the part that is ahead of all others"
            jaw = [i for i in named(JAW, NOT_HEAD) if tree.below(self.head)[i]]
            self.jaw = jaw[0] if jaw else -1
        if not self.tail and len(self.legs) > 2:
            hips = min(self.legs, key=lambda leg: leg[2] @ self.ahead)[0]
            if self.begins_behind(hips):
                self.hang_on(hips)
                self.find_parts(words)
            else:
                self.tail = self.tail_on(hips)

    def begins_behind(self, hips):
        """Whether the hips hang on bones of the tail, as in rigs whose spine begins at its tip."""
        long = np.ptp(self.pos @ self.ahead)
        return any((self.at[b] - self.at[hips]) @ self.ahead < -0.08 * long and (self.main == b).any() for b in self.tree.path(hips)[1:])

    def hang_on(self, hips):
        """Lets all bones hang on the hips."""
        tree = self.tree
        parents, row = list(tree.parents), tree.path(hips)
        parents[hips] = -1
        for child, parent in zip(row, row[1:]):
            parents[parent] = child
        order = [b for b, p in enumerate(parents) if p < 0]
        for b in order:
            order += [c for c, p in enumerate(parents) if p == b]
        now = np.argsort(order)
        tree.nodes = [tree.nodes[b] for b in order]
        tree.names = [tree.names[b] for b in order]
        tree.parents = [int(now[parents[b]]) if parents[b] >= 0 else -1 for b in order]
        tree.slot = {node: int(now[b]) for node, b in tree.slot.items()}
        self.weights, self.main, self.at = self.weights[:, order], now[self.main], self.at[order]
        self.pairs = [tuple((int(now[foot]), sole, n) for foot, sole, n in pair) for pair in self.pairs]
        # A bone that hangs the other way around turns at its other end.
        self.joints = [(int(now[b]), int(now[of])) for of, b in zip(row, row[1:])]
        self.at = self.with_joints(self.at)

    def with_joints(self, places):
        out = places.copy()
        for bone, of in self.joints:
            out[bone] = places[of]
        return out

    def tail_on(self, hips):
        """The row of bones that goes farthest back from the hips and carries no leg and no head."""
        tree = self.tree
        busy = {b for _, foot, _ in self.legs for b in tree.path(foot)} | set(tree.path(self.head))
        ends = [b for b in range(len(tree.parents)) if b not in busy and hips in tree.path(b) and (self.at[b] - self.at[hips]) @ self.ahead < 0]
        end = min(ends, key=lambda b: self.at[b] @ self.ahead, default=-1)
        row = [b for b in tree.path(end)[::-1] if b not in busy] if end >= 0 else []
        return row if len(row) > 1 else []

    def whole_head(self, bone):
        """The bone that carries the whole head, on which those of the face hang."""
        parents = self.tree.parents
        carries = {b for _, foot, _ in self.legs for b in self.tree.path(foot)}
        along = self.pos @ self.ahead
        near, nose = 0.24 * np.ptp(along), self.pos[np.argsort(along)[-max(len(along) // 100, 5):]].mean(0)
        while (up := parents[bone]) >= 0 and up not in carries:
            if np.linalg.norm(nose - self.at[up]) > near:
                break
            bone = up
        return bone

    def treads(self, ahead):
        """Which way feet on the ground go in the clip that moves them most, seen along `ahead`."""
        best, out = 0.0, 1.0
        for c in self.raw:
            for _, foot, sole in self.legs:
                n = self.tree.nodes[foot]
                own = moved(np.linalg.inv(self.ref[n]), sole)
                p = moved(c.world[:, n], own)
                low = p[:, 1] < np.percentile(p[:, 1], 30)
                v = np.gradient(p @ ahead)[low]
                if len(v) and abs(np.median(v)) > best:
                    best, out = abs(np.median(v)), -np.sign(np.median(v))
        return out

    def turn_and_size(self, height, words):
        """Turns the creature so that it looks along z, and gives it the size that it should have."""
        a = np.arctan2(self.ahead[0], self.ahead[2])
        near = np.round(a / (np.pi / 2)) * np.pi / 2
        a = near if abs(a - near) < np.radians(8) else a
        c, s = np.cos(-a), np.sin(-a)
        turn = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        pos = self.pos @ turn.T
        whole = np.ptp(pos[:, 1])
        trunk = self.at[self.legs[0][0]] if self.legs else self.pos.mean(0)
        fronts = max((self.at[top] @ self.ahead, top) for top, _, _ in self.legs)[1] if self.legs else None
        back = self.main == fronts if fronts is not None and (self.main == fronts).any() else np.ones(len(pos), bool)
        shoulder = float(np.percentile(pos[back, 1], 95) - pos[:, 1].min()) if fronts is not None else whole
        named = next(((p.search(words).group(1), high) for p, high in SIZES if p.search(words)), None)
        if height:
            by, self.how_size = height / whole, f"it is {height} m high, as asked for"
        elif named and not 0.8 < shoulder / named[1] < 1.25:
            by, self.how_size = named[1] / shoulder, f"it is made as large as a {named[0].lower()}, with shoulders {named[1]} m above the ground, since its file has them at {shoulder:.2f}. Give height= for its whole height in meters"
        elif named or 0.05 < whole < 6:
            by, self.how_size = 1.0, f"it is {whole:.2f} m high, as its file says. Give height= for another size"
        else:
            by, self.how_size = 1.0 / whole, "its file says nothing useful about its size, so it is 1 m high. Give height= for another one"
        soles = np.array([x for _, _, x in self.legs]) @ turn.T if self.legs else pos
        to = np.eye(4)
        to[:3, :3] = turn * by
        middle = (soles.min(0) + soles.max(0)) / 2
        to[:3, 3] = -by * np.array([middle[0], pos[:, 1].min(), middle[2]])
        self.to = to
        self.by = by
        # The mesh as it hangs on its bones at rest: where the reference has it.
        nodes = self.tree.nodes
        self.rest = rigid(to @ np.array([self.ref[n] @ self.back[n] @ self.every[n] for n in nodes]))
        self.rest[:, :3, 3] = self.with_joints(self.rest[:, :3, 3])
        self.pos = self.skin_at(np.array([self.ref[n] for n in nodes]))
        self.height = float(np.ptp(self.pos[:, 1]))
        self.shoulder = shoulder * by
        at = self.rest[:, :3, 3]
        legs, middle = [], at[[top for top, _, _ in self.legs], 2].mean() if self.legs else 0
        for k in range(0, len(self.legs), 2):
            pair = [(*joints_of(self.tree, top, foot, at), foot, sole) for top, foot, sole in self.legs[k : k + 2]]
            forward = -1 if len(self.legs) > 2 and at[self.legs[k][0], 2] > middle else 1
            fits = [bent(joints, at, forward) for _, joints, _, _ in pair]
            n = min(len(f) for f in fits)
            which = int(np.argmax(fits[0][:n] + fits[1][:n])) if n else -1
            for bones, joints, foot, sole in pair:
                own = np.linalg.inv(self.rest[foot])[:3, :3] @ (moved(to, sole) - at[foot])
                legs.append(Leg(bones, joints[which : which + 3] if n else None, own))
        # From the front to the back, and the left one of each pair first.
        order = sorted(range(0, len(legs), 2), key=lambda k: -(moved(to, self.legs[k][2]) + moved(to, self.legs[k + 1][2]))[2])
        out, tops = [], []
        for k in order:
            pair = sorted((k, k + 1), key=lambda j: -moved(to, self.legs[j][2])[0])
            out += [legs[j] for j in pair]
            tops.append(self.legs[k][0])
        self.legs, self.tops = out, tops
        self.chest, self.hips = (tops[0], tops[-1]) if tops else (self.tree.path(self.head)[-1],) * 2
        self.spine = self.tree.between(self.hips, self.chest)
        # What the legs hang on is no part of the neck.
        carries = {b for leg in self.legs for b in self.tree.path(leg.bones[-1])}
        self.neck = [b for b in self.tree.between(self.chest, self.head) if b != self.head and b not in carries]
        first = [b for b in self.tail if self.tree.parents[b] not in self.tail]
        self.tail = sorted(self.tail) if first else []

    def skin_at(self, worlds):
        m = np.einsum("ab,nbc,ncd->nad", self.to, worlds, self.back[self.tree.nodes])
        top = np.argsort(-self.weights, 1)[:, :4]
        w = np.take_along_axis(self.weights, top, 1)
        w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
        whole = np.einsum("nk,nkab->nab", w, m[top])
        nor = np.einsum("nab,nb->na", whole[:, :3, :3], self.body.nor)
        self.nor = nor / np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
        return moved(whole, self.body.pos)

    def take_clips(self):
        """Puts the clips on the bones of the creature, tells what each one does, and measures those that walk."""
        nodes, ref = self.tree.nodes, np.array([self.ref[n] for n in self.tree.nodes])
        off = np.linalg.inv(self.to @ ref) @ self.rest
        self.clips = []
        for c in self.raw:
            at = rigid(np.einsum("ab,fnbc,ncd->fnad", self.to, c.world[:, nodes], off))
            if np.ptp(at[:, :, :3, 3], axis=0).max() < 0.002 * self.height and len(self.raw) > 1 and role_of(c.name) not in ("idle", "sit", "lie", "sleep"):
                continue
            self.clips.append(Movement(self, c.name, c.seconds, at))
        taken = {}
        for m in self.clips:
            n = taken.get(m.role, 0) + 1
            taken[m.role] = n
            m.label = m.role if n == 1 else f"{m.role}_{n}"


class Movement:
    """A clip on the bones of a creature. `at` has a matrix for each moment and each bone."""

    def __init__(self, own, name, seconds, at):
        self.own, self.name, self.at = own, name, at
        self.role, self.by_name = role_of(name), True
        self.speed, self.lead, self.strides = 0.0, 0.0, np.zeros(1)
        fps = (len(at) - 1) / seconds
        hips = at[:, own.hips, :3, 3]
        way = (hips[-1] - hips[0]) * [1, 0, 1]
        far = float(np.linalg.norm(way))
        self.goes = far > 0.3 * own.shoulder and self.role not in ("attack", "jump", "roll", "die")
        if self.goes:
            at[:, :, :3, 3] -= np.linspace(0, 1, len(at))[:, None, None] * way
        soles = self.soles()
        if self.role is None:
            self.role, self.by_name = self.by_movement(soles, far, seconds), False
        gait = self.role in GAITS and own.legs
        if gait:
            first, last = self.cycle(soles, fps)
            at = self.at = at[first : last + 1]
            soles = soles[first : last + 1]
        if own.legs and self.role not in ("fly", "glide", "swim", "jump"):
            down = np.percentile(soles[:, :, 1].min(1), 20)
            at[:, :, 1, 3] -= down
            soles[:, :, 1] -= down
        middle = at[:, own.hips, :3, 3].mean(0) - own.rest[own.hips, :3, 3]
        if self.role in LOOPS:
            at[:, :, 0, 3] -= middle[0]
            at[:, :, 2, 3] -= middle[2]
        self.seconds = (len(at) - 1) / fps
        # A short clip that sits or lies down ends there.
        settles = self.role in ("sit", "lie", "sleep") and self.seconds < 2.5
        self.loops = self.role in LOOPS and not settles
        if self.loops:
            self.close()
        if gait:
            self.measure(self.soles(), fps)

    def soles(self):
        return np.stack([moved(self.at[:, leg.bones[-1]], leg.sole) for leg in self.own.legs], 1) if self.own.legs else np.zeros((len(self.at), 0, 3))

    def by_movement(self, soles, far, seconds):
        own = self.own
        if not own.legs:
            return "swim" if not own.wings else "fly"
        swing = float(np.median(np.ptp(soles[:, :, 2], axis=0))) / own.shoulder
        head = self.at[:, own.head, 1, 3].mean() / max(own.rest[own.head, 1, 3], 1e-6)
        hips = self.at[:, own.hips, 1, 3].mean() / max(own.rest[own.hips, 1, 3], 1e-6)
        if hips < 0.6:
            return "lie"
        if swing > 0.25 and seconds < 8:
            down = np.mean(soles[:, :, 1] < soles[:, :, 1].min(0) + 0.05 * own.shoulder)
            return "run" if down < 0.42 or seconds < 0.75 else "walk"
        return "eat" if head < 0.5 else "idle"

    def cycle(self, soles, fps):
        """The first and the last moment of one round of all feet."""
        x = (soles - soles.mean(0)).reshape(len(soles), -1)
        n = len(x) - 1
        size = np.sqrt((x**2).mean()) + 1e-9
        off = [np.sqrt(((x[k:] - x[: len(x) - k]) ** 2).mean()) / size if 0 < k < n else 9.0 for k in range(n)]
        least = int(0.25 * fps)
        ends = np.sqrt(((x[-1] - x[0]) ** 2).mean()) / size
        for k in range(least, n - 2):
            if off[k] < 0.22 and off[k] <= min(off[max(k - 3, least) : k + 4]) and off[k] < ends + 0.12:
                return 0, k
        return 0, n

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

    def measure(self, soles, fps):
        """How fast the ground goes by under the feet, and when the left hind foot comes down."""
        own = self.own
        v = np.diff(soles[:, :, 2], axis=0) * fps
        low = np.maximum(soles[1:, :, 1], soles[:-1, :, 1])
        speeds = []
        for leg in range(soles.shape[1]):
            # A foot that carries weight goes back, and one that swings goes ahead.
            down = (v[:, leg] < 0) & (low[:, leg] < low[:, leg].min() + 0.3 * np.ptp(low[:, leg]))
            if down.sum() > 1:
                speeds.append(np.percentile(-v[down, leg], 60))
        self.speed = max(float(np.median(speeds)), 0.05) if speeds else 0.0
        hind = soles[:, -2 if soles.shape[1] > 1 else 0, 2]
        self.lead = float(np.argmax(hind[:-1])) / max(len(hind) - 1, 1)
        # How far the feet slip while they are down, beside the ground below them.
        self.strides = np.ptp(soles[:, :, 2], axis=0)
