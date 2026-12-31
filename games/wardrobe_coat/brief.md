# Wardrobe · Gray coat

On the left, the reader wears a wool coat, an ivory top and charcoal leggings sewn from the three patterns in `assets/clothes`. The original Still scan stands on the right at the same scale.

From the repository root, run `uv run tools/wardrobe_coat.py` once to build the wearer, then `./build/ichor play game=games/wardrobe_coat dlss5=0`. The builder uses the local Still and Rocketbox assets. If they are missing, run `games/still/fetch.sh` and `uv run tools/people.py Female_Adult_17` first.

Orbit with the mouse, zoom with the wheel, and adjust height with Q and E. V switches between the full outfit and a close view. K removes or replaces the coat. R resets the view.

The reference and the adapted head, hair and boots are from [HSRD-100](https://huggingface.co/datasets/digitalrealitylab/HSRD-100), HSR0028-Body-010 by Digital Reality Lab, 2025 ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The body and skeleton are adapted from [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox), Female_Adult_17 (MIT).
