// Fog in front of the camera. The light in it is kept in cells of the air that get wider with the distance, and each frame adds
// a few rays to those in sight. A pixel then reads what all fog up to its surface sends to the camera. So what is behind the fog
// makes no difference to it, even where a pixel shows a leaf in one frame and the sky in the next.
// After Wronski 2014, "Volumetric Fog", and Hillaire 2015, "Physically Based and Unified Volumetric Rendering in Frostbite".

// Light in the sums is in units of this over the exposure.
#define FOG_UNIT 1024.0f
#define FOG_BRIGHTEST 256.0f
// How many samples a cell averages, and how many while a lamp moves.
#define FOG_MEMORY 64.0f
#define FOG_MEMORY_MOVING 8.0f
// How much brighter than its cell a sample may be, and what counts as dark. A lone bright one would show as a blot.
#define FOG_STRAYS 8.0f
#define FOG_DARK 0.02f
// The brightness that a cell without samples is taken to have, over the exposure.
#define FOG_NEW 0.1f
// The share of the rays that go where the picture gets most of the fog's light. The others spread over all cells up to the surface.
#define FOG_WHERE_THICK 0.5f

float fog_far(FRAME, uint2 at) {
    float t = F.points[pixel_index(F, min(at, uint2(F.size) - 1u))].t;
    return t < 0.0f ? FOG_REACH : min(t, FOG_REACH);
}
// Where a distance is among the cells, from 0 to 1, and back.
float fog_place(FRAME, float t) { return log2(1.0f + 0.5f * t) / log2(1.0f + 0.5f * FOG_REACH); }
float fog_distance_of(FRAME, float place) { return 2.0f * (exp2(place * log2(1.0f + 0.5f * FOG_REACH)) - 1.0f); }
// What the cells had at `p` a frame ago.
float4 fog_before(FRAME, float3 p) {
    if (F.fog_known == 0u || F.relight != 0u || F.reset != 0u) return float4(0.0f);
    float3 was = float3(place_before(F, float4(p, 1.0f)), fog_place(F, length(p - F.camera_position_before)));
    return all(was > 0.0f) && all(was < 1.0f) ? volume_clamp(F.fog_air_before, was) : float4(0.0f);
}
uint fog_index(uint3 cell) { return cell.x + uint(FOG_ACROSS) * (cell.y + uint(FOG_HIGH) * cell.z); }

// Keep the count beside its colors so keep_fog reads one whole cell.
DEVICE_PTR(FogSum) fog_sum_at(FRAME, uint i) {
    return i < FOG_FIRST_COUNT ? F.fog_sums + i : F.fog_rest + (i - FOG_FIRST_COUNT);
}

KERNEL(find_fog) {
    uint rng = random_seed(px, F.frame, 71u);
    uint2 at = min(px * 2u + uint2(F.frame & 1u, (F.frame >> 1) & 1u), uint2(F.size) - 1u);
    float t = fog_far(F, at);
    float3 d = camera_direction(F, float2(at) + 0.5f + F.jitter, F.size);
    FogRay r = fog_ray(F, F.camera_position, d, t);
    float gone = 1.0f - exp(-r.depth);
    if (gone < 1e-5f) return;
    float far_ = random(rng) < FOG_WHERE_THICK ? fog_distance(r, -log(1.0f - random(rng) * gone)) : fog_distance_of(F, random(rng) * fog_place(F, t));
    float3 p = F.camera_position + d * far_, light = finite_or_zero(light_in_fog(F, p, d, gone, false, rng)) * F.state[0].exposure;
    float4 before = fog_before(F, p);
    float most = FOG_STRAYS * ((before.a > 0.1f ? luminance(before.rgb) / before.a * F.state[0].exposure : FOG_NEW) + FOG_DARK);
    // Moved by chance, so that each sample is shared among the cells around it.
    float3 size = float3(FOG_ACROSS, FOG_HIGH, FOG_DEEP), place = float3((float2(at) + 0.5f) / F.size, fog_place(F, far_)) * size + float3(random2(rng), random(rng)) - 0.5f;
    uint i = fog_index(uint3(clamp(int3(floor(place)), int3(0), int3(size) - 1)));
    light *= min(min(most, FOG_BRIGHTEST) / max(luminance(light), 1e-9f), 1.0f);
    uint3 a = uint3(light * FOG_UNIT + random(rng));
    DEVICE_PTR(FogSum) at_sum = fog_sum_at(F, i);
    atomic_add(at_sum[0].r, a.x);
    atomic_add(at_sum[0].g, a.y);
    atomic_add(at_sum[0].b, a.z);
    atomic_add(at_sum[0].count, 1u);
}

// Group the traced pixels by the column containing each pixel center. Every
// pixel belongs to one column, even for pictures smaller than the grid.
uint fog_end(FRAME, uint2 column) {
    uint2 size = uint2(F.size), grid = uint2(FOG_ACROSS, FOG_HIGH);
    uint2 begin = (column * size + grid / 2u) / grid;
    uint2 end = ((column + 1u) * size + grid / 2u) / grid;
    uint far_power = 0u;
    for (uint y = begin.y; y < end.y; y++) {
        for (uint x = begin.x; x < end.x; x++) far_power = max(far_power, (F.through[y * size.x + x] >> 24) & FOG_POWER_MASK);
    }
    return far_power + FOG_FIRST_POWER;
}

// Adds the samples of a frame to what the cells had. The fourth number says how much is known about a cell, and the others are
// scaled by it, so that reads between cells pass over the empty ones.
KERNEL(keep_fog) {
    // A short run of cells shares the camera ray and exposure. Adjacent
    // threads still read adjacent columns at the same depth.
    uint2 column = uint2(px.x, px.y % uint(FOG_HIGH));
    uint first = (px.y / uint(FOG_HIGH)) * FOG_LAYERS;
    if (first == 0u && F.fog != 0.0f) F.fog_ends[fog_index(uint3(column, 0))] = fog_end(F, column);
    float2 size = float2(FOG_ACROSS, FOG_HIGH), middle = (float2(column) + 0.5f) / size;
    float3 dir = camera_direction(F, middle * size, size);
    float unit_ = 1.0f / (FOG_MEMORY * FOG_UNIT * max(F.state[0].exposure, 1e-9f));
    float limit = F.changes[0].moving > 0u ? FOG_MEMORY_MOVING / FOG_MEMORY : 1.0f;
    for (uint layer = 0u; layer < FOG_LAYERS; layer++) {
        uint z = first + layer;
        uint3 cell = uint3(column, z);
        float place = (float(z) + 0.5f) / float(FOG_DEEP);
        float4 air = fog_before(F, F.camera_position + dir * fog_distance_of(F, place));
        uint i = fog_index(cell);
        DEVICE_PTR(FogSum) at_sum = fog_sum_at(F, i);
        FogSum s = at_sum[0];
        if (s.count > 0u) {
            air += float4(float3(float(s.r), float(s.g), float(s.b)) * unit_, float(s.count) / FOG_MEMORY);
            s.r = s.g = s.b = s.count = 0u;
            at_sum[0] = s;
        }
        air *= min(limit / max(air.a, 1e-6f), 1.0f);
        volume_write(F.fog_air_out, cell, float4(min(air.rgb, float3(60000.0f)), air.a));
    }
}

// The trilinear read in cover_fog also reaches into adjacent columns. Include
// the farthest surface in all nine, plus the upper depth tap and a rounding
// margin. Only the integrated volume is shortened, never the history.
uint fog_layers(FRAME, uint2 column) {
    uint far_power = 0u;
    for (int j = -1; j <= 1; j++) {
        for (int i = -1; i <= 1; i++) {
            int2 q = clamp(int2(column) + int2(i, j), int2(0), int2(FOG_ACROSS - 1, FOG_HIGH - 1));
            far_power = max(far_power, F.fog_ends[uint(q.x + q.y * FOG_ACROSS)]);
        }
    }
    if (far_power > (asuint(FOG_REACH) >> 23)) return uint(FOG_DEEP);
    return min(uint(fog_place(F, asfloat(far_power << 23)) * float(FOG_DEEP)) + 2u, uint(FOG_DEEP));
}

// The mean color of all fog from the camera to the far end of each visible cell of a column.
KERNEL(sum_fog) {
    float3 size = float3(FOG_ACROSS, FOG_HIGH, FOG_DEEP), sum = float3(0.0f), mean = float3(0.0f);
    float2 middle = (float2(px) + 0.5f) / size.xy;
    float3 d = camera_direction(F, float2(px) + 0.5f, size.xy);
    float passed = 1.0f, weight = 0.0f;
    uint layers = fog_layers(F, px);
    for (uint k = 0u; k < layers; k++) {
        float4 c = float4(0.0f);
        for (uint i = 0u; i < 4u; i++) c += volume_clamp(F.fog_air, float3(middle + (float2(float(i & 1u), float(i >> 1)) - 0.5f) / size.xy, (float(k) + 0.5f) / size.z));
        float passes = exp(-fog_ray(F, F.camera_position, d, fog_distance_of(F, float(k + 1u) / size.z)).depth), here = passed - passes;
        passed = passes;
        // Where nothing is known the fog is like the rest of its column.
        if (c.a > 1e-4f) {
            sum += c.rgb / c.a * here;
            weight += here;
            mean = sum / max(weight, 1e-9f);
        }
        volume_write(F.fog_whole_out, uint3(px, k), float4(min(mean, float3(60000.0f)), 1.0f));
    }
}

// Lays the fog over the picture: its light, and how much it hides.
KERNEL(cover_fog) {
    if (F.fog == 0.0f) { tex_write(F.overlay_out, px, float4(0.0f)); return; }
    float t = fog_far(F, px);
    float hides = 1.0f - exp(-fog_ray(F, F.camera_position, camera_direction(F, float2(px) + 0.5f + F.jitter, F.size), t).depth);
    float3 color = volume_clamp(F.fog_whole, float3((float2(px) + 0.5f) / F.size, fog_place(F, t) - 0.5f / float(FOG_DEEP))).rgb;
    tex_write(F.overlay_out, px, float4(color * hides, hides));
}
