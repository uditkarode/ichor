// How many rays each step of a frame sends. `Renderer.prepare_counts` makes the shaders that count, and the others leave it out.

// Looks from the camera and in mirrors, light past leaves, light between surfaces, short looks into corners, light of lamps, and the
// triangles with holes that a shader had to look at. Then rays without a direction or a beginning, which meet every box on their way.
#define COUNT_LOOKS 0u
#define COUNT_SUN 1u
#define COUNT_BOUNCES 2u
#define COUNT_CORNERS 3u
#define COUNT_LAMPS 4u
#define COUNT_HOLES 5u
#define COUNT_BROKEN 6u
// As in `pkg/render/counts.blood`.
#define COUNT_KINDS 7u

#ifdef COUNT_RAYS
// By their bits, since compilers may take it that no number is broken.
bool is_whole(float v) { return (asuint(v) & 0x7f800000u) != 0x7f800000u; }
bool is_broken(float3 v) { return !is_whole(v.x) || !is_whole(v.y) || !is_whole(v.z); }
#define COUNT(kind) atomic_add(F.ray_counts[kind], 1u)
#define COUNT_RAY(kind, origin, dir) { COUNT(kind); if (is_broken(origin) || is_broken(dir) || dot(dir, dir) < 1e-6f) COUNT(COUNT_BROKEN); }
#else
#define COUNT(kind)
#define COUNT_RAY(kind, origin, dir)
#endif
