// The layout of the scene's buffers. `pkg/render/upload.blood` writes them.

struct Vertex {
    uint normal;
    // The lowest bit of the upper half is the side of the bitangent.
    uint tangent;
    float u, v;
};

struct Instance {
    packed_float3 x, y, z, at;
    uint first_index;
    uint first_vertex;
    uint material;
    // The first of this instance's lights, or NO_LIGHT.
    uint first_light;
};


// Where an instance was in the last frame.
struct Placement { packed_float3 x, y, z, at; };

// What a vertex of a figure is made from: a vertex of its rig, and up to four bones with their weights, a byte each.
struct Bent { uint from_, joints, weights, first_bone; };

// What a vertex that the wind moves is made from: see `ichor.scene.BLOWN_WORDS`.
struct Blown {
    packed_float3 pivot;
    uint from_;
    uint way;
    float swing, pace, begin;
};

struct Material {
    packed_float3 base;
    float cutoff;
    packed_float3 specular;
    float roughness;
    packed_float3 emissive;
    float transmission;
    uint base_texture, specular_texture, normal_texture, emissive_texture;
    uint flags;
    // Which way hair runs: the cosine and sine of twice the angle, and shorter where that is less clear.
    uint strand_texture;
    uint pad0, pad1;
};

struct Light {
    packed_float3 p;
    float area;
    packed_float3 e1;
    uint pad0;
    packed_float3 e2;
    uint pad1;
    packed_float3 radiance;
    uint pad2;
};

struct LightRef { uint instance, primitive; };

// A triangle in short, for light that bounces off it: its material averaged over its area.
struct Facet {
    uint normal;
    // The last byte holds the material's flags.
    uint diffuse;
    // The last byte holds the roughness.
    uint f0;
    uint light;
};

// One slot of the alias table: keep this light with chance `keep`, else take `other`.
struct Alias { float keep; uint other; float pdf; float other_pdf; };

#define NO_TEXTURE 0xffffffffu
#define NO_LIGHT 0xffffffffu
#define NO_HIT 0xffffffffu

#define MATERIAL_CUTOUT 1u
#define MATERIAL_BLEND 2u
#define MATERIAL_METAL_ROUGH 4u
#define MATERIAL_TWO_SIDED 8u
#define MATERIAL_GLASS 16u
#define MATERIAL_FOLIAGE 32u
// Set by `load_surface` where a person's skin is bare.
#define MATERIAL_SKIN 64u
#define MATERIAL_HAIR 128u
#define MATERIAL_PERSON 256u
#define MATERIAL_EYE 512u

// Set in `groups` where rays may pass a triangle.
#define HAS_HOLES 0x80000000u

#define MASK_SOLID 1u
#define MASK_GLASS 2u
// Triangles with holes as they are, and the solid pieces that stand for them.
#define MASK_HOLES 4u
#define MASK_PROXY 8u
// Paint on other surfaces, for the camera's rays only.
#define MASK_DECAL 16u

struct Ray { float3 origin; float3 dir; float t_min; float t_max; };
struct Hit { uint instance; uint primitive; float2 bary; float t; };

// What one frame leaves for the next.
struct State {
    // Sunlight as it arrives at the ground.
    packed_float3 sun;
    float exposure;
    // What the eye takes for white.
    packed_float3 white;
    float pad;
};

// A triangle whose cover `passes/cutouts.h` measures.
struct CutoutWork { float u0, v0, u1, v1, u2, v2; uint material; uint pad; };

// The surface behind a pixel, as reuse between pixels and frames needs it.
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
};

// A path that stands for all the paths of a pixel. It leaves the pixel's surface, meets `p` and brings `light` from there.
struct Reservoir {
    // The end of the path's first leg, or its direction when it leaves the scene.
    packed_float3 p;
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
    packed_float3 color;
    uint pad0, pad1;
};

// What a path of one pixel is worth at its partner.
struct Shift { packed_float3 light; float jacobian; };

// A cell of the light cache.
struct Cell {
    uint key;
    // The number of samples in the lower half and the frames since the last one in the upper half.
    uint count;
    // All light, and all but what comes straight from the sun.
    packed_float3 light, sunless;
};
struct CellSum { uint r, g, b, sr, sg, sb, count, pad; };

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
struct List { uint count, groups, one, also_one; };

// A first hit whose light is not known yet.
struct Pending { packed_float3 p; uint n; uint white; uint flags; float t; uint rng; };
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

// A reflection in a pane of glass.
struct Pane { packed_float3 p; uint dir; packed_float3 weight; uint pad; };
