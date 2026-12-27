// The glow around bright things, as a lens and an eye spread their light. Jimenez 2014, "Next Generation Post
// Processing in Call of Duty: Advanced Warfare".

// As in `pkg/render/renderer.blood`.
#define BLOOM_LEVELS 9u

float3 bloom_from(FRAME, uint level, float2 uv) { return level == 0u ? tex_clamp(F.linear, uv).rgb : tex_clamp(F.bloom_levels[level - 1u].t, uv).rgb; }
float2 bloom_size(FRAME, uint level) { return level == 0u ? tex_size(F.linear) : tex_size(F.bloom_levels[level - 1u].t); }

// Fills level `push.a` from the one above it.
KERNEL(bloom_down) {
    float2 uv = (float2(px) + 0.5f) / bloom_size(F, push.a + 1u), d = 1.0f / bloom_size(F, push.a);
    float3 c = bloom_from(F, push.a, uv) * 0.125f;
    for (int i = 0; i < 4; i++) {
        float2 s = float2((i & 1) != 0 ? 1.0f : -1.0f, (i & 2) != 0 ? 1.0f : -1.0f);
        c += bloom_from(F, push.a, uv + s * d) * 0.125f;
        c += bloom_from(F, push.a, uv + s * d * 2.0f) * 0.03125f;
        c += bloom_from(F, push.a, uv + (i < 2 ? float2(s.x, 0.0f) : float2(0.0f, s.x)) * d * 2.0f) * 0.0625f;
    }
    tex_write(F.bloom_images[push.a].t, px, float4(min(c, float3(60000.0f)), 1.0f));
}

// Adds the level below `push.a` to it. In the end each has the same share: the light that glass scatters falls
// off by the square of the distance, so every doubling of the radius holds as much, after King 1971.
KERNEL(bloom_up) {
    float2 uv = (float2(px) + 0.5f) / bloom_size(F, push.a + 1u), d = 1.0f / bloom_size(F, push.a + 2u);
    float3 c = float3(0.0f);
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) c += bloom_from(F, push.a + 2u, uv + float2(float(x), float(y)) * d) * (float((2 - abs(x)) * (2 - abs(y))) / 16.0f);
    }
    tex_write(F.bloom_images[push.a].t, px, float4(mix(tex_read(F.bloom_images[push.a].t, px).rgb, c, float(BLOOM_LEVELS - 1u - push.a) / float(BLOOM_LEVELS - push.a)), 1.0f));
}
