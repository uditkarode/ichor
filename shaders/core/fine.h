// The pores and creases of skin, which are too small for textures.

// From a place on skin towards the nearest pore, and weaker the farther away that is: after Worley 1996. There is about one
// pore for each unit of `p`.
#define PORES 1100.0f
#define PORE_SLOPE 0.8f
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

// The slope of the creases between which skin bulges, as small fields of about one unit of `p` each. They are deeper in some places
// than in others.
#define CREASES 430.0f
#define CREASE_SLOPE 0.28f
float3 creases(float3 p) {
    float3 cell = floor(p - 0.5f), u = p - cell, a = float3(0.0f), b = float3(0.0f);
    float first = 8.0f, second = 8.0f;
    for (uint k = 0u; k < 8u; k++) {
        int3 to = int3(int(k & 1u), int((k >> 1) & 1u), int(k >> 2)), c = int3(cell) + to;
        float3 d = float3(to) + 0.1f + 0.8f * dice4(hash1(uint(c.x) * 19349663u ^ uint(c.y) * 83492791u ^ uint(c.z) * 73856093u)).xyz - u;
        float d2 = dot(d, d);
        if (d2 < first) { second = first; b = a; first = d2; a = d; }
        else if (d2 < second) { second = d2; b = d; }
    }
    // From the border between the two nearest fields up to the middle of this one.
    float3 across = b - a;
    float wide = max(length(across), 1e-3f), off = 0.5f * (second - first) / wide;
    return across * (exp(-off * 7.0f) * (0.4f + 1.2f * noise4(p * 0.13f).x) / wide);
}
