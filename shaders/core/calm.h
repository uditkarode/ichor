// The light of what is seen in mirrors, in dull reflections and through glass, for games: without chance, so that such an image has no
// noise of its own and only has to be as blurred as its mirror is rough.

// What a large lamp close by brings to a white surface over pi, from a few points of it that are the same in each frame.
#define NEAR_POINTS 5
float3 near_point(Light a, int i) { return light_point(a, fract(float2(0.5f) + float(i) * float2(0.7548777f, 0.5698403f))); }
float3 near_lamp_on(FRAME, uint lamp, float3 p, float3 n) {
    Lamp l = F.lamps[lamp];
    float3 sum = float3(0.0f);
    for (int i = 0; i < NEAR_POINTS; i++) {
        Light a = F.lights[part_of_lamp(F, l, (float(i) + 0.5f) / float(NEAR_POINTS))];
        LightSample s = light_from(F, a, near_point(a, i) - p, a.share * (l.closed != 0u ? 2.0f : 1.0f));
        if (s.pdf > 0.0f) sum += s.radiance * (saturate(dot(n, s.dir)) * INV_PI / max(s.pdf, 1e-6f));
    }
    sum *= 1.0f / float(NEAR_POINTS);
    // Cloth that lies on a lamp is too close to it for a few points.
    float ball = cloth_here(F) != 0u ? lamp_is_ball(l, F.lamp_shapes[lamp]) : 0.0f;
    if (ball <= 0.0f) return sum;
    LampSpot whole = F.lamp_spots[lamp];
    Light first = F.lights[l.light];
    float3 color = float3(first.radiance) * lamp_power(F, first.flags), to = float3(whole.at) - p;
    float area = first.area / max(first.share, 1e-9f), d = max(length(to), 1e-6f);
    return mix(sum, color * (whole.strength / (area * max(luminance(color), 1e-9f)) * light_of_ball(d / sqrt(area * 0.25f * INV_PI), dot(n, to) / d)), ball);
}

// What lamps bring to a white surface over pi. A ray tells whether the light of the strongest one arrives, and for each of the others
// counts how often it does in this part of the world. On the far side of thin cloth `back` is what that gives back, and elsewhere zero.
float3 calm_lamps_on(FRAME, float3 p, float3 n, float3 ng, float3 back) {
    uint cell = F.light_count == 0u ? NO_HIT : lamp_cell(F, p + ng * LAMP_ABOVE, float3(0.5f));
    if (cell == NO_HIT) return float3(0.0f);
    float3 all = float3(0.0f), top_light = float3(0.0f);
    float most = 0.0f, total = 0.0f, top_seen = 0.0f;
    uint top = NO_HIT;
    for (uint i = 0u; i < F.slots_per_cell; i++) {
        uint kept = lamp_entry(F, cell, i), lamp = kept & LAMP_INDEX;
        if (lamp == LAMP_INDEX) break;
        float seen = float(kept >> 24) / 255.0f;
        LampSpot l = F.lamp_spots[lamp];
        float3 to = float3(l.at) - p;
        float d2 = max(dot(to, to), 1e-6f), r2 = sq(l.radius);
        to *= 1.0f / sqrt(d2);
        // Some of a large lamp is above the horizon when its middle is not.
        float facing = max(dot(to, n), 0.0f) + 0.02f * r2 / (d2 + r2), much = l.strength * lamp_shows_of(F.lamp_shapes[lamp], to) / (d2 + r2) * facing * INV_PI;
        if (l.way != 0u) {
            uint beam = packed_beam(l.way);
            much *= beam_share(beam, -dot(unpack_direction(l.way), to)) / min(2.42f * beam_width(beam), 1.0f);
        }
        float counts = much * seen_or_veiled(F, seen);
        if (!(counts > 0.002f * total)) continue;
        total += counts;
        Light a = F.lights[F.lamps[lamp].light];
        float3 color = float3(a.radiance) * lamp_power(F, a.flags);
        if (r2 > NEAR_LAMP * d2 && counts > 0.1f * total) color = near_lamp_on(F, lamp, p, n);
        else color *= much / max(luminance(color), 1e-9f);
        if (counts > most) {
            all += top_light * top_seen;
            most = counts;
            top = lamp;
            top_light = color;
            top_seen = seen;
        } else all += color * seen;
    }
    if (top == NO_HIT || !shows(F, top_light)) return all;
    float3 from_ = offset_origin(p, ng), to = near_middle(F, from_, top);
    float far_ = max(length(to), 1e-6f);
    bool behind = max3(back) > 0.0f && F.lamps_watched[top].apart != 0u;
    return all + top_light * (behind ? lamp_left_behind(F, from_, to / far_, far_, top, back) : lamp_left(F, from_, to / far_, far_, top));
}

// What the light cache has at a place, blended between the four cells around it.
float3 calm_cache_on(FRAME, float3 p, float3 n, uint layer) {
    float3 t, b, all = float3(0.0f);
    basis(n, t, b);
    float size = cell_size(cell_level(F, p, 0.5f)), weight = 0.0f;
    for (int i = 0; i < 4; i++) {
        uint at = cache_find(F, cell_place(F, p + (t * ((i & 1) != 0 ? 0.35f : -0.35f) + b * ((i >> 1) != 0 ? 0.35f : -0.35f)) * size, n, layer, float3(0.5f)));
        if (at == NO_HIT || (F.cells[at].count & 0xffffu) < 4u) continue;
        all += float3(F.cells[at].sunless) + (lamps_apart(F) ? float3(F.cells_apart[at].light) : float3(0.0f));
        weight += 1.0f;
    }
    return all / max(weight, 1.0f);
}

float3 calm_sun_on(FRAME, float3 p, float3 n, float3 ng) {
    if (dot(ng, F.sun_direction) <= 0.0f) return float3(0.0f);
    float3 light = sun_on(F, p, n);
    return shows(F, light) ? light * light_left(F, offset_origin(p, ng), F.sun_direction, 1e6f) : float3(0.0f);
}

// Cells that are as sure as this need no help from the light cache.
#define CALM_SURE 0.3f
float3 calm_side(FRAME, Bounce s, float3 dir, Bounced b, float3 back) {
    float sure = saturate(b.known / CALM_SURE);
    float3 sunless = float3(0.0f);
    if (sure > 0.0f) sunless = (b.light + calm_lamps_on(F, s.p, s.n, s.ng, back)) * sure;
    if (sure < 1.0f) sunless += calm_cache_on(F, s.p, s.ng, s.layer) * (1.0f - sure);
    return sent_back(F, s, dir, sunless, calm_sun_on(F, s.p, s.n, s.ng));
}
float3 calm_light(FRAME, Bounce s, float3 dir, bool moves) {
    float3 light = s.glow + calm_side(F, s, dir, bounced_at(F, s.p, s.ng, cloth_face(s.layer), s.n, s.n, 1.0f, moves), float3(0.0f)), back = cloth_here(F) != 0u ? s.diffuse : float3(0.0f);
    if (!is_thin(s)) return light;
    turn_over(s);
    return light + calm_side(F, s, dir, bounced_at(F, s.p, s.ng, cloth_face(s.layer), s.n, s.n, 1.0f, moves), back);
}
// The same with some chance, for reflections that are the mean of many rays.
float3 dull_light(FRAME, Bounce s, float3 dir, bool moves, INOUT(uint) rng) {
    float3 front = s.ng, back = cloth_here(F) != 0u ? s.diffuse : float3(0.0f);
    pick_side(s, rng);
    float3 u = float3(random2(rng), random(rng));
    return s.glow + calm_side(F, s, dir, bounced_by_chance(F, s.p, s.ng, cloth_face(s.layer), s.n, moves, u, random(rng)), dot(front, s.ng) < 0.0f ? back : float3(0.0f));
}

// What shows between the threads of thin cloth. `r` met a layer at `t` that lets the share `left` pass, and goes on behind it.
float3 seen_through_cloth(FRAME, Ray r, float t, float3 left, INOUT(uint) rng) {
    Hit h;
    r.t_max = 1e6f;
    for (int i = 0; i < LAYERS_MOST && max3(left) > LAYERS_LEAST; i++) {
        r.t_min = behind_layer(t);
        if (!trace_solid(F, r, MASK_SOLID, h)) return left * min(sky_seen(F, r.dir), float3(brightest(F) * 4.0f));
        t = h.t;
        float3 through = straight_through(F, h, r.dir);
        if (max3(through) <= 0.0f) {
            Bounce s = sharp_bounce(F, r.dir, h, F.pixel_angle);
            return left * (F.steady_light != 0u ? calm_light(F, s, r.dir, h.instance >= F.first_mover) : light_in_mirror(F, s, r.dir, h.t, rng));
        }
        left *= through;
    }
    return float3(0.0f);
}
