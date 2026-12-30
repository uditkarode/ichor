// About how much light there is in the shade, over that in the sun.
float shade_share(FRAME, float3 sun) {
    // The sky, what the street sends back, and what is too dim for the picture to show.
    float bright = luminance(sun), rest = PI * luminance(float3(F.state[0].above)) + 0.15f * bright + 0.3f / max(F.state[0].exposure, 1e-9f);
    return rest / (rest + bright);
}

// So many pixels across share the tint of their light.
#define TINT_ACROSS 5

// The distance that stands for a free way to the sun.
#define SUN_OPEN 60000.0f

// The share of the sun's light that the ray of a pixel found: all of it, none, or what goes straight on through thin cloth.
float sun_seen(FRAME, uint at) { return float(F.sun_far[at]) >= SUN_OPEN ? 1.0f : cloth_here(F) == CLOTH_OPEN ? float(F.sun_left[at]) : 0.0f; }

// How far a ray to the sun gets from each pixel, or a negative number where none is sent.
KERNEL_HOLES(find_sun) {
    Pixel x = primary_pixel(F, pixel_index(F, px));
    float far_ = -1.0f, left = 0.0f;
    // Solid glass gives back no light of its own.
    if (x.t >= 0.0f && ((x.diffuse | x.f0) & 0xffffffu) != 0u && shows(F, sun_at(F, x.p))) {
        uint flags = pixel_flags(x), rng = random_seed(px, F.frame, 61u);
        float3 d = sun_from(F, px), ng = unpack_direction(x.ng);
        bool front = dot(d, ng) > 0.0f, faces = dot(d, unpack_direction(x.n)) > 0.0f, skin = (flags & MATERIAL_SKIN) != 0u, hair = (flags & MATERIAL_HAIR) != 0u;
        if ((flags & (PIXEL_IN_JOINT | MATERIAL_CLOTH)) == PIXEL_IN_JOINT) far_ = 0.01f;
        else if (hair || (flags & MATERIAL_PASSES) != 0u || (front && faces) || (skin && (front || faces))) {
            float3 from_ = offset_origin(x.p, front || skin ? ng : -ng);
            uint at = pixel_index(F, px);
            if ((F.through[at] & FIRST_LIFT) != 0u) {
                // Only the hit. look_before updates the last word of Seen.
                Hit h;
                h.instance = F.seen[at].instance & ~SEEN_WATER;
                h.primitive = F.seen[at].primitive;
                h.bary = F.seen[at].bary;
                from_ += hit_lift(F, F.instances[h.instance], h);
            }
            if (hair) from_ += d * hair_depth(unpack_color(x.f0).rgb, random(rng));
            far_ = trace_until(F, holes, from_, d, SUN_OPEN);
            if (far_ < SUN_OPEN && cloth_here(F) == CLOTH_OPEN) left = luminance(light_left_holes(F, holes, from_, d, SUN_OPEN));
        }
    }
    F.sun_far[pixel_index(F, px)] = half(far_);
    if (cloth_here(F) == CLOTH_OPEN) F.sun_left[pixel_index(F, px)] = half(left);
}

// Neighbors along a strand count more for a pixel with hair than those beside it, which are other strands.
struct Combed { float2 along; float narrow; };
Combed combed(FRAME, Pixel x) {
    Combed c;
    float3 strand = unpack_direction(x.n);
    c.along = float2(dot(F.camera_right, strand), -dot(F.camera_up, strand)) / F.size;
    c.along *= 1.0f / max(length(c.along), 1e-7f);
    // Where a pixel is wider than a wisp, there is no such order in its neighbors.
    c.narrow = clamp(1.2f * sq(0.004f / (x.t * F.pixel_angle)), 0.4f, 2.0f);
    return c;
}
float combed_weight(Combed c, float2 off) { return exp(-0.12f * sq(dot(off, c.along)) - c.narrow * sq(off.x * c.along.y - off.y * c.along.x)); }

// The share of the sun that a pixel gets, from its own ray and those of its neighbors on the same surface. The farther away the
// thing that casts a shadow is, the wider is the shadow's edge, and only pixels within that edge are averaged. `full` says that
// no shadow is near, and `rays` how many rays that is the mean of, or zero away from the edges of shadows.
float sun_around(FRAME, uint2 px, Pixel x, float own, OUT(bool) full, OUT(float) rays) {
    full = false;
    rays = 0.0f;
    if (own < 0.0f) return 0.0f;
    int2 size = int2(F.size);
    bool open = own >= SUN_OPEN, mixed = false, hair = (pixel_flags(x) & MATERIAL_HAIR) != 0u;
    float way = open ? 0.0f : own, blocked = open ? 0.0f : 1.0f, own_seen = sun_seen(F, pixel_index(F, px));
    for (int i = 0; i < 16; i++) {
        int k = i & 7, reach = i < 8 ? 1 : 3;
        int2 p = int2(px) + int2(k < 3 ? -1 : k < 5 ? 0 : 1, k == 0 || k == 3 || k == 5 ? -1 : k == 1 || k == 6 ? 0 : 1) * reach;
        if (any(p < int2(0)) || any(p >= size)) continue;
        float v = float(F.sun_far[pixel_index(F, uint2(p))]);
        if (v < 0.0f) continue;
        mixed = mixed || abs(sun_seen(F, pixel_index(F, uint2(p))) - own_seen) > 1e-3f;
        if (v < SUN_OPEN) { way += v; blocked += 1.0f; }
    }
    // Hair is finer than a pixel.
    full = open && !mixed && !hair;
    if (!mixed) return own_seen;
    // Edges of up to two pixels are sharper without it.
    float spread = min(2.0f * SUN_RADIUS * (way / blocked) / (x.t * F.pixel_angle) * 0.25f, 2.0f);
    // How deep a ray starts in hair is up to chance.
    if (hair) spread = 1.0f;
    if (spread < 0.6f) return own_seen;
    // One over the depth changes evenly over the picture of a plane.
    float3 ng = unpack_direction(x.ng);
    float depth = tex_read(F.depth, px).x, away = dot(float3(x.p) - F.camera_position, ng);
    float2 slope = float2(dot(F.camera_right, ng), -dot(F.camera_up, ng)) * 2.0f / F.size * F.near / (abs(away) < 1e-3f ? 1e-3f : away);
    Combed c = combed(F, x);
    float sum = 0.0f, weight = 0.0f, squares = 0.0f, all_sum = 0.0f, all = 0.0f, same = 0.0f;
    for (int y = -3; y <= 3; y++) {
        for (int k = -3; k <= 3; k++) {
            int2 p = int2(px) + int2(k, y);
            if (any(p < int2(0)) || any(p >= size)) continue;
            float v = float(F.sun_far[pixel_index(F, uint2(p))]);
            if (v < 0.0f) continue;
            float seen = sun_seen(F, pixel_index(F, uint2(p))), w = exp(-0.5f * float(k * k + y * y) / (spread * spread));
            // Strands beside each other can be in the light and in the shade.
            if (hair) w = combed_weight(c, float2(float(k), float(y)));
            all_sum += seen * w;
            all += w;
            if (hair ? (pixel_flags(primary_pixel(F, pixel_index(F, uint2(p)))) & MATERIAL_HAIR) == 0u
                     : abs(tex_read(F.depth, uint2(p)).x - depth - dot(slope, float2(float(k), float(y)))) > 0.02f * depth) continue;
            sum += seen * w;
            weight += w;
            squares += w * w;
            same += 1.0f;
        }
    }
    rays = weight * weight / max(squares, 1e-9f);
    // Leaves are no planes.
    return hair || same > 8.0f ? sum / weight : all_sum / all;
}

// So many frames count for the share of the sun at the edge of a shadow.
#define SUN_KEPT 16.0f

// The share of the sun averaged over time, for games: light that falls through leaves would boil otherwise. `around` is that of
// this frame out of so many `rays`. The past may stray from it by no more than chance does, so that shadows can move.
float sun_over_time(FRAME, uint2 px, Pixel x, float around, float rays) {
    if (rays < 1.0f || F.reset != 0u || F.relight != 0u || F.resized != 0u) return around;
    float2 at = pixel_before(F, px, tex_read(F.motion, px).xy) - 0.5f, base = floor(at + 0.001f), u = saturate(at - base);
    float3 n = unpack_direction(x.ng);
    float past = 0.0f, weight = 0.0f;
    for (int i = 0; i < 4; i++) {
        int2 q = int2(base) + int2(i & 1, i >> 1);
        if (!inside(F, q)) continue;
        float s = tex_read(F.glare_before, uint2(q)).a;
        PointData y = F.past_points[pixel_index(F, uint2(q))];
        if (s < 0.0f || y.t < 0.0f || abs(y.t - x.t) > 0.03f * x.t || dot(unpack_direction(y.ng), n) < 0.7f) continue;
        float w = ((i & 1) != 0 ? u.x : 1.0f - u.x) * ((i >> 1) != 0 ? u.y : 1.0f - u.y);
        past += s * w;
        weight += w;
    }
    if (weight < 0.05f) return around;
    float stray = 2.0f * sqrt(around * (1.0f - around) / rays) + 1.0f / rays;
    return mix(clamp(past / weight, around - stray, around + stray), around, 1.0f / SUN_KEPT);
}

// Compare normals only for neighbors close enough in depth.
float tint_weight(Tint y, float3 n) { return saturate(4.0f * dot(unpack_direction(y.n), n) - 3.0f); }

// The light of a pixel's paths without specks: no color of it is much brighter than in at least two of the pixels around, by
// the colors of their surfaces. A tighter limit would take light from places that lamps reach by few paths. The tint of light
// changes little along a surface, so it is that of the pixels around, which leaves the denoiser less to clean. What moves
// leaves it little time too, so there the light is the plain average of the pixels around.
float3 paths_without_specks(FRAME, uint2 px, Pixel x, float3 light) {
    float3 first = float3(0.0f), second = float3(0.0f), sum = float3(0.0f), n = unpack_direction(x.n);
    float3 color = pixel_diffuse(x) + unpack_color(x.f0).rgb + 0.02f;
    bool moving = (pixel_flags(x) & PIXEL_MOVED) != 0u;
    float bias = 0.2f * luminance(light / color);
    // Moving pixels use the second brightest neighbor but discard the
    // weighted tint. Only visit the inner square in that case.
    for (int i = 0; i < TINT_ACROSS * TINT_ACROSS; i++) {
        int2 off = int2(i % TINT_ACROSS, i / TINT_ACROSS) - TINT_ACROSS / 2, p = int2(px) + off;
        bool close = all(abs(off) <= 1);
        if ((moving && !close) || all(off == 0) || any(p < int2(0)) || any(p >= int2(F.size))) continue;
        Tint y = F.tints[pixel_index(F, uint2(p))];
        if (y.t < 0.0f) continue;
        float3 l = y.light;
        if (close) {
            second = max(second, min(first, l));
            first = max(first, l);
        }
        // The brightness limit above still includes neighbors at other depths.
        if (moving || abs(y.t - x.t) >= 0.02f * x.t) continue;
        float alike = tint_weight(y, n);
        // Each pixel counts by its tint more than by its strength, so that a speck does not color all others.
        sum += l * (alike / (luminance(l) + bias + 1e-9f));
    }
    light = min(light, 4.0f * second * color) / color;
    if (moving) {
        float most = 4.0f * luminance(second);
        float4 all_ = float4(light, 1.0f);
        for (int k = 0; k < TINT_ACROSS * TINT_ACROSS; k++) {
            int2 off = int2(k % TINT_ACROSS, k / TINT_ACROSS) - TINT_ACROSS / 2, p = int2(px) + off;
            if (all(off == 0) || any(p < int2(0)) || any(p >= int2(F.size))) continue;
            Tint y = F.tints[pixel_index(F, uint2(p))];
            if (abs(y.t - x.t) >= 0.02f * x.t) continue;
            float3 l = y.light;
            all_ += float4(l * min(1.0f, most / max(luminance(l), 1e-9f)), 1.0f) * tint_weight(y, n);
        }
        return all_.rgb / all_.a * color;
    }
    float bright = luminance(light);
    sum += light / (1.2f * bright + 1e-9f);
    return sum * (bright / max(luminance(sum), 1e-9f)) * color;
}

// What a pixel gives off, with lamps at no more than `LAMP_SHOWN`. The rest of their light is kept for the glow, averaged
// over time. `image` is what it mirrors, where that is apart from the rest.
float3 light_given_off(FRAME, uint2 px, float3 image, OUT(float3) glare) {
    float3 light = min(tex_read(F.base_both, px).rgb + image, float3(60000.0f)), more = float3(0.0f);
    float most = LAMP_SHOWN / max(F.state[0].exposure, 1e-9f), bright = max3(light);
    if (bright > most) {
        more = light * ((1.0f - most / bright) * min(LAMP_GLOWS / LAMP_SHOWN * most / bright, 1.0f) * (1.0f - overlay_at(F, px).a));
        light *= most / bright;
        tex_write(F.base_both, px, float4(light, 1.0f));
    }
    float2 motion = tex_read(F.motion, px).xy, was = (float2(px) + 0.5f) / F.size + motion;
    if (F.reset == 0u && F.relight == 0u && F.resized == 0u && all(was > 0.0f) && all(was < 1.0f)) {
        float3 past = tex_clamp(F.glare_before, was).rgb;
        float keep = 0.9f;
        if (bright <= most && max3(past) > 0.0f && length(motion * F.size) > 0.1f) {
            // A lamp that has moved on takes its light along.
            float around = 0.0f;
            for (int i = 0; i < 9; i++) around = max(around, max3(tex_read(F.base_both, uint2(clamp(int2(px) + int2(i % 3 - 1, i / 3 - 1), int2(0), int2(F.size) - 1))).rgb));
            if (around < 0.99f * most) keep = 0.3f;
        }
        more = mix(more, past, keep);
    }
    glare = more;
    return light;
}

// The light of a pixel's paths on hair. Strands are finer than pixels and mirror light from all sides, so a pixel's own paths are
// noise that the denoiser keeps. Other light than the sun's changes little from one strand to the next, so the pixels around
// share theirs. The brightest ones count no more than the fourth, or the last that has light.
float3 paths_on_hair(FRAME, uint2 px, Pixel x) {
    Combed c = combed(F, x);
    float4 light[25];
    float4 most = float4(0.0f);
    for (int i = 0; i < 25; i++) {
        light[i] = float4(0.0f);
        int2 off = int2(i % 5 - 2, i / 5 - 2), p = int2(px) + off;
        if (any(p < int2(0)) || any(p >= int2(F.size))) continue;
        uint j = pixel_index(F, uint2(p));
        if (((F.pixel_colors[j].diffuse >> 24) & MATERIAL_HAIR) == 0u) continue;
        float3 l;
        if (F.denoiser != DENOISER_OWN) l = F.tints[j].light;
        else l = max(unpack_signed_light(F.paths[j].color), float3(0.0f)) / (unpack_color(F.surfaces[j].diffuse).rgb + unpack_color(F.surfaces[j].f0).rgb + 0.02f);
        light[i] = float4(l, combed_weight(c, float2(off)));
        float bright = luminance(l);
        if (bright > most.x) most = float4(bright, most.xyz);
        else if (bright > most.y) most = float4(most.x, bright, most.yz);
        else if (bright > most.z) most = float4(most.xy, bright, most.z);
        else most.w = max(most.w, bright);
    }
    float4 sum = float4(0.0f);
    float cap = most.w > 0.0f ? most.w : most.z > 0.0f ? most.z : most.y > 0.0f ? most.y : most.x;
    for (int k = 0; k < 25; k++) sum += float4(light[k].rgb * min(1.0f, cap / max(luminance(light[k].rgb), 1e-9f)), 1.0f) * light[k].w;
    return sum.rgb / max(sum.w, 1e-6f) * (pixel_diffuse(x) + unpack_color(x.f0).rgb + 0.02f);
}

// So many frames count for the light of paths on what moves.
#define CALM_FRAMES 12.0f

// The light of a pixel's paths on something that moves, averaged over what its place had in the frames before. The denoiser
// keeps less of the past there than elsewhere, and turns noise into blur and ghosts. The average is without the color of the
// surface, so that patterns stay sharp. Its fourth number counts the frames, and is zero on what stands still.
float3 paths_on_mover(FRAME, uint2 px, Pixel x, float3 light) {
    float3 color = pixel_diffuse(x) + unpack_color(x.f0).rgb + 0.02f, n = unpack_direction(x.ng);
    float4 past = float4(0.0f);
    float weight = 0.0f;
    if (F.reset == 0u && F.relight == 0u && F.resized == 0u) {
        float2 at = float2(px) + tex_read(F.motion, px).xy * F.size, base = floor(at + 0.001f), u = saturate(at - base);
        for (int i = 0; i < 4; i++) {
            int2 q = int2(base) + int2(i & 1, i >> 1);
            if (any(q < int2(0)) || any(q >= int2(F.size))) continue;
            float4 l = tex_read(F.calm_before, uint2(q));
            PixelData y = F.surfaces_before[pixel_index(F, uint2(q))];
            if (l.a <= 0.0f || y.t < 0.0f || abs(y.t - x.t) > 0.02f * x.t || dot(unpack_direction(y.ng), n) < 0.7f) continue;
            float w = ((i & 1) != 0 ? u.x : 1.0f - u.x) * ((i >> 1) != 0 ? u.y : 1.0f - u.y);
            past += l * w;
            weight += w;
        }
    }
    light /= color;
    float frames = 1.0f;
    if (weight > 0.01f) {
        past /= weight;
        frames = min(past.a + 1.0f, CALM_FRAMES);
        light = mix(past.rgb, light, 1.0f / frames);
    }
    tex_write(F.calm_out, px, float4(min(finite_or_zero(light), float3(60000.0f)), frames));
    return light * color;
}

// At how many points a game looks where sunlight enters the skin of a pixel. With one of them the edges of shadows are so noisy that the
// denoiser makes a dark line of them.
#define SKIN_ENTRIES 4

// Puts the light of a pixel together: what it gives off, the sun, and the paths.
void shade_pixel(FRAME, HOLES, uint2 px, bool clean) {
    uint at = pixel_index(F, px);
    Pixel x = primary_pixel(F, at);
    float3 image = has_image(F, at) ? tex_read(F.gloss_soft, px).rgb * float3(F.pane_weights[at].weight) : float3(0.0f);
    float3 glare;
    float3 color = light_given_off(F, px, image, glare), paths = float3(0.0f), direct = float3(0.0f);
    if (F.steady_light == 0u) tex_write(F.glare_out, px, float4(glare, copies_byte(F, px)));
    // The share of the sun's light that arrives.
    float given = 0.0f, sunlit = -1.0f;
    float4 guide = float4(0.0f);
    float3 albedo = float3(0.0f);
    bool updated = false;
    if (clean) {
        guide = tex_read(F.normal, px);
        if (F.packed_guides != 0u) guide.w = tex_read(F.specular_distance, uint2(0u)).x;
    }
    if (x.t >= 0.0f) {
        uint rng = random_seed(px, F.frame, 62u);
        float3 v = normalize(F.camera_position - float3(x.p)), light;
        if (F.steady_light != 0u) light = steady_light(F, px, x, v);
        else {
            light = max(unpack_signed_light(F.paths[at].color), float3(0.0f));
            Pixel y = path_surface(F, at);
            if ((pixel_flags(y) & PIXEL_HELD) != 0u) light *= min(pixel_white(F, x, v) / float3(F.path_points[at].white), float3(WHITER_MOST));
            if ((pixel_flags(x) & MATERIAL_HAIR) != 0u) light = paths_on_hair(F, px, x);
            else if (F.denoiser != DENOISER_OWN) light = paths_without_specks(F, px, x, light);
            if (F.denoiser == DENOISER_METALFX && (pixel_flags(x) & PIXEL_MOVED) != 0u) light = paths_on_mover(F, px, x, light);
            else if (F.denoiser == DENOISER_METALFX) tex_write(F.calm_out, px, float4(0.0f));
        }
        paths = light;
        float3 whole = sun_at(F, x.p), sun = whole;
        if (min(whole.x, min(whole.y, whole.z)) > 0.0f) {
            Brdf m = plain_brdf(x, v);
            float3 d = sun_from(F, px);
            float pdf;
            float far_ = float(F.sun_far[at]);
            bool full;
            float rays, around = sun_around(F, px, x, far_, full, rays), seen = far_ < 0.0f ? 0.0f : sun_seen(F, at);
            if (F.steady_light != 0u) sunlit = around = sun_over_time(F, px, x, around, rays);
            if (around > 0.0f) {
                float3 from_ = unpack_direction(x.ng);
                if (dot(d, from_) <= 0.0f) from_ = -from_;
                sun *= sun_past_glass(F, x.p, from_, offset_origin(x.p, from_), d, 14);
            }
            if ((pixel_flags(x) & MATERIAL_SKIN) != 0u) {
                // The oil on skin and the skin under it get their light at different points. Where the light enters is up to
                // chance and differs by color, so only what it changes against light that enters here is weighted by that.
                Entrance e = F.entries[at];
                float3 film = seen > 0.0f ? brdf_eval_layer(m, v, d, true, pdf) * seen : float3(0.0f), here = seen > 0.0f ? brdf_eval_layer(m, v, d, false, pdf) * seen : float3(0.0f);
                float3 sum = unpack_light(e.weight) * (m.diffuse * skin_light(e.sun) - here);
                Surface s;
                s.p = x.p;
                s.lift = float3(0.0f);
                s.n = s.smooth_ = unpack_direction(x.ng);
                s.diffuse = unpack_color(x.diffuse).rgb;
                int count = F.steady_light != 0u ? SKIN_ENTRIES : 1;
                // If the whole profile fits in one pixel, the remaining
                // entries coincide. Trace that ray once and keep its weight.
                float pixel = x.t * F.pixel_angle;
                bool same = within_pixel(skin_width(F, s.diffuse), pixel);
                float3 change = float3(0.0f);
                for (int i = 1; i < count; i++) {
                    if (i == 1 || !same) {
                        Entry other = skin_entry(F, s, pixel, rng);
                        float2 incoming = skin_sun(F, holes, other.p, other.n, d);
                        change = other.weight * (m.diffuse * skin_light(incoming) - here);
                    }
                    sum += change;
                }
                light = max(light + (film + here + sum / float(count)) * sun, float3(0.0f));
                direct = light - paths;
                given = 1.0f;
            } else {
                direct = (pixel_is_cloth(x) ? brdf_eval(woven_brdf(x, v), v, d, pdf) : brdf_eval(m, v, d, pdf)) * sun;
                if (m.hair || F.steady_light != 0u) light += direct * around;
                else light += direct * seen;
                given = around;
            }
            if (F.denoiser != DENOISER_OWN) {
                // The denoiser keeps edges that its guides have. With the sun's light in them, thin shadows and highlights stay
                // sharp, and what is in the shade keeps its grain.
                float r = around * (m.hair ? hair_spread(m.nd, d) * PI : abs(dot(d, m.nd))), dark = shade_share(F, whole), share = mix(dark, 1.0f, r);
                float4 a = tex_read(F.diffuse, px), b = tex_read(F.specular, px);
                float3 through = unpack_color(F.through[at]).rgb;
                if ((pixel_flags(x) & MATERIAL_SKIN) != 0u) a.rgb *= share;
                else {
                    a.rgb = a.rgb * dark + saturate(direct * PI / whole) * through * (around * (1.0f - dark));
                    // Full sun has no noise, and as long as all other light is weak beside it, there is nothing to clean.
                    if (F.denoiser == DENOISER_METALFX && full && luminance(direct * through) > 4.0f * luminance(paths * through + color)) tex_write(F.settled_out, px, float4(1.0f));
                }
                // What a mirror shows is about as bright as the shade, whether the sun is on it or not.
                float mirror = max(smoothstep(0.45f, 0.2f, pixel_roughness(x)), smoothstep(0.3f, 1.0f, dark)), least = dark * saturate(max3(b.rgb) * 4.0f - 0.3f);
                b.rgb *= mix(mix(least, 1.0f, r), dark, mirror);
                tex_write(F.diffuse_out, px, float4(a.rgb, share));
                tex_write(F.specular_out, px, b);
                if (clean) {
                    albedo = guide_half(a.rgb, guide.w) + guide_half(b.rgb, guide.w);
                    updated = true;
                }
            }
        }
        color += light * unpack_color(F.through[at]).rgb;
    } else if (F.denoiser == DENOISER_METALFX) tex_write(F.calm_out, px, float4(0.0f));
    // Keep sun history in the fourth half of the same pixel as glare.
    if (F.steady_light != 0u) tex_write(F.glare_out, px, float4(glare, sunlit));
    color = min(finite_or_zero(color), float3(60000.0f));
    if (F.steady_light != 0u && F.denoiser != DENOISER_METALFX) {
        if (F.denoiser == DENOISER_DLSS && luminance(image) > 0.5f * luminance(color)) tex_write(F.motion_lit_out, px, float4(tex_read(F.shine_motion, px).xy, 0.0f, 0.0f));
        // What enlarges the picture gets it with the fog in front.
        float4 fog = overlay_at(F, px);
        color = color * (1.0f - fog.a) + fog.rgb;
    } else if (F.denoiser == DENOISER_OWN) {
        float3 through = unpack_color(F.through[at]).rgb;
        tex_write(F.light_new_out, px, float4(finite_or_zero(paths * through / light_color(F, px)), given));
        tex_write(F.sun_new_out, px, float4(finite_or_zero(max(direct, float3(0.0f)) * through), 1.0f));
    }
    if (clean) {
        // merge_paths has consumed all the candidates in this buffer.
        if (!updated) albedo = tex_read(F.diffuse, px).rgb + tex_read(F.specular, px).rgb;
        put_light(F, F.size, px, guide_half(color, guide.w));
        put_cleaned(F, F.size, px, 1u, saturate(albedo));
        put_cleaned(F, F.size, px, 2u, guide.xyz);
    } else tex_write(F.color_out, px, float4(color, 1.0f));
}

KERNEL_HOLES(shade) { shade_pixel(F, holes, px, false); }
KERNEL_HOLES(shade_clean) { shade_pixel(F, holes, px, true); }
