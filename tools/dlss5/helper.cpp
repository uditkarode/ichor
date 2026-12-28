// Runs DLSS 5 for the engine on Linux, where NVIDIA has no version of it: a program for Windows that Proton starts.
//
// ichor_dlss5.exe SOCKET MEMORY WIDTH HEIGHT
//
// It paints one picture for every `Ask` until the socket closes. `tools/dlss5/host.cpp` is the other end.
#define VK_NO_PROTOTYPES
#include <winsock2.h>
#include <afunix.h>
#include <windows.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <vulkan/vulkan.h>
#include "nvsdk_ngx_defs.h"
#include "nvsdk_ngx_defs_vk.h"
#include "talk.h"

static SOCKET line = INVALID_SOCKET;

static void answer(int code, float ms, const char *what) {
    Answer a = { code, ms, {} };
    snprintf(a.what, sizeof a.what, "%s", what);
    send(line, (const char *)&a, sizeof a, 0);
}

// Tells the engine what went wrong and ends.
static void must(bool ok, const char *what, int code = -1) {
    if (ok) return;
    answer(code ? code : -1, 0, what);
    ExitProcess(1);
}

// NVSDK_NGX_Parameter as Microsoft's compiler lays it out, where overloads of one name stand in reverse order.
struct Values {
    struct Table {
        void (*set_pointer)(Values *, const char *, void *);
        void *other[2];
        void (*set_int)(Values *, const char *, int);
        void (*set_uint)(Values *, const char *, unsigned);
        void (*set_double)(Values *, const char *, double);
        void (*set_float)(Values *, const char *, float);
        void (*set_long)(Values *, const char *, unsigned long long);
        void *getters[3];
        int (*get_int)(const Values *, const char *, int *);
    };
    const Table *t;
    void put(const char *name, void *v) { t->set_pointer(this, name, v); }
    void put(const char *name, int v) { t->set_int(this, name, v); }
    void put(const char *name, unsigned v) { t->set_uint(this, name, v); }
    void put(const char *name, float v) { t->set_float(this, name, v); }
    int get(const char *name, int otherwise) { t->get_int(this, name, &otherwise); return otherwise; }
};

#define FUNCTIONS(X) X(vkEnumeratePhysicalDevices) X(vkGetPhysicalDeviceProperties) X(vkGetPhysicalDeviceMemoryProperties) X(vkEnumerateDeviceExtensionProperties) \
    X(vkCreateDevice) X(vkGetDeviceQueue) X(vkCreateCommandPool) X(vkAllocateCommandBuffers) X(vkResetCommandBuffer) X(vkBeginCommandBuffer) X(vkEndCommandBuffer) \
    X(vkCreateFence) X(vkResetFences) X(vkWaitForFences) X(vkQueueSubmit) X(vkCreateImage) X(vkGetImageMemoryRequirements) X(vkBindImageMemory) X(vkCreateImageView) \
    X(vkAllocateMemory) X(vkCreateBuffer) X(vkBindBufferMemory) X(vkGetMemoryHostPointerPropertiesEXT) X(vkCmdPipelineBarrier) X(vkCmdCopyBufferToImage) \
    X(vkCmdCopyImageToBuffer) X(vkCmdClearColorImage) X(vkCreateQueryPool) X(vkCmdResetQueryPool) X(vkCmdWriteTimestamp) X(vkGetQueryPoolResults)
#define X(f) static PFN_##f f;
FUNCTIONS(X)
#undef X

static VkPhysicalDevice card;
static VkDevice device;
static VkQueue queue;
static VkCommandBuffer commands;
static VkFence done;
static const VkImageSubresourceRange ALL = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 };

static void open_card(VkInstance instance) {
    VkPhysicalDevice cards[16];
    VkPhysicalDeviceProperties about;
    uint32_t n = 16;
    vkEnumeratePhysicalDevices(instance, &n, cards);
    for (uint32_t i = 0; i < n && !card; i++) {
        vkGetPhysicalDeviceProperties(cards[i], &about);
        if (about.vendorID == 0x10de) card = cards[i];
    }
    must(card, "Proton shows no NVIDIA card");
    vkEnumerateDeviceExtensionProperties(card, nullptr, &n, nullptr);
    std::vector<VkExtensionProperties> have(n);
    vkEnumerateDeviceExtensionProperties(card, nullptr, &n, have.data());
    std::vector<const char *> use;
    for (const char *e : { "VK_EXT_external_memory_host", "VK_NVX_binary_import", "VK_NVX_image_view_handle", "VK_KHR_push_descriptor" }) {
        bool there = false;
        for (auto &x : have) there |= !strcmp(x.extensionName, e);
        must(there, e);
        use.push_back(e);
    }
    VkPhysicalDeviceVulkan13Features f13 = { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES };
    f13.synchronization2 = f13.maintenance4 = VK_TRUE;
    VkPhysicalDeviceVulkan12Features f12 = { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES, &f13 };
    f12.bufferDeviceAddress = f12.timelineSemaphore = f12.shaderFloat16 = f12.shaderInt8 = f12.descriptorIndexing = f12.runtimeDescriptorArray = VK_TRUE;
    VkPhysicalDeviceFeatures2 f = { VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2, &f12 };
    f.features.shaderInt16 = f.features.shaderInt64 = f.features.shaderStorageImageWriteWithoutFormat = f.features.shaderStorageImageReadWithoutFormat = VK_TRUE;
    float first = 1;
    VkDeviceQueueCreateInfo q = { VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, nullptr, 0, 0, 1, &first };
    VkDeviceCreateInfo d = { VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, &f };
    d.queueCreateInfoCount = 1;
    d.pQueueCreateInfos = &q;
    d.enabledExtensionCount = (uint32_t)use.size();
    d.ppEnabledExtensionNames = use.data();
    int r = vkCreateDevice(card, &d, nullptr, &device);
    must(!r, "the graphics card does not open in Proton", r);
    vkGetDeviceQueue(device, 0, 0, &queue);
    VkCommandPoolCreateInfo p = { VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, nullptr, VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, 0 };
    VkCommandPool pool;
    vkCreateCommandPool(device, &p, nullptr, &pool);
    VkCommandBufferAllocateInfo a = { VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, nullptr, pool, VK_COMMAND_BUFFER_LEVEL_PRIMARY, 1 };
    vkAllocateCommandBuffers(device, &a, &commands);
    VkFenceCreateInfo fence = { VK_STRUCTURE_TYPE_FENCE_CREATE_INFO };
    vkCreateFence(device, &fence, nullptr, &done);
}

static uint32_t memory_kind(uint32_t bits, uint32_t wanted) {
    VkPhysicalDeviceMemoryProperties m;
    vkGetPhysicalDeviceMemoryProperties(card, &m);
    for (uint32_t i = 0; i < m.memoryTypeCount; i++) if ((bits >> i & 1) && (m.memoryTypes[i].propertyFlags & wanted) == wanted) return i;
    must(false, "the graphics card has no fitting memory");
    return 0;
}

static NVSDK_NGX_Resource_VK new_picture(VkFormat format, uint32_t width, uint32_t height, bool written) {
    VkImageCreateInfo c = { VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO };
    c.imageType = VK_IMAGE_TYPE_2D;
    c.format = format;
    c.extent = { width, height, 1 };
    c.mipLevels = c.arrayLayers = 1;
    c.samples = VK_SAMPLE_COUNT_1_BIT;
    c.usage = VK_IMAGE_USAGE_SAMPLED_BIT | VK_IMAGE_USAGE_STORAGE_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT | VK_IMAGE_USAGE_TRANSFER_DST_BIT;
    VkImage image;
    must(!vkCreateImage(device, &c, nullptr, &image), "no room for a picture");
    VkMemoryRequirements needs;
    vkGetImageMemoryRequirements(device, image, &needs);
    VkMemoryAllocateInfo a = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, nullptr, needs.size, memory_kind(needs.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT) };
    VkDeviceMemory memory;
    must(!vkAllocateMemory(device, &a, nullptr, &memory) && !vkBindImageMemory(device, image, memory, 0), "no room for a picture");
    VkImageViewCreateInfo v = { VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO };
    v.image = image;
    v.viewType = VK_IMAGE_VIEW_TYPE_2D;
    v.format = format;
    v.subresourceRange = ALL;
    VkImageView view;
    must(!vkCreateImageView(device, &v, nullptr, &view), "no view of a picture");
    NVSDK_NGX_Resource_VK out = {};
    out.Resource.ImageViewInfo = { view, image, ALL, format, width, height };
    out.Type = NVSDK_NGX_RESOURCE_VK_TYPE_VK_IMAGEVIEW;
    out.ReadWrite = written;
    return out;
}

// The memory that the engine shares, as a buffer.
static VkBuffer open_memory(const char *path, uint64_t bytes) {
    HANDLE file = CreateFileA(path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
    HANDLE map = CreateFileMappingA(file, nullptr, PAGE_READWRITE, 0, 0, nullptr);
    void *at = map ? MapViewOfFile(map, FILE_MAP_ALL_ACCESS, 0, 0, bytes) : nullptr;
    must(at, "the memory for the pictures does not open");
    const auto kind = VK_EXTERNAL_MEMORY_HANDLE_TYPE_HOST_ALLOCATION_BIT_EXT;
    VkMemoryHostPointerPropertiesEXT can = { VK_STRUCTURE_TYPE_MEMORY_HOST_POINTER_PROPERTIES_EXT };
    int r = vkGetMemoryHostPointerPropertiesEXT(device, kind, at, &can);
    must(!r, "the graphics card cannot use the memory for the pictures", r);
    VkImportMemoryHostPointerInfoEXT import = { VK_STRUCTURE_TYPE_IMPORT_MEMORY_HOST_POINTER_INFO_EXT, nullptr, kind, at };
    VkMemoryAllocateInfo a = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, &import, bytes, memory_kind(can.memoryTypeBits, 0) };
    VkDeviceMemory memory;
    r = vkAllocateMemory(device, &a, nullptr, &memory);
    must(!r, "the graphics card does not take the memory for the pictures", r);
    VkExternalMemoryBufferCreateInfo from = { VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_BUFFER_CREATE_INFO, nullptr, kind };
    VkBufferCreateInfo c = { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, &from };
    c.size = bytes;
    c.usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
    VkBuffer buffer;
    must(!vkCreateBuffer(device, &c, nullptr, &buffer) && !vkBindBufferMemory(device, buffer, memory, 0), "no buffer for the pictures");
    return buffer;
}

static void begin() {
    VkCommandBufferBeginInfo b = { VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
    vkResetCommandBuffer(commands, 0);
    vkBeginCommandBuffer(commands, &b);
}

static void run() {
    VkSubmitInfo s = { VK_STRUCTURE_TYPE_SUBMIT_INFO };
    s.commandBufferCount = 1;
    s.pCommandBuffers = &commands;
    vkEndCommandBuffer(commands);
    vkResetFences(device, 1, &done);
    int r = vkQueueSubmit(queue, 1, &s, done);
    if (!r) r = vkWaitForFences(device, 1, &done, VK_TRUE, UINT64_MAX);
    must(!r, "the graphics card stopped", r);
}

static void barrier() {
    VkMemoryBarrier m = { VK_STRUCTURE_TYPE_MEMORY_BARRIER, nullptr, VK_ACCESS_MEMORY_WRITE_BIT, VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT };
    vkCmdPipelineBarrier(commands, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 1, &m, 0, nullptr, 0, nullptr);
}

static VkBufferImageCopy part(uint64_t at, uint32_t width, uint32_t height) { return { at, 0, 0, { VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1 }, {}, { width, height, 1 } }; }

// NVIDIA's driver comes with the part that finds and starts such networks.
struct Ngx {
    int (*init)(unsigned long long, const wchar_t *, VkInstance, VkPhysicalDevice, VkDevice, int, const NVSDK_NGX_FeatureCommonInfo *);
    int (*parameters)(Values **);
    int (*create)(VkDevice, VkCommandBuffer, int, Values *, NVSDK_NGX_Handle **);
    int (*evaluate)(VkCommandBuffer, const NVSDK_NGX_Handle *, const Values *, void *);
};

static Ngx open_ngx() {
    HMODULE m = LoadLibraryA("nvngx.dll");
    must(m, "the driver has no nvngx.dll for Proton");
    Ngx x;
    x.init = (decltype(x.init))GetProcAddress(m, "NVSDK_NGX_VULKAN_Init_Ext");
    x.parameters = (decltype(x.parameters))GetProcAddress(m, "NVSDK_NGX_VULKAN_GetCapabilityParameters");
    x.create = (decltype(x.create))GetProcAddress(m, "NVSDK_NGX_VULKAN_CreateFeature1");
    x.evaluate = (decltype(x.evaluate))GetProcAddress(m, "NVSDK_NGX_VULKAN_EvaluateFeature");
    must(x.init && x.parameters && x.create && x.evaluate, "the driver's nvngx.dll is of another kind");
    return x;
}

// NVSDK_NGX_Feature_DLSSNR, which the public headers do not have yet.
static const int NEURAL_RENDERING = 18;
// The small network, which takes about half as long as the first one.
static const int SMALL = 2;

static void put_picture(Values *v, const char *name, NVSDK_NGX_Resource_VK *p, uint32_t width, uint32_t height) {
    std::string n = std::string("DLSSNR.") + name;
    v->put(n.c_str(), (void *)p);
    v->put((n + "SubrectBaseX").c_str(), 0u);
    v->put((n + "SubrectBaseY").c_str(), 0u);
    v->put((n + "SubrectWidth").c_str(), width);
    v->put((n + "SubrectHeight").c_str(), height);
}

int main(int count, char **arg) {
    WSADATA started;
    WSAStartup(MAKEWORD(2, 2), &started);
    if (count < 5) return 2;
    sockaddr_un to = { AF_UNIX };
    snprintf(to.sun_path, sizeof to.sun_path, "%s", arg[1]);
    line = socket(AF_UNIX, SOCK_STREAM, 0);
    if (connect(line, (sockaddr *)&to, sizeof to)) return 3;
    uint32_t width = atoi(arg[3]), height = atoi(arg[4]);

    HMODULE vulkan = LoadLibraryA("vulkan-1.dll");
    must(vulkan, "there is no Vulkan in Proton");
    auto get = (PFN_vkGetInstanceProcAddr)GetProcAddress(vulkan, "vkGetInstanceProcAddr");
    VkApplicationInfo app = { VK_STRUCTURE_TYPE_APPLICATION_INFO };
    app.apiVersion = VK_API_VERSION_1_3;
    VkInstanceCreateInfo c = { VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO };
    c.pApplicationInfo = &app;
    VkInstance instance;
    int r = ((PFN_vkCreateInstance)get(nullptr, "vkCreateInstance"))(&c, nullptr, &instance);
    must(!r, "Vulkan does not start in Proton", r);
#define X(f) f = (PFN_##f)get(instance, #f); must(f, #f);
    FUNCTIONS(X)
#undef X
    open_card(instance);

    Ngx ngx = open_ngx();
    wchar_t here[MAX_PATH];
    GetModuleFileNameW(nullptr, here, MAX_PATH);
    *wcsrchr(here, L'\\') = 0;
    const wchar_t *folders[1] = { here };
    NVSDK_NGX_FeatureCommonInfo info = {};
    info.PathListInfo = { folders, 1 };
    r = ngx.init(231313132, here, instance, card, device, NVSDK_NGX_Version_API, &info);
    must(r == 1, "NVIDIA's NGX does not start", r);
    Values *v;
    r = ngx.parameters(&v);
    must(r == 1, "NVIDIA's NGX does not answer", r);
    must(v->get("DLSSNR.Available", 0), "this graphics card or driver has no DLSS 5", v->get("DLSSNR.FeatureInitResult", -1));

    uint64_t bytes = picture_bytes(width, height);
    VkBuffer shared = open_memory(arg[2], bytes * 3);
    NVSDK_NGX_Resource_VK color = new_picture(VK_FORMAT_B8G8R8A8_UNORM, width, height, false), output = new_picture(VK_FORMAT_B8G8R8A8_UNORM, width, height, true);
    NVSDK_NGX_Resource_VK motion = new_picture(VK_FORMAT_R16G16_SFLOAT, width, height, false), depth = new_picture(VK_FORMAT_R32_SFLOAT, width, height, false);
    VkImage pictures[] = { color.Resource.ImageViewInfo.Image, output.Resource.ImageViewInfo.Image, motion.Resource.ImageViewInfo.Image, depth.Resource.ImageViewInfo.Image };
    VkQueryPoolCreateInfo q = { VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO, nullptr, 0, VK_QUERY_TYPE_TIMESTAMP, 2 };
    VkQueryPool stamps;
    vkCreateQueryPool(device, &q, nullptr, &stamps);
    VkPhysicalDeviceProperties about;
    vkGetPhysicalDeviceProperties(card, &about);

    begin();
    for (VkImage i : pictures) {
        VkImageMemoryBarrier b = { VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER, nullptr, 0, VK_ACCESS_MEMORY_WRITE_BIT, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_GENERAL, VK_QUEUE_FAMILY_IGNORED, VK_QUEUE_FAMILY_IGNORED, i, ALL };
        vkCmdPipelineBarrier(commands, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 0, nullptr, 0, nullptr, 1, &b);
    }
    // The network takes a depth but does not use it.
    VkClearColorValue middle = { { 0.5f, 0, 0, 0 } };
    vkCmdClearColorImage(commands, pictures[3], VK_IMAGE_LAYOUT_GENERAL, &middle, 1, &ALL);
    barrier();
    v->put("CreationNodeMask", 1u);
    v->put("VisibilityNodeMask", 1u);
    v->put("DLSSNR.Width", width);
    v->put("DLSSNR.Height", height);
    v->put("DLSSNR.Hint.Render.Preset", SMALL);
    NVSDK_NGX_Handle *network = nullptr;
    r = ngx.create(device, commands, NEURAL_RENDERING, v, &network);
    must(r == 1, "DLSS 5 does not start at this size", r);
    run();
    answer(0, 0, "ready");

    Ask ask;
    while (recv(line, (char *)&ask, sizeof ask, MSG_WAITALL) == sizeof ask) {
        put_picture(v, "Color", &color, width, height);
        put_picture(v, "Output", &output, width, height);
        put_picture(v, "MVec", &motion, ask.motion_width, ask.motion_height);
        put_picture(v, "Depth", &depth, ask.motion_width, ask.motion_height);
        v->put("DLSSNR.MVecScaleX", ask.motion_scale[0]);
        v->put("DLSSNR.MVecScaleY", ask.motion_scale[1]);
        v->put("DLSSNR.DepthInverted", 0);
        v->put("DLSSNR.Enabled", 1);
        v->put("DLSSNR.Reset", (int)ask.reset);
        v->put("DLSSNR.Intensity", ask.strength);
        for (const char *name : { "DLSSNR.LocalToneStrength", "DLSSNR.LocalStructureStrength", "DLSSNR.GlobalToneStrength", "DLSSNR.SkinStructureStrength" }) v->put(name, 1.0f);
        v->put("DLSSNR.Style", 0u);
        v->put("DLSSNR.UseAutoMask", 1);
        v->put("DLSSNR.MaskBlendMode", 0);
        begin();
        vkCmdResetQueryPool(commands, stamps, 0, 2);
        vkCmdWriteTimestamp(commands, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, stamps, 0);
        VkBufferImageCopy whole = part(0, width, height), moved = part(bytes, ask.motion_width, ask.motion_height), painted = part(bytes * 2, width, height);
        vkCmdCopyBufferToImage(commands, shared, pictures[0], VK_IMAGE_LAYOUT_GENERAL, 1, &whole);
        vkCmdCopyBufferToImage(commands, shared, pictures[2], VK_IMAGE_LAYOUT_GENERAL, 1, &moved);
        barrier();
        r = ngx.evaluate(commands, network, v, nullptr);
        must(r == 1, "DLSS 5 does not paint", r);
        barrier();
        vkCmdCopyImageToBuffer(commands, pictures[1], VK_IMAGE_LAYOUT_GENERAL, shared, 1, &painted);
        barrier();
        vkCmdWriteTimestamp(commands, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, stamps, 1);
        run();
        uint64_t times[2] = {};
        vkGetQueryPoolResults(device, stamps, 0, 2, sizeof times, times, 8, VK_QUERY_RESULT_64_BIT);
        answer(0, (float)((times[1] - times[0]) * about.limits.timestampPeriod / 1e6), "");
    }
    ExitProcess(0);
}
