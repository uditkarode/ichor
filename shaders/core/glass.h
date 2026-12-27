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

// By how much the normals of a triangle differ within `width`.
float bent_within(FRAME, uint instance, uint primitive, float width) {
    Instance i = F.instances[instance];
    uint3 v = triangle_vertices(F, i, primitive);
    float3 a = unpack_direction(F.vertices[v.x].normal), b = unpack_direction(F.vertices[v.y].normal), c = unpack_direction(F.vertices[v.z].normal);
    float3 p = F.positions[v.x], e1 = instance_vector(i, float3(F.positions[v.y]) - p), e2 = instance_vector(i, float3(F.positions[v.z]) - p);
    return max(length(b - a) / max(length(e1), 1e-6f), length(c - a) / max(length(e2), 1e-6f)) * width;
}

// The sun in curved glass or varnish, where its image is much smaller than a pixel: as on a rough surface whose normals vary
// as much as those of the glass do within `width`. `alpha` is the square of its own roughness. `flat_` says that this is too
// flat and smooth for that, so that the ray that shows what is mirrored shows the sun too.
float3 sun_in_glass(FRAME, Hit h, Surface s, float3 dir, float width, float alpha, float mirrors, INOUT(uint) rng, OUT(bool) flat_) {
    flat_ = true;
    float nol = dot(s.n, F.sun_direction), nov = -dot(s.n, dir);
    if (nol <= 0.0f || nov <= 0.01f || F.sun_illuminance.x <= 0.0f) return float3(0.0f);
    float bent = bent_within(F, h.instance, h.primitive, width);
    if (max(bent, alpha) < SUN_RADIUS) return float3(0.0f);
    flat_ = false;
    float rough = min(sqrt(sq(bent * 0.5f) + sq(alpha)), 0.3f), a2 = rough * rough;
    float noh = saturate(dot(s.n, normalize(F.sun_direction - dir))), d = ggx_d(a2, noh);
    if (d * mirrors < 0.02f || !trace_open(F, offset_origin(s.p, s.ng), sun_sample(F, random2(rng)), 1e6f)) return float3(0.0f);
    // No mirror shows the sun brighter than it is.
    return min(sun_at(F, s.p) * (mirrors * min(d * smith_v(a2, nol, nov) * nol, 1.0f / (PI * sq(SUN_RADIUS)))), float3(brightest(F)));
}

// The smoothest that varnish can be.
#define VARNISH_ALPHA 1e-4f

// Varnish mirrors as a pane does that lies on the surface, by this share of the light. `n` is its normal, which does not
// follow the grain or the flakes below it.
float coat_mirrors(Surface s, float3 dir, OUT(float3) n) {
    n = s.smooth_;
    float facing = -dot(n, dir);
    if (facing < 0.02f) n = normalize(n + dir * (facing - 0.02f));
    return s.coat * fresnel_dielectric(saturate(-dot(n, dir)), 1.5f);
}
float3 coat_direction(Surface s, float3 dir, float3 n, float2 u) {
    float3 t, b;
    basis(n, t, b);
    float3 v = to_local(-dir, t, b, n);
    v.z = max(v.z, 1e-4f);
    float3 to = reflect(dir, to_world(sample_visible_normal(normalize(v), max(sq(s.coat_roughness), VARNISH_ALPHA), u), t, b, n));
    float below = dot(to, s.ng);
    return below > 0.0f ? to : normalize(to + s.ng * (0.01f - below));
}

// What a ray shows that goes through glass: its light, and the colors of what it meets for the denoiser.
struct GlassView { float3 light, diffuse, specular; };

// Light that a surface sends back along a ray, with what is known of the light around it. Leaves and thin cloth get it from both
// of their sides: an image as clear as this one shows it when one of them is left to chance.
float3 light_off(FRAME, Bounce s, float3 dir, float t, INOUT(uint) rng) {
    float3 light = s.glow;
    int sides = max3(s.through) > 0.0f ? 2 : 1;
    for (int i = 0; i < sides; i++) {
        if (i == 1) turn_over(s);
        float3 all, sunless, sun;
        if (cache_light(F, s.p, s.ng, t, rng, all, sunless)) sun = sun_shadowed(F, s.p, s.n, s.ng, rng);
        else sunless = explore(F, s.p, s.ng, rng, sun);
        light += sent_back(F, s, dir, sunless, sun);
    }
    return light;
}

// Light along a ray that a surface mirrors. `sun` says whether that shows the sun, too.
float3 light_along(FRAME, float3 origin, float3 dir, float cone, bool sun, INOUT(uint) rng) {
    Hit h;
    if (!trace_bounce(F, origin, dir, h)) return sun ? sky_seen(F, dir) : sky_radiance(F, dir);
    return light_off(F, sharp_bounce(F, dir, h, cone), dir, h.t, rng);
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
    bool solid = false, mirror_sun = false;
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
            v.light += through * light_off(F, s, r.dir, h.t, rng);
            break;
        }
        Surface s = load_surface(F, h, r.dir, fp);
        Crossing c = cross_glass(F, h, s, r.dir);
        gone += h.t;
        if (c.solid) through *= c.tint;
        if (c.mirrors < 1.0f) {
            bool flat_;
            v.light += through * sun_in_glass(F, h, s, r.dir, gone * F.pixel_angle, 0.0f, c.mirrors, rng, flat_);
            // Mirrored light comes back through all that is in front. What is mirrored inside leaves about as if the wall were
            // not there.
            float3 mirrored = through * through * c.mirrors, p = offset_origin(s.p, s.ng), to = reflect(pieces > 0 ? air : r.dir, s.n);
            v.specular += mirrored;
            if (c.solid && !solid) {
                solid = true;
                v.light += tame(F, mirrored * light_along(F, p, to, F.pixel_angle, flat_, rng));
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
    if (mirrors > 0.0f) v.light += tame(F, mirror_color * mirrors * light_along(F, mirror_p, mirror_dir, mirror_cone, mirror_sun, rng));
    return v;
}
