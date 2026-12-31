// Fills the light cache with a few long paths, and averages what they bring over time.

#define CACHE_BOUNCES 3
#define CACHE_SPREAD 8u

KERNEL(cache_trace) {
    uint rng = random_seed(px, F.frame, 21u);
    uint2 at = min(px * CACHE_SPREAD + uint2(random2(rng) * float(CACHE_SPREAD)), uint2(F.size) - 1u);
    Pixel x = primary_pixel(F, pixel_index(F, at));
    if (x.t < 0.0f) return;
    uint layers[CACHE_BOUNCES];
    float3 n = unpack_direction(x.n), t, b, ps[CACHE_BOUNCES], ns[CACHE_BOUNCES], white[CACHE_BOUNCES], sun[CACHE_BOUNCES], sunny[CACHE_BOUNCES], lamps[CACHE_BOUNCES], apart[CACHE_BOUNCES], past_cloth[CACHE_BOUNCES];
    basis(n, t, b);
    float3 dir = to_world(sample_cosine(random2(rng)), t, b, n), ng = unpack_direction(x.ng), origin = offset_origin(x.p, ng), end = float3(0.0f), end_apart = float3(0.0f);
    // Half of the paths from what mirrors begin at what is seen in it.
    if (random(rng) < 0.5f) {
        if ((F.through[pixel_index(F, at)] & HAS_PANE) != 0u) {
            PaneRay w = F.pane_rays[pixel_index(F, at)];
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
        float counts;
        if (!trace_between(F, origin, dir, rng, h, counts)) { end = sky_radiance(F, dir); break; }
        Bounce s = rough_bounce(F, origin + dir * h.t, dir, h);
        if (k > 0) lamps[k - 1] += lamp_touched(F, s, dir, h.t);
        bool behind = turns_over(s, rng);
        s.white *= counts;
        s.diffuse *= counts;
        // Lamps count where they shine on a surface, and here only for what they give back.
        if (k == CACHE_BOUNCES) {
            float3 all, sunless;
            if (cache_light_changed(F, s.p, s.ng, s.layer, 1e6f, rng, all, sunless, end_apart, changed)) {
                end = sent_back(F, s, dir, sunless, max(all - sunless, float3(0.0f)));
                if (behind && lamps_apart(F) && has_spot(F, s.p, s.ng)) end_apart = float3(0.0f);
            } else if (cloth_here(F) != 0u && s.layer != 0u) {
                // Few rays come behind layers of cloth, so what is not known there yet would be missing for long.
                float3 from_sun;
                sunless = explore(F, s.p, s.ng, false, rng, from_sun);
                end = sent_back(F, s, dir, sunless, from_sun);
                end_apart = spots_on(F, s.p, s.ng, behind, rng);
            }
            end_apart = s.white * (max(end_apart, float3(0.0f)) + apart_lamps_on(F, s.p, s.ng, s.ng, true, rng));
            changed *= luminance(s.white);
            break;
        }
        origin = offset_origin(s.p, s.ng);
        ps[k] = s.p;
        ns[k] = s.ng;
        layers[k] = s.layer;
        white[k] = s.white;
        sun[k] = sun_shadowed(F, s.p, s.n, s.ng, rng);
        sunny[k] = sent_back(F, s, dir, float3(0.0f), sun[k]);
        lamps[k] = fixed_lamps_on(F, s.p, s.n, s.ng, 3, true, rng);
        apart[k] = spots_on(F, s.p, s.ng, behind, rng);
        past_cloth[k] = apart_lamps_on(F, s.p, s.n, s.ng, true, rng);
        count = k + 1;
        basis(s.n, t, b);
        dir = to_world(sample_cosine(random2(rng)), t, b, s.n);
        if (dot(dir, s.ng) <= 0.0f) break;
    }
    for (int k = count - 1; k >= 0; k--) {
        float3 sunless = lamps[k] + end, from_apart = apart[k] + end_apart;
        changed = cache_add_changed(F, ps[k], ns[k], layers[k], sunless + sun[k], sunless, from_apart, changed, rng) * luminance(white[k]);
        end = white[k] * sunless + sunny[k];
        end_apart = white[k] * (from_apart + past_cloth[k]);
    }
}

// How many samples the bounced light of lamps that are apart averages, and the share of those that count on in the next turn, while such a lamp
// moves and when none does.
#define APART_SAMPLES 64.0f
#define APART_KEEPS 0.85f
#define APART_KEEPS_CALM 0.97f

// How many samples a cell averages while light that came from a lamp has to leave it.
#define CACHE_STIRRED 24u

void clear_sums(FRAME, uint at) {
    CellSum s;
    s.r = s.g = s.b = s.dr = s.dg = s.db = s.count = s.changed = 0u;
    F.sums[at] = s;
    if (has_apart_tables(F)) {
        CellApartSum a;
        a.r = a.g = a.b = 0u;
        F.sums_apart[at] = a;
    }
}

void resolve_cell_apart(FRAME, uint at, uint key, float count) {
    CellApart c;
    if (F.relight != 0u || !lamps_apart(F) || apart_anew(F)) {
        c.light = float3(0.0f);
        c.known = 0.0f;
    } else {
        c = F.cells_apart[at];
        float left = apart_left(F);
        c.light = float3(c.light) * left;
        c.known *= F.changes[0].calm > 8u ? APART_KEEPS_CALM : APART_KEEPS;
        if (count > 0.0f) {
            CellApartSum s = F.sums_apart[at];
            float all = min(c.known + count, APART_SAMPLES), w = min(count / all, 1.0f);
            c.light = mix(float3(c.light), float3(float(s.r), float(s.g), float(s.b)) * (left / (cell_unit(key) * count * max(F.state[0].exposure_before, 1e-9f))), w);
            c.known = all;
        }
    }
    F.cells_apart[at] = c;
}

// Each cell has its turn every other frame, as long as the exposure does not jump and no lamp changed.
KERNEL_LINE(cache_resolve) {
    uint at = px.x;
    // Sums of two frames only go together while the exposure stays about the same.
    // Always empty the half selected by frame parity. Fog borrows it next.
    float jump = F.state[0].exposure / max(F.state[0].exposure_before, 1e-9f);
    if (F.relight == 0u && !lamps_changed(F) && jump > 0.8f && jump < 1.25f && (at >= F.cache_size / 2u) != ((F.frame & 1u) != 0u)) return;
    uint key = F.cache_keys[at];
    if (key == 0u) return;
    // Only the two count words matter until another ray arrives.
    uint count = F.cells[at].count, parts = F.sums[at].count;
    // What was gathered under another light is wrong now.
    if (F.relight != 0u) { count = parts = 0u; clear_sums(F, at); }
    else if (light_was_dimmed(F)) { parts = 0u; clear_sums(F, at); }
    uint have = count & 0xffffu, age = (count >> 16) & 0xffu;
    float fell = light_spreads(F) ? 0.75f * cell_fell(count) : 0.0f;
    float samples = float(parts) * (1.0f / float(SAMPLE_PARTS));
    uint rng = random_seed(uint2(at, 0u), F.frame, 22u);
    // What a cell holds is worth less when a cloud has moved across the sun since.
    if (F.state[0].fading > 0.01f && have > 4u) {
        have = max(uint(float(have) * exp(-2.0f * F.delta_time * min(F.state[0].fading * 10.0f, 4.0f)) + random(rng)), 4u);
    }
    if (has_apart_tables(F)) resolve_cell_apart(F, at, key, samples);
    if (parts == 0u) {
        age++;
        if (age > 90u) F.cache_keys[at] = have = age = 0u;
        F.cells[at].count = have | (age << 16) | pack_fell(fell);
        return;
    }
    Cell c = F.cells[at];
    CellSum s = F.sums[at];
    float k = 1.0f / (cell_unit(key) * samples * max(F.state[0].exposure_before, 1e-9f));
    float now = saturate(float(s.changed) / (255.0f * samples));
    // What is left of a sample counts by chance.
    have = min(have + parts / SAMPLE_PARTS + (random(rng) * float(SAMPLE_PARTS) < float(parts % SAMPLE_PARTS) ? 1u : 0u), F.steady_light != 0u && light_spreads(F) ? min(F.cache_memory, CACHE_STIRRED) : F.cache_memory);
    float w = max(samples / max(float(have), samples), now);
    // The new light counts for more, and the cell is as if it had fewer samples.
    have = clamp(uint(samples / w + 0.5f), min(have, 4u), have);
    float before = luminance(float3(c.light));
    c.light = mix(float3(c.light), float3(float(s.r), float(s.g), float(s.b)) * k, min(w, 1.0f));
    c.sunless = mix(float3(c.sunless), float3(float(s.r - s.dr), float(s.g - s.dg), float(s.b - s.db)) * k, min(w, 1.0f));
    if (now > 0.02f && light_spreads(F)) fell += log2((before + 1e-9f) / (luminance(float3(c.light)) + 1e-9f));
    clear_sums(F, at);
    c.count = have | pack_fell(fell);
    F.cells[at] = c;
}

KERNEL_LINE(clear_words) {
    if (px.x == 0u) F.changes[0].revision = 1u;
    if (F.light_count > 0u && px.x < LAMP_CELLS * LAMP_LEVELS) F.lamp_cells[px.x].place = 0u;
    F.cache_keys[px.x] = 0u;
    Cell c;
    c.count = 0u;
    c.light = c.sunless = float3(0.0f);
    F.cells[px.x] = c;
    if (has_apart_tables(F)) {
        CellApart a;
        a.light = float3(0.0f);
        a.known = 0.0f;
        F.cells_apart[px.x] = a;
    }
    clear_sums(F, px.x);
}
