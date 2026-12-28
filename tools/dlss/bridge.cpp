// What ichor calls of NVIDIA's DLSS, for `pkg/vulkan/dlss.blood`. `tools/fetch_dlss.sh` builds it against NVIDIA's SDK, and
// `tools/windows/build.sh` does for Windows, where DLSS 5 comes with it.
//
// The SDK comes as a static library for C and C++. This makes it a shared one with a few plain functions, which the
// engine opens when it is there.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <set>
#ifdef _WIN32
#include <windows.h>
#endif
#include <vulkan/vulkan.h>
#include "nvsdk_ngx_helpers_vk.h"
#include "nvsdk_ngx_helpers_dlssd_vk.h"
#include "nvsdk_ngx_helpers_dlssg_vk.h"

#ifdef _WIN32
#define SHOWN extern "C" __declspec(dllexport)
#else
#define SHOWN extern "C" __attribute__((visibility("default")))
#endif
// Any name in the form of a UUID. NVIDIA tells engines apart by it.
#define PROJECT "6f1f0c1e-8a3a-4c8e-9c53-1c5a0f7e1d42"

// Where the networks are: that of DLSS 5 has a folder of its own.
static wchar_t folder_[1024], folder_5[1024];
static const wchar_t *folders[2] = { folder_, folder_5 };
static NVSDK_NGX_FeatureCommonInfo common;
static NVSDK_NGX_Parameter *able;
static VkDevice card;
static std::set<NVSDK_NGX_Handle *> alive;

static NVSDK_NGX_FeatureDiscoveryInfo about(const char *folder, NVSDK_NGX_Feature feature) {
    common.PathListInfo.Path = folders;
#ifdef _WIN32
    wchar_t near_[1000];
    mbstowcs(near_, folder, 999);
    GetFullPathNameW(near_, 1000, folder_, nullptr);
    swprintf(folder_5, 1024, L"%ls5", folder_);
    common.PathListInfo.Length = 2;
#else
    mbstowcs(folder_, folder, 1023);
    common.PathListInfo.Length = 1;
#endif
    common.LoggingInfo.MinimumLoggingLevel = NVSDK_NGX_LOGGING_LEVEL_OFF;
    NVSDK_NGX_FeatureDiscoveryInfo d = {};
    d.SDKVersion = NVSDK_NGX_Version_API;
    d.FeatureID = feature;
    d.Identifier.IdentifierType = NVSDK_NGX_Application_Identifier_Type_Project_Id;
    d.Identifier.v.ProjectDesc.ProjectId = PROJECT;
    d.Identifier.v.ProjectDesc.EngineType = NVSDK_NGX_ENGINE_TYPE_CUSTOM;
    d.Identifier.v.ProjectDesc.EngineVersion = "1";
    d.ApplicationDataPath = folder_;
    d.FeatureInfo = &common;
    return d;
}

// The names of the extensions that a feature needs, with a space behind each: those of the instance when `physical` is null,
// and otherwise those of the device. `frames` asks for frame generation in place of Ray Reconstruction. Returns their number,
// or -1.
SHOWN int ichor_dlss_extensions(const char *folder, int frames, VkInstance instance, VkPhysicalDevice physical, char *names, unsigned room) {
    NVSDK_NGX_FeatureDiscoveryInfo d = about(folder, frames ? NVSDK_NGX_Feature_FrameGeneration : NVSDK_NGX_Feature_RayReconstruction);
    VkExtensionProperties *list = nullptr;
    unsigned count = 0, at = 0;
    NVSDK_NGX_Result r = physical ? NVSDK_NGX_VULKAN_GetFeatureDeviceExtensionRequirements(instance, physical, &d, &count, &list)
                                  : NVSDK_NGX_VULKAN_GetFeatureInstanceExtensionRequirements(&d, &count, &list);
    if (NVSDK_NGX_FAILED(r)) return -1;
    names[0] = 0;
    for (unsigned i = 0; i < count; i++) at += snprintf(names + at, at < room ? room - at : 0, "%s ", list[i].extensionName);
    return at < room ? (int)count : -1;
}

// As `DlssImage` in `pkg/vulkan/dlss.blood`.
typedef struct { VkImageView view; VkImage image; unsigned format, width, height, writes; } Image;

static NVSDK_NGX_Resource_VK resource(const Image *i) {
    VkImageSubresourceRange all = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };
    return NVSDK_NGX_Create_ImageView_Resource_VK(i->view, i->image, all, (VkFormat)i->format, i->width, i->height, i->writes != 0);
}

#ifdef _WIN32
#include "../dlss5/inside.h"
#endif

// 0 when Ray Reconstruction can be used, else NVIDIA's code for why it cannot.
SHOWN int ichor_dlss_open(const char *folder, VkInstance instance, VkPhysicalDevice physical, VkDevice device, PFN_vkGetInstanceProcAddr of_instance, PFN_vkGetDeviceProcAddr of_device) {
    about(folder, NVSDK_NGX_Feature_RayReconstruction);
    card = device;
    NVSDK_NGX_Result r = NVSDK_NGX_VULKAN_Init_with_ProjectID(PROJECT, NVSDK_NGX_ENGINE_TYPE_CUSTOM, "1", folder_, instance, physical, device, of_instance, of_device, &common, NVSDK_NGX_Version_API);
    if (NVSDK_NGX_FAILED(r)) return (int)r;
    r = NVSDK_NGX_VULKAN_GetCapabilityParameters(&able);
    if (NVSDK_NGX_FAILED(r)) return (int)r;
#ifdef _WIN32
    ready_paint(instance, physical, of_instance, of_device);
#endif
    int there = 0;
    r = NVSDK_NGX_Parameter_GetI(able, NVSDK_NGX_Parameter_SuperSamplingDenoising_Available, &there);
    if (NVSDK_NGX_FAILED(r)) return (int)r;
    if (there) return 0;
    int why = -1;
    NVSDK_NGX_Parameter_GetI(able, NVSDK_NGX_Parameter_SuperSamplingDenoising_FeatureInitResult, &why);
    return why ? why : -1;
}

// Comes before the device closes, when the card has nothing left to do.
SHOWN void ichor_dlss_close(void) {
    for (NVSDK_NGX_Handle *h : alive) NVSDK_NGX_VULKAN_ReleaseFeature(h);
    NVSDK_NGX_VULKAN_Shutdown1(card);
}

// The SDK keeps the memory of a feature that is gone, unless it is told not to.
static NVSDK_NGX_Result parameters(NVSDK_NGX_Parameter **out) {
    NVSDK_NGX_Result r = NVSDK_NGX_VULKAN_AllocateParameters(out);
    if (!NVSDK_NGX_FAILED(r)) NVSDK_NGX_Parameter_SetI(*out, NVSDK_NGX_Parameter_FreeMemOnReleaseFeature, 1);
    return r;
}

typedef struct { NVSDK_NGX_Parameter *with; NVSDK_NGX_Handle *feature; } Reconstruction;

// The nearest of NVIDIA's modes for a ratio of output to input.
static NVSDK_NGX_PerfQuality_Value mode_of(float ratio) {
    if (ratio < 1.01f) return NVSDK_NGX_PerfQuality_Value_DLAA;
    if (ratio < 1.6f) return NVSDK_NGX_PerfQuality_Value_MaxQuality;
    if (ratio < 1.85f) return NVSDK_NGX_PerfQuality_Value_Balanced;
    if (ratio < 2.5f) return NVSDK_NGX_PerfQuality_Value_MaxPerf;
    return NVSDK_NGX_PerfQuality_Value_UltraPerformance;
}

SHOWN int ichor_rr_new(VkCommandBuffer commands, unsigned width, unsigned height, unsigned out_width, unsigned out_height, Reconstruction **out) {
    Reconstruction *o = (Reconstruction *)calloc(1, sizeof *o);
    NVSDK_NGX_Result r = parameters(&o->with);
    if (NVSDK_NGX_FAILED(r)) { free(o); return (int)r; }
    NVSDK_NGX_DLSSD_Create_Params p = {};
    p.InDenoiseMode = NVSDK_NGX_DLSS_Denoise_Mode_DLUnified;
    p.InRoughnessMode = NVSDK_NGX_DLSS_Roughness_Mode_Unpacked;
    p.InUseHWDepth = NVSDK_NGX_DLSS_Depth_Type_HW;
    p.InWidth = width;
    p.InHeight = height;
    p.InTargetWidth = out_width;
    p.InTargetHeight = out_height;
    p.InPerfQualityValue = mode_of((float)out_width / (float)width);
    p.InFeatureCreateFlags = NVSDK_NGX_DLSS_Feature_Flags_IsHDR | NVSDK_NGX_DLSS_Feature_Flags_MVLowRes | NVSDK_NGX_DLSS_Feature_Flags_DepthInverted;
    r = NGX_VULKAN_CREATE_DLSSD_EXT1(card, commands, 1, 1, &o->feature, o->with, &p);
    if (NVSDK_NGX_FAILED(r)) { NVSDK_NGX_VULKAN_DestroyParameters(o->with); free(o); return (int)r; }
    alive.insert(o->feature);
    *out = o;
    return 0;
}

// As `DlssFrame` in `pkg/vulkan/dlss.blood`.
typedef struct {
    Image color, depth, motion, normal, roughness, diffuse, specular, reach, overlay, exposure, output;
    float jitter[2], motion_scale[2];
    unsigned width, height, reset;
    float ms;
    float world_to_view[16], view_to_clip[16];
} Frame;

SHOWN int ichor_rr_run(VkCommandBuffer commands, Reconstruction *o, const Frame *f) {
    NVSDK_NGX_Resource_VK color = resource(&f->color), depth = resource(&f->depth), motion = resource(&f->motion), normal = resource(&f->normal);
    NVSDK_NGX_Resource_VK roughness = resource(&f->roughness), diffuse = resource(&f->diffuse), specular = resource(&f->specular);
    NVSDK_NGX_Resource_VK reach = resource(&f->reach), overlay = resource(&f->overlay), output = resource(&f->output);
    NVSDK_NGX_VK_DLSSD_Eval_Params p = {};
    p.pInColor = &color;
    p.pInDepth = &depth;
    p.pInMotionVectors = &motion;
    p.pInNormals = &normal;
    p.pInRoughness = &roughness;
    p.pInDiffuseAlbedo = &diffuse;
    p.pInSpecularAlbedo = &specular;
    p.pInSpecularHitDistance = &reach;
    if (f->overlay.image) p.pInTransparencyLayer = &overlay;
    p.pInOutput = &output;
    p.InJitterOffsetX = f->jitter[0];
    p.InJitterOffsetY = f->jitter[1];
    p.InMVScaleX = f->motion_scale[0];
    p.InMVScaleY = f->motion_scale[1];
    p.InRenderSubrectDimensions.Width = f->width;
    p.InRenderSubrectDimensions.Height = f->height;
    p.InReset = (int)f->reset;
    p.InPreExposure = 1.0f;
    p.InExposureScale = 1.0f;
    p.InFrameTimeDeltaInMsec = f->ms;
    p.pInWorldToViewMatrix = (float *)f->world_to_view;
    p.pInViewToClipMatrix = (float *)f->view_to_clip;
    NVSDK_NGX_Result r = NGX_VULKAN_EVALUATE_DLSSD_EXT(commands, o->feature, o->with, &p);
    return NVSDK_NGX_FAILED(r) ? (int)r : 0;
}

// Whether Super Resolution can be used, which enlarges light that is clean already.
SHOWN int ichor_sr_can(void) {
    int there = 0;
    return !NVSDK_NGX_FAILED(NVSDK_NGX_Parameter_GetI(able, NVSDK_NGX_Parameter_SuperSampling_Available, &there)) && there;
}

SHOWN int ichor_sr_new(VkCommandBuffer commands, unsigned width, unsigned height, unsigned out_width, unsigned out_height, Reconstruction **out) {
    Reconstruction *o = (Reconstruction *)calloc(1, sizeof *o);
    NVSDK_NGX_Result r = parameters(&o->with);
    if (NVSDK_NGX_FAILED(r)) { free(o); return (int)r; }
    NVSDK_NGX_DLSS_Create_Params p = {};
    p.Feature = { width, height, out_width, out_height, mode_of((float)out_width / (float)width) };
    p.InFeatureCreateFlags = NVSDK_NGX_DLSS_Feature_Flags_IsHDR | NVSDK_NGX_DLSS_Feature_Flags_MVLowRes | NVSDK_NGX_DLSS_Feature_Flags_DepthInverted;
    r = NGX_VULKAN_CREATE_DLSS_EXT1(card, commands, 1, 1, &o->feature, o->with, &p);
    if (NVSDK_NGX_FAILED(r)) { NVSDK_NGX_VULKAN_DestroyParameters(o->with); free(o); return (int)r; }
    alive.insert(o->feature);
    *out = o;
    return 0;
}

SHOWN int ichor_sr_run(VkCommandBuffer commands, Reconstruction *o, const Frame *f) {
    NVSDK_NGX_Resource_VK color = resource(&f->color), depth = resource(&f->depth), motion = resource(&f->motion), exposure = resource(&f->exposure), output = resource(&f->output);
    NVSDK_NGX_VK_DLSS_Eval_Params p = {};
    p.Feature.pInColor = &color;
    p.Feature.pInOutput = &output;
    p.pInDepth = &depth;
    p.pInMotionVectors = &motion;
    p.pInExposureTexture = &exposure;
    p.InJitterOffsetX = f->jitter[0];
    p.InJitterOffsetY = f->jitter[1];
    p.InMVScaleX = f->motion_scale[0];
    p.InMVScaleY = f->motion_scale[1];
    p.InRenderSubrectDimensions = { f->width, f->height };
    p.InReset = (int)f->reset;
    p.InPreExposure = 1.0f;
    // The texture has an eighth of it, for MetalFX: see `prepare` in `shaders/passes/sky.h`.
    p.InExposureScale = 8.0f;
    NVSDK_NGX_Result r = NGX_VULKAN_EVALUATE_DLSS_EXT(commands, o->feature, o->with, &p);
    return NVSDK_NGX_FAILED(r) ? (int)r : 0;
}

SHOWN void ichor_rr_free(Reconstruction *o) {
    alive.erase(o->feature);
    NVSDK_NGX_VULKAN_ReleaseFeature(o->feature);
    NVSDK_NGX_VULKAN_DestroyParameters(o->with);
    free(o);
}

// How many frames can be made up between two drawn ones, or 0 when none can.
SHOWN int ichor_fg_most(void) {
    int there = 0, most = 1;
    if (NVSDK_NGX_FAILED(NVSDK_NGX_Parameter_GetI(able, NVSDK_NGX_Parameter_FrameGeneration_Available, &there)) || !there) return 0;
    NVSDK_NGX_Parameter_GetI(able, NVSDK_NGX_DLSSG_Parameter_MultiFrameCountMax, &most);
    return most > 0 ? most : 1;
}

typedef struct { NVSDK_NGX_Parameter *with; NVSDK_NGX_Handle *feature; } Generation;

SHOWN int ichor_fg_new(VkCommandBuffer commands, unsigned width, unsigned height, unsigned in_width, unsigned in_height, unsigned format, Generation **out) {
    Generation *o = (Generation *)calloc(1, sizeof *o);
    NVSDK_NGX_Result r = parameters(&o->with);
    if (NVSDK_NGX_FAILED(r)) { free(o); return (int)r; }
    NVSDK_NGX_DLSSG_Create_Params p = { width, height, format, in_width, in_height, false };
    r = NGX_VK_CREATE_DLSSG(commands, 1, 1, &o->feature, o->with, &p);
    if (NVSDK_NGX_FAILED(r)) { NVSDK_NGX_VULKAN_DestroyParameters(o->with); free(o); return (int)r; }
    alive.insert(o->feature);
    *out = o;
    return 0;
}

// As `DlssBetween` in `pkg/vulkan/dlss.blood`. The matrices have no jitter.
typedef struct {
    Image color, depth, motion, output;
    // This is made-up frame `at` of `count`, from 1 on.
    unsigned count, at, width, height, reset;
    float jitter[2];
    float view_to_clip[16], clip_to_view[16], clip_to_before[16], before_to_clip[16];
    float eye[3], up[3], right[3], forward[3];
    float near_, far_, fov, aspect;
} Between;

SHOWN int ichor_fg_run(VkCommandBuffer commands, Generation *o, const Between *f) {
    NVSDK_NGX_Resource_VK color = resource(&f->color), depth = resource(&f->depth), motion = resource(&f->motion), output = resource(&f->output);
    NVSDK_NGX_VK_DLSSG_Eval_Params p = {};
    p.pBackbuffer = &color;
    p.pDepth = &depth;
    p.pMVecs = &motion;
    p.pOutputInterpFrame = &output;
    NVSDK_NGX_DLSSG_Opt_Eval_Params q = {};
    q.multiFrameCount = f->count;
    q.multiFrameIndex = f->at;
    memcpy(q.cameraViewToClip, f->view_to_clip, 64);
    memcpy(q.clipToCameraView, f->clip_to_view, 64);
    for (int i = 0; i < 4; i++) q.clipToLensClip[i][i] = 1.0f;
    memcpy(q.clipToPrevClip, f->clip_to_before, 64);
    memcpy(q.prevClipToClip, f->before_to_clip, 64);
    memcpy(q.jitterOffset, f->jitter, 8);
    // From shares of the picture to pixels of the motion texture.
    q.mvecScale[0] = (float)f->width;
    q.mvecScale[1] = (float)f->height;
    memcpy(q.cameraPos, f->eye, 12);
    memcpy(q.cameraUp, f->up, 12);
    memcpy(q.cameraRight, f->right, 12);
    memcpy(q.cameraFwd, f->forward, 12);
    q.cameraNear = f->near_;
    q.cameraFar = f->far_;
    q.cameraFOV = f->fov;
    q.cameraAspectRatio = f->aspect;
    q.depthInverted = true;
    q.cameraMotionIncluded = true;
    q.reset = f->reset != 0;
    q.mvecsSubrectSize = q.depthSubrectSize = { f->width, f->height };
    q.backbufferSubrectSize = q.outputInterpSubrectSize = { f->color.width, f->color.height };
    NVSDK_NGX_Result r = NGX_VK_EVALUATE_DLSSG(commands, o->feature, o->with, &p, &q);
    return NVSDK_NGX_FAILED(r) ? (int)r : 0;
}

SHOWN void ichor_fg_free(Generation *o) {
    alive.erase(o->feature);
    NVSDK_NGX_VULKAN_ReleaseFeature(o->feature);
    NVSDK_NGX_VULKAN_DestroyParameters(o->with);
    free(o);
}