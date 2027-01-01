# The scripts of a game

A game is a folder of TypeScript files. This folder has what runs them.

- `ichor.d.ts` is all that a game can use. `ichor help WORD` reads it, so every entry says what it does, and the larger ones have an example.
- `runtime/` is the code behind it. It runs in QuickJS (`pkg/script`), inside the engine.
- `runtime/ui.ts` turns screens into boxes, texts and buttons, with flexbox as CSS defines it. It has the format of the list that `host.paint` takes. `pkg/interface` reads that list, and `pkg/render` draws it.
- `runtime/pads.ts` turns what a gamepad does in a step into walking, looking, keys of the game and choices on a screen, and `runtime/buttons.ts` has the names of the buttons and which action is on which. `app/pads.blood` hands over the gamepad as it is, so the inputs of a mark have it too. `pkg/gpu/pad.blood` makes a gamepad out of the bytes of each system, and the readers are `pkg/metal/pads.blood`, `pkg/vulkan/pads.blood` for Linux and `tools/windows/desk.cpp`.
- `runtime/moving.ts` binds keyed elements and their targets to native animation tracks. `pkg/animation` samples the tracks on the UI clock and composes transforms. A replay advances the same clock, even while the game is paused.
- `runtime/storage.ts` and `pkg/game/storage.blood` store JSON by key. `runtime/devices.ts` and `app/devices.blood` apply live device controls. The optional `standard/` library imports the same public API as a game.
- A `<mark>` is laid out beside the point 0, 0, and the list has what it is over beside its records. `pkg/game/marks.blood` puts these where the camera of each picture has that, so a mark that moves needs no script and no layout. Tests ask the same code with `host.sights`, for a camera that came to rest.
- `pkg/game/camera.blood` works out where the camera behind the player is, for the picture and for `host.sights`.
- `runtime/camera.ts` works out all other views, once for each tick: from above, at an angle, from the side, from fixed cameras, and those that a cutscene or a dialogue asks for. It also has zoom, shake, focus, fades and the speed of the world. `host.film` hands it over as numbers, `pkg/game/film.blood` reads them, and `app/film.blood` applies them. The world is the same with and without a picture, so tests can check cameras.
- `runtime/control.ts` is what the keys and the mouse do in these views: the way that keys go, what is under the pointer, clicks, and walking to where one clicked.
- `runtime/cutscene.ts` plays the files of `cutscenes/` and checks their cameras, `runtime/dialogue.ts` those of `dialogues/`, and `runtime/overlay.tsx` draws the bars, the captions, the fade and the dialogue. A cutscene that is skipped runs at 240 ticks a frame without a picture, so the world after it is the same.
- Roofs and walls before the camera of these views are cut off in `shaders/core/section.h`, for the camera's own rays only. Light still meets the whole house.
- `library/` has models out of parts that every game can use by their name, in the form of a game's own `assets/*.ts`. Their fronts look to -z, and `words` are other names that `ichor make` finds them by. `ichor make "NAME" picture=PATH` shows one from all sides.
- `new/` is what `ichor new` puts into a new game, with the notes for the agent that makes it.
- `runtime/library.ts` makes a kind out of each model that a place puts by its name and that has no file in `kinds/`.
- `runtime/topics.ts` has the answers of `ichor help` that are about more than one entry of `ichor.d.ts`, such as `light`, `sounds` and `figures`.
- What a place sounds like by itself is on the engine's side: `pkg/sound/outside.blood` says how loud wind, rain and water are and how much of it gets into a room, `pkg/sound/nature.blood` and `pkg/sound/creatures.blood` make the sounds, `pkg/game/outdoors.blood` finds the trees and shores of a land, and `app/outdoors.blood` lets animals and water be heard from their places. The rules ask how loud it is around a character with `host.noise`.
- `runtime/recordings.ts` makes the sound files in a game's `assets/` sounds by their names. `pkg/sound/recording.blood` decodes and measures them, `pkg/game/sounds.blood` keeps what was measured in `out/`, and `pkg/sound/music.blood` plays music. Which sounds go on, and the music, are in the state of the world, and the engine is told the sounds that go on in each tick.
- `fonts/` has the letters of screens, with their licenses. `tools/fonts.py` makes them, and `runtime/metrics.ts`, which has their widths.
- `tests/` tests the runtime. `blood test pkg/script` runs it.
- `bases/` has the scenes that places can be built on, with their named areas and surfaces. `bases/honore_things.ts` and `bases/bistro_things.ts` have the lamp posts, tables and so on that `without` takes away. `uv run tools/base_things.py write honore` writes the first one from what the nodes of its scene say, and has to run again after that scene changes. The second one is written by hand, since the scene of the bistro is by others. `uv run tools/base_things.py check` checks both.
- `runtime/bots.ts` plays a place with many seeds for `ichor bots` and tells what went wrong. `player.ts` is one player, who uses the controls and nothing else, and `feel.ts` has the usual ranges of speeds and pauses with their sources.
- `runtime/level.ts` works out a place: `areas.ts` its areas, walls, doorways and spots, with `openings.ts` for the sizes of doorways, windows and roofs and `scenery.ts` for what of a scene can be taken away, `fill.ts` where each thing goes, `solids.ts` which parts of a model take room, `ground.ts` what stays open to walk on, `land.ts` its open ground, `questions.ts` what tests and rules ask about it, and `plan.ts` the plan of it as shapes and as text. `tests/boxes.ts` stands in for the engine in the tests of these.
- A place without a `base` stands on open ground. `land.ts` hands what it declares to `pkg/scene/land.blood`, which works out the height of each point; `pkg/scene/ground.blood` makes the ground, the water, ways, fences and the places of plants out of that, and `pkg/scene/plants.blood` the plants. `shaders/core/land.h` and `shaders/core/water.h` draw them. `base` asks the engine for heights with `host.landAt`, before the place is loaded. An area with water in it has `water: { height }`, and `world.isIn(who, "lake")` is true below that height.
- `runtime/people.ts` has what characters do for each task, and `runtime/moves.ts` how long their movements take and where their hands go. `pkg/people` makes the poses: `acts.blood` from clips and in code, `hands.blood` for arms and fingers. To judge a movement, look at it as a strip: `ichor do name=… replay TEST of=ann from=right at=2 every=0.15 pictures=8 strip=1`. The answer also has numbers about it, such as how far feet slid.
- `runtime/host.ts` has the questions that the scripts can ask the engine, and `runtime/handover.ts` what they hand over when a place is loaded. The engine's side of both is in `pkg/game`.

## How a game is loaded

1. `tsrs` turns the TypeScript into JavaScript, which takes some 50 ms. There is no tsconfig: the engine passes the strictest checks itself.
2. The engine runs all files. From what they export it writes `out/names.d.ts`, with the names of kinds, things, areas and so on, and checks the types with it.
3. The scripts hand over the base of the place: the scene, new rooms, and the doorways cut into its walls. The engine loads the geometry, and works out what is solid and where one can walk. Without a picture that takes less than a second.
4. The scripts work out where each thing goes, with questions about that world, and hand over the filling.
5. From then on the engine calls a tick for each frame, or a test calls ticks by itself.

The same scripts run with and without a picture. A test has no renderer, and the host drops what is only for eyes and ears.

## Custom screens and controls

A game can share a `Theme` across all its screens, including the pause menu. Define it in a helper such as `shared/theme.tsx`, import it from `game.ts` and pass it to `game({ title, first, theme })`. A function such as `theme: ({ world }) => world.state.contrast ? highContrast : regular` can choose between themes. Keep rendering functions pure. The engine can call them several times for different sizes or reuse a layout.

For an expensive screen that often stays the same, set `viewKey: ({ world }) => [world.state.score, world.state.message]`. Include every value that changes what the view builds or captures in its handlers. Use strings, finite numbers, booleans or nulls. Ichor keeps the last visible tree while the values match. Animations, cursor and focus still advance. Return `null` to refresh on every update. Hiding the screen, changing size, changing UI language or restoring a world invalidates the saved view. Reuse theme objects to avoid invalidating layout each tick.

```tsx
import type { Theme } from "ichor"

export const theme: Theme = {
  style: ({ tag }) => tag === "slider" ? { width: 260, height: 32, padding: [0, 12] } : undefined,
  slider: ({ fraction, focused, grabbed }) => (
    <box style={{ position: "relative", height: "100%", justifyContent: "center" }}>
      <box style={{ height: 4, backgroundColor: "#414453" }}>
        <box style={{ height: 4, width: `${100 * fraction}%`, backgroundColor: "#fdc550" }} />
      </box>
      <box style={{ position: "absolute", left: `${100 * fraction}%`, top: "50%",
        margin: -12, width: 24, height: 24, borderRadius: grabbed ? 3 : 12,
        backgroundColor: focused ? "#ffffff" : "#fdc550" }} />
    </box>
  ),
  switch: ({ on, focused }) => (
    <text style={{ color: focused ? "#fdc550" : "#ffffff" }}>{on ? "On" : "Off"}</text>
  ),
}
```

- A skin supplies the contents of one control. Style its outer bounds on the element or in `theme.style`. Supply a size when all the artwork is absolutely positioned. An explicit `skin` wins over the theme. `skin={false}` restores the stock drawing. Use `focusRing` to request or suppress the default focus indicator. The state includes focus, hover, activation, capture, disabled status and the original children.
- Return any arrangement of text, PNG images, boxes and animation. Images support cropping with `cut` and recoloring with `tint`. Put clickable siblings alongside the control. An overlay with `pointerEvents="none"` lets the pointer reach what is underneath. Use `disabled` to skip a control during navigation.
- The slider's `fractionAt` and the selector's `indexAt` map pointer positions to a fraction or an option index. Their theme equivalents are `sliderAt` and `choiceAt`. Set either local mapping to `false` to use the stock mapping. The game receives layout coordinates relative to the padded content, with transforms undone. For instance, `fractionAt={({ v }) => 1 - v}` increases upwards. Keyboard adjustment, clamping and stepping stay with the slider.
- For a new interaction, use `<control>`. Its `hitTest` can define a shape. `onPointer` receives down, move and up, including moves and release outside the control after a press. `onWheel` receives the wheel delta. `onAction` handles activation with Enter or a controller, plus any directions the control requests. Remaining directions move focus. See `ichor help Control`.
- `theme.cursor`, `theme.tooltip`, `theme.dragPreview` and `theme.scrollbar` take JSX renderers or `false`. The cursor and drag preview start at the pointer, so negative margins position their hotspots. Tooltips use screen coordinates. Scrollbars use the list viewport. These decorations keep input with the controls underneath.
- `theme.screen` receives the name, layer and root of each screen, including engine overlays. Return the root, wrap it, replace it or return `null` to hide the drawing. The screen's pause behavior stays active. Use `modal: true` on any screen to show it only when explicitly opened. A screen can handle Escape and controller Back with `back`. Give a control `first` to choose the initial focus.
- `world.uiSize` gives the width and height in layout pixels and the scale. By default a picture 1080 pixels tall has scale 1 before the player's interface size is applied. For a different design size, pass e.g. `uiScale: (w, h) => Math.min(w / 1440, h / 900)` in `game.ts`.

## Device controls and storage

A game decides what to keep. The live controls are `audio`, `graphics`, `input` and `ui`. The game can read storage in `display()` before renderer creation, and set the live controls in `start()` once per session. Changing places or restoring a snapshot leaves those controls alone.

```ts
import { audio, game, storage } from "ichor"

export default game({
  title: "Home",
  first: "home",
  start() {
    const volume = storage.read("volume")
    if (typeof volume === "number" && volume >= 0 && volume <= 1) audio.volume = volume
  },
})

export function changeVolume(value: number) {
  audio.volume = value
  storage.write("volume", value)
}
```

Call storage from callbacks after the modules have loaded. Reads return a copy or `undefined` for a missing key. Each write atomically replaces one value. `storage.remove(key)` deletes it and `storage.list()` returns the keys. `storage.entries()` reads just the metadata, newest first. See `ichor help storage`. The separate `thumbnails` API captures and removes named images independently of these records.

## Multiplayer

For shared-device play, read `input.keyboard` and `input.gamepads` in a callback. Each pad has an ID, button presses, held buttons, two sticks and two trigger amounts. Set `input.primaryPad` to one ID to reserve the built-in controls for it, or to `null` to handle every pad yourself. The default is `"auto"`. This works offline and alongside a network connection.

### Connecting

Import `multiplayer` from `"ichor"` in a client callback. Use the same protocol name on both ends or configure compatible names on your Blood server. Omitting the protocol uses the game title. Joining accepts a hostname, IPv4 address or bracketed IPv6 address followed by a port. Hosting requires a bind address. Port zero asks the OS to choose a host port.

- **Player host with TLS** — Call `multiplayer.hostTLS("0.0.0.0:9000", "my-game/1")`. After `ready`, share the reachable address and `multiplayer.invite` privately. Players call `multiplayer.joinTLS("192.168.1.10:9000", { invite }, "my-game/1")`. Ichor creates a temporary certificate. Starting a new host replaces the invite. Keep invites out of logs and saved worlds.
- **Dedicated server with TLS** — Call `multiplayer.joinTLS("play.example.org:9000", {}, "my-game/1")`. Verification uses system trust and the address name. You can supply an explicit certificate name such as `{ serverName: "play.example.org" }` when dialing a different address. A certificate failure ends the connection.
- **Plain TCP** — Call `multiplayer.host("0.0.0.0:9000", "my-game/1")` and `multiplayer.join("192.168.1.10:9000", "my-game/1")`. All data, including private state and reconnect tickets, travels unencrypted.

The optional final argument takes `datagrams` and application-defined `credentials`. A custom Blood server can inspect the credentials before admitting the client. Use TLS to keep credentials confidential in transit. The built-in host trusts participants and forwards requests. Game-specific validation belongs to the Blood server.

To run the same Blood server while playing and on a dedicated machine, give `ichor play` or `ichor pack` the option `server=PROGRAM`. Both `host` and `hostTLS` then launch that program. The script API stays the same. See [hosting from Blood](../pkg/multiplayer/README.md#reuse-a-server-while-playing) for setup and shutdown.

```ts
multiplayer.joinTLS("play.example.org:9000", {}, "my-game/1", { datagrams: true })
```

Enable datagrams on the server too, with `--udp` or the same hosting option. TLS sessions use authenticated DTLS datagrams. Plain sessions use plain UDP. `datagrams: "required"` rejects a server that lacks the capability. Firewalls can still block the path. Check `supportsDatagrams` for negotiation and `maxDatagramBytes` for actual usability. A `transport` event reports a change. Its `sequence` is the payload budget, or zero when unavailable. Reliable traffic works independently. The game chooses whether to wait, switch to a reliable message or continue without updates.

### Receiving and sending

Define `network({ world, player, event })` in `game.ts`. It runs before the simulation step, including while a local menu pauses the world. A `sync` event begins fresh or resumed catch-up. `multiplayer.progress` shows records applied and snapshot bytes. At `ready`, the full view is available in `multiplayer.states` and `multiplayer.peers`. Historical state and roster entries generate no individual game callbacks.

The server finishes the changes pending at the end of the initial pass before sending `ready`. Gameplay can continue throughout catch-up. Newer changes may arrive immediately after `ready`.

Overlapping commits that grow beyond the client's 1 MiB batch budget or a visibility change during delivery can trigger another `sync` on the same connection. Wait for the next `ready` to read the complete view or send commands again. If a permission change interrupts a partially written frame, the server can close the connection to protect the remaining bytes. Reconnect to get the current view.

- `send(data, target?, options?)` queues a reliable one-time message. The built-in server forwards to the target or, by default, all other peers. `options` can set a `stream` from 0 to 65535, `priority` of `"urgent"`, `"normal"` or `"background"`, and a numeric `tag` to identify local errors. Ordering holds within each stream. Priority applies before handoff to TCP. Already-written bytes and retransmission of missing TCP data can delay every stream.
- `update(data, target?, options?)` sends a replaceable, sequenced datagram. A newer unsent update supersedes the previous one on its stream. Use distinct stream IDs for independent updates. Set `lifetime` in seconds to control expiry in local queues. The default is 0.1. Over-budget payloads are refused. Applications decide how to respond to gaps.
- `publish(key, data, target?, options?)` and `remove(key, target?)` request changes to retained state. The forwarding host associates a record with its sender, key and target. Public changes also reach the sender. Only the target receives a private change. A custom server chooses what to accept and who sees it. `multiplayer.get(key, owner, target)` defaults to public server data. Use `multiplayer.peer` as target for private server data. A missing or unavailable value returns `undefined`.
- If `multiplayer.supportsDatagramState`, pass `{ datagram: true }` as the fourth argument to `publish` on each write to prefer UDP for later versions. The request to the host is reliable. First deliveries, atomic changes, oversized records and repairs use the stream. Losing a final update or removal still leads to convergence when the stream is healthy. Check `event.datagram` for actual delivery. One-time `update` calls have no such repair.
- Supply plain JSON, an `ArrayBuffer` or a `Uint8Array`. Read JSON in `event.data` and binary data in `event.bytes`. `get` returns the value or a `Uint8Array`. Treat installed values as read-only. A binary view sends only the selected slice.
- `transfer(bytes, target?, stream?)` returns a local transfer ID or `false`. A separate stream leaves room for other traffic. `cancel(id)` requests cancellation of unsent data. A late cancellation produces an `error`. Only complete transfers produce `transfer` events. The default aggregate transfer limit per connection and direction is 16 MiB.

A successful send means the command entered the local queue. A full command queue or unavailable connection returns `false`. Invalid arguments can raise a refusal. Later failures arrive as `error` events with a reason in `event.key`. Related state changes from a server commit share a `batch` and are installed together before callbacks. There is no ordering guarantee between ordinary messages, state and datagrams.

On `disconnected`, call `multiplayer.reconnect()` during the grace period to recover the same peer. Pass refreshed credentials if needed. A complete checkpoint can resume. If either side lacks the matching view, the next `ready` follows a fresh snapshot. `leave()` cancels setup or ends a session, including any local host.

After `ready`, check `multiplayer.stats` for the negotiated frame, state batch and transfer limits. `state_checkpoint` tracks the network worker's installed view. Your callbacks can still be draining older batches. The [counter reference](../pkg/multiplayer/README.md#reading-the-counters) covers traffic, datagram feedback, queue age and replication. A network disconnect leaves a final sample available until the next attempt or leave.

### Packing binary fields

```ts
import { bitWriter, bitReader, multiplayer } from "ichor"

const bytes = bitWriter().uint(7, 4).quantized(0.42, 0, 1, 12).finish()
multiplayer.send(bytes)

// Decode the same layout in a network callback with a binary payload.
const reader = bitReader(bytes, 16)
const tag = reader.uint(4)
const value = reader.quantized(0, 1, 12)
reader.finish()
```

Use the same widths, order and ranges on each end. The [Blood example and format](../pkg/multiplayer/README.md#packing-binary-fields) apply to any transport. The writer also supports single-bit `flag` and signed `sint`. Integer widths are 1–53 bits. Quantization rounds to the nearest of `2^bits` values including both endpoints. Use 1–32 bits. The maximum error is half a step plus floating-point rounding. Out-of-range values throw.

The optional argument to `bitWriter` is a byte budget. `writer.bitLength` reports the number of data bits. `bitReader` borrows a byte array or buffer. Specify the exact bit length when possible to exclude padding. Always call `reader.finish()` to check for extra data. Catch `RangeError` and discard malformed input before it affects the game.

### Local multiplayer playtesting

Launch the actual game with named clients in separate processes. Each has its own game VM, controls, network worker and temporary save directory. The first client hosts by default. `host=dedicated` starts a separate Blood process. Both modes accept [a custom Blood server](../pkg/multiplayer/README.md#reuse-a-server-while-playing) with `server=PROGRAM`. Omit it to use the built-in forwarding host.

```sh
ichor local help
ichor local game=FOLDER clients=alice,bob
ichor local game=FOLDER clients=alice,bob,cy host=dedicated run=steps.jsonl
ichor local game=FOLDER clients=alice,bob windows=alice run=-
```

Without a scenario, the default is a window per client. Close a window to end that interactive session. `mode=headless` without a scenario starts and connects the clients once, reports the result and exits. With `run`, the default is headless. Set `mode=window` for all windows or `windows=alice,bob` for selected ones. Headless clients use the normal simulation with a no-op graphics device and need no display. They still load the game assets. Use `size=960x540`, `place=NAME` or `light=raster` as needed.

The launcher calls the same host and join APIs as game code before the first live tick. They replace any startup connection request. The default protocol is the game title. Select another with `protocol=NAME`. Connections use a loopback port chosen by the OS, TLS and optional DTLS. Use `secure=0` for explicit plain connections, `datagrams=0` to disable datagrams, and `credentials=FILE` for a private JSON object mapping client names to game-defined admission data. Keep it outside the game and the scenario. Invites and credentials go through private pipes. The default startup timeout is 60 seconds. Set `startup=SECONDS` for large games.

#### Driving a session from an agent

Use one JSON object per line. With `run=-`, read the initial report, write one line to stdin, flush, and read one reply from stdout. The initial reply maps names to peer numbers. Use names in later commands even when peer numbers vary between runs. EOF ends the session. To repeat a scenario, save its input lines and use `run=FILE`. The clients run in real time during checks. Wait for observations rather than assuming a tick count or connection order.

Here is a scenario for three clients named `alice`, `bob` and `cy` on the forwarding host.

```jsonl
{"op":"publish","client":"alice","target":"bob","key":"one","data":7}
{"op":"wait","client":"bob","record":"one","owner":"alice","target":"bob","equals":7}
{"op":"wait","client":"cy","record":"one","owner":"alice","target":"bob","exists":false,"stable":0.2}
{"op":"interrupt","client":"bob"}
{"op":"publish","client":"alice","target":"bob","key":"one","data":8}
{"op":"reconnect","client":"bob"}
{"op":"wait","client":"bob","record":"one","owner":"alice","target":"bob","equals":8}
{"op":"check","client":"cy","record":"one","owner":"alice","target":"bob","exists":false}
{"op":"do","client":"bob","command":"emulate direction=download loss=0.05 seed=17"}
{"op":"publish","client":"alice","key":"shared","data":true}
{"op":"compare","client":"alice","other":"bob","record":"shared","owner":"alice"}
```

- `do` accepts `press`, `look`, `click`, `type`, `drag`, `emulate` and `help` commands, for example `{"op":"do","client":"alice","command":"press f seconds=0.1"}`. A successful input command can precede the game tick that consumes it.
- `send`, `update`, `publish` and `remove` submit ordinary client requests. Supply JSON `data`, a state `key`, and optionally a named `target`. Use `stream` for messages or updates and `datagram:true` for state. Custom servers still decide what to accept. Use normal game inputs to exercise the game's own sending code.
- `interrupt` closes one connection and waits for its disconnected status. `reconnect` waits for the same peer to be ready. An automatic game reconnect can race a manual interruption. The worker keeps serving a player-hosted session during a local interruption.
- `inspect` returns connection information. Select a dotted `path` such as `game.score` for a field of `world.state`, `stats.queue_p99`, `peers`, `datagrams`, `states` or `events`. For a single record, specify `record`, optional `owner` and `target`, and an optional path inside its value. Owner defaults to the server. Target defaults to public. Binary observations use a hex string under `hex`. The inspection limit for one binary value is 256 KiB.
- `mark` moves the named client's event cursor to the present. Then use `{"op":"wait","client":"bob","event":{"kind":"message","peer":"alice","stream":7}}`. An explicit `after` cursor overrides the mark. The log contains up to 256 callbacks observed by that client's script. Use `capture=1` for event bodies and `path` to select a field such as `data.amount`. Oversized bodies are marked `omitted`. Record and game inspections are explicit and can reveal game data. Keep their output private.
- `check` tests an observation immediately. `wait` retries for up to `timeout` seconds (default 5). Supply `equals` or `exists`. Event filters default to `exists:true`. Use `stable` seconds for repeated matching samples. A disconnected view cannot pass a missing-record check.
- `compare` checks the selected values on two named clients. Both values need to exist. Omit the selector for all visible records ordered by owner, target and key. Use `same:false` to require different values. Comparisons support the same `timeout` and `stable` options. Clients sample independently, so wait for comparable game states when they change continuously.

Every step returns JSON with `ok`, its one-based `step`, `op`, the addressed client and its `observed` reply. A comparison also has `other` and `compared`. The first failure ends the run with a reason and a nonzero exit. On completion or failure the runner closes its clients and host, then removes the save directories. The game build cache is shared. Control requests including client names are limited to 4096 bytes and individual replies to 2 MiB. Select a smaller field for large views.

Run `python3 tools/check_multiplayer.py` from the repository root after building Ichor to check this workflow headlessly.

### Network emulation

Apply network conditions to a named development client without modifying the game. For example, with a running `ichor play name=second game=FOLDER` session, use these commands from another terminal.

```sh
ichor do name=second emulate direction=download latency=0.08 jitter=0.02 loss=0.05 seed=41
ichor do name=second emulate direction=upload bandwidth=64000
ichor do name=second emulate
ichor do name=second emulate reset=1
```

Settings persist across reconnects and affect only this client. With no arguments, read the settings, counters, requested `revision` and worker's `applied` revision. Fields omitted from an update retain their values. The default direction is both. Use `run=FILE` with a line like `emulate latency=0.05` at launch to include initial setup.

Times are seconds, bandwidth is bytes per second, and chances are fractions from 0 to 1. Loss, duplication and reordering affect UDP and DTLS. Use `stream_stall` and `stall_delay` to simulate a delayed reliable stream without corrupting it. See `ichor do help emulate` and [how the simulator works](../pkg/multiplayer/README.md#reproducing-network-conditions).

### Timing and recording

A background task runs the live client and the default forwarding host. A custom player host runs in its own process. Only the game loop calls scripts. The command queue accepts up to 4,096 requests, 4 MiB of ordinary data and 16 MiB of transfers per handoff. Session switches discard obsolete commands and events. The task sleeps without opening sockets during offline play.

Reliable input pauses after 4,096 queued events or an estimated 4 MiB, allowing one bounded poll to cross the threshold. The host and UDP path keep running. Each game tick normally takes up to 256 reliable events or 256 KiB, finishing the current commit or transfer. Long stalls can still reach a connection timeout.

Only the latest unreliable update per sender and stream waits. Its queue separately holds up to 4,096 updates or an estimated 4 MiB. At capacity the oldest queued stream is evicted. A tick takes up to 128 updates or approximately 256 KiB from this queue. An update can be discarded if its sender has left, resumed or has yet to appear in the game’s peer list. An optional positive `maxUpdateAge` in connection options expires it after that many seconds in the game queue. Inspect `multiplayer.gameQueue` for estimated backlog, delayed reads, replacements, overflow, expiry, stale updates and waits.

`multiplayer.now` and `event.received` use the local monotonic clock. Their difference includes time waiting for the game callback. `multiplayer.clock` estimates server time with drift and uncertainty and becomes null on disconnect or stale samples. `event.server` uses the server's clock. Treat `event.sent` as a claim by the sender. Read `multiplayer.stats` and `multiplayer.streams` for sampled queue, byte and loss counters.

`multiplayer.available` is false for tests, bots and replay. Development marks store incoming event metadata, timing and raw bytes. Outgoing commands, invites and native reconnect tickets are excluded. Received application data may include private values, so protect the marks. Recording stops for the place after 64 MiB of network input. Packed games skip recording. Replay reads the original inputs without opening connections or sending requests.

See `ichor help multiplayer`, `ichor help MultiplayerEvent` and the [Blood server guide](../pkg/multiplayer/README.md) for deployment options, limits, admission and custom server logic.

## Optional pause screen

A screen declared with `modal: true` pauses play and takes input while open. Use any filename. Escape and controller Menu go to the front screen’s `back` handler first. An unhandled Back closes the active modal, or calls `game.back` when there is none.

The following game opts into the standard library. Each part is independent. The game can also open its own modal, or use storage without a menu.

```ts
// game.ts
import { game } from "ichor"
import { standardSettings } from "ichor/standard"

export default game({
  title: "Home",
  first: "home",
  display: standardSettings.display,
  start: standardSettings.start,
  back: ({ world }) => world.openScreen("break"),
})
```

```ts
// ui/break.tsx
import { pauseMenu } from "ichor/standard"

export default pauseMenu()
```

`standardSettings.save()` persists the current controls. The optional menu supports preview, save, discard and reset. Use `pauseMenu({ saves: false })` to leave out the checkpoint controls.

## Animated screens

Use the animation props on any JSX screen. Run `./build/ichor help motion` for a complete pause menu.

```tsx
import { motion, stagger } from "ichor"

function Choices({ pick }: { pick: (name: string) => void }) {
  return <motion.box initial="hidden" animate="shown" exit={{ x: -600 }}
    transition={{ delayChildren: stagger(0.06) }} style={{ gap: 16 }}>
    {["Map", "Items", "Skills"].map(name =>
      <motion.button key={name} press={() => pick(name)}
        variants={{ hidden: { x: -400, opacity: 0 }, shown: { x: 0, opacity: 1 } }}
        whileFocus={{ x: 40, rotate: -4 }} whileTap={{ scale: 0.92 }}
        transition={{ type: "spring", stiffness: 300, damping: 24, opacity: { type: "tween", duration: 0.2 } }}
        style={{ width: 360, height: 96, fontSize: 48, backgroundColor: "#ed3048" }}>
        {name}
      </motion.button>
    )}
  </motion.box>
}
```

- Give each item a stable `key`. A changed target starts from the current pose. Removing a keyed child keeps it visible during its `exit` while its parent remains. Put `exit` on the root when hiding a whole screen. Use `initial={false}` to skip the entrance.
- Times are seconds on `world.uiTime`. Use an array for keyframes, as in `animate={{ x: [null, 32, 0] }} transition={{ times: [0, 0.3, 1], duration: 0.4 }}`. The leading `null` takes the current value. Use `repeat: Infinity` for a loop and `repeatType: "reverse"` to alternate directions.
- `whileFocus` follows selection, `whileHover` follows the pointer and `whileTap` pulses for 110 ms on activation. For motion without flex layout, animate `x`, `y`, scale, skew or rotation. Angles are degrees and origins are fractions of the box.
- A `clipPath` polygon clips children and pointer hits. Animate matching point counts for a wipe. A PNG `maskImage` affects visible alpha only. Set `characters` on text and animate `characterProgress` from 0 to 1 to bring in the letters one by one.
- See `ichor help Style` for gradients, outlines, shadows, blend modes, local blur, halftone and distortion. `ichor help UIShader` shows how to write a custom pixel effect with up to 16 arithmetic instructions and animate `shaderPhase`.

## Light

Rules and tests can ask how bright a place is (`world.light`, `player.lit`), also without a picture. `pkg/light` works that out from the lamps, the sky and what stands between, with light that bounces off walls. Doors that are shut, furniture and lamps that are off or carried around all count. `lit: false` in a `pose` turns off what glows in a model, in the picture and for the rules.

## Spawning, lines and shots

- `runtime/spawn.ts`: the bodies and the pictures of all things are made when a place is loaded. For each kind that a file spawns there are spare ones, as many as `most` says, whose numbers come after those of what the place has. `world.spawn` gives one out, and `remove` hands it back. A kind without `most` can't be spawned.
- `runtime/shots.ts`: a line first asks the engine what it meets (`host.strike`), and then goes through the people, each of whom is a capsule for the body and a ball for the head. So a test without a picture gives the same as the game.
- What flies (`body: "flying"`) goes along one such line in each tick, so nothing is too fast to meet a wall. In the engine it is thin.
- `heldAim` in `shots.ts` works out where something is that someone aims with: its barrel goes through the point where a shot goes. It hands that to the engine with the places for both hands. `pkg/people/aims.blood` moves the body as in the recorded clips `stance_aim_*`, `act_shoot_*` and `act_reload_*`, keeps the thing at its place, and puts both hands on it.
- `runtime/worn.ts` tells which things are worn and which one is in the right hand. `pkg/people/worn.blood` has the places on the body, which go with a bone. How a hand has a thing comes from `hold` of its model or its kind, which `runtime/facts.ts` reads.
- `pkg/people/eyes.blood` moves the player's figure so that its eyes are at the camera, and holds things where the picture shows them. `pkg/scene/crown.blood` splits the head off that figure. The camera's own rays go past the head, and light and mirrors meet all of the figure.
- `pkg/game/range` is a small game that `pkg/game/spawn_tests.blood` plays, with all of this in its tests.

## Effects

`self.effect("sparks")`, `world.effect("dust", at)` and `effect: "fire"` in a pose are effects by their names, and `ichor help effects` lists them. There is no editor for them: a name decides how something looks, and `size`, `color` and `toward` are all that a rule can change.

- The world keeps of each one its name, its place, when it began and a number (`EffectState` in `runtime/effects.ts`). All that is by chance in it follows from that number, so a replay shows the same.
- `app/effects.blood` works out the picture: pieces that fly and bounce, as copies of models or as sparks, and plumes of fire, smoke and dust. `pkg/render/effects.blood` hands the last two to `shaders/passes/sparks.h` and `shaders/passes/plumes.h`. A test does none of this.
- `pkg/game/effects.blood` has the light of fire, sparks and embers. It is one of four lamps that no ray meets, in the picture and for `world.light` alike, and the brightest effects have them.
- Smoke and sparks are drawn over the picture, so mirrors do not show them, and they throw no shadows. Pieces that are copies do both.

A new effect needs a line in `EFFECTS` of `runtime/effects.ts` and in `EffectName` of `ichor.d.ts`, and its look in `flights_of` or `plumes_of` of `app/effects.blood`.

## Snapshots and checkpoints

`world.snapshot()` returns an opaque string containing simulation state, including kernel data and physics. It excludes screen state, player storage and device controls. Exact physics is the default when paused. During play the default captures moved objects, speeds and spins. Override either with `world.snapshot({ exact: true })` or `{ exact: false }`. A restore takes effect between ticks.

```ts
import { storage } from "ichor"
import type { World } from "ichor"

export function checkpoint(world: World) {
  world.atEnd(() => storage.write("run", world.snapshot()))
}

export function resume(world: World) {
  const run = storage.read("run")
  if (typeof run === "string") world.restore(run)
}
```

`standardSaves` in `ichor/standard` implements named slots with metadata and thumbnails. Call `standardSaves.save(world)` to write the default slot, `auto`. The game decides when to checkpoint. Its storage keys begin with `save_`. `standardSettings` uses `settings`. Games using those helpers should choose other keys for their own data.

`ichor play` uses the game’s `out/player` directory and `ichor serve` uses `out/agent`. A packaged game uses its own directory under the player’s application data. Tests, bots and replays use isolated memory stores.

## Marks

Whoever plays in a window presses M at a moment that is wrong. `app/again.blood` then writes `out/marks/N.play`, which has how the place began and one line for each step since, with what `engine_tick` got. The same lines give the same world again, so `ichor do replay mark=N` shows it, and `ichor run mark=N` plays it without a picture and runs code at its end. `N.json` has what the game was like at that moment, for `ichor brief`, and `N.png` is the picture. `ichor done "SENTENCE" mark=N` removes them.

## Kernels

A game can have Rust files in `kernels/` for work on many numbers. `ichor help kernels` shows the example in `script/kernels/example/`. The kernel tests run those same files in a temporary game. You can play a complete example in `games/moths`.

1. `runtime/rust.ts` reads the Rust files. It finds the functions with `#[kernel]` and the structs with `#[state]`, and refuses types that can't go between Rust and a rule. It writes `out/kernels.d.ts` with their types for TypeScript, and copies of the files in `out/kernels/` with the code around each kernel behind the last line, so all lines keep their numbers.
2. `pkg/game/kernels.blood` calls `rustc` for `wasm32-unknown-unknown`, and `clippy-driver` when it is there. A game whose files are the same as last time needs neither. `kernels/ichor.rs` is the crate that kernels use. It is compiled into `build/kernels` once for each version of Rust.
3. `runtime/kernels.ts` turns what a rule gives into bytes, and the bytes that come back into values. The order of the bytes is that of `Data` in `kernels/ichor.rs`.
4. `pkg/script/kernels.blood` runs the WebAssembly in wasm3, inside the engine. Each call begins with the same memory and ends after a fixed number of steps, so it gives the same bytes on every system.

A `#[state]` struct is bytes for the scripts, with a text of all its fields and how it was made. `saved` in `runtime/kernels.ts` puts it into plain data, and `revived` takes it out again. Everything that writes the state of a world into a file has to use them. `JSON.stringify` alone gives a few words such as "moths.Swarm, 469 KB".

`runtime/cost.ts` counts the work of each rule. A rule that takes more than 2 ms in each tick of a test is a failure, which points to kernels. It counts steps of the scripts, so it is the same in every run.

## Figures from other models

`ichor add character FILE game=GAME name=NAME` makes a figure out of a model of a person: glTF, GLB or VRM. `tools/add_character.py` does the work, which takes a few seconds, and `uv` has to be there for it. `ichor check body FILE` only says what it would find wrong.

- The file says what is what, or `FILE.body.json` beside it does: which node is which bone, by the names of VRM 1.0, who it is, and what each material is. `tools/figure_told.py` reads that, checks it and refuses what is missing or wrong, all at once. `ichor help bodies` and `script/new/BODIES.md` tell what a body needs. Nothing is found out from names, colors or shapes.
- The skin keeps its weights. A bone that people of the library lack goes with the one that it hangs on, or with the one that `follows` names.
- The figure keeps its own lengths. `skins[0].extras` in its glTF file says how the places in a clip become those of the figure, and `Clip.at` in `pkg/scene/bones.blood` applies that.
- `skins[0].extras` also says who it is, how high it and its eyes are, and which bone is which, and each material says its `layer`: skin, clothes, hair, eyes and so on. `pkg/scene/figure.blood` reads that, for people of the library too, and refuses a figure that lacks something with the name of the file and the field. Shaders know skin, clothes, hair and eyes by flags of the material and by its pictures.
- It is in `GAME/assets/figures/NAME`. `GAME/out/NAME.png` shows it in poses. Look at that before you use it.
- Its materials have names such as `NAME_cloth_0`. `ichor do material` says which one is in the middle of the picture, and with `fabric=wool` behind the name it gets the threads of wool.

A model with bones that are not those of a person becomes an animal or another creature. `NAME.animal.json` beside the model says which bone is which, what each material and each clip is, and how fast the animal goes. `tools/creature_file.py` reads it, and has a text for each field. Where the file is missing, `ichor add character` writes it with empty fields, and `creature_plan.py` draws the bones and clips that there are to choose from. `tools/creature.py` measures the body and puts it on the ground in its size, `creature_borrow.py` gives it the clips that it borrows from another animal, and `creature_gait.py` makes the gaits that the file asks for out of its walk. `creature.json` beside the figure tells `pkg/people/creature.blood` and `runtime/animals.ts` how it is built. `uv run tools/animals.py` makes the animals of the library, whose files are in `tools/labels/animals`. `uv run tools/check_animal.py` checks all of that on an animal of boxes.

## Movements from other files

`ichor add clip FILE game=GAME name=NAME does="WHAT SOMEONE DOES" speed=METERS_A_SECOND loops=yes|no` makes a movement out of the animation of a person in a glTF, GLB or VRM file. `tools/add_clip.py` does the work. The file says which bones it has as a body does, and the animation can have `does`, `speed`, `loops`, `way`, `height`, `stands` and `hangs` in its `extras`. `height` says what is as high as the game has it: `ground` (the lower foot, when nothing is said), `seat`, `water`, or `file` for the ground of the file at y = 0. `stands=1.2,2` says between which seconds of the clip the lower foot is on the ground.

- Each bone turns as in the file, beginning from the pose at rest, or from the second that `rest=` names. The length of the legs says how far the hips go. Hands keep their distance to each other and to the body.
- It is in `GAME/assets/clips/NAME.gltf`, once for women and once for men. `tools/clip_says.py` writes what a clip says about itself into its `extras`: `for`, `does`, `speed`, `loops`, `way`, `hangs`, and when feet are on the ground.
- `hangs` says of the `left` and the `right` hand when they hang beside the body, are on the hips or move freely around it: `true`, or a list of `[from, to]` in seconds. `pkg/people/outline.blood` takes such an arm out of a body or clothes that are wider than the figure of the clip. It goes over to that within the first 0.2 s of a span and back within the last ones, and otherwise stays where the clip has it.
- `act` plays it once and `stance` until something else is said: its last pose stays when it does not loop. `runtime/stances.ts` has the stances of the engine, and `pkg/people/stances.blood` plays them. While someone walks, a stance whose `way` is `"arms"` has only those, and one with `"walks"`, `"along"` or `"up"` goes on as fast as they get on.
- `tools/moves.py` made the movements for action games that way, for the library. `tools/labels/moves` has what the bones of its files are, and in `taken.json` the names that the engine plays itself.

## Rules for the runtime

- All that can change is plain data in the state of the world, so that it can be saved and compared. No hidden variables.
- No clock and no random numbers but those of the world. A test gives the same result each time.
- A mistake in a game ends in a `Refusal`: what is wrong, the file and line, the valid choices, and an example that works.
