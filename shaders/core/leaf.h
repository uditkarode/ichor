// Leaves: each one has its own shade, and light shines through them.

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

// What a leaf lets through of the light behind it, from what it reflects. Green leaves pass about as much as they reflect,
// with less blue in it, so that they glow yellow-green against the sun.
float3 leaf_through(float3 c) { return min(c * float3(1.25f, 1.20f, 1.1f * c.b / max3(c + 1e-4f)), 0.95f - c); }

// Cloth and paper pass less, in the color that they reflect.
#define SHEET_THROUGH 0.25f
float3 shine_through(float3 c, uint flags) { return (flags & MATERIAL_SHEET) != 0u ? c * SHEET_THROUGH : leaf_through(c); }
