// Hands the light of a frame to a denoiser outside of the engine, and takes it back. Their memory holds one picture after the
// other: light, color, normal, and the clean light, with four half floats for each pixel.
uint cleaned_place(FRAME, uint2 px, uint picture) { return ((picture * uint(F.size.y) + px.y) * uint(F.size.x) + px.x) * 2u; }
void put_cleaned(FRAME, uint2 px, uint picture, float3 c) {
    uint at = cleaned_place(F, px, picture);
    F.cleaned[at] = pack_half2(c.xy);
    F.cleaned[at + 1u] = pack_half2(float2(c.z, 0.0f));
}

KERNEL(give_light) {
    put_cleaned(F, px, 0u, min(tex_read(F.color, px).rgb * F.state[0].exposure, float3(60000.0f)));
    put_cleaned(F, px, 1u, saturate(tex_read(F.diffuse, px).rgb + tex_read(F.specular, px).rgb));
    put_cleaned(F, px, 2u, tex_read(F.normal, px).xyz);
}

// Fog has no noise, so it comes on top after that.
KERNEL(take_light) {
    uint at = cleaned_place(F, px, 3u);
    float3 c = float3(unpack_half2(F.cleaned[at]), unpack_half2(F.cleaned[at + 1u]).x) / F.state[0].exposure;
    float4 fog = tex_read(F.overlay, px);
    tex_write(F.color_out, px, float4(finite_or_zero(c) * (1.0f - fog.a) + fog.rgb, 1.0f));
}
