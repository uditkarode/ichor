#define PI 3.14159265358979f
#define INV_PI 0.318309886183791f
#define TAU 6.28318530717959f

float sq(float x) { return x * x; }
float pow5(float x) { float y = x * x; return y * y * x; }
float luminance(float3 c) { return dot(c, float3(0.2126f, 0.7152f, 0.0722f)); }
float max3(float3 v) { return max(v.x, max(v.y, v.z)); }
float3 finite_or_zero(float3 v) { return (all(v >= 0.0f) && all(v < 1e18f)) ? v : float3(0.0f); }
float3 finite_or_same(float3 v, float3 other) { return all(abs(v) < 1e18f) ? v : other; }

// Cigolle et al. 2014: a unit vector from two signed 16 bit fractions on an octahedron.
float2 snorm16x2(uint p) {
    int2 i = int2(int(p << 16) >> 16, int(p) >> 16);
    return max(float2(i) / 32767.0f, float2(-1.0f));
}
float3 octahedron_direction(float2 e) {
    float3 v = float3(e.x, e.y, 1.0f - abs(e.x) - abs(e.y));
    float t = max(-v.z, 0.0f);
    v.x += v.x >= 0.0f ? -t : t;
    v.y += v.y >= 0.0f ? -t : t;
    return normalize(v);
}
float2 direction_octahedron(float3 n) {
    float2 p = n.xy / (abs(n.x) + abs(n.y) + abs(n.z));
    if (n.z >= 0.0f) return p;
    return float2((1.0f - abs(p.y)) * (p.x >= 0.0f ? 1.0f : -1.0f), (1.0f - abs(p.x)) * (p.y >= 0.0f ? 1.0f : -1.0f));
}
uint pack_direction(float3 n) {
    int2 i = int2(round(clamp(direction_octahedron(n), float2(-1.0f), float2(1.0f)) * 32767.0f));
    return (uint(i.x) & 0xffffu) | (uint(i.y) << 16);
}
float3 unpack_direction(uint p) { return octahedron_direction(snorm16x2(p)); }

// Duff et al. 2017, "Building an Orthonormal Basis, Revisited".
void basis(float3 n, OUT(float3) t, OUT(float3) b) {
    float s = n.z >= 0.0f ? 1.0f : -1.0f;
    float a = -1.0f / (s + n.z);
    float c = n.x * n.y * a;
    t = float3(1.0f + s * n.x * n.x * a, s * c, -s * n.x);
    b = float3(c, s + n.y * n.y * a, -n.y);
}
float3 to_local(float3 v, float3 t, float3 b, float3 n) { return float3(dot(v, t), dot(v, b), dot(v, n)); }
float3 to_world(float3 v, float3 t, float3 b, float3 n) { return t * v.x + b * v.y + n * v.z; }

// Wächter and Binder, Ray Tracing Gems chapter 6: moves a point off its surface by an amount that grows with the point's
// distance from the origin, so a ray that begins there does not hit the same surface again.
float3 offset_origin(float3 p, float3 n) {
    int3 of = int3(256.0f * n);
    float3 far_ = float3(
        asfloat(asint(p.x) + (p.x < 0.0f ? -of.x : of.x)),
        asfloat(asint(p.y) + (p.y < 0.0f ? -of.y : of.y)),
        asfloat(asint(p.z) + (p.z < 0.0f ? -of.z : of.z)));
    float3 near_ = p + n * (1.0f / 65536.0f);
    return float3(abs(p.x) < 0.03125f ? near_.x : far_.x, abs(p.y) < 0.03125f ? near_.y : far_.y, abs(p.z) < 0.03125f ? near_.z : far_.z);
}

// O'Neill 2014, PCG.
uint hash1(uint x) {
    uint s = x * 747796405u + 2891336453u;
    uint w = ((s >> ((s >> 28) + 4u)) ^ s) * 277803737u;
    return (w >> 22) ^ w;
}
uint hash_combine(uint a, uint b) { return hash1(a ^ (b + 0x9e3779b9u + (a << 6) + (a >> 2))); }
uint random_seed(uint2 p, uint frame, uint salt) { return hash1(p.x + hash1(p.y + hash1(frame + hash1(salt)))); }
float random(INOUT(uint) rng) {
    rng = rng * 747796405u + 2891336453u;
    uint w = ((rng >> ((rng >> 28) + 4u)) ^ rng) * 277803737u;
    return float(((w >> 22) ^ w) >> 8) * (1.0f / 16777216.0f);
}
// Two numbers for each frame that fill the square between 0 and 1 evenly over time, from another place in it for each pixel:
// the steps of Roberts 2018, "The Unreasonable Effectiveness of Quasirandom Sequences".
float2 steady2(uint2 p, uint frame, uint salt) {
    uint a = random_seed(p, 0u, salt), b = hash1(a);
    return float2(float((a + frame * 3242174889u) >> 8), float((b + frame * 2447445414u) >> 8)) * (1.0f / 16777216.0f);
}
float2 random2(INOUT(uint) rng) { float a = random(rng); return float2(a, random(rng)); }

float2 sample_disk(float2 u) {
    float r = sqrt(u.x), phi = TAU * u.y;
    return float2(r * cos(phi), r * sin(phi));
}
float3 sample_cosine(float2 u) {
    float2 d = sample_disk(u);
    return float3(d, sqrt(max(0.0f, 1.0f - u.x)));
}
// A direction within the cone of half angle acos(cos_max) around z.
float3 sample_cone(float2 u, float cos_max) {
    float z = 1.0f - u.x * (1.0f - cos_max), r = sqrt(max(0.0f, 1.0f - z * z)), phi = TAU * u.y;
    return float3(r * cos(phi), r * sin(phi), z);
}
float mis(float a, float b) { float x = a * a, y = b * b; return x / max(x + y, 1e-20f); }

// Three positive numbers in 32 bits: nine bits each and a shared exponent.
uint pack_light(float3 c) {
    c = clamp(c, float3(0.0f), float3(65408.0f));
    float m = max(max3(c), 1.52587890625e-5f);
    int e = max(-16, int(floor(log2(m)))) + 16;
    float scale = exp2(float(24 - e));
    if (uint(floor(m * scale + 0.5f)) == 512u) { scale *= 0.5f; e++; }
    uint3 v = uint3(floor(c * scale + 0.5f));
    return v.x | (v.y << 9) | (v.z << 18) | (uint(e) << 27);
}
float3 unpack_light(uint p) { return float3(float(p & 511u), float((p >> 9) & 511u), float((p >> 18) & 511u)) * exp2(float(int(p >> 27) - 24)); }
// The same for numbers of any sign, with eight bits each. `u` picks one of the two nearest steps, so that averages stay right.
uint pack_signed_light(float3 c, float u) {
    c = clamp(c, float3(-32000.0f), float3(32000.0f));
    int e = clamp(int(floor(log2(max(max3(abs(c)), 1e-12f)))) + 17, 0, 31);
    float scale = exp2(float(24 - e));
    uint3 v = uint3(clamp(floor(abs(c) * scale + u), float3(0.0f), float3(255.0f)));
    return v.x | (v.y << 9) | (v.z << 18) | (uint(e) << 27) | (c.x < 0.0f ? 0x100u : 0u) | (c.y < 0.0f ? 0x20000u : 0u) | (c.z < 0.0f ? 0x4000000u : 0u);
}
float3 unpack_signed_light(uint p) {
    float3 v = float3(float(p & 255u), float((p >> 9) & 255u), float((p >> 18) & 255u)) * exp2(float(int(p >> 27) - 24));
    return float3((p & 0x100u) != 0u ? -v.x : v.x, (p & 0x20000u) != 0u ? -v.y : v.y, (p & 0x4000000u) != 0u ? -v.z : v.z);
}

// Colors between 0 and 1, with more steps for dark ones, and one byte beside them.
uint pack_color(float3 c, float a) {
    uint4 v = uint4(round(float4(sqrt(saturate(c)), saturate(a)) * 255.0f));
    return v.x | (v.y << 8) | (v.z << 16) | (v.w << 24);
}
float4 unpack_color(uint p) {
    float4 v = float4(float(p & 255u), float((p >> 8) & 255u), float((p >> 16) & 255u), float(p >> 24)) / 255.0f;
    return float4(v.xyz * v.xyz, v.w);
}
