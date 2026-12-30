// Patterns that clouds are made of, and the maps that the rest of the frame finds them in.

uint cell_hash(int3 p, int cells, uint salt) {
    int3 q = ((p % cells) + cells) % cells;
    return hash_combine(hash_combine(uint(q.x) + salt * 131u, uint(q.y)), uint(q.z));
}
// One near the points of a grid that is out of order, zero far from them, after Worley 1996. Repeats after `cells`.
float cell_noise(float3 p, int cells, uint salt) {
    p *= float(cells);
    float3 f = floor(p);
    float nearest = 4.0f;
    for (int k = 0; k < 27; k++) {
        int3 i = int3(f) + int3(k % 3 - 1, (k / 3) % 3 - 1, k / 9 - 1);
        uint rng = cell_hash(i, cells, salt);
        float3 off = float3(i) + float3(random2(rng), random(rng)) - p;
        nearest = min(nearest, dot(off, off));
    }
    return 1.0f - saturate(sqrt(nearest));
}
float slope(uint h, float3 off) {
    float z = float(h & 0xffffu) / 32767.5f - 1.0f, phi = float(h >> 16) * (TAU / 65536.0f), r = sqrt(max(0.0f, 1.0f - z * z));
    return dot(float3(r * cos(phi), r * sin(phi), z), off);
}
// Perlin 2002, around zero. Repeats after `cells`.
float slope_noise(float3 p, int cells, uint salt) {
    p *= float(cells);
    float3 f = floor(p), v = p - f, u = v * v * v * (v * (v * 6.0f - 15.0f) + 10.0f);
    int3 i = int3(f);
    float n[8];
    for (int k = 0; k < 8; k++) {
        int3 o = int3(k & 1, (k >> 1) & 1, k >> 2);
        n[k] = slope(cell_hash(i + o, cells, salt), v - float3(o));
    }
    return mix(mix(mix(n[0], n[1], u.x), mix(n[2], n[3], u.x), u.y), mix(mix(n[4], n[5], u.x), mix(n[6], n[7], u.x), u.y), u.z);
}
float layered(float3 p, int cells, int layers, uint salt) {
    float sum = 0.0f, k = 1.0f;
    for (int i = 0; i < layers; i++) { sum += slope_noise(p, cells << i, salt + uint(i)) * k; k *= 0.5f; }
    return sum;
}

// Volumes are filled as one tall picture: `px.y` counts the rows of all slices.
KERNEL(bake_cloud_shape) {
    uint3 at = uint3(px.x, px.y % 128u, px.y / 128u);
    float3 p = (float3(at) + 0.5f) / 128.0f;
    float soft = saturate(layered(p, 4, 5, 1u) * 0.9f + 0.5f);
    float round_ = cell_noise(p, 6, 11u) * 0.55f + cell_noise(p, 13, 12u) * 0.28f + cell_noise(p, 27, 13u) * 0.17f;
    // Billows where the cells are, ragged gaps where they are not.
    float n = soft * 0.55f + round_ * 0.45f;
    volume_write(F.cloud_shape_out, at, float4(saturate((n - 0.28f) / 0.46f)));
}
KERNEL(bake_cloud_detail) {
    uint3 at = uint3(px.x, px.y % 64u, px.y / 64u);
    float3 p = (float3(at) + 0.5f) / 64.0f;
    volume_write(F.cloud_detail_out, at, float4(saturate(cell_noise(p, 3, 21u) * 0.55f + cell_noise(p, 7, 22u) * 0.3f + cell_noise(p, 14, 23u) * 0.15f)));
}

// Where clouds are, evenly spread from 0 to 1, how tall they grow, and the streaks of ice high above.
KERNEL(bake_weather) {
    float3 p = float3((float2(px) + 0.5f) / tex_size(F.weather), 0.37f);
    float z = (layered(p, 8, 5, 31u)) / 0.31f, even = 0.5f + 0.5f * z / sqrt(1.0f + z * z * 0.6f);
    float tall = saturate(0.5f + layered(p, 11, 3, 41u));
    // Wind at that height draws the ice out.
    float2 bent = p.xy + 0.03f * float2(layered(p, 6, 3, 51u), layered(p, 6, 3, 52u));
    float along = bent.x * 0.8f + bent.y * 0.6f;
    float patch_ = smoothstep(-0.05f, 0.45f, layered(p, 5, 4, 61u));
    float ripples = sin(along * TAU * 40.0f + layered(p, 16, 4, 81u) * 14.0f) * smoothstep(0.0f, 0.5f, layered(p, 9, 3, 82u));
    float streak = layered(float3(bent, 0.5f), 12, 5, 71u) * 0.9f + 0.5f + 0.08f * ripples;
    tex_write(F.weather_out, px, float4(saturate(even), tall, patch_ * sq(saturate(streak)), 0.0f));
}

// How much of the sun gets through the clouds to each place on the ground around the camera.
float ground_shadow(FRAME, float2 ground, bool thick) {
    float3 d = normalize(float3(F.sun_direction.x, max(F.sun_direction.y, 0.03f), F.sun_direction.z));
    float near_ = reach_height(d, 0.9f), far_ = min(reach_height(d, CLOUD_TOP), near_ + 40.0f), dt = (far_ - near_) / 32.0f, depth = 0.0f;
    float layer = smoothstep(0.65f, 1.0f, F.clouds);
    float ceiling = cloud_ceiling(layer, F.clouds);
    float bottom = cloud_start(d, layer);
    int start = max(int((bottom - near_) / dt), 0);
    for (int i = start; i < 32; i++) {
        float3 p = d * (near_ + (float(i) + 0.5f) * dt);
        float h = height_above(p);
        if (h >= ceiling) break;
        depth += cloud_extinction(F, ground + p.xz + F.cloud_shadow_shift, h, true) * dt;
        // exp(-18) rounds to zero even with subnormals in the R16F map.
        if (thick && depth >= 18.0f) return 0.0f;
    }
    float t = reach_height(d, CIRRUS_HEIGHT);
    depth += cirrus_depth(F, ground + d.xz * t + F.cloud_shadow_shift) / max(d.y, 0.12f);
    return exp(-depth);
}

KERNEL(cast_cloud_shadows) {
    float2 ground = ((float2(px) + 0.5f) / CLOUD_SHADOW_SIDE - 0.5f) * CLOUD_SHADOW_WIDTH;
    // Keep the inner loop free of the extra test on sparse days.
    // As in cloud_ceiling, check if a column can reach full cover.
    float through;
    if (F.clouds * 1.2f >= 0.55f) through = ground_shadow(F, ground, true);
    else through = ground_shadow(F, ground, false);
    tex_write(F.cloud_shadow_out, px, float4(through));
}

// In an 8 by 8 block the low pair of bits picks the quadrant. Four consecutive
// parts starting at a multiple of four thus form a single grid of stride four.
// A whole new map has stride one and offset zero.
KERNEL(draw_clouds) {
    uint2 o = uint2(0u);
    for (uint k = 0u; k < 3u; k++) {
        uint two = (push.a >> (2u * k)) & 3u;
        o += uint2((two ^ (two >> 1)) & 1u, two >> 1) << (2u - k);
    }
    uint2 at = px * push.b + o;
    // With the same sky, shift and jitter, this part is already known.
    if (push.c != 0u) { tex_write(F.clouds_out, at, tex_read(F.clouds_new, at)); return; }
    uint rng = random_seed(at, F.frame / 64u, 91u);
    tex_write(F.clouds_out, at, min(cloud_view(F, cloud_direction((float2(at) + 0.5f) / float(CLOUD_MAP_SIDE)), F.cloud_shift_out, random(rng)), float4(60000.0f)));
}
