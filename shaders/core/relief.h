// Shadows that the relief of a normal map casts on itself, as stones do into their joints.
//
// A normal map holds the slope of the relief. Added up along the way to the sun, the slopes give its height there, and the
// point is in shadow where that rises above the ray.

#define RELIEF_STEPS 9
// Meters, for a relief of up to three centimeters under a low sun.
#define RELIEF_FIRST 0.003f
#define RELIEF_GROWS 1.45f
// Pixels wider than this show the mean of the shadows, which colors of stone already hold.
#define RELIEF_SEEN 0.06f

#define THREAD_STEPS 7
// The share of sunlight that gets past the threads of cloth to a place on them. Pixels that are wider than the threads are deep have none
// of their shadows: what sides that face the sun get more of it is as much as those behind them lose, as Heitz 2014 shows.
float threads_open(FRAME, Hit h, Surface s, float3 to, INOUT(uint) rng) {
    Threads t = threads_of(s.fabric);
    float up = dot(to, s.smooth_);
    if (up <= 0.0f || up >= 1.0f) return 1.0f;
    float rise = up / sqrt(1.0f - up * up);
    if (rise > t.lean) return 1.0f;
    float lost = smoothstep(0.5f, 1.5f, s.wide / t.deep);
    if (lost >= 1.0f || F.threads == NO_TEXTURE) return 1.0f;

    Instance i = F.instances[h.instance];
    Material m = F.materials[i.material];
    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 p0 = instance_point(i, float3(F.positions[v.x]));
    float3 e1 = instance_point(i, float3(F.positions[v.y])) - p0, e2 = instance_point(i, float3(F.positions[v.z])) - p0;
    TriangleUV coords = triangle_uv(F, h.instance, v);
    float2 way = warp_at(F, m, coords.a * (1.0f - h.bary.x - h.bary.y) + coords.b * h.bary.x + coords.c * h.bary.y);
    Bolt b = bolt_at(F, h.instance, v, h.bary, e1, e2, s.smooth_, way, s.fabric);
    if (!b.said) return 1.0f;
    float3 along = normalize(to - s.smooth_ * up);
    // As far as the highest thread can throw a shadow.
    float far_ = t.deep / rise, open_ = 1.0f;
    float2 at = b.at / t.wide, other, step_ = float2(dot(b.dx, along), dot(b.dy, along)) * (far_ / t.wide);
    if (scatter(t, at, other) > 0.5f) at = other;
    float lod = log2(max(max(s.wide, 0.12f * far_) / t.wide * tex_size(FABRIC_LOOK(s.fabric)).x, 1.0f));
    float own = tex_repeat(FABRIC_LOOK(s.fabric), at, lod).a, off = random(rng);
    for (int j = 0; j < THREAD_STEPS; j++) {
        float x = (float(j) + 0.3f + 0.7f * off) / float(THREAD_STEPS);
        open_ = min(open_, 1.0f + (own + x - tex_repeat(FABRIC_LOOK(s.fabric), at + step_ * x, lod).a) * 10.0f);
        if (open_ <= 0.0f) break;
    }
    return mix(max(open_, 0.0f), 1.0f, lost);
}

// The share of the sun's disk that is above the relief. `s` is the surface at the hit `h`, and `to` leads to the sun.
float relief_open(FRAME, Hit h, Surface s, float3 to, INOUT(uint) rng) {
    if (s.fabric != NO_FABRIC) return threads_open(F, h, s, to, rng);
    if ((s.flags & MATERIAL_RELIEF) == 0u || s.wide > RELIEF_SEEN) return 1.0f;
    Instance i = F.instances[h.instance];
    Material m = F.materials[i.material];
    float up = dot(to, s.smooth_);
    if (m.normal_texture == NO_TEXTURE || up <= 0.0f || up > 0.8f) return 1.0f;
    float3 along = normalize(to - s.smooth_ * up);
    float rise = up / sqrt(1.0f - up * up);

    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 p0 = instance_point(i, float3(F.positions[v.x]));
    float3 e1 = instance_point(i, float3(F.positions[v.y])) - p0, e2 = instance_point(i, float3(F.positions[v.z])) - p0, area = cross(e1, e2);
    Vertex a = F.vertices[v.x], b = F.vertices[v.y], c = F.vertices[v.z];
    TriangleUV coords = triangle_uv(F, h.instance, v);
    float2 ua = coords.a, d1 = coords.b - ua, d2 = coords.c - ua;
    float k = 1.0f / max(dot(area, area), 1e-20f);
    float2 uv = ua + d1 * h.bary.x + d2 * h.bary.y, step_ = d1 * (dot(cross(along, e2), area) * k) + d2 * (dot(cross(e1, along), area) * k);
    float3 t = instance_vector(i, unpack_direction(a.tangent & 0xfffeffffu) * (1.0f - h.bary.x - h.bary.y) + unpack_direction(b.tangent & 0xfffeffffu) * h.bary.x + unpack_direction(c.tangent & 0xfffeffffu) * h.bary.y);
    t = normalize(t - s.smooth_ * dot(s.smooth_, t));
    float2 way = float2(dot(t, along), dot(cross(s.smooth_, t), along) * ((a.tangent & 0x10000u) != 0u ? -1.0f : 1.0f));
    uv = placed_uv(F, m, PLACED_NORMAL, uv);
    step_ = placed_way(F, m, PLACED_NORMAL, step_);
    float2 size = tex_size(F.textures[m.normal_texture].t);
    float texels = length(step_ * size);

    float at = 0.0f, height = 0.0f, open_ = 1.0f, l = RELIEF_FIRST * (0.6f + 0.8f * random(rng));
    for (int j = 0; j < RELIEF_STEPS; j++) {
        float2 xy = tex_repeat(F.textures[m.normal_texture].t, uv + step_ * (at + 0.5f * l), log2(max(max(l, 0.4f * s.wide) * texels, 1.0f))).xy * 2.0f - 1.0f;
        height -= dot(xy, way) / sqrt(max(1.0f - dot(xy, xy), 0.05f)) * l;
        at += l;
        l *= RELIEF_GROWS;
        // The sun is about a hundredth of its distance wide.
        open_ = min(open_, 0.5f + (rise - height / at) * 60.0f);
        if (open_ <= 0.0f) return smoothstep(0.5f * RELIEF_SEEN, RELIEF_SEEN, s.wide);
    }
    return mix(saturate(open_), 1.0f, smoothstep(0.5f * RELIEF_SEEN, RELIEF_SEEN, s.wide));
}
