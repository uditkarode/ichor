// Rays through the scene with ray queries. `shaders/metal/trace.h` is its counterpart.

RayDesc ray_desc(float3 origin, float3 dir, float t_min, float t_max) {
    RayDesc r;
    r.Origin = origin;
    r.Direction = dir;
    r.TMin = t_min;
    r.TMax = t_max;
    return r;
}

bool hit_of(FRAME, RayQuery<RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> q, OUT(Hit) h) {
    h = {};
    if (q.CommittedStatus() != COMMITTED_TRIANGLE_HIT) return false;
    uint first = q.CommittedInstanceID();
    if (first == 0xffffffu) first = F.groups[q.CommittedInstanceIndex()];
    h.instance = first + q.CommittedGeometryIndex();
    h.primitive = q.CommittedPrimitiveIndex();
    h.bary = q.CommittedTriangleBarycentrics();
    h.t = q.CommittedRayT();
    return true;
}

// Each invocation finishes a trace before it starts the next one.
// Reuse its ray query even when the compiler inlines many trace calls.
static RayQuery<RAY_FLAG_SKIP_PROCEDURAL_PRIMITIVES> ray_query;

bool query_solid(FRAME, RayDesc r, uint mask, uint flags, OUT(Hit) h) {
    ray_query.TraceRayInline(F.accel, flags | RAY_FLAG_FORCE_OPAQUE, mask, r);
    ray_query.Proceed();
    return hit_of(F, ray_query, h);
}

// The query stops at each triangle that is not opaque, for a look at its texture. With micromaps it stops only where they leave
// that open. NVIDIA's driver ignores them in shaders that do not declare the capability.
bool query_holes(FRAME, RayDesc r, uint mask, uint flags, bool light, OUT(Hit) h) {
#ifdef MICROMAPS
    spirv_asm { OpCapability RayTracingOpacityMicromapEXT; OpExtension "SPV_EXT_opacity_micromap"; };
#endif
    ray_query.TraceRayInline(F.accel, flags, mask, r);
    while (ray_query.Proceed()) {
        COUNT(COUNT_HOLES);
        uint first = ray_query.CandidateInstanceID();
        if (first == 0xffffffu) first = F.groups[ray_query.CandidateInstanceIndex()];
        uint instance = first + ray_query.CandidateGeometryIndex();
        if (alpha_stops(F, instance, ray_query.CandidatePrimitiveIndex(), ray_query.CandidateTriangleBarycentrics(), ray_query.CandidateTriangleRayT(), light)) ray_query.CommitNonOpaqueTriangleHit();
    }
    return hit_of(F, ray_query, h);
}

bool trace_closest(FRAME, HOLES, Ray r, uint mask, OUT(Hit) h) {
    COUNT_RAY(COUNT_LOOKS, r.origin, r.dir)
    return query_holes(F, ray_desc(r.origin, r.dir, r.t_min, r.t_max), mask, RAY_FLAG_NONE, false, h);
}

bool trace_any_holes(FRAME, HOLES, float3 origin, float3 dir, float t_max, OUT(Hit) h) {
    COUNT_RAY(COUNT_SUN, origin, dir)
    return query_holes(F, ray_desc(origin, dir, 0.0f, t_max), MASK_LIGHT_HOLES, RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH, true, h);
}
bool trace_first_holes(FRAME, HOLES, Ray r, OUT(Hit) h) {
    COUNT_RAY(COUNT_SUN, r.origin, r.dir)
    return query_holes(F, ray_desc(r.origin, r.dir, r.t_min, r.t_max), MASK_LIGHT_HOLES, RAY_FLAG_NONE, true, h);
}
float trace_until(FRAME, HOLES, float3 origin, float3 dir, float t_max) {
    Hit h;
    return trace_any_holes(F, holes, origin, dir, t_max, h) ? min(h.t, t_max * 0.999f) : t_max;
}
bool trace_visible(FRAME, HOLES, float3 origin, float3 dir, float t_max) { return trace_until(F, holes, origin, dir, t_max) == t_max; }

bool trace_solid(FRAME, Ray r, uint mask, OUT(Hit) h) {
    COUNT_RAY(COUNT_LOOKS, r.origin, r.dir)
    return query_solid(F, ray_desc(r.origin, r.dir, r.t_min, r.t_max), mask, RAY_FLAG_NONE, h);
}

bool trace_bounce(FRAME, float3 origin, float3 dir, OUT(Hit) h) {
    COUNT_RAY(COUNT_BOUNCES, origin, dir)
    return query_solid(F, ray_desc(origin, dir, 0.0f, 1e6f), MASK_SOLID | MASK_PROXY | MASK_SELF, RAY_FLAG_NONE, h);
}
// The first solid thing or glass.
bool trace_pane(FRAME, float3 origin, float3 dir, OUT(Hit) h) {
    COUNT_RAY(COUNT_BOUNCES, origin, dir)
    return query_solid(F, ray_desc(origin, dir, 0.0f, 1e6f), MASK_SOLID | MASK_GLASS | MASK_PROXY | MASK_SELF, RAY_FLAG_NONE, h);
}
bool trace_near(FRAME, float3 origin, float3 dir, float t_max, OUT(Hit) h) {
    COUNT_RAY(COUNT_CORNERS, origin, dir)
    return query_solid(F, ray_desc(origin, dir, 0.0f, t_max), MASK_SOLID, RAY_FLAG_NONE, h);
}
bool trace_any(FRAME, float3 origin, float3 dir, float t_max, OUT(Hit) h) {
    COUNT_RAY(COUNT_LAMPS, origin, dir)
    return query_solid(F, ray_desc(origin, dir, 0.0f, t_max), MASK_LIGHT, RAY_FLAG_ACCEPT_FIRST_HIT_AND_END_SEARCH, h);
}
bool trace_first(FRAME, Ray r, OUT(Hit) h) {
    COUNT_RAY(COUNT_LAMPS, r.origin, r.dir)
    return query_solid(F, ray_desc(r.origin, r.dir, r.t_min, r.t_max), MASK_LIGHT, RAY_FLAG_NONE, h);
}
bool trace_open(FRAME, float3 origin, float3 dir, float t_max) { Hit h; return !trace_any(F, origin, dir, t_max, h); }
