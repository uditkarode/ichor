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

float4 add_glare(FRAME, Push push, uint2 px, float2 uv, float4 c) {
    if (push.b != 0u) c += float4(tex_clamp(F.glare, uv).rgb, 0.0f);
    if (F.spark_count > 0u) {
        for (uint i = 0u; i < 4u; i++) c += float4(light_of_sparks(F, min(px * 2u + uint2(i & 1u, i >> 1), uint2(F.size_out) - 1u), F.state[0].exposure) * 0.25f, 0.0f);
    }
    return min(c, float4(60000.0f));
}

// A pixel of level `push.a` from the one above it, and with the light kept from lamps if `push.b` is 1.
float4 shrink_bloom(FRAME, Push push, uint2 px, bool first) {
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
    if (first) return add_glare(F, push, px, uv, c);
    return min(c, float4(60000.0f));
}

// For an exact halving, the thirteen samples fall on the centers and
// corners of the new pixels. Four neighboring pixels share a 4 by 4
// grid of centers and a 3 by 3 grid of corners (25 lookups for 52 taps).
struct BloomRow { float4 left, right; };

BloomRow bloom_centers(FRAME, float4 x, float y) {
    float4 a = bloom_from(F, true, 0u, float2(1.0f), float2(x.x, y));
    float4 b = bloom_from(F, true, 0u, float2(1.0f), float2(x.y, y));
    float4 c = bloom_from(F, true, 0u, float2(1.0f), float2(x.z, y));
    float4 d = bloom_from(F, true, 0u, float2(1.0f), float2(x.w, y));
    BloomRow row;
    row.left = a + 2.0f * b + c;
    row.right = b + 2.0f * c + d;
    return row;
}

BloomRow bloom_corners(FRAME, float3 x, float y) {
    float4 a = bloom_from(F, true, 0u, float2(1.0f), float2(x.x, y));
    float4 b = bloom_from(F, true, 0u, float2(1.0f), float2(x.y, y));
    float4 c = bloom_from(F, true, 0u, float2(1.0f), float2(x.z, y));
    BloomRow row;
    row.left = a + b;
    row.right = b + c;
    return row;
}

// The centers have weights 1:2:1 along both axes. Each corner adds four.
void bloom_first(FRAME, Push push, uint2 px) {
    uint2 p = px * 2u;
    float2 size = bloom_size(F, 1u), d = 1.0f / F.size_out;
    float2 a = (float2(p) + 0.5f) / size, b = (float2(p) + 1.5f) / size;
    float2 mid = (a + b) * 0.5f;
    float4 x = float4(a.x - 2.0f * d.x, a.x, b.x, b.x + 2.0f * d.x);
    float3 corners = float3(a.x - d.x, mid.x, b.x + d.x);
    BloomRow c = bloom_centers(F, x, a.y - 2.0f * d.y);
    float4 ul = c.left, ur = c.right;
    c = bloom_centers(F, x, a.y);
    ul += 2.0f * c.left;
    ur += 2.0f * c.right;
    float4 ll = c.left, lr = c.right;
    c = bloom_centers(F, x, b.y);
    ul += c.left;
    ur += c.right;
    ll += 2.0f * c.left;
    lr += 2.0f * c.right;
    c = bloom_centers(F, x, b.y + 2.0f * d.y);
    ll += c.left;
    lr += c.right;
    c = bloom_corners(F, corners, a.y - d.y);
    ul += 4.0f * c.left;
    ur += 4.0f * c.right;
    c = bloom_corners(F, corners, mid.y);
    ul += 4.0f * c.left;
    ur += 4.0f * c.right;
    ll += 4.0f * c.left;
    lr += 4.0f * c.right;
    c = bloom_corners(F, corners, b.y + d.y);
    ll += 4.0f * c.left;
    lr += 4.0f * c.right;
    tex_write(F.bloom_images[0].t, p, add_glare(F, push, p, a, ul * 0.03125f));
    tex_write(F.bloom_images[0].t, p + uint2(1u, 0u), add_glare(F, push, p + uint2(1u, 0u), float2(b.x, a.y), ur * 0.03125f));
    tex_write(F.bloom_images[0].t, p + uint2(0u, 1u), add_glare(F, push, p + uint2(0u, 1u), float2(a.x, b.y), ll * 0.03125f));
    tex_write(F.bloom_images[0].t, p + 1u, add_glare(F, push, p + 1u, b, lr * 0.03125f));
}

// Only the first level converts the light and gathers sparks.
KERNEL(bloom_down) {
    if (push.d != 0u) { bloom_first(F, push, px); return; }
    float4 c;
    if (push.a == 0u) c = shrink_bloom(F, push, px, true);
    else c = shrink_bloom(F, push, px, false);
    tex_write(F.bloom_images[push.a].t, px, c);
    // The last level is unused while the small levels are in the group.
    // See how the card rounds three quarters of a half step above one.
    if (push.c != 0u && all(px == uint2(0u))) tex_write(F.bloom_images[BLOOM_LEVELS - 1u].t, px, float4(1.000732421875f));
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

// Keep the same precision in the small levels as in the images.
float4 bloom_half(float4 c, float probe) {
    if (probe > 1.0f) return float4(unpack_half2(pack_half2(c.xy)), unpack_half2(pack_half2(c.zw)));
    return float4(truncate_half(c.x), truncate_half(c.y), truncate_half(c.z), truncate_half(c.w));
}

// The renderer chooses the levels whose total fits in BLOOM_TEXELS.
// Store them end to end on the way down. On the way back up each
// thread needs just its own old value and the level below it.
#define BLOOM_TEXELS 768
#ifndef __METAL_VERSION__
groupshared float4 small_bloom[BLOOM_TEXELS];
#endif

KERNEL_LINE(bloom_tail) {
#ifdef __METAL_VERSION__
    threadgroup float4 small_bloom[BLOOM_TEXELS];
#endif
    float probe = tex_read(F.bloom_levels[BLOOM_LEVELS - 1u].t, uint2(0u)).x;
    uint2 from = uint2(bloom_size(F, push.a + 1u));
    uint base = 0u;
    for (uint i = px.x; i < from.x * from.y; i += 64u) {
        small_bloom[i] = bloom_half(shrink_bloom(F, push, uint2(i % from.x, i / from.x), false), probe);
    }
    uint last = BLOOM_LEVELS - 1u;
    for (uint step = 1u; step <= 2u * (last - push.a); step++) {
#ifdef __METAL_VERSION__
        threadgroup_barrier(mem_flags::mem_threadgroup);
#else
        GroupMemoryBarrierWithGroupSync();
#endif
        bool down = push.a + step <= last;
        uint level = down ? push.a + step : 2u * last - (push.a + step);
        uint2 size = uint2(bloom_size(F, level + 1u));
        uint next = down ? base + from.x * from.y : base - size.x * size.y;
        for (uint i = px.x; i < size.x * size.y; i += 64u) {
            uint2 p = uint2(i % size.x, i / size.x);
            float2 at = (float2(p) + 0.5f) / float2(size) * float2(from) - 0.5f;
            int2 corner = int2(floor(at)) - (down ? 2 : 1);
            float2 f = at - floor(at);
            uint4 xs = uint4(clamp(int4(corner.x) + int4(0, 1, 2, 3), int4(0), int4(int(from.x) - 1)));
            float4 c = float4(0.0f);
            if (down) {
                // The outer products of (1,0,2,0,1) and (0,2,0,2,0) add
                // up to the thirteen taps of shrink_bloom, scaled by 32.
                // Include the fractional offset of the linear samples.
                uint2 end = uint2(clamp(int2(corner.x) + int2(4, 5), int2(0), int2(int(from.x) - 1)));
                for (uint y = 0u; y < 6u; y++) {
                    uint row = base + uint(clamp(corner.y + int(y), 0, int(from.y) - 1)) * from.x;
                    float4 c0 = small_bloom[row + xs.x], c1 = small_bloom[row + xs.y];
                    float4 c2 = small_bloom[row + xs.z], c3 = small_bloom[row + xs.w];
                    float4 c4 = small_bloom[row + end.x], c5 = small_bloom[row + end.y];
                    float4 outer = mix(c0 + c2 * 2.0f + c4, c1 + c3 * 2.0f + c5, f.x);
                    float4 inner = mix(c1 + c3, c2 + c4, f.x);
                    float wy = (y & 1u) == 0u ? 1.0f - f.y : f.y;
                    c += outer * (y == 2u || y == 3u ? 2.0f * wy : wy);
                    if (y > 0u && y < 5u) c += inner * (4.0f * (1.0f - wy));
                }
                c = min(c / 32.0f, float4(60000.0f));
            } else {
                // The same four weights per axis as bloom_up.
                float4 wy = float4(1.0f - f.y, 2.0f - f.y, 1.0f + f.y, f.y);
                for (uint y = 0u; y < 4u; y++) {
                    uint row = base + uint(clamp(corner.y + int(y), 0, int(from.y) - 1)) * from.x;
                    float4 c0 = small_bloom[row + xs.x], c1 = small_bloom[row + xs.y];
                    float4 c2 = small_bloom[row + xs.z], c3 = small_bloom[row + xs.w];
                    c += mix(c0 + c1 * 2.0f + c2, c1 + c2 * 2.0f + c3, f.x) * wy[y];
                }
                c = mix(small_bloom[next + i], c / 16.0f, float(last - level) / float(BLOOM_LEVELS - level));
                // Only these levels are sampled after the group ends.
                if (level == push.a || level == 6u) tex_write(F.bloom_images[level].t, p, c);
            }
            small_bloom[next + i] = bloom_half(c, probe);
        }
        from = size;
        base = next;
    }
}
