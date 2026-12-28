// The network of `passes/learned.h` for cards with cores for products of matrices, `matrices` in `pkg/vulkan/abilities.blood`.
// `pkg/render/products.blood` lists the layers and turns the weights to the order that is read here.
//
// A map has all numbers of a pixel next to each other and a border of zeros around it. So a run of pixels is a matrix with
// a row for each, and three pixels side by side are a longer row that begins one pixel earlier. A layer is then the product of
// such rows with its weights, once for each of the three lines that it looks at. A group of threads makes one tile, and
// does its products together.
//
// These shaders are a module of their own, since the matrices bring another memory model for all of it.
#include "slang/platform.h"
#undef KERNEL_GROUP
#define KERNEL_GROUP(name, w, h) void name##_at(FRAME, Push push, uint2 px)
#include "core/types.h"
#include "frame"
#include "core/math.h"
#include "core/wear.h"
#include "core/leaf.h"
#include "core/hair.h"
#include "core/brdf.h"
#include "core/fine.h"
#include "core/holes.h"
#include "core/rain.h"
#include "core/land.h"
#include "core/water.h"
#include "core/scene.h"
#include "core/lights.h"
#include "slang/trace.h"
#include "core/camera.h"
#include "core/lamps.h"
#include "core/reuse.h"
#include "passes/denoise.h"
#include "passes/learned.h"

using namespace linalg;
typealias In<let M : int, let N : int> = CoopMat<half, MemoryScope.Workgroup, M, N, CoopMatMatrixUse.MatrixA>;
typealias By<let M : int, let N : int> = CoopMat<half, MemoryScope.Workgroup, M, N, CoopMatMatrixUse.MatrixB>;
typealias Sum<let M : int, let N : int> = CoopMat<half, MemoryScope.Workgroup, M, N, CoopMatMatrixUse.MatrixAccumulator>;
#define ROWS CoopMatMatrixLayout.RowMajor

// Every group has so many threads, since the card takes other sizes of matrices for other numbers.
#define THREADS 64
// Tiles are so wide and at most so high. The lines of a map are padded to whole tiles, and so is their number.
#define RUN 32
#define RUNS 4
uint row_at(uint map, int2 size, int numbers, int2 q) { return map + uint(((q.y + 1) * ((size.x + RUN - 1) / RUN * RUN + 2) + q.x + 1) * numbers); }

// Nothing below zero comes out of a layer, and zeros where its map has no pixel. The rows are for pixels `step` apart.
struct Clip : IFunc<half, uint, uint, half> {
    int left, step;
    half operator()(uint row, uint number, half v) { return int(row) * step < left ? max(v, half(0.0f)) : half(0.0f); }
};
Clip clip_to(int2 size, int2 first, int step) {
    Clip c;
    c.left = first.y < size.y ? size.x - first.x : 0;
    c.step = step;
    return c;
}

// As `LAYER`. The weights begin with the biases, and `push.a` is where in halves.
void look<let FROM : int, let TO : int, let STRIDE : int, let HIGH : int>(FRAME, Push push, int2 tile) {
    int2 size = level_size(F, push.d), size_from = level_size(F, push.d - uint(STRIDE - 1)), first = tile * int2(RUN, HIGH);
    half* weights = (half*)F.weights;
    half* maps = (half*)F.maps;
    let bias = Sum<RUN, TO>.Load<ROWS>(weights, push.a, 0u);
    Sum<RUN, TO> sum[HIGH];
    By<3 * FROM, TO> by[3];
    UNROLL for (int r = 0; r < HIGH; r++) sum[r] = bias;
    UNROLL for (int t = 0; t < 3; t++) by[t] = By<3 * FROM, TO>.Load<ROWS>(weights, push.a + uint((1 + t * 3 * FROM) * TO), uint(TO));
    UNROLL for (int j = 0; j < (HIGH - 1) * STRIDE + 3; j++) {
        let x = In<RUN, 3 * FROM>.Load<ROWS>(maps, row_at(push.b, size_from, FROM, first * STRIDE + int2(-1, j - 1)), uint(FROM * STRIDE));
        UNROLL for (int r = 0; r < HIGH; r++) {
            int t = j - r * STRIDE;
            if (t >= 0 && t < 3) sum[r] = coopMatMulAdd<half, false>(x, by[t], sum[r]);
        }
    }
    UNROLL for (int r = 0; r < HIGH; r++) {
        int2 q = first + int2(0, r);
        sum[r].MapElement(clip_to(size, q, 1)).Store<ROWS>(maps, row_at(push.c, size, TO, q), uint(TO));
    }
}

// As `RISE`. A tile has half as many pixels of the smaller layer along each side.
void rise<let FROM : int, let TO : int>(FRAME, Push push, int2 tile) {
    int2 size = level_size(F, push.d), size_from = level_size(F, push.d + 1u), first = tile * int2(RUN, RUNS) / 2;
    half* weights = (half*)F.weights;
    half* maps = (half*)F.maps;
    let bias = Sum<RUN / 2, TO>.Load<ROWS>(weights, push.a, 0u);
    let by = By<FROM, TO>.Load<ROWS>(weights, push.a + uint(TO), uint(TO));
    UNROLL for (int r = 0; r < RUNS / 2; r++) {
        int2 from = first + int2(0, r);
        let sum = coopMatMulAdd<half, false>(In<RUN / 2, FROM>.Load<ROWS>(maps, row_at(push.b, size_from, FROM, from), uint(FROM)), by, bias);
        UNROLL for (int p = 0; p < 4; p++) {
            int2 q = from * 2 + int2(p & 1, p >> 1);
            uint at = row_at(push.c, size, TO, q);
            (sum + Sum<RUN / 2, TO>.Load<ROWS>(maps, at, uint(TO * 2))).MapElement(clip_to(size, q, 2)).Store<ROWS>(maps, at, uint(TO * 2));
        }
    }
}

#define TILE(name, what) \
[shader("compute")] [numthreads(THREADS, 1, 1)] void name(uint3 id : SV_GroupID) { \
    Push push = { constants.a, constants.b, constants.c, constants.d }; \
    what(the_frame, push, int2(id.xy)); \
}
TILE(learn_32_32, (look<32, 32, 1, 4>))
TILE(learn_32_48, (look<32, 48, 2, 4>))
TILE(learn_48_48, (look<48, 48, 1, 4>))
TILE(learn_48_64, (look<48, 64, 2, 2>))
TILE(learn_64_64, (look<64, 64, 1, 2>))
TILE(learn_64_80, (look<64, 80, 2, 2>))
TILE(learn_80_80, (look<80, 80, 1, 2>))
TILE(rise_80_64, (rise<80, 64>))
TILE(rise_64_48, (rise<64, 48>))
TILE(rise_48_32, (rise<48, 32>))

// The first layer together with `learn_tell`, and the last one with `learn_heed`. What goes in and what comes out is large, and
// stays in the memory of the group. A thread does the four traced pixels that fold into one of the network.
#define FOLD_RUN 16
#define FOLD_RUNS 4
#define FOLDED (4 * TOLD + KEPT)
#define UNFOLDED (4 * SAID + KEPT)
groupshared half4 notes[THREADS * FOLDED];

// `push.a` is where the weights are, `push.b` where those of the guides are, in groups of four, and `push.c` the map that it writes.
[shader("compute")] [numthreads(THREADS, 1, 1)]
void learn_first(uint3 tile : SV_GroupID, uint index : SV_GroupIndex) {
    ConstantBuffer<Frame> F = the_frame;
    int2 size = level_size(F, 0u), first = int2(tile.xy) * int2(FOLD_RUN, FOLD_RUNS), here = first + int2(int(index) % FOLD_RUN, int(index) / FOLD_RUN);
    if (any(first >= size)) return;
    uint to = index * uint(FOLDED);
    if (all(here < size)) {
        GuideWeights guides = guide_weights(F, constants.b);
        // Stored after all else is read, which is faster.
        half4 alike[8];
        UNROLL for (uint p = 0u; p < 4u; p++) {
            // At an odd edge the last pixels count twice.
            Told told = tell(F, min(uint2(here) * 2u + uint2(p & 1u, p >> 1u), uint2(F.size) - 1u), guides);
            UNROLL for (int i = 0; i < TOLD; i++) notes[to + p * uint(TOLD) + uint(i)] = told.pixel[i];
            alike[p * 2u] = told.alike[0];
            alike[p * 2u + 1u] = told.alike[1];
        }
        Kept kept = kept_at(F, size, here);
        UNROLL for (uint p = 0u; p < 4u; p++) {
            uint2 px = uint2(here) * 2u + uint2(p & 1u, p >> 1u);
            if (any(px >= uint2(F.size))) continue;
            UNROLL for (uint o = 0u; o < 2u; o++) store_half4(F.alike, pixel_index(F, px) * 2u + o, alike[p * 2u + o]);
        }
        UNROLL for (int i = 0; i < KEPT; i++) notes[to + uint(4 * TOLD + i)] = kept.all[i];
    }
    GroupMemoryBarrierWithGroupSync();
    half* weights = (half*)F.weights;
    let bias = Sum<FOLD_RUN, 32>.Load<ROWS>(weights, constants.a, 0u);
    let by = By<FOLDED * 4, 32>.Load<ROWS>(weights, constants.a + 32u, 32u);
    UNROLL for (int r = 0; r < FOLD_RUNS; r++) {
        int2 q = first + int2(0, r);
        let x = In<FOLD_RUN, FOLDED * 4>.Load<ROWS>(notes, uint(r * FOLD_RUN * FOLDED), uint(FOLDED));
        coopMatMulAdd<half, false>(x, by, bias).MapElement(clip_to(size, q, 1)).Store<ROWS>((half*)F.maps, row_at(constants.c, size, 32, q), 32u);
    }
}

// `push.a` is where the weights are, and `push.b` the map that it reads.
[shader("compute")] [numthreads(THREADS, 1, 1)]
void learn_last(uint3 tile : SV_GroupID, uint index : SV_GroupIndex) {
    ConstantBuffer<Frame> F = the_frame;
    int2 size = level_size(F, 0u), first = int2(tile.xy) * int2(FOLD_RUN, FOLD_RUNS), here = first + int2(int(index) % FOLD_RUN, int(index) / FOLD_RUN);
    if (any(first >= size)) return;
    half* weights = (half*)F.weights;
    let bias = Sum<FOLD_RUN, UNFOLDED * 4>.Load<ROWS>(weights, constants.a, 0u);
    let by = By<32, UNFOLDED * 4>.Load<ROWS>(weights, constants.a + uint(UNFOLDED * 4), uint(UNFOLDED * 4));
    UNROLL for (int r = 0; r < FOLD_RUNS; r++) {
        let x = In<FOLD_RUN, 32>.Load<ROWS>((half*)F.maps, row_at(constants.b, size, 32, first + int2(0, r)), 32u);
        coopMatMulAdd<half, false>(x, by, bias).Store<ROWS>(notes, uint(r * FOLD_RUN * UNFOLDED), uint(UNFOLDED));
    }
    GroupMemoryBarrierWithGroupSync();
    if (any(here >= size)) return;
    uint from = index * uint(UNFOLDED);
    UNROLL for (int i = 0; i < KEPT; i++) store_half4(F.kept, map_place(0u, size, i, here), to_keep(notes[from + uint(i)]));
    for (uint p = 0u; p < 4u; p++) {
        uint2 px = uint2(here) * 2u + uint2(p & 1u, p >> 1u);
        if (any(px >= uint2(F.size))) continue;
        Said said;
        UNROLL for (int i = 0; i < SAID; i++) said.pixel[i] = notes[from + uint(KEPT + i) + p * uint(SAID)];
        heed(F, px, said);
    }
}

// Clears `push.a` halves. Each thread takes as many as `CLEARED` in `pkg/render/products.blood`.
[shader("compute")] [numthreads(64, 1, 1)]
void clear_maps(uint3 id : SV_DispatchThreadID) {
    for (uint i = id.x * 64u; i < min((id.x + 1u) * 64u, constants.a / 4u); i++) store_half4(the_frame.maps, i, half4(0.0f));
}
