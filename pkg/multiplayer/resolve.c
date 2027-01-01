// getaddrinfo may block well past a connection deadline. The caller and
// resolver each own one reference. Cancelling releases only the caller's
// reference, without retaining a socket, a session or any Blood memory.
#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#include <netdb.h>
#include <netinet/in.h>
#include <pthread.h>
#include <sys/socket.h>
#else
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <process.h>
#include <windows.h>
#endif
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { MAX_WORKERS = 8, MAX_RESULTS = 16, ADDRESS_BYTES = 21 };

typedef struct {
    atomic_uint references;
    atomic_int result;
    char host[254];
    // Family, little-endian scope ID, then 4 or 16 network-order octets.
    uint8_t addresses[MAX_RESULTS][ADDRESS_BYTES];
} Query;

static atomic_uint workers;

void ichor_net_resolve_free(Query *q) {
    if (atomic_fetch_sub_explicit(&q->references, 1, memory_order_acq_rel) == 1)
        free(q);
}

static int gather(Query *q) {
    struct addrinfo hints = {0}, *list = NULL;
    hints.ai_family = AF_UNSPEC;
    hints.ai_socktype = SOCK_STREAM;
    int error = getaddrinfo(q->host, NULL, &hints, &list);
    if (error) return error == EAI_AGAIN ? -2 : -1;
    int count = 0;
    for (const struct addrinfo *a = list; a && count < MAX_RESULTS; a = a->ai_next) {
        if (!a->ai_addr) continue;
        uint8_t entry[ADDRESS_BYTES] = {0};
        if (a->ai_family == AF_INET && a->ai_addrlen >= sizeof(struct sockaddr_in)) {
            const struct sockaddr_in *v4 = (const struct sockaddr_in *)a->ai_addr;
            entry[0] = 4;
            memcpy(entry + 5, &v4->sin_addr, 4);
        } else if (a->ai_family == AF_INET6 && a->ai_addrlen >= sizeof(struct sockaddr_in6)) {
            const struct sockaddr_in6 *v6 = (const struct sockaddr_in6 *)a->ai_addr;
            entry[0] = 6;
            for (int i = 0; i < 4; i++)
                entry[1 + i] = (uint8_t)(v6->sin6_scope_id >> (8 * i));
            memcpy(entry + 5, &v6->sin6_addr, 16);
        } else continue;
        int i = 0;
        while (i < count && memcmp(entry, q->addresses[i], ADDRESS_BYTES)) i++;
        if (i == count) memcpy(q->addresses[count++], entry, ADDRESS_BYTES);
    }
    if (list) freeaddrinfo(list);
    return count ? count : -1;
}

#ifdef _WIN32
static unsigned __stdcall resolve(void *arg) {
    Query *q = arg;
    WSADATA data;
    int result = -1;
    if (WSAStartup(MAKEWORD(2, 2), &data) == 0) {
        result = gather(q);
        WSACleanup();
    }
#else
static void *resolve(void *arg) {
    Query *q = arg;
    int result = gather(q);
#endif
    atomic_store_explicit(&q->result, result, memory_order_release);
    ichor_net_resolve_free(q);
    atomic_fetch_sub_explicit(&workers, 1, memory_order_relaxed);
    return 0;
}

Query *ichor_net_resolve(const uint8_t *host, size_t length) {
    if (length == 0 || length > 253 || memchr(host, 0, length)) return NULL;
    if (atomic_fetch_add_explicit(&workers, 1, memory_order_relaxed) >= MAX_WORKERS)
        goto unavailable;
    Query *q = calloc(1, sizeof(*q));
    if (!q) goto unavailable;
    atomic_init(&q->references, 2);
    atomic_init(&q->result, 0);
    memcpy(q->host, host, length);
#ifdef _WIN32
    uintptr_t thread = _beginthreadex(NULL, 0, resolve, q, 0, NULL);
    if (thread) {
        CloseHandle((HANDLE)thread);
        return q;
    }
#else
    pthread_t thread;
    pthread_attr_t attr;
    if (!pthread_attr_init(&attr)) {
        int ok = !pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED) &&
                 !pthread_create(&thread, &attr, resolve, q);
        pthread_attr_destroy(&attr);
        if (ok) return q;
    }
#endif
    free(q);
unavailable:
    atomic_fetch_sub_explicit(&workers, 1, memory_order_relaxed);
    return NULL;
}

int32_t ichor_net_resolve_poll(Query *q, uint8_t *out, size_t capacity) {
    int n = atomic_load_explicit(&q->result, memory_order_acquire);
    if (n <= 0) return n;
    size_t size = (size_t)n * ADDRESS_BYTES;
    if (capacity < size) return -1;
    memcpy(out, q->addresses, size);
    return n;
}
