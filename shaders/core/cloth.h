// How cloth gives back light, for threads that are thinner than a pixel, in three parts:
// - Threads: fibers that lie along the warp and along the weft, and mirror light across the way they run. Wang et al. 2022, "SpongeCake: A Layered
//   Microflake Surface Appearance Model", with the flakes of Heitz et al. 2015, "The SGGX Microflake Distribution". Like the yarns of Sadeghi et
//   al. 2013, "A Practical Microcylinder Appearance Model for Cloth Rendering", they mirror white light off their outside, and send some back that has been inside.
// - Loose fibers on top, which send light on more than back, and so shine at the rim. Zeltner et al. 2022, "Practical Multiple-Scattering Sheen
//   Using Linearly Transformed Cosines", has the same layer.
// - The body: light that went from thread to thread until it had no direction any more.
// Swapping light and eye changes nothing. What the outside of threads mirrors comes on top of the color, as on all materials, and all the rest together
// gives back the color, which `tools/cloth_light.py` checks.

struct Weave {
    // The share of the cloth's surface that is threads, the warp's part of them, and how widely each spreads light along itself, from 0 for a clean
    // cylinder to 1 for no direction.
    float threads, warp, warp_wide, weft_wide;
    // How much of the light that enters threads comes back out after one of them, and the same for the loose fibers.
    float inside, loose;
    // How far loose fibers send light on, as the mean cosine of the turn it takes, and how thick they lie. Both decide what they give back: `front` of
    // light from straight ahead, and more with the cosine c as `GRAZING_MOST` is neared by (1 - c)^rim.
    float onward, thick, front, rim;
};

// By the numbers of `core/fabrics.h`. Fitted to cloth that was measured from many sides: Matusik et al. 2003, Dupuy and Jakob 2018, and Li et al. 2026.
SHARED_CONST Weave WEAVES[FABRICS] = {
    {0.0f, 0.5f, 0.5f, 0.5f, 0.0f, 0.0f, 0.0f, 1.0f, 0.142f, 1.94f},
    {0.404f, 0.650f, 0.484f, 0.622f, 1.000f, 0.342f, 0.089f, 0.690f, 0.109f, 1.98f},  // cotton
    {1.000f, 0.626f, 0.636f, 0.588f, 1.000f, 0.512f, 0.687f, 5.998f, 0.024f, 3.47f},  // twill
    {0.286f, 0.950f, 0.448f, 0.613f, 0.178f, 0.431f, 0.513f, 1.433f, 0.043f, 2.59f},  // denim
    {0.549f, 0.650f, 0.464f, 0.863f, 1.000f, 0.019f, -0.100f, 6.000f, 0.184f, 2.06f},  // jersey
    {0.549f, 0.650f, 0.464f, 0.863f, 1.000f, 0.019f, -0.100f, 6.000f, 0.184f, 2.06f},  // rib
    {1.000f, 0.650f, 0.523f, 0.658f, 0.715f, 1.000f, 0.844f, 2.193f, 0.010f, 5.32f},  // knit
    {1.000f, 0.503f, 0.378f, 0.354f, 0.447f, 1.000f, 0.436f, 0.974f, 0.052f, 2.40f},  // fleece
    {1.000f, 0.578f, 0.601f, 0.537f, 1.000f, 0.556f, 0.670f, 4.449f, 0.025f, 3.31f},  // wool
    {0.926f, 0.906f, 0.510f, 0.308f, 0.696f, 0.699f, 0.397f, 0.943f, 0.058f, 2.32f},  // corduroy
    {1.000f, 0.650f, 0.267f, 1.000f, 1.000f, 0.189f, 0.646f, 4.928f, 0.028f, 3.19f},  // nylon
    {1.000f, 0.950f, 0.276f, 0.471f, 1.000f, 1.000f, 0.312f, 6.000f, 0.078f, 2.17f},  // satin
    {1.000f, 0.650f, 0.424f, 0.405f, 1.000f, 0.385f, 0.347f, 1.143f, 0.068f, 2.21f},  // linen
    {0.0f, 0.5f, 0.5f, 0.5f, 0.0f, 0.0f, 0.0f, 1.0f, 0.142f, 1.94f},  // leather
    {1.000f, 0.500f, 0.300f, 0.340f, 1.000f, 0.400f, 0.312f, 2.000f, 0.077f, 2.15f},  // silk
};
bool is_cloth(uint fabric) { return fabric != NO_FABRIC && fabric != FABRIC_LEATHER && fabric < FABRICS; }

// How much light passes a layer of cloth: the share that goes straight between the threads, and how often the rest turns around on its way through
// them. `pkg/scene/measured.blood` has the same numbers, and says where they come from.
struct Passing { float open, turns; };
SHARED_CONST Passing PASSING[FABRICS] = {
    {0.0f, 1000.0f},
    {0.03f, 1.23f},  // cotton
    {0.01f, 2.4f},  // twill
    {0.0006f, 3.6f},  // denim
    {0.02f, 1.6f},  // jersey
    {0.01f, 3.0f},  // rib
    {0.04f, 1.7f},  // knit
    {0.005f, 2.3f},  // fleece
    {0.0004f, 2.5f},  // wool
    {0.001f, 3.2f},  // corduroy
    {0.005f, 0.46f},  // nylon
    {0.003f, 0.84f},  // satin
    {0.05f, 1.3f},  // linen
    {0.0f, 25.0f},  // leather
    {0.003f, 0.86f},  // silk
};

// The share of light that goes on straight between the threads, where `cosine` is that between the light and the normal. Threads are about as thick as
// they are wide, so gaps close for light from the side, small ones sooner. The power is that of Wang et al. 2023, "Field validation of isotropic
// analytical models for simulating fabric shades", equation 3, which holds for 60 fabrics that were measured.
float cloth_open(uint fabric, float cosine) {
    float open = PASSING[fabric].open;
    return open * pow(saturate(abs(cosine)), max(-0.35f * log(max(open, 0.01f)), 0.35f));
}

// The shares that a layer lets through between its fibers and that it gives back, both to all sides, after Kubelka and Munk 1931, "Ein Beitrag zur
// Optik der Farbanstriche". `color` is what a pile of it gives back. Threads with dye take light at each turn, so dark cloth lets much less through than white.
float3 cloth_spread(uint fabric, float3 color, OUT(float3) back) {
    Passing p = PASSING[fabric];
    float3 c = clamp(color, float3(0.001f), float3(0.995f)), y = exp((c - 1.0f / c) * (0.5f * p.turns)), k = (1.0f - p.open) / (1.0f - c * c * y * y);
    back = c * (1.0f - y * y) * k;
    return y * (1.0f - c * c) * k;
}

// One fiber lets more light through than cloth, where light meets many. This power of the cloth's color is the color of that.
#define ONE_FIBER 0.4f
#define FIBER_F0 0.04f
// What threads give back of light with the cosine c is `x + y (1 - c)^2`, in `threads_inside` for light from inside, and in `threads_outside` for what
// their outside mirrors. Both are fits to the sum of `fibers_mirror` over all directions: threads that spread light widely shade each other more.
float2 threads_inside(float wide) { return float2(0.2764f - wide * (0.0797f + 0.0462f * wide), 0.1306f + wide * (0.1309f + 0.0570f * wide)); }
float2 threads_outside(float wide) { return float2(0.0111f - wide * (0.0032f + 0.0019f * wide), 0.0342f - wide * (0.0345f - 0.0213f * wide)); }
// What fibers give back of light that grazes them.
#define GRAZING_MOST 0.46f
// The mean of (1 - c)^power for light from all sides.
float grazing_mean(float power) { return 2.0f / ((power + 1.0f) * (power + 2.0f)); }

struct Cloth {
    // The way of the warp, and the color of the light from inside of threads and from loose fibers.
    float3 warp, threads, loose;
    // What gets past both to the body is `past - past_grazing (1 - c)^2 - past_rim (1 - c)^rim`.
    float3 past, past_grazing, past_rim;
    // How much warp and weft there is, and how widely they spread light along themselves.
    float2 share, wide;
    // What `threads_inside` and `threads_outside` say of both.
    float2 inside, outside;
    // What the outside of threads mirrors, over what it mirrors when dry.
    float mirrors;
    float onward, thick, front, rim;
};

// The share of light with this cosine that gets past threads and loose fibers to the body, and that of light from all sides.
float3 cloth_past(Cloth c, float cosine) { float x = max(1.0f - cosine, 0.0f); return c.past - c.past_grazing * (x * x) - c.past_rim * pow(x, c.rim); }
float3 cloth_past_mean(Cloth c) { return c.past - c.past_grazing * grazing_mean(2.0f) - c.past_rim * grazing_mean(c.rim); }

// `color` is what the cloth gives back of light from all sides, without what it mirrors, and `body` gets what is left of that for the lowest part. `warp_share` is the share of what is seen that is warp.
Cloth make_cloth(uint fabric, float3 color, float3 warp, float warp_share, float mirrors, OUT(float3) body) {
    Weave w = WEAVES[fabric];
    Cloth c;
    float3 one = pow(max(color, float3(1e-6f)), float3(ONE_FIBER));
    // The table is for the mean of all threads.
    float mean_share = threads_of(fabric).warp;
    float2 seen = float2(warp_share, 1.0f - warp_share) / float2(mean_share, 1.0f - mean_share) * float2(w.warp, 1.0f - w.warp);
    float threads = w.threads * min(seen.x + seen.y, 1.0f / w.threads);
    c.warp = warp;
    c.share = seen * (threads / max(seen.x + seen.y, 1e-6f));
    c.wide = float2(w.warp_wide, w.weft_wide);
    c.onward = w.onward;
    c.thick = w.thick;
    c.front = w.front;
    c.rim = w.rim;
    c.inside = c.share.x * threads_inside(c.wide.x) + c.share.y * threads_inside(c.wide.y);
    c.outside = c.share.x * threads_outside(c.wide.x) + c.share.y * threads_outside(c.wide.y);
    c.mirrors = min(mirrors, 1.0f / max(c.outside.x + c.outside.y, 1e-6f));
    c.threads = one * w.inside;
    c.loose = one * w.loose;
    float flat_mean = grazing_mean(2.0f), rim_mean = grazing_mean(w.rim);
    // Dark cloth gives back less than its fibers would one by one.
    float3 whole = c.threads * (c.inside.x + c.inside.y * flat_mean) + c.loose * mix(w.front, GRAZING_MOST, rim_mean);
    float3 kept = min(0.85f * color / max(whole, float3(1e-6f)), float3(1.0f));
    c.threads *= kept;
    c.loose *= kept;
    c.past_rim = c.loose * (GRAZING_MOST - w.front);
    float3 straight = c.threads * c.inside.x + c.loose * w.front, grazing = c.threads * c.inside.y;
    c.mirrors = min(c.mirrors, (1.0f - max3(straight + grazing + c.past_rim)) / max(c.outside.x + c.outside.y, 1e-6f));
    c.past = 1.0f - straight - c.mirrors * c.outside.x;
    c.past_grazing = grazing + c.mirrors * c.outside.y;
    float3 past = cloth_past_mean(c);
    body = min((color - whole * kept) / past, float3(1.0f));
    // So that the body gives back all that gets there.
    body /= past;
    return c;
}

Cloth no_cloth() {
    Cloth c;
    c.warp = c.threads = c.loose = c.past = c.past_grazing = c.past_rim = float3(0.0f);
    c.share = c.wide = c.inside = c.outside = float2(0.0f);
    c.mirrors = c.onward = c.thick = c.front = c.rim = 0.0f;
    return c;
}

// What fibers along one way mirror, times the cosine of the light. `al`, `av` and `ah` are the cosines between the fiber and the light, the eye, and the way halfway between.
float fibers_mirror(float wide, float al, float av, float ah, float nol, float nov) {
    float w2 = wide * wide, q = 1.0f - w2, d = w2 + q * ah * ah;
    return w2 * wide * nol * (0.25f * INV_PI) / (d * d * (sqrt(1.0f - q * al * al) * nov + sqrt(1.0f - q * av * av) * nol));
}
// The chance to pick a way with `fibers_direction`.
float fibers_pdf(float wide, float av, float ah) {
    float w2 = wide * wide, q = 1.0f - w2, d = w2 + q * ah * ah;
    return w2 * wide * (0.25f * INV_PI) / (d * d * sqrt(1.0f - q * av * av));
}
// Mirrors `v` off a flake that is seen from there, as Heitz et al. pick it.
float3 fibers_direction(float wide, float3 along, float3 v, float2 u) {
    float3 s = normalize(v - along * ((1.0f - wide) * dot(v, along))), t, b;
    basis(s, t, b);
    float3 h = to_world(sample_cosine(u), t, b, s);
    h = normalize(h - along * ((1.0f - wide) * dot(h, along)));
    return 2.0f * dot(v, h) * h - v;
}

// Henyey and Greenstein 1941. `c` is the cosine between light and eye, which is -1 for light that goes straight on.
float turned_share(float onward, float c) {
    float x = max(1.0f + onward * onward + 2.0f * onward * c, 1e-4f);
    return (1.0f - onward * onward) * (0.25f * INV_PI) / (x * sqrt(x));
}
float3 turned_direction(float onward, float3 v, float2 u) {
    float x = (1.0f - onward * onward) / (1.0f - onward + 2.0f * onward * u.x), z = abs(onward) < 1e-3f ? 2.0f * u.x - 1.0f : clamp((1.0f + onward * onward - x * x) / (2.0f * onward), -1.0f, 1.0f), r = sqrt(max(1.0f - z * z, 0.0f)), phi = TAU * u.y;
    float3 t, b;
    basis(-v, t, b);
    return to_world(float3(r * cos(phi), r * sin(phi), z), t, b, -v);
}

// The light of the threads and that of the loose fibers from `l` to `v`, times the cosine of the light. `chance` is that of `threads_direction`.
float3 threads_eval(Cloth c, float3 n, float3 v, float3 l, float nol, float nov, OUT(float) chance) {
    float3 weft = cross(n, c.warp);
    // Half of the length of l + v is the cosine between either and the way halfway between.
    float u = sqrt(max(0.5f + 0.5f * dot(l, v), 1e-6f));
    float2 al = float2(dot(l, c.warp), dot(l, weft)), av = float2(dot(v, c.warp), dot(v, weft)), ah = (al + av) * (0.5f / u);
    float share = c.share.x / max(c.share.x + c.share.y, 1e-6f);
    chance = mix(fibers_pdf(c.wide.y, av.y, ah.y), fibers_pdf(c.wide.x, av.x, ah.x), share);
    if (nol <= 0.0f) return float3(0.0f);
    float much = c.share.x * fibers_mirror(c.wide.x, al.x, av.x, ah.x, nol, nov) + c.share.y * fibers_mirror(c.wide.y, al.y, av.y, ah.y, nol, nov);
    return (c.threads + c.mirrors * (FIBER_F0 + (1.0f - FIBER_F0) * pow5(1.0f - u))) * much;
}
float3 threads_direction(Cloth c, float3 n, float3 v, float3 u) {
    bool warp = u.z * (c.share.x + c.share.y) < c.share.x;
    return fibers_direction(warp ? c.wide.x : c.wide.y, warp ? c.warp : cross(n, c.warp), v, u.xy);
}
float3 loose_eval(Cloth c, float turned, float nol, float nov) {
    return c.loose * (turned * nol / (nol + nov) * (1.0f - exp(-c.thick * (1.0f / max(nol, 1e-4f) + 1.0f / nov))));
}

// What the threads give back of light that comes from all sides alike, and the loose fibers over their color.
float3 threads_albedo(Cloth c, float nov) {
    float x2 = sq(1.0f - nov);
    return c.threads * (c.inside.x + c.inside.y * x2) + c.mirrors * (c.outside.x + c.outside.y * x2);
}
float loose_albedo(Cloth c, float nov) { return mix(c.front, GRAZING_MOST, pow(max(1.0f - nov, 0.0f), c.rim)); }
