// Moves cloth: `pkg/render/sheets.blood` runs these in turn.
//
// A frame has some hundred small steps of `F.dt` seconds. Each works out the force on every point from where all points are, and moves it. So short a step needs no
// equations to be solved: whatever is stiff enough to look like cloth is soft enough to be carried. `F.turn` steps make a turn, which looks at each pair of things
// that touch once, and every few turns the pairs are found anew.

float3 sheet_way(uint ax, uint ay, uint az, uint bx, uint by, uint bz) { return float3(float(int(bx - ax)), float(int(by - ay)), float(int(bz - az))) * SHEET_UNIT; }
float3 way_to(SheetState a, SheetState b) { return sheet_way(a.x, a.y, a.z, b.x, b.y, b.z); }
float3 way_to_node(SheetNode a, SheetNode b) { return sheet_way(a.x, a.y, a.z, b.x, b.y, b.z); }
uint sheet_units(float v) { return uint(int(round(v * SHEET_UNITS))); }

uint sheet_side(FRAME, uint side) { return side * F.cloth_points; }

bool is_held(FRAME, uint i) { return F.holds[i].grip != 0u; }

// A point of cloth, or one of a solid when `share` of the frame has passed.
SheetState sheet_state(FRAME, uint side, uint i, float share) {
    if (i < F.cloth_points) return F.states[sheet_side(F, side) + i];
    SolidPoint p = F.solid_points[i - F.cloth_points];
    Anchor a = F.solids[F.points[i].owner].anchor;
    float3 before = p.before, now = p.now, at = mix(before, now, share) - float3(a.at);
    SheetState s;
    s.x = a.x + sheet_units(at.x);
    s.y = a.y + sheet_units(at.y);
    s.z = a.z + sheet_units(at.z);
    s.light = 0.0f;
    s.v = packed_float3((now - before) / F.seconds);
    s.shared = 0.0f;
    return s;
}

float3 turned_by(Placement p, float3 v) { return float3(p.x) * v.x + float3(p.y) * v.y + float3(p.z) * v.z; }
float3 turned_back(Placement p, float3 v) { return float3(dot(float3(p.x), v), dot(float3(p.y), v), dot(float3(p.z), v)); }
// From a place in the world to a point of a sheet.
float3 from_place(SheetInfo sheet, SheetState s, float3 at) { return sheet_way(sheet.anchor.x, sheet.anchor.y, sheet.anchor.z, s.x, s.y, s.z) + (float3(sheet.anchor.at) - at); }

// The point of a triangle that is nearest to the origin, as shares of its second and third corner. After Ericson 2004, "Real-Time Collision Detection".
float2 nearest_shares(float3 a, float3 b, float3 c) {
    float3 ab = b - a, ac = c - a;
    float d1 = -dot(ab, a), d2 = -dot(ac, a);
    if (d1 <= 0.0f && d2 <= 0.0f) return float2(0.0f, 0.0f);
    float d3 = -dot(ab, b), d4 = -dot(ac, b);
    if (d3 >= 0.0f && d4 <= d3) return float2(1.0f, 0.0f);
    float vc = d1 * d4 - d3 * d2;
    if (vc <= 0.0f && d1 >= 0.0f && d3 <= 0.0f) return float2(d1 / (d1 - d3), 0.0f);
    float d5 = -dot(ab, c), d6 = -dot(ac, c);
    if (d6 >= 0.0f && d5 <= d6) return float2(0.0f, 1.0f);
    float vb = d5 * d2 - d1 * d6;
    if (vb <= 0.0f && d2 >= 0.0f && d6 <= 0.0f) return float2(0.0f, d2 / (d2 - d6));
    float va = d3 * d6 - d5 * d4;
    if (va <= 0.0f && d4 - d3 >= 0.0f && d5 - d6 >= 0.0f) {
        float w = (d4 - d3) / ((d4 - d3) + (d5 - d6));
        return float2(1.0f - w, w);
    }
    float k = 1.0f / (va + vb + vc);
    return float2(vb * k, vc * k);
}

// How far along two edges they are closest: the first from the origin to `a`, the second from `b` to `c`.
float2 nearest_on_edges(float3 a, float3 b, float3 c) {
    float3 e = c - b, r = -b;
    float aa = dot(a, a), ee = dot(e, e), f = dot(e, r), d = dot(a, r), ae = dot(a, e), k = aa * ee - ae * ae;
    float s = k > 1e-6f * aa * ee ? saturate((ae * f - d * ee) / k) : 0.5f;
    float t = (ae * s + f) / ee;
    if (t < 0.0f || t > 1.0f) {
        t = saturate(t);
        s = saturate((ae * t - d) / aa);
    }
    return float2(s, t);
}

// Two things that are near each other. `n` leads from the second to the first, and `gap` is how far apart they are along it, below zero when they went through
// each other. The shares are those of the point that keeps the pair and of a, b and c, below zero for the second thing.
struct SheetNear { float4 shares; float3 n; float gap; uint on; };

SheetNear meet_triangle(float3 a, float3 b, float3 c, bool behind) {
    SheetNear m;
    float2 k = nearest_shares(a, b, c);
    float3 face = cross(b - a, c - a), off = -(a + (b - a) * k.x + (c - a) * k.y);
    face *= (behind ? -1.0f : 1.0f) / max(length(face), 1e-20f);
    float far_ = length(off), high = dot(off, face);
    bool inside = k.x > 0.0f && k.y > 0.0f && k.x + k.y < 1.0f;
    // Next to the triangle a point is on neither side of it.
    m.on = inside || high >= 0.0f || far_ * far_ < 2.0f * high * high ? 1u : 0u;
    bool flat_ = inside || high < 0.0f || far_ < 1e-7f;
    m.n = flat_ ? face : off / max(far_, 1e-20f);
    m.gap = flat_ ? high : far_;
    m.shares = float4(1.0f, k.x + k.y - 1.0f, -k.x, -k.y);
    return m;
}

SheetNear meet_edges(float3 a, float3 b, float3 c, bool behind) {
    SheetNear m;
    float2 k = nearest_on_edges(a, b, c);
    float3 face = cross(a, c - b), off = a * k.x - b - (c - b) * k.y;
    float size = length(face);
    m.on = k.x > 0.0f && k.x < 1.0f && k.y > 0.0f && k.y < 1.0f && size > 1e-3f * length(a) * length(c - b) ? 1u : 0u;
    m.n = face * ((behind ? -1.0f : 1.0f) / max(size, 1e-20f));
    m.gap = dot(off, m.n);
    m.shares = float4(1.0f - k.x, k.x, k.y - 1.0f, -k.y);
    return m;
}

// What a pair is now. The ways lead from the point that keeps it to its other three corners.
// Within a sheet in play, round contacts at the points can roll over one another.
// Unlike two intersecting triangles they always have an unambiguous way apart.
#define PAIR_ROUND 32u
#define PAIR_HELD 64u
SheetNear meet_pair(uint what, float3 a, float3 b, float3 c) {
    if ((what & PAIR_ROUND) != 0u) {
        float d = length(a);
        SheetNear m = { float4(1.0f, -1.0f, 0.0f, 0.0f), -a / max(d, 1e-12f), d, 1u };
        return m;
    }
    bool behind = (what & PAIR_BEHIND) != 0u;
    if ((what & PAIR_KIND) == PAIR_POINT) return meet_triangle(a, b, c, behind);
    if ((what & PAIR_KIND) == PAIR_EDGES) return meet_edges(a, b, c, behind);
    // Seen from the point a, with its own triangle as the other one.
    SheetNear m = meet_triangle(-a, b - a, c - a, behind);
    m.n = -m.n;
    m.shares = float4(-m.shares.y, -1.0f, -m.shares.z, -m.shares.w);
    return m;
}

// After so many turns cloth that goes through other cloth is taken out of it by its shape.
#define CROSSED_LONG 400u

// How much touches a point is known after its first step. Until then each pair takes it for this much, so that all of them together do not push too hard.
#define SHARED_FIRST 8.0f

// Give both sides the same state and forget all contact and stretch from the old placement.
void reset_point(FRAME, uint i, SheetState s) {
    F.states[2u * F.cloth_points + i] = s;
    F.states[i] = s;
    F.states[F.cloth_points + i] = s;
    uint more = F.points[i].more;
    for (uint part = 0u; part <= (more >> 24); part++) {
        uint stiff = part == 0u ? i : F.cloth_points + (more & 0xffffffu) + part - 1u;
        for (uint k = 0u; k < 8u; k++) F.eased[stiff * 8u + k] = packed_float3(float3(0.0f));
    }
    F.hear_counts[i] = F.meet_counts[i] = 0u;
    F.need_sums[i] = F.need_sums[F.cloth_points + i] = 0u;
    F.leans[2u * i].solid = F.leans[2u * i + 1u].solid = 0u;
    F.pair_counts[i] = 0u;
    F.pair_counts[F.cloth_points + i] = 0u;
    F.crossed[i] = CROSSED_LONG;
    F.cross_marks[i] = 1u;
    SheetMark mark = { s.x, s.y, s.z };
    F.marks[i] = mark;
    F.rests[F.bundle_of[i]].calm = 0.0f;
    F.rests[F.bundle_of[i]].rests = 0u;
}

// Puts points where `starts` has them, at rest.
KERNEL_LINE(sheet_start) {
    uint i = push.a + px.x;
    Anchor a = F.sheets[F.points[i].owner].anchor;
    float3 at = float3(F.starts[i]) - float3(a.at);
    SheetState s;
    s.x = a.x + sheet_units(at.x);
    s.y = a.y + sheet_units(at.y);
    s.z = a.z + sheet_units(at.z);
    s.light = F.points[i].light;
    s.v = packed_float3(float3(0.0f));
    s.shared = SHARED_FIRST;
    reset_point(F, i, s);
}

// Runs a sheet over from one fabric to another: `points`, `stiff`, `bends`, `creases` and `buttons` are between what they were and those of the same name with `_next`, by the share
// `push.b`. With `push.a` this begins from what they are now. Mass and stiffness run straight from one to the other, so a step carries whatever is between them.
KERNEL_LINE(sheet_change) {
    uint i = px.x;
    bool begins = push.a != 0u;
    float to = asfloat(push.b), from_ = 1.0f - to;
    if (push.c != 0u) {
        if (begins) F.buttons_from[i] = F.buttons[i];
        SheetButton b = F.buttons_next[i], had = F.buttons_from[i];
        b.gap = had.gap * from_ + b.gap * to;
        b.most = had.most * from_ + b.most * to;
        F.buttons[i] = b;
        return;
    }
    if (begins) F.points_from[i] = F.points[i];
    SheetPoint p = F.points_next[i], had = F.points_from[i], goal = p;
    if (p.light > 0.0f && had.light > 0.0f && to < 1.0f) p.light = 1.0f / (from_ / had.light + to / p.light);
    p.thick = had.thick * from_ + p.thick * to;
    p.grips = had.grips * from_ + p.grips * to;
    p.slides = had.slides * from_ + p.slides * to;
    p.loss = had.loss * from_ + p.loss * to;
    p.air = had.air * from_ + p.air * to;
    p.hard = had.hard * from_ + p.hard * to;
    p.hard_both = had.hard_both * from_ + p.hard_both * to;
    p.hard_shear = had.hard_shear * from_ + p.hard_shear * to;
    p.yields_weft = had.yields_weft * from_ + p.yields_weft * to;
    p.yields_warp = had.yields_warp * from_ + p.yields_warp * to;
    p.gives = had.gives * from_ + p.gives * to;
    p.eases = had.eases * from_ + p.eases * to;
    F.points[i] = p;
    // The numbers of a triangle count in steps of the point's.
    float hard = 1.0f / max(p.hard, 1e-30f), both = 1.0f / max(p.hard_both, 1e-30f), shear = 1.0f / max(p.hard_shear, 1e-30f), yields = 1.0f / max(p.yields_weft + p.yields_warp, 1e-30f);
    for (uint part = 0u; part <= p.more >> 24; part++) for (uint k = 0u; k < 8u; k++) {
        uint at = (part == 0u ? i : F.cloth_points + (p.more & 0xffffffu) + part - 1u) * 8u + k;
        if (begins) F.stiff_from[at] = F.stiff[at];
        SheetStiff a = F.stiff_from[at], b = F.stiff_next[at];
        float2 along = (float2(a.along & 0xffffu, a.along >> 16) * (had.hard * from_) + float2(b.along & 0xffffu, b.along >> 16) * (goal.hard * to)) * hard;
        float beside = (float(a.aslant & 1023u) * (had.hard_both * from_) + float(b.aslant & 1023u) * (goal.hard_both * to)) * both;
        float leans = (float((a.aslant >> 10) & 4095u) * (had.hard_shear * from_) + float((b.aslant >> 10) & 4095u) * (goal.hard_shear * to)) * shear;
        float gives = (float(a.aslant >> 22) * ((had.yields_weft + had.yields_warp) * from_) + float(b.aslant >> 22) * ((goal.yields_weft + goal.yields_warp) * to)) * yields;
        b.along = uint(round(along.x)) | (uint(round(along.y)) << 16);
        b.aslant = uint(round(beside)) | (uint(round(leans)) << 10) | (uint(round(gives)) << 22);
        F.stiff[at] = b;
    }
    for (uint n = p.bends & 0xffffffu; n < (p.bends & 0xffffffu) + (p.bends >> 24); n++) {
        if (begins) F.bends_from[n] = F.bends[n];
        SheetBend a = F.bends_from[n], b = F.bends_next[n];
        b.stiff = a.stiff * from_ + b.stiff * to;
        b.loss = a.loss * from_ + b.loss * to;
        F.bends[n] = b;
    }
    for (uint c = p.creases & 0xffffffu; c < (p.creases & 0xffffffu) + (p.creases >> 24); c++) {
        if (begins) F.creases_from[c] = F.creases[c];
        SheetCrease a = F.creases_from[c], b = F.creases_next[c];
        b.push = a.push * from_ + b.push * to;
        F.creases[c] = b;
    }
}

// Moves points and their speeds in one go, for a sheet that is carried off.
KERNEL_LINE(sheet_jump) {
    uint i = push.a + px.x;
    SheetInfo sheet = F.sheets[F.points[i].owner];
    SheetState s = F.states[sheet_side(F, push.b) + i];
    float3 at = turned_by(sheet.jump, sheet_way(sheet.was.x, sheet.was.y, sheet.was.z, s.x, s.y, s.z)) + float3(sheet.jump.at);
    s.x = sheet.anchor.x + sheet_units(at.x);
    s.y = sheet.anchor.y + sheet_units(at.y);
    s.z = sheet.anchor.z + sheet_units(at.z);
    s.v = packed_float3(turned_by(sheet.jump, s.v) + float3(sheet.goes));
    s.shared = SHARED_FIRST;
    reset_point(F, i, s);
}

// The points of solids that keep their shape: `push.a` is the solid.
KERNEL_LINE(sheet_place_solid) {
    SheetSolid b = F.solids[push.a];
    uint i = b.first_point + px.x;
    float3 at = F.solid_shapes[i];
    F.solid_points[i].now = packed_float3(turned_by(b.now, at) + float3(b.now.at));
    F.solid_points[i].before = packed_float3(turned_by(b.before, at) + float3(b.before.at));
}

// The ring of a point with this number, the first one for 0.
uint ring_of(FRAME, uint i, uint more, uint part) { return part == 0u ? i : F.all_points + (more & 0xffffffu) + part - 1u; }

// Only used when dressing. The surface vertices at the outsides of the hips
// and knees move with the skinned body, including when a foot leaves the ground.
uint on_body(FRAME, SheetSolid body, float3 goal) {
    float least = 1e9f;
    uint hit = 0u;
    for (uint j = body.first_point; j < body.first_point + body.points; j++) {
        float3 to = float3(F.solid_points[j].before) - goal;
        float d = dot(to, to);
        if (d < least) { least = d; hit = j; }
    }
    return hit + F.cloth_points;
}

// Finds the place of each point on the solid `push.c` from which it follows it. `push.a` is the first point of the sheet, and `push.b` the side of the states.
KERNEL_LINE(sheet_cling) {
    uint i = push.a + px.x;
    SheetSolid b = F.solids[push.c];
    float3 me = from_place(F.sheets[F.points[i].owner], F.states[sheet_side(F, push.b) + i], float3(0.0f));
    float hips = asfloat(push.d);
    if (hips > 0.0f && me.y < hips && abs(me.x) < 0.36f * hips) {
        SheetInfo sheet = F.sheets[F.points[i].owner];
        float3 mirror = float3(-1.0f, 1.0f, 1.0f);
        uint left = on_body(F, b, mirror * float3(sheet.hip));
        uint right = on_body(F, b, sheet.hip);
        uint knee_left = on_body(F, b, mirror * float3(sheet.knee));
        uint knee_right = on_body(F, b, sheet.knee);
        float3 middle = 0.5f * (float3(F.solid_points[left - F.cloth_points].before) + float3(F.solid_points[right - F.cloth_points].before));
        float3 rel = me - middle;
        SheetCling swing = { left, right, knee_left, rel.x, rel.y, rel.z, knee_right, hips };
        F.clings[i] = swing;
        return;
    }
    float least = 1e9f;
    uint near_ = 0u;
    for (uint k = 0u; k < b.points; k++) {
        float3 off = float3(F.solid_points[b.first_point + k].before) - me;
        float far_ = dot(off, off);
        if (far_ >= least) continue;
        least = far_;
        near_ = b.first_point + k;
    }
    SheetCling c = { near_ + F.cloth_points, near_ + F.cloth_points, near_ + F.cloth_points, 0.0f, 0.0f, 0.0f, 0u, 0.0f };
    float3 at = float3(F.solid_points[near_].before) - me;
    uint more = F.points[c.a].more;
    least = 1e9f;
    for (uint n = 0u; n < 8u * (1u + (more >> 24)); n++) {
        SheetRing r = F.rings[ring_of(F, c.a, more, n >> 3)];
        uint to_b = r.to[n & 7u], to_c = r.to[(n + 1u) & 7u] & RING_POINT;
        if ((to_b & RING_JOINED) == 0u) continue;
        to_b &= RING_POINT;
        float3 u = float3(F.solid_points[to_b - F.cloth_points].before) - me, v = float3(F.solid_points[to_c - F.cloth_points].before) - me;
        float2 s = nearest_shares(at, u, v);
        float far_ = length(at + (u - at) * s.x + (v - at) * s.y);
        if (far_ >= least) continue;
        least = far_;
        // Store a distance along each axis of the triangle. A thin triangle can
        // otherwise extrapolate by hundreds of edge lengths as a joint flexes.
        float3 e = u - at, f = v - at, face = cross(e, f);
        float size = max(dot(face, face), 1e-20f);
        c.b = to_b;
        c.c = to_c;
        float3 tangent = e / max(length(e), 1e-12f);
        c.second = dot(-at, tangent);
        c.third = dot(-at, cross(face / sqrt(size), tangent));
        c.high = -dot(at, face) / sqrt(size);
    }
    F.clings[i] = c;
}

float3 cling_at(float3 a, float3 b, float3 c, SheetCling k) {
    float3 t = b - a, n = cross(t, c - a);
    t /= max(length(t), 1e-12f);
    n /= max(length(n), 1e-12f);
    return a + t * k.second + cross(n, t) * k.third + n * k.high;
}

// A ring with an unpaired edge ends at a cuff, hem, neck or opening.
bool open_ring(FRAME, uint i) {
    SheetPoint p = F.points[i];
    for (uint part = 0u; part <= (p.more >> 24); part++) {
        SheetRing ring = F.rings[ring_of(F, i, p.more, part)];
        for (uint k = 0u; k < 8u; k++) if ((ring.to[k] & RING_END) != 0u) return true;
    }
    return false;
}

// On an outfit change, find what covers each point and how many layers are
// beneath it. Ease the spacing out across an opening like the hem of a jacket.
KERNEL_LINE(sheet_cover) {
    uint i = px.x, from_ = sheet_side(F, push.a);
    SheetInfo sheet = F.sheets[F.points[i].owner];
    if ((sheet.state & (SHEET_WORN | SHEET_AWAY)) != SHEET_WORN) return;
    SheetState s = F.states[from_ + i];
    float over = 0.0f, under = 0.0f;
    for (uint j = 0u; j < push.b; j++) {
        SheetInfo other = F.sheets[j];
        if ((other.state & (SHEET_WORN | SHEET_AWAY)) != SHEET_WORN || other.wearer != sheet.wearer || other.order == sheet.order) continue;
        float d = 1.0f;
        for (uint k = other.first; k < other.first + other.count; k++) {
            float3 off = way_to(s, F.states[from_ + k]);
            d = min(d, dot(off, off));
        }
        float amount = 1.0f - smoothstep(0.020f, 0.040f, sqrt(d));
        if (other.order > sheet.order) over = max(over, amount);
        else under += amount;
    }
    F.coverage[i] = packed_float2(over, under);
}

float3 over_leg(float3 p, float3 hip, float3 knee, float3 n, float3 front, float size) {
    float3 line = knee - hip;
    float t = clamp(dot(p - hip, line) / max(dot(line, line), 1e-7f), 0.0f, 1.0f);
    float3 off = p - hip - line * t;
    float distance = length(off);
    float r = size * (0.112f + 0.012f * max(0.0f, dot(n, front)) - 0.014f * t);
    // As a knee rises the thigh becomes nearly parallel to the way the cloth
    // slides. A radial push then clears only a fraction of the overlap.
    float slide = clamp(dot(off, n) / max(distance, 1e-6f), 0.48f, 0.91f);
    return p + n * (smoothstep(0.0f, 0.26f, t) * max(r - distance, 0.0f) / slide);
}

// The opening spans two legs. Use the hips for direction and both knees for translation.
float3 skirt_at(float3 a, float3 b, float3 c, float3 d, SheetCling k, float clearance, float3 rest) {
    float3 up = float3(0.0f, 1.0f, 0.0f);
    float3 flat = float3(1.0f, 0.0f, 1.0f);
    float3 side = (b - a) * flat;
    float3 across = length(side) > 1e-6f ? normalize(side) : float3(1.0f, 0.0f, 0.0f);
    float3 front = cross(across, up);
    float3 mid = (a + b) * 0.5f;
    float drop = clamp(-k.third / (0.52f * k.hips), 0.0f, 1.0f);
    float size = k.hips;
    float lift = clamp(0.5f * (c.y + d.y) - mid.y + 0.51f * size, 0.0f, 0.35f * size);
    float y = k.third + lift * drop;
    // Interpolate between the two thigh centers at this height. The opening
    // widens along the line between them, even when one foot is far ahead.
    float3 hip = mid + front * (0.022f * size) - up * (0.043f * size);
    float3 reach = 0.095f * size * across;
    float3 margin = 0.043f * size * across;
    float lo = clamp((hip.y - mid.y - y) / max(hip.y - c.y, 0.14f * size), 0.0f, 1.0f);
    float hi = clamp((hip.y - mid.y - y) / max(hip.y - d.y, 0.14f * size), 0.0f, 1.0f);
    float3 left = mix(hip - reach, c + margin, lo);
    float3 right = mix(hip + reach, d - margin, hi);
    float3 span = 0.5f * (right - left) * flat;
    float3 center = (0.5f * (left + right) - mid) * flat;
    float3 radial = across * k.second + front * k.high;
    float3 ray = radial + front * min(0.0f, k.high * 0.55f);
    float3 n = ray / max(length(ray), 1e-7f);
    float along = max(length(span), 1e-6f);
    float3 axis = span / along;
    float wide = max(0.193f * size, along + 0.122f * size);
    float deep = (0.169f + 0.026f * max(0.0f, -dot(n, front))) * size;
    float3 hem = center + n * deep + axis * (dot(n, axis) * (wide - deep));
    float soft = smoothstep(0.025f, 0.41f, drop);
    // With both knees ahead, the shins fold up under the back edge. Take up
    // length there, leaving the front free to drape over the knees.
    float ahead = min(dot(c - hip, front), dot(d - hip, front));
    y += clamp(ahead - 0.018f * size, 0.0f, 0.115f * size) * drop * smoothstep(-0.15f, 0.8f, -dot(n, front));
    float3 p = mid + up * y + mix(radial, hem, soft);
    p = over_leg(p, hip - reach, c + margin, n, front, size);
    p = over_leg(p, hip + reach, d - margin, n, front, size);
    // Only open the front as far as a knee has advanced from the fitting pose.
    float advance = max(dot(c - a, front), dot(d - b, front)) - rest.z;
    float stride = clamp(advance / max(length(rest), 1e-6f), 0.0f, 1.0f);
    return p + front * (clearance * stride * max(dot(n, front), 0.0f));
}

#include "core/skinning.h"

// Travel in meters allowed while a panel still follows the same skin.
#define FIT_CLEARANCE 0.004f
#define FIT_TIGHT 0.035f
#define FIT_LOOSE 0.075f

// Blending different rotations can collapse the volume at a bent joint.
// Keep the garment's clearance while it still lies over the same patch.
float3 fitted_target(float3 p, float3 a, float3 b, float3 c, SheetCling k) {
    if (k.hips > 0.0f || k.high <= 0.0f) return p;
    float3 n = cross(b - a, c - a);
    n /= max(length(n), 1e-12f);
    float3 shift = cling_at(a, b, c, k) - p;
    float gap = dot(shift, n);
    float share = 1.0f - smoothstep(FIT_TIGHT, FIT_LOOSE, length(shift - n * gap));
    return p + n * (share * clamp(gap, 0.0f, k.high));
}

// Points that follow a solid get the speed that takes them along with it in this frame.
// The low bits of push.b select the state side and tight fit. The high bits
// give the first binding plus one. push.c and push.d are the two pose offsets.
KERNEL_LINE(sheet_follow) {
    uint i = push.a + px.x;
    SheetCling k = F.clings[i];
    SolidPoint a = F.solid_points[k.a - F.cloth_points], b = F.solid_points[k.b - F.cloth_points], c = F.solid_points[k.c - F.cloth_points];
    SheetInfo sheet = F.sheets[F.points[i].owner];
    float3 before, now;
    // Use the garment's own bone weights for its target. A nearby triangle
    // of the body supplies contact normals but may belong to another limb.
    uint binding = push.b >> 2;
    if (binding != 0u) {
        SolidRest r = F.bindings[binding - 1u + px.x];
        now = fitted_target(on_bones(F, r, push.c), a.now, b.now, c.now, k);
        before = fitted_target(on_bones(F, r, push.d), a.before, b.before, c.before, k);
    } else if (k.hips > 0.0f) {
        SolidPoint d = F.solid_points[k.d - F.cloth_points];
        // The profile's cubic curve starts flush at the hips. Its other
        // three control values give forward clearance down to the knee.
        float3 rest = float3(sheet.knee) - float3(sheet.hip);
        float t = clamp(-k.third / max(-rest.y, 1e-6f), 0.0f, 1.0f);
        float u = 1.0f - t;
        float clearance = dot(float3(sheet.front), float3(3.0f * u * u * t, 3.0f * u * t * t, t * t * t));
        before = skirt_at(a.before, b.before, c.before, d.before, k, clearance, rest);
        now = skirt_at(a.now, b.now, c.now, d.now, k, clearance, rest);
    } else {
        before = cling_at(a.before, b.before, c.before, k);
        now = cling_at(a.now, b.now, c.now, k);
    }
    SheetState s = F.states[sheet_side(F, push.b & 1u) + i];
    if ((sheet.state & (SHEET_WORN | SHEET_SLIDING)) != 0u) {
        // The fourth state holds the point on the moving skin for both solvers.
        // Its normal, clearance and mobility take the places of speed, share and inverse mass.
        float3 at = now - float3(sheet.anchor.at);
        float3 n = cross(float3(b.now) - float3(a.now), float3(c.now) - float3(a.now));
        if (k.hips > 0.0f) {
            float3 side = (float3(b.now) - float3(a.now)) * float3(1.0f, 0.0f, 1.0f);
            n = side * k.second + cross(side, float3(0.0f, 1.0f, 0.0f)) * k.high;
            k.high = 0.018f;
        }
        s.x = sheet.anchor.x + sheet_units(at.x);
        s.y = sheet.anchor.y + sheet_units(at.y);
        s.z = sheet.anchor.z + sheet_units(at.z);
        s.v = packed_float3(n / max(length(n), 1e-12f));
        // The closed body can extend into an authored garment where the
        // underlying skin was omitted. Preserve the fitted surface there.
        s.shared = (sheet.state & SHEET_FITTED) != 0u ? max(k.high, FIT_CLEARANCE) : k.high;
        // Keep the opening free to catch without letting the entire hem fly out.
        float mobility = k.hips > 0.0f ? 0.49f : max(open_ring(F, i) ? 1.0f : 0.0f, smoothstep(0.004f, 0.026f, k.high));
        s.light = (push.b & 2u) != 0u ? 0.0f : mobility * (1.0f - F.coverage[i].x);
        F.states[3u * F.cloth_points + i] = s;
        // Pair the last good position with the motion of its patch of skin.
        F.states[2u * F.cloth_points + i].v = packed_float3((now - before) / F.seconds);
        return;
    }
    float3 at = before - float3(sheet.anchor.at);
    s.x = sheet.anchor.x + sheet_units(at.x);
    s.y = sheet.anchor.y + sheet_units(at.y);
    s.z = sheet.anchor.z + sheet_units(at.z);
    s.v = packed_float3((now - before) / F.seconds);
    s.light = 0.0f;
    s.shared = 0.0f;
    F.states[sheet_side(F, push.b & 1u) + i] = s;
    F.rests[F.bundle_of[i]].calm = 0.0f;
    F.rests[F.bundle_of[i]].rests = 0u;
}

// The points of a bundle, as the first one and how many there are of them.
#define BUNDLE_FIRST 0xffffffu
uint bundle_size(uint v) { return v >> 24; }

// Counts what had no room in one of the lists, which could go through each other then.
void lose(FRAME, uint list) { atomic_add(F.held[HELD_LOST + list], 1u); }

// The point that this thread has when a shader goes over all bundles in the list, or NO_POINT.
uint listed_point(FRAME, uint k) {
    if (k / BUNDLE >= F.plan[0].ready) return NO_POINT;
    uint v = F.awake[k / BUNDLE];
    return k % BUNDLE < bundle_size(v) ? (v & BUNDLE_FIRST) + k % BUNDLE : NO_POINT;
}

bool is_solved(SheetInfo sheet) { return (sheet.state & (SHEET_AWAY | SHEET_FOLLOWS)) == 0u; }
// Whether a point takes part in the search that is going on.
bool looks_now(FRAME, uint i) { return F.rests[F.bundle_of[i]].listed == 2u; }

// Takes a bundle into the list, where it counts from the next turn on that may begin with a search.
void list_bundle(FRAME, uint b) { if (F.rests[b].listed == 0u && atomic_claim(F.rests[b].listed, 0u, 1u) == 0u) F.awake[atomic_add(F.plan[0].awake, 1u)] = F.bundles[b]; }

// Has a bundle that rests move again. It begins with a whole turn.
void wake_bundle(FRAME, uint b) {
    if (F.rests[b].rests == 0u) return;
    F.rests[b].calm = 0.0f;
    atomic_and(F.rests[b].rests, 0u);
    list_bundle(F, b);
}

// What a bundle calls those next to it for the next frame: 2 has them move with it, and 1 has them listed. One that creeps calls them only in the frames in which it has crept another
// REST_MOVES. That is enough for them to follow, and else a creep anywhere would keep all of the cloth awake.
uint call_of(FRAME, uint b) { return F.rests[b].calm < 0.5f * F.seconds ? 2u : F.rests[b].rests == 0u ? 1u : 0u; }
void call_bundle(FRAME, uint b, uint call) { if (F.rests[b].called < call) atomic_most(F.rests[b].called, call); }
// Meters a second of a point that wakes what rests next to it within a turn, and how fast something in millimeters a second has to go against cloth that rests to wake it before it gets there.
#define WAKE_SPEED 0.05f
#define WAKE_RUSH 50u

bool has_moved(Placement a, Placement b) { return distance(float3(a.x), float3(b.x)) + distance(float3(a.y), float3(b.y)) + distance(float3(a.z), float3(b.z)) + distance(float3(a.at), float3(b.at)) > 0.0f; }

// How many groups of threads so many of them are.
uint groups_of(uint threads) { return (threads + 63u) / 64u; }

// Decides which searches come before the turn number `push.b`, which begins when `push.a` of the frame has passed. They come after so many turns, and as soon as something hit cloth
// or slipped so far that things could touch that no search has seen.
KERNEL_LINE(sheet_plan) {
    if (px.x > 0u) return;
    SheetPlan p = F.plan[0];
    if (push.b == 0u) {
        F.held[HELD_FINDS] = p.finds;
        F.held[HELD_LOOKS] = p.looks;
        F.held[HELD_NEARS] = p.nears;
        p.finds = p.looks = p.stops = 0u;
    }
    p.slid += p.slips * F.turns_apart;
    p.joined = push.b == 0u || p.awake != p.ready ? 1u : 0u;
    p.ready = p.awake;
    p.look = p.joined != 0u || push.b >= p.looked + F.look_turns || float(p.strays) > F.stray_most * 1e6f ? 1u : 0u;
    bool find = p.look != 0u || push.b >= p.found + F.find_turns || float(p.off) > F.off_most * 1e6f || float(p.slid) > F.slid_most * 1e6f;
    if (find) {
        p.known ^= 1u;
        p.slid = 0u;
        p.finds++;
        p.passed = push.b == 0u ? F.find_turns : push.b - p.found;
        p.found = push.b;
        p.since = asfloat(push.a);
    }
    if (p.look != 0u) {
        p.looks++;
        p.looked = push.b;
        p.gone = asfloat(push.a);
        p.bales = p.bundles = p.nears = 0u;
    }
    p.off = p.strays = p.slips = p.corners = p.edges = p.crosses = p.sides = 0u;
    // What the lists of this search decide is counted by those who fill them.
    uint bales = F.all_bundles / BUNDLE;
    p.sort[0] = find ? groups_of(p.ready * BUNDLE + F.all_points - F.cloth_points) : 0u;
    p.bundle[0] = p.look != 0u ? groups_of(F.all_bundles) : 0u;
    p.bale[0] = p.look != 0u ? groups_of(bales) : 0u;
    p.meet_bales[0] = p.look != 0u ? groups_of(F.cloth_bundles / BUNDLE * bales) : 0u;
    p.sift[0] = find && p.look == 0u ? groups_of(min(p.nears, F.nears_most)) : 0u;
    p.steps[0] = groups_of(p.ready * BUNDLE);
    p.each[0] = find ? p.steps[0] : 0u;
    p.meet_bundles[0] = p.meet_points[0] = p.cross[0] = p.corner[0] = p.edge[0] = p.side[0] = 0u;
    p.sort[1] = p.sort[2] = p.bundle[1] = p.bundle[2] = p.bale[1] = p.bale[2] = p.meet_bales[1] = p.meet_bales[2] = p.meet_bundles[1] = p.meet_bundles[2] = p.meet_points[1] = p.meet_points[2] = 1u;
    p.sift[1] = p.sift[2] = p.cross[1] = p.cross[2] = p.corner[1] = p.corner[2] = p.edge[1] = p.edge[2] = p.side[1] = p.side[2] = p.each[1] = p.each[2] = p.steps[1] = p.steps[2] = 1u;
    F.plan[0] = p;
}

// A direction in 22 bits, and back.
uint pack_flat(float3 n, float slab) {
    float2 o = n.xy / max(abs(n.x) + abs(n.y) + abs(n.z), 1e-20f);
    if (n.z < 0.0f) o = float2((1.0f - abs(o.y)) * (o.x < 0.0f ? -1.0f : 1.0f), (1.0f - abs(o.x)) * (o.y < 0.0f ? -1.0f : 1.0f));
    return uint(round((o.x + 1.0f) * 1023.0f)) | (uint(round((o.y + 1.0f) * 1023.0f)) << 11) | (min(uint(slab / FLAT_STEP) + 1u, 1023u) << 22);
}
float3 flat_normal(uint v) {
    float2 o = float2(float(v & 2047u), float((v >> 11) & 2047u)) / 1023.0f - 1.0f;
    float3 n = float3(o.x, o.y, 1.0f - abs(o.x) - abs(o.y));
    if (n.z < 0.0f) n = float3((1.0f - abs(o.y)) * (o.x < 0.0f ? -1.0f : 1.0f), (1.0f - abs(o.x)) * (o.y < 0.0f ? -1.0f : 1.0f), n.z);
    return normalize(n);
}
// How far a flat_ surface leaves its plane. The normal has lost a little.
float flat_slab(uint v) { return float(v >> 22) * FLAT_STEP; }

// The neighbours of a point as seen from it. Bits of `joined` tell of triangles, as in RING_JOINED, and those of `edges` of neighbours that are not there twice, as the first
// one of a ring that closes before its last place.
struct RingWays { float3 at[8]; uint to[8]; uint joined, edges; };

// Which neighbours of a ring have an edge that counts, once each.
uint ring_edges(uint joined, uint to[8]) {
    uint edges = (joined | (joined << 1)) & 255u;
    UNROLL for (uint k = 1u; k < 8u; k++) if (to[k] == to[0]) edges &= ~(1u << k);
    return (joined >> 7) != 0u ? edges | 1u : edges;
}

// The most that `edge_stands_out` can give for each edge of a ring, whatever is there, as `SheetNode.stands` has it.
uint ring_stands(RingWays w) {
    uint stands = 0u;
    for (uint k = 0u; k < 8u; k++) {
        if (((w.edges >> k) & 1u) == 0u) continue;
        float3 to = w.at[k], sum = float3(0.0f);
        float most = 0.0f;
        for (uint side = 0u; side < 2u; side++) {
            uint corner = (side == 0u ? k + 1u : k + 7u) & 7u;
            if (((w.joined >> (side == 0u ? k : corner)) & 1u) == 0u) {
                most += 0.05f;
                continue;
            }
            float3 across = w.at[corner];
            across -= to * (dot(across, to) / dot(to, to));
            sum += across / max(length(across), 1e-9f);
        }
        stands |= min(uint((most + length(sum)) / STAND_STEP) + 1u, 15u) << (4u * k);
    }
    return stands;
}

// How far from a point those parts of its triangles reach that are nearer to it than to their other corners, the normal there, and how far they leave the plane across it.
struct RingShape { float size, slab; float3 n; uint stands; };
RingShape ring_shape(FRAME, uint from_, uint i, SheetState s, uint more) {
    RingShape r;
    r.size = r.slab = 0.0f;
    r.stands = 0u;
    float3 face = float3(0.0f), at[8];
    uint joined = 0u;
    for (uint part = 0u; part <= more >> 24; part++) {
        SheetRing ring = F.rings[ring_of(F, i, more, part)];
        joined = 0u;
        if (i < F.cloth_points) {
            UNROLL for (uint k = 0u; k < 8u; k++) at[k] = way_to(s, F.states[from_ + (ring.to[k] & RING_POINT)]);
        } else {
            float3 me = F.solid_points[i - F.cloth_points].now;
            UNROLL for (uint k = 0u; k < 8u; k++) at[k] = float3(F.solid_points[(ring.to[k] & RING_POINT) - F.cloth_points].now) - me;
        }
        UNROLL for (uint k = 0u; k < 8u; k++) {
            float3 a = at[k], b = at[(k + 1u) & 7u];
            r.size = max(r.size, 0.5f * length(a));
            if ((ring.to[k] & RING_JOINED) == 0u) continue;
            joined |= 1u << k;
            r.size = max(r.size, length(a + b) / 3.0f);
            face += cross(a, b);
        }
        if (part > 0u) continue;
        RingWays w;
        UNROLL for (uint k = 0u; k < 8u; k++) {
            w.to[k] = ring.to[k] & RING_POINT;
            w.at[k] = at[k];
        }
        w.joined = joined;
        w.edges = ring_edges(joined, w.to);
        r.stands = ring_stands(w);
    }
    r.n = face / max(length(face), 1e-20f);
    if (length(face) < 1e-20f) r.n = float3(0.0f, 1.0f, 0.0f);
    UNROLL for (uint k = 0u; k < 8u; k++) {
        r.slab = max(r.slab, 0.5f * abs(dot(at[k], r.n)));
        if (((joined >> k) & 1u) != 0u) r.slab = max(r.slab, abs(dot(at[k] + at[(k + 1u) & 7u], r.n)) / 3.0f);
    }
    if ((more >> 24) != 0u) r.slab = r.size;
    // As much as a normal in 22 bits can be off.
    r.slab += 0.002f * r.size;
    return r;
}

// Writes down where all points are that cloth could touch in this frame and how they go. What rests or stands is where it was. `push.c` is the number of the turn.
KERNEL_LINE(sheet_sort) {
    uint listed = F.plan[0].ready * BUNDLE, i = px.x < listed ? listed_point(F, px.x) : F.cloth_points + px.x - listed;
    if (i >= F.all_points) return;
    if (i >= F.cloth_points && push.c != 0u && distance(float3(F.solid_points[i - F.cloth_points].now), float3(F.solid_points[i - F.cloth_points].before)) == 0.0f) return;
    if (px.x < listed && px.x % BUNDLE == 0u) F.rests[F.bundle_of[i]].listed = 2u;
    SheetPoint p = F.points[i];
    SheetState s = sheet_state(F, push.a, i, asfloat(push.b));
    SheetNode n = { s.x, s.y, s.z, 0.0f, s.v, 0u, 0u };
    bool there = true;
    if (i >= F.cloth_points) {
        // A solid can push the cloth beyond its last reported bounds within this frame.
        SolidPoint q = F.solid_points[i - F.cloth_points];
        float3 a = q.before, b = q.now;
        there = F.solids[p.owner].there != 0u && all(max(a, b) > F.low) && all(min(a, b) < F.high);
    }
    if (there) {
        RingShape shape = ring_shape(F, sheet_side(F, push.a), i, s, p.more);
        n.flat_ = pack_flat(shape.n, shape.slab);
        n.size = shape.size * 1.001f + 1e-5f;
        n.stands = shape.stands;
        uint fast = uint(min(length(float3(s.v)) * 1000.0f, 1e6f));
        // Asking first is quicker than having all points wait for each other.
        if (i >= F.cloth_points && F.held[HELD_FAST] < fast) atomic_most(F.held[HELD_FAST], fast);
    }
    F.nodes[i] = n;
    if (i >= F.cloth_points) return;
    F.crossed[i] = F.cross_marks[i] != 0u ? min(F.crossed[i] + F.plan[0].passed, 100000u) : 0u;
    F.cross_marks[i] = F.cross_counts[i] = F.find_counts[i] = F.skins[i] = 0u;
    if (F.plan[0].look == 0u) return;
    SheetBase b = { s.x, s.y, s.z, s.v };
    F.bases[i] = b;
}

struct SheetFound { SheetPair of[PAIRS_MOST]; float soon[PAIRS_MOST]; uint count, solids; };
// So many of the pairs of a point are with solids at most. A few hold it off as well as many, and the corners of a fine mesh must not take the room of the cloth on the other side.
#define SOLIDS_MOST 6u

// Keeps the pairs that will touch first. `soon` is how near the two are in two turns if nothing hits them.
void keep_pair(FRAME, INOUT(SheetFound) f, uint what, uint a, uint b, uint c, float soon) {
    bool solid = max(a, max(b, c)) >= F.cloth_points;
    uint at = f.count;
    if (at == PAIRS_MOST || (solid && f.solids == SOLIDS_MOST)) {
        // The one that would touch last makes room, among those with solids when there are enough of these.
        at = PAIRS_MOST;
        for (uint k = 0u; k < f.count; k++) {
            bool other = max(f.of[k].a, max(f.of[k].b, f.of[k].c)) >= F.cloth_points;
            if ((other || !solid || f.solids < SOLIDS_MOST) && (at == PAIRS_MOST || f.soon[k] > f.soon[at])) at = k;
        }
        bool it_was_solid = max(f.of[at].a, max(f.of[at].b, f.of[at].c)) >= F.cloth_points;
        if (soon >= f.soon[at] ? !solid && soon < 0.0f : !it_was_solid && f.soon[at] < 0.0f) lose(F, LIST_PAIRS);
        if (soon >= f.soon[at]) return;
        if (it_was_solid) f.solids--;
    } else f.count++;
    if (solid) f.solids++;
    f.of[at].what = what;
    f.of[at].a = a;
    f.of[at].b = b;
    f.of[at].c = c;
    f.of[at].push = 0.0f;
    f.of[at].drag = packed_float3(float3(0.0f));
    f.of[at].stop = 0.0f;
    f.soon[at] = soon;
}

float3 speed_of(FRAME, uint i) { return F.nodes[i].v; }

// How far apart the middles of two pieces of cloth lie when they touch, or the middle of one and the skin of a solid.
float pair_thickness(FRAME, SheetPoint p, SheetPoint q, bool solid) {
    float gap = solid ? max(0.5f * p.thick, q.thick) : 0.5f * (p.thick + q.thick);
    return max(gap, F.least_gap);
}

// In play a sheet meets itself at points. Their search radii change
// under tension. Cap the contact distance at the spacing on the bolt so
// stretching the cloth cannot inflate the folds it is pulled through.
float round_gap(SheetNode a, SheetNode b) { return 1.6f * min(a.size, b.size); }
float rest_gap(SheetPoint p, SheetPoint q) { return min(p.spacing, q.spacing); }
// nearest_pass sweeps both points. Keep the spare for a change of speed
// inside their two radii so a fast corner cannot pair up a whole heap.
float round_reach(SheetNode a, SheetNode b, float reach) { return min(round_gap(a, b) + reach, 2.0f * min(a.size, b.size)); }

float touch_soon(FRAME, float gap, float3 speed, float3 n) { return gap + 2.0f * F.dt * float(F.turn) * dot(speed, n); }
// Whether two things may touch until pairs are found again, as far as their speeds tell. What hits something in that time gets another speed, for which there is `spare`.
bool may_touch(FRAME, float gap, float3 speed, float3 n, float spare) { return gap - 1.3f * F.find_seconds * max(0.0f, -dot(speed, n)) < spare; }

RingWays ring_ways(FRAME, SheetNode from_, uint ring) {
    SheetRing r = F.rings[ring];
    RingWays w;
    w.joined = 0u;
    UNROLL for (uint k = 0u; k < 8u; k++) {
        w.to[k] = r.to[k] & RING_POINT;
        w.joined |= (r.to[k] >> 31) << k;
    }
    UNROLL for (uint k = 0u; k < 8u; k++) w.at[k] = way_to_node(from_, F.nodes[w.to[k]]);
    w.edges = ring_edges(w.joined, w.to);
    return w;
}

bool ring_has(FRAME, uint i, uint more, uint other) {
    bool has = false;
    for (uint part = 0u; part <= more >> 24; part++) {
        SheetRing r = F.rings[ring_of(F, i, more, part)];
        UNROLL for (uint k = 0u; k < 8u; k++) has = has || (r.to[k] & RING_POINT) == other;
    }
    return has;
}

bool is_one_of(uint i, uint3 t) { return i == t.x || i == t.y || i == t.z; }

// Edges that draw back from each other by less than this together lie flat, and the points around them do what they would do.
#define EDGES_STAND 0.06f

// Whether the surface at the edge to a neighbour draws back on both sides from what lies in the way of `n`, and by how much, or below zero when it does not. That is an edge from `end_a` to
// `end_b`, and a triangle that has one of these as its corner leans towards it however sharply the cloth is folded there.
float edge_stands_out(RingWays w, uint k, float3 n, uint end_a, uint end_b) {
    float3 to = w.at[k];
    float sum = 0.0f;
    for (uint side = 0u; side < 2u; side++) {
        uint corner = (side == 0u ? k + 1u : k + 7u) & 7u;
        if (w.to[corner] == end_a || w.to[corner] == end_b) {
            sum += EDGES_STAND;
            continue;
        }
        // Cloth ends here.
        if (((w.joined >> (side == 0u ? k : corner)) & 1u) == 0u) {
            sum += 0.05f;
            continue;
        }
        float3 across = w.at[corner];
        across -= to * (dot(across, to) / dot(to, to));
        sum -= dot(across, n) / max(length(across), 1e-9f);
    }
    // On a slope one side leans towards the other thing as much as the other side draws back. In a valley both do, and what comes near meets them before the edge.
    return sum < -0.04f ? -1.0f : max(sum, 0.0f);
}

// Pieces of one sheet, or sheets of one wearer, lie on each other in an order: from the outside, whether the one here is below the other, or 0 where nobody knows.
// The order holds where both have their outsides `n` and `its_n` on the same side. Front and back of a sleeve that is pressed flat face each other with their insides.
int lies_below(SheetInfo sheet, SheetPoint p, float3 n, SheetInfo theirs, SheetPoint q, float3 its_n) {
    if (dot(n, its_n) < 0.5f) return 0;
    uint mine = sheet.order * 16u + p.rank, other = theirs.order * 16u + q.rank;
    if (mine == other || p.rank == SHEET_MIXED || q.rank == SHEET_MIXED || (p.owner != q.owner && (theirs.wearer == 0u || theirs.wearer != sheet.wearer))) return 0;
    return mine < other ? 1 : -1;
}

// Where two pieces of cloth are at the same place, nothing in it tells which side is right. Then the sheet with the higher number lies outside of the other one, pieces of one sheet that
// look at each other have their outsides together, and among others the point with the higher number is outside. Gives the way for the first of the two.
#define SAME_PLACE 1e-7f
float3 way_apart(SheetPoint p, SheetPoint q, uint i, uint other, float3 my_n, float3 its_n) {
    bool outside = p.owner != q.owner ? p.owner > q.owner : dot(my_n, its_n) < 0.0f || i > other;
    return outside ? its_n : -my_n;
}

bool long_crossed(FRAME, uint i) { return F.crossed[i] >= CROSSED_LONG && F.cross_marks[i] != 0u; }

// The parts of a box: how far it reaches from some place, and between which speeds.
struct BoxSpan { float3 low, high, slow, fast; };

BoxSpan no_span() {
    BoxSpan s;
    s.low = s.slow = float3(1e9f);
    s.high = s.fast = float3(-1e9f);
    return s;
}

void widen(INOUT(BoxSpan) s, float3 low, float3 high, float3 slow, float3 fast) {
    s.low = min(s.low, low);
    s.high = max(s.high, high);
    s.slow = min(s.slow, slow);
    s.fast = max(s.fast, fast);
}

// The box around a span that is measured from the place x, y, z. With 0 for `what` nothing is in it.
SheetBox box_of(BoxSpan s, uint x, uint y, uint z, uint what) {
    SheetBox b;
    b.x = x;
    b.y = y;
    b.z = z;
    b.half_ = b.v = b.veer = packed_float3(float3(0.0f));
    b.what = what;
    b.rush = 0u;
    if (what == 0u) return b;
    float3 middle = (s.low + s.high) * 0.5f;
    b.x += sheet_units(middle.x);
    b.y += sheet_units(middle.y);
    b.z += sheet_units(middle.z);
    b.half_ = packed_float3((s.high - s.low) * 0.5f + 1e-6f);
    b.v = packed_float3((s.slow + s.fast) * 0.5f);
    b.veer = packed_float3((s.fast - s.slow) * 0.5f + 1e-4f);
    return b;
}

float3 way_to_box(SheetBox a, SheetBox b) { return sheet_way(a.x, a.y, a.z, b.x, b.y, b.z); }

// Calls the bundles next to a point of the bundle `b`, or with 0 takes them into the list.
void call_ring(FRAME, uint b, uint i, uint call) {
    uint more = F.points[i].more;
    for (uint part = 0u; part <= more >> 24; part++) {
        SheetRing r = F.rings[ring_of(F, i, more, part)];
        for (uint k = 0u; k < 8u; k++) {
            uint other = F.bundle_of[r.to[k] & RING_POINT];
            if (other == b) continue;
            if (call == 0u) list_bundle(F, other);
            else call_bundle(F, other, call);
        }
    }
}

// Puts a box around the parts of the triangles that are nearest to the points of each bundle.
KERNEL_LINE(sheet_bundle) {
    if (px.x >= F.all_bundles || (px.x < F.cloth_bundles && F.rests[px.x].listed != 2u)) return;
    uint first = F.members[px.x * BUNDLE], what = 0u;
    BoxSpan span = no_span();
    SheetNode mid = { 0u, 0u, 0u, 0.0f, packed_float3(float3(0.0f)), 0u, 0u };
    if (first != NO_POINT) mid = F.nodes[first];
    bool round_ = push.a != 0u && first < F.cloth_points;
    if (round_) round_ = (F.sheets[F.points[first].owner].state & (SHEET_WORN | push.b)) != SHEET_WORN;
    for (uint part = 0u; part < BUNDLE && first != NO_POINT; part += 8u) {
        uint of[8];
        SheetNode n[8];
        UNROLL for (uint k = 0u; k < 8u; k++) of[k] = F.members[px.x * BUNDLE + part + k];
        UNROLL for (uint k = 0u; k < 8u; k++) n[k] = F.nodes[of[k] == NO_POINT ? first : of[k]];
        UNROLL for (uint k = 0u; k < 8u; k++) {
            if (of[k] == NO_POINT || n[k].size == 0.0f) continue;
            float3 at = way_to_node(mid, n[k]), face = flat_normal(n[k].flat_), wide = sqrt(max(1.0f - face * face, float3(0.0f))) * n[k].size + abs(face) * flat_slab(n[k].flat_);
            if (round_) wide = max(wide, float3(n[k].size));
            widen(span, at - wide, at + wide, n[k].v, n[k].v);
            what = BOX_THERE;
        }
    }
    if (what != 0u) {
        uint owner = F.points[first].owner;
        what |= owner << BOX_OWNER;
        if (first >= F.cloth_points) what |= BOX_SOLID | (any(max(abs(span.slow), abs(span.fast)) > 1e-3f) ? BOX_MOVES : 0u);
        else if (is_solved(F.sheets[owner])) what |= BOX_LOOKS;
    }
    F.boxes[px.x] = box_of(span, mid.x, mid.y, mid.z, what);
    // The triangles between a bundle that moves and its neighbours move too, and either of the two may have to look out for them.
    if (px.x >= F.cloth_bundles || F.plan[0].joined == 0u || F.rests[px.x].rests != 0u) return;
    for (uint k = 0u; k < bundle_size(F.bundles[px.x]); k++) call_ring(F, px.x, first + k, 0u);
}

// The same around the bundles of each bale.
KERNEL_LINE(sheet_bale) {
    if (px.x >= F.all_bundles / BUNDLE) return;
    SheetBox mid = F.boxes[px.x * BUNDLE];
    BoxSpan span = no_span();
    uint what = 0u;
    for (uint k = 0u; k < BUNDLE; k++) {
        SheetBox b = F.boxes[px.x * BUNDLE + k];
        if (b.what == 0u) continue;
        what |= b.what;
        float3 at = way_to_box(mid, b), wide = b.half_, v = b.v, veer = b.veer;
        widen(span, at - wide, at + wide, v - veer, v + veer);
    }
    F.boxes[F.all_bundles + px.x] = box_of(span, mid.x, mid.y, mid.z, what);
}

// Cuts the time from `t.x` to `t.y` down to when `rate` times it is no more than `room`.
float2 time_within(float2 t, float rate, float room) {
    if (rate > 0.0f) return float2(t.x, min(t.y, room / rate));
    if (room >= 0.0f) return t;
    return float2(rate < 0.0f ? max(t.x, room / rate) : 1e9f, t.y);
}

// Whether something in one box may come within `reach` of something in the other in so many seconds: along all three axes at the same time.
bool boxes_meet(SheetBox a, SheetBox b, float reach, float seconds) {
    float3 to = way_to_box(a, b), wide = float3(a.half_) + float3(b.half_) + reach, v = float3(b.v) - float3(a.v), veer = float3(a.veer) + float3(b.veer);
    float2 t = float2(0.0f, seconds);
    t = time_within(time_within(t, v.x - veer.x, wide.x - to.x), -v.x - veer.x, wide.x + to.x);
    t = time_within(time_within(t, v.y - veer.y, wide.y - to.y), -v.y - veer.y, wide.y + to.y);
    t = time_within(time_within(t, v.z - veer.z, wide.z - to.z), -v.z - veer.z, wide.z + to.z);
    return t.x <= t.y;
}

// Millimeters a second that things in two boxes go against each other at most.
uint boxes_rush(SheetBox a, SheetBox b) { return uint(min(length(abs(float3(b.v) - float3(a.v)) + float3(a.veer) + float3(b.veer)) * 1000.0f, 1e6f)) + 1u; }

float3 box_place(FRAME, SheetBox b) {
    uint owner = b.what >> BOX_OWNER;
    Anchor a;
    if ((b.what & BOX_SOLID) != 0u) a = F.solids[owner].anchor;
    else a = F.sheets[owner].anchor;
    return sheet_way(a.x, a.y, a.z, b.x, b.y, b.z) + float3(a.at);
}

// How far things stay apart until the next search that do not have to be known. Something that is hit gets the speed of what hit it, and is looked at as soon as a search may begin.
float spare_for(FRAME, float speed) { return F.least_spare + F.dt * float(F.turn * F.turns_apart) * speed; }
// And until the next wide one, for things of any thickness that go no faster than expected.
float reach_for(FRAME, float speed) { return F.thickest + spare_for(F, speed) + 2.0f * F.stray_most; }

// Finds the bales that may touch until the next wide search: each of cloth with those after it.
KERNEL_LINE(sheet_meet_bales) {
    uint bales = F.all_bundles / BUNDLE, a = px.x / bales, b = px.x % bales;
    if (a >= F.cloth_bundles / BUNDLE || b < a) return;
    SheetBox one = F.boxes[F.all_bundles + a], two = F.boxes[F.all_bundles + b];
    if (one.what == 0u || two.what == 0u || ((one.what | two.what) & (BOX_LOOKS | BOX_MOVES)) == 0u || !boxes_meet(one, two, reach_for(F, F.fastest), F.look_seconds + F.find_seconds)) return;
    // Places wrap around every 64 m, so things that are as far apart look close.
    if (!all(abs(box_place(F, one) + way_to_box(one, two) - box_place(F, two)) < 1.0f)) return;
    uint rush = boxes_rush(one, two), at = atomic_add(F.plan[0].bales, 1u);
    if (one.rush < rush) atomic_most(F.boxes[F.all_bundles + a].rush, rush);
    if (two.rush < rush) atomic_most(F.boxes[F.all_bundles + b].rush, rush);
    SheetTwo found = { a, b };
    F.bale_pairs[at] = found;
    if ((at & 3u) == 0u) atomic_add(F.plan[0].meet_bundles[0], 1u);
}

bool same_sheet(SheetBox a, SheetBox b) {
    return (b.what & BOX_SOLID) == 0u && (a.what >> BOX_OWNER) == (b.what >> BOX_OWNER);
}

// Finds the bundles that may, for each bundle of the first of two bales. What rests wakes when something comes near that moves.
KERNEL_LINE(sheet_meet_bundles) {
    if (px.x / BUNDLE >= F.plan[0].bales) return;
    SheetTwo bales = F.bale_pairs[px.x / BUNDLE];
    uint a = bales.a * BUNDLE + px.x % BUNDLE;
    SheetBox one = F.boxes[a];
    if (one.what == 0u || (one.what & BOX_SOLID) != 0u) return;
    float reach = reach_for(F, float(max(F.boxes[F.all_bundles + bales.a].rush, F.boxes[F.all_bundles + bales.b].rush)) * 1e-3f), seconds = F.look_seconds + F.find_seconds;
    for (uint part = 0u; part < BUNDLE; part += 4u) {
        SheetBox two[4];
        UNROLL for (uint k = 0u; k < 4u; k++) two[k] = F.boxes[bales.b * BUNDLE + part + k];
        for (uint k = 0u; k < 4u; k++) {
            uint b = bales.b * BUNDLE + part + k, either = one.what | two[k].what;
            // The swept boxes already include the full reach of round pairs.
            float spare = push.a != 0u && same_sheet(one, two[k]) ? 0.0f : reach;
            if (b < a || two[k].what == 0u || (either & (BOX_LOOKS | BOX_MOVES)) == 0u || !boxes_meet(one, two[k], spare, seconds)) continue;
            // While a hand pulls a garment, its folds can meet each other
            // and parts of the wearer outside their original fitted patches.
            // Keep both contacts through the change of fit.
            uint owner = one.what >> BOX_OWNER;
            SheetInfo sheet = F.sheets[owner];
            if ((sheet.state & SHEET_WORN) != 0u) {
                uint other = two[k].what >> BOX_OWNER;
                if ((two[k].what & BOX_SOLID) != 0u) {
                    if (other == (sheet.state >> 8) && (sheet.state & SHEET_GRIPPED) == 0u) continue;
                } else if ((F.sheets[other].state & SHEET_WORN) != 0u && (F.sheets[other].state >> 8) == (sheet.state >> 8)
                           && (other != owner || (sheet.state & push.b) == 0u)) continue;
            }
            uint rush = boxes_rush(one, two[k]);
            if (rush > WAKE_RUSH || (either & BOX_MOVES) != 0u) {
                wake_bundle(F, a);
                if ((two[k].what & BOX_SOLID) == 0u) wake_bundle(F, b);
            }
            if ((either & BOX_LOOKS) == 0u) continue;
            uint at = atomic_add(F.plan[0].bundles, 1u);
            if (one.rush < rush) atomic_most(F.boxes[a].rush, rush);
            if (two[k].rush < rush) atomic_most(F.boxes[b].rush, rush);
            if (at >= F.bundles_most) {
                lose(F, LIST_BUNDLES);
                continue;
            }
            SheetTwo found = { a, b };
            F.bundle_pairs[at] = found;
            if ((at & 3u) == 0u) atomic_add(F.plan[0].meet_points[0], 1u);
        }
    }
}

// How near something comes within so many seconds that is `to` away and goes with `v`, squared, and how near it comes to a plane that it is `high` above.
float nearest_pass(float3 to, float3 v, float seconds) {
    float3 then = to + v * clamp(-dot(to, v) / max(dot(v, v), 1e-12f), 0.0f, seconds);
    return dot(then, then);
}
float nearest_across(float high, float speed, float seconds) {
    float then = high + speed * seconds;
    return high * then <= 0.0f ? 0.0f : min(abs(high), abs(then));
}
// Whether the cloth at two neighbours is so flat that it can't touch itself there before it is looked for again. Folds that go up and down within a triangle or two leave the normals
// as they are, but not the triangles in their planes.
bool flat_between(SheetNode a, SheetNode b, float facing) { return facing > 0.8f && flat_slab(a.flat_) < 0.35f * a.size && flat_slab(b.flat_) < 0.35f * b.size; }

// How much farther from its plane a flat piece reaches when it leans against that by this cosine.
float leaning(float facing) { return sqrt(max(0.0f, 1.0f - facing * facing)) + 0.01f; }

// The spare of a pair goes with the number of its first point, in tenths of a millimeter.
uint with_spare(uint i, float spare) { return i | (min(uint(spare * 1e4f) + 1u, 255u) << 24); }
float spare_of(uint i) { return float(i >> 24) * 1e-4f; }
#define PAIR_FIRST 0xffffffu

// Finds the points whose triangles may touch until the next wide search, for each point of the first of two bundles.
KERNEL_LINE(sheet_meet_points) {
    if (px.x / BUNDLE >= min(F.plan[0].bundles, F.bundles_most)) return;
    SheetTwo bundles = F.bundle_pairs[px.x / BUNDLE];
    uint own = px.x % BUNDLE, i = F.members[bundles.a * BUNDLE + own];
    if (i == NO_POINT) return;
    SheetNode me = F.nodes[i];
    if (me.size == 0.0f) return;
    SheetBox two = F.boxes[bundles.b];
    float speed = float(max(F.boxes[bundles.a].rush, two.rush)) * 1e-3f, spare = spare_for(F, speed), reach = reach_for(F, speed), seconds = F.look_seconds + F.find_seconds;
    bool solid = (two.what & BOX_SOLID) != 0u, round_ = push.a != 0u && same_sheet(F.boxes[bundles.a], two);
    float3 v = me.v, my_n = flat_normal(me.flat_);
    float my_slab = flat_slab(me.flat_);
    for (uint part = 0u; part < BUNDLE; part += 8u) {
        uint of[8];
        SheetNode n[8];
        UNROLL for (uint k = 0u; k < 8u; k++) of[k] = F.members[bundles.b * BUNDLE + part + k];
        UNROLL for (uint k = 0u; k < 8u; k++) n[k] = F.nodes[of[k] == NO_POINT ? i : of[k]];
        for (uint k = 0u; k < 8u; k++) {
            SheetNode o = n[k];
            if (of[k] == NO_POINT || o.size == 0.0f || (bundles.a == bundles.b && part + k <= own)) continue;
            float3 to = way_to_node(me, o), against = float3(o.v) - v;
            // What is nearest to the two points lies within their sizes, and the way between two edges is square to both of them.
            float far_ = nearest_pass(to, against, seconds);
            if (far_ > max(sq(reach + max(me.size, o.size)), sq(reach) + sq(me.size + o.size))) continue;
            if (round_) {
                if (far_ > sq(round_reach(me, o, reach)) || ring_has(F, i, F.points[i].more, of[k])) continue;
            } else if (!solid) {
                float3 its_n = flat_normal(o.flat_);
                float its_slab = flat_slab(o.flat_), facing = dot(its_n, my_n), leant = leaning(facing);
                // Layers that lie flat on each other are far apart across the cloth when others lie between them.
                if (nearest_across(dot(to, its_n), dot(against, its_n), seconds) - its_slab - my_slab - me.size * leant > reach || nearest_across(dot(to, my_n), dot(against, my_n), seconds) - my_slab - its_slab - o.size * leant > reach) continue;
                if (flat_between(me, o, facing) && ring_has(F, i, F.points[i].more, of[k])) continue;
            }
            uint at = atomic_add(F.plan[0].nears, 1u);
            if (at >= F.nears_most) {
                lose(F, LIST_NEARS);
                continue;
            }
            SheetTwo found = { with_spare(i, spare), of[k] };
            F.nears[at] = found;
            if ((at & 63u) == 0u) atomic_add(F.plan[0].sift[0], 1u);
        }
    }
}

// The lists of `F.picks`: points against the triangles around other points, edges against edges, and edges against triangles that they may go through. In the first one the point
// in `b` can also be a corner of a solid that meets the triangles around the point in `a`.
#define PICK_CORNERS 0u
#define PICK_EDGES 1u
#define PICK_CROSSES 2u
#define PICK_TIP 0x80000000u

void pick(FRAME, uint list, uint a, uint b) {
    uint at = 0u;
    if (list == PICK_CORNERS) at = atomic_add(F.plan[0].corners, 1u);
    else if (list == PICK_EDGES) at = atomic_add(F.plan[0].edges, 1u);
    else at = atomic_add(F.plan[0].crosses, 1u);
    if (at >= F.picks_most) {
        lose(F, LIST_PICKS + list);
        return;
    }
    SheetTwo found = { a, b };
    F.picks[list * F.picks_most + at] = found;
    if ((at & 63u) != 0u) return;
    if (list == PICK_CORNERS) atomic_add(F.plan[0].corner[0], 1u);
    else if (list == PICK_EDGES) atomic_add(F.plan[0].edge[0], 1u);
    else atomic_add(F.plan[0].cross[0], 1u);
}

// The largest number of `SheetNode.stands`.
uint stands_most(uint stands) {
    uint most = 0u;
    UNROLL for (uint k = 0u; k < 8u; k++) most = max(most, (stands >> (4u * k)) & 15u);
    return most;
}

// Says for each pair of points that the last wide search has found what of their triangles may touch until this runs again. Asking for so little first keeps threads that run
// together at the same work.
KERNEL_LINE(sheet_sift) {
    if (px.x >= min(F.plan[0].nears, F.nears_most)) return;
    SheetTwo two = F.nears[px.x];
    uint i = two.a & PAIR_FIRST, other = two.b;
    SheetNode me = F.nodes[i], o = F.nodes[other];
    SheetPoint p = F.points[i], q = F.points[other];
    SheetInfo sheet = F.sheets[p.owner];
    bool solid = other >= F.cloth_points, looks = is_solved(sheet), it_looks = false;
    float3 to = way_to_node(me, o), against = float3(o.v) - float3(me.v), my_n = flat_normal(me.flat_), its_n = flat_normal(o.flat_);
    float my_slab = flat_slab(me.flat_), its_slab = flat_slab(o.flat_), facing = dot(its_n, my_n), leant = leaning(facing), soon = 1.3f * F.find_seconds;
    float thick = pair_thickness(F, p, q, solid), reach = thick + spare_of(two.a), far_ = nearest_pass(to, against, soon);
    if (solid && is_held(F, i)) reach += F.grip_speed * F.find_seconds;
    if (push.a != 0u && !solid && p.owner == q.owner) {
        if (looks && far_ < sq(min(round_reach(me, o, reach), rest_gap(p, q) + reach))) pick(F, PICK_CORNERS, two.a, other | PICK_TIP);
        return;
    }
    float over_it = nearest_across(dot(to, its_n), dot(against, its_n), soon) - its_slab, over_me = nearest_across(dot(to, my_n), dot(against, my_n), soon) - my_slab;
    bool at_it = far_ < sq(reach + (solid ? max(me.size, o.size) : o.size)) && (solid || over_it < reach), at_me = far_ < sq(reach + (solid ? max(me.size, o.size) : me.size)) && (solid || over_me < reach);
    bool edges = float(stands_most(me.stands) + stands_most(o.stands)) * STAND_STEP >= EDGES_STAND && far_ < sq(reach) + sq(me.size + o.size) && over_it - my_slab - me.size * leant < reach && over_me - its_slab - o.size * leant < reach, cross_ = false;
    if (!solid) {
        SheetInfo theirs = F.sheets[q.owner];
        it_looks = is_solved(theirs);
        cross_ = dot(to, to) < sq(me.size + o.size) && abs(dot(to, its_n)) < its_slab + my_slab + me.size * leant && abs(dot(to, my_n)) < my_slab + its_slab + o.size * leant && lies_below(sheet, p, my_n, theirs, q, its_n) == 0;
        // Cloth touches itself right beside a point only where it is folded sharply, and not at all where its triangles are hardly larger than it is thick.
        if ((at_it || at_me || edges) && (flat_between(me, o, facing) || min(me.size, o.size) < 1.3f * thick) && ring_has(F, i, p.more, other)) at_it = at_me = edges = false;
    }
    uint spare = two.a & ~PAIR_FIRST;
    if (at_it && looks) pick(F, PICK_CORNERS, two.a, other);
    if (at_me && solid && looks) pick(F, PICK_CORNERS, two.a, other | PICK_TIP);
    if (at_me && it_looks) pick(F, PICK_CORNERS, other | spare, i);
    if (edges && (looks || it_looks)) {
        bool mine = looks && (!it_looks || looks_now(F, i));
        pick(F, PICK_EDGES, mine ? two.a : other | spare, mine ? other : i);
    }
    if (!cross_) return;
    pick(F, PICK_CROSSES, i, other);
    pick(F, PICK_CROSSES, other, i);
}

// Finds edges around the first point of a pair that go through triangles around the second one, and which way they get out of them: the one on which the line along which the two cut
// each other gets shorter (Volino and Magnenat-Thalmann 2006, "Resolving Surface Collisions through Intersection Contour Minimization"). Cloth that starts well never gets there.
KERNEL_LINE(sheet_cross) {
    if (px.x >= min(F.plan[0].crosses, F.picks_most)) return;
    SheetTwo two = F.picks[PICK_CROSSES * F.picks_most + px.x];
    uint i = two.a, other = two.b, more = F.points[i].more, its_more = F.points[other].more;
    SheetNode me = F.nodes[i], o = F.nodes[other];
    float3 to = way_to_node(me, o);
    for (uint part = 0u; part <= more >> 24; part++) {
        RingWays mine = ring_ways(F, me, ring_of(F, i, more, part));
        for (uint its_part = 0u; its_part <= its_more >> 24; its_part++) {
            RingWays its = ring_ways(F, o, ring_of(F, other, its_more, its_part));
            for (uint k = 0u; k < 8u; k++) {
                uint end = mine.to[k];
                if (((mine.edges >> k) & 1u) == 0u || end == other) continue;
                float3 a = mine.at[k];
                for (uint l = 0u; l < 8u; l++) {
                    uint n = (l + 1u) & 7u;
                    if (((its.joined >> l) & 1u) == 0u || its.to[l] == i || its.to[n] == i || its.to[l] == end || its.to[n] == end) continue;
                    float3 b = its.at[l], c = its.at[n], face = cross(b, c);
                    float from_ = -dot(to, face), till = dot(a - to, face);
                    if (from_ * till >= 0.0f) continue;
                    float along = from_ / (from_ - till);
                    // The other end is nearer, and sees it too.
                    if (along > 0.5f) continue;
                    float3 at = a * along - to;
                    float whole = dot(face, face), kb = dot(cross(at, c), face) / whole, kc = dot(cross(b, at), face) / whole, ka = 1.0f - kb - kc;
                    if (kb < 0.0f || kc < 0.0f || ka < kb || ka < kc) continue;
                    face /= sqrt(whole);
                    float3 e = normalize(a), out_ = float3(0.0f);
                    float steep = dot(e, face);
                    steep = steep < 0.0f ? min(steep, -0.05f) : max(steep, 0.05f);
                    for (uint side = 0u; side < 2u; side++) {
                        uint third = (side == 0u ? k + 1u : k + 7u) & 7u;
                        // The first neighbour of a ring that closes early comes again at its end.
                        if (side == 1u && k == 0u && ((mine.joined >> 7) & 1u) == 0u) {
                            third = 8u;
                            for (uint m = 2u; m < 8u; m++) if (mine.to[m] == mine.to[0] && ((mine.joined >> (m - 1u)) & 1u) != 0u) third = m - 1u;
                            if (third == 8u) continue;
                        } else if (((mine.joined >> (side == 0u ? k : third)) & 1u) == 0u) continue;
                        float3 t = mine.at[third], r = cross(cross(a, t), face);
                        r /= max(length(r), 1e-20f);
                        if (dot(r, t - e * dot(t, e)) < 0.0f) r = -r;
                        out_ += r - face * (2.0f * dot(e, r) / steep);
                    }
                    uint marked[5] = { i, end, other, its.to[l], its.to[n] };
                    for (uint m = 0u; m < 5u; m++) {
                        atomic_most(F.cross_marks[marked[m]], 1u);
                        wake_bundle(F, F.bundle_of[marked[m]]);
                    }
                    float length_ = length(out_);
                    if (length_ < 1e-3f || !looks_now(F, i)) continue;
                    uint slot = atomic_add(F.cross_counts[i], 1u);
                    if (slot >= CROSSES_MOST) {
                        lose(F, LIST_CROSSES);
                        continue;
                    }
                    bool second = kb > kc;
                    SheetPair found = { PAIR_CROSSED, end, other, second ? its.to[l] : its.to[n], 0.0f, packed_float3(out_ / length_), 0.0f };
                    found.push = asfloat(uint(along * 65535.0f) | (uint((second ? kb : kc) / (ka + max(kb, kc)) * 65535.0f) << 16));
                    F.crosses[i * CROSSES_MOST + slot] = found;
                }
            }
        }
    }
}

// Tells the point `i` of a pair that it may touch, or takes it into the list for the next search. `soon` is how near the two are in two turns if nothing hits them.
void add_find(FRAME, uint i, uint what, uint a, uint b, uint c, float soon) {
    if (!looks_now(F, i)) {
        list_bundle(F, F.bundle_of[i]);
        return;
    }
    uint at = atomic_add(F.find_counts[i], 1u);
    SheetFind found = { a | (what << 24), b, c, soon };
    if (at >= FINDS_MOST) {
        // Only those that touch first are kept in the end, so in a full list the later one of two goes. Cloth that touches already should not.
        at %= FINDS_MOST;
        SheetFind had = F.finds[i * FINDS_MOST + at], gone = had;
        if (had.soon <= soon) gone = found;
        if (gone.soon < 0.0f && max(gone.a & PAIR_FIRST, max(gone.b, gone.c)) < F.cloth_points) lose(F, LIST_FINDS);
        if (had.soon <= soon) return;
    }
    F.finds[i * FINDS_MOST + at] = found;
}

// Among the pairs of the point `i` that were known before, looks for the one with the most of these three corners, and says how much `way` agrees with the way from there to here. Gives 0
// where nothing tells.
float known_side(FRAME, uint i, SheetNode me, float3 way, uint x, uint y, uint z) {
    uint half_ = (F.plan[0].known ^ 1u) * F.cloth_points + i, count = F.pair_counts[half_], most = 0u;
    float side = 0.0f;
    for (uint k = 0u; k < count; k++) {
        SheetPair had = F.pairs[half_ * PAIRS_MOST + k];
        if ((had.what & PAIR_KIND) == PAIR_CROSSED) continue;
        bool edge = (had.what & PAIR_KIND) == PAIR_EDGES;
        uint3 t = uint3(edge ? had.b : had.a, edge ? had.c : had.b, had.c);
        uint same = (is_one_of(x, t) ? 1u : 0u) + (is_one_of(y, t) ? 1u : 0u) + (is_one_of(z, t) ? 1u : 0u);
        if (same <= most) continue;
        float told = dot(way, meet_pair(had.what, way_to_node(me, F.nodes[had.a]), way_to_node(me, F.nodes[had.b]), way_to_node(me, F.nodes[had.c])).n);
        if (abs(told) < 0.5f) continue;
        most = same;
        side = told;
    }
    return side;
}

// Cloth whose triangles leave its plane around a point by more than this share of their size is folded there.
#define FOLDED 0.1f

// Finds whether points may touch triangles until this runs again.
KERNEL_LINE(sheet_corners) {
    if (px.x >= min(F.plan[0].corners, F.picks_most)) return;
    SheetTwo two = F.picks[PICK_CORNERS * F.picks_most + px.x];
    uint i = two.a & PAIR_FIRST, other = two.b & ~PICK_TIP;
    SheetPoint p = F.points[i], q = F.points[other];
    SheetNode me = F.nodes[i], o = F.nodes[other];
    bool solid = other >= F.cloth_points;
    float3 v = me.v, to = way_to_node(me, o);
    float spare = spare_of(two.a), thick = pair_thickness(F, p, q, solid), reach = thick + spare + 1.3f * F.find_seconds * distance(v, float3(o.v));
    if (solid && is_held(F, i)) {
        reach += F.grip_speed * F.find_seconds;
        spare += F.grip_speed * F.find_seconds;
    }
    if (!solid && (two.b & PICK_TIP) != 0u) {
        add_find(F, i, PAIR_ROUND | PAIR_POINT, other, i, i, length(to) - max(thick, min(round_gap(me, o), rest_gap(p, q))));
        return;
    }
    float near_ = 1e9f, high = 0.0f;
    float2 at = float2(0.0f, 0.0f);
    uint2 corners = uint2(NO_POINT, NO_POINT);
    float3 off = float3(0.0f), n = float3(0.0f);
    if ((two.b & PICK_TIP) != 0u) {
        // A corner of a solid against the triangles of this point.
        RingWays mine = ring_ways(F, me, i);
        for (uint k = 0u; k < 8u; k++) {
            if (((mine.joined >> k) & 1u) == 0u) continue;
            uint l = (k + 1u) & 7u;
            float3 b = mine.at[k], c = mine.at[l];
            float2 s = nearest_shares(-to, b - to, c - to);
            float3 way = b * s.x + c * s.y - to;
            float d = length(way);
            if (d >= near_) continue;
            near_ = d;
            at = s;
            corners = uint2(mine.to[k], mine.to[l]);
            off = way;
            n = normalize(cross(b, c) + float3(1e-20f));
        }
        float own = 1.0f - at.x - at.y;
        if (near_ >= reach || own < at.x || own < at.y) return;
        // The cloth belongs on the outside of the solid. Where the two are edge on, other pairs tell more.
        float facing = dot(n, flat_normal(o.flat_));
        float3 speed = v * own + speed_of(F, corners.x) * at.x + speed_of(F, corners.y) * at.y - float3(o.v);
        high = dot(off, n) * (facing > 0.0f ? 1.0f : -1.0f);
        // Collision clearance can exceed the thickness of the cloth.
        // It must not extend the search through to the far side of a finger.
        float depth = 4.0f * max(0.5f * p.thick, F.least_gap);
        if (abs(facing) <= 0.3f || (high < 0.0f && near_ >= depth)) return;
        float gap = (high < 0.0f ? -near_ : near_) - thick;
        float3 way = off / max(near_, 1e-9f) * (high < 0.0f ? -1.0f : 1.0f);
        if (may_touch(F, gap, speed, way, spare)) add_find(F, i, PAIR_TRIANGLE | (facing > 0.0f ? PAIR_BEHIND : 0u), other, corners.x, corners.y, touch_soon(F, gap, speed, way));
        return;
    }
    for (uint part = 0u; part <= q.more >> 24; part++) {
        RingWays its = ring_ways(F, o, ring_of(F, other, q.more, part));
        for (uint k = 0u; k < 8u; k++) {
            if (((its.joined >> k) & 1u) == 0u) continue;
            uint l = (k + 1u) & 7u;
            if (its.to[k] == i || its.to[l] == i) continue;
            float3 b = its.at[k], c = its.at[l], face = normalize(cross(b, c) + float3(1e-20f));
            float2 s = nearest_shares(to, to + b, to + c);
            float3 way = -(to + b * s.x + c * s.y);
            float d = length(way), h = dot(way, face);
            // At an edge or a corner several are equally near, and the one that faces the point tells the side.
            if (d < near_ - 1e-7f || (d < near_ + 1e-7f && h > high)) {
                near_ = d;
                high = h;
                at = s;
                corners = uint2(its.to[k], its.to[l]);
                off = way;
                n = face;
            }
        }
    }
    float own = 1.0f - at.x - at.y;
    bool elsewhere = own < at.x || own < at.y, folded = !solid && flat_slab(o.flat_) > FOLDED * o.size, behind = false;
    // The front also rules out a farther back face when it is just beyond contact range.
    // Otherwise the underside of a thin solid can pull points through the top.
    if (solid && high >= 0.0f && corners.x != NO_POINT) atomic_most(F.skins[i], 0xffffffffu - uint(near_ * 1e7f));
    // Where the nearest place of the triangles lies on their rim, another point has it.
    if (corners.x == NO_POINT || (near_ >= reach && (!solid || high >= 0.0f)) || (elsewhere && !folded)) return;
    if (!solid) {
        // Pieces that lie on each other in an order know which side is right.
        float3 my_n = flat_normal(me.flat_), its_n = flat_normal(o.flat_);
        int below = lies_below(F.sheets[p.owner], p, my_n, F.sheets[q.owner], q, its_n);
        behind = below != 0 ? below > 0 : near_ < SAME_PLACE ? dot(way_apart(p, q, i, other, my_n, its_n), n) < 0.0f : high < 0.0f;
        // Otherwise a point is on the right side unless some edge goes through cloth here. Then it stays on the side where it was.
        if (below == 0 && F.cross_marks[i] != 0u && F.cross_marks[other] != 0u && abs(high) > 0.7f * near_) {
            float told = known_side(F, i, me, n, other, corners.x, corners.y);
            if (told != 0.0f) behind = told < 0.0f;
        }
        // From the inside of a fold the point can get to other triangles than the nearest one before it is looked for again.
        for (uint part = 0u; part <= q.more >> 24 && folded; part++) {
            RingWays its = ring_ways(F, o, ring_of(F, other, q.more, part));
            for (uint k = 0u; k < 8u; k++) {
                uint l = (k + 1u) & 7u;
                if (((its.joined >> k) & 1u) == 0u || its.to[k] == i || its.to[l] == i || (its.to[k] == corners.x && its.to[l] == corners.y)) continue;
                float3 b = its.at[k], c = its.at[l], face = normalize(cross(b, c) + float3(1e-20f));
                float2 s = nearest_shares(to, to + b, to + c);
                float3 way = -(to + b * s.x + c * s.y);
                float d = length(way), its_own = 1.0f - s.x - s.y;
                if (d >= reach || its_own < s.x || its_own < s.y || dot(face, n) > 0.95f || dot(way, face) * high <= 0.0f) continue;
                float3 speed = v - float3(o.v) * its_own - speed_of(F, its.to[k]) * s.x - speed_of(F, its.to[l]) * s.y;
                way /= max(d, 1e-9f);
                if (may_touch(F, d - thick, speed, way, spare)) add_find(F, i, PAIR_POINT | (behind ? PAIR_BEHIND : 0u), other, its.to[k], its.to[l], touch_soon(F, d - thick, speed, way));
            }
        }
    }
    if (elsewhere) return;
    if (solid && high < 0.0f) {
        // A back face in the short play search need not have its nearer front
        // in the list. The full solver also handles cloth fitted deep inside.
        if (push.a != 0u && !is_held(F, i) && (near_ > min(2.0f * thick, 0.002f) || -high < 0.7f * near_)) return;
        add_find(F, i, PAIR_POINT | PAIR_DEEP, other, corners.x, corners.y, near_);
        return;
    }
    float3 speed = v - float3(o.v) * own - speed_of(F, corners.x) * at.x - speed_of(F, corners.y) * at.y, way = off / max(near_, 1e-9f);
    if (!may_touch(F, near_ - thick, speed, way, spare)) return;
    // A grip can drive straight into the solid at full speed. Keep the nearest
    // plane ahead of the many contacts with folds around the fingers.
    float soon = solid && is_held(F, i) ? near_ - thick - F.grip_speed * F.find_seconds : touch_soon(F, near_ - thick, speed, way);
    add_find(F, i, PAIR_POINT | (behind ? PAIR_BEHIND : 0u), other, corners.x, corners.y, soon);
}

// Whether a triangle at the edge to a neighbour has one of these two as its third corner.
bool edge_across(RingWays w, uint k, uint a, uint b) {
    uint one = w.to[(k + 1u) & 7u], two = w.to[(k + 7u) & 7u];
    return one == a || one == b || two == a || two == b;
}

// Finds edges that are near each other, each from the end that is nearer. Those that face each other across flat cloth are left to the points.
KERNEL_LINE(sheet_edges) {
    if (px.x >= min(F.plan[0].edges, F.picks_most)) return;
    SheetTwo two = F.picks[PICK_EDGES * F.picks_most + px.x];
    uint i = two.a & PAIR_FIRST, other = two.b, more = F.points[i].more, its_more = F.points[other].more;
    SheetNode me = F.nodes[i], o = F.nodes[other];
    float3 to = way_to_node(me, o);
    float reach = pair_thickness(F, F.points[i], F.points[other], other >= F.cloth_points) + spare_of(two.a) + 1.3f * F.find_seconds * distance(float3(me.v), float3(o.v));
    for (uint part = 0u; part <= more >> 24; part++) {
        RingWays mine = ring_ways(F, me, ring_of(F, i, more, part));
        uint near_mine = 0u, stands = part == 0u ? me.stands : 0xffffffffu;
        UNROLL for (uint k = 0u; k < 8u; k++) if (length(to - mine.at[k] * clamp(dot(to, mine.at[k]) / max(dot(mine.at[k], mine.at[k]), 1e-20f), 0.0f, 0.5f)) < reach + o.size && mine.to[k] != other) near_mine |= mine.edges & (1u << k);
        for (uint its_part = 0u; its_part <= its_more >> 24 && near_mine != 0u; its_part++) {
            RingWays its = ring_ways(F, o, ring_of(F, other, its_more, its_part));
            uint near_its = 0u, its_stands = its_part == 0u ? o.stands : 0xffffffffu;
            UNROLL for (uint l = 0u; l < 8u; l++) if (length(to + its.at[l] * clamp(-dot(to, its.at[l]) / max(dot(its.at[l], its.at[l]), 1e-20f), 0.0f, 0.5f)) < reach + me.size && its.to[l] != i) near_its |= its.edges & (1u << l);
            for (uint n = 0u; n < 64u && near_its != 0u; n++) {
                uint k = n >> 3, l = n & 7u;
                if (((near_mine >> k) & 1u) == 0u || ((near_its >> l) & 1u) == 0u || its.to[l] == mine.to[k]) continue;
                if (float(((stands >> (4u * k)) & 15u) + ((its_stands >> (4u * l)) & 15u)) * STAND_STEP < EDGES_STAND && !edge_across(mine, k, other, its.to[l]) && !edge_across(its, l, i, mine.to[k])) continue;
                float2 s = nearest_on_edges(mine.at[k], to, to + its.at[l]);
                if (!(s.x > 0.0f && s.x <= 0.5f && s.y > 0.0f && s.y <= 0.5f) || distance(mine.at[k] * s.x, to + its.at[l] * s.y) > reach) continue;
                uint at = atomic_add(F.plan[0].sides, 1u);
                if (at >= F.picks_most) {
                    lose(F, LIST_SIDES);
                    continue;
                }
                SheetSides found = { two.a, other, k | (l << 3) | (part << 6) | (its_part << 14) };
                F.sides[at] = found;
                if ((at & 63u) == 0u) atomic_add(F.plan[0].side[0], 1u);
            }
        }
    }
}

// And of these the ones that may touch until this runs again.
KERNEL_LINE(sheet_sides) {
    if (px.x >= min(F.plan[0].sides, F.picks_most)) return;
    SheetSides two = F.sides[px.x];
    uint i = two.a & PAIR_FIRST, other = two.b, k = two.edges & 7u, l = (two.edges >> 3) & 7u;
    SheetNode me = F.nodes[i], o = F.nodes[other];
    RingWays mine = ring_ways(F, me, ring_of(F, i, F.points[i].more, (two.edges >> 6) & 255u)), its = ring_ways(F, o, ring_of(F, other, F.points[other].more, (two.edges >> 14) & 255u));
    float3 to = way_to_node(me, o), a = mine.at[k], along = its.at[l];
    float2 s = nearest_on_edges(a, to, to + along);
    float3 way = a * s.x - to - along * s.y;
    float d = length(way), thick = pair_thickness(F, F.points[i], F.points[other], other >= F.cloth_points);
    float3 n = way / max(d, 1e-9f), speed = float3(me.v) * (1.0f - s.x) + speed_of(F, mine.to[k]) * s.x - float3(o.v) * (1.0f - s.y) - speed_of(F, its.to[l]) * s.y;
    if (!may_touch(F, d - thick, speed, n, spare_of(two.a))) return;
    float sharp = edge_stands_out(mine, k, -n, other, its.to[l]), other_sharp = edge_stands_out(its, l, n, i, mine.to[k]);
    if (sharp < 0.0f || other_sharp < 0.0f || sharp + other_sharp < EDGES_STAND) return;
    float3 across = cross(a, along);
    if (d < SAME_PLACE) way = way_apart(F.points[i], F.points[other], i, other, flat_normal(me.flat_), flat_normal(o.flat_));
    bool behind = dot(across, way) < 0.0f;
    // Where edges go through cloth nearby, the two stay on the sides where they were.
    if (other < F.cloth_points && F.cross_marks[i] != 0u && F.cross_marks[other] != 0u) {
        float told = known_side(F, i, me, across / max(length(across), 1e-20f), other, its.to[l], NO_POINT);
        if (told != 0.0f) behind = told < 0.0f;
    }
    add_find(F, i, PAIR_EDGES | (behind ? PAIR_BEHIND : 0u), mine.to[k], other, its.to[l], touch_soon(F, d - thick, speed, n));
}

bool comes_before(SheetFind one, SheetFind two) { return one.a != two.a ? one.a < two.a : one.b != two.b ? one.b < two.b : one.c < two.c; }

// Gives each point the pairs that will touch first, out of all that were found. `push.a` is the side of the states.
KERNEL_LINE(sheet_pick) {
    uint i = listed_point(F, px.x), next = F.plan[0].known * F.cloth_points, known = F.cloth_points - next;
    if (i == NO_POINT) return;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    F.pair_counts[next + i] = 0u;
    if (!is_solved(sheet)) return;
    SheetNode me = F.nodes[i];
    F.airs[i] = packed_float3(sheet.windy > 0.0f && dot(F.wind, F.wind) > 0.0f ? F.wind * (sheet.windy * gust(F, from_place(sheet, F.states[sheet_side(F, push.a) + i], float3(0.0f)))) : float3(0.0f));

    SheetFound f;
    f.count = f.solids = 0u;
    SheetFind deep = { NO_POINT, 0u, 0u, 1e9f };
    uint count = min(F.find_counts[i], FINDS_MOST), all_ = i * FINDS_MOST;
    // Threads wrote these down in any order, and what is added up as floats depends on it. In an order of their own, cloth that begins the same way goes the same way.
    for (uint k = 1u; k < count; k++) {
        SheetFind one = F.finds[all_ + k];
        uint at = k;
        for (; at > 0u; at--) {
            SheetFind before = F.finds[all_ + at - 1u];
            if (!comes_before(one, before)) break;
            F.finds[all_ + at] = before;
        }
        if (at != k) F.finds[all_ + at] = one;
    }
    for (uint k = 0u; k < count; k++) {
        SheetFind had = F.finds[i * FINDS_MOST + k];
        // The edge between two rings of a point that needs several is in both of them.
        if (k > 0u && !comes_before(F.finds[i * FINDS_MOST + k - 1u], had)) continue;
        uint what = had.a >> 24;
        if ((what & PAIR_DEEP) == 0u) keep_pair(F, f, what, had.a & PAIR_FIRST, had.b, had.c, had.soon);
        else if (had.soon < deep.soon) deep = had;
    }
    // A point that is inside of a solid leaves it by the nearest way.
    if (deep.a != NO_POINT && (F.skins[i] == 0u || deep.soon < float(0xffffffffu - F.skins[i]) * 1e-7f)) keep_pair(F, f, PAIR_POINT, deep.a & PAIR_FIRST, deep.b, deep.c, -deep.soon);

    // Pairs keep what they pushed, and those that went through each other are not forgotten.
    bool cut = F.cross_marks[i] != 0u;
    uint knew_count = F.pair_counts[known + i];
    for (uint k = 0u; k < knew_count; k++) {
        SheetPair had = F.pairs[(known + i) * PAIRS_MOST + k];
        if ((had.what & PAIR_KIND) == PAIR_CROSSED) continue;
        uint same = NO_POINT;
        for (uint l = 0u; l < f.count; l++) if ((f.of[l].what & PAIR_KIND) == (had.what & PAIR_KIND) && f.of[l].a == had.a && f.of[l].b == had.b && f.of[l].c == had.c) same = l;
        uint partner = (had.what & PAIR_KIND) == PAIR_EDGES ? had.b : had.a;
        bool stays = cut && partner < F.cloth_points && F.cross_marks[partner] != 0u;
        if (same != NO_POINT) {
            if ((had.what & PAIR_KIND) == PAIR_EDGES && stays) f.of[same].what = had.what;
            if (f.of[same].what == had.what) {
                f.of[same].push = had.push;
                f.of[same].drag = had.drag;
                f.of[same].stop = had.stop;
            }
            continue;
        }
        if (!stays) continue;
        SheetNear m = meet_pair(had.what, way_to_node(me, F.nodes[had.a]), way_to_node(me, F.nodes[had.b]), way_to_node(me, F.nodes[had.c]));
        if (m.on == 0u || m.gap >= 0.0f || m.gap < -0.03f) continue;
        uint before = f.count;
        keep_pair(F, f, had.what, had.a, had.b, had.c, m.gap - F.least_gap);
        if (f.count > before) {
            f.of[before].push = had.push;
            f.of[before].drag = had.drag;
            f.of[before].stop = had.stop;
        }
    }
    // Pairs know the right side for cloth that has just gone through other cloth. Where that did not help, or where nobody knows since it began that way, only the way out counts.
    if (long_crossed(F, i)) {
        uint left = 0u;
        for (uint k = 0u; k < f.count; k++) {
            uint partner = (f.of[k].what & PAIR_KIND) == PAIR_EDGES ? f.of[k].b : f.of[k].a;
            if (partner < F.cloth_points && long_crossed(F, partner) && lies_below(sheet, p, flat_normal(me.flat_), F.sheets[F.points[partner].owner], F.points[partner], flat_normal(F.nodes[partner].flat_)) == 0) continue;
            f.of[left++] = f.of[k];
        }
        f.count = left;
        for (uint k = 0u; k < min(F.cross_counts[i], CROSSES_MOST); k++) f.of[min(f.count++, PAIRS_MOST - 1u)] = F.crosses[i * CROSSES_MOST + k];
        f.count = min(f.count, PAIRS_MOST);
    }
    F.pair_counts[next + i] = f.count;
    for (uint k = 0u; k < f.count; k++) F.pairs[(next + i) * PAIRS_MOST + k] = f.of[k];
}

void add_to_solid(FRAME, uint solid, float3 force, float3 at) {
    float3 turning = cross(at, force);
    atomic_add(F.sums[solid].x, uint(int(round(force.x * SUM_UNITS))));
    atomic_add(F.sums[solid].y, uint(int(round(force.y * SUM_UNITS))));
    atomic_add(F.sums[solid].z, uint(int(round(force.z * SUM_UNITS))));
    atomic_add(F.sums[solid].turn_x, uint(int(round(turning.x * SUM_UNITS))));
    atomic_add(F.sums[solid].turn_y, uint(int(round(turning.y * SUM_UNITS))));
    atomic_add(F.sums[solid].turn_z, uint(int(round(turning.z * SUM_UNITS))));
}

// Adds to what a point does to a solid. Points add it up for a frame by themselves and tell the solid once, since they are many and it is one.
void lean_on(FRAME, uint i, uint solid, float3 force) {
    for (uint k = 0u; k < 2u; k++) {
        SheetLean l = F.leans[2u * i + k];
        if (l.solid != 0u && l.solid != solid + 1u) continue;
        l.push = packed_float3((l.solid != 0u ? float3(l.push) : float3(0.0f)) + force);
        l.solid = solid + 1u;
        F.leans[2u * i + k] = l;
        return;
    }
    // Hardly any point touches three.
    SheetInfo sheet = F.sheets[F.points[i].owner];
    add_to_solid(F, solid, force, from_place(sheet, F.states[i], float3(F.solids[solid].now.at)));
}

// Things that went into each other part by this share of the way in a step, and by more of it the closer their middles come to each other, but no faster than so many
// meters a second.
#define PART_SHARE 0.15f
#define PART_HARDER 0.45f
#define PART_FASTEST 3.0f
// They come to rest where they are far enough apart: until then contact also holds back what parts faster than that, except for so many meters a second, with which they get free of each other.
// Otherwise each such push would leave a kick behind.
#define PART_FREE 2e-3f
// The same for cloth and cloth. Many pairs push there at once, and they would throw it about if they were quicker.
#define CLOTH_PARTS 0.3f

// Two things may come closer by this share of the gap between them in a step, and what is too fast goes by this share.
#define MEET_CLOSER 0.4f
#define MEET_HARD 0.7f
// A pair takes its share of what its points can take before it pushes: when it would touch within three steps, also if one of them got so many meters a second faster. Pairs that only counted
// once they push would all push a point as if each were alone when something throws it at them.
#define MEET_SUDDEN 0.3f
// How much of what a pair does in a step it goes on doing by itself, at most.
#define MEET_KEEPS 0.5f
// And for no more than so many meters a second. Something that lies on a pair closes it slowly for as long as it is there. What hits it is stopped within a few steps, and a push that lasted after that
// would throw it back.
#define MEET_LEARNS 0.1f
// By how much less a gap counts there than a speed once a pair lies still. A push that grows for as long as there is a gap is late, and swings points that are held by something else too.
#define MEET_LATE 0.1f
// It counts in full when the two sides are too near to each other by this share of how thick they are, or when they go farther from where they should be at so many meters a second.
#define MEET_OFF 0.1f
#define MEET_GOES 0.05f
// Meters a second that things may at least get faster against each other within a turn. Something else that hits one of the two can give it the speed that it came with, so it is as much as
// anything near them has against them.
#define MEET_SURPRISE 1.5f
// Whatever pushes them, two things come closer by no more than this share of the way between them in a step, and not at all when they are nearer to each other than this share of how thick they are.
// Without that, a press that lasts would bring them closer in every step until rounding takes them through each other. See `sheet_check`.
#define MEET_FARTHEST 0.8f
#define MEET_NEAREST 0.2f

// What a pair would have to do in a step. `heavy` turns meters a second into newtons, and `alone` is how much of what its points can take is for this pair.
struct SheetMeeting { float gap, along, heavy, alone; float3 slip; };

// `since` is how many seconds of the turn have passed. All points of a pair work out the same here, so what one side gets the other one loses.
SheetMeeting meeting_now(FRAME, SheetMeet m, SheetState s, SheetState a, SheetState b, SheetState c, float since) {
    float3 k = m.shares, n = m.n;
    float own = (m.solid != 0u ? 1.0f : 0.0f) - k.x - k.y - k.z;
    float3 off = way_to(s, a) * k.x + way_to(s, b) * k.y + way_to(s, c) * k.z, up = max(k, float3(0.0f)), down = up - k;
    float3 v_up = float3(s.v) * max(own, 0.0f) + float3(a.v) * up.x + float3(b.v) * up.y + float3(c.v) * up.z;
    float3 v_down = float3(s.v) * max(-own, 0.0f) + float3(a.v) * down.x + float3(b.v) * down.y + float3(c.v) * down.z;
    if (m.solid != 0u) {
        off += sheet_way(m.x, m.y, m.z, s.x, s.y, s.z) - float3(m.v) * since;
        v_down = m.v;
    }
    float3 v = v_up - v_down;
    // Each point shares what it can take among all that touches it, so that they do not push it twice.
    float light = own * own * s.light + k.x * k.x * a.light + k.y * k.y * b.light + k.z * k.z * c.light;
    float shared = abs(own) * s.light * max(s.shared, abs(own)) + abs(k.x) * a.light * max(a.shared, abs(k.x)) + abs(k.y) * b.light * max(b.shared, abs(k.y)) + abs(k.z) * c.light * max(c.shared, abs(k.z));
    SheetMeeting now;
    now.gap = dot(off, n) - m.thick;
    now.along = dot(v, n);
    now.slip = v - n * now.along;
    now.heavy = shared > 0.0f ? MEET_HARD / (shared * F.dt) : 0.0f;
    now.alone = shared > 0.0f ? light / shared : 0.0f;
    return now;
}

// Whether a pair takes its share of what its points can take.
bool meeting_counts(FRAME, SheetMeeting now, float push_) { return push_ > 0.0f || now.gap < 3.0f * F.dt * max(MEET_SUDDEN, -now.along); }

// `F.hear_counts` has how many pairs of others a point is part of in its lower bits, and above them the shares of all pairs that push it from the first step of a turn on. Many can come at once
// when something hits it, and if each took itself for the only one, they would throw it back faster than it came.
#define HEAR_COUNT 1023u
uint hear_share(float share) { return uint(abs(share) * 256.0f + 0.5f) << 10; }
float heard_shares(FRAME, uint i) { return float(F.hear_counts[i] >> 10) / 256.0f; }

// How fast the two sides of a pair should part.
float meeting_wants(FRAME, SheetMeet m, float gap) {
    if ((m.what & PAIR_KIND) == PAIR_CROSSED) return CLOTH_PARTS;
    if (gap > 0.0f) return -gap * MEET_CLOSER / F.dt;
    return min(-gap * (PART_SHARE + PART_HARDER * min(-gap / m.thick, 1.0f)) / F.dt + PART_FREE, m.solid == 0u ? CLOTH_PARTS : PART_FASTEST);
}

// How much of that a pair goes on doing by itself in the steps after this one.
float meeting_lasts(SheetMeet m, SheetMeeting now) {
    float goes = (now.gap > 0.0f ? now.along : -now.along) / MEET_GOES, off = -now.gap / (MEET_OFF * m.thick);
    return mix(MEET_LATE, 1.0f, saturate(max(goes, off)));
}

// What a pair does to its first side in a small step, in newtons.
float3 meeting_force(FRAME, SheetMeet m, SheetMeeting now) {
    float push_ = m.push + (meeting_wants(F, m, now.gap) - now.along) * now.heavy;
    if (now.gap >= 0.0f) push_ = max(push_, 0.0f);
    float most = m.grip * max(push_, 0.0f);
    float3 drag = float3(m.drag) - now.slip * now.heavy;
    float size = length(drag);
    if (size > most) drag *= most / size;
    return float3(m.n) * push_ + drag;
}

// A point as it is in the coming turn. One that has just been woken weighs and shares again what it did before it came to rest, so that nothing pushes it as if it were alone.
SheetState woken(FRAME, SheetState s, uint i) {
    // Until its bundle is in the list of those that are worked on, others may still hold old pairs of it.
    if (s.shared < 0.0f && F.rests[F.bundle_of[i]].rests == 0u && looks_now(F, i)) {
        s.light = F.points[i].light;
        s.shared = -1.0f - s.shared;
    }
    return s;
}

// Looks at all pairs at the start of a turn: where they meet, whether they may touch within it, and what they have to do all the time. `push.a` is the side of the states and
// `push.b` the share of the frame that has passed.
KERNEL_LINE(sheet_touch) {
    uint i = listed_point(F, px.x);
    if (i == NO_POINT) return;
    uint side = push.a, half_ = F.plan[0].known * F.cloth_points, count = F.pair_counts[half_ + i], bundle = F.bundle_of[i];
    uint from_ = sheet_side(F, side), cloth = 0u, skins = 0u;
    SheetState s = woken(F, F.states[from_ + i], i);
    // Whoever is woken in this turn moves from the next one on, when all know what touches it.
    uint rests = s.shared < 0.0f ? MEETS_NONE : 0u;
    F.meet_counts[i] = rests;
    if (count == 0u) return;
    float share = asfloat(push.b), turn = F.dt * float(F.turn), slips = 0.0f;
    uint rush = F.boxes[bundle].rush;
    if (is_held(F, i)) rush = max(rush, uint(F.grip_speed * 1000.0f));
    SheetPoint p = F.points[i];
    for (uint k = 0u; k < count; k++) {
        uint slot = (half_ + i) * PAIRS_MOST + k;
        SheetPair t = F.pairs[slot];
        SheetState a = woken(F, sheet_state(F, side, t.a, share), t.a), b = woken(F, sheet_state(F, side, t.b, share), t.b), c = woken(F, sheet_state(F, side, t.c, share), t.c);
        bool crossed = (t.what & PAIR_KIND) == PAIR_CROSSED;
        SheetNear near_;
        if (crossed) {
            uint halves_ = asuint(t.push);
            float along = float(halves_ & 0xffffu) / 65535.0f, third = float(halves_ >> 16) / 65535.0f;
            near_.shares = float4(1.0f - along, along, third - 1.0f, -third);
            near_.n = t.drag;
            near_.gap = 0.0f;
            near_.on = 1u;
        } else {
            near_ = meet_pair(t.what, way_to(s, a), way_to(s, b), way_to(s, c));
            // One that went around the other has changed sides without going through it.
            uint what = t.what;
            if ((what & PAIR_KIND) != PAIR_EDGES) { if (near_.on == 0u) what ^= PAIR_BEHIND; } else if (near_.on == 0u) what |= PAIR_LOOSE;
            else if ((what & PAIR_LOOSE) != 0u) what = (near_.gap < 0.0f ? what ^ PAIR_BEHIND : what) & ~PAIR_LOOSE;
            if (what != t.what && (t.a < F.cloth_points && t.b < F.cloth_points)) {
                if (((what ^ t.what) & PAIR_BEHIND) != 0u) {
                    t.push = t.stop = 0.0f;
                    t.drag = packed_float3(float3(0.0f));
                }
                t.what = what;
                F.pairs[slot] = t;
                near_ = meet_pair(t.what, way_to(s, a), way_to(s, b), way_to(s, c));
            }
        }
        uint partner = (t.what & PAIR_KIND) == PAIR_EDGES ? t.b : t.a;
        bool solid = partner >= F.cloth_points;
        SheetPoint q = F.points[partner];
        SheetMeet m;
        m.i = i;
        m.a = t.a < F.cloth_points ? t.a : i;
        m.b = t.b < F.cloth_points ? t.b : i;
        m.c = t.c < F.cloth_points ? t.c : i;
        m.shares = packed_float3(float3(t.a < F.cloth_points ? near_.shares.y : 0.0f, t.b < F.cloth_points ? near_.shares.z : 0.0f, t.c < F.cloth_points ? near_.shares.w : 0.0f));
        m.thick = pair_thickness(F, p, q, solid);
        if (solid && (t.what & PAIR_KIND) == PAIR_POINT && is_held(F, i)) m.thick += F.grip_speed * turn;
        if ((t.what & PAIR_ROUND) != 0u) m.thick = max(m.thick, min(round_gap(F.nodes[i], F.nodes[partner]), rest_gap(p, q)));
        m.n = packed_float3(near_.n);
        m.grip = solid ? mix(p.slides, p.grips, F.solids[q.owner].rough) : 0.5f * (p.grips + q.grips);
        m.what = t.what | (k << 8);
        if (solid && is_held(F, i) && F.holds[i].grip <= GRIPS_MOST) m.what |= PAIR_HELD;
        m.stop = crossed || (solid && (t.what & PAIR_KIND) == PAIR_POINT) ? 0.0f : t.stop;
        m.x = m.y = m.z = 0u;
        m.v = packed_float3(float3(0.0f));
        m.solid = 0u;
        if (solid) {
            float ka = t.a < F.cloth_points ? 0.0f : -near_.shares.y, kb = t.b < F.cloth_points ? 0.0f : -near_.shares.z, kc = t.c < F.cloth_points ? 0.0f : -near_.shares.w;
            float3 at = way_to(s, a) * ka + way_to(s, b) * kb + way_to(s, c) * kc;
            m.x = s.x + sheet_units(at.x);
            m.y = s.y + sheet_units(at.y);
            m.z = s.z + sheet_units(at.z);
            m.v = packed_float3(float3(a.v) * ka + float3(b.v) * kb + float3(c.v) * kc);
            m.solid = q.owner + 1u;
        }
        m.push = 0.0f;
        m.drag = packed_float3(float3(0.0f));
        bool skin = solid && (t.what & PAIR_KIND) == PAIR_POINT;
        SheetMeeting now = meeting_now(F, m, s, t.a < F.cloth_points ? a : s, t.b < F.cloth_points ? b : s, t.c < F.cloth_points ? c : s, 0.0f);
        if (crossed) m.grip = 0.0f;
        if (now.gap < 2.0f * m.thick) slips = max(slips, length(now.slip) * turn);
        if (push.b == 0u) {
            // What touches something that has moved lately stays awake with it.
            bool holds = t.push > 0.0f;
            if (solid) { if (holds && dot(float3(m.v), float3(m.v)) > 1e-6f) call_bundle(F, bundle, 2u); }
            else {
                uint other = F.bundle_of[partner];
                call_bundle(F, other, min(call_of(F, bundle), holds ? 2u : 1u));
                call_bundle(F, bundle, min(call_of(F, other), holds ? 2u : 1u));
            }
        }
        // A hand can hold every corner of the patch a solid touches.
        // Keep that contact even while all three inverse masses are zero.
        if (now.heavy == 0.0f && !(solid && is_held(F, i))) continue;
        float push_ = 0.0f;
        float3 drag = float3(0.0f);
        if (near_.on != 0u && !skin && !crossed) {
            // What it does beyond that in each step goes over into it bit by bit. Pairs whose points are pushed by many others do so more slowly, or they would swing.
            float keeps = min(MEET_KEEPS, 2.0f * now.alone);
            push_ = max(0.0f, t.push + min(meeting_wants(F, m, now.gap) * meeting_lasts(m, now) - now.along, MEET_LEARNS) * now.heavy * keeps);
            // A point that rests does not give way, so a push would grow against it for as long as it does.
            if (min(s.shared, min(a.shared, min(b.shared, c.shared))) < 0.0f) push_ = min(push_, t.push);
            drag = float3(t.drag) - now.slip * now.heavy * keeps;
            drag -= near_.n * dot(drag, near_.n);
            float size = length(drag), most = m.grip * push_;
            if (size > most) drag *= most / size;
        }
        if (!skin && !crossed && (push_ != t.push || push_ != 0.0f)) {
            F.pairs[slot].push = push_;
            F.pairs[slot].drag = packed_float3(drag);
        }
        // Those that will not touch in this turn are left out, also when something hits one of them in it.
        float surprise = max(MEET_SURPRISE, float(solid ? rush : max(rush, F.boxes[F.bundle_of[partner]].rush)) * 1e-3f);
        if (near_.on == 0u || (!crossed && push_ == 0.0f && now.gap > turn * (surprise + 2.0f * max(0.0f, -now.along)))) {
            if (m.stop > 0.0f) F.pairs[slot].stop = 0.0f;
            continue;
        }
        m.push = push_;
        m.drag = packed_float3(drag);
        uint at = i * PAIRS_MOST + (skin ? PAIRS_MOST - 1u - skins : cloth);
        F.meets[at] = m;
        if (skin) {
            skins++;
            continue;
        }
        cloth++;
        bool counts = meeting_counts(F, now, push_);
        float3 shares = m.shares;
        if (counts) atomic_add(F.hear_counts[i], hear_share((m.solid != 0u ? 1.0f : 0.0f) - shares.x - shares.y - shares.z));
        for (uint corner = 0u; corner < 3u; corner++) {
            uint other = corner == 0u ? m.a : corner == 1u ? m.b : m.c;
            if (other == i || (corner == 0u ? a.shared : corner == 1u ? b.shared : c.shared) < 0.0f) continue;
            uint n = atomic_add(F.hear_counts[other], 1u | (counts ? hear_share(corner == 0u ? shares.x : corner == 1u ? shares.y : shares.z) : 0u)) & HEAR_COUNT;
            if (n < HEARS_MOST) F.hears[other * HEARS_MOST + n] = at * 4u + corner;
            else lose(F, LIST_HEARS);
        }
    }
    F.meet_counts[i] = rests | cloth | (skins << 8);
    uint much = uint(min(slips, 1.0f) * 1e6f);
    if (F.plan[0].slips < much) atomic_most(F.plan[0].slips, much);
}

// The skin of a solid that is not a mesh, as a point sees it: how far away, which way, and how it moves there.
struct SolidMeet { float gap; float3 n, v; };

SolidMeet meet_solid(FRAME, SheetSolid b, SheetInfo sheet, SheetState s, float share) {
    float3 moved = float3(b.now.at) - float3(b.before.at), at = from_place(sheet, s, float3(b.now.at)) + moved * (1.0f - share);
    float3 x = normalize(mix(float3(b.before.x), float3(b.now.x), share)), y = normalize(mix(float3(b.before.y), float3(b.now.y), share)), z = normalize(mix(float3(b.before.z), float3(b.now.z), share));
    float3 l = float3(dot(at, x), dot(at, y), dot(at, z)), n = float3(0.0f, 1.0f, 0.0f), size = b.size;
    SolidMeet m;
    if (b.kind == SOLID_GROUND) m.gap = l.y;
    else if (b.kind == SOLID_BOX) {
        float3 q = abs(l) - (size - b.rounded), out_ = max(q, float3(0.0f)), way = float3(l.x < 0.0f ? -1.0f : 1.0f, l.y < 0.0f ? -1.0f : 1.0f, l.z < 0.0f ? -1.0f : 1.0f);
        float far_ = length(out_), most = max(q.x, max(q.y, q.z));
        m.gap = far_ + min(most, 0.0f) - b.rounded;
        if (far_ > 0.0f) n = out_ * way / far_;
        else n = q.x == most ? float3(way.x, 0.0f, 0.0f) : q.y == most ? float3(0.0f, way.y, 0.0f) : float3(0.0f, 0.0f, way.z);
    } else {
        float3 off = l - float3(0.0f, b.kind == SOLID_CAPSULE ? clamp(l.y, -size.y, size.y) : 0.0f, 0.0f);
        float far_ = length(off);
        m.gap = far_ - size.x;
        if (far_ > 1e-6f) n = off / far_;
    }
    m.n = x * n.x + y * n.y + z * n.z;
    m.v = (turned_by(b.now, l) - turned_by(b.before, l) + moved) / F.seconds;
    return m;
}

// The start of a held point's path, relative to the grip at the end of the frame.
float3 grip_start(SheetGrip g, float3 at) { return turned_by(g.before, at) + (float3(g.before.at) - float3(g.now.at)); }

// Which solids that are not meshes each point may touch until this runs again, as four bytes with one more than their places in `F.shapes`. Grips also take
// hold here of what slips in between their fingers.
KERNEL_LINE(sheet_near) {
    uint i = listed_point(F, px.x);
    if (i == NO_POINT) return;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    if (!is_solved(sheet)) return;
    float share = asfloat(push.b);
    SheetState s = F.states[sheet_side(F, push.a & 1u) + i];
    uint found = 0u, count = 0u;
    for (uint k = 0u; k < F.shape_count; k++) {
        SolidMeet m = meet_solid(F, F.shapes[k], sheet, s, share);
        if (m.gap - 1.5f * F.find_seconds * max(length(float3(s.v) - m.v), is_held(F, i) ? F.grip_speed : 0.0f) > max(0.5f * p.thick, F.least_gap) + 5e-3f) continue;
        if (count == 4u) {
            lose(F, LIST_SHAPES);
            break;
        }
        found |= (k + 1u) << (8u * count);
        count++;
    }
    F.near_shapes[i] = found;
    if (F.holds[i].grip != 0u) return;
    for (uint k = 0u; k < F.grip_count; k++) {
        SheetCatch c = F.catches[k];
        if (F.grips[k].kind != GRIP_HOLDS || c.sheet != p.owner) continue;
        SheetGrip g = F.grips[k];
        // A pointer rotates about the eye. Catch only what lies between
        // the fingers at this step along the same path as the held points.
        float3 center = mix(grip_start(g, c.at), turned_by(g.now, c.at), share);
        float3 off = from_place(sheet, s, float3(g.now.at)) - center;
        if (length(off) > 0.9f * c.size) continue;
        float3 at = float3(c.at) + turned_back(g.now, off);
        SheetHold h = { k + 1u, packed_float3(at), packed_float3(at), c.at };
        F.holds[i] = h;
        break;
    }
}

// Counts how long each bundle has been calm, before the first turn of a frame, and calls those next to one that has not. `push.a` is the side of the states.
KERNEL_LINE(sheet_calm) {
    if (px.x == 0u) F.plan[0].awake = 0u;
    if (px.x >= F.cloth_bundles) return;
    uint b = px.x, first = F.bundles[b] & BUNDLE_FIRST, count = bundle_size(F.bundles[b]), from_ = sheet_side(F, push.a);
    if (count == 0u) return;
    SheetInfo sheet = F.sheets[F.points[first].owner];
    if ((sheet.state & SHEET_AWAY) != 0u) return;
    bool stirred = (sheet.state & (SHEET_WAKES | SHEET_FOLLOWS | SHEET_WORN)) != 0u || sheet.windy * length(F.wind) > 0.2f;
    float went = 0.0f, size = 0.0f;
    SheetState middle = F.states[from_ + first];
    for (uint k = 0u; k < count; k++) {
        SheetState s = F.states[from_ + first + k];
        SheetMark m = F.marks[first + k];
        went = max(went, length(sheet_way(m.x, m.y, m.z, s.x, s.y, s.z)));
        size = max(size, length(way_to(middle, s)));
        uint grip = F.holds[first + k].grip;
        if (grip != 0u) stirred = stirred || has_moved(F.grips[grip - 1u].before, F.grips[grip - 1u].now);
    }
    // Solids that are meshes are found by the search.
    for (uint k = 0u; k < F.shape_count && !stirred; k++) {
        SheetSolid o = F.shapes[k];
        if (!has_moved(o.before, o.now)) continue;
        SolidMeet m = meet_solid(F, o, sheet, middle, 0.0f);
        stirred = m.gap - 1.5f * length(m.v) * F.seconds < size + 0.01f;
    }
    float calm = 0.0f;
    if (stirred || went > (push.b == 0u ? REST_MOVES : 0.009f)) {
        for (uint k = 0u; k < count; k++) {
            SheetState s = F.states[from_ + first + k];
            SheetMark m = { s.x, s.y, s.z };
            F.marks[first + k] = m;
        }
        if (stirred || F.rests[b].calm < REST_LIVELY) calm = -REST_LIVELY;
    } else calm = min(F.rests[b].calm + F.seconds, 10.0f);
    F.rests[b].calm = calm;
    // A sheet in play sleeps as a whole. A moving fold must not pull against a resting patch.
    if (push.b != 0u && calm < REST_CALM) atomic_most(F.reaches[F.points[first].owner].stir, 1u);
    uint call = call_of(F, b);
    for (uint k = 0u; k < count && call != 0u; k++) call_ring(F, b, first + k, call);
}

// Then decides which bundles move in this frame, and lists them and those next to them. `push.a` is the side of the states.
KERNEL_LINE(sheet_rest) {
    if (px.x >= F.cloth_bundles) return;
    uint b = px.x, first = F.bundles[b] & BUNDLE_FIRST, count = bundle_size(F.bundles[b]), from_ = sheet_side(F, push.a), to = F.cloth_points - from_;
    if (count == 0u) return;
    uint owner = F.points[first].owner;
    SheetRest r = F.rests[b];
    bool away = (F.sheets[owner].state & SHEET_AWAY) != 0u, moves = !away && (F.reaches[owner].stir != 0u || r.calm < REST_CALM || r.called == 2u), stops = !moves && r.rests == 0u, listed = !away && (moves || stops || r.called != 0u);
    for (uint k = 0u; k < count && stops; k++) {
        SheetState s = F.states[from_ + first + k];
        s.v = packed_float3(float3(0.0f));
        s.light = 0.0f;
        if (s.shared >= 0.0f) s.shared = -1.0f - s.shared;
        F.states[from_ + first + k] = F.states[to + first + k] = s;
    }
    if (away) {
        for (uint k = 0u; k < count; k++) F.nodes[first + k].size = 0.0f;
        F.boxes[b].what = 0u;
    }
    // Searches write to the two halves of the pairs in turn, and one that is not listed can come back at either.
    uint newest = F.plan[0].known * F.cloth_points, other = F.cloth_points - newest;
    for (uint k = 0u; k < count && !listed && r.listed != 0u; k++) {
        uint pairs = F.pair_counts[newest + first + k];
        F.pair_counts[other + first + k] = pairs;
        for (uint n = 0u; n < pairs; n++) F.pairs[(other + first + k) * PAIRS_MOST + n] = F.pairs[(newest + first + k) * PAIRS_MOST + n];
    }
    r.rests = moves ? 0u : 1u;
    r.listed = listed ? 1u : 0u;
    r.called = 0u;
    if (away) r.calm = 0.0f;
    F.rests[b] = r;
    if (listed) F.awake[atomic_add(F.plan[0].awake, 1u)] = F.bundles[b];
    if (moves) atomic_add(F.reaches[owner].awake, 1u);
}

// Lets everything go that the grip `push.a` holds, and forgets what it found.
KERNEL_LINE(sheet_let_go) {
    if (F.holds[px.x].grip == push.a + 1u) {
        F.holds[px.x].grip = 0u;
        F.rests[F.bundle_of[px.x]].calm = 0.0f;
    }
    if (px.x > 0u) return;
    SheetCatch none = { 0u, 0u, NO_POINT, packed_float3(float3(0.0f)), 0.0f };
    F.catches[push.a] = none;
}

// Holds points that the processor names.
KERNEL_LINE(sheet_ask) {
    SheetAsk a = F.asks[px.x];
    SheetHold h = { a.grip + 1u, a.now, a.before, a.now };
    if (a.here != 0u) {
        if (is_held(F, a.point)) return;
        SheetGrip g = F.grips[a.grip];
        // The offset belongs to the pose at grab time. The grip may
        // already have a different end pose for this step.
        h.now = packed_float3(turned_back(g.before, from_place(F.sheets[F.points[a.point].owner], F.states[sheet_side(F, push.a) + a.point], float3(g.before.at))));
        h.before = h.now;
        h.from_ = h.now;
    }
    F.holds[a.point] = h;
    F.rests[F.bundle_of[a.point]].calm = 0.0f;
}

// How far a triangle is from where the grip `g` looks for cloth, or below zero when it does not find it.
float seek_triangle(SheetGrip g, float3 a, float3 b, float3 c, OUT(float2) at) {
    if (g.kind == GRIP_NEAR) {
        at = nearest_shares(a, b, c);
        float far_ = length(a + (b - a) * at.x + (c - a) * at.y);
        return far_ < g.reach ? far_ : -1.0f;
    }
    // Moeller and Trumbore 1997, "Fast, Minimum Storage Ray/Triangle Intersection".
    float3 way = g.way, u = b - a, v = c - a, p = cross(way, v), q = cross(-a, u);
    float k = dot(u, p);
    at = float2(0.0f, 0.0f);
    if (abs(k) < 1e-20f) return -1.0f;
    at = float2(-dot(a, p), dot(way, q)) / k;
    return at.x >= 0.0f && at.y >= 0.0f && at.x + at.y <= 1.0f ? dot(v, q) / k : -1.0f;
}

// The grip `push.a` looks for cloth. First all triangles tell how far away they are, and then, with `push.b`, one of the nearest ones writes down where it is met.
KERNEL_LINE(sheet_seek) {
    uint i = px.x;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    if ((sheet.state & SHEET_AWAY) != 0u) return;
    SheetGrip g = F.grips[push.a];
    SheetState s = F.states[sheet_side(F, push.c) + i];
    float3 me = from_place(sheet, s, float3(g.from_));
    for (uint n = 0u; n < 8u * (1u + (p.more >> 24)); n++) {
        SheetRing r = F.rings[ring_of(F, i, p.more, n >> 3)];
        uint to_b = r.to[n & 7u], to_c = r.to[(n + 1u) & 7u] & RING_POINT;
        if ((to_b & RING_JOINED) == 0u) continue;
        to_b &= RING_POINT;
        if (to_b < i || to_c < i) continue;
        float3 b = way_to(s, F.states[sheet_side(F, push.c) + to_b]), c = way_to(s, F.states[sheet_side(F, push.c) + to_c]);
        float2 at;
        float far_ = seek_triangle(g, me, me + b, me + c, at);
        if (far_ < 0.0f || far_ > 4000.0f) continue;
        uint near_ = 0xffffffffu - uint(far_ * 1e6f);
        if (push.b == 0u) {
            atomic_most(F.catches[push.a].near_, near_);
            continue;
        }
        if (F.catches[push.a].near_ != near_ || atomic_claim(F.catches[push.a].told, 0u, 1u) != 0u) continue;
        float3 off = b * at.x + c * at.y;
        F.catches[push.a].sheet = p.owner;
        F.catches[push.a].at = packed_float3(turned_back(g.now, from_place(sheet, s, float3(g.now.at)) + off));
        // It holds one point at least.
        F.catches[push.a].size = max(g.size, 1.01f * min(length(off), min(distance(off, b), distance(off, c))));
    }
}

// And all points that are near enough are held.
KERNEL_LINE(sheet_take) {
    SheetCatch c = F.catches[push.a];
    SheetGrip g = F.grips[push.a];
    uint i = px.x, owner = F.points[i].owner;
    if (c.sheet != owner || is_held(F, i)) return;
    float3 at = turned_back(g.now, from_place(F.sheets[owner], F.states[sheet_side(F, push.c) + i], float3(g.now.at)));
    if (distance(at, float3(c.at)) > c.size) return;
    SheetHold h = { push.a + 1u, packed_float3(at), packed_float3(at), c.at };
    F.holds[i] = h;
    F.rests[F.bundle_of[i]].calm = 0.0f;
}

// Meters a second at which a fastening draws its two places together.
#define CLASP_FASTEST 0.5f

// Worn cloth relaxes once per frame. Keep its load, damping and fastenings
// on the same reference step so the resting shape survives changes in frame time.
#define WEAR_STEP (1.0f / 60.0f)
#define WEAR_RETAIN exp(-9.0f * WEAR_STEP)

// The thread between the two places of a fastening, as `SheetMeeting` has it for things that touch: `n` leads from the first place to the second, `more` is how much too long it is, and `along`
// how fast it gets longer.
struct SheetThread { float3 n; float more, along, heavy, alone; };
struct ButtonStates { SheetState s[6]; };

SheetThread thread_now(float dt, SheetButton b, ButtonStates at) {
    float3 off = float3(0.0f), v = float3(0.0f), of_a = b.shares_a, of_b = b.shares_b;
    float light = 0.0f, shared = 0.0f;
    UNROLL for (uint k = 0u; k < 3u; k++) {
        SheetState s = at.s[k], o = at.s[k + 3u];
        off += way_to(at.s[0], o) * of_b[k] - way_to(at.s[0], s) * of_a[k];
        v += float3(o.v) * of_b[k] - float3(s.v) * of_a[k];
        light += sq(of_a[k]) * s.light + sq(of_b[k]) * o.light;
        shared += abs(of_a[k]) * s.light * max(s.shared, abs(of_a[k])) + abs(of_b[k]) * o.light * max(o.shared, abs(of_b[k]));
    }
    SheetThread t;
    float far_ = length(off);
    t.n = off / max(far_, 1e-9f);
    t.more = far_ - b.gap;
    t.along = dot(v, t.n);
    t.heavy = shared > 0.0f ? MEET_HARD / (shared * dt) : 0.0f;
    t.alone = shared > 0.0f ? light / shared : 0.0f;
    return t;
}

// How fast it should get longer.
float thread_wants(float dt, SheetThread t) { return t.more < 0.0f ? -t.more * MEET_CLOSER / dt : -min(t.more * PART_SHARE / dt, CLASP_FASTEST); }

// What the fastenings of a point do to it in a small step. `list` is `SheetPoint.ties`, and `shared` as in `touch_force`.
float3 tie_force(FRAME, float dt, uint from_, uint list, INOUT(float) shared) {
    float3 force = float3(0.0f);
    uint first = list & 0xffffffu, count = list >> 24;
    for (uint k = 0u; k < count; k++) {
        uint tie = F.ties[first + k], corner = tie % 6u;
        SheetClasp c = F.clasps[tie / 6u];
        if (c.holds == 0u) continue;
        SheetButton b = F.buttons[tie / 6u];
        ButtonStates at;
        UNROLL for (uint n = 0u; n < 3u; n++) {
            at.s[n] = F.states[from_ + b.a[n]];
            at.s[n + 3u] = F.states[from_ + b.b[n]];
        }
        SheetThread t = thread_now(dt, b, at);
        float3 of_a = b.shares_a, of_b = b.shares_b;
        float mine = corner < 3u ? of_a[corner] : -of_b[corner - 3u], pull = min(c.pull + (t.along - thread_wants(dt, t)) * t.heavy, b.most);
        if (pull > 0.0f || -t.more < 3.0f * dt * max(MEET_SUDDEN, t.along)) shared += abs(mine);
        force += t.n * (max(pull, 0.0f) * mine);
    }
    return force;
}

// Buttons, zips and ties: each closed pair is a thread that holds its two places together when it is tight, until something pulls harder.
KERNEL_LINE(sheet_fasten) {
    float dt = push.b != 0u ? WEAR_STEP : F.dt;
    SheetButton b = F.buttons[px.x];
    SheetClasp c = F.clasps[px.x];
    uint asked = F.asked[px.x], one = F.bundle_of[b.a[0]], two = F.bundle_of[b.b[0]];
    if (asked != c.asked) {
        wake_bundle(F, one);
        wake_bundle(F, two);
        if ((asked & 1u) != 0u && c.state == CLASP_OPEN) c.state = CLASP_CLOSES;
        if ((asked & 1u) == 0u) c.state = CLASP_OPEN;
        c.asked = asked;
        c.pull = 0.0f;
    }
    ButtonStates at;
    float fast = 0.0f;
    for (uint k = 0u; k < 6u; k++) {
        at.s[k] = F.states[sheet_side(F, push.a) + (k < 3u ? b.a[k] : b.b[k - 3u])];
        fast = max(fast, length(float3(at.s[k].v)));
    }
    c.holds = c.state != CLASP_OPEN && (F.sheets[F.points[b.a[0]].owner].state & SHEET_AWAY) == 0u && (F.sheets[F.points[b.b[0]].owner].state & SHEET_AWAY) == 0u ? 1u : 0u;
    if (c.holds != 0u) {
        call_bundle(F, two, call_of(F, one));
        call_bundle(F, one, call_of(F, two));
        if (fast > WAKE_SPEED) {
            wake_bundle(F, one);
            wake_bundle(F, two);
        }
    }
    SheetThread t = thread_now(dt, b, at);
    // Between two that rest all stays as it is.
    if (c.holds != 0u && t.heavy > 0.0f) {
        // What it does beyond that in each step goes over into it bit by bit, as for things that touch.
        c.pull = max(c.pull + (t.along - thread_wants(dt, t)) * t.heavy * min(MEET_KEEPS, 2.0f * t.alone), 0.0f);
        if (t.more < 2e-3f) c.state = CLASP_CLOSED;
        if (c.pull > b.most) {
            c.pull = b.most;
            if (c.state == CLASP_CLOSED) {
                c.state = CLASP_OPEN;
                c.holds = 0u;
                c.pull = 0.0f;
            }
        }
    }
    F.clasps[px.x] = c;
}

// Forgets what grips were asked for in the turn before the last one. `push.a` is the half of `pulls` for the coming one.
KERNEL_LINE(sheet_ease) { F.pulls[push.a * GRIPS_MOST + px.x] = 0u; }

// Meters a point stays behind a grip when it slips.
#define HOLD_GIVES 5e-4f
#define PULL_UNITS 1024.0f

float2 stiff_halves(uint v) { return float2(float(int(v << 16) >> 16), float(int(v) >> 16)); }

// The triangles around a point and how stiff they are.
struct RingStiff { SheetRing r; SheetStiff q[8]; };
RingStiff ring_stiff(FRAME, uint ring, uint stiff) {
    RingStiff a;
    a.r = F.rings[ring];
    UNROLL for (uint k = 0u; k < 8u; k++) a.q[k] = F.stiff[stiff * 8u + k];
    return a;
}

// Yarns rub on each other also when cloth hardly moves, which ends its slowest swings and its creeping: below so many meters a second it loses up to this share of its speed in a second.
// That is less than a hundredth of its weight, so it still goes wherever something pulls it.
#define CREEPS 0.008f
#define CREEP_ENDS 30.0f

// How the neighbours of a point go: the sum of their speeds, how many there are, one over the height of the lowest triangle at rest, and a bit for each that rests. `back` adds up the speeds
// that take the point back to those from which it is too far, and `longs` counts them. `grip` is the fraction of the longest stretched edge still within its allowed length.
struct RingGoes { float3 v; float count, steep; uint rests; float3 back; float longs, grip; };
// Meters by which a point may move against its neighbours in a step, as a share of that height, and how fast it may go at all. Nothing that cloth does by itself comes near this.
#define RING_MOST 0.2f
// Beyond this multiple of the rest length, limit separation and bring the
// ends of the edge back together at up to this many meters per second.
#define EDGE_MOST 1.3f
#define EDGE_BACK 4.0f
// What stops do to a point in a small step takes it no farther than this share of the height of its lowest triangle.
#define STOP_FARTHEST 0.04f
#define SHEET_FASTEST 60.0f

// What the triangles of a ring do to the point in its middle: they pull it as far as they are stretched and leaning, and lose some of it by rubbing. `stiff` is the
// number of the ring in `F.stiff`. In the first step of a turn comes what lasts for all of it: how far the cloth has given way, and the push of the air that it moves
// through, with the wind `blows`.
// Cloth that is squeezed bends out of the way in folds that are smaller than its triangles, and pushes back no harder than before (Choi and Ko 2002, "Stable but Responsive
// Cloth"). When so much of it is folded up, there is no room for more.
#define SQUEEZED_MOST 0.25f
float stretch_felt(float stretch, float least) { return max(stretch, -min(least, SQUEEZED_MOST)) + min(stretch + SQUEEZED_MOST, 0.0f); }

float3 ring_force(FRAME, uint from_, RingStiff a, uint stiff, SheetState s, SheetTurn t, bool first, SheetPoint p, float3 blows, INOUT(RingGoes) goes, INOUT(float3) lasting) {
    float3 v = s.v, force = float3(0.0f), e[8], w[8];
    // All neighbours are asked for before any of them is needed, which takes the card no longer than asking for one.
    UNROLL for (uint k = 0u; k < 8u; k++) {
        SheetState o = F.states[from_ + (a.r.to[k] & RING_POINT)];
        e[k] = way_to(s, o);
        w[k] = float3(o.v) - v;
        if (o.shared < 0.0f) goes.rests |= 1u << k;
    }
    UNROLL for (uint k = 0u; k < 8u; k++) {
        SheetStiff q = a.q[k];
        uint n = (k + 1u) & 7u;
        float2 kb = stiff_halves(q.b) * t.slope, kc = stiff_halves(q.c) * t.slope;
        float along_weft = float(q.along & 0xffffu) * t.hard, along_warp = float(q.along >> 16) * t.hard, both = float(q.aslant & 1023u) * t.hard_both, shear = float((q.aslant >> 10) & 4095u) * t.hard_shear;
        float yields = float(q.aslant >> 22), least_weft = yields * t.yields_weft / max(along_weft, 1e-20f), least_warp = yields * t.yields_warp / max(along_warp, 1e-20f);
        if ((a.r.to[k] & RING_JOINED) != 0u) {
            goes.v += w[k];
            goes.count += 1.0f;
            goes.steep = max(goes.steep, max(length(kb), length(kc)));
        }
        // The lengths at rest follow from how the shares change over the bolt.
        float2 rest = float2(length(kc), length(kb)) / max(abs(kb.x * kc.y - kb.y * kc.x), 1e-9f), long_ = float2(length(e[k]), length(e[n]));
        if ((a.r.to[k] & RING_JOINED) != 0u && (long_.x > rest.x * EDGE_MOST || long_.y > rest.y * EDGE_MOST)) {
            for (uint side = 0u; side < 2u; side++) {
                float over = side == 0u ? long_.x - rest.x * EDGE_MOST : long_.y - rest.y * EDGE_MOST;
                if (over <= 0.0f) continue;
                float d = side == 0u ? long_.x : long_.y;
                float3 way = (side == 0u ? e[k] : e[n]) / d;
                goes.back += way * (0.5f * max(dot(side == 0u ? w[k] : w[n], way) + min(over / F.dt, EDGE_BACK), 0.0f));
                goes.longs += 1.0f;
                goes.grip = min(goes.grip, 1.0f - over / d);
            }
        }
        // How the cloth runs through space along its weft and its warp, and how that changes.
        float3 weft = e[k] * kb.x + e[n] * kc.x, warp = e[k] * kb.y + e[n] * kc.y;
        float long_weft = max(length(weft), 1e-6f), long_warp = max(length(warp), 1e-6f);
        weft /= long_weft;
        warp /= long_warp;
        float3 weft_goes = w[k] * kb.x + w[n] * kc.x, warp_goes = w[k] * kb.y + w[n] * kc.y;
        float far_weft = stretch_felt(long_weft - 1.0f, least_weft), far_warp = stretch_felt(long_warp - 1.0f, least_warp);
        float more_weft = far_weft + t.loss * dot(weft, weft_goes), more_warp = far_warp + t.loss * dot(warp, warp_goes);
        float pull_weft = along_weft * more_weft + both * more_warp;
        float pull_warp = along_warp * more_warp + both * more_weft;
        float lean = dot(weft, warp);
        // Squashed triangles would lean more stiffly than a step carries.
        float3 lean_weft = (warp - weft * lean) / max(long_weft, 0.8f), lean_warp = (weft - warp * lean) / max(long_warp, 0.8f);
        float pull_lean = shear * (lean + t.loss * (dot(lean_weft, weft_goes) + dot(lean_warp, warp_goes)));
        force += (weft * pull_weft + lean_weft * pull_lean) * (kb.x + kc.x) + (warp * pull_warp + lean_warp * pull_lean) * (kb.y + kc.y);
        if (!first || (a.r.to[k] & RING_JOINED) == 0u) continue;
        // The stretch that all yarns have got used to pulls less.
        float3 used = F.eased[stiff * 8u + k], now = float3(far_weft, far_warp, lean);
        used += (now - used) * min(p.eases * F.dt * float(F.turn), 1.0f);
        F.eased[stiff * 8u + k] = packed_float3(used);
        pull_weft = -p.gives * (along_weft * used.x + both * used.y);
        pull_warp = -p.gives * (along_warp * used.y + both * used.x);
        pull_lean = -p.gives * shear * used.z;
        lasting += (weft * pull_weft + lean_weft * pull_lean) * (kb.x + kc.x) + (warp * pull_warp + lean_warp * pull_lean) * (kb.y + kc.y);
        // The air pushes along the normal, and a little along the cloth.
        float3 face = cross(e[k], e[n]), wind = blows - (v + (w[k] + w[n]) / 3.0f);
        float size = max(length(face), 1e-20f), hard = length(wind) * p.air;
        lasting += face * (hard * dot(wind, face) / size) * 0.98f + wind * (hard * size * 0.02f);
    }
    return force;
}

// What the folds around a point do to it. `list` is `SheetPoint.bends`.
float3 bend_force(FRAME, uint from_, SheetState s, uint list) {
    float3 force = float3(0.0f);
    uint at = list & 0xffffffu, count = list >> 24;
    for (uint k = 0u; k < count; k += 8u) {
        SheetBend b[8];
        SheetState o[8];
        UNROLL for (uint n = 0u; n < 8u; n++) b[n] = F.bends[at + k + n];
        UNROLL for (uint n = 0u; n < 8u; n++) o[n] = F.states[from_ + b[n].to];
        UNROLL for (uint n = 0u; n < 8u; n++) force += (float3(o[n].v) - float3(s.v)) * b[n].loss - way_to(s, o[n]) * b[n].stiff;
    }
    return force;
}

// What touches a point does this to it in a small step. `meets` is `SheetTurn.meets`, `since` how many seconds of the turn have passed, and `shared` adds up its shares of all pairs that
// push it now or in the next steps.
#define MEETS_AT_ONCE 4u
float3 touch_force(FRAME, uint from_, uint i, uint meets, bool first_step, float since, INOUT(float) shared, INOUT(bool) on_solid) {
    float3 force = float3(0.0f);
    uint own = meets & 255u, all_ = own + (meets >> 16);
    // Asking for a few at once takes the card no longer than asking for one.
    for (uint first = 0u; first < all_; first += MEETS_AT_ONCE) {
        uint slots[MEETS_AT_ONCE];
        SheetMeet meets_[MEETS_AT_ONCE];
        SheetState s[MEETS_AT_ONCE], a[MEETS_AT_ONCE], b[MEETS_AT_ONCE], c[MEETS_AT_ONCE];
        UNROLL for (uint n = 0u; n < MEETS_AT_ONCE; n++) {
            uint k = min(first + n, all_ - 1u);
            slots[n] = k < own ? (i * PAIRS_MOST + k) * 4u + 3u : F.hears[i * HEARS_MOST + k - own];
        }
        UNROLL for (uint n = 0u; n < MEETS_AT_ONCE; n++) meets_[n] = F.meets[slots[n] >> 2];
        UNROLL for (uint n = 0u; n < MEETS_AT_ONCE; n++) {
            s[n] = F.states[from_ + meets_[n].i];
            a[n] = F.states[from_ + meets_[n].a];
            b[n] = F.states[from_ + meets_[n].b];
            c[n] = F.states[from_ + meets_[n].c];
            if (first_step) {
                s[n].shared = max(s[n].shared, heard_shares(F, meets_[n].i));
                a[n].shared = max(a[n].shared, heard_shares(F, meets_[n].a));
                b[n].shared = max(b[n].shared, heard_shares(F, meets_[n].b));
                c[n].shared = max(c[n].shared, heard_shares(F, meets_[n].c));
            }
        }
        UNROLL for (uint n = 0u; n < MEETS_AT_ONCE; n++) {
            if (first + n >= all_) continue;
            SheetMeet m = meets_[n];
            on_solid = on_solid || m.solid != 0u;
            uint corner = slots[n] & 3u;
            float3 k = m.shares;
            float mine = corner == 0u ? k.x : corner == 1u ? k.y : corner == 2u ? k.z : (m.solid != 0u ? 1.0f : 0.0f) - k.x - k.y - k.z;
            SheetMeeting now = meeting_now(F, m, s[n], a[n], b[n], c[n], since);
            float3 pushed = meeting_force(F, m, now) + float3(m.n) * (m.stop / F.dt);
            force += pushed * mine;
            if (meeting_counts(F, now, dot(pushed, pushed))) shared += abs(mine);
            if (corner == 3u && m.solid != 0u) lean_on(F, i, m.solid - 1u, pushed * -F.dt);
        }
    }
    return force;
}

// The solids near a point take what they hold it off with out of its speed `v`, or into it.
float3 off_solids(FRAME, uint i, SheetState s, SheetTurn t, float since, float share, float3 v) {
    // The skin of solid meshes, as a plane for each place where it is near.
    for (uint k = 0u; k < ((t.meets >> 8) & 255u); k++) {
        SheetMeet m = F.meets[i * PAIRS_MOST + PAIRS_MOST - 1u - k];
        float3 n = m.n, slip = v - float3(m.v);
        float gap = dot(sheet_way(m.x, m.y, m.z, s.x, s.y, s.z) - float3(m.v) * since, n) - m.thick, along = dot(slip, n);
        float push_ = (gap > 0.0f ? -gap / F.dt : min(-gap * PART_SHARE / F.dt + PART_FREE, PART_FASTEST)) - along;
        if (push_ <= 0.0f) continue;
        slip -= n * along;
        float slides = length(slip), holds = m.grip * max(push_, 0.0f);
        float3 change = n * push_ - slip * (slides > holds ? holds / slides : 1.0f);
        v += change;
        lean_on(F, i, m.solid - 1u, change * (-1.0f / t.light));
    }
    if (t.shapes == 0u) return v;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    for (uint near_ = t.shapes; near_ != 0u; near_ >>= 8) {
        SheetSolid b = F.shapes[(near_ & 255u) - 1u];
        SolidMeet m = meet_solid(F, b, sheet, s, share - F.dt / F.seconds);
        float gap = m.gap - max(0.5f * p.thick, F.least_gap);
        float3 slip = v - m.v;
        float along = dot(slip, m.n), want = gap > 0.0f ? -gap / F.dt : min(-gap * PART_SHARE / F.dt + PART_FREE, PART_FASTEST);
        float push_ = want - along;
        if (push_ <= 0.0f) continue;
        slip -= m.n * along;
        float slides = length(slip), holds = mix(p.slides, p.grips, b.rough) * max(push_, 0.0f);
        float3 change = m.n * push_ - slip * (slides > holds ? holds / slides : 1.0f);
        v += change;
        lean_on(F, i, b.number, change * (-1.0f / t.light));
    }
    return v;
}

// What folds that are not flat at rest add to `bend_force`. `list` is `SheetPoint.creases`.
float3 crease_force(FRAME, uint from_, uint list) {
    float3 force = float3(0.0f);
    uint at = list & 0xffffffu, count = list >> 24;
    for (uint k = 0u; k < count; k++) {
        SheetCrease r = F.creases[at + k];
        SheetState a = F.states[from_ + r.a], b = F.states[from_ + r.b], c = F.states[from_ + r.c], d = F.states[from_ + r.d];
        float3 along = way_to(a, b), one = normalize(cross(along, way_to(a, c)) + float3(1e-20f)), two = normalize(cross(way_to(a, d), along) + float3(1e-20f));
        // The push goes along the middle between both normals. That is their sum as long as the fold is nearly flat, and square to their difference when both sides lie on each other.
        float3 open_ = one + two, shut = one - two;
        force += (open_ * length(open_) + cross(normalize(along + float3(1e-20f)), shut) * length(shut)) * (0.25f * r.push);
    }
    return force;
}

// Takes a held point to where its grip wants it. `asked` is what all points of that grip asked for in the last turn, in newtons.
void hold_point(FRAME, uint i, SheetInfo sheet, float light, float share, uint half_, bool last, float grip, INOUT(SheetState) s, INOUT(float3) v) {
    SheetHold h = F.holds[i];
    if (h.grip == 0u) return;
    SheetGrip g = F.grips[h.grip - 1u];
    if (g.kind != GRIP_HOLDS) return;
    float dt = F.dt;
    float3 before = grip_start(g, h.before), end = turned_by(g.now, h.now);
    float3 goal = mix(before, end, share), off = from_place(sheet, s, float3(g.now.at)), want = (goal - off) / dt;
    float fast = length(want), given = 1.0f;
    float limit = F.grip_speed;
    // Count only the gap the point cannot close this step. A taut edge
    // or a solid can hold it back even when the hand is moving slowly.
    float room = 0.0f;
    if (h.grip <= GRIPS_MOST && asuint(g.most) != 0x7f800000u) {
        room = 1.2f * max(g.size, F.catches[h.grip - 1u].size);
        if (fast * dt > room + limit * dt) {
            F.holds[i].grip = 0u;
            return;
        }
    }
    if (fast > limit) want *= limit / fast;
    float3 need = want - v;
    // What all points of the grip asked for in the last turn tells how much of it there is for each.
    if (h.grip <= GRIPS_MOST) {
        float asked = length(need) / (light * dt), all_ = float(F.pulls[(half_ ^ 1u) * GRIPS_MOST + h.grip - 1u]) / PULL_UNITS;
        given = min(all_ > g.most ? g.most / all_ : 1.0f, asked > g.most ? g.most / asked : 1.0f);
        if (last) atomic_add(F.pulls[half_ * GRIPS_MOST + h.grip - 1u], uint(min(asked, 1e4f) * PULL_UNITS));
    }
    // Tension can loosen a hand or slow a displaced pin on its way
    // back to its anchor. A pin never changes its attachment.
    bool pin = h.grip > GRIPS_MOST;
    if (room > 0.0f || (pin && fast > limit)) given = min(given, grip);
    v += need * given;
    if (given == 1.0f) {
        s.light = 0.0f;
        return;
    }
    if (pin) return;
    // The cloth slips through the fingers, which go on pulling at it.
    float3 now = off + v * dt, left = goal - now;
    float far_ = length(left);
    if (far_ <= HOLD_GIVES) return;
    // Slip by the missed distance at this step, leaving the rest of the
    // grip's motion for the remaining steps of the frame.
    h.now = packed_float3(float3(h.now) - turned_back(g.now, left * (1.0f - HOLD_GIVES / far_)));
    h.before = h.now;
    if (distance(float3(h.now), float3(h.from_)) > room) h.grip = 0u;
    F.holds[i] = h;
}

#define LAYER_GAP 0.009f

// A panel can move farther over the body where the fit is loose.
float fit_room(SheetState skin) { return mix(FIT_TIGHT, FIT_LOOSE, skin.light); }
float contact_share(SheetState skin, float3 off) {
    float room = fit_room(skin);
    return 1.0f - smoothstep(room * 0.5f, room, length(off));
}

// One small step. `push.a` has the side of the states that is read in bit 0, and says in bits 1 and 2 whether the step is the first or the last of its turn. `push.b` is
// the share of the frame that has passed when it is over, and `push.c` the half of `pulls` for this turn. `push.d` counts the steps of the turn before this one.
KERNEL_LINE(sheet_move) {
    uint i = listed_point(F, px.x), from_ = sheet_side(F, push.a & 1u), to = F.cloth_points - from_;
    if (i == NO_POINT) return;
    if (px.x == 0u) F.plan[0].each[0] = 0u;
    bool first = (push.a & 2u) != 0u, last = (push.a & 4u) != 0u;
    float share = asfloat(push.b), dt = F.dt, since = dt * float(push.d), shared = 0.0f;
    SheetState s = F.states[from_ + i];
    if (s.shared < 0.0f && (!first || (F.meet_counts[i] & MEETS_NONE) != 0u)) {
        if (first && F.hear_counts[i] != 0u) F.hear_counts[i] = 0u;
        return;
    }
    SheetTurn t = F.at_turn[i];
    RingStiff around = ring_stiff(F, i, i);
    float3 force = float3(0.0f), v = s.v, blows = float3(0.0f);
    SheetPoint p;
    p.gives = p.eases = p.air = 0.0f;
    if (first) {
        p = F.points[i];
        t.light = p.light;
        t.loss = p.loss;
        t.slope = p.slope;
        t.hard = p.hard;
        t.hard_both = p.hard_both;
        t.hard_shear = p.hard_shear;
        t.yields_weft = p.yields_weft;
        t.yields_warp = p.yields_warp;
        t.more = p.more;
        t.bends = p.bends;
        t.creases = p.creases;
        t.ties = p.ties;
        t.shapes = F.near_shapes[i];
        t.about = (F.holds[i].grip != 0u ? TURN_HELD : 0u) | (is_solved(F.sheets[p.owner]) ? 0u : TURN_FOLLOWS);
        blows = F.airs[i];
        uint heard = min(F.hear_counts[i] & HEAR_COUNT, HEARS_MOST), all_ = i * HEARS_MOST;
        if (F.held[HELD_MOST_HEARD] < heard) atomic_most(F.held[HELD_MOST_HEARD], heard);
        t.meets = F.meet_counts[i] | (heard << 16);
        // In an order that does not depend on threads, as in `sheet_pick`.
        for (uint k = 1u; k < heard; k++) {
            uint one = F.hears[all_ + k], at = k;
            for (; at > 0u && F.hears[all_ + at - 1u] > one; at--) F.hears[all_ + at] = F.hears[all_ + at - 1u];
            if (at != k) F.hears[all_ + at] = one;
        }
    }
    // Others read it in the first step.
    if (last) F.hear_counts[i] = 0u;
    if ((t.about & TURN_FOLLOWS) != 0u) {
        // What touches these does not move them.
        s.light = s.shared = 0.0f;
        s.x += sheet_units(s.v.x * dt);
        s.y += sheet_units(s.v.y * dt);
        s.z += sheet_units(s.v.z * dt);
        F.states[to + i] = s;
        if (first) F.at_turn[i] = t;
        return;
    }
    if ((push.a & 8u) != 0u) F.leans[2u * i].solid = F.leans[2u * i + 1u].solid = 0u;
    RingGoes goes = { float3(0.0f), 0.0f, 1.0f, 0u, float3(0.0f), 0.0f, 1.0f };
    float3 lasting = float3(0.0f);
    force += ring_force(F, from_, around, i, s, t, first, p, blows, goes, lasting);
    // A pull runs through cloth that rests as fast as through any other.
    if (first && goes.rests != 0u && length(v) > WAKE_SPEED) {
        for (uint k = 0u; k < 8u; k++) if (((goes.rests >> k) & 1u) != 0u) wake_bundle(F, F.bundle_of[around.r.to[k] & RING_POINT]);
    }
    // Folds are much softer than threads, but whatever pushes seldom feeds what swings to and fro in twice that time (Tuckerman, Berne and Martyna 1992, "Reversible multiple time scale
    // molecular dynamics"), and cloth that is pulled tight does.
    force += bend_force(F, from_, s, t.bends) + crease_force(F, from_, t.creases);
    for (uint k = 0u; k < t.more >> 24; k++) {
        uint stiff = F.cloth_points + (t.more & 0xffffffu) + k;
        force += ring_force(F, from_, ring_stiff(F, ring_of(F, i, t.more, k + 1u), stiff), stiff, s, t, first, p, blows, goes, lasting);
    }
    // Pushing only at the start of a turn would feed a swing that takes just as long as a turn.
    if (first) {
        t.lasting = packed_float3(lasting);
        F.at_turn[i] = t;
    }
    force += t.lasting;
    bool on_solid = false;
    if (t.meets != 0u) force += touch_force(F, from_, i, t.meets, first, since, shared, on_solid);
    if ((t.ties >> 24) != 0u) force += tie_force(F, dt, from_, t.ties, shared);
    s.light = t.light;
    s.shared = shared;
    v += (F.gravity + force * t.light) * dt;
    v *= 1.0f - CREEP_ENDS * dt * max(0.0f, 1.0f - length(v) / CREEPS);
    // Whatever goes wrong, cloth stays together.
    float3 with_ = float3(s.v) + goes.v / max(goes.count, 1.0f), against = v - with_;
    float fast = length(against), most = RING_MOST / (goes.steep * dt);
    if (!(fast < most)) v = with_ + (fast < 1e9f ? against * (most / fast) : float3(0.0f));
    // The edge correction uses the speed at the start of the step. Subtract
    // the part already supplied by the forces above. Applying it twice can
    // turn a steady pull into an oscillation across the whole panel.
    if (goes.longs > 0.0f) {
        float3 back = goes.back / goes.longs;
        v += back * clamp(1.0f - dot(back, v - float3(s.v)) / max(dot(back, back), 1e-12f), 0.0f, 1.0f);
        atomic_add(F.held[HELD_DRAWN], 1u);
    }
    fast = length(v);
    if (!(fast < SHEET_FASTEST)) v = fast < 1e9f ? v * (SHEET_FASTEST / fast) : float3(0.0f);

    if ((t.about & TURN_HELD) != 0u) hold_point(F, i, F.sheets[F.points[i].owner], t.light, share, push.c, last, goes.grip, s, v);
    uint state = F.sheets[F.points[i].owner].state;
    // A moving joint must not pull a taut edge farther apart. Let the
    // stretch constraint above move it back before applying the fit again.
    if ((state & (SHEET_WORN | SHEET_SLIDING)) != 0u && goes.longs == 0.0f) {
        SheetState skin = F.states[3u * F.cloth_points + i];
        float3 body = F.states[2u * F.cloth_points + i].v, n = skin.v;
        float3 delta = way_to(skin, s) + body * (F.seconds * (1.0f - share) + dt);
        float room = max(skin.shared - 0.002f, 0.0f);
        if ((state & SHEET_WORN) != 0u) {
            // Distribute drift over a whole frame, including on the last substep.
            float3 along = body - delta / F.seconds;
            if ((t.about & TURN_HELD) == 0u) {
                // Loose points still hang from the wearer during interaction.
                // Match the resting sag in sheet_wear. With retention r and
                // step h its equilibrium is x = r * (x + g*h*h).
                const float spring = (1.0f / WEAR_RETAIN - 1.0f) / (WEAR_STEP * WEAR_STEP);
                const float damping = 2.0f * sqrt(spring);
                v += ((body - v) * damping - delta * spring) * dt;
                // A grip elsewhere must not pull a fitted sleeve flat across
                // a bent joint. Retain its clearance about the resting sag,
                // leaving a directly gripped panel free to slide.
                if ((state & (SHEET_FITTED | SHEET_GRIPPED)) == SHEET_FITTED) {
                    float3 sag = F.gravity / spring;
                    float3 target = along + sag / F.seconds;
                    v = mix(target, v, WEAR_RETAIN);
                    room = min(room, max(0.0f, -dot(n, sag)) + FIT_CLEARANCE);
                }
                v = mix(along, v, skin.light);
            }
            v += n * max(0.0f, dot(n, along - v) - room / F.seconds);
        } else {
            // A released patch can cross the air between the garment and
            // the skin. Resist only motion through the underlying layers.
            float gap = dot(delta, n) + room - F.coverage[i].y * LAYER_GAP;
            float closing = dot(n, body - v) - gap / (gap > 0.0f ? dt : F.seconds);
            v += n * (contact_share(skin, delta) * max(0.0f, closing));
        }
    }
    // A blocked grip yields to the solid. A tip or edge can block
    // the patch between corners without touching any corner directly.
    float3 wanted = v;
    v = off_solids(F, i, s, t, since, share, v);
    if (s.light == 0.0f && (on_solid || any(v != wanted))) s.light = t.light;

    s.v = packed_float3(v);
    s.x += sheet_units(v.x * dt);
    s.y += sheet_units(v.y * dt);
    s.z += sheet_units(v.z * dt);
    F.states[to + i] = s;
    if (last) {
        SheetNode n = F.nodes[i];
        SheetBase b = F.bases[i];
        float off = length(sheet_way(n.x, n.y, n.z, s.x, s.y, s.z) - float3(n.v) * ((share - F.plan[0].since) * F.seconds));
        float strays = length(sheet_way(b.x, b.y, b.z, s.x, s.y, s.z) - float3(b.v) * ((share - F.plan[0].gone) * F.seconds));
        // Asking first is quicker than having all points wait for each other.
        uint much = uint(min(off, 1.0f) * 1e6f), more = uint(min(strays, 1.0f) * 1e6f);
        if (F.plan[0].off < much) atomic_most(F.plan[0].off, much);
        if (F.plan[0].strays < more) atomic_most(F.plan[0].strays, more);
    }
}

// After each small step, `sheet_check` finds the pairs that came closer than they may, `sheet_share` works out what each of them has to do against that, and `sheet_stop` does it to both sides
// alike, a few times over. A pair takes from one side what it gives to the other, so the cloth as a whole goes on as it did. A point in many such pairs gives each of them a part of its weight, by how
// much that pair needs, so together they never throw it back, and what moves can only get slower (Tonge, Benevolenski and Voroshilov 2012, "Mass splitting for jitter-free parallel rigid body
// simulation"). What a pair did in all rounds of a step it does again in the next one from the start, and takes back what of it was too much, so a push goes on through many layers from step to step.
// `push.a` has the side of the states after the step in bit 0, the round in bits 1 to 6, whether nothing comes after it in bit 7, and above that the steps of the turn before this one.
// `push.b` is the share of the frame that has passed, and `push.d` counts the rounds of the frame. Each round has its half of `F.need_sums`, and clears the one for the next.
// Two pairs that push against each other at a sharp angle may never agree. What is still too fast after all rounds goes to `sheet_zone`: bit 7 of `push.a` says that there are no more rounds.
// `push.c` has bit 0 then to keep what the pairs did for the next turn, and bit 1 when zones have been tried as often as they may be.
#define STOP_LEAST 1e-3f
#define NEED_UNITS 65536.0f
#define NEED_MOST 200.0f
// Two sides with less room between them than this share of how thick they are must not come any closer. Zones grow so often at most in a small step until that is so.
#define ZONE_ROOM 0.02f
#define ZONE_MOST 64u
// One thread looks after all zones, so there is only so much of that in a frame: pairs that it looks at, and points that it moves four times as much. Cloth that lies crumpled on itself would
// need more. When it is used up, pairs stay as the rounds leave them until the next frame.
#define ZONE_WORK 131072u
// Whether the two sides of a pair still come closer with hardly any room left between them, so that they would soon be through each other. `from_` is the side of the states after the step,
// and `since` how many seconds of the turn have passed then.
bool pair_breaks(FRAME, uint from_, SheetMeet m, float since) {
    if ((m.what & PAIR_KIND) == PAIR_CROSSED) return false;
    SheetState s = F.states[from_ + m.i], a = F.states[from_ + m.a], b = F.states[from_ + m.b], c = F.states[from_ + m.c];
    if (max(max(s.light, a.light), max(b.light, c.light)) <= 0.0f) return false;
    SheetMeeting now = meeting_now(F, m, s, a, b, c, since);
    return now.along < -STOP_LEAST && now.gap + m.thick < ZONE_ROOM * m.thick;
}

KERNEL_LINE(sheet_check) {
    uint i = listed_point(F, px.x), round_ = (push.a >> 1) & 63u;
    if (i == NO_POINT) return;
    bool last = (push.a & 128u) != 0u;
    uint own = F.meet_counts[i] & 255u, from_ = sheet_side(F, push.a & 1u), half_ = (round_ & 1u) * F.cloth_points, too_fast = 0u, all_ = 0u;
    if (last && (push.c & 1u) != 0u) {
        uint pairs = (F.plan[0].known * F.cloth_points + i) * PAIRS_MOST;
        for (uint k = 0u; k < own; k++) F.pairs[pairs + (F.meets[i * PAIRS_MOST + k].what >> 8)].stop = F.meets[i * PAIRS_MOST + k].stop;
    }
    if (round_ != 0u && F.plan[0].stops + 1u < push.d) return;
    float since = F.dt * float((push.a >> 8) + 1u);
    for (uint k = 0u; k < own; k++) {
        uint slot = i * PAIRS_MOST + k;
        SheetMeet m = F.meets[slot];
        SheetState s = F.states[from_ + m.i], a = F.states[from_ + m.a], b = F.states[from_ + m.b], c = F.states[from_ + m.c];
        // How much faster the two come closer than they may, or slower, for one that has pushed against that.
        float need = 0.0f;
        if ((m.what & PAIR_KIND) != PAIR_CROSSED && max(max(s.light, a.light), max(b.light, c.light)) > 0.0f) {
            SheetMeeting now = meeting_now(F, m, s, a, b, c, since);
            float way = now.gap + m.thick - now.along * F.dt;
            // A grip can press on several edges at once. Each pair
            // shares the correction, so the next step must still ask
            // for the clearance the last step could not supply.
            bool held = (m.what & PAIR_HELD) != 0u;
            float nearest = held || (m.what & PAIR_ROUND) != 0u ? 0.85f : MEET_NEAREST;
            float rate = MEET_FARTHEST / F.dt;
            float left = max(way - nearest * m.thick, held ? -PART_FASTEST / rate : 0.0f);
            need = clamp(-now.along - left * rate, m.stop > 0.0f ? -NEED_MOST : 0.0f, NEED_MOST);
            if (abs(need) < STOP_LEAST) need = 0.0f;
        }
        F.needs[slot] = need;
        if (need == 0.0f) continue;
        all_++;
        if (need > 0.0f) too_fast++;
        if (last) {
            if (need <= 0.0f || ((push.c & 2u) != 0u && !pair_breaks(F, from_, m, since))) continue;
            uint at = atomic_add(F.plan[0].stuck, 1u);
            if (at < STUCK_MOST) F.stuck[at] = slot;
            else lose(F, LIST_STUCK);
            continue;
        }
        float3 q = m.shares;
        float mine = (m.solid != 0u ? 1.0f : 0.0f) - q.x - q.y - q.z, weight = abs(need) * NEED_UNITS;
        if (s.light > 0.0f && mine != 0.0f) atomic_add(F.need_sums[half_ + m.i], uint(abs(mine) * weight) + 1u);
        if (a.light > 0.0f && q.x != 0.0f) atomic_add(F.need_sums[half_ + m.a], uint(abs(q.x) * weight) + 1u);
        if (b.light > 0.0f && q.y != 0.0f) atomic_add(F.need_sums[half_ + m.b], uint(abs(q.y) * weight) + 1u);
        if (c.light > 0.0f && q.z != 0.0f) atomic_add(F.need_sums[half_ + m.c], uint(abs(q.z) * weight) + 1u);
    }
    if ((last ? too_fast : all_) != 0u && F.plan[0].stops < push.d) atomic_most(F.plan[0].stops, push.d);
    if (push.c == 4u && all_ != 0u && F.plan[0].each[0] == 0u) atomic_most(F.plan[0].each[0], F.plan[0].steps[0]);
    if (round_ == 0u && too_fast != 0u) atomic_add(F.held[HELD_STOPPED], too_fast);
}

// How much faster a point gets for each newton second that a pair gives it, times its share in the pair, when it gives the pair the part of its weight that is for it.
float need_light(FRAME, uint from_, uint half_, uint i, float share) { return abs(share) * F.states[from_ + i].light * (float(F.need_sums[half_ + i]) / NEED_UNITS); }

KERNEL_LINE(sheet_share) {
    uint i = listed_point(F, px.x), round_ = (push.a >> 1) & 63u;
    if (i == NO_POINT || F.plan[0].stops < push.d) return;
    uint own = F.meet_counts[i] & 255u, from_ = sheet_side(F, push.a & 1u), half_ = (round_ & 1u) * F.cloth_points;
    for (uint slot = i * PAIRS_MOST; slot < i * PAIRS_MOST + own; slot++) {
        float need = F.needs[slot];
        if (need == 0.0f) continue;
        SheetMeet m = F.meets[slot];
        float3 q = m.shares;
        float light = need_light(F, from_, half_, m.i, (m.solid != 0u ? 1.0f : 0.0f) - q.x - q.y - q.z) + need_light(F, from_, half_, m.a, q.x) + need_light(F, from_, half_, m.b, q.y) + need_light(F, from_, half_, m.c, q.z);
        float push_ = light > 0.0f ? max(need * abs(need) / light, -m.stop) : 0.0f;
        F.needs[slot] = push_;
        F.meets[slot].stop = m.stop + push_;
    }
}

// What all pairs do to the point `i` in this round, in newton seconds.
float3 stop_push(FRAME, uint i, uint meets) {
    float3 sum = float3(0.0f);
    uint own = meets & 255u, all_ = own + (meets >> 16);
    for (uint l = 0u; l < all_; l++) {
        uint slot = l < own ? (i * PAIRS_MOST + l) * 4u + 3u : F.hears[i * HEARS_MOST + l - own], corner = slot & 3u;
        float push_ = F.needs[slot >> 2];
        if (push_ == 0.0f) continue;
        SheetMeet m = F.meets[slot >> 2];
        float3 q = m.shares;
        sum += float3(m.n) * (push_ * (corner == 0u ? q.x : corner == 1u ? q.y : corner == 2u ? q.z : (m.solid != 0u ? 1.0f : 0.0f) - q.x - q.y - q.z));
    }
    return sum;
}

KERNEL_LINE(sheet_stop) {
    uint i = listed_point(F, px.x), round_ = (push.a >> 1) & 63u;
    if (i == NO_POINT || (round_ != 0u && F.plan[0].stops + 1u < push.d)) return;
    uint n = F.cloth_points, half_ = (round_ & 1u) * n, from_ = sheet_side(F, push.a & 1u);
    if (F.need_sums[n - half_ + i] != 0u) F.need_sums[n - half_ + i] = 0u;
    if (F.plan[0].stops < push.d || F.need_sums[half_ + i] == 0u) return;
    if (push.c == 4u) F.need_sums[i] = 0u;
    SheetTurn t = F.at_turn[i];
    SheetState s = F.states[from_ + i], before = F.states[n - from_ + i];
    float3 v = float3(s.v) + stop_push(F, i, t.meets) * s.light, against = v - float3(before.v);
    // The largest number in the shares of its triangles is 32767, so this is the height of the lowest one.
    float far = length(against) * F.dt * 32767.0f * t.slope;
    if (far > STOP_FARTHEST) {
        v = float3(before.v) + against * (STOP_FARTHEST / far);
        atomic_add(F.held[HELD_LEAPS], 1u);
    }
    v = off_solids(F, i, before, t, F.dt * float(push.a >> 8), asfloat(push.b), v);
    F.states[from_ + i].v = packed_float3(v);
    F.states[from_ + i].x = before.x + sheet_units(v.x * F.dt);
    F.states[from_ + i].y = before.y + sheet_units(v.y * F.dt);
    F.states[from_ + i].z = before.z + sheet_units(v.z * F.dt);
}

uint zone_top(FRAME, uint i) {
    while (F.zones[i].top != i + 1u) i = F.zones[i].top - 1u;
    return i;
}

// Joins the points of a pair to one zone, with the solid that it is about. Says whether that changed anything.
bool zone_joins(FRAME, uint from_, uint slot) {
    SheetMeet m = F.meets[slot];
    uint of[4] = { m.i, m.a, m.b, m.c };
    bool news = false;
    for (uint c = 0u; c < 4u; c++) {
        uint i = of[c];
        if (c > 0u && i == m.i) continue;
        if (F.zones[i].top == 0u) {
            if (F.plan[0].zoned == ZONED_MOST) {
                lose(F, LIST_STUCK);
                return news;
            }
            SheetZone alone = { i + 1u, 0u, 0u, F.states[from_ + i].light == 0.0f ? HELD_POINT | (i + 1u) : 0u };
            F.zones[i] = alone;
            F.stuck[STUCK_MOST + F.plan[0].zoned] = i;
            F.plan[0].zoned += 1u;
            news = true;
        }
        uint one = zone_top(F, m.i), other = zone_top(F, i);
        if (one == other) continue;
        uint first = min(one, other), second = max(one, other);
        F.zones[second].top = first + 1u;
        // What a point holds that does not give way counts for more than a solid.
        if (F.zones[first].held < F.zones[second].held) F.zones[first].held = F.zones[second].held;
        news = true;
    }
    uint top = zone_top(F, m.i);
    if (m.solid != 0u && F.zones[top].held == 0u) {
        F.zones[top].held = slot + 1u;
        news = true;
    }
    return news;
}

// Gives each zone the one movement that keeps its momentum and how it turns, as if it were stiff for this one step. What does not give way takes the whole zone along, and what solids push back goes
// to all of it.
void move_zones(FRAME, uint from_, float since, float share) {
    uint n = F.cloth_points, found = F.plan[0].zoned;
    for (uint k = 0u; k < found; k++) F.zones[F.stuck[STUCK_MOST + k]].first = 0u;
    for (uint k = 0u; k < found; k++) {
        uint i = F.stuck[STUCK_MOST + k], top = zone_top(F, i);
        F.zones[i].next = F.zones[top].first;
        F.zones[top].first = i + 1u;
    }
    for (uint k = 0u; k < found; k++) {
        uint top = F.stuck[STUCK_MOST + k], held = F.zones[top].held;
        if (F.zones[top].top != top + 1u) continue;
        // Places and speeds as seen from the point that the zone goes by.
        SheetState origin = F.states[n - from_ + top];
        float3 v0 = F.states[from_ + top].v, middle = float3(0.0f), goes = float3(0.0f), turns = float3(0.0f), spin = float3(0.0f), square = float3(0.0f), mixed = float3(0.0f);
        float heavy = 0.0f;
        if (held != 0u) goes = (held & HELD_POINT) != 0u ? float3(F.states[from_ + (held & ~HELD_POINT) - 1u].v) - v0 : float3(F.meets[held - 1u].v) - v0;
        else {
            for (uint i = F.zones[top].first; i != 0u; i = F.zones[i - 1u].next) {
                SheetState s = F.states[from_ + i - 1u];
                float m = 1.0f / s.light;
                float3 r = way_to(origin, F.states[n - from_ + i - 1u]), v = float3(s.v) - v0;
                heavy += m;
                middle += r * m;
                goes += v * m;
                turns += cross(r, v) * m;
                square += r * r * m;
                mixed += float3(r.y * r.z, r.z * r.x, r.x * r.y) * m;
            }
            middle /= heavy;
            goes /= heavy;
            turns -= cross(middle, goes) * heavy;
            square -= middle * middle * heavy;
            mixed -= float3(middle.y * middle.z, middle.z * middle.x, middle.x * middle.y) * heavy;
            // How hard the zone is to turn about each axis. Points in a line do not say how they turn about it, so a little is added.
            float3 hard = float3(square.y + square.z, square.z + square.x, square.x + square.y) + float3((square.x + square.y + square.z) * 1e-3f + 1e-20f);
            float3 a = float3(hard.x, -mixed.z, -mixed.y), b = float3(-mixed.z, hard.y, -mixed.x), c = float3(-mixed.y, -mixed.x, hard.z);
            spin = (cross(b, c) * turns.x + cross(c, a) * turns.y + cross(a, b) * turns.z) / dot(a, cross(b, c));
            for (uint i = F.zones[top].first; i != 0u; i = F.zones[i - 1u].next) {
                SheetTurn t = F.at_turn[i - 1u];
                if (t.shapes == 0u && ((t.meets >> 8) & 255u) == 0u) continue;
                SheetState before = F.states[n - from_ + i - 1u];
                float3 v = v0 + goes + cross(spin, way_to(origin, before) - middle);
                t.light = 1.0f / heavy;
                goes += off_solids(F, i - 1u, before, t, since, share, v) - v;
            }
        }
        for (uint i = F.zones[top].first; i != 0u; i = F.zones[i - 1u].next) {
            if (F.states[from_ + i - 1u].light == 0.0f) continue;
            SheetState before = F.states[n - from_ + i - 1u];
            float3 v = v0 + goes + cross(spin, way_to(origin, before) - middle);
            v = off_solids(F, i - 1u, before, F.at_turn[i - 1u], since, share, v);
            F.states[from_ + i - 1u].v = packed_float3(v);
            F.states[from_ + i - 1u].x = before.x + sheet_units(v.x * F.dt);
            F.states[from_ + i - 1u].y = before.y + sheet_units(v.y * F.dt);
            F.states[from_ + i - 1u].z = before.z + sheet_units(v.z * F.dt);
        }
    }
}

// Joins all points of the pairs that are still too fast and hang together, and moves each such zone as one, so that nothing in it comes nearer to anything else in it. What was joined once stays so
// for the rest of the step, or a zone that grows would push another one apart. In the last try only pairs without room are left, and it goes on until there is none: each time zones get larger, and
// one that has all of them would move as a whole. They are rare and small, so one thread does it, in an order that does not depend on chance. `push` is as in `sheet_check`.
KERNEL_LINE(sheet_zone) {
    if (px.x > 0u) return;
    bool ends = (push.c & 2u) != 0u;
    uint count = F.plan[0].stops < push.d ? 0u : min(F.plan[0].stuck, STUCK_MOST), from_ = sheet_side(F, push.a & 1u), left = 0u, tries = 0u, work = F.held[HELD_WORK];
    float since = F.dt * float(push.a >> 8), share = asfloat(push.b);
    if (F.plan[0].stuck != 0u) F.plan[0].stuck = 0u;
    if (work >= ZONE_WORK) {
        if (ends) left = count;
        count = 0u;
    }
    for (uint k = 1u; k < count; k++) {
        uint one = F.stuck[k], at = k;
        for (; at > 0u && F.stuck[at - 1u] > one; at--) F.stuck[at] = F.stuck[at - 1u];
        F.stuck[at] = one;
    }
    work += count * (count / 16u + 1u);
    for (uint k = 0u; k < count; k++) zone_joins(F, from_, F.stuck[k]);
    if (count != 0u) {
        move_zones(F, from_, since, share);
        work += 4u * F.plan[0].zoned;
    }

    bool goes_on = ends && count != 0u;
    while (goes_on) {
        goes_on = false;
        left = 0u;
        tries++;
        uint broke = 0u;
        for (uint k = 0u, had = F.plan[0].zoned; k < had && work < ZONE_WORK; k++) {
            uint i = F.stuck[STUCK_MOST + k];
            if (F.rests[F.bundle_of[i]].listed == 0u || (F.meet_counts[i] & MEETS_NONE) != 0u) continue;
            uint meets = F.at_turn[i].meets, own = meets & 255u, all_ = own + (meets >> 16);
            work += all_ + 1u;
            for (uint l = 0u; l < all_; l++) {
                uint slot = l < own ? i * PAIRS_MOST + l : F.hears[i * HEARS_MOST + l - own] >> 2;
                if (!pair_breaks(F, from_, F.meets[slot], since + F.dt)) continue;
                broke++;
                if (zone_joins(F, from_, slot)) goes_on = true;
                else if (l < own) left++;
            }
        }
        if (goes_on) {
            move_zones(F, from_, since, share);
            work += 4u * F.plan[0].zoned;
        }
        if (tries == ZONE_MOST || work >= ZONE_WORK) {
            left = max(max(left, broke), 1u);
            break;
        }
    }
    if (work != F.held[HELD_WORK]) atomic_add(F.held[HELD_WORK], work - F.held[HELD_WORK]);
    if (left != 0u) atomic_add(F.held[HELD_STUCK], left);
    if (!ends || F.plan[0].zoned == 0u) return;
    uint many = 0u, largest = 0u;
    for (uint k = 0u; k < F.plan[0].zoned; k++) {
        uint top = F.stuck[STUCK_MOST + k], size = 0u;
        if (F.zones[top].top != top + 1u) continue;
        for (uint i = F.zones[top].first; i != 0u; i = F.zones[i - 1u].next) size++;
        many++;
        largest = max(largest, size);
    }
    for (uint k = 0u; k < F.plan[0].zoned; k++) F.zones[F.stuck[STUCK_MOST + k]].top = 0u;
    F.plan[0].zoned = 0u;
    atomic_add(F.held[HELD_ZONES], many);
    atomic_most(F.held[HELD_LARGEST], largest);
    atomic_most(F.held[HELD_TRIES], tries);
}

// Predict from inertia, then relax the lengths of the pattern edges together, one Jacobi
// iteration per dispatch. The last good frame remains available for measuring the new speed.
KERNEL_LINE(sheet_wear) {
    uint i = px.x, from_ = sheet_side(F, push.a), to = F.cloth_points - from_;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    if ((sheet.state & (SHEET_WORN | SHEET_AWAY)) != SHEET_WORN) return;
    SheetState skin = F.states[3u * F.cloth_points + i], before = F.states[2u * F.cloth_points + i], s = F.states[from_ + i];
    float dt = F.seconds;
    float3 shift = float3(0.0f);
    bool moving = push.c > 8u;
    bool project = push.b + (moving ? 6u : 3u) < push.c;
    bool fit = project;
    float3 support = float3(0.0f);
    float depth = 0.0f, influence = 0.0f, limit = 0.0f;
    float rise = 0.0f, shortest = 1e9f;
    if (push.b == 0u) {
        F.leans[2u * i].solid = F.leans[2u * i + 1u].solid = 0u;
        // Carry the fabric through the whole step. Only damp and extrapolate
        // motion relative to the wearer, so a steady walk cannot inflate a panel.
        const float step = WEAR_STEP;
        float carry = (moving ? 0.70f : 0.60f) * min(dt, step);
        float3 body = before.v;
        float3 fly = body * dt + (float3(s.v) - body) * carry + (F.gravity + float3(F.airs[i]) * p.air) * (step * step);
        float3 follows = way_to(s, skin);
        shift = mix(follows, fly, skin.light * WEAR_RETAIN);
        if ((p.ties >> 24) != 0u) {
            float shared = 0.0f;
            float3 pull = tie_force(F, step, from_, p.ties, shared) * (p.light * step * step);
            shift += pull * min(1.0f, CLASP_FASTEST * step / max(length(pull), 1e-8f));
        }
    } else {
        float count = 0.0f;
        float tension = 0.0f;
        bool soften = push.b + 1u == push.c && !open_ring(F, i);
        bool loose = push.b + 3u >= push.c && skin.shared > 0.018f;
        float3 bend = float3(0.0f), facing = float3(0.0f);
        float weights = 0.0f, span = 0.0f;
        for (uint part = 0u; part <= (p.more >> 24); part++) {
            uint stiff = part == 0u ? i : F.cloth_points + (p.more & 0xffffffu) + part - 1u;
            RingStiff a = ring_stiff(F, ring_of(F, i, p.more, part), stiff);
            for (uint k = 0u; k < 8u; k++) {
                // At a hem the last neighbour has no following triangle.
                // Its rest length comes from the other side of the last face.
                bool joined = (a.r.to[k] & RING_JOINED) != 0u;
                uint j = a.r.to[k] & RING_POINT;
                if ((a.r.to[k] & (RING_JOINED | RING_END)) == 0u) continue;
                uint face = joined ? k : (k + 7u) & 7u;
                float2 kb = stiff_halves(a.q[face].b) * p.slope, kc = stiff_halves(a.q[face].c) * p.slope;
                float area = 1.0f / max(abs(kb.x * kc.y - kb.y * kc.x), 1e-9f);
                float rest = length(joined ? kc : kb) * area;
                float3 way = way_to(s, F.states[from_ + j]);
                // Cotangent weights cancel on a flat panel, even on an uneven mesh.
                // Ease sharp kinks once per frame, leaving open edges free.
                if (joined && (soften || loose)) {
                    float3 next = way_to(s, F.states[from_ + (a.r.to[(k + 1u) & 7u] & RING_POINT)]);
                    facing += cross(way, next);
                    float wb = dot(kb, kb + kc) * area, wc = dot(kc, kb + kc) * area;
                    bend += way * wb + next * wc;
                    weights += abs(wb) + abs(wc);
                }
                float d = max(length(way), 1e-7f);
                // Wrinkles take up slack on the inside of a joint. Forcing
                // the full length back into that crease pushes hems through it.
                float strain = max(0.0f, (d - rest) / d);
                // Neighbouring points can be bound to different limbs. Give
                // the seam priority over the fit while the limbs pull apart.
                tension = max(tension, strain);
                if (moving && d > 1.5f * rest) fit = false;
                // After the seams have settled, check the other side of a bend.
                // Use the deepest nearby contact once, fading out the plane
                // beyond its patch so a distant limb cannot lift the panel.
                if (push.b + 3u >= push.c) {
                    SheetState patch = F.states[3u * F.cloth_points + j];
                    if (loose) span = max(span, length(way_to(skin, patch)) - rest);
                    float3 normal = patch.v, off = way_to(s, patch) - normal * patch.shared;
                    // At an inseam the two panels face opposite limbs. Leave
                    // room for the thickness of the drawn seam on either side.
                    float facing_skin = dot(normal, float3(skin.v));
                    float gap = facing_skin < 0.0f ? 0.005f : 0.0005f;
                    // A straight edge cuts into a curved patch between its
                    // ends. Estimate the height of the arc from the change
                    // in normal over the chord, up to its unstretched length.
                    if ((sheet.state & SHEET_FITTED) != 0u) {
                        shortest = min(shortest, rest);
                        if (facing_skin > 0.0f) rise = max(rise, (1.0f - strain) * 0.125f * dot(way, normal - float3(skin.v)));
                    }
                    float into = dot(off, normal) + min(patch.shared, gap);
                    // A plane on the other side of a fitted crease may cross
                    // the garment even at rest. Resist only new penetration.
                    if ((sheet.state & SHEET_FITTED) != 0u) into = min(into, dot(way_to(s, skin), normal));
                    float weight = 1.0f - smoothstep(1.4f * rest, 2.0f * rest, length(off));
                    if (into * weight > depth * influence) {
                        support = normal;
                        depth = into;
                        influence = weight;
                        // A passing fold must not pull a seam apart in a turn.
                        limit = rest * 0.2f;
                    }
                }
                float weight = strain + 0.01f;
                shift += way * (strain * weight);
                count += weight;
            }
        }
        shift *= 0.7f / max(count, 1e-6f);
        // Reuse the last relaxation step to spread tension across the panel.
        // The first two dispatches have no previous edge correction yet.
        if (moving && push.b > 1u) shift += way_to(F.states[to + i], s) * 0.45f;
        if (soften) shift += bend * (0.36f / max(weights, 1e-6f));
        // In a long stride, neighbouring anchors can separate across a bent
        // joint. Guide the stretched seam around the bend along its own normal.
        if (loose && span > 0.070f) {
            float3 panel = facing / max(length(facing), 1e-10f);
            float room = smoothstep(0.018f, 0.036f, skin.shared) * smoothstep(0.070f, 0.115f, span);
            float out_ = dot(panel, way_to(skin, s) + shift);
            shift += panel * (room * clamp(0.05f - out_, 0.0f, 0.004f));
        }
        // Ease off the attraction to the fit and the other side of a
        // crease as a seam approaches the same limit as in sheet_move.
        float slack = 1.0f - smoothstep(0.0f, 1.0f - 1.0f / EDGE_MOST, tension);
        influence *= slack;
        if (fit) shift += way_to(s, skin) * (slack * mix(0.10f, 0.005f, skin.light));
    }
    float3 home = way_to(before, skin), away = way_to(skin, s) + shift, n = skin.v;
    away += support * (0.8f * influence * clamp(depth - dot(shift, support), 0.0f, limit));
    // A long chord can share a corner with a much shorter seam. Limit
    // the correction by that seam and keep the original fit as its ceiling.
    if (fit || rise > 0.0f) {
        float into = min(skin.shared, FIT_CLEARANCE + rise) - skin.shared - dot(away, n);
        away += n * clamp(into, 0.0f, fit ? 1e9f : min(rise, 0.2f * shortest));
    }
    if (project) {
        // A snag can use the slack in a panel. It cannot pull a taut seam
        // farther from the wearer when a limb passes through an obstacle.
        float room = fit_room(skin);
        if (!fit) room = max(room, length(away));
        if (F.near_shapes[i] != 0u || (F.meet_counts[i] & 0xff00u) != 0u) {
            SheetTurn t = F.at_turn[i];
            t.meets = F.meet_counts[i];
            t.shapes = F.near_shapes[i];
            t.light = p.light;
            away = off_solids(F, i, before, t, 0.0f, 1.0f, (home + away) / dt) * dt - home;
        }
        away *= min(1.0f, room / max(length(away), 1e-8f));
    }
    // A bent joint can put two fitted panels through one another.
    // Compress the air over each patch of skin, keeping the actual
    // fabric thickness along the direction between the opposing planes.
    if ((sheet.state & SHEET_FITTED) != 0u && push.b + 3u >= push.c) {
        uint own = F.meet_counts[i] & 255u, all_ = own + min(F.hear_counts[i] & HEAR_COUNT, HEARS_MOST);
        float into = 0.0f;
        for (uint k = 0u; k < all_; k++) {
            uint at = k < own ? i * PAIRS_MOST + k : F.hears[i * HEARS_MOST + k - own] >> 2;
            SheetMeet m = F.meets[at];
            if ((m.what & PAIR_ROUND) == 0u) continue;
            uint other = k < own ? m.a : m.i;
            SheetState there = F.states[3u * F.cloth_points + other];
            float3 n2 = there.v;
            float facing = -dot(n, n2);
            if (facing <= 0.0f) continue;
            float3 out_ = normalize(n - n2);
            float space = dot(out_, way_to(skin, there)) + dot(n, out_) * (skin.shared + there.shared);
            if (space <= 0.0f) continue;
            float gap = dot(out_, way_to(s, F.states[from_ + other]));
            into = max(into, facing * (max(F.least_gap, p.thick) - gap));
        }
        away -= n * min(0.5f * into, max(skin.shared + dot(away, n) - FIT_CLEARANCE, 0.0f));
    }
    shift = home + away;
    if (push.b + 1u == push.c) {
        F.hear_counts[i] = 0u;
        float3 v = shift / dt;
        s.v = packed_float3(v * min(1.0f, 12.0f / max(length(v), 1e-8f)));
        s.light = p.light;
        s.shared = SHARED_FIRST;
    }
    s.x = before.x + sheet_units(shift.x);
    s.y = before.y + sheet_units(shift.y);
    s.z = before.z + sheet_units(shift.z);
    F.states[to + i] = s;
}

// Positions use fixed point. Check the floating velocity and both sides from every pattern
// triangle before any thread overwrites the previous frame. Very short seams need some slack.
KERNEL_LINE(sheet_validate) {
    uint i = px.x, from_ = sheet_side(F, push.a);
    SheetPoint p = F.points[i];
    if ((F.sheets[p.owner].state & SHEET_AWAY) != 0u) return;
    SheetState s = F.states[from_ + i];
    bool bad = !all(abs(float3(s.v)) < float3(1e4f));
    for (uint part = 0u; part <= (p.more >> 24); part++) {
        uint stiff = part == 0u ? i : F.cloth_points + (p.more & 0xffffffu) + part - 1u;
        RingStiff a = ring_stiff(F, ring_of(F, i, p.more, part), stiff);
        for (uint k = 0u; k < 8u; k++) {
            if ((a.r.to[k] & RING_JOINED) == 0u) continue;
            float2 kb = stiff_halves(a.q[k].b) * p.slope, kc = stiff_halves(a.q[k].c) * p.slope;
            float scale = 1.0f / max(abs(kb.x * kc.y - kb.y * kc.x), 1e-9f);
            float b = length(way_to(s, F.states[from_ + (a.r.to[k] & RING_POINT)]));
            float c = length(way_to(s, F.states[from_ + (a.r.to[(k + 1u) & 7u] & RING_POINT)]));
            if (!(b <= 2.5f * max(0.005f, length(kc) * scale) && c <= 2.5f * max(0.005f, length(kb) * scale))) bad = true;
        }
    }
    if (bad) atomic_most(F.reaches[p.owner].bad, 1u);
}

KERNEL_LINE(sheet_save) {
    uint i = px.x, backup = 2u * F.cloth_points + i;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    if ((sheet.state & SHEET_AWAY) != 0u) return;
    if (F.reaches[p.owner].bad == 0u) {
        F.states[backup] = F.states[sheet_side(F, push.a) + i];
        return;
    }
    // Preserve the last good shape in the wearer's frame. Its edges keep
    // their lengths even if the binding itself caused the rejected stretch.
    SheetState s = F.states[backup];
    float3 moved = float3(0.0f);
    if ((sheet.state & SHEET_WORN) != 0u) {
        SheetSolid body = F.solids[sheet.state >> 8];
        float3 off = from_place(sheet, s, float3(body.before.at));
        moved = (float3(body.now.at) - float3(body.before.at)) + (turned_by(body.now, turned_back(body.before, off)) - off);
        s.x += sheet_units(moved.x);
        s.y += sheet_units(moved.y);
        s.z += sheet_units(moved.z);
    }
    s.v = packed_float3(moved / F.seconds);
    s.shared = SHARED_FIRST;
    s.light = p.light;
    if (F.holds[i].grip <= GRIPS_MOST) F.holds[i].grip = 0u;
    reset_point(F, i, s);
}

// The normal of each point: the mean of those of its triangles, by the angles that they have there, as in `pkg/cloth/wrap.blood`.
KERNEL_LINE(sheet_face) {
    uint i = push.a + px.x, from_ = sheet_side(F, push.b);
    SheetPoint p = F.points[i];
    SheetState s = F.states[from_ + i];
    float3 face = float3(0.0f);
    for (uint part = 0u; part <= p.more >> 24; part++) {
        SheetRing r = F.rings[ring_of(F, i, p.more, part)];
        float3 at[8];
        UNROLL for (uint k = 0u; k < 8u; k++) at[k] = way_to(s, F.states[from_ + (r.to[k] & RING_POINT)]);
        UNROLL for (uint k = 0u; k < 8u; k++) if ((r.to[k] & RING_JOINED) != 0u) {
            float3 next = at[(k + 1u) & 7u], one = cross(at[k], next);
            float size = length(one);
            face += one * (atan2(size, dot(at[k], next)) / max(size, 1e-20f));
        }
    }
    F.normals[i] = packed_float3(face / max(length(face), 1e-20f));
}

float2 wrap_halves(uint v) { return clamp(float2(float(int(v << 16) >> 16), float(int(v) >> 16)) / 32767.0f, float2(-1.0f), float2(1.0f)); }

// Covered points draw just above the skin, while the visible surface has room
// for the difference between the body used for contact and the drawn one.
float3 layer_offset(FRAME, uint from_, uint i, bool released) {
    SheetState skin = F.states[3u * F.cloth_points + i];
    float3 n = skin.v;
    float3 offset = way_to(skin, F.states[from_ + i]);
    float height = skin.shared + dot(offset, n);
    if (released) n *= contact_share(skin, offset);
    // Keep the order at a three-layer overlap, including where the top one ends.
    float2 layers = F.coverage[i];
    float base = 0.005f + layers.y * LAYER_GAP;
    // Extra clearance between tight folds would push a loose inseam into the other leg.
    float extra = 0.005f * (1.0f - smoothstep(0.015f, 0.03f, height));
    return n * mix(max(extra, base + 0.005f - height), base - height, layers.x);
}

// Puts the drawn vertices where the cloth is now. `push.a` is the first of them in `wraps`, `push.b` in `positions` and `push.c` in `positions_before`, and `push.d` is
// the side of the states. The surface goes through the points along the planes that their normals stand on: Vlachos et al. 2001, "Curved PN Triangles", as in
// `pkg/cloth/wrap.blood`.
KERNEL_LINE(sheet_drape) {
    Wrap w = F.wraps[push.a + px.x];
    uint from_ = sheet_side(F, push.d);
    SheetState a = F.states[from_ + w.a];
    float3 b = way_to(a, F.states[from_ + w.b]), c = way_to(a, F.states[from_ + w.c]);
    float2 share = wrap_halves(w.shares), weft_shares = wrap_halves(w.weft), beside = wrap_halves(w.beside) * WRAP_BESIDE;
    float3 k = float3(1.0f - share.x - share.y, share.x, share.y), flat_ = b * k.y + c * k.z;
    float3 na = F.normals[w.a], nb = F.normals[w.b], nc = F.normals[w.c], n = normalize(na * k.x + nb * k.y + nc * k.z);
    float3 far_ = k * k * float3(dot(flat_, na), dot(flat_ - b, nb), dot(flat_ - c, nc)) + 0.5f * k.x * k.y * k.z * float3(dot(b + c, na), dot(c - 2.0f * b, nb), dot(b - 2.0f * c, nc));
    float3 at = flat_ - na * far_.x - nb * far_.y - nc * far_.z;
    // Leave a quarter of the contact gap for edges spanning curved skin. See Sheet.surface_at.
    SheetInfo sheet = F.sheets[F.points[w.a].owner];
    float high = dot(at - flat_, n);
    if (sheet.wearer != 0u && high < 0.0f) at += n * (high / sqrt(1.0f + sq(high / (0.75f * F.least_gap))) - high);
    at += n * w.out_;
    if ((sheet.state & (SHEET_WORN | SHEET_SLIDING)) != 0u) {
        bool released = (sheet.state & SHEET_SLIDING) != 0u;
        float3 lift = layer_offset(F, from_, w.a, released) * k.x + layer_offset(F, from_, w.b, released) * k.y + layer_offset(F, from_, w.c, released) * k.z;
        at += (sheet.state & SHEET_FITTED) != 0u ? n * dot(n, lift) : lift;
    }
    float3 weft = b * weft_shares.x + c * weft_shares.y;
    weft = normalize(weft - n * dot(weft, n));
    float3 warp = cross(n, weft);
    at += weft * beside.x + warp * beside.y;
    float3 normal = unpack_direction(w.normal), tangent = unpack_direction(w.tangent & 0xfffeffffu);
    uint to = push.b + px.x;
    F.positions_before[push.c + px.x] = F.positions[to];
    F.positions[to] = packed_float3(from_place(sheet, a, -at));
    F.vertices[to].normal = pack_direction(weft * normal.x + warp * normal.y + n * normal.z);
    F.vertices[to].tangent = (pack_direction(weft * tangent.x + warp * tangent.y + n * tangent.z) & 0xfffeffffu) | (w.tangent & 0x10000u);
}

// How far each sheet reaches and how fast it is, and how many points each grip holds.
KERNEL_LINE(sheet_reach) {
    uint i = px.x, owner = F.points[i].owner;
    SheetInfo sheet = F.sheets[owner];
    SheetState s = F.states[sheet_side(F, push.a) + i];
    float3 at = sheet_way(sheet.anchor.x, sheet.anchor.y, sheet.anchor.z, s.x, s.y, s.z) * 1000.0f;
    uint3 high = uint3(at + REACH_MIDDLE + 1.0f), low = uint3(REACH_MIDDLE + 1.0f - at);
    // Points that lie on something may jitter from one small step to the next without going anywhere.
    SheetBase b = F.bases[i];
    uint fast = s.shared < 0.0f ? 0u : uint(min(length(sheet_way(b.x, b.y, b.z, s.x, s.y, s.z)) / ((1.0f - F.plan[0].gone) * F.seconds) * 1000.0f, 1e6f));
    // Asking first is quicker than having all points wait for each other.
    SheetReach now = F.reaches[owner];
    if (now.high_x < high.x) atomic_most(F.reaches[owner].high_x, high.x);
    if (now.high_y < high.y) atomic_most(F.reaches[owner].high_y, high.y);
    if (now.high_z < high.z) atomic_most(F.reaches[owner].high_z, high.z);
    if (now.low_x < low.x) atomic_most(F.reaches[owner].low_x, low.x);
    if (now.low_y < low.y) atomic_most(F.reaches[owner].low_y, low.y);
    if (now.low_z < low.z) atomic_most(F.reaches[owner].low_z, low.z);
    if (now.fast < fast) atomic_most(F.reaches[owner].fast, fast);
    uint grip = F.holds[i].grip;
    if (grip != 0u && grip <= GRIPS_MOST) atomic_add(F.held[grip - 1u], 1u);
    uint pairs = F.pair_counts[F.plan[0].known * F.cloth_points + i], finds = F.find_counts[i];
    if (pairs != 0u) atomic_add(F.held[HELD_PAIRS], pairs);
    if (F.held[HELD_MOST_PAIRS] < pairs) atomic_most(F.held[HELD_MOST_PAIRS], pairs);
    if (F.held[HELD_MOST_FINDS] < finds) atomic_most(F.held[HELD_MOST_FINDS], finds);
    if (F.crossed[i] != 0u) atomic_add(F.held[HELD_CROSSED], 1u);
    for (uint k = 0u; k < 2u && (sheet.state & SHEET_AWAY) == 0u; k++) {
        SheetLean l = F.leans[2u * i + k];
        if (l.solid != 0u) add_to_solid(F, l.solid - 1u, l.push, from_place(sheet, s, float3(F.solids[l.solid - 1u].now.at)));
    }
}

// Hands the processor what was added up, and begins anew.
KERNEL_LINE(sheet_tell) {
    F.told[px.x] = F.sum_words[px.x];
    F.sum_words[px.x] = 0u;
}

// Hands the processor where points are in the world.
KERNEL_LINE(sheet_show) {
    uint i = push.a + px.x;
    F.shown[i] = packed_float3(from_place(F.sheets[F.points[i].owner], F.states[sheet_side(F, push.b) + i], float3(0.0f)));
}

// Takes over a sheet moved by its jump. The points start at push.a here and
// push.c there. If push.b is set, push.d shifts the skin indices to this layout.
KERNEL_LINE(sheet_receive) {
    uint i = push.a + px.x;
    SheetInfo sheet = F.sheets[F.points[i].owner];
    uint other = F.others_order[px.x];
    SheetState s = F.others[push.c + other];
    if (push.b != 0u) {
        SheetCling binding = F.other_clings[other];
        binding.a += push.d;
        binding.b += push.d;
        binding.c += push.d;
        if (binding.hips > 0.0f) binding.d += push.d;
        F.clings[i] = binding;
    }
    float3 at = turned_by(sheet.jump, sheet_way(sheet.was.x, sheet.was.y, sheet.was.z, s.x, s.y, s.z)) + float3(sheet.jump.at);
    s.x = sheet.anchor.x + sheet_units(at.x);
    s.y = sheet.anchor.y + sheet_units(at.y);
    s.z = sheet.anchor.z + sheet_units(at.z);
    s.v = packed_float3(turned_by(sheet.jump, s.v) + float3(sheet.goes));
    s.shared = SHARED_FIRST;
    reset_point(F, i, s);
}
