// A DTLS socket shares a UDP port with other authenticated sessions. Preserve
// the boundary of every packet while letting Blood own routing and pacing.
// The only key comes from the already verified TLS 1.3 session. No application
// code can read it and no datagram can establish a session on its own.
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <openssl/crypto.h>
#include <openssl/err.h>
#include <openssl/ssl.h>

enum { MTU = 1184, FLIGHT = 8 };

typedef struct {
    SSL *ssl;
    BIO_METHOD *method;
    uint8_t psk[32];
    const uint8_t *in;
    size_t n;
    uint8_t packets[FLIGHT][MTU];
    unsigned len[FLIGHT], head, count;
} Dtls;

static int receive_packet(BIO *bio, char *out, int cap) {
    Dtls *d = BIO_get_data(bio);
    BIO_clear_retry_flags(bio);
    if (!d->n) { BIO_set_retry_read(bio); return -1; }
    if (cap < 0 || (size_t)cap < d->n) return -1;
    int n = (int)d->n;
    memcpy(out, d->in, d->n);
    d->n = 0;
    return n;
}

static int emit_packet(BIO *bio, const char *in, int n) {
    Dtls *d = BIO_get_data(bio);
    BIO_clear_retry_flags(bio);
    if (n <= 0 || n > MTU || d->count == FLIGHT) return -1;
    unsigned i = (d->head + d->count++) % FLIGHT;
    memcpy(d->packets[i], in, (size_t)n);
    d->len[i] = (unsigned)n;
    return n;
}

static long control(BIO *bio, int cmd, long arg, void *ptr) {
    (void)bio; (void)arg; (void)ptr;
    if (cmd == BIO_CTRL_FLUSH) return 1;
    return 0;
}

static unsigned client_identity(SSL *ssl, const char *hint, char *id,
        unsigned id_cap, uint8_t *key, unsigned cap) {
    (void)hint;
    Dtls *d = SSL_get_app_data(ssl);
    if (id_cap < sizeof("ichor") || cap < sizeof(d->psk)) return 0;
    memcpy(id, "ichor", sizeof("ichor"));
    memcpy(key, d->psk, sizeof(d->psk));
    return sizeof(d->psk);
}

static unsigned server_identity(SSL *ssl, const char *id, uint8_t *key, unsigned cap) {
    Dtls *d = SSL_get_app_data(ssl);
    if (!id || strcmp(id, "ichor") || cap < sizeof(d->psk)) return 0;
    memcpy(key, d->psk, sizeof(d->psk));
    return sizeof(d->psk);
}

void ichor_net_dtls_free(Dtls *d) {
    if (!d) return;
    SSL_free(d->ssl);
    BIO_meth_free(d->method);
    OPENSSL_cleanse(d, sizeof(*d));
    free(d);
}

Dtls *ichor_net_dtls(SSL *stream, const uint8_t *binding, size_t n) {
    static const char label[] = "EXPORTER-ichor-datagrams-v1";
    if (n != 16 || !SSL_is_init_finished(stream)) return NULL;
    ERR_clear_error();
    Dtls *d = calloc(1, sizeof(*d));
    SSL_CTX *ctx = SSL_CTX_new(DTLS_method());
    if (!d || !ctx || !SSL_export_keying_material(stream, d->psk, sizeof(d->psk),
        label, sizeof(label) - 1, binding, n, 1)) goto fail;
    if (!SSL_CTX_set_min_proto_version(ctx, DTLS1_2_VERSION) ||
        !SSL_CTX_set_max_proto_version(ctx, DTLS1_2_VERSION) ||
        !SSL_CTX_set_strict_cipher_list(ctx, "ECDHE-PSK-CHACHA20-POLY1305")) goto fail;
    SSL_CTX_set_session_cache_mode(ctx, SSL_SESS_CACHE_OFF);
    SSL_CTX_set_options(ctx, SSL_OP_NO_TICKET | SSL_OP_NO_QUERY_MTU);
    if (SSL_is_server(stream)) SSL_CTX_set_psk_server_callback(ctx, server_identity);
    else SSL_CTX_set_psk_client_callback(ctx, client_identity);
    d->ssl = SSL_new(ctx);
    d->method = BIO_meth_new(BIO_TYPE_SOURCE_SINK, "Ichor datagram");
    if (!d->ssl || !d->method || !SSL_set_mtu(d->ssl, MTU) ||
        !BIO_meth_set_read(d->method, receive_packet) ||
        !BIO_meth_set_write(d->method, emit_packet) ||
        !BIO_meth_set_ctrl(d->method, control)) goto fail;
    BIO *bio = BIO_new(d->method);
    if (!bio) goto fail;
    BIO_set_data(bio, d);
    BIO_set_init(bio, 1);
    SSL_set_bio(d->ssl, bio, bio);
    SSL_set_app_data(d->ssl, d);
    if (SSL_is_server(stream)) SSL_set_accept_state(d->ssl);
    else SSL_set_connect_state(d->ssl);
    SSL_CTX_free(ctx);
    return d;
fail:
    ichor_net_dtls_free(d);
    SSL_CTX_free(ctx);
    return NULL;
}

// Empty input drives the handshake and retransmission timers. Never retain
// Blood memory beyond the call or enqueue an unbounded handshake flight.
int32_t ichor_net_dtls_read(Dtls *d, const uint8_t *packet, size_t n,
        uint8_t *out, size_t cap, uint8_t *ready) {
    ERR_clear_error();
    if (n > MTU || cap < MTU) return -1;
    if (!n && DTLSv1_handle_timeout(d->ssl) < 0) return -1;
    d->in = packet;
    d->n = n;
    int r = SSL_read(d->ssl, out, MTU);
    d->in = NULL;
    d->n = 0;
    if (r <= 0) {
        int err = SSL_get_error(d->ssl, r);
        if (err != SSL_ERROR_WANT_READ && err != SSL_ERROR_WANT_WRITE) return -1;
        r = 0;
    }
    *ready = SSL_is_init_finished(d->ssl) ? 1 : 0;
    return r;
}

int32_t ichor_net_dtls_write(Dtls *d, const uint8_t *in, size_t n) {
    ERR_clear_error();
    if (n == 0 || n > MTU || !SSL_is_init_finished(d->ssl)) return -1;
    return SSL_write(d->ssl, in, (int)n);
}

// Let the scheduler defer a whole flight until the socket has credit.
// Peeking never removes or partly emits a datagram.
uint32_t ichor_net_dtls_size(const Dtls *d) {
    return d->count ? d->len[d->head] : 0;
}

int32_t ichor_net_dtls_take(Dtls *d, uint8_t *out, size_t cap) {
    if (!d->count) return 0;
    unsigned i = d->head;
    if (d->len[i] > cap) return -1;
    memcpy(out, d->packets[i], d->len[i]);
    d->head = (i + 1) % FLIGHT;
    --d->count;
    return (int32_t)d->len[i];
}
