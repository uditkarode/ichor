// The light cache: a hash table over cells of space, which holds the light that arrives at the surfaces in them.
//
// Paths that end in the cache carry light of any number of bounces. The idea is that of Binder et al. 2018, "Fast Path
// Space Filtering by Jittered Spatial Hashing", and of NVIDIA's SHaRC.

#define CACHE_PROBES 8u
#define CELL_SMALLEST 0.1f
#define CELL_GROWTH 0.02f
// Light in the sums is in units of this over the exposure.
#define CELL_UNIT 1024.0f
#define CELL_BRIGHTEST 256.0f

// Cells grow in steps with the distance from the camera, which `blur` spreads.
int cell_level(FRAME, float3 p, float blur) {
    return max(0, int(floor(log2(max(length(p - F.camera_position) * CELL_GROWTH / CELL_SMALLEST, 1.0f)) + blur)));
}
float cell_size(int level) { return CELL_SMALLEST * exp2(float(level)); }

struct CellPlace { uint slot; uint key; float size; };

CellPlace cell_place(FRAME, float3 p, float3 n, float3 u) {
    int level = cell_level(F, p, u.z);
    CellPlace c;
    c.size = cell_size(level);
    // Moving the point along its surface blends neighboring cells.
    float3 t, b;
    basis(n, t, b);
    p += (t * (u.x - 0.5f) + b * (u.y - 0.5f)) * c.size;
    int3 at = int3(floor((p + n * c.size * 0.1f) / c.size));
    float3 a = abs(n);
    uint side = a.x > a.y && a.x > a.z ? (n.x > 0.0f ? 0u : 1u) : a.y > a.z ? (n.y > 0.0f ? 2u : 3u) : (n.z > 0.0f ? 4u : 5u);
    uint h = hash_combine(hash_combine(hash_combine(uint(at.x), uint(at.y)), uint(at.z)), uint(level) * 8u + side);
    c.slot = h & (F.cache_size - 1u);
    c.key = max(hash1(h ^ 0x5bd1e995u ^ uint(at.x) * 73856093u ^ uint(at.z) * 19349663u), 1u);
    return c;
}

// Cells that were given up leave empty places in front of others, so all of a key's places count.
uint cache_find(FRAME, CellPlace c) {
    for (uint i = 0u; i < CACHE_PROBES; i++) {
        uint at = (c.slot + i) & (F.cache_size - 1u);
        if (F.cells[at].key == c.key) return at;
    }
    return NO_HIT;
}
uint cache_claim(FRAME, CellPlace c) {
    uint known = cache_find(F, c);
    if (known != NO_HIT) return known;
    for (uint i = 0u; i < CACHE_PROBES; i++) {
        uint at = (c.slot + i) & (F.cache_size - 1u), key = atomic_get(F.cells[at].key);
        if (key == 0u) key = atomic_claim(F.cells[at].key, 0u, c.key);
        if (key == 0u || key == c.key) return at;
    }
    return NO_HIT;
}

// How many times brighter a cell was before its light changed a moment ago, as a power of two.
float cell_fell(Cell c) { return (c.count >> 24) == 0u ? 0.0f : (float(c.count >> 24) - 128.0f) / 16.0f; }
uint pack_fell(float fell) { return abs(fell) < 0.03f ? 0u : uint(clamp(fell * 16.0f + 128.5f, 1.0f, 255.0f)) << 24; }

// `all` is the light on a white surface at `p`, over pi. Fails where too little is known, and close to the ray's origin,
// where a cell is coarser than what it lights. `apart` is the light of the lamps that are apart, which the other two leave out, or -1
// where that is not known.
// `changed` is how much light is gone from there since a moment ago, and how much is new.
bool cache_light_changed(FRAME, float3 p, float3 n, float t, INOUT(uint) rng, OUT(float3) all, OUT(float3) sunless, OUT(float3) apart, OUT(float2) changed) {
    CellPlace c = cell_place(F, p, n, float3(random2(rng), random(rng)));
    all = sunless = apart = float3(0.0f);
    changed = float2(0.0f);
    if (t < c.size * 1.5f) return false;
    uint at = cache_find(F, c);
    if (at == NO_HIT) return false;
    Cell cell = F.cells[at];
    if ((cell.count & 0xffffu) < 4u) return false;
    all = cell.light;
    sunless = cell.sunless;
    if (lamps_apart(F)) apart = cell.apart_known < 1.0f ? float3(-1.0f) : float3(cell.apart);
    float now = luminance(all), before = now * exp2(cell_fell(cell));
    changed = float2(max(before - now, 0.0f), max(now - before, 0.0f));
    return true;
}
// The light of all lamps together.
bool cache_light(FRAME, float3 p, float3 n, float t, INOUT(uint) rng, OUT(float3) all, OUT(float3) sunless) {
    float3 apart;
    float2 changed;
    if (!cache_light_changed(F, p, n, t, rng, all, sunless, apart, changed)) return false;
    all += max(apart, float3(0.0f));
    sunless += max(apart, float3(0.0f));
    return true;
}

// `changed` is what no longer comes to `p` from other surfaces since lamps changed, and what is new there. Returns both with what
// the lamps themselves changed.
float2 cache_add_changed(FRAME, float3 p, float3 n, float3 all, float3 sunless, float3 apart, float2 changed, INOUT(uint) rng) {
    uint at = cache_claim(F, cell_place(F, p, n, float3(random2(rng), random(rng))));
    if (at == NO_HIT) return changed;
    float k = F.state[0].exposure;
    // Rounded by chance. Up from one half, light that only goes from cell to cell would stay for ever.
    float up = random(rng);
    uint3 a = uint3(min(all * k, float3(CELL_BRIGHTEST)) * CELL_UNIT + up), s = uint3(min(sunless * k, float3(CELL_BRIGHTEST)) * CELL_UNIT + up);
    atomic_add(F.sums[at].r, a.x);
    atomic_add(F.sums[at].g, a.y);
    atomic_add(F.sums[at].b, a.z);
    atomic_add(F.sums[at].sr, s.x);
    atomic_add(F.sums[at].sg, s.y);
    atomic_add(F.sums[at].sb, s.z);
    if (lamps_apart(F)) {
        uint3 o = uint3(min(apart * k, float3(CELL_BRIGHTEST)) * CELL_UNIT + up);
        atomic_add(F.sums[at].ar, o.x);
        atomic_add(F.sums[at].ag, o.y);
        atomic_add(F.sums[at].ab, o.z);
    }
    atomic_add(F.sums[at].count, 1u);
    if (lamps_changed(F)) changed += light_changed(F, p, n, int((F.cells[at].count >> 16) & 0xffu));
    if (changed.x + changed.y > 0.0f) atomic_add(F.sums[at].changed, uint(255.0f * share_changed_in(luminance(all), changed)));
    return changed;
}
void cache_add(FRAME, float3 p, float3 n, float3 all, float3 sunless, float3 apart, INOUT(uint) rng) { cache_add_changed(F, p, n, all, sunless, apart, float2(0.0f), rng); }
