// Meters that a lamp goes at most in a frame.
#define LAMP_LEAP 1.0f

uint claim_apart(FRAME, uint lamp) {
    for (uint i = 0u; i < APART_MOST; i++) if (atomic_get(F.changes[0].apart_of[i]) == 0u && atomic_claim(F.changes[0].apart_of[i], 0u, lamp + 1u) == 0u) return i + 1u;
    return 0u;
}
uint apart_units(FRAME, float strength) { return uint(min(strength * F.state[0].exposure * APART_UNIT, 1e8f)); }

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
    float turned = saturate(length(way - float3(w.way)) / LAMP_BEAM), went = length(place - float3(w.at));
    c.turned = beam ? 0.0f : turned;
    bool changes = went > 0.002f || abs(strength - w.strength) > 0.03f * max(strength, w.strength) || turned > 0.03f;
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
        if (!was && changes) {
            uint slot = claim_apart(F, at);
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
    c.turned_first = beam ? 0.0f : saturate(length(way - float3(w.way_first)) / LAMP_BEAM);
    // What a lamp gave before it was apart has to go from the light of the others.
    // The low half counts changes still spreading through the cache,
    // the high half changes to the last frame. At most 2048 lamps.
    bool spreads = c.apart == 0u ? c.age < CHANGE_SPREADS : (w.apart & APART_LIT) != 0u && ((F.frame - (w.apart >> 8)) & 0xffffffu) < CHANGE_SPREADS;
    if (spreads || c.age == 0u) atomic_add(F.changes[0].recent, (spreads ? 1u : 0u) + (c.age == 0u ? 65536u : 0u));
    uint slot = atomic_add(F.changes[0].count, 1u);
    if (slot < CHANGES_MOST) F.changes[0].of[slot] = c;
}
