// Runs Intel's Open Image Denoise on the light of each frame, for `pkg/vulkan/oidn.blood`. `tools/fetch_oidn.sh` builds it.
//
// The light is in memory of the graphics card that Vulkan and the denoiser both have open. The engine sends the commands of a
// frame in parts. One ends when a timeline semaphore has the number of a turn, and the next begins when it has one more. A
// thread waits for the first, has the denoiser work, and then sets the second.
#include <condition_variable>
#include <cstdio>
#include <deque>
#include <mutex>
#include <thread>
#include <vulkan/vulkan.h>
#include <OpenImageDenoise/oidn.h>

#define SHOWN extern "C" __attribute__((visibility("default")))

// As `CleanerDesc` in `pkg/vulkan/oidn.blood`. `file` stands for the shared memory, and belongs to the denoiser from then on.
typedef struct {
    const void *card;
    uint64_t bytes;
    VkDevice device;
    VkSemaphore turns;
    PFN_vkWaitSemaphores wait;
    PFN_vkSignalSemaphore signal;
    uint32_t width, height;
    int32_t file;
} Desc;

struct Cleaner {
    Desc d;
    OIDNDevice device = nullptr;
    OIDNBuffer memory = nullptr;
    OIDNFilter filter = nullptr;
    std::thread thread;
    std::mutex lock;
    std::condition_variable more;
    std::deque<uint64_t> asked;
    bool ends = false, failed = false;
};

static void follow(Cleaner *c) {
    for (;;) {
        uint64_t turn;
        {
            std::unique_lock<std::mutex> l(c->lock);
            c->more.wait(l, [&] { return c->ends || !c->asked.empty(); });
            if (c->asked.empty()) return;
            turn = c->asked.front();
            c->asked.pop_front();
        }
        VkSemaphoreWaitInfo w = { VK_STRUCTURE_TYPE_SEMAPHORE_WAIT_INFO, nullptr, 0, 1, &c->d.turns, &turn };
        c->d.wait(c->d.device, &w, UINT64_MAX);
        oidnExecuteFilter(c->filter);
        const char *why;
        if (oidnGetDeviceError(c->device, &why) != OIDN_ERROR_NONE && !c->failed) {
            c->failed = true;
            fprintf(stderr, "Open Image Denoise: %s\n", why);
        }
        VkSemaphoreSignalInfo s = { VK_STRUCTURE_TYPE_SEMAPHORE_SIGNAL_INFO, nullptr, c->d.turns, turn + 1 };
        c->d.signal(c->d.device, &s);
    }
}

SHOWN void ichor_oidn_free(Cleaner *c) {
    if (c->thread.joinable()) {
        { std::lock_guard<std::mutex> l(c->lock); c->ends = true; }
        c->more.notify_one();
        c->thread.join();
    }
    if (c->filter) oidnReleaseFilter(c->filter);
    if (c->memory) oidnReleaseBuffer(c->memory);
    if (c->device) oidnReleaseDevice(c->device);
    delete c;
}

// Null when it does not work, and then `why` says why.
SHOWN Cleaner *ichor_oidn_new(const Desc *d, char *why, unsigned room) {
    Cleaner *c = new Cleaner;
    c->d = *d;
    c->device = oidnNewDeviceByUUID(d->card);
    if (c->device) {
        oidnCommitDevice(c->device);
        c->memory = oidnNewSharedBufferFromFD(c->device, OIDN_EXTERNAL_MEMORY_TYPE_FLAG_OPAQUE_FD, d->file, d->bytes);
    }
    if (c->memory) {
        c->filter = oidnNewFilter(c->device, "RT");
        const char *names[] = { "color", "albedo", "normal", "output" };
        // As `shaders/passes/clean.h` has them: one picture after the other, with four half floats for each pixel.
        for (int i = 0; i < 4; i++) oidnSetFilterImage(c->filter, names[i], c->memory, OIDN_FORMAT_HALF3, d->width, d->height, (size_t)i * d->width * d->height * 8, 8, (size_t)d->width * 8);
        oidnSetFilterBool(c->filter, "hdr", true);
        oidnSetFilterFloat(c->filter, "inputScale", 1.0f);
        oidnSetFilterBool(c->filter, "cleanAux", true);
        oidnSetFilterInt(c->filter, "quality", OIDN_QUALITY_FAST);
        oidnCommitFilter(c->filter);
    }
    const char *trouble = "it finds no such graphics card";
    if (oidnGetDeviceError(c->device, &trouble) != OIDN_ERROR_NONE || !c->filter) {
        snprintf(why, room, "%s", trouble);
        ichor_oidn_free(c);
        return nullptr;
    }
    c->thread = std::thread(follow, c);
    return c;
}

// Has it work once the semaphore has `turn`, and sets that to one more after that.
SHOWN void ichor_oidn_ask(Cleaner *c, uint64_t turn, const void *) {
    std::lock_guard<std::mutex> l(c->lock);
    c->asked.push_back(turn);
    c->more.notify_one();
}
