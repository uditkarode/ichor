# Multiplayer from Blood

`ichor_multiplayer` is a standalone library. The server owns a listening socket and services it when you call `poll` or `pump`. No renderer, game assets, scripting runtime or background thread are required.

## Run the built-in host

From the workspace root with the pinned Blood compiler, run

```sh
blood build ichor.host.main --release -o build/ichor-host
build/ichor-host 127.0.0.1:9000 my-game/1
```

Clients call `multiplayer.join("127.0.0.1:9000", "my-game/1")`. To accept connections from other machines, bind a reachable interface or `0.0.0.0` and give clients the machine's reachable IP. Both ends accept IP literals with ports, including bracketed IPv6. The protocol name is a compatibility check. It defaults to the game title on the script side.

[The executable](../host/main.blood) runs `Server.pump()`. The same policy runs when a client calls `multiplayer.host` while playing.

- Messages go to the target peer or, for target zero, to all other connected peers.
- A published value belongs to the sending peer. Each update replaces its previous value for that key and target. The server sends public updates and removals to everyone, including the sender. A positive target sends them only to that peer.
- Each peer number identifies one connection to the session. Games decide what it represents. Peer zero is reserved for server-originated data.

The built-in host trusts peers to supply their own data. The transport uses ordered TCP with no encryption or account authentication. Use a trusted network or a protected tunnel. In particular, recipient filtering does not encrypt private data or reconnect tickets in transit.

## Write a server

[The host manifest](../host/package.blood) shows the only Ichor dependency you need in a workspace package.

```blood
Dep { name: "ichor_multiplayer", caps: [.Net, .Random] }
```

Call `ichor.multiplayer.Server.listen(address, protocol)?` with a `std.sys.SocketAddr`. Port zero requests a free port. Read `server.address` for the bound address and `defer server.close()` to release all sockets. For a custom server, replace the call to `pump` in the host loop with your own tick, for instance

```blood
fn tick(mut server: ichor.multiplayer.Server) needs { std.sys.Net, std.sys.Random } fails { ichor.multiplayer.Error } {
    for event in server.poll()? {
        if event.kind == "message" && event.data.as_str() == .Some("ping") {
            let _ = try server.send(event.peer, .Str { value: "pong" })
        }
    }
    server.flush()
}
```

`poll` handles connections and returns events in order per connection. It leaves all message and state requests to your code. Run simulation steps at your own cadence. `flush` tries to write queued replies immediately. The next poll also flushes. Handle a failed send to a departed peer without terminating the rest of the session.

| Operation | Meaning |
|---|---|
| `send(target, data)` | One-time message from the server. Zero reaches all connected peers. |
| `publish(target, key, data)` | Retain current state from the server. Zero makes it public. A peer number makes it private, including while disconnected. |
| `remove(target, key)` | Delete a server record in that scope. |
| `relay(event)` | Apply the built-in policy to a request you choose to accept. |

Data is a `std.json.Value`. Use `std.json.decode<T>(event.data.encode())` to parse a typed request and `std.json.Value.parse(std.json.encode(value))` to send a serializable Blood value. Validate the payload, requested target and timing before using them. Clients cannot assign themselves another sender's number.

For physics, add `Dep { name: "ichor_motion", caps: [.Fs, .Scheduler], allow_ffi: true }` and `Dep { name: "math", source: .Blood }` for vectors. Use `ichor.motion.Motion.empty()?`, `add_thing`, `step(seconds)` and `where_is(thing)` to simulate bodies without creating a scene. If you already have a scene, `Motion.new(scene, props, kinds, chairs)` also loads its collision geometry. The server chooses which results to publish. Neither path needs a window or TypeScript.

## Session lifetime

- `join` assigns a new peer number. `disconnect` keeps the peer and its records during `server.grace` (60 seconds by default). `resume` restores the same number. An explicit leave or expiry sends `leave` and removes owned and private records. `server.capacity` defaults to 64 including reserved peers.
- `message`, `state` and `remove` carry `peer`, `target`, `key` and `data`. `sent` is sender-supplied, `server` is stamped at the server and `received` is local. Each clock measures monotonic seconds with its own origin.
- The server sends the current connected peers and all visible records on each join or resume. A record is identified by `(peer, target, key)`. One-time messages have no history. The application owns any persistence beyond the running session.
- `Client.connect(address, protocol)` is the native client. Poll until `ready`. The complete snapshot precedes `ready` in the same batch. `disconnected` ends a connection. Use `reconnect()` on that client to retry with its in-memory ticket. `close()` leaves and frees it. Native client polling also needs `std.sys.Poll`.

A frame holds up to 256 KiB including the JSON envelope. Names and keys have a 256-byte limit. The session retains up to 4,096 records and 2 MiB total, with a 4 MiB pending write limit per connection. A slow peer that exceeds its queue is disconnected and can catch up from the latest snapshot. Split larger data across keys or send application-defined messages. TCP preserves order, so loss can delay later updates. The library never predicts, rewinds or advances game state on its own.
