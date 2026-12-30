// What weather, water and use leave on stone. It depends on the place alone, so it stays where it is when the camera
// moves, and each detail fades out before it gets smaller than a pixel.

float4 dice4(uint h) { return float4(float(h & 255u), float((h >> 8) & 255u), float((h >> 16) & 255u), float(h >> 24)) / 255.0f; }
float4 lattice4(int3 p) { return dice4(hash1(uint(p.x) * 73856093u ^ uint(p.y) * 19349663u ^ uint(p.z) * 83492791u)); }
// Four fields of smooth noise around a half, with one hill for each unit of `p`.
float4 noise4(float3 p) {
    float3 f = floor(p), u = p - f;
    int3 i = int3(f);
    u = u * u * (3.0f - 2.0f * u);
    float4 a = mix(mix(lattice4(i), lattice4(i + int3(1, 0, 0)), u.x), mix(lattice4(i + int3(0, 1, 0)), lattice4(i + int3(1, 1, 0)), u.x), u.y);
    float4 b = mix(mix(lattice4(i + int3(0, 0, 1)), lattice4(i + int3(1, 0, 1)), u.x), mix(lattice4(i + int3(0, 1, 1)), lattice4(i + int3(1, 1, 1)), u.x), u.y);
    return mix(a, b, u.z);
}
// How much of a detail of `size` meters a pixel shows that covers `wide` meters.
float shown(float size, float wide) { return saturate(1.7f - 1.4f * wide / size); }

// The stone that a point of a picture is on. `dice` is the same all over the stone, and `joint` is one between stones.
struct Stone { float4 dice; float joint; };

Stone no_stone() {
    Stone s;
    s.dice = float4(0.5f);
    s.joint = 0.0f;
    return s;
}
// `lod` is that of a picture of one texel.
Stone stone_at(FRAME, uint map, float2 uv, float lod) {
    float2 size = tex_size(F.textures[map].t), tile = floor(uv);
    uint2 at = min(uint2((uv - tile) * size), uint2(size) - 1u);
    float4 x = tex_read(F.textures[map].t, at);
    // See `stones_texture` in `pkg/render/stones.blood`.
    uint number = uint(x.x * 255.0f + 0.5f), home = uint(x.y * 255.0f + 0.5f);
    int2 from_ = int2(tile) - int2(int(home & 3u) - 1, int((home >> 2) & 3u) - 1);
    if ((home & 16u) != 0u) from_.x = 0;
    if ((home & 32u) != 0u) from_.y = 0;
    Stone s;
    s.dice = dice4(hash1(uint(from_.x) * 73856093u ^ uint(from_.y) * 19349663u ^ (number + 1u) * 83492791u));
    s.joint = tex_repeat(F.textures[map].t, uv, max(lod + log2(size.x), 0.0f)).z;
    return s;
}

#define SOOT float3(0.060f, 0.052f, 0.042f)

// The color of a wall at `p`. `below` is the distance down from a ledge, or a large number.
float3 wall_color(FRAME, float3 c, float3 p, float3 n, Stone stone, float wide, float below) {
    float4 broad = noise4(p * 0.33f), patchy = noise4(p * 1.7f + 11.0f), fine = noise4(p * 9.0f + 5.0f);
    float near_ = shown(0.35f, wide), upright = saturate(1.4f - 2.0f * abs(n.y));
    // Broad changes from ocher to gray, and a shade for each stone.
    c *= 1.0f + 0.30f * (broad.x - 0.5f) + 0.20f * (patchy.x - 0.5f) + near_ * 0.36f * (stone.dice.x - 0.5f) + 0.16f * shown(0.1f, wide) * (fine.x - 0.5f);
    float gray = 0.5f + 0.8f * (broad.y - 0.5f) + 0.2f * (patchy.y - 0.5f) + near_ * 0.7f * (stone.dice.y - 0.5f);
    c *= mix(float3(1.09f, 1.00f, 0.88f), float3(0.92f, 1.00f, 1.12f), saturate(gray));
    // Water runs down in narrow columns, which join and split.
    float4 column = noise4((p + 0.05f * (fine.xyz - 0.5f)) * float3(6.0f, 0.5f, 6.0f));
    float thin = shown(0.05f, wide), run = column.x;
    if (thin > 0.0f) run = mix(run, noise4(p * float3(23.0f, 0.9f, 23.0f)).x, 0.45f * thin);
    float runs = mix(0.30f, smoothstep(0.38f, 0.85f, run), shown(0.17f, wide));
    float dirt = 0.16f * smoothstep(0.42f, 0.88f, 0.5f * broad.z + 0.3f * patchy.z + 0.2f * fine.z) + near_ * 0.12f * smoothstep(0.8f, 1.0f, stone.dice.z);
    dirt += upright * (0.16f * runs * smoothstep(0.35f, 0.7f, patchy.w) + exp(-below * 2.2f) * (0.14f + 0.55f * runs * column.y * 1.6f));
    // Dust lies on what is level, and rain that hits the street splashes the foot of a wall.
    dirt += 0.30f * saturate(n.y) * (0.6f + 0.8f * patchy.z) + 0.10f * saturate(-n.y);
    dirt += upright * 0.45f * exp(-max(p.y - F.street, 0.0f) / (0.12f + 0.55f * patchy.w * broad.w));
    dirt += 0.30f * stone.joint;
    return mix(c, SOOT, saturate(dirt));
}
