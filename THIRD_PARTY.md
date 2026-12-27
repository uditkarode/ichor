# The work of others

## Files that the tools download

| What | From | License |
|---|---|---|
| The street | [niagara_bistro](https://github.com/zeux/niagara_bistro), an edit of NVIDIA's [rtxdi-assets](https://github.com/NVIDIAGameWorks/rtxdi-assets), after [Amazon Lumberyard Bistro](https://developer.nvidia.com/orca/amazon-lumberyard-bistro) in the Open Research Content Archive | MIT; the original is CC-BY 4.0 |
| The people and their motion | [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox) | MIT |

## The café

`tools/honore.py` builds this scene and makes its pictures. Some of them take details from scans of [Poly Haven](https://polyhaven.com), which are CC0: [Plastered Wall 03](https://polyhaven.com/a/plastered_wall_03) by Rob Tuytel, [Scuffed Cement](https://polyhaven.com/a/scuffed_cement) by Dimitrios Savva and Dario Barresi, [Concrete Floor Worn 001](https://polyhaven.com/a/concrete_floor_worn_001) by Dimitrios Savva and Rico Cilliers, and [Asphalt 04](https://polyhaven.com/a/asphalt_04) by Sergej Majboroda and Jenelle van Heerden.

These props of `assets/props` are in it, some in other colors. They are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

| Prop | From | License |
|---|---|---|
| `knife`, `fork`, `spoon` | [Cutlery](https://sketchfab.com/3d-models/33c02fde9da04482b227b07c6e9aa91b) by 3DDomino | CC BY 4.0 |
| `espresso` | [Coffee cup](https://sketchfab.com/3d-models/b00505c3fc5b488da2ec1aa7bcfc2bc0) by broccoletto | CC BY 4.0 |
| `pizza` | [Pizza](https://sketchfab.com/3d-models/40d50989fec1460f8838b608d999ccd0) by rigsters | CC BY 4.0 |
| `salad` | [Salad plate](https://sketchfab.com/3d-models/e2a3f48382574bfba83e1ae8ba52860a) by alban | CC BY 4.0 |
| `steak` | [Florence Steak - Fiorentina bistecca](https://sketchfab.com/3d-models/969285ae788c41cd914387cecf088708) by shahriyarshahrabi | CC BY 4.0 |
| `phone` | [Apple iPhone 13 Pro Max](https://sketchfab.com/3d-models/4328dea00e47497dbeac73c556121bc9) by DatSketch | CC BY 4.0 |
| `satchel` | [Leather Bag](https://sketchfab.com/3d-models/c1969377971847a5aa98aab13613d424) by maestronoov | CC BY 4.0 |
| `straw_hat` | [Hat - Cappello](https://sketchfab.com/3d-models/7934c5914213431d94272b50f8b82fcd) by topfrank2013 | CC BY 4.0 |
| `coat_leather` | [Cheap Shearling Jacket #AgisoftClothesChallenge](https://sketchfab.com/3d-models/7a83e42df056449cae4465039a73a691) by nebulousflynn | CC BY 4.0 |
| `coat_denim` | [Jeans Jacket #AgisoftClothesChallenge](https://sketchfab.com/3d-models/4348be24475c45dd9a5bdf6e62ba7ebc) by Sircher | CC BY 4.0 |
| `car_red` | [Nissan Micra](https://sketchfab.com/3d-models/66aa00a8fd2c44498d1541c399df3673) by NissanFR | CC BY 4.0 |
| `car_dark` | [Golf R32](https://sketchfab.com/3d-models/8171332b39be45e896a7fdf3c3e66354) by nickbroad | CC BY 4.0 |
| `van_white` | [Suzuki Carry Minivan](https://sketchfab.com/3d-models/5c0007c0c6ed4d298b8c80646efa09d2) by ProPolyModels | CC BY 4.0 |
| `scooter` | [Vespa px125](https://sketchfab.com/3d-models/d8d0022e70d048b4a87f7248655f73bf) by alban | CC BY 4.0 |

## Packages

| What | License |
|---|---|
| [bbox3d](https://github.com/Joseluk/bbox3d), physics | MIT |
| `image`, `jsonrpc`, `math` and `mcp` of [Blood](https://github.com/anomalyco/blood) | MIT |
| [ufbx](https://github.com/ufbx/ufbx) and [etcpak](https://github.com/wolfpld/etcpak), used by `tools/people.py` | MIT; BSD-3-Clause |

The player on foot follows the geometric character mover that [Box2D's documentation](https://box2d.org/documentation/md_character.html) describes, on top of the queries of bbox3d.

## Papers that the shaders follow

- Lin et al. 2022, "Generalized Resampled Importance Sampling: Foundations of ReSTIR"
- Lin et al. 2026, "ReSTIR PT Enhanced"
- Junkins et al. 2026, on the compatibility of paths between pixels
- Shi et al. 2026, on the light of a pixel gathered over space and time
- Binder et al. 2018, "Fast Path Space Filtering by Jittered Spatial Hashing"
- Hillaire 2020, "A Scalable and Production Ready Sky and Atmosphere Rendering Technique"
- Hillaire 2016, "Physically Based Sky, Atmosphere and Cloud Rendering in Frostbite"
- Schneider and Vos 2015, "The Real-time Volumetric Cloudscapes of Horizon Zero Dawn"
- Marschner et al. 2003, "Light Scattering from Human Hair Fibers"
- Jensen et al. 2001, "A Practical Model for Subsurface Light Transport"
- McGuire et al. 2012, "A Reconstruction Filter for Plausible Motion Blur"
- Gustafsson, "Bokeh depth of field in a single pass"
- Karis 2013, "Tone mapping"
- Duff et al. 2017, "Building an Orthonormal Basis, Revisited"
- Cigolle et al. 2014, "A Survey of Efficient Representations for Independent Unit Vectors"
- Krisciunas and Schaefer 1991, "A model of the brightness of moonlight"
- Coakley and Chylek 1975, "The two-stream approximation in radiative transfer"
- Shettle and Weinman 1970, "The transfer of solar irradiance through inhomogeneous turbid atmospheres"
- Worley 1996, "A cellular texture basis function"; Perlin 2002, "Improving noise"
- Schroeder 1965, "New method of measuring reverberation time"
