// What surfaces give back of the light, as the picture shows it.
float3 light_color(FRAME, uint2 px) { return max(tex_read(F.diffuse, px).rgb + tex_read(F.specular, px).rgb, float3(0.01f)); }

// About how much light there is in the shade, over that in the sun.
float shade_share(FRAME, float3 sun) {
    // The sky, what the street sends back, and what is too dim for the picture to show.
    float bright = luminance(sun), rest = PI * luminance(float3(F.state[0].above)) + 0.15f * bright + 0.3f / max(F.state[0].exposure, 1e-9f);
    return rest / (rest + bright);
}

// The light of lamps that a smooth surface mirrors. A single ray in the direction of its mirror image meets small lamps only
// by chance, so this one aims at them.
float3 lamps_in_mirror(FRAME, Pixel x, float3 v, INOUT(uint) rng) {
    Brdf m = whole_brdf(x, v);
    m.specular_chance = 1.0f;
    float3 light = float3(0.0f), lamp = float3(0.0f), ng = unpack_direction(x.ng);
    float sum = 0.0f, tries = float(light_tries(F));
    uint cell = lamp_cell(F, x.p, float3(random2(rng), random(rng))), slot = NO_HIT;
    for (float i = 0.0f; i < tries; i++) {
        float pdf;
        LampPick k = pick_lamp(F, cell, (i + random(rng)) / tries, random(rng));
        Light l = F.lights[k.light];
        LightSample s = light_from(F, l, light_point(l, random2(rng)) - float3(x.p), k.chance);
        if (s.pdf <= 0.0f || dot(s.dir, ng) <= 0.0f) continue;
        float3 f = brdf_eval_layer(m, v, s.dir, true, pdf);
        // The ray that meets lamps by chance is weighed against the chance that a lamp has everywhere.
        float a = tries * s.pdf * (k.common / k.chance);
        float3 e = f * s.radiance * (a / ((a + pdf) * tries * s.pdf));
        float w = luminance(e) * k.seen;
        if (!(w > 0.0f)) continue;
        sum += w;
        if (random(rng) * sum < w) { light = e / w; lamp = float3(x.p) + s.dir * s.distance; slot = k.slot; }
    }
    float keep = worth_a_ray(F, sum);
    if (sum <= 0.0f || random(rng) > keep) return float3(0.0f);
    bool arrives = lamp_shows(F, x.p, ng, lamp);
    note_lamp(F, cell, slot, arrives);
    if (!arrives) return float3(0.0f);
    return tame(F, light * (sum / keep));
}

// Puts the light of a pixel together: what it gives off, the sun, and the paths.
KERNEL(shade) {
    uint at = pixel_index(F, px);
    Pixel x = F.pixels[at];
    float3 color = tex_read(F.base, px).rgb, paths = float3(0.0f), direct = float3(0.0f);
    // The share of the sun's light that arrives.
    float given = 0.0f;
    if (x.t >= 0.0f) {
        uint rng = random_seed(px, F.frame, 61u);
        float3 v = normalize(F.camera_position - float3(x.p)), light = max(unpack_signed_light(F.paths[at].color), float3(0.0f)), ng = unpack_direction(x.ng);
        Pixel y = F.surfaces[at];
        if ((pixel_flags(y) & PIXEL_HELD) != 0u) light *= min(pixel_white(F, x, v) / pixel_white(F, y, normalize(F.camera_position - float3(y.p))), float3(WHITER_MOST));
        if (is_mirror(F, x) && F.light_count > 0u) light += lamps_in_mirror(F, x, v, rng);
        paths = light;
        float3 sun = sun_at(F, x.p);
        if (shows(F, sun)) {
            Brdf m = whole_brdf(x, v);
            float3 d = sun_sample(F, random2(rng));
            float pdf;
            float3 f = brdf_eval(m, v, d, pdf);
            bool front = dot(d, ng) > 0.0f;
            if ((front || m.back > 0.0f) && max3(f) > 0.0f) sun *= sun_past_glass(F, x.p, front ? ng : -ng, offset_origin(x.p, front ? ng : -ng), d, rng);
            float3 before = light;
            if ((pixel_flags(x) & MATERIAL_SKIN) != 0u) {
                // The oil on skin and the skin under it get their light at different points. Where the light enters is up to
                // chance and differs by color, so only what it changes against light that enters here is weighted by that.
                Entrance e = F.entries[at];
                float3 en = unpack_direction(e.n), here = float3(0.0f), there = float3(0.0f), film = brdf_eval_layer(m, v, d, true, pdf);
                if ((front || max3(film) > 1e-4f) && trace_visible(F, offset_origin(x.p, ng), d, 1e6f, rng)) here = brdf_eval_layer(m, v, d, false, pdf);
                else film = float3(0.0f);
                if (dot(d, en) > 0.0f && trace_visible(F, offset_origin(e.p, en), d, 1e6f, rng)) there = m.diffuse * (dot(d, en) * INV_PI);
                else if (dot(d, en) < 0.3f) there = m.diffuse * skin_glow(F, e.p, en, d, rng);
                light = max(light + (film + here + unpack_light(e.weight) * (there - here)) * sun, float3(0.0f));
            } else if ((front || m.back > 0.0f) && max3(f) > 0.0f && trace_visible(F, offset_origin(x.p, front ? ng : -ng) + d * (m.hair ? hair_depth(m.f0, random(rng)) : 0.0f), d, 1e6f, rng)) light += f * sun;
            // In the soft edge of a shadow a ray meets the sun by chance. There its average over the last frames is used.
            float seen = max3(f) > 0.0f ? saturate(luminance(light - before) / max(luminance(f * sun), 1e-9f)) : 0.0f;
            uint from = F.past[at] & PAST_PIXEL;
            float calm = from == PAST_PIXEL ? seen : mix(F.sunlit_before[from], seen, 0.15f), soft = saturate(min(calm, 1.0f - calm) * 5.0f);
            // How deep a ray starts in hair is up to chance everywhere.
            if (m.hair) soft = 1.0f;
            F.sunlit[at] = calm;
            seen = mix(seen, calm, soft);
            bool skin = (pixel_flags(x) & MATERIAL_SKIN) != 0u;
            direct = skin ? light - before : f * sun;
            given = skin ? 1.0f : seen;
            light = before + direct * given;
            if (F.own_denoiser == 0u) {
                // The denoiser keeps edges that its guides have. With the sun's visibility in them, thin shadows stay sharp, and
                // what is in the shade keeps its grain.
                float r = seen * abs(dot(d, m.nd)), gloss = r;
                if (m.hair) {
                    r = seen * hair_spread(m.nd, d) * PI;
                    gloss = min(seen * luminance(brdf_eval_layer(m, v, d, true, pdf) / hair_f0(m.f0)) * PI, 4.0f);
                }
                float dark = shade_share(F, sun);
                float4 a = tex_read(F.diffuse, px), b = tex_read(F.specular, px);
                // What a mirror shows is about as bright as the shade, whether the sun is on it or not.
                float mirror = max(smoothstep(0.45f, 0.2f, pixel_roughness(x)), smoothstep(0.3f, 1.0f, dark)), least = dark * saturate(max3(b.rgb) * 4.0f - 0.3f);
                // The fourth number lets the white balance take that back.
                float share = mix(dark, 1.0f, r);
                tex_write(F.diffuse_out, px, float4(a.rgb * share, share));
                tex_write(F.specular_out, px, float4(b.rgb * mix(mix(least, 1.0f, gloss), dark, mirror), b.a));
            }
        }
        color += light * unpack_color(F.through[at]).rgb;
    }
    if (F.own_denoiser != 0u) {
        float3 through = unpack_color(F.through[at]).rgb;
        tex_write(F.light_new_out, px, float4(finite_or_zero(paths * through / light_color(F, px)), given));
        tex_write(F.sun_new_out, px, float4(finite_or_zero(direct * through), 1.0f));
    }
    tex_write(F.color_out, px, float4(min(finite_or_zero(color), float3(60000.0f)), 1.0f));
}
