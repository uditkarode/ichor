# Ichor

A game engine that lights everything with path tracing, in real time. It is written in [Blood](https://github.com/anomalyco/blood) and runs on Metal, and on NVIDIA cards through Vulkan.

**The photograph** the café is built after, by [Maria Eklind](https://commons.wikimedia.org/wiki/File:Paris_75001_Rue_Saint-Honor%C3%A9_Sidewalk_caf%C3%A9.jpg), [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/), scaled down:

![Photograph of a sidewalk café in Paris](docs/cafe-photograph.jpg)

**Ichor**, a still that takes 20 seconds on an RTX 5070, cleaned with [Open Image Denoise](https://github.com/RenderKit/oidn) and painted over by DLSS 5:

![The same café drawn by Ichor](docs/cafe-ichor.jpg)

**Ichor, live:**

![A sidewalk café in Paris in the afternoon sun](docs/cafe-day.jpg)
![The same café at dusk](docs/cafe-dusk.jpg)
![The same café at night](docs/cafe-night.jpg)
![A street in the rain, with lamps mirrored in the wet ground](docs/street-rain.jpg)

The engine draws these pictures live. On an Apple M4 a frame of the café takes 33 ms by day and 34 ms at night, at 1620x1080 and traced at half that size. On an RTX 5070 it takes 10 ms by day and at night, at 2560x1440 and traced at half that size, and 8.5 ms more with DLSS 5.

## Run

It needs Blood 0.0.25, [uv](https://docs.astral.sh/uv/), and a Mac with Apple silicon, or Linux with an NVIDIA card that traces rays and [`slangc`](https://github.com/shader-slang/slang).

```sh
tools/fetch_bistro.sh       # the street, 2.3 GB
uv run tools/people.py      # the people, 700 MB
uv run tools/props.py       # what is on the tables and at the curb, 240 MB
blood build ichor.main --release -o build/ichor
build/ichor open
```

Click to look around, `w a s d e q` to move, shift to run, and click again to throw a ball. `f` puts you on the ground: space jumps, `v` shows you from behind, and `b` lets you be the next one of the people. `build/ichor` lists the options.

On Linux the window needs a Wayland desktop. `f11` or `control f` fills the screen and `control q` ends the engine, for which the Mac has `command f` and `command q`. A pixel of the picture is a pixel of the screen when the window opens, and on the full screen when `size=` is the size of the screen.

### On an RTX card

```sh
tools/fetch_dlss.sh         # NVIDIA's DLSS, 55 MB
tools/fetch_dlss5.sh        # DLSS 5 and what runs it, 1.2 GB
build/ichor open size=2560x1440 upscale=1.5 between=1
```

This needs a C++ compiler and the headers of Vulkan. DLSS then cleans and enlarges the picture, and without it the engine's own denoiser does. It comes under [NVIDIA's own license](https://github.com/NVIDIA/DLSS/blob/main/LICENSE.txt).

DLSS 5 paints over each finished picture so that skin, cloth and light look more like a photo. It needs driver 615 or newer. NVIDIA has it for Windows only, so a helper runs it in [Proton](https://github.com/GloriousEggroll/proton-ge-custom), which starts along with the engine and needs a desktop whose `DISPLAY` is set. `dlss5=0.5` lets it paint half as strongly, and `dlss5=0` leaves it out.

On an RTX 5070 a frame of the café takes 23 ms at that size and scale, of which DLSS 5 takes 8.5. What suits the screen:

- 60 Hz: `upscale=1.5 between=1`, as above. It draws 30 pictures a second and makes up one between every two of them. Without `between=1` it draws 43.
- 120 Hz and more: `upscale=2 between=1` takes 20 ms for a drawn picture and a made-up one. The 50 series makes up to 5 between two. The window only shows as many as the screen has time for.
- `dlss5=0 upscale=1.5 budget=15` draws 60 a second, with as many traced pixels as fit into the time of a refresh.

### The café

A sidewalk café in Paris, built after [a photograph](https://commons.wikimedia.org/wiki/File:Paris_75001_Rue_Saint-Honor%C3%A9_Sidewalk_caf%C3%A9.jpg). Its file sets the camera, the lens, the sun and the people: those who sit there and those who walk by. It needs the people and the props from above.

```sh
uv run tools/scan_maps.py   # where the skin, hair and cloth of scanned people are, 1.8 GB
uv run tools/scans.py       # people as they were scanned, 400 MB
uv run tools/honore.py      # the café and its people, 600 MB
build/ichor open scene=assets/honore/honore.gltf size=1620x1080
```

At night its lamps burn: `build/ichor do set look=night`, or `look=dusk`. `tools/honore_night.py` holds the lamps, the room behind the windows and the lights in the street. `tools/honore_rooms.py` makes the pictures of the rooms and shops that are seen in lit windows.

### Other scenes

`scene=` takes `.gltf` and `.glb` files with DDS, PNG, JPEG or WebP textures. `people=0` leaves the people of the street out. Figures with bones in such files stand still.

```sh
build/ichor open scene=Sponza/glTF/Sponza.gltf people=0
```

## Drive it from a script or an agent

`ichor serve` loads the street onto a virtual display without a window. `ichor do` sends it commands, and each answer is a line of JSON.

```sh
build/ichor serve &
build/ichor do set look=rain
build/ichor do look x=-14 y=1.2 z=12
build/ichor do throw crate speed=16
build/ichor do walk to x=-14 z=12                  # or walk body=9, then press w shift seconds=1
build/ichor do push person=3
build/ichor do shots count=4 within=2 out=shots    # pictures at random moments
build/ichor do compare samples=600 out=compare.png # against a slow exact picture
build/ichor do help
```

`ichor mcp` offers the same commands as tools of the Model Context Protocol.

## What is in it

- Light: ReSTIR PT with reuse over time and between pixels, a world space light cache, and MetalFX or DLSS for denoising, upscaling and frames between others. The engine has a denoiser of its own too, for other graphics cards, steered by a small network that learned from its exact pictures: `denoiser=learned`. `tools/denoiser` trains it
- Surfaces: skin with light that passes through it, hair, glass, wet ground, leaves, stone and streets with dirt and wear
- Mirror images in windows, varnish and polished metal, gathered along their own motion so that they stay sharp while the camera moves
- Sky: air, clouds, moon and stars, and rain that falls in streaks, splashes and drips
- Camera: metering, white balance, depth of field, motion blur, grain
- People who walk, talk, sit and look around, with physics for what they bump into. They fall when something hits them hard, and get up again
- A player on foot who climbs steps, jumps, kicks things and can have one of the people as a body
- Sound that is traced through the street, with `sound=1`

## Where things are

| | |
|---|---|
| `app` | the program, its commands and the MCP server |
| `pkg/render` | the frame, the scene on the graphics card |
| `pkg/gpu` | what a graphics backend offers; `pkg/metal` and `pkg/vulkan` are the backends, and `pkg/coreaudio` plays sound |
| `pkg/scene`, `pkg/motion`, `pkg/crowd`, `pkg/people`, `pkg/sound` | files, physics, where people go, how they move, sound |
| `shaders` | one source for Metal and Slang |
| `tools` | scripts that download and build the assets, and train the denoiser |
| `assets/street.txt` | which prop of `assets/props` is where; `props=` takes another list |

Papers and the work of others are in [THIRD_PARTY.md](THIRD_PARTY.md).
