// Borrow a native socket for one call. Keep ownership in Blood and leave
// host-wide network policy and privileged buffer settings alone.
#include <limits.h>
#include <stdint.h>

#ifdef _WIN32
#include <winsock2.h>
typedef SOCKET IchorSocket;
typedef int IchorLength;
#else
#include <sys/socket.h>
typedef int IchorSocket;
typedef socklen_t IchorLength;
#endif

static int receive_size(IchorSocket fd) {
    int actual = 0;
    IchorLength len = sizeof(actual);
    if (getsockopt(fd, SOL_SOCKET, SO_RCVBUF, (char *)&actual, &len) != 0) return 0;
    return actual > 0 ? actual : 0;
}

// A single server socket receives synchronized bursts from many clients.
// Some systems silently cap the request and others reject it. Never shrink
// a larger default. Return the OS measurement in either case.
uint32_t ichor_net_receive_buffer(uint64_t handle, uint32_t requested) {
    IchorSocket fd = (IchorSocket)handle;
    int current = receive_size(fd);
    int size = requested > INT_MAX ? INT_MAX : (int)requested;
    while (size > current) {
        if (setsockopt(fd, SOL_SOCKET, SO_RCVBUF, (const char *)&size, sizeof(size)) == 0) {
            return (uint32_t)receive_size(fd);
        }
        size /= 2;
    }
    return (uint32_t)current;
}
