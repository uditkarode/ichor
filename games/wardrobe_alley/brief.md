# Wardrobe · Alley

Both figures start in the original FBX pose in the alley from `still`. The figure on the left wears a simulated blue T-shirt and denim shorts. Normal animation starts when you move. The figure on the right stays still in the original outfit. If the alley is missing, run `games/still/fetch.sh` from the repository root.

Place the original skinned model at `assets/figures/visitor/visitor.fbx` in this game. The FBX is local to each checkout. For a different model, update the measurements, bindings, materials and contact surface in the adjacent `figure.json`. See [FBX figures](../../script/new/BODIES.md#skinned-fbx-figures).

The [shirt](assets/clothes/jersey/jersey.garment.json) and [shorts](assets/clothes/shorts/shorts.garment.json) use Ichor's `.garment.json` format. Edit the fabric, dye, pattern pieces and seams in those files. To swap garments, change the names in `OUTFIT` in [shared/visitor.ts](shared/visitor.ts).

Run `./build/ichor play game=games/wardrobe_alley`.

Walk with WASD. Move the mouse to orbit, scroll to zoom, and use Q/E or drag vertically with the right mouse button to adjust the height. V switches between full length and close up. R returns to the front. T cycles through the four lighting presets.
