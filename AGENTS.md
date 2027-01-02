# For agents

**To make or change a game**, read [project/AGENTS.md](project/AGENTS.md) and [the native game guide](pkg/game/README.md). Run `bin/ichor help` and use `bin/ichor new games/NAME` for a new project. Games are native Blood packages. Keep game-specific logic inside the game. Edit original sources only. `out/native/` is generated.

**To change the engine**, read [TECHNICAL.md](TECHNICAL.md) and [pkg/game/README.md](pkg/game/README.md).

- Build the launcher with `blood build ichor.main --release -o build/ichor` after editing it.
- Check with `blood check app`. Run `blood test pkg/game --release` and `blood test app` for native game and player changes.
- Use `bin/ichor try game=games/NAME` to test, link and load a real game. Use `bin/ichor serve game=games/NAME` and `bin/ichor do` when a change needs visual verification.
- `project/` is both the starter and the project linked into the development launcher. The launcher stages each selected game with the engine in its own workspace. Keep the starter, CLI help, native API and guides consistent.
