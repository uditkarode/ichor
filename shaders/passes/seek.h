// Tells what is behind points of the picture, for whoever asks. `push.a` and `push.b` are the first point, and `push.c` and
// `push.d` the steps from one point to the next, in pixels of the picture and as bits.
KERNEL_HOLES(seek) {
    float2 at = float2(asfloat(push.a), asfloat(push.b)) + float2(px) * float2(asfloat(push.c), asfloat(push.d));
    Ray r;
    r.origin = F.camera_position;
    r.dir = camera_direction(F, at, F.size_out);
    r.t_min = 0.0f;
    r.t_max = 1e6f;
    Found found;
    found.p = r.dir;
    found.t = -1.0f;
    found.instance = found.pane = NO_HIT;
    found.normal = found.pad = 0u;
    float gone = 0.0f;
    for (int pane = 0; pane < PANES_SEEN; pane++) {
        Hit h;
        if (!(pane == 0 ? trace_seen(F, holes, r, mask_behind(pane), h) : trace_closest(F, holes, r, mask_behind(pane), h))) break;
        r.t_min = 0.0f;
        float3 p = r.origin + r.dir * h.t, n = hit_normal(F, h);
        if (dot(n, r.dir) > 0.0f) n = -n;
        gone += h.t;
        if ((F.materials[F.instances[h.instance].material].flags & MATERIAL_GLASS) != 0u) {
            if (found.pane == NO_HIT) found.pane = h.instance;
            r.origin = offset_origin(p, -n);
            continue;
        }
        found.p = p;
        found.t = gone;
        found.instance = h.instance;
        found.normal = pack_direction(n);
        break;
    }
    F.found[px.y * FOUND_ACROSS + px.x] = found;
}
