// The player holds the write end of this pipe for the lifetime of the
// hosted session. After the startup line, only EOF should arrive.
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
int ichor_net_parent_open(void) {
    DWORD available;
    return PeekNamedPipe(GetStdHandle(STD_INPUT_HANDLE), NULL, 0, NULL, &available, NULL)
        && available == 0;
}
#else
#include <errno.h>
#include <poll.h>
#include <unistd.h>
int ichor_net_parent_open(void) {
    struct pollfd p = {STDIN_FILENO, POLLIN, 0};
    int n = poll(&p, 1, 0);
    return n == 0 || (n < 0 && errno == EINTR);
}
#endif
