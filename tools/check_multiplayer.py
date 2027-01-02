"""Check the public local runner against a minimal native Blood client."""

import json
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "build" / ("ichor.exe" if os.name == "nt" else "ichor")
GAME = """\
namespace project

@derive(std.Json) pub struct State {
    ready: u64 = 0
    privateUpdates: u64 = 0
    stored: u64 = 0
    pressed: bool = false
    received: bool = false
    visible: bool = false
}

pub fn game() -> ichor.game.Game<State> {
    ichor.game.Game<State> {
        title: "local-test", state: State {}, tick, event: .Some(event), inspect: .Some(inspect)
        places: [ichor.game.Place { name: "empty", base: ichor.game.flat(), navigation: false }]
    }
}

fn event(mut s: State, mut w: ichor.game.World, move e: ichor.multiplayer.Event) {
    if e.kind == "ready" {
        s.ready += 1
        let _ = w.storage.write("peer", e.peer)
    }
    if e.kind == "message" && e.stream == 5 && e.binary && e.bytes == [0, 255, 10] { s.received = true }
    if e.kind == "state" && e.target != 0 {
        s.privateUpdates += 1
        if w.network.get(e.key, e.peer, e.target) is .Some(r) {
            s.visible = r.batch == e.batch && e.target == w.network.peer
        }
    }
}

fn tick(mut s: State, mut w: ichor.game.World) {
    if w.input.pressed("f") {
        s.stored = w.storage.read<u64>("peer") ?? 0
        s.pressed = w.network.send(ichor.multiplayer.Message { stream: 5, bytes: .Some([0, 255, 10]) })
    }
}

fn inspect(s: State, w: ichor.game.World) -> str { std.json.encode(s) }
"""


def check(root, host, steps, failure=False):
    scenario = "".join(json.dumps(step) + "\n" for step in steps)
    file = root / "steps.jsonl"
    file.write_text(scenario)
    private = root / "credentials.json"
    private.write_text('{"bob":"local-credential-do-not-log"}')
    command = [
        str(ENGINE), "local", f"game={root / 'client'}", "clients=alice,bob,cy",
        f"host={host}", f"credentials={private}", "capture=1", "run=-" if failure else f"run={file}",
    ]
    env = dict(os.environ, TMPDIR=str(root), TEMP=str(root), TMP=str(root))
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    result = subprocess.run(command, cwd=ROOT, env=env, input=scenario if failure else "",
                            text=True, capture_output=True, timeout=75)
    assert "local-credential-do-not-log" not in result.stdout + result.stderr
    reports = [json.loads(line) for line in result.stdout.splitlines()]
    assert result.returncode == int(failure), (result.stderr, reports[-1:])
    assert len(reports) == len(steps) + 1, (result.stderr, reports[-1:])
    assert all(r["ok"] for r in reports[:-1])
    assert not list(root.glob("ichor-local*")), "local save folders left behind"
    assert not (root / "client/out/player").exists()
    assert not (root / "client/out/agent").exists()
    return reports


def main():
    with tempfile.TemporaryDirectory(prefix="ichor-check-") as folder:
        root = Path(folder)
        client = root / "client"
        client.mkdir()
        (client / "game.blood").write_text(GAME)
        # Let the first build take as long as the local toolchain needs.
        subprocess.run([str(ENGINE), "build", f"game={client}"], cwd=ROOT, check=True)
        private = dict(owner="alice", target="bob", record="one")
        publish = dict(op="publish", client="alice", target="bob", key="one", datagram=True)
        steps = [
            dict(op="wait", client="bob", path="datagrams", equals=True),
            dict(op="do", client="alice", command="press f seconds=0.1"),
            dict(op="wait", client="alice", path="game.pressed", equals=True),
            dict(op="inspect", client="alice", path="game.stored"),
            dict(op="wait", client="bob", path="game.received", equals=True),
            dict(op="check", client="bob", path="game.stored", equals=0),
            dict(publish, data={"a": 1, "b": True}),
            dict(op="wait", client="bob", **private, equals={"b": True, "a": 1}),
            dict(op="check", client="bob", path="game.visible", equals=True),
            dict(op="mark", client="bob"),
            dict(publish, data=2),
            dict(op="wait", client="bob", event=dict(kind="state", peer="alice", key="one", datagram=True),
                 path="data", equals=2),
            dict(op="do", client="bob", command="emulate direction=download loss=1 seed=22"),
            dict(publish, data=3),
            dict(op="wait", client="bob", **private, equals=3),
            dict(op="do", client="bob", command="emulate"),
            dict(op="wait", client="cy", **private, exists=False, stable=0.1),
            dict(op="interrupt", client="bob"),
            dict(publish, data=4),
            dict(op="publish", client="cy", key="shared", data=42),
            dict(op="compare", client="alice", other="cy", owner="cy", record="shared"),
            dict(op="reconnect", client="bob"),
            dict(op="wait", client="bob", **private, equals=4),
            dict(op="check", client="bob", path="game.ready", equals=2),
            dict(op="do", client="bob", command="press f seconds=0.1"),
            dict(op="wait", client="bob", path="game.pressed", equals=True),
            dict(op="inspect", client="bob", path="game.stored"),
            dict(op="wait", client="cy", **private, exists=False, stable=0.1),
            dict(op="check", client="cy", path="game.privateUpdates", equals=0),
            dict(op="remove", client="alice", target="bob", key="one"),
            dict(op="compare", client="alice", other="bob", path="states"),
        ]
        results = check(root, "player", steps)
        assert results[-1]["ok"]
        for report in results[1:]:
            if report["op"] == "inspect" and steps[report["step"] - 1].get("path") == "game.stored":
                assert report["observed"]["value"] == results[0]["peers"][report["client"]]
        assert next(r for r in results if r.get("observed", {}).get("applied") == 1)["observed"]["counters"]["download"]["lost"] > 0

        # A missing value while disconnected cannot prove a private view.
        # The failing check must include the observation and stop the run.
        results = check(root, "dedicated", [
            dict(op="check", client="alice", path="hosting", equals=False),
            dict(op="interrupt", client="bob"),
            dict(op="wait", client="bob", **private, exists=False, timeout=0.12),
        ], failure=True)
        last = results[-1]
        assert last["step"] == 3 and last["client"] == "bob" and not last["ok"]
        assert not last["observed"]["available"] and "timed out" in last["why"]
        print("Passed native messaging, local input, storage, visibility, recovery, comparison and failure cleanup checks.")


if __name__ == "__main__":
    main()
