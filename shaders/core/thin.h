// Rays towards lamps, the sun and the sky that go through thin cloth. Light goes on straight between its threads, and each layer on the way takes its
// share. What the threads pass on to all sides is light of the cloth itself, as `thin_spread` says.

// The most layers that a ray goes through, and the least share of light that is followed.
#define LAYERS_MOST 24
#define LAYERS_LEAST 1e-4f

// What `F.has_cloth` says of the scene's thin cloth.
#define CLOTH_CLOSED 1u
#define CLOTH_OPEN 2u

bool is_thin_cloth(FRAME, Hit h) { return (F.materials[F.instances[h.instance].material].flags & MATERIAL_CLOTH) != 0u; }

// The share of light along `dir` that goes on straight through what a ray has met, by color: zero for all but thin cloth.
float3 straight_through(FRAME, Hit h, float3 dir) {
    Instance i = F.instances[h.instance];
    Material m = F.materials[i.material];
    if ((m.flags & MATERIAL_CLOTH) == 0u) return float3(0.0f);
    uint fabric = m.fabric;
    if (m.fabric_texture != NO_TEXTURE) {
        TriangleUV c = triangle_uv(F, h.instance, triangle_vertices(F, i, h.primitive));
        fabric = fabric_at(F, m, c.a + (c.b - c.a) * h.bary.x + (c.c - c.a) * h.bary.y);
    }
    return is_cloth(fabric) ? float3(cloth_open(fabric, dot(hit_normal(F, h), dir))) : float3(0.0f);
}

// Where the search for cloth goes on behind a layer. Layers that lie on each other are much farther apart than this.
float behind_layer(float t) { return t * 1.00001f + 1e-5f; }

// What is left of light along a ray, by color: one with nothing in the way, zero behind something solid. Cloth counts up to `cloth_to`, which is a little
// farther than `solid_to`, and all else up to there.
float3 light_left_to(FRAME, float3 origin, float3 dir, float solid_to, float cloth_to) {
    Hit h;
    if (!trace_any(F, origin, dir, F.has_cloth != 0u ? cloth_to : solid_to, h)) return float3(1.0f);
    if (F.has_cloth == 0u || (h.t <= solid_to && max3(straight_through(F, h, dir)) <= 0.0f)) return float3(0.0f);
    float3 left = float3(1.0f);
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = cloth_to;
    for (int i = 0; i < LAYERS_MOST; i++) {
        if (!trace_first(F, r, h) || (h.t > solid_to && !is_thin_cloth(F, h))) return left;
        left *= straight_through(F, h, dir);
        if (max3(left) < LAYERS_LEAST) break;
        r.t_min = behind_layer(h.t);
    }
    return float3(0.0f);
}
// The same with every hole in every leaf.
float3 light_left_to_holes(FRAME, HOLES, float3 origin, float3 dir, float solid_to, float cloth_to) {
    Hit h;
    if (!trace_any_holes(F, holes, origin, dir, F.has_cloth != 0u ? cloth_to : solid_to, h)) return float3(1.0f);
    if (F.has_cloth == 0u || (h.t <= solid_to && max3(straight_through(F, h, dir)) <= 0.0f)) return float3(0.0f);
    float3 left = float3(1.0f);
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = cloth_to;
    for (int i = 0; i < LAYERS_MOST; i++) {
        if (!trace_first_holes(F, holes, r, h) || (h.t > solid_to && !is_thin_cloth(F, h))) return left;
        left *= straight_through(F, h, dir);
        if (max3(left) < LAYERS_LEAST) break;
        r.t_min = behind_layer(h.t);
    }
    return float3(0.0f);
}
float3 light_left(FRAME, float3 origin, float3 dir, float t_max) { return light_left_to(F, origin, dir, t_max, t_max); }
float3 light_left_holes(FRAME, HOLES, float3 origin, float3 dir, float t_max) { return light_left_to_holes(F, holes, origin, dir, t_max, t_max); }

// Up to where cloth counts on the way to a point on a lamp, so that cloth which lies on the lamp does.
float cloth_reach(float far_) { return max(far_ - max(2e-4f, far_ * 2e-5f), 0.5f * far_); }
// What is left of the light that comes from a point on a lamp `far_` away.
float3 lamp_left(FRAME, float3 origin, float3 dir, float far_) { return light_left_to(F, origin, dir, lamp_reach(far_), cloth_reach(far_)); }
float3 lamp_left_holes(FRAME, HOLES, float3 origin, float3 dir, float far_) { return light_left_to_holes(F, holes, origin, dir, lamp_reach(far_), cloth_reach(far_)); }
