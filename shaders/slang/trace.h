// Rays through the scene with ray queries. `shaders/metal/trace.h` is its counterpart.

bool query_ray(FRAME, float3 origin, float3 dir, float t_min, float t_max, uint mask, uint flags, OUT(Hit) h, OUT(uint) group) {
    RayDesc r;
    r.Origin = origin;
    r.Direction = dir;
    r.TMin = t_min;
    r.TMax = t_max;
    RayQuery<RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q;
    q.TraceRayInline(F.accel, flags | RAY_FLAG_FORCE_OPAQUE, mask, r);
    q.Proceed();
    h = {};
    group = 0u;
    if (q.CommittedStatus() != COMMITTED_TRIANGLE_HIT) return false;
    group = F.groups[q.CommittedInstanceIndex()];
    h.instance = (group & ~HAS_HOLES) + q.CommittedGeometryIndex();
    h.primitive = q.CommittedPrimitiveIndex();
    h.bary = q.CommittedTriangleBarycentrics();
    h.t = q.CommittedRayT();
    return true;
}

bool trace_closest(FRAME, Ray r, uint mask, INOUT(uint) rng, OUT(Hit) h) {
    h = {};
    for (int i = 0; i < 32; i++) {
        uint group;
        if (!query_ray(F, r.origin, r.dir, r.t_min, r.t_max, mask, RAY_FLAG_NONE, h, group)) return false;
        if ((group & HAS_HOLES) == 0u || alpha_stops(F, h.instance, h.primitive, h.bary, h.t, random(rng), (mask & MASK_SOLID) == 0u)) return true;
        r.t_min = h.t * 1.00001f + 1e-5f;
    }
    // Behind that many leaves there are only more of them.
    return true;
}

float trace_until(FRAME, float3 origin, float3 dir, float t_max, INOUT(uint) rng) {
    Hit h;
    uint group;
    if (query_ray(F, origin, dir, 0.0f, t_max, MASK_SOLID | MASK_SELF, RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH, h, group)) return h.t;
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = t_max;
    return trace_closest(F, r, MASK_HOLES | MASK_SELF_HOLES, rng, h) ? min(h.t, t_max * 0.999f) : t_max;
}
bool trace_visible(FRAME, float3 origin, float3 dir, float t_max, INOUT(uint) rng) { return trace_until(F, origin, dir, t_max, rng) == t_max; }

bool trace_bounce(FRAME, float3 origin, float3 dir, OUT(Hit) h) {
    uint group;
    return query_ray(F, origin, dir, 0.0f, 1e6f, MASK_SOLID | MASK_PROXY | MASK_SELF, RAY_FLAG_NONE, h, group);
}
// The first solid thing or glass.
bool trace_pane(FRAME, float3 origin, float3 dir, OUT(Hit) h) {
    uint group;
    return query_ray(F, origin, dir, 0.0f, 1e6f, MASK_SOLID | MASK_GLASS | MASK_PROXY | MASK_SELF, RAY_FLAG_NONE, h, group);
}
bool trace_near(FRAME, float3 origin, float3 dir, float t_max, OUT(Hit) h) {
    uint group;
    return query_ray(F, origin, dir, 0.0f, t_max, MASK_SOLID, RAY_FLAG_NONE, h, group);
}
bool trace_open(FRAME, float3 origin, float3 dir, float t_max) {
    Hit h;
    uint group;
    return !query_ray(F, origin, dir, 0.0f, t_max, MASK_SOLID | MASK_PROXY | MASK_SELF, RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH, h, group);
}
