// Fills in the short form of the triangles of instance push.a.
KERNEL_LINE(build_facets) {
    Instance i = F.instances[push.a];
    Material m = F.materials[i.material];
    uint3 v = triangle_vertices(F, i, px.x);
    float3 p0 = instance_point(i, float3(F.positions[v.x]));
    float3 e1 = instance_point(i, float3(F.positions[v.y])) - p0, e2 = instance_point(i, float3(F.positions[v.z])) - p0;
    float3 n = cross(e1, e2);
    float area = length(n);
    TriangleUV coords = triangle_uv(F, push.a, v);
    float2 ua = coords.a, d1 = coords.b - ua, d2 = coords.c - ua;
    float texels = 0.5f * abs(d1.x * d2.y - d1.y * d2.x) / 15.0f;

    float3 base = float3(1.0f), spec = float3(1.0f);
    float gloss = 1.0f;
    if (m.base_texture != NO_TEXTURE && (m.flags & MATERIAL_LAND) == 0u) {
        float2 size = tex_size(F.textures[m.base_texture].t);
        float lod = max(0.0f, 0.5f * log2(max(texels * size.x * size.y, 1e-6f)));
        float4 sum = float4(0.0f);
        // Where the texture has holes, only what is there counts.
        bool holes = (m.flags & (MATERIAL_CUTOUT | MATERIAL_BLEND)) != 0u;
        for (int y = 0; y <= 4; y++) {
            for (int x = 0; x <= 4 - y; x++) {
                float4 s = tex_repeat(F.textures[m.base_texture].t, ua + d1 * (float(x) * 0.25f) + d2 * (float(y) * 0.25f), lod);
                float w = holes ? s.a + 1e-3f : 1.0f;
                sum += float4(s.rgb * w, w);
            }
        }
        base = sum.rgb / sum.a;
    }
    if (m.specular_texture != NO_TEXTURE) {
        float2 size = tex_size(F.textures[m.specular_texture].t);
        Texels at = { ua + (d1 + d2) / 3.0f, float2(0.0f), float2(0.0f), texels * 15.0f, 1.0f };
        at = placed(F, m, PLACED_SPECULAR, at);
        float4 s = tex_repeat(F.textures[m.specular_texture].t, at.uv, max(0.0f, 0.5f * log2(max(at.density * size.x * size.y, 1e-6f))));
        spec = s.rgb;
        gloss = s.a;
    }
    base *= m.base;
    float skin = skin_of(m, spec.g);
    base = dyed(m, base, skin);
    // `below` is what the layer under varnish mirrors.
    float3 diffuse, f0, below;
    float rough = m.roughness;
    if ((m.flags & MATERIAL_METAL_ROUGH) != 0u) {
        float metal = m.specular.x * spec.b;
        if ((m.flags & MATERIAL_PERSON) != 0u) { metal = 0.0f; rough = person_roughness(m, spec.r, spec.g, 1.0f - gloss); }
        else rough *= spec.g;
        diffuse = base * (1.0f - metal);
        f0 = mix(float3(m.specular.y), base, metal);
        below = base * metal;
    } else {
        f0 = max(m.specular * spec, float3(0.02f));
        below = f0 * smoothstep(0.06f, 0.2f, max3(f0));
        diffuse = base * (1.0f - max3(f0));
        rough = 1.0f - (1.0f - rough) * gloss;
    }
    if ((m.flags & MATERIAL_PAINT) != 0u) { rough = gloss_paint(rough); f0 = max(f0, float3(0.04f)); }
    uint fabric = fabric_at(F, m, ua + (d1 + d2) / 3.0f);
    bool woven = is_cloth(fabric) && skin < 0.5f;
    if (woven) { f0 = float3(0.0f); diffuse = base; }
    f0 = mix(f0, below, m.coat);
    under_varnish(f0, rough, m.coat, m.coat_roughness);
    if (m.dust > 0.0f) {
        float k = dust_on(F, m.dust, float3(F.positions[v.x]), area > 0.0f ? abs(n.y) / area : 1.0f, 0.5f);
        diffuse = mix(diffuse, DUST_COLOR, k);
        rough = mix(rough, 1.0f, k);
    }
    if ((m.flags & MATERIAL_LAND) != 0u) {
        float3 at = p0 + (e1 + e2) / 3.0f;
        diffuse = land_mean_at(F, at, area > 0.0f ? abs(n.y) / area : 1.0f, m.depth > 0.5f);
        if (F.land_map != NO_TEXTURE) land_by_water(F, at, diffuse, rough, f0);
    }
    if ((m.flags & MATERIAL_WALL) != 0u) diffuse = wall_color(F, diffuse, p0 + (e1 + e2) / 3.0f, area > 0.0f ? n / area : float3(0.0f, 1.0f, 0.0f), no_stone(), sqrt(area), 1e6f);
    if ((m.flags & MATERIAL_GROUND) != 0u) walk_on(F, diffuse, rough, p0 + (e1 + e2) / 3.0f, area > 0.0f ? n / area : float3(0.0f, 1.0f, 0.0f), no_stone(), sqrt(area), (m.flags & MATERIAL_ROAD) != 0u);
    bool thin = passes_light(m);
    if (thin) {
        float3 back;
        f0 = thin_spread(m, fabric, diffuse, back);
        diffuse = back;
    }
    if ((m.flags & MATERIAL_FOLIAGE) != 0u) {
        float3 on_plant = leaf_place(F, i, push.a, v, float2(1.0f / 3.0f));
        diffuse = (m.flags & MATERIAL_GROWN) != 0u ? grown_color(diffuse, ua + (d1 + d2) / 3.0f, on_plant, sqrt(area)) : leaf_color(diffuse, on_plant, sqrt(area));
    }
    Facet f;
    f.diffuse = pack_color(diffuse, float((m.flags & MATERIAL_PASSES) | (thin ? MATERIAL_CLOTH : 0u) | (is_matte(m, skin) && !woven ? PIXEL_MATTE : 0u)) / 255.0f);
    f.f0 = pack_color(f0, rough);
    if (i.first_light < UNLISTED) f.diffuse |= FACET_LAMP << 24;
    uint at = F.first_facet[push.a] + px.x;
    if (push.a < F.first_sheet) {
        RigidFacet r;
        r.normal = pack_direction(area > 0.0f ? n / area : float3(0.0f, 1.0f, 0.0f));
        r.colors = f;
        F.rigid_facets[at] = r;
    } else F.facets[at] = f;
}
