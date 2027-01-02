// Paths that are shared between pixels and frames: ReSTIR PT, after Lin et al. 2022, "Generalized Resampled Importance
// Sampling", and Lin et al. 2026, "ReSTIR PT Enhanced".
//
// A path is moved to another pixel by connecting that pixel's surface to the path's first hit. Direct light, light from
// further bounces and the sky all travel as such paths.

// How many lamps each pixel considers.
int light_tries(FRAME) { return lamps_matter(F) ? 8 : 2; }
#define MIN_CONNECT_ROUGHNESS 0.25f

PixelData pixel_data(Pixel x) {
    PixelData data = { x.p, x.t, x.ng, x.n, x.diffuse, x.f0 };
    return data;
}
Pixel read_pixel(PixelData data, uint cloth) {
    Pixel x = { data.p, data.t, data.ng, data.n, data.diffuse, data.f0, cloth };
    return x;
}
// With no fabric in this world the driver can omit the woven BRDF
// from the camera and lamp pipelines, including the per-lamp loop.
bool has_fabric(FRAME) { return (CAMERA_OMITS & OMIT_FABRIC) == 0u && F.has_fabric != 0u; }
Pixel primary_pixel(FRAME, uint at) {
    uint cloth = 0u;
    if (has_fabric(F)) cloth = F.pixel_cloth[at];
    PointData p = F.points[at];
    PixelColor c = F.pixel_colors[at];
    Pixel x = { p.p, p.t, p.ng, c.n, c.diffuse, c.f0, cloth };
    return x;
}
PointData previous_point(FRAME, uint at) {
    if (F.steady_light != 0u) return F.past_points[at];
    PixelData x = F.surfaces_before[at];
    PointData p = { x.p, x.t, x.ng };
    return p;
}
Pixel path_surface(FRAME, uint at) {
    uint cloth = 0u;
    if (has_fabric(F)) cloth = F.surface_cloth[at];
    return read_pixel(F.surfaces[at], cloth);
}
Pixel previous_surface(FRAME, uint at) {
    uint cloth = 0u;
    if (has_fabric(F)) cloth = F.cloth_before[at];
    return read_pixel(F.surfaces_before[at], cloth);
}
void write_primary_pixel(FRAME, uint at, Pixel x) {
    PointData p = { x.p, x.t, x.ng };
    PixelColor c = { x.n, x.diffuse, x.f0 };
    F.points[at] = p;
    F.pixel_colors[at] = c;
    if (has_fabric(F)) F.pixel_cloth[at] = x.cloth;
}
void write_path_surface(FRAME, uint at, Pixel x) {
    F.surfaces[at] = pixel_data(x);
    if (has_fabric(F)) F.surface_cloth[at] = x.cloth;
}

uint pixel_flags(Pixel x) { return x.diffuse >> 24; }
// The side of thin cloth that is seen, as `cloth_face` has it.
uint pixel_face(Pixel x) { return (pixel_flags(x) & MATERIAL_CLOTH) == 0u ? 0u : (pixel_flags(x) & PIXEL_BACK) != 0u ? 2u : 1u; }
float3 pixel_diffuse(Pixel x) { return unpack_color(x.diffuse).rgb; }
// What a pixel keeps of cloth, or the fabric alone for leather: from the lowest bit, the fabric in 4 bits, the warp's share in 8, the way of the warp around the normal in 12, which
// goes once around for half a turn since both ends of a thread are alike, and what the threads mirror, as `Cloth` has it, in 8, up to 4. Other thin cloth has
// what it passes on in 24 bits above the first 4. That of fabrics is in the place of `f0`.
uint pack_cloth(Surface s, float3 n) {
    if (!is_cloth(s.fabric)) return s.fabric | ((s.flags & MATERIAL_CLOTH) != 0u ? pack_color(s.through, 0.0f) << 4 : 0u);
    float3 t, b;
    basis(n, t, b);
    float turn = fract(atan2(dot(s.warp, b), dot(s.warp, t)) / PI + 1.0f);
    return s.fabric | (uint(saturate(s.warp_share) * 255.0f + 0.5f) << 4) | ((uint(turn * 4096.0f + 0.5f) & 4095u) << 12) | (uint(saturate(luminance(s.f0) / (4.0f * FIBER_F0)) * 255.0f + 0.5f) << 24);
}
uint pixel_fabric(Pixel x) { return x.cloth & 15u; }
bool pixel_is_cloth(Pixel x) { return is_cloth(pixel_fabric(x)); }
// For pixels that are cloth.
Brdf woven_brdf(Pixel x, float3 v) {
    float3 n = unpack_direction(x.n), t, b;
    basis(n, t, b);
    float turn = float((x.cloth >> 12) & 4095u) * (PI / 4096.0f);
    return cloth_brdf(n, v, pixel_diffuse(x), x.cloth & 15u, t * cos(turn) + b * sin(turn), float((x.cloth >> 4) & 255u) / 255.0f, float(x.cloth >> 24) * (4.0f / 255.0f), (pixel_flags(x) & MATERIAL_CLOTH) != 0u ? unpack_color(x.f0).rgb : float3(0.0f));
}
// And for all others. Passes that take the two apart are faster where there is no cloth.
Brdf plain_brdf(Pixel x, float3 v) {
    float4 f = unpack_color(x.f0);
    uint flags = pixel_flags(x);
    float3 n = unpack_direction(x.n);
    return make_brdf(n, (flags & (MATERIAL_SKIN | MATERIAL_HAIR)) != 0u ? unpack_direction(x.ng) : n, v, pixel_diffuse(x), f.rgb, (flags & MATERIAL_CLOTH) != 0u ? unpack_color(x.cloth >> 4).rgb : float3(0.0f), f.a, flags, (flags & PIXEL_MATTE) != 0u);
}
Brdf whole_brdf(Pixel x, float3 v) {
    if (pixel_is_cloth(x)) return woven_brdf(x, v);
    return plain_brdf(x, v);
}
float pixel_roughness(Pixel x) { return float(x.f0 >> 24) / 255.0f; }
// Smooth surfaces show what they mirror with a ray of its own in each frame, as panes of glass do. The image then
// belongs to this pixel and has no noise from a choice between both layers.
// Water that rain ruffles is too rough for that: one ray would miss most of the lamps in it. Games have their own rays for what is
// less smooth.
bool is_mirror(FRAME, Pixel x) { return pixel_roughness(x) < (F.rain > 0.0f || F.steady_light != 0u ? 0.1f : MIN_CONNECT_ROUGHNESS) && (pixel_flags(x) & (MATERIAL_SKIN | MATERIAL_HAIR)) == 0u && !pixel_is_cloth(x); }
// Below this roughness what a surface mirrors is a clear image, which `passes/shine.h` puts together.
#define SHINE_ROUGHNESS 0.1f
// The least roughness whose blur is as wide as a pixel.
#define BLURS_LEAST 0.02f
// Whether what a pixel mirrors is an image that has to be blurred, which `gloss_new` holds.
bool has_image(FRAME, uint at) { return F.steady_light != 0u && (F.through[at] & PANE_BLURS) != 0u; }
// What the paths of a pixel reflect off.
Brdf without_mirror(FRAME, Pixel x, Brdf m) {
    if (is_mirror(F, x)) {
        m.f0 = float3(0.0f);
        m.specular_chance = 0.0f;
    }
    return m;
}
Brdf pixel_brdf(FRAME, Pixel x, float3 v) { return without_mirror(F, x, whole_brdf(x, v)); }

// The share of light that a surface gives back, for scaling the light of one pixel to another.
float3 pixel_white(FRAME, Pixel x, float3 v) {
    if ((pixel_flags(x) & MATERIAL_HAIR) != 0u) return pixel_diffuse(x) + 0.1f;
    if (pixel_is_cloth(x)) return max(pixel_diffuse(x), float3(0.01f));
    if (is_mirror(F, x)) return max(pixel_diffuse(x), float3(0.01f));
    float4 f = unpack_color(x.f0);
    return max(pixel_diffuse(x) + specular_albedo(f.rgb, f.a, max(abs(dot(unpack_direction(x.n), v)), 1e-3f)), float3(0.01f));
}
// The most that this scaling makes light brighter.
#define WHITER_MOST 2.0f

uint path_count(Reservoir r) { return r.flags >> 16; }
uint tag_count(uint tag) { return (tag >> 5) & 63u; }
uint tag_id(uint tag) { return (tag >> 11) & 1023u; }

// `u` is a random number, for rounding.
Path pack_path(Reservoir r, float u) {
    uint pdf = r.light_pdf > 0.0f ? uint(clamp((log2(r.light_pdf) + 32.0f) * 32.0f + 1.5f, 1.0f, 2047.0f)) : 0u;
    Path m;
    m.p = r.p;
    m.n = r.n;
    m.light = r.light;
    m.color = pack_signed_light(r.color, u);
    m.weight = r.weight;
    m.tag = (r.flags & 31u) | (min(r.flags >> 16, 63u) << 5) | ((r.id & 1023u) << 11) | (pdf << 21);
    return m;
}
// A reused path keeps the winning sample, including its already quantized
// light density and ID. Only the count, weight and running color change.
Path updated_path(Path winner, uint count, float weight, float3 color, float u) {
    winner.tag = (winner.tag & ~(63u << 5)) | (min(count, 63u) << 5);
    winner.weight = weight;
    winner.color = pack_signed_light(color, u);
    return winner;
}

Reservoir unpack_path(Path m) {
    uint pdf = m.tag >> 21;
    Reservoir r;
    r.p = m.p;
    r.n = m.n;
    r.light = m.light;
    r.light_pdf = pdf != 0u ? exp2((float(pdf) - 1.0f) / 32.0f - 32.0f) : 0.0f;
    r.id = tag_id(m.tag);
    r.flags = (m.tag & 31u) | (tag_count(m.tag) << 16);
    r.weight = m.weight;
    r.color = unpack_signed_light(m.color);
    return r;
}

Reservoir no_path() {
    Reservoir r;
    r.p = float3(0.0f);
    r.n = r.light = 0u;
    r.light_pdf = 0.0f;
    r.id = 0u;
    r.flags = 0u;
    r.weight = 0.0f;
    r.color = float3(0.0f);
    return r;
}

// How much a path may bend when it moves: to a neighbor, or to the same place in another frame.
#define BEND_FAR 0.0002f
#define BEND_NEAR 0.000002f

// Whether a path may be moved from a surface whose ray has the density `pdf`: the ray's footprint has to be large beside
// that of the pixel, so a nearby pixel reaches the same point with about the same chance.
bool may_connect(Pixel x, float3 v, uint flags, float pdf, float g, float bend) {
    if ((flags & (PATH_EXISTS | PATH_FIXED)) != PATH_EXISTS || !(g > 0.0f)) return false;
    if ((flags & PATH_LIGHT) != 0u) return true;
    if ((flags & PATH_SPECULAR) != 0u && pixel_roughness(x) < MIN_CONNECT_ROUGHNESS) return false;
    if ((flags & PATH_SKY) != 0u) return true;
    float c = max(abs(dot(unpack_direction(x.ng), v)), 0.05f);
    return pdf * g * (bend * 4.0f * PI * x.t * x.t) <= c;
}

// A path as one pixel follows it.
struct Leg {
    float3 dir;
    float far_;
    // Turns a density per solid angle at the pixel into one per area at the path's first hit.
    float g;
    float pdf;
};

// The light that a path brings to a pixel if nothing is in the way, per solid angle at the pixel.
float3 path_light(FRAME, Pixel x, float3 v, Brdf m, Reservoir r, OUT(Leg) leg) {
    leg.pdf = 0.0f;
    leg.g = 1.0f;
    leg.dir = r.p;
    leg.far_ = 1e6f;
    if ((r.flags & PATH_EXISTS) == 0u || (r.light & 0x7ffffffu) == 0u) return float3(0.0f);
    float cosine = 0.0f;
    if ((r.flags & PATH_SKY) == 0u) {
        float3 d = float3(r.p) - float3(x.p);
        float d2 = max(dot(d, d), 1e-8f);
        leg.far_ = sqrt(d2);
        leg.dir = d / leg.far_;
        cosine = -dot(unpack_direction(r.n), leg.dir);
        float c = (r.flags & PATH_LIGHT) != 0u || r.light_pdf > 0.0f ? abs(cosine) : cosine;
        leg.g = c / d2;
        if (c <= 1e-4f) { leg.g = 0.0f; return float3(0.0f); }
    }
    float3 ng = unpack_direction(x.ng);
    bool below = dot(leg.dir, ng) <= 0.0f;
    if (below && m.back == 0.0f) return float3(0.0f);
    float w = 1.0f;
    float3 f;
    if ((r.flags & PATH_SKY) == 0u && ((r.flags & PATH_LIGHT) != 0u || r.light_pdf > 0.0f)) w = beam_share(packed_beam(r.n), cosine);
    if (!(w > 0.0f)) return float3(0.0f);
    if ((r.flags & PATH_LIGHT) != 0u) {
        f = brdf_eval(m, v, leg.dir, leg.pdf);
        float a = float(light_tries(F)) * r.light_pdf / leg.g;
        w *= a / (a + leg.pdf);
    } else {
        float all;
        f = brdf_eval_layer(m, v, leg.dir, (r.flags & PATH_SPECULAR) != 0u, leg.pdf);
        if (r.light_pdf > 0.0f) {
            brdf_eval(m, v, leg.dir, all);
            w *= all / (all + float(light_tries(F)) * r.light_pdf / leg.g);
        }
    }
    return f * unpack_light(r.light) * w;
}

// What is left of the light from the end of a path: nothing behind something solid. Cloth counts almost up to there, since layers lie close to each other.
float3 path_left(FRAME, Pixel x, float3 dir, float far_) {
    float3 ng = unpack_direction(x.ng), origin = offset_origin(x.p, dot(dir, ng) > 0.0f ? ng : -ng);
    // A path may end at thin cloth, which counts nearly up to there. So the ray has to meet that very point, also where it grazes the cloth.
    if (cloth_here(F) != 0u && far_ < 1e6f) {
        dir = float3(x.p) + dir * far_ - origin;
        far_ = length(dir);
        dir /= far_;
    }
    return light_left_to(F, origin, dir, far_ * 0.998f, cloth_reach(far_), NO_HIT);
}

// Where the surface behind a pixel was in the last frame, in pixels.
float2 pixel_before(FRAME, uint2 px, float2 motion) { return float2(px) + 0.5f + motion * F.size; }

// Junkins et al. 2026: how well the paths of one surface suit another.
float compatibility(Pixel a, Pixel b) {
    if (a.t < 0.0f || b.t < 0.0f) return 0.0f;
    float3 d = float3(a.p) - float3(b.p);
    float s = 0.126f * min(a.t, b.t), c = max(dot(unpack_direction(a.n), unpack_direction(b.n)), 0.0f);
    float c2 = c * c, c4 = c2 * c2;
    return exp(-length(d) / s) * c4 * c4;
}

#define MOST_PATHS 20.0f
// Above this, reuse over time takes the path of the same place without a look at others.
#define SAME_PLACE 0.6f

// The number of paths that the past of a pixel is worth. Where neighbors hold copies of one path, that is few.
float history_worth(FRAME, uint at, uint count) {
    if (count <= 1u) return float(count);
    float copies = tex_read(F.glare_before, uint2(at % uint(F.size.x), at / uint(F.size.x))).a * (1.0f / 255.0f);
    return min(float(count), mix(MOST_PATHS, 1.0f, pow(copies, 0.3f)));
}

// Shadows of cloth that moves may trail behind by about so many meters, or by so many pixels where those are wider.
#define TRAIL 0.03f
#define TRAIL_PIXELS 2.0f
// How little is known any more of the light along the way from a surface to the end of a path, from 0 to 1, since thin cloth on it has moved.
float way_changed(FRAME, Pixel x, Path p) {
    if (cloth_here(F) == 0u || (p.tag & PATH_EXISTS) == 0u) return 0.0f;
    float3 to = (p.tag & PATH_SKY) != 0u ? float3(x.p) + float3(p.p) * 1e4f : float3(p.p);
    return saturate(cloth_moved_between(F, x.p, to) / max(TRAIL, TRAIL_PIXELS * x.t * F.pixel_angle));
}
// The same for one path. One that ends where cloth has moved is of no use, since its end is now behind the cloth or in the air in front of it. That says nothing
// about the light from there, which `way_changed` is about.
float path_changed(FRAME, Pixel x, Path p) {
    if (cloth_here(F) == 0u || (p.tag & (PATH_EXISTS | PATH_SKY | PATH_LIGHT)) != PATH_EXISTS) return way_changed(F, x, p);
    return cloth_moved_between(F, p.p, p.p) > 0.0f ? 1.0f : way_changed(F, x, p);
}
// How little is known of all light of a pixel. The paths around it are as many of each kind as there is light of that kind. Its own is not asked: whether that
// one goes may not depend on what it is.
#define CLOTH_PLACES 6
float cloth_lost(FRAME, uint at, uint before, Pixel x) {
    if (cloth_here(F) == 0u || F.changes[0].cloth_moves == 0u) return 0.0f;
    uint rng = random_seed(uint2(at, 1u), F.frame, 65u);
    int2 size = int2(F.size), p = int2(int(before) % size.x, int(before) / size.x);
    float sum = 0.0f, known = 0.0f;
    for (int i = 0; i < CLOTH_PLACES; i++) {
        float angle = TAU * random(rng), r = 1.5f + 6.0f * random(rng);
        int2 j = p + int2(floor(r * float2(cos(angle), sin(angle)) + 0.5f));
        if (any(j < int2(0)) || any(j >= size)) continue;
        Path q = F.paths[j.y * size.x + j.x];
        if ((q.tag & PATH_EXISTS) == 0u || !(q.weight > 0.0f)) continue;
        sum += way_changed(F, x, q);
        known += 1.0f;
    }
    return known > 0.0f ? sum / known : 0.0f;
}

// The same share for the cells of the light cache around a point of a surface. Single cells have few samples, and neighbors that
// come to different answers would show as spots.
#define LOST_PLACES 8
#define LOST_REACH 1.2f
float cells_lost(FRAME, Pixel x, uint at) {
    float3 p = x.p, n = unpack_direction(x.ng);
    uint layer = (pixel_flags(x) & MATERIAL_CLOTH) != 0u ? cloth_layer(F.path_points[at].instance, pixel_face(x) == 2u) : 0u;
    uint rng = random_seed(uint2(at, 0u), F.frame, 64u);
    float3 t, b;
    basis(n, t, b);
    float sum = 0.0f, known = 0.0f;
    for (int i = 0; i < LOST_PLACES; i++) {
        float2 u = (random2(rng) - 0.5f) * LOST_REACH;
        uint cell = cache_find(F, cell_place(F, p + t * u.x + b * u.y, n, layer, float3(random2(rng), random(rng))));
        if (cell == NO_HIT) continue;
        sum += 1.0f - exp2(-abs(cell_fell(F.cells[cell].count)));
        known += 1.0f;
    }
    return known > 0.0f ? sum / known : 0.0f;
}

// How much of the light that a pixel had in the last frame is no longer right, from 0 to 1, since lamps changed or cloth
// has moved: from what they do to its surface, and from what the light cache found out about all light around it.
// When only a threshold matters, a direct change over that threshold
// settles the question without the eight cache probes. Use 1 for the
// exact share that weights a reservoir.
float history_lost(FRAME, uint at, uint before, Pixel x, float limit) {
    if (F.steady_light != 0u || x.t < 0.0f) return 0.0f;
    float lost = cloth_lost(F, at, before, x);
    if (!lamps_changed(F) || lost > limit || lost == 1.0f) return lost;
    if (changed_now(F)) {
        Path q = F.paths[before];
        if ((q.tag & PATH_LIGHT) != 0u && is_from_changed(F, float3(q.p))) return 1.0f;
        float3 n = unpack_direction(x.n), v = normalize(F.camera_position - float3(x.p));
        float white = max(luminance(pixel_white(F, x, v)), 0.01f);
        lost = max(lost, share_changed_from(luminance(max(unpack_signed_light(q.color), float3(0.0f))) / white, light_changed(F, x.p, n, -1)));
        if (lost > limit || lost == 1.0f) return lost;
    }
    return max(lost, cells_lost(F, x, at));
}
// From here on the past of a pixel is not worth a look.
#define ALL_LOST 0.9f
// And from here on the past of a denoiser is not.
#define MOSTLY_LOST 0.3f

// Invert the history_worth limit once, at compile time. Here the previous
// coordinates are already known and only the decision to hold matters.
bool can_hold(FRAME, uint2 p, uint count) {
    const float least = MOST_PATHS * 0.4f;
    const float limit = pow((MOST_PATHS - least) / (MOST_PATHS - 1.0f), 1.0f / 0.3f);
    return float(count) >= least && tex_read(F.glare_before, p).a <= limit * 255.0f;
}

// Whether a pixel gets new paths in this frame. Where the past is worth a lot, every other frame is enough. In between, a
// pixel holds on to the light it had, together with the surface that this light was found for. That surface has to be where
// it was, and not much darker than the one that the pixel shows now.
bool paths_are_due(FRAME, uint2 px, Pixel x, float2 motion) {
    bool mirror = is_mirror(F, x);
    if (mirror && (x.diffuse & 0xffffffu) == 0u) return false;
    if (F.relight != 0u || F.resized != 0u || ((px.x + px.y + F.frame) & 1u) != 0u || (pixel_flags(x) & PIXEL_MOVED) != 0u || (!mirror && pixel_roughness(x) < MIN_CONNECT_ROUGHNESS)) return true;
    float2 p = pixel_before(F, px, motion);
    if (any(p < 0.0f) || any(p >= F.size)) return true;
    uint j = pixel_index(F, uint2(p));
    if (!can_hold(F, uint2(p), tag_count(F.paths[j].tag))) return true;
    Pixel y = previous_surface(F, j);
    if ((pixel_flags(y) & PIXEL_HELD) != 0u || compatibility(x, y) < SAME_PLACE) return true;
    if (history_lost(F, pixel_index(F, px), j, x, 0.05f) > 0.05f) return true;
    return any(pixel_white(F, x, normalize(F.camera_position - float3(x.p))) > WHITER_MOST * pixel_white(F, y, normalize(F.camera_position - float3(y.p))));
}
