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
// Cloth that lies on a lamp gets far more light than anything that is seen, and passes some of it on. Cells of cloth, which have an odd key, take so many
// times more, in units as many times larger.
#define CLOTH_BRIGHTER 16.0f
float cell_unit(uint key) { return (key & 1u) != 0u ? CELL_UNIT / CLOTH_BRIGHTER : CELL_UNIT; }
// Samples are counted in so many parts. Cloth on a lamp may get more light than a sum takes at a high exposure, and so does each of its samples. One that is
// too bright then has as many fewer parts, which leaves the mean of such samples as it is.
#define SAMPLE_PARTS 256u
// A cell of cloth takes no more samples than this at a time, and the sums have room for them.
#define CLOTH_SAMPLES 8192u

// Cells grow in steps with the distance from the camera, which `blur` spreads.
int cell_level(FRAME, float3 p, float blur) {
    return max(0, int(floor(log2(max(length(p - F.camera_position) * CELL_GROWTH / CELL_SMALLEST, 1.0f)) + blur)));
}
float cell_size(int level) { return CELL_SMALLEST * exp2(float(level)); }

struct CellPlace { uint slot; uint key; float size; };

// Thin cloth passes light on, so what lies behind it in the same cell has other light: more layers, or the wall behind a curtain. Cells of cloth
// therefore belong to one `layer`, a number from 1 to 254 for the thing that is made of it and the side of it, and are so many times flatter than others.
// For all else it is 0.
#define CLOTH_FLATTER 8
uint cloth_layer(uint instance, bool back) { return 1u + (instance % 127u) * 2u + (back ? 1u : 0u); }
// The one of the other side.
uint layer_behind(uint layer) { return layer == 0u ? 0u : ((layer - 1u) ^ 1u) + 1u; }
// Which side of thin cloth something is on, 1 or 2, and 0 for all else.
uint cloth_face(uint layer) { return layer == 0u ? 0u : 1u + ((layer - 1u) & 1u); }
uint face_behind(uint face) { return face == 0u ? 0u : 3u - face; }

CellPlace cell_place(FRAME, float3 p, float3 n, uint layer, float3 u) {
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
    if (layer != 0u) h = hash_combine(h, layer * uint(CLOTH_FLATTER) + (uint(int(floor(p[side / 2u] / c.size * float(CLOTH_FLATTER)))) & uint(CLOTH_FLATTER - 1)));
    c.slot = h & (F.cache_size - 1u);
    c.key = max(hash1(h ^ 0x5bd1e995u ^ uint(at.x) * 73856093u ^ uint(at.z) * 19349663u) & ~1u, 2u) | (layer != 0u ? 1u : 0u);
    return c;
}

// Cells that were given up leave empty places in front of others, so all of a key's places count.
uint cache_probe(FRAME, CellPlace c, OUT(uint) vacant) {
    vacant = CACHE_PROBES;
    for (uint i = 0u; i < CACHE_PROBES; i++) {
        uint at = (c.slot + i) & (F.cache_size - 1u);
        uint key = F.cache_keys[at];
        if (key == c.key) return at;
        if (key == 0u) vacant = min(vacant, i);
    }
    return NO_HIT;
}
uint cache_find(FRAME, CellPlace c) {
    uint unused;
    return cache_probe(F, c, unused);
}
uint cache_claim(FRAME, CellPlace c) {
    // Only cache_resolve frees cells. Skip the occupied prefix, and
    // try the first vacancy even if another ray might have got there.
    uint first;
    uint known = cache_probe(F, c, first);
    if (known != NO_HIT) return known;
    for (uint i = first; i < CACHE_PROBES; i++) {
        uint at = (c.slot + i) & (F.cache_size - 1u);
        uint key = atomic_claim(F.cache_keys[at], 0u, c.key);
        if (key == 0u || key == c.key) return at;
    }
    return NO_HIT;
}

// How many times brighter a cell was before its light changed a moment ago, as a power of two.
float cell_fell(uint count) { return (count >> 24) == 0u ? 0.0f : (float(count >> 24) - 128.0f) / 16.0f; }
uint pack_fell(float fell) { return abs(fell) < 0.03f ? 0u : uint(clamp(fell * 16.0f + 128.5f, 1.0f, 255.0f)) << 24; }

// `all` is the light on a white surface at `p`, over pi. Fails where too little is known, and close to the ray's origin,
// where a cell is coarser than what it lights. The other two leave out the lamps that are apart. `apart` is what comes from those by way of
// other surfaces, or -1 where that is not known.
// `changed` is how much light is gone from there since a moment ago, and how much is new.
bool cache_light_changed(FRAME, float3 p, float3 n, uint layer, float t, INOUT(uint) rng, OUT(float3) all, OUT(float3) sunless, OUT(float3) apart, OUT(float2) changed) {
    CellPlace c = cell_place(F, p, n, layer, float3(random2(rng), random(rng)));
    all = sunless = apart = float3(0.0f);
    changed = float2(0.0f);
    if (t < c.size * 1.5f) return false;
    uint at = cache_find(F, c);
    if (at == NO_HIT) return false;
    Cell cell = F.cells[at];
    if ((cell.count & 0xffffu) < 4u) return false;
    all = cell.light;
    sunless = cell.sunless;
    if (lamps_apart(F)) apart = F.cells_apart[at].known < 1.0f ? float3(-1.0f) : float3(F.cells_apart[at].light);
    float now = luminance(all), before = now * exp2(cell_fell(cell.count));
    changed = float2(max(before - now, 0.0f), max(now - before, 0.0f));
    return true;
}
// `changed` is what no longer comes to `p` from other surfaces since lamps changed, and what is new there. Returns both with what
// the lamps themselves changed.
float2 cache_add_changed(FRAME, float3 p, float3 n, uint layer, float3 all, float3 sunless, float3 apart, float2 changed, INOUT(uint) rng) {
    CellPlace c = cell_place(F, p, n, layer, float3(random2(rng), random(rng)));
    uint at = cache_claim(F, c);
    if (at == NO_HIT) return changed;
    float k = F.state[0].exposure * cell_unit(c.key), most = CELL_BRIGHTEST * CELL_UNIT;
    uint parts = SAMPLE_PARTS;
    if (layer != 0u) {
        if (F.sums[at].count >= CLOTH_SAMPLES * SAMPLE_PARTS) return changed;
        float bright = max3(all) * k;
        if (bright > most) {
            parts = max(uint(float(SAMPLE_PARTS) * most / bright), 1u);
            k *= float(parts) / float(SAMPLE_PARTS);
        }
    }
    // Rounded by chance. Up from one half, light that only goes from cell to cell would stay for ever.
    float up = random(rng);
    uint3 a = uint3(min(all * k, float3(most)) + up), s = uint3(min(sunless * k, float3(most)) + up);
    if ((a.x | a.y | a.z) != 0u) {
        atomic_add(F.sums[at].r, a.x);
        atomic_add(F.sums[at].g, a.y);
        atomic_add(F.sums[at].b, a.z);
    }
    // Most samples without direct sun round to the same two colors.
    // Subtract after rounding so unsigned subtraction in cache_resolve
    // recovers the exact sum, even across wraparound.
    uint3 d = a - s;
    if ((d.x | d.y | d.z) != 0u) {
        atomic_add(F.sums[at].dr, d.x);
        atomic_add(F.sums[at].dg, d.y);
        atomic_add(F.sums[at].db, d.z);
    }
    if (lamps_apart(F)) {
        uint3 o = uint3(min(apart * k, float3(most)) + up);
        if ((o.x | o.y | o.z) != 0u) {
            atomic_add(F.sums_apart[at].r, o.x);
            atomic_add(F.sums_apart[at].g, o.y);
            atomic_add(F.sums_apart[at].b, o.z);
        }
    }
    atomic_add(F.sums[at].count, parts);
    if (lamps_changed(F)) changed += light_changed(F, p, n, int((F.cells[at].count >> 16) & 0xffu));
    if (changed.x + changed.y > 0.0f) atomic_add(F.sums[at].changed, uint(float(parts) * (255.0f / float(SAMPLE_PARTS)) * share_changed_in(luminance(all), changed)));
    return changed;
}
void cache_add(FRAME, float3 p, float3 n, uint layer, float3 all, float3 sunless, float3 apart, INOUT(uint) rng) { cache_add_changed(F, p, n, layer, all, sunless, apart, float2(0.0f), rng); }
