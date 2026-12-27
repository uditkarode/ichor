// Rays through the scene on Apple's ray tracing hardware.
//
// Every ray runs as if all triangles were solid, which the hardware does without calling back into the shader. A ray
// that stops at a hole starts again behind it.

typedef raytracing::intersector<raytracing::instancing, raytracing::triangle_data> Tracer;

static inline Tracer tracer(bool any) {
    Tracer t;
    t.assume_geometry_type(raytracing::geometry_type::triangle);
    t.force_opacity(raytracing::forced_opacity::opaque);
    t.accept_any_intersection(any);
    return t;
}

// The first thing on the way, with every hole in every leaf.
bool trace_closest(FRAME, Ray r, uint mask, INOUT(uint) rng, OUT(Hit) h) {
    Tracer t = tracer(false);
    for (int i = 0; i < 32; i++) {
        auto x = t.intersect(raytracing::ray(r.origin, r.dir, r.t_min, r.t_max), F.accel, mask);
        if (x.type == raytracing::intersection_type::none) return false;
        uint group = F.groups[x.instance_id];
        h.instance = (group & ~HAS_HOLES) + x.geometry_id;
        h.primitive = x.primitive_id;
        h.bary = x.triangle_barycentric_coord;
        h.t = x.distance;
        if ((group & HAS_HOLES) == 0u || alpha_stops(F, h.instance, h.primitive, h.bary, h.t, random(rng), (mask & MASK_SOLID) == 0u)) return true;
        r.t_min = h.t * 1.00001f + 1e-5f;
    }
    // Behind that many leaves there are only more of them.
    return true;
}

// How far it is to something that is in the way, with every hole in every leaf, or `t_max`. Solid things end most of these
// rays, and any of them will do.
float trace_until(FRAME, float3 origin, float3 dir, float t_max, INOUT(uint) rng) {
    auto x = tracer(true).intersect(raytracing::ray(origin, dir, 0.0f, t_max), F.accel, MASK_SOLID | MASK_SELF);
    if (x.type != raytracing::intersection_type::none) return x.distance;
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = t_max;
    Hit h;
    return trace_closest(F, r, MASK_HOLES | MASK_SELF_HOLES, rng, h) ? min(h.t, t_max * 0.999f) : t_max;
}
bool trace_visible(FRAME, float3 origin, float3 dir, float t_max, INOUT(uint) rng) { return trace_until(F, origin, dir, t_max, rng) == t_max; }

// The same questions for light between surfaces, where solid pieces stand for leaves.
bool trace_bounce(FRAME, float3 origin, float3 dir, OUT(Hit) h) {
    auto x = tracer(false).intersect(raytracing::ray(origin, dir, 0.0f, 1e6f), F.accel, MASK_SOLID | MASK_PROXY | MASK_SELF);
    if (x.type == raytracing::intersection_type::none) return false;
    h.instance = (F.groups[x.instance_id] & ~HAS_HOLES) + x.geometry_id;
    h.primitive = x.primitive_id;
    h.bary = x.triangle_barycentric_coord;
    h.t = x.distance;
    return true;
}
// The first solid thing or glass.
bool trace_pane(FRAME, float3 origin, float3 dir, OUT(Hit) h) {
    auto x = tracer(false).intersect(raytracing::ray(origin, dir, 0.0f, 1e6f), F.accel, MASK_SOLID | MASK_GLASS | MASK_PROXY | MASK_SELF);
    if (x.type == raytracing::intersection_type::none) return false;
    h.instance = (F.groups[x.instance_id] & ~HAS_HOLES) + x.geometry_id;
    h.primitive = x.primitive_id;
    h.bary = x.triangle_barycentric_coord;
    h.t = x.distance;
    return true;
}
// The first solid thing up to `t_max`.
bool trace_near(FRAME, float3 origin, float3 dir, float t_max, OUT(Hit) h) {
    auto x = tracer(false).intersect(raytracing::ray(origin, dir, 0.0f, t_max), F.accel, MASK_SOLID);
    h.t = x.distance;
    return x.type != raytracing::intersection_type::none;
}
bool trace_open(FRAME, float3 origin, float3 dir, float t_max) {
    auto x = tracer(true).intersect(raytracing::ray(origin, dir, 0.0f, t_max), F.accel, MASK_SOLID | MASK_PROXY | MASK_SELF);
    return x.type == raytracing::intersection_type::none;
}
