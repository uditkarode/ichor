// The light of pixels for games: steady from frame to frame, and quick.
//
// What lamps bring is known without noise as long as nothing is in the way. So each pixel adds that up over the lamps near it, and
// a ray to one of them only says how much of it arrives. That share changes slowly over a surface, apart from the edges of
// shadows, and is averaged over time and between pixels, while the colors, the relief and the highlights stay as sharp as they
// are: Heitz, Hill and McGuire 2018, "Combining Analytic Direct Illumination and Stochastic Shadows". Light from other
// surfaces comes from the cells of `core/patches.h`, with short rays for corners that are smaller than those, and with a ray for
// what dull surfaces mirror.

// Surfaces that are rougher than this show the mean light of the cells in place of a ray's.
#define GLOSS_MOST 0.6f
#define GLOSS_FADES 0.45f
// And those that mirror less than this share of the light.
#define GLOSS_LEAST 0.042f
// No share of light counts for more than this.
#define SHARE_MOST 12.0f
// The share of the pixels that look for lamps their cell doesn't have.
#define LAMP_SEARCH 0.06f

// How much of what a pixel mirrors comes from a ray. Rough surfaces, and those that mirror little from where they are seen, show
// the light of the cells.
float gloss_kept(FRAME, Pixel x) {
    if (x.t < 0.0f || is_mirror(F, x) || (pixel_flags(x) & (MATERIAL_SKIN | MATERIAL_HAIR)) != 0u) return 0.0f;
    // Light that grazes cloth or goes along its folds comes from too narrow a part of all ways for the cells, and what leather mirrors is most of its look.
    if (pixel_fabric(x) != NO_FABRIC) return 1.0f;
    float4 f0 = unpack_color(x.f0);
    if (f0.a >= GLOSS_MOST) return 0.0f;
    float mirrors = luminance(specular_albedo(f0.rgb, f0.a, max(abs(dot(unpack_direction(x.n), normalize(F.camera_position - float3(x.p)))), 1e-3f)));
    return (1.0f - smoothstep(GLOSS_FADES, GLOSS_MOST, f0.a)) * smoothstep(GLOSS_LEAST, 1.6f * GLOSS_LEAST, mirrors + 0.1f * saturate(0.3f - f0.a));
}
// The share of a lamp's highlight that the ray of a reflection looks for. A lamp that looks larger than what the surface blurs a
// point to is seen in its own shape.
float lamp_mirrored(LampSpot l, float3 p, float alpha) { return smoothstep(1.0f, 3.0f, l.radius / max(length(float3(l.at) - p) * alpha, 1e-6f)); }

// The light that a lamp brings to a pixel if nothing is in the way, as if the lamp were gray and at one point. `kept` is `gloss_kept`.
float3 lamp_unshadowed(FRAME, Pixel x, float3 v, Brdf m, uint lamp, float kept) {
    LampSpot l = F.lamp_spots[lamp];
    if (l.strength == 0.0f) return float3(0.0f);
    if (kept > 0.0f) dim_shine(m, 1.0f - kept * lamp_mirrored(l, x.p, m.alpha));
    float3 to = float3(l.at) - float3(x.p);
    float d2 = max(dot(to, to), 1e-6f), r2 = sq(l.radius);
    to *= 1.0f / sqrt(d2);
    // A lamp's own size widens its highlight.
    spread_shine(m, 0.25f * r2 / (d2 + r2));
    float pdf, much = l.strength * lamp_shows_of(F.lamp_shapes[lamp], to) / (d2 + r2);
    // Some of a large lamp is above the horizon when its middle is not.
    float3 f = brdf_eval(m, v, to, pdf) + m.diffuse * (0.02f * INV_PI * r2 / (d2 + r2));
    if (l.way == 0u) return f * much;
    uint beam = packed_beam(l.way);
    return f * (much * beam_share(beam, -dot(unpack_direction(l.way), to)) / min(2.42f * beam_width(beam), 1.0f));
}

// What arrives of the light of a lamp at a pixel, by a ray to one point of it.
float3 lamp_arrives_from(FRAME, Pixel x, Brdf m, uint lamp, float3 point, INOUT(uint) rng) {
    float3 ng = unpack_direction(x.ng);
    bool front = dot(point - float3(x.p), ng) > 0.0f;
    if (!front && m.back == 0.0f) return float3(0.0f);
    float3 from_ = offset_origin(x.p, front ? ng : -ng), to = near_side(F, from_, lamp, point - from_);
    float far_ = length(to);
    bool behind = !front && cloth_here(F) != 0u && m.woven && F.lamps_watched[lamp].apart != 0u;
    float3 left = behind ? lamp_left_behind(F, from_, to / far_, far_, lamp, pixel_diffuse(x)) : lamp_left(F, from_, to / far_, far_, lamp);
    return !m.hair || (max3(left) > 0.0f && hair_open(F, x, to / far_, rng)) ? left : float3(0.0f);
}
// `light` is a triangle of the lamp.
float3 lamp_arrives(FRAME, Pixel x, Brdf m, uint light, float2 u, INOUT(uint) rng) { return lamp_arrives_from(F, x, m, F.lights[light].lamp, light_point(F.lights[light], u), rng); }
// A large lamp close to thin cloth shines on both of its sides, and the cloth itself hides the lamp from one of them. Each side gets as many rays as it has a
// part in the light. `point` is one on the lamp, which this moves to where the side sees it.
float3 lamp_point_for(FRAME, Pixel x, Brdf m, uint lamp, float3 point, INOUT(uint) rng) {
    if (cloth_here(F) == 0u || !m.woven || m.back == 0.0f) return point;
    LampSpot l = F.lamp_spots[lamp];
    float3 n = unpack_direction(x.ng), p = x.p, at = l.at;
    float d = max(length(at - p), 1e-6f), c = dot(n, at - p) / d, front = luminance(m.diffuse) * light_of_ball(d / l.radius, c), back = luminance(m.through) * light_of_ball(d / l.radius, -c);
    if (front <= 0.0f || back <= 0.0f) return point;
    if (random(rng) * (front + back) >= front) n = -n;
    if (dot(point - p, n) > 0.0f) return point;
    point += n * (2.0f * dot(at - point, n));
    return dot(point - p, n) > 0.0f ? point : at + n * l.radius;
}
// From nearby each point of a lamp is another light. From farther
// away the selection loop already evaluated it, apart from its color.
float3 lamp_colored(FRAME, Pixel x, float3 v, Brdf m, uint light, float2 u, float kept, float3 gray) {
    Light a = F.lights[light];
    Lamp l = F.lamps[a.lamp];
    float3 power = lamp_power(F, a.flags), to = float3(F.lamp_spots[a.lamp].at) - float3(x.p);
    if (sq(l.radius) < NEAR_LAMP * dot(to, to)) return gray * float3(a.radiance) * power / max(luminance(float3(a.radiance)) * luminance(power), 1e-9f);
    LightSample s = light_from(F, a, light_point(a, u) - float3(x.p), a.share * (l.closed != 0u ? 2.0f : 1.0f));
    if (kept > 0.0f) dim_shine(m, 1.0f - kept * lamp_mirrored(F.lamp_spots[a.lamp], x.p, m.alpha));
    float pdf;
    return s.pdf > 0.0f ? brdf_eval(m, v, s.dir, pdf) * s.radiance / s.pdf : float3(0.0f);
}
// What a surface gives back of the light of a lamp that is a ball, on both of its sides. Cloth that lies on a lamp has it right behind it.
float3 ball_on(FRAME, Pixel x, float3 v, Brdf m, uint lamp) {
    LampSpot l = F.lamp_spots[lamp];
    Light first = F.lights[F.lamps[lamp].light];
    // All of its surface, from one part of it and the share of the light that this has.
    float area = first.area / max(first.share, 1e-9f), r = sqrt(area * 0.25f * INV_PI), pdf;
    float3 to = float3(l.at) - float3(x.p), n = m.woven ? m.n : m.nd, sum = float3(0.0f);
    float d = max(length(to), 1e-6f);
    to *= 1.0f / d;
    for (int side = 0; side < 2; side++) {
        float c = dot(n, to), much = light_of_ball(d / r, c);
        if (much > 0.0f) {
            float3 from_ = normalize(to + n * (max(min(r / d, 1.0f) - c, 0.0f) + 1e-3f));
            sum += brdf_eval(m, v, from_, pdf) * (PI * much / max(dot(n, from_), 1e-3f));
        }
        n = -n;
    }
    return sum * (l.strength / area);
}
// The same without chance, for the strongest lamp: from nearby a few points of it stand for all, and its highlight is as if it were round.
float3 lamp_even(FRAME, Pixel x, float3 v, Brdf m, uint lamp, float kept, float3 gray) {
    Lamp l = F.lamps[lamp];
    Light a = F.lights[l.light];
    float3 color = float3(a.radiance) * lamp_power(F, a.flags), to = float3(F.lamp_spots[lamp].at) - float3(x.p);
    color *= 1.0f / max(luminance(color), 1e-9f);
    float near_ = m.hair ? 0.0f : smoothstep(0.5f * NEAR_LAMP, NEAR_LAMP, sq(l.radius) / max(dot(to, to), 1e-6f));
    if (near_ <= 0.0f) return gray * color;
    Brdf shine = m, under = m;
    only_shine(shine);
    without_shine(under);
    float3 round_ = lamp_unshadowed(F, x, v, under, lamp, 0.0f) * color, points = float3(0.0f);
    float ball = cloth_here(F) != 0u ? lamp_is_ball(l, F.lamp_shapes[lamp]) : 0.0f;
    for (int i = 0; i < NEAR_POINTS && ball < 1.0f; i++) {
        Light part = F.lights[part_of_lamp(F, l, (float(i) + 0.5f) / float(NEAR_POINTS))];
        LightSample s = light_from(F, part, near_point(part, i) - float3(x.p), part.share * (l.closed != 0u ? 2.0f : 1.0f));
        float pdf;
        if (s.pdf > 0.0f) points += brdf_eval(under, v, s.dir, pdf) * s.radiance / max(s.pdf, 1e-6f);
    }
    points *= 1.0f / float(NEAR_POINTS);
    if (ball > 0.0f) points = mix(points, ball_on(F, x, v, under, lamp) * color, ball);
    return lamp_unshadowed(F, x, v, shine, lamp, kept) * color + mix(round_, points, near_);
}
// How far the shares of the others mean the same for two pixels, by how much those would bring to each. A pixel that faces a bright
// lamp behind a wall has a small share of much, and one beside it that faces away has a large share of little.
float alike_lit(float a, float b) { return 1.0f / (1.0f + sq(max(a, b) / max(min(a, b), 1e-6f) - 1.0f)); }
// The number that tells lamps apart, small enough for half a float.
float lamp_name(uint lamp) { return float(lamp % 2000u + 1u); }

// Sends each pixel's rays to lamps: one to the lamp that brings the most, as far as the cell knows, and one to any of the others,
// which stands for all of them. `lit_new` gets the share of the light of the others that arrives, by color, and `lamp_new` the share
// of the first one's, and its name. `lamp_totals` holds what those are shares of. What comes of the first one through thin cloth has a color, and so it is
// counted with the others, whose total then has all of the first one's light too.
KERNEL(trace_lamps) {
    uint at = pixel_index(F, px);
    Pixel x = primary_pixel(F, at);
    float3 others = float3(0.0f), share = float3(0.0f), strongest = float3(0.0f), past_cloth = float3(0.0f);
    float arrived = 0.0f, name = 0.0f;
    if (x.t >= 0.0f && ((x.diffuse | x.f0) & 0xffffffu) != 0u) {
        uint rng = random_seed(px, F.frame, 72u), flags = pixel_flags(x);
        float3 v = normalize(F.camera_position - float3(x.p)), ng = unpack_direction(x.ng);
        Brdf m = pixel_brdf(F, x, v);
        float kept_ray = has_image(F, at) ? 0.0f : gloss_kept(F, x);
        uint cell = F.light_count == 0u ? NO_HIT : lamp_cell(F, float3(x.p) + ng * LAMP_ABOVE, float3(0.5f));
        if (cell != NO_HIT) {
            float2 u = steady2(px, F.frame, 73u), w2 = steady2(px, F.frame, 77u);
            // `top` is the slot of the strongest one, and `slot` that of the one among the others.
            uint top = NO_HIT, slot = NO_HIT;
            float most = 0.0f, top_weight = 0.0f, total = 0.0f, best = 0.0f;
            float3 top_light = float3(0.0f), other_light = float3(0.0f);
            // A pixel stays with its lamp until another one is clearly stronger.
            float name_was = 0.0f;
            if (F.reset == 0u && F.resized == 0u) {
                int2 was = int2(pixel_before(F, px, tex_read(F.motion, px).xy));
                if (inside(F, was)) name_was = tex_read(F.lamp_before, uint2(was)).y;
            }
            for (uint i = 0u; i < F.slots_per_cell; i++) {
                uint kept = lamp_entry(F, cell, i), lamp = kept & LAMP_INDEX, k = i;
                if (lamp == LAMP_INDEX) break;
                float seen = float(kept >> 24) / 255.0f;
                float3 f = lamp_unshadowed(F, x, v, m, lamp, kept_ray);
                float bright = luminance(f), w = bright * max(seen, LAMP_HIDDEN);
                if (!(w > 0.0f)) continue;
                float strong = bright * seen_or_veiled(F, seen) * (lamp_name(lamp) == name_was ? 1.5f : 1.0f);
                if (strong > most) {
                    // The one before goes to the others.
                    most = strong;
                    float3 f_was = top_light;
                    float w_was = top_weight;
                    k = top;
                    top = i;
                    top_light = f;
                    top_weight = w;
                    f = f_was;
                    w = w_was;
                    if (k == NO_HIT) continue;
                }
                others += f;
                total += w;
                float q = w / total;
                if (u.x < q) { u.x /= q; slot = k; best = w; other_light = f; } else u.x = (u.x - q) / (1.0f - q);
            }
            others = finite_or_zero(others);
            u.x = min(u.x, 0.999999f);
            if (top != NO_HIT) {
                uint lamp = lamp_entry(F, cell, top) & LAMP_INDEX, light = part_of_lamp(F, F.lamps[lamp], w2.x);
                float2 on = float2(w2.y, random(rng));
                strongest = finite_or_zero(lamp_even(F, x, v, m, lamp, kept_ray, top_light));
                name = lamp_name(lamp);
                if (shows(F, strongest)) {
                    float3 left = lamp_arrives_from(F, x, m, lamp, lamp_point_for(F, x, m, lamp, light_point(F.lights[light], on), rng), rng);
                    // A cell may have most of the picture, and its numbers have sixteen bits.
                    if (random(rng) < 1.0f / 128.0f) note_lamp(F, cell, top, counts_as_arrived(left, rng));
                    // Between a white lamp and cloth on it light goes to and fro, so that more than all of it arrives.
                    if (all(left == float3(1.0f))) arrived = 1.0f;
                    else past_cloth = strongest * left;
                }
            }
            bool others_show = shows(F, others);
            if (cloth_here(F) == CLOTH_OPEN || (cloth_here(F) != 0u && m.woven)) {
                others += strongest;
                share = past_cloth / max(others, float3(1e-12f));
            }
            if (slot != NO_HIT && others_show) {
                uint light = part_of_lamp(F, F.lamps[lamp_entry(F, cell, slot) & LAMP_INDEX], u.x);
                float2 on = float2(u.y, random(rng));
                float3 f = lamp_colored(F, x, v, m, light, on, kept_ray, other_light) * (total / best);
                if (max3(f) > 0.0f) {
                    float3 left = lamp_arrives(F, x, m, light, on, rng);
                    if (random(rng) < 1.0f / 128.0f) note_lamp(F, cell, slot, counts_as_arrived(left, rng));
                    share = min(share + left * f / max(others, float3(1e-12f)), float3(SHARE_MOST));
                }
            }
            // A few pixels look for lamps that the cell has crossed out: a door may have opened.
            if (random(rng) < LAMP_SEARCH && F.lamps_near > 0u) {
                uint lamp = min(uint(random(rng) * float(F.lamps_near)), F.lamps_near - 1u), word = cell * hidden_words(F) + lamp / 32u, bit_ = 1u << (lamp & 31u);
                // Pixels can uncover different lamps in the same word.
                if ((atomic_get(F.lamps_hidden[word]) & bit_) != 0u && max3(lamp_arrives(F, x, m, part_of_lamp(F, F.lamps[lamp], random(rng)), random2(rng), rng)) > 0.0f) {
                    atomic_and(F.lamps_hidden[word], ~bit_);
                    atomic_take(F.lamp_cells[cell].found, 1u);
                }
            }
        }
        others = max(others, m.diffuse * (1e-3f / max(F.state[0].exposure, 1e-9f)));
    }
    F.lamp_totals[at].strongest = strongest;
    F.lamp_totals[at].others = others;
    tex_write(F.lit_new_out, px, float4(share, 0.0f));
    tex_write(F.lamp_new_out, px, float4(arrived, name, luminance(others) * F.state[0].exposure, 0.0f));
}

bool has_gloss(FRAME, Pixel x) { return gloss_kept(F, x) > 0.0f; }

// Reflection history is half precision. One overflow here can spread across
// a whole surface through the spatial filter and then back into the next frame.
float4 kept_gloss(float4 g) {
    return float4(min(finite_or_zero(g.rgb), float3(60000.0f)), abs(g.a) <= 60000.0f ? g.a : 0.0f);
}

// How many ways a ray off cloth is picked from.
#define FIBER_TRIES 4
// What a dull surface mirrors, over what it gives back of it, and how far that is.
float4 gloss_of(FRAME, uint2 px, Pixel x, float3 ng, INOUT(uint) rng) {
    float3 v = normalize(F.camera_position - float3(x.p));
    Brdf m = whole_brdf(x, v);
    m.specular_chance = 1.0f;
    float2 u = steady2(px, F.frame, 76u);
    float3 origin = offset_origin(x.p, ng), dir, f, whole, light;
    float pdf = 1.0f;
    if (m.woven) {
        // About half of the ways that fibers send light lead into the cloth. So one of a few is taken by how much each brings: Talbot et al. 2005,
        // "Importance Resampling for Global Illumination".
        float sum = 0.0f;
        dir = ng;
        f = float3(0.0f);
        for (int i = 0; i < FIBER_TRIES; i++) {
            float3 l, much = fibers_sample(m, v, float3(i == 0 ? u : random2(rng), random(rng)), random(rng), l);
            float w = dot(l, ng) > 0.0f ? luminance(much) : 0.0f;
            sum += w;
            if (random(rng) * sum < w) {
                dir = l;
                f = much / w;
            }
        }
        f *= sum / float(FIBER_TRIES);
        whole = fibers_albedo(m);
    } else {
        float4 f0 = unpack_color(x.f0);
        dir = brdf_direction(m, v, float3(u, 0.0f), true);
        f = brdf_eval_layer(m, v, dir, true, pdf);
        whole = specular_albedo(f0.rgb, f0.a, m.nov);
    }
    whole = max(whole, float3(1e-3f));
    float below = dot(dir, ng);
    if (below < 0.01f) dir = normalize(dir + ng * (0.02f - below));
    Hit h;
    float far_ = 1000.0f;
    if (!trace_bounce(F, origin, dir, h)) light = sky_radiance(F, dir);
    else {
        Bounce s = sharp_bounce(F, dir, h, (m.woven ? m.alpha : sq(pixel_roughness(x))) * 0.5f);
        // Small lamps are in the light of `trace_lamps`.
        if (s.light != NO_LIGHT) s.glow *= lamp_mirrored(F.lamp_spots[F.lights[s.light].lamp], x.p, m.alpha);
        light = dull_light(F, s, dir, h.instance >= F.first_mover, rng);
        far_ = h.t;
    }
    light = pdf > 0.0f ? light * min(f / (pdf * whole), float3(3.0f)) : float3(0.0f);
    float most = PATCH_BRIGHTEST / max(F.state[0].exposure, 1e-9f), bright = luminance(light);
    return float4(finite_or_zero(bright > most ? light * (most / bright) : light), far_);
}
// How open a pixel is to short rays that go where its light comes from, from 0 in a corner to 1.
float open_of(FRAME, uint2 px, Pixel x, float3 ng, INOUT(uint) rng) {
    if ((pixel_flags(x) & (MATERIAL_HAIR | MATERIAL_PASSES)) != 0u) return 1.0f;
    float3 u = float3(random2(rng), random(rng));
    Bounced b = bounced_by_chance(F, x.p, ng, pixel_face(x), ng, (pixel_flags(x) & PIXEL_MOVED) != 0u, u, random(rng));
    LitFrom from_ = lit_from(b.way / max(b.much, 1e-9f), ng);
    float reach = patch_reach(F, x.p);
    Hit h;
    return trace_near(F, offset_origin(x.p, ng), lit_way(from_, ng, steady2(px, F.frame, 74u), b.much > 0.0f ? steady2(px, F.frame, 79u).x : 0.0f), reach, h) ? sq(h.t / reach) : 1.0f;
}

// Reflect and test openness for alternating pixels. The other half
// have no sample (-1) until the next frame. Consecutive pairs of
// linear indices always contain one sample, even at odd widths
// where the checkerboard alternates across row boundaries.
float new_openness(FRAME, uint2 at) {
    if (((at.x + at.y + F.frame) & 1u) != 0u) return -1.0f;
    return F.open_new[pixel_index(F, at) >> 1u];
}
KERNEL(trace_gloss) {
    uint side = (px.y + F.frame) & 1u;
    uint2 at = uint2(px.x * 2u + side, px.y), rests = uint2(px.x * 2u + 1u - side, px.y);
    if (inside(F, int2(rests))) {
        if (!has_image(F, pixel_index(F, rests))) tex_write(F.gloss_new_out, rests, float4(0.0f, 0.0f, 0.0f, -1.0f));
    }
    if (!inside(F, int2(at))) return;
    Pixel x = primary_pixel(F, pixel_index(F, at));
    bool image = has_image(F, pixel_index(F, at));
    float4 found = float4(0.0f);
    float open = 1.0f;
    if (x.t >= 0.0f && ((x.diffuse | x.f0) & 0xffffffu) != 0u) {
        uint rng = random_seed(at, F.frame, 75u);
        float3 ng = unpack_direction(x.ng);
        if (!image && has_gloss(F, x)) found = gloss_of(F, at, x, ng, rng);
        open = open_of(F, at, x, ng, rng);
    }
    if (!image) tex_write(F.gloss_new_out, at, kept_gloss(found));
    F.open_new[pixel_index(F, at) >> 1u] = open;
}

// Frames that the slow and the quick average reach back.
#define KEPT_FRAMES 48.0f
#define KEPT_QUICK 6.0f
#define SPOT_MOST 2.0f
// A share that rays to a lamp in sight may well have.
#define SPOT_LEAST 1.8f

// How far another pixel belongs to the same surface, whatever relief its texture has, from 0 to 1.
float same_place(FRAME, float3 p, float3 ng, float wide, int2 q, bool leaf) {
    LitPoint point = F.lit_points[pixel_index(F, uint2(q))];
    if (all(float3(point.p) == float3(0.0f))) return 0.0f;
    float off = abs(dot(float3(point.p) - p, ng)) / wide;
    if (leaf) return exp(-off);
    if (off > 2.0f) return 0.0f;
    float c = saturate(dot(unpack_direction(point.ng), ng)), c2 = c * c, c4 = c2 * c2;
    return exp(-off * off) * c4 * c4;
}

// What the rays of this frame say about the shares of the others and of the strongest lamp around a pixel: the means, how far those
// may be off, and how much single rays spread, squared. `others` is the first mean in color, and `rays` their number.
struct LitAround { float2 mean, stray, spread; float3 others; float rays; };

#define AROUND 3
LitAround lit_around(FRAME, uint2 px, Pixel x, float4 lamp) {
    float2 sum = float2(0.0f), squares = float2(0.0f);
    float3 ng = unpack_direction(x.ng), p = place_at(F, float2(px), tex_read(F.depth, px).x), others = float3(0.0f);
    float n = 0.0f, wide = x.t * F.pixel_angle * 3.0f + 0.002f;
    for (int i = -AROUND; i <= AROUND; i++) {
        for (int j = -AROUND; j <= AROUND; j++) {
            int2 q = int2(px) + int2(j, i);
            if (!inside(F, q)) continue;
            float4 l = tex_read(F.lamp_new, uint2(q));
            float depth = tex_read(F.depth, uint2(q)).x;
            if (l.y != lamp.y || depth <= 0.0f || abs(dot(place_at(F, float2(q), depth) - p, ng)) > wide) continue;
            float3 rgb = tex_read(F.lit_new, uint2(q)).rgb;
            float2 c = float2(luminance(rgb), l.x);
            others += rgb;
            sum += c;
            squares += c * c;
            n += 1.0f;
        }
    }
    LitAround a;
    a.rays = n;
    a.others = others / max(n, 1.0f);
    a.mean = sum / max(n, 1.0f);
    // Few rays don't say how much they spread.
    a.spread = max(squares / max(n, 1.0f) - a.mean * a.mean, float2(0.0f));
    a.stray = n < 6.0f ? float2(1e6f) : 2.0f * sqrt(a.spread / n) + 1.0f / n;
    return a;
}

// A pixel whose light changes by more than this share from one frame to the next is drawn anew.
#define LIGHT_LEFT 0.3f

// Adds what is new to what a pixel's place had before. `lit_known` counts the frames and holds how much the numbers of single
// frames spread, squared: the share of the light of all lamps but the strongest, that of the strongest, and the reflection.
KERNEL(keep_light) {
    uint at = pixel_index(F, px);
    Pixel x = primary_pixel(F, at);
    // The camera origin is on no visible surface. Mark sky with it.
    float depth = tex_read(F.depth, px).x;
    F.lit_points[at].p = depth > 0.0f ? place_at(F, float2(px), depth) : float3(0.0f);
    F.lit_points[at].ng = x.ng;
    if (x.t < 0.0f) {
        tex_write(F.lit_out, px, float4(0.0f));
        tex_write(F.lamp_out, px, float4(0.0f));
        tex_write(F.gloss_out, px, float4(0.0f));
        tex_write(F.lit_known_out, px, float4(0.0f));
        tex_write(F.lit_quick_out, px, float4(0.0f));
        if (F.denoiser != DENOISER_OWN) tex_write(F.motion_lit_out, px, tex_read(F.motion, px));
        return;
    }
    float4 lit = float4(tex_read(F.lit_new, px).rgb, new_openness(F, px)), gloss = tex_read(F.gloss_new, px);
    float4 lamp = tex_read(F.lamp_new, px);
    // Images have no noise, and move in another way than the mirror.
    bool image = has_image(F, at);
    float lamp_was = 0.0f, lamp_weight = 0.0f, all_was = 0.0f;
    float4 lit_was = float4(0.0f), gloss_was = float4(0.0f), known = float4(0.0f), quick = float4(0.0f);
    float weight = 0.0f, weight_first = 0.0f;
    if (F.reset == 0u && F.resized == 0u) {
        float2 was = pixel_before(F, px, tex_read(F.motion, px).xy) - 0.5f, base = floor(was + 0.001f), u = saturate(was - base);
        float3 n = unpack_direction(x.ng);
        bool leaf = (pixel_flags(x) & MATERIAL_FOLIAGE) != 0u;
        // Of a surface as thin as a pixel, the frame before may have only a pixel beside this one.
        for (int i = 0; i < 13; i++) {
            if (i == 4 && lamp_weight > 0.05f) break;
            float w = i > 3 ? 1.0f : ((i & 1) != 0 ? u.x : 1.0f - u.x) * ((i >> 1) != 0 ? u.y : 1.0f - u.y);
            int2 q = i > 3 ? int2(round(was)) + int2((i - 4) % 3 - 1, (i - 4) / 3 - 1) : int2(base) + int2(i & 1, i >> 1);
            if (w < 0.002f || !inside(F, q)) continue;
            PointData y = F.past_points[pixel_index(F, uint2(q))];
            // Leaves and grass are smaller than what they move by.
            if (y.t < 0.0f || (!leaf && dot(unpack_direction(y.ng), n) < 0.7f)) continue;
            // What moves has gone on since, so only its distance tells whether it is the same.
            if (leaf || (pixel_flags(x) & PIXEL_MOVED) != 0u ? abs(y.t - x.t) > 0.03f * x.t + 0.03f : abs(dot(float3(y.p) - float3(x.p), n)) > 0.01f * x.t + 0.02f) continue;
            float4 l = tex_read(F.lit_before, uint2(q)), k = tex_read(F.lit_known_before, uint2(q)), c = tex_read(F.lit_quick_before, uint2(q));
            if (i < 4 || weight_first <= 0.01f) {
                float4 g = tex_read(F.gloss_before, uint2(q));
                gloss_was += float4(g.rgb, abs(g.a)) * w;
                lit_was.a += l.a * w;
                known.w += k.w * w;
                quick.z += c.z * w;
                all_was += c.w * w;
                weight += w;
                if (i < 4) weight_first += w;
            }
            // With another strongest lamp the shares are those of other light.
            float4 name = tex_read(F.lamp_before, uint2(q));
            if (name.y != lamp.y) continue;
            w *= alike_lit(name.z, lamp.z);
            lit_was.rgb += l.rgb * w;
            known.xyz += k.xyz * w;
            quick.xy += c.xy * w;
            lamp_was += name.x * w;
            lamp_weight += w;
        }
    }
    // Rare rays that bring a lot would show as spots: no pixel is much brighter than the second of those around it.
    float2 first = float2(0.0f), second = float2(0.0f);
    float4 gloss_near = float4(0.0f);
    float open_near = 0.0f, opens = 0.0f, glosses = 0.0f;
    for (int k = 0; k < 9; k++) {
        int2 q = int2(px) + int2(k % 3 - 1, k / 3 - 1);
        if (k == 4 || !inside(F, q)) continue;
        float4 l = tex_read(F.lit_new, uint2(q)), g = tex_read(F.gloss_new, uint2(q));
        float o = new_openness(F, uint2(q));
        if (o >= 0.0f) { open_near += o; opens += 1.0f; }
        if (g.a > 0.0f) { gloss_near += g; glosses += 1.0f; }
        float2 c = float2(luminance(l.rgb), luminance(g.rgb));
        second = max(second, min(first, c));
        first = max(first, c);
    }
    float2 bright = max(float2(luminance(lit.rgb), luminance(gloss.rgb)), float2(1e-9f)), held = min(float2(1.0f), max(second * SPOT_MOST, float2(SPOT_LEAST, 0.02f / max(F.state[0].exposure, 1e-9f))) / bright);
    lit.rgb *= held.x;
    // Fabrics gather from far apart, where a few bright ways are no spots.
    if (!image && pixel_fabric(x) == NO_FABRIC) gloss.rgb *= held.y;
    // Without a ray in this frame the past stays as it is, or the pixels around stand in.
    bool rests = gloss.a < 0.0f && !image, open_rests = lit.a < 0.0f;
    if (rests) gloss = gloss_near / max(glosses, 1.0f);
    if (open_rests) lit.a = opens > 0.0f ? open_near / opens : 1.0f;
    float3 now = float3(luminance(lit.rgb), lamp.x, luminance(gloss.rgb) * F.state[0].exposure);
    float frames = 1.0f, share = 1.0f, old = 1.0f;
    float2 spread = float2(1.0f, 0.25f);
    bool same = weight > 0.01f && lamp_weight > 0.05f;
    // A pixel without a past begins with what the rays around it say.
    if (!same) {
        LitAround a = lit_around(F, px, x, lamp);
        if (a.rays >= 6.0f) {
            lit.rgb = a.others;
            lamp.x = a.mean.y;
            now.xy = a.mean;
            spread = a.spread + 0.02f;
            frames = min(a.rays / 6.0f, KEPT_QUICK - 1.0f);
        }
    }
    if (weight > 0.01f) {
        float k = 1.0f / weight, l = 1.0f / max(lamp_weight, 1e-6f);
        gloss_was *= k;
        lit_was.a *= k;
        known.w *= k;
        quick.z *= k;
        all_was *= k;
        if (same) {
            lit_was.rgb *= l;
            known.xyz *= l;
            quick.xy *= l;
            lamp_was *= l;
            // The past may not say what the rays around deny, or shadows would follow a lamp that moves long after it.
            if (F.changes[0].moving > 0u) {
                LitAround a = lit_around(F, px, x, lamp);
                float2 slow = float2(luminance(lit_was.rgb), lamp_was), held = clamp(slow, a.mean - a.stray, a.mean + a.stray), off = abs(held - slow);
                lit_was.rgb = slow.x > 1e-4f ? lit_was.rgb * (held.x / slow.x) : lit_was.rgb + held.x;
                lamp_was = held.y;
                quick.xy = clamp(quick.xy, a.mean - a.stray, a.mean + a.stray);
                if (max(off.x, off.y) > 0.02f) known.x = min(known.x, KEPT_QUICK);
                known.yz = max(known.yz, a.spread);
            }
            frames = min(known.x + 1.0f, KEPT_FRAMES);
        } else {
            lit_was.rgb = lit.rgb;
            known.yz = spread;
            quick.xy = now.xy;
            lamp_was = lamp.x;
        }
        share = same ? 1.0f / frames : 1.0f;
        // Against the quick average, so that a change of the light counts as noise only for a moment.
        float3 off = now - quick.xyz, pace = max(share, 1.0f / 16.0f), swift = max(share, 1.0f / KEPT_QUICK);
        // Corners and reflections go on when only the lamp is another one.
        old = same ? share : min(share, 1.0f / 16.0f);
        if (!same) {
            pace = float3(0.0f);
            swift.z = 1.0f / KEPT_QUICK;
        }
        rests = rests && old < 0.3f;
        open_rests = open_rests && old < 0.3f;
        if (rests) pace.z = swift.z = 0.0f;
        known = float4(known.x, known.yzw + (off * off - known.yzw) * pace);
        quick.xyz += off * swift;
    } else {
        rests = open_rests = false;
        known = float4(0.0f, spread, sq(now.z) + 0.01f);
        quick.xyz = now;
    }
    // The sun moves on, and with it what is mirrored.
    float gloss_share = F.relight != 0u || image ? 1.0f : rests ? 0.0f : min(2.0f * max(old, 1.0f / 32.0f), 1.0f);
    lit = lit_was + (lit - lit_was) * float4(share, share, share, open_rests ? 0.0f : min(2.0f * old, 1.0f));
    lamp.x = mix(lamp_was, lamp.x, share);
    gloss = mix(gloss_was, gloss, gloss_share);
    if (F.denoiser != DENOISER_OWN) {
        // All light of lamps on a white surface. The upscaler forgets pixels that seem to come from outside the picture.
        float white = max(luminance(unpack_color(x.diffuse).rgb), 0.02f), e = F.state[0].exposure;
        float2 motion = tex_read(F.motion, px).xy;
        quick.w = min(luminance(float3(F.lamp_totals[at].strongest) * lamp.x + float3(F.lamp_totals[at].others) * lit.rgb) * e / white, 60000.0f);
        if (F.changes[0].count > 0u && weight > 0.01f && abs(quick.w - all_was) > LIGHT_LEFT * max(max(quick.w, all_was), 0.01f)) motion = float2(4.0f);
        tex_write(F.motion_lit_out, px, float4(motion, 0.0f, 0.0f));
    }
    tex_write(F.lit_out, px, lit);
    tex_write(F.lamp_out, px, lamp);
    tex_write(F.gloss_out, px, kept_gloss(gloss));
    tex_write(F.lit_known_out, px, float4(frames, clamp(known.yzw, float3(0.0f), float3(60000.0f))));
    tex_write(F.lit_quick_out, px, quick);
    tex_write(F.lit_drift_out, px, float4(quick.xyz - float3(luminance(lit.rgb), lamp.x, luminance(gloss.rgb) * F.state[0].exposure), quick.y));
}

// Stands for the noise of an image, which is blurred by its mirror's roughness alone.
#define IMAGE_BLURS 1e4f
// The same for what fabrics mirror. Few of their rays bring most of the light, and a blur that leaves out what is much brighter would lose it.
#define FABRIC_BLURS 1e3f

// Moves the slow average to where the quick one is, which follows shadows that move, as far as the pixels around agree. And
// writes down for the blur how much noise is left in each pixel: `lit_calm` has what two pixels may differ by, for the shares of the
// others and of the strongest lamp and for the reflection, and the square of the roughness, or 0 where there is no reflection, or -1
// for leaves. It is 0 all over where there is nothing to blur.
KERNEL(hold_light) {
    uint at = pixel_index(F, px);
    Pixel x = primary_pixel(F, at);
    float4 lit = tex_read(F.lit_now, px), gloss = tex_read(F.gloss_now, px), lamp = tex_read(F.lamp_now, px), calm = float4(0.0f);
    if (x.t >= 0.0f) {
        float4 known = tex_read(F.lit_known, px), own_drift = tex_read(F.lit_drift, px);
        bool image = has_image(F, at);
        bool leaf = (pixel_flags(x) & MATERIAL_FOLIAGE) != 0u;
        float e = F.state[0].exposure;
        // By how much the shares count in the picture. Close to a lamp even a small one shows.
        float3 shown = max(float3(luminance(float3(F.lamp_totals[at].others)), luminance(float3(F.lamp_totals[at].strongest)), 0.0f) * e, float3(1.0f)), noise = known.yzw;
        // Rays arrive or they don't, and the spread of that follows from the mean.
        if (known.x < KEPT_QUICK) {
            // One ray says nothing about that, so those of the pixels around count too.
            float sum = 0.5f, all_ = 1.0f;
            float3 n = unpack_direction(x.ng), p = F.lit_points[at].p;
            for (int i = 0; i < 9; i++) {
                int2 q = int2(px) + (int2(i % 3, i / 3) - 1) * 2;
                if (!inside(F, q)) continue;
                float4 l = tex_read(F.lamp_now, uint2(q));
                if (l.y != lamp.y || same_place(F, p, n, x.t * F.pixel_angle * 4.0f + 0.002f, q, leaf) < 0.2f) continue;
                sum += l.x;
                all_ += 1.0f;
            }
            noise.y = sum / all_ * (1.0f - sum / all_) + 0.02f;
        } else noise.y = min(noise.y, max(own_drift.w * (1.0f - own_drift.w), 0.0f) + 0.02f);
        if (known.x > KEPT_QUICK) {
            float3 n = unpack_direction(x.ng), p = F.lit_points[at].p, off = float3(0.0f);
            float weight = 0.0f, squares = 0.0f, mean = 0.0f, wide = x.t * F.pixel_angle * 9.0f + 0.002f;
            // Other ones for each pixel and frame, so that no pattern grows.
            uint rng = random_seed(px, F.frame, 78u);
            float turn = TAU * random(rng);
            for (int i = 0; i < 9; i++) {
                float a = turn + 2.4f * float(i), far_ = 0.8f + 1.5f * sqrt(float(i));
                int2 q = i == 0 ? int2(px) : int2(px) + int2(round(float2(cos(a), sin(a)) * far_));
                if (!inside(F, q)) continue;
                // Falls off softly: with a plain mean, stripes of some widths would grow from frame to frame.
                float4 l = tex_read(F.lamp_now, uint2(q));
                float w = i == 0 ? 1.0f : same_place(F, p, n, wide, q, leaf) * (l.y == lamp.y ? exp(-0.1f * far_ * far_) * alike_lit(l.z, lamp.z) : 0.0f);
                if (w < 0.01f) continue;
                float4 d = tex_read(F.lit_drift, uint2(q));
                off += d.xyz * w;
                mean += d.w * w;
                weight += w;
                squares += w * w;
            }
            off /= weight;
            mean /= weight;
            float3 own = float3(luminance(lit.rgb), lamp.x, luminance(gloss.rgb) * e), spread = noise;
            // Where no ray arrived for a while, or each one did, what is left of another time has to go: a highlight shows even a little.
            float both = max(mean * (1.0f - mean), 0.0f);
            spread.y = min(known.z, both) + min(6.0f * both + 0.001f, 0.03f);
            // Where the two differ by more than the noise of the quick one, the light has changed.
            float3 stray = sqrt(spread * (squares / (weight * weight * 2.0f * KEPT_QUICK))) + (own + off) * 0.02f + 0.004f / shown;
            float3 held = max(own + off * smoothstep(float3(2.0f), float3(4.0f), abs(off) / max(stray, float3(1e-6f))), float3(0.0f));
            lit.rgb = own.x > 1e-4f ? lit.rgb * (held.x / own.x) : lit.rgb + held.x;
            lamp.x = held.y;
            if (!image && pixel_fabric(x) == NO_FABRIC) gloss.rgb = own.z > 1e-6f ? gloss.rgb * (held.z / own.z) : gloss.rgb + held.z / max(e, 1e-9f);
        }
        // What is left of the noise after so many frames.
        bool glossy = has_gloss(F, x);
        noise = sqrt(noise / max(known.x, 1.0f));
        bool rests = (noise.x * shown.x + noise.y * shown.y) < 0.01f && lit.a > 0.98f && (!glossy || noise.z < 0.004f);
        if (image) calm = float4(noise.xy + 0.01f / shown.xy, IMAGE_BLURS, max(sq(float((F.pane_weights[at].tag >> 16) & 0xffu) / 255.0f), 1e-4f));
        else if (!rests || known.x < 16.0f) calm = float4(noise.xy + 0.01f / shown.xy, pixel_fabric(x) != NO_FABRIC ? FABRIC_BLURS : noise.z + 0.003f / shown.z, leaf ? -1.0f : glossy ? max(sq(pixel_roughness(x)), 1e-3f) : 0.0f);
    }
    tex_write(F.lit_new_out, px, lit);
    tex_write(F.lamp_new_out, px, float4(lamp.xyz, lit.a));
    tex_write(F.gloss_new_out, px, kept_gloss(gloss));
    tex_write(F.lit_calm_out, px, calm);
}

// How wide the blur of an image is, as a bell curve, over the square of the roughness.
#define IMAGE_WIDTH 1.7f
// The openness of a pixel is in `lamp.w`, where it gets blurred for the picture, and also in `lit.a`, which stays as it was for the next
// frame: joints and cracks are a pixel wide, and a little blur in each frame would add up until they are gone.
struct Soft { float4 lit, lamp, gloss; };
// About how far the openness of single frames strays.
#define OPEN_STRAYS 0.35f

// One step of a filter whose steps reach ever farther: `far_` pixels between the ones it looks at.
Soft blur_light(FRAME, TEXTURE lit_from, TEXTURE lamp_from, TEXTURE gloss_from, uint2 px, int far_) {
    Soft o;
    o.lit = tex_read(lit_from, px);
    o.lamp = tex_read(lamp_from, px);
    o.gloss = tex_read(gloss_from, px);
    float4 calm = tex_read(F.lit_calm, px);
    if (calm.x <= 0.0f) return o;
    float e = F.state[0].exposure, frames = max(tex_read(F.lit_known, px).x, 1.0f);
    float4 own = float4(luminance(o.lit.rgb), o.lamp.x, luminance(o.gloss.rgb) * e, o.lamp.w);
    float4 sharp = 1.0f / (float4(calm.xyz, OPEN_STRAYS / sqrt(frames)) * (far_ > 1 ? 1.0f : 2.0f) + float4(0.0f, 0.0f, 0.01f * own.z, 0.02f));
    bool leaf = calm.w < 0.0f, glossy = calm.w > 0.0f, image = calm.z >= 0.5f * IMAGE_BLURS;
    LitPoint point = F.lit_points[pixel_index(F, px)];
    float3 n = unpack_direction(point.ng), p = point.p;
    float t = length(p), wide = (t * F.pixel_angle * 1.5f + 0.001f) * float(far_);
    // A reflection only spreads as far as the roughness blurs it.
    float away = abs(o.gloss.a), radius = calm.w * (image ? IMAGE_WIDTH : 0.5f) * away / ((t + away) * F.pixel_angle) + (image ? 1e-3f : 0.5f), narrow = 0.5f / (radius * radius);
    glossy = glossy && exp(-float(far_ * far_) * narrow) > 0.01f;
    // Of an image it is longer in the plane of the view, where the mirror leans away.
    float2 leans = float2(0.0f);
    float flat_ = 1.0f;
    if (image && glossy) {
        float3 v = p * (-1.0f / max(t, 1e-6f));
        flat_ = 1.0f / sq(max(dot(n, v), 0.15f));
        leans = float2(dot(F.camera_right, n), -dot(F.camera_up, n));
        leans *= 1.0f / max(length(leans), 1e-5f);
    }
    float4 gloss = o.gloss, weight = float4(1.0f);
    float3 lit = o.lit.rgb;
    float lamp = o.lamp.x, open = o.lamp.w;
    for (int i = 0; i < 9; i++) {
        int2 k = int2(i % 3 - 1, i / 3 - 1), q = int2(px) + k * far_;
        if (i == 4 || !inside(F, q)) continue;
        float w = (k.x == 0 ? 1.0f : 0.5f) * (k.y == 0 ? 1.0f : 0.5f) * same_place(F, p, n, wide, q, leaf);
        if (w < 0.003f) continue;
        float4 a = tex_read(lit_from, uint2(q)), g = float4(0.0f);
        float4 l = tex_read(lamp_from, uint2(q));
        float4 there = float4(luminance(a.rgb), l.x, 0.0f, l.w);
        if (glossy) {
            g = tex_read(gloss_from, uint2(q));
            there.z = luminance(g.rgb) * e;
        }
        float4 ws = w * exp(-abs(there - own) * sharp);
        // A pixel whose strongest lamp is another one has other shares.
        if (l.y != o.lamp.y) ws.x = ws.y = 0.0f;
        else ws.x *= alike_lit(l.z, o.lamp.z);
        ws.z *= glossy && (image ? g.a < 0.0f : g.a > 0.0f) ? exp(-(image ? sq(dot(float2(k), leans)) + sq(float(k.x) * leans.y - float(k.y) * leans.x) * flat_ : float(dot(float2(k), float2(k)))) * float(far_ * far_) * narrow) : 0.0f;
        // After some frames the narrow steps are enough for the noise, and wide ones would blur thin joints.
        if (far_ > 2 && frames > 16.0f) ws.w = 0.0f;
        lit += a.rgb * ws.x;
        lamp += l.x * ws.y;
        open += l.w * ws.w;
        gloss += g * ws.z;
        weight += ws;
    }
    o.lit.rgb = lit / weight.x;
    o.lamp.x = lamp / weight.y;
    o.lamp.w = open / weight.w;
    o.gloss = kept_gloss(gloss / weight.z);
    return o;
}

// The first step also goes into the past, so that the next frame begins with less noise.
KERNEL(blur_first) {
    Soft o = blur_light(F, F.lit_new, F.lamp_new, F.gloss_new, px, 1);
    tex_write(F.lit_out, px, o.lit);
    tex_write(F.lamp_out, px, o.lamp);
    tex_write(F.gloss_out, px, o.gloss);
}
KERNEL(blur_a) {
    // With a stride of two, read the first blur directly from the new history.
    Soft o;
    if (push.a == 2u) o = blur_light(F, F.lit_now, F.lamp_now, F.gloss_now, px, 2);
    else o = blur_light(F, F.lit_soft, F.lamp_soft, F.gloss_soft, px, int(push.a));
    tex_write(F.lamp_new_out, px, o.lamp);
    tex_write(F.lit_new_out, px, o.lit);
    tex_write(F.gloss_new_out, px, o.gloss);
}
KERNEL(blur_b) {
    Soft o = blur_light(F, F.lit_new, F.lamp_new, F.gloss_new, px, int(push.a));
    tex_write(F.lamp_soft_out, px, o.lamp);
    tex_write(F.lit_soft_out, px, o.lit);
    tex_write(F.gloss_soft_out, px, o.gloss);
}

// The light in a corner that is open to a share of it, and whose sides send light of their color to each other: Stewart and Langer 1997,
// "Towards Accurate Recovery of Shape from Shading under Diffuse Lighting".
float3 corner_light(float open, float3 color) { return open / (1.0f - color * (1.0f - open)); }

// All light of a pixel but the sun's.
float3 steady_light(FRAME, uint2 px, Pixel x, float3 v) {
    uint flags = pixel_flags(x);
    float4 lit = tex_read(F.lit_soft, px), lamp = tex_read(F.lamp_soft, px), f0 = unpack_color(x.f0);
    uint at = pixel_index(F, px);
    float3 light = float3(F.lamp_totals[at].strongest) * lamp.x + float3(F.lamp_totals[at].others) * lit.rgb, ng = unpack_direction(x.ng), n = unpack_direction(x.n);
    bool hair = (flags & MATERIAL_HAIR) != 0u, moves = (flags & PIXEL_MOVED) != 0u;
    if (hair) n = ng;
    // Most of what a rough surface mirrors comes from between the way of a mirror and its normal: Lagarde and de Rousiers 2014, "Moving
    // Frostbite to Physically Based Rendering".
    float alpha = sq(f0.a);
    float3 to = normalize(mix(n, reflect(-v, n), (1.0f - alpha) * (sqrt(1.0f - alpha) + alpha)));
    Bounced b = bounced_at(F, x.p, ng, pixel_face(x), ng, to, f0.a, moves);
    // The light of the cell already has the mean of its corners in it.
    float3 color = min(pixel_diffuse(x), float3(0.95f)), corner = min(corner_light(saturate(lamp.w), color) / corner_light(clamp(b.open, 0.05f, 1.0f), color), float3(1.3f));
    // What comes from one half of all directions counts by three quarters for hair, as the mean of `hair_spread` over that half.
    LitFrom from_ = lit_from(b.way / max(b.much, 1e-9f), ng);
    if (pixel_is_cloth(x)) {
        Brdf m = woven_brdf(x, v);
        light += m.diffuse * cloth_past_mean(m.cloth) * b.light * (lit_turned(from_, ng, n) * corner) + fibers_albedo(m) * tex_read(F.gloss_soft, px).rgb;
        if (max3(m.through) > 0.0f) light += m.through * bounced_at(F, x.p, -ng, face_behind(pixel_face(x)), -n, -n, 1.0f, moves).light;
        return light;
    }
    Brdf m = without_mirror(F, x, plain_brdf(x, v));
    light += m.diffuse * b.light * (hair ? float3(0.75f) : matte_share_of(m, v, from_.even_, from_.way) * lit_turned(from_, ng, n) * corner);
    if (max3(m.through) > 0.0f && !hair) light += m.through * bounced_at(F, x.p, -ng, face_behind(pixel_face(x)), -n, -n, 1.0f, moves).light;
    if (hair) return light + m.f0 * b.light * 0.3f;
    if (is_mirror(F, x)) return light;
    float3 shine = b.shine * corner;
    float kept = has_image(F, at) ? 0.0f : gloss_kept(F, x);
    if (kept > 0.0f) shine = mix(shine, tex_read(F.gloss_soft, px).rgb, kept);
    return light + specular_albedo(f0.rgb, f0.a, m.nov) * shine;
}
