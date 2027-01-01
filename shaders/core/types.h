// The layout of the scene's buffers. `pkg/render/world.blood` writes them.

struct Vertex {
    uint normal;
    // The lowest bit of the upper half is the side of the bitangent.
    uint tangent;
};

struct Instance {
    packed_float3 x, y, z, at;
    uint first_index;
    uint first_vertex;
    uint material;
    // The first of this instance's lights, NO_LIGHT, or UNLISTED for one that glows but gives no light to others.
    uint first_light;
};


// Where an instance was in the last frame.
struct Placement { packed_float3 x, y, z, at; };

// An instance as `ichor.gpu.Gpu.new_scene_accel` takes it.
struct Placed { Placement place; uint options, mask, offset, structure; };

// What a vertex of a figure is made from: a vertex of its rig, and up to four bones with their weights, a byte each.
struct Bent { uint from_, joints, weights; };

// Shift back to the source mesh. The current and previous starts
// belong to the whole level and are relative to their own arrays.
struct FigurePart { uint rest_shift, first, before; };

struct Material {
    packed_float3 base;
    float cutoff;
    packed_float3 specular;
    float roughness;
    packed_float3 emissive;
    // How many meters of solid glass it takes to give light its color, or zero where each surface does.
    float depth;
    uint base_texture, specular_texture, normal_texture, emissive_texture;
    uint flags;
    // Which way hair runs: the cosine and sine of twice the angle, with a length of 1 for hair that lies, half that for cropped hair that
    // stands up, and 0 for none.
    uint strand_texture;
    // The map of the single stones of a wall or of paving: see `pkg/render/stones.blood`.
    uint stones;
    // What clothes or hair are dyed with: a factor for each color as `dye_of` reads it, and how much of their own color stays. Of ground too.
    uint dye;
    float dye_keeps;
    // The index of refraction of solid glass over that of what is around it.
    float index;
    // How much of a layer of clear varnish is on it, from 0 to 1, and how rough that is.
    float coat, coat_roughness;
    // The share of it that dust covers where it faces up.
    float dust;
    // What someone changed by eye: see `Tuned` in `pkg/scene/scene.blood`.
    float rougher, shine, bright;
    // The number of what it is woven or knitted of in `core/fabrics.h`, or 0. With a texture each place has its own: 16 times that is
    // in its red.
    uint fabric, fabric_texture;
    // For thin cloth of no fabric: the share of light that it passes on, and the color of that as `pack_color` has it, whose last byte is
    // zero where it is that of the cloth.
    float passes;
    uint passes_color;
    // How many meters above it shadows on a person begin whose surface has pits and steps that people do not have, as that of a scan.
    float pits;
    // The liquid that it is the surface of, as LIQUID_POOL and so on, or 0.
    uint liquid;
    // Where its three `PLACED_*` pictures begin in `placings`, counted from 1, or 0 where all lie on the texture coordinates as they are.
    uint placed;
};

// Where a picture lies: see `Placing` in `pkg/scene/scene.blood`.
struct Placing { packed_float2 across, down, shift; };
#define PLACED_SPECULAR 0u
#define PLACED_NORMAL 1u
#define PLACED_EMISSIVE 2u

struct Light {
    packed_float3 p;
    float area;
    packed_float3 e1;
    // The flags of its material.
    uint flags;
    packed_float3 e2;
    // Its lamp, and its share of the light that the whole lamp gives off.
    uint lamp;
    packed_float3 radiance;
    float share;
};

// A whole lamp: triangles that touch each other and glow.
struct Lamp {
    // From the first corner of the light `light`, which moves with the lamp, to its middle.
    packed_float3 middle;
    float radius;
    // Luminance times area.
    float power;
    uint light, flags;
    uint first_part, parts;
    // Whether it has no open edges, as a bulb.
    uint closed;
};

// What a look at many lamps needs of each one: its middle where it is now, and its power times what `lamp_power` says.
// `way` is where a lamp with a beam looks, as `pack_lamp_normal` makes it, or 0 for one that shines all around.
struct LampSpot { packed_float3 at; float radius; float strength; uint way; };

// How large a lamp looks from each side, over its whole surface: the root of this quadratic form of the direction.
struct LampShape { float xx, yy, zz, xy, xz, yz; };

// `upto` is the share of the lamp's light up to and with this one.
struct LampPart { uint light; float upto; };

struct LightRef { uint instance, primitive; };

// A triangle in short, for light that bounces off it: its material averaged over its area.
#define FACET_LAMP 1u
struct Facet {
    // The last byte holds MATERIAL_PASSES, PIXEL_MATTE and FACET_LAMP.
    uint diffuse;
    // The last byte holds the roughness. Thin cloth has what it passes on to its other side in place of what it mirrors.
    uint f0;
};
struct RigidFacet { uint normal; Facet colors; };

// One slot of the alias table: keep this light with chance `keep`, else take `other`.
struct Alias { float keep; uint other; float pdf; float other_pdf; };

// The lamps that shine the most on a cell of space: see `core/lamps.h`.
#define LAMPS_KEPT 32u
#define LAMP_INDEX 0xffffffu
struct LampCell {
    // Where the cell is, or zero for one that is not ready.
    uint place;
    // The chance to pick any lamp of the scene, by power.
    float rest;
    // In steady light, whether a ray found a lamp that was crossed out.
    // In paths, the revision of the lamps if this distribution can be reused.
    uint found;
    // The sum of the chances of the first ones in cell_lamps, which are apart: see core/changes.h.
    float apart;
};

// What a frame keeps of a lamp for the next one: where it is, which way it faces and how strong it is, the same for when its last
// change began, and the frame of that. `apart` is zero, or one more than its place in `LampChanges::apart_of`, with
// `APART_LIT` if it gave light before, and the frame when it got the place from the ninth bit on.
// `swept` is about the share of its light that thin cloth moving near it has changed of late. For paths, `shaded` is the share that ends on thin cloth
// around it, which is `gap` meters away on average.
struct LampWatch { packed_float3 at; float strength; packed_float3 way; uint apart; packed_float3 at_first; float strength_first; packed_float3 way_first; uint since; float swept, shaded, gap; uint pad; };
// A lamp that changed. The names that end in `before` are for the last frame, and those in `first` for when the change began.
// `turned` is the share of its light that went elsewhere because it turned, for a lamp without a beam, and `age` for how many frames it is so.
struct LampChange {
    packed_float3 at; float strength; packed_float3 at_before; float strength_before; packed_float3 at_first; float strength_first;
    packed_float3 way; float radius; packed_float3 way_before; float turned; packed_float3 way_first; float turned_first;
    // `apart` is 0 for a lamp whose light is kept with that of the others, 1 for one that was apart when the change began, and 2 for one
    // that is since.
    uint lamp, flags, age, apart;
};
#define CHANGES_MOST 16u
#define APART_MOST 16u
#define APART_LIT 128u
// The low half of `recent` counts changes still spreading across surfaces. Its high half counts changes since the last frame.
// `moving` counts the lamps that are not where they
// were in the last frame, or not turned as they were, and `arrived` those that were somewhere else entirely, or off. `calm` is for how
// many frames none did any of that. `apart` counts the lamps in `apart_of`, which has one more than the number of each or zero, and
// `apart_now` and `apart_before` add up how strong those are and were, in units of `APART_UNIT`.
struct LampChanges {
    uint count, recent, moving, arrived, calm, apart, apart_now, apart_before;
    LampChange of[CHANGES_MOST];
    uint apart_of[APART_MOST];
    // Changes to the exact inputs of weigh_lamps, even ones too small to
    // warrant throwing out the lighting history. Cells can span many frames.
    uint revision;
    // How many of `cloth_moving` there are, and how many lamps that thin cloth is around.
    uint cloth_moves, shaded;
};

// Some triangles of thin cloth that lie together. `placed` is where `placements` has them, or NO_HIT for what stands still.
struct ClothPart { uint placed; };
// Parts are made of pieces, which are small enough for one thread each.
struct ClothPiece { uint instance, first, count, part; };
// The box around the corners that the pieces of a part have met so far, and how far those went at most, all as `ordered` writes numbers.
struct ClothSum { uint low_x, low_y, low_z, high_x, high_y, high_z, moved, pad; };
// The box around a part, and how many meters its corners went at most since the last frame. In `cloth_moving` the box also holds where they were then.
struct ClothBox { packed_float3 low; float moved; packed_float3 high; uint shows; };

// See camera_omits in render/world.blood. Pipelines shared between
// scenes use zero so they can handle all materials.
#define OMIT_WATER 1u
#define OMIT_GLASS 2u
#define OMIT_SKIN 4u
#define OMIT_LAND 8u
#define OMIT_COAT 16u
#define OMIT_SOLID 32u
#define OMIT_CLOTH 64u
#ifndef CAMERA_OMITS
#define CAMERA_OMITS 0u
#endif

// What cleans the picture of a frame, in `denoiser`.
#define DENOISER_METALFX 0u
#define DENOISER_OWN 1u
#define DENOISER_DLSS 2u

#ifndef LIGHTING_MODE
#define LIGHTING_MODE uint steady_light, denoiser, packed_guides;
#endif
// `photo` is one for a photo, and this for one that a denoiser cleans.
#define PHOTO_CLEANED 2u

#define NO_TEXTURE 0xffffffffu
#define NO_LIGHT 0xffffffffu
#define UNLISTED 0xfffffffeu
#define NO_HIT 0xffffffffu

#define MATERIAL_CUTOUT 1u
#define MATERIAL_BLEND 2u
#define MATERIAL_METAL_ROUGH 4u
// Thin cloth, which light shines through. On a surface and in a facet it stands for all that is thin and passes light, apart from leaves.
#define MATERIAL_CLOTH 8u
#define MATERIAL_GLASS 16u
#define MATERIAL_FOLIAGE 32u
// Set by `load_surface` where a person's skin is bare.
#define MATERIAL_SKIN 64u
#define MATERIAL_HAIR 128u
#define MATERIAL_PERSON 256u
#define MATERIAL_EYE 512u
#define MATERIAL_WALL 1024u
#define MATERIAL_GROUND 2048u
#define MATERIAL_LANTERN 4096u
// Glass that is not a thin pane, and what is in a glass.
#define MATERIAL_SOLID 8192u
#define MATERIAL_TWO_SIDED 16384u
// Wood under gloss paint.
#define MATERIAL_PAINT 32768u
// Hair as ribbons, whose tangents run along the strands.
#define MATERIAL_STRANDS 65536u
#define MATERIAL_SIGN 131072u
// A sign of small lamps. Every eight seconds its pattern runs once across it, in steps.
#define MATERIAL_RUNS 262144u
#define MATERIAL_LAND 524288u
#define MATERIAL_WATER 16777216u
#define MATERIAL_GROWN 33554432u
#define MATERIAL_RELIEF 67108864u
#define MATERIAL_CARVED 134217728u
#define MATERIAL_ROAD 268435456u
#define MATERIAL_CURTAIN 536870912u
// Clothes. With `MATERIAL_PERSON` that is what is not skin.
#define MATERIAL_WORN 1073741824u
// The numbers of `Liquid` in `pkg/scene/scene.blood`.
#define LIQUID_POOL 1u
#define LIQUID_LAKE 2u
#define LIQUID_RIVER 3u
#define LIQUID_SEA 4u
#define LIQUID_DRINK 5u
#define SIGN_STEPS 8.0f
// How wide the beam of a lamp is that shines one way: a number from 1 to 15 in these bits, or 0 for one that shines all around.
#define BEAM_SHIFT 20u
#define MATERIAL_BEAM (15u << BEAM_SHIFT)
// Stone, plaster and cloth. Set for surfaces, from what the material and its textures say.
#define SURFACE_MATTE 0x80000000u
// Set for surfaces that are seen from behind, by the order of the corners of their triangle. A surface may use a bit that means something else for materials,
// since `load_surface` clears it first.
#define SURFACE_BACK 0x40000000u

// Light that arrives on one side of these also leaves from the other.
#define MATERIAL_PASSES (MATERIAL_FOLIAGE | MATERIAL_CLOTH)

#define MASK_SOLID 1u
#define MASK_GLASS 2u
// Triangles with holes as they are, and the solid pieces that stand for them.
#define MASK_HOLES 4u
#define MASK_PROXY 8u
// Paint on other surfaces, for the camera's rays only.
#define MASK_DECAL 16u
// The person whose eyes the camera has, whom only the camera's own rays miss. These are the bits above, moved up by 5.
#define MASK_SELF 32u
#define MASK_SELF_HOLES 128u
// What is in the way of light, with solid pieces for leaves, and with the leaves themselves.
#define MASK_LIGHT (MASK_SOLID | MASK_PROXY | MASK_SELF)
#define MASK_LIGHT_HOLES (MASK_SOLID | MASK_SELF | MASK_HOLES | MASK_SELF_HOLES)

struct Ray { float3 origin; float3 dir; float t_min; float t_max; };
struct Hit { uint instance; uint primitive; float2 bary; float t; };

// What a camera ray meets first. `instance` is NO_HIT for the sky.
// For a reflection behind glass, primary can replace the distance with
// the mirror instance. The first instance stays available to rain, with
// SEEN_WATER where rain has left water behind it.
#define SEEN_WATER 0x80000000u
struct Seen { uint instance, primitive; packed_float2 bary; uint distance_or_mirror; };

// Camera-relative positions for repeated taps of the denoisers. LitPoint
// leaves Seen.instance for the rain. FilterSurface fits in a single Pane.
struct LitPoint { uint instance; packed_float3 p; uint ng; };
// Similarly, reuse_before saves the exact reflectance for every neighbor
// and for shade. instance remains intact for the rain in either mode.
// history first holds the chosen pixel, then whether the filter must start over.
struct PathPoint { uint instance; packed_float3 white; uint history; };
struct FilterSurface { packed_float3 p; float t; packed_float3 n; float narrow; };

// What one frame leaves for the next.
struct State {
    // Sunlight as it arrives at the ground.
    packed_float3 sun;
    float exposure;
    // What the eye takes for white.
    packed_float3 white;
    // The exposure of the last frame, which scales what the light cache was given in it.
    float exposure_before;
    // One over the distance that the lens is focused on.
    float focus;
    // The steepness of the curve from light to picture.
    float contrast;
    // How fast clouds change the sunlight around the camera, as a share in a second.
    float fading;
    // The mean light from the sky without clouds, and from the ground, for clouds.
    packed_float3 above;
    float sunny;
    packed_float3 below;
    // The light of the sources on what the camera looks at, as `SourceLight` has it, over the last moments.
    float lit;
    packed_float3 sources;
};

// What `find_white` finds in one part of the picture: how bright the light of the sources is there, in the colors in which they send it, and how much of the
// picture shows a surface there. Both are shares of the whole picture.
struct SourceLight { packed_float3 light; float lit; };

// A triangle whose cover `passes/cutouts.h` measures.
struct CutoutWork { float u0, v0, u1, v1, u2, v2; uint material; uint pad; };

// The flags of a material that a pixel keeps, one that says that it still shows the light of the last frame, one for matte
// surfaces, and one for those that moved since then. Leaves don't have the last one, since rays between surfaces meet pieces that stand still.
#define PIXEL_FLAGS (MATERIAL_PASSES | MATERIAL_SKIN | MATERIAL_HAIR)
#define PIXEL_HELD 1u
#define PIXEL_MOVED 2u
#define PIXEL_MATTE 4u
// Its own relief keeps the sun away.
#define PIXEL_IN_JOINT 16u
// The same bit says of thin cloth that it is seen from behind.
#define PIXEL_BACK 16u
// Meters.
#define MOVED_LEAST 2e-5f

// The surface behind a pixel, as reuse between pixels and frames needs it.
// Primary splits the eight words at the end of what steady light
// needs in the next frame. Paths keep all eight together for reuse.
// Only scenes with fabric store the ninth word, in a separate array.
struct PointData { packed_float3 p; float t; uint ng; };
struct PixelColor { uint n, diffuse, f0; };
struct PixelData { packed_float3 p; float t; uint ng, n, diffuse, f0; };
struct Pixel {
    packed_float3 p;
    // The distance from the camera, or a negative number for the sky.
    float t;
    // For skin, `ng` is the normal where light enters.
    uint ng, n;
    // The last byte holds the material's flags.
    uint diffuse;
    // The last byte holds the roughness.
    uint f0;
    // What `pack_cloth` makes of a fabric or of thin cloth, or zero.
    uint cloth;
};

// A path that stands for all the paths of a pixel. It leaves the pixel's surface, meets `p` and brings `light` from there.
struct Reservoir {
    // The end of the path's first leg, or its direction when it leaves the scene.
    float3 p;
    uint n;
    uint light;
    // The chance per area to pick `p` as a light, or zero when it is none.
    float light_pdf;
    // Tells copies of the same path from others.
    uint id;
    // PATH_* flags, and the number of paths this one stands for in the upper half.
    uint flags;
    float weight;
    // The light of the pixel as gathered over space and time, after Shi et al. 2026.
    float3 color;
};

// A reservoir in memory. `tag` holds, from the lowest bit, the flags in 5 bits, the number of paths in 6, the id in 10, and
// the logarithm of `light_pdf` in 11.
struct Path { packed_float3 p; uint n; uint light; uint color; float weight; uint tag; };

// Steady light keeps the unoccluded contributions of the strongest lamp and the rest.
struct LampTotals { packed_float3 strongest, others; };

// What a path of one pixel is worth at its partner. `light` is packed.
struct Shift { uint light; float jacobian; };
// The path at this pixel and at each partner. Each displacement fits in two
// signed bytes since the largest pairing table is 254 across.
#define PAIRS 2
struct Sharing { uint light, offsets; Shift to[PAIRS]; };
// What thin cloth leaves of the light between a pixel and the end of its path, as `pack_light` has it, in scenes where some goes straight through: for
// the path of the last frame, for the one that is found now, and for that one at each partner. Until there are partners, `to` first holds what is left
// along a new ray and how much likelier cloth made it, and then what is left from here to the old path and from the old place to the new one.
struct PathLeft { uint before, now; uint to[PAIRS]; };

// What the rays of a frame bring to a cell of the fog.
struct FogSum { uint r, g, b, count; };

// A cell of the light cache.
struct Cell {
    // The number of samples in the lower half, the frames since the last one in the next byte, and in the last byte what
    // `cell_fell` tells.
    uint count;
    // All light but that of lamps which are apart, and the same without what comes straight from the sun.
    packed_float3 light, sunless;
};
// `changed` adds up how much of the light of each sample is not as it was, from 0 to 255.
// Total light and the difference from the light without sun.
struct CellSum { uint r, g, b, dr, dg, db, count, changed; };
// In steady light only, what comes from lamps that are apart by way of other
// surfaces, and how many samples that averages. Below one it is out of date.
struct CellApart { packed_float3 light; float known; };
struct CellApartSum { uint r, g, b; };

// A cell of `core/patches.h`: the light on its surface, over all directions the mean light and three times the mean of light
// and direction, how open it is to short rays, the normal, and how many rays it averages, with the frames since the last one in
// the upper half. `taken` counts all of its rays, and
// `quick` is the luminance of the last few.
// `shown` is how much of `light` the picture has yet, as a share: what a single ray changes comes in over some frames.
struct Patch { packed_float3 light; float around; packed_float3 way; float open; uint n, count, taken; float quick, middle, spread, shown; };
struct PatchSum { uint r, g, b, around, x, y, z, open, count; };
// The light of lamps that are apart needs no history of brightness or sum of directions.
struct PatchSpot { packed_float3 light; float around; packed_float3 way; uint count; };
// Every ray contributes to both sums while a lamp is apart. Keep
// their common count in PatchSum.
struct PatchSpotSum { uint r, g, b, around, open_r, open_g, open_b; };
// Where a cell adds up the spots, the share of their light that arrives, and what comes by
// more than one bounce: see `core/spots.h`. The sample count is shared
// with the result in PatchSpot.
struct PatchApart { packed_float3 p, share, rest; };

// A place that a lamp shines on, as a small lamp itself. `front` is its light along the normal, for white surfaces over pi, and `back` that
// on its other side. `size2` is the square of its radius.
// Several layers of thin cloth on each other are one spot. `inner` is where the lamp shines on the first of them, and `p` lies on the last.
struct Spot { packed_float3 p, inner, n, front, back; float size2; };
// A spot as its lamp alone makes it, and for thin cloth what the light of the other spots adds to that. `area` is over pi. `passes` is what the threads pass
// on, or zero where there is no thin cloth, and `gives_back` what is sent back. `touches` tells how closely cloth lies on its lamp, whose light then goes to and
// fro between the two before all else. `arrives` is the share of the light of the others that is not hidden, by
// color, and `from_others` what they bring to a white surface over pi: that of this frame and of the last one, which take turns.
struct SpotLit {
    Spot s;
    packed_float3 passes;
    float area;
    packed_float3 gives_back;
    float touches;
    packed_float3 arrives;
    float pad_b;
    packed_float3 from_others_a;
    float pad_c;
    packed_float3 from_others_b;
    float pad_d;
};

// So many places on the lamps themselves follow in that table, for the light that they give back.
#define LAMP_PLACES 32u

#define PATH_NONE 0u
#define PATH_EXISTS 1u
// Found by sampling lights, not by following the material.
#define PATH_LIGHT 2u
#define PATH_SKY 4u
// Follows the specular layer, not the base.
#define PATH_SPECULAR 8u
// Only means something at its own pixel.
#define PATH_FIXED 16u

// Pixels that need more work, as lists: how many there are, then what a dispatch over them needs.
#define LIST_EXPLORE 0u
#define LIST_PANES 1u
#define LIST_PATHS 2u
#define LIST_LOOK 3u
// Sharing has room for each pixel twice.
#define LIST_SHARE 4u
#define LIST_GLASS 5u
// Pixels that mirror more than one thing.
#define LIST_REST 6u
struct List { uint count, groups, one, also_one; };

// The pixel of the last frame whose path a pixel takes over, and whether the way is open: to its path from here, and to the
// path from here at its place.
#define PAST_PIXEL 0x1fffffffu
// That rays were sent to find out about both ways, so that `PathLeft.to` holds what cloth leaves on them.
#define PAST_LOOKED 0x20000000u
#define PAST_OPEN_HERE 0x40000000u
#define PAST_OPEN_THERE 0x80000000u

// A first hit whose light is not known yet. `n` is on the side that gets the light, which PENDING_BEHIND says is the far one.
#define PENDING_BEHIND 32u
// The high byte of `white`, which is halved, holds the flags, and that of `sunny` the layer of cloth.
struct Pending { packed_float3 p; uint n; uint white; uint pixel; uint sunny; uint rng; };
// Sunlight at the first point where light enters the skin, and the share of each color reaching the pixel.
struct Entrance { packed_float2 sun; uint weight; };
// What a new path's ray met: PATH_SKY and `p` is the ray's direction, or PATH_EXISTS and `p` is on that triangle, or no flags
// if there was no ray to send. PATH_SPECULAR tells the layer that the direction was picked for.
struct Met { packed_float3 p; uint instance; uint primitive; uint bary; uint flags; uint rng; };
// The light of a pixel's paths over the color of its surface, with the normal and the distance of what the pixel shows.
struct Tint { packed_float3 light; uint n; float t; };
// What is behind a point of the picture: the first thing that is not glass, or nothing when `t` is below zero.
struct Found {
    packed_float3 p;
    float t;
    uint instance;
    // The first pane of glass in front of it, or NO_HIT.
    uint pane;
    uint normal;
    uint pad;
};
#define FOUND_ACROSS 240u

// A bottle or a glass near the camera: the middle of its bottom, half of its width, its height, and for how many frames its
// light has been gathered. Half of the width is zero where there is none. `due` has nothing to do with the rest: the first of
// them hold the numbers of those that have rays in this frame. See `pkg/render/vessels.blood`.
struct Vessel { packed_float3 at; float radius; float height; uint frames; uint due; uint pad; };
#define VESSELS 24

// A spark or an ember: where it is, the way that it came while the shutter was open, how wide it is, from 0 for dark red to 1 for
// white how hot, and how much of its light is left. See `pkg/render/effects.blood`.
struct Spark { packed_float3 at; float wide; packed_float3 way; float heat; float strength; };

// Smoke, a flame or a cloud of dust: see `passes/plumes.h` and `pkg/render/effects.blood`. It begins at `at`, `size` wide, rises by
// `rise` and is carried by `drift` meters a second, and `low` and `high` are the corners of a box around it. `since` is for how
// long it is there, and `ended` since when nothing more comes, below zero while it goes on.
#define PLUME_SMOKE 0u
#define PLUME_FIRE 1u
#define PLUME_DUST 2u
struct Plume { packed_float3 at; float size; packed_float3 color; float thick; packed_float3 drift; float rise; packed_float3 low; float since; packed_float3 high; float ended; uint kind; float seed; float lasts; float strength; uint slot; uint fresh; };
// The light at one height of a plume, and for how many frames it was gathered.
struct PlumeLight { packed_float3 light; float known; };

// A reflection in a pane of glass or in a smooth surface. The tag holds the roughness and
// whether it is of a surface. PANE_SUN is for flat glass, where the ray also shows the sun and the moon. `shade` adds them in
// smooth surfaces, and `sun_in_glass` in curved glass. PANE_COAT is for the varnish on a surface, which `Pixel` holds
// nothing of. PaneHit locates the mirror on its triangle when it can differ from Seen.
#define PANE_SURFACE (1u << 24)
#define PANE_SUN (1u << 25)
#define PANE_COAT (1u << 26)
// The top byte of through holds a fog depth bound and three flags.
// Five bits cover 2^-18 through 8192 m, beyond either fog reach (400 or 3000 m).
#define FOG_FIRST_POWER 109u
#define FOG_POWER_MASK 31u
#define FIRST_LIFT (1u << 29)
#define HAS_PANE (1u << 31)
// In games the image of a mirror that is a bit rough goes through the blur of dull reflections.
#define PANE_BLURS (1u << 30)
// The first image's tag holds its own flags and roughness in the high
// half and those of the second in the low half.
// The first image keeps its weight and tag after the ray is gone.
// The second needs a separate origin only through glass or water.
struct PaneRay { packed_float3 p; uint dir; };
struct PaneWeight { packed_float3 weight; uint tag; };
struct OtherPane { packed_float3 weight; uint dir; uint pixel; };
struct Pane { packed_float3 p; uint dir; packed_float3 weight; uint tag; };
struct PaneHit { uint instance, primitive; packed_float2 bary; };

// The lamp that a mirror image aims at, with its share of the weights of all lamps, and their sum.
struct Aim { uint lamp; float share, all_; };

// What is drawn in front of the finished picture, and what bounds it: see `pkg/interface/list.blood`.
#define SCREEN_BOX 0u
#define SCREEN_LETTER 1u
#define SCREEN_PICTURE 2u
#define SCREEN_CLIP 3u
#define SCREEN_GROUP 4u
#define SCREEN_END 5u
struct ScreenShape { packed_float2 from_, to; float radius, edge; uint kind, clip, color, edge_color, data, across; packed_float2 axis_x, axis_y, offset_; uint fx, blend; };
struct ScreenTile { uint x, y, first, count; };
