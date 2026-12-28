// Light that comes to surfaces from other surfaces and from the sky, kept in the world.
//
// Space is divided into cells, whose size grows with the distance from the camera, and each one keeps the mean of thousands of
// rays that left the surface in it. A pixel blends the cells around it, so its light has no noise of its own. Of each cell
// there is the light on its surface, and roughly where that comes from, for normals from textures and for dull reflections.
// After the "world space radiance cache" of Lumen (Wright et al. 2022) and the cells of `cache.h`.

#define PATCH_PROBES 4u
#define PATCH_SMALLEST 0.06f
#define PATCH_GROWTH 0.012f
// Light in the sums is in units of this over the exposure.
#define PATCH_UNIT 4096.0f
#define PATCH_WAY_UNIT 512.0f
#define PATCH_BRIGHTEST 32.0f
// How many rays a cell averages. Where nothing changes its light comes to rest, as if it had been computed ahead.
#define PATCH_LONGEST 32768u
// And how many when the light has just changed.
#define PATCH_STIRRED 384u
// How many rays the quick average has that finds out about changes, and how far off that has to be.
#define PATCH_QUICK 256.0f
#define PATCH_CHANGED 0.15f
// With fewer rays than this a cell leaves a part of its say to larger cells.
#define PATCH_SURE 32.0f

float patch_level(FRAME, float3 p, bool moves) { return log2(max(length(p - F.camera_position) * PATCH_GROWTH / PATCH_SMALLEST, 1.0f)) + (moves ? 2.0f : 0.0f); }
float patch_size(int level) { return PATCH_SMALLEST * exp2(float(level)); }
// How far rays go that look for what is close, for a patch and for the pixels on it.
float patch_reach(FRAME, float3 p) { return 1.5f * max(length(p - F.camera_position) * PATCH_GROWTH, PATCH_SMALLEST); }

uint side_of(float3 n) {
    float3 a = abs(n);
    return a.x > a.y && a.x > a.z ? (n.x > 0.0f ? 0u : 1u) : a.y > a.z ? (n.y > 0.0f ? 2u : 3u) : (n.z > 0.0f ? 4u : 5u);
}
float3 patch_place(float3 p, float3 ng, float size) { return (p + ng * (size * 0.1f)) / size; }

struct PatchKey { uint first, key; };
PatchKey patch_key(FRAME, int3 at, int level, uint side) {
    uint h = hash_combine(hash_combine(hash_combine(uint(at.x), uint(at.y)), uint(at.z)), uint(level) * 8u + side);
    PatchKey k;
    k.first = h & (F.patch_count - 1u) & ~(PATCH_PROBES - 1u);
    k.key = max(hash1(h ^ 0x5bd1e995u ^ uint(at.x) * 73856093u ^ uint(at.z) * 19349663u), 1u);
    return k;
}
uint patch_find(FRAME, PatchKey k) {
    for (uint i = 0u; i < PATCH_PROBES; i++) if (F.patch_keys[k.first + i] == k.key) return k.first + i;
    return NO_HIT;
}
uint patch_claim(FRAME, float3 p, float3 ng, int level) {
    PatchKey k = patch_key(F, int3(floor(patch_place(p, ng, patch_size(level)))), level, side_of(ng));
    for (uint i = 0u; i < PATCH_PROBES; i++) if (atomic_get(F.patch_keys[k.first + i]) == k.key) return k.first + i;
    for (uint i = 0u; i < PATCH_PROBES; i++) {
        uint key = atomic_claim(F.patch_keys[k.first + i], 0u, k.key);
        if (key == 0u || key == k.key) return k.first + i;
    }
    return NO_HIT;
}

// `light` is what arrives on a white surface over pi, `shine` what a dull mirror shows, `open` the mean share of short rays that
// meet nothing, and `known` how sure all that is.
struct Bounced { float3 light, shine; float open, known; };

Bounced patches_of(FRAME, float3 p, float3 ng, float3 n, float3 to, float rough, int level) {
    Bounced b;
    b.light = b.shine = float3(0.0f);
    b.open = b.known = 0.0f;
    float size = patch_size(level), found = 0.0f, sure = 0.0f, bend = mix(1.1f, 0.667f, rough);
    uint side = side_of(ng), axis = side >> 1;
    float3 q = patch_place(p, ng, size), f = q - 0.5f, base = floor(f), u = f - base;
    // A surface along the axes is in one layer of cells only.
    bool flat_ = abs(ng[axis]) > 0.985f;
    float layer = floor(q[axis]);
    for (uint i = 0u; i < 8u; i++) {
        float3 o = float3(float(i & 1u), float((i >> 1) & 1u), float(i >> 2)), c = base + o, w3 = 1.0f - u + o * (2.0f * u - 1.0f);
        if (flat_) {
            if (c[axis] != layer) continue;
            w3[axis] = 1.0f;
        }
        float w = w3.x * w3.y * w3.z;
        if (w < 0.004f) continue;
        uint at = patch_find(F, patch_key(F, int3(c), level, side));
        if (at == NO_HIT) continue;
        Patch s = F.patches[at];
        float count = float(s.count & 0xffffu);
        if (count < 1.0f) continue;
        float k = w * count / (count + PATCH_SURE);
        float3 way = float3(s.way) / max(s.around, 1e-9f);
        way *= min(2.5f / max(length(way), 1e-4f), 1.0f);
        float own = 1.0f / max(1.0f + 0.667f * dot(way, unpack_direction(s.n)), 0.3f);
        b.light += float3(s.light) * (k * clamp((1.0f + 0.667f * dot(way, n)) * own, 0.1f, 2.0f));
        b.shine += float3(s.light) * (k * clamp((1.0f + bend * dot(way, to)) * own, 0.05f, 3.0f));
        b.open += s.open * k;
        found += w;
        sure += k;
    }
    if (sure <= 0.0f) return b;
    b.light /= sure;
    b.shine /= sure;
    b.open /= sure;
    b.known = sure / found * saturate(found * 8.0f);
    return b;
}

void add_bounced(INOUT(Bounced) all, Bounced b, float w) {
    w *= b.known;
    all.light += b.light * w;
    all.shine += b.shine * w;
    all.open += b.open * w;
    all.known += w;
}

// Blends two sizes of cells, so that no line shows where one takes over from the other.
Bounced bounced_at(FRAME, float3 p, float3 ng, float3 n, float3 to, float rough, bool moves) {
    float l = patch_level(F, p, moves);
    int level = int(floor(l));
    float more = smoothstep(0.6f, 1.0f, l - float(level));
    Bounced all, a = patches_of(F, p, ng, n, to, rough, level);
    all.light = all.shine = float3(0.0f);
    all.open = all.known = 0.0f;
    add_bounced(all, a, 1.0f - more);
    more += (1.0f - more) * (1.0f - a.known);
    if (more > 0.03f) add_bounced(all, patches_of(F, p, ng, n, to, rough, level + 1), more);
    if (all.known < 0.3f) add_bounced(all, patches_of(F, p, ng, n, to, rough, level + 3), 0.3f - all.known);
    float k = 1.0f / max(all.known, 1e-6f);
    all.light *= k;
    all.shine *= k;
    all.open = all.known > 0.0f ? all.open * k : 1.0f;
    return all;
}
