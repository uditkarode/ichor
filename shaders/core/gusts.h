// Waves of gusts: how fast each turns towards east and south, and its share. As in `pkg/scene/wind.blood`.
float gust(FRAME, float3 p) {
    const float3 waves[6] = { float3(0.1622f, 0.0502f, 0.26f), float3(-0.2470f, 0.1168f, 0.20f), float3(0.1696f, -0.4155f, 0.16f), float3(0.2723f, 0.7367f, 0.12f), float3(-1.2417f, -0.6386f, 0.08f), float3(2.3314f, -0.6361f, 0.05f) };
    float3 q = p - F.wind_way;
    float sum = 1.0f;
    for (int i = 0; i < 6; i++) {
        float turns = length(waves[i].xy);
        sum += waves[i].z * sin(dot(waves[i].xy, q.xz) + 0.3f * turns * p.y - 0.5f * F.time * sqrt(turns) + 1.7f * float(i));
    }
    return sum;
}
