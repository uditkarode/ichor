// Runs the kernels of a game: functions in one WebAssembly file, compiled from Rust. A call takes bytes and gives bytes, and
// begins with the same memory each time, so nothing of a call is left for the next one.

#include "wasm3/wasm3.h"

#include <stdlib.h>
#include <string.h>
#if defined(__x86_64__)
#include <xmmintrin.h>
#endif

/** Bytes for the calls of functions in each other. It runs out long before the stack of the program does. */
#define STACK (256 * 1024)
#define DEEPEST 64

enum { DONE = 0, FAILED = 1 };

typedef struct { uint8_t *at; size_t length, room; } Bytes;

typedef struct {
    IM3Environment environment;
    IM3Runtime runtime;
    IM3Module module;
    uint8_t *wasm;
    // The variables of the file as they are before a call, and where they are in its memory.
    uint8_t *fresh;
    uint32_t begin, end;
    IM3Global stack;
    M3TaggedValue stack_top;
    Bytes result, why, file;
    uint32_t line;
    // Where the call stopped, as places in the file: the innermost function first.
    uint32_t trace[DEEPEST];
    size_t trace_length;
    double spent;
} Kernels;

static void put(Bytes *b, const void *from, size_t length) {
    if (b->room < length) {
        b->room = length + length / 2 + 64;
        free(b->at);
        b->at = malloc(b->room);
    }
    if (length) memcpy(b->at, from, length);
    b->length = length;
}

static int fail(Kernels *k, M3Result why) {
    // A message of the kernel itself says more than that it stopped.
    if (!k->why.length) put(&k->why, why, strlen(why));
    k->trace_length = 0;
    IM3BacktraceInfo all = m3_GetBacktrace(k->runtime);
    IM3BacktraceFrame f = all ? all->frames : NULL;
    // A function that did not begin any more has no place yet.
    if (f && f != M3_BACKTRACE_TRUNCATED && why == m3Err_trapStackOverflow) f = f->next;
    for (; f && f != M3_BACKTRACE_TRUNCATED && k->trace_length < DEEPEST; f = f->next) k->trace[k->trace_length++] = f->moduleOffset;
    return FAILED;
}

// panicked(why, length, file, length, line): what a kernel tells before it stops.
static m3ApiRawFunction(panicked) {
    m3ApiGetArgMem(const uint8_t *, why)
    m3ApiGetArg(uint32_t, why_length)
    m3ApiGetArgMem(const uint8_t *, file)
    m3ApiGetArg(uint32_t, file_length)
    m3ApiGetArg(uint32_t, line)
    m3ApiCheckMem(why, why_length);
    m3ApiCheckMem(file, file_length);
    Kernels *k = m3_GetUserData(runtime);
    put(&k->why, why, why_length);
    put(&k->file, file, file_length);
    k->line = line;
    m3ApiSuccess();
}

// The same way to count with fractions in each call, whatever the program or the system set for this thread: no shortcut for
// tiny numbers, and on arm64 one form of what is not a number. The interpreter sees to that form elsewhere.
#if defined(__aarch64__)
typedef uint64_t Mode;
static Mode set_mode(void) {
    uint64_t was, now = 1u << 25;
    __asm__ volatile("mrs %0, fpcr\n\tmsr fpcr, %1" : "=&r"(was) : "r"(now));
    return was;
}
static void restore_mode(Mode was) { __asm__ volatile("msr fpcr, %0" : : "r"(was)); }
#else
typedef unsigned Mode;
static Mode set_mode(void) { Mode was = _mm_getcsr(); _mm_setcsr(0x1F80); return was; }
static void restore_mode(Mode was) { _mm_setcsr(was); }
#endif

static M3Result address(Kernels *k, const char *name, uint32_t *to) {
    M3TaggedValue v;
    M3Result r = m3_GetGlobal(m3_FindGlobal(k->module, name), &v);
    if (!r) *to = v.value.i32;
    return r;
}

static M3Result load(Kernels *k, size_t length) {
    M3Result r = m3_ParseModule(k->environment, &k->module, k->wasm, (uint32_t)length);
    if (r) return r;
    if ((r = m3_LoadModule(k->runtime, k->module))) return r;
    r = m3_LinkRawFunction(k->module, "ichor", "panicked", "v(*i*ii)", panicked);
    if (r && r != m3Err_functionLookupFailed) return r;
    if ((r = address(k, "__global_base", &k->begin)) || (r = address(k, "__heap_base", &k->end))) return r;
    k->stack = m3_FindGlobal(k->module, "__stack_pointer");
    if ((r = m3_GetGlobal(k->stack, &k->stack_top))) return r;
    size_t size;
    uint8_t *memory = m3_GetMemory(k->module, &size, 0);
    if (!memory || k->begin > k->end || k->end > size) return "the variables of the kernels are not in their memory";
    k->fresh = malloc(k->end - k->begin + 1);
    memcpy(k->fresh, memory + k->begin, k->end - k->begin);
    return NULL;
}

static M3Result run(Kernels *k, const char *name, const uint8_t *input, size_t length) {
    IM3Function room, kernel;
    M3Result r;
    size_t size;
    if ((r = m3_FindFunction(&room, k->runtime, "room")) || (r = m3_FindFunction(&kernel, k->runtime, name))) return r;
    memcpy(m3_GetMemory(k->module, &size, 0) + k->begin, k->fresh, k->end - k->begin);
    if ((r = m3_SetGlobal(k->stack, &k->stack_top))) return r;
    uint32_t at = 0;
    if ((r = m3_CallV(room, (uint32_t)length)) || (r = m3_GetResultsV(room, &at))) return r;
    uint8_t *memory = m3_GetMemory(k->module, &size, 0);
    if ((uint64_t)at + length > size) return m3Err_trapOutOfBoundsMemoryAccess;
    if (length) memcpy(memory + at, input, length);
    uint64_t made = 0;
    if ((r = m3_CallV(kernel, at, (uint32_t)length)) || (r = m3_GetResultsV(kernel, &made))) return r;
    memory = m3_GetMemory(k->module, &size, 0);
    if ((made >> 32) + (uint32_t)made > size) return m3Err_trapOutOfBoundsMemoryAccess;
    put(&k->result, memory + (made >> 32), (uint32_t)made);
    return NULL;
}

void *ichor_script_kernels_new(const uint8_t *wasm, size_t length) {
    Kernels *k = calloc(1, sizeof *k);
    k->environment = m3_NewEnvironment();
    k->runtime = m3_NewRuntime(k->environment, STACK, k);
    k->wasm = malloc(length + 1);
    if (length) memcpy(k->wasm, wasm, length);
    // The interpreter only counts the work of functions that it reads after it has a limit.
    m3_SetGasLimit(k->runtime, 1);
    M3Result r = load(k, length);
    if (r) fail(k, r);
    return k;
}

void ichor_script_kernels_drop(void *kernels) {
    Kernels *k = kernels;
    m3_FreeRuntime(k->runtime);
    m3_FreeEnvironment(k->environment);
    free(k->wasm); free(k->fresh); free(k->result.at); free(k->why.at); free(k->file.at);
    free(k);
}

int ichor_script_kernels_call(void *kernels, const uint8_t *name, size_t name_length, const uint8_t *input, size_t length, double budget) {
    Kernels *k = kernels;
    char whole[256] = "";
    if (name_length < sizeof whole) memcpy(whole, name, name_length);
    k->result.length = k->why.length = k->file.length = 0;
    k->line = 0;
    m3_SetGasLimit(k->runtime, budget);
    Mode was = set_mode();
    M3Result r = run(k, whole, input, length);
    restore_mode(was);
    k->spent = m3_GetGasUsed(k->runtime);
    return r ? fail(k, r) : DONE;
}

static Bytes *bytes_of(Kernels *k, int which) {
    Bytes *all[] = {&k->result, &k->why, &k->file};
    return all[which];
}

size_t ichor_script_kernels_length(void *kernels, int which) { return which == 3 ? ((Kernels *)kernels)->trace_length : bytes_of(kernels, which)->length; }

void ichor_script_kernels_bytes(void *kernels, int which, uint8_t *to) {
    Bytes *b = bytes_of(kernels, which);
    if (b->length) memcpy(to, b->at, b->length);
}

void ichor_script_kernels_trace(void *kernels, uint32_t *to) {
    Kernels *k = kernels;
    memcpy(to, k->trace, k->trace_length * sizeof *to);
}

uint32_t ichor_script_kernels_line(void *kernels) { return ((Kernels *)kernels)->line; }

double ichor_script_kernels_spent(void *kernels) { return ((Kernels *)kernels)->spent; }
