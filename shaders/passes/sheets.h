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
SheetNear meet_pair(uint what, float3 a, float3 b, float3 c) {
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
    s.shared = 0.0f;
    F.states[i] = s;
    F.states[F.cloth_points + i] = s;
    F.olds[i] = s.v;
    for (uint k = 0u; k < 8u; k++) F.eased[i * 8u + k] = packed_float3(float3(0.0f));
    F.pair_counts[i] = 0u;
    F.pair_counts[F.cloth_points + i] = 0u;
    SheetPush none = { 0u, 0u, 0u, 0u };
    F.pushes[i] = none;
    F.crossed[i] = CROSSED_LONG;
    F.cross_marks[i] = 1u;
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
    F.states[sheet_side(F, push.b) + i] = s;
    F.olds[i] = s.v;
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

// Finds the place of each point on the solid `push.c` from which it follows it. `push.a` is the first point of the sheet, and `push.b` the side of the states.
KERNEL_LINE(sheet_cling) {
    uint i = push.a + px.x;
    SheetSolid b = F.solids[push.c];
    float3 me = from_place(F.sheets[F.points[i].owner], F.states[sheet_side(F, push.b) + i], float3(0.0f));
    float least = 1e9f;
    uint near_ = 0u;
    for (uint k = 0u; k < b.points; k++) {
        float3 off = float3(F.solid_points[b.first_point + k].before) - me;
        float far_ = dot(off, off);
        if (far_ >= least) continue;
        least = far_;
        near_ = b.first_point + k;
    }
    SheetCling c = { near_ + F.cloth_points, near_ + F.cloth_points, near_ + F.cloth_points, 0.0f, 0.0f, 0.0f };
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
        // Straight down onto the plane of the triangle, wherever that is.
        float3 e = u - at, f = v - at, face = cross(e, f);
        float size = max(dot(face, face), 1e-20f);
        c.b = to_b;
        c.c = to_c;
        c.second = dot(cross(-at, f), face) / size;
        c.third = dot(cross(e, -at), face) / size;
        c.high = -dot(at, face) / sqrt(size);
    }
    F.clings[i] = c;
}

float3 cling_at(float3 a, float3 b, float3 c, SheetCling k) { return a + (b - a) * k.second + (c - a) * k.third + normalize(cross(b - a, c - a) + float3(1e-20f)) * k.high; }

// Points that follow a solid get the speed that takes them along with it in this frame.
KERNEL_LINE(sheet_follow) {
    uint i = push.a + px.x;
    SheetCling k = F.clings[i];
    SolidPoint a = F.solid_points[k.a - F.cloth_points], b = F.solid_points[k.b - F.cloth_points], c = F.solid_points[k.c - F.cloth_points];
    float3 before = cling_at(a.before, b.before, c.before, k), now = cling_at(a.now, b.now, c.now, k);
    SheetInfo sheet = F.sheets[F.points[i].owner];
    SheetState s = F.states[sheet_side(F, push.b) + i];
    float3 at = before - float3(sheet.anchor.at);
    s.x = sheet.anchor.x + sheet_units(at.x);
    s.y = sheet.anchor.y + sheet_units(at.y);
    s.z = sheet.anchor.z + sheet_units(at.z);
    s.v = packed_float3((now - before) / F.seconds);
    s.light = 0.0f;
    F.states[sheet_side(F, push.b) + i] = s;
    F.olds[i] = s.v;
}

// Cells are so many to 64 m, so that they wrap around where places do.
// The size of cells for a point whose triangles reach so far, and the cell in which it is.
uint sheet_size(float size) {
    uint k = 0u;
    while (k + 1u < SHEET_SIZES && size * 64.0f > float(1u << k)) k++;
    return k;
}
uint sheet_cell(uint size, uint v) { return v >> (20u + size); }
uint sheet_bucket(FRAME, uint size, uint x, uint y, uint z) { return hash1(x + hash1(y + hash1(z + size * 4096u))) & (F.buckets - 1u); }
uint flow_bucket(uint x, uint y, uint z) { return hash1(x + hash1(y + hash1(z))) & (FLOWS - 1u); }

// Decides which searches come before the turn number `push.b`, which begins when `push.a` of the frame has passed. They come after so many turns, and as soon as something hit cloth
// or slipped so far that things could touch that no search has seen.
KERNEL_LINE(sheet_plan) {
    if (px.x > 0u) return;
    SheetPlan p = F.plan[0];
    if (push.b == 0u) {
        F.held[GRIPS_MOST + 1u] = p.finds;
        F.held[GRIPS_MOST + 2u] = p.looks;
        F.held[GRIPS_MOST + 3u] = p.crowd;
        p.finds = p.looks = p.crowd = 0u;
    }
    p.slid += p.slips;
    p.look = push.b == 0u || push.b >= p.looked + F.look_turns || float(p.strays) > F.stray_most * 1e6f ? 1u : 0u;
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
        for (uint k = 0u; k < SHEET_SIZES; k++) p.widest[k] = 0u;
    }
    p.off = p.strays = p.slips = 0u;
    p.clear[0] = p.look != 0u ? (max(F.buckets, FLOWS) + 63u) / 64u : 0u;
    p.sort[0] = find ? (F.all_points + 63u) / 64u : 0u;
    p.gather[0] = p.look != 0u ? (F.cloth_points + 63u) / 64u : 0u;
    p.each[0] = find ? (F.cloth_points + 63u) / 64u : 0u;
    p.clear[1] = p.clear[2] = p.sort[1] = p.sort[2] = p.gather[1] = p.gather[2] = p.each[1] = p.each[2] = 1u;
    F.plan[0] = p;
}

KERNEL_LINE(sheet_clear) {
    if (px.x < F.buckets) F.heads[px.x] = NO_POINT;
    SheetFlow none = { 0u, 0u, 0u, 0u, 0u, 0u };
    if (px.x < FLOWS) F.flows[px.x] = none;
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

// How far from a point those parts of its triangles reach that are nearer to it than to their other corners, the normal there, and how far they leave the plane across it.
struct RingShape { float size, slab; float3 n; };
RingShape ring_shape(FRAME, uint from_, uint i, SheetState s, uint more) {
    RingShape r;
    r.size = r.slab = 0.0f;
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

uint flow_of(float v) { return uint(clamp(v + FLOW_LEAST, 0.0f, 2.0f * FLOW_LEAST) * 1e4f) + 1u; }

// Writes down where all points are that cloth could touch in this frame and how they go, and before a wide search puts them into the grid.
KERNEL_LINE(sheet_sort) {
    uint i = px.x;
    if (i >= F.all_points) return;
    SheetPoint p = F.points[i];
    SheetState s = sheet_state(F, push.a, i, asfloat(push.b));
    SheetNode n = { s.x, s.y, s.z, NODE_LAST, s.v, 0u };
    bool there = true;
    if (i < F.cloth_points) there = (F.sheets[p.owner].state & SHEET_AWAY) == 0u;
    else {
        float3 at = F.solid_points[i - F.cloth_points].now;
        there = F.solids[p.owner].there != 0u && all(at > F.low) && all(at < F.high);
    }
    if (there) {
        RingShape shape = ring_shape(F, sheet_side(F, push.a), i, s, p.more);
        float size = shape.size;
        n.flat_ = pack_flat(shape.n, shape.slab);
        uint quarters = min(uint(size * 4000.0f) + 1u, 255u);
        size = float(quarters) * 2.5e-4f;
        n.next |= quarters << 24;
        uint fast = uint(min(length(float3(s.v)) * 1000.0f, 1e6f));
        // Asking first is quicker than having all points wait for each other.
        if (i >= F.cloth_points && F.held[GRIPS_MOST] < fast) atomic_most(F.held[GRIPS_MOST], fast);
        if (F.plan[0].look != 0u) {
            uint k = sheet_size(size), wide = uint(size * 1e5f) + 1u;
            if (F.plan[0].widest[k] < wide) atomic_most(F.plan[0].widest[k], wide);
            uint before = atomic_take(F.heads[sheet_bucket(F, k, sheet_cell(k, s.x), sheet_cell(k, s.y), sheet_cell(k, s.z))], i);
            n.next = (before & NODE_LAST) | (n.next & ~NODE_LAST);
            float3 v = s.v;
            uint at = flow_bucket(s.x >> 22, s.y >> 22, s.z >> 22), up_x = flow_of(v.x), up_y = flow_of(v.y), up_z = flow_of(v.z), down_x = flow_of(-v.x), down_y = flow_of(-v.y), down_z = flow_of(-v.z);
            SheetFlow here = F.flows[at];
            if (here.up_x < up_x) atomic_most(F.flows[at].up_x, up_x);
            if (here.up_y < up_y) atomic_most(F.flows[at].up_y, up_y);
            if (here.up_z < up_z) atomic_most(F.flows[at].up_z, up_z);
            if (here.down_x < down_x) atomic_most(F.flows[at].down_x, down_x);
            if (here.down_y < down_y) atomic_most(F.flows[at].down_y, down_y);
            if (here.down_z < down_z) atomic_most(F.flows[at].down_z, down_z);
        }
    }
    F.nodes[i] = n;
    if (i < F.cloth_points) {
        F.crossed[i] = F.cross_marks[i] != 0u ? min(F.crossed[i] + F.plan[0].passed, 100000u) : 0u;
        F.cross_marks[i] = 0u;
        if (F.plan[0].look != 0u) {
            SheetBase b = { s.x, s.y, s.z, s.v };
            F.bases[i] = b;
        }
    }
}

struct SheetFound { SheetPair of[PAIRS_MOST]; float soon[PAIRS_MOST]; uint count; };

// Keeps the pairs that will touch first. `soon` is how near the two are in two turns if nothing hits them.
void keep_pair(INOUT(SheetFound) f, uint what, uint a, uint b, uint c, float soon) {
    uint at = f.count;
    if (at == PAIRS_MOST) {
        at = 0u;
        for (uint k = 1u; k < PAIRS_MOST; k++) if (f.soon[k] > f.soon[at]) at = k;
        if (soon >= f.soon[at]) return;
    } else f.count++;
    f.of[at].what = what;
    f.of[at].a = a;
    f.of[at].b = b;
    f.of[at].c = c;
    f.of[at].push = 0.0f;
    f.of[at].drag = packed_float3(float3(0.0f));
    f.soon[at] = soon;
}

float3 speed_of(FRAME, uint i) { return F.nodes[i].v; }

// How far apart the middles of two pieces of cloth lie when they touch, or the middle of one and the skin of a solid.
float pair_thickness(FRAME, SheetPoint p, SheetPoint q, bool solid) { return max(0.5f * (solid ? p.thick : p.thick + q.thick), F.least_gap); }

float touch_soon(FRAME, float gap, float3 speed, float3 n) { return gap + 2.0f * F.dt * float(F.turn) * dot(speed, n); }
// Whether two things may touch until pairs are found again, as far as their speeds tell. What hits something in that time gets another speed, for which there is `spare`.
bool may_touch(FRAME, float gap, float3 speed, float3 n, float spare) { return gap - 1.3f * F.find_seconds * max(0.0f, -dot(speed, n)) < spare; }

// The neighbours of a point as seen from it. Bits of `joined` tell of triangles, as in RING_JOINED, and those of `edges` of neighbours that are not there twice, as the first
// one of a ring that closes before its last place.
struct RingWays { float3 at[8]; uint to[8]; uint joined, edges; };

RingWays ring_ways(FRAME, SheetNode from_, uint ring) {
    SheetRing r = F.rings[ring];
    RingWays w;
    w.joined = 0u;
    UNROLL for (uint k = 0u; k < 8u; k++) {
        w.to[k] = r.to[k] & RING_POINT;
        w.joined |= (r.to[k] >> 31) << k;
    }
    UNROLL for (uint k = 0u; k < 8u; k++) w.at[k] = way_to_node(from_, F.nodes[w.to[k]]);
    w.edges = (w.joined | (w.joined << 1)) & 255u;
    UNROLL for (uint k = 1u; k < 8u; k++) if (w.to[k] == w.to[0]) w.edges &= ~(1u << k);
    if ((w.joined >> 7) != 0u) w.edges |= 1u;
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

// A pair that was known before: the corners on its other side, and the way from there to here.
struct SheetKnown { uint a, b, c; float3 n; };

bool is_one_of(uint i, uint3 t) { return i == t.x || i == t.y || i == t.z; }

// Whether the surface at the edge to a neighbour draws back on both sides from what lies in the way of `n`, and by how much, or below zero when it does not.
float edge_stands_out(RingWays w, uint k, float3 n) {
    float3 to = w.at[k];
    float sum = 0.0f;
    for (uint side = 0u; side < 2u; side++) {
        uint corner = (side == 0u ? k + 1u : k + 7u) & 7u;
        // Cloth ends here.
        if (((w.joined >> (side == 0u ? k : corner)) & 1u) == 0u) {
            sum += 0.05f;
            continue;
        }
        float3 across = w.at[corner];
        across -= to * (dot(across, to) / dot(to, to));
        float back = -dot(across, n) / max(length(across), 1e-9f);
        if (back < -0.02f) return -1.0f;
        sum += back;
    }
    return sum;
}

// The most that `edge_stands_out` can give for each edge of a ring, whatever is there.
struct RingBent { float at[8]; float most; };
RingBent ring_bent(RingWays w) {
    RingBent b;
    b.most = 0.0f;
    for (uint k = 0u; k < 8u; k++) {
        b.at[k] = 0.0f;
        if (((w.edges >> k) & 1u) == 0u) continue;
        float3 to = w.at[k], sum = float3(0.0f);
        for (uint side = 0u; side < 2u; side++) {
            uint corner = (side == 0u ? k + 1u : k + 7u) & 7u;
            if (((w.joined >> (side == 0u ? k : corner)) & 1u) == 0u) {
                b.at[k] += 0.05f;
                continue;
            }
            float3 across = w.at[corner];
            across -= to * (dot(across, to) / dot(to, to));
            sum += across / max(length(across), 1e-9f);
        }
        b.at[k] += length(sum);
        b.most = max(b.most, b.at[k]);
    }
    return b;
}

// Pieces of one sheet, or sheets of one wearer, lie on each other in an order: from the outside, whether the one here is below the other, or 0 where nobody knows.
// The order holds where both have their outsides `n` and `its_n` on the same side. Front and back of a sleeve that is pressed flat face each other with their insides.
int lies_below(SheetInfo sheet, SheetPoint p, float3 n, SheetInfo theirs, SheetPoint q, float3 its_n) {
    if (dot(n, its_n) < 0.5f) return 0;
    uint mine = sheet.order * 16u + p.rank, other = theirs.order * 16u + q.rank;
    if (mine == other || p.rank == SHEET_MIXED || q.rank == SHEET_MIXED || (p.owner != q.owner && (theirs.wearer == 0u || theirs.wearer != sheet.wearer))) return 0;
    return mine < other ? 1 : -1;
}

bool long_crossed(FRAME, uint i) { return F.crossed[i] >= CROSSED_LONG && F.cross_marks[i] != 0u; }

// Keeps in mind what could come near each point of cloth before this runs again. How far that is goes by how fast things around here go against the point, wherever all of them go together.
KERNEL_LINE(sheet_gather) {
    uint i = px.x;
    if (i >= F.cloth_points) return;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    F.near_counts[i] = 0u;
    if ((sheet.state & SHEET_AWAY) != 0u) return;
    SheetNode me = F.nodes[i];
    float3 v = me.v, my_n = flat_normal(me.flat_), here = sheet_way(sheet.anchor.x, sheet.anchor.y, sheet.anchor.z, me.x, me.y, me.z) + float3(sheet.anchor.at), most = float3(0.0f);
    float size = float(me.next >> 24) * 2.5e-4f, my_slab = flat_slab(me.flat_);
    for (uint cell = 0u; cell < 27u; cell++) {
        SheetFlow f = F.flows[flow_bucket(((me.x >> 22) + cell % 3u - 1u) & 1023u, ((me.y >> 22) + cell / 3u % 3u - 1u) & 1023u, ((me.z >> 22) + cell / 9u - 1u) & 1023u)];
        if (f.up_x == 0u) continue;
        most = max(most, max(float3(float(f.up_x), float(f.up_y), float(f.up_z)) * 1e-4f - FLOW_LEAST - v, float3(float(f.down_x), float(f.down_y), float(f.down_z)) * 1e-4f - FLOW_LEAST + v));
    }
    float spare = F.least_spare + 2.0f * F.dt * float(F.turn) * length(most), near_reach = F.thickest + spare + 2.0f * F.stray_most, comes = 1.3f * (F.look_seconds + F.find_seconds);
    float reach = min(near_reach + comes * length(most), 0.05f);
    F.spares[i] = spare;

    uint found = 0u;
    for (uint k = 0u; k < SHEET_SIZES; k++) {
        float widest = float(F.plan[0].widest[k]) * 1e-5f;
        if (widest == 0.0f) continue;
        uint far_ = sheet_units(max(reach + max(size, widest), sqrt(sq(reach) + sq(size + widest)))), cells = 4096u >> k;
        uint low_x = sheet_cell(k, me.x - far_), low_y = sheet_cell(k, me.y - far_), low_z = sheet_cell(k, me.z - far_);
        uint wide = min(((sheet_cell(k, me.x + far_) - low_x) & (cells - 1u)) + 1u, cells), tall = min(((sheet_cell(k, me.y + far_) - low_y) & (cells - 1u)) + 1u, cells);
        uint deep = min(((sheet_cell(k, me.z + far_) - low_z) & (cells - 1u)) + 1u, cells);
        for (uint cell = 0u; cell < wide * tall * deep; cell++) {
            uint x = (low_x + cell % wide) & (cells - 1u), y = (low_y + cell / wide % tall) & (cells - 1u), z = (low_z + cell / (wide * tall)) & (cells - 1u);
            uint j = F.heads[sheet_bucket(F, k, x, y, z)] & NODE_LAST;
            // A list never has more points than there are, whatever went wrong with it.
            for (uint guard = 0u; j != NODE_LAST && guard < 4096u; guard++) {
                uint other = j;
                SheetNode o = F.nodes[j];
                j = o.next & NODE_LAST;
                float3 to = way_to_node(me, o), against = v - float3(o.v), its_n = flat_normal(o.flat_);
                float its_size = float(o.next >> 24) * 2.5e-4f, its_reach = min(near_reach + comes * length(against), reach), its_slab = flat_slab(o.flat_);
                float far2 = dot(to, to), facing = abs(dot(its_n, my_n)), leant = sqrt(max(0.0f, 1.0f - facing * facing)) + 0.01f;
                if (other == i || far2 > max(sq(its_reach + max(size, its_size)), sq(its_reach) + sq(size + its_size))) continue;
                // Layers that lie flat on each other are far apart across the cloth when others lie between them.
                if (abs(dot(to, its_n)) - its_slab - my_slab - size * leant > its_reach || abs(dot(to, my_n)) - my_slab - its_slab - its_size * leant > its_reach) continue;
                if (sheet_size(its_size) != k || sheet_cell(k, o.x) != x || sheet_cell(k, o.y) != y || sheet_cell(k, o.z) != z) continue;
                SheetPoint q = F.points[other];
                bool solid = other >= F.cloth_points;
                if (sheet.state != 0u && (solid || F.sheets[q.owner].state != 0u)) continue;
                if (!solid && dot(its_n, my_n) > 0.8f && ring_has(F, i, p.more, other)) continue;
                // Units wrap around, so things that are 64 m apart look close.
                if (solid || q.owner != p.owner) {
                    Anchor a = solid ? F.solids[q.owner].anchor : F.sheets[q.owner].anchor;
                    if (!all(abs(here + to - sheet_way(a.x, a.y, a.z, o.x, o.y, o.z) - float3(a.at)) < 1.0f)) continue;
                }
                uint at = found++;
                if (at >= NEARS_MOST) {
                    // The one that is the farthest away goes.
                    float farthest = sqrt(far2) - its_size;
                    at = NO_POINT;
                    for (uint l = 0u; l < NEARS_MOST; l++) {
                        SheetNode n = F.nodes[F.nears[i * NEARS_MOST + l]];
                        float away = length(way_to_node(me, n)) - float(n.next >> 24) * 2.5e-4f;
                        if (away > farthest) {
                            farthest = away;
                            at = l;
                        }
                    }
                    if (at == NO_POINT) continue;
                }
                F.nears[i * NEARS_MOST + at] = other;
            }
        }
    }
    F.near_counts[i] = min(found, NEARS_MOST);
    if (F.plan[0].crowd < found) atomic_most(F.plan[0].crowd, found);
}

// Finds edges that go through cloth, and which way they get out of it: the one on which the line along which the two cut each other gets shorter (Volino and Magnenat-Thalmann
// 2006, "Resolving Surface Collisions through Intersection Contour Minimization"). Cloth that starts well never gets there.
KERNEL_LINE(sheet_cross) {
    uint i = px.x, count = 0u;
    if (i >= F.cloth_points) return;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    F.cross_counts[i] = 0u;
    SheetNode me = F.nodes[i];
    float size = float(me.next >> 24) * 2.5e-4f, my_slab = flat_slab(me.flat_);
    float3 my_n = flat_normal(me.flat_);
    uint picks[NEARS_MOST], picked = 0u, nears = F.near_counts[i];
    for (uint k = 0u; k < nears; k++) {
        uint other = F.nears[i * NEARS_MOST + k];
        if (other >= F.cloth_points) continue;
        SheetNode o = F.nodes[other];
        float3 to = way_to_node(me, o), its_n = flat_normal(o.flat_);
        float its_size = float(o.next >> 24) * 2.5e-4f, its_slab = flat_slab(o.flat_), facing = abs(dot(its_n, my_n)), leant = sqrt(max(0.0f, 1.0f - facing * facing)) + 0.01f;
        if (dot(to, to) > sq(size + its_size)) continue;
        if (abs(dot(to, its_n)) > its_slab + my_slab + size * leant || abs(dot(to, my_n)) > my_slab + its_slab + its_size * leant) continue;
        SheetPoint q = F.points[other];
        if (lies_below(sheet, p, my_n, F.sheets[q.owner], q, its_n) != 0) continue;
        picks[picked++] = other;
    }
    if (picked == 0u) return;
    for (uint part = 0u; part <= p.more >> 24; part++) {
        RingWays mine = ring_ways(F, me, ring_of(F, i, p.more, part));
        for (uint pick = 0u; pick < picked; pick++) {
            uint other = picks[pick];
            SheetNode o = F.nodes[other];
            float3 to = way_to_node(me, o);
            SheetPoint q = F.points[other];
                for (uint its_part = 0u; its_part <= q.more >> 24; its_part++) {
                    RingWays its = ring_ways(F, o, ring_of(F, other, q.more, its_part));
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
                            atomic_most(F.cross_marks[i], 1u);
                            atomic_most(F.cross_marks[end], 1u);
                            atomic_most(F.cross_marks[other], 1u);
                            atomic_most(F.cross_marks[its.to[l]], 1u);
                            atomic_most(F.cross_marks[its.to[n]], 1u);
                            float length_ = length(out_);
                            if (count == CROSSES_MOST || length_ < 1e-3f) continue;
                            bool second = kb > kc;
                            SheetPair found = { PAIR_CROSSED, end, other, second ? its.to[l] : its.to[n], 0.0f, packed_float3(out_ / length_) };
                            found.push = asfloat(uint(along * 65535.0f) | (uint((second ? kb : kc) / (ka + max(kb, kc)) * 65535.0f) << 16));
                            F.crosses[i * CROSSES_MOST + count] = found;
                            count++;
                        }
                    }
                }
        }
    }
    F.cross_counts[i] = count;
}

// Finds what each point of cloth may touch until this runs again, among what the last wide search kept. `push.a` is the side of the states.
// Edges that draw back from each other by less than this together lie flat, and the points around them do what they would do.
#define EDGES_STAND 0.06f
#define PICK_POINTS 0x40000000u
#define PICK_EDGES 0x80000000u

KERNEL_LINE(sheet_find) {
    uint i = px.x, side = push.a, next = F.plan[0].known * F.cloth_points, known = F.cloth_points - next;
    if (i >= F.cloth_points) return;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    F.pair_counts[next + i] = 0u;
    if (sheet.state != 0u) return;
    SheetNode me = F.nodes[i];
    float3 v = speed_of(F, i), here = from_place(sheet, F.states[sheet_side(F, side) + i], float3(0.0f));
    F.airs[i] = packed_float3(sheet.windy > 0.0f && dot(F.wind, F.wind) > 0.0f ? F.wind * (sheet.windy * gust(F, here)) : float3(0.0f));

    float size = float(me.next >> 24) * 2.5e-4f, my_slab = flat_slab(me.flat_);
    float3 my_n = flat_normal(me.flat_);
    SheetFound f;
    f.count = 0u;
    // Of the triangles of solids, the nearest one tells whether the point is inside.
    float outside = 1e9f, inside = 1e9f;
    uint3 deep = uint3(0u, 0u, 0u);

    // Which way it is from what this point has touched already.
    SheetKnown knew[PAIRS_MOST];
    uint knew_count = F.pair_counts[known + i];
    for (uint k = 0u; k < knew_count; k++) {
        SheetPair had = F.pairs[(known + i) * PAIRS_MOST + k];
        if ((had.what & PAIR_KIND) == PAIR_CROSSED) {
            knew[k].a = knew[k].b = knew[k].c = NO_POINT;
            knew[k].n = float3(0.0f);
            continue;
        }
        bool edge = (had.what & PAIR_KIND) == PAIR_EDGES;
        knew[k].a = edge ? had.b : had.a;
        knew[k].b = edge ? had.c : had.b;
        knew[k].c = had.c;
        knew[k].n = meet_pair(had.what, way_to_node(me, F.nodes[had.a]), way_to_node(me, F.nodes[had.b]), way_to_node(me, F.nodes[had.c])).n;
    }

    bool cut = F.cross_marks[i] != 0u;

    // What is near enough now. Asking for that first keeps threads that run together at the same work.
    uint picks[NEARS_MOST], picked = 0u, nears = F.near_counts[i];
    float spare = F.spares[i];
    for (uint k = 0u; k < nears; k++) {
        uint other = F.nears[i * NEARS_MOST + k];
        SheetNode o = F.nodes[other];
        SheetPoint q = F.points[other];
        bool solid = other >= F.cloth_points;
        float3 to = way_to_node(me, o), its_n = flat_normal(o.flat_);
        float thick = pair_thickness(F, p, q, solid), its_size = float(o.next >> 24) * 2.5e-4f, far_ = dot(to, to), reach = thick + spare + 1.3f * F.find_seconds * distance(v, float3(o.v));
        // What is nearest to the two points lies within their sizes, and the way between two edges is square to both of them.
        bool points_near = far_ < sq(reach + max(size, its_size)), edges_near = far_ < sq(reach) + sq(size + its_size);
        // Layers that lie flat on each other are far apart across the cloth when others lie between them.
        float its_slab = flat_slab(o.flat_), over_it = abs(dot(to, its_n)) - its_slab, over_me = abs(dot(to, my_n)) - my_slab, facing_ = abs(dot(its_n, my_n)), leant = sqrt(max(0.0f, 1.0f - facing_ * facing_)) + 0.01f;
        points_near = points_near && (over_it < reach || over_me < reach);
        // The first of two points looks at their edges, if its sheet looks for anything.
        edges_near = edges_near && over_it - my_slab - size * leant < reach && over_me - its_slab - its_size * leant < reach && (solid || other > i || F.sheets[q.owner].state != 0u);
        if (!(points_near || edges_near)) continue;
        // Cloth touches itself right beside a point only where it is folded sharply.
        if (!solid && (dot(its_n, my_n) > 0.5f || min(size, its_size) < 1.3f * thick) && ring_has(F, i, p.more, other)) continue;
        picks[picked++] = other | (points_near ? PICK_POINTS : 0u) | (edges_near ? PICK_EDGES : 0u);
    }

    // The point against the triangles around the others, and corners of solids against the triangles around the point.
    RingWays mine = ring_ways(F, me, i);
    for (uint pick = 0u; pick < picked; pick++) {
        if ((picks[pick] & PICK_POINTS) == 0u) continue;
        uint other = picks[pick] & NODE_LAST;
        SheetNode o = F.nodes[other];
        SheetPoint q = F.points[other];
        bool solid = other >= F.cloth_points;
        float3 to = way_to_node(me, o), its_n = flat_normal(o.flat_);
        float thick = pair_thickness(F, p, q, solid), reach = thick + spare + 1.3f * F.find_seconds * distance(v, float3(o.v));

        float near_ = 1e9f, high = 0.0f;
        float2 at = float2(0.0f, 0.0f);
        uint2 corners = uint2(NO_POINT, NO_POINT);
        float3 off = float3(0.0f), way_out = float3(0.0f), out_ = float3(0.0f);
        for (uint its_part = 0u; its_part <= q.more >> 24; its_part++) {
            RingWays its = ring_ways(F, o, ring_of(F, other, q.more, its_part));
            // This point against the triangles around the other one.
            for (uint k = 0u; k < 8u; k++) {
                if (((its.joined >> k) & 1u) == 0u) continue;
                uint l = (k + 1u) & 7u;
                float3 b = its.at[k], c = its.at[l], n = cross(b, c);
                out_ += n;
                if (its.to[k] == i || its.to[l] == i) continue;
                float2 s = nearest_shares(to, to + b, to + c);
                float3 way = -(to + b * s.x + c * s.y);
                float d = length(way), h = dot(way, n) / max(length(n), 1e-20f);
                // At an edge or a corner several are equally near, and the one that faces the point tells the side.
                if (d < near_ - 1e-7f || (d < near_ + 1e-7f && h > high)) {
                    near_ = d;
                    high = h;
                    at = s;
                    corners = uint2(its.to[k], its.to[l]);
                    off = way;
                    way_out = n / max(length(n), 1e-20f);
                }
            }
        }
        // Where the nearest place of the triangles lies on their rim, another point has it.
        float own = 1.0f - at.x - at.y;
        if (corners.x != NO_POINT && own >= at.x && own >= at.y && (near_ < reach || (solid && high < 0.0f))) {
            float3 speed = v - speed_of(F, other) * own - speed_of(F, corners.x) * at.x - speed_of(F, corners.y) * at.y;
            float soon = touch_soon(F, near_ - thick, speed, off / max(near_, 1e-9f));
            bool may = may_touch(F, near_ - thick, speed, off / max(near_, 1e-9f), spare);
            if (solid) {
                if (high < 0.0f) {
                    if (near_ < inside) {
                        inside = near_;
                        deep = uint3(other, corners.x, corners.y);
                    }
                } else {
                    outside = min(outside, near_);
                    if (may) keep_pair(f, PAIR_POINT, other, corners.x, corners.y, soon);
                }
            } else if (may) {
                bool behind = high < 0.0f, told = false;
                // Pieces that lie on each other in an order know which side is right.
                int below = lies_below(sheet, p, my_n, F.sheets[q.owner], q, its_n);
                if (below != 0) {
                    behind = below > 0;
                    told = true;
                }
                // Otherwise a point is on the right side unless some edge goes through cloth here. Then it stays on the side where it was.
                if (!told && cut && F.cross_marks[other] != 0u && abs(high) > 0.7f * near_) {
                    for (uint h = 0u; h < knew_count; h++) {
                        uint3 t = uint3(knew[h].a, knew[h].b, knew[h].c);
                        if (!is_one_of(other, t) && !is_one_of(corners.x, t) && !is_one_of(corners.y, t)) continue;
                        float side_ = dot(way_out, knew[h].n);
                        if (abs(side_) < 0.5f) continue;
                        behind = side_ < 0.0f;
                        break;
                    }
                }
                keep_pair(f, PAIR_POINT | (behind ? PAIR_BEHIND : 0u), other, corners.x, corners.y, soon);
            }
        }
        // A corner of a solid against the triangles of this point.
        if (!solid) continue;
        near_ = 1e9f;
        float3 n = float3(0.0f);
        for (uint k = 0u; k < 8u; k++) {
            if (((mine.joined >> k) & 1u) == 0u) continue;
            uint l = (k + 1u) & 7u;
            float3 b = mine.at[k], c = mine.at[l];
            float2 s = nearest_shares(-to, b - to, c - to);
            float3 way = b * s.x + c * s.y - to;
            float d = length(way);
            if (d < near_) {
                near_ = d;
                at = s;
                corners = uint2(mine.to[k], mine.to[l]);
                off = way;
                n = cross(b, c);
            }
        }
        own = 1.0f - at.x - at.y;
        if (near_ < reach && own >= at.x && own >= at.y) {
            // The cloth belongs on the outside of the solid. Where the two are edge on, other pairs tell more.
            float facing = dot(n, out_) / max(length(n) * length(out_), 1e-20f);
            float3 speed = v * own + speed_of(F, corners.x) * at.x + speed_of(F, corners.y) * at.y - speed_of(F, other);
            float high_ = dot(off, n) / max(length(n), 1e-20f) * (facing > 0.0f ? 1.0f : -1.0f);
            float gap = (high_ < 0.0f ? -near_ : near_) - thick;
            float3 way = off / max(near_, 1e-9f) * (high_ < 0.0f ? -1.0f : 1.0f);
            float soon = touch_soon(F, gap, speed, way);
            if (abs(facing) > 0.3f && may_touch(F, gap, speed, way, spare) && (high_ >= 0.0f || near_ < 4.0f * thick)) keep_pair(f, PAIR_TRIANGLE | (facing > 0.0f ? PAIR_BEHIND : 0u), other, corners.x, corners.y, soon);
        }
    }

    // Edges from here against edges from there, each from the end that is nearer. Those that face each other across flat cloth are left to the points.
    for (uint part = 0u; part <= p.more >> 24; part++) {
        if (part > 0u) mine = ring_ways(F, me, ring_of(F, i, p.more, part));
        RingBent bent = ring_bent(mine);
        for (uint pick = 0u; pick < picked; pick++) {
            if ((picks[pick] & PICK_EDGES) == 0u) continue;
            uint other = picks[pick] & NODE_LAST;
            SheetNode o = F.nodes[other];
            SheetPoint q = F.points[other];
            bool solid = other >= F.cloth_points;
            float3 to = way_to_node(me, o);
            float thick = pair_thickness(F, p, q, solid), its_size = float(o.next >> 24) * 2.5e-4f, reach = thick + spare + 1.3f * F.find_seconds * distance(v, float3(o.v));
            for (uint its_part = 0u; its_part <= q.more >> 24; its_part++) {
                RingWays its = ring_ways(F, o, ring_of(F, other, q.more, its_part));
                RingBent its_bent = ring_bent(its);
                if (bent.most + its_bent.most < EDGES_STAND) continue;
                uint near_edges = 0u;
                for (uint l = 0u; l < 8u; l++) {
                    if (((its.edges >> l) & 1u) == 0u || its.to[l] == i) continue;
                    float3 along = its.at[l];
                    if (length(to + along * clamp(-dot(to, along) / dot(along, along), 0.0f, 0.5f)) < reach + size) near_edges |= 1u << l;
                }
                for (uint k = 0u; k < 8u && near_edges != 0u; k++) {
                    if (((mine.edges >> k) & 1u) == 0u || mine.to[k] == other) continue;
                    float3 a = mine.at[k];
                    if (length(to - a * clamp(dot(to, a) / dot(a, a), 0.0f, 0.5f)) > reach + its_size) continue;
                    for (uint l = 0u; l < 8u; l++) {
                        if (((near_edges >> l) & 1u) == 0u || bent.at[k] + its_bent.at[l] < EDGES_STAND || its.to[l] == mine.to[k]) continue;
                        float3 along = its.at[l];
                        float2 s = nearest_on_edges(a, to, to + along);
                        if (!(s.x > 0.0f && s.x <= 0.5f && s.y > 0.0f && s.y <= 0.5f)) continue;
                        float3 way = a * s.x - to - along * s.y;
                        float d = length(way);
                        if (d > reach) continue;
                        float3 n = way / max(d, 1e-9f);
                        float sharp = edge_stands_out(mine, k, -n);
                        if (sharp < 0.0f) continue;
                        float other_sharp = edge_stands_out(its, l, n);
                        if (other_sharp < 0.0f || sharp + other_sharp < EDGES_STAND) continue;
                        float3 speed = v * (1.0f - s.x) + speed_of(F, mine.to[k]) * s.x - speed_of(F, other) * (1.0f - s.y) - speed_of(F, its.to[l]) * s.y;
                        float soon = touch_soon(F, d - thick, speed, n);
                        if (!may_touch(F, d - thick, speed, n, spare)) continue;
                        // Where edges go through cloth nearby, the two stay on the sides where they were.
                        float3 across = cross(a, along);
                        bool behind = dot(across, way) < 0.0f;
                        for (uint h = 0u; h < (cut && F.cross_marks[other] != 0u ? knew_count : 0u); h++) {
                            uint3 t = uint3(knew[h].a, knew[h].b, knew[h].c);
                            if (!is_one_of(other, t) && !is_one_of(its.to[l], t)) continue;
                            float told = dot(across, knew[h].n);
                            if (abs(told) < 0.5f * length(across)) continue;
                            behind = told < 0.0f;
                            break;
                        }
                        keep_pair(f, PAIR_EDGES | (behind ? PAIR_BEHIND : 0u), mine.to[k], other, its.to[l], soon);
                    }
                }
            }
        }
    }
    // A point that is inside of a solid leaves it by the nearest way.
    if (inside < outside) keep_pair(f, PAIR_POINT, deep.x, deep.y, deep.z, -inside);

    // Pairs keep what they pushed, and those that went through each other are not forgotten.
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
            }
            continue;
        }
        if (!stays) continue;
        SheetNear m = meet_pair(had.what, way_to_node(me, F.nodes[had.a]), way_to_node(me, F.nodes[had.b]), way_to_node(me, F.nodes[had.c]));
        if (m.on == 0u || m.gap >= 0.0f || m.gap < -0.03f) continue;
        uint before = f.count;
        keep_pair(f, had.what, had.a, had.b, had.c, m.gap - F.least_gap);
        if (f.count > before) {
            f.of[before].push = had.push;
            f.of[before].drag = had.drag;
        }
    }
    // Pairs know the right side for cloth that has just gone through other cloth. Where that did not help, or where nobody knows since it began that way, only the way out counts.
    if (long_crossed(F, i)) {
        uint left = 0u;
        for (uint k = 0u; k < f.count; k++) {
            uint partner = (f.of[k].what & PAIR_KIND) == PAIR_EDGES ? f.of[k].b : f.of[k].a;
            if (partner < F.cloth_points && long_crossed(F, partner) && lies_below(sheet, p, my_n, F.sheets[F.points[partner].owner], F.points[partner], flat_normal(F.nodes[partner].flat_)) == 0) continue;
            f.of[left++] = f.of[k];
        }
        f.count = left;
        for (uint k = 0u; k < F.cross_counts[i]; k++) f.of[min(f.count++, PAIRS_MOST - 1u)] = F.crosses[i * CROSSES_MOST + k];
        f.count = min(f.count, PAIRS_MOST);
    }
    F.pair_counts[next + i] = f.count;
    for (uint k = 0u; k < f.count; k++) F.pairs[(next + i) * PAIRS_MOST + k] = f.of[k];
}

void add_push(FRAME, uint i, float3 force) {
    atomic_add(F.pushes[i].x, uint(int(round(force.x * PUSH_UNITS))));
    atomic_add(F.pushes[i].y, uint(int(round(force.y * PUSH_UNITS))));
    atomic_add(F.pushes[i].z, uint(int(round(force.z * PUSH_UNITS))));
    atomic_add(F.pushes[i].count, 1u);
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
// Meters a second at which cloth that went through cloth gets out of it.
#define CROSSED_SPEED 0.3f

// Two things may come closer by this share of the gap between them in a step, and what is too fast goes by this share.
#define MEET_CLOSER 0.4f
#define MEET_HARD 0.7f
// How much of what a pair does in a step it goes on doing by itself, at most.
#define MEET_KEEPS 0.5f
// Meters a second that things may get faster against each other within a turn.
#define MEET_SURPRISE 1.5f
// Whatever pushes them, each of the two goes no more than this share of the way to the middle between them in a step.
#define MEET_FARTHEST 0.8f

// What a pair would have to do in a step. `heavy` turns meters a second into newtons, and `alone` is how much of what its points can take is for this pair.
// `middle` is how the middle between the two sides moves, by their weights.
struct SheetMeeting { float gap, along, heavy, alone; float3 slip, middle; };

// `since` is how many seconds of the turn have passed. All points of a pair work out the same here, so what one side gets the other one loses.
SheetMeeting meeting_now(FRAME, uint from_, SheetMeet m, float since) {
    SheetState s = F.states[from_ + m.i], a = F.states[from_ + m.a], b = F.states[from_ + m.b], c = F.states[from_ + m.c];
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
    float light_up = sq(max(own, 0.0f)) * s.light + up.x * up.x * a.light + up.y * up.y * b.light + up.z * up.z * c.light;
    float light_down = sq(max(-own, 0.0f)) * s.light + down.x * down.x * a.light + down.y * down.y * b.light + down.z * down.z * c.light, light = light_up + light_down;
    float shared = abs(own) * s.light * max(s.shared, abs(own)) + abs(k.x) * a.light * max(a.shared, abs(k.x)) + abs(k.y) * b.light * max(b.shared, abs(k.y)) + abs(k.z) * c.light * max(c.shared, abs(k.z));
    SheetMeeting now;
    now.gap = dot(off, n) - m.thick;
    now.along = dot(v, n);
    now.slip = v - n * now.along;
    now.heavy = shared > 0.0f ? MEET_HARD / (shared * F.dt) : 0.0f;
    now.alone = shared > 0.0f ? light / shared : 0.0f;
    now.middle = light > 0.0f ? (v_up * light_down + v_down * light_up) / light : v_down;
    return now;
}

// How fast the two sides of a pair should part.
float meeting_wants(FRAME, SheetMeet m, float gap) {
    if ((m.what & PAIR_KIND) == PAIR_CROSSED) return CROSSED_SPEED;
    return gap > 0.0f ? -gap * MEET_CLOSER / F.dt : min(-gap * (PART_SHARE + PART_HARDER * min(-gap / m.thick, 1.0f)) / F.dt, PART_FASTEST);
}

// What a pair does to its first side in a small step, in newtons.
float3 meeting_force(FRAME, SheetMeet m, SheetMeeting now) {
    float push_ = max(0.0f, m.push + (meeting_wants(F, m, now.gap) - now.along) * now.heavy), most = m.grip * push_;
    float3 drag = float3(m.drag) - now.slip * now.heavy;
    float size = length(drag);
    if (size > most) drag *= most / size;
    return float3(m.n) * push_ + drag;
}

// Looks at all pairs at the start of a turn: where they meet, whether they may touch within it, and what they have to do all the time. `push.a` is the side of the states and
// `push.b` the share of the frame that has passed.
KERNEL_LINE(sheet_touch) {
    uint i = px.x, side = push.a, half_ = F.plan[0].known * F.cloth_points, count = F.pair_counts[half_ + i];
    F.meet_counts[i] = 0u;
    if (count == 0u) return;
    uint from_ = sheet_side(F, side), cloth = 0u, skins = 0u;
    float share = asfloat(push.b), turn = F.dt * float(F.turn), slips = 0.0f;
    SheetPoint p = F.points[i];
    SheetState s = F.states[from_ + i];
    for (uint k = 0u; k < count; k++) {
        uint slot = (half_ + i) * PAIRS_MOST + k;
        SheetPair t = F.pairs[slot];
        SheetState a = sheet_state(F, side, t.a, share), b = sheet_state(F, side, t.b, share), c = sheet_state(F, side, t.c, share);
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
                    t.push = 0.0f;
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
        m.n = packed_float3(near_.n);
        m.grip = solid ? mix(p.slides, p.grips, F.solids[q.owner].rough) : 0.5f * (p.grips + q.grips);
        m.what = t.what;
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
        SheetMeeting now = meeting_now(F, from_, m, 0.0f);
        if (crossed) m.grip = 0.0f;
        if (now.gap < 2.0f * m.thick) slips = max(slips, length(now.slip) * turn);
        float push_ = 0.0f;
        float3 drag = float3(0.0f);
        if (near_.on != 0u && !skin && !crossed && now.heavy > 0.0f) {
            // What it does beyond that in each step goes over into it bit by bit. Pairs whose points are pushed by many others do so more slowly, or they would swing.
            float keeps = min(MEET_KEEPS, 2.0f * now.alone);
            push_ = max(0.0f, t.push + (meeting_wants(F, m, now.gap) - now.along) * now.heavy * keeps);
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
        if (near_.on == 0u || (!crossed && push_ == 0.0f && now.gap > turn * (MEET_SURPRISE + 2.0f * max(0.0f, -now.along)))) continue;
        m.push = push_;
        m.drag = packed_float3(drag);
        uint at = i * PAIRS_MOST + (skin ? PAIRS_MOST - 1u - skins : cloth);
        F.meets[at] = m;
        if (skin) {
            skins++;
            continue;
        }
        cloth++;
        for (uint corner = 0u; corner < 3u; corner++) {
            uint other = corner == 0u ? m.a : corner == 1u ? m.b : m.c;
            if (other == i) continue;
            uint n = atomic_add(F.hear_counts[other], 1u);
            if (n < HEARS_MOST) F.hears[other * HEARS_MOST + n] = at;
        }
    }
    F.meet_counts[i] = cloth | (skins << 8);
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

// Where a held point is wanted, seen from where its grip is at the end of the frame.
float3 hold_goal(SheetGrip g, SheetHold h, float share) { return mix(turned_by(g.before, h.before) + (float3(g.before.at) - float3(g.now.at)), turned_by(g.now, h.now), share); }

// Which solids that are not meshes each point may touch until this runs again, as four bytes with one more than their places in `F.shapes`. Grips also take
// hold here of what slips in between their fingers.
KERNEL_LINE(sheet_near) {
    uint i = px.x;
    if (i >= F.cloth_points) return;
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    if (sheet.state != 0u) return;
    float share = asfloat(push.b);
    SheetState s = F.states[sheet_side(F, push.a & 1u) + i];
    uint found = 0u, count = 0u;
    for (uint k = 0u; k < F.shape_count && count < 4u; k++) {
        SolidMeet m = meet_solid(F, F.shapes[k], sheet, s, share);
        if (m.gap - 1.5f * F.find_seconds * length(float3(s.v) - m.v) > max(0.5f * p.thick, F.least_gap) + 5e-3f) continue;
        found |= (k + 1u) << (8u * count);
        count++;
    }
    F.near_shapes[i] = found;
    if (F.holds[i].grip != 0u) return;
    for (uint k = 0u; k < F.grip_count; k++) {
        SheetCatch c = F.catches[k];
        if (F.grips[k].kind != GRIP_HOLDS || c.sheet != p.owner) continue;
        SheetGrip g = F.grips[k];
        float3 at = turned_back(g.now, from_place(sheet, s, float3(g.now.at)) + (float3(g.now.at) - float3(g.before.at)) * (1.0f - share));
        if (distance(at, float3(c.at)) > 0.9f * c.size) continue;
        SheetHold h = { k + 1u, packed_float3(at), packed_float3(at), c.at };
        F.holds[i] = h;
    }
}

// Lets everything go that the grip `push.a` holds, and forgets what it found.
KERNEL_LINE(sheet_let_go) {
    if (F.holds[px.x].grip == push.a + 1u) F.holds[px.x].grip = 0u;
    if (px.x > 0u) return;
    SheetCatch none = { 0u, 0u, NO_POINT, packed_float3(float3(0.0f)), 0.0f };
    F.catches[push.a] = none;
}

// Holds points that the processor names.
KERNEL_LINE(sheet_ask) {
    SheetAsk a = F.asks[px.x];
    SheetHold h = { a.grip + 1u, a.now, a.before, a.now };
    if (a.here != 0u) {
        SheetGrip g = F.grips[a.grip];
        h.now = packed_float3(turned_back(g.now, from_place(F.sheets[F.points[a.point].owner], F.states[sheet_side(F, push.a) + a.point], float3(g.now.at))));
        h.before = h.now;
        h.from_ = h.now;
    }
    F.holds[a.point] = h;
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
    if (c.sheet != owner) return;
    float3 at = turned_back(g.now, from_place(F.sheets[owner], F.states[sheet_side(F, push.c) + i], float3(g.now.at)));
    if (distance(at, float3(c.at)) > c.size) return;
    SheetHold h = { push.a + 1u, packed_float3(at), packed_float3(at), c.at };
    F.holds[i] = h;
}

// Where a point will be moving at the end of the coming turn if all goes on as in the last one.
float3 speed_ahead(FRAME, SheetState s, uint i) { return i < F.cloth_points ? 2.0f * float3(s.v) - float3(F.olds[i]) : float3(s.v); }

// Buttons, zips and ties: each closed pair pulls its two places together in the coming turn, until something pulls harder.
KERNEL_LINE(sheet_fasten) {
    SheetButton b = F.buttons[px.x];
    SheetClasp c = F.clasps[px.x];
    uint asked = F.asked[px.x];
    if (asked != c.asked) {
        if ((asked & 1u) != 0u && c.state == CLASP_OPEN) c.state = CLASP_CLOSES;
        if ((asked & 1u) == 0u) c.state = CLASP_OPEN;
        c.asked = asked;
        c.pull = packed_float3(float3(0.0f));
    }
    SheetState base = sheet_state(F, push.a & 1u, b.a[0], 0.0f);
    float3 off = float3(0.0f), v = float3(0.0f), shares_a = b.shares_a, shares_b = b.shares_b;
    float light = 0.0f, turn = F.dt * float(F.turn);
    for (uint k = 0u; k < 3u; k++) {
        SheetState s = sheet_state(F, push.a & 1u, b.a[k], 0.0f), o = sheet_state(F, push.a & 1u, b.b[k], 0.0f);
        off += way_to(base, o) * shares_b[k] - way_to(base, s) * shares_a[k];
        v += speed_ahead(F, o, b.b[k]) * shares_b[k] - speed_ahead(F, s, b.a[k]) * shares_a[k];
        light += sq(shares_a[k]) * s.light + sq(shares_b[k]) * o.light;
    }
    if (F.sheets[F.points[b.a[0]].owner].state != 0u || F.sheets[F.points[b.b[0]].owner].state != 0u) c.state = c.state;
    else if (c.state != CLASP_OPEN && light > 0.0f) {
        float far_ = length(off), more = far_ - b.gap;
        float3 want = off * (-min(max(more, 0.0f) * 300.0f, 0.5f) / max(far_, 1e-9f)), pull = float3(c.pull) + (want - v) / (light * turn);
        // One with a gap is a thread that only holds when it is tight.
        if (b.gap > 0.0f) {
            float3 n = off / max(far_, 1e-9f);
            float next = more + dot(v, n) * turn;
            pull = n * min(0.0f, next > 0.0f ? dot(pull, n) : 0.0f);
        }
        float size = length(pull);
        if (more < 2e-3f) c.state = CLASP_CLOSED;
        if (size > b.most) {
            if (c.state == CLASP_CLOSED && more < 0.01f && push.b != 0u) c.state = CLASP_OPEN;
            pull *= c.state == CLASP_OPEN ? 0.0f : b.most / size;
        }
        c.pull = packed_float3(pull);
        for (uint k = 0u; k < 3u; k++) {
            add_push(F, b.b[k], pull * shares_b[k]);
            add_push(F, b.a[k], pull * -shares_a[k]);
        }
    }
    F.clasps[px.x] = c;
}

// Forgets what grips were asked for in the turn before the last one. `push.a` is the half of `pulls` for the coming one.
KERNEL_LINE(sheet_ease) { F.pulls[push.a * GRIPS_MOST + px.x] = 0u; }

// Meters a second at which a grip takes cloth to where it is wanted, and meters that it stays behind when it slips.
#define HOLD_FASTEST 20.0f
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

// How the neighbours of a point go: the sum of their speeds, how many there are, and one over the height of the lowest triangle at rest.
struct RingGoes { float3 v; float count, steep; };
// Meters by which a point may move against its neighbours in a step, as a share of that height, and how fast it may go at all. Nothing that cloth does by itself comes near this.
#define RING_MOST 0.2f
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

// The slowest that a point may go along a few directions, and a way to go that all around it agree on: the sum of how the middles between it and what it touches move, by how
// close they are.
struct SheetBounds { float3 n[4]; float least[4], room[4]; float4 with_; };

// Holds a point back as far as all bounds need it. What holds it back takes away from its speed against what it touches, so cloth that is pressed together can only get calmer.
float3 within_bounds(SheetBounds b, float3 v) {
    if (b.with_.w == 0.0f) return v;
    float3 with_ = b.with_.xyz / b.with_.w, against = v - with_;
    float share = 1.0f;
    UNROLL for (uint k = 0u; k < 4u; k++) {
        float goes = dot(against, b.n[k]);
        if (goes < 0.0f) share = min(share, max(0.0f, dot(with_, b.n[k]) - b.least[k]) / -goes);
    }
    return with_ + against * share;
}

// What touches a point does this to it in a small step. `meets` is `SheetTurn.meets`, and `shared` adds up its shares of all pairs that push it now or
// in the next steps.
float3 touch_force(FRAME, uint from_, uint i, float3 v, uint meets, float since, INOUT(float) shared, INOUT(SheetBounds) bounds) {
    float3 force = float3(0.0f);
    uint own = meets & 255u, all_ = own + (meets >> 16);
    for (uint k = 0u; k < all_; k++) {
        SheetMeet m = F.meets[k < own ? i * PAIRS_MOST + k : F.hears[i * HEARS_MOST + k - own]];
        float mine = 0.0f;
        if (m.i == i) mine += (m.solid != 0u ? 1.0f : 0.0f) - m.shares.x - m.shares.y - m.shares.z;
        else mine += m.a == i ? m.shares.x : m.b == i ? m.shares.y : m.shares.z;
        SheetMeeting now = meeting_now(F, from_, m, since);
        float3 all_force = meeting_force(F, m, now);
        force += all_force * mine;
        if (now.gap < 3.0f * F.dt * max(0.0f, -now.along) || dot(all_force, all_force) > 0.0f) shared += abs(mine);
        if (mine != 0.0f && (m.what & PAIR_KIND) != PAIR_CROSSED) {
            // The tightest ones count.
            float way = mine > 0.0f ? 1.0f : -1.0f, apart = max(now.gap + m.thick, 0.0f), close = abs(mine) / (apart + 0.05f * m.thick);
            float least = dot(now.middle, float3(m.n)) * way - apart * (0.5f * MEET_FARTHEST / F.dt), room = dot(v, float3(m.n)) * way - least;
            bounds.with_ += float4(now.middle, 1.0f) * close;
            uint at = 0u;
            for (uint l = 1u; l < 4u; l++) if (bounds.room[l] > bounds.room[at]) at = l;
            if (room < bounds.room[at]) {
                bounds.n[at] = float3(m.n) * way;
                bounds.least[at] = least;
                bounds.room[at] = room;
            }
        }
        if (k < own && m.solid != 0u) lean_on(F, i, m.solid - 1u, all_force * -F.dt);
    }
    return force;
}

// What pushes a point in a whole turn: fastenings, and folds that are not flat at rest.
float3 slow_force(FRAME, uint from_, uint i, SheetState s, SheetPoint p) {
    SheetPush pushed = F.pushes[i];
    float3 force = float3(float(int(pushed.x)), float(int(pushed.y)), float(int(pushed.z))) / PUSH_UNITS;
    uint at = p.creases & 0xffffffu, count = p.creases >> 24;
    for (uint k = 0u; k < count; k++) {
        SheetCrease r = F.creases[at + k];
        SheetState a = F.states[from_ + r.a], b = F.states[from_ + r.b], c = F.states[from_ + r.c], d = F.states[from_ + r.d];
        float3 along = way_to(a, b), one = cross(along, way_to(a, c)), two = cross(way_to(a, d), along);
        force += normalize(normalize(one + float3(1e-20f)) + normalize(two + float3(1e-20f)) + float3(1e-20f)) * r.push;
    }
    return force;
}

// Takes a held point to where its grip wants it. `asked` is what all points of that grip asked for in the last turn, in newtons.
void hold_point(FRAME, uint i, SheetInfo sheet, float light, float share, uint half_, bool last, INOUT(SheetState) s, INOUT(float3) v) {
    SheetHold h = F.holds[i];
    if (h.grip == 0u) return;
    SheetGrip g = F.grips[h.grip - 1u];
    if (g.kind != GRIP_HOLDS) return;
    float dt = F.dt;
    float3 goal = hold_goal(g, h, share), off = from_place(sheet, s, float3(g.now.at)), want = (goal - off) / dt;
    float fast = length(want), given = 1.0f;
    if (fast > HOLD_FASTEST) want *= HOLD_FASTEST / fast;
    float3 need = want - v;
    // What all points of the grip asked for in the last turn tells how much of it there is for each.
    if (h.grip <= GRIPS_MOST) {
        float asked = length(need) / (light * dt), all_ = float(F.pulls[(half_ ^ 1u) * GRIPS_MOST + h.grip - 1u]) / PULL_UNITS;
        given = min(all_ > g.most ? g.most / all_ : 1.0f, asked > g.most ? g.most / asked : 1.0f);
        if (last) atomic_add(F.pulls[half_ * GRIPS_MOST + h.grip - 1u], uint(min(asked, 1e4f) * PULL_UNITS));
    }
    v += need * given;
    if (given == 1.0f) {
        s.light = 0.0f;
        return;
    }
    // The cloth slips through the fingers, which go on pulling at it.
    float3 now = off + v * dt, left = goal - now;
    float far_ = length(left);
    if (far_ <= HOLD_GIVES) return;
    h.now = packed_float3(turned_back(g.now, now + left * (HOLD_GIVES / far_)));
    h.before = h.now;
    if (distance(float3(h.now), float3(h.from_)) > 1.2f * max(g.size, F.catches[h.grip - 1u].size)) h.grip = 0u;
    F.holds[i] = h;
}

// One small step. `push.a` has the side of the states that is read in bit 0, and says in bits 1 and 2 whether the step is the first or the last of its turn. `push.b` is
// the share of the frame that has passed when it is over, and `push.c` the half of `pulls` for this turn. `push.d` counts the steps of the turn before this one.
//
// Folds and the air are much softer than the threads, so what they do in a whole turn goes in with its first step (Tuckerman, Berne and Martyna 1992,
// "Reversible multiple time scale molecular dynamics").
KERNEL_LINE(sheet_move) {
    uint i = px.x, from_ = sheet_side(F, push.a & 1u), to = F.cloth_points - from_;
    bool first = (push.a & 2u) != 0u, last = (push.a & 4u) != 0u;
    float share = asfloat(push.b), dt = F.dt, since = dt * float(push.d), shared = 0.0f;
    SheetState s = F.states[from_ + i];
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
        t.shapes = F.near_shapes[i];
        t.about = (F.holds[i].grip != 0u ? TURN_HELD : 0u) | ((F.sheets[p.owner].state & (SHEET_STILL | SHEET_AWAY)) != 0u ? TURN_STILL : F.sheets[p.owner].state != 0u ? TURN_FOLLOWS : 0u);
        F.olds[i] = s.v;
        blows = F.airs[i];
        t.meets = F.meet_counts[i] | (min(F.hear_counts[i], HEARS_MOST) << 16);
        F.hear_counts[i] = 0u;
        if ((t.about & (TURN_STILL | TURN_FOLLOWS)) == 0u) force = slow_force(F, from_, i, s, p) * float(F.turn);
        if (F.quick_bends == 0u && (t.about & (TURN_STILL | TURN_FOLLOWS)) == 0u) force += bend_force(F, from_, s, p.bends) * float(F.turn);
        SheetPush none = { 0u, 0u, 0u, 0u };
        F.pushes[i] = none;
    }
    if ((t.about & (TURN_STILL | TURN_FOLLOWS)) != 0u) {
        // What touches these does not move them.
        s.light = 0.0f;
        if ((t.about & TURN_STILL) != 0u) s.v = packed_float3(float3(0.0f));
        s.x += sheet_units(s.v.x * dt);
        s.y += sheet_units(s.v.y * dt);
        s.z += sheet_units(s.v.z * dt);
        F.states[to + i] = s;
        if (first) F.at_turn[i] = t;
        return;
    }
    if ((push.a & 8u) != 0u) F.leans[2u * i].solid = F.leans[2u * i + 1u].solid = 0u;
    RingGoes goes = { float3(0.0f), 0.0f, 1.0f };
    float3 lasting = float3(0.0f);
    force += ring_force(F, from_, around, i, s, t, first, p, blows, goes, lasting);
    if (F.quick_bends != 0u) force += bend_force(F, from_, s, t.bends);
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
    SheetBounds bounds;
    bounds.with_ = float4(0.0f);
    UNROLL for (uint k = 0u; k < 4u; k++) {
        bounds.n[k] = float3(0.0f);
        bounds.least[k] = 0.0f;
        bounds.room[k] = 1e9f;
    }
    if (t.meets != 0u) force += touch_force(F, from_, i, v, t.meets, since, shared, bounds);
    s.light = t.light;
    s.shared = shared;
    v += (F.gravity + force * t.light) * dt;
    v = within_bounds(bounds, v);
    // Whatever goes wrong, cloth stays together.
    float3 with_ = float3(s.v) + goes.v / max(goes.count, 1.0f), against = v - with_;
    float fast = length(against), most = RING_MOST / (goes.steep * dt);
    if (!(fast < most)) v = with_ + (fast < 1e9f ? against * (most / fast) : float3(0.0f));
    fast = length(v);
    if (!(fast < SHEET_FASTEST)) v = fast < 1e9f ? v * (SHEET_FASTEST / fast) : float3(0.0f);

    // The skin of solid meshes, as a plane for each place where it is near.
    for (uint k = 0u; k < ((t.meets >> 8) & 255u); k++) {
        SheetMeet m = F.meets[i * PAIRS_MOST + PAIRS_MOST - 1u - k];
        float3 n = m.n, slip = v - float3(m.v);
        float gap = dot(sheet_way(m.x, m.y, m.z, s.x, s.y, s.z) - float3(m.v) * since, n) - m.thick, along = dot(slip, n);
        float push_ = (gap > 0.0f ? -gap / dt : min(-gap * PART_SHARE / dt, PART_FASTEST)) - along;
        if (push_ <= 0.0f) continue;
        slip -= n * along;
        float slides = length(slip), holds = m.grip * push_;
        float3 change = n * push_ - slip * (slides > holds ? holds / slides : 1.0f);
        v += change;
        lean_on(F, i, m.solid - 1u, change * (-1.0f / t.light));
    }

    if (t.shapes != 0u || (t.about & TURN_HELD) != 0u) {
        p = F.points[i];
        SheetInfo sheet = F.sheets[p.owner];
        for (uint near_ = t.shapes; near_ != 0u; near_ >>= 8) {
            SheetSolid b = F.shapes[(near_ & 255u) - 1u];
            SolidMeet m = meet_solid(F, b, sheet, s, share - dt / F.seconds);
            float gap = m.gap - max(0.5f * p.thick, F.least_gap);
            float3 slip = v - m.v;
            float along = dot(slip, m.n), want = gap > 0.0f ? -gap / dt : min(-gap * PART_SHARE / dt, PART_FASTEST);
            float push_ = want - along;
            if (push_ <= 0.0f) continue;
            slip -= m.n * along;
            float slides = length(slip), holds = mix(p.slides, p.grips, b.rough) * push_;
            float3 change = m.n * push_ - slip * (slides > holds ? holds / slides : 1.0f);
            v += change;
            lean_on(F, i, b.number, change * (-1.0f / t.light));
        }
        if ((t.about & TURN_HELD) != 0u) hold_point(F, i, sheet, t.light, share, push.c, last, s, v);
    }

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

// The normal of each point: the mean of those of its triangles, by their areas.
KERNEL_LINE(sheet_face) {
    uint i = push.a + px.x, from_ = sheet_side(F, push.b);
    SheetPoint p = F.points[i];
    SheetState s = F.states[from_ + i];
    float3 face = float3(0.0f);
    for (uint part = 0u; part <= p.more >> 24; part++) {
        SheetRing r = F.rings[ring_of(F, i, p.more, part)];
        float3 at[8];
        UNROLL for (uint k = 0u; k < 8u; k++) at[k] = way_to(s, F.states[from_ + (r.to[k] & RING_POINT)]);
        UNROLL for (uint k = 0u; k < 8u; k++) if ((r.to[k] & RING_JOINED) != 0u) face += cross(at[k], at[(k + 1u) & 7u]);
    }
    F.normals[i] = packed_float3(face / max(length(face), 1e-20f));
}

float2 wrap_halves(uint v) { return clamp(float2(float(int(v << 16) >> 16), float(int(v) >> 16)) / 32767.0f, float2(-1.0f), float2(1.0f)); }

// Puts the drawn vertices where the cloth is now. `push.a` is the first of them in `wraps`, `push.b` in `positions` and `push.c` in `positions_before`, and `push.d` is
// the side of the states. The surface is rounder than its triangles: Boubekeur and Alexa 2008, "Phong Tessellation", as in `pkg/cloth/wrap.blood`.
#define SHEET_ROUND 0.75f
KERNEL_LINE(sheet_drape) {
    Wrap w = F.wraps[push.a + px.x];
    uint from_ = sheet_side(F, push.d);
    SheetState a = F.states[from_ + w.a];
    float3 b = way_to(a, F.states[from_ + w.b]), c = way_to(a, F.states[from_ + w.c]);
    float2 share = wrap_halves(w.shares), weft_shares = wrap_halves(w.weft);
    float3 k = float3(1.0f - share.x - share.y, share.x, share.y), flat_ = b * k.y + c * k.z;
    float3 na = F.normals[w.a], nb = F.normals[w.b], nc = F.normals[w.c], n = normalize(na * k.x + nb * k.y + nc * k.z);
    float3 at = flat_ - (na * (k.x * dot(flat_, na)) + nb * (k.y * dot(flat_ - b, nb)) + nc * (k.z * dot(flat_ - c, nc))) * SHEET_ROUND + n * w.out_;
    float3 weft = b * weft_shares.x + c * weft_shares.y;
    weft = normalize(weft - n * dot(weft, n));
    float3 warp = cross(n, weft), normal = unpack_direction(w.normal), tangent = unpack_direction(w.tangent & 0xfffeffffu);
    uint to = push.b + px.x;
    F.positions_before[push.c + px.x] = F.positions[to];
    F.positions[to] = packed_float3(from_place(F.sheets[F.points[w.a].owner], a, -at));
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
    uint fast = uint(min(length(sheet_way(b.x, b.y, b.z, s.x, s.y, s.z)) / ((1.0f - F.plan[0].gone) * F.seconds) * 1000.0f, 1e6f));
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

// Takes over the points of the same sheet from another solver, moved by the `jump` of the sheet. `push.a` is the first of its points here, `push.b` the side of the
// states here, and `push.c` where the newest ones begin there.
KERNEL_LINE(sheet_receive) {
    uint i = push.a + px.x;
    SheetInfo sheet = F.sheets[F.points[i].owner];
    SheetState s = F.others[push.c + F.others_order[px.x]];
    float3 at = turned_by(sheet.jump, sheet_way(sheet.was.x, sheet.was.y, sheet.was.z, s.x, s.y, s.z)) + float3(sheet.jump.at);
    s.x = sheet.anchor.x + sheet_units(at.x);
    s.y = sheet.anchor.y + sheet_units(at.y);
    s.z = sheet.anchor.z + sheet_units(at.z);
    s.v = packed_float3(turned_by(sheet.jump, s.v) + float3(sheet.goes));
    F.states[sheet_side(F, push.b) + i] = s;
    F.olds[i] = s.v;
}
