// The material model: a diffuse base under a GGX specular layer that keeps its energy at any roughness. Hair and cloth have their own.

// Whether light that arrives on one side also leaves from the other, through cloth or through something else that is thin. Leaves have `leaf_through`.
bool passes_light(Material m) { return (m.flags & MATERIAL_CLOTH) != 0u || m.passes > 0.0f; }
// What a layer of thin cloth passes on to all sides of its other side, and in `back` what it gives back. `color` is what it is dyed.
float3 thin_spread(Material m, uint fabric, float3 color, OUT(float3) back) {
    if (is_cloth(fabric)) return cloth_spread(fabric, color, back);
    float4 own = unpack_color(m.passes_color);
    back = color * (1.0f - m.passes);
    return (own.a > 0.0f ? own.rgb : color) * m.passes;
}

struct Surface {
    float3 p;
    // From `p` to the round surface that a person's triangles stand for.
    float3 lift;
    // Geometric and shading normal, both on the side that is seen.
    float3 ng, n;
    // The normal without the detail of a texture.
    float3 smooth_;
    // `through` is what thin cloth passes on to its other side.
    float3 diffuse, f0, through;
    float3 emissive;
    float roughness;
    // The share of it that is metal, and the share that water from rain covers, both from 0 to 1. `soak` finds the second one.
    float metal, water;
    // The varnish on top of all that.
    float coat, coat_roughness;
    // How much of the roughness, to the fourth power, is relief of the normal map that is too small for the pixel.
    float relief;
    float depth;
    float3 tint;
    uint flags;
    uint light;
    // Which way hair runs, or zero.
    float3 strand;
    // What it is woven or knitted of, as `core/fabrics.h` numbers it, or 0, and which way its warp or its columns of stitches run.
    uint fabric;
    float3 warp;
    // The share of what is seen that is warp, from 0 to 1.
    float warp_share;
    // The stone of a wall or of paving, and the meters that the pixel covers.
    Stone stone;
    float wide;
};

// The share of metal in what a file gives as a color that it mirrors: nothing else mirrors as much of what meets it head on.
float metal_in(float3 f0) { return smoothstep(0.06f, 0.2f, max3(f0)); }

float3 fresnel(float3 f0, float u) {
    float f90 = saturate(50.0f * f0.g);
    return f0 + (float3(f90) - f0) * pow5(1.0f - saturate(u));
}
float fresnel_dielectric(float cos_i, float eta) {
    float g2 = eta * eta - 1.0f + cos_i * cos_i;
    if (g2 <= 0.0f) return 1.0f;
    float g = sqrt(g2), a = (g - cos_i) / (g + cos_i), b = ((g + cos_i) * cos_i - 1.0f) / ((g - cos_i) * cos_i + 1.0f);
    return 0.5f * a * a * (1.0f + b * b);
}

// Karis 2014, "Physically Based Shading on Mobile": the share of white light that the specular layer reflects, as a scale
// and an offset for f0.
float2 specular_scale(float roughness, float nov) {
    float4 r = roughness * float4(-1.0f, -0.0275f, -0.572f, 0.022f) + float4(1.0f, 0.0425f, 1.04f, -0.04f);
    float a = min(r.x * r.x, exp2(-9.28f * nov)) * r.x + r.y;
    return float2(-1.04f, 1.04f) * a + r.zw;
}
float3 specular_albedo(float3 f0, float roughness, float nov) {
    float2 ab = specular_scale(roughness, nov);
    return saturate(f0 * ab.x + float3(ab.y * saturate(50.0f * f0.g)));
}

// The same averaged over all directions that the surface is seen from, with the light that bounces between microfacets.
float2 specular_scale_mean(float roughness) { return float2(0.9464f - 0.4882f * roughness, 0.0561f + (0.0155f * roughness - 0.0773f) * roughness); }
float3 specular_mean(float3 f0, float roughness) {
    float2 ab = specular_scale_mean(roughness);
    return (f0 * ab.x + ab.y * saturate(50.0f * f0.g)) * (float3(1.0f) + f0 * (1.0f / (ab.x + ab.y) - 1.0f));
}
// One mirroring layer that gives back as much as a surface with varnish on it does.
#define VARNISH_MEAN 0.092f
void under_varnish(INOUT(float3) f0, INOUT(float) roughness, float coat, float coat_roughness) {
    if (coat <= 0.0f) return;
    float share = coat * VARNISH_MEAN;
    float3 all = share + (1.0f - share) * specular_mean(f0, roughness);
    roughness = mix(roughness, max(coat_roughness, 0.25f), coat);
    float2 ab = specular_scale_mean(roughness);
    f0 = clamp((all - ab.y) / ab.x, 0.04f, 1.0f);
}

float ggx_d(float a2, float noh) { float d = (noh * a2 - noh) * noh + 1.0f; return a2 / max(PI * d * d, 1e-12f); }
// Heitz 2014, height correlated Smith masking and shadowing, over 4 nol nov.
float smith_v(float a2, float nol, float nov) {
    float gl = nov * sqrt((nol - a2 * nol) * nol + a2), gv = nol * sqrt((nov - a2 * nov) * nov + a2);
    return 0.5f / max(gl + gv, 1e-7f);
}
// Dupuy and Benyoub 2023, "Sampling Visible GGX Normals with Spherical Caps".
float3 sample_visible_normal(float3 v, float a, float2 u) {
    float3 s = normalize(float3(v.xy * a, v.z));
    float phi = TAU * u.x, z = (1.0f - u.y) * (1.0f + s.z) - s.z, r = sqrt(saturate(1.0f - z * z));
    float3 h = float3(r * cos(phi), r * sin(phi), z) + s;
    return normalize(float3(h.xy * a, max(h.z, 1e-6f)));
}
float visible_normal_pdf(float a2, float noh, float nov) {
    return ggx_d(a2, noh) / (2.0f * (nov + sqrt(a2 + (1.0f - a2) * nov * nov)));
}

// The diffuse layer of rough stone and of cloth, which is brighter towards the light and at the rim: Portsmouth et al. 2025,
// "EON: A Practical Energy-Preserving Rough Diffuse BRDF". Of white light it reflects `(1 + r g) / (1 + r MATTE_FLAT)` at once, where `r` is its
// roughness and `g` is that of `matte_rim`, whose mean over all directions is `MATTE_MEAN`. The rest comes out after more bounces.
#define MATTE_FLAT 0.2877934f
#define MATTE_MEAN 0.0724882f
float matte_rim(float u) {
    float x = 1.0f - u;
    return x * (0.0571085289f + x * (0.491881867f + x * (-0.332181442f + x * 0.0714429953f)));
}
// Its roughness, from the slopes that make the layer above it rough: Jakob 2010, the "roughdiffuse" of Mitsuba.
float matte_roughness(float roughness) { return 0.7071068f * roughness * roughness; }
// What light that bounces inside of a matte layer adds for the eye at `nov`, before the light's angle.
float3 matte_inside(float matte, float3 diffuse, float nov) {
    float once = (1.0f + matte * MATTE_MEAN) / (1.0f + matte * MATTE_FLAT);
    return diffuse * once / (float3(1.0f) - diffuse * (1.0f - once)) * ((MATTE_FLAT - matte_rim(nov)) / (MATTE_FLAT - MATTE_MEAN) * matte / (1.0f + matte * MATTE_FLAT));
}
// What a matte layer reflects from a light to the eye, over what a plain one does. `lov` is the cosine between the two, and `more` is from `matte_inside`.
float3 matte_turned(float matte, float3 more, float nol, float nov, float lov) {
    float s = lov - nol * nov, t = s > 0.0f ? max(nol, nov) : 1.0f;
    return (1.0f + matte * s / t) / (1.0f + matte * MATTE_FLAT) + more * (MATTE_FLAT - matte_rim(nol));
}

struct Brdf {
    float3 n;
    // The normal of the diffuse layer, which differs from `n` for skin.
    float3 nd;
    float3 diffuse;
    // What the diffuse layer passes to its other side.
    float3 through;
    float3 f0;
    // What light that bounces between microfacets adds back, Turquin 2019.
    float3 gain;
    float alpha;
    float nov;
    // The chance to sample the specular layer.
    float specular_chance;
    // The chance of the other side to be sampled for the diffuse layer.
    float back;
    // Then `n` is the way that hair runs, `f0` its color, and `alpha` how much wider its cones are than those of one fiber.
    bool hair;
    // The roughness of the diffuse layer, or zero for a plain one, and what `matte_inside` says of it.
    float matte;
    float3 matte_more;
    // Then `diffuse` is the body of the cloth, `f0` nothing, and `gain` what `cloth.threads` and `cloth.mirrors` count by.
    bool woven;
    Cloth cloth;
};

// Leaves of a surface only what it mirrors, or only the rest.
void only_shine(INOUT(Brdf) m) { m.diffuse = m.through = m.cloth.loose = float3(0.0f); }
void without_shine(INOUT(Brdf) m) { m.gain = float3(0.0f); }
// Leaves less of what it mirrors, with the light that loose fibers of cloth send on.
void dim_shine(INOUT(Brdf) m, float left) { m.gain *= left; m.cloth.loose *= left; }
// Spreads what it mirrors as a light does that is wider than a point: `x` is the square of what that adds to `alpha`.
void spread_shine(INOUT(Brdf) m, float x) {
    if (m.hair) return;
    m.alpha = min(sqrt(sq(m.alpha) + x), 1.0f);
    if (m.woven) m.cloth.wide = min(sqrt(m.cloth.wide * m.cloth.wide + x), float2(1.0f));
}

// What a matte layer reflects from `l` to `v`, over what a plain one does.
float3 matte_share(Brdf m, float3 v, float3 l) {
    return m.matte > 0.0f ? matte_turned(m.matte, m.matte_more, saturate(dot(m.nd, l)), m.nov, dot(l, v)) : float3(1.0f);
}
// The same for light of which the share `even_` comes from all sides alike, and the rest from around `way`.
float3 matte_share_of(Brdf m, float3 v, float even_, float3 way) {
    if (m.matte <= 0.0f) return float3(1.0f);
    float3 all = (1.0f + m.matte * matte_rim(m.nov)) / (1.0f + m.matte * MATTE_FLAT) + m.matte_more * (MATTE_FLAT - MATTE_MEAN);
    return mix(min(matte_share(m, v, way), float3(2.0f)), all, even_);
}

#define MIN_ALPHA 0.0016f

// `thin` is what it passes on as thin cloth.
Brdf make_brdf(float3 n, float3 nd, float3 v, float3 diffuse, float3 f0, float3 thin, float roughness, uint flags, bool matte) {
    Brdf m;
    m.n = n;
    m.nd = nd;
    m.woven = false;
    m.cloth = no_cloth();
    m.hair = (flags & MATERIAL_HAIR) != 0u;
    if (m.hair) {
        m.nov = 1.0f;
        m.alpha = max(roughness / HAIR_ROUGHNESS, 1.0f);
        m.f0 = f0;
        m.gain = float3(1.0f);
        m.diffuse = m.through = diffuse * 0.9f;
        float shine = 0.06f + 0.2f * luminance(f0);
        m.specular_chance = clamp(shine / (shine + luminance(m.diffuse)), 0.1f, 0.95f);
        m.back = 0.5f;
        m.matte = 0.0f;
        m.matte_more = float3(0.0f);
        return m;
    }
    m.nov = max(abs(dot(n, v)), 1e-4f);
    m.alpha = max(roughness * roughness, MIN_ALPHA);
    float3 spec = specular_albedo(f0, roughness, m.nov);
    float2 ab = specular_scale(roughness, m.nov);
    m.f0 = f0;
    m.gain = float3(1.0f) + f0 * (1.0f / max(ab.x + ab.y, 0.1f) - 1.0f);
    m.diffuse = diffuse * (float3(1.0f) - spec);
    m.through = light_through(diffuse, thin, flags) * (float3(1.0f) - spec);
    float s = luminance(spec), t = luminance(m.through), d = luminance(m.diffuse) + t;
    m.specular_chance = d < 1e-4f ? 1.0f : clamp(s / max(s + d, 1e-6f), 0.1f, 0.95f);
    m.back = t / max(d, 1e-6f);
    m.matte = matte ? matte_roughness(roughness) : 0.0f;
    m.matte_more = matte_inside(m.matte, diffuse, m.nov);
    return m;
}
// `color` is what the cloth gives back of light from all sides, `mirrors` is as in `Cloth`, and `thin` as above: over all ways out, so much of the light comes
// through its fibers.
Brdf cloth_brdf(float3 n, float3 v, float3 color, uint fabric, float3 warp, float warp_share, float mirrors, float3 thin) {
    Brdf m;
    m.n = m.nd = n;
    m.hair = false;
    m.woven = true;
    m.f0 = float3(0.0f);
    m.gain = float3(1.0f);
    m.nov = clamp(abs(dot(n, v)), 1e-3f, 1.0f);
    m.cloth = make_cloth(fabric, color, warp, warp_share, mirrors, m.diffuse);
    m.alpha = sqrt(sq(m.cloth.wide.x) * m.cloth.share.x + sq(m.cloth.wide.y) * m.cloth.share.y) / sqrt(max(m.cloth.share.x + m.cloth.share.y, 1e-6f));
    m.diffuse *= cloth_past(m.cloth, m.nov);
    m.through = thin * cloth_past(m.cloth, m.nov) / cloth_past_mean(m.cloth);
    float s = luminance(threads_albedo(m.cloth, m.nov)), t = luminance(m.through), d = luminance(m.diffuse) + luminance(m.cloth.loose) * loose_albedo(m.cloth, m.nov);
    m.specular_chance = clamp(s / max(s + d + t, 1e-6f), 0.1f, 0.95f);
    m.back = t / max(d + t, 1e-6f);
    m.matte = 0.0f;
    m.matte_more = float3(0.0f);
    return m;
}
// Of the light that does not go through, the share that `brdf_direction` picks a way for as loose fibers send it on.
float loose_chance(Brdf m) {
    float a = luminance(m.cloth.loose) * loose_albedo(m.cloth, m.nov);
    return a / max(a + luminance(m.diffuse), 1e-6f);
}

Brdf surface_brdf(Surface s, float3 v) {
    if (is_cloth(s.fabric)) return cloth_brdf(s.n, v, s.diffuse, s.fabric, normalize(s.warp - s.n * dot(s.n, s.warp)), s.warp_share, luminance(s.f0) / FIBER_F0, s.through);
    if (dot(s.strand, s.strand) > 0.0f) return make_brdf(s.strand, s.smooth_, v, s.diffuse, s.tint, s.through, s.roughness, s.flags | MATERIAL_HAIR, false);
    return make_brdf(s.n, s.n, v, s.diffuse, s.f0, s.through, s.roughness, s.flags & ~MATERIAL_HAIR, (s.flags & SURFACE_MATTE) != 0u);
}

// Light that went from hair to hair until it came out again. It leaves all around, most of it on the side of the light.
float hair_spread(float3 n, float3 l) { return (1.0f + dot(n, l)) * (0.25f * INV_PI); }

// The share of hairs in sight that light from `l` reaches, where many of them stop light and sight alike: the law of Lommel
// and Seeliger.
float hair_lit(float3 n, float3 v, float3 l) {
    float in_ = abs(dot(n, l)), out_ = abs(dot(n, v));
    return in_ / max(in_ + out_, 1e-4f);
}

// What the body of cloth and its loose fibers give back, times the cosine of the light, and the chance to pick `l` for that.
float3 cloth_under(Brdf m, float3 v, float3 l, OUT(float) pdf) {
    float nol = dot(m.n, l), under = abs(nol) * INV_PI, turned = turned_share(m.cloth.onward, dot(v, l)), loose = loose_chance(m);
    pdf = nol > 0.0f ? (1.0f - m.back) * mix(under, turned, loose) : m.back * under + (1.0f - m.back) * loose * turned;
    return nol > 0.0f ? m.diffuse * cloth_past(m.cloth, nol) * under + loose_eval(m.cloth, turned, nol, m.nov) : m.through * under;
}

// The reflected share of light from `l`, times its cosine. `pdf` is that of `brdf_sample`.
float3 brdf_eval(Brdf m, float3 v, float3 l, OUT(float) pdf) {
    if (m.hair) {
        float shine, spread = hair_spread(m.nd, l);
        float3 f = hair_mirrors(m.n, m.f0, m.alpha, v, l, shine) * hair_lit(m.nd, v, l) + m.diffuse * spread;
        pdf = mix(spread, shine, m.specular_chance);
        return f;
    }
    if (m.woven) {
        float under_;
        float3 f = threads_eval(m.cloth, m.n, v, l, dot(m.n, l), m.nov, pdf) * m.gain + cloth_under(m, v, l, under_);
        pdf = mix(under_, pdf, m.specular_chance);
        return f;
    }
    float nol = dot(m.n, l), nod = dot(m.nd, l);
    float under = abs(nod) * INV_PI;
    float3 f = (nod > 0.0f ? m.diffuse * matte_share(m, v, l) : m.through) * under;
    pdf = (1.0f - m.specular_chance) * (nod > 0.0f ? 1.0f - m.back : m.back) * under;
    if (nol <= 0.0f) return f;
    float3 h = normalize(v + l);
    float noh = saturate(dot(m.n, h)), a2 = m.alpha * m.alpha;
    pdf += m.specular_chance * visible_normal_pdf(a2, noh, m.nov);
    return f + fresnel(m.f0, dot(v, h)) * m.gain * (ggx_d(a2, noh) * smith_v(a2, nol, m.nov) * nol);
}

// What the threads and the loose fibers of cloth give back of light that comes from all sides alike.
float3 fibers_albedo(Brdf m) { return threads_albedo(m.cloth, m.nov) + m.cloth.loose * loose_albedo(m.cloth, m.nov); }
// Picks a way for the light that goes to them, and says what they give back of it over the chance to pick that way.
float3 fibers_sample(Brdf m, float3 v, float3 u, float pick, OUT(float3) l) {
    float a = luminance(threads_albedo(m.cloth, m.nov)), threads = a / max(a + luminance(m.cloth.loose) * loose_albedo(m.cloth, m.nov), 1e-6f), pdf;
    l = pick < threads ? threads_direction(m.cloth, m.n, v, u) : turned_direction(m.cloth.onward, v, u.xy);
    float nol = dot(m.n, l), turned = turned_share(m.cloth.onward, dot(v, l));
    float3 f = threads_eval(m.cloth, m.n, v, l, nol, m.nov, pdf);
    return nol > 0.0f ? (f + loose_eval(m.cloth, turned, nol, m.nov)) / max(mix(turned, pdf, threads), 1e-6f) : float3(0.0f);
}

// One layer alone, for paths that store which one they follow. `pdf` is that of picking the layer and the direction.
float3 brdf_eval_layer(Brdf m, float3 v, float3 l, bool specular, OUT(float) pdf) {
    if (m.hair) {
        float3 f;
        if (specular) f = hair_mirrors(m.n, m.f0, m.alpha, v, l, pdf) * hair_lit(m.nd, v, l);
        else { pdf = hair_spread(m.nd, l); f = m.diffuse * pdf; }
        pdf *= specular ? m.specular_chance : 1.0f - m.specular_chance;
        return f;
    }
    if (m.woven) {
        float3 f;
        if (specular) f = threads_eval(m.cloth, m.n, v, l, dot(m.n, l), m.nov, pdf) * m.gain;
        else f = cloth_under(m, v, l, pdf);
        pdf *= specular ? m.specular_chance : 1.0f - m.specular_chance;
        return f;
    }
    float nol = dot(specular ? m.n : m.nd, l);
    if (specular) {
        if (nol <= 0.0f) { pdf = 0.0f; return float3(0.0f); }
        float3 h = normalize(v + l);
        float noh = saturate(dot(m.n, h)), a2 = m.alpha * m.alpha;
        pdf = m.specular_chance * visible_normal_pdf(a2, noh, m.nov);
        return fresnel(m.f0, dot(v, h)) * m.gain * (ggx_d(a2, noh) * smith_v(a2, nol, m.nov) * nol);
    }
    float under = abs(nol) * INV_PI;
    pdf = (1.0f - m.specular_chance) * (nol > 0.0f ? 1.0f - m.back : m.back) * under;
    return (nol > 0.0f ? m.diffuse * matte_share(m, v, l) : m.through) * under;
}
float3 brdf_direction(Brdf m, float3 v, float3 u, bool specular) {
    if (m.hair && specular) return hair_direction(m.n, m.f0, m.alpha, v, u);
    if (m.woven && specular) return threads_direction(m.cloth, m.n, v, u);
    if (m.woven && u.z >= m.back && u.z - m.back < (1.0f - m.back) * loose_chance(m)) return turned_direction(m.cloth.onward, v, u.xy);
    float3 t, b;
    basis(specular ? m.n : m.nd, t, b);
    if (specular) {
        float3 lv = to_local(v, t, b, m.n);
        lv.z = max(lv.z, 1e-4f);
        float3 h = to_world(sample_visible_normal(normalize(lv), m.alpha, u.xy), t, b, m.n);
        return normalize(2.0f * dot(v, h) * h - v);
    }
    if (m.hair) {
        float z = 2.0f * sqrt(u.x) - 1.0f, r = sqrt(max(1.0f - z * z, 0.0f)), phi = TAU * u.y;
        return to_world(float3(r * cos(phi), r * sin(phi), z), t, b, m.nd);
    }
    float3 l = to_world(sample_cosine(u.xy), t, b, m.nd);
    return u.z < m.back ? l - 2.0f * dot(l, m.nd) * m.nd : l;
}

// Picks a direction. Returns the reflected share over the chance, or zero when there is no light to gather.
float3 brdf_sample(Brdf m, float3 v, float3 u, float pick, OUT(float3) l, OUT(float) pdf, OUT(bool) specular) {
    float3 t, b;
    specular = pick < m.specular_chance;
    if (m.hair || m.woven) {
        l = brdf_direction(m, v, u, specular);
        if (dot(l, l) == 0.0f) { pdf = 0.0f; return l; }
        float3 f = brdf_eval(m, v, l, pdf);
        return pdf > 1e-9f ? f / pdf : float3(0.0f);
    }
    basis(specular ? m.n : m.nd, t, b);
    if (specular) {
        float3 lv = to_local(v, t, b, m.n);
        lv.z = max(lv.z, 1e-4f);
        float3 h = to_world(sample_visible_normal(normalize(lv), m.alpha, u.xy), t, b, m.n);
        l = normalize(2.0f * dot(v, h) * h - v);
        if (dot(m.n, l) <= 0.0f) { pdf = 0.0f; return float3(0.0f); }
    } else {
        l = to_world(sample_cosine(u.xy), t, b, m.nd);
        if (u.z < m.back) l = l - 2.0f * dot(l, m.nd) * m.nd;
    }
    float3 f = brdf_eval(m, v, l, pdf);
    return pdf > 1e-9f ? f / pdf : float3(0.0f);
}
