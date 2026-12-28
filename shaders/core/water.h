// The surface of lakes, rivers and seas: waves that the wind makes, foam at the shore, and rings around what falls in.

#define WAVES 13
#define WATER_INDEX 1.333f

struct Water {
    // How steep the surface is, and the mean square of the slopes that are too small for the pixel.
    float2 slope;
    float rest;
    // The share of the surface that foam covers.
    float foam;
    float strong, depth;
};

float2 waves(FRAME, float2 p, float strong, float wide, OUT(float) rest) {
    float wind = length(F.wind.xz);
    float2 way = wind > 0.1f ? F.wind.xz / wind : float2(0.8f, 0.6f);
    // Gusts darken some parts of the water and leave others smooth.
    float gusts = noise4(float3((p - F.wind_way.xz * 0.5f) * 0.035f, 2.0f)).x * 0.6f + noise4(float3((p - F.wind_way.xz * 0.4f) * float2(0.012f, 0.05f), 4.0f)).x * 0.4f;
    float steep = strong * (0.022f + 0.024f * min(wind, 8.0f)) * (0.35f + 1.3f * gusts) * sqrt(2.0f / float(WAVES));
    float longest = mix(0.9f, 11.0f, saturate(strong * strong));
    float4 bend = noise4(float3(p * 0.6f / longest, F.time * 0.03f)), small_ = noise4(float3(p * 3.1f / longest, F.time * 0.09f + 5.0f));
    float2 q = p + (bend.xy - 0.5f) * longest * 0.8f + (small_.xy - 0.5f) * longest * 0.14f, slope = float2(0.0f);
    rest = 0.0f;
    for (int i = 0; i < WAVES; i++) {
        float turn = (fract(float(i) * 0.6180340f + 0.3f) * 2.0f - 1.0f) * 1.35f, c = cos(turn), s = sin(turn);
        float2 d = float2(way.x * c - way.y * s, way.x * s + way.y * c);
        float k = TAU / longest, seen = saturate(1.7f - 3.4f * wide / longest);
        slope += d * (steep * seen * cos(k * dot(d, q) - sqrt(9.81f * k) * F.time + float(i) * 1.9f));
        rest += steep * steep * 0.5f * (1.0f - seen * seen);
        longest *= 0.70f;
    }
    return slope;
}

// The place of one of the rings, and how strong and how old it is.
float2 ring_place(FRAME, uint i) {
    switch (i) {
        case 0u: return F.ring_at_0;
        case 1u: return F.ring_at_1;
        case 2u: return F.ring_at_2;
        case 3u: return F.ring_at_3;
        case 4u: return F.ring_at_4;
        case 5u: return F.ring_at_5;
        case 6u: return F.ring_at_6;
        case 7u: return F.ring_at_7;
        case 8u: return F.ring_at_8;
        case 9u: return F.ring_at_9;
        case 10u: return F.ring_at_10;
        case 11u: return F.ring_at_11;
        case 12u: return F.ring_at_12;
        case 13u: return F.ring_at_13;
        case 14u: return F.ring_at_14;
        case 15u: return F.ring_at_15;
        case 16u: return F.ring_at_16;
        case 17u: return F.ring_at_17;
        case 18u: return F.ring_at_18;
        case 19u: return F.ring_at_19;
        case 20u: return F.ring_at_20;
        case 21u: return F.ring_at_21;
        case 22u: return F.ring_at_22;
        default: return F.ring_at_23;
    }
}
float2 ring_way(FRAME, uint i) {
    switch (i) {
        case 0u: return F.ring_how_0;
        case 1u: return F.ring_how_1;
        case 2u: return F.ring_how_2;
        case 3u: return F.ring_how_3;
        case 4u: return F.ring_how_4;
        case 5u: return F.ring_how_5;
        case 6u: return F.ring_how_6;
        case 7u: return F.ring_how_7;
        case 8u: return F.ring_how_8;
        case 9u: return F.ring_how_9;
        case 10u: return F.ring_how_10;
        case 11u: return F.ring_how_11;
        case 12u: return F.ring_how_12;
        case 13u: return F.ring_how_13;
        case 14u: return F.ring_how_14;
        case 15u: return F.ring_how_15;
        case 16u: return F.ring_how_16;
        case 17u: return F.ring_how_17;
        case 18u: return F.ring_how_18;
        case 19u: return F.ring_how_19;
        case 20u: return F.ring_how_20;
        case 21u: return F.ring_how_21;
        case 22u: return F.ring_how_22;
        default: return F.ring_how_23;
    }
}
float2 water_rings(FRAME, float2 p, float wide, INOUT(float) rest) {
    float2 slope = float2(0.0f);
    for (uint i = 0u; i < F.rings; i++) {
        float2 off = p - ring_place(F, i), how = ring_way(F, i);
        float r = length(off), front = how.y * 0.75f;
        if (r > front + 0.8f || r > 4.0f) continue;
        float behind = front - r, height = exp(-sq((behind - 0.22f) / 0.34f) - 0.95f * how.y) * how.x * 0.30f / (1.0f + r);
        slope += off / max(r, 1e-3f) * (sin(TAU / 0.24f * behind) * height * saturate(1.7f - 14.0f * wide) * smoothstep(0.02f, 0.12f, r));
    }
    if (F.rain <= 0.0f) return slope;
    if (wide > 0.02f) { rest += RAIN_SLOPES * F.rain * 1.5f; return slope; }
    int2 cell = int2(floor(p / RING_CELL));
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        Landing l = last_landing(F, cell + int2(x, y), RING_CELL);
        if (!l.lands || l.age > RING_LASTS) continue;
        float2 off = p - l.at;
        float r = length(off);
        slope += off / max(r, 1e-4f) * ring_slope(r, l.age);
    }
    return slope;
}

// Foam is a net of bubbles that breaks up as it gets less.
float foam_pattern(float2 p, float amount) {
    float a = noise4(float3(p * 2.1f, 1.0f)).x, b = noise4(float3(p * 5.3f + 3.0f, 2.0f)).x, c = noise4(float3(p * 17.0f, 3.0f)).x;
    float net = 1.0f - abs(a * 0.5f + b * 0.32f + c * 0.18f - 0.5f) * 3.6f;
    return smoothstep(1.0f - amount, 1.22f - amount * 0.8f, net);
}

Water water_at(FRAME, float3 p, float strong, float wide) {
    Water w;
    float4 near = water_near(F, p.xz);
    w.strong = strong;
    w.depth = near.x > -9e3f ? max(p.y - near.w, 0.0f) : 10.0f;
    // Waves get lower where the ground is close below them.
    float calm = smoothstep(0.0f, 0.5f + strong, w.depth);
    w.slope = waves(F, p.xz, strong * mix(0.45f, 1.0f, calm), wide, w.rest);
    w.slope += water_rings(F, p.xz, wide, w.rest);
    w.slope *= smoothstep(0.0f, 0.05f, w.depth);
    float out_ = max(-near.y, 0.0f), amount;
    if (strong > 0.8f) {
        // Waves that break on their way to the shore.
        float beat = out_ * 0.16f + F.time * 0.11f + noise4(float3(p.xz * 0.05f, 6.0f)).x * 1.6f, line = smoothstep(0.62f, 0.97f, fract(beat)) * smoothstep(1.0f, 0.985f, fract(beat));
        amount = max(line * smoothstep(13.0f, 2.0f, out_) * 0.95f, smoothstep(0.32f, 0.03f, w.depth) * (0.45f + 0.35f * sin(F.time * 0.69f + p.x * 0.2f)));
    } else if (strong > 0.5f) amount = smoothstep(0.30f, 0.02f, w.depth) * 0.55f;
    else amount = smoothstep(0.05f, 0.0f, w.depth) * 0.40f;
    w.foam = amount > 0.02f ? foam_pattern(p.xz + w.slope * 0.4f, amount) : 0.0f;
    return w;
}

// Whether a point is in water, and how strong the waves above it are.
bool is_in_water(FRAME, float3 p, OUT(float) strong) {
    float4 w = water_near(F, p.xz);
    strong = w.z;
    return w.y < 0.0f && p.y < w.x;
}
// The light that comes out of deep water, from the sun and the sky above it.
float3 water_light(FRAME, float3 p, float strong) {
    return water_returns(strong) * (sun_at(F, p) * (max(F.sun_direction.y, 0.0f) * INV_PI) + sky_radiance(F, float3(0.0f, 1.0f, 0.0f)));
}
