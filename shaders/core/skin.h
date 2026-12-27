// Light in skin: it enters at one point, wanders, and leaves at another. Christensen and Burley 2015, "Approximate
// Reflectance Profiles for Efficient Subsurface Scattering", give how far apart the two are.

// How far light of each color gets in skin, in meters, after Jensen et al. 2001.
#define SKIN_REACH (float3(3.67e-3f, 1.37e-3f, 0.68e-3f) * 1.3f)

// Where light enters, and how much of it leaves at the point that is seen.
struct Entry { float3 p; float3 n; float3 weight; };

// The width of the profile for a surface that gives back `albedo`.
float3 skin_width(FRAME, float3 albedo) {
    float3 a = albedo - 0.33f, a2 = a * a;
    return SKIN_REACH / (3.5f + 100.0f * a2 * a2);
}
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
float3 skin_normal(Surface s) { return normalize(mix(s.n, s.smooth_, 0.6f)); }

// Picks a point where light enters that leaves at `s`. A pixel wider than the light's way does not need one.
Entry skin_entry(FRAME, Surface s, float pixel, INOUT(uint) rng) {
    Entry e;
    e.p = s.p;
    e.n = skin_normal(s);
    e.weight = float3(1.0f);
    float3 d = skin_width(F, s.diffuse);
    if (d.x * 6.0f < pixel) return e;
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
    if (!trace_closest(F, ray, MASK_SOLID, rng, h) || h.instance < F.first_figure) return e;
    float3 n = hit_normal(F, h);
    e.p = ray.origin + ray.dir * h.t + hit_lift(F, h);
    e.n = smooth_normal(F, h);
    e.weight = min(skin_profile(d, length(e.p - s.p)) / (dot(skin_profile(d, r), pick) * max(abs(dot(n, s.smooth_)), 0.3f)), float3(4.0f));
    return e;
}

// Sunlight that comes through thin parts from behind: ears, nostrils, fingers.
float3 skin_glow(FRAME, float3 p, float3 n, float3 dir, INOUT(uint) rng) {
    Ray ray;
    ray.origin = offset_origin(p, -n);
    ray.dir = dir;
    ray.t_min = 2e-4f;
    ray.t_max = 0.03f;
    Hit h;
    if (!trace_closest(F, ray, MASK_SOLID, rng, h) || h.instance < F.first_figure) return float3(0.0f);
    float c = abs(dot(hit_normal(F, h), dir));
    if (!trace_visible(F, ray.origin + dir * (h.t + 5e-4f), dir, 1e6f, rng)) return float3(0.0f);
    return exp(-h.t / (SKIN_REACH * 1.3f)) * (c * 0.5f * INV_PI);
}
