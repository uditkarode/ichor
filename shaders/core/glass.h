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

// The sun in curved glass or varnish, where its image is much smaller than a pixel: as on a rough surface whose normals vary
// as much as those of the glass do within `width`. `alpha` is the square of its own roughness. `flat_` says that this is too
// flat and smooth for that, so that the ray that shows what is mirrored shows the sun too.
float3 sun_in_glass(FRAME, Hit h, Surface s, float3 dir, float width, float alpha, float mirrors, INOUT(uint) rng, OUT(bool) flat_) {
    flat_ = true;
    float nol = dot(s.n, F.sun_direction), nov = -dot(s.n, dir);
    if (nol <= 0.0f || nov <= 0.01f || F.sun_illuminance.x <= 0.0f) return float3(0.0f);
    Instance i = F.instances[h.instance];
    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 a = unpack_direction(F.vertices[v.x].normal), b = unpack_direction(F.vertices[v.y].normal), c = unpack_direction(F.vertices[v.z].normal);
    float3 p = F.positions[v.x], e1 = instance_vector(i, float3(F.positions[v.y]) - p), e2 = instance_vector(i, float3(F.positions[v.z]) - p);
    float bent = max(length(b - a) / max(length(e1), 1e-6f), length(c - a) / max(length(e2), 1e-6f)) * width;
    if (max(bent, alpha) < SUN_RADIUS) return float3(0.0f);
    flat_ = false;
    // Normals spread evenly over the pixel and the sun's disk, as a bell curve that is as wide as both.
    float a2 = min(bent * bent / 6.0f + SUN_RADIUS * SUN_RADIUS / 8.0f + sq(alpha), 0.1f);
    float noh = max(dot(s.n, normalize(F.sun_direction - dir)), 1e-3f), cos2 = noh * noh;
    float d = alpha > 0.0f ? ggx_d(a2, noh) : exp((cos2 - 1.0f) / (cos2 * a2)) / (PI * a2 * cos2 * cos2);
    if (d * mirrors < 0.02f || !trace_open(F, offset_origin(s.p, s.ng), sun_sample(F, random2(rng)), 1e6f)) return float3(0.0f);
    return min(sun_at(F, s.p) * (mirrors * d * smith_v(a2, nol, nov) * nol), float3(brightest(F)));
}

// Dust and the marks of fingers on glass. They are bright where the sun is on them, most of all
// against it. `share` is how much of the light behind them they hide. `sunny` is whether the sun is on this glass, or below
// zero while that is not known.
struct Film { float3 light; float share; };

Film film_on_glass(FRAME, Hit h, Surface s, Crossing c, float3 dir, INOUT(float) sunny, INOUT(uint) rng) {
    Film f;
    f.light = float3(0.0f);
    f.share = 0.0f;
    if (!c.solid || c.ratio > 0.7f) return f;
    uint3 v = triangle_vertices(F, F.instances[h.instance], h.primitive);
    float3 a = F.positions[v.x], p = a + (float3(F.positions[v.y]) - a) * h.bary.x + (float3(F.positions[v.z]) - a) * h.bary.y;
    float marks = smoothstep(0.4f, 0.9f, noise4(p * 55.0f).x * 0.6f + noise4(p * 140.0f).x * 0.4f);
    f.share = min((0.003f + 0.008f * marks) / max(-dot(s.n, dir), 0.1f), 0.3f);
    float facing = dot(s.ng, F.sun_direction);
    float3 sun = sun_at(F, s.p) * (abs(facing) * INV_PI);
    if (!shows(F, sun * f.share)) return f;
    if (sunny < 0.0f) sunny = trace_open(F, offset_origin(s.p, facing > 0.0f ? s.ng : -s.ng), sun_sample(F, random2(rng)), 1e6f) ? 1.0f : 0.0f;
    f.light = sun * (sunny * f.share * (0.7f + 3.0f * sq(sq(saturate(dot(dir, F.sun_direction))))));
    return f;
}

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
    float3 to = reflect(dir, to_world(sample_visible_normal(normalize(v), max(sq(s.coat_roughness), 1e-4f), u), t, b, n));
    float below = dot(to, s.ng);
    return below > 0.0f ? to : normalize(to + s.ng * (0.01f - below));
}

// The light of lamps in rough varnish, over what it mirrors. The ray that shows the rest meets small lamps too seldom, so this
// one aims at them, and that one leaves them out.
#define COAT_AIMS 0.15f
float3 lamps_in_coat(FRAME, Surface s, float3 dir, float3 n, float share, INOUT(uint) rng) {
    float a2 = sq(max(sq(s.coat_roughness), 1e-4f)), nov = max(-dot(n, dir), 1e-3f), sum = 0.0f, tries = lamps_matter(F) ? 8.0f : 2.0f;
    float3 light = float3(0.0f), lamp = float3(0.0f);
    uint cell = lamp_cell(F, s.p, float3(random2(rng), random(rng))), slot = NO_HIT;
    for (float i = 0.0f; i < tries; i++) {
        LampPick k = pick_lamp(F, cell, (i + random(rng)) / tries, random(rng));
        Light l = F.lights[k.light];
        LightSample x = light_from(F, l, light_point(l, random2(rng)) - s.p, k.chance);
        if (x.pdf <= 0.0f || dot(x.dir, s.ng) <= 0.0f) continue;
        float3 e = x.radiance * (share * visible_normal_pdf(a2, saturate(dot(n, normalize(x.dir - dir))), nov) / (tries * x.pdf));
        float w = luminance(e) * k.seen;
        if (!(w > 0.0f)) continue;
        sum += w;
        if (random(rng) * sum < w) { light = e / w; lamp = s.p + x.dir * x.distance; slot = k.slot; }
    }
    float keep = worth_a_ray(F, sum);
    if (sum <= 0.0f || random(rng) > keep) return float3(0.0f);
    bool arrives = lamp_shows(F, s.p, s.ng, lamp);
    note_lamp(F, cell, slot, arrives);
    return arrives ? tame(F, light * (sum / keep)) : float3(0.0f);
}

// What a ray shows that goes through glass: its light, and the colors of what it meets for the denoiser.
struct GlassView { float3 light, diffuse, specular; };

// Light that a surface sends back along a ray that has come so far, with what is known of the light around it. Few other paths
// come to things in and under glass. Where the light cache knows nothing yet, and with `ask`, a lamp and what lies one step
// further tell about it, and the cache gets to know that. `shaded` is for the light that glasses keep from it.
float3 light_off(FRAME, Bounce s, float3 dir, float gone, bool ask, bool shaded, INOUT(uint) rng) {
    pick_side(s, rng);
    float3 all, sunless, sun = sun_shadowed(F, s.p, s.n, s.ng, rng);
    if (ask || !cache_light(F, s.p, s.ng, gone, rng, all, sunless)) {
        float3 t, b, beyond, beyond_sunless;
        basis(s.ng, t, b);
        float3 to = to_world(sample_cosine(random2(rng)), t, b, s.ng), from_ = offset_origin(s.p, s.ng);
        Hit h;
        sunless = lamps_on(F, s.p, s.ng, s.ng, 4, rng);
        if (!trace_bounce(F, from_, to, h)) sunless += sky_radiance(F, to);
        else {
            Bounce x = rough_bounce(F, from_ + to * h.t, to, h);
            pick_side(x, rng);
            if (cache_light(F, x.p, x.ng, 1e6f, rng, beyond, beyond_sunless)) sunless += sent_back(F, x, to, beyond_sunless, max(beyond - beyond_sunless, float3(0.0f)));
        }
        cache_add(F, s.p, s.ng, sunless + sun, sunless, rng);
    }
    if (shaded && max3(sun) > 0.0f && behind_vessel(F, s.p)) sun *= sun_past_glass(F, s.p, s.ng, offset_origin(s.p, s.ng), sun_sample(F, random2(rng)), 4);
    return s.glow + sent_back(F, s, dir, sunless, sun);
}

// Follows a ray through glass up to the first thing that is not glass, and then what one of the surfaces on the way mirrors, for
// all of them. `first` is what it meets first. `mask` is for what is not glass on the first way, and `gone` is how far the ray
// has come already.
#define GLASS_SURFACES 10
#define GLASS_BEHIND 3
// The same where a pixel is so many meters wide on the glass that such small things are lost in it. There solid pieces stand
// for leaves and hair, too.
#define GLASS_COARSE 0.0015f
#define GLASS_SURFACES_COARSE 6
#define GLASS_BEHIND_COARSE 1
// A ray with less than this share of its light left ends.
#define GLASS_DARK 0.02f
GlassView look_along(FRAME, HOLES, Ray r, Hit first, uint mask, float gone, bool ask, INOUT(uint) rng) {
    GlassView v;
    v.light = v.diffuse = v.specular = float3(0.0f);
    // `air` is the ray's direction before the piece of glass that it is in, and `pieces` how many it is in at once.
    float3 through = float3(1.0f), air = r.dir, mirror_p = float3(0.0f), mirror_dir = r.dir, mirror_color = float3(0.0f);
    float mirrors = 0.0f, mirror_cone = F.pixel_angle, cone = F.pixel_angle, sunny = -1.0f;
    bool coarse = (gone + first.t) * F.pixel_angle > GLASS_COARSE;
    int pieces = 0, left = coarse ? GLASS_SURFACES_COARSE : GLASS_SURFACES;
    bool wet = false, mirror_sun = false, second = false;
    for (int i = 0; i <= GLASS_SURFACES + GLASS_BEHIND + 1; i++) {
        Hit h = first;
        uint glass = left > 0 ? MASK_GLASS : 0u;
        bool found = i == 0 || (coarse || second ? trace_solid(F, r, MASK_SOLID | MASK_PROXY | MASK_SELF | glass, h) : trace_closest(F, holes, r, mask | glass, h)), ends = true;
        // What this surface mirrors, in which direction, and how much the ray widens there.
        float3 light = float3(0.0f), mirrored = float3(0.0f), p = r.origin, to = r.dir;
        float wide = F.pixel_angle;
        bool flat_ = false;
        if (!found) {
            light = second && mirror_sun ? sky_seen(F, r.dir) : sky_radiance(F, r.dir);
            if (!second) v.specular += through;
        } else {
            gone += h.t;
            ends = (F.materials[F.instances[h.instance].material].flags & MATERIAL_GLASS) == 0u;
            if (ends) {
                Bounce s = sharp_bounce(F, r.dir, h, second ? cone : gone * F.pixel_angle / max(h.t, 1e-3f));
                if (!second) {
                    v.diffuse += through * s.diffuse;
                    float3 shine = specular_albedo(s.f0, s.roughness, max(-dot(s.n, r.dir), 1e-3f));
                    v.specular += through * shine;
                    if (s.roughness < 0.25f && s.light == NO_LIGHT) {
                        p = offset_origin(s.p, s.ng);
                        to = reflect(r.dir, s.n);
                        mirrored = through * shine;
                        wide = max(s.roughness * s.roughness * 0.5f, F.pixel_angle);
                        s.f0 = float3(0.0f);
                        s.white = s.diffuse;
                    }
                }
                light = light_off(F, s, r.dir, gone, ask, !second, rng);
            } else {
                Footprint fp;
                fp.width = max(gone * F.pixel_angle, 1e-5f);
                fp.dx = fp.dy = float3(0.0f);
                Surface s = load_surface(F, h, r.dir, fp);
                Crossing c = cross_glass(F, h, s, r.dir);
                if (c.solid) through *= c.tint;
                if (!second) {
                    Film film = film_on_glass(F, h, s, c, r.dir, sunny, rng);
                    v.light += through * film.light;
                    v.diffuse += through * film.share;
                    through *= 1.0f - film.share;
                }
                if (c.mirrors < 1.0f) {
                    if (!second) {
                        // The sun comes into a piece of glass about as if its wall were not there. A drink bends it too much.
                        if (!wet) v.light += through * sun_in_glass(F, h, s, pieces > 0 ? air : r.dir, gone * F.pixel_angle, 0.0f, c.mirrors, rng, flat_);
                        wet = wet || (c.solid && c.ratio > 0.7f && c.ratio < 1.4f);
                        p = offset_origin(s.p, s.ng);
                        to = reflect(r.dir, s.n);
                        mirrored = through * c.mirrors;
                        v.specular += mirrored;
                        if (c.solid && !c.leaves && pieces == 0) air = r.dir;
                        if (c.solid) pieces = max(pieces + (c.leaves ? -1 : 1), 0);
                    }
                    if (!c.solid) through *= c.tint;
                    through *= 1.0f - c.mirrors;
                }
                pass_glass(s, c, r);
                left--;
            }
        }
        if (ends) v.light += second ? tame(F, through * light) : through * light;
        float much = luminance(mirrored);
        mirrors += much;
        if (random(rng) * mirrors < much) {
            mirror_p = p;
            mirror_dir = to;
            mirror_color = mirrored / much;
            mirror_cone = wide;
            mirror_sun = flat_;
        }
        if (!ends && max3(through) > (second ? 0.004f : GLASS_DARK)) continue;
        if (second || mirrors < 0.004f) break;
        second = true;
        through = mirror_color * mirrors;
        cone = mirror_cone;
        r.origin = mirror_p;
        r.dir = mirror_dir;
        left = coarse ? GLASS_BEHIND_COARSE : GLASS_BEHIND;
    }
    return v;
}
