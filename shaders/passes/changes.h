// Meters that a lamp goes at most in a frame.
#define LAMP_LEAP 1.0f

// A lamp whose light mostly goes into thin cloth right around it is apart from the start: few rays from the room would find that small cloth. Some places
// stay free for lamps that change.
#define SHADED_LEAST 0.35f
#define SHADED_MOST 12u

// Puts a box around each part of the thin cloth, and lists those that have moved.
KERNEL_LINE(watch_cloth) {
    ClothPart c = F.cloth_parts[px.x];
    Instance i = F.instances[c.instance];
    float3 low = float3(1e30f), high = float3(-1e30f), low_before = low, high_before = high;
    float moved = 0.0f;
    Hit h;
    h.instance = c.instance;
    h.t = 0.0f;
    for (uint k = 0u; k < c.count; k++) {
        h.primitive = c.first + k;
        uint3 v = triangle_vertices(F, i, h.primitive);
        for (uint n = 0u; n < 3u; n++) {
            h.bary = float2(n == 1u ? 1.0f : 0.0f, n == 2u ? 1.0f : 0.0f);
            float3 p = instance_point(i, float3(F.positions[v[n]])), was = F.relight != 0u ? p : place_of_hit_before(F, h, p);
            low = min(low, p);
            high = max(high, p);
            low_before = min(low_before, was);
            high_before = max(high_before, was);
            moved = max(moved, length(p - was));
        }
    }
    ClothBox b;
    b.low = packed_float3(low);
    b.high = packed_float3(high);
    b.moved = moved;
    b.pad = 0u;
    F.cloth_boxes[px.x] = b;
    if (moved < 1e-5f) return;
    b.low = packed_float3(min(low, low_before));
    b.high = packed_float3(max(high, high_before));
    F.cloth_moving[atomic_add(F.changes[0].cloth_moves, 1u)] = b;
}

uint claim_apart(FRAME, uint lamp, uint most) {
    for (uint i = 0u; i < most; i++) if (atomic_get(F.changes[0].apart_of[i]) == 0u && atomic_claim(F.changes[0].apart_of[i], 0u, lamp + 1u) == 0u) return i + 1u;
    return 0u;
}
uint apart_units(FRAME, float strength) { return uint(min(strength * F.state[0].exposure * APART_UNIT, 1e8f)); }

// Finds out with a few rays how much of a lamp's light ends on thin cloth around it, and how far away that is.
#define SHADE_RAYS 8u
#define SHADE_FARTHEST 1.0f
void find_shade(FRAME, uint lamp, bool anew, INOUT(LampWatch) w) {
    Lamp l = F.lamps[lamp];
    uint rng = random_seed(uint2(lamp, 0u), F.frame, 66u), rays = anew ? 8u * SHADE_RAYS : SHADE_RAYS, hits = 0u;
    float far_ = 0.0f;
    float3 middle = float3(F.lights[l.light].p) + float3(l.middle);
    for (uint i = 0u; i < rays; i++) {
        Light a = F.lights[part_of_lamp(F, l, random(rng))];
        float3 n = normalize(light_normal(a)), p = light_point(a, random2(rng)), t, b;
        // Closed ones shine to the outside, those with a beam to the front, and all others to both sides.
        if (l.closed != 0u ? dot(n, p - middle) < 0.0f : (l.flags & MATERIAL_BEAM) == 0u && random(rng) < 0.5f) n = -n;
        basis(n, t, b);
        Ray r;
        r.origin = offset_origin(p, n);
        r.dir = to_world(sample_cosine(random2(rng)), t, b, n);
        r.t_min = 0.0f;
        r.t_max = SHADE_FARTHEST;
        Hit h;
        if (!trace_first(F, r, h) || !is_thin_cloth(F, h)) continue;
        hits++;
        far_ += h.t;
    }
    w.shaded = mix(anew ? 0.0f : w.shaded, float(hits) / float(rays), anew ? 1.0f : 0.1f);
    if (hits > 0u) w.gap = mix(anew ? 0.0f : w.gap, far_ / float(hits), anew || w.gap == 0.0f ? 1.0f : 0.1f);
    if (w.shaded > SHADED_ENOUGH) atomic_add(F.changes[0].shaded, 1u);
}

// Compares each lamp with what it was in the last frame, and lists the ones that changed. `prepare` empties the list.
KERNEL_LINE(watch_lamps) {
    uint at = px.x;
    if (at >= F.lamps_near) return;
    Lamp l = F.lamps[at];
    Light first = F.lights[l.light];
    LampWatch w = F.lamps_watched[at];
    float3 place = float3(first.p) + float3(l.middle), way = normalize(cross(float3(first.e1), float3(first.e2)));
    float strength = length(place - F.camera_position) < F.lamp_gone ? l.power * luminance(lamp_power(F, l.flags)) : 0.0f;
    LampChange c;
    c.at = place;
    c.strength = strength;
    c.at_before = w.at;
    c.strength_before = w.strength;
    c.radius = l.radius;
    c.lamp = at;
    c.flags = l.flags;
    c.way = way;
    c.way_before = w.way;
    c.apart = 0u;
    bool beam = (l.flags & MATERIAL_BEAM) != 0u;
    float turned = saturate(length(way - float3(w.way)) / LAMP_BEAM), went = length(place - float3(w.at)), swept = 0.0f;
    bool shaded = false;
    if (cloth_here(F) != 0u && strength > 0.0f) {
        swept = swept_by_cloth(F, place, l.radius);
        shaded = has_apart_tables(F) && w.apart == 0u && shaded_by_cloth(F, place, l.radius) > SHADED_LEAST;
        if (swept > 1e-3f && F.relight == 0u) atomic_add(F.changes[0].moving, 1u);
        if (F.steady_light == 0u) find_shade(F, at, F.relight != 0u || w.strength <= 0.0f, w);
    }
    // Over some frames, so that cloth which moves slowly counts too, and cloth that only trembles does not.
    w.swept = F.relight != 0u ? 0.0f : 0.9f * w.swept + swept;
    c.turned = max(beam ? 0.0f : turned, swept);
    bool changes = went > 0.002f || abs(strength - w.strength) > 0.03f * max(strength, w.strength) || turned > 0.03f || w.swept > 0.03f;
    if (F.relight == 0u) {
        if (went > 1e-4f || length(way - float3(w.way)) > 1e-4f) atomic_add(F.changes[0].moving, 1u);
        if (strength > 0.0f && (went > LAMP_LEAP || w.strength < 0.5f * strength)) atomic_add(F.changes[0].arrived, 1u);
    }
    w.at = place;
    w.way = way;
    w.strength = strength;
    // All that is known begins anew together with the lamps.
    if (F.relight != 0u) {
        w.since = F.frame - CHANGE_KNOWN;
        w.apart = 0u;
        uint slot = shaded ? claim_apart(F, at, SHADED_MOST) : 0u;
        if (slot != 0u) {
            w.apart = slot | (F.frame << 8);
            atomic_add(F.changes[0].apart, 1u);
            atomic_add(F.changes[0].apart_now, apart_units(F, strength));
        }
        F.lamps_watched[at] = w;
        return;
    }
    if (changes && F.frame - w.since >= CHANGE_FRAMES) {
        w.at_first = c.at_before;
        w.strength_first = c.strength_before;
        w.way_first = F.lamps_watched[at].way;
        w.since = F.frame;
    }
    if (has_apart_tables(F)) {
        bool was = w.apart != 0u;
        if (!was && (changes || shaded)) {
            uint slot = claim_apart(F, at, changes ? APART_MOST : SHADED_MOST);
            if (slot != 0u) w.apart = slot | (c.strength_before > 0.0f ? APART_LIT : 0u) | (F.frame << 8);
        } else if (was && !changes && strength <= 0.0f && F.frame - w.since >= CHANGE_KNOWN) {
            F.changes[0].apart_of[(w.apart & (APART_LIT - 1u)) - 1u] = 0u;
            w.apart = 0u;
        }
        if (w.apart != 0u) {
            atomic_add(F.changes[0].apart, 1u);
            atomic_add(F.changes[0].apart_now, apart_units(F, strength));
            if (was) atomic_add(F.changes[0].apart_before, apart_units(F, c.strength_before));
            c.apart = was && (w.apart >> 8) != (w.since & 0xffffffu) ? 1u : 2u;
        }
    }
    F.lamps_watched[at] = w;
    if (F.frame - w.since >= CHANGE_KNOWN) return;
    c.age = changes ? 0u : F.frame - w.since;
    c.at_first = w.at_first;
    c.strength_first = w.strength_first;
    c.way_first = w.way_first;
    c.turned_first = max(beam ? 0.0f : saturate(length(way - float3(w.way_first)) / LAMP_BEAM), saturate(w.swept));
    // What a lamp gave before it was apart has to go from the light of the others.
    // The low half counts changes still spreading through the cache,
    // the high half changes to the last frame. At most 2048 lamps.
    bool spreads = c.apart == 0u ? c.age < CHANGE_SPREADS : (w.apart & APART_LIT) != 0u && ((F.frame - (w.apart >> 8)) & 0xffffffu) < CHANGE_SPREADS;
    if (spreads || c.age == 0u) atomic_add(F.changes[0].recent, (spreads ? 1u : 0u) + (c.age == 0u ? 65536u : 0u));
    uint slot = atomic_add(F.changes[0].count, 1u);
    if (slot < CHANGES_MOST) F.changes[0].of[slot] = c;
}
