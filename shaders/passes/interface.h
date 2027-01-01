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

// Offsets in a packed brush, as written by Reader.read_effect in pkg/interface/list.blood.
#define UI_WORD(k) F.screen_marks[fx + (k)]
#define UI_FLOAT(k) asfloat(UI_WORD(k))
#define UI_PAIR(k) float2(UI_FLOAT(k), UI_FLOAT((k) + 1u))
float2 screen_local(ScreenShape s, float2 p) {
    return float2(s.axis_x) * p.x + float2(s.axis_y) * p.y + float2(s.offset_);
}
float2 screen_uv(FRAME, uint fx, float2 p) {
    float2 q = UI_PAIR(2u) * p.x + UI_PAIR(4u) * p.y + UI_PAIR(6u);
    return (q - UI_PAIR(8u)) / max(UI_PAIR(10u), float2(0.0001f));
}

float screen_mask(FRAME, uint fx, float2 p) {
    uint count = UI_WORD(12u), mask = UI_WORD(13u);
    if (count == 0u && mask == 0u) return 1.0f;
    float2 uv = screen_uv(F, fx, p);
    float alpha = 1.0f;
    if (count > 0u) {
        float2 size = UI_PAIR(10u), a = (UI_PAIR(26u + count * 2u) - uv) * size;
        float dist = 1.0f;
        bool inside = false;
        for (uint j = 0u; j < count; j++) {
            float2 b = (UI_PAIR(28u + j * 2u) - uv) * size, d = b - a;
            if ((a.y > 0.0f) != (b.y > 0.0f) && a.x - a.y * d.x / d.y > 0.0f) inside = !inside;
            float t = saturate(-dot(a, d) / max(1.0e-8f, dot(d, d)));
            dist = min(dist, length(a + t * d));
            a = b;
        }
        alpha = saturate(inside ? 0.5f + dist : 0.5f - dist);
    }
    if (mask == 0u) return alpha;
    if (any(uv < float2(0.0f)) || any(uv >= float2(1.0f))) return 0.0f;
    return alpha * tex_clamp_lod(F.screen_pictures[mask - 1u].t, uv, 0.0f).a;
}

float4 screen_program(FRAME, uint fx, float4 c, float2 uv) {
    uint count = UI_WORD(27u);
    if (c.a <= 0.0f || count == 0u) return c;
    float r[9] = {c.r / c.a, c.g / c.a, c.b / c.a, c.a, uv.x, uv.y, UI_FLOAT(17u), 0.0f, 0.0f};
    uint k = 28u + 2u * UI_WORD(12u);
    for (uint j = 0u; j < count; j++, k += 6u) {
        uint op = UI_WORD(k), to = UI_WORD(k + 1u), l = UI_WORD(k + 2u), h = UI_WORD(k + 4u);
        float a = l == 8u ? UI_FLOAT(k + 3u) : r[l], b = h == 8u ? UI_FLOAT(k + 5u) : r[h];
        float x = op == 0u ? a + b : op == 1u ? a - b : op == 2u ? a * b : op == 3u ? min(a,b) :
            op == 4u ? max(a,b) : op == 5u ? sin(a) : op == 6u ? (a >= b ? 1.0f : 0.0f) : a - floor(a);
        r[to] = clamp(x, -100000.0f, 100000.0f);
    }
    return float4(saturate(float3(r[0],r[1],r[2])), 1.0f) * saturate(r[3]);
}

float screen_letter(FRAME, ScreenShape s, int2 q) {
    if (any(q < int2(0)) || any(q >= int2(float2(s.to) - float2(s.from_)))) return 0.0f;
    uint at = s.data + uint(q.y) * s.across + uint(q.x);
    return float((F.screen_letters[at >> 2u] >> ((at & 3u) * 8u)) & 255u) / 255.0f;
}
float screen_glyph(FRAME, ScreenShape s, float2 p) {
    float2 v = p - float2(s.from_) - 0.5f, d = v - floor(v);
    if (any(v <= float2(-1.0f)) || any(v >= float2(s.to) - float2(s.from_))) return 0.0f;
    int2 q = int2(floor(v));
    float a = screen_letter(F, s, q);
    if (all(d == float2(0.0f))) return a;
    return mix(mix(a, screen_letter(F, s, q + int2(1,0)), d.x),
        mix(screen_letter(F, s, q + int2(0,1)), screen_letter(F, s, q + int2(1,1)), d.x), d.y);
}

SHARED_CONST float2 screen_taps[8] = {float2(1,0), float2(.707f,.707f), float2(0,1), float2(-.707f,.707f),
    float2(-1,0), float2(-.707f,-.707f), float2(0,-1), float2(.707f,-.707f)};

float4 screen_sample(FRAME, ScreenShape s, float2 p, float4 fill) {
    if (s.kind == SCREEN_LETTER) {
        float alpha = screen_glyph(F, s, p);
        float4 c = fill * alpha;
        uint fx = s.fx;
        if (fx == 0u) return c;
        float width = UI_FLOAT(22u);
        if (width > 0.0f && alpha < 1.0f) {
            float rim = alpha;
            for (uint i = 0u; i < 8u; i++) rim = max(rim, screen_glyph(F, s, p + screen_taps[i] * width));
            c += screen_ink(UI_WORD(23u)) * (rim * fill.a * (1.0f - c.a));
        }
        if (UI_WORD(24u) != 0u) c += screen_ink(UI_WORD(24u)) * (screen_glyph(F, s, p - UI_PAIR(25u)) * fill.a * (1.0f - c.a));
        return c;
    }
    float cover = screen_cover(p, s, 0.0f);
    if (cover <= 0.0f) return float4(0.0f);
    if (s.kind == SCREEN_PICTURE) {
        TEXTURE t = F.screen_pictures[s.data].t;
        float2 size = float2(s.to) - float2(s.from_), smaller = tex_size(t) / size;
        float4 c = tex_clamp_lod(t, (p - float2(s.from_)) / size, log2(max(max(smaller.x, smaller.y), 1.0f))) * (cover * s.edge);
        return s.color != 0u ? c * fill : c;
    }
    float4 edge = screen_ink(s.edge_color);
    float inside = s.edge > 0.0f ? min(screen_cover(p, s, s.edge), cover) : cover;
    return fill * inside + (edge + fill * (1.0f - edge.a)) * (cover - inside);
}

float4 screen_shape(FRAME, ScreenShape s, float2 p) {
    float alpha = 1.0f;
    for (uint k = s.clip; k != 0u;) {
        ScreenShape w = F.screen_shapes[k];
        alpha *= screen_cover(screen_local(w, p), w, 0.0f);
        k = w.clip;
    }
    float4 fill = screen_ink(s.color);
    uint fx = s.fx;
    if (alpha <= 0.0f) return float4(0.0f);
    if (fx == 0u) return screen_sample(F, s, screen_local(s, p), fill) * alpha;
    for (uint j = fx; j != 0u; j = F.screen_marks[j + 1u]) {
        alpha *= screen_mask(F, j, p);
        if (alpha == 0.0f) return float4(0.0f);
    }
    float2 q = screen_local(s, p), uv = screen_uv(F, fx, p);
    if (UI_FLOAT(16u) != 0.0f) q.x += UI_FLOAT(16u) * sin(uv.y * 25.132741f + UI_FLOAT(17u));
    if (UI_WORD(18u) != 0u || UI_WORD(19u) != 0u) {
        float2 dir = UI_PAIR(20u);
        fill = mix(screen_ink(UI_WORD(18u)), screen_ink(UI_WORD(19u)), saturate(0.5f + dot(uv - 0.5f, dir) / (abs(dir.x) + abs(dir.y)))) * fill.a;
    }
    float4 c = screen_sample(F, s, q, fill);
    float blur = UI_FLOAT(14u), cell = UI_FLOAT(15u);
    if (blur > 0.0f) {
        c *= 4.0f;
        for (uint t = 0u; t < 8u; t++) c += screen_sample(F, s, q + screen_taps[t] * blur, fill);
        c /= 12.0f;
    }
    if (cell > 0.0f) alpha *= saturate((0.42f - length(q / cell - floor(q / cell) - 0.5f)) * cell + 0.5f);
    return screen_program(F, fx, c, uv) * alpha;
}
#undef UI_WORD
#undef UI_FLOAT
#undef UI_PAIR

float4 screen_composite(float4 c, float4 b, uint mode) {
    if (mode == 0u) return c + b * (1.0f - c.a);
    if (mode == 1u) return saturate(c + b);
    float3 rgb = mode == 2u ? c.rgb * b.rgb + c.rgb * (1.0f - b.a) + b.rgb * (1.0f - c.a) : c.rgb + b.rgb - c.rgb * b.rgb;
    return float4(rgb, c.a + (1.0f - c.a) * b.a);
}

// Blends all that is in a tile over picture `push.a`. There are `push.b` tiles, from tile `push.c` on.
KERNEL(lay_interface) {
    uint2 cell = px / SCREEN_TILE;
    uint tile = cell.y * SCREEN_TILES + cell.x;
    if (tile >= push.b) return;
    ScreenTile t = F.screen_tiles[push.c + tile];
    uint2 local_pixel = px % SCREEN_TILE;
    uint2 at = (uint2(t.x, t.y) & 65535u) * SCREEN_TILE + local_pixel;
    if (any(at >= uint2(F.size_out))) return;
    float2 p = float2(at) + 0.5f;
    float4 c = float4(0.0f), below[SCREEN_GROUPS];
    uint deep = 0u, start = 0u;
    uint layers = t.y >> 16u;
    uint slot = (t.x >> 16u) * SCREEN_TILE * SCREEN_TILE + local_pixel.y * SCREEN_TILE + local_pixel.x;
    if (push.d == 2u && layers != 0u) {
        uint bg = F.screen_background[slot];
        c = float4(bg >> 24u, (bg >> 16u) & 255u, (bg >> 8u) & 255u, bg & 255u) / 255.0f;
        start = layers;
    }
    for (uint i = start; i < t.count; i++) {
        ScreenShape s = F.screen_shapes[F.screen_marks[t.first + i]];
        if (s.kind == SCREEN_GROUP) {
            below[deep++] = c;
            c = float4(0.0f);
        } else if (s.kind == SCREEN_END) {
            c *= s.edge;
            float4 b = below[--deep];
            if (deep == 0u && s.blend != 0u) b += float4(tex_read(F.screen_images[push.a].t, at).rgb, 1.0f) * (1.0f - b.a);
            c = screen_composite(c, b, s.blend);
        } else {
            float4 top = screen_shape(F, s, p);
            c = top + c * (1.0f - top.a);
            if (push.d == 1u && i + 1u == layers) {
                uint4 rgba = uint4(round(saturate(c) * 255.0f));
                F.screen_background[slot] = (rgba.r << 24u) | (rgba.g << 16u) | (rgba.b << 8u) | rgba.a;
            }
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
