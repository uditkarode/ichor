// Gets a picture ready for sampling: makes its smaller mips, and packs each of them as BC7, which takes a quarter of the memory.
//
// A block of BC7 holds 4x4 texels. It has two colors, the ends of a line, and for each texel a step on the way between them. Mode 6
// has one line through red, green, blue and alpha with 16 steps. Mode 1 parts the block in two with a line of 8 steps for each,
// which keeps edges and relief sharp.

float4 texel_bytes(uint v) { return float4(float(v & 255u), float((v >> 8) & 255u), float((v >> 16) & 255u), float(v >> 24)); }
float3 light_of_bytes(float3 v) {
    v /= 255.0f;
    return float3(v.x <= 0.04045f ? v.x / 12.92f : pow((v.x + 0.055f) / 1.055f, 2.4f), v.y <= 0.04045f ? v.y / 12.92f : pow((v.y + 0.055f) / 1.055f, 2.4f), v.z <= 0.04045f ? v.z / 12.92f : pow((v.z + 0.055f) / 1.055f, 2.4f));
}
float byte_of_light(float v) { return 255.0f * (v <= 0.0031308f ? v * 12.92f : 1.055f * pow(v, 1.0f / 2.4f) - 0.055f); }

// Makes each normal of a picture that is `push.a` wide one long, since files round them. In `load_surface` a normal that is shorter
// makes the surface rougher, as in a mip that blends bumps.
KERNEL(unit_normals) {
    uint at = px.y * push.a + px.x;
    float4 v = texel_bytes(F.texels[at]);
    float3 n = v.xyz / 127.5f - 1.0f;
    uint3 c = uint3(clamp(n * (127.5f / max(length(n), 1e-3f)) + 128.0f, float3(0.0f), float3(255.0f)));
    F.texels[at] = c.x | (c.y << 8) | (c.z << 16) | (uint(v.w) << 24);
}

// The next smaller mip of the one that begins at the texel `push.a`, is `push.b` wide and as high as the lower half of `push.c`. It
// goes to the texel `push.d`. The highest bit of `push.c` is set where bytes are not even steps of light.
KERNEL(halve_picture) {
    uint2 size = uint2(push.b, push.c & 0xffffu);
    bool curved = (push.c >> 31) != 0u;
    float3 sum = float3(0.0f);
    float alpha = 0.0f, all_ = 0.0f;
    for (uint k = 0u; k < 4u; k++) {
        uint2 at = min(px * 2u + uint2(k & 1u, k >> 1), size - 1u);
        float4 v = texel_bytes(F.texels[push.a + at.y * size.x + at.x]);
        // Texels that a cutout leaves away give little of their color.
        float share = v.w + 1.0f;
        sum += (curved ? light_of_bytes(v.xyz) : v.xyz) * share;
        alpha += v.w;
        all_ += share;
    }
    sum /= all_;
    if (curved) sum = float3(byte_of_light(sum.x), byte_of_light(sum.y), byte_of_light(sum.z));
    uint3 c = uint3(clamp(sum + 0.5f, float3(0.0f), float3(255.0f)));
    F.texels[push.d + px.y * max(size.x / 2u, 1u) + px.x] = c.x | (c.y << 8) | (c.z << 16) | (uint(alpha * 0.25f + 0.5f) << 24);
}

// The texels of the second part for each of the 64 ways that mode 1 parts a block, two ways to a word.
SHARED_CONST uint BLOCK_PARTS[32] = {
    0x8888ccccu, 0xecc8eeeeu, 0xfeecc880u, 0xec80fec8u, 0xffecc800u, 0xe800fe80u, 0xff00ffe8u, 0xf000fff0u,
    0x008ef710u, 0x08ce7100u, 0x7310008cu, 0x8cce3100u, 0x3110088cu, 0x366c6666u, 0x0ff017e8u, 0x399c718eu,
    0xf0f0aaaau, 0x33cc5a5au, 0x55aa3c3cu, 0xa55a9696u, 0x13c873ceu, 0x3bdc324cu, 0xc33c6996u, 0x06609966u,
    0x04e40272u, 0x27204e40u, 0x936cc936u, 0x639c39c6u, 0x9cc69336u, 0xe718817eu, 0x0fccccf0u, 0xee227744u,
};
// The texel of the second part whose step is written without its highest bit: 0 for 2, 1 for 6, 2 for 8 and 3 for 15.
SHARED_CONST uint BLOCK_ANCHORS[4] = {0xffffffffu, 0x0a08e823u, 0x7c08f89fu, 0xc3ff0f91u};
SHARED_CONST uint ANCHOR_TEXELS[4] = {2u, 6u, 8u, 15u};
// How far each step is on the way, of 64.
SHARED_CONST uint SIXTEEN_STEPS[16] = {0u, 4u, 9u, 13u, 17u, 21u, 26u, 30u, 34u, 38u, 43u, 47u, 51u, 55u, 60u, 64u};
SHARED_CONST uint EIGHT_STEPS[8] = {0u, 9u, 18u, 27u, 37u, 46u, 55u, 64u};

struct Texels16 { float4 t[16]; };
// A line as it is written, its lowest bits, the steps of the texels with 4 bits each, and how far it is from them, squared.
struct BlockLine { uint4 a, b; uint low_a, low_b; uint2 steps; float wrong; };

uint step_of(uint2 steps, uint i) { return ((i < 8u ? steps.x : steps.y) >> ((i & 7u) * 4u)) & 15u; }

// The end of a line that is nearest to `v` with `low` as its lowest bit.
uint4 written_end(float4 v, uint low, bool fine) {
    float most = fine ? 127.0f : 63.0f;
    return uint4(clamp(round((v * (fine ? 1.0f : 127.0f / 255.0f) - float(low)) * 0.5f), float4(0.0f), float4(most)));
}
float4 read_end(uint4 v, uint low, bool fine) {
    uint4 x = v * 2u + low;
    if (fine) return float4(x);
    x = x * 2u + (x >> 6);
    return float4(float3(x.xyz), 255.0f);
}

// The best line for the texels in `part`, which has a bit for each. `fine` is for mode 6.
BlockLine line_for(Texels16 x, uint part, bool fine) {
    float4 mean = float4(0.0f), spread = float4(0.0f);
    float count = 0.0f;
    for (uint i = 0u; i < 16u; i++) if (((part >> i) & 1u) != 0u) { mean += x.t[i]; count += 1.0f; }
    mean /= max(count, 1.0f);
    for (uint i = 0u; i < 16u; i++) if (((part >> i) & 1u) != 0u) { float4 d = x.t[i] - mean; spread += d * d; }
    float widest = max(max(spread.x, spread.y), max(spread.z, spread.w));
    float4 way = spread.x == widest ? float4(1.0f, 0.0f, 0.0f, 0.0f) : spread.y == widest ? float4(0.0f, 1.0f, 0.0f, 0.0f) : spread.z == widest ? float4(0.0f, 0.0f, 1.0f, 0.0f) : float4(0.0f, 0.0f, 0.0f, 1.0f);
    // The way in which the texels differ most.
    for (uint k = 0u; k < 6u; k++) {
        float4 next = float4(0.0f);
        for (uint i = 0u; i < 16u; i++) if (((part >> i) & 1u) != 0u) { float4 d = x.t[i] - mean; next += d * dot(d, way); }
        float l = length(next);
        if (l < 1e-6f) break;
        way = next / l;
    }
    float low = 1e9f, high = -1e9f;
    for (uint i = 0u; i < 16u; i++) if (((part >> i) & 1u) != 0u) { float t = dot(x.t[i] - mean, way); low = min(low, t); high = max(high, t); }
    float4 a = mean + way * low, b = mean + way * high;

    uint many = fine ? 16u : 8u;
    BlockLine best;
    best.a = best.b = uint4(0u);
    best.low_a = best.low_b = 0u;
    best.steps = uint2(0u);
    best.wrong = 1e20f;
    for (uint round_ = 0u; round_ < 3u; round_++) {
        BlockLine l;
        a = clamp(a, float4(0.0f), float4(255.0f));
        b = clamp(b, float4(0.0f), float4(255.0f));
        float off = 1e20f;
        l.a = l.b = uint4(0u);
        l.low_a = l.low_b = 0u;
        for (uint k = 0u; k < 4u; k++) {
            // In mode 1 both ends have the same lowest bit.
            uint la = k & 1u, lb = fine ? k >> 1 : la;
            if (!fine && k > 1u) break;
            uint4 wa = written_end(a, la, fine), wb = written_end(b, lb, fine);
            float4 da = read_end(wa, la, fine) - a, db = read_end(wb, lb, fine) - b;
            float d = dot(da, da) + dot(db, db);
            if (d < off) { off = d; l.a = wa; l.b = wb; l.low_a = la; l.low_b = lb; }
        }
        // The same two endpoints select the same steps and fit.
        if (round_ > 0u && all(l.a == best.a) && all(l.b == best.b) && l.low_a == best.low_a && l.low_b == best.low_b) break;
        float4 ends_a = read_end(l.a, l.low_a, fine), ends_b = read_end(l.b, l.low_b, fine);
        // Endpoints are bytes and weights are in sixty-fourths. The
        // bias and step are exact, and shared by every texel in the part.
        float4 from_a = ends_a + 0.5f, slope = (ends_b - ends_a) / 64.0f;
        l.steps = uint2(0u);
        l.wrong = 0.0f;
        // Sums for the ends that would fit these steps best.
        float aa = 0.0f, ab = 0.0f, bb = 0.0f;
        float4 sum_a = float4(0.0f), sum_b = float4(0.0f);
        for (uint i = 0u; i < 16u; i++) {
            if (((part >> i) & 1u) == 0u) continue;
            uint chosen = 0u;
            float least = 1e20f, share = 0.0f;
            for (uint k = 0u; k < many; k++) {
                float w = float(fine ? SIXTEEN_STEPS[k] : EIGHT_STEPS[k]);
                float4 d = floor(from_a + slope * w) - x.t[i];
                float e = dot(d, d);
                if (e < least) { least = e; chosen = k; share = w / 64.0f; }
            }
            if (i < 8u) l.steps.x |= chosen << (i * 4u);
            else l.steps.y |= chosen << ((i - 8u) * 4u);
            l.wrong += least;
            float rest = 1.0f - share;
            aa += rest * rest;
            ab += rest * share;
            bb += share * share;
            sum_a += x.t[i] * rest;
            sum_b += x.t[i] * share;
        }
        if (l.wrong < best.wrong) best = l;
        if (round_ == 2u) break;
        float det = aa * bb - ab * ab;
        if (abs(det) < 1e-3f || best.wrong == 0.0f) break;
        a = (sum_a * bb - sum_b * ab) / det;
        b = (sum_b * aa - sum_a * ab) / det;
    }
    return best;
}

// How far colors are from the best line through them, from the sums over `count` of them of the color, its squares and its products.
float off_line(float count, float3 sum, float3 squares, float3 products) {
    float3 own = squares - sum * sum / count, mixed = products - float3(sum.x * sum.y, sum.y * sum.z, sum.z * sum.x) / count;
    float3 way = own.x >= own.y && own.x >= own.z ? float3(own.x, mixed.x, mixed.z) : own.y >= own.z ? float3(mixed.x, own.y, mixed.y) : float3(mixed.z, mixed.y, own.z);
    float along = 0.0f;
    for (uint k = 0u; k < 4u; k++) {
        float l = length(way);
        if (l < 1e-6f) break;
        way /= l;
        way = float3(own.x * way.x + mixed.x * way.y + mixed.z * way.z, mixed.x * way.x + own.y * way.y + mixed.y * way.z, mixed.z * way.x + mixed.y * way.y + own.z * way.z);
        along = length(way);
    }
    return max(own.x + own.y + own.z - along, 0.0f);
}

void put_bits(INOUT(uint4) block, INOUT(uint) at, uint v, uint count) {
    uint word = at >> 5, shift = at & 31u;
    block[word] |= v << shift;
    if (shift + count > 32u) block[word + 1u] |= v >> (32u - shift);
    at += count;
}
// Each anchor keeps just the low two bits of its step.
uint drop_step_bit(uint steps, uint anchor) {
    uint keep = (1u << (3u * anchor + 2u)) - 1u;
    return (steps & keep) | ((steps >> 1u) & ~keep);
}
// Turns a line around, so that the step of the texel `anchor` is in its lower half.
void anchor_line(INOUT(BlockLine) l, uint anchor, uint most) {
    if (step_of(l.steps, anchor) <= most / 2u) return;
    uint4 v = l.a;
    uint low = l.low_a;
    l.a = l.b;
    l.b = v;
    l.low_a = l.low_b;
    l.low_b = low;
    l.steps = most * 0x11111111u - l.steps;
}

// Packs the mip that begins at the texel `push.a` and has a size of `push.b` times `push.c`, from the word `push.d` on.
KERNEL(pack_picture) {
    Texels16 x;
    bool solid = true;
    float3 sum = float3(0.0f), squares = float3(0.0f), products = float3(0.0f);
    for (uint i = 0u; i < 16u; i++) {
        uint2 at = min(px * 4u + uint2(i & 3u, i >> 2), uint2(push.b, push.c) - 1u);
        x.t[i] = texel_bytes(F.texels[push.a + at.y * push.b + at.x]);
        float3 c = x.t[i].xyz;
        solid = solid && x.t[i].w == 255.0f;
        sum += c;
        squares += c * c;
        products += float3(c.x * c.y, c.y * c.z, c.z * c.x);
    }
    BlockLine whole = line_for(x, 0xffffu, true);
    uint4 block = uint4(0u);
    uint bits = 0u;
    // Mode 1 has no alpha.
    if (solid && whole.wrong > 0.0f) {
        uint way = 0u;
        float least = 1e20f;
        for (uint k = 0u; k < 64u; k++) {
            uint part = (BLOCK_PARTS[k >> 1] >> ((k & 1u) * 16u)) & 0xffffu;
            float count = 0.0f;
            float3 s = float3(0.0f), q = float3(0.0f), p = float3(0.0f);
            for (uint i = 0u; i < 16u; i++) {
                if (((part >> i) & 1u) == 0u) continue;
                float3 c = x.t[i].xyz;
                count += 1.0f;
                s += c;
                q += c * c;
                p += float3(c.x * c.y, c.y * c.z, c.z * c.x);
            }
            float off = off_line(count, s, q, p) + off_line(16.0f - count, sum - s, squares - q, products - p);
            if (off < least) {
                least = off;
                way = k;
                if (off == 0.0f) break;
            }
        }
        uint part = (BLOCK_PARTS[way >> 1] >> ((way & 1u) * 16u)) & 0xffffu;
        BlockLine first = line_for(x, part ^ 0xffffu, false), second = line_for(x, part, false);
        if (first.wrong + second.wrong < whole.wrong) {
            uint anchor = ANCHOR_TEXELS[(BLOCK_ANCHORS[way >> 4] >> ((way & 15u) * 2u)) & 3u];
            anchor_line(first, 0u, 7u);
            anchor_line(second, anchor, 7u);
            put_bits(block, bits, 2u, 2u);
            put_bits(block, bits, way, 6u);
            for (uint c = 0u; c < 3u; c++) {
                put_bits(block, bits, first.a[c], 6u);
                put_bits(block, bits, first.b[c], 6u);
                put_bits(block, bits, second.a[c], 6u);
                put_bits(block, bits, second.b[c], 6u);
            }
            put_bits(block, bits, first.low_a, 1u);
            put_bits(block, bits, second.low_a, 1u);
            // Pack eight steps in each word before dropping the two
            // unused bits, so that only one offset depends on the anchor.
            uint2 steps = uint2(0u);
            for (uint i = 0u; i < 8u; i++) {
                uint a = ((part >> i) & 1u) != 0u ? second.steps.x : first.steps.x;
                uint b = ((part >> (i + 8u)) & 1u) != 0u ? second.steps.y : first.steps.y;
                steps |= ((uint2(a, b) >> (i * 4u)) & 7u) << (i * 3u);
            }
            if (anchor < 8u) steps.x = drop_step_bit(steps.x, anchor);
            else steps.y = drop_step_bit(steps.y, anchor - 8u);
            steps.x = drop_step_bit(steps.x, 0u);
            put_bits(block, bits, steps.x, anchor < 8u ? 22u : 23u);
            put_bits(block, bits, steps.y, anchor < 8u ? 24u : 23u);
        }
    }
    if (bits == 0u) {
        anchor_line(whole, 0u, 15u);
        put_bits(block, bits, 64u, 7u);
        for (uint c = 0u; c < 4u; c++) {
            put_bits(block, bits, whole.a[c], 7u);
            put_bits(block, bits, whole.b[c], 7u);
        }
        put_bits(block, bits, whole.low_a, 1u);
        // All but the first step are already in place. Its high
        // bit is zero, leaving one bit for the second endpoint.
        block.z = (whole.steps.x & ~15u) | ((whole.steps.x & 7u) << 1u) | whole.low_b;
        block.w = whole.steps.y;
    }
    uint to = push.d + (px.y * ((push.b + 3u) / 4u) + px.x) * 4u;
    for (uint i = 0u; i < 4u; i++) F.blocks[to + i] = block[i];
}
