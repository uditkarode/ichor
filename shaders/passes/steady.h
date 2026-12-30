// The denoiser's picture, averaged over a few frames where nothing moves. What is thinner than a traced pixel comes out a
// little different in each frame, by where inside their pixels the rays went, and leaves rows of dots along thin edges.

#define STEADY_SHARE 0.8f

KERNEL(steady_picture) {
    // Prepare the space that the rays leave for sparks.
    if (F.spark_count > 0u) F.sparks_on[px.y * uint(F.size_out.x) + px.x] = 0u;
    float3 c = tex_read(F.fresh, px).rgb;
    if (F.reset != 0u) { tex_write(F.linear_out, px, float4(c, 1.0f)); return; }
    float2 uv = (float2(px) + 0.5f) / F.size_out;
    int2 mid = int2(uv * F.size), last = int2(F.size) - 1;
    float2 motion = tex_read(F.motion, uint2(min(mid, last))).xy;
    float2 moved = motion * F.size_out;
    float fastest = dot(moved, moved);
    // The fastest can only increase. Above the end of smoothstep the
    // current pixel already has all the weight, whatever is around it.
    if (fastest >= 0.7f * 0.7f) { tex_write(F.linear_out, px, float4(c, 1.0f)); return; }
    for (int i = 0; i < 9; i++) {
        if (i == 4) continue;
        float2 v = tex_read(F.motion, uint2(clamp(mid + int2(i % 3 - 1, i / 3 - 1), int2(0), last))).xy * F.size_out;
        fastest = max(fastest, dot(v, v));
    }
    // What a mirror shows moves on its own.
    // DLSS in paths binds motion itself as shine_motion.
    if ((F.steady_light != 0u || F.denoiser == DENOISER_METALFX) && fastest < 0.7f * 0.7f && tex_read(F.shine, uint2(clamp(mid, int2(0), last))).a > 0.0f) {
        float2 v = tex_read(F.shine_motion, uint2(clamp(mid, int2(0), last))).xy * F.size_out;
        fastest = max(fastest, dot(v, v));
    }
    float share = STEADY_SHARE * (1.0f - smoothstep(0.1f, 0.7f, sqrt(fastest)));
    if (share > 0.0f) {
        // Where light changes, the past may not go beyond what is around now.
        float3 low = c, high = c;
        for (int i = 0; i < 9; i++) {
            if (i == 4) continue;
            float3 x = tex_read(F.fresh, uint2(clamp(int2(px) + int2(i % 3 - 1, i / 3 - 1), int2(0), int2(F.size_out) - 1))).rgb;
            low = min(low, x);
            high = max(high, x);
        }
        // At an exact pixel center the four outer taps have zero weight.
        // Check the projected position since even zero motion can round
        // slightly off center at the edge of a bright light.
        float2 was = uv + motion;
        float3 past;
        if (all(was * F.size_out == float2(px) + 0.5f)) past = max(tex_clamp(F.linear_before, uv).rgb, float3(0.0f));
        else past = past_picture(F, was).rgb;
        c = mix(c, clamp(past, low, high), share);
    }
    tex_write(F.linear_out, px, float4(c, 1.0f));
}
