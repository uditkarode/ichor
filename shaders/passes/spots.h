// Finds the spots of `core/spots.h`. Lamps that are apart share them evenly.

// Up to this many widths from its middle a beam is sampled evenly. What little goes further to the side gets each fourth ray.
#define SPOT_BEAM 2.0f

KERNEL_LINE(cast_spots) {
    uint at = px.x, lamps[APART_MOST], count = 0u;
    Spot s;
    s.p = s.front = s.back = float3(0.0f);
    s.n = float3(0.0f, 1.0f, 0.0f);
    s.size2 = 1.0f;
    s.pad = s.pad_front = s.pad_back = 0.0f;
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
    float3 origin = float3(l.at) + dir * out_, power = lamp_power(F, first.flags) * float3(first.radiance);
    Hit h;
    if (share > 0.0f && trace_bounce(F, origin, dir, h)) {
        Bounce to = rough_bounce(F, origin + dir * h.t, dir, h);
        float3 light = power * (l.strength * lamp_shows_of(F.lamp_shapes[lamp], dir) * share * solid * INV_PI * INV_PI / max(luminance(power), 1e-9f));
        s.p = to.p;
        s.n = to.ng;
        // A mirror sends the light on in one direction only.
        s.front = finite_or_zero(light * mix(to.diffuse, to.white, smoothstep(0.1f, 0.4f, to.roughness)));
        s.back = finite_or_zero(light * to.through);
        s.size2 = INV_PI * solid * (sq(h.t + out_) + sq(l.radius)) / max(-dot(to.ng, dir), 0.05f);
    }
    F.spots[at] = s;
}
