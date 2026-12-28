// Leaves and thin cloth: light shines through them. Each leaf has its own shade.

#define DRY_LEAF float3(0.13f, 0.075f, 0.030f)

// The color of a leaf at `p`, which moves with the leaf. `wide` is the meters that the pixel covers.
float3 leaf_color(float3 c, float3 p, float wide) {
    float4 plant = noise4(p * 0.8f), bunch = noise4(p * 5.0f + 7.0f), leaf = noise4(p * 31.0f + 3.0f);
    float near_ = shown(0.03f, wide), light = 0.7f * (plant.x - 0.5f) + 0.9f * (bunch.x - 0.5f) + 1.1f * near_ * (leaf.x - 0.5f);
    float yellow = 0.45f + 0.6f * (plant.y - 0.5f) + 0.6f * (bunch.y - 0.5f) + 0.9f * near_ * (leaf.y - 0.5f);
    c *= exp2(light) * mix(float3(0.78f, 0.96f, 1.20f), float3(1.35f, 1.08f, 0.72f), saturate(yellow));
    // A few are old.
    return mix(c, DRY_LEAF, near_ * 0.8f * smoothstep(0.80f, 0.95f, leaf.z) * smoothstep(0.45f, 0.75f, bunch.z));
}

// What a grown leaf is, in the order of `IS_LEAF` and the others in `pkg/scene/trees.blood`.
#define GROWN_NEEDLE 1u
#define GROWN_BLADE 2u
#define GROWN_DRY 3u
#define GROWN_OAK 4u
#define STRAW float3(0.30f, 0.235f, 0.115f)

// The color of a leaf that the engine grew. The whole part of `uv.x` is a number of the leaf and the rest how far across it a point
// is. The whole part of `uv.y` says what it is, and the rest how far along it, from 0 where it grows to 1 at its tip.
float3 grown_color(float3 c, float2 uv, float3 p, float wide) {
    uint what = uint(max(uv.y, 0.0f));
    float along = fract(uv.y), across = abs(fract(uv.x) * 2.0f - 1.0f);
    float4 own = dice4(hash1(uint(max(uv.x, 0.0f)) + 977u)), patch_ = noise4(p * 1.9f + 31.0f);
    if (what == GROWN_BLADE) {
        // Blades are pale where they come out of the ground, and dry from the tip.
        c *= exp2(0.9f * (own.x - 0.5f) + 0.5f * (patch_.x - 0.5f)) * mix(float3(0.80f, 0.98f, 1.15f), float3(1.30f, 1.06f, 0.75f), own.y);
        c *= mix(0.62f, 1.12f, smoothstep(0.0f, 0.55f, along));
        float dry = max(smoothstep(0.80f, 0.90f, own.z + 0.25f * (patch_.y - 0.5f)), smoothstep(0.55f, 1.0f, along) * smoothstep(0.35f, 0.9f, own.w));
        return mix(c, STRAW * (0.65f + 0.7f * own.x), 0.85f * dry);
    }
    if (what == GROWN_DRY) return mix(float3(0.090f, 0.050f, 0.026f), float3(0.260f, 0.170f, 0.085f), own.x * own.x) * exp2(0.8f * (patch_.x - 0.5f));
    if (what == GROWN_NEEDLE) {
        // The twig shows between the needles near its axis, and the shoots of this year are lighter.
        c *= exp2(0.8f * (own.x - 0.5f) + 0.8f * (patch_.x - 0.5f)) * mix(float3(0.85f, 1.0f, 1.12f), float3(1.18f, 1.04f, 0.85f), own.y);
        c *= mix(float3(1.0f), float3(1.75f, 1.62f, 1.05f), smoothstep(0.45f, 1.0f, along) * smoothstep(0.35f, 0.9f, own.z) * 0.8f);
        float rows = noise4(p * 420.0f).x;
        c *= 1.0f + 0.9f * (rows - 0.5f) * shown(0.003f, wide);
        return mix(float3(0.075f, 0.050f, 0.030f), c, smoothstep(0.0f, 0.22f, across));
    }
    c = leaf_color(c, p, wide) * exp2(0.55f * (own.x - 0.5f));
    float near_ = shown(0.010f, wide);
    if (near_ > 0.0f) {
        // The ribs of the leaf, and the leaf between them, which bulges a little.
        float rib = smoothstep(0.10f, 0.03f, across), s = fract(along * (what == GROWN_OAK ? 5.0f : 7.0f) - across * 0.9f), side = smoothstep(0.10f, 0.02f, min(s, 1.0f - s)) * 0.6f;
        c *= 1.0f + near_ * (0.55f * max(rib, side) - 0.14f + 0.22f * (s - 0.5f));
    }
    return c;
}

// What a leaf lets through of the light behind it, from what it reflects. Green leaves pass about as much as they reflect,
// with less blue in it, so that they glow yellow-green against the sun.
float3 leaf_through(float3 c) { return min(c * float3(1.25f, 1.20f, 1.1f * c.b / max3(c + 1e-4f)), 0.95f - c); }

// The share of its light that thin cloth passes on to its other side.
#define CLOTH_PASSES 0.45f

// What a surface with these flags lets through, from what it reflects.
float3 light_through(float3 diffuse, uint flags) {
    if ((flags & MATERIAL_FOLIAGE) != 0u) return leaf_through(diffuse);
    if ((flags & MATERIAL_CLOTH) != 0u) return diffuse * (CLOTH_PASSES / (1.0f - CLOTH_PASSES));
    return float3(0.0f);
}
