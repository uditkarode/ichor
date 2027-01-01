// The first four words of a cluster are instance, first triangle, count
// and a packed detail index and cutout bit. Six more words hold the local box. See visibility.blood.
#define CLUSTER_WORDS 10u
#define DETAIL_WORDS 10u
#define DRAW_WORDS 6u

uint draw_flags(FRAME, uint id) {
    if (id < F.first_mover) return 11u;
    return F.draw_flags[id - F.first_mover];
}

// One group per deforming range. Hidden poses need no vertex reads.
// Measure after all writes to positions, including the cloth solver.
groupshared float3 bounds_min[64];
groupshared float3 bounds_max[64];
[shader("compute")]
[numthreads(64,1,1)]
void measure_clusters(uint group : SV_GroupID, uint lane : SV_GroupIndex) {
    uint k = the_frame.clusters[the_frame.cluster_count * CLUSTER_WORDS + constants.a + group];
    uint* range = the_frame.clusters + k * CLUSTER_WORDS;
    if ((draw_flags(the_frame, range[0]) & 4u) == 0u) return;
    Instance inst = the_frame.instances[range[0]];
    float3 low = float3(1e30f), high = -low;
    for (uint t = lane; t < range[2]; t += 64u) {
        uint3 ids = triangle_vertices(the_frame, inst, range[1] + t);
        float3 a = the_frame.positions[ids.x], b = the_frame.positions[ids.y], c = the_frame.positions[ids.z];
        low = min(low, min(min(a,b),c));
        high = max(high, max(max(a,b),c));
    }
    bounds_min[lane] = low;
    bounds_max[lane] = high;
    for (uint step = 32u; step > 0u; step >>= 1u) {
        GroupMemoryBarrierWithGroupSync();
        if (lane < step) {
            bounds_min[lane] = min(bounds_min[lane], bounds_min[lane + step]);
            bounds_max[lane] = max(bounds_max[lane], bounds_max[lane + step]);
        }
    }
    if (lane == 0u) {
        for (uint axis = 0u; axis < 3u; ++axis) {
            range[4u + axis] = asuint(bounds_min[0][axis]);
            range[7u + axis] = asuint(bounds_max[0][axis]);
        }
    }
}

struct Bounds { float3 center, extent; };
Bounds world_bounds(Instance inst, uint* range) {
    float3 low = asfloat(uint3(range[4],range[5],range[6]));
    float3 high = asfloat(uint3(range[7],range[8],range[9]));
    float3 e = (high - low) * 0.5f;
    Bounds b;
    b.center = instance_point(inst, (low + high) * 0.5f);
    b.extent = abs(inst.x) * e.x + abs(inst.y) * e.y + abs(inst.z) * e.z;
    b.extent += (abs(b.center) + b.extent + 1.0f) * 2e-6f;
    return b;
}

// Orthographic shadow bounds use the same snapped origin as the vertices.
// A caster can be behind the eye or entirely outside the camera's view.
bool shadow_visible(FRAME, Bounds b, bool fixed) {
    float3 light = F.sun_direction;
    float3 x = normalize(cross(light, abs(light.y) < 0.99f ? float3(0,1,0) : float3(1,0,0)));
    float3 y = cross(light, x);
    float3 q = shadow_position(F, b.center, fixed);
    float extent = fixed ? 30.0f : 20.0f;
    return abs(q.x) <= 1.0f + dot(abs(x),b.extent) / extent
        && abs(q.y) <= 1.0f + dot(abs(y),b.extent) / extent
        && abs(q.z - 0.5f) <= 0.5f + dot(abs(light),b.extent) / 160.0f;
}

struct Projected { float2 low, high; float nearest; };
Projected project_box(FRAME, Bounds b) {
    float3 d = b.center - F.camera_position;
    float z = dot(d,F.camera_forward), dz = dot(b.extent,abs(F.camera_forward));
    float3 x = F.camera_right / dot(F.camera_right,F.camera_right);
    float3 y = -F.camera_up / dot(F.camera_up,F.camera_up);
    float2 p = float2(dot(d,x),dot(d,y)), e = float2(dot(b.extent,abs(x)),dot(b.extent,abs(y)));
    // Enclose the perspective projection, including boxes that straddle an axis.
    float nearZ = max(z - dz,F.near), farZ = max(z + dz,F.near);
    Projected q;
    q.low = min((p-e)/nearZ,(p-e)/farZ);
    q.high = max((p+e)/nearZ,(p+e)/farZ);
    q.nearest = z - dz;
    if (z + dz < F.near) q.low = float2(2.0f);
    return q;
}

void write_draw(FRAME, uint slot, uint id, uint first, uint count, uint base, bool visible) {
    uint* args = F.draws + DRAW_WORDS * slot;
    args[0] = count;
    args[1] = visible ? 1u : 0u;
    args[2] = first;
    args[3] = base;
    args[4] = 0u;
    args[5] = id;
}

KERNEL_LINE(cull_clusters) {
    uint k = px.x;
    uint* range = F.clusters + k * CLUSTER_WORDS;
    uint id = range[0], flags = draw_flags(F, id);
    Instance inst = F.instances[id];
    // Rigid glTF LODs retain a single picking/material ID. Shadow detail
    // stays fixed so a camera LOD switch never invalidates the cached map.
    uint first = inst.first_index * (inst.first_index < F.short_words ? 2u : 1u);
    uint base = 0u, level = range[3] >> 1u;
    if (level != 0u) {
        uint* info = F.clusters + F.cluster_details + (level - 1u) * DETAIL_WORDS;
        float3 center = instance_point(inst,asfloat(uint3(info[0],info[1],info[2])));
        float3 size = asfloat(uint3(info[3],info[4],info[5]));
        float diameter = length(abs(inst.x)*size.x + abs(inst.y)*size.y + abs(inst.z)*size.z);
        float z = max(dot(center - F.camera_position,F.camera_forward), F.near);
        float pixels = diameter * F.size.y / (2.0f * z * length(F.camera_up));
        float low = asfloat(info[6]), high = asfloat(info[7]);
        if (pixels < low || (high > 0.0f && pixels >= high)) flags &= ~2u;
        if (high > 0.0f) flags &= ~1u;
        first = info[8];
        base = info[9];
    }
    bool camera = false, shadow = false, early = false;
    if (flags != 0u) {
        Bounds b = world_bounds(inst, range);
#ifndef GAME_SURFACE
        shadow = (flags & 1u) != 0u && shadow_visible(F,b,(flags & 8u) != 0u);
#endif
        Projected q = project_box(F,b);
        camera = (flags & 2u) != 0u && all(q.low <= 1.0f) && all(q.high >= -1.0f);
        // Shade large nearby opaque ranges just once. They supply actual
        // depth, including section cuts, for the remaining geometry.
        float2 size = min(q.high,1.0f) - max(q.low,-1.0f);
        early = F.occlusion != 0u && camera && (range[3] & 1u) == 0u && q.nearest < 16.0f && size.x * size.y > 0.004f;
    }
    first += range[1] * 3u;
    uint count = range[2] * 3u;
    write_draw(F,k,id,first,count,base,shadow);
    if (F.occlusion != 0u) write_draw(F,k+F.cluster_count,id,first,count,base,early);
    write_draw(F,k+2u*F.cluster_count,id,first,count,base,camera && !early);
}

// A clear pixel is 1.0, so any hole keeps the tile from occluding anything.
KERNEL(reduce_depth) {
    uint2 end = uint2(push.c,push.d);
    float farthest = 0.0f;
    UNROLL for (uint y = 0u; y < 4u; ++y) {
        UNROLL for (uint x = 0u; x < 4u; ++x) {
            uint2 p = min(px * 4u + uint2(x,y), end-1u);
            float depth;
            if (push.b == 0u) depth = tex_read(F.depth,p).x;
            else depth = F.pyramid[push.a + p.y * push.c + p.x];
            farthest = max(farthest,depth);
        }
    }
    F.pyramid[push.b + px.y * constants.width + px.x] = farthest;
}

bool occluded(FRAME, Bounds b) {
    Projected q = project_box(F,b);
    if (q.nearest <= F.near) return false;
    // Include edge samples, and never reject a tie with an occluder.
    uint2 low = uint2(clamp((q.low * 0.5f + 0.5f) * F.size - 1.0f, 0.0f, F.size-1.0f)) >> 2u;
    uint2 high = uint2(clamp((q.high * 0.5f + 0.5f) * F.size + 1.0f, 0.0f, F.size-1.0f)) >> 2u;
    uint2 size = (uint2(F.size) + 3u) >> 2u;
    uint start = 0u;
    while (any(high-low >= 4u)) {
        start += size.x*size.y;
        size = (size + 3u) >> 2u;
        low >>= 2u;
        high >>= 2u;
    }
    float nearest = 1.0f - F.near / q.nearest - 1e-6f;
    for (uint y = low.y; y <= high.y; ++y)
        for (uint x = low.x; x <= high.x; ++x)
            if (F.pyramid[start + y * size.x + x] >= nearest) return false;
    return true;
}

KERNEL_LINE(test_depth) {
    uint at = (px.x + 2u*F.cluster_count) * DRAW_WORDS + 1u;
    if (F.draws[at] == 0u) return;
    uint* range = F.clusters + px.x * CLUSTER_WORDS;
    if (occluded(F,world_bounds(F.instances[range[0]],range))) {
        F.draws[at] = 0u;
        F.draws[at-1u] = 0u;
    }
}
