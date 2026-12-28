// Finds a path for each pixel, then shares paths over time and between neighbors.

#define PAIRS 2
#define RICH_PATHS 10u

// The cell of lamps for a pixel, which two shaders of a frame have to agree on.
uint pixel_lamp_cell(FRAME, uint at, Pixel x) {
    uint rng = random_seed(index_pixel(F, at), F.frame, 35u);
    return lamp_cell(F, x.p, float3(random2(rng), random(rng)));
}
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

// Each step writes the weight times its value, as long as other steps may still add to the choice.
KERNEL_LINE(find_lamps) {
    if (px.x >= F.lists[LIST_PATHS].count || F.light_count == 0u) return;
    uint at = list_get(F, LIST_PATHS, px.x), rng = random_seed(index_pixel(F, at), F.frame, 31u);
    Pixel x = F.pixels[at];
    Reservoir r = no_path();
    float3 v = normalize(F.camera_position - float3(x.p)), light = float3(0.0f);
    Brdf m = pixel_brdf(F, x, v);
    Leg leg;
    float sum = 0.0f, seen = 1.0f;
    int tries = light_tries(F);
    uint cell = pixel_lamp_cell(F, at, x);
    for (int i = 0; i < tries; i++) {
        LampPick k = pick_lamp(F, cell, (float(i) + random(rng)) / float(tries), random(rng));
        Light l = F.lights[k.light];
        Reservoir c = no_path();
        c.p = light_point(l, random2(rng));
        c.n = pack_lamp_normal(normalize(light_normal(l)), l.flags);
        c.light = pack_light(float3(l.radiance) * lamp_power(F, l.flags));
        // Rays that find lamps by themselves are weighed against the chance that a lamp has everywhere.
        c.light_pdf = k.common / max(l.area, 1e-12f);
        c.flags = PATH_EXISTS | PATH_LIGHT;
        // Until its ray is sent, a path tells here where the cell keeps the lamp.
        c.id = k.slot == NO_HIT ? 0u : k.slot + 1u;
        float3 f = path_light(F, x, v, m, c, leg);
        float w = leg.g > 0.0f ? luminance(f) * k.seen * leg.g * l.area / (k.chance * float(tries)) : 0.0f;
        if (!(w > 0.0f)) continue;
        sum += w;
        if (random(rng) * sum < w) { r = c; light = f; seen = k.seen; }
    }
    if (sum > 0.0f) {
        float keep = worth_a_ray(F, sum);
        if (random(rng) < keep) {
            sum /= keep * seen;
            r.weight = sum;
            r.color = light * (sum / luminance(light));
            list_add(F, LIST_LAMPS, at);
        } else r = no_path();
    }
    F.paths[at] = pack_path(r, random(rng));
}

// Drops the lamps that something is in front of.
KERNEL_LINE(look_at_lamps) {
    if (px.x >= F.lists[LIST_LAMPS].count) return;
    uint at = list_get(F, LIST_LAMPS, px.x);
    Pixel x = F.pixels[at];
    bool arrives = lamp_shows(F, x.p, unpack_direction(x.ng), F.paths[at].p);
    note_lamp(F, pixel_lamp_cell(F, at, x), tag_id(F.paths[at].tag) - 1u, arrives);
    if (arrives && (pixel_flags(x) & MATERIAL_HAIR) != 0u) {
        uint rng = random_seed(index_pixel(F, at), F.frame, 63u);
        arrives = hair_open(F, x, normalize(float3(F.paths[at].p) - float3(x.p)), rng);
    }
    if (!arrives) F.paths[at] = pack_path(no_path(), 0.0f);
}

// Lets a new path compete with the ones that the pixel has, and settles the pixel's choice.
void add_path(FRAME, uint at, Pixel x, float3 v, Brdf m, Reservoir c, float pdf, INOUT(uint) rng) {
    Reservoir r = unpack_path(F.paths[at]);
    Leg leg;
    float total = r.weight;
    float3 color = float3(r.color), chosen = path_light(F, x, v, m, r, leg), f = float3(0.0f);
    if (pdf > 0.0f) f = path_light(F, x, v, m, c, leg);
    float w = pdf > 0.0f ? luminance(f) / pdf : 0.0f;
    if (w > 0.0f) {
        total += w;
        color += f / pdf;
        if (random(rng) * total < w) { r = c; chosen = f; }
    }
    float value = luminance(chosen);
    r.id = max(rng >> 22, 1u);
    r.weight = value > 0.0f ? total / value : 0.0f;
    r.flags = (r.flags & 0xffffu) | (1u << 16);
    r.color = color;
    F.paths[at] = pack_path(r, random(rng));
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
    Pixel x = F.pixels[at];
    float3 v = normalize(F.camera_position - float3(x.p)), ng = unpack_direction(x.ng);
    Brdf m = pixel_brdf(F, x, v);
    bool specular = random(rng) < m.specular_chance;
    float2 u = random2(rng);
    float3 dir = brdf_direction(m, v, float3(u, random(rng)), specular);
    float pdf;
    brdf_eval_layer(m, v, dir, specular, pdf);
    Met w;
    w.p = dir;
    w.instance = w.primitive = w.bary = w.flags = 0u;
    w.rng = rng;
    // Hair mirrors nothing at some angles, and there is no direction then.
    if (pdf > 1e-9f && dot(dir, dir) > 0.5f && (dot(dir, ng) > 0.0f || m.back > 0.0f) && (!m.hair || hair_open(F, x, dir, rng))) {
        float3 origin = offset_origin(x.p, dot(dir, ng) > 0.0f ? ng : -ng);
        Hit h;
        w.flags = specular ? PATH_SPECULAR : 0u;
        if (trace_bounce(F, origin, dir, h)) {
            w.p = origin + dir * h.t;
            w.instance = h.instance;
            w.primitive = h.primitive;
            w.bary = pack_half2(h.bary);
            w.flags |= PATH_EXISTS;
        } else w.flags |= PATH_SKY;
    }
    F.met[at] = w;
}

KERNEL_LINE(find_paths) {
    if (px.x >= F.lists[LIST_PATHS].count) return;
    uint at = list_get(F, LIST_PATHS, px.x);
    Met o = F.met[at];
    uint rng = o.rng;
    Pixel x = F.pixels[at];
    float3 v = normalize(F.camera_position - float3(x.p));
    Brdf m = pixel_brdf(F, x, v);
    float pdf = 0.0f;
    Reservoir c = no_path();
    if ((o.flags & (PATH_EXISTS | PATH_SKY)) != 0u) {
        bool specular = (o.flags & PATH_SPECULAR) != 0u, sky = (o.flags & PATH_SKY) != 0u;
        float rough = pixel_roughness(x);
        float3 dir = sky ? float3(o.p) : float3(o.p) - float3(x.p);
        Hit h;
        h.instance = o.instance;
        h.primitive = o.primitive;
        h.bary = unpack_half2(o.bary);
        h.t = length(dir);
        dir /= max(h.t, 1e-6f);
        brdf_eval_layer(m, v, dir, specular, pdf);
        Arrival a = arrive(F, sky, o.p, dir, h, specular ? max(rough * rough * 0.5f, F.pixel_angle) : 0.3f, specular && rough < 0.3f, rng);
        uint flags = PATH_EXISTS | (a.sky ? PATH_SKY : 0u) | (specular ? PATH_SPECULAR : 0u);
        // The glow of a lamp is weighed against the rays that aim at lamps, and what it gives back is not. A path carries
        // one of them. Where the cache has no entry for what a lamp gives back, that counts as zero.
        float shines = luminance(a.glow) * a.beam, gives = luminance(a.light), own = a.light_pdf <= 0.0f ? 0.0f : gives <= 0.0f ? 1.0f : clamp(shines / (shines + gives), 0.1f, 0.9f);
        if (own > 0.0f && random(rng) < own) {
            // It keeps its strength: its weight already leaves the bright cases to the rays that aim at lamps.
            c = path_of(a.p, a.lamp != 0u ? a.lamp : pack_lamp_normal(a.n, 0u), a.glow / own, a.light_pdf, flags);
            a.open = false;
        } else if (a.open) {
            Pending w;
            w.p = a.p;
            w.n = pack_direction(a.lit);
            w.white = pack_color(a.white, 0.0f);
            w.flags = flags | (a.matte ? 0u : PATH_FIXED) | (dot(a.n, a.lit) < 0.0f ? PENDING_BEHIND : 0u);
            w.sunny = pack_color(a.sunny * 0.25f, 0.0f);
            w.rng = rng;
            F.pending[at] = w;
            list_add(F, LIST_EXPLORE, at);
        } else {
            c = path_of(a.p, pack_direction(a.n), tame(F, a.light) / (1.0f - own), 0.0f, flags | (a.matte ? 0u : PATH_FIXED));
        }
        if (a.open) pdf = -1.0f;
    }
    if (pdf >= 0.0f) add_path(F, at, x, v, m, c, pdf, rng);
}

KERNEL_LINE(explore_paths) {
    if (px.x >= F.lists[LIST_EXPLORE].count) return;
    uint at = list_get(F, LIST_EXPLORE, px.x);
    uint rng = F.pending[at].rng;
    float3 sun, sunless = explore(F, float3(F.pending[at].p), unpack_direction(F.pending[at].n), rng, sun);
    // Read after the rays, which are slower the more a shader holds on to.
    Pending w = F.pending[at];
    Pixel x = F.pixels[at];
    float3 n = unpack_direction(w.n);
    cache_add(F, float3(w.p), n, tame(F, sunless + sun), tame(F, sunless), float3(0.0f), rng);
    float3 light = tame(F, unpack_color(w.white).rgb * sunless + unpack_color(w.sunny).rgb * 4.0f * sun);
    float3 v = normalize(F.camera_position - float3(x.p)), dir = normalize(float3(w.p) - float3(x.p));
    Brdf m = pixel_brdf(F, x, v);
    float pdf;
    brdf_eval_layer(m, v, dir, (w.flags & PATH_SPECULAR) != 0u, pdf);
    Reservoir c = path_of(float3(w.p), (w.flags & PENDING_BEHIND) != 0u ? pack_direction(-n) : w.n, light, 0.0f, w.flags & ~PENDING_BEHIND);
    add_path(F, at, x, v, m, c, pdf, rng);
}

// A path of one pixel, which is `from` there, at another pixel, if nothing is in the way.
float3 path_shift(FRAME, Pixel to, float3 v, Brdf m, Reservoir r, Leg from, bool may, float bend, OUT(float) jacobian) {
    jacobian = 0.0f;
    if (!may) return float3(0.0f);
    Leg leg;
    float3 f = path_light(F, to, v, m, r, leg);
    if (!(luminance(f) > 0.0f) || !may_connect(to, v, r.flags, leg.pdf, leg.g, bend)) return float3(0.0f);
    jacobian = leg.g / from.g;
    return f;
}

// Picks the pixel of the last frame that each one goes on from.
KERNEL(pick_before) {
    uint at = pixel_index(F, px);
    Pixel x = F.pixels[at];
    F.past[at] = PAST_PIXEL;
    if (x.t < 0.0f || F.relight != 0u) return;
    uint rng = random_seed(px, F.frame, 41u);

    // Of a few places around where this surface was, the one that suits it best is the likeliest.
    float2 was = pixel_before(F, px, tex_read(F.motion, px).xy);
    float sum = 0.0f;
    uint from = PAST_PIXEL;
    for (int i = 0; i < 5; i++) {
        float2 p = was + (i == 0 ? float2(0.0f) : (random2(rng) - 0.5f) * (i < 3 ? 3.0f : 24.0f));
        if (any(p < 0.0f) || any(p >= F.size)) continue;
        uint j = pixel_index(F, uint2(p));
        float w = compatibility(x, F.surfaces_before[j]);
        if (i == 0) w *= 16.0f;
        if (w < 0.01f) continue;
        sum += w;
        if (random(rng) * sum < w) from = j;
        if (i == 0 && w > 16.0f * SAME_PLACE * 0.99f) break;
    }
    if (from == PAST_PIXEL || history_lost(F, at, from, x) > ALL_LOST) return;

    // Both ways are known to be open where the pixel shows the same place as before. One pixel in eight looks again, since
    // things move.
    float3 v = normalize(F.camera_position - float3(x.p));
    bool same = length(float3(x.p) - float3(F.surfaces_before[from].p)) < 2.0f * x.t * F.pixel_angle / max(dot(unpack_direction(x.ng), v), 0.1f);
    if (same && random(rng) > 0.125f) from |= PAST_OPEN_HERE | PAST_OPEN_THERE;
    else list_add(F, LIST_LOOK, at);
    F.past[at] = from;
}

// Whether a path could go on from a surface: it exists, may move, leaves on the right side, and nothing is in the way.
bool path_open_from(FRAME, Pixel x, float3 to, uint flags) {
    if ((flags & (PATH_EXISTS | PATH_FIXED)) != PATH_EXISTS) return false;
    float3 dir = to;
    float far_ = 1e6f;
    if ((flags & PATH_SKY) == 0u) {
        dir -= float3(x.p);
        far_ = length(dir);
        dir /= max(far_, 1e-6f);
    }
    if (dot(dir, unpack_direction(x.ng)) <= 0.0f && (pixel_flags(x) & (MATERIAL_PASSES | MATERIAL_HAIR)) == 0u) return false;
    return path_open(F, x, dir, far_);
}

KERNEL_LINE(look_before) {
    if (px.x >= F.lists[LIST_LOOK].count) return;
    uint at = list_get(F, LIST_LOOK, px.x), from = F.past[at], open = 0u;
    if (path_open_from(F, F.pixels[at], F.paths_before[from].p, F.paths_before[from].tag)) open |= PAST_OPEN_HERE;
    // The old place of something that moved may be inside it now. The new path was found open from where it is.
    if ((pixel_flags(F.pixels[at]) & PIXEL_MOVED) != 0u || path_open_from(F, F.surfaces_before[from], F.paths[at].p, F.paths[at].tag)) open |= PAST_OPEN_THERE;
    F.past[at] = from | open;
}

KERNEL(reuse_before) {
    uint at = pixel_index(F, px), past = F.past[at], from = past & PAST_PIXEL;
    Pixel x = F.pixels[at];
    // `push.a` tells that lamps changed a moment ago. A denoiser forgets a pixel that seems to come from outside of the picture.
    if (push.a != 0u) {
        float2 motion = tex_read(F.motion, px).xy, was = pixel_before(F, px, motion);
        bool inside_ = all(was >= 0.0f) && all(was < F.size);
        if (inside_ && history_lost(F, at, pixel_index(F, uint2(was)), x) > MOSTLY_LOST) motion = float2(4.0f);
        tex_write(F.motion_lit_out, px, float4(motion, 0.0f, 0.0f));
    }
    if (from == PAST_PIXEL) {
        F.surfaces[at] = x;
        F.paths_shared[at] = F.paths[at];
        return;
    }
    Reservoir r = unpack_path(F.paths[at]);
    uint rng = random_seed(px, F.frame, 42u);
    Pixel y = F.surfaces_before[from];
    if (path_count(r) == 0u) {
        y.diffuse |= PIXEL_HELD << 24;
        F.surfaces[at] = y;
        F.paths_shared[at] = F.paths_before[from];
        return;
    }
    F.surfaces[at] = x;
    y.diffuse &= ~(PIXEL_HELD << 24);
    Reservoir q = unpack_path(F.paths_before[from]);
    float3 v = normalize(F.camera_position - float3(x.p)), vy = normalize(F.camera_position_before - float3(y.p));
    Brdf m = pixel_brdf(F, x, v), my = pixel_brdf(F, y, vy);
    Leg lx, ly;
    float jxy, jyx;
    float3 xx = path_light(F, x, v, m, r, lx), yy = path_light(F, y, vy, my, q, ly);
    float apart = length(float3(x.p) - float3(y.p)) / (x.t * F.pixel_angle), bend = apart < 3.0f ? BEND_NEAR : BEND_FAR;
    float3 yx = path_shift(F, x, v, m, q, ly, (past & PAST_OPEN_HERE) != 0u && may_connect(y, vy, q.flags, ly.pdf, ly.g, bend), bend, jyx);
    float3 xy = path_shift(F, y, vy, my, r, lx, (past & PAST_OPEN_THERE) != 0u && may_connect(x, v, r.flags, lx.pdf, lx.g, bend), bend, jxy);

    float mx = float(path_count(r)), mq = history_worth(F, from, path_count(q)) * (1.0f - history_lost(F, at, from, x));
    float a = luminance(xx), b = luminance(xy) * jxy, c = luminance(yy), d = luminance(yx) * jyx;
    float share_x = a > 0.0f ? mx * a / (mx * a + mq * b) : 0.0f, share_y = c > 0.0f ? mq * c / (mq * c + mx * d) : 0.0f;

    float3 scale = min(pixel_white(F, x, v) / pixel_white(F, y, vy), float3(WHITER_MOST));
    float3 change = (xx - scale * xy * jxy) * (share_x * r.weight) - (scale * yy - yx * jyx) * (share_y * q.weight);
    float3 color = (mx * float3(r.color) + mq * (scale * float3(q.color) + change)) / (mx + mq);

    float wx = share_x * a * r.weight, wy = share_y * d * q.weight, total = wx + wy;
    Reservoir o = r;
    float value = a;
    if (random(rng) * total < wy) { o = q; value = luminance(yx); }
    o.weight = value > 0.0f ? total / value : 0.0f;
    o.flags = (o.flags & 0xffffu) | (uint(mx + mq + 0.5f) << 16);
    o.color = finite_or_same(color, float3(r.color));
    if (!(o.weight < 1e18f)) o.weight = 0.0f;
    F.paths_shared[at] = pack_path(o, random(rng));
}

// The pixel that shares paths with this one. It names this one in return.
uint partner(FRAME, uint2 px, uint k) {
    uint side = F.pair_side[k];
    uint mix_ = hash1(F.frame * PAIRS + k);
    int2 p = int2(px);
    if ((mix_ & 1u) != 0u) p.x = -p.x;
    if ((mix_ & 2u) != 0u) p.y = -p.y;
    if ((mix_ & 4u) != 0u) p = p.yx;
    int s = int(side);
    int2 q = ((p + int2(int((mix_ >> 8) & 0xfffu), int(mix_ >> 20))) % s + s) % s;
    int e = int(F.pairs[F.pair_first[k] + uint(q.y * s + q.x)]);
    int2 d = int2((e << 16) >> 16, e >> 16);
    if ((mix_ & 4u) != 0u) d = d.yx;
    if ((mix_ & 2u) != 0u) d.y = -d.y;
    if ((mix_ & 1u) != 0u) d.x = -d.x;
    int2 o = int2(px) + d;
    if (o.x < 0 || o.y < 0 || o.x >= int(F.size.x) || o.y >= int(F.size.y)) return NO_HIT;
    return uint(o.y) * uint(F.size.x) + uint(o.x);
}

// The first slot holds the path at its own pixel, the others hold it at each partner.
KERNEL(share_paths) {
    uint at = pixel_index(F, px), slot = at * (PAIRS + 1u);
    Pixel x = F.surfaces[at];
    Reservoir r = unpack_path(F.paths_shared[at]);
    Shift none;
    none.light = 0u;
    none.jacobian = -1.0f;
    Leg leg;
    leg.g = 1.0f;
    bool may = false;
    Shift own = none;
    if (x.t >= 0.0f) {
        float3 v = normalize(F.camera_position - float3(x.p));
        own.light = pack_light(path_light(F, x, v, pixel_brdf(F, x, v), r, leg));
        may = may_connect(x, v, r.flags, leg.pdf, leg.g, BEND_FAR);
    }
    F.shifts[slot] = own;
    for (uint k = 0u; k < PAIRS; k++) {
        Shift s = none;
        uint j = x.t >= 0.0f ? partner(F, px, k) : NO_HIT;
        // Where both have long pasts, one partner every other frame is enough. Both have to come to the same answer.
        bool rest = k > 0u || (j != NO_HIT && ((hash1(min(at, j)) + F.frame) & 1u) != 0u);
        if (rest && j != NO_HIT && min(path_count(r), tag_count(F.paths_shared[j].tag)) >= RICH_PATHS) j = NO_HIT;
        if (j != NO_HIT && j != at) {
            Pixel y = F.surfaces[j];
            if (compatibility(x, y) > 0.05f) {
                float3 vy = normalize(F.camera_position - float3(y.p));
                float jacobian;
                float3 light = path_shift(F, y, vy, pixel_brdf(F, y, vy), r, leg, may, BEND_FAR, jacobian);
                if (jacobian > 0.0f) list_add(F, LIST_SHARE, at * PAIRS + k);
                s.light = pack_light(light);
                s.jacobian = jacobian;
            }
        }
        F.shifts[slot + 1u + k] = s;
    }
}

// Takes back the paths that something is in the way of at the partner.
KERNEL_LINE(look_shared) {
    if (px.x >= F.lists[LIST_SHARE].count) return;
    uint entry = list_get(F, LIST_SHARE, px.x), at = entry / PAIRS, k = entry % PAIRS;
    if (path_open_from(F, F.surfaces[partner(F, index_pixel(F, at), k)], F.paths_shared[at].p, F.paths_shared[at].tag)) return;
    Shift s;
    s.light = 0u;
    s.jacobian = 0.0f;
    F.shifts[at * (PAIRS + 1u) + 1u + k] = s;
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
        Pixel y = F.surfaces[j];
        if (y.t < 0.0f || ((pixel_flags(x) ^ pixel_flags(y)) & kinds) != 0u) continue;
        float3 d = float3(y.p) - float3(x.p);
        // Strands and leaves are no planes, and point anywhere.
        float w = loose ? exp(-length(d) / (0.5f * YOUNG_REACH * wide)) : exp(-abs(dot(d, ng)) / (3.0f * wide)) * pow(saturate(dot(n, unpack_direction(y.n))), 8.0f);
        Path q = F.paths_shared[j];
        w *= min(float(tag_count(q.tag)), YOUNG_PATHS) * (1.0f - count / YOUNG_PATHS);
        if (w < 0.01f) continue;
        sum += w * min(white / pixel_white(F, y, normalize(F.camera_position - float3(y.p))), float3(WHITER_MOST)) * unpack_signed_light(q.color);
        all += w;
    }
    return finite_or_same(sum / all, color);
}

Path merged(FRAME, uint2 px, uint at, Pixel x) {
    uint slot = at * (PAIRS + 1u);
    if (x.t < 0.0f) return F.paths_shared[at];
    uint rng = random_seed(px, F.frame, 51u), js[PAIRS];
    float others = 0.0f;
    for (uint k = 0u; k < PAIRS; k++) {
        js[k] = F.shifts[slot + 1u + k].jacobian >= 0.0f ? partner(F, px, k) : NO_HIT;
        if (js[k] != NO_HIT) others += float(tag_count(F.paths_shared[js[k]].tag));
    }
    Reservoir r = unpack_path(F.paths_shared[at]);
    float3 xx = unpack_light(F.shifts[slot].light), v = normalize(F.camera_position - float3(x.p)), white = pixel_white(F, x, v);
    if (others == 0.0f) {
        if (path_count(r) > 0u && float(path_count(r)) < YOUNG_PATHS) {
            r.color = light_around(F, px, x, white, float3(r.color), float(path_count(r)), rng);
            return pack_path(r, random(rng));
        }
        return F.paths_shared[at];
    }

    float mx = float(path_count(r)), a = luminance(xx), total = 0.0f, keep = 0.0f, value = 0.0f;
    float3 color = float3(r.color) * mx;
    Reservoir o = r;
    for (uint k = 0u; k < PAIRS; k++) {
        if (js[k] == NO_HIT) continue;
        Reservoir q = unpack_path(F.paths_shared[js[k]]);
        Shift to = F.shifts[slot + 1u + k], back = F.shifts[js[k] * (PAIRS + 1u) + 1u + k];
        float3 yy = unpack_light(F.shifts[js[k] * (PAIRS + 1u)].light), yx = unpack_light(back.light), xy = unpack_light(to.light);
        float mq = float(path_count(q)), part = mq / others;
        float b = luminance(xy) * to.jacobian, c = luminance(yy), d = luminance(yx) * back.jacobian;
        // Pairwise weights: this pixel is compared with one partner at a time, as if that one held all the others' paths.
        if (a > 0.0f) keep += part * mx * a / (mx * a + others * b);
        float w = c > 0.0f ? part * others * c / (others * c + mx * d) * d * q.weight : 0.0f;
        total += w;
        if (w > 0.0f && random(rng) * total < w) { o = q; value = luminance(yx); }

        float share_x = a > 0.0f ? mx * a / (mx * a + mq * b) : 0.0f, share_y = c > 0.0f ? mq * c / (mq * c + mx * d) : 0.0f;
        Pixel y = F.surfaces[js[k]];
        float3 scale = min(white / pixel_white(F, y, normalize(F.camera_position - float3(y.p))), float3(WHITER_MOST));
        color += mq * (scale * float3(q.color) + (xx - scale * xy * to.jacobian) * (share_x * r.weight) - (scale * yy - yx * back.jacobian) * (share_y * q.weight));
    }
    float w = keep * a * r.weight;
    total += w;
    if (w > 0.0f && random(rng) * total < w) { o = r; value = a; }
    o.weight = value > 0.0f ? total / value : 0.0f;
    if (!(o.weight < 1e18f)) o.weight = 0.0f;
    o.flags = (o.flags & 0xffffu) | (uint(mx + others) << 16);
    o.color = finite_or_same(color / (mx + others), float3(r.color));
    if (mx + others < YOUNG_PATHS) o.color = light_around(F, px, x, white, float3(o.color), mx + others, rng);
    return pack_path(o, random(rng));
}

KERNEL(merge_paths) {
    uint at = pixel_index(F, px);
    Pixel x = F.surfaces[at];
    Path m = merged(F, px, at, x);
    F.paths[at] = m;
    Tint o;
    o.light = max(unpack_signed_light(m.color), float3(0.0f)) / (unpack_color(x.diffuse).rgb + unpack_color(x.f0).rgb + 0.02f);
    o.n = F.pixels[at].n;
    o.t = F.pixels[at].t;
    F.tints[at] = o;
}

// How many of the pixels around each one hold the same path. Many copies mean that the past is not to be trusted much.
KERNEL(count_copies) {
    uint id = tag_id(F.paths[pixel_index(F, px)].tag), same = 0u;
    int2 size = int2(F.size);
    for (int y = -8; y <= 8; y += 4) {
        for (int x = -8; x <= 8; x += 4) {
            int2 p = int2(px) + int2(x, y);
            if ((x == 0 && y == 0) || p.x < 0 || p.y < 0 || p.x >= size.x || p.y >= size.y) continue;
            if (tag_id(F.paths[pixel_index(F, uint2(p))].tag) == id) same++;
        }
    }
    tex_write(F.copies_out, px, float4(float(same) / 24.0f));
}
