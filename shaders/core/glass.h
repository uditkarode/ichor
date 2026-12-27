// How light goes on at glass: thin panes let it pass straight, and solid pieces and drinks bend it. Where a drink touches its
// glass there is one surface, whose material has the index of refraction of the drink over that of the glass.

// What happens to a ray at a surface of glass.
struct Crossing {
    bool solid;
    // Whether the ray gets out of what the surface belongs to.
    bool leaves;
    // The index of refraction that the ray comes from over the one that it goes to.
    float ratio;
    // The share of light that is mirrored. A pane does so on both of its faces.
    float mirrors;
    // What is left of light after its way here through colored glass.
    float3 tint;
};

Crossing cross_glass(FRAME, Hit h, Surface s, float3 dir) {
    Crossing c;
    float facing = saturate(-dot(s.n, dir));
    c.solid = (s.flags & MATERIAL_SOLID) != 0u;
    c.leaves = false;
    c.ratio = 1.0f;
    if (!c.solid) {
        float one = fresnel_dielectric(facing, 1.5f);
        c.mirrors = 2.0f * one / (1.0f + one);
        c.tint = s.tint;
        return c;
    }
    float index = F.materials[F.instances[h.instance].material].index;
    c.leaves = dot(hit_normal(F, h), dir) > 0.0f;
    c.ratio = c.leaves ? index : 1.0f / index;
    c.mirrors = fresnel_dielectric(facing, 1.0f / c.ratio);
    c.tint = s.depth <= 0.0f ? s.tint : c.leaves ? pow(s.tint, float3(h.t / s.depth)) : float3(1.0f);
    return c;
}

// Sends a ray on behind a surface of glass, or back where nothing gets through.
void pass_glass(Surface s, Crossing c, INOUT(Ray) r) {
    r.origin = offset_origin(s.p, -s.ng);
    if (!c.solid) return;
    float3 to = refract(r.dir, s.n, c.ratio);
    if (dot(to, to) > 0.0f) {
        r.dir = normalize(to);
        return;
    }
    r.dir = reflect(r.dir, s.n);
    r.origin = offset_origin(s.p, s.ng);
}

// The sun in curved glass, where its image is much smaller than a pixel: as on a rough surface whose normals vary as much as
// those of the glass do within `width`.
float3 sun_in_glass(FRAME, Hit h, Surface s, float3 dir, float width, float mirrors, INOUT(uint) rng) {
    float nol = dot(s.n, F.sun_direction), nov = -dot(s.n, dir);
    if (nol <= 0.0f || nov <= 0.01f || F.sun_illuminance.x <= 0.0f) return float3(0.0f);
    Instance i = F.instances[h.instance];
    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 a = unpack_direction(F.vertices[v.x].normal), b = unpack_direction(F.vertices[v.y].normal), c = unpack_direction(F.vertices[v.z].normal);
    float3 p = F.positions[v.x], e1 = instance_vector(i, float3(F.positions[v.y]) - p), e2 = instance_vector(i, float3(F.positions[v.z]) - p);
    float bent = max(length(b - a) / max(length(e1), 1e-6f), length(c - a) / max(length(e2), 1e-6f)) * width;
    if (bent < SUN_RADIUS) return float3(0.0f);
    float rough = min(bent * 0.5f, 0.3f), a2 = rough * rough;
    float noh = saturate(dot(s.n, normalize(F.sun_direction - dir))), d = ggx_d(a2, noh);
    if (d * mirrors < 0.02f || !trace_open(F, offset_origin(s.p, s.ng), sun_sample(F, random2(rng)), 1e6f)) return float3(0.0f);
    return min(sun_at(F, s.p) * (mirrors * d * smith_v(a2, nol, nov) * nol), float3(brightest(F)));
}

// What is left of light that goes straight on through glass up to `far_`. Seen from the thinner side of a surface, as much gets
// through on the way out as on the way in.
float3 light_past_glass(FRAME, float3 origin, float3 dir, float far_, INOUT(uint) rng) {
    float3 left = float3(1.0f);
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = far_;
    float before = 0.0f;
    for (int i = 0; i < 12; i++) {
        Hit h;
        if (!trace_closest(F, r, MASK_GLASS, rng, h)) break;
        Material m = F.materials[F.instances[h.instance].material];
        float facing = dot(hit_normal(F, h), dir);
        if ((m.flags & MATERIAL_SOLID) != 0u) {
            left *= 1.0f - fresnel_dielectric(abs(facing), max(m.index, 1.0f / m.index));
            if (facing > 0.0f && m.depth > 0.0f) left *= pow(float3(m.base), float3((h.t - before) / m.depth));
        } else {
            float one = fresnel_dielectric(abs(facing), 1.5f);
            left *= float3(m.base) * ((1.0f - one) / (1.0f + one));
        }
        before = h.t;
        r.t_min = h.t * 1.00001f + 1e-5f;
    }
    return left;
}
