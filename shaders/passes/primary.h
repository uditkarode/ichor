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
#define PANES_SEEN 14
uint mask_behind(int panes) { return MASK_SOLID | MASK_HOLES | MASK_DECAL | (panes < PANES_SEEN - 1 ? MASK_GLASS : 0u); }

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
    bool found = false;
    float3 was = float3(0.0f);
    Pane w;
    w.tag = F.frame & 0xffffu;
    float mirrors = 0.0f;
    // Solid glass bends rays. Its front mirrors into `front`. `air` is the ray's direction before the piece that it is in, and
    // `pieces` how many it is in at once.
    bool solid = false;
    int pieces = 0;
    float3 air = r.dir, straight = r.dir, front_p = float3(0.0f), front_n = float3(0.0f), front_was = float3(0.0f);
    float front_t = 0.0f;
    Pane front = w;
    // What the surface behind it all gives off, and what glass mirrors, for the denoiser.
    float3 emitted = float3(0.0f), shine = float3(0.0f);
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
            // Where nothing gets out, all of the light goes on inside.
            bool held = c.solid && c.mirrors >= 1.0f;
            gone += h.t;
            if (c.solid) through *= c.tint;
            if (!held) base += through * sun_in_glass(F, h, s, r.dir, gone * F.pixel_angle, c.mirrors, rng);
            // Mirrored light comes back through all that is in front.
            float3 mirrored = held ? float3(0.0f) : through * through * c.mirrors;
            if (c.solid && !solid) {
                solid = true;
                front.p = offset_origin(s.p, s.ng);
                front.dir = pack_direction(reflect(r.dir, s.n));
                front.weight = mirrored;
                front_p = s.p;
                front_n = s.n;
                front_t = gone;
                front_was = place_of_hit_before(F, h, s.p);
            } else {
                float much = luminance(mirrored);
                mirrors += much;
                if (random(rng) * mirrors < much) {
                    w.p = offset_origin(s.p, s.ng);
                    // What is mirrored inside leaves about as if the wall were not there.
                    w.dir = pack_direction(reflect(pieces > 0 ? air : r.dir, s.n));
                    w.weight = mirrored / much;
                    w.tag = F.frame & 0xffffu;
                }
            }
            if (!c.solid) through *= c.tint;
            if (!held) {
                through *= 1.0f - c.mirrors;
                if (c.solid && !c.leaves && pieces == 0) air = r.dir;
                if (c.solid) pieces = max(pieces + (c.leaves ? -1 : 1), 0);
            }
            pass_glass(s, c, r);
            continue;
        }
        age(F, s, true);
        soak(F, s);
        found = true;
        float3 seen = s.n, f0 = s.f0;
        float rough = s.roughness;
        bool hair = dot(s.strand, s.strand) > 0.0f;
        if (hair) {
            comb(F, s, -r.dir, rng);
            seen = s.smooth_;
            f0 = hair_f0(s.tint);
            rough = 0.4f;
        }
        float t = h.t + gone;
        x.p = s.p;
        x.t = t;
        was = place_of_hit_before(F, h, s.p);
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
        x.diffuse = pack_color(s.diffuse, float(s.flags & PIXEL_FLAGS) / 255.0f);
        x.f0 = pack_color(s.f0, s.roughness);
        emitted = s.emissive;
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
                w.tag = (F.frame & 0xffffu) | ((x.f0 >> 24) << 16) | (1u << 24);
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
    if (mirrors > 0.0f) w.weight = float3(w.weight) * mirrors;
    // Behind glass that bends rays much, a pixel takes in more than one point can stand for, and it moves with the glass. Such a
    // pixel is only what the glass shows, all of which rays of its own find.
    bool bent = solid && (dot(r.dir, straight) < 0.999f || luminance(float3(front.weight)) + mirrors > 0.35f);
    if (!found) base += through * (bent ? sky_radiance(F, r.dir) : min(sky_seen(F, r.dir), float3(brightest(F) * 4.0f)));
    else if (!bent) base += through * emitted;
    if (solid) {
        uint all = uint(F.size.x) * uint(F.size.y);
        Pane rest = front;
        rest.weight = float3(0.0f);
        if (mirrors <= 0.0f) w = rest;
        shine = float3(front.weight) + float3(w.weight);
        if (bent) {
            if (found) {
                rest.p = r.origin;
                rest.dir = pack_direction(r.dir);
                rest.weight = through;
            } else shine += through;
            found = true;
            x.p = front_p;
            x.t = front_t;
            x.ng = x.n = pack_direction(front_n);
            x.diffuse = x.f0 = 0u;
            n = front_n;
            roughness = 0.0f;
            was = front_was;
            depth = F.near / max(front_t * dot(straight, F.camera_forward), F.near);
        }
        F.panes[at] = front;
        F.panes[at + all] = w;
        F.panes[at + 2u * all] = rest;
        list_add(F, LIST_GLASS, at);
    } else if (mirrors > 0.0f) {
        F.panes[at] = w;
        list_add(F, LIST_PANES, at);
    }
    before = place_before(F, found ? float4(was, 1.0f) : float4(r.dir, 0.0f));
    // The pixel's center, not the jittered ray through it, is where the motion begins.
    float2 now = (float2(px) + 0.5f + F.jitter) / F.size;
    F.pixels[at] = x;
    F.through[at] = pack_color(through, 0.0f);
    F.paths[at] = pack_path(no_path(), 0.0f);
    if (!found || bent) tex_write(F.specular_distance_out, px, float4(0.0f));
    else if (paths_are_due(F, px, x, before - now)) list_add(F, LIST_PATHS, at);
    tex_write(F.base_out, px, float4(base, 1.0f));
    tex_write(F.depth_out, px, float4(depth));
    tex_write(F.motion_out, px, float4(before - now, 0.0f, 0.0f));
    tex_write(F.normal_out, px, float4(n, 0.0f));
    tex_write(F.roughness_out, px, float4(roughness));
    tex_write(F.diffuse_out, px, float4(diffuse * through, 1.0f));
    tex_write(F.specular_out, px, float4(specular * through + shine, 1.0f));
}

// The light that comes back along the ray of a pane, and how far it went.
float3 pane_light(FRAME, Pane w, INOUT(uint) rng, OUT(float) far_) {
    float rough = float((w.tag >> 16) & 0xffu) / 255.0f;
    Arrival a = gather(F, float3(w.p), unpack_direction(w.dir), max(rough * rough * 0.5f, F.pixel_angle), true, rng);
    if (a.open) {
        float3 sun, rest = explore(F, a.p, a.n, rng, sun);
        a.light = a.white * rest + a.sunny * sun;
    }
    far_ = min(a.t, 60000.0f);
    return tame(F, a.light * float3(w.weight));
}

KERNEL_LINE(reflect_panes) {
    if (px.x >= F.lists[LIST_PANES].count) return;
    uint at = list_get(F, LIST_PANES, px.x), rng = random_seed(uint2(at, 0u), F.frame, 12u);
    Pane w = F.panes[at];
    float far_;
    float3 light = pane_light(F, w, rng, far_);
    uint2 to = index_pixel(F, at);
    if ((w.tag >> 24) != 0u) tex_write(F.specular_distance_out, to, float4(far_));
    tex_write(F.base_both, to, tex_read(F.base_both, to) + float4(light, 0.0f));
}

// What solid glass mirrors, and what is seen through it where it bends rays.
KERNEL_LINE(look_through_glass) {
    if (px.x >= F.lists[LIST_GLASS].count) return;
    uint at = list_get(F, LIST_GLASS, px.x), rng = random_seed(uint2(at, 0u), F.frame, 13u);
    uint2 to = index_pixel(F, at);
    float3 light = tex_read(F.base_both, to).rgb;
    for (uint i = 0u; i < 3u; i++) {
        Pane w = F.panes[at + i * uint(F.size.x) * uint(F.size.y)];
        if (max3(float3(w.weight)) <= 0.0f) continue;
        float far_;
        light += pane_light(F, w, rng, far_);
        if ((w.tag >> 24) != 0u && pixel_roughness(F.pixels[at]) > 0.0f) tex_write(F.specular_distance_out, to, float4(far_));
    }
    tex_write(F.base_both, to, float4(light, 1.0f));
}
