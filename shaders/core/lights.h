// Picks points on glowing triangles, each triangle by its share of the scene's light.

struct LightSample {
    float3 dir;
    float distance;
    float3 radiance;
    // Per solid angle.
    float pdf;
};

uint pick_light(FRAME, float u, OUT(float) chance) {
    float x = u * float(F.light_count);
    uint i = min(uint(x), F.light_count - 1u);
    Alias a = F.aliases[i];
    bool stay = x - float(i) < a.keep;
    chance = stay ? a.pdf : a.other_pdf;
    return stay ? i : a.other;
}

float3 light_point(Light l, float2 u) {
    float r = sqrt(u.x);
    return float3(l.p) + float3(l.e1) * (r * (1.0f - u.y)) + float3(l.e2) * (r * u.y);
}

// `chance` is that of the triangle itself.
LightSample light_from(FRAME, Light l, float3 to_point, float chance) {
    LightSample s;
    float d2 = max(dot(to_point, to_point), 1e-8f);
    s.distance = sqrt(d2);
    s.dir = to_point / s.distance;
    float3 n = cross(float3(l.e1), float3(l.e2));
    float c = abs(dot(n, s.dir)) / max(length(n), 1e-20f);
    s.pdf = c > 1e-5f ? chance * d2 / (c * l.area) : 0.0f;
    s.radiance = c > 1e-5f ? float3(l.radiance) * lamp_power(F, l.flags) : float3(0.0f);
    return s;
}

// Whether smooth surfaces aim rays at lamps. By day the lamps that rays meet by chance are too dim to stand out.
bool aims_at_lamps(FRAME) { return F.lamp_count > 0u && F.state[0].exposure > 0.1f; }

// A place that mirrors, seen from `v`. `alpha` holds its roughness and how far it is bent within the pixel.
struct Gloss { float3 p, n, v; float alpha; };

// The chance per solid angle that light from `dir` is mirrored to the eye.
float gloss_towards(Gloss g, float3 dir) {
    // The difference of the normals keeps more digits than their cosine.
    float3 h = normalize(g.v + dir);
    float a2 = sq(g.alpha), c = saturate(dot(h, g.n)), nov = max(dot(g.n, g.v), 1e-3f);
    float3 off = h - g.n * c;
    float d = dot(off, off) + c * c * a2;
    return a2 / (PI * d * d) / (2.0f * (nov + sqrt(a2 + (1.0f - a2) * nov * nov)));
}

// Lamps that look small to a mirror are aimed at. Large ones are met by the mirror's own ray often enough.
bool is_small_lamp(FRAME, Lamp l, Gloss g, OUT(float3) to) {
    to = float3(F.lights[l.light].p) + float3(l.middle) - g.p;
    return sq(l.radius) < sq(2.0f * g.alpha) * dot(to, to);
}
bool is_small_lamp(FRAME, uint light, Gloss g) {
    float3 to;
    return F.lights[light].share > 0.0f && is_small_lamp(F, F.lamps[F.lights[light].lamp], g, to);
}

// A light of the lamp, by its share of the lamp's light.
uint part_of_lamp(FRAME, Lamp l, float u) {
    uint low = l.first_part, high = l.first_part + l.parts - 1u;
    while (low < high) {
        uint mid = (low + high) / 2u;
        if (F.lamp_parts[mid].upto < u) low = mid + 1u; else high = mid;
    }
    return F.lamp_parts[low].light;
}

// Picks a point on one of the small lamps, each lamp by the light of it that is mirrored. The radiance is that which is
// mirrored, over the chance to pick this point.
LightSample aim_at_lamp(FRAME, Gloss g, INOUT(uint) rng) {
    LightSample s;
    s.pdf = 0.0f;
    s.dir = g.n;
    s.distance = 0.0f;
    s.radiance = float3(0.0f);
    // By how much plain lamps, lanterns and signs are brighter than their material says.
    float plain = luminance(lamp_power(F, 0u)), lantern = luminance(lamp_power(F, MATERIAL_LANTERN)), sign_ = luminance(lamp_power(F, MATERIAL_SIGN));
    float u = random(rng), all_ = 0.0f, best = 0.0f;
    uint lamp = 0u;
    for (uint i = 0u; i < F.lamp_count; i++) {
        Lamp l = F.lamps[i];
        float3 to;
        if (!is_small_lamp(F, l, g, to) || dot(to, g.n) <= 0.0f) continue;
        float d2 = dot(to, to), w = l.power * ((l.flags & MATERIAL_LANTERN) != 0u ? lantern : (l.flags & MATERIAL_SIGN) != 0u ? sign_ : plain) * gloss_towards(g, to / sqrt(d2)) / d2;
        if (!(w > 0.0f)) continue;
        all_ += w;
        float q = w / all_;
        if (u < q) { u /= q; lamp = i; best = w; } else u = (u - q) / (1.0f - q);
    }
    if (best <= 0.0f) return s;
    Light l = F.lights[part_of_lamp(F, F.lamps[lamp], random(rng))];
    s = light_from(F, l, light_point(l, random2(rng)) - g.p, best / all_ * l.share);
    s.radiance = s.pdf > 0.0f && dot(s.dir, g.n) > 0.0f ? s.radiance * (gloss_towards(g, s.dir) / s.pdf) : float3(0.0f);
    return s;
}
