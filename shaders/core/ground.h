// What feet, wheels and dirt do to streets and pavements.

#define SOIL float3(0.070f, 0.058f, 0.043f)
#define SAND float3(0.34f, 0.29f, 0.22f)

// Meters to the nearest curb, wall or post: see `pkg/scene/edges.blood`.
float edge_distance(FRAME, float3 p) { return 4.0f * tex_clamp(F.textures[F.edges_map].t, (p.xz - F.edges.xy) * F.edges.z).r; }

// Round spots, at most one for each unit of `p`: how much of one is at `p`. `least` and `most` are their radii.
float spots(float2 p, float share, float least, float most, float soft) {
    float2 cell = floor(p);
    float4 dice = dice4(hash1(uint(int(cell.x)) * 73856093u ^ uint(int(cell.y)) * 19349663u));
    float radius = mix(least, most, dice.z * dice.z);
    float2 middle = most + (1.0f - 2.0f * most) * dice.xy;
    return dice.w < share ? 1.0f - smoothstep(1.0f - soft, 1.0f + soft, length(p - cell - middle) / radius) : 0.0f;
}

// The color and the roughness of the ground at `p`. Wheels leave their tracks on a `road`, as far from its curbs as cars drive.
void walk_on(FRAME, INOUT(float3) c, INOUT(float) rough, float3 p, float3 n, Stone stone, float wide, bool road) {
    float4 broad = noise4(p * 0.45f), patchy = noise4(p * 2.3f + 11.0f), fine = noise4(p * 13.0f + 5.0f), grit = float4(0.5f);
    broad = mix(float4(0.5f), broad, shown(2.2f, wide));
    patchy = mix(float4(0.5f), patchy, shown(0.43f, wide));
    fine = mix(float4(0.5f), fine, shown(0.07f, wide));
    float grainy = shown(0.005f, wide), gum = shown(0.02f, wide);
    if (grainy > 0.0f) grit = mix(grit, noise4(p * 230.0f), grainy);
    if (gum > 0.0f) gum *= spots(p.xz / 0.37f, 0.3f, 0.02f, 0.055f, 0.15f);
    float near_ = shown(0.12f, wide), edge = n.y > 0.7f ? edge_distance(F, p) : 1.0f, solid = 1.0f - stone.joint;

    // Each stone has a shade of its own. Most are gray with a trace of brown.
    c = mix(c, luminance(c) * float3(1.03f, 1.0f, 0.95f), 0.45f);
    c *= 1.0f + 0.30f * (broad.x - 0.5f) + 0.26f * (patchy.x - 0.5f) + 0.20f * (fine.x - 0.5f) + 0.36f * near_ * solid * (stone.dice.x - 0.5f);
    c *= mix(float3(1.07f, 1.0f, 0.91f), float3(0.95f, 1.0f, 1.07f), saturate(0.5f + 0.5f * (broad.y - 0.5f) + 0.8f * near_ * (stone.dice.y - 0.5f)));

    // Feet and wheels keep clear of the edges and polish what they pass over, most where all of them pass.
    float worn = smoothstep(0.3f, 1.0f, edge) * solid * (0.4f + 0.8f * patchy.y), track = road ? exp(-sq((edge - 1.35f) / 0.32f)) * (0.4f + 0.9f * broad.z) : 0.0f;
    c *= 1.0f + 0.10f * worn - 0.16f * track;
    rough = max(rough - 0.10f * worn - 0.08f * track, 0.25f);

    // Drops of oil and old chewing gum.
    float2 bent = p.xz + 0.10f * (patchy.zw - 0.5f) + 0.03f * (fine.zw - 0.5f);
    c *= 1.0f - 0.38f * spots(bent / 1.7f, 0.35f, 0.03f, 0.13f, 0.6f) - 0.45f * gum;

    // Dirt fills the joints and gathers along edges, with sand on top of it.
    float dirt = stone.joint * (0.25f + 0.65f * patchy.z) + 0.24f * smoothstep(0.45f, 0.85f, 0.5f * broad.z + 0.3f * patchy.z + 0.2f * fine.y);
    dirt += 0.45f * exp(-edge / 0.05f) + exp(-edge / 0.20f) * (0.10f + 0.45f * patchy.w * fine.z);
    c = mix(c, SOIL, saturate(dirt));
    c = mix(c, SAND, 0.30f * exp(-edge / 0.5f) * smoothstep(0.35f, 0.8f, 0.6f * patchy.y + 0.4f * fine.w));
    c *= 1.0f + 0.55f * (grit.x - 0.5f);
    c = mix(c, SAND, 0.55f * smoothstep(0.70f, 0.85f, grit.y) * (0.25f + 0.75f * exp(-edge / 0.4f)));
}
