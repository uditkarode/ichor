// The layout of what the solver of cloth keeps. `pkg/cloth/layout.blood` and `pkg/render/sheets.blood` write it, and `pkg/cloth/types.blood` says what
// the things in it are.

// Places are whole numbers of this many meters, which is 2^-26, so that the way from one point to another has no rounding however far both are from the origin
// of the world. They wrap around every 64 m, and so does the difference of two of them, which is right as long as they are less than 32 m apart.
#define SHEET_UNIT 1.4901161193847656e-8f
#define SHEET_UNITS 67108864.0f

// A place of the world in both ways, close to what is measured from it.
struct Anchor { packed_float3 at; uint x, y, z; };

// A point of cloth or of a solid mesh. `light` is one over its mass, or 0 where nothing moves it. Lists have where they begin in 24 bits and how long they are in
// the upper 8, and those of `bends` come in groups of eight. `owner` is the number of its sheet or solid, and `rank` that of its piece, or SHEET_MIXED between pieces of
// different ones. `more` is about its rings after the first one. `loss` is the force against the speed of a stretch over that against the stretch, and `air` how hard the air
// pushes. `slope`, `hard`, `hard_both` and `hard_shear` are the steps in which SheetStiff counts, and `yields_weft` and `yields_warp` those of the push at which it gives way. Of the
// stiffness there the share `gives` is lost to a stretch that lasts, `eases` times a second. `ties` is the list of the fastenings that hold it.
struct SheetPoint {
    float light;
    uint bends, creases, owner, rank;
    float thick, grips, slides;
    uint more;
    float loss, air, slope, hard, hard_both, hard_shear, yields_weft, yields_warp, gives, eases;
    uint ties;
    float spacing;
};
#define SHEET_MIXED 0xffffu
#define NO_POINT 0xffffffffu

// Eight neighbours that go around a point counterclockwise, seen from the outside. RING_JOINED says that a triangle lies between one and the next. Places that are
// not needed have the point itself. The first rings of all points come first, by their numbers, and then those of `more`.
struct SheetRing { uint to[8]; };
#define RING_JOINED 0x80000000u
#define RING_POINT 0x7fffffffu
// The triangle between a neighbour in a ring and the next one: how the shares of these two change over the bolt, across the warp and along it, and its stiffness
// times its area along the weft and the warp. Each has two numbers of 16 bits. `aslant` has that for `both` in 10 bits, for shear in 12, and in 10 how hard the triangle can push
// back when it is squeezed.
struct SheetStiff { uint b, c, along, aslant; };
// What a point that is in a fold with another one feels of where that is and how it moves.
struct SheetBend { uint to; float stiff, loss; };
// A fold that is not flat at rest pushes its four points along its normal.
struct SheetCrease { uint a, b, c, d; float push; };

// Where a point is and how it moves. `shared` adds up its shares of all that touches it. One that rests has no `light`, and
// less than zero there: one less than what it shared, with the other sign.
struct SheetState { uint x, y, z; float light; packed_float3 v; float shared; };

// What the small steps of a turn have to know of a point: what it hears of its rings, the solids near it, and whether it is held. `meets` has how many
// SheetMeets it keeps, then the skins of solids among them, and then how many of other points it is part of, in 8, 8 and 16 bits. `lasting` is the force that stays as it is for the
// turn, of the air and of stretch that lasts.
struct SheetTurn { float light, loss, slope, hard, hard_both, hard_shear, yields_weft, yields_warp; uint more, shapes, about, bends, creases, ties, meets; packed_float3 lasting; };
#define TURN_HELD 1u
#define TURN_FOLLOWS 2u

// Two things that touch or soon may. The first corner is the point that keeps the pair. PAIR_POINT is that point against the triangle a, b, c. PAIR_EDGES is the
// edge from it to a against the edge from b to c. PAIR_TRIANGLE is its triangle with b and c against the point a. `push` and `drag` are what the pair has to do
// all the time to hold against what lies on it, in newtons, and `stop` is what `sheet_share` had it do beyond that in the last small step, in newton seconds.
struct SheetPair { uint what, a, b, c; float push; packed_float3 drag; float stop; };
#define PAIR_POINT 1u
#define PAIR_EDGES 2u
#define PAIR_TRIANGLE 3u
#define PAIR_KIND 3u
// An edge from the point that keeps it to a that goes through a triangle, whose nearest corners are b and c. `drag` is the way out for the edge, and `push` has how far along it that is
// and the share of c, as 16 bits each.
#define PAIR_CROSSED 0u
// On which side of the triangle the point is, or on which side of the other edge, seen along the cross product.
#define PAIR_BEHIND 4u
// Two edges that have gone past each other at an end: whichever side they are on when they meet again is right.
#define PAIR_LOOSE 8u
#define PAIRS_MOST 16u
// In the counts of what a point meets: it rests in this turn.
#define MEETS_NONE 0x80000000u
#define CROSSES_MOST 2u

// A pair as the small steps of a turn see it. `i` is the point that keeps it. The shares of the other corners add up with that of `i` to 0 between two pieces of cloth, and to
// 1 against a solid, whose corners have the share 0 and the number of `i`. `n` leads from the second thing to the first. A solid is met at the place x, y, z at the
// start of the turn, where it moves with `v`, and `solid` is one more than its number. `what` is that of the pair, with its place among those of the
// point above the lower 8 bits.
struct SheetMeet { uint i, a, b, c; packed_float3 shares; float thick; packed_float3 n; float grip; packed_float3 drag; float push; uint x, y, z; uint solid; packed_float3 v; uint what; float stop; };
// How many pairs of others a point hears of: four times the place of each, and 0 to 2 for whether it is a, b or c in it.
#define HEARS_MOST 128u

// When the next search is due, which the card decides by itself before each turn. A wide search looks for all that could come near a point soon, and is seldom. A narrow one finds
// the pairs among that, and is often. `off` is how far a point is from where its speed would have taken it since the last narrow search, `strays` the same since the last wide one,
// and `slips` how far things that nearly touch slipped along each other in the last turn, all three the most of all points in micrometers. `slid` adds up the slips. The newest
// pairs are in the half `known`. `finds` and `looks` count the searches of this frame, and `stops` is the last round of `sheet_check` that found something. `passed` is how many turns lie between the last two
// narrow searches, and `look` whether the coming one is wide. `found` and `looked` are the turns of the last searches, `since` and `gone` the shares of the frame then. `bales`,
// `bundles` and `nears` are how long the lists of the wide search are, and `corners`, `edges`, `crosses` and `sides` those of the narrow one. `awake` bundles are in the list of those that take
// part, `ready` of them since the last turn that could begin with a search, and `joined` says whether that brought in new ones. The rest is how many groups of threads each part takes, `steps`
// for all that goes over the points in the list in every turn. `stuck` is how many pairs wait for `sheet_zone`, and `zoned` how many points are in zones in this small step.
struct SheetPlan {
    uint off, strays, slips, slid, known, finds, looks, stops, passed, look, found, looked;
    float since, gone;
    uint bales, bundles, nears, corners, edges, crosses, sides;
    uint awake, ready, joined;
    uint sort[3], bundle[3], bale[3], meet_bales[3], meet_bundles[3], meet_points[3], sift[3], cross[3], corner[3], edge[3], side[3], each[3], steps[3];
    uint stuck, zoned;
};
// A point in a zone of `sheet_zone`: one more than the point that its zone goes by, one more than the next point of it, and for that point one more than the first one of the list and what holds
// the zone: 0 for nothing, one more than a pair with a solid, or HELD_POINT and one more than a point that does not give way.
struct SheetZone { uint top, next, first, held; };
#define HELD_POINT 0x80000000u
// So many pairs can wait for that at once, and so many points can be in zones. `F.stuck` has the pairs and then the points.
#define STUCK_MOST 256u
#define ZONED_MOST 4096u
// So many points lie together in a bundle, and so many bundles in a bale. A place that is empty has NO_POINT. The bales have their boxes after those of the bundles.
#define BUNDLE 16u
// How a bundle of cloth lies. `calm` counts the seconds since one of its points went farther than REST_MOVES from its place in `marks`. When that and all that is linked to it stay calm for
// REST_CALM seconds, it `rests`: its points keep their places and all that touches them, and nothing moves them. Only bundles that are `listed` are looked at, those that move and those next to them:
// 1 for one that has just come in, and 2 once its points have been sorted. `called` is 2 for one next to a bundle that has moved lately, and 1 next to one that may move.
struct SheetRest { float calm; uint rests, listed, called; };
struct SheetMark { uint x, y, z; };
#define REST_MOVES 1e-3f
#define REST_CALM 0.5f
// One that goes so far within so many seconds is lively, and has a calm below zero for as long.
#define REST_LIVELY 0.1f
// A box around points, how far it reaches from its middle, how the middle between the slowest and the fastest of them goes along each axis, and how much faster the fastest is.
// `what` has the number of the sheet or the solid above BOX_OWNER bits, and is 0 for an empty box. BOX_LOOKS is for listed cloth and BOX_MOVES for a solid that moves. `rush` is how many millimeters a second something that may come near goes against it.
struct SheetBox { uint x, y, z; packed_float3 half_, v, veer; uint what, rush; };
#define BOX_THERE 1u
#define BOX_LOOKS 2u
#define BOX_SOLID 4u
#define BOX_MOVES 8u
#define BOX_OWNER 4u
struct SheetTwo { uint a, b; };
// Two edges that are near each other. `a` and `b` are the points where they begin, the first one with the spare of the pair above its lower 24 bits. `edges` has their places in the rings
// in 3 bits each, and then the numbers of the two rings of their points in 8 bits each.
struct SheetSides { uint a, b, edges; };
// A pair as it was found, with `SheetPair.what` above the lower 24 bits of `a`, and how soon it touches. PAIR_DEEP is for a point that may be inside of a solid.
struct SheetFind { uint a, b, c; float soon; };
#define PAIR_DEEP 16u
#define FINDS_MOST 128u
// Where a point was and how fast at the last wide search.
struct SheetBase { uint x, y, z; packed_float3 v; };

// A point when it was last looked for pairs. `size` is how far from it those parts of its triangles reach that are nearer to it than to their other corners, or 0 where it is not
// there. `v` is how fast it goes. `flat_` has the normal there in 11 bits for each of two numbers, and above them how far those parts leave the plane through the point, in steps of
// FLAT_STEP meters. `stands` has for each edge of its first ring how far the surface draws back from it, in 4 bits and steps of STAND_STEP, rounded up.
struct SheetNode { uint x, y, z; float size; packed_float3 v; uint flat_, stands; };
#define STAND_STEP 0.005f
#define FLAT_STEP 5e-5f

// `windy` is how much of the wind gets to a sheet. One that is carried off turns by `jump` about the anchor `was`, which gets `jump.at` away from `anchor`,
// and goes faster by `goes`.
struct SheetInfo { Anchor anchor, was; float windy; uint state; uint wearer, order, first, count; Placement jump; packed_float3 goes, hip, knee, front; };
// One of which all has to move again, one that is not there, and one that goes where a solid goes. The last two are not solved.
#define SHEET_WAKES 1u
#define SHEET_AWAY 2u
#define SHEET_FOLLOWS 4u
// With the body solid above the low byte, for points bound in the fitted pose.
#define SHEET_WORN 8u
#define SHEET_FITTED 16u
#define SHEET_SLIDING 32u
#define SHEET_GRIPPED 64u
// A triangle and the distances along its tangent, bitangent and normal at fitting.
// For a shared hem, a/b are the hips, c/d the knees, and the three distances
// are the rest offset from the midpoint of the hips. hips is the fitting height.
struct SheetCling { uint a, b, c; float second, third, high; uint d; float hips; };

// How a vertex of the drawn mesh hangs on its triangle. `shares` has those of the second and the third corner, as 16 bits each from -1 to 1.
// `normal` and `tangent` are directions as `pack_direction` makes them, with z out of the cloth, x along the weft and y square to both. The tangent has the side of
// the bitangent as `Vertex` does. `weft` has how much of the ways from the first corner to the two others makes up the way of the weft.
// `beside` is how far it is from its spot along x and y, as 16 bits each from -1 to 1 times `WRAP_BESIDE` meters.
#define WRAP_BESIDE 0.064f
struct Wrap { uint a, b, c; uint shares; float out_; uint normal, tangent; uint weft; uint beside; };

#define SOLID_GROUND 0u
#define SOLID_BALL 1u
#define SOLID_CAPSULE 2u
#define SOLID_BOX 3u
#define SOLID_MESH 4u

// Something that cloth lies on, where it is at the end of a frame and at its start. For those that are round, `size.x` is the radius and `size.y` half of the length, and for a
// box `size` is half of it and `rounded` how round its edges are. The points of a mesh are the `points` ones from `first_point` on in `solid_points`, and
// `anchor` is near them.
struct SheetSolid {
    Placement now, before;
    Anchor anchor;
    packed_float3 size;
    float rounded;
    uint kind;
    // From 0, where cloth slides as on polished metal, to 1, where it grips as on other cloth.
    float rough;
    // 0 for one that cloth passes.
    uint there;
    uint first_point, points;
    uint number;
};

// Where the points of all solid meshes are in the world, at the end of this frame and at its start. Those of a mesh that bends come from whoever bends it.
struct SolidPoint { packed_float3 now, before; };

// A point of the solid of a figure before it is bent, and up to four bones that it moves with and their weights, a byte each.
struct SolidRest { packed_float3 p; uint joints, weights; };

// What cloth does to a solid, added up over a frame in steps of `1 / SUM_UNITS` newton seconds, and that times meters about its place.
struct SolidSum { uint x, y, z, turn_x, turn_y, turn_z; };
#define SUM_UNITS 67108864.0f
// What a point did to a solid in this frame, or in the last one before it came to rest: one more than the number of the solid, or 0, and newton seconds.
struct SheetLean { uint solid; packed_float3 push; };
// How far a sheet reaches from its anchor, each number as large as it gets, and how fast its fastest point is, in millimeters and millimeters a second. `awake` counts its bundles that move.
struct SheetReach { uint high_x, high_y, high_z, low_x, low_y, low_z, fast, awake, bad, stir; };
#define REACH_MIDDLE 65536.0f

// What holds points: fingers, a nail or a pointer, the world for pins, or a solid. `most` is its strength in newtons and `size` that of the fingers. For those that
// look for cloth, `from_` is a place in the world and `way` a direction.
struct SheetGrip { Placement now, before; float most, size; uint kind; packed_float3 from_, way; float reach; };
#define GRIP_NONE 0u
#define GRIP_HOLDS 1u
#define GRIP_NEAR 2u
#define GRIP_RAY 3u
#define GRIPS_MOST 64u
// `F.held` has how many points each grip holds, and after them what `SheetSearches` tells, in this order.
#define HELD_FAST GRIPS_MOST
#define HELD_FINDS (GRIPS_MOST + 1u)
#define HELD_LOOKS (GRIPS_MOST + 2u)
#define HELD_NEARS (GRIPS_MOST + 3u)
#define HELD_PAIRS (GRIPS_MOST + 4u)
#define HELD_MOST_PAIRS (GRIPS_MOST + 5u)
#define HELD_MOST_FINDS (GRIPS_MOST + 6u)
#define HELD_MOST_HEARD (GRIPS_MOST + 7u)
#define HELD_CROSSED (GRIPS_MOST + 8u)
#define HELD_STOPPED (GRIPS_MOST + 9u)
#define HELD_STUCK (GRIPS_MOST + 10u)
#define HELD_ZONES (GRIPS_MOST + 11u)
#define HELD_LARGEST (GRIPS_MOST + 12u)
#define HELD_TRIES (GRIPS_MOST + 13u)
#define HELD_WORK (GRIPS_MOST + 14u)
#define HELD_DRAWN (GRIPS_MOST + 15u)
#define HELD_LEAPS (GRIPS_MOST + 16u)
#define HELD_LOST (GRIPS_MOST + 17u)
// The lists that can be full, in the order of `SHEET_LISTS`.
#define LIST_BUNDLES 0u
#define LIST_NEARS 1u
#define LIST_PICKS 2u
#define LIST_SIDES 5u
#define LIST_FINDS 6u
#define LIST_CROSSES 7u
#define LIST_PAIRS 8u
#define LIST_HEARS 9u
#define LIST_SHAPES 10u
#define LIST_STUCK 11u
// What a grip has found: how near that is, whether someone wrote it down, the sheet or NO_POINT, where it is in the space of the grip, and how far from there
// it holds points.
struct SheetCatch { uint near_, told, sheet; packed_float3 at; float size; };
// How a point is held: one more than the number of its grip or 0, where in the space of that, at the end of a frame and at its start, and the place from which it
// slips away when it gets too far.
struct SheetHold { uint grip; packed_float3 now, before, from_; };
// A point that the processor wants held at a given place, or for `here` where it is.
struct SheetAsk { uint point, grip, here; packed_float3 now, before; };

// Two places on cloth that are at most `gap` apart while they are closed, and the newtons that open them. Each point has a list of those that hold it: six times the number of the button,
// and 0 to 2 for a corner of the first place or 3 to 5 for one of the second.
struct SheetButton { uint a[3], b[3]; packed_float3 shares_a, shares_b; float gap, most; };
// With how many newtons a thread pulls all the time, what the processor asked for last, an odd number for closed ones and another one each time, and whether it `holds` in this turn.
struct SheetClasp { float pull; uint asked, state, holds; };
#define CLASP_OPEN 0u
#define CLASP_CLOSES 1u
#define CLASP_CLOSED 2u
