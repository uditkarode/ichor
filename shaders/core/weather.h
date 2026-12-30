// Clear air needs neither a screen-sized picture nor a full pass to zero it.
float4 overlay_at(FRAME, uint2 px) {
    if (F.covered == 0u) return float4(0.0f);
    return tex_read(F.overlay, px);
}

// Fog near the ground, and what rain does to it.

#define FOG_HEIGHT 25.0f
#define FOG_REACH F.fog_reach
#define FOG_FORWARD 0.55f
#define FOG_TRIES 8
// The cells that keep the light in fog, as in `pkg/render/renderer.blood`.
#define FOG_ACROSS 160
#define FOG_HIGH 90
#define FOG_DEEP 64

// The fog along a ray up to `t`: its density at the origin, and how fast it thins out along the way.
struct FogRay { float density; float thinning; float depth; };

FogRay fog_ray(FRAME, float3 origin, float3 dir, float t) {
    FogRay r;
    r.density = F.fog * exp(-max(origin.y, 0.0f) / FOG_HEIGHT);
    r.thinning = dir.y / FOG_HEIGHT;
    float x = clamp(r.thinning * t, -8.0f, 60.0f);
    r.depth = abs(x) < 1e-3f ? r.density * t : r.density * (1.0f - exp(-x)) / r.thinning;
    return r;
}
// Where the fog has reached the optical depth `depth`.
float fog_distance(FogRay r, float depth) {
    float x = depth * r.thinning / max(r.density, 1e-9f);
    return abs(x) < 1e-3f ? depth / max(r.density, 1e-9f) : -log(max(1.0f - x, 1e-6f)) / r.thinning;
}

// Light of the scene's lamps that fog or drops at `p` send back along `dir`, from one shadow ray to the best of a few of them.
// `share` is how much of it the picture shows. Rare bright samples are cut off, unless the answer has to be `exact`.
float3 lamps_in_air(FRAME, float3 p, float3 dir, bool drops, int tries, float share, bool exact, INOUT(uint) rng) {
    float total = 0.0f, best = 0.0f, far_ = 0.0f;
    float3 lamp = float3(0.0f), to = dir;
    if (F.light_count == 0u) return lamp;
    uint cell = lamp_cell(F, p, float3(random2(rng), random(rng))), slot = NO_HIT;
    float rest = lamp_rest(F, cell);
    for (int i = 0; i < tries; i++) {
        LampPick x = pick_lamp(F, cell, rest, (float(i) + random(rng)) / float(tries), random(rng));
        Light l = F.lights[x.light];
        LightSample s = light_from(F, l, light_point(l, random2(rng)) - p, x.chance);
        if (s.pdf <= 0.0f) continue;
        float c = dot(dir, s.dir);
        float3 e = s.radiance * (drops ? drop_shine(c) : phase_mie(c, FOG_FORWARD));
        float target_ = luminance(e) * x.seen, w = target_ / s.pdf;
        total += w;
        if (random(rng) * total < w) { best = target_; lamp = e; to = s.dir; far_ = s.distance; slot = x.slot; }
    }
    float keep = worth_a_ray(F, total / float(tries) * share);
    if (best <= 0.0f || random(rng) >= keep) return float3(0.0f);
    bool arrives = trace_open(F, p, to, lamp_reach(far_));
    note_lamp(F, cell, slot, arrives);
    if (!arrives) return float3(0.0f);
    lamp *= total / (best * float(tries) * keep);
    return exact ? lamp : tame(F, lamp * 10.0f) * 0.1f;
}

// Light that fog at `p` sends back along the ray, if it stopped all of it. The picture shows the share `gone` of that.
float3 light_in_fog(FRAME, float3 p, float3 dir, float gone, bool exact, INOUT(uint) rng) {
    float3 light = float3(0.0f);
    // By day the sun and the light from all around take turns, which spares a ray.
    float3 sunlight = sun_at(F, p);
    bool day = F.sun_direction.y > -0.02f && shows(F, sunlight), sun = day && random(rng) < 0.5f;
    float turns = day ? 2.0f : 1.0f;
    if (sun) {
        float3 d = sun_sample(F, random2(rng)), e = sunlight * (turns * phase_mie(dot(dir, d), FOG_FORWARD));
        float keep = worth_a_ray(F, luminance(e) * gone);
        if (random(rng) < keep && trace_open(F, p, d, 1e6f)) light += e / keep;
    }
    light += lamps_in_air(F, p, dir, false, FOG_TRIES, 3.0f * gone, exact, rng);

    // Light from all around, from the sky or out of the cache. It is about as bright as the sky or as the picture.
    float keep = sun ? 0.0f : worth_a_ray(F, max(luminance(float3(F.state[0].above)), 0.18f / max(F.state[0].exposure, 1e-9f)) * turns * gone);
    if (random(rng) >= keep) return light;
    float z = 1.0f - 2.0f * random(rng), s = sqrt(max(0.0f, 1.0f - z * z)), phi = TAU * random(rng);
    float3 d = float3(s * cos(phi), z, s * sin(phi)), all, sunless;
    Hit h;
    if (!trace_bounce(F, p, d, h)) light += sky_radiance(F, d) * (turns / keep);
    else {
        Bounce b = rough_bounce(F, p + d * h.t, d, h);
        pick_side(b, rng);
        if (cache_light(F, b.p, b.ng, 1e6f, rng, all, sunless)) light += b.white * all * (turns / keep);
    }
    return light;
}
// Light that the fog up to `t` sends back along the ray, from one point in it. `through` is what still passes.
float3 fog_light(FRAME, float3 origin, float3 dir, float t, bool exact, INOUT(uint) rng, OUT(float) through) {
    FogRay r = fog_ray(F, origin, dir, min(t, FOG_REACH));
    through = exp(-r.depth);
    float gone = 1.0f - through;
    if (gone < 1e-5f) return float3(0.0f);
    float3 p = origin + dir * fog_distance(r, -log(1.0f - random(rng) * gone));
    return light_in_fog(F, p, dir, gone, exact, rng) * gone;
}

float lattice(int2 p) { return float(hash1(uint(p.x) * 73856093u ^ uint(p.y) * 19349663u) >> 8) * (1.0f / 16777216.0f); }
float value_noise(float2 p) {
    float2 f = floor(p), u = p - f;
    int2 i = int2(f);
    u = u * u * (3.0f - 2.0f * u);
    return mix(mix(lattice(i), lattice(i + int2(1, 0)), u.x), mix(lattice(i + int2(0, 1)), lattice(i + int2(1, 1)), u.x), u.y);
}

// Whether rain gets to a place. People leave no dry shadow: cloth spreads the water, and they rarely stand still for long.
bool rained_on(FRAME, float3 p) {
    for (int i = 0; i < 8; i++) {
        Hit h;
        if (!trace_bounce(F, p, float3(0.0f, 1.0f, 0.0f), h)) return true;
        if ((F.materials[F.instances[h.instance].material].flags & (MATERIAL_PERSON | MATERIAL_STRANDS)) == 0u) return false;
        p.y += h.t + 1e-3f;
    }
    return true;
}

// Rain makes what lies under the open sky darker and smoother, and fills hollows with water.
void soak(FRAME, INOUT(Surface) s, bool still) {
    s.water = 0.0f;
    bool person = (s.flags & MATERIAL_PERSON) != 0u;
    float open_ = F.wet * (person ? smoothstep(0.0f, 1.0f, s.smooth_.y) : smoothstep(0.25f, 0.65f, s.smooth_.y));
    if (open_ <= 0.0f || (s.flags & MATERIAL_PASSES) != 0u) return;
    if (!rained_on(F, offset_origin(s.p, s.ng))) return;
    float n = value_noise(s.p.xz * 0.45f) * 0.6f + value_noise(s.p.xz * 1.3f + 17.0f) * 0.3f + value_noise(s.p.xz * 5.0f + 31.0f) * 0.1f;
    // Water runs off metal and varnish, and off all that moves.
    float pores = (s.flags & MATERIAL_SKIN) != 0u ? 0.0f : 0.3f;
    bool clothes = person && (s.flags & SURFACE_MATTE) != 0u;
    if ((s.flags & SURFACE_MATTE) != 0u) pores = clothes ? 1.0f : mix(pores, 1.0f, smoothstep(0.5f, 0.8f, s.roughness) * (1.0f - s.metal));
    // Open ground lets it run off where a floor would hold it.
    float level_ = (s.flags & MATERIAL_LAND) != 0u ? smoothstep(0.985f, 0.998f, s.ng.y) : smoothstep(0.9f, 0.97f, s.ng.y);
    float pool = still ? smoothstep(0.0f, 0.06f, n - 1.0f + F.wet * 0.5f) * level_ * (1.0f - s.metal) * (1.0f - s.coat) : 0.0f;
    float dry = sqrt(sqrt(max(sq(sq(s.roughness)) - s.relief, 1e-6f)));
    s.diffuse *= mix(1.0f, mix(mix(1.0f, 0.6f, open_), 0.4f, pool), pores);
    // Clothes, grass and soil drink the water. On stone it stays as a film.
    float drinks = clothes ? 1.0f : (s.flags & MATERIAL_LAND) != 0u ? smoothstep(0.5f, 0.75f, s.roughness) : 0.0f;
    dry = mix(mix(dry, max(dry * mix(0.45f, 0.85f, drinks), min(dry, 0.08f)), open_), 0.03f, pool);
    s.f0 = mix(s.f0, float3(0.025f), max(pool, open_ * 0.5f * (1.0f - drinks)) * (1.0f - s.metal));
    if (still) s.water = max(pool, open_ * (1.0f - drinks) * (1.0f - s.metal) * (1.0f - s.coat));
    s.n = normalize(mix(s.n, s.ng, pool * 0.985f));
    s.roughness = min(sqrt(sqrt(sq(sq(dry)) + s.relief * (1.0f - pool) + 2.0f * RAIN_SLOPES * F.rain * sq(max(pool, open_ * 0.3f * (1.0f - drinks))))), 1.0f);
}
