// Fills the light cache with a few long paths, and averages what they bring over time.

#define CACHE_BOUNCES 3
#define CACHE_SPREAD 8u

KERNEL(cache_trace) {
    uint rng = random_seed(px, F.frame, 21u);
    uint2 at = min(px * CACHE_SPREAD + uint2(random2(rng) * float(CACHE_SPREAD)), uint2(F.size) - 1u);
    Pixel x = F.pixels[pixel_index(F, at)];
    if (x.t < 0.0f) return;
    float3 n = unpack_direction(x.n), t, b, ps[CACHE_BOUNCES], ns[CACHE_BOUNCES], white[CACHE_BOUNCES], sun[CACHE_BOUNCES], sunny[CACHE_BOUNCES], lamps[CACHE_BOUNCES];
    basis(n, t, b);
    float3 dir = to_world(sample_cosine(random2(rng)), t, b, n), ng = unpack_direction(x.ng), origin = offset_origin(x.p, ng), end = float3(0.0f);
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
    for (int k = 0; k <= CACHE_BOUNCES; k++) {
        Hit h;
        if (!trace_bounce(F, origin, dir, h)) { end = sky_radiance(F, dir); break; }
        Bounce s = rough_bounce(F, origin + dir * h.t, dir, h);
        // Lamps count where they shine on a surface.
        if (s.light != NO_LIGHT) break;
        if (k == CACHE_BOUNCES) {
            float3 all, sunless;
            if (cache_light(F, s.p, s.ng, 1e6f, rng, all, sunless)) end = sent_back(F, s, dir, sunless, max(all - sunless, float3(0.0f)));
            break;
        }
        origin = offset_origin(s.p, s.ng);
        ps[k] = s.p;
        ns[k] = s.ng;
        white[k] = s.white;
        sun[k] = float3(0.0f);
        if (F.sun_illuminance.x > 0.0f && dot(s.ng, F.sun_direction) > 0.0f && trace_open(F, origin, sun_sample(F, random2(rng)), 1e6f)) sun[k] = sun_on(F, s.p, s.n);
        sunny[k] = sent_back(F, s, dir, float3(0.0f), sun[k]);
        lamps[k] = lamps_on(F, s.p, s.n, s.ng, 3, rng);
        count = k + 1;
        basis(s.n, t, b);
        dir = to_world(sample_cosine(random2(rng)), t, b, s.n);
        if (dot(dir, s.ng) <= 0.0f) break;
    }
    for (int k = count - 1; k >= 0; k--) {
        float3 sunless = lamps[k] + end;
        cache_add(F, ps[k], ns[k], sunless + sun[k], sunless, rng);
        end = white[k] * sunless + sunny[k];
    }
}

// Each cell has its turn every other frame.
KERNEL_LINE(cache_resolve) {
    uint at = px.x;
    if (F.relight == 0u && (at >= F.cache_size / 2u) != ((F.frame & 1u) != 0u)) return;
    Cell c = F.cells[at];
    if (c.key == 0u) return;
    CellSum s = F.sums[at];
    // What was gathered under another light is wrong now.
    if (F.relight != 0u) { c.count = s.count = 0u; F.sums[at].r = F.sums[at].g = F.sums[at].b = F.sums[at].sr = F.sums[at].sg = F.sums[at].sb = F.sums[at].count = 0u; }
    uint have = c.count & 0xffffu, age = c.count >> 16;
    // What a cell holds is worth less when a cloud has moved across the sun since.
    if (F.state[0].fading > 0.01f && have > 4u) {
        uint rng = random_seed(uint2(at, 0u), F.frame, 22u);
        have = max(uint(float(have) * exp(-2.0f * F.delta_time * min(F.state[0].fading * 10.0f, 4.0f)) + random(rng)), 4u);
    }
    if (s.count == 0u) {
        age++;
        if (age > 90u) c.key = have = age = 0u;
    } else {
        float k = 1.0f / (CELL_UNIT * float(s.count) * max(F.state[0].exposure_before, 1e-9f));
        have = min(have + s.count, F.cache_memory);
        float w = max(float(s.count) / float(have), 0.0f);
        c.light = mix(float3(c.light), float3(float(s.r), float(s.g), float(s.b)) * k, min(w, 1.0f));
        c.sunless = mix(float3(c.sunless), float3(float(s.sr), float(s.sg), float(s.sb)) * k, min(w, 1.0f));
        age = 0u;
        s.r = s.g = s.b = s.sr = s.sg = s.sb = s.count = 0u;
        F.sums[at] = s;
    }
    c.count = have | (age << 16);
    F.cells[at] = c;
}

KERNEL_LINE(clear_words) {
    ((DEVICE_PTR(uint))F.cells)[px.x] = 0u;
    ((DEVICE_PTR(uint))F.sums)[px.x] = 0u;
}
