#include "slang/platform.h"
// Let the driver eliminate the branches for other lighting and
// denoising modes without compiling a different module for each.
#ifdef ICHOR_VULKAN
[[vk::constant_id(0)]] const uint lighting_mode = 0u;
#define LIGHTING_MODE \
    uint reserved_light, reserved_denoiser, reserved_packing; \
    static const uint steady_light = lighting_mode & 1u; \
    static const uint denoiser = (lighting_mode >> 1u) & 3u; \
    static const uint packed_guides = (lighting_mode >> 3u) & 1u;
#define CAMERA_OMITS (lighting_mode >> 4u)
#endif
#include "core/types.h"
#include "core/sheets.h"
#include "frame"
#include "slang/core.h"
#include "passes/sky.h"
#include "passes/clouds.h"
#include "passes/lights.h"
#include "passes/changes.h"
#include "passes/spots.h"
#include "passes/facets.h"
#include "passes/figures.h"
#include "passes/copies.h"
#include "passes/wind.h"
#include "passes/reference.h"
#include "passes/primary.h"
#include "passes/caustics.h"
#include "passes/thrown.h"
#include "passes/cache.h"
#include "passes/patches.h"
#include "passes/paths.h"
#include "passes/denoise.h"
#include "passes/lamplight.h"
#include "passes/clean.h"
#include "passes/shade.h"
#include "passes/fog.h"
#include "passes/plumes.h"
#include "passes/shine.h"
#include "passes/steady.h"
#include "passes/learned.h"
#include "passes/record.h"
#include "passes/lens.h"
#include "passes/rain.h"
#include "passes/sparks.h"
#include "passes/bloom.h"
#include "passes/post.h"
#include "passes/interface.h"
#include "passes/seek.h"
