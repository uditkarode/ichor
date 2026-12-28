# The scripts of a game

A game is a folder of TypeScript files. This folder has what runs them.

- `ichor.d.ts` is all that a game can use. `ichor help WORD` reads it, so every entry says what it does, and the larger ones have an example.
- `runtime/` is the code behind it. It runs in QuickJS (`pkg/script`), inside the engine.
- `bases/` has the scenes that places can be built on, with their named areas and surfaces.
- `runtime/host.ts` has the questions that the scripts can ask the engine, and `runtime/handover.ts` what they hand over when a place is loaded. The engine's side of both is in `app/game`.

## How a game is loaded

1. `tsrs` turns the TypeScript into JavaScript, which takes some 50 ms. There is no tsconfig: the engine passes the strictest checks itself.
2. The engine runs all files. From what they export it writes `out/names.d.ts`, with the names of kinds, things, areas and so on, and checks the types with it.
3. The scripts hand over the base of the place: the scene, new rooms, and the doorways cut into its walls. The engine loads the geometry, and works out what is solid and where one can walk. Without a picture that takes less than a second.
4. The scripts work out where each thing goes, with questions about that world, and hand over the filling.
5. From then on the engine calls a tick for each frame, or a test calls ticks by itself.

The same scripts run with and without a picture. A test has no renderer, and the host drops what is only for eyes and ears.

## Figures from other models

`ichor add character from=FILE game=GAME` makes a figure out of a model of a person: glTF, GLB, VRM, FBX, OBJ or USD, a folder or a zip. `tools/add_character.py` does the work, which takes a few seconds, and `uv` has to be there for it.

- With bones it finds out which is which, by their names or by where they are. The skin keeps its weights, and bones that people of the library lack go with their nearest one. Without bones it finds the joints from the shape, which has to stand upright, best in a T-pose or an A-pose.
- The figure keeps its own lengths. `skins[0].extras` in its glTF file says how the places in a clip become those of the figure, and `Clip.at` in `pkg/scene/bones.blood` applies that.
- It is in `GAME/assets/figures/NAME`, with `recipe.json`, which says where it came from and what was guessed. `GAME/out/NAME.png` shows it in poses. Look at that before you use it.

## Rules for the runtime

- All that can change is plain data in the state of the world, so that it can be saved and compared. No hidden variables.
- No clock and no random numbers but those of the world. A test gives the same result each time.
- A mistake in a game ends in a `Refusal`: what is wrong, the file and line, the valid choices, and an example that works.
