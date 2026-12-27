// From light to a picture: exposure, tone mapping and grading.

#define EXPOSURE_BINS 128
#define EXPOSURE_MIN -20.0f
#define EXPOSURE_MAX 14.0f

float3 linear_to_screen(float3 c) {
    float3 low = c * 12.92f, high = 1.055f * pow(max(c, float3(1e-6f)), float3(1.0f / 2.4f)) - 0.055f;
    return float3(c.x < 0.0031308f ? low.x : high.x, c.y < 0.0031308f ? low.y : high.y, c.z < 0.0031308f ? low.z : high.z);
}

// From light, with 0.18 as a middle gray, to the numbers of a screen, as the pictures of cameras do it: steep in the
// middle, a long shoulder and a short toe.
float3 film(FRAME, float3 c) {
    float steep = F.state[0].contrast;
    // Strong colors take part of their light over to the other two, so that bright lamps go to white and not to a flat color.
    c = mix(max(c, float3(0.0f)), float3(luminance(c)), 0.1f);
    float3 each = pow(c, float3(steep));
    each = each / (each + pow(0.18f, steep) * (1.0f / 0.18f - 1.0f));
    each = each * each / (each + 0.0025f);
    // A curve for each color turns skin in the sun yellow. Warm colors keep their hue: the strongest and the weakest of the
    // three follow the curve, and the one between keeps its place. A blue sky drifts to cyan, as it does in photographs.
    float low = min(c.x, min(c.y, c.z)), wide = max(max3(c) - low, 1e-6f), dark = min(each.x, min(each.y, each.z));
    float3 kept = dark + (max3(each) - dark) * ((c - low) / wide);
    c = mix(each, kept, saturate(0.5f + 0.5f * (c.x - c.z) / wide));
    c = mix(float3(luminance(c)), c, F.saturation / 0.9f);
    return linear_to_screen(saturate(c));
}
float3 develop(FRAME, float3 c) { return film(F, c / float3(F.state[0].white) * F.state[0].exposure); }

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

// Adds up the traced images before the denoiser, whose average shows what the paths get wrong. With a `push.a` of 1 it adds up
// those after it.
KERNEL(add_input) {
    uint2 at = min(uint2((float2(px) + 0.5f) / F.size_out * F.size), uint2(F.size) - 1u);
    float4 before = F.sample_index == 0u ? float4(0.0f) : tex_read(F.accumulated, px);
    float4 fog = tex_read(F.overlay, at);
    float3 now = push.a == 1u ? tex_read(F.linear, px).rgb : tex_read(F.color, at).rgb * (1.0f - fog.a) + fog.rgb;
    tex_write(F.accumulated, px, before + float4(now, 1.0f));
}

KERNEL_LINE(exposure_clear) { F.histogram[px.x] = 0u; }

KERNEL(exposure_count) {
    // Every fourth pixel in both directions, with more weight in the middle of the picture and on what the lens is
    // focused on, so that a face in the sun is not lost before a dark wall.
    uint2 at = px * 4u + 1u;
    float2 size = tex_size(F.linear);
    if (any(float2(at) >= size)) return;
    float l = luminance(tex_clamp(F.linear, (float2(at) + 0.5f) / size).rgb);
    float2 c = (float2(at) + 0.5f) / size - 0.5f;
    float focus = F.state[0].focus, off = focus > 0.0f ? (tex_clamp(F.depth, c + 0.5f).x / F.near / focus - 1.0f) * 4.0f : 9.0f;
    uint w = uint((4.0f + 6.0f * exp(-6.0f * dot(c, c))) * (1.0f + 2.5f * exp(-off * off)));
    int bin = clamp(int((log2(max(l, 1e-7f)) - EXPOSURE_MIN) / (EXPOSURE_MAX - EXPOSURE_MIN) * float(EXPOSURE_BINS)), 0, EXPOSURE_BINS - 1);
    atomic_add(F.histogram[bin], w);
}

// The color of the light on what the camera looks at, with a luminance of one: what comes from the surfaces over their own color.
float3 light_color(FRAME) {
    float3 sum = float3(0.0f);
    for (int i = 0; i < 16 * 9; i++) {
        float2 uv = (float2(float(i % 16), float(i / 16)) + 0.5f) / float2(16.0f, 9.0f);
        // `shade` has made the guide darker by its fourth number.
        float4 guide = tex_clamp(F.diffuse, uv);
        float3 own = guide.rgb / max(guide.a, 1e-3f);
        if (min(own.x, min(own.y, own.z)) < 0.01f) continue;
        float3 l = tex_clamp(F.bloom_levels[2].t, uv).rgb / own;
        float bright = luminance(l);
        // Every surface counts the same, however much light is on it, so a picture mostly of shade is balanced for shade.
        if (bright > 0.0f) sum += l / bright;
    }
    float bright = luminance(sum);
    return bright > 0.0f ? sum / bright : float3(1.0f);
}

// The green of light that glows, over the root of its red times its blue, by the logarithm of the root of red over blue.
float glow_tint(float warm) { return warm > 0.0f ? 0.21f * warm * warm : 0.25f * warm; }
// What a camera takes for white. Shade becomes neutral, while the light of lamps and of a low sun stays warm. A tint
// towards green or magenta goes away in full, as when warm lamps mix with a blue sky, and then all of it moves a little
// to magenta: dark and middle tones of photographs have hues of 10 to 30 degrees.
float3 camera_white(float3 light, float balance) {
    float3 l = log(light);
    float warm = 0.5f * (l.x - l.z), tint = l.y - 0.5f * (l.x + l.z) - glow_tint(warm), kept = warm * (warm < 0.0f ? balance : balance * 0.5f);
    return exp(float3(kept, glow_tint(kept) + tint * balance + 0.07f, -kept));
}

// Exposes in part for the average of the picture and in part for its light parts, which in photographs of streets are about
// equally bright, by day, in shade and in rain.
KERNEL_LINE(exposure_resolve) {
    float3 light = light_color(F);
    float3 white = camera_white(clamp(light, float3(0.1f), float3(8.0f)), F.balance);
    white /= luminance(white);
    if (luminance(F.fixed_white) > 0.0f) white = F.fixed_white;
    F.state[0].white = packed_float3(F.reset != 0u || luminance(F.fixed_white) > 0.0f ? white : mix(float3(F.state[0].white), white, 1.0f - exp(-F.delta_time * 2.0f)));
    float total = 0.0f;
    for (int i = 0; i < EXPOSURE_BINS; i++) total += float(F.histogram[i]);
    float low = total * 0.1f, high = total * 0.95f, seen = 0.0f, sum = 0.0f, weight = 0.0f, bright = EXPOSURE_MIN;
    for (int i = 0; i < EXPOSURE_BINS; i++) {
        float n = float(F.histogram[i]), take = max(0.0f, min(seen + n, high) - max(seen, low));
        float stop = EXPOSURE_MIN + (float(i) + 0.5f) / float(EXPOSURE_BINS) * (EXPOSURE_MAX - EXPOSURE_MIN);
        seen += n;
        sum += take * stop;
        weight += take;
        if (take > 0.0f) bright = stop;
    }
    float ev = weight > 0.0f ? sum / weight : 0.0f;
    // Cameras give flat scenes more contrast and hold it back between sun and shade.
    float steep = F.contrast * clamp(pow(2.8f / max(bright - ev, 1.0f), 0.35f), 0.95f, 1.25f), fast = 1.0f - exp(-F.delta_time * 2.0f);
    F.state[0].contrast = F.reset != 0u ? steep : mix(F.state[0].contrast, steep, fast);
    float target_ = exp2(mix(-2.7f - ev, 0.1f - bright, 0.5f) + F.exposure_bias);
    // Night stays darker than day: below the light of a day in shade the target follows only in part.
    target_ *= exp2(clamp(ev, -8.0f, 0.0f) * 0.1f);
    float now = F.state[0].exposure;
    F.state[0].exposure_before = now;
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
    float2 size = tex_size(F.linear), uv = (float2(px) + 0.5f) / size, from_middle = (uv - 0.5f) * 2.0f;
    float gain = F.state[0].exposure * local_exposure(F, uv);
    // The camera turns up the amplifier once a sixtieth of a second at an open lens is not enough light. The noise that
    // comes with it makes it sharpen less.
    float amplify = clamp(gain / 3.0f, 1.0f, 8.0f);
    // Glass blurs the finest detail and cameras sharpen it again. Four reads between pixels are a blur of three by three;
    // the difference to it is taken in about the steps of a screen, so that bright edges get no dark lines.
    float2 d = float2(0.4f) / size, e = float2(d.x, -d.y);
    float4 seen = through_lens(F, px, uv);
    float3 c = seen.rgb;
    if (F.sharpness != 0.0f && seen.a < 1.0f) {
        float3 soft = (tex_clamp(F.linear, uv + d).rgb + tex_clamp(F.linear, uv - d).rgb + tex_clamp(F.linear, uv + e).rgb + tex_clamp(F.linear, uv - e).rgb) * 0.25f;
        float middle = 0.18f / F.state[0].exposure, now = sqrt(luminance(c) / middle), around = sqrt(luminance(soft) / middle);
        float step_ = clamp((now - around) * F.sharpness * 2.0f * (1.0f - seen.a) / sqrt(amplify), -0.15f, 0.15f) * max(around, 0.05f) / (max(around, 0.05f) + 0.1f);
        float target_ = max(now + step_, 0.3f * now);
        c = F.sharpness > 0.0f ? c * (target_ * target_ / max(now * now, 1e-6f)) : mix(c, soft, -F.sharpness);
    }
    if (F.rain > 0.0f) c = lay_rain(F, px, c);
    c = mix(c, tex_clamp(F.bloom_levels[0].t, uv).rgb, F.bloom);
    // The fourth power of the cosine to the axis.
    float3 along = F.camera_right * from_middle.x - F.camera_up * from_middle.y;
    c *= pow(1.0f + dot(along, along), -2.0f * F.vignette);
    c *= gain / float3(F.state[0].white);
    // The count of electrons in a pixel varies by its root, and reading them out adds some.
    uint rng = random_seed(px, F.frame, 5u);
    float electrons = 100000.0f / amplify;
    float3 noise = float3(random(rng) + random(rng), random(rng) + random(rng), random(rng) + random(rng)) - 1.0f;
    noise = mix(float3((noise.x + noise.y + noise.z) * 0.577f), noise, 0.4f) * 2.45f;
    c = max(c + noise * sqrt(max(c, float3(0.0f)) / electrons + 9.0f / (electrons * electrons)) * F.grain, float3(0.0f));
    c = film(F, c) + (random(rng) + random(rng) - 1.0f) / 255.0f;
    tex_write(F.display_out, px, float4(c, 1.0f));
}
