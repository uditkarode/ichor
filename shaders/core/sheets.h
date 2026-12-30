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
// stiffness there the share `gives` is lost to a stretch that lasts, `eases` times a second.
struct SheetPoint {
    float light;
    uint bends, creases, owner, rank;
    float thick, grips, slides;
    uint more;
    float loss, air, slope, hard, hard_both, hard_shear, yields_weft, yields_warp, gives, eases;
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

// Where a point is and how it moves. `shared` adds up its shares of all that touches it.
struct SheetState { uint x, y, z; float light; packed_float3 v; float shared; };

// What the small steps of a turn have to know of a point: what it hears of its rings, the solids near it, and whether it is held or asleep. `meets` has how many
// SheetMeets it keeps, then the skins of solids among them, and then how many of other points it is part of, in 8, 8 and 16 bits. `lasting` is the force that stays as it is for the
// turn, of the air and of stretch that lasts.
struct SheetTurn { float light, loss, slope, hard, hard_both, hard_shear, yields_weft, yields_warp; uint more, shapes, about, bends, meets; packed_float3 lasting; };
#define TURN_HELD 1u
#define TURN_STILL 2u
#define TURN_FOLLOWS 4u

// What fastenings do to a point in the coming turn, in steps of `1 / PUSH_UNITS` newtons.
struct SheetPush { uint x, y, z, count; };
#define PUSH_UNITS 16777216.0f

// Two things that touch or soon may. The first corner is the point that keeps the pair. PAIR_POINT is that point against the triangle a, b, c. PAIR_EDGES is the
// edge from it to a against the edge from b to c. PAIR_TRIANGLE is its triangle with b and c against the point a. `push` and `drag` are what the pair has to do
// all the time to hold against what lies on it, in newtons.
struct SheetPair { uint what, a, b, c; float push; packed_float3 drag; };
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
#define PAIRS_MOST 12u
#define CROSSES_MOST 2u

// A pair as the small steps of a turn see it. `i` is the point that keeps it. The shares of the other corners add up with that of `i` to 0 between two pieces of cloth, and to
// 1 against a solid, whose corners have the share 0 and the number of `i`. `n` leads from the second thing to the first. A solid is met at the place x, y, z at the
// start of the turn, where it moves with `v`, and `solid` is one more than its number. `about` is `SheetPair.what`.
struct SheetMeet { uint i, a, b, c; packed_float3 shares; float thick; packed_float3 n; float grip; packed_float3 drag; float push; uint x, y, z; uint solid; packed_float3 v; uint what; };
// How many pairs of others a point hears of.
#define HEARS_MOST 32u

// When the next search is due, which the card decides by itself before each turn. A wide search looks through the grid for what could come near a point soon, and is seldom. A
// narrow one finds the pairs among that, and is often. `off` is how far a point is from where its speed would have taken it since the last narrow search, `strays` the same since
// the last wide one, and `slips` how far things that nearly touch slipped along each other in the last turn, all three the most of all points in micrometers. `slid` adds up the slips.
// The newest pairs are in the half `known`. `finds` and `looks` count the searches of this frame, `crowd` is the most that one point had near it, `passed` how many turns lie
// between the last two narrow searches, and `look` whether the coming one is wide. `found` and `looked` are the turns of the last searches, `since` and `gone` the shares of the
// frame then. `widest` has the largest size of a point for each size of cells, in hundredths of a millimeter. The rest is how many groups of threads each part takes.
// Cells are 1/64 m wide for the smallest points and twice as wide for each next size.
#define SHEET_SIZES 4u
struct SheetPlan {
    uint off, strays, slips, slid, known, finds, looks, crowd, passed, look, found, looked;
    float since, gone;
    uint widest[SHEET_SIZES];
    uint clear[3], sort[3], gather[3], each[3];
};
// The most that a point keeps in mind between two wide searches.
#define NEARS_MOST 64u
// How fast things go in a cube of 1/16 m, the fastest each way along each axis, in tenths of a millimeter a second above -FLOW_LEAST. 0 where nothing is.
struct SheetFlow { uint up_x, up_y, up_z, down_x, down_y, down_z; };
#define FLOW_LEAST 200.0f
#define FLOWS 8192u
// Where a point was and how fast at the last wide search.
struct SheetBase { uint x, y, z; packed_float3 v; };

// A point in the grid, and the next one in the same cell in its lower 24 bits. The upper ones have how far from the point those parts of its triangles reach that are
// nearer to it than to their other corners, in quarters of a millimeter.
// `v` is how fast it goes. `flat_` has the normal there in 11 bits for each of two numbers, and above them how far those parts leave the plane through the point, in steps of
// FLAT_STEP meters.
struct SheetNode { uint x, y, z, next; packed_float3 v; uint flat_; };
#define FLAT_STEP 5e-5f
#define NODE_LAST 0xffffffu

// `windy` is how much of the wind gets to a sheet. One that is carried off turns by `jump` about the anchor `was`, which gets `jump.at` away from `anchor`,
// and goes faster by `goes`.
struct SheetInfo { Anchor anchor, was; float windy; uint state; uint wearer, order, first, count; Placement jump; packed_float3 goes; };
// One that sleeps, one that is not there, and one that goes where a solid goes. None of them is solved.
#define SHEET_STILL 1u
#define SHEET_AWAY 2u
#define SHEET_FOLLOWS 4u
// Where a point of cloth that follows a solid is on it: the shares of the second and the third corner of a triangle, and how high above it.
struct SheetCling { uint a, b, c; float second, third, high; };

// How a vertex of the drawn mesh hangs on its triangle. `shares` has those of the second and the third corner, as 16 bits each from -1 to 1.
// `normal` and `tangent` are directions as `pack_direction` makes them, with z out of the cloth, x along the weft and y square to both. The tangent has the side of
// the bitangent as `Vertex` does. `weft` has how much of the ways from the first corner to the two others makes up the way of the weft.
struct Wrap { uint a, b, c; uint shares; float out_; uint normal, tangent; uint weft; };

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

// What cloth does to a solid, added up over a frame in steps of `1 / SUM_UNITS` newton seconds, and that times meters about its place.
struct SolidSum { uint x, y, z, turn_x, turn_y, turn_z; };
#define SUM_UNITS 67108864.0f
// What a point did to a solid in this frame, or in the last one before it fell asleep: one more than the number of the solid, or 0, and newton seconds.
struct SheetLean { uint solid; packed_float3 push; };
// How far a sheet reaches from its anchor, each number as large as it gets, and how fast its fastest point is, in millimeters and millimeters a second.
struct SheetReach { uint high_x, high_y, high_z, low_x, low_y, low_z, fast, spare; };
#define REACH_MIDDLE 65536.0f

// What holds points: fingers, a nail or a pointer, the world for pins, or a solid. `most` is its strength in newtons and `size` that of the fingers. For those that
// look for cloth, `from_` is a place in the world and `way` a direction.
struct SheetGrip { Placement now, before; float most, size; uint kind; packed_float3 from_, way; float reach; };
#define GRIP_NONE 0u
#define GRIP_HOLDS 1u
#define GRIP_NEAR 2u
#define GRIP_RAY 3u
#define GRIPS_MOST 64u
// What a grip has found: how near that is, whether someone wrote it down, the sheet or NO_POINT, where it is in the space of the grip, and how far from there
// it holds points.
struct SheetCatch { uint near_, told, sheet; packed_float3 at; float size; };
// How a point is held: one more than the number of its grip or 0, where in the space of that, at the end of a frame and at its start, and the place from which it
// slips away when it gets too far.
struct SheetHold { uint grip; packed_float3 now, before, from_; };
// A point that the processor wants held at a given place, or for `here` where it is.
struct SheetAsk { uint point, grip, here; packed_float3 now, before; };

// Two places on cloth that are at most `gap` apart while they are closed, and the newtons that open them.
struct SheetButton { uint a[3], b[3]; packed_float3 shares_a, shares_b; float gap, most; };
// How hard they pull and what the processor asked for last: an odd number for closed ones, another one each time.
struct SheetClasp { packed_float3 pull; uint asked, state; };
#define CLASP_OPEN 0u
#define CLASP_CLOSES 1u
#define CLASP_CLOSED 2u
