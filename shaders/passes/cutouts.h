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

