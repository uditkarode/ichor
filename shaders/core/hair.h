// Hair as thin cylinders. Marschner et al. 2003, "Light Scattering from Human Hair Fibers", found two highlights: a white
// one off the front of a hair, and a colored one that went through it and off its back, each moved along the hair because
// its scales are tilted.
#define HAIR_TILT 0.055f
#define HAIR_WHITE 0.02f
#define HAIR_COLORED 0.08f

float3 hair_tint(float3 base) { return sqrt(max(base, float3(0.0f))); }
// What both highlights give back at normal incidence.
float3 hair_f0(float3 base) { return float3(HAIR_WHITE) + HAIR_COLORED * hair_tint(base); }

// Hair is thinner than a pixel, so where on it the ray lands is left to chance, and so is which highlight it shows.
void comb(FRAME, INOUT(Surface) s, float3 v, INOUT(uint) rng) {
    float2 u = random2(rng), w = random2(rng);
    float spread = sqrt(-2.0f * log(max(w.x, 1e-6f))) * 0.07f, turn = TAU * w.y;
    float3 t, b;
    basis(s.strand, t, b);
    float3 along = normalize(s.strand + (t * cos(turn) + b * sin(turn)) * spread);
    float3 up = v - along * dot(v, along);
    up = dot(up, up) > 1e-6f ? normalize(up) : s.smooth_;
    bool colored = u.y < 0.5f;
    float side = (u.x * 2.0f - 1.0f) * (colored ? 0.45f : 0.85f);
    float3 n = up * sqrt(1.0f - side * side) + cross(along, up) * side;
    s.n = normalize(n + along * (colored ? 1.5f * HAIR_TILT : -HAIR_TILT));
    s.f0 = 2.0f * (colored ? HAIR_COLORED * hair_tint(s.tint) : float3(HAIR_WHITE));
    s.roughness = colored ? 0.36f : 0.28f;
    s.flags |= MATERIAL_HAIR;
}
