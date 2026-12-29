// Moves leaves and the hems of awnings with the wind, and the lamps on strings with their cables.

// Waves of gusts: how fast each turns towards east and south, and its share. As in `pkg/scene/wind.blood`.
float gust(FRAME, float3 p) {
    const float3 waves[6] = { float3(0.1622f, 0.0502f, 0.26f), float3(-0.2470f, 0.1168f, 0.20f), float3(0.1696f, -0.4155f, 0.16f), float3(0.2723f, 0.7367f, 0.12f), float3(-1.2417f, -0.6386f, 0.08f), float3(2.3314f, -0.6361f, 0.05f) };
    float3 q = p - F.wind_way;
    float sum = 1.0f;
    for (int i = 0; i < 6; i++) {
        float turns = length(waves[i].xy);
        sum += waves[i].z * sin(dot(waves[i].xy, q.xz) + 0.3f * turns * p.y - 0.5f * F.time * sqrt(turns) + 1.7f * float(i));
    }
    return sum;
}

float3 turned(float3 v, float3 axis, float angle) {
    float s = sin(angle), c = cos(angle);
    return v * c + cross(axis, v) * s + axis * (dot(axis, v) * (1.0f - c));
}

void put_blown(FRAME, Blown b, uint at, float3 p, float3 n, float3 t) {
    F.positions_before[at - F.first_blown + F.before_blown] = F.positions[at];
    F.positions[at] = packed_float3(p);
    F.vertices[at].normal = pack_direction(n);
    F.vertices[at].tangent = (pack_direction(t) & 0xfffeffffu) | (F.vertices[b.from_].tangent & 0x10000u);
}

// `push.a` is the first vertex among those that move on their own, `push.b` the instance whose wind they take, and
// `push.c` says whether it is the only one, so that its leaves can lean to where the wind blows.
KERNEL_LINE(sway_leaves) {
    uint at = F.first_blown + push.a + px.x;
    Blown b = F.blown[push.a + px.x];
    Instance i = F.instances[push.b];
    Vertex v = F.vertices[b.from_];
    float3 p = F.positions[b.from_], n = unpack_direction(v.normal), t = unpack_direction(v.tangent & 0xfffeffffu), pivot = b.pivot, way = unpack_direction(b.way);
    float mean = length(F.wind), speed = mean * gust(F, instance_point(i, pivot));
    // Leaves twist about their stem and flap across it.
    float3 across = normalize(cross(way, abs(way.z) < 0.9f ? float3(0.0f, 0.0f, 1.0f) : float3(1.0f, 0.0f, 0.0f)));
    float3 turn = (way * (1.4f * sin(F.time * b.pace + b.begin)) + across * sin(F.time * b.pace * 0.77f + b.begin * 2.3f)) * (0.018f * speed);
    if (push.c != 0u && mean > 0.0f) {
        float3 to = normalize(float3(dot(float3(i.x), F.wind), dot(float3(i.y), F.wind), dot(float3(i.z), F.wind)));
        turn += cross(way, to) * (0.007f * speed * speed / (1.0f + 0.012f * speed * speed));
    }
    turn *= b.swing;
    float angle = length(turn);
    if (angle > 1e-6f) {
        float3 axis = turn / angle;
        p = pivot + turned(p - pivot, axis, angle);
        n = turned(n, axis, angle);
        t = turned(t, axis, angle);
    }
    put_blown(F, b, at, p, n, t);
}

// A hem turns about its upper edge, by an angle that runs along it in waves.
KERNEL_LINE(sway_cloth) {
    uint at = F.first_blown + push.a + px.x;
    Blown b = F.blown[push.a + px.x];
    Instance i = F.instances[push.b];
    Vertex v = F.vertices[b.from_];
    float3 p = F.positions[b.from_], n = unpack_direction(v.normal), t = unpack_direction(v.tangent & 0xfffeffffu), pivot = b.pivot, way = unpack_direction(b.way);
    float3 held = instance_point(i, pivot), along = normalize(instance_vector(i, way)), drop = instance_vector(i, p - pivot);
    float deep = length(drop), mean = length(F.wind), speed = mean * gust(F, held);
    if (b.swing > 0.0f && deep > 1e-4f && speed > 0.0f) {
        float3 out_ = normalize(cross(along, drop));
        float push_ = dot(F.wind, out_) / mean * speed * speed * 0.01f;
        float s = dot(held, along), high = 0.045f * speed / (1.0f + 0.05f * speed), a = s * 8.0f - F.time * b.pace + deep * 5.0f, c = s * 17.0f + F.time * b.pace * 1.31f + deep * 3.0f;
        float angle = push_ / (1.0f + 1.6f * abs(push_)) + high * (0.7f + sin(a) + 0.45f * sin(c));
        // The frame of the awning is behind the cloth.
        float room = angle < 0.0f ? 1.0f / (1.0f - 60.0f * angle) : 1.0f;
        angle *= room;
        float slope = deep * high * room * room * (8.0f * cos(a) + 0.45f * 17.0f * cos(c));
        p = pivot + turned(p - pivot, way, angle);
        n = turned(n, way, angle);
        t = turned(t, way, angle);
        // The waves turn the cloth towards and away from the way that the hem runs.
        float3 level = normalize(cross(way, p - pivot));
        n = normalize(n - way * (slope * dot(n, level)));
        t = normalize(t + level * (slope * dot(t, way)));
    }
    put_blown(F, b, at, p, n, t);
}

// Someone who breathes, shifts their weight and turns their head a little. `push.b`, `push.c` and `push.d` are the point
// between their hips. The numbers of each vertex are those of `Blown.hips` in `pkg/scene/wind.blood`.
KERNEL_LINE(breathe) {
    uint at = F.first_blown + push.a + px.x;
    Blown b = F.blown[push.a + px.x];
    Vertex v = F.vertices[b.from_];
    float3 p = F.positions[b.from_], n = unpack_direction(v.normal), t = unpack_direction(v.tangent & 0xfffeffffu), neck = b.pivot;
    float3 hips = float3(asfloat(push.b), asfloat(push.c), asfloat(push.d));
    float4 dice = dice4(hash_combine(push.b, push.d)) * TAU;
    float time = F.time;
    // About fourteen breaths a minute, out more slowly than in.
    float breath = sin(1.47f * time + dice.x + 0.4f * sin(1.47f * time + dice.x));
    p += unpack_direction(b.way) * (b.begin * breath);
    float3 back = float3(0.007f * sin(0.41f * time + dice.y) + 0.004f * sin(0.93f * time + dice.z) + 0.0025f * breath, 0.012f * sin(0.29f * time + dice.w), 0.008f * sin(0.35f * time + dice.z) + 0.004f * sin(0.77f * time + dice.y)) * b.swing;
    float3 head = float3(0.022f * sin(0.53f * time + dice.z) + 0.012f * sin(1.21f * time + dice.w), 0.05f * sin(0.31f * time + dice.y) + 0.02f * sin(0.83f * time + dice.x), 0.014f * sin(0.47f * time + dice.w)) * b.pace;
    for (int i = 0; i < 2; i++) {
        float3 turn = i == 0 ? head : back, about = i == 0 ? neck : hips;
        float angle = length(turn);
        if (angle < 1e-6f) continue;
        p = about + turned(p - about, turn / angle, angle);
        n = turned(n, turn / angle, angle);
        t = turned(t, turn / angle, angle);
    }
    put_blown(F, b, at, p, n, t);
}

// Vertices that stay where the last frame put them. push.a names
// the first vertex in the wind or the first flexible part of a figure.
KERNEL_LINE(hold_still) {
    uint at = F.first_blown + push.a, before = F.before_blown + push.a;
    if (push.b != 0u) {
        FigurePart part = F.figure_parts[push.a];
        at = F.first_bent + part.first;
        before = part.before;
    }
    F.positions_before[before + px.x] = F.positions[at + px.x];
}

// `push.a` is the first light that moves.
KERNEL_LINE(move_lights) {
    uint at = push.a + px.x;
    LightRef r = F.light_refs[at];
    Instance i = F.instances[r.instance];
    uint3 v = triangle_vertices(F, i, r.primitive);
    float3 p0 = instance_point(i, float3(F.positions[v.x]));
    F.lights[at].p = packed_float3(p0);
    F.lights[at].e1 = packed_float3(instance_point(i, float3(F.positions[v.y])) - p0);
    F.lights[at].e2 = packed_float3(instance_point(i, float3(F.positions[v.z])) - p0);
}
