// Light that bottles and glasses throw on what they stand on. A map for each of them holds what arrives there of the sunlight
// that falls on it, over sunlight that meets a surface head on.

// Numbers of a map away from the sun and across, its size in meters, and how much of it is on the sun's side.
#define CAUSTIC_LONG 192
#define CAUSTIC_WIDE 96
#define CAUSTIC_SIZE 0.72f
#define CAUSTIC_BEHIND 0.08f
// How much higher or lower things may be than the bottom of a vessel to get its light from the map.
#define CAUSTIC_HIGH 0.03f
#define CAUSTIC_STEP (CAUSTIC_SIZE / float(CAUSTIC_LONG))

// Where a point is on the map of a vessel, in its numbers.
float2 caustic_place(FRAME, Vessel v, float3 p) {
    float2 away = -normalize(F.sun_direction.xz + float2(1e-6f, 0.0f)), d = p.xz - float2(v.at.x, v.at.z);
    return float2(dot(d, away) + CAUSTIC_BEHIND, dot(d, float2(-away.y, away.x)) + float(CAUSTIC_WIDE) * CAUSTIC_STEP * 0.5f) / CAUSTIC_STEP;
}
uint caustic_at(uint slot, int2 at) { return (slot * uint(CAUSTIC_WIDE) + uint(at.y)) * uint(CAUSTIC_LONG) + uint(at.x); }
bool on_caustic(int2 at) { return at.x >= 0 && at.y >= 0 && at.x < CAUSTIC_LONG && at.y < CAUSTIC_WIDE; }

float3 caustic_light(FRAME, uint slot, float2 at) {
    float2 u = at - 0.5f, base = floor(u);
    u -= base;
    float3 sum = float3(0.0f);
    for (int i = 0; i < 4; i++) {
        int2 q = int2(base) + int2(i & 1, i >> 1);
        if (on_caustic(q)) sum += float3(F.caustics[caustic_at(slot, q)]) * (((i & 1) != 0 ? u.x : 1.0f - u.x) * ((i >> 1) != 0 ? u.y : 1.0f - u.y));
    }
    return sum;
}

// The vessel that a point is in or on, or `VESSELS`.
uint vessel_at(FRAME, float3 p) {
    for (uint i = 0u; i < F.vessel_count; i++) {
        Vessel v = F.vessels[i];
        float3 d = p - float3(v.at);
        if (v.radius > 0.0f && dot(d.xz, d.xz) < v.radius * v.radius && d.y > -0.001f && d.y < v.height + 0.001f) return i;
    }
    return uint(VESSELS);
}

bool near_vessel(FRAME, float3 p) {
    if ((CAMERA_OMITS & OMIT_SOLID) != 0u) return false;
    for (uint i = 0u; i < F.vessel_count; i++) {
        float3 d = p - float3(F.vessels[i].at);
        if (F.vessels[i].radius > 0.0f && dot(d, d) < 0.5f) return true;
    }
    return false;
}

// Whether a vessel may be between a point and the sun.
bool behind_vessel(FRAME, float3 p) {
    for (uint i = 0u; i < F.vessel_count; i++) {
        Vessel v = F.vessels[i];
        float3 d = float3(v.at) + float3(0.0f, v.height * 0.5f, 0.0f) - p, off = cross(d, F.sun_direction);
        if (v.radius > 0.0f && dot(d, F.sun_direction) > -v.height && dot(off, off) < sq(v.radius + v.height * 0.5f)) return true;
    }
    return false;
}

// How far away a ray that goes up leaves the cylinder around a vessel.
float way_out(Vessel v, float3 origin, float3 dir) {
    float2 d = origin.xz - float2(v.at.x, v.at.z);
    float a = max(dot(dir.xz, dir.xz), 1e-6f), b = dot(d, dir.xz), c = dot(d, d) - v.radius * v.radius;
    return min((-b + sqrt(max(b * b - a * c, 0.0f))) / a, (v.at.y + v.height - origin.y) / max(dir.y, 1e-3f));
}

// What is left of sunlight that comes to a surface at `p` through glass. Light that goes straight on is dimmed and colored by
// what is in its way, up to a number of `surfaces`. What stands on the same table as a bottle or a glass gets what that throws
// there in its place.
float3 sun_past_glass(FRAME, float3 p, float3 n, float3 origin, float3 dir, int surfaces) {
    if (F.has_glass == 0u) return float3(1.0f);
    if (F.has_glass == 2u) {
        // The glass must be ahead on every axis. Project its box onto
        // the other three separating axes, perpendicular to the ray.
        float3 to = 0.5f * (F.glass_max + F.glass_min) - origin;
        float3 extent = 0.5f * (F.glass_max - F.glass_min) + 0.00001f * abs(to);
        float3 d = abs(dir);
        if (any(to * dir < -extent * d) || any(abs(cross(to, dir)) > extent.yzx * d.zxy + extent.zxy * d.yzx)) return float3(1.0f);
    }
    float3 left = float3(1.0f), thrown = float3(0.0f);
    uint mapped = 0u;
    Ray r;
    r.origin = origin;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = 1e6f;
    float before = 0.0f, beyond = 0.0f;
    for (int i = 0; i < surfaces; i++) {
        Hit h;
        if (!trace_solid(F, r, MASK_GLASS, h)) break;
        Material m = F.materials[F.instances[h.instance].material];
        float side = dot(hit_normal(F, h), dir);
        float facing = abs(side);
        if ((m.flags & MATERIAL_SOLID) != 0u) {
            uint k = vessel_at(F, origin + dir * h.t);
            float2 at = float2(-1.0f);
            if (k < uint(VESSELS) && F.vessels[k].frames > 0u && n.y > 0.7f && abs(p.y - F.vessels[k].at.y) < CAUSTIC_HIGH) at = caustic_place(F, F.vessels[k], p);
            if (on_caustic(int2(floor(at)))) {
                if ((mapped >> k & 1u) == 0u) thrown += caustic_light(F, k, at);
                mapped |= 1u << k;
                beyond = max(beyond, way_out(F.vessels[k], origin, dir));
            } else {
                // Seen from the thinner side of a surface, as much gets through on the way out as on the way in.
                left *= 1.0f - fresnel_dielectric(facing, max(m.index, 1.0f / m.index));
                if (side > 0.0f && m.depth > 0.0f) left *= pow(float3(m.base), float3((h.t - before) / m.depth));
            }
        } else {
            float one = fresnel_dielectric(facing, 1.5f);
            left *= float3(m.base) * ((1.0f - one) / (1.0f + one));
        }
        before = h.t;
        r.t_min = max(h.t * 1.00001f + 1e-5f, beyond);
    }
    return mapped == 0u ? left : left * thrown / max(dot(n, dir), 0.05f);
}
