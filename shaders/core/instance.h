struct Instance {
    packed_float3 x, y, z, at;
    uint first_index;
    uint first_vertex;
    uint material;
    // The first of this instance's lights, NO_LIGHT, or UNLISTED for one that glows but gives no light to others.
    uint first_light;
    uint gameTag, gameLayers;
    float dataX, dataY, dataZ, dataW;
};

// Shared by scene hooks and post processing. Sky has no instance.
#define game_tag(F,id) ((id) == 0xffffffffu ? 0u : (F).instances[(id)].gameTag)
#define game_data(F,id) ((id) == 0xffffffffu ? float4(0.0f) : float4((F).instances[(id)].dataX, (F).instances[(id)].dataY, (F).instances[(id)].dataZ, (F).instances[(id)].dataW))
