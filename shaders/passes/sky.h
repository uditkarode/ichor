KERNEL(sky_transmittance) {
    float radius, mu;
    transmittance_place((float2(px) + 0.5f) / float2(256.0f, 64.0f), radius, mu);
    float3 p = float3(0.0f, radius, 0.0f), d = float3(sqrt(max(0.0f, 1.0f - mu * mu)), mu, 0.0f);
    float dt = sphere_exit(p, d, TOP_RADIUS) / 40.0f;
    float3 depth = float3(0.0f);
    for (int i = 0; i < 40; i++) depth += air_at(length(p + d * (float(i) + 0.5f) * dt) - GROUND_RADIUS, F.haze).extinction * dt;
    tex_write(F.sky_transmittance_out, px, float4(exp(-depth), 1.0f));
}

// Light that scattered more than once, as an endless series over directions from one point.
KERNEL(sky_multiple) {
    // The outer texels stand for the ends of the range, as `multiple_scattering` reads them.
    float2 uv = float2(px) / 31.0f;
    float mu = uv.x * 2.0f - 1.0f;
    float3 sun = float3(sqrt(max(0.0f, 1.0f - mu * mu)), mu, 0.0f), p = float3(0.0f, GROUND_RADIUS + 0.01f + uv.y * (TOP_RADIUS - GROUND_RADIUS - 0.02f), 0.0f);
    float3 light = float3(0.0f), again = float3(0.0f);
    for (int k = 0; k < 64; k++) {
        float z = 1.0f - (float(k) + 0.5f) / 32.0f, r = sqrt(max(0.0f, 1.0f - z * z)), phi = float(k) * 2.39996323f;
        float3 d = float3(r * cos(phi), z, r * sin(phi)), through = float3(1.0f);
        float ground = sphere_exit(p, d, GROUND_RADIUS);
        bool down = ground > 0.0f;
        float t_max = down ? ground : sphere_exit(p, d, TOP_RADIUS), dt = t_max / 20.0f;
        for (int i = 0; i < 20; i++) {
            float3 q = p + d * (float(i) + 0.3f) * dt;
            Air a = air_at(length(q) - GROUND_RADIUS, F.haze);
            float3 s = a.rayleigh + float3(a.mie), step_through = exp(-a.extinction * dt), k2 = (float3(1.0f) - step_through) / max(a.extinction, float3(1e-7f));
            again += through * s * k2;
            light += through * s * k2 * sun_transmittance(F, q, sun) / (4.0f * PI);
            through *= step_through;
        }
        if (down) {
            float3 q = normalize(p + d * t_max);
            light += through * sun_transmittance(F, q * (GROUND_RADIUS + 0.001f), sun) * saturate(dot(q, sun)) * 0.3f * INV_PI;
        }
    }
    light /= 64.0f;
    again /= 64.0f;
    tex_write(F.sky_multiple_out, px, float4(light / (float3(1.0f) - again), 1.0f));
}

KERNEL(sky_map) {
    float3 d = sky_direction((float2(px) + 0.5f) / tex_size(F.sky));
    float3 p = float3(0.0f, GROUND_RADIUS + 0.05f, 0.0f);
    float ground = sphere_exit(p, d, GROUND_RADIUS);
    bool down = ground > 0.0f && d.y < 0.0f;
    bool moon = any(F.moon_illuminance != 0.0f);
    Scattered air = scatter_air(F, p, d, F.day_direction, F.moon_direction, moon, down ? ground : sphere_exit(p, d, TOP_RADIUS), 32);
    float3 c = air.first * F.day_illuminance;
    if (down) c += air.through * sun_transmittance(F, p, F.day_direction) * F.day_illuminance * (saturate(F.day_direction.y) * 0.2f * INV_PI);
    if (moon) {
        c += air.second * F.moon_illuminance;
        if (down) c += air.through * sun_transmittance(F, p, F.moon_direction) * F.moon_illuminance * (saturate(F.moon_direction.y) * 0.2f * INV_PI);
    }
    float3 night = float3(0.35f, 0.55f, 1.0f) * mix(1.0f, 0.4f, saturate(d.y)) * F.night;
    // The air above a city glows with its lamps, most of all near the roofs.
    night += F.emission * (F.lanterns * 1.2e-5f * (1.0f + 5.0f * exp(-6.0f * saturate(d.y))));
    tex_write(F.sky_out, px, float4(min((c + (down ? 0.3f : 1.0f) * night) * SKY_SCALE, float3(60000.0f)), 1.0f));
}

// Values that all pixels share: the sun as it arrives at the ground, the values that the clouds use, and empty lists.
KERNEL_LINE(prepare) {
    F.changes[0].calm = F.relight != 0u || F.changes[0].moving + F.changes[0].arrived > 0u ? 0u : F.changes[0].calm + 1u;
    F.changes[0].count = F.changes[0].recent = F.changes[0].moving = F.changes[0].arrived = F.changes[0].apart = F.changes[0].apart_now = F.changes[0].apart_before = F.changes[0].cloth_moves = F.changes[0].shaded = 0u;
    if (F.relight != 0u) for (uint i = 0u; i < APART_MOST; i++) F.changes[0].apart_of[i] = 0u;
    F.lists[LIST_EXPLORE].count = F.lists[LIST_PANES].count = F.lists[LIST_PATHS].count = F.lists[LIST_LOOK].count = F.lists[LIST_GLASS].count = F.lists[LIST_REST].count = F.lists[LIST_SHARE].count = 0u;
    // The sun and the light above and below the clouds can stay
    // in the frame state until their inputs change.
    if (push.a == 0u) {
        float3 p = float3(0.0f, GROUND_RADIUS + 0.05f, 0.0f);
        F.state[0].sun = packed_float3(sun_transmittance(F, p, F.sun_direction) * F.sun_illuminance);
        // Single clouds take in light from the whole sky, and a closed cover takes it in like a level surface.
        float3 up = float3(0.0f);
        float level = smoothstep(0.65f, 1.0f, F.clouds);
        for (int i = 0; i < 32; i++) {
            float z = (float(i) + 0.5f) / 32.0f, r = sqrt(1.0f - z * z), phi = float(i) * 2.39996323f;
            up += clear_sky(F, float3(r * cos(phi), z, r * sin(phi))) * (mix(1.0f, 2.0f * z, level) / 32.0f);
        }
        F.state[0].above = packed_float3(up);
        // The ground gives back a fifth of its light. At night it glows with the lamps of the city.
        float3 lit = float3(F.state[0].sun) * (max(F.sun_direction.y, 0.0f) * (1.0f - 0.85f * F.clouds)) + PI * up;
        F.state[0].below = packed_float3(lit * (0.2f * INV_PI) + F.emission * 8e-5f);
    }
    float sunny = 0.0f;
    for (int i = 0; i < 5; i++) sunny += 0.2f * cloud_shadow(F, F.camera_position + float3(i == 1 ? 25.0f : i == 2 ? -25.0f : 0.0f, 0.0f, i == 3 ? 25.0f : i == 4 ? -25.0f : 0.0f));
    float change = F.delta_time > 0.0f && F.relight == 0u && F.reset == 0u ? abs(sunny - F.state[0].sunny) / F.delta_time : 0.0f;
    F.state[0].fading = max(change, F.state[0].fading * exp(-F.delta_time));
    F.state[0].sunny = sunny;
    // MetalFX brings light onto a curve like that of a picture before it averages, which would take away from small bright
    // things. With a lower exposure all but the brightest is on the straight part of the curve.
    tex_write(F.exposure_out, uint2(0u, 0u), float4(min(F.state[0].exposure * 0.125f, 60000.0f)));
}
