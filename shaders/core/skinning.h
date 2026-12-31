float3 on_bones(FRAME, SolidRest r, uint first_bone) {
    float3 p = r.p, out_ = float3(0.0f);
    float sum = 0.0f;
    for (uint k = 0u; k < 4u; k++) {
        float w = float((r.weights >> (k * 8u)) & 255u);
        if (w == 0.0f) continue;
        Placement a = F.bones[first_bone + ((r.joints >> (k * 8u)) & 255u)];
        float3 x = a.x, y = a.y, z = a.z;
        out_ += (x * p.x + y * p.y + z * p.z + float3(a.at)) * w;
        sum += w;
    }
    return out_ / max(sum, 1.0f);
}
