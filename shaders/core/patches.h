// Light that comes to surfaces from other surfaces and from the sky, kept in the world.
//
// Space is divided into cells, whose size grows with the distance from the camera, and each one keeps the mean of thousands of
// rays that left the surface in it. A pixel blends the cells around it, so its light has no noise of its own. Of each cell
// there is the light on its surface, and roughly where that comes from, for normals from textures and for dull reflections.
// After the "world space radiance cache" of Lumen (Wright et al. 2022) and the cells of `cache.h`.
//
// Each cell has a second place, `F.patch_spots`, for what comes from lamps that are apart by way of other surfaces: see
// `spots.h`. It is added up anew in each frame, and `F.patches_apart` holds what that needs.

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
// How many rays the share of the spots averages, and how many more with each frame in which no lamp moves.
#define PATCH_APART 512u
#define PATCH_CALMS 64u
// A cell without rays for this many frames may lose its place to a new one.
#define PATCH_SPARE 4u
// How many rays the averages have that find out about changes, and how far off they have to be: a share of the light, and by how much
// more than the spread of single rays explains. The first finds large changes soon, the second one small ones.
#define PATCH_QUICK 256.0f
#define PATCH_MIDDLE 2048.0f
#define PATCH_CHANGED 0.15f
#define PATCH_BEYOND 4.5f
// A cell with more rays than the first number shows a change over time, and at most over as many frames as the second.
#define PATCH_SETTLED 128.0f
#define PATCH_EASES 16.0f
// With fewer rays than this a cell leaves a part of its say to larger cells.
#define PATCH_SURE 32.0f
// A surface belongs to the cells of the axis that it faces most. Where a second axis is this close to that, both blend.
#define PATCH_TURNS 0.35f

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
// Both sides of thin cloth have cells of their own, since where it folds they face the same way: `face` is as `cloth_face` has it.
PatchKey patch_key(FRAME, int3 at, int level, uint side, uint face) {
    uint h = hash_combine(hash_combine(hash_combine(uint(at.x), uint(at.y)), uint(at.z)), uint(level) * 8u + side + face * 1024u);
    PatchKey k;
    k.first = h & (F.patch_count - 1u) & ~(PATCH_PROBES - 1u);
    k.key = max(hash1(h ^ 0x5bd1e995u ^ uint(at.x) * 73856093u ^ uint(at.z) * 19349663u), 1u);
    return k;
}
uint patch_find(FRAME, PatchKey k) {
    for (uint i = 0u; i < PATCH_PROBES; i++) if (F.patch_keys[k.first + i] == k.key) return k.first + i;
    return NO_HIT;
}
uint patch_claim(FRAME, float3 p, float3 ng, uint face, int level) {
    PatchKey k = patch_key(F, int3(floor(patch_place(p, ng, patch_size(level)))), level, side_of(ng), face);
    for (uint i = 0u; i < PATCH_PROBES; i++) if (atomic_get(F.patch_keys[k.first + i]) == k.key) return k.first + i;
    for (uint i = 0u; i < PATCH_PROBES; i++) {
        uint key = atomic_claim(F.patch_keys[k.first + i], 0u, k.key);
        if (key == 0u || key == k.key) return k.first + i;
    }
    // The cell that has been out of sight for the longest time makes room.
    uint at = NO_HIT, longest = PATCH_SPARE;
    for (uint i = 0u; i < PATCH_PROBES; i++) {
        uint age = F.patches[k.first + i].count >> 16;
        if (age >= longest) { longest = age; at = k.first + i; }
    }
    if (at == NO_HIT) return NO_HIT;
    uint before = atomic_get(F.patch_keys[at]);
    if (before == k.key) return at;
    uint found = atomic_claim(F.patch_keys[at], before, k.key);
    if (found != before) return found == k.key ? at : NO_HIT;
    F.patches[at].count = 0u;
    if (has_apart_tables(F)) F.patch_spots[at].count = 0u;
    return at;
}
// The middle of a cell on the plane of a surface in it, or the point `p` of the surface where something is in between.
float3 patch_middle(FRAME, float3 p, float3 ng, int level) {
    float size = patch_size(level);
    float3 middle = (floor(patch_place(p, ng, size)) + 0.5f) * size, from_ = offset_origin(p, ng);
    middle -= ng * dot(middle - p, ng);
    float far_ = length(middle - p);
    return far_ < 1e-4f || trace_open(F, from_, (middle - p) / far_, far_) ? middle : p;
}

// `light` is what arrives on a white surface over pi, `shine` what a dull mirror shows, `open` the mean share of short rays to where the
// light comes from that meet nothing, and `known` how sure all that is. `way` over `much` is the mean way of the light.
struct Bounced { float3 light, shine, way; float much, open, known; };
// The same for the light of most lamps, the sun and the sky, and for that of the lamps that are apart.
struct BouncedBoth { Bounced most, apart; };

// Where the light on a surface comes from: the share of it that comes from all sides alike, and the way that the rest comes from.
struct LitFrom { float even_; float3 way; };
// `mean` is the mean way of light over a surface that faces `ng`, where each direction counts the same. That of light from all sides is half
// of the normal.
LitFrom lit_from(float3 mean, float3 ng) {
    float b = 2.0f - dot(mean, ng), c = 1.0f - min(dot(mean, mean), 1.0f), a = saturate((b - sqrt(max(b * b - 3.0f * c, 0.0f))) / 1.5f);
    float3 rest = mean - ng * (0.5f * a);
    float far_ = length(rest);
    LitFrom f;
    f.way = far_ > 1e-3f ? rest / far_ : ng;
    float directed = (1.0f - a) * max(dot(f.way, ng), 0.0f);
    f.even_ = 0.5f * a / max(0.5f * a + directed, 1e-6f);
    return f;
}
// The rest is taken to come from a cone with this cosine, as from the sky over a street.
#define LIT_CONE 0.77f
// A way that light comes from, as often as it brings light, and how much more often that is than by the cosine alone.
float3 lit_way(LitFrom f, float3 ng, float2 u, float pick) {
    float3 t, b;
    if (pick >= f.even_) {
        basis(f.way, t, b);
        float3 d = to_world(sample_cone(u, LIT_CONE), t, b, f.way);
        if (dot(d, ng) > 0.02f) return d;
    }
    basis(ng, t, b);
    return to_world(sample_cosine(u), t, b, ng);
}
float lit_more(LitFrom f, float3 ng, float3 d) {
    return f.even_ + (dot(d, f.way) > LIT_CONE ? min((1.0f - f.even_) * 0.5f / ((1.0f - LIT_CONE) * max(dot(d, ng), 0.02f)), 8.0f) : 0.0f);
}
// How much light arrives from that cone, for the cosine `c` between its middle and the surface, which may hide a part of it.
float lit_cone(float c) {
    float wide = sqrt(1.0f - LIT_CONE * LIT_CONE);
    return c > wide ? c : sq(max(c + wide, 0.0f)) / (4.0f * wide);
}
// How much more light arrives where the relief of a texture turns the surface from `ng` to `n`.
float lit_turned(LitFrom f, float3 ng, float3 n) {
    return f.even_ * (0.5f + 0.5f * dot(n, ng)) + (1.0f - f.even_) * min(lit_cone(dot(n, f.way)) / max(lit_cone(dot(ng, f.way)), 1e-3f), 4.0f);
}

Bounced no_bounced() {
    Bounced b;
    b.light = b.shine = b.way = float3(0.0f);
    b.much = b.open = b.known = 0.0f;
    return b;
}
// Adds what a cell has, with the weight `w`. `known` adds up the weights until all cells are in.
void add_patch(INOUT(Bounced) b, Patch s, float w, float3 n, float3 to, float bend) {
    // A few rays to a bright lamp can dominate an otherwise dark wall. Where the
    // relative variance is high, trust the larger cells until the fine ones converge.
    float count = float(s.count & 0xffffu), mean = luminance(float3(s.light));
    float noise = min(s.spread / max(mean * mean, 1e-12f), 32.0f);
    float k = w * count / (count + PATCH_SURE * (1.0f + noise));
    if (k <= 0.0f) return;
    float3 way = float3(s.way) / max(s.around, 1e-9f);
    float much = luminance(float3(s.light)) * s.shown * k;
    b.way += way * (much / 3.0f);
    b.much += much;
    way *= min(2.5f / max(length(way), 1e-4f), 1.0f);
    float own = 1.0f / max(1.0f + 0.667f * dot(way, unpack_direction(s.n)), 0.3f);
    float3 light = float3(s.light) * s.shown;
    b.light += light * (k * clamp((1.0f + 0.667f * dot(way, n)) * own, 0.1f, 2.0f));
    b.shine += light * (k * clamp((1.0f + bend * dot(way, to)) * own, 0.05f, 3.0f));
    b.open += s.open * k;
    b.known += k;
}
// The second light is recomputed each frame. It has no history or openness of its own.
void add_spot_patch(INOUT(Bounced) b, PatchSpot s, uint normal, float w, float3 n, float3 to, float bend) {
    Patch p;
    p.light = s.light;
    p.around = s.around;
    p.way = s.way;
    p.n = normal;
    p.count = s.count;
    p.shown = 1.0f;
    p.open = p.quick = p.middle = p.spread = 0.0f;
    p.taken = 0u;
    add_patch(b, p, w, n, to, bend);
}
void settle_bounced(INOUT(Bounced) b, float found) {
    if (b.known <= 0.0f) return;
    float k = 1.0f / b.known;
    b.light *= k;
    b.shine *= k;
    b.way *= k;
    b.much *= k;
    b.open *= k;
    b.known = b.known / found * saturate(found * 8.0f);
}

BouncedBoth patches_of(FRAME, float3 p, float3 ng, uint face, float3 n, float3 to, float rough, int level) {
    BouncedBoth b;
    b.most = b.apart = no_bounced();
    bool both = lamps_apart(F);
    float size = patch_size(level), found = 0.0f, bend = mix(1.1f, 0.667f, rough);
    float3 q = patch_place(p, ng, size), f = q - 0.5f, base = floor(f), u = f - base, faces = abs(ng);
    faces = saturate((faces - max3(faces)) / PATCH_TURNS + 1.0f);
    faces /= faces.x + faces.y + faces.z;
    // Process the first contributing face of every pixel together, even
    // where adjacent surfaces face different directions.
    uint axes = uint(faces.x >= 0.01f) | (uint(faces.y >= 0.01f) << 1u) | (uint(faces.z >= 0.01f) << 2u);
    while (axes != 0u) {
        uint axis = (axes & 1u) != 0u ? 0u : (axes & 2u) != 0u ? 1u : 2u;
        axes &= axes - 1u;
        uint side = axis * 2u + (ng[axis] > 0.0f ? 0u : 1u);
        // A surface along the axes is in one layer of cells only.
        bool flat_ = abs(ng[axis]) > 0.985f;
        // Along a flat wall all four neighbors have the same layer.
        // Insert a zero bit for that axis and keep the same corner order.
        uint low = (1u << axis) - 1u;
        float3 corner = base, blend = u;
        if (flat_) {
            corner[axis] = floor(q[axis]);
            blend[axis] = 0.0f;
        }
        for (uint j = 0u; j < (flat_ ? 4u : 8u); j++) {
            uint i = flat_ ? (j & low) | ((j & ~low) << 1u) : j;
            float3 o = float3(float(i & 1u), float((i >> 1) & 1u), float(i >> 2)), c = corner + o, w3 = 1.0f - blend + o * (2.0f * blend - 1.0f);
            float w = w3.x * w3.y * w3.z * faces[axis];
            if (w < 0.004f) continue;
            uint at = patch_find(F, patch_key(F, int3(c), level, side, face));
            if (at == NO_HIT) continue;
            Patch s = F.patches[at];
            if ((s.count & 0xffffu) == 0u) continue;
            found += w;
            add_patch(b.most, s, w, n, to, bend);
            if (both) add_spot_patch(b.apart, F.patch_spots[at], s.n, w, n, to, bend);
        }
    }
    settle_bounced(b.most, found);
    settle_bounced(b.apart, found);
    return b;
}

void add_bounced(INOUT(Bounced) all, Bounced b, float w) {
    w *= b.known;
    all.light += b.light * w;
    all.shine += b.shine * w;
    all.way += b.way * w;
    all.much += b.much * w;
    all.open += b.open * w;
    all.known += w;
}

void even_bounced(INOUT(Bounced) all) {
    float k = 1.0f / max(all.known, 1e-6f);
    all.light *= k;
    all.shine *= k;
    all.way *= k;
    all.much *= k;
    all.open = all.known > 0.0f ? all.open * k : 1.0f;
}

// Blends two sizes of cells, so that no line shows where one takes over from the other.
Bounced bounced_at(FRAME, float3 p, float3 ng, uint face, float3 n, float3 to, float rough, bool moves) {
    float l = patch_level(F, p, moves);
    int level = int(floor(l));
    float more = smoothstep(0.6f, 1.0f, l - float(level));
    bool both = lamps_apart(F);
    BouncedBoth all, a = patches_of(F, p, ng, face, n, to, rough, level);
    all.most = all.apart = no_bounced();
    add_bounced(all.most, a.most, 1.0f - more);
    add_bounced(all.apart, a.apart, 1.0f - more);
    // Where a cell knows little, the larger ones count.
    float of_most = more + (1.0f - more) * (1.0f - a.most.known), of_apart = both ? more + (1.0f - more) * (1.0f - a.apart.known) : 0.0f;
    if (max(of_most, of_apart) > 0.03f) {
        a = patches_of(F, p, ng, face, n, to, rough, level + 1);
        add_bounced(all.most, a.most, of_most);
        add_bounced(all.apart, a.apart, of_apart);
    }
    if (all.most.known < 0.3f || both && all.apart.known < 0.3f) {
        a = patches_of(F, p, ng, face, n, to, rough, level + 3);
        add_bounced(all.most, a.most, max(0.3f - all.most.known, 0.0f));
        add_bounced(all.apart, a.apart, max(0.3f - all.apart.known, 0.0f));
    }
    even_bounced(all.most);
    if (!both) return all.most;
    even_bounced(all.apart);
    all.most.light += all.apart.light;
    all.most.shine += all.apart.shine;
    all.most.way += all.apart.way;
    all.most.much += all.apart.much;
    return all.most;
}

// The light on a white surface from one cell, that around the point moved by chance: `u` is from 0 to 1. The mean over many rays is the
// blend of `bounced_at` for the axis that the surface faces most.
Bounced bounced_by_chance(FRAME, float3 p, float3 ng, uint face, float3 n, bool moves, float3 u, float pick) {
    float l = patch_level(F, p, moves);
    int level = int(floor(l)) + (pick < smoothstep(0.6f, 1.0f, fract(l)) ? 1 : 0);
    uint side = side_of(ng), axis = side >> 1;
    float3 q = patch_place(p, ng, patch_size(level)), moved = q + u - 0.5f;
    if (abs(ng[axis]) > 0.985f) moved[axis] = q[axis];
    Bounced b = no_bounced();
    uint at = patch_find(F, patch_key(F, int3(floor(moved)), level, side, face));
    if (at == NO_HIT) at = patch_find(F, patch_key(F, int3(floor(q)), level, side, face));
    // Out of sight there are only the larger ones, if any.
    if (at == NO_HIT) at = patch_find(F, patch_key(F, int3(floor(patch_place(p, ng, patch_size(level + 3)))), level + 3, side, face));
    if (at == NO_HIT) return b;
    Patch s = F.patches[at];
    add_patch(b, s, 1.0f, n, n, 0.667f);
    even_bounced(b);
    if (lamps_apart(F)) {
        Bounced apart = no_bounced();
        add_spot_patch(apart, F.patch_spots[at], s.n, 1.0f, n, n, 0.667f);
        even_bounced(apart);
        b.light += apart.light;
    }
    return b;
}
