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
        Vertex a = F.vertices[v.x], b = F.vertices[v.y], d = F.vertices[v.z];
        float2 ua = float2(a.u, a.v), d1 = float2(b.u, b.v) - ua, d2 = float2(d.u, d.v) - ua, size = tex_size(F.textures[m.emissive_texture].t);
        float lod = max(0.0f, 0.5f * log2(max(0.5f * abs(d1.x * d2.y - d1.y * d2.x) * size.x * size.y, 1.0f)) - 1.0f);
        float3 sum = float3(0.0f);
        const float2 spots[4] = { float2(1.0f / 3.0f, 1.0f / 3.0f), float2(0.6f, 0.2f), float2(0.2f, 0.6f), float2(0.2f, 0.2f) };
        for (int k = 0; k < 4; k++) sum += tex_repeat(F.textures[m.emissive_texture].t, ua + d1 * spots[k].x + d2 * spots[k].y, lod).rgb;
        c *= sum * 0.25f;
    }
    l.radiance = c;
    F.lights[at] = l;
}

// Writes down where each lamp is now and how strong it is.
KERNEL_LINE(place_lamps) {
    Lamp l = F.lamps[px.x];
    LampSpot s;
    s.at = float3(F.lights[l.light].p) + float3(l.middle);
    s.radius = l.radius;
    s.strength = l.power * luminance(lamp_power(F, l.flags));
    s.way = (l.flags & MATERIAL_BEAM) != 0u ? pack_lamp_normal(normalize(light_normal(F.lights[l.light])), l.flags) : 0u;
    F.lamp_spots[px.x] = s;
}

// Finds the lamps that matter to a cell, `push.a` cells further on in the grid. What rays found out stays with a cell for as
// long as it is around the camera, unless `push.b` says to begin anew.
KERNEL_LINE(weigh_lamps) {
    if (!lamps_matter(F) && push.b == 0u) return;
    uint at = push.a + px.x, level = at / LAMP_CELLS;
    float size = LAMP_CELL * float(1u << level);
    int3 corner = lamp_corner(F, size), way = int3(int(at & 31u), int((at >> 10) & 15u), int((at >> 5) & 31u)) - corner;
    int3 c = corner + ((way % LAMP_SIDES) + LAMP_SIDES) % LAMP_SIDES;
    float3 p = (float3(c) + 0.5f) * size;

    uint lamps[LAMPS_KEPT];
    float weights[LAMPS_KEPT];
    uint kept = 0u, least = 0u;
    // `low` is the weight of `least`.
    float others = 0.0f, low = 1e30f;
    for (uint i = 0u; i < F.lamps_near; i++) {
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
    bool known = push.b == 0u && F.lamp_cells[at].place == lamp_place(c);
    float seen[LAMPS_KEPT], total = 0.0f;
    for (uint k = 0u; k < kept; k++) {
        seen[k] = 1.0f;
        if (known) {
            for (uint i = 0u; i < LAMPS_KEPT; i++) {
                uint x = F.lamp_cells[at].lamps[i];
                if ((x & LAMP_INDEX) != lamps[k]) continue;
                uint tried = F.lamp_cells[at].tried[i], n = tried & 0xffffu;
                float before = float(x >> 24) / 255.0f;
                seen[k] = n > 0u ? mix(before, float(tried >> 16) / float(n), float(n) / (float(n) + 12.0f)) : before;
                break;
            }
        }
        weights[k] *= max(seen[k], LAMP_HIDDEN);
        total += weights[k];
    }
    others *= LAMP_UNKNOWN;
    float rest = kept == 0u ? 1.0f : others > 0.0f ? clamp(others / (others + total), 0.05f, 0.5f) : 0.0f, sum = 0.0f;
    for (uint k = 0u; k < LAMPS_KEPT; k++) {
        if (k < kept) sum += weights[k];
        F.lamp_cells[at].lamps[k] = k < kept ? lamps[k] | (uint(round(seen[k] * 255.0f)) << 24) : LAMP_INDEX;
        F.lamp_cells[at].upto[k] = k + 1u < kept ? rest + (1.0f - rest) * (sum / total) : 1.0f;
        F.lamp_cells[at].tried[k] = 0u;
    }
    F.lamp_cells[at].rest = rest;
    F.lamp_cells[at].place = lamp_place(c);
}
