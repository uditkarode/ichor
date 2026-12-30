// Picks points on glowing triangles, each triangle by its share of the scene's light.

struct LightSample {
    float3 dir;
    float distance;
    float3 radiance;
    // Per solid angle.
    float pdf;
};

uint pick_light(FRAME, float u, OUT(float) chance) {
    float x = u * float(F.light_count);
    uint i = min(uint(x), F.light_count - 1u);
    Alias a = F.aliases[i];
    bool stay = x - float(i) < a.keep;
    chance = stay ? a.pdf : a.other_pdf;
    return stay ? i : a.other;
}

float3 light_point(Light l, float2 u) {
    float r = sqrt(u.x);
    return float3(l.p) + float3(l.e1) * (r * (1.0f - u.y)) + float3(l.e2) * (r * u.y);
}

// `chance` is that of the triangle itself.
LightSample light_from(FRAME, Light l, float3 to_point, float chance) {
    LightSample s;
    float d2 = max(dot(to_point, to_point), 1e-8f);
    s.distance = sqrt(d2);
    s.dir = to_point / s.distance;
    float3 n = light_normal(l);
    float c = abs(dot(n, s.dir)) / max(length(n), 1e-20f);
    s.pdf = c > 1e-5f ? chance * d2 / (c * l.area) : 0.0f;
    s.radiance = c > 1e-5f ? float3(l.radiance) * lamp_power(F, l.flags) * beam_towards(l.flags, n, -s.dir) : float3(0.0f);
    return s;
}

// Where a ray to a point on a lamp ends: just before it, so that the front of a bulb is in the way of its back.
float lamp_reach(float far_) { return max(far_ * 0.998f, far_ - 0.002f); }

// The share of its whole surface that a lamp shows to a side.
float lamp_shows_of(LampShape s, float3 d) { return sqrt(max(s.xx * d.x * d.x + s.yy * d.y * d.y + s.zz * d.z * d.z + s.xy * d.x * d.y + s.xz * d.x * d.z + s.yz * d.y * d.z, 1e-6f)); }

// How much a lamp is a ball, from 0 to 1: a closed one that looks the same from all sides.
float lamp_is_ball(Lamp l, LampShape s) {
    float3 d = float3(s.xx, s.yy, s.zz);
    return l.closed == 0u ? 0.0f : smoothstep(0.6f, 0.9f, min(d.x, min(d.y, d.z)) / max(max3(d), 1e-9f));
}
// The light of a ball on a surface over pi, for one that is as bright as one, also where some of it is below the horizon of the surface: Snyder 1996, "Area
// Light Sources for Real-Time Graphics". `h` is the distance of its middle in radii, and `c` the cosine towards that.
float light_of_ball(float h, float c) {
    h = max(h, 1.0001f);
    if (h * c > 1.0f) return c / (h * h);
    float out_ = h * h - 1.0f, k = 1.0f - h * h * c * c;
    if (h * c < -1.0f || k <= 0.0f) return 0.0f;
    float s2 = max(1.0f - c * c, 1e-9f), much = c * acos(clamp(-c * sqrt(out_ / s2), -1.0f, 1.0f)) - sqrt(k * out_);
    return max(much / (h * h) + atan(sqrt(k / out_)), 0.0f) * INV_PI;
}

// How large a lamp looks, squared, where its points begin to differ.
#define NEAR_LAMP 0.1f

// Whether smooth surfaces aim rays at lamps. By day the lamps that rays meet by chance are too dim to stand out.
bool aims_at_lamps(FRAME) { return F.lamp_count > 0u && F.state[0].exposure > 0.1f; }

// A place that mirrors, seen from `v`. `alpha` holds its roughness and how far it is bent within the pixel, and `rough` is the
// share of the first in its square.
struct Gloss { float3 p, n, v; float alpha, rough; };

// The chance per solid angle that light from `dir` is mirrored to the eye.
float gloss_towards(Gloss g, float3 dir) {
    // The difference of the normals keeps more digits than their cosine.
    float3 h = normalize(g.v + dir);
    float a2 = sq(g.alpha), c = saturate(dot(h, g.n)), nov = max(dot(g.n, g.v), 1e-3f);
    float3 off = h - g.n * c;
    float s2 = dot(off, off), c2 = max(c * c, 1e-6f), d = s2 + c2 * a2;
    // Roughness sends a little light far off, and what is only bent does not.
    float normals = mix(exp(-s2 / (c2 * a2)) / (PI * a2 * c2 * c2), a2 / (PI * d * d), g.rough);
    return normals / (2.0f * (nov + sqrt(a2 + (1.0f - a2) * nov * nov)));
}

// Lamps that look much larger to a mirror than the spot that it blurs a point to are left to the mirror's own ray.
bool aims_at(LampSpot l, Gloss g, float3 to) { return sq(l.radius) < sq(8.0f * g.alpha) * dot(to, to); }

// A light of the lamp, by its share of the lamp's light.
uint part_of_lamp(FRAME, Lamp l, float u) {
    if (l.parts == 1u) return l.light;
    uint low = l.first_part, high = l.first_part + l.parts - 1u;
    while (low < high) {
        uint mid = low + (high - low) / 2u;
        if (F.lamp_parts[mid].upto < u) low = mid + 1u; else high = mid;
    }
    return F.lamp_parts[low].light;
}

// The density of rays that `aim_at_lamp` sends towards a point of a light, for a lamp that it picks with this chance. A line
// through a closed lamp meets its surface twice, and either point stands for it.
float aimed_pdf(Lamp l, Light at, float3 to_point, float chance) {
    float3 n = cross(float3(at.e1), float3(at.e2));
    float d2 = dot(to_point, to_point), c = abs(dot(n, to_point)) / max(length(n) * sqrt(d2), 1e-20f);
    return c > 1e-5f ? (l.closed != 0u ? 2.0f : 1.0f) * chance * at.share * d2 / (c * at.area) : 0.0f;
}

// How many points of a lamp share one shadow ray.
#define LAMP_POINTS 4

struct LampLight {
    // Light that the mirror sends on to the eye, if nothing is in the way of a ray along `dir` up to `reach`.
    float3 light;
    float3 dir;
    float reach;
    // What the light of a lamp still counts that the mirror's own ray meets.
    float by_chance;
};

// About how much of a lamp's light is mirrored to the eye.
float gloss_of_lamp(LampSpot l, Gloss g) {
    float3 to = float3(l.at) - g.p;
    if (!aims_at(l, g, to) || dot(to, g.n) <= -l.radius) return 0.0f;
    // As if the mirror were rougher by the size of the lamp, some of which may be mirrored where its middle is not.
    float d2 = dot(to, to);
    Gloss wide = g;
    wide.alpha = sqrt(sq(g.alpha) + 0.25f * sq(l.radius) / d2);
    return l.strength * gloss_towards(wide, to / sqrt(d2)) / d2;
}

// Picks one of the lamps by that.
Aim pick_aim(FRAME, Gloss g, float u) {
    Aim o;
    o.lamp = 0u;
    o.all_ = 0.0f;
    float best = 0.0f;
    for (uint i = 0u; i < F.lamp_count; i++) {
        float w = gloss_of_lamp(F.lamp_spots[i], g);
        if (!(w > 0.0f)) continue;
        o.all_ += w;
        float q = w / o.all_;
        if (u < q) { u /= q; o.lamp = i; best = w; } else u = (u - q) / (1.0f - q);
    }
    o.share = o.all_ > 0.0f ? best / o.all_ : 0.0f;
    return o;
}

// Light of the lamp that `pick_aim` has picked. `met` is the light that the mirror's own ray meets along `dir` at the distance `t`,
// or `NO_LIGHT`. Each lamp can be found in both ways, which count by how likely they are: Veach and Guibas 1995.
LampLight aim_at_lamp(FRAME, Gloss g, Aim aim, uint met, float3 dir, float t, INOUT(uint) rng) {
    LampLight r;
    r.light = float3(0.0f);
    r.dir = g.n;
    r.reach = 0.0f;
    r.by_chance = 1.0f;
    if (aim.share <= 0.0f) return r;
    uint met_lamp = met != NO_LIGHT && F.lights[met].share > 0.0f ? F.lights[met].lamp : NO_LIGHT;
    float of_met = met_lamp < F.lamp_count ? gloss_of_lamp(F.lamp_spots[met_lamp], g) : 0.0f;
    if (of_met > 0.0f) {
        float mirrored = gloss_towards(g, dir), aimed = float(LAMP_POINTS) * aimed_pdf(F.lamps[met_lamp], F.lights[met], dir * t, of_met / aim.all_);
        r.by_chance = mirrored / max(mirrored + aimed, 1e-20f);
    }
    uint lamp = aim.lamp;
    Lamp l = F.lamps[lamp];
    float total = 0.0f;
    for (int i = 0; i < LAMP_POINTS; i++) {
        Light at = F.lights[part_of_lamp(F, l, random(rng))];
        float3 to = light_point(at, random2(rng)) - g.p;
        float d = length(to), pdf = aimed_pdf(l, at, to, aim.share);
        if (pdf <= 0.0f || dot(to, g.n) <= 0.0f) continue;
        float mirrored = gloss_towards(g, to / d), w = mirrored / (float(LAMP_POINTS) * pdf + mirrored);
        r.light += float3(at.radiance) * lamp_power(F, at.flags) * (beam_towards(at.flags, light_normal(at), -to / d) * w);
        // The ray goes to one of the points, picked by its share of the light.
        total += w;
        if (random(rng) * total <= w) {
            r.dir = to / d;
            // A closed lamp does not stand in its own way.
            float near_ = length(float3(F.lights[l.light].p) + float3(l.middle) - g.p) - l.radius;
            r.reach = l.closed != 0u ? min(lamp_reach(d), max(near_ * 0.998f, 0.0f)) : lamp_reach(d);
        }
    }
    return r;
}
