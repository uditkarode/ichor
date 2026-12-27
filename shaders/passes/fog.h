// Fog in front of the camera, at half of the traced size. It is smooth, so a few rays and a blur are enough.

#define FOG_KEEP 0.06f

float fog_far(FRAME, uint2 at) {
    float t = F.pixels[pixel_index(F, min(at, uint2(F.size) - 1u))].t;
    return t < 0.0f ? FOG_REACH : min(t, FOG_REACH);
}

KERNEL(find_fog) {
    uint rng = random_seed(px, F.frame, 71u);
    uint2 at = min(px * 2u + uint2(F.frame & 1u, (F.frame >> 1) & 1u), uint2(F.size) - 1u);
    float t = fog_far(F, at), through;
    float3 d = camera_direction(F, float2(at) + 0.5f + F.jitter, F.size);
    float3 light = finite_or_zero(tame(F, fog_light(F, F.camera_position, d, t, false, rng, through)));
    // The place that the fog's light mostly comes from says where to look in the last frame.
    float2 was = place_before(F, float4(F.camera_position + d * (t * 0.5f), 1.0f));
    if (F.relight == 0u && F.reset == 0u && F.resized == 0u && all(was > 0.0f) && all(was < 1.0f)) {
        float4 old = tex_clamp(F.fog_before, was);
        // A ray that ends elsewhere has a longer or shorter way through the same air. The short way in front of a near thing
        // says little about a long one, so its light grows by no more than two.
        float hid = 1.0f - exp(-fog_ray(F, F.camera_position, d, old.a).depth);
        float k = abs(old.a - t) < 0.25f * max(old.a, t) ? FOG_KEEP : 0.35f;
        if (hid > 1e-5f) light = mix(old.rgb * min((1.0f - through) / hid, 2.0f), light, k);
    }
    tex_write(F.fog_out, px, float4(light, t));
}

KERNEL(smooth_fog) {
    int2 size = int2(tex_size(F.fog_now));
    float4 own = tex_read(F.fog_now, px);
    float3 sum = float3(0.0f);
    float weight = 0.0f;
    for (int y = -3; y <= 3; y++) {
        for (int x = -3; x <= 3; x++) {
            int2 p = int2(px) + int2(x, y);
            if (p.x < 0 || p.y < 0 || p.x >= size.x || p.y >= size.y) continue;
            float4 c = tex_read(F.fog_now, uint2(p));
            // Lone bright specks weigh little, after Karis 2013.
            float w = exp(-float(x * x + y * y) * 0.14f) * exp(-abs(c.a - own.a) / (0.1f * own.a + 0.1f)) / (luminance(c.rgb) * F.state[0].exposure + 0.1f);
            sum += c.rgb * w;
            weight += w;
        }
    }
    tex_write(F.fog_smooth_out, px, float4(sum / weight, own.a));
}

// Lays the fog over the picture: its light, and how much it hides.
KERNEL(cover_fog) {
    float t = fog_far(F, px);
    float2 at = (float2(px) + 0.5f) * 0.5f - 0.5f, base = floor(at), u = at - base;
    int2 size = int2(tex_size(F.fog_smooth));
    float3 sum = float3(0.0f);
    float weight = 1e-6f;
    for (int i = 0; i < 4; i++) {
        int2 o = int2(i & 1, i >> 1), p = clamp(int2(base) + o, int2(0), size - 1);
        float4 c = tex_read(F.fog_smooth, uint2(p));
        float w = (o.x == 0 ? 1.0f - u.x : u.x) * (o.y == 0 ? 1.0f - u.y : u.y) * (exp(-abs(c.a - t) / (0.05f * t + 0.05f)) + 1e-3f);
        sum += c.rgb * w;
        weight += w;
    }
    float hides = 1.0f - exp(-fog_ray(F, F.camera_position, camera_direction(F, float2(px) + 0.5f + F.jitter, F.size), t).depth);
    tex_write(F.overlay_out, px, float4(sum / weight, hides));
}
