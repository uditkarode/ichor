# Ichor

![An alley after the rain, made with Ichor](docs/alley-day.jpg)

Ichor __(read: eye-kor, meaning the blood of the gods in Greek)__ is a game engine written in [Blood](https://github.com/anomalyco/blood). It supports real-time ray tracing on Vulkan and Metal, and traditional GPU rasterization on Vulkan. Builds can include DLSS 5 for NVIDIA cards.

Write game logic, scenes and UI in Blood. Ichor compiles each game into its own native player. The same code runs in headless tests, interactive sessions and packaged builds. A standalone server can use the multiplayer library directly.

Start with [building Ichor](TECHNICAL.md#how-to-run-it) and the [native game guide](pkg/game/README.md). Run `bin/ichor new games/NAME` to create a project or `bin/ichor try game=games/moths` to check an existing game.

![The same alley in the evening](docs/alley-evening.jpg)
