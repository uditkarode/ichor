// What the lens and the shutter do to light on its way to the sensor: focus, depth of field and motion blur.

// Side of a tile, in output pixels, and the largest radius of a blurred point.
#define TILE 16.0f
#define LARGEST_BLUR 24.0f
// The nearest that it focuses, in meters.
#define NEAREST_FOCUS 0.1f

// The radius in output pixels that a point spreads to, from the texture of NEAR / depth. Below zero in front of the
// focus. The thin lens: radius = focal^2 / (2 * stop) * (1 / focus - 1 / depth) / (1 - focal / focus).
float blur_radius(FRAME, float depth) {
    float focus = F.state[0].focus;
    return clamp(F.lens_open * (focus - depth / F.near) / max(1.0f - F.lens_focal * focus, 0.1f), -LARGEST_BLUR, LARGEST_BLUR);
}
// Jimenez 2014. Any three by three pixels hold values from all over 0 to 1.
float interleaved_noise(float2 p) { return fract(52.9829189f * fract(dot(p, float2(0.06711056f, 0.00583715f)))); }

#ifndef __METAL_VERSION__
groupshared float depths[49];
#endif

// The nearest third of a 7 by 7 grid. Each sample counts those
// closer than itself. Break ties by position so only one sets focus.
KERNEL_LINE(find_focus) {
#ifdef __METAL_VERSION__
    threadgroup float depths[49];
#endif
    uint i = px.x;
    float best;
    if (F.focus > 0.0f) {
        if (i != 0u) return;
        best = 1.0f / F.focus;
    } else {
        if (i < 49u) {
            float2 cell = float2(float(i % 7u), float(i / 7u)) - 3.0f;
            uint2 at = uint2(F.size * (float2(0.5f) + cell * float2(0.025f, 0.04f)));
            depths[i] = tex_read(F.depth, at).x / F.near;
        }
#ifdef __METAL_VERSION__
        threadgroup_barrier(mem_flags::mem_threadgroup);
#else
        GroupMemoryBarrierWithGroupSync();
#endif
        if (i >= 49u) return;
        best = depths[i];
        uint nearer = 0u;
        for (uint k = 0u; k < 49u; k++) nearer += depths[k] > best || (depths[k] == best && k < i) ? 1u : 0u;
        if (nearer != 16u) return;
    }
    best = min(best, 1.0f / NEAREST_FOCUS);
    F.state[0].focus = F.reset != 0u ? best : mix(F.state[0].focus, best, 1.0f - exp(-F.delta_time * 5.0f));
}

// The fastest motion of each tile in output pixels while the shutter is open, its largest blur, and its slowest motion.
KERNEL(lens_tiles) {
    uint2 from = uint2(float2(px) * TILE * F.detail), to = min(uint2(ceil(float2(px + 1u) * TILE * F.detail)), uint2(F.size));
    float2 fastest = float2(0.0f);
    float most = 0.0f, least = 1e9f, blur = 0.0f, low = 1e30f, high = -1e30f;
    for (uint y = from.y; y < to.y; y++) {
        for (uint x = from.x; x < to.x; x++) {
            if (F.shutter != 0.0f) {
                float2 v = tex_read(F.motion, uint2(x, y)).xy;
                if (v.x == NO_PAST) v = float2(0.0f);
                float speed = dot(v, v);
                if (speed > most) { most = speed; fastest = v; }
                least = min(least, speed);
            }
            if (F.lens_open > 0.0f) {
                float z = tex_read(F.depth, uint2(x, y)).x;
                low = min(low, z);
                high = max(high, z);
            }
        }
    }
    // Signed blur is monotone with depth. One endpoint of the
    // range has the largest disc, even where the tile crosses focus.
    if (low <= high) blur = max(abs(blur_radius(F, low)), abs(blur_radius(F, high)));
    fastest *= F.size_out * F.shutter;
    float size = length(fastest);
    fastest *= min(size, 2.0f * TILE) / max(size, 1e-6f);
    tex_write(F.tiles_out, px, float4(fastest, blur, F.shutter != 0.0f ? sqrt(least / max(most, 1e-20f)) : 0.0f));
}

// Takes over from the neighbors what can reach into this tile.
KERNEL(spread_tiles) {
    int2 size = int2(tex_size(F.tiles));
    float4 here = tex_read(F.tiles, px);
    float2 fastest = here.xy;
    float blur = here.z, even = here.w;
    for (int y = -2; y <= 2; y++) {
        for (int x = -2; x <= 2; x++) {
            int2 at = int2(px) + int2(x, y);
            if (at.x < 0 || at.y < 0 || at.x >= size.x || at.y >= size.y) continue;
            float4 t = tex_read(F.tiles, uint2(at));
            int far = max(abs(x), abs(y));
            if (t.z > float(far - 1) * TILE) blur = max(blur, t.z);
            if (far > 1) continue;
            even = min(even, dot(t.xy, t.xy) > 0.0f ? min(t.w, saturate(dot(t.xy, here.xy) / dot(t.xy, t.xy))) : 1.0f);
            if (dot(t.xy, t.xy) > dot(fastest, fastest)) fastest = t.xy;
        }
    }
    tex_write(F.reach_out, px, float4(fastest, blur, even));
}

float4 lens_depths(FRAME, float2 uv) {
#ifdef __METAL_VERSION__
    return F.depth.gather(s_clamp, uv, int2(0), component::x);
#else
    return F.depth.GatherRed(s_clamp, uv);
#endif
}

// The picture at half the size with the blur of each pixel. Each frame finds an outline at a slightly different place, so
// the blur is averaged over time, within what the pixels around have now.
KERNEL(shrink_picture) {
    float2 uv = (float2(px) + 0.5f) * 2.0f / F.size_out;
    float reach = tex_read(F.reach, px / uint(TILE / 2.0f)).z;
    if (reach < 1.0f) {
        tex_write(F.sharp_out, px, float4(0.0f));
        tex_write(F.radii_out, px, float4(0.0f));
        return;
    }
    // Gather at the top left corner of the center pixel. Its depth
    // is the second component, including at a clamped edge.
    float2 at = floor(uv * F.size), lo = at / F.size;
    float4 a = lens_depths(F, lo);
    float now = blur_radius(F, a.y);
    if (F.reset == 0u && F.resized == 0u) {
        float2 was = uv + tex_clamp(F.motion, uv).xy;
        if (all(was > 0.0f) && all(was < 1.0f)) {
            // Four overlapping squares span all nine depths. The
            // nearest and farthest give both ends of the blur range.
            float2 hi = (at + 1.0f) / F.size;
            float4 b = lens_depths(F, hi);
            float4 c = lens_depths(F, float2(lo.x, hi.y));
            float4 d = lens_depths(F, float2(hi.x, lo.y));
            float4 near_ = max(max(a, b), max(c, d));
            float4 far_ = min(min(a, b), min(c, d));
            float low = blur_radius(F, max(max(near_.x, near_.y), max(near_.z, near_.w)));
            float high = blur_radius(F, min(min(far_.x, far_.y), min(far_.z, far_.w)));
            float before = push.a != 0u ? 0.0f : tex_clamp(F.radii_before, was).x;
            now = mix(clamp(before, low, high), now, 0.1f);
        }
    }
    tex_write(F.sharp_out, px, float4(tex_clamp(F.linear, uv).rgb, now));
    tex_write(F.radii_out, px, float4(now));
}

// Sample a picture in the top left of a full output. Stop at the
// center of the last texel, including for an odd output dimension.
float2 corner_uv(FRAME, float2 uv, float2 size) {
    return min(uv * (size / F.size_out), (size - 0.5f) / F.size_out);
}

// Gathers the discs of the points around. After Dennis Gustafsson, "Bokeh depth of field in a single pass".
// The fourth number is how much of the result replaces the sharp picture.
KERNEL(open_aperture) {
    float reach = tex_read(F.reach, px / uint(TILE / 2.0f)).z * 0.5f;
    if (reach < 0.5f) { tex_write(F.blurred_out, px, float4(0.0f)); return; }
    float2 size = tex_size(F.radii), uv = (float2(px) + 0.5f) / size;
    float4 here = tex_read(F.sharp, px);
    float own = abs(here.a) * 0.5f, step_ = max(0.55f, reach * reach / 110.0f), count = 1.0f, front = 0.0f;
    float3 c = here.rgb;
    float radius = step_, angle = 6.2831853f * interleaved_noise(float2(px));
    for (int i = 0; i < 64 && radius < reach; i++) {
        float2 at = uv + float2(cos(angle), sin(angle)) * radius / size;
        if (F.denoiser != DENOISER_OWN) at = corner_uv(F, at, size);
        float4 s = tex_clamp(F.sharp, at);
        float spread = abs(s.a) * 0.5f;
        // What lies behind can not spill over what is in front of it.
        if (s.a > here.a) spread = min(spread, own * 2.0f);
        float m = smoothstep(radius - 0.5f, radius + 0.5f, spread);
        c += mix(c / count, s.rgb, m);
        if (s.a < 0.0f) front += m;
        count += 1.0f;
        radius += step_ / radius;
        angle += 2.39996323f;
    }
    float share = max(smoothstep(0.5f, 1.25f, own), smoothstep(0.0f, 0.4f, front / count));
    tex_write(F.blurred_out, px, float4(c / count, share));
}

// The blur occupies the top left of the old picture.
float4 blurred_at(FRAME, float2 uv) {
    return tex_clamp(F.linear_before, corner_uv(F, uv, tex_size(F.radii)));
}

// What falls on a pixel of the sensor. The fourth number is how much it is blurred, from 0 to 1.
float4 through_lens(FRAME, uint2 px, float2 uv) {
    float3 c = tex_read(F.linear, px).rgb;
    if (F.lens_open <= 0.0f && F.shutter <= 0.0f) return float4(c, 0.0f);
    float4 reach = tex_read(F.reach, px / uint(TILE)), soft = float4(0.0f);
    float blurred = 0.0f;
    if (reach.z >= 1.0f) {
        // Neighbors have turned their spirals differently. Four reads between them average that away.
        float2 d = 1.6f / F.size_out;
        for (int i = 0; i < 4; i++) {
            float4 b = blurred_at(F, uv + float2((i & 1) != 0 ? d.x : -d.x, (i & 2) != 0 ? d.y : -d.y));
            soft += float4(b.rgb * (b.a + 1e-4f), b.a + 1e-4f);
        }
        soft = float4(soft.rgb / soft.a, saturate(soft.a * 0.25f));
        // Blur too small for the picture of half the size.
        float r = min(abs(tex_clamp(F.radii, uv).x), 2.0f) * 0.6f;
        if (r > 0.2f && soft.a < 1.0f) {
            float2 a = float2(r, r * 0.4f) / F.size_out, b = float2(-a.y * F.size_out.y / F.size_out.x, a.x * F.size_out.x / F.size_out.y);
            c = c * 0.2f + (tex_clamp(F.linear, uv + a).rgb + tex_clamp(F.linear, uv - a).rgb + tex_clamp(F.linear, uv + b).rgb + tex_clamp(F.linear, uv - b).rgb) * 0.2f;
        }
        c = mix(c, soft.rgb, soft.a);
        blurred = max(soft.a, saturate(r));
    }
    float length_ = length(reach.xy);
    if (length_ > 1.0f) {
        // McGuire et al. 2012, "A Reconstruction Filter for Plausible Motion Blur".
        const int taps = 10;
        float start = interleaved_noise(float2(px)) - 0.5f;
        float2 along = reach.xy / F.size_out;
        bool same = reach.w > 0.8f;
        float mine = length(tex_clamp(F.motion, uv).xy * F.size_out) * F.shutter, depth = tex_clamp(F.depth, uv).x;
        float3 sum = c;
        float weight = 1.0f;
        for (int i = 0; i < taps; i++) {
            float t = (float(i) + 0.5f + start) / float(taps) - 0.5f;
            float2 at = uv + along * t;
            if (any(at < 0.0f) || any(at > 1.0f)) continue;
            float w = 1.0f;
            if (!same) {
                float theirs = length(tex_clamp(F.motion, at).xy * F.size_out) * F.shutter, far = abs(t) * length_, d = tex_clamp(F.depth, at).x;
                float ahead = saturate((d - depth) / max(depth, 1e-6f) * 20.0f + 0.5f);
                w = ahead * saturate(theirs * 0.5f - far + 1.0f) + (1.0f - ahead) * saturate(mine * 0.5f - far + 1.0f);
            }
            float3 s = tex_clamp(F.linear, at).rgb;
            if (soft.a > 0.0f) s = mix(s, blurred_at(F, at).rgb, soft.a);
            sum += s * w;
            weight += w;
        }
        c = sum / weight;
        blurred = max(blurred, saturate((weight - 1.0f) * 0.5f));
    }
    return float4(c, blurred);
}
