// What surfaces give back of the light, as the picture shows it.
float3 light_color(FRAME, uint2 px) { return max(tex_read(F.diffuse, px).rgb + tex_read(F.specular, px).rgb, float3(0.01f)); }

// How bright the shade is in the denoiser's guides, beside the sun.
#define SHADE_GUIDE 0.25f

// Puts the light of a pixel together: what it gives off, the sun, and the paths.
KERNEL(shade) {
    uint at = pixel_index(F, px);
    Pixel x = F.pixels[at];
    float3 color = tex_read(F.base, px).rgb, paths = float3(0.0f), sun = float3(0.0f);
    float seen = 0.0f;
    if (x.t >= 0.0f) {
        uint rng = random_seed(px, F.frame, 61u);
        float3 v = normalize(F.camera_position - float3(x.p)), light = max(unpack_signed_light(F.paths[at].color), float3(0.0f)), ng = unpack_direction(x.ng);
        Pixel y = F.surfaces[at];
        if ((pixel_flags(y) & PIXEL_HELD) != 0u) light *= min(pixel_white(x, v) / pixel_white(y, normalize(F.camera_position - float3(y.p))), float3(2.0f));
        paths = light;
        if (F.sun_illuminance.x > 0.0f) {
            Brdf m = pixel_brdf(x, v);
            float3 d = sun_sample(F, random2(rng));
            float pdf;
            float3 f = brdf_eval(m, v, d, pdf);
            bool front = dot(d, ng) > 0.0f;
            float3 before = light;
            if ((pixel_flags(x) & MATERIAL_SKIN) != 0u) {
                // The two layers of skin get their light at different points.
                float3 at_ = F.entries[at], sum = float3(0.0f);
                float3 under = brdf_eval_layer(m, v, d, false, pdf), film = brdf_eval_layer(m, v, d, true, pdf);
                if (front && trace_visible(F, offset_origin(at_, ng), d, 1e6f, rng)) sum += under;
                else if (dot(d, ng) < 0.3f) sum += m.diffuse * skin_glow(F, at_, ng, d, rng);
                if (max3(film) > 1e-4f && trace_visible(F, offset_origin(x.p, ng), d, 1e6f, rng)) sum += film;
                light += sum * float3(F.state[0].sun);
            } else if ((front || m.back > 0.0f) && max3(f) > 0.0f && trace_visible(F, offset_origin(x.p, front ? ng : -ng), d, 1e6f, rng)) light += f * float3(F.state[0].sun);
            // All that the sun could give, and whether it does.
            seen = luminance(light - before) > 0.0f ? 1.0f : 0.0f;
            sun = seen > 0.0f ? light - before : front ? f * float3(F.state[0].sun) : float3(0.0f);
            if (F.own_denoiser == 0u) {
                // The denoiser keeps edges that its guides have. With the sun's visibility in them, thin shadows stay sharp, and
                // what is in the shade keeps its grain.
                float r = max3(f) > 0.0f ? saturate(luminance(light - before) / max(luminance(f * float3(F.state[0].sun)), 1e-9f) * abs(dot(d, m.nd))) : 0.0f;
                float4 a = tex_read(F.diffuse, px), b = tex_read(F.specular, px);
                float least = max(smoothstep(0.45f, 0.2f, pixel_roughness(x)), SHADE_GUIDE * saturate(max3(b.rgb) * 4.0f - 0.3f));
                tex_write(F.diffuse_out, px, float4(a.rgb * mix(SHADE_GUIDE, 1.0f, r), a.a));
                tex_write(F.specular_out, px, float4(b.rgb * mix(least, 1.0f, r), b.a));
            }
        }
        color += light * unpack_color(F.through[at]).rgb;
    }
    if (F.own_denoiser != 0u) {
        float3 through = unpack_color(F.through[at]).rgb;
        tex_write(F.light_new_out, px, float4(finite_or_zero(paths * through / light_color(F, px)), seen));
        tex_write(F.sun_new_out, px, float4(finite_or_zero(sun * through), 1.0f));
    }
    tex_write(F.color_out, px, float4(min(finite_or_zero(color), float3(60000.0f)), 1.0f));
}
