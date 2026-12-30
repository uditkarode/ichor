// Sends sunlight through bottles and glasses, and gathers where it lands on what they stand on.

#define CAUSTIC_RAYS_ACROSS 32u
#define CAUSTIC_RAYS_UP 64u
#define CAUSTIC_FRAMES 48.0f
// The sums are whole numbers of this share.
#define CAUSTIC_UNIT (1.0f / 1024.0f)

// One of the rays of all vessels that are due.
KERNEL_LINE(cast_light) {
    uint each = CAUSTIC_RAYS_ACROSS * CAUSTIC_RAYS_UP, ray = px.x % each, slot = F.vessels[px.x / each].due;
    Vessel v = F.vessels[slot];
    float3 sun = F.sun_direction;
    if (F.sun_illuminance.x <= 0.0f || sun.y < 0.05f) return;
    uint rng = random_seed(uint2(ray, slot), F.frame, 91u);
    // A grid over the outline that the sun meets, moved a little in each frame: after Roberts 2018.
    float3 side = normalize(cross(float3(0.0f, 1.0f, 0.0f), sun)), over = cross(sun, side);
    float high = 0.5f * v.height * sqrt(1.0f - sun.y * sun.y) + v.radius * sun.y;
    float2 cell = float2(float(ray % CAUSTIC_RAYS_ACROSS), float(ray / CAUSTIC_RAYS_ACROSS)) + fract(float(F.frame & 1023u) * float2(0.7548777f, 0.5698403f));
    float2 u = cell / float2(float(CAUSTIC_RAYS_ACROSS), float(CAUSTIC_RAYS_UP)) * 2.0f - 1.0f;
    float3 start = float3(v.at) + float3(0.0f, v.height * 0.5f, 0.0f) + side * (u.x * v.radius) + over * (u.y * high) + sun * (v.radius + v.height);
    float3 left = light_left(F, start, sun, 1e6f);
    if (max3(left) <= 0.0f) return;
    left *= float3(4.0f * v.radius * high / float(CAUSTIC_RAYS_ACROSS * CAUSTIC_RAYS_UP) / sq(CAUSTIC_STEP));
    Ray r;
    r.origin = start;
    r.dir = -sun_sample(F, random2(rng));
    r.t_min = 0.0f;
    r.t_max = 1e6f;
    bool met = false;
    for (int i = 0; i < 16; i++) {
        Hit h;
        if (!trace_solid(F, r, MASK_SOLID | MASK_SELF | MASK_GLASS, h)) return;
        Footprint fp;
        fp.width = 0.001f;
        fp.dx = fp.dy = float3(0.0f);
        Surface s = load_surface(F, h, r.dir, fp);
        if ((s.flags & MATERIAL_GLASS) == 0u) {
            float2 at = caustic_place(F, v, s.p) - 0.5f, base = floor(at);
            if (!met || abs(s.ng.y) < 0.7f || abs(s.p.y - v.at.y) > CAUSTIC_HIGH) return;
            at -= base;
            for (int k = 0; k < 4; k++) {
                int2 q = int2(base) + int2(k & 1, k >> 1);
                if (!on_caustic(q)) continue;
                uint3 give = uint3(left * (((k & 1) != 0 ? at.x : 1.0f - at.x) * ((k >> 1) != 0 ? at.y : 1.0f - at.y) / CAUSTIC_UNIT) + random(rng));
                // The sum belongs to this frame's batch, not the persistent map.
                uint to = caustic_at(px.x / each, q) * 3u;
                atomic_add(F.caustic_sums[to], give.x);
                atomic_add(F.caustic_sums[to + 1u], give.y);
                atomic_add(F.caustic_sums[to + 2u], give.z);
            }
            return;
        }
        Crossing c = cross_glass(F, h, s, r.dir);
        // Light belongs to the first vessel that it meets.
        if (c.solid && !met) {
            if (vessel_at(F, s.p) != slot) return;
            met = true;
        }
        left *= c.tint * (c.mirrors < 1.0f ? 1.0f - c.mirrors : 1.0f);
        pass_glass(s, c, r);
    }
}

// Adds what a frame sent to the maps, for the number `px.x` of those that are due.
KERNEL_LINE(gather_caustics) {
    uint each = uint(CAUSTIC_LONG * CAUSTIC_WIDE), slot = F.vessels[px.x / each].due, to = slot * each + px.x % each, at = px.x * 3u;
    float3 now = float3(float(F.caustic_sums[at]), float(F.caustic_sums[at + 1u]), float(F.caustic_sums[at + 2u])) * CAUSTIC_UNIT;
    F.caustic_sums[at] = F.caustic_sums[at + 1u] = F.caustic_sums[at + 2u] = 0u;
    F.caustics[to] = packed_float3(mix(float3(F.caustics[to]), now, 1.0f / min(float(max(F.vessels[slot].frames, 1u)), CAUSTIC_FRAMES)));
}
