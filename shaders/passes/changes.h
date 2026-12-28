// Compares each lamp with what it was in the last frame, and lists the ones that changed. `prepare` empties the list.
KERNEL_LINE(watch_lamps) {
    uint at = px.x;
    if (at >= F.lamps_near) return;
    Lamp l = F.lamps[at];
    Light first = F.lights[l.light];
    LampWatch w = F.lamps_watched[at];
    float3 place = float3(first.p) + float3(l.middle), way = normalize(cross(float3(first.e1), float3(first.e2)));
    float strength = l.power * luminance(lamp_power(F, l.flags));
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
    c.pad = 0u;
    bool beam = (l.flags & MATERIAL_BEAM) != 0u;
    float turned = saturate(length(way - float3(w.way)) / LAMP_BEAM);
    c.turned = beam ? 0.0f : turned;
    bool changes = length(place - float3(w.at)) > 0.002f || abs(strength - w.strength) > 0.03f * max(strength, w.strength) || turned > 0.03f;
    if (F.relight == 0u && (length(place - float3(w.at)) > 1e-4f || length(way - float3(w.way)) > 1e-4f)) atomic_add(F.changes[0].moving, 1u);
    w.at = place;
    w.way = way;
    w.strength = strength;
    // All that is known begins anew together with the lamps.
    if (F.relight != 0u) {
        w.since = F.frame - CHANGE_KNOWN;
        F.lamps_watched[at] = w;
        return;
    }
    if (changes && F.frame - w.since >= CHANGE_FRAMES) {
        w.at_first = c.at_before;
        w.strength_first = c.strength_before;
        w.way_first = F.lamps_watched[at].way;
        w.since = F.frame;
    }
    F.lamps_watched[at] = w;
    if (F.frame - w.since >= CHANGE_KNOWN) return;
    c.age = changes ? 0u : F.frame - w.since;
    c.at_first = w.at_first;
    c.strength_first = w.strength_first;
    c.way_first = w.way_first;
    c.turned_first = beam ? 0.0f : saturate(length(way - float3(w.way_first)) / LAMP_BEAM);
    if (c.age < CHANGE_SPREADS) atomic_add(F.changes[0].recent, 1u);
    uint slot = atomic_add(F.changes[0].count, 1u);
    if (slot < CHANGES_MOST) F.changes[0].of[slot] = c;
}
