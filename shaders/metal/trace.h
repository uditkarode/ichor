// Rays through the scene on Apple's ray tracing hardware.
//
// Triangles are solid where nothing else is said, and the hardware finds those without calling back into the shader. Leaves
// and hair have holes, and for them it calls one of the two functions below.

typedef raytracing::intersector<raytracing::instancing, raytracing::triangle_data> Tracer;

static inline Tracer tracer(bool any, bool solid) {
    Tracer t;
    t.assume_geometry_type(raytracing::geometry_type::triangle);
    if (solid) t.force_opacity(raytracing::forced_opacity::opaque);
    t.accept_any_intersection(any);
    return t;
}

static inline bool stops(FRAME, uint structure, uint geometry, uint primitive, float2 bary, float t, bool light) {
    COUNT(COUNT_HOLES);
    return alpha_stops(F, F.groups[structure] + geometry, primitive, bary, t, light);
}
[[intersection(triangle, raytracing::instancing, raytracing::triangle_data)]]
bool stops_sight(constant Frame& F [[buffer(0)]], uint structure [[instance_id]], uint geometry [[geometry_id]], uint primitive [[primitive_id]], float2 bary [[barycentric_coord]], float t [[distance]]) {
    return stops(F, structure, geometry, primitive, bary, t, false);
}
[[intersection(triangle, raytracing::instancing, raytracing::triangle_data)]]
bool stops_light(constant Frame& F [[buffer(0)]], uint structure [[instance_id]], uint geometry [[geometry_id]], uint primitive [[primitive_id]], float2 bary [[barycentric_coord]], float t [[distance]]) {
    return stops(F, structure, geometry, primitive, bary, t, true);
}

static inline bool hit_of(FRAME, raytracing::intersection_result<raytracing::instancing, raytracing::triangle_data> x, OUT(Hit) h) {
    if (x.type == raytracing::intersection_type::none) return false;
    h.instance = F.groups[x.instance_id] + x.geometry_id;
    h.primitive = x.primitive_id;
    h.bary = x.triangle_barycentric_coord;
    h.t = x.distance;
    return true;
}

// The first thing on the way, with every hole in every leaf.
bool trace_closest(FRAME, HOLES, Ray r, uint mask, OUT(Hit) h) {
    COUNT_RAY(COUNT_LOOKS, r.origin, r.dir)
    return hit_of(F, tracer(false, false).intersect(raytracing::ray(r.origin, r.dir, r.t_min, r.t_max), F.accel, mask, holes.sight), h);
}

// Anything that is in the way of light, with every hole in every leaf, and the first such thing.
bool trace_any_holes(FRAME, HOLES, float3 origin, float3 dir, float t_max, OUT(Hit) h) {
    COUNT_RAY(COUNT_SUN, origin, dir)
    return hit_of(F, tracer(true, false).intersect(raytracing::ray(origin, dir, 0.0f, t_max), F.accel, MASK_LIGHT_HOLES, holes.light), h);
}
bool trace_first_holes(FRAME, HOLES, Ray r, OUT(Hit) h) {
    COUNT_RAY(COUNT_SUN, r.origin, r.dir)
    return hit_of(F, tracer(false, false).intersect(raytracing::ray(r.origin, r.dir, r.t_min, r.t_max), F.accel, MASK_LIGHT_HOLES, holes.light), h);
}
// How far it is to any such thing, or `t_max`.
float trace_until(FRAME, HOLES, float3 origin, float3 dir, float t_max) {
    Hit h;
    return trace_any_holes(F, holes, origin, dir, t_max, h) ? min(h.t, t_max * 0.999f) : t_max;
}
bool trace_visible(FRAME, HOLES, float3 origin, float3 dir, float t_max) { return trace_until(F, holes, origin, dir, t_max) == t_max; }

// The first thing on the way out of those in `mask`, none of which may have holes.
bool trace_solid(FRAME, Ray r, uint mask, OUT(Hit) h) {
    COUNT_RAY(COUNT_LOOKS, r.origin, r.dir)
    return hit_of(F, tracer(false, true).intersect(raytracing::ray(r.origin, r.dir, r.t_min, r.t_max), F.accel, mask), h);
}

// The same questions for light between surfaces, where solid pieces stand for leaves.
bool trace_bounce(FRAME, float3 origin, float3 dir, OUT(Hit) h) {
    COUNT_RAY(COUNT_BOUNCES, origin, dir)
    return hit_of(F, tracer(false, true).intersect(raytracing::ray(origin, dir, 0.0f, 1e6f), F.accel, MASK_SOLID | MASK_PROXY | MASK_SELF), h);
}
// The first solid thing or glass.
bool trace_pane(FRAME, float3 origin, float3 dir, OUT(Hit) h) {
    COUNT_RAY(COUNT_BOUNCES, origin, dir)
    return hit_of(F, tracer(false, true).intersect(raytracing::ray(origin, dir, 0.0f, 1e6f), F.accel, MASK_SOLID | MASK_GLASS | MASK_PROXY | MASK_SELF), h);
}
// The first solid thing up to `t_max`.
bool trace_near(FRAME, float3 origin, float3 dir, float t_max, OUT(Hit) h) {
    COUNT_RAY(COUNT_CORNERS, origin, dir)
    auto x = tracer(false, true).intersect(raytracing::ray(origin, dir, 0.0f, t_max), F.accel, MASK_SOLID);
    h.t = x.distance;
    return x.type != raytracing::intersection_type::none;
}
// Anything that is in the way of light up to `t_max`, and the first such thing.
bool trace_any(FRAME, float3 origin, float3 dir, float t_max, OUT(Hit) h) {
    COUNT_RAY(COUNT_LAMPS, origin, dir)
    return hit_of(F, tracer(true, true).intersect(raytracing::ray(origin, dir, 0.0f, t_max), F.accel, MASK_LIGHT), h);
}
bool trace_first(FRAME, Ray r, OUT(Hit) h) {
    COUNT_RAY(COUNT_LAMPS, r.origin, r.dir)
    return hit_of(F, tracer(false, true).intersect(raytracing::ray(r.origin, r.dir, r.t_min, r.t_max), F.accel, MASK_LIGHT), h);
}
bool trace_open(FRAME, float3 origin, float3 dir, float t_max) { Hit h; return !trace_any(F, origin, dir, t_max, h); }
