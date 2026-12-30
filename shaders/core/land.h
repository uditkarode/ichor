// Open ground: grass, soil, rock, sand, snow, gravel, forest floor and pebbles, blended by where a point is. Two maps hold how
// much of each layer covers a texel, in the order of `LAYERS` in `pkg/scene/land.blood`. Where two layers meet, the higher
// parts of one stick out of the other. A third map holds the height of the water, the distance to its shore, which liquid it is
// and the height of the ground.

#define LAND_ROCK 2u
#define LAND_MIX 0.16f
// Meters above calm water up to which the shore is wet, for each unit of the strength of its waves.
#define LAND_WET 0.30f

// How many meters wide the picture of a layer is.
float land_wide(uint k) { return k < 4u ? float4(2.0f, 2.07f, 3.4f, 5.0f)[k] : float4(2.6f, 2.6f, 2.0f, 1.9f)[k - 4u]; }
// The mean color of a layer.
float3 land_mean(uint k) {
    if (k < 4u) return k == 0u ? float3(0.082f, 0.098f, 0.034f) : k == 1u ? float3(0.125f, 0.088f, 0.056f) : k == 2u ? float3(0.215f, 0.195f, 0.168f) : float3(0.430f, 0.345f, 0.235f);
    return k == 4u ? float3(0.80f, 0.83f, 0.88f) : k == 5u ? float3(0.260f, 0.230f, 0.190f) : k == 6u ? float3(0.105f, 0.078f, 0.043f) : float3(0.240f, 0.215f, 0.180f);
}

struct LandLayers { float4 a, b; };
float layer_share(LandLayers m, uint k) { return k < 4u ? m.a[k] : m.b[k - 4u]; }

// How strong the waves of a water are, where those of the sea have 1.
float water_waves(uint liquid) { return liquid == LIQUID_SEA ? 1.0f : liquid == LIQUID_RIVER ? 0.6f : liquid == LIQUID_LAKE ? 0.35f : liquid == LIQUID_POOL ? 0.12f : 0.0f; }
// How far the color of a water is from the green of a lake to the blue of the sea.
float water_blue(uint liquid) { return liquid == LIQUID_SEA ? 1.0f : liquid == LIQUID_RIVER ? 0.36f : 0.0f; }
// How the light goes down on its way through water, for each meter, and the share of the light from above that comes back out.
float3 water_fades(uint liquid) { return mix(float3(0.62f, 0.26f, 0.34f), float3(0.40f, 0.085f, 0.060f), water_blue(liquid)); }
float3 water_returns(uint liquid) { return mix(float3(0.012f, 0.022f, 0.012f), float3(0.004f, 0.022f, 0.030f), water_blue(liquid)); }

// The height of the water near `p`, how far its shore is and the height of the ground, and in `liquid` what it is.
float3 water_near(FRAME, float2 p, OUT(uint) liquid) {
    liquid = 0u;
    if (F.land_map == NO_TEXTURE) return float3(-1e4f, 1e4f, 0.0f);
    if (max(abs(p.x), abs(p.y)) > F.land_half) {
        if (F.land_sea <= -1e4f) return float3(-1e4f, 1e4f, 0.0f);
        liquid = LIQUID_SEA;
        return float3(F.land_sea, -60.0f, F.land_sea - 14.0f);
    }
    float2 uv = p / (2.0f * F.land_half) + 0.5f, size = tex_size(F.textures[F.land_map + 2u].t);
    // Between two waters there is no third one.
    liquid = uint(tex_read(F.textures[F.land_map + 2u].t, uint2(clamp(uv * size, float2(0.0f), size - 1.0f))).z + 0.5f);
    return tex_clamp(F.textures[F.land_map + 2u].t, uv).xyw;
}

LandLayers land_layers(FRAME, float3 p, float up) {
    LandLayers m;
    float4 wide = noise4(float3(p.xz * 0.55f, 3.0f)), fine = noise4(float3(p.xz * 2.9f, 7.0f));
    float2 at = p.xz + (wide.xy - 0.5f) * 0.55f + (fine.xy - 0.5f) * 0.30f;
    float ends = F.land_half - max(abs(p.x), abs(p.z));
    if (ends > 0.0f) {
        float2 uv = at / (2.0f * F.land_half) + 0.5f;
        m.a = tex_clamp(F.textures[F.land_map].t, uv);
        m.b = tex_clamp(F.textures[F.land_map + 1u].t, uv);
        return m;
    }
    // Behind the end of the land, its slope and height say what is there.
    m.a = m.b = float4(0.0f);
    float rock = smoothstep(0.86f, 0.70f, up + (wide.z - 0.5f) * 0.16f), snow = smoothstep(-6.0f, 6.0f, p.y - F.land_snow + (noise4(float3(p.xz * 0.02f, 1.0f)).x - 0.5f) * 30.0f) * smoothstep(0.55f, 0.75f, up);
    float sand = smoothstep(1.2f, 0.4f, p.y - F.land_sea + wide.w * 0.4f), woods = F.land_ground == 0u ? smoothstep(0.42f, 0.58f, noise4(float3(p.xz * 0.011f, 5.0f)).x * 0.7f + noise4(float3(p.xz * 0.043f, 9.0f)).x * 0.3f) : 0.0f;
    float rest = 1.0f - woods;
    if (F.land_ground < 4u) m.a[F.land_ground] = rest;
    else m.b[F.land_ground - 4u] = rest;
    m.b.z += woods;
    m.a = mix(m.a, float4(0.0f, 0.0f, 1.0f, 0.0f), rock); m.b *= 1.0f - rock;
    m.a = mix(m.a, float4(0.0f, 0.0f, 0.0f, 1.0f), sand); m.b *= 1.0f - sand;
    m.a *= 1.0f - snow; m.b = mix(m.b, float4(1.0f, 0.0f, 0.0f, 0.0f), snow);
    return m;
}

// Patches where ground is lighter, darker or drier, which are larger than its pictures.
float3 land_patches(float3 c, uint k, float3 p) {
    float4 a = noise4(float3(p.xz * 0.21f, float(k))), b = noise4(float3(p.xz * 0.047f, float(k) + 0.5f));
    float light = 1.0f + (a.x - 0.5f) * 0.34f + (b.x - 0.5f) * 0.42f;
    float dry = smoothstep(0.42f, 0.75f, a.y * 0.45f + b.y * 0.55f);
    if (k == 0u) c *= mix(float3(1.0f), float3(1.55f, 1.18f, 0.95f), dry * 0.75f);
    if (k == 6u) c *= mix(float3(0.62f, 0.95f, 0.55f), float3(1.1f, 1.0f, 0.9f), dry);
    return c * light;
}

struct LandLook { float3 color, n; float rough; };

float4 land_texel(FRAME, uint index, float2 uv, float2 dx, float2 dy, float lod) { return lod < -50.0f ? tex_aniso(F.textures[index].t, uv, dx, dy) : tex_repeat(F.textures[index].t, uv, lod); }

// One layer at a place on a plane: its color and height, and its slope and roughness. Two pictures of it with different sizes
// and turns take turns, so that none repeats.
void land_layer(FRAME, uint first, uint k, float2 at, float2 dx, float2 dy, float wide, OUT(float4) color, OUT(float3) relief) {
    float w = 1.0f / land_wide(k), other = smoothstep(0.38f, 0.62f, noise4(float3(at * 0.31f, float(k) + 20.0f)).x);
    float lod = wide > 0.0f ? log2(max(wide * w * 2048.0f, 1.0f)) : -100.0f;
    color = float4(0.0f);
    relief = float3(0.0f);
    if (other < 1.0f) {
        color += land_texel(F, first + k * 2u, at * w, dx * w, dy * w, lod) * (1.0f - other);
        relief += (land_texel(F, first + k * 2u + 1u, at * w, dx * w, dy * w, lod).xyz * float3(2.0f, 2.0f, 1.0f) - float3(1.0f, 1.0f, 0.0f)) * (1.0f - other);
    }
    if (other > 0.0f) {
        float s = w * 0.77f;
        float2 u = float2(at.x * 0.6f - at.y * 0.8f, at.x * 0.8f + at.y * 0.6f) * s + 0.37f, ux = float2(dx.x * 0.6f - dx.y * 0.8f, dx.x * 0.8f + dx.y * 0.6f) * s, uy = float2(dy.x * 0.6f - dy.y * 0.8f, dy.x * 0.8f + dy.y * 0.6f) * s;
        color += land_texel(F, first + k * 2u, u, ux, uy, lod) * other;
        float3 r = land_texel(F, first + k * 2u + 1u, u, ux, uy, lod).xyz * float3(2.0f, 2.0f, 1.0f) - float3(1.0f, 1.0f, 0.0f);
        // Back from the turned picture. The slope's second number points against `at.y`.
        relief += float3(r.x * 0.6f - r.y * 0.8f, r.x * 0.8f + r.y * 0.6f, r.z) * other;
    }
}

// The ground at `p`. `wide` is as in `Footprint`, whose ends of a pixel are `dx` and `dy`. With `rocks` it is rock all over.
LandLook land_look(FRAME, uint first, float3 p, float3 n, float wide, float3 dx, float3 dy, bool rocks) {
    LandLook o;
    LandLayers m;
    m.a = rocks ? float4(0.0f, 0.0f, 1.0f, 0.0f) : float4(0.0f);
    m.b = float4(0.0f);
    if (!rocks) m = land_layers(F, p, n.y);
    // The layers that cover most.
    uint best[3];
    float share[3];
    best[0] = best[1] = best[2] = 0u;
    share[0] = share[1] = share[2] = 0.0f;
    for (uint k = 0u; k < 8u; k++) {
        float w = layer_share(m, k);
        if (w > share[0]) { share[2] = share[1]; best[2] = best[1]; share[1] = share[0]; best[1] = best[0]; share[0] = w; best[0] = k; }
        else if (w > share[1]) { share[2] = share[1]; best[2] = best[1]; share[1] = w; best[1] = k; }
        else if (w > share[2]) { share[2] = w; best[2] = k; }
    }
    float4 colors[3];
    float3 slopes[3];
    float roughs[3], tops[3], top = -1.0f;
    for (int i = 0; i < 3; i++) {
        colors[i] = float4(0.0f);
        slopes[i] = float3(0.0f);
        roughs[i] = 1.0f;
        tops[i] = -1.0f;
        if (share[i] < 0.03f && i > 0) continue;
        uint k = best[i];
        float4 c;
        float3 r;
        // Rock and what lies on a steep place is seen from three sides.
        float3 sides = k == LAND_ROCK ? pow(abs(n), float3(5.0f)) : float3(0.0f, 1.0f, 0.0f);
        sides /= sides.x + sides.y + sides.z;
        float rough = 0.0f;
        if (sides.y > 0.04f) {
            land_layer(F, first, k, p.xz, dx.xz, dy.xz, wide, c, r);
            colors[i] += c * sides.y; rough += r.z * sides.y;
            slopes[i] += float3(r.x, 0.0f, -r.y) * sides.y;
        }
        if (sides.x > 0.04f) {
            land_layer(F, first, k, float2(p.z, -p.y), float2(dx.z, -dx.y), float2(dy.z, -dy.y), wide, c, r);
            colors[i] += c * sides.x; rough += r.z * sides.x;
            slopes[i] += float3(0.0f, r.y, r.x) * sides.x;
        }
        if (sides.z > 0.04f) {
            land_layer(F, first, k, float2(p.x, -p.y), float2(dx.x, -dx.y), float2(dy.x, -dy.y), wide, c, r);
            colors[i] += c * sides.z; rough += r.z * sides.z;
            slopes[i] += float3(r.x, r.y, 0.0f) * sides.z;
        }
        roughs[i] = rough;
        colors[i] = float4(land_patches(colors[i].rgb, k, p), colors[i].a);
        tops[i] = share[i] + (colors[i].a - 0.5f) * 0.6f * smoothstep(0.0f, 0.12f, share[i]) * smoothstep(0.0f, 0.12f, 1.0f - share[i]);
        top = max(top, tops[i]);
    }
    float sum = 0.0f;
    o.color = o.n = float3(0.0f);
    o.rough = 0.0f;
    for (int i = 0; i < 3; i++) {
        float w = max(tops[i] - top + LAND_MIX, 0.0f);
        o.color += colors[i].rgb * w;
        o.n += slopes[i] * w;
        o.rough += roughs[i] * w;
        sum += w;
    }
    o.color /= sum;
    o.rough = clamp(o.rough / sum, 0.35f, 1.0f);
    o.n = normalize(n + o.n * (1.15f / sum));
    return o;
}

// What water does to the ground in it and beside it: `color`, `rough` and what it mirrors.
void land_by_water(FRAME, float3 p, INOUT(float3) color, INOUT(float) rough, INOUT(float3) f0) {
    uint liquid;
    float3 w = water_near(F, p.xz, liquid);
    if (w.x < -9e3f) return;
    float above = p.y - w.x;
    if (above > 1.0f) return;
    float strong = water_waves(liquid), edge = above + (noise4(float3(p.xz * 1.7f, 2.0f)).x - 0.5f) * 0.10f * (0.3f + strong);
    float wet = smoothstep(LAND_WET * strong + 0.05f, LAND_WET * strong * 0.35f, edge);
    color *= mix(1.0f, 0.42f, wet);
    rough = mix(rough, 0.32f, wet * (1.0f - smoothstep(0.0f, 0.02f, -above)));
    f0 = mix(f0, float3(0.022f), wet);
    if (above >= 0.0f) return;
    // The light that waves gather on the ground of shallow water, and what the water above leaves of it.
    float deep = -above, t = F.time * 0.55f;
    float2 q = p.xz * 1.9f;
    float a = noise4(float3(q + float2(t * 0.35f, 0.0f), t)).x, b = noise4(float3(q * 1.3f - float2(0.0f, t * 0.4f), t * 0.8f + 9.0f)).x;
    float lines = pow(saturate(1.0f - abs(a - b) * 3.2f), 5.0f);
    color *= mix(1.0f, 0.62f + 1.7f * lines, smoothstep(0.03f, 0.35f, deep) * exp(-deep * 0.45f)) * exp(-water_fades(liquid) * deep * 0.8f);
}

// The color of the ground for light that bounces off it.
float3 land_mean_at(FRAME, float3 p, float up, bool rocks) {
    if (rocks) return land_mean(LAND_ROCK);
    LandLayers m = land_layers(F, p, up);
    float3 c = float3(0.0f);
    float sum = 1e-3f;
    for (uint k = 0u; k < 8u; k++) { c += land_mean(k) * layer_share(m, k); sum += layer_share(m, k); }
    return c / sum;
}
