// Finds the spots of `core/spots.h`. Lamps that are apart share them evenly.

// Up to this many widths from its middle a beam is sampled evenly. What little goes further to the side gets each fourth ray.
#define SPOT_BEAM 2.0f

// What the light of a lamp along `dir` meets first, and what that gives back and passes on. `least` is where the lamp itself ends, before which only cloth
// that lies on it counts. The light of a closed lamp begins on its surface, so cloth that goes through its inside gets none there. `straight` is the part of `through` that no thread was in the way of, which rays towards the lamp bring, and `touches` tells how
// closely cloth lies on the lamp.
struct SpotFound { Bounce to; Layers layers; float3 straight, inner; float t, touches; };
bool find_spot(FRAME, uint lamp, float3 origin, float3 dir, float least, OUT(SpotFound) s) {
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = cloth_here(F) != 0u ? 0.0f : least;
    r.t_max = 1e6f;
    s.layers = no_layers();
    s.straight = float3(1.0f);
    s.inner = origin;
    s.t = s.touches = 0.0f;
    bool found = false;
    float3 white = float3(0.0f);
    float ends = -1.0f;
    bool inside = F.lamps[lamp].closed != 0u;
    Hit h;
    for (int i = 0; i < LAYERS_MOST; i++) {
        if (!trace_solid(F, r, MASK_SOLID | MASK_PROXY | MASK_SELF, h) || (found && h.t - s.t > LAYERS_TOGETHER)) return found;
        Bounce to = rough_bounce(F, origin + dir * h.t, dir, h);
        r.t_min = behind_layer(h.t);
        bool thin = cloth_here(F) != 0u && is_thin_cloth(F, h);
        if (h.t < least && (inside || !thin)) {
            if (is_lamp(F, h, lamp)) { white = to.white; ends = h.t; inside = false; }
            continue;
        }
        if (found && (!thin || dot(to.ng, s.to.ng) < LAYERS_ALONG)) return found;
        float3 open = straight_through(F, h, dir);
        if (!found && thin) {
            s.touches = layer_touches(h.t - ends);
            s.layers.behind = white * s.touches;
        }
        add_layer(s.layers, to, open);
        s.straight *= open;
        if (!found) s.inner = to.p;
        s.t = h.t;
        s.to = to;
        found = true;
        if (!thin) return true;
    }
    return found;
}

// The lamps that are apart and shine, by turns, and how many they are.
uint lamp_of_spot(FRAME, uint at, OUT(uint) count) {
    uint lamps[APART_MOST];
    count = 0u;
    for (uint i = 0u; i < APART_MOST; i++) {
        uint x = F.changes[0].apart_of[i];
        if (x != 0u && F.lamps_watched[x - 1u].strength > 0.0f) lamps[count++] = x - 1u;
    }
    return count > 0u ? lamps[at % count] : NO_HIT;
}
// A direction of `many` that are spread evenly over all.
float3 way_around(Light first, uint nth, uint many) {
    float3 way = normalize(light_normal(first)), t = normalize(float3(first.e1)), b = cross(way, t);
    float c = 1.0f - 2.0f * (float(nth) + 0.5f) / float(many), phi = TAU * fract(float(nth) * 0.61803399f), side = sqrt(max(1.0f - c * c, 0.0f));
    return t * (side * cos(phi)) + b * (side * sin(phi)) + way * c;
}

// A place on a closed lamp. A white globe under a cloth gives back most of the light that the cloth sends to it.
void find_lamp_place(FRAME, uint at) {
    uint count, lamp = lamp_of_spot(F, at, count);
    SpotLit one = F.spots_lit[F.spot_count + at];
    one.passes = one.gives_back = one.s.front = one.s.back = float3(0.0f);
    one.touches = one.area = 0.0f;
    if (lamp != NO_HIT && F.lamps[lamp].closed != 0u) {
        uint many = (LAMP_PLACES - at % count + count - 1u) / count;
        LampSpot l = F.lamp_spots[lamp];
        Ray r;
        r.origin = float3(l.at);
        r.dir = way_around(F.lights[F.lamps[lamp].light], at / count, many);
        r.t_min = 0.0f;
        r.t_max = l.radius * 1.02f + 0.002f;
        Hit h;
        for (int i = 0; i < LAYERS_MOST && trace_solid(F, r, MASK_SOLID | MASK_PROXY | MASK_SELF, h); i++) {
            r.t_min = behind_layer(h.t);
            if (!is_lamp(F, h, lamp)) continue;
            Bounce on = rough_bounce(F, float3(l.at) + r.dir * h.t, r.dir, h);
            one.s.p = one.s.inner = on.p;
            one.s.n = -on.ng;
            one.gives_back = on.white;
            one.area = 4.0f / float(many) * sq(h.t) / max(-dot(on.ng, r.dir), 0.05f);
            one.s.size2 = one.area;
        }
    }
    F.spots_lit[F.spot_count + at] = one;
}

KERNEL_LINE(cast_spots) {
    uint at = px.x, count;
    if (at >= F.spot_count) {
        find_lamp_place(F, at - F.spot_count);
        return;
    }
    Spot s;
    s.p = s.inner = s.front = s.back = float3(0.0f);
    s.n = float3(0.0f, 1.0f, 0.0f);
    s.size2 = 1.0f;
    SpotLit one;
    if (F.has_cloth != 0u) {
        one = F.spots_lit[at];
        one.passes = one.gives_back = float3(0.0f);
        one.area = one.touches = 0.0f;
        one.s = s;
    }
    uint lamp = lamp_of_spot(F, at, count);
    if (lamp == NO_HIT) {
        F.spots[at] = s;
        if (F.has_cloth != 0u) F.spots_lit[at] = one;
        return;
    }
    uint nth = at / count, many = (F.spot_count - at % count + count - 1u) / count;
    LampSpot l = F.lamp_spots[lamp];
    Lamp whole = F.lamps[lamp];
    Light first = F.lights[whole.light];
    // The directions turn with the lamp.
    float3 way = normalize(light_normal(first)), t = normalize(float3(first.e1)), b = cross(way, t);
    float c, solid, share = 1.0f;
    if (l.way == 0u) {
        c = 1.0f - 2.0f * (float(nth) + 0.5f) / float(many);
        solid = 2.0f * TAU / float(many);
    } else {
        uint beam = packed_beam(l.way);
        float wide = beam_width(beam), end = min(SPOT_BEAM, 1.0f / wide), x;
        uint aside = 1.0f / wide > SPOT_BEAM ? many / 4u : 0u;
        if (nth >= aside) {
            x = end * (float(nth - aside) + 0.5f) / float(many - aside);
            solid = TAU * wide * end / float(many - aside);
        } else {
            float near_ = exp2(-0.2f * end), last = exp2(-0.2f / wide);
            x = -5.0f * log2(mix(near_, last, (float(nth) + 0.5f) / float(aside)));
            solid = TAU * wide * (near_ - last) / (0.2f * log(2.0f) * float(aside) * exp2(-0.2f * x));
        }
        c = 1.0f - x * wide;
        share = beam_share(beam, c) / min(2.42f * wide, 1.0f);
    }
    float phi = TAU * fract(float(nth) * 0.61803399f), side = sqrt(max(1.0f - c * c, 0.0f));
    float3 dir = t * (side * cos(phi)) + b * (side * sin(phi)) + way * c;
    float out_ = whole.closed != 0u ? l.radius * 1.02f + 0.002f : 0.004f;
    float3 power = lamp_power(F, first.flags) * float3(first.radiance);
    SpotFound found;
    if (share > 0.0f && find_spot(F, lamp, float3(l.at), dir, out_, found)) {
        Bounce to = found.to;
        float3 light = power * (l.strength * lamp_shows_of(F.lamp_shapes[lamp], dir) * share * solid * INV_PI * INV_PI / max(luminance(power), 1e-9f));
        s.p = to.p;
        s.n = to.ng;
        s.inner = found.inner;
        s.front = finite_or_zero(light * found.layers.back);
        s.back = finite_or_zero(light * max(found.layers.through - found.straight, float3(0.0f)));
        float across = INV_PI * solid / max(-dot(to.ng, dir), 0.05f);
        s.size2 = across * (sq(found.t) + sq(l.radius));
        one.area = across * sq(found.t);
        one.touches = found.touches;
        one.gives_back = found.layers.back;
        if (is_thin(to)) one.passes = max(found.layers.through - found.straight, float3(0.0f));
    }
    F.spots[at] = s;
    if (F.has_cloth != 0u) {
        one.s = s;
        F.spots_lit[at] = one;
    }
}

// What a spot brings to a white surface over pi with all that the others brought to it in the last frame.
float3 light_of_lit(SpotLit o, float3 from_others, float3 p, float3 n, OUT(float) view) {
    float3 dir, more = from_others * o.area;
    float facing;
    o.s.front = float3(o.s.front) + more * float3(o.gives_back);
    o.s.back = float3(o.s.back) + more * float3(o.passes);
    float3 e = light_of_spot(o.s, p, n, dir, facing);
    float3 to = float3(o.s.p) - p;
    view = o.area * abs(dot(float3(o.s.n), dir)) * max(facing, 0.0f) / (max(dot(to, to), 1e-8f) + o.s.size2);
    return e;
}

// So many frames the share that arrives is averaged over at most.
#define SPOT_KEPT 32.0f

// Light that goes to and fro under a cloth before it leaves. Few rays from a room find a cloth over a lamp, so the spots gather the light of each other and of
// the places on the lamp themselves. As between patches in Goral et al. 1984, "Modeling the Interaction of Light Between Diffuse Surfaces", with one more bounce
// in each frame.
KERNEL_LINE(light_spots) {
    uint at = px.x, picked = NO_HIT;
    bool on_lamp = at >= F.spot_count;
    SpotLit one = F.spots_lit[at];
    bool anew = F.relight != 0u || apart_anew(F), first = (F.frame & 1u) == 0u;
    float3 light = float3(0.0f), of_one = float3(0.0f), arrives = anew ? float3(1.0f) : float3(one.arrives);
    if (lamps_apart(F) && max3(float3(one.gives_back)) > 0.0f) {
        uint rng = random_seed(px, F.frame, 93u);
        float3 n = one.s.n, inner = one.s.inner, p = offset_origin(inner, n);
        float total = 0.0f, u = random(rng), coverage = 0.0f;
        for (uint i = 0u; i < F.spot_count + LAMP_PLACES; i++) {
            if (i == at) continue;
            SpotLit o = F.spots_lit[i];
            float view;
            float3 e = light_of_lit(o, anew ? float3(0.0f) : first ? float3(o.from_others_b) : float3(o.from_others_a), p, n, view);
            float weight = (i >= F.spot_count) == on_lamp ? 1.0f : 1.0f - (on_lamp ? o.touches : one.touches);
            coverage += view * weight;
            e *= weight;
            float bright = luminance(e);
            if (!(bright > 0.0f)) continue;
            light += e;
            total += bright;
            float q = bright / total;
            if (u < q) { u /= q; picked = i; of_one = e / bright; } else u = (u - q) / (1.0f - q);
        }
        if (picked != NO_HIT) {
            float3 share = of_one * total * light_arrives(F, inner, n, F.spots_lit[picked].s) / max(light, float3(1e-20f));
            arrives = mix(arrives, min(share, float3(16.0f)), 1.0f / clamp(float(F.changes[0].calm), 8.0f, SPOT_KEPT));
        }
        // Different lamps can sample the same wall many times. Together the spots can cover at most one hemisphere.
        // Bound the gain of each color too, even when a single visibility ray overestimates its share.
        light = finite_or_zero(light * min(arrives, float3(1.0f)) / max(coverage, 1.0f));
        if (!on_lamp && max3(float3(one.passes)) > 0.0f) F.spots[at].back = finite_or_zero(float3(one.s.back) + light * float3(one.passes) * one.area);
    }
    F.spots_lit[at].arrives = arrives;
    if (first) F.spots_lit[at].from_others_a = light; else F.spots_lit[at].from_others_b = light;
}
