// Takes the noise out of the picture and enlarges it, where the system has nothing of its own for that.
//
// Light is cleaned without the colors of the surfaces: over time, then between pixels where the variance says that it still
// is noisy. After Schied et al. 2017, "Spatiotemporal Variance-Guided Filtering", with the limits on the past of
// Zhdan 2021, "ReBLUR: A Hierarchical Recurrent Denoiser". Then the picture gathers frames at its full size, after
// Karis 2014, "High Quality Temporal Supersampling".

// Frames that the slow and the quick average reach back.
#define SLOW_FRAMES 32.0f
#define QUICK_FRAMES 5.0f

bool inside(FRAME, int2 p) { return p.x >= 0 && p.y >= 0 && p.x < int(F.size.x) && p.y < int(F.size.y); }

// The share of a pixel's light that it mirrors rather than scatters, from 0 to 1.
float mirror_share(FRAME, uint2 px, Pixel x) {
    float s = luminance(tex_read(F.specular, px).rgb), d = luminance(tex_read(F.diffuse, px).rgb);
    return s / max(s + d, 1e-4f) * smoothstep(0.4f, 0.1f, pixel_roughness(x));
}

// The light of a pixel without specks that far outshine all its neighbors.
float3 without_specks(FRAME, uint2 px) {
    float3 c = tex_read(F.light_new, px).rgb;
    float most = 0.0f;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            int2 p = int2(px) + int2(x, y);
            if ((x != 0 || y != 0) && inside(F, p)) most = max(most, luminance(tex_read(F.light_new, uint2(p)).rgb));
        }
    }
    float l = luminance(c);
    most *= 4.0f;
    return l > most ? c * (most / l) : c;
}

// Where a pixel was in the last frame, in pixels, and which of the four pixels around that place show the same surface.
struct Past { float2 at; uint open; };

Past find_past(FRAME, uint2 px, Pixel x) {
    Past w;
    w.at = pixel_before(F, px, tex_read(F.motion, px).xy) - 0.5f;
    w.open = 0u;
    if (x.t < 0.0f || F.reset != 0u || F.relight != 0u || F.resized != 0u) return w;
    if (F.steady_light == 0u) {
        if (F.path_points[pixel_index(F, px)].history != 0u) return w;
    } else if (lamps_changed(F) && inside(F, int2(floor(w.at + 0.5f)))) {
        // Steady lighting has no previous path. Only the change in
        // illumination at this surface can invalidate its filter history.
        float2 change = light_changed(F, x.p, unpack_direction(x.n), -1);
        if (share_changed_from(0.0f, change) > MOSTLY_LOST ||
            cells_lost(F, x.p, unpack_direction(x.ng), pixel_index(F, px)) > MOSTLY_LOST) return w;
    }
    // Mirror images move with what they show, which lies behind the surface.
    float reach = tex_read(F.specular_distance, px).x;
    if (reach > 0.0f && mirror_share(F, px, x) > 0.5f) {
        float3 to = normalize(float3(x.p) - F.camera_position);
        w.at += (place_before(F, float4(float3(x.p) + to * reach, 1.0f)) - (float2(px) + 0.5f + F.jitter) / F.size - tex_read(F.motion, px).xy) * F.size;
    }
    int2 base = int2(floor(w.at + 0.001f));
    float3 n = unpack_direction(x.ng);
    for (uint i = 0u; i < 4u; i++) {
        int2 q = base + int2(int(i & 1u), int(i >> 1));
        if (!inside(F, q)) continue;
        PointData y = previous_point(F, pixel_index(F, uint2(q)));
        if (y.t < 0.0f || abs(dot(float3(y.p) - float3(x.p), n)) > 0.01f * x.t + 0.02f || dot(unpack_direction(y.ng), n) < 0.7f) continue;
        w.open |= 1u << i;
    }
    return w;
}

// Where a pixel is, seen from the camera.
float3 place_at(FRAME, float2 px, float depth) {
    float2 s = (px + 0.5f + F.jitter) / F.size * 2.0f - 1.0f;
    return (F.camera_forward + F.camera_right * s.x - F.camera_up * s.y) * (F.near / max(depth, 1e-6f));
}

// Compute once for all filter steps. Read the same rounded normal and
// depth as the temporal filter, including on curved or transparent surfaces.
FilterSurface filter_surface(FRAME, uint2 px, Pixel x) {
    FilterSurface s;
    float depth = tex_read(F.depth, px).x;
    s.p = place_at(F, float2(px), depth);
    s.n = tex_read(F.normal, px).xyz;
    s.t = x.t;
    // A mirror image only spreads as far as the roughness blurs it.
    float rough = pixel_roughness(x), radius = 100.0f;
    if (rough < 0.4f) {
        float mirror = mirror_share(F, px, x), reach = tex_read(F.specular_distance, px).x;
        radius = mix(radius, rough * rough * 0.7f * reach / ((x.t + reach) * F.pixel_angle) + 0.4f, mirror);
    }
    s.narrow = depth > 0.0f ? 0.5f / (radius * radius) : -1.0f;
    return s;
}

// Adds the new light of each pixel to what its place had before.
KERNEL(gather_light) {
    uint at = pixel_index(F, px);
    Pixel x = primary_pixel(F, at);
    F.filter_surfaces[at] = filter_surface(F, px, x);
    if (x.t < 0.0f) {
        tex_write(F.light_out, px, float4(0.0f));
        tex_write(F.quick_out, px, float4(0.0f));
        tex_write(F.spread_out, px, float4(0.0f));
        return;
    }
    float3 c = without_specks(F, px);
    float l = luminance(c);
    Past past = find_past(F, px, x);
    float3 slow = float3(0.0f), quick = float3(0.0f);
    float spread = 0.0f, frames = 0.0f, weight = 0.0f;
    int2 base = int2(floor(past.at + 0.001f));
    float2 u = saturate(past.at - float2(base));
    for (int i = 0; i < 4; i++) {
        float w = ((i & 1) != 0 ? u.x : 1.0f - u.x) * ((i >> 1) != 0 ? u.y : 1.0f - u.y);
        if (w < 0.002f || (past.open >> uint(i) & 1u) == 0u) continue;
        uint2 q = uint2(base + int2(i & 1, i >> 1));
        float4 k = tex_read(F.quick_before, q);
        slow += tex_read(F.light_before, q).rgb * w;
        quick += k.rgb * w;
        frames += k.a * w;
        spread += tex_read(F.spread_before, q).x * w;
        weight += w;
    }
    if (weight > 0.01f) {
        slow /= weight;
        quick /= weight;
        frames /= weight;
        spread /= weight;
    } else frames = 0.0f;
    frames = min(frames + 1.0f, SLOW_FRAMES);
    float share = 1.0f / frames;
    tex_write(F.light_out, px, float4(finite_or_zero(mix(slow, c, share)), 1.0f));
    tex_write(F.quick_out, px, float4(finite_or_zero(mix(quick, c, max(share, 1.0f / QUICK_FRAMES))), frames));
    // The root of the mean square, whose numbers are as large as the light's.
    tex_write(F.spread_out, px, float4(sqrt(mix(spread * spread, l * l, share))));
}

// How far two pixels belong to the same surface, from 0 to 1.
float same_surface(FRAME, float3 p, float3 n, float wide, int2 q, float hard) {
    FilterSurface other = F.filter_surfaces[pixel_index(F, uint2(q))];
    if (other.narrow < 0.0f) return 0.0f;
    float off = abs(dot(float3(other.p) - p, n)) / wide;
    return exp(-off * off) * pow(saturate(dot(float3(other.n), n)), hard);
}

// Keeps the slow average near the quick one, which follows changes, and finds out how noisy it still is.
KERNEL(limit_light) {
    FilterSurface x = F.filter_surfaces[pixel_index(F, px)];
    if (x.t < 0.0f) { tex_write(F.soft_a_out, px, float4(0.0f)); return; }
    float4 own = tex_read(F.quick, px);
    float3 light = tex_read(F.light, px).rgb, n = x.n, p = x.p;
    float wide = x.t * F.pixel_angle * 3.0f + 0.002f, weight = 0.0f;
    // A place without a past looks farther around for light.
    int stride = own.a < 3.0f ? 3 : 1;
    float3 sum = float3(0.0f), square = float3(0.0f);
    for (int j = -2; j <= 2; j++) {
        for (int i = -2; i <= 2; i++) {
            int2 q = int2(px) + int2(i, j) * stride;
            if (!inside(F, q)) continue;
            float w = i == 0 && j == 0 ? 1.0f : same_surface(F, p, n, wide * float(stride), q, 8.0f);
            float3 c = tex_read(F.quick, uint2(q)).rgb;
            sum += c * w;
            square += c * c * w;
            weight += w;
        }
    }
    float3 mean = sum / weight, deviation = sqrt(max(square / weight - mean * mean, float3(0.0f)));
    float l = luminance(light), spread = tex_read(F.spread, px).x, variance;
    if (own.a < 4.0f) {
        light = mean;
        variance = max(luminance(deviation), 0.3f * luminance(mean) / own.a);
        variance *= variance;
    } else {
        float3 slack = deviation * 1.5f + mean * 0.02f;
        light = clamp(light, mean - slack, mean + slack);
        // Of the average, not of one frame. Paths that neighbors and frames share make it converge more slowly.
        variance = max(spread * spread - l * l, 0.0f) / (own.a * 0.3f);
    }
    tex_write(F.soft_a_out, px, float4(light, variance));
}

// One step of a filter whose steps reach ever farther: `far_` pixels between the ones it looks at.
float4 soften(FRAME, TEXTURE from, uint2 px, int far_) {
    float4 own = tex_read(from, px);
    FilterSurface x = F.filter_surfaces[pixel_index(F, px)];
    if (x.t < 0.0f) return own;
    float3 n = x.n, p = x.p;
    float l = luminance(own.rgb), wide = (x.t * F.pixel_angle * 2.0f + 0.001f) * float(far_);
    float sharp = 1.0f / (2.0f * sqrt(max(own.a, 0.0f)) + 0.01f * l + 1e-7f);
    float narrow = x.narrow, hard = 128.0f;
    // The 24 neighbors have only five distinct spatial weights. Compute
    // each once, keeping the order of the samples and their accumulation.
    float e = -float(far_ * far_) * narrow;
    float w1 = 0.6667f * exp(e);
    if (w1 < 1e-3f) return own;
    float w2 = (0.6667f * 0.6667f) * exp(2.0f * e);
    float w4 = 0.1667f * exp(4.0f * e);
    float w5 = (0.6667f * 0.1667f) * exp(5.0f * e);
    float w8 = (0.1667f * 0.1667f) * exp(8.0f * e);
    float3 sum = own.rgb;
    float variance = own.a, weight = 1.0f;
    for (int j = -2; j <= 2; j++) {
        for (int i = -2; i <= 2; i++) {
            int2 o = int2(i, j) * far_, q = int2(px) + o;
            if ((i == 0 && j == 0) || !inside(F, q)) continue;
            int d = i * i + j * j;
            float w = d == 1 ? w1 : d == 2 ? w2 : d == 4 ? w4 : d == 5 ? w5 : w8;
            if (w < 1e-3f) continue;
            float4 c = tex_read(from, uint2(q));
            w *= same_surface(F, p, n, wide, q, hard) * exp(-abs(luminance(c.rgb) - l) * sharp);
            sum += c.rgb * w;
            variance += c.a * w * w;
            weight += w;
        }
    }
    return float4(sum / weight, variance / (weight * weight));
}

// Only RGB goes into the next frame's slow average. Use its spare
// channel for the variance, so the second step can read it directly.
KERNEL(soften_first) { tex_write(F.light_out, px, soften(F, F.soft_a, px, 1)); }
KERNEL(soften_a) {
    float4 c = push.a == 2u ? soften(F, F.light, px, 2) : soften(F, F.soft_b, px, int(push.a));
    tex_write(F.soft_a_out, px, c);
}
KERNEL(soften_b) { tex_write(F.soft_b_out, px, soften(F, F.soft_a, px, int(push.a))); }

// Puts the picture together again, with the fog in front of it.
KERNEL(join_light) {
    float3 c = tex_read(F.base, px).rgb + tex_read(F.sun_new, px).rgb * tex_read(F.light_new, px).a + tex_read(F.soft_b, px).rgb * light_color(F, px);
    float4 fog = overlay_at(F, px);
    tex_write(F.clean_out, px, float4(min(finite_or_zero(c * (1.0f - fog.a) + fog.rgb), float3(60000.0f)), 1.0f));
}

// Squeezes light into the range of a screen, so that averages come out as they look, and back.
float3 squeeze(FRAME, float3 c) { c *= F.state[0].exposure; return c / (1.0f + max3(c)); }
float3 unsqueeze(FRAME, float3 c) { return c / (max(1.0f - max3(c), 1e-4f) * max(F.state[0].exposure, 1e-9f)); }
float3 to_ycocg(float3 c) { return float3(dot(c, float3(0.25f, 0.5f, 0.25f)), dot(c, float3(0.5f, 0.0f, -0.5f)), dot(c, float3(-0.25f, 0.5f, -0.25f))); }
float3 from_ycocg(float3 c) { return float3(c.x + c.y - c.z, c.x + c.z, c.x - c.y - c.z); }

// The past picture between its pixels, sharper than a linear blend. Alpha holds what it is worth.
float4 past_picture(FRAME, float2 uv) {
    float2 size = F.size_out, at = uv * size, mid = floor(at - 0.5f) + 0.5f, f = at - mid;
    float2 w0 = f * (-0.5f + f * (1.0f - 0.5f * f)), w1 = 1.0f + f * f * (-2.5f + 1.5f * f), w2 = f * (0.5f + f * (2.0f - 1.5f * f)), w3 = f * f * (-0.5f + 0.5f * f);
    float2 w12 = w1 + w2, p0 = (mid - 1.0f) / size, p3 = (mid + 2.0f) / size, p12 = (mid + w2 / w12) / size;
    float4 c = tex_clamp(F.linear_before, p12) * (w12.x * w12.y);
    float worth = c.a / (w12.x * w12.y), sum = w12.x * w12.y;
    c += tex_clamp(F.linear_before, float2(p12.x, p0.y)) * (w12.x * w0.y);
    c += tex_clamp(F.linear_before, float2(p0.x, p12.y)) * (w0.x * w12.y);
    c += tex_clamp(F.linear_before, float2(p3.x, p12.y)) * (w3.x * w12.y);
    c += tex_clamp(F.linear_before, float2(p12.x, p3.y)) * (w12.x * w3.y);
    sum += w12.x * w0.y + w0.x * w12.y + w3.x * w12.y + w12.x * w3.y;
    return float4(max(c.rgb / sum, float3(0.0f)), worth);
}

// The traced pixels around a place, which is in their numbers, in squeezed YCoCg: their blend for a sharp and for a soft
// picture, how near the closest one is, how they spread, and the one in front.
struct Around { float3 sharp, wide, mean, deviation, low, high; float confident; int2 nearest; };

Around look_around(FRAME, float2 at) {
    float ratio = F.size_out.x / F.size.x, tight = 0.5f * ratio * ratio / 0.3f, front = -1.0f, weight = 0.0f, all_ = 0.0f;
    int2 mid = int2(floor(at + 0.5f));
    Around r;
    r.nearest = mid;
    r.confident = 0.0f;
    float3 sharp = float3(0.0f), wide = float3(0.0f), mean = float3(0.0f), square = float3(0.0f), low = float3(1e9f), high = float3(-1e9f);
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            int2 q = clamp(mid + int2(i, j), int2(0), int2(F.size) - 1);
            float3 c = to_ycocg(squeeze(F, tex_read(F.clean, uint2(q)).rgb));
            float2 d = float2(mid + int2(i, j)) - at;
            float d2 = dot(d, d), w = exp(-d2 * tight), v = exp(-d2 * 2.0f);
            sharp += c * w;
            weight += w;
            r.confident = max(r.confident, w);
            wide += c * v;
            all_ += v;
            mean += c;
            square += c * c;
            low = min(low, c);
            high = max(high, c);
            float depth = tex_read(F.depth, uint2(q)).x;
            if (depth > front) { front = depth; r.nearest = q; }
        }
    }
    r.wide = wide / all_;
    r.sharp = weight > 1e-3f ? sharp / weight : r.wide;
    r.mean = mean / 9.0f;
    r.deviation = sqrt(max(square / 9.0f - r.mean * r.mean, float3(0.0f)));
    r.low = low;
    r.high = high;
    return r;
}

// Builds the picture at its full size out of the traced pixels, whose places inside a pixel change from frame to frame.
KERNEL(enlarge) {
    float2 uv = (float2(px) + 0.5f) / F.size_out;
    Around a = look_around(F, uv * F.size - F.jitter - 0.5f);
    float2 motion = tex_read(F.motion, uint2(a.nearest)).xy, was = uv + motion;
    float moved = length(motion * F.size_out);
    float4 past = float4(0.0f);
    if (F.reset == 0u && was.x > 0.0f && was.y > 0.0f && was.x < 1.0f && was.y < 1.0f) past = past_picture(F, was);
    float3 c = a.wide;
    float worth = 0.3f;
    if (past.a > 0.0f) {
        float3 h = to_ycocg(squeeze(F, past.rgb));
        // The past may lie as far from the new pixels as they lie from each other. Where nothing moves it may a bit more,
        // which keeps what is thinner than a traced pixel.
        float3 slack = a.deviation * mix(2.0f, 1.0f, saturate(moved * 0.5f)) + 0.002f;
        float3 held = clamp(h, max(a.mean - slack, a.low - a.deviation * 0.5f), min(a.mean + slack, a.high + a.deviation * 0.5f));
        // What had to change a lot is worth less.
        worth = past.a / (1.0f + length((h - held) / (a.deviation + 0.01f)) * 0.5f);
        c = mix(held, a.sharp, a.confident / (worth + a.confident));
        worth = min(worth + a.confident, mix(10.0f, 5.0f, saturate(moved * 0.25f)));
    }
    tex_write(F.linear_out, px, float4(min(unsqueeze(F, max(from_ycocg(c), float3(0.0f))), float3(60000.0f)), worth));
}
