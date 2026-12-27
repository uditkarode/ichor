// Rain: what it meets on its way down, how drops bend light, and the rings that they leave on water.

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
// How high the first thing is that rain meets above `at`, which is near the height zero.
float ground_height(FRAME, float2 at) {
    float height = 0.0f;
    for (int i = 0; i < 2; i++) height = roof_height(F, rain_foot(F, float3(at.x, height, at.y)));
    return height;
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

// The rings that they leave on water.
#define RING_CELL 0.16f
#define RING_SPEED 0.28f
#define RING_WAVE 0.022f

// The slope of the water at `p`. `wide` is the size of a pixel on it, and `lost` the mean square of the slopes that are too
// fine for that.
float2 rings(FRAME, float2 p, float wide, OUT(float) lost) {
    float2 slope = float2(0.0f);
    float shown = saturate(1.6f - wide * 1.6f / RING_WAVE);
    lost = 0.002f * F.rain * (1.0f - shown * shown);
    if (shown <= 0.0f) return slope;
    int2 cell = int2(floor(p / RING_CELL));
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            Landing l = last_landing(F, cell + int2(x, y), RING_CELL);
            if (!l.lands || l.age > 0.6f) continue;
            float2 d = p - l.at;
            float r = length(d), behind = l.age * RING_SPEED - r;
            float crest = exp(-sq((behind - RING_WAVE * 0.5f) / (RING_WAVE * 0.9f))) * exp(-5.0f * l.age) * smoothstep(0.0f, 0.01f, r);
            slope += d * (sin(TAU / RING_WAVE * behind) * crest / max(r, 1e-4f));
        }
    }
    return slope * (0.32f * shown);
}
