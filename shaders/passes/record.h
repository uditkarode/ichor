// Writes down what a denoiser gets and what it should make of it, to train one with.

// Words for each traced pixel, as in `pkg/render/denoiser.blood`.
#define NOTE_WORDS 16u

KERNEL(note_input) {
    uint at = pixel_index(F, px), to = at * NOTE_WORDS;
    Pixel x = F.pixels[at];
    float4 light = tex_read(F.light_new, px), sun = tex_read(F.sun_new, px), base = tex_read(F.base, px), fog = tex_read(F.overlay, px);
    Path way = F.paths[at];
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
