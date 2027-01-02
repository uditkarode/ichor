# Native games in Ichor

A game is a Blood package compiled into its player. `bin/ichor new games/example` creates the same package as [project](../../project). Run `bin/ichor try game=games/example` from the engine root or `../../bin/ichor try` inside the new directory. Use the Blood version pinned in `workspace.blood`.

## The entry point

Export `State` and `game` in `game.blood`. Additional source files can use the same namespace. The smallest useful package can look like this.

```blood
namespace project

pub struct State { steps: u64 = 0 }

pub fn game() -> ichor.game.Game<State> {
    ichor.game.Game<State> {
        title: "Example", state: State {}, tick, inspect: .Some(inspect)
        places: [ichor.game.Place { name: "home", base: ichor.game.flat() }]
    }
}

fn tick(mut s: State, mut w: ichor.game.World) {
    if w.input.pressed("space") { s.steps += 1 }
}

fn inspect(s: State, w: ichor.game.World) -> str {
    std.json.encode(s.steps)
}
```

The player owns one `Game<State>`. Your code mutates state directly, so you can keep typed collections, reusable buffers and other native data in it. Use `std.Json` for values you choose to persist, transmit or inspect. There is no per-frame encoding of your game state.

## What runs when

1. `game()` constructs the places, initial state and optional hooks. Keep it independent of files and graphics. The player calls `display(storage)` if provided to choose startup options. Set `Startup.resolution` to `"native"` for the monitor dimensions or a size like `"1920x1080"` for a fixed output. The default `"auto"` lets the player decide. `size=` overrides the output. `upscaling` controls the internal rendering resolution separately.
2. The first place is the default. After loading the scene, the player calls `start(mut state, mut w)` if present, then `draw(state, mut w)`. The frame number, elapsed time and delta start at zero.
3. Each update installs the input, delivers received `event` callbacks, calls `tick`, advances physics, increments `w.frame` and calls `draw`. The same callbacks run in headless simulation. Drawing can update the world’s presentation while its state argument stays read-only.
4. `w.enter("other")` changes places after the update. Your state, storage and network session carry over. Each entry resets the frame, clock and random stream. Put place-specific initialization in `start`. `w.quit()` ends play.

`w.input.dt` is the step duration in seconds. `w.dt` includes `w.stage.film.pace`. Use `w.elapsed` for simulation time. Set `w.auto_step = false` and call `w.simulate(seconds)` when you need control over physics timing. `w.random()`, `w.bits()` and `w.in_ball()` use the seeded game stream.

## Controls, world and camera

- `w.input.pressed("space")` is an edge. `down("w")` is held, and `axis("d", "a")` is signed. The same functions accept pad buttons. Use `w.input.pad` for the active controller or `w.input.pads` for individual controllers. `ichor.game.stick` applies a radial dead zone. `raw`, `typed`, `pointer`, `mouse_x`, `mouse_y` and `wheel` are available directly.
- In world space +Y is up, distances are meters and zero yaw looks down −Z. `w.input.yaw` and `pitch` use radians. `w.face(yaw, pitch)` changes the view. A game can keep an `ichor.game.Walker` in state and call `s.controls.step(mut w)` or implement its own controls.
- `p.start(at, yaw, pitch)` sets a place’s spawn. `p.put("crate", "barrel", at, .Loose)` returns a thing index. Use `w.put`, `w.body` and `w.model` for scene changes. `w.physics` is the native `ichor.motion.Motion`. It exposes queries such as `ray` and operations such as `where_is` and `push_thing`. Body IDs and thing indices are distinct.
- Use `p.actor` to add a character. See [bodies](../../docs/BODIES.md) for figures, clothes and movement. `w.stage.ground` holds navigation data when `Place.navigation` is enabled.
- `w.stage.film` controls the camera. Set `directed` to true to supply `eye`, `yaw` and `pitch`. Set `fov_y` in radians. `Film.project` and `Film.ray` convert between world and screen space. `w.look` and `w.light` change lighting. See [rendering](../../docs/game-rendering.md) for custom meshes, instances, shader inputs and image passes.

## UI and sound

Call `w.ui.begin()` for a fresh canvas in pixels or `w.ui.begin(720.0)` for a 720-unit logical height at any resolution. Draw in order with `box`, `text`, `image` and `sprite`. Text Y is the baseline. Colors are `0xRRGGBBAA`. Skip the redraw if the previous UI should remain visible. For a blank screen call `begin` with no drawing commands.

Register hit areas in `draw` using `w.ui.button("name", area)`. In the following `tick`, `w.ui.clicked` and `w.ui.hovered()` read the current input against the previous drawing. The agent command `click name` uses the same controls. `w.cursor(true)` frees the pointer. Use `w.ui.cursor()` for a drawn cursor. See [Still](../../games/still/menu.blood) and [Headlong](../../games/headlong/menu.blood) for working examples of menus, transforms and input handling.

Put PNGs, WAV, Ogg Vorbis and MP3 files in `assets/`. List extra fonts in `assets/fonts/fonts.json`. `w.sound("name")` plays a local sound. Use `w.sound("name", 1.0, 1.0, .Some(position))` for spatial audio. `w.loops` replaces active looping tracks, and `w.music` changes the music. Change `w.settings` and call `w.apply()` for volume, controls and display preferences. `w.display` describes device support. `w.no_room` reports a rejected resize.

## Saves

Use `w.storage.write("slot", value)` and `w.storage.read<T>("slot")` with a JSON-encodable type. Keys are 1–96 bytes. Check the return value of `write`. The player flushes changed keys after an update. Remove a save with `w.storage.remove("slot")`. You choose what constitutes a checkpoint and how to restore it.

`w.capture("slot")` queues a preview. Request the set to show with `w.thumbnails(["slot"])`, draw available ones with `w.ui.thumbnail("slot", area)` and release them with `w.thumbnails([])`. Use `w.remove_thumbnail("slot")` to delete the image.

Development play uses `out/player/`, while the virtual display uses `out/agent/`. Packaged games use the platform’s user data directory. `run`, `bots` and replay use private storage. Recordings include the initial save data and received network events. Treat recordings as potentially sensitive.

## Multiplayer

Use `w.network.host(address)` or `w.network.join(address, options)`. Socket work runs on the network worker. Register `event: .Some(on_event)` with signature `fn on_event(mut s: State, mut w: ichor.game.World, move e: ichor.multiplayer.Event)`. An accepted queue operation can still fail later. Handle errors and disconnects in the callback.

The network view installs each replicated batch before the first callback for that batch. `get` returns a borrowed record while connected. Use `send` for ordered messages, `update` for short-lived datagrams, `publish` for retained records and `transfer` for large binary data. Your game decides which data to send and what it means. See [the multiplayer guide](../multiplayer/README.md) for transports, credentials, standalone Blood servers, reconnects, binary codecs and local multi-client tests.

## Test and inspect

```blood
namespace project

test "only the press counts" {
    let g = game()
    let w = ichor.game.World.empty()?
    g.begin(mut w)
    g.advance(mut w, ichor.game.Input { presses: ["space"] })
    g.advance(mut w, ichor.game.Input { held: ["space"] })
    assert g.state.steps == 1
}
```

This test goes with the small example above. `World.empty()` has no scene geometry, fonts or live sockets. For a loaded place run `ichor try` or `ichor run frames=60 held=w`. `input=FILE` reads an array of [Input](input.blood) objects, one per step. `press` applies to the first step and `held` to every step. An optional `bot(state, world, seed) -> ichor.game.Input` drives `ichor bots`.

The optional `inspect` callback returns valid JSON for `run`, `do game` and local multiplayer observations. Expose values useful for debugging. For interactive edits `do set state.name=VALUE` delivers pairs in `w.input.changes`. Game code chooses which edits to handle. `do mark` records input. Use `run mark=N` for a graphics-free replay or `do replay mark=N` on a display for images. Replays rerun the current code and assets. External effects and changes to the simulation can affect the result.

Use `ichor check` for diagnostics and `ichor test test=WORD` for a focused test. `ichor help World.` searches public declarations. The MCP tools `check`, `test`, `try` and `simulate` use the current source. `reload` rebuilds and restarts the display owned by that MCP session. CLI users can restart `play` or `serve` after changing code. See [the starter guide](../../project/AGENTS.md) for commands.
