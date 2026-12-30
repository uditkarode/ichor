// Flames, smoke and dust in front of the camera. They go over the picture as fog does, with what they give off and how much they
// hide. A plume is a shape in the air with a pattern of noise that flows through it, and rays go through it in small steps.
// `pkg/render/effects.blood` has the list, and those farther away are first in it.

#define PLUME_NODES 4u
#define PLUME_MEMORY 24.0f
#define PLUME_STEPS 18
// How much wider smoke gets for each meter that it rises.
#define SMOKE_SPREADS 0.18f
// Thousands of candelas for each square meter of a thick flame, and what a picture shows of that at most.
#define FLAME_LIGHT 24.0f
#define FLAME_SHOWN 2.0f

float dust_grown(Plume q) { return 1.0f - exp(-2.2f * q.since); }

// The middle of a plume at a height above its beginning.
float3 plume_middle(Plume q, float high) {
    if (q.kind == PLUME_DUST) return float3(q.at) + float3(q.drift) * dust_grown(q) + float3(0.0f, q.rise * dust_grown(q) + high, 0.0f);
    float age = high / max(q.rise, 0.01f);
    // The wind takes a moment to get hold of it.
    return float3(q.at) + float3(q.drift) * (age * age / (age + 0.6f)) + float3(0.0f, high, 0.0f);
}

// Light that smoke at `p` sends back along `dir` when it swallows none.
float3 light_in_plume(FRAME, float3 p, float3 dir, INOUT(uint) rng) {
    float3 light = lamps_in_air(F, p, dir, false, 8, 6.0f, false, rng), sun = sun_at(F, p) * phase_mie(dot(dir, F.sun_direction), 0.3f);
    float keep = max3(sun) > 0.0f ? worth_a_ray(F, luminance(sun)) : 0.0f;
    if (random(rng) < keep) light += sun * light_left(F, p, sun_sample(F, random2(rng)), 1e6f) / keep;
    float z = 1.0f - 2.0f * random(rng), s = sqrt(max(0.0f, 1.0f - z * z)), phi = TAU * random(rng);
    float3 d = float3(s * cos(phi), z, s * sin(phi)), all, sunless;
    Hit h;
    if (!trace_bounce(F, p, d, h)) return light + sky_radiance(F, d);
    Bounce b = rough_bounce(F, p + d * h.t, d, h);
    pick_side(b, rng);
    if (cache_light(F, b.p, b.ng, b.layer, 1e6f, rng, all, sunless)) light += b.white * all;
    return light;
}

// Gathers the light at some heights of each plume, and averages it over time.
KERNEL_LINE(light_plumes) {
    Plume q = F.plumes[px.x / PLUME_NODES];
    if (q.kind == PLUME_FIRE) return;
    uint node = px.x % PLUME_NODES, at = q.slot * PLUME_NODES + node, rng = random_seed(px, F.frame, 91u);
    PlumeLight old = F.plume_light[at];
    float known = q.fresh != 0u || F.reset != 0u || F.relight != 0u ? 0.0f : min(old.known, PLUME_MEMORY);
    // What is well known gets new light in every second frame.
    if (known > 8.0f && ((px.x + F.frame) & 1u) != 0u) return;
    int tries = known < 4.0f ? 8 : 3;
    float3 sum = float3(0.0f);
    for (int i = 0; i < tries; i++) {
        float high = mix(q.low.y, q.high.y, (float(node) + random(rng)) / float(PLUME_NODES)) - q.at.y;
        float3 p = q.kind == PLUME_DUST ? float3(q.low) + (float3(q.high) - float3(q.low)) * float3(0.3f + 0.4f * random(rng), 0.0f, 0.3f + 0.4f * random(rng)) : plume_middle(q, high);
        p.y = max(q.at.y + high, q.low.y + 0.03f);
        sum += light_in_plume(F, p, normalize(p - F.camera_position), rng);
    }
    sum = finite_or_zero(tame(F, sum / float(tries)));
    old.light = known > 0.0f ? mix(float3(old.light), sum, 1.0f / (known + 1.0f)) : sum;
    old.known = known + 1.0f;
    F.plume_light[at] = old;
}

float3 plume_light_at(FRAME, Plume q, float y) {
    float u = clamp((y - q.low.y) / max(q.high.y - q.low.y, 0.01f), 0.0f, 1.0f) * float(PLUME_NODES) - 0.5f, base = clamp(floor(u), 0.0f, float(PLUME_NODES - 2u));
    uint at = q.slot * PLUME_NODES + uint(base);
    return mix(float3(F.plume_light[at].light), float3(F.plume_light[at + 1u].light), saturate(u - base));
}

float plume_noise(FRAME, float3 p) { return volume_repeat(F.cloud_shape, p).x; }

// How thick smoke or dust is at a point, as a share of how thick it is where it begins. `fine` looks at small swirls too.
float smoke_at(FRAME, Plume q, float3 p, bool fine) {
    float3 v = p - plume_middle(q, q.kind == PLUME_DUST ? 0.0f : p.y - q.at.y);
    if (q.kind == PLUME_DUST) {
        float r = q.size * (0.16f + 0.5f * dust_grown(q));
        v.y *= 1.35f;
        float d = length(v) / r;
        if (d > 1.5f) return 0.0f;
        float3 u = v / r * 0.24f + float3(q.seed, 0.02f * q.since, q.seed * 1.7f);
        float n = plume_noise(F, u) - 0.45f;
        if (fine) n = n * 0.7f + (plume_noise(F, u * 2.7f + 0.3f) - 0.45f) * 0.45f;
        return smoothstep(0.0f, 0.7f, 1.0f - d + n * 1.5f) * pow(0.16f * q.size / r, 1.3f) * sq(saturate(1.0f - q.since / q.lasts));
    }
    float high = p.y - q.at.y, age = high / q.rise, last = min(q.since, q.lasts);
    if (high < 0.0f || age > last) return 0.0f;
    float r = q.size * 0.5f + SMOKE_SPREADS * high, d = length(v.xz) / r;
    if (d > 1.6f) return 0.0f;
    // What rose from the beginning at the same moment stays together.
    float3 u = float3(v.x / r * 0.21f + q.seed, (q.since - age) * (q.rise + 0.6f * length(float3(q.drift))) / (q.size + 0.3f) * 0.3f, v.z / r * 0.21f + q.seed * 1.7f);
    float n = plume_noise(F, u) - 0.45f;
    if (fine) n = n * 0.7f + (plume_noise(F, float3(v.x, v.y - q.rise * q.since, v.z) * (0.55f / (q.size + 0.3f)) + q.seed) - 0.45f) * 0.7f;
    float shape = smoothstep(0.0f, 0.8f, 1.0f - d + n * 2.0f), fades = sq(saturate(1.0f - age / q.lasts)) * smoothstep(0.0f, 0.6f, last - age + (q.since > q.lasts ? 0.6f : 0.0f));
    if (q.ended >= 0.0f) fades *= smoothstep(0.0f, 0.5f, age - q.ended);
    return shape * fades * smoothstep(0.0f, 0.5f * q.size, high) * pow(q.size * 0.5f / r, 1.2f);
}

// The part of a way that smoke can be on. The box around a plume that the wind bends is mostly empty.
#define PLUME_LOOKS 16
bool find_smoke(Plume q, float3 origin, float3 dir, INOUT(float) from, INOUT(float) to) {
    float step_ = (to - from) / float(PLUME_LOOKS), first = 1e9f, last = -1e9f;
    for (int i = 0; i <= PLUME_LOOKS; i++) {
        float t = from + float(i) * step_;
        float3 p = origin + dir * t, v = p - plume_middle(q, max(p.y - q.at.y, 0.0f));
        if (length(v.xz) > (q.size * 0.5f + SMOKE_SPREADS * max(p.y - q.at.y, 0.0f)) * 1.6f + step_ * 0.7f) continue;
        first = min(first, t);
        last = max(last, t);
    }
    from = max(from, first - step_ * 0.5f);
    to = min(to, last + step_ * 0.5f);
    return from < to;
}

float4 look_through_smoke(FRAME, Plume q, float3 origin, float3 dir, float from, float to, float u) {
    if (q.kind == PLUME_SMOKE && !find_smoke(q, origin, dir, from, to)) return float4(0.0f);
    float step_ = (to - from) / float(PLUME_STEPS), through = 1.0f;
    float3 light = float3(0.0f);
    for (int i = 0; i < PLUME_STEPS && through > 0.02f; i++) {
        float3 p = origin + dir * (from + (float(i) + u) * step_);
        float here = smoke_at(F, q, p, true);
        if (here <= 0.002f) continue;
        // Its upper side is lighter, since most light comes from above.
        float above = smoke_at(F, q, p + float3(0.0f, 0.3f * q.size, 0.0f), false), stays = exp(-here * q.thick / q.size * step_);
        light += plume_light_at(F, q, p.y) * (through * (1.0f - stays) * mix(0.45f, 1.15f, exp(-1.4f * q.thick * above)));
        through *= stays;
    }
    // Light that it sends back meets more of it, and the lighter it is, the more of that comes out in the end.
    return float4(light * float3(q.color) * (1.0f + float3(q.color)), 1.0f - through);
}

// Fire stays as orange as eyes know it when its own light is what the camera takes for white.
float3 of_fire(FRAME, float3 color) { return color * mix(float3(1.0f), max(float3(F.state[0].white), float3(0.05f)) / max(luminance(float3(F.state[0].white)), 0.05f), 0.85f); }
float3 flame_color(float heat) { return mix(mix(float3(1.0f, 0.08f, 0.004f), float3(1.0f, 0.16f, 0.01f), smoothstep(0.0f, 0.55f, heat)), float3(1.0f, 0.38f, 0.05f), smoothstep(0.45f, 1.0f, heat)); }

float4 look_through_fire(FRAME, Plume q, float3 origin, float3 dir, float from, float to, float u) {
    float step_ = (to - from) / float(PLUME_STEPS), through = 1.0f, tall = 2.3f * q.size * max(q.strength, 0.05f), flows = q.rise * q.since;
    float shine = min(FLAME_LIGHT, FLAME_SHOWN / max(F.state[0].exposure, 1e-9f));
    float3 light = float3(0.0f);
    for (int i = 0; i < PLUME_STEPS; i++) {
        float3 v = origin + dir * (from + (float(i) + u) * step_) - float3(q.at);
        float y = v.y / tall;
        if (y <= 0.0f || y >= 1.25f) continue;
        float n = plume_noise(F, float3(v.x, v.y * 0.5f - flows, v.z) / (q.size * 3.4f) + float3(q.seed, 0.0f, q.seed * 1.7f)) - 0.45f;
        v.xz += float2(n, -n) * (q.size * 0.5f * y) + float3(q.drift).xz * (y * y * 0.12f);
        float m = plume_noise(F, float3(v.x, v.y * 0.42f - flows * 1.25f, v.z) / (q.size * 1.5f) + float3(q.seed * 2.3f, 0.4f, q.seed)) - 0.45f;
        // It is widest a little above its beginning, and tongues of it reach up.
        float wide = q.size * 0.5f * mix(0.85f, 1.0f, smoothstep(0.0f, 0.2f, y)) * (1.0f - 0.55f * y);
        float body = 1.0f - length(v.xz) / max(wide, 1e-3f), heat = saturate((body * 1.2f - y * 1.25f + n * 1.5f * (0.4f + 0.8f * y) + m * 2.0f * (0.35f + 0.8f * y) + 0.16f) * 1.25f) * smoothstep(0.0f, 0.07f, y) * smoothstep(1.25f, 0.85f, y);
        if (heat <= 0.0f) continue;
        float dense = heat * heat * 3.0f / q.size, stays = exp(-dense * step_);
        light += flame_color(heat) * (through * (1.0f - stays) * mix(0.2f, 1.0f, heat));
        through *= stays;
    }
    // Light from behind goes through most of it.
    return float4(of_fire(F, light) * shine, 0.5f * (1.0f - through));
}

KERNEL(draw_plumes) {
    float t = fog_far(F, px);
    float3 o = F.camera_position, d = camera_direction(F, float2(px) + 0.5f + F.jitter, F.size);
    float4 all = float4(0.0f);
    uint rng = random_seed(px, F.frame, 92u);
    bool any_ = false;
    for (uint i = 0u; i < F.plume_count; i++) {
        Plume q = F.plumes[i];
        float3 a = (float3(q.low) - o) / d, b = (float3(q.high) - o) / d, near_ = min(a, b), away = max(a, b);
        float from = max(max(near_.x, near_.y), max(near_.z, 0.02f)), to = min(min(away.x, away.y), min(away.z, t));
        if (!(from < to)) continue;
        float u = random(rng);
        float4 c = q.kind == PLUME_FIRE ? look_through_fire(F, q, o, d, from, to, u) : look_through_smoke(F, q, o, d, from, to, u);
        all = float4(c.rgb + all.rgb * (1.0f - c.a), c.a + all.a * (1.0f - c.a));
        any_ = any_ || c.a > 0.0f;
    }
    if (!any_) return;
    float4 fog = tex_read(F.overlay_both, px);
    tex_write(F.overlay_both, px, float4(finite_or_zero(all.rgb + fog.rgb * (1.0f - all.a)), all.a + fog.a * (1.0f - all.a)));
}
