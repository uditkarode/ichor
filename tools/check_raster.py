"""Check the Vulkan graphics pipeline on the installed driver, without game assets.

Run python3 tools/check_raster.py from the repository root after building Ichor.
Set VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation to check the Vulkan calls.
"""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_tracing import scene


def check(folder):
    scene(folder, "indices")  # Both 16-bit and 32-bit indices.
    day, night = folder / "day.png", folder / "night.png"
    commands = [
        "state", "step frames=3", f"shot out={json.dumps(str(day))}", "pick",
        "set look=night", "set upscale=2", "step frames=2", "state",
        f"shot out={json.dumps(str(night))}", "pick", "bench frames=12", "quit",
    ]
    script = folder / "run.txt"
    script.write_text("\n".join(commands) + "\n")
    run = subprocess.run([
        "./build/ichor", "serve", f"name=raster{os.getpid()}", "people=0",
        f"scene={folder}/scene.gltf", "size=960x540", "light=raster",
        "without=window", f"run={script}",
    ], capture_output=True, text=True)
    log = run.stderr + run.stdout
    if run.returncode or "Validation Error" in log or "VUID-" in log or "SYNC-HAZARD" in log:
        raise SystemExit(log)
    replies = [json.loads(line) for line in run.stdout.splitlines()]
    assert len(replies) == len(commands), log
    for command, reply in zip(commands, replies):
        assert reply["ok"], (command, reply)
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


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        check(Path(folder))
