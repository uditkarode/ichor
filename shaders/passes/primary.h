// What the camera sees: surfaces, panes of glass in front of them, and the denoiser's guides.

// Keep list IDs stable since they seed the mirror rays. A pixel with solid
// glass never enters the mirror lists, so glass can fill the first list from
// the other end. Temporal reuse takes this slot next. Sharing uses the
// first two slots once the path and temporal lists have both finished.
uint list_index(FRAME, uint list, uint i) {
    uint n = uint(F.size.x) * uint(F.size.y);
    if (list == LIST_GLASS) return n - 1u - i;
    return list == LIST_PATHS ? n + i : i;
}

void list_add(FRAME, uint list, uint pixel) { F.listed[list_index(F, list, atomic_add(F.lists[list].count, 1u))] = pixel; }
uint list_get(FRAME, uint list, uint i) { return F.listed[list_index(F, list, i)]; }
uint2 index_pixel(FRAME, uint at) { return uint2(at % uint(F.size.x), at / uint(F.size.x)); }

// One thread for each list selected by the mask in push.a.
KERNEL_LINE(size_list) {
    uint i = px.x;
    if ((push.a & (1u << i)) == 0u) return;
    F.lists[i].groups = (F.lists[i].count + 63u) / 64u;
    F.lists[i].one = F.lists[i].also_one = 1u;
}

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

KERNEL_HOLES(see) {
    Ray r = camera_ray(F, px);
    Hit h;
    Seen s;
    s.instance = NO_HIT;
    s.primitive = 0u;
    s.bary = float2(0.0f);
    s.distance_or_mirror = 0u;
    if (trace_seen(F, holes, r, mask_behind(0), h)) {
        s.instance = h.instance;
        s.primitive = h.primitive;
        s.bary = h.bary;
        s.distance_or_mirror = asuint(h.t);
    }
    F.seen[pixel_index(F, px)] = s;
}

#ifdef GAME_CAPTURES
// A single primary ray with direct sun and sky, independent of the main denoiser.
KERNEL_HOLES(capture_scene) {
    Ray r = camera_ray(F, px);
    r.dir = camera_direction(F, float2(px) + 0.5f, F.size);
    float limit = F.section_from - dot(F.section, r.origin);
    float slope = dot(F.section, r.dir);
    if (slope > 0.0f) r.t_max = min(r.t_max, limit / slope);
    else if (slope < 0.0f) r.t_min = max(r.t_min, limit / slope);
    else if (limit < 0.0f) r.t_max = 0.0f;
    float3 light = sky_seen(F, r.dir);
    for (int i = 0; i < 32 && r.t_min < r.t_max; i++) {
        Hit h;
        if (!trace_closest(F, holes, r, MASK_SEEN | MASK_SELF | MASK_SELF_HOLES, h)) break;
        if ((F.instances[h.instance].gameLayers & F.capture_mask) == 0u) {
            r.t_min = h.t * 1.00001f + 1e-4f;
            continue;
        }
        Surface s = load_surface(F, h, r.dir, pixel_footprint(F, r.dir, hit_normal(F, h), h.t));
        float3 ambient = sky_radiance(F, float3(0.0f, 1.0f, 0.0f)) * (0.7f + 0.3f * s.n.y);
        float3 direct = sun_at(F, s.p) * (saturate(dot(s.n, F.sun_direction)) * INV_PI);
        light = s.emissive + s.diffuse * (ambient + direct) + s.f0 * sky_radiance(F, reflect(r.dir, s.n));
        break;
    }
    tex_write(F.display_out, px, float4(light, 1.0f));
}
#endif

// The way that a mirror sends a ray on, above the surface `ng`.
float3 mirrored_way(float3 dir, float3 n, float3 ng) {
    float3 to = reflect(dir, dot(n, dir) < 0.0f ? n : ng);
    float below = dot(to, ng);
    return below > 0.0f ? to : normalize(to + ng * (0.01f - below));
}

// What a pixel mirrors: the strongest image, and one of the others by chance, which stands for all of them.
struct Mirror { Pane image; PaneHit hit; };
struct Images { Mirror first, other; float most, sum, other_most; };

// In games the strongest one of the others stands for all of them.
void add_image(FRAME, INOUT(Images) m, Mirror w, INOUT(uint) rng) {
    float much = luminance(float3(w.image.weight));
    if (!(much > 0.0f)) return;
    // What is in front stays the first one unless another is clearly stronger, so that it is the same in each frame.
    if (much > m.most * 1.5f) {
        Mirror before = m.first;
        float it = m.most;
        m.first = w;
        m.most = much;
        if (it <= 0.0f) return;
        w = before;
        much = it;
    }
    m.sum += much;
    if (F.steady_light != 0u ? much > m.other_most : random(rng) * m.sum < much) {
        m.other = w;
        m.other_most = much;
    }
}
Mirror image_of(FRAME, Hit h, Surface s, float3 to, float3 weight, float roughness, uint flags) {
    Mirror m;
    Pane w;
    w.p = offset_origin(s.p, s.ng);
    w.dir = pack_direction(to);
    w.weight = weight;
    if ((flags & PANE_SURFACE) != 0u && roughness >= BLURS_LEAST) flags |= PANE_BLURS;
    w.tag = (uint(saturate(roughness) * 255.0f + 0.5f) << 16) | flags;
    m.image = w;
    m.hit.instance = h.instance;
    m.hit.primitive = h.primitive;
    m.hit.bary = h.bary;
    return m;
}

// A reflection can be behind a different triangle only when the camera
// ray has gone through water or glass. Otherwise see already saved the hit.
#define PANE_SEPARATE 1u
#define PANE_IN_SEEN 2u
PaneHit pane_hit(FRAME, uint at, uint slot) {
    if (F.pane_hit_mode == PANE_SEPARATE) return F.pane_hits[slot];
    PaneHit h;
    h.instance = F.pane_hit_mode == PANE_IN_SEEN ? F.seen[at].distance_or_mirror : F.seen[at].instance & ~SEEN_WATER;
    h.primitive = F.seen[at].primitive;
    h.bary = F.seen[at].bary;
    return h;
}

// The brightest light of a lamp that the denoiser gets, over the exposure. It takes the color out of anything brighter, and
// makes small lamps dim.
#define DENOISED_MOST 4.0f

// The most roughness that images in water get, below `SHINE_ROUGHNESS`.
#define WATER_IMAGE 0.09f

// The share of light that a meter of clear air takes away, and the meters after which that counts. Before them it can't be seen
// outdoors, but in a dim room by day the light of the sky in it would show on the walls.
#define LAND_HAZE 1.7e-4f
#define LAND_CLEAR 60.0f

KERNEL_HOLES(primary) {
    uint rng = random_seed(px, F.frame, 11u), at = pixel_index(F, px);
    Ray r = camera_ray(F, px);
    Seen first = F.seen[at];
    uint lift = 0u;
    // `lamp` is what the denoiser does not get, which is laid over the clean picture.
    float3 through = float3(1.0f), base = float3(0.0f), lamp = float3(0.0f);
    Pixel x;
    x.p = r.dir;
    x.t = -1.0f;
    x.ng = x.n = x.diffuse = x.f0 = x.cloth = 0u;
    float gone = 0.0f;
    float3 diffuse = float3(0.0f), specular = float3(0.0f), n = -r.dir;
    // `settled` is the share of a pixel that the denoiser leaves as it is.
    float roughness = 1.0f, depth = 0.0f, settled = 0.0f;
    float2 before;
    // Whether something is there, and whether it is solid glass, for which `look_through_glass` does the rest.
    bool found = false, solid = false, put = false;
    float3 was = float3(0.0f);
    Images mirrors;
    mirrors.most = mirrors.sum = mirrors.other_most = 0.0f;
    // Which water the ray is in, whether it is in one, and whether it has gone through its surface.
    uint liquid = 0u;
    bool wet = (CAMERA_OMITS & OMIT_LAND) == 0u && F.land_map != NO_TEXTURE && is_in_water(F, r.origin, liquid), bent = false;
    for (int pane = 0; pane < PANES_SEEN; pane++) {
        Hit h;
        h.instance = first.instance;
        h.primitive = first.primitive;
        h.bary = first.bary;
        h.t = asfloat(first.distance_or_mirror);
        if (pane == 0 ? h.instance == NO_HIT : !trace_closest(F, holes, r, mask_behind(pane), h)) break;
        Surface s = load_surface(F, h, r.dir, pixel_footprint(F, r.dir, hit_normal(F, h), h.t + gone));
        // A ray through glass can finish on another material. find_sun
        // uses the first hit for the correction to its origin.
        if (pane == 0 && needs_lift(s.flags)) lift = FIRST_LIFT;
        if (wet) {
            float3 keeps = exp(-water_fades(liquid) * h.t);
            base += through * water_light(F, r.origin, liquid) * (1.0f - keeps);
            through *= keeps;
        }
        if ((CAMERA_OMITS & OMIT_WATER) == 0u && (s.flags & MATERIAL_WATER) != 0u) {
            if (random(rng) < s.depth) {
                // Foam hides the water below it.
                s.flags = SURFACE_MATTE;
                s.diffuse = float3(0.72f);
                s.f0 = float3(0.03f);
                s.roughness = 0.8f;
                s.relief = s.coat_roughness = 0.0f;
            } else {
                liquid = F.materials[F.instances[h.instance].material].liquid;
                Crossing c = cross_glass(F, h, s, r.dir);
                gone += h.t;
                bool flat_;
                float rough = sqrt(2.0f * s.relief);
                base += through * sun_in_glass(F, h, s, r.dir, 0.0f, rough, c.mirrors, rng, flat_);
                // Waves that are too small for the pixel turn the image of each frame a little.
                float2 u = random2(rng);
                float3 facet = normalize(s.n + float3(cos(TAU * u.x), 0.0f, sin(TAU * u.x)) * (sqrt(-log(max(1.0f - u.y, 1e-4f)) * s.relief) * 0.5f)), to = reflect(r.dir, dot(facet, r.dir) < -0.01f ? facet : s.n);
                if (!c.leaves) to = normalize(float3(to.x, max(to.y, 0.004f), to.z));
                // `reflect_panes` gives clear images a layer of their own, and all of a lake has to be in the same one.
                add_image(F, mirrors, image_of(F, h, s, to, through * c.mirrors, min(sqrt(rough), WATER_IMAGE), flat_ ? PANE_SUN : 0u), rng);
                through *= 1.0f - c.mirrors;
                pass_glass(s, c, r);
                wet = dot(r.dir, float3(0.0f, 1.0f, 0.0f)) < 0.0f;
                bent = true;
                continue;
            }
        }
        if ((CAMERA_OMITS & OMIT_GLASS) == 0u && (s.flags & MATERIAL_GLASS) != 0u) {
            Crossing c = cross_glass(F, h, s, r.dir);
            gone += h.t;
            if (c.solid) {
                found = solid = true;
                x.p = s.p;
                x.t = gone;
                x.ng = pack_direction(s.ng);
                x.n = pack_direction(s.n);
                was = place_of_hit_before(F, h, s.p);
                put = was_put(F, h.instance);
                depth = F.near / max(gone * dot(r.dir, F.camera_forward), F.near);
                n = s.n;
                roughness = 0.0f;
                base = float3(0.0f);
                break;
            }
            bool flat_;
            base += through * sun_in_glass(F, h, s, r.dir, gone * F.pixel_angle, 0.0f, c.mirrors, rng, flat_);
            // Its light comes back through the panes in front of it.
            add_image(F, mirrors, image_of(F, h, s, reflect(r.dir, s.n), through * through * c.mirrors, 0.0f, flat_ ? PANE_SUN : 0u), rng);
            through *= c.tint * (1.0f - c.mirrors);
            pass_glass(s, c, r);
            continue;
        }
        age(F, s, true);
        soak(F, s, h.instance < F.first_mover);
        if (s.water > 0.05f) F.seen[at].instance = first.instance | SEEN_WATER;
        found = true;
        if ((CAMERA_OMITS & OMIT_COAT) == 0u && s.coat > 0.0f) {
            Surface c = s;
            float share = coat_mirrors(s, r.dir, c.n);
            bool flat_;
            base += through * sun_in_glass(F, h, c, r.dir, (h.t + gone) * F.pixel_angle, sq(s.coat_roughness), share, rng, flat_);
            add_image(F, mirrors, image_of(F, h, s, F.steady_light != 0u ? mirrored_way(r.dir, c.n, s.ng) : coat_direction(s, r.dir, c.n, random2(rng)), through * share, s.coat_roughness, PANE_SURFACE | PANE_COAT | (flat_ ? PANE_SUN : 0u)), rng);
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
        // What is in water is seen straight behind the place where the ray went in.
        if (bent) was = F.camera_position + camera_direction(F, float2(px) + 0.5f + F.jitter, F.size) * t;
        put = !bent && was_put(F, h.instance);
        bool moved = (s.flags & MATERIAL_FOLIAGE) == 0u && !bent && length(was - s.p) > MOVED_LEAST;
        x.ng = pack_direction(hair ? s.smooth_ : s.ng);
        x.n = pack_direction(s.n);
        if ((CAMERA_OMITS & OMIT_SKIN) == 0u && (s.flags & MATERIAL_SKIN) != 0u) {
            Entry e = skin_entry(F, s, t * F.pixel_angle, rng);
            Entrance o;
            // Resolve the first sample here so shade need not keep its position and normal.
            float3 sun = sun_at(F, s.p);
            o.sun = float2(0.0f);
            if (min(sun.x, min(sun.y, sun.z)) > 0.0f) o.sun = skin_sun(F, holes, e.p, unpack_direction(pack_direction(e.n)), sun_from(F, px));
            o.weight = pack_light(e.weight);
            F.entries[at] = o;
            x.ng = pack_direction(skin_normal(s));
        }
        bool joint = F.sun_illuminance.x > 0.0f && random(rng) >= relief_open(F, h, s, sun_sample(F, random2(rng)), rng);
        x.diffuse = pack_color(s.diffuse, float((((s.flags & ~MATERIAL_HAIR) | (hair ? MATERIAL_HAIR : 0u)) & PIXEL_FLAGS) | (moved ? PIXEL_MOVED : 0u) | ((s.flags & SURFACE_MATTE) != 0u ? PIXEL_MATTE : 0u) | ((s.flags & MATERIAL_CLOTH) != 0u ? ((s.flags & SURFACE_BACK) != 0u ? PIXEL_BACK : 0u) : joint ? PIXEL_IN_JOINT : 0u)) / 255.0f);
        x.cloth = hair ? 0u : pack_cloth(s, unpack_direction(x.n));
        x.f0 = pack_color(pixel_is_cloth(x) && (s.flags & MATERIAL_CLOTH) != 0u ? s.through : s.f0, s.roughness);
        float3 glow = through * s.emissive;
        if (cloth_here(F) == CLOTH_OPEN && (s.flags & MATERIAL_CLOTH) != 0u) glow += through * finite_or_zero(seen_through_cloth(F, r, h.t, straight_through(F, h, r.dir), rng));
        float bright = max3(glow) * F.state[0].exposure;
        if (F.denoiser != DENOISER_OWN && bright > DENOISED_MOST) lamp = glow * (1.0f - DENOISED_MOST / bright);
        base += glow - lamp;
        if (is_mirror(F, x)) {
            Brdf m = plain_brdf(x, -r.dir);
            m.specular_chance = 1.0f;
            float pdf;
            float3 to = brdf_direction(m, -r.dir, float3(random2(rng), 0.0f), true), f = brdf_eval_layer(m, -r.dir, to, true, pdf);
            if (F.steady_light != 0u) {
                to = mirrored_way(r.dir, s.n, s.ng);
                f = specular_albedo(s.f0, s.roughness, m.nov);
                pdf = 1.0f;
            }
            if (pdf > 0.0f && dot(to, s.ng) > 0.0f) add_image(F, mirrors, image_of(F, h, s, to, through * f / pdf, s.roughness, PANE_SURFACE), rng);
        }
        diffuse = s.diffuse;
        specular = specular_albedo(f0, rough, max(-dot(seen, r.dir), 1e-3f));
        if (pixel_is_cloth(x)) {
            Brdf m = woven_brdf(x, -r.dir);
            specular = threads_albedo(m.cloth, m.nov);
            diffuse = max(diffuse - specular, float3(0.0f));
            rough = sqrt(m.alpha);
        }
        n = seen;
        // MetalFX keeps the grain of all that is as smooth as a mirror. Where a surface gives back more light from below its
        // gloss, as paint does, that is noise. What it mirrors comes on its own.
        float below = luminance(diffuse);
        roughness = F.denoiser == DENOISER_DLSS ? rough : max(rough, 0.35f * smoothstep(0.2f, 0.45f, below / (below + 2.0f * luminance(specular) + 1e-4f)));
        depth = F.near / max(t * dot(r.dir, F.camera_forward), F.near);
        if (s.light != NO_LIGHT || max3(s.emissive) > 0.0f) {
            // What a sign or a lamp gives off counts as its color, which keeps letters and patterns sharp. `0.18` is the middle gray
            // that the exposure aims for.
            diffuse += s.emissive * (F.state[0].exposure / 0.18f);
            diffuse /= max(max3(diffuse), 1.0f);
            // Light that is given off has no noise. The denoiser would blend small lamps, and smear a pattern that moves.
            if ((s.flags & MATERIAL_RUNS) != 0u) settled = 1.0f;
        }
        break;
    }
    uint image = 0u;
    // Developing a reference picture (push.b) uses only the camera guides.
    if (push.b == 0u && solid) list_add(F, LIST_GLASS, at);
    else if (push.b == 0u) {
        if (mirrors.sum > 0.0f) {
            // Dim images get their ray only now and then.
            float keep = F.steady_light != 0u ? 1.0f : min(mirrors.sum * 50.0f, 1.0f);
            if (F.steady_light != 0u ? mirrors.sum > 0.004f : random(rng) < keep) {
                mirrors.other.image.weight = float3(mirrors.other.image.weight) * (mirrors.sum / (keep * luminance(float3(mirrors.other.image.weight))));
                // The second reflection always has a first one. Store both
                // tags in the first, leaving room for the full pixel index
                // in the second. Write the latter in dispatch order.
                uint j = atomic_add(F.lists[LIST_REST].count, 1u);
                mirrors.first.image.tag |= mirrors.other.image.tag >> 16;
                F.other_panes[j].weight = mirrors.other.image.weight;
                F.other_panes[j].dir = mirrors.other.image.dir;
                F.other_panes[j].pixel = at;
                if (F.pane_hit_mode != 0u) F.other_origins[j] = mirrors.other.image.p;
                // The second image only uses its triangle to aim at lamps.
                if (F.pane_hit_mode == PANE_SEPARATE && F.steady_light == 0u) F.pane_hits[j + uint(F.size.x) * uint(F.size.y)] = mirrors.other.hit;
            }
        }
        if (mirrors.most > 0.0f) {
            F.pane_rays[at].p = mirrors.first.image.p;
            F.pane_rays[at].dir = mirrors.first.image.dir;
            F.pane_weights[at].weight = mirrors.first.image.weight;
            F.pane_weights[at].tag = mirrors.first.image.tag;
            if (F.pane_hit_mode == PANE_SEPARATE) F.pane_hits[at] = mirrors.first.hit;
            else if (F.pane_hit_mode == PANE_IN_SEEN) {
                // Solid glass has its own list and never comes here. For
                // an opaque first hit the triangle and barycentrics agree.
                F.seen[at].distance_or_mirror = mirrors.first.hit.instance;
                F.seen[at].primitive = mirrors.first.hit.primitive;
                F.seen[at].bary = mirrors.first.hit.bary;
            }
            image = HAS_PANE | (mirrors.first.image.tag & PANE_BLURS);
            list_add(F, LIST_PANES, at);
        }
    }
    // The air in front of distant hills has the light of the sky above the horizon.
    if (found && (CAMERA_OMITS & OMIT_LAND) == 0u && F.land_map != NO_TEXTURE) {
        float clear_ = exp(-max(x.t - LAND_CLEAR, 0.0f) * LAND_HAZE);
        base = base * clear_ + sky_radiance(F, normalize(float3(r.dir.x, max(r.dir.y, 0.0f) + 0.03f, r.dir.z))) * (1.0f - clear_);
        through *= clear_;
    }
    if (!found) {
        float3 sky = sky_seen(F, r.dir);
#ifdef GAME_ENVIRONMENT
        sky = game_environment(F, r.dir, sky);
#endif
        base += through * min(sky, float3(brightest(F) * 4.0f));
    }
    if (!found && wet) base += through * water_light(F, r.origin, liquid);
    before = place_before(F, found ? float4(was, 1.0f) : float4(r.dir, 0.0f));
    // The pixel's center, not the jittered ray through it, is where the motion begins.
    float2 now = (float2(px) + 0.5f + F.jitter) / F.size, motion = put ? float2(NO_PAST) : before - now;
    // Round up to a power of two, saturating for sky (negative t). See sum_fog.
    uint far_power = clamp((asuint(x.t) >> 23) + 1u, FOG_FIRST_POWER, FOG_FIRST_POWER + FOG_POWER_MASK);
    F.through[at] = pack_color(through, 0.0f) | image | lift | ((far_power - FOG_FIRST_POWER) << 24);
    if (F.packed_guides == 0u) tex_write(F.specular_distance_out, px, float4(0.0f));
    if (F.denoiser != DENOISER_OWN) {
        // Two in alpha marks a lamp.
        tex_write(F.shine_out, px, float4(lamp, max3(lamp) > 0.0f ? 2.0f : 0.0f));
        // DLSS in paths already reads motion as shine_motion.
        if (max3(lamp) > 0.0f && (F.steady_light != 0u || F.denoiser == DENOISER_METALFX)) tex_write(F.shine_motion_out, px, float4(motion, 0.0f, 0.0f));
    }
    if (push.b == 0u && F.steady_light == 0u) {
        bool due = found && !solid && paths_are_due(F, px, x, motion);
        if (due) {
            list_add(F, LIST_PATHS, at);
        } else {
            // No new path. pick_before need not queue any visibility rays,
            // and reuse_before can take the old path without loading a new one.
            x.diffuse |= PIXEL_HELD << 24;
        }
    }
    write_primary_pixel(F, at, x);
    tex_write(F.base_out, px, float4(base, 1.0f));
    tex_write(F.depth_out, px, float4(depth));
    tex_write(F.motion_out, px, float4(motion, 0.0f, 0.0f));
    // DLSS Super Resolution leaves the alpha channels free. A normal
    // has a half for the hit distance, specular a byte for roughness.
    float probe = push.a != 0u ? 1.0f + 3.0f / 4096.0f : 0.0f;
    tex_write(F.normal_out, px, float4(n, F.packed_guides != 0u ? 0.0f : probe));
    if (F.packed_guides != 0u) {
        // Tell shade_clean how RGBA16F rounds 3/4 of a step above one.
        if (push.a != 0u && all(px == 0u)) tex_write(F.specular_distance_out, px, float4(probe));
    } else {
        // MetalFX leaves blotches on surfaces whose roughness is close to one.
        tex_write(F.roughness_out, px, float4(F.denoiser == DENOISER_METALFX && found ? min(roughness, 0.5f) : roughness));
    }
    if (F.denoiser == DENOISER_METALFX) tex_write(F.settled_out, px, float4(settled));
    tex_write(F.diffuse_out, px, float4(diffuse * through, 1.0f));
    tex_write(F.specular_out, px, float4(specular * through, F.packed_guides != 0u ? roughness : 1.0f));
}

// Where the last frame showed the place that a mirror shows now, relative to where it is now. `q` and `q_before` are the
// place and where it was, or its direction for the sky.
float2 mirrored_motion(FRAME, uint2 px, Pane w, bool sky, float3 q, float3 q_before) {
    uint slot = pixel_index(F, px);
    PaneHit mirror = pane_hit(F, slot, slot);
    Hit m;
    m.instance = mirror.instance;
    m.primitive = mirror.primitive;
    m.bary = mirror.bary;
    m.t = 0.0f;
    float3 p = w.p, to = sky ? q : normalize(q - p), t, b;
    float3 n = normalize(normalize(F.camera_position - p) + to);
    basis(n, t, b);

    // How the normal turns along the surface, from the corners of the triangle.
    Instance i = F.instances[mirror.instance];
    uint3 v = triangle_vertices(F, i, mirror.primitive);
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

// What mirrors the image `w`, for lamps.
Gloss gloss_of(FRAME, uint at, uint slot, Pane w, float rough) {
    PaneHit mirror = pane_hit(F, at, slot);
    Gloss g;
    g.p = w.p;
    float t = length(F.camera_position - g.p);
    g.v = (F.camera_position - g.p) / t;
    // Normals that are spread evenly over a pixel of the full picture, as a bell curve that is as wide.
    float width = t * F.pixel_angle * F.size.y / F.size_out.y;
    float own = sq(max(sq(rough), VARNISH_ALPHA)), all_ = own + sq(bent_within(F, mirror.instance, mirror.primitive, width)) / 6.0f;
    g.alpha = min(sqrt(all_), 0.3f);
    g.rough = own / all_;
    if ((w.tag & PANE_COAT) == 0u) {
        g.n = unpack_direction(F.pixel_colors[at].n);
        return g;
    }
    // Varnish is flat over the bumps of what it covers.
    Instance i = F.instances[mirror.instance];
    uint3 v = triangle_vertices(F, i, mirror.primitive);
    float2 b = mirror.bary;
    g.n = normalize(instance_normal(i, unpack_direction(F.vertices[v.x].normal) * (1.0f - b.x - b.y) + unpack_direction(F.vertices[v.y].normal) * b.x + unpack_direction(F.vertices[v.z].normal) * b.y));
    if (dot(g.n, g.v) < 0.0f) g.n = -g.n;
    return g;
}

// Finds the light of the mirror images in the list `push.a`.
KERNEL_LINE_HOLES(reflect_panes) {
    if (px.x >= F.lists[push.a].count) return;
    bool first = push.a == LIST_PANES;
    uint at;
    Pane w;
    if (first) {
        at = list_get(F, LIST_PANES, px.x);
        w.p = F.pane_rays[at].p;
        w.dir = F.pane_rays[at].dir;
        w.weight = F.pane_weights[at].weight;
        w.tag = F.pane_weights[at].tag;
    } else {
        OtherPane other = F.other_panes[px.x];
        at = other.pixel;
        w.dir = other.dir;
        w.weight = other.weight;
        if (F.pane_hit_mode != 0u) w.p = F.other_origins[px.x];
        else w.p = F.pane_rays[at].p;
        w.tag = F.pane_weights[at].tag << 16;
    }
    uint rng = random_seed(uint2(at, push.a), F.frame, 12u);
    uint slot = first ? at : px.x + uint(F.size.x) * uint(F.size.y);
    float rough = float((w.tag >> 16) & 0xffu) / 255.0f;
    Ray r;
    r.origin = w.p;
    r.dir = unpack_direction(w.dir);
    r.t_min = 0.0f;
    r.t_max = 1e6f;
    float3 dir = r.dir;
    Hit h;
    // Mirrors show leaves and letters with their true outline.
    bool sky = !trace_closest(F, holes, r, MASK_SOLID | MASK_SELF | MASK_HOLES | MASK_SELF_HOLES | MASK_DECAL, h);
    uint2 to = index_pixel(F, at);
    float3 light, lamps = float3(0.0f);
    bool surface = (w.tag & PANE_SURFACE) != 0u, calm = F.steady_light != 0u, aims = surface && !calm && aims_at_lamps(F), blurs = first && calm && (w.tag & PANE_BLURS) != 0u;
    float by_chance = 1.0f;
    if (aims) {
        Gloss g = gloss_of(F, at, slot, w, rough);
        uint met = sky ? NO_LIGHT : F.instances[h.instance].first_light;
        met = met >= UNLISTED ? NO_LIGHT : met + h.primitive;
        // Keep the lamp choice independent of the ray's random stream.
        // Both the choice and its weight use the same surface.
        uint pick = random_seed(uint2(at, push.a), F.frame, 15u);
        Aim aim = pick_aim(F, g, random(pick));
        LampLight l = aim_at_lamp(F, g, aim, met, dir, h.t, rng);
        by_chance = l.by_chance;
        lamps = l.light * float3(w.weight);
        float keep = worth_a_ray(F, luminance(lamps));
        Ray q = r;
        Hit vessel;
        q.dir = l.dir;
        q.t_max = min(l.reach, 1.0f);
        // Lamps behind bottles and glasses are left to the mirror's own ray.
        if (!(max3(lamps) > 0.0f) || random(rng) > keep || (rough < 0.2f && near_vessel(F, r.origin) && trace_solid(F, q, MASK_GLASS, vessel)) ) lamps = float3(0.0f);
        else lamps *= light_left(F, offset_origin(g.p, g.n), l.dir, l.reach);
        lamps = finite_or_zero(tame(F, lamps / keep));
    }
    Hit glass;
    r.t_max = sky ? 1.0f : min(h.t, 1.0f);
    if (surface && rough < 0.2f && near_vessel(F, r.origin) && trace_solid(F, r, MASK_GLASS, glass)) {
        // Bottles and glasses are seen in the table that they stand on.
        r.t_max = 1e6f;
        light = look_along(F, holes, r, glass, MASK_SOLID | MASK_PROXY | MASK_SELF, length(r.origin - F.camera_position), false, rng).light;
        h = glass;
        sky = false;
    } else if (sky) {
        light = (w.tag & PANE_SUN) != 0u ? sky_seen(F, dir) : sky_radiance(F, dir);
    } else {
        Bounce s = sharp_bounce(F, dir, h, max(rough * rough * 0.5f, F.pixel_angle));
        s.glow *= by_chance;
        light = calm ? calm_light(F, s, dir, h.instance >= F.first_mover) : light_in_mirror(F, s, dir, h.t, rng);
        // The ray that aims at lamps has gone through cloth already.
        if (cloth_here(F) == CLOTH_OPEN && !aims) light += seen_through_cloth(F, r, h.t, straight_through(F, h, dir), rng);
    }
    float3 p = float3(w.p) + dir * h.t;
    // What enlarges the picture follows the image where that is most of what a pixel shows.
    if (first && calm && F.denoiser == DENOISER_DLSS) tex_write(F.shine_motion_out, to, float4(mirrored_motion(F, to, w, sky, sky ? dir : p, sky ? dir : place_of_hit_before(F, h, p)), 0.0f, 0.0f));
    if (blurs) {
        PaneHit mirror = pane_hit(F, at, slot);
        // The blur goes by how far away an image is. On a bent mirror more of it is in one pixel, as if it were closer.
        float t = length(F.camera_position - float3(w.p)), away = sky ? 1000.0f : h.t, one = F.pixel_angle / ((t + away) / max(away, 1e-3f) * F.pixel_angle + 2.0f * bent_within(F, mirror.instance, mirror.primitive, t * F.pixel_angle));
        tex_write(F.gloss_new_out, to, float4(finite_or_zero(tame(F, light)), -max(t * one / max(1.0f - one, 1e-4f), 1e-4f)));
        return;
    }
    light = finite_or_zero(tame(F, light * float3(w.weight)));
    bool image = rough < SHINE_ROUGHNESS;
    if (first && F.denoiser == DENOISER_METALFX && (image || aims)) {
        // Lamps are small and bright in a mirror, and stay sharp apart from other light. On a surface that is too rough for a
        // mirror image they are glints on its bumps, which move along with it.
        float2 motion = image ? mirrored_motion(F, to, w, sky, sky ? dir : p, sky ? dir : place_of_hit_before(F, h, p)) : tex_read(F.motion, to).xy;
        float4 lamp = tex_read(F.shine_both, to);
        tex_write(F.shine_both, to, float4(lamp.rgb + (image ? light + lamps : lamps), max(lamp.a, 1.0f)));
        if (lamp.a == 0.0f) tex_write(F.shine_motion_out, to, float4(motion, 0.0f, 0.0f));
        if (image) return;
    } else light += lamps;
    if (first && (w.tag & PANE_SURFACE) != 0u) {
        float reach = sky ? 60000.0f : h.t;
        if (F.packed_guides != 0u) tex_write(F.normal_out, to, float4(tex_read(F.normal, to).xyz, reach));
        else tex_write(F.specular_distance_out, to, float4(reach));
    }
    tex_write(F.base_both, to, tex_read(F.base_both, to) + float4(light, 0.0f));
}

// Pixels with solid glass, which begin with the hit that `see` has found.
KERNEL_LINE_HOLES(look_through_glass) {
    if (px.x >= F.lists[LIST_GLASS].count) return;
    uint at = list_get(F, LIST_GLASS, px.x), rng = random_seed(uint2(at, 0u), F.frame, 13u);
    uint2 to = index_pixel(F, at);
    // Neighbors take the longer way together, since the graphics card runs them side by side.
    uint group = random_seed(uint2(px.x / 32u, 0u), F.frame, 14u);
    Seen s = F.seen[at];
    Hit h;
    h.instance = s.instance;
    h.primitive = s.primitive;
    h.bary = s.bary;
    h.t = asfloat(s.distance_or_mirror);
    GlassView v = look_along(F, holes, camera_ray(F, to), h, MASK_SEEN, 0.0f, random(group) < 0.03f, rng);
    tex_write(F.base_out, to, float4(v.light, 1.0f));
    tex_write(F.diffuse_out, to, float4(v.diffuse, 1.0f));
    // Solid glass has zero roughness in primary.
    tex_write(F.specular_out, to, float4(v.specular, F.packed_guides != 0u ? 0.0f : 1.0f));
}
