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

// The share of the sun's disk that is above the relief. `s` is the surface at the hit `h`, and `to` leads to the sun.
float relief_open(FRAME, Hit h, Surface s, float3 to, INOUT(uint) rng) {
    if ((s.flags & (MATERIAL_WALL | MATERIAL_GROUND)) == 0u || s.wide > RELIEF_SEEN) return 1.0f;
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
    float2 ua = float2(a.u, a.v), d1 = float2(b.u, b.v) - ua, d2 = float2(c.u, c.v) - ua;
    float k = 1.0f / max(dot(area, area), 1e-20f);
    float2 uv = ua + d1 * h.bary.x + d2 * h.bary.y, step_ = d1 * (dot(cross(along, e2), area) * k) + d2 * (dot(cross(e1, along), area) * k);
    float3 t = instance_vector(i, unpack_direction(a.tangent & 0xfffeffffu) * (1.0f - h.bary.x - h.bary.y) + unpack_direction(b.tangent & 0xfffeffffu) * h.bary.x + unpack_direction(c.tangent & 0xfffeffffu) * h.bary.y);
    t = normalize(t - s.smooth_ * dot(s.smooth_, t));
    float2 way = float2(dot(t, along), dot(cross(s.smooth_, t), along) * ((a.tangent & 0x10000u) != 0u ? -1.0f : 1.0f));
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
