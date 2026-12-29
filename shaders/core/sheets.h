// What the solver of cloth shares with those who draw sheets, dress bodies and carry solids. `pkg/render/sheets.blood` writes these buffers, and
// `pkg/cloth/types.blood` says what they mean.

// How a vertex of the drawn mesh hangs on its triangle. `shares` has those of the second and the third corner, as 16 bits each from -1 to 1.
// `normal` and `tangent` are directions as `pack_direction` makes them, with x along the weft, y along the warp and z out of the cloth.
struct Wrap { uint a, b, c; uint shares; float out_; uint normal; uint tangent; uint flipped; };

#define SOLID_GROUND 0u
#define SOLID_BALL 1u
#define SOLID_CAPSULE 2u
#define SOLID_BOX 3u
#define SOLID_MESH 4u

// Something that cloth lies on. For those that are round, `size.x` is the radius and `size.y` half of the length, and for a box `size` is half of it and
// `rounded` how round its edges are. The points of a mesh are the `points` ones from `first_point` on in `solid_points`, and its triangles in `solid_triangles`
// have numbers of points in that whole buffer. `there` is 0 for one that cloth passes.
struct SheetSolid {
    Placement now, before;
    packed_float3 size;
    float rounded;
    uint kind;
    // From 0, where cloth slides as on polished metal, to 1, where it grips as on other cloth.
    float rough;
    uint there;
    uint first_point, points, first_triangle, triangles;
    uint pad;
};

// Where the points of all solid meshes are in the world, at the end of this frame and at its start. Those of a mesh that bends come from whoever bends it.
struct SolidPoint { packed_float3 now, before; };

// A point of the solid of a figure before it is bent, and up to four bones that it moves with and their weights, a byte each.
struct SolidRest { packed_float3 p; uint joints, weights; };

// What cloth did to a solid over the last frame: the mean force in newtons, and the mean turning force about its place in newton meters.
struct SolidPush { packed_float3 force, turning; };
