// The frame for a game pass contains only the inputs it asked for.
float3 camera_ray(FRAME, float2 uv) {
    return F.forward + (2.0f * uv.x - 1.0f) * F.right + (1.0f - 2.0f * uv.y) * F.up;
}

uint2 input_pixel(float2 uv, float2 size) {
    return uint2(clamp(uv * size, float2(0.0f), size - 1.0f));
}

#ifdef GAME_DEPTH
float depth_at(FRAME, float2 uv) {
    float d = tex_read(F.in_depth, input_pixel(uv, tex_size(F.in_depth))).x;
    return F.near_plane / max(1e-7f, F.raster != 0u ? 1.0f - d : d);
}

float3 world_at(FRAME, float2 uv) {
    return F.eye + depth_at(F, uv) * camera_ray(F, uv);
}
#endif

#ifdef GAME_IDS
uint instance_at(FRAME, float2 uv) {
    uint2 p = input_pixel(uv, F.scene_size);
    if (F.raster != 0u) {
        uint4 b = uint4(tex_read(F.ids, p) * 255.0f + 0.5f);
        return (b.x | (b.y << 8) | (b.z << 16) | (b.w << 24)) - 1u;
    }
    // Seen, LitPoint and PathPoint preserve the first word through shading.
    uint id = F.hits[5u * (p.y * uint(F.scene_size.x) + p.x)];
    return id == 0xffffffffu ? id : id & 0x7fffffffu;
}

uint material_at(FRAME, float2 uv) {
    uint id = instance_at(F, uv);
    return id == 0xffffffffu ? id : F.instances[id].material;
}
#endif
