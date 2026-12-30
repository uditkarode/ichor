// Clouds, and what shines beyond the air: the sun, the moon and the stars.
//
// The clouds follow Schneider and Vos 2015, "The Real-time Volumetric Cloudscapes of Horizon Zero Dawn", and Hillaire 2016,
// "Physically Based Sky, Atmosphere and Cloud Rendering in Frostbite". Here lengths are kilometers too, but the origin is
// the ground below the camera.

#define CLOUD_BASE 1.2f
#define CLOUD_TOP 3.6f
#define CIRRUS_HEIGHT 8.5f
// The ground that each pattern covers before it repeats.
#define WEATHER_TILE 48.0f
#define SHAPE_TILE 6.0f
#define DETAIL_TILE 0.8f
#define CLOUD_MAP_SIDE 2048u
#define CLOUD_SHADOW_SIDE 256.0f
#define CLOUD_SHADOW_WIDTH 4.096f

float height_above(float3 p) { return p.y + dot(p.xz, p.xz) / (2.0f * GROUND_RADIUS); }
// How far a ray from the ground goes until it is `height` above it.
float reach_height(float3 d, float height) {
    float bend = max(1.0f - d.y * d.y, 0.0f) / GROUND_RADIUS;
    return 2.0f * height / (d.y + sqrt(d.y * d.y + 2.0f * height * bend));
}
float3 above_ground(float3 p) { return p + float3(0.0f, GROUND_RADIUS, 0.0f); }

// The tallest column has both weather channels at one. In sparse
// skies even that column does not reach full cover. Allow for rounding
// in the two interpolations of the top.
float cloud_ceiling(float layer, float clouds) {
    float cover = saturate(clouds * 1.2f / 0.55f);
    return mix(CLOUD_BASE + mix(0.35f, 2.1f, cover), 0.9f + 1.4f, layer) + 1e-4f;
}

// Start looking a meter before the base to allow for rounding near the horizon.
float cloud_start(float3 d, float layer) {
    return reach_height(d, mix(CLOUD_BASE, 0.9f, layer)) - 0.001f;
}

// What clouds take from light in a kilometer. `at` is the place in the pattern, which the wind carries along.
float cloud_extinction(FRAME, float2 at, float height, bool fine) {
    float layer = smoothstep(0.65f, 1.0f, F.clouds), base = mix(CLOUD_BASE, 0.9f, layer);
    if (height <= base || height >= cloud_ceiling(layer, F.clouds)) return 0.0f;
    float2 weather = tex_repeat(F.weather, at / WEATHER_TILE, 0.0f).xy;
    float cover = saturate((weather.x - 1.0f + F.clouds * 1.2f) / 0.55f);
    if (cover <= 0.0f) return 0.0f;
    // Small clouds stay low. Closed cover is an even sheet.
    float top = mix(base + mix(0.35f, 2.1f, cover * mix(0.4f, 1.0f, weather.y)), base + mix(0.8f, 1.4f, weather.y), layer);
    float u = (height - base) / (top - base);
    if (u >= 1.0f) return 0.0f;
    float full = mix(cover, 1.0f, layer) * smoothstep(0.0f, 0.1f, u) * (1.0f - smoothstep(0.4f, 1.0f, u) * mix(0.85f, 0.4f, layer));
    float3 p = float3(at.x, height, at.y);
    float d = saturate((volume_repeat(F.cloud_shape, p / SHAPE_TILE).x - 1.0f + full * mix(0.85f, 1.25f, layer)) / 0.5f);
    if (d <= 0.0f) return 0.0f;
    if (fine) {
        float n = volume_repeat(F.cloud_detail, p / DETAIL_TILE).x;
        // Wisps at the base, billows higher up.
        n = mix(1.0f - n, n, saturate(u * 4.0f)) * 0.6f * (1.0f - 0.6f * d);
        d = saturate((d - n) / (1.0f - n));
    }
    return 60.0f * d * mix(0.45f, 1.0f, saturate(u * 1.5f));
}
float cirrus_depth(FRAME, float2 at) {
    float amount = smoothstep(0.02f, 0.25f, F.clouds);
    return 0.5f * amount * tex_repeat(F.weather, (at * 0.8f + 11.0f) / WEATHER_TILE, 0.0f).z;
}

// The optical depth of the cloud between a point and the sun.
float cloud_depth(FRAME, float2 at, float height, float3 sun) {
    float depth = 0.0f, t = 0.0f, dt = 0.035f;
    for (int i = 0; i < 6; i++) {
        float mid = t + dt * 0.5f;
        depth += cloud_extinction(F, at + sun.xz * mid, height + sun.y * mid, i < 2) * dt;
        t += dt;
        dt *= 1.8f;
    }
    return depth;
}

float phase_hg(float c, float g) { return (1.0f - g * g) / (4.0f * PI * pow(max(1.0f + g * g - 2.0f * g * c, 1e-4f), 1.5f)); }
// Drops scatter forward, and a little backward.
float phase_cloud(float c) { return mix(phase_hg(c, 0.8f), phase_hg(c, -0.25f), 0.25f); }
// The share of light that makes it through a thick cloud by scattering again and again, in the two stream approximation,
// after Coakley and Chylek 1975. Drops scatter with a mean cosine of 0.85.
float diffused(float depth) { return 1.0f / (1.0f + 0.75f * 0.15f * depth); }

// The share of the sun's light that a cover takes in. Single clouds catch it with their sides. A closed layer takes in
// less from a low sun, as in the Eddington approximation for a slab, after Shettle and Weinman 1970.
float cloud_intake(FRAME) {
    float y = saturate(F.cloud_sun_direction.y);
    return mix(1.0f, y * (2.0f + 3.0f * y) / 5.0f, smoothstep(0.65f, 1.0f, F.clouds));
}

// Light that scattered at one place in a cloud, over its extinction. `u` goes from the bottom to the top.
float3 cloud_glow(FRAME, float3 beam, float phase, float depth, float extinction, float u) {
    // Deep inside, light that scattered many times adds up to a few times the beam. Thin wisps hold less of it.
    float held = mix(0.8f, 2.8f, 1.0f - exp(-extinction * 0.06f));
    float3 light = beam * (phase * exp(-depth) + held * INV_PI * 0.25f * diffused(depth) * cloud_intake(F));
    return light + float3(F.state[0].above) * mix(0.35f, 0.75f, u) + float3(F.state[0].below) * (mix(0.65f, 0.2f, u) * mix(1.0f, 0.55f, saturate(extinction / 40.0f)));
}

// What the sun and the moon make of the air on the first `t` kilometers of a ray, under so much cloud.
float3 air_before_clouds(FRAME, float3 d, float t, OUT(float3) passes) {
    // After sunset the clouds have the moon's light, while the air still has that of both.
    bool both = dot(F.cloud_sun_direction, F.day_direction) < 0.9999f;
    float3 from = above_ground(float3(0.0f, 0.05f, 0.0f));
    Scattered air = scatter_air(F, from, d, F.cloud_sun_direction, F.day_direction, both, t, 6);
    passes = air.through;
    float3 light = air.first * F.cloud_sun_illuminance + air.second * F.day_illuminance;
    // The air under a closed cover lies in its shadow.
    return light * mix(1.0f, 0.3f * cloud_intake(F), smoothstep(0.5f, 1.0f, F.clouds));
}

// The light of the clouds in a direction with the air before them, and in `a` the share of the sky behind that is left.
float4 cloud_view(FRAME, float3 d, float2 shift, float jitter) {
    float3 sun = F.cloud_sun_direction, light = float3(0.0f), color = float3(0.0f), passes;
    float phase = phase_cloud(dot(d, sun)), through = 1.0f, near_ = reach_height(d, 0.9f), far_ = reach_height(d, CLOUD_TOP);
    {
        far_ = min(far_, near_ + 40.0f);
        // Keep the same step lengths and lighting even when the sheet is low.
        float layer = smoothstep(0.65f, 1.0f, F.clouds);
        float ceiling = cloud_ceiling(layer, F.clouds);
        // Wide steps look for a cloud, and narrow ones go through it.
        float wide = (far_ - near_) / 64.0f, narrow = max(wide * 0.3f, 0.016f), dt = wide, t = near_ + jitter * narrow;
        float sum = 0.0f;
        int empty = 0;
        float3 low = sun_transmittance(F, above_ground(d * near_), sun) * F.cloud_sun_illuminance;
        float3 high = sun_transmittance(F, above_ground(d * far_), sun) * F.cloud_sun_illuminance;
        // Leave the jitter and the later positions alone. Below the
        // base the search always takes wide steps.
        float bottom = cloud_start(d, layer);
        int start = 0;
        while (t < bottom && start < 64) { start++; t += wide; }
        for (int i = start; i < 160 && through > 0.01f && t < far_; i++, t += dt) {
            float3 p = d * t;
            float h = height_above(p);
            if (h >= ceiling) break;
            float s = cloud_extinction(F, p.xz + shift, h, dt == narrow && narrow < 0.4f);
            if (s < 0.05f) {
                if (dt == narrow && ++empty > 5) dt = wide;
                continue;
            }
            if (dt == wide) {
                dt = narrow;
                empty = 0;
                t -= wide;
                continue;
            }
            empty = 0;
            float u = saturate((h - CLOUD_BASE) / 1.5f), left = exp(-s * dt);
            float3 beam = mix(low, high, saturate((t - near_) / (far_ - near_)));
            float gone = through * (1.0f - left);
            color += gone * cloud_glow(F, beam, phase, cloud_depth(F, p.xz + shift, h, sun), s, u);
            sum += gone * t;
            through *= left;
        }
        if (through <= 0.01f) through = 0.0f;
        if (through < 0.999f) {
            float3 air = air_before_clouds(F, d, sum / (1.0f - through), passes);
            light += color * passes + air * (1.0f - through);
        }
    }
    float t = reach_height(d, CIRRUS_HEIGHT);
    if (through > 0.0f) {
        float depth = cirrus_depth(F, d.xz * t + shift) / max(d.y, 0.12f), gone = 1.0f - exp(-depth);
        if (gone > 1e-3f) {
            float3 beam = sun_transmittance(F, above_ground(d * t), sun) * F.cloud_sun_illuminance;
            float3 air = air_before_clouds(F, d, t, passes);
            light += through * gone * (cloud_glow(F, beam, phase, depth, 1.0f, 1.0f) * passes + air);
            through *= 1.0f - gone;
        }
    }
    return float4(finite_or_zero(light), through);
}

// The upper half of the sphere fills a square, by half of an octahedron.
float3 cloud_direction(float2 uv) {
    float2 e = uv * 2.0f - 1.0f, p = float2(e.x + e.y, e.x - e.y) * 0.5f;
    return normalize(float3(p.x, max(1.0f - abs(p.x) - abs(p.y), 0.0f), p.y));
}
// Where a map of the clouds shows what is now in the direction `d`, after they have drifted by `since`.
float2 cloud_uv(float3 d, float2 since) {
    float2 at = d.xz * reach_height(d, 1.7f) + since;
    float3 e = float3(at.x, max(1.7f - dot(at, at) / (2.0f * GROUND_RADIUS), 0.0f), at.y);
    float2 p = e.xz / (abs(e.x) + e.y + abs(e.z));
    return float2(p.x + p.y, p.x - p.y) * 0.5f + 0.5f;
}
float4 clouds_over(FRAME, float3 d) {
    if (F.clouds <= 0.0f) return float4(0.0f, 0.0f, 0.0f, 1.0f);
    // The horizon lies a little below the level. Beyond it is the ground, which clouds darken.
    if (d.y <= -0.004f) return float4(0.0f, 0.0f, 0.0f, 1.0f - 0.7f * F.clouds * F.clouds);
    d.y = max(d.y, 0.0f);
    float4 older = tex_clamp(F.clouds_old, cloud_uv(d, F.cloud_since_old));
    if (F.cloud_blend == 0.0f) return older;
    return mix(older, tex_clamp(F.clouds_new, cloud_uv(d, F.cloud_since_new)), F.cloud_blend);
}

// The share of sunlight, or moonlight, that the clouds leave for a place in the scene, in meters.
float cloud_shadow(FRAME, float3 p) {
    if (F.clouds <= 0.0f) return 1.0f;
    float2 ground = p.xz - F.sun_direction.xz * (p.y / max(F.sun_direction.y, 0.05f));
    return tex_clamp(F.cloud_shadow, (ground - F.cloud_shadow_center) / (1000.0f * CLOUD_SHADOW_WIDTH) + 0.5f).x;
}
float3 sun_at(FRAME, float3 p) { return float3(F.state[0].sun) * cloud_shadow(F, p); }

// Small numbers have too few steps for the night in 16 bits, so the map holds larger ones.
#define SKY_SCALE 256.0f
float3 clear_sky(FRAME, float3 d) { return tex_clamp(F.sky, sky_uv(d)).rgb * (1.0f / SKY_SCALE); }
// The sky without the sun, the moon and the stars.
float3 sky_radiance(FRAME, float3 d) {
    float4 c = clouds_over(F, d);
    return clear_sky(F, d) * c.a + c.rgb;
}

float3 sun_disk(FRAME, float3 d) {
    float c = dot(d, F.day_direction), edge = cos(SUN_RADIUS);
    if (c < edge) return float3(0.0f);
    // Limb darkening.
    float r = saturate((1.0f - c) / (1.0f - edge));
    return F.day_illuminance / (PI * SUN_RADIUS * SUN_RADIUS) * (1.0f - 0.6f * (1.0f - sqrt(1.0f - r)));
}

float grid_value(int3 p) { return float(hash1(uint(p.x) * 73856093u ^ uint(p.y) * 19349663u ^ uint(p.z) * 83492791u) >> 8) * (1.0f / 16777216.0f); }
float smooth_value(float3 p) {
    float3 f = floor(p), u = p - f;
    int3 i = int3(f);
    u = u * u * (3.0f - 2.0f * u);
    float a = mix(mix(grid_value(i), grid_value(i + int3(1, 0, 0)), u.x), mix(grid_value(i + int3(0, 1, 0)), grid_value(i + int3(1, 1, 0)), u.x), u.y);
    float b = mix(mix(grid_value(i + int3(0, 0, 1)), grid_value(i + int3(1, 0, 1)), u.x), mix(grid_value(i + int3(0, 1, 1)), grid_value(i + int3(1, 1, 1)), u.x), u.y);
    return mix(a, b, u.z);
}

// The moon is a ball that the sun lights from the side its phase tells. Its dust sends light back so evenly that a full
// moon looks flat, which the law of Lommel and Seeliger describes.
float3 moon_disk(FRAME, float3 d) {
    float3 m = F.moon_direction;
    if (dot(d, m) < cos(SUN_RADIUS)) return float3(0.0f);
    float3 side = F.day_direction - m * dot(F.day_direction, m);
    side = dot(side, side) > 1e-4f ? normalize(side) : normalize(cross(m, float3(0.0f, 0.0f, 1.0f)));
    float3 up = cross(m, side);
    float x = dot(d, side) / sin(SUN_RADIUS), y = dot(d, up) / sin(SUN_RADIUS), z = sqrt(saturate(1.0f - x * x - y * y)), c = F.moon * 2.0f - 1.0f;
    float lit = max(x * sqrt(saturate(1.0f - c * c)) + z * c, 0.0f), law = 2.0f * lit / max(lit + z, 1e-3f);
    float3 p = float3(x, y, z) * 1.7f + 3.0f;
    float seas = smooth_value(p) * 0.6f + smooth_value(p * 2.3f) * 0.27f + smooth_value(p * 5.0f) * 0.13f;
    // The lit crescent, and sunlight from the earth on the rest.
    float3 bright = F.moon_full / (PI * SUN_RADIUS * SUN_RADIUS);
    // An eye makes out the seas even at night, when a camera would show a white spot.
    bright *= min(1.0f, 2.0f / (luminance(bright) * F.state[0].exposure));
    return bright * (law * mix(1.25f, 0.5f, smoothstep(0.42f, 0.62f, seas)) + 1e-4f);
}

// Stars down to what an eye can make out, with their numbers and their light as in the real sky, and the glow of the Milky Way.
// Each cell of a grid holds one at the most.
float3 star_light(FRAME, float3 d) {
    float2 at = sky_uv(d) * 128.0f, cell = floor(at);
    uint rng = hash_combine(uint(cell.x), uint(cell.y) + 977u);
    float3 center = sky_direction((cell + 0.2f + 0.6f * random2(rng)) / 128.0f), light = float3(0.0f);
    if (random(rng) < 0.55f) {
        // Each magnitude has about three times as many stars as the one before it.
        float magnitude = min(6.5f + 2.0f * log2(max(random(rng), 1e-4f)) * 0.30103f, 6.5f), heat = random(rng), width = 0.6f * F.pixel_angle;
        float3 off = d - center;
        float3 color = heat < 0.6f ? mix(float3(0.75f, 0.85f, 1.25f), float3(1.0f), heat / 0.6f) : mix(float3(1.0f), float3(1.35f, 0.95f, 0.6f), (heat - 0.6f) / 0.4f);
        light = color * (2.54e-9f * exp2(-1.3288f * magnitude) / (TAU * width * width) * exp(-0.5f * dot(off, off) / (width * width)));
    }
    // The galaxy's plane, wide and bright towards its middle, with dust in front of it.
    const float3 pole = float3(0.46f, 0.36f, -0.812f), middle = float3(0.735f, 0.36f, 0.576f);
    float away = dot(d, pole), inner = sq(saturate(dot(d, middle) * 0.5f + 0.5f)), n = 0.0f, k = 0.5f, f = 6.0f;
    for (int i = 0; i < 5; i++) { n += smooth_value(d * f + 7.0f) * k; k *= 0.5f; f *= 2.1f; }
    float band = exp(-abs(away) / mix(0.045f, 0.13f, inner)) * mix(0.35f, 1.5f, inner) * (0.3f + 1.4f * n);
    float dust = exp(-sq((away + (n - 0.48f) * 0.25f) / 0.04f)) * smoothstep(0.35f, 0.6f, n);
    return (light + mix(float3(0.85f, 0.95f, 1.15f), float3(1.1f, 0.95f, 0.75f), inner) * (1.6e-6f * band * (1.0f - 0.8f * dust))) * F.stars;
}

// All that a camera finds behind the scene.
float3 sky_seen(FRAME, float3 d) {
    float4 c = clouds_over(F, d);
    float3 light = clear_sky(F, d) * c.a + c.rgb;
    if (d.y <= 0.0f || c.a <= 0.0f) return light;
    float3 beyond = sun_disk(F, d) + moon_disk(F, d);
    if (F.day_direction.y < 0.05f && F.stars > 0.0f && max3(beyond) <= 0.0f) beyond += star_light(F, d);
    return light + beyond * tex_clamp(F.sky_transmittance, transmittance_uv(GROUND_RADIUS + 0.05f, d.y)).rgb * c.a;
}
