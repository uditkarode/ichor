// A section through the world, as in a drawing of a house without its roof. The camera's own rays begin behind it, and all
// other rays still meet what is cut off, so the light stays that of the whole house.
//
// `section` cuts off all that is on its far side: points `p` with dot(section, p) > section_from. What never moves, such as
// walls, is also cut off above the plane `slope`, which goes down towards the camera, but not below the height `slope_least`.

// How far along a ray it comes out of what is on the far side of a plane.
float leaves_plane(FRAME, float3 dir, float3 way, float from) {
    float over = dot(way, F.camera_position) - from, down = -dot(way, dir);
    return over <= 0.0f ? 0.0f : down > 1e-4f ? over / down : 1e5f;
}
// Whether a hit is on what the section cut off. The ray goes on behind it then.
bool is_cut_off(FRAME, Ray r, Hit h) {
    if (F.slope_least > 9e8f || h.instance >= F.first_mover) return false;
    float sloped = max(leaves_plane(F, r.dir, float3(F.section), F.section_from), leaves_plane(F, r.dir, float3(F.slope), F.slope_from));
    return h.t < min(sloped, leaves_plane(F, r.dir, float3(0.0f, 1.0f, 0.0f), F.slope_least));
}
// Walls have two sides, so this is for some walls behind each other.
#define CUTS_SEEN 12
// What a ray from the camera meets first.
bool trace_seen(FRAME, HOLES, INOUT(Ray) r, uint mask, OUT(Hit) h) {
    r.t_min = leaves_plane(F, r.dir, float3(F.section), F.section_from);
    for (int i = 0; i < CUTS_SEEN; i++) {
        if (!trace_closest(F, holes, r, mask, h)) return false;
        if (!is_cut_off(F, r, h)) return true;
        r.t_min = h.t * 1.00001f + 1e-4f;
    }
    return trace_closest(F, holes, r, mask, h);
}
