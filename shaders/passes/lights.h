// Turns the triangles of glowing materials into lights, with the average of their texture as their color.
KERNEL_LINE(build_lights) {
    uint at = px.x;
    LightRef r = F.light_refs[at];
    Instance i = F.instances[r.instance];
    Material m = F.materials[i.material];
    uint3 v = triangle_vertices(F, i, r.primitive);
    float3 p0 = instance_point(i, float3(F.positions[v.x]));
    float3 e1 = instance_point(i, float3(F.positions[v.y])) - p0, e2 = instance_point(i, float3(F.positions[v.z])) - p0;
    Light l;
    l.p = p0;
    l.e1 = e1;
    l.e2 = e2;
    l.area = 0.5f * length(cross(e1, e2));
    l.lamp = 0u;
    l.share = 0.0f;
    l.flags = m.flags;
    float3 c = m.emissive;
    if (m.emissive_texture != NO_TEXTURE) {
        TriangleUV coords = triangle_uv(F, r.instance, v);
        float2 ua = placed_uv(F, m, PLACED_EMISSIVE, coords.a), size = tex_size(F.textures[m.emissive_texture].t);
        float2 d1 = placed_way(F, m, PLACED_EMISSIVE, coords.b - coords.a), d2 = placed_way(F, m, PLACED_EMISSIVE, coords.c - coords.a);
        float lod = max(0.0f, 0.5f * log2(max(0.5f * abs(d1.x * d2.y - d1.y * d2.x) * size.x * size.y, 1.0f)) - 1.0f);
        float3 sum = float3(0.0f);
        const float2 spots[4] = { float2(1.0f / 3.0f, 1.0f / 3.0f), float2(0.6f, 0.2f), float2(0.2f, 0.6f), float2(0.2f, 0.2f) };
        for (int k = 0; k < 4; k++) sum += tex_repeat(F.textures[m.emissive_texture].t, ua + d1 * spots[k].x + d2 * spots[k].y, lod).rgb;
        c *= sum * 0.25f;
    }
    l.radiance = c;
    F.lights[at] = l;
}

#ifndef RASTER
// Triangles that say enough about the shape of a lamp.
#define SHAPE_TAKES 48u

// Exact for flat lamps, and for round ones after the last step. A closed lamp shows half of its surface at once.
LampShape shape_of_lamp(FRAME, Lamp l, OUT(float3) middle) {
    float3 squares = float3(0.0f), mixed = float3(0.0f);
    middle = float3(0.0f);
    float area = 0.0f;
    uint step_ = (l.parts + SHAPE_TAKES - 1u) / SHAPE_TAKES;
    for (uint i = 0u; i < l.parts; i += max(step_, 1u)) {
        Light a = F.lights[F.lamp_parts[l.first_part + i].light];
        float3 n = normalize(light_normal(a));
        squares += n * n * a.area;
        mixed += float3(n.x * n.y, n.x * n.z, n.y * n.z) * a.area;
        middle += (float3(a.p) + (float3(a.e1) + float3(a.e2)) * (1.0f / 3.0f)) * a.area;
        area += a.area;
    }
    float k = 1.0f / max(area, 1e-20f);
    middle *= k;
    float3 d = squares * k, m = mixed * k;
    // From 0 for a flat lamp to 1 for a round one.
    float round_ = saturate(27.0f * (d.x * (d.y * d.z - m.z * m.z) - m.x * (m.x * d.z - m.z * m.y) + m.y * (m.x * m.z - d.y * m.y)));
    float size = sq(l.closed != 0u ? 0.5f : 1.0f) * mix(1.0f, 0.75f, round_);
    LampShape s;
    s.xx = d.x * size;
    s.yy = d.y * size;
    s.zz = d.z * size;
    s.xy = m.x * size * 2.0f;
    s.xz = m.y * size * 2.0f;
    s.yz = m.z * size * 2.0f;
    return s;
}

// Writes down where each lamp is now and how strong it is.
KERNEL_LINE(place_lamps) {
    Lamp l = F.lamps[px.x];
    LampSpot s;
    s.at = float3(F.lights[l.light].p) + float3(l.middle);
    s.radius = l.radius;
    s.strength = l.power * luminance(lamp_power(F, l.flags));
    s.way = (l.flags & MATERIAL_BEAM) != 0u ? pack_lamp_normal(normalize(light_normal(F.lights[l.light])), l.flags) : 0u;
    if (F.steady_light != 0u) {
        // This middle also turns with the lamp.
        float3 middle;
        F.lamp_shapes[px.x] = shape_of_lamp(F, l, middle);
        s.at = middle;
    } else if (F.reset != 0u) {
        if (px.x == 0u) atomic_add(F.changes[0].revision, 1u);
    } else {
        LampSpot old = F.lamp_spots[px.x];
        if (any(float3(old.at) != float3(s.at)) || old.strength != s.strength || old.way != s.way || old.radius != s.radius)
            atomic_add(F.changes[0].revision, 1u);
    }
    F.lamp_spots[px.x] = s;
}

// Tries whether some point of a cell has light of a lamp, with up to `rays` rays between any points of the two.
bool lamp_reaches(FRAME, float3 corner, float size, uint lamp, uint rays, INOUT(uint) rng) {
    for (uint i = 0u; i < rays; i++) {
        float3 p = corner + float3(random2(rng), random(rng)) * size;
        Light a = F.lights[part_of_lamp(F, F.lamps[lamp], random(rng))];
        float3 to = near_side(F, p, lamp, light_point(a, random2(rng)) - p);
        float far_ = length(to);
        if (max3(lamp_left(F, p, to / max(far_, 1e-6f), far_, lamp)) > 0.0f) return true;
    }
    return false;
}

// About how much light of a lamp comes to a cell around `p`.
float lamp_near(LampSpot l, float3 p, float size) { return l.strength / (dot(float3(l.at) - p, float3(l.at) - p) + sq(0.5f * size + l.radius)); }

// Rays that make it worth to weigh the lamps of a cell again.
#define LAMP_TRIES 48u
// Rays from a new cell to each lamp. `trace_lamps` goes on to try the hidden ones, from the surfaces themselves.
#define LAMP_TESTS 16u

// Finds the lamps that matter to a cell, `push.a` cells further on in the grid. What rays found out stays with a cell for as
// long as it is around the camera, unless `push.b` says to begin anew.
KERNEL_LINE(weigh_lamps) {
    bool steady = F.steady_light != 0u;
    // A relight can switch on lamps that the old cells never listed. Reweigh them
    // together, even if the exposure still belongs to daylight.
    bool reweigh = steady && (F.relight != 0u || F.changes[0].arrived > 0u);
    if (!lamps_matter(F) && push.b == 0u && !reweigh) return;
    uint at = push.a + px.x, level = at / LAMP_CELLS;
    float size = LAMP_CELL * float(1u << level);
    int3 corner = lamp_corner(F, size), way = int3(int(at & 31u), int((at >> 10) & 15u), int((at >> 5) & 31u)) - corner;
    int3 c = corner + (way & (LAMP_SIDES - 1));
    float3 p = (float3(c) + 0.5f) * size;
    bool known = push.b == 0u && F.lamp_cells[at].place == lamp_place(c);
    uint rng = random_seed(px, F.frame, 34u);
    // For paths an untouched cell with the same lamps has exactly the same
    // distribution. Still visit cells with hidden lamps for their random
    // retries, and cells with new observations to update their probabilities.
    uint revision = steady ? 0u : F.changes[0].revision;
    // note_lamp invalidates the revision on the first new observation.
    if (known && revision != 0u && F.lamp_cells[at].found == revision) return;
    if (known && steady && !reweigh) {
        // In turns, only cells that rays found out more about.
        if (((at + F.frame) & 3u) != 0u) return;
        uint tries = 0u;
        for (uint i = 0u; i < F.slots_per_cell; i++) tries += F.cell_tried[lamp_at(F, at, i)] & 0xffffu;
        if (F.lamp_cells[at].found == 0u && tries < (lamps_changed(F) ? 1u : LAMP_TRIES)) return;
    }
    if (!known) {
        // A cell begins with what the larger one around it found out, or with what a few rays find.
        uint around = !steady && level + 1u < LAMP_LEVELS && push.b == 0u ? lamp_cell_of(F, p, float3(0.5f), level + 1u) : NO_HIT;
        for (uint i = 0u; i < hidden_words(F); i++) F.lamps_hidden[at * hidden_words(F) + i] = around == NO_HIT ? 0u : F.lamps_hidden[around * hidden_words(F) + i];
        if (steady) {
            float whole = 0.0f;
            for (uint i = 0u; i < F.lamps_near; i++) whole += lamp_near(F.lamp_spots[i], p, size);
            for (uint i = 0u; i < F.lamps_near; i++) {
                if (lamp_near(F.lamp_spots[i], p, size) < 0.001f * whole) continue;
                if (!lamp_reaches(F, float3(c) * size, size, i, LAMP_TESTS, rng)) F.lamps_hidden[at * hidden_words(F) + i / 32u] |= 1u << (i & 31u);
            }
        }
    }

    uint lamps[LAMPS_KEPT];
    float weights[LAMPS_KEPT];
    uint kept = 0u, least = 0u;
    // `low` is the weight of `least`.
    float others = 0.0f, low = 1e30f;
    for (uint i = 0u; i < F.lamps_near; i++) {
        if ((F.lamps_hidden[at * hidden_words(F) + i / 32u] >> (i & 31u) & 1u) != 0u) {
            revision = 0u;
            bool moved = F.frame - F.lamps_watched[i].since < CHANGE_KNOWN;
            if (!moved && (steady || random(rng) > 0.001f)) {
                if (!steady) others += 0.01f * lamp_near(F.lamp_spots[i], p, size);
                continue;
            }
            F.lamps_hidden[at * hidden_words(F) + i / 32u] &= ~(1u << (i & 31u));
        }
        LampSpot l = F.lamp_spots[i];
        float3 d = float3(l.at) - p;
        float d2 = dot(d, d), w = l.strength / (d2 + sq(0.5f * size + l.radius));
        if (l.way != 0u) {
            // For the point of the cell that is nearest to the middle of the beam.
            uint beam = packed_beam(l.way);
            float off = acos(clamp(-dot(unpack_direction(l.way), d) / sqrt(max(d2, 1e-8f)), -1.0f, 1.0f)) - atan(0.87f * size / sqrt(max(d2, 1e-8f)));
            w *= max(beam_share(beam, cos(max(off, 0.0f))), 0.002f) / min(2.42f * beam_width(beam), 1.0f);
        }
        if (!(w > 0.0f)) continue;
        if (kept < LAMPS_KEPT) {
            lamps[kept] = i;
            weights[kept] = w;
            if (w < low) { least = kept; low = w; }
            kept++;
            continue;
        }
        if (w <= low) { others += w; continue; }
        others += low;
        lamps[least] = i;
        weights[least] = low = w;
        for (uint k = 0u; k < LAMPS_KEPT; k++) if (weights[k] < low) { least = k; low = weights[k]; }
    }

    // A dozen new tries count as much as all that was known of a lamp before.
    float seen[LAMPS_KEPT], open_[LAMPS_KEPT], total = 0.0f;
    for (uint k = 0u; k < kept; k++) {
        seen[k] = 1.0f;
        if (known) {
            // Most lamps keep their slot. Only search if this one changed.
            uint i = (lamp_entry(F, at, k) & LAMP_INDEX) == lamps[k] ? k : lamp_slot(F, at, lamps[k]);
            if (i != NO_HIT) {
                uint slot = lamp_at(F, at, i), tried = F.cell_tried[slot], n = tried & 0xffffu;
                float before = float(lamp_entry(F, at, i) >> 24) / 255.0f;
                seen[k] = n > 0u ? mix(before, float(tried >> 16) / float(n), float(n) / (float(n) + 12.0f)) : before;
                // This pass uses the full mean. The next one uses its rounded
                // byte, even when it gets no new observations.
                if (n > 0u) revision = 0u;
            }
        }
        bool moves = F.lamp_spots[lamps[k]].way != 0u || F.frame - F.lamps_watched[lamps[k]].since < CHANGE_KNOWN;
        if (seen[k] < 0.002f) {
            revision = 0u;
            if (!moves) F.lamps_hidden[at * hidden_words(F) + lamps[k] / 32u] |= 1u << (lamps[k] & 31u);
        }
        open_[k] = weights[k];
        weights[k] *= max(seen[k], LAMP_HIDDEN);
        total += weights[k];
    }
    if (steady) {
        // Pixels go through all of these, so the ones that nobody would miss are left out.
        uint stay = 0u;
        float least_ = 0.002f * total;
        total = 0.0f;
        for (uint k = 0u; k < kept; k++) {
            // By the light without anything in the way, which stays the same.
            if (open_[k] < least_) continue;
            lamps[stay] = lamps[k];
            seen[stay] = seen[k];
            weights[stay] = weights[k];
            total += weights[k];
            stay++;
        }
        kept = stay;
    }
    // The ones that are apart go in front.
    uint front = 0u;
    if (lamps_apart(F)) {
        for (uint k = 0u; k < kept; k++) {
            if (!is_apart(F, lamps[k])) continue;
            uint lamp = lamps[front];
            float weight = weights[front], share = seen[front];
            lamps[front] = lamps[k];
            weights[front] = weights[k];
            seen[front] = seen[k];
            lamps[k] = lamp;
            weights[k] = weight;
            seen[k] = share;
            front++;
        }
    }
    others *= LAMP_UNKNOWN;
    float rest = kept == 0u ? 1.0f : others > 0.0f ? clamp(others / (others + total), 0.05f, 0.5f) : 0.0f, sum = 0.0f, apart = 0.0f;
    uint pair = 0u;
    for (uint k = 0u; k < F.slots_per_cell; k++) {
        if (k < kept) sum += weights[k];
        uint slot = lamp_at(F, at, k);
        uint rate = k < kept ? uint(round(seen[k] * 255.0f)) : 0u;
        if (F.lamps_near <= 255u) {
            uint half_ = k < kept ? lamps[k] | (rate << 8) : 255u;
            if ((k & 1u) == 0u) pair = half_ | (255u << 16);
            else pair = (pair & 65535u) | (half_ << 16);
            if ((k & 1u) != 0u || k + 1u == F.slots_per_cell) F.cell_lamps[lamp_pairs_at(F, at) + (k >> 1)] = pair;
        } else F.cell_lamps[slot] = k < kept ? lamps[k] | (rate << 24) : LAMP_INDEX;
        if (k + 1u < F.slots_per_cell) F.cell_upto[slot - at] = k + 1u < kept ? rest + (1.0f - rest) * (sum / total) : 1.0f;
        F.cell_tried[slot] = 0u;
        if (k + 1u == front) apart = (1.0f - rest) * (sum / total);
    }
    F.lamp_cells[at].apart = apart;
    F.lamp_cells[at].rest = rest;
    F.lamp_cells[at].found = revision;
    F.lamp_cells[at].place = lamp_place(c);
}

#endif
