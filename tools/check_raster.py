"""Check the Vulkan graphics pipeline on the installed driver, without game assets.

Run python3 tools/check_raster.py from the repository root after building Ichor.
Set VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation to check the Vulkan calls.
"""
import json
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

from check_tracing import scene


def run_scene(folder, commands, size):
    script = folder / "run.txt"
    script.write_text("\n".join(commands) + "\n")
    run = subprocess.run([
        "./build/ichor", "serve", f"name=raster{os.getpid()}", "people=0",
        f"scene={folder}/scene.gltf", f"size={size}", "light=raster",
        "without=window", f"run={script}",
    ], capture_output=True, text=True)
    log = run.stderr + run.stdout
    if run.returncode or "Validation Error" in log or "VUID-" in log or "SYNC-HAZARD" in log:
        raise SystemExit(log)
    replies = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(replies) == len(commands), log
    for command, reply in zip(commands, replies):
        assert reply["ok"], (command, reply)
    return replies


def check(folder):
    scene(folder, "indices")  # Both 16-bit and 32-bit indices.
    day, night = folder / "day.png", folder / "night.png"
    commands = [
        "state", "step frames=3", f"shot out={json.dumps(str(day))}", "pick",
        "set look=night", "set upscale=2", "step frames=2", "state",
        f"shot out={json.dumps(str(night))}", "pick", "bench frames=12", "quit",
    ]
    replies = run_scene(folder, commands, "960x540")
    state, resized = replies[0], replies[7]
    assert state["light"] == "raster" and state["traced_width"] == 960, state
    assert resized["traced_width"] == 480 and resized["traced_height"] == 270, resized
    for pick in (replies[3], replies[9]):
        assert pick["object"] == "triangle1" and abs(pick["distance"] - 2.75) < 0.01, pick
    for shot, path in [(replies[2], day), (replies[8], night)]:
        assert path.stat().st_size > 0 and (shot["width"], shot["height"]) == (960, 540), shot
        assert 0.01 < shot["mean"] < 0.99, shot
    assert replies[8]["changed"] > 0.01, replies[8]
    bench = replies[10]
    assert {"shadow_map", "raster", "raster_picture"} <= bench["passes"].keys(), bench
    assert not any("trace" in name or "denoise" in name for name in bench["steps"]), bench
    print(f'{state["card"]} passed, {bench["mean_ms"]} ms per GPU frame at 480x270 input')


def visibility(folder):
    # Reuse the box from the generated room. Many small boxes are fully
    # hidden, one is behind the camera, and all can cast shadows.
    scene(folder, "room")
    path = folder / "scene.gltf"
    model = json.loads(path.read_text())

    def block(name, x, y, z, w, h, d):
        return dict(name=name, mesh=0, translation=[x, y + h / 2, z], scale=[w / 12, h / .2, d / 12])

    nodes = [block("wall", 0, 1.5, 2, 4, 3, .1), block("behind", 0, 1.5, 6, 1, 1, 1)]
    for i in range(81):
        nodes.append(block(f"small{i}", (i % 9 - 4) * .12, 1.5 + (i // 9 - 4) * .12, 0, .06, .06, .06))
    model["nodes"] = nodes
    model["scenes"] = [dict(nodes=list(range(len(nodes))))]
    path.write_text(json.dumps(model))
    commands = [
        "set eye.y=1.5", "look x=0 y=1.5 z=0", "bench frames=3", "pick",
        "set eye.z=1", "step frames=1", "pick", "bench frames=2",
        "set eye.z=4", "look x=0 y=1.5 z=6", "step frames=1", "pick",
        "set upscale=2", "look x=0 y=1.5 z=0", "bench frames=2", "pick", "quit",
    ]
    replies = run_scene(folder, commands, "962x542")
    for i, name in [(3, "wall"), (6, "small40"), (11, "behind"), (15, "wall")]:
        assert replies[i].get("object") == name, (commands[i], replies[i])
    for i in [2, 14]:
        stats = replies[i]["visibility"]
        assert stats["camera_triangles"] == 12 and stats["occluded_triangles"] == 81 * 12, stats
        assert stats["shadow_triangles"] == stats["reused_shadow_triangles"] == 83 * 12, stats
        assert "occlusion" in replies[i]["passes"] and "fixed_shadows" not in replies[i]["steps"], replies[i]
    assert replies[7]["visibility"]["camera_triangles"] > 12, replies[7]
    print("Occlusion, immediate reveal, camera reversal, cached shadows and odd-sized depth levels passed")


def levels(folder):
    # 16-bit box up close, a single wide-index triangle at a distance.
    # Both have the same front face depth and the same pick ID.
    scene(folder, "indices")
    path = folder / "scene.gltf"
    model = json.loads(path.read_text())
    lower = next(n["mesh"] for n in model["nodes"] if n["name"] == "triangle1")
    part = model["meshes"][lower]["primitives"][0]
    part["material"] = 0
    position = model["accessors"][part["attributes"]["POSITION"]]
    position.update(min=[-6, -.2, 6], max=[6, 0, 6])
    offset = model["bufferViews"][position["bufferView"]]["byteOffset"]
    with (folder / "scene.bin").open("r+b") as binary:
        binary.seek(offset)
        binary.write(struct.pack("<fff", -6, -.2, 6))
        binary.write(struct.pack("<fff", 6, -.2, 6))
        binary.write(struct.pack("<fff", 0, 0, 6) * (position["count"] - 2))
    transform = dict(translation=[0, 2.1, 0], scale=[.1, 6, .1])
    model["nodes"] = [
        dict(name="box", mesh=0, extensions={"MSFT_lod": {"ids": [1]}}, **transform),
        dict(name="lower", mesh=lower, **transform),
    ]
    model["scenes"] = [dict(nodes=[0])]
    model["extensionsUsed"] = ["MSFT_lod"]
    path.write_text(json.dumps(model))
    commands = ["set eye.y=1.5", "look x=0 y=1.5 z=0", "bench frames=2", "pick",
                "set eye.z=16", "bench frames=2", "pick", "set eye.z=4", "bench frames=2", "quit"]
    replies = run_scene(folder, commands, "960x540")
    for i, triangles in [(2, 12), (5, 1), (8, 12)]:
        stats = replies[i]["visibility"]
        assert stats["camera_triangles"] == triangles and stats["shadow_triangles"] == 12, stats
    for i, distance in [(3, 3.4), (6, 15.4)]:
        assert replies[i].get("object") == "box" and abs(replies[i]["distance"] - distance) < .01, replies[i]
    print("Rigid mesh LOD, mixed-width index selection and stable picking passed")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        check(Path(folder))
        visibility(Path(folder))
        levels(Path(folder))
