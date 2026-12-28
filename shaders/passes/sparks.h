// Sparks and embers. Each one is drawn over the finished picture, as the line that it glows along while the shutter is open. So
// they are as sharp as the picture is, and the frames after them keep nothing of them. `pkg/render/effects.blood` has the list.

// A pixel keeps the brightest spark on it: the logarithm of its light in the upper half, and how hot it is below.
#define SPARK_LEAST -8.0f
#define SPARK_STEPS 2700.0f

// Iron that glows, from dark red over orange to nearly white.
float3 spark_color(float heat) { return mix(mix(float3(1.0f, 0.07f, 0.004f), float3(1.0f, 0.22f, 0.02f), saturate(heat * 2.0f)), float3(1.0f, 0.55f, 0.17f), saturate(heat * 2.0f - 1.0f)); }

KERNEL(clear_sparks) { F.sparks_on[px.y * uint(F.size_out.x) + px.x] = 0u; }

// Fire stays as orange as eyes know it, whatever the camera takes for white. What is brighter than this only glows more.
#define SPARK_SHOWN 24.0f

// What sparks add to a pixel of the picture. `exposure` is that of the frame that they were drawn in.
float3 light_of_sparks(FRAME, uint2 px, float exposure) {
    uint x = F.sparks_on[px.y * uint(F.size_out.x) + px.x];
    if (x == 0u) return float3(0.0f);
    return of_fire(F, spark_color(float(x & 0xffu) / 255.0f)) * (exp2(float(x >> 16) / SPARK_STEPS + SPARK_LEAST) / max(exposure, 1e-9f));
}

KERNEL_LINE(draw_sparks) {
    Spark s = F.sparks[px.x];
    float3 head = rain_on_picture(F, float3(s.at)), tail = rain_on_picture(F, float3(s.at) - float3(s.way));
    float z = min(head.z, tail.z);
    if (z < 0.1f) return;
    // One that is thinner than a pixel is drawn as wide as one, and with less light.
    float full = s.wide * F.size_out.y / (2.0f * length(F.camera_up) * head.z), reach = max(full * 0.5f, 0.4f) + 0.6f;
    float light = min(2.5f * exp(5.5f * s.heat) * F.state[0].exposure, SPARK_SHOWN) * s.strength * min(full / reach, 1.0f);
    float2 a = tail.xy, along = head.xy - a, low = min(a, head.xy) - reach, high = max(a, head.xy) + reach;
    if (light < 0.01f || any(high < 0.0f) || any(low >= F.size_out)) return;
    float far_ = length(along);
    float2 way = far_ > 1e-3f ? along / far_ : float2(0.0f, 1.0f);
    bool steep = abs(way.y) >= abs(way.x);
    float across = reach / max(steep ? abs(way.y) : abs(way.x), 0.7f), slope = steep ? way.x / way.y : way.y / way.x;
    int2 from = max(int2(floor(low)), int2(0)), to = min(int2(ceil(high)), int2(F.size_out));
    int first = steep ? from.y : from.x, last = steep ? to.y : to.x, least = steep ? from.x : from.y, most = steep ? to.x : to.y;
    for (int i = first; i < last; i++) {
        float t = float(i) + 0.5f - (steep ? a.y : a.x), end = steep ? along.x : along.y;
        float center = (steep ? a.x : a.y) + clamp(t * slope, min(0.0f, end), max(0.0f, end));
        int begin = max(int(floor(center - across)), least), stop = min(int(ceil(center + across)), most);
        for (int j = begin; j < stop; j++) {
            int2 at = steep ? int2(j, i) : int2(i, j);
            float2 q = float2(at) + 0.5f - a;
            float u = clamp(dot(q, way), 0.0f, far_), cover = sq(saturate(1.0f - dot(q - way * u, q - way * u) / (reach * reach)));
            float here = light * cover * mix(0.25f, 1.0f, far_ > 0.0f ? u / far_ : 1.0f);
            if (here < 0.005f || F.near / max(tex_read(F.depth, uint2(float2(at) * F.detail)).x, 1e-6f) < z * 0.985f) continue;
            uint code = uint(clamp((log2(here) - SPARK_LEAST) * SPARK_STEPS, 1.0f, 65535.0f));
            atomic_most(F.sparks_on[uint(at.y) * uint(F.size_out.x) + uint(at.x)], (code << 16) | uint(saturate(s.heat) * 255.0f));
        }
    }
}
