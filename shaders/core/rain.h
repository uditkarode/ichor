// Rain: what it meets on its way down, how drops bend light, and where they land.

// The map of roofs holds the height of what rain meets first, for each place that it would reach at the height zero. Its
// texels repeat across the world, and those around the camera count.
#define ROOF_SIDE 512
#define ROOF_STEP 0.15f
#define ROOF_TOP 80.0f
#define NO_ROOF -1000.0f
// Seconds after which every drop is where it was, as in `pkg/render/renderer.blood`.
#define RAIN_CLOCK 64.0f

// Where a drop at `p` would pass the height zero, and where it is at another height.
float2 rain_foot(FRAME, float3 p) { return p.xz - F.rain_way.xz * (p.y / F.rain_way.y); }
float3 rain_point(FRAME, float2 foot, float height) {
    float2 at = foot + F.rain_way.xz * (height / F.rain_way.y);
    return float3(at.x, height, at.y);
}
int2 roof_texel(float2 foot) { return int2(floor(foot / ROOF_STEP)); }
float roof_height(FRAME, float2 foot) { return tex_read(F.roofs, uint2(roof_texel(foot) & (ROOF_SIDE - 1))).x; }
// How high the ground is at `at`, which is near the height zero, or `NO_ROOF` where rain doesn't reach it. Rain falls at a slant, so
// it meets something else on its way to places behind a wall or under a roof.
#define ROOF_ROUGH 0.12f
float ground_height(FRAME, float2 at) {
    float height = 0.0f, met = 0.0f;
    for (int i = 0; i < 4; i++) {
        met = roof_height(F, rain_foot(F, float3(at.x, height, at.y)));
        if (abs(met - height) < ROOF_ROUGH) return met;
        height = met;
    }
    return NO_ROOF;
}

// Whether the ground at `p` is about level. At the feet of walls and on their outer sides, rain is on them.
bool is_level(FRAME, float3 p) {
    float2 foot = rain_foot(F, p);
    for (int i = 0; i < 4; i++) {
        float step_ = (i & 1) != 0 ? ROOF_STEP : -ROOF_STEP;
        if (abs(roof_height(F, foot + (i < 2 ? float2(step_, 0.0f) : float2(0.0f, step_))) - p.y) > ROOF_ROUGH) return false;
    }
    return true;
}

// The light that rain sends to the camera, over its pictures' two directions and the logarithm of the depth.
#define RAIN_ACROSS 64
#define RAIN_HIGH 36
#define RAIN_DEEP 16
#define RAIN_NEAREST 0.5f
#define RAIN_FARTHEST 24.0f

float rain_depth(float w) { return RAIN_NEAREST * pow(RAIN_FARTHEST / RAIN_NEAREST, w); }
float rain_place(float depth) { return saturate(log(max(depth, 1e-3f) / RAIN_NEAREST) / log(RAIN_FARTHEST / RAIN_NEAREST)); }

// The light that a drop sends to the eye over that of a lamp behind it, by the cosine of the angle between the two. A fit
// to rays through a ball of water and off it.
float drop_shine(float c) { return 1.2f * exp(8.5f * (c - 1.0f)) + 0.012f; }
// Where one of the rays goes that leave the eye along `dir` and meet a drop.
float3 through_drop(float3 dir, float3 u) {
    float b = sqrt(u.x), in_ = asin(b), phi = TAU * u.y;
    float turn = u.z < fresnel_dielectric(cos(in_), 1.333f) ? PI - 2.0f * in_ : 2.0f * (in_ - asin(b / 1.333f));
    float3 s, t;
    basis(dir, s, t);
    return dir * cos(turn) + (s * cos(phi) + t * sin(phi)) * sin(turn);
}

// Drops land on the ground cell by cell, one now and then in each.
struct Landing { float2 at; float age; uint seed; bool lands; };

// The last drop that landed in a cell with sides of `size`. Its `age` is in seconds.
Landing last_landing(FRAME, int2 cell, float size) {
    uint h = hash1(uint(cell.x) * 73856093u ^ hash1(uint(cell.y)));
    float every = 0.35f + 0.5f * float(h & 0xffffu) / 65535.0f, turns = F.time / every + float(h >> 16) / 65535.0f, n = floor(turns);
    Landing l;
    l.seed = hash1(h ^ uint(int(n)));
    l.age = (turns - n) * every;
    l.at = (float2(cell) + float2(float(l.seed & 0x7ffu), float((l.seed >> 11) & 0x7ffu)) / 2047.0f) * size;
    l.lands = float(l.seed >> 22) < F.rain * 1024.0f;
    return l;
}

// The rings that they leave on water, which run outwards and fade.
#define RING_CELL 0.16f
#define RING_LASTS 0.6f
#define RING_SPEED 0.28f
#define RING_WAVE 0.04f
// The mean square of the water's slope under rain as strong as it gets.
#define RAIN_SLOPES 0.002f

// How steep the water is at the distance `r` from where a drop landed, along the way from there.
float ring_slope(float r, float age) {
    float behind = age * RING_SPEED - r, crest = exp(-sq((behind - RING_WAVE * 0.5f) / (RING_WAVE * 0.9f)) - 3.5f * age);
    return 0.12f * sin(TAU / RING_WAVE * behind) * crest * smoothstep(0.015f, 0.06f, r);
}
