// The atmosphere, after Hillaire 2020, "A Scalable and Production Ready Sky and Atmosphere Rendering Technique".
// Lengths are kilometers, the planet's center is the origin, and y is up.

#define GROUND_RADIUS 6360.0f
#define TOP_RADIUS 6460.0f
#define SUN_RADIUS 0.004675f

struct Air { float3 rayleigh; float mie; float3 extinction; };

// At the wavelengths that the three colors of a screen are nearest to: 620, 540 and 443 nanometers. Ozone takes away the
// most around 600, which is what turns the sky blue after sunset. With a haze of one, dust takes a fiftieth of the light of a
// sun at the zenith, as on a very clear day.
Air air_at(float height, float haze) {
    float r = exp(-height / 8.0f), m = exp(-height / 1.2f) * haze, o = max(0.0f, 1.0f - abs(height - 25.0f) / 15.0f);
    Air a;
    a.rayleigh = float3(8.4e-3f, 14.6e-3f, 32.0e-3f) * r;
    a.mie = 16e-3f * m;
    a.extinction = a.rayleigh + float3(a.mie + 1.8e-3f * m) + float3(2.35e-3f, 1.65e-3f, 0.095e-3f) * o;
    return a;
}

// The distance to a sphere around the origin from inside or outside it, or -1.
float sphere_exit(float3 p, float3 d, float radius) {
    float b = dot(p, d), c = dot(p, p) - radius * radius, q = b * b - c;
    if (q < 0.0f) return -1.0f;
    float s = sqrt(q);
    return -b - s > 0.0f ? -b - s : -b + s;
}

float2 transmittance_uv(float radius, float mu) {
    float h = sqrt(TOP_RADIUS * TOP_RADIUS - GROUND_RADIUS * GROUND_RADIUS);
    float rho = sqrt(max(0.0f, radius * radius - GROUND_RADIUS * GROUND_RADIUS));
    float d = max(0.0f, -radius * mu + sqrt(max(0.0f, radius * radius * (mu * mu - 1.0f) + TOP_RADIUS * TOP_RADIUS)));
    float d_min = TOP_RADIUS - radius, d_max = rho + h;
    return float2((d - d_min) / (d_max - d_min), rho / h);
}
void transmittance_place(float2 uv, OUT(float) radius, OUT(float) mu) {
    float h = sqrt(TOP_RADIUS * TOP_RADIUS - GROUND_RADIUS * GROUND_RADIUS), rho = h * uv.y;
    radius = sqrt(rho * rho + GROUND_RADIUS * GROUND_RADIUS);
    float d_min = TOP_RADIUS - radius, d_max = rho + h, d = d_min + uv.x * (d_max - d_min);
    mu = d == 0.0f ? 1.0f : clamp((h * h - rho * rho - d * d) / (2.0f * radius * d), -1.0f, 1.0f);
}

float3 sun_transmittance(FRAME, float3 p, float3 sun) {
    float radius = length(p), mu = dot(p, sun) / radius;
    // The planet covers the sun gradually, over the sun's own width.
    float horizon = -sqrt(max(0.0f, 1.0f - sq(GROUND_RADIUS / radius)));
    float shown = smoothstep(-SUN_RADIUS, SUN_RADIUS, mu - horizon);
    if (shown == 0.0f) return float3(0.0f);
    return tex_clamp(F.sky_transmittance, transmittance_uv(radius, mu)).rgb * shown;
}
float3 multiple_scattering(FRAME, float3 p, float3 sun) {
    float radius = length(p);
    float2 uv = float2(dot(p, sun) / radius * 0.5f + 0.5f, (radius - GROUND_RADIUS) / (TOP_RADIUS - GROUND_RADIUS));
    return tex_clamp(F.sky_multiple, (saturate(uv) * 31.0f + 0.5f) / 32.0f).rgb;
}

float phase_rayleigh(float c) { return 3.0f / (16.0f * PI) * (1.0f + c * c); }
// Cornette and Shanks 1992.
float phase_mie(float c, float g) {
    float k = 3.0f / (8.0f * PI) * (1.0f - g * g) / (2.0f + g * g);
    return k * (1.0f + c * c) / pow(max(1.0f + g * g - 2.0f * g * c, 1e-4f), 1.5f);
}

float2 air_phases(float3 dir, float3 sun) {
    float c = dot(dir, sun);
    return float2(phase_rayleigh(c), phase_mie(c, 0.8f));
}
float3 air_gain(FRAME, Air a, float3 p, float3 sun, float2 phase) {
    return (a.rayleigh * phase.x + float3(a.mie * phase.y)) * sun_transmittance(F, p, sun) + (a.rayleigh + float3(a.mie)) * multiple_scattering(F, p, sun);
}

// Sunlight and moonlight cross the same air. Keep their colors separate
// while sharing the distances, density and transmission of each step.
struct Scattered { float3 first, second, through; };
Scattered scatter_air(FRAME, float3 origin, float3 dir, float3 sun, float3 other, bool both, float t_max, int steps) {
    float2 phases = air_phases(dir, sun), extra = air_phases(dir, other);
    Scattered s;
    s.first = s.second = float3(0.0f);
    s.through = float3(1.0f);
    float before = 0.0f;
    for (int i = 0; i < steps; i++) {
        float next = sq((float(i) + 1.0f) / float(steps)) * t_max, dt = next - before;
        float3 p = origin + dir * (before + 0.3f * dt);
        before = next;
        Air a = air_at(length(p) - GROUND_RADIUS, F.haze);
        float3 step_through = exp(-a.extinction * dt);
        float3 extinction = max(a.extinction, float3(1e-7f));
        float3 gained = air_gain(F, a, p, sun, phases);
        s.first += s.through * (gained - gained * step_through) / extinction;
        if (both) {
            gained = air_gain(F, a, p, other, extra);
            s.second += s.through * (gained - gained * step_through) / extinction;
        }
        s.through *= step_through;
    }
    return s;
}

float2 sky_uv(float3 d) { return direction_octahedron(d.xzy) * 0.5f + 0.5f; }
float3 sky_direction(float2 uv) { return octahedron_direction(uv * 2.0f - 1.0f).xzy; }
