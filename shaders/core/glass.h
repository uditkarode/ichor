// How light goes on at glass: thin panes let it pass straight, and solid pieces and drinks bend it.

// Between water at 1.33 and glass at 1.5.
#define SOLID_INDEX 1.42f

// How much a surface of glass mirrors. A pane does so on both of its faces.
float glass_mirrors(Surface s, float3 dir, bool inside) {
    float c = saturate(-dot(s.n, dir));
    if ((s.flags & MATERIAL_SOLID) != 0u) return fresnel_dielectric(c, inside ? 1.0f / SOLID_INDEX : SOLID_INDEX);
    float one = fresnel_dielectric(c, 1.5f);
    return 2.0f * one / (1.0f + one);
}

// What glass takes out of light at one of its surfaces. `t` is the way to it from the last one.
float3 glass_tint(Surface s, float t, bool inside) {
    if (s.depth <= 0.0f) return s.tint;
    return inside ? pow(s.tint, float3(t / s.depth)) : float3(1.0f);
}

// Sends a ray on behind a surface of glass, or back into it where nothing gets out. `inside` tells whether it is in a solid
// piece.
void pass_glass(Surface s, INOUT(Ray) r, INOUT(bool) inside) {
    r.origin = offset_origin(s.p, -s.ng);
    if ((s.flags & MATERIAL_SOLID) == 0u) return;
    float3 to = refract(r.dir, s.n, inside ? SOLID_INDEX : 1.0f / SOLID_INDEX);
    if (dot(to, to) > 0.0f) {
        r.dir = normalize(to);
        inside = !inside;
        return;
    }
    r.dir = reflect(r.dir, s.n);
    r.origin = offset_origin(s.p, s.ng);
}

// The sun in curved glass, where its image is much smaller than a pixel: as on a rough surface whose normals vary as much as
// those of the glass do within `width`. `flat_` says that this is too flat for that, so that the ray that shows what is
// mirrored shows the sun too.
float3 sun_in_glass(FRAME, Hit h, Surface s, float3 dir, float width, float mirrors, INOUT(uint) rng, OUT(bool) flat_) {
    flat_ = true;
    float nol = dot(s.n, F.sun_direction), nov = -dot(s.n, dir);
    if (nol <= 0.0f || nov <= 0.01f || F.sun_illuminance.x <= 0.0f) return float3(0.0f);
    Instance i = F.instances[h.instance];
    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 a = unpack_direction(F.vertices[v.x].normal), b = unpack_direction(F.vertices[v.y].normal), c = unpack_direction(F.vertices[v.z].normal);
    float3 p = F.positions[v.x], e1 = instance_vector(i, float3(F.positions[v.y]) - p), e2 = instance_vector(i, float3(F.positions[v.z]) - p);
    float bent = max(length(b - a) / max(length(e1), 1e-6f), length(c - a) / max(length(e2), 1e-6f)) * width;
    if (bent < SUN_RADIUS) return float3(0.0f);
    flat_ = false;
    float rough = min(bent * 0.5f, 0.3f), a2 = rough * rough;
    float noh = saturate(dot(s.n, normalize(F.sun_direction - dir))), d = ggx_d(a2, noh);
    if (d * mirrors < 0.02f || !trace_open(F, offset_origin(s.p, s.ng), sun_sample(F, random2(rng)), 1e6f)) return float3(0.0f);
    return min(sun_at(F, s.p) * (mirrors * d * smith_v(a2, nol, nov) * nol), float3(brightest(F)));
}
