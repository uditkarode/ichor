# Wardrobe · Alley

The demo uses the local `visitor` FBX figure, the patterns from `wardrobe_coat` and the alley from `still`. If the alley is missing, run `games/still/fetch.sh` from the repository root.

Place the original skinned model at `assets/figures/visitor/visitor.fbx` in this game. The FBX is local to each checkout. For a different model, update the measurements, bindings, materials and contact surface in the adjacent `figure.json`. See [FBX figures](../../script/new/BODIES.md#skinned-fbx-figures).

Run `./build/ichor play game=games/wardrobe_alley dlss5=0 without=dlss5`.

Walk with WASD. Move the mouse to orbit, scroll to zoom, and use Q/E or drag vertically with the right mouse button to adjust the height. V switches between full length and close up. R returns to the front. K toggles the coat. T cycles through the four lighting presets.
