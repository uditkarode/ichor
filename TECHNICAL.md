# How Ichor works and how to use it

Ichor is a game engine written in [Blood](https://github.com/anomalyco/blood). It runs on Macs with Metal, and on Linux and Windows with Vulkan. Games default to `light=steady` and standalone scenes to `light=paths`. Both use ray tracing. Vulkan also supports `light=raster`.

Time to draw one frame of the café in real time:

| | Picture size | Day | Night |
|---|---|---|---|
| Apple M4 | 1620x1080 | 33 ms | 34 ms |
| RTX 5070 | 2560x1440 | 13 ms | 13 ms |
| RTX 5070 with DLSS 5 | 2560x1440 | 20 ms | 20 ms |

In these tests, the light is traced at half the width and height, and then the picture is scaled up.

## How to run it

For a standalone multiplayer server, see the [Blood server guide](pkg/multiplayer/README.md). The built-in host supports plain TCP and TLS 1.3 with optional UDP and DTLS updates. The [network workload](pkg/netbench/README.md) exercises delivery, visibility and reconnects without the renderer. Blood fetches and statically links AWS-LC when building the host or the engine. [Native game controls and multiplayer](pkg/game/README.md#multiplayer) cover local play and live connections.

You need:

- Blood 0.0.30. On Apple silicon, use Apple Clang 17 or newer. Linux arm64 requires Clang 18 or newer.
- [uv](https://docs.astral.sh/uv/)
- a Mac with Apple silicon, or Linux with [`slangc`](https://github.com/shader-slang/slang) and a Vulkan GPU. The default modes need ray queries, as on an NVIDIA RTX card. See [rasterization](#rasterization) for GPUs without ray queries.

```sh
tools/fetch_bistro.sh       # downloads the street, 2.3 GB
uv run tools/people.py      # downloads the people, 1.7 GB
uv run tools/props.py       # downloads the objects, like food and bikes, 240 MB
uv run tools/materials.py   # downloads the materials that games build rooms with, 290 MB
uv run tools/fabrics.py     # downloads scans of cloth and makes its threads and stitches out of them, 540 MB
uv run tools/nature.py      # downloads the ground and bark of open land, 200 MB
uv run tools/animals.py     # downloads the animals, 21 MB
blood build ichor.main --release -o build/ichor
build/ichor open
```

If you have the people from before their files said who they are and what they wear, run `uv run tools/people.py` again.

The numbers in `shaders/core/threads.h` belong to the pictures that `tools/fabrics.py` makes. When a pull changes either of them, run it again. Cloth whose pictures are missing is refused with the command that makes them.

### Rasterization

Choose `light=raster` when starting `open`, `play`, `serve` or a packed Vulkan game. After building the engine and fetching the game assets, run one of these commands. Replace `FOLDER` with the path to the folder containing `game.blood`.

```sh
build/ichor play game=FOLDER light=raster
build/ichor open light=raster size=1280x720
build/ichor play game=FOLDER light=raster detail=high upscale=1.5
```

Rasterization uses Vulkan 1.3 dynamic rendering, push descriptors, bindless sampled and storage images, buffer device addresses, scalar layout, half precision, BC textures, anisotropic sampling and independent blending. It opens the device without ray queries or acceleration structures. The Metal backend uses the original renderers.

The default is native resolution, a 1024-pixel texture limit and a 1024 × 1024 shadow map. `detail=high` doubles the shadow map dimensions and restores the usual texture limit. Override the texture limit with `textures=`. Set `upscale=2` to render at half the width and height and keep the interface at full resolution. The usual frame budget can change the render resolution during play.

`pkg/render/raster.blood` reuses scene data, animation and cloth simulation. `pkg/vulkan/raster.blood` draws indexed triangles into depth, color and picking attachments. The GPU selects visible copies and writes indirect draw commands for both the camera and the shadow map. `shaders/slang/raster.slang` shades surfaces with sunlight or moonlight, up to twelve nearby lamps, ambient light and fog. Translucent surfaces blend over opaque geometry. Picking uses the opaque depth and instance number.

Lighting is approximate. Only the sun or moon casts shadows. Glass, water and polished surfaces use the sky for reflections. Bounced light, traced refraction, ray-traced photos and debug views, denoising and DLSS are unavailable in this mode. Use `shot` to save the displayed picture.

Run `python3 tools/check_raster.py` on a Vulkan GPU to check rendering, depth picking, mixed index widths and resolution changes with a generated scene. It uses the installed Vulkan driver and needs no game assets or display.

### Controls

| Key | What it does |
|---|---|
| Click | Look around with the mouse. Click again to throw a ball |
| `w` `a` `s` `d` | Move |
| `e` `q` | Move up and down |
| `shift` | Move faster |
| `escape` | Free the mouse |
| `f` | Switch between flying and walking |
| `space` | Jump |
| `v` | Switch between first person and third person |
| `b` | Play as the next person |
| `command f` on Mac, `f11` or `control f` on Linux and Windows | Full screen |
| `command q` on Mac, `control q` on Linux and Windows | Quit |

On Linux, you need a Wayland desktop to open the window. For the sharpest full screen picture, set `size=` to the size of your screen. To see all the options, run `build/ichor`.

### On an RTX card

```sh
tools/fetch_dlss.sh         # downloads DLSS, 115 MB
tools/fetch_oidn.sh         # downloads Open Image Denoise, 64 MB
tools/fetch_dlss5.sh        # downloads DLSS 5 and the tools to run it, 1.2 GB
build/ichor open size=2560x1440 upscale=1.5 between=1
```

You need a C++ compiler and the Vulkan headers for this.

[Open Image Denoise](https://github.com/RenderKit/oidn) from Intel removes the noise from each frame, and then DLSS makes the picture bigger. If you only install DLSS, it does both, but some noise stays. Use `denoiser=dlss` to compare the two. If you install neither, Ichor uses its own denoiser. DLSS has [its own license from NVIDIA](https://github.com/NVIDIA/DLSS/blob/main/LICENSE.txt).

DLSS 5 changes each finished picture so that skin, cloth and light look more real. It needs driver 615 or newer. NVIDIA only made it for Windows, so on Linux Ichor runs it with [Proton](https://github.com/GloriousEggroll/proton-ge-custom). This starts by itself, but `DISPLAY` must be set on your desktop. Use `dlss5=0.5` to make the effect half as strong, or `dlss5=0` to turn it off. Games using the optional pause menu can also turn it off in the graphics panel. While it is off, Proton does not start, and turning it on later takes about 3 seconds. There you can turn on frame generation too, which makes an extra picture between every two drawn ones. If you leave it on automatic, a game uses it when it draws fewer than 60 pictures per second.

With the command above, one frame of the café takes 30 ms on an RTX 5070. Open Image Denoise is 6 ms of that, and DLSS 5 is 5.6 ms.

Pick the settings that fit your screen:

- **60 Hz:** use `upscale=1.5 between=1`. Ichor draws 30 frames per second, and DLSS adds one extra frame between every two, so you get 60. Without `between=1`, you get 33 frames per second and no extra frames.
- **60 Hz without DLSS 5:** use `dlss5=0 upscale=1.5 budget=15`. Ichor draws 60 frames per second and changes the quality to keep that speed.
- **120 Hz or more:** use `upscale=2 between=1`. One drawn frame and one extra frame take 22 ms together. RTX 50 cards can add up to 5 extra frames.

Ichor creates Vulkan pipelines one at a time because concurrent compilation on NVIDIA can produce incorrect ray tracing results. The first start can take a few minutes. Ichor keeps each compiled pipeline in `build/spirv/pipelines` for later starts.

### On Windows

Build a Windows player for a specific game on macOS or Linux. Install CMake, Ninja, Perl, NASM, `slangc` and [llvm-mingw](https://github.com/mstorsjo/llvm-mingw/releases). Build the launcher first. From the engine root, run the following commands with an absolute path to llvm-mingw.

```sh
# Optional, for NVIDIA upscaling and Open Image Denoise
tools/windows/fetch_dlss.sh
MINGW=/path/to/llvm-mingw sh tools/windows/build.sh games/moths
bin/ichor pack game=games/moths for=windows
```

The script reuses the local game's staged sources and builds `games/moths/out/native/windows/ichor.exe`. Windows dependencies are cached in `build/windows/`. Rerun the script after changing game or engine sources. Distribute the folder or zip produced by `pack`. The Windows player can run commands supplied by `run=FILE`. The live `do` and `mcp` commands require Unix sockets on a supported host.

### The café

This is a café in Paris. It copies the camera, the sun and the street from [a real photo](https://commons.wikimedia.org/wiki/File:Paris_75001_Rue_Saint-Honor%C3%A9_Sidewalk_caf%C3%A9.jpg) by Maria Eklind. Run the commands under "How to run it" first, because it uses the same people and objects.

```sh
uv run tools/scan_maps.py   # downloads the scanned people and takes the light of the scanner's room out of them, 1.8 GB
uv run tools/scans.py       # makes the scanned people, 400 MB
uv run tools/honore.py      # makes the café, 600 MB
build/ichor open scene=assets/honore/honore.gltf size=1620x1080
```

Where skin, hair and each garment of these people are, what they are made of and where their bones are is said in `tools/labels/people`. `tools/people_labels.py` tells what the files there have.

To change the time of day while it is open, run one of these:

```sh
build/ichor do set look=night
build/ichor do set look=dusk
```

### The cloth and the clothes

Both need the pictures of the threads: `uv run tools/fabrics.py`.

Use `ichor help bodies` for figures and clips, and `ichor help patterns` for garments. The [native clothing guide](docs/BODIES.md#characters-and-clothing-in-a-native-game) shows how to register a figure, dress it and move fabric with a hand.

For visual checks, add `dlss5=0 without=dlss5` to `play` or `serve`. This disables DLSS 5 and skips loading its Proton helper on Linux. Ordinary DLSS upscaling remains available.

### Take a photo

A photo looks better than the live picture, because Ichor spends more time on it. While Ichor is open, run this:

```sh
build/ichor do photo samples=400 out=cafe.png
```

At 2560x1440 this takes about 12 seconds on an RTX 5070. More samples give a better picture but take longer. On an RTX card with Open Image Denoise, Ichor also removes the noise from the photo.

### Your own scenes

You can open `.glb` and `.gltf` files. Characters with bones in these files do not move. Use `people=0` to remove the people who come with the street.

```sh
build/ichor open scene=Sponza/glTF/Sponza.gltf people=0
```

Ichor shows such a file as it is. The leaves stand still, no lamp is lit but what glows in the file, and nothing can be pushed, until the file says more. When you open it, Ichor lists what it does not say, and what it has to say before a game can use it.

The file says it in the `extras` of its materials, its nodes and its scene. In Blender these are custom properties: `bpy.context.object["wind"] = {"moves": "leans", "root": [0, 0, 0], "reach": 4}`. Turn on Custom Properties when you export. All lengths are in the units of the node, with y up, as in glTF.

| Where | Example | What it does |
|---|---|---|
| Material | `"is": "leaves"` | What it is: leaves, a wall, a road, the pane of a window and so on. `ichor help FileMaterials` has all words. |
| Material | `"shines": "night"` | What glows does so from dusk to dawn. With `"dims"` it has less light at night. Without it, it always glows. |
| Material | `"relief": "shadows"` | The bumps of its normal map cast shadows in the sun. |
| Material | `"gray": 0.45` | The colors of a road, a sidewalk, a curb or the ground go this far towards gray, from 0 to 1. |
| Material | `"finished": true` | The pictures of a wall, painted wood or a floor outside show weather, wear and gloss already, and Ichor adds none. |
| Material | `"solid": "walk"` | People walk around it, and what is thrown goes through. `"no"` is for what nothing meets. |
| Node | `"wind": {"moves": "leans", "root": [0, 0, 0], "reach": 4}` | A plant that stands on `root` and is 4 meters high. A lamp `"hangs"` from `root`, and a `"string"` goes from `root` along `axis` and sags by `reach`. `stiff` from 0 to 1 makes it move less. |
| Node | `"lit": "some"` | A curtain with a lamp behind it at night: `"dim"`, `"some"` or `"bright"`. |
| Node | `"seat": {"at": [0, 0, 0], "heading": 180, "height": 0.45, "table": "Table 3"}` | Someone can sit there. `at` is on the floor, `heading` is clockwise from -z, and `table` is the name of another node with `"table": true`. |
| Node | `"loose": true, "kg": 4` | You can push it and pick it up. |
| Node | `"wheel": 0` | The wheel of a car, which turns by itself. The number is its place in `drives.wheels` of the model. |
| Node | `"solid": "no"`, `"hidden": true` | Nothing meets it, or nobody sees it. |
| Scene | `"outside": "town"` | What one hears outside: `"town"`, `"country"`, `"forest"`, `"sea"` or `"none"`. |
| Scene | `"start": [0, 0, 2]` | A point on the ground where someone can stand. People walk to wherever a way leads from there. |

Single leaves flutter when each vertex has the point that holds its leaf, as the attribute `_PIVOT`. The hems of an awning also need `_ALONG`, the way that the held edge runs.

For the bistro and the alley of `games/still`, `tools/scenery.py` writes all of this into the file, from the lists in `tools/labels`. The scripts that download these scenes run it.

### Check rendering on a CPU

On Linux, `tools/check_tracing.py` builds a small scene and drives Ichor through Mesa lavapipe. Use a version with Vulkan ray queries, Python 3, and `slangc` on your path. No game assets or display are needed. For `--memory` install Vulkan headers and a C++17 compiler. For `--validate` install the Khronos validation layer.

Build each checkout with `blood build ichor.main --release -o build/ichor`. Run the same script from each checkout so that each executable uses its own shaders. Use fresh output folders.

```sh
check=/path/to/changed/checkout/tools/check_tracing.py
opts="--extended --changes --views --denoiser both --memory"
# From the original checkout
python3 "$check" /tmp/ichor-before $opts
# From the changed checkout
python3 "$check" /tmp/ichor-after $opts --compare /tmp/ichor-before --validate --poison
python3 "$check" /tmp/ichor-lamps $opts --mode steady --compare /tmp/ichor-before --restart --runs 3
```

The comparison checks PNG files byte for byte. The lamp sequence includes a 6% brightness change after large changes. `--restart` replays the scene twice within each process. `--runs` starts fresh renderer processes. A failed render leaves the commands and responses in its output folder.

Run `uv run --with pillow "$check" /tmp/ichor-cutouts --case cutouts --rays --day --views` to exercise masked and blended surfaces in front of a mirror. The ray counters report how many triangles needed a transparency check. After running `tools/people.py`, use `--case cutout-figures` to put the large masked triangles and moving figures in the same scene.

Use `--case glass --motion --views` in both runs to check moving reflections and the lens. The test throws a steel ball, turns the camera, changes the field of view and switches depth of field and motion blur off and back on.

`--memory` counts the top-level scene builds and refits recorded by Vulkan, along with buffer copies and the bytes they request. It also counts frame descriptor writes and push constant updates so changes to command recording can be measured without timing the driver. The totals include scene setup. Compare the same commands and number of frames in both checkouts. A camera move alone can leave the scene unchanged, while wind, animated meshes or new copies may require another build.

To measure small differences, add `--tolerance PIXELS LEVELS` to a comparison and run the script with `uv run --with pillow`. Each image must stay within both limits, the number of pixels that differ and the largest change to any 8-bit channel. The script reports both values for every changed image. Use `--tolerance 0 0` to check exact pixel values. Restarts and repeated runs still require identical PNG files.

For timing, run `--size 320x192 --bench 18` in each checkout on an otherwise idle machine. Use `--rays` separately to count rays by pass, and `--day` to include sunlight. The first shader compilation can take several minutes. CPU times depend on the software driver. Peak Vulkan allocations include host-visible memory, so measure frame times and resident VRAM on the target card as well.

`python3 tools/check_white.py /tmp/ichor-white` checks what the camera takes for white. The engine knows the color of every source of light, so white comes from the sun, the sky and the lamps as they give off their light, each by how much of it arrives at what the camera sees. Colored walls, cloth and glass on the way change nothing about it. The script builds rooms with lamps of known colors, some of them behind red cloth or between red walls, and needs no assets either.

### Check cloth in play

`SheetPace.play()` gives loose cloth 60 small steps per frame at 60 Hz. It searches for contact four times, with one correction when points approach too fast. Points repel neighbours across a fold. Small crossings in a pile can remain. Fitting measurements and the usual solver trials still have the longer solve with repeated corrections and zones.

Each worn point keeps its place relative to a triangle of the body in the fitting pose. Tight and covered places follow that triangle. Open edges and loose parts have inertia and fall under gravity. With only clothes in the world, the card uses eight passes when movement is small and sixteen for faster motion. Contact starts during relaxation so a catch pulls on neighboring points. Layer spacing comes from the nearby garments above and below each point. The finer drawn mesh adds folds and raised seams without increasing the number of simulated points. Grabbing, pinning or adding loose cloth uses the small steps again with the same targets.

Before drawing, the card checks speeds and pattern edges. A nonfinite speed or an edge longer than 2.5 times its length in the pattern (counting at least 5 mm) restores that whole sheet to its last good frame at rest. `recoveries` counts such restores. Like the contact counts, it reaches the processor a few frames later.

```sh
# With a clothed figure in the running game, inspect its outfit.
./build/ichor do wears 0
# Time the sheets pass and measure loose cloth, including its distance from a point.
./build/ichor do cloths seconds=1 x=0 y=0.77 z=-1.85

# Run separately from the game. Turn the body in the library garments through 180 degrees in one second.
./build/trials worn figure=PATH_TO_FIGURE.gltf \
    garments=jeans,tee,jacket keep=out/drapes live=1 distance=1 \
    around=180 seconds=2.25 out=out/turn.film
./build/trials check only=drawn
./build/trials check only=snag
./build/trials check only=restore
./build/trials check only=press
```

The turn trial prints degrees **relative to the body**. Zero means the clothes turned with it. The film holds the simulated points. With `distance=1` a second file ending in `.fine` holds the drawn vertices too.

### Check cloth against real cloth

`pkg/scene/measured.blood` has the weight, thickness, stiffness, friction, air and light of every fabric, and says for each number who measured it or what it was derived from. Two programs do with cloth of these numbers what textile laboratories do with real cloth.

```sh
# Slow and exact, without a graphics card: tools/cloth_reference.py.
uv run tools/cloth_measure.py bend            # half of the length that hangs 41.5 degrees below an edge
uv run tools/cloth_measure.py drape silk wool # the shadow of a round piece on a round stand, and its folds
uv run tools/cloth_measure.py stretch         # a strip with a weight on it
uv run tools/cloth_measure.py slide           # a board that leans more and more
# The same on the solver that games use.
blood build ichor.trials.main --release -o build/trials
build/trials check only=bends                 # or drapes, or tilts
```

Without names, `drape` also takes 15 real fabrics whose stiffness and drape were measured on the same piece, and prints both. Folds of stiff cloth need points that are close together: silk crepe de chine drapes to 38.7% with points 5.2 mm apart, 33.3% with 4 mm and 32.5% with 2.2 mm.

`python3 tools/cloth_light.py` runs the shader that lights cloth on the processor, and checks that each fabric gives back the color that it was given. It needs `clang++`.

### Check light through cloth

`tools/check_cloth.py` works out by hand how much light arrives at a wall behind a lamp and up to three sheets of cloth, from the sizes of the scene and without rays. It then renders the same wall with the slow reference and with a frame of `light=paths` or `light=steady`, and tells the share of the right light that each of them has. It also checks that cloth in a room that glows from all sides never looks brighter than the room, and what a frame does while cloth moves in the wind.

```sh
uv run tools/check_cloth.py /tmp/cloth              # all scenes
uv run tools/check_cloth.py /tmp/cloth gauze billow # one that lets light straight through, and one that moves
```

`tools/check_round.py` looks at tubes of cloth that are made of 16, 32 and 128 sides, in light from all around and from one side. It tells how much the brightness and the contrast of the threads jump from side to side, and whether the threads are on average as bright from near as the cloth is from afar.

```sh
uv run tools/check_round.py /tmp/round              # denim and jersey
uv run tools/check_round.py /tmp/round silk --samples 120 --frames 4
```

## Make a game

A game is a native Blood package with a `game.blood` entry point. The [native game guide](pkg/game/README.md) covers callbacks, controls, rendering, physics, multiplayer, audio and saves. For shader hooks and image passes, see [rendering a game](docs/game-rendering.md).

```sh
bin/ichor new games/example
bin/ichor check game=games/example
bin/ichor try game=games/example
bin/ichor run game=games/example frames=120 held=w
bin/ichor play game=games/example
```

Use the assets from [How to run it](#how-to-run-it) that your game needs. Check an existing game’s `fetch.sh` for additional downloads. The examples in this checkout are [Headlong](games/headlong) with a custom raster pipeline, [Moths](games/moths) with 20,000 animated instances, and [Still](games/still) with a detailed alley, interactive screens and saved preferences.

### How a project builds

`blood build ichor.main --release -o build/ichor` builds the development launcher. Its default `project` member doubles as the starter. `bin/ichor` locates the engine and resolves project paths from the caller's directory. It can also build a missing launcher.

Blood requires members inside the workspace. `app/native.blood` stages the engine and the selected package under `GAME/out/native/src/` and links them into `GAME/out/native/SYSTEM/ichor`. `game.blood` exports `project.game()` and `project.State`. The starter supplies `package.blood`. If omitted, the launcher supplies the same dependencies. It skips hidden entries, separate packages and top-level `assets`, `shaders`, `build` and `out` directories when collecting project source.

The launcher compares source contents, removes obsolete staged files, and invalidates builds before changing the staged workspace. A per-game lock serializes local compilation. `check` checks the whole package, `test` runs Blood tests, and `try` runs tests, links the player and opens each place headlessly. `build` prints the path to the linked player. Keep `out/` out of version control. A change to launcher code itself requires rebuilding `build/ichor`.

### Development and inspection

Run `bin/ichor help` for the [starter instructions](project/AGENTS.md) and `bin/ichor help World.` for public declarations. From a project folder you can omit `game=` when using `bin/ichor`. Native builds run trusted project code with the player’s process privileges.

- Use `ichor test test=WORD` to run a subset. `ichor run input=FILE` consumes an array of [Input](pkg/game/input.blood) objects and prints the game's inspected state. `ichor bots` uses the game's optional input policy or generates repeatable input.
- Use `ichor serve game=FOLDER` with `ichor do game`, `ichor do screens` and `ichor do shot out=out/now.png`. Assets and shaders can reload while playing. Relaunch after editing Blood. The MCP `reload` tool rebuilds before restarting its own display.
- Press `m` in a development player, unless the game changed `mark_key`, or run `ichor do mark`. `ichor brief` lists marks. `ichor run mark=N` replays the recorded inputs without a window. `ichor do replay mark=N pictures=4` saves pictures.
- `F3` writes frame timing and memory measurements under `out/stats`. `F4` adjusts materials and saves changes to `materials.json`. Use the arrow keys for roughness and shine, `-` and `=` for brightness, `f` for fabric and Backspace to undo. The packaged player reads these settings.
- Set `detail=low` or `detail=high` to override automatic choices for textures and lighting. Games can choose startup settings in their `display` callback.

### Models made for other engines

You can use models that were made for Unity, Unreal, Godot or Blender:

1. Put a `.glb`, `.gltf` or `.fbx` file into the game's `assets` folder. Keep any external textures in that folder at their original relative paths. FBX files can also carry their own textures. For `.obj` and `.blend`, export a `.glb` from Blender first.
2. Put it in a place by the name of the file. `p.put("seat", "chair", math.Vec3.new(2.0, 0.0, 1.0))` loads `assets/chair.glb`. `ichor help models` lists the names and sizes.

- **Size:** Ichor reads it from the file. To change the size, or which way the model faces, make a file for it in `assets`. `ichor help model` shows how.
- **Textures:** they can be PNG, JPEG, TGA, WebP, BMP, TIFF, PSD, EXR or DDS files. If one that the file names is missing, `ichor try` tells you which. Each lies where the file says, with `KHR_texture_transform` or without, and `scale` makes bumps steeper or flatter. All pictures of a material have to be on the same UV map. Pictures for occlusion are not used, since Ichor works out itself how much light gets to each place.
- **Colors at the corners of a mesh:** they are multiplied with the color of the material, and their alpha with how much of it is there. If they mean something else in your file, say `vertex_colors: false`.
- **Materials:** many files do not say which materials are leaves or glass, or what they sound like. Ichor does not guess it. Without it, no light goes through the leaves, and you cannot see through the glass. `ichor add model FILE` lists what a file has and writes a file for it in `assets`, with empty fields for you to fill in. See `pkg/game/models.blood` for the material fields. In a `.glb` file it can also be in the `extras` of a material: `"is": "leaves"` and `"like": "grass"`. What else is in `extras` does nothing. Both `ichor try` and `ichor add model` list it under `unread`, so that you find a word that is misspelt.
- **Things nobody should see:** `hidden` in that file takes out parts by their names, like shapes for physics.
- **Movement:** parts that move in the file can move in the game, like the sails of a windmill. `clips` in the file for the model says which movements, and `w.clip(thing, time)` sets the animation time.
- **People and animals:** `ichor add character` makes a character out of a file, and `ichor add clip` adds a movement. [BODIES.md](docs/BODIES.md) tells how to make a body in Blender.

Ichor reads Draco-compressed indexed triangle lists and both `EXT_meshopt_compression` and `KHR_meshopt_compression`. For Draco, export triangles instead of strips. Convert KTX2 textures to PNG or JPEG before importing.

Use `ichor check gltf FILE` to diagnose a file before importing it. The validator reads embedded data and local buffers and images under the model's folder. It reports a JSON pointer or a byte offset for each issue. Errors and incomplete checks return a nonzero exit status. Warnings alone pass. The check covers the file structure and ordinary accessors. Loading the model checks the compressed streams and Ichor-specific requirements.

### Give your game to other people

Replace `FOLDER` with your game directory to make a folder and a zip file for distribution.

```sh
bin/ichor pack game=FOLDER               # for the computer that you use now
bin/ichor pack game=FOLDER for=windows   # or mac, or linux
```

Send the zip file to someone. They unpack it and double click the game. They do not have to install anything.

| System | What they get | What else you need to make it |
|---|---|---|
| `mac` | An app, for Macs with an M1 chip or newer | A Mac |
| `windows` | A folder with an `.exe` file | The per-game executable from [On Windows](#on-windows) and `slangc` |
| `linux` | A folder with one program | A Linux build of that game under `out/native/linux/ichor` and `slangc` |

The files are in `out/pack` in the folder of your game. Use `out=` to choose another folder.

- **Checks:** `pack` runs `ichor try` first, and stops if your game has mistakes. Use `anyway=1` to make the package anyway.
- **Size:** the package includes referenced scene resources and the game’s UI images, fonts and recordings. The answer lists what takes up the most space. Use `textures=1024` to make it smaller. The normal value is 2048.
- **Links:** if a file is a link, `pack` takes the file it points to. That file has to be in your game or in `assets/`. If it is somewhere else, `pack` stops and says which one it is.
- **Clothes:** it takes a few seconds to work out how an outfit lies on a body. `pack` does that for what everyone wears at the start, and takes along the outfits that people had on while you tried your game. All others are worked out while someone plays, and people go on in what they wear until then.
- **Icon:** save a square picture as `icon.png` next to `game.blood`. Without one, the icon is the first letter of the title.
- `pack` writes available credits to `CREDITS.txt`. You can put them in `credits.txt` next to `game.blood` or include `source` and `license` in a figure or garment file. For license names listed in `licenses/sources.json`, such as `CC BY 4.0`, the credits include links where available. Credits and license names do not affect which files go into the package.
- **DLSS:** if you ran the scripts that download DLSS, DLSS 5 and Open Image Denoise, `pack` puts them into the package, and the game uses them on RTX cards. On Linux, DLSS 5 comes with Proton, which makes the zip about 0.6 GB bigger. NVIDIA has rules for sharing DLSS, and the answer tells you about them. Use `dlss=0` to leave all of it out. The game then uses the denoiser of Ichor.

By default a packaged game measures graphics performance on first launch and picks a picture size targeting 60 frames per second, or 30 on slow cards. A game can skip that choice by returning a fixed size or `resolution: "native"` for the current monitor from `game.display`. A `size=` argument takes priority. If the game cannot start, a window says why. A file called `log.txt` says more. It is in a folder with the name of your game, together with the game’s storage. You find that folder here:

- Mac: `~/Library/Application Support`
- Windows: `%APPDATA%`
- Linux: `~/.local/share`

On Linux, sound goes through PipeWire or PulseAudio, or through ALSA when neither runs. A game on a computer without sound still runs, and its `log.txt` tells why there is no sound.

GitHub can also do this for you. Open the "Actions" tab of the repository, choose "Release a game", click "Run workflow" and type the name of the game's folder, such as `still`. GitHub then downloads the models, makes the zip files for Windows and Linux, and puts them into a new release. The first time takes long, because it has to make the models of the game. If your own game needs something that is not in the repository, write the commands that download it in a file called `fetch.sh` next to `game.blood`.

Macs and Windows warn people about programs that they do not know. On a Mac, open System Settings, then Privacy & Security, and click "Open Anyway". On Windows, click "More info" and then "Run anyway".

### Keys in a game

The game chooses its own controls. `ichor.game.Walker` implements first-person movement with WASD, mouse, Shift, Ctrl or C, and Space. It also accepts a gamepad’s sticks and buttons. See [input.blood](pkg/game/input.blood) for the fields, mappings and dead zone, and [Headlong](games/headlong/README.md) for a different control scheme.

You can plug a gamepad in and out while the game runs. On Linux and Mac, those of the Xbox, PlayStation and Switch work. On Windows, only those work that Windows takes for one of the Xbox.

## Control it with a script or an AI agent

`ichor serve` runs the engine without a window. `ichor do` sends it a command, and you get one line of JSON back.

```sh
build/ichor serve &
build/ichor do set look=rain                       # make it rain
build/ichor do look x=-14 y=1.2 z=12               # point the camera at a place
build/ichor do throw crate speed=16                # throw a crate
build/ichor do walk to x=-14 z=12                  # walk to a place
build/ichor do push person=3                       # push a person
build/ichor do shots count=4 within=2 out=shots    # save 4 pictures at random times in the next 2 seconds
build/ichor do compare samples=600 out=compare.png # compare the picture with a slow, exact one
build/ichor do help                                # list all commands
```

`ichor mcp` gives an AI agent the same commands as MCP tools.

## Features

- **Light:** ReSTIR PT, which shares light paths between pixels and frames, and a light cache for the whole scene
- **Denoising and upscaling:** MetalFX on Mac, and Open Image Denoise and DLSS on RTX cards. Ichor also has its own denoiser for other cards. Use `denoiser=learned` to turn on the version with a small neural network, which you can train with `tools/denoiser`
- **Extra frames:** MetalFX or DLSS can add frames between the drawn ones
- **Materials:** skin that lets some light through, cloth that colors the light that shines through it, hair, glass, wet ground, leaves, stone, and dirty or worn streets
- **Reflections:** windows, varnish and shiny metal stay sharp when the camera moves
- **Sky and weather:** clouds, moon, stars, and rain with splashes and drips
- **Camera:** automatic brightness, white balance by the colors of the lamps, the sun and the sky, depth of field, motion blur and film grain
- **People:** they walk, talk, sit and look around. If something hits them hard, they fall down and get up again
- **Player:** you can walk, climb steps, jump, kick things and play as one of the people
- **Sound:** sound is traced through the street too. Places sound like what is there: birds, crickets, wind in trees, water and rain, which is quieter in a room and drums on its roof. Turn it on with `sound=1`

## Folders

| Folder | What is in it |
|---|---|
| `app` | The main program, its commands and the MCP server |
| `bin` | `bin/ichor` runs the program from any folder |
| `pkg/render` | The code that draws each frame |
| `games` | Example games |
| `project` | Starter game, package manifest and authoring instructions |
| `pkg/game` | [Native game API](pkg/game/README.md), scene preparation, simulation and player services |
| `pkg/multiplayer`, `pkg/host` | Standalone Blood networking library and dedicated server |
| `pkg/light` | Works out how bright a place is without a graphics card, for the tests of games |
| `pkg/interface` | Letters and boxes over the picture, for the screens of games |
| `pkg/gpu` | The interface for graphics cards. `pkg/metal` and `pkg/vulkan` are the two versions of it |
| `pkg/scene` | Loads scenes and models |
| `pkg/motion` | Physics |
| `pkg/crowd`, `pkg/people` | Where people go and how they move |
| `pkg/clothes` | Reads the patterns of garments, looks for what is wrong in them, fits them to any body, sews them and puts them on. `assets/clothes` has garments |
| `pkg/dress` | Lets clothes that were put on a body fall on the graphics card until they rest |
| `pkg/sound` | Sound. `pkg/coreaudio` plays it on a Mac, and `pkg/speaker` on Linux and Windows |
| `shaders` | Shaders, shared by Metal and Slang |
| `tools` | Scripts that download and build the assets, and train the denoiser |
| `licenses` | The licenses of other people's work that `ichor pack` puts into packages |
| `assets/street.txt` | The list of objects on the street and where they are. Use `props=` to load a different list |

The papers and other people's work that Ichor uses are listed in [THIRD_PARTY.md](THIRD_PARTY.md).
