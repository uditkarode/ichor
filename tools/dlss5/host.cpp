// The engine's end of `tools/dlss5/helper.cpp`: starts it, shares memory with it, and has it paint when the graphics card
// reaches that place in the engine's commands.
//
// The engine sends its commands in two parts. The first ends when a timeline semaphore has the number of the frame, and the
// second begins when it has one more. A thread waits for the first, has the helper paint, and then sets the second.
#include <atomic>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <mutex>
#include <string>
#include <thread>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vulkan/vulkan.h>
#include "talk.h"

#define SHOWN extern "C" __attribute__((visibility("default")))
extern char **environ;

struct Painter {
    uint32_t width = 0, height = 0;
    uint64_t bytes = 0;
    char *memory = nullptr;
    std::string socket_path;
    int shared = -1, listener = -1, line = -1;
    pid_t process = -1;
    VkDevice device = VK_NULL_HANDLE;
    VkSemaphore turns = VK_NULL_HANDLE;
    PFN_vkWaitSemaphores wait = nullptr;
    PFN_vkSignalSemaphore signal = nullptr;
    std::thread thread;
    std::mutex lock;
    std::condition_variable more;
    std::deque<std::pair<uint64_t, Ask>> asked;
    bool ends = false;
    Answer last = {};
    // Set once `last` says what went wrong, which stays as it is from then on.
    std::atomic<bool> stopped = false;
};

static bool hear(int line, Answer *a, int milliseconds) {
    pollfd p = { line, POLLIN, 0 };
    return poll(&p, 1, milliseconds) == 1 && recv(line, a, sizeof *a, MSG_WAITALL) == sizeof *a;
}

static std::string as_windows(const std::string &path) {
    std::string out = "Z:" + path;
    for (char &c : out) if (c == '/') c = '\\';
    return out;
}

// Whether `folder` holds what tools/fetch_dlss5.sh made, on a desktop with X11 or Xwayland. Proton needs one, though no window opens.
SHOWN int ichor_dlss5_can(const char *folder) {
    const char *display = getenv("DISPLAY");
    if (!display || !*display) return 0;
    for (const char *f : { "/ichor_dlss5.exe", "/nvngx_dlssnr.dll", "/proton/proton" }) if (access((std::string(folder) + f).c_str(), R_OK)) return 0;
    return 1;
}

// Starts the helper without waiting for it. Null when that is not possible.
SHOWN Painter *ichor_dlss5_start(const char *folder, unsigned width, unsigned height) {
    char full[4096];
    if (!realpath(folder, full)) return nullptr;
    static int started;
    std::string at = full, name = "ichor-dlss5-" + std::to_string(getpid()) + "-" + std::to_string(started++);
    const char *own = getenv("XDG_RUNTIME_DIR");
    Painter *p = new Painter;
    p->width = width;
    p->height = height;
    p->bytes = picture_bytes(width, height);
    p->socket_path = std::string(own ? own : "/tmp") + "/" + name;
    // Without a name in any folder, it is gone when the last of both has ended. The helper opens it through the engine's process.
    p->shared = memfd_create(name.c_str(), MFD_CLOEXEC);
    if (p->shared < 0 || ftruncate(p->shared, (off_t)p->bytes * 3)) { delete p; return nullptr; }
    p->memory = (char *)mmap(nullptr, p->bytes * 3, PROT_READ | PROT_WRITE, MAP_SHARED, p->shared, 0);
    sockaddr_un here = { AF_UNIX, {} };
    snprintf(here.sun_path, sizeof here.sun_path, "%s", p->socket_path.c_str());
    p->listener = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    mode_t before = umask(0077);
    bool heard = !bind(p->listener, (sockaddr *)&here, sizeof here) && !listen(p->listener, 1);
    umask(before);
    if (!heard || p->memory == MAP_FAILED) { delete p; return nullptr; }

    std::string proton = at + "/proton/proton", helper = at + "/ichor_dlss5.exe", socket_there = as_windows(p->socket_path), memory_there = as_windows("/proc/" + std::to_string(getpid()) + "/fd/" + std::to_string(p->shared));
    std::string wide = std::to_string(width), high = std::to_string(height);
    const char *args[] = { proton.c_str(), "run", helper.c_str(), socket_there.c_str(), memory_there.c_str(), wide.c_str(), high.c_str(), nullptr };
    std::string settings[] = { "STEAM_COMPAT_CLIENT_INSTALL_PATH=" + at, "STEAM_COMPAT_DATA_PATH=" + at + "/data", "PROTON_ENABLE_NVAPI=1", "WINEDEBUG=-all" };
    std::deque<char *> all;
    for (char **e = environ; *e; e++) all.push_back(*e);
    // The first of a name counts.
    for (auto &s : settings) all.push_front(s.data());
    all.push_back(nullptr);
    char **list = (char **)calloc(all.size(), sizeof(char *));
    for (size_t i = 0; i < all.size(); i++) list[i] = all[i];
    posix_spawn_file_actions_t files;
    posix_spawn_file_actions_init(&files);
    posix_spawn_file_actions_addopen(&files, 0, "/dev/null", O_RDONLY, 0);
    std::string log = at + "/log.txt";
    posix_spawn_file_actions_addopen(&files, 1, log.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0600);
    posix_spawn_file_actions_adddup2(&files, 1, 2);
    // Keys like control c reach the engine alone, which then ends the helper.
    posix_spawnattr_t apart;
    posix_spawnattr_init(&apart);
    posix_spawnattr_setflags(&apart, POSIX_SPAWN_SETPGROUP);
    int r = posix_spawn(&p->process, args[0], &files, &apart, (char **)args, list);
    posix_spawnattr_destroy(&apart);
    posix_spawn_file_actions_destroy(&files);
    free(list);
    if (r) p->process = -1;
    return p;
}

SHOWN void *ichor_dlss5_memory(Painter *p, uint64_t *bytes) { *bytes = p->bytes; return p->memory; }

// Waits until the helper is ready. Returns null, or what is wrong.
SHOWN const char *ichor_dlss5_ready(Painter *p) {
    for (int i = 0; i < 600 && p->line < 0; i++) {
        pollfd f = { p->listener, POLLIN, 0 };
        if (poll(&f, 1, 100) == 1) p->line = accept4(p->listener, nullptr, nullptr, SOCK_CLOEXEC);
        else if (p->process < 0 || waitpid(p->process, nullptr, WNOHANG) == p->process) { p->process = -1; return "Proton does not start the helper of DLSS 5. build/dlss5/log.txt has what it says"; }
    }
    unlink(p->socket_path.c_str());
    if (p->line < 0 || !hear(p->line, &p->last, 60000)) return "the helper of DLSS 5 ended early";
    return p->last.code ? p->last.what : nullptr;
}

static void follow(Painter *p) {
    for (;;) {
        std::pair<uint64_t, Ask> next;
        {
            std::unique_lock<std::mutex> l(p->lock);
            p->more.wait(l, [&] { return p->ends || !p->asked.empty(); });
            if (p->asked.empty()) return;
            next = p->asked.front();
            p->asked.pop_front();
        }
        VkSemaphoreWaitInfo w = { VK_STRUCTURE_TYPE_SEMAPHORE_WAIT_INFO, nullptr, 0, 1, &p->turns, &next.first };
        p->wait(p->device, &w, UINT64_MAX);
        Answer a = {};
        bool painted = !p->stopped && send(p->line, &next.second, sizeof(Ask), MSG_NOSIGNAL) == sizeof(Ask) && hear(p->line, &a, 5000) && a.code == 0;
        if (!painted) {
            // The picture stays as it was.
            memcpy(p->memory + p->bytes * 2, p->memory, p->bytes);
            if (a.code == 0) { a.code = -1; snprintf(a.what, sizeof a.what, "the helper of DLSS 5 ended"); }
        }
        if (!painted && !p->stopped) {
            p->last = a;
            p->stopped = true;
        }
        VkSemaphoreSignalInfo s = { VK_STRUCTURE_TYPE_SEMAPHORE_SIGNAL_INFO, nullptr, p->turns, next.first + 1 };
        p->signal(p->device, &s);
    }
}

SHOWN void ichor_dlss5_follow(Painter *p, VkDevice device, VkSemaphore turns, PFN_vkWaitSemaphores wait, PFN_vkSignalSemaphore signal) {
    p->device = device;
    p->turns = turns;
    p->wait = wait;
    p->signal = signal;
    p->thread = std::thread(follow, p);
}

// Has the helper paint once the semaphore has `turn`, and sets it to one more after that.
SHOWN void ichor_dlss5_ask(Painter *p, uint64_t turn, const Ask *ask) {
    std::lock_guard<std::mutex> l(p->lock);
    p->asked.push_back({ turn, *ask });
    p->more.notify_one();
}

// Null while the helper paints, or why it stopped.
SHOWN const char *ichor_dlss5_trouble(Painter *p) { return p->stopped ? p->last.what : nullptr; }

// All that was asked for has to be done.
SHOWN void ichor_dlss5_end(Painter *p) {
    if (p->thread.joinable()) {
        { std::lock_guard<std::mutex> l(p->lock); p->ends = true; }
        p->more.notify_one();
        p->thread.join();
    }
    if (p->line >= 0) close(p->line);
    close(p->listener);
    unlink(p->socket_path.c_str());
    close(p->shared);
    // The helper ends by itself when the socket closes.
    for (int i = 0; p->process > 0; i++) {
        if (waitpid(p->process, nullptr, WNOHANG) == p->process) break;
        if (i == 300) kill(-p->process, SIGKILL);
        usleep(10000);
    }
    munmap(p->memory, p->bytes * 3);
    delete p;
}
