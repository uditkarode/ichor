"""Moves chairs back until nobody's back goes through theirs."""
import numpy as np

import chairs
import people
import poses
from pack import load_gltf
from shapes import turn_y


def body(folder, person):
    """The points of someone's body and clothes in the world, at the moment of their pose."""
    name = person["figure"]
    # Figures that only this scene needs are in its own folder, the others where every scene finds them.
    home = next(f for f in (folder, people.ROOT / "assets/people") if (f / name).exists())
    g, _, read = load_gltf(home / name / f"{name}.gltf")
    clip = poses.Clip(folder / "clips" / f"{person['clip']}.gltf")
    pose = poses.Body(clip, [int(np.argmin(np.abs(clip.times - person["time"])))])
    skin = g["skins"][0]
    bones = np.zeros((len(skin["joints"]), 3, 4))
    for bone, j, bind in zip(bones, skin["joints"], read(skin["inverseBindMatrices"]).reshape(-1, 4, 4)):
        j = g["nodes"][j]["name"]
        bone[:] = np.c_[pose.facing(j).as_matrix()[0], pose[j][0]] @ bind.T
    out = []
    for p in g["meshes"][0]["primitives"]:
        m = g["materials"][p["material"]]
        if "layer" not in m.get("extras", {}):
            raise SystemExit(f"{home / name / name}.gltf does not say in the `layer` of its material {m['name']} what it is a layer of. Make the figure again")
        if m["extras"]["layer"] in ("hair", "strands"):
            continue
        pos, joints, weights = (read(p["attributes"][k]).astype(np.float64) for k in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
        by = bones[joints.astype(int)]
        parts = np.einsum("nkij,nj->nki", by[..., :3], pos) + by[..., 3]
        out.append((parts * (weights / weights.sum(1, keepdims=True))[..., None]).sum(1))
    _, _, to_world = poses.to_rig(person["pose"])
    return to_world(np.concatenate(out))


def clear(folder, person, place, space=0.006):
    """`place` is x, z and heading of a chair. Gives the same behind who sits there, with a little space."""
    if not person["pose"]:
        return place
    x, z, turn = place
    p = (body(folder, person) - (x, 0, z)) @ turn_y(turn) - chairs.BACK
    across, up, behind = p[:, 0], p @ chairs.UP_BACK, p @ chairs.BEHIND + chairs.CURVE * p[:, 0] ** 2
    near = (np.abs(across) < 0.15) & (up > -0.26) & (up < 0.17)
    if not near.any():
        return place
    # A few points of loose cloth may touch the weave.
    back = float(np.clip(np.quantile(behind[near], 0.998) - chairs.FRONT + space, 0, 0.16))
    a = np.radians(turn)
    return x - back * np.sin(a), z + back * np.cos(a), turn
