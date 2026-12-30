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
    s.touched = 0u;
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
struct SheetMeet { float4 shares; float3 n; float gap; uint on; };

SheetMeet meet_triangle(float3 a, float3 b, float3 c, bool behind) {
    SheetMeet m;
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

SheetMeet meet_edges(float3 a, float3 b, float3 c, bool behind) {
    SheetMeet m;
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
SheetMeet meet_pair(uint what, float3 a, float3 b, float3 c) {
    bool behind = (what & PAIR_BEHIND) != 0u;
    if ((what & PAIR_KIND) == PAIR_POINT) return meet_triangle(a, b, c, behind);
    if ((what & PAIR_KIND) == PAIR_EDGES) return meet_edges(a, b, c, behind);
    // Seen from the point a, with its own triangle as the other one.
    SheetMeet m = meet_triangle(-a, b - a, c - a, behind);
    m.n = -m.n;
    m.shares = float4(-m.shares.y, -1.0f, -m.shares.z, -m.shares.w);
    return m;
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
    s.touched = 0u;
    F.states[i] = s;
    F.states[F.cloth_points + i] = s;
    F.olds[i] = s.v;
    F.pair_counts[i] = 0u;
    F.pair_counts[F.cloth_points + i] = 0u;
    SheetPush none = { 0u, 0u, 0u, 0u };
    F.pushes[i] = none;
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
    s.v = packed_float3(turned_by(sheet.jump, s.v));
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

// Cells are so many to 64 m, so that they wrap around where places do.
uint sheet_cell(FRAME, uint v) { return ((v >> 16) * F.cells) >> 16; }
uint sheet_bucket(FRAME, uint x, uint y, uint z) { return hash1(x + hash1(y + hash1(z))) & (F.buckets - 1u); }

KERNEL_LINE(sheet_clear) { F.heads[px.x] = NO_POINT; }

// Puts all points into the grid that cloth could touch in this frame.
KERNEL_LINE(sheet_sort) {
    uint i = px.x;
    SheetState s = sheet_state(F, push.a, i, asfloat(push.b));
    SheetNode n = { s.x, s.y, s.z, NO_POINT };
    bool there = true;
    if (i < F.cloth_points) there = (F.sheets[F.points[i].owner].state & SHEET_AWAY) == 0u;
    else {
        float3 at = F.solid_points[i - F.cloth_points].now;
        there = F.solids[F.points[i].owner].there != 0u && all(at > F.low) && all(at < F.high);
    }
    if (there && i >= F.cloth_points) atomic_most(F.held[GRIPS_MOST], uint(min(length(float3(s.v)) * 1000.0f, 1e6f)));
    if (there) n.next = atomic_take(F.heads[sheet_bucket(F, sheet_cell(F, s.x), sheet_cell(F, s.y), sheet_cell(F, s.z))], i);
    F.nodes[i] = n;
}

struct SheetFound { SheetPair of[PAIRS_MOST]; float soon[PAIRS_MOST]; uint count; };

// Keeps the pairs that will touch first.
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

float3 speed_of(FRAME, uint side, uint i) {
    if (i < F.cloth_points) return float3(F.states[sheet_side(F, side) + i].v);
    SolidPoint p = F.solid_points[i - F.cloth_points];
    return (float3(p.now) - float3(p.before)) / F.seconds;
}

// How far apart the middles of two pieces of cloth lie when they touch, or the middle of one and the skin of a solid.
float pair_thickness(FRAME, SheetPoint p, SheetPoint q, bool solid) { return max(0.5f * (solid ? p.thick : p.thick + q.thick), F.least_gap); }

// What moves away from something faster than this many meters in the time until pairs are found again needs no pair.
#define SHEET_SPARE 1e-3f

float touch_soon(FRAME, float gap, float3 speed, float3 n) { return gap - 1.3f * F.find_seconds * max(0.0f, -dot(speed, n)); }

// Whether the surface at an edge draws back on both sides from what lies in the way of `n`, and by how much. `to` leads along the edge, and the corners across
// from it are seen from its beginning.
float edge_stands_out(FRAME, SheetNode at, SheetEdge e, float3 to, float3 n) {
    float sum = 0.0f;
    for (uint k = 0u; k < 2u; k++) {
        uint corner = k == 0u ? e.left : e.right;
        if (corner == NO_POINT) {
            sum += 0.05f;
            continue;
        }
        float3 across = way_to_node(at, F.nodes[corner]);
        across -= to * (dot(across, to) / dot(to, to));
        float back = -dot(across, n) / max(length(across), 1e-9f);
        if (back < -0.02f) return -1.0f;
        sum += back;
    }
    return sum;
}

// Finds what each point of cloth may touch until this runs again. `push.a` is the side of the states and of the pairs that are known, in its bits 0 and 1, and
// `push.b` the share of the frame that has passed.
KERNEL_LINE(sheet_find) {
    uint i = px.x, side = push.a & 1u, known = ((push.a >> 1) & 1u) * F.cloth_points, next = F.cloth_points - known;
    float share = asfloat(push.b);
    SheetPoint p = F.points[i];
    SheetInfo sheet = F.sheets[p.owner];
    F.pair_counts[next + i] = 0u;
    if (sheet.state != 0u) return;
    SheetNode me = F.nodes[i];
    float3 v = speed_of(F, side, i), here = from_place(sheet, F.states[sheet_side(F, side) + i], float3(0.0f));
    F.airs[i] = packed_float3(sheet.windy > 0.0f && dot(F.wind, F.wind) > 0.0f ? F.wind * (sheet.windy * gust(F, here)) : float3(0.0f));

    uint fans = p.fans & 0xffffffu, fan_count = p.fans >> 24, edges = p.edges & 0xffffffu, edge_count = p.edges >> 24;
    float3 face = float3(0.0f);
    for (uint k = 0u; k < fan_count; k++) face += cross(way_to_node(me, F.nodes[F.fans[fans + k].b]), way_to_node(me, F.nodes[F.fans[fans + k].c]));
    SheetFound f;
    f.count = 0u;
    // Of the triangles of solids, the nearest one tells whether the point is inside.
    float outside = 1e9f, inside = 1e9f;
    uint3 deep = uint3(0u, 0u, 0u);

    uint cx = sheet_cell(F, me.x), cy = sheet_cell(F, me.y), cz = sheet_cell(F, me.z);
    for (uint cell = 0u; cell < 27u; cell++) {
        uint x = (cx + F.cells + cell % 3u - 1u) % F.cells, y = (cy + F.cells + cell / 3u % 3u - 1u) % F.cells, z = (cz + F.cells + cell / 9u - 1u) % F.cells;
        uint j = F.heads[sheet_bucket(F, x, y, z)];
        // A list never has more points than there are, whatever went wrong with it.
        for (uint guard = 0u; j != NO_POINT && guard < 4096u; guard++) {
            uint other = j;
            SheetNode o = F.nodes[j];
            j = o.next;
            if (other == i || sheet_cell(F, o.x) != x || sheet_cell(F, o.y) != y || sheet_cell(F, o.z) != z) continue;
            float3 to = way_to_node(me, o);
            if (dot(to, to) > F.search * F.search) continue;
            SheetPoint q = F.points[other];
            bool solid = other >= F.cloth_points;
            // Units wrap around, so things that are 64 m apart look close.
            if (solid || q.owner != p.owner) {
                Anchor a = solid ? F.solids[q.owner].anchor : F.sheets[q.owner].anchor;
                if (!all(abs(here + to - sheet_way(a.x, a.y, a.z, o.x, o.y, o.z) - float3(a.at)) < 1.0f)) continue;
            }
            float thick = pair_thickness(F, p, q, solid);
            uint its_fans = q.fans & 0xffffffu, its_count = q.fans >> 24;

            // This point against the triangles around the other one. Where the nearest place lies on the rim of these, another point has it.
            float near_ = 1e9f, high = 0.0f;
            float2 at = float2(0.0f, 0.0f);
            uint best = NO_POINT;
            float3 off = float3(0.0f);
            bool joined = false;
            for (uint k = 0u; k < its_count; k++) {
                SheetFan t = F.fans[its_fans + k];
                if (t.b == i || t.c == i) { joined = true; break; }
                float3 b = way_to_node(me, F.nodes[t.b]), c = way_to_node(me, F.nodes[t.c]), n = cross(b - to, c - to);
                float2 s = nearest_shares(to, b, c);
                float3 way = -(to + (b - to) * s.x + (c - to) * s.y);
                float d = length(way), h = dot(way, n) / max(length(n), 1e-20f);
                // At an edge or a corner several are equally near, and the one that faces the point tells the side.
                if (d < near_ - 1e-7f || (d < near_ + 1e-7f && h > high)) {
                    near_ = d;
                    high = h;
                    at = s;
                    best = k;
                    off = way;
                }
            }
            if (joined) continue;
            if (best != NO_POINT) {
                float mine = 1.0f - at.x - at.y;
                if (mine >= at.x && mine >= at.y) {
                    SheetFan t = F.fans[its_fans + best];
                    float3 speed = v - speed_of(F, side, other) * mine - speed_of(F, side, t.b) * at.x - speed_of(F, side, t.c) * at.y;
                    float soon = touch_soon(F, near_ - thick, speed, off / max(near_, 1e-9f));
                    if (solid) {
                        if (high < 0.0f) {
                            if (near_ < inside) {
                                inside = near_;
                                deep = uint3(other, t.b, t.c);
                            }
                        } else {
                            outside = min(outside, near_);
                            if (soon < SHEET_SPARE) keep_pair(f, PAIR_POINT, other, t.b, t.c, soon);
                        }
                    } else if (soon < SHEET_SPARE) {
                        bool behind = high < 0.0f, told = false;
                        // Pieces that lie on each other in an order know which side is right.
                        SheetInfo theirs = F.sheets[q.owner];
                        uint mine_ = sheet.order * 16u + p.rank, other_ = theirs.order * 16u + q.rank;
                        if ((p.owner == q.owner || (theirs.wearer != 0u && theirs.wearer == sheet.wearer)) && mine_ != other_ && p.rank != SHEET_MIXED && q.rank != SHEET_MIXED) {
                            float3 n = cross(way_to_node(o, F.nodes[t.b]), way_to_node(o, F.nodes[t.c]));
                            behind = dot(n, face) > 0.0f && mine_ < other_;
                            told = true;
                        }
                        // Otherwise a point stays on the side where it was, unless it went around the border.
                        if (!told && abs(high) > 0.7f * near_) {
                            uint count = F.pair_counts[known + i];
                            for (uint k = 0u; k < count; k++) {
                                SheetPair had = F.pairs[(known + i) * PAIRS_MOST + k];
                                if ((had.what & PAIR_KIND) != PAIR_POINT) continue;
                                bool same = had.a == other || had.b == other || had.c == other || had.a == t.b || had.b == t.b || had.c == t.b || had.a == t.c || had.b == t.c || had.c == t.c;
                                if (same) {
                                    behind = (had.what & PAIR_BEHIND) != 0u;
                                    break;
                                }
                            }
                        }
                        keep_pair(f, PAIR_POINT | (behind ? PAIR_BEHIND : 0u), other, t.b, t.c, soon);
                    }
                }
            }

            // A corner of a solid against the triangles of this point.
            uint its_edges = q.edges & 0xffffffu, its_edge_count = q.edges >> 24;
            if (solid) {
                near_ = 1e9f;
                best = NO_POINT;
                for (uint k = 0u; k < fan_count; k++) {
                    SheetFan t = F.fans[fans + k];
                    float3 b = way_to_node(me, F.nodes[t.b]), c = way_to_node(me, F.nodes[t.c]);
                    float2 s = nearest_shares(-to, b - to, c - to);
                    float3 way = b * s.x + c * s.y - to;
                    float d = length(way);
                    if (d < near_) {
                        near_ = d;
                        at = s;
                        best = k;
                        off = way;
                    }
                }
                float mine = 1.0f - at.x - at.y;
                if (best != NO_POINT && mine >= at.x && mine >= at.y) {
                    SheetFan t = F.fans[fans + best];
                    float3 out_ = float3(0.0f);
                    for (uint k = 0u; k < its_count; k++) out_ += cross(way_to_node(o, F.nodes[F.fans[its_fans + k].b]), way_to_node(o, F.nodes[F.fans[its_fans + k].c]));
                    float3 n = cross(way_to_node(me, F.nodes[t.b]), way_to_node(me, F.nodes[t.c]));
                    // The cloth belongs on the outside of the solid. Where the two are edge on, other pairs tell more.
                    float facing = dot(n, out_) / max(length(n) * length(out_), 1e-20f);
                    float3 speed = v * mine + speed_of(F, side, t.b) * at.x + speed_of(F, side, t.c) * at.y - speed_of(F, side, other);
                    float high_ = dot(off, n) / max(length(n), 1e-20f) * (facing > 0.0f ? 1.0f : -1.0f);
                    float soon = touch_soon(F, (high_ < 0.0f ? -near_ : near_) - thick, speed, off / max(near_, 1e-9f) * (high_ < 0.0f ? -1.0f : 1.0f));
                    if (abs(facing) > 0.3f && soon < SHEET_SPARE && (high_ >= 0.0f || near_ < 4.0f * thick)) keep_pair(f, PAIR_TRIANGLE | (facing > 0.0f ? PAIR_BEHIND : 0u), other, t.b, t.c, soon);
                }
            } else if (other < i) continue;

            // Edges from here against edges from there, each from the end that is nearer. Those that face each other across flat cloth are left to the points.
            for (uint k = 0u; k < edge_count; k++) {
                SheetEdge e = F.edges[edges + k];
                if (e.to == other) continue;
                float3 a = way_to_node(me, F.nodes[e.to]);
                for (uint l = 0u; l < its_edge_count; l++) {
                    SheetEdge g = F.edges[its_edges + l];
                    if (g.to == i || g.to == e.to) continue;
                    float3 c = way_to_node(me, F.nodes[g.to]);
                    float2 s = nearest_on_edges(a, to, c);
                    if (!(s.x > 0.0f && s.x <= 0.5f && s.y > 0.0f && s.y <= 0.5f)) continue;
                    float3 way = a * s.x - to - (c - to) * s.y;
                    float d = length(way);
                    if (d > F.reach) continue;
                    float3 n = way / max(d, 1e-9f);
                    float sharp = edge_stands_out(F, me, e, a, -n);
                    if (sharp < 0.0f) continue;
                    float other_sharp = edge_stands_out(F, o, g, c - to, n);
                    if (other_sharp < 0.0f || sharp + other_sharp < 0.06f) continue;
                    float3 speed = v * (1.0f - s.x) + speed_of(F, side, e.to) * s.x - speed_of(F, side, other) * (1.0f - s.y) - speed_of(F, side, g.to) * s.y;
                    float soon = touch_soon(F, d - thick, speed, n);
                    if (soon < SHEET_SPARE) keep_pair(f, PAIR_EDGES | (dot(cross(a, c - to), way) < 0.0f ? PAIR_BEHIND : 0u), e.to, other, g.to, soon);
                }
            }
        }
    }
    // A point that is inside of a solid leaves it by the nearest way.
    if (inside < outside) keep_pair(f, PAIR_POINT, deep.x, deep.y, deep.z, -inside);

    // Pairs keep what they pushed, and those that went through each other are not forgotten.
    uint count = F.pair_counts[known + i];
    for (uint k = 0u; k < count; k++) {
        SheetPair had = F.pairs[(known + i) * PAIRS_MOST + k];
        uint same = NO_POINT;
        for (uint l = 0u; l < f.count; l++) if ((f.of[l].what & PAIR_KIND) == (had.what & PAIR_KIND) && f.of[l].a == had.a && f.of[l].b == had.b && f.of[l].c == had.c) same = l;
        if (same != NO_POINT) {
            f.of[same].push = had.push;
            f.of[same].drag = had.drag;
            if ((had.what & PAIR_KIND) == PAIR_EDGES) f.of[same].what = had.what;
            continue;
        }
        if (had.a >= F.cloth_points || had.b >= F.cloth_points) continue;
        SheetMeet m = meet_pair(had.what, way_to_node(me, F.nodes[had.a]), way_to_node(me, F.nodes[had.b]), way_to_node(me, F.nodes[had.c]));
        if (m.on == 0u || m.gap >= 0.0f || m.gap < -F.reach) continue;
        uint before = f.count;
        keep_pair(f, had.what, had.a, had.b, had.c, m.gap - F.least_gap);
        if (f.count > before) {
            f.of[before].push = had.push;
            f.of[before].drag = had.drag;
        }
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

// Things that went into each other part at this share of the way in a second, but no faster than so many meters a second.
#define PART_RATE 300.0f
#define PART_FASTEST 0.5f

// Where a point will be moving at the end of the coming turn if all goes on as in the last one.
float3 speed_ahead(FRAME, SheetState s, uint i) { return i < F.cloth_points ? 2.0f * float3(s.v) - float3(F.olds[i]) : float3(s.v); }

// What all pairs do in the coming turn. Each takes away the speed at which its two sides go into each other, and as much of the slipping as friction can. `push.a`
// is the side of the states and of the pairs, as in `sheet_find`, and `push.b` the share of the frame that has passed.
KERNEL_LINE(sheet_touch) {
    uint i = px.x, side = push.a & 1u, half_ = ((push.a >> 1) & 1u) * F.cloth_points, count = F.pair_counts[half_ + i];
    if (count == 0u) return;
    float share = asfloat(push.b), turn = F.dt * float(F.turn);
    SheetPoint p = F.points[i];
    SheetState s = sheet_state(F, side, i, share);
    for (uint k = 0u; k < count; k++) {
        uint slot = (half_ + i) * PAIRS_MOST + k;
        SheetPair t = F.pairs[slot];
        SheetState a = sheet_state(F, side, t.a, share), b = sheet_state(F, side, t.b, share), c = sheet_state(F, side, t.c, share);
        SheetMeet m = meet_pair(t.what, way_to(s, a), way_to(s, b), way_to(s, c));
        uint partner = (t.what & PAIR_KIND) == PAIR_EDGES ? t.b : t.a;
        bool solid = partner >= F.cloth_points;
        SheetPoint q = F.points[partner];
        float light = m.shares.x * m.shares.x * s.light * float(max(s.touched, 1u)) + m.shares.y * m.shares.y * a.light * float(max(a.touched, 1u))
            + m.shares.z * m.shares.z * b.light * float(max(b.touched, 1u)) + m.shares.w * m.shares.w * c.light * float(max(c.touched, 1u));
        float push_ = 0.0f;
        float3 drag = float3(0.0f);
        if (m.on != 0u && light > 0.0f) {
            float gap = m.gap - pair_thickness(F, p, q, solid), heavy = 1.0f / (light * turn);
            float3 v = speed_ahead(F, s, i) * m.shares.x + speed_ahead(F, a, t.a) * m.shares.y + speed_ahead(F, b, t.b) * m.shares.z + speed_ahead(F, c, t.c) * m.shares.w;
            float along = dot(v, m.n), want = gap > 0.0f ? -gap / turn : min(-gap * PART_RATE, PART_FASTEST);
            push_ = max(0.0f, t.push + (want - along) * heavy);
            if (push_ > 0.0f) {
                float grip = solid ? mix(p.slides, p.grips, F.solids[q.owner].rough) : 0.5f * (p.grips + q.grips), most = grip * push_;
                drag = float3(t.drag) - m.n * dot(float3(t.drag), m.n) - (v - m.n * along) * heavy;
                float size = length(drag);
                if (size > most) drag *= most / size;
            }
        }
        F.pairs[slot].push = push_;
        F.pairs[slot].drag = packed_float3(drag);
        if (push_ == 0.0f) continue;
        float3 force = m.n * push_ + drag;
        add_push(F, i, force * m.shares.x);
        if (t.a < F.cloth_points) add_push(F, t.a, force * m.shares.y);
        if (t.b < F.cloth_points) add_push(F, t.b, force * m.shares.z);
        if (t.c < F.cloth_points) add_push(F, t.c, force * m.shares.w);
        if (solid) {
            Anchor o = F.solids[q.owner].anchor;
            add_to_solid(F, q.owner, force * -turn, sheet_way(o.x, o.y, o.z, s.x, s.y, s.z));
        }
    }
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
    for (uint k = 0u; k < p.fans >> 24; k++) {
        SheetFan t = F.fans[(p.fans & 0xffffffu) + k];
        if (t.b < i || t.c < i) continue;
        float3 b = way_to(s, F.states[sheet_side(F, push.c) + t.b]), c = way_to(s, F.states[sheet_side(F, push.c) + t.c]);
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

// Buttons, zips and ties: each closed pair pulls its two places together in the coming turn, in the way of `sheet_touch`, until something pulls harder.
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
        light += sq(shares_a[k]) * s.light * float(max(s.touched, 1u)) + sq(shares_b[k]) * o.light * float(max(o.touched, 1u));
    }
    if (F.sheets[F.points[b.a[0]].owner].state != 0u || F.sheets[F.points[b.b[0]].owner].state != 0u) c.state = c.state;
    else if (c.state != CLASP_OPEN && light > 0.0f) {
        float far_ = length(off), more = far_ - b.gap;
        float3 want = off * (-min(max(more, 0.0f) * PART_RATE, PART_FASTEST) / max(far_, 1e-9f)), pull = float3(c.pull) + (want - v) / (light * turn);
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

// What the triangles of a ring do to the point in its middle: they pull it as far as they are stretched and leaning, and lose some of it by rubbing. When `air` is
// above zero the air that they move through pushes too, with the wind `blows`.
float3 ring_force(FRAME, uint from_, uint ring, SheetState s, SheetTurn t, float air, float3 blows) {
    SheetRing r = F.rings[ring];
    float3 v = s.v, force = float3(0.0f), e[8], w[8];
    // All neighbours are asked for before any of them is needed, which takes the card no longer than asking for one.
    UNROLL for (uint k = 0u; k < 8u; k++) {
        SheetState o = F.states[from_ + r.to[k]];
        e[k] = way_to(s, o);
        w[k] = float3(o.v) - v;
    }
    UNROLL for (uint k = 0u; k < 8u; k++) {
        SheetStiff q = F.stiff[ring * 8u + k];
        uint n = (k + 1u) & 7u;
        float2 kb = q.b, kc = q.c;
        // How the cloth runs through space along its weft and its warp, and how that changes.
        float3 weft = e[k] * kb.x + e[n] * kc.x, warp = e[k] * kb.y + e[n] * kc.y;
        float long_weft = max(length(weft), 1e-6f), long_warp = max(length(warp), 1e-6f);
        weft /= long_weft;
        warp /= long_warp;
        float3 weft_goes = w[k] * kb.x + w[n] * kc.x, warp_goes = w[k] * kb.y + w[n] * kc.y;
        float more_weft = long_weft - 1.0f + t.loss * dot(weft, weft_goes), more_warp = long_warp - 1.0f + t.loss * dot(warp, warp_goes);
        float pull_weft = q.weft * (long_weft < 1.0f ? t.squeezed : 1.0f) * more_weft + q.both * more_warp;
        float pull_warp = q.warp * (long_warp < 1.0f ? t.squeezed : 1.0f) * more_warp + q.both * more_weft;
        float lean = dot(weft, warp);
        float3 lean_weft = (warp - weft * lean) / long_weft, lean_warp = (weft - warp * lean) / long_warp;
        float pull_lean = q.shear * (lean + t.loss * (dot(lean_weft, weft_goes) + dot(lean_warp, warp_goes)));
        force += (weft * pull_weft + lean_weft * pull_lean) * (kb.x + kc.x) + (warp * pull_warp + lean_warp * pull_lean) * (kb.y + kc.y);
        if (air > 0.0f && q.weft > 0.0f) {
            // It pushes along the normal, and a little along the cloth.
            float3 face = cross(e[k], e[n]), wind = blows - (v + (w[k] + w[n]) / 3.0f);
            float size = max(length(face), 1e-20f), hard = length(wind) * air * float(F.turn);
            force += face * (hard * dot(wind, face) / size) * 0.98f + wind * (hard * size * 0.02f);
        }
    }
    return force;
}

// What the folds around a point do to it, and what presses on it.
float3 slow_force(FRAME, uint from_, uint i, SheetState s, SheetPoint p) {
    SheetPush pushed = F.pushes[i];
    float3 force = float3(float(int(pushed.x)), float(int(pushed.y)), float(int(pushed.z))) / PUSH_UNITS;
    uint at = p.bends & 0xffffffu, count = p.bends >> 24;
    for (uint k = 0u; k < count; k += 8u) {
        SheetBend b[8];
        SheetState o[8];
        UNROLL for (uint n = 0u; n < 8u; n++) b[n] = F.bends[at + k + n];
        UNROLL for (uint n = 0u; n < 8u; n++) o[n] = F.states[from_ + b[n].to];
        UNROLL for (uint n = 0u; n < 8u; n++) force += (float3(o[n].v) - float3(s.v)) * b[n].loss - way_to(s, o[n]) * b[n].stiff;
    }
    at = p.creases & 0xffffffu;
    count = p.creases >> 24;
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
// the share of the frame that has passed when it is over, and `push.c` the half of `pulls` for this turn.
//
// Folds, the air and contact are much softer than the threads, so what they do in a whole turn goes in with its first step (Tuckerman, Berne and Martyna 1992,
// "Reversible multiple time scale molecular dynamics").
KERNEL_LINE(sheet_move) {
    uint i = px.x, from_ = sheet_side(F, push.a & 1u), to = F.cloth_points - from_;
    bool first = (push.a & 2u) != 0u, last = (push.a & 4u) != 0u;
    float share = asfloat(push.b), dt = F.dt;
    SheetState s = F.states[from_ + i];
    SheetTurn t = F.at_turn[i];
    float3 force = float3(0.0f), v = s.v, blows = float3(0.0f);
    float air = 0.0f;
    if (first) {
        SheetPoint p = F.points[i];
        t.light = p.light;
        t.loss = p.loss;
        t.squeezed = p.squeezed;
        t.more = p.more;
        t.shapes = F.near_shapes[i];
        t.about = (F.holds[i].grip != 0u ? TURN_HELD : 0u) | (F.sheets[p.owner].state != 0u ? TURN_STILL : 0u);
        F.at_turn[i] = t;
        F.olds[i] = s.v;
        air = p.air;
        blows = F.airs[i];
        s.touched = F.pushes[i].count;
        if ((t.about & TURN_STILL) == 0u) force = slow_force(F, from_, i, s, p) * float(F.turn);
        SheetPush none = { 0u, 0u, 0u, 0u };
        F.pushes[i] = none;
    }
    if ((t.about & TURN_STILL) != 0u) {
        s.v = packed_float3(float3(0.0f));
        F.states[to + i] = s;
        return;
    }
    force += ring_force(F, from_, i, s, t, air, blows);
    for (uint k = 0u; k < t.more >> 24; k++) force += ring_force(F, from_, F.cloth_points + (t.more & 0xffffffu) + k, s, t, air, blows);
    s.light = t.light;
    v += (F.gravity + force * t.light) * dt;

    if (t.shapes != 0u || (t.about & TURN_HELD) != 0u) {
        SheetPoint p = F.points[i];
        SheetInfo sheet = F.sheets[p.owner];
        for (uint near_ = t.shapes; near_ != 0u; near_ >>= 8) {
            SheetSolid b = F.shapes[(near_ & 255u) - 1u];
            SolidMeet m = meet_solid(F, b, sheet, s, share - dt / F.seconds);
            float gap = m.gap - max(0.5f * p.thick, F.least_gap);
            float3 slip = v - m.v;
            float along = dot(slip, m.n), want = gap > 0.0f ? -gap / dt : min(-gap * PART_RATE, PART_FASTEST);
            float push_ = want - along;
            if (push_ <= 0.0f) continue;
            slip -= m.n * along;
            float slides = length(slip), holds = mix(p.slides, p.grips, b.rough) * push_;
            float3 change = m.n * push_ - slip * (slides > holds ? holds / slides : 1.0f);
            v += change;
            if (last) add_to_solid(F, b.number, change * (-float(F.turn) / t.light), from_place(sheet, s, float3(b.now.at)));
        }
        if ((t.about & TURN_HELD) != 0u) hold_point(F, i, sheet, t.light, share, push.c, last, s, v);
    }

    s.v = packed_float3(v);
    s.x += sheet_units(v.x * dt);
    s.y += sheet_units(v.y * dt);
    s.z += sheet_units(v.z * dt);
    F.states[to + i] = s;
}

// The normal of each point: the mean of those of its triangles, by their areas.
KERNEL_LINE(sheet_face) {
    uint i = push.a + px.x, from_ = sheet_side(F, push.b);
    SheetPoint p = F.points[i];
    SheetState s = F.states[from_ + i];
    float3 face = float3(0.0f);
    for (uint k = 0u; k < p.fans >> 24; k++) {
        SheetFan t = F.fans[(p.fans & 0xffffffu) + k];
        face += cross(way_to(s, F.states[from_ + t.b]), way_to(s, F.states[from_ + t.c]));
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
    atomic_most(F.reaches[owner].high_x, high.x);
    atomic_most(F.reaches[owner].high_y, high.y);
    atomic_most(F.reaches[owner].high_z, high.z);
    atomic_most(F.reaches[owner].low_x, low.x);
    atomic_most(F.reaches[owner].low_y, low.y);
    atomic_most(F.reaches[owner].low_z, low.z);
    atomic_most(F.reaches[owner].fast, uint(min(length(float3(s.v)) * 1000.0f, 1e6f)));
    uint grip = F.holds[i].grip;
    if (grip != 0u && grip <= GRIPS_MOST) atomic_add(F.held[grip - 1u], 1u);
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
    s.v = packed_float3(turned_by(sheet.jump, s.v));
    F.states[sheet_side(F, push.b) + i] = s;
    F.olds[i] = s.v;
}
