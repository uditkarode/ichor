// Which parts of a triangle rays pass and stop at, for graphics cards that skip holes by themselves.

#define PART_OPEN 0u
#define PART_SOLID 1u
// `alpha_stops` has to look there.
#define PART_ASK 2u
// Parts that cover more texels than this on a side are not searched.
#define SEARCH_AT_MOST 64

uint even_bits(uint x) {
    x &= 0x55555555u;
    x = (x | (x >> 1)) & 0x33333333u;
    x = (x | (x >> 2)) & 0x0f0f0f0fu;
    x = (x | (x >> 4)) & 0x00ff00ffu;
    return (x | (x >> 8)) & 0x0000ffffu;
}
// Each bit becomes the parity of itself and all above it.
uint parity_above(uint x) {
    x ^= x >> 1;
    x ^= x >> 2;
    x ^= x >> 4;
    return x ^ (x >> 8);
}

// The corners of part `i` of a triangle that was split into four `level` times, as barycentrics. The parts follow each other
// along the curve that the specification of VK_EXT_opacity_micromap describes, and this is the inverse of its code.
void part_corners(uint i, uint level, OUT(float2) a, OUT(float2) b, OUT(float2) c) {
    uint x = even_bits(i), y = even_bits(i >> 1), fx = parity_above(x), fy = parity_above(x & ~y), t = fy ^ y, all = (1u << level) - 1u;
    uint u = ((fx & ~t) | (x & ~t) | (~x & ~fx & t)) & all, v = (fy ^ x) & all, w = ((~fx & ~t) | (x & ~t) | (~x & fx & t)) & all;
    bool upright = ((u ^ v ^ w) & 1u) != 0u;
    float size = 1.0f / float(1u << level), side = upright ? size : -size;
    a = float2(float(upright ? u : u + 1u), float(upright ? v : v + 1u)) * size;
    b = a + float2(side, 0.0f);
    c = a + float2(0.0f, side);
}

// Whether a sample inside a triangle can take in the texel around `p`, in texels. `turn` is 1 or -1 for its winding.
bool near_edge(float2 p, float2 from_, float2 to, float turn) {
    float2 n = float2(from_.y - to.y, to.x - from_.x) * turn;
    return dot(n, p - from_) + (abs(n.x) + abs(n.y)) * 1.01f >= 0.0f;
}

// Searches all texels that a ray can meet in a part, in each mip that it can look at.
uint part_state(Material m, TEXTURE t, float2 a, float2 b, float2 c, uint mips) {
    float low = 1.0f, high = 0.0f;
    uint wide, tall, levels;
    t.GetDimensions(0, wide, tall, levels);
    for (uint mip = 0u; mip < min(mips, levels); mip++) {
        int2 size = max(int2(int(wide), int(tall)) >> int(mip), int2(1, 1));
        // Texels have whole numbers at their middle.
        float2 pa = a * float2(size) - 0.5f, pb = b * float2(size) - 0.5f, pc = c * float2(size) - 0.5f;
        float2 least = min(pa, min(pb, pc)), most = max(pa, max(pb, pc));
        if (any(most - least > float(SEARCH_AT_MOST))) return PART_ASK;
        float turn = (pb.x - pa.x) * (pc.y - pa.y) - (pb.y - pa.y) * (pc.x - pa.x) < 0.0f ? -1.0f : 1.0f;
        int2 first = int2(floor(least - 0.01f)), last = int2(floor(most + 0.01f)) + 1;
        for (int y = first.y; y <= last.y; y++) {
            for (int x = first.x; x <= last.x; x++) {
                float2 p = float2(float(x), float(y));
                if (!near_edge(p, pa, pb, turn) || !near_edge(p, pb, pc, turn) || !near_edge(p, pc, pa, turn)) continue;
                float alpha = t.Load(int3(((int2(x, y) % size) + size) % size, int(mip))).a;
                low = min(low, alpha);
                high = max(high, alpha);
            }
            if (stop_chance(m, low, true) < 1.0f && stop_chance(m, high, false) > 0.0f) return PART_ASK;
        }
    }
    return stop_chance(m, low, true) >= 1.0f ? PART_SOLID : PART_OPEN;
}

// Writes one word of two bits for each part. The triangles from `push.a` on are split `push.b` times, and their words begin at
// `push.c`. `push.d` is the number of mips that rays can look at.
KERNEL_LINE(bake_holes) {
    uint words = push.b > 2u ? 1u << (2u * push.b - 4u) : 1u, parts = min(1u << (2u * push.b), 16u);
    uint triangle_ = push.a + px.x / words, first = (px.x % words) * 16u, word = 0u, found = 0u;
    CutoutWork w = F.work[triangle_];
    Material m = F.materials[w.material];
    float2 at = float2(w.u0, w.v0), e1 = float2(w.u1, w.v1) - at, e2 = float2(w.u2, w.v2) - at;
    for (uint i = 0u; i < parts; i++) {
        uint state = PART_SOLID;
        if (m.base_texture != NO_TEXTURE) {
            float2 a, b, c;
            part_corners(first + i, push.b, a, b, c);
            state = part_state(m, F.textures[m.base_texture].t, at + e1 * a.x + e2 * a.y, at + e1 * b.x + e2 * b.y, at + e1 * c.x + e2 * c.y, push.d);
        }
        word |= state << (2u * i);
        found |= 1u << state;
    }
    F.parts[push.c + px.x] = word;
    uint before;
    InterlockedOr(F.found[triangle_], found, before);
}
