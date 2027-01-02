# Headlong

Run the Ichor port of Depth118/headlong from the repository root with

```sh
./build/ichor play game=games/headlong light=raster
```

Select **Ride** with Enter, Space, or a click. The bike pedals on its own. Follow a car's draft and steer away just before you reach it for a slingshot.

| Control | Action |
| --- | --- |
| A / D or Left / Right | Steer |
| S or Down | Brake |
| Tap Space | Switch to the yellow target for 15 nerve |
| Hold Space with full nerve | Ring the bell and break free for 3.6 seconds |
| Esc or P | Pause or resume |
| R | Retry from pause or results |

Headlong starts fullscreen at the monitor’s resolution. **Graphics: best** renders the scene at that resolution too. Toggle **Fullscreen** from the main menu or while paused. The game remembers your choice between launches. Sound stays on.

The game runs in native Blood and uses Ichor’s canvas, mesh and audio APIs with custom Slang shaders. It requires Vulkan rasterization. The original Three.js models were converted to GLB. Ichor draws the menu lettering, paper shapes, and animations at the output resolution. The mascot and guide illustrations use the original SVG artwork. The menu fonts and their licenses are in `assets/fonts/`. The score rearranges the game's Web Audio parts for stereo playback. A separate percussion layer responds to speed and chains.

Run `./build/ichor try game=games/headlong` to check camera motion, the menus, traffic, collisions, slingshots, and bell.

## Raster performance

These local measurements used a Ryzen 7 7700 and RTX 5070 on Linux. Each cell gives mean CPU/GPU milliseconds per frame, followed by the 99th percentile in parentheses. CPU time excludes waiting for the GPU. The three earlier columns show the original implementation, the renderer optimizations and the combined renderer and game optimizations. The last column uses native Blood gameplay.

| Output and scene resolution | View | Original | Engine changes | Engine and game changes | Native Blood |
| --- | --- | --- | --- | --- | --- |
| 1080p, native | Menu | 5.06/1.68 (8.81/2.16) | 4.79/1.28 (7.18/1.83) | 2.00/0.84 (3.05/0.90) | 0.24/0.82 (0.38/0.94) |
| 1080p, native | Riding | 2.82/1.28 (7.09/1.72) | 2.61/1.25 (3.53/1.61) | 2.40/0.78 (3.32/0.82) | 0.12/0.78 (0.24/0.89) |
| 4K, native | Menu | 5.74/4.61 (10.13/5.78) | 4.94/2.99 (5.99/3.79) | 2.37/1.94 (3.05/2.49) | 0.59/1.99 (0.95/2.89) |
| 4K, native | Riding | 3.07/3.50 (7.12/5.36) | 2.87/2.88 (3.60/3.37) | 2.54/1.70 (3.07/2.07) | 0.20/1.79 (0.44/2.74) |
| 4K, 1080p scene | Menu | 5.53/3.69 (9.47/4.62) | 4.86/2.02 (5.25/2.55) | 2.26/1.67 (3.11/2.23) | 0.54/1.70 (0.83/2.63) |
| 4K, 1080p scene | Riding | 3.00/2.28 (6.90/4.67) | 2.67/1.81 (3.86/2.23) | 2.48/1.39 (3.09/1.88) | 0.18/1.45 (0.40/2.40) |

Each run used `ichor serve` with `light=raster` and a fresh game session. After 60 warmup frames, `cost seconds=4` measured 240 menu frames. After `press return seconds=0.12` and 45 more frames, the same command measured the start of the ride. The menu renders the moving street behind the interface. At native 4K the interface alone used 0.39 ms of GPU time per menu frame in the Blood run. Mean CPU time fell in all six cases. The 4K runs had slightly higher mean GPU times and higher 99th percentiles than the previous optimized builds. These measurements are individual runs on one machine.
