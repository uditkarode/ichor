// How much of a triangle its texture leaves standing, from 0 to 1.
KERNEL_LINE(measure_cover) {
    CutoutWork w = F.work[px.x];
    Material m = F.materials[w.material];
    if (m.base_texture == NO_TEXTURE) { F.cover[px.x] = 1.0f; return; }
    float2 a = float2(w.u0, w.v0), e1 = float2(w.u1, w.v1) - a, e2 = float2(w.u2, w.v2) - a, size = tex_size(F.textures[m.base_texture].t);
    // A grid of 91 points, on the mip whose texels are as far apart as the points.
    float texels = 0.5f * abs(e1.x * e2.y - e1.y * e2.x) * size.x * size.y;
    float lod = max(0.0f, 0.5f * log2(max(texels, 1e-6f) / 91.0f)), sum = 0.0f;
    for (int i = 0; i <= 12; i++) {
        for (int j = 0; j <= 12 - i; j++) {
            float x = tex_repeat(F.textures[m.base_texture].t, a + e1 * (float(i) / 12.0f) + e2 * (float(j) / 12.0f), lod).a;
            sum += (m.flags & MATERIAL_BLEND) != 0u ? x * m.cutoff : x > m.cutoff ? 1.0f : 0.0f;
        }
    }
    F.cover[px.x] = sum / 91.0f;
}

// How steep the normal map `push.a` is, for each cell of a grid with `push.b` cells to a side.
KERNEL(measure_slopes) {
    float2 size = tex_size(F.textures[push.a].t);
    uint2 texels = max(uint2(size) / push.b, uint2(1u, 1u)), first = px * texels;
    float sum = 0.0f;
    for (uint y = 0u; y < texels.y; y++) {
        for (uint x = 0u; x < texels.x; x++) {
            float2 xy = tex_read(F.textures[push.a].t, min(first + uint2(x, y), uint2(size) - 1u)).xy * 2.0f - 1.0f;
            sum += dot(xy, xy);
        }
    }
    F.cover[px.y * push.b + px.x] = sqrt(sum / float(texels.x * texels.y));
}
