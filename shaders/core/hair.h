// Hair as fibers that are thinner than a pixel. Marschner et al. 2003, "Light Scattering from Human Hair Fibers": light
// leaves a fiber on a cone around it, in three ways. It is mirrored off the front, goes through, or comes back out of the
// front after the inside of the back mirrored it. Scales tilt each cone along the fiber, and light that was inside has the
// hair's color. As in d'Eon et al. 2011, "An Energy-Conserving Hair Reflectance Model", each way is a bell curve along the
// fiber times a curve around it, and both sum up to one.
//
// Directions along a fiber go from the root to the tip.

// How wide each cone is, and how far it is tilted, as sines: mirrored, through, and back.
SHARED_CONST float3 HAIR_WIDE = float3(0.17f, 0.14f, 0.30f);
SHARED_CONST float3 HAIR_TILT = float3(-0.07f, 0.035f, 0.11f);
// Radians around the fiber that the last two spread over.
#define HAIR_THROUGH_AROUND 0.45f
#define HAIR_BACK_AROUND 0.6f
#define HAIR_F0 0.047f
// The roughness of a surface with hair whose cones are as wide as that. They grow with it.
#define HAIR_ROUGHNESS 0.4f

// The share of light that goes each of the last two ways, without the hair's color. A strand stands for some hairs, one behind
// the other, so what goes through has their color more than once.
#define HAIR_THROUGH 0.7f
#define HAIR_BACK 0.25f

float bell(float x, float wide) { x /= wide; return exp(-0.5f * x * x) * 0.398942f / wide; }

// How likely each way is picked for a new path. Most of what goes through ends at the head behind it.
float3 hair_chances(float3 tint) {
    float3 w = float3(0.08f, 0.2f * HAIR_THROUGH * luminance(tint), HAIR_BACK * luminance(tint));
    return w / (w.x + w.y + w.z);
}

// The share of light from `l` that goes to `v`, per solid angle. `pdf` is that of `hair_direction`.
float3 hair_mirrors(float3 along, float3 tint, float wider, float3 v, float3 l, OUT(float) pdf) {
    float a = dot(l, along), b = dot(v, along);
    float3 lp = l - along * a, vp = v - along * b;
    float c = clamp(dot(lp, vp) / sqrt(max(dot(lp, lp) * dot(vp, vp), 1e-12f)), -1.0f, 1.0f), around = acos(c);
    float f = HAIR_F0 + (1.0f - HAIR_F0) * pow(1.0f - sqrt(saturate(0.5f + 0.5f * dot(v, l))), 5.0f), in_ = (1.0f - f) * (1.0f - f);
    float3 ways = float3(
        bell(a + b - HAIR_TILT.x, HAIR_WIDE.x * wider) * 0.25f * sqrt(0.5f + 0.5f * c),
        bell(a + b - HAIR_TILT.y, HAIR_WIDE.y * wider) * bell(PI - around, HAIR_THROUGH_AROUND),
        bell(a + b - HAIR_TILT.z, HAIR_WIDE.z * wider) * bell(around, HAIR_BACK_AROUND));
    pdf = dot(ways, hair_chances(tint));
    return float3(ways.x * f) + in_ * tint * (HAIR_THROUGH * ways.y + HAIR_BACK * ways.z);
}

// Picks a direction, or zero where the cone does not reach.
float3 hair_direction(float3 along, float3 tint, float wider, float3 v, float3 u) {
    float3 w = hair_chances(tint);
    float r = sqrt(-2.0f * log(max(u.x, 1e-6f))), wide, tilt, around;
    if (u.z < w.x) { wide = HAIR_WIDE.x; tilt = HAIR_TILT.x; around = 2.0f * asin(clamp(2.0f * u.z / w.x - 1.0f, -1.0f, 1.0f)); }
    else if (u.z < w.x + w.y) { wide = HAIR_WIDE.y; tilt = HAIR_TILT.y; around = PI + HAIR_THROUGH_AROUND * r * sin(TAU * u.y); }
    else { wide = HAIR_WIDE.z; tilt = HAIR_TILT.z; around = HAIR_BACK_AROUND * r * sin(TAU * u.y); }
    float b = dot(v, along), a = tilt - b + wide * wider * r * cos(TAU * u.y);
    if (abs(a) >= 1.0f) return float3(0.0f);
    float3 x = v - along * b;
    float far_ = length(x);
    if (far_ < 1e-5f) return float3(0.0f);
    x /= far_;
    return along * a + (x * cos(around) + cross(along, x) * sin(around)) * sqrt(1.0f - a * a);
}

// The same share for how bright hair is on the whole, for the denoiser.
float3 hair_f0(float3 tint) { return float3(HAIR_F0) + 0.2f * tint; }

// How far light gets into hair before most of it is stopped. A ray that carries light to or from hair begins or ends there,
// since a single strand stops little of it.
float hair_depth(float3 tint, float u) { return 0.0004f - log(max(u, 1e-3f)) * (0.0005f + 0.007f * luminance(tint)); }
