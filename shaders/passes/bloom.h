// The glow around bright things, as a lens and an eye spread their light. Jimenez 2014, "Next Generation Post
// Processing in Call of Duty: Advanced Warfare".

// As in `pkg/render/renderer.blood`.
#define BLOOM_LEVELS 9u

// The same rounding as mip_size in ichor.gpu, including the 1 by 1 tail.
float2 bloom_size(FRAME, uint level) { return float2(max(uint2(F.size_out) >> level, uint2(1u))); }

// With an upscaler, level zero shares its full-size output.
float2 first_bloom_uv(FRAME, float2 uv) {
    return F.denoiser == DENOISER_OWN ? uv : corner_uv(F, uv, bloom_size(F, 1u));
}

// The fourth number is the brightness with lamps at no more than `LAMP_SHOWN`.
float4 bloom_from(FRAME, bool first, uint level, float2 edge, float2 uv) {
    if (!first) return tex_clamp(F.bloom_levels[level - 1u].t, min(uv, edge));
    float3 c = tex_clamp(F.linear, uv).rgb;
    float bright = max(max3(c) * F.state[0].exposure, 1e-9f);
    return float4(c * min(LAMP_GLOWS / bright, 1.0f), luminance(c) * min(LAMP_SHOWN / bright, 1.0f));
}

// Fills level `push.a` from the one above it, and with the light kept from lamps if `push.b` is 1.
void shrink_bloom(FRAME, Push push, uint2 px, bool first) {
    float2 uv = (float2(px) + 0.5f) / bloom_size(F, push.a + 1u), d = 1.0f / bloom_size(F, push.a);
    // When reading the first level in the upscaler output, transform
    // the center and spacing just once for all thirteen samples.
    float2 edge = float2(1.0f);
    if (!first && push.a == 1u && F.denoiser != DENOISER_OWN) {
        float2 size = bloom_size(F, 1u), scale = size / F.size_out;
        uv *= scale;
        d *= scale;
        edge = (size - 0.5f) / F.size_out;
    }
    float4 c = bloom_from(F, first, push.a, edge, uv) * 0.125f;
    for (int i = 0; i < 4; i++) {
        float2 s = float2((i & 1) != 0 ? 1.0f : -1.0f, (i & 2) != 0 ? 1.0f : -1.0f);
        c += bloom_from(F, first, push.a, edge, uv + s * d) * 0.125f;
        c += bloom_from(F, first, push.a, edge, uv + s * d * 2.0f) * 0.03125f;
        c += bloom_from(F, first, push.a, edge, uv + (i < 2 ? float2(s.x, 0.0f) : float2(0.0f, s.x)) * d * 2.0f) * 0.0625f;
    }
    if (push.b != 0u) c += float4(tex_clamp(F.glare, uv).rgb, 0.0f);
    if (first && F.spark_count > 0u) {
        for (uint i = 0u; i < 4u; i++) c += float4(light_of_sparks(F, min(px * 2u + uint2(i & 1u, i >> 1), uint2(F.size_out) - 1u), F.state[0].exposure) * 0.25f, 0.0f);
    }
    tex_write(F.bloom_images[push.a].t, px, min(c, float4(60000.0f)));
}

// Only the first level converts the light and gathers sparks.
KERNEL(bloom_down) {
    if (push.a == 0u) shrink_bloom(F, push, px, true);
    else shrink_bloom(F, push, px, false);
}

// Adds the level below `push.a` to it. In the end each has the same share: the light that glass scatters falls
// off by the square of the distance, so every doubling of the radius holds as much, after King 1971.
KERNEL(bloom_up) {
    float2 uv = (float2(px) + 0.5f) / bloom_size(F, push.a + 1u);
    float2 size = bloom_size(F, push.a + 2u);
    // A 1:2:1 tent over linearly sampled colors covers four texels
    // per axis. At fraction f their weights are (1-f, 2-f, 1+f, f)/4.
    // Sample each pair at its weighted center, even at odd sizes.
    float2 at = uv * size - 0.5f, mid = floor(at), f = at - mid;
    float2 high = 0.25f + 0.5f * f, low = 1.0f - high;
    float2 a = (mid + 0.5f - (1.0f - f) * 0.25f / low) / size;
    float2 b = (mid + 1.5f + f * 0.25f / high) / size;
    uint next = push.a + 1u;
    float4 top = mix(tex_clamp(F.bloom_levels[next].t, a), tex_clamp(F.bloom_levels[next].t, float2(b.x, a.y)), high.x);
    float4 bottom = mix(tex_clamp(F.bloom_levels[next].t, float2(a.x, b.y)), tex_clamp(F.bloom_levels[next].t, b), high.x);
    float4 c = mix(top, bottom, high.y);
    tex_write(F.bloom_images[push.a].t, px, mix(tex_read(F.bloom_images[push.a].t, px), c, float(BLOOM_LEVELS - 1u - push.a) / float(BLOOM_LEVELS - push.a)));
}
