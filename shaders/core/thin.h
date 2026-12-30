// Rays towards lamps, the sun and the sky that go through thin cloth. Light goes on straight between its threads, and each layer on the way takes its
// share. What the threads pass on to all sides is light of the cloth itself, as `thin_spread` says.

// The most layers that a ray goes through, and the least share of light that is followed.
#define LAYERS_MOST 24
#define LAYERS_LEAST 1e-6f

// What `F.has_cloth` says of the scene's thin cloth.
#define CLOTH_CLOSED 1u
#define CLOTH_OPEN 2u

// Pipelines for scenes without thin cloth leave out all that is for it.
uint cloth_here(FRAME) { return (CAMERA_OMITS & OMIT_CLOTH) != 0u ? 0u : F.has_cloth; }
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

// Whether a ray to a point on a lamp has met that lamp. A closed one shows some of itself wherever it is met.
bool is_lamp(FRAME, Hit h, uint lamp) {
    uint first = F.instances[h.instance].first_light;
    return lamp != NO_HIT && first < UNLISTED && F.lamps[lamp].closed != 0u && F.lights[first + h.primitive].lamp == lamp;
}

// What is left of light along a ray, by color: one with nothing in the way, zero behind something solid. Cloth counts up to `cloth_to`, which is a little
// farther than `solid_to`, and all else up to there. In scenes with thin cloth, which may lie on a lamp, a ray that meets `lamp` has arrived.
float3 light_left_to(FRAME, float3 origin, float3 dir, float solid_to, float cloth_to, uint lamp) {
    Hit h;
    // Rays to a closed lamp always meet something, and what they meet first counts.
    if (cloth_here(F) == 0u || lamp == NO_HIT || F.lamps[lamp].closed == 0u) {
        if (!trace_any(F, origin, dir, cloth_here(F) != 0u ? cloth_to : solid_to, h)) return float3(1.0f);
        if (cloth_here(F) == 0u || (h.t <= solid_to && max3(straight_through(F, h, dir)) <= 0.0f)) return float3(0.0f);
    }
    float3 left = float3(1.0f);
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = cloth_to;
    for (int i = 0; i < LAYERS_MOST; i++) {
        if (!trace_first(F, r, h) || (h.t > solid_to && !is_thin_cloth(F, h)) || is_lamp(F, h, lamp)) return left;
        left *= straight_through(F, h, dir);
        if (max3(left) < LAYERS_LEAST) break;
        r.t_min = behind_layer(h.t);
    }
    return float3(0.0f);
}
// The same with every hole in every leaf.
float3 light_left_to_holes(FRAME, HOLES, float3 origin, float3 dir, float solid_to, float cloth_to) {
    Hit h;
    if (!trace_any_holes(F, holes, origin, dir, cloth_here(F) != 0u ? cloth_to : solid_to, h)) return float3(1.0f);
    if (cloth_here(F) == 0u || (h.t <= solid_to && max3(straight_through(F, h, dir)) <= 0.0f)) return float3(0.0f);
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
float3 light_left(FRAME, float3 origin, float3 dir, float t_max) { return light_left_to(F, origin, dir, t_max, t_max, NO_HIT); }
float3 light_left_holes(FRAME, HOLES, float3 origin, float3 dir, float t_max) { return light_left_to_holes(F, holes, origin, dir, t_max, t_max); }

// How many meters thin cloth has moved since the last frame that is, or was, about between two points: the most of all, and zero when none did.
float cloth_moved_between(FRAME, float3 p, float3 to) {
    uint count = cloth_here(F) == 0u ? 0u : min(F.changes[0].cloth_moves, F.cloth_part_count);
    float most = 0.0f;
    if (count == 0u) return most;
    float3 d = to - p, over = 1.0f / float3(abs(d.x) < 1e-9f ? 1e-9f : d.x, abs(d.y) < 1e-9f ? 1e-9f : d.y, abs(d.z) < 1e-9f ? 1e-9f : d.z);
    for (uint i = 0u; i < count; i++) {
        ClothBox b = F.cloth_moving[i];
        float3 x = (float3(b.low) - p) * over, y = (float3(b.high) - p) * over, near_ = min(x, y), far_ = max(x, y);
        if (max(max3(near_), 0.0f) <= min(min(far_.x, min(far_.y, far_.z)), 1.0f)) most = max(most, b.moved);
    }
    return most;
}

// Up to where cloth counts on the way to a point on a lamp, so that cloth which lies on the lamp does.
float cloth_reach(float far_) { return max(far_ - max(2e-4f, far_ * 2e-5f), 0.5f * far_); }
// What is left of the light that comes from a point on a lamp that is `far_` away. With `lamp` any point of a closed one stands for its near side, as in
// `near_side`. With NO_HIT the lamp hides its own far side, for those who pick points all over it.
float3 lamp_left(FRAME, float3 origin, float3 dir, float far_, uint lamp) { return light_left_to(F, origin, dir, lamp_reach(far_), cloth_reach(far_), lamp); }
float3 lamp_left_holes(FRAME, HOLES, float3 origin, float3 dir, float far_) { return light_left_to_holes(F, holes, origin, dir, lamp_reach(far_), cloth_reach(far_)); }
