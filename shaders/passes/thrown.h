// Sunlight that windows throw back, which lies as bright patches in the shade.
//
// All panes that face one way mirror the sun to one direction. A ray follows it from the surface to the pane, and another one
// goes from there to the sun.

// Panes are bowed by a fraction of a millimeter. That bends the patches and gathers light in some places of them.
#define PANE_BENDS 0.008f

struct Bow { float2 slope; float xx, xy, yy; };

Bow pane_bow(float2 q, uint pane) {
    Bow o;
    o.slope = float2(0.0f);
    o.xx = o.xy = o.yy = 0.0f;
    uint rng = hash1(pane);
    for (int i = 0; i < 3; i++) {
        float a = random(rng) * 2.0f * PI, phase = random(rng) * 2.0f * PI, k = mix(3.5f, 9.0f, random(rng));
        float2 w = float2(cos(a), sin(a));
        float at = dot(q, w) * k + phase, s = sin(at) * PANE_BENDS;
        o.slope += w * (cos(at) * PANE_BENDS / k);
        o.xx -= w.x * w.x * s;
        o.xy -= w.x * w.y * s;
        o.yy -= w.y * w.y * s;
    }
    return o;
}

bool hits_pane(FRAME, float3 origin, float3 dir, float3 n, OUT(Hit) h) {
    if (!trace_pane(F, origin, dir, h)) return false;
    uint flags = F.materials[F.instances[h.instance].material].flags;
    return (flags & (MATERIAL_GLASS | MATERIAL_SOLID)) == MATERIAL_GLASS && abs(dot(hit_normal(F, h), n)) > 0.9995f;
}

// The share of the sun's light that arrives at `p` by way of panes with the normal `n`, and the direction that it comes from.
float thrown_sun(FRAME, float3 p, float3 ng, float3 n, float3 sun, OUT(float3) dir) {
    dir = sun - 2.0f * dot(sun, n) * n;
    if (dot(dir, ng) <= 0.0f) return 0.0f;
    float3 from_ = offset_origin(p, ng), t, b;
    Hit h;
    if (!hits_pane(F, from_, dir, n, h)) return 0.0f;
    // Where on the pane the light really comes from, now that its bow is known.
    float3 q = from_ + dir * h.t, on = q;
    basis(n, t, b);
    uint pane = hash_combine(h.instance, h.primitive >> 1);
    Bow w = pane_bow(float2(dot(on, t), dot(on, b)), pane);
    for (int i = 0; i < 2; i++) {
        float3 bent = normalize(n + t * w.slope.x + b * w.slope.y);
        dir = sun - 2.0f * dot(sun, bent) * bent;
        on = from_ + dir * (dot(q - from_, n) / dot(dir, n));
        w = pane_bow(float2(dot(on, t), dot(on, b)), pane);
    }
    if (dot(dir, ng) <= 0.0f || !hits_pane(F, from_, dir, n, h)) return 0.0f;
    float left = luminance(light_left(F, offset_origin(from_ + dir * h.t, dot(dir, n) < 0.0f ? n : -n), sun, 1e6f));
    if (left <= 0.0f) return 0.0f;
    float l = 2.0f * h.t, det = (1.0f + l * w.xx) * (1.0f + l * w.yy) - sq(l * w.xy);
    float one = fresnel_dielectric(abs(dot(dir, n)), 1.5f);
    return left * 2.0f * one / (1.0f + one) * min(1.0f / max(abs(det), 1e-3f), 4.0f);
}

// The patches cover little of what is seen. So one tile in 32 looks for them in each frame, and leaves a mark for the place and
// the mirrored sun where it finds one. The others only send rays where there is a mark from the last seconds.
#define THROWN_PLACES 65536u
#define THROWN_PLACE_SIZE 0.25f
#define THROWN_TILES 32u
#define THROWN_MARK_LASTS 120u

// The high half tells which place it is, the low half when a patch was found there.
uint thrown_mark(FRAME, float3 p, uint k, OUT(uint) place) {
    int3 at = int3(floor(p / THROWN_PLACE_SIZE));
    uint h = hash_combine(hash_combine(hash_combine(uint(at.x), uint(at.y)), uint(at.z)), k);
    place = h % THROWN_PLACES;
    return (hash1(h) & 0xFFFF0000u) | (F.frame & 0xFFFFu);
}

KERNEL(catch_thrown_sun) {
    uint at = pixel_index(F, px), rng = random_seed(px, F.frame, 72u), place;
    Pixel x = primary_pixel(F, at);
    if (x.t < 0.0f || ((x.diffuse | x.f0) & 0xffffffu) == 0u) return;
    bool looks = (hash_combine(px.x / 8u, px.y / 8u) + F.frame) % THROWN_TILES == 0u;
    // From a point beside it, so that marks reach a little further than the pixels that made them.
    float3 beside = float3(x.p) + (float3(random2(rng), random(rng)) - 0.5f) * THROWN_PLACE_SIZE;
    uint go = 0u;
    for (uint k = 0u; k < F.thrown_suns; k++) {
        uint now = thrown_mark(F, beside, k, place), mark = F.thrown_places[place];
        if (looks || ((mark ^ now) < 0x10000u && ((now - mark) & 0xFFFFu) < THROWN_MARK_LASTS)) go |= 1u << k;
    }
    if (go == 0u) return;
    float3 v = normalize(F.camera_position - float3(x.p)), light = sun_at(F, x.p), ng = unpack_direction(x.ng), sum = float3(0.0f), dir;
    Brdf m = whole_brdf(x, v);
    for (uint k = 0u; k < F.thrown_suns; k++) {
        if ((go & (1u << k)) == 0u) continue;
        float share = thrown_sun(F, x.p, ng, k == 0u ? F.throwing_0 : k == 1u ? F.throwing_1 : F.throwing_2, sun_sample(F, random2(rng)), dir);
        if (share <= 0.0f) continue;
        float pdf;
        sum += brdf_eval(m, v, dir, pdf) * light * share;
        uint mark = thrown_mark(F, x.p, k, place);
        F.thrown_places[place] = mark;
    }
    if (max3(sum) <= 0.0f) return;
    tex_write(F.base_both, px, tex_read(F.base_both, px) + float4(tame(F, sum) * unpack_color(F.through[at]).rgb, 0.0f));
}
