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

// The light of all of them, and one that is picked by its part of that, or NO_HIT. `of_one` is that one's light over the chance of it: on average it is
// the light of all, and it has the color of what the picked one lies on.
struct SpotsAround { float3 light, of_one; uint picked; };
SpotsAround spots_around(FRAME, float3 p, float3 n, float u) {
    SpotsAround o;
    o.light = o.of_one = float3(0.0f);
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
        if (u < q) { u /= q; o.picked = i; o.of_one = light / bright; } else u = (u - q) / (1.0f - q);
    }
    o.of_one *= total;
    return o;
}
// Whether one of them lies at a place on thin cloth. Then its `back` has all light that comes through there.
bool has_spot(FRAME, float3 p, float3 n) {
    if (cloth_here(F) == 0u) return false;
    for (uint i = 0u; i < F.spot_count; i++) {
        Spot s = spot_at(F, i);
        float3 to = float3(s.p) - p;
        if (max3(float3(s.back)) > 0.0f && dot(to, to) < 2.0f * s.size2 && dot(float3(s.n), n) > 0.3f) return true;
    }
    return false;
}
// How far off its surface a ray to a spot ends. Cloth may lie closely over it.
float spot_off(FRAME) { return cloth_here(F) != 0u ? 0.0005f : 0.004f; }
// What is left at a surface of the light of a spot.
float3 light_arrives(FRAME, float3 p, float3 n, Spot s) {
    float3 from_ = offset_origin(p, n), at = float3(s.p), up = float3(s.n);
    float3 to = (dot(up, from_ - at) > 0.0f ? float3(s.inner) + up * spot_off(F) : at - up * spot_off(F)) - from_;
    float far_ = max(length(to), 1e-6f);
    return lamp_left(F, from_, to / far_, far_, NO_HIT);
}
float3 spot_arrives(FRAME, float3 p, float3 n, uint spot) { return light_arrives(F, p, n, spot_at(F, spot)); }
// Their light with a ray to one of them, as what comes by more than one bounce. `behind` says that it goes on through thin cloth, to the other side of `n`.
float3 spots_on(FRAME, float3 p, float3 n, bool behind, INOUT(uint) rng) {
    if (!lamps_apart(F) || (behind && has_spot(F, p, n))) return float3(0.0f);
    SpotsAround o = spots_around(F, p, n, random(rng));
    // White spots under a red cloth are hidden together, and those on the cloth are red.
    return o.picked != NO_HIT ? (cloth_here(F) != 0u ? o.of_one : o.light) * spot_arrives(F, p, n, o.picked) : float3(0.0f);
}
