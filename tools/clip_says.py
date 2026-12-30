"""What a clip of people says about itself, in the `extras` of its animation: whose it is, what it does, how fast it goes, and when its
feet stand on the ground. pkg/people/cast.blood reads it, and all tools that write clips say it with `extras`."""
import numpy as np

from figure_read import Refused

VALUES = {
    "for": ("woman", "man", "all"), "way": ("arms", "low", "walks", "along", "up", "stays"),
    "holds": ("phone", "cup"), "at": ("fingers", "ear"), "looks": ("hand",), "speaks": (True,),
}  # fmt: skip
# Those that `hangs` can name.
HANDS = ("left", "right")
# A foot is on the ground from below the first of these heights on, in meters above where it is when it stands, until it is above the second.
LANDS, LIFTS = 0.02, 0.04
# It is off the ground as well when it goes faster over it than this, in meters a second, and half of the speed of the clip.
SLIDES = 0.6


def wrong_hangs(hangs, seconds):
    """Refusals for what is said about hands that hang in a clip that is `seconds` long: {"left": true, "right": [[0, 1.5], [2, 3]]}."""
    number = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    if not isinstance(hangs, dict) or any(k not in HANDS for k in hangs):
        return [Refused(f"hangs of a clip is {hangs!r}. It names the hands that hang beside the body or move freely around it", ('{"left": true, "right": [[0, 1.5]]}',))]
    wrong = []
    for hand, x in hangs.items():
        if isinstance(x, bool):
            continue
        free, right = -1, isinstance(x, list)
        for span in x if right else ():
            right = right and isinstance(span, list) and len(span) == 2 and all(map(number, span)) and max(free + 1e-9, 0) <= span[0] < span[1] <= seconds + 1e-3
            free = span[1] if right else free
        if not right:
            wrong.append(Refused(f"hangs of a clip is {x!r} for {hand}", ("true", "false", f"a list of [from, to] in seconds, each within the {seconds:.2f} s of the clip and beginning after the one before has ended")))
    return wrong


def extras(who, does, speed, loops, seconds, contacts, lead=None, **more):
    """The `extras` of a clip that is `seconds` long. `contacts` and `lead` are what the functions below measure, and `more` can have way,
    holds, at, looks, speaks and hangs. A hand that never hangs is left out."""
    wrong = []
    hangs = more.pop("hangs", None) or {}
    wrong += wrong_hangs(hangs, seconds)
    more["hangs"] = {k: x for k, x in hangs.items() if x} if not wrong else None
    out = {"for": who, "does": does, "speed": speed, "loops": loops, "contacts": contacts} | ({"lead": lead} if lead is not None else {}) | {k: v for k, v in more.items() if v}
    for k, v in out.items():
        if k in VALUES and v not in VALUES[k]:
            wrong.append(Refused(f"{k} of a clip is {v!r}", VALUES[k]))
        elif k not in VALUES and k not in ("does", "speed", "loops", "contacts", "lead", "hangs"):
            wrong.append(Refused(f"a clip has no field {k}", ("for", "does", "speed", "loops", "contacts", "lead", "hangs", *list(VALUES)[1:])))
    if not isinstance(does, str) or not does.strip():
        wrong.append(Refused('does of a clip has to say what someone does in it, such as "salutes with the right hand"'))
    if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not 0 <= speed < 20:
        wrong.append(Refused(f"speed of a clip is {speed!r}. It is in meters a second, and 0 for what stays", ("0 to 20",)))
    elif (speed > 0) != (lead is not None):
        wrong.append(Refused("a clip has lead when its speed is above 0, and only then"))
    if not isinstance(loops, bool):
        wrong.append(Refused(f"loops of a clip is {loops!r}", (True, False)))
    if set(contacts) != {"left", "right"} or any(not 0 <= a <= b <= seconds + 1e-4 for spans in contacts.values() for a, b in spans):
        wrong.append(Refused(f"contacts of a clip have to be spans within its {seconds} seconds, for left and right"))
    if "at" in out and out.get("holds") != "phone":
        wrong.append(Refused("a clip has at only with holds: phone"))
    if "holds" in out and "right" in out.get("hangs", ()):
        wrong.append(Refused(f"the right hand of a clip hangs, and holds a {out['holds']}"))
    if wrong:
        raise Refused(wrong[0].why, wrong[0].valid, all=wrong)
    return out


def contacts(toes, root, ball, times, speed, loops):
    """When each foot stands on the ground. `toes` has the places of the joints leftToes and rightToes for each moment, with the ground at
    y = 0 and ahead at +z, and `root` those of the body. `ball` is how high the joints are when the figure stands, and `times` the moments.
    `speed` is the one over the ground, which is 0 for someone who climbs."""
    # The engine takes the way out of a clip and lets the body go ahead by its speed.
    way = np.array([0, 0, speed]) * times[-1] - (root[-1] - root[0]) * [1, 0, 1] if speed > 0 else np.zeros(3)
    v = np.gradient(toes + way * (times / times[-1])[:, None, None], times, axis=0)
    fast = np.hypot(v[..., 0], v[..., 2]) > SLIDES + speed / 2 if speed > 0 else np.zeros(toes.shape[:2], bool)
    moment = lambda i: min(round(float(times[i]), 3), float(times[-1]))
    out = {}
    for k, side in enumerate(("left", "right")):
        high = toes[:, k, 1] - ball
        on, stands = False, np.zeros(len(times), bool)
        # What the end of a clip that loops leaves on the ground is there at its beginning.
        for _ in range(2 if loops else 1):
            for i in range(len(times)):
                on = (on or high[i] < LANDS) and high[i] <= LIFTS and not fast[i, k]
                stands[i] = on
        edges = np.flatnonzero(np.diff(np.concatenate([[0], stands.astype(int), [0]])))
        out[side] = [[moment(a), moment(b - 1)] for a, b in zip(edges[::2], edges[1::2])]
    return out


def lead(feet, times):
    """The moment at which the left foot is farthest ahead of the right one, before the end of the clip. `feet` has the places of leftFoot and
    rightFoot for each moment."""
    return round(float(times[np.argmax(feet[:-1, 0, 2] - feet[:-1, 1, 2])]), 3)
