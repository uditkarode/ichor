// DLSS 5 on Windows, where it paints as a part of the engine's own commands, for `pkg/vulkan/dlss5.blood`. `tools/dlss/bridge.cpp`
// takes this in, since NVIDIA's NGX runs both. The names of the values are those of `helper.cpp`, which does the same in Proton.

// NVSDK_NGX_Feature_DLSSNR, which the public headers do not have yet.
static const NVSDK_NGX_Feature NEURAL_RENDERING = (NVSDK_NGX_Feature)18;
// The small network, which takes about half as long as the first one.
static const int SMALL_NETWORK = 2;

#define FUNCTIONS(X) X(vkCreateImage) X(vkDestroyImage) X(vkGetImageMemoryRequirements) X(vkAllocateMemory) X(vkFreeMemory) X(vkBindImageMemory) \
    X(vkCreateImageView) X(vkDestroyImageView) X(vkCmdPipelineBarrier) X(vkCmdClearColorImage) X(vkCmdCopyImage)
#define X(f) static PFN_##f f##_;
FUNCTIONS(X)
#undef X
static VkPhysicalDeviceMemoryProperties kinds;

static void ready_paint(VkInstance instance, VkPhysicalDevice physical, PFN_vkGetInstanceProcAddr of_instance, PFN_vkGetDeviceProcAddr of_device) {
#define X(f) f##_ = (PFN_##f)of_device(card, #f);
    FUNCTIONS(X)
#undef X
    ((PFN_vkGetPhysicalDeviceMemoryProperties)of_instance(instance, "vkGetPhysicalDeviceMemoryProperties"))(physical, &kinds);
}

typedef struct { Image shown; VkDeviceMemory memory; } Own;
typedef struct { NVSDK_NGX_Parameter *with; NVSDK_NGX_Handle *network; Own output, depth; } Painter;

// 0 when it can paint, else NVIDIA's code for why it cannot.
SHOWN int ichor_dlss5_can(void) {
    int there = 0, why = -1;
    if (!NVSDK_NGX_FAILED(NVSDK_NGX_Parameter_GetI(able, "DLSSNR.Available", &there)) && there) return 0;
    NVSDK_NGX_Parameter_GetI(able, "DLSSNR.FeatureInitResult", &why);
    return why ? why : -1;
}

static bool new_own(VkFormat format, unsigned width, unsigned height, Own *out) {
    VkImageCreateInfo c = { VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO };
    c.imageType = VK_IMAGE_TYPE_2D;
    c.format = format;
    c.extent = { width, height, 1 };
    c.mipLevels = c.arrayLayers = 1;
    c.samples = VK_SAMPLE_COUNT_1_BIT;
    c.usage = VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    out->shown = { VK_NULL_HANDLE, VK_NULL_HANDLE, (unsigned)format, width, height, 1 };
    if (vkCreateImage_(card, &c, nullptr, &out->shown.image)) return false;
    VkMemoryRequirements needs;
    vkGetImageMemoryRequirements_(card, out->shown.image, &needs);
    for (uint32_t i = 0; i < kinds.memoryTypeCount && !out->memory; i++) {
        if (!(needs.memoryTypeBits >> i & 1) || !(kinds.memoryTypes[i].propertyFlags & VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)) continue;
        VkMemoryAllocateInfo a = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, nullptr, needs.size, i };
        if (vkAllocateMemory_(card, &a, nullptr, &out->memory)) out->memory = VK_NULL_HANDLE;
    }
    if (!out->memory || vkBindImageMemory_(card, out->shown.image, out->memory, 0)) return false;
    VkImageViewCreateInfo v = { VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO };
    v.image = out->shown.image;
    v.viewType = VK_IMAGE_VIEW_TYPE_2D;
    v.format = format;
    v.subresourceRange = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };
    return !vkCreateImageView_(card, &v, nullptr, &out->shown.view);
}

static void free_own(Own *o) {
    vkDestroyImageView_(card, o->shown.view, nullptr);
    vkDestroyImage_(card, o->shown.image, nullptr);
    vkFreeMemory_(card, o->memory, nullptr);
}

static void after_writes(VkCommandBuffer commands) {
    VkMemoryBarrier m = { VK_STRUCTURE_TYPE_MEMORY_BARRIER, nullptr, VK_ACCESS_MEMORY_WRITE_BIT, VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT };
    vkCmdPipelineBarrier_(commands, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 1, &m, 0, nullptr, 0, nullptr);
}

SHOWN void ichor_dlss5_free(Painter *o) {
    if (o->network) { alive.erase(o->network); NVSDK_NGX_VULKAN_ReleaseFeature(o->network); }
    if (o->with) NVSDK_NGX_VULKAN_DestroyParameters(o->with);
    free_own(&o->output);
    free_own(&o->depth);
    free(o);
}

SHOWN int ichor_dlss5_new(VkCommandBuffer commands, unsigned width, unsigned height, Painter **out) {
    Painter *o = (Painter *)calloc(1, sizeof *o);
    int r = VK_ERROR_OUT_OF_DEVICE_MEMORY;
    if (!new_own(VK_FORMAT_B8G8R8A8_UNORM, width, height, &o->output) || !new_own(VK_FORMAT_R32_SFLOAT, width, height, &o->depth)) goto failed;
    for (Own *i : { &o->output, &o->depth }) {
        VkImageMemoryBarrier b = { VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER, nullptr, 0, VK_ACCESS_MEMORY_WRITE_BIT, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_GENERAL, VK_QUEUE_FAMILY_IGNORED, VK_QUEUE_FAMILY_IGNORED, i->shown.image, { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 } };
        vkCmdPipelineBarrier_(commands, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 0, nullptr, 0, nullptr, 1, &b);
    }
    {
        // The network takes a depth but does not use it.
        VkClearColorValue middle = { { 0.5f, 0, 0, 0 } };
        VkImageSubresourceRange all = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };
        vkCmdClearColorImage_(commands, o->depth.shown.image, VK_IMAGE_LAYOUT_GENERAL, &middle, 1, &all);
        after_writes(commands);
    }
    r = NVSDK_NGX_VULKAN_GetCapabilityParameters(&o->with);
    if (NVSDK_NGX_FAILED(r)) goto failed;
    NVSDK_NGX_Parameter_SetUI(o->with, "CreationNodeMask", 1);
    NVSDK_NGX_Parameter_SetUI(o->with, "VisibilityNodeMask", 1);
    NVSDK_NGX_Parameter_SetUI(o->with, "DLSSNR.Width", width);
    NVSDK_NGX_Parameter_SetUI(o->with, "DLSSNR.Height", height);
    NVSDK_NGX_Parameter_SetI(o->with, "DLSSNR.Hint.Render.Preset", SMALL_NETWORK);
    r = NVSDK_NGX_VULKAN_CreateFeature1(card, commands, NEURAL_RENDERING, o->with, &o->network);
    if (NVSDK_NGX_FAILED(r)) goto failed;
    alive.insert(o->network);
    *out = o;
    return 0;
failed:
    ichor_dlss5_free(o);
    return r;
}

// As `InsideFrame` in `pkg/vulkan/dlss5.blood`.
typedef struct { Image picture, motion; float strength; unsigned reset; } Painted;

static void put_picture(NVSDK_NGX_Parameter *v, const char *name, NVSDK_NGX_Resource_VK *p, unsigned width, unsigned height) {
    char n[64];
    snprintf(n, sizeof n, "DLSSNR.%s", name);
    NVSDK_NGX_Parameter_SetVoidPointer(v, n, p);
    const char *parts[] = { "SubrectBaseX", "SubrectBaseY", "SubrectWidth", "SubrectHeight" };
    unsigned values[] = { 0, 0, width, height };
    for (int i = 0; i < 4; i++) {
        snprintf(n, sizeof n, "DLSSNR.%s%s", name, parts[i]);
        NVSDK_NGX_Parameter_SetUI(v, n, values[i]);
    }
}

// Paints over the picture in its place.
SHOWN int ichor_dlss5_run(VkCommandBuffer commands, Painter *o, const Painted *f) {
    NVSDK_NGX_Resource_VK color = resource(&f->picture), motion = resource(&f->motion), depth = resource(&o->depth.shown), output = resource(&o->output.shown);
    NVSDK_NGX_Parameter *v = o->with;
    put_picture(v, "Color", &color, f->picture.width, f->picture.height);
    put_picture(v, "Output", &output, f->picture.width, f->picture.height);
    put_picture(v, "MVec", &motion, f->motion.width, f->motion.height);
    put_picture(v, "Depth", &depth, f->motion.width, f->motion.height);
    NVSDK_NGX_Parameter_SetF(v, "DLSSNR.MVecScaleX", (float)f->motion.width);
    NVSDK_NGX_Parameter_SetF(v, "DLSSNR.MVecScaleY", (float)f->motion.height);
    NVSDK_NGX_Parameter_SetI(v, "DLSSNR.DepthInverted", 0);
    NVSDK_NGX_Parameter_SetI(v, "DLSSNR.Enabled", 1);
    NVSDK_NGX_Parameter_SetI(v, "DLSSNR.Reset", (int)f->reset);
    NVSDK_NGX_Parameter_SetF(v, "DLSSNR.Intensity", f->strength);
    for (const char *name : { "DLSSNR.LocalToneStrength", "DLSSNR.LocalStructureStrength", "DLSSNR.GlobalToneStrength", "DLSSNR.SkinStructureStrength" }) NVSDK_NGX_Parameter_SetF(v, name, 1.0f);
    NVSDK_NGX_Parameter_SetUI(v, "DLSSNR.Style", 0);
    NVSDK_NGX_Parameter_SetI(v, "DLSSNR.UseAutoMask", 1);
    NVSDK_NGX_Parameter_SetI(v, "DLSSNR.MaskBlendMode", 0);
    NVSDK_NGX_Result r = NVSDK_NGX_VULKAN_EvaluateFeature(commands, o->network, v, nullptr);
    if (NVSDK_NGX_FAILED(r)) return (int)r;
    after_writes(commands);
    VkImageSubresourceLayers whole = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1 };
    VkImageCopy part = { whole, {}, whole, {}, { f->picture.width, f->picture.height, 1 } };
    vkCmdCopyImage_(commands, o->output.shown.image, VK_IMAGE_LAYOUT_GENERAL, f->picture.image, VK_IMAGE_LAYOUT_GENERAL, 1, &part);
    return 0;
}
