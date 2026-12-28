// Fills the light cache with a few long paths, and averages what they bring over time.

#define CACHE_BOUNCES 3
#define CACHE_SPREAD 8u

KERNEL(cache_trace) {
    uint rng = random_seed(px, F.frame, 21u);
    uint2 at = min(px * CACHE_SPREAD + uint2(random2(rng) * float(CACHE_SPREAD)), uint2(F.size) - 1u);
    Pixel x = F.pixels[pixel_index(F, at)];
    if (x.t < 0.0f) return;
    float3 n = unpack_direction(x.n), t, b, ps[CACHE_BOUNCES], ns[CACHE_BOUNCES], white[CACHE_BOUNCES], sun[CACHE_BOUNCES], sunny[CACHE_BOUNCES], lamps[CACHE_BOUNCES], apart[CACHE_BOUNCES];
    basis(n, t, b);
    float3 dir = to_world(sample_cosine(random2(rng)), t, b, n), ng = unpack_direction(x.ng), origin = offset_origin(x.p, ng), end = float3(0.0f), end_apart = float3(0.0f);
    // Half of the paths from what mirrors begin at what is seen in it.
    if (random(rng) < 0.5f) {
        Pane w = F.panes[pixel_index(F, at)];
        if ((w.tag & 0xffffu) == (F.frame & 0xffffu)) {
            origin = w.p;
            dir = unpack_direction(w.dir);
        } else if (pixel_roughness(x) < 0.3f) {
            float3 to = reflect(normalize(float3(x.p) - F.camera_position), n);
            if (dot(to, ng) > 0.0f) dir = to;
        }
    }
    int count = 0;
    // What lamps that changed no longer bring to where a path is, and what is new there.
    float2 changed = float2(0.0f);
    for (int k = 0; k <= CACHE_BOUNCES; k++) {
        Hit h;
        if (!trace_bounce(F, origin, dir, h)) { end = sky_radiance(F, dir); break; }
        Bounce s = rough_bounce(F, origin + dir * h.t, dir, h);
        pick_side(s, rng);
        // Lamps count where they shine on a surface, and here only for what they give back.
        if (k == CACHE_BOUNCES) {
            float3 all, sunless;
            if (cache_light_changed(F, s.p, s.ng, 1e6f, rng, all, sunless, end_apart, changed)) end = sent_back(F, s, dir, sunless, max(all - sunless, float3(0.0f)));
            end_apart = s.white * max(end_apart, float3(0.0f));
            changed *= luminance(s.white);
            break;
        }
        origin = offset_origin(s.p, s.ng);
        ps[k] = s.p;
        ns[k] = s.ng;
        white[k] = s.white;
        sun[k] = sun_shadowed(F, s.p, s.n, s.ng, rng);
        sunny[k] = sent_back(F, s, dir, float3(0.0f), sun[k]);
        lamps[k] = fixed_lamps_on(F, s.p, s.n, s.ng, 3, rng);
        apart[k] = apart_lamps_on(F, s.p, s.n, s.ng, rng);
        count = k + 1;
        basis(s.n, t, b);
        dir = to_world(sample_cosine(random2(rng)), t, b, s.n);
        if (dot(dir, s.ng) <= 0.0f) break;
    }
    for (int k = count - 1; k >= 0; k--) {
        float3 sunless = lamps[k] + end, from_apart = apart[k] + end_apart;
        changed = cache_add_changed(F, ps[k], ns[k], sunless + sun[k], sunless, from_apart, changed, rng) * luminance(white[k]);
        end = white[k] * sunless + sunny[k];
        end_apart = white[k] * from_apart;
    }
}

// How many samples the light of lamps that are apart averages, and the share of those that count on in the next turn, while such a lamp
// moves and when none does.
#define APART_SAMPLES 64.0f
#define APART_KEEPS 0.85f
#define APART_KEEPS_CALM 0.97f

// How many samples a cell averages while light that came from a lamp has to leave it.
#define CACHE_STIRRED 24u

// Each cell has its turn every other frame, as long as the exposure does not jump and no lamp changed.
KERNEL_LINE(cache_resolve) {
    uint at = px.x;
    // Sums of two frames only go together while the exposure stays about the same.
    float jump = F.state[0].exposure / max(F.state[0].exposure_before, 1e-9f);
    if (F.relight == 0u && !lamps_changed(F) && jump > 0.8f && jump < 1.25f && (at >= F.cache_size / 2u) != ((F.frame & 1u) != 0u)) return;
    Cell c = F.cells[at];
    if (c.key == 0u) return;
    CellSum s = F.sums[at];
    // What was gathered under another light is wrong now.
    if (F.relight != 0u) { c.count = s.count = 0u; F.sums[at].r = F.sums[at].g = F.sums[at].b = F.sums[at].sr = F.sums[at].sg = F.sums[at].sb = F.sums[at].count = F.sums[at].changed = F.sums[at].ar = F.sums[at].ag = F.sums[at].ab = 0u; }
    uint have = c.count & 0xffffu, age = (c.count >> 16) & 0xffu;
    float fell = light_spreads(F) ? 0.75f * cell_fell(c) : 0.0f;
    // What a cell holds is worth less when a cloud has moved across the sun since.
    if (F.state[0].fading > 0.01f && have > 4u) {
        uint rng = random_seed(uint2(at, 0u), F.frame, 22u);
        have = max(uint(float(have) * exp(-2.0f * F.delta_time * min(F.state[0].fading * 10.0f, 4.0f)) + random(rng)), 4u);
    }
    if (F.relight != 0u || !lamps_apart(F) || apart_anew(F)) {
        c.apart = float3(0.0f);
        c.apart_known = 0.0f;
    } else {
        float left = apart_left(F);
        c.apart = float3(c.apart) * left;
        c.apart_known *= F.changes[0].calm > 8u ? APART_KEEPS_CALM : APART_KEEPS;
        if (s.count > 0u) {
            float all = min(c.apart_known + float(s.count), APART_SAMPLES), w = min(float(s.count) / all, 1.0f);
            c.apart = mix(float3(c.apart), float3(float(s.ar), float(s.ag), float(s.ab)) * (left / (CELL_UNIT * float(s.count) * max(F.state[0].exposure_before, 1e-9f))), w);
            c.apart_known = all;
        }
    }
    if (s.count == 0u) {
        age++;
        if (age > 90u) c.key = have = age = 0u;
    } else {
        float k = 1.0f / (CELL_UNIT * float(s.count) * max(F.state[0].exposure_before, 1e-9f));
        float now = saturate(float(s.changed) / (255.0f * float(s.count)));
        have = min(have + s.count, F.steady_light != 0u && light_spreads(F) ? min(F.cache_memory, CACHE_STIRRED) : F.cache_memory);
        float w = max(float(s.count) / float(have), now);
        // The new light counts for more, and the cell is as if it had fewer samples.
        have = clamp(uint(float(s.count) / w + 0.5f), min(have, 4u), have);
        float before = luminance(float3(c.light));
        c.light = mix(float3(c.light), float3(float(s.r), float(s.g), float(s.b)) * k, min(w, 1.0f));
        c.sunless = mix(float3(c.sunless), float3(float(s.sr), float(s.sg), float(s.sb)) * k, min(w, 1.0f));
        if (now > 0.02f && light_spreads(F)) fell += log2((before + 1e-9f) / (luminance(float3(c.light)) + 1e-9f));
        age = 0u;
        s.r = s.g = s.b = s.sr = s.sg = s.sb = s.count = s.changed = s.ar = s.ag = s.ab = 0u;
        F.sums[at] = s;
    }
    c.count = have | (age << 16) | pack_fell(fell);
    F.cells[at] = c;
}

KERNEL_LINE(clear_words) {
    for (uint k = 0u; k < 3u; k++) {
        ((DEVICE_PTR(uint))F.cells)[px.x * 3u + k] = 0u;
        ((DEVICE_PTR(uint))F.sums)[px.x * 3u + k] = 0u;
    }
}
