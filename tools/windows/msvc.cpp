// What libraries built with Microsoft's compiler expect of its own ones, so that those of NVIDIA link with MinGW. They end the
// program where Microsoft's would throw an exception, which happens only when the memory is full.
#include <climits>
#include <cstdint>
#include <cstdlib>
#include <windows.h>

extern "C" {
int _fltused = 1;
uint64_t __security_cookie = 0x2b992ddfa232;
[[noreturn]] void ichor_broken() { abort(); }

// It leaves all registers as they are.
__asm__(".text\n.globl __security_check_cookie\n__security_check_cookie:\n  cmpq __security_cookie(%rip), %rcx\n  jne ichor_broken\n  ret\n");

// These have no part in what happens when something fails.
int __GSHandlerCheck(void *, void *, void *, void *) { return ExceptionContinueSearch; }
int __GSHandlerCheck_EH(void *, void *, void *, void *) { return ExceptionContinueSearch; }
int __CxxFrameHandler3(void *, void *, void *, void *) { return ExceptionContinueSearch; }
[[noreturn]] void _CxxThrowException(void *, void *) { abort(); }

// Static values inside functions, which the first thread that comes by sets up. A guard is 0 before that, -1 during it, and after
// it a number that each thread compares with its own.
thread_local int _Init_thread_epoch = INT_MIN;
static int epoch = INT_MIN;
static SRWLOCK lock = SRWLOCK_INIT;
static CONDITION_VARIABLE done = CONDITION_VARIABLE_INIT;
void _Init_thread_header(int *guard) {
    AcquireSRWLockExclusive(&lock);
    while (*guard == -1) SleepConditionVariableSRW(&done, &lock, INFINITE, 0);
    if (*guard == 0) *guard = -1;
    else _Init_thread_epoch = epoch;
    ReleaseSRWLockExclusive(&lock);
}
void _Init_thread_footer(int *guard) {
    AcquireSRWLockExclusive(&lock);
    *guard = _Init_thread_epoch = ++epoch;
    ReleaseSRWLockExclusive(&lock);
    WakeAllConditionVariable(&done);
}
}

void *take(size_t bytes) __asm__("??2@YAPEAX_K@Z");
void *take(size_t bytes) {
    void *at = malloc(bytes ? bytes : 1);
    if (!at) abort();
    return at;
}
void give(void *at) __asm__("??3@YAXPEAX@Z");
void give(void *at) { free(at); }
void (*bad_alloc)() __asm__("__imp_?_Xbad_alloc@std@@YAXXZ") = [] { abort(); };
void (*length_error)(const char *) __asm__("__imp_?_Xlength_error@std@@YAXPEBD@Z") = [](const char *) { abort(); };
