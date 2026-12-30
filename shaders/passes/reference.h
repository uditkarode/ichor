// A slow path tracer without shortcuts. The fast one is measured against its average over many frames.
#define REFERENCE_BOUNCES 12
// The share of the picks among all lamps. The others are among those that shine on the place, which a cell may not all know.
#define REFERENCE_OPEN_PICKS 0.25f

float reference_chance(FRAME, uint cell, uint light) { return mix(lamp_chance(F, cell, light), F.aliases[light].pdf, REFERENCE_OPEN_PICKS); }

// The surface that a path meets first, for a denoiser.
struct Guide { float3 color, normal; };

// `first` is the part of the light that leaves the surface that is seen without another bounce.
float3 reference_path(FRAME, HOLES, float2 at, INOUT(uint) rng, OUT(float3) first, OUT(Guide) guide) {
    float3 light = float3(0.0f), through = float3(1.0f);
    guide.color = guide.normal = float3(0.0f);
    first = float3(-1.0f);
    Ray r;
    r.origin = F.camera_position;
    r.dir = camera_direction(F, at, F.size_out);
    r.t_min = 0.0f;
    r.t_max = 1e6f;
    // The chance with which the last bounce picked this ray, or zero when only it could have.
    float chosen = 0.0f, cone = 0.0f, spread = F.pixel_angle;
    // Where it began. Panes that the ray passes since then don't change what a lamp's chance is measured from.
    float3 left = r.origin;
    uint cell = NO_HIT;
    bool primary = true;
    int panes = 0;
    for (int bounce = 0; bounce < REFERENCE_BOUNCES; ) {
        Hit h;
        uint mask = MASK_SOLID | MASK_GLASS | MASK_HOLES | (bounce == 0 ? MASK_DECAL : 0u) | (primary ? 0u : MASK_SELF | MASK_SELF_HOLES);
        bool met = bounce == 0 && panes == 0 ? trace_seen(F, holes, r, mask, h) : trace_closest(F, holes, r, mask, h);
        r.t_min = 0.0f;
        if (!met) {
            if (primary) {
                float passes;
                light += through * fog_light(F, r.origin, r.dir, FOG_REACH, true, rng, passes);
                through *= passes;
            }
            light += through * min(chosen == 0.0f ? sky_seen(F, r.dir) : sky_radiance(F, r.dir), float3(60000.0f));
            break;
        }
        cone += spread * h.t;
        // The fog's light from all around comes out of the cache, as in the fast picture.
        if (primary) {
            float passes;
            light += through * fog_light(F, r.origin, r.dir, h.t, true, rng, passes);
            through *= passes;
        }
        Footprint fp;
        if (primary) fp = pixel_footprint(F, r.dir, hit_normal(F, h), h.t);
        else { fp.width = max(cone, 1e-5f); fp.dx = fp.dy = float3(0.0f); }
        Surface s = load_surface(F, h, r.dir, fp);
        float3 v = -r.dir;

        if ((s.flags & MATERIAL_GLASS) != 0u) {
            Crossing c = cross_glass(F, h, s, r.dir);
            if (c.solid) through *= c.tint;
            float sunny = -1.0f;
            Film film = film_on_glass(F, h, s, c, r.dir, sunny, rng);
            light += through * film.light;
            through *= 1.0f - film.share;
            if (random(rng) < c.mirrors) {
                r.dir = reflect(r.dir, s.n);
                r.origin = offset_origin(s.p, s.ng);
                primary = primary && c.leaves;
                chosen = 0.0f;
            } else {
                if (!c.solid) through *= c.tint;
                pass_glass(s, c, r);
            }
            if (++panes > 64) break;
            continue;
        }

        // Between the threads of thin cloth light goes on as if nothing were there, and chance says which of the two a ray does. Like a pane this
        // changes neither where a ray is said to come from nor how it was picked, so its weight against rays to lamps stays right.
        if (cloth_here(F) == CLOTH_OPEN) {
            float3 straight = straight_through(F, h, r.dir);
            float goes = max3(straight);
            if (goes > 0.0f && random(rng) < goes) {
                through *= straight / goes;
                r.origin += r.dir * behind_layer(h.t);
                if (++panes > 64) break;
                continue;
            }
            through /= 1.0f - goes;
        }

        age(F, s, bounce == 0);
        if (bounce == 0) {
            soak(F, s, h.instance < F.first_mover);
            guide.color = through * saturate(s.diffuse + s.f0);
            guide.normal = s.n;
        }
        if (s.coat > 0.0f) {
            float3 n;
            if (random(rng) < coat_mirrors(s, r.dir, n)) {
                r.dir = coat_direction(s, r.dir, n, random2(rng));
                r.origin = offset_origin(s.p, s.ng);
                primary = false;
                chosen = 0.0f;
                if (++panes > 16) break;
                continue;
            }
        }
        if (max3(s.emissive) > 0.0f) {
            float w = 1.0f;
            if (chosen > 0.0f && s.light != NO_LIGHT) {
                Light l = F.lights[s.light];
                w = mis(chosen, light_from(F, l, s.p - left, reference_chance(F, cell, s.light)).pdf);
            }
            light += through * s.emissive * w;
        }

        Brdf m = surface_brdf(s, v);
        if (m.hair) s.ng = s.smooth_;
        float glow = 0.0f;
        if (bounce == 0 && (s.flags & MATERIAL_SKIN) != 0u) {
            // One of the two layers, since each gets its light at a point of its own.
            float share = m.specular_chance;
            bool film = random(rng) < share;
            m.specular_chance = film ? 1.0f : 0.0f;
            if (film) { m.diffuse = float3(0.0f); m.gain /= share; }
            else {
                Entry e = skin_entry(F, s, h.t * F.pixel_angle, rng);
                s.p = e.p;
                s.lift = float3(0.0f);
                s.ng = m.nd = e.n;
                m.diffuse *= e.weight / (1.0f - share);
                m.gain = float3(0.0f);
                glow = 1.0f;
            }
        }
        float3 out_ = offset_origin(s.p, s.ng);
        float pdf, deep = m.hair ? hair_depth(m.f0, random(rng)) : 0.0f;
        if (F.sun_illuminance.x > 0.0f) {
            float3 t, b;
            basis(F.sun_direction, t, b);
            float3 d = to_world(sample_cone(random2(rng), cos(SUN_RADIUS)), t, b, F.sun_direction);
            float3 f = brdf_eval(m, v, d, pdf);
            if (glow > 0.0f && dot(d, s.ng) < 0.0f) light += through * m.diffuse * skin_glow(F, holes, s.p, s.ng, d) * sun_at(F, s.p);
            float3 from_ = dot(d, s.ng) > 0.0f ? out_ : offset_origin(s.p, -s.ng);
            if (max3(f) > 0.0f && random(rng) < (bounce == 0 ? relief_open(F, h, s, d, rng) : 1.0f)) {
                float3 left = light_left_holes(F, holes, from_ + s.lift + d * deep, d, 1e6f);
                if (max3(left) > 0.0f) light += through * left * f * sun_at(F, s.p) * sun_past_glass(F, s.p, dot(d, s.ng) > 0.0f ? s.ng : -s.ng, from_, d, 14);
            }
        }
        if (F.light_count > 0u) {
            cell = lamp_cell(F, s.p, float3(random2(rng), random(rng)));
            uint i;
            float chance;
            if (random(rng) < REFERENCE_OPEN_PICKS) i = pick_light(F, random(rng), chance);
            else i = pick_lamp(F, cell, lamp_rest(F, cell), random(rng), random(rng)).light;
            Light l = F.lights[i];
            LightSample ls = light_from(F, l, light_point(l, random2(rng)) - s.p, reference_chance(F, cell, i));
            float3 f = brdf_eval(m, v, ls.dir, pdf);
            if (ls.pdf > 0.0f && max3(f) > 0.0f) {
                float3 from = (dot(ls.dir, s.ng) > 0.0f ? out_ : offset_origin(s.p, -s.ng)) + ls.dir * deep, way = s.p + ls.dir * ls.distance - from;
                float far_ = length(way);
                light += through * lamp_left_holes(F, holes, from, way / far_, far_) * f * ls.radiance / ls.pdf * mis(ls.pdf, pdf);
            }
        }

        bool specular;
        float3 l, u = float3(random2(rng), random(rng));
        float3 f = brdf_sample(m, v, u, random(rng), l, pdf, specular);
        if (max3(f) <= 0.0f) break;
        bool below = dot(l, s.ng) <= 0.0f;
        if (below && m.back == 0.0f) break;
        through *= f;
        r.origin = left = (below ? offset_origin(s.p, -s.ng) : out_) + l * deep;
        r.dir = l;
        chosen = pdf;
        spread = max(spread, specular ? s.roughness * s.roughness * 0.5f : 0.3f);
        primary = false;
        if (bounce++ == 0) first = light;
        if (bounce > 3) {
            float live = min(0.95f, max3(through));
            if (random(rng) > live) break;
            through /= live;
        }
    }
    if (first.x < 0.0f) first = light;
    return finite_or_zero(light);
}

// Each input picture of the denoiser has room for two float sums
// per pixel until give_photo replaces them with four halves.
uint cleaned_place(float2 size, uint2 px, uint picture) { return ((picture * uint(size.y) + px.y) * uint(size.x) + px.x) * 2u; }

KERNEL_HOLES(reference) {
    uint rng = random_seed(px, F.sample_index, 77u + F.sample_noise);
    // A tent over two pixels.
    float2 u = random2(rng) * 2.0f;
    float2 tent = float2(u.x < 1.0f ? sqrt(u.x) - 1.0f : 1.0f - sqrt(2.0f - u.x), u.y < 1.0f ? sqrt(u.y) - 1.0f : 1.0f - sqrt(2.0f - u.y));
    Guide guide;
    float3 first, c = reference_path(F, holes, float2(px) + 0.5f + tent, rng, first, guide);
    if (F.photo == PHOTO_CLEANED) {
        for (uint i = 0u; i < 6u; i++) {
            uint at = cleaned_place(F.size_out, px, i / 2u) + (i & 1u);
            float before = F.sample_index == 0u ? 0.0f : asfloat(F.guides[at]);
            F.guides[at] = asuint(before + (i < 3u ? guide.color[i] : guide.normal[i - 3u]));
        }
    }
    if (F.photo != 0u) {
        // A photo gives up some light of rare bright paths, which would show as white dots.
        float3 rest = max(c - first, float3(0.0f));
        c = first + rest * min(1.0f, 12.0f / max(F.state[0].exposure * max3(rest), 1e-9f));
    }
    float4 before = F.sample_index == 0u ? float4(0.0f) : tex_read(F.accumulated, px);
    tex_write(F.accumulated, px, before + float4(c, 1.0f));
}
KERNEL(reference_resolve) {
    float4 c = tex_read(F.accumulated, px);
    tex_write(F.linear_out, px, float4(min(c.rgb / max(c.a, 1.0f), float3(60000.0f)), 1.0f));
}
