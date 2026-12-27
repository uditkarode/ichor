// A denoiser and upscaler that learned from exact pictures how far to trust each pixel, its neighbors and the past.
//
// A small network looks at the light and the guides, and says for each pixel what it has in common with others, how much
// of the past to keep, and how far the filter may reach. The filter itself only averages light, so what the network
// gets wrong looks blurred or noisy, but it makes nothing up. After Işık et al. 2021, "Interactive Monte Carlo Denoising
// using Affinity of Neural Features", and Thomas et al. 2022, "Temporally Stable Real-Time Joint Neural Denoising and
// Supersampling". `pkg/render/learned.blood` lists the layers, and `tools/denoiser` trains them.

// Groups of four numbers: what a traced pixel tells the network, what the network remembers, what it says of a traced pixel.
#define TOLD 7
#define KEPT 4
#define SAID 6
// Frames that the plain average reaches back, before the network changes it.
#define PLAIN_FRAMES 16.0f

int2 level_size(FRAME, uint level) {
    int2 s = (int2(F.size) + 1) / 2;
    for (uint i = 0u; i < level; i++) s = (s + 1) / 2;
    return s;
}
half4 to_log(float4 c) { return half4(log2(1.0f + clamp(c, float4(0.0f), float4(4000.0f))) * 0.25f); }

float3 put_together(FRAME, uint2 px, float4 light) {
    float3 c = tex_read(F.base, px).rgb + tex_read(F.sun_new, px).rgb * light.a + light.rgb * light_color(F, px);
    float4 fog = tex_read(F.overlay, px);
    return clamp(finite_or_zero(c * (1.0f - fog.a) + fog.rgb), float3(0.0f), float3(60000.0f));
}

// The light that each pixel's place had in the last frame, and for how many frames it was seen.
KERNEL(recall_light) {
    Pixel x = F.pixels[pixel_index(F, px)];
    float4 light = float4(0.0f);
    float frames = 0.0f, weight = 0.0f;
    if (x.t >= 0.0f) {
        Past past = find_past(F, px, x);
        int2 base = int2(floor(past.at + 0.001f));
        float2 u = saturate(past.at - float2(base));
        for (int i = 0; i < 4; i++) {
            if (((past.open >> uint(i)) & 1u) == 0u) continue;
            float w = ((i & 1) != 0 ? u.x : 1.0f - u.x) * ((i >> 1) != 0 ? u.y : 1.0f - u.y);
            uint2 q = uint2(base + int2(i & 1, i >> 1));
            light += tex_read(F.light_before, q) * w;
            frames += tex_read(F.spread_before, q).x * w;
            weight += w;
        }
        tex_write(F.past_place_out, px, float4(past.at - float2(px), 0.0f, 0.0f));
    } else tex_write(F.past_place_out, px, float4(0.0f));
    bool found = weight > 0.01f;
    tex_write(F.quick_out, px, found ? light / weight : float4(0.0f));
    tex_write(F.spread_out, px, float4(found ? min(frames / weight + 1.0f, PLAIN_FRAMES) : 1.0f));
}

struct Guides { half4 a, b, c; };
Guides guides_at(FRAME, uint2 px, float seen) {
    Pixel x = F.pixels[pixel_index(F, px)];
    float3 n = tex_read(F.normal, px).xyz, all = light_color(F, px);
    float depth = tex_read(F.depth, px).x, e = F.state[0].exposure, mirror = luminance(tex_read(F.specular, px).rgb) / max(luminance(all), 1e-3f);
    Guides g;
    g.a = half4(float4(dot(n, normalize(F.camera_forward)), dot(n, normalize(F.camera_right)), dot(n, normalize(F.camera_up)), pixel_roughness(x)));
    g.b = half4(float4(mirror, sqrt(luminance(all)), log2(max(depth, 1e-6f)) * 0.1f, seen));
    g.c = half4(float4(float(to_log(float4(luminance(tex_read(F.sun_new, px).rgb) * e)).x), depth > 0.0f ? 1.0f : 0.0f, 0.0f, 0.0f));
    return g;
}

struct Told { half4 v[TOLD]; };
// What the network gets to know of a traced pixel.
Told tell(FRAME, uint2 q) {
    float e = F.state[0].exposure;
    float4 now = tex_read(F.light_new, q), was = tex_read(F.quick, q);
    float frames = tex_read(F.spread, q).x;
    Guides g = guides_at(F, q, now.a);
    float3 raw = put_together(F, q, now) * e;
    float2 there = (float2(q) + 0.5f) / F.size + tex_read(F.motion, q).xy;
    float4 past = F.reset == 0u && all(there > 0.0f) && all(there < 1.0f) ? tex_clamp(F.linear_before, there) : float4(0.0f);
    past = past.a > 0.0f ? past * e : float4(0.0f);
    half4 a = to_log(float4(now.rgb * e, 0.0f)), b = to_log(float4(was.rgb * e, clamp(tex_read(F.specular_distance, q).x, 0.0f, 1000.0f)));
    raw /= 1.0f + max3(raw);
    past.rgb /= 1.0f + max3(past.rgb);
    Told t;
    t.v[0] = half4(a.xyz, b.x);
    t.v[1] = half4(b.yz, half2(float2(was.a, frames / PLAIN_FRAMES)));
    t.v[2] = half4(half(frames > 1.0f ? 1.0f : 0.0f), g.a.xyz);
    t.v[3] = half4(g.a.w, g.b.xyz);
    t.v[4] = half4(g.b.w, g.c.xy, b.w);
    t.v[5] = half4(half3(raw), half(past.r));
    t.v[6] = half4(half2(past.gb), half2(float2(0.0f)));
    return t;
}

// Folds the traced pixels in twos, together with what the network remembers from there. A thread makes two by two.
KERNEL(learn_first) {
    int2 size = level_size(F, 0u);
    if (any(int2(px) * 2 >= size)) return;
    half4 sum[32];
    uint w = push.a;
    UNROLL for (int k = 0; k < 32; k++) sum[k] = F.weights[w + uint(k & 7)];
    w += 8u;
    for (int s = 0; s < 4; s++) {
        Told told[4];
        for (int p = 0; p < 4; p++) told[p] = tell(F, min(px * 4u + uint2(uint(p & 1), uint(p >> 1)) * 2u + uint2(uint(s & 1), uint(s >> 1)), uint2(F.size) - 1u));
        UNROLL for (int i = 0; i < TOLD; i++) {
            UNROLL for (int o = 0; o < 8; o++) {
                half4 a = F.weights[w], b = F.weights[w + 1u], c = F.weights[w + 2u], d = F.weights[w + 3u];
                w += 4u;
                UNROLL for (int p = 0; p < 4; p++) { half4 x = told[p].v[i]; sum[p * 8 + o] += a * x.x + b * x.y + c * x.z + d * x.w; }
            }
        }
    }
    // The network's memory moves with the picture.
    half4 kept[4 * KEPT];
    for (int p = 0; p < 4; p++) {
        for (int i = 0; i < KEPT; i++) kept[p * KEPT + i] = half4(0.0f);
        int2 here = int2(px) * 2 + int2(p & 1, p >> 1);
        if (any(here >= size) || F.reset != 0u || tex_read(F.spread, uint2(here) * 2u).x <= 1.0f) continue;
        float2 at = float2(here) + tex_read(F.past_place, uint2(here) * 2u).xy * 0.5f, base = floor(at + 0.001f), u = saturate(at - base);
        for (int k = 0; k < 4; k++) {
            int2 q = int2(base) + int2(k & 1, k >> 1);
            if (any(q < 0) || any(q >= size)) continue;
            half share = half(((k & 1) != 0 ? u.x : 1.0f - u.x) * ((k >> 1) != 0 ? u.y : 1.0f - u.y));
            uint from = uint(q.y * size.x + q.x) * uint(KEPT);
            for (int i = 0; i < KEPT; i++) kept[p * KEPT + i] += F.kept_before[from + uint(i)] * share;
        }
    }
    UNROLL for (int i = 0; i < KEPT; i++) {
        UNROLL for (int o = 0; o < 8; o++) {
            half4 a = F.weights[w], b = F.weights[w + 1u], c = F.weights[w + 2u], d = F.weights[w + 3u];
            w += 4u;
            UNROLL for (int p = 0; p < 4; p++) { half4 x = kept[p * KEPT + i]; sum[p * 8 + o] += a * x.x + b * x.y + c * x.z + d * x.w; }
        }
    }
    for (int p = 0; p < 4; p++) {
        int2 here = int2(px) * 2 + int2(p & 1, p >> 1);
        if (any(here >= size)) continue;
        uint to = push.c + uint((here.y * size.x + here.x) * 8);
        for (int o = 0; o < 8; o++) F.maps[to + uint(o)] = max(sum[p * 8 + o], half4(0.0f));
    }
}

// A layer that looks at three by three pixels of the one before. `push.a` is where its weights are, `push.b` and `push.c` the
// maps it reads and writes, and `push.d` the level of the one it writes. A thread makes PART groups of numbers for TILE by TILE
// pixels, which share the weights it loads. Threads for the other groups of the same pixels stand beside it.
#define LAYER(name, FROM, TO, STRIDE, TILE, PART) \
KERNEL(name) { \
    const int WIDE = (TILE - 1) * STRIDE + 3, PARTS = TO / PART; \
    int2 size = level_size(F, push.d), size_from = level_size(F, push.d - uint(STRIDE - 1)), first = int2(int(px.x) / PARTS, int(px.y)) * TILE; \
    if (any(first >= size)) return; \
    int part = int(px.x) % PARTS * PART; \
    half4 sum[TILE * TILE * PART], v[((TILE - 1) * STRIDE + 3) * ((TILE - 1) * STRIDE + 3)]; \
    UNROLL for (int p = 0; p < TILE * TILE; p++) { UNROLL for (int o = 0; o < PART; o++) sum[p * PART + o] = F.weights[push.a + uint(part + o)]; } \
    uint w = push.a + uint(TO + part * 4); \
    for (int i = 0; i < FROM; i++) { \
        UNROLL for (int k = 0; k < WIDE * WIDE; k++) { \
            int2 q = first * STRIDE + int2(k % WIDE - 1, k / WIDE - 1); \
            bool out_ = any(q < 0) || any(q >= size_from); \
            v[k] = out_ ? half4(0.0f) : F.maps[push.b + uint((q.y * size_from.x + q.x) * FROM + i)]; \
        } \
        UNROLL for (int t = 0; t < 9; t++) { \
            UNROLL for (int o = 0; o < PART; o++) { \
                uint at = w + uint(o * 4); \
                half4 a = F.weights[at], b = F.weights[at + 1u], c = F.weights[at + 2u], d = F.weights[at + 3u]; \
                UNROLL for (int p = 0; p < TILE * TILE; p++) { \
                    half4 x = v[((p / TILE) * STRIDE + t / 3) * WIDE + (p % TILE) * STRIDE + t % 3]; \
                    sum[p * PART + o] += a * x.x + b * x.y + c * x.z + d * x.w; \
                } \
            } \
            w += uint(TO * 4); \
        } \
    } \
    for (int p = 0; p < TILE * TILE; p++) { \
        int2 q = first + int2(p % TILE, p / TILE); \
        if (any(q >= size)) continue; \
        for (int o = 0; o < PART; o++) F.maps[push.c + uint((q.y * size.x + q.x) * TO + part + o)] = max(sum[p * PART + o], half4(0.0f)); \
    } \
}

// Adds a layer of half the size, through weights for single pixels, to the one of `push.d` that was kept from the way down:
// it is at `push.c`, and the sum takes its place. A thread makes the four pixels that lie in one of the smaller layer.
#define RISE(name, FROM, TO) \
KERNEL(name) { \
    int2 size = level_size(F, push.d), size_from = level_size(F, push.d + 1u); \
    if (any(int2(px) >= size_from)) return; \
    uint w = push.a, from = push.b + (px.y * uint(size_from.x) + px.x) * uint(FROM); \
    half4 sum[TO]; \
    UNROLL for (int o = 0; o < TO; o++) sum[o] = F.weights[w + uint(o)]; \
    w += uint(TO); \
    for (int i = 0; i < FROM; i++) { \
        half4 x = F.maps[from + uint(i)]; \
        UNROLL for (int o = 0; o < TO; o++) { \
            sum[o] += F.weights[w] * x.x + F.weights[w + 1u] * x.y + F.weights[w + 2u] * x.z + F.weights[w + 3u] * x.w; \
            w += 4u; \
        } \
    } \
    for (int p = 0; p < 4; p++) { \
        int2 q = int2(px) * 2 + int2(p & 1, p >> 1); \
        if (any(q >= size)) continue; \
        uint to = push.c + uint((q.y * size.x + q.x) * TO); \
        for (int o = 0; o < TO; o++) F.maps[to + uint(o)] = max(sum[o] + F.maps[to + uint(o)], half4(0.0f)); \
    } \
}

LAYER(learn_32_32, 8, 8, 1, 4, 2)
LAYER(learn_32_48, 8, 12, 2, 2, 4)
LAYER(learn_48_48, 12, 12, 1, 4, 2)
LAYER(learn_48_64, 12, 16, 2, 2, 4)
LAYER(learn_64_64, 16, 16, 1, 4, 2)
LAYER(learn_64_80, 16, 20, 2, 2, 4)
LAYER(learn_80_80, 20, 20, 1, 4, 2)
RISE(rise_80_64, 20, 16)
RISE(rise_64_48, 16, 12)
RISE(rise_48_32, 12, 8)

// Notes what the network says of a traced pixel for the filter, and mixes the new light into the old by it. `k` is where the
// weights of the guides are, which also tell pixels apart by themselves.
void tell_filter(FRAME, uint k, uint2 q, half4 s0, half4 s1, half4 s2, half4 s3, half4 s4, half4 s5) {
    float4 now = tex_read(F.light_new, q), was = tex_read(F.quick, q);
    Guides g = guides_at(F, q, now.a);
    half4 alike[2];
    alike[0] = half4(s0.zw, s1.xy);
    alike[1] = half4(s1.zw, s2.xy);
    UNROLL for (int o = 0; o < 2; o++) {
        alike[o] += F.weights[k] * g.a.x + F.weights[k + 1u] * g.a.y + F.weights[k + 2u] * g.a.z + F.weights[k + 3u] * g.a.w;
        alike[o] += F.weights[k + 4u] * g.b.x + F.weights[k + 5u] * g.b.y + F.weights[k + 6u] * g.b.z + F.weights[k + 7u] * g.b.w;
        alike[o] += F.weights[k + 8u] * g.c.x + F.weights[k + 9u] * g.c.y;
        k += 12u;
    }
    uint to = pixel_index(F, q) * 5u;
    F.said[to] = alike[0];
    F.said[to + 1u] = alike[1];
    F.said[to + 2u] = exp(clamp(half4(s2.zw, s3.xy), half4(-8.0f), half4(8.0f)));
    F.said[to + 3u] = exp(half4(clamp(s3.zw, half2(-8.0f), half2(8.0f)) + half2(2.0f), clamp(s4.x, half(-8.0f), half(3.0f)), clamp(s5.y, half(-4.0f), half(4.0f))));
    F.said[to + 4u] = exp(clamp(half4(s4.yzw, s5.x), half4(-6.0f), half4(4.0f)));
    float frames = tex_read(F.spread, q).x;
    float2 share = float2(1.0f);
    if (frames > 1.0f) share = 1.0f / (1.0f + exp(-float2(s0.xy)) * (frames - 1.0f));
    tex_write(F.soft_a_out, q, float4(mix(was.rgb, now.rgb, share.x), mix(was.a, now.a, share.y)));
}

// Unfolds what the network says for each traced pixel.
//
// Of the six groups for a pixel the first two are what it has in common with others. The third is how much that counts in each
// step of the filter, the fourth the same for the sun's visibility in two steps, the pixel's own share, and the room for the past
// picture, the fifth how much that is worth in each quarter of the pixel.
// A thread unfolds two by two.
KERNEL(learn_last) {
    int2 size = level_size(F, 0u);
    if (any(int2(px) * 2 >= size)) return;
    uint w = push.a;
    half4 v[32];
    for (int p = 0; p < 4; p++) {
        int2 here = min(int2(px) * 2 + int2(p & 1, p >> 1), size - 1);
        uint from = push.b + uint((here.y * size.x + here.x) * 8);
        for (int i = 0; i < 8; i++) v[p * 8 + i] = F.maps[from + uint(i)];
    }
    for (int s = -1; s < 4; s++) {
        int count = s < 0 ? KEPT : SAID;
        half4 said[4 * SAID];
        for (int o = 0; o < count; o++) {
            half4 bias = F.weights[w++];
            UNROLL for (int p = 0; p < 4; p++) said[p * SAID + o] = bias;
            UNROLL for (int i = 0; i < 8; i++) {
                half4 a = F.weights[w], b = F.weights[w + 1u], c = F.weights[w + 2u], d = F.weights[w + 3u];
                w += 4u;
                UNROLL for (int p = 0; p < 4; p++) { half4 x = v[p * 8 + i]; said[p * SAID + o] += a * x.x + b * x.y + c * x.z + d * x.w; }
            }
        }
        for (int p = 0; p < 4; p++) {
            int2 here = int2(px) * 2 + int2(p & 1, p >> 1);
            if (any(here >= size)) continue;
            if (s < 0) {
                for (int o = 0; o < KEPT; o++) F.kept[uint((here.y * size.x + here.x) * KEPT + o)] = tanh(clamp(said[p * SAID + o], half4(-9.0f), half4(9.0f)));
                continue;
            }
            uint2 q = uint2(here) * 2u + uint2(uint(s & 1), uint(s >> 1));
            if (any(q >= uint2(F.size))) continue;
            tell_filter(F, push.c, q, said[p * SAID], said[p * SAID + 1], said[p * SAID + 2], said[p * SAID + 3], said[p * SAID + 4], said[p * SAID + 5]);
        }
    }
}

// One step of the filter, whose reach doubles each time. `push.a` is its number.
KERNEL(learned_soften) {
    bool even = (push.a & 1u) == 0u;
    float4 own = even ? tex_read(F.soft_a, px) : tex_read(F.soft_b, px);
    float depth = tex_read(F.depth, px).x;
    float4 result = float4(0.0f);
    if (depth > 0.0f) {
        int far_ = int(1u << push.a);
        uint at = pixel_index(F, px) * 5u;
        half4 a = F.said[at], b = F.said[at + 1u];
        float4 counts = float4(F.said[at + 2u]), more = float4(F.said[at + 3u]);
        float count = push.a == 0u ? counts.x : push.a == 1u ? counts.y : push.a == 2u ? counts.z : counts.w, count_seen = push.a == 0u ? more.x : more.y;
        float3 n = tex_read(F.normal, px).xyz, p = place_at(F, float2(px), depth);
        float wide = 1.0f / ((F.near / depth * F.pixel_angle * 2.0f + 0.001f) * float(far_));
        float3 sum = own.rgb * more.z;
        float weight = more.z, seen = own.a, weight_seen = 1.0f;
        for (int k = 0; k < 25; k++) {
            int i = k % 5 - 2, j = k / 5 - 2;
            int2 q = int2(px) + int2(i, j) * far_;
            if (k == 12 || !inside(F, q)) continue;
            float there = tex_read(F.depth, uint2(q)).x;
            if (there <= 0.0f) continue;
            float w = (i == 0 ? 1.0f : i * i == 1 ? 0.6667f : 0.1667f) * (j == 0 ? 1.0f : j * j == 1 ? 0.6667f : 0.1667f);
            float off = dot(place_at(F, float2(q), there) - p, n) * wide;
            uint to = pixel_index(F, uint2(q)) * 5u;
            float4 c = even ? tex_read(F.soft_a, uint2(q)) : tex_read(F.soft_b, uint2(q)), da = float4(F.said[to] - a), db = float4(F.said[to + 1u] - b);
            float apart = dot(da, da) + dot(db, db), wl = w * exp(-off * off - apart * count);
            sum += c.rgb * wl;
            weight += wl;
            if (push.a < 2u) {
                float ws = w * exp(-off * off - apart * count_seen);
                seen += c.a * ws;
                weight_seen += ws;
            }
        }
        result = float4(sum / max(weight, 1e-6f), seen / weight_seen);
    }
    if (even) tex_write(F.soft_b_out, px, result);
    else tex_write(F.soft_a_out, px, result);
    if (push.a == 3u) tex_write(F.light_out, px, result);
}

KERNEL(learned_join) { tex_write(F.clean_out, px, float4(put_together(F, px, tex_read(F.soft_a, px)), 1.0f)); }

// Like `enlarge`, with the worth of the past picture and the room for it as the network says.
KERNEL(learned_enlarge) {
    float2 uv = (float2(px) + 0.5f) / F.size_out, traced = uv * F.size;
    Around c = look_around(F, traced - F.jitter - 0.5f);
    uint2 in_ = min(uint2(traced), uint2(F.size) - 1u), part = uint2(fract(traced) * 2.0f);
    uint at = pixel_index(F, in_) * 5u;
    float4 worths = float4(F.said[at + 4u]);
    float worth = part.y == 0u ? (part.x == 0u ? worths.x : worths.y) : (part.x == 0u ? worths.z : worths.w), slack = float(F.said[at + 3u].w);
    float2 was = uv + tex_read(F.motion, uint2(c.nearest)).xy;
    float4 past = float4(0.0f);
    if (F.reset == 0u && all(was > 0.0f) && all(was < 1.0f)) past = past_picture(F, was);
    float3 out_ = c.wide;
    if (past.a > 0.0f) {
        float3 room = c.deviation * slack + 0.002f, edge = c.deviation * 0.5f * slack;
        float3 held = min(max(to_ycocg(squeeze(F, past.rgb)), max(c.mean - room, c.low - edge)), min(c.mean + room, c.high + edge));
        out_ = mix(held, c.sharp, c.confident / (worth + c.confident));
    }
    tex_write(F.linear_out, px, float4(min(unsqueeze(F, max(from_ycocg(out_), float3(0.0f))), float3(60000.0f)), 1.0f));
}
