# Working on a native Ichor game

Run `LAUNCHER` from this directory. Below, `ichor` stands for that command.
From the engine root you can also run `bin/ichor try game=FOLDER`.

## Where to edit

- `game.blood` exports `project.game() -> ichor.game.Game<State>`. Keep additional Blood files in `namespace project`. Edit source here. `out/native/` is generated and may be replaced at any time.
- Keep game logic and data in your own `State`. `tick` receives mutable state and `ichor.game.World`. Optional `start` runs on each place entry, `event` receives multiplayer events, and `draw` presents the current state. Add `inspect` returning JSON to expose useful state to agents.
- `ichor help native` explains the lifecycle, UI, input, physics, audio and saves. Look up fields and methods with `ichor help Input` or limit the search to methods with `ichor help World.` or `ichor help Canvas.`. Use `ichor help rendering`, `ichor help multiplayer` and `ichor help bodies` for specialized guides.
- Keep game assets under `assets/`. Use `ichor help models`, `ichor help materials`, `ichor help sounds` or `ichor help clips` to find names. `ichor add model assets/NAME.glb` inspects a model and prepares its material definitions.

## How to check a change

- `ichor check` type-checks the game. `ichor test` runs native Blood tests. `ichor test test=WORD` selects matching tests. Put tests beside the code, as in the starter.
- `ichor try` runs tests, builds the player, loads each place and takes an initial step. `ichor run frames=120 held=w press=space` drives the game headlessly and returns the inspected state. `ichor run input=steps.json` reads an array of `ichor.game.Input` values. These runs use private storage.
- `ichor brief` lists places and marks. `ichor plan` draws an overhead view. `ichor bots runs=3 seconds=10` uses your optional bot callback or a repeatable mix of keys.
- `ichor play` opens a window. `ichor serve size=1280x720` runs a renderer without a window. In another shell use `ichor do game`, `ichor do press w seconds=1`, `ichor do screens`, `ichor do shot out=out/now.png` and `ichor do quit`. Relaunch after changing native code.
- `ichor do mark` records the inputs so far. Use `ichor run mark=1` to reproduce a mark headlessly or `ichor do replay mark=1 pictures=4` to see it. Use the number returned by the command.
- `ichor build` prints the linked executable path. `ichor pack` builds a distribution for the current platform. Use `ichor done "What changed"` if you want a successful check recorded in `journal.md`.
