"""Speaks the Model Context Protocol with `ichor mcp` and checks what comes back.

    python3 tools/mcp_try.py [PROGRAM]

It uses a virtual display of its own, which ends with it.
"""

import base64
import json
import pathlib
import re
import struct
import subprocess
import sys
import time

PROGRAM = sys.argv[1] if len(sys.argv) > 1 else "./build/ichor"
NAME = "mcptry"


class Server:
    def __init__(self, *options):
        self.p = subprocess.Popen([PROGRAM, "mcp", f"name={NAME}", *options], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.next = 0

    def send(self, message):
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        self.p.stdin.flush()

    def ask(self, method, **params):
        self.next += 1
        self.send({"id": self.next, "method": method, "params": params})
        reply = json.loads(self.p.stdout.readline())
        assert reply["id"] == self.next, reply
        return reply

    def call(self, tool, **arguments):
        started = time.monotonic()
        result = self.ask("tools/call", name=tool, arguments=arguments)["result"]
        text = result["content"][0]["text"]
        print(f"{time.monotonic() - started:6.2f} s  {tool} {json.dumps(arguments)}\n          {text[:200]}")
        assert result.get("isError", False) == text.startswith('{"ok":false'), result
        return json.loads(text), result["content"][1:]

    def end(self):
        self.p.stdin.close()
        return self.p.wait(timeout=60)


def size_of(content):
    assert content["type"] == "image" and content["mimeType"] == "image/png"
    png = base64.b64decode(content["data"])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", png[16:24])


def ports_of(pid):
    out = subprocess.run(["lsof", "-a", "-p", str(pid), "-i", "-P", "-n"], capture_output=True, text=True).stdout
    return out.strip()


s = Server("size=1920x1080", "upscale=3")
hello = s.ask("initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "try", "version": "1"})["result"]
assert hello["protocolVersion"] == "2025-06-18" and "tools" in hello["capabilities"], hello
s.send({"method": "notifications/initialized"})
assert s.ask("ping")["result"] == {}

tools = {t["name"]: t for t in s.ask("tools/list")["result"]["tools"]}
print(len(tools), "tools:", " ".join(tools))
for name, tool in tools.items():
    schema = tool["inputSchema"]
    assert re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name) and schema["type"] == "object"
    for key, value in schema["properties"].items():
        assert re.fullmatch(r"[a-zA-Z0-9_.-]{1,64}", key) and value["type"] in ("string", "number", "array"), (name, key)
    assert set(schema.get("required", [])) <= set(schema["properties"])
assert "sun.height" in tools["set"]["inputSchema"]["properties"]
assert tools["person"]["inputSchema"]["required"] == ["index"]

# A wrong call is told apart before any display starts.
wrong, _ = s.call("shot", view="blue")
assert wrong["error"] == 'view cannot be "blue"' and "picture" in wrong["valid"]
assert "error" in s.call("step", count=4)[0]
assert "error" in s.ask("tools/call", name="dance", arguments={}) or s.call("dance")[0]["ok"] is False
assert s.ask("tools/dance")["error"]["code"] == -32601

state, _ = s.call("state")
assert (state["width"], state["height"]) == (1920, 1080)
print("network ports of the server:", ports_of(s.p.pid) or "none")
display = subprocess.run(["pgrep", "-f", f"serve name={NAME}"], capture_output=True, text=True).stdout.split()
print("network ports of the display:", [ports_of(p) for p in display if ports_of(p)] or "none")

s.call("look", x=-15.9, y=0.8, z=12.5)
shot, pictures = s.call("shot", frames=20, out="out/mcp try/one.png")
assert size_of(pictures[0]) == (1024, 576) and pathlib.Path(shot["path"]).is_absolute() and pathlib.Path(shot["path"]).exists()

# What find says about the picture, pick finds again there.
found, _ = s.call("find", name="vespa", count=1)
one = found["found"][0]
print("          the scooter is at", one.get("picture_x"), one.get("picture_y"), "of a picture 1024 wide")
picked, _ = s.call("pick", x=one["picture_x"], y=one["picture_y"])
assert picked["object_index"] == one["object_index"], picked

script = "restart\nthrow \"steel\" speed=16 up=2\nwait seconds=1\nstate"
first, _ = s.call("run", text=script)
second, _ = s.call("run", text=script)
places = [r["answers"][-1]["answer"]["things_at"] for r in (first, second)]
assert places[0] == places[1], places
print("          the same script twice gives the same world:", places[0])

watched, pictures = s.call("watch", within=3, count=3)
assert len(pictures) == len(watched["pictures"]) and all(size_of(p)[0] == 1024 for p in pictures)
s.call("save", file="out/mcp try/state.json")
s.call("press", keys=["w", "shift"], seconds=0.5)
s.call("load", file="out/mcp try/state.json")

# The display ends in the middle, and the next call starts another one.
s.call("run", text="quit")
assert s.call("state")[0]["frame"] == 0

assert s.end() == 0
for _ in range(100):
    left = subprocess.run(["pgrep", "-f", f"serve name={NAME}"], capture_output=True, text=True).stdout.split()
    if not left:
        break
    time.sleep(0.1)
assert not left, left
print("all as it should be")
