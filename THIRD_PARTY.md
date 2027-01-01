# The work of others

## Files that the tools download

| What | From | License |
|---|---|---|
| `pkg/scene/fbx/ufbx.c` and `ufbx.h` | [ufbx](https://github.com/ufbx/ufbx) 0.25.0 by Samuli Raivio | [MIT or public domain](pkg/scene/fbx/LICENSE) |
| Multiplayer TLS | [AWS-LC 5.19.0](https://github.com/aws/aws-lc) via [Blood's pinned archives](pkg/multiplayer/package.blood) | [AWS-LC and its components](licenses/aws-lc.txt) |
| The street | [niagara_bistro](https://github.com/zeux/niagara_bistro), an edit of NVIDIA's [rtxdi-assets](https://github.com/NVIDIAGameWorks/rtxdi-assets), after [Amazon Lumberyard Bistro](https://developer.nvidia.com/orca/amazon-lumberyard-bistro) in the Open Research Content Archive | MIT; the original is CC-BY 4.0 |
| The people and their motion | [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox) | MIT |

## Code in this repository

| What | From | License |
|---|---|---|
| `pkg/script/quickjs` | [QuickJS-ng](https://github.com/quickjs-ng/quickjs) 0.19.0 by Fabrice Bellard, Charlie Gordon, Ben Noordhuis, Saúl Ibarra Corretgé and others | MIT |
| `pkg/script/minicoro` | [minicoro](https://github.com/edubart/minicoro) by Eduardo Bart | Public domain or MIT-0 |
| `pkg/script/wasm3` | [wasm3](https://github.com/wasm3/wasm3) 0.9.1-beta.1 by Steven Massey, Volodymyr Shymanskyy and others | MIT |
| `pkg/sound/decode/stb_vorbis.c` | [stb_vorbis](https://github.com/nothings/stb) 1.25 by Sean Barrett and others | Public domain or MIT |
| `pkg/sound/decode/dr_mp3.h` | [dr_mp3](https://github.com/mackron/dr_libs) 0.7.5 by David Reid, after [minimp3](https://github.com/lieff/minimp3) by Lion | Public domain or MIT-0 |
| `pkg/clothes/samples` | three patterns of [GarmentCode](https://github.com/maria-korosteleva/GarmentCode) by Maria Korosteleva, for the tests of the reader. The format of garment files begins with that of its patterns | MIT |
| `script/fonts` | parts of [Inter](https://github.com/rsms/inter) by the Inter Project Authors, [Source Serif 4](https://github.com/adobe-fonts/source-serif) by Adobe, and [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) by the JetBrains Mono Project Authors | OFL 1.1 |
| `assets/fonts` of a game, when `tools/fonts.py GAME` made them | parts of [Noto Sans JP, SC, TC and KR](https://github.com/notofonts/noto-cjk) by Adobe | OFL 1.1 |

`pkg/script/quickjs/quickjs.c` has a change that is marked there: the count of work goes down for the length of loops and for new objects too.

`pkg/script/wasm3` holds the folder `source` of the archive of the tag `v0.9.1-beta.1` (sha256 `378f0c815f9cbacb372661804366ae4c90e819e2c2b23f6aa609d3d05ae5d8af`) with these changes:

- `m3_exec_defs.h`, `m3_exec.h`: numbers of 32 bits and of 64 bits have a register each.
- `m3_math_utils.h`: on arm64 the processor makes the one form of "not a number" for `+`, `-`, `*` and `/`, as `kernels.c` sets it up.
- `m3_core.c`: new memory comes from `calloc`, so pages that a kernel leaves alone cost no time.
- `m3_compile.c`, `m3_env.h`, `m3_exec.h`: each instruction costs one step, and copying or filling memory costs one step for each 8 bytes.

`pkg/interface/fonts.blood` fills letters the way of [font-rs](https://github.com/raphlinus/font-rs) by Raph Levien.

`tools/fetch_tsrs.sh` downloads [tsrs](https://github.com/oxc-project/tsrs), a TypeScript compiler under Apache 2.0.

## Pictures of open ground

`tools/nature.py` downloads these scans from [Poly Haven](https://polyhaven.com), all under CC0, and makes the pictures of the ground of a `land` and of bark out of them: [leafy_grass](https://polyhaven.com/a/leafy_grass), [dirt_floor](https://polyhaven.com/a/dirt_floor), [rock_face](https://polyhaven.com/a/rock_face), [coast_sand_01](https://polyhaven.com/a/coast_sand_01), [snow_02](https://polyhaven.com/a/snow_02), [gravel_ground_01](https://polyhaven.com/a/gravel_ground_01), [forrest_ground_01](https://polyhaven.com/a/forrest_ground_01), [ganges_river_pebbles](https://polyhaven.com/a/ganges_river_pebbles), [bark_willow](https://polyhaven.com/a/bark_willow) and [pine_bark](https://polyhaven.com/a/pine_bark). The plants and rocks themselves are grown by `pkg/scene/plants.blood`.

## Movements

`tools/moves.py` makes the clips `stance_*` and `act_*` in `assets/people/clips` out of motions of others. It puts them onto the skeleton of the people, cuts them, and turns some of them.

| What | From | License |
| --- | --- | --- |
| `stance_block`, `stance_crawl`, `act_kick` | The [Open Motion Project](https://accad.osu.edu/research/motion-lab/mocap-system-and-data) by ACCAD, The Ohio State University | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) |
| all others | [Mesh2Motion](https://github.com/Mesh2Motion/mesh2motion-app) | CC0 |

## Things in the street

`tools/props.py` downloads these models, takes away triangles, makes their pictures smaller and compresses them. It repaints the cars, puts `car_dark` on the wheels of `car_red`, straightens the front wheels of `van_white`, gives `car_dark` and `van_white` other number plates, leaves out parts of some scenes, and makes other props out of parts of some models: a slice of bread in a basket, a piece of a pizza on a plate.
The models under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) come from Sketchfab by way of [Objaverse](https://huggingface.co/datasets/allenai/objaverse).

| Prop | From | License |
|---|---|---|
| `fallen_a`, `fallen_b` | [Leaf Set 028](https://ambientcg.com/a/LeafSet028) by ambientCG | CC0 |
| `knife`, `fork`, `spoon`, `place_setting`, `mustard_pot`, `pizza_plate`, `steak_frites` | [Cutlery](https://sketchfab.com/3d-models/33c02fde9da04482b227b07c6e9aa91b) by 3DDomino | CC BY 4.0 |
| `espresso`, `tray_used` | [Coffee cup](https://sketchfab.com/3d-models/b00505c3fc5b488da2ec1aa7bcfc2bc0) by broccoletto | CC BY 4.0 |
| `cappuccino`, `tray_used` | [Coffee Cup](https://sketchfab.com/3d-models/88be308975644de6b6d188915294f5c2) by simonustal | CC BY 4.0 |
| `vienna_coffee` | [Vienna coffee with Chantilly](https://sketchfab.com/3d-models/cd87fcf156eb4379b3f57e738d82d4f3) by alban | CC BY 4.0 |
| `pizza`, `pizza_eaten`, `pizza_plate` | [Pizza](https://sketchfab.com/3d-models/40d50989fec1460f8838b608d999ccd0) by rigsters | CC BY 4.0 |
| `salad` | [Salad plate](https://sketchfab.com/3d-models/e2a3f48382574bfba83e1ae8ba52860a) by alban | CC BY 4.0 |
| `burger` | [Home made burger by T & Q](https://sketchfab.com/3d-models/1c6f76f53e8a4f8ba29de91630e4cadc) by alban | CC BY 4.0 |
| `quiche` | [Quiche Kake](https://sketchfab.com/3d-models/72265e59796a408b898456305da92b3f) by topfrank2013 | CC BY 4.0 |
| `sandwich` | [Chicken Sandwich](https://sketchfab.com/3d-models/206269c3186c48ababd247d017a9fca6) by sdimaging | CC BY 4.0 |
| `steak`, `steak_frites` | [Florence Steak - Fiorentina bistecca](https://sketchfab.com/3d-models/969285ae788c41cd914387cecf088708) by shahriyarshahrabi | CC BY 4.0 |
| `oysters` | [Oysters](https://sketchfab.com/3d-models/4256cb215da54681bc63b2742be119be) by alban | CC BY 4.0 |
| `cheese_board` | [Cheese board](https://sketchfab.com/3d-models/34f6a85cd5bf48c797f34199309f161e) by alban | CC BY 4.0 |
| `apple_pie` | [Slice of apple pie on a coffee plate](https://sketchfab.com/3d-models/1e96b1fd3d3c42f3aef4f3cdb6051746) by alban | CC BY 4.0 |
| `bread`, `bread_basket` | [Sliced Bread](https://sketchfab.com/3d-models/5e8f3d6175d24aab97266f0cad5f1b7f) by smallpoly | CC BY 4.0 |
| `baguette` | [Baguette with paper](https://sketchfab.com/3d-models/f6ef41903e27424a9e5fab584e8db7e7) by alban | CC BY 4.0 |
| `croissant` | [Croissant](https://polyhaven.com/a/croissant) by Greg Zaal, Dario Barresi | CC0 |
| `phone` | [Apple iPhone 13 Pro Max](https://sketchfab.com/3d-models/4328dea00e47497dbeac73c556121bc9) by DatSketch | CC BY 4.0 |
| `sunglasses`, `sunglasses_folded` | [Aviator sunglasses](https://sketchfab.com/3d-models/00d1cb5aa82745228a3b764c97f867de) by Kimppo | CC BY 4.0 |
| `lighter` | [Lighter (Game Model)](https://sketchfab.com/3d-models/d593d46b2ad240d5a482ad6944bc3db3) by makivic | CC BY 4.0 |
| `keys` | [Door keys](https://sketchfab.com/3d-models/30afb0dd7d714f6bbbcd4acc891214da) by artemtem | CC BY 4.0 |
| `salt_pepper` | [Salt And Pepper Shakers](https://sketchfab.com/3d-models/5f2adebdda754e40915d1330a61fa70c) by Yanez-Designs | CC BY 4.0 |
| `newspaper` | [Newspaper](https://sketchfab.com/3d-models/84683791c7e74992b8f2baeb52595de6) by JeremyGrayson | CC BY 4.0 |
| `cigarette_pack` | [Cigarette pack](https://polyhaven.com/a/cigarette_pack) by Ulrich Büch | CC0 |
| `satchel` | [Leather Bag](https://sketchfab.com/3d-models/c1969377971847a5aa98aab13613d424) by maestronoov | CC BY 4.0 |
| `handbag` | [Leather purse](https://sketchfab.com/3d-models/96b255f1a8844de18a97ccad657bc6ca) by kiarash8585 | CC BY 4.0 |
| `travel_bag` | [Handbag](https://sketchfab.com/3d-models/0c32b5e717bd4a76a0420120f919e003) by Gold_Richman | CC BY 4.0 |
| `backpack` | [Retreat Herschel bag](https://sketchfab.com/3d-models/3f5948f7f47343acb868072a7fe92ada) by alban | CC BY 4.0 |
| `straw_hat` | [Hat - Cappello](https://sketchfab.com/3d-models/7934c5914213431d94272b50f8b82fcd) by topfrank2013 | CC BY 4.0 |
| `coat_leather` | [Cheap Shearling Jacket #AgisoftClothesChallenge](https://sketchfab.com/3d-models/7a83e42df056449cae4465039a73a691) by nebulousflynn | CC BY 4.0 |
| `coat_army` | [REAL Army Jacket](https://sketchfab.com/3d-models/730e9269cdb647f1898b2b87190d6b4e) by csheffield | CC BY 4.0 |
| `coat_denim` | [Jeans Jacket #AgisoftClothesChallenge](https://sketchfab.com/3d-models/4348be24475c45dd9a5bdf6e62ba7ebc) by Sircher | CC BY 4.0 |
| `car_red`, the wheels of `car_dark` | [Nissan Micra](https://sketchfab.com/3d-models/66aa00a8fd2c44498d1541c399df3673) by NissanFR | CC BY 4.0 |
| `car_dark` | [Golf R32](https://sketchfab.com/3d-models/8171332b39be45e896a7fdf3c3e66354) by nickbroad | CC BY 4.0 |
| `van_white` | [Suzuki Carry Minivan](https://sketchfab.com/3d-models/5c0007c0c6ed4d298b8c80646efa09d2) by ProPolyModels | CC BY 4.0 |
| `bicycle` | [Bike Ardis Verona 28"](https://sketchfab.com/3d-models/99d6dce2e49e4ba185ac108ab044524d) by oksana_grym | CC BY 4.0 |
| `racing_bicycle` | [Racing Bicycle](https://sketchfab.com/3d-models/223901fe94de4d55b6324e7d7e273469) by topfrank2013 | CC BY 4.0 |
| `moped` | [Moped - Vespa Piaggio Bravo](https://sketchfab.com/3d-models/bb7549d851784b238b917ade58dad1c5) by kird3rf | CC BY 4.0 |
| `scooter` | [Vespa px125](https://sketchfab.com/3d-models/d8d0022e70d048b4a87f7248655f73bf) by alban | CC BY 4.0 |
| `hand_truck` | [Hand truck](https://polyhaven.com/a/hand_truck) by Mutanzom3D | CC0 |
| `crate_red` | [Plastic crate 01](https://polyhaven.com/a/plastic_crate_01) by PierreB3D | CC0 |
| `crate_orange` | [Plastic crate 02](https://polyhaven.com/a/plastic_crate_02) by Fabi_G | CC0 |
| `crate_low` | [Plastic crate 03](https://polyhaven.com/a/plastic_crate_03) by Pacific Penguin | CC0 |
| `box` | [Cardboard box 01](https://polyhaven.com/a/cardboard_box_01) by Rahul Chaudhary | CC0 |
| `box_open` | [Cardboard Box](https://sketchfab.com/3d-models/c4e96709c1c9469bace0dceec55ae608) by ArtDmitriyK | CC BY 4.0 |
| `assets/animals/wolf` | [Animated Wolf Scene](https://sketchfab.com/3d-models/5d55506494e5460eaadf04370e07cd5c) by roo3d, with other clips and gaits | CC BY 4.0 |
| `assets/animals/dog` | [Dog rigged](https://sketchfab.com/3d-models/c421cc55801544d1b40d30478fb9d88f) by Nyilonelycompany, with other clips and gaits | CC BY 4.0 |
| `assets/animals/cat` | [cat Walk](https://sketchfab.com/3d-models/fc6e597a81ce4dc291dcca6a9e6888ba) by erinaekasyaharani, with other clips and gaits | CC BY 4.0 |
| `assets/animals/cow` | [Cow+motions](https://sketchfab.com/3d-models/cfacf56db7934b6cb7382fd1c3e428f1) by Kapi777, with other clips and gaits | CC BY 4.0 |
| `assets/animals/chicken` | [Chicken- Free](https://sketchfab.com/3d-models/f0acb761248b489689ef87c726d43959) by animated3d.us, with other clips and gaits | CC BY 4.0 |
| `bin_bag` | [Trashbag](https://polyhaven.com/a/trashbag) by Benny Weimer | CC0 |
| the letters on the number plates of `car_dark` and `van_white` | the font [Barlow](https://fonts.google.com/specimen/Barlow) | OFL 1.1 |
| the letters on `menu`, `receipt`, `bill`, `mustard_pot`, `sign_post` and the posters | the fonts [Anton](https://fonts.google.com/specimen/Anton), [EB Garamond](https://fonts.google.com/specimen/EB+Garamond) and [Share Tech Mono](https://fonts.google.com/specimen/Share+Tech+Mono) | OFL 1.1 |

## Materials of rooms

`tools/materials.py` makes the materials that games build rooms and things with out of scans of [Poly Haven](https://polyhaven.com), which are CC0. It changes their colors and how rough they are. Steel, brass, iron, paper, plastic and rubber are its own work.

| Material | From |
|---|---|
| oak | [Oak Veneer 01](https://polyhaven.com/a/oak_veneer_01) by Jenelle van Heerden |
| oak, as a floor | [Laminate Floor 03](https://polyhaven.com/a/laminate_floor_03) by Dario Barresi and Charlotte Baglioni |
| walnut | [Walnut Veneer](https://polyhaven.com/a/walnut_veneer) by Jenelle van Heerden |
| walnut, as a floor | [Wood Floor](https://polyhaven.com/a/wood_floor) by Dimitrios Savva |
| pine | [Coated Pine](https://polyhaven.com/a/coated_pine) by Charlotte Baglioni and Rico Cilliers |
| pine, as a floor | [Hinoki Planks](https://polyhaven.com/a/hinoki_planks) by Charlotte Baglioni |
| paint | [Beige Wall 001](https://polyhaven.com/a/beige_wall_001) by Dimitrios Savva and Rico Cilliers |
| plaster | [Painted Plaster Wall](https://polyhaven.com/a/painted_plaster_wall) by Amal Kumar |
| brick | [Red Brick](https://polyhaven.com/a/red_brick) by Rob Tuytel |
| concrete | [Concrete Wall 008](https://polyhaven.com/a/concrete_wall_008) by Dario Barresi and Charlotte Baglioni |
| tiles | [Long White Tiles](https://polyhaven.com/a/long_white_tiles) by Jenelle van Heerden and Sergej Majboroda |
| tiles, as a floor | [Floor Tiles 06](https://polyhaven.com/a/floor_tiles_06) by Rob Tuytel |
| leather | [Brown Leather](https://polyhaven.com/a/brown_leather) by Rob Tuytel |
| cloth | [Rough Linen](https://polyhaven.com/a/rough_linen) by colormass and Rico Cilliers |

## Fabrics

`tools/fabrics.py` makes the threads and pile that these fabrics have up close out of scans of real cloth, which are CC0. It cuts a square out of each that repeats, takes its color away, and makes its relief deeper. It draws denim, jersey, knits, ribs, nylon, silk and wool itself.

| Fabric | From |
|---|---|
| cotton | [Stretch Poplin](https://polyhaven.com/a/stretch_poplin) by colormass and Rico Cilliers |
| twill | [Terlenka](https://polyhaven.com/a/terlenka) by colormass and Rico Cilliers |
| fleece | [Polar Fleece](https://polyhaven.com/a/polar_fleece) by colormass and Rico Cilliers |
| corduroy | [Ribbed Corduroy](https://polyhaven.com/a/ribbed_corduroy) by colormass and Rico Cilliers |
| satin | [Crepe Satin](https://polyhaven.com/a/crepe_satin) by colormass and Rico Cilliers |
| linen | [Rough Linen](https://polyhaven.com/a/rough_linen) by colormass and Rico Cilliers |
| leather | [Leather 030](https://ambientcg.com/a/Leather030) by ambientCG |

## The café

The scene is modeled after the photograph [Paris 75001 Rue Saint-Honoré Sidewalk café](https://commons.wikimedia.org/wiki/File:Paris_75001_Rue_Saint-Honor%C3%A9_Sidewalk_caf%C3%A9.jpg) by Maria Eklind, [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/). The photograph gave the camera, the place of things and their colors.

`tools/honore.py` builds this scene and makes its pictures. Some of them take details from scans of [Poly Haven](https://polyhaven.com), which are CC0: [Plastered Wall 03](https://polyhaven.com/a/plastered_wall_03) by Rob Tuytel, [Scuffed Cement](https://polyhaven.com/a/scuffed_cement) by Dimitrios Savva and Dario Barresi, [Concrete Floor Worn 001](https://polyhaven.com/a/concrete_floor_worn_001) by Dimitrios Savva and Rico Cilliers, and [Asphalt 04](https://polyhaven.com/a/asphalt_04) by Sergej Majboroda and Jenelle van Heerden. It also uses props from the table above, some in other colors. Its letters are drawn with fonts from [Google Fonts](https://fonts.google.com), all under OFL 1.1: Gelasio, Arimo, Archivo Black, Tinos, Kaushan Script, Pinyon Script, Bodoni Moda, Libre Baskerville, Cabin, Rokkitt and Caveat Brush.

The letters on its signs and on those of the street are of the fonts [Gelasio](https://fonts.google.com/specimen/Gelasio), [Arimo](https://fonts.google.com/specimen/Arimo), [Archivo Black](https://fonts.google.com/specimen/Archivo+Black), [Pinyon Script](https://fonts.google.com/specimen/Pinyon+Script), [Kaushan Script](https://fonts.google.com/specimen/Kaushan+Script), [Tinos](https://fonts.google.com/specimen/Tinos), [Bodoni Moda](https://fonts.google.com/specimen/Bodoni+Moda), [Libre Baskerville](https://fonts.google.com/specimen/Libre+Baskerville), [Cabin](https://fonts.google.com/specimen/Cabin), [Rokkitt](https://fonts.google.com/specimen/Rokkitt) and [Caveat Brush](https://fonts.google.com/specimen/Caveat+Brush), all under OFL 1.1.

The people whom `tools/scans.py`, `tools/seated.py` and `tools/walkers.py` put there are scans of real people in their own clothes, who agreed to it: Digital Reality Lab, [HSRD-100: 100 High-Quality 3D Human Scans Dataset](https://huggingface.co/datasets/digitalrealitylab/HSRD-100), 2025, full repository at [humanscanrepository.com](https://humanscanrepository.com/), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The tools turn them, take away the floor and some of their triangles, repair and resize their pictures, take the light of the scanner's room out of them, smooth what hair left on their skin, grow strands of hair where they have hair, change the colors of some of the clothes, hair and skin, put a print on one shirt, add glasses and phones, and bend them into other poses, to sit or to walk. Where their skin, hair, clothes and bones are is said in the pictures and lists of `tools/labels/people`, which were drawn after the scans.

## Example games

The alley of `games/still` is [Hidden Alley](https://blog.polyhaven.com/hidden-alley/) by [Poly Haven](https://polyhaven.com), CC0. `tools/alley.py` downloads it with larger versions of its pictures, turns it into glTF, and hangs some of its leaves in the air. The people in it are from HSRD-100, as told above, turned into models in the same way.

Yuna in `games/parcels` is [Asian Girl](https://mcpato.itch.io/asian-girl-ps2-style-character) by McPato, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `ichor add character` scaled the model and gave it the bones that the other people have.

## Packages

| What | License |
|---|---|
| [blood-3d-formats](https://github.com/needle-tools/blood-3d-formats) 0.3.0 by Needle Tools, glTF validation and mesh decompression | [MIT](licenses/blood-3d-formats.txt) |
| [Draco](https://github.com/google/draco) by The Draco Authors, adapted by Needle Tools | [Apache 2.0](licenses/apache.txt) |
| [bbox3d](https://github.com/Joseluk/bbox3d), physics | MIT |
| `image`, `jsonrpc`, `math` and `mcp` of [Blood](https://github.com/anomalyco/blood) | MIT |
| [ufbx](https://github.com/ufbx/ufbx), [etcpak](https://github.com/wolfpld/etcpak) and [meshoptimizer](https://github.com/zeux/meshoptimizer), used by the tools | MIT; BSD-3-Clause; MIT |
| [Numba](https://github.com/numba/numba), used by the tools | BSD-2-Clause |
| [NumPy](https://github.com/numpy/numpy), [SciPy](https://github.com/scipy/scipy) and [Pillow](https://github.com/python-pillow/Pillow), used by the tools | BSD-3-Clause; BSD-3-Clause; MIT-CMU |
| [Open3D](https://github.com/isl-org/Open3D), used by `tools/scan_maps.py` | MIT |
| [PyTorch](https://github.com/pytorch/pytorch), used by `tools/denoiser` | BSD-3-Clause |

[DLSS](https://github.com/NVIDIA/DLSS) of NVIDIA cleans, enlarges and makes up pictures on RTX cards. `tools/fetch_dlss.sh` downloads it, and no file of it is in this repository. It comes under [NVIDIA's own license](https://github.com/NVIDIA/DLSS/blob/main/LICENSE.txt), which allows to ship its libraries inside of an application. Before a commercial release it asks for a notice to NVIDIA and for NVIDIA's marks in the product.

[Open Image Denoise](https://github.com/RenderKit/oidn) of Intel (Apache-2.0) cleans the light of each frame on RTX cards. `tools/fetch_oidn.sh` downloads it, and no file of it is in this repository.

DLSS 5 comes under the same license. `tools/fetch_dlss5.sh` takes it out of NVIDIA's release of [RTX Remix](https://github.com/NVIDIAGameWorks/rtx-remix), and gets [GE-Proton](https://github.com/GloriousEggroll/proton-ge-custom) to run it, whose parts each have a license of their own. When there is no compiler for Windows, it uses [llvm-mingw](https://github.com/mstorsjo/llvm-mingw) once to build the helper. No file of these is in this repository. How `tools/dlss5` gives DLSS 5 its motion follows the notes of [OpenDLSS-NR](https://github.com/maanHimself/OpenDLSS-NR) (MIT) and `rtx_ngx_wrapper.cpp` of [dxvk-remix](https://github.com/NVIDIAGameWorks/dxvk-remix) (zlib).

The player on foot follows the geometric character mover that [Box2D's documentation](https://box2d.org/documentation/md_character.html) describes, on top of the queries of bbox3d.

## Papers that the code follows

- Lin et al. 2022, "Generalized Resampled Importance Sampling: Foundations of ReSTIR"
- Lin et al. 2026, "ReSTIR PT Enhanced"
- Junkins et al. 2026, on the compatibility of paths between pixels
- Shi et al. 2026, on the light of a pixel gathered over space and time
- Boksansky et al. 2021, "Rendering Many Lights with Grid-Based Reservoirs"
- Binder et al. 2018, "Fast Path Space Filtering by Jittered Spatial Hashing"
- Hillaire 2020, "A Scalable and Production Ready Sky and Atmosphere Rendering Technique"
- Hillaire 2016, "Physically Based Sky, Atmosphere and Cloud Rendering in Frostbite"
- Schneider and Vos 2015, "The Real-time Volumetric Cloudscapes of Horizon Zero Dawn"
- Işık et al. 2021, "Interactive Monte Carlo Denoising using Affinity of Neural Features"
- Thomas et al. 2022, "Temporally Stable Real-Time Joint Neural Denoising and Supersampling"
- Schied et al. 2017, "Spatiotemporal Variance-Guided Filtering"
- Zhdan 2021, "ReBLUR: A Hierarchical Recurrent Denoiser", the text
- Karis 2014, "High Quality Temporal Supersampling"
- Marschner et al. 2003, "Light Scattering from Human Hair Fibers"
- d'Eon et al. 2011, "An Energy-Conserving Hair Reflectance Model"
- Jensen et al. 2001, "A Practical Model for Subsurface Light Transport"
- McGuire et al. 2012, "A Reconstruction Filter for Plausible Motion Blur"
- Gustafsson, "Bokeh depth of field in a single pass"
- Karis 2013, "Tone mapping"
- Roberts 2018, "The Unreasonable Effectiveness of Quasirandom Sequences"
- Barry and Goldman 1988, "A Recursive Evaluation Algorithm for a Class of Catmull-Rom Splines"
- Duff et al. 2017, "Building an Orthonormal Basis, Revisited"
- Cigolle et al. 2014, "A Survey of Efficient Representations for Independent Unit Vectors"
- Krisciunas and Schaefer 1991, "A model of the brightness of moonlight"
- Marshall and Palmer 1948, "The distribution of raindrops with size"; Atlas et al. 1973, "Doppler radar characteristics of precipitation at vertical incidence"; Rayleigh 1879, "On the capillary phenomena of jets"
- Coakley and Chylek 1975, "The two-stream approximation in radiative transfer"
- Shettle and Weinman 1970, "The transfer of solar irradiance through inhomogeneous turbid atmospheres"
- Worley 1996, "A cellular texture basis function"; Perlin 2002, "Improving noise"
- Schroeder 1965, "New method of measuring reverberation time"
- Vincent and Soille 1991, "Watersheds in Digital Spaces", for the stones in normal maps
- Jimenez 2014, "Next Generation Post Processing in Call of Duty: Advanced Warfare"
- King 1971, "The Profile of a Star Image"
- Karis 2014, "Physically Based Shading on Mobile"
- Heitz 2014, "Understanding the Masking-Shadowing Function in Microfacet-Based BRDFs"
- Dupuy and Benyoub 2023, "Sampling Visible GGX Normals with Spherical Caps"
- Portsmouth et al. 2025, "EON: A Practical Energy-Preserving Rough Diffuse BRDF"
- Wang et al. 2022, "SpongeCake: A Layered Microflake Surface Appearance Model"; Heitz et al. 2015, "The SGGX Microflake Distribution", for the threads of cloth
- Sadeghi et al. 2013, "A Practical Microcylinder Appearance Model for Cloth Rendering"
- Zeltner et al. 2022, "Practical Multiple-Scattering Sheen Using Linearly Transformed Cosines"
- Henyey and Greenstein 1941, "Diffuse radiation in the Galaxy"
- Matusik et al. 2003, "A Data-Driven Reflectance Model", whose [data](https://zenodo.org/records/8101680) is under CC BY-SA 4.0; Dupuy and Jakob 2018, "An Adaptive Parameterization for Efficient Material Acquisition and Rendering"; Li et al. 2026, "RoboCloth": the numbers of `shaders/core/cloth.h` are fitted to what these measured
- Stewart and Langer 1997, "Towards Accurate Recovery of Shape from Shading under Diffuse Lighting", for the light in corners
- Turquin 2019, "Practical multiple scattering compensation for microfacet models"
- Christensen and Burley 2015, "Approximate Reflectance Profiles for Efficient Subsurface Scattering"
- Cornette and Shanks 1992, "Physically reasonable analytic expression for the single-scattering phase function"
- Hanika 2021, "Hacking the Shadow Terminator"
- Banerjee et al. 2005, "Clustering on the Unit Hypersphere using von Mises-Fisher Distributions"; Toksvig 2005, "Mipmapping Normal Maps"
- Finlayson and Trezzi 2004, "Shades of Gray and Colour Constancy"
- Talbot et al. 2005, "Importance Resampling for Global Illumination"
- Veach and Guibas 1995, "Optimally Combining Sampling Techniques for Monte Carlo Rendering"
- O'Neill 2014, "PCG: A Family of Simple Fast Space-Efficient Statistically Good Algorithms for Random Number Generation"
- Vose 1991, "A linear algorithm for generating random numbers with a given distribution"
- Hart, Nilsson and Raphael 1968, "A Formal Basis for the Heuristic Determination of Minimum Cost Paths"
- Curle 1955, "The influence of solid boundaries upon aerodynamic sound"
- Jot and Chaigne 1991, "Digital delay networks for designing artificial reverberators"
- Brown and Duda 1998, "A structural model for binaural sound synthesis"
- Barron and Lee 1988, "Energy relations in concert auditoriums. I"
- Maekawa 1968, "Noise reduction by screens"
- Simper 2013, "Solving the continuous SVF equations using trapezoidal integration and equivalent currents"
- Peterson and Barney 1952, "Control Methods Used in a Study of the Vowels"
- ISO 9613-1, on the absorption of sound by the atmosphere; ITU-R BS.1770, on the loudness of audio programmes
- Taubin 1995, "A signal processing approach to fair surface design"
- Macklin et al. 2016, "XPBD: Position-Based Simulation of Compliant Constrained Dynamics"
- Mancewicz et al. 2014, "Delta Mush"
- Baraff and Witkin 1998, "Large Steps in Cloth Simulation"
- Choi and Ko 2002, "Stable but Responsive Cloth"
- Volino and Magnenat-Thalmann 2006, "Resolving Surface Collisions through Intersection Contour Minimization"
- Tuckerman, Berne and Martyna 1992, "Reversible multiple time scale molecular dynamics"
- Zener 1948, "Elasticity and Anelasticity of Metals"
- Irons and Treharne 1971, "A bound theorem in eigenvalues and its practical applications"
- von Mises and Pollaczek-Geiringer 1929, "Praktische Verfahren der Gleichungsauflösung"
- Lee and Seung 2001, "Algorithms for Non-negative Matrix Factorization"
- Ericson 2004, "Real-Time Collision Detection"
- Moeller and Trumbore 1997, "Fast, Minimum Storage Ray/Triangle Intersection"
- van Oosterom and Strackee 1983, "The Solid Angle of a Plane Triangle"
- Boubekeur and Alexa 2008, "Phong Tessellation"
- Ramamoorthi and Hanrahan 2001, "An efficient representation for irradiance environment maps"
- Barequet and Sharir 1995, "Filling gaps in the boundary of a polyhedron"
- Fisher 1936, "The use of multiple measurements in taxonomic problems"
- Wyman, Sloan and Shirley 2013, "Simple Analytic Approximations to the CIE XYZ Color Matching Functions"

The light cache follows the idea of NVIDIA's SHaRC, with code of its own.
