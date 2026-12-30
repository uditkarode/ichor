// Which lamps matter where. Space around the camera is divided into cells, and each one keeps the lamps that shine on it the
// most, with how often their light arrived. So the lamps of a street are picked by how near they are, and not by their power
// alone. The grid is that of Boksansky, Jukarainen and Wyman 2021, "Rendering Many Lights with Grid-Based Reservoirs". Cells
// hold whole lamps with their chances in place of samples, so that a pick has a known chance and pixels share no samples.

// Levels of cells, each twice as wide as the one before. The first is this many meters wide.
#define LAMP_CELL 1.0f
#define LAMP_LEVELS 4u
SHARED_CONST int3 LAMP_SIDES = int3(32, 16, 32);
#define LAMP_CELLS (32u * 16u * 32u)
// The least chance of a lamp whose light never arrived, beside that of one whose light always does.
#define LAMP_HIDDEN 0.08f
// The least share by which the strongest lamp is picked in scenes with thin cloth. What comes through that is often less than a cell can count.
#define LAMP_VEILED 0.004f
float seen_or_veiled(FRAME, float seen) { return cloth_here(F) != 0u ? max(seen, LAMP_VEILED) : seen; }

// In the sun lamps hardly count. Paths find them there by chance.
bool lamps_matter(FRAME) { return F.state[0].exposure >= (F.steady_light != 0u ? 0.01f : 0.1f); }

// The end of a ray from `p` to the point `to` further on, on a lamp. The far side of a closed one is seen through its near side. In scenes with thin cloth
// `lamp_left` finds that itself, since cloth may lie closer to the lamp than its middle is known.
float3 near_side(FRAME, float3 p, uint lamp, float3 to) {
    if (F.lamps[lamp].closed == 0u || cloth_here(F) != 0u) return to;
    float3 dir = normalize(to);
    float behind = dot(to + p - float3(F.lamp_spots[lamp].at), dir);
    return behind > 0.0f ? to - dir * (2.0f * behind) : to;
}
// The same for the middle of a lamp, which in a closed one lies behind its own surface: up to the ball around the whole lamp.
float3 near_middle(FRAME, float3 p, uint lamp) {
    LampSpot l = F.lamp_spots[lamp];
    float3 to = float3(l.at) - p;
    if (F.lamps[lamp].closed == 0u || cloth_here(F) != 0u) return to;
    return to * max(1.0f - 1.02f * l.radius / max(length(to), 1e-6f), 0.05f);
}

// Cells of lamps that begin at the ground belong to what is above it.
#define LAMP_ABOVE 0.2f

uint lamp_place(int3 c) { return uint(c.x & 0x7ff) | (uint(c.y & 0x1ff) << 11) | (uint(c.z & 0x7ff) << 20) | 0x80000000u; }
int3 lamp_corner(FRAME, float size) { return int3(floor(F.camera_position / size)) - LAMP_SIDES / 2; }

// The cell of one level that a point is in, or NO_HIT.
uint lamp_cell_of(FRAME, float3 p, float3 u, uint level) {
    float size = LAMP_CELL * float(1u << level);
    int3 c = int3(floor(p / size + u - 0.5f)), corner = lamp_corner(F, size);
    if (any(c < corner) || any(c >= corner + LAMP_SIDES)) return NO_HIT;
    uint at = ((level * 16u + uint(c.y & 15)) * 32u + uint(c.z & 31)) * 32u + uint(c.x & 31);
    return F.lamp_cells[at].place == lamp_place(c) ? at : NO_HIT;
}

// A bit for each nearby lamp that no ray from a cell ever found.
uint hidden_words(FRAME) { return (F.lamps_near + 31u) / 32u; }

// The cell that a point is in, or NO_HIT. `u` moves the point by up to half a cell, which blends neighbors.
uint lamp_cell(FRAME, float3 p, float3 u) {
    if (F.slots_per_cell == 0u) return NO_HIT;
    for (uint level = 0u; level < LAMP_LEVELS; level++) {
        float size = LAMP_CELL * float(1u << level);
        int3 c = int3(floor(p / size + u - 0.5f)), corner = lamp_corner(F, size);
        if (any(c < corner) || any(c >= corner + LAMP_SIDES)) continue;
        uint at = ((level * 16u + uint(c.y & 15)) * 32u + uint(c.z & 31)) * 32u + uint(c.x & 31);
        return F.lamp_cells[at].place == lamp_place(c) ? at : NO_HIT;
    }
    return NO_HIT;
}

struct LampPick {
    // The triangle.
    uint light;
    float chance;
    // What its chance is without the cells.
    float common;
    // The share of its light that arrives, as far as the cell knows. Picks that weigh lamps by it seldom choose one that
    // something is in front of.
    float seen;
    // Where the cell keeps the lamp, or NO_HIT.
    uint slot;
};
// What counts for lamps that a cell does not keep.
#define LAMP_UNKNOWN 0.5f

// Each cell has the same number of slots. Keep the lamp IDs (arrival rate in
// the high byte), cumulative chances and trial counts in separate arrays.
uint lamp_at(FRAME, uint cell, uint slot) { return cell * F.slots_per_cell + slot; }
// With at most 255 nearby lamps, two slots fit in a word. The number
// 255 stands for the end. Pad the final pair within its own cell.
uint lamp_pairs_at(FRAME, uint cell) { return cell * ((F.slots_per_cell + 1u) >> 1); }
uint lamp_entry(FRAME, uint cell, uint slot) {
    if (F.lamps_near > 255u) return F.cell_lamps[lamp_at(F, cell, slot)];
    uint pair = F.cell_lamps[lamp_pairs_at(F, cell) + (slot >> 1)];
    uint entry = pair >> ((slot & 1u) * 16u), lamp = entry & 255u;
    return lamp == 255u ? LAMP_INDEX : lamp | ((entry & 0xff00u) << 16);
}
float lamp_seen(uint entry) { return max(float(entry >> 24) / 255.0f, LAMP_HIDDEN); }
float lamp_rest(FRAME, uint cell) { return cell == NO_HIT ? 1.0f : F.lamp_cells[cell].rest; }

// Where a cell keeps a lamp, or NO_HIT.
uint lamp_slot(FRAME, uint cell, uint lamp) {
    if (lamp >= F.lamps_near) return NO_HIT;
    if (F.lamps_near <= 255u) {
        uint base = lamp_pairs_at(F, cell);
        for (uint i = 0u; i < F.slots_per_cell; i += 2u) {
            uint pair = F.cell_lamps[base + (i >> 1)];
            uint a = pair & 255u, b = (pair >> 16) & 255u;
            if (a == lamp || b == lamp) return a == lamp ? i : i + 1u;
            if (b == 255u) break;
        }
        return NO_HIT;
    }
    for (uint i = 0u; i < F.slots_per_cell; i++) {
        uint at = F.cell_lamps[lamp_at(F, cell, i)] & LAMP_INDEX;
        if (at == lamp) return i;
        if (at == LAMP_INDEX) break;
    }
    return NO_HIT;
}
// The chance that a pick is the lamp in this place.
float slot_chance(FRAME, uint cell, uint slot) {
    // One fewer edge than slots per cell. The last edge is implicit.
    uint at = lamp_at(F, cell, slot) - cell;
    float high = slot + 1u < F.slots_per_cell ? F.cell_upto[at] : 1.0f;
    return high - (slot > 0u ? F.cell_upto[at - 1u] : F.lamp_cells[cell].rest);
}
// The chance that `pick_lamp` picks this triangle.
float lamp_chance(FRAME, uint cell, uint light) {
    float common = F.aliases[light].pdf;
    if (cell == NO_HIT) return common;
    uint slot = lamp_slot(F, cell, F.lights[light].lamp);
    return common * F.lamp_cells[cell].rest + (slot == NO_HIT ? 0.0f : F.lights[light].share * slot_chance(F, cell, slot));
}

// Picks a triangle with two random numbers, the first of which chooses the lamp. Several picks for one point do best when that
// one is from a part of its own for each of them.
LampPick pick_lamp(FRAME, uint cell, float rest, float u, float v) {
    LampPick o;
    o.slot = NO_HIT;
    // Rounding may bring `u` to one, and there is no lamp from there on.
    u = min(u, 0.9999999f);
    if (u < rest) {
        o.light = pick_light(F, v, o.common);
        o.chance = o.common * rest;
        o.seen = LAMP_UNKNOWN;
        if (cell == NO_HIT) return o;
        uint slot = lamp_slot(F, cell, F.lights[o.light].lamp);
        if (slot == NO_HIT) return o;
        o.chance += F.lights[o.light].share * slot_chance(F, cell, slot);
        o.seen = lamp_seen(lamp_entry(F, cell, slot));
        return o;
    }
    uint slot = 0u, base = lamp_at(F, cell, 0u) - cell;
    // The search also finds the two ends of the slot's interval.
    // Keep the larger half on an odd split so every thread takes the
    // same number of steps, even without padding the table.
    float low = rest, high = 1.0f;
    for (uint span = F.slots_per_cell; span > 1u; span -= span / 2u) {
        uint step_ = span / 2u;
        float edge = F.cell_upto[base + slot + step_ - 1u];
        if (u >= edge) { low = edge; slot += step_; } else high = edge;
    }
    uint entry = lamp_entry(F, cell, slot);
    Lamp l = F.lamps[entry & LAMP_INDEX];
    o.light = part_of_lamp(F, l, v);
    o.common = F.aliases[o.light].pdf;
    o.chance = F.lights[o.light].share * (high - low) + o.common * rest;
    o.seen = lamp_seen(entry);
    o.slot = slot;
    return o;
}

// The same among the lamps that are not apart. Cells have the others in front, so `u` goes past those. A cell that is out of date
// may still give one that is apart.
LampPick pick_fixed_lamp(FRAME, uint cell, float u, float v) {
    float gap = cell == NO_HIT ? 0.0f : F.lamp_cells[cell].apart, rests = max(1.0f - gap, 1e-4f);
    u *= rests;
    float rest = lamp_rest(F, cell);
    if (gap > 0.0f && u >= rest) u += gap;
    LampPick o = pick_lamp(F, cell, rest, u, v);
    o.chance /= rests;
    return o;
}

// Whether a ray to a lamp stands for one that arrived, where `left` is the share of the light that it found. Thin cloth in the way lets it by chance.
bool counts_as_arrived(float3 left, INOUT(uint) rng) {
    float most = max3(left);
    return most >= 1.0f || (most > 0.0f && random(rng) < most);
}
// Remembers whether light of a lamp that a cell keeps arrived. Some ten thousand times are enough.
void note_lamp(FRAME, uint cell, uint slot, bool arrived) {
    if (cell == NO_HIT || slot == NO_HIT) return;
    uint at = lamp_at(F, cell, slot);
    if ((F.cell_tried[at] & 0x8000u) != 0u) return;
    uint before = atomic_add(F.cell_tried[at], arrived ? 0x10001u : 1u);
    // A path cell needs a new distribution after its first observation.
    if (before == 0u && F.steady_light == 0u) atomic_take(F.lamp_cells[cell].found, 0u);
}
