// What clothes are made of. `pkg/scene/fabrics.blood` has the same numbers.

#define NO_FABRIC 0u
// Woven of cotton, one thread over and one under: shirts, sheets and tablecloths.
#define FABRIC_COTTON 1u
// Slanted ridges, as in chinos and work jackets.
#define FABRIC_TWILL 2u
// Twill of blue warp and white weft.
#define FABRIC_DENIM 3u
// Fine stitches in columns: T-shirts.
#define FABRIC_JERSEY 4u
// Columns that stand out and lie deep by turns: cuffs, hems and collars.
#define FABRIC_RIB 5u
// Thick yarn in large stitches: sweaters and hats of wool.
#define FABRIC_KNIT 6u
// Brushed until the fibers stand up: hoodies and fleece jackets.
#define FABRIC_FLEECE 7u
// Woven of wool and milled until the threads hardly show: coats.
#define FABRIC_WOOL 8u
#define FABRIC_CORDUROY 9u
// Fine, smooth threads that shine: the shells of rain jackets and padded ones.
#define FABRIC_NYLON 10u
// Long threads on top that shine along one way: ties and linings.
#define FABRIC_SATIN 11u
#define FABRIC_LINEN 12u
#define FABRIC_LEATHER 13u
// Fine threads without twist, one over and one under, with a soft gloss: scarves and light curtains.
#define FABRIC_SILK 14u
#define FABRICS 15u
// What someone changed to be no fabric, whatever a picture says of it.
#define NO_FABRIC_AT_ALL 15u

// Half a turn has so many ways for the warp to run. Where a garment turns slowly, its threads stay straight and break between two of them,
// as they do where a tailor sews two pieces together.
#define WARP_WAYS 32.0f
// The mip that says it, without the errors of single texels.
#define WARP_LOD 4.0f

// The fabric at a place of a texture, where the material is not all of one.
uint fabric_at(FRAME, Material m, float2 uv) {
    if ((CAMERA_OMITS & OMIT_FABRIC) != 0u) return NO_FABRIC;
    if (m.fabric != NO_FABRIC || m.fabric_texture == NO_TEXTURE) return m.fabric;
    float2 size = tex_size(F.textures[m.fabric_texture].t);
    return min(uint(tex_read(F.textures[m.fabric_texture].t, uint2(min(fract(uv) * size, size - 1.0f))).r * (255.0f / 16.0f) + 0.5f), FABRICS - 1u);
}

// Which way its warp runs there.
float2 warp_at(FRAME, Material m, float2 uv) {
    if (m.fabric_texture == NO_TEXTURE) return float2(0.0f, 1.0f);
    float2 x = tex_repeat(F.textures[m.fabric_texture].t, uv, WARP_LOD).gb - 0.5f;
    float turn = floor(0.5f * atan2(x.y, x.x) * (WARP_WAYS / PI) + 0.5f) * (PI / WARP_WAYS);
    return float2(sin(turn), cos(turn));
}

#include "core/threads.h"

// The pictures: how the surface leans, and its shade, its share of warp, the square of its slope and its height.
#define FABRIC_LEAN(fabric) F.textures[F.threads + 2u * (fabric) - 2u].t
#define FABRIC_LOOK(fabric) F.textures[F.threads + 2u * (fabric) - 1u].t
// Pixels wider than this share of a picture show the mean of all threads. Pile and grain can be moved from spot to spot to anywhere, so that nobody sees them repeat, and what is uneven
// in them is seen from further away.
#define THREADS_SEEN 0.08f
#define GRAIN_SEEN 0.2f

// Whether the weft lies on top on the back of a fabric, as most of the warp does on its face. The face is the side that its triangles turn counterclockwise.
bool weft_behind(uint fabric) { return fabric == FABRIC_TWILL || fabric == FABRIC_DENIM || fabric == FABRIC_SATIN; }

// A place on a bolt of cloth, across its warp and along it in meters, how that changes over the surface, and which ways across and along
// are in the world. `n` is the side that is seen. Where nothing says how threads run they are not `said`, and the warp is only some way.
struct Bolt { float2 at; float3 dx, dy, across, warp; bool said, turned; };
Bolt bolt_at(FRAME, uint instance, uint3 v, float2 bary, float3 e1, float3 e2, float3 n, float2 way, uint fabric) {
    if (v.x >= F.first_blown) v -= F.wind_shifts[instance - F.first_swing];
    else if (v.x >= F.first_bent) v -= F.figure_parts[instance - F.first_figure].rest_shift;
    v -= F.first_cloth;
    float2 at = float2(0.0f), d1 = float2(0.0f), d2 = float2(0.0f);
    if (max(v.x, max(v.y, v.z)) < F.cloth_count) {
        at = F.cloth[v.x];
        d1 = float2(F.cloth[v.y]) - at;
        d2 = float2(F.cloth[v.z]) - at;
        at += d1 * bary.x + d2 * bary.y;
    }
    float2 side = float2(way.y, -way.x);
    float3 area = cross(e1, e2);
    float k = 1.0f / max(dot(area, area), 1e-20f);
    float3 g1 = cross(e2, area) * k, g2 = cross(area, e1) * k;
    Bolt b;
    b.at = float2(dot(at, side), dot(at, way));
    b.dx = g1 * dot(d1, side) + g2 * dot(d2, side);
    b.dy = g1 * dot(d1, way) + g2 * dot(d2, way);
    b.said = dot(b.dy, b.dy) > 0.0f;
    b.turned = weft_behind(fabric) && dot(area, n) < 0.0f;
    if (!b.said) {
        basis(n, b.across, b.warp);
        return b;
    }
    b.warp = normalize(b.dy - n * dot(n, b.dy) + float3(1e-9f));
    b.across = cross(n, b.warp);
    // A piece whose picture is a mirror image has slants that go the right way too.
    if (dot(b.dx, b.across) < 0.0f) {
        b.at.x = -b.at.x;
        b.dx = -b.dx;
    }
    // Where the warp goes over three threads and under one, the weft does so on the back. That is the same picture after a quarter turn.
    if (b.turned) {
        float2 seen = b.at;
        float3 dx = b.dx, across = b.across;
        b.at = float2(seen.y, -seen.x);
        b.dx = b.dy;
        b.dy = -dx;
        b.across = b.warp;
        b.warp = -across;
    }
    return b;
}

// The picture is moved from spot to spot, which hides that it repeats: after Quilez 2015, "Texture repetition". Pile and grain have no threads that
// would break, and weaves go on where they are moved by whole repeats. `at` becomes the place in the picture for this spot, and `other` that for the
// one that it goes over into, whose share comes back.
float scatter(Threads t, INOUT(float2) at, OUT(float2) other) {
    other = at;
    if (t.alike.x == 0.0f) return 0.0f;
    float k = noise4(float3(at * 1.3f, 0.5f)).x * 7.0f, i = floor(k);
    float2 by = dice4(hash1(uint(i))).xy, next = dice4(hash1(uint(i) + 1u)).xy;
    if (t.alike.x > 0.0f) {
        by = floor(by * t.alike) / t.alike;
        next = floor(next * t.alike) / t.alike;
    }
    other += next;
    at += by;
    return smoothstep(0.3f, 0.7f, k - i);
}
