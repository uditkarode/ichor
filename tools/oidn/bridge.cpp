// Runs Intel's Open Image Denoise on the light of each frame, for `pkg/vulkan/oidn.blood`. `tools/fetch_oidn.sh` builds it, and
// `tools/windows/build.sh` does for Windows.
//
// The light is in memory of the graphics card that Vulkan and the denoiser both have open. The engine sends the commands of a
// frame in parts. One ends when a timeline semaphore has the number of a turn, and the next begins when it has one more. The
// denoiser has that semaphore open too, so its work is queued on the graphics card between both, and the processor waits for
// nothing. Where it can't open the semaphore, a thread waits for the first number, has the denoiser work, and then sets the
// second.
#include <condition_variable>
#include <cstdio>
#include <deque>
#include <mutex>
#include <thread>
#include <vector>
#include <vulkan/vulkan.h>
#include <OpenImageDenoise/oidn.h>

#ifdef _WIN32
#include <windows.h>
#define SHOWN extern "C" __declspec(dllexport)
#else
#include <unistd.h>
#define SHOWN extern "C" __attribute__((visibility("default")))
#endif

// As `CleanerDesc` in `pkg/vulkan/oidn.blood`. `file` stands for the shared memory, and `turns_file` for the semaphore: files
// that belong to the denoiser from then on, or handles of Windows.
typedef struct {
    const void *card;
    uint64_t bytes;
    VkDevice device;
    VkSemaphore turns;
    PFN_vkWaitSemaphores wait;
    PFN_vkSignalSemaphore signal;
    uint64_t file;
    uint32_t width, height, fine;
    uint64_t turns_file;
} Desc;

struct Cleaner {
    Desc d;
    OIDNDevice device = nullptr;
    OIDNBuffer memory = nullptr;
    // Null where the thread waits instead.
    OIDNSemaphore turns = nullptr;
    // What runs in turn. The last one cleans the light, and those before it clean its hints: the color and the normal of what
    // is seen, which are noisy where glass and varnish mirror something.
    std::vector<OIDNFilter> filters;
    std::thread thread;
    std::mutex lock;
    std::condition_variable more;
    std::deque<uint64_t> asked;
    bool ends = false, failed = false;
};

static void tell_trouble(Cleaner *c) {
    const char *why;
    if (oidnGetDeviceError(c->device, &why) == OIDN_ERROR_NONE || c->failed) return;
    c->failed = true;
    fprintf(stderr, "Open Image Denoise: %s\n", why);
}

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
        for (OIDNFilter f : c->filters) oidnExecuteFilter(f);
        tell_trouble(c);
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
    if (c->device) oidnSyncDevice(c->device);
    if (c->turns) oidnReleaseSemaphore(c->turns);
    for (OIDNFilter f : c->filters) oidnReleaseFilter(f);
    if (c->memory) oidnReleaseBuffer(c->memory);
    if (c->device) oidnReleaseDevice(c->device);
    delete c;
}

// Adds a filter that reads the pictures `from` to `to`, and writes the clean one to `out`. The memory is as
// `shaders/passes/clean.h` has it: one picture after the other, with four half floats for each pixel.
static void add_filter(Cleaner *c, int from, int to, int out) {
    const Desc &d = c->d;
    OIDNFilter f = oidnNewFilter(c->device, "RT");
    const char *names[] = { "color", "albedo", "normal" };
    auto picture = [&](const char *name, int i) { oidnSetFilterImage(f, name, c->memory, OIDN_FORMAT_HALF3, d.width, d.height, (size_t)i * d.width * d.height * 8, 8, (size_t)d.width * 8); };
    for (int i = from; i <= to; i++) picture(names[i], i);
    picture("output", out);
    if (from == 0) {
        oidnSetFilterBool(f, "hdr", true);
        oidnSetFilterFloat(f, "inputScale", 1.0f);
        oidnSetFilterBool(f, "cleanAux", true);
    }
    oidnSetFilterInt(f, "quality", d.fine ? OIDN_QUALITY_HIGH : OIDN_QUALITY_FAST);
    oidnCommitFilter(f);
    c->filters.push_back(f);
}

// A Win32 handle stays ours even on success. An imported file
// descriptor belongs to OIDN, but only if the import succeeded.
SHOWN void ichor_oidn_discard(uint64_t file) {
#ifdef _WIN32
    CloseHandle((HANDLE)file);
#else
    close((int)file);
#endif
}

static void after_import(uint64_t file, bool imported) {
#ifndef _WIN32
    if (imported) return;
#endif
    ichor_oidn_discard(file);
}

// Null when it does not work, and then `why` says why.
static Cleaner *make_cleaner(const Desc *d, char *why, unsigned room, const Cleaner *idle) {
    Cleaner *c = new Cleaner;
    c->d = *d;
    if (idle) {
        // Each size has its own filters and semaphore. They use the same
        // device and pictures, and can be released in either order.
        c->device = idle->device;
        oidnRetainDevice(c->device);
        c->memory = idle->memory;
        oidnRetainBuffer(c->memory);
    } else {
        c->device = oidnNewDeviceByUUID(d->card);
        if (c->device) {
            oidnCommitDevice(c->device);
#ifdef _WIN32
            c->memory = oidnNewSharedBufferFromWin32Handle(c->device, OIDN_EXTERNAL_MEMORY_TYPE_FLAG_OPAQUE_WIN32, (void *)d->file, nullptr, d->bytes);
#else
            c->memory = oidnNewSharedBufferFromFD(c->device, OIDN_EXTERNAL_MEMORY_TYPE_FLAG_OPAQUE_FD, (int)d->file, d->bytes);
#endif
        }
        after_import(d->file, c->memory != nullptr);
    }
    if (c->memory) {
        if (d->fine) {
            add_filter(c, 1, 1, 1);
            add_filter(c, 2, 2, 2);
        }
        add_filter(c, 0, 2, 3);
    }
    const char *trouble = "it finds no such graphics card";
    if (oidnGetDeviceError(c->device, &trouble) != OIDN_ERROR_NONE || c->filters.empty()) {
        ichor_oidn_discard(d->turns_file);
        snprintf(why, room, "%s", trouble ? trouble : "could not create the filters");
        ichor_oidn_free(c);
        return nullptr;
    }
#ifdef _WIN32
    c->turns = oidnNewSharedSemaphoreFromWin32Handle(c->device, OIDN_EXTERNAL_SEMAPHORE_TYPE_FLAG_TIMELINE_SEMAPHORE_WIN32, (void *)d->turns_file, nullptr);
#else
    c->turns = oidnNewSharedSemaphoreFromFD(c->device, OIDN_EXTERNAL_SEMAPHORE_TYPE_FLAG_TIMELINE_SEMAPHORE_FD, (int)d->turns_file);
#endif
    after_import(d->turns_file, c->turns != nullptr);
    if (oidnGetDeviceError(c->device, &trouble) != OIDN_ERROR_NONE && c->turns) {
        oidnReleaseSemaphore(c->turns);
        c->turns = nullptr;
    }
    if (!c->turns) c->thread = std::thread(follow, c);
    return c;
}

SHOWN Cleaner *ichor_oidn_new(const Desc *d, char *why, unsigned room) {
    return make_cleaner(d, why, room, nullptr);
}

SHOWN Cleaner *ichor_oidn_share(const Desc *d, char *why, unsigned room, const Cleaner *idle) {
    return make_cleaner(d, why, room, idle);
}

// Has it work once the semaphore has `turn`, and sets that to one more after that.
SHOWN void ichor_oidn_ask(Cleaner *c, uint64_t turn, const void *) {
    if (c->turns) {
        uint64_t done = turn + 1;
        oidnWaitSemaphoresAsync(c->device, &c->turns, &turn, nullptr, 1);
        for (OIDNFilter f : c->filters) oidnExecuteFilterAsync(f);
        oidnSignalSemaphoresAsync(c->device, &c->turns, &done, 1);
        tell_trouble(c);
        return;
    }
    std::lock_guard<std::mutex> l(c->lock);
    c->asked.push_back(turn);
    c->more.notify_one();
}
