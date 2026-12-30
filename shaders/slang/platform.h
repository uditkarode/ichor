// What the shared shaders need of Slang, for SPIR-V and DXIL. `shaders/metal/platform.h` is its counterpart.
//
// Structs in buffers have to be packed by their scalars: compile with -fvk-use-scalar-layout.

#define INOUT(T) inout T
#define OUT(T) out T
#define FRAME ConstantBuffer<Frame> F
#define SHARED_CONST static const
#define DEVICE_PTR(T) T*
#define PAD(name) uint name;
#define UNROLL [ForceUnroll]
// Buffers of groups of four halves, which are aligned by eight bytes, and pairs of them by sixteen.
half4 load_half4(half4* p, uint i) { return loadAligned<8>(p + i); }
void store_half4(half4* p, uint i, half4 v) { storeAligned<8>(p + i, v); }
struct Pair { half4 a, b; };
Pair load_pair(half4* p, uint i) { uint4 v = loadAligned<16>((uint4*)(p + i)); Pair r = { bit_cast<half4>(v.xy), bit_cast<half4>(v.zw) }; return r; }

typealias packed_float3 = float3;
typealias packed_float2 = float2;

float mix(float a, float b, float k) { return lerp(a, b, k); }
float3 mix(float3 a, float3 b, float k) { return lerp(a, b, float3(k)); }
float4 mix(float4 a, float4 b, float k) { return lerp(a, b, float4(k)); }
uint pack_half2(float2 v) { return f32tof16(v.x) | (f32tof16(v.y) << 16); }
float2 unpack_half2(uint v) { return float2(f16tof32(v & 0xffffu), f16tof32(v >> 16)); }

// A handle is the place of a texture in the tables of `pkg/vulkan`: textures to read in binding 2, images to write in
// binding 3. Neighbouring threads can use different ones.
export T getDescriptorFromHandle<T>(DescriptorHandle<T> handle) where T : IOpaqueDescriptor {
    return defaultGetDescriptorFromHandle(nonuniform(handle), BindlessDescriptorOptions.None);
}

#define TEXTURE DescriptorHandle<Texture2D<float4>>
#define IMAGE DescriptorHandle<RWTexture2D<float4>>
#define IMAGE_RW DescriptorHandle<RWTexture2D<float4>>
#define VOLUME DescriptorHandle<Texture3D<float4>>
#define VOLUME_OUT DescriptorHandle<RWTexture3D<float4>>
#define ACCEL DescriptorHandle<RaytracingAccelerationStructure>

// Metal has functions here that decide whether a ray stops at a leaf or a hair. Ray queries call `alpha_stops` themselves.
struct Holes { uint none; };
#define HOLES Holes holes

struct Push { uint a, b, c, d; };
struct Tex { TEXTURE t; };
struct Image { IMAGE_RW t; };

struct Constants { uint a, b, c, d; uint width, height; };
[[vk::push_constant]] ConstantBuffer<Constants> constants;
[[vk::binding(0, 2)]] ConstantBuffer<Frame> the_frame;

#define KERNEL_GROUP(name, w, h) \
    [shader("compute")] [numthreads(w, h, 1)] void name(uint3 id : SV_DispatchThreadID) { \
        if (id.x >= constants.width || id.y >= constants.height) return; \
        Push push = { constants.a, constants.b, constants.c, constants.d }; \
        name##_at(the_frame, push, id.xy); \
    } \
    void name##_at(FRAME, Push push, uint2 px)
#define KERNEL(name) KERNEL_GROUP(name, 8, 8)
#define KERNEL_LINE(name) KERNEL_GROUP(name, 64, 1)
#define KERNEL_GROUP_HOLES(name, w, h) \
    void name##_holes(FRAME, Push push, Holes holes, uint2 px); \
    KERNEL_GROUP(name, w, h) { Holes holes = {}; name##_holes(F, push, holes, px); } \
    void name##_holes(FRAME, Push push, Holes holes, uint2 px)
#define KERNEL_HOLES(name) KERNEL_GROUP_HOLES(name, 8, 8)
#define KERNEL_LINE_HOLES(name) KERNEL_GROUP_HOLES(name, 64, 1)

[[vk::binding(0, 1)]] SamplerState s_repeat;
[[vk::binding(1, 1)]] SamplerState s_aniso;
[[vk::binding(2, 1)]] SamplerState s_clamp;

float4 read_texel(TEXTURE t, uint2 p) { return t.Load(int3(int2(p), 0)); }
float4 read_texel(IMAGE t, uint2 p) { return t.Load(int2(p)); }
void write_texel(IMAGE t, uint2 p, float4 v) { t.Store(p, v); }
float2 size_of_texture(TEXTURE t) { uint w, h; t.GetDimensions(w, h); return float2(float(w), float(h)); }

#define tex_read(t, p) read_texel((t), uint2(p))
#define tex_write(t, p, v) write_texel((t), uint2(p), (v))
#define tex_repeat(t, uv, l) (t).SampleLevel(s_repeat, (uv), (l))
#define tex_aniso(t, uv, dx, dy) (t).SampleGrad(s_aniso, (uv), (dx), (dy))
#define tex_clamp(t, uv) (t).SampleLevel(s_clamp, (uv), 0.0f)
#define tex_clamp_lod(t, uv, l) (t).SampleLevel(s_clamp, (uv), (l))
#define volume_repeat(t, uvw) (t).SampleLevel(s_repeat, (uvw), 0.0f)
#define volume_clamp(t, uvw) (t).SampleLevel(s_clamp, (uvw), 0.0f)
#define volume_write(t, p, v) (t).Store(uint3(p), (v))
#define tex_size(t) size_of_texture(t)

uint atomic_add_at(uint* p, uint v) { uint before; InterlockedAdd(*p, v, before); return before; }
uint atomic_take_at(uint* p, uint v) { uint before; InterlockedExchange(*p, v, before); return before; }
void atomic_and_at(uint* p, uint v) { InterlockedAnd(*p, v); }
void atomic_most_at(uint* p, uint v) { InterlockedMax(*p, v); }
void atomic_least_at(uint* p, uint v) { InterlockedMin(*p, v); }
uint atomic_get_at(uint* p) { uint before; InterlockedOr(*p, 0u, before); return before; }
uint atomic_claim_at(uint* p, uint expected, uint desired) { uint found; InterlockedCompareExchange(*p, expected, desired, found); return found; }
#define atomic_add(p, v) atomic_add_at(&(p), (v))
#define atomic_take(p, v) atomic_take_at(&(p), (v))
#define atomic_and(p, v) atomic_and_at(&(p), (v))
#define atomic_most(p, v) atomic_most_at(&(p), (v))
#define atomic_least(p, v) atomic_least_at(&(p), (v))
#define atomic_get(p) atomic_get_at(&(p))
#define atomic_claim(p, expected, desired) atomic_claim_at(&(p), (expected), (desired))
