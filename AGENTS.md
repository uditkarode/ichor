# For agents

**To make or change a game**, read `script/new/AGENTS.md`. A game is a TypeScript folder with a `game.ts` entry point and needs no change to the engine. Begin with `./build/ichor help` and `./build/ichor new games/NAME`. For code too slow for TypeScript, see `./build/ichor help kernels`.

**To change the engine**, read `TECHNICAL.md`, and `script/README.md` for what runs the games.

- Build: `blood build ichor.main --release -o build/ichor`
- Check: `blood check app`
- Run `blood test pkg/game --release`, `blood test app`, and `./build/ichor try game=FOLDER`. Replace `FOLDER` with the path to a game in the checkout that has a `game.ts`.
- Files in `script/runtime/` are checked with `./build/ichor try` of any game, and `script/ichor.d.ts` is what `ichor help` reads, so what is not written there does not exist for whoever makes a game.
