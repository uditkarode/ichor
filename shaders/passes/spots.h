// Finds the spots of `core/spots.h`. Lamps that are apart share them evenly.

// Up to this many widths from its middle a beam is sampled evenly. What little goes further to the side gets each fourth ray.
#define SPOT_BEAM 2.0f

// Layers of thin cloth that are closer to each other than this give almost all light that leaves one of them to the next.
#define LAYERS_TOGETHER 0.03f

// What the light of a lamp along `dir` meets first, and what that gives back and passes on. `least` is where the lamp itself ends, before which only cloth
// that lies on it counts. `straight` is the part of `through` that no thread was in the way of, which rays towards the lamp bring. Several layers together
// are as one, with all light that goes to and fro between them: Kubelka 1954, "New Contributions to the Optics of Intensely Light-Scattering Materials.
// Part II".
struct SpotFound { Bounce to; float3 back, through, straight; float t, deep; };
bool find_spot(FRAME, float3 origin, float3 dir, float least, OUT(SpotFound) s) {
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = cloth_here(F) != 0u ? 0.0f : least;
    r.t_max = 1e6f;
    s.back = float3(0.0f);
    s.through = s.straight = float3(1.0f);
    s.t = s.deep = 0.0f;
    // What the layers so far give back of light that comes from the next one.
    float3 behind = float3(0.0f);
    bool found = false;
    Hit h;
    for (int i = 0; i < LAYERS_MOST; i++) {
        if (!trace_solid(F, r, MASK_SOLID | MASK_PROXY | MASK_SELF, h) || (found && h.t - s.t > LAYERS_TOGETHER)) return found;
        Bounce to = rough_bounce(F, origin + dir * h.t, dir, h);
        r.t_min = behind_layer(h.t);
        bool thin = cloth_here(F) != 0u && is_thin_cloth(F, h);
        if (h.t < least && !thin) continue;
        if (found && !thin) return found;
        // A mirror sends the light on in one direction only.
        float3 back = mix(to.diffuse, to.white, smoothstep(0.1f, 0.4f, to.roughness)), open = straight_through(F, h, dir), through = min(to.through + open, 1.0f - back), again = 1.0f / max(1.0f - behind * back, float3(0.05f));
        s.back += s.through * s.through * back * again;
        behind = back + through * through * behind * again;
        s.through *= through * again;
        s.straight *= open;
        s.deep += found ? h.t - s.t : 0.0f;
        s.t = h.t;
        s.to = to;
        found = true;
        if (!thin) return true;
    }
    return found;
}

KERNEL_LINE(cast_spots) {
    uint at = px.x, lamps[APART_MOST], count = 0u;
    Spot s;
    s.p = s.front = s.back = float3(0.0f);
    s.n = float3(0.0f, 1.0f, 0.0f);
    s.size2 = 1.0f;
    s.deep = s.pad_front = s.pad_back = 0.0f;
    for (uint i = 0u; i < APART_MOST; i++) {
        uint x = F.changes[0].apart_of[i];
        if (x != 0u && F.lamps_watched[x - 1u].strength > 0.0f) lamps[count++] = x - 1u;
    }
    if (count == 0u) { F.spots[at] = s; return; }
    uint lamp = lamps[at % count], nth = at / count, many = (F.spot_count - at % count + count - 1u) / count;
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
    if (share > 0.0f && find_spot(F, float3(l.at), dir, out_, found)) {
        Bounce to = found.to;
        float3 light = power * (l.strength * lamp_shows_of(F.lamp_shapes[lamp], dir) * share * solid * INV_PI * INV_PI / max(luminance(power), 1e-9f));
        s.p = to.p;
        s.n = to.ng;
        s.deep = found.deep;
        s.front = finite_or_zero(light * found.back);
        s.back = finite_or_zero(light * max(found.through - found.straight, float3(0.0f)));
        s.size2 = INV_PI * solid * (sq(found.t) + sq(l.radius)) / max(-dot(to.ng, dir), 0.05f);
    }
    F.spots[at] = s;
}
