// The ray through a point on the image, with `at` in pixels.
float3 camera_direction(FRAME, float2 at, float2 size) {
    float2 s = at / size * 2.0f - 1.0f;
    return normalize(F.camera_forward + F.camera_right * s.x - F.camera_up * s.y);
}
Footprint pixel_footprint(FRAME, float3 dir, float3 ng, float t) {
    Footprint f;
    f.width = 0.0f;
    float3 along = dir / dot(dir, F.camera_forward), rx = F.camera_right * (2.0f / F.size.x), ry = -F.camera_up * (2.0f / F.size.y);
    float depth = t * dot(dir, F.camera_forward) * F.detail, c = dot(along, ng);
    c = abs(c) < 0.02f ? (c < 0.0f ? -0.02f : 0.02f) : c;
    f.dx = (rx - along * (dot(rx, ng) / c)) * depth;
    f.dy = (ry - along * (dot(ry, ng) / c)) * depth;
    return f;
}
float3 hit_normal(FRAME, Hit h) {
    Instance i = F.instances[h.instance];
    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 a = F.positions[v.x], b = F.positions[v.y], c = F.positions[v.z];
    return normalize(cross(instance_vector(i, b - a), instance_vector(i, c - a)));
}
// Where a point, or a direction for `w` of zero, was on the image before. Goes from 0 to 1 in both directions.
float2 place_before(FRAME, float4 p) {
    float3 d = p.xyz - F.camera_position_before * p.w;
    float z = max(dot(d, F.camera_forward_before), 1e-6f);
    float x = dot(d, F.camera_right_before) / (dot(F.camera_right_before, F.camera_right_before) * z);
    float y = dot(d, F.camera_up_before) / (dot(F.camera_up_before, F.camera_up_before) * z);
    return float2(x, -y) * 0.5f + 0.5f;
}
// The motion of what has no place in the last frame. It leads out of the picture, where nobody finds light to go on from.
#define NO_PAST 4.0f
// Whether an instance was put where it is. The axes of its placement in the last frame are zero then.
bool was_put(FRAME, uint instance) { return instance >= F.first_mover && all(float3(F.placements_before[instance - F.first_mover].x) == 0.0f); }
// By how much a vertex that moves on its own comes earlier in `positions_before`. Such vertices come after all others.
uint shift_before(FRAME, uint instance, uint v) {
    if (v >= F.first_blown) return F.first_blown - F.before_blown;
    FigurePart part = F.figure_parts[instance - F.first_figure];
    return F.first_bent + part.first - part.before;
}
// Where a vertex of an instance that moves was in the last frame.
float3 vertex_before(FRAME, uint instance, uint v) {
    float3 q = v >= F.first_bent ? F.positions_before[v - shift_before(F, instance, v)] : F.positions[v];
    Placement b = F.placements_before[instance - F.first_mover];
    return float3(b.x) * q.x + float3(b.y) * q.y + float3(b.z) * q.z + float3(b.at);
}
// Where the point of a hit was in the last frame, in case its instance moves.
float3 place_of_hit_before(FRAME, Hit h, float3 p) {
    if (h.instance < F.first_mover || was_put(F, h.instance)) return p;
    Placement b = F.placements_before[h.instance - F.first_mover];
    uint3 v = triangle_vertices(F, F.instances[h.instance], h.primitive);
    float3 p0, p1, p2;
    if (v.x >= F.first_bent) {
        v -= shift_before(F, h.instance, v.x);
        p0 = F.positions_before[v.x];
        p1 = F.positions_before[v.y];
        p2 = F.positions_before[v.z];
    } else {
        p0 = F.positions[v.x];
        p1 = F.positions[v.y];
        p2 = F.positions[v.z];
    }
    float3 q = p0 * (1.0f - h.bary.x - h.bary.y) + p1 * h.bary.x + p2 * h.bary.y;
    return float3(b.x) * q.x + float3(b.y) * q.y + float3(b.z) * q.z + float3(b.at);
}
uint pixel_index(FRAME, uint2 at) { return at.y * uint(F.size.x) + at.x; }
float roughness_at(FRAME, uint2 px) {
    if (F.packed_guides != 0u) return tex_read(F.specular, px).a;
    return tex_read(F.roughness, px).x;
}
float reach_at(FRAME, uint2 px) {
    if (F.packed_guides != 0u) return tex_read(F.normal, px).a;
    return tex_read(F.specular_distance, px).x;
}

// What surfaces give back of the light, as the picture shows it.
float3 light_color(FRAME, uint2 px) { return max(tex_read(F.diffuse, px).rgb + tex_read(F.specular, px).rgb, float3(0.01f)); }
