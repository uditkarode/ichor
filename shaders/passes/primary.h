// What the camera sees: surfaces, panes of glass in front of them, and the denoiser's guides.

void list_add(FRAME, uint list, uint pixel) { F.listed[list * uint(F.size.x) * uint(F.size.y) + atomic_add(F.lists[list].count, 1u)] = pixel; }
uint list_get(FRAME, uint list, uint i) { return F.listed[list * uint(F.size.x) * uint(F.size.y) + i]; }
uint2 index_pixel(FRAME, uint at) { return uint2(at % uint(F.size.x), at / uint(F.size.x)); }

// Turns the length of the list `push.a` into a number of groups.
KERNEL_LINE(size_list) {
    F.lists[push.a].groups = (F.lists[push.a].count + 63u) / 64u;
    F.lists[push.a].one = F.lists[push.a].also_one = 1u;
}

// Drops the last frame's surfaces, so that no pixel takes a path from there.
KERNEL_LINE(forget_pixels) { F.surfaces_before[px.x].t = -1.0f; }

// What a ray from the camera meets behind so many panes of glass. The last one goes on through the rest of them.
#define PANES_SEEN 8
#define MASK_SEEN (MASK_SOLID | MASK_HOLES | MASK_DECAL)
uint mask_behind(int panes) { return MASK_SEEN | (panes < PANES_SEEN - 1 ? MASK_GLASS : 0u); }

Ray camera_ray(FRAME, uint2 px) {
    Ray r;
    r.origin = F.camera_position;
    r.dir = camera_direction(F, float2(px) + 0.5f + F.jitter, F.size);
    r.t_min = 0.0f;
    r.t_max = 1e6f;
    return r;
}

KERNEL(see) {
    uint rng = random_seed(px, F.frame, 10u);
    Hit h;
    Seen s;
    s.instance = NO_HIT;
    s.primitive = 0u;
    s.bary_t = float3(0.0f);
    if (trace_closest(F, camera_ray(F, px), mask_behind(0), rng, h)) {
        s.instance = h.instance;
        s.primitive = h.primitive;
        s.bary_t = float3(h.bary, h.t);
    }
    F.seen[pixel_index(F, px)] = s;
}

KERNEL(primary) {
    uint rng = random_seed(px, F.frame, 11u), at = pixel_index(F, px);
    Ray r = camera_ray(F, px);
    Seen first = F.seen[at];
    float3 through = float3(1.0f), base = float3(0.0f);
    Pixel x;
    x.p = r.dir;
    x.t = -1.0f;
    x.ng = x.n = x.diffuse = x.f0 = 0u;
    float gone = 0.0f;
    float3 diffuse = float3(0.0f), specular = float3(0.0f), n = -r.dir;
    float roughness = 1.0f, depth = 0.0f;
    float2 before;
    // Whether something is there, and whether it is solid glass, for which `look_through_glass` does the rest.
    bool found = false, solid = false;
    float3 was = float3(0.0f);
    Pane w;
    w.tag = F.frame & 0xffffu;
    float mirrors = 0.0f;
    for (int pane = 0; pane < PANES_SEEN; pane++) {
        Hit h;
        h.instance = first.instance;
        h.primitive = first.primitive;
        h.bary = float3(first.bary_t).xy;
        h.t = float3(first.bary_t).z;
        if (pane == 0 ? h.instance == NO_HIT : !trace_closest(F, r, mask_behind(pane), rng, h)) break;
        Surface s = load_surface(F, h, r.dir, pixel_footprint(F, r.dir, hit_normal(F, h), h.t + gone));
        if ((s.flags & MATERIAL_GLASS) != 0u) {
            Crossing c = cross_glass(F, h, s, r.dir);
            gone += h.t;
            if (c.solid) {
                found = solid = true;
                x.p = s.p;
                x.t = gone;
                x.ng = pack_direction(s.ng);
                x.n = pack_direction(s.n);
                was = place_of_hit_before(F, h, s.p);
                depth = F.near / max(gone * dot(r.dir, F.camera_forward), F.near);
                n = s.n;
                roughness = 0.0f;
                base = float3(0.0f);
                break;
            }
            // One pane shows its reflection for all of them. Its light comes back through the panes in front of it.
            float3 mirrored = through * through * c.mirrors;
            float much = luminance(mirrored);
            mirrors += much;
            bool flat_;
            base += through * sun_in_glass(F, h, s, r.dir, gone * F.pixel_angle, c.mirrors, rng, flat_);
            if (random(rng) * mirrors < much) {
                w.p = offset_origin(s.p, s.ng);
                w.dir = pack_direction(reflect(r.dir, s.n));
                w.weight = mirrored / much;
                w.tag = (F.frame & 0xffffu) | (flat_ ? PANE_SUN : 0u);
            }
            through *= c.tint * (1.0f - c.mirrors);
            pass_glass(s, c, r);
            continue;
        }
        age(F, s, true);
        soak(F, s, h.instance < F.first_mover);
        found = true;
        float3 seen = s.n, f0 = s.f0;
        float rough = s.roughness;
        bool hair = dot(s.strand, s.strand) > 0.0f;
        if (hair) {
            Entrance o;
            o.p = s.p;
            o.n = 0u;
            o.weight = pack_light(hair_eval(s, -r.dir, F.sun_direction, rng));
            F.entries[at] = o;
            comb(F, s, -r.dir, rng);
            seen = s.smooth_;
            f0 = hair_f0(s.tint);
            rough = 0.4f;
        }
        float t = h.t + gone;
        x.p = s.p;
        x.t = t;
        was = place_of_hit_before(F, h, s.p);
        bool moved = (s.flags & MATERIAL_FOLIAGE) == 0u && length(was - s.p) > MOVED_LEAST;
        x.ng = pack_direction(hair ? s.smooth_ : s.ng);
        x.n = pack_direction(s.n);
        if ((s.flags & MATERIAL_SKIN) != 0u) {
            Entry e = skin_entry(F, s, t * F.pixel_angle, rng);
            Entrance o;
            o.p = e.p;
            o.n = pack_direction(e.n);
            o.weight = pack_light(e.weight);
            F.entries[at] = o;
            x.ng = pack_direction(skin_normal(s));
        }
        x.diffuse = pack_color(s.diffuse, float((s.flags & PIXEL_FLAGS) | (moved ? PIXEL_MOVED : 0u) | ((s.flags & SURFACE_MATTE) != 0u ? PIXEL_MATTE : 0u)) / 255.0f);
        x.f0 = pack_color(s.f0, s.roughness);
        base += through * s.emissive;
        if (is_mirror(F, x)) {
            Brdf m = whole_brdf(x, -r.dir);
            m.specular_chance = 1.0f;
            float pdf;
            float3 to = brdf_direction(m, -r.dir, float3(random2(rng), 0.0f), true), f = brdf_eval_layer(m, -r.dir, to, true, pdf);
            float3 mirrored = pdf > 0.0f && dot(to, s.ng) > 0.0f ? through * f / pdf : float3(0.0f);
            float much = luminance(mirrored);
            mirrors += much;
            if (random(rng) * mirrors < much) {
                w.p = offset_origin(s.p, s.ng);
                w.dir = pack_direction(to);
                w.weight = mirrored / much;
                w.tag = (F.frame & 0xffffu) | ((x.f0 >> 24) << 16) | PANE_SURFACE;
            }
        }
        diffuse = s.diffuse;
        specular = specular_albedo(f0, rough, max(-dot(seen, r.dir), 1e-3f));
        n = seen;
        roughness = rough;
        depth = F.near / max(t * dot(r.dir, F.camera_forward), F.near);
        if (s.light != NO_LIGHT) diffuse = specular = float3(1.0f);
        break;
    }
    if (solid) list_add(F, LIST_GLASS, at);
    else if (mirrors > 0.0f) {
        w.weight = float3(w.weight) * mirrors;
        F.panes[at] = w;
        list_add(F, LIST_PANES, at);
    }
    if (!found) base += through * min(sky_seen(F, r.dir), float3(brightest(F) * 4.0f));
    before = place_before(F, found ? float4(was, 1.0f) : float4(r.dir, 0.0f));
    // The pixel's center, not the jittered ray through it, is where the motion begins.
    float2 now = (float2(px) + 0.5f + F.jitter) / F.size;
    F.pixels[at] = x;
    F.through[at] = pack_color(through, 0.0f);
    F.paths[at] = pack_path(no_path(), 0.0f);
    if (!found || solid) tex_write(F.specular_distance_out, px, float4(0.0f));
    else if (paths_are_due(F, px, x, before - now)) list_add(F, LIST_PATHS, at);
    tex_write(F.base_out, px, float4(base, 1.0f));
    tex_write(F.depth_out, px, float4(depth));
    tex_write(F.motion_out, px, float4(before - now, 0.0f, 0.0f));
    tex_write(F.normal_out, px, float4(n, 0.0f));
    tex_write(F.roughness_out, px, float4(roughness));
    tex_write(F.settled_out, px, float4(0.0f));
    tex_write(F.diffuse_out, px, float4(diffuse * through, 1.0f));
    tex_write(F.specular_out, px, float4(specular * through, 1.0f));
}

KERNEL_LINE(reflect_panes) {
    if (px.x >= F.lists[LIST_PANES].count) return;
    uint at = list_get(F, LIST_PANES, px.x), rng = random_seed(uint2(at, 0u), F.frame, 12u);
    Pane w = F.panes[at];
    float rough = float((w.tag >> 16) & 0xffu) / 255.0f;
    Arrival a = gather(F, float3(w.p), unpack_direction(w.dir), max(rough * rough * 0.5f, F.pixel_angle), true, rng);
    if (a.open) {
        float3 sun, rest = explore(F, a.p, a.lit, rng, sun);
        a.light = a.white * rest + a.sunny * sun;
    }
    if (a.sky && (w.tag & PANE_SUN) != 0u) a.light = sky_seen(F, unpack_direction(w.dir));
    uint2 to = index_pixel(F, at);
    if ((w.tag & PANE_SURFACE) != 0u) {
        tex_write(F.specular_distance_out, to, float4(min(a.t, 60000.0f)));
        // Bottles and glasses are seen in the table that they stand on.
        Ray r;
        r.origin = w.p;
        r.dir = unpack_direction(w.dir);
        r.t_min = 0.0f;
        r.t_max = min(a.t, 1.0f);
        Hit h;
        if (rough < 0.2f && near_vessel(F, r.origin) && trace_closest(F, r, MASK_GLASS, rng, h)) {
            r.t_max = 1e6f;
            a.light = look_along(F, r, MASK_SOLID | MASK_PROXY | MASK_SELF, length(r.origin - F.camera_position), rng).light;
            a.glow = float3(0.0f);
        }
    }
    float3 light = tame(F, (a.light + a.glow) * float3(w.weight));
    tex_write(F.base_both, to, tex_read(F.base_both, to) + float4(light, 0.0f));
}

// Pixels with solid glass. It bends rays, so that one pixel shows many small things, and a few rays share its area where not
// too many pixels need them.
KERNEL_LINE(look_through_glass) {
    uint count = F.lists[LIST_GLASS].count;
    if (px.x >= count) return;
    uint at = list_get(F, LIST_GLASS, px.x), rng = random_seed(uint2(at, 0u), F.frame, 13u), rays = count < 20000u ? 4u : count < 60000u ? 2u : 1u;
    uint2 to = index_pixel(F, at);
    GlassView all;
    all.light = all.diffuse = all.specular = float3(0.0f);
    for (uint i = 0u; i < rays; i++) {
        // The corners of a square that is turned a little, or two of them.
        uint corner = rays == 2u ? i * 2u : i;
        float2 off = rays == 1u ? float2(0.0f) : (corner & 1u) != 0u ? float2(0.27f, -0.09f) : float2(0.09f, 0.27f);
        if ((corner & 2u) != 0u) off = -off;
        Ray r = camera_ray(F, to);
        r.dir = camera_direction(F, float2(to) + 0.5f + F.jitter + off, F.size);
        GlassView one = look_along(F, r, MASK_SEEN, 0.0f, rng);
        all.light += one.light;
        all.diffuse += one.diffuse;
        all.specular += one.specular;
    }
    float share = 1.0f / float(rays);
    // More rays leave less noise, and the denoiser may leave more of the small things.
    tex_write(F.settled_out, to, float4(rays == 4u ? 0.3f : rays == 2u ? 0.15f : 0.0f));
    tex_write(F.base_out, to, float4(all.light * share, 1.0f));
    tex_write(F.diffuse_out, to, float4(all.diffuse * share, 1.0f));
    tex_write(F.specular_out, to, float4(all.specular * share, 1.0f));
}
