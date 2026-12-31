// Light along rays between surfaces.

// A surface that light bounces off. `white` is what it gives back of the light on it, both layers taken as matte, `diffuse`
// the lower layer's part of that, and `through` what it passes on of the light on its other side.
struct Bounce {
    float3 p;
    float3 ng, n;
    float3 white, diffuse, f0, through;
    float roughness;
    // Whether the lower layer is a matte one, and not a plain one.
    bool matte;
    // What it gives off by itself, which only `sharp_bounce` fills in.
    float3 glow;
    uint light;
    // Which cells of the light cache are its own, as `cell_place` has it.
    uint layer;
};

// Splits the light that a surface gives back between its layers.
void set_layers(INOUT(Bounce) b, float3 diffuse, float3 f0, float roughness) {
    float3 mirrored = specular_mean(f0, roughness);
    b.f0 = f0;
    b.roughness = roughness;
    b.diffuse = diffuse * (1.0f - mirrored);
    b.white = min(b.diffuse + mirrored, float3(0.95f));
}

// Leaves and thin cloth give back light from both sides.
bool is_thin(Bounce s) { return max3(s.through) > 0.0f; }
// Turns a surface to its other side: `ng` and `n` are on the side whose light is asked for from then on.
void turn_over(INOUT(Bounce) s) {
    s.ng = -s.ng;
    s.n = -s.n;
    s.white = s.diffuse = s.through;
    s.f0 = float3(0.0f);
    s.matte = false;
    s.layer = layer_behind(s.layer);
}
// Picks one of the sides, which counts twice, and says whether it is the other one.
bool turns_over(INOUT(Bounce) s, INOUT(uint) rng) {
    if (!is_thin(s)) return false;
    bool turns = random(rng) < 0.5f;
    if (turns) turn_over(s);
    s.white *= 2.0f;
    s.diffuse *= 2.0f;
    s.f0 *= 2.0f;
    return turns;
}
void pick_side(INOUT(Bounce) s, INOUT(uint) rng) { turns_over(s, rng); }

// From the short form of the triangle, with a single read.
Bounce rough_bounce(FRAME, float3 p, float3 dir, Hit h) {
    uint at = F.first_facet[h.instance] + h.primitive;
    Bounce b;
    b.p = p;
    Facet f;
    if (h.instance >= F.first_sheet) {
        f = F.facets[at];
        b.ng = hit_normal(F, h);
    } else {
        RigidFacet r = F.rigid_facets[at];
        f = r.colors;
        b.ng = unpack_direction(r.normal);
        if (h.instance >= F.first_mover) b.ng = normalize(instance_normal(F.instances[h.instance], b.ng));
    }
    float4 f0 = unpack_color(f.f0);
    bool back = dot(b.ng, dir) > 0.0f;
    if (back) b.ng = -b.ng;
    b.n = b.ng;
    float4 diffuse = unpack_color(f.diffuse);
    uint flags = f.diffuse >> 24;
    bool thin = (flags & MATERIAL_CLOTH) != 0u;
    set_layers(b, diffuse.rgb, thin ? float3(0.0f) : f0.rgb, f0.a);
    b.through = light_through(b.diffuse, thin ? f0.rgb : float3(0.0f), flags);
    b.layer = thin ? cloth_layer(h.instance, back) : 0u;
    b.matte = (flags & PIXEL_MATTE) != 0u;
    b.glow = float3(0.0f);
    // Only emitters need their instance's first light.
    b.light = NO_LIGHT;
    if ((flags & FACET_LAMP) != 0u) b.light = F.instances[h.instance].first_light + h.primitive;
    return b;
}

// Layers of thin cloth that are closer to each other than this give almost all light that leaves one of them to the next.
#define LAYERS_TOGETHER 0.03f
// How alike such layers look, as the cosine between them.
#define LAYERS_ALONG 0.5f

// Several layers together are as one, with all light that goes to and fro between them: Kubelka 1954, "New Contributions to the Optics of Intensely
// Light-Scattering Materials. Part II". `behind` is what they give back of light from the other side.
struct Layers { float3 back, through, behind; };
// How much something counts as such a layer that is so far away from the last one. What it does not, rays between the two bring.
float layer_touches(float gap) { return 1.0f - smoothstep(0.3f, 1.0f, gap * (1.0f / LAYERS_TOGETHER)); }
Layers no_layers() {
    Layers a;
    a.back = a.behind = float3(0.0f);
    a.through = float3(1.0f);
    return a;
}
// Adds the one that light meets next, where `open` of it goes straight on.
void add_layer(INOUT(Layers) a, Bounce s, float3 open) {
    // A mirror sends the light on in one direction only.
    float3 back = mix(s.diffuse, s.white, smoothstep(0.1f, 0.4f, s.roughness)), through = min(s.through + open, 1.0f - back), again = 1.0f / max(1.0f - a.behind * back, float3(0.05f));
    a.back += a.through * a.through * back * again;
    a.behind = back + through * through * a.behind * again;
    a.through *= through * again;
}

// What arrives of the light of a lamp at the far side of thin cloth, which gives back the share `back` of it. Where the next layers on the way lie close to
// this one, what they spread arrives too. This is for lamps that are apart: rays that bounce bring it for the others.
float3 lamp_left_behind(FRAME, float3 origin, float3 dir, float far_, uint lamp, float3 back) {
    Layers a = no_layers();
    a.behind = back;
    float solid_to = lamp_reach(far_), last = 0.0f;
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = cloth_reach(far_);
    Hit h;
    for (int i = 0; i < LAYERS_MOST && max3(a.through) > LAYERS_LEAST; i++) {
        bool found = trace_first(F, r, h), thin = found && is_thin_cloth(F, h);
        if (found && is_lamp(F, h, lamp)) return a.through / max(1.0f - a.behind * rough_bounce(F, origin + dir * h.t, dir, h).white * layer_touches(h.t - last), float3(0.05f));
        if (!found || (h.t > solid_to && !thin)) return a.through;
        if (!thin) break;
        float3 open = straight_through(F, h, dir);
        if (h.t - last < LAYERS_TOGETHER) {
            add_layer(a, rough_bounce(F, origin + dir * h.t, dir, h), open);
            last = h.t;
        } else {
            a.through *= open;
            last = -1.0f;
        }
        r.t_min = behind_layer(h.t);
    }
    return float3(0.0f);
}
// With all of its textures, for reflections.
Bounce sharp_bounce(FRAME, float3 dir, Hit h, float cone) {
    Footprint fp;
    fp.width = max(cone * h.t, 1e-4f);
    fp.dx = fp.dy = float3(0.0f);
    Surface s = load_surface(F, h, dir, fp);
    age(F, s, false);
    Bounce b;
    b.p = s.p;
    b.ng = s.ng;
    b.n = s.n;
    // The color of cloth holds all that it gives back.
    if (is_cloth(s.fabric)) s.f0 = float3(0.0f);
    under_varnish(s.f0, s.roughness, s.coat, s.coat_roughness);
    set_layers(b, s.diffuse, s.f0, s.roughness);
    b.through = light_through(b.diffuse, s.through, s.flags);
    b.matte = (s.flags & SURFACE_MATTE) != 0u && !is_cloth(s.fabric);
    b.glow = s.emissive;
    b.light = s.light;
    b.layer = (s.flags & MATERIAL_CLOTH) != 0u ? cloth_layer(h.instance, (s.flags & SURFACE_BACK) != 0u) : 0u;
    return b;
}

// What a ray between surfaces meets. By chance it goes on between the threads of thin cloth, so what does not counts for `counts` as much.
bool trace_between(FRAME, float3 origin, float3 dir, INOUT(uint) rng, OUT(Hit) h, OUT(float) counts) {
    counts = 1.0f;
    bool met = trace_bounce(F, origin, dir, h);
    if (cloth_here(F) != CLOTH_OPEN) return met;
    float gone = 0.0f;
    for (int i = 0; met && i < LAYERS_MOST; i++) {
        float goes = max3(straight_through(F, h, dir));
        if (random(rng) >= goes) { counts = 1.0f / (1.0f - goes); break; }
        gone += behind_layer(h.t);
        met = trace_bounce(F, origin + dir * gone, dir, h);
    }
    h.t += gone;
    return met;
}

// Sunlight on a white surface over pi, without what is in the way.
float3 sun_on(FRAME, float3 p, float3 n) { return sun_at(F, p) * (saturate(dot(n, F.sun_direction)) * INV_PI); }

float3 sun_sample(FRAME, float2 u) {
    float3 t, b;
    basis(F.sun_direction, t, b);
    return to_world(sample_cone(u, cos(SUN_RADIUS)), t, b, F.sun_direction);
}

float3 sun_from(FRAME, uint2 px) { return sun_sample(F, steady2(px, F.frame, 61u)); }

// A way to the sun. For games it is the same in each frame.
float3 sun_way(FRAME, INOUT(uint) rng) { return F.steady_light != 0u ? F.sun_direction : sun_sample(F, random2(rng)); }

// Whether the picture could show light. Moonlight in a street with lamps is too dim for that, and so is the sun behind thick
// clouds.
bool shows(FRAME, float3 light) { return max3(light) * F.state[0].exposure > 2e-4f; }

float3 sun_shadowed(FRAME, float3 p, float3 n, float3 ng, INOUT(uint) rng) {
    if (dot(ng, F.sun_direction) <= 0.0f) return float3(0.0f);
    float3 light = sun_on(F, p, n);
    return shows(F, light) ? light * light_left(F, offset_origin(p, ng), sun_sample(F, random2(rng)), 1e6f) : float3(0.0f);
}

// The chance to look whether light arrives, by how bright it would be in the picture. By day that spares most rays to lamps.
float worth_a_ray(FRAME, float light) { return clamp(light * F.state[0].exposure * 50.0f, 0.05f, 1.0f); }

// Whether the last frame was exposed for far brighter light, as the very first one is, which can only guess. What it stored says little then: nearly all rays
// to lamps were spared, for which a few counted many times, and the sums rounded dim light to nothing or to far too much.
#define DIMMED 64.0f
bool light_was_dimmed(FRAME) { return F.state[0].exposure > DIMMED * F.state[0].exposure_before; }

// What is left at a surface of the light from a point on a lamp that was just picked for it.
float3 lamp_shows(FRAME, float3 p, float3 ng, float3 lamp) {
    float3 origin = offset_origin(p, dot(lamp - p, ng) > 0.0f ? ng : -ng), d = lamp - origin;
    float far_ = length(d);
    return lamp_left(F, origin, d / far_, far_, NO_HIT);
}

// Cloth may lie right on a lamp. Then nearly all of its light comes from the few points of the lamp that are closest, which are seldom picked, while a ray
// to any side meets them. So whoever sends such a ray from a surface gets from it the light of what is as close as this, and leaves that out of the picks.
#define LAMP_TOUCHES 0.05f
bool lamp_touches(FRAME, uint lamp, float far_) { return far_ < LAMP_TOUCHES && lamp < F.lamps_near && far_ < 0.5f * F.lamp_spots[lamp].radius; }
float3 lamp_touched(FRAME, Bounce met, float3 dir, float t) {
    if (met.light == NO_LIGHT || t >= LAMP_TOUCHES) return float3(0.0f);
    Light l = F.lights[met.light];
    if (is_apart(F, l.lamp) || !lamp_touches(F, l.lamp, t)) return float3(0.0f);
    return float3(l.radiance) * lamp_power(F, l.flags) * beam_towards(l.flags, light_normal(l), -dir);
}

// Light of the lamps that are not apart on a white surface over pi, from one shadow ray to the best of a few of them. It is as they send it, and `left` is
// the share of it that arrives. `rays` says that `lamp_touched` tells of those which touch it.
float3 fixed_lamps_sent(FRAME, float3 p, float3 n, float3 ng, int tries, bool rays, INOUT(uint) rng, OUT(float3) left) {
    left = float3(0.0f);
    if (F.light_count == 0u) return float3(0.0f);
    float total = 0.0f, best = 0.0f;
    float3 light = float3(0.0f), lamp = p;
    uint cell = lamp_cell(F, p, float3(random2(rng), random(rng))), slot = NO_HIT;
    for (int i = 0; i < tries; i++) {
        LampPick x = pick_fixed_lamp(F, cell, (float(i) + random(rng)) / float(tries), random(rng));
        Light l = F.lights[x.light];
        if (is_apart(F, l.lamp)) continue;
        LightSample s = light_from(F, l, light_point(l, random2(rng)) - p, x.chance);
        if (rays && lamp_touches(F, l.lamp, s.distance)) continue;
        float3 e = s.radiance * (saturate(dot(n, s.dir)) * INV_PI);
        float target_ = luminance(e) * x.seen;
        if (s.pdf <= 0.0f || target_ <= 0.0f) continue;
        float w = target_ / s.pdf;
        total += w;
        if (random(rng) * total < w) { best = target_; light = e; lamp = p + s.dir * s.distance; slot = x.slot; }
    }
    float keep = worth_a_ray(F, total / float(tries) * 0.5f);
    if (best <= 0.0f || random(rng) > keep) return float3(0.0f);
    left = lamp_shows(F, p, ng, lamp);
    note_lamp(F, cell, slot, counts_as_arrived(left, rng));
    return light * (total / (best * float(tries) * keep));
}
float3 fixed_lamps_on(FRAME, float3 p, float3 n, float3 ng, int tries, bool rays, INOUT(uint) rng) {
    float3 left, light = fixed_lamps_sent(F, p, n, ng, tries, rays, rng, left);
    return light * left;
}

// The same for the lamps that are apart. There are few, so each one is looked at.
// With `past_cloth` only what has gone straight on through thin cloth counts, whose way beyond that no spot knows.
float3 apart_lamps_sent(FRAME, float3 p, float3 n, float3 ng, bool past_cloth, INOUT(uint) rng, OUT(float3) left) {
    left = float3(0.0f);
    if (!lamps_apart(F) || (past_cloth && cloth_here(F) != CLOTH_OPEN)) return float3(0.0f);
    float total = 0.0f, best = 0.0f;
    uint lamp = 0u;
    for (uint i = 0u; i < APART_MOST; i++) {
        uint x = F.changes[0].apart_of[i];
        if (x == 0u) continue;
        LampSpot l = F.lamp_spots[x - 1u];
        LampWatch w = F.lamps_watched[x - 1u];
        float target_ = lamp_around(l.at, w.way, w.strength, l.radius, F.lamps[x - 1u].flags, p, n);
        total += target_;
        if (random(rng) * total < target_) { best = target_; lamp = x - 1u; }
    }
    float keep = worth_a_ray(F, total * 0.5f);
    if (best <= 0.0f || random(rng) > keep) return float3(0.0f);
    Light l = F.lights[part_of_lamp(F, F.lamps[lamp], random(rng))];
    LightSample s = light_from(F, l, light_point(l, random2(rng)) - p, l.share);
    float3 light = s.radiance * (saturate(dot(n, s.dir)) * INV_PI);
    if (s.pdf <= 0.0f || max3(light) <= 0.0f) return float3(0.0f);
    left = lamp_shows(F, p, ng, p + s.dir * s.distance);
    if (past_cloth && all(left >= 1.0f)) left = float3(0.0f);
    return light * (total / (best * s.pdf * keep));
}
float3 apart_lamps_on(FRAME, float3 p, float3 n, float3 ng, bool past_cloth, INOUT(uint) rng) {
    float3 left, light = apart_lamps_sent(F, p, n, ng, past_cloth, rng, left);
    return light * left;
}
// The light of all lamps.
float3 lamps_on(FRAME, float3 p, float3 n, float3 ng, int tries, bool rays, INOUT(uint) rng) { return fixed_lamps_on(F, p, n, ng, tries, rays, rng) + apart_lamps_on(F, p, n, ng, false, rng); }

// The light that the cache has with that of the lamps that are apart.
bool cache_light(FRAME, float3 p, float3 n, uint layer, float t, INOUT(uint) rng, OUT(float3) all, OUT(float3) sunless) {
    float3 apart;
    float2 changed;
    if (!cache_light_changed(F, p, n, layer, t, rng, all, sunless, apart, changed)) return false;
    if (!lamps_apart(F)) return true;
    apart = max(apart, float3(0.0f)) + apart_lamps_on(F, p, n, n, false, rng);
    all += apart;
    sunless += apart;
    return true;
}

// The light that a surface sends back along a ray `dir` towards it. `sun` is the part that comes from the sun: its mirrored
// share is brightest on the far side, which is how sunny walls light the ground in front of them. What a matte surface
// sends back of it is brightest on the sun's own side.
float3 sent_back(FRAME, Bounce s, float3 dir, float3 sunless, float3 sun) {
    float nol = dot(s.n, F.sun_direction), nov = max(-dot(s.n, dir), 0.05f);
    if (nol <= 0.0f || max3(sun) <= 0.0f) return s.white * (sunless + sun);
    float3 h = normalize(F.sun_direction - dir);
    float a = sq(max(s.roughness, 0.25f)), a2 = a * a;
    float3 mirrored = fresnel(s.f0, saturate(-dot(dir, h))) * min(PI * ggx_d(a2, saturate(dot(s.n, h))) * smith_v(a2, nol, nov), 16.0f);
    float3 below = s.diffuse;
    if (s.matte) {
        float matte = matte_roughness(s.roughness);
        below *= matte_turned(matte, matte_inside(matte, s.diffuse, nov), nol, nov, -dot(dir, F.sun_direction));
    }
    return s.white * sunless + (below + mirrored) * sun;
}

struct Arrival {
    // What the surface gives back, or the sky.
    float3 light;
    // What a lamp gives off, in the middle of its beam if it has one, the share of that which comes this way, and for a beam the
    // normal of the lamp as `pack_lamp_normal` makes it.
    float3 glow;
    float beam;
    uint lamp;
    // The point the light comes from, or the direction when it is the sky.
    float3 p;
    float3 n;
    // The normal on the side that gets the light, which leaves pass on from behind.
    float3 lit;
    float t;
    // The chance per area to pick this point as a lamp, or zero.
    float light_pdf;
    // Whether the light depends little on the angle that it leaves at.
    bool matte;
    bool sky;
    // Whether the light still has to be found with `explore`, for a surface with this `white`. `sunny` is what it gives back
    // of light from the sun.
    bool open;
    float3 white, sunny;
    // As in `Bounce`.
    uint layer;
};

// How many times brighter than white a lamp is for the denoiser. A screen shows it as white from about there. Denoisers cut
// each color of a brighter one off at about the same number, which would turn it blue.
#define LAMP_SHOWN 10.0f
// And at most how many times for the glow, as around the brightest street lamps in photographs.
#define LAMP_GLOWS 500.0f

float brightest(FRAME) { return 160.0f / max(F.state[0].exposure, 1e-9f); }
float3 tame_to(float3 c, float limit) {
    float m = max3(c);
    return m > limit ? c * (limit / m) : c;
}
float3 tame(FRAME, float3 c) { return tame_to(c, brightest(F)); }
// For what surfaces send back, or pass on. What cloth on a lamp does is the light of the lamp.
float3 tame_sent(FRAME, float3 c, uint layer) { return tame_to(c, brightest(F) * (layer != 0u ? CLOTH_BRIGHTER : 1.0f)); }

// Light at a surface that the cache has no entry for, the sun apart: a lamp, and a path that ends where the cache has one.
// What the path meets counts for the light it gives back, since the lamps are asked for theirs at each surface.
#define EXPLORE_BOUNCES 3
// Between layers of thin cloth light goes to and fro more often, so paths that are at cloth go on for so many.
#define EXPLORE_LAYERS 8
bool explores_on(FRAME, uint layer, int bounces) { return bounces < EXPLORE_BOUNCES || (cloth_here(F) != 0u && layer != 0u && bounces < EXPLORE_LAYERS); }
// Without `apart` the light of lamps that are apart stays out, for those who get it from the spots.
float3 explore(FRAME, float3 p, float3 n, bool apart, INOUT(uint) rng, OUT(float3) sun) {
    sun = sun_shadowed(F, p, n, n, rng);
    float3 light = apart ? lamps_on(F, p, n, n, 4, true, rng) : fixed_lamps_on(F, p, n, n, 4, true, rng), through = float3(1.0f), t, b;
    bool goes_on = true;
    for (int k = 0; goes_on; k++) {
        basis(n, t, b);
        float3 d = to_world(sample_cosine(random2(rng)), t, b, n), origin = offset_origin(p, n), all, sunless;
        Hit h;
        float counts;
        if (!trace_between(F, origin, d, rng, h, counts)) return light + through * sky_radiance(F, d);
        through *= counts;
        Bounce s = rough_bounce(F, origin + d * h.t, d, h);
        light += through * lamp_touched(F, s, d, h.t);
        pick_side(s, rng);
        float3 left_out;
        float2 changed;
        if (apart ? cache_light(F, s.p, s.ng, s.layer, 1e6f, rng, all, sunless) : cache_light_changed(F, s.p, s.ng, s.layer, 1e6f, rng, all, sunless, left_out, changed)) return light + through * sent_back(F, s, d, sunless, max(all - sunless, float3(0.0f)));
        goes_on = explores_on(F, s.layer, k + 1);
        light += through * sent_back(F, s, d, apart ? lamps_on(F, s.p, s.ng, s.ng, 1, goes_on, rng) : fixed_lamps_on(F, s.p, s.ng, s.ng, 1, goes_on, rng), sun_shadowed(F, s.p, s.ng, s.ng, rng));
        through *= s.white;
        p = s.p;
        n = s.ng;
    }
    return light;
}

// Light that a surface sends back along a ray of a mirror, with what is known of the light around it. Leaves and thin cloth get
// it from both sides: an image this clear shows it when one of them is left to chance.
float3 light_in_mirror(FRAME, Bounce s, float3 dir, float t, INOUT(uint) rng) {
    float3 light = s.glow;
    int sides = is_thin(s) ? 2 : 1;
    for (int i = 0; i < sides; i++) {
        if (i == 1) turn_over(s);
        float3 all, sunless, sun;
        if (cache_light(F, s.p, s.ng, s.layer, t, rng, all, sunless)) sun = sun_shadowed(F, s.p, s.n, s.ng, rng);
        else sunless = explore(F, s.p, s.ng, true, rng, sun);
        light += sent_back(F, s, dir, sunless, sun);
    }
    return light;
}

// The light that comes back along a ray that met `h` at `p`, or the sky. `cone` is the ray's spread.
Arrival arrive(FRAME, bool sky, float3 p, float3 dir, Hit h, float cone, bool sharp, INOUT(uint) rng) {
    Arrival a;
    a.light_pdf = 0.0f;
    a.glow = float3(0.0f);
    a.beam = 1.0f;
    a.lamp = 0u;
    a.matte = true;
    a.open = false;
    a.white = a.sunny = float3(0.0f);
    a.layer = 0u;
    a.n = a.lit = -dir;
    if (sky) {
        a.sky = true;
        a.p = dir;
        a.t = 1e6f;
        a.light = sky_radiance(F, dir);
        return a;
    }
    a.sky = false;
    a.t = h.t;
    Bounce s;
    if (sharp) s = sharp_bounce(F, dir, h, cone);
    else s = rough_bounce(F, p, dir, h);
    a.p = s.p;
    a.n = s.ng;
    pick_side(s, rng);
    a.lit = s.ng;
    if (s.light != NO_LIGHT) {
        Light l = F.lights[s.light];
        // As bright as in the middle of its beam. `path_light` tells how much of that goes the way of the path.
        a.beam = beam_towards(l.flags, light_normal(l), -dir);
        a.glow = sharp ? s.glow / max(a.beam, 1e-6f) : float3(l.radiance) * lamp_power(F, l.flags);
        if ((l.flags & MATERIAL_BEAM) != 0u) a.lamp = pack_lamp_normal(normalize(light_normal(l)), l.flags);
        a.light_pdf = F.aliases[s.light].pdf / max(l.area, 1e-12f);
    }
    a.matte = !sharp;
    float3 all, sunless;
    bool known = cache_light(F, s.p, s.ng, s.layer, h.t, rng, all, sunless);
    a.white = s.white;
    a.layer = s.layer;
    a.open = !known;
    if (known) a.light = sent_back(F, s, dir, sunless, sharp ? sun_shadowed(F, s.p, s.n, s.ng, rng) : max(all - sunless, float3(0.0f)));
    else {
        a.light = float3(0.0f);
        a.sunny = sent_back(F, s, dir, float3(0.0f), float3(1.0f));
    }
    return a;
}
