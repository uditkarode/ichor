// What a game shows in front of the finished picture: boxes, letters and pictures, blended in the numbers of the screen as
// browsers do it. `pkg/interface/paint.blood` does the same without a graphics card.

#define SCREEN_TILE 16u
// The dispatch has a square of threads for each tile, and so many of them in a row.
#define SCREEN_TILES 128u
#define SCREEN_GROUPS 7

// 0xRRGGBBAA as a color that is multiplied by its opacity.
float4 screen_ink(uint c) {
    float a = float(c & 255u) / 255.0f;
    return float4(float3(float(c >> 24u), float((c >> 16u) & 255u), float((c >> 8u) & 255u)) / 255.0f * a, a);
}

// The share of the pixel around `p` that is in a rectangle with round corners, `inset` smaller on each side.
float screen_cover(float2 p, ScreenShape s, float inset) {
    float2 from = float2(s.from_) + inset, to = float2(s.to) - inset;
    float2 in_ = saturate(min(p + 0.5f, to) - max(p - 0.5f, from));
    float all = in_.x * in_.y, radius = max(s.radius - inset, 0.0f);
    float2 q = radius - min(p - from, to - p);
    return q.x > 0.0f && q.y > 0.0f ? min(all, saturate(radius - length(q) + 0.5f)) : all;
}

// What a shape puts on the pixel around `p`.
float4 screen_shape(FRAME, ScreenShape s, float2 p) {
    float4 c;
    if (s.kind == SCREEN_LETTER) {
        if (any(p < float2(s.from_)) || any(p >= float2(s.to))) return float4(0.0f);
        uint2 in_ = uint2(p - float2(s.from_));
        uint at = s.data + in_.y * s.across + in_.x;
        c = screen_ink(s.color) * (float((F.screen_letters[at >> 2u] >> ((at & 3u) * 8u)) & 255u) / 255.0f);
    } else {
        float all = screen_cover(p, s, 0.0f);
        if (all <= 0.0f) return float4(0.0f);
        if (s.kind == SCREEN_PICTURE) {
            TEXTURE t = F.screen_pictures[s.data].t;
            float2 size = float2(s.to) - float2(s.from_), smaller = tex_size(t) / size;
            c = tex_clamp_lod(t, (p - float2(s.from_)) / size, log2(max(max(smaller.x, smaller.y), 1.0f))) * (all * s.edge);
            // A tint, which is without color where nobody asked for one.
            if (s.color != 0u) c *= screen_ink(s.color);
        } else {
            float4 fill = screen_ink(s.color), edge = screen_ink(s.edge_color);
            float inside = s.edge > 0.0f ? min(screen_cover(p, s, s.edge), all) : all;
            c = fill * inside + (edge + fill * (1.0f - edge.a)) * (all - inside);
        }
    }
    return s.clip == 0u ? c : c * screen_cover(p, F.screen_shapes[s.clip], 0.0f);
}

// Blends all that is in a tile over picture `push.a`. There are `push.b` tiles, from tile `push.c` on.
KERNEL(lay_interface) {
    uint2 cell = px / SCREEN_TILE;
    uint tile = cell.y * SCREEN_TILES + cell.x;
    if (tile >= push.b) return;
    ScreenTile t = F.screen_tiles[push.c + tile];
    uint2 at = uint2(t.x, t.y) * SCREEN_TILE + px % SCREEN_TILE;
    if (any(at >= uint2(F.size_out))) return;
    float2 p = float2(at) + 0.5f;
    float4 c = float4(0.0f), below[SCREEN_GROUPS];
    uint deep = 0u;
    for (uint i = 0u; i < t.count; i++) {
        ScreenShape s = F.screen_shapes[F.screen_marks[t.first + i]];
        if (s.kind == SCREEN_GROUP) {
            below[deep++] = c;
            c = float4(0.0f);
        } else if (s.kind == SCREEN_END) {
            c *= s.edge;
            c += below[--deep] * (1.0f - c.a);
        } else {
            float4 top = screen_shape(F, s, p);
            c = top + c * (1.0f - top.a);
        }
    }
    if (c.a <= 0.0f) return;
    tex_write(F.screen_images[push.a].t, at, float4(c.rgb + tex_read(F.screen_images[push.a].t, at).rgb * (1.0f - c.a), 1.0f));
}

// Copies picture `push.a` to picture `push.b`.
KERNEL(copy_picture) { tex_write(F.screen_images[push.b].t, px, tex_read(F.screen_images[push.a].t, px)); }

// The middle of the picture as `Renderer.small` gives it, one word for each pixel. Each is the average of sixteen places.
#define SMALL_SIZE float2(320.0f, 180.0f)
KERNEL(take_small) {
    float2 size = float2(F.size_out);
    float cell = min(size.x / SMALL_SIZE.x, size.y / SMALL_SIZE.y);
    float2 from = (size - SMALL_SIZE * cell) * 0.5f;
    float3 sum = float3(0.0f);
    for (uint i = 0u; i < 16u; i++) sum += tex_read(F.display_now, uint2(from + (float2(px) + (float2(float(i % 4u), float(i / 4u)) + 0.5f) * 0.25f) * cell)).rgb;
    uint3 c = uint3(saturate(sum / 16.0f) * 255.0f + 0.5f);
    F.small_words[px.y * 320u + px.x] = c.r | (c.g << 8u) | (c.b << 16u) | 0xff000000u;
}
