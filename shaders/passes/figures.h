// Moves the vertices of figures to where their bones are, and to where the bones were for the motion on the image.

struct Turned { float3 p, n, t; };

Turned bend(FRAME, Bent b, uint first_bone) {
    float3 p = F.positions[b.from_];
    Vertex v = F.vertices[b.from_];
    float3 n = unpack_direction(v.normal), t = unpack_direction(v.tangent & 0xfffeffffu);
    Turned r;
    r.p = r.n = r.t = float3(0.0f);
    float sum = 0.0f;
    for (uint k = 0u; k < 4u; k++) {
        float w = float((b.weights >> (k * 8u)) & 255u);
        if (w == 0.0f) continue;
        Placement a = F.bones[first_bone + ((b.joints >> (k * 8u)) & 255u)];
        float3 x = a.x, y = a.y, z = a.z;
        r.p += (x * p.x + y * p.y + z * p.z + float3(a.at)) * w;
        r.n += (x * n.x + y * n.y + z * n.z) * w;
        r.t += (x * t.x + y * t.y + z * t.z) * w;
        sum += w;
    }
    r.p /= max(sum, 1.0f);
    return r;
}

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

// The body that cloth lies on, in the world, where it is at the end of this frame and where it was at its start. Its points begin at push.a, and
// its bones at push.c now and at push.d before.
KERNEL_LINE(bend_solids) {
    SolidRest r = F.solid_rest[push.a + px.x];
    float3 now = on_bones(F, r, push.c);
    float3 before = push.d == push.c ? now : on_bones(F, r, push.d);
    F.solid_points[push.a + px.x].now = packed_float3(now);
    F.solid_points[push.a + px.x].before = packed_float3(before);
}

// The first part gives both destinations. Subtract the figure's
// shift to find its rig, and use its own bones at push.c.
KERNEL_LINE(bend_figures) {
    FigurePart part = F.figure_parts[push.a];
    uint i = part.first + px.x, at = F.first_bent + i;
    Bent b = F.bent[i - push.b];
    Turned now = bend(F, b, push.c);
    // With the same level of detail, the previous vertex is still here.
    // A jump starts at the new pose. A change of level needs the old pose.
    float3 was;
    if (push.d == 0xffffffffu) was = F.positions[at];
    else if (push.d == push.c) was = now.p;
    else was = bend(F, b, push.d).p;
    F.positions_before[part.before + px.x] = packed_float3(was);
    F.positions[at] = packed_float3(now.p);
    F.vertices[at].normal = pack_direction(normalize(now.n));
    F.vertices[at].tangent = (pack_direction(normalize(now.t)) & 0xfffeffffu) | (F.vertices[b.from_].tangent & 0x10000u);
}
