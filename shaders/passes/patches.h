// Sends the rays that fill the cells of `core/patches.h`, and averages what they bring.

// So many rays are plenty for a cell.
#define PATCH_PLENTY 256.0f

// Steps of Roberts 2018, "The Unreasonable Effectiveness of Quasirandom Sequences": the rays of one cell spread evenly.
float2 patch_turn(uint key, uint nth) {
    uint a = hash1(key), b = hash1(a);
    return float2(float((a + nth * 3242174889u) >> 8), float((b + nth * 2447445414u) >> 8)) * (1.0f / 16777216.0f);
}

void patch_add(FRAME, uint at, float3 light, float3 dir, float3 ng, float open, float up) {
    float3 c = light * F.state[0].exposure;
    c *= min(PATCH_BRIGHTEST / max(luminance(c), 1e-9f), 1.0f);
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
    // A cell that knows little yet takes its light to come from all sides.
    Patch s = F.patches[at];
    LitFrom from_ = lit_from(float3(s.way) / max(3.0f * s.around, 1e-9f), ng);
    from_.even_ = mix(1.0f, from_.even_, saturate(float(s.count & 0xffffu) / PATCH_PLENTY));
    atomic_add(F.patch_sums[at].open, uint(open * lit_more(from_, ng, dir) * 255.0f + 0.5f));
}

// How finely the share of the spots' light that arrives is counted, and the most that one ray says of it.
#define ARRIVED_UNIT 256.0f
#define ARRIVED_MOST 16.0f

// The same for the light of lamps that are apart: what comes by more than one bounce, and the share of the spots' light that `arrives`, by color.
void patch_add_apart(FRAME, uint at, float3 rest, bool lit, float3 arrives, float up) {
    float3 c = rest * F.state[0].exposure;
    c *= min(PATCH_BRIGHTEST / max(luminance(c), 1e-9f), 1.0f);
    uint3 a = uint3(c * PATCH_UNIT + up);
    atomic_add(F.patch_spot_sums[at].r, a.x);
    atomic_add(F.patch_spot_sums[at].g, a.y);
    atomic_add(F.patch_spot_sums[at].b, a.z);
    if (!lit) return;
    atomic_add(F.patch_spot_sums[at].around, 1u);
    if (max3(arrives) <= 0.0f) return;
    uint3 o = uint3(min(arrives, float3(ARRIVED_MOST)) * ARRIVED_UNIT + up);
    atomic_add(F.patch_spot_sums[at].open_r, o.x);
    atomic_add(F.patch_spot_sums[at].open_g, o.y);
    atomic_add(F.patch_spot_sums[at].open_b, o.z);
}

// One of four pixels sends a ray. In cells that have plenty, one of sixteen.
#define PATCH_SPREAD 2u
// The share of them that begins at what a mirror shows, where a pixel has one.
#define PATCH_MIRRORED 0.35f

KERNEL(patch_trace) {
    uint rng = random_seed(px, F.frame, 71u);
    uint2 from_ = min(px * PATCH_SPREAD + uint2(random2(rng) * float(PATCH_SPREAD)), uint2(F.size) - 1u);
    Pixel x = primary_pixel(F, pixel_index(F, from_));
    if (x.t < 0.0f || ((x.diffuse | x.f0) & 0xffffffu) == 0u) return;
    uint flags = pixel_flags(x);
    float3 ng = unpack_direction(x.ng), p = x.p, t, b;
    uint face = pixel_face(x);
    if ((flags & MATERIAL_PASSES) != 0u && random(rng) < 0.5f) { ng = -ng; face = face_behind(face); }
    bool moves = (flags & PIXEL_MOVED) != 0u;
    // Some of the rays are for what is seen in mirrors.
    if ((F.through[pixel_index(F, from_)] & HAS_PANE) != 0u && random(rng) < PATCH_MIRRORED) {
        PaneRay w = F.pane_rays[pixel_index(F, from_)];
        Hit m;
        float3 to = unpack_direction(w.dir);
        if (!trace_bounce(F, w.p, to, m)) return;
        p = float3(w.p) + to * m.t;
        Bounce seen = rough_bounce(F, p, to, m);
        ng = seen.ng;
        face = cloth_face(seen.layer);
        moves = m.instance >= F.first_mover;
    }
    int level = int(floor(patch_level(F, p, moves)));
    uint at = patch_claim(F, p, ng, face, level);
    if (at == NO_HIT) return;
    float have = float(F.patches[at].count & 0xffffu);
    if (random(rng) > clamp(PATCH_PLENTY / max(have, 1.0f), 0.25f, 1.0f)) return;
    uint nth = F.patches[at].taken + atomic_add(F.patch_sums[at].count, 1u);
    basis(ng, t, b);
    float3 dir = to_world(sample_cosine(patch_turn(F.patch_keys[at], nth)), t, b, ng), origin = offset_origin(p, ng), light, rest = float3(0.0f);
    float open = 1.0f;
    Hit h;
    if (!trace_bounce(F, origin, dir, h)) light = sky_radiance(F, dir);
    else {
        open = sq(min(h.t / patch_reach(F, p), 1.0f));
        Bounce s = rough_bounce(F, origin + dir * h.t, dir, h);
        bool behind = turns_over(s, rng);
        float3 all, sunless;
        float2 changed;
        bool known = cache_light_changed(F, s.p, s.ng, s.layer, 1e6f, rng, all, sunless, rest, changed);
        if (known) light = sent_back(F, s, dir, sunless, max(all - sunless, float3(0.0f)));
        else {
            float3 sun;
            sunless = explore(F, s.p, s.ng, false, rng, sun);
            light = sent_back(F, s, dir, sunless, sun);
        }
        if (!known || rest.x < 0.0f) rest = spots_on(F, s.p, s.ng, behind, rng);
        else if (behind && lamps_apart(F) && has_spot(F, s.p, s.ng)) rest = float3(0.0f);
        rest = (rest + apart_lamps_on(F, s.p, s.ng, s.ng, true, rng)) * s.white;
        // What a lamp gives back to cloth that lies on it is in the light that comes from it.
        if (face != 0u && s.light != NO_LIGHT && is_apart(F, F.lights[s.light].lamp) && F.lamps[F.lights[s.light].lamp].closed != 0u) rest *= 1.0f - layer_touches(h.t * dot(dir, ng));
    }
    light = finite_or_zero(light);
    rest = finite_or_zero(rest);
    bool apart = lamps_apart(F);
    float3 arrives = float3(0.0f);
    uint spot = NO_HIT;
    if (apart) {
        SpotsAround o = spots_around(F, p, ng, random(rng));
        spot = o.picked;
        if (spot != NO_HIT && counts_as_arrived(spot_arrives(F, p, ng, spot), rng)) arrives = cloth_here(F) != 0u ? o.of_one / max(o.light, float3(1e-20f)) : float3(1.0f);
    }
    float up = random(rng);
    // Larger cells stand in for smaller ones that are new.
    for (int k = 3; k >= 0; k = k == 1 ? 0 : k - 2) {
        uint one = k == 0 ? at : patch_claim(F, p, ng, face, level + k);
        if (one == NO_HIT) continue;
        if (k > 0) atomic_add(F.patch_sums[one].count, 1u);
        // It stays with one normal and one place, so that its light rests on curved surfaces too.
        if ((F.patches[one].count & 0xffffu) == 0u) F.patches[one].n = pack_direction(ng);
        patch_add(F, one, light, dir, ng, open, up);
        if (apart) {
            if (F.patch_spots[one].count == 0u) F.patches_apart[one].p = patch_middle(F, p, ng, level + k);
            patch_add_apart(F, one, rest, spot != NO_HIT, arrives, up);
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
    float now = luminance(fresh), before = have == 0u ? now : luminance(float3(c.light));
    float rays = float(s.count), all = float(have) + rays, least = 1e-3f / max(F.state[0].exposure, 1e-9f);
    c.quick = mix(c.quick, now, clamp(rays / PATCH_QUICK, rays / all, 1.0f));
    c.middle = mix(c.middle, now, clamp(rays / PATCH_MIDDLE, rays / all, 1.0f));
    // How much single rays differ from the mean, squared. Where only a small part of the sky lights a wall, that is a lot.
    c.spread = mix(c.spread, rays * sq(now - before), clamp(rays / (2.0f * PATCH_MIDDLE), rays / all, 1.0f));
    // A door opened, or someone stands in the light.
    float2 off = abs(float2(c.quick, c.middle) - before), noise = PATCH_BEYOND * sqrt(c.spread * 0.5f / float2(PATCH_QUICK, PATCH_MIDDLE));
    if (have > uint(PATCH_QUICK) * 4u && off.x > max(PATCH_CHANGED * before, noise.x) + least) have = uint(PATCH_QUICK);
    else if (have > uint(PATCH_MIDDLE) * 4u && off.y > max(0.5f * PATCH_CHANGED * before, noise.y) + least) have = uint(PATCH_MIDDLE);
    have = min(have + s.count, max(most, 1u));
    float w = min(float(s.count) / float(have), 1.0f), k = w / (float(s.count) * max(F.state[0].exposure, 1e-9f));
    c.light = float3(c.light) * (1.0f - w) + fresh * w;
    // Three times the mean of light and direction, over the mean of light, is the slope of light over directions.
    c.way = float3(c.way) * (1.0f - w) + float3(float(int(s.x)), float(int(s.y)), float(int(s.z))) * (3.0f * k / PATCH_WAY_UNIT);
    c.around = c.around * (1.0f - w) + float(s.around) * (k / PATCH_WAY_UNIT);
    c.open = c.open * (1.0f - w) + float(s.open) * w / (255.0f * float(s.count));
    c.taken += s.count;
}

PatchSpotSum no_spot_sum() {
    PatchSpotSum s;
    s.r = s.g = s.b = s.around = s.open_r = s.open_g = s.open_b = 0u;
    return s;
}

// Adds up the spots at a cell, takes the share of their light that arrives, and adds what comes by more than one bounce.
void resolve_apart(FRAME, uint at, uint age, uint normal, uint count) {
    uint known = F.patch_spots[at].count;
    if (!lamps_apart(F)) {
        if (known != 0u) F.patch_spots[at].count = 0u;
        return;
    }
    if (count == 0u && known == 0u) return;
    PatchApart a = F.patches_apart[at];
    // Another lamp has other spots.
    if (F.relight != 0u || age > PATCH_STALE || F.patch_keys[at] == 0u || apart_anew(F) || F.changes[0].arrived > 0u) known = 0u;
    float3 rest = float3(a.rest) * apart_left(F);
    if (count > 0u) {
        PatchSpotSum s = F.patch_spot_sums[at];
        F.patch_spot_sums[at] = no_spot_sum();
        known = min(known + count, min(PATCH_APART + F.changes[0].calm * PATCH_CALMS, PATCH_LONGEST));
        float w = min(float(count) / float(known), 1.0f);
        rest = rest * (1.0f - w) + float3(float(s.r), float(s.g), float(s.b)) * (w / (PATCH_UNIT * float(count) * max(F.state[0].exposure, 1e-9f)));
        a.share = float3(a.share) * (1.0f - w) + (s.around > 0u ? float3(float(s.open_r), float(s.open_g), float(s.open_b)) / (ARRIVED_UNIT * float(s.around)) : float3(0.0f)) * w;
    }
    a.rest = rest;
    F.patches_apart[at] = a;
    if (known == 0u) {
        F.patch_spots[at].count = 0u;
        return;
    }
    PatchSpot c;
    c.count = known;
    float3 n = unpack_direction(normal), light = float3(0.0f), way = float3(0.0f);
    float around = 0.0f;
    if (max3(float3(a.share)) > 0.0f) {
        for (uint i = 0u; i < F.spot_count; i++) {
            float3 dir;
            float facing;
            float3 e = light_of_spot(spot_at(F, i), a.p, n, dir, facing);
            float w = luminance(e) * min(1.0f / max(facing, 1e-3f), 6.0f);
            light += e;
            way += dir * w;
            around += w;
        }
    }
    // The rest comes from all sides alike.
    float3 comes = light * float3(a.share);
    float even_ = luminance(rest), share = luminance(comes) / max(luminance(light), 1e-20f);
    c.light = comes + rest;
    c.way = (way * share + n * even_) * 3.0f;
    c.around = around * share + 2.0f * even_;
    F.patch_spots[at] = c;
}

float patch_shown(float shown, float bright, uint age, uint have) {
    float ease = age > PATCH_STALE ? 1.0f : clamp(PATCH_SETTLED / float(max(have, 1u)), 1.0f / PATCH_EASES, 1.0f);
    return bright > 0.0f ? mix(shown, bright, ease) / bright : 1.0f;
}

KERNEL_LINE(patch_resolve) {
    uint at = px.x;
    if (F.patch_keys[at] == 0u) return;
    uint count = F.patches[at].count, samples = F.patch_sums[at].count;
    uint have = F.relight == 0u ? count & 0xffffu : 0u, age = count >> 16;
    if (light_was_dimmed(F)) have = min(have, 1u);
    float before = luminance(float3(F.patches[at].light));
    float shown = before * F.patches[at].shown;
    if (samples == 0u) {
        // A patch without new rays changes only its age and the light it shows.
        age++;
        if (age > PATCH_KEPT) {
            F.patch_keys[at] = 0u;
            have = age = 0u;
        }
        F.patches[at].count = have | (age << 16);
        F.patches[at].shown = patch_shown(shown, before, age, have);
    } else {
        Patch c = F.patches[at];
        uint most = light_spreads(F) ? PATCH_STIRRED : F.cache_memory < 1024u ? max(F.cache_memory * 2u, PATCH_STIRRED) : PATCH_LONGEST;
        if (age > PATCH_STALE) most = min(most, 64u);
        if (F.state[0].fading > 0.01f) most = min(most, PATCH_STIRRED);
        // Only a cell with a history can ease from its old brightness. An empty slot may have lit another surface.
        bool first = have == 0u;
        patch_average(F, c, have, F.patch_sums[at], most);
        F.patch_sums[at] = no_patch_sum();
        c.shown = first ? 1.0f : patch_shown(shown, luminance(float3(c.light)), age, have);
        age = 0u;
        c.count = min(have, 0xffffu);
        F.patches[at] = c;
    }
    if (has_apart_tables(F)) resolve_apart(F, at, age, F.patches[at].n, samples);
}

KERNEL_LINE(clear_patches) {
    F.patch_keys[px.x] = 0u;
    F.patch_sums[px.x] = no_patch_sum();
    // Multiplying undefined floats by zero does not necessarily give zero.
    Patch p;
    p.light = p.way = float3(0.0f);
    p.count = p.taken = p.n = 0u;
    p.open = p.around = p.quick = p.middle = p.spread = p.shown = 0.0f;
    F.patches[px.x] = p;
    if (has_apart_tables(F)) {
        F.patch_spot_sums[px.x] = no_spot_sum();
        F.patch_spots[px.x].count = 0u;
        PatchApart a;
        a.p = a.rest = a.share = float3(0.0f);
        F.patches_apart[px.x] = a;
    }
}
