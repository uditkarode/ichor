# Multiplayer from Blood

`ichor_multiplayer` is a standalone library. The server owns a listening socket and services it when you call `poll` or `pump`. A dedicated server can run with just this package. In a native game, `w.network` connects the same library to the game loop through a worker that owns the sockets.

## Run the built-in host

Build the standalone server with the workspace's Blood compiler. For plain TCP on loopback, run

```sh
blood build ichor.host.main --release -o build/ichor-host
build/ichor-host 127.0.0.1:9000 my-game/1
```

Clients call `w.network.join("127.0.0.1:9000", ichor.game.Connection { protocol: "my-game/1", secure: false })`. Plain TCP sends messages, private state and reconnect tickets unencrypted. Use it on a trusted link or behind a TLS proxy.

To accept connections from other machines, bind a reachable interface or `0.0.0.0` and give clients the machine's reachable name or IP. Both ends accept IP literals with ports, including bracketed IPv6. The protocol name is a compatibility check. Set `Game.protocol` or override it per connection. It defaults to the game title.

## Choose where to handle TLS

**Dedicated server.** Supply a leaf-first PEM certificate chain and a matching unencrypted PEM private key. Keep the key on the server and restrict access to the file. The host loads both at startup.

```sh
build/ichor-host 0.0.0.0:9000 my-game/1 --tls fullchain.pem privkey.pem
```

Clients use `w.network.join("192.0.2.1:9000", ichor.game.Connection { protocol: "my-game/1", server_name: "play.example.org" })`. The IP and port select the endpoint. The expected DNS name or IP must match the certificate's subject alternative names. Verification uses the client's system trust roots and wall clock. Failed verification ends the connection before sending any game data. Reconnects repeat verification.

For renewal on Linux and macOS, replace the two files and send `SIGHUP` to the dedicated host. Custom Blood servers can call `server.reload_tls(chain, key)` on any supported platform. The listener loads a new identity for future accepts. [AWS-LC connections inherit their settings when created](https://github.com/aws/aws-lc/blob/v5.19.0/include/openssl/ssl.h#L80-L86), so existing sessions and handshakes continue. Failure to read the files, a key mismatch or a leaf outside its validity period leaves the current identity active. This check cannot tell whether the replacement has the expected hostname or a chain your clients trust. Verify both from a client after deployment. Rotating the certificate preserves active sessions and reconnect tickets. If credentials were compromised, also revoke affected sessions.

**TCP proxy.** Run the plain loopback command above. Configure a [TCP proxy with TLS termination](https://docs.nginx.com/nginx/admin-guide/security-controls/terminating-ssl-tcp/) to forward the decrypted stream to `127.0.0.1:9000`. Call `w.network.join` with the public proxy address and its `server_name`. Manage certificate renewal at the proxy. Keep the plaintext backend private. Ichor sends its own framed protocol over TCP, so an HTTP-only proxy cannot forward it.

**Player host.** Call `w.network.host(address)`. After `ready`, share the host's reachable address and `w.network.invite` over a private, trusted channel. Clients call `w.network.join(address, ichor.game.Connection { invite })`. The invite holds a fresh public trust anchor and a random admission secret. The client sends the secret only after authenticating the host. Anyone with the invite can join. Each host generates a new identity in memory, valid for seven days. Restarting the host invalidates existing invites. Private keys and reconnect tickets stay in the network worker. The invite is excluded from recorded network events.

Both endpoints use the same [native adapter](secure.c) to AWS-LC for TLS 1.3. Blood downloads the [pinned static archives](package.blood) at build time. This path bypasses [Blood 0.0.30's experimental TLS implementation and bindings](https://github.com/anomalyco/blood/releases/tag/v0.0.30). Only a test uses its certificate generator. The adapter and Ichor's session protocol still need independent review. Neither endpoint automatically falls back to plaintext.

## Native game client

Set `event: .Some(on_event)` on `ichor.game.Game<State>`. Each update delivers queued events in game code before `tick`. This example uses an integer `State.peer` field.

```blood
fn on_event(mut s: State, mut w: ichor.game.World, move e: ichor.multiplayer.Event) {
    if e.kind == "ready" { s.peer = e.peer }
    if e.kind == "disconnected" { s.peer = 0 }
}

fn send_bytes(mut w: ichor.game.World, move bytes: Vec<u8>) -> bool {
    w.network.send(ichor.multiplayer.Message { stream: 5, bytes: .Some(move bytes) })
}
```

`host` and `join` default to TLS. Set `secure: false` on both sides for a plain link. `datagrams: true` requests an additional datagram path. `required: true` requires it. Check `w.network.mtu` before using `update`. Use `w.network.status`, `peer`, `peers`, `quality` and `now` for the local connection view. See [the game client](../game/network.blood) for options and signatures.

- A true return from a send accepts work into a bounded queue. Handle later `error` and `disconnected` events. `send` delivers reliable messages. `update` carries short-lived data. `publish` and `remove` change retained records. `transfer` returns an optional ID for a large payload.
- Read `w.network.get(key, owner, target)` while connected. The default owner and target select a public server record. A client publication uses its peer ID as owner. A private record uses the recipient as target.
- On synchronization, wait for `ready` to read the new view. Live `state` and `remove` handlers see the entire installed batch. `reconnect` uses the last complete checkpoint. `leave` clears the session. A connection switch inside a callback stops delivery of remaining events from that session.
- `ichor run` and replay consume supplied input without opening sockets. Use [local sessions](#running-local-sessions) for tests that need real peers.

## Built-in session behavior

[The executable](../host/main.blood) runs `Server.pump()`. By default, the same policy runs when a client calls `w.network.host` while playing.

- Messages go to the target peer or, for target zero, to all other connected peers.
- A published value belongs to the sending peer. Each update replaces its previous value for that key and target. The server sends public updates and removals to everyone, including the sender. A positive target sends them only to that peer.
- Each peer number identifies one member of the session across reconnects. Games decide what it represents. Peer zero is reserved for server-originated data.

The built-in host trusts peers to supply their own data. Account authentication and game-specific validation belong to your server.

## Write a server

[The host manifest](../host/package.blood) shows the single dependency. In `main`, wrap the lifetime of the server and its connections in `provide { ichor.multiplayer.Native }`. Both modes link the same library. Only the TLS listeners enable encryption.

```blood
Dep { name: "ichor_multiplayer", caps: [.Net, .Random, .Fs, .Clock], allow_ffi: true }
```

Choose a listener and the matching native client. The types below live in `ichor.multiplayer`.

For a hostname or an address with a port, use `Client.dial("play.example.org:9000", protocol, .Tls { name: "" })`. An empty name verifies the hostname or IP you dialed. Set an explicit name to verify a different certificate identity. The other modes are `.Trusted { name, roots }`, `.Invite { code }` and `.Plain`. System trust loading happens during construction. Poll to advance resolution, connection and handshakes. Use `disconnect` to cancel or `close` to release the client. A reconnect resolves the name again.

The [system resolver adapter](resolve.c) permits eight outstanding OS lookups per process. Cancellation detaches a still-running lookup until the OS returns. It retains no socket or game state. The client interleaves up to 16 IPv4 and IPv6 addresses and staggers pending attempts by [250 ms](https://www.rfc-editor.org/rfc/rfc8305.html#section-5), with at most four sockets in flight. Only the first connected socket proceeds to authentication. A certificate failure ends that attempt. The handshake deadline includes name resolution.

| Listener | Client |
|---|---|
| `Server.listen(address, protocol)` | `Client.connect(address, protocol)` |
| `Server.listen_tls(address, protocol, chain, key)` with PEM byte slices | `Client.connect_tls(address, protocol, name)` or `Client.connect_trusted(address, protocol, name, roots)` with a private `std.sys.RootSource` |
| `Server.listen_invite(address, protocol)` | `Client.connect_invite(address, protocol, server.invite)` |

Use a `std.sys.SocketAddr`. Port zero requests a free port. Read `server.address` for the bound address and `defer server.close()` to release sockets and TLS resources. For a custom server, replace `pump` in the host loop with your own tick, for instance

```blood
fn tick(mut server: ichor.multiplayer.Server) needs { std.sys.Net, std.sys.Random, ichor.multiplayer.Native } fails { ichor.multiplayer.Error } {
    for event in server.poll()? {
        if event.kind == "message" && event.data.as_str() == .Some("ping") {
            let _ = try server.send(event.peer, .Str { value: "pong" })
        }
    }
    server.flush()
}
```

`poll` handles connections and returns events in order per connection. It leaves all message and state requests to your code. Run simulation steps at your own cadence. `flush` tries to write queued replies immediately. The next poll also flushes. Handle a failed send to a departed peer without terminating the rest of the session.

Each listener accepts an optional final `backlog` argument. The default asks the OS to queue 512 connections awaiting acceptance. The [kernel can cap this request](https://man7.org/linux/man-pages/man2/listen.2.html). `server.aggregate.pending` separately limits accepted connections undergoing authentication, and `server.capacity` limits session membership.

| Operation | Meaning |
|---|---|
| `send(target, data)` | One-time message from the server. Zero reaches all connected peers. |
| `publish(target, key, data)` | Retain current state from the server. Zero makes it public. A peer number makes it private, including while disconnected. |
| `remove(target, key)` | Delete a server record in that scope. |
| `relay(event)` | Apply the built-in policy to a request you choose to accept. |

Data is a `std.json.Value`. Use `std.json.decode<T>(event.data.encode())` to parse a typed request and `std.json.Value.parse(std.json.encode(value))` to send a serializable Blood value. Validate the payload, requested target and timing before using them. Clients cannot assign themselves another sender's number.

For physics, add `Dep { name: "ichor_motion", caps: [.Fs, .Scheduler], allow_ffi: true }` and `Dep { name: "math", source: .Blood }` for vectors. Use `ichor.motion.Motion.empty()?`, `add_thing`, `step(seconds)` and `where_is(thing)` to simulate bodies without creating a scene. If you already have a scene, `Motion.new(scene, props, kinds, chairs)` also loads its collision geometry. The server chooses which results to publish. Both paths run headlessly.

## Reuse a server while playing

Build a single Blood program with a dedicated entry path and a player entry path. In `main`, check for one argument equal to `ichor.multiplayer.PLAYER_HOST`. In this mode, call `Server.for_player()` with `std.sys.Stdio` available. Otherwise, choose a dedicated listener as above. Both paths can run exactly the same simulation loop.

```blood
let server = if args.len() == 1 && args[0] == ichor.multiplayer.PLAYER_HOST {
    ichor.multiplayer.Server.for_player()?
} else {
    ichor.multiplayer.Server.listen_tls(address, protocol, chain, key)?
}
defer server.close()
while server.host_running() {
    tick(mut server)?
    std.sys.Clock.sleep(std.time.millis(2))
}
```

Set `server.approval` and other options before the first poll. The local player joins through the same connection and admission checks as any other client. A custom server chooses how to treat a host player. A player controls their own machine and can modify a bundled server. Keep dedicated keys and other service secrets off player machines.

Select the trusted executable explicitly at launch or pack time. Use a binary built for the target platform.

```sh
build/ichor play game=FOLDER server=build/my-server
build/ichor pack game=FOLDER for=windows server=build/my-server.exe
```

Ichor starts the process only when the game requests `w.network.host`. It sends the requested bind address, game protocol and transport choices through stdin. The helper opens the listener and replies on stdout with its assigned port and, for TLS, the invite. Reserve both streams for this exchange. Use stderr for diagnostics. Credentials go through the normal session handshake. A missing executable, invalid reply or startup taking over ten seconds fails the request. Ichor never substitutes the built-in forwarding policy on failure.

Leaving, switching sessions or closing the game closes stdin. Check `host_running()` regularly so the server can release resources. The engine allows up to half a second before forcibly ending an unresponsive child. A dedicated server's `host_running()` stays true, so use your own shutdown signal there. The [standalone host](../host/main.blood) includes both entry paths. To exercise a built host with the native integration tests, run `ICHOR_TEST_PLAYER_HOST="$PWD/build/ichor-host" blood test app/multiplayer_tests.blood --release`.

## Session lifetime

- `join` assigns a new peer number. `disconnect` keeps the peer and its records during `server.grace` (60 seconds by default). `resume` restores the same number. An explicit leave or expiry sends `leave` and removes owned and private records. Discard a departing publisher's records on `leave`. There may be no separate `remove` callbacks for those records. `server.capacity` defaults to 64 including reserved peers.
- `message`, `state` and `remove` carry `peer`, `target`, `key` and `data`. `sent` is sender-supplied, `server` is stamped at the server and `received` is local. Each clock measures monotonic seconds with its own origin.
- Events returned by `server.poll()` include the local `connection` ID. It matches the admission request ID and changes on resume. Before applying a delayed result, check `server.connection_id(event.peer) == .Some(event.connection)`. The `relay` helper refuses requests from a retired connection. The ID is private to this server instance and stays out of forwarded frames.
- `server.peer_time(peer)` returns an optional clock estimate for an active peer with recent samples. Use it to interpret timestamps. A remote clock is under that peer's control.
- The server sends the current connected peers and all visible records on each join or resume. A record is identified by `(peer, target, key)`. One-time messages have no history. The application owns any persistence beyond the running session.
- Poll a native client until `ready`. By default the complete snapshot precedes `ready` in the same poll. `disconnected` ends a connection. Use `reconnect()` on that client to retry with its in-memory ticket and original transport. Native client polling also needs `std.sys.Poll`.
- `disconnect()` keeps the client for a possible reconnect. `close()` frees it, drops unsent work and tries to send a departure even if approval or catch-up is still in progress. Neither operation waits for delivery. If the departure cannot reach the server, the reconnect grace period bounds how long the member can remain after the server detects the interruption.

## Admission

Wire version 3 uses binary framing and checks the game protocol separately. Add other accepted protocol names to `server.compatible`. Upgrade the server and clients together. Earlier wire versions lack the ticket confirmation exchange.

Set `server.approval = true` and call `poll()`. An event of kind `request` carries a request ID in `sequence`, the proposed game protocol in `key`, and the client's `credentials` in `data`. Treat these credentials as private, untrusted input. Peer zero means a fresh join. A positive peer is a request to resume that identity. Later call `approve(request)` or `reject(request, reason)`. A request can expire while your authentication service is working. Polling continues independently for other peers.

If the socket closes or times out while you are deciding, `request_closed` names the same ID and gives a reason in `key`. Cancel the outstanding check. An approval that races a closure can fail. Neither this event nor the server's local `disconnect` and `leave` reasons are broadcast. A reason supplied to `reject`, `disconnect` or `revoke` can reach the affected client. Keep it free of secrets.

For individual limits, copy the defaults and supply them at approval. Repeat the decision on reconnect. Negotiated message and transfer sizes still respect the smaller endpoint and server ceilings.

```blood
let limits = server.limits.clone()
limits.records = 64
limits.retained = 262144
limits.write_rate = 524288
let peer = server.approve(request.sequence, .Some(limits))?
```

`server.limits` supplies per-connection defaults. A publisher using the forwarding host or `relay` can own up to 8,192 records and 4 MiB by default, including private records. A lower limit on reconnect still allows removal and size reductions. Server-authored writes and all peer publications together share `server.aggregate.records` (131,072) and `server.aggregate.retained` (64 MiB). On a client, `limits.records` and `limits.retained` bound the local view. `server.aggregate.history` limits the shared delta payload cache. Each connection has a separate `limits.history` budget for delivery receipts and disconnected views. Both default to 8 MiB.

A successful reconnect replaces the old socket and rotates the ticket. Before approval the server offers a random, inactive ticket. The client confirms receipt with its join credentials. This adds one round trip during setup. On approval only the new ticket becomes valid. If the connection breaks before the welcome arrives, the same client can retry with both candidates. The server checks them against the one active ticket and rechecks its generation at approval. A second connection cannot use the retired ticket.

Use `disconnect(peer, reason)` to interrupt a connection, `invalidate(peer)` to disable resumption or `revoke(peer, reason)` to remove it. Close reasons are best effort. Set `draining = true` to refuse new joins but allow reconnects. `health()` reports occupancy, pending connections, retained bytes and queue usage.

## Sending and observing traffic

`send_bytes(target, bytes)` and `publish_bytes(target, key, bytes)` send raw bytes, including empty buffers. Check `event.binary` before reading `event.bytes`. For separate ordered streams use `client.post(Message { stream: 7, priority: URGENT, bytes: .Some([1, 2]) })` or `server.post(.Only { peers: [a, b] }, message)`. An empty set reaches nobody. `.All` reaches all connected peers, subject to the message target. A delivery report separates queued recipients from full or unavailable ones. Successful queueing gives no guarantee that the other application has processed the message.

Priorities are `URGENT`, `NORMAL` and `BACKGROUND`. Scheduling considers bytes and preserves order on a stream. TCP loss, partially written frames and bytes handed to the OS can still delay every stream.

Set `limits` before polling. Defaults include a 256 KiB frame, 256-byte name or key, 4 MiB send queue, 131,072 records and 64 MiB of retained data. See [Limits and ServerLimits](limits.blood) for rates, bursts and aggregate limits. Check `client.stats()`, `server.stats(peer)` and the corresponding `streams` calls for counters and queue times. `client.server_time()` returns an optional estimate with uncertainty and drift. Times are seconds. Estimates expire after ten seconds without a sample and reset on disconnect.

`limits.idle` bounds silence on the incoming stream. `limits.write_timeout` separately bounds a continuous socket write stall, even if the other side keeps sending. Both default to 30 seconds. A write must have send credit and bytes ready for the socket to detect a stall. Any successful stream write resets the timer. Inspect `stats().write_blocked` for the elapsed seconds and `server.health().blocked_writers` for the number of affected links. A timeout closes that link and releases its send buffers. The usual reconnect policy still applies.

Reliable messages and pending updates share queue bytes and slots. A transfer occupies one slot and 64 bytes of scheduling space plus separate transfer storage. The aggregate queue check includes the transfer payload. A replacement can reuse its previous update's space. The queue budget governs application admission. Allow additional memory for control traffic, TLS records, a state batch in flight and socket buffers. Frame processing budgets count internal probes and transfer parts too. Stream writes and DTLS handshakes spend socket byte credit. For UDP set both burst sizes to at least 1,200 bytes so a full datagram fits.

Under contention, Ichor saves a quarter of each byte refill toward one whole packet. The stream can use an unused packet grant on the next turn. Alternating polls also reserve a share of the event limit for UDP. A stream of small updates cannot continually spend the credit needed for an older, larger update. Replacing a queued update preserves its scheduling turn. Its reported age and expiry follow the new payload.

## Packing binary fields

Use the same Blood codec and field layout in the game and on the server. The helpers work offline. The resulting bytes can travel in any binary payload. For example, these two fields occupy exactly two bytes.

```blood
let w = ichor.multiplayer.BitWriter.new()
w.uint(7, 4)?
w.quantized(0.42, 0.0, 1.0, 12)?
let payload = w.finish()
server.send_bytes(peer, payload)?

let r = ichor.multiplayer.BitReader.exact(payload, 16)?
let tag = r.uint(4)?
let value = r.quantized(0.0, 1.0, 12)?
r.finish()?
```

Fields are contiguous in call order, low bit first within fields and bytes. The final high bits are zero. There is no length or schema header. Agree on the layout in the game protocol. `flag` uses one bit. `uint` and signed two's complement `sint` accept 1 through 53 bits. Values outside the chosen field range fail. Pass a byte limit to `BitWriter.new` to cap the result, for example `DATAGRAM_BYTES`. It defaults to 16 MiB and allocates as needed. `bit_length()` excludes padding. `finish()` consumes the writer.

`quantized(value, low, high, bits)` maps the inclusive range to `2^bits` levels, rounding to nearest with ties upward. The maximum absolute error is `(high-low)/(2*(2^bits-1))` plus floating-point rounding. With 12 bits from zero through one this is about 0.0001221. Use 1 through 32 bits and a positive finite span. Out-of-range or nonfinite values fail. Send raw bytes when every bit matters.

The reader borrows its input. Use `BitReader.exact(bytes, bits)` when the bit count is known. It checks length and padding immediately. `BitReader.new(bytes)` also works for variable layouts. Its `remaining()` includes final padding. Always call `finish()` before applying a decoded message. It rejects trailing bytes, nonzero padding or unread bits in an exact layout. A field read past the end fails without advancing. Handle `Error` on untrusted input and validate game-specific constraints separately.

## Optional datagrams

Pass `--udp` to `ichor-host` or call `server.enable_datagrams()?` before accepting connections. Set `client.datagrams = true` before polling. UDP uses the same numeric port as TCP. Both directions must be reachable. The engine does no NAT traversal. A TLS proxy that terminates the connection can carry the TCP stream but cannot supply its TLS session to a plaintext backend. For encrypted datagrams, terminate TLS and DTLS in Ichor and forward both ports intact.

All clients share the server's receive socket. `enable_datagrams(buffer)` requests at least that many bytes for synchronized bursts, defaulting to 2 MiB. Pass zero to keep the OS default. Check `health().datagram_buffer` for the actual reported limit, or zero when unavailable. Systems can cap the request. [Linux includes extra accounting space](https://man7.org/linux/man-pages/man7/socket.7.html) in the reported value. Kernel drops occur before Ichor can observe the packet and are absent from Ichor's local drop counters.

Path setup runs alongside catch-up. The `transport` event announces path changes after `ready`. Its key is `udp` or `dtls` while usable. A zero sequence means unavailable. Check `stats().datagrams` and `stats().mtu` before sending. A capable server can be unreachable over UDP even after negotiation. No reliable message depends on the datagram handshake. The built-in host does not retry missed updates over TCP. If the path fails permanently, a reconnect creates a fresh binding.

Use `client.update(message, lifetime)` or `server.update(audience, message, lifetime)` for replaceable data. Lifetime is a positive number of seconds in the sender's queue. A fresh update replaces an unsent one from the same sender on the same stream. Choose different streams for independent data. The receiver discards duplicates and older sequence numbers per sender and stream. The 1,072-byte payload budget fits binary or encoded JSON even after forwarding. Oversized sends fail. Custom servers receive `update` events and choose what to do with them.

The receiver accepts packets within a 64-packet window and retires old stream history as the window moves. The default 128-stream limit applies to concurrently queued outbound streams. Stream IDs can change throughout the connection. Forwarded updates can arrive before their sender's reliable join notification or after their departure. Ichor discards updates for unknown senders and those stamped before the sender's latest join or resume. A client limits its peer list with `limits.peers` (65,536 others by default). The initial roster must also fit one reliable frame.

Each datagram fits 1,200 bytes. Ichor batches small updates and uses packet acknowledgements to estimate loss and pace a bounded number of outstanding packets. Acknowledgements never trigger retransmission of application updates. Network loss is inferred, so delayed or lost acknowledgements can inflate the estimate. Expired, replaced, stale and refused updates have separate counters.

Before the first measurement, allow [one second for feedback](https://www.rfc-editor.org/rfc/rfc8085.html#section-3.1.1). Subsequent loss deadlines account for smoothed round-trip time and [variation](https://www.rfc-editor.org/rfc/rfc9002.html#section-5.3), with a 100 ms floor. After a timeout without recent feedback, Ichor measures the path again. An unsent update blocked by the local socket keeps its original expiry and can still be replaced.

**Security.** A TLS connection uses [TLS 1.3 exporter keying material](https://www.rfc-editor.org/rfc/rfc8446#section-7.5) with a fresh session binding as the pre-shared key for AWS-LC's DTLS 1.2 handshake. The only enabled DTLS cipher is ECDHE-PSK with ChaCha20-Poly1305. AWS-LC provides record authentication and replay protection. Ichor checks the return path and stream sequences. Plain UDP uses a random connection tag and a return-path challenge. These provide no protection against an observer or active attacker. Use plain mode only on trusted links.

## Running local sessions

`ichor local game=FOLDER clients=alice,bob host=dedicated server=PROGRAM run=steps.jsonl` starts a server and independent clients of the actual game. The dedicated process uses the `Server.for_player()` startup protocol so the supervisor can learn the ephemeral port and stop the server at the end. With `host=player` the first client owns its lifetime. Both use real sockets, normal admission and the same Blood executable. Omit `server` for the trusted forwarding policy. Use `ichor local help` for the current commands, predicates and defaults. [The local integration test](../../tools/check_multiplayer.py) demonstrates a complete run.

For an agent, select `mode=headless` and pass newline-delimited JSON in `run=FILE` or `run=-`. Start with a short observation sequence like this.

```jsonl
{"op":"wait","client":"alice","path":"status","equals":"connected"}
{"op":"do","client":"alice","command":"press w seconds=0.1"}
{"op":"inspect","client":"alice","path":"game"}
{"op":"publish","client":"alice","key":"probe","target":"bob","data":7}
{"op":"wait","client":"bob","owner":"alice","target":"bob","record":"probe","equals":7}
```

Each step returns a JSON result. `game` is the value from `inspect`. Use `wait` for asynchronous changes and `check` for immediate assertions. A timeout reports the last observation. `capture=1` opts into event bodies. Supply private credentials through `credentials=FILE`. Each client runs independently with temporary storage. A local run starts the game and manages the connection, so it needs no automatic join in `start`.

## Reproducing network conditions

Use `client.emulate` before the first poll to include the TLS connection and datagram handshake, or change it while connected. The simulator is disabled by default. It runs at one client's socket boundary, so a standalone server needs no changes. In a live development game, `ichor do emulate direction=download latency=0.08 jitter=0.02 loss=0.05 seed=41` changes the receiving link. Use `ichor do emulate` to inspect counters and `reset=1` to clear a direction.

```blood
let settings = ichor.multiplayer.Emulation {
    seed: 41
    upload: ichor.multiplayer.Conditions { latency: 0.03, bandwidth: 64000 }
    download: ichor.multiplayer.Conditions { latency: 0.08, jitter: 0.02, loss: 0.05 }
}
client.emulate(settings)?
// After polling, inspect client.emulation_stats().download.lost.
settings.download.loss = 1.0
client.emulate(settings)?
// Restore both directions for new traffic.
client.emulate(ichor.multiplayer.Emulation {})?
```

- `latency` is a one-way delay in seconds. `jitter` adds a uniform variation in either direction, with a floor of zero. `bandwidth` limits the combined stream and datagram bytes per second in that direction. Zero means unlimited.
- Each datagram has a `loss` probability. For a surviving packet, `duplicate` adds a second copy and `reorder` adds `reorder_delay` seconds (default 0.05) so later packets can overtake it. Jitter alone can also change arrival order. This includes probes, handshake packets and acknowledgements.
- TCP delivers one ordered byte stream. To model a retransmission stall, use `stream_stall` as the chance per chunk of up to 1,200 bytes of waiting an extra `stall_delay` seconds (default 0.1). Later bytes wait behind it. The simulator leaves the OS connection attempt, DNS and kernel congestion algorithm alone.
- Probabilities run from 0 to 1 and delays from 0 to 60 seconds. Separate seeded sequences for each direction and transport repeat the same choices given the same traffic. Actual arrivals also depend on poll timing, socket chunking and the underlying network. Changing settings preserves queued deadlines. Reconnecting drops old queues and restarts the seed.

Normal traffic counters measure handoff to and from the simulated link. `emulation_stats()` reports the link's own counters in each direction, including packet losses, duplicates, extra delays, stream stalls and queued bytes. Each direction can buffer 2,048 packets and 2,048 stream chunks. Saturation applies stream backpressure and counts excess datagrams under `overflow`. Data above the configured rate can hit these limits earlier. The simulator handles the actual wire bytes, including TLS and DTLS when enabled. It never changes the connection's security mode.

## Service operation

`--capacity N` sets membership capacity. `--health` writes a JSON status line to stdout every five seconds. The traffic counters include departed connections. Stderr carries startup and shutdown messages. On an interrupt or termination signal the standalone host drains until no connections remain or thirty seconds elapse. A second signal requests an immediate stop.

In `health().traffic`, `unadmitted` counts sockets closed before admission, `interruptions` counts connections lost or disconnected without leaving or revocation, and `resumes` counts successful reconnects including replacements of still-open sockets. No credentials or event contents are included.

For a cross-platform check, run the host with protocol `probe`, `--udp` and `--tls`. Build `blood build ichor.netbench.main --release -o build/netbench` on the client machine. Run `build/netbench probe HOST:PORT NAME ROOT.pem` with the server's certificate name and a trusted CA file. Two clients verify a binary datagram and a reliable reply over real connections.

## Large reliable transfers

`client.transfer(target, stream, bytes)` and `server.transfer(peer, stream, bytes)` return a connection-local ID. Use `client.cancel(id)` or `server.cancel(peer, id)` to withdraw an unsent remainder. False means no matching work remains in the scheduler. Already committed bytes cannot be withdrawn. On completion a single `transfer` event carries the bytes in order on that stream. Cancellation of a partial receive emits `cancel`. Interrupted transfers do not resume.

Use separate streams for interactive traffic and large sends. Transfers run at background priority in pieces of up to 8 KiB. Both endpoints negotiate the smaller limits. Each direction defaults to at most eight simultaneous transfers sharing 16 MiB per connection. `ServerLimits.incoming_transfers` caps aggregate reassembly reservations. A malformed or stalled transfer closes its connection. The forwarding host reassembles before forwarding, using fresh IDs on the outgoing connections.

## Replication

`publish` keeps the simple public or private namespace. For shared records with changing audiences, call `server.commit(changes)` with a slice of `ichor.multiplayer.Change`. Each change selects a key, JSON `data` or raw `bytes`, `priority`, minimum `interval` in seconds and `audience`. Use `.All` or `.Only { peers: [...] }`. Audience members must be distinct current or reserved peer IDs. A positive `target` selects a separate private namespace and restricts the audience to that peer. A zero target uses the shared namespace. `server.visibility(key, audience)` changes who can see a shared server record without requiring a new payload.

```blood
server.commit([
    ichor.multiplayer.Change { key: "a", bytes: .Some([8, 9]), audience: .Only { peers: [p, q] } },
    ichor.multiplayer.Change { key: "b", data: .Bool { value: true }, audience: .Only { peers: [q, r] } }
])?
```

A commit validates the whole write before modifying the world. Clients receive their permitted portion as a single batch. Live events in a batch carry the same `batch` number. Repeated writes before delivery can collapse into a single current value. Use one-time messages when each transition matters. State and messages are scheduled separately. No relative order is promised across them. For a required relationship, include a game-defined revision in both, or put the related data in one commit.

`limits.state_batch` bounds a fully reconstructed batch, including record headers and bytes restored by patches. It defaults to 1 MiB and accepts 1 KiB through 16 MiB. The smaller endpoint limit wins. The server checks a commit against its own limit before writing, allowing 64 bytes per key and 64 per commit in addition to the keys and payloads. An individual visible record must fit the recipient's limit. A smaller frame limit is fine. Batches span as many stream frames as needed in parts of at most 16 KiB, leaving scheduling turns for messages. Each connection can hold one such batch in progress. An interruption discards partial work and keeps the last complete checkpoint. Peers omitting this negotiation field retain single-frame delivery.

`server.aggregate.staged_state` caps encoded batches held between fragments across all connections. It defaults to 64 MiB and also caps the negotiated batch size. Allow room for concurrent large deliveries. A waiting recipient keeps references to the latest records. When space opens, the server checks visibility again. The oldest waiting batch has priority for space when its stream is writable. Single frames and ordinary messages use their own queues.

`health().staged_state` counts full encoded buffers including parts already sent, while `queued` includes only bytes still waiting. These figures overlap. `waiting_for_staging` counts recipients waiting for buffer space. Allow additional memory for encoding one new batch, allocator overhead, record references, stream frames, TLS and socket buffers.

The server indexes public records and per-peer memberships, rechecks the audience as it serializes, and sends a removal when a previously sent value leaves a view. State travels reliably by default. The server sends a prefix/suffix patch only when a client has acknowledged the base revision and the patch is smaller. Old baselines share a bounded history across recipients. A missing base causes a full send.

### Choosing datagrams for state

Enable datagrams on both ends. The separate `DATAGRAM_STATE` capability is negotiated automatically. Set `client.required` to include this flag only when negotiation is essential.

```blood
server.publish_bytes(0, "sample", payload, true)?
server.commit([ichor.multiplayer.Change {
    key: "filtered", bytes: .Some(other), audience: .Only { peers: [p, q] },
    datagram: true, interval: 0.05
}])?
```

Choose the preference on each write. The final argument to `publish` and `publish_bytes` defaults to false on both endpoints. The request from a client always travels reliably. It requires the capability when true. A custom server can inspect `event.datagram` and validate, override or ignore that request before relaying it. On a receiving client `event.datagram` reports how the value arrived.

The server reliably establishes each recipient's baseline. Later independent values and removals can travel as full records over UDP or DTLS. A datagram can replace or remove an existing record. It can never introduce a name. Revisions discard late data, including after reuse. Atomic commits, newly visible records, snapshots, records too large for one packet and paths without support use the stream. Delivery of an unrelated datagram can overtake a stream write.

The server retains pending names until confirmed or superseded. If a receipt is missing, the server checks current visibility again and repairs the latest state on the stream. The feedback deadline for repair ranges from 100 ms to one second. A new edit can use the path before the previous deadline. Losing an acknowledgement alone does not cause a duplicate game event. This recovery applies only to retained state. A missed one-time `update` stays missed.

### Synchronization and recovery

If permission changes between fragments, including when a publisher leaves, both endpoints can discard the unfinished batch. They automatically negotiate `STATE_REPAIR`. The server rechecks the pending data and sends a new `sync` and `ready` if the client was already playing. `stats().state_withdrawn` counts canceled batches. If a frame is partly written, the necessary history is gone or the peer lacks this capability, Ichor can close the affected connection to protect the remaining bytes. The client can reconnect. Revocation cannot erase information already disclosed.

Poll `client.progress` for the initial total, records installed, snapshot bytes and whether this is a resume. The total can change as the world changes. Set `client.incremental = true` before the first poll to receive a `sync` event followed by state batches during catch-up. Keep the loading view separate from the live game until `ready`. A fresh sync replaces the old view. A resume continues from a completed batch. By default native clients receive the assembled view with `ready`. `client.value(owner, target, key)` reads an installed value after readiness. The server queues ordinary messages behind readiness and does not replay them after a connection break.

At the end of the initial pass, the server marks the outstanding changes to finish before `ready`. Later independent writes can follow it so a busy world can keep changing during a join. A new commit touching an outstanding record travels with it. The server also completes pending removals of previously sent records before announcing readiness. The view may already be changing again by the time the client receives that announcement.

Overlapping unsent commits can combine into a larger batch. If the result exceeds one recipient's batch budget, that client receives another `sync` with key `resume` on the same connection. It keeps its checkpoint, finishes the pending records and gets a new roster and `ready`. Treat the view as loading again until then. This can happen even with `incremental` off. An individual record exceeding the recipient's limit instead closes that connection. Choose the limit to accommodate the largest record, including its header.

A reconnect presents a per-session ticket and the last complete delivery position. The server discards unconfirmed delivery bookkeeping and rechecks queued names against current data. When history has expired the server takes a fresh snapshot. Pending record references are bounded per peer. The aggregate `subscriptions` limit counts one entry per visible record per member, including disconnected members retained for reconnection.

## Reading the counters

For a sampling interval call `client.take_queue_timing()` or `server.take_queue_timing(peer)`. Each call reports the count, maximum and p99 in seconds since the previous call on that connection, or since connection setup for the first call. Sends count in the interval when they finish. An empty interval returns zero samples. A missing connection returns `.None`. Reading an interval leaves the lifetime counters in `stats()` intact.

`stats()` reports bytes read and written at the sockets, including TLS and datagram framing. `queued` includes remaining transfer storage. `state_waiting` counts pending record references on the server, including records waiting for packet receipts. `waiting` is the age of the oldest eligible item. `queue_p99` is an upper bound in seconds using 1 ms bins through 127 ms and the observed maximum above that. `queue_samples` counts completed stream writes (oldest item in each staged batch) and individual updates packed for datagram transmission. Each state datagram adds one sample for its oldest record. A record's wait begins when eligible, including time waiting to be serialized. The send queue measurement ends at the local socket, before network transit, peer processing and game callbacks.

Read `message_limit`, `state_batch_limit`, `transfer_limit` and `transfer_slots` after admission for the negotiated sizes. `synchronizing` indicates that a view is still being assembled. On the server, `state_checkpoint` and `state_confirmed` count staged and acknowledged stream batches. On the client, `state_checkpoint` counts installed batches on both transports, excluding redundant repairs. Use the local `batch` number with `client.reconnect_from` when the game consumes changes asynchronously. These numbers can differ between endpoints. This does not prove that a game callback ran or that a remote client is honest. `state_in_flight` counts records still crossing the sending transport. `health()` reports these in-flight records across peers, the number synchronizing and the aggregate `incoming_transfers` byte reservation.

`sent` and `received` count unreliable updates. `datagram_read` and `datagram_written` are the UDP portions of socket traffic. Packet feedback supplies `lost` and a smoothed `datagram_rtt` including acknowledgement delay. The latter stays zero until measured. Compare `datagram_in_flight` with `datagram_window` to diagnose pacing. `read_limited` counts deferred stream reads. `streams()` shows application frame sizes in both directions, including transfer parts, with datagram counts and reasons for dropping individual updates. Packet-level failures may have no stream ID. Details cover the first 1,024 stream IDs on a connection.

`state_bytes`, `deltas` and `saved` report replication separately on both endpoints. `state_datagrams` counts state packets sent or received. `state_repairs` on the server counts records sent over the stream after missing feedback. `last_poll` and `max_poll_gap` describe service cadence. A disconnected client retains final counters including the abandoned queue size until the next connection attempt. The clock estimate expires immediately. The server's health totals also include departed connections.

## Reproducing the workload

The [headless network workload](../netbench/README.md) exercises changing private and shared records, late joins, stalls and reconnects over real loopback connections. The guide explains how to vary client count, change density and irrelevant state, and how to interpret the queue and timing measurements.
