// Falling rain. Every drop is drawn on its own over the finished picture, as the streak that it leaves while the shutter is
// open.

// What stops rain on its way along `dir`: glass does too.
bool stops_rain(FRAME, float3 p, float3 dir, float t_max, OUT(Hit) h) {
    Ray r;
    r.origin = p;
    r.dir = dir;
    r.t_min = 0.0f;
    r.t_max = t_max;
    return trace_solid(F, r, MASK_SOLID | MASK_GLASS | MASK_PROXY, h);
}
// How high the first thing is that rain meets which would reach the height zero at `foot`, or `NO_ROOF`.
float rain_meets(FRAME, float2 foot, OUT(Hit) h) {
    float3 dir = normalize(F.rain_way);
    return stops_rain(F, rain_point(F, foot, ROOF_TOP), dir, 1e6f, h) ? ROOF_TOP + dir.y * h.t : NO_ROOF;
}
// Whether rain comes to `p`.
bool rain_reaches(FRAME, float3 p) {
    float3 dir = -normalize(F.rain_way);
    Hit h;
    return !stops_rain(F, p, dir, max((ROOF_TOP - p.y) / dir.y, 0.0f), h);
}
// Whether drops that come along `dir` splash off what they met: they run down what is steep.
bool splashes_off(FRAME, float3 dir, Hit h) {
    float3 n = hit_normal(F, h);
    return (dot(n, dir) > 0.0f ? -n.y : n.y) > 0.6f;
}

// Looks down from above along the way of the rain, at every texel or at one row in `push.a`. `push.b` is the first of them.
KERNEL(find_roofs) {
    int2 texel = int2(int(px.x), int(px.y * push.a + push.b)), middle = roof_texel(rain_foot(F, F.camera_position));
    float2 foot = (float2(middle + ((texel - middle + ROOF_SIDE / 2) & (ROOF_SIDE - 1)) - ROOF_SIDE / 2) + 0.5f) * ROOF_STEP;
    Hit h;
    tex_write(F.roofs_out, uint2(texel), float4(rain_meets(F, foot, h)));
}

// Light that drops at `p` send back along `dir`.
float3 light_in_drops(FRAME, float3 p, float3 dir, INOUT(uint) rng) {
    float3 light = lamps_in_air(F, p, dir, true, 8, 8.0f, false, rng);
    float3 sun = sun_at(F, p) * drop_shine(dot(dir, F.sun_direction));
    float keep = max3(sun) > 0.0f ? worth_a_ray(F, luminance(sun)) : 0.0f;
    if (random(rng) < keep && trace_open(F, p, sun_sample(F, random2(rng)), 1e6f)) light += sun / keep;
    float2 u = random2(rng);
    float3 d = through_drop(dir, float3(u, random(rng))), all, sunless;
    Hit h;
    if (!trace_bounce(F, p, d, h)) return light + sky_radiance(F, d);
    Bounce b = rough_bounce(F, p + d * h.t, d, h);
    pick_side(b, rng);
    if (cache_light(F, b.p, b.ng, 1e6f, rng, all, sunless)) light += b.white * all;
    return light;
}

#define RAIN_MEMORY 32.0f

// Gathers the light for drops in cells in front of the camera, and averages it over time, or begins anew for `push.a` of one.
// The fourth number says how much is known about a cell, and the others are scaled by it, so that reads between cells pass
// over the empty ones.
KERNEL(light_rain) {
    uint3 cell = uint3(px.x, px.y % uint(RAIN_HIGH), px.y / uint(RAIN_HIGH));
    float3 size = float3(RAIN_ACROSS, RAIN_HIGH, RAIN_DEEP), middle = (float3(cell) + 0.5f) / size;
    uint rng = random_seed(px, F.frame, 81u);
    float2 s = middle.xy * 2.0f - 1.0f;
    float3 p = F.camera_position + (F.camera_forward + F.camera_right * s.x - F.camera_up * s.y) * rain_depth(middle.z);
    float4 old = float4(0.0f);
    if (push.a == 0u) {
        float3 was = float3(place_before(F, float4(p, 1.0f)), rain_place(dot(p - F.camera_position_before, F.camera_forward_before)));
        if (all(was > 0.0f) && all(was < 1.0f)) old = volume_clamp(F.rain_light_before, was);
    }
    float n = old.a * RAIN_MEMORY, far_ = 0.0f;
    // What is well known gets new light in every fourth frame.
    if (n > 6.0f && ((px.x + 2u * (px.y & 1u) + cell.z + F.frame) & 3u) != 0u) { volume_write(F.rain_light_out, cell, old); return; }
    for (int i = 0; i < 16; i++) far_ = max(far_, F.near / max(tex_read(F.depth, uint2((float2(cell.xy) + (float2(float(i & 3), float(i >> 2)) + 0.5f) * 0.25f) / size.xy * F.size)).x, 1e-6f));
    float3 u = (float3(cell) + float3(random2(rng), random(rng))) / size;
    s = u.xy * 2.0f - 1.0f;
    float3 ray = F.camera_forward + F.camera_right * s.x - F.camera_up * s.y, q = F.camera_position + ray * rain_depth(u.z);
    if (far_ < rain_depth(float(cell.z) / size.z) || q.y < roof_height(F, rain_foot(F, q))) { volume_write(F.rain_light_out, cell, old); return; }
    int tries = push.a != 0u ? 16 : n < 3.0f ? 4 : 1;
    float3 light = float3(0.0f);
    for (int i = 0; i < tries; i++) light += light_in_drops(F, q, normalize(ray), rng);
    light = finite_or_zero(tame(F, light / float(tries)));
    float k = min(n + float(tries), RAIN_MEMORY) / RAIN_MEMORY, w = min(float(tries) / (n + float(tries)), 1.0f);
    volume_write(F.rain_light_out, cell, float4(mix(old.rgb / max(old.a, 1e-6f), light, w) * k, k));
}

// What drops add to a pixel or take away, all three colors in one word. The steps are those of a picture and not of light,
// so that they are as fine as the eye.
#define RAIN_STEPS float3(512.0f, 512.0f, 256.0f)
float3 rain_code(float3 c) { return sqrt(max(c, float3(0.0f)) / (1.0f + max(c, float3(0.0f)))); }
uint pack_rain(float3 d, float u) {
    int3 v = int3(floor(clamp(d, float3(-0.6f), float3(0.6f)) * RAIN_STEPS + u));
    return uint(v.x) + (uint(v.y) << 11) + (uint(v.z) << 22);
}
float3 unpack_rain(uint p) {
    int r = int(p << 21) >> 21;
    p = (p - uint(r)) >> 11;
    int g = int(p << 21) >> 21;
    p = (p - uint(g)) >> 11;
    return float3(float(r), float(g), float(int(p << 22) >> 22)) / RAIN_STEPS;
}

KERNEL(dry_picture) { F.rain_sum[px.y * uint(F.size_out.x) + px.x] = 0u; }

// Lays the drops over a pixel of the picture.
float3 lay_rain(FRAME, uint2 px, float3 c) {
    uint at = px.y * uint(F.size_out.x) + px.x, sum = F.rain_sum[at];
    if (sum == 0u) return c;
    F.rain_sum[at] = 0u;
    // The light was coded with the exposure of the last frame.
    float k = max(F.state[0].exposure_before, 1e-9f);
    float3 s = clamp(rain_code(c * k) + unpack_rain(sum), float3(0.0f), float3(0.998f)), s2 = s * s;
    return s2 / (1.0f - s2) / k;
}

// Where a point is in the picture, in pixels, and its depth.
float3 rain_on_picture(FRAME, float3 p) {
    float3 d = p - F.camera_position;
    float z = max(dot(d, F.camera_forward), 1e-3f);
    float2 s = float2(dot(d, F.camera_right) / dot(F.camera_right, F.camera_right), -dot(d, F.camera_up) / dot(F.camera_up, F.camera_up)) / z;
    return float3((s * 0.5f + 0.5f) * F.size_out, z);
}

// Draws a ball of water of `wide` meters that moves with the speed `v` and is at `p` in the middle of the exposure. It stands
// for `share` of its kind. `beat` is how often its shape swings in a second, which makes its light rise and fall. One that `falls` from
// the sky is only there where nothing is above it.
void draw_drop(FRAME, float3 p, float3 v, float wide, float share, float beat, bool falls, INOUT(uint) rng) {
    float3 here = rain_on_picture(F, p);
    if (min(here.z, dot(p - F.camera_position_before, F.camera_forward_before)) < 0.2f) return;
    // The camera moves too while the shutter is open.
    float2 turned = (here.xy - place_before(F, float4(p, 1.0f)) * F.size_out) * (0.5f * F.shutter);
    float2 a = rain_on_picture(F, p - v * (0.5f * F.rain_open)).xy - turned, b = rain_on_picture(F, p + v * (0.5f * F.rain_open)).xy + turned;
    float scale = F.size_out.y / (2.0f * length(F.camera_up) * here.z), full = wide * scale;
    float blur = abs(blur_radius(F, F.near / here.z)), half_ = full * 0.5f + blur, reach = half_ + 1.0f;
    float2 low = min(a, b) - reach, high = max(a, b) + reach;
    if (any(high < 0.0f) || any(low >= F.size_out)) return;

    float2 along = b - a;
    float far_ = length(along), hides = share * min(0.785f * full * full / (2.0f * half_ * (far_ + 2.0f * half_)), 1.0f), k = F.state[0].exposure;
    float4 lit = volume_clamp(F.rain_light, float3(here.xy / F.size_out, rain_place(here.z)));
    if (lit.a <= 0.0f) return;
    float3 light = lit.rgb / lit.a;
    // Most drops are too faint to be seen.
    float3 behind = tex_clamp(F.linear, clamp(here.xy / F.size_out, float2(0.0f), float2(1.0f))).rgb * k;
    if (max3(abs(rain_code(mix(behind, light * k, hides * min(1.875f * half_ / reach, 1.0f))) - rain_code(behind))) < 0.003f) return;
    if (falls && !rain_reaches(F, p)) return;

    bool steep = abs(along.y) >= abs(along.x);
    float2 way = far_ > 1e-3f ? along / far_ : float2(0.0f, 1.0f);
    float phase = random(rng), top = min(1.875f * half_ / reach, 1.0f), across = reach / max(steep ? abs(way.y) : abs(way.x), 0.7f);
    int2 from = max(int2(floor(low)), int2(0)), to = min(int2(ceil(high)), int2(F.size_out));
    int first = steep ? from.y : from.x, last = steep ? to.y : to.x, least = steep ? from.x : from.y, most = steep ? to.x : to.y;
    for (int i = first; i < last; i++) {
        // The part of this row that the streak covers.
        float t = steep ? (float(i) + 0.5f - a.y) : (float(i) + 0.5f - a.x), slope = steep ? way.x / way.y : way.y / way.x;
        if (far_ <= 1e-3f) slope = 0.0f;
        float center = (steep ? a.x : a.y) + clamp(t * slope, min(0.0f, steep ? along.x : along.y), max(0.0f, steep ? along.x : along.y));
        int begin = max(int(floor(center - across)), least), end = min(int(ceil(center + across)), most);
        for (int j = begin; j < end; j++) {
            int2 at = steep ? int2(j, i) : int2(i, j);
            float2 q = float2(at) + 0.5f - a;
            float s = clamp(dot(q, way), 0.0f, far_), cover = top * sq(saturate(1.0f - dot(q - way * s, q - way * s) / (reach * reach)));
            if (cover <= 0.0f) continue;
            uint2 there = uint2(float2(at) * F.detail);
            if (here.z * tex_read(F.depth, there).x > F.near * 1.001f) continue;
            float swing = beat > 0.0f ? 1.0f + 0.6f * sin(TAU * (phase + beat * F.rain_open * s / max(far_, 1.0f))) : 1.0f;
            float3 c = tex_read(F.linear, uint2(at)).rgb * k;
            uint sum = pack_rain(rain_code(mix(c, light * k * swing, cover * hides)) - rain_code(c), random(rng));
            if (sum != 0u) atomic_add(F.rain_sum[uint(at.y) * uint(F.size_out.x) + uint(at.x)], sum);
        }
    }
}

// There are far more drops than can be drawn, so each one that is stands for so many of its size.
#define RAIN_STANDS_FOR 20.0f

// How far a drop at `p` counts for the box with sides of `side` in front of the camera.
float in_rain_box(FRAME, float3 p, float side) { return saturate((0.5f - max3(abs(p - F.camera_position - F.camera_forward * (side * 0.42f))) / side) * 10.0f); }

// Drops whose size is from `push.c` to `push.d` millimeters, in a box with sides of `push.b` meters. The box repeats across
// the world, and the camera looks at the copy in front of it. A box half as large, if `push.a` is not zero, takes over nearby.
KERNEL_LINE(draw_rain) {
    uint rng = random_seed(uint2(px.x, push.a), 0u, 82u);
    float side = asfloat(push.b);
    float3 u = float3(random2(rng), random(rng));
    float wide = -log(mix(exp(-F.rain_slope * asfloat(push.c)), exp(-F.rain_slope * asfloat(push.d)), random(rng))) / F.rain_slope;
    // After Atlas et al. 1973. It falls through the box a whole number of times before the clock starts again.
    float speed = 9.65f - 10.3f * exp(-0.6f * wide), times = round(speed * RAIN_CLOCK / side);
    float3 v = float3(F.wind.x, -times * side / RAIN_CLOCK, F.wind.z), middle = F.camera_position + F.camera_forward * (side * 0.42f);
    float3 p = float3(u.x * side + F.wind_way.x, (u.y - fract(times * F.rain_turn)) * side, u.z * side + F.wind_way.z);
    p += round((middle - p) / side) * side;
    float share = in_rain_box(F, p, side) * (push.a == 0u ? 1.0f : 1.0f - in_rain_box(F, p, side * 0.5f)) * RAIN_STANDS_FOR;
    if (share <= 0.0f || dot(p - F.camera_position, F.camera_forward) < 0.2f) return;
    float3 on = rain_on_picture(F, p);
    if (any(on.xy < -200.0f) || any(on.xy > F.size_out + 200.0f) || p.y < roof_height(F, rain_foot(F, p))) return;
    // Rayleigh 1879: how fast a drop swings.
    draw_drop(F, p, v, wide * 0.001f, share, 243.0f / (wide * sqrt(wide)), true, rng);
}

// The corner of a square of cells with sides of `size`, most of it in front of the camera. What is about as high as the camera counts.
int2 corner_of_ground(FRAME, float size, int across) {
    float2 ahead = F.camera_forward.xz / max(length(F.camera_forward.xz), 1e-3f);
    return int2(floor((rain_foot(F, F.camera_position) + ahead * (size * float(across) * 0.42f)) / size)) - across / 2;
}
bool on_picture(FRAME, float3 p) {
    float3 on = rain_on_picture(F, p);
    return on.z > 0.2f && all(on.xy > -50.0f) && all(on.xy < F.size_out + 50.0f);
}

// What jumps up where drops land: a crown of water for some hundredths of a second, and droplets that fly off it. Each one
// that is drawn stands for more of them. Close to the camera that would look like grains, so there are more of them there.
#define GRAVITY 9.81f
#define SPLASH_LASTS 0.14f
#define DROPLETS 90.0f
void draw_splash(FRAME, float3 at, float age, uint rng) {
    if (age < 0.045f) draw_drop(F, at + float3(0.0f, 0.004f + 0.25f * age, 0.0f), float3(0.0f, 0.25f, 0.0f), 0.005f, 6.0f, 0.0f, false, rng);
    int drawn = int(clamp(20.0f / max(dot(at - F.camera_position, F.camera_forward), 0.2f), 3.0f, 14.0f));
    for (int i = 0; i < drawn; i++) {
        float2 u = random2(rng);
        float3 v = float3(0.6f * cos(TAU * u.x), 0.6f + 1.1f * u.y, 0.6f * sin(TAU * u.x));
        float wide = 0.0007f + 0.0008f * random(rng), up = v.y * age - 0.5f * GRAVITY * age * age;
        if (up < 0.0f) continue;
        draw_drop(F, at + float3(v.x * age, 0.004f + up, v.z * age), v - float3(0.0f, GRAVITY * age, 0.0f), wide, DROPLETS / float(drawn), 0.0f, false, rng);
    }
}

// Cells with sides of `push.a` in a square of `push.b` cells.
KERNEL(draw_splashes) {
    float size = asfloat(push.a);
    Landing l = last_landing(F, corner_of_ground(F, size, int(push.b)) + int2(px), size);
    // What is above the camera hides its upper side.
    if (!l.lands || l.age > SPLASH_LASTS || roof_height(F, l.at) > F.camera_position.y + 0.5f) return;
    Hit h;
    float3 p = rain_point(F, l.at, rain_meets(F, l.at, h));
    if (p.y > NO_ROOF && p.y < F.camera_position.y && on_picture(F, p) && splashes_off(F, normalize(F.rain_way), h)) draw_splash(F, p, l.age, hash1(l.seed));
}

// Water runs off the edges of what is above the ground, drop by drop. `push.b` as for the splashes.
#define DRIPS 2
#define DRIP_LOW 0.5f
// Meters that a drip is outside of the edge.
#define DRIP_OUT 0.015f
KERNEL(draw_drips) {
    float2 foot = (float2(corner_of_ground(F, ROOF_STEP, int(push.b)) + int2(px)) + 0.5f) * ROOF_STEP, out_ = float2(0.0f);
    float high = roof_height(F, foot), low = high - DRIP_LOW;
    if (high > F.camera_position.y + 5.0f || !on_picture(F, rain_point(F, foot, high))) return;
    for (int i = 0; i < 4; i++) {
        float step_ = (i & 1) != 0 ? 1.0f : -1.0f;
        float2 way = i < 2 ? float2(step_, 0.0f) : float2(0.0f, step_);
        float there = roof_height(F, foot + way * ROOF_STEP);
        if (there < low) { low = there; out_ = way; }
    }
    if (dot(out_, out_) == 0.0f) return;
    for (int i = 0; i < DRIPS; i++) {
        uint h = hash1(uint(int(foot.x / ROOF_STEP)) * 73856093u ^ hash1(uint(int(foot.y / ROOF_STEP)) * 2u + uint(i)));
        // The edge is somewhere between the two texels.
        float2 from_ = foot + float2(out_.y, out_.x) * ((float(h & 0xffu) / 255.0f - 0.5f) * ROOF_STEP);
        float on = 0.0f, off = ROOF_STEP;
        Hit met;
        high = rain_meets(F, from_, met);
        for (int k = 0; k < 5; k++) {
            float middle = 0.5f * (on + off), there = rain_meets(F, from_ + out_ * middle, met);
            if (abs(there - high) < 0.1f) { on = middle; high = there; } else off = middle;
        }
        // Over the edge there is nothing until the drip lands.
        float3 p = rain_point(F, from_ + out_ * on, high) + float3(out_.x, 0.0f, out_.y) * (off - on + DRIP_OUT);
        if (high == NO_ROOF || !stops_rain(F, p, float3(0.0f, -1.0f, 0.0f), 100.0f, met) || met.t < DRIP_LOW) continue;
        float fall = sqrt(2.0f * met.t / GRAVITY), every = fall + 0.1f + 1.2f * float(h & 0xffffu) / 65535.0f / max(F.rain, 0.1f);
        float turns = F.time / every + float(h >> 16) / 65535.0f, age = (turns - floor(turns)) * every;
        uint rng = hash1(h);
        if (age < fall) draw_drop(F, p - float3(0.0f, 0.5f * GRAVITY * age * age, 0.0f), float3(0.0f, -GRAVITY * age, 0.0f), 0.0045f, 4.0f, 30.0f, false, rng);
        else if (age < fall + SPLASH_LASTS && p.y - met.t < F.camera_position.y && splashes_off(F, float3(0.0f, -1.0f, 0.0f), met)) draw_splash(F, p - float3(0.0f, met.t, 0.0f), age - fall, rng);
    }
}

float water_share(float roughness) { return smoothstep(0.4f, 0.25f, roughness); }

// Rings on water bend what it mirrors: where the slope turns the mirrored ray to, the picture beside it shows already. That
// is read from a small copy, without the grain of the ground. Runs over the traced pixels.
#define RING_TURNS 0.05f
#define RING_CONTRAST 0.07f
KERNEL(draw_rings) {
    float water = water_share(tex_read(F.roughness, px).x), z = F.near / max(tex_read(F.depth, px).x, 1e-6f);
    // The size of a pixel on the water, across the view and along it. Waves finer than that are part of the roughness of the
    // ground.
    float wide = z * 2.0f * length(F.camera_up) / F.size_out.y;
    if (water <= 0.0f || wide * 3.0f > RING_WAVE || tex_read(F.normal, px).y < 0.93f) return;
    // Cars and other things that move or have varnish are smooth without water on them.
    uint thing = F.seen[pixel_index(F, px)].instance;
    if (thing == NO_HIT || thing >= F.first_mover || F.materials[F.instances[thing].material].coat > 0.0f) return;
    float3 dir = camera_direction(F, float2(px) + 0.5f + F.jitter, F.size), way = dir * (z / dot(dir, F.camera_forward)), p = F.camera_position + way;
    if (p.y + 0.1f < roof_height(F, rain_foot(F, p))) return;
    // Rings fade as a whole where a pixel is too deep for them. Their sides alone would look like dashes.
    float away = length(way), deep = wide * away / max(abs(way.y), 0.05f), clear = saturate(2.2f - 3.0f * deep / RING_WAVE);
    if (clear <= 0.0f) return;
    // The way that the ground goes in the picture while the shutter is open, in pixels. It blurs the rings.
    float moved = length((float2(px) + 0.5f + F.jitter) / F.size * F.size_out - place_before(F, float4(p, 1.0f)) * F.size_out) * F.shutter;
    float3 near_[3];
    int count = 0;
    float2 foot = rain_foot(F, p);
    int2 cell = int2(floor(foot / RING_CELL));
    for (int i = 0; i < 9 && count < 3; i++) {
        Landing l = last_landing(F, cell + int2(i % 3, i / 3) - 1, RING_CELL);
        if (!l.lands || l.age > RING_LASTS || abs(length(foot - l.at) + RING_WAVE * 0.5f - l.age * RING_SPEED) > RING_WAVE * 1.6f + deep * 2.0f) continue;
        if (!rain_reaches(F, rain_point(F, l.at, p.y + 0.02f))) continue;
        near_[count++] = float3(l.at, l.age);
    }
    if (count == 0) return;

    uint rng = random_seed(px, F.frame, 83u);
    float2 ahead = normalize(way.xz);
    float k = F.state[0].exposure;
    uint2 from = uint2(ceil(float2(px) / F.detail - 0.5f)), to = min(uint2(ceil(float2(px + 1u) / F.detail - 0.5f)), uint2(F.size_out));
    for (uint y = from.y; y < to.y; y++) {
        for (uint x = from.x; x < to.x; x++) {
            float3 change = float3(0.0f);
            // Places all over the pixel, since the view is flat, the rings are thin and a small slope turns the ray far.
            for (int part = 0; part < 4; part++) {
                float2 on = float2(float(x), float(y)) + float2(0.125f + 0.25f * float(part), 0.375f + 0.5f * float(part & 1) - 0.25f * float(part >> 1)), slope = float2(0.0f);
                dir = camera_direction(F, on, F.size_out);
                float2 q = foot - p.xz + F.camera_position.xz + dir.xz * (way.y / min(dir.y, -1e-3f));
                for (int i = 0; i < count; i++) {
                    float2 d = q - near_[i].xy;
                    float r = length(d), in_line = dot(d, ahead) / max(r, 1e-4f), pixel = sqrt(sq(deep * in_line) + sq(wide) * (1.0f - in_line * in_line) + sq(wide * moved));
                    slope += d * (ring_slope(r, near_[i].z) * saturate(1.7f - 4.0f * pixel / RING_WAVE) / max(r, 1e-4f));
                }
                float3 other = reflect(dir, normalize(float3(-slope.x, 1.0f, -slope.y)));
                other.y = min(-abs(other.y), -0.02f);
                // The ground far from here shows other things than the water would, so that steep waves turn it no further.
                float2 here = on / F.size_out, away_ = rain_on_picture(F, F.camera_position + other).xy / F.size_out - here, there = here + away_ * min(1.0f, RING_TURNS / max(length(away_), 1e-5f));
                float inside = min(min(there.x, there.y), min(1.0f - there.x, 1.0f - there.y));
                if (dot(slope, slope) < 4e-6f || inside <= 0.0f) continue;
                float seen = smoothstep(0.0f, 0.06f, inside) * water_share(tex_read(F.roughness, uint2(there * F.size)).x);
                change += (rain_code(tex_clamp(F.bloom_levels[2].t, there).rgb * k) - rain_code(tex_clamp(F.bloom_levels[2].t, here).rgb * k)) * seen;
            }
            uint sum = pack_rain(clamp(change * 0.25f, float3(-RING_CONTRAST), float3(RING_CONTRAST)) * (water * clear), random(rng));
            if (sum != 0u) atomic_add(F.rain_sum[y * uint(F.size_out.x) + x], sum);
        }
    }
}
