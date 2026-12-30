// Lamps that were switched, moved or turned a moment ago, and how much of the light at a place that changes. What pixels and
// the cells of the light cache remember of the light is worth less by that share, and all other light keeps its long average.

// For so many frames all cells count a change, so that new light has reached most of them by then.
#define CHANGE_FRAMES 4u
// And for so many frames those that had no new light since. Cells that had none for longer are given up.
#define CHANGE_KNOWN 90u
// Radians that a lamp turns by until it lights other places than before.
#define LAMP_BEAM 0.2f

// For so many frames cells tell each other that their light changed. Without an end, the noise of one cell would keep the others from
// ever averaging again.
#define CHANGE_SPREADS 60u

bool lamps_changed(FRAME) { return F.changes[0].count > 0u; }
bool light_spreads(FRAME) { return (F.changes[0].recent & 65535u) != 0u; }
bool changed_now(FRAME) { return (F.changes[0].recent >> 16) != 0u; }

// Games keep the light of lamps apart that move or that someone switches. The cells of light in the world have a second place for it, with
// a shorter memory, so it can go at once when the lamp goes off, while all other light stays at rest. A lamp is apart from its first
// change on, until it is off for a while.
#define APART_UNIT 1024.0f
// Allocated before the first possible change. See Renderer.needs_apart.
bool has_apart_tables(FRAME) { return F.apart_tables != 0u; }
bool lamps_apart(FRAME) { return F.changes[0].apart > 0u; }
bool is_apart(FRAME, uint lamp) { return lamp < F.lamps_near && F.lamps_watched[lamp].apart != 0u; }
// The share of the light of these lamps that is left since the last frame.
float apart_left(FRAME) {
    float now = float(F.changes[0].apart_now), before = float(F.changes[0].apart_before);
    return before > now ? now / before : 1.0f;
}
// Whether so much of it is new that what the cells had says little.
bool apart_anew(FRAME) { return float(F.changes[0].apart_now) > 1.3f * float(F.changes[0].apart_before); }

// About the light of a lamp on a white surface over pi, if nothing is in the way.
float lamp_around(float3 at, float3 way, float strength, float radius, uint flags, float3 p, float3 n) {
    float3 to = at - p;
    float d2 = dot(to, to) + sq(radius), d = sqrt(d2), light = INV_PI * strength * saturate((dot(to, n) + radius) / d) / d2;
    uint beam = (flags & MATERIAL_BEAM) >> BEAM_SHIFT;
    return light * (beam == 0u ? 0.5f : beam_share(beam, -dot(way, to) / d) / min(2.42f * beam_width(beam), 1.0f));
}

// Cloth that moves by this share of its distance from a lamp has other folds there.
#define CLOTH_FOLDS 0.25f
// Thin cloth closer than this to a lamp counts as its shade.
#define SHADE_REACH 0.5f
// From this share of its light on that ends on thin cloth around it, `LampWatch::shaded` counts.
#define SHADED_ENOUGH 0.02f
// About the share of all directions from a point in which a box is.
float share_of_box(ClothBox b, float3 p) {
    float3 size = float3(b.high) - float3(b.low), d = 0.5f * (float3(b.low) + float3(b.high)) - p;
    float d2 = dot(d, d);
    float3 way = abs(d) / sqrt(max(d2, 1e-9f));
    float area = dot(way, float3(size.y * size.z, size.z * size.x, size.x * size.y));
    return area / max(area + 2.0f * TAU * d2, 1e-9f);
}
float box_distance(ClothBox b, float3 p) { return length(max(max(float3(b.low) - p, p - float3(b.high)), float3(0.0f))); }
// About how much of a lamp's light goes elsewhere than in the last frame because thin cloth near it has moved.
float swept_by_cloth(FRAME, float3 at, float radius) {
    uint count = min(F.changes[0].cloth_moves, F.cloth_part_count);
    float sum = 0.0f;
    for (uint i = 0u; i < count; i++) {
        ClothBox b = F.cloth_moving[i];
        sum += share_of_box(b, at) * saturate(b.moved / (CLOTH_FOLDS * max(box_distance(b, at), max(radius, 0.02f))));
    }
    return saturate(sum);
}
// How much of the light of a lamp goes into thin cloth right around it.
float shaded_by_cloth(FRAME, float3 at, float radius) {
    float sum = 0.0f;
    for (uint i = 0u; i < F.cloth_part_count; i++) {
        ClothBox b = F.cloth_boxes[i];
        if (b.shows != 0u && box_distance(b, at) < radius + SHADE_REACH) sum += share_of_box(b, at);
    }
    return saturate(sum);
}

// The share of a lamp's light that arrives in a cell, as far as that knows.
float share_seen(FRAME, uint cell, uint lamp) {
    if (cell == NO_HIT) return 1.0f;
    for (uint i = 0u; i < F.slots_per_cell; i++) {
        uint x = lamp_entry(F, cell, i);
        if ((x & LAMP_INDEX) == lamp) return clamp(float(x >> 24) / 127.0f, LAMP_HIDDEN, 1.0f);
        if ((x & LAMP_INDEX) == LAMP_INDEX) break;
    }
    return LAMP_UNKNOWN;
}

// The light on a white surface over pi that is gone, and the light that is new: since the last frame when `idle` is below zero, or
// since the changes began, for a cell that had no new light for `idle` frames. Cells keep the light of lamps that are apart elsewhere.
float2 light_changed(FRAME, float3 p, float3 n, int idle) {
    float2 sum = float2(0.0f);
    uint count = min(F.changes[0].count, CHANGES_MOST);
    if (count == 0u || (idle < 0 && !changed_now(F))) return sum;
    uint cell = lamp_cell(F, p, float3(0.5f));
    for (uint i = 0u; i < count; i++) {
        LampChange c = F.changes[0].of[i];
        bool since_first = idle >= 0;
        if (since_first ? c.age >= CHANGE_FRAMES && int(c.age) > idle || c.apart == 1u : c.age > 0u) continue;
        float now = since_first && c.apart != 0u ? 0.0f : lamp_around(c.at, c.way, c.strength, c.radius, c.flags, p, n);
        float was = since_first ? lamp_around(c.at_first, c.way_first, c.strength_first, c.radius, c.flags, p, n) : lamp_around(c.at_before, c.way_before, c.strength_before, c.radius, c.flags, p, n);
        if (now == 0.0f && was == 0.0f) continue;
        float turned = since_first ? c.turned_first : c.turned;
        sum += share_seen(F, cell, c.lamp) * (max(float2(was - now, now - was), float2(0.0f)) + turned * min(was, now));
    }
    return sum;
}

// How much of light is not as it was, from 0 to 1. `before` still has what is gone and `now` already has what is new.
float share_changed_from(float before, float2 changed) { return saturate((changed.x + changed.y) / max(max(before, changed.x) + changed.y, 1e-12f)); }
float share_changed_in(float now, float2 changed) { return saturate((changed.x + changed.y) / max(max(now, max(changed.x, changed.y)), 1e-12f)); }

// Whether light comes from where a lamp was that has changed since the last frame.
bool is_from_changed(FRAME, float3 p) {
    uint count = min(F.changes[0].count, CHANGES_MOST);
    for (uint i = 0u; i < count; i++) {
        LampChange c = F.changes[0].of[i];
        if (c.age > 0u) continue;
        float3 d = float3(c.at_before) - p;
        if (dot(d, d) < sq(c.radius * 1.05f + 0.005f) && (c.strength < 0.9f * c.strength_before || c.turned > 0.3f || distance(float3(c.at), float3(c.at_before)) > c.radius + 0.02f)) return true;
    }
    return false;
}
