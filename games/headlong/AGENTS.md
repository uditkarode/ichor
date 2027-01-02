# Headlong

Read [the native game guide](../../pkg/game/README.md) and [README.md](README.md).
Use `../../bin/ichor` from this directory. `../../bin/ichor try` runs the native tests and loads the game. Use `../../bin/ichor serve light=raster size=1280x720` for visual checks.

Headlong is raster-only. Keep the steering, timing, traffic generation, score, art direction and Slang shaders in this project. Preserve the controls and check the menu and a moving ride when changing rendering. Edit Blood sources here, never the generated player under `out/`.
