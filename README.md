# Ichor

Ichor is a game engine that uses path tracing for all of its light, in real time. It is written in [Blood](https://github.com/anomalyco/blood). It runs on Macs with Metal, and on NVIDIA cards with Vulkan on Linux and Windows.

**Real photo** by [Maria Eklind](https://commons.wikimedia.org/wiki/File:Paris_75001_Rue_Saint-Honor%C3%A9_Sidewalk_caf%C3%A9.jpg), made smaller, [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/):

![Real photo of a café in Paris](docs/cafe-photograph.jpg)

**Made with Ichor.** This picture took 12 seconds on an RTX 5070. It uses [Open Image Denoise](https://github.com/RenderKit/oidn) to remove noise and DLSS 5 to add realism:

![The same café made with Ichor](docs/cafe-ichor.jpg)

Time to draw one frame of the café in real time:

| | Picture size | Day | Night |
|---|---|---|---|
| Apple M4 | 1620x1080 | 33 ms | 34 ms |
| RTX 5070 | 2560x1440 | 12 ms | 12 ms |
| RTX 5070 with DLSS 5 | 2560x1440 | 20 ms | 20 ms |

In these tests, the light is traced at half the width and height, and then the picture is scaled up.

## How to run it

You need:

- Blood 0.0.25
- [uv](https://docs.astral.sh/uv/)
- a Mac with Apple silicon, or Linux with an NVIDIA RTX card and [`slangc`](https://github.com/shader-slang/slang)

```sh
tools/fetch_bistro.sh       # downloads the street, 2.3 GB
uv run tools/people.py      # downloads the people, 700 MB
uv run tools/props.py       # downloads the objects, like food and bikes, 240 MB
uv run tools/materials.py   # downloads the materials that games build rooms with, 90 MB
blood build ichor.main --release -o build/ichor
build/ichor open
```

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

DLSS 5 changes each finished picture so that skin, cloth and light look more real. It needs driver 615 or newer. NVIDIA only made it for Windows, so on Linux Ichor runs it with [Proton](https://github.com/GloriousEggroll/proton-ge-custom). This starts by itself, but `DISPLAY` must be set on your desktop. Use `dlss5=0.5` to make the effect half as strong, or `dlss5=0` to turn it off.

With the command above, one frame of the café takes 28 ms on an RTX 5070. Open Image Denoise is 6 ms of that, and DLSS 5 is 8.5 ms.

Pick the settings that fit your screen:

- **60 Hz:** use `upscale=1.5 between=1`. Ichor draws 30 frames per second, and DLSS adds one extra frame between every two, so you get 60. Without `between=1`, you get 37 frames per second and no extra frames.
- **60 Hz without DLSS 5:** use `dlss5=0 upscale=1.5 budget=15`. Ichor draws 60 frames per second and changes the quality to keep that speed.
- **120 Hz or more:** use `upscale=2 between=1`. One drawn frame and one extra frame take 22 ms together. RTX 50 cards can add up to 5 extra frames.

### On Windows

You build the Windows version on a Mac or on Linux. Download these first:

- [llvm-mingw](https://github.com/mstorsjo/llvm-mingw/releases), the compiler
- [DLSS](https://github.com/NVIDIA/DLSS)
- [Open Image Denoise](https://github.com/RenderKit/oidn/releases) for Windows
- the [Vulkan headers](https://github.com/KhronosGroup/Vulkan-Headers)

Then give the script their folders:

```sh
MINGW=llvm-mingw DLSS=DLSS OIDN=oidn VULKAN=Vulkan-Headers/include sh tools/windows/build.sh
```

This makes `build/windows`. Copy these into it:

- `shaders`, `script` and `assets`
- the `nvngx_dlss` files from `lib/Windows_x86_64/rel` of DLSS, into `build/dlss`
- the `OpenImageDenoise` files from `bin` of Open Image Denoise, into `build/oidn`
- `nvngx_dlssnr.dll`, which `tools/fetch_dlss5.sh` downloads, into `build/dlss5`
- your `build/spirv` folder from Linux, into `build`. Without it, you need `slangc` on Windows

Start it on Windows with `ichor.exe open`. So far it has only been tested in Proton. The commands of `ichor do` and `ichor mcp` do not work on Windows yet, but `run=` can start with a list of commands from a file.

### The café

This is the café from the picture at the top. It copies the camera, the sun and the street from the real photo. Run the commands under "How to run it" first, because it uses the same people and objects.

```sh
uv run tools/scan_maps.py   # finds the skin, hair and clothes of the scanned people, 1.8 GB
uv run tools/scans.py       # makes the scanned people, 400 MB
uv run tools/honore.py      # makes the café, 600 MB
build/ichor open scene=assets/honore/honore.gltf size=1620x1080
```

To change the time of day while it is open, run one of these:

```sh
build/ichor do set look=night
build/ichor do set look=dusk
```

### Take a photo

A photo looks better than the live picture, because Ichor spends more time on it. While Ichor is open, run this:

```sh
build/ichor do photo samples=400 out=cafe.png
```

At 2560x1440 this takes about 12 seconds on an RTX 5070. More samples give a better picture but take longer. On an RTX card with Open Image Denoise, Ichor also removes the noise from the photo.

### Your own scenes

You can open `.gltf` and `.glb` files. The textures can be DDS, PNG, JPEG or WebP. Characters with bones in these files do not move. Use `people=0` to remove the people who come with the street.

```sh
build/ichor open scene=Sponza/glTF/Sponza.gltf people=0
```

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
- **Materials:** skin that lets some light through, hair, glass, wet ground, leaves, stone, and dirty or worn streets
- **Reflections:** windows, varnish and shiny metal stay sharp when the camera moves
- **Sky and weather:** clouds, moon, stars, and rain with splashes and drips
- **Camera:** automatic brightness and white balance, depth of field, motion blur and film grain
- **People:** they walk, talk, sit and look around. If something hits them hard, they fall down and get up again
- **Player:** you can walk, climb steps, jump, kick things and play as one of the people
- **Sound:** sound is traced through the street too. Turn it on with `sound=1`

## Folders

| Folder | What is in it |
|---|---|
| `app` | The main program, its commands and the MCP server |
| `pkg/render` | The code that draws each frame |
| `pkg/interface` | Letters and boxes over the picture, for the screens of games |
| `pkg/gpu` | The interface for graphics cards. `pkg/metal` and `pkg/vulkan` are the two versions of it |
| `pkg/scene` | Loads scene files |
| `pkg/motion` | Physics |
| `pkg/crowd`, `pkg/people` | Where people go and how they move |
| `pkg/sound`, `pkg/coreaudio` | Sound |
| `shaders` | Shaders, shared by Metal and Slang |
| `tools` | Scripts that download and build the assets, and train the denoiser |
| `assets/street.txt` | The list of objects on the street and where they are. Use `props=` to load a different list |

The papers and other people's work that Ichor uses are listed in [THIRD_PARTY.md](THIRD_PARTY.md).
