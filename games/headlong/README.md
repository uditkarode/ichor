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

Toggle **Fullscreen** from the main menu or while paused. The game remembers your choice between launches. Sound stays on.

The game uses Ichor's TypeScript gameplay, native UI, mesh and audio APIs, and Slang shaders. The original Three.js models were converted to GLB. Ichor draws the menu lettering, paper shapes, and animations at the output resolution. The mascot and guide illustrations use the original SVG artwork. The menu fonts and their licenses are in `assets/fonts/`. The score rearranges the game's Web Audio parts for stereo playback. A separate percussion layer responds to speed and chains.

Run `./build/ichor try game=games/headlong` to check camera motion, the menus, traffic, collisions, slingshots, and bell.
