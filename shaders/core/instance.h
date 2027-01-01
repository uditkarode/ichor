struct Instance {
    packed_float3 x, y, z, at;
    uint first_index;
    uint first_vertex;
    uint material;
    // The first of this instance's lights, NO_LIGHT, or UNLISTED for one that glows but gives no light to others.
    uint first_light;
};
