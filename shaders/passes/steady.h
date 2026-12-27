// The denoiser's picture, averaged over a few frames where nothing moves. What is thinner than a traced pixel comes out a
// little different in each frame, by where inside their pixels the rays went, and leaves rows of dots along thin edges.

#define STEADY_SHARE 0.8f

KERNEL(steady_picture) {
    float3 c = tex_read(F.fresh, px).rgb;
    float2 uv = (float2(px) + 0.5f) / F.size_out;
    int2 mid = int2(uv * F.size), last = int2(F.size) - 1;
    float fastest = 0.0f;
    for (int i = 0; i < 9; i++) {
        float2 v = tex_read(F.motion, uint2(clamp(mid + int2(i % 3 - 1, i / 3 - 1), int2(0), last))).xy * F.size_out;
        fastest = max(fastest, dot(v, v));
    }
    // What a mirror shows moves on its own.
    if (tex_read(F.shine, uint2(clamp(mid, int2(0), last))).a > 0.0f) {
        float2 v = tex_read(F.shine_motion, uint2(clamp(mid, int2(0), last))).xy * F.size_out;
        fastest = max(fastest, dot(v, v));
    }
    float share = F.reset != 0u ? 0.0f : STEADY_SHARE * (1.0f - smoothstep(0.1f, 0.7f, sqrt(fastest)));
    if (share > 0.0f) {
        // Where light changes, the past may not go beyond what is around now.
        float3 low = c, high = c;
        for (int i = 0; i < 9; i++) {
            float3 x = tex_read(F.fresh, uint2(clamp(int2(px) + int2(i % 3 - 1, i / 3 - 1), int2(0), int2(F.size_out) - 1))).rgb;
            low = min(low, x);
            high = max(high, x);
        }
        c = mix(c, clamp(past_picture(F, uv + tex_read(F.motion, uint2(min(mid, last))).xy).rgb, low, high), share);
    }
    tex_write(F.linear_out, px, float4(c, 1.0f));
}
