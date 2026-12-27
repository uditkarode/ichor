// From light to a picture: exposure, tone mapping and grading.

#define EXPOSURE_BINS 128
#define EXPOSURE_MIN -20.0f
#define EXPOSURE_MAX 14.0f

// AgX by Troy Sobotka, in the fit by Benjamin Wrensch (MIT).
float3 agx(float3 c) {
    c = float3(dot(c, float3(0.842479062253094f, 0.0784335999999992f, 0.0792237451477643f)),
               dot(c, float3(0.0423282422610123f, 0.878468636469772f, 0.0791661274605434f)),
               dot(c, float3(0.0423756549057051f, 0.0784336f, 0.879142973793104f)));
    c = saturate((log2(max(c, float3(1e-10f))) + 12.47393f) / 16.5f);
    float3 x2 = c * c, x4 = x2 * x2;
    return 15.5f * x4 * x2 - 40.14f * x4 * c + 31.96f * x4 - 6.868f * x2 * c + 0.4298f * x2 + 0.1191f * c - 0.00232f;
}
float3 agx_out(float3 c) {
    return float3(dot(c, float3(1.19687900512017f, -0.0980208811401368f, -0.0990297440797205f)),
                  dot(c, float3(-0.0528968517574562f, 1.15190312990417f, -0.0989611768448433f)),
                  dot(c, float3(-0.0529716355144438f, -0.0980434501171241f, 1.15107367264116f)));
}

// Light as the numbers of a screen.
float3 develop(FRAME, float3 c) {
    c = agx(c / float3(F.state[0].white) * F.state[0].exposure);
    // More contrast and color than the neutral look.
    c = pow(max(c, float3(0.0f)), float3(F.contrast));
    c = mix(float3(luminance(c)), c, F.saturation);
    return saturate(agx_out(c));
}

#define VIEW_INPUT 0u
#define VIEW_DEPTH 1u
#define VIEW_NORMAL 2u
#define VIEW_DIFFUSE 3u
#define VIEW_SPECULAR 4u
#define VIEW_ROUGHNESS 5u
#define VIEW_MOTION 6u
#define VIEW_COPIES 7u
#define VIEW_REACH 8u
#define VIEW_AVERAGE 9u

// Shows something the picture is made of, `push.a`, in its place.
KERNEL(show_view) {
    float2 uv = (float2(px) + 0.5f) / F.size_out;
    uint2 at = min(uint2(uv * F.size), uint2(F.size) - 1u);
    float3 c = float3(0.0f);
    if (push.a == VIEW_INPUT) c = develop(F, tex_read(F.color, at).rgb);
    if (push.a == VIEW_DEPTH) c = float3(saturate(log2(max(F.near / max(tex_read(F.depth, at).x, 1e-6f), 0.1f)) * 0.1f + 0.3f));
    if (push.a == VIEW_NORMAL) c = tex_read(F.normal, at).xyz * 0.5f + 0.5f;
    if (push.a == VIEW_DIFFUSE) c = sqrt(tex_read(F.diffuse, at).rgb);
    if (push.a == VIEW_SPECULAR) c = sqrt(tex_read(F.specular, at).rgb);
    if (push.a == VIEW_ROUGHNESS) c = float3(tex_read(F.roughness, at).x);
    if (push.a == VIEW_MOTION) c = float3(abs(tex_read(F.motion, at).xy) * F.size * 0.1f, 0.0f);
    if (push.a == VIEW_COPIES) c = float3(tex_read(F.copies, at).x);
    if (push.a == VIEW_REACH) c = float3(saturate(log2(max(tex_read(F.specular_distance, at).x, 0.01f)) * 0.08f + 0.5f));
    if (push.a == VIEW_AVERAGE) { float4 sum = tex_read(F.accumulated, px); c = develop(F, sum.rgb / max(sum.a, 1.0f)); }
    tex_write(F.display_out, px, float4(saturate(c), 1.0f));
}

// Adds up the traced images before the denoiser, whose average shows what the paths get wrong.
KERNEL(add_input) {
    uint2 at = min(uint2((float2(px) + 0.5f) / F.size_out * F.size), uint2(F.size) - 1u);
    float4 before = F.sample_index == 0u ? float4(0.0f) : tex_read(F.accumulated, px);
    tex_write(F.accumulated, px, before + float4(tex_read(F.color, at).rgb, 1.0f));
}

KERNEL_LINE(exposure_clear) { F.histogram[px.x] = 0u; }

KERNEL(exposure_count) {
    // Every second pixel in both directions, weighted towards the middle of the picture.
    uint2 at = px * 2u;
    float2 size = tex_size(F.linear);
    if (any(float2(at) >= size)) return;
    float l = luminance(tex_clamp(F.linear, (float2(at) + 0.5f) / size).rgb);
    float2 c = (float2(at) + 0.5f) / size - 0.5f;
    uint w = uint(1.0f + 7.0f * exp(-6.0f * dot(c, c)));
    int bin = clamp(int((log2(max(l, 1e-7f)) - EXPOSURE_MIN) / (EXPOSURE_MAX - EXPOSURE_MIN) * float(EXPOSURE_BINS)), 0, EXPOSURE_BINS - 1);
    atomic_add(F.histogram[bin], w);
}

// The average of the middle of the histogram, so neither deep shadow nor lamps decide.
KERNEL_LINE(exposure_resolve) {
    // Eyes get used to the color of the light, but only in part.
    float3 mean = max(tex_clamp(F.bloom_levels[5].t, float2(0.5f)).rgb, float3(1e-7f));
    // By day the light itself says what is white, however much blue sky or brick is in the picture.
    float3 day = float3(F.state[0].sun) * max(F.sun_direction.y, 0.0f) * F.state[0].sunny + PI * float3(F.state[0].above);
    mean = mix(mean, day * (luminance(mean) / luminance(day)), 0.7f * saturate(luminance(day) * 0.1f / luminance(mean)));
    float3 white = clamp(pow(mean / luminance(mean), float3(0.3f)), float3(0.6f), float3(1.6f));
    white /= luminance(white);
    F.state[0].white = packed_float3(F.reset != 0u ? white : mix(float3(F.state[0].white), white, 1.0f - exp(-F.delta_time * 2.0f)));
    float total = 0.0f;
    for (int i = 0; i < EXPOSURE_BINS; i++) total += float(F.histogram[i]);
    float low = total * 0.45f, high = total * 0.92f, seen = 0.0f, sum = 0.0f, weight = 0.0f;
    for (int i = 0; i < EXPOSURE_BINS; i++) {
        float n = float(F.histogram[i]), take = max(0.0f, min(seen + n, high) - max(seen, low));
        seen += n;
        sum += take * (EXPOSURE_MIN + (float(i) + 0.5f) / float(EXPOSURE_BINS) * (EXPOSURE_MAX - EXPOSURE_MIN));
        weight += take;
    }
    float ev = weight > 0.0f ? sum / weight : 0.0f;
    // Eyes keep some of the night dark: the target follows the scene only in part, down to where they are fully used to it.
    float target_ = 0.15f * exp2(-max(ev, -7.0f) * 0.8f - min(ev + 7.0f, 0.0f) * 0.96f + F.exposure_bias);
    float now = F.state[0].exposure;
    if (F.fixed_exposure > 0.0f) { F.state[0].exposure = F.fixed_exposure; return; }
    float speed = F.reset != 0u || !(now > 0.0f) ? 1.0f : 1.0f - exp(-F.delta_time * (target_ < now ? 3.0f : 1.5f));
    F.state[0].exposure = exp2(mix(log2(max(F.reset != 0u || !(now > 0.0f) ? target_ : now, 1e-9f)), log2(target_), speed));
}

// Brightens what lies among dark things and dims what lies among bright ones, as eyes do when they look around.
float local_exposure(FRAME, float2 uv) {
    float around = luminance(tex_clamp(F.bloom_levels[3].t, uv).rgb) * 0.4f + luminance(tex_clamp(F.bloom_levels[4].t, uv).rgb) * 0.6f;
    return clamp(pow(max(around * F.state[0].exposure, 1e-6f) / 0.18f, -F.local), 0.4f, 2.0f);
}

KERNEL(tonemap) {
    float2 uv = (float2(px) + 0.5f) / tex_size(F.linear);
    float3 c = develop(F, mix(tex_clamp(F.linear, uv).rgb, tex_clamp(F.bloom_levels[0].t, uv).rgb, F.bloom) * local_exposure(F, uv));
    uint rng = random_seed(px, F.frame, 5u);
    c += (random(rng) + random(rng) - 1.0f) / 255.0f;
    tex_write(F.display_out, px, float4(c, 1.0f));
}
