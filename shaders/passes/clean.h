// Hands light to a denoiser outside of the engine, and takes it back: that of a frame, or that of a photo. Their memory holds one
// picture after the other: light, color, normal, and the clean light, with four half floats for each pixel.
void put_cleaned(FRAME, float2 size, uint2 px, uint picture, float3 c) {
    uint at = cleaned_place(size, px, picture);
    F.cleaned[at] = pack_half2(c.xy);
    F.cleaned[at + 1u] = pack_half2(float2(c.z, 0.0f));
}
void put_light(FRAME, float2 size, uint2 px, float3 light) { put_cleaned(F, size, px, 0u, min(light * F.state[0].exposure, float3(60000.0f))); }
float3 clean_light(FRAME, float2 size, uint2 px) {
    uint at = cleaned_place(size, px, 3u);
    return finite_or_zero(float3(unpack_half2(F.cleaned[at]), unpack_half2(F.cleaned[at + 1u]).x) / F.state[0].exposure);
}

// Match the RGBA16F images that shade used to hand to a second pass.
// Storage can round to nearest or truncate. Normal.w goes through the
// same conversion in primary and is unused by the cleaner.
float truncate_half(float x) {
    // Below the smallest normal half, steps have a fixed width of 2^-24.
    if (abs(x) < 1.0f / 16384.0f) return trunc(x * 16777216.0f) / 16777216.0f;
    return asfloat(asuint(clamp(x, -65504.0f, 65504.0f)) & 0xffffe000u);
}
float3 guide_half(float3 c, float probe) {
    if (probe > 1.0f) return float3(unpack_half2(pack_half2(c.xy)), unpack_half2(pack_half2(c.zz)).x);
    return float3(truncate_half(c.x), truncate_half(c.y), truncate_half(c.z));
}

// Fog has no noise, so it comes on top after that.
KERNEL(take_light) {
    float4 fog = overlay_at(F, px);
    tex_write(F.color_out, px, float4(clean_light(F, F.size, px) * (1.0f - fog.a) + fog.rgb, 1.0f));
}

KERNEL(give_photo) {
    float4 c = tex_read(F.accumulated, px);
    uint a = cleaned_place(F.size_out, px, 0u), b = cleaned_place(F.size_out, px, 1u), n = cleaned_place(F.size_out, px, 2u);
    // Each thread consumes its own six sums before replacing them.
    float3 color = float3(asfloat(F.guides[a]), asfloat(F.guides[a + 1u]), asfloat(F.guides[b]));
    float3 normal = float3(asfloat(F.guides[b + 1u]), asfloat(F.guides[n]), asfloat(F.guides[n + 1u]));
    put_cleaned(F, F.size_out, px, 2u, normal / max(c.a, 1.0f));
    put_cleaned(F, F.size_out, px, 1u, color / max(c.a, 1.0f));
    put_light(F, F.size_out, px, c.rgb / max(c.a, 1.0f));
}
KERNEL(take_photo) { tex_write(F.linear_out, px, float4(clean_light(F, F.size_out, px), 1.0f)); }
