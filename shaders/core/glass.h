// How light goes on at glass: thin panes let it pass straight, and solid pieces and drinks bend it. Where a drink touches its
// glass there is one surface, whose material has the index of refraction of the drink over that of the glass.

// What happens to a ray at a surface of glass.
struct Crossing {
    bool solid;
    // Whether the ray gets out of what the surface belongs to.
    bool leaves;
    // The index of refraction that the ray comes from over the one that it goes to.
    float ratio;
    // The share of light that is mirrored. A pane does so on both of its faces.
    float mirrors;
    // What is left of light after its way here through colored glass.
    float3 tint;
};

Crossing cross_glass(FRAME, Hit h, Surface s, float3 dir) {
    Crossing c;
    float facing = saturate(-dot(s.n, dir));
    c.solid = (s.flags & MATERIAL_SOLID) != 0u;
    c.leaves = false;
    c.ratio = 1.0f;
    if (!c.solid) {
        float one = fresnel_dielectric(facing, 1.5f);
        c.mirrors = 2.0f * one / (1.0f + one);
        c.tint = s.tint;
        return c;
    }
    float index = F.materials[F.instances[h.instance].material].index;
    c.leaves = dot(hit_normal(F, h), dir) > 0.0f;
    c.ratio = c.leaves ? index : 1.0f / index;
    c.mirrors = fresnel_dielectric(facing, 1.0f / c.ratio);
    c.tint = s.depth <= 0.0f ? s.tint : c.leaves ? pow(s.tint, float3(h.t / s.depth)) : float3(1.0f);
    return c;
}

// Sends a ray on behind a surface of glass, or back where nothing gets through.
void pass_glass(Surface s, Crossing c, INOUT(Ray) r) {
    r.origin = offset_origin(s.p, -s.ng);
    if (!c.solid) return;
    float3 to = refract(r.dir, s.n, c.ratio);
    if (dot(to, to) > 0.0f) {
        r.dir = normalize(to);
        return;
    }
    r.dir = reflect(r.dir, s.n);
    r.origin = offset_origin(s.p, s.ng);
}

// The sun in curved glass, where its image is much smaller than a pixel: as on a rough surface whose normals vary as much as
// those of the glass do within `width`. `flat_` says that this is too flat for that, so that the ray that shows what is
// mirrored shows the sun too.
float3 sun_in_glass(FRAME, Hit h, Surface s, float3 dir, float width, float mirrors, INOUT(uint) rng, OUT(bool) flat_) {
    flat_ = true;
    float nol = dot(s.n, F.sun_direction), nov = -dot(s.n, dir);
    if (nol <= 0.0f || nov <= 0.01f || F.sun_illuminance.x <= 0.0f) return float3(0.0f);
    Instance i = F.instances[h.instance];
    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 a = unpack_direction(F.vertices[v.x].normal), b = unpack_direction(F.vertices[v.y].normal), c = unpack_direction(F.vertices[v.z].normal);
    float3 p = F.positions[v.x], e1 = instance_vector(i, float3(F.positions[v.y]) - p), e2 = instance_vector(i, float3(F.positions[v.z]) - p);
    float bent = max(length(b - a) / max(length(e1), 1e-6f), length(c - a) / max(length(e2), 1e-6f)) * width;
    if (bent < SUN_RADIUS) return float3(0.0f);
    flat_ = false;
    // Normals spread evenly over the pixel and the sun's disk, as a bell curve that is as wide as both.
    float a2 = min(bent * bent / 6.0f + SUN_RADIUS * SUN_RADIUS / 8.0f, 0.1f);
    float noh = max(dot(s.n, normalize(F.sun_direction - dir)), 1e-3f), cos2 = noh * noh, d = exp((cos2 - 1.0f) / (cos2 * a2)) / (PI * a2 * cos2 * cos2);
    if (d * mirrors < 0.02f || !trace_open(F, offset_origin(s.p, s.ng), sun_sample(F, random2(rng)), 1e6f)) return float3(0.0f);
    return min(sun_at(F, s.p) * (mirrors * d * smith_v(a2, nol, nov) * nol), float3(brightest(F)));
}

// Dust and the marks of fingers on glass. They are bright where the sun is on them, most of all
// against it. `share` is how much of the light behind them they hide.
struct Film { float3 light; float share; };

Film film_on_glass(FRAME, Hit h, Surface s, Crossing c, float3 dir, INOUT(uint) rng) {
    Film f;
    f.light = float3(0.0f);
    f.share = 0.0f;
    if (!c.solid || c.ratio > 0.7f) return f;
    uint3 v = triangle_vertices(F, F.instances[h.instance], h.primitive);
    float3 a = F.positions[v.x], p = a + (float3(F.positions[v.y]) - a) * h.bary.x + (float3(F.positions[v.z]) - a) * h.bary.y;
    float marks = smoothstep(0.4f, 0.9f, noise4(p * 55.0f).x * 0.6f + noise4(p * 140.0f).x * 0.4f);
    f.share = min((0.004f + 0.012f * marks) / max(-dot(s.n, dir), 0.1f), 0.3f);
    float facing = dot(s.ng, F.sun_direction);
    float3 sun = sun_at(F, s.p) * (abs(facing) * INV_PI);
    if (!shows(F, sun * f.share) || !trace_open(F, offset_origin(s.p, facing > 0.0f ? s.ng : -s.ng), sun_sample(F, random2(rng)), 1e6f)) return f;
    f.light = sun * (f.share * (0.7f + 3.0f * sq(sq(saturate(dot(dir, F.sun_direction))))));
    return f;
}

// What a ray shows that goes through glass: its light, and the colors of what it meets for the denoiser.
struct GlassView { float3 light, diffuse, specular; };

// Light that a surface sends back along a ray that has come so far, with what is known of the light around it. Few other paths
// come to things in and under glass, so what is found out here goes to the light cache.
float3 light_off(FRAME, Bounce s, float3 dir, float gone, INOUT(uint) rng) {
    float3 all, sunless, sun;
    pick_side(s, rng);
    if (random(rng) > 0.05f && cache_light(F, s.p, s.ng, gone, rng, all, sunless)) sun = sun_shadowed(F, s.p, s.n, s.ng, rng);
    else {
        sunless = explore(F, s.p, s.ng, rng, sun);
        cache_add(F, s.p, s.ng, sunless + sun, sunless, rng);
    }
    if (max3(sun) > 0.0f && behind_vessel(F, s.p)) sun *= sun_past_glass(F, s.p, s.ng, offset_origin(s.p, s.ng), sun_sample(F, random2(rng)), rng);
    return s.glow + sent_back(F, s, dir, sunless, sun);
}

// Light along a ray that a surface mirrors, which may be inside glass or a drink. `sun` says whether that shows the sun, too.
#define GLASS_BEHIND 8
float3 light_along(FRAME, float3 origin, float3 dir, float cone, float gone, bool sun, INOUT(uint) rng) {
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = 1e6f;
    float3 through = float3(1.0f);
    for (int i = 0; i <= GLASS_BEHIND; i++) {
        Hit h;
        if (!trace_closest(F, r, MASK_SOLID | MASK_PROXY | MASK_SELF | (i < GLASS_BEHIND ? MASK_GLASS : 0u), rng, h)) return through * (sun ? sky_seen(F, r.dir) : sky_radiance(F, r.dir));
        gone += h.t;
        if ((F.materials[F.instances[h.instance].material].flags & MATERIAL_GLASS) == 0u) return through * light_off(F, sharp_bounce(F, r.dir, h, cone), r.dir, gone, rng);
        Footprint fp;
        fp.width = max(gone * F.pixel_angle, 1e-5f);
        fp.dx = fp.dy = float3(0.0f);
        Surface s = load_surface(F, h, r.dir, fp);
        Crossing c = cross_glass(F, h, s, r.dir);
        through *= c.tint * (c.mirrors < 1.0f ? 1.0f - c.mirrors : 1.0f);
        if (max3(through) < 0.01f) return float3(0.0f);
        pass_glass(s, c, r);
    }
    return float3(0.0f);
}

// Follows a ray through glass up to the first thing that is not glass, and gathers what all surfaces on the way mirror. `mask`
// is for what is not glass, and `gone` is how far the ray has come already.
#define GLASS_SURFACES 16
GlassView look_along(FRAME, Ray r, uint mask, float gone, INOUT(uint) rng) {
    GlassView v;
    v.light = v.diffuse = v.specular = float3(0.0f);
    // One surface shows what it mirrors for all but the first piece of glass, whose own is the clearest. `air` is the ray's
    // direction before the piece that it is in, and `pieces` how many it is in at once.
    float3 through = float3(1.0f), air = r.dir, mirror_p = float3(0.0f), mirror_dir = r.dir, mirror_color = float3(0.0f);
    float mirrors = 0.0f, mirror_cone = F.pixel_angle;
    int pieces = 0;
    bool solid = false, wet = false, mirror_sun = false;
    for (int i = 0; i < GLASS_SURFACES; i++) {
        Hit h;
        if (!trace_closest(F, r, mask | (i < GLASS_SURFACES - 1 ? MASK_GLASS : 0u), rng, h)) {
            v.light += through * sky_radiance(F, r.dir);
            v.specular += through;
            break;
        }
        Footprint fp;
        fp.width = max((gone + h.t) * F.pixel_angle, 1e-5f);
        fp.dx = fp.dy = float3(0.0f);
        if ((F.materials[F.instances[h.instance].material].flags & MATERIAL_GLASS) == 0u) {
            Bounce s = sharp_bounce(F, r.dir, h, fp.width / max(h.t, 1e-3f));
            v.diffuse += through * s.diffuse;
            float3 shine = specular_albedo(s.f0, s.roughness, max(-dot(s.n, r.dir), 1e-3f));
            v.specular += through * shine;
            if (s.roughness < 0.25f && s.light == NO_LIGHT) {
                float much = luminance(through * shine);
                mirrors += much;
                if (random(rng) * mirrors < much) {
                    mirror_p = offset_origin(s.p, s.ng);
                    mirror_dir = reflect(r.dir, s.n);
                    mirror_color = through * shine / much;
                    mirror_cone = max(s.roughness * s.roughness * 0.5f, F.pixel_angle);
                    mirror_sun = false;
                }
                s.f0 = float3(0.0f);
                s.white = s.diffuse;
            }
            v.light += through * light_off(F, s, r.dir, gone + h.t, rng);
            break;
        }
        Surface s = load_surface(F, h, r.dir, fp);
        Crossing c = cross_glass(F, h, s, r.dir);
        gone += h.t;
        if (c.solid) through *= c.tint;
        Film film = film_on_glass(F, h, s, c, r.dir, rng);
        v.light += through * film.light;
        v.diffuse += through * film.share;
        through *= 1.0f - film.share;
        if (c.mirrors < 1.0f) {
            bool flat_;
            float3 mirrored = through * c.mirrors, p = offset_origin(s.p, s.ng), to = reflect(r.dir, s.n);
            // The sun comes into a piece of glass about as if its wall were not there. A drink bends it too much for that.
            if (wet) flat_ = false;
            else v.light += through * sun_in_glass(F, h, s, pieces > 0 ? air : r.dir, gone * F.pixel_angle, c.mirrors, rng, flat_);
            wet = wet || (c.solid && c.ratio > 0.7f && c.ratio < 1.4f);
            v.specular += mirrored;
            if (c.solid && !solid) {
                solid = true;
                v.light += tame(F, mirrored * light_along(F, p, to, F.pixel_angle, gone, flat_, rng));
            } else {
                float much = luminance(mirrored);
                mirrors += much;
                if (random(rng) * mirrors < much) {
                    mirror_p = p;
                    mirror_dir = to;
                    mirror_color = mirrored / much;
                    mirror_cone = F.pixel_angle;
                    mirror_sun = flat_;
                }
            }
            if (!c.solid) through *= c.tint;
            through *= 1.0f - c.mirrors;
            if (c.solid && !c.leaves && pieces == 0) air = r.dir;
            if (c.solid) pieces = max(pieces + (c.leaves ? -1 : 1), 0);
        }
        pass_glass(s, c, r);
    }
    if (mirrors > 0.0f) v.light += tame(F, mirror_color * mirrors * light_along(F, mirror_p, mirror_dir, mirror_cone, gone, mirror_sun, rng));
    return v;
}
