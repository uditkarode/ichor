// Finds a path for each pixel, then shares paths over time and between neighbors.

#define RICH_PATHS 10u

// Whether light from `dir` finds its way to a strand between those around it. Light hair passes more of it on.
bool hair_open(FRAME, Pixel x, float3 dir, INOUT(uint) rng) {
    float3 tint = unpack_color(x.f0).rgb;
    Ray r;
    r.origin = float3(x.p) + dir * hair_depth(tint, random(rng));
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = 0.05f;
    Hit h;
    return random(rng) < luminance(tint) || !trace_solid(F, r, MASK_HOLES | MASK_SELF_HOLES, h);
}

// A fixed triangle gives the same normal and radiance to every
// candidate, until the lamp power changes.
uint2 packed_lamp_path(FRAME, Light l) {
    return uint2(pack_lamp_normal(normalize(light_normal(l)), l.flags), pack_light(float3(l.radiance) * lamp_power(F, l.flags)));
}
KERNEL_LINE(pack_lamp_paths) { F.lamp_paths[px.x] = packed_lamp_path(F, F.lights[px.x]); }

// Thin cloth with a lamp behind it is bright around the lamp, and few of the rays that a surface sends to all sides find that place. So up to this share of
// its matte rays aims there: as often as the lamps of its cell that have such cloth are picked among all.
#define AIMED_MOST 0.5f
// The widest cone that is worth it, as one minus the cosine of its half angle.
#define CONE_WIDEST 0.1f
// Cloth is bright around a lamp for about so many times its distance from there.
#define GLOW_WIDENS 1.5f
// Cloth passes on about this much of the light behind it, which says how often a lamp there is worth a look.
#define CLOTH_PASSES 0.2f

bool is_shaded(FRAME, uint lamp) { return F.changes[0].shaded != 0u && lamp < F.lamps_near && F.lamps_watched[lamp].shaded > SHADED_ENOUGH; }

// A cone of directions, which `open` measures as `CONE_WIDEST` does. It is empty with 0.
struct Cone { float3 to; float open; };
bool in_cone(Cone a, float3 dir) {
    float3 d = dir - a.to;
    // Directions on its rim may be rounded to the outside.
    return dot(d, d) <= 2.002f * a.open;
}
float3 way_in_cone(Cone a, float2 u) {
    float3 t, b;
    basis(a.to, t, b);
    float down = a.open * u.x, r = sqrt(down * (2.0f - down)), phi = TAU * u.y;
    return normalize(a.to * (1.0f - down) + (t * cos(phi) + b * sin(phi)) * r);
}
// Where thin cloth around a lamp is bright, as `p` sees it.
Cone cone_of_shade(FRAME, float3 p, uint lamp) {
    Cone a;
    a.to = float3(0.0f, 0.0f, 1.0f);
    a.open = 0.0f;
    if (!is_shaded(F, lamp)) return a;
    LampSpot s = F.lamp_spots[lamp];
    float3 to = float3(s.at) - p;
    float d2 = max(dot(to, to), 1e-12f), share = sq(s.radius + GLOW_WIDENS * F.lamps_watched[lamp].gap) / d2;
    if (share >= 1.0f) return a;
    float open = share / (1.0f + sqrt(1.0f - share));
    if (open > CONE_WIDEST) return a;
    a.to = to / sqrt(d2);
    a.open = open;
    return a;
}
// Picks one of the cones that a cell of lamps has for `p`, and returns the chances of all of them together.
float pick_cone(FRAME, float3 p, uint cell, INOUT(uint) rng, OUT(Cone) picked) {
    float sum = 0.0f;
    picked.to = float3(0.0f, 0.0f, 1.0f);
    picked.open = 0.0f;
    for (uint i = 0u; i < F.slots_per_cell; i++) {
        uint lamp = lamp_entry(F, cell, i) & LAMP_INDEX;
        if (lamp == LAMP_INDEX) break;
        Cone a = cone_of_shade(F, p, lamp);
        if (a.open <= 0.0f) continue;
        float chance = slot_chance(F, cell, i);
        sum += chance;
        if (random(rng) * sum < chance) picked = a;
    }
    return sum;
}
// The density of directions that `pick_cone` leads to, times what it returns.
float cones_pdf(FRAME, float3 p, uint cell, float3 dir) {
    float sum = 0.0f;
    for (uint i = 0u; i < F.slots_per_cell; i++) {
        uint lamp = lamp_entry(F, cell, i) & LAMP_INDEX;
        if (lamp == LAMP_INDEX) break;
        Cone a = cone_of_shade(F, p, lamp);
        if (a.open > 0.0f && in_cone(a, dir)) sum += slot_chance(F, cell, i) / (TAU * a.open);
    }
    return sum;
}

// As `lamp_shows`, for lamps with thin cloth around them. `veiled` says that there is nothing else in the way.
float3 lamp_past_cloth(FRAME, float3 p, float3 ng, float3 lamp, OUT(bool) veiled) {
    float3 origin = offset_origin(p, dot(lamp - p, ng) > 0.0f ? ng : -ng), dir = lamp - origin, left = float3(1.0f);
    float far_ = length(dir);
    dir /= far_;
    veiled = false;
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = cloth_reach(far_);
    Hit h;
    for (int i = 0; i < LAYERS_MOST; i++) {
        bool met = trace_first(F, r, h), thin = met && is_thin_cloth(F, h);
        if (!met || (h.t > lamp_reach(far_) && !thin)) return left;
        if (!thin) break;
        veiled = true;
        left *= straight_through(F, h, dir);
        r.t_min = behind_layer(h.t);
    }
    veiled = false;
    return float3(0.0f);
}

// Each step writes the weight times its value, as long as other steps may still add to the choice.
KERNEL_LINE(find_lamps) {
    if (px.x >= F.lists[LIST_PATHS].count || F.light_count == 0u) return;
    uint at = list_get(F, LIST_PATHS, px.x), rng = random_seed(index_pixel(F, at), F.frame, 31u), lamp = NO_HIT;
    Pixel x = primary_pixel(F, at);
    Reservoir r = no_path();
    float3 v = normalize(F.camera_position - float3(x.p)), light = float3(0.0f);
    Brdf m = pixel_brdf(F, x, v);
    Leg leg;
    float sum = 0.0f, seen = 1.0f;
    int tries = light_tries(F);
    uint seed = random_seed(index_pixel(F, at), F.frame, 35u);
    uint cell = lamp_cell(F, x.p, float3(random2(seed), random(seed)));
    float rest = lamp_rest(F, cell);
    for (int i = 0; i < tries; i++) {
        LampPick k = pick_lamp(F, cell, rest, (float(i) + random(rng)) / float(tries), random(rng));
        Light l = F.lights[k.light];
        Reservoir c = no_path();
        c.p = light_point(l, random2(rng));
        uint2 packed;
        if (k.light < F.fixed_lights) packed = F.lamp_paths[k.light];
        else packed = packed_lamp_path(F, l);
        c.n = packed.x;
        c.light = packed.y;
        // Rays that find lamps by themselves are weighed against the chance that a lamp has everywhere.
        c.light_pdf = k.common / max(l.area, 1e-12f);
        c.flags = PATH_EXISTS | PATH_LIGHT;
        // Until its ray is sent, a path tells here where the cell keeps the lamp.
        c.id = k.slot == NO_HIT ? 0u : k.slot + 1u;
        float3 f = path_light(F, x, v, m, c, leg);
        float w = leg.g > 0.0f ? luminance(f) * k.seen * leg.g * l.area / (k.chance * float(tries)) : 0.0f;
        if (!(w > 0.0f)) continue;
        sum += w;
        if (random(rng) * sum < w) { r = c; light = f; seen = k.seen; lamp = l.lamp; }
    }
    if (sum > 0.0f) {
        float keep = worth_a_ray(F, sum);
        if (random(rng) < keep) {
            sum /= keep * seen;
            r.weight = sum;
            r.color = light * (sum / luminance(light));
            // Test the chosen lamp while its position, cell and surface
            // are still here. A blocked candidate contributes nothing.
            float3 left;
            bool veiled = false;
            if (cloth_here(F) != 0u && is_shaded(F, lamp)) left = lamp_past_cloth(F, x.p, unpack_direction(x.ng), r.p, veiled);
            else left = lamp_shows(F, x.p, unpack_direction(x.ng), r.p);
            uint chances = random_seed(index_pixel(F, at), F.frame, 63u);
            bool arrives = max3(left) > 0.0f;
            note_lamp(F, cell, r.id - 1u, counts_as_arrived(veiled ? max(left, float3(CLOTH_PASSES)) : left, chances));
            if (arrives && (pixel_flags(x) & MATERIAL_HAIR) != 0u) arrives = hair_open(F, x, normalize(float3(r.p) - float3(x.p)), chances);
            if (!arrives) r = no_path();
            else if (cloth_here(F) == CLOTH_OPEN) {
                r.color *= left;
                r.weight = luminance(r.color);
                F.path_left[at].now = pack_light(left);
            }
        } else r = no_path();
    }
    F.paths_shared[at] = pack_path(r, random(rng));
}

// What thin cloth leaves of the light of a path, where some goes straight through, and one in all other scenes.
float3 left_now(FRAME, uint at) {
    if (cloth_here(F) != CLOTH_OPEN) return float3(1.0f);
    return unpack_light(F.path_left[at].now);
}
float3 left_before(FRAME, uint at) {
    if (cloth_here(F) != CLOTH_OPEN) return float3(1.0f);
    return unpack_light(F.path_left[at].before);
}
float3 left_to(FRAME, uint at, uint k) {
    if (cloth_here(F) != CLOTH_OPEN) return float3(1.0f);
    return unpack_light(F.path_left[at].to[k]);
}
// How many times likelier the ray of a new path was than one of the surface alone: some aim at cloth, and cloth on their way lets them on by chance.
float chance_by_cloth(FRAME, uint at) {
    if (cloth_here(F) == 0u) return 1.0f;
    return asfloat(F.path_left[at].to[1]);
}

// Lets a new path compete with the ones that the pixel has, and settles the pixel's choice. `pdf` is what its direction had.
void add_path(FRAME, uint at, Pixel x, float3 v, Brdf m, Reservoir c, float pdf, INOUT(uint) rng) {
    float3 left = left_to(F, at, 0u);
    pdf *= chance_by_cloth(F, at);
    // Without light sources there is no find_lamps pass. Start empty
    // here, without sending an empty candidate through memory.
    Reservoir r = no_path();
    if (F.light_count != 0u) r = unpack_path(F.paths_shared[at]);
    Leg leg;
    float total = r.weight;
    float3 color = float3(r.color), f = float3(0.0f);
    if (pdf > 0.0f) f = path_light(F, x, v, m, c, leg) * left;
    float w = pdf > 0.0f ? luminance(f) / pdf : 0.0f;
    bool take = false;
    if (w > 0.0f) {
        total += w;
        color += f / pdf;
        take = random(rng) * total < w;
    }
    // The light of the old candidate matters only when it wins.
    float value;
    if (take) { r = c; value = luminance(f); }
    else value = luminance(path_light(F, x, v, m, r, leg) * left_now(F, at));
    if (take && cloth_here(F) == CLOTH_OPEN) F.path_left[at].now = pack_light(left);
    r.id = max(rng >> 22, 1u);
    r.weight = value > 0.0f ? total / value : 0.0f;
    r.flags = (r.flags & 0xffffu) | (1u << 16);
    r.color = color;
    F.paths_shared[at] = pack_path(r, random(rng));
}

Reservoir path_of(float3 p, uint n, float3 light, float light_pdf, uint flags) {
    Reservoir c = no_path();
    c.p = p;
    c.n = n;
    c.light = pack_light(light);
    c.light_pdf = light_pdf;
    c.flags = flags;
    return c;
}

// Sends the rays of new paths.
KERNEL_LINE(send_paths) {
    if (px.x >= F.lists[LIST_PATHS].count) return;
    uint at = list_get(F, LIST_PATHS, px.x), rng = random_seed(index_pixel(F, at), F.frame, 32u);
    Pixel x = primary_pixel(F, at);
    float3 v = normalize(F.camera_position - float3(x.p)), ng = unpack_direction(x.ng);
    Brdf m = pixel_brdf(F, x, v);
    bool specular = random(rng) < m.specular_chance;
    float2 u = random2(rng);
    float3 dir = brdf_direction(m, v, float3(u, random(rng)), specular);
    float pdf, chance = 1.0f;
    if (cloth_here(F) != 0u && F.changes[0].shaded != 0u && !specular && !m.hair) {
        uint cell = lamp_cell(F, x.p, float3(random2(rng), random(rng)));
        Cone to;
        float cones = cell == NO_HIT ? 0.0f : pick_cone(F, x.p, cell, rng, to), aims = min(cones, AIMED_MOST);
        if (random(rng) < aims) dir = way_in_cone(to, u);
        brdf_eval_layer(m, v, dir, specular, pdf);
        if (aims > 0.0f) chance = 1.0f - aims + aims / cones * (1.0f - m.specular_chance) * cones_pdf(F, x.p, cell, dir) / max(pdf, 1e-9f);
    } else brdf_eval_layer(m, v, dir, specular, pdf);
    Met w;
    w.p = dir;
    w.instance = w.primitive = w.bary = w.flags = 0u;
    w.rng = rng;
    // Hair mirrors nothing at some angles, and there is no direction then.
    if (pdf > 1e-9f && dot(dir, dir) > 0.5f && (dot(dir, ng) > 0.0f || m.back > 0.0f) && (!m.hair || hair_open(F, x, dir, rng))) {
        float3 origin = offset_origin(x.p, dot(dir, ng) > 0.0f ? ng : -ng);
        Hit h;
        w.flags = specular ? PATH_SPECULAR : 0u;
        bool met = trace_bounce(F, origin, dir, h);
        if (cloth_here(F) == CLOTH_OPEN) {
            // By chance the ray goes on between the threads of cloth, or ends at them.
            float3 left = float3(1.0f);
            float far_ = 0.0f;
            for (int i = 0; met && i < LAYERS_MOST; i++) {
                float3 straight = straight_through(F, h, dir);
                float goes = max3(straight);
                if (random(rng) >= goes) { chance *= 1.0f - goes; break; }
                chance *= goes;
                left *= straight;
                far_ += behind_layer(h.t);
                met = trace_bounce(F, origin + dir * far_, dir, h);
            }
            h.t += far_;
            w.rng = rng;
            F.path_left[at].to[0] = pack_light(left);
        }
        if (cloth_here(F) != 0u) F.path_left[at].to[1] = asuint(chance);
        if (met) {
            w.p = origin + dir * h.t;
            w.instance = h.instance;
            w.primitive = h.primitive;
            w.bary = pack_half2(h.bary);
            w.flags |= PATH_EXISTS;
        } else w.flags |= PATH_SKY;
    }
    // Both passes walk the same list. Keep the ray results contiguous
    // even when only a few distant pixels need new paths.
    F.met[px.x] = w;
}

KERNEL_LINE(find_paths) {
    if (px.x >= F.lists[LIST_PATHS].count) return;
    uint at = list_get(F, LIST_PATHS, px.x);
    Met o = F.met[px.x];
    uint rng = o.rng;
    Pixel x = primary_pixel(F, at);
    Reservoir c = no_path();
    float3 dir = float3(0.0f);
    bool specular = (o.flags & PATH_SPECULAR) != 0u;
    if ((o.flags & (PATH_EXISTS | PATH_SKY)) != 0u) {
        bool sky = (o.flags & PATH_SKY) != 0u;
        float rough = pixel_roughness(x);
        dir = sky ? float3(o.p) : float3(o.p) - float3(x.p);
        Hit h;
        h.instance = o.instance;
        h.primitive = o.primitive;
        h.bary = unpack_half2(o.bary);
        h.t = length(dir);
        dir /= max(h.t, 1e-6f);
        Arrival a = arrive(F, sky, o.p, dir, h, specular ? max(rough * rough * 0.5f, F.pixel_angle) : 0.3f, specular && rough < 0.3f, rng);
        uint flags = PATH_EXISTS | (a.sky ? PATH_SKY : 0u) | (specular ? PATH_SPECULAR : 0u);
        // The glow of a lamp is weighed against the rays that aim at lamps, and what it gives back is not. A path carries
        // one of them. Where the cache has no entry for what a lamp gives back, that counts as zero.
        float shines = luminance(a.glow) * a.beam, gives = luminance(a.light), own = a.light_pdf <= 0.0f ? 0.0f : gives <= 0.0f ? 1.0f : clamp(shines / (shines + gives), 0.1f, 0.9f);
        if (own > 0.0f && random(rng) < own) {
            // It keeps its strength: its weight already leaves the bright cases to the rays that aim at lamps.
            c = path_of(a.p, a.lamp != 0u ? a.lamp : pack_lamp_normal(a.n, 0u), a.glow / own, a.light_pdf, flags);
        } else if (a.open) {
            Pending w;
            w.p = a.p;
            w.n = pack_direction(a.lit);
            uint kind = flags | (a.matte ? 0u : PATH_FIXED) | (dot(a.n, a.lit) < 0.0f ? PENDING_BEHIND : 0u);
            w.white = pack_color(a.white * 0.5f, 0.0f) | (kind << 24);
            w.pixel = at;
            w.sunny = pack_color(a.sunny * 0.25f, 0.0f) | (a.layer << 24);
            w.rng = rng;
            // Keep only the hits to be explored, together in dispatch order.
            F.pending[atomic_add(F.lists[LIST_EXPLORE].count, 1u)] = w;
            return;
        } else {
            c = path_of(a.p, pack_direction(a.n), tame_sent(F, a.light, a.layer) / (1.0f - own), 0.0f, flags | (a.matte ? 0u : PATH_FIXED));
        }
    }
    // explore_paths evaluates the surface itself for the paths on its list.
    float3 v = normalize(F.camera_position - float3(x.p));
    Brdf m = pixel_brdf(F, x, v);
    float pdf = 0.0f;
    if ((o.flags & (PATH_EXISTS | PATH_SKY)) != 0u) brdf_eval_layer(m, v, dir, specular, pdf);
    if (pdf >= 0.0f) add_path(F, at, x, v, m, c, pdf, rng);
    else if (F.light_count == 0u) F.paths_shared[at] = pack_path(no_path(), 0.0f);
}

KERNEL_LINE(explore_paths) {
    if (px.x >= F.lists[LIST_EXPLORE].count) return;
    uint rng = F.pending[px.x].rng;
    float3 sun, sunless = explore(F, float3(F.pending[px.x].p), unpack_direction(F.pending[px.x].n), true, rng, sun);
    // Read after the rays, which are slower the more a shader holds on to.
    Pending w = F.pending[px.x];
    uint at = w.pixel, flags = w.white >> 24;
    Pixel x = primary_pixel(F, at);
    float3 n = unpack_direction(w.n);
    uint layer = w.sunny >> 24;
    // Cells of cloth take light of any strength.
    if (layer != 0u) cache_add(F, float3(w.p), n, layer, sunless + sun, sunless, float3(0.0f), rng);
    else cache_add(F, float3(w.p), n, layer, tame(F, sunless + sun), tame(F, sunless), float3(0.0f), rng);
    float3 light = tame_sent(F, unpack_color(w.white).rgb * 2.0f * sunless + unpack_color(w.sunny).rgb * 4.0f * sun, layer);
    float3 v = normalize(F.camera_position - float3(x.p)), dir = normalize(float3(w.p) - float3(x.p));
    Brdf m = pixel_brdf(F, x, v);
    float pdf;
    brdf_eval_layer(m, v, dir, (flags & PATH_SPECULAR) != 0u, pdf);
    Reservoir c = path_of(float3(w.p), (flags & PENDING_BEHIND) != 0u ? pack_direction(-n) : w.n, light, 0.0f, flags & ~PENDING_BEHIND);
    add_path(F, at, x, v, m, c, pdf, rng);
}

// Light the path would bring to another pixel. `from_g` converts density at its source.
float3 path_shift(FRAME, Pixel to, float3 v, Brdf m, Reservoir r, float from_g, bool may, float bend, OUT(float) jacobian) {
    jacobian = 0.0f;
    if (!may) return float3(0.0f);
    Leg leg;
    float3 f = path_light(F, to, v, m, r, leg);
    if (!(luminance(f) > 0.0f) || !may_connect(to, v, r.flags, leg.pdf, leg.g, bend)) return float3(0.0f);
    jacobian = leg.g / from_g;
    return f;
}

// Picks the pixel of the last frame that each one goes on from.
KERNEL(pick_before) {
    uint at = pixel_index(F, px);
    Pixel x = primary_pixel(F, at);
    F.path_points[at].history = PAST_PIXEL;
    if (x.t < 0.0f) return;
    uint rng = random_seed(px, F.frame, 41u);

    // Of a few places around where this surface was, the one that suits it best is the likeliest.
    float2 was = pixel_before(F, px, tex_read(F.motion, px).xy);
    float sum = 0.0f;
    uint from = PAST_PIXEL;
    for (int i = 0; i < 5; i++) {
        float2 p = was + (i == 0 ? float2(0.0f) : (random2(rng) - 0.5f) * (i < 3 ? 3.0f : 24.0f));
        if (any(p < 0.0f) || any(p >= F.size)) continue;
        uint j = pixel_index(F, uint2(p));
        float w = compatibility(x, previous_surface(F, j));
        if (i == 0) w *= 16.0f;
        if (w < 0.01f) continue;
        sum += w;
        if (random(rng) * sum < w) from = j;
        if (i == 0 && w > 16.0f * SAME_PLACE * 0.99f) break;
    }
    if (from == PAST_PIXEL || history_lost(F, at, from, x, ALL_LOST) > ALL_LOST) return;
    // A past reservoir with no samples has zero weight in both directions.
    if ((pixel_flags(x) & PIXEL_HELD) != 0u || tag_count(F.paths[from].tag) == 0u) {
        F.path_points[at].history = from;
        return;
    }

    // Both ways are known to be open where the pixel shows the same place as before. One pixel in eight looks again, since
    // things move.
    float3 v = normalize(F.camera_position - float3(x.p));
    bool same = length(float3(x.p) - float3(F.surfaces_before[from].p)) < 2.0f * x.t * F.pixel_angle / max(dot(unpack_direction(x.ng), v), 0.1f);
    if (same && random(rng) > 0.125f && path_changed(F, x, F.paths[from]) == 0.0f) from |= PAST_OPEN_HERE | PAST_OPEN_THERE;
    else list_add(F, LIST_LOOK, at);
    F.path_points[at].history = from;
}

// What is left of the light of a path when it goes on from a surface: none unless it exists, may move, leaves on the right side, and nothing solid is in
// the way.
float3 path_left_from(FRAME, Pixel x, Path p, bool temporal) {
    uint flags = p.tag;
    if ((flags & (PATH_EXISTS | PATH_FIXED)) != PATH_EXISTS) return float3(0.0f);
    float3 dir = p.p;
    float far_ = 1e6f;
    if ((flags & PATH_SKY) == 0u) {
        dir -= float3(x.p);
        far_ = length(dir);
        // Reject a back-facing endpoint before tracing. As in path_light,
        // lamp samples are two-sided unless a beam points the other way.
        // Spatial reuse has already evaluated path_light at the new pixel.
        if (temporal) {
            float c = -dot(unpack_direction(p.n), dir / max(far_, 1e-4f));
            bool lamp = (flags & PATH_LIGHT) != 0u || (flags >> 21) != 0u;
            if ((lamp ? abs(c) : c) <= 1e-4f || (lamp && packed_beam(p.n) != 0u && c <= 0.0f)) return float3(0.0f);
        }
        dir /= max(far_, 1e-6f);
    }
    if (dot(dir, unpack_direction(x.ng)) <= 0.0f && (pixel_flags(x) & (MATERIAL_PASSES | MATERIAL_HAIR)) == 0u) return float3(0.0f);
    return path_left(F, x, dir, far_);
}

// What is found here is used only by path_shift. Both ends must pass
// may_connect, and a black path has no light to bring to the other end.
float3 check_before(FRAME, Pixel x, Pixel y, Path p) {
    if (p.weight == 0.0f || (p.light & 0x7ffffffu) == 0u) return float3(0.0f);
    if ((p.tag & (PATH_SPECULAR | PATH_LIGHT)) == PATH_SPECULAR &&
        min(pixel_roughness(x), pixel_roughness(y)) < MIN_CONNECT_ROUGHNESS) return float3(0.0f);
    return path_left_from(F, x, p, true);
}

KERNEL_LINE(look_before) {
    if (px.x >= F.lists[LIST_LOOK].count) return;
    uint at = list_get(F, LIST_LOOK, px.x), from = F.path_points[at].history, open = 0u;
    Pixel x = primary_pixel(F, at), y = previous_surface(F, from);
    float3 here = check_before(F, x, y, F.paths[from]);
    // The old place of something that moved may be inside it now. The new path was found open from where it is.
    float3 there = (pixel_flags(x) & PIXEL_MOVED) != 0u ? left_now(F, at) : check_before(F, y, x, F.paths_shared[at]);
    if (max3(here) > 0.0f) open |= PAST_OPEN_HERE;
    if (max3(there) > 0.0f) open |= PAST_OPEN_THERE;
    if (cloth_here(F) == CLOTH_OPEN) {
        open |= PAST_LOOKED;
        F.path_left[at].to[0] = pack_light(here);
        F.path_left[at].to[1] = pack_light(there);
    }
    F.path_points[at].history = from | open;
}

KERNEL(reuse_before) {
    uint at = pixel_index(F, px);
    bool valid = F.relight == 0u && F.resized == 0u;
    uint past = valid ? F.path_points[at].history : PAST_PIXEL, from = past & PAST_PIXEL;
    Pixel x = primary_pixel(F, at);
    // Both denoisers check the nearest previous pixel after a lamp
    // change. This is often the very pixel temporal reuse picked.
    bool own = F.denoiser == DENOISER_OWN;
    uint nearest = PAST_PIXEL;
    float2 motion = float2(0.0f);
    if (push.a != 0u || (own && x.t >= 0.0f && F.reset == 0u && F.relight == 0u && lamps_changed(F))) {
        motion = tex_read(F.motion, px).xy;
        float2 was = pixel_before(F, px, motion);
        if (own) was = floor((was - 0.5f) + 0.5f);
        if (all(was >= 0.0f) && all(was < F.size)) nearest = pixel_index(F, uint2(was));
    }
    float lost = 0.0f;
    // After a reset or a resize even the nearest pixel has no
    // previous path, though a moving lamp may still need motion_lit.
    if (valid && nearest != PAST_PIXEL) lost = history_lost(F, at, nearest, x, nearest == from ? 1.0f : MOSTLY_LOST);
    // find_past reads the bit. DLSS and MetalFX reject history through motion.
    if (own) F.path_points[at].history = lost > MOSTLY_LOST ? 1u : 0u;
    if (push.a != 0u) {
        if (lost > MOSTLY_LOST) motion = float2(4.0f);
        tex_write(F.motion_lit_out, px, float4(motion, 0.0f, 0.0f));
    }
    bool held = (pixel_flags(x) & PIXEL_HELD) != 0u;
    if (from == PAST_PIXEL) {
        // With no past to hold, keep this surface and an empty reservoir.
        x.diffuse &= ~(PIXEL_HELD << 24);
        write_path_surface(F, at, x);
        if (x.t >= 0.0f) F.path_points[at].white = pixel_white(F, x, normalize(F.camera_position - float3(x.p)));
        if (held) F.paths_shared[at] = pack_path(no_path(), 0.0f);
        return;
    }
    Pixel y = previous_surface(F, from);
    if (held || tag_count(F.paths_shared[at].tag) == 0u) {
        y.diffuse |= PIXEL_HELD << 24;
        write_path_surface(F, at, y);
        F.path_points[at].white = pixel_white(F, y, normalize(F.camera_position - float3(y.p)));
        F.paths_shared[at] = F.paths[from];
        if (cloth_here(F) == CLOTH_OPEN) F.path_left[at].now = F.path_left[from].before;
        return;
    }
    if (nearest != from) lost = history_lost(F, at, from, x, 1.0f);
    Path here = F.paths_shared[at], there = F.paths[from];
    // A way that cloth has moved across may have been closed when the old path was found. Then the old path goes and the new one counts in full, by the
    // same chance for both so that all light is counted once.
    uint chances = random_seed(px, F.frame, 43u);
    float chance = random(chances);
    if (chance < path_changed(F, x, there)) past &= ~PAST_OPEN_HERE;
    if (chance < path_changed(F, x, here)) past &= ~PAST_OPEN_THERE;
    Reservoir r = unpack_path(here);
    uint rng = random_seed(px, F.frame, 42u);
    write_path_surface(F, at, x);
    y.diffuse &= ~(PIXEL_HELD << 24);
    Reservoir q = unpack_path(there);
    float mx = float(path_count(r)), mq = history_worth(F, from, path_count(q)) * (1.0f - lost);
    float3 v = normalize(F.camera_position - float3(x.p)), vy = normalize(F.camera_position_before - float3(y.p));
    Brdf m = pixel_brdf(F, x, v), my = pixel_brdf(F, y, vy);
    Leg lx, ly;
    float jxy, jyx;
    float3 left_x = left_now(F, at), left_y = left_before(F, from), left_yx = left_y, left_xy = left_x;
    // From the same place the way to a path is the same.
    if ((past & PAST_LOOKED) != 0u) { left_yx = left_to(F, at, 0u); left_xy = left_to(F, at, 1u); }
    float3 xx = path_light(F, x, v, m, r, lx) * left_x, yy = path_light(F, y, vy, my, q, ly) * left_y;
    float apart = length(float3(x.p) - float3(y.p)) / (x.t * F.pixel_angle), bend = apart < 3.0f ? BEND_NEAR : BEND_FAR;
    float3 yx = path_shift(F, x, v, m, q, ly.g, (past & PAST_OPEN_HERE) != 0u && may_connect(y, vy, q.flags, ly.pdf, ly.g, bend), bend, jyx) * left_yx;
    float3 xy = path_shift(F, y, vy, my, r, lx.g, (past & PAST_OPEN_THERE) != 0u && may_connect(x, v, r.flags, lx.pdf, lx.g, bend), bend, jxy) * left_xy;

    float a = luminance(xx), b = luminance(xy) * jxy, c = luminance(yy), d = luminance(yx) * jyx;
    float share_x = a > 0.0f ? mx * a / (mx * a + mq * b) : 0.0f, share_y = c > 0.0f ? mq * c / (mq * c + mx * d) : 0.0f;

    float3 white = pixel_white(F, x, v);
    F.path_points[at].white = white;
    float3 scale = min(white / pixel_white(F, y, vy), float3(WHITER_MOST));
    float3 change = (xx - scale * xy * jxy) * (share_x * r.weight) - (scale * yy - yx * jyx) * (share_y * q.weight);
    float3 color = (mx * float3(r.color) + mq * (scale * float3(q.color) + change)) / (mx + mq);

    float wx = share_x * a * r.weight, wy = share_y * d * q.weight, total = wx + wy;
    bool take = random(rng) * total < wy;
    float value = take ? luminance(yx) : a;
    float weight = value > 0.0f ? total / value : 0.0f;
    if (!(weight < 1e18f)) weight = 0.0f;
    if (take && cloth_here(F) == CLOTH_OPEN) F.path_left[at].now = pack_light(left_yx);
    F.paths_shared[at] = updated_path(take ? there : here, uint(mx + mq + 0.5f), weight, finite_or_same(color, float3(r.color)), random(rng));
}

#define PAIR_TABLES_ON_TOP 128u
// The pixel that shares paths with this one. It names this one in return.
uint partner(FRAME, uint2 px, uint k, OUT(uint) offset) {
    uint mix_ = k == 0u ? F.pair_turn_a : F.pair_turn_b;
    int2 p = int2(px);
    if ((mix_ & 1u) != 0u) p.x = -p.x;
    if ((mix_ & 2u) != 0u) p.y = -p.y;
    if ((mix_ & 4u) != 0u) p = p.yx;
    // Keep both divisors constant. Each table holds two signed offsets
    // per entry, in the same bytes used by shared_partner below.
    // The remainder of a negative number is undefined in Vulkan, so whole
    // tables are added first, which are wider than any picture.
    uint s = k == 0u ? PAIR_SIDE_A : PAIR_SIDE_B;
    uint2 t = uint2(p + int2(int((mix_ >> 8) & 0xfffu), int(mix_ >> 20)) + int(s * PAIR_TABLES_ON_TOP));
    uint2 q = k == 0u ? t % PAIR_SIDE_A : t % PAIR_SIDE_B;
    uint i = (k == 0u ? 0u : PAIR_SIDE_A * PAIR_SIDE_A) + q.y * s + q.x;
    uint e = F.pairs[i >> 1u] >> ((i & 1u) * 16u);
    int2 d = int2(int(e << 24) >> 24, int(e << 16) >> 24);
    if ((mix_ & 4u) != 0u) d = d.yx;
    if ((mix_ & 2u) != 0u) d.y = -d.y;
    if ((mix_ & 1u) != 0u) d.x = -d.x;
    offset = (uint(d.x) & 255u) | ((uint(d.y) & 255u) << 8);
    int2 o = int2(px) + d;
    if (o.x < 0 || o.y < 0 || o.x >= int(F.size.x) || o.y >= int(F.size.y)) return NO_HIT;
    return uint(o.y) * uint(F.size.x) + uint(o.x);
}

// Both visibility and merging use the partners chosen in share_paths. A zero
// displacement means no partner. The bounds check was done before storing it.
uint shared_partner(FRAME, uint at, uint offsets, uint k) {
    uint d = (offsets >> (16u * k)) & 0xffffu;
    if (d == 0u) return NO_HIT;
    int dx = int(d << 24) >> 24, dy = int(d << 16) >> 24;
    return uint(int(at) + dy * int(F.size.x) + dx);
}

KERNEL(share_paths) {
    uint at = pixel_index(F, px), offsets = 0u;
    Pixel x = path_surface(F, at);
    if (x.t < 0.0f) return;
    // Both partners make the same decision. Do it before evaluating the path:
    // pixels with long histories often have no partners at all.
    bool rich = tag_count(F.paths_shared[at].tag) >= RICH_PATHS;
    for (uint k = 0u; k < PAIRS; k++) {
        uint offset;
        uint j = partner(F, px, k, offset);
        if (j == NO_HIT || j == at) continue;
        bool rest = k > 0u || ((hash1(min(at, j)) + F.frame) & 1u) != 0u;
        if (rich && rest && tag_count(F.paths_shared[j].tag) >= RICH_PATHS) continue;
        if (compatibility(x, path_surface(F, j)) > 0.05f) offsets |= offset << (16u * k);
    }
    F.shifts[at].offsets = offsets;
    if (offsets == 0u) return;
    Reservoir r = unpack_path(F.paths_shared[at]);
    // A source with zero weight cannot affect either pair's light.
    // Keep its count, color and offsets for the mean in merged.
    uint own = 0u;
    float geometry = 0.0f;
    if (r.weight != 0.0f && (r.flags & PATH_EXISTS) != 0u && (r.light & 0x7ffffffu) != 0u) {
        float3 v = normalize(F.camera_position - float3(x.p));
        Leg leg;
        own = pack_light(path_light(F, x, v, pixel_brdf(F, x, v), r, leg) * left_now(F, at));
        if ((own & 0x7ffffffu) != 0u && may_connect(x, v, r.flags, leg.pdf, leg.g, BEND_FAR)) geometry = leg.g;
    }
    F.shifts[at].light = own;
    for (uint k = 0u; k < PAIRS; k++) {
        uint j = shared_partner(F, at, offsets, k);
        if (j == NO_HIT) continue;
        Shift s;
        s.light = 0u;
        s.jacobian = 0.0f;
        if (geometry > 0.0f) {
            Pixel y = path_surface(F, j);
            float3 vy = normalize(F.camera_position - float3(y.p));
            float jacobian;
            s.light = pack_light(path_shift(F, y, vy, pixel_brdf(F, y, vy), r, geometry, true, BEND_FAR, jacobian));
            s.jacobian = jacobian;
            if (jacobian > 0.0f && (s.light & 0x7ffffffu) != 0u) list_add(F, LIST_SHARE, at * PAIRS + k);
        }
        F.shifts[at].to[k] = s;
    }
}

// Takes back the paths that something is in the way of at the partner, and what cloth takes of the others.
KERNEL_LINE(look_shared) {
    if (px.x >= F.lists[LIST_SHARE].count) return;
    uint entry = list_get(F, LIST_SHARE, px.x), at = entry / PAIRS, k = entry % PAIRS;
    float3 left = path_left_from(F, path_surface(F, shared_partner(F, at, F.shifts[at].offsets, k)), F.paths_shared[at], false);
    if (max3(left) > 0.0f) {
        if (cloth_here(F) == CLOTH_OPEN) {
            F.path_left[at].to[k] = pack_light(left);
            F.shifts[at].to[k].light = pack_light(unpack_light(F.shifts[at].to[k].light) * left);
        }
        return;
    }
    Shift s;
    s.light = 0u;
    s.jacobian = 0.0f;
    F.shifts[at].to[k] = s;
}

// A pixel that has come into view a moment ago has few paths, and partners that suit it are rare beside an outline. Up to
// this many, the light of more places around it is counted in, which costs no rays.
#define YOUNG_PATHS 8.0f
#define YOUNG_PLACES 12
#define YOUNG_REACH 10.0f
float3 light_around(FRAME, uint2 px, Pixel x, float3 white, float3 color, float count, INOUT(uint) rng) {
    float3 sum = color * count, n = unpack_direction(x.n), ng = unpack_direction(x.ng);
    float all = count, turn = TAU * random(rng), wide = x.t * F.pixel_angle;
    uint kinds = (MATERIAL_PASSES | MATERIAL_SKIN | MATERIAL_HAIR);
    bool loose = (pixel_flags(x) & (MATERIAL_HAIR | MATERIAL_FOLIAGE)) != 0u;
    for (int i = 0; i < YOUNG_PLACES; i++) {
        float angle = turn + 2.4f * float(i), r = 1.0f + YOUNG_REACH * sqrt((float(i) + random(rng)) / float(YOUNG_PLACES));
        int2 p = int2(floor(float2(px) + 0.5f + r * float2(cos(angle), sin(angle))));
        if (any(p < int2(0)) || any(p >= int2(F.size))) continue;
        uint j = pixel_index(F, uint2(p));
        Pixel y = path_surface(F, j);
        if (y.t < 0.0f || ((pixel_flags(x) ^ pixel_flags(y)) & kinds) != 0u) continue;
        float3 d = float3(y.p) - float3(x.p);
        // Strands and leaves are no planes, and point anywhere.
        float w = loose ? exp(-length(d) / (0.5f * YOUNG_REACH * wide)) : exp(-abs(dot(d, ng)) / (3.0f * wide)) * pow(saturate(dot(n, unpack_direction(y.n))), 8.0f);
        Path q = F.paths_shared[j];
        w *= min(float(tag_count(q.tag)), YOUNG_PATHS) * (1.0f - count / YOUNG_PATHS);
        if (w < 0.01f) continue;
        sum += w * min(white / float3(F.path_points[j].white), float3(WHITER_MOST)) * unpack_signed_light(q.color);
        all += w;
    }
    return finite_or_same(sum / all, color);
}

// `whose` is the partner whose path the pixel takes, or PAIRS for its own.
Path merged(FRAME, uint2 px, uint at, Pixel x, OUT(uint) whose) {
    Path r = F.paths_shared[at];
    whose = PAIRS;
    if (x.t < 0.0f) return r;
    uint offsets = F.shifts[at].offsets;
    if (offsets == 0u && tag_count(r.tag) >= uint(YOUNG_PATHS)) return r;
    uint rng = random_seed(px, F.frame, 51u), js[PAIRS];
    float others = 0.0f;
    for (uint k = 0u; k < PAIRS; k++) {
        js[k] = shared_partner(F, at, offsets, k);
        if (js[k] != NO_HIT) others += float(tag_count(F.paths_shared[js[k]].tag));
    }
    uint count = tag_count(r.tag);
    float3 original = unpack_signed_light(r.color);
    float3 white = F.path_points[at].white;
    if (others == 0.0f) {
        if (count > 0u && float(count) < YOUNG_PATHS) {
            float3 color = light_around(F, px, x, white, original, float(count), rng);
            r.color = pack_signed_light(color, random(rng));
        }
        return r;
    }

    float3 xx = unpack_light(F.shifts[at].light);
    float mx = float(count), a = luminance(xx), total = 0.0f, keep = 0.0f, value = 0.0f;
    float3 color = original * mx;
    Path o = r;
    for (uint k = 0u; k < PAIRS; k++) {
        if (js[k] == NO_HIT) continue;
        Path q = F.paths_shared[js[k]];
        Shift to = F.shifts[at].to[k], back = F.shifts[js[k]].to[k];
        float3 yy = unpack_light(F.shifts[js[k]].light), yx = unpack_light(back.light), xy = unpack_light(to.light);
        float mq = float(tag_count(q.tag)), part = mq / others;
        float b = luminance(xy) * to.jacobian, c = luminance(yy), d = luminance(yx) * back.jacobian;
        // Pairwise weights: this pixel is compared with one partner at a time, as if that one held all the others' paths.
        if (a > 0.0f) keep += part * mx * a / (mx * a + others * b);
        float w = c > 0.0f ? part * others * c / (others * c + mx * d) * d * q.weight : 0.0f;
        total += w;
        if (w > 0.0f && random(rng) * total < w) { o = q; value = luminance(yx); whose = k; }

        float share_x = a > 0.0f ? mx * a / (mx * a + mq * b) : 0.0f, share_y = c > 0.0f ? mq * c / (mq * c + mx * d) : 0.0f;
        float3 scale = min(white / float3(F.path_points[js[k]].white), float3(WHITER_MOST));
        color += mq * (scale * unpack_signed_light(q.color) + (xx - scale * xy * to.jacobian) * (share_x * r.weight) - (scale * yy - yx * back.jacobian) * (share_y * q.weight));
    }
    float w = keep * a * r.weight;
    total += w;
    if (w > 0.0f && random(rng) * total < w) { o = r; value = a; whose = PAIRS; }
    float weight = value > 0.0f ? total / value : 0.0f;
    if (!(weight < 1e18f)) weight = 0.0f;
    color = finite_or_same(color / (mx + others), original);
    if (mx + others < YOUNG_PATHS) color = light_around(F, px, x, white, color, mx + others, rng);
    return updated_path(o, uint(mx + others), weight, color, random(rng));
}

KERNEL(merge_paths) {
    uint at = pixel_index(F, px);
    Pixel x = path_surface(F, at);
    uint whose;
    Path m = merged(F, px, at, x, whose);
    F.paths[at] = m;
    if (cloth_here(F) == CLOTH_OPEN) {
        if (whose == PAIRS) F.path_left[at].before = F.path_left[at].now;
        else F.path_left[at].before = F.path_left[shared_partner(F, at, F.shifts[at].offsets, whose)].to[whose];
    }
    F.path_ids[at] = tag_id(m.tag);
    // paths_without_specks and paths_on_hair can share these colors.
    if (F.denoiser == DENOISER_OWN) return;
    Tint o;
    o.light = max(unpack_signed_light(m.color), float3(0.0f)) / (unpack_color(x.diffuse).rgb + unpack_color(x.f0).rgb + 0.02f);
    o.n = F.pixel_colors[at].n;
    o.t = F.points[at].t;
    F.tints[at] = o;
}

// How many of the pixels around each one hold the same path. Many copies mean that the past is not to be trusted much.
float copies_byte(FRAME, uint2 px) {
    uint2 size = uint2(F.size);
    uint at = pixel_index(F, px), id = F.path_ids[at], same = 0u;
    if (all(px >= 8u) && all(px + 8u < size)) {
        // Away from the border every row has exactly five pixels.
        uint row = at - 8u * size.x;
        for (uint i = 0u; i < 5u; i++, row += 4u * size.x) {
            same += F.path_ids[row - 8u] == id ? 1u : 0u;
            same += F.path_ids[row - 4u] == id ? 1u : 0u;
            same += F.path_ids[row] == id ? 1u : 0u;
            same += F.path_ids[row + 4u] == id ? 1u : 0u;
            same += F.path_ids[row + 8u] == id ? 1u : 0u;
        }
    } else {
        uint2 start = uint2(px.x < 8u ? px.x & 3u : px.x - 8u, px.y < 8u ? px.y & 3u : px.y - 8u);
        uint2 end = min(px + 9u, size);
        for (uint y = start.y; y < end.y; y += 4u) {
            for (uint x = start.x; x < end.x; x += 4u) same += F.path_ids[y * size.x + x] == id ? 1u : 0u;
        }
    }
    // Drop the center, which always matched. Quantize as an R8 byte,
    // rounding ties to even. A half can hold any byte exactly.
    uint eighths = (same - 1u) * 85u; // 255 / 24 = 85 / 8
    return float((eighths + 3u + ((eighths >> 3u) & 1u)) >> 3u);
}
