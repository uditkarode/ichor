// Puts the light of a pixel together: what it gives off, the sun, and the paths.
KERNEL(shade) {
    uint at = pixel_index(F, px);
    Pixel x = F.pixels[at];
    float3 color = tex_read(F.base, px).rgb;
    if (x.t >= 0.0f) {
        uint rng = random_seed(px, F.frame, 61u);
        float3 v = normalize(F.camera_position - float3(x.p)), light = max(float3(F.paths[at].color), float3(0.0f)), ng = unpack_direction(x.ng);
        if (F.sun_illuminance.x > 0.0f) {
            Brdf m = pixel_brdf(x, v);
            float3 d = sun_sample(F, random2(rng));
            float pdf;
            float3 f = brdf_eval(m, v, d, pdf);
            bool front = dot(d, ng) > 0.0f;
            if ((pixel_flags(x) & MATERIAL_SKIN) != 0u) {
                // The two layers of skin get their light at different points.
                float3 at_ = F.entries[at], sum = float3(0.0f);
                float3 under = brdf_eval_layer(m, v, d, false, pdf), film = brdf_eval_layer(m, v, d, true, pdf);
                if (front && trace_visible(F, offset_origin(at_, ng), d, 1e6f, rng)) sum += under;
                else if (dot(d, ng) < 0.3f) sum += m.diffuse * skin_glow(F, at_, ng, d, rng);
                if (max3(film) > 1e-4f && trace_visible(F, offset_origin(x.p, ng), d, 1e6f, rng)) sum += film;
                light += sum * float3(F.state[0].sun);
            } else if ((front || m.back > 0.0f) && max3(f) > 0.0f && trace_visible(F, offset_origin(x.p, front ? ng : -ng), d, 1e6f, rng)) light += f * float3(F.state[0].sun);
        }
        color += light * unpack_color(F.through[at]).rgb;
    }
    tex_write(F.color_out, px, float4(min(finite_or_zero(color), float3(60000.0f)), 1.0f));
}
