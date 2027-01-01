# Ichor

![An alley after the rain, made with Ichor](docs/alley-day.jpg)

Ichor __(read: eye-kor, meaning the blood of the gods in Greek)__ is a game engine written in [Blood](https://github.com/anomalyco/blood). It supports real-time ray tracing on Vulkan and Metal, and traditional GPU rasterization on Vulkan. Builds can include DLSS 5 for NVIDIA cards.

Ichor allows you to create self-contained games with logic and scenes written in TypeScript, and the UI in JSX. This lets you have small game packages that can all re-use a single engine core.

To play with rasterization on Linux or Windows, pass `light=raster` at launch. It uses the same games and assets and needs no ray tracing hardware. See [setup and requirements](TECHNICAL.md#how-to-run-it).

```sh
./build/ichor play game=games/cafe_night light=raster
```

![The same alley in the evening](docs/alley-evening.jpg)

Both pictures are from Still, a small game where time has stopped and only you can move.
