# For agents

**To make or change a game**, read `script/new/AGENTS.md`. A game is a folder of TypeScript, as in `games/cafe_night`, and needs no change to the engine. Begin with `./build/ichor help` and `./build/ichor new games/NAME`. What is too slow for TypeScript goes into `kernels/`: `./build/ichor help kernels`.

**To change the engine**, read `TECHNICAL.md`, and `script/README.md` for what runs the games.

- Build: `blood build ichor.main --release -o build/ichor`
- Check: `blood check app`
- Test: `blood test pkg/game --release`, `blood test app`, and `./build/ichor try game=games/cafe_night`
- Files in `script/runtime/` are checked with `./build/ichor try` of any game, and `script/ichor.d.ts` is what `ichor help` reads, so what is not written there does not exist for whoever makes a game.
