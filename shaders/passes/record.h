// Writes down what a denoiser gets and what it should make of it, to train one with.

// Words for each traced pixel, as in `pkg/render/denoiser.blood`.
#define NOTE_WORDS 16u

KERNEL(note_input) {
    uint at = pixel_index(F, px), to = at * NOTE_WORDS;
    Pixel x = primary_pixel(F, at);
    float4 base = tex_read(F.base, px), fog = overlay_at(F, px);
    float4 light = float4(0.0f), sun = float4(0.0f);
    // In steady light the old path held just the strongest lamp in p, with a zero tag.
    Path way;
    if (F.steady_light != 0u) {
        way.p = F.lamp_totals[at].strongest;
        way.tag = 0u;
    } else {
        way = F.paths[at];
        light = tex_read(F.light_new, px);
        sun = tex_read(F.sun_new, px);
    }
    float3 d = (way.tag & PATH_SKY) != 0u ? float3(way.p) : normalize(float3(way.p) - float3(x.p) + 1e-6f);
    Past past = find_past(F, px, x);
    F.notes[to] = pack_half2(light.xy);
    F.notes[to + 1u] = pack_half2(light.zw);
    F.notes[to + 2u] = pack_half2(sun.xy);
    F.notes[to + 3u] = pack_half2(float2(sun.z, tex_read(F.specular_distance, px).x));
    F.notes[to + 4u] = pack_half2(base.xy);
    F.notes[to + 5u] = pack_half2(float2(base.z, pixel_roughness(x)));
    F.notes[to + 6u] = pack_half2(fog.xy);
    F.notes[to + 7u] = pack_half2(fog.zw);
    F.notes[to + 8u] = pack_color(tex_read(F.diffuse, px).rgb, 0.0f);
    F.notes[to + 9u] = pack_color(tex_read(F.specular, px).rgb, 0.0f);
    F.notes[to + 10u] = pack_direction(tex_read(F.normal, px).xyz);
    F.notes[to + 11u] = asuint(tex_read(F.depth, px).x);
    F.notes[to + 12u] = pack_half2(tex_read(F.motion, px).xy * F.size);
    F.notes[to + 13u] = pack_half2(past.at - float2(px));
    F.notes[to + 14u] = pack_direction(d);
    F.notes[to + 15u] = past.open | (way.tag & 31u) << 4;
}

// Nine bits for each color, and one exponent.
uint pack_exact(float3 c) {
    c = clamp(c, float3(0.0f), float3(65000.0f));
    int e = clamp(int(floor(log2(max(max3(c), 1e-9f)))) + 16, 0, 31);
    uint3 v = min(uint3(c * exp2(float(24 - e)) + 0.5f), uint3(511u));
    return v.x | (v.y << 9) | (v.z << 18) | (uint(e) << 27);
}

KERNEL(note_exact) {
    float4 c = tex_read(F.accumulated, px);
    F.notes[px.y * uint(F.size_out.x) + px.x] = pack_exact(c.rgb / max(c.a, 1.0f));
}

// The picture of the frame before this one.
KERNEL(note_own) { F.notes[px.y * uint(F.size_out.x) + px.x] = pack_exact(tex_read(F.linear_before, px).rgb); }

// Keeps the rays of the step before this one, whose number is `push.a`, and begins to count anew.
KERNEL_LINE(keep_counts) { F.ray_counts[(push.a + 1u) * COUNT_KINDS + px.x] = atomic_take(F.ray_counts[px.x], 0u); }

// Takes structures out of the way of rays from number `push.a` on, or puts them back.
KERNEL_LINE(hide_structures) {
    uint at = push.a + px.x;
    float size = push.b != 0u ? HIDDEN_SIZE : 1.0f / HIDDEN_SIZE;
    Placement p = F.placements[at].place;
    p.x = packed_float3(float3(p.x) * size);
    p.y = packed_float3(float3(p.y) * size);
    p.z = packed_float3(float3(p.z) * size);
    F.placements[at].place = p;
}

// The same paths each time, from what the camera sees on over a few surfaces, to compare how long they take. `push.a` and `push.b` are where
// a part of them begins, and `push.c` is how many rays each path has. With `push.d` its last ray is written down.
KERNEL(probe_rays) {
    uint2 path = px + uint2(push.a, push.b);
    uint rng = random_seed(path, 0u, 91u), rays = 0u;
    uint2 at = min(uint2(random2(rng) * F.size), uint2(F.size) - 1u);
    Pixel x = primary_pixel(F, pixel_index(F, at));
    if (x.t < 0.0f) return;
    float3 n = unpack_direction(x.ng), p = x.p, t, b, origin = p, dir = n;
    float far_ = 0.0f;
    for (uint k = 0u; k < push.c; k++) {
        basis(n, t, b);
        origin = offset_origin(p, n);
        dir = to_world(sample_cosine(random2(rng)), t, b, n);
        Hit h;
        rays++;
        far_ = 0.0f;
        if (!trace_bounce(F, origin, dir, h)) break;
        far_ = h.t;
        p = origin + dir * h.t;
        n = rough_bounce(F, p, dir, h).ng;
    }
    atomic_add(F.ray_counts[COUNT_BOUNCES], rays);
    if (push.d == 0u) return;
    float3 all[2] = { origin, dir };
    for (uint k = 0u; k < 6u; k++) F.ray_counts[k] = asuint(all[k / 3u][k % 3u]);
    F.ray_counts[6] = asuint(far_);
}
