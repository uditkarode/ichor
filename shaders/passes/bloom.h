// The glow around bright things, as a lens and an eye spread their light. Jimenez 2014, "Next Generation Post
// Processing in Call of Duty: Advanced Warfare".

// As in `pkg/render/renderer.blood`.
#define BLOOM_LEVELS 9u

// The fourth number is the brightness with lamps at no more than `LAMP_SHOWN`.
float4 bloom_from(FRAME, uint level, float2 uv) {
    if (level > 0u) return tex_clamp(F.bloom_levels[level - 1u].t, uv);
    float3 c = tex_clamp(F.linear, uv).rgb;
    float bright = max(max3(c) * F.state[0].exposure, 1e-9f);
    return float4(c * min(LAMP_GLOWS / bright, 1.0f), luminance(c) * min(LAMP_SHOWN / bright, 1.0f));
}
float2 bloom_size(FRAME, uint level) { return level == 0u ? tex_size(F.linear) : tex_size(F.bloom_levels[level - 1u].t); }

// Fills level `push.a` from the one above it, and with the light kept from lamps if `push.b` is 1.
KERNEL(bloom_down) {
    float2 uv = (float2(px) + 0.5f) / bloom_size(F, push.a + 1u), d = 1.0f / bloom_size(F, push.a);
    float4 c = bloom_from(F, push.a, uv) * 0.125f;
    for (int i = 0; i < 4; i++) {
        float2 s = float2((i & 1) != 0 ? 1.0f : -1.0f, (i & 2) != 0 ? 1.0f : -1.0f);
        c += bloom_from(F, push.a, uv + s * d) * 0.125f;
        c += bloom_from(F, push.a, uv + s * d * 2.0f) * 0.03125f;
        c += bloom_from(F, push.a, uv + (i < 2 ? float2(s.x, 0.0f) : float2(0.0f, s.x)) * d * 2.0f) * 0.0625f;
    }
    if (push.b != 0u) c += float4(tex_clamp(F.glare, uv).rgb, 0.0f);
    if (push.a == 0u && F.spark_count > 0u) {
        for (uint i = 0u; i < 4u; i++) c += float4(light_of_sparks(F, min(px * 2u + uint2(i & 1u, i >> 1), uint2(F.size_out) - 1u), F.state[0].exposure) * 0.25f, 0.0f);
    }
    tex_write(F.bloom_images[push.a].t, px, min(c, float4(60000.0f)));
}

// Adds the level below `push.a` to it. In the end each has the same share: the light that glass scatters falls
// off by the square of the distance, so every doubling of the radius holds as much, after King 1971.
KERNEL(bloom_up) {
    float2 uv = (float2(px) + 0.5f) / bloom_size(F, push.a + 1u), d = 1.0f / bloom_size(F, push.a + 2u);
    float4 c = float4(0.0f);
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) c += bloom_from(F, push.a + 2u, uv + float2(float(x), float(y)) * d) * (float((2 - abs(x)) * (2 - abs(y))) / 16.0f);
    }
    tex_write(F.bloom_images[push.a].t, px, mix(tex_read(F.bloom_images[push.a].t, px), c, float(BLOOM_LEVELS - 1u - push.a) / float(BLOOM_LEVELS - push.a)));
}
