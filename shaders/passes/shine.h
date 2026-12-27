// What windows, paint and polished metal mirror, as a picture of its own.
//
// A mirror image moves in another way than the surface that shows it, and has nothing to do with that surface's color. A
// denoiser with one set of guides for each pixel can only follow one of them. So this light stays apart from the rest, is
// gathered over time along its own motion, and is laid over the clean picture.

// The past mirror image between its pixels, sharper than a linear blend. Alpha holds what it is worth.
float4 past_shine(FRAME, float2 uv) {
    float2 size = F.size_out, at = uv * size, mid = floor(at - 0.5f) + 0.5f, f = at - mid;
    float2 w0 = f * (-0.5f + f * (1.0f - 0.5f * f)), w1 = 1.0f + f * f * (-2.5f + 1.5f * f), w2 = f * (0.5f + f * (2.0f - 1.5f * f)), w3 = f * f * (-0.5f + 0.5f * f);
    float2 w12 = w1 + w2, p0 = (mid - 1.0f) / size, p3 = (mid + 2.0f) / size, p12 = (mid + w2 / w12) / size;
    float4 c = tex_clamp(F.mirrored_before, p12) * (w12.x * w12.y);
    float worth = c.a / (w12.x * w12.y), sum = w12.x * w12.y;
    c += tex_clamp(F.mirrored_before, float2(p12.x, p0.y)) * (w12.x * w0.y);
    c += tex_clamp(F.mirrored_before, float2(p0.x, p12.y)) * (w0.x * w12.y);
    c += tex_clamp(F.mirrored_before, float2(p3.x, p12.y)) * (w3.x * w12.y);
    c += tex_clamp(F.mirrored_before, float2(p12.x, p3.y)) * (w12.x * w3.y);
    sum += w12.x * w0.y + w0.x * w12.y + w3.x * w12.y + w12.x * w3.y;
    return float4(max(c.rgb / sum, float3(0.0f)), worth);
}

// A past that is worth less than so many frames says little.
#define SHORT_PAST 4.0f

KERNEL(lay_shine) {
    float2 uv = (float2(px) + 0.5f) / F.size_out, at = uv * F.size - F.jitter - 0.5f;
    int2 mid = int2(floor(at + 0.5f));
    float ratio = F.size_out.x / F.size.x, tight = 0.5f * ratio * ratio / 0.3f, weight = 0.0f, all_ = 0.0f, confident = 0.0f;
    float3 sharp = float3(0.0f), wide = float3(0.0f), mean = float3(0.0f), square = float3(0.0f), low = float3(1e9f), high = float3(-1e9f);
    bool any_ = false, lamp = false;
    float3 even = float3(0.0f), top = float3(0.0f);
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            int2 q = clamp(mid + int2(i, j), int2(0), int2(F.size) - 1);
            float4 x = tex_read(F.shine, uint2(q));
            if (x.a > 0.0f) any_ = true;
            if (x.a > 1.0f) lamp = true;
            float3 c = to_ycocg(squeeze(F, x.rgb));
            float2 d = float2(mid + int2(i, j)) - at;
            float d2 = dot(d, d), w = exp(-d2 * tight), v = exp(-d2 * 2.0f);
            sharp += c * w;
            weight += w;
            confident = max(confident, w);
            wide += c * v;
            even += x.rgb * v;
            top = max(top, x.rgb);
            all_ += v;
            mean += c;
            square += c * c;
            low = min(low, c);
            high = max(high, c);
        }
    }
    if (!any_) { tex_write(F.mirrored_out, px, float4(0.0f)); return; }
    wide /= all_;
    sharp = weight > 1e-3f ? sharp / weight : wide;
    mean /= 9.0f;
    float3 deviation = sqrt(max(square / 9.0f - mean * mean, float3(0.0f)));

    // Next to the outline of a mirror its image moves on, or what is in front of it.
    int2 nearest = clamp(mid, int2(0), int2(F.size) - 1);
    if (tex_read(F.shine, uint2(nearest)).a == 0.0f) {
        float front = -1.0f;
        for (int k = 0; k < 9; k++) {
            int2 q = clamp(mid + int2(k % 3, k / 3) - 1, int2(0), int2(F.size) - 1);
            float depth = tex_read(F.depth, uint2(q)).x;
            if (depth > front) { front = depth; nearest = q; }
        }
    }
    float2 motion = tex_read(F.shine, uint2(nearest)).a > 0.0f ? tex_read(F.shine_motion, uint2(nearest)).xy : tex_read(F.motion, uint2(nearest)).xy, was = uv + motion;
    float moved = length(motion * F.size_out);
    float4 past = float4(0.0f);
    if (F.reset == 0u && was.x > 0.0f && was.y > 0.0f && was.x < 1.0f && was.y < 1.0f) past = past_shine(F, was);
    if (lamp) {
        // Lamps have no noise, and keep all of their light, so that they glow like those in a photo.
        float n = min(past.a, 24.0f);
        float4 o = float4(min((min(past.rgb, top) * n + even / all_) / (n + 1.0f), float3(60000.0f)), n + 1.0f);
        tex_write(F.mirrored_out, px, o);
        tex_write(F.fresh_both, px, tex_read(F.fresh_both, px) + float4(o.rgb * (1.0f - tex_clamp(F.overlay, uv).a), 0.0f));
        return;
    }
    if (past.a < SHORT_PAST) {
        // More pixels around tell what has just come into view.
        float3 sum = wide;
        float count = 1.0f;
        for (int k = 0; k < 25; k++) {
            float4 x = tex_read(F.shine, uint2(clamp(mid + int2(k % 5 - 2, k / 5 - 2), int2(0), int2(F.size) - 1)));
            if (x.a <= 0.0f) continue;
            sum += to_ycocg(squeeze(F, x.rgb));
            count += 1.0f;
        }
        sharp = mix(sum / count, sharp, past.a / SHORT_PAST);
    }
    float3 c = sharp;
    float worth = 0.3f;
    if (past.a > 0.0f) {
        float3 h = to_ycocg(squeeze(F, past.rgb));
        // The past may lie as far from the new pixels as they lie from each other. Where nothing moves it may a bit more.
        float3 slack = deviation * mix(2.0f, 1.0f, saturate(moved * 0.5f)) + 0.002f;
        float3 held = clamp(h, max(mean - slack, low - deviation * 0.5f), min(mean + slack, high + deviation * 0.5f));
        // What had to change a lot is worth less.
        worth = past.a / (1.0f + length((h - held) / (deviation + 0.01f)) * 0.5f);
        c = mix(held, sharp, confident / (worth + confident));
        worth = min(worth + confident, mix(24.0f, 8.0f, saturate(moved * 0.25f)));
    }
    float3 light = min(unsqueeze(F, max(from_ycocg(c), float3(0.0f))), float3(60000.0f));
    tex_write(F.mirrored_out, px, float4(light, worth));
    // Fog hides mirror images as it hides what they are on.
    tex_write(F.fresh_both, px, tex_read(F.fresh_both, px) + float4(light * (1.0f - tex_clamp(F.overlay, uv).a), 0.0f));
}
