# Multiplayer in Ichor

Game authors should be able to add multiplayer to any game, regardless of
genre, and use as much or as little of Ichor's multiplayer support as they need.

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

**Do not build any of these games as part of this work.** Do not create demos,
prototypes, assets or per-game implementation tasks from this list. Use the
examples only as thought experiments. Reason about whether a developer could
build each game using the proposed capabilities and where the design would
get in their way. Apply the same reasoning to games beyond this list.

## Playing together

- Play alone or with others on the same device, even offline.
- Host a game while playing it, or run a dedicated server.
- Join a known server by hostname or IP address, including during play.
- Reconnect to a session and catch up on the current game state.
- Let each client manage its own controls, camera, sound and menus.

## Writing a server

**No server code should be written in TypeScript.**

Developers should be able to build a standalone Blood server with Ichor's
multiplayer library as its only Ichor dependency. They should be able to add
individual Ichor capabilities, such as physics, as needed without requiring
the full game engine or a TypeScript runtime.

Custom servers should be able to approve or reject a join or reconnect
before the peer receives session state, and disconnect a peer with a reason.
The game decides who gets in.

## Sending data

Games should be able to mix reliable, ordered messages with optional
unreliable, sequenced updates over UDP or QUIC datagrams. A lost update
should never hold up a newer one. Discard duplicates and stale updates
independently for each sender and stream. After a reconnect, ignore packets
from the previous connection.
Keep retained state and reconnect snapshots available alongside both modes.

Support JSON and binary payloads. Let games prioritize pending traffic so
bulk transfers do not monopolize the connection. When a peer falls behind,
bound its queues, drop superseded unreliable updates and tell the caller
when reliable data cannot be queued. Let servers configure per-peer rate
limits, message sizes, queue sizes and timeouts.

Keep plain TCP and TLS available by choice. Protect datagrams in secure
sessions and never silently downgrade to plaintext. Expose which transports
are usable and when that changes. If UDP is blocked, the game decides how
to respond. Reliable communication should still work.

## Timing and connection quality

Networking should keep running through rendering stalls, including when
hosting while playing. Games retain control of when their simulation runs.

Provide clock synchronization so games can relate local timestamps to
estimated server time and understand the uncertainty. Expose per-peer
round-trip time, jitter, packet loss and bandwidth usage, along with
meaningful reasons for connection failures and disconnects.

## What games decide

Each game decides how to distribute its game logic between client and server
and how to handle latency, including whether to use prediction, reconciliation,
interpolation, rollback or lag compensation.

Matchmaking belongs outside the engine. Games should work without accounts,
lobbies or a matchmaking service.

NAT traversal is out of scope. Users can provide connectivity through
port forwarding, Tailscale or other infrastructure of their choice.
Ichor should have no dependency on any such service.

## Verification

Use focused headless tests to check behavior under packet loss, duplication,
reordering, latency, congestion and interrupted connections. Cover both
player-hosted and dedicated sessions where their behavior differs. Keep
tests independent of any particular game.

## Pitfalls to avoid

- **Literalism** — treating examples as exhaustive requirements.
- **Premature constraints** — interpreting a suggested language, API or architecture as mandatory.
- **Checklist mentality** — implementing every listed feature and declaring success despite missing the broader objective.
- **Overengineering** — inventing abstractions and infrastructure nobody requested.
- **Scope creep** — absorbing game-specific responsibilities into the engine, or implementing new games with full fledged graphics and textures or other unrelated things that aren't part of the goal
- **Architectural anchoring** — blindly following an early design even when implementation reveals better approaches.
- **Unnecessary compatibility constraints** — compromising a clean design to preserve existing assumptions.
