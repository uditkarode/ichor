// Light in skin: it enters at one point, wanders, and leaves at another. Christensen and Burley 2015, "Approximate
// Reflectance Profiles for Efficient Subsurface Scattering", give how far apart the two are.

// How far light of each color gets in skin, in meters, after Jensen et al. 2001.
#define SKIN_REACH float3(3.67e-3f, 1.37e-3f, 0.68e-3f)

// Where light enters, and how much of it leaves at the point that is seen.
struct Entry { float3 p; float3 n; float3 weight; };

// The width of the profile for a surface that gives back `albedo`.
float3 skin_width(FRAME, float3 albedo) {
    float3 a = albedo - 0.33f, a2 = a * a;
    return SKIN_REACH / (3.5f + 100.0f * a2 * a2);
}
bool within_pixel(float3 width, float pixel) { return width.x * 6.0f < pixel; }
float3 skin_profile(float3 d, float r) {
    r = max(r, 1e-5f);
    return (exp(-r / d) + exp(-r / (3.0f * d))) / (8.0f * PI * d * r);
}
// The distance beyond which the share `u` of the light leaves: with y = exp(-r / 3d), y^3 + 3 y = 4 u.
float skin_distance(float d, float u) {
    float x = 2.0f * u;
    return -3.0f * d * log(min(2.0f * sinh(log(x + sqrt(x * x + 1.0f)) / 3.0f), 1.0f));
}

float3 smooth_normal(FRAME, Hit h) {
    Instance i = F.instances[h.instance];
    uint3 v = triangle_vertices(F, i, h.primitive);
    float3 n = unpack_direction(F.vertices[v.x].normal) * (1.0f - h.bary.x - h.bary.y) + unpack_direction(F.vertices[v.y].normal) * h.bary.x + unpack_direction(F.vertices[v.z].normal) * h.bary.y;
    return normalize(instance_normal(i, n));
}

// The normal for light that goes into skin, which blurs the detail of the surface.
float3 skin_normal(Surface s) { return normalize(mix(s.n, s.smooth_, 0.3f)); }

// Picks a point where light enters that leaves at `s`. A pixel wider than the light's way does not need one.
Entry skin_entry(FRAME, Surface s, float pixel, INOUT(uint) rng) {
    Entry e;
    e.p = s.p + s.lift;
    e.n = skin_normal(s);
    e.weight = float3(1.0f);
    float3 d = skin_width(F, s.diffuse);
    if (within_pixel(d, pixel)) return e;
    float3 pick = float3(0.4f, 0.35f, 0.25f), t, b;
    float u = random(rng), r = skin_distance(u < pick.x ? d.x : u < pick.x + pick.y ? d.y : d.z, max(random(rng), 1e-3f)), phi = TAU * random(rng);
    basis(s.smooth_, t, b);
    float above = 1.5f * r + 2e-3f;
    Ray ray;
    ray.origin = s.p + (t * cos(phi) + b * sin(phi)) * r + s.smooth_ * above;
    ray.dir = -s.smooth_;
    ray.t_min = 0.0f;
    ray.t_max = 2.0f * above;
    Hit h;
    if (!trace_solid(F, ray, MASK_SOLID, h)) return e;
    float3 n = hit_normal(F, h), there = smooth_normal(F, h);
    // Cloth and the other side of a crease are close, but no light gets from there to here inside the body.
    if (dot(there, s.smooth_) < 0.25f || !hit_is_skin(F, h)) return e;
    float3 left = e.p;
    e.p = ray.origin + ray.dir * h.t + hit_lift(F, h);
    e.n = there;
    e.weight = min(skin_profile(d, length(e.p - left)) / (dot(skin_profile(d, r), pick) * max(abs(dot(n, s.smooth_)), 0.3f)), float3(4.0f));
    return e;
}

// Sunlight that comes through thin parts from behind: ears, nostrils, fingers.
float2 skin_transmission(FRAME, HOLES, float3 p, float3 n, float3 dir) {
    Ray ray;
    ray.origin = offset_origin(p, -n);
    ray.dir = dir;
    ray.t_min = 2e-4f;
    ray.t_max = 0.03f;
    Hit h;
    if (!trace_solid(F, ray, MASK_SOLID, h) || !hit_is_skin(F, h)) return float2(0.0f);
    float c = abs(dot(hit_normal(F, h), dir));
    return float2(c * 0.5f * INV_PI * luminance(light_left_holes(F, holes, ray.origin + dir * (h.t + 5e-4f), dir, 1e6f)), h.t);
}

// The first number tells how much light enters, the second how far it passes through skin.
// Keep both at full precision. A light on the near side has no distance to travel.
float2 skin_sun(FRAME, HOLES, float3 p, float3 n, float3 dir) {
    float c = dot(dir, n);
    if (c > 0.0f) {
        float left = luminance(light_left_holes(F, holes, offset_origin(p, n), dir, 1e6f));
        if (left > 0.0f) return float2(c * INV_PI * left, 0.0f);
    }
    if (c < 0.3f) return skin_transmission(F, holes, p, n, dir);
    return float2(0.0f);
}
float3 skin_light(float2 sun) {
    return sun.y > 0.0f ? exp(-sun.y / (SKIN_REACH * 1.3f)) * sun.x : float3(sun.x);
}
float3 skin_glow(FRAME, HOLES, float3 p, float3 n, float3 dir) {
    return skin_light(skin_transmission(F, holes, p, n, dir));
}
