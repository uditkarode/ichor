// Turns the triangles of glowing materials into lights, with the average of their texture as their color.
KERNEL_LINE(build_lights) {
    uint at = px.x;
    LightRef r = F.light_refs[at];
    Instance i = F.instances[r.instance];
    Material m = F.materials[i.material];
    uint3 v = triangle_vertices(F, i, r.primitive);
    float3 p0 = instance_point(i, float3(F.positions[v.x]));
    float3 e1 = instance_point(i, float3(F.positions[v.y])) - p0, e2 = instance_point(i, float3(F.positions[v.z])) - p0;
    Light l;
    l.p = p0;
    l.e1 = e1;
    l.e2 = e2;
    l.area = 0.5f * length(cross(e1, e2));
    l.lamp = 0u;
    l.share = 0.0f;
    l.flags = m.flags;
    float3 c = m.emissive;
    if (m.emissive_texture != NO_TEXTURE) {
        Vertex a = F.vertices[v.x], b = F.vertices[v.y], d = F.vertices[v.z];
        float2 ua = float2(a.u, a.v), d1 = float2(b.u, b.v) - ua, d2 = float2(d.u, d.v) - ua, size = tex_size(F.textures[m.emissive_texture].t);
        float lod = max(0.0f, 0.5f * log2(max(0.5f * abs(d1.x * d2.y - d1.y * d2.x) * size.x * size.y, 1.0f)) - 1.0f);
        float3 sum = float3(0.0f);
        const float2 spots[4] = { float2(1.0f / 3.0f, 1.0f / 3.0f), float2(0.6f, 0.2f), float2(0.2f, 0.6f), float2(0.2f, 0.2f) };
        for (int k = 0; k < 4; k++) sum += tex_repeat(F.textures[m.emissive_texture].t, ua + d1 * spots[k].x + d2 * spots[k].y, lod).rgb;
        c *= sum * 0.25f;
    }
    l.radiance = c;
    F.lights[at] = l;
}
