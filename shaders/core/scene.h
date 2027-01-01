// Reads the surface behind a hit out of the scene's buffers.

float3 instance_point(Instance i, float3 p) { return float3(i.x) * p.x + float3(i.y) * p.y + float3(i.z) * p.z + float3(i.at); }
float3 instance_vector(Instance i, float3 v) { return float3(i.x) * v.x + float3(i.y) * v.y + float3(i.z) * v.z; }
// Normals follow the cofactors, which also holds for uneven scales.
float3 instance_normal(Instance i, float3 n) {
    float3 x = i.x, y = i.y, z = i.z;
    float3 r = cross(y, z) * n.x + cross(z, x) * n.y + cross(x, y) * n.z;
    return dot(cross(x, y), z) < 0.0f ? -r : r;
}

uint3 triangle_vertices(FRAME, Instance i, uint primitive) {
    if (i.first_index < F.short_words) {
        // The three indices straddle two words in either order.
        uint pair = i.first_index + ((primitive * 3u) >> 1);
        uint a = F.indices[pair], b = F.indices[pair + 1u];
        uint3 v = (primitive & 1u) == 0u ? uint3(a & 65535u, a >> 16, b & 65535u) : uint3(a >> 16, b & 65535u, b >> 16);
        return v + i.first_vertex;
    }
    uint at = i.first_index + primitive * 3u;
    return uint3(F.indices[at], F.indices[at + 1u], F.indices[at + 2u]) + i.first_vertex;
}

// Both kinds of animation copy whole meshes in vertex order. Keep the
// coordinates on the original and move the three indices together.
struct TriangleUV { float2 a, b, c; };
TriangleUV triangle_uv(FRAME, uint instance, uint3 v) {
    if (v.x >= F.coordinates) {
        if (v.x >= F.first_blown) v -= F.wind_shifts[instance - F.first_swing];
        else v -= F.figure_parts[instance - F.first_figure].rest_shift;
    }
    TriangleUV t = { F.uvs[v.x], F.uvs[v.y], F.uvs[v.z] };
    return t;
}

// What scales the light of a material with these flags.
// Signs that dim themselves have so much of their light left at night.
#define SIGN_AT_NIGHT 0.012f
// The bare lamps of a cross have a glow around them at night.
#define LAMPS_AT_NIGHT 0.006f

float3 lamp_power(FRAME, uint flags) {
    if ((flags & MATERIAL_LANTERN) != 0u) return F.emission * F.lanterns;
    return (flags & MATERIAL_SIGN) != 0u ? F.emission * mix(1.0f, (flags & MATERIAL_RUNS) != 0u ? LAMPS_AT_NIGHT : SIGN_AT_NIGHT, F.lanterns) : F.emission;
}

// Beams, as those of flashlights and headlights. The widths grow by the same factor: the light is half as bright this far from
// the middle, as one less the cosine of the angle. `pkg/scene/finish.blood` picks the number.
float beam_width(uint beam) { return 1.0f - cos(0.05236f * exp2((float(beam) - 1.0f) / 3.0f)); }
// The share of the light in the middle of the beam that goes in a direction, of which `c` is the cosine. A little goes to the side.
float beam_share(uint beam, float c) {
    if (beam == 0u) return 1.0f;
    if (c <= 0.0f) return 0.0f;
    float x = (1.0f - c) / beam_width(beam);
    return exp2(-x * x) + 0.02f * exp2(-0.2f * x);
}
// The same for the light of a triangle with these flags. `n` is where it looks and `dir` the way of the light.
float beam_towards(uint flags, float3 n, float3 dir) {
    uint beam = (flags & MATERIAL_BEAM) >> BEAM_SHIFT;
    return beam == 0u ? 1.0f : beam_share(beam, dot(n, dir) / max(length(n), 1e-20f));
}
float3 light_normal(Light l) { return cross(float3(l.e1), float3(l.e2)); }

// The normal of a lamp in a path holds its beam too, in bits that change its direction by less than a hundredth of a degree.
uint pack_lamp_normal(float3 n, uint flags) {
    uint beam = (flags & MATERIAL_BEAM) >> BEAM_SHIFT;
    return (pack_direction(n) & 0xfffcfffcu) | (beam & 3u) | ((beam >> 2) << 16);
}
uint packed_beam(uint n) { return (n & 3u) | ((n >> 14) & 12u); }

// The part of a surface that a ray stands for, for choosing texture detail.
struct Footprint {
    // The width of a cone at the hit. Zero when `dx` and `dy` hold the exact pixel footprint.
    float width;
    float3 dx, dy;
};

// Turns the part of a triangle that a pixel shows into that of the round cloth that it stands for, whose normal is `n`. Each triangle leans in its own way, and threads would get coarser
// or fade out from one to the next. It is laid down on the triangle again, where the places of its threads are known.
void round_off(INOUT(Footprint) fp, float3 dir, float3 n, float3 ng) {
    if (dot(n, ng) < 0.0f) n = -n;
    float c = min(dot(n, dir), -0.02f);
    float3 between = (n + ng) / (1.0f + dot(n, ng));
    fp.dx -= dir * dot(dir, fp.dx);
    fp.dy -= dir * dot(dir, fp.dy);
    fp.dx -= dir * (dot(n, fp.dx) / c);
    fp.dy -= dir * (dot(n, fp.dy) / c);
    fp.dx -= n * dot(n, fp.dx);
    fp.dy -= n * dot(n, fp.dy);
    fp.dx -= between * dot(ng, fp.dx);
    fp.dy -= between * dot(ng, fp.dy);
}

struct Texels { float2 uv; float2 dx, dy; float density; float width; };

float3 texture_rgb(FRAME, uint index, Texels at) {
    if (at.width == 0.0f) return tex_aniso(F.textures[index].t, at.uv, at.dx, at.dy).rgb;
    float2 size = tex_size(F.textures[index].t);
    return tex_repeat(F.textures[index].t, at.uv, 0.5f * log2(max(at.density * size.x * size.y, 1e-12f)) + log2(at.width)).rgb;
}
float4 texture_rgba(FRAME, uint index, Texels at) {
    if (at.width == 0.0f) return tex_aniso(F.textures[index].t, at.uv, at.dx, at.dy);
    float2 size = tex_size(F.textures[index].t);
    return tex_repeat(F.textures[index].t, at.uv, 0.5f * log2(max(at.density * size.x * size.y, 1e-12f)) + log2(at.width));
}

// Texture coordinates, and ways along them, in the space of one of the `PLACED_*` pictures of a material.
float2 placed_way(FRAME, Material m, uint picture, float2 way) {
    if (m.placed == 0u) return way;
    Placing p = F.placings[m.placed - 1u + picture];
    return float2(dot(float2(p.across), way), dot(float2(p.down), way));
}
float2 placed_uv(FRAME, Material m, uint picture, float2 uv) {
    if (m.placed == 0u) return uv;
    return placed_way(F, m, picture, uv) + float2(F.placings[m.placed - 1u + picture].shift);
}
Texels placed(FRAME, Material m, uint picture, Texels at) {
    if (m.placed == 0u) return at;
    float2 x = placed_way(F, m, picture, float2(1.0f, 0.0f)), y = placed_way(F, m, picture, float2(0.0f, 1.0f));
    at.uv = placed_uv(F, m, picture, at.uv);
    at.dx = x * at.dx.x + y * at.dx.y;
    at.dy = x * at.dy.x + y * at.dy.y;
    at.density *= abs(x.x * y.y - x.y * y.x);
    return at;
}

// Whether a ray stops at a triangle whose texture has holes. `light` is as in `stop_chance`. The level of detail assumes about
// 1000 texels to a meter. A second call for the same hit gives the same answer.
bool alpha_stops(FRAME, uint instance, uint primitive, float2 bary, float t, bool light) {
    Instance i = F.instances[instance];
    Material m = F.materials[i.material];
    if (m.base_texture == NO_TEXTURE) return true;
    uint3 v = triangle_vertices(F, i, primitive);
    TriangleUV coords = triangle_uv(F, instance, v);
    float2 uv = coords.a + (coords.b - coords.a) * bary.x + (coords.c - coords.a) * bary.y;
    float chance = stop_chance(m, tex_repeat(F.textures[m.base_texture].t, uv, log2(max(t, 1.0f))).a, light);
    if (chance <= 0.0f || chance >= 1.0f) return chance > 0.0f;
    uint rng = hash1(asuint(bary.x) + hash1(asuint(bary.y) + hash1(primitive + hash1(instance + hash1(F.frame)))));
    return chance > random(rng);
}

// How much of a spot is skin. A picture of a person says it in `green`, and without one all of it is skin.
float skin_of(Material m, float green) { return (m.flags & MATERIAL_PERSON) == 0u ? 0.0f : m.specular_texture == NO_TEXTURE ? 1.0f : green; }
bool is_worn(Material m) { return (m.flags & MATERIAL_WORN) != 0u; }
// Whether the lower layer sends light back as `matte_share` says, where `skin` is how much of it is skin.
bool is_matte(Material m, float skin) { return is_worn(m) ? skin < 0.5f : (m.flags & (MATERIAL_PERSON | MATERIAL_FOLIAGE | MATERIAL_HAIR)) == 0u; }
float3 dye_of(uint x) { return float3(float(x & 1023u), float((x >> 10) & 1023u), float((x >> 20) & 1023u)) / 256.0f; }
// The color of a person's clothes and hair, whose skin stays as it is, and of ground that has lost some of its own.
float3 dyed(Material m, float3 base, float skin) {
    if ((m.flags & MATERIAL_GROUND) != 0u) return mix(float3(luminance(base)), base, m.dye_keeps);
    if ((m.flags & (MATERIAL_PERSON | MATERIAL_WORN | MATERIAL_HAIR)) == 0u) return base;
    return mix(mix(float3(luminance(base)), base, m.dye_keeps) * dye_of(m.dye), base, skin);
}
// Skin carries a film of oil, and cloth is matte next to leather. `gloss` comes from the texture, and `wet` where an eye is drawn on it.
#define EYE_ROUGHNESS 0.06f
float person_roughness(Material m, float gloss, float skin, float wet) {
    if (m.specular_texture == NO_TEXTURE) return m.roughness;
    float other = is_worn(m) ? max(0.95f - 2.0f * gloss, 0.3f) : m.roughness - 0.25f * gloss;
    return mix(other, mix(0.56f - 0.36f * gloss, EYE_ROUGHNESS, wet), skin);
}

// Where a point of a leaf is on its plant when there is no wind, in meters.
float3 leaf_place(FRAME, Instance i, uint instance, uint3 v, float2 bary) {
    if (v.x >= F.first_blown) v -= F.wind_shifts[instance - F.first_swing];
    float3 p = float3(F.positions[v.x]) * (1.0f - bary.x - bary.y) + float3(F.positions[v.y]) * bary.x + float3(F.positions[v.z]) * bary.y;
    return p * length(float3(i.x)) + dice4(hash1(instance)).xyz * 97.0f;
}

float pores_seen(float wide) { return saturate(1.5f - wide * PORES * 0.8f); }
// The slope of pores and creases for a pixel `wide` meters wide. They belong to a place on a person in the pose in which they were modeled,
// and move with it. `seen` is how much of the relief is large enough for the pixel.
float3 fine_slope(FRAME, uint instance, uint3 v, float2 bary, float3 e1, float3 e2, float wide, OUT(float) seen) {
    seen = saturate(1.5f - wide * CREASES * 0.8f);
    if (seen <= 0.0f) return float3(0.0f);
    if (v.x >= F.first_bent && v.x < F.first_blown) v -= F.figure_parts[instance - F.first_figure].rest_shift;
    float3 p = F.positions[v.x], r1 = float3(F.positions[v.y]) - p, r2 = float3(F.positions[v.z]) - p;
    p += r1 * bary.x + r2 * bary.y;
    float3 slope = pores(p * PORES) * (PORE_SLOPE * pores_seen(wide)) + creases(p * CREASES) * (CREASE_SLOPE * seen);
    // The same mix of the triangle's edges as it is now.
    float a = dot(r1, r1), b = dot(r1, r2), c = dot(r2, r2), x = dot(slope, r1), y = dot(slope, r2), k = 1.0f / max(a * c - b * b, 1e-20f);
    return e1 * ((x * c - y * b) * k) + e2 * ((y * a - x * b) * k);
}

// What the warp of denim gives back without indigo. The weft has no color: a pile of raw cotton is cream, but in photos of raw and of washed denim its single threads are white.
#define WARP_COTTON float3(1.0f, 0.98f, 0.96f)
// The most of the light of a dark cloth that comes from its weft, new and washed, and the light that new denim gives back in all.
#define WEFT_MOST float2(0.6f, 0.36f)
#define NEW_DENIM 0.034f
// How much of its light the weft keeps in washing, and by how much wear this has happened.
#define WEFT_WASHED 0.7f
#define WASHED 0.2f
// How far the amount of dye spreads in a warp, as the deviation of its logarithm: between what stands out and what lies deep, and from thread to thread.
// First on new denim, then what wear adds until nothing is left. A little wear already takes the dye off what stands out, down to the last number.
#define DYE_DEEP float3(0.15f, 2.0f, 0.7f)
#define DYE_UNEVEN float2(0.04f, 0.15f)
// The same from weft to weft, whose thicker places press the warp outward.
#define DYE_LEVEL float2(0.02f, 0.05f)
// How many meters a pixel covers across the warp and along it when a third of the relief is left. Warps are narrow, and go over three threads at a time. The last one is for the
// shorter of both: pictures are kept in halved sizes, and what is read between two of them is softer than the pixel.
#define DYE_SEEN float3(0.00111f, 0.00179f, 0.00054f)
// What stands out has less dye and also gets more light. A pixel that evens out both would be too dark by so much of the relief.
#define DYE_EVENED 0.4f
// How uneven a few warps side by side are spun, as a share of their light.
#define SLUBS 0.05f

// How many threads of warp a meter has, and how quickly the spread of their dye gets less for a pixel that goes over several of them.
#define DYE_THREADS 2360.0f
#define DYE_MIXED 0.67f

// `noise4` where the last of its three numbers is a whole one.
float4 noise4_on(float2 p, int z) {
    float2 f = floor(p), u = p - f;
    int3 i = int3(int2(f), z);
    u = u * u * (3.0f - 2.0f * u);
    return mix(mix(lattice4(i), lattice4(i + int3(1, 0, 0)), u.x), mix(lattice4(i + int3(0, 1, 0)), lattice4(i + int3(1, 1, 0)), u.x), u.y);
}
// How much more or less dye a thread has than the others, as the mean of those that a pixel of `across` meters goes over. A thread keeps its dye over 4 to 17 millimeters, so that
// its floats are alike, and seen from afar what is left of them are short upright streaks.
float dye_of_threads(float2 at, float across) {
    int n = int(clamp(ceil(across * DYE_THREADS), 1.0f, 4.0f));
    float sum = 0.0f;
    for (int i = 0; i < n; i++) {
        float x = (at.x + ((float(i) + 0.5f) / float(n) - 0.5f) * across) * DYE_THREADS;
        sum += 0.85f * (noise4_on(float2(x, at.y * 260.0f), 0).x - 0.5f) + 0.5f * (noise4_on(float2(x, at.y * 60.0f), 7).x - 0.5f);
    }
    // Smooth noise spreads by 0.215 around its half.
    return sum / (0.215f * float(n));
}

// The color of a warp where `look` is its relief, so that all of the warp together gives back `color`. Indigo stays on the outside of cotton. It is rubbed off
// first where a thread stands out, which goes from navy over blue to white, and what is left takes light as Beer's law says. A pixel is `wide` at most and goes over `across` meters of
// threads, and leaves the share `left` of how much the relief differs.
float3 indigo(float3 color, float worn, float height, Threads t, float2 at, float wide, float across, float left) {
    float deep = min(DYE_DEEP.x + DYE_DEEP.y * worn, DYE_DEEP.z) * shown(0.0014f, wide), uneven = (DYE_UNEVEN.x + DYE_UNEVEN.y * worn) * shown(0.004f, across), over = across * DYE_THREADS;
    if (deep <= 0.0f && uneven <= 0.0f) return color;
    float spread = deep * left, much = deep * ((t.top - height) / t.rise - DYE_EVENED * (1.0f - left * left));
    if (uneven > 0.0f) much += uneven * dye_of_threads(at, across) + (DYE_LEVEL.x + DYE_LEVEL.y * worn) * shown(0.0025f, wide) * (noise4_on(float2(at.x * 160.0f, at.y * 900.0f), 3).x - 0.5f) / 0.215f;
    // The mean over a spread as Gauss has it, by three of its places. Dye is added until this is the color.
    float3 back = clamp(color / WARP_COTTON, float3(1e-4f), float3(0.95f)), dye = -log(back);
    float far_ = exp(1.732f * sqrt(spread * spread + uneven * uneven / sqrt(1.0f + DYE_MIXED * over * over)));
    for (int i = 0; i < 3; i++) dye += log((exp(-dye * far_) + 4.0f * exp(-dye) + exp(-dye / far_)) / (6.0f * back));
    return WARP_COTTON * exp(-dye * exp(much));
}

// Threads light each other. Where only the share `shade` of light arrives, what the threads around give back fills up the rest, and more so the lighter their color is. So white cloth
// hardly has shade, and the gaps of a yellow one are a deeper yellow.
float3 between_threads(float shade, float3 color) { return pow(float3(max(shade, 0.02f)), 1.0f - saturate(color)); }

// Where more fibers came together yarn is thicker, and its cloth lighter. In knitted cloth it runs across, so such places are 8 millimeters wide and 3 high, with others of 2 millimeters
// among them.
float spun_uneven(Threads t, float2 at, float wide) {
    float much = t.uneven * shown(0.006f, wide);
    if (much <= 0.0f) return 1.0f;
    float small = noise4(float3(at * 500.0f, 5.0f)).x - 0.5f, more = noise4(float3(at.x * 125.0f, at.y * 330.0f, 9.0f)).x - 0.5f;
    return 1.0f + much * (small * shown(0.003f, wide) + 0.9f * more) / 0.215f;
}

// Reads a picture of threads over the footprint `dx` and `dy`, or where these are zero at a mip.
float4 threads_at(TEXTURE t, float2 at, float2 dx, float2 dy, float lod) {
    return dot(dx, dx) + dot(dy, dy) > 0.0f ? tex_aniso(t, at, dx, dy) : tex_repeat(t, at, lod);
}

// Puts threads on a surface of cloth. `rest` becomes the mean square of the slopes that are too small for the pixel.
void weave(FRAME, INOUT(Surface) s, uint instance, uint3 v, float2 bary, float3 e1, float3 e2, float2 way, Footprint fp, OUT(float) rest) {
    Threads t = threads_of(s.fabric);
    Bolt b = bolt_at(F, instance, v, bary, e1, e2, s.smooth_, way, s.fabric);
    s.warp = b.turned ? b.across : b.warp;
    rest = t.mean;
    float4 look = float4(0.5f, t.warp, 0.0f, t.top);
    // Threads repeat, and flicker where a frame has fewer rays than threads. So their detail is that of the rays, not of the finished picture, which has more pixels.
    float2 pixel = float2(fp.width);
    float wide = s.wide;
    if (fp.width == 0.0f) {
        fp.dx /= F.detail;
        fp.dy /= F.detail;
        wide /= F.detail;
        pixel = float2(length(float2(dot(b.dx, fp.dx), dot(b.dx, fp.dy))), length(float2(dot(b.dy, fp.dx), dot(b.dy, fp.dy))));
    }
    float seen = (t.alike.x < 0.0f ? GRAIN_SEEN : THREADS_SEEN) * t.wide;
    if (b.said && F.threads != NO_TEXTURE && wide <= seen) {
        float2 at = b.at / t.wide, other, lean, dx = float2(0.0f), dy = float2(0.0f);
        float lod = 0.0f, share = scatter(t, at, other);
        if (fp.width == 0.0f) {
            dx = float2(dot(b.dx, fp.dx), dot(b.dy, fp.dx)) / t.wide;
            dy = float2(dot(b.dx, fp.dy), dot(b.dy, fp.dy)) / t.wide;
        } else lod = log2(max(fp.width / t.wide * tex_size(FABRIC_LOOK(s.fabric)).x, 1.0f));
        look = threads_at(FABRIC_LOOK(s.fabric), at, dx, dy, lod);
        lean = threads_at(FABRIC_LEAN(s.fabric), at, dx, dy, lod).xy;
        if (share > 0.0f) {
            look = mix(look, threads_at(FABRIC_LOOK(s.fabric), other, dx, dy, lod), share);
            lean += (threads_at(FABRIC_LEAN(s.fabric), other, dx, dy, lod).xy - lean) * share;
        }
        // They go over into their mean before they end.
        float ends = smoothstep(0.5f, 1.0f, wide / seen);
        look = mix(look, float4(0.5f, t.warp, t.mean / t.square, t.top), ends);
        lean = (lean * 2.0f - 1.0f) * (t.lean * (1.0f - ends));
        rest = clamp(look.b * t.square - dot(lean, lean), 0.0f, t.mean * 2.0f);
        s.n = normalize(s.n + b.across * lean.x + b.warp * lean.y);
    }
    s.warp_share = b.turned ? 1.0f - look.g : look.g;
    if (b.said) look.r *= spun_uneven(t, b.at, wide);
    // Clumps of raised fleece lean together. Keep the pile in cloth coordinates
    // and filter each scale before it becomes smaller than a pixel.
    if (b.said && s.fabric == FABRIC_FLEECE && wide < 0.007f) {
        float3 tuft = noise4_on(b.at * 263.0f, 17).xyz - 0.5f;
        float3 curl = noise4_on(b.at * 531.0f + tuft.xy, 19).xyz - 0.5f;
        float3 pile = tuft * shown(0.0055f, wide) + curl * shown(0.0028f, wide);
        s.n = normalize(s.n + 0.34f * (b.across * pile.x + b.warp * pile.y));
        look.r *= 1.0f + 0.39f * pile.z;
    }
    float3 color = s.diffuse;
    if (t.weft > 0.0f) {
        // The color is that of the face. In a dark cloth nearly all light can come from the weft, and in a light one the weft is no darker than the rest.
        float worn = saturate(1.0f - log(max(luminance(s.diffuse), 1e-4f)) / log(NEW_DENIM)), washed = saturate(worn / WASHED);
        float least = max(min(s.diffuse.r, min(s.diffuse.g, s.diffuse.b)), 1e-4f), white = max(0.95f, least);
        float weft = min(min(max(t.weft * mix(1.0f, WEFT_WASHED, washed), least), white), mix(WEFT_MOST.x, WEFT_MOST.y, washed) * least / (1.0f - t.warp));
        float3 warp = (s.diffuse - weft * (1.0f - t.warp)) / t.warp;
        if (b.said && !b.turned) {
            float2 part = pixel / DYE_SEEN.xy;
            warp = indigo(warp, worn, look.a, t, b.at, wide, pixel.x, exp(-dot(part, part) - min(pixel.x, pixel.y) / DYE_SEEN.z));
            look.r *= 1.0f + (noise4(float3(b.at.x * 260.0f, b.at.y * 14.0f, 3.0f)).x - 0.5f) * SLUBS * shown(0.004f, wide);
        }
        s.diffuse = mix(float3(weft), warp, s.warp_share);
    }
    // Slopes turn away from light by as much from far away, where they are only a number.
    s.diffuse = min(s.diffuse * between_threads(look.r * 2.0f, color) * (mix(1.0f, t.facing, min(rest / t.mean, 1.0f)) / t.facing), float3(0.95f));
}

// Hanika 2021, "Hacking the Shadow Terminator": how far the smooth surface that the normals of a triangle's corners describe
// is above its flat one. Light that starts there finds no edges of triangles where it grazes a face.
float3 smooth_lift(float3 a, float3 e1, float3 e2, float2 bary, float3 na, float3 nb, float3 nc) {
    return -(na * (min(dot(a, na), 0.0f) * (1.0f - bary.x - bary.y)) + nb * (min(dot(a - e1, nb), 0.0f) * bary.x) + nc * (min(dot(a - e2, nc), 0.0f) * bary.y));
}
float3 hit_lift(FRAME, Instance i, uint3 v, float2 bary, float3 e1, float3 e2) {
    float3 a = normalize(instance_normal(i, unpack_direction(F.vertices[v.x].normal))), b = normalize(instance_normal(i, unpack_direction(F.vertices[v.y].normal))), c = normalize(instance_normal(i, unpack_direction(F.vertices[v.z].normal)));
    return smooth_lift(e1 * bary.x + e2 * bary.y, e1, e2, bary, a, b, c) + normalize(a * (1.0f - bary.x - bary.y) + b * bary.x + c * bary.y) * F.materials[i.material].pits;
}

bool needs_lift(uint flags) { return (flags & (MATERIAL_PERSON | MATERIAL_STRANDS)) == MATERIAL_PERSON; }
float3 hit_lift(FRAME, Instance i, Hit h) {
    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 p = float3(F.positions[v.x]);
    return hit_lift(F, i, v, h.bary, instance_vector(i, float3(F.positions[v.y]) - p), instance_vector(i, float3(F.positions[v.z]) - p));
}
float3 hit_lift(FRAME, Hit h) {
    Instance i = F.instances[h.instance];
    if (!needs_lift(F.materials[i.material].flags)) return float3(0.0f);
    return hit_lift(F, i, h);
}

bool hit_is_skin(FRAME, Hit h) {
    Instance i = F.instances[h.instance];
    Material m = F.materials[i.material];
    if ((m.flags & MATERIAL_PERSON) == 0u || m.specular_texture == NO_TEXTURE) return skin_of(m, 0.0f) > 0.5f;
    uint3 v = triangle_vertices(F, i, h.primitive);
    TriangleUV coords = triangle_uv(F, h.instance, v);
    float2 uv = coords.a * (1.0f - h.bary.x - h.bary.y) + coords.b * h.bary.x + coords.c * h.bary.y;
    return tex_repeat(F.textures[m.specular_texture].t, uv, 2.0f).g > 0.5f;
}

float gloss_paint(float rough) { return max(rough * 0.45f, 0.1f); }

// The share of a surface that dust hides. It lies on what faces up as a thin film with small spots, and little of it clings to
// the sides. Rain takes it away. `facing` is the cosine that it is seen at: a flat view goes through more of the film.
#define DUST_COLOR float3(0.40f, 0.36f, 0.31f)
float dust_on(FRAME, float dust, float3 p, float up, float facing) {
    float spots = 0.25f * noise4(p * float3(5.0f, 5.0f, 3.0f)).x + 0.35f * noise4(p * 40.0f).x + 0.4f * noise4(p * 210.0f).x;
    float k = saturate(dust * (1.0f - saturate(F.wet)) * mix(0.04f, 1.0f, smoothstep(0.2f, 0.95f, up)) * (0.4f + 1.2f * spots));
    return 1.0f - pow(1.0f - k, 1.0f / max(facing, 0.08f));
}

Surface load_surface(FRAME, Hit h, float3 dir, Footprint fp) {
    Instance i = F.instances[h.instance];
    Material m = F.materials[i.material];
    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 p0 = instance_point(i, float3(F.positions[v.x]));
    float3 e1 = instance_point(i, float3(F.positions[v.y])) - p0, e2 = instance_point(i, float3(F.positions[v.z])) - p0;
    Vertex a = F.vertices[v.x], b = F.vertices[v.y], c = F.vertices[v.z];
    float wa = 1.0f - h.bary.x - h.bary.y;

    Surface s;
    s.lift = needs_lift(m.flags) ? hit_lift(F, i, v, h.bary, e1, e2) : float3(0.0f);
    s.p = p0 + e1 * h.bary.x + e2 * h.bary.y;
    float3 area = cross(e1, e2);
    float area2 = length(area);
    s.ng = area / max(area2, 1e-20f);
    bool back = dot(s.ng, dir) > 0.0f;
    if (back) s.ng = -s.ng;

    float3 n = unpack_direction(a.normal) * wa + unpack_direction(b.normal) * h.bary.x + unpack_direction(c.normal) * h.bary.y;
    n = normalize(instance_normal(i, n));
    float3 t = unpack_direction(a.tangent & 0xfffeffffu) * wa + unpack_direction(b.tangent & 0xfffeffffu) * h.bary.x + unpack_direction(c.tangent & 0xfffeffffu) * h.bary.y;
    t = instance_vector(i, t);
    float side = (a.tangent & 0x10000u) != 0u ? -1.0f : 1.0f;
    if (fp.width == 0.0f && (m.fabric != NO_FABRIC || m.fabric_texture != NO_TEXTURE || is_worn(m))) round_off(fp, dir, n, s.ng);

    TriangleUV coords = triangle_uv(F, h.instance, v);
    float2 ua = coords.a, du1 = coords.b - ua, du2 = coords.c - ua;
    Texels at;
    at.uv = ua + du1 * h.bary.x + du2 * h.bary.y;
    if ((m.flags & MATERIAL_RUNS) != 0u) at.uv.x += floor(saturate(fract(F.time / 8.0f) * 4.0f - 3.0f) * SIGN_STEPS) / SIGN_STEPS;
    at.width = fp.width;
    at.dx = float2(0.0f);
    at.dy = float2(0.0f);
    at.density = abs(du1.x * du2.y - du1.y * du2.x) / max(area2, 1e-20f);
    if (fp.width == 0.0f) {
        // DLSS puts many frames together, and NVIDIA's guide asks for one mip finer than the full picture for it.
        float k = (F.denoiser == DENOISER_DLSS ? 0.5f : 1.0f) / max(area2 * area2, 1e-20f);
        at.dx = du1 * (dot(cross(fp.dx, e2), area) * k) + du2 * (dot(cross(e1, fp.dx), area) * k);
        at.dy = du1 * (dot(cross(fp.dy, e2), area) * k) + du2 * (dot(cross(e1, fp.dy), area) * k);
    }

    float3 base = m.base, spec = m.specular;
    float rough = m.roughness, skin = 0.0f, wet = 0.0f;
    if (m.base_texture != NO_TEXTURE && (m.flags & MATERIAL_LAND) == 0u) base *= texture_rgb(F, m.base_texture, at);
    if (m.specular_texture != NO_TEXTURE) {
        float4 x = texture_rgba(F, m.specular_texture, placed(F, m, PLACED_SPECULAR, at));
        if ((CAMERA_OMITS & OMIT_SKIN) == 0u && (m.flags & MATERIAL_PERSON) != 0u) {
            skin = x.g;
            wet = skin * (1.0f - x.a);
            rough = person_roughness(m, x.r, skin, 1.0f - x.a);
        }
        else if ((m.flags & MATERIAL_METAL_ROUGH) != 0u) { rough *= x.g; spec.x *= x.b; }
        else { spec *= x.rgb; rough = 1.0f - (1.0f - rough) * x.a; }
    } else if ((CAMERA_OMITS & OMIT_SKIN) == 0u) skin = skin_of(m, 0.0f);
    s.fabric = fabric_at(F, m, at.uv);
    if (skin >= 0.5f || s.fabric == NO_FABRIC_AT_ALL) s.fabric = NO_FABRIC;
    base = dyed(m, base, skin);
    if ((m.flags & MATERIAL_METAL_ROUGH) != 0u) {
        s.metal = spec.x;
        s.diffuse = base * (1.0f - s.metal);
        s.f0 = mix(float3(m.specular.y), base, s.metal);
    } else {
        // Both layers together reflect no more than they get.
        s.f0 = max(spec, float3(0.02f));
        s.diffuse = base * (1.0f - max3(s.f0));
        s.metal = metal_in(s.f0);
    }
    // What one yarn mirrors falls on the next, so dark cloth keeps most of it.
    if (is_worn(m) && s.fabric == NO_FABRIC) s.f0 *= mix(0.3f, 1.0f, saturate(luminance(s.diffuse) * 4.0f));
    if (skin > 0.0f) s.f0 = mix(s.f0, float3(0.028f), skin);
    if ((m.flags & MATERIAL_EYE) != 0u) rough = EYE_ROUGHNESS;
    if ((m.flags & MATERIAL_PAINT) != 0u) { rough = gloss_paint(rough); s.f0 = max(s.f0, float3(0.04f)); }

    LandLook land;
    bool ground = (CAMERA_OMITS & OMIT_LAND) == 0u && (m.flags & MATERIAL_LAND) != 0u, layered = ground && m.strand_texture != NO_TEXTURE;
    if (layered) {
        land = land_look(F, m.strand_texture, s.p, dot(n, s.ng) < 0.0f ? -n : n, fp.width, fp.dx, fp.dy, m.depth > 0.5f);
        base = land.color;
        rough = land.rough;
    } else if (ground) base = land_mean_at(F, s.p, n.y, m.depth > 0.5f);
    if (ground) {
        s.f0 = float3(0.03f);
        if (F.land_map != NO_TEXTURE) land_by_water(F, s.p, base, rough, s.f0);
        s.diffuse = base;
    }
    // What someone changed by eye. Eyes stay as wet as they are, and metal mirrors as much as before.
    s.diffuse = min(s.diffuse * m.bright, max(s.diffuse, float3(0.9f)));
    rough = saturate(rough + m.rougher * (1.0f - wet));
    if (m.shine != 1.0f) s.f0 = min(s.f0 * mix(m.shine, 1.0f, (m.flags & MATERIAL_METAL_ROUGH) != 0u && !ground ? spec.x : 0.0f), float3(1.0f));

    bool matte = is_matte(m, skin);
    s.relief = 0.0f;

    // Both normals turn to the side that is seen. That of a strand points out of the hair, whichever way its ribbon lies.
    bool carved = (m.flags & MATERIAL_CARVED) != 0u;
    // A fold of a carved wall may show its back.
    if (carved ? dot(area, dir) > 0.0f && dot(n, dir) > 0.0f : dot(n, s.ng) < 0.0f && (m.flags & MATERIAL_STRANDS) == 0u) n = -n;
    s.smooth_ = n;
    if ((m.flags & MATERIAL_PERSON) != 0u || carved) s.ng = n;
    if (layered) n = land.n;
    if (m.normal_texture != NO_TEXTURE) {
        float3 mean = texture_rgb(F, m.normal_texture, placed(F, m, PLACED_NORMAL, at)) * 2.0f - 1.0f;
        float2 xy = mean.xy;
        if ((m.flags & (MATERIAL_PERSON | MATERIAL_FOLIAGE)) == 0u && mean.z > 0.0f) {
            // Normals that differ within the pixel average to a shorter one: Banerjee et al. 2005 and Toksvig 2005.
            float l = min(length(mean), 1.0f);
            s.relief = clamp(2.0f * (1.0f - l * l) / max(l * (3.0f - l * l), 1e-3f) - 0.01f, 0.0f, 0.15f);
        }
        float3 tt = t - n * dot(n, t);
        float len = length(tt);
        if (len > 1e-6f) {
            tt /= len;
            float3 bn = cross(n, tt) * side;
            n = normalize(tt * xy.x + bn * xy.y + n * sqrt(saturate(1.0f - dot(xy, xy))));
        }
    }
    s.wide = fp.width > 0.0f ? fp.width : max(length(fp.dx), length(fp.dy));
    s.warp = float3(0.0f);
    s.warp_share = 0.0f;
    // What is too small for the pixel makes the surface rougher.
    if (s.fabric != NO_FABRIC) {
        float rest;
        s.n = n;
        weave(F, s, h.instance, v, h.bary, e1, e2, warp_at(F, m, at.uv), fp, rest);
        n = s.n;
        s.relief = min(s.relief + rest, 0.3f);
    } else if (skin > 0.5f && wet < 0.5f) {
        float seen;
        n = normalize(n + fine_slope(F, h.instance, v, h.bary, e1, e2, s.wide, seen));
        rough = sqrt(sqrt(sq(sq(rough)) + sq(PORE_SLOPE * 0.1f) * (1.0f - pores_seen(s.wide)) + sq(CREASE_SLOPE * 0.4f) * (1.0f - seen)));
    }
    s.coat = (CAMERA_OMITS & OMIT_COAT) == 0u ? m.coat : 0.0f;
    s.coat_roughness = m.coat_roughness;
    if (s.coat > 0.0f) {
        // Paint has no surface of its own below varnish of the same density, but flakes of metal still shine.
        float3 below = ((m.flags & MATERIAL_METAL_ROUGH) != 0u ? base : s.f0) * s.metal;
        s.f0 = mix(s.f0, below, s.coat);
        rough = max(rough, 0.25f);
    }
    if (m.dust > 0.0f) {
        float k = dust_on(F, m.dust, float3(F.positions[v.x]) * wa + float3(F.positions[v.y]) * h.bary.x + float3(F.positions[v.z]) * h.bary.y, s.smooth_.y, abs(dot(s.smooth_, dir)));
        s.diffuse = mix(s.diffuse, DUST_COLOR, k);
        s.f0 = mix(s.f0, float3(0.04f), k);
        s.metal *= 1.0f - k;
        s.coat *= 1.0f - k;
        rough = mix(rough, 1.0f, k);
    }
    s.roughness = clamp(sqrt(sqrt(sq(sq(rough)) + s.relief)), 0.03f, 1.0f);
    // A shading normal that faces away from the viewer would show black edges, so it is bent back.
    float facing = -dot(n, dir);
    if (facing < 0.02f) n = normalize(n + dir * (facing - 0.02f));
    s.n = n;
    // Fibers that stand off cloth catch light where it is seen from the side, in the color of the cloth.
    if (is_worn(m) && skin < 0.5f && s.fabric == NO_FABRIC) s.diffuse *= 1.0f + 0.7f * saturate(rough * 2.0f - 1.0f) * pow(saturate(1.0f + dot(n, dir)), 3.0f);

    s.emissive = float3(0.0f);
    s.light = NO_LIGHT;
    if (i.first_light != NO_LIGHT) {
        s.emissive = float3(m.emissive) * lamp_power(F, m.flags);
        if (m.emissive_texture != NO_TEXTURE) s.emissive *= texture_rgb(F, m.emissive_texture, placed(F, m, PLACED_EMISSIVE, at));
        // Curtains are brighter where a lamp is near behind them.
        if ((m.flags & MATERIAL_CURTAIN) != 0u) s.emissive *= exp2(4.0f * (noise4(s.p * float3(1.1f, 0.7f, 1.1f)).x - 0.55f));
        s.emissive *= beam_towards(m.flags, cross(e1, e2), -dir);
        s.light = i.first_light == UNLISTED ? NO_LIGHT : i.first_light + h.primitive;
    }
    s.strand = (m.flags & MATERIAL_STRANDS) != 0u ? normalize(t) : float3(0.0f);
    // The texture has the color of hair on the whole, with the light in it that single fibers mirror. Some of the rest goes
    // on into the hair, as `hair_spread` says, and does not come back.
    if ((m.flags & MATERIAL_STRANDS) != 0u) s.diffuse = min(max(s.diffuse - float3(0.6f * HAIR_F0), s.diffuse * 0.3f) * 1.4f, float3(0.95f));
    if (m.strand_texture != NO_TEXTURE && !ground && fp.width == 0.0f && skin < 0.5f) {
        float2 x = texture_rgb(F, m.strand_texture, at).xy * 2.0f - 1.0f;
        float clear_ = length(x);
        if (clear_ > 0.2f) {
            float turn = 0.5f * atan2(x.y, x.x), cu = cos(turn), cv = sin(turn);
            float3 along = (e1 * (cu * du2.y - cv * du2.x) + e2 * (cv * du1.x - cu * du1.y)) * (du1.x * du2.y - du1.y * du2.x < 0.0f ? -1.0f : 1.0f);
            float far_ = length(along);
            // The tip is the end that is lower in the pose in which someone was modeled.
            uint3 rest = v.x >= F.first_bent && v.x < F.first_blown ? v - F.figure_parts[h.instance - F.first_figure].rest_shift : v;
            float y0 = float3(F.positions[rest.x]).y, up = (float3(F.positions[rest.y]).y - y0) * (cu * du2.y - cv * du2.x) + (float3(F.positions[rest.z]).y - y0) * (cv * du1.x - cu * du1.y);
            if (far_ > 1e-12f) s.strand = along * ((up * (du1.x * du2.y - du1.y * du2.x) > 0.0f ? -1.0f : 1.0f) / far_);
            // Strands lie at slightly different angles, and those that differ in color differ in that too.
            Texels wide = at;
            wide.dx = at.dx * 6.0f + float2(0.004f, 0.0f);
            wide.dy = at.dy * 6.0f + float2(0.0f, 0.004f);
            float apart = log2((luminance(texture_rgb(F, m.base_texture, at)) + 0.004f) / (luminance(texture_rgb(F, m.base_texture, wide)) + 0.004f));
            // Cropped hair stands up. The highlight then shows at the outline of the head, and what is seen from the front is
            // the gaps between hairs.
            s.strand = normalize(s.strand + s.smooth_ * (clamp(apart * 0.25f, -0.3f, 0.3f) + (clear_ < 0.75f ? 1.4f : 0.0f)));
        }
    }
    // A pixel that is wider than a wisp shows strands that lean different ways.
    if (dot(s.strand, s.strand) > 0.0f) s.roughness = HAIR_ROUGHNESS * sqrt(1.0f + sq(saturate(100.0f * (fp.width > 0.0f ? fp.width : min(length(fp.dx), length(fp.dy))))));
    s.stone = no_stone();
    if (m.stones != NO_TEXTURE) s.stone = stone_at(F, m.stones, at.uv, 0.5f * log2(max(at.density, 1e-12f)) + log2(s.wide));
    s.through = float3(0.0f);
    bool thin = (CAMERA_OMITS & OMIT_CLOTH) == 0u && passes_light(m);
    if (thin) {
        float3 back;
        s.through = thin_spread(m, s.fabric, s.diffuse, back);
        s.diffuse = back;
    }
    if ((m.flags & MATERIAL_FOLIAGE) != 0u) {
        float3 on_plant = leaf_place(F, i, h.instance, v, h.bary);
        s.diffuse = (m.flags & MATERIAL_GROWN) != 0u ? grown_color(s.diffuse, at.uv, on_plant, s.wide) : leaf_color(s.diffuse, on_plant, s.wide);
        // Wax.
        s.f0 = max(s.f0, float3(0.04f));
    }
    s.depth = m.depth;
    s.tint = base;
    if ((CAMERA_OMITS & OMIT_WATER) == 0u && (m.flags & MATERIAL_WATER) != 0u) {
        // `depth` becomes the share of foam, `relief` the slopes that are too small for the pixel, and `coat_roughness` how
        // much water there is below the surface.
        Water w = water_at(F, s.p, m.liquid, s.wide);
        float below = dir.y > 0.0f ? -1.0f : 1.0f;
        s.n = normalize(float3(-w.slope.x, 1.0f, -w.slope.y)) * below;
        s.smooth_ = float3(0.0f, below, 0.0f);
        float facing_ = -dot(s.n, dir);
        if (facing_ < 0.02f) s.n = normalize(s.n + dir * (facing_ - 0.02f));
        s.depth = w.foam;
        s.relief = w.rest;
        s.coat_roughness = w.depth;
        s.tint = float3(1.0f);
    }
    s.flags = (m.flags & ~SURFACE_BACK) | (thin ? MATERIAL_CLOTH : 0u) | (skin > 0.5f ? MATERIAL_SKIN : 0u) | (matte ? SURFACE_MATTE : 0u) | (back ? SURFACE_BACK : 0u);
#ifdef GAME_MATERIAL
    game_material(F, h.instance, i.material, s.p, at.uv, s.n, s.diffuse, s.f0, s.roughness);
#endif
    return s;
}
