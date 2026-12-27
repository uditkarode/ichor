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
