// What a texture with holes does to a ray.

// The share of light that a lock of hair stops. The rest finds its way through between the hairs.
#define HAIR_STOPS 0.6f

// The chance that a ray stops where the texture of a material has this alpha. More alpha never makes it smaller. `light` is for
// rays that carry light and do not look for what is seen.
float stop_chance(Material m, float alpha, bool light) {
    if (light && (m.flags & MATERIAL_HAIR) != 0u) alpha *= HAIR_STOPS;
    if ((m.flags & MATERIAL_BLEND) != 0u) return alpha * m.cutoff;
    if ((m.flags & MATERIAL_HAIR) != 0u) return alpha;
    return alpha > m.cutoff ? 1.0f : 0.0f;
}
