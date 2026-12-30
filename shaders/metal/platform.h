// What the shared shaders need of the Metal shading language. `shaders/slang/platform.h` is its counterpart.
#include <metal_stdlib>
#include <metal_raytracing>
using namespace metal;

#define INOUT(T) thread T&
#define OUT(T) thread T&
#define FRAME constant Frame& F
#define SHARED_CONST constant
#define DEVICE_PTR(T) device T*
#define PAD(name)
#define UNROLL _Pragma("clang loop unroll(full)")
inline half4 load_half4(const device half4* p, uint i) { return p[i]; }
inline void store_half4(device half4* p, uint i, half4 v) { p[i] = v; }
struct Pair { half4 a, b; };
inline Pair load_pair(const device half4* p, uint i) { return *(const device Pair*)(p + i); }

#define asuint(x) as_type<uint>(x)
#define asfloat(x) as_type<float>(x)
#define asint(x) as_type<int>(x)
#define asfloat3(x) as_type<float3>(x)
#define pack_half2(x) as_type<uint>(half2(x))
#define unpack_half2(x) float2(as_type<half2>(x))

#define TEXTURE texture2d<float, access::sample>
#define IMAGE texture2d<float, access::write>
#define IMAGE_RW texture2d<float, access::read_write>
#define VOLUME texture3d<float, access::sample>
#define VOLUME_OUT texture3d<float, access::write>
#define ACCEL raytracing::instance_acceleration_structure

// The functions that decide whether a ray stops at a leaf or a hair, for rays that look and for rays that carry light.
// `new_ray_pipeline` in `pkg/metal/metal.blood` fills it.
typedef raytracing::intersection_function_table<raytracing::instancing, raytracing::triangle_data> HoleTest;
struct Holes { HoleTest sight, light; };
#define HOLES constant Holes& holes

struct Push { uint a, b, c, d; };
struct Tex { TEXTURE t; };
struct Image { IMAGE_RW t; };

#define KERNEL(name) kernel void name(constant Frame& F [[buffer(0)]], constant Push& push [[buffer(1)]], uint2 px [[thread_position_in_grid]])
// For kernels whose rays meet leaves and hair, which `HOLE_KERNELS` in `pkg/render/renderer.blood` lists.
#define KERNEL_HOLES(name) kernel void name(constant Frame& F [[buffer(0)]], constant Push& push [[buffer(1)]], constant Holes& holes [[buffer(2)]], uint2 px [[thread_position_in_grid]])
// For work along a line or a list, which only uses `px.x`.
#define KERNEL_LINE(name) KERNEL(name)
#define KERNEL_LINE_HOLES(name) KERNEL_HOLES(name)

constexpr sampler s_repeat(filter::linear, mip_filter::linear, address::repeat, max_anisotropy(1));
constexpr sampler s_aniso(filter::linear, mip_filter::linear, address::repeat, max_anisotropy(8));
constexpr sampler s_clamp(filter::linear, mip_filter::linear, address::clamp_to_edge);

#define tex_read(t, p) (t).read(uint2(p))
#define tex_write(t, p, v) (t).write((v), uint2(p))
#define tex_repeat(t, uv, l) (t).sample(s_repeat, (uv), metal::level(l))
#define tex_aniso(t, uv, dx, dy) (t).sample(s_aniso, (uv), gradient2d((dx), (dy)))
#define tex_clamp(t, uv) (t).sample(s_clamp, (uv), metal::level(0.0f))
#define tex_clamp_lod(t, uv, l) (t).sample(s_clamp, (uv), metal::level(l))
#define volume_repeat(t, uvw) (t).sample(s_repeat, (uvw), metal::level(0.0f))
#define volume_clamp(t, uvw) (t).sample(s_clamp, (uvw), metal::level(0.0f))
#define volume_write(t, p, v) (t).write((v), uint3(p))
#define tex_size(t) float2((t).get_width(), (t).get_height())

#define atomic_add(p, v) atomic_fetch_add_explicit((device atomic_uint*)&(p), (v), memory_order_relaxed)
#define atomic_take(p, v) atomic_exchange_explicit((device atomic_uint*)&(p), (v), memory_order_relaxed)
#define atomic_and(p, v) atomic_fetch_and_explicit((device atomic_uint*)&(p), (v), memory_order_relaxed)
#define atomic_most(p, v) atomic_fetch_max_explicit((device atomic_uint*)&(p), (v), memory_order_relaxed)
#define atomic_least(p, v) atomic_fetch_min_explicit((device atomic_uint*)&(p), (v), memory_order_relaxed)
#define atomic_get(p) atomic_load_explicit((device atomic_uint*)&(p), memory_order_relaxed)
static inline uint atomic_claim_at(device uint* p, uint expected, uint desired) {
    uint found = expected;
    while (!atomic_compare_exchange_weak_explicit((device atomic_uint*)p, &found, desired, memory_order_relaxed, memory_order_relaxed)) {
        if (found != expected) return found;
    }
    return expected;
}
#define atomic_claim(p, expected, desired) atomic_claim_at(&(p), (expected), (desired))
