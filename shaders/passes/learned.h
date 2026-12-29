// A denoiser and upscaler. A network trained on exact pictures sets the weights of each pixel, its neighbors and the past.
//
// A small network reads the light and the guides, and gives for each pixel what it has in common with others, how much
// of the past to keep, and how far the filter may reach. The filter itself only averages light, so errors of the network
// show as blur or noise. After Işık et al. 2021, "Interactive Monte Carlo Denoising
// using Affinity of Neural Features", and Thomas et al. 2022, "Temporally Stable Real-Time Joint Neural Denoising and
// Supersampling". `pkg/render/learned.blood` lists the layers, and `tools/denoiser` trains them.

// Groups of four numbers: the input for a traced pixel, what is kept for the next frame, the output for a traced pixel.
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
// Where a group of a map is for a pixel. A map holds one group after another, each for all pixels, since layers read their
// input group by group.
uint map_place(uint map, int2 size, int group, int2 q) { return map + uint((group * size.y + q.y) * size.x + q.x); }
half4 to_log(float4 c) { return half4(log2(1.0f + clamp(c, float4(0.0f), float4(4000.0f))) * 0.25f); }

// shade only produces these separate inputs for paths. With steady
// lighting the network has always received zero for both.
float3 network_sun(FRAME, uint2 px) {
    if (F.steady_light != 0u) return float3(0.0f);
    return tex_read(F.sun_new, px).rgb;
}
float4 network_light(FRAME, uint2 px) {
    if (F.steady_light != 0u) return float4(0.0f);
    return tex_read(F.light_new, px);
}

float3 put_together(FRAME, uint2 px, float4 light) {
    float3 c = tex_read(F.base, px).rgb + network_sun(F, px) * light.a + light.rgb * light_color(F, px);
    float4 fog = overlay_at(F, px);
    return clamp(finite_or_zero(c * (1.0f - fog.a) + fog.rgb), float3(0.0f), float3(60000.0f));
}

// The light that each pixel's place had in the last frame, and for how many frames it was seen.
KERNEL(recall_light) {
    Pixel x = primary_pixel(F, pixel_index(F, px));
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
    Pixel x = primary_pixel(F, pixel_index(F, px));
    float3 n = tex_read(F.normal, px).xyz, all = light_color(F, px);
    float depth = tex_read(F.depth, px).x, e = F.state[0].exposure, mirror = luminance(tex_read(F.specular, px).rgb) / max(luminance(all), 1e-3f);
    Guides g;
    g.a = half4(float4(dot(n, normalize(F.camera_forward)), dot(n, normalize(F.camera_right)), dot(n, normalize(F.camera_up)), pixel_roughness(x)));
    g.b = half4(float4(mirror, sqrt(luminance(all)), log2(max(depth, 1e-6f)) * 0.1f, seen));
    g.c = half4(float4(float(to_log(float4(luminance(network_sun(F, px)) * e)).x), depth > 0.0f ? 1.0f : 0.0f, 0.0f, 0.0f));
    return g;
}

// The network's input for a traced pixel, and what tells the pixel apart for the filter by its guides alone.
struct Told { half4 pixel[TOLD]; half4 alike[2]; };
// The weights for the latter: a column for each number of the guides, first for the one group and then for the other.
struct GuideWeights { half4 column[20]; };
GuideWeights guide_weights(FRAME, uint at) {
    GuideWeights w;
    UNROLL for (int i = 0; i < 20; i++) w.column[i] = load_half4(F.weights, at + uint(i % 10 + i / 10 * 12));
    return w;
}
Told tell(FRAME, uint2 q, GuideWeights w) {
    float e = F.state[0].exposure;
    float4 now = network_light(F, q), was = tex_read(F.quick, q);
    float frames = tex_read(F.spread, q).x;
    Guides g = guides_at(F, q, now.a);
    float3 raw = put_together(F, q, now) * e;
    float2 there = (float2(q) + 0.5f) / F.size + tex_read(F.motion, q).xy;
    float4 past = F.reset == 0u && all(there > 0.0f) && all(there < 1.0f) ? tex_clamp(F.linear_before, there) : float4(0.0f);
    float found = past.a > 0.0f ? 1.0f : 0.0f;
    past *= found * e;
    half4 a = to_log(float4(now.rgb * e, 0.0f)), b = to_log(float4(was.rgb * e, clamp(tex_read(F.specular_distance, q).x, 0.0f, 1000.0f)));
    raw /= 1.0f + max3(raw);
    past.rgb /= 1.0f + max3(past.rgb);
    Told told;
    told.pixel[0] = half4(a.xyz, b.x);
    told.pixel[1] = half4(b.yz, half2(float2(was.a, frames / PLAIN_FRAMES)));
    told.pixel[2] = half4(half(frames > 1.0f ? 1.0f : 0.0f), g.a.xyz);
    told.pixel[3] = half4(g.a.w, g.b.xyz);
    told.pixel[4] = half4(g.b.w, g.c.xy, b.w);
    told.pixel[5] = half4(half3(raw), half(past.r));
    told.pixel[6] = half4(half2(past.gb), half2(float2(log2(1.0f + length(tex_read(F.motion, q).xy * F.size)) * 0.25f, found)));
    UNROLL for (int o = 0; o < 2; o++) {
        int k = o * 10;
        told.alike[o] = w.column[k] * g.a.x + w.column[k + 1] * g.a.y + w.column[k + 2] * g.a.z + w.column[k + 3] * g.a.w;
        told.alike[o] += w.column[k + 4] * g.b.x + w.column[k + 5] * g.b.y + w.column[k + 6] * g.b.z + w.column[k + 7] * g.b.w;
        told.alike[o] += w.column[k + 8] * g.c.x + w.column[k + 9] * g.c.y;
    }
    return told;
}
// Four traced pixels fold into one, and this is what the network kept there in the last frame, which moves with the picture.
struct Kept { half4 all[KEPT]; };
Kept kept_at(FRAME, int2 size, int2 here) {
    Kept kept;
    UNROLL for (int i = 0; i < KEPT; i++) kept.all[i] = half4(0.0f);
    uint2 q = uint2(here) * 2u;
    if (F.reset != 0u || tex_read(F.spread, q).x <= 1.0f) return kept;
    float2 at = float2(here) + tex_read(F.past_place, q).xy * 0.5f, base = floor(at + 0.001f), u = saturate(at - base);
    for (int k = 0; k < 4; k++) {
        int2 from = int2(base) + int2(k & 1, k >> 1);
        if (any(from < 0) || any(from >= size)) continue;
        half share = half(((k & 1) != 0 ? u.x : 1.0f - u.x) * ((k >> 1) != 0 ? u.y : 1.0f - u.y));
        UNROLL for (int i = 0; i < KEPT; i++) kept.all[i] += load_half4(F.kept_before, map_place(0u, size, i, from)) * share;
    }
    return kept;
}

// Writes the network's input as groups of the map `push.c`, which has one pixel for four traced ones. `push.a` is where the
// weights of the guides are.
KERNEL(learn_tell) {
    int2 size = level_size(F, 0u), here = int2(px) / 2;
    if (any(here >= size)) return;
    // At an odd edge the last pixels count twice.
    uint2 q = min(px, uint2(F.size) - 1u);
    Told told = tell(F, q, guide_weights(F, push.a));
    int part = int(px.x & 1u) + int(px.y & 1u) * 2;
    if (part == 0) {
        Kept kept = kept_at(F, size, here);
        UNROLL for (int i = 0; i < KEPT; i++) store_half4(F.maps, map_place(push.c, size, 4 * TOLD + i, here), kept.all[i]);
    }
    UNROLL for (int i = 0; i < TOLD; i++) store_half4(F.maps, map_place(push.c, size, part * TOLD + i, here), told.pixel[i]);
    if (any(px != q)) return;
    UNROLL for (int o = 0; o < 2; o++) store_half4(F.alike, pixel_index(F, q) * 2u + uint(o), told.alike[o]);
}

// A layer that looks at three by three pixels of the one before. `push.a` is where its weights are, `push.b` and `push.c` the
// maps it reads and writes, and `push.d` the level of the one it writes. A thread makes PART groups of numbers for TILE by TILE
// pixels, which share the weights it loads. Which groups is in the upper bits of `push.d`.
#define LAYER(name, FROM, TO, STRIDE, TILE, PART) \
KERNEL(name) { \
    const int WIDE = (TILE - 1) * STRIDE + 3, part = int(push.d >> 8u) * PART; \
    DEVICE_PTR(half4) maps = F.maps; \
    int2 size = level_size(F, push.d & 255u), size_from = level_size(F, (push.d & 255u) - uint(STRIDE - 1)), first = int2(px) * TILE; \
    if (any(first >= size)) return; \
    DEVICE_PTR(half4) weights = F.weights; \
    half4 sum[TILE * TILE * PART], v[((TILE - 1) * STRIDE + 3) * ((TILE - 1) * STRIDE + 3)]; \
    UNROLL for (int p = 0; p < TILE * TILE; p++) { UNROLL for (int o = 0; o < PART; o++) sum[p * PART + o] = load_half4(weights, push.a + uint(o)); } \
    uint w = push.a + uint(PART); \
    for (int i = 0; i < FROM; i++) { \
        UNROLL for (int k = 0; k < WIDE * WIDE; k++) { \
            int2 q = first * STRIDE + int2(k % WIDE - 1, k / WIDE - 1); \
            bool out_ = any(q < 0) || any(q >= size_from); \
            v[k] = out_ ? half4(0.0f) : load_half4(maps, map_place(push.b, size_from, i, q)); \
        } \
        UNROLL for (int t = 0; t < 9; t++) { \
            UNROLL for (int o = 0; o < PART; o++) { \
                uint at = w + uint(o * 4); \
                Pair m = load_pair(weights, at), n = load_pair(weights, at + 2u); \
                UNROLL for (int p = 0; p < TILE * TILE; p++) { \
                    half4 x = v[((p / TILE) * STRIDE + t / 3) * WIDE + (p % TILE) * STRIDE + t % 3]; \
                    sum[p * PART + o] += m.a * x.x + m.b * x.y + n.a * x.z + n.b * x.w; \
                } \
            } \
            w += uint(PART * 4); \
        } \
    } \
    UNROLL for (int p = 0; p < TILE * TILE; p++) { \
        int2 q = first + int2(p % TILE, p / TILE); \
        if (any(q >= size)) continue; \
        UNROLL for (int o = 0; o < PART; o++) store_half4(maps, map_place(push.c, size, part + o, q), max(sum[p * PART + o], half4(0.0f))); \
    } \
}

// Adds a layer of half the size, through weights for single pixels, to the one of `push.d` that was kept from the way down:
// it is at `push.c`, and the sum takes its place. A thread makes the four pixels that lie in one of the smaller layer.
#define RISE(name, FROM, TO) \
KERNEL(name) { \
    int2 size = level_size(F, push.d), size_from = level_size(F, push.d + 1u); \
    if (any(int2(px) >= size_from)) return; \
    DEVICE_PTR(half4) weights = F.weights; \
    DEVICE_PTR(half4) maps = F.maps; \
    uint w = push.a; \
    half4 sum[TO]; \
    UNROLL for (int o = 0; o < TO; o++) sum[o] = load_half4(weights, w + uint(o)); \
    w += uint(TO); \
    for (int i = 0; i < FROM; i++) { \
        half4 x = load_half4(maps, map_place(push.b, size_from, i, int2(px))); \
        UNROLL for (int o = 0; o < TO; o++) { \
            Pair m = load_pair(weights, w), n = load_pair(weights, w + 2u); \
            sum[o] += m.a * x.x + m.b * x.y + n.a * x.z + n.b * x.w; \
            w += 4u; \
        } \
    } \
    UNROLL for (int p = 0; p < 4; p++) { \
        int2 q = int2(px) * 2 + int2(p & 1, p >> 1); \
        if (any(q >= size)) continue; \
        UNROLL for (int o = 0; o < TO; o++) { uint to = map_place(push.c, size, o, q); store_half4(maps, to, max(sum[o] + load_half4(maps, to), half4(0.0f))); } \
    } \
}

// A layer that looks at single pixels. Like `LAYER` otherwise, and nothing below LEAST comes out.
#define POINT(name, FROM, TO, LEAST) \
KERNEL(name) { \
    int2 size = level_size(F, push.d & 255u), first = int2(px) * 4; \
    if (any(first >= size)) return; \
    DEVICE_PTR(half4) weights = F.weights; \
    DEVICE_PTR(half4) maps = F.maps; \
    int part = int(push.d >> 8u) * 2; \
    half4 sum[32]; \
    UNROLL for (int k = 0; k < 32; k++) sum[k] = load_half4(weights, push.a + uint(k & 1)); \
    uint w = push.a + 2u; \
    for (int i = 0; i < FROM; i++) { \
        half4 v[16]; \
        UNROLL for (int p = 0; p < 16; p++) v[p] = load_half4(maps, map_place(push.b, size, i, min(first + int2(p % 4, p / 4), size - 1))); \
        UNROLL for (int o = 0; o < 2; o++) { \
            Pair m = load_pair(weights, w), n = load_pair(weights, w + 2u); \
            w += 4u; \
            UNROLL for (int p = 0; p < 16; p++) { half4 x = v[p]; sum[p * 2 + o] += m.a * x.x + m.b * x.y + n.a * x.z + n.b * x.w; } \
        } \
    } \
    UNROLL for (int p = 0; p < 16; p++) { \
        int2 q = first + int2(p % 4, p / 4); \
        if (any(q >= size)) continue; \
        UNROLL for (int o = 0; o < 2; o++) store_half4(maps, map_place(push.c, size, part + o, q), max(sum[p * 2 + o], half4(LEAST))); \
    } \
}

POINT(learn_first, (4 * TOLD + KEPT), 8, 0.0f)
POINT(learn_last, 8, (4 * SAID + KEPT), -1000.0f)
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

// The network's output for a traced pixel.
//
// The first two of its groups are what the pixel has in common with others, behind the shares of the new light. Then
// come how much that counts in the steps of the filter, the same for the sun's visibility, the pixel's own share, the worth of the
// past picture in each quarter of the pixel, and the room for it: as a part of how much the new pixels differ, and as such.
struct Said { half4 pixel[SAID]; };

// Writes it down for the filter, and mixes the new light into the old by it.
void heed(FRAME, uint2 px, Said said) {
    float4 now = network_light(F, px), was = tex_read(F.quick, px);
    uint at = pixel_index(F, px), to = at * 3u;
    store_half4(F.alike, at * 2u, load_half4(F.alike, at * 2u) + half4(said.pixel[0].zw, said.pixel[1].xy));
    store_half4(F.alike, at * 2u + 1u, load_half4(F.alike, at * 2u + 1u) + half4(said.pixel[1].zw, said.pixel[2].xy));
    store_half4(F.said, to, exp(clamp(half4(said.pixel[2].zw, said.pixel[3].xy), half4(-8.0f), half4(8.0f))));
    store_half4(F.said, to + 1u, exp(half4(clamp(said.pixel[3].z, half(-8.0f), half(8.0f)) + half(2.0f), clamp(said.pixel[5].w, half(-4.0f), half(6.0f)) - half(6.0f), clamp(said.pixel[4].x, half(-8.0f), half(3.0f)), clamp(said.pixel[5].y, half(-4.0f), half(4.0f)))));
    store_half4(F.said, to + 2u, exp(clamp(half4(said.pixel[4].yzw, said.pixel[5].x), half4(-6.0f), half4(4.0f))));
    float frames = tex_read(F.spread, px).x;
    float2 share = float2(1.0f);
    if (frames > 1.0f) share = 1.0f / (1.0f + exp(-float2(said.pixel[0].xy)) * (frames - 1.0f));
    tex_write(F.soft_a_out, px, float4(mix(was.rgb, now.rgb, share.x), mix(was.a, now.a, share.y)));
}
half4 to_keep(half4 v) { return tanh(clamp(v, half4(-9.0f), half4(9.0f))); }

// `push.b` is the map that the network wrote last.
KERNEL(learn_heed) {
    int2 size = level_size(F, 0u), here = int2(px) / 2;
    int part = int(px.x & 1u) + int(px.y & 1u) * 2;
    Said said;
    UNROLL for (int i = 0; i < SAID; i++) said.pixel[i] = load_half4(F.maps, map_place(push.b, size, KEPT + part * SAID + i, here));
    if (part == 0) {
        UNROLL for (int i = 0; i < KEPT; i++) store_half4(F.kept, map_place(0u, size, i, here), to_keep(load_half4(F.maps, map_place(push.b, size, i, here))));
    }
    heed(F, px, said);
}

// One step of the filter, whose reach doubles each time. `push.a` is its number.
KERNEL(learned_soften) {
    bool even = (push.a & 1u) == 0u;
    float4 own = even ? tex_read(F.soft_a, px) : tex_read(F.soft_b, px);
    float depth = tex_read(F.depth, px).x;
    float4 result = float4(0.0f);
    if (depth > 0.0f) {
        int far_ = int(1u << push.a);
        DEVICE_PTR(half4) alike = F.alike;
        uint at = pixel_index(F, px);
        Pair own_alike = load_pair(alike, at * 2u);
        float4 counts = float4(load_half4(F.said, at * 3u)), more = float4(load_half4(F.said, at * 3u + 1u));
        float count = push.a == 0u ? counts.x : push.a == 1u ? counts.y : push.a == 2u ? counts.z : counts.w;
        float3 n = tex_read(F.normal, px).xyz, p = place_at(F, float2(px), depth);
        float wide = 1.0f / ((F.near / depth * F.pixel_angle * 2.0f + 0.001f) * float(far_));
        float3 sum = own.rgb * more.z;
        float weight = more.z, seen = own.a, weight_seen = 1.0f;
        UNROLL for (int k = 0; k < 9; k++) {
            int i = k % 3 - 1, j = k / 3 - 1;
            int2 q = int2(px) + int2(i, j) * far_;
            if (k == 4 || !inside(F, q)) continue;
            float there = tex_read(F.depth, uint2(q)).x;
            if (there <= 0.0f) continue;
            float w = (i == 0 ? 1.0f : 0.5f) * (j == 0 ? 1.0f : 0.5f), off = dot(place_at(F, float2(q), there) - p, n) * wide;
            Pair other = load_pair(alike, pixel_index(F, uint2(q)) * 2u);
            float4 c = even ? tex_read(F.soft_a, uint2(q)) : tex_read(F.soft_b, uint2(q)), da = float4(other.a - own_alike.a), db = float4(other.b - own_alike.b);
            float apart = dot(da, da) + dot(db, db), wl = w * exp(-off * off - apart * count);
            sum += c.rgb * wl;
            weight += wl;
            if (push.a < 2u) {
                float ws = w * exp(-off * off - apart * more.x);
                seen += c.a * ws;
                weight_seen += ws;
            }
        }
        result = float4(sum / max(weight, 1e-6f), seen / weight_seen);
    }
    if (push.a == 4u) tex_write(F.light_out, px, result);
    else if (even) tex_write(F.soft_b_out, px, result);
    else tex_write(F.soft_a_out, px, result);
}

KERNEL(learned_join) { tex_write(F.clean_out, px, float4(put_together(F, px, tex_read(F.light, px)), 1.0f)); }

// Like `enlarge`, with the worth of the past picture and the room for it from the network's output.
KERNEL(learned_enlarge) {
    float2 uv = (float2(px) + 0.5f) / F.size_out, traced = uv * F.size;
    Around c = look_around(F, traced - F.jitter - 0.5f);
    uint2 in_ = min(uint2(traced), uint2(F.size) - 1u), part = uint2(fract(traced) * 2.0f);
    uint at = pixel_index(F, in_) * 3u;
    float4 worths = float4(load_half4(F.said, at + 2u)), more = float4(load_half4(F.said, at + 1u));
    float worth = part.y == 0u ? (part.x == 0u ? worths.x : worths.y) : (part.x == 0u ? worths.z : worths.w);
    float2 was = uv + tex_read(F.motion, uint2(c.nearest)).xy;
    float4 past = float4(0.0f);
    if (F.reset == 0u && all(was > 0.0f) && all(was < 1.0f)) past = past_picture(F, was);
    float3 out_ = c.wide;
    if (past.a > 0.0f) {
        float3 room = c.deviation * more.w + more.y, edge = c.deviation * 0.5f * more.w + more.y;
        float3 held = min(max(to_ycocg(squeeze(F, past.rgb)), max(c.mean - room, c.low - edge)), min(c.mean + room, c.high + edge));
        out_ = mix(held, c.sharp, c.confident / (worth + c.confident));
    }
    tex_write(F.linear_out, px, float4(min(unsqueeze(F, max(from_ycocg(out_), float3(0.0f))), float3(60000.0f)), 1.0f));
}
