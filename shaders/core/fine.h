// The threads of cloth and the pores of skin, which are too small for textures.

// From a place on skin towards the nearest pore, and weaker the farther away that is: after Worley 1996. There is about one
// pore for each unit of `p`.
#define PORES 1100.0f
#define PORE_SLOPE 0.55f
float3 pores(float3 p) {
    float3 cell = floor(p - 0.5f), u = p - cell, near_ = float3(0.0f);
    float best = 4.0f;
    for (uint k = 0u; k < 8u; k++) {
        int3 to = int3(int(k & 1u), int((k >> 1) & 1u), int(k >> 2)), c = int3(cell) + to;
        float3 d = float3(to) + 0.15f + 0.7f * dice4(hash1(uint(c.x) * 73856093u ^ uint(c.y) * 19349663u ^ uint(c.z) * 83492791u)).xyz - u;
        float d2 = dot(d, d);
        if (d2 < best) { best = d2; near_ = d; }
    }
    return near_ * exp(-best * 5.0f);
}

// Kinds of cloth, as tools/people.py writes them.
#define JERSEY 1u
#define TWILL 2u
#define PLAIN 3u
// How many meters a thread or a column of stitches is wide.
float thread_width(uint cloth) { return cloth == JERSEY ? 0.0011f : cloth == TWILL ? 0.0006f : 0.0007f; }
// The height of the surface of cloth from 0 to 1. One unit of `p` is a thread wide.
float thread_height(uint cloth, float2 p) {
    if (cloth == JERSEY) {
        // Each stitch is a V.
        float leg = abs(p.x - floor(p.x) - 0.5f), round_ = 1.0f - sq(4.0f * leg - 1.0f);
        return round_ * (0.45f + 0.55f * (0.5f + 0.5f * cos(TAU * (p.y * 1.2f - 1.4f * leg))));
    }
    // Twill has a thread that passes over two and under one, a step further in each row, which gives slanted ridges.
    if (cloth == TWILL) return (0.65f + 0.35f * abs(sin(PI * p.x))) * (0.5f + 0.5f * cos(TAU / 3.0f * (p.x + p.y)));
    return 0.5f + 0.5f * cos(PI * p.x) * cos(PI * p.y);
}
