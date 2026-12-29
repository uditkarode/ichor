// Light that comes by one bounce from lamps that are apart. Such a lamp sends rays in directions that stay the same to it, and what each
// of them meets shines on as a small lamp of its own, a spot. Wherever this light is asked for all spots are added up, so it has no
// noise and goes along with the lamp at once. Rays only tell which share of it arrives. After Keller 1997, "Instant Radiosity".

// Use the same explicit range when sampling and summing spots. Settings.spots
// is always positive, including at low quality.
Spot spot_at(FRAME, uint i) { return F.spots[min(i, F.spot_count - 1u)]; }

// What a spot brings to a white surface over pi if nothing is in the way. `dir` is the way to it, and `facing` how far that looks at it.
float3 light_of_spot(Spot s, float3 p, float3 n, OUT(float3) dir, OUT(float) facing) {
    dir = float3(s.p) - p;
    float d2 = max(dot(dir, dir), 1e-8f);
    dir *= 1.0f / sqrt(d2);
    float leaves = -dot(float3(s.n), dir);
    facing = dot(n, dir);
    if (facing <= 0.0f) return float3(0.0f);
    return (leaves > 0.0f ? float3(s.front) : float3(s.back)) * (abs(leaves) * facing / (d2 + s.size2));
}

// The light of all of them, and one that is picked by its part of that, or NO_HIT.
struct SpotsAround { float3 light; uint picked; };
SpotsAround spots_around(FRAME, float3 p, float3 n, float u) {
    SpotsAround o;
    o.light = float3(0.0f);
    o.picked = NO_HIT;
    float total = 0.0f;
    for (uint i = 0u; i < F.spot_count; i++) {
        float3 dir;
        float facing;
        float3 light = light_of_spot(spot_at(F, i), p, n, dir, facing);
        float bright = luminance(light);
        if (!(bright > 0.0f)) continue;
        o.light += light;
        total += bright;
        float q = bright / total;
        if (u < q) { u /= q; o.picked = i; } else u = (u - q) / (1.0f - q);
    }
    return o;
}
// Whether nothing is between a surface and a spot.
bool spot_arrives(FRAME, float3 p, float3 n, uint spot) {
    Spot s = spot_at(F, spot);
    float3 from_ = offset_origin(p, n), at = float3(s.p), up = float3(s.n);
    float3 to = at + up * (dot(up, from_ - at) > 0.0f ? 0.004f : -0.004f) - from_;
    float far_ = max(length(to), 1e-6f);
    return trace_open(F, from_, to / far_, lamp_reach(far_));
}
// Their light with a ray to one of them.
float3 spots_on(FRAME, float3 p, float3 n, INOUT(uint) rng) {
    if (!lamps_apart(F)) return float3(0.0f);
    SpotsAround o = spots_around(F, p, n, random(rng));
    return o.picked != NO_HIT && spot_arrives(F, p, n, o.picked) ? o.light : float3(0.0f);
}
