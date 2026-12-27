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

// What a pixel mirrors: the strongest image, and one of the others by chance, which stands for all of them.
struct Images { Pane first, other; float most, sum; };

void add_image(INOUT(Images) m, Pane w, INOUT(uint) rng) {
    float much = luminance(float3(w.weight));
    if (!(much > 0.0f)) return;
    // What is in front stays the first one unless another is clearly stronger, so that it is the same in each frame.
    if (much > m.most * 1.5f) {
        Pane before = m.first;
        float it = m.most;
        m.first = w;
        m.most = much;
        if (it <= 0.0f) return;
        w = before;
        much = it;
    }
    m.sum += much;
    if (random(rng) * m.sum < much) m.other = w;
}
Pane image_of(FRAME, Hit h, Surface s, float3 to, float3 weight, float roughness, uint flags) {
    Pane w;
    w.p = offset_origin(s.p, s.ng);
    w.dir = pack_direction(to);
    w.weight = weight;
    w.tag = (F.frame & 0xffffu) | (uint(saturate(roughness) * 255.0f + 0.5f) << 16) | flags;
    w.instance = h.instance;
    w.primitive = h.primitive;
    w.bary = h.bary;
    return w;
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
    Images mirrors;
    mirrors.most = mirrors.sum = 0.0f;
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
            bool flat_;
            base += through * sun_in_glass(F, h, s, r.dir, gone * F.pixel_angle, 0.0f, c.mirrors, rng, flat_);
            // Its light comes back through the panes in front of it.
            add_image(mirrors, image_of(F, h, s, reflect(r.dir, s.n), through * through * c.mirrors, 0.0f, flat_ ? PANE_SUN : 0u), rng);
            through *= c.tint * (1.0f - c.mirrors);
            pass_glass(s, c, r);
            continue;
        }
        age(F, s, true);
        soak(F, s, h.instance < F.first_mover);
        found = true;
        if (s.coat > 0.0f) {
            Surface c = s;
            float share = coat_mirrors(s, r.dir, c.n);
            bool flat_;
            base += through * sun_in_glass(F, h, c, r.dir, (h.t + gone) * F.pixel_angle, sq(s.coat_roughness), share, rng, flat_);
            add_image(mirrors, image_of(F, h, s, coat_direction(s, r.dir, c.n, random2(rng)), through * share, s.coat_roughness, PANE_SURFACE | PANE_COAT | (flat_ ? PANE_SUN : 0u)), rng);
            through *= 1.0f - share;
        }
        float3 seen = s.n, f0 = s.f0;
        float rough = s.roughness;
        bool hair = dot(s.strand, s.strand) > 0.0f;
        if (hair) {
            s.n = s.strand;
            s.f0 = s.tint;
            s.roughness = 0.4f;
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
        bool joint = F.sun_illuminance.x > 0.0f && random(rng) >= relief_open(F, h, s, sun_sample(F, random2(rng)), rng);
        x.diffuse = pack_color(s.diffuse, float((((s.flags & ~MATERIAL_HAIR) | (hair ? MATERIAL_HAIR : 0u)) & PIXEL_FLAGS) | (moved ? PIXEL_MOVED : 0u) | ((s.flags & SURFACE_MATTE) != 0u ? PIXEL_MATTE : 0u) | (joint ? PIXEL_IN_JOINT : 0u)) / 255.0f);
        x.f0 = pack_color(s.f0, s.roughness);
        base += through * s.emissive;
        if (is_mirror(F, x)) {
            Brdf m = whole_brdf(x, -r.dir);
            m.specular_chance = 1.0f;
            float pdf;
            float3 to = brdf_direction(m, -r.dir, float3(random2(rng), 0.0f), true), f = brdf_eval_layer(m, -r.dir, to, true, pdf);
            if (pdf > 0.0f && dot(to, s.ng) > 0.0f) add_image(mirrors, image_of(F, h, s, to, through * f / pdf, s.roughness, PANE_SURFACE), rng);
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
    else {
        if (mirrors.most > 0.0f) {
            F.panes[at] = mirrors.first;
            list_add(F, LIST_PANES, at);
        }
        if (mirrors.sum > 0.0f) {
            // Dim images get their ray only now and then.
            float keep = min(mirrors.sum * 50.0f, 1.0f);
            if (random(rng) < keep) {
                mirrors.other.weight = float3(mirrors.other.weight) * (mirrors.sum / (keep * luminance(float3(mirrors.other.weight))));
                F.panes[at + uint(F.size.x) * uint(F.size.y)] = mirrors.other;
                list_add(F, LIST_REST, at);
            }
        }
    }
    if (!found) base += through * min(sky_seen(F, r.dir), float3(brightest(F) * 4.0f));
    before = place_before(F, found ? float4(was, 1.0f) : float4(r.dir, 0.0f));
    // The pixel's center, not the jittered ray through it, is where the motion begins.
    float2 now = (float2(px) + 0.5f + F.jitter) / F.size;
    F.pixels[at] = x;
    F.through[at] = pack_color(through, 0.0f);
    F.paths[at] = pack_path(no_path(), 0.0f);
    tex_write(F.specular_distance_out, px, float4(0.0f));
    tex_write(F.shine_out, px, float4(0.0f));
    if (found && !solid && paths_are_due(F, px, x, before - now)) list_add(F, LIST_PATHS, at);
    tex_write(F.base_out, px, float4(base, 1.0f));
    tex_write(F.depth_out, px, float4(depth));
    tex_write(F.motion_out, px, float4(before - now, 0.0f, 0.0f));
    tex_write(F.normal_out, px, float4(n, 0.0f));
    tex_write(F.roughness_out, px, float4(roughness));
    tex_write(F.settled_out, px, float4(0.0f));
    tex_write(F.diffuse_out, px, float4(diffuse * through, 1.0f));
    tex_write(F.specular_out, px, float4(specular * through, 1.0f));
}

// Where the last frame showed the place that a mirror shows now, relative to where it is now. `q` and `q_before` are the
// place and where it was, or its direction for the sky.
float2 mirrored_motion(FRAME, uint2 px, Pane w, bool sky, float3 q, float3 q_before) {
    Hit m;
    m.instance = w.instance;
    m.primitive = w.primitive;
    m.bary = w.bary;
    m.t = 0.0f;
    float3 p = w.p, to = sky ? q : normalize(q - p), t, b;
    float3 n = normalize(normalize(F.camera_position - p) + to);
    basis(n, t, b);

    // How the normal turns along the surface, from the corners of the triangle.
    Instance i = F.instances[w.instance];
    uint3 v = triangle_vertices(F, i, w.primitive);
    float3 a = F.positions[v.x], e1 = instance_vector(i, float3(F.positions[v.y]) - a), e2 = instance_vector(i, float3(F.positions[v.z]) - a);
    float3 na = normalize(instance_normal(i, unpack_direction(F.vertices[v.x].normal)));
    float side = dot(na, n) < 0.0f ? -1.0f : 1.0f;
    float3 d1 = (normalize(instance_normal(i, unpack_direction(F.vertices[v.y].normal))) - na) * side, d2 = (normalize(instance_normal(i, unpack_direction(F.vertices[v.z].normal))) - na) * side;
    float4 e = float4(dot(e1, t), dot(e2, t), dot(e1, b), dot(e2, b));
    float det = e.x * e.w - e.y * e.z;
    // The change of the normal along `t` for steps along `t` and `b`, then that along `b`.
    float4 turn = float4(0.0f);
    if (abs(det) > 1e-12f) turn = float4(dot(d1, t) * e.w - dot(d2, t) * e.z, dot(d2, t) * e.x - dot(d1, t) * e.y, dot(d1, b) * e.w - dot(d2, b) * e.z, dot(d2, b) * e.x - dot(d1, b) * e.y) / det;

    // The place on the mirror from which the last eye saw it there: the normal has to be halfway between both directions.
    float3 p_before = place_of_hit_before(F, m, p), at = p_before;
    float2 step_ = float2(0.0f);
    for (int k = 0; k < 2; k++) {
        float3 eye = F.camera_position_before - at, there = sky ? q_before : q_before - at;
        float la = length(eye), lb = sky ? 1e9f : max(length(there), 1e-3f);
        float3 u = eye / la, o = sky ? there : there / lb, h = u + o, n_at = normalize(n + t * (turn.x * step_.x + turn.y * step_.y) + b * (turn.z * step_.x + turn.w * step_.y));
        float2 off = float2(dot(h - n_at * dot(h, n_at), t), dot(h - n_at * dot(h, n_at), b)), ut = float2(dot(u, t), dot(u, b)), ot = float2(dot(o, t), dot(o, b));
        float c = dot(h, n_at);
        float4 k_ = float4(1.0f - ut.x * ut.x, -ut.x * ut.y, -ut.x * ut.y, 1.0f - ut.y * ut.y) / la + float4(1.0f - ot.x * ot.x, -ot.x * ot.y, -ot.x * ot.y, 1.0f - ot.y * ot.y) / lb + turn * c;
        float d = k_.x * k_.w - k_.y * k_.z;
        // Hollow mirrors near their focus have no such place.
        if (!(d > 1e-6f)) { at = p_before; break; }
        step_ += float2(k_.w * off.x - k_.y * off.y, k_.x * off.y - k_.z * off.x) / d;
        if (!(dot(step_, step_) < 0.04f * la * la)) { at = p_before; break; }
        at = p_before + t * step_.x + b * step_.y;
    }
    return place_before(F, float4(at, 1.0f)) - (float2(px) + 0.5f + F.jitter) / F.size;
}

// What lets a ray in a mirror's direction and one towards a lamp share the light of that lamp.
struct Gloss { float3 n, v; float roughness, alpha; };

Gloss gloss_of(FRAME, uint at, Pane w, float rough) {
    Gloss g;
    g.v = normalize(F.camera_position - float3(w.p));
    g.roughness = rough;
    if ((w.tag & PANE_COAT) == 0u) {
        g.n = unpack_direction(F.pixels[at].n);
        g.alpha = max(sq(rough), MIN_ALPHA);
        return g;
    }
    g.alpha = max(sq(rough), VARNISH_ALPHA);
    // Varnish is flat over the bumps of what it covers.
    Instance i = F.instances[w.instance];
    uint3 v = triangle_vertices(F, i, w.primitive);
    float2 b = w.bary;
    g.n = normalize(instance_normal(i, unpack_direction(F.vertices[v.x].normal) * (1.0f - b.x - b.y) + unpack_direction(F.vertices[v.y].normal) * b.x + unpack_direction(F.vertices[v.z].normal) * b.y));
    if (dot(g.n, g.v) < 0.0f) g.n = -g.n;
    return g;
}
// The chance per solid angle that the mirror's ray goes to `dir`.
float gloss_pdf(Gloss g, float3 dir) {
    return visible_normal_pdf(sq(g.alpha), saturate(dot(g.n, normalize(g.v + dir))), max(dot(g.n, g.v), 1e-3f));
}

// The light that varnish mirrors from one lamp, before its share. `lamps_in_mirror` does this for smooth surfaces themselves.
float3 lamps_in_varnish(FRAME, float3 p, Gloss g, float weight, INOUT(uint) rng) {
    uint lamp;
    float chance;
    if (pick_mirrored_lamp(F, p, g.n, g.v, g.roughness, random(rng), lamp, chance) <= 0.0f) return float3(0.0f);
    Light l = F.lights[part_of_lamp(F, lamp, random(rng))];
    LightSample s = light_from(F, l, light_point(l, random2(rng)) - p, chance * l.share);
    if (s.pdf <= 0.0f || dot(s.dir, g.n) <= 0.0f) return float3(0.0f);
    float pdf = gloss_pdf(g, s.dir);
    float3 light = s.radiance * (pdf / (s.pdf + pdf));
    float keep = worth_a_ray(F, luminance(light) * weight);
    if (random(rng) > keep || !lamp_shows(F, p, g.n, p + s.dir * s.distance)) return float3(0.0f);
    return light / keep;
}

// Finds the light of the mirror images in the list `push.a`.
KERNEL_LINE(reflect_panes) {
    if (px.x >= F.lists[push.a].count) return;
    bool first = push.a == LIST_PANES;
    uint at = list_get(F, push.a, px.x), rng = random_seed(uint2(at, push.a), F.frame, 12u);
    Pane w = F.panes[first ? at : at + uint(F.size.x) * uint(F.size.y)];
    float rough = float((w.tag >> 16) & 0xffu) / 255.0f;
    Ray r;
    r.origin = w.p;
    r.dir = unpack_direction(w.dir);
    r.t_min = 0.0f;
    r.t_max = 1e6f;
    float3 dir = r.dir;
    Hit h;
    // Mirrors show leaves and letters with their true outline.
    bool sky = !trace_closest(F, r, MASK_SOLID | MASK_SELF | MASK_HOLES | MASK_SELF_HOLES | MASK_DECAL, rng, h);
    Arrival a = arrive(F, sky, float3(w.p) + dir * (sky ? 0.0f : h.t), dir, h, max(rough * rough * 0.5f, F.pixel_angle), true, rng);
    if (a.open) {
        float3 sun, rest = explore(F, a.p, a.lit, rng, sun);
        a.light = a.white * rest + a.sunny * sun;
    }
    if (sky && (w.tag & PANE_SUN) != 0u) a.light = sky_seen(F, dir);
    uint2 to = index_pixel(F, at);
    if ((w.tag & PANE_SURFACE) != 0u && aims_at_lamps(F)) {
        Gloss g = gloss_of(F, at, w, rough);
        if (a.light_pdf > 0.0f) {
            // Rays towards lamps find the same light, and each way counts by how likely it is.
            float pdf = gloss_pdf(g, dir), aimed = mirrored_lamp_pdf(F, F.instances[h.instance].first_light + h.primitive, w.p, g.n, g.v, g.roughness);
            a.glow *= pdf / max(pdf + aimed * a.t * a.t / max(abs(dot(a.n, dir)), 1e-4f), 1e-9f);
        }
        if ((w.tag & PANE_COAT) != 0u) a.glow += lamps_in_varnish(F, w.p, g, luminance(float3(w.weight)), rng);
    }
    if ((w.tag & PANE_SURFACE) != 0u && rough < 0.2f && near_vessel(F, r.origin)) {
        // Bottles and glasses are seen in the table that they stand on.
        Hit glass;
        r.t_max = min(a.t, 1.0f);
        if (trace_closest(F, r, MASK_GLASS, rng, glass)) {
            r.t_max = 1e6f;
            a.light = look_along(F, r, MASK_SOLID | MASK_PROXY | MASK_SELF, length(r.origin - F.camera_position), rng).light;
            a.glow = float3(0.0f);
            a.t = glass.t;
            a.p = r.origin + dir * glass.t;
            h = glass;
            sky = false;
        }
    }
    float3 light = finite_or_zero(tame(F, (a.light + a.glow) * float3(w.weight)));
    if (first && F.own_denoiser == 0u && rough < SHINE_ROUGHNESS) {
        float2 motion = mirrored_motion(F, to, w, sky, sky ? dir : a.p, sky ? dir : place_of_hit_before(F, h, a.p));
        tex_write(F.shine_out, to, float4(light, 1.0f));
        tex_write(F.shine_motion_out, to, float4(motion, 0.0f, 0.0f));
        return;
    }
    if (first && (w.tag & PANE_SURFACE) != 0u) tex_write(F.specular_distance_out, to, float4(min(a.t, 60000.0f)));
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
