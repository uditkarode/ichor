# Multiplayer in Ichor

Game authors should be able to add multiplayer to any game, regardless of
genre, and use as much or as little of Ichor's multiplayer support as they need.

A server should be able to manage a large, changing world, give each client
a different view of it and keep the session responsive as players join,
reconnect or fall behind. A game that only exchanges occasional messages
should be able to skip state replication entirely.

Here are eight examples of games developers should be able to build.

- A card game where each player sees only their own hand.
- A racing game where drivers compete on the same track.
- A first-person shooter where two teams fight over a moving objective.
- A cooperative building game where players stack blocks that can topple.
- A real-time strategy game where each player commands an army.
- A fighting game where two players can counter each other's attacks.
- A spaceship game where several players operate different parts of one ship.
- A drawing game where friends take turns sketching and guessing days apart.

**These examples are illustrative only. The list is neither exhaustive nor
binding.** It gives no genre special priority and places no limits on what
developers should be able to make. A game that combines several genres or
resembles none of these examples is equally within scope.

**Do not tailor the engine or multiplayer API to these examples.** Their
mechanics belong in game code. If a proposed design assumes every player
controls one character, for instance, ask what happens when a player controls
an army, shares a ship or has no character at all. Remove the assumption
instead of adding special cases for the games listed here.

**Do not turn the list into a set of games to build.** Reason about whether a
developer could build each one and where the design would get in their way.
Apply the same reasoning to games beyond this list. A small test game is fine
when it helps verify a specific networking behavior. The examples create no
obligation to build even one.

## Playing together

- Play alone or with others on the same device, even offline.
- Host a game while playing it, or run a dedicated server.
- Join a known server by hostname or IP address, including during play.
- Reconnect to a session and catch up on the current game state.
- Let each client manage its own controls, camera, sound and menus.

Developers should be able to reuse their Blood server logic when hosting
while playing or running a dedicated server. Shared-device and solo play
should require no network setup, external service or internet access.

## Writing a server

**No server code should be written in TypeScript.**

Developers should be able to build a standalone Blood server with Ichor's
multiplayer library as its only Ichor dependency. They should be able to add
individual Ichor capabilities, such as physics, as needed without requiring
the full game engine or a TypeScript runtime.

Custom servers should be able to inspect a join or reconnect request, consult
their own authentication system if needed, then approve or reject it. A pending
request must not receive session data, affect the game or block other peers.
Servers can revoke access, invalidate a reconnect ticket and disconnect a
peer with a reason. The game decides who gets in.

Distinguish an interrupted connection from an intentional departure. A
successful reconnect should restore the same peer exactly once, even if the
previous connection still appears alive. Expired or revoked credentials must
never grant access to a later session or another peer's state.

The server should know which connection sent each request, regardless of
what the payload claims. Let server code validate, transform or discard a
request before it changes shared state or reaches other peers. Keep the
simple forwarding host available for games that trust their participants.

## Sending data

Games should be able to mix reliable, ordered messages with optional
unreliable, sequenced updates over UDP or QUIC datagrams. Deliver a newer
update without waiting for a lost one. Discard duplicates and stale updates
independently for each sender and stream. After a reconnect, ignore packets
from the previous connection.

Let games separate traffic with different ordering, priority and freshness
needs. Keep ordering within an ordered stream. A large transfer should leave
room for urgent traffic, and low-priority work should still make progress.
Be explicit about what a single TCP connection can guarantee once bytes
have been handed to the operating system.

Support JSON and arbitrary binary payloads in both directions. A game should
be able to pass bytes between a script client and Blood without converting
them to JSON arrays or base64. Allow efficient batches of small updates.
Expose the usable datagram size and report oversized sends. Let games send
and cancel large reliable transfers while Ichor handles splitting and
reassembly within configured memory limits.

**Bit packing and quantization.** Give script clients and Blood programs
compatible, optional tools to pack fields into a chosen number of bits and
encode numeric values with a chosen range and precision. The game decides
which values can lose precision. Make the resulting error bounds and
out-of-range behavior clear. Reject truncated or malformed input safely.

Keep plain TCP and TLS available by choice. Protect datagrams in secure
sessions and never silently downgrade to plaintext. Expose which transports
are usable and when that changes. If UDP is blocked, the game decides how
to respond. Reliable communication should still work.

## Replicating state at scale

Games choose which records to synchronize, how frequently to update them
and which changes matter most when bandwidth is scarce. A record can hold
game-defined data independently of any scene graph, entity model, physics
system or simulation tick. Keep one-time messages separate from retained
session state.

**Who sees what.** Let server code select changing, overlapping sets of
recipients for records and messages. It should be possible to update a
shared value once even when thousands of records have different audiences.
The game decides relevance. Ichor handles delivery to the authorized peers.

When a record becomes visible, send its current value. When it leaves a
client's view, remove the local copy. Recheck visibility for queued work,
snapshots and reconnects. Never send hidden data for the client to filter
out. Revocation cannot retract bytes already delivered.

**What changed.** Avoid scanning the entire world for every client on each
update. Ichor should be able to send only the differences from a version
the recipient has confirmed. Send a fresh value when a difference would
be larger or the client lacks the required version.

**State over unreliable datagrams.** Let games opt into datagram delivery
for selected records while keeping reliable replication available. A newer
value should be usable without waiting for a lost intermediate update.
Once changes stop and communication is possible again, each client's view
must converge to its latest authorized state without another game write,
even if the final update or removal was lost. A delayed packet must never
restore revoked data, resurrect a deleted record or overwrite a newer value,
even when a name is reused. Preserve atomic changes across delivery modes.
One-time datagrams remain disposable.

**Joining a live world.** A new or returning client should catch up while
other players keep playing, even when its view is larger than a single
message or send queue. Changes and removals during transfer must arrive
consistently. Expose progress and a clear point at which the view is ready.
Resume from known state when possible and recover from a fresh snapshot
when history has expired. Bound the history kept for slow or absent peers.

Let a game apply related changes together when partial state would be
invalid. Make the ordering between state changes, ordinary messages and
readiness clear. Never replay old one-time messages as part of a snapshot.

## Staying responsive under load

Let servers configure per-peer and aggregate limits on traffic, pending
connections, message sizes, retained state, queue memory and timeouts.
Provide usable defaults. One peer joining, flooding requests or reading
slowly should not exhaust shared resources or starve healthy peers.

Pace traffic to available capacity and respond to congestion. Bound queues
in both directions, including the boundary between the network and game
code. Drop expired or superseded unreliable updates. Tell the caller when
a reliable message cannot be queued. Distinguish queuing from delivery.
Let the game decide how to handle sustained overload.

## Timing and connection quality

Networking should keep running through rendering stalls, including when
hosting while playing. Name resolution, connection setup and large snapshots
should not freeze a frame. Games retain control of when their simulation
runs and when callbacks can touch game state. After a stall, avoid forcing
the game to process an unbounded backlog of obsolete updates.

Provide clock synchronization so games can relate local timestamps to
estimated server time and understand the uncertainty. Account for clock
drift and invalidate stale estimates after a disconnect. Expose per-peer
round-trip time, jitter, packet loss and bandwidth usage, along with
meaningful reasons for connection failures and disconnects.

Make it possible to diagnose a bad session. A developer should be able to
tell which traffic consumed the budget, how long data waited in queues,
what was dropped and why, and whether a delay came from the network or a
slow game loop. Keep diagnostics useful on a headless server. Avoid recording
payloads by default in diagnostics. Keep credentials out of logs and replays.
Ichor's development replay should reproduce the network events the game
observed without connecting to a live server or sending requests.

## Built-in network emulation

Let developers run their actual game locally under simulated network
conditions without changing game code. Make latency, jitter, packet loss,
duplication, reordering and bandwidth limits configurable per connection
and direction. It should be possible to impair one peer while others run
normally, and to repeat the same conditions in a headless test.

Keep emulation off by default. Preserve each transport's delivery guarantees
and make clear which effects are simulated and where they apply.

## Local multiplayer playtesting

Let one developer launch a local session with multiple independent clients
of the actual game in one command. Support both player hosting and dedicated
Blood servers. People should be able to play interactively, and agents
should be able to run the entire session headlessly. Both modes should use
the game's normal simulation, networking and admission paths.

**Make the full workflow usable by a coding agent without human assistance.**
An agent should be able to discover the controls through built-in help,
address each client by a stable name across reconnects, drive its inputs
and inspect the events and state that client actually observed. Keep each
client's local data isolated. Let the agent change network conditions for
one client, interrupt its connection and reconnect it while the others
keep playing.

Let agents wait for observable conditions with a timeout, compare clients'
views and repeat a failing scenario after a fix. Return machine-readable
results that identify the client, the failed step and what was observed.
Each run should clean up its clients and host even when a check fails.

## Running a live service

Check protocol compatibility and negotiate supported capabilities before
exchanging game data. Separate the engine's wire format from the game's own
version. Allow compatible builds to play together and give incompatible
peers an actionable reason for rejection.

Make startup, connection cancellation, reconnects and shutdown predictable.
Support draining a dedicated server by refusing new joins while existing
sessions finish. Expose enough health and capacity information for an
external process to operate it. Release resources cleanly across repeated
connects, host changes, game reloads and failed handshakes.

Treat incoming data as untrusted. Check sizes before allocating memory,
bound parsing work and isolate malformed traffic to its sender. Secure
sessions must authenticate the server and bind data on every transport to
the authorized connection. Reject replayed packets. Use maintained protocol
implementations. Keep plain connections an explicit deployment choice.

[Blood 0.0.30's release notes](https://github.com/anomalyco/blood/releases/tag/v0.0.30)
warn that its TLS package and bindings are unaudited and unsuitable for
production. Provide a deployment option that addresses this warning.
Document which components handle security, where protection ends and what
still needs independent review.

## What games decide

Each game decides how to distribute its game logic between client and server
and how to handle latency, including whether to use prediction, reconciliation,
interpolation, rollback or lag compensation.

Games own movement, hit detection, validation of game actions, visibility
policy and how to persist or restore a world. Ichor should let an application
integrate its own identity, storage and hosting services without requiring
any particular provider.

Matchmaking belongs outside the engine. Games should work without accounts,
lobbies or a matchmaking service.

NAT traversal is out of scope. Users can provide connectivity through
port forwarding, Tailscale or other infrastructure of their choice.
Ichor should have no dependency on any such service.

## Verification

Prefer focused, repeatable headless tests. A minimal demo is welcome if it
answers a question a test cannot answer as clearly. Spend no time on
graphics, textures, art, menus, polish or unrelated gameplay. Exercise the
real script client and standalone Blood server together. Cover player
hosting separately where its behavior differs.

Use controlled network conditions to exercise loss, duplication, reordering,
latency, jitter, congestion, blocked UDP and interrupted connections. Pick
combinations that expose meaningful failures. For example, change visibility
and delete records while a client is catching up, then interrupt the transfer.
Check the resulting view against what that peer is allowed to see. Verify
that healthy peers continue making progress throughout.

Use the built-in emulator to drop a final state change and check that the
client catches up without the game publishing again. Check that script and
Blood code can decode each other's packed data within the chosen precision.

Exercise local playtesting through the same controls available to an agent.
For example, verify that only the intended client sees a private change,
then repeat the check after a reconnect. An agent should be able to
determine the outcome from client observations alone.

Measure a representative workload with real connections and changing data.
One useful reference is 64 clients sending small updates at 60 Hz, a server
with 10,000 records, and a changing subset of a few hundred records visible
to each peer. Publish changes at 20 Hz while some clients join, stall or
resume. For healthy peers with sufficient bandwidth, aim to keep the 99th
percentile of time waiting in Ichor's send queues below one update interval
(50 ms in this example). Report how many updates arrived, how many were
dropped or replaced and how old they were when the game received them.

These figures are engineering targets for finding bottlenecks. They impose
no engine limits, minimum game size or fixed simulation rates. Vary the
amount of irrelevant state to check that a larger world does not make every
client pay for data it cannot see.

Report the workload, hardware, bandwidth per client, server processing time,
memory trend, time to become ready and update age at the median and 99th
percentile. Distinguish time on the network from time inside Ichor. Check
that memory stabilizes after churn, private data stays private and client
views converge when updates stop. Investigate missed budgets and report
the operating range actually measured. Do not claim a universal player
count or production certification from a local benchmark.

Keep the public client reference, Blood server guide and built-in help in
sync with the implementation. Document delivery guarantees, failure behavior,
limits and deployment requirements so a developer can make informed choices.

## Pitfalls to avoid

- **Literalism** — treating examples as exhaustive requirements.
- **Premature constraints** — interpreting a suggested language, API or architecture as mandatory.
- **Checklist mentality** — implementing every listed feature and declaring success despite missing the broader objective.
- **Overengineering** — inventing abstractions and infrastructure nobody requested.
- **Scope creep** — absorbing game-specific responsibilities into the engine or polishing a test game.
- **Architectural anchoring** — blindly following an early design even when implementation reveals better approaches.
- **Unnecessary compatibility constraints** — compromising a clean design to preserve existing assumptions.

# Rasterization and Headlong performance

Headlong is designed exclusively for rasterization. Use `light=raster`
when profiling and verifying it. Ray-tracing optimization is out of scope.
This work is independent of multiplayer.

- **Ichor** — Reduce CPU and GPU work per frame in the raster renderer,
  including UI rendering. Keep engine improvements reusable across games.
- **Headlong** — Optimize the game itself so menus and riding run more
  smoothly and use fewer resources. Preserve the artwork, effects, controls
  and gameplay. Keep Headlong-specific optimizations in the game.

Profile before changing code. Compare CPU and GPU frame times and frame
spikes before and after at the same resolution and quality settings. Use
the results to distinguish engine gains from game-specific gains.
