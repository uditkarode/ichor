// Puts the traces of weather and use on a surface.

#define LEDGE_REACH 1.2f

// How far below a ledge a point of a wall is, up to a limit. Water that drips from the ledge runs down there.
float below_ledge(FRAME, Surface s) {
    Hit h;
    float3 up = float3(0.0f, 1.0f, 0.0f), out_ = normalize(float3(s.ng.x, 0.0f, s.ng.z));
    if (abs(s.ng.y) > 0.5f || !trace_near(F, s.p + out_ * 0.05f, up, LEDGE_REACH, h)) return 1e6f;
    return h.t;
}

// `ledges` is for what the camera sees, since it costs a ray.
void age(FRAME, INOUT(Surface) s, bool ledges) {
    if ((s.flags & MATERIAL_WALL) != 0u) s.diffuse = wall_color(F, s.diffuse, s.p, s.smooth_, s.stone, s.wide, ledges ? below_ledge(F, s) : 1e6f);
    if ((s.flags & MATERIAL_GROUND) != 0u) walk_on(F, s.diffuse, s.roughness, s.p, s.smooth_, s.stone, s.wide, (s.flags & MATERIAL_ROAD) != 0u);
}
