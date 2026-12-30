"""Makes a plain body in Blender with everything that `ichor add character` reads: an armature with the bones of VRM 1.0 in a T-pose, skin that
hangs on them, shapes for the face, and materials that say what they are. It is a beginning for a body of your own, whose shape then takes
the place of this one.

Run it with: blender -b --python tools/blender_body.py -- OUT.glb [OUT.blend]
"""
import math
import pathlib
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

# Where each joint is, in meters, with x to the left of the body, y up and z ahead, and the one that it hangs on. Those of the left side
# have a twin on the right one.
MIDDLE = {"hips": (None, (0, 0.95, 0)), "spine": ("hips", (0, 1.05, 0.0)), "chest": ("spine", (0, 1.18, -0.01)), "upperChest": ("chest", (0, 1.30, -0.02)), "neck": ("upperChest", (0, 1.47, -0.02)), "head": ("neck", (0, 1.56, 0.0))}
LEFT = {
    "Eye": ("head", (0.032, 1.65, 0.072)), "Shoulder": ("upperChest", (0.03, 1.42, -0.01)), "UpperArm": ("Shoulder", (0.17, 1.43, -0.02)), "LowerArm": ("UpperArm", (0.44, 1.43, -0.02)), "Hand": ("LowerArm", (0.69, 1.43, -0.02)),
    "UpperLeg": ("hips", (0.09, 0.93, 0)), "LowerLeg": ("UpperLeg", (0.09, 0.50, 0.01)), "Foot": ("LowerLeg", (0.09, 0.09, -0.02)), "Toes": ("Foot", (0.09, 0.025, 0.11)),
    "ThumbMetacarpal": ("Hand", (0.71, 1.42, 0.005)), "ThumbProximal": ("ThumbMetacarpal", (0.735, 1.415, 0.03)), "ThumbDistal": ("ThumbProximal", (0.76, 1.415, 0.055)),
}  # fmt: skip
for _k, _f in enumerate(("Index", "Middle", "Ring", "Little")):
    _way = [(0.78 + 0.028 * j - 0.004 * abs(_k - 1), 1.43, 0.008 - 0.02 * _k) for j in range(3)]
    LEFT |= {f"{_f}Proximal": ("Hand", _way[0]), f"{_f}Intermediate": (f"{_f}Proximal", _way[1]), f"{_f}Distal": (f"{_f}Intermediate", _way[2])}
# Where bones end that no other one goes on from.
ENDS = {"head": (0, 1.78, 0.0), "Eye": (0.032, 1.65, 0.1), "Toes": (0.09, 0.02, 0.19), "ThumbDistal": (0.782, 1.415, 0.077)} | {f"{f}Distal": (0.862 - 0.004 * abs(k - 1), 1.43, 0.008 - 0.02 * k) for k, f in enumerate(("Index", "Middle", "Ring", "Little"))}
# The bone that each of these points to. Others point to the one that hangs on them.
NEXT = {"hips": "spine", "spine": "chest", "chest": "upperChest", "upperChest": "neck", "neck": "head", "Hand": "MiddleProximal"}
# How thick the body is around each bone, in meters across and deep, at its beginning and its end.
THICK = {
    "hips": ((0.16, 0.115), (0.138, 0.098)), "spine": ((0.153, 0.113), (0.15, 0.11)), "chest": ((0.15, 0.11), (0.165, 0.115)), "upperChest": ((0.165, 0.115), (0.075, 0.07)), "neck": ((0.056, 0.058), (0.052, 0.055)), "head": ((0.055, 0.07), (0.035, 0.045)),
    "Shoulder": ((0.05, 0.06), (0.058, 0.06)), "UpperArm": ((0.055, 0.055), (0.04, 0.04)), "LowerArm": ((0.04, 0.04), (0.027, 0.022)), "Hand": ((0.018, 0.028), (0.014, 0.042)),
    "UpperLeg": ((0.085, 0.09), (0.056, 0.058)), "LowerLeg": ((0.056, 0.058), (0.037, 0.04)), "Foot": ((0.04, 0.045), (0.045, 0.028)), "Toes": ((0.045, 0.026), (0.032, 0.016)),
}  # fmt: skip
MATERIALS = {
    "skin": ((0.55, 0.33, 0.23), 0.5, {"is": "skin"}), "eyes": ((0.12, 0.07, 0.04), 0.1, {"is": "eyes"}),
    "shirt": ((0.12, 0.2, 0.34), 0.9, {"is": "cloth", "fabric": "jersey", "threads": "hang"}), "trousers": ((0.05, 0.07, 0.13), 0.9, {"is": "cloth", "fabric": "denim", "threads": "hang"}), "shoes": ((0.1, 0.05, 0.03), 0.5, {"is": "cloth", "fabric": "leather", "threads": "hang"}),
}  # fmt: skip
WEARS = {"hips": "trousers", "spine": "shirt", "chest": "shirt", "upperChest": "shirt", "Shoulder": "shirt", "UpperArm": "shirt", "UpperLeg": "trousers", "LowerLeg": "trousers", "Foot": "shoes", "Toes": "shoes"}


def blender(p):
    """Blender has z up, and a body looks along -y there. Its export for glTF turns that to y up and +z."""
    return Vector((p[0], -p[2], p[1]))


def bones():
    """Each bone with the one that it hangs on, where it begins and ends, and its name without the side."""
    out = {b: (up, at, ENDS.get(b) or MIDDLE[NEXT[b]][1], b) for b, (up, at) in MIDDLE.items()}
    for side, x in (("left", 1), ("right", -1)):
        turned = lambda p: (p[0] * x, p[1], p[2])
        for b, (up, at) in LEFT.items():
            end = ENDS.get(b) or LEFT[NEXT.get(b) or next(c for c, (u, _) in LEFT.items() if u == b)][1]
            out[f"{side}{b}"] = (up if up in MIDDLE else f"{side}{up}", turned(at), turned(end), b)
    return out


def armature():
    data = bpy.data.armatures.new("Bones")
    rig = bpy.data.objects.new("Bones", data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (up, at, end, _) in bones().items():
        b = data.edit_bones.new(name)
        b.head, b.tail = blender(at), blender(end)
        if up:
            b.parent = data.edit_bones[up]
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def tube(mesh, at, end, thick, rings=7, around=20):
    """A round piece from one place to another, closed at both ends. Returns its corners with how far along they are."""
    at, end = blender(at), blender(end)
    way = (end - at).normalized()
    # Its ends reach into the pieces beside it, so that none of them shows a gap when it bends.
    at, end = at - way * thick[0][1] * 0.6, end + way * thick[1][1] * 0.6
    # One side goes across the body, so that the other one is how deep it is.
    across = Vector((1, 0, 0)) if abs(way.x) < 0.7 else Vector((0, 0, 1))
    deep = way.cross(across).normalized()
    across = deep.cross(way).normalized()
    out, loops = [], []
    for r in range(rings + 1):
        t = r / rings
        # Ends are round.
        round_ = 1 - max(abs(2 * t - 1) - 0.8, 0) / 0.2 * 0.35
        a, d = (thick[0][k] * (1 - t) + thick[1][k] * t for k in (0, 1))
        loop = [mesh.verts.new(at.lerp(end, t) + (across * math.cos(w) * a + deep * math.sin(w) * d) * round_) for w in (2 * math.pi * k / around for k in range(around))]
        loops.append(loop)
        out += [(v, t) for v in loop]
    faces = [mesh.faces.new((a[k], a[(k + 1) % around], b[(k + 1) % around], b[k])) for a, b in zip(loops, loops[1:]) for k in range(around)]
    faces += [mesh.faces.new(reversed(loops[0])), mesh.faces.new(loops[-1])]
    return out, faces


def ball(mesh, middle, size):
    made = bmesh.ops.create_uvsphere(mesh, u_segments=24, v_segments=16, radius=1.0, matrix=Matrix.Translation(blender(middle)) @ Matrix.Diagonal((size[0], size[2], size[1], 1)))
    return made["verts"], list({f for v in made["verts"] for f in v.link_faces})


def body(rig):
    """One mesh, whose corners hang on the bones, half and half where two of them meet."""
    mesh, all_ = bmesh.new(), bones()
    weights = mesh.verts.layers.deform.verify()
    data = bpy.data.meshes.new("Body")
    obj = bpy.data.objects.new("Body", data)
    bpy.context.collection.objects.link(obj)
    group = {b: obj.vertex_groups.new(name=b).index for b in all_}
    slot = {}
    for name, (color, rough, says) in MATERIALS.items():
        m = bpy.data.materials.new(name)
        shader = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = (*color, 1), rough
        # Custom properties of a material become its extras in glTF.
        for k, v in says.items():
            m[k] = v
        slot[name] = len(data.materials)
        data.materials.append(m)
    for b, (up, at, end, kind) in all_.items():
        if kind == "Eye":
            verts, faces = ball(mesh, at, (0.013, 0.013, 0.013))
            shares = [(v, 0.5) for v in verts]
        elif kind == "head":
            verts, faces = ball(mesh, (0, 1.665, 0.0), (0.075, 0.118, 0.095))
            shares = [(v, 0.5) for v in verts]
        else:
            finger = 0.009 if "Thumb" not in kind else 0.011
            shares, faces = tube(mesh, at, end, THICK.get(kind, ((finger, finger), (finger * 0.85, finger * 0.85))))
        for f in faces:
            f.material_index, f.smooth = slot["eyes" if kind == "Eye" else WEARS.get(kind, "skin")], True
        for v, t in shares:
            # The skin at a joint goes with both of its bones.
            much = max(0.5 - t / 0.3, 0) if up and kind not in ("head", "Eye", "UpperLeg", "Shoulder") else 0
            v[weights][group[b]] = 1 - much
            if much:
                v[weights][group[up]] = much
    layout = mesh.loops.layers.uv.new("UVMap")
    for f in mesh.faces:
        for corner in f.loops:
            p = corner.vert.co
            corner[layout].uv = (math.atan2(p.x, -p.y) / (2 * math.pi) + 0.5, p.z / 1.8) if abs(p.x) < 0.17 else (p.y + 0.5, abs(p.x) / 1.8)
    mesh.to_mesh(data)
    obj.parent = rig
    obj.modifiers.new("Bones", "ARMATURE").object = rig
    return obj


def shapes(obj):
    """Shapes with the names of VRM 1.0 for the face: each says where corners go when an eye shuts or the mouth moves."""
    obj.shape_key_add(name="Basis")
    head = [v for v in obj.data.vertices if v.co.z > 1.55 and v.co.y < -0.03 and any(obj.vertex_groups[g.group].name == "head" for g in v.groups)]
    for name, moves in {
        "blinkLeft": lambda p: (0, 0, -0.012 * near(p, (0.032, 1.668), 0.022)), "blinkRight": lambda p: (0, 0, -0.012 * near(p, (-0.032, 1.668), 0.022)),
        "aa": lambda p: (0, 0.004 * near(p, (0, 1.585), 0.045), -0.02 * near(p, (0, 1.585), 0.045)),
        "mouthSmileLeft": lambda p: (0.004 * near(p, (0.025, 1.605), 0.018), 0, 0.008 * near(p, (0.025, 1.605), 0.018)), "mouthSmileRight": lambda p: (-0.004 * near(p, (-0.025, 1.605), 0.018), 0, 0.008 * near(p, (-0.025, 1.605), 0.018)),
    }.items():  # fmt: skip
        key = obj.shape_key_add(name=name)
        for v in head:
            key.data[v.index].co = v.co + Vector(moves(v.co))


def near(p, middle, far):
    """1 at a place of the face and 0 from so far away on."""
    return max(1 - math.hypot(p.x - middle[0], p.z - middle[1]) / far, 0)


def main():
    out = [pathlib.Path(a).resolve() for a in sys.argv[sys.argv.index("--") + 1 :]] if "--" in sys.argv else []
    if not out:
        sys.exit("Say where the body goes: blender -b --python tools/blender_body.py -- OUT.glb [OUT.blend]")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = armature()
    shapes(body(rig))
    bpy.ops.object.select_all(action="SELECT")
    if len(out) > 1:
        bpy.ops.wm.save_as_mainfile(filepath=str(out[1]))
    # With custom properties, the materials say what they are.
    bpy.ops.export_scene.gltf(filepath=str(out[0]), export_format="GLB", use_selection=True, export_extras=True, export_morph=True, export_skins=True, export_animations=False, export_yup=True)


main()
