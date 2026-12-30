// From light to a picture: exposure, tone mapping and grading.

#define EXPOSURE_BINS 128
#define EXPOSURE_MIN -20.0f
#define EXPOSURE_MAX 14.0f

float3 linear_to_screen(float3 c) {
    float3 low = c * 12.92f, high = 1.055f * pow(max(c, float3(1e-6f)), float3(1.0f / 2.4f)) - 0.055f;
    return float3(c.x < 0.0031308f ? low.x : high.x, c.y < 0.0031308f ? low.y : high.y, c.z < 0.0031308f ? low.z : high.z);
}

// From light, with 0.18 as a middle gray, to the numbers of a screen, as the pictures of cameras do it: steep in the
// middle, a long shoulder that reaches white in the end, and a short toe.
#define FILM_WHITE 1.05f
float3 film(FRAME, float3 c) {
    float steep = F.state[0].contrast;
    // Strong colors take part of their light over to the other two, so that bright lamps go to white and not to a flat color.
    c = mix(max(c, float3(0.0f)), float3(luminance(c)), 0.1f);
    float3 each = pow(c, float3(steep));
    each = FILM_WHITE * each / (each + pow(0.18f, steep) * (FILM_WHITE / 0.18f - 1.0f));
    each = each * each / (each + 0.0004f);
    // A curve for each color turns skin in the sun yellow. Warm colors keep half of their hue: the strongest and the weakest
    // of the three follow the curve, and the one between keeps its place. A blue sky drifts to cyan, as it does in photographs.
    float low = min(c.x, min(c.y, c.z)), wide = max(max3(c) - low, 1e-6f), dark = min(each.x, min(each.y, each.z));
    float3 kept = dark + (max3(each) - dark) * ((c - low) / wide);
    c = mix(each, kept, 0.5f * saturate(0.5f + 0.5f * (c.x - c.z) / wide));
    // Cold colors that are bright are less colorful in photographs.
    float bright = luminance(c), cold = saturate((max(c.y, c.z) - c.x) / max(max3(c), 1e-6f));
    c = mix(float3(bright), c, F.saturation * (1.0f - 0.2f * cold * smoothstep(0.01f, 0.12f, bright)));
    return linear_to_screen(saturate(c));
}
float3 develop_with(FRAME, float3 c, float exposure) { return film(F, c / float3(F.state[0].white) * exposure); }
float3 develop(FRAME, float3 c) { return develop_with(F, c, F.state[0].exposure); }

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

// Only an external upscaler gets the light of bright lamps separately.
float3 input_light(FRAME, uint2 at) {
    float3 c = tex_read(F.color, at).rgb;
    if (F.denoiser != DENOISER_OWN) c += tex_read(F.shine, at).rgb;
    return c;
}

// Shows something the picture is made of, `push.a`, in its place.
KERNEL(show_view) {
    float2 uv = (float2(px) + 0.5f) / F.size_out;
    uint2 at = min(uint2(uv * F.size), uint2(F.size) - 1u);
    float3 c = float3(0.0f);
    if (push.a == VIEW_INPUT) c = develop(F, input_light(F, at));
    if (push.a == VIEW_DEPTH) c = float3(saturate(log2(max(F.near / max(tex_read(F.depth, at).x, 1e-6f), 0.1f)) * 0.1f + 0.3f));
    if (push.a == VIEW_NORMAL) c = tex_read(F.normal, at).xyz * 0.5f + 0.5f;
    if (push.a == VIEW_DIFFUSE) c = sqrt(tex_read(F.diffuse, at).rgb);
    if (push.a == VIEW_SPECULAR) c = sqrt(tex_read(F.specular, at).rgb);
    if (push.a == VIEW_ROUGHNESS) c = float3(roughness_at(F, at));
    if (push.a == VIEW_MOTION) c = float3(abs(tex_read(F.motion, at).xy) * F.size * 0.1f, 0.0f);
    if (push.a == VIEW_COPIES && F.steady_light == 0u) c = float3(tex_read(F.glare, at).a * (1.0f / 255.0f));
    if (push.a == VIEW_REACH) c = float3(saturate(log2(max(reach_at(F, at), 0.01f)) * 0.08f + 0.5f));
    // Its frames may have had an exposure of their own.
    if (push.a == VIEW_AVERAGE) { float4 sum = tex_read(F.accumulated, px); c = develop_with(F, sum.rgb / max(sum.a, 1.0f), F.fixed_exposure > 0.0f ? F.fixed_exposure : F.state[0].exposure); }
    tex_write(F.display_out, px, float4(saturate(c), 1.0f));
}

// Adds up the traced images before the denoiser, whose average shows what the paths get wrong. With a `push.a` of 1 it adds up
// those after it.
KERNEL(add_input) {
    uint2 at = min(uint2((float2(px) + 0.5f) / F.size_out * F.size), uint2(F.size) - 1u);
    float4 before = F.sample_index == 0u ? float4(0.0f) : tex_read(F.accumulated, px);
    float4 fog = overlay_at(F, at);
    float3 now = push.a == 1u ? tex_read(F.linear, px).rgb : input_light(F, at) * (1.0f - fog.a) + fog.rgb;
    tex_write(F.accumulated, px, before + float4(now + tex_read(F.glare, at).rgb, 1.0f));
}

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
// Where there is little but sky, that says less, and white is that of daylight.
float4 white_sample(FRAME, uint i) {
    float2 uv = (float2(float(i % 16u), float(i / 16u)) + 0.5f) / float2(16.0f, 9.0f);
    float4 guide = tex_clamp(F.diffuse, uv), c = tex_clamp(F.bloom_levels[2].t, uv);
    // shade has made the guide darker by its fourth number.
    float3 own = guide.rgb / max(guide.a, 1e-3f);
    float least = min(own.x, min(own.y, own.z));
    float4 sample_ = float4(0.0f, 0.0f, 0.0f, max3(own) > 0.0f ? 1.0f / (16.0f * 9.0f) : 0.0f);
    if (least < 0.01f) return sample_;
    float3 l = c.rgb * (c.a / max(luminance(c.rgb), 1e-9f)) / own;
    float bright = luminance(l);
    // Strong light counts more, after Finlayson and Trezzi 2004, "Shades of Gray". So the sun decides where it shines on
    // more than a few things, and else the shade. What would be far brighter than white is a lamp. A surface that gives back
    // hardly any of one color, as red cloth does of blue, says little about how much of that is in the light.
    if (bright > 0.0f) sample_.rgb = l / bright * sq(min(bright * F.state[0].exposure, 4.0f)) * smoothstep(0.01f, 0.08f, least);
    return sample_;
}

// What a camera takes for white, where `day` is one in bright places and zero at night. Shade and sunlight become neutral. Of
// what is warmer than daylight, as a low sun is, a part stays, and so does most of the warmth of lamps at night. In a bright
// room no more than WARMEST stays, as eyes get used to its lamps and to the light from a wooden floor.
#define DAYLIGHT_WARM 0.27f
#define WARMEST 0.2f
float3 camera_white(float3 light, float balance, float day) {
    float3 l = log(light);
    float warm = 0.5f * (l.x - l.z), full = min(warm, DAYLIGHT_WARM * day), more = max(warm - full, 0.0f);
    float stays = mix(0.45f * more, WARMEST * (1.0f - exp(-0.6f / WARMEST * more)), day), taken = balance * (warm - stays);
    // The green that daylight and glowing things have, over the root of their red times their blue. What is found beyond that
    // is by day mostly the color of the things around. At night it is also what sky and lamps lack together.
    float green = mix(warm > 0.0f ? 0.21f * warm * warm : 0.25f * warm, 0.3f * warm, day);
    float beyond = mix(0.2f, 0.05f, day);
    green += clamp(l.y - 0.5f * (l.x + l.z) - green, -beyond, beyond);
    // Grays in photographs lean a little to magenta, at night more than by day.
    return exp(float3(taken, green * balance + mix(0.08f, 0.04f, day), -taken));
}

struct Meter {
    float4 colors[16 * 9];
    uint bins[EXPOSURE_BINS];
};
#ifndef __METAL_VERSION__
groupshared Meter meter;
#endif

// Exposes in part for the average of the picture and in part for its light parts, which in photographs of streets are about
// equally bright, by day, in shade and in rain. By day the average counts more, so that a sunlit wall leaves the shade light.
KERNEL_LINE(exposure_resolve) {
#ifdef __METAL_VERSION__
    threadgroup Meter meter;
#endif
    // One group gathers the grid and drains the histogram for next frame.
    for (uint i = px.x; i < 16u * 9u; i += 64u) meter.colors[i] = white_sample(F, i);
    for (uint i = px.x; i < EXPOSURE_BINS; i += 64u) {
        meter.bins[i] = F.histogram[i];
        F.histogram[i] = 0u;
    }
#ifdef __METAL_VERSION__
    threadgroup_barrier(mem_flags::mem_threadgroup);
#else
    GroupMemoryBarrierWithGroupSync();
#endif
    // Keep the same order of addition, including for very bright lights.
    if (px.x != 0u) return;
    float4 gathered = float4(0.0f);
    for (int i = 0; i < 16 * 9; i++) gathered += meter.colors[i];
    float level = luminance(gathered.rgb);
    float day = smoothstep(5.0f, 2.0f, log2(max(F.state[0].exposure, 1e-9f)));
    float3 light = level > 0.0f ? mix(float3(1.0f), gathered.rgb / level, smoothstep(0.05f, 0.4f, gathered.a)) : float3(1.0f);
    float3 white = camera_white(clamp(light, float3(0.1f), float3(8.0f)), F.balance, day);
    white /= luminance(white);
    if (luminance(F.fixed_white) > 0.0f) white = F.fixed_white;
    F.state[0].white = packed_float3(F.reset != 0u || luminance(F.fixed_white) > 0.0f ? white : mix(float3(F.state[0].white), white, 1.0f - exp(-F.delta_time * 4.0f)));
    float total = 0.0f, ev = 0.0f, bright = EXPOSURE_MIN;
    for (int i = 0; i < EXPOSURE_BINS; i++) total += float(meter.bins[i]);
    // In a room, what is behind the windows is far brighter than all else, and so are lamps. They may be white, so a second
    // round takes them for no more than twice as bright as the rest.
    for (int round = 0; round < (F.indoors > 0.0f ? 2 : 1); round++) {
        float low = total * 0.1f, high = total * 0.95f, seen = 0.0f, sum = 0.0f, weight = 0.0f;
        float most = round == 0 ? EXPOSURE_MAX : ev + mix(8.0f, 1.5f, F.indoors * day);
        for (int i = 0; i < EXPOSURE_BINS; i++) {
            float n = float(meter.bins[i]), take = max(0.0f, min(seen + n, high) - max(seen, low));
            float stop = min(EXPOSURE_MIN + (float(i) + 0.5f) / float(EXPOSURE_BINS) * (EXPOSURE_MAX - EXPOSURE_MIN), most);
            seen += n;
            sum += take * stop;
            weight += take;
            if (take > 0.0f) bright = stop;
        }
        ev = weight > 0.0f ? sum / weight : 0.0f;
    }
    // Photographs have more contrast by day than by night. Cameras give flat scenes more of it and hold it back between sun and shade.
    float steep = F.contrast * clamp(pow(2.8f / max(bright - ev, 1.0f), 0.35f) * mix(1.0f, 1.14f, day), 0.95f, 1.25f), fast = 1.0f - exp(-F.delta_time * 2.0f);
    F.state[0].contrast = F.reset != 0u ? steep : mix(F.state[0].contrast, steep, fast);
    // From some darkness on, the camera makes up for only a part of what is missing.
    float stops = mix(-2.45f - ev, 0.35f - bright, mix(0.5f, 0.3f, day)), used_to = mix(4.8f, 8.3f, min(F.adapts * 2.0f, 1.0f));
    if (stops > used_to) stops = used_to + (stops - used_to) * F.adapts;
    float target_ = exp2(stops + F.exposure_bias);
    // Night stays darker than day: below the light of a day in shade the target follows only in part. A room with its lamps on is
    // about as light as by day.
    target_ *= exp2(clamp(ev, -8.0f, 0.0f) * mix(0.13f, 0.03f, F.indoors * day));
    float now = F.state[0].exposure;
    F.state[0].exposure_before = now;
    if (F.fixed_exposure > 0.0f) { F.state[0].exposure = F.fixed_exposure; return; }
    float speed = F.reset != 0u || !(now > 0.0f) ? 1.0f : 1.0f - exp(-F.delta_time * (target_ < now ? 3.0f : 1.5f));
    F.state[0].exposure = exp2(mix(log2(max(F.reset != 0u || !(now > 0.0f) ? target_ : now, 1e-9f)), log2(target_), speed));
}

// Brightens what lies among dark things and dims what lies among bright ones, as eyes do when they look around.
float local_exposure(FRAME, float2 uv) {
    // Each level holds the mean of itself and of all smaller ones, so two of them give the mean of those between.
    float around = (6.0f * tex_clamp(F.bloom_levels[3].t, uv).a - 3.0f * tex_clamp(F.bloom_levels[6].t, uv).a) / 3.0f;
    return clamp(pow(max(around * F.state[0].exposure, 1e-6f) / 0.18f, -F.local), 0.4f, 2.0f);
}

// Noise with a deviation of one, whose colors go together for the most part.
float3 grain(FRAME, uint2 px) {
    // Each half of a random word is a number of its own.
    uint rng = random_seed(px, F.frame, 5u), r = hash1(rng), g = hash1(rng + 1u), b = hash1(rng + 2u);
    float3 n = float3(float((r & 0xffffu) + (r >> 16)), float((g & 0xffffu) + (g >> 16)), float((b & 0xffffu) + (b >> 16))) / 65535.0f - 1.0f;
    return mix(float3((n.x + n.y + n.z) * 0.577f), n, 0.4f) * 2.45f;
}

// By how much red and blue are larger than green, as a zoom lens at its wide end was measured to do, and the share of the
// finest detail that glass and sensor blur.
#define FRINGE_RED 0.0012f
#define FRINGE_BLUE 0.0004f
#define SOFTNESS 0.18f

KERNEL(tonemap) {
    float2 size = tex_size(F.linear), uv = (float2(px) + 0.5f) / size, from_middle = (uv - 0.5f) * 2.0f;
    float gain = F.state[0].exposure * local_exposure(F, uv);
    // The camera turns up the amplifier once a sixtieth of a second at an open lens is not enough light. The noise that
    // comes with it makes it sharpen less.
    float amplify = clamp(gain / 3.0f, 1.0f, 8.0f);
    float4 seen = through_lens(F, px, uv);
    float3 c = seen.rgb;
    float focused = 1.0f - seen.a;
    if (focused > 0.0f) {
        // Glass bends the colors by different amounts, so red and blue come out a little larger than green.
        c = mix(c, float3(tex_clamp(F.linear, uv - from_middle * (0.5f * FRINGE_RED)).x, c.y, tex_clamp(F.linear, uv - from_middle * (0.5f * FRINGE_BLUE)).z), focused);
        // The lens and the filter before the sensor blur the finest detail. Four reads between pixels are a blur of three by three.
        float2 d = 0.5f / size, e = float2(d.x, -d.y);
        float3 soft = (tex_clamp(F.linear, uv + d).rgb + tex_clamp(F.linear, uv - d).rgb + tex_clamp(F.linear, uv + e).rgb + tex_clamp(F.linear, uv - e).rgb) * 0.25f;
        c = mix(c, soft, SOFTNESS * focused);
        // Cameras sharpen what is a little larger again. The difference to what is around is taken in about the steps of a
        // screen, so that bright edges get no dark lines.
        d = float2(1.7f, 0.6f) / size;
        e = float2(-0.6f, 1.7f) / size;
        soft = (tex_clamp(F.linear, uv + d).rgb + tex_clamp(F.linear, uv - d).rgb + tex_clamp(F.linear, uv + e).rgb + tex_clamp(F.linear, uv - e).rgb) * 0.25f;
        float middle = 0.18f / F.state[0].exposure, now = sqrt(luminance(c) / middle), around = sqrt(luminance(soft) / middle);
        float step_ = clamp((now - around) * F.sharpness * focused / sqrt(amplify), -0.15f, 0.15f) * max(around, 0.05f) / (max(around, 0.05f) + 0.1f);
        float target_ = max(now + step_, 0.3f * now);
        c *= target_ * target_ / max(now * now, 1e-6f);
    }
    if (F.rain > 0.0f) c = lay_rain(F, px, c);
    if (F.spark_count > 0u) {
        c += light_of_sparks(F, px, F.state[0].exposure_before);
        if (F.denoiser == DENOISER_OWN) F.sparks_on[px.y * uint(F.size_out.x) + px.x] = 0u;
    }
    c = mix(c, tex_clamp(F.bloom_levels[0].t, first_bloom_uv(F, uv)).rgb, F.bloom);
    // The fourth power of the cosine to the axis.
    float3 along = F.camera_right * from_middle.x - F.camera_up * from_middle.y;
    c *= pow(1.0f + dot(along, along), -2.0f * F.vignette);
    c *= gain / float3(F.state[0].white);
    // The count of electrons in a pixel varies by its root, and reading them out adds some. A photograph is made smaller
    // from more pixels than these, so what is beside each other goes together a little.
    float electrons = 60000.0f / amplify;
    float3 noise = (grain(F, px) + (grain(F, px + uint2(1u, 0u)) + grain(F, px + uint2(0u, 1u))) * 0.5f + grain(F, px + 1u) * 0.25f) * 0.8f;
    c = max(c + noise * sqrt(max(c, float3(0.0f)) / electrons + 9.0f / (electrons * electrons)) * F.grain, float3(0.0f));
    uint rng = random_seed(px, F.frame, 6u);
    c = film(F, c) + (random(rng) - 0.5f) / 255.0f;
    tex_write(F.display_out, px, float4(c, 1.0f));
}

// DLSS 5 changes the light and the colors of whole areas, so it paints over a smaller picture when that of the screen is large.
KERNEL(shrink_to_paint) {
    float2 size = tex_size(F.painted), uv = (float2(px) + 0.5f) / size, d = 0.25f / size, e = float2(d.x, -d.y);
    float3 c = (tex_clamp(F.display_now, uv + d).rgb + tex_clamp(F.display_now, uv - d).rgb + tex_clamp(F.display_now, uv + e).rgb + tex_clamp(F.display_now, uv - e).rgb) * 0.25f;
    tex_write(F.painted_out, px, float4(c, 1.0f));
    tex_write(F.unpainted_out, px, float4(c, 1.0f));
}
// Brings what it changed there to the picture of the screen, which keeps its fine detail.
KERNEL(carry_paint) {
    float2 uv = (float2(px) + 0.5f) / F.size_out;
    float3 c = tex_read(F.display_both, px).rgb + tex_clamp(F.painted, uv).rgb - tex_clamp(F.unpainted, uv).rgb;
    tex_write(F.display_both, px, float4(saturate(c), 1.0f));
}
