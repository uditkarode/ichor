// Puts the copies of a model into the scene. `pkg/render/copies.blood` writes their words, which begin at `push.a`: where the
// copies go in `instances`, the parts of the model, where these are there, its structures, where the copies go among those of the
// scene, and how many copies were there in the last frame. For each structure follow its first part, its mask and its number.
// Before these are how far the copies lean in the wind, in tenths of a meter from where on and up to where they are drawn, and whether
// they are trees.
// Word 11 is the stride. Eight words hold a position, quaternion and scale.
// Sixteen add the other two scales, tag, layers and four custom floats.
#define FLOCK_WORDS 36u
#define COPY_WORDS 8u
// A copy that gets farther than so many meters in a frame was put there.
#define COPY_PUT 3.0f
// Rays test the boxes of hidden things too, so those have next to no size. As in `pkg/render/world.blood`.
#define HIDDEN_SIZE (1.0f / 8192.0f)

struct Turn { float3 x, y, z, at; };
float3 turned(Turn t, float3 v) { return t.x * v.x + t.y * v.y + t.z * v.z; }

KERNEL_LINE(place_copies) {
    DEVICE_PTR(uint) head = F.copy_words + push.a;
    DEVICE_PTR(uint) own = head + FLOCK_WORDS + px.x * head[11];
    float4 q = float4(asfloat(own[3]), asfloat(own[4]), asfloat(own[5]), asfloat(own[6]));
    float3 size = float3(asfloat(own[7]));
    if (head[11] == 16u) size.yz = float2(asfloat(own[8]), asfloat(own[9]));
    float l = length(q);
    bool shown = all(size > 1e-6f) && l > 1e-6f;
    if (shown) q /= l;
    else { q = float4(0.0f, 0.0f, 0.0f, 1.0f); size = float3(1.0f); }
    Turn t;
    t.x = float3(1.0f - 2.0f * (q.y * q.y + q.z * q.z), 2.0f * (q.x * q.y + q.w * q.z), 2.0f * (q.x * q.z - q.w * q.y)) * size.x;
    t.y = float3(2.0f * (q.x * q.y - q.w * q.z), 1.0f - 2.0f * (q.x * q.x + q.z * q.z), 2.0f * (q.y * q.z + q.w * q.x)) * size.y;
    t.z = float3(2.0f * (q.x * q.z + q.w * q.y), 2.0f * (q.y * q.z - q.w * q.x), 1.0f - 2.0f * (q.x * q.x + q.y * q.y)) * size.z;
    t.at = float3(asfloat(own[0]), asfloat(own[1]), asfloat(own[2]));

    // Plants lean with the gusts, which run over the land with the wind, and each one shivers on its own: grass fast, and trees,
    // which are heavy, slowly.
    float sway = asfloat(head[6]);
    if (sway > 0.0f) {
        float2 go = t.at.xz - F.wind_way.xz;
        bool heavy = head[8] != 0u;
        float4 gust = noise4(float3(go * (heavy ? 0.04f : 0.14f), 3.0f)), shiver = noise4(float3(t.at.xz * 3.7f, F.time * (heavy ? 0.45f : 1.9f)));
        float2 lean = F.wind.xz * (sway * (0.25f + 1.6f * gust.x * gust.x)) + (shiver.xy - 0.5f) * (sway * (heavy ? 0.5f : 0.9f) * min(length(F.wind.xz), 5.0f) * (0.4f + gust.y));
        t.x.xz += lean * t.x.y;
        t.y.xz += lean * t.y.y;
        t.z.xz += lean * t.z.y;
    }
    // One detail takes the place of another at a distance that differs from plant to plant.
    if (head[7] != 0u) {
        float away = distance(t.at, float3(F.camera_position)), mine = 1.0f - 0.22f * dice4(hash1(asuint(own[0]) ^ hash1(asuint(own[2])))).x;
        float near = float(head[7] & 0xffffu) * 0.1f * mine, far_ = float(head[7] >> 16) * 0.1f * mine;
        shown = shown && away >= near && (far_ <= 0.0f || away < far_);
    }

#ifdef RASTER
    if (!shown) {
#ifdef GAME_CAPTURES
        for (uint k = 0u; k < head[1]; k++) {
            Instance hidden = F.instances[head[2] + k];
            hidden.gameLayers = 0u;
            F.instances[head[0] + px.x * head[1] + k] = hidden;
        }
#endif
        if (F.occlusion != 0u) F.copy_words[head[9] + 10u * head[1] + 2u * constants.width + px.x] = 0u;
        return;
    }
    // Bound the rotated model, including shear from wind.
    float radius = asfloat(head[10]) * length(float3(length(t.x), length(t.y), length(t.z)));
    bool visible = visible_copy(F, head, t.at, radius, px.x, constants.width);
#ifndef GAME_CAPTURES
    if (!visible) return;
#endif
#endif
    uint first = head[0] + px.x * head[1];
    for (uint k = 0u; k < head[1]; k++) {
        Instance was = F.instances[first + k], now = F.instances[head[2] + k];
        now.x = packed_float3(turned(t, float3(now.x)));
        now.y = packed_float3(turned(t, float3(now.y)));
        now.z = packed_float3(turned(t, float3(now.z)));
        now.at = packed_float3(turned(t, float3(now.at)) + t.at);
#ifndef RASTER
        if (px.x >= head[5] || distance(float3(was.at), float3(now.at)) > COPY_PUT) was = now;
        Placement before;
        before.x = was.x;
        before.y = was.y;
        before.z = was.z;
        before.at = was.at;
        F.placements_before[first + k - F.first_mover] = before;
        F.first_facet[first + k] = F.first_facet[head[2] + k];
#endif
        if (head[11] == 16u) {
            now.gameTag = uint(asfloat(own[10]));
            now.gameLayers = uint(asfloat(own[11]));
            now.dataX = asfloat(own[12]); now.dataY = asfloat(own[13]);
            now.dataZ = asfloat(own[14]); now.dataW = asfloat(own[15]);
        }
        F.instances[first + k] = now;
    }
#ifndef RASTER
    for (uint s = 0u; s < head[3]; s++) {
        uint to = head[4] + px.x * head[3] + s;
        DEVICE_PTR(uint) structure = head + 12u + s * 4u;
        F.groups[to] = first + structure[0];
        Placed p;
        // Thousands of hidden copies can have the same place.
        float box = shown ? 1.0f : HIDDEN_SIZE;
        p.place.x = packed_float3(t.x * box);
        p.place.y = packed_float3(t.y * box);
        p.place.z = packed_float3(t.z * box);
        p.place.at = packed_float3(t.at);
        p.options = p.offset = 0u;
        p.mask = shown ? structure[1] : 0u;
        p.structure = structure[2];
        F.placements[to] = p;
    }
#endif
}
