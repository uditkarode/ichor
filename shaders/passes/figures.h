// Moves the vertices of figures to where their bones are, and keeps where they were for the motion on the image.
KERNEL_LINE(bend_figures) {
    Bent b = F.bent[px.x];
    uint at = F.first_bent + px.x;
    float3 p = F.positions[b.from_];
    Vertex v = F.vertices[b.from_];
    float3 n = unpack_direction(v.normal), t = unpack_direction(v.tangent & 0xfffeffffu);
    float3 to = float3(0.0f), nn = float3(0.0f), tt = float3(0.0f);
    float sum = 0.0f;
    for (uint k = 0u; k < 4u; k++) {
        float w = float((b.weights >> (k * 8u)) & 255u);
        if (w == 0.0f) continue;
        Placement a = F.bones[b.first_bone + ((b.joints >> (k * 8u)) & 255u)];
        float3 x = a.x, y = a.y, z = a.z;
        to += (x * p.x + y * p.y + z * p.z + float3(a.at)) * w;
        nn += (x * n.x + y * n.y + z * n.z) * w;
        tt += (x * t.x + y * t.y + z * t.z) * w;
        sum += w;
    }
    F.positions_before[px.x] = F.positions[at];
    F.positions[at] = packed_float3(to / max(sum, 1.0f));
    F.vertices[at].normal = pack_direction(normalize(nn));
    F.vertices[at].tangent = (pack_direction(normalize(tt)) & 0xfffeffffu) | (v.tangent & 0x10000u);
}
