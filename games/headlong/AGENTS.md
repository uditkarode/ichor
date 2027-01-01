# How to work on this game

This folder is a whole game. The engine reads it, and you write it: strict TypeScript, and nothing else. Below, `ichor` stands for the command `../../bin/ichor`. Run it in this folder, or add `game=FOLDER`.

1. `ichor brief` shows the game on one screen: what is in it, what the last check found, and moments that the human marked because something is wrong there.
2. `ichor help` lists the commands and the files. `ichor help WORD` tells about one of them, with an example that works: `kind`, `place`, `put`, `character`, `screen`, `motion`, `test`, `buildings`, `sounds`, `light`, `hands`, `aiming`, `worn`, `bodies`, `effects`, `models`, `storage`, `snapshot`, `saves`, `settings`, `pauseMenu`, `texts`, `controls`, `gamepad`.
3. Change files, then run `ichor try`. It takes seconds. It checks the types, whether things fit where they go, and plays all tests. Each mistake has its line and what would be right. A test has 20 seconds, so begin it near to what it checks, or give it `timeout: 60`.
4. `ichor plan` draws the place from above with the names of all things, in a second. Look at it after each change of a place.
5. Look at the game. `ichor serve size=1280x720` runs it without a window, so start it in the background. Then `ichor do shot out=out/now.png` takes a picture, `ichor do put SPOT` moves the player, and `ichor do replay TEST pictures=6 strip=1` shows a test. It reads changed files again by itself. If something looks too shiny, too dull or too dark, `ichor do material x=640 y=360 rough=0.1 shine=0.8 bright=1.2` changes the material at that point of the picture and keeps it in `materials.json`. Cloth looks like cloth when it says its fabric, as in `fabric=wool`: `ichor help fabric`.
6. `ichor bots` lets many players play and tells where they got stuck.
7. `ichor done "SENTENCE"` checks once more and writes down what works now.

- A test for each rule that matters, and one that reaches the goal of each place, as a player would.
- Say where things go in words, such as `{ in: "office", against: "north" }`. The engine works out the numbers.
- `ichor make "old leather armchair"` finds a model or a material. A place can put any model by its name, and also any `.glb` or `.gltf` file in `assets/`: `put("Old_Chair", ...)` for `assets/Old Chair.glb`. `ichor help models` has the names and sizes. What such a file is made of, only you can say: `ichor add model assets/FILE.glb` lists what it has and writes a script with empty fields.
- `ichor add character FILE name=NAME` makes a figure out of a model of a person, and `ichor add clip` a movement out of an animation. The model says what its bones and materials are, by itself or in a small file beside it: `ichor help bodies`. `script/new/BODIES.md` in the folder of the engine tells how to make one in Blender.
- Keep simulation data in `state`. Use `storage` for values that should survive across sessions. A game chooses when to capture and restore snapshots. The pause menu and named checkpoints are optional imports from `ichor/standard`.
