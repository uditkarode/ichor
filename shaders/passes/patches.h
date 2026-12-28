// Sends the rays that fill the cells of `core/patches.h`, and averages what they bring.

// Steps of Roberts 2018, "The Unreasonable Effectiveness of Quasirandom Sequences": the rays of one cell spread evenly.
float2 patch_turn(uint key, uint nth) {
    uint a = hash1(key), b = hash1(a);
    return float2(float((a + nth * 3242174889u) >> 8), float((b + nth * 2447445414u) >> 8)) * (1.0f / 16777216.0f);
}

// How much brighter than the mean one ray may be, for a cell with few rays, and by how much more for each that it has. Without a
// limit a cell flashes when one of its first rays meets something bright.
#define PATCH_STRAYS 4.0f
#define PATCH_STRAYS_MORE 0.04f
#define PATCH_DARK 0.01f

// `mean` is that of a larger cell, for one that has few rays of its own.
float patch_limit(FRAME, uint at, float mean) {
    float have = float(F.patches[at].count & 0xffffu);
    if (have > 64.0f) mean = luminance(float3(F.patches[at].light));
    return min((mean * F.state[0].exposure + PATCH_DARK) * max(PATCH_STRAYS, PATCH_STRAYS_MORE * (have + PATCH_SURE)), PATCH_BRIGHTEST);
}
void patch_add(FRAME, uint at, float3 light, float most, float3 dir, float3 ng, float open, float up) {
    float3 c = light * F.state[0].exposure;
    c *= min(most / max(luminance(c), 1e-9f), 1.0f);
    uint3 a = uint3(c * PATCH_UNIT + up);
    atomic_add(F.patch_sums[at].r, a.x);
    atomic_add(F.patch_sums[at].g, a.y);
    atomic_add(F.patch_sums[at].b, a.z);
    // Rays are sent by the cosine, which the mean over all directions has to undo.
    float w = luminance(c) * min(1.0f / max(dot(dir, ng), 1e-3f), 6.0f) * PATCH_WAY_UNIT;
    int3 d = int3(floor(dir * w + up));
    atomic_add(F.patch_sums[at].x, uint(d.x));
    atomic_add(F.patch_sums[at].y, uint(d.y));
    atomic_add(F.patch_sums[at].z, uint(d.z));
    atomic_add(F.patch_sums[at].around, uint(w + up));
    atomic_add(F.patch_sums[at].open, uint(open * 255.0f + 0.5f));
}

// One of four pixels sends a ray. In cells that have plenty, one of sixteen.
#define PATCH_SPREAD 2u
#define PATCH_PLENTY 256.0f

KERNEL(patch_trace) {
    uint rng = random_seed(px, F.frame, 71u);
    uint2 from_ = min(px * PATCH_SPREAD + uint2(random2(rng) * float(PATCH_SPREAD)), uint2(F.size) - 1u);
    Pixel x = F.pixels[pixel_index(F, from_)];
    if (x.t < 0.0f || ((x.diffuse | x.f0) & 0xffffffu) == 0u) return;
    uint flags = pixel_flags(x);
    float3 ng = unpack_direction(x.ng), p = x.p, t, b;
    if ((flags & MATERIAL_PASSES) != 0u && random(rng) < 0.5f) ng = -ng;
    int level = int(floor(patch_level(F, p, (flags & PIXEL_MOVED) != 0u)));
    uint at = patch_claim(F, p, ng, level);
    if (at == NO_HIT) return;
    float have = float(F.patches[at].count & 0xffffu);
    if (random(rng) > clamp(PATCH_PLENTY / max(have, 1.0f), 0.25f, 1.0f)) return;
    uint nth = F.patches[at].taken + atomic_add(F.patch_sums[at].count, 1u);
    basis(ng, t, b);
    float3 dir = to_world(sample_cosine(patch_turn(F.patch_keys[at], nth)), t, b, ng), origin = offset_origin(p, ng), light, from_apart = float3(0.0f);
    float open = 1.0f;
    Hit h;
    if (!trace_bounce(F, origin, dir, h)) light = sky_radiance(F, dir);
    else {
        open = sq(min(h.t / patch_reach(F, p), 1.0f));
        Bounce s = rough_bounce(F, origin + dir * h.t, dir, h);
        pick_side(s, rng);
        float3 all, sunless;
        float2 changed;
        bool known = cache_light_changed(F, s.p, s.ng, 1e6f, rng, all, sunless, from_apart, changed);
        light = known ? sent_back(F, s, dir, sunless, max(all - sunless, float3(0.0f))) : sent_back(F, s, dir, fixed_lamps_on(F, s.p, s.n, s.ng, 3, rng), sun_shadowed(F, s.p, s.n, s.ng, rng));
        if (!known || from_apart.x < 0.0f) from_apart = apart_lamps_on(F, s.p, s.n, s.ng, rng);
        from_apart *= s.white;
    }
    light = finite_or_zero(light);
    from_apart = finite_or_zero(from_apart);
    float up = random(rng);
    // Larger cells stand in for smaller ones that are new.
    float2 mean = float2(0.0f);
    for (int k = 3; k >= 0; k = k == 1 ? 0 : k - 2) {
        uint one = k == 0 ? at : patch_claim(F, p, ng, level + k), other = one + F.patch_count;
        if (one == NO_HIT) continue;
        if (k > 0) atomic_add(F.patch_sums[one].count, 1u);
        F.patches[one].n = pack_direction(ng);
        patch_add(F, one, light, patch_limit(F, one, mean.x), dir, ng, open, up);
        mean.x = luminance(float3(F.patches[one].light));
        if (lamps_apart(F)) {
            atomic_add(F.patch_sums[other].count, 1u);
            F.patches[other].n = pack_direction(ng);
            if (max3(from_apart) > 0.0f) patch_add(F, other, from_apart, patch_limit(F, other, mean.y), dir, ng, open, up);
            mean.y = luminance(float3(F.patches[other].light));
        }
        if (k == 0) break;
    }
}

// So many frames a cell stays without new rays, and after so many its light may be out of date.
#define PATCH_KEPT 900u
#define PATCH_STALE 60u

PatchSum no_patch_sum() {
    PatchSum s;
    s.r = s.g = s.b = s.x = s.y = s.z = s.around = s.open = s.count = 0u;
    return s;
}

// Adds what the rays of a frame brought to what a cell has, which then averages `most` rays.
void patch_average(FRAME, INOUT(Patch) c, INOUT(uint) have, PatchSum s, uint most) {
    float3 fresh = float3(float(s.r), float(s.g), float(s.b)) * (1.0f / (PATCH_UNIT * float(s.count) * max(F.state[0].exposure, 1e-9f)));
    float before = luminance(float3(c.light));
    c.quick = mix(c.quick, luminance(fresh), clamp(float(s.count) / PATCH_QUICK, 1.0f / float(max(have, 1u)), 1.0f));
    // A door opened, or someone stands in the light.
    if (have > uint(PATCH_QUICK) * 4u && abs(c.quick - before) > PATCH_CHANGED * before + 1e-3f / max(F.state[0].exposure, 1e-9f)) have = uint(PATCH_QUICK);
    have = min(have + s.count, max(most, 1u));
    float w = min(float(s.count) / float(have), 1.0f), k = w / (float(s.count) * max(F.state[0].exposure, 1e-9f));
    c.light = float3(c.light) * (1.0f - w) + fresh * w;
    // Three times the mean of light and direction, over the mean of light, is the slope of light over directions.
    c.way = float3(c.way) * (1.0f - w) + float3(float(int(s.x)), float(int(s.y)), float(int(s.z))) * (3.0f * k / PATCH_WAY_UNIT);
    c.around = c.around * (1.0f - w) + float(s.around) * (k / PATCH_WAY_UNIT);
    c.open = c.open * (1.0f - w) + float(s.open) * w / (255.0f * float(s.count));
    c.taken += s.count;
}

KERNEL_LINE(patch_resolve) {
    uint at = px.x, other = at + F.patch_count;
    if (F.patch_keys[at] == 0u) return;
    Patch c = F.patches[at];
    PatchSum s = F.patch_sums[at];
    uint have = c.count & 0xffffu, age = c.count >> 16;
    if (F.relight != 0u) have = 0u;
    if (s.count == 0u) {
        age++;
        if (age > PATCH_KEPT) {
            F.patch_keys[at] = 0u;
            have = age = 0u;
        }
    } else {
        uint most = light_spreads(F) ? PATCH_STIRRED : F.cache_memory < 1024u ? max(F.cache_memory * 2u, PATCH_STIRRED) : PATCH_LONGEST;
        if (age > PATCH_STALE) most = min(most, 64u);
        if (F.state[0].fading > 0.01f) most = min(most, PATCH_STIRRED);
        patch_average(F, c, have, s, most);
        age = 0u;
        F.patch_sums[at] = no_patch_sum();
    }
    c.count = min(have, 0xffffu) | (age << 16);
    F.patches[at] = c;

    // The light of lamps that are apart goes with them, and its memory grows while none moves.
    c = F.patches[other];
    have = c.count;
    if (have == 0u && !lamps_apart(F)) return;
    if (F.relight != 0u || age > PATCH_STALE || F.patch_keys[at] == 0u || !lamps_apart(F) || apart_anew(F)) have = 0u;
    float left = apart_left(F);
    c.light = float3(c.light) * left;
    c.way = float3(c.way) * left;
    c.around *= left;
    c.quick *= left;
    s = F.patch_sums[other];
    if (s.count > 0u) {
        patch_average(F, c, have, s, min(PATCH_STIRRED + F.changes[0].calm * PATCH_CALMS, PATCH_LONGEST));
        F.patch_sums[other] = no_patch_sum();
    }
    c.count = have;
    F.patches[other] = c;
}

KERNEL_LINE(clear_patches) {
    F.patch_keys[px.x] = 0u;
    for (uint i = 0u; i < 2u; i++) {
        uint at = px.x + i * F.patch_count;
        F.patch_sums[at] = no_patch_sum();
        F.patches[at].count = F.patches[at].taken = 0u;
    }
}
