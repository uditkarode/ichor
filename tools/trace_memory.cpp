// Optional Vulkan layer for check_tracing.py. Each headless run creates one
// instance and one device. Count the driver's actual allocation sizes, which
// include its padding, even when VK_EXT_memory_budget is unavailable.
#include <vulkan/vk_layer.h>

#include <algorithm>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <unordered_map>

namespace {
VkInstance instance;
PFN_vkGetInstanceProcAddr nextInstance;
PFN_vkGetDeviceProcAddr nextDevice;
PFN_vkAllocateMemory allocateMemory;
PFN_vkFreeMemory freeMemory;
PFN_vkMapMemory mapMemory;
PFN_vkUnmapMemory unmapMemory;
PFN_vkCmdClearColorImage clearImage;
PFN_vkCmdFillBuffer fillBuffer;
PFN_vkCmdPushDescriptorSetKHR pushDescriptors;
PFN_vkCmdPushConstants pushConstants;
PFN_vkCmdCopyBuffer copyBuffer;
PFN_vkCmdBuildAccelerationStructuresKHR buildStructures;
PFN_vkQueueSubmit queueSubmit;
PFN_vkCreateComputePipelines makePipelines;
PFN_vkDeviceWaitIdle waitIdle;
PFN_vkDestroyDevice destroyDevice;

std::mutex mutex;
std::unordered_map<VkDeviceMemory, uint64_t> sizes;
uint64_t live, peak, allocations, waits, submits, cleared, filled, poisoned;
uint64_t bufferCopies, copiedBytes, sceneBuilds, sceneUpdates, meshBuilds, meshUpdates;
uint64_t triangles16, triangles32, pipelineCount, frameWrites, pushes;
VkPhysicalDeviceMemoryProperties heaps;
bool poison;

template<class T>
T* links(const void* head, VkStructureType kind) {
    auto p = static_cast<T*>(const_cast<void*>(head));
    while (p && (p->sType != kind || p->function != VK_LAYER_LINK_INFO))
        p = static_cast<T*>(const_cast<void*>(p->pNext));
    return p;
}

VkResult VKAPI_CALL createInstance(const VkInstanceCreateInfo* info, const VkAllocationCallbacks* a, VkInstance* out) {
    auto chain = links<VkLayerInstanceCreateInfo>(info->pNext, VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO);
    if (!chain || !chain->u.pLayerInfo) return VK_ERROR_INITIALIZATION_FAILED;
    nextInstance = chain->u.pLayerInfo->pfnNextGetInstanceProcAddr;
    chain->u.pLayerInfo = chain->u.pLayerInfo->pNext;
    auto create = reinterpret_cast<PFN_vkCreateInstance>(nextInstance(nullptr, "vkCreateInstance"));
    VkResult r = create(info, a, out);
    if (r == VK_SUCCESS) instance = *out;
    return r;
}

VkResult VKAPI_CALL createDevice(VkPhysicalDevice card, const VkDeviceCreateInfo* info,
                                 const VkAllocationCallbacks* a, VkDevice* out) {
    auto chain = links<VkLayerDeviceCreateInfo>(info->pNext, VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO);
    if (!chain || !chain->u.pLayerInfo) return VK_ERROR_INITIALIZATION_FAILED;
    auto get = chain->u.pLayerInfo->pfnNextGetInstanceProcAddr;
    nextDevice = chain->u.pLayerInfo->pfnNextGetDeviceProcAddr;
    chain->u.pLayerInfo = chain->u.pLayerInfo->pNext;
    auto create = reinterpret_cast<PFN_vkCreateDevice>(get(instance, "vkCreateDevice"));
    VkResult r = create(card, info, a, out);
    if (r != VK_SUCCESS) return r;
    allocateMemory = reinterpret_cast<PFN_vkAllocateMemory>(nextDevice(*out, "vkAllocateMemory"));
    freeMemory = reinterpret_cast<PFN_vkFreeMemory>(nextDevice(*out, "vkFreeMemory"));
    clearImage = reinterpret_cast<PFN_vkCmdClearColorImage>(nextDevice(*out, "vkCmdClearColorImage"));
    fillBuffer = reinterpret_cast<PFN_vkCmdFillBuffer>(nextDevice(*out, "vkCmdFillBuffer"));
    copyBuffer = reinterpret_cast<PFN_vkCmdCopyBuffer>(nextDevice(*out, "vkCmdCopyBuffer"));
    buildStructures = reinterpret_cast<PFN_vkCmdBuildAccelerationStructuresKHR>(
        nextDevice(*out, "vkCmdBuildAccelerationStructuresKHR"));
    poison = std::getenv("ICHOR_TRACE_POISON") != nullptr;
    if (poison) {
        auto properties = reinterpret_cast<PFN_vkGetPhysicalDeviceMemoryProperties>(
            get(instance, "vkGetPhysicalDeviceMemoryProperties"));
        properties(card, &heaps);
        mapMemory = reinterpret_cast<PFN_vkMapMemory>(nextDevice(*out, "vkMapMemory"));
        unmapMemory = reinterpret_cast<PFN_vkUnmapMemory>(nextDevice(*out, "vkUnmapMemory"));
    }
    pushDescriptors = reinterpret_cast<PFN_vkCmdPushDescriptorSetKHR>(nextDevice(*out, "vkCmdPushDescriptorSetKHR"));
    pushConstants = reinterpret_cast<PFN_vkCmdPushConstants>(nextDevice(*out, "vkCmdPushConstants"));
    makePipelines = reinterpret_cast<PFN_vkCreateComputePipelines>(nextDevice(*out, "vkCreateComputePipelines"));
    queueSubmit = reinterpret_cast<PFN_vkQueueSubmit>(nextDevice(*out, "vkQueueSubmit"));
    waitIdle = reinterpret_cast<PFN_vkDeviceWaitIdle>(nextDevice(*out, "vkDeviceWaitIdle"));
    destroyDevice = reinterpret_cast<PFN_vkDestroyDevice>(nextDevice(*out, "vkDestroyDevice"));
    return r;
}

VkResult VKAPI_CALL allocate(VkDevice device, const VkMemoryAllocateInfo* info,
                             const VkAllocationCallbacks* a, VkDeviceMemory* out) {
    VkResult r = allocateMemory(device, info, a, out);
    if (r == VK_SUCCESS) {
        // Lavapipe exposes coherent memory even for device-local buffers.
        // Write before binding, so all the engine's normal uploads still run.
        bool changed = false;
        constexpr auto writable = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
        if (poison && (heaps.memoryTypes[info->memoryTypeIndex].propertyFlags & writable) == writable) {
            void* bytes = nullptr;
            if (mapMemory(device, *out, 0, VK_WHOLE_SIZE, 0, &bytes) == VK_SUCCESS) {
                std::memset(bytes, 0x45, info->allocationSize);
                unmapMemory(device, *out);
                changed = true;
            }
        }
        std::lock_guard lock(mutex);
        ++allocations;
        if (changed) ++poisoned;
        sizes[*out] = info->allocationSize;
        live += info->allocationSize;
        peak = std::max(peak, live);
    }
    return r;
}

void VKAPI_CALL release(VkDevice device, VkDeviceMemory memory, const VkAllocationCallbacks* a) {
    {
        std::lock_guard lock(mutex);
        auto it = sizes.find(memory);
        if (it != sizes.end()) {
            live -= it->second;
            sizes.erase(it);
        }
    }
    freeMemory(device, memory, a);
}

void VKAPI_CALL clear(VkCommandBuffer commands, VkImage image, VkImageLayout layout,
                      const VkClearColorValue* color, uint32_t n, const VkImageSubresourceRange* ranges) {
    { std::lock_guard lock(mutex); ++cleared; }
    clearImage(commands, image, layout, color, n, ranges);
}

void VKAPI_CALL descriptors(VkCommandBuffer commands, VkPipelineBindPoint point, VkPipelineLayout layout,
                            uint32_t set, uint32_t n, const VkWriteDescriptorSet* writes) {
    // Set 2 holds the frame block shared by the steps of a pass.
    if (point == VK_PIPELINE_BIND_POINT_COMPUTE && set == 2) {
        std::lock_guard lock(mutex);
        frameWrites += n;
    }
    pushDescriptors(commands, point, layout, set, n, writes);
}

void VKAPI_CALL constants(VkCommandBuffer commands, VkPipelineLayout layout, VkShaderStageFlags stages,
                          uint32_t at, uint32_t size, const void* values) {
    { std::lock_guard lock(mutex); ++pushes; }
    pushConstants(commands, layout, stages, at, size, values);
}

void VKAPI_CALL fill(VkCommandBuffer commands, VkBuffer buffer, VkDeviceSize at, VkDeviceSize size, uint32_t value) {
    { std::lock_guard lock(mutex); ++filled; }
    fillBuffer(commands, buffer, at, size, value);
}

void VKAPI_CALL copy(VkCommandBuffer commands, VkBuffer src, VkBuffer dst, uint32_t n, const VkBufferCopy* regions) {
    {
        std::lock_guard lock(mutex);
        ++bufferCopies;
        for (uint32_t i = 0; i < n; ++i) copiedBytes += regions[i].size;
    }
    copyBuffer(commands, src, dst, n, regions);
}

void VKAPI_CALL build(VkCommandBuffer commands, uint32_t n, const VkAccelerationStructureBuildGeometryInfoKHR* info,
                      const VkAccelerationStructureBuildRangeInfoKHR* const* ranges) {
    {
        std::lock_guard lock(mutex);
        for (uint32_t i = 0; i < n; ++i) {
            bool update = info[i].mode == VK_BUILD_ACCELERATION_STRUCTURE_MODE_UPDATE_KHR;
            if (info[i].type == VK_ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR) {
                if (update) ++sceneUpdates;
                else ++sceneBuilds;
            } else {
                if (update) { ++meshUpdates; continue; }
                ++meshBuilds;
                for (uint32_t j = 0; j < info[i].geometryCount; ++j) {
                    const auto& g = info[i].pGeometries ? info[i].pGeometries[j] : *info[i].ppGeometries[j];
                    if (g.geometryType != VK_GEOMETRY_TYPE_TRIANGLES_KHR) continue;
                    auto type = g.geometry.triangles.indexType;
                    if (type == VK_INDEX_TYPE_UINT16) triangles16 += ranges[i][j].primitiveCount;
                    if (type == VK_INDEX_TYPE_UINT32) triangles32 += ranges[i][j].primitiveCount;
                }
            }
        }
    }
    buildStructures(commands, n, info, ranges);
}

VkResult VKAPI_CALL submit(VkQueue queue, uint32_t n, const VkSubmitInfo* info, VkFence fence) {
    { std::lock_guard lock(mutex); ++submits; }
    return queueSubmit(queue, n, info, fence);
}

VkResult VKAPI_CALL pipelines(VkDevice device, VkPipelineCache cache, uint32_t n,
                              const VkComputePipelineCreateInfo* info, const VkAllocationCallbacks* a,
                              VkPipeline* out) {
    VkResult result = makePipelines(device, cache, n, info, a, out);
    if (result == VK_SUCCESS) { std::lock_guard lock(mutex); pipelineCount += n; }
    return result;
}

VkResult VKAPI_CALL wait(VkDevice device) {
    { std::lock_guard lock(mutex); ++waits; }
    return waitIdle(device);
}

void VKAPI_CALL close(VkDevice device, const VkAllocationCallbacks* a) {
    if (auto path = std::getenv("ICHOR_TRACE_MEMORY")) {
        if (auto file = std::fopen(path, "w")) {
            std::fprintf(file, "{\"allocations\": %" PRIu64 ", \"peak_bytes\": %" PRIu64
                         ", \"live_at_close\": %zu, \"bytes_at_close\": %" PRIu64
                         ", \"device_waits\": %" PRIu64 ", \"queue_submits\": %" PRIu64
                         ", \"image_clears\": %" PRIu64 ", \"buffer_fills\": %" PRIu64
                         ", \"buffer_copies\": %" PRIu64 ", \"copied_bytes\": %" PRIu64
                         ", \"scene_builds\": %" PRIu64 ", \"scene_updates\": %" PRIu64
                         ", \"mesh_builds\": %" PRIu64 ", \"mesh_updates\": %" PRIu64
                         ", \"triangles16\": %" PRIu64 ", \"triangles32\": %" PRIu64
                         ", \"frame_writes\": %" PRIu64 ", \"pushes\": %" PRIu64
                         ", \"pipelines\": %" PRIu64 ", \"poisoned\": %" PRIu64 "}\n",
                         allocations, peak, sizes.size(), live, waits, submits, cleared, filled,
                         bufferCopies, copiedBytes, sceneBuilds, sceneUpdates, meshBuilds, meshUpdates,
                         triangles16, triangles32, frameWrites, pushes, pipelineCount, poisoned);
            std::fclose(file);
        }
    }
    destroyDevice(device, a);
}

#define INTERCEPT(name, fn) if (!std::strcmp(proc, #name)) return reinterpret_cast<PFN_vkVoidFunction>(fn)
PFN_vkVoidFunction VKAPI_CALL deviceProc(VkDevice device, const char* proc) {
    INTERCEPT(vkGetDeviceProcAddr, deviceProc);
    INTERCEPT(vkAllocateMemory, allocate);
    INTERCEPT(vkFreeMemory, release);
    INTERCEPT(vkCmdClearColorImage, clear);
    INTERCEPT(vkCmdFillBuffer, fill);
    if (pushDescriptors) INTERCEPT(vkCmdPushDescriptorSetKHR, descriptors);
    INTERCEPT(vkCmdPushConstants, constants);
    INTERCEPT(vkCmdCopyBuffer, copy);
    if (buildStructures) INTERCEPT(vkCmdBuildAccelerationStructuresKHR, build);
    INTERCEPT(vkQueueSubmit, submit);
    INTERCEPT(vkCreateComputePipelines, pipelines);
    INTERCEPT(vkDeviceWaitIdle, wait);
    INTERCEPT(vkDestroyDevice, close);
    return nextDevice(device, proc);
}

PFN_vkVoidFunction VKAPI_CALL instanceProc(VkInstance inst, const char* proc) {
    INTERCEPT(vkGetInstanceProcAddr, instanceProc);
    INTERCEPT(vkGetDeviceProcAddr, deviceProc);
    INTERCEPT(vkCreateInstance, createInstance);
    INTERCEPT(vkCreateDevice, createDevice);
    return nextInstance ? nextInstance(inst, proc) : nullptr;
}
} // namespace

extern "C" VKAPI_ATTR VkResult VKAPI_CALL vkNegotiateLoaderLayerInterfaceVersion(VkNegotiateLayerInterface* api) {
    if (api->loaderLayerInterfaceVersion < 2) return VK_ERROR_INITIALIZATION_FAILED;
    api->loaderLayerInterfaceVersion = 2;
    api->pfnGetInstanceProcAddr = instanceProc;
    api->pfnGetDeviceProcAddr = deviceProc;
    api->pfnGetPhysicalDeviceProcAddr = nullptr;
    return VK_SUCCESS;
}
