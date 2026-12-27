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

// How much light of a lamp a smooth surface mirrors towards `v`, up to a factor that all lamps share. `a2` is the square of
// the surface's alpha, and `power` is from `lamp_powers`.
float lamp_mirrored(FRAME, uint at, float3 p, float3 n, float3 v, float a2, float3 power) {
    Lamp l = F.lamps[at];
    float3 to = float3(F.lights[l.light].p) + float3(l.middle) - p;
    float d2 = max(dot(to, to), 1e-8f), reach = max(d2, sq(l.radius)), wide = l.radius / sqrt(reach);
    float3 dir = to / sqrt(d2);
    if (dot(dir, n) <= -wide) return 0.0f;
    // A large lamp has a wide spot. The normal turns half as far as the mirrored direction.
    a2 = min(a2 + sq(wide * 0.5f), 1.0f);
    float3 h = normalize(v + dir);
    float c = saturate(dot(h, n)), off = dot(h - n * c, h - n * c), d = off + c * c * a2;
    return l.power * ((l.flags & MATERIAL_LANTERN) != 0u ? power.y : (l.flags & MATERIAL_SIGN) != 0u ? power.z : power.x) * a2 / (d * d * reach);
}
// By how much plain lamps, lanterns and signs are brighter than their material says.
float3 lamp_powers(FRAME) { return float3(luminance(lamp_power(F, 0u)), luminance(lamp_power(F, MATERIAL_LANTERN)), luminance(lamp_power(F, MATERIAL_SIGN))); }

// Picks the lamp that a smooth surface mirrors towards `v`, each by its share of that light, and returns all of that light.
float pick_mirrored_lamp(FRAME, float3 p, float3 n, float3 v, float roughness, float u, OUT(uint) lamp, OUT(float) chance) {
    float a2 = sq(sq(roughness)), all_ = 0.0f, best = 0.0f;
    float3 power = lamp_powers(F);
    lamp = 0u;
    for (uint i = 0u; i < F.lamp_count; i++) {
        float w = lamp_mirrored(F, i, p, n, v, a2, power);
        if (!(w > 0.0f)) continue;
        all_ += w;
        float q = w / all_;
        if (u < q) { u /= q; lamp = i; best = w; } else u = (u - q) / (1.0f - q);
    }
    chance = all_ > 0.0f ? best / all_ : 0.0f;
    return all_;
}
// The chance per area that `pick_mirrored_lamp` and `part_of_lamp` lead to a point on this light.
float mirrored_lamp_pdf(FRAME, uint light, float3 p, float3 n, float3 v, float roughness) {
    Light l = F.lights[light];
    uint lamp;
    float chance, all_ = pick_mirrored_lamp(F, p, n, v, roughness, 0.5f, lamp, chance);
    return all_ > 0.0f ? lamp_mirrored(F, l.lamp, p, n, v, sq(sq(roughness)), lamp_powers(F)) / all_ * l.share / max(l.area, 1e-12f) : 0.0f;
}

// A light of the lamp, by its share of the lamp's light.
uint part_of_lamp(FRAME, uint lamp, float u) {
    Lamp l = F.lamps[lamp];
    uint low = l.first_part, high = l.first_part + l.parts - 1u;
    while (low < high) {
        uint mid = (low + high) / 2u;
        if (F.lamp_parts[mid].upto < u) low = mid + 1u; else high = mid;
    }
    return F.lamp_parts[low].light;
}
